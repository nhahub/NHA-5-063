"""M4 integration checks: real deterministic M1 code, explicit synthetic CV, real SQLite.
These are behavior tests, not independent model evaluation or stakeholder sign-off.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import shutil
import sqlite3

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from app.config import Settings
from app.enums import AttributeName, LanguageTag, MismatchStatus, PredictionState, ProcessingMode
from app.main import create_app
from app.providers.canonical import CanonicalMapping, CanonicalMismatchProvider, MAPPING_DIR
from app.providers.conformance import check_nlp_provider, check_mismatch_provider
from app.providers.interfaces import NLPProvider, MismatchProvider
from app.providers.mock_cv import MockCVProvider, META
from app.providers.real_nlp import RealNLPProvider
from app.repositories.sqlite_repository import SqliteRepository
from app.schemas import ListingInput, VisualEvidence, TextClaims, MismatchReport


def payload(title='Blue shirt', lid='DEMO-LST-001', **kw):
    return dict(listing_id=lid, product_id='PRODUCT-'+lid,
                image_path_or_upload_ref='upload://synthetic/demo.jpg', seller_title=title, **kw)


def li(title='Blue shirt', lid='DEMO-LST-001', **kw):
    return ListingInput(**payload(title, lid, **kw))


def visual(lid='DEMO-LST-001', category='apparel', color='blue', confidence=.93, **kw):
    return VisualEvidence(listing_id=lid, predicted_type=category, predicted_color=color,
                          type_confidence=confidence if category is not None else None,
                          color_confidence=confidence if color is not None else None,
                          model_version='SYNTHETIC-TEST-ONLY', provider_meta=META, **kw)


@pytest.fixture(scope='module')
def mapping(): return CanonicalMapping()


@pytest.fixture(scope='module')
def nlp(): return RealNLPProvider()


@pytest.fixture(scope='module')
def mm(mapping): return CanonicalMismatchProvider(mapping)


def findings(report):
    if isinstance(report, dict): return {f['name']:f for f in report['attributes']}
    return {f.name.value:f for f in report.attributes}


def compare(title, nlp, mm, category='apparel', color='blue', confidence=.93):
    return findings(mm.compare(visual(category=category,color=color,confidence=confidence),nlp.extract(li(title))))


@pytest.mark.parametrize('title,category', [('Blue shirt','apparel'),('Blue dress','apparel'),
    ('Blue trousers','apparel'),('Blue jacket','apparel'),('Blue sneakers','footwear'),
    ('Blue casual shoes','footwear'),('Blue shoes','footwear'),('Blue watch','accessories'),
    ('Blue backpack','accessories'),('Blue deodorant','personal care'),('Blue free gift','other'),
    ('Blue football','other')])
def test_five_category_alignment(title, category, nlp, mm):
    r=compare(title,nlp,mm,category=category)
    assert r['PRODUCT_TYPE'].status==MismatchStatus.MATCH
    assert r['PRODUCT_TYPE'].text_value==r['PRODUCT_TYPE'].image_value==category
    assert r['COLOR'].status==MismatchStatus.MATCH


def test_cross_master_and_color_conflict(nlp,mm):
    r=compare('Red shirt',nlp,mm,category='footwear',color='Navy Blue')
    assert r['PRODUCT_TYPE'].status==MismatchStatus.MISMATCH
    assert r['PRODUCT_TYPE'].text_value=='apparel' and r['PRODUCT_TYPE'].image_value=='footwear'
    assert r['COLOR'].status==MismatchStatus.MISMATCH
    assert r['COLOR'].image_value=='blue'
    # Deliberately retain M1 provisional MAJOR; FRS group-level severity gap documented.
    assert r['PRODUCT_TYPE'].severity.value=='MAJOR'


def test_same_master_detailed_difference_not_detectable(nlp,mm):
    assert compare('Blue shirt',nlp,mm,category='jacket')['PRODUCT_TYPE'].status==MismatchStatus.MATCH


@pytest.mark.parametrize('raw,expected', [('Navy Blue','blue'),('Charcoal','black'),('Grey Melange','grey_silver'),
    ('Burgundy','red'),('Peach','orange'),('Gold','gold'),('Beige','beige_nude')])
def test_actual_color_family_mapping(mapping,raw,expected):
    assert mapping.resolve(raw,'color')==(expected,None)


@pytest.mark.parametrize('raw',['Tshirts','t-shirt','Handbags','Wallets','Belts','Perfume and Body Mist'])
def test_real_source_ambiguity(mapping,raw):
    assert mapping.resolve(raw,'type')==(None,'AMBIGUOUS')


def test_unknown_not_other(mapping):
    assert mapping.resolve('spaceship','type')==(None,'UNMAPPED')
    assert mapping.resolve('other','type')==('other',None)
    assert mapping.resolve('Free Gifts','type')==('other',None)
    assert mapping.resolve('home','type')==(None,'UNMAPPED')
    assert mapping.resolve('chartreuse','color')==(None,'UNMAPPED')


def test_duplicate_and_conflict_diagnostics(tmp_path):
    shutil.copytree(MAPPING_DIR,tmp_path/'mapping')
    p=tmp_path/'mapping'/'colour_mapping.csv'
    with p.open('a',encoding='utf-8') as f: f.write('\nBlue,blue\nBlue,green\n')
    m=CanonicalMapping(tmp_path/'mapping')
    assert m.diagnostics['duplicate_color_rows']>=1
    assert m.diagnostics['ambiguous_color_keys']['blue']==['blue','green']
    assert m.resolve('Blue','color')==(None,'AMBIGUOUS')
    assert m.version!=CanonicalMapping().version


@pytest.mark.parametrize('title,expected,flag', [('Summer shirt','MISSING',None),
    ('Red Blue shirt','UNDETERMINED','COLOR_AMBIGUOUS'),('Color: chartreuse shirt','UNDETERMINED','COLOR_UNMAPPED'),
    ('Multicolor shirt','UNDETERMINED',None),('Unknown color shirt','UNDETERMINED',None)])
def test_missing_or_ambiguous_color(title,expected,flag,nlp,mm):
    t=nlp.extract(li(title)); r=findings(mm.compare(visual(),t))
    assert r['COLOR'].status.value==expected
    if flag: assert flag in t.extraction_flags


@pytest.mark.parametrize('title,expected', [('Blue','MISSING'),('Blue spaceship','UNDETERMINED'),
    ('Blue shirt jacket','UNDETERMINED'),('Blue t-shirt','UNDETERMINED'),('Blue handbag','UNDETERMINED')])
def test_missing_unknown_conflicting_type(title,expected,nlp,mm):
    assert compare(title,nlp,mm)['PRODUCT_TYPE'].status.value==expected


def test_ambiguous_mapping_keeps_single_detail_and_original_span(nlp,mapping):
    t=nlp.extract(li('  Blue T-shirt  '))
    _,t=mapping.normalize(visual(),t)
    assert t.claimed_type=='tshirt' and 'TYPE_AMBIGUOUS' in t.extraction_flags
    assert next(s.text for s in t.source_spans if s.attribute==AttributeName.PRODUCT_TYPE)=='T-shirt'


@pytest.mark.parametrize('title,language,typ,col', [
    ('  BEAUTIFUL    BLUE    SHIRT   ',LanguageTag.EN,'shirt','blue'),
    ('  قَمِيص     أَزْرَق  ',LanguageTag.AR,'shirt','blue'),
    ('فُسْتَان أَحْمَر',LanguageTag.AR,'dress','red'),
    ('Café 👗 Red Dress ✨',LanguageTag.EN,'dress','red'),
    ('  فستان    Red ',LanguageTag.MIXED,'dress','red'),
    ('Baby Blue Dress',LanguageTag.EN,'dress','blue'),
    ('Navy Blue Dress',LanguageTag.EN,'dress','blue'),
    ('تي شيرت بينك',LanguageTag.AR,'tshirt','pink'),
    ('Purple shirt',LanguageTag.EN,'shirt','purple'),
    ('Blue sports shoes',LanguageTag.EN,'sports shoes','blue'),
])
def test_original_input_spans(title,language,typ,col,nlp):
    listing=li(title); t=nlp.extract(listing)
    assert listing.seller_title==title
    assert t.claimed_type==typ and t.claimed_color==col and t.language_tag==language
    assert t.source_spans
    for s in t.source_spans:
        assert title[s.start:s.end]==s.text and s.source_field.value=='title'


def test_repeated_claim_not_ambiguous(nlp):
    t=nlp.extract(li('Red Red Dress'))
    assert t.claimed_color=='red' and 'COLOR_AMBIGUOUS' not in t.extraction_flags
    assert [s.text for s in t.source_spans if s.attribute==AttributeName.COLOR]==['Red','Red']


@pytest.mark.parametrize('title',['','   ', 'x'*301])
def test_invalid_title_still_rejected(title):
    with pytest.raises(ValidationError):li(title)


def test_description_and_seller_category_are_not_claim_sources(nlp):
    t=nlp.extract(li('Blue',seller_description='Red shoes',seller_category='footwear'))
    assert t.claimed_type is None and t.claimed_color=='blue'


def test_provider_interfaces_and_conformance(nlp,mm):
    assert isinstance(nlp,NLPProvider) and isinstance(mm,MismatchProvider)
    listings=[li('Blue shirt'),li('فستان أحمر'),li('Red Blue Dress'),li('Unknown product')]
    assert check_nlp_provider(nlp,listings,True,True)==[]
    assert check_mismatch_provider(mm,[(visual(),nlp.extract(l)) for l in listings],True)==[]
    assert isinstance(mm.compare(visual(),nlp.extract(listings[0])),MismatchReport)


@pytest.mark.parametrize('color',['unknown','multi','chartreuse'])
def test_visual_unusable_color_never_match(nlp,mm,color):
    r=compare('Blue shirt',nlp,mm,color=color)
    assert r['COLOR'].status==MismatchStatus.UNDETERMINED
    assert r['COLOR'].image_value is None and r['COLOR'].confidence is None


@pytest.mark.parametrize('title',['Blue shirt','shirt'])
def test_low_confidence_even_when_text_missing(nlp,mm,title):
    assert compare(title,nlp,mm,confidence=.69)['COLOR'].status==MismatchStatus.UNDETERMINED


def test_unavailable_evidence_even_when_missing(nlp,mm):
    v=visual(color=None,color_state=PredictionState.UNAVAILABLE)
    r=findings(mm.compare(v,nlp.extract(li('shirt'))))
    assert r['COLOR'].status==MismatchStatus.UNDETERMINED
    assert r['COLOR'].reason_code=='PROVIDER_FAILURE'


@pytest.fixture
def api(tmp_path):
    db=tmp_path/'day6.db'
    app=create_app(settings=Settings(mode='SQLITE',sqlite_path=str(db),provider_mode='REAL_NLP'))
    with TestClient(app,raise_server_exceptions=False) as c: yield c,db


def assess(c,title,lid='DEMO-LST-001',**kw):
    r=c.post('/assess',json=payload(title,lid,**kw))
    assert r.status_code==200,r.text
    body=r.json()
    assert body['mode']==body['assessment']['mode']==body['execution']['mode']=='STUB'
    assert body['provider_status']['nlp']['mode']=='REAL'
    assert body['provider_status']['cv']['is_stub'] is True
    assert body['storage']['durable']
    return body


def test_mixed_health_and_clean_assessment(api):
    c,db=api; h=c.get('/health').json()
    assert h['mode']=='STUB' and h['providers']['cv']['is_stub']
    assert h['providers']['nlp']['mode']==h['providers']['mismatch']['mode']=='REAL'
    assert h['real_integrations']['database']=='CONNECTED'
    assert 'MIXED PROVIDERS' in h['banner']
    a=assess(c,'Blue shirt')
    assert a['assessment']['review_state']=='READY'
    assert a['text_claims']['claimed_type']==a['visual_evidence']['predicted_type']=='apparel'
    assert 'DETAIL_TYPE_SHIRT' in a['text_claims']['extraction_flags']
    assert c.get('/listings/DEMO-LST-001').json()['assessment']==a['assessment']
    assert c.get('/review-queue').json()['total']==0


@pytest.mark.parametrize('lid,title,reason', [('DEMO-FAIL-CV','Blue shirt','PROVIDER_FAILURE'),
    ('DEMO-MALFORMED-CV','Blue shirt','PROVIDER_FAILURE'),('DEMO-BAD-ID-CV','Blue shirt','PROVIDER_FAILURE'),
    ('DEMO-UNKNOWN-CV','Blue shirt','IMAGE_PREDICTION_UNKNOWN'),('DEMO-LST-005','Blue shirt','LOW_CONFIDENCE'),
    ('DEMO-UNSUPPORTED-TYPE','Blue shirt','UNSUPPORTED_CATEGORY'),('DEMO-LST-001','Blue t-shirt','TEXT_CLAIM_UNCERTAIN')])
def test_safe_pipeline_failures(api,lid,title,reason):
    c,_=api;a=assess(c,title,lid)
    assert a['assessment']['review_state']!='READY'
    assert findings(a['mismatch_report'])['PRODUCT_TYPE']['reason_code']==reason
    assert not any(f['field']=='PRODUCT_TYPE' for f in a['suggested_fixes'])
    if lid.startswith(('DEMO-FAIL','DEMO-MALFORMED','DEMO-BAD')):assert a['provider_issues']


def test_explicit_unsupported_seller_category(api):
    c,_=api;a=assess(c,'Blue shirt',seller_category='home')
    assert a['assessment']['review_state']=='NEEDS_REVIEW'
    assert 'UNSUPPORTED_CATEGORY' in a['evidence_flags']
    assert a['visual_evidence']['predicted_type']=='apparel'
    f=findings(a['mismatch_report'])['PRODUCT_TYPE']
    assert f['status']=='UNDETERMINED' and f['reason_code']=='UNSUPPORTED_CATEGORY'
    assert f['image_value']=='apparel'


def test_original_title_and_suggestion_persist_exactly(api):
    c,db=api; title='  Red    shirt  ';a=assess(c,title,'DEMO-LST-002')
    fix=next(f for f in a['suggested_fixes'] if f['field']=='COLOR')
    assert fix['original_text']==title and fix['proposed_text']=='  Blue    shirt  '
    with SqliteRepository(db) as r:
        assert r.get_listing('DEMO-LST-002').listing.seller_title==title
        assert r.get_suggested_fix(fix['suggestion_id']).original_text==title


def test_persistent_queue_and_reassessment_history(api):
    c,db=api;a=assess(c,'Blue sneakers','DEMO-LST-003')
    assert findings(a['mismatch_report'])['PRODUCT_TYPE']['status']=='MISMATCH'
    q=c.get('/review-queue').json();assert q['queue_status']=='SQLITE_DURABLE' and q['storage']['durable']
    assert [i['listing']['listing_id'] for i in q['items']]==['DEMO-LST-003']
    assess(c,'Blue shirt','DEMO-LST-003')
    assert c.get('/review-queue').json()['total']==0
    with SqliteRepository(db) as r:
        h=r.get_assessment_history('DEMO-LST-003')
        assert len(h)==2 and h[0].review_state.value=='NEEDS_REVIEW' and h[1].review_state.value=='READY'


@pytest.mark.parametrize('choice,expected',[('ACCEPT','ACCEPTED'),('EDIT','EDITED'),('IGNORE','IGNORED')])
def test_decision_validation_replay_and_reopen(tmp_path,choice,expected):
    db=tmp_path/'choice.db';cfg=Settings(mode='SQLITE',sqlite_path=str(db),provider_mode='REAL_NLP')
    lid='DEMO-LST-002'; original='Red shirt'
    with TestClient(create_app(settings=cfg)) as c:
        a=assess(c,original,lid);f=a['suggested_fixes'][0]
        d=dict(decision_id='DAY6-'+choice,listing_id=lid,suggestion_id=f['suggestion_id'],choice=choice,
               decided_at=datetime.now(timezone.utc).isoformat())
        if choice=='EDIT':
            assert c.post(f'/listings/{lid}/decisions',json=d).status_code==422
            assert c.post(f'/listings/{lid}/decisions',json={**d,'edited_text':original}).status_code==422
            d['edited_text']='Blue cotton-style shirt' # seller-supplied text is not extracted/validated for material
        elif choice!='EDIT':
            assert c.post(f'/listings/{lid}/decisions',json={**d,'edited_text':'wrong'}).status_code==422
        result=c.post(f'/listings/{lid}/decisions',json=d)
        assert result.status_code==201,result.text
        assert result.json()['suggestion_status']==expected and result.json()['persisted'] and not result.json()['published']
        assert c.post(f'/listings/{lid}/decisions',json=d).json()['replay'] is True
        assert c.post(f'/listings/{lid}/decisions',json={**d,'decision_id':'OTHER-ID'}).status_code==409
    with TestClient(create_app(settings=cfg)) as c:
        assert c.get(f'/listings/{lid}').json()['listing']['seller_title']==original
        assert c.get('/review-queue').json()['total']==1
        assert c.post(f'/listings/{lid}/decisions',json=d).json()['replay'] is True
    with SqliteRepository(db) as r:
        saved=r.get_seller_decisions(lid)
        assert len(saved)==1 and saved[0].choice.value==choice
        assert r.schema_version()==2
    with sqlite3.connect(db) as conn:assert conn.execute('PRAGMA foreign_key_check').fetchall()==[]


def test_explicit_storage_failure_no_success_or_fallback(tmp_path):
    r=SqliteRepository(tmp_path/'bad.db');app=create_app(repo=r,settings=Settings(provider_mode='REAL_NLP'))
    r.close()
    with TestClient(app,raise_server_exceptions=False) as c:
        assert c.get('/health').json()['real_integrations']['database']=='UNAVAILABLE'
        response=c.post('/assess',json=payload())
        assert response.status_code==503 and response.json()['error']['code']=='STORAGE_UNAVAILABLE'


def test_provider_mode_fails_closed():
    with pytest.raises(ValueError):create_app(settings=Settings(provider_mode='UNKNOWN'))


def test_mapping_failure_converted_to_safe_review(tmp_path,mm):
    class BadMapping:
        def normalize(self,*a):raise RuntimeError('private mapping error')
    provider=CanonicalMismatchProvider(BadMapping())
    with TestClient(create_app(nlp=RealNLPProvider(),mismatch=provider),raise_server_exceptions=False) as c:
        r=c.post('/assess',json=payload())
        assert r.status_code==200 and r.json()['assessment']['review_state']=='NEEDS_REVIEW'
        assert r.json()['provider_issues'][0]['code']=='MISMATCH_PROVIDER_UNAVAILABLE'
        assert 'private mapping error' not in r.text


def test_concurrent_startup_stress(tmp_path):
    for i in range(10):
        db=tmp_path/f'start-{i}.db'
        def start(_):
            with SqliteRepository(db) as r:assert r.schema_version()==2
        with ThreadPoolExecutor(max_workers=6) as pool:list(pool.map(start,range(6)))
        with sqlite3.connect(db) as c:assert c.execute('SELECT COUNT(*) FROM schema_migrations').fetchone()[0]==2


@pytest.mark.parametrize('identical',[True,False])
def test_concurrent_api_decisions_are_atomic(tmp_path,identical):
    db=tmp_path/'decision-race.db';cfg=Settings(mode='SQLITE',sqlite_path=str(db),provider_mode='REAL_NLP');lid='DEMO-LST-002'
    with TestClient(create_app(settings=cfg)) as first, TestClient(create_app(settings=cfg)) as second:
        a=assess(first,'Red shirt',lid);fix=a['suggested_fixes'][0]
        d=dict(decision_id='RACE-1',listing_id=lid,suggestion_id=fix['suggestion_id'],choice='ACCEPT',decided_at=datetime.now(timezone.utc).isoformat())
        other=d if identical else {**d,'decision_id':'RACE-2','choice':'IGNORE'}
        with ThreadPoolExecutor(max_workers=2) as pool:
            r1=pool.submit(first.post,f'/listings/{lid}/decisions',json=d)
            r2=pool.submit(second.post,f'/listings/{lid}/decisions',json=other)
            results=[r1.result(),r2.result()]
        if identical:
            assert [r.status_code for r in results]==[201,201]
            assert sorted(r.json()['replay'] for r in results)==[False,True]
        else: assert sorted(r.status_code for r in results)==[201,409]
    with SqliteRepository(db) as r:assert len(r.get_seller_decisions(lid))==1


def test_closed_db_retrieval_and_decision_error_is_structured(tmp_path):
    db=tmp_path/'closed.db';repo=SqliteRepository(db)
    app=create_app(repo=repo,settings=Settings(provider_mode='REAL_NLP'))
    with TestClient(app,raise_server_exceptions=False) as c:
        a=assess(c,'Red shirt','DEMO-LST-002');repo.close()
        dec=dict(decision_id='D6-CLOSED',listing_id='DEMO-LST-002',suggestion_id=a['suggested_fixes'][0]['suggestion_id'],choice='ACCEPT',decided_at=datetime.now(timezone.utc).isoformat())
        for r in [c.get('/listings/DEMO-LST-002'),c.get('/review-queue'),c.post('/listings/DEMO-LST-002/decisions',json=dec)]:
            assert r.status_code==503 and r.json()['error']['code']=='STORAGE_UNAVAILABLE'
