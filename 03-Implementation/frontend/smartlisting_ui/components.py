"""HTML builders for the custom (non-widget) parts of the UI.

Every dynamic string is escaped here. Screens pass raw text and never concatenate markup.
"""
from __future__ import annotations

from html import escape as esc
from typing import Iterable, Optional

from .domain import CONFIDENCE_NOTE
from .icons import icon
from .presenters import Chip, Counts, FindingNote, Outcome, Row, diff_words


def header(badge_text: str, badge_tone: str, badge_title: str = "") -> str:
    return (
        '<header class="sl-header">'
        '<div class="sl-brand">'
        f'<span class="sl-logo" aria-hidden="true">{icon("check", 18, 2.6)}</span>'
        '<span class="sl-brand-name">SmartListing <span>Copilot</span></span></div>'
        f'<span class="sl-badge sl-tone-{esc(badge_tone)}" title="{esc(badge_title)}">'
        f'<span class="sl-dot" aria-hidden="true"></span>{esc(badge_text)}</span>'
        "</header>"
    )


def stepper(current: int) -> str:
    labels = ("Product details", "Analysis", "Review results")
    items = []
    for i, label in enumerate(labels, start=1):
        state = "is-done" if i < current else "is-current" if i == current else ""
        mark = icon("check", 12, 3) if i < current else str(i)
        aria = ' aria-current="step"' if i == current else ""
        items.append(f'<li class="sl-step {state}"{aria}><span class="sl-step-num">{mark}</span>{esc(label)}</li>')
    return f'<ol class="sl-stepper" aria-label="Review progress">{"".join(items)}</ol>'


def hero() -> str:
    return (
        '<section class="sl-hero">'
        '<p class="sl-eyebrow">Listing quality control</p>'
        "<h1>Make every product listing clearer and more consistent.</h1>"
        "<p>Check whether your product photo and title agree, then get clear suggestions on what to fix.</p>"
        "</section>"
    )


def card_heading(title: str, subtitle: str = "") -> str:
    sub = f'<p class="sl-card-sub">{esc(subtitle)}</p>' if subtitle else ""
    return f'<div><h2 class="sl-card-title">{esc(title)}</h2>{sub}</div>'


def field_error(message: str) -> str:
    return f'<p class="sl-error" role="alert">{icon("alert", 14)}<span>{esc(message)}</span></p>'


def hint(text: str) -> str:
    return f'<p class="sl-hint">{esc(text)}</p>'


def error_summary(text: str) -> str:
    return f'<div class="sl-error-summary sl-tone-danger" role="alert">{icon("alert", 16)}<span>{esc(text)}</span></div>'


def inline_alert(tone: str, title: str, body: str, *, live: bool = True) -> str:
    role = ' role="alert"' if live else ""
    return (
        f'<div class="sl-note sl-tone-{esc(tone)}"{role}>'
        f'<span class="sl-note-icon" aria-hidden="true">{icon("alert" if tone == "danger" else "info", 12, 3)}</span>'
        f"<div><b>{esc(title)}</b>{esc(body)}</div></div>"
    )


def how_it_works(service_line: str) -> str:
    steps = (
        ("Read the image", "Product type and color supported by the image."),
        ("Read the listing text", "Extract the type and color claimed in the title."),
        ("Compare attributes", "Explain match, mismatch or uncertainty."),
    )
    rows = "".join(
        f'<li><span class="n">{i}</span><div><strong>{esc(t)}</strong><span class="d">{esc(d)}</span></div></li>'
        for i, (t, d) in enumerate(steps, start=1)
    )
    return (
        '<div class="sl-panel"><h2>How it works</h2>'
        f'<ol class="sl-steps">{rows}</ol>'
        "</div>"
        '<div class="sl-panel"><h2>Scope guardrails</h2><ul class="sl-bullets">'
        "<li>Product type and color only</li>"
        "<li>No size, material or price validation</li>"
        "<li>Fashion Product Images Small is the MVP dataset context</li>"
        f"<li>{esc(service_line)}</li></ul></div>"
    )


def image_preview(data_uri: str, name: str, *, invalid: bool = False) -> str:
    cls = " is-invalid" if invalid else ""
    return (
        f'<div class="sl-preview{cls}"><img src="{esc(data_uri)}" alt="Selected product image: {esc(name)}">'
        f'<span class="name">{esc(name)}</span></div>'
    )


# ---------------------------------------------------------------- analysis


_STAGE_STATUS = {"done": "Done", "active": "In progress", "wait": "Waiting", "failed": "Failed", "skipped": "Skipped"}


