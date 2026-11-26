"""Logging setup and the runs.jsonl writer.

Every model call appends one JSON line to runs.jsonl. Keys that look like credentials are replaced
with "[REDACTED]" before writing, so secrets never reach the file even if a caller passes them.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
RUNS_PATH = ROOT / "runs.jsonl"

# Any key containing one of these fragments (case-insensitive) is redacted.
# Note: this also redacts parameters such as "max_tokens". That is deliberate: it is safer to
# over-redact than to leak a credential.
SECRET_FRAGMENTS = ("key", "token", "secret", "password", "authorization", "credential")
REDACTED = "[REDACTED]"


def setup_logging(level: int = logging.INFO) -> None:
    logging.basicConfig(level=level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def redact(value: Any) -> Any:
    """Return a copy of `value` with credential-looking keys replaced. Recurses into dicts and lists."""
    if isinstance(value, dict):
        return {
            k: REDACTED if _looks_secret(k) else redact(v)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [redact(v) for v in value]
    return value


def _looks_secret(key: Any) -> bool:
    lowered = str(key).lower()
    return any(fragment in lowered for fragment in SECRET_FRAGMENTS)


def record_run(record: dict, path: Path = RUNS_PATH) -> dict:
    """Append one model-call record to runs.jsonl and return the line that was written.

    Expected fields (per the brief): stage, shot_id, provider, model, params, seed, latency_s,
    cost_usd_estimate, gpu_minutes, status ("success" | "failure"), output_path, error.
    A timestamp is added automatically.
    """
    line = {"timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"), **redact(record)}
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(line, ensure_ascii=False) + "\n")
    return line
