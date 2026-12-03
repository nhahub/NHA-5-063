"""Shared enums for the SmartListing Copilot contract.

CONTRACT STATUS: 1.0.0-draft. Every enum marked PROVISIONAL below is a proposal
from the team plan (v1.2, 16 Nov 2026) and has NOT been confirmed against the FRS.
Changing a member's spelling is a contract change (bump CONTRACT_VERSION + changelog).
"""
from __future__ import annotations

from enum import Enum

CONTRACT_VERSION = "1.0.0-draft"


class AttributeName(str, Enum):
    """The only two MVP attributes. Do NOT add Brand/Gender/Material/Size."""

    PRODUCT_TYPE = "PRODUCT_TYPE"
    COLOR = "COLOR"


class PredictionState(str, Enum):
    """Separates a real prediction from 'no usable prediction'."""

    PREDICTED = "PREDICTED"      # model produced a value (may still be low-confidence)
    UNKNOWN = "UNKNOWN"          # model ran but could not decide (value must be null)
    UNAVAILABLE = "UNAVAILABLE"  # model/provider did not run (value must be null)


class LanguageTag(str, Enum):
    EN = "en"
    AR = "ar"
    MIXED = "mixed"
    UNKNOWN = "unknown"


class SourceField(str, Enum):
    TITLE = "title"
    DESCRIPTION = "description"


class MismatchStatus(str, Enum):
    """PROVISIONAL names (FRS wording pending)."""

    MATCH = "MATCH"
    MISMATCH = "MISMATCH"
    MISSING = "MISSING"            # seller text makes no claim -> NOT proof of match
    UNDETERMINED = "UNDETERMINED"  # image side unknown / low-confidence / provider failure


class Severity(str, Enum):
    """PROVISIONAL names (FRS wording pending). Ordering: NONE < MINOR < MAJOR < CRITICAL.
    UNKNOWN = severity could not be determined (never treated as NONE)."""

    NONE = "NONE"
    MINOR = "MINOR"
    MAJOR = "MAJOR"
    CRITICAL = "CRITICAL"
    UNKNOWN = "UNKNOWN"


SEVERITY_ORDER = {Severity.NONE: 0, Severity.MINOR: 1, Severity.MAJOR: 2, Severity.CRITICAL: 3}


class InconsistencyLevel(str, Enum):
    """PROVISIONAL. Count-based, no calibrated thresholds."""

    NONE = "NONE"
    SINGLE_ATTRIBUTE = "SINGLE_ATTRIBUTE"
    MULTI_ATTRIBUTE = "MULTI_ATTRIBUTE"
    UNDETERMINED = "UNDETERMINED"


class ReviewState(str, Enum):
    """PROVISIONAL queue states (plan v1.2 s.15). Exact FRS spelling pending."""

    READY = "READY"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    HIGH_PRIORITY = "HIGH_PRIORITY"


class ProcessingMode(str, Enum):
    STUB = "STUB"  # demo/stub output - NOT trained/evaluated model output
    REAL = "REAL"


class SuggestionStatus(str, Enum):
    """A suggestion is PROPOSED until a SellerDecision exists. Only the decision
    handler may move it; nothing is ever auto-published."""

    PROPOSED = "PROPOSED"
    ACCEPTED = "ACCEPTED"
    EDITED = "EDITED"
    IGNORED = "IGNORED"


class DecisionChoice(str, Enum):
    ACCEPT = "ACCEPT"
    EDIT = "EDIT"
    IGNORE = "IGNORE"


class ReasonCode(str, Enum):
    """RECOMMENDED reason codes (PROVISIONAL). Schemas accept any UPPER_SNAKE string so
    M1 can extend; new codes must be added here + changelog."""

    TYPE_MATCH = "TYPE_MATCH"
    TYPE_CONFLICT = "TYPE_CONFLICT"
    COLOR_MATCH = "COLOR_MATCH"
    COLOR_CONFLICT = "COLOR_CONFLICT"
    TEXT_CLAIM_ABSENT = "TEXT_CLAIM_ABSENT"
    TEXT_CLAIM_UNCERTAIN = "TEXT_CLAIM_UNCERTAIN"  # Day 6 ambiguity/unmapped extraction
    UNSUPPORTED_CATEGORY = "UNSUPPORTED_CATEGORY"  # FR-015; outside usable canonical scope
    IMAGE_SCOPE_DISAGREEMENT = "IMAGE_SCOPE_DISAGREEMENT"  # visual scope readers disagree; not proof of unsupported class
    IMAGE_PREDICTION_UNKNOWN = "IMAGE_PREDICTION_UNKNOWN"
    LOW_CONFIDENCE = "LOW_CONFIDENCE"
    PROVIDER_FAILURE = "PROVIDER_FAILURE"


class ImageFlag(str, Enum):
    """RECOMMENDED image/evidence flags (PROVISIONAL); schema accepts any UPPER_SNAKE."""

    LOW_RESOLUTION = "LOW_RESOLUTION"
    BLURRY = "BLURRY"
    LOW_BRIGHTNESS = "LOW_BRIGHTNESS"
    LOW_CONFIDENCE_TYPE = "LOW_CONFIDENCE_TYPE"
    LOW_CONFIDENCE_COLOR = "LOW_CONFIDENCE_COLOR"
    STUB_NO_FIXTURE = "STUB_NO_FIXTURE"


