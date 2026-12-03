"""Review routing profiles; historical STUB profiles remain provisional.

The REAL release launcher selects M4_APPROVED, matching the recorded M4 baseline
(review/M4_HANDOFF_APPROVAL.md and pre_frontend_decision_bundle.json). This is
not a final supervisor/independent signoff. Historical examples retain the
INTERIM / FRS_CANDIDATE profiles and their original PROPOSED status.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import os
from typing import Iterable, Optional

from .enums import (CONTRACT_VERSION, AttributeName, SEVERITY_ORDER, InconsistencyLevel, MismatchStatus, ReviewState, RuleCategory,
                    Severity)

STUB_BANNER = "STUB / DEMO MODE - output is deterministic fixture data, NOT from trained or evaluated models."
IMAGE_QUALITY_FLAGS = frozenset({"IMAGE_BLUR", "BLUR", "IMAGE_BLURRY", "IMAGE_LOW_RESOLUTION", "IMAGE_LOW_BRIGHTNESS", "BLURRY", "LOW_RESOLUTION", "LOW_BRIGHTNESS", "IMAGE_TOO_BRIGHT", "IMAGE_UNREADABLE"})  # PROVISIONAL list
_ORDER = {ReviewState.READY: 0, ReviewState.NEEDS_REVIEW: 1, ReviewState.HIGH_PRIORITY: 2}


@dataclass(frozen=True)
class AppliedRule:
    rule_id: str
    category: RuleCategory
    effect: str


@dataclass(frozen=True)
class ReviewDecision:
    review_state: ReviewState
    overall_severity: Severity
    inconsistency_level: InconsistencyLevel
    policy_id: str
    policy_status: str
    rules_applied: tuple[AppliedRule, ...]


def aggregate_severity(findings) -> Severity:
    """Highest known severity; UNKNOWN wins only when no MAJOR/CRITICAL is present. Never NONE if anything is unknown."""
    known = [f.severity for f in findings if f.severity != Severity.UNKNOWN]
    top = max(known, key=SEVERITY_ORDER.get) if known else Severity.NONE
    if any(f.severity == Severity.UNKNOWN for f in findings) and SEVERITY_ORDER[top] < SEVERITY_ORDER[Severity.MAJOR]:
        return Severity.UNKNOWN
    return top


@dataclass(frozen=True)
class ReviewPolicy:
    """APPROVED INVARIANTS (not configurable, also enforced by ListingAssessment): failed/uncertain/mismatching
    assessments are never READY. Other rule statuses follow the selected profile; M4_APPROVED is role-scoped."""

    policy_id: str = "INTERIM-PROPOSED-0"
    policy_status: str = "PROPOSED"
    single_major_routes_to: ReviewState = ReviewState.NEEDS_REVIEW      # Q-01 (OPEN)
    multiple_major_routes_to: ReviewState = ReviewState.NEEDS_REVIEW    # Q-02 (OPEN)
    mixed_severity_rule: str = "MAX_SEVERITY"                           # Q-02 (OPEN)
    critical_routes_to: ReviewState = ReviewState.HIGH_PRIORITY
    uncertain_routes_to: ReviewState = ReviewState.NEEDS_REVIEW         # unknown / low-conf / failure / quality flag
    missing_claim_routes_to: ReviewState = ReviewState.READY            # OPEN (FR-018 scope); flagged, not "matched"
    # OPEN: which attributes are REQUIRED claims. Default none (all missing claims are "optional"). Day 4.
    required_attributes: frozenset = frozenset()
    missing_required_routes_to: ReviewState = ReviewState.NEEDS_REVIEW

    def route(self, overall: Severity, has_uncertainty: bool, n_major: int = 0, n_missing: int = 0,
              n_missing_required: int = 0) -> ReviewState:
        c = [ReviewState.READY]
        if overall == Severity.CRITICAL:
            c.append(self.critical_routes_to)
        if overall == Severity.MAJOR or n_major:
            c.append(self.multiple_major_routes_to if n_major > 1 else self.single_major_routes_to)
        if overall == Severity.MINOR:
            c.append(ReviewState.NEEDS_REVIEW)
        if has_uncertainty or overall == Severity.UNKNOWN:
            c.append(self.uncertain_routes_to)
        if n_missing - n_missing_required > 0:
            c.append(self.missing_claim_routes_to)
        if n_missing_required:
            c.append(self.missing_required_routes_to)
        state = max(c, key=_ORDER.get)  # max-safety across all triggers
        if overall != Severity.NONE or has_uncertainty:
            state = max(state, ReviewState.NEEDS_REVIEW, key=_ORDER.get)  # hard floor: never READY
        return state

    def evaluate(self, mismatch_report, evidence_flags: Iterable[str], provider_failed: bool = False) -> ReviewDecision:
        """Deterministic, side-effect free. Reports every rule that influenced the outcome with its category."""
        findings = mismatch_report.attributes
        flags = set(evidence_flags)
        statuses = [f.status for f in findings]
        n_major = sum(f.severity == Severity.MAJOR for f in findings)
        n_missing = statuses.count(MismatchStatus.MISSING)
        n_req = sum(f.status == MismatchStatus.MISSING and f.name in self.required_attributes for f in findings)
        n_mis = statuses.count(MismatchStatus.MISMATCH)
        undetermined = MismatchStatus.UNDETERMINED in statuses
        quality = bool(flags & IMAGE_QUALITY_FLAGS)
        seller_category_conflict = "IMAGE_SELLER_CATEGORY_CONFLICT" in flags
        overall = aggregate_severity(findings)
        A, P, U = RuleCategory.APPROVED_INVARIANT, RuleCategory.PROVISIONAL, RuleCategory.UNRESOLVED
        rules: list[AppliedRule] = []
        approved = self.policy_status == "M4_APPROVED"
        R = RuleCategory.M4_APPROVED if approved else U
        C = RuleCategory.M4_APPROVED if approved else P
        suffix = " (M4-approved baseline)" if approved else " (temporary default)"
        if provider_failed:
            rules.append(AppliedRule("INV-PROVIDER-FAILURE-NEVER-READY", A, "review required"))
        if undetermined:
            rules.append(AppliedRule("INV-UNKNOWN-OR-LOW-CONFIDENCE-NEVER-READY", A, "review required"))
        if n_mis:
            rules.append(AppliedRule("INV-MISMATCH-NEVER-READY", A, "review required"))
        if seller_category_conflict:
            # Keep the existing review floor without manufacturing a title mismatch.
            rules.append(AppliedRule("PROV-SELLER-CATEGORY-CONFLICT-TO-REVIEW", C,
                                     "review required (seller category differs from image candidate; title finding is independent)"))
        if quality:
            rules.append(AppliedRule("PROV-IMAGE-QUALITY-FLAG-TO-REVIEW", C, "review required (plan s.15: blur goes to review)"))
        if overall == Severity.CRITICAL:
            rules.append(AppliedRule("PROV-CRITICAL-OUTRANKS", C, f"-> {self.critical_routes_to.value}"))
        if n_major == 1:
            rules.append(AppliedRule("Q-01-SINGLE-MAJOR", R, f"-> {self.single_major_routes_to.value}{suffix}"))
        if n_major > 1:
            rules.append(AppliedRule("Q-02-MULTIPLE-MAJOR", R, f"-> {self.multiple_major_routes_to.value}{suffix}"))
        if len({f.severity for f in findings if f.severity not in (Severity.NONE, Severity.UNKNOWN)}) > 1:
            rules.append(AppliedRule("Q-02-MIXED-SEVERITY", R, f"rule {self.mixed_severity_rule}{suffix}"))
        if n_missing - n_req > 0:
            rules.append(AppliedRule("OPEN-MISSING-OPTIONAL-CLAIM", R, f"-> {self.missing_claim_routes_to.value}{suffix}, flagged"))
        if n_req:
            rules.append(AppliedRule("OPEN-MISSING-REQUIRED-ATTRIBUTE", U, f"-> {self.missing_required_routes_to.value} (which attributes are required is OPEN)"))
        state = self.route(overall, undetermined or provider_failed or quality or seller_category_conflict, n_major=n_major, n_missing=n_missing,
                           n_missing_required=n_req)
        if undetermined:
            level = InconsistencyLevel.UNDETERMINED
        else:
            level = InconsistencyLevel.NONE if n_mis == 0 else (
                InconsistencyLevel.SINGLE_ATTRIBUTE if n_mis == 1 else InconsistencyLevel.MULTI_ATTRIBUTE)
        return ReviewDecision(state, overall, level, self.policy_id, self.policy_status, tuple(rules))


# Alternative preset for the team to compare (NOT default, NOT approved).
CONSERVATIVE_ALT_POLICY = ReviewPolicy(
    policy_id="CONSERVATIVE-ALT-1", multiple_major_routes_to=ReviewState.HIGH_PRIORITY,
    missing_claim_routes_to=ReviewState.NEEDS_REVIEW)


STRICT_REQUIRED_ALT_POLICY = ReviewPolicy(
    policy_id="STRICT-REQUIRED-ALT-2", multiple_major_routes_to=ReviewState.HIGH_PRIORITY,
    required_attributes=frozenset({AttributeName.PRODUCT_TYPE, AttributeName.COLOR}))


@dataclass(frozen=True)
class SuggestionConfig:
    """Controlled-suggestion settings. EVERY value is PROVISIONAL: nothing here is FRS/team approved (D-29..D-33)."""

    config_id: str = "SUGGEST-INTERIM-0"
    status: str = "PROPOSED"
    enabled: bool = True
    # PLACEHOLDER, not calibrated, not approved. CV confidence is NOT assumed calibrated. Below this, no specific
    # image-based correction is proposed. Provide a real value only after M3's validation-only calibration (D-29).
    min_confidence: float = 0.70
    # Image-quality flags that block specific corrections (colour/type read from a poor image is unreliable).
    blocking_image_flags: frozenset = IMAGE_QUALITY_FLAGS
    # Product-type replacements are riskier than colour ones: review note only unless the team enables this (D-30).
    allow_type_replacement: bool = False
    # Whether a MISSING claim may yield a suggestion at all (business rule OPEN, D-31). Default: observe only.
    suggest_missing_attribute: bool = False
    max_title_len: int = 300            # mirrors the OPEN ListingInput bound


def _review_policy_from_env():
    profile = os.getenv("SMARTLISTING_REVIEW_POLICY", "INTERIM").upper()
    if profile == "INTERIM":
        return ReviewPolicy()
    if profile == "FRS_CANDIDATE":
        return ReviewPolicy(policy_id="FRS-CANDIDATE-1", multiple_major_routes_to=ReviewState.HIGH_PRIORITY,
                            missing_claim_routes_to=ReviewState.NEEDS_REVIEW)
    if profile == "M4_APPROVED":
        return ReviewPolicy(policy_id="M4-APPROVED-1", policy_status="M4_APPROVED",
                            multiple_major_routes_to=ReviewState.HIGH_PRIORITY,
                            missing_claim_routes_to=ReviewState.NEEDS_REVIEW)
    raise ValueError("SMARTLISTING_REVIEW_POLICY must be INTERIM, FRS_CANDIDATE or M4_APPROVED")


def _optional_float(name):
    value = os.getenv(name, "").strip()
    return float(value) if value else None


@dataclass(frozen=True)
class Settings:
    contract_version: str = CONTRACT_VERSION
    mode: str = field(default_factory=lambda: os.getenv("SMARTLISTING_STORAGE_MODE", "STUB").upper())
    sqlite_path: str = field(default_factory=lambda: os.getenv("SMARTLISTING_SQLITE_PATH", "data/smartlisting.db"))
    provider_mode: str = field(default_factory=lambda: os.getenv("SMARTLISTING_PROVIDER_MODE", "STUB").upper())
    image_upload_root: str = field(default_factory=lambda: os.getenv("SMARTLISTING_IMAGE_UPLOAD_ROOT", "data/uploads"))
    image_min_side: Optional[float] = field(default_factory=lambda: _optional_float("SMARTLISTING_IMAGE_MIN_SIDE"))
    image_min_luminance: Optional[float] = field(default_factory=lambda: _optional_float("SMARTLISTING_IMAGE_MIN_LUMINANCE"))
    image_min_edge_variance: Optional[float] = field(default_factory=lambda: _optional_float("SMARTLISTING_IMAGE_MIN_EDGE_VARIANCE"))
    cv_factory: str = field(default_factory=lambda: os.getenv("SMARTLISTING_CV_FACTORY", ""))
    type_confidence_threshold: float = field(default_factory=lambda: float(os.getenv("SMARTLISTING_TYPE_CONFIDENCE_THRESHOLD", "0.70")))
    color_confidence_threshold: float = field(default_factory=lambda: float(os.getenv("SMARTLISTING_COLOR_CONFIDENCE_THRESHOLD", "0.70")))
    cross_master_severity: Optional[str] = field(default_factory=lambda: os.getenv("SMARTLISTING_CROSS_MASTER_SEVERITY"))
    review_policy: ReviewPolicy = field(default_factory=_review_policy_from_env)
    title_max_len: int = 300            # OPEN placeholders (schema bounds only)
    description_max_len: int = 2000
    provider_timeout_seconds: float = 10.0   # NOT measured/approved (NFR targets OPEN, D-16)
    supported_product_types: Optional[frozenset] = None   # None = unrestricted (final categories OPEN, D-05)
    suggestion: SuggestionConfig = field(default_factory=SuggestionConfig)

    def __post_init__(self):
        # M4-POL-001: confirmed cross-master mismatches are CRITICAL in REAL mode.
        # Historical STUB/REAL_NLP fixtures keep their original default for reproducibility.
        severity = self.cross_master_severity
        if severity is None:
            severity = "CRITICAL" if self.provider_mode.upper() == "REAL" else "MAJOR"
        object.__setattr__(self, "cross_master_severity", severity.upper())
