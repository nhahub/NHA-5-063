# Integrated revision

This frontend is now bundled with its matching backend. See `../README_FIRST.md` and `../backend/docs/FRONTEND_INTEGRATION_FIX.md`. Historical instructions below refer to the original separate frontend.

# SmartListing Copilot — upgraded Streamlit frontend

This is the seller-facing frontend for the **SmartListing Copilot FastAPI backend** supplied
in the separate `SmartListing_PreFrontend.zip` archive. The UI uses the backend's existing
HTTP API; it does not import or replace backend providers, models, repositories, or business logic.

## Expected project layout

Extract the backend archive and this frontend archive into one parent directory:

```text
SmartListing-Copilot/
├── backend/                 # contents of SmartListing_PreFrontend.zip's backend/ folder
│   ├── app/
│   ├── scripts/
│   ├── requirements.txt
│   └── requirements-cv.txt
└── frontend/                # contents of this archive's smartlisting-frontend/ folder
    ├── app.py
    ├── smartlisting_ui/
    └── requirements.txt
```

## Start the real backend (Windows PowerShell)

Open Terminal 1:

```powershell
cd SmartListing-Copilot\backend
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python -m pip install -r requirements-cv.txt
python scripts/start_real.py
```

The release launcher configures the backend for REAL providers and SQLite. It binds to
`http://127.0.0.1:8000`. The first CV model load may take longer. The backend archive's
`REVIEW_ME_FIRST.md` and `docs/FRONTEND_REAL_HANDOFF.md` remain authoritative for model
artifacts, release caveats, and backend setup.

## Start the frontend

Open Terminal 2:

```powershell
cd SmartListing-Copilot\frontend
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
streamlit run app.py
```

Open `http://localhost:8501`.

## Configuration

- API URL: `SMARTLISTING_API_URL` (default `http://127.0.0.1:8000`)
- Request timeout: `SMARTLISTING_API_TIMEOUT` seconds (default `90`)
- Theme: Streamlit menu → Settings → Light, Dark, or Use system setting.

## Backend API contract used by this frontend

| Purpose | Request |
|---|---|
| Service/provider status | `GET /health` |
| Upload JPEG/PNG bytes | `POST /uploads/images` |
| Analyze a listing | `POST /assess` |
| Read a listing | `GET /listings/{listing_id}` |
| Read seller decisions | `GET /listings/{listing_id}/decisions` |
| Save Accept/Edit/Ignore | `POST /listings/{listing_id}/decisions` |
| Review queue | `GET /review-queue` |

The frontend sends the backend's `ListingInput` fields and seller-decision schema without
changing endpoint names or response contracts. It renders findings, confidence, severity,
review state, provider issues, and execution details from backend responses. It never invents
an AI result or publishes a listing.

**Important backend behavior:** the backend's default STUB storage returns HTTP 501 for seller
decision persistence. The supplied `scripts/start_real.py` launcher selects REAL providers and
SQLite, which is the intended mode for durable decisions. A decision is never a publication.

## Tests

From the frontend folder:

```powershell
python -m pip install -r requirements.txt
python -m pip install pytest
python -m pytest -q
```

The test suite includes API/presenter unit tests and Streamlit AppTest flow tests. The backend
suite is separate and should be run from `backend/` using its own documented test command.
