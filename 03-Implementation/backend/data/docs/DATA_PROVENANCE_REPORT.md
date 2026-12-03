# Data provenance and reproducibility

Original source archives: `processed-20261128T125417Z-1-001.zip`, `mapping-20261128T125426Z-1-001.zip`, `manual_test_set-20261128T125437Z-1-001.zip`, `train.zip`, `val.zip`, `test.zip`. Source identity and SHA-256 inventory: `evidence/completion/source_inventory.json`. Source archive paths and timestamps are provenance only. The original Kaggle dataset license/source claim is carried from project documentation; original acquisition and split-generation notebook were not supplied and were not independently authenticated.

Original processed CSVs preserved at `data/source_original/`. Raw image archives remain external; no source image bytes modified. Frozen cleaned CSVs and hash manifests at `clean/`. Original synthetic fixture file at `data/Synthetic Match - historical unscoped.csv`; derived scoped fixture audit at `synthetic/`. Original manual working set at `data/manual_test_set/`, prior approved derivative at `review/manual_approved_M4.csv`; original fields preserved except historical derived admission/final_label changes; original file itself untouched. Current manual approval remains the user's M4 attestation, not M6's personal review.

Re-executed raw-image audit checked every one of 44,419 JPEGs and SHA-256, decoded RGB, exact ZIP image membership, metadata joins, full duplicate-group quarantine, and unchanged retained records. The source archives each contain a `desktop.ini` file; these three non-image members are not product images. No missing or extra JPEGs. `evidence/completion/data_audit.json` records actual results; no need to infer integrity from an old report. Source metadata comparison confirmed all kept records unchanged. No global claim that all perceptually similar products have been removed.

## Frozen hashes

| Artifact | SHA-256 |
| --- | --- |
| clean/clean_image_manifest.csv | ee63111fbd0a5b5bf81571a31c487454e0a81b4cf63c8e6081dd69a08d1d408a |
| clean/quarantine.csv | 985388d548f31d5d4fa419ff08d437ec01155da5d3435cd5350bbb7721d825d8 |
| clean/test.csv | a843d6e3d30acfc2d097b8ef41f20dcf0fb899c6418a3b1c9a9073ed2f02d449 |
| clean/train.csv | 86453282c154a9a69401d935246d27cc50c65b85dc13ce7d106724ee3fca3bd7 |
| clean/val.csv | cc9b4153f76f61afcc16b12307cf27e48a2c398529ed946f49453b8caea9b605 |
| qa/split_manifest.csv | d7a59f52c1ebe1605a816a321dfab0ad18b4307b5f2ddde1f2db82dc8fd93821 |
| review/manual_approved_M4.csv | 262d00aea313f95d3812e8e72326209fb6bde3d2858900a6c0dccff41135584f |
| evaluation/validation_reference.csv | 93e9a1862dae879c3f684a9d4727ee364688bd0952dfaadc898f955fd4fc2ab3 |


Versioning: use SHA-256 of `qa/split_manifest.csv` as dataset_version in evaluation inputs; mapping version `cc89b9419c8d`. Original clean CSV bytes and existing M4 approval remain unchanged. Source file inventory includes repeated historical ZIPs/logs; originals are not all re-executed. Only this release's active files enter the runtime.
