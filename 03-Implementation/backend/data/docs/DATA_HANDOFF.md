# M2 data engineering handoff — owner acceptance pending

Use the unified release as the active backend. Original contributions preserved in `contributions/member2_original/repository/`, `data/source_original/`, `data/mapping/`, `data/manual_test_set/` and historical synthetic source. Latest active SQLite migration/repository remains at `app/repositories/`; no schema rewrite. Smoke verified schema version 1, 15 listings, 15 assessments, 30 findings, 5 suggestions, 3 decisions, integrity_check ok, no FK violations.

## Reproduce from original archive folder

```
python -m pip install -r requirements-audit.txt
python scripts/three_member_data_audit.py --source <original-folder>
python synthetic/audit_synthetic.py --archive <original-folder>/processed-20261128T125417Z-1-001.zip --quarantine clean/quarantine.csv --output evidence/completion/synthetic_reproduced
python scripts/verify_three_member_artifacts.py
python qa/evaluation/audit_splits_labels.py qa/split_manifest.csv --output evidence/local_split_audit.json
```

To get clean image ZIPs, copy the previously generated `clean_dataset/train.zip`, `val.zip`, `test.zip` into `clean/`, or run `python scripts/prepare_clean_splits.py --input <original-folder> --output <new-output-folder> --images`. Do not overwrite frozen CSVs with newly generated files. Run `python scripts/verify_clean_images.py` from backend; it checks all archive members and SHA-256 values. Use the clean CSV and relative `archive_member`, not old Colab paths. Large image archives are deliberately separate from release ZIP; original bytes were actually verified in this session.

## Owner review

Confirm six composite gaps, physical product vs Free Gifts, color dominance/packaging rules, residual near-duplicate candidates, and 60-case set (target up to 100 per task plan). Existing M4 approval preserved: 52 category, 32 color, 32 full listing, not additive. `review/owner_review_queue.csv` lists 42 attribute review/hold rows including six new proposed holds on five previously approved cases. M2/M6 must adjudicate new issues; do not overwrite approved labels. Candidate bilingual drafts are not admitted and require source image selection plus human review. Real CV requires training/recalibration on clean splits. No new data or independent human approval implied.
