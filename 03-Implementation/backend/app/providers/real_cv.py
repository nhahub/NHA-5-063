"""Production adapter for Member 3's frozen MobileNetV3-Small CV model.

The model is loaded once at provider construction. ListingInput.image_path_or_upload_ref
must be a content-addressed upload reference validated inside SMARTLISTING_IMAGE_UPLOAD_ROOT.
"""
from __future__ import annotations

import os
import json
from pathlib import Path
from typing import Any

from ..enums import PredictionState, ProcessingMode
from ..schemas import ListingInput, ProviderMeta, VisualEvidence
from .interfaces import ProviderError
from ..services.image_store import ImageStore, ImageInputError
from ..services.dark_product_quality import refine_dark_flag
from ..services.cosmetic_color_hint import cosmetic_hint, PREFIX
from ..services.experimental_vision import diagnostics, eligible, warm_clip
from ..services.hybrid_color_hint import hybrid_hint, tentative_flag, PREFIX as HYBRID_PREFIX

META = ProviderMeta(
    provider_name="m3_mobilenet_v3_small",
    mode=ProcessingMode.REAL,
    is_stub=False,
    note="Member 3 MobileNetV3-Small dual-head model; frozen weights and validation thresholds; runtime dark-product recheck v1",
)

TYPE_LABELS = {"accessories", "apparel", "footwear", "personal care", "other"}
COLOR_LABELS = {
    "black", "white", "grey_silver", "blue", "brown", "beige_nude", "red",
    "pink", "purple", "green", "yellow", "orange", "gold",
}

# Normalize M3 quality flags to the existing M4 canonical names.
_FLAG_ALIASES = {
    "LOW_RESOLUTION": {"IMAGE_LOW_RESOLUTION"},
    "BLURRY": {"IMAGE_BLUR"},
    "TOO_DARK": {"IMAGE_LOW_BRIGHTNESS"},
    "TOO_BRIGHT": {"IMAGE_TOO_BRIGHT"},
    "LOW_CONFIDENCE_TYPE": {"LOW_CONFIDENCE_TYPE"},
    "LOW_CONFIDENCE_COLOR": {"LOW_CONFIDENCE_COLOR"},
    "IMAGE_UNREADABLE": {"IMAGE_UNREADABLE"},
    "COLOR_CROSSCHECK_DISAGREES": {"COLOR_CROSSCHECK_DISAGREES"},
}


