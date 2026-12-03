"""Bundled sample listings for walkthroughs.

The images are catalog photos shipped with the backend repository. The titles are written to
exercise different paths (a color claim that disagrees with the photo, a type claim that
disagrees, and a title that should agree). The UI never promises an outcome: the service decides.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets" / "samples"


@dataclass(frozen=True)
class Sample:
    file: str
    title: str
    description: str
    category: str  # canonical category value

    @property
    def path(self) -> Path:
        return ASSETS / self.file


SAMPLES: tuple[Sample, ...] = (
    Sample(
        "21954.jpg",
        "Fossil Women White Handbag",
        "Spacious everyday handbag with a zip closure and two inner pockets.",
        "accessories",
    ),
    Sample(
        "3821.jpg",
        "Crocs Men Red Flip Flops",
        "Lightweight flip flops with a cushioned footbed, suitable for daily wear.",
        "footwear",
    ),
    Sample(
        "21954.jpg",
        "Fossil Women Black Handbag",
        "Spacious everyday handbag with a zip closure and two inner pockets.",
        "accessories",
    ),
    Sample(
        "3821.jpg",
        "Men Blue Casual Shirt",
        "Breathable cotton shirt with a relaxed fit, suitable for daily wear.",
        "footwear",  # keep scope aligned with the image; title intentionally conflicts
    ),
)
