"""Read-only reproduction: verify clean test bytes and reproduce already-frozen M3 metrics.
No training, threshold search, or modification of M3's original evaluation record.
"""
import argparse, csv, hashlib, io, json, zipfile, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--test-zip',type=Path,required=True);p.add_argument('--output',type=Path,default=ROOT/'evidence/real_integration/cv_reproduction.json');a=p.parse_args()
    import numpy as np
    import torch
    from PIL import Image
    from m3_cv.config import MASTER_5,COLOUR_FAMILIES
    from m3_cv.torch_utils import load_model_from_checkpoint,eval_transform
    from m3_cv.evaluate import evaluate_arrays
    torch.set_num_threads(4)
    art=ROOT/'cv_artifacts'; thr=json.loads((art/'thresholds.json').read_text()); record=json.loads((art/'test_eval_record.json').read_text())
    def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    assert sha(art/'best.pt')==thr['weights_sha256']==record['weights_sha256']
    assert sha(ROOT/'clean/test.csv')==record['test_csv_sha256']
    assert thr['version']==record['thresholds_version'] and thr['fitted_on']=='validation only'
    assert thr['labels']=={'type':MASTER_5,'colour':COLOUR_FAMILIES}
    def read(p):
        with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
    rows=read(ROOT/'clean/test.csv'); refs={r['product_id']:r for r in read(ROOT/'clean/clean_image_manifest.csv') if r['split']=='test'}
    assert len(rows)==len(refs)==6460 and {r['id'] for r in rows}==set(refs)
    model,meta=load_model_from_checkpoint(str(art/'best.pt'),torch.device('cpu')); tf=eval_transform(meta['img_size']); tl=[];cl=[]
    with zipfile.ZipFile(a.test_zip) as z, torch.inference_mode():
        for start in range(0,len(rows),64):
            images=[]
            for r in rows[start:start+64]:
                ref=refs[r['id']]; data=z.read(ref['archive_member']);assert hashlib.sha256(data).hexdigest()==ref['sha256'],r['id']
                with Image.open(io.BytesIO(data)) as im:images.append(tf(im.convert('RGB')))
            t,c=model(torch.stack(images));tl.append(t.numpy());cl.append(c.numpy())
    result=evaluate_arrays(np.array([r['id'] for r in rows]),np.array([MASTER_5.index(r['master_5']) for r in rows]),np.array([COLOUR_FAMILIES.index(r['colour_family']) if r['colour_family'] in COLOUR_FAMILIES else -1 for r in rows]),np.concatenate(tl),np.concatenate(cl),thr)
    original=read(ROOT/'evidence/m3_cv/predictions.csv'); old={r['id']:r for r in original}; new=result['predictions'].to_dict('records');assert set(old)=={r['id'] for r in new}
    comparisons={k:sum(str(r[k])!=old[r['id']][k] for r in new) for k in ('true_type','true_colour','pred_type_raw','pred_colour_raw','pred_type','pred_colour')}
    max_delta={k:max(abs(float(r[k])-float(old[r['id']][k])) for r in new) for k in ('type_conf','colour_conf')}
    out={'status':'FROZEN_REPRODUCTION_NOT_INDEPENDENT_HUMAN_QA','images_sha256_verified':len(rows),'weights_sha256':sha(art/'best.pt'),'test_csv_sha256':sha(ROOT/'clean/test.csv'),'threshold_version':thr['version'],'device':'CPU','torch_version':torch.__version__,'label_or_prediction_differences':comparisons,'max_confidence_delta':max_delta,'metrics':result['metrics']}
    a.output.parent.mkdir(exist_ok=True,parents=True);a.output.write_text(json.dumps(out,indent=2),encoding='utf-8');result['predictions'].to_csv(a.output.with_name('cv_reproduction_predictions.csv'),index=False)
    print(json.dumps({k:v for k,v in out.items() if k!='metrics'},indent=2)); print('type accuracy',result['metrics']['type']['closed_set']['accuracy'],'colour accuracy',result['metrics']['colour']['closed_set']['accuracy']);return 0
if __name__=='__main__':raise SystemExit(main())
