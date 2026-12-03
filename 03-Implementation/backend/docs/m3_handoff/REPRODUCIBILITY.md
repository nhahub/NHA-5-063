# Reproducibility Guide

All commands run from `project_Depi\m3_cv` in PowerShell with the project `.venv` active. The metadata folder is spelled `metatdata`.

## 1. Environment
See `requirements_environment.txt`. Python 3.12.10, torch 2.4.1+cpu, torchvision 0.19.1+cpu, torch-directml 0.2.5.dev240914, transformers 4.56.1,
scikit-learn 1.9.1, pandas 3.1.1, numpy 2.5.5, tensorboard 2.21.0. Hardware: Lenovo i7-13620H, 16 GB RAM, Intel iGPU (DirectML, no NVIDIA GPU).
**Do not upgrade torch, torchvision or torch-directml**: they are a matched set and the trained model, CLIP workaround and checkpoint loader were validated on it.
Capture the exact set with `pip freeze > requirements_frozen.txt`.

## 2. Commands (in pipeline order)
```powershell
# 0. tests (synthetic data)
python -m pytest -v

# 1. data gate: disjoint ids, exact-duplicate audit, class counts, quality thresholds (train only)
python -m m3_cv.audit_data --train-csv ../data/metatdata/train.csv --val-csv ../data/metatdata/val.csv `
  --test-csv ../data/metatdata/test.csv --image-root ../data/images --out artifacts/full_training

# 2. training (reported run; about 5.3 h on this laptop)
python -m m3_cv.train_transfer --train-csv ../data/metatdata/train.csv --val-csv ../data/metatdata/val.csv `
  --image-root ../data/images --out artifacts/full_training --backbone mobilenet_v3_small --img-size 128 `
  --epochs 8 --freeze-epochs 1 --batch-size 8 --workers 0 --patience 4 --min-delta 0.001

# 3. CLIP baseline (validation and test; same fixed prompts)
python -m m3_cv.clip_baseline --csv ../data/metatdata/val.csv  --image-root ../data/images --out artifacts/full_training/clip_val.npz  --batch-size 8
python -m m3_cv.clip_baseline --csv ../data/metatdata/test.csv --image-root ../data/images --out artifacts/full_training/clip_test.npz --batch-size 8

# 4. calibration + threshold freeze (validation only) - DO NOT RE-RUN after looking at test results
python -m m3_cv.calibrate --artifacts artifacts/full_training

# 5. final test evaluation - run ONCE
python -m m3_cv.evaluate --test-csv ../data/metatdata/test.csv --image-root ../data/images `
  --artifacts artifacts/full_training --clip-test artifacts/full_training/clip_test.npz

# 6. latency
python -m m3_cv.latency --artifacts artifacts/full_training --images <5 image paths> --n 30

# 7. TensorBoard
tensorboard --logdir artifacts/full_training/tensorboard
```
Flags `--patience`, `--min-delta` and the TensorBoard logging belong to the locally modified `train_transfer.py` (**Needs verification** against the file).

## 3. Versioning
- Weights: SHA-256 of `best.pt` (prefix `ebf284f0` forms the model version). The full 64-character hash is in `thresholds.json`, `train_history.json`
  and `ARTIFACT_MANIFEST.md`.
- Thresholds: `thresholds.json` (`version = thr-ab7d0b5c`, frozen UTC time, hashes of weights and validation logits). `evaluate.py` and `CVInference.from_artifacts`
  both refuse a weights/threshold hash mismatch.
- Test lock: `test_eval_record.json` stores the first test evaluation time and threshold version; a different threshold version is refused unless `--acknowledge-retune` is passed.
- Code identity: `run_config.json` shows `git: unknown`. Use the per-file SHA-256 table in `ARTIFACT_MANIFEST.md`; initialise a git repository before any future run.
- Seed: 42 (data sampling, quality fit). Splits are fixed by the CSVs.

## 4. Limitations to reproducibility
1. DirectML kernels are not guaranteed to be bit-deterministic and some operators fall back to CPU, so retraining can give slightly different metrics. The reported results are
   tied to the stored checkpoint, not to the command.
2. Retraining invalidates the thresholds: re-run calibration, create a new threshold version and re-evaluate. Running a new test evaluation is a new experiment and must be declared.
3. Image paths in the CSVs are environment-specific; images are resolved by product id under `--image-root`.
4. The dataset (Kaggle Fashion Product Images Small) is not redistributed here; the cleaned CSVs and the quarantine list define the exact rows.
5. Package versions other than those listed were not recorded (safetensors, pytest, scipy, pillow, matplotlib): run `pip freeze`.
