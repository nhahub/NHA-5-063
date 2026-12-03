"""Deterministic integration scenarios A-Q (synthetic data, STUB providers). Used by tests, scripts/run_scenarios.py
and Member 6. `expect` has two kinds of fields:
  contract   -> must hold under ANY policy (statuses, issue codes, never-READY invariants)
  provisional-> `review_state` under INTERIM-PROPOSED-0 (Q-01/Q-02/missing-claim OPEN) — revise when the team decides.
Nothing here measures model accuracy; real CV/NLP behaviour is unverified."""
from __future__ import annotations

from typing import Any, Optional

# Each: id, listing_id, title, description, config (orchestrator kwargs), expect
SCENARIOS: list[dict[str, Any]] = [
    dict(id="A", name="correct_listing", listing_id="DEMO-LST-001", title="DEMO Blue Summer Dress",
         expect=dict(suggestions=[], type="MATCH", color="MATCH", issues=[], provisional_review_state="READY")),
    dict(id="B", name="product_type_mismatch", listing_id="DEMO-LST-003", title="DEMO Blue Canvas Sneakers",
         expect=dict(suggestions=[("PRODUCT_TYPE", "REVIEW_NOTE")], type="MISMATCH", color="MATCH", issues=[], provisional_review_state="NEEDS_REVIEW")),
    dict(id="C", name="color_mismatch", listing_id="DEMO-LST-002", title="DEMO Red Summer Dress",
         expect=dict(suggestions=[("COLOR", "REPLACEMENT")], type="MATCH", color="MISMATCH", issues=[], provisional_review_state="NEEDS_REVIEW")),
    dict(id="D", name="missing_color_claim", listing_id="DEMO-LST-004", title="DEMO Summer Dress",
         expect=dict(suggestions=[], type="MATCH", color="MISSING", issues=[], provisional_review_state="READY")),
    dict(id="E", name="missing_product_type_claim", listing_id="DEMO-LST-010", title="DEMO Blue Summer",
         expect=dict(suggestions=[], type="MISSING", color="MATCH", issues=[], provisional_review_state="READY")),
    dict(id="F", name="low_confidence_visual", listing_id="DEMO-LST-005", title="DEMO Blue Summer Dress (blurry photo)",
         expect=dict(suggestions=[], type="UNDETERMINED", color="UNDETERMINED", issues=[], provisional_review_state="NEEDS_REVIEW")),
    dict(id="G", name="unknown_product_type", listing_id="DEMO-LST-008", title="DEMO Blue Summer Dress",
         expect=dict(suggestions=[], type="UNDETERMINED", color="MATCH", issues=[], provisional_review_state="NEEDS_REVIEW")),
    dict(id="H", name="blurry_image_flag", listing_id="DEMO-LST-009", title="DEMO Blue Summer Dress",
         expect=dict(suggestions=[], type="MATCH", color="MATCH", issues=[], provisional_review_state="NEEDS_REVIEW",
                     flags=["IMAGE_BLURRY"])),
    dict(id="I", name="cv_provider_unavailable", listing_id="DEMO-FAIL-CV", title="DEMO Blue Summer Dress",
         expect=dict(suggestions=[], type="UNDETERMINED", color="UNDETERMINED", issues=["CV_PROVIDER_UNAVAILABLE"],
                     provisional_review_state="NEEDS_REVIEW")),
    dict(id="J", name="nlp_provider_unavailable", listing_id="DEMO-FAIL-NLP", title="DEMO Blue Summer Dress",
         expect=dict(suggestions=[], type="UNDETERMINED", color="UNDETERMINED", issues=["NLP_PROVIDER_UNAVAILABLE"],
                     provisional_review_state="NEEDS_REVIEW")),
    dict(id="K", name="invalid_provider_payload", listing_id="DEMO-MALFORMED-CV", title="DEMO Blue Summer Dress",
         expect=dict(suggestions=[], type="UNDETERMINED", color="UNDETERMINED", issues=["PROVIDER_OUTPUT_INVALID"],
                     provisional_review_state="NEEDS_REVIEW")),
    dict(id="L", name="multiple_mismatches", listing_id="DEMO-LST-006", title="DEMO Red Canvas Sneakers",
         expect=dict(suggestions=[("COLOR", "REVIEW_NOTE"), ("PRODUCT_TYPE", "REVIEW_NOTE")], type="MISMATCH", color="MISMATCH", issues=[], provisional_review_state="NEEDS_REVIEW",
                     inconsistency="MULTI_ATTRIBUTE")),
    dict(id="M", name="description_present_unused", listing_id="DEMO-LST-007", title="DEMO Blue Summer Dress",
         description="Synthetic seller description (unused by the MVP; no title-description matching).",
         expect=dict(suggestions=[], type="MATCH", color="MATCH", issues=[], provisional_review_state="READY")),
    dict(id="N", name="arabic_title", listing_id="DEMO-AR-001", title="فستان أزرق صيفي",
         expect=dict(suggestions=[], type="MATCH", color="MATCH", issues=[], provisional_review_state="READY", language="ar")),
    dict(id="O", name="english_title", listing_id="DEMO-LST-001", title="DEMO Blue Summer Dress",
         expect=dict(suggestions=[], type="MATCH", color="MATCH", issues=[], provisional_review_state="READY", language="en")),
    dict(id="P", name="unsupported_category", listing_id="DEMO-UNSUPPORTED-TYPE", title="DEMO Blue Summer Dress",
         config=dict(supported_product_types=["dress", "sneakers"]),
         expect=dict(suggestions=[], type="UNDETERMINED", color="MATCH", issues=[], provisional_review_state="NEEDS_REVIEW",
                     flags=["IMAGE_UNSUPPORTED_PRODUCT_TYPE"])),
    dict(id="Q", name="cv_timeout", listing_id="DEMO-SLOW-CV", title="DEMO Blue Summer Dress",
         config=dict(timeout=0.05),
         expect=dict(suggestions=[], type="UNDETERMINED", color="UNDETERMINED", issues=["CV_PROVIDER_TIMEOUT"],
                     provisional_review_state="NEEDS_REVIEW")),
    # ---- Day 4: suggestion scenarios -----------------------------------------------------------------------
    dict(id="R", name="type_mismatch_black_shirt", listing_id="DEMO-LST-012", title="DEMO Black Shirt",
         expect=dict(suggestions=[("PRODUCT_TYPE", "REVIEW_NOTE")], type="MISMATCH", color="MATCH", issues=[],
                     provisional_review_state="NEEDS_REVIEW", skip_codes=["REPLACEMENT_POLICY_DISABLED"])),
    dict(id="S", name="missing_color_observed_no_suggestion", listing_id="DEMO-LST-013", title="DEMO Cotton T-Shirt",
         expect=dict(suggestions=[], type="MATCH", color="MISSING", issues=[], provisional_review_state="READY",
                     skip_codes=["MISSING_CLAIM_OBSERVED"])),
    dict(id="T", name="low_confidence_mismatch_no_suggestion", listing_id="DEMO-LST-014", title="DEMO Red Summer Dress",
         expect=dict(suggestions=[], type="MATCH", color="MISMATCH", issues=[], provisional_review_state="NEEDS_REVIEW",
                     skip_codes=["LOW_CONFIDENCE"])),
    dict(id="U", name="arabic_color_replacement", listing_id="DEMO-AR-002", title="فستان أحمر صيفي",
         expect=dict(suggestions=[("COLOR", "REPLACEMENT")], type="MATCH", color="MISMATCH", issues=[],
                     provisional_review_state="NEEDS_REVIEW", language="ar", proposed_titles={"COLOR": "فستان أزرق صيفي"})),
    dict(id="V", name="unicode_title_replacement", listing_id="DEMO-UNI-001", title="Café 👗 Red Dress",
         expect=dict(suggestions=[("COLOR", "REPLACEMENT")], type="MATCH", color="MISMATCH", issues=[],
                     provisional_review_state="NEEDS_REVIEW", proposed_titles={"COLOR": "Café 👗 Blue Dress"})),
    dict(id="W", name="multiple_occurrences_review_note", listing_id="DEMO-LST-011", title="DEMO Red Red Dress",
         expect=dict(suggestions=[("COLOR", "REVIEW_NOTE")], type="MATCH", color="MISMATCH", issues=[],
                     provisional_review_state="NEEDS_REVIEW", skip_codes=["AMBIGUOUS_SOURCE_SPANS"])),
    dict(id="X", name="color_replacement_english", listing_id="DEMO-LST-002", title="DEMO Red Summer Dress",
         expect=dict(suggestions=[("COLOR", "REPLACEMENT")], type="MATCH", color="MISMATCH", issues=[],
                     provisional_review_state="NEEDS_REVIEW", proposed_titles={"COLOR": "DEMO Blue Summer Dress"})),
]


