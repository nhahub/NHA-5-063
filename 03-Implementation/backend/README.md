# SmartListing Copilot — Real Multimodal Integration

Start with [REVIEW_ME_FIRST.md](REVIEW_ME_FIRST.md). This technical release candidate includes the frozen M3 CV model, M1 title parser with the M2 catalog-group adapter, mismatch engine, validated local image uploads and SQLite. No training or full dataset is required to start.

- Windows: after installing `requirements-cv.txt`, run `python scripts/start_real.py`.
- Test: `python -m pytest -q tests qa/evaluation m3_tests`.
- Current release report: [docs/REAL_MULTIMODAL_RELEASE.md](docs/REAL_MULTIMODAL_RELEASE.md).
- Frontend handoff: [docs/FRONTEND_REAL_HANDOFF.md](docs/FRONTEND_REAL_HANDOFF.md).
- Actual evidence: `evidence/real_integration/`.
- Original M3 evaluation evidence: `evidence/m3_cv/`.

Earlier PreCV docs are historical; they do not describe the current CV registration state. Independent QA, final policy/threshold/API approval and Windows validation of this merged release remain pending.