class M3CVProvider:
    """Adapts M3 CVInference to the shared M4 CVProvider contract.

    Args:
        artifacts_dir: directory containing best.pt, thresholds.json and quality_config.json.
        image_root: validated ImageStore root (SMARTLISTING_IMAGE_UPLOAD_ROOT or data/uploads).
        device: "auto", "cpu", "cuda" or "directml".
        inference: optional injected inference object, intended for deterministic tests.
    """

    meta = META

    def __init__(
        self,
        artifacts_dir: str | os.PathLike | None = None,
        image_root: str | os.PathLike | None = None,
        device: str = "cpu",
        inference: Any | None = None,
        comparison_color_threshold: float = .70,
    ) -> None:
        backend_root = Path(__file__).resolve().parents[2]
        self.artifacts_dir = Path(
            artifacts_dir or os.getenv("SMARTLISTING_CV_ARTIFACTS", backend_root / "cv_artifacts")
        ).resolve()
        self.image_root = Path(
            image_root or os.getenv("SMARTLISTING_IMAGE_UPLOAD_ROOT", "data/uploads")
        ).resolve()

        required = ("best.pt", "thresholds.json", "quality_config.json")
        missing = [name for name in required if not (self.artifacts_dir / name).is_file()]
        if missing and inference is None:
            raise RuntimeError(
                "M3 CV artifacts are incomplete: " + ", ".join(missing)
                + f" (expected under {self.artifacts_dir})"
            )

        if inference is None:
            try:
                from m3_cv.cv_infer import CVInference
                from m3_cv.config import MASTER_5, COLOUR_FAMILIES
                from .canonical import CanonicalMapping
                import torch
                with (self.artifacts_dir / "thresholds.json").open(encoding="utf-8") as f:
                    thresholds = json.load(f)
                if (list(CanonicalMapping().class_order) != MASTER_5
                        or thresholds.get("labels") != {"type": MASTER_5, "colour": COLOUR_FAMILIES}
                        or set(COLOUR_FAMILIES) != COLOR_LABELS):
                    raise ValueError("Frozen class order mismatch")
                if device == "cpu":
                    torch.set_num_threads(min(4, torch.get_num_threads()))
                inference = CVInference.from_artifacts(str(self.artifacts_dir), device=device)
            except Exception as exc:  # fail closed; never silently substitute MockCV
                raise RuntimeError("M3 CV model failed to load; real_app must not fall back to MockCV") from exc

        self.inference = inference
        self.comparison_color_threshold = comparison_color_threshold
        self.model_version = str(getattr(inference, "model_version", "m3-cv-unversioned"))
        self.available = True
        if os.getenv("SMARTLISTING_EXPERIMENTAL_VISION") == "1":
            warm_clip()

    def _resolve_image_ref(self, ref: str) -> Path:
        try:
            return ImageStore(self.image_root).resolve(ref)
        except ImageInputError as exc:
            raise ProviderError("Invalid validated image reference") from exc

    @staticmethod
    def _prediction(value: Any, confidence: Any, allowed: set[str]):
        if value is None or str(value).upper() == "UNDETERMINED" or confidence is None:
            return None, PredictionState.UNKNOWN, None
        label = str(value)
        if label not in allowed:
            raise ProviderError("M3 returned a label outside the frozen class vocabulary")
        try:
            conf = float(confidence)
        except (TypeError, ValueError) as exc:
            raise ProviderError("M3 returned a non-numeric confidence") from exc
        if not 0.0 <= conf <= 1.0:
            raise ProviderError("M3 returned a confidence outside [0, 1]")
        return label, PredictionState.PREDICTED, conf

    @staticmethod
    def _flags(values: Any) -> list[str]:
        flags: set[str] = set()
        for value in values or []:
            name = str(value).upper()
            flags.update(_FLAG_ALIASES.get(name, {name}))
        return sorted(flags)

    def predict(self, listing_input: ListingInput) -> VisualEvidence:
        image_path = self._resolve_image_ref(listing_input.image_path_or_upload_ref)
        try:
            # Bound M3's aspect-preserving blur resize for pathological uploads.
            from PIL import Image
            with Image.open(image_path) as probe:
                width, height = probe.size
            if max(width, height) > 32 * min(width, height):
                return VisualEvidence(listing_id=listing_input.listing_id, model_version=self.model_version,
                    type_state=PredictionState.UNKNOWN, color_state=PredictionState.UNKNOWN,
                    image_flags=["IMAGE_LOW_RESOLUTION"], provider_meta=self.meta)
            raw = self.inference.predict(str(image_path), listing_id=listing_input.listing_id)
        except ProviderError:
            raise
        except Exception as exc:  # the orchestrator converts this into a provider failure
            raise ProviderError("M3 inference failed") from exc

        if not isinstance(raw, dict):
            raise ProviderError("M3 inference returned a non-object result")
        if raw.get("listing_id") != listing_input.listing_id:
            raise ProviderError("M3 inference returned a different listing_id")

        predicted_type, type_state, type_conf = self._prediction(
            raw.get("predicted_type"), raw.get("type_confidence"), TYPE_LABELS
        )
        predicted_color, color_state, color_conf = self._prediction(
            raw.get("predicted_color"), raw.get("color_confidence"), COLOR_LABELS
        )
        flags = refine_dark_flag(image_path, self._flags(raw.get("image_flags")), predicted_color, color_conf)
        hint = cosmetic_hint(image_path, raw)
        if hint:
            flags = sorted(set(flags) | {PREFIX + hint.upper()})
        tentative = tentative_flag(raw)
        if tentative:
            flags = sorted(set(flags) | {tentative})
        general_hint = hybrid_hint(image_path, raw)
        if general_hint:
            flags = sorted(set(flags) | {HYBRID_PREFIX + general_hint.upper()})
        if os.getenv("SMARTLISTING_EXPERIMENTAL_VISION") == "1" and eligible(raw, self.comparison_color_threshold):
            flags = sorted(set(flags) | {"IMAGE_EXPERIMENTAL_ELIGIBLE"})
        return VisualEvidence(
            listing_id=listing_input.listing_id,
            predicted_type=predicted_type,
            predicted_color=predicted_color,
            type_state=type_state,
            color_state=color_state,
            type_confidence=type_conf,
            color_confidence=color_conf,
            clip_type=raw.get("clip_type"),
            image_flags=flags,
            model_version=self.model_version,
            provider_meta=self.meta,
        )

    def advisory(self, listing_input: ListingInput, visual: VisualEvidence) -> list[str]:
        """Optional evidence only, invoked after primary provider validation."""
        if "IMAGE_EXPERIMENTAL_ELIGIBLE" not in visual.image_flags:
            return []
        raw = dict(predicted_type=visual.predicted_type,
                   predicted_color=visual.predicted_color or "UNDETERMINED",
                   color_confidence=visual.color_confidence,
                   image_flags=[] if visual.predicted_color else ["LOW_CONFIDENCE_COLOR"],
                   extras={"raw_color": visual.predicted_color})
        if not visual.predicted_color:
            for flag in visual.image_flags:
                if flag.startswith("IMAGE_TENTATIVE_COLOR_"):
                    raw["extras"]["raw_color"] = flag.removeprefix("IMAGE_TENTATIVE_COLOR_").rsplit("_", 1)[0].lower()
        return diagnostics(self.inference, self._resolve_image_ref(listing_input.image_path_or_upload_ref),
                           raw, self.comparison_color_threshold)
