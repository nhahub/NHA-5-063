"""Contract consistency validation (read-only; never rewrites examples).
Usage (from backend/):  python scripts/validate_examples.py [--report docs/CONTRACT_VALIDATION_REPORT.md]
Exit code 0 = all checks passed."""
import json
import os
import sys

os.environ.setdefault("SMARTLISTING_LOG", "off")
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pydantic import ValidationError  # noqa: E402

from app.api_models import AssessResponse, ErrorResponse, HealthResponse, QueueResponse  # noqa: E402
from app.enums import CONTRACT_VERSION  # noqa: E402
from app.schemas import SEVEN_SCHEMAS  # noqa: E402

EX = ROOT / "examples"
KEYMAP = {"listing": "ListingInput", "visual_evidence": "VisualEvidence", "text_claims": "TextClaims",
          "mismatch_report": "MismatchReport", "assessment": "ListingAssessment",
          "suggested_fix": "SuggestedFix", "seller_decision": "SellerDecision"}
API_MODELS = {"assess_response_stub": AssessResponse, "assess_response_cv_unavailable": AssessResponse,
              "review_queue_response": QueueResponse, "health_response": HealthResponse,
              "error_422_invalid_listing": ErrorResponse, "error_404_listing_not_found": ErrorResponse,
              "error_501_decision_not_persisted": ErrorResponse, "error_422_invalid_decision": ErrorResponse}
results: list[tuple[str, bool, str]] = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))


def walk_conf(o, bad):
    if isinstance(o, dict):
        for k, v in o.items():
            if k.endswith("confidence") and v is not None and not (isinstance(v, (int, float)) and 0 <= v <= 1):
                bad.append((k, v))
            walk_conf(v, bad)
    elif isinstance(o, list):
        for i in o:
            walk_conf(i, bad)


