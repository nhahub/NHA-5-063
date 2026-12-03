"""Day-1/2 compatibility wrapper. The assessment engine is AssessmentOrchestrator (services/orchestrator.py);
this module only preserves the old function name so existing callers and tests keep working."""
from __future__ import annotations

from datetime import datetime

from ..config import ReviewPolicy
from .orchestrator import FALLBACK_META, AssessmentBundle, AssessmentOrchestrator  # noqa: F401


def run_stub_assessment(listing, cv, nlp, mismatch, policy: ReviewPolicy | None = None,
                        now: datetime | None = None, timeout: float | None = 10.0) -> AssessmentBundle:
    return AssessmentOrchestrator(cv, nlp, mismatch, policy=policy, clock=(lambda: now) if now else None,
                                  timeout=timeout).assess(listing)
