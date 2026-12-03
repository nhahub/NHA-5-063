"""Day 4 — SuggestedFixEngine. Contract-level rules (safety) are separated from PROVISIONAL config defaults."""
import copy

import pytest

from app.config import SuggestionConfig
from app.enums import AttributeName as A, MismatchStatus as S, ProcessingMode, Severity, SkipCode, SuggestionKind, SuggestionStatus
from app.schemas import MismatchFinding, MismatchReport, SuggestedFix
from app.services.suggestion_engine import (SuggestedFixEngine, SuggestionInputError, describe_suggestion, verify_span)
from app.services.suggestion_templates import (DEFAULT_TEMPLATES, DisplayVocabulary, SuggestionTemplate, TemplateConfigError,
                                               TemplateRegistry, render_note)
from tests.day4_helpers import evidence, listing, span, spans_in

E = SuggestedFixEngine()


def gen(title="DEMO Red Summer Dress", engine=E, **kw):
    kw.setdefault("COLOR", "Red") if "spans" not in kw else None
    li, v, t, r = evidence(title, **{k: val for k, val in kw.items()})
    return li, engine.generate(li, v, t, r)


def codes(res): return {x.code for x in res.skipped}
def kinds(res): return {f.field.value: describe_suggestion(f).kind for f in res.fixes}


# 1 -------------------------------------------------------------------------------------------------
def test_01_color_mismatch_gets_replacement_proposal():
    li, res = gen(COLOR="Red", PRODUCT_TYPE="Dress")
    assert len(res.fixes) == 1
    f = res.fixes[0]
    assert (f.field, f.reason_code, f.template_id) == (A.COLOR, "COLOR_CONFLICT", "COLOR_CONFLICT_REPLACE_V1")
    assert f.original_text == "DEMO Red Summer Dress" and f.proposed_text == "DEMO Blue Summer Dress"
    assert f.status == SuggestionStatus.PROPOSED and kinds(res) == {"COLOR": "REPLACEMENT"}


def test_01b_note_wording_is_not_a_verdict():
    t = next(t for t in DEFAULT_TEMPLATES if t.template_id == "COLOR_CONFLICT_REVIEW_V1")
    assert "Consider" in t.text and "wrong" not in t.text.lower() and "incorrect" not in t.text.lower()


# 2 -------------------------------------------------------------------------------------------------
def test_02_type_mismatch_is_review_note_by_default():
    li, v, t, r = evidence("DEMO Black Shirt", claimed_type="shirt", claimed_color="black", pred_type="jacket", pred_color="black",
                           PRODUCT_TYPE="Shirt", COLOR="Black")
    res = E.generate(li, v, t, r)
    assert [f.template_id for f in res.fixes] == ["TYPE_CONFLICT_REVIEW_V1"] and kinds(res) == {"PRODUCT_TYPE": "REVIEW_NOTE"}
    assert "'shirt'" in res.fixes[0].proposed_text and "'jacket'" in res.fixes[0].proposed_text
    assert SkipCode.REPLACEMENT_POLICY_DISABLED in codes(res)


@pytest.mark.provisional_policy
def test_02b_type_replacement_only_when_enabled():
    li, v, t, r = evidence("DEMO Black Shirt", claimed_type="shirt", claimed_color="black", pred_type="jacket", pred_color="black",
                           PRODUCT_TYPE="Shirt", COLOR="Black")
    res = SuggestedFixEngine(SuggestionConfig(allow_type_replacement=True)).generate(li, v, t, r)
    assert res.fixes[0].proposed_text == "DEMO Black Jacket" and res.fixes[0].template_id == "TYPE_CONFLICT_REPLACE_V1"


