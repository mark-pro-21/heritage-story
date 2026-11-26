"""Retry behaviour: transient errors retried with backoff, permanent and quota errors not retried."""

import pytest

from pipeline.retry import (
    PermanentError,
    QuotaExhaustedError,
    RateLimitError,
    TransientError,
    backoff_delay,
    retry_call,
)


class Flaky:
    """Fails with the given exceptions in order, then returns 'ok'."""

    def __init__(self, failures):
        self.failures = list(failures)
        self.calls = 0

    def __call__(self):
        self.calls += 1
        if self.failures:
            raise self.failures.pop(0)
        return "ok"


def test_backoff_doubles_and_is_capped():
    assert backoff_delay(1, base_delay=2, max_delay=60) == 2
    assert backoff_delay(2, base_delay=2, max_delay=60) == 4
    assert backoff_delay(3, base_delay=2, max_delay=60) == 8
    assert backoff_delay(10, base_delay=2, max_delay=60) == 60


def test_transient_error_is_retried_until_success():
    sleeps = []
    fn = Flaky([TransientError("timeout"), TransientError("503")])
    result = retry_call(fn, max_attempts=3, base_delay=2, sleep=sleeps.append)
    assert result == "ok"
    assert fn.calls == 3
    assert sleeps == [2, 4]  # exponential backoff between attempts


def test_gives_up_after_max_attempts():
    sleeps = []
    fn = Flaky([TransientError("1"), TransientError("2"), TransientError("3")])
    with pytest.raises(TransientError, match="gave up after 3 attempts"):
        retry_call(fn, max_attempts=3, sleep=sleeps.append)
    assert fn.calls == 3
    assert len(sleeps) == 2  # no sleep after the final failure


def test_permanent_error_is_not_retried():
    sleeps = []
    fn = Flaky([PermanentError("bad request")])
    with pytest.raises(PermanentError):
        retry_call(fn, max_attempts=5, sleep=sleeps.append)
    assert fn.calls == 1
    assert sleeps == []


def test_quota_exhaustion_is_not_retried():
    sleeps = []
    fn = Flaky([QuotaExhaustedError("daily quota used up")])
    with pytest.raises(QuotaExhaustedError):
        retry_call(fn, max_attempts=5, sleep=sleeps.append)
    assert fn.calls == 1
    assert sleeps == []


def test_rate_limit_waits_at_least_retry_after():
    sleeps = []
    fn = Flaky([RateLimitError("429", retry_after=30)])
    retry_call(fn, max_attempts=2, base_delay=2, max_delay=60, sleep=sleeps.append)
    assert sleeps == [30]  # the provider's retry-after beats the 2-second backoff


def test_rate_limit_wait_is_still_capped_by_max_delay():
    sleeps = []
    fn = Flaky([RateLimitError("429", retry_after=3600)])
    retry_call(fn, max_attempts=2, max_delay=60, sleep=sleeps.append)
    assert sleeps == [60]


def test_unexpected_exceptions_propagate_without_retry():
    sleeps = []
    fn = Flaky([ValueError("a bug, not a provider failure")])
    with pytest.raises(ValueError):
        retry_call(fn, max_attempts=5, sleep=sleeps.append)
    assert fn.calls == 1


def test_on_retry_hook_sees_each_retry():
    seen = []
    fn = Flaky([TransientError("a"), TransientError("b")])
    retry_call(
        fn,
        max_attempts=3,
        base_delay=1,
        sleep=lambda _d: None,
        on_retry=lambda attempt, delay, exc: seen.append((attempt, delay, str(exc))),
    )
    assert seen == [(1, 1, "a"), (2, 2, "b")]


def test_max_attempts_must_be_positive():
    with pytest.raises(ValueError):
        retry_call(lambda: "ok", max_attempts=0)
