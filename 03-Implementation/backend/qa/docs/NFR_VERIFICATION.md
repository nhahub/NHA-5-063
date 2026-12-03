> **Historical snapshot.** For current implementation and status, see `docs/NFR_VERIFICATION.md`. Prior counts, configuration, labels and proposed policies below are not current release claims.

# NFR verification — measured versus pending

Source: supplied FRS Requirements Documentation, NFR sections (pages 22–26). Existing code and newly executed HTTP smoke evidence. No numerical acceptance target approved in this session. Timing values are from the instrumented assessment pipeline, not full UI round-trip and not real inference. 15 local HTTP fixture assessments on Linux, real deterministic NLP, mock CV, SQLite. Stages may overlap; do not sum stage means as end-to-end latency.

| Stage | Measured n | Min ms | Mean ms | Median ms | Max ms | p95 nearest-rank ms |
| --- | --- | --- | --- | --- | --- | --- |
| total | 15 | 3.146 | 4.569 | 3.736 | 13.622 | 13.622 |
| cv | 15 | 0.517 | 1.239 | 0.895 | 3.420 | 3.420 |
| nlp | 15 | 1.615 | 2.916 | 2.289 | 9.965 | 9.965 |
| mismatch | 13 | 0.389 | 0.524 | 0.464 | 1.218 | 1.218 |
| policy | 15 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| suggestions | 15 | 0.012 | 0.063 | 0.015 | 0.280 | 0.280 |


| NFR | Verification status | Evidence / limitation |
| --- | --- | --- |
| PERF-01 | PARTIAL | Pipeline and stage timings reproduced; display/UI timing and real CV not measured |
| PERF-02 | IMPLEMENTED; real verification pending | AssessmentOrchestrator uses ThreadPoolExecutor(max_workers=2) for CV/NLP; real branch timing comparison pending |
| PERF-03 | PENDING | No approved numerical latency target or calibration freeze |
| PERF-04–07 | BLOCKED | Real CV, mismatch and language-specific NLP metrics require predictions/claim gold and signoff; synthetic and manual separate |
| PERF-08 | BLOCKED | Actual weight loading behavior requires real model |
| PERF-09 | IMPLEMENTED | One listing per request; no throughput target added |
| SEC-01 | VERIFIED (current scope) | Decision smoke persisted events and published=false; no marketplace integration |
| SEC-02 | PENDING | Image references are opaque; actual upload/decoding/size/MIME validation pending M3/M4/M5 |
| SEC-03/04 | VERIFIED (tests) | Pydantic request validation and safe provider/error handling tested |
| SEC-05 | PARTIAL | Source archive integrity/provenance verified; original acquisition/license not independently authenticated |
| SEC-06/07/09 | CURRENT SCOPE | Local prototype; no account/auth/external publishing introduced; real inference privacy not verified |
| SEC-08 | PARTIAL | Pinned tested runtime versions; real model weights absent. Global pip check reports unrelated preinstalled moviepy/Pillow conflict; isolated environment not created here |
| REL-01/03/04 | VERIFIED WITH MOCK CV | Unknown/low confidence/failure safe routing and deterministic tests; actual blur/inference pending |
| REL-02 | BLOCKED | Real CV fallback/CLIP behavior not supplied |
| REL-05 | VERIFIED EXACT DATA INTEGRITY | All JPEG bytes and decoded pixels verified; perceptual review incomplete |
| Usability | PENDING | Streamlit not supplied; no user study or before/after display validation |
| Maintainability / Traceability | PARTIAL | Pinned dependency instructions, source inventories, contracts, defect register, tests, hashes; owner review pending |


No approved latency, accuracy, throughput or usability acceptance target inferred. Timing evidence `evidence/completion/nfr_timing.json`, final smoke JSON. Model inference and real E2E latency pending. New release not re-tested on Windows in this session; use isolated venv per README.
