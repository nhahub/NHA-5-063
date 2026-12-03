"""The SEVEN shared Pydantic v2 schemas (contract 1.0.0-draft).

Owner: Member 4. Producers own payload correctness:
  ListingInput(M5/API) VisualEvidence(M3) TextClaims(M1) MismatchReport(M1)
  ListingAssessment(M4) SuggestedFix(M4) SellerDecision(M4 -> M2 persists)

PROVISIONAL (FRS not confirmed): enum spellings in enums.py, seller_description policy,
all length bounds, reason-code / flag vocabularies, severity-vs-status rules below.
"""
from __future__ import annotations

import re
from typing import Annotated, Optional

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator

from .enums import (
    AttributeName, DecisionChoice, InconsistencyLevel, LanguageTag, MismatchStatus,
    PredictionState, ProcessingMode, ReviewState, Severity, SourceField, SuggestionStatus,
)

# ---- reusable constrained types -------------------------------------------------------
IdStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64,
                                         pattern=r"^[A-Za-z0-9][A-Za-z0-9._:\-]*$")]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
Code = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Z][A-Z0-9_]{1,63}$")]
Confidence = Annotated[float, Field(ge=0.0, le=1.0, allow_inf_nan=False)]
TitleStr = Annotated[str, StringConstraints(min_length=1, max_length=300)]
DescStr = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]  # PROVISIONAL bound
TextStr = Annotated[str, StringConstraints(min_length=1, max_length=300)]


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid", use_enum_values=False, populate_by_name=True)


class ProviderMeta(_Base):
    """Identifies which provider produced a payload. is_stub=True => demo output, never a
    trained/evaluated model prediction."""

    provider_name: Label
    mode: ProcessingMode
    is_stub: bool
    note: Optional[Annotated[str, StringConstraints(max_length=300)]] = None

    @model_validator(mode="after")
    def _consistent(self):
        if self.is_stub != (self.mode == ProcessingMode.STUB):
            raise ValueError("is_stub must be True exactly when mode == STUB")
        return self


class SourceSpan(_Base):
    attribute: AttributeName
    text: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    start: int = Field(ge=0)
    end: int = Field(ge=1)
    source_field: SourceField = SourceField.TITLE

    @model_validator(mode="after")
    def _order(self):
        if self.end <= self.start:
            raise ValueError("end must be greater than start")
        return self


class MismatchFinding(_Base):
    name: AttributeName
    status: MismatchStatus
    reason_code: Code
    severity: Severity
    confidence: Optional[Confidence] = None
    image_value: Optional[Label] = None
    text_value: Optional[Label] = None

    @model_validator(mode="after")
    def _rules(self):  # PROVISIONAL status/severity coupling
        s = self.status
        if s == MismatchStatus.MATCH:
            if self.severity != Severity.NONE:
                raise ValueError("MATCH requires severity NONE")
            if not (self.image_value and self.text_value):
                raise ValueError("MATCH requires image_value and text_value")
        elif s == MismatchStatus.MISMATCH:
            if self.severity in (Severity.NONE, Severity.UNKNOWN):
                raise ValueError("MISMATCH requires a concrete non-NONE severity")
            if not (self.image_value and self.text_value):
                raise ValueError("MISMATCH requires image_value and text_value")
        elif s == MismatchStatus.MISSING:
            if self.text_value is not None:
                raise ValueError("MISSING means the seller text has no claim: text_value must be null")
            if self.severity != Severity.NONE:
                raise ValueError("MISSING requires severity NONE (absent claim is not a mismatch)")
        elif s == MismatchStatus.UNDETERMINED:
            if self.severity != Severity.UNKNOWN:
                raise ValueError("UNDETERMINED requires severity UNKNOWN")
        return self


# ---- Schema 1 ---------------------------------------------------------------------------
class ListingInput(_Base):
    """Seller submission. Demo references remain opaque; REAL mode requires a verified local upload reference. seller_description is OPTIONAL **provisionally** (FRS confirmation pending)."""

    listing_id: IdStr
    product_id: IdStr
    image_path_or_upload_ref: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=512)]
    seller_title: TitleStr
    seller_description: Optional[DescStr] = None  # PROVISIONAL: optional vs required is OPEN
    seller_category: Optional[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]] = None

    @model_validator(mode="after")
    def _safe_ref(self):
        if not self.seller_title.strip():
            raise ValueError("seller_title must not be blank")
        ref = self.image_path_or_upload_ref
        if any(ord(c) < 32 for c in ref):
            raise ValueError("image reference contains control characters")
        parts = re.split(r"[\\/]", ref)
        if ".." in parts:
            raise ValueError("image reference must not contain '..' segments")
        if ref.startswith(("/", "\\", "~")) or re.match(r"^[A-Za-z]:", ref):
            raise ValueError("absolute filesystem paths are not accepted; use a relative or upload reference")
        return self


# ---- Schema 2 ---------------------------------------------------------------------------
class VisualEvidence(_Base):
    """Produced by M3. Category/color vocab is free text (final five categories not frozen).
    PROVISIONAL: state fields, flag vocabulary, clip_type semantics."""

    listing_id: IdStr
    predicted_type: Optional[Label] = None
    predicted_color: Optional[Label] = None
    type_state: Optional[PredictionState] = None   # inferred from value if omitted
    color_state: Optional[PredictionState] = None
    type_confidence: Optional[Confidence] = None
    color_confidence: Optional[Confidence] = None
    clip_type: Optional[Label] = None
    image_flags: list[Code] = Field(default_factory=list)
    model_version: Label
    provider_meta: Optional[ProviderMeta] = None

    @model_validator(mode="after")
    def _states(self):
        for attr in ("type", "color"):
            value = getattr(self, f"predicted_{attr}")
            state = getattr(self, f"{attr}_state")
            conf = getattr(self, f"{attr}_confidence")
            if state is None:
                state = PredictionState.PREDICTED if value is not None else PredictionState.UNKNOWN
                setattr(self, f"{attr}_state", state)
            if state == PredictionState.PREDICTED and value is None:
                raise ValueError(f"{attr}_state PREDICTED requires predicted_{attr}")
            if state != PredictionState.PREDICTED and (value is not None or conf is not None):
                raise ValueError(f"{attr}_state {state.value} requires null predicted_{attr} and {attr}_confidence")
        return self


