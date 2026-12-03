"""Versioned inference loader -> VisualEvidence (the M3 -> M4 / M1 contract).

    from m3_cv.cv_infer import CVInference, MockCV
    cv = CVInference.from_artifacts("artifacts")          # real model (needs torch)
    ev = cv.predict("path/to/img.jpg", listing_id="L-001") # dict matching VisualEvidence
    ev = MockCV().predict(None, listing_id="L-001")        # stub for M4/M5/M6 (no weights)

Contract fields (M4 owns the Pydantic schema): listing_id, predicted_type, predicted_color,
type_confidence, color_confidence, clip_type, image_flags[], model_version.

Behaviour rules:
- never raises on a bad image: returns UNDETERMINED + IMAGE_UNREADABLE so M4 routes to Needs review
- confidence below the frozen threshold -> prediction is UNDETERMINED (+ LOW_CONFIDENCE_* flag);
  the raw top-1 is kept in `extras`, outside the contract fields
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import statistics
import time
from dataclasses import asdict, dataclass, field
from typing import Callable, Dict, List, Optional, Tuple, Union

import numpy as np
from PIL import Image

from .config import (COLOUR_FAMILIES, FLAG_COLOUR_XCHECK, FLAG_LOW_CONF_COLOUR, FLAG_LOW_CONF_TYPE,
                     FLAG_UNREADABLE, MASTER_5, UNDETERMINED)
from .metrics import softmax
from .quality import load_quality_config, quality_report

ImageLike = Union[str, bytes, Image.Image, None]


@dataclass
class VisualEvidence:
    listing_id: str
    predicted_type: str
    predicted_color: str
    type_confidence: Optional[float]
    color_confidence: Optional[float]
    clip_type: Optional[str]
    image_flags: List[str] = field(default_factory=list)
    model_version: str = "unversioned"
    extras: Dict = field(default_factory=dict)   # outside the contract; M4 may ignore

    def to_dict(self) -> Dict:
        return asdict(self)


def _open(image: ImageLike) -> Image.Image:
    if isinstance(image, Image.Image):
        return image.convert("RGB")
    if isinstance(image, (bytes, bytearray)):
        return Image.open(io.BytesIO(image)).convert("RGB")
    if isinstance(image, str):
        return Image.open(image).convert("RGB")
    raise ValueError("no image supplied")


class CVInference:
    def __init__(self, model_fn: Callable[[Image.Image], Tuple[np.ndarray, np.ndarray]], thresholds: Dict,
                 model_version: str, quality_cfg: Optional[Dict] = None,
                 clip_fn: Optional[Callable[[Image.Image], str]] = None, colour_crosscheck: bool = False):
        self.model_fn, self.thr = model_fn, thresholds
        self.model_version = f"{model_version}+{thresholds['version']}"
        self.quality_cfg, self.clip_fn, self.xcheck = quality_cfg or {}, clip_fn, colour_crosscheck

    # ----------------------------------------------------------------- loading
    @classmethod
    def from_artifacts(cls, artifacts: str = "artifacts", device: str = "auto", clip: bool = False,
                       colour_crosscheck: bool = False) -> "CVInference":
        from .data import sha256_file
        from .torch_utils import eval_transform, get_device, load_model_from_checkpoint
        import torch
        dev = get_device(device)
        ck = os.path.join(artifacts, "best.pt")
        thr = json.load(open(os.path.join(artifacts, "thresholds.json")))
        wsha = sha256_file(ck)
        if wsha != thr["weights_sha256"]:
            raise RuntimeError("best.pt does not match the weights the thresholds were frozen for; re-run calibrate.")
        model, meta = load_model_from_checkpoint(ck, dev)
        tf = eval_transform(meta["img_size"])

        def model_fn(img):
            with torch.no_grad():
                a, b = model(tf(img).unsqueeze(0).to(dev))
            return a[0].float().cpu().numpy(), b[0].float().cpu().numpy()

        clip_fn = None
        if clip:
            from .clip_baseline import run_clip
            import pandas as pd

            def clip_fn(img):  # optional, slow path: one image at a time
                import tempfile
                with tempfile.NamedTemporaryFile(suffix=".jpg") as t:
                    img.save(t.name)
                    tp, _ = run_clip(pd.DataFrame({"img": [t.name]}), device=str(dev))
                return MASTER_5[int(tp[0].argmax())]

        qcfg = load_quality_config(os.path.join(artifacts, "quality_config.json"))
        return cls(model_fn, thr, f"cv-{wsha[:8]}", qcfg, clip_fn, colour_crosscheck)

    # --------------------------------------------------------------- inference
    def predict(self, image: ImageLike, listing_id: str = "") -> Dict:
        try:
            img = _open(image)
        except Exception:
            return VisualEvidence(listing_id, UNDETERMINED, UNDETERMINED, None, None, None,
                                  [FLAG_UNREADABLE], self.model_version).to_dict()
        flags = list(quality_report(img, self.quality_cfg)["flags"])
        tl, cl = self.model_fn(img)
        tp = softmax(tl[None, :], self.thr["type"]["temperature"])[0]
        cp = softmax(cl[None, :], self.thr["colour"]["temperature"])[0]
        ti, ci = int(tp.argmax()), int(cp.argmax())
        t_ok, c_ok = tp[ti] >= self.thr["type"]["threshold"], cp[ci] >= self.thr["colour"]["threshold"]
        if not t_ok:
            flags.append(FLAG_LOW_CONF_TYPE)
        if not c_ok:
            flags.append(FLAG_LOW_CONF_COLOUR)
        extras = {"raw_type": MASTER_5[ti], "raw_color": COLOUR_FAMILIES[ci]}
        if self.xcheck:
            from .color import dominant_color_family
            dom = dominant_color_family(img)
            if dom:
                extras["dominant_color_family"] = dom[0]
                if c_ok and dom[0] != COLOUR_FAMILIES[ci]:
                    flags.append(FLAG_COLOUR_XCHECK)
        clip_type = self.clip_fn(img) if self.clip_fn else None
        return VisualEvidence(listing_id, MASTER_5[ti] if t_ok else UNDETERMINED,
                              COLOUR_FAMILIES[ci] if c_ok else UNDETERMINED,
                              round(float(tp[ti]), 4), round(float(cp[ci]), 4), clip_type,
                              flags, self.model_version, extras).to_dict()

    def predict_batch(self, items: List[Tuple[ImageLike, str]]) -> List[Dict]:
        return [self.predict(im, lid) for im, lid in items]


class MockCV:
    """Deterministic stand-in so M4/M5/M6 can run end-to-end without weights."""
    model_version = "mock-cv-0"

    def predict(self, image: ImageLike, listing_id: str = "") -> Dict:
        h = int(hashlib.sha256(str(listing_id).encode()).hexdigest(), 16)
        return VisualEvidence(listing_id, MASTER_5[h % 5], COLOUR_FAMILIES[(h // 7) % len(COLOUR_FAMILIES)],
                              0.90, 0.85, None, [], self.model_version).to_dict()


def benchmark(cv: CVInference, images: List[ImageLike], warmup: int = 3, n: int = 20) -> Dict:
    """Latency evidence for the NFR table: >= 20 warmed inferences, median / p95 in ms."""
    for im in images[:warmup]:
        cv.predict(im, "warmup")
    ts = []
    for k in range(n):
        im = images[k % len(images)]
        t0 = time.perf_counter(); cv.predict(im, f"bench-{k}"); ts.append((time.perf_counter() - t0) * 1000)
    ts.sort()
    return {"n": n, "median_ms": statistics.median(ts), "p95_ms": ts[min(len(ts) - 1, int(0.95 * len(ts)))],
            "model_version": cv.model_version}
