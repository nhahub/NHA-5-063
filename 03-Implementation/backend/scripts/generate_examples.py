"""Deterministically (re)generates examples/*.json from the stub flow.
Run from backend/:  python scripts/generate_examples.py   (use --check to verify without writing)"""
from __future__ import annotations

import json
import os
import sys

os.environ.setdefault("SMARTLISTING_LOG", "off")
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.enums import CONTRACT_VERSION, AttributeName, DecisionChoice  # noqa: E402
from app.providers.mock_cv import MockCVProvider  # noqa: E402
from app.providers.mock_nlp import MockNLPProvider, StubMismatchProvider  # noqa: E402
from app.schemas import ListingInput, SellerDecision, SuggestedFix  # noqa: E402
from app.services.mock_assessment import run_stub_assessment  # noqa: E402

NOW = datetime(2026, 11, 16, 10, 0, 0, tzinfo=timezone.utc)
EX = ROOT / "examples"

LISTINGS = {  # synthetic demonstration values only
    "DEMO-LST-001": "DEMO Blue Summer Dress",
    "DEMO-LST-002": "DEMO Red Summer Dress",
    "DEMO-LST-003": "DEMO Blue Canvas Sneakers",
    "DEMO-LST-004": "DEMO Summer Dress",
    "DEMO-LST-005": "DEMO Blue Summer Dress (blurry photo)",
    "DEMO-UNKNOWN-CV": "DEMO Summer Dress (unknown visual evidence)",
    "DEMO-FAIL-CV": "DEMO Blue Summer Dress (CV unavailable)",
    "DEMO-FAIL-NLP": "DEMO Blue Summer Dress (NLP unavailable)",
    "DEMO-BAD-ID-CV": "DEMO Blue Summer Dress (invalid provider output)",
}
SCENARIO_NAMES = {
    "DEMO-LST-001": "image_and_title_agree", "DEMO-LST-002": "color_disagreement",
    "DEMO-LST-003": "product_type_disagreement", "DEMO-LST-004": "missing_color_claim",
    "DEMO-LST-005": "low_confidence_visual_evidence",
    "DEMO-UNKNOWN-CV": "unknown_unavailable_visual_evidence", "DEMO-FAIL-CV": "cv_provider_unavailable",
    "DEMO-FAIL-NLP": "nlp_provider_unavailable", "DEMO-BAD-ID-CV": "invalid_provider_output",
}
PROVISIONAL = [
    "enum spellings (Severity, MismatchStatus, ReviewState, InconsistencyLevel, PredictionState)",
    "ListingInput.seller_description optional-vs-required", "all string length bounds",
    "reason_code / flag vocabularies", "status<->severity coupling in MismatchFinding",
    "Q-01 / Q-02 review routing (interim policy INTERIM-PROPOSED-0)",
]


CHANGELOG = [
    "2026-11-19-r3 (Day 4): NO schema changes. SuggestedFix examples are now produced by SuggestedFixEngine (content-derived ids); "
    "additive API fields (suggestion_views, suggestion_skipped, suggestion_issues, suggestion_policy, queue paging/sort); scenarios R-X.",
    "2026-11-18-r2 (Day 3): NO schema changes. Additive API metadata (execution, provider_status, policy, request_id), "
    "scenarios A-Q (examples/scenarios_day3.json), orchestrator/ReviewPolicy.evaluate, repository ordering semantics (PROPOSED).",
    "2026-11-17-r1 (Day 2): NO schema field/enum changes. Added: scenarios F/G/H + unknown/unavailable visual evidence, "
    "invalid_examples for SellerDecision and VisualEvidence, examples/api/*, ErrorCode enum (API layer only).",
    "1.0.0-draft (Day 1): initial proposal.",
]


def api_examples() -> dict[str, object]:
    from fastapi.testclient import TestClient
    from app.main import create_app
    app = create_app(clock=lambda: NOW, timer=lambda: 0.0)  # frozen timer => durations 0.0 in examples only
    c = TestClient(app, raise_server_exceptions=False, headers={"X-Request-ID": "demo-req-0001"})
    out: dict[str, object] = {}
    req = j(listing("DEMO-LST-002"))
    out["api/assess_request.json"] = req
    out["api/assess_response_stub.json"] = c.post("/assess", json=req).json()
    out["api/assess_response_cv_unavailable.json"] = c.post("/assess", json=j(listing("DEMO-FAIL-CV"))).json()
    c.post("/assess", json=j(listing("DEMO-LST-001")))
    out["api/review_queue_response.json"] = c.get("/review-queue").json()
    out["api/health_response.json"] = c.get("/health").json()
    out["api/error_422_invalid_listing.json"] = c.post("/assess", json={**req, "seller_title": "", "listing_id": " "}).json()
    out["api/error_404_listing_not_found.json"] = c.get("/listings/NO-SUCH-LISTING").json()
    first = out["api/assess_response_stub.json"]["suggested_fixes"][0]["suggestion_id"]
    dec = files_decision(req["listing_id"], first)
    out["api/decision_request.json"] = dec
    out["api/error_501_decision_not_persisted.json"] = c.post(f"/listings/{req['listing_id']}/decisions", json=dec).json()
    out["api/error_422_invalid_decision.json"] = c.post(f"/listings/{req['listing_id']}/decisions",
                                                        json={**dec, "edited_text": None}).json()
    return out


