# Review Queue (Day 4) — STUB, in-memory, NOT durable
`GET /review-queue` is a **preview** over the in-memory repository, labelled `queue_status: STUB_NON_DURABLE_DEMO`, `storage.durable: false`. It is not the final persistent queue. Code: `app/services/review_queue.py` (service) + route in `app/routers/listings.py`. The repository protocol is unchanged (M2 only needs the default order); the service re-sorts in memory and scans at most 1000 rows (`scan_truncated` tells you).

## Query parameters (all validated; any invalid value ⇒ 422 `INVALID_QUEUE_FILTER`)
| param | values | default |
|---|---|---|
| `state` | `NEEDS_REVIEW`, `HIGH_PRIORITY` (`READY` is rejected — READY items are not queued) | all queued states |
| `sort` | `priority`, `severity`, `oldest`, `newest` | `priority` |
| `limit` | 1..200 | 50 |
| `offset` | ≥ 0 | 0 |
(The spec's name `INVALID_REVIEW_FILTER` maps to the existing stable code `INVALID_QUEUE_FILTER`; no new code was introduced.)

## Ordering (deterministic; ties → listing_id ascending)
- `priority`: state (HIGH_PRIORITY first) → severity (CRITICAL, MAJOR, UNKNOWN, MINOR) → `assessed_at` ascending (oldest first).
- `severity`: severity → state → oldest. `oldest` / `newest`: by `assessed_at`.
Severity ranking (UNKNOWN just below MAJOR) is **PROVISIONAL** (Q-02, D-36). Repeated calls return identical pages; pages never overlap.

## Response
`items[]` are the same objects as `GET /listings/{id}` (listing, assessment, `suggested_fixes`, `suggestion_views`, storage). Paging: `total` = items in this page (Day-3 meaning kept), `total_matching`, `limit`, `offset`, `sort`, `has_more`, `scan_truncated`.
The queue never changes review states, never approves anything. Limitations: lost on restart; no authorisation; no per-reviewer assignment; ranking is provisional. Durable queue = Samah's repository + a later indexed query (D-26).
