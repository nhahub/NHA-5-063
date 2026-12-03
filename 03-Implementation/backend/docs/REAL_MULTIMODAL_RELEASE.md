# Real Multimodal Integration Release Candidate — current report

## Implementation and source selection
The uploaded `SmartListing_Unified_Latest_Backend(2).zip` predates the stronger PreCV candidate's upload endpoint, REAL loader, configurable thresholds and release gates. The latter was retained and reconciled with M3 rather than reverting its fixes. Original archives were not modified. Source ZIP SHA256s are in `evidence/real_integration/source_provenance.json`. No live database is shipped.

M3 runtime source is unmodified. `app/providers/real_cv.py` loads the final `full_training/best.pt` once, verifies weight hash and actual class order against the canonical mapping and threshold file, uses the frozen MobileNet V3 Small dual head, and translates M3's `UNDETERMINED` into null/UNKNOWN (null confidence, per existing schema). Original raw confidences are preserved in M3 prediction evidence. No network download, CLIP online inference or training is required. CLIP is baseline evaluation evidence only. A missing/mismatched model fails startup; no mock fallback. The adapter uses only content-addressed `upload://...` references inside the validated local ImageStore. M3 quality flags are translated into `IMAGE_BLUR`, `IMAGE_LOW_RESOLUTION`, `IMAGE_LOW_BRIGHTNESS`, `IMAGE_TOO_BRIGHT`, and `IMAGE_UNREADABLE`; quality flags route to review and block specific fixes. Extremely disproportionate image dimensions (aspect >32:1) conservatively abstain rather than allocating unbounded blur-resize memory; this engineering guard is provisional, not a new approved business rule.

M1's original deterministic bilingual parser is preserved. The first 60-case REAL diagnostic found 40/56 admitted title type claims unresolved because the original dictionary omitted source canonical-group phrases. A separate `CatalogTitleNLPProvider` now derives the entire exact group vocabulary from the frozen M2 mapping table, not individual dataset labels, image predictions, or the manual gold. It combines source groups and M1 aliases, preserves title spans, rejects conflicting types, and excludes standalone `skin` according to the pre-existing M4 ambiguity decision. The adapter is activated in REAL mode; historical REAL_NLP fixture behavior remains unchanged. This is a **post-test engineering correction**, so its same-case rerun is a development diagnostic, not independent evidence. A new held-out set is needed for an unbiased final claim. The 60 titles are English; no real bilingual performance claim follows. Before/after evidence is kept separately.

## Frozen M3 CV reproduction
Actual CPU re-inference of all 6,460 cleaned test images, each individually SHA256-verified against `clean/clean_image_manifest.csv`. Test CSV hash `a843d6e3d30acfc2d097b8ef41f20dcf0fb899c6418a3b1c9a9073ed2f02d449`; model weight SHA256 `ebf284f008c350ca5c307e907212eb536c1234278d8611efa74786d25c61569c`; frozen calibration `thr-ab7d0b5c`. No threshold changes, no retraining, no test selection. Raw/thresholded prediction label differences versus M3: 0. Maximum CPU versus original confidence differences: approximately 0.0000068 (type), 0.0000048 (color).

| Metric | Category | Color |
|---|---:|---:|
| Eligible test rows | 6460 | 6410 |
| Closed-set accuracy | 98.7152% | 72.1217% |
| Closed-set macro F1 | 83.1857% | 66.6124% |
| M3 validation-frozen abstention threshold | 0.30 | 0.60 |
| Coverage | 100% | 70.5460% |
| Selective accuracy | 98.7152% | 84.4096% |
| Strict accuracy including abstentions | 98.7152% | 59.5476% |

50 neutral `multi` / `unknown` truth rows excluded from color scoring, but all 6,460 IDs retained and checked. M6 color gate supports the actual ordered 13-output head while retaining the legacy full-15-class gate for a future model that truly predicts 15 classes. The output CSVs `evaluation/cv_type_predictions_M3_real.csv` and `evaluation/cv_color_predictions_M3_real.csv` contain full IDs, canonical gold, actual predictions, confidences, versions and non-stub provenance. They remain subject to the formal release gate, not a fabricated approved freeze.

