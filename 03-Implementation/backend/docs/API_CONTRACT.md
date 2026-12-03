> **PreCV historical baseline.** Current REAL implementation, evidence and partial M4 decisions: [REAL_MULTIMODAL_RELEASE.md](REAL_MULTIMODAL_RELEASE.md). Current frontend wiring: [FRONTEND_REAL_HANDOFF.md](FRONTEND_REAL_HANDOFF.md). Earlier CV-pending statements and counts below are retained for audit, not current status.

# API & data contract — 1.0.0-draft (current candidate)

**Proposed, not frozen or approved.** Seven shared schema field sets unchanged; additive HTTP endpoints and typed envelopes. `app/schemas.py`, `app/api_models.py`, `app/enums.py`, router decorators and live `/openapi.json` are authoritative. Base URL `http://127.0.0.1:8000`; no accounts/auth, local demo only. All JSON UTF-8; image endpoint is raw bytes, not multipart. IDs match across entities. `X-Request-ID` is returned; `/assess` also returns `X-SmartListing-Mode`.

| Method / path | Input | Success | Failure / semantics |
|---|---|---|---|
| GET /health | none | 200 HealthResponse | process/metadata/DB connectivity only; not inference |
| POST /uploads/images | raw single JPEG/PNG bytes; image/jpeg, image/png or application/octet-stream | 201 ImageUploadResponse | 413 IMAGE_TOO_LARGE; 415 UNSUPPORTED_IMAGE_MEDIA_TYPE; 422 INVALID_IMAGE; 503 IMAGE_STORAGE_UNAVAILABLE |
| POST /assess | ListingInput JSON | 200 AssessResponse | 422 INVALID_LISTING_INPUT or INVALID_IMAGE; 503 STORAGE_UNAVAILABLE; provider failures may still return 200 but non-READY with provider_issues |
| GET /listings/{listing_id} | path ID | 200 ListingResponse | 404 LISTING_NOT_FOUND; 503 |
| GET /review-queue | optional state NEEDS_REVIEW/HIGH_PRIORITY/READY, sort priority/severity/oldest/newest, limit 1..200, offset >=0 | 200 QueueResponse | 422 invalid filter; 503; READY excluded from queue |
| POST /listings/{listing_id}/decisions | SellerDecision JSON | 201 DecisionResponse | 422 invalid; 404 listing/suggestion; 409 conflict; 501 stub storage; 503 |
| GET /listings/{listing_id}/decisions | path ID | 200 DecisionHistoryResponse | 404/503; append-only decisions and effective_status, including prior events |

## Intake
```json
{"listing_id":"DEMO-LST-001","product_id":"DEMO-P-001","image_path_or_upload_ref":"upload://synthetic/DEMO-LST-001.jpg","seller_title":"Blue shirt","seller_description":null,"seller_category":"apparel"}
```
Mock fixture ref above is for explicit STUB/REAL_NLP only. For a real upload first call `/uploads/images`, then use its exact returned `image_path_or_upload_ref` (content-addressed `upload://<64 hex>.jpg|.png`). REAL mode rejects all opaque/unverified refs, and content-addressed refs are revalidated in every mode. Upload cap 10 MiB and 20 million pixels, one frame, JPEG/PNG byte detection; limits are engineering defaults awaiting approval (IN-03). Returned width/height, mean_luminance (0–255 grayscale), edge_variance (Pillow FIND_EDGES variance on downscaled grayscale interior), image_flags and quality_threshold_status. No numerical quality threshold approved; configurable checks off by default. Upload store `data/uploads` or configured local path. Title required/nonblank, <=300; description optional, <=2000; category optional, <=100; no description extraction. No path traversal or absolute references. IN-01/02/04 still require decision on final validation semantics.

## Assessment
Use `assessment.review_state` (READY, NEEDS_REVIEW, HIGH_PRIORITY), `assessment.overall_severity`, `assessment.inconsistency_level` (current count-based enum), `mismatch_report.attributes` (PRODUCT_TYPE and COLOR; MATCH/MISMATCH/MISSING/UNDETERMINED; confidence may be null), `visual_evidence`, `text_claims`, `evidence_flags`, `provider_status`, `provider_issues`, `policy`, `suggested_fixes`, `suggestion_views`, `suggestion_skipped`, `storage`. Mode STUB when any provider is mock, even with REAL NLP and real SQLite. Do not equate 200 or READY in demo with correctness or publishing. Reason codes and FRS display labels need final approval; see traceability. If quality or provider failure flags present, never treat as ready; review note is not title replacement. `SourceSpan.start/end` use Python Unicode code points into original title, end exclusive.

## Seller decision example
```json
{"decision_id":"DEC-001","listing_id":"DEMO-LST-002","suggestion_id":"<actual returned suggestion_id>","choice":"EDIT","edited_text":"My blue shirt","decided_at":"2026-11-28T12:00:00Z"}
```
For ACCEPT/IGNORE omit edited_text or send null. EDIT requires changed nonblank text, max 300. For REVIEW_NOTE ACCEPT means acknowledgment, not a title change. Response: decision_id, listing_id, suggestion_id, choice, suggestion_status, persisted, published (always false), replay. Identical replay returns 201 replay=true; conflicting action 409. GET decision history returns listing_id, decisions (SellerDecision[]), effective_status (map suggestion_id -> PROPOSED/ACCEPTED/EDITED/IGNORED), storage. Use it after refresh; GET listing's immutable SuggestedFix.status stays PROPOSED. Never apply title or publish automatically.

Error envelope: `{"error":{"code":"INVALID_IMAGE","message":"Unreadable image","details":null,"planned_for":null,"request_id":"<id>"}}`. Safe error details, no stack traces. Actual examples: `examples/day6/`, `examples/api/`, `examples/contract.json` and `evidence/final_precv/http_smoke_candidate.json` (mixed providers, NOT real CV). `examples/release_http/` contains extracts of actual smoke responses, including upload and history. `python scripts/validate_examples.py` passed 61/61 existing schema/example checks.

Contract approval remains pending. Earlier API documentation under `docs/historical/` is reference only.