# 3 -------------------------------------------------------------------------------------------------
def test_03_both_mismatch_two_distinct_suggestions():
    li, v, t, r = evidence("DEMO Red Sneakers", claimed_type="sneakers", claimed_color="red", PRODUCT_TYPE="Sneakers", COLOR="Red")
    res = E.generate(li, v, t, r)
    assert kinds(res) == {"COLOR": "REVIEW_NOTE", "PRODUCT_TYPE": "REVIEW_NOTE"}
    assert len({f.suggestion_id for f in res.fixes}) == 2 and [f.field.value for f in res.fixes] == ["COLOR", "PRODUCT_TYPE"]


# 4 / 5 ---------------------------------------------------------------------------------------------
def test_04_no_mismatch_no_suggestion():
    li, v, t, r = evidence("DEMO Blue Dress", claimed_color="blue", COLOR="Blue", PRODUCT_TYPE="Dress")
    res = E.generate(li, v, t, r)
    assert res.fixes == [] and res.skipped == []


def test_05_missing_optional_color_is_observed_not_suggested():
    li, v, t, r = evidence("DEMO Cotton T-Shirt", claimed_type="t-shirt", claimed_color=None, pred_type="t-shirt", pred_color="white",
                           PRODUCT_TYPE="T-Shirt")
    res = E.generate(li, v, t, r)
    assert res.fixes == [] and SkipCode.MISSING_CLAIM_OBSERVED in codes(res)
    assert any("not treated as an error" in x.detail and x.field == "COLOR" for x in res.skipped)


@pytest.mark.provisional_policy
def test_06_missing_attribute_suggestion_only_when_business_rule_enabled():
    li, v, t, r = evidence("DEMO Cotton T-Shirt", claimed_type="t-shirt", claimed_color=None, pred_type="t-shirt", pred_color="white",
                           PRODUCT_TYPE="T-Shirt")
    res = SuggestedFixEngine(SuggestionConfig(suggest_missing_attribute=True)).generate(li, v, t, r)
    assert [f.template_id for f in res.fixes] == ["MISSING_COLOR_REVIEW_V1"] and kinds(res) == {"COLOR": "REVIEW_NOTE"}
    assert res.fixes[0].reason_code == "TEXT_CLAIM_ABSENT" and "'white'" in res.fixes[0].proposed_text


# 7 -------------------------------------------------------------------------------------------------
@pytest.mark.provisional_policy
def test_07_low_confidence_boundary_is_conservative():
    cfg = SuggestionConfig(min_confidence=0.70)
    for cc, expect in [(0.38, False), (0.6999, False), (0.70, True), (0.95, True)]:
        li, v, t, r = evidence("DEMO Red Dress", cc=cc, COLOR="Red", PRODUCT_TYPE="Dress")
        res = SuggestedFixEngine(cfg).generate(li, v, t, r)
        assert bool(res.fixes) is expect, cc
        if not expect:
            assert SkipCode.LOW_CONFIDENCE in codes(res)


def test_07b_low_confidence_flag_and_missing_confidence_block():
    li, v, t, r = evidence("DEMO Red Dress", flags=["LOW_CONFIDENCE_COLOR"], COLOR="Red", PRODUCT_TYPE="Dress")
    assert E.generate(li, v, t, r).fixes == []
    v2 = v.model_copy(update={"color_confidence": None})            # confidence unavailable
    rep = r.model_copy()
    res = E.generate(li, v2, t, rep)
    assert res.fixes == []


def test_07c_blocking_image_quality_flags():
    for flag in ("BLURRY", "LOW_RESOLUTION", "LOW_BRIGHTNESS"):
        li, v, t, r = evidence("DEMO Red Dress", flags=[flag], COLOR="Red", PRODUCT_TYPE="Dress")
        res = E.generate(li, v, t, r)
        assert res.fixes == [] and SkipCode.IMAGE_QUALITY_BLOCKS in codes(res) or SkipCode.FINDING_NOT_ACTIONABLE in codes(res)


