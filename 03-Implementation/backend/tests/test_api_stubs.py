from app.main import create_app
from app.providers.mock_cv import MockCVProvider
from fastapi.testclient import TestClient
from tests.conftest import listing_payload


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    b = r.json()
    assert b["status"] == "ok" and b["mode"] == "STUB" and "STUB" in b["banner"] and b["storage"]["durable"] is False


def test_assess_stub_labelled(client):
    r = client.post("/assess", json=listing_payload())
    assert r.status_code == 200
    b = r.json()
    assert r.headers["x-smartlisting-mode"] == "STUB" and b["mode"] == "STUB" and "STUB" in b["banner"]
    assert b["assessment"]["mode"] == "STUB" and b["assessment"]["review_state"] == "NEEDS_REVIEW"
    assert b["review_policy_status"] == "PROPOSED" and b["storage"]["durable"] is False
    assert b["visual_evidence"]["provider_meta"]["is_stub"] is True


def test_assess_agree_is_ready(client):
    b = client.post("/assess", json=listing_payload("DEMO-LST-001", seller_title="DEMO Blue Summer Dress")).json()
    assert b["assessment"]["review_state"] == "READY"


def test_invalid_request_structured_422(client):
    r = client.post("/assess", json=listing_payload(seller_title="", listing_id=" "))
    assert r.status_code == 422
    e = r.json()["error"]
    assert e["code"] == "INVALID_LISTING_INPUT" and e["details"] and "input" not in e["details"][0]
    assert client.post("/assess", content="not json", headers={"content-type": "application/json"}).status_code == 422


def test_path_traversal_ref_rejected(client):
    assert client.post("/assess", json=listing_payload(image_path_or_upload_ref="../../x")).status_code == 422


def test_provider_failure_returns_200_needs_review_no_trace(client):
    r = client.post("/assess", json=listing_payload("DEMO-FAIL-CV"))
    assert r.status_code == 200 and r.json()["assessment"]["review_state"] == "NEEDS_REVIEW"
    assert "Traceback" not in r.text and "simulated" not in r.text


def test_get_listing_and_404(client):
    assert client.get("/listings/DEMO-LST-002").status_code == 404
    assert client.get("/listings/DEMO-LST-002").json()["error"]["code"] == "LISTING_NOT_FOUND"
    client.post("/assess", json=listing_payload())
    r = client.get("/listings/DEMO-LST-002")
    assert r.status_code == 200 and r.json()["storage"]["durable"] is False


def test_review_queue_is_labelled_stub_demo(client):
    # Day 2 documented change: Day-1 501 replaced by a non-persistent STUB demo view
    r = client.get("/review-queue")
    assert r.status_code == 200 and r.json()["queue_status"] == "STUB_NON_DURABLE_DEMO" and r.json()["storage"]["durable"] is False


DEC = {"decision_id": "D1", "listing_id": "DEMO-LST-002", "suggestion_id": "S1", "choice": "ACCEPT",
       "decided_at": "2026-11-16T10:00:00+00:00"}


def test_decision_never_claims_success(client):
    sid = client.post("/assess", json=listing_payload()).json()["suggested_fixes"][0]["suggestion_id"]  # Day 4: suggestion must exist
    r = client.post("/listings/DEMO-LST-002/decisions", json={**DEC, "suggestion_id": sid})
    assert r.status_code == 501 and r.json()["error"]["code"] == "PERSISTENCE_NOT_IMPLEMENTED" and "nothing was saved" in r.json()["error"]["message"]
    assert client.app.state.repo.get_seller_decisions("DEMO-LST-002") == []


def test_decision_validation_still_enforced(client):
    assert client.post("/listings/DEMO-LST-002/decisions", json={**DEC, "choice": "EDIT"}).status_code == 422
    assert client.post("/listings/DEMO-LST-002/decisions", json={**DEC, "choice": "PUBLISH"}).status_code == 422
    assert client.post("/listings/OTHER/decisions", json=DEC).status_code == 422


def test_unhandled_error_is_generic_500():
    class Boom(MockCVProvider):
        pass
    app = create_app()
    app.state.repo.save_listing = lambda *_: (_ for _ in ()).throw(RuntimeError("secret internals"))
    r = TestClient(app, raise_server_exceptions=False).post("/assess", json=listing_payload())
    assert r.status_code == 503 and "secret" not in r.text


def test_openapi_documents_routes(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert {"/health", "/assess", "/listings/{listing_id}", "/review-queue", "/listings/{listing_id}/decisions"} <= set(paths)
