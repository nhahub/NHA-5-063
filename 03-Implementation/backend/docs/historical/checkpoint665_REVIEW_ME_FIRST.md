# Pre-CV checkpoint — 665 tests

This is the tested interim checkpoint, not the final acceptance release. Original inputs remain unchanged. Current regression evidence: `evidence/final_precv/regression.log` (665 passed in 15.05s); HTTP smoke: `evidence/final_precv/smoke.log` (15 assessments, 3 decisions, 3 reopening cases). Real CV and Streamlit are not supplied. Image upload validation, full FRS traceability, final frontend handoff and final documentation remain incomplete. No new human approval is claimed.

## Windows reproduction
From this backend directory in PowerShell:

```powershell
python -m venv .venv
Set-ExecutionPolicy -Scope Process Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-tested.txt
python -m pytest -q tests qa/evaluation
python scripts/smoke_day6.py
$env:SMARTLISTING_PROVIDER_MODE = "REAL_NLP"
$env:SMARTLISTING_STORAGE_MODE = "SQLITE"
$env:SMARTLISTING_SQLITE_PATH = "data/checkpoint-demo.db"
python -m uvicorn app.main:app --port 8000
```

Open http://127.0.0.1:8000/docs. CV remains mock in this configuration. Clean image archives are external.
