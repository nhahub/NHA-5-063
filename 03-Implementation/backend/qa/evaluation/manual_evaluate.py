"""Manual mismatch evaluation adapter for M6; no model inference."""
import argparse, csv, hashlib, json
from pathlib import Path
from collections import Counter, defaultdict
from metrics import binary_metrics

ATTRS = ('category', 'color')
VALID = {'MATCH', 'MISMATCH'}
OUTPUTS = VALID | {'UNDETERMINED', 'MISSING'}

def norm(x): return str(x or '').strip().upper()
def digest(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):
    with open(p, encoding='utf-8-sig', newline='') as f: return list(csv.DictReader(f))
def index(rows, key):
    out = {}
    for r in rows:
        k = r[key].strip()
        if not k or k in out: raise ValueError('Blank or duplicate ID: '+k)
        out[k] = r
    return out

def verify_images(rows, manifest):
    by_id, by_hash = defaultdict(list), defaultdict(set)
    for r in manifest:
        s, h = r['split'], r['sha256'].lower()
        if s not in ('train','val','test') or len(h)!=64 or any(c not in '0123456789abcdef' for c in h): raise ValueError('Invalid image manifest')
        by_id[r['product_id']].append((s,h)); by_hash[h].add(s)
    for r in rows:
        entries = by_id[r['source_product_id']]
        if len(entries)!=1 or entries[0][0]!='test' or by_hash[entries[0][1]] != {'test'} or norm(r['cross_split_exact_duplicate'])!='FALSE':
            raise ValueError('Missing, duplicate or leaked image: '+r['manual_case_id'])
    return sum(len(v)>1 for v in by_hash.values())

def eligible(rows, official=False):
    index(rows,'manual_case_id')
    result = {a:[] for a in ATTRS}
    for r in rows:
        if norm(r['split'])!='TEST': raise ValueError('Non-test case')
        for a in ATTRS:
            label=norm(r['visual_'+a+'_verdict'])
            if label not in VALID | {'UNDETERMINED'}: raise ValueError('Invalid gold label')
            if label not in VALID: continue
            if official:
                status=norm(r.get(a+'_approval'))
                reviewer=norm(r.get(a+'_reviewer_id'))
                author=norm(r.get('author_id'))
                if status=='HOLD': continue
                if status!='APPROVED' or not reviewer or not author or reviewer==author or reviewer=='AI_ASSISTED_REVIEW':
                    raise ValueError('Pending independent '+a+' approval: '+r['manual_case_id'])
            result[a].append(r)
    return result

def scores(truth,pred):
    if not truth: return {'n':0,'accuracy':None,'coverage':None}
    # Existing patched M6 binary metrics: covered-only precision/recall/F1.
    result=binary_metrics(truth,[p if p in VALID else 'UNDETERMINED' for p in pred])
    result['covered_precision']=result['precision']; result['covered_recall']=result['recall']; result['covered_f1']=result['f1']
    result['undetermined']=pred.count('UNDETERMINED'); result['undetermined_rate']=pred.count('UNDETERMINED')/len(truth)
    result['missing']=pred.count('MISSING'); result['missing_rate']=pred.count('MISSING')/len(truth)
    tp=sum(t==p=='MISMATCH' for t,p in zip(truth,pred)); fp=sum(t=='MATCH' and p=='MISMATCH' for t,p in zip(truth,pred))
    positives=truth.count('MISMATCH'); fn=positives-tp
    result['strict_recall']=tp/positives if positives else None
    result['strict_f1']=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None
    result['full_confusion_matrix']={t:{p:sum(x==t and y==p for x,y in zip(truth,pred)) for p in sorted(OUTPUTS)} for t in sorted(VALID)}
    return result

