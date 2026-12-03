"""Day 4 — review queue tests 29-36 (stub, in-memory, NOT durable)."""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.enums import ReviewState as R, Severity
from app.main import create_app
from app.repositories.memory_stub import InMemoryStubRepository
from app.services.review_queue import QueueSort, ReviewQueueService
from tests.conftest import listing_payload
from tests.day4_helpers import NOW


def make_client():
    n = {"i": 0}
    def clock():
        n["i"] += 1
        return NOW + timedelta(minutes=n["i"])        # every assessment gets a later timestamp
    app = create_app(clock=clock)
    return TestClient(app), app


def seed(c, ids):
    for lid in ids:
        assert c.post("/assess", json=listing_payload(lid)).status_code == 200


def ids_of(resp): return [i["listing"]["listing_id"] for i in resp.json()["items"]]


def test_29_retrieve_review_items_with_suggestions():
    c, _ = make_client(); seed(c, ["DEMO-LST-001", "DEMO-LST-002", "DEMO-LST-003"])
    q = c.get("/review-queue").json()
    assert {i["listing"]["listing_id"] for i in q["items"]} == {"DEMO-LST-002", "DEMO-LST-003"}          # READY excluded
    it = next(i for i in q["items"] if i["listing"]["listing_id"] == "DEMO-LST-002")
    assert it["suggested_fixes"][0]["status"] == "PROPOSED" and it["suggestion_views"][0]["kind"] == "REPLACEMENT"
    assert it["assessment"]["review_state"] == "NEEDS_REVIEW"


def test_30_filter_by_state():
    c, app = make_client(); seed(c, ["DEMO-LST-002", "DEMO-LST-003"])
    a = app.state.repo.get_assessment("DEMO-LST-003")
    app.state.repo.save_assessment(a.model_copy(update={"review_state": R.HIGH_PRIORITY, "overall_severity": Severity.CRITICAL}))   # test data
    assert ids_of(c.get("/review-queue?state=HIGH_PRIORITY")) == ["DEMO-LST-003"]
    assert ids_of(c.get("/review-queue?state=NEEDS_REVIEW")) == ["DEMO-LST-002"]


def test_31_ordering_by_priority_then_severity_then_age():
    c, app = make_client(); seed(c, ["DEMO-LST-002", "DEMO-LST-003", "DEMO-FAIL-CV", "DEMO-LST-005"])
    repo = app.state.repo
    repo.save_assessment(repo.get_assessment("DEMO-LST-005").model_copy(update={"review_state": R.HIGH_PRIORITY, "overall_severity": Severity.CRITICAL}))
    got = ids_of(c.get("/review-queue"))
    assert got[0] == "DEMO-LST-005"                                              # HIGH_PRIORITY first
    nr = got[1:]
    sev = {i["listing"]["listing_id"]: i["assessment"]["overall_severity"] for i in c.get("/review-queue").json()["items"]}
    assert [sev[x] for x in nr] == sorted([sev[x] for x in nr], key=lambda s: {"MAJOR": 0, "UNKNOWN": 1}[s])   # MAJOR before UNKNOWN
    assert ids_of(c.get("/review-queue?sort=oldest")) == sorted(got, key=lambda x: ["DEMO-LST-002", "DEMO-LST-003", "DEMO-FAIL-CV", "DEMO-LST-005"].index(x))
    assert ids_of(c.get("/review-queue?sort=newest")) == list(reversed(ids_of(c.get("/review-queue?sort=oldest"))))
    assert ids_of(c.get("/review-queue?sort=severity"))[0] == "DEMO-LST-005"


def test_32_empty_queue():
    c, _ = make_client()
    q = c.get("/review-queue").json()
    assert q["items"] == [] and q["total"] == 0 and q["total_matching"] == 0 and q["has_more"] is False
    seed(c, ["DEMO-LST-001"])                                                    # only READY listings
    assert c.get("/review-queue").json()["total_matching"] == 0


def test_33_unknown_listing():
    c, _ = make_client()
    assert c.get("/listings/NOPE").json()["error"]["code"] == "LISTING_NOT_FOUND"
    assert ids_of(c.get("/review-queue")) == []


def test_34_pagination_boundaries_and_determinism():
    c, _ = make_client(); seed(c, ["DEMO-LST-002", "DEMO-LST-003", "DEMO-FAIL-CV", "DEMO-FAIL-NLP", "DEMO-LST-005"])
    full = ids_of(c.get("/review-queue?limit=200"))
    assert len(full) == 5
    pages = [ids_of(c.get(f"/review-queue?limit=2&offset={o}")) for o in (0, 2, 4)]
    assert sum(pages, []) == full and [len(p) for p in pages] == [2, 2, 1]        # stable, no overlap
    q = c.get("/review-queue?limit=2&offset=0").json()
    assert q["has_more"] is True and q["total_matching"] == 5 and q["total"] == 2 and q["limit"] == 2 and q["offset"] == 0
    assert c.get("/review-queue?limit=2&offset=4").json()["has_more"] is False
    beyond = c.get("/review-queue?offset=99").json()
    assert beyond["items"] == [] and beyond["total_matching"] == 5
    assert c.get("/review-queue?limit=200").status_code == 200
    assert ids_of(c.get("/review-queue?limit=2&offset=2")) == pages[1]            # repeatable


@pytest.mark.parametrize("qs", ["state=READY", "state=BOGUS", "sort=BOGUS", "limit=0", "limit=201", "offset=-1", "limit=abc"])
def test_35_invalid_filters_give_structured_422(qs):
    c, _ = make_client()
    r = c.get(f"/review-queue?{qs}")
    assert r.status_code == 422 and r.json()["error"]["code"] == "INVALID_QUEUE_FILTER" and "Traceback" not in r.text


def test_36_no_false_persistence_claims():
    c, _ = make_client(); seed(c, ["DEMO-LST-002"])
    q = c.get("/review-queue").json()
    assert q["storage"]["durable"] is False and q["queue_status"] == "STUB_NON_DURABLE_DEMO" and q["mode"] == "STUB"
    assert q["review_policy_status"] == "PROPOSED" and "not the final" in q["note"].lower()
    assert q["items"][0]["storage"]["durable"] is False


def test_service_is_bounded_and_validates():
    repo = InMemoryStubRepository()
    svc = ReviewQueueService(repo, max_scan=3)
    with pytest.raises(ValueError):
        svc.page(state=R.READY)
    with pytest.raises(ValueError):
        svc.page(limit=0)
    c, app = make_client(); seed(c, ["DEMO-LST-002", "DEMO-LST-003", "DEMO-FAIL-CV", "DEMO-FAIL-NLP", "DEMO-LST-005"])
    page = ReviewQueueService(app.state.repo, max_scan=3).page()
    assert page.scan_truncated is True and len(page.items) == 3
    assert [s.value for s in QueueSort] == ["priority", "severity", "oldest", "newest"]


def test_queue_does_not_change_review_states():
    c, app = make_client(); seed(c, ["DEMO-LST-002"])
    before = app.state.repo.get_assessment("DEMO-LST-002")
    c.get("/review-queue?sort=newest"); c.get("/review-queue?state=NEEDS_REVIEW")
    assert app.state.repo.get_assessment("DEMO-LST-002") == before
