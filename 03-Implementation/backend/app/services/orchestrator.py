"""AssessmentOrchestrator — the single assessment engine (Day 3).

ListingInput -> validate -> [CV || NLP] (bounded timeouts, adapter-validated) -> Mismatch -> ReviewPolicy.evaluate
-> ListingAssessment (+ execution metadata). Pure Python: no HTTP, no storage (the router persists the result via the
repository adapter). Providers, policy, clock and timer are injected; no dependency on any mock implementation.
STUB vs REAL is derived from provider metadata, never assumed.
"""
from __future__ import annotations

import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Iterable, Optional

from ..config import ReviewDecision, ReviewPolicy
from ..enums import (CONTRACT_VERSION, AttributeName, ErrorCode, MismatchStatus as S, PredictionState, ProcessingMode,
                     Severity, SuggestionStatus)
from ..logging_utils import log_event
from ..providers.adapters import ProviderIssue, call_provider, _run_bounded
from ..providers.interfaces import CVProvider, MismatchProvider, NLPProvider
from .suggestion_engine import Skipped, SuggestedFixEngine
from ..schemas import (ListingAssessment, ListingInput, MismatchFinding, MismatchReport, ProviderMeta, SuggestedFix,
                       TextClaims, VisualEvidence)

FALLBACK_META = ProviderMeta(provider_name="assessment_fallback", mode=ProcessingMode.STUB, is_stub=True,
                             note="Fallback report produced because a provider failed")


class InvalidListingError(ValueError):
    """The listing failed re-validation inside the orchestrator (e.g. built with model_construct)."""


@dataclass(frozen=True)
class StepRecord:
    name: str                       # validate_input | cv | nlp | mismatch | policy
    status: str                     # OK | FAILED | SKIPPED
    duration_ms: Optional[float] = None   # measured with the injected timer; None when not run
    error_code: Optional[str] = None


@dataclass
class AssessmentResult:
    visual_evidence: Optional[VisualEvidence]
    text_claims: Optional[TextClaims]
    mismatch_report: MismatchReport
    assessment: ListingAssessment
    suggested_fixes: list[SuggestedFix]
    issues: list[ProviderIssue] = field(default_factory=list)
    request_id: str = ""
    steps: list[StepRecord] = field(default_factory=list)
    duration_ms: float = 0.0
    decision: Optional[ReviewDecision] = None
    provider_status: dict[str, dict] = field(default_factory=dict)
    mode: ProcessingMode = ProcessingMode.STUB
    unsupported_type_downgraded: bool = False
    suggestion_skipped: list[Skipped] = field(default_factory=list)       # why no (or only a review-note) suggestion
    suggestion_issues: list[ProviderIssue] = field(default_factory=list)  # NON-FATAL suggestion-engine problems


AssessmentBundle = AssessmentResult  # Day-1/2 name kept for compatibility


def _fallback_report(listing_id: str) -> MismatchReport:
    return MismatchReport(
        listing_id=listing_id, rule_version="STUB-FALLBACK-0", provider_meta=FALLBACK_META,
        attributes=[MismatchFinding(name=n, status=S.UNDETERMINED, reason_code="PROVIDER_FAILURE",
                                    severity=Severity.UNKNOWN) for n in AttributeName])


