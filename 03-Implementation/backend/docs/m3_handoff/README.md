# SmartListing Copilot - Member 3 (Computer Vision & Model Evaluation) - Final Handoff

This folder is the technical handoff for the CV component. It is intended to let Member 4 and the rest of the team
use, audit and reproduce the work without asking the original developer.

## Responsibilities (Member 3)
VisualEvidence contract and mock; CLIP zero-shot baseline; transfer-learning model (product type + colour);
colour mapping; image-quality checks; validation metrics, calibration and confidence thresholds; CV inference module
and checkpoint loading; unit tests; latency benchmark; model artifacts and this documentation.
**Not owned by Member 3:** API / backend integration and orchestration (Member 4).

## Status at a glance
| Item | Status |
|---|---|
| Data cleaning (exact-duplicate quarantine), 0 cross-split exact duplicates | Done |
| CLIP baseline (validation and test) | Done |
| MobileNetV3-Small, two heads, trained on train only | Done |
| Calibration + frozen thresholds `thr-ab7d0b5c` (validation only) | Done, frozen |
| Final test evaluation (run once) | Done |
| Latency benchmark (5 images, 30 timed runs, DirectML) | Done, small sample |
| Unit tests | 27 passed (synthetic data) |
| CV -> API integration (Member 4) | **Not verified / pending** |
| Near-duplicate audit, 6 taxonomy exceptions | **Open** |

## Headline results (test split, 6,460 rows; validation was used only for selection and calibration)
| Task | Accuracy | Macro-F1 | Notes |
|---|---:|---:|---|
| Type (5 classes) | 0.9872 | 0.8319 | threshold 0.300, coverage 1.000 (no practical abstention) |
| Colour (13 families, 6,410 rows) | 0.7212 | 0.6661 | threshold 0.600, coverage 0.705, selective acc 0.8441, strict acc 0.5955 |

Transfer learning beats the CLIP zero-shot baseline on both tasks (type macro-F1 0.8319 vs 0.7392; colour 0.6661 vs 0.5697).
The `other` class (20 validation images) is statistically weak; see `EVALUATION_REPORT.md`.

## Documents
1. [M3_TECHNICAL_DOCUMENTATION.md](M3_TECHNICAL_DOCUMENTATION.md) - full technical description
2. [MODEL_CARD.md](MODEL_CARD.md) - purpose, data, performance, limits
3. [EVALUATION_REPORT.md](EVALUATION_REPORT.md) - validation vs test, per-class tables, calibration, errors
4. [INFERENCE_AND_INTEGRATION_GUIDE.md](INFERENCE_AND_INTEGRATION_GUIDE.md) - how Member 4 calls the CV module
5. [REPRODUCIBILITY.md](REPRODUCIBILITY.md) - commands, environment, versioning
6. [LATENCY_BENCHMARK.md](LATENCY_BENCHMARK.md)
7. [M3_HANDOFF_CHECKLIST.md](M3_HANDOFF_CHECKLIST.md)
8. [ARTIFACT_MANIFEST.md](ARTIFACT_MANIFEST.md) - regenerated with real sizes/SHA-256 by the build script
9. [requirements_environment.txt](requirements_environment.txt) - the environment that actually produced the results
10. [VERIFICATION_STATUS.md](VERIFICATION_STATUS.md) - written by `tools/verify_numbers.py`

## How the numbers in these documents were checked
Numbers come from the Member 3 handoff report. They are **machine-checked against the real artifacts** (`metrics.json`,
`thresholds.json`, `latency.json`, `train_history.json`) by `tools/verify_numbers.py`; `VERIFICATION_STATUS.md` records the outcome.
Where a statement depends on code that could differ from the reference implementation, it is tagged **Needs verification**.

## Quick start
```powershell
cd project_Depi\m3_cv
python -m pytest -q                                     # 27 tests, synthetic data
python -c "from m3_cv.cv_infer import CVInference; cv = CVInference.from_artifacts('artifacts/full_training'); print(cv.model_version)"
tensorboard --logdir artifacts/full_training/tensorboard
python docs/final_handoff/tools/build_package.py        # verify numbers, refresh manifest, build the zip
```
Note: the metadata directory is literally named `metatdata` (not `metadata`) and is kept as-is everywhere.
Do not upgrade PyTorch / torchvision / torch-directml; see `REPRODUCIBILITY.md`.
