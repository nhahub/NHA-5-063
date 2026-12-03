"""Member 2: run the shared repository contract against YOUR implementation.
Usage (from backend/):   python scripts/check_repository.py (Windows: scripts\\check_repository.py) my_package.my_module:make_repo
`make_repo` must be a zero-argument callable returning a FRESH, EMPTY repository (e.g. in-memory SQLite).
Default (no argument) checks the in-memory stub. Exit 0 = contract satisfied."""
import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.repository_contract import run_ordering_and_paging_contract, run_repository_contract  # noqa: E402


def main() -> int:
    if len(sys.argv) > 1:
        mod, _, attr = sys.argv[1].partition(":")
        factory = getattr(importlib.import_module(mod), attr)
    else:
        from app.repositories.memory_stub import InMemoryStubRepository as factory
    for name, fn in (("base contract", run_repository_contract), ("ordering/paging", run_ordering_and_paging_contract)):
        try:
            fn(factory)
            print("PASS", name)
        except AssertionError as e:
            print("FAIL", name, "-", repr(e)[:300]); return 1
        except Exception as e:  # noqa: BLE001
            print("ERROR", name, "-", type(e).__name__, str(e)[:300]); return 2
    print("Repository satisfies the contract (verify durability separately: restart-retention test).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
