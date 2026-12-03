# Review Policy (Day 4) — PROPOSED, not approved
Code: `app/config.py::ReviewPolicy` (single policy engine, extended — not duplicated). `evaluate(mismatch_report, evidence_flags, provider_failed) -> ReviewDecision` is deterministic, side-effect free and **owns queue routing**. The SuggestedFixEngine never influences it (test: `test_suggestions_never_decide_the_review_state`). Default policy id `INTERIM-PROPOSED-0`, status `PROPOSED`.

## Rule categories (reported in every `/assess` response under `policy.rules_applied`)
| Category | Meaning | Configurable? |
|---|---|---|
| APPROVED_INVARIANT | Holds under any policy; also enforced by `ListingAssessment` | No |
| PROVISIONAL | Interim default from the project plan, replaceable | Yes |
| UNRESOLVED | Open decision (Q-01, Q-02, FR-018 …) with a temporary default | Yes |

## Rules
| rule_id | Category | Behaviour today |
|---|---|---|
| `INV-PROVIDER-FAILURE-NEVER-READY` | APPROVED_INVARIANT | provider failed/timed out/invalid ⇒ never READY (even if nothing mismatches) |
| `INV-UNKNOWN-OR-LOW-CONFIDENCE-NEVER-READY` | APPROVED_INVARIANT | any UNDETERMINED finding ⇒ never READY; unknown is never a match |
| `INV-MISMATCH-NEVER-READY` | APPROVED_INVARIANT | any MISMATCH ⇒ never READY |
| `PROV-IMAGE-QUALITY-FLAG-TO-REVIEW` | PROVISIONAL | `IMAGE_BLURRY/LOW_RESOLUTION/LOW_BRIGHTNESS` ⇒ NEEDS_REVIEW (plan s.15) |
| `PROV-CRITICAL-OUTRANKS` | PROVISIONAL | CRITICAL ⇒ HIGH_PRIORITY |
| `Q-01-SINGLE-MAJOR` | UNRESOLVED | one MAJOR ⇒ NEEDS_REVIEW (`single_major_routes_to`) |
| `Q-02-MULTIPLE-MAJOR` | UNRESOLVED | several MAJOR ⇒ NEEDS_REVIEW (`multiple_major_routes_to`; alt HIGH_PRIORITY) |
| `Q-02-MIXED-SEVERITY` | UNRESOLVED | highest severity decides (`MAX_SEVERITY`) |
| `OPEN-MISSING-OPTIONAL-CLAIM` | UNRESOLVED | missing, non-required claim ⇒ `missing_claim_routes_to` (READY, flagged `*_TEXT_CLAIM_ABSENT`) |
| `OPEN-MISSING-REQUIRED-ATTRIBUTE` | UNRESOLVED | missing claim for an attribute in `required_attributes` ⇒ `missing_required_routes_to` (NEEDS_REVIEW). **Which attributes are required is OPEN; default: none** |
Aggregation: highest known severity; `UNKNOWN` wins only when no MAJOR/CRITICAL is present (never NONE). Inconsistency level: `UNDETERMINED` if any finding is undetermined, else by number of mismatching attributes.

## Presets (to compare in the team meeting; none is the default or approved)
`CONSERVATIVE_ALT_POLICY` (`CONSERVATIVE-ALT-1`): multiple MAJOR ⇒ HIGH_PRIORITY, missing claim ⇒ NEEDS_REVIEW. `STRICT_REQUIRED_ALT_POLICY` (`STRICT-REQUIRED-ALT-2`): multiple MAJOR ⇒ HIGH_PRIORITY, both attributes required. Use: `create_app(settings=Settings(review_policy=CONSERVATIVE_ALT_POLICY))`.

## Questions that need an owner (Q-01/Q-02 and related) — see DECISION_REGISTER D-18, D-25, D-36
Single MAJOR routing · multiple MAJOR · mixed severities (incl. where UNKNOWN ranks) · may a missing required attribute ever be READY (today: only if the attribute is not marked required) · which attributes are required · image-quality flags forcing review. Affected tests carry `@pytest.mark.provisional_policy` (`python -m pytest -m provisional_policy`) and must be **revised, not defended**, when decided. Downstream: M5 queue ordering/labels, M6 acceptance cases.
