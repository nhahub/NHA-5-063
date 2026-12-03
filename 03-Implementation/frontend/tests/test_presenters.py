import pytest

from smartlisting_ui import presenters as p
from smartlisting_ui.domain import format_value
from smartlisting_ui.models import ListingInfo, parse_assess

from conftest import assess_payload, finding

LISTING = ListingInfo("L1", "title")


def result(payload):
    return parse_assess(payload, LISTING)


def test_clean_result_is_not_called_correct(clean_payload):
    o = p.outcome(result(clean_payload))
    assert (o.kind, o.tone) == ("clean", "success")
    assert "not proof" in o.summary


def test_mismatch_names_the_attribute(mismatch_payload):
    r = result(mismatch_payload)
    o = p.outcome(r)
    assert (o.kind, o.headline) == ("mismatch", "Review recommended")
    assert "color" in o.summary
    assert p.counts(r) == p.Counts(2, 1, 1, 0)


def test_high_priority_follows_the_service_state():
    r = result(assess_payload([finding("PRODUCT_TYPE", "MISMATCH", "TYPE_CONFLICT", "CRITICAL", "apparel", "footwear")],
                              state="HIGH_PRIORITY", severity="CRITICAL"))
    assert p.outcome(r).kind == "priority"


def test_undetermined_is_uncertain_not_mismatch():
    r = result(assess_payload([finding("COLOR", "UNDETERMINED", "LOW_CONFIDENCE", conf=0.5, image="red", text="blue")],
                              severity="UNKNOWN", level="UNDETERMINED"))
    assert p.outcome(r).kind == "uncertain"
    row = p.comparison_rows(r)[0]
    assert row.image.text == "Red" and "Low confidence" in row.image.note
    assert row.status_label == "Uncertain"


def test_provider_failure_is_reported_as_service_issue():
    r = result(assess_payload([finding("COLOR", "UNDETERMINED", "PROVIDER_FAILURE")],
                              issues=[{"provider": "cv", "code": "X", "message": "down"}]))
    assert "could not run" in p.outcome(r).summary


def test_missing_claim_reads_not_stated():
    r = result(assess_payload([finding("COLOR", "MISSING", "TEXT_CLAIM_ABSENT", image="black", text=None)]))
    assert p.comparison_rows(r)[0].claim.text == "Not stated"


def test_tiles_always_reconcile():
    r = result(assess_payload([finding("PRODUCT_TYPE", "MISSING", "TEXT_CLAIM_ABSENT"),
                               finding("COLOR", "UNDETERMINED", "IMAGE_PREDICTION_UNKNOWN")]))
    c = p.counts(r)
    assert c.checked == c.consistent + c.needs_review + c.uncertain == 2


@pytest.mark.parametrize("value,expected", [(0.9981, "99.8%"), (0.9999, "100%"), (0.934, "93%"), (None, "")])
def test_confidence_is_never_rounded_up_to_certainty(value, expected):
    assert p._percent(value) == expected


def test_diff_marks_only_the_changed_word():
    left, right = p.diff_words("Fossil Women White Handbag", "Fossil Women Black Handbag")
    assert [w for w, c in left if c] == ["White"]
    assert [w for w, c in right if c] == ["Black"]


def test_validation_reports_every_missing_field_in_form_order():
    errors = p.validate_listing(has_image=False, title=" ", description="", category=None)
    assert list(errors) == ["image", "title", "description", "category"]
    assert p.validate_listing(has_image=True, title="a", description="b", category="apparel") == {}


def test_value_formatting():
    assert format_value("grey_silver") == "Grey / silver"
    assert format_value("personal care") == "Personal care"
    assert format_value(None) is None


def test_chips_show_reason_codes_and_policy(mismatch_payload):
    chips = {c.label: c.value for c in p.review_chips(result(mismatch_payload))}
    assert chips["Reason code"] == "COLOR_CONFLICT"
    assert chips["Queue"] == "Needs review" and chips["Routing policy"] == "Proposed"


def test_text_uncertainty_does_not_hide_image_prediction():
    payload=assess_payload([finding("PRODUCT_TYPE", "UNDETERMINED", "TEXT_CLAIM_UNCERTAIN", "UNKNOWN", "apparel", "tshirt", .98)])
    row=p.comparison_rows(result(payload))[0]
    assert row.image.text == "Apparel" and "98%" in row.image.note
    assert row.claim.text == "Tshirt" and "unresolved" in row.claim.note
    assert row.status_label == "Uncertain"


def test_missing_visual_stays_unavailable():
    row=p.comparison_rows(result(assess_payload([finding("PRODUCT_TYPE", "UNDETERMINED", "IMAGE_PREDICTION_UNKNOWN", "UNKNOWN", None, "apparel", None)])))[0]
    assert row.image.text == "Unavailable" and row.status_label == "Uncertain"


