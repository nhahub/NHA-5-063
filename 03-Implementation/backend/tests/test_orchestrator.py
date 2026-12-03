"""Day 3 — AssessmentOrchestrator tests (no HTTP server). Contract invariants vs provisional routing are separated."""
import threading
import time
from datetime import datetime, timezone

import pytest

from app.config import CONSERVATIVE_ALT_POLICY, ReviewPolicy
from app.enums import ErrorCode, MismatchStatus, ReviewState, RuleCategory
from app.providers.mock_cv import MockCVProvider
from app.providers.mock_nlp import MockNLPProvider, StubMismatchProvider
from app.scenarios import SCENARIOS, check_scenario, listing_payload, run_scenario
from app.schemas import ListingInput, ListingAssessment, MismatchReport, TextClaims, VisualEvidence
from app.services.orchestrator import AssessmentOrchestrator, InvalidListingError

NOW = datetime(2026, 11, 18, tzinfo=timezone.utc)


def orch(**kw):
    return AssessmentOrchestrator(kw.pop("cv", MockCVProvider()), kw.pop("nlp", MockNLPProvider()),
                                  kw.pop("mm", StubMismatchProvider()), clock=lambda: NOW, **kw)


def L(lid="DEMO-LST-001", **kw):
    return ListingInput(listing_id=lid, product_id="P", image_path_or_upload_ref="upload://x", seller_title="DEMO Blue Summer Dress", **kw)


# ---- all scenarios -------------------------------------------------------------------------
@pytest.mark.parametrize("sc", SCENARIOS, ids=[s["id"] + "_" + s["name"] for s in SCENARIOS])
def test_scenario_contract_part(sc):
    """CONTRACT: statuses, issue codes, flags, language — independent of Q-01/Q-02."""
    r = run_scenario(sc, clock=lambda: NOW)
    failures = [f for f in check_scenario(sc, r) if not f.startswith("[PROVISIONAL]")]
    assert not failures, failures
    assert r.mode.value == "STUB" and r.assessment.mode.value == "STUB"
    assert r.assessment.listing_id == r.mismatch_report.listing_id == sc["listing_id"]
    ListingAssessment.model_validate(r.assessment.model_dump())          # schema-valid
    # approved invariants: anything uncertain / failed / mismatching is never READY
    statuses = {a.status for a in r.mismatch_report.attributes}
    if r.issues or MismatchStatus.UNDETERMINED in statuses or MismatchStatus.MISMATCH in statuses:
        assert r.assessment.review_state != ReviewState.READY


@pytest.mark.provisional_policy
@pytest.mark.parametrize("sc", SCENARIOS, ids=[s["id"] for s in SCENARIOS])
def test_scenario_provisional_review_state(sc):
    """PROVISIONAL: review_state under INTERIM-PROPOSED-0. Revise (don't defend) when Q-01/Q-02 are decided."""
    r = run_scenario(sc, clock=lambda: NOW)
    assert r.assessment.review_state.value == sc["expect"]["provisional_review_state"]


def test_unknown_never_becomes_a_match():
    for lid in ("DEMO-LST-008", "DEMO-UNKNOWN-CV"):            # unknown product type / unknown+unavailable evidence
        r = orch().assess(L(lid))
        st = {a.name.value: a.status for a in r.mismatch_report.attributes}
        assert st["PRODUCT_TYPE"] == MismatchStatus.UNDETERMINED
        assert r.assessment.review_state != ReviewState.READY
    r = orch().assess(L("DEMO-LST-005"))                         # low-confidence evidence
    assert all(a.status == MismatchStatus.UNDETERMINED for a in r.mismatch_report.attributes)


def test_description_is_unused_by_mvp():
    a = orch().assess(L("DEMO-LST-007"))
    b = orch().assess(L("DEMO-LST-007", seller_description="Completely different text about a red coat."))
    assert a.assessment == b.assessment and a.mismatch_report == b.mismatch_report


def test_deterministic():
    x = orch(timer=lambda: 0.0).assess(L("DEMO-LST-002"), request_id="r")
    y = orch(timer=lambda: 0.0).assess(L("DEMO-LST-002"), request_id="r")
    assert x.assessment == y.assessment and x.steps == y.steps and x.duration_ms == y.duration_ms == 0.0


