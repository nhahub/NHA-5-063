# Suggestion Engine (Day 4)
Code: `app/services/suggestion_engine.py` (+ `suggestion_templates.py`). **STUB evidence in, deterministic proposals out. No LLM, no model, no publishing.**
Contract `1.0.0-draft` rev `2026-11-19-r3` (candidate, not frozen). Every threshold/flag below is **PROVISIONAL** (decision register D-29…D-35).

## What it does / does not do
- Input: `ListingInput`, `VisualEvidence?`, `TextClaims?`, `MismatchReport` (all already validated by the adapter layer). Output: `list[SuggestedFix]` (existing schema, unchanged) + a list of *skipped observations* (why nothing/only a note was proposed).
- Proposes a **possible** correction for human review. Neither the title nor the image is assumed to be ground truth; wording never says the seller is "wrong".
- Does **not** decide the review state (ReviewPolicy owns that — verified by a test that toggles suggestions on/off), does not touch the repository, does not apply or publish anything. Every suggestion is `PROPOSED`.
- Wired in `AssessmentOrchestrator` after the assessment is built. If the engine raises or returns something invalid, the assessment is kept and the problem is reported in `suggestion_issues` (`SUGGESTION_GENERATION_FAILED`, non-fatal, no internals).

## Eligibility (evaluated per attribute finding; first failing check wins)
| # | Check | Failure → |
|---|---|---|
| 1 | Engine enabled (`SuggestionConfig.enabled`) | `SUGGESTIONS_DISABLED` |
| 2 | Same `listing_id` on listing / evidence / claims / report | raises → non-fatal issue |
| 3 | Attribute ∈ {PRODUCT_TYPE, COLOR} | `UNSUPPORTED_ATTRIBUTE` (no suggestion) |
| 4 | Finding status: `MATCH` → nothing; `UNDETERMINED` → skip `FINDING_NOT_ACTIONABLE`; `MISSING` → observation `MISSING_CLAIM_OBSERVED`, suggestion only if `suggest_missing_attribute` (default **off**) | — |
| 5 | CV evidence exists and the attribute state is `PREDICTED` | `CV_EVIDENCE_UNAVAILABLE` (nothing image-based is ever invented) |
| 6 | Text claims exist | `NLP_EVIDENCE_UNAVAILABLE` |
| 7 | Finding values equal VisualEvidence/TextClaims values (not stale) | `EVIDENCE_INCONSISTENT` |
| 8 | Confidence present | `CONFIDENCE_UNAVAILABLE` |
| 9 | Confidence ≥ `min_confidence` **and** no `LOW_CONFIDENCE_<ATTR>` flag | `LOW_CONFIDENCE` |
| 10 | No blocking image-quality flag (`BLURRY`, `LOW_RESOLUTION`, `LOW_BRIGHTNESS`) | `IMAGE_QUALITY_BLOCKS` |
Then the kind is chosen: COLOR mismatch → try a **REPLACEMENT**; PRODUCT_TYPE mismatch → **REVIEW_NOTE** unless `allow_type_replacement` (default **off**, D-30). A replacement falls back to a REVIEW_NOTE (never a silent edit) when: no span (`NO_SOURCE_SPAN`), several spans (`AMBIGUOUS_SOURCE_SPANS`), unverifiable span (`UNSAFE_SOURCE_SPAN`), no display word for the predicted value in the title language (`NO_DISPLAY_VOCABULARY`; language must be `en`/`ar`), or the result would be empty/unchanged/over 300 chars/contain control characters (`PROPOSED_TEXT_INVALID`).
`min_confidence = 0.70` is a **placeholder** (not calibrated, not approved; CV confidence is not assumed calibrated). Replace it only with M3's validation-only calibrated value (D-29). Skipped observations are returned by `/assess` but **not persisted**.

## Templates (`TemplateRegistry`, validated at construction)
| template_id | attribute | kind | reason_code |
|---|---|---|---|
| `COLOR_CONFLICT_REPLACE_V1` | COLOR | REPLACEMENT (title with one span replaced) | `COLOR_CONFLICT` |
| `COLOR_CONFLICT_REVIEW_V1` | COLOR | REVIEW_NOTE | `COLOR_CONFLICT` |
| `TYPE_CONFLICT_REPLACE_V1` | PRODUCT_TYPE | REPLACEMENT (off by default) | `TYPE_CONFLICT` |
| `TYPE_CONFLICT_REVIEW_V1` | PRODUCT_TYPE | REVIEW_NOTE | `TYPE_CONFLICT` |
| `MISSING_COLOR_REVIEW_V1` | COLOR | REVIEW_NOTE (only if enabled) | `TEXT_CLAIM_ABSENT` |
| `MISSING_TYPE_REVIEW_V1` | PRODUCT_TYPE | REVIEW_NOTE (only if enabled) | `TEXT_CLAIM_ABSENT` |
Invalid registries (duplicate ids, unknown placeholders, REPLACEMENT with text, bad ids/versions/purposes, missing review template) raise `TemplateConfigError` at startup. Rendering uses single-pass substitution over **trusted template text**; user/provider values are never used as a format string or regex (tested with `{...}`, `(`, `[`, `$`, `\d+`). Wording change ⇒ new `_V2` template id.

