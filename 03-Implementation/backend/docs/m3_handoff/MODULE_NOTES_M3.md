# Module notes - M3 (Computer Vision & Model Evaluation)

**Owner:** Member 3. **Consumers:** M4 (pipeline), M1 (mismatch rules), M6 (independent audit), M5 (demo).

## What it does
Reads a product image and returns `VisualEvidence`: predicted Master-5 type, colour family, calibrated
confidences, a CLIP type (optional) and image-quality flags. Predictions below the frozen confidence
threshold are returned as `UNDETERMINED` and are never counted as correct.

## Interface (M4 owns the Pydantic schema)
`CVInference.from_artifacts("artifacts").predict(image, listing_id)` -> dict with `listing_id, predicted_type,
predicted_color, type_confidence, color_confidence, clip_type, image_flags[], model_version`.
`extras` (raw top-1 values, optional dominant-colour cross-check) sits outside the contract and may be ignored.
Bad or missing images never raise: result is `UNDETERMINED` + `IMAGE_UNREADABLE`.
`MockCV` gives deterministic stubs when no weights are available.

## Protocol guarantees
- Trained on `train` only; best epoch and temperature/thresholds chosen on `val` only.
- `thresholds.json` is hash-linked to the weights and to the validation logits and is frozen before the test run.
- `evaluate` refuses to run if the weights changed after freezing, and refuses new thresholds after a test
  evaluation unless `--acknowledge-retune` is passed (then it is flagged in `run_config.json`).
- Synthetic fixtures and the manual set are reported separately; neither is mixed into the test split numbers.

## Known limitations (state these in the report)
- Type target is `master_5` (five broad classes), not the finer `canonical_group`.
- `other` is tiny (94 train / 20 val / 16 test): per-class results for it are statistically weak.
- `unknown` and `multi` colours are excluded from colour training and evaluation.
- Source images are small (about 60x80), so blur and resolution thresholds are data-fitted, not absolute.
- Six taxonomy exceptions and 614 near-duplicate candidate groups from the 28 Nov audit are still open.
- The rule-based dominant-colour check is a verifier, not a classifier; its accuracy is measured on val.
