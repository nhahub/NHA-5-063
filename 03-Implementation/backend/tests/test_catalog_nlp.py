import pytest
from app.providers.catalog_nlp import CatalogTitleNLPProvider
from app.providers.canonical import CanonicalMapping
from app.schemas import ListingInput

def listing(title):return ListingInput(listing_id='test',product_id='test',image_path_or_upload_ref='fixture.jpg',seller_title=title)

# All source canonical groups, not titles or labels selected from the manual test set.
GROUPS={}
for r in CanonicalMapping().category_rows:GROUPS.setdefault(r['canonical_group'],set()).add(r['master_5'])
@pytest.mark.parametrize('name,labels',sorted(GROUPS.items()))
def test_source_group_coverage(name,labels):
    p=CatalogTitleNLPProvider();title='Product blue '+name;v=p.extract(listing(title))
    if name=='skin':assert v.claimed_type is None and 'TYPE_UNMAPPED' in v.extraction_flags
    elif len(labels)==1:assert v.claimed_type==next(iter(labels))
    else:assert v.claimed_type is None
    assert v.claimed_color=='blue'
    assert all(title[s.start:s.end]==s.text for s in v.source_spans)

@pytest.mark.parametrize('title',['blue shirt with heels','blue fragrance and footwear'])
def test_conflicting_group_and_m1_alias_is_uncertain(title):
    t=CatalogTitleNLPProvider().extract(listing(title));assert t.claimed_type is None and 'TYPE_AMBIGUOUS' in t.extraction_flags

def test_catalog_adapter_preserves_m1_arabic():
    t=CatalogTitleNLPProvider().extract(listing('فستان أزرق'));assert t.claimed_type=='dress' and t.claimed_color=='blue'

def test_real_mode_uses_catalog_provider_only():
    from app.main import create_app
    from app.config import Settings
    from app.providers.mock_cv import MockCVProvider
    from app.providers.real_nlp import RealNLPProvider
    a=create_app(settings=Settings(provider_mode='REAL_NLP'))
    assert type(a.state.nlp) is RealNLPProvider
