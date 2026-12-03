# SmartListing Copilot frontend — integration and validation report

## Scope and compatibility
This archive is the upgraded Streamlit frontend. It was checked against the actual backend
source supplied separately in `SmartListing_PreFrontend.zip`. The backend API routes and Pydantic
schemas were inspected, including image upload, assessment, listing retrieval, queue, decision
history, seller decisions, and health/provider status.

The frontend request paths and payload fields match the supplied backend contracts:
- `POST /uploads/images` sends raw JPEG/PNG bytes.
- `POST /assess` sends `listing_id`, `product_id`, `image_path_or_upload_ref`, `seller_title`,
  `seller_description`, and `seller_category`.
- Queue and decision calls use the backend's existing routes and query/body shapes.
- Result parsing matches `MismatchFinding`, `ListingAssessment`, `SuggestedFix`,
  `SuggestionViewInfo`, provider issue/status, execution, and storage fields.

No backend files, model providers, model weights, inference logic, or business rules are bundled
or modified by this frontend archive.

## Frontend improvements retained
- Wide application layout and responsive spacing for desktop, tablet, and mobile.
- Centralized light/dark CSS tokens, native widget surfaces, focus states, and Streamlit's
  built-in Light / Dark / System preference.
- Image preview, replace/remove controls, filename and size display, MIME/decoded-image checks,
  10 MB validation, and pixel-dimension guard.
- Title and description character counters.
- Search over the currently fetched review-queue page; backend state filtering, sorting and
  pagination remain server-side.
- Real result presentation, transparent provider failures, service-reported confidence/severity/
  review state, and explicit non-publication wording for seller decisions.

## Validation actually performed in this environment
- Frontend Python syntax compilation: passed.
- Frontend API + presenter unit tests: **19 passed**.
- Backend test suite (`backend/tests`): **663 passed**.
- Backend/frontend API contract smoke test against the supplied FastAPI app in STUB mode:
  image upload returned 201; assessment returned 200 and parsed into the frontend result model;
  review queue returned 200 with the expected response fields.
- ZIP integrity: verified.

## Not claimed as tested
- The 8 Streamlit AppTest flow tests could not run because Streamlit is not installed in this
  execution environment and package installation was blocked by unavailable network access.
- Browser visual checks for Light / Dark / System and responsive breakpoints were not run.
- REAL CV/NLP inference, the real model artifacts, Windows startup, and durable SQLite decisions
  were not executed here. The backend's own release notes state that independent QA, final
  policy/threshold/API approval, and Windows validation remain pending.

These limitations are stated explicitly rather than marking unexecuted tests as passed.

## Run locally
Follow `README.md`. Start the backend from its `backend/` directory with
`python scripts/start_real.py`, then start the frontend from its `frontend/` directory with
`streamlit run app.py`. Install backend and frontend requirements in separate virtual environments
if desired. The frontend defaults to `http://127.0.0.1:8000`; override with
`SMARTLISTING_API_URL` if needed.

## Follow-up fixes (theme and callout)
- Fixed theme synchronization for Streamlit's isolated `st.html` execution context by
  applying the detected Light/Dark theme to both the app document and the local token root.
- Explicitly themed Streamlit app surfaces, containers, expanders, and text using centralized
  design tokens so Dark mode no longer leaves custom panels in Light mode.
- Removed the requested “You stay in control...” callout from the How it works panel.
