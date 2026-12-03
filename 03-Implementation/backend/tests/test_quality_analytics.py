from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app
from app.enums import ReviewState, ProcessingMode
from app.repositories.sqlite_repository import SqliteRepository
from tests.test_sqlite_repository import mk_listing,mk_assessment,mk_fix,mk_decision


def test_sqlite_analytics_counts_current_versions_and_separates_modes(tmp_path):
    with SqliteRepository(tmp_path/'q.db') as repo:
        assert repo.quality_analytics('REAL')['listings_assessed']==0
        repo.save_listing_assessment(mk_listing('L1'),mk_assessment('L1'),[mk_fix('S1','L1')])
        repo.save_seller_decision(mk_decision())
        repo.save_listing_assessment(mk_listing('L2'),mk_assessment('L2',ReviewState.READY))
        repo.save_listing_assessment(mk_listing('L3'),mk_assessment('L3').model_copy(update={'mode':ProcessingMode.STUB}))
        before=repo.quality_analytics('REAL')
        assert before['review_states']=={'NEEDS_REVIEW':1,'READY':1}
        assert before['attribute_statuses']=={'MATCH':1,'MISMATCH':1,'MISSING':1,'UNDETERMINED':1}
        assert before['seller_categories']=={'Apparel':2}
        assert before['recorded_decisions']=={'ACCEPT':1}
        repo.save_listing_assessment(mk_listing('L1'),mk_assessment('L1',ReviewState.READY))
        after=repo.quality_analytics('REAL')
        assert after['listings_assessed']==2 and after['review_states']=={'READY':2}
        assert after['recorded_decisions']=={'ACCEPT':1}
        assert repo.quality_analytics('STUB')['listings_assessed']==1
    with SqliteRepository(tmp_path/'q.db') as repo:
        assert repo.quality_analytics('REAL')==after


def test_api_uses_configured_mode_and_sqlite(tmp_path):
    db=tmp_path/'q.db'
    with SqliteRepository(db) as repo:
        repo.save_listing_assessment(mk_listing('L1'),mk_assessment('L1'))
        repo.save_listing_assessment(mk_listing('L2'),mk_assessment('L2').model_copy(update={'mode':ProcessingMode.STUB}))
    with TestClient(create_app(settings=Settings(mode='SQLITE',sqlite_path=str(db)))) as c:
        res=c.get('/quality-analytics')
        assert res.status_code==200,res.text
        assert res.json()['mode']=='STUB' and res.json()['listings_assessed']==1
        assert res.json()['durable']
        assert c.get('/listings/L2').status_code==200


def test_in_memory_stub_returns_explicit_not_available():
    with TestClient(create_app(settings=Settings(mode='STUB'))) as c:
        res=c.get('/quality-analytics')
        assert res.status_code==501 and res.json()['error']['code']=='PERSISTENCE_NOT_IMPLEMENTED'
