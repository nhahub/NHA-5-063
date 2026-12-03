> **Latest pre-CV integration:** see [PRE_CV_INTEGRATION.md](docs/PRE_CV_INTEGRATION.md) for current dataset, QA, verification and outstanding M3/M5 work. Older sections below describe the Day 6 base.

# SmartListing Copilot — Day 6 cumulative backend

**Real lexicon-based NLP + real deterministic canonical mismatch + real SQLite + explicit MOCK CV.** Mixed response mode is STUB; real image/model evaluation is BLOCKED. No external publication. No trained NLP model. Existing Day 1–5 code/tests preserved. The FRS and plan remain reference requirements, not proof of implementation. See `docs/DAY6_IMPLEMENTATION_REPORT.md` and `docs/KNOWN_LIMITATIONS.md`.

## Windows PowerShell (from extracted archive root)

```powershell
cd .\smartlisting-copilot\backend
python -m venv .venv
# If activation is blocked: Set-ExecutionPolicy -Scope Process Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-tested.txt
$env:SMARTLISTING_PROVIDER_MODE = "REAL_NLP"
$env:SMARTLISTING_STORAGE_MODE = "SQLITE"
$env:SMARTLISTING_SQLITE_PATH = "data/day6-demo.db"
python -c "from app.repositories.sqlite_repository import SqliteRepository; r=SqliteRepository('data/day6-demo.db'); print(r.schema_version()); r.close()"
python -m uvicorn app.main:app --port 8000
```

In another PowerShell terminal in backend (activate the same venv if needed):

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Start-Process "http://127.0.0.1:8000/docs"
$r = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/assess -ContentType "application/json; charset=utf-8" -Body (Get-Content examples\day6\clean.json -Raw -Encoding utf8)
$r | ConvertTo-Json -Depth 20
Invoke-RestMethod http://127.0.0.1:8000/review-queue
```

For mismatch and seller decision, use an example that returns a suggestion (inspect sample filenames and actual smoke JSON). In this example `category_mismatch.json` is the mismatching type scenario; use the returned suggestion ID, not a copied ID. See Swagger schema and evidence JSON for EDIT and IGNORE. A fresh demo DB avoids pre-existing decisions.

```powershell
$m = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/assess -ContentType "application/json; charset=utf-8" -Body (Get-Content examples\day6\category_mismatch.json -Raw -Encoding utf8)
$id = $m.listing_id
$sid = $m.suggested_fixes[0].suggestion_id
$body = @{decision_id=[guid]::NewGuid().ToString();listing_id=$id;suggestion_id=$sid;choice="ACCEPT";decided_at=[DateTimeOffset]::UtcNow.ToString("o")} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/listings/$id/decisions" -ContentType "application/json" -Body $body
```

Stop Uvicorn with Ctrl+C, restart with the same environment/database, then GET `/listings/$id`, GET `/review-queue`, and replay the identical `$body` (201, replay=true). This is an append-only seller decision, not a published edit. Full smoke script automatically exercises all three choices and restart.

## Reproduce tests and evidence

```powershell
# Clear overrides for historical default-mode regression fixtures
Remove-Item Env:\SMARTLISTING_PROVIDER_MODE,Env:\SMARTLISTING_STORAGE_MODE,Env:\SMARTLISTING_SQLITE_PATH -ErrorAction SilentlyContinue
python -m pytest -q tests qa/evaluation
python -m pytest -q tests/test_day6_integration.py
python -m pytest -q tests -k sqlite
python -m pytest -q qa/evaluation
python scripts\generate_examples.py --check
python scripts\validate_examples.py
python scripts
un_scenarios.py
python scripts\validate_canonical_data.py --mapping-dir data/mapping --processed-dir data/processed --output evidence/day6_mapping_audit.json
python qa\create_manifest.py --data-dir data/processed --type-column master_5 --output evidence/day6_split_manifest.csv
python qa\audit_splits_labels.py evidence/day6_split_manifest.csv --output evidence/day6_split_label_audit.json
python scripts\audit_day6_data.py
python scripts\smoke_day6.py
```

The stricter data audit intentionally exits 1 because six composite source records cannot reconcile with supplied mapping. No CSV changed. `smoke_day6.py` uses temporary SQLite and actual HTTP; it may overwrite its evidence logs when rerun. Windows commands reviewed, not executed; all supplied actual evidence generated on Linux. No raw images or CV weights supplied.

## Layout

`app/` production backend; `tests/` original and new tests; `qa/` independent M6 checks; `contributions/` archived M1 originals and compatibility evidence; `data/` exact M2 CSVs plus logical snapshot of original Day 5 DB; `examples/day6/` actual smoke inputs; `scripts/` reproduction utilities; `evidence/` measured results; `docs/` current guides and historical reports. Legacy examples intentionally retain stub contracts. Day 5 historical README is archived in docs; current setup is this README. See `docs/PROVIDER_CONFIGURATION.md`, `docs/NLP_INTEGRATION_GUIDE.md`, `docs/INDEPENDENT_QA_HANDOFF.md`, `docs/CV_INTEGRATION_GUIDE.md` for owner handoffs.
