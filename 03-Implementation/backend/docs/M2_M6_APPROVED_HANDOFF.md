# SmartListing Copilot — M2/M6 consolidated Day 6 handoff

**Status: data and manual evaluation scope approved by M4 (user-attested delegated review, 2026-11-28). Model evaluation and threshold freeze pending.**

## Contents
- `approval_M4.json`: exact approval statement and seven decisions. No M2/M6 signature is fabricated.
- `clean/`: filtered CSVs, SHA256 image manifest, quarantine and report. 43,670 retained; 749 quarantined; train 30,743 / validation 6,467 / test 6,460. Report `images_written:false` describes the server CSV-only generation; Windows evidence shows archives were generated separately. Original images are not bundled.
- `review/`: unchanged AI-assisted visual review, approved derivative, contact sheets, mapping discrepancies, 28 full-listing holds (20 with category-only approval and 8 with neither attribute approved). Original annotation columns remain historical, official scoring uses visual verdicts and per-attribute approvals. Five flagged cases remain held; two restored. Approval is the user's attestation, not a separately authenticated team signature.
- `synthetic/`: 9,608 retained rule fixtures, 157 quarantined, 1,080 original scope disagreements, 878 retained mapping-inconsistency fixtures; not real-model evidence.
- `near_duplicate/`: 614 equal-dHash cross-split candidate groups, 2,201 flagged images, zero exact decoded RGB groups; only 73 images in six manual groups visually compared. No nonzero Hamming search. Remaining candidate groups unresolved; do not claim all visual leakage eliminated.
- `qa/`: M6 evaluator, tests, clean classification manifest, data-only audit. The original all-60 `manual_gate.py` is historical and not applicable to partial per-attribute approval. Current gate is `manual_evaluate.py`. Older QA documents describe prior snapshots.
- `evaluation/`: approved subsets (52 category, 32 color, 32 full), blank predictions for all 60, explicitly pending freeze template. No fabricated predictions or metrics.
- `source_mapping/`: unchanged supplied mappings; six missing composite mapping entries remain pending owner resolution; no new policy applied.
- `evidence/`: actual Windows logs and current rebuilt tests; initial two failed assertions caused by legacy dataset counts, then corrected to clean split counts and original `validation` naming convention.

## Verify from extracted package root (PowerShell)
```powershell
$env:PYTHONPATH = "$PWD\qa\evaluation"
python qa/evaluation/manual_evaluate.py
python -m pytest -q qa/evaluation/test_independent_evaluation.py qa/evaluation/test_master5_protocol.py qa/evaluation/test_cv_type_manifest_gate.py qa/evaluation/test_metrics_regression.py qa/evaluation/test_manual_gate.py qa/evaluation/test_manual_evaluate.py
python qa/audit_splits_labels.py qa/split_manifest.csv --output qa/split_label_audit.json
```
Install pytest if absent. Expected preparation 52/32/32, zero global exact duplicate groups, no metrics. Keep all 60 prediction IDs when running official manual evaluator, even held cases; only approved attributes score. The approved subsets are convenience views, not inputs to replace the full signed CSV.

## Image files and training
Use previously generated `clean_dataset/train.zip`, `val.zip`, `test.zip` from Windows. Extract with split folders intact; use `qa/split_manifest.csv` relative image paths, not legacy Colab paths. To regenerate, from original archive directory run `python <package>/scripts/prepare_clean_splits.py --input . --output clean_dataset_new --images` (output must not exist). Do not train from original folders. Retrain/recalibrate on cleaned training and validation only, keep test isolated. Class `other` has 94 training and 16 test examples; report class-level support and macro F1.

## Final evaluation after M3 delivery
Require actual CV artifacts, versioned real predictions, approved validation-only thresholds, and freeze record binding approved CSV and image manifest hashes. Complete pending template only with actual evidence; do not change status merely to run tests. Use `python qa/evaluation/manual_evaluate.py --predictions actual_manual_predictions.csv --freeze-record approved_thresholds.json --output evaluation/manual_results.json`. For CV type use original evaluator with `--test-manifest qa/split_manifest.csv`; its legacy freeze/provenance checks are weaker than manual adapter, so independently verify model version, manifest hash, real provenance and validation record. Near-duplicate review beyond the seven manual cases and mapping policy remain limitations. No real CV, NLP or end-to-end accuracy is claimed. Manual set is English only. Streamlit integration is outside this handoff.
