# M6 technical QA recheck — real multimodal release

**Technical regression and data verification: PASS. Independent human QA: PENDING. Formal evaluation: BLOCKED.** This is an AI-assisted rerun on an extracted copy of the exact delivered release, not an attestation from M6. No policy approvals, reviewer signatures, or model weights were changed.

## Fresh checks
| Check | Result | Evidence |
|---|---|---|
| Original release hashes | 620/620 PASS | original_hashes.log |
| Combined suite | 765 passed in 27.03s | regression.log |
| M6 evaluation suite (subset) | 77 passed | m6.log |
| API example contract | 61/61 PASS | contract.log |
| Data/fixture consistency | 43,670 metadata rows, 0 color discrepancies, 8,730 rule fixtures, 12,219 checks, zero errors | data.log |
| V2 visual preparation | 52 category, 29 color, 29 full; zero global exact duplicate groups | manual.log |
| V2 masks / original hash | PASS, 112 admitted title attributes, 8 held | mask_integrity.json |
| Pending title claim gate | Expected rejection, exit 2 | nlp_gate.log |
| Pending manual freeze gate | Expected rejection, exit 2 | manual_gate.log |

Evidence directory: `evidence/qa_recheck/`. Python 3.13.5, Linux, PyTorch 2.10.0+cpu, torchvision 0.25.0+cpu. The fresh data check reports historical v1 masks (52/32/32); the separate v2 check verifies the current approved masks. Do not mix the versions. The existing frozen CV reproduction and real HTTP evidence remain in `evidence/real_integration/`; they were inspected, not independently rerun in this QA pass.

## Open findings / release gates
- Human independent review of six attribute decisions remains unsigned. M4 approvals and AI-assisted review are not an independent M6 signature.
- Seven M4 policy/contract approvals remain open; the API is draft, INFO severity reconciliation remains unresolved. The manual and NLP official gates correctly reject the pending artifacts. No official evaluation metrics produced in this pass.
- The original 60 manual cases informed the catalog NLP adapter; same-case diagnostics are not an independent holdout. New separately reviewed held-out titles (including Arabic if bilingual performance is claimed) are needed for an unbiased evaluation.
- Historical frozen CV reproduction: category accuracy 98.72%, other recall 18.75% (3/16), color selective accuracy 84.41% below 85% target; color coverage 70.55%. No threshold tuning on test. Near-duplicate perceptual clearance is not exhaustive.
- Windows verification, frontend integration, formal NFR acceptance remain pending.

## Disposition
Technical QA rerun passed, suitable for continuing draft frontend integration. Final certification is not granted. Human reviewer should inspect the versioned masks, review register, freeze records and independent held-out evidence before signing. Preserve original pending files. No retraining required for this recheck.
