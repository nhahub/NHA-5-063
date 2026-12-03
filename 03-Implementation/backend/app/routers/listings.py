from __future__ import annotations

from typing import Optional
import uuid

from fastapi import APIRouter, HTTPException, Request, Response

from ..api_models import (DecisionHistoryResponse, DecisionResponse, AssessResponse, ErrorResponse, ExecutionInfo, IssueInfo, ListingResponse, PolicyInfo,
                          ProviderRunStatus, QueueResponse, ReassessmentRequest, RuleInfo, SkippedInfo, StepInfo, StorageInfo,
                          SuggestionConfigInfo, SuggestionViewInfo)
from ..enums import ErrorCode, ProcessingMode, ReviewState
from ..services.decision_service import DecisionError, plan_decision, TARGET
from ..services.review_queue import QueueSort, ReviewQueueService
from ..services.suggestion_engine import describe_suggestion
from ..schemas import ListingInput, SellerDecision
from ..repositories.interfaces import RepositoryError, DecisionConflictError, ListingNotFoundError
from ..services.orchestrator import InvalidListingError
from ..services.image_store import ImageInputError, REF

router = APIRouter(tags=["listings"])
E422 = {422: {"model": ErrorResponse, "description": "Validation error (stable error code in body)"}}
E404 = {404: {"model": ErrorResponse, "description": "LISTING_NOT_FOUND"}}
E501 = {501: {"model": ErrorResponse, "description": "PERSISTENCE_NOT_IMPLEMENTED — nothing was saved"}}


def _storage(repo) -> StorageInfo:
    return StorageInfo(kind=type(repo).__name__, durable=bool(repo.durable))


def _mode(s) -> ProcessingMode:
    return ProcessingMode.STUB if s.stub_mode else ProcessingMode.REAL


def _err(status: int, code: ErrorCode, message: str, planned_for: str | None = None):
    return HTTPException(status_code=status, detail={"code": code.value, "message": message, "planned_for": planned_for})


def _views(fixes) -> list[SuggestionViewInfo]:
    return [SuggestionViewInfo(**describe_suggestion(f).__dict__) for f in fixes]


def _listing_response(s, rec) -> ListingResponse:
    return ListingResponse(mode=_mode(s), banner=s.banner, listing=rec.listing, assessment=rec.assessment,
                           suggested_fixes=rec.suggested_fixes, suggestion_views=_views(rec.suggested_fixes),
                           storage=_storage(s.repo))


def _sugg_cfg(s) -> SuggestionConfigInfo:
    c = s.settings.suggestion
    return SuggestionConfigInfo(config_id=c.config_id, status=c.status, min_confidence=c.min_confidence,
                                allow_type_replacement=c.allow_type_replacement,
                                suggest_missing_attribute=c.suggest_missing_attribute,
                                blocking_image_flags=sorted(c.blocking_image_flags))


@router.post("/assess", response_model=AssessResponse, responses={**E422, 503: {"model": ErrorResponse}},
             summary="Assess a listing using configured REAL or STUB providers",
             description="Runs CV and NLP in parallel, then mismatch, policy and suggestions through the registered providers. With the default "
                         "mocks the output is deterministic fixture data, NOT model inference. REAL mode uses the integrated model and title parser. Provider failures or "
                         "invalid provider output return **200** with `review_state` ≠ READY and `provider_issues` "
                         "populated; they are never reported as a valid listing. Review routing reports the configured profile and approval scope. "
                         "M4_APPROVED is the recorded M4 baseline, not final supervisor approval. `suggested_fixes` contains only controlled, seller-reviewed proposals.")
