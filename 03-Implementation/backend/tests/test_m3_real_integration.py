from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app
from app.providers.real_cv import M3CVProvider

ROOT=Path(__file__).parent

def test_real_m3_upload_assess_sqlite(tmp_path):
    torch=pytest.importorskip('torch')
    pytest.importorskip('torchvision')
    torch.set_num_threads(2)
    settings=Settings(provider_mode='REAL',cv_factory='app.providers.real_cv:M3CVProvider',mode='SQLITE',sqlite_path=str(tmp_path/'real.db'),image_upload_root=str(tmp_path/'images'),cross_master_severity='CRITICAL')
    app=create_app(settings=settings)
    cv=app.state.cv.provider
    with TestClient(app) as c:
        h=c.get('/health').json();assert h['mode']=='REAL' and h['storage']['durable'] and all(not x['is_stub'] and x['available'] for x in h['providers'].values())
        first_suggestion=None
        for path in sorted((ROOT/'real_images').glob('*.jpg')):
            r=c.post('/uploads/images',content=path.read_bytes(),headers={'content-type':'image/jpeg'})
            assert r.status_code==201
            lid='real-'+path.stem
            a=c.post('/assess',json={'listing_id':lid,'product_id':path.stem,'seller_title':'Blue shirt','image_path_or_upload_ref':r.json()['image_path_or_upload_ref']})
            assert a.status_code==200,a.text
            d=a.json(); assert d['mode']=='REAL' and not d['provider_issues'],d
            assert d['visual_evidence']['model_version'].startswith('cv-ebf284f0')
            assert not d['visual_evidence']['provider_meta']['is_stub']
            if first_suggestion is None and d['suggested_fixes']:
                first_suggestion=(lid,d['suggested_fixes'][0]['suggestion_id'])
            print(path.stem,d['visual_evidence']['predicted_type'],d['visual_evidence']['predicted_color'],d['assessment']['review_state'])
        assert first_suggestion is not None
        from datetime import datetime,timezone
        lid,sid=first_suggestion
        decision=c.post(f'/listings/{lid}/decisions',json={'decision_id':'real-decision-1','listing_id':lid,'suggestion_id':sid,'choice':'ACCEPT','decided_at':datetime.now(timezone.utc).isoformat()})
        assert decision.status_code==201 and decision.json()['suggestion_status']=='ACCEPTED' and not decision.json()['published']
        assert c.post('/assess',json={'listing_id':'bad','product_id':'bad','seller_title':'Blue shirt','image_path_or_upload_ref':'../../bad.jpg'}).status_code==422
    with TestClient(create_app(settings=settings,cv=cv)) as c:
        for path in (ROOT/'real_images').glob('*.jpg'):
            assert c.get('/listings/real-'+path.stem).status_code==200
        assert c.get(f'/listings/{lid}/decisions').json()['effective_status'][sid]=='ACCEPTED'
