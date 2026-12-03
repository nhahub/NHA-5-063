"""Independent M6 audit. Input CSV: product_id,split,label_type,label_color[,image_path]."""
import argparse,csv,json,collections,hashlib
from pathlib import Path

def audit(rows, root=None):
    issues=[]; ids={}; paircounts=collections.Counter(); splits=collections.Counter(); labels=collections.defaultdict(lambda:collections.Counter())
    for i,row in enumerate(rows,2):
        pid=(row.get('product_id') or '').strip(); split=(row.get('split') or '').strip().lower()
        typ=(row.get('label_type') or '').strip(); color=(row.get('label_color') or '').strip()
        if not pid: issues.append({'row':i,'code':'MISSING_PRODUCT_ID'})
        if split not in ('train','validation','test'): issues.append({'row':i,'code':'INVALID_SPLIT','value':split})
        if not typ or not color: issues.append({'row':i,'code':'MISSING_LABEL','product_id':pid})
        if pid:
            ids.setdefault(pid,set()).add(split)
        paircounts[(pid,split)]+=1; splits[split]+=1
        labels[split][typ]+=1
        path=(row.get('image_path') or '').strip()
        if root and path:
            candidate=(Path(root)/path).resolve(); base=Path(root).resolve()
            if not candidate.is_relative_to(base): issues.append({'row':i,'code':'UNSAFE_IMAGE_PATH','product_id':pid})
            elif not candidate.is_file(): issues.append({'row':i,'code':'MISSING_IMAGE','product_id':pid})
    for pid,sp in ids.items():
        if len(sp)>1: issues.append({'code':'PRODUCT_ID_LEAKAGE','product_id':pid,'splits':sorted(sp)})
    for (pid,split),n in paircounts.items():
        if n>1: issues.append({'code':'DUPLICATE_PRODUCT_ID_WITHIN_SPLIT','product_id':pid,'split':split,'count':n})
    return {'rows':sum(splits.values()),'split_counts':dict(splits),'unique_product_ids':len(ids),
            'type_distribution':{k:dict(v) for k,v in labels.items()},
            'issues':issues,'blocking_issues':sum(x['code'] in ('PRODUCT_ID_LEAKAGE','INVALID_SPLIT','MISSING_PRODUCT_ID','MISSING_LABEL') for x in issues),
            'status':'FAIL' if issues else 'PASS',
            'notes':['No proof of split freeze/date, class approval, annotation quality, near-duplicate image leakage or test-set reuse from CSV alone.',
                     'Image checks only run when --image-root and image_path are supplied.']}

def main():
    a=argparse.ArgumentParser(); a.add_argument('manifest'); a.add_argument('--image-root'); a.add_argument('--output',default='split_label_audit.json'); args=a.parse_args()
    with open(args.manifest,encoding='utf-8-sig',newline='') as f:
        r=csv.DictReader(f); required={'product_id','split','label_type','label_color'}
        if not required.issubset(r.fieldnames or []): raise SystemExit(f'Missing columns: {sorted(required-set(r.fieldnames or []))}')
        result=audit(list(r),args.image_root)
    Path(args.output).write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps({'status':result['status'],'issues':len(result['issues']),'output':args.output}))
    raise SystemExit(1 if result['issues'] else 0)
if __name__=='__main__':main()
