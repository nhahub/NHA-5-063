"""Run actual multimodal inference on the 60-case manual set. Diagnostic only.
This deliberately does not create independent QA signoff or an approved freeze record.
"""
import argparse, csv, hashlib, json, sys, tempfile, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'qa/evaluation')]
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app
from app.providers.canonical import CanonicalMapping
from app.schemas import TextClaims
from manual_evaluate import eligible,evaluate,verify_images
from evaluate_reviewed_claims import claim_scores,predicted_claim

def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--test-zip',type=Path,required=True);p.add_argument('--output-dir',type=Path,default=ROOT/'evidence/real_integration');a=p.parse_args()
    gold=read(ROOT/'review/manual_approved_M4_v2.csv');ngold={r['manual_case_id']:r for r in read(ROOT/'review/nlp_claim_gold_M4_v2.csv')};manifest=read(ROOT/'clean/clean_image_manifest.csv');assert verify_images(gold,manifest)==0
    refs={r['product_id']:r for r in manifest};sets=eligible(gold,True);mapping=CanonicalMapping();version=sha(ROOT/'qa/split_manifest.csv');model_version='cv-ebf284f0+thr-ab7d0b5c'
    sources=['app/providers/catalog_nlp.py','app/providers/real_cv.py','app/providers/real_nlp.py','app/lexicons/clothes.py','app/lexicons/colors.py','app/providers/canonical.py','app/providers/real_mismatch_nlp.py','app/services/orchestrator.py','app/config.py']
    pipeline_version='e2e-'+hashlib.sha256((model_version+version+'|INTERIM|CRITICAL|0.70|'+''.join(sha(ROOT/f) for f in sources)).encode()).hexdigest()[:16]
    result=[];pred=[];claims={'type':[[],[]],'color':[[],[]]};counts={};a.output_dir.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(a.test_zip) as z:
        settings=Settings(provider_mode='REAL',cv_factory='app.providers.real_cv:M3CVProvider',mode='SQLITE',sqlite_path=str(Path(tmp)/'manual.db'),image_upload_root=str(Path(tmp)/'uploads'),cross_master_severity='CRITICAL',type_confidence_threshold=.70,color_confidence_threshold=.70)
        with TestClient(create_app(settings=settings)) as client:
            h=client.get('/health').json();assert h['mode']=='REAL' and all(not x['is_stub'] and x['available'] for x in h['providers'].values())
            for row in gold:
                case=row['manual_case_id'];pid=row['source_product_id'];ref=refs[pid];im=z.read(ref['archive_member']);assert hashlib.sha256(im).hexdigest()==ref['sha256']
                up=client.post('/uploads/images',content=im,headers={'content-type':'image/jpeg'});up.raise_for_status()
                r=client.post('/assess',json={'listing_id':case,'product_id':pid,'seller_title':row['seller_title'],'image_path_or_upload_ref':up.json()['image_path_or_upload_ref']});r.raise_for_status();d=r.json();assert d['mode']=='REAL' and not d['provider_issues'] and d['visual_evidence']['model_version']==model_version,(case,d['provider_issues'])
                v=d['visual_evidence'];m={x['name']:x['status'] for x in d['mismatch_report']['attributes']};state=d['assessment']['review_state'];counts[state]=counts.get(state,0)+1
                pred.append(dict(manual_case_id=case,source_product_id=pid,split='test',seller_title=row['seller_title'],image_ref=ref['archive_member'],predicted_category_verdict=m['PRODUCT_TYPE'],predicted_color_verdict=m['COLOR'],model_version=pipeline_version,cv_model_version=model_version,is_stub='false',listing_id=case,dataset_version=version,origin='manual',reference_category_verdict=row['visual_category_verdict'],reference_color_verdict=row['visual_color_verdict'],type_confidence=v['type_confidence'],color_confidence=v['color_confidence']))
                t=TextClaims.model_validate(d['text_claims']);assert all(row['seller_title'][s.start:s.end]==s.text for s in t.source_spans)
                for attr in claims:
                    ng=ngold[case]
                    if ng[attr+'_approval']=='APPROVED':claims[attr][0].append((ng['gold_'+attr+'_state'],ng['gold_'+attr]));claims[attr][1].append(predicted_claim(t,attr,mapping))
                result.append(d)
        with TestClient(create_app(settings=settings)) as client:
            for row in gold:assert client.get('/listings/'+row['manual_case_id']).status_code==200
    # Separate visual-admitted mask from stricter joint title/visual admission; neither is official QA.
    joint={a:[r for r in sets[a] if ngold[r['manual_case_id']][('type' if a=='category' else 'color')+'_approval']=='APPROVED'] for a in sets}
    out={'status':'PROVISIONAL_DIAGNOSTIC_ONLY','reason':'Post-integration development diagnostic after source-taxonomy adapter change. Same 60 cases were previously inspected; not a new independent holdout. Evaluation protocol, mismatch confidence freeze, independent QA and API approval remain pending. No thresholds selected using test outcomes.','n_actual_api_assessments':len(result),'n_sqlite_reopen_reads':len(result),'cv_model_version':model_version,'pipeline_version':pipeline_version,'dataset_version':version,'policy':'INTERIM (unapproved escalation/missing routing); M4-POL-001 CRITICAL cross-master; mismatch threshold 0.70 provisional','review_state_counts':counts,'visual_mask_diagnostics':evaluate(gold,pred,sets),'joint_title_visual_mask_diagnostics':evaluate(gold,pred,joint),'title_claim_diagnostics':{a:claim_scores(*v) for a,v in claims.items()},'language_scope':'60 English titles; no real bilingual performance claim','source_hashes':{f:sha(ROOT/f) for f in sources},'ground_truth_sha256':sha(ROOT/'review/manual_approved_M4_v2.csv'),'title_gold_sha256':sha(ROOT/'review/nlp_claim_gold_M4_v2.csv')}
    with (a.output_dir/'manual_real_predictions.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=pred[0]);w.writeheader();w.writerows(pred)
    (a.output_dir/'manual_real_assessments.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');(a.output_dir/'manual_real_diagnostics.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Real assessments:',len(result),'SQLite reopen reads:',len(result),'policy',out['policy']);print('Visual admitted:',{a:len(v) for a,v in sets.items()},'joint:',{a:len(v) for a,v in joint.items()});print('PROVISIONAL DIAGNOSTIC ONLY - independent QA/freeze pending');return 0
if __name__=='__main__':raise SystemExit(main())
