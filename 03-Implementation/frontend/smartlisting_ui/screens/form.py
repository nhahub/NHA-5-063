"""Step 1: product input (design section 6.1 to 6.3)."""
from __future__ import annotations

from ..i18n import t, localize_html

import streamlit as st

from .. import components as ui
from ..domain import ALLOWED_IMAGE_TYPES, CATEGORIES, CATEGORY_LABELS, MAX_DESCRIPTION_CHARS, MAX_TITLE_CHARS, MAX_IMAGE_BYTES
from ..presenters import error_summary
from ..state import K_CATEGORY, K_DESCRIPTION, K_TITLE, AppState, apply_sample, make_image, remove_image, submit_form
from .chrome import ServiceStatus, focus_field

_CATEGORY_VALUES = [value for _, value in CATEGORIES]


def _sync_draft(state: AppState) -> None:
    """Copy widget values into the draft. Also runs inside the submit callback, before validation."""
    draft = state.draft
    draft.title = st.session_state.get(K_TITLE, draft.title) or ""
    draft.description = st.session_state.get(K_DESCRIPTION, draft.description) or ""
    draft.category = st.session_state.get(K_CATEGORY, draft.category)


def _on_submit(state: AppState) -> None:
    _sync_draft(state)
    submit_form(state)


def _field(name: str, errors: dict[str, str]) -> st.delta_generator.DeltaGenerator:
    """A keyed container; the key carries the invalid state so CSS can outline the field."""
    return st.container(key=f"sl_invalid_{name}" if name in errors else f"sl_ok_{name}")


def _label(text: str) -> None:
    st.html(localize_html(f'<p class="sl-fieldname">{text} <span class="sl-req">(required)</span></p>'))


def render(state: AppState, status: ServiceStatus) -> None:
    st.html(localize_html(ui.stepper(1)))
    st.html(localize_html(ui.hero()))

    if state.notice:
        st.info(t(state.notice))
        state.notice = ""
    if not status.reachable:
        st.html(localize_html(ui.inline_alert("danger", "Analysis service not reachable", "You can fill in the form now. Please try again later or contact support if the check is still unavailable.")))

    draft, errors = state.draft, state.errors
    st.session_state.setdefault(K_TITLE, draft.title)
    st.session_state.setdefault(K_DESCRIPTION, draft.description)
    if draft.category in _CATEGORY_VALUES:
        st.session_state.setdefault(K_CATEGORY, draft.category)

    main, side = st.columns([1.55, 1], gap="large")
    with side:
        st.html(localize_html(ui.how_it_works(status.summary)))

    with main, st.container(key="sl_card_form"):
        st.html(localize_html(ui.card_heading("Product information", "All fields are required.")))

        with _field("image", errors):
            _label("Product image")
            if draft.image is None:
                uploaded = st.file_uploader(
                    t("Product image (required)"),
                    type=list(ALLOWED_IMAGE_TYPES),
                    key=f"w_image_{state.uploader_nonce}",
                    label_visibility="collapsed",
                )
                if uploaded is not None:
                    draft.image = make_image(uploaded.name, uploaded.type, uploaded.getvalue())
                    errors.pop("image", None)
                    st.rerun()
            else:
                st.html(localize_html(ui.image_preview(draft.image.preview_uri, draft.image.name, invalid="image" in errors)))
                meta = f"{len(draft.image.data) / 1024:.1f} KB" if draft.image.data else "Size unavailable"
                st.caption(f"{draft.image.name} · {t(meta)} · {t('JPEG or PNG')} · {t('up to')} {MAX_IMAGE_BYTES // (1024 * 1024)} MB")
                if len(draft.image.data) > MAX_IMAGE_BYTES:
                    st.html(localize_html(ui.field_error("This image is larger than the 10 MB limit. Choose a smaller image.")))
                image_actions = st.columns(2)
                image_actions[0].button(t("Replace image"), key="w_replace_image", type="tertiary", on_click=remove_image, args=(state,))
                image_actions[1].button(t("Remove image"), key="w_remove_image", type="tertiary", on_click=remove_image, args=(state,))
            if "image" in errors:
                st.html(localize_html(ui.field_error(errors["image"])))

        with _field("title", errors):
            st.text_input(
                t("Product title"),
                key=K_TITLE,
                placeholder=t("e.g. Men's white running sneakers"),
                max_chars=MAX_TITLE_CHARS,
                required=True,
            )
            title_value = st.session_state.get(K_TITLE, draft.title) or ""
            st.caption(t(f"{len(title_value)} / {MAX_TITLE_CHARS} characters"))
            if "title" in errors:
                st.html(localize_html(ui.field_error(errors["title"])))

        with _field("description", errors):
            st.text_area(
                t("Product description"),
                key=K_DESCRIPTION,
                placeholder=t("Enter seller-authored listing text"),
                max_chars=MAX_DESCRIPTION_CHARS,
                height=110,
                required=True,
            )
            description_value = st.session_state.get(K_DESCRIPTION, draft.description) or ""
            st.caption(t(f"{len(description_value)} / {MAX_DESCRIPTION_CHARS} characters"))
            st.html(localize_html(ui.hint("Saved with the listing. Type and color are currently read from the title.")))
            if "description" in errors:
                st.html(localize_html(ui.field_error(errors["description"])))

        with _field("category", errors):
            st.selectbox(
                t("Seller-stated category"),
                options=_CATEGORY_VALUES,
                index=None,
                format_func=lambda v: t(CATEGORY_LABELS.get(v, v)),
                placeholder=t("Select category"),
                key=K_CATEGORY,
                required=True,
            )
            st.html(localize_html(ui.hint("The five product classes the model was trained on.")))
            if "category" in errors:
                st.html(localize_html(ui.field_error(errors["category"])))

        if errors:
            st.html(localize_html(ui.error_summary(error_summary(len(errors)))))

        st.button(t("Analyze listing →"), type="primary", width="stretch", on_click=_on_submit, args=(state,), key="w_submit")
        st.button(t("Fill with sample listing"), type="tertiary", width="stretch", on_click=apply_sample, args=(state,), key="w_sample")
        if state.sample_note:
            st.caption(t(state.sample_note))

    _sync_draft(state)
    if state.focus:
        focus_field(list(errors))
        state.focus = None
