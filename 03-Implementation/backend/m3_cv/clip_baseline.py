"""CLIP zero-shot baseline (type = master_5, colour = 13 families). No training involved.

    python -m m3_cv.clip_baseline --csv val.csv --image-root IMAGES --out artifacts/clip_val.npz

Run it on val and test with the SAME fixed prompts (config.CLIP_*). Prompts must not be tuned
on the test split.
"""
from __future__ import annotations

import argparse

import numpy as np

from .config import (CLIP_COLOUR_PROMPT, CLIP_COLOUR_WORDS, CLIP_TYPE_PROMPTS, COLOUR_FAMILIES,
                     MASTER_5)
from .data import build_image_index, load_split


def run_clip(df, model_name: str = "openai/clip-vit-base-patch32", batch_size: int = 64, device=None):
    import torch
    from PIL import Image
    from transformers import CLIPModel, CLIPProcessor

    if device is None:
      from .torch_utils import get_device
      device = get_device("auto")
    
    model = CLIPModel.from_pretrained(
     model_name,
     use_safetensors=True
     ).to("cpu").eval()

    proc = CLIPProcessor.from_pretrained(model_name)

    def text_emb(prompts):
        with torch.no_grad():
            t = proc(
                text=prompts,
                return_tensors="pt",
                padding=True
            )
            e = model.get_text_features(**t)

        return torch.nn.functional.normalize(e.float(), dim=-1)
    # prompt ensembling: mean embedding over prompts of each class
    type_e = torch.stack([
        text_emb(CLIP_TYPE_PROMPTS[c]).mean(0)
        for c in MASTER_5
    ])
    type_e = torch.nn.functional.normalize(type_e, dim=-1)

    col_e = text_emb([
        CLIP_COLOUR_PROMPT.format(CLIP_COLOUR_WORDS[c])
        for c in COLOUR_FAMILIES
    ])

    scale = model.logit_scale.exp().item()

    # Move model and text embeddings to the selected device
    model = model.to(device).eval()
    type_e = type_e.to(device=device, dtype=torch.float32)
    col_e = col_e.to(device=device, dtype=torch.float32)
    
    col_e = col_e.to(device)
    tp, cp = [], []
    paths = df["img"].tolist()
    for i in range(0, len(paths), batch_size):
        imgs = []
        for p in paths[i:i + batch_size]:
            try:
             imgs.append(Image.open(p).convert("RGB"))
            except Exception as e:
             raise RuntimeError(
             f"Failed to load CLIP input image: {p}"
            ) from e
        with torch.no_grad():
            inp = proc(images=imgs, return_tensors="pt").to(device)
            f = torch.nn.functional.normalize(model.get_image_features(**inp), dim=-1)
            tp.append(torch.softmax(scale * f @ type_e.T, -1).cpu().numpy())
            cp.append(torch.softmax(scale * f @ col_e.T, -1).cpu().numpy())
    return np.concatenate(tp), np.concatenate(cp)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--image-root", required=True)
    ap.add_argument("--quarantine-csv", default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="openai/clip-vit-base-patch32")
    ap.add_argument("--batch-size", type=int, default=64)
    a = ap.parse_args(argv)
    df = load_split(a.csv, a.image_root, a.quarantine_csv, index=build_image_index(a.image_root))
    tp, cp = run_clip(df, a.model, a.batch_size)
    np.savez(a.out, type_probs=tp, colour_probs=cp, type_y=df.type_idx.values,
             colour_y=df.colour_idx.values, ids=df["id"].values.astype(str), model=a.model)
    print("saved", a.out, "| zero-shot type acc:", float((tp.argmax(1) == df.type_idx.values).mean()))


if __name__ == "__main__":
    main()
