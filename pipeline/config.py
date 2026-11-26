"""Configuration read from environment variables.

Set variables in your shell, or copy .env.example to .env and load it with your shell tooling.
No .env loader is added yet: that would be an extra dependency for little gain at this stage.
Provider keys are read only by provider modules, and never written to logs or runs.jsonl.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True)
class Settings:
    max_retries: int
    request_timeout_seconds: float


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    env = os.environ if env is None else env
    max_retries = int(env.get("MAX_RETRIES", "3"))
    timeout = float(env.get("REQUEST_TIMEOUT_SECONDS", "120"))
    if max_retries < 1:
        raise ValueError("MAX_RETRIES must be at least 1")
    if timeout <= 0:
        raise ValueError("REQUEST_TIMEOUT_SECONDS must be positive")
    return Settings(max_retries=max_retries, request_timeout_seconds=timeout)
