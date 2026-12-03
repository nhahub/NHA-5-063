> **Historical snapshot.** For current implementation and status, see `docs/FINAL_PRECV_RELEASE_REPORT.md`. Prior counts, configuration, labels and proposed policies below are not current release claims.

# Pre-CV integrated release — 2026-11-28

Base: Day 6 real NLP / SQLite / QA integrated backend archive. M2/M6 approved M4 handoff merged at backend root. M4 approval is user-attested delegation, not independently authenticated. Runtime provider and API code unchanged. Original mapping CSVs byte-identical. Active `data/processed/{train,val,test}.csv` now mirror `clean/`; original synthetic CSV moved out of active processed folder, scoped synthetic copy included. Original source archives remain separate. Use explicit three split files, never all CSVs as training data.

Windows smoke portability: explicitly close diagnostic SQLite connection, retry transient temporary directory locks, capture traceback. Reconstructed from earlier user terminal patch, tested here on Linux; not a new Windows run. Historical evidence and docs may describe old snapshots. The M4-approved manual evaluator is `qa/evaluation/manual_evaluate.py`, not legacy all-60 `manual_gate.py`. Original handoff checksums are historical; see current root SHA256SUMS.txt.

## Verification (from backend root)

```powershell
python -m pip install -r requirements-tested.txt
Remove-Item Env:\SMARTLISTING_PROVIDER_MODE,Env:\SMARTLISTING_STORAGE_MODE,Env:\SMARTLISTING_SQLITE_PATH -ErrorAction SilentlyContinue
python -m pytest -q tests qa/evaluation
python qa/evaluation/manual_evaluate.py
python scripts/smoke_day6.py --output evidence/local_http_smoke.json
```

Linux integration results: 583 tests passed; 15/15 assessments, 3/3 decisions, 3/3 reopen cases; manual preparation 52/32/32, zero cross-split exact SHA256 groups. No real model scores. See evidence/integrated_*.

## Start API

```powershell
$env:SMARTLISTING_PROVIDER_MODE = "REAL_NLP"
$env:SMARTLISTING_STORAGE_MODE = "SQLITE"
$env:SMARTLISTING_SQLITE_PATH = "data/pre-cv-demo.db"
python -m uvicorn app.main:app --port 8000
```

## M3 handoff required

Use cleaned image archives generated locally (not bundled), matching QA manifest and CSV labels; original Colab paths must be adapted. Require real provider/model artifacts, class order, image preprocessing, output/confidence semantics, dependencies, version, train/validation provenance, validation-only calibration, approved threshold record and real predictions. Recalibrate/retrain after changed splits as appropriate. Do not select thresholds on test. Keep mock CV visibly STUB until actual integration. Follow docs/CV_INTEGRATION_GUIDE.md and docs/M2_M6_APPROVED_HANDOFF.md. M5 Streamlit not supplied. Q-01/Q-02 and other open routing policies remain provisional. 614 equal-dHash candidate groups unresolved beyond limited manual review, no nonzero Hamming-distance search, six missing mapping keys remain pending. The cleaned set is exact-duplicate-filtered, not guaranteed near-duplicate-free. No fake freeze or metrics. Legacy CV evaluator has weaker freeze/provenance checks; independently validate manifest hash, model version and real predictions before reporting.

## Unified bundle update
The full assembly was built with three clean image ZIPs in `clean/`, but the upload-size limit required omitting these from the downloadable core archive. Copy the local clean ZIPs into `clean/` and run `python scripts/verify_clean_images.py`. Each member was verified against the unchanged approved manifest; 43,670 entries, no cross-split exact SHA256 duplicates. The verification evidence describes the full local assembly, not images physically included in the downloadable core. Optional similarity reproduction uses Pillow and `python scripts/refine_near_duplicates.py` from backend. The script's defaults were adjusted to this release layout; the full image similarity scan was not rerun in this packaging step. Historical evidence is preserved, including the original Windows evidence from the uploaded Day6 Prepared archive. No runtime provider changes.
