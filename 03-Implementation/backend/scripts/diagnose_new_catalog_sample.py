"""Deterministic, disjoint-from-manual metadata diagnostic; not human gold or independent certification."""
import argparse,csv,hashlib,json,random,tempfile,zipfile,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from fastapi.testclient import TestClient
from app.config import Settings,CONSERVATIVE_ALT_POLICY,ReviewPolicy
from app.enums import ReviewState
from app.main import create_app

def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--test-zip',type=Path,required=True);p.add_argument('--output-dir',type=Path,required=True);a=p.parse_args()
    excluded={r['source_product_id'] for r in read(ROOT/'review/manual_approved_M4_v2.csv')};excluded.update(p.stem for p in (ROOT/'tests/real_images').glob('*.jpg'))
    rows=read(ROOT/'clean/test.csv');refs={r['product_id']:r for r in read(ROOT/'clean/clean_image_manifest.csv') if r['split']=='test'}
    rng=random.Random(20261201);sample=[]
    for label in sorted({r['master_5'] for r in rows}):
        pool=sorted((r for r in rows if r['master_5']==label and r['id'] not in excluded),key=lambda r:r['id']);sample.extend(rng.sample(pool,min(10,len(pool))))
    a.output_dir.mkdir(parents=True,exist_ok=True)
    # Sample is determined exclusively by frozen metadata, before inference.
    selection=[{'id':r['id'],'source_title':r['productDisplayName'],'metadata_type':r['master_5'],'metadata_color':r['colour_family'],'image_sha256':refs[r['id']]['sha256']} for r in sample]
    (a.output_dir/'new_catalog_sample.json').write_text(json.dumps(selection,indent=2,ensure_ascii=False),encoding='utf-8')
    outputs=[];policy=ReviewPolicy(policy_id='FRS-CANDIDATE-1',multiple_major_routes_to=ReviewState.HIGH_PRIORITY,missing_claim_routes_to=ReviewState.NEEDS_REVIEW)
    with tempfile.TemporaryDirectory() as tmp,zipfile.ZipFile(a.test_zip) as z:
        settings=Settings(provider_mode='REAL',cv_factory='app.providers.real_cv:M3CVProvider',mode='SQLITE',sqlite_path=str(Path(tmp)/'diag.db'),image_upload_root=str(Path(tmp)/'uploads'),cross_master_severity='CRITICAL',type_confidence_threshold=.70,color_confidence_threshold=.70,review_policy=policy)
        with TestClient(create_app(settings=settings)) as c:
            for i,r in enumerate(selection):
                b=z.read(refs[r['id']]['archive_member']);assert hashlib.sha256(b).hexdigest()==r['image_sha256']
                u=c.post('/uploads/images',content=b,headers={'content-type':'image/jpeg'});u.raise_for_status()
                q=c.post('/assess',json={'listing_id':f'CAT-DIAG-{i:03d}','product_id':r['id'],'seller_title':r['source_title'],'image_path_or_upload_ref':u.json()['image_path_or_upload_ref']});q.raise_for_status();d=q.json();assert not d['provider_issues'] and d['mode']=='REAL';assert d['policy']['policy_id']=='FRS-CANDIDATE-1';outputs.append({'reference':r,'response':d})
            for i in range(len(selection)):assert c.get(f'/listings/CAT-DIAG-{i:03d}').status_code==200
    stats={}
    for attr in ['type','color']:
        # Agreement with dataset metadata is NOT title claim correctness; missing claims are allowed.
        for modality,field in [('cv','predicted_'+attr),('nlp','claimed_'+attr)]:
            vals=[(x['reference']['metadata_'+attr],x['response']['visual_evidence' if modality=='cv' else 'text_claims'][field]) for x in outputs];stats[modality+'_'+attr]={'total':len(vals),'exact_metadata_agreement':sum(a==b for a,b in vals),'null':sum(b is None for a,b in vals)}
    summary={'status':'TECHNICAL_DIAGNOSTIC_NOT_HUMAN_GOLD','sample_size':len(selection),'seed':20261201,'manual_case_overlap':0,'model_test_split_previously_evaluated':True,'provider_failures':0,'stored_readbacks':len(outputs),'metadata_agreement_only':stats,'limitations':'Stratified up to 10 per class; not representative, source labels not independently visually verified, source titles not independently claim-annotated, no tuning, not official accuracy or independent test certification.'}
    (a.output_dir/'new_catalog_responses.json').write_text(json.dumps(outputs,indent=2,ensure_ascii=False),encoding='utf-8');(a.output_dir/'new_catalog_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
