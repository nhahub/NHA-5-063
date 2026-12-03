"""Session state and the review flow.

One :class:`AppState` object lives in ``st.session_state``. The flow functions here are the only
code that moves it between steps, so screens stay declarative.
"""
from __future__ import annotations

import base64
import io
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Optional

import streamlit as st
from PIL import Image, ImageOps, UnidentifiedImageError

from .api import ApiClient, ApiError
from .domain import MAX_IMAGE_BYTES
from .models import ListingInfo, ResultView, parse_assess
from .presenters import validate_listing
from .samples import SAMPLES, Sample

FORM, ANALYSIS, RESULTS, FAILURE, FINISHED = "form", "analysis", "results", "failure", "finished"
REVIEW, QUEUE, ANALYTICS = "review", "queue", "analytics"

# Widget keys. Streamlit drops a widget's value when it is not rendered, so the draft below is the
# source of truth and the widgets are re-seeded from it.
K_TITLE, K_DESCRIPTION, K_CATEGORY = "w_title", "w_description", "w_category"


@dataclass(frozen=True)
class ImageData:
    name: str
    mime: str
    data: bytes
    preview_uri: str


@dataclass
class Draft:
    title: str = ""
    description: str = ""
    category: Optional[str] = None
    image: Optional[ImageData] = None


@dataclass
class Submission:
    listing_id: str
    product_id: str
    title: str
    description: str
    category: str
    image: ImageData
    upload_ref: Optional[str] = None


@dataclass
class Failure:
    title: str
    message: str
    code: str = ""
    request_id: str = ""
    retryable: bool = True


@dataclass
class QueueView:
    state: str = "ALL"
    sort: str = "priority"
    page: int = 0


@dataclass
class AppState:
    nav: str = REVIEW
    step: str = FORM
    draft: Draft = field(default_factory=Draft)
    errors: dict[str, str] = field(default_factory=dict)
    focus: Optional[str] = None
    uploader_nonce: int = 0
    sample_index: int = 0
    sample_note: str = ""
    notice: str = ""
    submission: Optional[Submission] = None
    result: Optional[ResultView] = None
    image: Optional[ImageData] = None  # preview shown beside a result (None for stored listings)
    from_queue: bool = False
    effective: dict[str, str] = field(default_factory=dict)
    decided_text: dict[str, str] = field(default_factory=dict)
    decision_errors: dict[str, str] = field(default_factory=dict)
    decision_notice: str = ""
    failure: Optional[Failure] = None
    queue: QueueView = field(default_factory=QueueView)
    reassessments: dict = field(default_factory=dict)
    quality_exports: dict = field(default_factory=dict)


K_NAV = "w_nav"


def set_nav(state: AppState, value: str) -> None:
    state.nav = value
    st.session_state[K_NAV] = value


def app_state() -> AppState:
    if "_sl" not in st.session_state:
        st.session_state["_sl"] = AppState()
    return st.session_state["_sl"]


# ------------------------------------------------------------------ images


def make_image(name: str, mime: str, data: bytes) -> ImageData:
    """Wrap raw bytes with a small, display-safe preview. The original bytes are what get uploaded."""
    uri = ""
    try:
        with Image.open(io.BytesIO(data)) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((640, 640))
            buffer = io.BytesIO()
            im.save(buffer, "JPEG", quality=88)
        uri = "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")
    except (UnidentifiedImageError, OSError, ValueError):
        pass  # the service will give the authoritative verdict on readability
    return ImageData(name=name, mime=mime or "application/octet-stream", data=data, preview_uri=uri)


def image_problem(image: ImageData) -> Optional[str]:
    """Validate size and decoded image format before sending bytes to the service."""
    if len(image.data) > MAX_IMAGE_BYTES:
        return "This image is larger than the 10 MB limit. Choose a smaller image."
    if not image.preview_uri:
        return "This file could not be read as an image. Replace it with a JPEG or PNG."
    try:
        with Image.open(io.BytesIO(image.data)) as decoded:
            if decoded.format not in {"JPEG", "PNG"}:
                return "Only JPEG and PNG images can be analyzed."
            width, height = decoded.size
            if width <= 0 or height <= 0 or width * height > 40_000_000:
                return "This image has unusually large dimensions. Choose a smaller image."
            decoded.verify()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return "This file could not be read as a valid JPEG or PNG. Replace it with another image."
    return None


# ------------------------------------------------------------------ form flow


def apply_sample(state: AppState) -> None:
    sample: Sample = SAMPLES[state.sample_index % len(SAMPLES)]
    path = sample.path
    state.draft = Draft(
        title=sample.title,
        description=sample.description,
        category=sample.category,
        image=make_image(path.name, "image/jpeg", path.read_bytes()),
    )
    state.sample_note = f"Sample {state.sample_index % len(SAMPLES) + 1} of {len(SAMPLES)} loaded."
    state.sample_index += 1
    state.errors = {}
    state.focus = None
    state.uploader_nonce += 1  # reset the uploader widget so it does not shadow the sample image
    for key, value in ((K_TITLE, sample.title), (K_DESCRIPTION, sample.description), (K_CATEGORY, sample.category)):
        st.session_state[key] = value


