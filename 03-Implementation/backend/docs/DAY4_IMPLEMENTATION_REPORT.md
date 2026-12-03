# Day 4 Implementation Report — Member 4 (Backend)
Date: 19 Nov 2026 · Contract `1.0.0-draft` rev `2026-11-19-r3` (candidate, NOT frozen/approved) · **STUB / DEMO MODE**
Environment of every result: **Linux 6.18, Python 3.12.3, fastapi 0.163.1, pydantic 2.14.3, pytest 9.2.0**. **Nothing was executed on Windows** (PowerShell commands below are reviewed, not run). (The brief mentions `DAY3_IMPLEMENTATION_REPORT.md`; the existing file is `docs/DAY3_VERIFICATION_REPORT.md`.)

## A. Day 3 baseline (verified by execution)
Extracted `smartlisting-copilot-day3.zip` (Day 1+2+3 source). Before any change: `python -m pytest -q` → **214 passed, 0 failed, 0 skipped, 1 warning** (external Starlette `httpx` notice); `validate_examples.py` 45/45; `generate_examples.py --check` rc 0; `run_scenarios.py` 17/17.
Audit result: `AssessmentOrchestrator`, `ReviewPolicy.evaluate`, provider adapters, repository protocol and queue preview existed. **Missing:** any suggestion logic/templates (`suggested_fixes` was always `[]`), queue sort/paging metadata, suggestion/decision validation. Only those were implemented; nothing was recreated.

## B. Files
**Added (14):** `app/services/{suggestion_engine,suggestion_templates,review_queue,decision_service}.py`; tests `tests/{day4_helpers,test_suggestion_engine,test_suggestions_api_day4,test_review_policy_day4,test_review_queue,test_seller_decision}.py`; docs `SUGGESTION_ENGINE, REVIEW_POLICY, REVIEW_QUEUE, SELLER_DECISION_CONTRACT, QA_INTEGRATION_GUIDE, DAY4_IMPLEMENTATION_REPORT`.
**Modified:** `app/{enums,config,api_models,main,scenarios}.py`, `app/routers/listings.py`, `app/services/orchestrator.py`, `app/providers/{mock_cv,mock_nlp}.py`, scripts `generate_examples.py`, `validate_examples.py`, examples (`contract.json`, `scenarios_day3.json`, `sample_suggested_fixes/decision`, 5 `api/*.json`), docs (API_CONTRACT, DECISION_REGISTER, DATABASE_HANDOFF, UI_API_HANDOFF, NLP/CV guides, POLICY_REVIEW, README, CONTRACT_VALIDATION_REPORT).
**Existing tests edited (5 assertions, each a documented behaviour change; all others untouched):** `test_api_day2::test_decisions_order_of_checks` and `test_api_stubs::test_decision_never_claims_success` (a decision now needs a real suggestion id: unknown ⇒ 404 `SUGGESTION_NOT_FOUND`), `test_api_day3` + `test_orchestrator::test_call_sequence_and_injection` (new `suggestions` step), `test_provider_conformance` (scenario count no longer hard-coded). `tests/repository_contract.py` uses the `Severity` enum instead of a string. **Seven schemas: no field added/removed/renamed** (field-snapshot test `test_44`).
**Fixture correction:** the mock NLP span offsets in Day 1–3 were hard-coded and several were off by one relative to their titles; the mock now computes spans from the actual title (offsets are code-point indexes of the original title) so spans are truthful.

## C–F. SuggestedFixEngine, templates, eligibility, spans (details in `docs/SUGGESTION_ENGINE.md`)
- `SuggestedFixEngine.generate(listing, visual, text, report) -> SuggestionResult(fixes, skipped)`; deterministic, no LLM, no model, no I/O; wired into the existing `AssessmentOrchestrator` (no second orchestrator). Suggestions never decide the review state (tested). Failures are non-fatal (`suggestion_issues`).
- Templates: 6 in a validated `TemplateRegistry` (`COLOR/TYPE_CONFLICT_REPLACE_V1`, `*_REVIEW_V1`, `MISSING_COLOR/TYPE_REVIEW_V1`); invalid configuration fails at construction; single-pass substitution, no regex/format on user text.
- Eligibility: 10 ordered checks (provider evidence, stale evidence, confidence present and ≥ provisional threshold, low-confidence flag, image-quality flags …). Missing claim ⇒ observation only (default); type replacement ⇒ review note only (default).
- Span safety: only a single verified span (field = title, valid offsets, exact text) is replaced; otherwise a review note. Unicode/Arabic/emoji tested; other occurrences of the word untouched; stale/normalised offsets rejected.
- Identity: `SUG-` + sha256 (title hashed, not exposed); duplicates dropped; repeated assessments identical.
- Every value that is a threshold/default is **PROVISIONAL** (D-29…D-39).

