"""Pre-training data gate (run first): disjoint ids, exact-duplicate audit, class counts, quality config.

    python -m m3_cv.audit_data --train-csv train.csv --val-csv val.csv --test-csv test.csv \
        --image-root IMAGES --out artifacts

Exits non-zero if product ids overlap or exact cross-split duplicate images remain.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from .data import (assert_disjoint, build_image_index, class_counts, exact_duplicate_audit, load_split)
from .quality import fit_quality_thresholds, save_quality_config


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--train-csv", required=True)
    ap.add_argument("--val-csv", required=True)
    ap.add_argument("--test-csv", required=True)
    ap.add_argument("--image-root", required=True)
    ap.add_argument("--quarantine-csv", default=None)
    ap.add_argument("--out", default="artifacts")
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    idx = build_image_index(a.image_root)
    sp = {n: load_split(c, a.image_root, a.quarantine_csv, index=idx)
          for n, c in (("train", a.train_csv), ("val", a.val_csv), ("test", a.test_csv))}
    assert_disjoint(sp)
    leaked = exact_duplicate_audit(sp)
    counts = {n: class_counts(d).to_dict() for n, d in ((k, v) for k, v in sp.items())}
    qcfg = fit_quality_thresholds(sp["train"]["img"].tolist())          # TRAIN images only
    save_quality_config(qcfg, os.path.join(a.out, "quality_config.json"))
    report = {"rows": {n: len(d) for n, d in sp.items()}, "exact_cross_split_duplicate_rows": int(len(leaked)),
              "class_counts": {n: {str(k): v for k, v in c.items()} for n, c in counts.items()},
              "quality_config": qcfg}
    with open(os.path.join(a.out, "data_audit.json"), "w") as f:
        json.dump(report, f, indent=2)
    print(json.dumps({k: report[k] for k in ("rows", "exact_cross_split_duplicate_rows")}, indent=2))
    if len(leaked):
        leaked.to_csv(os.path.join(a.out, "leaked_duplicates.csv"), index=False)
        sys.exit("FAIL: exact cross-split duplicate images present - use the cleaned splits.")


if __name__ == "__main__":
    main()
