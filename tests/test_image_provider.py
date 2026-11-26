"""Cloudflare FLUX.2 klein provider: request shape, reference inputs, response decoding, error mapping.

All HTTP goes through a fake session, so these tests never touch the network or use credentials.
"""

import base64
import io

import pytest
import requests
from PIL import Image

from pipeline.providers.image_provider import (
    MODEL_ID,
    FluxKleinClient,
    read_reference,
    validate_request,
    ReferenceImage,
)
from pipeline.retry import PermanentError, RateLimitError, TransientError

FAKE_TOKEN = "test-token-not-real-123"
ACCOUNT = "acct-test-000"


def png_bytes(width, height):
    buf = io.BytesIO()
    Image.new("RGB", (width, height), (120, 90, 60)).save(buf, format="PNG")
    return buf.getvalue()


class FakeResponse:
    def __init__(self, status_code=200, payload=None, headers=None, text=""):
        self.status_code = status_code
        self._payload = payload
        self.headers = headers or {}
        self.text = text

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, responses=None, raise_exc=None):
        self.responses = list(responses or [])
        self.raise_exc = raise_exc
        self.calls = []

    def post(self, url, headers, files, timeout):
        self.calls.append({"url": url, "headers": headers, "files": files, "timeout": timeout})
        if self.raise_exc is not None:
            raise self.raise_exc
        return self.responses.pop(0)


def text_fields(call):
    """Text parts of a multipart request: {name: value}."""
    return {name: part[1] for name, part in call["files"].items() if part[0] is None}


def input_images(call):
    """Names of the reference-image parts, in order."""
    return [name for name, part in call["files"].items() if part[0] is not None]


def ok_response(width=720, height=1280):
    encoded = base64.b64encode(png_bytes(width, height)).decode("ascii")
    return FakeResponse(200, {"image": encoded})


@pytest.fixture
def reference(tmp_path):
    path = tmp_path / "character.png"
    path.write_bytes(png_bytes(384, 384))
    return read_reference(path)


def test_endpoint_matches_documented_url():
    client = FluxKleinClient(ACCOUNT, FAKE_TOKEN, session=FakeSession())
    assert client.endpoint == f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/ai/run/{MODEL_ID}"
    assert MODEL_ID == "@cf/black-forest-labs/flux-2-klein-4b"


def test_text_only_request_sends_prompt_and_size_and_no_files():
    session = FakeSession([ok_response(720, 1280)])
    client = FluxKleinClient(ACCOUNT, FAKE_TOKEN, session=session)
    result = client.generate("a portrait", 720, 1280, seed=1008)

    call = session.calls[0]
    assert text_fields(call) == {"prompt": "a portrait", "width": "720", "height": "1280", "seed": "1008"}
    assert input_images(call) == []
    assert result.width == 720 and result.height == 1280  # dimensions read from the returned image


def test_token_is_sent_only_as_bearer_header_and_never_in_the_result():
    session = FakeSession([ok_response()])
    client = FluxKleinClient(ACCOUNT, FAKE_TOKEN, session=session)
    result = client.generate("a portrait", 720, 1280)

    assert session.calls[0]["headers"] == {"Authorization": f"Bearer {FAKE_TOKEN}"}
    assert FAKE_TOKEN not in repr(result.request_fields)
    assert FAKE_TOKEN not in str(result.request_fields.values())


def test_reference_image_is_sent_as_input_image_0(reference):
    session = FakeSession([ok_response()])
    client = FluxKleinClient(ACCOUNT, FAKE_TOKEN, session=session)
    result = client.generate("the same man, portrait", 720, 1280, references=[reference])

    files = session.calls[0]["files"]
    assert input_images(session.calls[0]) == ["input_image_0"]
    assert files["input_image_0"][0] == "character.png"
    assert files["input_image_0"][2] == "image/png"
    assert result.references == [reference]


