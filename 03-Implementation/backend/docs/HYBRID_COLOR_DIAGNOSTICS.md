# Hybrid color diagnostic update (experimental, advisory only)

This cumulative update preserves all existing M4 policies, frozen weights, thresholds, dataset files and prior cosmetic ROI check. It adds a conservative neutral-background foreground mask, per-pixel HSV-family voting and median-color cross-check for non-cosmetic categories. The raw CNN top-1 must agree. Cosmetic-specific ROI is retained for pink/red; other uncertain colors get only the rejected top-1 and score when the sole M3 flag is low color confidence. Neither signal changes predicted_color, color_confidence, mismatch outcome, review routing or suggestions. Seller title is not an input. Quality-failed photos do not produce a new hint. No model is retrained.

## Evidence and limitations
- Verified the hashes of all 6467 validation images and frozen validation logits. 1871 had color confidence below 0.60. 28 passed the new foreground agreement rule, 17 matched the catalog color label (60.7%). Footwear: 1 of 3. Catalog labels are not independent verified visual truth. This agreement is too low for automatic promotion; no threshold is changed.
- Separate crop diagnostic (not enabled): 1487 eligible neutral-background crops; at crop score >=0.8, original/crop top-1 and category agreement yielded 36 catalog-label-eligible cases, 25 correct. At >=0.95 only two eligible, both correct; insufficient evidence. No test split was used.
- Two real validation footwear images, two conflicting seller titles each: all four returned UNKNOWN, NEEDS_REVIEW, no suggested correction; flags did not depend on title. Sample 10173 has a black hint but catalog label brown, demonstrating why the hint remains unconfirmed.
- 75 targeted backend tests and 26 pure frontend/API-client tests passed. Full backend regression was stopped by the execution timeout at 57% without a final result; full frontend/browser suite was not run (Streamlit absent). Exact flip-flop image was not available; no claim that its color is now correctly determined. Run new assessments, not historical results.
- No independent human approval or academic evaluation is implied. Full regression, browser verification, and an independently labeled validation set are required before enabling any automatic fallback.

## Reproduce
From backend: `python scripts/diagnose_hybrid_color.py PATH_TO_VAL_ZIP`, `python scripts/diagnose_crop_color.py PATH_TO_VAL_ZIP`, `python scripts/diagnose_hybrid_api.py PATH_TO_VAL_ZIP`. See evidence/hybrid_color. For a full regression on Windows: `python -m pytest -q tests qa/evaluation m3_tests`.
