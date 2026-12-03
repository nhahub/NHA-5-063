"""Adapter layer between providers and the orchestrator (Day 2).

Every provider call goes through `call_provider`, which guarantees that the orchestrator only ever sees
a contract-valid payload with the right listing_id, or a ProviderIssue. Provider exceptions, malformed
output, wrong types, out-of-range values and listing-id mismatches NEVER propagate and NEVER become READY.

To replace a mock: implement the Protocol in interfaces.py, then create_app(cv=..., nlp=..., mismatch=...).
Optional attribute `available` (bool, default True): set False to signal "provider not loaded".
"""
from __future__ import annotations

import warnings
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from dataclasses import dataclass
from typing import Any, Callable, Optional, Type, TypeVar

from pydantic import BaseModel, ValidationError

from ..enums import ErrorCode

T = TypeVar("T", bound=BaseModel)

TIMEOUT_CODE = {"CV": ErrorCode.CV_PROVIDER_TIMEOUT, "NLP": ErrorCode.NLP_PROVIDER_TIMEOUT,
                "MISMATCH": ErrorCode.MISMATCH_PROVIDER_TIMEOUT}
UNAVAILABLE_CODE = {"CV": ErrorCode.CV_PROVIDER_UNAVAILABLE, "NLP": ErrorCode.NLP_PROVIDER_UNAVAILABLE,
                    "MISMATCH": ErrorCode.MISMATCH_PROVIDER_UNAVAILABLE}


@dataclass(frozen=True)
class ProviderIssue:
    provider: str          # CV | NLP | MISMATCH
    code: ErrorCode
    flag: str              # evidence flag added to the assessment, e.g. CV_PROVIDER_FAILURE
    message: str           # safe, generic text (no internals)


def _run_bounded(call: Callable[[], Any], timeout: Optional[float]) -> Any:
    """Run `call` with a bounded wait. A timed-out call cannot be killed (Python threads) — it is abandoned and
    its result ignored; providers must be written so abandoned calls are harmless (no shared mutable state)."""
    if timeout is None:
        return call()
    ex = ThreadPoolExecutor(max_workers=1, thread_name_prefix="provider")
    fut = ex.submit(call)
    try:
        return fut.result(timeout=timeout)
    finally:
        ex.shutdown(wait=False, cancel_futures=True)


def call_provider(kind: str, provider: Any, call: Callable[[], Any], expected: Type[T],
                  listing_id: str, timeout: Optional[float] = None) -> tuple[Optional[T], Optional[ProviderIssue]]:
    if getattr(provider, "available", True) is False:
        return None, ProviderIssue(kind, UNAVAILABLE_CODE[kind], f"{kind}_PROVIDER_FAILURE",
                                   f"{kind} provider is not available")
    try:
        raw = _run_bounded(call, timeout)
    except FutureTimeout:
        return None, ProviderIssue(kind, TIMEOUT_CODE[kind], f"{kind}_PROVIDER_TIMEOUT",
                                   f"{kind} provider did not respond in time")
    except Exception:  # noqa: BLE001 - details deliberately not exposed
        return None, ProviderIssue(kind, UNAVAILABLE_CODE[kind], f"{kind}_PROVIDER_FAILURE",
                                   f"{kind} provider failed to produce output")
    try:
        with warnings.catch_warnings():       # malformed model_construct() payloads emit serializer warnings
            warnings.simplefilter("ignore")
            data = raw.model_dump() if isinstance(raw, BaseModel) else raw
        if not isinstance(data, dict):
            raise TypeError("provider output is not an object")
        out = expected.model_validate(data)          # re-validate: catches model_construct() bypasses too
    except (ValidationError, TypeError, ValueError):
        return None, ProviderIssue(kind, ErrorCode.PROVIDER_OUTPUT_INVALID, f"{kind}_CONTRACT_VIOLATION",
                                   f"{kind} provider returned output that violates the contract")
    if out.listing_id != listing_id:
        return None, ProviderIssue(kind, ErrorCode.PROVIDER_OUTPUT_INVALID, f"{kind}_CONTRACT_VIOLATION",
                                   f"{kind} provider returned a different listing_id")
    if getattr(provider, "require_output_meta", False):
        meta = getattr(out, "provider_meta", None)
        if meta is None or meta.is_stub or meta.mode != provider.meta.mode or meta.provider_name != provider.meta.provider_name:
            return None, ProviderIssue(kind, ErrorCode.PROVIDER_OUTPUT_INVALID, f"{kind}_CONTRACT_VIOLATION",
                                       f"{kind} provider output provenance does not match registered metadata")
    return out, None
