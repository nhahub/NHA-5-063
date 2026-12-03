# Supported category conflict and advisory consensus — integration update

## Scope
This update is based on the 752-file Quality Features release. It does not modify the dataset, MobileNet checkpoint, frozen calibration, comparison thresholds, CLIP weights, or the experimental reader timeout/fallback implementation. The approved review floor is retained. The change is a Member-4 integration fix, not independent QA or supervisor approval.

## Correct comparison boundary
- A seller-selected category in the supported master_5 vocabulary is metadata, not visual evidence. Its disagreement with the image candidate no longer erases that candidate or converts a valid class to `UNSUPPORTED_CATEGORY`.
- The type finding continues to compare the image prediction with the claim extracted from the title, using the existing confidence gate. A trusted apparel candidate against a footwear title produces `TYPE_CONFLICT` and the existing severity/routing rule. The seller category disagreement is separately flagged (`IMAGE_SELLER_CATEGORY_CONFLICT`). It still requires review even when the title attributes agree. It is not a third checked attribute or a fabricated title mismatch.
- An unmapped seller category or genuinely unmapped image type remains guarded. If a valid image candidate exists, its value and confidence are retained for review; a guarded finding remains undetermined. A visual scope-reader disagreement has the distinct reason `IMAGE_SCOPE_DISAGREEMENT`. Low-confidence, missing, provider-failure and image-quality controls remain intact.
- Updated comparison rule versions end in `-scope2`. Older saved assessments are not rewritten; reassess to apply the new logic. The cross-master severity and routing settings remain as configured by the existing launcher.
- The frontend now shows the seller-category disagreement separately, the count of resolved type/color attributes, and `Insufficient evidence` instead of presenting a full unresolved range as a point score. Partial ranges are possible consistency ranges, not product quality or verified correctness.
- Consensus now names the leading visual candidate and, for an undetermined color, distinguishes whether the title agrees or differs. It never uses the title to select the visual candidate and never changes the underlying finding, confidence, review state, or suggestions. TTA is correlated with CNN; 3 paths are not 3 independent models.

## Validation-only consensus diagnostic
Reproduce from the backend using the original validation image ZIP:

```
python scripts/evaluate_consensus_validation.py --images-zip path/to/val.zip
```

The evaluation aligned 6,467 clean validation IDs and labels with saved CNN/CLIP artifacts. Of these, 6,406 have supported catalog color labels. At the actual comparison threshold of 0.70, raw CNN baseline accepts 3,891 (60.74% coverage), 3,463 correct (89.00% selective catalog-label agreement). Fresh original and horizontally flipped CNN inference was run on all 2,515 uncertain labeled rows; saved and fresh CNN leading classes agree on all those rows. 2,472 pass the runtime eligibility test for optional readers. CLIP scores are historical saved validation predictions using the same fixed color prompts, not freshly inferred here. Baseline raw metrics do not include quality gates; additional cases respect the runtime eligibility test.

| Diagnostic rescue rule | Additional accepted | Correct against catalog labels | Additional-case accuracy | Overall selective accuracy |
|---|---:|---:|---:|---:|
| All three leading paths agree | 1095 | 660 | 60.27% | 82.69% |
| Agreement + TTA >= .70 + CLIP >= .80 | 24 | 21 | 87.50% | 88.99% |
| Agreement + TTA >= .60 + CLIP >= .95 | 14 | 13 | 92.86% | 89.01% |

The strict variants have tiny additional samples and no independent holdout validation. Catalog labels are not manually adjudicated visual ground truth. These exploratory results do not justify promoting the advisory color candidate to a trusted prediction. No automatic fusion is enabled. No test split was used for rule selection. See `evidence/consensus_scope/validation.json` for the full results.

## Verification performed
- Full default backend suite (`pytest -q`): 797 passed.
- Separate M3 suite (`pytest -q m3_tests`): 27 passed.
- Frontend pure logic and API client (`test_api.py`, `test_presenters.py`, `test_quality_features.py`): 43 passed. Streamlit was unavailable in the test environment; the full interactive frontend suite was not run.
- API example checks (`python scripts/validate_examples.py`): 61/61.
- Real-model smoke (`python smoke_category_guard.py` from repository root with existing backend venv): packaged shirt image, matched title/category -> READY; wrong supported title/category -> TYPE_CONFLICT, HIGH_PRIORITY; correct title with wrong selected category -> NEEDS_REVIEW, no fabricated title conflict. The image prediction and confidence are identical across the three requests. Optional readers disabled to isolate this check. Optional screenshot-crop diagnostic did not reproduce the original uploaded dress's scores; the actual original photo must be retested on the user's machine. Deterministic contract fixtures separately exercise the exact 71% type/low-color pattern.

## Local acceptance checks
1. Apply the cumulative update over the existing project; verify root and backend manifests. Restart both servers with the same local CLIP directory and experimental vision flag (or 0 for baseline fallback).
2. Reassess the original yellow dress photo with `Women's Black Running Shoes`, seller category Footwear. If the original type prediction remains Apparel at >=70%, expect TYPE_CONFLICT, not UNSUPPORTED_CATEGORY. The untrusted color remains uncertain; advisory Yellow may be displayed as a possible conflict. Expect a possible consistency range of 0–50. The existing severity/queue may select HIGH_PRIORITY.
3. Reassess the same original photo with `Women's Yellow Summer Dress`, Apparel. Expect independent visual type and color scores; if type matches and color remains unresolved, possible consistency range 50–100. Do not equate this with a confirmed quality score.
4. Check `Women's Yellow Summer Dress` with Footwear separately: if type and color agree with title, the seller-category note still requires review. Verify both stored assessments and previously saved decisions remain accessible. Exercise known match/mismatch, report export, before/after, and offline fallback before the demonstration.
