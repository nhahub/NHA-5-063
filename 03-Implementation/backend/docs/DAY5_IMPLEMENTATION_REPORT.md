# Day 5 — SQLite integration report (working-copy implementation)

## Verified results (Linux, Python runtime in container)
- Original Day 4 baseline: **362 passed**.
- Partial Day 5 pre-database state: **367 passed**.
- Original Member 2 database suite after correct placement in `app/repositories/sqlite_migrations/`: **82 passed, 3 failed**. Failure root causes were fixtures/contracts, not a reason to remove constraints.
- Complete combined regression with database and API smoke tests: **454 passed, 0 failed**, measured locally after integration.
- HTTP smoke via FastAPI TestClient: SQLite mode `GET /health` 200, `POST /assess` 200, `GET /listings/{id}` 200, `GET /review-queue` 200, `POST /listings/{id}/decisions` 201, duplicate identical replay 201 and conflicting decision 409.
- Database reopened after app closed: verified persisted listing, assessment, suggestion, and seller decision.
- New atomic assessment method wraps listing and assessment persistence in one transaction (nested SAVEPOINTs); rollback test passes.

## Scope and provenance
- Member 2 owner ZIP supplied independently. Its `0001_initial.sql`, `sqlite_migrator.py` and `sqlite_repository.py` were integrated into an isolated working copy. One transactional API integration method and savepoint handling were added locally, pending team review.
- Original migration SQL is unchanged. Raw mapping/processed CSVs untouched and not bundled.
- Seven original Pydantic schemas retained. Stub tests continue using 501 decision behavior, while SQLite mode writes a real decision.
- Seller choice ACCEPT is persisted as an append-only event; catalog title is never overwritten/published. The stored `SuggestedFix.status` remains PROPOSED; the decision response reports its proposed terminal status, but a materialized status transition is **not implemented**. UI should derive decision status from saved decision history until team approves a database projection.
- Mocks remain for CV/NLP/mismatch; this is not real inference. Q-01/Q-02 and suggestion settings remain provisional.
- The 5-category scope and the `home` category appearing in val master_5 still require member confirmation; no splits altered.

## Remaining work
- Real CV/NLP and mismatch providers from Habiba/Kenzy; team signoff on canonical labels, review rules and seller decision state projection.
- Reassess concurrency for multi-worker production deployment. Tests here were Linux only, not Windows PowerShell.