## How to read a SuggestedFix (no schema change)
`field` = attribute; `original_text` = the seller title, untouched; `proposed_text` = **REPLACEMENT**: a proposed title; **REVIEW_NOTE**: a note for a human (NOT text to publish). The kind is *derived* from `template_id` (see `suggestion_views[].kind`) so nothing extra has to be stored.

## Source-span safety (`verify_span`)
A span is edited only if: `source_field == title`; `0 <= start < end <= len(title)`; `title[start:end] == span.text` **exactly**; offsets are **Python str code-point indexes into the original `seller_title`** (not normalised, not UTF-16, not bytes). Only that range is replaced; other occurrences of the word stay. Stale spans (title changed after NLP ran), normalised offsets, wrong field, wrong text ⇒ review note. Case of the original word is kept (`RED`→`BLUE`, `Red`→`Blue`).

## Suggestion identity
`suggestion_id = "SUG-" + sha256(canonical JSON of {engine version, template_id, listing_id, field, lower(claimed), lower(predicted), sha256(title)})[:20]`. Deterministic, text is hashed (never exposed), changes when the title/evidence/template changes, identical for repeated identical assessments (no duplicate accumulation: re-assessing replaces the stored fixes). One suggestion per (listing, attribute) — duplicates are dropped.

## Live results (stub scenarios; plumbing only, NOT accuracy)
| id | listing | title | suggestions | skip/observation codes | review_state (provisional) |
|---|---|---|---|---|---|
| C | `DEMO-LST-002` | DEMO Red Summer Dress | COLOR: `COLOR_CONFLICT_REPLACE_V1` → "DEMO Blue Summer Dress" | — | NEEDS_REVIEW |
| R | `DEMO-LST-012` | DEMO Black Shirt | PRODUCT_TYPE: `TYPE_CONFLICT_REVIEW_V1` → "Review: the title says product type 'shirt', but the image evidence suggests 'jacket'. Please verify the product type." | REPLACEMENT_POLICY_DISABLED | NEEDS_REVIEW |
| S | `DEMO-LST-013` | DEMO Cotton T-Shirt | — | MISSING_CLAIM_OBSERVED | READY |
| T | `DEMO-LST-014` | DEMO Red Summer Dress | — | LOW_CONFIDENCE | NEEDS_REVIEW |
| U | `DEMO-AR-002` | فستان أحمر صيفي | COLOR: `COLOR_CONFLICT_REPLACE_V1` → "فستان أزرق صيفي" | — | NEEDS_REVIEW |
| V | `DEMO-UNI-001` | Café 👗 Red Dress | COLOR: `COLOR_CONFLICT_REPLACE_V1` → "Café 👗 Blue Dress" | — | NEEDS_REVIEW |
| W | `DEMO-LST-011` | DEMO Red Red Dress | COLOR: `COLOR_CONFLICT_REVIEW_V1` → "Review: the title says color 'red', but the image evidence suggests 'blue'. Consider checking the product title." | AMBIGUOUS_SOURCE_SPANS | NEEDS_REVIEW |
| X | `DEMO-LST-002` | DEMO Red Summer Dress | COLOR: `COLOR_CONFLICT_REPLACE_V1` → "DEMO Blue Summer Dress" | — | NEEDS_REVIEW |

## Configuration (`SuggestionConfig`, id `SUGGEST-INTERIM-0`, status PROPOSED)
`enabled=True` · `min_confidence=0.70` · `blocking_image_flags={BLURRY,LOW_RESOLUTION,LOW_BRIGHTNESS}` · `allow_type_replacement=False` · `suggest_missing_attribute=False` · `max_title_len=300`. Inject via `Settings(suggestion=SuggestionConfig(...))`; custom templates/vocabulary via `SuggestedFixEngine(config, registry, vocabulary)`.
Display words come from `DEMO_VOCABULARY` — **synthetic**; the real canonical vocabularies belong to Samah (M2, tables) and Kenzy (M1, aliases) (D-05/D-06).

## Tests
`tests/test_suggestion_engine.py` (51 tests, spec cases 1–20 + safety extras), integration in `tests/test_suggestions_api_day4.py` and `tests/test_orchestrator.py`; run `python -m pytest -q tests\test_suggestion_engine.py`.
