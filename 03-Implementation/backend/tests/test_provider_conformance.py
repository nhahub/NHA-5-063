import json
import subprocess
import sys
from pathlib import Path

from app.providers.conformance import check_cv_provider, check_mismatch_provider, check_nlp_provider
from app.providers.mock_cv import MockCVProvider
from app.providers.mock_nlp import MockNLPProvider, StubMismatchProvider
from app.scenarios import SCENARIOS, listing_payload
from app.schemas import ListingInput, MismatchFinding, MismatchReport, VisualEvidence
from app.enums import MismatchStatus, Severity

ROOT = Path(__file__).resolve().parents[1]
LISTINGS = [ListingInput(**listing_payload(s)) for s in SCENARIOS if s["name"] not in ("invalid_provider_payload", "cv_timeout")]


def test_mocks_conform_as_stubs():
    assert check_cv_provider(MockCVProvider(), LISTINGS, expect_real=False, deterministic=True) == []
    assert check_nlp_provider(MockNLPProvider(), LISTINGS, expect_real=False, deterministic=True) == []
    pairs = [(MockCVProvider().predict(l), MockNLPProvider().extract(l)) for l in LISTINGS if not l.listing_id.startswith("DEMO-FAIL")]
    assert check_mismatch_provider(StubMismatchProvider(), pairs, expect_real=False) == []


def test_mocks_rejected_when_a_real_provider_is_expected():
    assert any("is_stub" in v for v in check_cv_provider(MockCVProvider(), LISTINGS[:1], expect_real=True))


def test_templates_conform():
    from examples.adapters.cv_adapter_example import MyCVAdapter
    from examples.adapters.nlp_adapter_example import MyMismatchAdapter, MyNLPAdapter
    assert check_cv_provider(MyCVAdapter(), LISTINGS, deterministic=True) == []
    assert check_nlp_provider(MyNLPAdapter(), LISTINGS, deterministic=True) == []
    pairs = [(MockCVProvider().predict(l), MockNLPProvider().extract(l)) for l in LISTINGS if not l.listing_id.startswith("DEMO-FAIL")]
    assert check_mismatch_provider(MyMismatchAdapter(), pairs) == []


def test_violations_are_detected():
    class WrongId(MockCVProvider):
        def predict(self, li): return VisualEvidence(listing_id="X", model_version="v")
    assert any("listing_id" in v for v in check_cv_provider(WrongId(), LISTINGS[:1], expect_real=False))

    class Raises(MockCVProvider):
        def predict(self, li): raise RuntimeError("boom")
    assert any("ProviderError" in v for v in check_cv_provider(Raises(), LISTINGS[:1], expect_real=False))

    class Flaky(MockCVProvider):
        n = 0
        def predict(self, li):
            Flaky.n += 1
            return VisualEvidence(listing_id=li.listing_id, predicted_type="dress", type_confidence=0.5 + 0.01 * Flaky.n, model_version="v")
    assert any("non-deterministic" in v for v in check_cv_provider(Flaky(), LISTINGS[:1], expect_real=False, deterministic=True))

    class Optimistic(StubMismatchProvider):     # reports MATCH although the text made no claim -> schema forbids MATCH w/o text_value
        def compare(self, v, t):
            return MismatchReport.model_construct(listing_id=v.listing_id, rule_version="x", provider_meta=None, attributes=[
                MismatchFinding.model_construct(name=n, status=MismatchStatus.MATCH, reason_code="X1", severity=Severity.NONE,
                                                confidence=None, image_value="a", text_value="a") for n in ("PRODUCT_TYPE", "COLOR")])
    t4 = ListingInput(**listing_payload(next(s for s in SCENARIOS if s["id"] == "D")))
    pair = [(MockCVProvider().predict(t4), MockNLPProvider().extract(t4))]
    assert check_mismatch_provider(Optimistic(), pair, expect_real=False)


def _run(*args):
    return subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True)


def test_check_provider_script():
    assert _run("scripts/check_provider.py", "cv", "examples.adapters.cv_adapter_example:MyCVAdapter").returncode == 0
    assert _run("scripts/check_provider.py", "nlp", "app.providers.mock_nlp:MockNLPProvider", "--stub").returncode == 0
    assert _run("scripts/check_provider.py", "cv", "app.providers.mock_cv:MockCVProvider").returncode == 1


def test_scenario_script_and_published_scenarios_file():
    r = _run("scripts/run_scenarios.py")
    n = len(SCENARIOS)
    assert r.returncode == 0 and f"{n}/{n}" in r.stdout
    data = json.loads((ROOT / "examples" / "scenarios_day3.json").read_text(encoding="utf-8"))
    assert len(data["scenarios"]) == n and "STUB" in data["mode"]
    for s in data["scenarios"]:
        assert s["actual"]["mismatch_statuses"]["COLOR"] == s["expect"]["color"] and s["actual"]["provider_issues"] == s["expect"]["issues"]


def test_check_repository_script():
    r = _run("scripts/check_repository.py")
    assert r.returncode == 0 and "PASS ordering/paging" in r.stdout
