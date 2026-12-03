# NLP Integration Guide — Member 1 (TextClaims + MismatchReport)
Contract `1.0.0-draft` rev `2026-11-18-r2` (candidate, not frozen). **Stub data below comes from the mock providers — it shows the SHAPE, not what correct NLP should output.**
Scope: Product Type and Color only. No Gender/Brand/Material/Size, no Title–Description matching (the description is available but unused).

## 1. What you receive / return
- `NLPProvider.extract(listing_input: ListingInput) -> TextClaims` — read `seller_title` (optional `seller_description`, `seller_category`).
- `MismatchProvider.compare(visual_evidence: VisualEvidence, text_claims: TextClaims) -> MismatchReport`.
- Protocols: `app/providers/interfaces.py`. Both need a `meta: ProviderMeta` attribute (`mode=REAL`, `is_stub=False`).

## 2. Input examples (ListingInput)
English (scenario O) and Arabic (scenario N):
```json
{
  "listing_id": "DEMO-LST-001",
  "product_id": "DEMO-PROD-LST-001",
  "image_path_or_upload_ref": "upload://demo/DEMO-LST-001.jpg",
  "seller_title": "DEMO Blue Summer Dress"
}
```
```json
{
  "listing_id": "DEMO-AR-001",
  "product_id": "DEMO-PROD-AR-001",
  "image_path_or_upload_ref": "upload://demo/DEMO-AR-001.jpg",
  "seller_title": "فستان أزرق صيفي"
}
```

## 3. Expected TextClaims JSON (shape; Arabic example from the stub fixture)
```json
{
  "listing_id": "DEMO-AR-001",
  "claimed_type": "dress",
  "claimed_color": "blue",
  "source_spans": [
    {
      "attribute": "PRODUCT_TYPE",
      "text": "فستان",
      "start": 0,
      "end": 5,
      "source_field": "title"
    },
    {
      "attribute": "COLOR",
      "text": "أزرق",
      "start": 6,
      "end": 10,
      "source_field": "title"
    }
  ],
  "language_tag": "ar",
  "extraction_flags": [],
  "provider_meta": {
    "provider_name": "mock_nlp",
    "mode": "STUB",
    "is_stub": true,
    "note": "STUB: deterministic fixture, not an NLP model"
  }
}
```
Rules: `claimed_*` = `null` when the title contains no such attribute (never guess). `source_spans` only for attributes that have a claim; `start`/`end` index into the field named by `source_field`. `language_tag` ∈ `en|ar|mixed|unknown`. `extraction_flags` are UPPER_SNAKE strings. Claim values are free text until M2 freezes the canonical vocabularies (D-05/D-06): agree labels with M2/M3 so `predicted_type`/`claimed_type` use the same canonical names.

## 4. Expected MismatchReport JSON (shape; color-mismatch example, scenario C)
```json
{
  "listing_id": "DEMO-LST-002",
  "attributes": [
    {
      "name": "PRODUCT_TYPE",
      "status": "MATCH",
      "reason_code": "TYPE_MATCH",
      "severity": "NONE",
      "confidence": 0.93,
      "image_value": "dress",
      "text_value": "dress"
    },
    {
      "name": "COLOR",
      "status": "MISMATCH",
      "reason_code": "COLOR_CONFLICT",
      "severity": "MAJOR",
      "confidence": 0.9,
      "image_value": "blue",
      "text_value": "red"
    }
  ],
  "rule_version": "STUB-RULES-0",
  "provider_meta": {
    "provider_name": "mock_mismatch",
    "mode": "STUB",
    "is_stub": true,
    "note": "STUB: literal string comparison, not the real M1 rules"
  }
}
```
Status rules (enforced by `MismatchFinding`): `MATCH` ⇒ severity `NONE` and both values present; `MISMATCH` ⇒ concrete severity (not NONE/UNKNOWN) and both values; `MISSING` ⇒ text has no claim, `text_value` null, severity `NONE`; `UNDETERMINED` ⇒ image side unknown/low-confidence/unavailable, severity `UNKNOWN`. One finding for `PRODUCT_TYPE` and one for `COLOR`, no duplicates. **Absent claim is MISSING, never MATCH.** `reason_code`: UPPER_SNAKE; recommended codes in `ReasonCode` (add yours + tell M4). `rule_version` required. Severity values are PROVISIONAL (D-13); `confidence` currently means the image-side confidence (please confirm).

