> **PreCV historical baseline.** Current REAL implementation, evidence and partial M4 decisions: [REAL_MULTIMODAL_RELEASE.md](REAL_MULTIMODAL_RELEASE.md). Current frontend wiring: [FRONTEND_REAL_HANDOFF.md](FRONTEND_REAL_HANDOFF.md). Earlier CV-pending statements and counts below are retained for audit, not current status.

# NFR verification (current candidate)

Source FRS PDF NFR §1–7 (pp.22–27), original exact IDs. VERIFIED means implemented backend behavior tested under the documented local fixture configuration, not final stakeholder acceptance. PARTIAL and BLOCKED are explicit. `evidence/final_precv/regression_candidate.log`, `http_smoke_candidate.json`, `data_audit.json`, `cross_role_candidate.log`, `timing_candidate.json` and environment files support the entries. Original NFR target/acceptance references (TAC) remain in the source PDF; this is a current implementation overlay, not an approved replacement.

Actual internal instrumented pipeline on 15 mixed-provider HTTP assessments: mean 2.72647 ms, median 2.498 ms, min 2.056 ms, max 6.577 ms, nearest-rank p95 6.577 ms. CV is MOCK; timing excludes image upload, full network/UI display, real CV inference. No response-time target or performance certification. Parallelism verified by code and fixture behavior; not a controlled real-model speedup experiment.

