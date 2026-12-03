# NLP contract handoff

Use `RealNLPProvider.extract(ListingInput) -> TextClaims` and production `CanonicalMismatchProvider.compare(VisualEvidence, TextClaims) -> MismatchReport`. Raw claims retain detailed evidence; canonicalization at comparison boundary uses `CanonicalMapping` version `cc89b9419c8d`. Backend orchestration normalizes once then uses `compare_prepared`; do not duplicate mappings in frontend. SourceSpan offsets are Python Unicode code-point indexes on original title, end exclusive; `title[start:end] == text`. Pydantic enforces attribute span presence and enum/status rules.

| Reason code | Meaning | Typical status |
| --- | --- | --- |
| TYPE_MATCH | Same canonical category | MATCH |
| TYPE_CONFLICT | Different canonical master category | MISMATCH |
| COLOR_MATCH | Same usable canonical color family | MATCH |
| COLOR_CONFLICT | Different usable color family | MISMATCH |
| TEXT_CLAIM_ABSENT | No extracted attribute claim | MISSING |
| TEXT_CLAIM_UNCERTAIN | Ambiguous or unmapped title claim | UNDETERMINED |
| IMAGE_PREDICTION_UNKNOWN | Unavailable usable image value | UNDETERMINED |
| UNSUPPORTED_CATEGORY | Image category outside mapping | UNDETERMINED |
| LOW_CONFIDENCE | Image confidence below provisional threshold | UNDETERMINED |
| PROVIDER_FAILURE | Provider unavailable | UNDETERMINED |


Canonical comparison refuses unavailable, multi/unknown and low-confidence evidence rather than MATCH. M4 owns queue routing, overall severity, suggestion generation and seller decisions. Use response metadata: provider NLP/rules REAL (deterministic), CV STUB, aggregate STUB. No suggestion may autonomously publish. See `docs/API_CONTRACT.md`, `docs/PROVIDER_CONFIGURATION.md`, `docs/DECISION_REGISTER.md`. M3 supplies real canonical predictions and confidence validation; M5 renders returned reason codes/controlled suggestion explanations.
