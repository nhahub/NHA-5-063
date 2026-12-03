# Day 5 baseline audit

- Source: uploaded `smartlisting-copilot-day4.zip`, inspected in an isolated copy.
- **Before modifications:** `python -m pytest -q`: **362 passed in 12.93 seconds** (Linux environment, Python 3.13).
- App: `app/main.py` (`create_app`); seven shared Pydantic models in `app/schemas.py`.
- Repository protocol: `app/repositories/interfaces.py`; active implementation: `InMemoryStubRepository`.
- Mock CV/NLP/mismatch provider implementations present; assessment orchestrator, suggestion engine, review queue and seller-decision validation present.
- Seller decision endpoint currently validates then returns **501**; no durable decision persistence.
- SQLite owner archive is **NOT SUPPLIED** among the four current attachments (Day4 ZIP, mapping ZIP, processed ZIP, instruction TXT). Day4 ZIP has no SQLite migrator, migration SQL, repository or SQLite tests. Database baseline tests not executable.
- Do not confuse historical 296/3 observations with verified results.