def analysis_card(
    *,
    thumb_uri: str,
    thumb_alt: str,
    title: str,
    category: str,
    percent: int,
    stage_label: str,
    stages: Iterable[tuple[str, str, str]],
    finished: bool = False,
) -> str:
    items = []
    for i, (state, name, detail) in enumerate(stages, start=1):
        mark = (
            icon("check", 12, 3.2)
            if state == "done"
            else icon("x", 12, 3)
            if state == "failed"
            else "<i></i>"
            if state == "active"
            else str(i)
        )
        items.append(
            f'<li class="is-{state}"><span class="dot">{mark}</span>'
            f'<div class="t"><strong>{esc(name)}</strong><span>{esc(detail)}</span></div>'
            f'<span class="s">{_STAGE_STATUS[state]}</span></li>'
        )
    done = " is-done" if finished else ""
    return (
        f'<section class="sl-analysis{done}" aria-labelledby="sl-analysis-title">'
        '<div class="sl-analysis-head">'
        f'<div class="sl-thumb"><img src="{esc(thumb_uri)}" alt="{esc(thumb_alt)}"></div>'
        '<div><p class="sl-eyebrow">Step 2 · Analysis</p>'
        f'<h2 id="sl-analysis-title">{"Analysis complete" if finished else "Analyzing listing…"}</h2>'
        "<p>Comparing what the image shows with what your text claims.</p>"
        f'<div class="sl-chips"><span class="sl-chip"><b data-sl-verbatim>{esc(title)}</b></span>'
        f'<span class="sl-chip">{esc(category)}</span></div></div></div>'
        '<div class="sl-analysis-body">'
        f'<div class="sl-progress-meta"><span>{esc(stage_label)}</span><span>{percent}%</span></div>'
        f'<div class="sl-bar" role="progressbar" aria-label="Analysis progress" aria-valuemin="0" aria-valuemax="100" '
        f'aria-valuenow="{percent}" aria-valuetext="{percent}% complete, {esc(stage_label)}"><i style="width:{percent}%"></i></div>'
        f'<ol class="sl-pipeline" aria-live="polite">{"".join(items)}</ol></div>'
        '<p class="sl-analysis-foot">Duplicate submission is blocked while the analysis runs.</p>'
        "</section>"
    )


# ---------------------------------------------------------------- results


def banner(outcome: Outcome, chips: list[Chip]) -> str:
    chip_html = "".join(
        f'<span class="sl-chip" title="{esc(c.title)}">{esc(c.label)}: <b>{esc(c.value)}</b></span>' for c in chips
    )
    return (
        f'<section class="sl-banner sl-tone-{esc(outcome.tone)}" aria-labelledby="sl-outcome">'
        f'<span class="sl-banner-icon" aria-hidden="true">{icon(outcome.icon, 22, 2.6)}</span>'
        '<div class="sl-banner-body"><div class="sl-banner-top"><div>'
        '<p class="sl-eyebrow">Analysis summary</p>'
        f'<h2 id="sl-outcome">{esc(outcome.headline)}</h2></div>'
        f'<span class="sl-badge sl-tone-{esc(outcome.tone)}">{icon(outcome.icon, 12, 3)}{esc(outcome.badge)}</span></div>'
        f"<p>{esc(outcome.summary)}</p>"
        f'<div class="sl-chips">{chip_html}</div></div></section>'
    )


def tiles(counts: Counts) -> str:
    def tile(value: int, label: str, cls: str = "") -> str:
        return f'<div class="sl-tile {cls}"><b>{value}</b><span>{esc(label)}</span></div>'

    return (
        '<div class="sl-tiles" role="group" aria-label="Attribute counts">'
        + tile(counts.checked, "Attributes checked")
        + tile(counts.consistent, "Consistent", "t-ok")
        + tile(counts.needs_review, "Needs review", "t-warn")
        + tile(counts.uncertain, "Uncertain", "t-info")
        + "</div>"
    )


def listing_card(
    *, image_uri: Optional[str], image_name: Optional[str], title: str, description: Optional[str], category: Optional[str]
) -> str:
    if image_uri:
        media = (
            f'<img src="{esc(image_uri)}" alt="Submitted product image{": " + esc(image_name) if image_name else ""}">'
            + (f'<div class="fname">{esc(image_name)}</div>' if image_name else "")
        )
    else:
        media = '<div class="noimg" role="img" aria-label="Image preview unavailable">Image preview is not available for stored listings.</div>'

    def kv(label: str, value: Optional[str]) -> str:
        verbatim = " data-sl-verbatim" if label in ("Title", "Description") else ""
        return f'<div class="sl-kv"><dt>{esc(label)}</dt><dd{verbatim}>{esc(value) if value else "—"}</dd></div>'

    return (
        '<div class="sl-panel sl-listing"><h2>Submitted listing</h2>'
        f"{media}<dl style=\"margin:0\">"
        + kv("Title", title)
        + kv("Description", description)
        + kv("Seller-stated category", category)
        + "</dl></div>"
    )


def _cell(text: str, note: str, muted: bool, *, swatch: bool = False) -> str:
    pill = "muted" if muted else "plain"
    extra = f'<span class="sl-cell-note">{esc(note)}</span>' if note else ""
    palette={'black':'#202124','white':'#ffffff','grey / silver':'#a0a5ac','blue':'#2865c8','brown':'#905638','beige / nude':'#d7c0a3','red':'#c93238','pink':'#e37ca6','purple':'#8554a2','green':'#3b8551','yellow':'#e8c72e','orange':'#e58b35','gold':'#ba963d'}
    hue=palette.get(text.casefold()) if swatch else None
    dot=f'<span class="sl-color-dot" style="background:{hue}" aria-hidden="true"></span>' if hue else ''
    return f'<span class="sl-pill {pill}">{dot}{esc(text)}</span>{extra}'


