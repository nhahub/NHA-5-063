"""Bounded multi-role agent workflow over immutable assessment evidence.

Only the recommendation role calls an LLM; other roles are deterministic tools.
No role can publish, write a listing, promote a candidate, or change routing.
"""
from dataclasses import asdict
import json
import os
import time
from .seller_guide import QUESTIONS, leading_color, recommend, retrieve
from .quality import quality_score
from .domain import format_value


def vision_agent(result):
    f = result.finding('PRODUCT_TYPE')
    color = leading_color(result)
    return {'type': format_value(f.image_value) if f and f.image_value and not result.has_provider_failure else None,
            'type_confirmed': bool(f and f.status in ('MATCH','MISMATCH') and not result.has_provider_failure),
            'color': color}


def language_agent(result):
    return {k: format_value(f.text_value) if (f:=result.finding(a)) and f.text_value and f.reason_code!='TEXT_CLAIM_UNCERTAIN' else None
            for k,a in [('type','PRODUCT_TYPE'),('color','COLOR')]}


def quality_agent(result):
    return {'score':asdict(quality_score(result)), 'review_state':result.review_state,
            'service_failure':result.has_provider_failure, 'advice':asdict(recommend(result))}


def knowledge_agent(quality, question):
    return retrieve(quality['advice']['topic'], question)


def _local_transport(payload):
    import httpx
    # Fixed loopback endpoint. No external URL, no environment proxy.
    with httpx.Client(timeout=httpx.Timeout(18.0,connect=2.0),trust_env=False) as client:
        r=client.post('http://127.0.0.1:11434/api/generate',json=payload)
        r.raise_for_status()
        return r.json()


def recommendation_agent(question, visual, language, quality, cards, *, enabled=False, transport=None):
    """LLM plans ordering and presentation of retrieved guidance, never new facts.

    Mandatory context and action are rendered outside the LLM. All card IDs must
    be present once; unknown fields or invalid styles trigger deterministic fallback.
    """
    ids=[c['id'] for c in cards]
    plan={'ids':ids,'style':'step_by_step'}
    status='disabled' if not enabled else 'no_sources'
    if enabled and cards:
        # Only closed-taxonomy evidence, never listing title, description or upload path.
        allowed_types={'Apparel','Footwear','Accessories','Personal care','Other'}
        allowed_colors={'Black','White','Grey / Silver','Blue','Brown','Beige / Nude','Red','Pink','Purple','Green','Yellow','Orange','Gold'}
        def safe(v,allowed): return v if isinstance(v,str) and v in allowed else None
        c=visual['color'] or {}
        context={'photo_type':safe(visual['type'],allowed_types),'photo_type_confirmed':visual['type_confirmed'],
                 'photo_color':safe(c.get('label'),allowed_colors),'photo_color_confirmed':bool(c.get('confirmed')),
                 'title_type':safe(language['type'],allowed_types),'title_color':safe(language['color'],allowed_colors),
                 'topic':quality['advice']['topic'],'review_state':quality['review_state']}
        payload={'model':os.getenv('SMARTLISTING_GUIDE_LLM','qwen2.5:1.5b'),'stream':False,'format':'json','keep_alive':'10m',
                 'options':{'temperature':0,'num_predict':128,'num_ctx':2048},
                 'prompt':'You are a read-only seller guidance planner. Choose the most useful order of ALL policy IDs and a presentation style. Return only JSON {"ids":[...],"style":"step_by_step" or "brief"}. Do not add any facts, decisions or actions.\nQuestion: '+QUESTIONS[question]+'\nEvidence: '+json.dumps(context)+'\nApproved policy: '+json.dumps(cards,ensure_ascii=False)}
        try:
            raw=(transport or _local_transport)(payload)
            status='invalid_plan'
            candidate=json.loads(raw['response'])
            if (isinstance(candidate,dict) and set(candidate)=={'ids','style'} and isinstance(candidate['ids'],list)
                and all(isinstance(x,str) for x in candidate['ids']) and len(candidate['ids'])==len(ids)
                and set(candidate['ids'])==set(ids) and candidate['style'] in ('brief','step_by_step')):
                plan=candidate; status='llm_assisted'
        except (ValueError,TypeError,KeyError,AttributeError):
            status='invalid_plan'
        except Exception:
            status='unavailable'
    return plan,status


def run_agents(result, question, *, llm=False, transport=None):
    if question not in QUESTIONS:
        raise ValueError('Unknown help question')
    trace=[]
    def run(role, fn):
        t=time.perf_counter(); value=fn(); trace.append({'role':role,'elapsed_ms':round((time.perf_counter()-t)*1000,1),'status':'complete'}); return value
    visual=run('Vision evidence',lambda:vision_agent(result))
    language=run('Language evidence',lambda:language_agent(result))
    quality=run('Quality and policy',lambda:quality_agent(result))
    cards=run('Knowledge retrieval',lambda:knowledge_agent(quality,question))
    plan,status=run('Recommendation planning',lambda:recommendation_agent(question,visual,language,quality,cards,enabled=llm,transport=transport))
    trace[-1]['status']=status
    def render():
        by_id={c['id']:c for c in cards}
        advice=quality['advice']
        # Never let LLM omit the current review requirement or replace the action.
        context=[advice['explanation'],advice['next_step']] if question=='why' else []
        return {'sentences':context+[by_id[i]['text'] for i in plan['ids']],
                'sources':(['Current listing check'] if context else [])+[by_id[i]['source'] for i in plan['ids']],
                'llm_used':status=='llm_assisted','style':plan['style'],'llm_status':status,
                'review_state':result.review_state,'retrieved_ids':plan['ids'],'published':False}
    answer=run('Policy-constrained response',render)
    answer['trace']=trace
    return answer
