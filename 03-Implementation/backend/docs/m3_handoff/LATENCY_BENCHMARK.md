# Latency Benchmark

Source: `artifacts/full_training/latency.json` (written by `m3_cv/latency.py`). Values below come from the Member 3 handoff and are
checked against that file by `tools/verify_numbers.py`.

| Item | Value |
|---|---|
| Hardware | Lenovo laptop, Intel Core i7-13620H, 16 GB RAM, Intel integrated graphics, no NVIDIA GPU |
| Backend / device | DirectML, `privateuseone:0` (CPU wheels of torch 2.4.1 / torchvision 0.19.1 + torch-directml 0.2.5.dev240914) |
| Model / version | MobileNetV3-Small, `cv-ebf284f0+thr-ab7d0b5c` |
| Input | one image per call (batch size 1), resized to 128x128 |
| Sample images | 5 |
| Warm-up runs | 3 (excluded) |
| Timed runs | 30 (images cycled) |
| **Median** | **53.78 ms** |
| **P95** | **69.88 ms** |

## Method
`benchmark()` in `cv_infer.py` calls `CVInference.predict` for the warm-up images, then times `n` calls with `time.perf_counter`.
P95 is the value at sorted index `int(0.95 * n)` (index 28 of 30). The timed path is the whole `predict` call: image open/decode,
quality checks, resize/normalise, model forward (the output is copied to CPU, which synchronises the device) and
building `VisualEvidence`. It does **not** include HTTP/API overhead, queueing or process start-up.

## Limitations
- Only five images and 30 timed runs; the P95 rests on a very small tail. No confidence interval.
- Sequential single-process calls; no concurrency, no batching, no sustained-load test.
- DirectML on integrated graphics; results on a server CPU or NVIDIA GPU will differ. Report the CPU-only number separately if the
  deployment has no accelerator (`python -m m3_cv.latency --device cpu ...`).
- **Needs verification:** the `device` field inside `latency.json` (the reference script chose the label from `torch.cuda`, so a
  patched version is required for it to read `privateuseone:0`). Confirm the file says `privateuseone:0`.
- Do not describe the figures as production or SLA numbers.

## Reproduce
```powershell
python -m m3_cv.latency --artifacts artifacts/full_training --images <5 sample image paths> --n 30
```
(`--warmup` exists only in the patched script; otherwise warm-up is the helper default of 3.)