def assess(listing: ListingInput, request: Request, response: Response) -> AssessResponse:
    s = request.app.state
    rid = getattr(request.state, "request_id", None)
    quality_flags = []
    if s.settings.provider_mode.upper() == "REAL" or REF.fullmatch(listing.image_path_or_upload_ref):
        try:
            _, quality = s.image_store.resolve_with_quality(listing.image_path_or_upload_ref)
            quality_flags = quality["image_flags"]
        except ImageInputError as exc:
            raise HTTPException(422, detail={"code": "INVALID_IMAGE", "message": str(exc)}) from exc
    try:
        bundle = s.orchestrator.assess(listing, request_id=rid, image_quality_flags=quality_flags)
    except InvalidListingError:
        raise HTTPException(status_code=422, detail={"code": ErrorCode.INVALID_LISTING_INPUT.value,
                                                     "message": "Listing failed validation"})
    try:  # non-durable demo store
        atomic = getattr(s.repo, "save_listing_assessment", None)
        if atomic is not None:
            atomic(listing, bundle.assessment, bundle.suggested_fixes)
        else:
            s.repo.save_listing(listing)
            s.repo.save_assessment(bundle.assessment, bundle.suggested_fixes)
    except Exception:  # noqa: BLE001
        raise _err(503, ErrorCode.STORAGE_UNAVAILABLE, "Assessment computed but could not be stored")
    response.headers["X-SmartListing-Mode"] = _mode(s).value
    d = bundle.decision
    return AssessResponse(
        mode=_mode(s), banner=s.banner, review_policy_status=s.settings.review_policy.policy_status,
        listing_id=listing.listing_id, evidence_flags=bundle.assessment.evidence_flags,
        execution=ExecutionInfo(request_id=bundle.request_id, mode=bundle.mode, duration_ms=bundle.duration_ms,
                                steps=[StepInfo(name=x.name, status=x.status, duration_ms=x.duration_ms,
                                                error_code=x.error_code) for x in bundle.steps]),
        provider_status={k: ProviderRunStatus(**v) for k, v in bundle.provider_status.items()},
        policy=PolicyInfo(policy_id=d.policy_id, policy_status=d.policy_status,
                          rules_applied=[RuleInfo(rule_id=r.rule_id, category=r.category.value, effect=r.effect)
                                         for r in d.rules_applied]),
        visual_evidence=bundle.visual_evidence, text_claims=bundle.text_claims,
        mismatch_report=bundle.mismatch_report, assessment=bundle.assessment,
        suggested_fixes=bundle.suggested_fixes,
        provider_issues=[IssueInfo(provider=i.provider, code=i.code.value, message=i.message) for i in bundle.issues],
        suggestion_views=_views(bundle.suggested_fixes),
        suggestion_skipped=[SkippedInfo(field=x.field, code=x.code.value, detail=x.detail) for x in bundle.suggestion_skipped],
        suggestion_issues=[IssueInfo(provider=i.provider, code=i.code.value, message=i.message) for i in bundle.suggestion_issues],
        suggestion_policy=_sugg_cfg(s),
        storage=_storage(s.repo))


@router.get("/listings/{listing_id}", response_model=ListingResponse, responses={**E404, 503: {"model": ErrorResponse}},
            summary="Fetch a listing and its latest stored assessment")
def get_listing(listing_id: str, request: Request) -> ListingResponse:
    s = request.app.state
    try:
        rec = s.repo.get_listing(listing_id)
    except RepositoryError:
        raise _err(503, ErrorCode.STORAGE_UNAVAILABLE, "Listing storage is unavailable")
    if rec is None:
        raise _err(404, ErrorCode.LISTING_NOT_FOUND, "No such listing")
    return _listing_response(s, rec)


@router.get("/review-queue", response_model=QueueResponse, responses={**E422, 503: {"model": ErrorResponse}},
            summary="Review queue — persistent with SQLite; preview with STUB storage",
            description="Assessed listings whose review_state is NEEDS_REVIEW or HIGH_PRIORITY, from the configured repository "
                        "(READY excluded). Filters: `state`; `sort` = priority (default) | severity | oldest | newest; "
                        "`limit` 1..200; `offset` >= 0. Ordering is deterministic (ties broken by assessed_at then listing_id). "
                        "Items include suggested_fixes + suggestion_views. Storage durability is reported separately; states, ranking "
                        "and policy depend on the configured profile; historical assessments retain their original outcome.")
