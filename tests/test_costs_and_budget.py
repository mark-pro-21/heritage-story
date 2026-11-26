"""Cost estimates from the published per-tile rates, and the daily neuron guard."""

import json
from datetime import date, datetime, timezone

import pytest

from pipeline.budget import BudgetExceeded, check_budget, spent_neurons_on
from pipeline.costs import OUTPUT_TILE_NEURONS, USD_PER_NEURON, estimate_generation, tiles_for
from pipeline.retry import QuotaExhaustedError


def test_tile_counts_use_512_pixel_tiles():
    assert tiles_for(384, 384) == 1
    assert tiles_for(720, 1280) == 6  # ceil(720/512)=2, ceil(1280/512)=3
    assert tiles_for(1280, 720) == 6
    assert tiles_for(1024, 1024) == 4


def test_output_only_estimate_matches_published_rate():
    est = estimate_generation(1024, 1024)
    assert est.output_tiles == 4
    assert est.input_tiles == 0
    assert est.neurons == pytest.approx(4 * OUTPUT_TILE_NEURONS)
    assert est.usd == pytest.approx(est.neurons * USD_PER_NEURON)


def test_reference_inputs_are_added_per_input_tile():
    est = estimate_generation(720, 1280, [(384, 384)])
    assert est.output_tiles == 6
    assert est.input_tiles == 1
    assert est.neurons == pytest.approx(6 * 26.05 + 1 * 5.37)


def test_estimate_serialises_with_its_tiling_assumption():
    data = estimate_generation(720, 1280).as_dict()
    assert data["neurons_estimate"] == pytest.approx(156.3, abs=0.01)
    assert "assumed" in data["tiling_rule"]  # the rounding rule is an assumption, not a fact


def _write_runs(path, records):
    with path.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec) + "\n")


def test_spent_counts_only_the_given_utc_day(tmp_path):
    runs = tmp_path / "runs.jsonl"
    _write_runs(runs, [
        {"timestamp": "2026-11-26T10:00:00+00:00", "neurons_estimate": 100},
        {"timestamp": "2026-11-26T23:59:00+00:00", "neurons_estimate": 50},
        {"timestamp": "2026-11-25T23:59:00+00:00", "neurons_estimate": 999},  # previous day
        {"timestamp": "2026-11-26T12:00:00+00:00", "status": "blocked"},  # no estimate: not counted
    ])
    assert spent_neurons_on(date(2026, 11, 26), runs) == pytest.approx(150)


def test_corrupt_lines_do_not_block_the_budget(tmp_path):
    runs = tmp_path / "runs.jsonl"
    runs.write_text(
        '{"timestamp": "2026-11-26T10:00:00+00:00", "neurons_estimate": 10}\n'
        "{not json\n",
        encoding="utf-8",
    )
    assert spent_neurons_on(date(2026, 11, 26), runs) == pytest.approx(10)


def test_call_within_limit_is_allowed_and_reports_remaining(tmp_path):
    runs = tmp_path / "runs.jsonl"
    _write_runs(runs, [{"timestamp": "2026-11-26T10:00:00+00:00", "neurons_estimate": 100}])
    remaining = check_budget(50, limit=1000, runs_path=runs, today=date(2026, 11, 26))
    assert remaining == pytest.approx(850)


def test_call_that_would_exceed_limit_is_refused(tmp_path):
    runs = tmp_path / "runs.jsonl"
    _write_runs(runs, [{"timestamp": "2026-11-26T10:00:00+00:00", "neurons_estimate": 990}])
    with pytest.raises(BudgetExceeded, match="would be exceeded"):
        check_budget(20, limit=1000, runs_path=runs, today=date(2026, 11, 26))


def test_budget_refusal_is_a_permanent_quota_error_so_it_is_not_retried():
    # Retry logic must not spin on a budget stop; BudgetExceeded is a QuotaExhaustedError.
    assert issubclass(BudgetExceeded, QuotaExhaustedError)


def test_missing_ledger_means_nothing_spent(tmp_path):
    assert spent_neurons_on(date(2026, 11, 26), tmp_path / "absent.jsonl") == 0.0


def test_budget_uses_utc_day_of_now_when_not_given(tmp_path):
    runs = tmp_path / "runs.jsonl"
    today = datetime.now(timezone.utc).isoformat(timespec="seconds")
    _write_runs(runs, [{"timestamp": today, "neurons_estimate": 5}])
    assert check_budget(1, limit=100, runs_path=runs) == pytest.approx(94)
