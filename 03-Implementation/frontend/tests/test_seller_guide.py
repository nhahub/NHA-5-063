import json
from dataclasses import replace
import pytest
from conftest import finding, assess_payload
from smartlisting_ui.models import ListingInfo, parse_assess
from smartlisting_ui.seller_guide import (leading_color, recommend, seller_rows, seller_notes, seller_score,
    seller_outcome, grounded_answer, retrieve, QUESTIONS)
from smartlisting_ui.components import comparison
from smartlisting_ui.quality import quality_score


def make_result(findings,state='NEEDS_REVIEW',flags=(),issues=()):
    p=assess_payload(findings,state=state,issues=issues)
    return replace(parse_assess(p,ListingInfo('DRESS','Private seller title','Private description','footwear')),evidence_flags=flags)


DRESS_FLAGS=('IMAGE_TENTATIVE_COLOR_YELLOW_04863','IMAGE_EXPERIMENTAL_TTA_1_YELLOW_05836','IMAGE_EXPERIMENTAL_CLIP_1_YELLOW_09786')

def dress(claim='black',type_status='MISMATCH'):
    return make_result([finding('PRODUCT_TYPE',type_status,'TYPE_CONFLICT' if type_status=='MISMATCH' else 'TYPE_MATCH',image='apparel',text='footwear' if type_status=='MISMATCH' else 'apparel',conf=.71),finding('COLOR','UNDETERMINED','IMAGE_PREDICTION_UNKNOWN',text=claim)],flags=DRESS_FLAGS,state='HIGH_PRIORITY' if type_status=='MISMATCH' else 'NEEDS_REVIEW')


def test_dress_visible_candidate_but_no_false_color_conflict():
    r=dress()
    rows=seller_rows(r)
    assert rows[0].image.text=='Apparel' and rows[0].status=='MISMATCH'
    assert rows[1].image.text=='Yellow' and rows[1].image.muted and rows[1].status=='UNDETERMINED'
    assert 'please confirm' in rows[1].image.note
    assert seller_score(r)['label']=='Check incomplete'
    assert quality_score(r).label=='0–50'
    assert r.review_state=='HIGH_PRIORITY'
    html=comparison(rows,seller_notes(r),seller=True)
    assert 'Yellow' in html and 'Black' in html and 'Photo suggests' in html
    assert not any(x in html for x in ('CLIP','CNN','TTA','97.86','IMAGE_PREDICTION_UNKNOWN','TYPE_CONFLICT'))
    assert recommend(r).topic=='correction'


def test_same_photo_different_claim_same_candidate():
    assert leading_color(dress())==leading_color(dress('yellow','MATCH'))
    r=dress('yellow','MATCH')
    assert recommend(r).headline=='Please confirm yellow'
    assert 'not confirmed' in recommend(r).explanation
    assert seller_rows(r)[1].status=='UNDETERMINED'
    assert r.review_state=='NEEDS_REVIEW'


def test_confirmed_color_overrides_experimental():
    r=make_result([finding('COLOR','MATCH','COLOR_MATCH',image='black',text='black')],flags=DRESS_FLAGS)
    assert leading_color(r)['label']=='Black' and leading_color(r)['confirmed']


def test_correlated_paths_disagree_with_clip():
    r=replace(dress(),evidence_flags=('IMAGE_TENTATIVE_COLOR_YELLOW_04863','IMAGE_EXPERIMENTAL_TTA_1_YELLOW_05836','IMAGE_EXPERIMENTAL_CLIP_1_RED_09786'))
    c=leading_color(r)
    assert c['label']=='Yellow' and c['alternatives']==['Red'] and not c['agreement']
    assert 'Other readings differ' in seller_rows(r)[1].image.note


def test_three_different_colors_are_not_selected_by_raw_score():
    r=replace(dress(),evidence_flags=('IMAGE_TENTATIVE_COLOR_YELLOW_04863','IMAGE_EXPERIMENTAL_TTA_1_GREEN_05836','IMAGE_EXPERIMENTAL_CLIP_1_RED_09786'))
    assert leading_color(r)['ambiguous']
    assert all(c in leading_color(r)['label'] for c in ('Yellow','Green','Red'))


def test_failure_fallback_no_candidate_promotion():
    r=make_result([finding('COLOR','UNDETERMINED','PROVIDER_FAILURE')],flags=DRESS_FLAGS,issues=[{'provider':'cv','code':'TIMEOUT','message':'timeout'}])
    assert leading_color(r) is None and recommend(r).topic=='service'
    assert seller_outcome(r).headline=='Could not finish the check'


def test_suggestion_recommendation_uses_authoritative_action(mismatch_payload):
    r=parse_assess(mismatch_payload,ListingInfo('L1','White handbag'))
    assert recommend(r).headline=='Review the suggested change'
    assert 'only if' in recommend(r).next_step
    assert seller_score(r)['label']=='50/100'


