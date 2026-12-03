# Latest submission candidate

Read **FINAL_RELEASE.md** first for the current one-command launcher, free-text contextual Copilot, Qwen3 configuration, acceptance checklist, and known limitations. The instructions below retain historical integration and clean installation details.

# SmartListing Copilot — integrated backend + frontend, dark-product quality revision

This technical integration revision combines Rowan's submitted Streamlit frontend with the M4-approved backend baseline. It fixes title-taxonomy interpretation and evidence presentation; it does not retrain the CV model or change any frozen dataset label. Read `backend/docs/FRONTEND_INTEGRATION_FIX.md` for evidence and limitations.

## Latest update — experimental launcher and threshold-gap fix
Read `backend/docs/EXPERIMENTAL_VISION.md`. The launcher preserves the explicit vision opt-in and local CLIP directory; diagnostics now cover clean predictions below the comparison threshold as well as color abstentions. No automatic promotion, training, or threshold changes.

## Previous hybrid color diagnostics
Read `backend/docs/HYBRID_COLOR_DIAGNOSTICS.md`. Low-confidence colors remain UNKNOWN; tentative CNN output and qualifying foreground hints are now shown separately. No automatic promotion: validation agreement was insufficient. No new dependencies, training, or frozen-model changes.

## Previous changes
Read `backend/docs/DARK_PRODUCT_QUALITY_FIX.md`. This release adds a conservative runtime recheck for black products on bright backgrounds, preserves all other quality protections, and reports the recorded Member 4 routing approval in REAL mode. No retraining, model-weight, frozen-threshold, or dataset changes. Linux evidence: 810 backend tests, 25 pure frontend tests, 61 contract checks, nine real HTTP cases and persistence after restart. Streamlit AppTest/browser verification of this revision is still outstanding; the API remains draft.

## Windows: reuse your existing working virtual environments (optional)
Stop the old servers using Ctrl+C. Extract the new archive into its own folder and open the NEW `smartlisting-copilot` directory. From that directory verify `py -3.11 verify_bundle.py`. If the previous integrated release is still installed at the path below, the following commands avoid reinstalling its libraries. Both terminals must start in the NEW project root. If your old directory differs, adjust `$old`.

Terminal 1:
```powershell
$old = "$HOME\Downloads\SmartListing_Integrated_Backend_Frontend_Fixed\smartlisting-copilot"
cd backend
& "$old\backend\.venv\Scripts\python.exe" scripts\start_real.py
```
Terminal 2:
```powershell
$old = "$HOME\Downloads\SmartListing_Integrated_Backend_Frontend_Fixed\smartlisting-copilot"
cd frontend
$env:SMARTLISTING_API_URL = 'http://127.0.0.1:8000'
& "$old\frontend\.venv\Scripts\python.exe" -m streamlit run app.py --server.port 8501
```
Open http://localhost:8501 and submit a NEW listing. The fresh release uses its own database and upload directory; the previous database is not erased.

## Run on Windows (PowerShell) — clean installation
Extract into a NEW folder. Close the old backend and Streamlit servers with Ctrl+C first. Open the `smartlisting-copilot` folder in VS Code.

Terminal 1 (from the root):
```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install torch==2.10.0 torchvision==0.25.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements-cv.txt
.\.venv\Scripts\python.exe scripts\verify_release_hashes.py
.\.venv\Scripts\python.exe scripts\start_real.py
```
The backend runs at http://127.0.0.1:8000. No dataset archives or training are needed.

Terminal 2 (new terminal from the project root):
```powershell
cd frontend
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:SMARTLISTING_API_URL = 'http://127.0.0.1:8000'
.\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8501
```
Open http://localhost:8501. This preserves the frontend's original Streamlit dependency range. If using an existing working frontend virtual environment, use its Python executable instead. Do not connect to the previous backend. Use a newly submitted listing: historical persisted assessments are deliberately not rewritten.

## Verify the bundle and run the integration diagnostic
From the root, before installing anything:
```powershell
py -3.11 verify_bundle.py
```
After installing backend dependencies, run in a separate root terminal:
```powershell
.\backend\.venv\Scripts\python.exe smoke_integrated.py
```
This runs the real backend on a separate local port with a disposable database, exercises the actual frontend HTTP client and presentation logic, and checks restart persistence. It does not require Streamlit and does not alter your local DB.

Backend regression: from `backend`, run `.\.venv\Scripts\python.exe -m pytest -q tests qa/evaluation m3_tests`. Frontend regression: from `frontend`, install pytest (`.\.venv\Scripts\python.exe -m pip install pytest`) then run `.\.venv\Scripts\python.exe -m pytest -q`. The Streamlit AppTest flow and a full browser walkthrough remain to be checked in the working Windows frontend environment. Linux verification in this revision covered backend and pure frontend code plus real HTTP; Streamlit itself was not available in the build environment. Formal independent signoff and fresh independent NLP/mismatch evaluation are not claimed.

## Quality features update (additive)

See `backend/docs/QUALITY_FEATURES.md` for score semantics, visual consensus, actual SQLite analytics, saved correction reassessment and HTML/JSON export, and the remaining Windows browser checks. Run `smoke_quality_features.py` with the backend Python for an isolated real-model + SQLite test. The review policy, model weights and experimental reader settings are unchanged. Keep your local SQLite database and CLIP directory.

## Seller Copilot presentation update
See `frontend/SELLER_COPILOT.md`. Seller mode is the default: plain-language recommendations, supported visual candidates, guided policy help, friendly consistency indicator and readable reports. Project-team diagnostics require `SMARTLISTING_TECHNICAL_VIEW=1` in the frontend terminal. The optional local Ollama integration is disabled by default; it is not required for the stable demo. All backend files remain unchanged relative to the preceding scope/consensus release. No training or new dependencies are required for seller mode.
