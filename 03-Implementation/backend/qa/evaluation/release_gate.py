"""Fail-closed official CV/attribute evaluation input validation. No inference."""
import csv,hashlib,json,math,io
from pathlib import Path

def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):
    with open(path,encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def unique(rows,key):
    result={}
    for r in rows:
        val=r.get(key,'').strip()
        if not val or val in result:raise ValueError('Blank or duplicate '+key)
        result[val]=r
    if not result:raise ValueError('Empty input')
    return result

def validation_bytes(manifest):
    """Canonical export of validation-only rows; hash binds the actual held-out partition."""
    rows=read(manifest); fields=list(rows[0]); out=io.StringIO(newline='')
    w=csv.DictWriter(out,fieldnames=fields,lineterminator='\n');w.writeheader();w.writerows(r for r in rows if r['split']=='validation')
    return out.getvalue().encode('utf-8')

def validation_digest(manifest):return hashlib.sha256(validation_bytes(manifest)).hexdigest()

def validate_freeze(freeze, manifest, model_version, task):
    if freeze.get('status')!='APPROVED_FROZEN' or freeze.get('validation_only') is not True or not str(freeze.get('approved_by','')).strip() or not str(freeze.get('approved_at','')).strip():raise ValueError('Approved validation-only freeze required')
    if freeze.get('model_version')!=model_version:raise ValueError('Model version mismatch')
    if freeze.get('cv_manifest_sha256')!=digest(manifest):raise ValueError('Frozen manifest hash mismatch')
    validation_sha=freeze.get('validation_manifest_sha256','')
    if validation_sha!=validation_digest(manifest):raise ValueError('Validation manifest hash mismatch')
    thresholds=freeze.get('thresholds',{})
    if not isinstance(thresholds,dict) or not thresholds or any(type(v) not in (float,int) or not math.isfinite(v) or not 0<=v<=1 for v in thresholds.values()):raise ValueError('Invalid threshold values')
    required={'type'} if task=='cv_type' else {'color'} if task=='cv_color' else {'type','color'}
    if not required.issubset(thresholds):raise ValueError('Missing attribute threshold')
    # File-level attestation, not authentication of human signature or validation execution.
    if task.startswith('cv_') and not freeze.get('class_order'):raise ValueError('Model class order required')

def validate_official(rows,manifest,freeze,task,mapping):
    if task not in ('cv_type','cv_color','nlp_type','nlp_color'):raise ValueError('Use manual_evaluate.py for mismatch/full listing evaluation')
    if task.startswith('nlp_'):raise ValueError('NLP gold must come from title claims, not image metadata; use reviewed claim contract')
    refs=unique(read(manifest),'product_id'); pred=unique(rows,'product_id'); test={k:r for k,r in refs.items() if r['split']=='test'}
    if set(pred)!=set(test):raise ValueError('Incomplete or unexpected frozen test IDs')
    if any(r['split'] not in ('train','validation','test') for r in refs.values()):raise ValueError('Invalid reference split')
    attr='type' if task=='cv_type' else 'color'; labels=mapping.categories if attr=='type' else mapping.color_families
    gold_labels=labels
    order=freeze.get('class_order',{}).get(attr,[]) if isinstance(freeze.get('class_order'),dict) else []
    if attr=='color' and set(order)==mapping.color_families-{'multi','unknown'}:
        from m3_cv.config import COLOUR_FAMILIES
        if list(order)!=COLOUR_FAMILIES:raise ValueError('Color index order differs from frozen M3 model')
        labels=mapping.color_families-{'multi','unknown'}
    if len(order)!=len(labels) or set(order)!=set(labels):raise ValueError('Class order vocabulary mismatch')
    if attr == 'type' and list(order) != list(mapping.class_order):raise ValueError('Type index order differs from frozen target_labels.csv')
    versions={r.get('model_version','').strip() for r in rows}
    if len(versions)!=1 or not next(iter(versions)):raise ValueError('Single nonempty model version required')
    validate_freeze(freeze,manifest,next(iter(versions)),task)
    dataset_version=digest(manifest)
    for k,r in pred.items():
        if r.get('is_stub','').lower()!='false' or r.get('origin','')!='real_labeled' or r.get('split')!='test':raise ValueError('Explicit real test provenance required')
        if r.get('dataset_version')!=dataset_version:raise ValueError('Dataset version mismatch')
        if r.get('gold')!=test[k]['label_'+attr] or r['gold'] not in gold_labels:raise ValueError('Gold label mismatch')
        if r.get('prediction') not in labels|{'UNDETERMINED'}:raise ValueError('Invalid canonical prediction')
        conf=r.get('confidence','')
        if r['prediction']!='UNDETERMINED' and not conf:raise ValueError('Confidence required for predicted label')
        if conf and (not math.isfinite(float(conf)) or not 0<=float(conf)<=1):raise ValueError('Invalid confidence')
    return labels

def validate_review_signoff(signoff,register,ground_truth=None):
    """A file records an accountable human attestation; it cannot authenticate a person."""
    if signoff.get('status')!='APPROVED' or not str(signoff.get('reviewer_id','')).strip() or str(signoff['reviewer_id']).upper() in {'AI','AI_ASSISTED_REVIEW'} or not signoff.get('approved_at'):
        raise ValueError('Independent human QA signoff pending')
    if signoff.get('review_register_sha256')!=digest(register):raise ValueError('Review register hash mismatch')
    requests={(r['case_id'],r['attribute']) for r in read(register) if r['review_status']=='NEW_AI_REVIEW_REQUEST'}
    decisions=signoff.get('decisions',[]); got={(d.get('case_id'),d.get('attribute')) for d in decisions}
    if len(got)!=len(decisions) or got!=requests:raise ValueError('Review adjudication incomplete')
    if any(d.get('decision') not in ('RETAIN_EXISTING','HOLD') or not str(d.get('reason','')).strip() for d in decisions):raise ValueError('Changed labels require a newly approved manifest and refreeze')
    holds=[d for d in decisions if d['decision']=='HOLD']
    if holds:
        if ground_truth is None or signoff.get('ground_truth_sha256')!=digest(ground_truth):raise ValueError('HOLD decisions require the newly approved ground truth hash')
        rows=unique(read(ground_truth),'manual_case_id')
        for d in holds:
            if rows.get(d['case_id'],{}).get(d['attribute']+'_approval')!='HOLD':raise ValueError('HOLD decision disagrees with newly approved admission mask')
