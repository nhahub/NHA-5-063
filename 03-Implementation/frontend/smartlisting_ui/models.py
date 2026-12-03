"""View models parsed defensively from the service JSON.

The UI never imports backend code. These dataclasses are the only shape the screens rely on,
so a contract change is absorbed here and nowhere else.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Optional


def _s(value: Any) -> Optional[str]:
    return value if isinstance(value, str) and value.strip() else None


def _f(value: Any) -> Optional[float]:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


@dataclass(frozen=True)
class ListingInfo:
    listing_id: str
    title: str
    description: Optional[str] = None
    category: Optional[str] = None
    image_name: Optional[str] = None


@dataclass(frozen=True)
class Finding:
    attribute: str
    status: str
    reason_code: str
    severity: str
    confidence: Optional[float] = None
    image_value: Optional[str] = None
    text_value: Optional[str] = None

    @classmethod
    def parse(cls, raw: Mapping[str, Any]) -> "Finding":
        return cls(
            attribute=str(raw.get("name", "")),
            status=str(raw.get("status", "UNDETERMINED")),
            reason_code=str(raw.get("reason_code", "")),
            severity=str(raw.get("severity", "UNKNOWN")),
            confidence=_f(raw.get("confidence")),
            image_value=_s(raw.get("image_value")),
            text_value=_s(raw.get("text_value")),
        )


@dataclass(frozen=True)
class Suggestion:
    suggestion_id: str
    field: str
    kind: str  # REPLACEMENT | REVIEW_NOTE | UNKNOWN
    original_text: str
    proposed_text: str
    reason_code: str
    explanation: str
    template_id: str = ""

    @property
    def is_replacement(self) -> bool:
        return self.kind == "REPLACEMENT"


@dataclass(frozen=True)
class Skipped:
    field: str
    code: str
    detail: str


@dataclass(frozen=True)
class Issue:
    provider: str
    code: str
    message: str


@dataclass(frozen=True)
class Step:
    name: str
    status: str
    duration_ms: Optional[float] = None


@dataclass(frozen=True)
class Rule:
    rule_id: str
    category: str
    effect: str


@dataclass(frozen=True)
class ResultView:
    listing: ListingInfo
    review_state: str
    overall_severity: str
    inconsistency_level: str
    findings: tuple[Finding, ...]
    suggestions: tuple[Suggestion, ...] = ()
    skipped: tuple[Skipped, ...] = ()
    issues: tuple[Issue, ...] = ()
    provider_status: Mapping[str, str] = field(default_factory=dict)
    evidence_flags: tuple[str, ...] = ()
    mode: str = ""
    banner: str = ""
    policy_status: str = ""
    policy_id: str = ""
    rules: tuple[Rule, ...] = ()
    steps: tuple[Step, ...] = ()
    duration_ms: Optional[float] = None
    request_id: str = ""
    durable_storage: Optional[bool] = None
    assessed_at: str = ""
    has_execution_detail: bool = False

    @property
    def listing_id(self) -> str:
        return self.listing.listing_id

    def finding(self, attribute: str) -> Optional[Finding]:
        return next((f for f in self.findings if f.attribute == attribute), None)

    @property
    def has_provider_failure(self) -> bool:
        return bool(self.issues) or any(s == "FAILED" for s in self.provider_status.values())


def _suggestions(fixes: list, views: list) -> tuple[Suggestion, ...]:
    by_id = {v.get("suggestion_id"): v for v in views if isinstance(v, Mapping)}
    out = []
    for fix in fixes:
        if not isinstance(fix, Mapping):
            continue
        view = by_id.get(fix.get("suggestion_id"), {})
        out.append(
            Suggestion(
                suggestion_id=str(fix.get("suggestion_id", "")),
                field=str(fix.get("field", "")),
                kind=str(view.get("kind", "UNKNOWN")),
                original_text=str(fix.get("original_text", "")),
                proposed_text=str(fix.get("proposed_text", "")),
                reason_code=str(fix.get("reason_code", "")),
                explanation=str(view.get("explanation", "")),
                template_id=str(fix.get("template_id", "")),
            )
        )
    return tuple(out)


def _common(payload: Mapping[str, Any], listing: ListingInfo, assessment: Mapping[str, Any], report: Mapping[str, Any]) -> dict:
    return dict(
        listing=listing,
        review_state=str(assessment.get("review_state", "NEEDS_REVIEW")),
        overall_severity=str(assessment.get("overall_severity", "UNKNOWN")),
        inconsistency_level=str(assessment.get("inconsistency_level", "UNDETERMINED")),
        findings=tuple(Finding.parse(a) for a in report.get("attributes", []) if isinstance(a, Mapping)),
        suggestions=_suggestions(payload.get("suggested_fixes") or [], payload.get("suggestion_views") or []),
        evidence_flags=tuple(assessment.get("evidence_flags") or ()),
        mode=str(payload.get("mode", "")),
        banner=str(payload.get("banner", "")),
        assessed_at=str(assessment.get("assessed_at", "")),
        durable_storage=(payload.get("storage") or {}).get("durable"),
    )


def parse_assess(payload: Mapping[str, Any], listing: ListingInfo) -> ResultView:
    """Build a result from a ``POST /assess`` response."""
    assessment = payload.get("assessment") or {}
    report = payload.get("mismatch_report") or assessment.get("mismatch_report") or {}
    execution = payload.get("execution") or {}
    policy = payload.get("policy") or {}
    return ResultView(
        **_common(payload, listing, assessment, report),
        skipped=tuple(
            Skipped(str(x.get("field", "")), str(x.get("code", "")), str(x.get("detail", "")))
            for x in payload.get("suggestion_skipped") or []
        ),
        issues=tuple(
            Issue(str(i.get("provider", "")), str(i.get("code", "")), str(i.get("message", "")))
            for i in payload.get("provider_issues") or []
        ),
        provider_status={k: str(v.get("status", "")) for k, v in (payload.get("provider_status") or {}).items()},
        policy_status=str(payload.get("review_policy_status") or policy.get("policy_status", "")),
        policy_id=str(policy.get("policy_id", "")),
        rules=tuple(
            Rule(str(r.get("rule_id", "")), str(r.get("category", "")), str(r.get("effect", "")))
            for r in policy.get("rules_applied") or []
        ),
        steps=tuple(
            Step(str(s.get("name", "")), str(s.get("status", "")), _f(s.get("duration_ms")))
            for s in execution.get("steps") or []
        ),
        duration_ms=_f(execution.get("duration_ms")),
        request_id=str(execution.get("request_id", "")),
        has_execution_detail=bool(execution),
    )


def parse_listing(payload: Mapping[str, Any]) -> Optional[ResultView]:
    """Build a result from a stored ``ListingResponse`` (queue rows, reopened listings)."""
    assessment = payload.get("assessment")
    raw = payload.get("listing") or {}
    if not assessment or not raw:
        return None
    listing = ListingInfo(
        listing_id=str(raw.get("listing_id", "")),
        title=str(raw.get("seller_title", "")),
        description=_s(raw.get("seller_description")),
        category=_s(raw.get("seller_category")),
    )
    return ResultView(
        **_common(payload, listing, assessment, assessment.get("mismatch_report") or {}),
        policy_status="",
    )
