"""Day 4 — seller decision preparation tests 37-43. Nothing is persisted/published; the route validates, plans, answers 501."""
import pytest
from fastapi.testclient import TestClient

from app.enums import DecisionChoice as D, ErrorCode, SuggestionStatus
from app.main import create_app
from app.repositories.interfaces import ListingRecord
from app.schemas import ListingInput, SellerDecision, SuggestedFix
from app.services.decision_service import DecisionError, plan_decision
from tests.conftest import listing_payload
from tests.day4_helpers import NOW


@pytest.fixture
def ctx():
    c = TestClient(create_app())
    body = c.post("/assess", json=listing_payload("DEMO-LST-002")).json()
    return c, body["suggested_fixes"][0], body


def dec(sid, choice="ACCEPT", lid="DEMO-LST-002", did="D1", text=None):
    d = {"decision_id": did, "listing_id": lid, "suggestion_id": sid, "choice": choice, "decided_at": "2026-11-19T10:00:00+00:00"}
    if text is not None:
        d["edited_text"] = text
    return d


@pytest.mark.parametrize("choice,text,status", [("ACCEPT", None, "ACCEPTED"), ("EDIT", "DEMO Navy Blue Summer Dress", "EDITED"), ("IGNORE", None, "IGNORED")])
def test_37_38_39_valid_decisions_are_planned_but_not_persisted(ctx, choice, text, status):
    c, fix, _ = ctx
    r = c.post("/listings/DEMO-LST-002/decisions", json=dec(fix["suggestion_id"], choice, text=text))
    assert r.status_code == 501 and r.json()["error"]["code"] == "PERSISTENCE_NOT_IMPLEMENTED"
    d = r.json()["error"]["details"][0]
    assert d == {"decision_valid": True, "persisted": False, "published": False, "replay": False,
                 "suggestion_id": fix["suggestion_id"], "would_set_suggestion_status": status}
    assert "nothing was saved" in r.json()["error"]["message"]


def test_edit_validation(ctx):
    c, fix, _ = ctx
    assert c.post("/listings/DEMO-LST-002/decisions", json=dec(fix["suggestion_id"], "EDIT")).json()["error"]["code"] == "INVALID_SELLER_DECISION"
    assert c.post("/listings/DEMO-LST-002/decisions", json=dec(fix["suggestion_id"], "EDIT", text="   ")).status_code == 422
    same = c.post("/listings/DEMO-LST-002/decisions", json=dec(fix["suggestion_id"], "EDIT", text=fix["original_text"]))
    assert same.status_code == 422 and same.json()["error"]["code"] == "INVALID_SELLER_DECISION"
    assert c.post("/listings/DEMO-LST-002/decisions", json=dec(fix["suggestion_id"], "EDIT", text="x" * 301)).status_code == 422


def test_accept_and_ignore_must_not_carry_text(ctx):
    c, fix, _ = ctx
    for ch in ("ACCEPT", "IGNORE"):
        assert c.post("/listings/DEMO-LST-002/decisions", json=dec(fix["suggestion_id"], ch, text="x")).json()["error"]["code"] == "INVALID_SELLER_DECISION"


def test_40_unknown_suggestion_id(ctx):
    c, _, _ = ctx
    r = c.post("/listings/DEMO-LST-002/decisions", json=dec("SUG-doesnotexist00000000"))
    assert r.status_code == 404 and r.json()["error"]["code"] == "SUGGESTION_NOT_FOUND"


def test_41_missing_listing_and_id_conflicts(ctx):
    c, fix, _ = ctx
    r = c.post("/listings/NOPE/decisions", json=dec(fix["suggestion_id"], lid="NOPE"))
    assert r.status_code == 404 and r.json()["error"]["code"] == "LISTING_NOT_FOUND"
    r = c.post("/listings/DEMO-LST-003/decisions", json=dec(fix["suggestion_id"]))          # path != body
    assert r.status_code == 422 and r.json()["error"]["code"] == "INVALID_SELLER_DECISION"
    for bad in ({"choice": "PUBLISH"}, {"choice": "accept"}, {"decided_at": "2026-11-19T10:00:00"}, {"decision_id": " "}):
        assert c.post("/listings/DEMO-LST-002/decisions", json={**dec(fix["suggestion_id"]), **bad}).status_code == 422


