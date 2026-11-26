"""Controlled historical-prompt experiment for shot 8 (two calls only).

Purpose: test whether a more historically specific prompt improves 1540s Portuguese equipment,
while keeping the face, hair and beard of the approved character reference.

Both calls use the character reference from the committed run keyframe_20261126T153614Z.
  1. shot8_historical_portrait   720x1280 (9:16), reference-guided
  2. shot8_historical_landscape  1280x720 (16:9), reference-guided

The shot 8 prompt in storyboard.json is NOT changed by this module. Any change to production
prompts needs a separate approval after the results are reviewed.

Run:  python -m pipeline.experiment_shot8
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

# Maximum calls for this experiment, retries included. Approved as two additional calls.
SHOT8_MAX_CALLS = 2
SEED = 1008  # shot 8's storyboard seed, kept so the only change is the prompt

# Artistic interpretation, labelled as such. Historical equipment is a reasoned choice for the 1540s
# (open morion helmet, buff coat with plate, bandolier, cross-hilt sword, matchlock), not a documented
# uniform. Facial identity comes from the reference image, not from this text.
SHOT8_HISTORICAL_PROMPT = (
    "Cinematic historical photograph of the same man as the reference portrait: dark shoulder-length hair, "
    "short well-groomed beard, serious expression, same face. He is a 16th-century Portuguese infantry officer "
    "in the 1540s Ethiopian Highlands, on a muddy battlefield near Lake Ashenge. He wears period-accurate "
    "equipment: a plain open-faced steel morion helmet with no decoration, a steel breastplate over a buff "
    "leather coat, a leather bandolier with powder flasks, and a plain sword with a simple cross-hilt. A discreet "
    "bandage is on one forearm. No gems, no crests, no fantasy elements, no modern items. Background: highland "
    "hills, Ethiopian and Adal soldiers in period clothing with spears and shields, matchlock smoke, distant "
    "figures. Dramatic natural lighting, realistic textures, photorealistic, no text, no logos, no gore."
)


def build_plan() -> list[Step]:
    return [
        Step("shot8_historical_portrait", "shot_08", SHOT8_HISTORICAL_PROMPT, 720, 1280, SEED, True),
        Step("shot8_historical_landscape", "shot_08", SHOT8_HISTORICAL_PROMPT, 1280, 720, SEED, True),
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
    out_dir = EXPERIMENTS_DIR / f"shot8_historical_{stamp}"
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
        max_calls=SHOT8_MAX_CALLS,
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
