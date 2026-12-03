"""CV adapter TEMPLATE for Member 3. Runs as-is and conforms to the contract, but returns UNAVAILABLE evidence (safe
default: every listing goes to NEEDS_REVIEW) until you call your model in `_infer`.
Register:  create_app(cv=MyCVAdapter())   |   Check:  python scripts/check_provider.py cv examples.adapters.cv_adapter_example:MyCVAdapter
"""
from app.enums import PredictionState, ProcessingMode
from app.providers.interfaces import ProviderError
from app.schemas import ListingInput, ProviderMeta, VisualEvidence


class MyCVAdapter:
    meta = ProviderMeta(provider_name="my_cv", mode=ProcessingMode.REAL, is_stub=False, note="template adapter")
    available = True                                  # set False if weights failed to load -> API reports UNAVAILABLE

    def __init__(self) -> None:
        self.model_version = "cv-template-0"          # load weights ONCE here (never per request)

    def _infer(self, image_ref: str) -> dict | None:
        """Return {'type': str|None, 'color': str|None, 'type_conf': float|None, 'color_conf': float|None, 'flags': [..]}
        or None if the model produced nothing. image_ref is an OPAQUE reference: resolve it safely (no '..', no arbitrary paths)."""
        return None

    def predict(self, listing_input: ListingInput) -> VisualEvidence:
        try:
            r = self._infer(listing_input.image_path_or_upload_ref)
        except Exception as e:  # noqa: BLE001
            raise ProviderError("inference failed") from e   # message is never shown to clients
        if r is None:
            return VisualEvidence(listing_id=listing_input.listing_id, type_state=PredictionState.UNAVAILABLE,
                                  color_state=PredictionState.UNAVAILABLE, model_version=self.model_version,
                                  image_flags=[], provider_meta=self.meta)
        return VisualEvidence(listing_id=listing_input.listing_id, predicted_type=r["type"], predicted_color=r["color"],
                              type_confidence=r.get("type_conf"), color_confidence=r.get("color_conf"),
                              image_flags=r.get("flags", []), model_version=self.model_version, provider_meta=self.meta)
