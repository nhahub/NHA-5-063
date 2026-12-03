"""Torch-side helpers shared by training, evaluation and inference (imports torch lazily)."""
from __future__ import annotations

from typing import List, Optional, Tuple

import numpy as np
from PIL import Image

from .config import COLOUR_FAMILIES, MASTER_5

IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)

def get_device(prefer: str = "auto"):
    import torch

    if prefer == "auto":
        if torch.cuda.is_available():
            return torch.device("cuda")

        try:
            import torch_directml
            return torch_directml.device()
        except (ImportError, RuntimeError):
            return torch.device("cpu")

    if prefer == "directml":
        import torch_directml
        return torch_directml.device()

    return torch.device(prefer)


def build_model(backbone: str = "mobilenet_v3_small", pretrained: bool = True,
                n_type: int = len(MASTER_5), n_colour: int = len(COLOUR_FAMILIES)):
    """Shared backbone + two linear heads (type / colour)."""
    import torch.nn as nn
    from torchvision import models

    if backbone == "mobilenet_v3_small":
        w = models.MobileNet_V3_Small_Weights.DEFAULT if pretrained else None
        m = models.mobilenet_v3_small(weights=w)
        body = nn.Sequential(m.features, m.avgpool, nn.Flatten())
        dim = 576
    elif backbone == "resnet18":
        w = models.ResNet18_Weights.DEFAULT if pretrained else None
        m = models.resnet18(weights=w)
        body = nn.Sequential(m.conv1, m.bn1, m.relu, m.maxpool, m.layer1, m.layer2,
                             m.layer3, m.layer4, m.avgpool, nn.Flatten())
        dim = 512
    else:
        raise ValueError(f"unsupported backbone: {backbone}")

    class TwoHead(nn.Module):
        def __init__(self):
            super().__init__()
            self.body = body
            self.drop = nn.Dropout(0.2)
            self.type_head = nn.Linear(dim, n_type)
            self.colour_head = nn.Linear(dim, n_colour)

        def forward(self, x):
            f = self.drop(self.body(x))
            return self.type_head(f), self.colour_head(f)

    return TwoHead()


def eval_transform(img_size: int):
    from torchvision import transforms as T
    return T.Compose([T.Resize((img_size, img_size)), T.ToTensor(),
                      T.Normalize(IMAGENET_MEAN, IMAGENET_STD)])


def train_transform(img_size: int):
    """No hue / saturation jitter: those would corrupt the colour labels."""
    from torchvision import transforms as T
    return T.Compose([
        T.RandomResizedCrop((img_size, img_size), scale=(0.80, 1.0), ratio=(0.85, 1.15)),
        T.RandomHorizontalFlip(),
        T.ColorJitter(brightness=0.15, contrast=0.15),
        T.ToTensor(), T.Normalize(IMAGENET_MEAN, IMAGENET_STD)])


def make_dataset(df, transform):
    import torch
    from torch.utils.data import Dataset

    class DS(Dataset):
        def __len__(self):
            return len(df)

        def __getitem__(self, i):
            r = df.iloc[i]
            try:
             img = Image.open(r["img"]).convert("RGB")
            except Exception as e:
               raise RuntimeError(
                 f"Failed to load image: {r['img']}"
                      ) from e
            return (transform(img), int(r["type_idx"]), int(r["colour_idx"]))

    return DS()


def predict_logits(model, df, img_size: int, batch_size: int = 16, device=None,
                   num_workers: int = 0) -> Tuple[np.ndarray, np.ndarray]:
    import torch
    from torch.utils.data import DataLoader
    device = device or get_device()
    model = model.to(device).eval()
    dl = DataLoader(make_dataset(df, eval_transform(img_size)), batch_size=batch_size,
                    shuffle=False, num_workers=num_workers)
    tl, cl = [], []
    with torch.no_grad():
        for x, _, _ in dl:
            a, b = model(x.to(device))
            tl.append(a.float().cpu().numpy()); cl.append(b.float().cpu().numpy())
    return np.concatenate(tl), np.concatenate(cl)


def load_model_from_checkpoint(path: str, device=None):
    import torch

    device = device or get_device()

    # Load checkpoint safely on CPU first
    ck = torch.load(
        path,
        map_location="cpu",
        weights_only=True
    )

    # Rebuild model architecture
    model = build_model(ck["backbone"], pretrained=False)

    # Load weights while model is still on CPU
    model.load_state_dict(ck["state_dict"])

    # Move model to the selected device (DirectML / CUDA / CPU)
    model = model.to(device).eval()

    return model, ck