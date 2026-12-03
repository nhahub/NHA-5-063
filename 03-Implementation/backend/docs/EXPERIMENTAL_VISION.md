# Experimental vision upgrade (Phase 1)

This cumulative patch preserves all frozen CNN weights, thresholds, canonical mappings, NLP, decision semantics and M4 policy. It does not claim a production accuracy improvement.

## Windows setup
After applying this cumulative patch, verify with `py -3.11 verify_bundle.py` at project root. In the existing backend virtual environment, opt in:

```powershell
$env:SMARTLISTING_EXPERIMENTAL_VISION = '1'
.\.venv\Scripts\python.exe scripts\start_real.py
```

TTA uses the original and horizontal mirror, averaging the existing temperature-scaled color distributions. It runs on a color abstention with no additional primary quality flags, or on an otherwise clean color prediction below the configured mismatch comparison threshold, and displays experimental top-three scores. The existing foreground and cosmetic ROI hints remain active. The primary model and its confidence are unchanged. A different seller title cannot alter these visual diagnostics.

Optional CLIP setup (stop backend first; requires internet and approximately 0.6 GB model download plus dependency storage):

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-clip-experimental.txt
.\.venv\Scripts\python.exe scripts\download_experimental_clip.py
$env:SMARTLISTING_CLIP_DIR = "$PWD\local_models\clip"
$env:SMARTLISTING_EXPERIMENTAL_VISION = '1'
.\.venv\Scripts\python.exe scripts\start_real.py
```

The CLIP reader uses local safetensors, lazy cached CPU loading and the original M3 color prompts to match the existing baseline as closely as possible. Download is explicit, not performed by the server. Missing optional weights or dependency failures preserve the primary response; the UI reports unavailable. Live CLIP could not be tested in the creation environment (no Hugging Face connectivity or installed transformers); mocked tests do not constitute real model validation. To roll back experimental inference, remove SMARTLISTING_EXPERIMENTAL_VISION or set it to 0 and restart backend.

## Evaluation
Run `python scripts/evaluate_saved_ensemble.py` from backend using its existing environment. Report: `evidence/experimental_vision/validation_ablation.json`. The historical M3 CNN and CLIP predictions are aligned by unique product ID and color label for 6,467 validation rows; 6,406 have supported color labels. Results exclude unknown and multi labels, omit quality flags and are measured against catalog labels, not manual visual gold. Equal-weight fusion is offline only, not deployed as a decision rule. At the same 0.60 cutoff it raises raw top-1 accuracy slightly but reduces coverage and increases ECE. Agreement-based rescue also lowers selective accuracy at all examined thresholds. No new test-split evaluation or tuning was done.

Evidence: 56 targeted backend tests; 27 frontend logic/API client tests; four real CNN API assessments (two catalog images, two titles each) verify advisory TTA and unchanged review decisions. No full regression or full TTA validation completed. No new model training. Grad-CAM, learned/calibrated fusion, bulk assessment, analytics, quality score and final QA remain separate future phases; no automatic rescue is approved.

## Launcher and threshold-gap correction
The release launcher now preserves only the two explicit experimental opt-in variables while continuing to reset other SMARTLISTING settings. Startup prints whether advisory vision is enabled. The adapter receives the same color comparison threshold as the mismatch engine (0.70 in the release launcher), so clean predictions in the 0.60–0.70 gap receive TTA/CLIP diagnostics without changing primary scores or routing. Primary quality flags still prevent experimental processing.
Targeted regression: 22 passed, including mocked CLIP agreement, boundary tests, launcher configuration, and real CNN integration. Two additional real CNN API requests using a crop from the flip-flop screenshot returned identical visual evidence for Black and Blue titles: primary Black 0.6579, TTA Black 0.7079, both NEEDS_REVIEW. The screenshot crop is not the original upload. Local CLIP weights were unavailable in this environment, so live CLIP remains unverified. No full regression or new performance claim.


## Timeout isolation update
Primary CV is validated under its original 10-second provider deadline. Optional diagnostics run afterward: TTA has a 2-second wait, CLIP 4 seconds, and a 7-second aggregate advisory wait. Each reader accepts only one active task; timed-out Python threads cannot be forcibly stopped, so later requests skip a busy reader. CLIP is preloaded and warmed best-effort outside startup, with local-only weights. No thresholds, model weights or routing policy changed. Optional failures retain primary evidence. Actual CLIP performance on Windows and under CPU contention is not verified; full regression is pending. See targeted tests and smoke evidence (real CNN/TTA, simulated slow CLIP).
