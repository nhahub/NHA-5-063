import json
import logging

import pytest
from fastapi.testclient import TestClient

from app.api_models import AssessResponse, ErrorResponse, HealthResponse
from app.logging_utils import FORBIDDEN_KEYS, log_event
from app.main import create_app
from tests.conftest import listing_payload


def test_assess_response_has_day3_metadata_and_keeps_day2_fields(client):
    r = client.post("/assess", json=listing_payload("DEMO-LST-001", seller_title="DEMO Blue Summer Dress"))
    b = r.json(); AssessResponse.model_validate(b)
    for old in ("mode", "banner", "contract_version", "review_policy_status", "visual_evidence", "text_claims",
                "mismatch_report", "assessment", "suggested_fixes", "provider_issues", "storage"):
        assert old in b                                   # backward compatible
    assert b["listing_id"] == "DEMO-LST-001" and b["evidence_flags"] == b["assessment"]["evidence_flags"]
    ex = b["execution"]
    assert ex["contract_version"] == "1.0.0-draft" and ex["mode"] == "STUB" and ex["duration_ms"] >= 0
    assert [s["name"] for s in ex["steps"]] == ["validate_input", "cv", "nlp", "mismatch", "policy", "suggestions"]   # Day 4 added the suggestions step
    assert set(b["provider_status"]) == {"cv", "nlp", "mismatch"} and all(p["is_stub"] and p["status"] == "OK" for p in b["provider_status"].values())
    assert b["policy"]["policy_status"] == "PROPOSED" and isinstance(b["policy"]["rules_applied"], list)


def test_request_id_header_roundtrip_and_sanitising(client):
    r = client.post("/assess", json=listing_payload(), headers={"X-Request-ID": "qa-run-42"})
    assert r.headers["x-request-id"] == "qa-run-42" and r.json()["execution"]["request_id"] == "qa-run-42"
    r = client.post("/assess", json=listing_payload(), headers={"X-Request-ID": "bad id <script>"})
    assert r.headers["x-request-id"] != "bad id <script>" and len(r.headers["x-request-id"]) == 16
    r = client.get("/health"); assert r.headers["x-request-id"]


def test_error_bodies_carry_request_id(client):
    r = client.get("/listings/NOPE", headers={"X-Request-ID": "e-1"})
    assert r.json()["error"]["request_id"] == "e-1" and r.headers["x-request-id"] == "e-1"
    ErrorResponse.model_validate(r.json())
    assert client.post("/assess", json={}, headers={"X-Request-ID": "e-2"}).json()["error"]["request_id"] == "e-2"


def test_health_distinguishes_app_from_provider_readiness(client):
    b = client.get("/health").json(); HealthResponse.model_validate(b)
    assert b["application_status"] == "ok"
    assert set(b["provider_readiness"].values()) == {"STUB_READY"}
    assert b["real_integrations"] == {"cv": "NOT_INTEGRATED", "nlp": "NOT_INTEGRATED", "mismatch": "NOT_INTEGRATED", "database": "NOT_INTEGRATED"}


def test_health_reports_unavailable_provider():
    class Down(__import__("app.providers.mock_cv", fromlist=["x"]).MockCVProvider):
        available = False
    b = TestClient(create_app(cv=Down())).get("/health").json()
    assert b["provider_readiness"]["cv"] == "UNAVAILABLE" and b["providers"]["cv"]["available"] is False


def test_real_mode_template_adapters_never_produce_ready():
    from examples.adapters.cv_adapter_example import MyCVAdapter
    from examples.adapters.nlp_adapter_example import MyMismatchAdapter, MyNLPAdapter
    c = TestClient(create_app(cv=MyCVAdapter(), nlp=MyNLPAdapter(), mismatch=MyMismatchAdapter()))
    b = c.post("/assess", json=listing_payload("ANY-LISTING-1")).json()
    assert b["mode"] == "REAL" and b["assessment"]["mode"] == "REAL"          # derived from provider metadata, not assumed
    assert b["assessment"]["review_state"] == "NEEDS_REVIEW" and all(not p["is_stub"] for p in b["provider_status"].values())
    h = c.get("/health").json()
    assert h["provider_readiness"]["cv"] == "REAL_REGISTERED_NOT_PROBED" and h["real_integrations"]["database"] == "NOT_INTEGRATED"


