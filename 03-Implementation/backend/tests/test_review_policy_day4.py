"""Day 4 — ReviewPolicy tests 21-28. APPROVED invariants hold under any policy; the rest is PROVISIONAL (marked)."""
import pytest

from app.config import CONSERVATIVE_ALT_POLICY, STRICT_REQUIRED_ALT_POLICY, ReviewPolicy, SuggestionConfig
from app.enums import AttributeName as A, MismatchStatus as S, ReviewState as R, RuleCategory, Severity
from app.schemas import MismatchFinding, MismatchReport
from tests.day4_helpers import NOW

PERMISSIVE = ReviewPolicy(single_major_routes_to=R.READY, multiple_major_routes_to=R.READY, uncertain_routes_to=R.READY,
                          missing_claim_routes_to=R.READY, missing_required_routes_to=R.READY, required_attributes=frozenset(A))


def F(name, status, sev, img="a", txt="a", code="X_CODE"):
    return MismatchFinding(name=name, status=status, reason_code=code, severity=sev,
                           image_value=None if status in (S.UNDETERMINED,) else img,
                           text_value=None if status in (S.MISSING, S.UNDETERMINED) else txt)


def rep(*f): return MismatchReport(listing_id="L1", attributes=list(f), rule_version="T")


MATCH = lambda n: F(n, S.MATCH, Severity.NONE)
MAJOR = lambda n: F(n, S.MISMATCH, Severity.MAJOR, "a", "b")
MINOR = lambda n: F(n, S.MISMATCH, Severity.MINOR, "a", "b")
CRIT = lambda n: F(n, S.MISMATCH, Severity.CRITICAL, "a", "b")
MISSING = lambda n: F(n, S.MISSING, Severity.NONE)
UNDET = lambda n: F(n, S.UNDETERMINED, Severity.UNKNOWN)
P, C = A.PRODUCT_TYPE, A.COLOR
ev = lambda p=ReviewPolicy(), r=None, flags=(), failed=False: p.evaluate(r, flags, failed)


def test_21_all_match_is_ready_with_no_flags():
    d = ev(r=rep(MATCH(P), MATCH(C)))
    assert d.review_state == R.READY and d.overall_severity == Severity.NONE and d.rules_applied == ()


@pytest.mark.provisional_policy
def test_22_single_major_q01():
    d = ev(r=rep(MAJOR(C), MATCH(P)))
    assert d.review_state == R.NEEDS_REVIEW
    assert {x.rule_id: x.category for x in d.rules_applied}["Q-01-SINGLE-MAJOR"] == RuleCategory.UNRESOLVED
    assert ev(ReviewPolicy(single_major_routes_to=R.HIGH_PRIORITY), rep(MAJOR(C), MATCH(P))).review_state == R.HIGH_PRIORITY


@pytest.mark.provisional_policy
def test_23_multiple_major_q02():
    r = rep(MAJOR(C), MAJOR(P))
    assert ev(r=r).review_state == R.NEEDS_REVIEW and ev(CONSERVATIVE_ALT_POLICY, r).review_state == R.HIGH_PRIORITY
    assert "Q-02-MULTIPLE-MAJOR" in {x.rule_id for x in ev(r=r).rules_applied}


@pytest.mark.provisional_policy
def test_24_mixed_severity_takes_maximum():
    d = ev(r=rep(MAJOR(C), MINOR(P)))
    assert d.overall_severity == Severity.MAJOR and d.review_state == R.NEEDS_REVIEW
    assert "Q-02-MIXED-SEVERITY" in {x.rule_id for x in d.rules_applied}
    assert ev(r=rep(CRIT(C), MINOR(P))).review_state == R.HIGH_PRIORITY and ev(r=rep(MINOR(C), MATCH(P))).overall_severity == Severity.MINOR


