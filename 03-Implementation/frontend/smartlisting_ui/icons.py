"""Icons drawn with CSS masks.

``st.html`` strips inline ``<svg>``, so each glyph is a data-URI mask in the global stylesheet and
the markup is a plain ``<span>`` that inherits ``currentColor``. Always decorative: text carries the meaning.
"""
from __future__ import annotations

from urllib.parse import quote

_PATHS = {
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "alert": '<path d="M12 6v8"/><path d="M12 17.6v.2"/>',
    "info": '<path d="M12 10.5v7"/><path d="M12 6.4v.2"/>',
    "dash": '<path d="M7 12h10"/>',
    "x": '<path d="M7 7l10 10M17 7L7 17"/>',
}


def _data_uri(body: str) -> str:
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#000" '
        f'stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
    )
    return "url(\"data:image/svg+xml," + quote(svg, safe="/:=,;") + "\")"


def css() -> str:
    rules = [
        f".sl-i-{name}{{-webkit-mask-image:{_data_uri(body)};mask-image:{_data_uri(body)}}}"
        for name, body in _PATHS.items()
    ]
    base = (
        ".sl-icon{display:inline-block;flex:none;width:1em;height:1em;vertical-align:-.15em;background:currentColor;"
        "-webkit-mask-repeat:no-repeat;mask-repeat:no-repeat;-webkit-mask-position:center;mask-position:center;"
        "-webkit-mask-size:contain;mask-size:contain}"
    )
    return base + "".join(rules)


def icon(name: str, size: int = 16, stroke: float = 0) -> str:  # stroke kept for call-site compatibility
    return f'<span class="sl-icon sl-i-{name}" style="width:{size}px;height:{size}px" aria-hidden="true"></span>'