# ---- Schema 3 ---------------------------------------------------------------------------
class TextClaims(_Base):
    """Produced by M1 (EN/AR). A missing claim is null - never invented. A span may only
    exist for an attribute that has a claim."""

    listing_id: IdStr
    claimed_type: Optional[Label] = None
    claimed_color: Optional[Label] = None
    source_spans: list[SourceSpan] = Field(default_factory=list)
    language_tag: LanguageTag = LanguageTag.UNKNOWN
    extraction_flags: list[Code] = Field(default_factory=list)
    provider_meta: Optional[ProviderMeta] = None

    @model_validator(mode="after")
    def _spans(self):
        claimed = {AttributeName.PRODUCT_TYPE: self.claimed_type, AttributeName.COLOR: self.claimed_color}
        for sp in self.source_spans:
            if claimed[sp.attribute] is None:
                raise ValueError(f"source span for {sp.attribute.value} but no claim was extracted")
        return self


# ---- Schema 4 ---------------------------------------------------------------------------
class MismatchReport(_Base):
    """Produced by M1 (deterministic rules). One finding per attribute, no duplicates."""

    listing_id: IdStr
    attributes: list[MismatchFinding] = Field(min_length=1)
    rule_version: Label
    provider_meta: Optional[ProviderMeta] = None

    @model_validator(mode="after")
    def _unique(self):
        names = [a.name for a in self.attributes]
        if len(names) != len(set(names)):
            raise ValueError("duplicate attribute findings")
        return self


# ---- Schema 5 ---------------------------------------------------------------------------
class ListingAssessment(_Base):
    """M4. OPEN: Q-01 (lone MAJOR routing), Q-02 (mixed severity priority). Routing comes from
    config.ReviewPolicy (interim, PROPOSED, not approved). Hard safety invariant enforced here:
    a failed/uncertain/mismatching assessment can never be READY."""

    listing_id: IdStr
    mismatch_report: MismatchReport
    overall_severity: Severity
    inconsistency_level: InconsistencyLevel
    review_state: ReviewState
    evidence_flags: list[Code] = Field(default_factory=list)
    assessed_at: AwareDatetime
    mode: ProcessingMode

    @model_validator(mode="after")
    def _safety(self):
        if self.mismatch_report.listing_id != self.listing_id:
            raise ValueError("mismatch_report.listing_id must equal listing_id")
        if self.review_state == ReviewState.READY:
            statuses = {a.status for a in self.mismatch_report.attributes}
            if MismatchStatus.MISMATCH in statuses or MismatchStatus.UNDETERMINED in statuses:
                raise ValueError("READY not allowed with MISMATCH/UNDETERMINED findings")
            if self.overall_severity not in (Severity.NONE,):
                raise ValueError("READY requires overall_severity NONE")
            if any(f.endswith("PROVIDER_FAILURE") or f.endswith("CONTRACT_VIOLATION") for f in self.evidence_flags):
                raise ValueError("READY not allowed when a provider failed")
            if "IMAGE_SELLER_CATEGORY_CONFLICT" in self.evidence_flags:
                raise ValueError("READY not allowed when seller category disagrees with image evidence")
        return self


# ---- Schema 6 ---------------------------------------------------------------------------
class SuggestedFix(_Base):
    """Controlled, template-based suggestion. field = which attribute is being corrected
    (supported fields only). original_text is preserved verbatim. Never auto-published."""

    suggestion_id: IdStr
    listing_id: IdStr
    field: AttributeName
    original_text: TextStr
    proposed_text: TextStr
    reason_code: Code
    template_id: IdStr
    status: SuggestionStatus = SuggestionStatus.PROPOSED

    @model_validator(mode="after")
    def _differs(self):
        if not self.original_text.strip() or not self.proposed_text.strip():
            raise ValueError("suggestion texts must not be blank")
        if self.original_text.strip() == self.proposed_text.strip():
            raise ValueError("proposed_text must differ from original_text")
        return self


# ---- Schema 7 ---------------------------------------------------------------------------
class SellerDecision(_Base):
    """Human decision. EDIT requires edited_text; ACCEPT/IGNORE must not carry it."""

    decision_id: IdStr
    listing_id: IdStr
    suggestion_id: IdStr
    choice: DecisionChoice
    edited_text: Optional[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]] = None
    decided_at: AwareDatetime

    @model_validator(mode="after")
    def _edit_rules(self):
        if self.choice == DecisionChoice.EDIT and not self.edited_text:
            raise ValueError("EDIT requires edited_text")
        if self.choice != DecisionChoice.EDIT and self.edited_text is not None:
            raise ValueError("edited_text is only allowed with EDIT")
        return self


SEVEN_SCHEMAS = {
    "ListingInput": ListingInput, "VisualEvidence": VisualEvidence, "TextClaims": TextClaims,
    "MismatchReport": MismatchReport, "ListingAssessment": ListingAssessment,
    "SuggestedFix": SuggestedFix, "SellerDecision": SellerDecision,
}
