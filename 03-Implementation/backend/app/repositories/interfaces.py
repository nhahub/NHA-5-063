"""Persistence contract for Member 2 (SQLite). M4 owns routes; M2 owns schema/migrations/repo.
No competing DB layer is implemented here."""
from __future__ import annotations

from typing import Optional, Protocol, Sequence, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from ..enums import ReviewState
from ..schemas import ListingAssessment, ListingInput, SellerDecision, SuggestedFix


class RepositoryError(Exception):
    """Base class. Routers translate any RepositoryError into a safe 503 STORAGE_UNAVAILABLE."""


class ListingNotFoundError(RepositoryError, KeyError):
    """save_assessment()/save_seller_decision() referenced a listing_id that was never saved."""


class DecisionConflictError(RepositoryError):
    """Same decision_id re-submitted with DIFFERENT content (identical re-submit is a no-op)."""


class ListingRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    listing: ListingInput
    assessment: Optional[ListingAssessment] = None
    suggested_fixes: list[SuggestedFix] = Field(default_factory=list)


@runtime_checkable
class ListingRepository(Protocol):
    """Contract for Member 2's SQLite repository (M2 owns schema/migrations; M4 owns routes).

    Identifiers: listing_id / suggestion_id / decision_id are stable strings <= 64 chars. Timestamps are
    tz-aware (store UTC). Return types are the shared Pydantic models (never raw rows).
    Errors: missing records return None / [] (never raise); referencing an unknown listing on a write raises
    ListingNotFoundError; any storage failure raises a RepositoryError subclass (no raw DB errors leak).
    Idempotency: save_listing and save_assessment are upserts keyed by listing_id (assessment is replaced as a
    whole, preserving prior versions is an OPEN M2/M4 decision); save_seller_decision is idempotent by
    decision_id (identical re-submit = no-op; different content = DecisionConflictError). History is append-only.
    Transactions: each method is atomic; save_assessment writes assessment + its suggested_fixes together.
    Ordering/pagination (PROPOSED, M2+M4 to confirm):
      list_review_queue -> excludes READY; order = review_state HIGH_PRIORITY first, then assessed_at ASCENDING
      (oldest first), then listing_id ASCENDING; limit 1..200 and offset >= 0 (else ValueError); `state` filter exact match.
      get_seller_decisions -> decided_at ASCENDING, ties by insertion order.
    Timestamps: tz-aware in, tz-aware (UTC) out; naive datetimes never accepted (schemas already guarantee this).
    Set durable = True only for a real persistent implementation. Verify with tests/repository_contract.py."""

    durable: bool

    def save_listing(self, listing: ListingInput) -> None: ...
    def save_assessment(self, assessment: ListingAssessment, suggested_fixes: Sequence[SuggestedFix] = ()) -> None: ...
    def get_listing(self, listing_id: str) -> Optional[ListingRecord]: ...
    def get_assessment(self, listing_id: str) -> Optional[ListingAssessment]: ...
    def list_review_queue(self, state: Optional[ReviewState] = None, limit: int = 50, offset: int = 0) -> list[ListingRecord]: ...
    def save_seller_decision(self, decision: SellerDecision) -> None: ...
    def get_seller_decisions(self, listing_id: str) -> list[SellerDecision]: ...
