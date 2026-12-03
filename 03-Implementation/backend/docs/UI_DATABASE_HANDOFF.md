# Streamlit handoff (Rowan)

Set `SMARTLISTING_STORAGE_MODE=SQLITE` to enable durable operational storage. `POST /assess` persists listing, assessment and suggested fixes. `GET /review-queue` returns SQLite-backed pending listings. `POST /listings/{id}/decisions` returns 201 with `persisted:true`, `published:false` in SQLite mode, but returns the original 501 in stub mode. Derive terminal decision state from saved decisions; `SuggestedFix.status` may still report PROPOSED until a team-approved projection is implemented. None of these endpoints publishes to a marketplace.
