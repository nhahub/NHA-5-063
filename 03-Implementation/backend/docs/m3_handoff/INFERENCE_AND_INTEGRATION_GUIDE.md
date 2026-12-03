# Inference and Integration Guide (for Member 4)

Contract names below are those of the reference implementation in `m3_cv/m3_cv/cv_infer.py`. Confirm them against your copy
(the file was edited locally for DirectML); the Pydantic/API schema is owned by Member 4 and **has not been verified against this module**.

## 1. Loading
```python
from m3_cv.cv_infer import CVInference, MockCV

cv = CVInference.from_artifacts("artifacts/full_training", device="auto")   # loads best.pt, thresholds.json, quality_config.json
print(cv.model_version)                                                      # cv-ebf284f0+thr-ab7d0b5c
```
`from_artifacts` recomputes the SHA-256 of `best.pt` and raises `RuntimeError` if it differs from `thresholds.json["weights_sha256"]`
(weights and thresholds must always be shipped together). Weights are read onto CPU first and then moved to the device (DirectML-safe).
Optional arguments: `clip=True` (slow, one image at a time) fills `clip_type`; `colour_crosscheck=True` adds a rule-based colour check.
Load the model once at application start, not per request.

## 2. Calling
```python
ev = cv.predict("path/to/image.jpg", listing_id="4609")      # dict (VisualEvidence.to_dict())
```
`image` may be a file path, raw bytes or a PIL image. Reference result:
```json
{"listing_id": "4609", "predicted_type": "accessories", "predicted_color": "blue",
 "type_confidence": 0.8093, "color_confidence": 0.9458, "clip_type": null,
 "image_flags": [], "model_version": "cv-ebf284f0+thr-ab7d0b5c",
 "extras": {"raw_type": "accessories", "raw_color": "blue"}}
```

## 3. VisualEvidence fields
| Field | Type | Semantics |
|---|---|---|
| `listing_id` | `str` | echoed from the call |
| `predicted_type` | `str` | one of `accessories, apparel, footwear, personal care, other`, or `UNDETERMINED` |
| `predicted_color` | `str` | one of the 13 families, or `UNDETERMINED` (never `unknown` / `multi`) |
| `type_confidence` | `float \| None` | calibrated top-1 probability, 4 decimals; `None` if the image is unreadable |
| `color_confidence` | `float \| None` | same for colour |
| `clip_type` | `str \| None` | CLIP zero-shot type if enabled, otherwise `None` (default: always `None`) |
| `image_flags` | `list[str]` | see section 4; empty list if none |
| `model_version` | `str` | `<weights-hash-prefix>+<threshold-version>`; log it with every decision |
| `extras` | `dict` | outside the contract: `raw_type`, `raw_color` (top-1 before thresholding), optionally `dominant_color_family` |

## 4. Flags
| Flag | Meaning | Effect on prediction |
|---|---|---|
| `LOW_RESOLUTION` | shorter side < 60 px | none (advisory) |
| `BLURRY` | Laplacian variance < 32.967 | none (advisory) |
| `TOO_DARK` / `TOO_BRIGHT` | foreground luminance < 35 / > 230 | none (advisory) |
| `LOW_CONFIDENCE_TYPE` | confidence < 0.300 | `predicted_type = UNDETERMINED` |
| `LOW_CONFIDENCE_COLOR` | confidence < 0.600 | `predicted_color = UNDETERMINED` |
| `IMAGE_UNREADABLE` | missing / corrupt / empty input | both predictions `UNDETERMINED`, confidences `None` |
| `COLOR_CROSSCHECK_DISAGREES` | only with `colour_crosscheck=True` | none (advisory) |

## 5. Rules the consumer must respect
1. **UNDETERMINED means "no visual evidence"**, not a mismatch. Never compare it with a seller claim.
2. `predict` never raises for bad images; it still raises if the model artifacts themselves are bad or mismatched at load time.
3. Colour will answer only about 70% of images (test coverage 0.705); the answered ones are about 84% accurate. Plan the fallback (human review).
4. Type almost never abstains. A predicted type of `other` was right only about 30% of the time on validation: do not raise a hard
   category mismatch on `other` alone.
5. Compare against seller claims using the same vocabularies. Seller `unknown` / `multi` colour claims must be treated as neutral; labels such as
   `personal care`, `grey_silver`, `beige_nude` must match exactly (case, underscores). Normalise in M1/M4, not in the CV module.
6. Thresholds are **frozen**. Do not recalibrate or edit `thresholds.json`; a new weights file requires a new calibration and a new version.
7. Thread-safety, batching and async execution were not tested. Call `predict` from a single worker or guard it yourself.

## 6. Mock for development
`MockCV().predict(None, "id")` is deterministic (hash of the listing id), returns valid labels and fixed confidences 0.90 / 0.85, `model_version = "mock-cv-0"`.
Use it for API tests and demos without weights; never mix mock output with real results.

## 7. Deliverables to integrate
`best.pt`, `thresholds.json`, `quality_config.json` (same folder), the `m3_cv` package and `requirements_environment.txt`
(DirectML environment: do not upgrade torch). On a machine without DirectML, `device="cpu"` works with the same weights (**Needs verification** with the CPU wheels you deploy).

## 8. What Member 3 does not own
HTTP endpoints, request validation, the Pydantic model, authentication, queueing, concurrency, storage of uploaded images, the mismatch rules (M1),
the user interface, and the independent audit (M6). Integration is **pending** until Member 4 confirms the contract in code.
