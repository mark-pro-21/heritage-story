"""Gemini TTS provider and the single-scene experiment. Fake HTTP only: no network, no real key."""

import base64
import io
import json
import wave

import pytest
import requests

from pipeline.experiment_tts import run_tts_experiment
from pipeline.providers.tts_provider import (
    MODEL_ID,
    GeminiTTSClient,
    build_request_body,
    decode_audio_response,
    estimate_cost_usd,
)
from pipeline.retry import PermanentError, RateLimitError, TransientError

FAKE_KEY = "FAKE-GEMINI-KEY-do-not-log-7731"
AMHARIC = "የታላቁ አሳሽ ቫስኮ ዳ ጋማ ልጅ"


def wav_bytes(seconds=1.5, rate=24000):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(seconds * rate))
    return buf.getvalue()


def audio_payload(data: bytes, usage=None):
    return {"candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "audio/wav",
                                                                   "data": base64.b64encode(data).decode()}}]}}],
            "usageMetadata": usage or {"promptTokenCount": 12, "candidatesTokenCount": 38}}


class FakeResponse:
    def __init__(self, status_code=200, payload=None, headers=None, text=""):
        self.status_code, self._payload, self.headers, self.text = status_code, payload, headers or {}, text

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, responses=None, raise_exc=None):
        self.responses, self.raise_exc, self.calls = list(responses or []), raise_exc, []

    def post(self, url, headers, json, timeout):
        self.calls.append({"url": url, "headers": headers, "json": json})
        if self.raise_exc is not None:
            raise self.raise_exc
        return self.responses.pop(0)


def test_request_matches_the_documented_shape():
    session = FakeSession([FakeResponse(200, audio_payload(wav_bytes()))])
    GeminiTTSClient(FAKE_KEY, session=session).synthesize(AMHARIC, "Charon")
    call = session.calls[0]
    assert call["url"] == f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL_ID}:generateContent"
    assert call["json"] == build_request_body(AMHARIC, "Charon")
    assert call["json"]["generationConfig"]["speechConfig"]["voiceConfig"] == {"voice": "Charon"}
    assert call["json"]["contents"][0]["parts"][0]["text"] == AMHARIC  # Amharic sent unchanged


def test_key_is_sent_only_in_the_header_and_never_in_the_result():
    session = FakeSession([FakeResponse(200, audio_payload(wav_bytes()))])
    result = GeminiTTSClient(FAKE_KEY, session=session).synthesize(AMHARIC, "Charon")
    assert session.calls[0]["headers"]["x-goog-api-key"] == FAKE_KEY
    assert FAKE_KEY not in json.dumps(session.calls[0]["json"])
    assert FAKE_KEY not in repr(result.request_fields)


def test_wav_response_is_decoded_and_its_duration_measured():
    session = FakeSession([FakeResponse(200, audio_payload(wav_bytes(seconds=2.0)))])
    result = GeminiTTSClient(FAKE_KEY, session=session).synthesize(AMHARIC, "Charon")
    assert result.duration_s == pytest.approx(2.0)
    assert (result.sample_rate, result.channels, result.sample_width_bytes) == (24000, 1, 2)
    assert result.response_was_wav is True
    assert result.usage["promptTokenCount"] == 12


def test_headerless_pcm_is_wrapped_as_wav():
    pcm = b"\x00\x00" * 24000  # one second of 24 kHz mono 16-bit
    wav, was_wav = decode_audio_response(audio_payload(pcm))
    assert was_wav is False
    assert wav[:4] == b"RIFF"


def test_missing_audio_is_a_permanent_error():
    with pytest.raises(PermanentError, match="no inlineData"):
        decode_audio_response({"candidates": []})


def test_empty_text_is_refused_before_any_call():
    session = FakeSession([])
    with pytest.raises(PermanentError, match="empty"):
        GeminiTTSClient(FAKE_KEY, session=session).synthesize("   ", "Charon")
    assert session.calls == []


