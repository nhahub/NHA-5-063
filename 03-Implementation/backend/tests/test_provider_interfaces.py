import pytest

from app.config import ReviewPolicy
from app.enums import ReviewState, Severity
from app.providers.interfaces import CVProvider, MismatchProvider, NLPProvider, ProviderError
from app.providers.mock_cv import MockCVProvider
from app.providers.mock_nlp import MockNLPProvider, StubMismatchProvider
from app.schemas import ListingInput, MismatchReport, TextClaims, VisualEvidence
from app.services.mock_assessment import run_stub_assessment
from tests.conftest import listing_payload


def L(lid):
    return ListingInput(**listing_payload(lid))


def test_conform_to_protocols():
    assert isinstance(MockCVProvider(), CVProvider)
    assert isinstance(MockNLPProvider(), NLPProvider)
    assert isinstance(StubMismatchProvider(), MismatchProvider)


def test_outputs_are_contract_types_and_stub_labelled():
    v = MockCVProvider().predict(L("DEMO-LST-001"))
    t = MockNLPProvider().extract(L("DEMO-LST-001"))
    r = StubMismatchProvider().compare(v, t)
    assert isinstance(v, VisualEvidence) and isinstance(t, TextClaims) and isinstance(r, MismatchReport)
    assert all(x.provider_meta.is_stub for x in (v, t, r)) and v.model_version.startswith("STUB")


def test_unknown_listing_gives_unknown_not_invented():
    v = MockCVProvider().predict(L("SOMETHING-ELSE"))
    t = MockNLPProvider().extract(L("SOMETHING-ELSE"))
    assert v.predicted_type is None and t.claimed_type is None


def test_deterministic():
    assert MockCVProvider().predict(L("DEMO-LST-002")) == MockCVProvider().predict(L("DEMO-LST-002"))


def test_provider_failure_raises_provider_error():
    with pytest.raises(ProviderError):
        MockCVProvider().predict(L("DEMO-FAIL-CV"))


@pytest.mark.parametrize("lid,flag", [("DEMO-FAIL-CV", "CV_PROVIDER_FAILURE"), ("DEMO-FAIL-NLP", "NLP_PROVIDER_FAILURE")])
def test_failure_routes_to_needs_review(lid, flag):
    b = run_stub_assessment(L(lid), MockCVProvider(), MockNLPProvider(), StubMismatchProvider())
    assert flag in b.assessment.evidence_flags
    assert b.assessment.review_state == ReviewState.NEEDS_REVIEW and b.assessment.review_state != ReviewState.READY


def test_wrong_listing_id_from_provider_is_contract_violation():
    class Bad(MockCVProvider):
        def predict(self, li):
            return VisualEvidence(listing_id="OTHER", model_version="x")
    b = run_stub_assessment(L("DEMO-LST-001"), Bad(), MockNLPProvider(), StubMismatchProvider())
    assert "CV_CONTRACT_VIOLATION" in b.assessment.evidence_flags and b.assessment.review_state == ReviewState.NEEDS_REVIEW


def test_missing_claim_is_not_match_and_low_conf_reviewed():
    b = run_stub_assessment(L("DEMO-LST-004"), MockCVProvider(), MockNLPProvider(), StubMismatchProvider())
    assert {a.name.value: a.status.value for a in b.mismatch_report.attributes}["COLOR"] == "MISSING"
    b = run_stub_assessment(L("DEMO-LST-005"), MockCVProvider(), MockNLPProvider(), StubMismatchProvider())
    assert b.assessment.review_state == ReviewState.NEEDS_REVIEW


def test_policy_is_configurable_and_marked_proposed():
    p = ReviewPolicy()
    assert p.policy_status == "PROPOSED"
    assert p.route(Severity.CRITICAL, False) == ReviewState.HIGH_PRIORITY
    assert p.route(Severity.NONE, False) == ReviewState.READY
    p2 = ReviewPolicy(single_major_routes_to=ReviewState.HIGH_PRIORITY)
    assert p2.route(Severity.MAJOR, False) == ReviewState.HIGH_PRIORITY
