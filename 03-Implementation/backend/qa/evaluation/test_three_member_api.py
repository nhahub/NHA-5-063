from fastapi.testclient import TestClient
from app.main import create_app
from app.config import Settings

def test_real_nlp_lexicalized_type_api_and_durable_mode(tmp_path):
    app=create_app(settings=Settings(provider_mode='REAL_NLP',mode='SQLITE',sqlite_path=str(tmp_path/'qa.db')))
    with TestClient(app) as c:
        h=c.get('/health').json();assert h['providers']['cv']['is_stub'] and not h['providers']['nlp']['is_stub'] and h['storage']['durable']
        title='أحمر شفاه وردي';body={'listing_id':'DEMO-LST-001','product_id':'QA-PRODUCT','image_path_or_upload_ref':'fixture.jpg','seller_title':title}
        res=c.post('/assess',json=body);assert res.status_code==200,res.text
        r=res.json();assert r['mode']=='STUB' and r['text_claims']['claimed_color']=='pink'
        assert all(title[s['start']:s['end']]==s['text'] for s in r['text_claims']['source_spans'])
        assert {x['name']:x['status'] for x in r['mismatch_report']['attributes']}=={'PRODUCT_TYPE':'MISMATCH','COLOR':'MISMATCH'}
        assert c.get('/listings/DEMO-LST-001').json()['listing']['seller_title']==title
        assert c.post('/assess',json={**body,'seller_title':'   '}).status_code==422