def test_42_persistence_unsupported_is_truthful_and_nothing_changes(ctx):
    c, fix, _ = ctx
    r = c.post("/listings/DEMO-LST-002/decisions", json=dec(fix["suggestion_id"]))
    assert r.status_code == 501 and r.status_code != 201
    assert c.app.state.repo.get_seller_decisions("DEMO-LST-002") == []
    got = c.get("/listings/DEMO-LST-002").json()
    assert got["suggested_fixes"][0]["status"] == "PROPOSED" and got["suggestion_views"][0]["status"] == "PROPOSED"


def test_43_no_automatic_publication(ctx):
    c, fix, _ = ctx
    c.post("/listings/DEMO-LST-002/decisions", json=dec(fix["suggestion_id"], "ACCEPT"))
    stored = c.get("/listings/DEMO-LST-002").json()
    assert stored["listing"]["seller_title"] == "DEMO Red Summer Dress"                       # original seller text untouched
    assert stored["suggested_fixes"][0]["original_text"] == "DEMO Red Summer Dress"
    assert c.post("/listings/DEMO-LST-002/decisions", json=dec(fix["suggestion_id"])).json()["error"]["details"][0]["published"] is False


# ---- plan_decision (pure) incl. future conflict / idempotency contract -------------------------------------
def rec_with(fix_status=SuggestionStatus.PROPOSED, template="COLOR_CONFLICT_REPLACE_V1"):
    li = ListingInput(listing_id="L1", product_id="P", image_path_or_upload_ref="upload://x", seller_title="Red Dress")
    fx = SuggestedFix(suggestion_id="S1", listing_id="L1", field="COLOR", original_text="Red Dress", proposed_text="Blue Dress",
                      reason_code="COLOR_CONFLICT", template_id=template, status=fix_status)
    return ListingRecord(listing=li, suggested_fixes=[fx])


def sd(choice=D.ACCEPT, did="D1", text=None):
    return SellerDecision(decision_id=did, listing_id="L1", suggestion_id="S1", choice=choice, edited_text=text, decided_at=NOW)


def test_plan_status_mapping_and_title_after():
    r = rec_with()
    p = plan_decision(r, sd(D.ACCEPT)); assert (p.new_status, p.seller_title_after, p.published) == (SuggestionStatus.ACCEPTED, "Blue Dress", False)
    p = plan_decision(r, sd(D.EDIT, text="Navy Dress")); assert (p.new_status, p.seller_title_after) == (SuggestionStatus.EDITED, "Navy Dress")
    p = plan_decision(r, sd(D.IGNORE)); assert (p.new_status, p.seller_title_after) == (SuggestionStatus.IGNORED, None)


def test_accepting_a_review_note_changes_no_text():
    r = rec_with(template="COLOR_CONFLICT_REVIEW_V1")
    assert plan_decision(r, sd(D.ACCEPT)).seller_title_after is None


def test_future_conflicts_and_idempotency():
    r = rec_with()
    same = sd(D.ACCEPT)
    assert plan_decision(r, same, [same]).replay is True                                 # identical replay = no-op
    with pytest.raises(DecisionError) as e:
        plan_decision(r, sd(D.IGNORE, did="D2"), [same])
    assert (e.value.status, e.value.code) == (409, ErrorCode.SUGGESTION_ALREADY_DECIDED)
    with pytest.raises(DecisionError) as e:
        plan_decision(rec_with(SuggestionStatus.ACCEPTED), sd(D.IGNORE))
    assert e.value.status == 409
    with pytest.raises(DecisionError) as e:
        plan_decision(r, SellerDecision(decision_id="D9", listing_id="L1", suggestion_id="NOPE", choice=D.IGNORE, decided_at=NOW))
    assert (e.value.status, e.value.code) == (404, ErrorCode.SUGGESTION_NOT_FOUND)


def test_api_conflict_when_a_repository_already_holds_a_decision(ctx):
    c, fix, _ = ctx
    prior = SellerDecision(decision_id="PRIOR", listing_id="DEMO-LST-002", suggestion_id=fix["suggestion_id"], choice=D.IGNORE, decided_at=NOW)
    c.app.state.repo.save_seller_decision(prior)                         # simulates Member 2's future persistence
    r = c.post("/listings/DEMO-LST-002/decisions", json=dec(fix["suggestion_id"], "ACCEPT", did="D2"))
    assert r.status_code == 409 and r.json()["error"]["code"] == "SUGGESTION_ALREADY_DECIDED"
    replay = c.post("/listings/DEMO-LST-002/decisions", json={**dec(fix["suggestion_id"], "IGNORE", did="PRIOR")})
    assert replay.status_code == 501 and replay.json()["error"]["details"][0]["replay"] is True
