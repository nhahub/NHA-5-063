"""REAL display vocabulary: functional checks, not independent model metrics."""
import pytest
from app.enums import AttributeName as A, SkipCode
from app.providers.catalog_nlp import CatalogTitleNLPProvider
from app.providers.canonical import CanonicalMapping
from app.providers.real_cv import COLOR_LABELS
from app.services.suggestion_engine import SuggestedFixEngine
from app.services.suggestion_templates import REAL_COLOR_WORDS, REAL_VOCABULARY
from tests.day4_helpers import evidence, listing, span

ENGINE = SuggestedFixEngine(vocabulary=REAL_VOCABULARY)
PARSER = CatalogTitleNLPProvider()


def test_vocabulary_matches_frozen_color_families():
    assert set(REAL_COLOR_WORDS) == COLOR_LABELS == CanonicalMapping().color_families - {'multi','unknown'}


@pytest.mark.parametrize('family', sorted(COLOR_LABELS))
@pytest.mark.parametrize('lang', ['en','ar'])
def test_all_color_words_round_trip_through_real_parser(family, lang):
    word = REAL_COLOR_WORDS[family][lang]
    title = f'Handbag {word}' if lang == 'en' else f'حقيبة {word}'
    assert PARSER.extract(listing(title)).claimed_color == family
    claimed = 'blue' if family == 'red' else 'red'
    old_word = REAL_COLOR_WORDS[claimed][lang]
    old = f'Handbag {old_word}' if lang == 'en' else f'حقيبة {old_word}'
    li,v,t,r = evidence(old, claimed_color=claimed,pred_color=family, lang=lang,COLOR=old_word)
    res = ENGINE.generate(li,v,t,r)
    assert res.fixes[0].template_id == 'COLOR_CONFLICT_REPLACE_V1'
    assert res.fixes[0].proposed_text == title


def test_handbag_reproduction():
    title = "Women's Red Leather Handbag"
    li,v,_,_ = evidence(title, claimed_type='accessories',pred_type='accessories',pred_color='brown',cc=.96)
    t = PARSER.extract(li)
    from app.providers.canonical import CanonicalMismatchProvider
    r = CanonicalMismatchProvider().compare(v,t)
    fix = ENGINE.generate(li,v,t,r).fixes[0]
    assert fix.proposed_text == "Women's Brown Leather Handbag"
    assert fix.original_text == title
    assert fix.template_id == 'COLOR_CONFLICT_REPLACE_V1'


@pytest.mark.parametrize('family',['unknown','multi','teal'])
def test_unknown_or_noncanonical_color_still_review_only(family):
    li,v,t,r = evidence('Red Handbag',pred_color=family,COLOR='Red')
    assert ENGINE.generate(li,v,t,r).fixes[0].template_id == 'COLOR_CONFLICT_REVIEW_V1'


@pytest.mark.parametrize('case',['ambiguous','stale','mixed','low-confidence','bad-image'])
def test_existing_safety_guards_for_brown(case):
    kw = {'COLOR':'Red','pred_color':'brown'}
    if case == 'ambiguous':
        title = 'Red Red Handbag';kw['spans']=[span(A.COLOR,'Red',0,3),span(A.COLOR,'Red',4,7)]
    else:
        title='Red Handbag'
    if case=='stale': kw['spans']=[span(A.COLOR,'Red',1,4)]
    if case=='mixed': kw['lang']='mixed'
    if case=='low-confidence': kw['cc']=.5
    if case=='bad-image': kw['flags']=['IMAGE_BLUR']
    li,v,t,r=evidence(title,**kw)
    res=ENGINE.generate(li,v,t,r)
    if case in {'low-confidence','bad-image'}: assert not res.fixes
    else: assert res.fixes[0].template_id=='COLOR_CONFLICT_REVIEW_V1'
