"""Daily usage guard. Stops generation before the configured neuron limit would be exceeded.

The ledger is runs.jsonl itself: every model call that has a `neurons_estimate` field counts toward
today's total (UTC day, matching Cloudflare's reset time). Failed calls count too, because they can
still be billed. The check happens BEFORE each call, using the estimate for that call's actual
dimensions and reference inputs.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

from pipeline.logging_config import RUNS_PATH
from pipeline.retry import QuotaExhaustedError


class BudgetExceeded(QuotaExhaustedError):
    """Raised before a call that would push today's usage over the configured limit."""


def spent_neurons_on(day: date, runs_path: Path = RUNS_PATH) -> float:
    if not runs_path.exists():
        return 0.0
    total = 0.0
    with runs_path.open(encoding="utf-8") as fh:
        for raw in fh:
            raw = raw.strip()
            if not raw:
                continue
            try:
                record = json.loads(raw)
            except json.JSONDecodeError:
                continue  # a corrupt line must not block the budget forever; it is reported elsewhere
            value = record.get("neurons_estimate")
            stamp = record.get("timestamp")
            if value is None or not stamp:
                continue
            try:
                when = datetime.fromisoformat(stamp).astimezone(timezone.utc).date()
            except ValueError:
                continue
            if when == day:
                total += float(value)
    return total


def check_budget(
    estimated_neurons: float,
    limit: int,
    runs_path: Path = RUNS_PATH,
    today: date | None = None,
) -> float:
    """Return remaining neurons after this call. Raise BudgetExceeded if the call would cross the limit."""
    day = today or datetime.now(timezone.utc).date()
    spent = spent_neurons_on(day, runs_path)
    if spent + estimated_neurons > limit:
        raise BudgetExceeded(
            f"daily neuron limit {limit} would be exceeded: spent {spent:.2f}, "
            f"this call estimated {estimated_neurons:.2f}. Stop, or raise DAILY_NEURON_LIMIT on purpose."
        )
    return limit - spent - estimated_neurons
