# Database Handoff — Member 2 (SQLite repository)
Contract `1.0.0-draft` rev `2026-11-18-r2`. M2 owns SQLite schema, migrations, repository, provenance. M4 owns routes/orchestration. **No database schema is defined here**; the in-memory stub is a behavioural reference only (`durable = False`).

## 1. Protocol (`app/repositories/interfaces.py` — exact signatures)
```python
class ListingRepository(Protocol):
    durable: bool
    def save_listing(self, listing: ListingInput) -> None
    def save_assessment(self, assessment: ListingAssessment, suggested_fixes: Sequence[SuggestedFix] = ()) -> None
    def get_listing(self, listing_id: str) -> Optional[ListingRecord]
    def get_assessment(self, listing_id: str) -> Optional[ListingAssessment]
    def list_review_queue(self, state: Optional[ReviewState] = None, limit: int = 50, offset: int = 0) -> list[ListingRecord]
    def save_seller_decision(self, decision: SellerDecision) -> None
    def get_seller_decisions(self, listing_id: str) -> list[SellerDecision]
class ListingRecord(BaseModel): listing: ListingInput; assessment: Optional[ListingAssessment]; suggested_fixes: list[SuggestedFix]
```
Exceptions: `RepositoryError` (base), `ListingNotFoundError(RepositoryError, KeyError)`, `DecisionConflictError(RepositoryError)`.

## 2. Semantics (PROPOSED — M2+M4 confirm in the decision log, D-20)
| Topic | Rule |
|---|---|
| Identifiers | `listing_id`, `suggestion_id`, `decision_id`: stable strings ≤64 chars, pattern `[A-Za-z0-9][A-Za-z0-9._:-]*`. `listing_id` is the key of listing + assessment |
| Objects | Always the shared Pydantic models; return models, never rows/dicts |
| Timestamps | `assessed_at`, `decided_at` are tz-aware; store UTC ISO-8601; return tz-aware. Naive values never reach the repo (schemas reject them) |
| Missing records | `get_*` return `None` / `[]`; never raise |
| Writes to unknown listing | `save_assessment` / `save_seller_decision` raise `ListingNotFoundError` |
| Storage failure | raise a `RepositoryError` subclass; never leak raw DB errors (routers return generic 503) |
| Upsert | `save_listing`, `save_assessment` are upserts by `listing_id`. Whether older assessments are versioned/kept is OPEN (D-20); the API only reads the latest |
| Transactions | each method atomic; `save_assessment` writes the assessment and its `suggested_fixes` in ONE transaction |
| Idempotency | `save_seller_decision` idempotent by `decision_id` (identical resubmit = no-op; same id + different content = `DecisionConflictError`). Decision history is append-only (immutable) |
| Queue | excludes READY; order: `HIGH_PRIORITY` first, then `assessed_at` ASC, then `listing_id` ASC; `limit` 1..200, `offset` ≥ 0 else `ValueError`; `state` exact filter |
| Decisions order | `decided_at` ASC; ties keep insertion order |
| Restart | a durable implementation must retain all of the above after process restart (not covered by the shared test — add yours) |

Persist today: ListingInput, ListingAssessment (+ nested MismatchReport), SuggestedFix, SellerDecision. OPEN (D-12): also VisualEvidence/TextClaims for audit. Seller decisions have no API write path until persistence is integrated (route returns 501).

## 3. Reusable integration test (run against YOUR class)
```powershell
# from backend\ ; make_repo is a zero-arg callable returning a FRESH EMPTY repository (e.g. in-memory SQLite)
python scripts\check_repository.py my_package.my_repo:make_repo
```
or in pytest:
```python
from tests.repository_contract import run_repository_contract, run_ordering_and_paging_contract
def test_sqlite(tmp_path):
    run_repository_contract(lambda: SqliteRepository(str(tmp_path / "a.db")))
    run_ordering_and_paging_contract(lambda: SqliteRepository(str(tmp_path / "b.db")))
```
Without arguments the script checks the in-memory stub (currently passes). Skeleton class: `examples/repository_handoff_example.py`.

## 4. Wiring
`app = create_app(repo=SqliteRepository("smartlisting.db"))` — set `durable = True`. `/health` then shows `storage.durable: true` but still reports `real_integrations.database: REGISTERED_NOT_VERIFIED` (no DB probe is performed). `/review-queue` stays labelled "STUB_NON_DURABLE_DEMO" until M4 relabels it after the Nov 25 handoff. `POST /listings/{id}/decisions` is switched on by M4 after your repo passes the contract (planned Nov 27).

## Day 4 additions — what Samah must persist (no SQLite schema is defined here)
| Object | Requirement |
|---|---|
| `SuggestedFix` | stored with the assessment (`save_assessment(assessment, suggested_fixes)` atomic). `suggestion_id` is **content-derived** (`SUG-` + 20 hex): stable for identical inputs, new when title/evidence/template change; unique per listing+attribute. Store `status` (PROPOSED → ACCEPTED/EDITED/IGNORED). `template_id` encodes the version and determines `kind` (REPLACEMENT vs REVIEW_NOTE) — nothing else needs persisting. `proposed_text`/`original_text` ≤ 300 chars, Unicode (store UTF-8, no normalisation, no truncation) |
| `ListingAssessment` | unchanged (+ nested MismatchReport). Re-assessing the same `listing_id` replaces the stored assessment **and its suggestions** in one transaction (stub behaviour; versioned history is OPEN, D-20/D-39) |
| Review queue | `list_review_queue(state, limit, offset)` default order unchanged (HIGH_PRIORITY first, oldest first, listing_id). The API re-sorts in memory for `sort=` options over ≤1000 rows; a durable indexed sort/filter is a later optimisation (D-26) |
| `SellerDecision` | append-only; idempotent by `decision_id`; `DecisionConflictError` on same id + different content; `ListingNotFoundError` for unknown listing. The route already rejects unknown suggestion (404), already-decided suggestion (409) using `get_seller_decisions` — your implementation must make that list reflect committed decisions |
| Suggestion status update | when a decision is committed, set the suggestion status in the SAME transaction (ACCEPT→ACCEPTED, EDIT→EDITED, IGNORE→IGNORED) or derive it from decisions on read; never leave PROPOSED after a committed decision |
| Not persisted today (open) | `suggestion_skipped` observations, engine config id/version (D-38) |
Verification: `python scripts\check_repository.py pkg.mod:make_repo` (base + ordering/paging contract) — extend with your restart-retention and decision-atomicity tests. The route's **501 stays** until your repo passes and M4 switches the persistence call on (planned Nov 27).
