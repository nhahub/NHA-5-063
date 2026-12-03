# Seller Decision Contract (Day 4 preparation) — persistence NOT implemented
`POST /listings/{id}/decisions` validates and plans; it **always ends in 501 `PERSISTENCE_NOT_IMPLEMENTED`** until Samah's repository is integrated (planned Nov 27). Nothing is stored, acknowledged as saved, applied to the listing, or published. Code: `app/services/decision_service.py` (`plan_decision`, pure).

## Check order → response
1. Body invalid (`choice` not ACCEPT/EDIT/IGNORE, EDIT without text, ACCEPT/IGNORE with text, naive timestamp, blank ids) → **422 `INVALID_SELLER_DECISION`**
2. Path `listing_id` ≠ body → **422 `INVALID_SELLER_DECISION`**
3. Listing unknown → **404 `LISTING_NOT_FOUND`**
4. Suggestion unknown for this listing → **404 `SUGGESTION_NOT_FOUND`**
5. Suggestion already has a *different* decision, or is not `PROPOSED` → **409 `SUGGESTION_ALREADY_DECIDED`** (can only occur once a real repository holds decisions; tested with the stub repository acting as M2)
6. `EDIT` whose text equals the original → **422 `INVALID_SELLER_DECISION`**
7. Valid → **501**, body `details[0] = {decision_valid: true, persisted: false, published: false, replay, suggestion_id, would_set_suggestion_status}`. UI must show "not saved".

## State transitions (contract for the future implementation; PROPOSED → terminal, one decision per suggestion)
| choice | suggestion status | Meaning |
|---|---|---|
| ACCEPT | ACCEPTED | REPLACEMENT: seller accepts the proposed title. REVIEW_NOTE: seller acknowledges the note (no text change) — semantics to confirm (D-34) |
| EDIT | EDITED | seller's own text in `edited_text` (1..300 chars) |
| IGNORE | IGNORED | dismissed |
Idempotency: same `decision_id` + identical content = replay (no-op, `replay: true`); same suggestion + different content = 409. History is append-only. Publishing/applying text to a live listing is **out of scope** and prohibited; `plan.seller_title_after` is only a preview of the seller's title.

## Repository requirements (for Samah) — `save_seller_decision` must be atomic with the suggestion status update (or derive status from decisions), idempotent by `decision_id`, raise `ListingNotFoundError`/`DecisionConflictError`; `get_seller_decisions` ordered by `decided_at` ASC. Details: `docs/DATABASE_HANDOFF.md`.
