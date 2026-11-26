"""Narration provider: Gemini TTS (gemini-3.8-flash-tts), single speaker.

Documented request (ai.google.dev speech-generation page, checked 2026-11-26):
- POST https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent
- header x-goog-api-key: <key>
- body: {"contents": [{"role": "user", "parts": [{"text": ...}]}],
         "generationConfig": {"responseModalities": ["AUDIO"],
                              "speechConfig": {"voiceConfig": {"voice": "<name>"}}}}
Documented response: candidates[0].content.parts[0].inlineData.data, base64. For the 3.8 models the unary
default is WAV (RIFF), 24 kHz, mono, 16-bit PCM. Older models returned headerless PCM, which this module
wraps in a WAV header if it ever receives it.

Amharic is listed as supported for gemini-3.8-flash-tts. Support on paper is NOT proof of quality:
every voice must pass a native Amharic speaker's review before full narration is generated.

The key is sent only in the request header. It is never stored in the result or logged.
"""

from __future__ import annotations

import base64
import io
import time
import wave
from dataclasses import dataclass, field

import requests

from pipeline.retry import PermanentError, RateLimitError, TransientError

MODEL_ID = "gemini-3.8-flash-tts"
API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

# Published Standard price for gemini-3.8-flash-tts through 2026-12-31: $9.00 per 1M audio output tokens,
# 25 audio tokens per second. Input text is $0.50 per 1M tokens. A free tier is also listed.
# These are estimates for logging, not a bill.
AUDIO_TOKENS_PER_SECOND = 25
USD_PER_AUDIO_TOKEN = 9.00 / 1_000_000
USD_PER_TEXT_TOKEN = 0.50 / 1_000_000

PCM_SAMPLE_RATE = 24_000  # used only if the response is headerless PCM


@dataclass
class SpeechResult:
    wav_bytes: bytes
    duration_s: float
    sample_rate: int
    channels: int
    sample_width_bytes: int
    latency_s: float
    status_code: int
    usage: dict = field(default_factory=dict)  # usageMetadata from the response, if any
    response_was_wav: bool = True
    request_fields: dict = field(default_factory=dict)  # never contains credentials


def estimate_cost_usd(duration_s: float, input_text_tokens: int | None = None) -> float:
    """Estimate from the published rates: audio by duration, text by tokens when the response reports them."""
    audio = duration_s * AUDIO_TOKENS_PER_SECOND * USD_PER_AUDIO_TOKEN
    text = (input_text_tokens or 0) * USD_PER_TEXT_TOKEN
    return audio + text


def build_request_body(text: str, voice: str) -> dict:
    return {
        "contents": [{"role": "user", "parts": [{"text": text}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"voice": voice}},
        },
    }


def _pcm_to_wav(pcm: bytes, sample_rate: int = PCM_SAMPLE_RATE) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(pcm)
    return buf.getvalue()


def decode_audio_response(payload: dict) -> tuple[bytes, bool]:
    """Return (wav_bytes, response_was_wav). Raises PermanentError if no audio is present."""
    try:
        data = payload["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]
    except (KeyError, IndexError, TypeError) as exc:
        raise PermanentError("unexpected response shape: no inlineData audio") from exc
    try:
        raw = base64.b64decode(data, validate=True)
    except (ValueError, TypeError) as exc:
        raise PermanentError(f"audio is not valid Base64: {exc}") from exc
    if raw[:4] == b"RIFF":
        return raw, True
    return _pcm_to_wav(raw), False


def wav_properties(wav_bytes: bytes) -> tuple[float, int, int, int]:
    """(duration_s, sample_rate, channels, sample_width_bytes) read from the WAV header."""
    with wave.open(io.BytesIO(wav_bytes), "rb") as w:
        frames = w.getnframes()
        rate = w.getframerate()
        return frames / float(rate), rate, w.getnchannels(), w.getsampwidth()


class GeminiTTSClient:
    """Thin HTTP client. `session` is injectable so tests never touch the network."""

    def __init__(self, api_key: str, model: str = MODEL_ID, timeout: float = 120.0, session=None):
        if not api_key:
            raise PermanentError("GEMINI_API_KEY is required (see .env.example)")
        self._api_key = api_key
        self._model = model
        self._timeout = timeout
        self._session = session or requests

    @property
    def endpoint(self) -> str:
        return API_URL.format(model=self._model)

    def synthesize(self, text: str, voice: str) -> SpeechResult:
        if not text.strip():
            raise PermanentError("empty narration text")
        body = build_request_body(text, voice)
        headers = {"x-goog-api-key": self._api_key, "Content-Type": "application/json"}  # never logged

        started = time.perf_counter()
        try:
            response = self._session.post(self.endpoint, headers=headers, json=body, timeout=self._timeout)
        except (requests.Timeout, requests.ConnectionError) as exc:
            raise TransientError(f"network error or timeout: {type(exc).__name__}") from exc
        latency = time.perf_counter() - started

        status = response.status_code
        if status == 200:
            payload = response.json()
            wav_bytes, was_wav = decode_audio_response(payload)
            duration, rate, channels, width = wav_properties(wav_bytes)
            return SpeechResult(
                wav_bytes=wav_bytes,
                duration_s=duration,
                sample_rate=rate,
                channels=channels,
                sample_width_bytes=width,
                latency_s=latency,
                status_code=status,
                usage=payload.get("usageMetadata", {}) or {},
                response_was_wav=was_wav,
                request_fields={"model": self._model, "voice": voice, "text_chars": len(text)},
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
