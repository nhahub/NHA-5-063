> **PreCV historical baseline.** Current REAL implementation, evidence and partial M4 decisions: [REAL_MULTIMODAL_RELEASE.md](REAL_MULTIMODAL_RELEASE.md). Current frontend wiring: [FRONTEND_REAL_HANDOFF.md](FRONTEND_REAL_HANDOFF.md). Earlier CV-pending statements and counts below are retained for audit, not current status.

# SmartListing final pre-CV / pre-frontend release candidate report

**Status: technically tested cumulative candidate, NOT approved final release or real multimodal acceptance.** The requested filename is used for delivery, but human decisions, resulting FRS contract reconciliation, and target Windows validation are still pending. No new approval or real model metrics claimed. Original inputs unchanged.

## A. Completed and verified

| Work | Actual result / evidence under evidence/final_precv/ |
| --- | --- |
| Preserved baseline | 653 baseline.log; 665 regression.log; user Windows 665 in 27.37s |
| Current regression | 697 passed in 15.63 s, regression_candidate.log |
| Cross-platform fix | explicit UTF-8 source; prior Windows evidence retained; new Windows run pending |
| Image upload and quality | test_image_upload.py; actual HTTP upload 201/corrupt 422 in http_smoke_candidate.json; configured flags tested |
| CV adapter / scope | test_final_precv.py; REAL requires trusted factory and validated local ref, strict output metadata, no stub fallback; real weights absent |
| Canonical data | 43,670 crosschecks, 0 color mapping discrepancies; cross_role_candidate.log; original source bytes data_audit.json |
| NLP/rules | 20 conformance cases, 8,730 rule fixtures/12,219 checks, zero errors; nlp_conformance_candidate.log, cross_role_candidate.log |
| SQLite/API/seller | 15/15 HTTP, 3/3 decisions, 3/3 reopen plus history, integrity ok; http_smoke_candidate.json |
| Evaluation readiness | frozen manifest and exact type index gate, templates, arithmetic tests; split_audit_candidate.log, manual_candidate.log, regression_candidate.log |
| Contract examples | 61/61 checks, contract_examples_candidate.log |
| FRS/NFR/docs/handoffs | Current docs exact FR/AC and NFR matrix, candid limitations, human review packet, Windows instructions |
| Release verification | SHA256SUMS.txt and scripts/verify_release_hashes.py; packaged source excludes caches/venv/large duplicate images |

## B. Remaining

1. Human review decisions and authorized approval: mapping exceptions, new manual requests, title claim gold, policies, thresholds/limits as applicable, API/FRS scope and terminology, optional score omission. Independent QA cannot be claimed by the AI or self-review. Any label/contract change needs versioned regeneration and regression.
2. Technical contract reconciliation that may follow decisions: FR-019 severity-level output, exact reason/queue display codes, optional feature omission/toggle; original fuzzy/classifier/description clauses differ from later scope. Current code is not claimed to satisfy these original clauses fully.
3. Real CV artifacts/preprocessing/CLIP/dominant-color checks, validation calibration, real inference smoke, held-out CV and multimodal evaluation. NLP claim evaluation can run sooner after human gold approval.
4. Actual Streamlit integration, full E2E/usability, final timing and human acceptance.
5. Reproduce current 697 tests and new HTTP smoke in the isolated Windows environment. Global host pip check not clean because unrelated moviepy conflicts with Pillow; prior Windows check not current version. No production certification.

See REVIEW_ME_FIRST.md for exact commands. Earlier reports are historical. Candidate can be used to integrate against draft API but do not call it final approved system.
