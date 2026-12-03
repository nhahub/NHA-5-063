# Day 2 Team Handoff — contract candidate `1.0.0-draft` rev `2026-11-17-r1` (STUB MODE)
Not frozen, not approved. Schemas unchanged since Day 1. Run once: `python -m pytest -q` and `python scripts\validate_examples.py`.
Ready-made JSON: `examples\contract.json` (7 schemas + 9 scenarios + invalid cases) and `examples\api\*.json` (real request/response/error bodies).

**Provider contract (all):** every provider output is re-validated by `app/providers/adapters.py`. Wrong type, out-of-range value or different `listing_id` ⇒ output discarded, listing routed to NEEDS_REVIEW with code `PROVIDER_OUTPUT_INVALID`; exceptions ⇒ `*_PROVIDER_UNAVAILABLE`. Optional `available = False` attribute marks a provider as not loaded. Replace a mock with `create_app(cv=..., nlp=..., mismatch=...)`; nothing else changes.

## M1 — NLP / Mismatch
Implement `NLPProvider.extract(ListingInput)->TextClaims` and `MismatchProvider.compare(VisualEvidence, TextClaims)->MismatchReport` (`app/providers/interfaces.py`). Samples: `examples/sample_listing.json`, `sample_text_claims.json`, `sample_mismatch_report.json`, mock VisualEvidence `sample_visual_evidence.json` (or `MockCVProvider`). Rules: null = no claim; spans only for claimed attributes; one finding per PRODUCT_TYPE and COLOR; MISSING ≠ MATCH; copy `listing_id` unchanged; `provider_meta.mode=REAL, is_stub=false`. Open for you: meaning of `MismatchFinding.confidence`, reason-code additions (D-13).

## M2 — Data & DB
Protocol + docs: `app/repositories/interfaces.py` (methods incl. new `get_assessment`; errors `ListingNotFoundError`, `DecisionConflictError`; upserts, append-only decisions, atomic `save_assessment`). Skeleton: `examples/repository_handoff_example.py`. **Self-check**: `run_repository_contract(lambda: YourRepo(...))` from `tests/repository_contract.py` — it must pass before integration. Open: assessment versioning (D-20), store VisualEvidence/TextClaims? (D-12). Do not change shared schemas.

## M3 — CV
`CVProvider.predict(ListingInput)->VisualEvidence`. Confidence floats 0..1 or null; unknown ⇒ `type_state/color_state` UNKNOWN (value+confidence null), model not run ⇒ UNAVAILABLE; flags UPPER_SNAKE (`LOW_RESOLUTION`, `BLURRY`, `LOW_BRIGHTNESS`, `LOW_CONFIDENCE_TYPE`, `LOW_CONFIDENCE_COLOR`). Fixtures: `sample_visual_evidence.json`, scenarios `low_confidence_visual_evidence`, `unknown_unavailable_visual_evidence`. Replace mock as above. Don't load weights at import in the request path (cache in provider init).

## M5 — UI (Streamlit)
Base `http://127.0.0.1:8000`. Samples in `examples/api/`: `assess_request`, `assess_response_stub`, `assess_response_cv_unavailable`, `review_queue_response`, `health_response`, `decision_request`, errors `error_422_*`, `error_404_*`, `error_501_*`.
- Stub identification: `mode:"STUB"`, `banner`, header `X-SmartListing-Mode`, `provider_meta.is_stub`. Show the banner.
- Always read `error.code` (stable). Check `provider_issues[]` on 200 responses — non-empty ⇒ show "needs review, evidence unavailable".
- **Supported:** `/health`, `/assess`, `/listings/{id}` (non-durable). **Demo only:** `/review-queue`. **Unsupported:** decision persistence (501 — show "not saved"). `suggested_fixes` is always `[]` until the template task.
- Fixture ids: `DEMO-LST-001..005`, `DEMO-UNKNOWN-CV`, `DEMO-FAIL-CV|NLP|MISMATCH`, `DEMO-BAD-ID-CV`, `DEMO-MALFORMED-CV|NLP`.
```python
import requests
r = requests.post("http://127.0.0.1:8000/assess", json=payload, timeout=10)
body = r.json()
if r.status_code != 200: st.error(body["error"]["code"])
elif body["provider_issues"]: st.warning(body["provider_issues"])
```

## M6 — QA
Commands: `python -m pytest -q` · `python -m pytest -m provisional_policy` · `python scripts\validate_examples.py` · `python scripts\generate_examples.py --check` (never rewrites). Expected statuses: 200 assess (incl. provider failures, never READY), 422 invalid input/decision/queue filter, 404 unknown listing, 501 decision persistence, 500 generic only for unexpected bugs. Failure fixtures listed above; clock is injectable (`create_app(clock=...)`) for deterministic output.
Pending decisions that change acceptance criteria: Q-01, Q-02, multiple-MAJOR, MISSING routing (D-14), limits D-09/D-10, NFR thresholds D-16. Tests marked `provisional_policy` encode today's interim defaults only. Mock tests prove plumbing, **not** ML accuracy; no NFR (latency etc.) has been measured.

## Windows (reviewed only, not executed on Windows)
```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python scripts\validate_examples.py; python -m pytest -q
python -m uvicorn app.main:app --port 8000          # Ctrl+C to stop
Start-Process http://127.0.0.1:8000/docs
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/assess -ContentType "application/json" -Body (Get-Content examples\api\assess_request.json -Raw)
```
