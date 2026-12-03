"""Exploratory low-confidence candidate ranking, not independent test evaluation."""
import csv, hashlib, json, sys
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from m3_cv.metrics import softmax
from app.services.experimental_vision import FUSION_WEIGHTS
v=np.load(root/'cv_artifacts/val_logits.npz',allow_pickle=True)
c=np.load(root/'cv_artifacts/clip_val.npz',allow_pickle=True)
t=json.loads((root/'cv_artifacts/thresholds.json').read_text())
ids=v['ids'].astype(str); assert len(set(ids))==len(ids)
assert np.array_equal(ids,c['ids'].astype(str)) and np.array_equal(v['colour_y'],c['colour_y'])
p=softmax(v['colour_logits'],t['colour']['temperature']); q=c['colour_probs']; y=v['colour_y']; cat=v['type_logits'].argmax(1)
h={r['product_id']:r['sha256'] for r in csv.DictReader((root/'evaluation/validation_reference.csv').open())}; assert set(h)==set(ids)
fit=np.array([int(hashlib.sha256(h[i].encode()).hexdigest(),16)%2==0 for i in ids])
valid=(y>=0)&(y<p.shape[1])&(p.max(1)<.7)
f=p.copy(); weights={}
for i,n in enumerate(t['labels']['type']):
    m=fit&valid&(cat==i)
    w=max([j/10 for j in range(11)], key=lambda w:((p[m]*(1-w)+q[m]*w).argmax(1)==y[m]).mean()) if m.sum()>=100 else 0.
    assert w==FUSION_WEIGHTS.get(n,0.)
    weights[n]=w; f[cat==i]=p[cat==i]*(1-w)+q[cat==i]*w

def stats(m):
    return {'n':int(m.sum()),**{k:{'correct':int((a.argmax(1)[m]==y[m]).sum()),'accuracy':float((a.argmax(1)[m]==y[m]).mean())} for k,a in [('cnn',p),('clip',q),('fusion',f)]}}
report={'scope':'Low-confidence CNN candidates on historical validation; image-only; no test data used.','weights':weights,'selection':stats(fit&valid),'comparison':stats(~fit&valid),'limitations':'Not independent validation: CNN calibration previously used full validation. No live quality gates or TTA comparison; no comparison to existing majority vote. Fused scores not calibrated. No change to confirmed findings or mismatch policy.'}
print(json.dumps(report,indent=2))
