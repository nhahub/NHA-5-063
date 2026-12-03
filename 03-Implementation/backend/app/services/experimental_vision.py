"""Opt-in, image-only advisory evidence. Never mutates accepted predictions or policy."""
import logging
import os
from functools import lru_cache
from threading import Lock
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from time import perf_counter

import numpy as np
from PIL import Image, ImageOps
from m3_cv.config import COLOUR_FAMILIES, CLIP_COLOUR_PROMPT, CLIP_COLOUR_WORDS
from m3_cv.metrics import softmax

log = logging.getLogger(__name__)
# One in-flight operation per model; timed-out work is never queued again.
class _Lane:
    def __init__(self, name):
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix=name)
        self.lock = Lock()
        self.active = None

    def submit(self, fn):
        with self.lock:
            if self.active is not None and not self.active.done():
                return None
            self.active = self.pool.submit(fn)
            return self.active

    def run(self, fn, budget, name):
        start = perf_counter()
        future = self.submit(fn)
        try:
            if future is None:
                raise TimeoutError('reader busy')
            return future.result(timeout=budget)
        finally:
            log.info('Experimental %s elapsed_ms=%.1f', name, (perf_counter()-start)*1000)

_tta_lane = _Lane('vision-tta')
_clip_lane = _Lane('vision-clip')
TTA_BUDGET = 2.0
CLIP_BUDGET = 4.0


def warm_clip():
    """Best-effort preloading, outside startup and primary provider deadlines."""
    path = os.getenv('SMARTLISTING_CLIP_DIR')
    if os.getenv('SMARTLISTING_EXPERIMENTAL_VISION') != '1' or not path:
        return
    def load():
        start = perf_counter()
        try:
            clip_scores(Image.new('RGB', (224, 224)), path)
            log.info('Experimental CLIP warm-up complete elapsed_ms=%.1f', (perf_counter()-start)*1000)
        except Exception:
            log.exception('Experimental CLIP warm-up failed; primary reader unaffected')
    _clip_lane.submit(load)



def eligible(raw, comparison_threshold=.70):
    flags = set(raw.get('image_flags') or [])
    if raw.get('predicted_type') not in {'apparel', 'footwear', 'accessories', 'personal care', 'other'}:
        return False
    if raw.get('predicted_color') == 'UNDETERMINED':
        return flags == {'LOW_CONFIDENCE_COLOR'}
    if flags or raw.get('predicted_color') not in COLOUR_FAMILIES:
        return False
    try:
        score = float(raw.get('color_confidence'))
    except (TypeError, ValueError):
        return False
    return 0 <= score < comparison_threshold


def score_flags(prefix, scores, count=3):
    p = np.asarray(scores, dtype=float)
    if p.shape != (len(COLOUR_FAMILIES),) or not np.isfinite(p).all() or (p < 0).any() or (p > 1).any() or not np.isclose(p.sum(), 1, atol=1e-4):
        raise ValueError('Invalid color score vector')
    return [f'IMAGE_EXPERIMENTAL_{prefix}_{rank}_{COLOUR_FAMILIES[i].upper()}_{round(p[i]*10000):05d}'
            for rank, i in enumerate(np.argsort(-p, kind='stable')[:count], 1)]


def views(image):
    """Only color-preserving transforms. No hue, saturation or brightness jitter."""
    rgb = image.convert('RGB')
    return [rgb, ImageOps.mirror(rgb)]


# Weights selected on a hash-grouped subset of historical validation, only
# for low-confidence CNN colors. These scores are NOT calibrated probabilities.
FUSION_WEIGHTS = {'accessories': .3, 'apparel': .4, 'footwear': .2, 'personal care': .5}


def tta_components(inference, image):
    logits = np.stack([inference.model_fn(im)[1] for im in views(image)])
    probs = softmax(logits, inference.thr['colour']['temperature'])
    return probs[0], probs.mean(axis=0)


def tta_scores(inference, image):
    return tta_components(inference, image)[1]


def fused_candidate(primary, clip, category):
    w = FUSION_WEIGHTS.get(category)
    if w is None:
        return []
    # Validate both distributions independently; never use the seller's claim.
    score_flags('CNN', primary)
    score_flags('CLIP', clip)
    return score_flags('FUSION', (1-w)*np.asarray(primary)+w*np.asarray(clip), count=1)


@lru_cache(maxsize=1)
def _load_clip(path):
    import torch
    from transformers import CLIPModel, CLIPProcessor
    model = CLIPModel.from_pretrained(path, local_files_only=True, use_safetensors=True).eval().to('cpu')
    processor = CLIPProcessor.from_pretrained(path, local_files_only=True)
    prompts = [CLIP_COLOUR_PROMPT.format(CLIP_COLOUR_WORDS[c]) for c in COLOUR_FAMILIES]
    with torch.inference_mode():
        features = model.get_text_features(**processor(text=prompts, padding=True, return_tensors='pt'))
        text = torch.nn.functional.normalize(features.float(), dim=-1)
    return model, processor, text


def clip_scores(image, path):
    import torch
    model, proc, text = _load_clip(path)
    with torch.inference_mode():
        f = model.get_image_features(**proc(images=image, return_tensors='pt'))
        f = torch.nn.functional.normalize(f.float(), dim=-1)
        return torch.softmax(model.logit_scale.exp() * f @ text.T, dim=-1)[0].cpu().numpy()


def diagnostics(inference, path, raw, comparison_threshold=.70):
    if os.getenv('SMARTLISTING_EXPERIMENTAL_VISION') != '1' or not eligible(raw, comparison_threshold):
        return []
    flags = []
    primary = None
    try:
        with Image.open(path) as im:
            image = im.convert('RGB')
        try:
            primary, tta = _tta_lane.run(lambda: tta_components(inference, image), TTA_BUDGET, 'TTA')
            flags.extend(score_flags('TTA', tta))
        except Exception:
            log.exception('Experimental TTA unavailable')
            flags.append('IMAGE_EXPERIMENTAL_TTA_UNAVAILABLE')
        clip_path = os.getenv('SMARTLISTING_CLIP_DIR')
        if clip_path:
            try:
                clip = _clip_lane.run(lambda: clip_scores(image, clip_path), CLIP_BUDGET, 'CLIP')
                flags.extend(score_flags('CLIP', clip))
                if primary is not None and float(np.max(primary)) < comparison_threshold:
                    flags.extend(fused_candidate(primary, clip, raw.get('predicted_type')))
                if COLOUR_FAMILIES[int(clip.argmax())] == raw.get('extras', {}).get('raw_color'):
                    flags.append('IMAGE_EXPERIMENTAL_CLIP_CNN_AGREE')
            except Exception:
                log.exception('Experimental CLIP unavailable')
                flags.append('IMAGE_EXPERIMENTAL_CLIP_UNAVAILABLE')
        else:
            flags.append('IMAGE_EXPERIMENTAL_CLIP_NOT_CONFIGURED')
    except Exception:
        log.exception('Experimental image diagnostics unavailable')
        return ['IMAGE_EXPERIMENTAL_VISION_UNAVAILABLE']
    return flags