## G. ReviewPolicy (extended, not duplicated)
Added `required_attributes` / `missing_required_routes_to` (default: none required ⇒ unchanged Day-3 routing), rule ids `OPEN-MISSING-OPTIONAL-CLAIM` / `OPEN-MISSING-REQUIRED-ATTRIBUTE`, preset `STRICT_REQUIRED_ALT_POLICY`. Invariants vs provisional vs unresolved are reported per response and tested separately (`docs/REVIEW_POLICY.md`). Q-01/Q-02/missing-required are **not finalized**.

## H. Review queue
`ReviewQueueService` (filter by state, `sort` priority|severity|oldest|newest, deterministic pagination, `total_matching`/`has_more`/`scan_truncated`); invalid values ⇒ 422 `INVALID_QUEUE_FILTER`; repository protocol unchanged; labelled `STUB_NON_DURABLE_DEMO`; never changes states.

## I. Seller decision readiness
`plan_decision` (pure) + route checks: 422 → 404 listing → 404 suggestion → 409 already decided → 422 EDIT-unchanged → **501** with `details` (`decision_valid`, `persisted:false`, `published:false`, `would_set_suggestion_status`). Nothing stored/published. Transition contract in `docs/SELLER_DECISION_CONTRACT.md`.

## J/K. API and working examples
`POST /assess` returns suggestions + `suggestion_views` + `suggestion_skipped` + `suggestion_issues` + `suggestion_policy` (additive); `GET /listings/{id}` and queue items include views. Real examples: `docs/UI_API_HANDOFF.md`, `examples/api/*.json`.

## L. Automated tests (actual)
`python -m pytest -q` → **362 passed, 0 failed, 0 skipped, 1 warning** (external Starlette notice). Baseline 214 → **+148**; all 214 baseline tests still pass (5 assertions adjusted as listed above). `pytest -m provisional_policy` → 36 passed.
Per file: test_orchestrator 66 · test_suggestion_engine 51 · test_suggestions_api_day4 40 · test_schemas 36 · test_policy 21 · test_api_day3 19 · test_api_day2 19 · test_review_queue 16 · test_provider_adapters 16 · test_review_policy_day4 14 · test_contract_examples 14 · test_seller_decision 13 · test_api_stubs 12 · test_provider_interfaces 10 · test_provider_conformance 7 · test_repository_contract 5 · test_contract_validation_script 3.
Spec cases 1–48 are covered (suggestions 1–20: `test_suggestion_engine.py`; policy 21–28: `test_review_policy_day4.py`; queue 29–36: `test_review_queue.py`; decisions 37–43: `test_seller_decision.py`; regression 44–48: `test_suggestions_api_day4.py`). Other checks: `run_scenarios.py` **24/24** · `validate_examples.py` **61/61** · `generate_examples.py --check` rc 0 · `check_repository.py` PASS · `check_provider.py` PASS (templates, mocks `--stub`).

## M. FastAPI smoke test (real uvicorn, port 8794, curl — all results observed)
`/health` ok (STUB, `real_integrations` all NOT_INTEGRATED) · `/docs` 200 · `/assess` 002 ⇒ NEEDS_REVIEW, `COLOR_CONFLICT_REPLACE_V1`, "DEMO Red Summer Dress → DEMO Blue Summer Dress", PROPOSED, kind REPLACEMENT · Arabic ⇒ `فستان أزرق صيفي` · both mismatch ⇒ COLOR REPLACEMENT + PRODUCT_TYPE REVIEW_NOTE (`REPLACEMENT_POLICY_DISABLED`) · low confidence ⇒ no suggestion (`LOW_CONFIDENCE`) · CV failure ⇒ no suggestion, `CV_PROVIDER_UNAVAILABLE`, NEEDS_REVIEW · `GET /listings/DEMO-LST-006` non-durable with 2 views · queue priority order, `STUB_NON_DURABLE_DEMO`, `durable:false` · bad sort ⇒ `INVALID_QUEUE_FILTER` · decision ACCEPT ⇒ **501** with `decision_valid:true, persisted:false, published:false, would_set_suggestion_status:ACCEPTED` · unknown suggestion ⇒ `SUGGESTION_NOT_FOUND` · structured log line (counts, no seller text) observed.

