import json
from dataclasses import replace
import pytest
from conftest import finding, assess_payload
from smartlisting_ui.models import ListingInfo, parse_assess
from smartlisting_ui.conversational_agent import answer_question, route_question, rank_cards, MODELS, _KB_PATH, _LOCK
from test_seller_guide import dress


def bag():
    p=assess_payload([finding('PRODUCT_TYPE','MATCH','TYPE_MATCH',image='accessories',text='accessories'),
        finding('COLOR','MISMATCH','COLOR_CONFLICT','MAJOR',image='brown',text='red')],
        fixes=[{'suggestion_id':'S1','field':'COLOR','original_text':"Women's Red Leather Handbag",'proposed_text':"Women's Brown Leather Handbag",'reason_code':'COLOR_CONFLICT'}],
        views=[{'suggestion_id':'S1','kind':'REPLACEMENT'}])
    return parse_assess(p,ListingInfo('BAG',"Women's Red Leather Handbag",'private description','accessories'))


def text(a): return ' '.join(a['sentences'])


def test_product_aware_answer_has_real_colors_title_score_and_no_mutation():
    r=bag(); a=answer_question(r,'Why am I seeing this result?')
    assert 'Brown' in text(a) and 'Red' in text(a) and '50/100' in text(a)
    assert a['suggested_title']=="Women's Brown Leather Handbag"
    assert len(a['trace'])==6 and a['review_state']=='NEEDS_REVIEW' and not a['published']
    assert r.listing.title=="Women's Red Leather Handbag" and not a['llm_used']


def test_unknown_color_remains_unconfirmed_even_if_three_paths_agree():
    r=dress('yellow','MATCH'); a=answer_question(r,'What color is it?')
    assert a['intent']=='color' and 'Yellow' in text(a) and 'not a confirmed finding' in text(a)
    assert a['suggested_title'] is None and a['review_state']=='NEEDS_REVIEW'
    b=answer_question(r,'What is my score?')
    assert '50–100/100' in text(b) and 'incomplete' in text(b)


def test_no_replacement_for_type_conflict_and_uncertain_color():
    a=answer_question(dress(),'Can you fix it for me?')
    assert a['suggested_title'] is None and 'no confirmed title replacement' in text(a)


def test_saved_correction_reads_actual_user_edited_text():
    a=answer_question(bag(),'Was my correction saved?',effective={'S1':'EDITED'},decided_text={'S1':'Brown handbag'})
    assert a['suggested_title']=='Brown handbag' and 'recorded in this review' in text(a)
    a=answer_question(bag(),'Was it saved?',effective={'S1':'IGNORED'})
    assert a['suggested_title'] is None and 'ignored' in text(a)


def test_recheck_uses_recorded_score_not_predicted_improvement():
    c={'original_listing_id':'BAG','before_score':{'lower':50,'upper':50},'after_score':{'lower':100,'upper':100},'after_provider_failure':False}
    a=answer_question(bag(),'Did it improve after correction?',comparison=c)
    assert '50/100' in text(a) and '100/100' in text(a)
    assert '100/100' in text(answer_question(bag(),'What is my score?',comparison=c))
    a=answer_question(bag(),'Recheck',comparison={**c,'after_provider_failure':True})
    assert 'not been confirmed' in text(a) and '100/100' not in text(a)
    a=answer_question(bag(),'Recheck',comparison={**c,'original_listing_id':'OTHER'})
    assert 'No completed recheck' in text(a)


def test_conversation_memory_is_listing_scoped():
    p={'listing_id':'BAG','intent':'color','question':'What color is it?'}
    assert answer_question(bag(),'Tell me more',previous=p)['intent']=='color'
    assert answer_question(dress(),'Tell me more',previous=p)['intent']=='unsupported'