def test_stored_uncertain_finding_retains_image_value():
    from smartlisting_ui.models import parse_listing
    payload=assess_payload([finding("PRODUCT_TYPE", "UNDETERMINED", "TEXT_CLAIM_UNCERTAIN", "UNKNOWN", "apparel", None, .97)])
    payload["listing"]={"listing_id":"L1","seller_title":"Unknown garment"}
    row=p.comparison_rows(parse_listing(payload))[0]
    assert row.image.text == "Apparel" and "97%" in row.image.note


def test_quality_review_is_not_attribute_uncertainty(clean_payload):
    clean_payload['assessment']['review_state']='NEEDS_REVIEW'
    clean_payload['assessment']['evidence_flags']=['IMAGE_LOW_BRIGHTNESS']
    r=result(clean_payload)
    assert p.counts(r).consistent==2 and p.counts(r).uncertain==0
    assert 'Image quality' in p.outcome(r).headline
    assert 'IMAGE_LOW_BRIGHTNESS' in {c.label:c.value for c in p.review_chips(r)}['Reason code']
    assert any('IMAGE_LOW_BRIGHTNESS' in n.title for n in p.finding_notes(r))


def test_m4_approved_policy_and_historical_note(mismatch_payload):
    mismatch_payload['review_policy_status']='M4_APPROVED'
    r=result(mismatch_payload)
    chip=next(c for c in p.review_chips(r) if c.label=='Routing policy')
    assert chip.value=='M4 approved' and 'independent' in chip.title
    assert 'historical' in p.routing_policy_note('')
    assert 'not been approved' in p.routing_policy_note('PROPOSED')


def test_dark_product_recheck_is_informational(clean_payload):
    clean_payload['assessment']['evidence_flags']=['IMAGE_DARK_FOREGROUND_RECHECK_PASSED']
    r=result(clean_payload)
    assert p.outcome(r).kind=='clean' and not p.quality_flags(r)
    assert any(n.title=='Dark product lighting recheck' for n in p.finding_notes(r))


def test_hybrid_hint_remains_advisory():
    payload=assess_payload([finding("PRODUCT_TYPE", "MATCH", "TYPE_MATCH", image="footwear", text="footwear"),finding("COLOR", "UNDETERMINED", "IMAGE_PREDICTION_UNKNOWN", "UNKNOWN", None, "black", None)],severity="UNKNOWN",level="UNDETERMINED")
    payload['assessment']['evidence_flags']=['IMAGE_HYBRID_COLOR_HINT_BLACK','IMAGE_TENTATIVE_COLOR_BLACK_04231']
    r=result(payload)
    assert p.counts(r).uncertain==1 and p.comparison_rows(r)[1].image.text=='Unavailable'
    assert any(n.title=='Visual color hint — Black' for n in p.finding_notes(r))
    assert any(n.title=='Tentative model color — Black' and '42.31%' in n.body for n in p.finding_notes(r))


def test_experimental_top_three_is_advisory():
    payload = assess_payload([finding('COLOR','UNDETERMINED','IMAGE_PREDICTION_UNKNOWN',conf=None)],severity='UNKNOWN',level='UNDETERMINED')
    payload['assessment']['evidence_flags'] = ['IMAGE_EXPERIMENTAL_TTA_2_BROWN_03000','IMAGE_EXPERIMENTAL_TTA_1_BLACK_05000','IMAGE_EXPERIMENTAL_TTA_3_GREY_SILVER_02000','IMAGE_EXPERIMENTAL_CLIP_NOT_CONFIGURED']
    r = result(payload)
    notes = p.finding_notes(r)
    assert any('experimental top 3' in str(n) and 'Black: 50.00%' in str(n) and 'Manual review' in str(n) for n in notes)
    assert any('CLIP' in str(n) and 'unavailable' in str(n) for n in notes)
    assert p.outcome(r).kind == 'uncertain'


def test_seller_category_disagreement_preserves_title_match_but_routes_review(clean_payload):
    clean_payload['assessment']['review_state']='NEEDS_REVIEW'
    clean_payload['assessment']['evidence_flags']=['IMAGE_SELLER_CATEGORY_CONFLICT']
    r=result(clean_payload)
    assert p.counts(r).consistent==2 and p.counts(r).uncertain==0
    assert p.outcome(r).headline=='Seller category review recommended'
    assert 'SELLER_CATEGORY_CONFLICT' in {x.label:x.value for x in p.review_chips(r)}['Reason code']
    assert any('Seller category disagreement' in n.title for n in p.finding_notes(r))
    assert not any(n.title=='No mismatch detected' for n in p.finding_notes(r))


def test_scope_disagreement_retains_image_candidate_in_table():
    r=result(assess_payload([finding('PRODUCT_TYPE','UNDETERMINED','IMAGE_SCOPE_DISAGREEMENT','UNKNOWN','apparel','footwear',.71)]))
    row=p.comparison_rows(r)[0]
    assert row.image.text=='Apparel' and '71%' in row.image.note and row.status_label=='Uncertain'
