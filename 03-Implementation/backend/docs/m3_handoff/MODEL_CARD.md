# Model Card - SmartListing CV (MobileNetV3-Small, two heads)

**Version:** `cv-ebf284f0+thr-ab7d0b5c` | **Owner:** Member 3 | **Status:** evaluated once on the held-out test split.

## Purpose and intended use
Provide image-side evidence for fashion listing checks: the predicted broad product type (5 classes) and colour family
(13 classes), with calibrated confidence and image-quality flags. It supports a **review workflow** (flag, route, suggest); it is not
designed to make final, automatic decisions about sellers or listings.

**Out of scope / not validated:** fine-grained product categories (`canonical_group`); `unknown`/`multi` colour decisions;
real seller photos (cluttered, user-taken); non-fashion products; any use on images of people; legal or compliance decisions.

## Model
MobileNetV3-Small (ImageNet-initialised) shared backbone, two linear heads (type 5, colour 13), input 128x128, about 3.86 MB checkpoint
(`best.pt`). Outputs are temperature-scaled (type T=0.960, colour T=1.147) and thresholded (type 0.300, colour 0.600); below threshold
the answer is `UNDETERMINED`. A CLIP ViT-B/32 zero-shot model is kept only as a baseline.

## Training data
Cleaned train split of Fashion Product Images (Small): 30,743 images (type: apparel 14,620; accessories 7,889; footwear 6,484;
personal care 1,656; other 94; colour: 30,460 supervised rows). Exact cross-split duplicates were quarantined (749 rows overall).
Class imbalance handled with inverse-square-root class weights on train only.

## Evaluation data
Validation (6,467; 6,406 colour rows) for selection/calibration; test (6,460; 6,410 colour rows) used once for final results.

## Performance (test)
| Task | Accuracy | Macro-F1 | Coverage | Selective acc | Strict acc |
|---|---:|---:|---:|---:|---:|
| Type | 0.9872 | 0.8319 | 1.000 | 0.9872 | 0.9872 |
| Colour | 0.7212 | 0.6661 | 0.705 | 0.8441 | 0.5955 |

CLIP zero-shot (same ids): type macro-F1 0.7392, colour macro-F1 0.5697. Per-class results: `EVALUATION_REPORT.md`.
Read the type accuracy together with the macro-F1: the high accuracy hides a weak `other` class (validation F1 0.326, 20 images).

## Known limitations and risks
- Colour is the weaker head; confusable families (grey_silver, beige_nude, orange, gold) have the lowest F1. On test, colour
  selective accuracy (0.8441) is below the 0.85 design target.
- A predicted type of `other` is unreliable (validation precision 0.304): downstream rules should not raise a hard mismatch on it alone.
- Domain shift: training/test images are catalogue shots with near-white backgrounds at roughly 60x80 px.
- Near-duplicate leakage was not fully audited; the test estimate may be optimistic.
- Calibration was fitted on validation and verified on test only through the reported metrics (no recalibration on test).
- Quality flags are percentile-based heuristics (about 2% of similar images are flagged BLURRY by design).

## Ethical and operational considerations
- The model uses only the image; it does not use gender, price, seller identity or any personal attributes as input. Catalogue images
  may contain models wearing the products; **fairness across people or skin tones has not been measured** (Needs verification if required).
- Wrong colour/type evidence can unfairly flag honest sellers. Keep a human in the loop and show the evidence and confidence.
- Treat `UNDETERMINED` and `IMAGE_UNREADABLE` as "no evidence", never as a mismatch.
- Re-evaluate after any change of weights, thresholds, preprocessing, taxonomy or data; version strings must travel with every prediction.
- Latency (laptop, DirectML): median 53.78 ms, p95 69.88 ms per image on a 5-image sample; not a load test.
