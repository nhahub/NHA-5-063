"""Step 3: review results (design sections 6.5 to 6.7)."""
from __future__ import annotations

from ..i18n import t, localize_html

from html import escape as esc

import streamlit as st

from .. import components as ui
from . import quality
from ..api import ApiClient
from ..domain import CATEGORY_LABELS, SEVERITY_LABELS
from ..models import ResultView, Suggestion
from ..presenters import comparison_rows, counts, finding_notes, outcome, review_chips, routing_policy_note
from ..seller_guide import seller_rows, seller_notes, recommend, seller_outcome, technical_view_enabled
from ..presenters import Chip
from ..state import FINISHED, QUEUE, AppState, back_to_form, set_nav, submit_decision

_TERMINAL = {"ACCEPTED", "EDITED", "IGNORED"}


def _suggestion_key(suggestion: Suggestion) -> str:
    return f"w_sugg_{suggestion.suggestion_id}"


# ------------------------------------------------------------------ decisions


def _decide(client: ApiClient, state: AppState, suggestion: Suggestion, choice: str) -> None:
    edited = None
    if choice == "EDIT":
        edited = (st.session_state.get(_suggestion_key(suggestion)) or "").strip()
    submit_decision(client, state, suggestion.suggestion_id, choice, edited)


def _decided_banner(suggestion: Suggestion, status: str, text: str | None) -> str:
    note = suggestion.kind == "REVIEW_NOTE"
    if status == "ACCEPTED":
        head = "Review note acknowledged" if note else "Suggestion accepted"
        detail = "Nothing was published and your original listing is unchanged."
        if text and not note:
            detail = f"Accepted wording: “{text}”. Nothing was published and your original listing is unchanged."
        return ui.decided("success", head, detail)
    if status == "EDITED":
        detail = f"Your wording: “{text}”. " if text else ""
        return ui.decided("success", "Your edit was saved", detail + "Nothing was published and your original listing is unchanged.")
    return ui.decided("neutral", "Suggestion ignored", "No change was made to your listing.")


def _suggestion(client: ApiClient, state: AppState, suggestion: Suggestion, index: int) -> None:
    status = state.effective.get(suggestion.suggestion_id, "PROPOSED")
    locked = status in _TERMINAL
    key = _suggestion_key(suggestion)
    original = suggestion.original_text
    proposed = suggestion.proposed_text

    if suggestion.is_replacement:
        left, right = st.columns(2, gap="medium")
        with left:
            st.html(localize_html(ui.original_pane(original, proposed)))
        with right, st.container(key=f"sl_pane_{index}"):
            st.html(localize_html(ui.suggested_label()))
            start = state.decided_text.get(suggestion.suggestion_id, proposed)
            st.session_state.setdefault(key, start)
            text = st.text_input(t("Suggested title"), key=key, disabled=locked, max_chars=300)
        unchanged = text.strip() == proposed.strip()
        buttons = (
            ("Accept suggestion", "ACCEPT", "primary", locked or not unchanged),
            ("Save edit", "EDIT", "secondary", locked or unchanged or not text.strip()),
            ("Ignore", "IGNORE", "secondary", locked),
        )
        if not locked and not unchanged:
            st.caption(t("You changed the wording. Use Save edit to keep your version."))
    else:
        st.html(localize_html(ui.review_note_pane(proposed, "Check the product before changing its title.", original)))
        buttons = (
            ("Acknowledge note", "ACCEPT", "primary", locked),
            ("Dismiss", "IGNORE", "secondary", locked),
        )

    with st.container(horizontal=True):
        for label, choice, kind, disabled in buttons:
            st.button(
                t(label),
                type=kind,
                disabled=disabled,
                key=f"w_{choice}_{suggestion.suggestion_id}",
                on_click=_decide,
                args=(client, state, suggestion, choice),
            )

    if suggestion.is_replacement:
        st.caption(t("Compare the new wording with the actual product before saving."))
    if locked:
        st.html(localize_html(_decided_banner(suggestion, status, state.decided_text.get(suggestion.suggestion_id))))
    if suggestion.suggestion_id in state.decision_errors:
        st.html(localize_html(ui.inline_alert("danger", "Decision not saved", state.decision_errors[suggestion.suggestion_id])))


