"""HTTP envelope models (NOT among the seven shared schemas)."""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field

from .config import STUB_BANNER
from .enums import CONTRACT_VERSION, ProcessingMode, DecisionChoice, SuggestionStatus
from .schemas import (ListingAssessment, ListingInput, SellerDecision, SuggestedFix, TextClaims, VisualEvidence,
                      MismatchReport)


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid")


class StorageInfo(_M):
    kind: str
    durable: bool


class ImageUploadResponse(_M):
    image_path_or_upload_ref: str
    sha256: str
    format: str
    width: int
    height: int
    mean_luminance: float
    edge_variance: float
    image_flags: list[str]
    quality_threshold_status: str


class DecisionResponse(_M):
    decision_id: str
    listing_id: str
    suggestion_id: str
    choice: DecisionChoice
    suggestion_status: SuggestionStatus
    persisted: bool
    published: bool
    replay: bool


class DecisionHistoryResponse(_M):
    listing_id: str
    decisions: list[SellerDecision]
    effective_status: dict[str, SuggestionStatus]
    storage: StorageInfo


class ProviderStatus(_M):
    name: str
    mode: ProcessingMode
    is_stub: bool
    available: bool


class HealthResponse(_M):
    status: str = "ok"
    service: str = "smartlisting-copilot-backend"
    contract_version: str = CONTRACT_VERSION
    contract_status: str = "DRAFT (not frozen / not approved)"
    mode: ProcessingMode
    banner: str = STUB_BANNER
    providers: dict[str, ProviderStatus]
    storage: StorageInfo
    application_status: str = "ok"
    provider_readiness: dict[str, str] = Field(description="STUB_READY | UNAVAILABLE | REAL_REGISTERED_NOT_PROBED")
    real_integrations: dict[str, str] = Field(description="NOT_INTEGRATED while a stub provider/store is in use")
    checks_performed: list[str] = Field(description="What /health actually verified")
    not_checked: list[str] = Field(description="Deliberately NOT verified (no real DB/model health is claimed)")


class StepInfo(_M):
    name: str
    status: str = Field(description="OK | FAILED | SKIPPED")
    duration_ms: Optional[float] = Field(None, description="Measured with the server timer; CV and NLP overlap; null if not run. Zero may indicate an uninstrumented step.")
    error_code: Optional[str] = None


class ExecutionInfo(_M):
    request_id: str
    contract_version: str = CONTRACT_VERSION
    mode: ProcessingMode
    duration_ms: float = Field(description="Orchestrator wall-clock duration in milliseconds, not a sum of steps or full HTTP latency; excludes image resolution and database persistence. CV and NLP run concurrently.")
    steps: list[StepInfo]


class ProviderRunStatus(_M):
    status: str = Field(description="OK | FAILED | NOT_RUN")
    mode: ProcessingMode
    is_stub: bool
    error_code: Optional[str] = None


class RuleInfo(_M):
    rule_id: str
    category: str = Field(description="APPROVED_INVARIANT | M4_APPROVED | PROVISIONAL | UNRESOLVED")
    effect: str


class PolicyInfo(_M):
    policy_id: str
    policy_status: str = Field(description="M4_APPROVED = recorded M4 baseline, not supervisor signoff; PROPOSED = interim")
    rules_applied: list[RuleInfo]


class SuggestionViewInfo(_M):
    suggestion_id: str
    field: str
    kind: str = Field(description="REPLACEMENT = proposed title; REVIEW_NOTE = note for a human, NOT text to publish; UNKNOWN = unregistered template")
    template_id: str
    template_version: Optional[str] = None
    reason_code: str
    status: str = Field(description="Immutable proposal status; use the decision history endpoint for effective seller status")
    requires_seller_decision: bool = True
    explanation: str


class SkippedInfo(_M):
    field: str
    code: str
    detail: str


class SuggestionConfigInfo(_M):
    config_id: str
    status: str = Field(description="PROPOSED = provisional, not approved")
    min_confidence: float = Field(description="PLACEHOLDER threshold, not calibrated/approved")
    allow_type_replacement: bool
    suggest_missing_attribute: bool
    blocking_image_flags: list[str]


class IssueInfo(_M):
    provider: str
    code: str
    message: str


class AssessResponse(_M):
    mode: ProcessingMode
    banner: str = STUB_BANNER
    contract_version: str = CONTRACT_VERSION
    review_policy_status: str = Field(description="M4_APPROVED = recorded M4 baseline, not supervisor signoff; PROPOSED = interim")
    listing_id: str
    evidence_flags: list[str]
    execution: ExecutionInfo
    provider_status: dict[str, ProviderRunStatus]
    policy: PolicyInfo
    visual_evidence: Optional[VisualEvidence]
    text_claims: Optional[TextClaims]
    mismatch_report: MismatchReport
    assessment: ListingAssessment
    suggested_fixes: list[SuggestedFix]
    provider_issues: list[IssueInfo] = Field(default_factory=list, description="Non-empty => listing routed to review")
    suggestion_views: list[SuggestionViewInfo] = Field(default_factory=list, description="One entry per suggested_fixes item (same order)")
    suggestion_skipped: list[SkippedInfo] = Field(default_factory=list, description="Why a suggestion was not (or only as a note) produced; not persisted")
    suggestion_issues: list[IssueInfo] = Field(default_factory=list, description="NON-FATAL suggestion-engine problems; the assessment is unaffected")
    suggestion_policy: Optional[SuggestionConfigInfo] = None
    storage: StorageInfo


class ListingResponse(_M):
    mode: ProcessingMode
    banner: str = STUB_BANNER
    listing: ListingInput
    assessment: Optional[ListingAssessment]
    suggested_fixes: list[SuggestedFix]
    suggestion_views: list[SuggestionViewInfo] = Field(default_factory=list)
    storage: StorageInfo


class ReassessmentRequest(_M):
    decision_id: str = Field(min_length=1, max_length=64)


class QueueResponse(_M):
    mode: ProcessingMode
    banner: str = STUB_BANNER
    queue_status: str = "STUB_NON_DURABLE_DEMO"
    note: str = "Demonstration view over the in-memory stub store; not the final persistent review queue."
    review_policy_status: str
    state_filter: Optional[str] = None
    total: int = Field(description="Items in THIS page (Day-3 meaning kept)")
    total_matching: int = Field(0, description="All items matching the filter (within the scan bound)")
    limit: int = 50
    offset: int = 0
    sort: str = "priority"
    has_more: bool = False
    scan_truncated: bool = Field(False, description="True if the bounded preview scan stopped early")
    items: list[ListingResponse]
    resolutions: dict[str, Any] = Field(default_factory=dict)
    storage: StorageInfo


class ErrorDetail(_M):
    code: str
    message: str
    details: Optional[list[dict[str, Any]]] = None
    planned_for: Optional[str] = None
    request_id: Optional[str] = None


class ErrorResponse(_M):
    error: ErrorDetail


DecisionRequest = SellerDecision  # POST body for /listings/{id}/decisions
