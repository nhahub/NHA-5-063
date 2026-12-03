# Run Member 6 independent QA against Day 5

1. Unzip the original `smartlisting-copilot-day5.zip` separately.
2. Copy `test_member6_independent_day5.py` to `smartlisting-copilot-day5/smartlisting-copilot/backend/tests/`.
3. From the `backend` folder install dependencies from `requirements.txt` if needed.
4. Run: `python -m pytest -q tests/test_member6_independent_day5.py tests/test_sqlite_api_day5.py tests/test_sqlite_repository.py`
5. Tests use temporary SQLite databases, not the existing `backend/data/smartlisting.db`.

Do not copy the `backend/data/*.db` files into a test environment as shared test fixtures.
