# QA Integration Guide — Hania (Evaluation & QA) — Day 4
Everything here exercises **stub plumbing and contract behaviour**. It says nothing about CV/NLP accuracy, real persistence or NFR performance. Module owners fix their own defects; this guide only tells you what you can run independently now.

## Commands (PowerShell, from `backend\`)
```powershell
python -m pytest -q                                   # full suite
python -m pytest -q -m provisional_policy             # tests that encode INTERIM policy only
python -m pytest -q tests\test_suggestion_engine.py   # suggestion correctness / safety
python -m pytest -q tests\test_review_queue.py tests\test_seller_decision.py
python scripts\run_scenarios.py                       # scenarios A-X, no server needed (--json for machine output)
python scripts\validate_examples.py                   # contract examples vs schemas and API models
python scripts\generate_examples.py --check           # golden-file drift check (never rewrites)
```
Fixtures: `app/scenarios.py` (expectations), `examples/scenarios_day3.json` (inputs + actual stub outputs), `examples/api/*.json` (HTTP samples).

## Acceptance cases testable NOW
| Area | Cases (all automated) | Where |
|---|---|---|
| Suggestion correctness | colour replacement keeps the rest of the title byte-for-byte; Arabic/Unicode/emoji; case preserved; only the verified span changes | test_suggestion_engine.py, scenarios U/V/X |
| False corrections avoided | low confidence, unknown/unavailable CV, blur/low-res flags, stale/invalid/ambiguous spans, stale evidence, missing NLP claim, unsupported attribute ⇒ no replacement | same + scenarios T/W |
| Missing attributes | absent claim = observation, not error and not a match; suggestion only if business rule enabled | scenarios D/E/S, test_05/06 |
| Uncertain predictions | UNDETERMINED never becomes MATCH and never READY | test_review_policy_day4.py, test_orchestrator.py |
| Review state behaviour | invariants (any policy) vs provisional routing (marked) | test_review_policy_day4.py |
| Queue | filter, 4 sorts, pagination boundaries, determinism, invalid filters, non-durable labelling | test_review_queue.py |
| Seller decisions | validation order, 404/409/422/501, nothing persisted, nothing published | test_seller_decision.py |
| Stub vs real | `mode`, banners, `provider_meta.is_stub`, `real_integrations` | test_api_day3.py |

## Distinguish three result types in your report
1. **Contract correctness** (schemas, error codes, status codes, invariants) — real, permanent.
2. **Mock pipeline behaviour** (scenario outputs, queue order, suggestion text) — deterministic stub; provisional rules marked `provisional_policy`.
3. **Unverified real behaviour** (real CV/NLP, SQLite, latency) — not testable yet.

## Independent checks you can add today
- Recompute `suggestion_id` from the documented formula (`docs/SUGGESTION_ENGINE.md`) for a sample and compare.
- Feed titles with `{}`, `$`, regex metacharacters, emoji, mixed Arabic/English, 300-char titles; expect no 500 and unchanged `original_text`.
- Call `POST /assess` twice with the same payload: identical suggestions (ids included).
- Confirm `GET /listings/{id}` never shows a suggestion status other than `PROPOSED`.

## Depends on future deliverables (cannot be tested yet)
Real CV output (Habiba, Nov 26): real confidence behaviour vs the placeholder 0.70 · real TextClaims spans (Kenzy, Nov 24): span offsets must follow the code-point rule · SQLite repository (Samah, Nov 25): `python scripts\check_repository.py pkg.mod:factory`, durable queue, decision persistence · NFR numbers (latency, upload/text limits): OPEN · policy decisions Q-01/Q-02/missing-required: OPEN (revise `provisional_policy` tests after the decision).
