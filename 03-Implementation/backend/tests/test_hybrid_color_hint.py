from PIL import Image, ImageDraw
import pytest
from app.services.hybrid_color_hint import hybrid_hint

def raw(**kw):
    return dict(predicted_type='footwear',type_confidence=.995,predicted_color='UNDETERMINED',image_flags=['LOW_CONFIDENCE_COLOR'],extras={'raw_color':'black'}) | kw

def photo(color=(25,25,25)):
    im=Image.new('RGB',(160,200),'white'); ImageDraw.Draw(im).ellipse((50,30,110,170),fill=color);return im

def test_black(): assert hybrid_hint(photo(),raw())=='black'
def test_blue(): assert hybrid_hint(photo((35,80,190)),raw(extras={'raw_color':'blue'}))=='blue'
@pytest.mark.parametrize('kw',[{'predicted_type':'personal care'},{'type_confidence':.8},{'predicted_color':'black'},{'image_flags':['LOW_CONFIDENCE_COLOR','BLURRY']},{'extras':{'raw_color':'red'}},{'extras':{}},{'image_flags':['LOW_CONFIDENCE_COLOR','TOO_DARK']}])
def test_reject(kw): assert hybrid_hint(photo(),raw(**kw)) is None

def test_blank(): assert hybrid_hint(Image.new('RGB',(160,200),'white'),raw()) is None

def test_dark(): assert hybrid_hint(Image.new('RGB',(160,200),'black'),raw()) is None

def test_multicolor():
    im=photo();ImageDraw.Draw(im).rectangle((80,45,109,155),fill=(220,25,25));assert hybrid_hint(im,raw()) is None


def test_tentative_is_separate_from_prediction():
    from app.services.hybrid_color_hint import tentative_flag
    assert tentative_flag(raw(color_confidence=.4231))=='IMAGE_TENTATIVE_COLOR_BLACK_04231'
    assert tentative_flag(raw(color_confidence=float('nan'))) is None
    assert tentative_flag(raw(color_confidence=.4,image_flags=['LOW_CONFIDENCE_COLOR','BLURRY'])) is None
    assert tentative_flag(raw(color_confidence=.4,predicted_color='black')) is None
