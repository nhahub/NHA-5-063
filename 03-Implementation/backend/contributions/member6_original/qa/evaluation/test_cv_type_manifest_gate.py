import csv
import pytest
from evaluate_predictions import verify_cv_type_against_manifest, evaluate, MASTER5_CLASSES

@pytest.fixture
def frozen(tmp_path):
    p = tmp_path / 'manifest.csv'
    with p.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['product_id','split','label_type'])
        w.writeheader()
        w.writerows([{'product_id':'1','split':'test','label_type':'apparel'}, {'product_id':'2','split':'test','label_type':'other'}, {'product_id':'3','split':'train','label_type':'footwear'}])
    return p

def row(pid='1', gold='apparel', pred='apparel', origin='manual'):
    return {'product_id':pid,'gold':gold,'prediction':pred,'origin':origin,'split':'test','model_version':'real-v1'}

def test_reject_unknown_id(frozen):
    with pytest.raises(ValueError, match='Unknown test'):
        verify_cv_type_against_manifest([row(pid='3')], frozen)

def test_reject_wrong_gold(frozen):
    with pytest.raises(ValueError, match='Gold label mismatch'):
        verify_cv_type_against_manifest([row(gold='footwear')], frozen)

def test_reject_invalid_predicted_class(frozen):
    with pytest.raises(ValueError, match='Invalid master_5'):
        verify_cv_type_against_manifest([row(pred='home')], frozen)

def test_reject_incomplete_real_labeled_coverage(frozen):
    with pytest.raises(ValueError, match='Incomplete frozen'):
        verify_cv_type_against_manifest([row(origin='real_labeled')], frozen)

def test_fixed_five_class_confusion_matrix(frozen):
    r = row()
    verify_cv_type_against_manifest([r], frozen)
    score = evaluate([r], 'cv_type')['groups']['manual']
    assert score['labels'] == MASTER5_CLASSES
    assert len(score['confusion_matrix']) == 5
    assert score['per_class']['other']['support'] == 0
