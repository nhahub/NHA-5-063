"""SmartListing Copilot: Streamlit front end. Run with ``streamlit run app.py``."""
from __future__ import annotations

import streamlit as st

st.set_page_config(
    page_title="SmartListing Copilot",
    page_icon=":material/check_box:",
    layout="wide",
    initial_sidebar_state="collapsed",
)

from smartlisting_ui import state as S  # noqa: E402
from smartlisting_ui import theme  # noqa: E402
from smartlisting_ui.i18n import LANG_KEY, RTL_CSS, set_language  # noqa: E402
from smartlisting_ui.api import ApiClient  # noqa: E402
from smartlisting_ui.screens import analysis, analytics, chrome, failure, form, queue, results  # noqa: E402
from smartlisting_ui.settings import load_settings  # noqa: E402


@st.cache_resource(show_spinner=False)
def _client(url: str, connect_timeout: float, timeout: float) -> ApiClient:
    return ApiClient(url, connect_timeout=connect_timeout, timeout=timeout)


def main() -> None:
    settings = load_settings()
    client = _client(settings.api_url, settings.connect_timeout, settings.request_timeout)
    state = S.app_state()

    theme.inject()
    with st.container(key="sl_language_control"):
        locale = st.radio("Language / اللغة", ["en", "ar"],
            format_func=lambda value: "العربية" if value == "ar" else "English",
            key=LANG_KEY, horizontal=True, label_visibility="visible")
    set_language(locale)
    if locale == "ar":
        st.html(RTL_CSS)
    status = chrome.service_status(settings)
    chrome.render(state, status)

    if state.nav == S.ANALYTICS:
        analytics.render(state, client)
    elif state.nav == S.QUEUE:
        queue.render(state, client, settings)
    elif state.step == S.FORM:
        form.render(state, status)
    elif state.step == S.ANALYSIS:
        analysis.render(state, client)
    elif state.step == S.RESULTS:
        results.render(state, client)
    elif state.step == S.FAILURE:
        failure.render_failure(state, settings)
    elif state.step == S.FINISHED:
        failure.render_finished(state)


main()
