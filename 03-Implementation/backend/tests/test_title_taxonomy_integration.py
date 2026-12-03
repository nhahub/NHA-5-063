"""Runtime title fix regressions; these are not independent accuracy metrics."""
import pytest
from app.providers.catalog_nlp import CatalogTitleNLPProvider
from app.providers.canonical import CanonicalMapping, CanonicalMismatchProvider
from app.schemas import ListingInput, VisualEvidence

TITLE="Oversize Men's Black Relaxed Fit Round Neck Short Sleeve Casual Everyday T-Shirt"
@pytest.fixture(scope='module')
def nlp(): return CatalogTitleNLPProvider()

def extract(nlp,title):
    t=nlp.extract(ListingInput(listing_id='TAX',product_id='P',image_path_or_upload_ref='fixture.jpg',seller_title=title))
    assert all(title[s.start:s.end]==s.text for s in t.source_spans)
    return t

@pytest.mark.parametrize('title,expected',[(TITLE,'apparel'),('black tshirts','apparel'),('black t shirt','apparel'),('Black tee','apparel'),('تي شيرت اسود','apparel'),('black belts','accessories'),('brown clutch bag','accessories'),('black handbags','accessories'),('black laptop bag','accessories'),('black wallets','accessories'),('red scarves','accessories'),('red necktie','accessories'),('pink perfume and body mist','personal care'),('black tie dye t-shirt','apparel'),('Crocs Men Red Flip Flops','footwear'),('blue shoe laces','accessories'),('black jeans','apparel'),('red nail polish','personal care')])
def test_explicit_title_rules(nlp,title,expected):
    t=extract(nlp,title);assert t.claimed_type==expected and 'TYPE_AMBIGUOUS' not in t.extraction_flags
    assert 'TYPE_TITLE_TAXONOMY_V1' in t.extraction_flags

@pytest.mark.parametrize('title',['black t-shirt and handbag','black wristbands','black t-shirt and free gifts','blue t-shirt with shoes','black t-shirt and heels'])
def test_conflict_remains_uncertain(nlp,title):
    t=extract(nlp,title);assert t.claimed_type is None and 'TYPE_AMBIGUOUS' in t.extraction_flags

@pytest.mark.parametrize('image_type,confidence,expected', [('apparel',.98,'MATCH'),('footwear',.98,'MISMATCH'),('apparel',.65,'UNDETERMINED')])
def test_comparison_does_not_force_match(nlp,image_type,confidence,expected):
    t=extract(nlp,TITLE)
    v=VisualEvidence(listing_id='TAX',predicted_type=image_type,predicted_color='black',type_confidence=confidence,color_confidence=.98,model_version='SYNTHETIC-FIXTURE')
    r=CanonicalMismatchProvider(cross_master_severity='CRITICAL').compare(v,t)
    f=r.attributes[0];assert f.status.value==expected and f.image_value==image_type
    assert r.attributes[1].status.value=='MATCH'
    if expected=='MISMATCH':assert f.severity.value=='CRITICAL'

def test_source_mapping_unchanged(nlp):
    m=CanonicalMapping();assert m.version=='cc89b9419c8d'
    assert m.resolve('tshirt','type')==(None,'AMBIGUOUS')
    assert extract(nlp,TITLE).claimed_type=='apparel'