def test_multiple_references_are_numbered_in_order(tmp_path):
    refs = []
    for name in ("a.png", "b.png"):
        p = tmp_path / name
        p.write_bytes(png_bytes(256, 256))
        refs.append(read_reference(p))
    session = FakeSession([ok_response()])
    FluxKleinClient(ACCOUNT, FAKE_TOKEN, session=session).generate("x", 720, 1280, references=refs)
    assert input_images(session.calls[0]) == ["input_image_0", "input_image_1"]


def test_out_of_range_size_is_refused_before_any_call():
    session = FakeSession([])
    client = FluxKleinClient(ACCOUNT, FAKE_TOKEN, session=session)
    with pytest.raises(PermanentError, match="outside the documented range"):
        client.generate("x", 2048, 1280)
    assert session.calls == []


def test_more_than_four_references_is_refused():
    refs = [ReferenceImage(path=None, width=100, height=100)] * 5
    with pytest.raises(PermanentError, match="at most 4"):
        validate_request(720, 1280, refs)


def test_reference_of_512_or_more_is_refused():
    with pytest.raises(PermanentError, match="smaller than 512x512"):
        validate_request(720, 1280, [ReferenceImage(path=None, width=512, height=512)])


def test_rate_limit_maps_to_rate_limit_error_with_retry_after():
    session = FakeSession([FakeResponse(429, headers={"retry-after": "30"}, text="slow down")])
    with pytest.raises(RateLimitError) as info:
        FluxKleinClient(ACCOUNT, FAKE_TOKEN, session=session).generate("x", 720, 1280)
    assert info.value.retry_after == 30.0


def test_server_error_is_transient():
    session = FakeSession([FakeResponse(503, text="unavailable")])
    with pytest.raises(TransientError):
        FluxKleinClient(ACCOUNT, FAKE_TOKEN, session=session).generate("x", 720, 1280)


def test_client_error_is_permanent_and_keeps_the_message():
    session = FakeSession([FakeResponse(400, text="bad field width")])
    with pytest.raises(PermanentError, match="HTTP 400: bad field width"):
        FluxKleinClient(ACCOUNT, FAKE_TOKEN, session=session).generate("x", 720, 1280)


def test_timeout_is_transient():
    session = FakeSession(raise_exc=requests.Timeout("slow"))
    with pytest.raises(TransientError, match="timeout"):
        FluxKleinClient(ACCOUNT, FAKE_TOKEN, session=session).generate("x", 720, 1280)


def test_response_without_image_field_is_permanent():
    session = FakeSession([FakeResponse(200, {"other": 1})])
    with pytest.raises(PermanentError, match="no 'image' field"):
        FluxKleinClient(ACCOUNT, FAKE_TOKEN, session=session).generate("x", 720, 1280)


def test_enveloped_response_is_accepted():
    encoded = base64.b64encode(png_bytes(720, 1280)).decode("ascii")
    session = FakeSession([FakeResponse(200, {"result": {"image": encoded}, "success": True})])
    result = FluxKleinClient(ACCOUNT, FAKE_TOKEN, session=session).generate("x", 720, 1280)
    assert (result.width, result.height) == (720, 1280)


def test_invalid_base64_is_permanent():
    session = FakeSession([FakeResponse(200, {"image": "!!!not base64!!!"})])
    with pytest.raises(PermanentError, match="not valid Base64"):
        FluxKleinClient(ACCOUNT, FAKE_TOKEN, session=session).generate("x", 720, 1280)


def test_missing_credentials_are_refused_up_front():
    with pytest.raises(PermanentError, match="required"):
        FluxKleinClient("", "", session=FakeSession([]))


def test_every_text_field_is_sent_as_multipart_not_form_urlencoded():
    # requests sends multipart/form-data only when `files` is used. Text fields must therefore be
    # (None, value) entries in `files`, even when there are no reference images.
    session = FakeSession([ok_response()])
    FluxKleinClient(ACCOUNT, FAKE_TOKEN, session=session).generate("x", 720, 1280, seed=5)
    files = session.calls[0]["files"]
    assert files, "an empty files mapping would send form-urlencoded data"
    assert all(part[0] is None for name, part in files.items() if name in {"prompt", "width", "height", "seed"})
    assert "data" not in session.calls[0]
