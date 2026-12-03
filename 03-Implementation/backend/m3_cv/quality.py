"""Image-quality checks (resolution / blur / brightness). numpy + PIL only.

Notes specific to this dataset: images are small (~60x80) on near-white backgrounds, so
brightness is measured on FOREGROUND pixels only and blur is measured after resizing to a
fixed height; blur thresholds should be fitted on the train split (`fit_quality_thresholds`).
"""
from __future__ import annotations

import json
from typing import Dict, List, Tuple

import numpy as np
from PIL import Image, ImageFilter

from .config import (DEFAULT_QUALITY, FLAG_BLUR, FLAG_BRIGHT, FLAG_DARK, FLAG_LOW_RES)


def foreground_mask(rgb: np.ndarray, bg_thresh: int = 240) -> np.ndarray:
    """True where a pixel is NOT near-white background."""
    return ~(rgb >= bg_thresh).all(axis=-1)


def _grey(img: Image.Image) -> np.ndarray:
    return np.asarray(img.convert("L"), dtype=np.float32)


def blur_score(img: Image.Image, height: int = 128) -> float:
    """Variance of the Laplacian after resizing to a fixed height (higher = sharper)."""
    w, h = img.size
    new_w = max(8, int(round(w * height / max(h, 1))))
    g = _grey(img.resize((new_w, height), Image.BILINEAR))
    # 4-neighbour Laplacian without cv2
    lap = (-4 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:])
    return float(lap.var())


def brightness_stats(img: Image.Image) -> Tuple[float, float]:
    """(mean luminance of foreground pixels, foreground fraction)."""
    rgb = np.asarray(img.convert("RGB"), dtype=np.uint8)
    mask = foreground_mask(rgb)
    frac = float(mask.mean())
    if mask.sum() < 5:
        return 255.0, frac
    lum = (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2])[mask]
    return float(lum.mean()), frac


def quality_report(img: Image.Image, cfg: Dict | None = None) -> Dict:
    cfg = {**DEFAULT_QUALITY, **(cfg or {})}
    w, h = img.size
    fg_mean, fg_frac = brightness_stats(img)
    b = blur_score(img)
    flags: List[str] = []
    if min(w, h) < cfg["min_side_px"]:
        flags.append(FLAG_LOW_RES)
    if b < cfg["blur_var_min"]:
        flags.append(FLAG_BLUR)
    if fg_frac > 0.005 and fg_mean < cfg["dark_mean_max"]:
        flags.append(FLAG_DARK)
    if fg_frac >= cfg["bright_min_fg_frac"] and fg_mean > cfg["bright_mean_min"]:
        flags.append(FLAG_BRIGHT)
    return {"width": w, "height": h, "blur_var": round(b, 3), "fg_mean": round(fg_mean, 2),
            "fg_frac": round(fg_frac, 4), "flags": flags}


def fit_quality_thresholds(paths: List[str], blur_percentile: float = 2.0, max_n: int = 3000,
                           seed: int = 42) -> Dict:
    """Fit data-driven blur / size thresholds on TRAIN images only and return a config dict."""
    rng = np.random.default_rng(seed)
    paths = list(paths)
    if len(paths) > max_n:
        paths = list(rng.choice(paths, size=max_n, replace=False))
    blur, sides, fgm = [], [], []
    for p in paths:
        try:
            im = Image.open(p).convert("RGB")
        except Exception:
            continue
        blur.append(blur_score(im))
        sides.append(min(im.size))
        m, f = brightness_stats(im)
        if f > 0.02:
            fgm.append(m)
    cfg = dict(DEFAULT_QUALITY)
    if blur:
        cfg["blur_var_min"] = float(np.percentile(blur, blur_percentile))
        cfg["min_side_px"] = int(max(16, np.percentile(sides, 0.5)))
    cfg["fit"] = {"n_images": len(blur), "blur_percentile": blur_percentile,
                  "blur_median": float(np.median(blur)) if blur else None,
                  "fg_mean_p1": float(np.percentile(fgm, 1)) if fgm else None,
                  "fg_mean_p99": float(np.percentile(fgm, 99)) if fgm else None}
    return cfg


def save_quality_config(cfg: Dict, path: str) -> None:
    with open(path, "w") as f:
        json.dump(cfg, f, indent=2)


def load_quality_config(path: str | None) -> Dict:
    if path:
        try:
            with open(path) as f:
                return {**DEFAULT_QUALITY, **json.load(f)}
        except FileNotFoundError:
            pass
    return dict(DEFAULT_QUALITY)
