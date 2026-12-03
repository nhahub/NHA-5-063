# REVIEW ME FIRST — cumulative pre-CV/pre-frontend candidate

**697 tests passed on Linux (15.63 s); previous checkpoint 665 passed on your Windows Python 3.11.0 (27.37 s).** Current package includes permanent UTF-8 fix, image upload validation, configurable quality/threshold checks, REAL CV factory/output guard, scope checks, and readback of seller decisions. New Windows verification and human decisions pending. Do not merge old source or overwrite your verified 665 directory. Requested archive filename does not imply final acceptance.

## 1. Windows clean extraction and verification

Copy only the following PowerShell commands (not terminal output). Use a new directory. From Downloads:
```powershell
cd $HOME\Downloads
Expand-Archive -LiteralPath ".\SmartListing_FINAL_PreCV_PreFrontend_Release.zip" -DestinationPath ".\SmartListing_PreCV_697" 
cd .\SmartListing_PreCV_697\smartlisting-copilot\backend
python scripts/verify_release_hashes.py
python -m venv .venv
Set-ExecutionPolicy -Scope Process Bypass
.\.venv\Scripts\Activate.ps1
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
python -m pip install -r requirements-tested.txt
python -m pip check
python -m pytest -q tests qa/evaluation
python scripts/validate_examples.py
python scripts/verify_three_member_artifacts.py
python qa/evaluation/manual_evaluate.py
python scripts/smoke_day6.py --output evidence/local_candidate_http_smoke.json
```
Expected: hash verification PASS; no broken requirements in isolated environment; 697 passing tests (current Linux count); 61/61 examples; PASS_WITH_REVIEW_REQUESTS; 52/32/32 preparation-only; HTTP smoke 15/15, 3/3, 3/3. If any command fails, stop and inspect. Verify shipped hashes **before** running scripts that rewrite generated evidence; rerunning scripts can legitimately change hashes of output files. Extra local files ignored by hash verifier. Do not copy previous .venv. Use separate clean image directory, no duplicate image ZIP required:
```powershell
$source = "$HOME\Downloads\SmartListing_M2_M6_Visual_Audit\M2_M6_visual_review\clean_dataset"
python scripts/verify_clean_images.py --images $source
```
Expected 43,670 images, 0 exact cross-split groups. Original byte audit needs original ZIPs and `requirements-audit.txt` (see CLEAN_DATASET_CONTRACT.md).

## 2. Run demo server
```powershell
$env:SMARTLISTING_PROVIDER_MODE = "REAL_NLP"
$env:SMARTLISTING_STORAGE_MODE = "SQLITE"
$env:SMARTLISTING_SQLITE_PATH = "data/release-demo.db"
$env:SMARTLISTING_REVIEW_POLICY = "INTERIM"
$env:SMARTLISTING_CROSS_MASTER_SEVERITY = "MAJOR"
$env:SMARTLISTING_TYPE_CONFIDENCE_THRESHOLD = "0.70"
$env:SMARTLISTING_COLOR_CONFIDENCE_THRESHOLD = "0.70"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Browser: http://127.0.0.1:8000/docs and /health. Mixed mode STUB is expected: CV mock, NLP/mismatch real, SQLite durable. Root / 404 expected. In another terminal in backend directory, test demo assessment:
```powershell
$body = Get-Content examples/day6/clean.json -Raw -Encoding utf8
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/assess" -ContentType "application/json; charset=utf-8" -Body $body | ConvertTo-Json -Depth 20
```
Stop server with Ctrl+C. For real image upload, use a local JPEG/PNG and `Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/uploads/images" -ContentType "application/octet-stream" -InFile <actual-path>` (replace placeholder). Use returned ref for assessment. With CV mock predictions still synthetic and tied to fixture ID. Real CV is not yet available. HTTP smoke tests valid and invalid uploads and real SQLite reopen already.

## 3. Review decisions before approving final contract

Open `docs/HUMAN_REVIEW_PACKET.md` and `review/prec_v_decisions_PENDING.json`. Review 6 mapping gaps, 6 new manual attribute requests, 60 title-claim candidates, proposed policy choices. Existing M4 attestation unchanged. Do not mark the independent QA signoff as approved yourself if not independent. FRS candidate can be tested explicitly after default regression by setting `SMARTLISTING_REVIEW_POLICY=FRS_CANDIDATE` and `SMARTLISTING_CROSS_MASTER_SEVERITY=CRITICAL`; this does not approve it. Default smoke isolates interim policy. Actual real thresholds cannot be frozen before validation evidence.

## 4. File/change map

| Changed files | Problem / correction | Requirement and evidence |
|---|---|---|
| tests/test_three_member_mock_fixtures.py; scripts/verify_three_member_artifacts.py | locale-dependent read -> explicit UTF-8 | reproducibility; 697 regression; user Windows 665 evidence |
| app/services/image_store.py; app/routers/images.py; app/config.py; app/routers/listings.py | opaque refs -> bounded image validation, upload hash, quality metrics, real-mode verified ref | FR-001/006; tests/test_image_upload.py; HTTP upload |
| app/services/orchestrator.py | duplicate flag prefixes, scope signals -> normalized flags, review/abstain | FR-006/015; test_final_precv.py and image tests |
| app/main.py; app/providers/cv_loader.py; adapters.py | real registration/metadata gaps -> explicit factory and output provenance gate | FR-004/005; test_final_precv.py; no actual weights |
| app/providers/canonical.py; real_mismatch_nlp.py; config.py | fixed thresholds and provisional severity -> configurable per attribute, FRS candidate | FR-010/014/017/020; new tests; approval pending |
| app/routers/listings.py; app/api_models.py | absent decision readback -> GET events/effective state, typed responses | FR-023–025; HTTP restart and tests |
| qa/evaluation/release_gate.py; evaluate_predictions.py | vocabulary vs class index ambiguity -> exact master_5 index ordering | NFR-PERF-04; test_release_gate.py |
| scripts/smoke_day6.py; smoke_real_cv.py; verify_release_hashes.py | repeatable current API check and future real smoke template, package hash verification | reproducibility; actual smoke PASS; real smoke not executed |

Read `docs/FINAL_PRECV_RELEASE_REPORT.md`, `FRS_TRACEABILITY_MATRIX.md`, `NFR_VERIFICATION.md`, `CV_INTEGRATION_HANDOFF.md`, `FRONTEND_INTEGRATION_HANDOFF.md`, `OPEN_DECISIONS_AND_BLOCKERS.md`. All evidence in `evidence/final_precv/`; historical evidence and original contributions preserved. Current Linux host pip check has unrelated moviepy/Pillow conflict; isolated Windows venv verification required. No fabricated approval, model metrics, real inference or frontend acceptance. This candidate still has documented FRS contract discrepancies and human decisions; final acceptance must follow them.
