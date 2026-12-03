"""Optional dominant-colour cross-check (rule-based, no training).

It is a VERIFIER only: it never overrides the CNN colour head. Product images here have
near-white backgrounds, so background pixels are masked before clustering. Accuracy of the
rules is measured on validation (see `evaluate_color_rules`) and must be reported as-is.
"""
from __future__ import annotations

from typing import Optional, Tuple

import numpy as np
from PIL import Image

from .quality import foreground_mask


def rgb_to_hsv_np(rgb: np.ndarray) -> np.ndarray:
    """rgb in [0,1], shape (...,3) -> h in [0,360), s, v in [0,1]."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx, mn = rgb.max(-1), rgb.min(-1)
    d = mx - mn
    h = np.zeros_like(mx)
    nz = d > 1e-8
    rc = nz & (mx == r)
    gc = nz & (mx == g) & ~rc
    bc = nz & ~rc & ~gc
    h[rc] = ((g[rc] - b[rc]) / d[rc]) % 6
    h[gc] = (b[gc] - r[gc]) / d[gc] + 2
    h[bc] = (r[bc] - g[bc]) / d[bc] + 4
    h = h * 60.0
    s = np.where(mx > 1e-8, d / np.maximum(mx, 1e-8), 0.0)
    return np.stack([h, s, mx], axis=-1)


def hsv_to_family(h: float, s: float, v: float) -> str:
    """Map one HSV colour to one of the 13 supervised colour families."""
    if v < 0.20:
        return "black"
    if s < 0.10:
        if v > 0.85:
            return "white"
        return "black" if v < 0.28 else "grey_silver"
    if s < 0.18 and v > 0.80:
        return "white"
    if h < 15 or h >= 345:
        if s < 0.50 and v > 0.75:
            return "pink"
        return "red"
    if h < 40:  # orange hues
        if v < 0.62:
            return "brown"
        if s < 0.38:
            return "beige_nude"
        return "orange"
    if h < 65:  # yellow hues
        if s < 0.30 and v > 0.7:
            return "beige_nude"
        if s > 0.35 and v < 0.85 and h < 55:
            return "gold"
        return "yellow"
    if h < 170:
        return "green"
    if h < 260:
        return "blue"
    if h < 300:
        return "purple"
    if h < 345:
        return "pink" if v > 0.5 else "purple"
    return "red"


def dominant_color_family(img: Image.Image, k: int = 3, seed: int = 42) -> Optional[Tuple[str, float]]:
    """Return (family, share of foreground pixels in the dominant cluster) or None if empty."""
    rgb = np.asarray(img.convert("RGB").resize((64, 64)), dtype=np.uint8)
    mask = foreground_mask(rgb)
    if mask.sum() < 20:  # essentially all background -> white product
        return "white", 1.0
    px = rgb[mask].astype(np.float32) / 255.0
    if len(px) > 2000:
        px = px[np.random.default_rng(seed).choice(len(px), 2000, replace=False)]
    from sklearn.cluster import KMeans
    kk = min(k, len(np.unique(px.round(2), axis=0)))
    if kk <= 1:
        centre, share = px.mean(0), 1.0
    else:
        km = KMeans(n_clusters=kk, n_init=3, random_state=seed).fit(px)
        counts = np.bincount(km.labels_)
        top = int(counts.argmax())
        centre, share = km.cluster_centers_[top], float(counts[top] / counts.sum())
    h, s, v = rgb_to_hsv_np(centre[None, :])[0]
    return hsv_to_family(float(h), float(s), float(v)), share
