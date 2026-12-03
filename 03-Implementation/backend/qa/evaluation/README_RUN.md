# Run QA checks

From the package root:

```bash
python qa/create_manifest.py --data-dir data/processed --type-column master_5 --output qa/split_manifest.csv
python qa/audit_splits_labels.py qa/split_manifest.csv --output qa/split_label_audit.json
PYTHONPATH=qa/evaluation pytest -q qa/evaluation/test_independent_evaluation.py qa/evaluation/test_master5_protocol.py qa/evaluation/test_cv_type_manifest_gate.py
```

To test Day 5, extract the supplied backend separately, install its requirements, and from its `backend` directory run:

```bash
PYTHONPATH=. pytest -q tests /path/to/qa/evaluation/test_member6_independent_day5.py
```

For future **approved** CV type predictions only (requires signed-off validation thresholds and real predictions):

```bash
python qa/evaluation/evaluate_predictions.py predictions.csv --task cv_type --test-manifest qa/split_manifest.csv --freeze-record approved_thresholds.json --output cv_type_results.json
```

Do not treat mock/stub predictions as real model evidence.