## Real API diagnostics and QA
- Full regression **765 passed in 26.63s** on Linux CPU Python 3.13.5; Windows rerun pending. Includes M3's own tests. The earlier interrupted full-run log is kept for audit, superseded by the completed run.
- Real API 5 source images (one per category) and 60 manual cases: no provider failures; 60/60 persisted and reopened; real seller ACCEPT persists after reopening with `published=false`. The HTTP smoke used actual Uvicorn, not a mocked transport; health/Swagger/OpenAPI and real upload→assess→read succeeded. Contract examples 61/61 checks.
- Original type claim diagnostic: 16/56 exact, 40 unresolved. After source-taxonomy adapter: 56/56 exact type and 56/56 color on the same admitted title claims (development diagnostic only). No test-based threshold tuning.
- Visual-mask manual diagnostic (52 category,29 color,29 both): strict mismatch F1 category 91.67%, color 80.00%; exact-both verdict 55.17%. The stricter joint title/visual mask (48 category,26 color,26 both) is separately recorded, not silently substituted for the approved visual mask. Coverage and abstentions are in the JSON. The manual metrics are **not official results**: no independent QA or approved M4 threshold freeze/protocol yet.
- Evidence: `evidence/real_integration/cv_reproduction.json`, `cv_reproduction_predictions.csv`, `full_regression.log`, `real_http_smoke.json`, `manual_real_diagnostics.json`, `manual_real_predictions.csv`, `manual_real_assessments.json`, `before_catalog_adapter/`, `contract_examples.log`, `manual_v2_preparation.log`.
- Reproduce without modifying original M3 evaluation records: `python scripts/reproduce_frozen_cv.py --test-zip <original test.zip>`; `python scripts/run_real_manual_diagnostics.py --test-zip <original test.zip>` (diagnostic only). Dataset is external; required only for these full reproductions.

## Recorded M4 decisions (4 groups)
`review/prec_v_decisions_M4_partial.json` records the user's explicit approvals, not an invented signoff timestamp or independent human reviewer. Original labels/approval files retained.
1. M4-MAP-001: retain six source-taxonomy exceptions in the 43,670 frozen dataset; no mapping/version changes or removals based on prediction outcomes.
2. M4-GT-001: retain 3 and hold 3 new visual attributes. Versioned `review/manual_approved_M4_v2.csv` and `evaluation/*_approved_M4_v2.csv` give 52 category,29 color,29 full; 23 category-only and 8 fully held. Original 52/32/32 files remain historical.
3. M4-NLP-001: `review/nlp_claim_gold_M4_v2.csv` has 112 retained (56+56),8 held attributes across four standalone-skin titles; title gold is separate from visual gold.
4. M4-POL-001: REAL mode defaults to CRITICAL cross-master mismatch; confirmed color mismatch MAJOR. Unknown/ambiguous/low confidence are uncertain, not confirmed mismatches. Missing claims retain the existing API `MISSING` status with `NONE` severity until the INFO enum/API decision is formally reconciled; there is no invented enum or minor shade rule.

Escalation, missing-claim routing, confidence threshold, image validation policy, clean dataset approval, evaluation protocol and API contract remain pending. REAL launcher explicitly uses provisional INTERIM routing and mismatch confidence 0.70, separate from M3's 0.30/0.60. All policy status remains PROPOSED; the system must not claim supervisor signoff. New pending QA/freeze templates bind the v2 hashes. `HOLD` requires matching versioned admission-mask hash in the QA release gate; changed labels cannot silently pass. No independent reviewer ID/timestamp is fabricated. No final independent QA signoff.

## Known limitations and audit of M3
- `other`: 16 test examples, 3 correct, recall 18.75%, precision 25%. Class imbalance (94 clean training examples) is a plausible contributor, not established causal proof. High overall accuracy conceals this weakness. No test tuning or demand for immediate retraining.
- Color selective accuracy 84.41% falls slightly below M3's 85% target; only 70.55% coverage with its own threshold; the M4 comparator's provisional 0.70 threshold is stricter still. `multi` and `unknown` are not model output classes; multi-colored/ambiguous items may need manual review. Color is weaker than category. No same-master detailed type or shade contradiction claim.
- M3 source README predates real training; final handoff and reproduced artifacts supersede it. Original runtime code, weights and frozen thresholds are preserved.
- Exact source-image hash leakage checks previously passed after quarantine; equal-dHash candidates are not a full perceptual near-duplicate clearance. No new changes to the frozen splits.
- M3 latency file is original DirectML evidence, not a general Windows or production SLA. API smoke and CPU tests are functional checks only. Host security/authentication/concurrent production load and all NFR acceptance criteria remain unapproved.
- Raw dataset archives, experimental weights, live database, environments and Streamlit frontend not included. No external publication. Frontend handoff can proceed with the draft contract but cannot certify final UI acceptance.
