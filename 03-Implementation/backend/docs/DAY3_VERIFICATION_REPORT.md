# Day 3 Verification Report — Member 4 (Backend)
Date: 18 Nov 2026 · Contract `1.0.0-draft` rev `2026-11-18-r2` (candidate, NOT frozen/approved) · **STUB / DEMO MODE**
Environment of every result below: **Linux 6.18, Python 3.12.3, fastapi 0.163.1, pydantic 2.14.3, pytest 9.2.0**. **Nothing was executed on Windows**; PowerShell commands in README.md are reviewed for compatibility only.

## 1. Existing baseline (verified, not assumed)
Extracted `smartlisting-copilot-day2.zip` (the Day 2 package produced in this project; Day 1 source is contained in it). Before any change: `python -m pytest -q` → **135 passed, 0 failed, 0 skipped**; `validate_examples.py` 45/45; `generate_examples.py --check` clean.
Day 1 → Day 2 history: 72 → 135 passed. Day 2 behaviour was therefore verified by execution, not by the earlier report.

## 2. Actual changes (Day 2 → Day 3)
| Area | Change |
|---|---|
| Engine | `app/services/orchestrator.py` — `AssessmentOrchestrator` (single engine). Steps: validate → CV ‖ NLP (parallel, bounded timeout) → mismatch → `ReviewPolicy.evaluate` → `ListingAssessment`. `mock_assessment.run_stub_assessment` kept as a thin wrapper (no parallel engine) |
| Adapters | `providers/adapters.py`: timeouts (`*_PROVIDER_TIMEOUT`), re-validation, id consistency; `providers/conformance.py` + `scripts/check_provider.py` |
| Policy | `ReviewPolicy.evaluate(report, flags) -> ReviewDecision` with per-rule category (APPROVED_INVARIANT / PROVISIONAL / UNRESOLVED); image-quality flags → review (PROVISIONAL) |
| API | `POST /assess` runs the orchestrator; response adds `listing_id`, `evidence_flags`, `execution`, `provider_status`, `policy`; `X-Request-ID` header + `request_id` in errors; `/health` adds `application_status`, `provider_readiness`, `real_integrations` |
| Logging | `app/logging_utils.py` JSON-line events (request_id, listing_id, contract_version, mode, provider status, review_state, duration_ms, error codes); forbidden keys (titles, descriptions, image refs, secrets) are stripped |
| Repository | `save_*`/`get_*` semantics documented; queue ordering/paging (PROPOSED) implemented in the stub; `tests/repository_contract.py` extended; `scripts/check_repository.py` |
| Scenarios | `app/scenarios.py` A–Q (17), `scripts/run_scenarios.py`, `examples/scenarios_day3.json` |
| Templates | `examples/adapters/{cv,nlp}_adapter_example.py` (safe, contract-valid, extract nothing) |
| Docs | NLP / CV / UI / DATABASE guides, API_CONTRACT, DECISION_REGISTER (D-22..D-28), POLICY_REVIEW, this report |
| Schemas | **None changed** (seven schemas, enums unchanged except additive `ErrorCode` timeout members and `RuleCategory`) |
Modified Day 1/2 test files: only `tests/test_api_day2.py::test_deterministic_with_injected_clock` (now injects a frozen timer + request id because responses legitimately contain them) and `tests/test_repository_contract.py` / `tests/repository_contract.py` (extended). No other existing test was edited; no unrelated source file changed (`diff -rq` against the Day 2 tree reviewed).

## 3. Tests executed (actual)
`python -m pytest -q` → **214 passed, 0 failed, 0 skipped, 1 warning** (external Starlette `httpx` deprecation notice). Baseline 135 → **+79 new tests**. All 135 baseline tests still pass.
Per file (passed): test_schemas 36 · test_orchestrator 52 · test_policy 21 · test_api_day2 19 · test_api_day3 19 · test_provider_adapters 16 · test_contract_examples 14 · test_api_stubs 12 · test_provider_interfaces 10 · test_provider_conformance 7 · test_repository_contract 5 · test_contract_validation_script 3 (sum 214).
`pytest -m provisional_policy` → 22 passed (tests that encode INTERIM routing, to be revised when the team decides).
Other executed checks: `scripts/run_scenarios.py` 17/17 · `scripts/validate_examples.py` 45/45 · `scripts/generate_examples.py --check` rc 0 (examples reproducible, not rewritten) · `scripts/check_repository.py` PASS (stub) · `scripts/check_provider.py` PASS for the three adapter templates and the mocks (`--stub`).
Real-server smoke test (uvicorn, port 8791, curl): `/health` ok (STUB, all providers `STUB_READY`, all `real_integrations` `NOT_INTEGRATED`) · `/docs` 200 · `/assess` color mismatch → `NEEDS_REVIEW`, steps all OK, `policy_status PROPOSED` · CV failure → `NEEDS_REVIEW` + `CV_PROVIDER_UNAVAILABLE` · invalid body → 422 `INVALID_LISTING_INPUT` with request_id · `GET /listings/{id}` → `durable:false`; unknown → 404 · `/review-queue` → `STUB_NON_DURABLE_DEMO` · `POST …/decisions` → 501 · structured log line observed on the server's stderr.

