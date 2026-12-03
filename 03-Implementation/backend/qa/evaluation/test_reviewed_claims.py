import pytest
from evaluate_reviewed_claims import claim_scores,predicted_claim
from app.providers.canonical import CanonicalMapping
from app.schemas import TextClaims

def test_exact_claim_scores_hand_calculated():
    g=[('PRESENT','red'),('PRESENT','blue'),('ABSENT',None),('PRESENT','pink')]
    p=[('PRESENT','red'),('PRESENT','red'),('PRESENT','green'),('UNDETERMINED',None)]
    s=claim_scores(g,p); assert (s['tp'],s['fp'],s['fn'])==(1,2,2);assert s['precision']==s['recall']==s['f1']==pytest.approx(1/3);assert s['exact_claim_accuracy']==.25 and s['coverage']==.75

def test_absent_is_not_abstention():
    s=claim_scores([('ABSENT',None),('ABSENT',None)],[('ABSENT',None),('UNDETERMINED',None)])
    assert s['exact_claim_accuracy']==s['coverage']==.5 and s['precision'] is None

def test_canonical_uncertain_not_claim():
    m=CanonicalMapping(); assert predicted_claim(TextClaims(listing_id='T',claimed_type='tshirt'),'type',m)==('UNDETERMINED',None)
    assert predicted_claim(TextClaims(listing_id='T',claimed_type='shirt'),'type',m)==('PRESENT','apparel')

def test_unknown_is_not_absent():
    assert predicted_claim(TextClaims(listing_id='T',extraction_flags=['TYPE_UNMAPPED']),'type',CanonicalMapping())==('UNDETERMINED',None)
