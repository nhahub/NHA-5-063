import argparse,csv,io,zipfile,hashlib,json
from collections import defaultdict,Counter
from pathlib import Path
from PIL import Image,ImageOps

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',default='clean');p.add_argument('--manifest',default='clean/clean_image_manifest.csv');p.add_argument('--output',default='evidence/near_duplicate_refined');p.add_argument('--manual',default='review/manual_visual_review.csv');a=p.parse_args();root=Path(a.root);out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
 with open(a.manifest,encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
 groups=defaultdict(list); pixels=defaultdict(list)
 for split in ('train','val','test'):
  with zipfile.ZipFile(root/(split+'.zip')) as z:
   for r in rows:
    if r['split']!=split:continue
    raw=z.read(r['archive_member']);assert hashlib.sha256(raw).hexdigest()==r['sha256'],r['product_id']
    with Image.open(io.BytesIO(raw)) as im:
     im=ImageOps.exif_transpose(im).convert('RGB');px=hashlib.sha256(str(im.size).encode()+b'\0'+im.tobytes()).hexdigest()
     g=list(im.convert('L').resize((9,8),Image.Resampling.LANCZOS).getdata());dh=''.join('1' if g[y*9+x]>g[y*9+x+1] else '0' for y in range(8) for x in range(8))
    item={'split':split,'product_id':r['product_id'],'dhash':dh,'pixel_sha256':px};groups[dh].append(item);pixels[px].append(item)
 def cross(d):return {k:v for k,v in d.items() if len({r['split'] for r in v})>1}
 dg=cross(groups); pg=cross(pixels); flagged=[r for v in dg.values() for r in v]; exact=[r for v in pg.values() for r in v]; exactids={(r['split'],r['product_id']) for r in exact}
 for name,data in [('decoded_pixel_duplicates',exact),('dhash_review_candidates',flagged)]:
  with (out/(name+'.csv')).open('w',newline='',encoding='utf-8') as f:
   w=csv.DictWriter(f,fieldnames=['split','product_id','dhash','pixel_sha256']);w.writeheader();w.writerows(data)
 manual=[]
 with Path(a.manual).open(encoding='utf-8-sig') as f:
  for r in csv.DictReader(f):
   key=('test',r['source_product_id']);
   if key in {(x['split'],x['product_id']) for x in flagged} or key in exactids:manual.append({'manual_case_id':r['manual_case_id'],'source_product_id':key[1],'decoded_pixel_duplicate':key in exactids})
 with (out/'manual_flagged.csv').open('w',newline='',encoding='utf-8') as f:
  w=csv.DictWriter(f,fieldnames=['manual_case_id','source_product_id','decoded_pixel_duplicate']);w.writeheader();w.writerows(manual)
 report={'scanned':len(rows),'dhash_groups':len(dg),'dhash_flagged':len(flagged),'decoded_pixel_groups':len(pg),'decoded_pixel_flagged':len(exact),'decoded_pixel_flagged_by_split':dict(Counter(r['split'] for r in exact)),'manual_flagged':manual,'policy':'Report only; identical decoded RGB pixels are confirmed image duplicates; dHash alone is a candidate, not confirmation. No changes to data. No nonzero Hamming distance search.'}
 (out/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
if __name__=='__main__':main()