def listing_payload(sc: dict[str, Any]) -> dict[str, Any]:
    n = sc["listing_id"].replace("DEMO-", "")
    d: dict[str, Any] = {"listing_id": sc["listing_id"], "product_id": f"DEMO-PROD-{n}",
                         "image_path_or_upload_ref": f"upload://demo/{sc['listing_id']}.jpg", "seller_title": sc["title"]}
    if sc.get("description"):
        d["seller_description"] = sc["description"]
    return d


def run_scenario(sc: dict[str, Any], clock=None, timer=None):
    """Execute one scenario through a fresh AssessmentOrchestrator with the STUB providers."""
    from .providers.mock_cv import MockCVProvider
    from .providers.mock_nlp import MockNLPProvider, StubMismatchProvider
    from .schemas import ListingInput
    from .services.orchestrator import AssessmentOrchestrator
    cfg = dict(sc.get("config", {}))
    orch = AssessmentOrchestrator(MockCVProvider(), MockNLPProvider(), StubMismatchProvider(), clock=clock, timer=timer, **cfg)
    return orch.assess(ListingInput(**listing_payload(sc)), request_id=f"scenario-{sc['id']}")


def check_scenario(sc: dict[str, Any], result) -> list[str]:
    """Returns a list of failures (empty = scenario expectations met)."""
    e, bad = sc["expect"], []
    st = {a.name.value: a.status.value for a in result.mismatch_report.attributes}
    if st["PRODUCT_TYPE"] != e["type"]:
        bad.append(f"PRODUCT_TYPE {st['PRODUCT_TYPE']} != {e['type']}")
    if st["COLOR"] != e["color"]:
        bad.append(f"COLOR {st['COLOR']} != {e['color']}")
    if [i.code.value for i in result.issues] != e["issues"]:
        bad.append(f"issues {[i.code.value for i in result.issues]} != {e['issues']}")
    if result.assessment.review_state.value != e["provisional_review_state"]:
        bad.append(f"[PROVISIONAL] review_state {result.assessment.review_state.value} != {e['provisional_review_state']}")
    for f in e.get("flags", []):
        if f not in result.assessment.evidence_flags:
            bad.append(f"missing flag {f}")
    if "inconsistency" in e and result.assessment.inconsistency_level.value != e["inconsistency"]:
        bad.append("inconsistency level differs")
    if "language" in e and (result.text_claims is None or result.text_claims.language_tag.value != e["language"]):
        bad.append("language tag differs")
    from .services.suggestion_engine import describe_suggestion
    got = sorted((f.field.value, describe_suggestion(f).kind) for f in result.suggested_fixes)
    if got != sorted(e.get("suggestions", [])):
        bad.append(f"suggestions {got} != {sorted(e.get('suggestions', []))}")
    if any(f.status.value != "PROPOSED" for f in result.suggested_fixes):
        bad.append("a suggestion is not PROPOSED")
    for code in e.get("skip_codes", []):
        if code not in {x.code.value for x in result.suggestion_skipped}:
            bad.append(f"missing skip code {code}")
    for fld, title in e.get("proposed_titles", {}).items():
        fx = [f for f in result.suggested_fixes if f.field.value == fld]
        if not fx or fx[0].proposed_text != title:
            bad.append(f"proposed title for {fld} differs")
    return bad
