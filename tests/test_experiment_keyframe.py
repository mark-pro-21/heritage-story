"""Keyframe experiment runner, tested with a fake client. No network, no credentials."""

import base64
import io
import json

from PIL import Image

from pipeline.experiment_keyframe import build_plan, run_experiment
from pipeline.providers.image_provider import GenerationResult
from pipeline.retry import TransientError


def png_bytes(width, height):
    buf = io.BytesIO()
    Image.new("RGB", (width, height), (10, 20, 30)).save(buf, format="PNG")
    return buf.getvalue()


class FakeClient:
    """Returns an image of the requested size, unless told to fail or to return the wrong size."""

    def __init__(self, failures=None, wrong_size_for=()):
        self.failures = list(failures or [])
        self.wrong_size_for = set(wrong_size_for)
        self.calls = []

    def generate(self, prompt, width, height, seed=None, guidance=None, references=()):
        self.calls.append({"width": width, "height": height, "refs": [r.path.name for r in references]})
        if self.failures:
            raise self.failures.pop(0)
        out_w, out_h = (width, height)
        if width in self.wrong_size_for:
            out_w, out_h = width + 8, height
        return GenerationResult(
            image_bytes=png_bytes(out_w, out_h),
            width=out_w,
            height=out_h,
            latency_s=0.25,
            status_code=200,
            request_fields={"width": str(width), "height": str(height)},
            references=list(references),
        )


def run(tmp_path, client, daily_limit=10_000, max_retries=3, max_calls=4):
    runs = tmp_path / "runs.jsonl"
    out = tmp_path / "out"
    summaries = run_experiment(
        client,
        character_prompt="Cristovao da Gama, Portuguese officer, mid-to-late twenties, short beard.",
        shot_prompt="Cristovao da Gama commands his troops from the front in Portuguese armour.",
        out_dir=out,
        runs_path=runs,
        daily_limit=daily_limit,
        max_retries=max_retries,
        max_calls=max_calls,
        sleep=lambda _s: None,
    )
    records = [json.loads(line) for line in runs.read_text(encoding="utf-8").splitlines()] if runs.exists() else []
    return summaries, records, out


def test_plan_covers_portrait_and_landscape_and_two_reference_steps():
    plan = build_plan("char", "shot")
    assert [s.name for s in plan] == [
        "character_reference", "text_only_portrait", "reference_portrait", "reference_landscape",
    ]
    assert (plan[1].width, plan[1].height) == (720, 1280)  # portrait
    assert (plan[3].width, plan[3].height) == (1280, 720)  # landscape
    assert plan[0].width < 512 and plan[0].height < 512  # the reference must be a valid reference input


def test_full_experiment_runs_four_steps_and_logs_each_success(tmp_path):
    client = FakeClient()
    summaries, records, out = run(tmp_path, client)

    assert [s["status"] for s in summaries] == ["success"] * 4
    assert [c["refs"] for c in client.calls] == [[], [], ["character_reference.png"], ["character_reference.png"]]

    successes = [r for r in records if r["status"] == "success"]
    assert len(successes) == 4
    for rec in successes:
        assert rec["provider"] == "cloudflare-workers-ai"
        assert rec["model"] == "@cf/black-forest-labs/flux-2-klein-4b"
        assert rec["output_path"].endswith(".png")
        assert rec["neurons_estimate"] > 0
        assert rec["cost_usd_estimate"] > 0


def test_each_step_saves_image_and_metadata_with_actual_dimensions(tmp_path):
    _, _, out = run(tmp_path, FakeClient())
    meta = json.loads((out / "text_only_portrait.json").read_text(encoding="utf-8"))
    assert meta["requested"] == {"width": 720, "height": 1280, "seed": 1008}
    assert meta["actual"] == {"width": 720, "height": 1280}
    assert meta["dimensions_match"] is True
    assert (out / "text_only_portrait.png").exists()
    assert len(meta["output_sha256"]) == 64


