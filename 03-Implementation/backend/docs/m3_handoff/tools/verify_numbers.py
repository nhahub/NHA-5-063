#!/usr/bin/env python3
"""Check the numbers quoted in the M3 documents against the real artifacts.

    python docs/final_handoff/tools/verify_numbers.py [--artifacts artifacts/full_training]

Writes VERIFICATION_STATUS.md (next to README.md). Read-only with respect to the artifacts. Exit code 1 if any check FAILs.
MISSING = the file or key was not found (for example a locally modified script wrote a different schema); inspect it by hand.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOCS = HERE.parent
ROOT = DOCS.parent.parent  # .../m3_cv

# (label, file relative to artifacts, key path, expected, tolerance)
CHECKS = [
    ("test type rows", "evidence/metrics.json", ["type", "closed_set", "n"], 6460, 0),
    ("test type accuracy", "evidence/metrics.json", ["type", "closed_set", "accuracy"], 0.9872, 6e-4),
    ("test type macro-F1", "evidence/metrics.json", ["type", "closed_set", "macro_f1"], 0.8319, 6e-4),
    ("test type threshold", "evidence/metrics.json", ["type", "abstention_aware", "threshold"], 0.300, 1e-6),
    ("test type coverage", "evidence/metrics.json", ["type", "abstention_aware", "coverage"], 1.000, 6e-4),
    ("test type selective accuracy", "evidence/metrics.json", ["type", "abstention_aware", "selective_accuracy"], 0.9871517, 1e-5),
    ("test type strict accuracy", "evidence/metrics.json", ["type", "abstention_aware", "strict_accuracy"], 0.9872, 6e-4),
    ("test colour rows", "evidence/metrics.json", ["colour", "closed_set", "n"], 6410, 0),
    ("test colour neutral excluded", "evidence/metrics.json", ["colour", "n_excluded_neutral"], 50, 0),
    ("test colour accuracy", "evidence/metrics.json", ["colour", "closed_set", "accuracy"], 0.7212, 6e-4),
    ("test colour macro-F1", "evidence/metrics.json", ["colour", "closed_set", "macro_f1"], 0.6661, 6e-4),
    ("test colour threshold", "evidence/metrics.json", ["colour", "abstention_aware", "threshold"], 0.600, 1e-6),
    ("test colour coverage", "evidence/metrics.json", ["colour", "abstention_aware", "coverage"], 0.705, 6e-4),
    ("test colour selective accuracy", "evidence/metrics.json", ["colour", "abstention_aware", "selective_accuracy"], 0.8440955, 1e-5),
    ("test colour strict accuracy", "evidence/metrics.json", ["colour", "abstention_aware", "strict_accuracy"], 0.5955, 6e-4),
    ("CLIP vs TL matched ids", "evidence/metrics.json", ["clip_comparison", "n_matched"], 6460, 0),
    ("test type macro-F1 (TL, clip table)", "evidence/metrics.json", ["clip_comparison", "type", "transfer_learning_macro_f1"], 0.8319, 6e-4),
    ("test type macro-F1 (CLIP)", "evidence/metrics.json", ["clip_comparison", "type", "clip_zero_shot_macro_f1"], 0.7392, 6e-4),
    ("test colour macro-F1 (TL, clip table)", "evidence/metrics.json", ["clip_comparison", "colour", "transfer_learning_macro_f1"], 0.6661, 6e-4),
    ("test colour macro-F1 (CLIP)", "evidence/metrics.json", ["clip_comparison", "colour", "clip_zero_shot_macro_f1"], 0.5697, 6e-4),
    ("thresholds version", "thresholds.json", ["version"], "thr-ab7d0b5c", None),
    ("type temperature", "thresholds.json", ["type", "temperature"], 0.960, 5e-4),
    ("type ECE before", "thresholds.json", ["type", "ece_before"], 0.0053, 5e-5),
    ("type ECE after", "thresholds.json", ["type", "ece_after"], 0.0042, 5e-5),
    ("type threshold", "thresholds.json", ["type", "threshold"], 0.300, 1e-6),
    ("type val coverage", "thresholds.json", ["type", "coverage"], 1.000, 6e-4),
    ("colour temperature", "thresholds.json", ["colour", "temperature"], 1.147, 5e-4),
    ("colour ECE before", "thresholds.json", ["colour", "ece_before"], 0.0462, 5e-5),
    ("colour ECE after", "thresholds.json", ["colour", "ece_after"], 0.0192, 5e-5),
    ("colour threshold", "thresholds.json", ["colour", "threshold"], 0.600, 1e-6),
    ("colour val coverage", "thresholds.json", ["colour", "coverage"], 0.714, 6e-4),
    ("colour val selective accuracy", "thresholds.json", ["colour", "selective_accuracy"], 0.8511, 6e-4),
    ("thresholds fitted on", "thresholds.json", ["fitted_on"], "validation only", None),
    ("latency median ms", "latency.json", ["median_ms"], 53.78, 0.01),
    ("latency p95 ms", "latency.json", ["p95_ms"], 69.88, 0.01),
    ("latency timed runs", "latency.json", ["n"], 30, 0),
    ("latency device label", "latency.json", ["device"], "DirectML", None),
    ("latency device string", "latency.json", ["device_string"], "privateuseone:0", None),
    ("best validation average F1", "train_history.json", ["best_val_score"], 0.7591382, 1e-6),
    ("run_config model version", "evidence/run_config.json", ["model_version"], "cv-ebf284f0", None),
    ("run_config thresholds version", "evidence/run_config.json", ["thresholds_version"], "thr-ab7d0b5c", None),
    ("blur threshold", "quality_config.json", ["blur_var_min"], 32.9670372, 1e-4),
    ("min side px", "quality_config.json", ["min_side_px"], 60, 0),
]


def dig(obj, path):
    for k in path:
        if isinstance(obj, dict) and k in obj:
            obj = obj[k]
        else:
            return None
    return obj


def run_checks(art: Path):
    cache, rows = {}, []
    for label, rel, path, exp, tol in CHECKS:
        f = art / rel
        if rel not in cache:
            try:
                cache[rel] = json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
            except Exception:
                cache[rel] = None
        data = cache[rel]
        got = dig(data, path) if data is not None else None
        if got is None:
            rows.append((label, rel, exp, None, "MISSING"))
        elif tol is None:
            rows.append((label, rel, exp, got, "PASS" if str(got) == str(exp) else "FAIL"))
        else:
            try:
                ok = abs(float(got) - float(exp)) <= tol
            except Exception:
                ok = False
            rows.append((label, rel, exp, got, "PASS" if ok else "FAIL"))
    # hash consistency across files (no expected literal needed)
    th = cache.get("thresholds.json") or {}
    tr = cache.get("train_history.json") or {}
    a, b = th.get("weights_sha256"), tr.get("weights_sha256")
    if a and b:
        rows.append(("weights hash: thresholds.json == train_history.json", "both", a[:12], b[:12], "PASS" if a == b else "FAIL"))
    else:
        rows.append(("weights hash: thresholds.json == train_history.json", "both", "present", None, "MISSING"))
    if a:
        rows.append(("weights hash starts with ebf284f0", "thresholds.json", "ebf284f0", a[:8], "PASS" if a.startswith("ebf284f0") else "FAIL"))
    return rows


def write_status(rows, art: Path, out: Path):
    n = {k: sum(r[4] == k for r in rows) for k in ("PASS", "FAIL", "MISSING")}
    lines = ["# Verification Status", "",
             f"Run: {dt.datetime.now().isoformat(timespec='seconds')} | artifacts: `{art}`", "",
             f"**PASS {n['PASS']} | FAIL {n['FAIL']} | MISSING {n['MISSING']}**", "",
             "FAIL = the documents quote a different number than the artifact holds: fix the document (never the artifact).",
             "MISSING = file or key not found; inspect by hand (a locally modified script may use another schema).", "",
             "| Check | File | Documented | Artifact | Result |", "|---|---|---|---|---|"]
    for label, rel, exp, got, res in rows:
        lines.append(f"| {label} | `{rel}` | {exp} | {got if got is not None else '-'} | {res} |")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return n


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--artifacts", default=str(ROOT / "artifacts" / "full_training"))
    a = ap.parse_args(argv)
    art = Path(a.artifacts)
    rows = run_checks(art)
    n = write_status(rows, art, DOCS / "VERIFICATION_STATUS.md")
    for label, rel, exp, got, res in rows:
        if res != "PASS":
            print(f"{res:8} {label}: documented={exp} artifact={got}")
    print(f"PASS {n['PASS']} | FAIL {n['FAIL']} | MISSING {n['MISSING']} -> {DOCS / 'VERIFICATION_STATUS.md'}")
    return 1 if n["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
