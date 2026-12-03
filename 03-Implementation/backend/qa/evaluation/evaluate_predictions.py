"""M6 evaluator: never select thresholds using held-out test data."""
import argparse,csv,json,hashlib
from pathlib import Path
from metrics import classification_metrics,binary_metrics,expected_calibration_error

MASTER5_CLASSES = ['accessories', 'apparel', 'footwear', 'personal care', 'other']

def verify_cv_type_against_manifest(rows, manifest_path):
    with open(manifest_path, encoding='utf-8-sig', newline='') as f:
        reference = {r['product_id']: r['label_type'] for r in csv.DictReader(f) if r['split'] == 'test'}
    if not reference: raise ValueError('No test reference IDs in manifest')
    for r in rows:
        if r['product_id'] not in reference: raise ValueError(f"Unknown test product ID: {r['product_id']}")
        if r['gold'] != reference[r['product_id']]: raise ValueError(f"Gold label mismatch for {r['product_id']}")
        if r['prediction'] not in MASTER5_CLASSES: raise ValueError(f"Invalid master_5 prediction for {r['product_id']}")
    full = [r for r in rows if r['origin'].strip().lower() == 'real_labeled']
    if full and {r['product_id'] for r in full} != set(reference):
        raise ValueError('Incomplete frozen test coverage for real_labeled CV type evaluation')


def evaluate(rows,task):
    if not rows: raise ValueError('No prediction rows')
    needed={'product_id','split','gold','prediction','origin','model_version'}
    for i,r in enumerate(rows,2):
        missing=[k for k in needed if not (r.get(k) or '').strip()]
        if missing: raise ValueError(f'Row {i}: missing {missing}')
        if r['split'].strip().lower()!='test': raise ValueError(f'Row {i}: only frozen test rows allowed')
        if r['origin'].strip().lower() not in ('manual','synthetic','real_labeled'): raise ValueError(f'Row {i}: invalid provenance')
        if r.get('is_stub','').strip().lower() in ('true','1','yes'): raise ValueError(f'Row {i}: stub prediction is not valid model evaluation')
    if len({r['product_id'] for r in rows})!=len(rows): raise ValueError('Duplicate product_id in predictions; supply one row per product/task')
    versions={r['model_version'] for r in rows}
    if len(versions)!=1: raise ValueError('Multiple model versions in one evaluation')
    out={'task':task,'model_version':next(iter(versions)),'dataset_part':'test','groups':{}}
    for origin in sorted(set(r['origin'].strip().lower() for r in rows)):
        subset=[r for r in rows if r['origin'].strip().lower()==origin]
        truth=[r['gold'] for r in subset]; pred=[r['prediction'] for r in subset]
        if task in ('cv_type','cv_color','nlp_type','nlp_color'):
            scores=classification_metrics(truth,pred, labels=MASTER5_CLASSES if task=='cv_type' else None)
            if all((r.get('confidence') or '').strip() for r in subset):
                scores['calibration']=expected_calibration_error(truth,pred,[float(r['confidence']) for r in subset])
        else:
            scores=binary_metrics(truth,pred)
        out['groups'][origin]=scores
    return out

def main():
    # Official evaluation CLI. The lower-level evaluate() remains available for historical unit fixtures.
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    from app.providers.canonical import CanonicalMapping
    from release_gate import validate_official,digest
    ap=argparse.ArgumentParser(); ap.add_argument('predictions'); ap.add_argument('--task',required=True,choices=['cv_type','cv_color','nlp_type','nlp_color','mismatch']); ap.add_argument('--test-manifest',required=True); ap.add_argument('--freeze-record',required=True); ap.add_argument('--output',default='evaluation_results.json'); a=ap.parse_args()
    try:
        freeze=json.loads(Path(a.freeze_record).read_text(encoding='utf-8-sig'))
        with open(a.predictions,encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
        labels=validate_official(rows,a.test_manifest,freeze,a.task,CanonicalMapping())
        # For M3's 13-class head, all 6,460 IDs must be submitted and checked;
        # the 50 neutral ground-truth rows are excluded from color scoring only.
        scored=[r for r in rows if r['gold'] in labels]
        if not scored:raise ValueError('No eligible rows for this model vocabulary')
        truth=[r['gold'] for r in scored]; pred=[r['prediction'] for r in scored]; covered=[r for r in scored if r['prediction']!='UNDETERMINED']
        class_order=freeze['class_order']['type' if a.task=='cv_type' else 'color']
        scores=classification_metrics(truth,pred,labels=list(class_order)+(['UNDETERMINED'] if 'UNDETERMINED' in pred else []))
        # Abstention is an output only, never a gold class or part of the macro-F1 denominator.
        scores['macro_f1']=sum(scores['per_class'][l]['f1'] for l in labels)/len(labels)
        scores['coverage']=len(covered)/len(scored);scores['abstentions']=len(scored)-len(covered);scores['n_submitted']=len(rows);scores['n_excluded_neutral']=len(rows)-len(scored)
        scores['covered_accuracy']=sum(r['gold']==r['prediction'] for r in covered)/len(covered) if covered else None
        scores['calibration_covered']=expected_calibration_error([r['gold'] for r in covered],[r['prediction'] for r in covered],[float(r['confidence']) for r in covered]) if covered else None
        result={'task':a.task,'model_version':rows[0]['model_version'],'dataset_version':digest(a.test_manifest),'origin':'real_labeled','class_order':class_order,'metrics':scores,'prediction_sha256':digest(a.predictions),'freeze_sha256':digest(a.freeze_record),'errors':[{'product_id':r['product_id'],'gold':r['gold'],'prediction':r['prediction']} for r in scored if r['gold']!=r['prediction']]}
        Path(a.output).write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8'); print('Wrote',a.output)
    except (ValueError,KeyError,TypeError,OSError) as exc: ap.exit(2,'EVALUATION BLOCKED: '+str(exc)+'\n')
if __name__=='__main__':main()
