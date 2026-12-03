import pandas as pd, zipfile, glob, pathlib, hashlib, json, io, argparse
from PIL import Image
parser=argparse.ArgumentParser()
parser.add_argument("--input",type=pathlib.Path,required=True)
parser.add_argument("--output",type=pathlib.Path,required=True)
args=parser.parse_args()
root=args.input;out=args.output;out.mkdir(parents=True,exist_ok=True)
pz=zipfile.ZipFile(glob.glob(str(root/'processed*zip'))[0]); records=[]; allids={}; hashes={}; cross=[]; summary={}
for split in ('train','val','test'):
 z=zipfile.ZipFile(root/f'{split}.zip');df=pd.read_csv(pz.open(f'processed/{split}.csv')); ids=set(df.id.astype(str)); names=[n for n in z.namelist() if n.lower().endswith('.jpg')]; seen=set(); bad=[]; dupe=[]
 for n in names:
  pid=pathlib.PurePosixPath(n).stem;b=z.read(n);h=hashlib.sha256(b).hexdigest();
  if pid in seen:dupe.append(pid)
  seen.add(pid)
  if pid in allids and allids[pid]!=split: cross.append([pid,allids[pid],split])
  allids[pid]=split
  try:
   im=Image.open(io.BytesIO(b));im.load();w,ht=im.size
  except Exception as e:bad.append([pid,str(e)]);w=ht=0
  hashes.setdefault(h,[]).append((split,pid));records.append([split,pid,h,w,ht])
 summary[split]={'csv_rows':len(df),'image_files':len(names),'missing_ids':sorted(ids-seen),'extra_ids':sorted(seen-ids),'duplicate_image_ids':dupe,'decode_errors':bad}
print(summary)
leaks=[{'sha256':h,'members':v} for h,v in hashes.items() if len({s for s,p in v})>1]
pd.DataFrame(records,columns=['split','product_id','sha256','width','height']).to_csv(out/'image_manifest.csv',index=False)

(out/"image_audit_reproduced.json").write_text(json.dumps({"splits":summary,"cross_split_ids":cross,"cross_split_exact_image_duplicates":leaks},indent=2))
