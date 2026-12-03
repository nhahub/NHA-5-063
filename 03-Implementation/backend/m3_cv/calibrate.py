"""Temperature scaling + confidence-threshold selection on VALIDATION logits, then FREEZE.

    python -m m3_cv.calibrate --artifacts artifacts

Writes artifacts/thresholds.json (version-tagged, hash-linked to the weights and to the
validation logits it was fitted on) and reliability diagrams. Run this BEFORE evaluate.py.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import subprocess

import numpy as np

from .config import COLOUR_FAMILIES, MASTER_5
from .data import sha256_file
from .metrics import (ece, fit_temperature, reliability_bins, select_threshold, softmax)


def git_sha() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"],
                                       stderr=subprocess.DEVNULL).decode().strip()
    except Exception:
        return "unknown"


def calibrate_head(logits, y, target_acc, min_cov):
    T = fit_temperature(logits, y)
    p0, p1 = softmax(logits), softmax(logits, T)
    thr = select_threshold(p1, y, target_acc, min_cov)
    return {"temperature": T, "ece_before": ece(p0, y), "ece_after": ece(p1, y),
            "reliability_after": reliability_bins(p1, y), **thr}, p0, p1


def plot_reliability(path, title, p0, p1, y):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(4.6, 4.2))
    ax.plot([0, 1], [0, 1], "k--", lw=1, label="perfect")
    for p, lab in ((p0, "before T"), (p1, "after T")):
        b = reliability_bins(p, y)
        ax.plot(b["confidence"], b["accuracy"], marker="o", label=lab)
    ax.set_xlabel("confidence"); ax.set_ylabel("accuracy"); ax.set_title(title); ax.legend()
    fig.tight_layout(); fig.savefig(path, dpi=140); plt.close(fig)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--artifacts", default="artifacts")
    ap.add_argument("--type-target", type=float, default=0.95, help="target selective accuracy, type head")
    ap.add_argument("--colour-target", type=float, default=0.85, help="target selective accuracy, colour head")
    ap.add_argument("--min-coverage", type=float, default=0.50)
    a = ap.parse_args(argv)

    vpath = os.path.join(a.artifacts, "val_logits.npz")
    d = np.load(vpath, allow_pickle=True)
    ty, cy = d["type_y"], d["colour_y"]
    m = cy >= 0  # neutral colours (unknown/multi) are not part of colour calibration

    t_res, t0, t1 = calibrate_head(d["type_logits"], ty, a.type_target, a.min_coverage)
    c_res, c0, c1 = calibrate_head(d["colour_logits"][m], cy[m], a.colour_target, a.min_coverage)
    plot_reliability(os.path.join(a.artifacts, "reliability_type.png"), "Type head (val)", t0, t1, ty)
    plot_reliability(os.path.join(a.artifacts, "reliability_colour.png"), "Colour head (val)", c0, c1, cy[m])

    ck = os.path.join(a.artifacts, "best.pt")
    weights_sha = sha256_file(ck) if os.path.exists(ck) else "missing"
    frozen_at = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    version = "thr-" + hashlib.sha256((weights_sha + frozen_at + json.dumps(
        [t_res["threshold"], c_res["threshold"]])).encode()).hexdigest()[:8]
    out = {"version": version, "frozen_at_utc": frozen_at, "fitted_on": "validation only",
           "weights_sha256": weights_sha, "val_logits_sha256": sha256_file(vpath), "git_sha": git_sha(),
           "n_val_type": int(len(ty)), "n_val_colour": int(m.sum()),
           "labels": {"type": MASTER_5, "colour": COLOUR_FAMILIES},
           "type": t_res, "colour": c_res}
    with open(os.path.join(a.artifacts, "thresholds.json"), "w") as f:
        json.dump(out, f, indent=2)
    for k, r in (("type", t_res), ("colour", c_res)):
        print(f"{k}: T={r['temperature']:.3f}  ECE {r['ece_before']:.4f} -> {r['ece_after']:.4f}  "
              f"tau={r['threshold']:.3f} coverage={r['coverage']:.3f} sel_acc={r['selective_accuracy']:.3f} "
              f"target_met={r['target_met']}")
    print("FROZEN:", version, "-> thresholds.json (do not re-run after looking at test results)")


if __name__ == "__main__":
    main()
