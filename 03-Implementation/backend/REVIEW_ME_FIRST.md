# LATEST QUALITY REVISION

See `../README_FIRST.md` and `docs/DARK_PRODUCT_QUALITY_FIX.md`. REAL launcher uses the M4-approved routing baseline, with the original routing choices unchanged, and the new runtime darkness recheck. The previous sections and reports below are historical. The API remains draft and independent QA/evaluation status is unchanged.

# CURRENT INTEGRATED REVISION

Start with `../README_FIRST.md` and `docs/FRONTEND_INTEGRATION_FIX.md`. The historical pre-frontend instructions and evidence below refer to earlier revisions.

# CURRENT HANDOFF — read first

See [PRE_FRONTEND_HANDOFF.md](docs/PRE_FRONTEND_HANDOFF.md) for the latest verified status, 767-test Linux rerun, user-run Windows baseline and remaining formal gates. REAL launcher now selects proposed FRS_CANDIDATE routing. All text below is retained historical baseline context.

# SmartListing Copilot — Real Multimodal Integration Release Candidate

**Status: real CV + real title NLP + real deterministic mismatch + SQLite are integrated and tested.** This is a technical release candidate for Windows verification and frontend integration, not final supervisor/independent QA approval. The API remains `1.0.0-draft`.

## Start here (Windows / PowerShell)
Open the extracted `smartlisting-copilot/backend` directory. No dataset download, no retraining, and no existing database are needed to start. The model weights are already in `cv_artifacts/`.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install torch==2.10.0 torchvision==0.25.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements-cv.txt
.\.venv\Scripts\python.exe scripts\verify_release_hashes.py
.\.venv\Scripts\python.exe scripts\start_real.py
```

Open http://127.0.0.1:8000/docs and http://127.0.0.1:8000/health. The launcher explicitly sets REAL + SQLite + M3 factory, uses CPU, loads the frozen checkpoint, and does not fall back to a mock. It clears stale `SMARTLISTING_*` process variables and selects a new local database `data/smartlisting_real.db` and `data/uploads/`. Override them explicitly with `--database` and `--uploads`. Keep the old database/archive separate. The default legacy `uvicorn app.main:app` command without REAL settings remains a STUB demonstration, **not** the real launcher.

For the verified suite (run in a separate terminal if the server is running):

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests qa/evaluation m3_tests
```

## Verification actually performed
- Full regression: **765 passed**, Linux CPU Python 3.13.5, 26.63 seconds, including the original M3 unit tests and the REAL provider integration. The merged version has not yet been rerun on Windows. Older Windows baseline evidence is historical.
- Frozen CV reproduction: 6,460/6,460 clean test images individually SHA256-verified; same checkpoint and thresholds as M3; no differing labels, raw argmax predictions or thresholded predictions. No retraining or tuning.
- Real manual API: 60/60 actual assessments and 60/60 SQLite reopen reads; no provider failures. Catalog NLP coverage fix and before/after diagnostics retained. These are development diagnostics, not a new independent test set or official QA approval.
- Real HTTP smoke on a local Uvicorn server: health, validated JPEG upload, assessment, stored listing retrieval, Swagger and OpenAPI PASS. The automated REAL integration test also persists a seller decision and verifies it after SQLite reopen. 61/61 contract example checks PASS.
- Actual evidence: `evidence/real_integration/`.

## What was merged
The previously verified, stronger PreCV release was chosen as the code baseline instead of reverting to the older uploaded Latest backend (which lacked secure uploads and several evaluation guards). M3's `full_training` checkpoint, original runtime modules, original notebooks, final handoff docs, frozen calibration, quality configuration, predictions and evaluation evidence are bundled. All 15 M3 Python runtime source files present in the upload match the source archive byte-for-byte; the M4 adapter is separate. Intermediate training checkpoints, `.venv`, live/demo DBs, caches and full image archives are deliberately excluded. Five real product smoke images are included.

## Next
See `docs/REAL_MULTIMODAL_RELEASE.md` for current decisions, limitations, metrics and evidence; `docs/FRONTEND_REAL_HANDOFF.md` for the actual API integration. The older PreCV documents and evidence are retained as historical audit records; their earlier CV-pending statements are superseded by this document. No Streamlit frontend or new independent human QA signoff is included. The seven M4 handoff choices were explicitly approved on 2026-12-01; see review/M4_HANDOFF_APPROVAL.md. Independent QA and official evaluation remain pending.
