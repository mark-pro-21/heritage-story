"""Single-scene Amharic TTS experiment (Phase 1, before full narration).

Generates ONE scene's Amharic narration from storyboard.json with Gemini TTS, saves the WAV and its
metadata, and logs every attempt to runs.jsonl. The output is NOT accepted until a native Amharic
speaker has reviewed pronunciation and naturalness. A successful API response is not proof of quality.

Run:  python -m pipeline.experiment_tts [scene_id] [voice]
Default: scene_01 (names and a numeral, a demanding pronunciation test), voice Charon ("Informative").
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from pipeline.config import ROOT, load_settings
from pipeline.logging_config import RUNS_PATH, record_run, setup_logging
from pipeline.providers.tts_provider import MODEL_ID, GeminiTTSClient, estimate_cost_usd
from pipeline.retry import PermanentError, retry_call
from pipeline.validate import load_json

STORYBOARD_PATH = ROOT / "storyboard.json"
OUT_ROOT = ROOT / "outputs" / "narration_experiments"
STAGE = "narration_experiment"
PROVIDER = "google-gemini-api"
MAX_CALLS = 2  # one call, plus at most one retry on a transient error
DEFAULT_SCENE = "scene_01"
DEFAULT_VOICE = "Charon"


class CallLimit(PermanentError):
    """The run would send more calls than MAX_CALLS."""


def run_tts_experiment(
    client,
    *,
    scene_id: str,
    text: str,
    voice: str,
    out_dir: Path,
    runs_path: Path,
    max_retries: int = 2,
    max_calls: int = MAX_CALLS,
    sleep: Callable[[float], None] = time.sleep,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    text_sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
    base = {
        "stage": STAGE,
        "shot_id": scene_id,
        "provider": PROVIDER,
        "model": MODEL_ID,
        "params": {"voice": voice, "language": "am", "text_chars": len(text), "text_sha256": text_sha},
        "seed": None,  # the TTS API takes no seed; output may vary between calls
        "gpu_minutes": None,
    }
    calls = {"sent": 0}

    def attempt():
        if calls["sent"] >= max_calls:
            raise CallLimit(f"call limit of {max_calls} reached; stopping")
        calls["sent"] += 1
        started = time.perf_counter()
        try:
            return client.synthesize(text, voice)
        except Exception as exc:
            record_run({**base, "latency_s": round(time.perf_counter() - started, 3), "status": "failure",
                        "output_path": None, "error": f"{type(exc).__name__}: {exc}"}, path=runs_path)
            raise

    try:
        result = retry_call(attempt, max_attempts=max_retries, base_delay=2.0, sleep=sleep)
    except Exception as exc:
        summary = {"scene_id": scene_id, "status": "failure", "error": f"{type(exc).__name__}: {exc}"}
        (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        return summary

    wav_path = out_dir / f"{scene_id}_{voice}.wav"
    wav_path.write_bytes(result.wav_bytes)
    prompt_tokens = result.usage.get("promptTokenCount")
    cost = estimate_cost_usd(result.duration_s, prompt_tokens)
    record_run({**base, "latency_s": round(result.latency_s, 3), "status": "success",
                "output_path": str(wav_path), "error": None,
                "audio_duration_s": round(result.duration_s, 3),
                "usage": result.usage,
                "cost_usd_estimate": round(cost, 6),
                "cost_basis": "published Standard rate through 2026: $9/1M audio tokens at 25 tokens/s; $0.50/1M text tokens; free tier also listed"},
               path=runs_path)

    meta = {
        "scene_id": scene_id,
        "model": MODEL_ID,
        "voice": voice,
        "language": "am",
        "text": text,
        "text_sha256": text_sha,
        "audio_file": wav_path.name,
        "audio_sha256": hashlib.sha256(result.wav_bytes).hexdigest(),
        "duration_s": round(result.duration_s, 3),
        "sample_rate": result.sample_rate,
        "channels": result.channels,
        "sample_width_bytes": result.sample_width_bytes,
        "response_was_wav": result.response_was_wav,
        "latency_s": round(result.latency_s, 3),
        "usage": result.usage,
        "cost_usd_estimate": round(cost, 6),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "human_review": {
            "status": "pending",
            "required": "native Amharic speaker: pronunciation (names, numerals), naturalness, pacing",
        },
    }
    (out_dir / f"{scene_id}_{voice}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {"scene_id": scene_id, "status": "success", "duration_s": meta["duration_s"],
               "latency_s": meta["latency_s"], "cost_usd_estimate": meta["cost_usd_estimate"],
               "human_review": "pending"}
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def main(argv: list[str]) -> int:
    setup_logging()
    scene_id = argv[1] if len(argv) > 1 else DEFAULT_SCENE
    voice = argv[2] if len(argv) > 2 else DEFAULT_VOICE
    settings = load_settings()
    if not settings.has_gemini_key():
        print("GEMINI_API_KEY is not set. Add it to your local .env (see .env.example). Nothing was sent.")
        return 2
    scenes = {s["id"]: s for s in load_json(STORYBOARD_PATH)["scenes"]}
    if scene_id not in scenes:
        print(f"Unknown scene {scene_id!r}. Nothing was sent.")
        return 2
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = OUT_ROOT / f"tts_{stamp}"
    client = GeminiTTSClient(settings.gemini_api_key, timeout=settings.request_timeout_seconds)
    summary = run_tts_experiment(client, scene_id=scene_id, text=scenes[scene_id]["narration_am"], voice=voice,
                                 out_dir=out_dir, runs_path=RUNS_PATH)
    print(f"Artifacts: {out_dir}")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print("Human review is REQUIRED before this narration is accepted.")
    return 0 if summary["status"] == "success" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
