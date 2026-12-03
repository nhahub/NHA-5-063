import sys,csv,json,hashlib,io,zipfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import os
os.chdir(root)
import numpy as np, torch
from PIL import Image
from scipy.ndimage import binary_propagation
from m3_cv.metrics import softmax
from m3_cv.quality import quality_report,load_quality_config
from m3_cv.torch_utils import load_model_from_checkpoint,eval_transform
from collections import Counter
root=Path.cwd(); a=np.load('cv_artifacts/val_logits.npz',allow_pickle=True); t=json.load(open('cv_artifacts/thresholds.json')); tp=softmax(a['type_logits'],t['type']['temperature']); cp=softmax(a['colour_logits'],t['colour']['temperature']);cfg=load_quality_config('cv_artifacts/quality_config.json')
manifest={r['product_id']:r for r in csv.DictReader(open('clean/clean_image_manifest.csv',encoding='utf-8-sig')) if r['split']=='val'}
torch.set_num_threads(3); model,meta=load_model_from_checkpoint('cv_artifacts/best.pt',torch.device('cpu')); tf=eval_transform(meta['img_size']); batches=[]; indices=[]
with zipfile.ZipFile(sys.argv[1]) as z:
 for i,pid in enumerate(a['ids']):
    if cp[i].max()>=.6 or tp[i].max()<.90:continue
    m=manifest[str(pid)]; b=z.read(m['archive_member']); assert hashlib.sha256(b).hexdigest()==m['sha256']; im=Image.open(io.BytesIO(b)).convert('RGB')
    if quality_report(im,cfg)['flags']:continue
    rgb=np.asarray(im); neutral=(rgb.min(-1)>=225)&(np.ptp(rgb,axis=-1)<=18); edges=np.concatenate([neutral[0],neutral[-1],neutral[:,0],neutral[:,-1]])
    if edges.mean()<.90:continue
    seed=np.zeros_like(neutral);seed[0]=neutral[0];seed[-1]=neutral[-1];seed[:,0]=neutral[:,0];seed[:,-1]=neutral[:,-1]; fg=~binary_propagation(seed,mask=neutral)
    if not .05<=fg.mean()<=.75:continue
    y,x=np.nonzero(fg); w,h=im.size; p=round(.05*max(w,h)); box=(max(0,x.min()-p),max(0,y.min()-p),min(w,x.max()+p+1),min(h,y.max()+p+1));
    if (box[2]-box[0])*(box[3]-box[1])>.88*w*h:continue
    batches.append(tf(im.crop(box)));indices.append(i)
cts={str(q):Counter() for q in [.6,.7,.8,.9,.95]}; by={}
with torch.inference_mode():
 for start in range(0,len(batches),32):
    x,y=model(torch.stack(batches[start:start+32])); tc=softmax(x.numpy(),t['type']['temperature']); cc=softmax(y.numpy(),t['colour']['temperature']);
    for j,i in enumerate(indices[start:start+32]):
     ci=int(cc[j].argmax()); ti=int(tc[j].argmax());
     if ti!=tp[i].argmax() or tc[j].max()<.9 or ci!=cp[i].argmax():continue
     for q in [.6,.7,.8,.9,.95]:
      if cc[j].max()<q:continue
      d=cts[str(q)];d['hints']+=1
      if 0<=a['colour_y'][i]<13:
       d['eligible']+=1;d['correct']+=int(ci==a['colour_y'][i])
print(json.dumps({'candidate_crops':len(indices),'same_color_and_category':cts},indent=2))
