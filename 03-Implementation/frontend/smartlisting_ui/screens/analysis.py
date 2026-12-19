"""Step 2: analysis in progress (design section 6.4).

Only stages that really happened are reported. Upload and validation finish first; the image
and text readers then run in parallel on the service, so both show as in progress until the
single ``/assess`` response arrives. The final states come from the response's own step log.
"""
from __future__ import annotations

from ..i18n import t, localize_html

import time

import streamlit as st

from .. import components as ui
from ..api import ApiClient, ApiError
from ..domain import CATEGORY_LABELS
from ..models import ResultView
from ..state import FAILURE, FORM, RESULTS, AppState, Failure, run_analysis

_STAGES = (
    ("Inputs validated", "Image, title, description and category received."),
    ("Reading the image", "Product type and color supported by the image."),
    ("Reading the listing text", "Type and color claims in the title."),
    ("Comparing supported attributes", "Match, mismatch or uncertainty."),
)

_STEP_FOR_STAGE = {1: "cv", 2: "nlp", 3: "mismatch"}
_STEP_STATE = {"OK": "done", "FAILED": "failed", "SKIPPED": "skipped"}


def _states(phase: str, result: ResultView | None) -> tuple[list[str], int, str]:
    if phase == "validating":
        return ["active", "wait", "wait", "wait"], 8, "Validating inputs…"
    if phase == "analyzing":
        return ["done", "active", "active", "wait"], 30, "Reading the image and the listing text…"
    steps = {s.name: s.status for s in (result.steps if result else ())}
    states = ["done"] + [_STEP_STATE.get(steps.get(_STEP_FOR_STAGE[i], "OK"), "done") for i in (1, 2, 3)]
    return states, 100, "Analysis complete"


def _draw(slot, state: AppState, phase: str, result: ResultView | None = None) -> None:
    sub = state.submission
    assert sub is not None
    states, percent, label = _states(phase, result)
    slot.html(
        localize_html(ui.analysis_card(
            thumb_uri=sub.image.preview_uri,
            thumb_alt=f"Submitted product image: {sub.image.name}",
            title=sub.title,
            category=CATEGORY_LABELS.get(sub.category, sub.category),
            percent=percent,
            stage_label=label,
            stages=[(s, n, d) for s, (n, d) in zip(states, _STAGES)],
            finished=phase == "done",
        ))
    )


def _cancel(state: AppState) -> None:
    state.step = FORM
    state.notice = "Analysis cancelled. Your entries were kept. The service may still have recorded the request; nothing is published."


def render(state: AppState, client: ApiClient) -> None:
    st.html(localize_html(ui.stepper(2)))
    slot = st.empty()
    _draw(slot, state, "validating")
    st.button(t("Cancel"), on_click=_cancel, args=(state,), key="w_cancel")

    def progress(phase: str, result: ResultView | None) -> None:
        _draw(slot, state, phase, result)

    try:
        run_analysis(client, state, progress)
    except ApiError as exc:
        if exc.is_image_error:
            state.errors = {"image": exc.seller_message(client.base_url)}
            state.focus = "image"
            state.step = FORM
        else:
            state.failure = Failure(
                title="Analysis could not be completed",
                message=exc.seller_message(client.base_url),
                code=exc.code or exc.kind,
                request_id=exc.request_id or "",
            )
            state.step = FAILURE
        st.rerun()
        return

    time.sleep(0.6)  # let the completed pipeline be seen before the results replace it
    state.step = RESULTS
    st.rerun()
