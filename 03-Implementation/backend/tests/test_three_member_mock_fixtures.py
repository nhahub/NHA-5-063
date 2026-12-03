import json
from pathlib import Path
import pytest
from app.providers.real_nlp import RealNLPProvider
from app.providers.canonical import CanonicalMismatchProvider
from app.schemas import ListingInput,VisualEvidence,TextClaims,MismatchReport
ROOT=Path(__file__).resolve().parents[1]
CASES=json.loads((ROOT/'nlp/fixtures/mock_bilingual_cases.json').read_text(encoding='utf-8'))
@pytest.mark.parametrize('title,typ,col,expected_type,expected_color,language',CASES)
def test_bilingual_mock(title,typ,col,expected_type,expected_color,language):
    listing=ListingInput(listing_id='MOCK-TEXT',product_id='MOCK-PRODUCT',image_path_or_upload_ref='fixture.jpg',seller_title=title)
    text=RealNLPProvider().extract(listing);assert isinstance(text,TextClaims) and not text.provider_meta.is_stub
    assert text.language_tag.value==language
    assert all(title[x.start:x.end]==x.text for x in text.source_spans)
    evidence=VisualEvidence(listing_id=listing.listing_id,predicted_type=typ,predicted_color=col,type_confidence=.95,color_confidence=.95,model_version='MOCK-FIXTURE')
    report=CanonicalMismatchProvider().compare(evidence,text);assert isinstance(report,MismatchReport)
    findings={x.name.value:x.status.value for x in report.attributes};assert findings=={'PRODUCT_TYPE':expected_type,'COLOR':expected_color}
