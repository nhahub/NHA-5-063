# API & Data Contract — 1.0.0-draft (PROPOSED, not team-approved)

Single source of truth: `app/schemas.py`. Golden examples: `examples/contract.json` (+ `sample_*.json`).
Changing a field name, enum spelling or nullability = contract change: bump version, update examples, log in changelog below.

## Object flow
```
Seller/UI ──ListingInput──► M4 API (/assess)
   ├─► CVProvider.predict(ListingInput)           ──► VisualEvidence   (M3)
   ├─► NLPProvider.extract(ListingInput)          ──► TextClaims       (M1)
   └─► MismatchProvider.compare(Visual, Text)     ──► MismatchReport   (M1)
M4 adds uncertainty/failure flags, severity, review_state ──► ListingAssessment (M4)
M4 template generator (later task)               ──► SuggestedFix[]   (M4)
Seller (UI) ──SellerDecision──► M4 validates ──► M2 repository persists (no auto-publish)
```
`listing_id` must be identical on every object in a flow; otherwise M4 treats the provider output as a
contract violation → `NEEDS_REVIEW` with flag `<CV|NLP|MISMATCH>_CONTRACT_VIOLATION`.

## The seven schemas (core fields)
| Schema | Producer | Key rules |
|---|---|---|
| ListingInput | M5/API | ids non-blank `[A-Za-z0-9._:-]`≤64; title 1–300; description optional ≤2000 (**provisional**); image ref is **opaque** (no `..`, no absolute paths, never opened) |
| VisualEvidence | M3 | free-text type/color; confidences 0–1; `type_state/color_state` PREDICTED/UNKNOWN/UNAVAILABLE (inferred if omitted; UNKNOWN ⇒ null value & null confidence); `image_flags` UPPER_SNAKE |
| TextClaims | M1 | null = no claim; `source_spans` only for attributes that have a claim; `language_tag` en/ar/mixed/unknown |
| MismatchReport | M1 | one finding per attribute (PRODUCT_TYPE, COLOR); status MATCH/MISMATCH/MISSING/UNDETERMINED; MISSING ≠ MATCH |
| ListingAssessment | M4 | tz-aware `assessed_at`; never READY with MISMATCH/UNDETERMINED/provider failure; `mode` STUB/REAL |
| SuggestedFix | M4 | `field` ∈ {PRODUCT_TYPE, COLOR}; original preserved; status starts PROPOSED |
| SellerDecision | M4→M2 | ACCEPT/EDIT/IGNORE; EDIT requires `edited_text`, others forbid it; tz-aware `decided_at` |

Status↔severity coupling (**provisional**): MATCH⇒NONE; MISMATCH⇒MINOR/MAJOR/CRITICAL; MISSING⇒NONE; UNDETERMINED⇒UNKNOWN.
Stub/demo labelling: `provider_meta.is_stub`, `model_version` prefix `STUB-`, `ListingAssessment.mode`, response `mode`+`banner`, header `X-SmartListing-Mode`.

## HTTP
- `POST /assess` body = ListingInput → `AssessResponse` (visual_evidence, text_claims, mismatch_report, assessment, suggested_fixes[], storage{durable}).
- `GET /listings/{id}` → ListingResponse | 404 `LISTING_NOT_FOUND`.
- `GET /review-queue?state=NEEDS_REVIEW|HIGH_PRIORITY&limit&offset` → **STUB, non-persistent demo** (`queue_status: STUB_NON_DURABLE_DEMO`), READY excluded; `state=READY` → 422 `INVALID_QUEUE_FILTER`. Not the final persistent queue.
- `POST /listings/{id}/decisions` body = SellerDecision → check order: 422 `INVALID_SELLER_DECISION` (bad body or path≠body id) → 404 `LISTING_NOT_FOUND` → **501 `PERSISTENCE_NOT_IMPLEMENTED`** (planned 27 Nov). Never returns success; nothing is stored.
- Errors always `{"error":{"code","message","details?","planned_for?"}}`. Stable codes (`ErrorCode` in enums.py):

| Code | HTTP | When |
|---|---|---|
| INVALID_LISTING_INPUT | 422 | `/assess` body fails ListingInput validation (details: loc/msg/type, input not echoed) |
| INVALID_SELLER_DECISION | 422 | decision body invalid or ids conflict |
| INVALID_QUEUE_FILTER | 422 | bad `state` (incl. READY), `limit`, `offset` |
| VALIDATION_ERROR | 422 | fallback for other routes |
| LISTING_NOT_FOUND | 404 | unknown listing id |
| PERSISTENCE_NOT_IMPLEMENTED | 501 | decision persistence not available |
| STORAGE_UNAVAILABLE | 503 | stub store write failed |
| INTERNAL_ERROR | 500 | unexpected error, generic message, no trace |
| CV_/NLP_/MISMATCH_PROVIDER_UNAVAILABLE, PROVIDER_OUTPUT_INVALID | **200** (in `provider_issues[]`) | provider failure/unavailable/malformed output/listing_id mismatch; `review_state` ≠ READY, flag `<CV|NLP|MISMATCH>_PROVIDER_FAILURE` or `_CONTRACT_VIOLATION` |

Provider issues are not HTTP errors on purpose: the seller still gets a routed (NEEDS_REVIEW) assessment. Samples: `examples/api/*.json`.

