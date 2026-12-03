"""Held-out evaluation with the frozen thresholds -> evidence package for M6.

    python -m m3_cv.evaluate --test-csv test.csv --image-root IMAGES --artifacts artifacts \
        [--clip-test artifacts/clip_test.npz] [--manual-csv manual.csv]

Outputs (in artifacts/evidence/): run_config.json, predictions.csv, metrics.json,
confusion_matrix_type.png, confusion_matrix_colour.png, error_cases.csv, evaluation_summary.md
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from typing import Dict, Optional

import numpy as np
import pandas as pd

from .calibrate import git_sha
from .config import COLOUR_FAMILIES, MASTER_5, UNDETERMINED
from .data import sha256_file
from .metrics import abstention_metrics, classification_summary, softmax


def evaluate_arrays(ids, type_y, colour_y, type_logits, colour_logits, thr: Dict) -> Dict:
    """Pure function (no torch/IO): returns {'metrics': ..., 'predictions': DataFrame}."""
    tp = softmax(type_logits, thr["type"]["temperature"])
    cp = softmax(colour_logits, thr["colour"]["temperature"])
    tau_t, tau_c = thr["type"]["threshold"], thr["colour"]["threshold"]
    cm = colour_y >= 0
    m = {
        "type": {"closed_set": classification_summary(type_y, tp.argmax(1), MASTER_5),
                 "abstention_aware": abstention_metrics(type_y, tp, tau_t, MASTER_5)},
        "colour": {"closed_set": classification_summary(colour_y[cm], cp[cm].argmax(1), COLOUR_FAMILIES),
                   "abstention_aware": abstention_metrics(colour_y[cm], cp[cm], tau_c, COLOUR_FAMILIES),
                   "note": "unknown/multi rows excluded (neutral families)",
                   "n_excluded_neutral": int((~cm).sum())},
    }
    pred = pd.DataFrame({
        "id": ids,
        "true_type": [MASTER_5[i] for i in type_y],
        "pred_type_raw": [MASTER_5[i] for i in tp.argmax(1)], "type_conf": tp.max(1),
        "pred_type": [MASTER_5[p] if c >= tau_t else UNDETERMINED for p, c in zip(tp.argmax(1), tp.max(1))],
        "true_colour": [COLOUR_FAMILIES[i] if i >= 0 else "neutral(unknown/multi)" for i in colour_y],
        "pred_colour_raw": [COLOUR_FAMILIES[i] for i in cp.argmax(1)], "colour_conf": cp.max(1),
        "pred_colour": [COLOUR_FAMILIES[p] if c >= tau_c else UNDETERMINED for p, c in zip(cp.argmax(1), cp.max(1))],
    })
    return {"metrics": m, "predictions": pred}


def clip_comparison(ids, type_y, colour_y, tl_type_pred, tl_colour_pred, clip_npz: str) -> Dict:
    """Matched-split comparison: only ids present in BOTH runs are scored."""
    c = np.load(clip_npz, allow_pickle=True)
    pos = {i: k for k, i in enumerate(c["ids"].astype(str))}
    keep = [k for k, i in enumerate(ids) if str(i) in pos]
    kc = np.array([pos[str(ids[k])] for k in keep])
    k = np.array(keep)
    out = {"n_matched": int(len(k)), "n_test_total": int(len(ids)), "clip_model": str(c["model"])}
    out["type"] = {
        "transfer_learning_macro_f1": classification_summary(type_y[k], tl_type_pred[k], MASTER_5)["macro_f1"],
        "clip_zero_shot_macro_f1": classification_summary(type_y[k], c["type_probs"][kc].argmax(1), MASTER_5)["macro_f1"]}
    cm = colour_y[k] >= 0
    out["colour"] = {
        "transfer_learning_macro_f1": classification_summary(colour_y[k][cm], tl_colour_pred[k][cm], COLOUR_FAMILIES)["macro_f1"],
        "clip_zero_shot_macro_f1": classification_summary(colour_y[k][cm], c["colour_probs"][kc][cm].argmax(1), COLOUR_FAMILIES)["macro_f1"]}
    return out


def manual_eval(pred: pd.DataFrame, manual_csv: str, type_ids: Optional[str], colour_ids: Optional[str]) -> Dict:
    """Join manual ground truth (true_master_5 / true_colour_family) to test predictions by
    source_product_id. UNDETERMINED is never counted as correct. Approved-id files are optional
    one-column lists (csv/txt) for the approved product-type and colour subsets."""
    man = pd.read_csv(manual_csv, dtype=str)
    def ids_of(path):
        if not path:
            return None
        return set(pd.read_csv(path, dtype=str, header=None).iloc[:, 0].astype(str)) - {"source_product_id", "id"}
    sub_t, sub_c = ids_of(type_ids), ids_of(colour_ids)
    p = pred.set_index(pred["id"].astype(str))
    res = {"n_manual_rows": int(len(man))}
    for name, truth_col, pred_col, conf_col, sub in (
            ("type", "true_master_5", "pred_type", "type_conf", sub_t),
            ("colour", "true_colour_family", "pred_colour", "colour_conf", sub_c)):
        m = man.copy()
        if sub is not None:
            m = m[m["source_product_id"].astype(str).isin(sub)]
        m = m[m["source_product_id"].astype(str).isin(p.index)]
        pr = p.loc[m["source_product_id"].astype(str), pred_col].values
        truth = m[truth_col].str.strip().str.lower().values
        determined = pr != UNDETERMINED
        res[name] = {"n_evaluated": int(len(m)),
                     "coverage": float(determined.mean()) if len(m) else None,
                     "strict_accuracy": float(((pr == truth) & determined).mean()) if len(m) else None,
                     "selective_accuracy": float((pr[determined] == truth[determined]).mean()) if determined.any() else None,
                     "approved_subset_applied": sub is not None}
    return res


def _plot_cm(cm, labels, title, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    cm = np.asarray(cm); norm = cm / np.maximum(cm.sum(1, keepdims=True), 1)
    fig, ax = plt.subplots(figsize=(max(5, len(labels) * 0.6), max(4.5, len(labels) * 0.55)))
    ax.imshow(norm, cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks(range(len(labels))); ax.set_xticklabels(labels, rotation=45, ha="right")
    ax.set_yticks(range(len(labels))); ax.set_yticklabels(labels)
    for i in range(len(labels)):
        for j in range(len(labels)):
            ax.text(j, i, int(cm[i, j]), ha="center", va="center", fontsize=7,
                    color="white" if norm[i, j] > 0.5 else "black")
    ax.set_xlabel("predicted"); ax.set_ylabel("true"); ax.set_title(title)
    fig.tight_layout(); fig.savefig(path, dpi=140); plt.close(fig)


def write_evidence(outdir: str, result: Dict, run_config: Dict, extra: Dict) -> None:
    os.makedirs(outdir, exist_ok=True)
    m, pred = result["metrics"], result["predictions"]
    metrics = {**m, **extra}
    with open(os.path.join(outdir, "metrics.json"), "w") as f:
        json.dump(metrics, f, indent=2)
    with open(os.path.join(outdir, "run_config.json"), "w") as f:
        json.dump(run_config, f, indent=2)
    pred.to_csv(os.path.join(outdir, "predictions.csv"), index=False)
    err = pred[(pred.true_type != pred.pred_type_raw) |
               ((pred.true_colour != "neutral(unknown/multi)") & (pred.true_colour != pred.pred_colour_raw))]
    err.to_csv(os.path.join(outdir, "error_cases.csv"), index=False)
    _plot_cm(m["type"]["closed_set"]["confusion_matrix"], MASTER_5, "Type - test (closed set)",
             os.path.join(outdir, "confusion_matrix_type.png"))
    _plot_cm(m["colour"]["closed_set"]["confusion_matrix"], COLOUR_FAMILIES, "Colour - test (closed set)",
             os.path.join(outdir, "confusion_matrix_colour.png"))
    t, c = m["type"], m["colour"]
    lines = ["# Evaluation summary (M3 - CV)", "",
             f"- Run: `{run_config['run_at_utc']}` | git `{run_config['git_sha']}` | model `{run_config['model_version']}` | thresholds `{run_config['thresholds_version']}`",
             f"- Test rows (type): {t['closed_set']['n']} | colour rows: {c['closed_set']['n']} (neutral excluded: {c['n_excluded_neutral']})", "",
             "## Type (master_5)",
             f"- Closed-set accuracy {t['closed_set']['accuracy']:.4f}, **macro-F1 {t['closed_set']['macro_f1']:.4f}**",
             f"- Frozen tau={t['abstention_aware']['threshold']:.3f}: coverage {t['abstention_aware']['coverage']:.3f}, "
             f"selective accuracy {t['abstention_aware']['selective_accuracy']}, strict accuracy {t['abstention_aware']['strict_accuracy']:.4f}",
             "", "## Colour (13 families)",
             f"- Closed-set accuracy {c['closed_set']['accuracy']:.4f}, **macro-F1 {c['closed_set']['macro_f1']:.4f}**",
             f"- Frozen tau={c['abstention_aware']['threshold']:.3f}: coverage {c['abstention_aware']['coverage']:.3f}, "
             f"selective accuracy {c['abstention_aware']['selective_accuracy']}, strict accuracy {c['abstention_aware']['strict_accuracy']:.4f}",
             "", "Per-class results and confusion matrices: see `metrics.json` and the PNG files.",
             "UNDETERMINED predictions are never counted as correct. Synthetic fixtures are NOT part of this report.", ]
    if "clip_comparison" in extra:
        k = extra["clip_comparison"]
        lines += ["", "## CLIP zero-shot vs transfer learning (matched ids)",
                  f"- n matched: {k['n_matched']} | type macro-F1: TL {k['type']['transfer_learning_macro_f1']:.4f} vs CLIP {k['type']['clip_zero_shot_macro_f1']:.4f}",
                  f"- colour macro-F1: TL {k['colour']['transfer_learning_macro_f1']:.4f} vs CLIP {k['colour']['clip_zero_shot_macro_f1']:.4f}"]
    if "manual_set" in extra:
        lines += ["", "## Manual set (separate from the test split; never aggregated with synthetic)", "```", json.dumps(extra["manual_set"], indent=2), "```"]
    with open(os.path.join(outdir, "evaluation_summary.md"), "w") as f:
        f.write("\n".join(lines) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--test-csv", required=True)
    ap.add_argument("--image-root", required=True)
    ap.add_argument("--quarantine-csv", default=None)
    ap.add_argument("--artifacts", default="artifacts")
    ap.add_argument("--clip-test", default=None)
    ap.add_argument("--manual-csv", default=None)
    ap.add_argument("--manual-type-ids", default=None)
    ap.add_argument("--manual-colour-ids", default=None)
    ap.add_argument("--acknowledge-retune", action="store_true",
                    help="allow evaluating again with NEW thresholds (flagged in the evidence)")
    a = ap.parse_args(argv)

    from .data import build_image_index, load_split
    from .torch_utils import load_model_from_checkpoint, predict_logits

    thr_path = os.path.join(a.artifacts, "thresholds.json")
    if not os.path.exists(thr_path):
        raise SystemExit("thresholds.json not found: run `python -m m3_cv.calibrate` on validation first.")
    thr = json.load(open(thr_path))
    ck = os.path.join(a.artifacts, "best.pt")
    wsha = sha256_file(ck)
    if wsha != thr["weights_sha256"]:
        raise SystemExit("Weights changed after thresholds were frozen (hash mismatch). Re-run calibrate on validation.")

    rec_path = os.path.join(a.artifacts, "test_eval_record.json")
    retune = False
    if os.path.exists(rec_path):
        with open(rec_path, encoding="utf-8") as f:
            prev = json.load(f)

        if prev.get("status") == "completed" and prev.get("thresholds_version") == thr["version"]:
            raise SystemExit(
                "Test evaluation already completed with these thresholds. "
                "Refusing to evaluate the same test split again."
            )

        if prev.get("thresholds_version") != thr["version"]:
            if not a.acknowledge_retune:
                raise SystemExit(
                    f"Test split was already evaluated with {prev['thresholds_version']}; "
                    f"refusing to use {thr['version']} (would be test-set tuning). "
                    "Pass --acknowledge-retune only if a justified retune is documented."
                )
            retune = True

    te = load_split(a.test_csv, a.image_root, a.quarantine_csv, index=build_image_index(a.image_root))
    model, meta = load_model_from_checkpoint(ck)
    tl, cl = predict_logits(model, te, meta["img_size"])
    res = evaluate_arrays(te["id"].values.astype(str), te.type_idx.values, te.colour_idx.values, tl, cl, thr)

    extra = {}
    if a.clip_test:
        extra["clip_comparison"] = clip_comparison(te["id"].values.astype(str), te.type_idx.values, te.colour_idx.values,
                                                   tl.argmax(1), cl.argmax(1), a.clip_test)
    if a.manual_csv:
        extra["manual_set"] = manual_eval(res["predictions"], a.manual_csv, a.manual_type_ids, a.manual_colour_ids)
    run_config = {"run_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                  "git_sha": git_sha(), "seed": meta.get("seed"), "split": os.path.basename(a.test_csv),
                  "split_sha256": sha256_file(a.test_csv), "model_version": f"cv-{wsha[:8]}",
                  "weights_sha256": wsha, "thresholds_version": thr["version"],
                  "thresholds_frozen_at_utc": thr["frozen_at_utc"], "retune_acknowledged": retune,
                  "backbone": meta["backbone"], "img_size": meta["img_size"]}
    write_evidence(os.path.join(a.artifacts, "evidence"), res, run_config, extra)
    print(open(os.path.join(a.artifacts, "evidence", "evaluation_summary.md")).read())

    # Write the completion record ONLY after inference and evidence writing succeed.
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    record = {
        "status": "completed",
        "first_test_eval_utc": now,
        "completed_at_utc": now,
        "thresholds_version": thr["version"],
        "thresholds_frozen_at_utc": thr["frozen_at_utc"],
        "weights_sha256": wsha,
        "test_csv_sha256": sha256_file(a.test_csv),
        "evidence_dir": os.path.join(a.artifacts, "evidence"),
        "retune_acknowledged": retune
    }

    tmp_path = rec_path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(record, f, indent=2)
    os.replace(tmp_path, rec_path)
    print("\\nTEST EVALUATION RECORD: SAVED")


if __name__ == "__main__":
    main()
