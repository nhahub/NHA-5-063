import json
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.enums import *  # noqa: F403
from app.schemas import (ListingAssessment, ListingInput, MismatchFinding, MismatchReport, SellerDecision,
                         SourceSpan, SuggestedFix, TextClaims, VisualEvidence)
from tests.conftest import listing_payload

NOW = datetime(2026, 11, 16, tzinfo=timezone.utc)


def test_valid_listing():
    m = ListingInput(**listing_payload())
    assert m.seller_description is None and m.seller_category is None


@pytest.mark.parametrize("kw", [{"seller_title": ""}, {"seller_title": "   "}, {"listing_id": ""}, {"listing_id": "  "},
                                {"product_id": " "}, {"seller_title": "x" * 301}, {"extra_field": 1},
                                {"image_path_or_upload_ref": "../secret.jpg"}, {"image_path_or_upload_ref": "/etc/passwd"},
                                {"image_path_or_upload_ref": "C:\\x.jpg"}, {"listing_id": "bad id!"}])
def test_invalid_listing_rejected(kw):
    with pytest.raises(ValidationError):
        ListingInput(**listing_payload(**kw))


def test_wrong_types_rejected():
    with pytest.raises(ValidationError):
        ListingInput(**listing_payload(seller_title=123))


@pytest.mark.parametrize("v", [-0.1, 1.01, float("nan")])
def test_invalid_confidence_rejected(v):
    with pytest.raises(ValidationError):
        VisualEvidence(listing_id="L1", predicted_type="dress", type_confidence=v, model_version="v")


def test_visual_missing_attributes_are_unknown_not_confirmed():
    v = VisualEvidence(listing_id="L1", model_version="v")
    assert v.type_state == PredictionState.UNKNOWN and v.color_state == PredictionState.UNKNOWN
    v2 = VisualEvidence(listing_id="L1", predicted_type="dress", model_version="v")
    assert v2.type_state == PredictionState.PREDICTED


def test_visual_state_conflicts_rejected():
    with pytest.raises(ValidationError):
        VisualEvidence(listing_id="L1", predicted_type="dress", type_state="UNKNOWN", model_version="v")
    with pytest.raises(ValidationError):
        VisualEvidence(listing_id="L1", type_state="PREDICTED", model_version="v")
    with pytest.raises(ValidationError):
        VisualEvidence(listing_id="L1", type_confidence=0.5, model_version="v")


def test_text_claims_missing_and_arabic():
    t = TextClaims(listing_id="L1", language_tag="ar", claimed_type="dress",
                   source_spans=[SourceSpan(attribute="PRODUCT_TYPE", text="فستان", start=0, end=5)])
    assert t.claimed_color is None
    with pytest.raises(ValidationError):  # no invented evidence
        TextClaims(listing_id="L1", source_spans=[SourceSpan(attribute="COLOR", text="x", start=0, end=1)])


def test_span_order():
    with pytest.raises(ValidationError):
        SourceSpan(attribute="COLOR", text="x", start=5, end=5)


def _f(**kw):
    d = dict(name="COLOR", status="MATCH", reason_code="COLOR_MATCH", severity="NONE", image_value="a", text_value="a")
    d.update(kw)
    return MismatchFinding(**d)


def test_nested_mismatch_validates():
    r = MismatchReport(listing_id="L1", rule_version="r1", attributes=[
        _f(), _f(name="PRODUCT_TYPE", status="MISMATCH", severity="MAJOR", reason_code="TYPE_CONFLICT", text_value="b")])
    assert len(r.attributes) == 2
    with pytest.raises(ValidationError):
        MismatchReport(listing_id="L1", rule_version="r1", attributes=[_f(), _f()])  # duplicate
    with pytest.raises(ValidationError):
        MismatchReport(listing_id="L1", rule_version="r1", attributes=[])


@pytest.mark.parametrize("kw", [
    {"status": "MATCH", "severity": "MAJOR"}, {"status": "MATCH", "text_value": None},
    {"status": "MISMATCH", "severity": "NONE"}, {"status": "MISSING", "text_value": "x"},
    {"status": "MISSING", "text_value": None, "severity": "MAJOR"}, {"status": "UNDETERMINED", "severity": "NONE"},
    {"confidence": 2}, {"reason_code": "lower case"}])
def test_finding_rules(kw):
    with pytest.raises(ValidationError):
        _f(**kw)


def test_absent_claim_is_missing_not_match():
    f = _f(status="MISSING", text_value=None, reason_code="TEXT_CLAIM_ABSENT")
    assert f.status == MismatchStatus.MISSING


def _report(status="MATCH"):
    if status == "MATCH":
        fs = [_f(), _f(name="PRODUCT_TYPE", reason_code="TYPE_MATCH")]
    else:
        fs = [_f(status="UNDETERMINED", severity="UNKNOWN", reason_code="PROVIDER_FAILURE", image_value=None, text_value=None)]
    return MismatchReport(listing_id="L1", rule_version="r", attributes=fs)


def _assess(**kw):
    d = dict(listing_id="L1", mismatch_report=_report(), overall_severity="NONE", inconsistency_level="NONE",
             review_state="READY", assessed_at=NOW, mode="STUB")
    d.update(kw)
    return ListingAssessment(**d)


def test_assessment_ready_ok_and_timestamp_serialises():
    a = _assess()
    assert json.loads(a.model_dump_json())["assessed_at"].endswith("Z") or "+00:00" in a.model_dump_json()


def test_assessment_naive_timestamp_rejected():
    with pytest.raises(ValidationError):
        _assess(assessed_at=datetime(2026, 11, 16))


def test_failure_never_ready():
    with pytest.raises(ValidationError):
        _assess(mismatch_report=_report("UND"), overall_severity="UNKNOWN", review_state="READY")
    with pytest.raises(ValidationError):
        _assess(evidence_flags=["CV_PROVIDER_FAILURE"])
    assert _assess(mismatch_report=_report("UND"), overall_severity="UNKNOWN", review_state="NEEDS_REVIEW")


def test_assessment_listing_id_consistency():
    with pytest.raises(ValidationError):
        _assess(listing_id="OTHER")


def test_suggested_fix():
    f = SuggestedFix(suggestion_id="S1", listing_id="L1", field="COLOR", original_text="Red", proposed_text="Blue",
                     reason_code="COLOR_CONFLICT", template_id="T1")
    assert f.status == SuggestionStatus.PROPOSED  # never pre-accepted
    with pytest.raises(ValidationError):
        SuggestedFix(suggestion_id="S1", listing_id="L1", field="BRAND", original_text="a", proposed_text="b",
                     reason_code="X1", template_id="T1")
    with pytest.raises(ValidationError):
        SuggestedFix(suggestion_id="S1", listing_id="L1", field="COLOR", original_text="a", proposed_text="a",
                     reason_code="X1", template_id="T1")


def _d(**kw):
    d = dict(decision_id="D1", listing_id="L1", suggestion_id="S1", choice="ACCEPT", decided_at=NOW)
    d.update(kw)
    return SellerDecision(**d)


def test_decisions():
    assert _d().edited_text is None and _d(choice="IGNORE")
    assert _d(choice="EDIT", edited_text="New").edited_text == "New"
    for bad in [dict(choice="EDIT"), dict(choice="EDIT", edited_text="  "), dict(choice="ACCEPT", edited_text="x"),
                dict(choice="PUBLISH"), dict(decided_at=datetime(2026, 1, 1))]:
        with pytest.raises(ValidationError):
            _d(**bad)
