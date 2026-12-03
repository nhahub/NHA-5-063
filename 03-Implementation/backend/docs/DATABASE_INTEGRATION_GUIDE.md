# SQLite integration and Windows PowerShell guide

From the `backend` folder in VS Code PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:SMARTLISTING_STORAGE_MODE = "SQLITE"
$env:SMARTLISTING_SQLITE_PATH = ".\data\smartlisting.db"
python -m pytest -q
python -m pytest -q tests/test_sqlite_repository.py tests/test_sqlite_api_day5.py
python scripts/validate_canonical_data.py --help
python -c "from app.repositories.sqlite_repository import SqliteRepository; r=SqliteRepository('data/smartlisting.db'); print(r.schema_version()); r.close()"
python -m uvicorn app.main:app --reload
```

`SqliteRepository` initializes migration 0001 on first opening and rechecks subsequent opens.

In a separate PowerShell shell:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
$listing = Get-Content examples/api/assess_request.json -Raw
Invoke-RestMethod -Uri http://127.0.0.1:8000/assess -Method Post -ContentType 'application/json' -Body $listing
Invoke-RestMethod http://127.0.0.1:8000/review-queue
Invoke-RestMethod http://127.0.0.1:8000/listings/DEMO-LST-002
```

To submit a decision, use the `suggestion_id` returned by `POST /assess` rather than hard-coding a previous ID, and supply valid JSON with `decision_id`, `listing_id`, `suggestion_id`, `choice` and an offset-aware `decided_at`. `EDIT` additionally needs `edited_text`. Verify database persistence by restarting the server and fetching `/listings/DEMO-LST-002`, or inspect `SqliteRepository.get_seller_decisions()` directly in Python.

`STUB` is the default when environment variables are unset. This guide is not evidence of execution on Windows; verification in this package was on Linux only.