# 8 / 9 / 10 ----------------------------------------------------------------------------------------
def _forced_mismatch(li, v, t, name=A.COLOR, img="blue", txt="red"):
    return MismatchReport(listing_id=li.listing_id, rule_version="T", attributes=[
        MismatchFinding(name=name, status=S.MISMATCH, reason_code="COLOR_CONFLICT", severity=Severity.MAJOR, image_value=img, text_value=txt)])


def test_08_unknown_cv_prediction_never_yields_a_correction():
    li, v, t, _ = evidence("DEMO Red Dress", pred_color=None, COLOR="Red", PRODUCT_TYPE="Dress")
    assert v.color_state.value == "UNKNOWN"
    res = E.generate(li, v, t, _forced_mismatch(li, v, t))          # even if a rogue rule says MISMATCH
    assert res.fixes == [] and SkipCode.CV_EVIDENCE_UNAVAILABLE in codes(res)


def test_09_unavailable_cv_provider_no_image_based_suggestion():
    li, v, t, r = evidence("DEMO Red Dress", COLOR="Red", PRODUCT_TYPE="Dress")
    res = E.generate(li, None, t, _forced_mismatch(li, v, t))
    assert res.fixes == [] and SkipCode.CV_EVIDENCE_UNAVAILABLE in codes(res)


def test_10_missing_nlp_claims():
    li, v, t, r = evidence("DEMO Red Dress", COLOR="Red", PRODUCT_TYPE="Dress")
    assert E.generate(li, v, None, _forced_mismatch(li, v, t)).fixes == []
    li, v, t2, _ = evidence("DEMO Red Dress", claimed_color=None, PRODUCT_TYPE="Dress")
    res = E.generate(li, v, t2, _forced_mismatch(li, v, t2))       # finding claims MISMATCH but there is no claim
    assert res.fixes == [] and SkipCode.EVIDENCE_INCONSISTENT in codes(res)


# 11 ------------------------------------------------------------------------------------------------
def test_11_unsupported_attribute_never_suggests():
    li, v, t, r = evidence("DEMO Red Dress", COLOR="Red", PRODUCT_TYPE="Dress")
    rogue = MismatchFinding.model_construct(name="BRAND", status=S.MISMATCH, reason_code="BRAND_CONFLICT", severity=Severity.MAJOR,
                                            confidence=None, image_value="a", text_value="b")
    rep = MismatchReport.model_construct(listing_id="L1", attributes=[rogue], rule_version="x", provider_meta=None)
    res = E.generate(li, v, t, rep)
    assert res.fixes == [] and SkipCode.UNSUPPORTED_ATTRIBUTE in codes(res)
    assert {a.value for a in A} == {"PRODUCT_TYPE", "COLOR"}        # MVP scope unchanged


# 12 / 16 -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("bad", [span(A.COLOR, "Red", 5, 8, "description"), span(A.COLOR, "Red", 5, 80), span(A.COLOR, "Red", 6, 9),
                                 span(A.COLOR, "red", 5, 8), span(A.COLOR, "Blue", 5, 8)])
def test_12_invalid_span_falls_back_to_review_note_and_never_edits_title(bad):
    title = "DEMO Red Summer Dress"
    li, v, t, r = evidence(title, spans=[bad, *spans_in(title, PRODUCT_TYPE="Dress")])
    res = E.generate(li, v, t, r)
    assert [f.template_id for f in res.fixes] == ["COLOR_CONFLICT_REVIEW_V1"] and kinds(res) == {"COLOR": "REVIEW_NOTE"}
    assert SkipCode.UNSAFE_SOURCE_SPAN in codes(res)
    assert res.fixes[0].original_text == title and res.fixes[0].proposed_text != title and "DEMO Blue" not in res.fixes[0].proposed_text


def test_16_stale_span_after_title_edit_is_rejected():
    old = "DEMO Red Summer Dress"
    spans = spans_in(old, COLOR="Red", PRODUCT_TYPE="Dress")
    new_title = "NEW! DEMO Red Summer Dress"                     # title changed after NLP ran: offsets now point elsewhere
    li, v, t, r = evidence(new_title, spans=spans)
    res = E.generate(li, v, t, r)
    assert kinds(res) == {"COLOR": "REVIEW_NOTE"} and SkipCode.UNSAFE_SOURCE_SPAN in codes(res)


