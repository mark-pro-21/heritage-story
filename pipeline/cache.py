"""Input hashing and cache freshness checks.

Each generated output gets a sidecar file `<output>.meta.json` holding the hash of the inputs that
produced it. An output is fresh only if the output file exists and its sidecar hash matches the
hash of the current inputs. Anything else means regenerate.

Hashes are computed over canonical JSON (sorted keys, UTF-8, no ASCII escaping), so Amharic text
hashes the same on every machine.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def stable_hash(payload: Any) -> str:
    """SHA-256 of the canonical JSON form of `payload`."""
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def meta_path(output: Path) -> Path:
    return output.with_name(output.name + ".meta.json")


def read_meta(output: Path) -> dict | None:
    path = meta_path(output)
    if not path.exists():
        return None
    try:
        with path.open(encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        # A corrupt sidecar means the cache cannot be trusted. Treat it as missing.
        return None


def is_fresh(output: Path, input_hash: str) -> bool:
    """True only if the output exists and was produced from exactly these inputs."""
    if not output.exists() or output.stat().st_size == 0:
        return False
    meta = read_meta(output)
    return meta is not None and meta.get("input_hash") == input_hash


def write_meta(output: Path, input_hash: str, extra: dict | None = None) -> None:
    """Record which inputs produced `output`. Call only after the output file is fully written."""
    record = {"input_hash": input_hash, **(extra or {})}
    with meta_path(output).open("w", encoding="utf-8") as fh:
        json.dump(record, fh, ensure_ascii=False, indent=2)
