"""Policy tests. Two classes:
 - APPROVED INVARIANTS: safety properties that hold under ANY policy (must never fail).
 - PROVISIONAL: current interim defaults for Q-01/Q-02/FR-018 — marked `provisional_policy`; they document
   today's behaviour and MUST be revised (not defended) if the team decides otherwise."""
import pytest

from app.config import CONSERVATIVE_ALT_POLICY, ReviewPolicy
from app.enums import ReviewState as R, Severity as S

POLICIES = [ReviewPolicy(), CONSERVATIVE_ALT_POLICY, ReviewPolicy(single_major_routes_to=R.READY, uncertain_routes_to=R.READY,
                                                                   multiple_major_routes_to=R.READY, missing_claim_routes_to=R.READY)]


@pytest.mark.parametrize("p", POLICIES)
@pytest.mark.parametrize("sev", [S.MINOR, S.MAJOR, S.CRITICAL, S.UNKNOWN])
def test_invariant_nonzero_severity_never_ready(p, sev):
    assert p.route(sev, False, n_major=int(sev == S.MAJOR)) != R.READY


@pytest.mark.parametrize("p", POLICIES)
def test_invariant_uncertainty_never_ready(p):
    assert p.route(S.NONE, True) != R.READY


def test_invariant_clean_listing_is_ready():
    assert ReviewPolicy().route(S.NONE, False) == R.READY


def test_invariant_critical_outranks_review_only_flags():
    assert ReviewPolicy().route(S.CRITICAL, True) == R.HIGH_PRIORITY


@pytest.mark.provisional_policy
def test_provisional_q01_single_major_needs_review():
    assert ReviewPolicy().route(S.MAJOR, False, n_major=1) == R.NEEDS_REVIEW and ReviewPolicy().policy_status == "PROPOSED"


@pytest.mark.provisional_policy
def test_provisional_q02_multiple_major_default_vs_alternative():
    assert ReviewPolicy().route(S.MAJOR, False, n_major=2) == R.NEEDS_REVIEW
    assert CONSERVATIVE_ALT_POLICY.route(S.MAJOR, False, n_major=2) == R.HIGH_PRIORITY


@pytest.mark.provisional_policy
def test_provisional_missing_claim_default_vs_alternative():
    assert ReviewPolicy().route(S.NONE, False, n_missing=1) == R.READY
    assert CONSERVATIVE_ALT_POLICY.route(S.NONE, False, n_missing=1) == R.NEEDS_REVIEW


@pytest.mark.provisional_policy
def test_provisional_policy_is_swappable_end_to_end():
    from fastapi.testclient import TestClient
    from app.config import Settings
    from app.main import create_app
    from tests.conftest import listing_payload
    c = TestClient(create_app(settings=Settings(review_policy=CONSERVATIVE_ALT_POLICY)))
    r = c.post("/assess", json=listing_payload("DEMO-LST-004")).json()
    assert r["assessment"]["review_state"] == "NEEDS_REVIEW" and r["review_policy_status"] == "PROPOSED"  # alt also PROPOSED
