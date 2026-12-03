# M3 Technical Documentation - Computer Vision & Model Evaluation

Convention: **Needs verification** marks a statement that depends on code or files that were not inspected by the author
of this document (for example the locally modified training script). `tools/verify_numbers.py` checks the quoted numbers
against the real artifacts.

## 1. System context
SmartListing Copilot analyses fashion listings before publication. The CV component looks at the product image and returns
`VisualEvidence`: a predicted product type, a predicted colour family, calibrated confidences, optional CLIP type and
image-quality flags. Downstream components (M1 mismatch rules, M4 orchestration, M6 audit) consume that evidence.

```
images + clean CSVs -> audit_data -> train_transfer (train only) -> val logits
                                   -> calibrate (val only) -> thresholds.json  [FROZEN]
                       clip_baseline (fixed prompts)
test CSV -> evaluate (frozen thresholds, run once) -> evidence/   ;   cv_infer -> VisualEvidence -> M4
```
Source modules (`m3_cv/m3_cv/`): `data.py`, `audit_data.py`, `config.py`, `quality.py`, `color.py`, `color_rules_eval.py`,
`torch_utils.py`, `train_transfer.py`, `clip_baseline.py`, `metrics.py`, `calibrate.py`, `evaluate.py`, `cv_infer.py`, `latency.py`.

## 2. Dataset and cleaning
- Source: Kaggle *Fashion Product Images (Small)* (`styles.csv` + JPGs), split 70/15/15 with `random_state=42`
  (not stratified), per the project data dictionary.
- Exact-byte duplicate audit: **334** cross-split duplicate groups found; **749** rows quarantined; **0** exact cross-split
  duplicates remain.

| Split | Original | Quarantined | Remaining |
|---|---:|---:|---:|
| Train | 31,093 | 350 | 30,743 |
| Validation | 6,663 | 196 | 6,467 |
| Test | 6,663 | 203 | 6,460 |
| Total | 44,419 | 749 | 43,670 |

- Test preflight passed: 6,460 usable rows, 6,460 unique ids, 0 missing images, 5 type labels, 6,410 supervised colour rows
  (the other 50 are neutral `unknown`/`multi`).
- **Near-duplicate audit was not completed.** Earlier notes mention 614 candidate groups and 6 taxonomy exceptions (for example
  items such as backpacks labelled `other`). **Needs verification** of the final audit status before quoting them as results.
- Leakage controls in code (`data.py`): ids resolved from file names (paths in CSVs are environment-specific), a hard
  assertion that product ids are disjoint across splits, SHA-256 duplicate audit, optional quarantine-CSV filter.
- Directory note: metadata lives in `../data/metatdata/` (literal spelling).

### Labels
- Type target `master_5`: accessories, apparel, footwear, personal care, other.
  Train counts: apparel 14,620; accessories 7,889; footwear 6,484; personal care 1,656; other 94.
- Colour target `colour_family`: 13 supervised families (black, white, grey_silver, blue, brown, beige_nude, red, pink, purple,
  green, yellow, orange, gold). `multi` and `unknown` are neutral: excluded from colour loss and metrics (they give no clear
  colour contradiction). Colour label counts: train 30,460, validation 6,406, test 6,410 supervised rows.

## 3. Colour mapping
The canonical mapping from source `baseColour` to colour families is produced by the data-cleaning stage (M2) and saved as
mapping artifacts (`colour_mapping.csv` etc., see the project data dictionary). M3 consumes `colour_family` as the label.
`color.py` additionally provides a rule-based HSV dominant-colour **verifier** (foreground masking, k-means, HSV rules). It never
overrides the CNN. `color_rules_eval.py` measures it on validation; **no result for it appears in the handoff, so its accuracy is
not reported here (Needs verification / not evaluated).**

## 4. Transfer-learning model
- MobileNetV3-Small backbone (ImageNet weights), shared features, two linear heads (type: 5, colour: 13), dropout 0.2.
- Input 128x128. Augmentation: random-resized-crop (scale 0.8-1.0), horizontal flip, small brightness/contrast jitter.
  **No hue/saturation jitter**, because it would corrupt colour labels.
- Loss: weighted cross-entropy per head, inverse-square-root class frequency weights computed on train; colour loss ignores neutral rows.
- Optimiser AdamW (head lr 1e-3, backbone lr 2e-4 by default, weight decay 1e-4), cosine schedule. Epoch 1 backbone frozen, unfrozen from epoch 2.
- Early stopping (`--patience 4 --min-delta 0.001`) and TensorBoard logging exist in the locally modified training script
  (**Needs verification** against the source; they are not in the reference version).
- Best checkpoint = highest average of type and colour validation macro-F1. Reported best epoch: 8 (0.7591382). Epochs 6-8 are within
  0.001 of each other, so describe the result as a plateau from epoch 6. **Needs verification:** how `--min-delta` interacts with
  checkpoint selection (the epoch-8 gain over epoch 7 is 0.00024).
- Backend: DirectML `privateuseone:0`. Total wall-clock of the 8 epochs: 19,034 s (about 5.3 h).
- Only train data was used for fitting; validation for epoch selection and calibration; test only in the final evaluation.

Full training history: see `EVALUATION_REPORT.md` section 1.

## 5. CLIP zero-shot baseline
`openai/clip-vit-base-patch32`, loaded with safetensors. Type: prompt-ensembled class embeddings for the five types.
Colour: one prompt per family. Prompts are fixed in `config.py` and were not tuned on test. DirectML does not support the Float64
operation in the text encoder, so text embeddings are computed on CPU while image embeddings run on the selected device.
Outputs: `clip_val.npz`, `clip_test.npz` (type/colour probabilities, labels, ids). No model fusion was implemented.

