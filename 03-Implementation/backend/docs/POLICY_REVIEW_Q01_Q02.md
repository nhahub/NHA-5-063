> **Historical snapshot.** For current implementation and status, see `docs/OPEN_DECISIONS_AND_BLOCKERS.md`. Prior counts, configuration, labels and proposed policies below are not current release claims.

# Policy Review — Q-01, Q-02 and related routing (Day 2)
**Status: PROPOSED / OPEN. Nothing here is FRS- or supervisor-approved.** Isolated in `app/config.py::ReviewPolicy`; the API,
schemas and enum spellings do not change if the team decides differently.

## Approved invariants (hold under every policy — enforced in `ListingAssessment`, tested in `tests/test_policy.py`)
Provider failure / invalid provider output / UNKNOWN / UNAVAILABLE / low-confidence (UNDETERMINED) / any MISMATCH is **never READY**.
(These come from the plan's "never silently accepted / never pretend a match" rules, s.15.)

## Provisional decisions
| Question | Current temporary behaviour (`INTERIM-PROPOSED-0`) | Alternative (`CONSERVATIVE-ALT-1`, not default) | Risk if wrong | Approval needed | Affected tests |
|---|---|---|---|---|---|
| Q-01 single MAJOR | NEEDS_REVIEW (plan's proposal) | HIGH_PRIORITY via `single_major_routes_to` | Under-prioritising serious errors / flooding HIGH_PRIORITY | Team + supervisor if FRS wording differs | `test_provisional_q01_*` |
| Q-02 mixed severities | Highest severity decides (MAX_SEVERITY) | same rule; ordering of ties undefined | Mixed MINOR+MAJOR hides minor info | Team record in decision log | `test_provisional_q02_*` |
| Multiple MAJOR | NEEDS_REVIEW (same as single; plan silent) | HIGH_PRIORITY | Two conflicting attributes look no worse than one | Team | `test_provisional_q02_*` |
| MISSING claim may be READY? | Yes, flagged `*_TEXT_CLAIM_ABSENT` (absent claim ≠ proven correct, ≠ mismatch) | NEEDS_REVIEW | READY with an unchecked attribute vs. review overload; depends on FR-018 scope | Team + FRS lookup | `test_provisional_missing_*` |
| UNKNOWN prediction forces review? | Yes (invariant) | – | – | – | invariants |
| Unavailable provider forces review? | Yes (invariant) | – | – | – | invariants |
| HIGH_PRIORITY ever produced today? | Only for CRITICAL; stub never emits CRITICAL | – | Queue has no HIGH_PRIORITY items yet | Severity ladder in FRS | policy unit tests |

Downstream impact if changed: M5 queue screens (labels/ordering), M6 acceptance cases, M2 none (states stored as strings).
Switching presets: `create_app(settings=Settings(review_policy=CONSERVATIVE_ALT_POLICY))`. Tests marked `provisional_policy`
must be **revised, not defended**, when the team decides (`pytest -m provisional_policy`).

## Day 3 update — `ReviewPolicy.evaluate(mismatch_report, evidence_flags) -> ReviewDecision`
Single deterministic entry point (`app/config.py`). Returns `review_state`, `overall_severity`, `inconsistency_level` and `rules_applied` (each tagged APPROVED_INVARIANT / PROVISIONAL / UNRESOLVED), echoed in `POST /assess` → `policy.rules_applied`.
- APPROVED_INVARIANT: `INV-PROVIDER-FAILURE-NEVER-READY`, `INV-UNKNOWN-OR-LOW-CONFIDENCE-NEVER-READY`, `INV-MISMATCH-NEVER-READY`.
- PROVISIONAL: `PROV-IMAGE-QUALITY-FLAG-TO-REVIEW`, `PROV-CRITICAL-OUTRANKS`.
- UNRESOLVED (temporary defaults): `Q-01-SINGLE-MAJOR`, `Q-02-MULTIPLE-MAJOR`, `Q-02-MIXED-SEVERITY`, `OPEN-MISSING-OPTIONAL-CLAIM` (Day 4: split from `OPEN-MISSING-REQUIRED-ATTRIBUTE`).
Tests: invariants in `tests/test_policy.py` / `tests/test_orchestrator.py` (any policy), provisional ones carry `@pytest.mark.provisional_policy`.
