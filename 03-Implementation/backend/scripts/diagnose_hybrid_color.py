"""Validation-only diagnostic; not independent test or calibrated fusion."""
import sys, csv, json, hashlib, io, zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from PIL import Image
from m3_cv.metrics import softmax
from m3_cv.quality import quality_report,load_quality_config
from app.services.hybrid_color_hint import hybrid_hint
from collections import Counter
root=Path(__file__).resolve().parents[1]
a=np.load(root/'cv_artifacts/val_logits.npz',allow_pickle=True)
t=json.loads((root/'cv_artifacts/thresholds.json').read_text()); tp=softmax(a['type_logits'],t['type']['temperature']); cp=softmax(a['colour_logits'],t['colour']['temperature'])
assert hashlib.sha256((root/'cv_artifacts/val_logits.npz').read_bytes()).hexdigest()==t['val_logits_sha256']
manifest={r['product_id']:r for r in csv.DictReader((root/'clean/clean_image_manifest.csv').open(encoding='utf-8-sig')) if r['split']=='val'}
assert set(map(str,a['ids']))==set(manifest)
c=Counter(); by={}; examples=[]; cfg=load_quality_config(str(root/'cv_artifacts/quality_config.json'))
with zipfile.ZipFile(sys.argv[1]) as z:
 for i,pid in enumerate(a['ids']):
    m=manifest[str(pid)]; b=z.read(m['archive_member']); assert hashlib.sha256(b).hexdigest()==m['sha256']; c['verified']+=1
    if cp[i].max()>=t['colour']['threshold']:continue
    c['low_color_confidence']+=1
    im=Image.open(io.BytesIO(b)).convert('RGB'); flags=quality_report(im,cfg)['flags']+['LOW_CONFIDENCE_COLOR']; ti=int(tp[i].argmax()); ci=int(cp[i].argmax()); typ=t['labels']['type'][ti]; col=t['labels']['colour'][ci]
    hint=hybrid_hint(im,dict(predicted_type=typ,type_confidence=float(tp[i].max()),predicted_color='UNDETERMINED',image_flags=flags,extras={'raw_color':col}))
    if hint:
      c['hints']+=1; examples.append(dict(id=str(pid),category=typ,hint=hint,catalog_label=int(a['colour_y'][i]))); d=by.setdefault(typ,Counter()); d['hints']+=1
      if 0<=a['colour_y'][i]<13:
       c['eligible_hints']+=1;d['eligible']+=1
       if ci==a['colour_y'][i]:c['correct_hints']+=1;d['correct']+=1
print(json.dumps(dict(counts=dict(c),by_category=by,examples=examples,interpretation='validation diagnostic using frozen logits and catalog labels, not independent visual truth; no automated promotion'),indent=2))
