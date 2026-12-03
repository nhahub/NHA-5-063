"""Builders for suggestion-engine unit tests (evidence is constructed directly; nothing here is model output)."""
from datetime import datetime, timezone

from app.enums import AttributeName as A, MismatchStatus as S, Severity
from app.providers.mock_nlp import StubMismatchProvider
from app.schemas import ListingInput, SourceSpan, TextClaims, VisualEvidence

NOW = datetime(2026, 11, 19, 10, tzinfo=timezone.utc)


def listing(title, lid="L1", **kw):
    return ListingInput(listing_id=lid, product_id="P1", image_path_or_upload_ref="upload://x.jpg", seller_title=title, **kw)


def span(attr, text, start, end, field="title"):
    return SourceSpan(attribute=attr, text=text, start=start, end=end, source_field=field)


def spans_in(title, **words):
    """{'COLOR': 'Red', 'PRODUCT_TYPE': 'Dress'} -> spans located in `title` (first occurrence, exact text)."""
    out = []
    for k, w in words.items():
        i = title.index(w)
        out.append(span(A[k], w, i, i + len(w)))
    return out


def evidence(title, *, claimed_type="dress", claimed_color="red", pred_type="dress", pred_color="blue", tc=0.92, cc=0.92,
             flags=(), lang="en", spans=None, lid="L1", **words):
    li = listing(title, lid)
    v = VisualEvidence(listing_id=lid, predicted_type=pred_type, predicted_color=pred_color, type_confidence=tc if pred_type else None,
                       color_confidence=cc if pred_color else None, image_flags=list(flags), model_version="TEST-CV")
    sp = spans if spans is not None else spans_in(title, **words)
    t = TextClaims(listing_id=lid, claimed_type=claimed_type, claimed_color=claimed_color, source_spans=sp, language_tag=lang)
    return li, v, t, StubMismatchProvider().compare(v, t)
