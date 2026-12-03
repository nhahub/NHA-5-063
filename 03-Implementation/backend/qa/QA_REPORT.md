# SmartListing Copilot — Member 6 QA Report

**Scope:** Updated processed data and split/label audit only. **Status:** Basic audit PASS.  
**Approved classification target:** `master_5` (five classes).  
**Dataset:** Updated files supplied by Member 2 (Samah); no original source file was modified.

## Work performed

1. Compared the newly provided processed CSVs against the prior CSV versions by `id` and column values.
2. Regenerated `qa/split_manifest.csv` using `master_5` as `label_type` and `colour_family` as `label_color`. The original split assignments were preserved.
3. Executed the project's `audit_splits_labels.py` against the new manifest.
4. Independently verified the set of `label_type` values is exactly the five approved classes.

## Old vs new processed data

- **Train:** 31,093 records; no IDs or cell values changed.
- **Validation:** 6,663 records; exactly one record changed (`id=40826`): `master_5` changed from `home` to `other`, and `canonical_group` from `home - other` to `other - other`.
- **Test:** 6,663 records; no IDs or cell values changed.
- No records added or removed in any split.

## Actual audit results

- **Status:** PASS
- **Rows / unique product IDs:** 44,419 / 44,419
- **Split counts:** Train 31,093; Validation 6,663; Test 6,663
- **Reported issues:** 0; blocking issues: 0
- **Product-ID cross-split leakage:** 0 detected
- **Missing IDs or type/color labels:** 0 detected
- **Approved type classes:** exactly 5 — `apparel`, `accessories`, `footwear`, `personal care`, `other`

## Class distribution

| Class | Train | Validation | Test | Total |
|---|---:|---:|---:|---:|
| apparel | 14,952 | 3,254 | 3,186 | 21,392 |
| accessories | 7,904 | 1,669 | 1,701 | 11,274 |
| footwear | 6,484 | 1,375 | 1,360 | 9,219 |
| personal care | 1,659 | 345 | 399 | 2,403 |
| other | 94 | 20 | 17 | 131 |

**LIMITED SUPPORT — `other` (confirmed across all splits):** Train **94 / 31,093 (0.302%)**, Validation **20 / 6,663 (0.300%)**, Test **17 / 6,663 (0.255%)**; overall **131 / 44,419 (0.295%)**. This is a *dataset coverage limitation*, not a measured model failure. A single additional missed `other` example changes its test recall by approximately **5.88 percentage points** (1/17), all else equal. Interpret per-class precision/recall/F1 for `other` cautiously; publish support counts alongside scores, and avoid unsupported performance claims. **No predictions or model metrics have been computed.**

**Evaluation protocol status:** Drafted in `qa/evaluation/EVALUATION_PROTOCOL_MASTER5.md`. Metrics and evaluator scripts copied from the earlier M6 evaluation package for inspection; **not yet validated against real model outputs**. Existing evaluator does not currently enforce the five-class vocabulary, validate gold IDs against the frozen test manifest, or prove threshold record integrity; those remain gates before real evaluation.

**Backend compatibility status (updated 2026-11-22):** Day 5 SQLite backend was provided and independently retested. From the extracted backend working directory, the full `tests` suite plus the seven M6 Day 5 independent tests reported **461 passed**. This replaces the outdated Day 2 blocked status. This is backend behavior/persistence testing, not real-model accuracy evaluation. See `qa/evaluation/DAY5_SQLITE_INDEPENDENT_QA_RESULTS.md`.

## Scope limitations and pending work

- **Image Integrity Verification: NOT PERFORMED.** Image files were not provided/mounted in the required image root, so file existence, readability, corruption, and near-duplicate image leakage have not been verified. Existing `image_path` values refer to the original Colab environment.
- The audit checks presence and split consistency of labels, **not** whether a human verified that each image matches its labels.
- Split freeze provenance/date and potential test-set reuse cannot be established from these CSV files alone.
- **Real model evaluation: NOT PERFORMED.** Awaiting actual CV and NLP predictions, approved validation-only thresholds, and model-version provenance from the respective teammates.
- Synthetic fixtures are separate from the original processed split manifest and were not used for this audit.

## Reproduction

From the package root:

```bash
python qa/create_manifest.py --data-dir data/processed --type-column master_5 --output qa/split_manifest.csv
python qa/audit_splits_labels.py qa/split_manifest.csv --output qa/split_label_audit.json
```

The scripts use the Python standard library only. `split_label_audit.json` contains the complete machine-readable audit result.

## Input SHA-256 hashes

- `train.csv`: `3aea565183060599939ebaa2e4a84743e8956e41324d3ed85a3e2f56156e5e90`
- `val.csv`: `cb338b0588c14437266e148483c0f05bb7cc497913ea7ec58758278bc07deff3`
- `test.csv`: `b2caaf6d8933d064a81418c73300b64146a62453d697933e629d3d8a40922ad2`

## Current verification update — 2026-11-22

- **Backend Day 5:** `461 passed` for backend `tests/` plus the seven Member 6 independent tests, executed with pytest on the supplied Day 5 source. The previously reported `94 passed` was a narrower earlier run; do not compare these counts as the same test selection.
- **Evaluation/data unit tests:** `17 passed` (9 existing evaluation tests, 3 data/protocol tests, and 5 new manifest-gate tests).
- **Approved type vocabulary:** `master_5` = `apparel`, `accessories`, `footwear`, `personal care`, `other`. The evaluator now passes these five classes explicitly to `classification_metrics` for `cv_type` and requires `--test-manifest` to check test IDs and gold labels.
- **Limited support:** `other` = 94 train, 20 validation, 17 test. Per-class metrics must always show support and be interpreted cautiously.
- **Not performed:** image integrity checks; real CV/NLP model evaluation; threshold freeze approval; end-to-end tests with real models.
- **Known limits:** model prediction origin and signed-off threshold record cannot be cryptographically authenticated by the current evaluator; NLP gold annotation and missing/unknown policy require agreement; the five-class CV check is not a substitute for manual image-label verification.
