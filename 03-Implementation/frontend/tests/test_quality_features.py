import json
from dataclasses import replace
import pytest
from smartlisting_ui.models import ListingInfo, parse_assess
from smartlisting_ui.quality import quality_score, consensus, report_bytes, report_html, reassess_correction
from conftest import finding, assess_payload


def result(payload):
    return parse_assess(payload, ListingInfo('L1','White handbag','A bag','Accessories'))


def test_score_matches_and_mismatch(clean_payload,mismatch_payload):
    assert quality_score(result(clean_payload)).label=='100'
    assert quality_score(result(mismatch_payload)).label=='50'


@pytest.mark.parametrize('status',['UNDETERMINED','MISSING'])
def test_unresolved_is_range(status):
    r=result(assess_payload([finding('PRODUCT_TYPE','MATCH','TYPE_MATCH'),finding('COLOR',status,'LOW_CONFIDENCE')]))
    s=quality_score(r)
    assert (s.lower,s.upper,s.unresolved)==(50,100,1)


def test_no_evidence_is_full_range():
    assert quality_score(result(assess_payload([]))).label=='0–100'


def test_consensus_uses_visual_only_and_does_not_change_score():
    r=result(assess_payload([finding('PRODUCT_TYPE','MATCH','TYPE_MATCH'),finding('COLOR','UNDETERMINED','LOW_CONFIDENCE',image='black',text='white',conf=.69)]))
    r=replace(r,evidence_flags=('IMAGE_EXPERIMENTAL_TTA_1_BLACK_07289','IMAGE_EXPERIMENTAL_CLIP_1_BLACK_07969','IMAGE_EXPERIMENTAL_CLIP_2_WHITE_02031'))
    assert [x['color'] for x in consensus(r)]==['BLACK']*3
    assert [x['score'] for x in consensus(r)]==[.69,.7289,.7969]
    assert quality_score(r).label=='50–100'
    assert r.review_state=='NEEDS_REVIEW'
    assert consensus(replace(r,listing=replace(r.listing,title='Red handbag')))==consensus(r)


def test_tentative_and_bad_scores():
    r=result(assess_payload([finding('COLOR','UNDETERMINED','IMAGE_PREDICTION_UNKNOWN',text='pink')]))
    r=replace(r,evidence_flags=('IMAGE_TENTATIVE_COLOR_PINK_03632','IMAGE_EXPERIMENTAL_CLIP_1_RED_10001','IMAGE_EXPERIMENTAL_TTA_1_PINK_05500','IMAGE_EXPERIMENTAL_TTA_1_RED_05500'))
    assert consensus(r)==[{'reader':'CNN (tentative)','color':'PINK','score':.3632}]


def test_export_contains_actual_audit_and_escapes_html(clean_payload):
    r=replace(result(clean_payload),listing=ListingInfo('L1','<script>alert(1)</script>'))
    history={'decisions':[{'choice':'ACCEPT','decision_id':'D1'}]}
    data=json.loads(report_bytes(r,history))
    assert data['seller_decision_history']==history and data['published'] is False
    assert data['quality_score']['lower']==100
    html=report_html(r,history).decode()
    assert '<script>' not in html and '&lt;script&gt;' in html


class FakeClient:
    def __init__(self, before, clean, choice='ACCEPT', durable=True):
        self.before=before; self.clean=clean; self.choice=choice; self.durable=durable; self.sent=[]
    def get_listing(self,lid):
        return {'listing':{'seller_title':'White handbag','seller_description':'A bag','seller_category':'Accessories','product_id':'P1','image_path_or_upload_ref':'upload://same.jpg'},'suggested_fixes':self.before['suggested_fixes']}
    def decisions(self,lid):
        return {'storage':{'durable':self.durable},'decisions':[{'suggestion_id':'SUG-1','choice':self.choice,'decision_id':'D1','edited_text':'Edited black handbag'}]}
    def reassess_saved_title(self,lid,decision_id):
        assert lid=='L1' and decision_id=='D1'
        original=self.get_listing(lid)['listing']
        title='Black handbag' if self.choice=='ACCEPT' else 'Edited black handbag'
        self.sent.append({**original,'listing_id':'LST-NEW','seller_title':title})
        return {**self.clean,'listing_id':'LST-NEW'}


