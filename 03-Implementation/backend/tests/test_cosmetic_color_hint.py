from PIL import Image, ImageDraw
import pytest
from app.services.cosmetic_color_hint import cosmetic_hint

@pytest.fixture
def example(tmp_path):
    p=tmp_path/'cosmetic.png'; im=Image.new('RGB',(160,200),'white'); d=ImageDraw.Draw(im)
    d.rectangle((66,25,88,85),fill=(220,133,148)); d.rectangle((64,86,90,170),fill=(30,30,30)); im.save(p)
    return p

def raw(**kw):
    return dict(predicted_type='personal care',type_confidence=.99,predicted_color='UNDETERMINED',image_flags=['LOW_CONFIDENCE_COLOR'],extras={'raw_color':'pink'}) | kw

def test_cue(example):
    assert cosmetic_hint(example,raw())=='pink'

@pytest.mark.parametrize('change',[{'predicted_type':'apparel'},{'predicted_color':'pink'},{'type_confidence':.8},{'image_flags':['LOW_CONFIDENCE_COLOR','BLURRY']},{'extras':{'raw_color':'red'}},{'extras':{}},{'image_flags':[]}])
def test_no_cue(example,change):
    assert cosmetic_hint(example,raw(**change)) is None

def test_blank(tmp_path):
    p=tmp_path/'blank.png'; Image.new('RGB',(160,200),'white').save(p)
    assert cosmetic_hint(p,raw()) is None

def test_no_tube(example):
    im=Image.open(example); ImageDraw.Draw(im).rectangle((64,86,90,170),fill='white'); im.save(example)
    assert cosmetic_hint(example,raw()) is None
