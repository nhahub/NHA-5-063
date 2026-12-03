"""Provider contracts. Real modules replace mocks by implementing these Protocols only.
Pydantic schemas and API schemas do NOT change when a provider is swapped."""
from __future__ import annotations

from typing import Protocol, runtime_checkable

from ..schemas import ListingInput, MismatchReport, ProviderMeta, TextClaims, VisualEvidence


class ProviderError(Exception):
    """Raise for expected provider failures. The orchestrator converts it to NEEDS_REVIEW."""


@runtime_checkable
class CVProvider(Protocol):          # owner: Member 3
    meta: ProviderMeta
    def predict(self, listing_input: ListingInput) -> VisualEvidence: ...


@runtime_checkable
class NLPProvider(Protocol):         # owner: Member 1
    meta: ProviderMeta
    def extract(self, listing_input: ListingInput) -> TextClaims: ...


@runtime_checkable
class MismatchProvider(Protocol):    # owner: Member 1
    meta: ProviderMeta
    def compare(self, visual_evidence: VisualEvidence, text_claims: TextClaims) -> MismatchReport: ...
