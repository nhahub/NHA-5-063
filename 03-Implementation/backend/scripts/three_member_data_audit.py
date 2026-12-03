"""Read-only verification against original archives; no label or split changes."""
import argparse,csv,hashlib,io,json,zipfile,sys
from pathlib import Path
from collections import Counter,defaultdict
from PIL import Image,ImageOps
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.providers.canonical import CanonicalMapping,key

def read(p):
    with open(p,encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def sha(b):return hashlib.sha256(b).hexdigest()
def run(source, root, output):
    m=CanonicalMapping(root/'data/mapping'); splits=('train','val','test'); clean=read(root/'clean/clean_image_manifest.csv'); q=read(root/'clean/quarantine.csv'); allrows=clean+q
    ids={r['product_id']:r for r in allrows}; assert len(ids)==len(allrows)
    hashes=defaultdict(set); pixels=defaultdict(set); perceptual=defaultdict(list); cleanids={r['product_id'] for r in clean}; qids={r['product_id'] for r in q}; byhash=defaultdict(set)
    for r in allrows:byhash[r['sha256']].add(r['split'])
    cross={h for h,s in byhash.items() if len(s)>1}; assert qids=={r['product_id'] for r in allrows if r['sha256'] in cross}
    report={'mapping':m.diagnostics,'splits':{},'original_count':len(allrows),'quarantine_count':len(q),'clean_count':len(clean),'original_exact_groups':len(cross),'image_bytes_status':'NOT_REPRODUCED','mapping_gaps':[]}
    for s in splits:
        original=read(root/f'review/image_manifest.csv'); orig={r['product_id']:r for r in original if r['split']==s}; subset=[r for r in allrows if r['split']==s]; kept=read(root/f'clean/{s}.csv'); assert len({r['id'] for r in kept})==len(kept)
        assert {r['id'] for r in kept}=={r['product_id'] for r in clean if r['split']==s}; assert set(orig)=={r['product_id'] for r in subset}
        assert all(orig[r['product_id']]['sha256']==r['sha256'] for r in subset)
        with zipfile.ZipFile(source/'processed-20261128T125417Z-1-001.zip') as z: raw=list(csv.DictReader(io.StringIO(z.read(f'processed/{s}.csv').decode('utf-8-sig'))))
        assert len(raw)==len(subset); assert {r['id'] for r in raw}==set(orig); rawidx={r['id']:r for r in raw}; assert all(r==rawidx[r['id']] for r in kept)
        for r in kept:
            assert r['master_5'] in m.categories and r['colour_family'] in m.color_families
            assert Path(r['image_path']).name==r['id']+'.jpg'
            candidates=m.composite[(key(r['articleType']),key(r['subCategory']),key(r['masterCategory']))]
            if (r['master_5'],r['canonical_group']) not in candidates:report['mapping_gaps'].append({'split':s,'id':r['id'],'candidates':sorted(candidates),'existing':[r['master_5'],r['canonical_group']]})
        report['splits'][s]={'original':len(raw),'clean':len(kept),'removed':len(raw)-len(kept),'before_classes':dict(Counter(r['master_5'] for r in raw)),'after_classes':dict(Counter(r['master_5'] for r in kept))}
        path=source/f'{s}.zip'
        if not path.exists():continue
        with zipfile.ZipFile(path) as z:
            report['splits'][s]['non_image_members']=[x.filename for x in z.infolist() if not x.is_dir() and Path(x.filename).suffix.lower() not in ('.jpg','.jpeg','.png')]; actual=[x.filename for x in z.infolist() if not x.is_dir() and Path(x.filename).suffix.lower() in ('.jpg','.jpeg','.png')]; assert len(actual)==len(set(actual)); assert set(actual)=={r['archive_member'] for r in subset}
            for r in subset:
                b=z.read(r['archive_member']); assert sha(b)==r['sha256']
                with Image.open(io.BytesIO(b)) as img:
                    im=ImageOps.exif_transpose(img).convert('RGB'); im.load(); px=sha(str(im.size).encode()+b'\0'+im.tobytes())
                    if r['product_id'] in cleanids:
                        gray=im.convert('L').resize((9,8),Image.Resampling.LANCZOS); vals=list(gray.getdata()); dh=''.join('1' if vals[y*9+x]>vals[y*9+x+1] else '0' for y in range(8) for x in range(8))
                        perceptual[dh].append({'split':s,'product_id':r['product_id'],'dhash':dh,'pixel_sha256':px})
                if r['product_id'] in cleanids:hashes[r['sha256']].add(s);pixels[px].add(s)
        report['splits'][s]['decoded_and_hash_verified']=len(subset)
    assert not any(len(v)>1 for v in hashes.values()); assert not any(len(v)>1 for v in pixels.values())
    if all('decoded_and_hash_verified' in r for r in report['splits'].values()):
        groups={h:rs for h,rs in perceptual.items() if len({r['split'] for r in rs})>1}; candidates=[r for rs in groups.values() for r in rs]
        with (output.parent/'dhash_reproduced.csv').open('w',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=['split','product_id','dhash','pixel_sha256']);w.writeheader();w.writerows(candidates)
        prior=read(root/'near_duplicate/dhash_review_candidates.csv')
        same={tuple(x[k] for k in ('split','product_id','dhash','pixel_sha256')) for x in candidates}=={tuple(x[k] for k in ('split','product_id','dhash','pixel_sha256')) for x in prior}
        report.update(image_bytes_status='PASS',clean_exact_groups=0,clean_decoded_pixel_groups=0,equal_dhash_groups=len(groups),equal_dhash_flagged=len(candidates),equal_dhash_previous_candidates_match=same)
    else:report.update(clean_exact_groups=None,clean_decoded_pixel_groups=None)
    report['frozen_sha256']={str(p.relative_to(root)):sha(p.read_bytes()) for p in sorted((root/'clean').glob('*.csv'))}; report['status']='PASS_WITH_DOCUMENTED_MAPPING_GAPS'; output.write_text(json.dumps(report,indent=2),encoding='utf-8'); print(json.dumps({k:v for k,v in report.items() if k not in ('mapping','frozen_sha256')},indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,default=Path('evidence/completion/data_audit.json'));a=p.parse_args();run(a.source,Path.cwd(),a.output)