@pytest.mark.provisional_policy
def test_25_missing_attribute_optional_vs_required():
    r = rep(MISSING(C), MATCH(P))
    assert ev(r=r).review_state == R.READY                                                   # optional: temporary default
    assert "OPEN-MISSING-OPTIONAL-CLAIM" in {x.rule_id for x in ev(r=r).rules_applied}
    req = ReviewPolicy(required_attributes=frozenset({C}))
    d = ev(req, r)
    assert d.review_state == R.NEEDS_REVIEW and "OPEN-MISSING-REQUIRED-ATTRIBUTE" in {x.rule_id for x in d.rules_applied}
    assert ev(req, rep(MISSING(P), MATCH(C))).review_state == R.READY                       # type not required in this config
    assert ev(STRICT_REQUIRED_ALT_POLICY, rep(MISSING(P), MATCH(C))).review_state == R.NEEDS_REVIEW
    assert ev(CONSERVATIVE_ALT_POLICY, r).review_state == R.NEEDS_REVIEW


def test_26_low_confidence_evidence_never_ready():
    for p in (ReviewPolicy(), PERMISSIVE):
        d = ev(p, rep(UNDET(C), MATCH(P)))
        assert d.review_state != R.READY and d.inconsistency_level.value == "UNDETERMINED"
        assert "INV-UNKNOWN-OR-LOW-CONFIDENCE-NEVER-READY" in {x.rule_id for x in d.rules_applied}


def test_27_provider_failure_never_ready_even_when_nothing_mismatches():
    for p in (ReviewPolicy(), PERMISSIVE):
        d = ev(p, rep(MATCH(C), MATCH(P)), failed=True)
        assert d.review_state != R.READY
        assert {x.rule_id: x.category for x in d.rules_applied}["INV-PROVIDER-FAILURE-NEVER-READY"] == RuleCategory.APPROVED_INVARIANT


def test_28_unknown_prediction_forces_review():
    for p in (ReviewPolicy(), PERMISSIVE):
        assert ev(p, rep(UNDET(P), MATCH(C))).review_state != R.READY


@pytest.mark.parametrize("p", [ReviewPolicy(), CONSERVATIVE_ALT_POLICY, STRICT_REQUIRED_ALT_POLICY, PERMISSIVE])
def test_invariants_hold_for_every_policy(p):
    for r in (rep(MAJOR(C), MATCH(P)), rep(MINOR(C), MATCH(P)), rep(UNDET(C), MATCH(P)), rep(CRIT(P), MATCH(C))):
        assert ev(p, r).review_state != R.READY
    assert ev(p, rep(MATCH(C), MATCH(P)), flags=["IMAGE_BLURRY"]).review_state != R.READY       # provisional quality rule


def test_policy_is_identified_and_marked_proposed():
    for p in (ReviewPolicy(), CONSERVATIVE_ALT_POLICY, STRICT_REQUIRED_ALT_POLICY):
        d = ev(p, rep(MATCH(C), MATCH(P)))
        assert d.policy_status == "PROPOSED" and d.policy_id


def test_suggestions_never_decide_the_review_state():
    from app.providers.mock_cv import MockCVProvider
    from app.providers.mock_nlp import MockNLPProvider, StubMismatchProvider
    from app.schemas import ListingInput
    from app.services.orchestrator import AssessmentOrchestrator
    from app.services.suggestion_engine import SuggestedFixEngine
    li = ListingInput(listing_id="DEMO-LST-002", product_id="P", image_path_or_upload_ref="upload://x", seller_title="DEMO Red Summer Dress")
    mk = lambda cfg: AssessmentOrchestrator(MockCVProvider(), MockNLPProvider(), StubMismatchProvider(), clock=lambda: NOW,
                                            suggestion_engine=SuggestedFixEngine(cfg)).assess(li)
    on, off = mk(SuggestionConfig()), mk(SuggestionConfig(enabled=False))
    assert on.suggested_fixes and not off.suggested_fixes
    assert on.assessment.review_state == off.assessment.review_state and on.decision.rules_applied == off.decision.rules_applied
