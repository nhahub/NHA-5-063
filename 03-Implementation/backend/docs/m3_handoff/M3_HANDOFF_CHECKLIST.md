# M3 Handoff Checklist

Legend: [x] completed and evidenced; [ ] pending; [?] needs verification.

## A. Member 3 work
- [x] Exact-duplicate quarantine applied; 0 cross-split exact duplicates; test preflight passed (6,460 rows, 0 missing images)
- [x] CLIP zero-shot baseline on validation and test
- [x] MobileNetV3-Small two-head model trained on train only (best average validation macro-F1 0.7591382)
- [x] Temperature scaling, ECE, thresholds fitted on validation; frozen as `thr-ab7d0b5c`
- [x] Image-quality configuration fitted on train only
- [x] `cv_infer.py`: VisualEvidence, real inference, MockCV, UNDETERMINED handling, bad-image handling, benchmark helper
- [x] 27 unit tests passing (synthetic data)
- [x] Final test evaluation run once; evidence package written; `test_eval_record.json` saved
- [x] Latency measured (median 53.78 ms, p95 69.88 ms, 5 images, 30 runs, DirectML)
- [x] Documentation package (this folder)
- [?] `latency.json` device field reads `privateuseone:0`
- [?] Training script options (`--patience`, `--min-delta`) and checkpoint selection rule match the documentation
- [?] `color_rules_eval.py` has not been run; no result is claimed for the colour verifier
- [?] Architecture / deployment diagram: source is `docs/architecture_cv.mmd`; confirm it is rendered and added to the project diagrams
- [ ] Error analysis of `error_cases.csv` against the 6 taxonomy exceptions
- [ ] Near-duplicate audit (614 candidate groups) completed and its effect on test numbers assessed

## B. Artifacts to share with Member 4 (and the team)
`best.pt`, `thresholds.json`, `quality_config.json`, the `m3_cv` package, `requirements_environment.txt`, `INFERENCE_AND_INTEGRATION_GUIDE.md`.
For M6 / audit: `evidence/` (metrics, run_config, predictions, error cases, confusion matrices, summary), `test_eval_record.json`, `latency.json`,
`train_history.json`, `ARTIFACT_MANIFEST.md`. Keep raw datasets and the image ZIP files out of the package.

## C. Instructions for Member 4
1. Install the environment in `requirements_environment.txt` (do not upgrade torch / torchvision / torch-directml) or test the same weights on your CPU wheels.
2. Place `best.pt`, `thresholds.json`, `quality_config.json` in one folder; call `CVInference.from_artifacts(folder)` once at start-up.
3. Map `VisualEvidence` to your Pydantic model; decide how `UNDETERMINED`, `None` confidences, `image_flags` and `extras` are represented.
4. Treat `UNDETERMINED` as "no evidence"; do not raise a mismatch on it, nor on `predicted_type == "other"` alone.
5. Log `model_version` with every response. Never edit thresholds; a new model means a new calibration.
6. Test with `MockCV` first, then with real images including a corrupt file and a tiny image.

## D. Integration responsibilities (not Member 3)
API endpoints and schema, concurrency / batching, error responses, image upload handling, calling M1 rules, UI display of evidence, deployment, load testing.
**CV -> API integration is pending; nothing in this package proves it is complete.**

## E. Outstanding coordination points
- Confirm the 95% (type) and 85% (colour) selective-accuracy targets with the team; colour on test (0.8441) is below 0.85.
- Agree on the vocabulary normalisation between seller claims and CV labels (M1).
- Decide whether quality flags should influence routing in M4/M1.
- Decide what to do about the weak `other` class (rule, review queue, or more data).
- Initialise git so future runs record a code revision.
