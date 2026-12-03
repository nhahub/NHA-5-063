# Frozen M3 CV Artifacts

Selected source: `member3/project_Depi/m3_cv/artifacts/full_training`.

- `best.pt`: selected MobileNetV3-Small two-head checkpoint.
- `thresholds.json`: validation-only frozen temperature scaling and confidence thresholds.
- `quality_config.json`: image-quality thresholds fitted from train images.
- `train_history.json`, `latency.json`, `test_eval_record.json`: run metadata.
- `checkpoint_metadata.json`: package metadata and checkpoint hash.

Do not replace weights without creating a new threshold version and a new evaluation record.
The full weights SHA-256 is recorded in `thresholds.json` and `docs/M3_INTEGRATION_AUDIT.md`.
