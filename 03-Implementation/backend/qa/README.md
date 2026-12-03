# Member 6 updated data QA package

Read `QA_REPORT.md` first. `split_manifest.csv` is regenerated from the updated three processed CSVs with `master_5` as the classification label. `split_label_audit.json` is the actual output of the unchanged audit script. The `create_manifest.py` copy has its default `--type-column` set to `master_5` (you can still specify it explicitly). No training or model evaluation was run.
