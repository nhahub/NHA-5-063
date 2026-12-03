# SmartListing Copilot — Backend (Member 4) — Day 1–4 (contract-first, stub end-to-end, suggestions + review queue)

> **STUB / DEMO MODE.** Contract `1.0.0-draft`. All CV/NLP/mismatch output is deterministic fixture data,
> NOT trained or evaluated model output. Persistence is an in-memory stub (NOT durable).
> This is SmartListing Copilot only — not Cottonil Nexus AI.

## PowerShell commands (run from `smartlisting-copilot\backend`)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # if blocked: Set-ExecutionPolicy -Scope Process Bypass
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000
Start-Process "http://127.0.0.1:8000/docs"          # Swagger UI
python -m pytest -q                                  # all tests
python scripts\validate_examples.py                  # validate JSON contract examples
python scripts\generate_examples.py --check          # detect drift in golden examples
python scripts\run_scenarios.py                       # scenarios A-Q through the orchestrator (no server needed)
python scripts\check_repository.py                    # repository contract (M2: pass your own factory)
python scripts\check_provider.py cv examples.adapters.cv_adapter_example:MyCVAdapter   # provider conformance (M1/M3)
python scripts\generate_examples.py                  # regenerate (a deliberate contract change!)
python scripts\validate_examples.py --report docs\CONTRACT_VALIDATION_REPORT.md   # refresh the report
python -m pytest -q -m provisional_policy            # only the interim Q-01/Q-02 policy tests
# Stop the server: press Ctrl+C in the uvicorn window. If it runs in the background:
#   Get-Process python | Where-Object { $_.MainWindowTitle -eq "" } | Stop-Process    (check the list first!)
#   or: Get-NetTCPConnection -LocalPort 8000 | ForEach-Object { Stop-Process -Id $_.OwningProcess }
# Day 4 - inspect suggestions (server running):
#   $r = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/assess -ContentType "application/json" -Body (Get-Content examples\api\assess_request.json -Raw)
#   $r.suggested_fixes | Format-List ; $r.suggestion_views | Format-List ; $r.suggestion_skipped
#   (Invoke-RestMethod "http://127.0.0.1:8000/review-queue?sort=priority&limit=5").items | ForEach-Object { $_.listing.listing_id, $_.assessment.review_state }
# Quick manual call:
Invoke-RestMethod http://127.0.0.1:8000/health
$body = Get-Content examples\sample_listing.json -Raw
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/assess -ContentType "application/json" -Body $body
```

## Endpoints
| Route | Day-1 status |
|---|---|
| `GET /health` | **Functional** |
| `POST /assess` | **Stub** (labelled STUB; in-memory store) |
| `GET /listings/{id}` | **Stub** (reads non-durable in-memory store; 404 if absent) |
| `GET /review-queue?state=&sort=&limit=&offset=` | **Stub preview** (non-persistent, labelled) — not the final queue |
| `POST /listings/{id}/decisions` | Validated (422) → 404 listing/suggestion → 409 already decided → **501 PERSISTENCE_NOT_IMPLEMENTED**; nothing saved/published |

Demo listing IDs: see `app/scenarios.py` (scenarios A–Q: `DEMO-LST-001..010`, `DEMO-AR-001`, `DEMO-UNKNOWN-CV`, `DEMO-FAIL-CV|NLP|MISMATCH`, `DEMO-MALFORMED-CV|NLP`, `DEMO-BAD-ID-CV`, `DEMO-SLOW-CV`, `DEMO-UNSUPPORTED-TYPE`).
Any other ID → providers return UNKNOWN/no claims (never invented).

## Layout
`app/schemas.py` (seven schemas) · `app/enums.py` · `app/config.py` (interim review policy) ·
`app/providers/` (interfaces + mocks) · `app/repositories/` (M2 protocol + in-memory stub) ·
`app/services/orchestrator.py` (AssessmentOrchestrator; `mock_assessment.py` = compat wrapper) · `examples/` (golden JSON) · `tests/` · `docs/`.

**Day 4:** `docs/DAY4_IMPLEMENTATION_REPORT.md` · `SUGGESTION_ENGINE.md` · `REVIEW_POLICY.md` · `REVIEW_QUEUE.md` · `SELLER_DECISION_CONTRACT.md` · `QA_INTEGRATION_GUIDE.md` · `UI_API_HANDOFF.md`.
**Day 3:** `docs/DAY3_VERIFICATION_REPORT.md` + guides `NLP_INTEGRATION_GUIDE.md`, `CV_INTEGRATION_GUIDE.md`, `UI_API_HANDOFF.md`, `DATABASE_HANDOFF.md`.
**Day 2:** start with `docs/DAY2_TEAM_HANDOFF.md`. Windows commands are reviewed, NOT executed on Windows (all runs so far were Linux).

See `docs/API_CONTRACT.md`, `docs/TEAM_HANDOFF.md`, `docs/DECISION_REGISTER.md`.


## Day 5 SQLite storage
Set `SMARTLISTING_STORAGE_MODE=SQLITE` and `SMARTLISTING_SQLITE_PATH=data/smartlisting.db` before running `uvicorn app.main:app`. Database auto-migrates using Member 2 migration 0001; see `docs/DATABASE_INTEGRATION_GUIDE.md`. Default STUB mode still returns 501 for seller decisions. In SQLite mode decisions are persisted, without auto-publishing. All 454 tests pass in Linux. CV/NLP outputs remain mock data.
