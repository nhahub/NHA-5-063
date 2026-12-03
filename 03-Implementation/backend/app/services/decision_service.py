"""Seller-decision VALIDATION and state-transition planning (Day 4). Pure: nothing is stored or published here.
Persistence is Member 2's repository; until then the route validates, plans, and answers 501 truthfully.

Transitions (PROPOSED -> terminal, one decision per suggestion):
  ACCEPT -> ACCEPTED   (REPLACEMENT: seller accepts the proposed title; REVIEW_NOTE: seller acknowledges the note, no text change)
  EDIT   -> EDITED     (seller supplies their own text in edited_text)
  IGNORE -> IGNORED
Idempotency: replaying the identical decision (same decision_id + content) is a no-op plan; a different decision for an
already-decided suggestion is a conflict. Nothing here ever publishes or edits the listing."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

from ..enums import DecisionChoice, ErrorCode, SuggestionKind, SuggestionStatus
from ..repositories.interfaces import ListingRecord
from ..schemas import SellerDecision, SuggestedFix
from .suggestion_engine import describe_suggestion

TARGET = {DecisionChoice.ACCEPT: SuggestionStatus.ACCEPTED, DecisionChoice.EDIT: SuggestionStatus.EDITED,
          DecisionChoice.IGNORE: SuggestionStatus.IGNORED}


class DecisionError(Exception):
    def __init__(self, status: int, code: ErrorCode, message: str) -> None:
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


@dataclass(frozen=True)
class DecisionPlan:
    suggestion_id: str
    new_status: SuggestionStatus
    replay: bool                       # identical decision already recorded -> no-op
    seller_title_after: Optional[str]  # what the SELLER's title would be if this decision were applied; None = unchanged
    published: bool = False            # always False: nothing is ever auto-published


def plan_decision(record: ListingRecord, decision: SellerDecision, existing: Sequence[SellerDecision] = ()) -> DecisionPlan:
    fix: Optional[SuggestedFix] = next((f for f in record.suggested_fixes if f.suggestion_id == decision.suggestion_id), None)
    if fix is None:
        raise DecisionError(404, ErrorCode.SUGGESTION_NOT_FOUND, "No such suggestion for this listing")
    prior = [d for d in existing if d.suggestion_id == decision.suggestion_id]
    if prior:
        if any(d == decision for d in prior):
            return DecisionPlan(fix.suggestion_id, TARGET[decision.choice], True, _title_after(fix, decision))
        raise DecisionError(409, ErrorCode.SUGGESTION_ALREADY_DECIDED, "This suggestion already has a different decision")
    if fix.status != SuggestionStatus.PROPOSED:
        raise DecisionError(409, ErrorCode.SUGGESTION_ALREADY_DECIDED, "Suggestion is not in the PROPOSED state")
    if decision.choice == DecisionChoice.EDIT and decision.edited_text == fix.original_text.strip():
        raise DecisionError(422, ErrorCode.INVALID_SELLER_DECISION, "edited_text is identical to the original text")
    return DecisionPlan(fix.suggestion_id, TARGET[decision.choice], False, _title_after(fix, decision))


def _title_after(fix: SuggestedFix, d: SellerDecision) -> Optional[str]:
    if d.choice == DecisionChoice.EDIT:
        return d.edited_text
    if d.choice == DecisionChoice.ACCEPT and describe_suggestion(fix).kind == SuggestionKind.REPLACEMENT.value:
        return fix.proposed_text
    return None
