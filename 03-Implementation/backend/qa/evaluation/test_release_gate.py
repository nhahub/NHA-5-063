import csv,sys,pytest
from pathlib import Path
from app.providers.canonical import CanonicalMapping
from release_gate import validate_official,digest,validation_digest
@pytest.fixture
def case(tmp_path):
    p=tmp_path/'manifest.csv';p.write_text('product_id,split,label_type,label_color\n1,test,apparel,blue\n2,test,other,red\n3,validation,apparel,blue\n')
    m=CanonicalMapping();f={'status':'APPROVED_FROZEN','validation_only':True,'approved_by':'TEST','approved_at':'TEST','thresholds':{'type':.7,'color':.7},'model_version':'test-model','cv_manifest_sha256':digest(p),'validation_manifest_sha256':validation_digest(p),'class_order':{'type':list(m.class_order),'color':sorted(m.color_families)}}
    rows=[{'product_id':k,'split':'test','gold':gold,'prediction':gold,'origin':'real_labeled','model_version':'test-model','is_stub':'false','confidence':'.9','dataset_version':digest(p)} for k,gold in [('1','apparel'),('2','other')]]
    return rows,p,f,m

def test_official_accepts_complete_known_fixture(case):
    assert validate_official(*case[:3],'cv_type',case[3])==case[3].categories
@pytest.mark.parametrize('field,value',[('is_stub',''),('origin','synthetic'),('dataset_version','old'),('confidence','nan'),('gold','other'),('prediction','home'),('model_version','wrong')])
def test_bad_prediction_rejected(case,field,value):
    rows,p,f,m=case;rows[0][field]=value
    with pytest.raises(ValueError):validate_official(rows,p,f,'cv_type',m)
@pytest.mark.parametrize('field,value',[('cv_manifest_sha256','old'),('validation_only','true'),('thresholds',{'type':1.2}),('approved_by',''),('class_order',{'type':['apparel']}),('validation_manifest_sha256','0'*64)])
def test_bad_freeze_rejected(case,field,value):
    rows,p,f,m=case;f[field]=value
    with pytest.raises(ValueError):validate_official(rows,p,f,'cv_type',m)

def test_missing_test_row(case):
    rows,p,f,m=case
    with pytest.raises(ValueError):validate_official(rows[:1],p,f,'cv_type',m)

def test_abstention_and_color_gate(case):
    rows,p,f,m=case
    for r,g in zip(rows,['blue','red']):r.update(gold=g,prediction=g)
    rows[0].update(prediction='UNDETERMINED',confidence='')
    assert validate_official(rows,p,f,'cv_color',m)==m.color_families

def test_nlp_not_scored_against_visual_metadata(case):
    rows,p,f,m=case
    with pytest.raises(ValueError):validate_official(rows,p,f,'nlp_type',m)

def test_wrong_type_index_order_rejected(case):
    rows,p,f,m=case;f['class_order']['type']=list(reversed(m.class_order))
    with pytest.raises(ValueError,match='index order'):validate_official(rows,p,f,'cv_type',m)

def test_frozen_m3_color_neutral_excluded_only_from_scoring(case):
    from m3_cv.config import COLOUR_FAMILIES
    rows,p,f,m=case
    p.write_text('product_id,split,label_type,label_color\n1,test,apparel,blue\n2,test,other,multi\n3,validation,apparel,blue\n')
    f.update(cv_manifest_sha256=digest(p),validation_manifest_sha256=validation_digest(p))
    f['class_order']['color']=list(COLOUR_FAMILIES)
    for r,g in zip(rows,['blue','multi']):r.update(gold=g,prediction='blue',dataset_version=digest(p))
    assert validate_official(rows,p,f,'cv_color',m)==m.color_families-{'multi','unknown'}
    with pytest.raises(ValueError):validate_official(rows[:1],p,f,'cv_color',m)
    f['class_order']['color']=list(reversed(COLOUR_FAMILIES))
    with pytest.raises(ValueError,match='index order'):validate_official(rows,p,f,'cv_color',m)
