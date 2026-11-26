"""Controlled Ethiopian-setting experiment for shot 8 (two calls only).

Purpose: keep the improved 1540s Portuguese equipment from the shot 8 historical experiment, and make
the setting read clearly as the Ethiopian highlands of the Ethiopian-Adal war (1540s).

Only the prompt changes. Same character reference, same seed (1008), same sizes as the shot 8 run.
  1. ethiopia_portrait    720x1280 (9:16), reference-guided
  2. ethiopia_landscape   1280x720 (16:9), reference-guided

The setting and forces are artistic interpretation, shaped by the storyboard and general historical
knowledge. They are not a documented scene. storyboard.json is not changed by this module.

Run:  python -m pipeline.experiment_ethiopia
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone

from pipeline.config import ROOT, load_settings
from pipeline.experiment_keyframe import Step, run_experiment
from pipeline.logging_config import RUNS_PATH, setup_logging
from pipeline.providers.image_provider import FluxKleinClient

EXPERIMENTS_DIR = ROOT / "outputs" / "experiments"
REFERENCE_FILE = EXPERIMENTS_DIR / "keyframe_20261126T153614Z" / "character_reference.png"

ETHIOPIA_MAX_CALLS = 2
SEED = 1008  # same seed as shot 8, so only the prompt changes

# Artistic interpretation. Revised after the first call was rejected by the content-safety filter:
# gunsmoke, matchlock muskets and detailed weapon descriptions were removed (approved 2026-11-26).
ETHIOPIA_PROMPT = (
    "Cinematic historical photograph of the same man as the reference portrait: dark shoulder-length hair, "
    "short well-groomed beard, serious expression, same face. He is a 16th-century Portuguese officer in the "
    "1540s Ethiopian highlands of northern Ethiopia, wearing a plain open-faced steel helmet and a steel "
    "breastplate over a buff leather coat. Setting: a historically grounded 1540s Ethiopian landscape of "
    "flat-topped tabletop mountains and steep stepped escarpments, terraced hillsides, dry highland grass and "
    "scattered acacia trees, a lake in the valley below, highland mist. Behind him, Ethiopian highland soldiers "
    "and Adal soldiers in period clothing, cotton turbans and padded cotton coats, standing in the valley. "
    "Period-accurate clothing throughout. Dramatic natural light, photorealistic cinematic style, no text, "
    "no logos, no gore, no fantasy elements, no gems, no modern items."
)


def build_plan() -> list[Step]:
    return [
        Step("ethiopia_portrait", "shot_08", ETHIOPIA_PROMPT, 720, 1280, SEED, True),
        Step("ethiopia_landscape", "shot_08", ETHIOPIA_PROMPT, 1280, 720, SEED, True),
    ]


def main() -> int:
    setup_logging()
    settings = load_settings()
    if not settings.has_cloudflare_credentials():
        print("Cloudflare credentials are not set. See the README. Nothing was sent.")
        return 2
    if not REFERENCE_FILE.exists():
        print(f"Reference image not found: {REFERENCE_FILE}. Nothing was sent.")
        return 2

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = EXPERIMENTS_DIR / f"ethiopia_setting_{stamp}"
    client = FluxKleinClient(
        settings.cloudflare_account_id,
        settings.cloudflare_api_token,
        timeout=settings.request_timeout_seconds,
    )
    summaries = run_experiment(
        client,
        out_dir=out_dir,
        runs_path=RUNS_PATH,
        daily_limit=settings.daily_neuron_limit,
        max_retries=settings.max_retries,
        max_calls=ETHIOPIA_MAX_CALLS,
        plan=build_plan(),
        reference_path=REFERENCE_FILE,
    )
    print(f"Artifacts: {out_dir}")
    for item in summaries:
        print(f"  {item['step']}: {item['status']}")
        if item["status"] != "success":
            print(f"    {item.get('error', '')}")
    return 0 if len(summaries) == 2 and all(s["status"] == "success" for s in summaries) else 1


if __name__ == "__main__":
    sys.exit(main())
