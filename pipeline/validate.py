"""Validate storyboard.json against the JSON Schema and cross-field rules.

Schema validation catches shape problems (missing fields, wrong types, ranges).
The checks in `check_rules` catch problems the schema cannot express easily:
durations that do not add up, shots pointing at unknown scenes, and so on.

Run:  python -m pipeline.validate storyboard.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "schema" / "storyboard.schema.json"
DEFAULT_STORYBOARD = ROOT / "storyboard.json"

# Tolerance for floating-point sums of durations (seconds).
DURATION_EPSILON = 0.01


def load_json(path: Path) -> dict:
    # utf-8 explicitly: the narration is Amharic (Ethiopic script).
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def schema_errors(storyboard: dict, schema: dict) -> list[str]:
    validator = Draft202012Validator(schema)
    errors = []
    for err in sorted(validator.iter_errors(storyboard), key=lambda e: list(e.path)):
        location = "/".join(str(p) for p in err.path) or "<root>"
        errors.append(f"schema: {location}: {err.message}")
    return errors


def check_rules(storyboard: dict) -> list[str]:
    """Rules the JSON Schema cannot express cleanly. Returns a list of error messages."""
    errors: list[str] = []

    scene_ids = [scene["id"] for scene in storyboard.get("scenes", [])]
    shots = storyboard.get("shots", [])
    shot_ids = [shot["id"] for shot in shots]

    if len(set(scene_ids)) != len(scene_ids):
        errors.append("rule: scene ids must be unique")
    if len(set(shot_ids)) != len(shot_ids):
        errors.append("rule: shot ids must be unique")

    # Every shot must belong to an existing scene, and every scene needs at least one shot.
    for shot in shots:
        if shot.get("scene_id") not in scene_ids:
            errors.append(f"rule: {shot.get('id')} refers to unknown scene {shot.get('scene_id')!r}")
    for scene_id in scene_ids:
        if not any(shot.get("scene_id") == scene_id for shot in shots):
            errors.append(f"rule: {scene_id} has no shots")

    # Shot durations plus the end card must equal the film duration.
    shot_total = sum(float(shot.get("duration_seconds", 0)) for shot in shots)
    end_card = storyboard.get("end_card", {})
    end_total = float(end_card.get("duration_seconds", 0))
    film_total = float(storyboard.get("project", {}).get("duration_seconds", 0))
    if abs(shot_total + end_total - film_total) > DURATION_EPSILON:
        errors.append(
            f"rule: shots ({shot_total:.2f}s) + end card ({end_total:.2f}s) "
            f"must equal project duration ({film_total:.2f}s)"
        )

    # Character references used by shots must exist in the style block.
    known_refs = {ref["name"] for ref in storyboard.get("style", {}).get("character_references", [])}
    for shot in shots:
        for ref in shot.get("character_refs", []):
            if ref not in known_refs:
                errors.append(f"rule: {shot.get('id')} uses unknown character ref {ref!r}")

    # Seeds must be unique so that caches and outputs are never confused across shots.
    seeds = [shot.get("seed") for shot in shots]
    if len(set(seeds)) != len(seeds):
        errors.append("rule: shot seeds must be unique")

    return errors


def validate(storyboard: dict, schema: dict | None = None) -> list[str]:
    """Return every validation error. An empty list means the storyboard is valid."""
    if schema is None:
        schema = load_json(SCHEMA_PATH)
    errors = schema_errors(storyboard, schema)
    # Cross-field rules assume the basic shape is right, so skip them if the schema failed.
    if not errors:
        errors = check_rules(storyboard)
    return errors


def main(argv: list[str]) -> int:
    path = Path(argv[1]) if len(argv) > 1 else DEFAULT_STORYBOARD
    try:
        storyboard = load_json(path)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"FAILED to read {path}: {exc}", file=sys.stderr)
        return 2

    errors = validate(storyboard)
    if errors:
        print(f"INVALID: {path}")
        for message in errors:
            print(f"  - {message}")
        return 1
    print(f"OK: {path} is valid")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
