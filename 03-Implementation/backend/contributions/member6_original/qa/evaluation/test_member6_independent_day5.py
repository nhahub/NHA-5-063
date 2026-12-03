"""Member 6 independent requirements-based checks against Day 5 SQLite backend."""
from datetime import datetime, timezone
import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.config import Settings
from app.repositories.sqlite_repository import SqliteRepository


def listing(n):
    return {"listing_id": f"M6-L-{n}", "product_id": f"M6-P-{n}", "image_path_or_upload_ref": f"upload://m6/{n}.jpg", "seller_title": "DEMO Red Summer Dress", "seller_description": None, "seller_category": None}

@pytest.fixture
def api(tmp_path):
    db = tmp_path / 'qa_isolated.db'
    app = create_app(settings=Settings(mode='SQLITE', sqlite_path=str(db)))
    with TestClient(app) as client:
        yield client, db


def test_sqlite_health_is_durable_but_providers_remain_stub(api):
    c, _ = api
    r = c.get('/health')
    assert r.status_code == 200
    body = r.json()
    assert body['storage']['durable'] is True
    assert body['real_integrations']['database'] == 'CONNECTED'
    assert all(p['is_stub'] for p in body['providers'].values())


def test_assess_persists_and_reopens(api):
    c, db = api
    r = c.post('/assess', json=listing(1))
    assert r.status_code == 200, r.text
    assert r.json()['storage']['durable'] is True
    assert c.get('/listings/M6-L-1').status_code == 200
    with SqliteRepository(db) as repo:
        assert repo.get_listing('M6-L-1') is not None
        assert repo.get_assessment('M6-L-1') is not None


def test_seller_decision_persisted_not_published_and_replay(api):
    c, db = api
    a = c.post('/assess', json={**listing("2"), "listing_id": "DEMO-LST-002"})
    assert a.status_code == 200
    fixes = a.json()['suggested_fixes']
    assert fixes
    d = {"decision_id": "M6-D-2", "listing_id": "DEMO-LST-002", "suggestion_id": fixes[0]['suggestion_id'], "choice": "ACCEPT", "decided_at": datetime.now(timezone.utc).isoformat()}
    first = c.post('/listings/DEMO-LST-002/decisions', json=d)
    assert first.status_code == 201, first.text
    assert first.json()['persisted'] is True and first.json()['published'] is False
    replay = c.post('/listings/DEMO-LST-002/decisions', json=d)
    assert replay.status_code == 201 and replay.json()['replay'] is True
    assert c.get('/listings/DEMO-LST-002').json()['listing']['seller_title'] == listing("2")['seller_title']
    with SqliteRepository(db) as repo:
        assert len(repo.get_seller_decisions('DEMO-LST-002')) == 1


def test_conflicting_decision_rejected(api):
    c, _ = api
    a = c.post('/assess', json={**listing("3"), "listing_id": "DEMO-LST-002"})
    sid = a.json()['suggested_fixes'][0]['suggestion_id']
    base = {"decision_id":"M6-D-3", "listing_id":"DEMO-LST-002", "suggestion_id":sid, "choice":"ACCEPT", "decided_at":datetime.now(timezone.utc).isoformat()}
    assert c.post('/listings/DEMO-LST-002/decisions', json=base).status_code == 201
    conflict = c.post('/listings/DEMO-LST-002/decisions', json={**base, 'decision_id':'M6-D-3-other','choice':'IGNORE'})
    assert conflict.status_code == 409


def test_queue_excludes_ready_and_has_durable_metadata(api):
    c, _ = api
    c.post('/assess', json=listing(4))
    q = c.get('/review-queue')
    assert q.status_code == 200
    body = q.json()
    assert body['storage']['durable'] is True
    assert all(x['assessment']['review_state'] != 'READY' for x in body['items'])
    assert any(x['listing']['listing_id'] == 'M6-L-4' for x in body['items'])


def test_invalid_input_and_unknown_listing(api):
    c, _ = api
    assert c.post('/assess', json={}).status_code == 422
    missing = c.get('/listings/M6-NOT-FOUND')
    assert missing.status_code == 404
    assert missing.json()['error']['code'] == 'LISTING_NOT_FOUND'
    assert c.get('/review-queue?limit=0').status_code == 422


def test_separate_test_db_per_test(tmp_path):
    a = tmp_path / 'a.db'; b = tmp_path / 'b.db'
    with SqliteRepository(a) as ra, SqliteRepository(b) as rb:
        from app.schemas import ListingInput
        x = ListingInput(**listing('isolation'))
        ra.save_listing(x)
        assert ra.get_listing(x.listing_id) is not None
        assert rb.get_listing(x.listing_id) is None
