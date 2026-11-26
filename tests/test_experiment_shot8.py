"""Shot 8 historical experiment: two calls, reference-guided, capped, no storyboard change."""

import io
import json

import pytest
from PIL import Image

from pipeline.experiment_keyframe import run_experiment
from pipeline.experiment_shot8 import SEED, SHOT8_HISTORICAL_PROMPT, SHOT8_MAX_CALLS, build_plan
from pipeline.providers.image_provider import GenerationResult
from pipeline.retry import TransientError


def png(width, height):
    buf = io.BytesIO()
    Image.new("RGB", (width, height), (40, 40, 40)).save(buf, format="PNG")
    return buf.getvalue()


class FakeClient:
    def __init__(self, failures=None):
        self.failures = list(failures or [])
        self.calls = []

    def generate(self, prompt, width, height, seed=None, guidance=None, references=()):
        self.calls.append({"width": width, "height": height, "refs": [r.path.name for r in references]})
        if self.failures:
            raise self.failures.pop(0)
        return GenerationResult(png(width, height), width, height, 0.1, 200, {}, list(references))


@pytest.fixture
def reference_png(tmp_path):
    path = tmp_path / "character_reference.png"
    path.write_bytes(png(384, 384))
    return path


def test_plan_is_exactly_two_reference_guided_calls_with_the_approved_sizes():
    plan = build_plan()
    assert len(plan) == SHOT8_MAX_CALLS == 2
    assert all(step.use_character_reference for step in plan)
    assert [(s.width, s.height) for s in plan] == [(720, 1280), (1280, 720)]
    assert all(step.seed == SEED == 1008 for step in plan)


def test_prompt_asks_for_historical_equipment_and_forbids_fantasy_elements():
    for required in ("morion", "buff leather coat", "matchlock", "no gems", "no fantasy", "no modern items"):
        assert required in SHOT8_HISTORICAL_PROMPT.lower()
    assert "same face" in SHOT8_HISTORICAL_PROMPT


def test_run_uses_the_existing_reference_and_stops_at_two_calls(tmp_path, reference_png):
    client = FakeClient(failures=[TransientError(str(i)) for i in range(10)])
    summaries = run_experiment(
        client,
        out_dir=tmp_path / "out",
        runs_path=tmp_path / "runs.jsonl",
        daily_limit=10_000,
        max_retries=10,
        max_calls=SHOT8_MAX_CALLS,
        plan=build_plan(),
        reference_path=reference_png,
        sleep=lambda _s: None,
    )
    assert len(client.calls) == 2  # retries count toward the cap of two
    assert all(c["refs"] == ["character_reference.png"] for c in client.calls)
    assert summaries[-1]["status"] == "failure"


def test_successful_run_writes_two_images_and_metadata_with_reference_hash(tmp_path, reference_png):
    client = FakeClient()
    summaries = run_experiment(
        client,
        out_dir=tmp_path / "out",
        runs_path=tmp_path / "runs.jsonl",
        daily_limit=10_000,
        max_retries=3,
        max_calls=SHOT8_MAX_CALLS,
        plan=build_plan(),
        reference_path=reference_png,
        sleep=lambda _s: None,
    )
    assert [s["status"] for s in summaries] == ["success", "success"]
    meta = json.loads((tmp_path / "out" / "shot8_historical_landscape.json").read_text(encoding="utf-8"))
    assert meta["actual"] == {"width": 1280, "height": 720}
    assert meta["references"][0]["file"] == "character_reference.png"
    assert len(meta["references"][0]["sha256"]) == 64