## 5. Mock VisualEvidence to develop against
`MockCVProvider().predict(listing)` or `examples/sample_visual_evidence.json`. Example for the same Arabic listing:
```json
{
  "listing_id": "DEMO-AR-001",
  "predicted_type": "dress",
  "predicted_color": "blue",
  "type_state": "PREDICTED",
  "color_state": "PREDICTED",
  "type_confidence": 0.92,
  "color_confidence": 0.9,
  "clip_type": null,
  "image_flags": [],
  "model_version": "STUB-CV-0",
  "provider_meta": {
    "provider_name": "mock_cv",
    "mode": "STUB",
    "is_stub": true,
    "note": "STUB: deterministic fixture, not a trained CV model"
  }
}
```
Fixture ids: see `app/scenarios.py` (A–Q). Low-confidence/unknown evidence: `DEMO-LST-005`, `DEMO-LST-008`, `DEMO-UNKNOWN-CV`.

## 6. Validation & error requirements
- Copy `listing_id` unchanged onto every object. A different id ⇒ output discarded, `PROVIDER_OUTPUT_INVALID`, listing → NEEDS_REVIEW.
- Output is re-validated by `app/providers/adapters.py` (types, 0–1 confidences, status/severity rules).
- Raise `app.providers.interfaces.ProviderError` for expected failures; any exception becomes `NLP_PROVIDER_UNAVAILABLE` (message never shown to clients).
- Calls are bounded (default `provider_timeout_seconds=10`, NOT a measured value); a timeout ⇒ `NLP_PROVIDER_TIMEOUT`. Keep `extract` pure/stateless: an abandoned timed-out call cannot be killed.
- Do not do I/O or load lexicons per request; load once in `__init__`.

## 7. Replacement procedure (exact)
1. Copy `examples/adapters/nlp_adapter_example.py` (runnable template: extracts nothing, returns UNDETERMINED — safe).
2. Implement `extract` / `compare` in your module (e.g. `text_claims.py`, `mismatch_rules.py`).
3. Check conformance (not accuracy): `python scripts\check_provider.py nlp your_pkg.your_module:YourNLP` and `... mismatch your_pkg.your_module:YourMismatch`.
4. Register: `app = create_app(nlp=YourNLP(), mismatch=YourMismatch())` (or in `app/main.py`, one line). No schema/route change needed.
5. Run `python -m pytest -q` and `python scripts\run_scenarios.py` (scenarios that depend on mock fixtures will differ — QA/M4 adapt expectations, not you).
6. Real vs stub is derived from your `meta` — the API then reports `mode: REAL` only if ALL three providers are real.

## Day 4 — how the suggestion engine consumes your output (Kenzy)
Your module is unchanged; the engine reads what you already return:
- `MismatchReport.attributes[]`: only `MISMATCH` (and, if the business rule is enabled, `MISSING`) can lead to a suggestion. `UNDETERMINED`/`MATCH` never do. `image_value`/`text_value` must equal the VisualEvidence prediction / your `claimed_*` (case-insensitive) or the suggestion is dropped as stale (`EVIDENCE_INCONSISTENT`).
- `TextClaims.source_spans` (**please check these carefully — a wrong span makes the engine fall back to a review note**): `source_field="title"`, offsets are **Python str code-point indexes into the ORIGINAL `seller_title`** (not normalised text), `text` must be exactly `title[start:end]`. Exactly **one** span per attribute allows a title replacement; several spans (e.g. the same colour twice) ⇒ review note; none ⇒ review note. Do not emit spans for attributes with no claim (schema rejects it).
- `language_tag` must be `en` or `ar` for a replacement (the display word is chosen per language; `mixed`/`unknown` ⇒ review note).
- Claim values are matched to the display vocabulary by canonical name (lower-cased): align labels with Samah's canonical tables.
The engine never edits your claims or severities and never replaces your matching logic. Example (stub): scenario U `فستان أحمر صيفي`, spans `فستان`[0:5], `أحمر`[6:10] ⇒ proposed `فستان أزرق صيفي`.
