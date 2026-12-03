"""Transfer-learning training (two heads: master_5 type + colour family).

Protocol:
- Trains on TRAIN only.
- Selects the best checkpoint using VALIDATION only.
- Writes VALIDATION logits only.
- Never reads the test split.
"""

from __future__ import annotations

from contextlib import nullcontext
import argparse
import json
import os
import random
import time

import numpy as np
import matplotlib.pyplot as plt

from sklearn.metrics import confusion_matrix
from torch.utils.tensorboard import SummaryWriter

from .config import COLOUR_FAMILIES, MASTER_5, SEED
from .data import assert_disjoint, build_image_index, load_split, sha256_file


# =========================================================
# Reproducibility
# =========================================================

def seed_everything(seed: int):
    import torch

    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


# =========================================================
# Class weights
# =========================================================

def class_weights(idx: np.ndarray, n_classes: int) -> np.ndarray:
    """Inverse-sqrt-frequency weights, normalized to mean 1."""

    cnt = np.bincount(
        idx[idx >= 0],
        minlength=n_classes
    ).astype(float)

    cnt[cnt == 0] = 1.0

    weights = 1.0 / np.sqrt(cnt)

    return weights / weights.mean()


# =========================================================
# Confusion Matrix
# =========================================================

def plot_confusion_matrix(y_true, y_pred, class_names, title):

    cm = confusion_matrix(
        y_true,
        y_pred,
        labels=list(range(len(class_names)))
    )

    row_sums = cm.sum(axis=1, keepdims=True)

    cm_normalized = np.divide(
        cm,
        row_sums,
        out=np.zeros_like(cm, dtype=float),
        where=row_sums != 0
    )

    fig, ax = plt.subplots(figsize=(9, 7))

    im = ax.imshow(
        cm_normalized,
        interpolation="nearest"
    )

    fig.colorbar(im, ax=ax)

    ax.set(
        xticks=np.arange(len(class_names)),
        yticks=np.arange(len(class_names)),
        xticklabels=class_names,
        yticklabels=class_names,
        xlabel="Predicted Label",
        ylabel="True Label",
        title=title
    )

    plt.setp(
        ax.get_xticklabels(),
        rotation=45,
        ha="right"
    )

    fig.tight_layout()

    return fig


# =========================================================
# Visual Prediction Logging
# =========================================================

def log_prediction_images(
    writer,
    model,
    val_df,
    img_size,
    device,
    epoch,
    max_images=8
):
    import torch

    from torch.utils.data import DataLoader
    from torchvision.utils import make_grid

    from .torch_utils import make_dataset, eval_transform

    model.eval()

    # Keep the same validation examples across epochs
    sample = val_df.sample(
        min(max_images, len(val_df)),
        random_state=42
    ).reset_index(drop=True)

    dataset = make_dataset(
        sample,
        eval_transform(img_size)
    )

    loader = DataLoader(
        dataset,
        batch_size=max_images,
        shuffle=False,
        num_workers=0
    )

    images, true_types, true_colours = next(iter(loader))

    with torch.no_grad():

        type_logits, colour_logits = model(
            images.to(device)
        )

        type_probs = torch.softmax(type_logits, dim=1)
        colour_probs = torch.softmax(colour_logits, dim=1)

    pred_types = type_probs.argmax(dim=1).cpu().numpy()
    pred_colours = colour_probs.argmax(dim=1).cpu().numpy()

    type_conf = type_probs.max(dim=1).values.cpu().numpy()
    colour_conf = colour_probs.max(dim=1).values.cpu().numpy()

    true_types = true_types.numpy()
    true_colours = true_colours.numpy()

    # Reverse ImageNet normalization for visualization
    mean = torch.tensor(
        [0.485, 0.456, 0.406]
    ).view(1, 3, 1, 1)

    std = torch.tensor(
        [0.229, 0.224, 0.225]
    ).view(1, 3, 1, 1)

    display_images = (
        images * std + mean
    ).clamp(0, 1)

    grid = make_grid(
        display_images,
        nrow=4,
        padding=4
    )

    writer.add_image(
        "Predictions/Validation_Images",
        grid,
        epoch
    )

    # Prediction report
    report = [
        "| ID | True Type | Predicted Type | Type Confidence | "
        "True Colour | Predicted Colour | Colour Confidence |",
        "|---|---|---|---:|---|---|---:|"
    ]

    for i in range(len(sample)):

        true_type = MASTER_5[int(true_types[i])]
        pred_type = MASTER_5[int(pred_types[i])]

        true_colour = (
            COLOUR_FAMILIES[int(true_colours[i])]
            if true_colours[i] >= 0
            else "NEUTRAL"
        )

        pred_colour = COLOUR_FAMILIES[int(pred_colours[i])]

        report.append(
            f"| {sample.iloc[i]['id']} "
            f"| {true_type} "
            f"| {pred_type} "
            f"| {type_conf[i]:.2%} "
            f"| {true_colour} "
            f"| {pred_colour} "
            f"| {colour_conf[i]:.2%} |"
        )

    writer.add_text(
        "Predictions/Details",
        "\n".join(report),
        epoch
    )


