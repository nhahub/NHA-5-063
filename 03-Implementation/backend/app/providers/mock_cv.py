"""STUB CV provider. Returns fixture data keyed by listing_id. NOT a model."""
from __future__ import annotations

from ..enums import ProcessingMode
from ..schemas import ListingInput, ProviderMeta, VisualEvidence
from .interfaces import ProviderError

META = ProviderMeta(provider_name="mock_cv", mode=ProcessingMode.STUB, is_stub=True,
                    note="STUB: deterministic fixture, not a trained CV model")
VERSION = "STUB-CV-0"

# (type, color, type_conf, color_conf, flags) -- synthetic demo values only
FIXTURES: dict[str, tuple] = {
    "DEMO-LST-001": ("dress", "blue", 0.91, 0.88, []),
    "DEMO-LST-002": ("dress", "blue", 0.93, 0.90, []),
    "DEMO-LST-003": ("dress", "blue", 0.92, 0.89, []),
    "DEMO-LST-004": ("dress", "blue", 0.90, 0.87, []),
    "DEMO-LST-005": ("dress", "blue", 0.31, 0.28, ["LOW_CONFIDENCE_TYPE", "LOW_CONFIDENCE_COLOR", "BLURRY"]),
    "DEMO-LST-006": ("dress", "blue", 0.92, 0.90, []),                      # L: multiple mismatches (text: sneakers/red)
    "DEMO-LST-007": ("dress", "blue", 0.91, 0.88, []),                      # M: description present, unused by MVP
    "DEMO-LST-008": (None, "blue", None, 0.87, []),                         # G: unknown product type
    "DEMO-LST-009": ("dress", "blue", 0.90, 0.86, ["BLURRY"]),              # H: confident values but blurry image
    "DEMO-LST-010": ("dress", "blue", 0.91, 0.89, []),                      # E: missing product-type claim
    "DEMO-AR-001": ("dress", "blue", 0.92, 0.90, []),                       # N: Arabic title
    "DEMO-LST-011": ("dress", "blue", 0.91, 0.90, []),
    "DEMO-LST-012": ("jacket", "black", 0.90, 0.92, []),                    # Example B
    "DEMO-LST-013": ("t-shirt", "white", 0.92, 0.91, []),                   # Example C
    "DEMO-LST-014": ("dress", "blue", 0.90, 0.38, []),                      # Example D (low colour confidence, NO flag)
    "DEMO-AR-002": ("dress", "blue", 0.91, 0.90, []),
    "DEMO-UNI-001": ("dress", "blue", 0.91, 0.90, []),
    "DEMO-SLOW-CV": ("dress", "blue", 0.90, 0.88, []),
    "DEMO-UNSUPPORTED-TYPE": ("spaceship", "blue", 0.95, 0.90, []),         # category outside a configured supported set
}


class MockCVProvider:
    meta = META

    def predict(self, listing_input: ListingInput) -> VisualEvidence:
        lid = listing_input.listing_id
        if lid == "DEMO-SLOW-CV":                                             # timeout scenario (sleeps 0.3 s)
            import time; time.sleep(0.3)
        if lid == "DEMO-FAIL-CV":
            raise ProviderError("simulated CV failure")                      # scenario F
        if lid == "DEMO-BAD-ID-CV":                                          # scenario H (id mismatch)
            return VisualEvidence(listing_id="SOME-OTHER-LISTING", model_version=VERSION, provider_meta=META)
        if lid == "DEMO-MALFORMED-CV":                                       # scenario H (invalid values)
            return VisualEvidence.model_construct(listing_id=lid, predicted_type="dress", type_confidence=7.5,
                                                  model_version=VERSION, image_flags=[])
        if lid == "DEMO-UNKNOWN-CV":                                         # explicit UNKNOWN / UNAVAILABLE
            return VisualEvidence(listing_id=lid, type_state="UNKNOWN", color_state="UNAVAILABLE",
                                  image_flags=["LOW_RESOLUTION"], model_version=VERSION, provider_meta=META)
        if lid not in FIXTURES:
            return VisualEvidence(listing_id=lid, image_flags=["STUB_NO_FIXTURE"], model_version=VERSION,
                                  provider_meta=META)
        t, c, tc, cc, flags = FIXTURES[lid]
        return VisualEvidence(listing_id=lid, predicted_type=t, predicted_color=c, type_confidence=tc,
                              color_confidence=cc, clip_type=None, image_flags=flags,
                              model_version=VERSION, provider_meta=META)
