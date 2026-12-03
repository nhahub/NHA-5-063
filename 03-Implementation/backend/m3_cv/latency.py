"""NFR evidence: warmed single-image inference latency (median / p95)."""
from __future__ import annotations

import argparse
import json
import platform
from pathlib import Path

import torch

from .cv_infer import CVInference, benchmark
from .torch_utils import get_device


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--artifacts", default="artifacts/full_training")
    ap.add_argument("--images", nargs="+", required=True,
                    help="Sample image paths")
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--device", default="auto",
                    choices=["auto", "cpu", "cuda", "directml"])
    a = ap.parse_args(argv)

    if a.n < 20:
        ap.error("--n must be at least 20 for the NFR benchmark.")

    for image_path in a.images:
        if not Path(image_path).is_file():
            ap.error(f"Image not found: {image_path}")

    # Resolve the actual device using the same project helper.
    dev = get_device(a.device)

    # Load the trained model and frozen calibration artifacts.
    cv = CVInference.from_artifacts(
        a.artifacts,
        device=a.device
    )

    # Run warmed inference benchmark.
    warmup = 3
    result = benchmark(
        cv,
        a.images,
        warmup=warmup,
        n=a.n
    )

    device_type = dev.type
    if device_type == "privateuseone":
        device_name = "DirectML"
    elif device_type == "cuda":
        device_name = "CUDA"
    else:
        device_name = "CPU"

    result.update({
        "device": device_name,
        "device_string": str(dev),
        "requested_device": a.device,
        "platform": platform.platform(),
        "processor": platform.processor(),
        "python": platform.python_version(),
        "torch": torch.__version__,
        "backbone": "mobilenet_v3_small",
        "image_count": len(a.images),
        "warmup_runs": warmup,
        "measurement_runs": a.n,
        "model_version": cv.model_version,
    })

    output_path = Path(a.artifacts) / "latency.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)

    print("\n========== LATENCY BENCHMARK ==========")
    print(f"Device:       {device_name} ({dev})")
    print(f"Images:       {len(a.images)}")
    print(f"Warm-up:      {warmup}")
    print(f"Measurements: {a.n}")
    print(f"Median:       {result['median_ms']:.2f} ms")
    print(f"P95:          {result['p95_ms']:.2f} ms")
    print(f"Model:        {cv.model_version}")
    print(f"Saved:        {output_path}")
    print("=======================================")


if __name__ == "__main__":
    main()