class ErrorCode(str, Enum):
    """Stable API error codes (Day 2). Additive; never rename without a contract change."""

    INVALID_IMAGE = "INVALID_IMAGE"
    IMAGE_TOO_LARGE = "IMAGE_TOO_LARGE"
    UNSUPPORTED_IMAGE_MEDIA_TYPE = "UNSUPPORTED_IMAGE_MEDIA_TYPE"
    IMAGE_STORAGE_UNAVAILABLE = "IMAGE_STORAGE_UNAVAILABLE"
    INVALID_LISTING_INPUT = "INVALID_LISTING_INPUT"
    INVALID_SELLER_DECISION = "INVALID_SELLER_DECISION"
    INVALID_QUEUE_FILTER = "INVALID_QUEUE_FILTER"
    VALIDATION_ERROR = "VALIDATION_ERROR"                      # fallback for other routes
    CV_PROVIDER_UNAVAILABLE = "CV_PROVIDER_UNAVAILABLE"
    NLP_PROVIDER_UNAVAILABLE = "NLP_PROVIDER_UNAVAILABLE"
    MISMATCH_PROVIDER_UNAVAILABLE = "MISMATCH_PROVIDER_UNAVAILABLE"
    CV_PROVIDER_TIMEOUT = "CV_PROVIDER_TIMEOUT"
    NLP_PROVIDER_TIMEOUT = "NLP_PROVIDER_TIMEOUT"
    MISMATCH_PROVIDER_TIMEOUT = "MISMATCH_PROVIDER_TIMEOUT"
    PROVIDER_OUTPUT_INVALID = "PROVIDER_OUTPUT_INVALID"
    LISTING_NOT_FOUND = "LISTING_NOT_FOUND"
    SUGGESTION_NOT_FOUND = "SUGGESTION_NOT_FOUND"
    SUGGESTION_ALREADY_DECIDED = "SUGGESTION_ALREADY_DECIDED"
    SUGGESTION_GENERATION_FAILED = "SUGGESTION_GENERATION_FAILED"   # non-fatal, reported in suggestion_issues
    PERSISTENCE_NOT_IMPLEMENTED = "PERSISTENCE_NOT_IMPLEMENTED"
    STORAGE_UNAVAILABLE = "STORAGE_UNAVAILABLE"
    HTTP_ERROR = "HTTP_ERROR"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class RuleCategory(str, Enum):
    """How firmly a routing rule is established (reported with every policy decision)."""

    M4_APPROVED = "M4_APPROVED"  # recorded M4 baseline; not supervisor signoff
    APPROVED_INVARIANT = "APPROVED_INVARIANT"  # safety rule that must hold under any policy
    PROVISIONAL = "PROVISIONAL"                # interim default, replaceable
    UNRESOLVED = "UNRESOLVED"                  # open question (Q-01, Q-02, ...) handled by a temporary default


class SuggestionKind(str, Enum):
    """What `SuggestedFix.proposed_text` is. Derived from the template (no schema change).
    REPLACEMENT = a proposed replacement TITLE (original title with ONE verified span replaced).
    REVIEW_NOTE = a human-readable review note, NOT text to publish."""

    REPLACEMENT = "REPLACEMENT"
    REVIEW_NOTE = "REVIEW_NOTE"


class SkipCode(str, Enum):
    """Why the engine produced no (or only a review-note) suggestion. Observations, not HTTP errors."""

    CV_EVIDENCE_UNAVAILABLE = "CV_EVIDENCE_UNAVAILABLE"
    NLP_EVIDENCE_UNAVAILABLE = "NLP_EVIDENCE_UNAVAILABLE"
    LOW_CONFIDENCE = "LOW_CONFIDENCE"
    CONFIDENCE_UNAVAILABLE = "CONFIDENCE_UNAVAILABLE"
    IMAGE_QUALITY_BLOCKS = "IMAGE_QUALITY_BLOCKS"
    MISSING_CLAIM_OBSERVED = "MISSING_CLAIM_OBSERVED"
    FINDING_NOT_ACTIONABLE = "FINDING_NOT_ACTIONABLE"      # MATCH / UNDETERMINED
    UNSUPPORTED_ATTRIBUTE = "UNSUPPORTED_ATTRIBUTE"
    UNSAFE_SOURCE_SPAN = "UNSAFE_SOURCE_SPAN"              # fell back to a review note
    AMBIGUOUS_SOURCE_SPANS = "AMBIGUOUS_SOURCE_SPANS"      # fell back to a review note
    NO_SOURCE_SPAN = "NO_SOURCE_SPAN"                      # fell back to a review note
    NO_DISPLAY_VOCABULARY = "NO_DISPLAY_VOCABULARY"        # fell back to a review note
    REPLACEMENT_POLICY_DISABLED = "REPLACEMENT_POLICY_DISABLED"   # e.g. product-type replacement off by default
    EVIDENCE_INCONSISTENT = "EVIDENCE_INCONSISTENT"
    LISTING_ID_MISMATCH = "LISTING_ID_MISMATCH"
    PROPOSED_TEXT_INVALID = "PROPOSED_TEXT_INVALID"
    SUGGESTIONS_DISABLED = "SUGGESTIONS_DISABLED"
    SUGGESTION_POLICY_OPEN = "SUGGESTION_POLICY_OPEN"      # missing-attribute suggestions disabled (business rule open)