def test_clean_score_and_guidance(clean_payload):
    r=parse_assess(clean_payload,ListingInfo('L1','Black handbag'))
    assert seller_score(r)['label']=='100/100'
    assert recommend(r).topic=='ready'
    assert seller_outcome(r).headline=='No difference found'


@pytest.mark.parametrize('q',list(QUESTIONS))
def test_retrieval_works_offline(q):
    ans=grounded_answer(dress(),q)
    assert ans['sentences'] and ans['sources'] and not ans['llm_used']


def test_llm_grounded_selection_only_no_private_listing_data():
    r=dress()
    cards=retrieve(recommend(r).topic,'why')
    ids=[c['id'] for c in reversed(cards)]
    def fake(payload):
        assert 'Private seller title' not in payload['prompt'] and 'Private description' not in payload['prompt']
        assert payload['format']=='json' and payload['stream'] is False
        return {'response':json.dumps({'ids':ids})}
    ans=grounded_answer(r,'why',llm=True,transport=fake)
    assert ans['llm_used']
    assert ans['sentences'][2:]==[c['text'] for c in reversed(cards)]
    assert r.review_state=='HIGH_PRIORITY'


@pytest.mark.parametrize('response',[{'response':'not json'}, {'response':'{"ids":["invented"]}'}, {'response':'{"ids":[]}'}, {'response':'{"ids":["correction-01","correction-01","correction-01"]}'}])
def test_invalid_llm_output_falls_back(response):
    r=dress()
    assert grounded_answer(r,'why',llm=True,transport=lambda p:response)==grounded_answer(r,'why')


def test_llm_timeout_falls_back():
    def fail(_): raise TimeoutError('optional model timeout')
    assert grounded_answer(dress(),'photo',llm=True,transport=fail)==grounded_answer(dress(),'photo')


def test_unsupported_question_rejected():
    with pytest.raises(ValueError): grounded_answer(dress(),'publish now')


def test_policy_help_all_result_topics():
    for topic in ('service','correction','category','photo','ready','color','uncertain'):
        assert retrieve(topic,'why')


def test_technical_view_is_explicit_opt_in(monkeypatch):
    from smartlisting_ui.seller_guide import technical_view_enabled
    monkeypatch.delenv('SMARTLISTING_TECHNICAL_VIEW',raising=False)
    assert not technical_view_enabled()
    monkeypatch.setenv('SMARTLISTING_TECHNICAL_VIEW','1')
    assert technical_view_enabled()


def test_seller_html_report_keeps_raw_model_names_out():
    from smartlisting_ui.quality import report_html,report_bytes
    r=dress()
    html=report_html(r,{'decisions':[]}).decode()
    assert 'Yellow' in html and 'Please confirm' in html and 'Recommended next step' in html
    assert not any(t in html for t in ('CLIP','TTA','CNN','97.86','IMAGE_PREDICTION_UNKNOWN','TYPE_CONFLICT'))
    audit=json.loads(report_bytes(r,{'decisions':[]}))
    assert len(audit['advisory_visual_candidates'])==3
    assert audit['assessment']['review_state']=='HIGH_PRIORITY'


def test_guidance_card_escapes_all_strings():
    from smartlisting_ui.components import guidance_card
    html=guidance_card('<script>','<img>','<b>')
    assert '<script>' not in html and '&lt;script&gt;' in html and '&lt;img&gt;' in html and '&lt;b&gt;' in html


def test_seller_report_records_real_accepted_wording(mismatch_payload):
    from smartlisting_ui.quality import report_html
    r=parse_assess(mismatch_payload,ListingInfo('L1','White handbag'))
    html=report_html(r,{'decisions':[{'choice':'ACCEPT','suggestion_id':'SUG-1'}]}).decode()
    assert 'Accepted suggestion: Black handbag' in html


def test_fused_candidate_never_confirms_or_changes_score():
    r=replace(dress(),evidence_flags=DRESS_FLAGS+('IMAGE_EXPERIMENTAL_FUSION_1_GREEN_05500',))
    c=leading_color(r)
    assert c['label']=='Green' and c['fused'] and not c['confirmed']
    assert c['alternatives']==['Yellow']
    assert seller_rows(r)[1].status=='UNDETERMINED'
    assert quality_score(r).label=='0–50'
    assert leading_color(replace(r,findings=tuple(r.findings)))==c


def test_double_mismatch_manual_review():
    r=make_result([finding('PRODUCT_TYPE','MISMATCH','TYPE_CONFLICT',image='apparel',text='footwear'),finding('COLOR','MISMATCH','COLOR_CONFLICT',image='yellow',text='black')])
    advice=recommend(r)
    assert advice.headline=='Check both product details'
    assert 'color-only' in advice.explanation
    assert 'category' in advice.next_step
