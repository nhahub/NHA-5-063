"""STUB NLP + mismatch providers. NOT real NLP and NOT a classifier: fixtures by listing_id and a
literal case-insensitive string comparison. Real rules (M1) replace these."""
from __future__ import annotations

import re

from ..enums import AttributeName as A, LanguageTag, MismatchStatus as S, ProcessingMode, Severity
from ..schemas import (ListingInput, MismatchFinding, MismatchReport, ProviderMeta, SourceSpan,
                       TextClaims, VisualEvidence)
from ..enums import PredictionState
from .interfaces import ProviderError

META = ProviderMeta(provider_name="mock_nlp", mode=ProcessingMode.STUB, is_stub=True,
                    note="STUB: deterministic fixture, not an NLP model")
MM_META = ProviderMeta(provider_name="mock_mismatch", mode=ProcessingMode.STUB, is_stub=True,
                       note="STUB: literal string comparison, not the real M1 rules")

# listing_id -> (claimed_type, claimed_color, [(attribute, text, start, end)])
FIXTURES: dict[str, tuple] = {
    "DEMO-LST-001": ("dress", "blue", [(A.PRODUCT_TYPE, "Dress"), (A.COLOR, "Blue")]),
    "DEMO-LST-002": ("dress", "red", [(A.PRODUCT_TYPE, "Dress"), (A.COLOR, "Red")]),
    "DEMO-LST-003": ("sneakers", "blue", [(A.PRODUCT_TYPE, "Sneakers"), (A.COLOR, "Blue")]),
    "DEMO-LST-004": ("dress", None, [(A.PRODUCT_TYPE, "Dress")]),
    "DEMO-LST-005": ("dress", "blue", [(A.PRODUCT_TYPE, "Dress"), (A.COLOR, "Blue")]),
    "DEMO-LST-006": ("sneakers", "red", [(A.PRODUCT_TYPE, "Sneakers"), (A.COLOR, "Red")]),
    "DEMO-LST-007": ("dress", "blue", [(A.PRODUCT_TYPE, "Dress"), (A.COLOR, "Blue")]),
    "DEMO-LST-008": ("dress", "blue", [(A.PRODUCT_TYPE, "Dress"), (A.COLOR, "Blue")]),
    "DEMO-LST-009": ("dress", "blue", [(A.PRODUCT_TYPE, "Dress"), (A.COLOR, "Blue")]),
    "DEMO-LST-010": (None, "blue", [(A.COLOR, "Blue")]),
    "DEMO-AR-001": ("dress", "blue", [(A.PRODUCT_TYPE, "فستان"), (A.COLOR, "أزرق")]),
    "DEMO-UNSUPPORTED-TYPE": ("dress", "blue", [(A.PRODUCT_TYPE, "Dress"), (A.COLOR, "Blue")]),
    "DEMO-LST-011": ("dress", "red", [(A.PRODUCT_TYPE, "Dress"), (A.COLOR, "Red")]),        # multiple occurrences of the colour
    "DEMO-LST-012": ("shirt", "black", [(A.PRODUCT_TYPE, "Shirt"), (A.COLOR, "Black")]),     # type mismatch (Example B)
    "DEMO-LST-013": ("t-shirt", None, [(A.PRODUCT_TYPE, "T-Shirt")]),                         # missing colour (Example C)
    "DEMO-LST-014": ("dress", "red", [(A.PRODUCT_TYPE, "Dress"), (A.COLOR, "Red")]),         # low-confidence colour, no flag (Example D)
    "DEMO-AR-002": ("dress", "red", [(A.PRODUCT_TYPE, "فستان"), (A.COLOR, "أحمر")]),
    "DEMO-UNI-001": ("dress", "red", [(A.PRODUCT_TYPE, "Dress"), (A.COLOR, "Red")]),
    "DEMO-SLOW-CV": ("dress", "blue", [(A.PRODUCT_TYPE, "Dress"), (A.COLOR, "Blue")]),
}
LANGUAGE = {"DEMO-AR-001": LanguageTag.AR, "DEMO-AR-002": LanguageTag.AR}
ALL_OCCURRENCES = {"DEMO-LST-011"}   # fixture returns a span for EVERY occurrence in the title


