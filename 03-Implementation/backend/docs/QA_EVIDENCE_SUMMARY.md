> **PreCV historical baseline.** Current REAL implementation, evidence and partial M4 decisions: [REAL_MULTIMODAL_RELEASE.md](REAL_MULTIMODAL_RELEASE.md). Current frontend wiring: [FRONTEND_REAL_HANDOFF.md](FRONTEND_REAL_HANDOFF.md). Earlier CV-pending statements and counts below are retained for audit, not current status.

# QA evidence summary

Current executed Linux regression: `python -m pytest -q tests qa/evaluation` **697 passed in 15.63s**, zero failed/skipped reported; pytest configuration suppresses DeprecationWarning, not a clean-deprecation claim. `regression_candidate.log`. Prior intermediate failed test logs retained (`regression_candidate_initial.log`: two failures caused by test fixture using alphabetical rather than authoritative type index order, and eager mapping version access bypassing failure-boundary injection; fixed without deleting tests). `regression_upload_initial.log` and `upload_targeted_initial.log` preserve earlier new-test failures; corrections preserved. 653 baseline and 665 checkpoint logs remain historical. New code tested on Linux only; user's separate Windows checkpoint 665 result 27.37 s with UTF-8 fix, successful startup, smoke and clean images. Do not conflate platforms/versions.

- `smoke_candidate.log`, `http_smoke_candidate.json`: actual loopback Uvicorn, 15/15 assessments, 3/3 decisions, 3/3 reopen, upload 201, corrupt 422, OpenAPI 200, decision history and DB integrity.
- `contract_examples_candidate.log`: 61/61 contract example checks; live OpenAPI includes new endpoints.
- `nlp_conformance_candidate.log`: real deterministic NLP provider conforms over 20 sample listings.
- `data_audit.json` / `data_audit.log`: actual source-byte verification, 44,419 decoded, 43,670 clean; hash recheck `frozen_data_recheck.json`.
- `split_audit_candidate.log`: PASS, zero issues. `cross_role_candidate.log`: PASS_WITH_REVIEW_REQUESTS, 12,219 scoped rule checks, zero errors; 6 unresolved human requests.
- `manual_candidate.log`: 52 category, 32 color, 32 full, preparation only.
- `environment_candidate.json` and `pip_check_candidate.log`: host Linux has unrelated moviepy requiring Pillow<12 while project uses Pillow 12.3.0; global pip check not clean; run in isolated venv. Prior user's Windows venv pip check passed before Pillow was added; not evidence for new dependencies.
- `timing_candidate.json`: measured internal pipeline only; real CV/frontend timing pending.
- `real_cv_smoke_help.log`: template CLI parses; real model positive smoke blocked.

All evidence paths above relative to `evidence/final_precv/`. Automated independent-style QA is not independent human signoff. No final real inference metrics. Current release candidate must be verified after human policy changes and in target Windows environment.