# ---- sequencing / DI -------------------------------------------------------------------------
class SpyCV(MockCVProvider):
    def __init__(self, log): self.log = log
    def predict(self, li): self.log.append(("cv", threading.current_thread().name)); return super().predict(li)


class SpyNLP(MockNLPProvider):
    def __init__(self, log): self.log = log
    def extract(self, li): self.log.append(("nlp", threading.current_thread().name)); return super().extract(li)


class SpyMM(StubMismatchProvider):
    def __init__(self, log): self.log = log
    def compare(self, v, t):
        assert isinstance(v, VisualEvidence) and isinstance(t, TextClaims)   # receives VALIDATED contract objects
        self.log.append(("mismatch", None)); return super().compare(v, t)


def test_call_sequence_and_injection():
    log = []
    r = orch(cv=SpyCV(log), nlp=SpyNLP(log), mm=SpyMM(log)).assess(L())
    kinds = [k for k, _ in log]
    assert sorted(kinds[:2]) == ["cv", "nlp"] and kinds[2] == "mismatch" and len(kinds) == 3   # mismatch only after both
    assert [s.name for s in r.steps] == ["validate_input", "cv", "nlp", "mismatch", "policy", "suggestions"]   # Day 4 added the suggestions step
    assert all(s.status == "OK" for s in r.steps)


def test_mismatch_not_called_when_evidence_missing():
    log = []
    r = orch(cv=SpyCV(log), nlp=SpyNLP(log), mm=SpyMM(log)).assess(L("DEMO-FAIL-CV"))
    assert "mismatch" not in [k for k, _ in log]
    assert [s.status for s in r.steps if s.name == "mismatch"] == ["SKIPPED"]
    assert r.provider_status["mismatch"]["status"] == "NOT_RUN" and r.provider_status["cv"]["status"] == "FAILED"


def test_cv_and_nlp_run_concurrently():
    class SlowCV(MockCVProvider):
        def predict(self, li): time.sleep(0.2); return super().predict(li)
    class SlowNLP(MockNLPProvider):
        def extract(self, li): time.sleep(0.2); return super().extract(li)
    t = time.perf_counter(); orch(cv=SlowCV(), nlp=SlowNLP()).assess(L()); elapsed = time.perf_counter() - t
    assert elapsed < 0.38   # sequential would be >= 0.4 s


# ---- failure / timeout -------------------------------------------------------------------------
def test_timeout_is_bounded_and_reported():
    t = time.perf_counter()
    r = orch(timeout=0.05).assess(L("DEMO-SLOW-CV"))
    assert time.perf_counter() - t < 0.25
    assert [i.code for i in r.issues] == [ErrorCode.CV_PROVIDER_TIMEOUT] and r.assessment.review_state != ReviewState.READY
    assert "CV_PROVIDER_TIMEOUT" in r.assessment.evidence_flags


def test_nlp_timeout():
    class SlowNLP(MockNLPProvider):
        def extract(self, li): time.sleep(0.3); return super().extract(li)
    r = orch(nlp=SlowNLP(), timeout=0.05).assess(L())
    assert [i.code for i in r.issues] == [ErrorCode.NLP_PROVIDER_TIMEOUT]


def test_partial_evidence_is_kept_and_marked():
    r = orch().assess(L("DEMO-FAIL-NLP"))
    assert r.visual_evidence is not None and r.text_claims is None           # safe partial evidence retained
    assert "NLP_PROVIDER_FAILURE" in r.assessment.evidence_flags
    assert all(a.status == MismatchStatus.UNDETERMINED for a in r.mismatch_report.attributes)   # not a product mismatch


def test_provider_failure_differs_from_genuine_mismatch():
    fail = orch().assess(L("DEMO-FAIL-CV")); mism = orch().assess(L("DEMO-LST-002"))
    assert fail.issues and not mism.issues
    assert any(a.status == MismatchStatus.MISMATCH for a in mism.mismatch_report.attributes)
    assert not any(a.status == MismatchStatus.MISMATCH for a in fail.mismatch_report.attributes)


