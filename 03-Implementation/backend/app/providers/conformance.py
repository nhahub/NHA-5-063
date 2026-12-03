"""Provider conformance checks for Members 1 and 3 (and anyone replacing a mock).
Each function returns a list of violation strings (empty list = conforms). Nothing here measures accuracy."""
from __future__ import annotations

import warnings
from typing import Iterable

from ..enums import AttributeName, MismatchStatus
from ..schemas import ListingInput, MismatchReport, ProviderMeta, TextClaims, VisualEvidence
from .interfaces import ProviderError


def _meta(p, expect_real: bool) -> list[str]:
    m = getattr(p, "meta", None)
    if not isinstance(m, ProviderMeta):
        return ["provider.meta must be a ProviderMeta"]
    if expect_real and m.is_stub:
        return ["expect_real=True but meta.is_stub is True (a real provider must declare mode=REAL, is_stub=False)"]
    if not expect_real and not m.is_stub:
        return ["meta says REAL but a stub was expected"]
    return []


def _call(fn, expected, lid, label, deterministic) -> tuple[list[str], object]:
    try:
        out = fn()
    except ProviderError:
        return [], None  # an explicit, allowed failure signal
    except Exception as e:  # noqa: BLE001
        return [f"{label}: raised {type(e).__name__} instead of ProviderError (will be handled as unavailable)"], None
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")      # model_construct() payloads emit serializer warnings
            raw = out.model_dump() if hasattr(out, "model_dump") else out
        v = expected.model_validate(raw)
    except Exception as e:  # noqa: BLE001
        return [f"{label}: output violates {expected.__name__}: {str(e)[:160]}"], None
    bad = []
    if v.listing_id != lid:
        bad.append(f"{label}: listing_id {v.listing_id!r} != input {lid!r}")
    if deterministic:
        try:
            again = fn()
            if (again.model_dump() if hasattr(again, "model_dump") else again) != v.model_dump():
                bad.append(f"{label}: non-deterministic output for identical input")
        except Exception:  # noqa: BLE001
            bad.append(f"{label}: second identical call failed")
    return bad, v


def check_cv_provider(provider, listings: Iterable[ListingInput], expect_real: bool = True, deterministic: bool = False) -> list[str]:
    bad = _meta(provider, expect_real)
    for li in listings:
        b, _ = _call(lambda: provider.predict(li), VisualEvidence, li.listing_id, f"CV[{li.listing_id}]", deterministic)
        bad += b
    return bad


def check_nlp_provider(provider, listings: Iterable[ListingInput], expect_real: bool = True, deterministic: bool = False) -> list[str]:
    bad = _meta(provider, expect_real)
    for li in listings:
        b, v = _call(lambda: provider.extract(li), TextClaims, li.listing_id, f"NLP[{li.listing_id}]", deterministic)
        bad += b
    return bad


def check_mismatch_provider(provider, pairs: Iterable[tuple[VisualEvidence, TextClaims]], expect_real: bool = True) -> list[str]:
    bad = _meta(provider, expect_real)
    for v, t in pairs:
        b, rep = _call(lambda: provider.compare(v, t), MismatchReport, v.listing_id, f"MISMATCH[{v.listing_id}]", False)
        bad += b
        if isinstance(rep, MismatchReport):
            names = {a.name for a in rep.attributes}
            if names != set(AttributeName):
                bad.append(f"MISMATCH[{v.listing_id}]: must contain exactly one finding for PRODUCT_TYPE and COLOR")
            claims = {AttributeName.PRODUCT_TYPE: t.claimed_type, AttributeName.COLOR: t.claimed_color}
            for a in rep.attributes:
                if claims[a.name] is None and a.status in (MismatchStatus.MATCH, MismatchStatus.MISMATCH):
                    bad.append(f"MISMATCH[{v.listing_id}]: {a.name.value} has no text claim but status {a.status.value} (use MISSING)")
    return bad