## 4. Verified vs not verified
| Item | Evidence | Status |
|---|---|---|
| Seven schemas + examples valid, round-trip | tests + validator | **Verified (Linux)** |
| Orchestrator sequence, DI, id consistency, partial evidence | test_orchestrator | **Verified** |
| Failure paths never READY (unavailable, timeout, invalid payload, id mismatch, unknown, low-confidence) | tests incl. permissive-policy test | **Verified** |
| Provisional routing (Q-01/Q-02/missing-claim/quality-flag) | marked tests | Mock behaviour only; **policy NOT approved** |
| Timeouts | CV/NLP timeout tests (0.05 s test value) | Mechanism verified; **10 s default is not a measured/approved value** |
| Latency / NFR performance | — | **Not measured** (durations in docs are from a frozen timer) |
| Real CV / NLP behaviour | — | **Unverified — none integrated** |
| Persistence | in-memory only | **Not durable; no SQLite** |
| Windows execution | — | **Not run** |
| Concurrency under load | — | Not tested |

## 5. Provider failure behaviour (summary)
Exceptions → `*_PROVIDER_UNAVAILABLE`; bounded wait exceeded → `*_PROVIDER_TIMEOUT` (call abandoned, cannot be killed); wrong type/invalid values/different `listing_id` → `PROVIDER_OUTPUT_INVALID`. All return HTTP 200 with `review_state` ≠ READY, `provider_issues[]`, flag `<CV|NLP|MISMATCH>_PROVIDER_FAILURE|TIMEOUT|CONTRACT_VIOLATION`, and all findings `UNDETERMINED` (distinct from a real MISMATCH). Messages never include tracebacks, paths or provider internals.

## 6. Acceptance criteria (spec §22)
| # | Criterion | Status |
|---|---|---|
| 1–3 | Day 1/2 preserved; schemas usable; examples validate | ✔ verified |
| 4–6 | Orchestrator runs real code; mocks via interfaces; deterministic stub API results | ✔ verified |
| 7–8 | Failures safe; unknown never a match | ✔ verified |
| 9 | Policies explicitly provisional | ✔ (reported per response; register D-18..D-28) |
| 10–11 | POST /assess works; Swagger works | ✔ verified (smoke + tests) |
| 12 | Repository handoff prepared | ✔ docs + reusable contract test; **real SQLite not tested** |
| 13–15 | NLP/CV guides usable; UI can consume; QA can run fixtures | ✔ prepared and executed against templates/mocks; **not yet validated by the other members** |
| 16–17 | Existing + new tests pass | ✔ 214/214 |
| 18 | No unrelated scope | ✔ (no description matching, no new attributes, no DB, no queue/broker) |
| 19 | PowerShell instructions | ✔ documented, **not executed on Windows** |
| 20 | Complete ZIP | ✔ see delivery message (re-extracted and re-run) |
Incomplete by design: durable persistence, seller-decision storage (501), template suggestions (`suggested_fixes` always `[]`), final severity engine, real model integration.

## 7. Unresolved decisions
Q-01, Q-02 (incl. multiple MAJOR), missing-claim routing (color and type), exact FRS state names/severity, IN-01…IN-04 (source lookup pending), five categories & vocabularies (D-05/06; unsupported-category handling D-24 depends on it), description policy, upload/text limits, timeout/NFR targets, assessment versioning (D-20), what the API envelope vs schema carries (D-28), optional classifier comparison.

## 8. Day 4 tasks (proposal)
1. Get M5/M6 acknowledgement of Day 2/3 API changes; log contract-freeze decision (Nov 18–20).
2. Review Q-01/Q-02 with the team using `POLICY_REVIEW_Q01_Q02.md`; flip tests marked `provisional_policy` accordingly.
3. Template-based `SuggestedFix` generator + tests (Nov 23–27 plan); decision route wiring behind the repository contract.
4. Run M1/M3 adapter templates through `check_provider.py` when they have a first module; swap one provider at a time.
5. Stand up Member 2's repository against `check_repository.py`; relabel queue preview after Nov 25.
6. Measure API latency (≥20 requests, p50/p95) only after limits are ratified (D-16); run the same suite on Windows PowerShell.
