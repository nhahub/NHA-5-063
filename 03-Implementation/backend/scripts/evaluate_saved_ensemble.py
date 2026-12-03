"""Validation-only ablation of supplied historical predictions. No test tuning.
Reported metrics ignore image quality flags and exclude unknown/multi catalog labels.
"""
import argparse,json
from pathlib import Path
import numpy as np
from sklearn.metrics import f1_score
import sys
root=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(root))
from m3_cv.metrics import softmax, ece

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--out',default=str(root/'evidence/experimental_vision/validation_ablation.json')); args=parser.parse_args()
    artifacts=root/'cv_artifacts'
    v=np.load(artifacts/'val_logits.npz',allow_pickle=True); c=np.load(artifacts/'clip_val.npz',allow_pickle=True)
    assert len(set(v['ids'].astype(str)))==len(v['ids'])
    assert np.array_equal(v['ids'].astype(str),c['ids'].astype(str))
    assert np.array_equal(v['colour_y'],c['colour_y'])
    t=json.loads((artifacts/'thresholds.json').read_text())
    p=softmax(v['colour_logits'],t['colour']['temperature']); q=c['colour_probs']; y=v['colour_y']; valid=(y>=0)&(y<p.shape[1]); p,q,y=p[valid],q[valid],y[valid]
    def stats(probs, cutoff=.6):
        pred=probs.argmax(1); accept=probs.max(1)>=cutoff; correct=pred==y
        return dict(accuracy=float(correct.mean()),macro_f1=float(f1_score(y,pred,labels=list(range(p.shape[1])),average='macro',zero_division=0)),coverage=float(accept.mean()),selective_accuracy=float(correct[accept].mean()) if accept.any() else None,ece=float(ece(probs,y)))
    base=p.max(1)>=t['colour']['threshold']; correct=p.argmax(1)==y
    fallbacks=[]
    for threshold in (.6,.7,.8,.9,.95):
        rescue=(~base)&(q.max(1)>=threshold)&(p.argmax(1)==q.argmax(1)); accepted=base|rescue
        fallbacks.append(dict(clip_score_threshold=threshold,added=int(rescue.sum()),added_correct=int(correct[rescue].sum()),added_accuracy=float(correct[rescue].mean()) if rescue.any() else None,coverage=float(accepted.mean()),selective_accuracy=float(correct[accepted].mean())))
    report=dict(split='validation',rows=len(v['ids']),eligible=len(y),source='existing aligned M3 predictions; no live CLIP inference',limitations='No quality flags, catalog labels not visual gold, diagnostic scores not production approval',baseline=stats(p,t['colour']['threshold']),clip=stats(q),equal_weight_fusion=stats((p+q)/2),agreement_fallbacks=fallbacks)
    out=Path(args.out);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
if __name__=='__main__':main()
