# Evaluation Report - M3 Computer Vision

**Validation** results were used for development decisions (epoch selection, temperature, thresholds). **Test** results are the final,
single-run held-out estimate; nothing was tuned on them. Never compare a validation number with a test number as if they were the same thing.

## 1. Training and model selection (validation)
| Epoch | Train loss | Type macro-F1 | Colour macro-F1 | Average | Seconds |
|---:|---:|---:|---:|---:|---:|
| 1 | 1.7677 | 0.7649 | 0.5270 | 0.6459 | 535.1 |
| 2 | 1.6326 | 0.7697 | 0.6209 | 0.6953 | 2786.4 |
| 3 | 1.2962 | 0.8252 | 0.6354 | 0.7303 | 3230.0 |
| 4 | 1.1580 | 0.8484 | 0.6543 | 0.7513 | 2223.2 |
| 5 | 1.0647 | 0.8313 | 0.6633 | 0.7473 | 2568.7 |
| 6 | 0.9887 | 0.8621 | 0.6546 | 0.7583 | 2476.6 |
| 7 | 0.9252 | 0.8529 | 0.6649 | 0.7589 | 2124.0 |
| 8 | 0.8853 | 0.8549 | 0.6633 | 0.7591 | 3090.2 |

Best epoch 8 (0.7591382). Epochs 6-8 differ by less than 0.001: treat as a plateau. A 10% subset baseline (3,074 images) reached best average 0.653095 at epoch 3.

## 2. Validation comparison: CLIP vs MobileNet (identical 6,467 ids; 6,406 supervised colour rows)
Raw argmax predictions, no thresholding. Id and label equality checks passed.

| Task | Metric | CLIP | MobileNet |
|---|---|---:|---:|
| Type | Accuracy | 0.9123 | 0.9884 |
| Type | Macro-F1 | 0.7358 | 0.8549 |
| Type | Weighted-F1 | 0.9371 | 0.9886 |
| Colour | Accuracy | 0.6328 | 0.7317 |
| Colour | Macro-F1 | 0.5829 | 0.6633 |
| Colour | Weighted-F1 | 0.6381 | 0.7356 |

Per-class, type (validation):

| Class | Support | CLIP P / R / F1 | MobileNet P / R / F1 |
|---|---:|---|---|
| accessories | 1663 | 0.982 / 0.765 / 0.860 | 0.982 / 0.978 / 0.980 |
| apparel | 3066 | 0.962 / 0.982 / 0.972 | 0.995 / 0.994 / 0.995 |
| footwear | 1374 | 0.991 / 0.991 / 0.991 | 0.997 / 0.996 / 0.997 |
| personal care | 344 | 0.984 / 0.730 / 0.838 | 0.966 / 0.988 / 0.977 |
| other | 20 | 0.010 / 0.200 / 0.019 | 0.304 / 0.350 / 0.326 |

Per-class, colour (validation):

| Colour | Support | CLIP F1 | MobileNet P / R / F1 |
|---|---:|---:|---|
| black | 1485 | 0.716 | 0.835 / 0.817 / 0.826 |
| white | 899 | 0.628 | 0.775 / 0.740 / 0.757 |
| grey_silver | 630 | 0.452 | 0.611 / 0.592 / 0.602 |
| blue | 969 | 0.703 | 0.821 / 0.813 / 0.817 |
| brown | 532 | 0.656 | 0.690 / 0.741 / 0.714 |
| beige_nude | 137 | 0.446 | 0.411 / 0.620 / 0.494 |
| red | 460 | 0.692 | 0.749 / 0.780 / 0.765 |
| pink | 289 | 0.590 | 0.679 / 0.616 / 0.646 |
| purple | 287 | 0.689 | 0.732 / 0.686 / 0.709 |
| green | 380 | 0.631 | 0.809 / 0.600 / 0.689 |
| yellow | 128 | 0.522 | 0.692 / 0.648 / 0.669 |
| orange | 93 | 0.400 | 0.523 / 0.495 / 0.508 |
| gold | 117 | 0.452 | 0.315 / 0.667 / 0.427 |

MobileNet beats CLIP on every colour class except gold (0.427 vs 0.452).

## 3. Calibration and selective prediction (fitted on validation)
| Task | T | ECE before | ECE after | Threshold | Coverage | Selective acc |
|---|---:|---:|---:|---:|---:|---:|
| Type | 0.960 | 0.0053 | 0.0042 | 0.300 | 1.000 | 0.9884 |
| Colour | 1.147 | 0.0462 | 0.0192 | 0.600 | 0.714 | 0.8511 |

Thresholds `thr-ab7d0b5c` are frozen. Type is already well calibrated (T near 1); colour was over-confident and temperature scaling cut ECE by
about 58%. Reliability diagrams: `reliability_type.png`, `reliability_colour.png`.

## 4. Final test results (single run, frozen thresholds)
Run 2026-11-29T22:45:05+00:00, model `cv-ebf284f0`, thresholds `thr-ab7d0b5c`, git `unknown`.

