"""Review queue: listings the service routed to review (FR-019)."""
from __future__ import annotations

from ..i18n import t, localize_html

from datetime import datetime

import streamlit as st

from .. import components as ui
from ..api import ApiClient, ApiError
from ..domain import QUEUE_LABELS, SEVERITY_LABELS
from ..models import ResultView, parse_listing
from ..settings import Settings
from ..state import AppState, open_stored_listing

_STATES = {"ALL": "All awaiting review", "NEEDS_REVIEW": "Needs review", "HIGH_PRIORITY": "High priority", "RESOLVED": "Resolved after reassessment", "HISTORY": "All review history"}
_SORTS = {"priority": "Priority", "severity": "Severity", "oldest": "Oldest first", "newest": "Newest first"}
_TONE = {"HIGH_PRIORITY": "danger", "NEEDS_REVIEW": "warning", "READY": "success"}
K_STATE, K_SORT, K_SEARCH = "w_queue_state", "w_queue_sort", "w_queue_search"


def _reset_page(state: AppState) -> None:
    state.queue.state = st.session_state[K_STATE]
    state.queue.sort = st.session_state[K_SORT]
    state.queue.page = 0


def _page(state: AppState, delta: int) -> None:
    state.queue.page = max(0, state.queue.page + delta)


def _when(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).strftime("%d %b %Y, %H:%M")
    except ValueError:
        return iso or "time unknown"


def _reasons(result: ResultView) -> str:
    codes = [f.reason_code for f in result.findings if f.status != "MATCH" and f.reason_code]
    labels={"TYPE_CONFLICT":"Check product type", "COLOR_CONFLICT":"Check color", "LOW_CONFIDENCE":"Confirm details", "IMAGE_PREDICTION_UNKNOWN":"Confirm photo details", "PROVIDER_FAILURE":"Try check again", "UNSUPPORTED_CATEGORY":"Check category", "IMAGE_SCOPE_DISAGREEMENT":"Confirm product type", "TEXT_CLAIM_UNCERTAIN":"Clarify title", "TEXT_CLAIM_ABSENT":"Add missing detail"}
    return ", ".join(dict.fromkeys(labels.get(code,"Check details") for code in codes)) or "Review details"


def render(state: AppState, client: ApiClient, settings: Settings) -> None:
    st.html(
        localize_html('<section class="sl-hero"><p class="sl-eyebrow">Catalog review</p>'
        "<h1>Review queue</h1><p>Listings the service routed to a person, most urgent first.</p></section>")
    )
    st.session_state.setdefault(K_STATE, state.queue.state)
    st.session_state.setdefault(K_SORT, state.queue.sort)

    with st.container(key="sl_card_queue"):
        filters = st.columns([1, 1, 1.5])
        filters[0].selectbox(t("Show"), list(_STATES), format_func=lambda v: t(_STATES[v]), key=K_STATE, on_change=_reset_page, args=(state,))
        filters[1].selectbox(t("Sort by"), list(_SORTS), format_func=lambda v: t(_SORTS[v]), key=K_SORT, on_change=_reset_page, args=(state,))
        filters[2].text_input(t("Search this page"), key=K_SEARCH, placeholder=t("Listing title or ID"))

        size = settings.queue_page_size
        try:
            body = client.review_queue(
                state=state.queue.state if state.queue.state in {"NEEDS_REVIEW", "HIGH_PRIORITY"} else None,
                lifecycle={"RESOLVED":"resolved", "HISTORY":"all"}.get(state.queue.state,"awaiting"),
                sort=state.queue.sort,
                limit=size,
                offset=state.queue.page * size,
            )
        except ApiError as exc:
            st.html(localize_html(ui.inline_alert("danger", "The queue could not be loaded", exc.seller_message(client.base_url))))
            st.button(t("Try again"), key="w_queue_retry")
            return

        items = [(r, parse_listing(item)) for item in body.get("items") or [] for r in [item]]
        items = [(raw, parsed) for raw, parsed in items if parsed is not None]
        resolutions = body.get("resolutions") or {}
        total = int(body.get("total_matching") or 0)
        query = (st.session_state.get(K_SEARCH) or "").strip().casefold()
        if query:
            items = [(raw, parsed) for raw, parsed in items
                     if query in parsed.listing.title.casefold() or query in parsed.listing_id.casefold()
                     or query in str(resolutions.get(parsed.listing_id,{}).get("corrected_title", "")).casefold()]
        if not items:
            title = "No listings match this search" if query else "No resolved reviews yet" if state.queue.state == "RESOLVED" else "Nothing is waiting for review"
            detail = "Try another title or listing ID. Search applies to the currently loaded page." if query else "Listings routed to review will appear here."
            st.html(localize_html(ui.empty_state(title, detail)))
        for _, parsed in items:
            resolved = resolutions.get(parsed.listing_id)
            row, action = st.columns([6, 1], vertical_alignment="center")
            with row:
                st.html(
                    localize_html(ui.queue_row(
                        parsed.listing.title,
                        parsed.listing_id,
                        "Resolved" if resolved else QUEUE_LABELS.get(parsed.review_state, parsed.review_state),
                        "success" if resolved else _TONE.get(parsed.review_state, "neutral"),
                        "None in recheck" if resolved else SEVERITY_LABELS.get(parsed.overall_severity, parsed.overall_severity),
                        "Both checked details agree" if resolved else _reasons(parsed),
                        _when(parsed.assessed_at),
                    ))
                )
                if resolved:
                    lo, hi = resolved['before_lower'], resolved['before_upper']
                    before = str(lo) if lo == hi else f'{lo}–{hi}'
                    st.caption(t(f"Corrected: {resolved['corrected_title']} · Consistency: {before} → {resolved['after_score']}/100 · Original retained"))
            with action:
                st.button(
                    t("Open"),
                    key=f"w_open_{parsed.listing_id}",
                    on_click=open_stored_listing,
                    args=(client, state, parsed.listing_id, parsed),
                )

        first = state.queue.page * size + 1 if items else 0
        last = state.queue.page * size + len(items)
        with st.container(horizontal=True, vertical_alignment="center"):
            st.button(t("Previous"), disabled=state.queue.page == 0, on_click=_page, args=(state, -1), key="w_prev")
            st.button(t("Next"), disabled=not body.get("has_more"), on_click=_page, args=(state, 1), key="w_next")
            if items:
                st.caption(t(f"Showing {first}–{last} of {total}" + (" · search is limited to this page" if query else "")))
        if body.get("scan_truncated"):
            st.caption(t("The service stopped scanning early, so this list may be incomplete."))
        if body.get("note"):
            st.caption(t(str(body["note"])))