def remove_image(state: AppState) -> None:
    state.draft.image = None
    state.uploader_nonce += 1


def submit_form(state: AppState) -> bool:
    d = state.draft
    errors = validate_listing(has_image=d.image is not None, title=d.title, description=d.description, category=d.category)
    if d.image is not None and "image" not in errors:
        problem = image_problem(d.image)
        if problem:
            errors["image"] = problem
    state.errors = errors
    state.focus = next(iter(errors), None)
    if errors:
        return False
    token = uuid.uuid4().hex
    state.submission = Submission(
        listing_id=f"LST-{token[:12]}",
        product_id=f"PRD-{token[12:24]}",
        title=d.title.strip(),
        description=d.description.strip(),
        category=d.category or "",
        image=d.image,  # type: ignore[arg-type]
    )
    state.result = None
    state.image = None
    state.effective, state.decided_text, state.decision_errors, state.decision_notice = {}, {}, {}, ""
    state.failure = None
    state.step = ANALYSIS
    return True


def back_to_form(state: AppState) -> None:
    state.step = FORM
    set_nav(state, REVIEW)
    state.from_queue = False
    state.failure = None
    state.focus = None


def reset_review(state: AppState) -> None:
    state.draft = Draft()
    state.submission = None
    state.result = None
    state.image = None
    state.errors = {}
    state.focus = None
    state.sample_note = ""
    state.uploader_nonce += 1
    for key in (K_TITLE, K_DESCRIPTION, K_CATEGORY):
        st.session_state.pop(key, None)
    back_to_form(state)


# ------------------------------------------------------------------ analysis flow

ProgressCallback = Callable[[str, Optional[ResultView]], None]


def run_analysis(client: ApiClient, state: AppState, progress: ProgressCallback) -> None:
    """Upload (once), assess, then load stored decisions. Raises :class:`ApiError`."""
    sub = state.submission
    assert sub is not None
    progress("validating", None)
    if sub.upload_ref is None:
        upload = client.upload_image(sub.image.data, sub.image.mime)
        sub.upload_ref = str(upload["image_path_or_upload_ref"])
    progress("analyzing", None)
    payload = client.assess(
        {
            "listing_id": sub.listing_id,
            "product_id": sub.product_id,
            "image_path_or_upload_ref": sub.upload_ref,
            "seller_title": sub.title,
            "seller_description": sub.description,
            "seller_category": sub.category,
        }
    )
    result = parse_assess(payload, ListingInfo(sub.listing_id, sub.title, sub.description, sub.category, sub.image.name))
    state.result = result
    state.image = sub.image
    state.from_queue = False
    refresh_decisions(client, state)
    progress("done", result)


def refresh_decisions(client: ApiClient, state: AppState) -> None:
    result = state.result
    if result is None:
        return
    try:
        body = client.decisions(result.listing_id)
    except ApiError:
        return  # statuses fall back to PROPOSED; the next decision attempt reports real errors
    state.effective = {k: str(v) for k, v in (body.get("effective_status") or {}).items()}
    for decision in body.get("decisions") or []:
        text = decision.get("edited_text")
        if text:
            state.decided_text[str(decision.get("suggestion_id"))] = str(text)


# ------------------------------------------------------------------ decisions


def submit_decision(client: ApiClient, state: AppState, suggestion_id: str, choice: str, edited_text: Optional[str] = None) -> bool:
    result = state.result
    assert result is not None
    body = {
        "decision_id": f"DEC-{uuid.uuid4().hex[:16]}",
        "listing_id": result.listing_id,
        "suggestion_id": suggestion_id,
        "choice": choice,
        "edited_text": edited_text if choice == "EDIT" else None,
        "decided_at": datetime.now(timezone.utc).isoformat(),
    }
    state.decision_errors.pop(suggestion_id, None)
    try:
        response = client.post_decision(result.listing_id, body)
    except ApiError as exc:
        if exc.is_conflict:
            refresh_decisions(client, state)
        state.decision_errors[suggestion_id] = exc.seller_message(client.base_url)
        return False
    state.quality_exports.pop(result.listing_id, None)
    state.effective[suggestion_id] = str(response.get("suggestion_status", "PROPOSED"))
    if edited_text:
        state.decided_text[suggestion_id] = edited_text
    return True


def open_stored_listing(client: ApiClient, state: AppState, listing_id: str, parsed: ResultView) -> None:
    state.result = parsed
    state.image = None
    state.from_queue = True
    state.effective, state.decided_text, state.decision_errors, state.decision_notice = {}, {}, {}, ""
    refresh_decisions(client, state)
    # The persisted link, not a browser-session cache, determines the latest comparison.
    from .quality import restore_comparison
    state.reassessments.pop(listing_id, None)
    try:
        comparison = restore_comparison(client, listing_id)
        if comparison is not None:
            state.reassessments[listing_id] = comparison
    except (ApiError, ValueError, KeyError):
        state.notice = "Saved comparison could not be loaded. Reopen the listing to retry."
    set_nav(state, REVIEW)
    state.step = RESULTS
