"""Validation-only diagnostic of the fixed runtime darkness rule (not quality ground truth).

Read only the clean validation IDs and verify their manifest digests. The original
M3 flags and frozen predictions are not changed. No tuning or test-set access.
"""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from pathlib import Path
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from PIL import Image
from app.providers.real_cv import M3CVProvider
from app.services.dark_product_quality import dark_product_recheck, refine_dark_flag, RECHECK_FLAG
from m3_cv.quality import load_quality_config, quality_report


def run(archive):
    with (ROOT / 'clean/val.csv').open(encoding='utf-8-sig', newline='') as f:
        rows = {r['id']: r for r in csv.DictReader(f)}
    with (ROOT / 'clean/clean_image_manifest.csv').open(encoding='utf-8-sig', newline='') as f:
        manifest = {r['product_id']: r for r in csv.DictReader(f) if r['split'] == 'val'}
    assert len(rows) == len(manifest) == 6467 and rows.keys() == manifest.keys()
    cfg = load_quality_config(str(ROOT/'cv_artifacts/quality_config.json'))
    counts = Counter(); original_dark_by_category = Counter(); cleared_by_category = Counter(); cleared_by_source_color = Counter(); candidates = []
    with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory() as d:
        # Only instantiate the actual model for candidates; no changes to any weights/config.
        cv = None
        for pid, row in rows.items():
            info = manifest[pid]
            data = z.read(info['archive_member'])
            if hashlib.sha256(data).hexdigest() != info['sha256']:
                raise ValueError(f'validation image hash mismatch: {pid}')
            counts['verified_images'] += 1
            with Image.open(io.BytesIO(data)) as im:
                original = quality_report(im, cfg)['flags']
                if 'TOO_DARK' not in original:
                    continue
                counts['original_too_dark'] += 1
                original_dark_by_category[row['master_5']] += 1
                if set(original) != {'TOO_DARK'}:
                    counts['other_quality_flags_retained'] += 1
                    continue
                if not dark_product_recheck(im):
                    counts['geometric_detail_gate_failed'] += 1
                    continue
            counts['image_gate_passed'] += 1
            if cv is None:
                cv = M3CVProvider(artifacts_dir=ROOT/'cv_artifacts',image_root=d)
            raw = cv.inference.predict(data,listing_id=pid)
            p = Path(d)/'candidate.jpg'; p.write_bytes(data)
            flags = refine_dark_flag(p, cv._flags(raw['image_flags']),raw['predicted_color'],raw['color_confidence'])
            cleared = RECHECK_FLAG in flags
            counts['dark_flag_rechecked' if cleared else 'color_confidence_or_other_gate_failed'] += 1
            if cleared:
                cleared_by_category[row['master_5']] += 1
                cleared_by_source_color[row['colour_family']] += 1
            candidates.append({'product_id':pid,'source_master_5':row['master_5'],'source_color':row['colour_family'],'cv_type':raw['predicted_type'],'cv_color':raw['predicted_color'],'cv_color_confidence':raw['color_confidence'],'original_flags':original,'runtime_flags':flags,'dark_flag_cleared':cleared})
    counts['dark_flag_retained'] = counts['original_too_dark']-counts['dark_flag_rechecked']
    return {'scope':'Frozen clean validation split only; fixed rule diagnostic; source labels are not image-exposure ground truth. Not a new accuracy metric or independent evaluation.', 'counts':dict(counts), 'original_dark_by_category':dict(original_dark_by_category), 'cleared_by_category':dict(cleared_by_category),'cleared_by_source_color':dict(cleared_by_source_color),'candidates':candidates}


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--val-zip',type=Path,required=True);p.add_argument('--output',type=Path);a=p.parse_args()
    r=run(a.val_zip)
    if a.output:a.output.write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in r.items() if k!='candidates'},indent=2))
