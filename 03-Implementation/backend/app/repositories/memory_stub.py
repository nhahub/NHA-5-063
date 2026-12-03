"""NOT DURABLE. In-memory stand-in for isolated stub tests only. Data is lost on restart."""
from __future__ import annotations

from typing import Optional, Sequence

from ..enums import ReviewState
from ..schemas import ListingAssessment, ListingInput, SellerDecision, SuggestedFix
from .interfaces import DecisionConflictError, ListingNotFoundError, ListingRecord


class InMemoryStubRepository:
    durable = False

    def __init__(self) -> None:
        self._listings: dict[str, ListingInput] = {}
        self._assessments: dict[str, ListingAssessment] = {}
        self._fixes: dict[str, list[SuggestedFix]] = {}
        self._decisions: dict[str, list[SellerDecision]] = {}

    def save_listing(self, listing: ListingInput) -> None:
        self._listings[listing.listing_id] = listing

    def save_assessment(self, assessment: ListingAssessment, suggested_fixes: Sequence[SuggestedFix] = ()) -> None:
        if assessment.listing_id not in self._listings:
            raise ListingNotFoundError("listing must be saved before its assessment")
        self._assessments[assessment.listing_id] = assessment
        self._fixes[assessment.listing_id] = list(suggested_fixes)

    def get_assessment(self, listing_id: str) -> Optional[ListingAssessment]:
        return self._assessments.get(listing_id)

    def get_listing(self, listing_id: str) -> Optional[ListingRecord]:
        l = self._listings.get(listing_id)
        if l is None:
            return None
        return ListingRecord(listing=l, assessment=self._assessments.get(listing_id),
                             suggested_fixes=self._fixes.get(listing_id, []))

    def list_review_queue(self, state: Optional[ReviewState] = None, limit: int = 50, offset: int = 0) -> list[ListingRecord]:
        if not (1 <= limit <= 200) or offset < 0:
            raise ValueError("limit must be 1..200 and offset >= 0")
        recs = [self.get_listing(i) for i in self._assessments]
        recs = [r for r in recs if r and r.assessment and r.assessment.review_state != ReviewState.READY
                and (state is None or r.assessment.review_state == state)]
        rank = {ReviewState.HIGH_PRIORITY: 0, ReviewState.NEEDS_REVIEW: 1}
        recs.sort(key=lambda r: (rank[r.assessment.review_state], r.assessment.assessed_at, r.listing.listing_id))
        return recs[offset: offset + limit]

    def save_seller_decision(self, decision: SellerDecision) -> None:
        if decision.listing_id not in self._listings:
            raise ListingNotFoundError("listing unknown")
        existing = {d.decision_id: d for d in self._decisions.get(decision.listing_id, [])}
        if decision.decision_id in existing:
            if existing[decision.decision_id] != decision:
                raise DecisionConflictError("decision_id reused with different content")
            return  # idempotent
        self._decisions.setdefault(decision.listing_id, []).append(decision)

    def get_seller_decisions(self, listing_id: str) -> list[SellerDecision]:
        return sorted(self._decisions.get(listing_id, []), key=lambda d: d.decided_at)  # stable: ties keep insertion order
