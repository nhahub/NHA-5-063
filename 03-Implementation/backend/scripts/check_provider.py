"""Conformance check for a CV / NLP / mismatch provider (Members 3 and 1). Not an accuracy evaluation.
Usage (from backend/):  python scripts/check_provider.py <cv|nlp|mismatch> <module>:<factory> [--stub]
Examples:
  python scripts/check_provider.py cv examples.adapters.cv_adapter_example:MyCVAdapter
  python scripts/check_provider.py nlp app.providers.mock_nlp:MockNLPProvider --stub
Exit 0 = conforms."""
import importlib
import os
import sys
from pathlib import Path

os.environ.setdefault("SMARTLISTING_LOG", "off")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.providers.conformance import check_cv_provider, check_mismatch_provider, check_nlp_provider  # noqa: E402
from app.providers.mock_cv import MockCVProvider  # noqa: E402
from app.providers.mock_nlp import MockNLPProvider  # noqa: E402
from app.scenarios import SCENARIOS, listing_payload  # noqa: E402
from app.schemas import ListingInput  # noqa: E402


def main() -> int:
    if len(sys.argv) < 3 or sys.argv[1] not in ("cv", "nlp", "mismatch"):
        print(__doc__); return 2
    kind, target, expect_real = sys.argv[1], sys.argv[2], "--stub" not in sys.argv
    mod, _, attr = target.partition(":")
    provider = getattr(importlib.import_module(mod), attr)()
    listings = [ListingInput(**listing_payload(sc)) for sc in SCENARIOS
                if sc["name"] not in ("invalid_provider_payload", "cv_timeout", "cv_provider_unavailable", "nlp_provider_unavailable")]
    if kind == "cv":
        bad = check_cv_provider(provider, listings, expect_real, deterministic=True)
    elif kind == "nlp":
        bad = check_nlp_provider(provider, listings, expect_real, deterministic=True)
    else:
        pairs = [(MockCVProvider().predict(l), MockNLPProvider().extract(l)) for l in listings]
        bad = check_mismatch_provider(provider, pairs, expect_real)
    for b in bad:
        print("VIOLATION:", b)
    print(f"{kind} provider conforms ({len(listings)} sample listings)" if not bad else f"{len(bad)} violation(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
