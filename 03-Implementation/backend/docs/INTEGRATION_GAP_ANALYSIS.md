> **PreCV historical baseline.** Current REAL implementation, evidence and partial M4 decisions: [REAL_MULTIMODAL_RELEASE.md](REAL_MULTIMODAL_RELEASE.md). Current frontend wiring: [FRONTEND_REAL_HANDOFF.md](FRONTEND_REAL_HANDOFF.md). Earlier CV-pending statements and counts below are retained for audit, not current status.

# Integration gap analysis

| Area | Confirmed gap | Correction / status | Verification |
| --- | --- | --- | --- |
| Encoding | Windows cp1252 read bilingual UTF-8 fixture | Explicit UTF-8 in test and cross-role verifier; PowerShell UTF-8 settings | 697 suite; prior Windows 665 reproduction |
| Image intake | Opaque refs did not guarantee readable image | Raw upload endpoint; single PNG/JPEG, byte and pixel bounds, SHA256, revalidation; REAL requires verified ref | test_image_upload.py; HTTP smoke upload |
| Image quality | Prefixed flags could double prefix; no real basic measurement | Dimensions, luminance, edge variance, configurable thresholds; flags route review and block suggestions; numerical thresholds pending | test_image_upload.py; test_final_precv.py |
| Scope | Unsupported category only, no supported contradiction/CLIP signal comparison | Canonical seller-category contradiction and supplied CLIP scope signal -> uncertain | test_final_precv.py; real CLIP absent |
| CV | No trusted real factory and no output provenance gate | REAL mode factory, strict metadata, no fallback to mock, nonstub NLP/rules required | test_final_precv.py; real weights absent |
| Decision UI | No effective status readback after restart | GET decision history with event-backed effective_status; immutable proposal text preserved | test_final_precv.py; real HTTP reopen |
| Calibration | One constant and sorted vocabulary could obscure class index | Per-attribute configurable thresholds; exact type index gate; actual color order required from model | test_final_precv.py; test_release_gate.py |
| Policy | FRS differs from old severity and missing routing | Selectable FRS_CANDIDATE and CRITICAL cross-master config; defaults unchanged pending approval | test_frs_candidate_profile_is_selectable_but_proposed |
| FRS semantics | Same-master detail, numeric score, classifier/fuzzy, exact code naming and level vocabulary differ | Traceability records explicit differences; no unsupported new classifier or feature introduced | FRS_TRACEABILITY_MATRIX.md; reviewer decisions |
| Reproduction | Historical reports conflict with new status | Current docs indexed by REVIEW_ME_FIRST; manifest verification script | SHA256SUMS.txt; current QA summary |

No actual model or frontend artifacts supplied. Existing source data, tests and M4 approval records retained. New approvals not inferred.