def test_mismatch_provider_failure():
    r = orch().assess(L("DEMO-FAIL-MISMATCH"))
    assert [i.code for i in r.issues] == [ErrorCode.MISMATCH_PROVIDER_UNAVAILABLE] and r.assessment.review_state != ReviewState.READY


def test_mismatch_provider_wrong_listing_id():
    class Bad(StubMismatchProvider):
        def compare(self, v, t):
            return MismatchReport(listing_id="OTHER", attributes=super().compare(v, t).attributes, rule_version="x")
    r = orch(mm=Bad()).assess(L())
    assert [i.code for i in r.issues] == [ErrorCode.PROVIDER_OUTPUT_INVALID]


def test_unsupported_category_downgraded_only_when_configured():
    free = orch().assess(L("DEMO-UNSUPPORTED-TYPE"))
    assert {a.name.value: a.status.value for a in free.mismatch_report.attributes}["PRODUCT_TYPE"] == "MISMATCH"
    r = orch(supported_product_types=["dress"]).assess(L("DEMO-UNSUPPORTED-TYPE"))
    assert r.unsupported_type_downgraded and r.visual_evidence.type_state.value == "UNKNOWN"
    assert r.visual_evidence.predicted_type is None and "UNSUPPORTED_PRODUCT_TYPE" in r.visual_evidence.image_flags
    assert {a.name.value: a.status.value for a in r.mismatch_report.attributes}["PRODUCT_TYPE"] == "UNDETERMINED"


def test_orchestrator_revalidates_listing():
    bad = ListingInput.model_construct(listing_id=" ", product_id="P", image_path_or_upload_ref="../x", seller_title="")
    with pytest.raises(InvalidListingError):
        orch().assess(bad)


def test_no_internal_details_in_issues_or_flags():
    for lid in ("DEMO-FAIL-CV", "DEMO-MALFORMED-CV", "DEMO-BAD-ID-CV", "DEMO-FAIL-NLP"):
        r = orch().assess(L(lid))
        blob = repr([i.message for i in r.issues]) + repr(r.assessment.evidence_flags)
        assert "simulated" not in blob and "Traceback" not in blob and "/home" not in blob


# ---- policy.evaluate ---------------------------------------------------------------------------
def test_evaluate_reports_rule_categories():
    r = orch().assess(L("DEMO-LST-002"))
    cats = {x.rule_id: x.category for x in r.decision.rules_applied}
    assert cats["INV-MISMATCH-NEVER-READY"] == RuleCategory.APPROVED_INVARIANT
    assert cats["Q-01-SINGLE-MAJOR"] == RuleCategory.UNRESOLVED
    r = orch().assess(L("DEMO-LST-009"))
    assert {x.rule_id: x.category for x in r.decision.rules_applied}["PROV-IMAGE-QUALITY-FLAG-TO-REVIEW"] == RuleCategory.PROVISIONAL
    assert r.decision.policy_status == "PROPOSED"


@pytest.mark.provisional_policy
def test_policy_alternative_changes_outcome_without_code_change():
    assert orch(policy=CONSERVATIVE_ALT_POLICY).assess(L("DEMO-LST-006")).assessment.review_state == ReviewState.HIGH_PRIORITY
    assert orch().assess(L("DEMO-LST-006")).assessment.review_state == ReviewState.NEEDS_REVIEW
    assert orch(policy=CONSERVATIVE_ALT_POLICY).assess(L("DEMO-LST-004")).assessment.review_state == ReviewState.NEEDS_REVIEW


def test_policy_never_ready_even_with_permissive_config():
    permissive = ReviewPolicy(single_major_routes_to=ReviewState.READY, multiple_major_routes_to=ReviewState.READY,
                              uncertain_routes_to=ReviewState.READY, missing_claim_routes_to=ReviewState.READY)
    for lid in ("DEMO-LST-002", "DEMO-LST-006", "DEMO-LST-005", "DEMO-FAIL-CV", "DEMO-LST-009"):
        assert orch(policy=permissive).assess(L(lid)).assessment.review_state != ReviewState.READY
