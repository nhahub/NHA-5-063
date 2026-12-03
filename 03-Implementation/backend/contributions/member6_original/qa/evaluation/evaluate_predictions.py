"""M6 evaluator: never select thresholds using held-out test data."""
import argparse,csv,json,hashlib
from pathlib import Path
from metrics import classification_metrics,binary_metrics,expected_calibration_error

MASTER5_CLASSES = ['apparel', 'accessories', 'footwear', 'personal care', 'other']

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
    ap=argparse.ArgumentParser(); ap.add_argument('predictions'); ap.add_argument('--task',required=True,choices=['cv_type','cv_color','nlp_type','nlp_color','mismatch']);
    ap.add_argument('--test-manifest',help='Approved frozen split manifest; required for cv_type'); ap.add_argument('--freeze-record',required=True,help='Existing signed-off validation threshold record'); ap.add_argument('--output',default='evaluation_results.json'); a=ap.parse_args()
    freeze=json.loads(Path(a.freeze_record).read_text(encoding='utf-8'))
    if freeze.get('status')!='APPROVED_FROZEN' or not freeze.get('validation_only') or not freeze.get('thresholds') or not freeze.get('approved_by'):
        raise SystemExit('BLOCKED: approved validation-only frozen threshold record required; no test evaluation performed')
    with open(a.predictions,encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
    if a.task=='cv_type':
        if not a.test_manifest: raise SystemExit('BLOCKED: --test-manifest required for cv_type')
        verify_cv_type_against_manifest(rows, a.test_manifest)
    result=evaluate(rows,a.task)
    result['threshold_freeze_reference']=str(a.freeze_record)
    result['prediction_file_sha256']=hashlib.sha256(Path(a.predictions).read_bytes()).hexdigest()
    Path(a.output).write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
    print(f'Wrote {a.output}; groups={list(result["groups"])}')
if __name__=='__main__':main()
