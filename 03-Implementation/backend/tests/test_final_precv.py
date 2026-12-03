import pytest
from fastapi.testclient import TestClient
from app.config import Settings, IMAGE_QUALITY_FLAGS, SuggestionConfig
from app.main import create_app
from app.providers.mock_cv import MockCVProvider
from app.providers.cv_loader import load_real_cv
from app.schemas import ProviderMeta
from app.enums import ProcessingMode

@pytest.mark.parametrize('flag', sorted(IMAGE_QUALITY_FLAGS))
def test_quality_flags_route_and_block_suggestions(flag):
    from app.config import ReviewPolicy
    from app.schemas import MismatchReport, MismatchFinding
    from app.enums import AttributeName, MismatchStatus, Severity
    report=MismatchReport(listing_id='X',rule_version='test',attributes=[MismatchFinding(name=a,status=MismatchStatus.MATCH,reason_code='MATCHED',severity=Severity.NONE,image_value='blue',text_value='blue') for a in AttributeName])
    assert ReviewPolicy().evaluate(report,[flag]).review_state.value == 'NEEDS_REVIEW'
    assert flag in SuggestionConfig().blocking_image_flags

@pytest.mark.parametrize('target', ['', 'bad', 'bad-module:factory', 'app.providers.mock_cv:MockCVProvider'])
def test_real_configuration_rejects_missing_or_mock(target):
    with pytest.raises(ValueError):
        create_app(settings=Settings(provider_mode='REAL',cv_factory=target))

class ContractDouble:
    # Deliberately test-only double, never evidence of actual CV inference.
    meta=ProviderMeta(provider_name='contract-double',mode=ProcessingMode.REAL,is_stub=False)
    def predict(self, listing):
        raise RuntimeError('unavailable inference')

def test_real_injection_failure_never_falls_back(tmp_path):
    with TestClient(create_app(cv=ContractDouble(),settings=Settings(provider_mode='REAL',mode='SQLITE',sqlite_path=str(tmp_path/'a.db'),image_upload_root=str(tmp_path/'uploads')))) as c:
        h=c.get('/health').json()
        assert h['providers']['cv']['name']=='contract-double'
        assert not h['providers']['cv']['is_stub']
        import io
        from PIL import Image
        b=io.BytesIO(); Image.new('RGB',(16,16)).save(b,format='PNG')
        ref=c.post('/uploads/images',content=b.getvalue(),headers={'content-type':'image/png'}).json()['image_path_or_upload_ref']
        r=c.post('/assess',json={'listing_id':'X','product_id':'X','image_path_or_upload_ref':ref,'seller_title':'Blue shirt'})
        assert r.status_code==200
        assert r.json()['assessment']['review_state']!='READY'
        assert r.json()['visual_evidence'] is None

def test_factory_rejects_mock():
    with pytest.raises(ValueError): load_real_cv('', MockCVProvider())

@pytest.mark.parametrize('clip', ['footwear','other','unmapped-clip'])
def test_visual_scope_conflicts_are_uncertain_but_keep_prediction(clip):
    class FixtureCV(MockCVProvider):
        def predict(self, listing):
            v=super().predict(listing)
            return v.model_copy(update={'clip_type':clip})
    with TestClient(create_app(cv=FixtureCV(),settings=Settings(provider_mode='REAL_NLP'))) as c:
        r=c.post('/assess',json={'listing_id':'DEMO-LST-001','product_id':'X','image_path_or_upload_ref':'fixture.jpg','seller_title':'Blue dress'})
        assert r.status_code==200
        a=r.json(); assert a['assessment']['review_state']!='READY'
        assert a['visual_evidence']['predicted_type']=='apparel'
        assert 'IMAGE_CLIP_SCOPE_DISAGREEMENT' in a['evidence_flags']
        f=next(x for x in a['mismatch_report']['attributes'] if x['name']=='PRODUCT_TYPE')
        assert f['status']=='UNDETERMINED' and f['reason_code']=='IMAGE_SCOPE_DISAGREEMENT'
        assert f['image_value']=='apparel' and f['confidence']==.91

