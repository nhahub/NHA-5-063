# Verification Status

Run: 2026-11-30T21:11:43 | artifacts: `/mnt/data/smartlisting_audit_work/m3/member3/project_Depi/m3_cv/artifacts/full_training`

**PASS 45 | FAIL 0 | MISSING 0**

FAIL = the documents quote a different number than the artifact holds: fix the document (never the artifact).
MISSING = file or key not found; inspect by hand (a locally modified script may use another schema).

| Check | File | Documented | Artifact | Result |
|---|---|---|---|---|
| test type rows | `evidence/metrics.json` | 6460 | 6460 | PASS |
| test type accuracy | `evidence/metrics.json` | 0.9872 | 0.9871517027863778 | PASS |
| test type macro-F1 | `evidence/metrics.json` | 0.8319 | 0.831857242826507 | PASS |
| test type threshold | `evidence/metrics.json` | 0.3 | 0.3 | PASS |
| test type coverage | `evidence/metrics.json` | 1.0 | 1.0 | PASS |
| test type selective accuracy | `evidence/metrics.json` | 0.9871517 | 0.9871517027863778 | PASS |
| test type strict accuracy | `evidence/metrics.json` | 0.9872 | 0.9871517027863778 | PASS |
| test colour rows | `evidence/metrics.json` | 6410 | 6410 | PASS |
| test colour neutral excluded | `evidence/metrics.json` | 50 | 50 | PASS |
| test colour accuracy | `evidence/metrics.json` | 0.7212 | 0.721216848673947 | PASS |
| test colour macro-F1 | `evidence/metrics.json` | 0.6661 | 0.6661244197488454 | PASS |
| test colour threshold | `evidence/metrics.json` | 0.6 | 0.6 | PASS |
| test colour coverage | `evidence/metrics.json` | 0.705 | 0.7054602184087363 | PASS |
| test colour selective accuracy | `evidence/metrics.json` | 0.8440955 | 0.8440955329500222 | PASS |
| test colour strict accuracy | `evidence/metrics.json` | 0.5955 | 0.5954758190327613 | PASS |
| CLIP vs TL matched ids | `evidence/metrics.json` | 6460 | 6460 | PASS |
| test type macro-F1 (TL, clip table) | `evidence/metrics.json` | 0.8319 | 0.831857242826507 | PASS |
| test type macro-F1 (CLIP) | `evidence/metrics.json` | 0.7392 | 0.7391539442289379 | PASS |
| test colour macro-F1 (TL, clip table) | `evidence/metrics.json` | 0.6661 | 0.6661244197488454 | PASS |
| test colour macro-F1 (CLIP) | `evidence/metrics.json` | 0.5697 | 0.5697328805949471 | PASS |
| thresholds version | `thresholds.json` | thr-ab7d0b5c | thr-ab7d0b5c | PASS |
| type temperature | `thresholds.json` | 0.96 | 0.9602437713409532 | PASS |
| type ECE before | `thresholds.json` | 0.0053 | 0.005300748365747912 | PASS |
| type ECE after | `thresholds.json` | 0.0042 | 0.004245776900261483 | PASS |
| type threshold | `thresholds.json` | 0.3 | 0.3 | PASS |
| type val coverage | `thresholds.json` | 1.0 | 1.0 | PASS |
| colour temperature | `thresholds.json` | 1.147 | 1.146886793368521 | PASS |
| colour ECE before | `thresholds.json` | 0.0462 | 0.04623779780811493 | PASS |
| colour ECE after | `thresholds.json` | 0.0192 | 0.01916858260794576 | PASS |
| colour threshold | `thresholds.json` | 0.6 | 0.6 | PASS |
| colour val coverage | `thresholds.json` | 0.714 | 0.7138620043709023 | PASS |
| colour val selective accuracy | `thresholds.json` | 0.8511 | 0.8510824404111087 | PASS |
| thresholds fitted on | `thresholds.json` | validation only | validation only | PASS |
| latency median ms | `latency.json` | 53.78 | 53.77705005230382 | PASS |
| latency p95 ms | `latency.json` | 69.88 | 69.87940007820725 | PASS |
| latency timed runs | `latency.json` | 30 | 30 | PASS |
| latency device label | `latency.json` | DirectML | DirectML | PASS |
| latency device string | `latency.json` | privateuseone:0 | privateuseone:0 | PASS |
| best validation average F1 | `train_history.json` | 0.7591382 | 0.7591381507936812 | PASS |
| run_config model version | `evidence/run_config.json` | cv-ebf284f0 | cv-ebf284f0 | PASS |
| run_config thresholds version | `evidence/run_config.json` | thr-ab7d0b5c | thr-ab7d0b5c | PASS |
| blur threshold | `quality_config.json` | 32.9670372 | 32.967037200927734 | PASS |
| min side px | `quality_config.json` | 60 | 60 | PASS |
| weights hash: thresholds.json == train_history.json | `both` | ebf284f008c3 | ebf284f008c3 | PASS |
| weights hash starts with ebf284f0 | `thresholds.json` | ebf284f0 | ebf284f0 | PASS |
