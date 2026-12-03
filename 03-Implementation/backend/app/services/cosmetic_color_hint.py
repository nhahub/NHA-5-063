"""Conservative, advisory-only chromatic ROI for upright cosmetics on white backgrounds.
Never promotes an unknown CNN prediction or uses seller text. Pink/red cues only.
The heuristic is not calibrated, and cannot establish that a colored region is product rather than packaging.
"""
from PIL import Image, ImageOps
import numpy as np
from scipy.ndimage import label, find_objects

PREFIX = 'IMAGE_COSMETIC_COLOR_HINT_'

def cosmetic_hint(image_path, raw):
    if (raw.get('predicted_type') != 'personal care' or (raw.get('type_confidence') or 0) < .90
            or raw.get('predicted_color') != 'UNDETERMINED'
            or set(raw.get('image_flags') or []) != {'LOW_CONFIDENCE_COLOR'}):
        return None
    candidate = (raw.get('extras') or {}).get('raw_color')
    if candidate not in {'pink','red'}:
        return None
    try:
        with Image.open(image_path) as source:
            im = ImageOps.exif_transpose(source).convert('RGB')
            if min(im.size) < 60:
                return None
            im.thumbnail((384,384))
            a = np.asarray(im, dtype=np.float32)/255
    except (OSError, ValueError):
        return None
    h,w = a.shape[:2]
    r,g,b = a.transpose(2,0,1)
    white = (a.min(-1) >= .90) & (a.max(-1)-a.min(-1) <= .06)
    k = max(2, round(min(h,w)*.02))
    if white.mean() < .40 or sum(e.mean() >= .80 for e in (white[:k],white[-k:],white[:,:k],white[:,-k:])) < 3:
        return None
    # Warm chromatic region, excluding neutral packaging and white background.
    chroma = (r-g > .10) & (r-b > .07) & (r > .40)
    labs,n = label(chroma)
    counts = np.bincount(labs.ravel()); counts[0] = 0
    if not n:
        return None
    idx = int(counts.argmax()); area = int(counts[idx])
    if area < max(60,.012*h*w) or area > .25*h*w or area < .85*chroma.sum():
        return None
    ys,xs = find_objects(labs)[idx-1]
    rh,rw = ys.stop-ys.start,xs.stop-xs.start
    if ys.start > .30*h or ys.stop > .60*h or not (1.15 <= rh/max(rw,1) <= 5) or area < .55*rh*rw:
        return None
    # Look for a neutral dark tube directly underneath the chromatic tip.
    bottom = a[ys.stop:min(h,ys.stop+max(rh,round(.18*h))),xs.start:xs.stop]
    if bottom.size == 0 or ((bottom.max(-1)<.45)&(bottom.max(-1)-bottom.min(-1)<.12)).mean() < .35:
        return None
    rr,gg,bb = np.median(a[labs==idx],axis=0)
    sat = (max(rr,gg,bb)-min(rr,gg,bb))/max(rr,1e-6)
    # Deliberately leave boundary shades unresolved.
    shade = 'pink' if rr >= .72 and .17 <= sat <= .54 and bb >= .35 else 'red' if rr >= .48 and sat >= .68 else None
    return shade if shade == candidate else None
