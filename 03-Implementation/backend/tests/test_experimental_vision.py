import numpy as np
import pytest
from PIL import Image
from types import SimpleNamespace
from app.services import experimental_vision as ev

@pytest.fixture
def raw():
    return dict(predicted_color='UNDETERMINED',predicted_type='footwear',image_flags=['LOW_CONFIDENCE_COLOR'],extras={'raw_color':'black'})

@pytest.fixture
def image(tmp_path):
    p=tmp_path/'image.png';Image.new('RGB',(80,80),'black').save(p);return p

@pytest.fixture
def inference():
    return SimpleNamespace(model_fn=lambda im:(np.zeros(5),np.arange(13)[::-1]),thr={'colour':{'temperature':1}})

def test_default_off(monkeypatch,raw,image,inference):
    monkeypatch.delenv('SMARTLISTING_EXPERIMENTAL_VISION',raising=False)
    assert ev.diagnostics(inference,image,raw)==[]

@pytest.mark.parametrize('flag',['BLURRY','TOO_DARK','LOW_CONFIDENCE_TYPE','IMAGE_UNREADABLE'])
def test_quality_blocks(monkeypatch,raw,image,inference,flag):
    monkeypatch.setenv('SMARTLISTING_EXPERIMENTAL_VISION','1');raw['image_flags'].append(flag)
    assert ev.diagnostics(inference,image,raw)==[]

def test_tta_and_missing_clip(monkeypatch,raw,image,inference):
    monkeypatch.setenv('SMARTLISTING_EXPERIMENTAL_VISION','1');monkeypatch.delenv('SMARTLISTING_CLIP_DIR',raising=False)
    result=ev.diagnostics(inference,image,raw)
    assert result[0].startswith('IMAGE_EXPERIMENTAL_TTA_1_BLACK_')
    assert len(result)==4 and 'IMAGE_EXPERIMENTAL_CLIP_NOT_CONFIGURED' in result
    assert raw['predicted_color']=='UNDETERMINED'

def test_clip_failure_preserves_tta(monkeypatch,raw,image,inference):
    monkeypatch.setenv('SMARTLISTING_EXPERIMENTAL_VISION','1');monkeypatch.setenv('SMARTLISTING_CLIP_DIR','missing')
    def fail(*a):raise RuntimeError('missing')
    monkeypatch.setattr(ev,'clip_scores',fail)
    result=ev.diagnostics(inference,image,raw)
    assert 'IMAGE_EXPERIMENTAL_CLIP_UNAVAILABLE' in result and len(result)==4

def test_clip_agreement_mock(monkeypatch,raw,image,inference):
    monkeypatch.setenv('SMARTLISTING_EXPERIMENTAL_VISION','1');monkeypatch.setenv('SMARTLISTING_CLIP_DIR','mock')
    monkeypatch.setattr(ev,'clip_scores',lambda *a:np.eye(13)[0])
    result=ev.diagnostics(inference,image,raw)
    assert 'IMAGE_EXPERIMENTAL_CLIP_CNN_AGREE' in result and len(result)==8

@pytest.mark.parametrize('scores',[np.ones(13),np.full(13,np.nan),np.ones(3)])
def test_invalid_scores(scores):
    with pytest.raises(ValueError):ev.score_flags('TTA',scores)


@pytest.mark.parametrize('score,expected',[(.60,True),(.69,True),(.6999,True),(.70,False),(.95,False),(None,False),(float('nan'),False)])
def test_comparison_gap(raw, score, expected):
    raw.update(predicted_color='black',color_confidence=score,image_flags=[])
    assert ev.eligible(raw) == expected


def test_gap_diagnostics_advisory(monkeypatch,raw,image,inference):
    import copy
    raw.update(predicted_color='black',color_confidence=.69,image_flags=[])
    original=copy.deepcopy(raw)
    monkeypatch.setenv('SMARTLISTING_EXPERIMENTAL_VISION','1')
    monkeypatch.setenv('SMARTLISTING_CLIP_DIR','mock')
    monkeypatch.setattr(ev,'clip_scores',lambda *a:np.eye(13)[0])
    assert 'IMAGE_EXPERIMENTAL_CLIP_CNN_AGREE' in ev.diagnostics(inference,image,raw)
    assert raw == original
    assert ev.diagnostics(inference,image,raw,.65)==[]
    raw['image_flags']=['BLURRY']
    assert ev.diagnostics(inference,image,raw)==[]


def test_slow_clip_keeps_tta_and_does_not_queue(monkeypatch,raw,image,inference):
    import threading
    gate=threading.Event()
    lane=ev._Lane('test-clip')
    monkeypatch.setattr(ev,'_clip_lane',lane)
    monkeypatch.setattr(ev,'CLIP_BUDGET',.02)
    monkeypatch.setenv('SMARTLISTING_EXPERIMENTAL_VISION','1')
    monkeypatch.setenv('SMARTLISTING_CLIP_DIR','mock')
    calls=[]
    def slow(*args):
        calls.append(1);gate.wait(2);return np.eye(13)[0]
    monkeypatch.setattr(ev,'clip_scores',slow)
    try:
        for _ in range(2):
            flags=ev.diagnostics(inference,image,raw)
            assert 'IMAGE_EXPERIMENTAL_CLIP_UNAVAILABLE' in flags
            assert any(x.startswith('IMAGE_EXPERIMENTAL_TTA_1_') for x in flags)
        assert calls==[1]
    finally:
        gate.set();lane.pool.shutdown(wait=True)


def test_advisory_error_keeps_primary_result():
    from app.providers.mock_cv import MockCVProvider
    from app.providers.mock_nlp import MockNLPProvider, StubMismatchProvider
    from app.services.orchestrator import AssessmentOrchestrator
    from app.schemas import ListingInput
    class CV(MockCVProvider):
        def predict(self,listing):
            v=super().predict(listing)
            return v.model_copy(update={'image_flags':v.image_flags+['IMAGE_EXPERIMENTAL_ELIGIBLE']})
        def advisory(self,*args):
            raise RuntimeError('optional failure')
    listing=ListingInput(listing_id='DEMO-LST-001',product_id='P',image_path_or_upload_ref='upload://x',seller_title='DEMO Blue Summer Dress')
    baseline=AssessmentOrchestrator(MockCVProvider(),MockNLPProvider(),StubMismatchProvider()).assess(listing)
    result=AssessmentOrchestrator(CV(),MockNLPProvider(),StubMismatchProvider()).assess(listing)
    assert result.provider_status['cv']['status']=='OK' and not result.issues
    assert result.visual_evidence.predicted_type==baseline.visual_evidence.predicted_type
    assert result.visual_evidence.predicted_color==baseline.visual_evidence.predicted_color
    assert result.assessment.review_state==baseline.assessment.review_state
    assert 'IMAGE_EXPERIMENTAL_VISION_UNAVAILABLE' in result.visual_evidence.image_flags


def test_fusion_is_advisory_and_category_aware():
    p=np.zeros(13);p[0]=.51;p[1]=.49
    q=np.eye(13)[1]
    assert ev.fused_candidate(p,q,'apparel')[0].startswith('IMAGE_EXPERIMENTAL_FUSION_1_WHITE_')
    assert ev.fused_candidate(p,q,'other')==[]
    with pytest.raises(ValueError):ev.fused_candidate(np.ones(13),q,'apparel')