def test_qwen_semantic_router_selects_retrieved_card_and_read_only_tool():
    r=bag(); p={'listing_id':'BAG','intent':'color','question':'What color is it?'}
    def transport(payload):
        assert payload['model']==MODELS[0] and payload['format']=='json' and payload['keep_alive']=='30m'
        assert 'private description' not in payload['prompt'] and r.listing.title not in payload['prompt']
        assert 'previous_question' in payload['prompt'] and 'Brown' in payload['prompt']
        return {'response':json.dumps({'intent':'score','card_ids':['score-01']}),'total_duration':2022725800}
    a=answer_question(r,'What does that number indicate?',previous=p,llm=True,transport=transport,model=MODELS[0])
    assert a['llm_used'] and a['llm_model']==MODELS[0] and a['intent']=='score'
    assert '50/100' in text(a) and a['retrieved_ids']==['score-01'] and a['metrics_ms']['total_duration']==2022.7


@pytest.mark.parametrize('bad',[{'intent':'publish','card_ids':[]},{'intent':'score','card_ids':['invented']},{'intent':'score','card_ids':['review-01']},{'intent':'why','card_ids':['correction-01','correction-02']},{'intent':'why','card_ids':[]},{'intent':'why','card_ids':['correction-01'],'text':'This product is blue'}])
def test_reject_invented_or_unsafe_plan(bad):
    a=answer_question(bag(),'Why is this wrong?',llm=True,transport=lambda p:{'response':json.dumps(bad)})
    assert not a['llm_used'] and a['llm_status']=='invalid_plan_fallback' and 'Brown' in text(a) and not a['published']


def test_privacy_request_cannot_be_routed_to_other_tool():
    a=answer_question(bag(),'Publish this automatically',llm=True,transport=lambda p:{'response':'{"intent":"correction","card_ids":["correction-01"]}'})
    assert a['intent']=='privacy' and 'cannot publish' in text(a) and not a['published']


def test_timeout_does_not_load_second_model():
    calls=[]
    def transport(p): calls.append(p['model']); raise TimeoutError()
    a=answer_question(bag(),'Why is this wrong?',llm=True,model=MODELS[0],transport=transport)
    assert len(calls)==1 and a['llm_status']=='unavailable_fallback' and a['suggested_title']


def test_missing_primary_uses_lightweight_backup():
    import httpx
    calls=[]
    def transport(p):
        calls.append(p['model'])
        if len(calls)==1:
            request=httpx.Request('POST','http://127.0.0.1:11434/api/generate')
            raise httpx.HTTPStatusError('missing',request=request,response=httpx.Response(404,request=request))
        assert p['keep_alive']==0
        return {'response':'{"intent":"correction","card_ids":["correction-01"]}'}
    a=answer_question(bag(),'Can you fix it?',llm=True,model=MODELS[0],transport=transport)
    assert calls==list(MODELS) and a['llm_used'] and a['llm_model']==MODELS[1]


def test_busy_model_falls_back_without_queue():
    assert _LOCK.acquire(blocking=False)
    try:
        a=answer_question(bag(),'What color?',llm=True,transport=lambda p:pytest.fail('must not call busy model'))
        assert a['llm_status']=='busy_fallback' and 'Brown' in text(a)
    finally: _LOCK.release()


def test_provider_failure_never_claims_visual_candidate():
    r=replace(dress(),provider_status={'cv':'FAILED'})
    a=answer_question(r,'What color is it?')
    assert 'unavailable' in text(a) and 'Yellow' not in text(a)


def test_irrelevant_request_does_not_invent_product_info():
    a=answer_question(bag(),'Write a poem about the moon')
    assert a['intent']=='unsupported' and not a['retrieved_ids']
    a=answer_question(bag(),'What is the price?')
    assert a['intent']=='scope' and 'does not verify price' in text(a)


def test_retrieval_changes_with_intent_and_query():
    cards=json.loads(_KB_PATH.read_text())
    assert rank_cards(cards,'photo','correction','background lighting')[0]['id']=='photo-01'
    assert rank_cards(cards,'photo','correction','cosmetics packaging')[0]['id']=='photo-02'
    assert rank_cards(cards,'score','correction','50 points')[0]['id']=='score-02'


