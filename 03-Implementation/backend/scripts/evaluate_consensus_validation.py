"""Validation-only consensus diagnostic at the actual comparison threshold (.70).
Fresh frozen CNN original/flip predictions, saved M3 CLIP predictions, catalog labels.
No test split, no weight fitting, no automatic promotion of advisory candidates.
"""
import argparse, csv, hashlib, io, json, sys, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
from PIL import Image, ImageOps
from m3_cv.config import COLOUR_FAMILIES, MASTER_5
from m3_cv.metrics import softmax
from m3_cv.quality import quality_report
from m3_cv.torch_utils import eval_transform, load_model_from_checkpoint
from app.services.experimental_vision import eligible


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--images-zip', type=Path, required=True)
    parser.add_argument('--out', type=Path, default=ROOT/'evidence/consensus_scope/validation.json')
    parser.add_argument('--batch-size', type=int, default=24)
    args = parser.parse_args()
    import torch
    torch.set_num_threads(min(4, torch.get_num_threads()))
    a = ROOT/'cv_artifacts'; thr = json.loads((a/'thresholds.json').read_text())
    assert hashlib.sha256((a/'best.pt').read_bytes()).hexdigest() == thr['weights_sha256']
    assert thr['labels'] == {'type': MASTER_5, 'colour': COLOUR_FAMILIES}
    quality_cfg = json.loads((a/'quality_config.json').read_text())
    # The supplied NPZ IDs may be stored as object strings; these are trusted local artifacts.
    v = np.load(a/'val_logits.npz', allow_pickle=True); c = np.load(a/'clip_val.npz', allow_pickle=True)
    ids = v['ids'].astype(str); y = v['colour_y']
    assert len(set(ids)) == len(ids) and np.array_equal(ids, c['ids'].astype(str)) and np.array_equal(y,c['colour_y'])
    with (ROOT/'clean/val.csv').open(encoding='utf-8-sig',newline='') as f:
        labels = {row['id']:row['colour_family'] for row in csv.DictReader(f)}
    assert set(ids) == set(labels)
    assert all(int(label)==(COLOUR_FAMILIES.index(labels[i]) if labels[i] in COLOUR_FAMILIES else -1) for i,label in zip(ids,y))
    p = softmax(v['colour_logits'],thr['colour']['temperature']); q=c['colour_probs']
    assert q.shape==p.shape and np.isfinite(q).all()
    valid=(y>=0)&(y<len(COLOUR_FAMILIES)); pc=p.max(1); pred=p.argmax(1); base=valid&(pc>=.70)
    uncertain=np.flatnonzero(valid&~base)
    model, meta=load_model_from_checkpoint(str(a/'best.pt'),torch.device('cpu')); transform=eval_transform(meta['img_size'])
    live=np.full_like(p,np.nan); tta=np.full_like(p,np.nan); can_read=np.zeros(len(y),bool)
    with zipfile.ZipFile(args.images_zip) as z:
        paths={}
        for name in z.namelist():
            path=Path(name)
            if path.suffix.lower() in {'.jpg','.jpeg','.png','.webp'}:
                assert path.stem not in paths; paths[path.stem]=name
        assert set(ids)<=set(paths)
        with torch.inference_mode():
            for start in range(0,len(uncertain),args.batch_size):
                batch=uncertain[start:start+args.batch_size]; imgs=[]; quality=[]
                for i in batch:
                    with Image.open(io.BytesIO(z.read(paths[ids[i]]))) as im: rgb=im.convert('RGB')
                    imgs.append(rgb); quality.append(list(quality_report(rgb,quality_cfg)['flags']))
                a,b=model(torch.stack([transform(im) for im in imgs]+[transform(ImageOps.mirror(im)) for im in imgs]))
                t=softmax(a[:len(batch)].numpy(),thr['type']['temperature']); probs=softmax(b.numpy(),thr['colour']['temperature'])
                orig,flip=probs[:len(batch)],probs[len(batch):]; live[batch]=orig; tta[batch]=(orig+flip)/2
                for j,i in enumerate(batch):
                    flags=quality[j]; ti,ci=int(t[j].argmax()),int(orig[j].argmax()); tok=t[j,ti]>=thr['type']['threshold']; cok=orig[j,ci]>=thr['colour']['threshold']
                    if not tok: flags.append('LOW_CONFIDENCE_TYPE')
                    if not cok: flags.append('LOW_CONFIDENCE_COLOR')
                    can_read[i]=eligible(dict(predicted_type=MASTER_5[ti] if tok else 'UNDETERMINED',predicted_color=COLOUR_FAMILIES[ci] if cok else 'UNDETERMINED',color_confidence=float(orig[j,ci]) if cok else None,image_flags=flags),.70)
                if start%(args.batch_size*20)==0: print(f'TTA {start+len(batch)}/{len(uncertain)}',flush=True)
    consistent=np.zeros(len(y),bool); consistent[uncertain]=pred[uncertain]==live[uncertain].argmax(1)
    tp=np.full(len(y),-1,int); tc=np.full(len(y),-1.); tp[uncertain]=tta[uncertain].argmax(1); tc[uncertain]=tta[uncertain].max(1)
    correct=pred==y; qpred,qconf=q.argmax(1),q.max(1); cand=valid&~base&can_read&consistent&(pred==qpred)&(pred==tp)
    def rule(name,mask):
        n=int(mask.sum()); k=int(correct[mask].sum()); total=base|mask
        return dict(rule=name,added=n,added_correct=k,added_accuracy=k/n if n else None,coverage=float(total.sum()/valid.sum()),selective_accuracy=float(correct[total].mean()))
    rows=[rule('three paths agree, runtime-eligible',cand)]
    for t_min,clip_min in [(.5,.8),(.6,.8),(.7,.8),(.5,.9),(.6,.9),(.7,.9),(.5,.95),(.6,.95),(.7,.95),(.7,.97)]:
        rows.append(rule(f'agree, TTA>={t_min:.2f}, CLIP>={clip_min:.2f}',cand&(tc>=t_min)&(qconf>=clip_min)))
    result=dict(split='validation',rows=len(ids),catalog_color_rows=int(valid.sum()),comparison_threshold=.70,baseline=dict(accepted=int(base.sum()),correct=int(correct[base].sum()),coverage=float(base.sum()/valid.sum()),selective_accuracy=float(correct[base].mean())),fresh_original_and_flip_inferred=len(uncertain),runtime_eligible=int(can_read.sum()),saved_vs_live_argmax_agreement=float(consistent[uncertain].mean()),max_saved_vs_live_probability_delta=float(np.max(np.abs(p[uncertain]-live[uncertain]))),rules=rows,source='frozen MobileNet original and mirror; saved aligned CLIP validation predictions (same fixed color prompts); no live CLIP or test tuning',limitations='Catalog labels, not visual gold. CNN and TTA correlated. Baseline does not include quality gates; rescue candidates use runtime eligibility. Rules exploratory, not independently validated; no automatic promotion.')
    args.out.parent.mkdir(parents=True,exist_ok=True); args.out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8'); print(json.dumps(result,indent=2))

if __name__=='__main__': main()