class AssessmentOrchestrator:
    def __init__(self, cv: CVProvider, nlp: NLPProvider, mismatch: MismatchProvider,
                 policy: ReviewPolicy | None = None, clock: Callable[[], datetime] | None = None,
                 timer: Callable[[], float] | None = None, timeout: Optional[float] = 10.0,
                 supported_product_types: Optional[Iterable[str]] = None,
                 suggestion_engine: Optional[SuggestedFixEngine] = None) -> None:
        self.cv, self.nlp, self.mismatch = cv, nlp, mismatch
        self.suggestions = suggestion_engine or SuggestedFixEngine()
        self.policy = policy or ReviewPolicy()
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.timer = timer or time.perf_counter
        self.timeout = timeout
        self.supported = frozenset(t.lower() for t in supported_product_types) if supported_product_types else None

    # ---- helpers -------------------------------------------------------------------------
    def _timed(self, kind, provider, fn, model, lid):
        t0 = self.timer()
        out, issue = call_provider(kind, provider, fn, model, lid, timeout=self.timeout)
        return out, issue, round((self.timer() - t0) * 1000, 3)

    def _downgrade_unsupported(self, v: VisualEvidence) -> tuple[VisualEvidence, bool]:
        """Unsupported category -> treated as UNKNOWN (never a confirmed type) and flagged. Only active when a
        supported set is configured (final categories OPEN, D-05)."""
        if self.supported is None or v.type_state != PredictionState.PREDICTED:
            return v, False
        if v.predicted_type.lower() in self.supported:
            return v, False
        d = v.model_dump()
        d.update(predicted_type=None, type_confidence=None, type_state=PredictionState.UNKNOWN)
        d["image_flags"] = sorted(set(d["image_flags"]) | {"UNSUPPORTED_PRODUCT_TYPE"})
        return VisualEvidence.model_validate(d), True

    # ---- main ----------------------------------------------------------------------------
    def assess(self, listing: ListingInput, request_id: Optional[str] = None, image_quality_flags=()) -> AssessmentResult:
        t_start = self.timer()
        rid = request_id or uuid.uuid4().hex[:16]
        try:
            listing = ListingInput.model_validate(listing.model_dump())
        except Exception as e:  # noqa: BLE001
            raise InvalidListingError("listing failed validation") from e
        lid = listing.listing_id
        steps = [StepRecord("validate_input", "OK", 0.0)]

        with ThreadPoolExecutor(max_workers=2, thread_name_prefix="assess") as ex:
            f_cv = ex.submit(self._timed, "CV", self.cv, lambda: self.cv.predict(listing), VisualEvidence, lid)
            f_nlp = ex.submit(self._timed, "NLP", self.nlp, lambda: self.nlp.extract(listing), TextClaims, lid)
            visual, i_cv, d_cv = f_cv.result()
            text, i_nlp, d_nlp = f_nlp.result()
        steps += [StepRecord("cv", "FAILED" if i_cv else "OK", d_cv, i_cv.code.value if i_cv else None),
                  StepRecord("nlp", "FAILED" if i_nlp else "OK", d_nlp, i_nlp.code.value if i_nlp else None)]

        if visual is not None and image_quality_flags:
            visual = VisualEvidence.model_validate({**visual.model_dump(), "image_flags": sorted(set(visual.image_flags) | set(image_quality_flags))})
        # Optional readers have their own bounded budgets and cannot invalidate primary evidence.
        if visual is not None and i_cv is None and "IMAGE_EXPERIMENTAL_ELIGIBLE" in visual.image_flags:
            try:
                advisory = getattr(self.cv, "advisory", None)
                extra = _run_bounded(lambda: advisory(listing, visual), 7.0) if callable(advisory) else []
                visual = VisualEvidence.model_validate({**visual.model_dump(),
                    "image_flags": sorted(set(visual.image_flags) | set(extra))})
            except Exception:
                import logging
                logging.getLogger(__name__).exception("Optional vision failed; primary evidence retained")
                visual = visual.model_copy(update={"image_flags": sorted(set(visual.image_flags) | {"IMAGE_EXPERIMENTAL_VISION_UNAVAILABLE"})})
        downgraded = False
        canonical = getattr(self.mismatch, "mapping", None)
        if visual is not None and canonical is None:
            visual, downgraded = self._downgrade_unsupported(visual)

        report, i_mm = None, None
        if visual is not None and text is not None:
            prepared = []
            def compare():
                if canonical is None:
                    return self.mismatch.compare(visual, text)
                # Run adapter inside the same bounded provider/error boundary.
                v, t = canonical.normalize(visual, text)
                v, was_downgraded = self._downgrade_unsupported(v)
                scope_flags = set()
                if listing.seller_category is not None:
                    seller_type, scope_error = canonical.resolve(listing.seller_category, "type")
                    if scope_error:
                        scope_flags.add("SELLER_CATEGORY_UNRESOLVED")
                    elif v.predicted_type is not None and seller_type != v.predicted_type:
                        scope_flags.add("SELLER_CATEGORY_CONFLICT")
                if v.clip_type is not None:
                    clip_type, clip_error = canonical.resolve(v.clip_type, "type")
                    # A CLIP other/open-set preference is a scope signal, distinct from a legitimate master_5 other label.
                    if clip_error or clip_type == "other" or (v.predicted_type is not None and clip_type != v.predicted_type):
                        scope_flags.add("CLIP_SCOPE_DISAGREEMENT")
                if scope_flags:
                    # A disagreement with a *supported* seller category is review metadata,
                    # not a reason to erase independent CV evidence or hide a title conflict.
                    # Unresolved seller scope and visual open-set disagreement still guard
                    # the comparison, but retain the prediction and its original confidence.
                    if "SELLER_CATEGORY_UNRESOLVED" in scope_flags:
                        scope_flags.add("UNSUPPORTED_CATEGORY")
                    v = VisualEvidence.model_validate({**v.model_dump(),
                        "image_flags": sorted(set(v.image_flags) | scope_flags)})
                    was_downgraded |= bool(scope_flags & {"UNSUPPORTED_CATEGORY", "CLIP_SCOPE_DISAGREEMENT"})
                r = self.mismatch.compare_prepared(v, t)
                prepared.append((v, t, was_downgraded))
                return r
            report, i_mm, d_mm = self._timed("MISMATCH", self.mismatch, compare, MismatchReport, lid)
            if report is not None and prepared:
                visual, text, downgraded = prepared[0]
            steps.append(StepRecord("mismatch", "FAILED" if i_mm else "OK", d_mm, i_mm.code.value if i_mm else None))
        else:
            steps.append(StepRecord("mismatch", "SKIPPED"))
        issues = [i for i in (i_cv, i_nlp, i_mm) if i is not None]
        if report is None:
            report = _fallback_report(lid)

        flags = [i.flag for i in issues] + list(image_quality_flags)
        flags += [f"{f.name.value}_TEXT_CLAIM_ABSENT" for f in report.attributes if f.status == S.MISSING]
        flags += [f"{f.name.value}_{f.reason_code}" for f in report.attributes if f.status == S.UNDETERMINED]
        flags += [(x if x.startswith("IMAGE_") else f"IMAGE_{x}") for x in (visual.image_flags if visual else [])]
        if canonical is not None and visual and {"UNSUPPORTED_CATEGORY", "UNSUPPORTED_PRODUCT_TYPE"} & set(visual.image_flags):
            flags.append("UNSUPPORTED_CATEGORY")
        flags += [f"NLP_{x}" for x in (text.extraction_flags if text else [])]
        flags = sorted(set(flags))

        decision = self.policy.evaluate(report, flags, provider_failed=bool(issues))
        steps.append(StepRecord("policy", "OK", 0.0))
        assessment = ListingAssessment(
            listing_id=lid, mismatch_report=report, overall_severity=decision.overall_severity,
            inconsistency_level=decision.inconsistency_level, review_state=decision.review_state,
            evidence_flags=flags, assessed_at=self.clock(),
            mode=ProcessingMode.STUB if self._all_stub() else ProcessingMode.REAL)
        mm_skipped = steps[-2].status == "SKIPPED"
        fixes, skipped, s_issues = self._suggest(listing, visual, text, report, steps)
        status = {"cv": self._pstatus(self.cv, i_cv, visual is not None),
                  "nlp": self._pstatus(self.nlp, i_nlp, text is not None),
                  "mismatch": self._pstatus(self.mismatch, i_mm, not mm_skipped and i_mm is None)}
        total = round((self.timer() - t_start) * 1000, 3)
        result = AssessmentResult(
            visual_evidence=visual, text_claims=text, mismatch_report=report, assessment=assessment, suggested_fixes=fixes,
            issues=issues, request_id=rid, steps=steps, duration_ms=total, decision=decision,
            provider_status=status, mode=assessment.mode, unsupported_type_downgraded=downgraded,
            suggestion_skipped=skipped, suggestion_issues=s_issues)
        log_event("assessment_completed", request_id=rid, listing_id=lid, contract_version=CONTRACT_VERSION,
                  mode=assessment.mode.value, review_state=assessment.review_state.value,
                  provider_status={k: v["status"] for k, v in status.items()}, duration_ms=total,
                  error_codes=[i.code.value for i in issues], policy_id=decision.policy_id,
                  suggestion_count=len(fixes), suggestion_skip_codes=sorted({x.code.value for x in skipped}),
                  suggestion_issue_codes=[i.code.value for i in s_issues],
                  policy_status=decision.policy_status)
        return result

    def _suggest(self, listing, visual, text, report, steps):
        """Suggestion generation is NON-FATAL and never influences review_state (ReviewPolicy already decided)."""
        t0 = self.timer()
        try:
            res = self.suggestions.generate(listing, visual, text, report)
            fixes = [SuggestedFix.model_validate(f.model_dump()) for f in res.fixes]
            for f in fixes:
                if f.listing_id != listing.listing_id or f.status != SuggestionStatus.PROPOSED:
                    raise ValueError("suggestion not tied to the listing or not PROPOSED")
            steps.append(StepRecord("suggestions", "OK", round((self.timer() - t0) * 1000, 3)))
            return fixes, list(res.skipped), []
        except Exception:  # noqa: BLE001 - details deliberately not exposed
            issue = ProviderIssue("SUGGESTION", ErrorCode.SUGGESTION_GENERATION_FAILED, "SUGGESTION_GENERATION_FAILED",
                                  "Suggestion generation failed; the assessment itself is unaffected")
            steps.append(StepRecord("suggestions", "FAILED", round((self.timer() - t0) * 1000, 3),
                                    ErrorCode.SUGGESTION_GENERATION_FAILED.value))
            return [], [], [issue]

    def _all_stub(self) -> bool:
        return any(p.meta.is_stub for p in (self.cv, self.nlp, self.mismatch))

    @staticmethod
    def _pstatus(provider, issue: Optional[ProviderIssue], ok: bool) -> dict:
        return {"status": "OK" if (ok and issue is None) else ("FAILED" if issue else "NOT_RUN"),
                "mode": provider.meta.mode.value, "is_stub": provider.meta.is_stub,
                "error_code": issue.code.value if issue else None}
