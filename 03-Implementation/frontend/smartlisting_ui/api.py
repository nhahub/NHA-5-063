"""HTTP client for the SmartListing service.

Plain ``httpx``; no backend imports. Every failure surfaces as an :class:`ApiError` whose
``kind`` lets the screens tell a service problem apart from a mismatch finding.
"""
from __future__ import annotations

from typing import Any, Optional

import httpx

from .domain import IMAGE_ERROR_CODES

UNREACHABLE = "unreachable"
TIMEOUT = "timeout"
HTTP = "http"
INVALID = "invalid"

_UPLOAD_TYPES = {"image/jpeg", "image/png"}


class ApiError(Exception):
    def __init__(
        self,
        kind: str,
        message: str,
        *,
        status: Optional[int] = None,
        code: Optional[str] = None,
        request_id: Optional[str] = None,
        details: Optional[list] = None,
    ) -> None:
        super().__init__(message)
        self.kind = kind
        self.message = message
        self.status = status
        self.code = code
        self.request_id = request_id
        self.details = details or []

    @property
    def is_image_error(self) -> bool:
        return self.code in IMAGE_ERROR_CODES

    @property
    def is_conflict(self) -> bool:
        return self.status == 409

    @property
    def is_not_persisted(self) -> bool:
        return self.status == 501

    def seller_message(self, base_url: str = "") -> str:
        """Plain-language text for the seller. Never implies a mismatch."""
        if self.kind == UNREACHABLE:
            where = f" at {base_url}" if base_url else ""
            return f"The analysis service could not be reached{where}. Check that it is running, then try again."
        if self.kind == TIMEOUT:
            return "The analysis service took too long to respond. Try again in a moment."
        if self.kind == INVALID:
            return "The analysis service returned a response that could not be read."
        if self.code == "IMAGE_TOO_LARGE":
            return "This image is larger than the 10 MB limit. Choose a smaller image."
        if self.code == "UNSUPPORTED_IMAGE_MEDIA_TYPE":
            return "Only JPEG and PNG images can be analyzed."
        if self.code == "INVALID_IMAGE":
            return "This image cannot be analyzed. Replace it with a readable JPEG or PNG."
        if self.code == "IMAGE_STORAGE_UNAVAILABLE":
            return "The image could not be stored. Try again in a moment."
        if self.code == "STORAGE_UNAVAILABLE":
            return "The service could not save the result. Try again in a moment."
        if self.code == "PERSISTENCE_NOT_IMPLEMENTED":
            return "This service runs without durable storage, so the decision was not saved."
        if self.code == "SUGGESTION_ALREADY_DECIDED":
            return "A different decision was already recorded for this suggestion."
        if self.code in {"LISTING_NOT_FOUND", "SUGGESTION_NOT_FOUND"}:
            return "The listing or suggestion is no longer available."
        return self.message or "The analysis service reported an error."


class ApiClient:
    def __init__(self, base_url: str, *, connect_timeout: float = 3.0, timeout: float = 90.0) -> None:
        self.base_url = base_url.rstrip("/")
        self._http = httpx.Client(
            base_url=self.base_url,
            timeout=httpx.Timeout(timeout, connect=connect_timeout),
            headers={"Accept": "application/json"},
        )

    def close(self) -> None:
        self._http.close()

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            response = self._http.request(method, path, **kwargs)
        except httpx.TimeoutException as exc:
            raise ApiError(TIMEOUT, "The request timed out.") from exc
        except httpx.HTTPError as exc:
            raise ApiError(UNREACHABLE, "The service could not be reached.") from exc
        request_id = response.headers.get("x-request-id")
        if response.status_code >= 400:
            raise self._error(response, request_id)
        try:
            return response.json()
        except ValueError as exc:
            raise ApiError(INVALID, "Response was not valid JSON.", status=response.status_code, request_id=request_id) from exc

    @staticmethod
    def _error(response: httpx.Response, request_id: Optional[str]) -> ApiError:
        try:
            body = response.json().get("error") or {}
        except (ValueError, AttributeError):
            body = {}
        return ApiError(
            HTTP,
            str(body.get("message") or f"HTTP {response.status_code}"),
            status=response.status_code,
            code=body.get("code"),
            request_id=body.get("request_id") or request_id,
            details=body.get("details"),
        )

    def health(self) -> dict:
        return self._request("GET", "/health")

    def upload_image(self, data: bytes, mime: str) -> dict:
        content_type = mime if mime in _UPLOAD_TYPES else "application/octet-stream"
        return self._request("POST", "/uploads/images", content=data, headers={"Content-Type": content_type})

    def assess(self, listing: dict) -> dict:
        return self._request("POST", "/assess", json=listing)

    def get_listing(self, listing_id: str) -> dict:
        return self._request("GET", f"/listings/{listing_id}")

    def decisions(self, listing_id: str) -> dict:
        return self._request("GET", f"/listings/{listing_id}/decisions")

    def post_decision(self, listing_id: str, decision: dict) -> dict:
        return self._request("POST", f"/listings/{listing_id}/decisions", json=decision)

    def review_queue(self, *, state: Optional[str], sort: str, limit: int, offset: int, lifecycle: str = "awaiting") -> dict:
        params: dict[str, Any] = {"sort": sort, "limit": limit, "offset": offset}
        if lifecycle != "awaiting":
            params["lifecycle"] = lifecycle
        if state:
            params["state"] = state
        return self._request("GET", "/review-queue", params=params)

    def reassess_saved_title(self, listing_id: str, decision_id: str) -> dict:
        return self._request("POST", f"/listings/{listing_id}/reassessments", json={"decision_id": decision_id})

    def latest_reassessment(self, listing_id: str) -> dict:
        return self._request("GET", f"/listings/{listing_id}/reassessments/latest")

    def quality_analytics(self) -> dict:
        return self._request('GET', '/quality-analytics')
