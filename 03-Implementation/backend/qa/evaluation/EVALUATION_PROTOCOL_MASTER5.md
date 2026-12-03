> **Historical snapshot.** For current implementation and status, see `docs/EVALUATION_READINESS.md`. Prior counts, configuration, labels and proposed policies below are not current release claims.

# Member 6 — Evaluation Protocol (draft, no model results)

## Scope and approved target
- CV product-type target is `master_5`, exactly: `apparel`, `accessories`, `footwear`, `personal care`, `other`.
- `colour_family` is a separate color-label target; do not force its labels into the five type classes.
- NLP extracted claims and mismatch detection are distinct tasks with their own gold-label definitions. Agree schemas and missing/unknown handling with teammates before evaluation.

## Data provenance and integrity gates
1. Use Samah's updated `train.csv`, `val.csv`, `test.csv` and the approved `master_5` manifest. Keep source files unchanged; record hashes, class counts and IDs.
2. Verify product-ID separation and missing labels. Existing split audit passed; **image integrity, label correctness, near-duplicate leakage, split freeze provenance and test reuse are NOT verified**.
3. Verify the prediction file's `product_id` belongs to the frozen test split and that its `gold` equals the authoritative test `master_5` for `cv_type`. The updated `evaluate_predictions.py` performs this check for `cv_type` when given `--test-manifest`.
4. Check complete coverage and missing/duplicate IDs; report exclusions rather than silently dropping predictions. Require actual model version, origin and `is_stub=false` backed by evidence.
5. Choose and freeze thresholds on validation only; require approved record before held-out test evaluation. Never select thresholds or model settings based on test outcomes.

## Metrics
- CV type: 5×5 confusion matrix in fixed order `apparel`, `accessories`, `footwear`, `personal care`, `other`; accuracy, macro-F1, per-class precision/recall/F1 and **support**. Report limited support for `other` (94 train, 20 validation, 17 test).
- CV color: separate color vocabulary and confusion matrix/accuracy/macro-F1/per-class support.
- NLP type/color: evaluate extracted claims against separately validated gold annotations; distinguish absent claims, abstentions, Arabic/English and malformed outputs. Do not treat missing claims as automatic correct predictions.
- Mismatch: positive class `MISMATCH`; TP, FP, FN, TN, precision, recall, F1 and false-positive rate. Explicitly decide handling of `MISSING`, `UNKNOWN`, `UNDETERMINED` and severity before collapsing to binary.
- Confidence: ECE only when probabilities represent comparable calibrated prediction confidence; specify bins, source and sample counts.
- Separate manual, synthetic and real-labeled results. Never present synthetic scores as independent real-world evidence.

## Script review (existing implementation)
- `metrics.py`: `classification_metrics` computes confusion matrix, accuracy, macro-F1 and per-class scores; `binary_metrics` computes mismatch counts and FPR; `expected_calibration_error` bins confidences. **It infers labels from observed rows unless explicit `labels` are passed**, so a class absent from predictions/gold can be omitted from macro-F1. Pass all five labels for `cv_type` in an updated evaluator.
- `evaluate_predictions.py`: validates required columns, test split, provenance, stub flag, duplicate IDs and model version, then groups by origin. It requires a threshold freeze JSON in CLI. **It now enforces five type labels, verifies CV type gold against a supplied test manifest, and requires complete test coverage for `real_labeled` CV type predictions. It still does not validate binary vocabulary or cryptographically authenticate threshold approval.** Do not run as final evidence until these gates are addressed.
- `test_independent_evaluation.py`: nine small unit tests on metric arithmetic and basic input rejection; not a substitute for the latest backend integration tests.

## Current execution state
**Protocol prepared; real-model execution pending.** No real CV/NLP predictions received; no real model evaluation performed. Image integrity verification remains pending. Day 5 SQLite backend supplied; full backend plus seven M6 tests: 461 passed. No real model predictions supplied.
