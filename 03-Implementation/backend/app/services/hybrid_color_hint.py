"""Advisory color evidence for low-confidence catalog photos; never changes CNN output.
Only neutral-background, single-dominant-color photos are eligible. Cosmetics use
separate ROI logic because packaging may dominate. No seller text is accepted.
"""
from PIL import Image, ImageOps
import numpy as np
from scipy.ndimage import binary_propagation, binary_erosion
from m3_cv.color import rgb_to_hsv_np, hsv_to_family

PREFIX = 'IMAGE_HYBRID_COLOR_HINT_'
TENTATIVE_PREFIX = 'IMAGE_TENTATIVE_COLOR_'

def tentative_flag(raw):
    """Expose the rejected model top-1 separately from confirmed evidence."""
    if raw.get('predicted_color') != 'UNDETERMINED' or 'LOW_CONFIDENCE_COLOR' not in (raw.get('image_flags') or []):
        return None
    if set(raw.get('image_flags') or []) - {'LOW_CONFIDENCE_COLOR'}:
        return None
    candidate=(raw.get('extras') or {}).get('raw_color')
    if candidate not in {'black','white','grey_silver','blue','brown','beige_nude','red','pink','purple','green','yellow','orange','gold'}:
        return None
    try:
        score=float(raw.get('color_confidence'))
    except (ValueError,TypeError):
        return None
    if not 0 <= score <= 1:
        return None
    return f'{TENTATIVE_PREFIX}{candidate.upper()}_{round(score*10000):05d}'



def hybrid_hint(image, raw):
    if (raw.get('predicted_type') not in {'apparel','footwear','accessories','other'}
        or (raw.get('type_confidence') or 0) < .90
        or raw.get('predicted_color') != 'UNDETERMINED'
        or set(raw.get('image_flags') or []) != {'LOW_CONFIDENCE_COLOR'}):
        return None
    candidate = (raw.get('extras') or {}).get('raw_color')
    if candidate not in {'black','white','grey_silver','blue','brown','beige_nude','red','pink','purple','green','yellow','orange','gold'}:
        return None
    try:
        if isinstance(image, Image.Image):
            im = ImageOps.exif_transpose(image).convert("RGB")
        else:
            with Image.open(image) as source:
                im = ImageOps.exif_transpose(source).convert("RGB")
        if min(im.size)<40: return None
        im.thumbnail((192,192))
        a=np.asarray(im,dtype=np.float32)/255
    except (OSError,ValueError):
        return None
    neutral=(a.min(-1)>=.87)&(np.ptp(a,axis=-1)<=.07)
    edges=np.concatenate([neutral[0],neutral[-1],neutral[:,0],neutral[:,-1]])
    if edges.mean()<.90: return None
    seed=np.zeros_like(neutral); seed[0]=neutral[0];seed[-1]=neutral[-1];seed[:,0]=neutral[:,0];seed[:,-1]=neutral[:,-1]
    bg=binary_propagation(seed,mask=neutral)
    fg=~bg
    if not .08<=fg.mean()<=.65: return None
    core=binary_erosion(fg,iterations=1)
    px=a[core]
    if len(px)<80: return None
    # Exclude boundary shadows by requiring agreement on two independent summaries.
    hsv=rgb_to_hsv_np(px)
    families=np.array([hsv_to_family(float(h),float(s),float(v)) for h,s,v in hsv])
    share=float((families==candidate).mean())
    if share<.85: return None
    h,s,v=rgb_to_hsv_np(np.median(px,axis=0)[None,:])[0]
    if hsv_to_family(float(h),float(s),float(v))!=candidate: return None
    return candidate
