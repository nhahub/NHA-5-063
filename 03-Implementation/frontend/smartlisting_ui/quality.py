"""Read-only consistency indicators; never participate in routing or model confidence."""
from dataclasses import dataclass, asdict
import json
import re
from html import escape
from .models import ResultView, ListingInfo, parse_assess, parse_listing

ATTRIBUTES = ('PRODUCT_TYPE', 'COLOR')
COLORS = 'BLACK|WHITE|GREY_SILVER|BLUE|BROWN|BEIGE_NUDE|RED|PINK|PURPLE|GREEN|YELLOW|ORANGE|GOLD'

@dataclass(frozen=True)
class QualityScore:
    lower: int
    upper: int
    confirmed: int
    mismatches: int
    unresolved: int

    @property
    def label(self):
        return str(self.lower) if self.lower == self.upper else f'{self.lower}–{self.upper}'

    @property
    def resolved(self):
        return self.confirmed + self.mismatches

    @property
    def display_label(self):
        return 'Insufficient evidence' if self.resolved == 0 else self.label

    @property
    def display_metric(self):
        return 'Possible type & color consistency / 100' if self.unresolved else 'Type & color consistency / 100'


def quality_score(result: ResultView) -> QualityScore:
    statuses = [result.finding(a).status if result.finding(a) else 'UNDETERMINED' for a in ATTRIBUTES]
    m, x = statuses.count('MATCH'), statuses.count('MISMATCH')
    u = len(ATTRIBUTES) - m - x
    return QualityScore(m*50, (m+u)*50, m, x, u)


def consensus(result: ResultView):
    """Only visual values, never seller text; TTA is correlated with CNN."""
    out = []
    finding = result.finding('COLOR')
    def canonical(value):
        v = re.sub(r'[\s/]+', '_', value.strip().upper()).strip('_')
        return v if re.fullmatch(COLORS, v) else None
    if finding and finding.image_value and canonical(finding.image_value):
        out.append({'reader':'CNN', 'color':canonical(finding.image_value), 'score':finding.confidence})
    elif not result.has_provider_failure:
        for flag in result.evidence_flags:
            match = re.fullmatch(r'IMAGE_TENTATIVE_COLOR_('+COLORS+r')_(\d{5})', flag)
            if match and int(match[2]) <= 10000:
                out.append({'reader':'CNN (tentative)', 'color':match[1], 'score':int(match[2])/10000})
                break
    for reader in ('TTA', 'CLIP'):
        candidates=[]
        for flag in result.evidence_flags:
            match = re.fullmatch(r'IMAGE_EXPERIMENTAL_'+reader+r'_1_('+COLORS+r')_(\d{5})', flag)
            if match and int(match[2]) <= 10000:
                candidates.append((match[1],int(match[2])/10000))
        if len(set(candidates)) == 1:
            color, score = candidates[0]
            out.append({'reader':reader,'color':color,'score':score})
    return out


def consensus_summary(result: ResultView):
    """Explain candidate agreement without using seller text to select the color.

    Compare the already selected visual candidate to the title for display only.
    No result, confidence, review state, or score is changed.
    """
    candidates = consensus(result)
    if len(candidates) < 2:
        return None
    counts = {r['color']: sum(x['color'] == r['color'] for x in candidates) for r in candidates}
    support = max(counts.values())
    leaders = [color for color, count in counts.items() if count == support]
    if len(leaders) != 1 or support < 2:
        return {'support':support, 'total':len(candidates), 'color':None, 'title_relation':'UNRESOLVED'}
    color = leaders[0]
    f = result.finding('COLOR')
    claim = re.sub(r'[\s/]+', '_', (f.text_value or '').strip().upper()).strip('_') if f else ''
    relation = 'UNRESOLVED'
    if f and f.reason_code != 'TEXT_CLAIM_UNCERTAIN' and re.fullmatch(COLORS, claim):
        relation = 'AGREES' if claim == color else 'DIFFERS'
    return {'support':support, 'total':len(candidates), 'color':color, 'title_relation':relation}


def report_bytes(result, history, comparison=None):
    score = quality_score(result)
    body = {'report_version':'1.0', 'scope':'Product type and color consistency only; not verified correctness or publishing approval.',
            'assessment':asdict(result), 'quality_score':asdict(score), 'advisory_visual_candidates':consensus(result), 'advisory_consensus_summary':consensus_summary(result),
            'seller_decision_history':history, 'reassessment_comparison':comparison, 'published':False}
    return json.dumps(body,ensure_ascii=False,indent=2).encode('utf-8')


def reassess_correction(client, result, suggestion):
    """Use a persisted decision and the same stored image; create a new listing ID."""
    stored = client.get_listing(result.listing_id)
    original = stored['listing']
    if original['seller_title'] != result.listing.title:
        raise ValueError('The stored title changed. Reopen this listing before reassessing.')
    if not any(f.get('suggestion_id') == suggestion.suggestion_id and f.get('proposed_text') == suggestion.proposed_text for f in stored.get('suggested_fixes', [])):
        raise ValueError('This suggestion is no longer current.')
    history = client.decisions(result.listing_id)
    if not (history.get('storage') or {}).get('durable'):
        raise ValueError('A persistent seller decision is required.')
    decisions = [d for d in history.get('decisions', []) if d.get('suggestion_id') == suggestion.suggestion_id]
    if len(decisions) != 1 or not suggestion.is_replacement:
        raise ValueError('A saved title replacement is required.')
    decision = decisions[0]
    if decision.get('choice') == 'ACCEPT':
        title = suggestion.proposed_text
    elif decision.get('choice') == 'EDIT':
        title = decision.get('edited_text')
    else:
        raise ValueError('Ignored suggestions cannot be reassessed.')
    if not isinstance(title, str) or not title.strip() or len(title)>300:
        raise ValueError('The saved correction is not a valid title.')
    response = client.reassess_saved_title(result.listing_id, decision['decision_id'])
    new_id = response['listing_id']
    if new_id == result.listing_id:
        raise ValueError('The recheck must have a separate listing ID.')
    after = parse_assess(response, ListingInfo(new_id,title,original.get('seller_description'),original.get('seller_category')))
    return comparison_from_results(result, after, decision['decision_id'])