def comparison(rows: list[Row], notes: list[FindingNote], *, seller: bool = False) -> str:
    body = "".join(
        "<tr>"
        f'<td class="attr">{esc(r.attribute)}</td>'
        f"<td>{_cell(r.image.text, r.image.note, r.image.muted, swatch=seller and r.attribute=='Color')}</td>"
        f"<td>{_cell(r.claim.text, r.claim.note, r.claim.muted, swatch=seller and r.attribute=='Color')}</td>"
        f'<td><span class="sl-pill sl-tone-{esc(r.status_tone)}">{icon(r.status_icon, 12, 3)}{esc(r.status_label)}</span></td>'
        "</tr>"
        for r in rows
    )
    note_html = "".join(
        f'<div class="sl-note sl-tone-{esc(n.tone)}"><span class="sl-note-icon" aria-hidden="true">{icon(n.icon, 12, 3)}</span>'
        f"<div><b>{esc(n.title)}</b>{esc(n.body)}</div></div>"
        for n in notes
    )
    intro = "We check the product type and color against your title. A possible color still needs your confirmation." if seller else CONFIDENCE_NOTE + " Only product type and color are in scope."
    heading = "Photo and title check" if seller else "Attribute comparison"
    return (
        f'<div class="sl-panel"><h2>{esc(heading)}</h2>'
        f'<p class="sl-card-sub" style="margin:-6px 0 12px">{esc(intro)}</p>'
        '<div class="sl-table-wrap"><table class="sl-table">'
        f"<thead><tr><th scope=\"col\">Attribute</th><th scope=\"col\">{'Photo suggests' if seller else 'Image-supported'}</th>"
        f'<th scope="col">{"Your title says" if seller else "Text claim"}</th><th scope="col">Status</th></tr></thead>'
        f"<tbody>{body}</tbody></table></div>"
        f'<div class="sl-notes">{note_html}</div></div>'
    )


# ---------------------------------------------------------------- suggestions


def _marked(tokens: list[tuple[str, bool]], cls: str) -> str:
    return " ".join(f'<mark class="{cls}">{esc(w)}</mark>' if changed else esc(w) for w, changed in tokens)


def original_pane(title: str, proposed: str) -> str:
    left, _ = diff_words(title, proposed)
    return (
        '<div class="sl-pane"><div class="sl-pane-label">Original</div>'
        f'<p class="sl-fieldname">Title</p><div class="sl-box">{_marked(left, "sl-del")}</div></div>'
    )


def suggested_label() -> str:
    return '<div class="sl-pane-label">Suggested <span class="sl-tag">editable</span></div>'


def review_note_pane(note: str, explanation: str, title: str) -> str:
    return (
        '<div class="sl-pane"><div class="sl-pane-label">Review note <span class="sl-tag">not for publishing</span></div>'
        f'<div class="sl-box sl-review-note">{esc(note)}</div>'
        f'<p class="sl-fine">{esc(explanation)}</p>'
        f'<p class="sl-fine">Current title: <span data-sl-verbatim>{esc(title)}</span></p></div>'
    )


def decided(tone: str, headline: str, detail: str) -> str:
    return (
        f'<div class="sl-decided sl-tone-{esc(tone)}" role="status">{icon("check", 18, 2.6)}'
        f"<div><b>{esc(headline)}</b>{esc(detail)}</div></div>"
    )


# ---------------------------------------------------------------- queue


def queue_row(title: str, listing_id: str, state_label: str, tone: str, severity: str, reasons: str, assessed: str) -> str:
    return (
        '<div class="sl-row"><div class="main">'
        f'<div class="title">{esc(title)}</div>'
        f'<div class="meta">{esc(listing_id)} · {esc(assessed)}</div></div>'
        '<div class="sl-chips">'
        f'<span class="sl-badge sl-tone-{esc(tone)}">{esc(state_label)}</span>'
        f'<span class="sl-chip">Severity: <b>{esc(severity)}</b></span>'
        f'<span class="sl-chip">{esc(reasons)}</span></div></div>'
    )


def empty_state(title: str, body: str) -> str:
    return f'<div class="sl-empty"><b>{esc(title)}</b>{esc(body)}</div>'


def guidance_card(headline: str, explanation: str, next_step: str) -> str:
    return (
        '<section class="sl-panel sl-guidance" aria-label="Recommended next step">'
        '<div class="sl-guidance-content"><p class="sl-eyebrow">Copilot recommendation</p>'
        f'<h2>{esc(headline)}</h2><p>{esc(explanation)}</p>'
        f'<div class="sl-guidance-step"><b>What to do next</b><span>{esc(next_step)}</span></div></div></section>'
    )
