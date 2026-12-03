# Database integration fixes (working copy)

1. **Migration location**: `sqlite_migrator.DEFAULT_MIGRATIONS_DIR` expects `app/repositories/sqlite_migrations/`. Placed the original `0001_initial.sql` there unchanged. No schema replacement.
2. **Missing test folder**: Member 2's `test_explicit_migrate_returns_applied_versions` opened a SQLite file before creating its `sub/` parent; corrected only the test fixture (`mkdir`). Production SqliteRepository already creates parents.
3. **Foreign key / suggestion**: shared `tests/repository_contract.py` tried to store SellerDecision for suggestion S1 without storing S1. Corrected the reusable test fixture to persist SuggestedFix before decision, preserving FK checks. Also aligned the ordering fixture's referenced suggestion IDs.
4. **Empty-title CHECK**: changed the misleading corruption-test assertion to expect `sqlite3.IntegrityError`. Kept `CHECK(length(seller_title)>0)`.
5. **Transactions**: added nested SAVEPOINT support and `save_listing_assessment()` to Member 2's repository in the isolated backend copy so the HTTP assessment operation is atomic. Added rollback unit test. Original owner archive is not modified. Review the local diff before merging upstream.
6. **Connections**: preserved RLock, busy timeout, WAL, FK per connection and connection close. Existing Member 2 concurrency and locking tests pass. No production multi-process load test performed.
7. **Storage selection**: STUB by default, SQLITE via `SMARTLISTING_STORAGE_MODE=SQLITE` and configurable `SMARTLISTING_SQLITE_PATH`. No fallback on storage error.
8. **Seller API**: SQLite durable store persists decision and returns 201; stub store returns existing 501. Replays idempotent; another decision for same suggestion returns 409 at API layer.

Verified: `python -m pytest -q`: 454 passed. All observed on Linux, not Windows.
