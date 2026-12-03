import pytest
from release_gate import validate_review_signoff,digest
@pytest.fixture
def case(tmp_path):
    p=tmp_path/'review.csv';p.write_text('case_id,attribute,review_status\nX,color,NEW_AI_REVIEW_REQUEST\nY,category,HISTORICAL_AI_PROPOSAL\n')
    f={'status':'APPROVED','reviewer_id':'TEST-HUMAN','approved_at':'TEST','review_register_sha256':digest(p),'decisions':[{'case_id':'X','attribute':'color','decision':'RETAIN_EXISTING','reason':'test fixture only'}]}
    return f,p

def test_complete_review_fixture(case):validate_review_signoff(*case)
@pytest.mark.parametrize('field,value',[('status','PENDING'),('reviewer_id','AI_ASSISTED_REVIEW'),('review_register_sha256','bad'),('decisions',[])])
def test_pending_or_tampered_review(case,field,value):
    f,p=case;f[field]=value
    with pytest.raises(ValueError):validate_review_signoff(f,p)

def test_changed_gold_cannot_silently_pass(case):
    f,p=case;f['decisions'][0]['decision']='CHANGE_LABEL'
    with pytest.raises(ValueError,match='newly approved'):validate_review_signoff(f,p)

def test_hold_requires_new_mask(case,tmp_path):
    f,p=case;f['decisions'][0]['decision']='HOLD';gt=tmp_path/'v2.csv';gt.write_text('manual_case_id,color_approval\nX,HOLD\n')
    with pytest.raises(ValueError):validate_review_signoff(f,p)
    f['ground_truth_sha256']=digest(gt);validate_review_signoff(f,p,gt)
    gt.write_text('manual_case_id,color_approval\nX,APPROVED\n');f['ground_truth_sha256']=digest(gt)
    with pytest.raises(ValueError):validate_review_signoff(f,p,gt)
