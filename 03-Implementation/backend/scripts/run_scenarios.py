"""Runs scenarios A-Q through the orchestrator with STUB providers (no HTTP server needed).
Usage (from backend/):  python scripts/run_scenarios.py [--json]
Exit 0 = every expectation met. Output proves CONTRACT/PLUMBING behaviour only — not model accuracy."""
import json
import os
import sys

os.environ.setdefault("SMARTLISTING_LOG", "off")
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.scenarios import SCENARIOS, check_scenario, run_scenario  # noqa: E402

rows, failed = [], 0
for sc in SCENARIOS:
    r = run_scenario(sc)
    bad = check_scenario(sc, r)
    failed += bool(bad)
    rows.append({"id": sc["id"], "name": sc["name"], "listing_id": sc["listing_id"], "mode": r.mode.value,
                 "review_state": r.assessment.review_state.value, "issues": [i.code.value for i in r.issues],
                 "failures": bad})
if "--json" in sys.argv:
    print(json.dumps(rows, indent=2, ensure_ascii=False))
else:
    print("STUB / DEMO MODE - plumbing check only; review_state is the INTERIM provisional policy.")
    for x in rows:
        print(("PASS" if not x["failures"] else "FAIL"), x["id"], x["name"].ljust(30), x["review_state"].ljust(13), x["issues"], x["failures"] or "")
    print(f"\n{len(rows) - failed}/{len(rows)} scenarios met expectations")
raise SystemExit(1 if failed else 0)