| Task | Rows | Accuracy | Macro-F1 | Threshold | Coverage | Selective acc | Strict acc |
|---|---:|---:|---:|---:|---:|---:|---:|
| Type | 6,460 | 0.9872 | 0.8319 | 0.300 | 1.000 | 0.9872 | 0.9872 |
| Colour | 6,410 | 0.7212 | 0.6661 | 0.600 | 0.705 | 0.8441 | 0.5955 |

50 neutral colour rows were excluded. Validation-to-test change: type macro-F1 0.8549 -> 0.8319, colour 0.6633 -> 0.6661, colour selective
accuracy 0.8511 -> 0.8441. The colour result **falls 0.0059 short of the 0.85 design target**; this is reported, not adjusted.

### CLIP vs transfer learning on test (6,460 matched ids)
| Task | Transfer learning macro-F1 | CLIP macro-F1 |
|---|---:|---:|
| Type | 0.8319 | 0.7392 |
| Colour | 0.6661 | 0.5697 |

CLIP type accuracy on test: 0.9121. The CLIP numbers use raw argmax; the transfer-learning macro-F1 values are closed-set as well, so the comparison is like-for-like.

### Per-class test results (generated from `evidence/metrics.json`)
<!-- PER_CLASS_TEST_START -->
**Type (5 classes)** - test, closed set, n=6460, accuracy 0.9872, macro-F1 0.8319

| Class | Support | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| accessories | 1693 | 0.978 | 0.980 | 0.979 |
| apparel | 2995 | 0.993 | 0.993 | 0.993 |
| footwear | 1359 | 0.999 | 0.993 | 0.996 |
| personal care | 397 | 0.968 | 0.987 | 0.978 |
| other | 16 | 0.250 | 0.188 | 0.214 |

**Colour (13 families)** - test, closed set, n=6410, accuracy 0.7212, macro-F1 0.6661

| Class | Support | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| black | 1443 | 0.813 | 0.801 | 0.807 |
| white | 883 | 0.771 | 0.738 | 0.754 |
| grey_silver | 670 | 0.600 | 0.545 | 0.571 |
| blue | 989 | 0.810 | 0.788 | 0.799 |
| brown | 539 | 0.643 | 0.744 | 0.690 |
| beige_nude | 124 | 0.404 | 0.694 | 0.510 |
| red | 470 | 0.759 | 0.798 | 0.778 |
| pink | 293 | 0.700 | 0.638 | 0.668 |
| purple | 259 | 0.697 | 0.718 | 0.707 |
| green | 404 | 0.821 | 0.557 | 0.664 |
| yellow | 115 | 0.784 | 0.757 | 0.770 |
| orange | 115 | 0.580 | 0.504 | 0.540 |
| gold | 106 | 0.297 | 0.623 | 0.402 |

Type confusion matrix (rows = true, columns = predicted):

| true \ pred | accessories | apparel | footwear | personal care | other |
|---|---:|---:|---:|---:|---:|
| accessories | 1659 | 17 | 2 | 8 | 7 |
| apparel | 17 | 2974 | 0 | 3 | 1 |
| footwear | 5 | 4 | 1349 | 1 | 0 |
| personal care | 4 | 0 | 0 | 392 | 1 |
| other | 11 | 1 | 0 | 1 | 3 |

Largest colour confusions on test (true -> predicted, count):

- grey_silver -> black: 110
- white -> grey_silver: 84
- grey_silver -> white: 77
- blue -> black: 75
- black -> grey_silver: 74
- black -> blue: 68
- black -> brown: 59
- green -> brown: 43
- blue -> white: 36
- blue -> grey_silver: 36

<!-- PER_CLASS_TEST_END -->

## 5. Interpretation
- **Type:** four large classes are at F1 0.977-0.997 on validation. The gap between accuracy (0.987) and macro-F1 (0.832) is the `other` class.
  On validation, 7 of 20 `other` images were found and only about 23 predictions were made for the class (precision 0.304). With so few
  images, confidence intervals are wide; treat `other` as unreliable rather than as a measured 0.33 F1.
- **Colour:** lowest F1 on gold, beige_nude, orange and grey_silver, which have small support and visually neighbouring families
  (the precise confusions are in `confusion_matrix_colour.png`; **Needs verification** by reading that matrix before naming the pairs).
- **Abstention:** colour at threshold 0.600 answers 70.5% of images with 84.4% accuracy; the other 29.5% are UNDETERMINED and count as wrong in strict accuracy (0.5955).
  Type effectively never abstains.
- **Error analysis:** `evidence/error_cases.csv` lists every misclassified test row. A systematic review (for example against the 6 taxonomy
  exceptions from the audit) has **not been done**; do not attribute the `other` errors to taxonomy problems until it is.

## 6. Caveats
Single test run; no confidence intervals; near-duplicate audit incomplete (possible optimistic bias); catalogue images only;
the 0.85 / 0.95 targets are code defaults pending confirmation by the team.
