"""Configuration: local .env file plus environment variables.

Credentials are read from a `.env` file in the project root (git-ignored) or from real environment
variables. Real environment variables win over `.env`, so a shell export can override the file.

Secrets are never printed, logged, or written to runs.jsonl. Only provider modules read them.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ENV_FILE = ROOT / ".env"

# Workers AI free allocation per day, in neurons. Used as the default daily cap.
FREE_NEURONS_PER_DAY = 10_000


@dataclass(frozen=True)
class Settings:
    max_retries: int
    request_timeout_seconds: float
    daily_neuron_limit: int
    cloudflare_account_id: str | None
    cloudflare_api_token: str | None
    gemini_api_key: str | None = None

    def has_gemini_key(self) -> bool:
        return bool(self.gemini_api_key)

    def has_cloudflare_credentials(self) -> bool:
        return bool(self.cloudflare_account_id and self.cloudflare_api_token)

    def __repr__(self) -> str:
        # Never show the token, even in a debugger or traceback.
        token = "<set>" if self.cloudflare_api_token else "<unset>"
        return (
            f"Settings(max_retries={self.max_retries}, "
            f"request_timeout_seconds={self.request_timeout_seconds}, "
            f"daily_neuron_limit={self.daily_neuron_limit}, "
            f"cloudflare_account_id={'<set>' if self.cloudflare_account_id else '<unset>'}, "
            f"cloudflare_api_token={token}, "
            f"gemini_api_key={'<set>' if self.gemini_api_key else '<unset>'})"
        )


def parse_env_file(path: Path) -> dict[str, str]:
    """Parse KEY=VALUE lines. Ignores blank lines and # comments. Strips optional surrounding quotes."""
    values: dict[str, str] = {}
    if not path.exists():
        return values
    with path.open(encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
                value = value[1:-1]
            values[key.strip()] = value
    return values


def merged_environment(env_file: Path | None = DEFAULT_ENV_FILE, env: Mapping[str, str] | None = None) -> dict[str, str]:
    """`.env` values, overridden by real environment variables."""
    base = dict(parse_env_file(env_file)) if env_file is not None else {}
    base.update(os.environ if env is None else env)
    return base


def load_settings(env: Mapping[str, str] | None = None, env_file: Path | None = DEFAULT_ENV_FILE) -> Settings:
    values = merged_environment(env_file, env)

    max_retries = int(values.get("MAX_RETRIES", "3"))
    timeout = float(values.get("REQUEST_TIMEOUT_SECONDS", "120"))
    daily_limit = int(values.get("DAILY_NEURON_LIMIT", str(FREE_NEURONS_PER_DAY)))

    if max_retries < 1:
        raise ValueError("MAX_RETRIES must be at least 1")
    if timeout <= 0:
        raise ValueError("REQUEST_TIMEOUT_SECONDS must be positive")
    if daily_limit <= 0:
        raise ValueError("DAILY_NEURON_LIMIT must be positive")

    return Settings(
        max_retries=max_retries,
        request_timeout_seconds=timeout,
        daily_neuron_limit=daily_limit,
        cloudflare_account_id=values.get("CLOUDFLARE_ACCOUNT_ID") or None,
        cloudflare_api_token=values.get("CLOUDFLARE_API_TOKEN") or None,
        gemini_api_key=values.get("GEMINI_API_KEY") or None,
    )


def main() -> int:
    """Print which settings are present. Never prints a credential value."""
    import sys

    settings = load_settings(env_file=DEFAULT_ENV_FILE)
    source = "environment variables and .env" if DEFAULT_ENV_FILE.exists() else "environment variables (no .env file found)"
    print(f"Configuration source: {source}")
    print(f"  Cloudflare account ID: {'set' if settings.cloudflare_account_id else 'NOT SET'}")
    print(f"  Cloudflare API token:  {'set' if settings.cloudflare_api_token else 'NOT SET'}")
    print(f"  Gemini API key:        {'set' if settings.gemini_api_key else 'NOT SET'}")
    print(f"  Daily neuron limit:    {settings.daily_neuron_limit}")
    print(f"  Max retries:           {settings.max_retries}")
    print(f"  Request timeout (s):   {settings.request_timeout_seconds}")
    if not settings.has_cloudflare_credentials():
        print("Credentials are missing. See the README section 'Adding the Cloudflare credentials'.")
        return 1
    print("Credentials are present. Values are not displayed.")
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
