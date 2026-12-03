"""Read-only release checks; blinded manual audit never reads predictions."""
import csv,json,hashlib,sys,zipfile,io
from pathlib import Path
from collections import Counter,defaultdict
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'qa/evaluation'))
from app.providers.canonical import CanonicalMapping,key,CanonicalMismatchProvider
from app.schemas import TextClaims,VisualEvidence
from manual_evaluate import eligible,verify_images,index

def read(p):
    with Path(p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,rows,fields=None):
    # Never overwrite an owner-edited adjudication register on a reproduction run.
    p=Path(p); buf=io.StringIO(newline=''); w=csv.DictWriter(buf,fieldnames=fields or list(rows[0]));w.writeheader();w.writerows(rows);data=buf.getvalue().encode('utf-8-sig')
    if p.exists():
        if p.read_bytes()!=data:raise ValueError('Refusing to overwrite edited review artifact: '+str(p))
    else:p.write_bytes(data)
def run():
    r=ROOT;out=r/'evidence/completion';out.mkdir(exist_ok=True,parents=True);m=CanonicalMapping();mm=CanonicalMismatchProvider(m)
    refs=index(read(r/'clean/clean_image_manifest.csv'),'product_id');qa=index(read(r/'qa/split_manifest.csv'),'product_id');q=index(read(r/'clean/quarantine.csv'),'product_id'); assert not set(refs)&set(q)
    actual={};color_gaps=[]
    for s in ('train','val','test'):
        for x in read(r/f'clean/{s}.csv'):
            pid=x['id'];assert pid not in actual;actual[pid]=x; a=refs[pid];b=qa[pid]
            assert a['split']==s and b['split']==('validation' if s=='val' else s) and a['sha256']==b['sha256'] and b['label_type']==x['master_5'] and b['label_color']==x['colour_family'] and b['image_path']==a['archive_member']
            if x['colour_family'] not in m.colors.get(key(x['baseColour']),set()):color_gaps.append(pid)
    assert set(actual)==set(refs)==set(qa) and not color_gaps
    approval=json.loads((r/'approval_M4.json').read_text(encoding='utf-8'));approved=r/'review/manual_approved_M4.csv';assert approval['ground_truth_sha256']==digest(approved) and approval['image_manifest_sha256']==digest(r/'clean/clean_image_manifest.csv')
    manual=read(approved);original=index(read(r/'data/manual_test_set/Manual Test Set - M2 Working.csv'),'manual_case_id');assert len(manual)==len(original)==60
    assert len({x['source_product_id'] for x in manual})==len(manual);assert verify_images(manual,list(refs.values()))==0
    masks=eligible(manual,True);both={x['manual_case_id'] for x in masks['category']}&{x['manual_case_id'] for x in masks['color']};assert {k:len(v) for k,v in masks.items()}|{'full_listing':len(both)}==approval['approved_counts']
    for x in manual:
        k=x['manual_case_id'];p=x['source_product_id']; old=original[k];assert p in refs and refs[p]['split']=='test';assert Path(x['image_ref']).name==p+'.jpg';assert all(x[f]==v for f,v in old.items() if f not in ('admission_status','final_label'))
        for attr,field,labels in [('category','master_5',m.categories),('color','colour_family',m.color_families)]:
            claim=x['candidate_claimed_'+field];obs=x['visual_observed_'+field];verdict=x['visual_'+attr+'_verdict'];assert claim in labels
            if obs:assert obs in labels
            if x[attr+'_approval']=='APPROVED':assert obs and verdict==('match' if claim==obs else 'mismatch') and x[attr+'_reviewer_id']=='M4'
        if k in both:assert x['final_label'].lower()==('mismatch' if 'mismatch' in (x['visual_category_verdict'],x['visual_color_verdict']) else 'match')
    for a,filename in [('category','category_approved.csv'),('color','color_approved.csv')]:assert {x['manual_case_id'] for x in read(r/'evaluation'/filename)}=={x['manual_case_id'] for x in masks[a]}
    assert {x['manual_case_id'] for x in read(r/'evaluation/full_listing_approved.csv')}==both
    # Compare reconstructed fixture outputs to frozen artifacts semantically (CSV strings).
    syn=read(r/'synthetic/synthetic_clean_scoped.csv');reproduced=read(out/'synthetic_reproduced/synthetic_clean_scoped.csv');assert syn==reproduced
    assert read(r/'synthetic/synthetic_quarantined.csv')==read(out/'synthetic_reproduced/synthetic_quarantined.csv')
    assert read(r/'synthetic/scope_disagreements.csv')==read(out/'synthetic_reproduced/scope_disagreements.csv')
    index(syn,'fixture_id');counts=Counter();errors=[]
    for x in syn:
        pid=x['source_product_id']; assert refs[pid]['split']==x['split'] and pid not in q;assert x['is_synthetic'].lower()=='true' and x['data_origin']=='synthetic_rule_based'
        for col in ('master_5','colour_family','baseColour','canonical_group'):assert x['orig_'+col]==actual[pid][col]
        assert x['fixture_scope'] in ('category','color','category_and_color')
        for attr,col,labels in [('category','master_5',m.categories),('color','colour_family',m.color_families)]:
            scoped=x['fixture_scope'] in (attr,'category_and_color');original=x['orig_'+col];gen=x['gen_'+col];assert original in labels
            if scoped:assert gen in labels
            else:assert not gen
            expected='NOT_IN_SCOPE' if not scoped else 'MATCH' if original==gen else 'MISMATCH';assert x['expected_'+attr+'_verdict']==expected
        assert x['expected_scoped_verdict']==('MISMATCH' if 'MISMATCH' in [x['expected_category_verdict'],x['expected_color_verdict']] else 'MATCH')
        if x['evaluation_role']=='MAPPING_INCONSISTENCY_FIXTURE_ONLY':counts['mapping_only_fixtures']+=1;continue
        t=TextClaims(listing_id='FIXTURE',claimed_type=x['gen_master_5'] or None,claimed_color=x['gen_colour_family'] or None)
        v=VisualEvidence(listing_id='FIXTURE',predicted_type=x['orig_master_5'],predicted_color=x['orig_colour_family'],type_confidence=.99,color_confidence=.99,model_version='RULE_FIXTURE_NOT_REAL_CV')
        result={f.name.value:f.status.value for f in mm.compare(v,t).attributes}
        for attr,field,col in [('category','PRODUCT_TYPE','master_5'),('color','COLOR','colour_family')]:
            exp=x['expected_'+attr+'_verdict'];
            if exp=='NOT_IN_SCOPE':continue
            if attr=='color' and ({x['orig_'+col],x['gen_'+col]}&{'multi','unknown'}):exp='UNDETERMINED';counts['uncertain_color_checks']+=1
            counts['scoped_rule_checks']+=1
            if result[field]!=exp:errors.append({'fixture_id':x['fixture_id'],'attribute':attr,'expected_runtime':exp,'actual':result[field]})
        counts['rule_fixtures_executed']+=1
    assert not errors,errors[:10]
    # Review queue uses human approvals as-is, plus proposals explicitly requiring adjudication.
    queue=[]; disagreements=[]
    for x in manual:
        for attr,field in [('category','master_5'),('color','colour_family')]:
            original_label=x['category_verdict' if attr=='category' else 'color_verdict']; proposed=x['visual_'+attr+'_verdict']; obs=x['visual_observed_'+field]; label=x['true_'+field];
            if original_label.lower()!=proposed.lower() or label!=obs:
                disagreements.append(dict(case_id=x['manual_case_id'],product_id=x['source_product_id'],attribute=attr,existing_reference_label=label,existing_reference_verdict=original_label,proposed_corrected_label=obs,proposed_verdict=proposed,reason=x['visual_review_note'],supporting_evidence=f"test/{x['source_product_id']}.jpg; review/manual_approved_M4.csv",review_status='HISTORICAL_AI_PROPOSAL',human_adjudicator=x[attr+'_reviewer_id'],approval_status=x[attr+'_approval'],new_human_signoff='PENDING'))
            if x[attr+'_approval']!='APPROVED':queue.append(dict(case_id=x['manual_case_id'],product_id=x['source_product_id'],attribute=attr,current_approval=x[attr+'_approval'],proposed_action='KEEP_HOLD',reason=x['visual_review_note']+'; '+x['near_duplicate_disposition'],human_adjudicator='',approval_status='PENDING'))
    # New review requests: these do not change any frozen approval or label.
    proposals=[('MAN-000002','color','HOLD','Printed garment appears multicolored; target orange may not be uniquely identifiable.'),('MAN-000013','color','HOLD','Rust/red-brown stole needs a consistent target-color policy.'),('MAN-000015','color','HOLD','Makeup pan appears bronze/peach; distinction between gold and skin-tone shade needs confirmation.'),('MAN-000042','category','HOLD','Physical deodorant vs dataset Free Gifts/other; confirm consistent object-versus-source taxonomy.'),('MAN-000054','category','HOLD','Socks have apparel/accessories mapping ambiguity; confirm physical category policy.'),('MAN-000054','color','HOLD','Dark brown versus black is visually ambiguous in the source image.')]
    mi=index(manual,'manual_case_id')
    for k,a,action,reason in proposals:
        x=mi[k];queue.append(dict(case_id=k,product_id=x['source_product_id'],attribute=a,current_approval=x[a+'_approval'],proposed_action=action,reason=reason,human_adjudicator='',approval_status='PENDING'))
        field='master_5' if a=='category' else 'colour_family';disagreements.append(dict(case_id=k,product_id=x['source_product_id'],attribute=a,existing_reference_label=x['visual_observed_'+field],existing_reference_verdict=x['visual_'+a+'_verdict'],proposed_corrected_label='',proposed_verdict='HOLD_FOR_REVIEW',reason=reason,supporting_evidence=f"test/{x['source_product_id']}.jpg; evidence/completion/blinded_visual_sheet_{(int(k[-3:])-1)//20+1}.jpg",review_status='NEW_AI_REVIEW_REQUEST',human_adjudicator='',approval_status='PENDING',new_human_signoff='PENDING'))
    write(r/'review/independent_disagreement_register.csv',disagreements);write(r/'review/owner_review_queue.csv',queue)
    result={'status':'PASS_WITH_REVIEW_REQUESTS','frozen_manifest_sha256':digest(r/'qa/split_manifest.csv'),'mapping_version':m.version,'metadata_crosschecks':len(actual),'color_mapping_discrepancies':len(color_gaps),'manual_unique_cases':len(manual),'manual_original_columns_preserved_except_prior_admission_and_final_label':True,'approved_counts':approval['approved_counts'],'manual_reference_hash_preserved':True,'new_review_requests':len(proposals),'queue_rows':len(queue),'historical_and_new_disagreements':len(disagreements),'synthetic':dict(counts),'synthetic_rule_errors':errors,'real_model_metrics':None,'human_independent_signoff':'PENDING'}
    (out/'cross_role_verification.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
if __name__=='__main__':run()
