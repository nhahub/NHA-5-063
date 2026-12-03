import json
import pytest
from test_seller_guide import dress, make_result, DRESS_FLAGS
from conftest import finding
from smartlisting_ui.agent_workflow import run_agents
from smartlisting_ui.seller_guide import QUESTIONS

@pytest.mark.parametrize('q',QUESTIONS)
def test_offline(q):
    r=dress(); a=run_agents(r,q)
    assert len(a['trace'])==6 and a['sentences'] and a['sources']
    assert a['review_state']==r.review_state and not a['published'] and not a['llm_used']


def test_ollama_plan_changes_order_only():
    r=dress(); base=run_agents(r,'why')
    def mock(p):
        assert 'Private seller title' not in p['prompt'] and 'Private description' not in p['prompt']
        assert 'Yellow' in p['prompt'] and 'Black' in p['prompt']
        return {'response':json.dumps({'ids':base['retrieved_ids'][::-1],'style':'brief'})}
    a=run_agents(r,'why',llm=True,transport=mock)
    assert a['llm_used'] and a['style']=='brief' and a['sentences'][:2]==base['sentences'][:2]
    assert a['sentences'][2:]==base['sentences'][2:][::-1] and r.review_state=='HIGH_PRIORITY'

@pytest.mark.parametrize('response',['bad','{"ids":[],"style":"brief"}','{"ids":["invented"],"style":"brief"}','{"ids":[],"style":"publish"}','null'])
def test_invalid_plan(response):
    r=dress(); a=run_agents(r,'why',llm=True,transport=lambda p:{'response':response})
    assert not a['llm_used'] and a['sentences']==run_agents(r,'why')['sentences'] and not a['published']


def test_timeout():
    def fail(_): raise TimeoutError()
    r=dress(); a=run_agents(r,'why',llm=True,transport=fail)
    assert a['llm_status']=='unavailable' and a['sentences']==run_agents(r,'why')['sentences']


def test_service_failure():
    r=make_result([finding('COLOR','UNDETERMINED','PROVIDER_FAILURE')],flags=DRESS_FLAGS,issues=[{'provider':'cv','code':'TIMEOUT','message':'timeout'}])
    a=run_agents(r,'why')
    assert 'unavailable' in a['sentences'][0] and not a['published']


def test_reject_arbitrary_question():
    with pytest.raises(ValueError): run_agents(dress(),'publish everything')
