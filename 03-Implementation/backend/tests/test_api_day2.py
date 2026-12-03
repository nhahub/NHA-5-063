import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api_models import AssessResponse, ErrorResponse, HealthResponse, QueueResponse
from app.main import create_app
from tests.conftest import listing_payload

API = Path(__file__).resolve().parents[1] / "examples" / "api"
DEC = {"decision_id": "D1", "listing_id": "DEMO-LST-002", "suggestion_id": "S1", "choice": "ACCEPT",
       "decided_at": "2026-11-17T10:00:00+00:00"}


def test_health_is_honest_about_what_it_checks(client):
    b = client.get("/health").json()
    assert b["contract_version"] == "1.0.0-draft" and "DRAFT" in b["contract_status"] and b["mode"] == "STUB"
    assert set(b["providers"]) == {"cv", "nlp", "mismatch"} and all(p["is_stub"] for p in b["providers"].values())
    assert "database connectivity" in b["not_checked"] and "model weights / inference" in b["not_checked"]
    HealthResponse.model_validate(b)


def test_assess_response_matches_documented_model(client):
    r = client.post("/assess", json=listing_payload())
    AssessResponse.model_validate(r.json())
    assert r.json()["provider_issues"] == []


@pytest.mark.parametrize("lid,code", [("DEMO-FAIL-CV", "CV_PROVIDER_UNAVAILABLE"), ("DEMO-FAIL-NLP", "NLP_PROVIDER_UNAVAILABLE"),
                                      ("DEMO-FAIL-MISMATCH", "MISMATCH_PROVIDER_UNAVAILABLE"),
                                      ("DEMO-BAD-ID-CV", "PROVIDER_OUTPUT_INVALID"), ("DEMO-MALFORMED-CV", "PROVIDER_OUTPUT_INVALID"),
                                      ("DEMO-MALFORMED-NLP", "PROVIDER_OUTPUT_INVALID")])
def test_provider_problems_visible_never_ready_never_trace(client, lid, code):
    r = client.post("/assess", json=listing_payload(lid))
    b = r.json()
    assert r.status_code == 200 and b["assessment"]["review_state"] != "READY"
    assert [i["code"] for i in b["provider_issues"]] == [code]
    assert "Traceback" not in r.text and "simulated" not in r.text and "/home" not in r.text


def test_invalid_input_codes(client):
    e = client.post("/assess", json={"listing_id": "x"}).json()["error"]
    assert e["code"] == "INVALID_LISTING_INPUT" and any(d["loc"][-1] == "seller_title" for d in e["details"])
    assert client.post("/assess", json=listing_payload(seller_title="")).json()["error"]["code"] == "INVALID_LISTING_INPUT"


def test_not_found_and_queue_filters(client):
    assert client.get("/listings/NOPE").json()["error"]["code"] == "LISTING_NOT_FOUND"
    assert client.get("/review-queue?state=READY").json()["error"]["code"] == "INVALID_QUEUE_FILTER"
    assert client.get("/review-queue?limit=0").status_code == 422
    assert client.get("/review-queue?state=BOGUS").status_code == 422


def test_queue_demo_lists_only_non_ready(client):
    for lid in ["DEMO-LST-001", "DEMO-LST-002", "DEMO-FAIL-CV"]:
        client.post("/assess", json=listing_payload(lid))
    q = client.get("/review-queue").json()
    QueueResponse.model_validate(q)
    assert {i["listing"]["listing_id"] for i in q["items"]} == {"DEMO-LST-002", "DEMO-FAIL-CV"}
    assert q["queue_status"] == "STUB_NON_DURABLE_DEMO" and q["storage"]["durable"] is False


def test_decisions_order_of_checks(client):
    assert client.post("/listings/DEMO-LST-002/decisions", json={**DEC, "choice": "EDIT"}).json()["error"]["code"] == "INVALID_SELLER_DECISION"
    assert client.post("/listings/OTHER/decisions", json=DEC).json()["error"]["code"] == "INVALID_SELLER_DECISION"
    assert client.post("/listings/DEMO-LST-002/decisions", json=DEC).json()["error"]["code"] == "LISTING_NOT_FOUND"
    sid = client.post("/assess", json=listing_payload()).json()["suggested_fixes"][0]["suggestion_id"]
    assert client.post("/listings/DEMO-LST-002/decisions", json=DEC).json()["error"]["code"] == "SUGGESTION_NOT_FOUND"  # Day 4
    r = client.post("/listings/DEMO-LST-002/decisions", json={**DEC, "suggestion_id": sid})
    assert r.status_code == 501 and r.json()["error"]["code"] == "PERSISTENCE_NOT_IMPLEMENTED"
    assert client.app.state.repo.get_seller_decisions("DEMO-LST-002") == []


def test_unexpected_error_generic_500():
    app = create_app()
    app.state.nlp.extract = lambda li: 1 / 0  # swallowed by adapter -> 200 review
    c = TestClient(app, raise_server_exceptions=False)
    assert c.post("/assess", json=listing_payload()).json()["assessment"]["review_state"] == "NEEDS_REVIEW"
    app.state.repo.get_listing = lambda *_: (_ for _ in ()).throw(RuntimeError("secret /etc/internals"))
    r = c.get("/listings/X")
    assert r.status_code == 500 and r.json()["error"]["code"] == "INTERNAL_ERROR" and "secret" not in r.text


def test_deterministic_with_injected_clock():
    from datetime import datetime, timezone
    t = datetime(2026, 11, 17, tzinfo=timezone.utc)
    # Day 3: responses also carry request_id and measured durations -> inject a frozen timer and a request id
    h = {"X-Request-ID": "det-1"}
    a = TestClient(create_app(clock=lambda: t, timer=lambda: 0.0)).post("/assess", json=listing_payload(), headers=h).json()
    b = TestClient(create_app(clock=lambda: t, timer=lambda: 0.0)).post("/assess", json=listing_payload(), headers=h).json()
    assert a == b and a["assessment"]["assessed_at"].startswith("2026-11-17")


def test_openapi_lists_error_models_and_stub_wording(client):
    spec = client.get("/openapi.json").json()
    ops = spec["paths"]["/listings/{listing_id}/decisions"]["post"]["responses"]
    assert {"501", "404", "422"} <= set(ops)
    assert "STUB" in spec["info"]["description"]
    assert "501" not in spec["paths"]["/review-queue"]["get"]["responses"]  # no longer 501 (documented Day 2 change)


@pytest.mark.parametrize("f,model", [("error_404_listing_not_found", ErrorResponse), ("error_501_decision_not_persisted", ErrorResponse),
                                     ("error_422_invalid_listing", ErrorResponse), ("assess_response_stub", AssessResponse)])
def test_published_api_examples_match_live_models(f, model):
    model.model_validate(json.loads((API / f"{f}.json").read_text(encoding="utf-8")))
