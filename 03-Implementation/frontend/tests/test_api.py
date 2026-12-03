import httpx
import pytest

from smartlisting_ui.api import ApiClient, ApiError


def client_with(handler):
    c = ApiClient("http://svc")
    c._http = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://svc")
    return c


def test_error_envelope_is_parsed():
    def handler(request):
        return httpx.Response(422, json={"error": {"code": "INVALID_IMAGE", "message": "bad", "request_id": "r1"}})

    with pytest.raises(ApiError) as exc:
        client_with(handler).upload_image(b"x", "image/png")
    assert exc.value.is_image_error and exc.value.request_id == "r1"
    assert "cannot be analyzed" in exc.value.seller_message()


def test_unreachable_and_timeout_are_distinct():
    def refused(request):
        raise httpx.ConnectError("no")

    def slow(request):
        raise httpx.ReadTimeout("slow")

    with pytest.raises(ApiError) as a:
        client_with(refused).health()
    with pytest.raises(ApiError) as b:
        client_with(slow).health()
    assert (a.value.kind, b.value.kind) == ("unreachable", "timeout")


def test_unknown_upload_type_is_sent_as_octet_stream():
    seen = {}

    def handler(request):
        seen["ct"] = request.headers["content-type"]
        return httpx.Response(200, json={"image_path_or_upload_ref": "upload://x.png"})

    client_with(handler).upload_image(b"x", "image/gif")
    assert seen["ct"] == "application/octet-stream"


def test_non_json_success_is_invalid():
    with pytest.raises(ApiError) as exc:
        client_with(lambda r: httpx.Response(200, text="<html>")).health()
    assert exc.value.kind == "invalid"
