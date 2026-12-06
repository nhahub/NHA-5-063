"""Page chrome: brand header, service badge, section navigation and focus helpers."""
from __future__ import annotations

from ..i18n import t, localize_html

import json
from dataclasses import dataclass

import streamlit as st

from .. import components as ui
from ..api import ApiClient, ApiError
from ..settings import Settings
from ..state import K_NAV, QUEUE, REVIEW, ANALYTICS, AppState
from ..theme import run_script
from ..seller_guide import technical_view_enabled


@dataclass(frozen=True)
class ServiceStatus:
    reachable: bool
    live: bool  # every provider is real
    banner: str = ""

    @property
    def badge(self) -> tuple[str, str]:
        if not self.reachable:
            return "Service offline", "danger"
        if self.live:
            return "Live analysis", "success"
        return "Demo mode", "warning"

    @property
    def summary(self) -> str:
        if not self.reachable:
            return "The analysis service is not reachable right now"
        if self.live:
            return "Ready to check your photo and title"
        return "You are viewing demonstration results, not live product checks"


@st.cache_data(ttl=15, show_spinner=False)
def _probe(url: str, connect_timeout: float) -> ServiceStatus:
    client = ApiClient(url, connect_timeout=connect_timeout, timeout=5)
    try:
        body = client.health()
    except ApiError:
        return ServiceStatus(False, False)
    finally:
        client.close()
    providers = (body.get("providers") or {}).values()
    live = body.get("mode") == "REAL" and bool(providers) and all(not p.get("is_stub") for p in providers)
    return ServiceStatus(True, live, str(body.get("banner", "")))


def service_status(settings: Settings) -> ServiceStatus:
    return _probe(settings.api_url, settings.connect_timeout)


def _nav_changed(state: AppState) -> None:
    value = st.session_state.get(K_NAV)
    if value is None:  # clicking the active segment deselects it; keep the current section
        st.session_state[K_NAV] = state.nav
        return
    state.nav = value


def render(state: AppState, status: ServiceStatus) -> None:
    text, tone = status.badge
    st.html(localize_html(ui.header(t(text), tone, status.banner if technical_view_enabled() else "")))
    st.session_state.setdefault(K_NAV, state.nav)
    st.segmented_control(
        t("Section"),
        options=[REVIEW, QUEUE, ANALYTICS],
        format_func=lambda v: t({REVIEW: "Review a listing", QUEUE: "Review queue", ANALYTICS: "Quality analytics"}[v]),
        key=K_NAV,
        on_change=_nav_changed,
        args=(state,),
        label_visibility="collapsed",
    )


def focus_field(names: list[str]) -> None:
    """Mark invalid fields for assistive tech and move focus to the first one."""
    selectors = json.dumps(names)
    run_script(
        f"""
(function () {{
  var doc = (window.frameElement ? window.parent.document : document);
  var names = {selectors};
  function apply() {{
    var first = null;
    names.forEach(function (name) {{
      var box = doc.querySelector('.st-key-sl_invalid_' + name);
      if (!box) return;
      var target = box.querySelector('input, textarea, [role="combobox"], button');
      if (!target) return;
      target.setAttribute('aria-invalid', 'true');
      var msg = box.querySelector('.sl-error');
      if (msg) {{ msg.id = 'sl-err-' + name; target.setAttribute('aria-describedby', msg.id); }}
      if (!first) first = target;
    }});
    if (first) {{ first.focus({{preventScroll: false}}); }}
  }}
  window.setTimeout(apply, 80);
}})();
"""
    )
