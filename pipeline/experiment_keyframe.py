"""Controlled keyframe experiment for FLUX.2 klein 4B (Cloudflare Workers AI).

It makes four generation calls, in this order, and stops at the first failure:
  1. character_reference         text-only, 384x384. Becomes the reference (must be < 512x512).
  2. text_only_portrait          text-only, 720x1280 (9:16). Checks portrait output size.
  3. reference_portrait          reference-guided, 720x1280 (9:16).
  4. reference_landscape         reference-guided, 1280x720 (16:9). Checks landscape output size.

Every attempt is checked against the daily neuron limit BEFORE it is sent, and every attempt
(success, failure, or blocked) is appended to runs.jsonl. Artifacts go to outputs/experiments/,
which is git-ignored.

Run (after adding credentials to .env, see README):
    python -m pipeline.experiment_keyframe
"""

from __future__ import annotations

import hashlib
import json
import logging
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from pipeline.budget import BudgetExceeded, check_budget
from pipeline.config import ROOT, load_settings
from pipeline.costs import estimate_generation
from pipeline.logging_config import RUNS_PATH, record_run, setup_logging
from pipeline.providers.image_provider import (
    MODEL_ID,
    FluxKleinClient,
    ReferenceImage,
    read_reference,
)
from pipeline.retry import PermanentError, retry_call
from pipeline.validate import load_json

log = logging.getLogger(__name__)

STORYBOARD_PATH = ROOT / "storyboard.json"
EXPERIMENTS_DIR = ROOT / "outputs" / "experiments"
PROVIDER = "cloudflare-workers-ai"
STAGE = "keyframe_experiment"

# Hard cap on calls actually sent in one run, retries included. The experiment is four calls.
MAX_EXPERIMENT_CALLS = 4


class ExperimentCallLimit(PermanentError):
    """Raised when the run would send more calls than MAX_EXPERIMENT_CALLS."""


# Fixed seeds so the experiment can be reproduced. 1008 is shot_08's storyboard seed.
CHARACTER_SEED = 7001
SHOT_SEED = 1008


@dataclass(frozen=True)
class Step:
    name: str
    shot_id: str
    prompt: str
    width: int
    height: int
    seed: int
    use_character_reference: bool