# =========================================================
# Main
# =========================================================

def main(argv=None):

    ap = argparse.ArgumentParser()

    ap.add_argument("--train-csv", required=True)
    ap.add_argument("--val-csv", required=True)
    ap.add_argument("--image-root", required=True)
    ap.add_argument("--quarantine-csv", default=None)

    ap.add_argument("--out", default="artifacts")

    ap.add_argument(
        "--backbone",
        default="mobilenet_v3_small",
        choices=["mobilenet_v3_small", "resnet18"]
    )

    ap.add_argument("--img-size", type=int, default=128)

    # Maximum training epochs
    ap.add_argument("--epochs", type=int, default=8)

    # Early stopping
    ap.add_argument("--patience", type=int, default=4)
    ap.add_argument("--min-delta", type=float, default=0.001)

    # Training settings
    ap.add_argument("--freeze-epochs", type=int, default=2)
    ap.add_argument("--batch-size", type=int, default=8)
    ap.add_argument("--workers", type=int, default=0)

    ap.add_argument("--lr-head", type=float, default=1e-3)
    ap.add_argument("--lr-body", type=float, default=2e-4)

    ap.add_argument("--seed", type=int, default=SEED)

    ap.add_argument(
        "--max-train",
        type=int,
        default=0,
        help="Debug: subsample training rows"
    )

    a = ap.parse_args(argv)

    if a.epochs < 1:
        ap.error("--epochs must be at least 1")

    if a.patience < 1:
        ap.error("--patience must be at least 1")

    if a.min_delta < 0:
        ap.error("--min-delta cannot be negative")

    # -----------------------------------------------------
    # Imports
    # -----------------------------------------------------

    import torch
    import torch.nn as nn

    from torch.utils.data import DataLoader
    from sklearn.metrics import f1_score

    from .torch_utils import (
        build_model,
        get_device,
        make_dataset,
        predict_logits,
        train_transform
    )

    # -----------------------------------------------------
    # Setup
    # -----------------------------------------------------

    os.makedirs(a.out, exist_ok=True)

    seed_everything(a.seed)

    device = get_device()

    print("DEVICE:", device)

    image_index = build_image_index(a.image_root)

    tr = load_split(
        a.train_csv,
        a.image_root,
        a.quarantine_csv,
        index=image_index
    )

    va = load_split(
        a.val_csv,
        a.image_root,
        a.quarantine_csv,
        index=image_index
    )

    assert_disjoint({
        "train": tr,
        "val": va
    })

    if a.max_train:

        tr = tr.sample(
            min(a.max_train, len(tr)),
            random_state=a.seed
        ).reset_index(drop=True)

    print("TRAIN ROWS:", len(tr))
    print("VALIDATION ROWS:", len(va))

    # -----------------------------------------------------
    # Model
    # -----------------------------------------------------

    model = build_model(
        a.backbone,
        pretrained=True
    ).to(device)

    w_type = torch.tensor(
        class_weights(
            tr.type_idx.values,
            len(MASTER_5)
        ),
        dtype=torch.float32,
        device=device
    )

    w_col = torch.tensor(
        class_weights(
            tr.colour_idx.values,
            len(COLOUR_FAMILIES)
        ),
        dtype=torch.float32,
        device=device
    )

    ce_type = nn.CrossEntropyLoss(
        weight=w_type
    )

    ce_col = nn.CrossEntropyLoss(
        weight=w_col,
        ignore_index=-1
    )

    dl = DataLoader(
        make_dataset(
            tr,
            train_transform(a.img_size)
        ),
        batch_size=a.batch_size,
        shuffle=True,
        num_workers=a.workers,
        drop_last=False
    )

    head_params = (
        list(model.type_head.parameters())
        + list(model.colour_head.parameters())
    )

    opt = torch.optim.AdamW(
        [
            {
                "params": head_params,
                "lr": a.lr_head
            },
            {
                "params": model.body.parameters(),
                "lr": a.lr_body
            }
        ],
        weight_decay=1e-4
    )

    sched = torch.optim.lr_scheduler.CosineAnnealingLR(
        opt,
        T_max=max(a.epochs, 1)
    )

    use_amp = device.type == "cuda"

    scaler = (
        torch.amp.GradScaler("cuda")
        if use_amp
        else None
    )

    # -----------------------------------------------------
    # Tracking setup
    # -----------------------------------------------------

    history = []

    best = -1.0
    best_epoch = 0

    best_state = None
    best_logits = None

    best_for_stopping = -1.0
    epochs_without_improvement = 0

    writer = SummaryWriter(
        log_dir=os.path.join(a.out, "tensorboard")
    )

    # -----------------------------------------------------
    # Training
    # -----------------------------------------------------

    try:

        for ep in range(a.epochs):

            frozen = ep < a.freeze_epochs

            for p in model.body.parameters():
                p.requires_grad = not frozen

            model.train()

            if frozen:
                model.body.eval()

            t0 = time.time()

            run = 0.0

            for x, yt, yc in dl:

                x = x.to(device)
                yt = yt.to(device)
                yc = yc.to(device)

                opt.zero_grad(set_to_none=True)

                with (
                    torch.autocast(
                        device_type="cuda",
                        enabled=True
                    )
                    if use_amp
                    else nullcontext()
                ):

                    lt, lc = model(x)

                    loss = (
                        ce_type(lt, yt)
                        + (
                            ce_col(lc, yc)
                            if (yc >= 0).any()
                            else 0.0
                        )
                    )

                if use_amp:

                    scaler.scale(loss).backward()
                    scaler.step(opt)
                    scaler.update()

                else:

                    loss.backward()
                    opt.step()

                run += float(loss)

            # -------------------------------------------------
            # Learning rate scheduler
            # -------------------------------------------------

            sched.step()

            for group_idx, group in enumerate(opt.param_groups):

                group_name = (
                    "head"
                    if group_idx == 0
                    else "backbone"
                )

                writer.add_scalar(
                    f"Learning_Rate/{group_name}",
                    group["lr"],
                    ep + 1
                )

            # -------------------------------------------------
            # Validation
            # -------------------------------------------------

            vt, vc = predict_logits(
                model,
                va,
                a.img_size,
                device=device,
                num_workers=a.workers
            )

            f1t = f1_score(
                va.type_idx,
                vt.argmax(1),
                average="macro",
                labels=list(range(len(MASTER_5))),
                zero_division=0
            )

            m = va.colour_idx.values >= 0

            f1c = f1_score(
                va.colour_idx[m],
                vc[m].argmax(1),
                average="macro",
                labels=list(range(len(COLOUR_FAMILIES))),
                zero_division=0
            )

            score = (f1t + f1c) / 2

            train_loss = run / max(len(dl), 1)

            epoch_time = round(
                time.time() - t0,
                1
            )

            epoch_result = {
                "epoch": ep + 1,
                "frozen_backbone": frozen,
                "train_loss": train_loss,
                "val_macro_f1_type": float(f1t),
                "val_macro_f1_colour": float(f1c),
                "val_average_score": float(score),
                "seconds": epoch_time
            }

            history.append(epoch_result)

            print(epoch_result)

            # -------------------------------------------------
            # TensorBoard scalar logging
            # -------------------------------------------------

            writer.add_scalar(
                "Loss/train",
                train_loss,
                ep + 1
            )

            writer.add_scalar(
                "F1/validation_type",
                f1t,
                ep + 1
            )

            writer.add_scalar(
                "F1/validation_colour",
                f1c,
                ep + 1
            )

            writer.add_scalar(
                "F1/validation_average",
                score,
                ep + 1
            )

            writer.add_scalar(
                "Time/epoch_seconds",
                epoch_time,
                ep + 1
            )

            # -------------------------------------------------
            # Type confusion matrix
            # -------------------------------------------------

            fig_type = plot_confusion_matrix(
                va.type_idx.values,
                vt.argmax(1),
                MASTER_5,
                f"Type Confusion Matrix - Epoch {ep + 1}"
            )

            writer.add_figure(
                "Confusion_Matrix/Type",
                fig_type,
                ep + 1,
                close=True
            )

            # -------------------------------------------------
            # Colour confusion matrix
            # Neutral labels are excluded
            # -------------------------------------------------

            fig_colour = plot_confusion_matrix(
                va.colour_idx.values[m],
                vc[m].argmax(1),
                COLOUR_FAMILIES,
                f"Colour Confusion Matrix - Epoch {ep + 1}"
            )

            writer.add_figure(
                "Confusion_Matrix/Colour",
                fig_colour,
                ep + 1,
                close=True
            )

            # -------------------------------------------------
            # Visual predictions
            # -------------------------------------------------

            log_prediction_images(
                writer=writer,
                model=model,
                val_df=va,
                img_size=a.img_size,
                device=device,
                epoch=ep + 1,
                max_images=8
            )

            # -------------------------------------------------
            # Best checkpoint selection
            # -------------------------------------------------

            if score > best:

                best = score
                best_epoch = ep + 1

                best_state = {
                    k: v.detach().cpu().clone()
                    for k, v in model.state_dict().items()
                }

                best_logits = (vt.copy(), vc.copy())

            # -------------------------------------------------
            # Early stopping
            # -------------------------------------------------

            if score > best_for_stopping + a.min_delta:

                best_for_stopping = score
                epochs_without_improvement = 0

            else:

                epochs_without_improvement += 1

            writer.add_scalar(
                "EarlyStopping/no_improvement_epochs",
                epochs_without_improvement,
                ep + 1
            )

            print(
                f"Early Stopping: "
                f"{epochs_without_improvement}/{a.patience} "
                f"epochs without significant improvement"
            )

            if epochs_without_improvement >= a.patience:

                print(
                    f"Early stopping triggered at epoch {ep + 1}. "
                    f"Best validation score: {best:.4f} "
                    f"(epoch {best_epoch})"
                )

                break

    finally:

        writer.close()

    # -----------------------------------------------------
    # Save artifacts
    # -----------------------------------------------------

    if best_state is None or best_logits is None:

        raise RuntimeError(
            "Training finished without producing a valid checkpoint."
        )

    ckpt = os.path.join(
        a.out,
        "best.pt"
    )

    torch.save(
        {
            "state_dict": best_state,
            "backbone": a.backbone,
            "img_size": a.img_size,
            "master_5": MASTER_5,
            "colour_families": COLOUR_FAMILIES,
            "seed": a.seed,
            "best_epoch": best_epoch,
            "best_val_score": best
        },
        ckpt
    )

    np.savez(
        os.path.join(a.out, "val_logits.npz"),
        type_logits=best_logits[0],
        colour_logits=best_logits[1],
        type_y=va.type_idx.values,
        colour_y=va.colour_idx.values,
        ids=va["id"].values.astype(str)
    )

    with open(
        os.path.join(a.out, "train_history.json"),
        "w"
    ) as f:

        json.dump(
            {
                "args": vars(a),
                "history": history,
                "best_val_score": best,
                "best_epoch": best_epoch,
                "stopped_after_epoch": len(history),
                "weights_sha256": sha256_file(ckpt)
            },
            f,
            indent=2
        )

    print("\nTRAINING COMPLETED")
    print("Best epoch:", best_epoch)
    print("Best validation score:", round(best, 4))
    print("Checkpoint:", ckpt)


if __name__ == "__main__":
    main()
