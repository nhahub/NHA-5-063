"""Day 2 provider scenarios A-H through the adapter layer."""
import pytest

from app.enums import ErrorCode, ReviewState
from app.providers.adapters import call_provider
from app.providers.mock_cv import MockCVProvider
from app.providers.mock_nlp import MockNLPProvider, StubMismatchProvider
from app.schemas import ListingInput, VisualEvidence
from app.services.mock_assessment import run_stub_assessment
from tests.conftest import listing_payload


def run(lid, **providers):
    li = ListingInput(**listing_payload(lid))
    return run_stub_assessment(li, providers.get("cv", MockCVProvider()), providers.get("nlp", MockNLPProvider()),
                               providers.get("mm", StubMismatchProvider()))


def statuses(b):
    return {a.name.value: a.status.value for a in b.mismatch_report.attributes}


def test_A_correct():
    b = run("DEMO-LST-001"); assert statuses(b) == {"PRODUCT_TYPE": "MATCH", "COLOR": "MATCH"} and not b.issues


def test_B_color_mismatch():
    assert statuses(run("DEMO-LST-002"))["COLOR"] == "MISMATCH"


def test_C_type_mismatch():
    assert statuses(run("DEMO-LST-003"))["PRODUCT_TYPE"] == "MISMATCH"


def test_D_missing_attribute_not_match():
    assert statuses(run("DEMO-LST-004"))["COLOR"] == "MISSING"


def test_E_low_confidence_undetermined_and_reviewed():
    b = run("DEMO-LST-005"); assert statuses(b)["COLOR"] == "UNDETERMINED" and b.assessment.review_state != ReviewState.READY


@pytest.mark.parametrize("lid,provider,code", [
    ("DEMO-FAIL-CV", "CV", ErrorCode.CV_PROVIDER_UNAVAILABLE),                  # F
    ("DEMO-FAIL-NLP", "NLP", ErrorCode.NLP_PROVIDER_UNAVAILABLE),               # G
    ("DEMO-FAIL-MISMATCH", "MISMATCH", ErrorCode.MISMATCH_PROVIDER_UNAVAILABLE),
    ("DEMO-BAD-ID-CV", "CV", ErrorCode.PROVIDER_OUTPUT_INVALID),                # H listing_id mismatch
    ("DEMO-MALFORMED-CV", "CV", ErrorCode.PROVIDER_OUTPUT_INVALID),             # H invalid confidence via model_construct
    ("DEMO-MALFORMED-NLP", "NLP", ErrorCode.PROVIDER_OUTPUT_INVALID),           # H not an object
])
def test_FGH_failures_route_to_review_with_code(lid, provider, code):
    b = run(lid)
    assert [(i.provider, i.code) for i in b.issues] == [(provider, code)]
    assert b.assessment.review_state != ReviewState.READY
    assert all(a.status.value == "UNDETERMINED" for a in b.mismatch_report.attributes)


def test_unknown_attributes_from_provider():
    b = run("DEMO-UNKNOWN-CV")
    assert b.visual_evidence.type_state.value == "UNKNOWN" and b.assessment.review_state != ReviewState.READY


def test_unavailable_flag_on_provider():
    class Down(MockCVProvider):
        available = False
    b = run("DEMO-LST-001", cv=Down())
    assert b.issues[0].code == ErrorCode.CV_PROVIDER_UNAVAILABLE


def test_adapter_accepts_valid_dict_and_rejects_bad_dict():
    ok, issue = call_provider("CV", MockCVProvider(), lambda: {"listing_id": "L1", "model_version": "v"}, VisualEvidence, "L1")
    assert ok and not issue
    bad, issue = call_provider("CV", MockCVProvider(), lambda: {"listing_id": "L1", "model_version": "v", "type_confidence": 3},
                               VisualEvidence, "L1")
    assert bad is None and issue.code == ErrorCode.PROVIDER_OUTPUT_INVALID


def test_issue_messages_do_not_leak_internals():
    for lid in ["DEMO-FAIL-CV", "DEMO-MALFORMED-CV", "DEMO-BAD-ID-CV"]:
        for i in run(lid).issues:
            assert "simulated" not in i.message and "/" not in i.message and "Traceback" not in i.message


def test_all_stub_outputs_labelled():
    for lid in ["DEMO-LST-001", "DEMO-LST-005", "DEMO-UNKNOWN-CV"]:
        b = run(lid)
        assert b.visual_evidence.provider_meta.is_stub and b.assessment.mode.value == "STUB"