def test_span_must_use_original_offsets_not_normalised():
    title = "DEMO  RED  Dress"                                     # double spaces: a normalised text would shift offsets
    normalised_offsets = span(A.COLOR, "RED", 5, 8)
    assert verify_span(title, normalised_offsets) is not None
    assert verify_span(title, span(A.COLOR, "RED", 6, 9)) is None


def test_no_span_gives_review_note():
    li, v, t, r = evidence("DEMO Red Dress", spans=[])
    res = E.generate(li, v, t, r)
    assert kinds(res) == {"COLOR": "REVIEW_NOTE"} and SkipCode.NO_SOURCE_SPAN in codes(res)


# 13 / 14 -------------------------------------------------------------------------------------------
def test_13_unicode_title_preserved_around_the_replacement():
    title = "Café 👗 Red Dress ✨"
    li, v, t, r = evidence(title, COLOR="Red", PRODUCT_TYPE="Dress")
    f = E.generate(li, v, t, r).fixes[0]
    assert f.proposed_text == "Café 👗 Blue Dress ✨" and f.original_text == title


def test_14_arabic_title_uses_arabic_vocabulary():
    title = "فستان أحمر صيفي"
    li, v, t, r = evidence(title, lang="ar", COLOR="أحمر", PRODUCT_TYPE="فستان")
    f = E.generate(li, v, t, r).fixes[0]
    assert f.proposed_text == "فستان أزرق صيفي" and f.field == A.COLOR


def test_14b_language_without_display_vocabulary_falls_back_to_note():
    for lang in ("mixed", "unknown"):
        li, v, t, r = evidence("DEMO Red Dress", lang=lang, COLOR="Red", PRODUCT_TYPE="Dress")
        res = E.generate(li, v, t, r)
        assert kinds(res) == {"COLOR": "REVIEW_NOTE"} and SkipCode.NO_DISPLAY_VOCABULARY in codes(res)
    li, v, t, r = evidence("DEMO Red Dress", pred_color="teal", COLOR="Red", PRODUCT_TYPE="Dress")     # value outside the vocabulary
    assert kinds(E.generate(li, v, t, r)) == {"COLOR": "REVIEW_NOTE"}


def test_case_of_the_original_word_is_preserved():
    for title, expect in [("RED DRESS", "BLUE DRESS"), ("red dress", "blue dress"), ("Red Dress", "Blue Dress")]:
        li, v, t, r = evidence(title, COLOR=title.split()[0], PRODUCT_TYPE=title.split()[1])
        assert E.generate(li, v, t, r).fixes[0].proposed_text == expect


# 15 ------------------------------------------------------------------------------------------------
def test_15_multiple_occurrences_are_never_replaced_blindly():
    title = "Red Red Dress"
    li, v, t, r = evidence(title, spans=[span(A.COLOR, "Red", 0, 3), span(A.COLOR, "Red", 4, 7), *spans_in(title, PRODUCT_TYPE="Dress")])
    res = E.generate(li, v, t, r)
    assert kinds(res) == {"COLOR": "REVIEW_NOTE"} and SkipCode.AMBIGUOUS_SOURCE_SPANS in codes(res)


def test_replacement_touches_only_the_span_other_occurrences_stay():
    title = "Red Dress (not red)"                                 # second 'red' is NOT the claimed span
    li, v, t, r = evidence(title, spans=[span(A.COLOR, "Red", 0, 3), *spans_in(title, PRODUCT_TYPE="Dress")])
    assert E.generate(li, v, t, r).fixes[0].proposed_text == "Blue Dress (not red)"


