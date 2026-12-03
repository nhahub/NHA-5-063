"""Conservative runtime second opinion for M3's foreground-only TOO_DARK flag.

Does not change weights, predictions, frozen thresholds, or M3 source. This is a
new engineering heuristic, not a calibrated exposure classifier. Only a clear
black product on a bright studio-like background with non-clipped interior
contrast qualifies. All other quality flags are preserved.
"""
from PIL import Image, ImageFilter, ImageOps
import numpy as np
from ..config import IMAGE_QUALITY_FLAGS

RECHECK_FLAG = 'IMAGE_DARK_FOREGROUND_RECHECK_PASSED'


def dark_product_recheck(image: Image.Image) -> bool:
    im = ImageOps.exif_transpose(image).convert('RGB')
    if min(im.size) < 60:
        return False
    im.thumbnail((512, 512), Image.Resampling.LANCZOS)
    rgb = np.asarray(im)
    grey = np.asarray(im.convert('L'))
    white = (rgb >= 230).all(axis=-1) & ((rgb.max(axis=-1).astype(int) - rgb.min(axis=-1)) <= 20)
    fg = ~(rgb >= 240).all(axis=-1)
    if white.mean() < .20 or fg.mean() < .10:
        return False
    # Require a bright background reaching at least three edges, not just a bright patch.
    k = max(2, round(min(im.size) * .02))
    edges = [white[:k], white[-k:], white[:, :k], white[:, -k:]]
    if sum(e.mean() >= .75 for e in edges) < 3:
        return False
    # Erode foreground to avoid mistaking silhouette edges for interior detail.
    core = np.asarray(Image.fromarray(fg.astype('uint8') * 255).filter(ImageFilter.MinFilter(5))) > 0
    vals = grey[core]
    if len(vals) < 100:
        return False
    q10, q90 = np.percentile(vals, [10, 90])
    return bool(q10 >= 8 and q90 - q10 >= 8 and (vals <= 5).mean() <= .05)


def refine_dark_flag(image_path, flags, predicted_color, color_confidence):
    """Never suppress blur, resolution, unreadability, or any other flag."""
    flags = set(flags)
    if ('IMAGE_LOW_BRIGHTNESS' not in flags or predicted_color != 'black'
            or color_confidence is None or color_confidence < .90
            or flags & (IMAGE_QUALITY_FLAGS - {'IMAGE_LOW_BRIGHTNESS'})):
        return sorted(flags)
    try:
        with Image.open(image_path) as image:
            if dark_product_recheck(image):
                flags.remove('IMAGE_LOW_BRIGHTNESS')
                flags.add(RECHECK_FLAG)
    except (OSError, ValueError):
        pass  # fail closed: keep original dark flag
    return sorted(flags)