## 6. Image-quality checks
`quality.py` computes, per image: width/height, blur (variance of the Laplacian after resizing to height 128), foreground mean
luminance and foreground fraction (foreground = pixels not near-white, since product shots have white backgrounds).

| Flag | Rule | Fitted value |
|---|---|---|
| `LOW_RESOLUTION` | min(width, height) < `min_side_px` | 60 px |
| `BLURRY` | blur variance < `blur_var_min` | 32.967 |
| `TOO_DARK` | foreground fraction > 0.005 and foreground mean < `dark_mean_max` | 35 |
| `TOO_BRIGHT` | foreground fraction >= `bright_min_fg_frac` and foreground mean > `bright_mean_min` | 230 (fraction 0.05) |

Fitted on 3,000 random train images (seed 42): blur 2nd percentile = 32.967 (median 279.22); foreground brightness p1 = 45.03,
p99 = 223.15. Because thresholds are percentile-based, about 2% of similar images are flagged `BLURRY` by construction; the flags
are advisory and do not change the predicted labels. `quality_config.json` is loaded automatically by `CVInference`.

## 7. Calibration and selective prediction
Fitted on validation logits only (`calibrate.py`): temperature scaling (minimise NLL), 15-bin ECE, and a confidence threshold chosen as
the **lowest** grid value (0.30-0.995, step 0.005) whose selective accuracy meets the target with coverage >= 0.50.
Targets in code: 95% (type), 85% (colour) - **defaults that must be confirmed against the approved requirements**.

| Task | Temperature | ECE before | ECE after | Threshold | Val coverage | Val selective acc |
|---|---:|---:|---:|---:|---:|---:|
| Type | 0.960 | 0.0053 | 0.0042 | 0.300 | 1.000 | 0.9884 |
| Colour | 1.147 | 0.0462 | 0.0192 | 0.600 | 0.714 | 0.8511 |

Version strings: thresholds `thr-ab7d0b5c`; model `cv-ebf284f0+thr-ab7d0b5c`. Interpretation: the type threshold sits at the
lowest grid value, i.e. the target was already met without abstaining, so type almost never returns UNDETERMINED. The colour target
was met on validation by a very small margin (0.8511 vs 0.85).

Metric definitions: **closed-set** = every row scored with its top-1 prediction; **coverage** = share of rows whose confidence reaches
the threshold; **selective accuracy** = accuracy on those rows only; **strict accuracy** = correct / all rows, where an UNDETERMINED
prediction counts as wrong; UNDETERMINED is never counted as correct.

## 8. Inference pipeline
`CVInference.predict(image, listing_id)`: open image (bad input -> UNDETERMINED + `IMAGE_UNREADABLE`, never raises) -> quality flags ->
model logits -> temperature-scaled softmax -> compare max probability with the frozen threshold (below -> UNDETERMINED + `LOW_CONFIDENCE_*`)
-> `VisualEvidence`. See `INFERENCE_AND_INTEGRATION_GUIDE.md`.

## 9. Evaluation methodology
- Validation: model selection, calibration, thresholds, CLIP-vs-MobileNet comparison on identical ids.
- Test (`evaluate.py`, run once): checks the weights hash against `thresholds.json`; writes `test_eval_record.json` **before** scoring and
  refuses a different threshold version afterwards unless `--acknowledge-retune` is given; produces the evidence package.
- Reported metrics: accuracy, macro-F1, per-class precision/recall/F1/support, confusion matrices, coverage, selective and strict accuracy.
- Not used for any decision on test: thresholds, prompts, model parameters, preprocessing.

## 10. Final results (test split)
Type (6,460 rows): accuracy 0.9872, macro-F1 0.8319, coverage 1.000, selective = strict accuracy 0.9872.
Colour (6,410 supervised rows; 50 neutral excluded): accuracy 0.7212, macro-F1 0.6661, coverage 0.705, selective accuracy 0.8441, strict accuracy 0.5955.
CLIP on the same 6,460 ids: type macro-F1 0.7392 (accuracy 0.9121), colour macro-F1 0.5697. Details and per-class tables: `EVALUATION_REPORT.md`.

## 11. Limitations
1. **Colour selective accuracy on test (0.8441) is below the 0.85 target** that was met on validation (0.8511); report it as is.
2. Type threshold 0.300 means no practical abstention; the weak `other` class (precision about 0.30 on validation) is not protected by thresholds.
3. `other` has 94 / 20 / 16 images (train / validation / test; test count from the 28 Nov audit, confirm in `metrics.json`): any metric for it has very wide uncertainty.
4. Colour is ambiguous between neighbouring families (grey_silver, beige_nude, orange, gold are the weakest).
5. Data are catalogue-style product photos (small, near-white background). Performance on real seller photos is **not measured**.
6. Near-duplicate audit and 6 taxonomy exceptions remain open; near-duplicates across splits could make test numbers optimistic.
7. Latency was measured on 5 images, single process, no concurrency; hardware is a laptop with DirectML.
8. `run_config.json` records `git: unknown` (the project is not a git repository); use the source-file SHA-256 values in `ARTIFACT_MANIFEST.md` to identify the code.
9. Unit tests use synthetic data and do not measure code coverage.


## Audit addendum (30 Nov 2026)
The supplied `train_transfer.py` was inspected during M3/Backend integration:
- `--patience` and `--min-delta` are present.
- Checkpoint selection stores the highest raw average validation macro-F1 (`score > best`).
- `min_delta` is used only by the early-stopping counter (`score > best_for_stopping + min_delta`), not by checkpoint selection.
- Therefore the best checkpoint can update by less than `min_delta` even when the early-stopping counter is not reset. This is intentional in the current code and should be described accurately.
