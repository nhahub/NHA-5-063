# SmartListing Copilot — unified pre-CV release

Use this release as the cumulative active baseline. Real rule-based NLP, deterministic mismatch, FastAPI and SQLite are integrated. CV remains mock. No real model metrics or final human QA signoff are claimed.

## Run from backend directory
```
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux: source .venv/bin/activate
python -m pip install -r requirements-tested.txt
python -m pytest -q tests qa/evaluation
python qa/evaluation/manual_evaluate.py
python scripts/smoke_day6.py --output evidence/local_http_smoke.json
```
For PowerShell server:
```
$env:SMARTLISTING_PROVIDER_MODE = "REAL_NLP"
$env:SMARTLISTING_STORAGE_MODE = "SQLITE"
$env:SMARTLISTING_SQLITE_PATH = "data/release-demo.db"
python -m uvicorn app.main:app --port 8000
```
Open http://127.0.0.1:8000/docs. Fresh SQLite database is created/migrated at runtime. Use separate terminal for tests.

## Data audit
Install `requirements-audit.txt` in the isolated environment for image audits. Original image/metadata ZIPs are not embedded; keep them in the existing source folder. Existing clean train/val/test image ZIPs can be copied into `clean/` and checked with `python scripts/verify_clean_images.py`. Source archive audit: `python scripts/three_member_data_audit.py --source <original-folder>`. Cross-role metadata and rule checks: `python scripts/verify_three_member_artifacts.py`. Do not overwrite frozen labels or owner review registers. See data/docs/DATA_HANDOFF.md.

## Evaluation
Use qa/docs/EVALUATION_READINESS_REPORT.md for official commands and the new release templates. Legacy preparation scripts/templates/reports are historical; they are not substitutes for release gates. The existing M4 approval is preserved. Six new attribute review requests require human adjudication before official manual scoring; title claim gold also requires approval. No real CV or Streamlit delivered. See docs/THREE_MEMBER_COMPLETION_MATRIX.md and qa/docs/QA_SIGNOFF_CHECKLIST.md. Member handoffs are review copies, not competing codebases.

Fresh execution: 653 passed in 20.49 s; HTTP smoke 15/15 assessments, 3/3 decisions and 3/3 reopen cases. See evidence/completion for raw logs. SHA256SUMS.txt covers packaged files; verify before modifying them. Historical evidence retained separately. No nested ZIPs, caches, virtual environments or demo databases included.