def build_plan(character_prompt: str, shot_prompt: str) -> list[Step]:
    return [
        Step("character_reference", "character", character_prompt, 384, 384, CHARACTER_SEED, False),
        Step("text_only_portrait", "shot_08", shot_prompt, 720, 1280, SHOT_SEED, False),
        Step("reference_portrait", "shot_08", shot_prompt, 720, 1280, SHOT_SEED, True),
        Step("reference_landscape", "shot_08", shot_prompt, 1280, 720, SHOT_SEED, True),
    ]


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_experiment(
    client,
    *,
    character_prompt: str = "",
    shot_prompt: str = "",
    out_dir: Path,
    runs_path: Path,
    daily_limit: int,
    max_retries: int,
    max_calls: int = MAX_EXPERIMENT_CALLS,
    plan: list[Step] | None = None,
    reference_path: Path | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> list[dict]:
    """Run a plan of steps. `reference_path` supplies an existing reference image for steps that need one."""
    out_dir.mkdir(parents=True, exist_ok=True)
    summaries: list[dict] = []
    calls = {"sent": 0}  # every call actually sent, retries included, across the whole run

    for step in (plan if plan is not None else build_plan(character_prompt, shot_prompt)):
        refs: list[ReferenceImage] = []
        if step.use_character_reference:
            if reference_path is None:
                raise RuntimeError("character reference was not generated; cannot run reference-guided steps")
            refs = [read_reference(reference_path)]

        estimate = estimate_generation(step.width, step.height, [(r.width, r.height) for r in refs])

        def attempt(step=step, refs=refs, estimate=estimate):
            # The budget is checked on every attempt, since retries are paid calls too.
            check_budget(estimate.neurons, daily_limit, runs_path)
            base = {
                "stage": STAGE,
                "step": step.name,
                "shot_id": step.shot_id,
                "provider": PROVIDER,
                "model": MODEL_ID,
                "params": {
                    "width": step.width,
                    "height": step.height,
                    "seed": step.seed,
                    "reference_count": len(refs),
                    "reference_names": [r.path.name for r in refs],
                },
                "seed": step.seed,
                **estimate.as_dict(),
                "gpu_minutes": None,
            }
            if calls["sent"] >= max_calls:
                raise ExperimentCallLimit(
                    f"experiment call limit of {max_calls} reached; retries count toward it. Stopping."
                )
            calls["sent"] += 1
            started = time.perf_counter()
            try:
                result = client.generate(
                    step.prompt,
                    step.width,
                    step.height,
                    seed=step.seed,
                    references=refs,
                )
            except Exception as exc:
                record_run(
                    {**base, "latency_s": round(time.perf_counter() - started, 3),
                     "status": "failure", "output_path": None, "error": f"{type(exc).__name__}: {exc}"},
                    path=runs_path,
                )
                raise
            # Success is logged after the file is saved, so the record carries the real output path.
            attempt.base = base
            return result

        try:
            result = retry_call(attempt, max_attempts=max_retries, base_delay=2.0, sleep=sleep)
        except BudgetExceeded as exc:
            record_run({"stage": STAGE, "step": step.name, "status": "blocked", "error": str(exc),
                        "provider": PROVIDER, "model": MODEL_ID}, path=runs_path)
            summaries.append({"step": step.name, "status": "blocked", "error": str(exc)})
            break
        except Exception as exc:
            summaries.append({"step": step.name, "status": "failure", "error": f"{type(exc).__name__}: {exc}"})
            break

        png_path = out_dir / f"{step.name}.png"
        png_path.write_bytes(result.image_bytes)
        record_run(
            {**attempt.base, "latency_s": round(result.latency_s, 3), "status": "success",
             "output_path": str(png_path), "error": None,
             "actual_width": result.width, "actual_height": result.height},
            path=runs_path,
        )
        meta = {
            "step": step.name,
            "shot_id": step.shot_id,
            "model": MODEL_ID,
            "prompt": step.prompt,
            "requested": {"width": step.width, "height": step.height, "seed": step.seed},
            "actual": {"width": result.width, "height": result.height},
            "dimensions_match": (result.width, result.height) == (step.width, step.height),
            "latency_s": round(result.latency_s, 3),
            "estimate": estimate.as_dict(),
            "references": [
                {"file": r.path.name, "sha256": sha256_of(r.path), "width": r.width, "height": r.height}
                for r in refs
            ],
            "output_file": png_path.name,
            "output_sha256": hashlib.sha256(result.image_bytes).hexdigest(),
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        (out_dir / f"{step.name}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

        if step.name == "character_reference":
            reference_path = png_path
        summaries.append({"step": step.name, "status": "success", **{k: meta[k] for k in
                          ("requested", "actual", "dimensions_match", "latency_s", "estimate")}})

    (out_dir / "summary.json").write_text(json.dumps(summaries, ensure_ascii=False, indent=2), encoding="utf-8")
    return summaries


def main() -> int:
    setup_logging()
    settings = load_settings()
    if not settings.has_cloudflare_credentials():
        print(
            "Cloudflare credentials are not set. Add CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN "
            "to a local .env file (see .env.example and the README). Nothing was sent."
        )
        return 2

    storyboard = load_json(STORYBOARD_PATH)
    refs = {r["name"]: r for r in storyboard["style"]["character_references"]}
    character_prompt = refs["cristovao_da_gama"]["prompt_en"]
    shot_prompt = next(s for s in storyboard["shots"] if s["id"] == "shot_08")["image_prompt_en"]

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = EXPERIMENTS_DIR / f"keyframe_{stamp}"

    client = FluxKleinClient(
        settings.cloudflare_account_id,
        settings.cloudflare_api_token,
        timeout=settings.request_timeout_seconds,
    )
    summaries = run_experiment(
        client,
        character_prompt=character_prompt,
        shot_prompt=shot_prompt,
        out_dir=out_dir,
        runs_path=RUNS_PATH,
        daily_limit=settings.daily_neuron_limit,
        max_retries=settings.max_retries,
    )

    print(f"Artifacts: {out_dir}")
    for item in summaries:
        print(f"  {item['step']}: {item['status']}")
        if item["status"] != "success":
            print(f"    {item['error']}")
    return 0 if all(item["status"] == "success" for item in summaries) and len(summaries) == 4 else 1


if __name__ == "__main__":
    sys.exit(main())
