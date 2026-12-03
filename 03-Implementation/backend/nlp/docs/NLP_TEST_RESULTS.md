# NLP test evidence

Fresh Linux Python 3.13.5; pinned runtime package versions in `evidence/completion/environment.json`. Baseline 583 passed (21.46s). Targeted `python -m pytest -q tests/test_three_member_nlp.py tests/test_three_member_mock_fixtures.py qa/evaluation/test_release_gate.py` -> 59 passed (0.32s). QA-targeted suite additionally 11 passed (0.68s). Final regression `python -m pytest -q tests qa/evaluation` -> 653 passed in 20.49s, zero failed/skipped reported. Logs in `evidence/completion/`.

Actual extracted/canonical Pydantic outputs and MismatchReport for 26 mock fixtures are in `nlp_sample_outputs.json`; source-span substring checks and actual NLP provider execution verified. API test exercises Arabic lipstick fix and SQLite. Deterministic synthetic comparison results are not NLP/model accuracy: 8,730 rule fixtures, 12,219 scoped checks, zero errors, 878 mapping-only fixtures excluded. No real claim metrics without independently approved title claims.