def evaluate(rows, predictions, sets):
    gold=index(rows,'manual_case_id'); pred=index(predictions,'manual_case_id')
    if set(gold)!=set(pred): raise ValueError('Prediction IDs must exactly match all manual case IDs')
    versions=set()
    for k,r in pred.items():
        if norm(r.get('is_stub'))!='FALSE' or not r.get('model_version','').strip(): raise ValueError('Stub or missing model provenance')
        versions.add(r['model_version'].strip())
        if r['source_product_id']!=gold[k]['source_product_id'] or norm(r['split'])!='TEST': raise ValueError('Prediction identity mismatch')
        for a in ATTRS:
            if norm(r['predicted_'+a+'_verdict']) not in OUTPUTS: raise ValueError('Blank or invalid prediction: '+k)
    if len(versions)!=1: raise ValueError('Mixed model versions')
    out={'model_version':versions.pop(),'metrics':{},'errors':[]}
    for a in ATTRS:
        g=[norm(r['visual_'+a+'_verdict']) for r in sets[a]]
        p=[norm(pred[r['manual_case_id']]['predicted_'+a+'_verdict']) for r in sets[a]]
        out['metrics'][a]=scores(g,p)
        out['errors'] += [{'case_id':r['manual_case_id'],'attribute':a,'gold':x,'prediction':y} for r,x,y in zip(sets[a],g,p) if x!=y]
    both=set(r['manual_case_id'] for r in sets['category']) & set(r['manual_case_id'] for r in sets['color'])
    exact=covered=0; g=[]; p=[]
    for k in sorted(both):
        t=[norm(gold[k]['visual_'+a+'_verdict']) for a in ATTRS]; y=[norm(pred[k]['predicted_'+a+'_verdict']) for a in ATTRS]
        exact+=t==y; covered+=all(v in VALID for v in y)
        g.append('MISMATCH' if 'MISMATCH' in t else 'MATCH')
        p.append('MISMATCH' if 'MISMATCH' in y else 'MATCH' if y==['MATCH','MATCH'] else 'MISSING' if 'MISSING' in y else 'UNDETERMINED')
    out['metrics']['full_listing']={'n':len(both),'exact_both_accuracy':exact/len(both) if both else None,'both_coverage':covered/len(both) if both else None,'any_mismatch':scores(g,p)}
    return out

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--ground-truth',default='review/manual_approved_M4_v2.csv'); ap.add_argument('--manifest',default='clean/clean_image_manifest.csv'); ap.add_argument('--cv-manifest',default='qa/split_manifest.csv'); ap.add_argument('--review-register',default='review/independent_disagreement_register.csv'); ap.add_argument('--qa-signoff',default='evaluation/qa_review_signoff_M4_v2_PENDING.json'); ap.add_argument('--predictions'); ap.add_argument('--freeze-record'); ap.add_argument('--output',default='evaluation/manual_results.json'); args=ap.parse_args()
    try:
        rows=read(args.ground_truth); groups=verify_images(rows,read(args.manifest)); sets=eligible(rows, official=True)
        if groups: raise ValueError('Global cross-split exact image leakage')
        if not args.predictions:
            print('Approved category:',len(sets['category'])); print('Approved color:',len(sets['color'])); print('Approved full listing:',len({r['manual_case_id'] for r in sets['category']} & {r['manual_case_id'] for r in sets['color']})); print('Cross-split exact duplicate groups (global):',groups); print('PREPARATION ONLY - no model metrics'); return
        sets=eligible(rows,official=True)
        if not all(sets.values()): raise ValueError('No approved cases for an attribute')
        if not args.freeze_record: raise ValueError('Approved freeze record required')
        freeze=json.loads(Path(args.freeze_record).read_text(encoding='utf-8-sig'))
        if freeze.get('status')!='APPROVED_FROZEN' or freeze.get('validation_only') is not True or not freeze.get('thresholds') or not freeze.get('approved_by') or freeze.get('ground_truth_sha256')!=digest(args.ground_truth) or freeze.get('image_manifest_sha256')!=digest(args.manifest): raise ValueError('Invalid or changed approved freeze record')
        from release_gate import validate_freeze,validate_review_signoff
        signoff=json.loads(Path(args.qa_signoff).read_text(encoding='utf-8-sig'))
        validate_review_signoff(signoff,args.review_register,args.ground_truth)
        pred=read(args.predictions)
        version=digest(args.cv_manifest)
        if any(p.get('dataset_version')!=version or p.get('origin')!='manual' for p in pred):raise ValueError('Dataset version or manual provenance mismatch')
        result=evaluate(rows,pred,sets)
        validate_freeze(freeze,args.cv_manifest,result['model_version'],'manual')
        if freeze.get('model_version')!=result['model_version']: raise ValueError('Model version differs from freeze')
        result['dataset_version']=version
        result['qa_signoff_sha256']=digest(args.qa_signoff)
        result.update(status='MANUAL_SUBSET_ONLY',ground_truth_sha256=digest(args.ground_truth),image_manifest_sha256=digest(args.manifest),prediction_sha256=digest(args.predictions),freeze_sha256=digest(args.freeze_record),global_duplicate_groups=groups)
        Path(args.output).write_text(json.dumps(result,indent=2),encoding='utf-8'); print('Wrote',args.output)
    except (ValueError,KeyError,TypeError,OSError) as exc: ap.exit(2,'EVALUATION BLOCKED: '+str(exc)+'\n')
if __name__=='__main__': main()
