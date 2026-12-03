"""Reusable behavioural contract for ANY ListingRepository (hand this to Member 2).
Usage in M2's test file:
    from tests.repository_contract import run_repository_contract
    def test_sqlite_repo(tmp_path): run_repository_contract(lambda: SqliteRepository(tmp_path / "t.db"))
"""
from datetime import datetime, timezone

import pytest

from app.enums import DecisionChoice, ReviewState, Severity, AttributeName
from app.repositories.interfaces import DecisionConflictError, ListingNotFoundError, ListingRepository
from app.providers.mock_cv import MockCVProvider
from app.providers.mock_nlp import MockNLPProvider, StubMismatchProvider
from app.schemas import ListingInput, SellerDecision, SuggestedFix
from app.services.mock_assessment import run_stub_assessment

NOW = datetime(2026, 11, 17, tzinfo=timezone.utc)


def _listing(lid, title="DEMO Red Summer Dress"):
    return ListingInput(listing_id=lid, product_id="P-" + lid, image_path_or_upload_ref="upload://x.jpg", seller_title=title)


def _assessed(lid):
    l = _listing(lid)
    return l, run_stub_assessment(l, MockCVProvider(), MockNLPProvider(), StubMismatchProvider(), now=NOW).assessment


def _decision(lid, did="D1", choice=DecisionChoice.ACCEPT, text=None):
    return SellerDecision(decision_id=did, listing_id=lid, suggestion_id="S1", choice=choice, edited_text=text, decided_at=NOW)


def run_repository_contract(factory):
    repo = factory()
    assert isinstance(repo, ListingRepository)
    assert isinstance(repo.durable, bool)
    # missing records -> None / [] (never raise)
    assert repo.get_listing("NOPE") is None and repo.get_assessment("NOPE") is None
    assert repo.get_seller_decisions("NOPE") == [] and repo.list_review_queue() == []
    # writes referencing unknown listing raise ListingNotFoundError
    l, a = _assessed("DEMO-LST-002")
    with pytest.raises(ListingNotFoundError):
        repo.save_assessment(a)
    with pytest.raises(ListingNotFoundError):
        repo.save_seller_decision(_decision("DEMO-LST-002"))
    # save/get round trip, upsert
    repo.save_listing(l); repo.save_listing(l)
    assert repo.get_listing("DEMO-LST-002").listing == l and repo.get_listing("DEMO-LST-002").assessment is None
    fix = SuggestedFix(suggestion_id="S1", listing_id="DEMO-LST-002", field=AttributeName.COLOR,
                       original_text="Red Summer Dress", proposed_text="Blue Summer Dress",
                       reason_code="COLOR_CONFLICT", template_id="TPL-COLOR-1")
    repo.save_assessment(a, [fix])
    assert repo.get_assessment("DEMO-LST-002") == a
    assert repo.get_listing("DEMO-LST-002").assessment == a
    # queue: NEEDS_REVIEW listed, READY excluded, state filter, paging
    l1, a1 = _assessed("DEMO-LST-001")
    repo.save_listing(l1); repo.save_assessment(a1)
    assert a1.review_state == ReviewState.READY and a.review_state != ReviewState.READY
    ids = [r.listing.listing_id for r in repo.list_review_queue()]
    assert ids == ["DEMO-LST-002"]
    assert repo.list_review_queue(state=ReviewState.HIGH_PRIORITY) == []
    assert repo.list_review_queue(limit=1, offset=1) == []
    # decisions: append-only, idempotent by decision_id, conflict on changed content
    d = _decision("DEMO-LST-002")
    repo.save_seller_decision(d); repo.save_seller_decision(d)
    assert repo.get_seller_decisions("DEMO-LST-002") == [d]
    with pytest.raises(DecisionConflictError):
        repo.save_seller_decision(_decision("DEMO-LST-002", choice=DecisionChoice.EDIT, text="x"))
    d2 = _decision("DEMO-LST-002", did="D2", choice=DecisionChoice.IGNORE)
    repo.save_seller_decision(d2)
    assert [x.decision_id for x in repo.get_seller_decisions("DEMO-LST-002")] == ["D1", "D2"]


def run_ordering_and_paging_contract(factory):
    """Ordering/pagination contract (PROPOSED): HIGH_PRIORITY first, then oldest assessed_at, then listing_id."""
    from datetime import timedelta
    repo = factory()
    items = [("DEMO-LST-002", NOW + timedelta(minutes=5), None), ("DEMO-LST-003", NOW + timedelta(minutes=1), None),
             ("DEMO-LST-005", NOW + timedelta(minutes=9), ReviewState.HIGH_PRIORITY)]
    for lid, ts, forced in items:
        l, a = _assessed(lid)
        upd = {"assessed_at": ts}
        if forced:
            upd.update(review_state=forced, overall_severity=Severity.CRITICAL)  # model_copy bypasses validation (test data only)
        repo.save_listing(l)
        fix = SuggestedFix(suggestion_id=f"S1-{lid}", listing_id=lid, field=AttributeName.COLOR,
                           original_text="Red Summer Dress", proposed_text="Blue Summer Dress",
                           reason_code="COLOR_CONFLICT", template_id="TPL-COLOR-1")
        repo.save_assessment(a.model_copy(update=upd), [fix])
    ids = [r.listing.listing_id for r in repo.list_review_queue()]
    assert ids == ["DEMO-LST-005", "DEMO-LST-003", "DEMO-LST-002"]
    assert [r.listing.listing_id for r in repo.list_review_queue(limit=2)] == ids[:2]
    assert [r.listing.listing_id for r in repo.list_review_queue(limit=2, offset=2)] == ids[2:]
    assert [r.listing.listing_id for r in repo.list_review_queue(state=ReviewState.NEEDS_REVIEW)] == ["DEMO-LST-003", "DEMO-LST-002"]
    for bad in (dict(limit=0), dict(limit=201), dict(offset=-1)):
        with pytest.raises(ValueError):
            repo.list_review_queue(**bad)
    # decisions ordered by decided_at regardless of insertion order
    lid = "DEMO-LST-002"
    late = SellerDecision(decision_id="LATE", listing_id=lid, suggestion_id="S1-DEMO-LST-002", choice=DecisionChoice.IGNORE,
                          decided_at=NOW + timedelta(hours=2))
    early = SellerDecision(decision_id="EARLY", listing_id=lid, suggestion_id="S1-DEMO-LST-002", choice=DecisionChoice.IGNORE,
                           decided_at=NOW + timedelta(hours=1))
    repo.save_seller_decision(late); repo.save_seller_decision(early)
    assert [d.decision_id for d in repo.get_seller_decisions(lid)] == ["EARLY", "LATE"]
