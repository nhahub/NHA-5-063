# Frozen clean dataset contract

Scope: Fashion Product Images Small only. Existing M4 user-attested approval in `approval_M4.json`; new mapping and independent QA questions remain pending. Dataset version = SHA256 of `qa/split_manifest.csv`: `d7a59f52c1ebe1605a816a321dfab0ad18b4307b5f2ddde1f2db82dc8fd93821`. Image manifest SHA256: `ee63111fbd0a5b5bf81571a31c487454e0a81b4cf63c8e6081dd69a08d1d408a`. Mapping version: `cc89b9419c8d`. `clean/train.csv`, `val.csv`, `test.csv` preserve original retained metadata; `qa/split_manifest.csv` uses `validation` rather than `val`. Never resplit, relabel or tune on the test set. Original image archives are not in release; use existing external clean ZIPs with members `train/<product_id>.jpg`, `val/<product_id>.jpg`, `test/<product_id>.jpg`, exact membership in image manifest. Historical Colab paths in metadata are provenance, not runtime filesystem paths; resolve via manifest `archive_member`.

| Class | Train | Validation | Test |
| --- | --- | --- | --- |
| accessories | 7889 | 1663 | 1693 |
| apparel | 14620 | 3066 | 2995 |
| footwear | 6484 | 1374 | 1359 |
| personal care | 1656 | 344 | 397 |
| other | 94 | 20 | 16 |

Totals: 30,743 train; 6,467 validation; 6,460 test; 43,670 total. Exact cross-split duplicate groups in original: 334; all 749 members quarantined (350/196/203). Clean exact and decoded-pixel cross-split duplicate groups: zero in source-byte audit. Equal dHash screening: 614 cross-split groups, 2,201 candidate rows; not confirmed near duplicates and not proof of no other near duplicates. Minority `other`: only 94/20/16; report support and uncertainty. `data/mapping/target_labels.csv` is the exact type index order. Color vocabulary in CANONICAL_MAPPING_SPECIFICATION.md; no invented color index order.

Frozen file SHA256 values:

| File | SHA256 |
| --- | --- |
| clean/clean_image_manifest.csv | ee63111fbd0a5b5bf81571a31c487454e0a81b4cf63c8e6081dd69a08d1d408a |
| clean/quarantine.csv | 985388d548f31d5d4fa419ff08d437ec01155da5d3435cd5350bbb7721d825d8 |
| clean/test.csv | a843d6e3d30acfc2d097b8ef41f20dcf0fb899c6418a3b1c9a9073ed2f02d449 |
| clean/train.csv | 86453282c154a9a69401d935246d27cc50c65b85dc13ce7d106724ee3fca3bd7 |
| clean/val.csv | cc9b4153f76f61afcc16b12307cf27e48a2c398529ed946f49453b8caea9b605 |

External image verification: `python scripts/verify_clean_images.py --images <clean ZIP directory>`. Original image/metadata audit: `python scripts/three_member_data_audit.py --source <original source directory> --output evidence/local_data_audit.json` (install requirements-audit.txt; source must contain original train/val/test ZIPs and processed metadata ZIP). Keep train/validation/test archives separate and immutable.
