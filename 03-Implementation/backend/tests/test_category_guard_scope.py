"""Regression for independent title-vs-image comparison; fixture scores are not model metrics."""
import pytest
from fastapi.testclient import TestClient
from app.config import Settings, ReviewPolicy
from app.main import create_app
from app.providers.mock_cv import MockCVProvider
from app.providers.catalog_nlp import CatalogTitleNLPProvider
from app.schemas import VisualEvidence
from app.enums import PredictionState


class FixedCV(MockCVProvider):
    def __init__(self, *, color='yellow', type_confidence=.71, color_confidence=.85, clip_type=None):
        self.color=color; self.type_confidence=type_confidence; self.color_confidence=color_confidence; self.clip_type=clip_type
    def predict(self, listing):
        return VisualEvidence(listing_id=listing.listing_id, model_version='FIXTURE-ONLY',
            predicted_type='apparel', type_confidence=self.type_confidence,
            predicted_color=self.color, color_confidence=self.color_confidence,
            color_state=PredictionState.PREDICTED if self.color else PredictionState.UNKNOWN,
            clip_type=self.clip_type, provider_meta=self.meta,
            image_flags=[] if self.color else ['LOW_CONFIDENCE_COLOR','IMAGE_TENTATIVE_COLOR_YELLOW_04863',
                'IMAGE_EXPERIMENTAL_TTA_1_YELLOW_05836','IMAGE_EXPERIMENTAL_CLIP_1_YELLOW_09786'])


def assess(client, title, category, lid):
    response=client.post('/assess',json={'listing_id':lid,'product_id':'P','image_path_or_upload_ref':'fixture.jpg',
        'seller_title':title,'seller_category':category,'seller_description':'Not used for title extraction'})
    assert response.status_code==200,response.text
    data=response.json(); findings={f['name']:f for f in data['mismatch_report']['attributes']}
    return data,findings


def client(cv):
    return TestClient(create_app(cv=cv,nlp=CatalogTitleNLPProvider(),settings=Settings(provider_mode='REAL_NLP',cross_master_severity='CRITICAL')))


@pytest.mark.parametrize('category',[None,'apparel','footwear'])
def test_supported_type_conflict_not_erased_by_seller_category(category):
    with client(FixedCV(color=None,color_confidence=None)) as c:
        a,f=assess(c,"Women's Black Running Shoes",category,'TEST-DRESS')
        assert a['visual_evidence']['predicted_type']=='apparel' and a['visual_evidence']['type_confidence']==.71
        assert f['PRODUCT_TYPE']['status']=='MISMATCH' and f['PRODUCT_TYPE']['reason_code']=='TYPE_CONFLICT'
        assert f['PRODUCT_TYPE']['image_value']=='apparel' and f['PRODUCT_TYPE']['text_value']=='footwear'
        assert f['COLOR']['status']=='UNDETERMINED' and f['COLOR']['reason_code']=='IMAGE_PREDICTION_UNKNOWN'
        assert a['assessment']['review_state']=='HIGH_PRIORITY'
        assert 'UNSUPPORTED_CATEGORY' not in a['evidence_flags']
        assert ('IMAGE_SELLER_CATEGORY_CONFLICT' in a['evidence_flags'])==(category=='footwear')
        assert not any(x['field']=='COLOR' for x in a['suggested_fixes'])
        assert not any(x['field']=='PRODUCT_TYPE' and 'REPLACE' in x['template_id'] for x in a['suggested_fixes'])


def test_two_reliable_conflicts_reported():
    with client(FixedCV()) as c:
        a,f=assess(c,"Women's Black Running Shoes",'footwear','TEST-BOTH')
        assert {k:v['reason_code'] for k,v in f.items()}=={'PRODUCT_TYPE':'TYPE_CONFLICT','COLOR':'COLOR_CONFLICT'}
        assert a['assessment']['inconsistency_level']=='MULTI_ATTRIBUTE'
        assert a['assessment']['review_state']=='HIGH_PRIORITY'


def test_category_only_disagreement_routes_review_without_fabricated_title_finding():
    with client(FixedCV()) as c:
        a,f=assess(c,"Women's Yellow Summer Dress",'footwear','TEST-CATEGORY')
        assert all(x['status']=='MATCH' for x in f.values())
        assert a['assessment']['review_state']=='NEEDS_REVIEW'
        assert 'IMAGE_SELLER_CATEGORY_CONFLICT' in a['evidence_flags']
        assert any(x['rule_id']=='PROV-SELLER-CATEGORY-CONFLICT-TO-REVIEW' for x in a['policy']['rules_applied'])
        assert not a['suggested_fixes']


def test_corrected_metadata_ready_and_visual_values_unchanged():
    with client(FixedCV()) as c:
        bad,_=assess(c,"Women's Black Running Shoes",'footwear','TEST-WRONG')
        ok,f=assess(c,"Women's Yellow Summer Dress",'apparel','TEST-CORRECT')
        assert ok['assessment']['review_state']=='READY'
        assert all(x['status']=='MATCH' for x in f.values())
        for k in ['predicted_type','type_confidence','predicted_color','color_confidence']:
            assert bad['visual_evidence'][k]==ok['visual_evidence'][k]


@pytest.mark.parametrize('category,clip,conf,reason', [('unmapped-category',None,.71,'UNSUPPORTED_CATEGORY'),('footwear','other',.71,'IMAGE_SCOPE_DISAGREEMENT'),('footwear',None,.69,'LOW_CONFIDENCE')])
def test_true_scope_and_low_confidence_remain_uncertain(category,clip,conf,reason):
    with client(FixedCV(type_confidence=conf,clip_type=clip)) as c:
        a,f=assess(c,"Women's Black Running Shoes",category,'TEST-GUARD')
        assert a['visual_evidence']['predicted_type']=='apparel'
        assert f['PRODUCT_TYPE']['image_value']=='apparel' and f['PRODUCT_TYPE']['status']=='UNDETERMINED'
        assert f['PRODUCT_TYPE']['reason_code']==reason
        assert a['assessment']['review_state']!='READY'
        assert not any(x['field']=='PRODUCT_TYPE' for x in a['suggested_fixes'])
