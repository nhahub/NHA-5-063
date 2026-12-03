"""Verify local clean image ZIPs against the approved manifest (read-only)."""
import argparse, csv, hashlib, json, zipfile
from pathlib import Path
from collections import defaultdict

def main():
    p=argparse.ArgumentParser(); p.add_argument('--images',type=Path,default=Path('clean')); p.add_argument('--manifest',type=Path,default=Path('clean/clean_image_manifest.csv')); a=p.parse_args()
    with a.manifest.open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
    counts={}; hashes=defaultdict(set); ids=set()
    for split in ('train','val','test'):
        sub=[r for r in rows if r['split']==split]
        expected={r['archive_member'] for r in sub}
        if len(expected)!=len(sub): raise ValueError(f'Duplicate manifest members: {split}')
        with zipfile.ZipFile(a.images/f'{split}.zip') as z:
            actual=[x.filename for x in z.infolist() if not x.is_dir()]
            if set(actual)!=expected or len(actual)!=len(expected): raise ValueError(f'Archive membership mismatch: {split}')
            for r in sub:
                if r['product_id'] in ids: raise ValueError('Duplicate product ID')
                ids.add(r['product_id'])
                h=hashlib.sha256(z.read(r['archive_member'])).hexdigest()
                if h!=r['sha256']: raise ValueError(f'Image hash mismatch: {r["product_id"]}')
                hashes[h].add(split)
        counts[split]=len(sub)
    if len(ids)!=len(rows) or any(len(s)>1 for s in hashes.values()): raise ValueError('Split integrity failed')
    print(json.dumps({'status':'PASS','splits':counts,'total':len(ids),'cross_split_exact_sha256_groups':0},indent=2))
if __name__=='__main__': main()
