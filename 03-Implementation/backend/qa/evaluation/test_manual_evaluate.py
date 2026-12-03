import pytest
from manual_evaluate import eligible, verify_images, evaluate, scores

def row():
    return dict(manual_case_id='T1',source_product_id='1',split='test',cross_split_exact_duplicate='False',visual_category_verdict='match',visual_color_verdict='undetermined',author_id='A')
def pred():
    return dict(manual_case_id='T1',source_product_id='1',split='test',is_stub='false',model_version='fixture',predicted_category_verdict='MATCH',predicted_color_verdict='MISSING')
def test_masks():
    s=eligible([row()]); assert len(s['category'])==1 and not s['color']
def test_pending():
    with pytest.raises(ValueError,match='approval'): eligible([row()],True)
def test_approved_attribute():
    r=row(); r.update(category_approval='APPROVED',category_reviewer_id='B'); assert len(eligible([r],True)['category'])==1
def test_leakage():
    m=[dict(product_id='1',split='test',sha256='a'*64),dict(product_id='2',split='train',sha256='a'*64)]
    with pytest.raises(ValueError,match='leaked'): verify_images([row()],m)
def test_join():
    r=row(); assert evaluate([r],[pred()],eligible([r]))['metrics']['category']['accuracy']==1

def test_stub():
    r=row(); p=pred(); p['is_stub']='true'
    with pytest.raises(ValueError,match='Stub'): evaluate([r],[p],eligible([r]))
def test_missing_id():
    with pytest.raises(ValueError,match='exactly'): evaluate([row()],[],eligible([row()]))
def test_abstention():
    s=scores(['MISMATCH','MISMATCH','MATCH'],['MISMATCH','UNDETERMINED','MISSING']); assert s['strict_recall']==.5 and s['covered_recall']==1 and s['missing']==1 and s['undetermined']==1

def test_full_listing():
    r=row(); r['visual_color_verdict']='mismatch'; p=pred(); p['predicted_color_verdict']='mismatch'; s=evaluate([r],[p],eligible([r])); assert s['metrics']['full_listing']['exact_both_accuracy']==1
