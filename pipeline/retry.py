"""Retry with exponential backoff, with an explicit split between transient and permanent errors.

Rules:
- TransientError (timeouts, 5xx, network blips): retried up to max_attempts with exponential backoff.
- RateLimitError (HTTP 429): a TransientError that can carry a retry-after delay. The wait is at least that long.
- PermanentError (bad request, refused content): never retried.
- QuotaExhaustedError: a PermanentError for this run. Retrying just burns time, so it is raised at once.

Any other exception is not caught here. Bugs should fail loudly.
"""

from __future__ import annotations

import logging
import time
from typing import Callable, TypeVar

log = logging.getLogger(__name__)

T = TypeVar("T")


class ProviderError(Exception):
    """Base class for errors raised by provider calls."""


class TransientError(ProviderError):
    """A failure that may succeed if the call is repeated."""


class RateLimitError(TransientError):
    """HTTP 429 or similar. `retry_after` is the provider's suggested wait, in seconds, if it gave one."""

    def __init__(self, message: str, retry_after: float | None = None):
        super().__init__(message)
        self.retry_after = retry_after


class PermanentError(ProviderError):
    """A failure that repeating the call will not fix (bad request, refused content, bad key)."""


class QuotaExhaustedError(PermanentError):
    """The free or paid quota is used up. Stop the stage and report it; do not retry."""


def backoff_delay(attempt: int, base_delay: float, max_delay: float) -> float:
    """Delay before retry number `attempt` (1-based): base * 2^(attempt-1), capped at max_delay."""
    return min(max_delay, base_delay * (2 ** (attempt - 1)))


def retry_call(
    fn: Callable[[], T],
    *,
    max_attempts: int = 3,
    base_delay: float = 2.0,
    max_delay: float = 60.0,
    sleep: Callable[[float], None] = time.sleep,
    on_retry: Callable[[int, float, Exception], None] | None = None,
) -> T:
    """Call `fn` until it succeeds, or raise once it is clearly not going to.

    `sleep` is injectable so tests run instantly. `on_retry` receives (attempt, delay, error)
    and is the hook for writing a failed attempt to runs.jsonl.
    """
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1")

    attempt = 0
    while True:
        attempt += 1
        try:
            return fn()
        except (PermanentError, QuotaExhaustedError):
            raise
        except TransientError as exc:
            if attempt >= max_attempts:
                raise TransientError(f"gave up after {attempt} attempts: {exc}") from exc

            delay = backoff_delay(attempt, base_delay, max_delay)
            if isinstance(exc, RateLimitError) and exc.retry_after is not None:
                delay = max(delay, min(exc.retry_after, max_delay))

            log.warning("transient failure on attempt %d, retrying in %.1fs: %s", attempt, delay, exc)
            if on_retry is not None:
                on_retry(attempt, delay, exc)
            sleep(delay)
