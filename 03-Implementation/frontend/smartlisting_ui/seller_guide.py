"""Seller-facing guidance, not a second decision engine.

Read-only orchestration: authoritative assessment -> visual candidates -> policy
retrieval -> allowed actions. Optional local LLM selects grounded sentences only.
"""
from __future__ import annotations
from dataclasses import dataclass, replace
import json
import os
from pathlib import Path
import re
from .domain import format_value, ATTRIBUTE_NOUNS
from .presenters import Cell, FindingNote, comparison_rows, outcome, quality_flags, _QUALITY_NOTES
from .quality import consensus, consensus_summary, quality_score, COLORS

@dataclass(frozen=True)
class Advice:
    headline: str
    explanation: str
    next_step: str
    topic: str


def _color(v):
    return format_value(v.lower()) if v else None


def leading_color(result):
    """Use accepted evidence first. Prefer agreement to incomparable raw scores.
    A candidate never changes a finding or review state.
    """
    f = result.finding('COLOR')
    if f and f.image_value and f.status in ('MATCH','MISMATCH'):
        return {'label':format_value(f.image_value),'confirmed':True,'agreement':False}
    if result.has_provider_failure:
        return None
    agree = consensus_summary(result)
    candidates = consensus(result)
    # Experimental fused candidate is ranked independently of title and is never
    # a confirmed finding. Retain conflicting readings for seller review.
    fused = set()
    for flag in result.evidence_flags:
        m = re.fullmatch(r'IMAGE_EXPERIMENTAL_FUSION_1_('+COLORS+r')_(\d{5})', flag)
        if m and int(m[2]) <= 10000:
            fused.add(m[1])
    if len(fused) == 1 and candidates and any(c['reader']=='CLIP' for c in candidates):
        choice = next(iter(fused))
        others = list(dict.fromkeys(_color(c['color']) for c in candidates if c['color'] != choice))
        return {'label':_color(choice), 'confirmed':False, 'agreement':False, 'alternatives':others, 'fused':True}
    if agree and agree['color']:
        label=_color(agree['color'])
        others=list(dict.fromkeys(_color(c['color']) for c in candidates if c['color']!=agree['color']))
        # CNN and TTA are related; avoid describing their votes alone as strong support.
        joint=not others and any(c['reader']=='CLIP' for c in candidates)
        return {'label':label,'confirmed':False,'agreement':joint,'alternatives':others}
    colors = list(dict.fromkeys(_color(c['color']) for c in candidates))
    if len(colors)>1:
        return {'label':' / '.join(colors),'confirmed':False,'agreement':False,'ambiguous':True}
    if colors:
        return {'label':colors[0],'confirmed':False,'agreement':False}
    return None


def seller_rows(result):
    rows = comparison_rows(result)
    color = leading_color(result)
    out = []
    for r in rows:
        f = result.finding('COLOR' if r.attribute=='Color' else 'PRODUCT_TYPE')
        image = r.image
        if r.attribute=='Color' and color:
            note = ('Used in this check' if color['confirmed'] else
                    'Several possible colors — please confirm' if color.get('ambiguous') else
                    'Other readings differ — please confirm' if color.get('alternatives') else
                    'Combined visual estimate — please confirm' if color.get('fused') else
                    'Likely color — please confirm' if color['agreement'] else 'Possible color — please confirm')
            image = Cell(color['label'],note,not color['confirmed'])
        elif f and f.image_value:
            image = Cell(r.image.text,'Please confirm' if f.status=='UNDETERMINED' else 'Read from photo',f.status=='UNDETERMINED')
        else:
            image = Cell('Could not confirm','Try again' if f and f.reason_code=='PROVIDER_FAILURE' else 'Check the product photo',True)
        claim = Cell(r.claim.text,'',r.claim.muted)
        out.append(replace(r,image=image,claim=claim,status_label={'MATCH':'Agrees','MISMATCH':'Check difference','UNDETERMINED':'Please confirm','MISSING':'Not in title'}.get(r.status,'Please confirm')))
    return out


