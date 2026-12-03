> **PreCV historical baseline.** Current REAL implementation, evidence and partial M4 decisions: [REAL_MULTIMODAL_RELEASE.md](REAL_MULTIMODAL_RELEASE.md). Current frontend wiring: [FRONTEND_REAL_HANDOFF.md](FRONTEND_REAL_HANDOFF.md). Earlier CV-pending statements and counts below are retained for audit, not current status.

# Frontend integration handoff

No Streamlit frontend supplied or implemented. Backend contract is technically usable but still draft pending reviewer approval. Configure server in REAL_NLP + SQLITE for demo, not REAL inference. Frontend should use an HTTP client and never import repository or ML internals. `GET /health` at launch: show mixed-provider banner if CV stub, durable storage indicator, draft contract status. If DB unavailable, show error, do not claim saved.

1. Seller selects one image. `POST /uploads/images` with `content=image_bytes`, `Content-Type=image/jpeg` or image/png (or application/octet-stream); no multipart. On 201 keep returned reference; show dimensions/quality status and flags. On 413/415/422/503 display safe error and do not assess. For fixture-only demo, `examples/day6/*.json` uses opaque synthetic references; never substitute those in REAL mode.
2. Submit `POST /assess` with required listing_id, product_id, returned reference, seller_title; optional seller_category, seller_description. No NLP description extraction. Show review_state, severity, type/color findings, available confidence, reason code, and `provider_issues` even on HTTP 200. Do not show absence or unknown as match. `suggestion_views.kind` distinguishes replacement from review note; use `suggested_fixes.original_text` and `proposed_text` side-by-side for replacement, explanation separately. Do not use image confidence as verified correctness.
3. Review queue `GET /review-queue?state=NEEDS_REVIEW&sort=priority&limit=50&offset=0` or omit state for both review states. Use `total_matching`, `has_more`, `scan_truncated`; no READY rows. `GET /listings/{id}` retrieves latest stored assessment. After refresh also call `GET /listings/{id}/decisions` for effective statuses and history, not immutable proposal status. Render `HIGH_PRIORITY` as critical/high-priority review only after FRS terminology approval.
4. Seller action `POST /listings/{id}/decisions` with actual suggestion ID and unique decision ID, choice ACCEPT/EDIT/IGNORE, timezone-aware decided_at, edited_text only for EDIT. Success 201 persisted=true, published=false; replay identical payload safe, conflict 409, missing 404, invalid 422. Disable further action for terminal effective status. ACCEPT/EDIT/IGNORE never changes stored original title or publishes; acknowledge a review note rather than treating its text as a title.

Python HTTP sample (inside frontend; no Streamlit code):
```python
import httpx
base = 'http://127.0.0.1:8000'
with httpx.Client(base_url=base, timeout=30) as c:
    up = c.post('/uploads/images', content=image_bytes,
                headers={'Content-Type': 'application/octet-stream'})
    up.raise_for_status()
    body = {'listing_id': listing_id, 'product_id': product_id,
            'seller_title': title, 'seller_category': category,
            'image_path_or_upload_ref': up.json()['image_path_or_upload_ref']}
    result = c.post('/assess', json=body)
    result.raise_for_status()
    assessment = result.json()
```
Variables are supplied by UI; handle HTTP errors, timeouts and provider_issues explicitly. Actual requests: `examples/day6/clean.json`, `category_mismatch.json`, `color_mismatch.json`, `missing_color.json`, `cv_provider_exception.json`; response examples in `examples/release_http/`; actual decision workflow in smoke evidence. For interim policy missing claim may be READY with MISSING; candidate profile routes to NEEDS_REVIEW. Do not hardcode a policy outcome without reading backend status. Original seven schemas unchanged. `API_CONTRACT.md` provides full payload and error contract. Full one-screen flow, warnings/labels, keyboard/usability and seller walkthroughs require actual frontend and users; not yet verified.