@pytest.mark.parametrize('choice,expected',[('ACCEPT','Black handbag'),('EDIT','Edited black handbag')])
def test_reassess_same_image_new_listing_saved_title(mismatch_payload,clean_payload,choice,expected):
    r=result(mismatch_payload)
    c=FakeClient(mismatch_payload,clean_payload,choice)
    comparison=reassess_correction(c,r,r.suggestions[0])
    assert c.sent[0]['image_path_or_upload_ref']=='upload://same.jpg'
    assert c.sent[0]['product_id']=='P1' and c.sent[0]['listing_id']!='L1'
    assert c.sent[0]['seller_title']==expected
    assert comparison['before_score']['lower']==50 and comparison['after_score']['lower']==100
    assert comparison['original_listing_id']=='L1' and comparison['decision_id']=='D1'
    assert not comparison['published']


@pytest.mark.parametrize('choice,durable',[('IGNORE',True),('ACCEPT',False)])
def test_ignored_or_unsaved_does_not_reassess(mismatch_payload,clean_payload,choice,durable):
    r=result(mismatch_payload);c=FakeClient(mismatch_payload,clean_payload,choice,durable)
    with pytest.raises(ValueError):
        reassess_correction(c,r,r.suggestions[0])
    assert not c.sent


def test_api_analytics_client():
    import httpx
    from smartlisting_ui.api import ApiClient
    def handler(req):
        assert req.method=='GET' and req.url.path=='/quality-analytics'
        return httpx.Response(200,json={'listings_assessed':0})
    c=ApiClient('http://svc'); c._http.close(); c._http=httpx.Client(transport=httpx.MockTransport(handler),base_url='http://svc')
    try: assert c.quality_analytics()=={'listings_assessed':0}
    finally: c.close()


def test_score_display_marks_unresolved_evidence_not_zero_quality():
    r=result(assess_payload([])); s=quality_score(r)
    assert s.display_label=='Insufficient evidence' and s.resolved==0 and s.label=='0–100'
    r=result(assess_payload([finding('PRODUCT_TYPE','MISMATCH','TYPE_CONFLICT'),finding('COLOR','UNDETERMINED','LOW_CONFIDENCE')]))
    s=quality_score(r); assert s.label=='0–50' and s.resolved==1 and s.display_metric.startswith('Possible')


def test_consensus_summary_compares_after_visual_selection_only():
    from smartlisting_ui.quality import consensus_summary
    r=result(assess_payload([finding('PRODUCT_TYPE','MISMATCH','TYPE_CONFLICT'),finding('COLOR','UNDETERMINED','IMAGE_PREDICTION_UNKNOWN',text='black')]))
    flags=('IMAGE_TENTATIVE_COLOR_YELLOW_04863','IMAGE_EXPERIMENTAL_TTA_1_YELLOW_05836','IMAGE_EXPERIMENTAL_CLIP_1_YELLOW_09786')
    r=replace(r,evidence_flags=flags)
    s=consensus_summary(r); assert s=={'support':3,'total':3,'color':'YELLOW','title_relation':'DIFFERS'}
    r2=result(assess_payload([finding('PRODUCT_TYPE','MATCH','TYPE_MATCH'),finding('COLOR','UNDETERMINED','IMAGE_PREDICTION_UNKNOWN',text='yellow')]))
    s2=consensus_summary(replace(r2,evidence_flags=flags)); assert s2['color']==s['color'] and s2['title_relation']=='AGREES'
    assert quality_score(r).label=='0–50' and quality_score(r2).label=='50–100'
