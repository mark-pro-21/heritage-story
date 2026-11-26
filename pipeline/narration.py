"""Stage: Amharic narration, one WAV per scene, generated from storyboard.json.

Cache key per scene = hash(model, voice, exact narration_am text). Changing one scene's narration
regenerates only that scene. Everything else is reused.

Safety:
- The default is a PLAN (dry run). Generation happens only with generate=True (CLI: --generate).
- Each generated scene is marked human_review=pending in its sidecar. Acceptance is a human decision.
- Every model call is logged to runs.jsonl by the shared run log (no credentials).

Run:
    python -m pipeline.narration                      # plan only: what would be generated or reused
    python -m pipeline.narration --generate scene_02  # generate named scenes (needs approval to run)
"""

from __future__ import annotations

import json
import shutil
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from pipeline.cache import is_fresh, read_meta, stable_hash, write_meta
from pipeline.config import ROOT, load_settings
from pipeline.logging_config import RUNS_PATH, record_run, setup_logging
from pipeline.media import wav_duration
from pipeline.providers.tts_provider import MODEL_ID, GeminiTTSClient, estimate_cost_usd
from pipeline.retry import retry_call
from pipeline.validate import load_json

NARRATION_DIR = ROOT / "outputs" / "narration"
STORYBOARD_PATH = ROOT / "storyboard.json"
DEFAULT_VOICE = "Charon"
STAGE = "narration"


@dataclass(frozen=True)
class ScenePlan:
    scene_id: str
    text: str
    input_hash: str
    output: Path
    fresh: bool


def cache_key(text: str, voice: str, model: str = MODEL_ID) -> str:
    return stable_hash({"stage": STAGE, "model": model, "voice": voice, "language": "am", "text": text})


def plan(storyboard: dict, voice: str = DEFAULT_VOICE, out_dir: Path = NARRATION_DIR) -> list[ScenePlan]:
    plans = []
    for scene in storyboard["scenes"]:
        key = cache_key(scene["narration_am"], voice)
        output = out_dir / f"{scene['id']}.wav"
        plans.append(ScenePlan(scene["id"], scene["narration_am"], key, output, is_fresh(output, key)))
    return plans


def adopt_existing(scene_id: str, text: str, wav: Path, voice: str, source: str,
                   out_dir: Path = NARRATION_DIR) -> Path:
    """Reuse an existing WAV made from exactly these inputs (e.g. the EXP-03 scene 1 test). No API call."""
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{scene_id}.wav"
    shutil.copyfile(wav, target)
    write_meta(target, cache_key(text, voice), {
        "scene_id": scene_id, "model": MODEL_ID, "voice": voice, "source": source,
        "duration_s": round(wav_duration(target), 3), "human_review": "pending",
    })
    return target


def run(storyboard: dict, client=None, *, scenes: list[str] | None = None, generate: bool = False,
        voice: str = DEFAULT_VOICE, out_dir: Path = NARRATION_DIR, runs_path: Path = RUNS_PATH,
        max_retries: int = 3, sleep: Callable[[float], None] = time.sleep) -> list[dict]:
    """Return one status row per scene: reused, generated, would_generate, failed, or skipped."""
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for p in plan(storyboard, voice, out_dir):
        if scenes and p.scene_id not in scenes:
            rows.append({"scene_id": p.scene_id, "status": "skipped"})
            continue
        if p.fresh:
            rows.append({"scene_id": p.scene_id, "status": "reused", "path": str(p.output)})
            continue
        if not generate or client is None:
            rows.append({"scene_id": p.scene_id, "status": "would_generate", "input_hash": p.input_hash[:12]})
            continue

        base = {"stage": STAGE, "shot_id": p.scene_id, "provider": "google-gemini-api", "model": MODEL_ID,
                "params": {"voice": voice, "language": "am", "text_chars": len(p.text), "input_hash": p.input_hash},
                "seed": None, "gpu_minutes": None}

        def attempt(p=p, base=base):
            started = time.perf_counter()
            try:
                return client.synthesize(p.text, voice)
            except Exception as exc:
                record_run({**base, "latency_s": round(time.perf_counter() - started, 3), "status": "failure",
                            "output_path": None, "error": f"{type(exc).__name__}: {exc}"}, path=runs_path)
                raise

        try:
            result = retry_call(attempt, max_attempts=max_retries, base_delay=2.0, sleep=sleep)
        except Exception as exc:
            rows.append({"scene_id": p.scene_id, "status": "failed", "error": f"{type(exc).__name__}: {exc}"})
            continue
        p.output.write_bytes(result.wav_bytes)
        cost = estimate_cost_usd(result.duration_s, result.usage.get("promptTokenCount"))
        write_meta(p.output, p.input_hash, {"scene_id": p.scene_id, "model": MODEL_ID, "voice": voice,
                                            "duration_s": round(result.duration_s, 3), "human_review": "pending"})
        record_run({**base, "latency_s": round(result.latency_s, 3), "status": "success",
                    "output_path": str(p.output), "error": None, "audio_duration_s": round(result.duration_s, 3),
                    "usage": result.usage, "cost_usd_estimate": round(cost, 6)}, path=runs_path)
        rows.append({"scene_id": p.scene_id, "status": "generated", "path": str(p.output),
                     "duration_s": round(result.duration_s, 3)})
    return rows


def available_narration(storyboard: dict, voice: str = DEFAULT_VOICE, out_dir: Path = NARRATION_DIR) -> dict:
    """scene_id -> {path, duration_s, human_review} for every scene whose WAV matches its current inputs."""
    found = {}
    for p in plan(storyboard, voice, out_dir):
        if p.fresh:
            meta = read_meta(p.output) or {}
            found[p.scene_id] = {"path": p.output, "duration_s": wav_duration(p.output),
                                 "human_review": meta.get("human_review", "unknown")}
    return found


def main(argv: list[str]) -> int:
    setup_logging()
    generate = "--generate" in argv
    scenes = [a for a in argv[1:] if not a.startswith("--")] or None
    storyboard = load_json(STORYBOARD_PATH)
    client = None
    if generate:
        settings = load_settings()
        if not settings.has_gemini_key():
            print("GEMINI_API_KEY is not set. Nothing was sent.")
            return 2
        client = GeminiTTSClient(settings.gemini_api_key, timeout=settings.request_timeout_seconds)
    rows = run(storyboard, client, scenes=scenes, generate=generate)
    print(json.dumps(rows, ensure_ascii=False, indent=2))
    if not generate:
        print("Plan only. Nothing was sent. Use --generate with named scenes, after approval.")
    return 0 if all(r["status"] != "failed" for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