def test_queue_preview_is_bounded_ordered_and_labelled(client):
    for lid in ["DEMO-LST-001", "DEMO-LST-002", "DEMO-FAIL-CV", "DEMO-LST-003"]:
        client.post("/assess", json=listing_payload(lid))
    q = client.get("/review-queue?limit=2").json()
    assert q["total"] == 2 and q["queue_status"] == "STUB_NON_DURABLE_DEMO" and q["storage"]["durable"] is False
    assert client.get("/review-queue?limit=201").status_code == 422


def test_get_listing_round_trip_labelled_nondurable(client):
    client.post("/assess", json=listing_payload("DEMO-LST-003"))
    b = client.get("/listings/DEMO-LST-003").json()
    assert b["storage"]["durable"] is False and b["assessment"]["listing_id"] == "DEMO-LST-003" and b["mode"] == "STUB"


@pytest.mark.parametrize("payload", [{}, {"listing_id": "x"}, "string", [], {**listing_payload(), "unknown_field": 1},
                                     listing_payload(seller_title="x" * 301), listing_payload(image_path_or_upload_ref="C:\\Windows\\x.jpg")])
def test_invalid_requests_rejected_without_trace(client, payload):
    r = client.post("/assess", json=payload)
    assert r.status_code == 422 and r.json()["error"]["code"] == "INVALID_LISTING_INPUT"
    assert "Traceback" not in r.text and "File \"" not in r.text


def test_openapi_exposes_new_models(client):
    comps = client.get("/openapi.json").json()["components"]["schemas"]
    assert {"AssessResponse", "ExecutionInfo", "PolicyInfo", "ProviderRunStatus", "QueueResponse", "ErrorResponse"} <= set(comps)
    assert client.get("/docs").status_code == 200


# ---- logging --------------------------------------------------------------------------------
def test_assessment_log_event_is_structured_and_private(client, caplog):
    secret_title = "UNIQUE-SECRET-TITLE-123"
    with caplog.at_level(logging.INFO, logger="smartlisting"):
        client.post("/assess", json=listing_payload("DEMO-FAIL-CV", seller_title=secret_title,
                                                    image_path_or_upload_ref="upload://private/img.jpg"),
                    headers={"X-Request-ID": "log-1"})
    events = [json.loads(r.getMessage()) for r in caplog.records if r.name == "smartlisting"]
    e = next(x for x in events if x["event"] == "assessment_completed")
    assert e["request_id"] == "log-1" and e["listing_id"] == "DEMO-FAIL-CV" and e["contract_version"] == "1.0.0-draft"
    assert e["mode"] == "STUB" and e["provider_status"]["cv"] == "FAILED" and e["error_codes"] == ["CV_PROVIDER_UNAVAILABLE"]
    assert isinstance(e["duration_ms"], (int, float))
    blob = caplog.text
    assert secret_title not in blob and "private/img.jpg" not in blob and "simulated" not in blob


def test_error_events_logged_with_code(client, caplog):
    with caplog.at_level(logging.INFO, logger="smartlisting"):
        client.get("/listings/NOPE", headers={"X-Request-ID": "log-2"})
    e = [json.loads(r.getMessage()) for r in caplog.records if r.name == "smartlisting"][-1]
    assert e["event"] == "request_error" and e["error_code"] == "LISTING_NOT_FOUND" and e["request_id"] == "log-2"


def test_log_event_strips_forbidden_keys(caplog):
    with caplog.at_level(logging.INFO, logger="smartlisting"):
        log_event("x", listing_id="L", seller_title="SECRET", token="T", image_path_or_upload_ref="/a/b")
    msg = caplog.records[-1].getMessage()
    assert "SECRET" not in msg and '"T"' not in msg and "/a/b" not in msg and '"listing_id": "L"' in msg
    assert {"seller_title", "seller_description", "image_path_or_upload_ref", "password", "token"} <= FORBIDDEN_KEYS