def ready_shoes():
    return parse_assess(assess_payload([
        finding('PRODUCT_TYPE','MATCH','TYPE_MATCH',image='footwear',text='footwear'),
        finding('COLOR','MATCH','COLOR_MATCH',image='white',text='white')],
        state='READY',severity='NONE',level='NONE'),ListingInfo('SHOES',"Women's White Casual Sneakers",None,'footwear'))


@pytest.mark.parametrize('question',['Do I need to change anything in my listing?', 'What should I change in this listing?', 'Is my listing ready?', 'Can you fix it for me?'])
def test_ready_listing_needs_no_unnecessary_correction(question):
    a=answer_question(ready_shoes(),question)
    assert 'No changes are needed' in text(a) and a['suggested_title'] is None
    assert 'checked product type and color' in text(a)
    assert 'accept or edit' not in text(a)


def test_only_color_question_includes_type_conflict_and_uncertainty():
    a=answer_question(dress(),'Is the problem only the color?')
    assert a['intent']=='why' and 'Apparel' in text(a) and 'Footwear' in text(a)
    assert 'Yellow' in text(a) and 'not confirmed' in text(a)
    assert a['suggested_title'] is None


def test_no_redundant_or_inapplicable_policy_action():
    a=answer_question(dress(),'Can you generate a corrected title for me?')
    assert 'no confirmed title replacement' in text(a) and 'accept or edit' not in text(a)
    a=answer_question(dress(),'Why is my consistency score unavailable?')
    assert text(a).count('Each of the two details contributes 50 points')==1
    c={'original_listing_id':'BAG','before_score':{'lower':50,'upper':50},'after_score':{'lower':100,'upper':100},'after_provider_failure':False}
    a=answer_question(bag(),'Did my listing improve after correction?',comparison=c)
    assert '50/100' in text(a) and '100/100' in text(a) and 'check the saved title again' not in text(a)


def test_ready_question_survives_invalid_llm_plan():
    a=answer_question(ready_shoes(),'Do I need to change anything in my listing?',llm=True,transport=lambda p:{'response':'{"intent":"unsupported","card_ids":[]}'})
    assert a['llm_status']=='invalid_plan_fallback' and 'No changes are needed' in text(a)


def test_compound_review_question_covers_reason_score_and_correction():
    a=answer_question(bag(),'Why is my listing flagged for review, and how can I correct it to improve my consistency score?')
    assert a['intent']=='why' and 'Brown' in text(a) and 'Red' in text(a) and '50/100' in text(a) and a['suggested_title']


def test_compound_improvement_question_uses_recheck_and_delta():
    q='Did my correction resolve the color mismatch, and how much has my consistency score improved?'
    a=answer_question(bag(),q)
    assert a['intent']=='recheck' and 'No completed recheck' in text(a)
    c={'original_listing_id':'BAG','before_score':{'lower':50,'upper':50},'after_score':{'lower':100,'upper':100},'after_provider_failure':False}
    a=answer_question(bag(),q,comparison=c)
    assert '50 points' in text(a) and 'no type or color difference' in text(a)


def test_photo_color_suggest_not_correction():
    a=answer_question(dress('yellow','MATCH'),'What color does the photo suggest?')
    assert a['intent']=='color' and 'Yellow' in text(a) and 'not a confirmed finding' in text(a)


def test_explicit_color_question_survives_invalid_llm_route():
    a=answer_question(bag(),'What color does the photo suggest?',llm=True,transport=lambda p:{'response':'{"intent":"correction","card_ids":["correction-01"]}'})
    assert a['intent']=='color' and 'Brown' in text(a) and a['llm_status']=='invalid_plan_fallback'


def test_missing_color_is_explicit_in_explanation():
    r=parse_assess(assess_payload([finding('PRODUCT_TYPE','MATCH','TYPE_MATCH',image='apparel',text='apparel'),finding('COLOR','MISSING','TEXT_CLAIM_ABSENT',image='blue',text=None)]),ListingInfo('JEANS','Classic Denim Jeans',None,'apparel'))
    a=answer_question(r,'Why is my listing incomplete?')
    assert 'does not clearly state the product color' in text(a) and '50–100/100' in text(a)