def review_queue(request: Request, state: Optional[ReviewState] = None, sort: QueueSort = QueueSort.PRIORITY,
                 limit: int = 50, offset: int = 0, lifecycle: str = "awaiting") -> QueueResponse:
    s = request.app.state
    try:
        page = ReviewQueueService(s.repo).page(state, sort, limit, offset, lifecycle)
    except RepositoryError:
        raise _err(503, ErrorCode.STORAGE_UNAVAILABLE, "Review queue storage is unavailable")
    except ValueError as e:
        raise HTTPException(status_code=422, detail={"code": ErrorCode.INVALID_QUEUE_FILTER.value, "message": str(e)})
    return QueueResponse(mode=_mode(s), banner=s.banner, review_policy_status=s.settings.review_policy.policy_status,
                         queue_status="SQLITE_DURABLE" if s.repo.durable else "STUB_NON_DURABLE_DEMO",
                         note=("Persistent review queue; provider and policy limitations still apply." if s.repo.durable else
                               "Demonstration view over the in-memory stub store; not the final persistent review queue."),
                         state_filter=state.value if state else None, total=len(page.items),
                         total_matching=page.total_matching, limit=limit, offset=offset, sort=sort.value,
                         has_more=page.has_more, scan_truncated=page.scan_truncated,
                         items=[_listing_response(s, r) for r in page.items], resolutions=page.resolutions, storage=_storage(s.repo))


@router.get("/listings/{listing_id}/decisions", response_model=DecisionHistoryResponse,
            responses={**E404, 503: {"model": ErrorResponse}}, summary="Read persisted seller decisions and effective suggestion statuses")
def decision_history(listing_id: str, request: Request) -> DecisionHistoryResponse:
    s = request.app.state
    try:
        rec = s.repo.get_listing(listing_id)
        if rec is None:
            raise _err(404, ErrorCode.LISTING_NOT_FOUND, "No such listing")
        decisions = s.repo.get_seller_decisions(listing_id)
    except RepositoryError:
        raise _err(503, ErrorCode.STORAGE_UNAVAILABLE, "Seller decision storage is unavailable")
    effective = {f.suggestion_id: f.status for f in rec.suggested_fixes}
    for d in decisions:
        effective[d.suggestion_id] = TARGET[d.choice]
    return DecisionHistoryResponse(listing_id=listing_id, decisions=decisions, effective_status=effective, storage=_storage(s.repo))


