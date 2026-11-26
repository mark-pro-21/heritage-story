"""Image provider: Cloudflare Workers AI, FLUX.2 klein 4B (text-to-image and reference-guided).

Documented request (Cloudflare changelog, 2026-01-15):
- POST https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/ai/run/@cf/black-forest-labs/flux-2-klein-4b
- multipart/form-data fields: prompt (required), width (256-1920, default 1024), height (256-1920,
  default 768), seed (integer), guidance (float), input_image_0 .. input_image_3 (binary, max 4,
  each smaller than 512x512).
- Steps are fixed at 4 by the model.

Documented response: a JSON object whose `image` field is a Base64-encoded image. The Workers AI
REST envelope may wrap it in `result`; both shapes are accepted here and the live run will confirm which.

The token is sent only in the Authorization header. It is never stored in the result or logged.
"""

from __future__ import annotations

import base64
import io
import time
from dataclasses import dataclass, field
from pathlib import Path

import requests
from PIL import Image

from pipeline.retry import PermanentError, RateLimitError, TransientError

MODEL_ID = "@cf/black-forest-labs/flux-2-klein-4b"
API_URL = "https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model}"

MIN_DIM = 256
MAX_DIM = 1920
MAX_REFERENCES = 4
MAX_REFERENCE_DIM_EXCLUSIVE = 512  # reference inputs must be smaller than 512x512


@dataclass(frozen=True)
class ReferenceImage:
    path: Path
    width: int
    height: int


@dataclass
class GenerationResult:
    image_bytes: bytes
    width: int  # actual decoded width
    height: int  # actual decoded height
    latency_s: float
    status_code: int
    request_fields: dict = field(default_factory=dict)  # never contains credentials
    references: list[ReferenceImage] = field(default_factory=list)


def validate_request(width: int, height: int, references: list[ReferenceImage]) -> None:
    """Raise PermanentError for any request the documented API would reject."""
    for name, value in (("width", width), ("height", height)):
        if not (MIN_DIM <= value <= MAX_DIM):
            raise PermanentError(f"{name}={value} is outside the documented range {MIN_DIM}-{MAX_DIM}")
    if len(references) > MAX_REFERENCES:
        raise PermanentError(f"{len(references)} reference images; the model accepts at most {MAX_REFERENCES}")
    for ref in references:
        if not (ref.width < MAX_REFERENCE_DIM_EXCLUSIVE and ref.height < MAX_REFERENCE_DIM_EXCLUSIVE):
            name = ref.path.name if ref.path is not None else "<unnamed>"
            raise PermanentError(
                f"reference {name} is {ref.width}x{ref.height}; inputs must be smaller than 512x512"
            )


def read_reference(path: Path) -> ReferenceImage:
    with Image.open(path) as img:
        width, height = img.size
    return ReferenceImage(path=path, width=width, height=height)


def build_form_fields(
    prompt: str,
    width: int,
    height: int,
    seed: int | None,
    guidance: float | None,
) -> dict[str, str]:
    fields = {"prompt": prompt, "width": str(width), "height": str(height)}
    if seed is not None:
        fields["seed"] = str(seed)
    if guidance is not None:
        fields["guidance"] = str(guidance)
    return fields


def decode_image_response(payload: dict) -> bytes:
    """Accept {"image": ...} or {"result": {"image": ...}} and return the decoded image bytes."""
    body = payload.get("result", payload) if isinstance(payload, dict) else {}
    encoded = body.get("image") if isinstance(body, dict) else None
    if not encoded:
        raise PermanentError("unexpected response shape: no 'image' field")
    try:
        return base64.b64decode(encoded, validate=True)
    except (ValueError, TypeError) as exc:
        raise PermanentError(f"image field is not valid Base64: {exc}") from exc


class FluxKleinClient:
    """Thin HTTP client. `session` is injectable so tests never touch the network."""

    def __init__(self, account_id: str, api_token: str, timeout: float = 120.0, session=None):
        if not account_id or not api_token:
            raise PermanentError("Cloudflare account ID and API token are required (see .env.example)")
        self._account_id = account_id
        self._api_token = api_token
        self._timeout = timeout
        self._session = session or requests

    @property
    def endpoint(self) -> str:
        return API_URL.format(account=self._account_id, model=MODEL_ID)

    def generate(
        self,
        prompt: str,
        width: int,
        height: int,
        seed: int | None = None,
        guidance: float | None = None,
        references: list[ReferenceImage] | tuple = (),
    ) -> GenerationResult:
        refs = list(references)
        validate_request(width, height, refs)

        fields = build_form_fields(prompt, width, height, seed, guidance)
        # Every part goes in `files` as (None, value) for text fields. requests only sends
        # multipart/form-data when `files` is set; with `data` alone it would send
        # application/x-www-form-urlencoded, which the documented API does not expect.
        multipart = {name: (None, value) for name, value in fields.items()}
        for index, ref in enumerate(refs):
            multipart[f"input_image_{index}"] = (ref.path.name, ref.path.read_bytes(), "image/png")

        headers = {"Authorization": f"Bearer {self._api_token}"}  # never logged, never stored

        started = time.perf_counter()
        try:
            response = self._session.post(
                self.endpoint,
                headers=headers,
                files=multipart,
                timeout=self._timeout,
            )
        except (requests.Timeout, requests.ConnectionError) as exc:
            raise TransientError(f"network error or timeout: {type(exc).__name__}") from exc
        latency = time.perf_counter() - started

        status = response.status_code
        if status == 200:
            image_bytes = decode_image_response(response.json())
            with Image.open(io.BytesIO(image_bytes)) as img:
                out_w, out_h = img.size
            return GenerationResult(
                image_bytes=image_bytes,
                width=out_w,
                height=out_h,
                latency_s=latency,
                status_code=status,
                request_fields=fields,
                references=refs,
            )
        if status == 429:
            retry_after = response.headers.get("retry-after") if hasattr(response, "headers") else None
            raise RateLimitError(
                "rate limited (HTTP 429)",
                retry_after=float(retry_after) if retry_after and retry_after.replace(".", "", 1).isdigit() else None,
            )
        if status >= 500:
            raise TransientError(f"server error HTTP {status}")
        snippet = (response.text or "")[:300]
        raise PermanentError(f"HTTP {status}: {snippet}")
