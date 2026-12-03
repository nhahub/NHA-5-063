# Quality features — December 3, 2026

Additive integration on the 740-hash Vision Timeout release. No change to model weights, training data, preprocessing, thresholds, policy, suggestion engine, or CLIP/TTA execution. Experimental readers remain advisory. No new runtime dependency or database migration. The existing SQLite database and image files must not be deleted or replaced.

## Features and scope

- **Listing Quality Score:** two attributes, each worth 50 points. MATCH = 50; MISMATCH = 0; MISSING / UNDETERMINED / absent = an unresolved 0–50 interval. Display the lower–upper bound rather than assigning unsupported certainty. A score of 100 only describes these two comparisons, not full listing quality, verified correctness, model accuracy, image quality, approval, or permission to publish. Existing routing remains authoritative.
- **AI Consensus Analysis:** display the visual leading color from the primary comparison or tentative CV flag and top-1 TTA/CLIP flags where actually available. A missing reader is not a negative vote. TTA shares the CNN weights; it is not an independent model. Scores are not calibrated across readers and agreement is advisory, never a new decision rule.
- **Before & After:** explicitly accept or save an edited title replacement; expand “Correction comparison & quality report” and select “Reassess saved title.” The UI reads the stored original listing, current proposal and persisted decision, then calls the real `/assess` endpoint with the same product ID and uploaded image reference, unchanged description and category, and a fresh listing ID. The original listing and decision are preserved. The new evaluation is stored separately and shown side by side. No action auto-publishes. Comparison view is retained in the current Streamlit session; the assessments and decision persist after restart, but the UI does not yet reconstruct comparison links across sessions. Each explicit reassessment counts as a new listing assessment; these are not unique product counts. Ignored/review-note/non-durable decisions cannot be reassessed through this control.
- **Quality analytics:** a read-only `GET /quality-analytics` aggregates current SQLite assessment rows for the configured processing mode, not only the review queue. Groups: review state, type/color findings, seller-stated category and recorded decisions for listings in that mode. Decision counts are not counts of verified successful corrections. Historical assessment versions are excluded from assessment counts. Decision history is counted separately. Empty datasets produce zero counts; memory-stub storage returns an explicit 501. No user/account filtering is provided; this is a local single-workspace demonstration.
- **Export:** click “Prepare / refresh quality report” to retrieve saved decisions on demand, then export a readable standalone HTML report (can be printed to PDF in a browser) or machine-readable JSON audit report. Reports include actual findings, available visual candidates, score, decision history and any comparison available in the session. No external publication. Untrusted seller text is escaped in the HTML report.

## Install and run

Stop both running servers before merging the cumulative update. Keep `.venv`, `backend/local_models/clip`, `backend/data/smartlisting_real.db`, uploaded images and original model artifacts. Run `py -3.11 verify_bundle.py` at project root after copying. Start `backend/scripts/start_real.py` with experimental vision enabled if desired, then launch `frontend/app.py` on port 8501. No pip install or additional download required if the previous release was running.

## Verification performed in the build environment

- Frontend pure logic and API client: 39 tests passed, including 12 added cases.
- Targeted backend regression: 124 passed (SQLite, decisions, experimental vision, analytics).
- Existing real MobileNet API integration: 1 passed (five packaged images and persistence).
- `smoke_quality_features.py`: REAL MobileNet + real NLP + real deterministic mismatch + temporary SQLite. Packaged image `50613.jpg`, title `Blue shirt`, accepted correction `Grey shirt`, score 50→100, NEEDS_REVIEW→READY; original remains intact, the same image reference was reused, dashboard reports two assessments and one acceptance, persisted data verified after database reopen. Experimental CLIP/TTA disabled for this particular smoke test; the code for those readers was not modified.
- Full backend regression was attempted but timed out after >45% completion with no failures shown in the captured portion. Not a complete regression result.
- Streamlit runtime not available in the build environment, so full browser/AppTest execution was not performed. All modified Python modules were compiled; pure frontend logic tests passed. Browser verification on Windows is still required. No claim of fresh full validation or improved model accuracy.

## Suggested Windows acceptance checks

1. Start service and UI, run the usual shirt and lipstick cases; existing decisions and queue routing should behave the same.
2. Reanalyze the black flip-flops; expected score interval 50–100 if type MATCH and color UNDETERMINED, and the consensus should show any actually returned reader candidates. Final review decision stays unchanged.
3. Use a high-confidence color mismatch (e.g. brown handbag titled red), accept correction, expand comparison, click reassess. Verify original title remains unchanged and both listing IDs are recorded.
4. Open “Quality analytics”, verify counts increase after a new assessment. Check `/quality-analytics` directly if needed.
5. Prepare the report and download HTML/JSON; open locally. Verify saved choice and original/new IDs in the audit.
6. Run targeted tests or `backend\.venv\Scripts\python.exe smoke_quality_features.py` at the root for reproducible isolated REAL API smoke. Run complete QA separately before system freeze.

Bulk assessment is intentionally deferred until the five features above pass browser acceptance.