def seller_notes(result):
    notes=[]
    for f in result.findings:
        name=ATTRIBUTE_NOUNS.get(f.attribute,'attribute')
        if f.status=='MISMATCH':
            notes.append(FindingNote('danger','alert',f'Check the {name}',f'The photo suggests {format_value(f.image_value) or "another value"}, but the title says {format_value(f.text_value) or "something different"}. Check which is correct.'))
        elif f.status=='MISSING':
            notes.append(FindingNote('info','info',f'Add the {name} if known','The title does not clearly state this detail.'))
        elif f.status=='UNDETERMINED' and f.attribute!='COLOR':
            notes.append(FindingNote('info','info',f'Confirm the {name}','We could not confirm this detail. Please check the photo and title yourself.'))
    f=result.finding('COLOR'); c=leading_color(result)
    if f and f.status=='UNDETERMINED':
        if c and not c.get('ambiguous'):
            text=format_value(f.text_value) if f.reason_code != "TEXT_CLAIM_UNCERTAIN" else None
            message=f'The photo looks {c["label"].lower()}.'
            if text: message+=f' Your title says {text.lower()}.'
            if c.get('alternatives'):
                message+=' Other readings suggest '+', '.join(c['alternatives']).lower()+'.'
            message+=' Please check the actual product color before making a change.'
        elif c: message='Several colors look possible. Check the actual product or use a clearer photo.'
        else: message='We could not determine the color reliably. Check the actual product or try a clearer photo.'
        notes.append(FindingNote('info','info','Confirm the color',message))
    if 'IMAGE_SELLER_CATEGORY_CONFLICT' in result.evidence_flags:
        notes.append(FindingNote('info','info','Check the selected category','The selected category may not match the photo. Choose the correct product category before relying on this listing.'))
    for flag in quality_flags(result):
        notes.append(FindingNote('info','info','Check the photo',_QUALITY_NOTES[flag]))
    return notes


def recommend(result):
    """Prioritize safe action. Never claim READY when the backend routes review."""
    if result.has_provider_failure:
        return Advice('Try the check again','Part of the check was unavailable. The missing result is not a product error.','Run the check again before changing your listing.','service')
    mismatch=[f for f in result.findings if f.status=='MISMATCH']
    if mismatch:
        has_fix=any(s.is_replacement for s in result.suggestions)
        details=[f'The photo suggests {format_value(f.image_value) or "another value"}, but your title says {format_value(f.text_value) or "something different"}.' for f in mismatch]
        if any(f.attribute=='PRODUCT_TYPE' for f in mismatch) and any(f.attribute=='COLOR' for f in mismatch):
            return Advice('Check both product details', ' '.join(details)+' A color-only change would leave the product type mismatch unresolved.', 'Verify the actual product type and color, correct the title and category or photo, then run another check.', 'correction')
        return Advice('Review the suggested change' if has_fix else 'Check the product details', ' '.join(details)+' Check which is correct.', 'Review the proposed title below and save it only if it describes your actual product. Then check it again.' if has_fix else 'Check the actual product, correct the title or photo yourself, and run another check.', 'correction')
    if 'IMAGE_SELLER_CATEGORY_CONFLICT' in result.evidence_flags:
        return Advice('Check the category','The selected category may not match the photo.','Choose the correct category and run another check.','category')
    if quality_flags(result):
        return Advice('Use a clearer product photo','The current photo may make it difficult to check product details.','Try a sharp photo with even lighting and a plain background.','photo')
    if outcome(result).kind=='clean' and quality_score(result).confirmed==2:
        return Advice('Your checked details agree','The photo and title agree on the details we checked.','Review any remaining product details before publishing elsewhere.','ready')
    c=leading_color(result)
    if c and not c['confirmed'] and not c.get('ambiguous'):
        claim=result.finding('COLOR')
        stated=format_value(claim.text_value) if claim and claim.reason_code!='TEXT_CLAIM_UNCERTAIN' else None
        explanation=f'The photo looks {c["label"].lower()}, but the color is not confirmed.'
        if stated: explanation+=f' Your title says {stated.lower()}.'
        return Advice(f'Please confirm {c["label"].lower()}', explanation, 'Check the actual product color. Edit the title only if you can verify it, or try a clearer photo.', 'color')
    return Advice('Check the remaining details','Some details could not be confirmed from this photo and title.','Review the actual product and try a clearer photo or more specific title.','uncertain')