def comparison_from_results(before, after, decision_id):
    return {'original_listing_id':before.listing_id,'decision_id':decision_id,
            'before_title':before.listing.title,'after_title':after.listing.title,'before_score':asdict(quality_score(before)),
            'after_score':asdict(quality_score(after)), 'before_state':before.review_state,'after_state':after.review_state,
            'new_listing_id':after.listing_id,'after_findings':[asdict(f) for f in after.findings],
            'after_provider_failure':after.has_provider_failure or any(f.endswith(('PROVIDER_FAILURE','CONTRACT_VIOLATION')) for f in after.evidence_flags),
            'after_mode':after.mode,'published':False}


def restore_comparison(client, listing_id):
    stored = client.latest_reassessment(listing_id).get('comparison')
    if stored is None:
        return None
    before, after = parse_listing(stored['before']), parse_listing(stored['after'])
    if before is None or after is None or before.listing_id != listing_id:
        raise ValueError('Stored comparison is invalid.')
    return comparison_from_results(before, after, stored['decision_id'])



def report_html(result, history, comparison=None, *, locale="en"):
    """Readable seller report; technical audit remains a separate JSON export."""
    from .seller_guide import seller_rows, seller_score, recommend
    from .i18n import localize_html, t
    display=seller_score(result)
    advice=recommend(result)
    def verbatim(value, tag=None):
        value = escape(str(value))
        if tag:
            marker = ' data-sl-verbatim' if locale == 'ar' else ''
            return f'<{tag}{marker}>{value}</{tag}>'
        return f'<span data-sl-verbatim>{value}</span>' if locale == 'ar' else value
    def cell(v):
        return '<td>'+escape(str(v if v is not None else 'Not reported'))+'</td>'
    rows=''.join('<tr>'+''.join(cell(v) for v in (r.attribute,r.image.text,r.claim.text,r.status_label,r.image.note))+'</tr>' for r in seller_rows(result))
    def decision_text(d):
        choice=d.get('choice')
        label={'ACCEPT':'Accepted suggestion','EDIT':'Saved an edit','IGNORE':'Ignored suggestion'}.get(choice,'Recorded decision')
        saved=next((x for x in result.suggestions if x.suggestion_id==d.get('suggestion_id')),None)
        wording=d.get('edited_text') if choice=='EDIT' else saved.proposed_text if choice=='ACCEPT' and saved and saved.is_replacement else None
        return '<li>'+escape(t(label,locale))+((': '+verbatim(wording)) if wording else '')+'</li>'
    decisions=''.join(decision_text(d) for d in history.get('decisions',[]))
    compare=''
    if comparison:
        def score(side):
            v=comparison[side+'_score']
            return str(v['lower'])+'/100' if v['lower']==v['upper'] else 'Check incomplete'
        compare='<h2>Before and after</h2><p>Before: '+verbatim(comparison['before_title'])+' · '+escape(score('before'))+'</p><p>After: '+verbatim(comparison['after_title'])+' · '+escape(score('after'))+'</p>'
        if comparison.get('after_provider_failure'):
            compare+='<p>The new check did not finish. Improvement has not been confirmed.</p>'
    markup = ('<!doctype html><html lang="en"><meta charset="utf-8"><title>SmartListing quality report</title>'
            '<style>body{font:16px system-ui;color:#172e29;max-width:900px;margin:40px auto;padding:20px}h1{font-size:30px}h2{font-size:20px}table{border-collapse:collapse;width:100%}td,th{border:1px solid #ccc;padding:9px;text-align:left}small{color:#53635f}@media print{body{margin:0}}</style>'
            '<h1>SmartListing Copilot · Quality report</h1><p>Listing: '+escape(result.listing_id)+' · '+escape(result.assessed_at)+'</p>'+verbatim(result.listing.title,'h2')+
            '<h2>Product type &amp; color: '+escape(display['label'])+'</h2><p>'+escape(display['detail'])+'</p>'
            '<p>Only type and color are measured. The report is not a guarantee of overall product quality. Nothing was published.</p>'
            '<table><thead><tr><th>Detail</th><th>Photo suggests</th><th>Title says</th><th>Result</th><th>Note</th></tr></thead><tbody>'+rows+'</tbody></table>'
            '<h2>Recommended next step</h2><p>'+escape(advice.headline)+'</p><p>'+escape(advice.explanation)+'</p><p>'+escape(advice.next_step)+'</p>'
            '<h2>Your saved decisions</h2>' + ('<ul>'+decisions+'</ul>' if decisions else '<p>No decisions recorded.</p>') + compare + '</html>')
    if locale == 'ar':
        markup = localize_html(markup, 'ar').replace('<html lang="en">', '<html lang="ar" dir="rtl">').replace('text-align:left','text-align:right')
    return markup.encode('utf-8')