def test_reference_guided_metadata_records_the_reference_hash(tmp_path):
    _, _, out = run(tmp_path, FakeClient())
    meta = json.loads((out / "reference_landscape.json").read_text(encoding="utf-8"))
    assert meta["references"][0]["file"] == "character_reference.png"
    assert len(meta["references"][0]["sha256"]) == 64
    assert meta["actual"] == {"width": 1280, "height": 720}


def test_wrong_output_size_is_flagged_not_hidden(tmp_path):
    _, _, out = run(tmp_path, FakeClient(wrong_size_for={720}))
    meta = json.loads((out / "text_only_portrait.json").read_text(encoding="utf-8"))
    assert meta["dimensions_match"] is False
    assert meta["actual"]["width"] == 728


def test_transient_failure_is_retried_and_both_attempts_are_logged(tmp_path):
    client = FakeClient(failures=[TransientError("503")])
    # One retry consumes a call slot, so the cap must allow five sent calls for this test.
    summaries, records, _ = run(tmp_path, client, max_retries=3, max_calls=5)

    assert [s["status"] for s in summaries] == ["success"] * 4
    first_step = [r for r in records if r["step"] == "character_reference"]
    assert [r["status"] for r in first_step] == ["failure", "success"]
    assert "TransientError" in first_step[0]["error"]


def test_budget_stops_the_experiment_before_the_call(tmp_path):
    # Limit of 50 neurons: the 384x384 reference (26.05) fits, the 720x1280 portrait (156.3) does not.
    client = FakeClient()
    summaries, records, _ = run(tmp_path, client, daily_limit=50)

    assert summaries[-1]["status"] == "blocked"
    assert [c["width"] for c in client.calls] == [384]  # the blocked call was never sent
    assert any(r["status"] == "blocked" for r in records)


def test_persistent_failure_stops_after_max_attempts(tmp_path):
    client = FakeClient(failures=[TransientError("1"), TransientError("2"), TransientError("3")])
    summaries, records, _ = run(tmp_path, client, max_retries=3)

    assert summaries[-1]["status"] == "failure"
    assert len(summaries) == 1  # the run stops at the first failed step
    assert [r["status"] for r in records] == ["failure", "failure", "failure"]


def test_total_sent_calls_never_exceed_the_four_call_cap(tmp_path):
    # Every call fails transiently. Retries must not push the run past four calls.
    client = FakeClient(failures=[TransientError(str(i)) for i in range(20)])
    summaries, _, _ = run(tmp_path, client, max_retries=10)
    assert len(client.calls) == 4
    assert summaries[-1]["status"] == "failure"


def test_full_run_through_real_client_never_writes_the_token(tmp_path):
    # End-to-end with the real provider client and a fake HTTP session: the token must not appear
    # in runs.jsonl or in any artifact, and every attempt must be logged.
    from pipeline.providers.image_provider import FluxKleinClient

    token = "SECRET-TOKEN-DO-NOT-LOG-9f3a"

    class SessionReturningImages:
        def post(self, url, headers, files, timeout):
            width, height = int(files["width"][1]), int(files["height"][1])
            encoded = base64.b64encode(png_bytes(width, height)).decode("ascii")

            class R:
                status_code = 200
                headers = {}
                text = ""

                def json(self_inner):
                    return {"image": encoded}

            return R()

    client = FluxKleinClient("acct-test", token, session=SessionReturningImages())
    summaries, records, out = run(tmp_path, client)

    assert [s["status"] for s in summaries] == ["success"] * 4
    runs_text = (tmp_path / "runs.jsonl").read_text(encoding="utf-8")
    assert token not in runs_text
    assert "Bearer" not in runs_text
    for path in out.rglob("*"):
        if path.is_file():
            assert token.encode() not in path.read_bytes()
    assert len(records) == 4  # one success record per call, nothing missing
