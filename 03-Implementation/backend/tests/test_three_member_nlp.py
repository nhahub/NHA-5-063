import pytest
from app.providers.real_nlp import RealNLPProvider
from app.providers.canonical import CanonicalMismatchProvider,CanonicalMapping
from app.schemas import ListingInput,TextClaims,VisualEvidence,MismatchReport
from app.enums import AttributeName

def extract(title):
    t=RealNLPProvider().extract(ListingInput(listing_id='NLP-REG',product_id='P',image_path_or_upload_ref='test.jpg',seller_title=title))
    assert isinstance(t,TextClaims) and not t.provider_meta.is_stub
    assert all(title[s.start:s.end]==s.text for s in t.source_spans)
    return t
@pytest.mark.parametrize('title,color',[('Cream jacket','white'),('Rose skirt','pink'),('Tan shoes','brown'),('Steel watch','grey_silver'),('Metallic watch','grey_silver'),('أحمر شفاه وردي','pink'),('أَحْمَر شفاه','') ,('أحمر شفاه أحمر','red'),('Red أحمر شفاه','red')])
def test_mapping_and_lexicalized_type(title,color):
    t=extract(title); assert (t.claimed_color or '')==color;assert 'COLOR_AMBIGUOUS' not in t.extraction_flags

def test_other_literal_not_unknown_fallback():
    assert extract('Blue other').claimed_type=='other';assert extract('Blue spaceship').claimed_type is None

@pytest.mark.parametrize('title,typ',[('Blue jacket','apparel'),('Blue sneakers','footwear'),('Blue watch','accessories'),('Blue lipstick','personal care'),('Blue football','other')])
def test_canonical_contract(title,typ):
    t=extract(title);v=VisualEvidence(listing_id=t.listing_id,predicted_type=typ,predicted_color='blue',type_confidence=.9,color_confidence=.9,model_version='FIXTURE')
    r=CanonicalMismatchProvider().compare(v,t);assert isinstance(r,MismatchReport);assert all(x.status.value=='MATCH' for x in r.attributes)

def test_all_source_color_aliases_added_resolve():
    m=CanonicalMapping()
    for raw in ['Cream','Rose','Tan','Steel','Metallic']:
        assert extract(raw+' jacket').claimed_color==m.resolve(raw,'color')[0]