@pytest.mark.parametrize("status,exc", [(429, RateLimitError), (503, TransientError), (400, PermanentError)])
def test_http_errors_map_to_retry_classes(status, exc):
    session = FakeSession([FakeResponse(status, headers={"retry-after": "5"}, text="err")])
    with pytest.raises(exc):
        GeminiTTSClient(FAKE_KEY, session=session).synthesize(AMHARIC, "Charon")


def test_timeout_is_transient():
    session = FakeSession(raise_exc=requests.Timeout("slow"))
    with pytest.raises(TransientError):
        GeminiTTSClient(FAKE_KEY, session=session).synthesize(AMHARIC, "Charon")


def test_missing_key_is_refused():
    with pytest.raises(PermanentError, match="GEMINI_API_KEY"):
        GeminiTTSClient("")


def test_cost_estimate_uses_the_published_audio_rate():
    # 10 s of audio = 250 audio tokens at $9 per 1M = $0.00225 (matches the published 10 s equivalent).
    assert estimate_cost_usd(10.0) == pytest.approx(0.00225)
    assert estimate_cost_usd(10.0, input_text_tokens=1000) == pytest.approx(0.00225 + 0.0005)


class FakeClient:
    def __init__(self, failures=None, seconds=3.0):
        self.failures, self.seconds, self.calls = list(failures or []), seconds, 0

    def synthesize(self, text, voice):
        from pipeline.providers.tts_provider import SpeechResult
        self.calls += 1
        if self.failures:
            raise self.failures.pop(0)
        data = wav_bytes(self.seconds)
        return SpeechResult(data, self.seconds, 24000, 1, 2, 0.8, 200, {"promptTokenCount": 20}, True,
                            {"voice": voice})


def test_experiment_saves_audio_metadata_and_marks_review_pending(tmp_path):
    runs = tmp_path / "runs.jsonl"
    summary = run_tts_experiment(FakeClient(), scene_id="scene_01", text=AMHARIC, voice="Charon",
                                 out_dir=tmp_path / "out", runs_path=runs, sleep=lambda _s: None)
    assert summary["status"] == "success"
    assert summary["human_review"] == "pending"
    meta = json.loads((tmp_path / "out" / "scene_01_Charon.json").read_text(encoding="utf-8"))
    assert meta["text"] == AMHARIC
    assert meta["human_review"]["status"] == "pending"
    assert (tmp_path / "out" / "scene_01_Charon.wav").read_bytes()[:4] == b"RIFF"
    record = json.loads(runs.read_text(encoding="utf-8").splitlines()[-1])
    assert record["model"] == MODEL_ID and record["status"] == "success"
    assert record["audio_duration_s"] == pytest.approx(3.0)
    assert record["cost_usd_estimate"] > 0


def test_experiment_never_exceeds_two_calls_and_logs_failures(tmp_path):
    runs = tmp_path / "runs.jsonl"
    client = FakeClient(failures=[TransientError(str(i)) for i in range(10)])
    summary = run_tts_experiment(client, scene_id="scene_01", text=AMHARIC, voice="Charon",
                                 out_dir=tmp_path / "out", runs_path=runs, max_retries=10, sleep=lambda _s: None)
    assert summary["status"] == "failure"
    assert client.calls == 2
    statuses = [json.loads(l)["status"] for l in runs.read_text(encoding="utf-8").splitlines()]
    assert statuses == ["failure", "failure"]


def test_experiment_log_never_contains_the_key(tmp_path):
    runs = tmp_path / "runs.jsonl"
    session = FakeSession([FakeResponse(200, audio_payload(wav_bytes()))])
    run_tts_experiment(GeminiTTSClient(FAKE_KEY, session=session), scene_id="scene_01", text=AMHARIC,
                       voice="Charon", out_dir=tmp_path / "out", runs_path=runs, sleep=lambda _s: None)
    assert FAKE_KEY not in runs.read_text(encoding="utf-8")
    for f in (tmp_path / "out").iterdir():
        assert FAKE_KEY.encode() not in f.read_bytes()
