"""End-to-end UI flow with the service replaced by an in-memory fake."""
import pytest
import streamlit as st
from pathlib import Path

from streamlit.testing.v1 import AppTest

from smartlisting_ui import api

from conftest import assess_payload, finding


APP = Path(__file__).resolve().parent.parent / "app.py"


class Fake:
    payload = None
    fail = None
    decisions = []

    @classmethod
    def reset(cls, payload=None, fail=None):
        cls.payload, cls.fail, cls.decisions = payload, fail, []


@pytest.fixture(autouse=True)
def fake_service(monkeypatch):
    st.cache_resource.clear()
    st.cache_data.clear()
    Fake.reset()
    monkeypatch.setattr(api.ApiClient, "health", lambda self: {"mode": "REAL", "banner": "b", "providers": {"cv": {"is_stub": False}}})
    monkeypatch.setattr(api.ApiClient, "upload_image", lambda self, data, mime: {"image_path_or_upload_ref": "upload://a.jpg"})

    def assess(self, body):
        if Fake.fail:
            raise Fake.fail
        return Fake.payload

    def post_decision(self, listing_id, body):
        Fake.decisions.append(body)
        status = {"ACCEPT": "ACCEPTED", "EDIT": "EDITED", "IGNORE": "IGNORED"}[body["choice"]]
        return {"suggestion_status": status}

    monkeypatch.setattr(api.ApiClient, "assess", assess)
    monkeypatch.setattr(api.ApiClient, "decisions", lambda self, lid: {"effective_status": {}, "decisions": []})
    monkeypatch.setattr(api.ApiClient, "post_decision", post_decision)


def app():
    return AppTest.from_file(str(APP), default_timeout=30).run()


def analyzed(payload):
    Fake.reset(payload=payload)
    at = app()
    at.button(key="w_sample").click().run()
    at.button(key="w_submit").click().run()
    return at


def test_empty_submit_shows_errors_and_keeps_form():
    at = app()
    at.button(key="w_submit").click().run()
    assert not at.exception
    assert list(at.session_state["_sl"].errors) == ["image", "title", "description", "category"]
    assert at.session_state["_sl"].step == "form"


def test_sample_then_analyze_reaches_results(mismatch_payload):
    at = analyzed(mismatch_payload)
    assert not at.exception
    assert at.session_state["_sl"].step == "results"
    assert "w_ACCEPT_SUG-1" in [b.key for b in at.button]


def test_accept_records_a_decision(mismatch_payload):
    at = analyzed(mismatch_payload)
    at.button(key="w_ACCEPT_SUG-1").click().run()
    assert Fake.decisions[0]["choice"] == "ACCEPT" and Fake.decisions[0]["edited_text"] is None
    assert at.session_state["_sl"].effective["SUG-1"] == "ACCEPTED"
    assert at.button(key="w_ACCEPT_SUG-1").disabled


def test_edit_sends_edited_text_and_accept_is_locked_while_editing(mismatch_payload):
    at = analyzed(mismatch_payload)
    at.text_input(key="w_sugg_SUG-1").set_value("Fossil Women Charcoal Handbag").run()
    assert at.button(key="w_ACCEPT_SUG-1").disabled and not at.button(key="w_EDIT_SUG-1").disabled
    at.button(key="w_EDIT_SUG-1").click().run()
    assert Fake.decisions[0]["choice"] == "EDIT" and Fake.decisions[0]["edited_text"] == "Fossil Women Charcoal Handbag"


def test_clean_result_has_no_suggestion_card(clean_payload):
    at = analyzed(clean_payload)
    assert not [b for b in at.button if b.key.startswith("w_ACCEPT")]


def test_service_failure_preserves_the_draft():
    Fake.reset(fail=api.ApiError(api.UNREACHABLE, "down"))
    at = app()
    at.button(key="w_sample").click().run()
    at.button(key="w_submit").click().run()
    state = at.session_state["_sl"]
    assert state.step == "failure" and state.draft.title
    at.button(key="w_return").click().run()
    assert at.text_input(key="w_title").value == state.draft.title


def test_image_rejection_returns_to_the_form_with_a_field_error():
    Fake.reset(fail=api.ApiError(api.HTTP, "bad", status=422, code="INVALID_IMAGE"))
    at = app()
    at.button(key="w_sample").click().run()
    at.button(key="w_submit").click().run()
    state = at.session_state["_sl"]
    assert state.step == "form" and "image" in state.errors


def test_decision_conflict_is_reported_not_swallowed(mismatch_payload, monkeypatch):
    def conflict(self, listing_id, body):
        raise api.ApiError(api.HTTP, "x", status=409, code="SUGGESTION_ALREADY_DECIDED")

    at = analyzed(mismatch_payload)
    monkeypatch.setattr(api.ApiClient, "post_decision", conflict)
    at.button(key="w_IGNORE_SUG-1").click().run()
    assert "SUG-1" in at.session_state["_sl"].decision_errors


def test_switch_language_keeps_draft_values():
    at=app()
    at.button(key='w_sample').click().run()
    at.text_input(key='w_title').set_value('تيشيرت أزرق').run()
    draft=at.session_state['_sl'].draft
    old=(draft.title,draft.description,draft.category)
    at.radio(key='sl_display_language').set_value('ar').run()
    assert not at.exception
    assert at.text_input(key='w_title').value==old[0]
    assert at.button(key='w_submit').label=='تحليل المنتج ←'
    draft=at.session_state['_sl'].draft
    assert (draft.title,draft.description,draft.category)==old
    at.radio(key='sl_display_language').set_value('en').run()
    assert not at.exception and at.button(key='w_submit').label=='Analyze listing →'


def test_arabic_result_switch_keeps_assessment_and_decision(mismatch_payload):
    at=analyzed(mismatch_payload)
    listing_id=at.session_state['_sl'].result.listing_id
    at.radio(key='sl_display_language').set_value('ar').run()
    assert not at.exception
    assert at.session_state['_sl'].result.listing_id==listing_id
    assert at.button(key='w_ACCEPT_SUG-1').label=='قبول الاقتراح'
    at.button(key='w_ACCEPT_SUG-1').click().run()
    assert Fake.decisions[-1]['choice']=='ACCEPT'
    at.radio(key='sl_display_language').set_value('en').run()
    assert not at.exception
    assert at.session_state['_sl'].effective['SUG-1']=='ACCEPTED'
    assert at.button(key='w_ACCEPT_SUG-1').disabled
