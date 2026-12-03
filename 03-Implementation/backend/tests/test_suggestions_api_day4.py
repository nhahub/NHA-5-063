"""Day 4 — API + orchestrator integration of suggestions, regression and contract stability (tests 44-48)."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api_models import AssessResponse, ListingResponse, QueueResponse
from app.config import Settings, SuggestionConfig
from app.main import create_app
from app.providers.conformance import check_cv_provider, check_nlp_provider
from app.providers.mock_cv import MockCVProvider
from app.providers.mock_nlp import MockNLPProvider
from app.scenarios import SCENARIOS, check_scenario, listing_payload as sc_payload, run_scenario
from app.schemas import SEVEN_SCHEMAS, ListingInput
from app.services.orchestrator import AssessmentOrchestrator
from app.services.suggestion_engine import SuggestedFixEngine
from tests.conftest import listing_payload

ROOT = Path(__file__).resolve().parents[1]


def assess(c, lid, **kw):
    return c.post("/assess", json=listing_payload(lid, **kw)).json()


def test_assess_returns_eligible_suggestion_with_view_and_policy(client):
    b = assess(client, "DEMO-LST-002"); AssessResponse.model_validate(b)
    f, v = b["suggested_fixes"][0], b["suggestion_views"][0]
    assert f["proposed_text"] == "DEMO Blue Summer Dress" and f["status"] == "PROPOSED" and f["original_text"] == "DEMO Red Summer Dress"
    assert v["suggestion_id"] == f["suggestion_id"] and v["kind"] == "REPLACEMENT" and v["requires_seller_decision"] is True
    assert b["suggestion_policy"]["status"] == "PROPOSED" and b["suggestion_policy"]["allow_type_replacement"] is False
    assert b["storage"]["durable"] is False and b["mode"] == "STUB" and b["suggestion_issues"] == []
    assert "suggestions" in [s["name"] for s in b["execution"]["steps"]]


def test_ineligible_cases_return_no_suggestions_with_reasons(client):
    for lid, code in [("DEMO-LST-014", "LOW_CONFIDENCE"), ("DEMO-LST-013", "MISSING_CLAIM_OBSERVED"),
                      ("DEMO-LST-005", "FINDING_NOT_ACTIONABLE"), ("DEMO-FAIL-CV", None), ("DEMO-LST-001", None)]:
        b = assess(client, lid)
        assert b["suggested_fixes"] == [] and b["suggestion_views"] == []
        if code:
            assert code in {x["code"] for x in b["suggestion_skipped"]}


def test_cv_unavailable_produces_no_image_based_correction(client):
    b = assess(client, "DEMO-FAIL-CV")
    assert b["suggested_fixes"] == [] and b["provider_issues"][0]["code"] == "CV_PROVIDER_UNAVAILABLE"
    assert b["assessment"]["review_state"] == "NEEDS_REVIEW"


def test_unicode_and_arabic_through_the_api(client):
    ar = assess(client, "DEMO-AR-002", seller_title="فستان أحمر صيفي")
    assert ar["suggested_fixes"][0]["proposed_text"] == "فستان أزرق صيفي" and ar["text_claims"]["language_tag"] == "ar"
    uni = assess(client, "DEMO-UNI-001", seller_title="Café 👗 Red Dress")
    assert uni["suggested_fixes"][0]["proposed_text"] == "Café 👗 Blue Dress"


def test_title_changed_between_calls_gets_new_id_and_overwrites_stub_record(client):
    a = assess(client, "DEMO-LST-002")
    b = assess(client, "DEMO-LST-002", seller_title="DEMO Red Summer Dress!")
    assert a["suggested_fixes"][0]["suggestion_id"] != b["suggested_fixes"][0]["suggestion_id"]
    again = assess(client, "DEMO-LST-002", seller_title="DEMO Red Summer Dress!")
    assert again["suggested_fixes"][0]["suggestion_id"] == b["suggested_fixes"][0]["suggestion_id"]       # repeatable
    stored = client.get("/listings/DEMO-LST-002").json()
    assert len(stored["suggested_fixes"]) == 1                                                              # no accumulation


def test_get_listing_includes_suggestions_and_views(client):
    assess(client, "DEMO-LST-006", seller_title="DEMO Red Canvas Sneakers")
    g = client.get("/listings/DEMO-LST-006").json(); ListingResponse.model_validate(g)
    assert {v["field"]: v["kind"] for v in g["suggestion_views"]} == {"COLOR": "REVIEW_NOTE", "PRODUCT_TYPE": "REVIEW_NOTE"}
    assert [f["suggestion_id"] for f in g["suggested_fixes"]] == [v["suggestion_id"] for v in g["suggestion_views"]]


def test_suggestion_engine_failure_is_non_fatal():
    class Broken(SuggestedFixEngine):
        def generate(self, *a, **k): raise RuntimeError("internal secret /etc/x")
    app = create_app()
    app.state.orchestrator.suggestions = Broken()
    r = TestClient(app).post("/assess", json=listing_payload("DEMO-LST-002"))
    b = r.json()
    assert r.status_code == 200 and b["suggested_fixes"] == [] and b["assessment"]["review_state"] == "NEEDS_REVIEW"
    assert b["suggestion_issues"][0]["code"] == "SUGGESTION_GENERATION_FAILED" and "secret" not in r.text and "/etc" not in r.text
    assert [s for s in b["execution"]["steps"] if s["name"] == "suggestions"][0]["status"] == "FAILED"


def test_engine_producing_an_invalid_suggestion_is_discarded():
    class Rogue(SuggestedFixEngine):
        def generate(self, listing, v, t, r):
            res = super().generate(listing, v, t, r)
            res.fixes[0] = res.fixes[0].model_copy(update={"listing_id": "SOMEONE-ELSE"})     # not tied to this listing
            return res
    app = create_app(); app.state.orchestrator.suggestions = Rogue()
    b = TestClient(app).post("/assess", json=listing_payload("DEMO-LST-002")).json()
    assert b["suggested_fixes"] == [] and b["suggestion_issues"][0]["code"] == "SUGGESTION_GENERATION_FAILED"


def test_settings_control_suggestions():
    off = TestClient(create_app(settings=Settings(suggestion=SuggestionConfig(enabled=False))))
    b = off.post("/assess", json=listing_payload("DEMO-LST-002")).json()
    assert b["suggested_fixes"] == [] and "SUGGESTIONS_DISABLED" in {x["code"] for x in b["suggestion_skipped"]}
    strict = TestClient(create_app(settings=Settings(suggestion=SuggestionConfig(min_confidence=0.99))))
    assert strict.post("/assess", json=listing_payload("DEMO-LST-002")).json()["suggested_fixes"] == []


def test_logging_reports_suggestion_counts_without_text(client, caplog):
    import logging
    with caplog.at_level(logging.INFO, logger="smartlisting"):
        client.post("/assess", json=listing_payload("DEMO-LST-002"), headers={"X-Request-ID": "s-1"})
    e = next(json.loads(r.getMessage()) for r in caplog.records if r.name == "smartlisting" and '"assessment_completed"' in r.getMessage())
    assert e["suggestion_count"] == 1 and "suggestion_skip_codes" in e
    assert "DEMO Red Summer Dress" not in caplog.text and "DEMO Blue" not in caplog.text


# ---- regression (44-48) ------------------------------------------------------------------------------------
PUBLIC_FIELDS = {
    "ListingInput": ["image_path_or_upload_ref", "listing_id", "product_id", "seller_category", "seller_description", "seller_title"],
    "VisualEvidence": ["clip_type", "color_confidence", "color_state", "image_flags", "listing_id", "model_version", "predicted_color",
                       "predicted_type", "provider_meta", "type_confidence", "type_state"],
    "TextClaims": ["claimed_color", "claimed_type", "extraction_flags", "language_tag", "listing_id", "provider_meta", "source_spans"],
    "MismatchReport": ["attributes", "listing_id", "provider_meta", "rule_version"],
    "ListingAssessment": ["assessed_at", "evidence_flags", "inconsistency_level", "listing_id", "mismatch_report", "mode",
                          "overall_severity", "review_state"],
    "SuggestedFix": ["field", "listing_id", "original_text", "proposed_text", "reason_code", "status", "suggestion_id", "template_id"],
    "SellerDecision": ["choice", "decided_at", "decision_id", "edited_text", "listing_id", "suggestion_id"],
}


def test_44_seven_schemas_unchanged_public_fields():
    assert {n: sorted(m.model_fields) for n, m in SEVEN_SCHEMAS.items()} == PUBLIC_FIELDS


def test_45_existing_contract_examples_still_validate():
    c = json.loads((ROOT / "examples" / "contract.json").read_text(encoding="utf-8"))
    for n, m in SEVEN_SCHEMAS.items():
        m.model_validate(c["examples"][n])
    assert c["examples"]["SuggestedFix"]["status"] == "PROPOSED" and c["contract_version"] == "1.0.0-draft"
    assert c["examples"]["SellerDecision"]["suggestion_id"] == c["examples"]["SuggestedFix"]["suggestion_id"]


def test_46_day3_provider_integrations_still_conform():
    ls = [ListingInput(**sc_payload(s)) for s in SCENARIOS if s["name"] not in ("invalid_provider_payload", "cv_timeout")]
    assert check_cv_provider(MockCVProvider(), ls, expect_real=False, deterministic=True) == []
    assert check_nlp_provider(MockNLPProvider(), ls, expect_real=False, deterministic=True) == []


def test_47_day3_response_format_is_backward_compatible(client):
    b = assess(client, "DEMO-LST-002")
    for k in ("mode", "banner", "contract_version", "review_policy_status", "visual_evidence", "text_claims", "mismatch_report",
              "assessment", "suggested_fixes", "provider_issues", "storage", "listing_id", "evidence_flags", "execution",
              "provider_status", "policy"):
        assert k in b
    q = client.get("/review-queue").json(); QueueResponse.model_validate(q)
    for k in ("mode", "banner", "queue_status", "note", "review_policy_status", "state_filter", "total", "items", "storage"):
        assert k in q
    for p in sorted((ROOT / "examples" / "api").glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        assert "error" in d or "mode" in d or "status" in d or "listing_id" in d


@pytest.mark.parametrize("sc", SCENARIOS, ids=[s["id"] + "_" + s["name"] for s in SCENARIOS])
def test_48_all_scenarios_including_suggestion_expectations(sc):
    r = run_scenario(sc)
    assert check_scenario(sc, r) == []
    assert all(f.status.value == "PROPOSED" for f in r.suggested_fixes)


def test_openapi_documents_new_fields_and_codes(client):
    spec = client.get("/openapi.json").json()
    comps = spec["components"]["schemas"]
    assert {"SuggestionViewInfo", "SkippedInfo", "SuggestionConfigInfo"} <= set(comps)
    params = {p["name"] for p in spec["paths"]["/review-queue"]["get"]["parameters"]}
    assert {"state", "sort", "limit", "offset", "lifecycle"} == params
    assert {"404", "409", "422", "501"} <= set(spec["paths"]["/listings/{listing_id}/decisions"]["post"]["responses"])
    assert client.get("/docs").status_code == 200


def test_orchestrator_usable_without_http():
    from datetime import datetime, timezone
    r = AssessmentOrchestrator(MockCVProvider(), MockNLPProvider(), __import__("app.providers.mock_nlp", fromlist=["x"]).StubMismatchProvider(),
                               clock=lambda: datetime(2026, 11, 19, tzinfo=timezone.utc)).assess(ListingInput(**listing_payload("DEMO-LST-002")))
    assert r.suggested_fixes and r.suggested_fixes[0].status.value == "PROPOSED" and r.suggestion_issues == []