def main() -> int:
    c = json.loads((EX / "contract.json").read_text(encoding="utf-8"))
    check("contract version present and equals app version", c.get("contract_version") == CONTRACT_VERSION, c.get("contract_version", ""))
    check("contract status says DRAFT (not frozen/approved)", "DRAFT" in c.get("status", "") and "not" in c["status"].lower())
    check("provisional list names Q-01/Q-02 policy", any("Q-01" in p for p in c.get("provisional", [])))
    check("changelog present", bool(c.get("changelog")))

    # 1 + 2: load + serialise back
    for name, model in SEVEN_SCHEMAS.items():
        try:
            m = model.model_validate(c["examples"][name])
            rt = json.loads(m.model_dump_json()) == c["examples"][name]
            check(f"[1,2] {name}: loads and round-trips", rt)
        except ValidationError as e:
            check(f"[1,2] {name}: loads and round-trips", False, str(e)[:120])

    # 3: listing id consistency
    ids = {c["examples"][n]["listing_id"] for n in SEVEN_SCHEMAS}
    check("[3] same listing_id across the seven examples", len(ids) == 1, ",".join(ids))
    for sc, parts in c["scenarios"].items():
        lids = set()
        for k, v in parts.items():
            if k in KEYMAP and isinstance(v, dict):
                try:
                    SEVEN_SCHEMAS[KEYMAP[k]].model_validate(v)
                except ValidationError as e:
                    check(f"[1] scenario {sc}.{k} validates", False, str(e)[:100]); continue
                lids.add(v["listing_id"])
        if "listing_id" in parts:
            lids.add(parts["listing_id"])
        check(f"[3] scenario {sc}: one listing_id", len(lids) == 1, ",".join(sorted(lids)))
    # 4: confidence range over every JSON in examples/
    bad = []
    for f in EX.rglob("*.json"):
        data = json.loads(f.read_text(encoding="utf-8"))
        if f.name == "sample_invalid_listing_input.json":
            continue  # deliberately invalid fixture
        if f.name == "contract.json":
            data = {k: v for k, v in data.items() if k != "invalid_examples"}  # deliberately invalid
        walk_conf(data, bad)
    check("[4] all confidence values within 0..1", not bad, str(bad[:3]))
    # 5: UNKNOWN / UNAVAILABLE safe
    ve = c["scenarios"]["unknown_unavailable_visual_evidence"]["visual_evidence"]
    check("[5] UNKNOWN/UNAVAILABLE carry null value+confidence", ve["type_state"] == "UNKNOWN" and ve["color_state"] == "UNAVAILABLE"
          and ve["predicted_type"] is None and ve["predicted_color"] is None and ve["type_confidence"] is None)
    check("[5] unknown/unavailable evidence is never READY", c["scenarios"]["unknown_unavailable_visual_evidence"]["assessment"]["review_state"] != "READY")
    for sc in ("cv_provider_unavailable", "nlp_provider_unavailable", "invalid_provider_output"):
        check(f"[5] {sc} never READY", c["scenarios"][sc]["assessment"]["review_state"] != "READY")
    # 6: missing claims not matches
    wrong = [(sc, a["name"]) for sc, p in c["scenarios"].items() if "mismatch_report" in p and p["mismatch_report"]
             for a in p["mismatch_report"]["attributes"] if a["text_value"] is None and a["status"] == "MATCH"]
    check("[6] no MATCH finding without a text claim", not wrong, str(wrong))
    check("[6] missing_color_claim scenario reports MISSING",
          {a["name"]: a["status"] for a in c["scenarios"]["missing_color_claim"]["mismatch_report"]["attributes"]}["COLOR"] == "MISSING")
    # 7: invalid examples rejected
    for name, ex in c["invalid_examples"].items():
        try:
            SEVEN_SCHEMAS[name].model_validate(ex["payload"]); check(f"[7] invalid {name} rejected", False, "was ACCEPTED")
        except ValidationError:
            check(f"[7] invalid {name} rejected", True)
    # 8: draft policy not presented as approved
    api = json.loads((EX / "api" / "assess_response_stub.json").read_text(encoding="utf-8"))
    check("[8] API response marks review policy PROPOSED", api["review_policy_status"] == "PROPOSED")
    # 9: API example responses match documented models
    for stem, model in API_MODELS.items():
        try:
            model.model_validate(json.loads((EX / "api" / f"{stem}.json").read_text(encoding="utf-8")))
            check(f"[9] api/{stem}.json matches {model.__name__}", True)
        except ValidationError as e:
            check(f"[9] api/{stem}.json matches {model.__name__}", False, str(e)[:100])
    check("[9] stub responses labelled STUB", api["mode"] == "STUB" and "STUB" in api["banner"])
    # 10: undocumented fields (models forbid extras) + undocumented files
    documented = {"contract.json", "sample_invalid_listing_input.json", "scenarios_day3.json", *[f for f in (p.name for p in EX.glob("sample_*.json"))]}
    stray = [p.name for p in EX.glob("*.json") if p.name not in documented]
    check("[10] no undocumented example files", not stray, str(stray))
    check("[10] schemas forbid undocumented fields", all(m.model_config.get("extra") == "forbid" for m in SEVEN_SCHEMAS.values()))

    # Day 4: suggestions are PROPOSED, tied to their listing, and decision example points at a real suggestion
    sc3 = json.loads((EX / "scenarios_day3.json").read_text(encoding="utf-8"))
    nfix = 0
    for s3 in sc3["scenarios"]:
        for f in s3["actual"].get("suggestions", []):
            nfix += 1
            check(f"[11] scenario {s3['id']} suggestion has template + text <=300", bool(f["template_id"]) and 0 < len(f["proposed_text"]) <= 300)
    check("[11] scenarios file contains suggestion outcomes", nfix > 0, str(nfix))
    fx = c["examples"]["SuggestedFix"]; dc = c["examples"]["SellerDecision"]
    check("[11] SuggestedFix example is PROPOSED", fx["status"] == "PROPOSED")
    check("[11] SellerDecision example references the SuggestedFix example", dc["suggestion_id"] == fx["suggestion_id"] and dc["listing_id"] == fx["listing_id"])
    check("[11] suggestion ids are content-derived", fx["suggestion_id"].startswith("SUG-"))
    check("[11] API response: one view per suggested fix, same ids",
          [v["suggestion_id"] for v in api["suggestion_views"]] == [f["suggestion_id"] for f in api["suggested_fixes"]] and all(f["status"] == "PROPOSED" for f in api["suggested_fixes"]))
    dreq = json.loads((EX / "api" / "decision_request.json").read_text(encoding="utf-8"))
    check("[11] api/decision_request.json targets a suggestion from assess_response_stub", dreq["suggestion_id"] in {f["suggestion_id"] for f in api["suggested_fixes"]})
    e501 = json.loads((EX / "api" / "error_501_decision_not_persisted.json").read_text(encoding="utf-8"))["error"]
    check("[11] 501 example states nothing persisted/published", e501["code"] == "PERSISTENCE_NOT_IMPLEMENTED" and e501["details"][0]["persisted"] is False and e501["details"][0]["published"] is False)
    width = max(len(n) for n, _, _ in results)
    for n, ok, d in results:
        print(("PASS " if ok else "FAIL ") + n + (f"  -- {d}" if d and not ok else ""))
    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
    if "--report" in sys.argv:
        out = Path(sys.argv[sys.argv.index("--report") + 1])
        lines = [f"# Contract Validation Report — {CONTRACT_VERSION} (DRAFT, not frozen)", "",
                 "Generated by `python scripts\\validate_examples.py --report ...` (read-only check; Linux run, Python "
                 f"{sys.version.split()[0]}). Windows execution NOT verified.", "",
                 "| Result | Check |", "|---|---|"]
        lines += [f"| {'PASS' if ok else 'FAIL'} | {n}{' — ' + d if d and not ok else ''} |" for n, ok, d in results]
        lines += ["", f"**{len(results) - len(failed)}/{len(results)} checks passed.**",
                  "", "Scope: examples-vs-schemas only. This does not evaluate model accuracy."]
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
