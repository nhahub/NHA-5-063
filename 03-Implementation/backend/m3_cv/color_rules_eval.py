"""Measure the rule-based dominant-colour verifier on VALIDATION (never test) and report it honestly."""
from __future__ import annotations

import argparse
import json

from PIL import Image

from .config import COLOUR_FAMILIES
from .data import build_image_index, load_split
from .color import dominant_color_family
from .metrics import classification_summary


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--val-csv", required=True)
    ap.add_argument("--image-root", required=True)
    ap.add_argument("--out", default="artifacts/color_rules_val.json")
    ap.add_argument("--max-n", type=int, default=2000)
    a = ap.parse_args(argv)
    df = load_split(a.val_csv, a.image_root, index=build_image_index(a.image_root))
    df = df[df.colour_idx >= 0].sample(min(a.max_n, int((df.colour_idx >= 0).sum())), random_state=42)
    pred = []
    for p in df["img"]:
        fam, _ = dominant_color_family(Image.open(p))
        pred.append(COLOUR_FAMILIES.index(fam))
    s = classification_summary(df.colour_idx.values, pred, COLOUR_FAMILIES)
    json.dump(s, open(a.out, "w"), indent=2)
    print(f"rule-based colour verifier on val sample (n={s['n']}): accuracy {s['accuracy']:.3f}, macro-F1 {s['macro_f1']:.3f}")


if __name__ == "__main__":
    main()
