"""Skeleton for Member 2: how to plug a SQLite repository into the API. NOT a database implementation.
Run the shared contract against your class:  python -m pytest tests/test_repository_contract.py
"""
from typing import Optional, Sequence

from app.enums import ReviewState
from app.main import create_app
from app.repositories.interfaces import ListingRecord
from app.schemas import ListingAssessment, ListingInput, SellerDecision, SuggestedFix


class SqliteRepository:                      # M2 owns the schema, migrations and SQL
    durable = True                           # only True for a real persistent implementation

    def __init__(self, path: str) -> None: ...
    def save_listing(self, listing: ListingInput) -> None: ...               # upsert by listing_id
    def save_assessment(self, assessment: ListingAssessment,
                        suggested_fixes: Sequence[SuggestedFix] = ()) -> None: ...   # atomic; ListingNotFoundError if unknown
    def get_listing(self, listing_id: str) -> Optional[ListingRecord]: ...
    def get_assessment(self, listing_id: str) -> Optional[ListingAssessment]: ...
    def list_review_queue(self, state: Optional[ReviewState] = None, limit: int = 50, offset: int = 0) -> list[ListingRecord]: ...
    def save_seller_decision(self, decision: SellerDecision) -> None: ...    # idempotent by decision_id
    def get_seller_decisions(self, listing_id: str) -> list[SellerDecision]: ...


# app = create_app(repo=SqliteRepository("smartlisting.db"))   # no other change in M4 code is needed
