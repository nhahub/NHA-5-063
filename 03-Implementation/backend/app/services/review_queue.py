"""Review queue service (Day 4): filtering, validated ordering and deterministic pagination over ANY ListingRepository.
Uses only the repository's `list_review_queue(state, limit, offset)` (so M2's implementation needs no change) and re-sorts
in memory. Bounded scan (`max_scan`) keeps it a PREVIEW; a durable, indexed queue is for later (D-26)."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from ..enums import ReviewState, Severity
from ..repositories.interfaces import ListingRecord

STATE_RANK = {ReviewState.HIGH_PRIORITY: 0, ReviewState.NEEDS_REVIEW: 1, ReviewState.READY: 2}
# PROVISIONAL (Q-02): UNKNOWN severity is ranked just below MAJOR (unknown may hide something serious).
SEVERITY_RANK = {Severity.CRITICAL: 0, Severity.MAJOR: 1, Severity.UNKNOWN: 2, Severity.MINOR: 3, Severity.NONE: 4}


class QueueSort(str, Enum):
    PRIORITY = "priority"    # state (HIGH_PRIORITY first) -> severity -> oldest -> listing_id
    SEVERITY = "severity"    # severity -> state -> oldest -> listing_id
    OLDEST = "oldest"        # assessed_at ascending -> listing_id
    NEWEST = "newest"        # assessed_at descending -> listing_id


@dataclass(frozen=True)
class QueuePage:
    items: list[ListingRecord]
    total_matching: int
    has_more: bool
    scan_truncated: bool
    resolutions: dict = field(default_factory=dict)


def _key(sort: QueueSort):
    def k(r: ListingRecord):
        a = r.assessment
        lid = r.listing.listing_id
        if sort == QueueSort.PRIORITY:
            return (STATE_RANK[a.review_state], SEVERITY_RANK[a.overall_severity], a.assessed_at, lid)
        if sort == QueueSort.SEVERITY:
            return (SEVERITY_RANK[a.overall_severity], STATE_RANK[a.review_state], a.assessed_at, lid)
        if sort == QueueSort.OLDEST:
            return (a.assessed_at, lid)
        return (-a.assessed_at.timestamp(), lid)
    return k


def resolution_for(link):
    """Resolution is a separate workflow fact, not a rewrite of the original assessment."""
    if link is None:
        return None
    before, after, decision_id = link
    a = after.assessment
    if a is None or before.assessment is None or a.mode != before.assessment.mode or a.review_state != ReviewState.READY:
        return None
    attrs = {f.name.value: f.status.value for f in a.mismatch_report.attributes}
    if attrs.get("PRODUCT_TYPE") != "MATCH" or attrs.get("COLOR") != "MATCH":
        return None
    if any(f.endswith(("PROVIDER_FAILURE", "CONTRACT_VIOLATION")) for f in a.evidence_flags):
        return None
    original = {f.name.value: f.status.value for f in before.assessment.mismatch_report.attributes}
    statuses = [original.get(k) for k in ("PRODUCT_TYPE", "COLOR")]
    lower = 50 * statuses.count("MATCH")
    upper = lower + 50 * sum(x not in ("MATCH", "MISMATCH") for x in statuses)
    return {"status": "RESOLVED", "corrected_title": after.listing.seller_title,
            "rechecked_listing_id": after.listing.listing_id, "decision_id": decision_id,
            "before_lower": lower, "before_upper": upper, "after_score": 100}


class ReviewQueueService:
    def __init__(self, repo, max_scan: int = 1000) -> None:
        self.repo, self.max_scan = repo, max_scan

    def page(self, state: Optional[ReviewState] = None, sort: QueueSort = QueueSort.PRIORITY,
             limit: int = 50, offset: int = 0, lifecycle: str = "awaiting") -> QueuePage:
        if lifecycle not in {"awaiting", "resolved", "all"}:
            raise ValueError("lifecycle must be awaiting, resolved or all")
        if state == ReviewState.READY:
            raise ValueError("READY listings are not in the review queue")
        if not (1 <= limit <= 200) or offset < 0:
            raise ValueError("limit must be 1..200 and offset >= 0")
        rows: list[ListingRecord] = []
        pos = 0
        while len(rows) < self.max_scan:
            chunk = self.repo.list_review_queue(state, 200, pos)
            rows += chunk
            if len(chunk) < 200:
                break
            pos += 200
        truncated = len(rows) >= self.max_scan
        rows = [r for r in rows if r.assessment is not None][: self.max_scan]
        resolutions = {}
        reader = getattr(self.repo, "latest_reassessment", None)
        if reader is not None and self.repo.durable:
            for r in rows:
                info = resolution_for(reader(r.listing.listing_id))
                if info is not None:
                    resolutions[r.listing.listing_id] = info
        if lifecycle == "awaiting":
            rows = [r for r in rows if r.listing.listing_id not in resolutions]
        elif lifecycle == "resolved":
            rows = [r for r in rows if r.listing.listing_id in resolutions]
        rows.sort(key=_key(sort))
        page = rows[offset: offset + limit]
        return QueuePage(page, len(rows), offset + limit < len(rows), truncated,
                         {r.listing.listing_id: resolutions[r.listing.listing_id] for r in page if r.listing.listing_id in resolutions})
