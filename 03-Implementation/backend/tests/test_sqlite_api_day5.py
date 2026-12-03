"""Genuine SQLite-backed API persistence and reload smoke tests."""
from datetime import datetime, timezone
from fastapi.testclient import TestClient
from app.main import create_app
from app.config import Settings
from app.repositories.sqlite_repository import SqliteRepository

LISTING = {"listing_id": "DEMO-LST-002", "product_id": "DEMO-PROD-002",
           "image_path_or_upload_ref": "upload://demo/DEMO-LST-002.jpg",
           "seller_title": "DEMO Red Summer Dress", "seller_description": None, "seller_category": None}


def test_sqlite_api_assess_decide_reopen(tmp_path):
    db = tmp_path / "sub" / "smartlisting.db"
    app = create_app(settings=Settings(mode="SQLITE", sqlite_path=str(db)))
    with TestClient(app) as c:
        h = c.get("/health")
        assert h.status_code == 200 and h.json()["real_integrations"]["database"] == "CONNECTED"
        assert h.json()["storage"]["durable"] is True
        a = c.post("/assess", json=LISTING)
        assert a.status_code == 200, a.text
        body = a.json()
        assert body["storage"]["durable"] and body["assessment"]["review_state"] == "NEEDS_REVIEW"
        assert body["suggested_fixes"], body
        fix = body["suggested_fixes"][0]
        assert c.get("/listings/DEMO-LST-002").json()["suggested_fixes"][0]["suggestion_id"] == fix["suggestion_id"]
        q = c.get("/review-queue")
        assert q.status_code == 200 and any(x["listing"]["listing_id"] == "DEMO-LST-002" for x in q.json()["items"])
        dec = {"decision_id": "DEC-REOPEN-1", "listing_id": "DEMO-LST-002", "suggestion_id": fix["suggestion_id"],
               "choice": "ACCEPT", "decided_at": datetime.now(timezone.utc).isoformat()}
        d = c.post("/listings/DEMO-LST-002/decisions", json=dec)
        assert d.status_code == 201, d.text
        assert d.json()["persisted"] and not d.json()["published"]
        replay = c.post("/listings/DEMO-LST-002/decisions", json=dec)
        assert replay.status_code == 201 and replay.json()["replay"] is True
        conflict = c.post("/listings/DEMO-LST-002/decisions", json={**dec, "decision_id": "DIFFERENT", "choice": "IGNORE"})
        assert conflict.status_code == 409
        assert c.get("/listings/DEMO-LST-002").json()["listing"]["seller_title"] == LISTING["seller_title"]
    with SqliteRepository(db) as reopened:
        assert reopened.schema_version() == 2
        assert reopened.get_listing("DEMO-LST-002") is not None
        assert reopened.get_assessment("DEMO-LST-002") is not None
        assert len(reopened.get_suggested_fixes("DEMO-LST-002")) >= 1
        assert len(reopened.get_seller_decisions("DEMO-LST-002")) == 1
        assert reopened.get_seller_decisions("DEMO-LST-002")[0].decision_id == "DEC-REOPEN-1"


def test_atomic_assess_rolls_back_listing_when_fix_invalid(tmp_path):
    from app.schemas import ListingInput
    from tests.test_sqlite_repository import mk_assessment, mk_fix
    db = tmp_path / "atomic.db"
    with SqliteRepository(db) as repo:
        listing = ListingInput(listing_id="L1", product_id="P1", image_path_or_upload_ref="upload://x", seller_title="A Shirt")
        bad_fix = mk_fix(sid="S1", lid="ANOTHER")
        import pytest
        with pytest.raises(ValueError):
            repo.save_listing_assessment(listing, mk_assessment("L1"), [bad_fix])
        assert repo.get_listing("L1") is None
