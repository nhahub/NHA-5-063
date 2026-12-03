import json
import subprocess
import sys
from pathlib import Path

import pytest

from app.enums import CONTRACT_VERSION
from app.schemas import SEVEN_SCHEMAS, ListingInput
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples"
FILES = {"ListingInput": "sample_listing.json", "VisualEvidence": "sample_visual_evidence.json",
         "TextClaims": "sample_text_claims.json", "MismatchReport": "sample_mismatch_report.json",
         "ListingAssessment": "sample_assessment.json", "SuggestedFix": "sample_suggested_fix.json",
         "SellerDecision": "sample_seller_decision.json"}
contract = json.loads((EX / "contract.json").read_text(encoding="utf-8"))


def test_exactly_seven_schemas():
    assert set(SEVEN_SCHEMAS) == set(FILES) and len(SEVEN_SCHEMAS) == 7


@pytest.mark.parametrize("name", FILES)
def test_example_parses_and_roundtrips(name):
    data = json.loads((EX / FILES[name]).read_text(encoding="utf-8"))
    assert data == contract["examples"][name]
    m = SEVEN_SCHEMAS[name].model_validate(data)
    assert json.loads(m.model_dump_json()) == data                      # JSON round trip
    assert SEVEN_SCHEMAS[name].model_validate_json(m.model_dump_json()) == m


def test_consistent_listing_id_across_examples():
    assert {contract["examples"][n]["listing_id"] for n in FILES} == {"DEMO-LST-002"}


def test_version_and_public_field_names():
    assert contract["contract_version"] == CONTRACT_VERSION == "1.0.0-draft"
    for name, model in SEVEN_SCHEMAS.items():
        assert set(contract["examples"][name]) <= set(model.model_fields)


def test_required_scenarios_present_and_valid():
    sc = contract["scenarios"]
    for k in ["image_and_title_agree", "color_disagreement", "product_type_disagreement", "missing_color_claim",
              "low_confidence_visual_evidence", "edit_seller_decision"]:
        assert k in sc
    def st(s, n): return {a["name"]: a["status"] for a in sc[s]["mismatch_report"]["attributes"]}[n]
    assert st("image_and_title_agree", "COLOR") == "MATCH"
    assert st("color_disagreement", "COLOR") == "MISMATCH"
    assert st("product_type_disagreement", "PRODUCT_TYPE") == "MISMATCH"
    assert st("missing_color_claim", "COLOR") == "MISSING"
    assert st("low_confidence_visual_evidence", "COLOR") == "UNDETERMINED"
    assert sc["low_confidence_visual_evidence"]["assessment"]["review_state"] != "READY"
    assert sc["edit_seller_decision"]["seller_decision"]["choice"] == "EDIT"


def test_invalid_listing_example_rejected():
    with pytest.raises(ValidationError):
        ListingInput.model_validate(json.loads((EX / "sample_invalid_listing_input.json").read_text(encoding="utf-8")))


def test_examples_are_stable_and_deterministic():
    r = subprocess.run([sys.executable, "scripts/generate_examples.py", "--check"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_stub_labelled_everywhere():
    assert "STUB" in contract["mode"]
    for n in ("VisualEvidence", "TextClaims", "MismatchReport"):
        assert contract["examples"][n]["provider_meta"]["is_stub"] is True
    assert contract["examples"]["ListingAssessment"]["mode"] == "STUB"