## Day 3 additions (backward compatible — no existing field removed or renamed)
- `AssessResponse` adds: `listing_id`, `evidence_flags`, `execution{request_id, contract_version, mode, duration_ms, steps[{name,status,duration_ms,error_code}]}`, `provider_status{cv|nlp|mismatch: {status OK|FAILED|NOT_RUN, mode, is_stub, error_code}}`, `policy{policy_id, policy_status, rules_applied[{rule_id, category APPROVED_INVARIANT|PROVISIONAL|UNRESOLVED, effect}]}`.
- `HealthResponse` adds `application_status`, `provider_readiness` (STUB_READY | UNAVAILABLE | REAL_REGISTERED_NOT_PROBED), `real_integrations`.
- `ErrorDetail` adds `request_id`; every response carries `X-Request-ID`.
- New error codes `CV_/NLP_/MISMATCH_PROVIDER_TIMEOUT` (reported in `provider_issues`, HTTP 200).
- Engine: `AssessmentOrchestrator` (`app/services/orchestrator.py`) — CV ‖ NLP in parallel with bounded waits, then mismatch, then `ReviewPolicy.evaluate`. `run_stub_assessment` is a thin compatibility wrapper.
- Seven shared schemas unchanged. Mode REAL is derived from provider metadata (all three providers real).

## Day 4 additions (backward compatible — no field removed/renamed; seven schemas unchanged)
- `AssessResponse` adds `suggestion_views[]` (kind REPLACEMENT|REVIEW_NOTE|UNKNOWN, template_id/version, reason_code, status, `requires_seller_decision`, explanation), `suggestion_skipped[]` ({field, code, detail}; not persisted), `suggestion_issues[]` (non-fatal), `suggestion_policy` (config id/status/threshold, PROVISIONAL). `suggested_fixes` is now populated by `SuggestedFixEngine` (was always `[]`).
- `ListingResponse` adds `suggestion_views[]`. `QueueResponse` adds `total_matching`, `limit`, `offset`, `sort`, `has_more`, `scan_truncated` (`total` keeps its Day-3 meaning = items in the page).
- `GET /review-queue` gains `sort` = priority|severity|oldest|newest (invalid ⇒ 422 `INVALID_QUEUE_FILTER`).
- `POST /listings/{id}/decisions`: new checks `404 SUGGESTION_NOT_FOUND`, `409 SUGGESTION_ALREADY_DECIDED`, EDIT-unchanged ⇒ 422; the 501 body carries `details[0]` (`decision_valid`, `persisted:false`, `published:false`, `would_set_suggestion_status`). Behaviour change from Day 3: an unknown `suggestion_id` used to reach 501, now 404.
- `execution.steps` gains a `suggestions` step. New engine/ids/templates: see `docs/SUGGESTION_ENGINE.md`.
- New stable error codes: `SUGGESTION_NOT_FOUND`, `SUGGESTION_ALREADY_DECIDED`; `SUGGESTION_GENERATION_FAILED` (inside the 200 body only). The spec's INVALID_REVIEW_FILTER = existing `INVALID_QUEUE_FILTER`; UNSUPPORTED_ATTRIBUTE / UNSAFE_SOURCE_SPAN / SUGGESTION_NOT_ELIGIBLE are *skip codes* in `suggestion_skipped`, not HTTP errors (a suggestion that is ineligible is a normal outcome, not a failed request).
- `SuggestedFix` field semantics (no schema change): `original_text` = seller title; `proposed_text` = proposed title (REPLACEMENT) or review note (REVIEW_NOTE) — read `suggestion_views[].kind`.

## Review-ready candidate
Contract `1.0.0-draft`, revision `2026-11-18-r2` is a **candidate for team review — NOT frozen, NOT approved**. Freeze needs explicit team confirmation (logged in DECISION_REGISTER).
Day-2 audit result: **no schema field, enum or nullability changes** (backward compatible with Day 1 examples). Observations left open: `seller_description` accepts `""` (treated as present-but-empty; D-07), `MismatchFinding.confidence` means *image-side confidence* (M1 to confirm), provider issues live in the API envelope only (D-21).

## Changelog
- 2026-11-19-r3 (Day 4): schemas unchanged; SuggestedFixEngine, templates, review queue sort/paging, decision validation (see Day 4 additions). Example SuggestedFix/decision are now engine-produced (content-derived ids `SUG-…`), so `examples/` values changed while staying valid.
- 2026-11-18-r2 (Day 3): additive API metadata (above), orchestrator, `ReviewPolicy.evaluate`, repository ordering/pagination semantics (PROPOSED), provider conformance tooling, scenarios A–Q. Contract version string unchanged (`1.0.0-draft`); schemas unchanged.
- 2026-11-17-r1 (Day 2): no schema changes. Added ErrorCode enum, adapter validation, `provider_issues`, `/review-queue` stub demo, `/health` check details, decision 404-before-501, repository `get_assessment` + errors, scenarios F/G/H, `examples/api/*`.
  Behaviour changes from Day 1 (need M5/M6 ack): `/assess` 422 code `VALIDATION_ERROR`→`INVALID_LISTING_INPUT`; `/review-queue` 501→stub 200; 501 code `NOT_IMPLEMENTED`→`PERSISTENCE_NOT_IMPLEMENTED`; `/health` `providers` values are objects instead of strings; decisions for unknown listing → 404.
- 1.0.0-draft (16 Nov 2026): initial proposal.


## Day 5 partial status (2026-11-20)
No public API behavior was changed. SQLite is not integrated. POST seller decisions still returns 501 after validation, and GET queue uses in-memory repository. Health correctly reports `durable=false`.