@pytest.mark.parametrize('meta_kind',['missing','stub','wrong_name','valid'])
def test_real_cv_output_provenance(tmp_path,meta_kind):
    import io
    from PIL import Image
    from app.schemas import VisualEvidence
    class FixtureCV(ContractDouble):
        def predict(self, listing):
            meta = {'missing':None,'stub':MockCVProvider.meta,'wrong_name':ProviderMeta(provider_name='other-real',mode=ProcessingMode.REAL,is_stub=False),'valid':self.meta}[meta_kind]
            return VisualEvidence(listing_id=listing.listing_id,model_version='CONTRACT_TEST_ONLY',predicted_type='apparel',predicted_color='blue',type_confidence=.9,color_confidence=.9,provider_meta=meta)
    with TestClient(create_app(cv=FixtureCV(),settings=Settings(provider_mode='REAL',image_upload_root=str(tmp_path)))) as c:
        b=io.BytesIO(); Image.new('RGB',(16,16)).save(b,format='PNG')
        ref=c.post('/uploads/images',content=b.getvalue(),headers={'content-type':'image/png'}).json()['image_path_or_upload_ref']
        a=c.post('/assess',json={'listing_id':'X','product_id':'X','image_path_or_upload_ref':ref,'seller_title':'Blue shirt'}).json()
        if meta_kind=='valid':
            assert a['visual_evidence']['model_version']=='CONTRACT_TEST_ONLY' and not a['provider_issues']
        else:
            assert a['visual_evidence'] is None and a['assessment']['review_state']!='READY'
            assert any(x['code']=='PROVIDER_OUTPUT_INVALID' for x in a['provider_issues'])

@pytest.mark.parametrize('choice,expected',[('ACCEPT','ACCEPTED'),('EDIT','EDITED'),('IGNORE','IGNORED')])
def test_history_exposes_effective_status_after_reopen(tmp_path,choice,expected):
    from datetime import datetime, timezone
    cfg=Settings(provider_mode='REAL_NLP',mode='SQLITE',sqlite_path=str(tmp_path/'history.db'))
    lid='DEMO-LST-002'
    with TestClient(create_app(settings=cfg)) as c:
        a=c.post('/assess',json={'listing_id':lid,'product_id':'X','image_path_or_upload_ref':'fixture.jpg','seller_title':'Red shirt'}).json()
        f=a['suggested_fixes'][0]; sid=f['suggestion_id']
        assert c.get(f'/listings/{lid}/decisions').json()['effective_status'][sid]=='PROPOSED'
        d={'decision_id':'DEC-'+choice,'listing_id':lid,'suggestion_id':sid,'choice':choice,'decided_at':datetime.now(timezone.utc).isoformat()}
        if choice=='EDIT':d['edited_text']='My blue shirt'
        r=c.post(f'/listings/{lid}/decisions',json=d);assert r.status_code==201
        assert r.json()['suggestion_status']==expected and not r.json()['published']
    with TestClient(create_app(settings=cfg)) as c:
        h=c.get(f'/listings/{lid}/decisions').json();assert h['storage']['durable']
        assert h['effective_status'][sid]==expected and h['decisions'][0]['choice']==choice
        assert c.get(f'/listings/{lid}').json()['listing']['seller_title']=='Red shirt'
        assert c.get('/listings/missing/decisions').status_code==404

@pytest.mark.parametrize('title,threshold,expected',[('Blue shirt',.95,'UNDETERMINED'),('Blue shirt',.93,'MATCH'),('Blue sneakers',.93,'MISMATCH')])
def test_runtime_type_threshold(title,threshold,expected):
    cfg=Settings(provider_mode='REAL_NLP',type_confidence_threshold=threshold)
    with TestClient(create_app(settings=cfg)) as c:
        a=c.post('/assess',json={'listing_id':'DEMO-LST-002','product_id':'X','image_path_or_upload_ref':'fixture.jpg','seller_title':title}).json()
        f=next(x for x in a['mismatch_report']['attributes'] if x['name']=='PRODUCT_TYPE')
        assert f['status']==expected

def test_frs_candidate_profile_is_selectable_but_proposed(monkeypatch):
    monkeypatch.setenv('SMARTLISTING_REVIEW_POLICY','FRS_CANDIDATE')
    monkeypatch.setenv('SMARTLISTING_CROSS_MASTER_SEVERITY','CRITICAL')
    cfg=Settings(provider_mode='REAL_NLP')
    with TestClient(create_app(settings=cfg)) as c:
        body={'listing_id':'DEMO-LST-002','product_id':'X','image_path_or_upload_ref':'fixture.jpg','seller_title':'Blue sneakers'}
        a=c.post('/assess',json=body).json()
        assert a['assessment']['overall_severity']=='CRITICAL' and a['assessment']['review_state']=='HIGH_PRIORITY'
        assert a['policy']['policy_status']=='PROPOSED'
        body['seller_title']='Summer shirt'
        a=c.post('/assess',json=body).json()
        assert a['assessment']['review_state']=='NEEDS_REVIEW'

@pytest.mark.parametrize('threshold',[float('nan'),-0.1,1.1])
def test_bad_runtime_threshold_fails_startup(threshold):
    with pytest.raises(ValueError): create_app(settings=Settings(provider_mode='REAL_NLP',type_confidence_threshold=threshold))