def day3_scenarios() -> dict:
    from app.scenarios import SCENARIOS, listing_payload, run_scenario
    items = []
    for sc in SCENARIOS:
        r = run_scenario(sc, clock=lambda: NOW, timer=lambda: 0.0)
        items.append({"id": sc["id"], "name": sc["name"], "listing_input": listing_payload(sc),
                      "orchestrator_config": sc.get("config", {}), "expect": sc["expect"],
                      "actual": {"suggestions": [{"field": f.field.value, "template_id": f.template_id, "proposed_text": f.proposed_text} for f in r.suggested_fixes],
                                 "suggestion_skip_codes": sorted({x.code.value for x in r.suggestion_skipped}),
                                 "mismatch_statuses": {a.name.value: a.status.value for a in r.mismatch_report.attributes},
                                 "review_state": r.assessment.review_state.value,
                                 "evidence_flags": r.assessment.evidence_flags,
                                 "provider_issues": [i.code.value for i in r.issues],
                                 "assessment": j(r.assessment)}})
    return {"contract_version": CONTRACT_VERSION, "mode": "STUB - synthetic fixtures; plumbing only, no model accuracy",
            "note": "expect.provisional_review_state reflects INTERIM policy (Q-01/Q-02/missing-claim OPEN) and must be revised, not defended, if the team decides otherwise.",
            "scenarios": items}


def files_decision(lid: str, sid: str) -> dict:
    d = SellerDecision(decision_id="DEMO-DEC-002", listing_id=lid, suggestion_id=sid,
                       choice=DecisionChoice.EDIT, edited_text="DEMO Navy Blue Summer Dress", decided_at=NOW)
    return j(d)


def listing(lid: str) -> ListingInput:
    n = lid[-3:]
    return ListingInput(listing_id=lid, product_id=f"DEMO-PROD-{n}", image_path_or_upload_ref=f"upload://demo/{lid}.jpg",
                        seller_title=LISTINGS[lid], seller_description=None, seller_category=None)


def bundle(lid: str):
    return run_stub_assessment(listing(lid), MockCVProvider(), MockNLPProvider(), StubMismatchProvider(), now=NOW)


def j(model):
    return None if model is None else json.loads(model.model_dump_json())


def build() -> dict[str, object]:
    out: dict[str, object] = {}
    lid = "DEMO-LST-002"
    b = bundle(lid)
    fix = next(f for f in b.suggested_fixes if f.field == AttributeName.COLOR)   # Day 4: produced by SuggestedFixEngine
    dec = SellerDecision(decision_id="DEMO-DEC-002", listing_id=lid, suggestion_id=fix.suggestion_id,
                         choice=DecisionChoice.EDIT, edited_text="DEMO Navy Blue Summer Dress", decided_at=NOW)
    files = {
        "sample_listing.json": j(listing(lid)),
        "sample_visual_evidence.json": j(b.visual_evidence),
        "sample_text_claims.json": j(b.text_claims),
        "sample_mismatch_report.json": j(b.mismatch_report),
        "sample_assessment.json": j(b.assessment),
        "sample_suggested_fix.json": j(fix),
        "sample_seller_decision.json": j(dec),
    }
    invalid = {"listing_id": "  ", "product_id": "DEMO-PROD-X", "image_path_or_upload_ref": "../../etc/passwd",
               "seller_title": ""}
    scenarios = {}
    for l, name in SCENARIO_NAMES.items():
        bb = bundle(l)
        scenarios[name] = {"listing": j(listing(l)), "visual_evidence": j(bb.visual_evidence),
                           "text_claims": j(bb.text_claims), "mismatch_report": j(bb.mismatch_report),
                           "assessment": j(bb.assessment),
                           "provider_issues": [{"provider": i.provider, "code": i.code.value} for i in bb.issues]}
    scenarios["edit_seller_decision"] = {"listing_id": lid, "suggested_fix": files["sample_suggested_fix.json"],
                                         "seller_decision": files["sample_seller_decision.json"]}
    contract = {
        "contract_version": CONTRACT_VERSION, "status": "DRAFT / PROPOSED - not team- or supervisor-approved",
        "mode": "STUB - synthetic demonstration values, not dataset records, not model output",
        "provisional": PROVISIONAL,
        "examples": {k: files[f] for k, f in [
            ("ListingInput", "sample_listing.json"), ("VisualEvidence", "sample_visual_evidence.json"),
            ("TextClaims", "sample_text_claims.json"), ("MismatchReport", "sample_mismatch_report.json"),
            ("ListingAssessment", "sample_assessment.json"), ("SuggestedFix", "sample_suggested_fix.json"),
            ("SellerDecision", "sample_seller_decision.json")]},
        "scenarios": scenarios,
        "invalid_examples": {
            "ListingInput": {"payload": invalid, "expected": "rejected (blank listing_id, '..' path, empty title)"},
            "SellerDecision": {"payload": {**files["sample_seller_decision.json"], "edited_text": None},
                               "expected": "rejected (EDIT requires edited_text)"},
            "VisualEvidence": {"payload": {"listing_id": lid, "predicted_type": "dress", "type_confidence": 1.5,
                                           "model_version": "STUB-CV-0"}, "expected": "rejected (confidence > 1)"},
        },
        "revision": "2026-11-19-r3",
        "changelog": CHANGELOG,
    }
    out["contract.json"] = contract
    out.update(files)
    out.update(api_examples())
    out["scenarios_day3.json"] = day3_scenarios()
    out["sample_invalid_listing_input.json"] = invalid
    return out


def main() -> int:
    check = "--check" in sys.argv
    bad = 0
    for name, data in build().items():
        text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
        p = EX / name
        if check:
            if not p.exists() or p.read_text(encoding="utf-8") != text:
                print("DRIFT:", name); bad += 1
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8"); print("wrote", p.relative_to(ROOT))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
