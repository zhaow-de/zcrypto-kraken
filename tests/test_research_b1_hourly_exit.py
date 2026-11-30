"""`zcrypto research eval` over B1's hourly channel exits, `b1-hourly-channel-exits` and its preflight, a closed trial's
subjects, retired whole.

Its tests reach `cli/data/__init__.py`, `cli/ohlc/dataset.py`, `cli/registry/__init__.py`, `cli/registry/record.py`,
`cli/research/command.py` and `tests/rolling_fixtures.py` through the research fixtures modules; each is named here so
`infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import json
import statistics
from datetime import UTC, datetime, timedelta
from pathlib import Path

import polars as pl
import pytest

from cli.__main__ import app
from cli.alpha import a2_book_returns
from cli.alpha.a1 import _asset_returns, _inverse_vol_weights
from cli.alpha.a2 import _asset_directions_a2
from cli.alpha.b1 import book_turnover
from cli.alpha.b1_exit import (
    a2_slot_positions,
    asset_directions_hourly_exit,
    exit_events_per_year,
    hourly_closes_differ_per_year,
    interior_closes_by_asset,
    intra_turnover,
    net_of_cost_hourly,
    price_paths,
)
from cli.alpha.b2 import net_of_cost
from cli.portfolio.crossfreq_system import _ffill_btc
from cli.portfolio.record44_legs import benchmark_4h_net_of_cost, calendar_year_slices
from cli.registry.observed import ObservedReader
from cli.research import subjects
from cli.validation import ValidationError, max_drawdown, sharpe
from cli.validation.dsr import expected_max_sharpe
from tests.research_b2_fixtures import _ARM_A_BAR_FLAGS, _B1_BARS, _B1_START, _B2_ASSETS, _recording
from tests.research_family_fixtures import (
    _B1_EXIT_ENGAGEMENT,
    _B1_EXIT_METRIC_KEYS,
    _B1_EXIT_PREFLIGHT_KEYS,
    _B1_HOURLY_RV_ANCHORS,
    _B1_HOURLY_RV_ARMS,
    _B1_HOURLY_RV_CELLS,
    _arm_a_flat,
    _b1_hourly_exit_dataset,
    _b1_hourly_rv_bar_sentinels,
)
from tests.research_fixtures import _anchor, _as_trial, _block_and_metrics, _kept, _rolling_set, runner
from tests.test_trial_registry_provenance import _trials

pytestmark = pytest.mark.retired


_B1_EXIT_SPEC = "docs/specs/00135-b1-hourly-channel-exits-design.md"
_B1_EXIT_NO_VERDICT = (
    "instrument finding: arm A fails the bar, or arm B's directions equal arm A's at every hourly close; no verdict, the "
    "trial unspent"
)


@pytest.mark.retired
def test_the_b1_hourly_exit_subjects_declare_both_grids_the_specs_keys_and_seeds_and_the_trial_alone_a_rule_and_a_count():
    trial, preflight = subjects.SUBJECTS["b1-hourly-channel-exits"], subjects.SUBJECTS["b1-hourly-channel-exits-preflight"]
    assert (len(_B1_EXIT_METRIC_KEYS), len(_B1_EXIT_PREFLIGHT_KEYS)) == (46, 25)
    assert (trial.name, trial.intervals, trial.assets, trial.spec, trial.seeds) == (
        "b1-hourly-channel-exits",
        (240, 60),
        _B2_ASSETS,
        _B1_EXIT_SPEC,
        (42, 7, 1234),
    )
    assert trial.build is subjects._build_b1_hourly_exit and trial.metric_keys == _B1_EXIT_METRIC_KEYS
    assert (trial.verdict, trial.no_verdict, trial.incumbent) == (subjects._b1_hourly_exit_verdict, _B1_EXIT_NO_VERDICT, None)
    assert (trial.family, trial.n_trials) == ("B1", 5)
    assert (preflight.name, preflight.intervals, preflight.assets, preflight.spec, preflight.seeds) == (
        "b1-hourly-channel-exits-preflight",
        (240, 60),
        _B2_ASSETS,
        _B1_EXIT_SPEC,
        (42,),
    )
    assert preflight.build is subjects._build_b1_hourly_exit_preflight
    assert preflight.metric_keys == _B1_EXIT_PREFLIGHT_KEYS
    assert (preflight.verdict, preflight.no_verdict, preflight.incumbent, preflight.family, preflight.n_trials) == (None,) * 5


@pytest.mark.retired
def test_the_b1_hourly_exit_dispersion_reads_records_45_46_48_and_49s_registered_sharpes_and_deflates_at_five_trials():
    assert (
        subjects._B1_EXIT_RECORDED_PER_PERIOD_SHARPES
        == (0.02374, 0.02959, 0.030191886721210086, 0.03028127927651177)
        == tuple(_trials()[n]["metrics"]["per_period_sharpe_4h"] for n in (45, 46, 48, 49))
    )
    assert expected_max_sharpe(subjects._B1_EXIT_N_TRIALS, 1.0) == 1.192594001014789


# Adopting on every key the rule reads, while trading more than arm A, which it does not read; each row moves the keys it names.
_B1_EXIT_ADOPTING = {
    "arm_a_passes": 1,
    "hourly_closes_directions_differ": 9,
    "passes": 1,
    "spa_p_decisive_b102_s42": 0.01,
    "head_to_head_mean_outperf_full": 0.001,
    "head_to_head_spa_p_full": 0.01,
    "max_drawdown_reduction_pct": 5.0,
    "turnover_a": 140.0,
    "turnover_b": 150.0,
}


@pytest.mark.retired
@pytest.mark.parametrize(
    ("change", "verdict"),
    [
        pytest.param({}, "adopt", id="row-1-passes-outperforms-significantly-at-both-blocks-and-draws-down-less"),
        pytest.param({"spa_p_decisive_b102_s42": 0.2}, "park", id="row-2-the-block-102-spa-fails"),
        pytest.param({"head_to_head_spa_p_full": 0.2}, "park", id="row-3-outperforms-insignificantly-and-draws-down-less"),
        pytest.param({"head_to_head_mean_outperf_full": -0.001}, "reject", id="row-4-underperforms"),
        pytest.param({"max_drawdown_reduction_pct": -5.0}, "reject", id="row-4-draws-down-more"),
        pytest.param({"passes": 0}, "reject", id="row-5-arm-b-fails-its-bar"),
        pytest.param({"max_drawdown_reduction_pct": 1e-6}, "reject", id="reduction-at-exactly-1e-6"),
        pytest.param({"max_drawdown_reduction_pct": 2e-6}, "adopt", id="reduction-past-1e-6"),
        pytest.param({"head_to_head_mean_outperf_full": 0.0}, "reject", id="mean-at-exactly-0"),
        pytest.param({"head_to_head_spa_p_full": 0.05}, "park", id="p-at-exactly-0.05"),
        pytest.param({"head_to_head_spa_p_full": 0.0499, "spa_p_decisive_b102_s42": 0.0499}, "adopt", id="both-p-at-0.0499"),
        pytest.param(
            {"head_to_head_spa_p_full": 0.0499, "spa_p_decisive_b102_s42": 0.05}, "park", id="block-102-p-at-exactly-0.05"
        ),
        pytest.param(
            {"head_to_head_mean_outperf_full": -0.001, "head_to_head_mean_outperf_2016": 0.001},
            "reject",
            id="outperforms-from-2016-alone",
        ),
        pytest.param({"arm_a_passes": 0}, None, id="arm-a-fails-its-bar"),
        pytest.param({"hourly_closes_directions_differ": 0}, None, id="the-directions-never-differ"),
        pytest.param({"arm_a_passes": 0, "passes": 0}, None, id="arm-a-read-before-passes"),
        pytest.param({"hourly_closes_directions_differ": 0, "passes": 0}, None, id="the-directions-read-before-passes"),
    ],
)
def test_the_b1_hourly_exit_rule_maps_its_metrics_to_a_verdict_or_a_stop(change, verdict):
    assert subjects._b1_hourly_exit_verdict({**_B1_EXIT_ADOPTING, **change}) == verdict


@pytest.mark.retired
@pytest.mark.parametrize(
    ("arm_b_passes", "arm_a_passes"),
    [pytest.param(True, False, id="arm-a-fails-so-the-rule-stops"), pytest.param(False, 7, id="arm-b-fails-so-the-rule-rejects")],
)
def test_the_b1_hourly_exit_subject_registers_each_metric_from_its_own_call(tmp_path, monkeypatch, arm_b_passes, arm_a_passes):
    root = _b1_hourly_exit_dataset(tmp_path)
    registry, ledger = tmp_path / "registry.jsonl", tmp_path / "ledger.jsonl"
    _anchor(monkeypatch, root, registry)
    h4_ts, h4_prices, hourly = subjects._b1_hourly_rv_reads(
        ObservedReader(root), "ohlc-test", None, None, False, subject="b1-hourly-channel-exits"
    )
    n = len(h4_ts) - 1
    k16 = next(k for k in range(n) if h4_ts[k] >= datetime(2016, 1, 1, tzinfo=UTC))
    fed = _ffill_btc(h4_prices)
    interior = interior_closes_by_asset(fed, h4_prices, h4_ts, hourly)
    weights_a = _inverse_vol_weights(fed, lookback=180)
    union_idx = list(range(len(h4_ts)))
    asset_ts = {a: [k for k, p in enumerate(fed[a]) if p is not None] for a in _B2_ASSETS}
    books = [a2_book_returns(fed, config=config) for config in _B1_HOURLY_RV_ARMS]
    directions_a = [_asset_directions_a2(fed, union_idx, asset_ts, config=config) for config in _B1_HOURLY_RV_ARMS]
    exits = [asset_directions_hourly_exit(fed, union_idx, asset_ts, interior, config=config) for config in _B1_HOURLY_RV_ARMS]
    directions_b = [directions for directions, _ in exits]
    arms_b = [a2_slot_positions(weights_a, d, book["vol_target_positions"]) for d, book in zip(directions_b, books)]
    arm_a = {a: [statistics.mean(book["asset_positions"][a][k] for book in books) for k in range(n)] for a in _B2_ASSETS}
    arm_b = {a: [tuple(statistics.mean(arm[a][k][i] for arm in arms_b) for i in range(4)) for k in range(n)] for a in _B2_ASSETS}
    returns, paths = {a: _asset_returns(fed[a]) for a in _B2_ASSETS}, price_paths(fed, interior)
    net_a, net_a_x15 = (net_of_cost(arm_a, returns, cost_per_side=cost) for cost in (0.006, 1.5 * 0.006))
    net_b, net_b_x15 = (net_of_cost_hourly(arm_b, paths, cost_per_side=cost) for cost in (0.006, 1.5 * 0.006))
    bench = benchmark_4h_net_of_cost(h4_prices, cost_per_side=0.006)

    assert fed["BTC"] != h4_prices["BTC"]
    assert net_b != net_a and net_b[k16:] != net_a[k16:]
    pairs = [(a, b) for da, db in zip(directions_a, directions_b) for s in _B2_ASSETS for a, b in zip(da[s], db[s])]
    assert all((a is None) == (b is None) for a, b in pairs)
    assert all(max(b) <= a for a, b in pairs if a is not None) and any(min(b) < a for a, b in pairs if a is not None)
    assert all(max(arm_b[a][k]) <= arm_a[a][k] for a in _B2_ASSETS for k in range(n))

    def kill_bar(arguments, result):
        book = arguments["book_net_returns"]
        cell = "A" if book == net_a else "B" if book == net_b else None
        if cell is None:
            return result
        return result | _b1_hourly_rv_bar_sentinels(cell, passes=arm_a_passes if cell == "A" else arm_b_passes)

    spa_sentinels = {cell: 0.51 + i / 100 for i, cell in enumerate(_B1_HOURLY_RV_CELLS)}

    def spa(arguments, result):
        p = spa_sentinels.get((arguments["mean_block"], arguments["seed"]))
        return result if p is None else result | {"p_value": p}

    def head_to_head(arguments, result):
        p = {n: 0.41, n - k16: 0.42}.get(len(arguments["book_net_of_cost"]))
        return result if p is None else result | {"spa_p_value": p}

    kill_calls = _recording(monkeypatch, "a1_kill_bar", kill_bar)
    spa_calls = _recording(monkeypatch, "reality_check_pvalue", spa)
    verdict_calls = _recording(monkeypatch, "net_of_cost_verdict", head_to_head)
    hourly_calls = _recording(monkeypatch, "net_of_cost_hourly", lambda arguments, result: result)
    result = runner.invoke(
        app,
        ["research", "eval", "--subject", "b1-hourly-channel-exits", "--dataset", "ohlc-test", "--register", "--registry"]
        + [str(registry), "--ledger", str(ledger), "--iteration", "iter-179", "--family", "B1", "--n-trials", "5"]
        + ["--variant", "B1-hourly-exit-a2eq-v1"],
    )

    assert result.exit_code == 0, result.output
    if arm_a_passes:
        (record,) = [json.loads(line) for line in registry.read_text().splitlines()]
        assert set(record["metrics"]) == _B1_EXIT_METRIC_KEYS
        assert set(record["datasets"]["ohlc-test"]["files"]) == {f"{a}/EUR/{i}.parquet" for a in _B2_ASSETS for i in (240, 60)}
        assert record["n_trials_in_family"] == 5
        assert record["verdict"] == "reject"
        assert not ledger.exists()
        stored = record["metrics"]
    else:
        assert f"no verdict — {_B1_EXIT_NO_VERDICT}: recorded reading 1; no trial spent" in result.output
        assert not registry.exists()
        (reading,) = _kept(ledger)
        assert reading["outcome"] == _B1_EXIT_NO_VERDICT
        assert reading["metrics"] == _block_and_metrics(result.output)["metrics"]
        stored = reading["metrics"]

    var_b = statistics.variance([0.02374, 0.02959, 0.030191886721210086, 0.03028127927651177, sharpe(net_b)])
    var_a = statistics.variance([0.02374, 0.02959, 0.030191886721210086, 0.03028127927651177, sharpe(net_a)])
    bar = {
        "benchmark_net_returns": bench,
        "n_trials": 5,
        "mean_block": 30,
        "seed": 42,
        "benchmark_slices": calendar_year_slices(bench, h4_ts),
        "decisive_start": 1380,
        "n_resamples": 2000,
    }
    assert len(kill_calls) == 2
    assert {"A" if arguments["book_net_returns"] == net_a else "B": arguments for arguments, _ in kill_calls} == {
        "B": bar
        | {
            "book_net_returns": net_b,
            "var_trials": var_b,
            "cost_stressed_returns": net_b_x15,
            "regime_slices": calendar_year_slices(net_b, h4_ts),
        },
        "A": bar
        | {
            "book_net_returns": net_a,
            "var_trials": var_a,
            "cost_stressed_returns": net_a_x15,
            "regime_slices": calendar_year_slices(net_a, h4_ts),
        },
    }
    assert [arguments["cost_per_side"] for arguments, _ in hourly_calls] == [0.006, 1.5 * 0.006]
    decisive = [[net_b[k] - bench[k]] for k in range(1380, n)]
    assert sorted(
        (arguments for arguments, _ in spa_calls), key=lambda arguments: (arguments["mean_block"], arguments["seed"])
    ) == [
        {"perf_matrix": decisive, "mean_block": block, "n_resamples": 2000, "seed": seed}
        for block, seed in sorted(_B1_HOURLY_RV_CELLS[1:])
    ]
    head_to_head_call = {"mean_block": 30, "seed": 42, "n_resamples": 2000}
    assert [arguments for arguments, _ in verdict_calls] == [
        {"book_net_of_cost": net_b, "benchmark_net_of_cost": net_a} | head_to_head_call,
        {"book_net_of_cost": net_b[k16:], "benchmark_net_of_cost": net_a[k16:]} | head_to_head_call,
    ]
    full, from_2016 = (outcome for _, outcome in verdict_calls)
    assert full["mean_outperformance"] != from_2016["mean_outperformance"]

    bars = {"A" if arguments["book_net_returns"] == net_a else "B": outcome for arguments, outcome in kill_calls}
    grid = {(arguments["mean_block"], arguments["seed"]): outcome["p_value"] for arguments, outcome in spa_calls}
    turnover_a = book_turnover(arm_a)
    turnover_b = book_turnover({a: [p for slots in arm_b[a] for p in slots] for a in _B2_ASSETS})
    expected = {
        "ann_sharpe_noc": sharpe(net_b, periods_per_year=2190),
        "ann_sharpe_noc_decisive": sharpe(net_b[1380:], periods_per_year=2190),
        "per_period_sharpe_4h": sharpe(net_b),
        "arm_a_ann_sharpe_noc": sharpe(net_a, periods_per_year=2190),
        "arm_a_ann_sharpe_noc_decisive": sharpe(net_a[1380:], periods_per_year=2190),
        "benchmark_ann_sharpe_noc": sharpe(bench, periods_per_year=2190),
        "benchmark_ann_sharpe_noc_decisive": sharpe(bench[1380:], periods_per_year=2190),
        "var_trials": var_b,
        "dsr_corrected": bars["B"]["dsr"],
        "dsr_pass": int(bars["B"]["dsr_pass"]),
        "spa_pass": int(bars["B"]["spa_pass"]),
        "spa_p_full": bars["B"]["spa_p_value_full"],
        "cost_stress_pass": int(bars["B"]["cost_stress_pass"]),
        "worst_slice_relative_pass": int(bars["B"]["worst_slice_pass"]),
        "passes": int(bars["B"]["passes"]),
        "decisive_start": 1380,
        "n_resamples": 2000,
        "arm_a_var_trials": var_a,
        "arm_a_passes": int(bars["A"]["passes"]),
        "spa_p_decisive_b30_s42": bars["B"]["spa_p_value"],
        **{f"spa_p_decisive_b{block}_s{seed}": grid[(block, seed)] for block, seed in _B1_HOURLY_RV_CELLS[1:]},
        "head_to_head_mean_outperf_full": full["mean_outperformance"],
        "head_to_head_spa_p_full": full["spa_p_value"],
        "head_to_head_mean_outperf_2016": from_2016["mean_outperformance"],
        "head_to_head_spa_p_2016": from_2016["spa_p_value"],
        "max_drawdown": max_drawdown(net_b),
        "arm_a_max_drawdown": max_drawdown(net_a),
        "max_drawdown_reduction_pct": 100 * (max_drawdown(net_a) - max_drawdown(net_b)) / max_drawdown(net_a),
        "spot_drag_pct_yr": turnover_b / n * 0.006 * 2190,
        "arm_a_spot_drag_pct_yr": turnover_a / n * 0.006 * 2190,
        "turnover_a": turnover_a,
        "turnover_b": turnover_b,
        "turnover_b_intra": intra_turnover(arm_b),
        "turnover_reduction_pct": 100 * (turnover_a - turnover_b) / turnover_a,
        "stamps_positions_differ": sum(any(p != arm_a[a][k] for a in _B2_ASSETS for p in arm_b[a][k]) for k in range(n)),
    }
    own_stamps = {a: [h4_ts[k] for k in asset_ts[a]] for a in _B2_ASSETS}
    per_year = {str(i + 1): exit_events_per_year(events, own_stamps) for i, (_, events) in enumerate(exits)}
    counts = [
        c
        for arm in per_year.values()
        for by_asset in arm.values()
        for by_lookback in by_asset.values()
        for c in by_lookback.values()
    ]
    events, early, false = (sum(c[i] for c in counts) for i in range(3))
    differ = hourly_closes_differ_per_year(directions_a, directions_b, h4_ts)
    expected |= {
        "exit_events_per_year": per_year,
        "exit_events": events,
        "exit_events_early": early,
        "exit_events_false": false,
        "share_false": false / events,
        "hourly_closes_directions_differ": sum(differ.values()),
        "hourly_closes_directions_differ_per_year": differ,
    }
    assert set(expected) == _B1_EXIT_METRIC_KEYS
    assert stored == expected


@pytest.mark.retired
def test_the_b1_hourly_exit_preflight_reads_arm_a_and_the_exits_and_never_builds_arm_bs_positions_or_returns(tmp_path, monkeypatch):
    root = _b1_hourly_exit_dataset(tmp_path)
    trial = subjects.SUBJECTS["b1-hourly-channel-exits"].build(ObservedReader(root), "ohlc-test", None)

    def arm_b(*args, **kwargs):
        raise AssertionError("the pre-flight built arm B's positions or returns")

    monkeypatch.setattr(subjects, "a2_slot_positions", arm_b)
    monkeypatch.setattr(subjects, "net_of_cost_hourly", arm_b)
    bars = _recording(monkeypatch, "a1_kill_bar", lambda arguments, result: result)
    metrics = subjects.SUBJECTS["b1-hourly-channel-exits-preflight"].build(ObservedReader(root), "ohlc-test", None)

    assert [arguments["n_trials"] for arguments, _ in bars] == [5]
    ints = _ARM_A_BAR_FLAGS | {"exit_events", "exit_events_early", "exit_events_false", "hourly_closes_directions_differ"}
    dicts = {"exit_events_per_year", "hourly_closes_directions_differ_per_year"}
    assert set(metrics) == _B1_EXIT_PREFLIGHT_KEYS
    assert {key for key, value in metrics.items() if type(value) is int} == ints
    assert {key for key, value in metrics.items() if type(value) is dict} == dicts
    assert {key for key, value in metrics.items() if type(value) is float} == _B1_EXIT_PREFLIGHT_KEYS - ints - dicts
    assert metrics["hourly_closes_directions_differ"] > 0
    assert 0 < metrics["exit_events_early"] < metrics["exit_events"] == metrics["exit_events_early"] + metrics["exit_events_false"]
    assert {key: metrics[key] for key in _B1_EXIT_ENGAGEMENT} == {key: trial[key] for key in _B1_EXIT_ENGAGEMENT}
    assert (metrics["passes"], metrics["arm_a_var_trials"]) == (trial["arm_a_passes"], trial["arm_a_var_trials"])
    assert {key: metrics[key] for key in _B1_HOURLY_RV_ANCHORS} == {key: trial[key] for key in _B1_HOURLY_RV_ANCHORS}


def _b1_hourly_exit_args(name: str, tmp_path: Path, *, dataset: str = "ohlc-test") -> list[str]:
    return ["research", "eval", "--subject", name, "--dataset", dataset, *_as_trial(name, tmp_path)]


@pytest.mark.parametrize("name", ["b1-hourly-channel-exits", "b1-hourly-channel-exits-preflight"])
def test_a_b1_hourly_exit_subject_refuses_as_of_before_any_read(tmp_path, monkeypatch, name):
    _anchor(monkeypatch, _rolling_set(tmp_path))

    def read(*args, **kwargs):
        raise AssertionError("the subject read a series before refusing --as-of")

    monkeypatch.setattr(subjects, "_capturing_union", read)

    result = runner.invoke(app, [*_b1_hourly_exit_args(name, tmp_path, dataset="ohlc-rolling"), "--as-of", "2026-10-03"])

    assert result.exit_code == 1 and isinstance(result.exception, SystemExit), result.output
    assert f"{name} evaluates a frozen set's 4h and hourly series, never the rolling dataset as of a day: drop --as-of" in (
        result.output
    )


def _an_hourly_close_set(path: Path, value: float | None) -> datetime:
    frame = pl.read_parquet(path)
    closes, k = frame["close"].to_list(), frame.height // 2
    closes[k] = value
    frame.with_columns(close=pl.Series(closes, dtype=frame.schema["close"])).write_parquet(path)
    return frame["ts"][k]


@pytest.mark.retired
@pytest.mark.parametrize(
    ("value", "shown"), [pytest.param(0.0, "0.0", id="zero-close"), pytest.param(None, "None", id="null-close")]
)
def test_b1_hourly_exit_refuses_an_hourly_close_it_cannot_check_naming_the_asset_and_stamp(tmp_path, monkeypatch, value, shown):
    root = _b1_hourly_exit_dataset(tmp_path)
    stamp = _an_hourly_close_set(root / "ohlc-test" / "ETH/EUR/60.parquet", value)
    _anchor(monkeypatch, root)
    calls = _recording(monkeypatch, "a2_book_returns", lambda arguments, result: result)

    result = runner.invoke(app, _b1_hourly_exit_args("b1-hourly-channel-exits", tmp_path))

    assert result.exit_code == 1 and isinstance(result.exception, SystemExit), result.output
    assert (
        "b1-hourly-channel-exits over the full history: ETH: hourly close must be a finite number above 0, got "
        f"{shown} at {stamp.isoformat()}"
    ) in result.output
    assert calls == []


@pytest.mark.retired
def test_b1_hourly_exit_refuses_an_hourly_bar_in_a_4h_bar_its_240_file_lacks(tmp_path, monkeypatch):
    root = _b1_hourly_exit_dataset(tmp_path)
    path = root / "ohlc-test" / "ETH/EUR/240.parquet"
    frame = pl.read_parquet(path)
    dropped = frame["ts"][frame.height // 2]
    frame.filter(pl.col("ts") != dropped).write_parquet(path)
    _anchor(monkeypatch, root)

    result = runner.invoke(app, _b1_hourly_exit_args("b1-hourly-channel-exits", tmp_path))

    assert result.exit_code == 1 and isinstance(result.exception, SystemExit), result.output
    assert (
        f"b1-hourly-channel-exits over the full history: ETH: an hourly bar at {dropped.isoformat()} lies in a 4h bar the 240 "
        "series lacks"
    ) in result.output


def _arm_a_never_draws_down(monkeypatch) -> None:
    monkeypatch.setattr(subjects, "max_drawdown", lambda returns: 0.0)


@pytest.mark.retired
@pytest.mark.parametrize(
    ("freeze", "named"),
    [
        pytest.param(_arm_a_flat, "turnover_a is 0.0", id="arm-a-never-trades"),
        pytest.param(_arm_a_never_draws_down, "arm_a_max_drawdown is 0.0", id="arm-a-never-draws-down"),
    ],
)
def test_b1_hourly_exit_refuses_a_build_whose_arm_a_never_trades_or_never_draws_down(tmp_path, monkeypatch, freeze, named):
    _anchor(monkeypatch, _b1_hourly_exit_dataset(tmp_path))
    freeze(monkeypatch)
    bars = _recording(monkeypatch, "a1_kill_bar", lambda arguments, result: result)

    result = runner.invoke(app, _b1_hourly_exit_args("b1-hourly-channel-exits", tmp_path))

    assert result.exit_code == 1 and isinstance(result.exception, SystemExit), result.output
    assert "b1-hourly-channel-exits over the full history: " in result.output and named in result.output
    assert bars == []


@pytest.mark.parametrize("name", ["b1-hourly-channel-exits", "b1-hourly-channel-exits-preflight"])
def test_a_b1_hourly_exit_build_without_an_exit_event_is_refused(tmp_path, monkeypatch, name):
    _anchor(monkeypatch, _b1_hourly_exit_dataset(tmp_path))
    real = subjects.asset_directions_hourly_exit

    def no_exits(*args, **kwargs):
        directions, events = real(*args, **kwargs)
        return directions, {asset: dict.fromkeys(by_lookback, []) for asset, by_lookback in events.items()}

    monkeypatch.setattr(subjects, "asset_directions_hourly_exit", no_exits)

    result = runner.invoke(app, _b1_hourly_exit_args(name, tmp_path))

    assert result.exit_code == 1 and isinstance(result.exception, SystemExit), result.output
    assert f"{name} over the full history: exit_events is 0, and share_false divides by it" in result.output


@pytest.mark.retired
@pytest.mark.parametrize(
    ("flags", "refused"),
    [
        pytest.param(
            [],
            "b1-hourly-channel-exits declares a verdict rule, so every run of it is a trial: run it with --register",
            id="plain-eval",
        ),
        pytest.param(
            ["--register", "--iteration", "iter-179", "--family", "B1", "--n-trials", "4"],
            "--n-trials 4 is not 5, the count b1-hourly-channel-exits declares and deflates at: pass --n-trials 5",
            id="trial-4s-count",
        ),
    ],
)
def test_b1_hourly_exit_refuses_a_plain_eval_and_another_count_before_any_read(tmp_path, monkeypatch, flags, refused):
    _anchor(monkeypatch, tmp_path / "no-data", tmp_path / "registry.jsonl")
    reads = _recording(monkeypatch, "_b1_hourly_rv_reads", lambda arguments, result: result)

    result = runner.invoke(app, ["research", "eval", "--subject", "b1-hourly-channel-exits", "--dataset", "ohlc-test", *flags])

    assert result.exit_code == 1 and isinstance(result.exception, SystemExit), result.output
    assert refused in result.output and reads == []


@pytest.mark.retired
def test_b1_hourly_exit_reads_both_grids_under_the_window(tmp_path, monkeypatch):
    root = _b1_hourly_exit_dataset(tmp_path)
    window = (str(_B1_START + timedelta(hours=4 * 100)), str(_B1_START + timedelta(hours=4 * (_B1_BARS - 1))))
    read_series, reads = ObservedReader.read_series, []

    def recording_read(self, dataset, relpath, window=None):
        reads.append((relpath, window))
        return read_series(self, dataset, relpath, window)

    def stop(reads):
        raise ValidationError("stopped after the reads")

    monkeypatch.setattr(ObservedReader, "read_series", recording_read)
    monkeypatch.setattr(subjects, "_b1_hourly_exit_inputs", stop)

    with pytest.raises(subjects.SubjectError, match="stopped after the reads"):
        subjects.SUBJECTS["b1-hourly-channel-exits"].build(ObservedReader(root), "ohlc-test", window)

    assert sorted(reads) == sorted((f"{a}/EUR/{i}.parquet", window) for a in _B2_ASSETS for i in (240, 60))


@pytest.mark.retired
def test_a_b1_hourly_exit_window_off_the_4h_grid_is_refused_naming_an_hourly_bar_its_240_read_lacks(tmp_path, monkeypatch):
    _anchor(monkeypatch, _b1_hourly_exit_dataset(tmp_path))
    start, end = _B1_START + timedelta(hours=2), _B1_START + timedelta(hours=4 * (_B1_BARS - 1))

    result = runner.invoke(app, [*_b1_hourly_exit_args("b1-hourly-channel-exits", tmp_path), "--window", str(start), str(end)])

    assert result.exit_code == 1 and isinstance(result.exception, SystemExit), result.output
    assert (
        f"b1-hourly-channel-exits over the window {start} .. {end}: ADA: an hourly bar at {start.isoformat()} lies in a 4h "
        "bar the 240 series lacks"
    ) in result.output
