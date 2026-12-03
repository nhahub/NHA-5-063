"""Pure functions that turn a :class:`ResultView` into what the screens show.

No Streamlit and no I/O here, so every rule below is unit-tested. Severity, review state and
routing are never recomputed; they are read from the service. The presenters only decide wording.
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass
from typing import Optional

from .domain import (
    ATTRIBUTE_LABELS,
    ATTRIBUTE_NOUNS,
    ATTRIBUTE_ORDER,
    INCONSISTENCY_LABELS,
    MAX_DESCRIPTION_CHARS,
    MAX_TITLE_CHARS,
    QUEUE_LABELS,
    REASON_EXPLANATIONS,
    SEVERITY_LABELS,
    SEVERITY_RANK,
    STATUS_LABELS,
    format_value,
    humanize_code,
)
from .models import Finding, ResultView

# --------------------------------------------------------------------------- outcome

# Present the service's evidence flags, not a second quality classifier.
_QUALITY_NOTES = {
    "IMAGE_LOW_BRIGHTNESS": "The image was flagged as dark. Check lighting or use a clearer photo.",
    "IMAGE_TOO_BRIGHT": "The image was flagged as too bright. Check exposure.",
    "IMAGE_LOW_RESOLUTION": "The image was flagged as low resolution. Try a larger image.",
    "IMAGE_BLUR": "The image was flagged as blurred. Try a sharper photo.",
    "IMAGE_BLURRY": "The image was flagged as blurred. Try a sharper photo.",
    "IMAGE_UNREADABLE": "The image was flagged as unreadable. Try a valid image file.",
}

def quality_flags(result: ResultView) -> tuple[str, ...]:
    return tuple(sorted(set(result.evidence_flags) & _QUALITY_NOTES.keys()))



@dataclass(frozen=True)
class Outcome:
    kind: str  # clean | mismatch | priority | uncertain
    tone: str  # success | warning | danger | info
    icon: str
    headline: str
    summary: str
    badge: str


def outcome(result: ResultView) -> Outcome:
    statuses = {f.status for f in result.findings}
    mismatched = [f for f in result.findings if f.status == "MISMATCH"]
    names = " and ".join(ATTRIBUTE_NOUNS.get(f.attribute, f.attribute.lower()) for f in _ordered(mismatched))

    if result.review_state == "HIGH_PRIORITY":
        summary = (
            f"The listing text and the image disagree on {names}. Review it before relying on this listing."
            if mismatched
            else "This listing needs priority review. Open the details below."
        )
        return Outcome("priority", "danger", "alert", "High-priority review", summary, "High priority")

    if result.review_state == "READY" and not mismatched and "UNDETERMINED" not in statuses:
        return Outcome(
            "clean",
            "success",
            "check",
            "No mismatch detected",
            "No mismatch was detected in the supported attributes. This is not proof of correctness.",
            "No mismatch",
        )

    if mismatched:
        return Outcome(
            "mismatch",
            "warning",
            "alert",
            "Review recommended",
            f"The listing text and the image disagree on {names}.",
            "Review recommended",
        )

    if statuses == {"MATCH"} and "IMAGE_SELLER_CATEGORY_CONFLICT" in result.evidence_flags and not result.has_provider_failure:
        return Outcome("uncertain", "info", "info", "Seller category review recommended",
                       "The selected seller category differs from the image-supported candidate. The title comparisons are reported separately.",
                       "Category review")

    if statuses == {"MATCH"} and quality_flags(result) and not result.has_provider_failure:
        return Outcome("uncertain", "info", "info", "Image quality review recommended",
                       "The supported attributes agree, but the service flagged image quality. Review the image before relying on the result.",
                       "Image quality review")
    if result.has_provider_failure:
        summary = "Part of the analysis could not run. No match or mismatch is inferred for the affected attributes."
    else:
        summary = "Some attributes could not be confirmed. No match or mismatch is inferred for them."
    return Outcome("uncertain", "info", "info", "Manual review recommended", summary, "Uncertain")


# --------------------------------------------------------------------------- counts and chips


@dataclass(frozen=True)
class Counts:
    checked: int
    consistent: int
    needs_review: int
    uncertain: int  # undetermined + not stated, so the four tiles always reconcile


def counts(result: ResultView) -> Counts:
    findings = result.findings
    consistent = sum(f.status == "MATCH" for f in findings)
    needs_review = sum(f.status == "MISMATCH" for f in findings)
    return Counts(len(findings), consistent, needs_review, len(findings) - consistent - needs_review)


@dataclass(frozen=True)
class Chip:
    label: str
    value: str
    title: str = ""


def routing_policy_note(status: str) -> str:
    if status == "M4_APPROVED":
        return "Routing baseline approved by Member 4; independent and supervisor approval are separate."
    if status == "PROPOSED":
        return "Review routing follows an interim policy that has not been approved yet."
    return "The historical assessment does not record its routing approval status."


def review_chips(result: ResultView) -> list[Chip]:
    reasons: list[str] = []
    for finding in result.findings:
        if finding.status != "MATCH" and finding.reason_code and finding.reason_code not in reasons:
            reasons.append(finding.reason_code)
    reasons.extend(flag for flag in quality_flags(result) if flag not in reasons)
    if "IMAGE_SELLER_CATEGORY_CONFLICT" in result.evidence_flags:
        reasons.append("SELLER_CATEGORY_CONFLICT")
    chips = [
        Chip("Reason code", ", ".join(reasons) if reasons else "none"),
        Chip("Severity", SEVERITY_LABELS.get(result.overall_severity, humanize_code(result.overall_severity))),
        Chip(
            "Inconsistency level",
            INCONSISTENCY_LABELS.get(result.inconsistency_level, humanize_code(result.inconsistency_level)),
        ),
        Chip("Queue", QUEUE_LABELS.get(result.review_state, humanize_code(result.review_state))),
    ]
    if result.policy_status:
        chips.append(
            Chip(
                "Routing policy",
                "M4 approved" if result.policy_status == "M4_APPROVED" else humanize_code(result.policy_status),
                routing_policy_note(result.policy_status),
            )
        )
    return chips


# --------------------------------------------------------------------------- comparison


@dataclass(frozen=True)
class Cell:
    text: str
    note: str = ""
    muted: bool = False


@dataclass(frozen=True)
class Row:
    attribute: str
    image: Cell
    claim: Cell
    status: str
    status_label: str
    status_tone: str
    status_icon: str


_STATUS_STYLE = {
    "MATCH": ("success", "check"),
    "MISMATCH": ("warning", "alert"),
    "MISSING": ("neutral", "dash"),
    "UNDETERMINED": ("info", "info"),
}


def _ordered(findings: list[Finding]) -> list[Finding]:
    order = {name: i for i, name in enumerate(ATTRIBUTE_ORDER)}
    return sorted(findings, key=lambda f: order.get(f.attribute, len(order)))


def _percent(value: Optional[float]) -> str:
    if value is None:
        return ""
    pct = value * 100
    if 99 <= pct < 99.95:
        return f"{pct:.1f}%"  # never round a 99.8% score up to a perfect-looking 100%
    return f"{round(pct)}%"


def comparison_rows(result: ResultView) -> list[Row]:
    rows = []
    for f in _ordered(list(result.findings)):
        # Comparison uncertainty is not the same as a missing image prediction.
        # The finding already carries canonical evidence on both fresh and stored results.
        if f.image_value:
            score = f"Model confidence {_percent(f.confidence)}" if f.confidence is not None else "Model prediction"
            if f.status == "UNDETERMINED":
                if f.reason_code == "LOW_CONFIDENCE":
                    note = f"Low confidence ({_percent(f.confidence)}) — not confirmed" if f.confidence is not None else "Low confidence — not confirmed"
                else:
                    note = score + " — comparison uncertain"
                image = Cell(format_value(f.image_value) or "Unavailable", note, muted=True)
            else:
                image = Cell(format_value(f.image_value) or "Unavailable", score)
        else:
            note = {
                "LOW_CONFIDENCE": "Below model/review threshold",
                "IMAGE_PREDICTION_UNKNOWN": "No usable reading",
                "UNSUPPORTED_CATEGORY": "Category/scope guard",
                "PROVIDER_FAILURE": "Service issue",
                "TEXT_CLAIM_UNCERTAIN": "No image value returned for this comparison",
            }.get(f.reason_code, "No image value returned")
            image = Cell("Unavailable", note, muted=True)

        if f.text_value and f.status == "UNDETERMINED" and f.reason_code == "TEXT_CLAIM_UNCERTAIN":
            claim = Cell(format_value(f.text_value) or "", "Extracted wording; canonical claim unresolved", muted=True)
        elif f.text_value:
            claim = Cell(format_value(f.text_value) or "")
        elif f.status == "UNDETERMINED" and f.reason_code == "TEXT_CLAIM_UNCERTAIN":
            claim = Cell("Unclear", "Title claim unresolved", muted=True)
        else:
            claim = Cell("Not stated", "", muted=True)

        tone, icon = _STATUS_STYLE.get(f.status, ("neutral", "dash"))
        rows.append(
            Row(
                attribute=ATTRIBUTE_LABELS.get(f.attribute, humanize_code(f.attribute)),
                image=image,
                claim=claim,
                status=f.status,
                status_label=STATUS_LABELS.get(f.status, humanize_code(f.status)),
                status_tone=tone,
                status_icon=icon,
            )
        )
    return rows


# --------------------------------------------------------------------------- findings


@dataclass(frozen=True)
class FindingNote:
    tone: str  # danger | info | neutral | success
    icon: str
    title: str
    body: str


def explain(reason_code: str) -> str:
    return REASON_EXPLANATIONS.get(reason_code, humanize_code(reason_code) + ".")


def finding_notes(result: ResultView) -> list[FindingNote]:
    notes = []
    for f in _ordered(list(result.findings)):
        noun = ATTRIBUTE_NOUNS.get(f.attribute, f.attribute.lower())
        if f.status == "MISMATCH":
            severity = SEVERITY_LABELS.get(f.severity, f.severity)
            image = format_value(f.image_value) or "unavailable"
            text = format_value(f.text_value) or "not stated"
            notes.append(
                FindingNote(
                    "danger",
                    "alert",
                    f"Possible {noun} contradiction · {f.reason_code} · {severity}",
                    f"Image output: {image}. Text claim: {text}. {explain(f.reason_code)}",
                )
            )
        elif f.status in ("UNDETERMINED", "MISSING"):
            title = "Output uncertain or unavailable" if f.status == "UNDETERMINED" else "No claim in the listing text"
            notes.append(
                FindingNote(
                    "info" if f.status == "UNDETERMINED" else "neutral",
                    "info",
                    f"{ATTRIBUTE_LABELS.get(f.attribute, noun)}: {title.lower()} · {f.reason_code}",
                    explain(f.reason_code) + (" Use manual review." if f.status == "UNDETERMINED" else ""),
                )
            )
    for flag in quality_flags(result):
        notes.append(FindingNote("info", "info", f"Image quality · {flag}", _QUALITY_NOTES[flag]))
    if "IMAGE_SELLER_CATEGORY_CONFLICT" in result.evidence_flags:
        notes.append(FindingNote("info", "info", "Seller category disagreement",
                                 "The selected category differs from the image-supported type candidate. Review the category separately; the title comparison uses independent visual evidence."))
    if not notes and result.findings:
        notes.append(
            FindingNote("success", "check", "No mismatch detected", "This does not guarantee the listing is correct.")
        )
    if "IMAGE_DARK_FOREGROUND_RECHECK_PASSED" in result.evidence_flags:
        notes.append(FindingNote("info", "info", "Dark product lighting recheck",
                                 "A conservative lighting recheck found a bright background and visible dark-product detail. "
                                 "The foreground-darkness warning alone was cleared; this is not proof of correct exposure."))
    for shade in ("PINK", "RED"):
        if "IMAGE_COSMETIC_COLOR_HINT_" + shade in result.evidence_flags:
            notes.append(FindingNote("info", "info", "Cosmetic color hint — " + shade.title(),
                "A separate visual check found a colored region consistent with the model’s tentative color. "
                "Packaging may influence this hint. It is not a confirmed prediction; manual review remains required."))
    for flag in result.evidence_flags:
        match = re.fullmatch(r"IMAGE_TENTATIVE_COLOR_(BLACK|WHITE|GREY_SILVER|BLUE|BROWN|BEIGE_NUDE|RED|PINK|PURPLE|GREEN|YELLOW|ORANGE|GOLD)_(\d{5})", flag)
        if match and int(match[2]) <= 10000:
            shade = match[1].replace("_", " / ").title()
            notes.append(FindingNote("info", "info", "Tentative model color — " + shade,
                f"Rejected top-1 score: {int(match[2])/100:.2f}%. The model abstained; this is not a confirmed color. "
                "Manual review is required; the seller title was not used to infer this color."))
    for shade in ("BLACK", "WHITE", "GREY_SILVER", "BLUE", "BROWN", "BEIGE_NUDE", "RED", "PINK", "PURPLE", "GREEN", "YELLOW", "ORANGE", "GOLD"):
        if "IMAGE_HYBRID_COLOR_HINT_" + shade in result.evidence_flags:
            notes.append(FindingNote("info", "info", "Visual color hint — " + shade.replace("_", " / ").title(),
                "Foreground color analysis agrees with the tentative model output. The diagnostic is experimental and had limited validation agreement; "
                "manual review remains required. It does not establish the product's actual color."))
    for method in ("TTA", "CLIP"):
        candidates = []
        for flag in result.evidence_flags:
            match = re.fullmatch(r"IMAGE_EXPERIMENTAL_" + method + r"_([123])_(BLACK|WHITE|GREY_SILVER|BLUE|BROWN|BEIGE_NUDE|RED|PINK|PURPLE|GREEN|YELLOW|ORANGE|GOLD)_(\d{5})", flag)
            if match and int(match[3]) <= 10000:
                candidates.append((int(match[1]), match[2].replace("_", " / ").title(), int(match[3])/100))
        if candidates:
            summary = "; ".join(f"{name}: {score:.2f}%" for _, name, score in sorted(candidates))
            notes.append(FindingNote("info", "info", method + " — experimental top 3", summary +
                ". Candidate scores, not verified correctness. Manual review remains required."))
        elif any("IMAGE_EXPERIMENTAL_" + method + suffix in result.evidence_flags for suffix in ("_UNAVAILABLE", "_NOT_CONFIGURED")):
            notes.append(FindingNote("info", "info", method + " — unavailable", "Experimental reader unavailable; primary model and review policy are unchanged."))
    return notes


# --------------------------------------------------------------------------- suggestions


_TOKEN = re.compile(r"\S+")


def diff_words(original: str, proposed: str) -> tuple[list[tuple[str, bool]], list[tuple[str, bool]]]:
    """Word-level diff. Returns ``(original_tokens, proposed_tokens)`` as ``(text, changed)`` pairs."""
    a, b = _TOKEN.findall(original), _TOKEN.findall(proposed)
    left: list[tuple[str, bool]] = []
    right: list[tuple[str, bool]] = []
    for op, a0, a1, b0, b1 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        changed = op != "equal"
        left += [(w, changed) for w in a[a0:a1]]
        right += [(w, changed) for w in b[b0:b1]]
    return left, right


# --------------------------------------------------------------------------- form validation


def validate_listing(*, has_image: bool, title: str, description: str, category: Optional[str]) -> dict[str, str]:
    """Field-level errors, in form order. Empty dict means the form can be submitted."""
    errors: dict[str, str] = {}
    if not has_image:
        errors["image"] = "Upload a product image."
    title = (title or "").strip()
    if not title:
        errors["title"] = "Enter a product title."
    elif len(title) > MAX_TITLE_CHARS:
        errors["title"] = f"Keep the title under {MAX_TITLE_CHARS} characters."
    description = (description or "").strip()
    if not description:
        errors["description"] = "Enter a product description."
    elif len(description) > MAX_DESCRIPTION_CHARS:
        errors["description"] = f"Keep the description under {MAX_DESCRIPTION_CHARS} characters."
    if not category:
        errors["category"] = "Select the seller-stated category."
    return errors


def error_summary(count: int) -> str:
    if count == 1:
        return "Complete the required field highlighted above."
    return f"Complete the {count} required fields highlighted above."


def worst_severity(findings: list[Finding]) -> str:
    return max((f.severity for f in findings), key=lambda s: SEVERITY_RANK.get(s, 0), default="NONE")
