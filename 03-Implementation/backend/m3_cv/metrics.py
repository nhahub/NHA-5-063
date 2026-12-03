"""Pure numpy/scipy/sklearn evaluation + calibration utilities (no torch needed).

Everything that touches thresholds lives here so it can be unit-tested and audited by M6.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence

import numpy as np


# --------------------------------------------------------------------------- basics
def softmax(logits: np.ndarray, T: float = 1.0) -> np.ndarray:
    z = logits / T
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def nll(logits: np.ndarray, y: np.ndarray, T: float = 1.0) -> float:
    p = softmax(logits, T)
    return float(-np.log(np.clip(p[np.arange(len(y)), y], 1e-12, 1)).mean())


def ece(probs: np.ndarray, y: np.ndarray, n_bins: int = 15) -> float:
    """Expected calibration error on the top-1 confidence."""
    conf = probs.max(1)
    pred = probs.argmax(1)
    correct = (pred == y).astype(float)
    edges = np.linspace(0, 1, n_bins + 1)
    total = 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            total += m.mean() * abs(correct[m].mean() - conf[m].mean())
    return float(total)


def reliability_bins(probs: np.ndarray, y: np.ndarray, n_bins: int = 10) -> Dict[str, list]:
    conf = probs.max(1)
    correct = (probs.argmax(1) == y).astype(float)
    edges = np.linspace(0, 1, n_bins + 1)
    mids, acc, cf, cnt = [], [], [], []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            mids.append(float((lo + hi) / 2)); acc.append(float(correct[m].mean()))
            cf.append(float(conf[m].mean())); cnt.append(int(m.sum()))
    return {"bin_mid": mids, "accuracy": acc, "confidence": cf, "count": cnt}


def fit_temperature(logits: np.ndarray, y: np.ndarray) -> float:
    """Temperature scaling: argmin_T NLL on VALIDATION logits only."""
    from scipy.optimize import minimize_scalar
    res = minimize_scalar(lambda logT: nll(logits, y, float(np.exp(logT))),
                          bounds=(-3.0, 3.0), method="bounded")
    return float(np.exp(res.x))


# ------------------------------------------------------------------ thresholds
def select_threshold(probs: np.ndarray, y: np.ndarray, target_accuracy: float,
                     min_coverage: float = 0.50, grid: Optional[Sequence[float]] = None) -> Dict:
    """Pick the LOWEST confidence threshold whose selective accuracy >= target.

    Lowest threshold == highest coverage. If no threshold reaches the target with
    coverage >= min_coverage, return the best-accuracy threshold that keeps min_coverage and
    mark `target_met = False` (never silently pretend the target was met).
    """
    conf, pred = probs.max(1), probs.argmax(1)
    grid = np.asarray(grid if grid is not None else np.round(np.arange(0.30, 0.995, 0.005), 3))
    rows = []
    for t in grid:
        keep = conf >= t
        cov = float(keep.mean())
        acc = float((pred[keep] == y[keep]).mean()) if keep.any() else float("nan")
        rows.append((float(t), cov, acc))
    ok = [r for r in rows if r[1] >= min_coverage and r[2] >= target_accuracy]
    if ok:
        t, cov, acc = min(ok, key=lambda r: r[0])
        return {"threshold": t, "coverage": cov, "selective_accuracy": acc, "target_met": True,
                "target_accuracy": target_accuracy, "min_coverage": min_coverage}
    feas = [r for r in rows if r[1] >= min_coverage and not np.isnan(r[2])]
    if feas:
        t, cov, acc = max(feas, key=lambda r: (r[2], r[1]))
    else:
        t, cov, acc = rows[0]
    return {"threshold": t, "coverage": cov, "selective_accuracy": acc, "target_met": False,
            "target_accuracy": target_accuracy, "min_coverage": min_coverage}


# ------------------------------------------------------------ classification
def classification_summary(y_true: np.ndarray, y_pred: np.ndarray, labels: List[str]) -> Dict:
    """Closed-set metrics (every row counted). y_* are integer indices into `labels`."""
    from sklearn.metrics import (accuracy_score, confusion_matrix,
                                 precision_recall_fscore_support)
    idx = list(range(len(labels)))
    p, r, f, s = precision_recall_fscore_support(y_true, y_pred, labels=idx, zero_division=0)
    return {
        "n": int(len(y_true)),
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "macro_f1": float(f.mean()),
        "macro_f1_present_classes": float(f[s > 0].mean()) if (s > 0).any() else 0.0,
        "per_class": {labels[i]: {"precision": float(p[i]), "recall": float(r[i]),
                                  "f1": float(f[i]), "support": int(s[i])} for i in idx},
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=idx).tolist(),
        "labels": labels,
    }


def abstention_metrics(y_true: np.ndarray, probs: np.ndarray, threshold: float,
                       labels: List[str]) -> Dict:
    """Abstention-aware metrics. Below-threshold predictions become UNDETERMINED and are
    NEVER counted as correct.

    - coverage: share of rows with a determined prediction
    - selective_accuracy: accuracy among determined rows
    - strict_accuracy: correct / ALL rows (abstentions count as wrong)
    - macro_f1_determined: macro-F1 over determined rows only
    """
    conf, pred = probs.max(1), probs.argmax(1)
    keep = conf >= threshold
    n = len(y_true)
    out = {"threshold": float(threshold), "coverage": float(keep.mean()),
           "abstained": int((~keep).sum()),
           "strict_accuracy": float(((pred == y_true) & keep).sum() / max(n, 1))}
    if keep.any():
        s = classification_summary(y_true[keep], pred[keep], labels)
        out["selective_accuracy"] = s["accuracy"]
        out["macro_f1_determined"] = s["macro_f1_present_classes"]
    else:
        out["selective_accuracy"] = None
        out["macro_f1_determined"] = None
    return out
