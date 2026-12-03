"""Explicit one-time download, not performed at API startup."""
import argparse
from pathlib import Path
from transformers import CLIPModel, CLIPProcessor
p=argparse.ArgumentParser(); p.add_argument('--out',default='local_models/clip'); args=p.parse_args()
name='openai/clip-vit-base-patch32'
model=CLIPModel.from_pretrained(name,use_safetensors=True)
processor=CLIPProcessor.from_pretrained(name)
out=Path(args.out); model.save_pretrained(out,safe_serialization=True); processor.save_pretrained(out)
print('Saved CLIP:',out.resolve())
