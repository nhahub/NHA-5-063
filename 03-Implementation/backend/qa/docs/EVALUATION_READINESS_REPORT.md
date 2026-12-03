> **Historical snapshot.** For current implementation and status, see `docs/EVALUATION_READINESS.md`. Prior counts, configuration, labels and proposed policies below are not current release claims.

# Evaluation readiness report

Status: executable preparation, real CV and final human adjudication pending. Dataset version `d7a59f52c1ebe1605a816a321dfab0ad18b4307b5f2ddde1f2db82dc8fd93821`. Canonical mapping `cc89b9419c8d`. `qa/split_manifest.csv` matches clean CSV and image hash manifest across all 43,670 rows. Frozen validation-only reference exported to `evaluation/validation_reference.csv` (6,467 rows). Both CV Type and Color templates include all 6,460 test IDs. Separate manual mismatch template covers all 60 case IDs with attribute-specific reference masks. Full listing template mirrors attribute predictions; no double-counting. NLP title claims have separate candidate reference and approval contract.

## Evaluators and checks

- `qa/evaluation/metrics.py`: accuracy, per-class precision/recall/F1, macro-F1, confusion matrix, ECE; binary mismatch TP/FP/FN/TN, FPR, coverage and abstention. Hand-calculated fixtures in legacy and new tests.
- `evaluate_predictions.py` official CLI now uses `release_gate.py`: explicit non-stub real_labeled provenance, complete unique frozen test coverage for both CV tasks, exact canonical gold labels and model version, dataset SHA-256, declared class order, numeric [0,1] confidence and validation-only freeze tied to actual validation reference hash. UNDETERMINED is an output-only confusion column; macro-F1 denominator is the canonical classes; coverage and covered calibration separately reported. Lower-level historical `evaluate()` remains available for synthetic unit fixtures, not official inference.
- `manual_evaluate.py`: checks all manual IDs, source IDs, explicit is_stub=false, dataset version, manual provenance, ground truth/image manifest hashes, validation freeze and new QA review-signoff digest. Outputs attribute-level covered/strict scores, separate MISSING and UNDETERMINED, full listing exact-both and any-mismatch metrics and errors. New review requests must be adjudicated before final manual results.
- `evaluate_reviewed_claims.py`: runs actual NLP only against separately approved title gold; per language/attribute precision, recall, F1, exact claim accuracy and coverage. Wrong present value counts FP+FN; absent is not abstention. Refuses pending claim gold. No confidence fabricated for deterministic NLP.
- `audit_splits_labels.py`: fresh PASS, zero issues, 43,670 unique records. Enhanced `scripts/three_member_data_audit.py` and `verify_three_member_artifacts.py` independently check source membership, hashes and canonical fields.

## Commands (after real inputs and approvals)

```
python qa/evaluation/evaluate_predictions.py evaluation/cv_type_predictions.csv --task cv_type --test-manifest qa/split_manifest.csv --freeze-record evaluation/threshold_freeze_APPROVED.json --output evaluation/cv_type_results.json
python qa/evaluation/evaluate_predictions.py evaluation/cv_color_predictions.csv --task cv_color --test-manifest qa/split_manifest.csv --freeze-record evaluation/threshold_freeze_APPROVED.json --output evaluation/cv_color_results.json
python qa/evaluation/manual_evaluate.py --predictions evaluation/manual_predictions.csv --freeze-record evaluation/threshold_freeze_APPROVED.json --qa-signoff evaluation/qa_review_signoff_APPROVED.json --output evaluation/manual_results.json
python qa/evaluation/evaluate_reviewed_claims.py --gold review/nlp_claim_gold_APPROVED.csv --signoff evaluation/nlp_claim_signoff_APPROVED.json --output evaluation/nlp_claim_results.json
```

Fill only from real M3 inference, validation evidence, and accountable human approvals. `threshold_freeze_release_PENDING.json` records actual manifest hashes but blank thresholds/model/class order; no approval. M3 supplies actual model version, weights, preprocessing, calibration procedure, class order, prediction confidences. Numeric threshold placeholders are NOT validated. Gate checks file-level consistency, cannot authenticate a signature or prove that actual training/calibration used correct data. Keep all synthetic metrics separate. No final CV/multimodal metrics generated. `cv_pending.log` and `nlp_claim_pending.log` show actual blocked runs (exit 2).
