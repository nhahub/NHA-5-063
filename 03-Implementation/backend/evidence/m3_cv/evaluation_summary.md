# Evaluation summary (M3 - CV)

- Run: `2026-11-29T22:45:05+00:00` | git `unknown` | model `cv-ebf284f0` | thresholds `thr-ab7d0b5c`
- Test rows (type): 6460 | colour rows: 6410 (neutral excluded: 50)

## Type (master_5)
- Closed-set accuracy 0.9872, **macro-F1 0.8319**
- Frozen tau=0.300: coverage 1.000, selective accuracy 0.9871517027863778, strict accuracy 0.9872

## Colour (13 families)
- Closed-set accuracy 0.7212, **macro-F1 0.6661**
- Frozen tau=0.600: coverage 0.705, selective accuracy 0.8440955329500222, strict accuracy 0.5955

Per-class results and confusion matrices: see `metrics.json` and the PNG files.
UNDETERMINED predictions are never counted as correct. Synthetic fixtures are NOT part of this report.

## CLIP zero-shot vs transfer learning (matched ids)
- n matched: 6460 | type macro-F1: TL 0.8319 vs CLIP 0.7392
- colour macro-F1: TL 0.6661 vs CLIP 0.5697
