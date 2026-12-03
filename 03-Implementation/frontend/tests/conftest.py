import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def finding(name, status, reason, severity="NONE", image=None, text=None, conf=0.9):
    return {"name": name, "status": status, "reason_code": reason, "severity": severity,
            "image_value": image, "text_value": text, "confidence": conf}


def assess_payload(findings, state="NEEDS_REVIEW", severity="MAJOR", level="SINGLE_ATTRIBUTE", fixes=(), views=(), issues=()):
    return {
        "mode": "REAL", "banner": "test banner", "review_policy_status": "PROPOSED",
        "assessment": {"review_state": state, "overall_severity": severity, "inconsistency_level": level,
                       "mismatch_report": {"attributes": list(findings)}, "evidence_flags": [],
                       "assessed_at": "2026-12-02T10:00:00Z"},
        "mismatch_report": {"attributes": list(findings)},
        "suggested_fixes": list(fixes), "suggestion_views": list(views), "suggestion_skipped": [],
        "provider_issues": list(issues), "provider_status": {"cv": {"status": "OK"}},
        "execution": {"duration_ms": 12.0, "request_id": "req-1",
                      "steps": [{"name": "cv", "status": "OK"}, {"name": "nlp", "status": "OK"}, {"name": "mismatch", "status": "OK"}]},
        "policy": {"policy_id": "FRS_CANDIDATE", "policy_status": "PROPOSED", "rules_applied": []},
    }


COLOR_FIX = {"suggestion_id": "SUG-1", "field": "COLOR", "original_text": "White handbag", "proposed_text": "Black handbag",
             "reason_code": "COLOR_CONFLICT", "template_id": "T1"}
COLOR_VIEW = {"suggestion_id": "SUG-1", "kind": "REPLACEMENT", "explanation": "Colour word replaced."}


@pytest.fixture
def mismatch_payload():
    return assess_payload(
        [finding("PRODUCT_TYPE", "MATCH", "TYPE_MATCH", image="accessories", text="accessories"),
         finding("COLOR", "MISMATCH", "COLOR_CONFLICT", "MAJOR", image="black", text="white")],
        fixes=[COLOR_FIX], views=[COLOR_VIEW])


@pytest.fixture
def clean_payload():
    return assess_payload(
        [finding("PRODUCT_TYPE", "MATCH", "TYPE_MATCH", image="accessories", text="accessories"),
         finding("COLOR", "MATCH", "COLOR_MATCH", image="black", text="black")],
        state="READY", severity="NONE", level="NONE")