| NFR ID | Requirement summary | Status | Evidence / limitation |
| --- | --- | --- | --- |
| NFR-PERF-01 | End-to-end response timing | PARTIAL | timing_candidate.json: 15 internal pipeline measurements; excludes upload, display and real CV |
| NFR-PERF-02 | Parallel CV/NLP | VERIFIED backend | orchestrator ThreadPoolExecutor(2); test_orchestrator.py |
| NFR-PERF-03 | Freeze response target | OPEN | No invented numeric target; requires real prototype timing and approval |
| NFR-PERF-04 | CV accuracy/F1/ECE | BLOCKED | Real predictions and validation freeze absent; evaluator ready |
| NFR-PERF-05 | Mismatch P/R/F1/FAR | BLOCKED | Manual signoff, real CV predictions needed; metrics tests pass |
| NFR-PERF-06 | NLP P/R/F1 by language | BLOCKED | Human-reviewed title-claim gold absent; deterministic NLP available |
| NFR-PERF-07 | Separate synthetic/manual catch rate | PARTIAL | Rule and manual subsets separate; no real catch rates produced |
| NFR-PERF-08 | Load models once | PARTIAL | Factory invoked at startup; actual weights/repeated inference not supplied |
| NFR-PERF-09 | One listing per request | VERIFIED backend | ListingInput and POST /assess; no batch |
| NFR-SEC-01 | No autonomous publishing | VERIFIED backend | test_seller_decision.py; smoke published=false |
| NFR-SEC-02 | Single readable image validation | VERIFIED local mechanism | test_image_upload.py; upload 201, corrupt 422; codec/size defaults pending IN-03 |
| NFR-SEC-03 | Text/category validation | VERIFIED partial semantics | Pydantic bounds and path rejection; IN-01/02/04 approval pending |
| NFR-SEC-04 | Safe errors | VERIFIED backend | provider fault injection, HTTP error tests; generic messages |
| NFR-SEC-05 | Data provenance | VERIFIED audit | data_audit.json, cross_role_candidate.log; synthetic/manual labeled |
| NFR-SEC-06 | Local data minimization | PARTIAL | No external publishing or model calls in current active implementation; future CV/UI review |
| NFR-SEC-07 | Local-only deployment | VERIFIED local startup | loopback smoke, local Uvicorn commands; no cloud claim |
| NFR-SEC-08 | Dependency hygiene | PARTIAL | Core pins incl Pillow; host pip check unrelated moviepy conflict; clean venv and actual weights verification needed |
| NFR-SEC-09 | No authentication implied | VERIFIED scope | No auth/accounts; no production security certification |
| NFR-REL-01 | Uncertainty -> review | VERIFIED backend | test_final_precv.py, test_image_upload.py, test_day6_integration.py; real thresholds pending |
| NFR-REL-02 | CLIP fallback | PARTIAL | Fail-safe review and supplied CLIP scope signals; actual model fallback absent |
| NFR-REL-03 | Deterministic decisions | VERIFIED fixture behavior | policy, suggestion and integration tests; actual eval-mode CV pending |
| NFR-REL-04 | Branch failure isolation | VERIFIED backend | test_orchestrator.py, test_provider_adapters.py; bounded wait not thread kill |
| NFR-REL-05 | Leakage-free splits | PARTIAL | No exact ID/byte/decoded cross-split leakage; equal-dHash candidates not full perceptual guarantee |
| NFR-REL-06 | Reproducibility | PARTIAL | Hashes, commands, environment; actual training seeds/model weights absent |
| NFR-REL-07 | Honest confidence | PARTIAL | Range/null/threshold validation; ECE actual model evaluation pending |
| NFR-REL-08 | No invented claims | VERIFIED fixture behavior | title-only extraction, controlled suggestions; no size/material/price |
| NFR-REL-09 | No uptime target | SCOPE | Local demo only; final demo rehearsal pending |
| NFR-USA-01 | One-screen submission | BLOCKED | Streamlit intake not supplied |
| NFR-USA-02 | Complete warning evidence | PARTIAL | API findings/confidence/reason fields; frontend wording and full display pending |
| NFR-USA-03 | Text labels not color alone | BLOCKED | UI accessibility inspection |
| NFR-USA-04 | Before/after side-by-side | PARTIAL | API original/proposed and views; UI pending |
| NFR-USA-05 | Accept/Edit/Ignore visible | PARTIAL | Backend HTTP verified; frontend interaction pending |
| NFR-USA-06 | Please verify wording | PARTIAL | Reason codes/uncertainty; UI wording pending |
| NFR-USA-07 | Limited language scope | PARTIAL | EN/AR/MIXED deterministic title extraction; frontend scope communication pending |
| NFR-USA-08 | Consistent terminology | PARTIAL | Current API contract documented; FRS code/level/queue labels need approval |
| NFR-USA-09 | Control warning overload | PARTIAL | Queue sorting/paging; human review UI walkthrough pending |
| NFR-USA-10 | Scenario walkthroughs | BLOCKED | Actual UI and stakeholder validation |
| NFR-MNT-01 | Modular design | VERIFIED backend | Providers, orchestration, routing, repository and evaluator separated |
| NFR-MNT-02 | Single Pydantic contract | VERIFIED backend | Seven schema field-set tests, 61/61 examples |
| NFR-MNT-03 | Replaceable stubs | VERIFIED contract | REAL mode factory/injection and fail-closed provenance; real artifact absent |
| NFR-MNT-04 | Rules as configuration | VERIFIED provisional mechanisms | ReviewPolicy, SuggestionConfig, configurable severity candidate |
| NFR-MNT-05 | Configurable thresholds | VERIFIED mechanism | Per-attribute confidence and optional image quality settings; calibration pending |
| NFR-MNT-06 | Removable optional features | PARTIAL | Score absent; missing routing configurable but missing-detection disable feature not implemented |
| NFR-MNT-07 | Maintain traceability | PARTIAL | 25 exact FR/AC and NFR matrix supplied; original OBJ/US/TAC source references retained; formal change log approval pending |
| NFR-MNT-08 | Reproducibility artifacts | PARTIAL | requirements, readme, hashes, examples; actual training notebooks/weights absent |
| NFR-MNT-09 | Docstrings and tests | VERIFIED backend | 697 tests; not all AC acceptance cases due blockers |
| NFR-TEC-01 | Python stack | VERIFIED backend | Actual Python 3.13 Linux, user 3.11 Windows checkpoint |
| NFR-TEC-02 | FastAPI parallel orchestration | VERIFIED core | Parallel branches, compare, queue, templates; optional score omitted |
| NFR-TEC-03 | Streamlit frontend | BLOCKED | Frontend absent |
| NFR-TEC-04 | Pydantic shared contract | VERIFIED backend | Seven schemas unchanged; typed HTTP additions |
| NFR-TEC-05 | ResNet/MobileNet primary | BLOCKED | Actual weights and model preprocessing absent |
| NFR-TEC-06 | CLIP zero-shot baseline/fallback | BLOCKED | Actual CLIP model absent; safe escalation mechanism |
| NFR-TEC-07 | Dominant-color cross-check | BLOCKED | Actual model color branch absent |
| NFR-TEC-08 | Basic image quality | VERIFIED mechanism | Dimensions, luminance, edge variance and configured flags; thresholds pending |
| NFR-TEC-09 | NLP vocabulary/regex/fuzzy/script | PARTIAL | Title-only controlled lexical rules and script checks; fuzzy/description original scope not implemented |
| NFR-TEC-10 | Rule table plus lightweight classifier | PARTIAL | Deterministic canonical rules only under later scope; classifier absent |
| NFR-TEC-11 | Fixed FRS reason codes | PARTIAL | Runtime reason codes documented; exact mapping/presentation approval pending |
| NFR-TEC-12 | Fixed FRS queue states | PARTIAL | READY/NEEDS_REVIEW/HIGH_PRIORITY runtime; final FRS naming and policy approval |
| NFR-TEC-13 | Evaluation tooling | VERIFIED tooling | Arithmetic tests, provenance, coverage, ECE and manual gates; no real scores |
| NFR-TEC-14 | Optional MLflow/Docker/CLIP probe | NOT IMPLEMENTED / optional | Not added; core MVP scope |
| NFR-TEC-15 | Local training/inference environment | PARTIAL | Backend environment verified; actual GPU/weights/downloads pending |

Source constraints CON-01–12 retained: one dataset; five approved master-level classes instead of original proposed articleType level (formal reconciliation); two attributes; actual CV/CLIP pending; EN/AR fixed lexicon; templates only; no publishing; FastAPI ready/Streamlit pending; one listing; no unrelated features; milestone planning not acceptance; split by product ID, no resplit. Source LIM-01–09 apply: small images/label noise, curated/synthetic listings, no proven marketplace outcome, limited language and classes, training hardware unknown, manual subset actually 60 rather than original proposed 100–150. No external compliance or uptime certification.