def seller_score(result):
    s=quality_score(result)
    return {'label': str(s.lower)+'/100' if not s.unresolved else 'Check incomplete',
            'detail': f'{s.confirmed} agree · {s.mismatches} differ · {s.unresolved} need confirmation',
            'resolved':s.resolved,'lower':s.lower,'upper':s.upper}

# Small, local, versioned policy knowledge base; no seller text is sent to a model.
_KB_PATH=Path(__file__).with_name('seller_playbook.json')
QUESTIONS={'why':'Why am I seeing this result?', 'photo':'How can I improve my photo?', 'correction':'How do I correct my listing?', 'score':'What does my score mean?', 'privacy':'Will changes be published automatically?'}


def retrieve(topic, question):
    cards=json.loads(_KB_PATH.read_text(encoding='utf-8'))
    targets={topic} if question=='why' else {question}
    return [c for c in cards if targets.intersection(c['topics'])]


def grounded_answer(result, question, *, llm=False, transport=None):
    """Optional local LLM ranks retrieved approved sentences; no invented text/actions.
    Transport injection is for tests. Local-only endpoint and fixed prompt.
    """
    if question not in QUESTIONS:
        raise ValueError('Unknown help question')
    advice=recommend(result)
    cards=retrieve(advice.topic,question)
    by_id={c['id']:c for c in cards}
    chosen=list(by_id)
    used=False
    if llm and cards:
        try:
            if transport is None:
                import httpx
                def transport(payload):
                    with httpx.Client(timeout=10,trust_env=False) as client:
                        r=client.post('http://127.0.0.1:11434/api/generate',json=payload)
                        r.raise_for_status()
                        return r.json()
            payload={'model':os.getenv('SMARTLISTING_GUIDE_LLM','qwen2.5:1.5b'), 'stream':False,'format':'json','keep_alive':0,
                     'options':{'temperature':0,'num_predict':128},
                     'prompt':'Select ALL retrieved policy sentence IDs exactly once, in the best order for the question. Return JSON {"ids":[...]}. Do not add text. Question: '+QUESTIONS[question]+'\nPolicy: '+json.dumps(cards,ensure_ascii=False)}
            response=transport(payload)
            ids=json.loads(response['response'])['ids']
            if isinstance(ids,list) and all(isinstance(x,str) for x in ids) and len(ids)==len(chosen) and set(ids)==set(chosen):
                chosen=ids; used=True
        except Exception:
            # Optional language service cannot interrupt analysis or mutate results.
            pass
    # Context-specific facts come from the deterministic recommendation, not LLM output.
    context=[advice.explanation,advice.next_step] if question=='why' else []
    return {'sentences':context+[by_id[i]['text'] for i in chosen], 'sources':(['Current listing check'] if context else [])+[by_id[i]['source'] for i in chosen], 'llm_used':used}


def seller_outcome(result):
    original=outcome(result)
    if original.kind=='clean' and quality_score(result).confirmed==2:
        return replace(original,headline='No difference found',summary='Your photo and title agree on the details we checked.',badge='Checked')
    if result.has_provider_failure:
        return replace(original,headline='Could not finish the check',summary='Try again before making changes.',badge='Try again')
    if original.kind in ('mismatch','priority'):
        return replace(original,headline='Please review this listing' if original.kind=='mismatch' else 'Review this listing first',summary='We found details that may not match your product photo.',badge='Review needed')
    return replace(original,headline='A few details need your confirmation',summary='Please check the highlighted information before making any changes.',badge='Check details')


def technical_view_enabled():
    """Display preference for a local project demo; not an authentication boundary."""
    return os.getenv('SMARTLISTING_TECHNICAL_VIEW','0')=='1'