@router.post("/listings/{listing_id}/decisions", response_model=DecisionResponse, responses={**E422, **E404, **E501, 409: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
             status_code=201,
             summary="Seller decision — SQLite persists; STUB storage returns 501",
             description="Order of checks: body validation (422 INVALID_SELLER_DECISION) -> path/body listing_id (422) -> listing "
                         "exists (404 LISTING_NOT_FOUND) -> suggestion exists (404 SUGGESTION_NOT_FOUND) -> not already decided "
                         "(409 SUGGESTION_ALREADY_DECIDED) -> EDIT must change the text (422) -> SQLite 201 or STUB storage **501 PERSISTENCE_NOT_IMPLEMENTED**. "
                         "The 501 body's `details[0]` states the decision was valid and the suggestion status it WOULD get; "
                         "With STUB storage nothing is saved. SQLite records an append-only decision; neither mode publishes or changes the original listing.")
def post_decision(listing_id: str, decision: SellerDecision, request: Request):
    s = request.app.state
    if decision.listing_id != listing_id:
        raise HTTPException(status_code=422, detail={"code": ErrorCode.INVALID_SELLER_DECISION.value,
                                                     "message": "listing_id in path and body differ"})
    try:
        rec = s.repo.get_listing(listing_id)
    except RepositoryError:
        raise _err(503, ErrorCode.STORAGE_UNAVAILABLE, "Listing storage is unavailable")
    if rec is None:
        raise _err(404, ErrorCode.LISTING_NOT_FOUND, "No such listing")
    try:
        plan = plan_decision(rec, decision, s.repo.get_seller_decisions(listing_id))
    except RepositoryError:
        raise _err(503, ErrorCode.STORAGE_UNAVAILABLE, "Seller decision storage is unavailable")
    except DecisionError as e:
        raise HTTPException(status_code=e.status, detail={"code": e.code.value, "message": e.message})
    if s.repo.durable:
        try:
            save_once = getattr(s.repo, "save_seller_decision_once", None)
            if save_once is not None:
                persisted_replay = save_once(decision)
            else:
                s.repo.save_seller_decision(decision)
                persisted_replay = plan.replay
        except DecisionConflictError:
            raise _err(409, ErrorCode.SUGGESTION_ALREADY_DECIDED, "Decision conflicts with an existing decision")
        except RepositoryError as exc:
            from ..repositories.sqlite_repository import SuggestionNotFoundError
            if isinstance(exc, SuggestionNotFoundError):
                raise _err(404, ErrorCode.SUGGESTION_NOT_FOUND, "Suggestion is no longer current")
            raise _err(503, ErrorCode.STORAGE_UNAVAILABLE, "Seller decision could not be stored")
        return {"decision_id": decision.decision_id, "listing_id": listing_id,
                "suggestion_id": plan.suggestion_id, "choice": decision.choice.value,
                "suggestion_status": plan.new_status.value, "persisted": True,
                "published": False, "replay": persisted_replay}
    raise HTTPException(status_code=501, detail={
        "code": ErrorCode.PERSISTENCE_NOT_IMPLEMENTED.value,
        "message": "Seller decision persistence is not implemented yet; nothing was saved.",
        "planned_for": "2026-11-27 (M4 route + M2 SQLite repository)",
        "details": [{"decision_valid": True, "persisted": False, "published": False, "replay": plan.replay,
                     "suggestion_id": plan.suggestion_id, "would_set_suggestion_status": plan.new_status.value}]})


@router.post("/listings/{listing_id}/reassessments", response_model=AssessResponse,
             summary="Recheck a saved title and persist its link to the original assessment")
def reassess_saved_title(listing_id: str, body: ReassessmentRequest, request: Request, response: Response):
    s = request.app.state
    repo = s.repo
    if not repo.durable or not hasattr(repo, "record_reassessment"):
        raise _err(501, ErrorCode.PERSISTENCE_NOT_IMPLEMENTED, "Linked reassessment requires SQLite storage")
    try:
        original, before_id, title = repo.reassessment_source(listing_id, body.decision_id)
        corrected = ListingInput.model_validate({**original.model_dump(), "listing_id": "LST-"+uuid.uuid4().hex[:12], "seller_title": title})
        result = assess(corrected, request, response)
        repo.record_reassessment(original, before_id, corrected, body.decision_id)
        return result
    except ListingNotFoundError:
        raise _err(404, ErrorCode.LISTING_NOT_FOUND, "No such listing")
    except ValueError as exc:
        raise HTTPException(422, detail={"code": "INVALID_REASSESSMENT", "message": str(exc)}) from exc
    except RepositoryError:
        raise _err(503, ErrorCode.STORAGE_UNAVAILABLE, "Reassessment link could not be saved; original review remains open")


@router.get("/listings/{listing_id}/reassessments/latest", summary="Read the latest persisted linked recheck")
def latest_reassessment(listing_id: str, request: Request):
    s = request.app.state
    reader = getattr(s.repo, "latest_reassessment", None)
    if reader is None or not s.repo.durable:
        return {"comparison": None}
    try:
        link = reader(listing_id)
        if link is None:
            return {"comparison": None}
        before, after, decision_id = link
        return {"comparison": {"before": _listing_response(s, before), "after": _listing_response(s, after), "decision_id": decision_id}}
    except RepositoryError:
        raise _err(503, ErrorCode.STORAGE_UNAVAILABLE, "Reassessment history is unavailable")


@router.get('/quality-analytics', summary='Read-only aggregate counts for current assessments and recorded decisions')
def quality_analytics(request: Request):
    s = request.app.state
    reader = getattr(s.repo, 'quality_analytics', None)
    if reader is None:
        raise _err(501, ErrorCode.PERSISTENCE_NOT_IMPLEMENTED, 'Analytics requires SQLite storage')
    try:
        return reader(_mode(s).value)
    except RepositoryError:
        raise _err(503, ErrorCode.STORAGE_UNAVAILABLE, 'Analytics storage is unavailable')