## N. Windows PowerShell (reviewed, NOT executed on Windows)
```powershell
cd smartlisting-copilot\backend
python -m venv .venv; .\.venv\Scripts\Activate.ps1          # if blocked: Set-ExecutionPolicy -Scope Process Bypass
python -m pip install -r requirements.txt
python -m pytest -q
python scripts\validate_examples.py; python scripts\generate_examples.py --check; python scripts\run_scenarios.py
python -m uvicorn app.main:app --port 8000                   # Ctrl+C to stop
Start-Process http://127.0.0.1:8000/docs
Invoke-RestMethod http://127.0.0.1:8000/health
$r = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/assess -ContentType "application/json" -Body (Get-Content examples\api\assess_request.json -Raw)
$r.suggested_fixes | Format-List; $r.suggestion_views | Format-List; $r.suggestion_skipped | Format-List
(Invoke-RestMethod "http://127.0.0.1:8000/review-queue?sort=priority&limit=5").items | ForEach-Object { "$($_.listing.listing_id) $($_.assessment.review_state)" }
```
(PowerShell tip: pass Arabic JSON via a UTF-8 file, e.g. `Get-Content -Encoding UTF8 -Raw`.)

## Acceptance criteria (spec §25)
| # | Criterion | Status |
|---|---|---|
| 1–3 | Day 3 preserved; schemas compatible; examples valid | ✔ verified (214 baseline pass; field snapshot; 61 checks) |
| 4–6 | Engine produces controlled suggestions; Pydantic-valid; PROPOSED | ✔ verified |
| 7–8 | Low-confidence/unavailable evidence ⇒ no unsupported correction; spans safe | ✔ verified |
| 9–10 | Orchestrator integration; `/assess` returns suggestions when eligible | ✔ verified |
| 11 | ReviewPolicy configurable and explicitly provisional | ✔ |
| 12–13 | Queue truthful; filtering/ordering | ✔ (stub, in-memory) |
| 14 | Decision persistence not falsely claimed | ✔ (501 with `persisted:false`) |
| 15 | Structured, safe errors | ✔ |
| 16–18 | Kenzy / Habiba / Samah contracts intact | ✔ (no schema or protocol change; conformance + repository checks pass) — **not yet confirmed by those members** |
| 19–20 | Rowan can consume; Hania can test | ✔ docs + fixtures prepared — **not yet confirmed by them** |
| 21–22 | Existing + new tests pass | ✔ 362/362 |
| 23 | FastAPI smoke | ✔ (Linux) |
| 24 | No unrelated features | ✔ (no description matching, no new attributes, no DB, no LLM) |
| 25 | Complete ZIP | ✔ re-extracted and re-run (see delivery message) |
Not done by design: durable persistence, real CV/NLP, final severity engine, publishing.

## O. Pending decisions
Q-01, Q-02, missing-required attributes (D-37), confidence threshold (D-29), type replacement (D-30), missing-attribute suggestions (D-31), blocking flags (D-32), span offset semantics (D-33), ACCEPT-on-note meaning (D-34), real vocabularies (D-35), queue ranking (D-36), persistence of skipped observations/versions (D-38/39), IN-01…IN-04 (source lookup pending), five categories, upload/text limits, NFR targets, FRS state names.

## P. Remaining dependencies
Kenzy (Nov 24): real TextClaims spans (code-point offsets, one span per attribute), claim labels aligned with canonical tables, MismatchReport values equal to claims. Samah (Nov 25): SQLite repository passing `check_repository.py`, atomic decision + suggestion status update, canonical vocabularies. Habiba (Nov 26): real VisualEvidence, calibrated threshold, quality flags. Rowan: render REPLACEMENT vs REVIEW_NOTE correctly, show STUB banner, handle 501. Hania: independent checks in `QA_INTEGRATION_GUIDE.md`, NFR evidence.

## Q. Day 5 readiness / next tasks
1. Team review of the Day 2–4 API changes (M5/M6 ack) and the Q-01/Q-02/D-29…D-37 decisions; then flip `provisional_policy` tests.
2. Switch decision persistence on behind Samah's repository (Nov 27): commit decision + suggestion status atomically; keep 501 until `check_repository.py` passes.
3. Replace `DEMO_VOCABULARY` with the canonical tables; add `Settings`/env loading for `SuggestionConfig` if the team wants to tune without code.
4. Swap in Kenzy's real providers one at a time (`check_provider.py`), re-run scenarios; adapt expectations only for fixture-dependent cases.
5. Integration regression (Nov 29): run the suite on Windows; measure API latency (≥20 requests, p50/p95) once limits are ratified.
