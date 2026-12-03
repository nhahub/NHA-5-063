"""Quarantine all members of cross-split exact-byte duplicate groups. Never modify inputs."""
import argparse,csv,hashlib,io,json,zipfile
from pathlib import Path
from collections import defaultdict,Counter

def write(path,rows,fields):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows)

def run(root,out,images=False):
    out.mkdir(parents=True,exist_ok=False)
    sources=list(root.glob('processed-*.zip'))
    if len(sources)!=1: raise ValueError('Expected exactly one processed-*.zip')
    data={}; manifest=[]; groups=defaultdict(set); ids=set()
    with zipfile.ZipFile(sources[0]) as z:
        for s in ('train','val','test'):
            with z.open(f'processed/{s}.csv') as f: data[s]=list(csv.DictReader(io.TextIOWrapper(f,encoding='utf-8-sig')))
            with zipfile.ZipFile(root/f'{s}.zip') as im:
                names={Path(n).stem:n for n in im.namelist() if n.lower().endswith('.jpg')}
                expected={r['id'] for r in data[s]}
                if len(expected)!=len(data[s]) or expected!=set(names) or ids&expected: raise ValueError('ID integrity failure '+s)
                ids.update(expected)
                for pid,n in names.items():
                    h=hashlib.sha256(im.read(n)).hexdigest(); groups[h].add(s)
                    manifest.append(dict(split=s,product_id=pid,sha256=h,archive_member=n))
    bad={h for h,v in groups.items() if len(v)>1}
    removed=[r for r in manifest if r['sha256'] in bad]; kept=[r for r in manifest if r['sha256'] not in bad]
    banned={r['product_id'] for r in removed}; summary={}
    for s,rows in data.items():
        clean=[r for r in rows if r['id'] not in banned]
        write(out/f'{s}.csv',clean,list(rows[0])); summary[s]={'before':len(rows),'removed':len(rows)-len(clean),'after':len(clean),'classes_before':dict(Counter(r['master_5'] for r in rows)),'classes_after':dict(Counter(r['master_5'] for r in clean))}
        if images:
            with zipfile.ZipFile(root/f'{s}.zip') as src,zipfile.ZipFile(out/f'{s}.zip','w',zipfile.ZIP_DEFLATED) as dst:
                for r in kept:
                    if r['split']==s: dst.writestr(r['archive_member'],src.read(r['archive_member']))
    fields=list(manifest[0]); write(out/'quarantine.csv',removed,fields); write(out/'clean_image_manifest.csv',kept,fields)
    residual=defaultdict(set)
    for r in kept: residual[r['sha256']].add(r['split'])
    assert not any(len(v)>1 for v in residual.values())
    manual=root/'manual_visual_review.csv'; overlap=None
    if manual.exists():
        with manual.open(encoding='utf-8-sig',newline='') as f: overlap=sorted({r['source_product_id'] for r in csv.DictReader(f)}&banned)
    report={'policy':'quarantine all cross-split exact byte duplicate groups, no reassignment','splits':summary,'original_cross_split_groups':len(bad),'remaining_cross_split_groups':0,'quarantined_rows':len(removed),'manual_ids_quarantined':overlap,'images_written':images,'requires_retraining_and_validation_recalibration':True,'near_duplicate_audit_performed':False}
    (out/'clean_split_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8'); print(json.dumps(report,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--input',type=Path,default=Path('.')); p.add_argument('--output',type=Path,required=True); p.add_argument('--images',action='store_true'); a=p.parse_args(); run(a.input,a.output,a.images)
