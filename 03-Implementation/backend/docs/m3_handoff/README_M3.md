# SmartListing Copilot - M3 package (CV & Model Evaluation)

Everything Member 3 owns: CLIP baseline, transfer-learning model (type + colour), image-quality checks,
calibration with validation-only thresholds, held-out evaluation evidence, versioned inference loader
(`VisualEvidence`), latency evidence and the architecture diagram.

> **Status honesty:** the code is complete and unit-tested (synthetic data, 27 tests), but **nothing here has been
> trained or evaluated on the real images yet**. No accuracy number may be reported until the notebook has been run.

## Quick start (Colab, GPU)
1. Upload this folder to Drive (e.g. `depi/m3_cv`). Open `notebooks/M3_Colab_Runner.ipynb`, edit the 3 paths in cell 3.
2. Run cells top to bottom. Expected order: tests -> data gate -> CLIP -> train -> **calibrate (freezes thresholds)** -> evaluate -> latency.
3. Hand over everything in the output folder (see "Handoff").

Local equivalent:
```
pip install -r requirements.txt && python -m pytest tests -q
python -m m3_cv.audit_data     --train-csv train.csv --val-csv val.csv --test-csv test.csv --image-root IMAGES --out artifacts
python -m m3_cv.clip_baseline  --csv val.csv  --image-root IMAGES --out artifacts/clip_val.npz     # and test.csv -> clip_test.npz
python -m m3_cv.train_transfer --train-csv train.csv --val-csv val.csv --image-root IMAGES --out artifacts
python -m m3_cv.calibrate      --artifacts artifacts
python -m m3_cv.evaluate       --test-csv test.csv --image-root IMAGES --artifacts artifacts --clip-test artifacts/clip_test.npz
python -m m3_cv.latency        --artifacts artifacts --images a.jpg b.jpg c.jpg
```

## Plan task -> file
| Plan task (M3) | File |
|---|---|
| VisualEvidence contract + mock | `cv_infer.py` (`VisualEvidence`, `MockCV`) |
| CLIP zero-shot baseline | `clip_baseline.py` |
| Transfer learning (type + colour) | `train_transfer.py`, `torch_utils.py` |
| Colour mapping / dominant-colour verification | `color.py`, `color_rules_eval.py` |
| Resolution / blur / brightness checks | `quality.py` |
| Own metrics, confusion matrices, macro-F1 | `evaluate.py`, `metrics.py` |
| Calibration + validation-only thresholds | `calibrate.py` |
| Versioned loader + module tests | `cv_infer.py`, `tests/` |
| Latency NFR evidence | `latency.py` |
| Architecture / deployment diagram | `docs/architecture_cv.mmd` |
| One-page module notes | `docs/MODULE_NOTES_M3.md` |

## Design decisions (and why)
- **Type = `master_5`** (5 classes), colour = 13 families; `unknown`/`multi` are masked from colour loss and metrics.
- **Clean splits only.** `audit_data` fails hard on overlapping ids or any exact cross-split duplicate image.
  The 28 Nov audit says earlier training on the original splits must be redone.
- **Class imbalance:** inverse-sqrt class weights on TRAIN only (`other` has 94 training images). Val/test untouched.
- **Augmentation has no hue/saturation jitter** (it would corrupt colour labels).
- **Protocol lock:** train writes only val logits; `calibrate` freezes `thresholds.json` (hash-linked to weights);
  `evaluate` checks the hash and blocks silent re-tuning after a test run.
- **Abstention:** below-threshold -> `UNDETERMINED`, never counted as correct; both closed-set and abstention-aware
  metrics are written, as the audit requires.
- **Quality thresholds are fitted on train** because the images are small (about 60x80) with near-white backgrounds.

## Handoff
- **M4:** `from m3_cv.cv_infer import CVInference, MockCV`; ship `best.pt`, `thresholds.json`, `quality_config.json`.
  Field names match the contract in plan section 15. Confirm with M4 how `UNDETERMINED` and `extras` are handled.
- **M1:** consumes `predicted_type` / `predicted_color`; treat `UNDETERMINED` as "no visual evidence".
- **M6:** `artifacts/evidence/` (`run_config.json, predictions.csv, metrics.json, confusion_matrix_*.png, error_cases.csv,
  evaluation_summary.md`) + `thresholds.json`, `test_eval_record.json`, `reliability_*.png`, `latency.json`, `data_audit.json`.
- **M2:** the manual-set CSV and approved-id lists for `--manual-csv` (columns used: `source_product_id, true_master_5,
  true_colour_family`).

## If time runs out (30 Nov gate)
1. Run steps 1-2 and CLIP only; ship it labelled **"temporary CLIP baseline"** (per plan section 13). Never mark transfer learning complete.
2. Smaller/faster run: `--backbone mobilenet_v3_small --epochs 4 --img-size 96`.
3. Always deliver `cv_infer.py` + `MockCV` so M4/M5 are never blocked.

## M3 definition-of-done checklist
- [ ] `pytest` green on the runtime; `audit_data` passes (0 duplicate groups, ids disjoint)
- [ ] Real images return contract-valid `VisualEvidence` (smoke cell)
- [ ] Metrics from version-tagged scripts; test split never used to tune thresholds
- [ ] Macro-F1, per-class P/R/F1, confusion matrices, ECE/reliability, CLIP vs TL on matched ids
- [ ] Latency median/p95 over >= 20 warmed inferences, with device recorded
- [ ] Architecture diagram updated; module notes finalised with the real numbers
