# CV Integration Guide — Member 3 (VisualEvidence)
Contract `1.0.0-draft` rev `2026-11-18-r2` (candidate, not frozen). Stub JSON below is mock output showing SHAPE only. No model is trained or modified here; the adapter is architecture-independent (CLIP, MobileNet, ResNet … all behind `predict`).

## 1. Interface
`CVProvider.predict(listing_input: ListingInput) -> VisualEvidence` (`app/providers/interfaces.py`) with `meta: ProviderMeta` (`mode=REAL`, `is_stub=False`) and optional `available: bool` (set `False` if weights failed to load ⇒ API reports `CV_PROVIDER_UNAVAILABLE`).
`image_path_or_upload_ref` is an OPAQUE reference: resolve it yourself, safely (no `..`, no arbitrary absolute paths). The backend never opens it.

## 2. Fields
| Field | Rule |
|---|---|
| `listing_id` | copy from input, unchanged |
| `predicted_type`, `predicted_color` | free text (canonical names agreed with M2; final five categories OPEN, D-05); `null` if no prediction |
| `type_state`, `color_state` | `PREDICTED` / `UNKNOWN` (ran, undecided) / `UNAVAILABLE` (did not run). Inferred from the value if omitted. UNKNOWN/UNAVAILABLE ⇒ value AND confidence must be null |
| `type_confidence`, `color_confidence` | float in [0,1] or null; NaN/inf rejected |
| `clip_type` | optional string (CLIP baseline label) |
| `image_flags` | UPPER_SNAKE list: `LOW_RESOLUTION`, `BLURRY`, `LOW_BRIGHTNESS`, `LOW_CONFIDENCE_TYPE`, `LOW_CONFIDENCE_COLOR` (recommended; extend and tell M4) |
| `model_version` | required, e.g. `clip-zs-0.1` / `mobilenet-tl-0.1`; tag it with your threshold version |
| `provider_meta` | `ProviderMeta(provider_name, mode=REAL, is_stub=False)` |

How flags are used today (PROVISIONAL): `LOW_CONFIDENCE_*` ⇒ that attribute becomes UNDETERMINED (the backend has NO numeric confidence threshold; thresholds are yours, selected on validation only); `BLURRY`/`LOW_RESOLUTION`/`LOW_BRIGHTNESS` ⇒ review.

## 3. Example outputs (stub shape)
Confident prediction (scenario C):
```json
{
  "listing_id": "DEMO-LST-002",
  "predicted_type": "dress",
  "predicted_color": "blue",
  "type_state": "PREDICTED",
  "color_state": "PREDICTED",
  "type_confidence": 0.93,
  "color_confidence": 0.9,
  "clip_type": null,
  "image_flags": [],
  "model_version": "STUB-CV-0",
  "provider_meta": {
    "provider_name": "mock_cv",
    "mode": "STUB",
    "is_stub": true,
    "note": "STUB: deterministic fixture, not a trained CV model"
  }
}
```
Low confidence (scenario F):
```json
{
  "listing_id": "DEMO-LST-005",
  "predicted_type": "dress",
  "predicted_color": "blue",
  "type_state": "PREDICTED",
  "color_state": "PREDICTED",
  "type_confidence": 0.31,
  "color_confidence": 0.28,
  "clip_type": null,
  "image_flags": [
    "LOW_CONFIDENCE_TYPE",
    "LOW_CONFIDENCE_COLOR",
    "BLURRY"
  ],
  "model_version": "STUB-CV-0",
  "provider_meta": {
    "provider_name": "mock_cv",
    "mode": "STUB",
    "is_stub": true,
    "note": "STUB: deterministic fixture, not a trained CV model"
  }
}
```
Unknown product type (scenario G):
```json
{
  "listing_id": "DEMO-LST-008",
  "predicted_type": null,
  "predicted_color": "blue",
  "type_state": "UNKNOWN",
  "color_state": "PREDICTED",
  "type_confidence": null,
  "color_confidence": 0.87,
  "clip_type": null,
  "image_flags": [],
  "model_version": "STUB-CV-0",
  "provider_meta": {
    "provider_name": "mock_cv",
    "mode": "STUB",
    "is_stub": true,
    "note": "STUB: deterministic fixture, not a trained CV model"
  }
}
```
Explicit failure: `raise ProviderError("...")` (or set `available=False`). Never return a guess to hide a failure.

## 4. Sample integration call
```python
from app.schemas import ListingInput
from examples.adapters.cv_adapter_example import MyCVAdapter      # replace with your class
li = ListingInput(listing_id="L1", product_id="P1", image_path_or_upload_ref="upload://demo/L1.jpg", seller_title="Blue dress")
evidence = MyCVAdapter().predict(li)       # -> VisualEvidence (validated by the Pydantic model itself)
print(evidence.model_dump_json(indent=2))
```

## 5. Mock replacement procedure
1. Copy `examples/adapters/cv_adapter_example.py` (runnable; returns UNAVAILABLE until `_infer` is implemented ⇒ everything routes to NEEDS_REVIEW — safe default).
2. Load weights once in `__init__` (never per request). Implement `_infer` returning type/color/confidences/flags.
3. Conformance (shape only, NOT accuracy): `python scripts\check_provider.py cv your_pkg.cv_infer:YourCV`.
4. Register: `create_app(cv=YourCV())`.
5. Staging plan from the project plan: CLIP baseline can go in first (label it a temporary baseline in `model_version`).
Timeouts: default 10 s bounded wait (`Settings.provider_timeout_seconds`, NOT a measured value ⇒ `CV_PROVIDER_TIMEOUT`). Latency measurement for NFRs is yours (M3) with M6 verifying; nothing here measures it.

## Day 4 — evidence requirements of suggestion eligibility (Habiba)
A specific image-based correction is proposed only if, for that attribute: `*_state == PREDICTED` with a value; a confidence **is provided** (null ⇒ no suggestion, `CONFIDENCE_UNAVAILABLE`); confidence ≥ `SuggestionConfig.min_confidence` (**placeholder 0.70, not calibrated, not approved** — we do not assume your confidences are calibrated; give us the validation-only threshold when you have it, D-29); and no `LOW_CONFIDENCE_TYPE/COLOR` flag for that attribute; and none of `BLURRY`, `LOW_RESOLUTION`, `LOW_BRIGHTNESS` in `image_flags`. UNKNOWN/UNAVAILABLE ⇒ nothing is suggested (and the ReviewPolicy routes to review). The image is never treated as ground truth: the output is a *proposal for a human*. Predicted values should use the canonical names Samah freezes (the display word for the seller's title language comes from the vocabulary, D-35).
