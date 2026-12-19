"""Service failure (design section 6.8) and the finished state."""
from __future__ import annotations

from ..i18n import t, localize_html

import streamlit as st

from .. import components as ui
from ..state import ANALYSIS, RESULTS, AppState, back_to_form, reset_review
from ..settings import Settings
from ..seller_guide import technical_view_enabled


def _retry(state: AppState) -> None:
    state.failure = None
    state.step = ANALYSIS


def render_failure(state: AppState, settings: Settings) -> None:
    st.html(localize_html(ui.stepper(1)))
    failure = state.failure
    with st.container(key="sl_card_failure"):
        if failure is None:
            st.html(localize_html(ui.inline_alert("danger", "Analysis could not be completed", "Something went wrong. Your entered fields are preserved.")))
        else:
            st.html(
                localize_html(ui.inline_alert(
                    "danger",
                    failure.title,
                    "The check could not finish. Your entries are saved in this form. Please try again before changing your listing.",
                ))
            )
        with st.container(horizontal=True):
            st.button(t("Return to listing"), type="primary", on_click=back_to_form, args=(state,), key="w_return")
            st.button(t("Try again"), on_click=_retry, args=(state,), key="w_retry")
        if failure and technical_view_enabled():
            with st.expander(t("Technical details")):
                st.code(
                    f"service: {settings.api_url}\ncode: {failure.code or '-'}\nrequest id: {failure.request_id or '-'}\nmessage: {failure.message}",
                    language="text",
                )


def render_finished(state: AppState) -> None:
    result = state.result
    with st.container(key="sl_card_finished"):
        st.html(localize_html(ui.card_heading("Review finished", "Nothing was published. The original listing is unchanged.")))
        if result is not None:
            decided = {k: v for k, v in state.effective.items() if v != "PROPOSED"}
            line = (
                f"{len(decided)} suggestion decision{'s' if len(decided) != 1 else ''} recorded for {result.listing_id}."
                if decided
                else f"No suggestion decisions were recorded for {result.listing_id}."
            )
            st.caption(t(line))
        with st.container(horizontal=True):
            st.button(t("Review another listing"), type="primary", on_click=reset_review, args=(state,), key="w_another")
            st.button(t("Back to results"), on_click=_back_to_results, args=(state,), key="w_backresults")


def _back_to_results(state: AppState) -> None:
    state.step = RESULTS