# 17 / 18 -------------------------------------------------------------------------------------------
def test_17_duplicate_findings_do_not_duplicate_suggestions():
    li, v, t, r = evidence("DEMO Red Dress", COLOR="Red", PRODUCT_TYPE="Dress")
    f = next(a for a in r.attributes if a.name == A.COLOR)
    rep = MismatchReport.model_construct(listing_id="L1", attributes=[f, f, f], rule_version="x", provider_meta=None)
    assert len(E.generate(li, v, t, rep).fixes) == 1


def test_18_repeated_generation_is_deterministic_and_ids_are_content_derived():
    li, v, t, r = evidence("DEMO Red Dress", COLOR="Red", PRODUCT_TYPE="Dress")
    a, b = E.generate(li, v, t, r), E.generate(li, v, t, r)
    assert [f.model_dump() for f in a.fixes] == [f.model_dump() for f in b.fixes]
    sid = a.fixes[0].suggestion_id
    assert sid.startswith("SUG-") and len(sid) == 24 and "Red" not in sid and "DEMO" not in sid
    li2, v2, t2, r2 = evidence("DEMO Red Dress!", COLOR="Red", PRODUCT_TYPE="Dress")
    assert E.generate(li2, v2, t2, r2).fixes[0].suggestion_id != sid                   # different title -> different id
    li3, *_ = evidence("DEMO Red Dress", lid="L2", COLOR="Red", PRODUCT_TYPE="Dress")
    li3, v3, t3, r3 = evidence("DEMO Red Dress", lid="L2", COLOR="Red", PRODUCT_TYPE="Dress")
    assert E.generate(li3, v3, t3, r3).fixes[0].suggestion_id != sid                   # different listing -> different id


# 19 ------------------------------------------------------------------------------------------------
def _tmpl(**kw):
    d = dict(template_id="X_REVIEW_V1", version="1", attribute=A.COLOR, purpose="CONFLICT_REVIEW", reason_code="COLOR_CONFLICT",
             kind=SuggestionKind.REVIEW_NOTE, description="d", text="Check {claimed} vs {predicted}")
    d.update(kw)
    return SuggestionTemplate(**d)


@pytest.mark.parametrize("kw", [dict(text="Check {unknown}"), dict(text="   "), dict(template_id="bad id"), dict(version=""),
                                dict(purpose="NOPE"), dict(reason_code="lower"), dict(attribute="BRAND"),
                                dict(kind=SuggestionKind.REPLACEMENT), dict(text="x" * 251),
                                dict(kind=SuggestionKind.REVIEW_NOTE, purpose="CONFLICT_REPLACE")])
def test_19_invalid_template_configuration_is_rejected(kw):
    with pytest.raises(TemplateConfigError):
        TemplateRegistry([_tmpl(**kw)])


def test_19b_duplicates_and_incomplete_registry_rejected():
    with pytest.raises(TemplateConfigError):
        TemplateRegistry([_tmpl(), _tmpl()])
    with pytest.raises(TemplateConfigError):
        TemplateRegistry([_tmpl(), _tmpl(template_id="Y_REVIEW_V1")])           # same attribute+purpose twice
    with pytest.raises(TemplateConfigError):
        SuggestedFixEngine(registry=TemplateRegistry([_tmpl()]))               # engine needs every review template


def test_19c_default_registry_is_valid_and_complete():
    reg = TemplateRegistry()
    assert len(reg.all()) == 6 and all(t.version == "1" and t.template_id.endswith("_V1") for t in reg.all())
    assert {t.attribute for t in reg.all()} == set(A)


# 20 ------------------------------------------------------------------------------------------------
def test_20_everything_is_proposed_and_never_mutates_the_listing():
    li, v, t, r = evidence("DEMO Red Sneakers", claimed_type="sneakers", PRODUCT_TYPE="Sneakers", COLOR="Red")
    before = (copy.deepcopy(li), copy.deepcopy(v), copy.deepcopy(t))
    res = E.generate(li, v, t, r)
    assert res.fixes and all(f.status == SuggestionStatus.PROPOSED for f in res.fixes)
    assert (li, v, t) == before and li.seller_title == "DEMO Red Sneakers"
    for f in res.fixes:
        SuggestedFix.model_validate(f.model_dump())


