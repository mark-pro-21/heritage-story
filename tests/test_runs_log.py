"""runs.jsonl: one JSON line per model call, with credential-looking keys redacted."""

import json

from pipeline.logging_config import REDACTED, record_run, redact


def test_record_run_appends_one_utf8_line(tmp_path):
    log = tmp_path / "runs.jsonl"
    record_run({"stage": "narration", "shot_id": "scene_05", "narration": "ተማርኮ"}, path=log)
    record_run({"stage": "keyframes", "shot_id": "shot_01", "status": "success"}, path=log)

    lines = log.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    first = json.loads(lines[0])
    assert first["stage"] == "narration"
    assert first["narration"] == "ተማርኮ"  # Amharic survives the round trip
    assert "timestamp" in first


def test_api_key_is_never_written(tmp_path):
    log = tmp_path / "runs.jsonl"
    record_run(
        {"provider": "gemini", "api_key": "SECRET-123", "headers": {"Authorization": "Bearer SECRET-456"}},
        path=log,
    )
    text = log.read_text(encoding="utf-8")
    assert "SECRET-123" not in text
    assert "SECRET-456" not in text
    entry = json.loads(text)
    assert entry["api_key"] == REDACTED
    assert entry["headers"]["Authorization"] == REDACTED


def test_redaction_recurses_into_lists():
    data = {"calls": [{"token": "abc"}, {"model": "gemini-flash", "seed": 7}]}
    result = redact(data)
    assert result["calls"][0]["token"] == REDACTED
    assert result["calls"][1] == {"model": "gemini-flash", "seed": 7}


def test_redaction_does_not_mutate_the_input():
    data = {"api_key": "SECRET"}
    redact(data)
    assert data == {"api_key": "SECRET"}


def test_non_secret_fields_pass_through_unchanged():
    record = {"stage": "shots", "seed": 1005, "latency_s": 12.5, "cost_usd_estimate": 0.0}
    assert redact(record) == record