class MockNLPProvider:
    meta = META

    def extract(self, listing_input: ListingInput) -> TextClaims:
        lid = listing_input.listing_id
        if lid == "DEMO-FAIL-NLP":
            raise ProviderError("simulated NLP failure")                     # scenario G
        if lid == "DEMO-MALFORMED-NLP":                                      # scenario H (not an object)
            return {"claimed_type": 42}  # type: ignore[return-value]
        if lid not in FIXTURES:
            return TextClaims(listing_id=lid, language_tag=LanguageTag.UNKNOWN,
                              extraction_flags=["STUB_NO_FIXTURE"], provider_meta=META)
        t, c, aliases = FIXTURES[lid]
        return TextClaims(listing_id=lid, claimed_type=t, claimed_color=c, language_tag=LANGUAGE.get(lid, LanguageTag.EN),
                          source_spans=self._spans(listing_input.seller_title, aliases, lid in ALL_OCCURRENCES),
                          provider_meta=META)

    @staticmethod
    def _spans(title: str, aliases, every: bool) -> list[SourceSpan]:
        """Fixture helper only (NOT real NLP): locate the fixture's alias in the ACTUAL title so offsets always refer to the
        original title (code-point indexes). Alias not in the title -> no span (never invented)."""
        out = []
        for attr, alias in aliases:
            ms = list(re.finditer(re.escape(alias), title, re.IGNORECASE))
            for m in (ms if every else ms[:1]):
                out.append(SourceSpan(attribute=attr, text=title[m.start():m.end()], start=m.start(), end=m.end()))
        return out


class StubMismatchProvider:
    """Interim demo comparator. MISMATCH severity MAJOR is a placeholder, NOT calibrated."""

    meta = MM_META
    RULE_VERSION = "STUB-RULES-0"

    def compare(self, visual_evidence: VisualEvidence, text_claims: TextClaims) -> MismatchReport:
        if visual_evidence.listing_id == "DEMO-FAIL-MISMATCH":
            raise ProviderError("simulated mismatch failure")
        if visual_evidence.listing_id != text_claims.listing_id:
            raise ProviderError("listing_id mismatch between visual evidence and text claims")
        flags = set(visual_evidence.image_flags)
        findings = [
            self._one(A.PRODUCT_TYPE, visual_evidence.type_state, visual_evidence.predicted_type,
                      visual_evidence.type_confidence, "LOW_CONFIDENCE_TYPE" in flags, text_claims.claimed_type,
                      "TYPE_MATCH", "TYPE_CONFLICT"),
            self._one(A.COLOR, visual_evidence.color_state, visual_evidence.predicted_color,
                      visual_evidence.color_confidence, "LOW_CONFIDENCE_COLOR" in flags, text_claims.claimed_color,
                      "COLOR_MATCH", "COLOR_CONFLICT"),
        ]
        return MismatchReport(listing_id=visual_evidence.listing_id, attributes=findings,
                              rule_version=self.RULE_VERSION, provider_meta=MM_META)

    @staticmethod
    def _one(name, state, img, conf, low, txt, ok_code, bad_code) -> MismatchFinding:
        if state != PredictionState.PREDICTED:
            return MismatchFinding(name=name, status=S.UNDETERMINED, reason_code="IMAGE_PREDICTION_UNKNOWN",
                                   severity=Severity.UNKNOWN, text_value=txt)
        if low:
            return MismatchFinding(name=name, status=S.UNDETERMINED, reason_code="LOW_CONFIDENCE",
                                   severity=Severity.UNKNOWN, confidence=conf, image_value=img, text_value=txt)
        if txt is None:
            return MismatchFinding(name=name, status=S.MISSING, reason_code="TEXT_CLAIM_ABSENT",
                                   severity=Severity.NONE, confidence=conf, image_value=img)
        if img.strip().lower() == txt.strip().lower():
            return MismatchFinding(name=name, status=S.MATCH, reason_code=ok_code, severity=Severity.NONE,
                                   confidence=conf, image_value=img, text_value=txt)
        return MismatchFinding(name=name, status=S.MISMATCH, reason_code=bad_code, severity=Severity.MAJOR,
                               confidence=conf, image_value=img, text_value=txt)
