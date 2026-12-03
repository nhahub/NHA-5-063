import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import pytest
from audit_splits_labels import audit
from metrics import classification_metrics,binary_metrics,expected_calibration_error
from evaluate_predictions import evaluate

def test_split_leakage_detected():
    rows=[dict(product_id='1',split='train',label_type='dress',label_color='blue'),
          dict(product_id='1',split='test',label_type='dress',label_color='blue')]
    assert 'PRODUCT_ID_LEAKAGE' in [x['code'] for x in audit(rows)['issues']]

def test_missing_labels_detected():
    rows=[dict(product_id='1',split='test',label_type='',label_color='blue')]
    assert any(x['code']=='MISSING_LABEL' for x in audit(rows)['issues'])

def test_valid_split_passes():
    rows=[dict(product_id='1',split='train',label_type='dress',label_color='blue'),
          dict(product_id='2',split='test',label_type='shirt',label_color='red')]
    assert audit(rows)['status']=='PASS'

def test_multiclass_metrics_hand_calculated():
    m=classification_metrics(['a','a','b','b'],['a','b','b','b'])
    assert m['accuracy']==.75
    assert m['confusion_matrix']==[[1,1],[0,2]]
    assert m['macro_f1']==pytest.approx((2/3+4/5)/2)

def test_binary_counts_hand_calculated():
    m=binary_metrics(['MISMATCH','MISMATCH','MATCH','MATCH'],['MISMATCH','MATCH','MISMATCH','MATCH'])
    assert (m['tp'],m['fp'],m['fn'],m['tn'])==(1,1,1,1)
    assert m['f1']==.5 and m['false_positive_rate']==.5

def test_calibration_perfect():
    assert expected_calibration_error(['a','a'],['a','a'],[1.,1.])['ece']==0.

def test_reject_stub_as_model_evidence():
    r=[dict(product_id='1',split='test',gold='a',prediction='a',origin='manual',model_version='v1',is_stub='true')]
    with pytest.raises(ValueError,match='stub'): evaluate(r,'cv_type')

def test_reject_validation_as_test():
    r=[dict(product_id='1',split='validation',gold='a',prediction='a',origin='manual',model_version='v1')]
    with pytest.raises(ValueError,match='test'): evaluate(r,'cv_type')

def test_synthetic_and_manual_separate():
    base=dict(split='test',model_version='v1',is_stub='false')
    rows=[dict(base,product_id='1',gold='apparel',prediction='apparel',origin='manual'),
          dict(base,product_id='2',gold='footwear',prediction='apparel',origin='synthetic')]
    result=evaluate(rows,'cv_type')
    assert result['groups']['manual']['accuracy']==1
    assert result['groups']['synthetic']['accuracy']==0