def _suggestions(client: ApiClient, state: AppState, result: ResultView) -> None:
    if result.suggestions:
        with st.container(key="sl_card_suggestions"):
            st.html(
                localize_html(ui.card_heading(
                    "Suggested correction",
                    "Check the wording against your product. Nothing is published automatically.",
                ))
            )
            for i, suggestion in enumerate(result.suggestions):
                if i:
                    st.divider()
                _suggestion(client, state, suggestion, i)
        return
    skipped = [s for s in result.skipped if s.code != "FINDING_NOT_ACTIONABLE"]
    if skipped and outcome(result).kind != "clean":
        st.html(
            localize_html('<div class="sl-panel"><h2>No suggestion available</h2>'
            '<p class="sl-card-sub">We need more reliable information before suggesting a change. Check the actual product, then edit the listing if necessary.</p></div>')
        )


# ------------------------------------------------------------------ details


def _details(result: ResultView) -> None:
    rows = [("Listing ID", result.listing_id), ("Mode", result.mode or "-")]
    if result.policy_id:
        rows.append(("Review policy", f"{result.policy_id} ({result.policy_status.lower()})"))
    if result.assessed_at:
        rows.append(("Assessed at", result.assessed_at))
    if result.request_id:
        rows.append(("Request ID", result.request_id))
    if result.duration_ms is not None:
        rows.append(("Service time", f"{result.duration_ms:.0f} ms (wall clock; image and text readers overlap)"))
    if result.provider_status:
        rows.append(("Providers", ", ".join(f"{k}: {v.lower()}" for k, v in result.provider_status.items())))
    if result.evidence_flags:
        rows.append(("Evidence flags", ", ".join(result.evidence_flags)))
    if result.banner:
        rows.append(("Service note", result.banner))
    st.html(
        localize_html('<dl style="margin:0">'
        + "".join(f'<div class="sl-kv"><dt>{esc(k)}</dt><dd>{esc(v)}</dd></div>' for k, v in rows)
        + "</dl>")
    )
    if result.rules:
        st.html(
            localize_html('<p class="sl-fine">Routing rules applied</p><ul class="sl-bullets">'
            + "".join(f"<li><b>{esc(r.rule_id)}</b> · {esc(r.category.lower())} · {esc(r.effect)}</li>" for r in result.rules)
            + "</ul>")
        )

# ------------------------------------------------------------------ screen


def _finish(state: AppState) -> None:
    state.step = FINISHED


def _back_to_queue(state: AppState) -> None:
    state.from_queue = False
    set_nav(state, QUEUE)


def render(state: AppState, client: ApiClient) -> None:
    result = state.result
    if result is None:
        back_to_form(state)
        st.rerun()
        return

    st.html(localize_html(ui.stepper(3)))
    result_outcome = outcome(result)
    st.html(localize_html(ui.banner(seller_outcome(result), [Chip("Next step", "Review details" if result_outcome.kind != "clean" else "Check before publishing")])))
    advice = recommend(result)
    st.html(localize_html(ui.guidance_card(advice.headline, advice.explanation, advice.next_step)))

    if result.has_provider_failure:
        st.html(
            localize_html(ui.inline_alert(
                "warning",
                "Part of the analysis could not run",
                "Please try again. A service issue does not mean your listing is wrong.",
            ))
        )

    left, right = st.columns([1, 1.9], gap="medium")
    image = state.image
    with left:
        st.html(
            localize_html(ui.listing_card(
                image_uri=image.preview_uri if image and image.preview_uri else None,
                image_name=image.name if image else None,
                title=result.listing.title,
                description=result.listing.description,
                category=CATEGORY_LABELS.get(result.listing.category or "", result.listing.category),
            ))
        )
    with right:
        st.html(localize_html(ui.comparison(seller_rows(result), seller_notes(result), seller=True)))

    quality.summary(result)
    _suggestions(client, state, result)
    quality.actions(state, client, result)
    quality.help_panel(state,result)

    with st.container(horizontal=True):
        if state.from_queue:
            st.button(t("← Back to queue"), on_click=_back_to_queue, args=(state,), key="w_backqueue")
        else:
            st.button(t("← Edit listing"), on_click=back_to_form, args=(state,), key="w_edit")
        st.button(t("Finish review"), type="primary", on_click=_finish, args=(state,), key="w_finish")

    if technical_view_enabled():
        with st.expander(t("Technical details (for project team)")):
            st.html(localize_html(ui.banner(result_outcome, review_chips(result))))
            st.html(localize_html(ui.comparison(comparison_rows(result), finding_notes(result))))
            st.caption(t(routing_policy_note(result.policy_status)))
            quality.technical_summary(result)
            if result.suggestions or result.skipped:
                st.write(t("Suggestion diagnostics"))
                st.dataframe([{"Reason":s.reason_code,"Template":s.template_id,"Explanation":s.explanation} for s in result.suggestions]+[{"Reason":s.code,"Template":"—","Explanation":s.detail} for s in result.skipped],hide_index=True)
            _details(result)