# safety extras ---------------------------------------------------------------------------------------
def test_template_rendering_never_reinterprets_user_data():
    tmpl = TemplateRegistry().get(A.COLOR, "CONFLICT_REVIEW")
    out = render_note(tmpl, {"claimed": "{predicted}", "predicted": "{claimed}"})
    assert "'{predicted}'" in out and "'{claimed}'" in out


def test_metacharacters_in_title_are_harmless():
    title = "Red (Dress) [XL] $1 \\d+ .* {x}"
    li, v, t, r = evidence(title, COLOR="Red", PRODUCT_TYPE="Dress")
    assert E.generate(li, v, t, r).fixes[0].proposed_text == "Blue (Dress) [XL] $1 \\d+ .* {x}"


def test_listing_id_mismatch_raises():
    li, v, t, r = evidence("DEMO Red Dress", COLOR="Red", PRODUCT_TYPE="Dress")
    with pytest.raises(SuggestionInputError):
        E.generate(listing("DEMO Red Dress", lid="OTHER"), v, t, r)


def test_stale_evidence_values_are_rejected():
    li, v, t, r = evidence("DEMO Red Dress", COLOR="Red", PRODUCT_TYPE="Dress")
    v_changed = v.model_copy(update={"predicted_color": "green"})      # evidence changed after the mismatch rule ran
    res = E.generate(li, v_changed, t, r)
    assert res.fixes == [] and SkipCode.EVIDENCE_INCONSISTENT in codes(res)


def test_too_long_proposed_title_rejected_not_truncated():
    title = ("x" * 296) + " Red"                                   # exactly 300 chars; 'Blue' is one char longer than 'Red'
    assert len(title) == 300
    li, v, t, r = evidence(title, claimed_type="dress", pred_type="dress", COLOR="Red")
    res = E.generate(li, v, t, r)
    assert kinds(res) == {"COLOR": "REVIEW_NOTE"} and SkipCode.PROPOSED_TEXT_INVALID in codes(res)
    assert all(len(f.proposed_text) <= 300 for f in res.fixes)


def test_disabled_engine_returns_nothing():
    li, v, t, r = evidence("DEMO Red Dress", COLOR="Red", PRODUCT_TYPE="Dress")
    res = SuggestedFixEngine(SuggestionConfig(enabled=False)).generate(li, v, t, r)
    assert res.fixes == [] and SkipCode.SUGGESTIONS_DISABLED in codes(res)


def test_config_is_explicitly_provisional():
    c = SuggestionConfig()
    assert c.status == "PROPOSED" and c.config_id.startswith("SUGGEST-INTERIM") and not c.allow_type_replacement and not c.suggest_missing_attribute


@pytest.mark.parametrize("pred_type,flags", [("dress", []), (None, []), ("sneakers", ["SELLER_CATEGORY_CONFLICT"])])
def test_cross_attribute_guard_blocks_partial_color_title(pred_type, flags):
    li,v,t,r = evidence("Red Sneakers", claimed_type="sneakers", pred_type=pred_type,
                        flags=flags, COLOR="Red", PRODUCT_TYPE="Sneakers")
    res = E.generate(li,v,t,r)
    assert res.fixes
    assert all(describe_suggestion(f).kind == "REVIEW_NOTE" for f in res.fixes)


def test_double_conflict_even_with_type_replacement_enabled():
    li,v,t,r = evidence("Red Sneakers", claimed_type="sneakers", PRODUCT_TYPE="Sneakers", COLOR="Red")
    res = SuggestedFixEngine(SuggestionConfig(allow_type_replacement=True)).generate(li,v,t,r)
    assert kinds(res) == {"COLOR":"REVIEW_NOTE", "PRODUCT_TYPE":"REVIEW_NOTE"}
