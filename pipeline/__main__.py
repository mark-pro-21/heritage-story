"""Single entry point.

    python -m pipeline validate      # check storyboard.json against the schema and rules
    python -m pipeline narration     # plan narration (dry run; nothing is sent)
    python -m pipeline radio-cut     # Phase 1 radio cut: narration + placeholder music + subtitles

Generation of new narration is a separate, explicit step (python -m pipeline.narration --generate <scenes>),
so a radio-cut run never spends API credit by itself. It uses whatever narration already matches the
current storyboard text.
"""

from __future__ import annotations

import json
import sys

from pipeline.assemble import radio_cut
from pipeline.config import ROOT
from pipeline.media import measure_loudness
from pipeline.music import placeholder_music
from pipeline.narration import available_narration, run as plan_narration
from pipeline.timeline import film_duration
from pipeline.validate import load_json, validate

STORYBOARD = ROOT / "storyboard.json"


def cmd_validate() -> int:
    errors = validate(load_json(STORYBOARD))
    print("OK: storyboard.json is valid" if not errors else "\n".join(errors))
    return 1 if errors else 0


def cmd_narration() -> int:
    rows = plan_narration(load_json(STORYBOARD))
    print(json.dumps(rows, ensure_ascii=False, indent=2))
    print("Plan only. Nothing was sent.")
    return 0


def cmd_radio_cut() -> int:
    storyboard = load_json(STORYBOARD)
    errors = validate(storyboard)
    if errors:
        print("Storyboard invalid; fix it first:\n" + "\n".join(errors))
        return 1
    narration = available_narration(storyboard)
    music = placeholder_music(film_duration(storyboard))
    report = radio_cut(storyboard, narration, music)
    loud = measure_loudness(ROOT / "outputs" / "radio_cut" / "radio_cut.wav")
    summary = {k: report[k] for k in ("status", "duration_s", "outputs", "scenes_with_narration",
                                      "scenes_missing_narration", "narration_not_approved",
                                      "narration_longer_than_scene")}
    summary["measured_loudness"] = loud
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


COMMANDS = {"validate": cmd_validate, "narration": cmd_narration, "radio-cut": cmd_radio_cut}


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[1] not in COMMANDS:
        print("usage: python -m pipeline {" + ",".join(COMMANDS) + "}")
        return 2
    return COMMANDS[argv[1]]()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
