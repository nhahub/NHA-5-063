> Superseded in part by `docs/DAY2_TEAM_HANDOFF.md` (Day 2 API behaviour changes). Read that first.

# Team Handoff — contract 1.0.0-draft (STUB MODE)
Everything works without trained models. Run `python -m pytest -q` from `backend\` first. Examples: `examples\contract.json`.
Feedback on schemas = change request to M4 (not a blocker for starting).

## Member 1 — NLP & Mismatch
- Input: `ListingInput` (`seller_title`, optional `seller_description`, `seller_category`, `listing_id`).
- Implement `NLPProvider.extract(ListingInput) -> TextClaims` and `MismatchProvider.compare(VisualEvidence, TextClaims) -> MismatchReport` (`app/providers/interfaces.py`).
- Missing claim ⇒ `null` (never invent); spans only for claimed attributes; EN/AR via `language_tag`.
- Report: one finding for PRODUCT_TYPE and one for COLOR; absent text claim = `MISSING` (severity NONE), unknown/low-confidence image = `UNDETERMINED` (severity UNKNOWN). Add reason codes as UPPER_SNAKE and tell M4.
- `listing_id` must be copied unchanged on every object. Set `provider_meta.is_stub=false`, `mode=REAL`.
- Mock `VisualEvidence`: `MockCVProvider().predict(...)` or `examples\sample_visual_evidence.json`; scenarios in `contract.json`.

## Member 2 — Data & DB
- Persist: ListingInput, ListingAssessment (immutable) + SuggestedFix[], SellerDecision (append-only history). OPEN: also persist VisualEvidence/TextClaims? (register D-12)
- Implement `ListingRepository` (`app/repositories/interfaces.py`): `save_listing`, `save_assessment`, `get_listing`, `list_review_queue(state,limit,offset)`, `save_seller_decision`, `get_seller_decisions`; set `durable = True`.
- Keys: `listing_id`, `suggestion_id`, `decision_id` are stable strings ≤64; timestamps are tz-aware (store UTC ISO-8601).
- Integrate by passing your repo: `create_app(repo=SqliteRepository(...))`. Do NOT change schemas; `InMemoryStubRepository` is the behavioral reference only. You own schema/migrations; M4 owns routes.

## Member 3 — CV
- Implement `CVProvider.predict(ListingInput) -> VisualEvidence` (`meta`, `predict`).
- Required: `listing_id`, `model_version`; `predicted_type`/`predicted_color` (free text until the five categories are frozen) or null with `type_state/color_state=UNKNOWN`.
- Confidences are floats in [0,1] (NaN rejected); null when unavailable. `clip_type` optional.
- Flags UPPER_SNAKE, e.g. `LOW_RESOLUTION`, `BLURRY`, `LOW_BRIGHTNESS`, `LOW_CONFIDENCE_TYPE`, `LOW_CONFIDENCE_COLOR`. Low-confidence flags make M4/stub route to review; thresholds are yours (validation-only).
- Replace mock: `create_app(cv=YourProvider())`. The image ref is opaque—resolve it in your loader, safely.

## Member 4 — Backend
- Owns all HTTP routes, schemas/version control (change = bump version + regenerate examples + changelog), orchestration, triage, suggestions, decision routes.
- Pending: real adapters (24–26 Nov), `ReviewPolicy` after Q-01/Q-02, severity/confidence logic, template SuggestedFix generator, `/review-queue`, decision persistence with M2, 6 h integration buffer.

## Member 5 — UI
- Base `http://127.0.0.1:8000`; Swagger at `/docs`. Request = `examples\sample_listing.json`; response = `AssessResponse` (see `examples\contract.json` scenarios for every state).
- Mock mode shown by `mode: "STUB"`, `banner`, `X-SmartListing-Mode` header, `provider_meta.is_stub`. Show the banner in the UI.
- Fixture IDs `DEMO-LST-001..005` (agree / color / type / missing color / low-confidence), `DEMO-FAIL-CV|NLP` (failure).
- Incomplete: `GET /review-queue` (501), `POST /listings/{id}/decisions` (501, nothing saved), `suggested_fixes` always `[]` for now. Handle error shape `{"error":{...}}`.

## Member 6 — Evaluation & QA
- Run: `python -m pytest -q`; `python scripts\validate_examples.py`; `python scripts\generate_examples.py --check` (golden drift).
- Fixtures are deterministic (fixed timestamp 2026-11-16T10:00:00Z). Mock tests verify the **contract/plumbing only**: they say nothing about CV/NLP/rule accuracy — report them separately from real held-out evaluation.
- Testable now: input validation, error shape, no stack traces, provider-failure → NEEDS_REVIEW, missing≠match, stub labelling, 501 honesty. NOT yet testable: real accuracy, persistence, queue, decisions, latency targets (OPEN).
