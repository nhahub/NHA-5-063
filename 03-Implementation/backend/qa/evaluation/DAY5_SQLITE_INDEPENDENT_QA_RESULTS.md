# Day 5 SQLite — actual independent QA run

Date: 2026-11-22

Source: user-provided `smartlisting-copilot-day5.zip` (source files extracted without bundled Windows `.venv`).

Command (from backend root):

```bash
PYTHONPATH=. pytest -q tests /path/to/qa/evaluation/test_member6_independent_day5.py --disable-warnings --maxfail=1
```

**Observed: 461 passed in 13.42s.** Includes the backend test suite and 7 independent Member 6 tests. This is a broader selection than the previously documented 94-pass run.

Separate evaluation/data tests: **17 passed in 0.36s** (including 5 new CV-type manifest checks).

Verified behavior covered by Member 6: SQLite durable status, listing/assessment persistence and reopening, seller decision persistence/replay, conflicting decision rejection, review queue, invalid requests, database isolation.

Limitations: tests use mock CV/NLP providers; no real model evaluation, image integrity verification, or real-model end-to-end integration claimed.
