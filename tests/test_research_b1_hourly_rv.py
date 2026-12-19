"""`zcrypto research eval` over B1's hourly realized-vol weights, `b1-hourly-rv` and its preflight, a closed trial's
subjects, retired whole.

Its tests reach `cli/data/__init__.py`, `cli/ohlc/dataset.py`, `cli/registry/__init__.py`, `cli/registry/record.py`,
`cli/research/command.py`, `cli/validation/dsr.py` and `tests/rolling_fixtures.py` through the research fixtures
modules; each is named here so `infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import json
import statistics
from datetime import UTC, datetime

import polars as pl
import pytest

from cli.__main__ import app
from cli.alpha import a2_book_returns
from cli.alpha.a1 import _asset_returns, _inverse_vol_weights
from cli.alpha.b1 import book_turnover
from cli.alpha.b1_rv import (
    a2_positions_with_weights,
    hourly_rv_inverse_vol_weights,
    per_year_mean_weights,
    weight_total_variation,
    weights_differ_count,
)
from cli.alpha.b2 import net_of_cost
from cli.portfolio.crossfreq_system import _ffill_btc
from cli.portfolio.record44_legs import benchmark_4h_net_of_cost, calendar_year_slices
from cli.registry.observed import ObservedReader
from cli.research import subjects, subjects_b1
from cli.validation import max_drawdown, sharpe
from tests.research_b2_fixtures import _ARM_A_BAR_FLAGS, _B2_ASSETS, _patching, _recording
from tests.research_family_fixtures import (
    _B1_HOURLY_RV_ANCHORS,
    _B1_HOURLY_RV_ARMS,
    _B1_HOURLY_RV_CELLS,
    _B1_HOURLY_RV_METRIC_KEYS,
    _B1_HOURLY_RV_PREFLIGHT_KEYS,
    _B1_UNREADABLE_HISTORIES,
    _arm_a_flat,
    _b1_hourly_rv_bar_sentinels,
    _b1_hourly_rv_dataset,
)
from tests.research_fixtures import _anchor, _as_trial, _block_and_metrics, _kept, _rolling_set, runner
from tests.test_trial_registry_provenance import _trials

pytestmark = pytest.mark.retired


_B1_HOURLY_RV_SPEC = "docs/specs/00132-b1-hourly-rv-weights-design.md"
_B1_HOURLY_RV_NO_VERDICT = (
    "instrument finding: arm A fails the bar, or arm B's weights equal arm A's at every stamp; no verdict, the trial unspent"
)


@pytest.mark.retired
def test_the_b1_hourly_rv_subjects_declare_both_grids_the_specs_keys_and_seeds_and_the_trial_alone_a_rule():
    trial, preflight = subjects.SUBJECTS["b1-hourly-rv"], subjects.SUBJECTS["b1-hourly-rv-preflight"]
    assert (len(_B1_HOURLY_RV_METRIC_KEYS), len(_B1_HOURLY_RV_PREFLIGHT_KEYS)) == (42, 19)

    assert (trial.name, trial.intervals, trial.assets, trial.spec, trial.seeds) == (
        "b1-hourly-rv",
        (240, 60),
        _B2_ASSETS,
        _B1_HOURLY_RV_SPEC,
        (42, 7, 1234),
    )
    assert trial.build is subjects_b1._build_b1_hourly_rv
    assert trial.metric_keys == _B1_HOURLY_RV_METRIC_KEYS
    assert trial.verdict is subjects_b1._b1_hourly_rv_verdict
    assert trial.no_verdict == _B1_HOURLY_RV_NO_VERDICT
    assert trial.incumbent is None

    assert (preflight.name, preflight.intervals, preflight.assets, preflight.spec, preflight.seeds) == (
        "b1-hourly-rv-preflight",
        (240, 60),
        _B2_ASSETS,
        _B1_HOURLY_RV_SPEC,
        (42,),
    )
    assert preflight.build is subjects_b1._build_b1_hourly_rv_preflight
    assert preflight.metric_keys == _B1_HOURLY_RV_PREFLIGHT_KEYS
    assert preflight.verdict is None and preflight.no_verdict is None and preflight.incumbent is None


@pytest.mark.retired
def test_the_b1_hourly_rv_dispersion_reads_records_45_and_46s_registered_sharpes_over_three_trials():
    assert (
        subjects_b1._B1_RECORDED_PER_PERIOD_SHARPES
        == (0.02374, 0.02959)
        == tuple(_trials()[n]["metrics"]["per_period_sharpe_4h"] for n in (45, 46))
    )


# Adopting on every key the rule reads; each row moves the keys it names.
_B1_HOURLY_RV_ADOPTING = {
    "arm_a_passes": 1,
    "stamps_weights_differ": 9,
    "passes": 1,
    "spa_p_decisive_b102_s42": 0.01,
    "head_to_head_mean_outperf_full": 0.001,
    "head_to_head_spa_p_full": 0.01,
    "turnover_a": 140.0,
    "turnover_b": 120.0,
}


@pytest.mark.retired
@pytest.mark.parametrize(
    ("change", "verdict"),
    [
        pytest.param({}, "adopt", id="row-1-passes-outperforms-significantly-at-both-blocks-and-trades-less"),
        pytest.param({"spa_p_decisive_b102_s42": 0.2}, "park", id="row-2-the-block-102-spa-fails"),
        pytest.param({"head_to_head_spa_p_full": 0.2}, "park", id="row-3-outperforms-insignificantly-and-trades-less"),
        pytest.param({"head_to_head_mean_outperf_full": -0.001}, "reject", id="row-4-underperforms"),
        pytest.param({"turnover_b": 150.0}, "reject", id="row-4-trades-more"),
        pytest.param({"passes": 0}, "reject", id="row-5-arm-b-fails-its-bar"),
        pytest.param({"turnover_b": 140.0}, "reject", id="turnover-tied"),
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
        pytest.param({"stamps_weights_differ": 0}, None, id="the-weights-never-differ"),
        pytest.param({"arm_a_passes": 0, "passes": 0}, None, id="arm-a-read-before-passes"),
        pytest.param({"stamps_weights_differ": 0, "passes": 0}, None, id="the-weights-read-before-passes"),
    ],
)
def test_the_b1_hourly_rv_rule_maps_its_metrics_to_a_verdict_or_a_stop(change, verdict):
    assert subjects_b1._b1_hourly_rv_verdict({**_B1_HOURLY_RV_ADOPTING, **change}) == verdict


@pytest.mark.retired
@pytest.mark.parametrize(
    ("arm_b_passes", "arm_a_passes"),
    [pytest.param(True, False, id="arm-a-fails-so-the-rule-stops"), pytest.param(False, 7, id="arm-b-fails-so-the-rule-rejects")],
)
def test_the_b1_hourly_rv_subject_registers_each_metric_from_its_own_call(tmp_path, monkeypatch, arm_b_passes, arm_a_passes):
    root = _b1_hourly_rv_dataset(tmp_path)
    registry, ledger = tmp_path / "registry.jsonl", tmp_path / "ledger.jsonl"
    _anchor(monkeypatch, root, registry)
    h4_ts, h4_prices, hourly = subjects_b1._b1_hourly_rv_reads(
        ObservedReader(root), "ohlc-test", None, None, False, subject="b1-hourly-rv"
    )
    n = len(h4_ts) - 1
    k16 = next(k for k in range(n) if h4_ts[k] >= datetime(2016, 1, 1, tzinfo=UTC))
    assert k16 == 1_284
    cost = 0.006
    fed = _ffill_btc(h4_prices)
    weights_a = _inverse_vol_weights(fed, lookback=180)
    weights_b = hourly_rv_inverse_vol_weights(fed, h4_ts, hourly, lookback=180)
    arms_a = [a2_book_returns(fed, config=config)["asset_positions"] for config in _B1_HOURLY_RV_ARMS]
    arms_b = [a2_positions_with_weights(fed, weights_b, config=config) for config in _B1_HOURLY_RV_ARMS]
    arm_a, arm_b = (
        {a: [statistics.mean(arm[a][k] for arm in arms) for k in range(n)] for a in _B2_ASSETS} for arms in (arms_a, arms_b)
    )
    returns = {a: _asset_returns(fed[a]) for a in _B2_ASSETS}
    net_a, net_b = (net_of_cost(arm, returns, cost_per_side=cost) for arm in (arm_a, arm_b))
    net_a_x15, net_b_x15 = (net_of_cost(arm, returns, cost_per_side=1.5 * cost) for arm in (arm_a, arm_b))
    bench = benchmark_4h_net_of_cost(h4_prices, cost_per_side=cost)

    # The other filled-or-raw choices refuse here: `_validate_prices_by_asset` refuses a BTC None, and arm A's weights over
    # the raw prices weight other assets than `weights_b`, which `weights_differ_count` refuses.
    assert fed["BTC"] != h4_prices["BTC"]
    assert net_of_cost(arm_b, {a: _asset_returns(h4_prices[a]) for a in _B2_ASSETS}, cost_per_side=cost) != net_b
    assert benchmark_4h_net_of_cost(fed, cost_per_side=cost) != bench
    assert any(wb != wa for wa, wb in zip(weights_a, weights_b))
    assert net_b != net_a and net_b[k16:] != net_a[k16:]
    assert book_turnover(arm_b) != book_turnover(arm_a)
    assert weight_total_variation(weights_b) != weight_total_variation(weights_a)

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
    result = runner.invoke(
        app,
        ["research", "eval", "--subject", "b1-hourly-rv", "--dataset", "ohlc-test", "--register", "--registry", str(registry)]
        + ["--ledger", str(ledger), "--iteration", "iter-177", "--family", "B1", "--n-trials", "3"]
        + ["--variant", "B1-hourly-rv-weights-a2eq-v1"],
    )

    assert result.exit_code == 0, result.output
    if arm_a_passes:
        (record,) = [json.loads(line) for line in registry.read_text().splitlines()]
        assert set(record["metrics"]) == _B1_HOURLY_RV_METRIC_KEYS
        assert set(record["datasets"]["ohlc-test"]["files"]) == {f"{a}/EUR/{i}.parquet" for a in _B2_ASSETS for i in (240, 60)}
        assert record["n_trials_in_family"] == 3
        assert record["verdict"] == "reject"
        assert not ledger.exists()
        stored = record["metrics"]
    else:
        assert f"no verdict — {_B1_HOURLY_RV_NO_VERDICT}: recorded reading 1; no trial spent" in result.output
        assert not registry.exists()
        (reading,) = _kept(ledger)
        assert reading["outcome"] == _B1_HOURLY_RV_NO_VERDICT
        assert reading["metrics"] == _block_and_metrics(result.output)["metrics"]
        stored = reading["metrics"]

    var_b = statistics.variance([0.02374, 0.02959, sharpe(net_b)])
    var_a = statistics.variance([0.02374, 0.02959, sharpe(net_a)])
    bar = {
        "benchmark_net_returns": bench,
        "n_trials": 3,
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
    turnover_a, turnover_b = book_turnover(arm_a), book_turnover(arm_b)
    tv_a, tv_b = weight_total_variation(weights_a), weight_total_variation(weights_b)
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
        "spot_drag_pct_yr": turnover_b / n * 0.006 * 2190,
        "arm_a_spot_drag_pct_yr": turnover_a / n * 0.006 * 2190,
        "turnover_a": turnover_a,
        "turnover_b": turnover_b,
        "turnover_reduction_pct": 100 * (turnover_a - turnover_b) / turnover_a,
        "stamps_weights_differ": weights_differ_count(weights_a, weights_b),
        "stamps_positions_differ": sum(any(arm_b[a][k] != arm_a[a][k] for a in _B2_ASSETS) for k in range(n)),
        "weight_tv_a": tv_a,
        "weight_tv_b": tv_b,
        "weight_tv_ratio": tv_b / tv_a,
        "mean_weight_per_year": per_year_mean_weights(weights_a, weights_b, h4_ts, list(_B2_ASSETS)),
    }
    assert set(expected) == _B1_HOURLY_RV_METRIC_KEYS
    assert stored == expected


@pytest.mark.retired
def test_the_b1_hourly_rv_preflight_reads_arm_a_and_the_two_weight_paths_and_never_builds_arm_bs_book(tmp_path, monkeypatch):
    root = _b1_hourly_rv_dataset(tmp_path)
    trial = subjects.SUBJECTS["b1-hourly-rv"].build(ObservedReader(root), "ohlc-test", None)

    def arm_b_book(*args, **kwargs):
        raise AssertionError("the pre-flight built arm B's book")

    _patching(monkeypatch, "a2_positions_with_weights", arm_b_book)
    metrics = subjects.SUBJECTS["b1-hourly-rv-preflight"].build(ObservedReader(root), "ohlc-test", None)

    ints = _ARM_A_BAR_FLAGS | {"stamps_weights_differ"}
    assert set(metrics) == _B1_HOURLY_RV_PREFLIGHT_KEYS
    assert {key for key, value in metrics.items() if type(value) is int} == ints
    assert {key for key, value in metrics.items() if type(value) is float} == _B1_HOURLY_RV_PREFLIGHT_KEYS - ints
    assert metrics["stamps_weights_differ"] == trial["stamps_weights_differ"] > 0
    assert (metrics["passes"], metrics["arm_a_var_trials"]) == (trial["arm_a_passes"], trial["arm_a_var_trials"])
    assert {key: metrics[key] for key in _B1_HOURLY_RV_ANCHORS} == {key: trial[key] for key in _B1_HOURLY_RV_ANCHORS}


@pytest.mark.parametrize("name", ["b1-hourly-rv", "b1-hourly-rv-preflight"])
def test_a_b1_hourly_rv_subject_refuses_as_of_before_any_read(tmp_path, monkeypatch, name):
    _anchor(monkeypatch, _rolling_set(tmp_path))

    def read(*args, **kwargs):
        raise AssertionError("the subject read a series before refusing --as-of")

    _patching(monkeypatch, "_capturing_union", read)

    result = runner.invoke(
        app,
        ["research", "eval", "--subject", name, "--dataset", "ohlc-rolling", "--as-of", "2026-10-03", *_as_trial(name, tmp_path)],
    )

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit), "a refusal ends in an exit, never a traceback"
    assert f"{name} evaluates a frozen set's 4h and hourly series, never the rolling dataset as of a day: drop --as-of" in (
        result.output
    )


@pytest.mark.retired
@pytest.mark.parametrize(
    ("spoil", "cause"),
    [
        pytest.param(lambda path: path.write_bytes(b"not a parquet file"), "File out of specification", id="not-parquet"),
        pytest.param(
            lambda path: pl.read_parquet(path).drop("close").write_parquet(path), '"close" not found', id="no-close-column"
        ),
    ],
)
def test_b1_hourly_rv_names_an_hourly_file_it_cannot_read(tmp_path, monkeypatch, spoil, cause):
    root = _b1_hourly_rv_dataset(tmp_path)
    spoil(root / "ohlc-test" / "SOL/EUR/60.parquet")
    _anchor(monkeypatch, root)

    result = runner.invoke(
        app, ["research", "eval", "--subject", "b1-hourly-rv", "--dataset", "ohlc-test", *_as_trial("b1-hourly-rv", tmp_path)]
    )

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit), "a refusal ends in an exit, never a traceback"
    assert "ohlc-test/SOL/EUR/60.parquet" in result.output and cause in result.output


def _arm_a_weights_frozen(monkeypatch) -> None:
    _patching(monkeypatch, "weight_total_variation", lambda *args, **kwargs: 0.0)


@pytest.mark.retired
@pytest.mark.parametrize(
    ("freeze", "named"),
    [
        pytest.param(_arm_a_flat, "turnover_a is 0.0", id="arm-a-never-trades"),
        pytest.param(_arm_a_weights_frozen, "weight_tv_a is 0.0", id="arm-a-weights-never-move"),
    ],
)
def test_b1_hourly_rv_refuses_a_build_whose_arm_a_never_trades_or_whose_weights_never_move(tmp_path, monkeypatch, freeze, named):
    _anchor(monkeypatch, _b1_hourly_rv_dataset(tmp_path))
    freeze(monkeypatch)

    result = runner.invoke(
        app, ["research", "eval", "--subject", "b1-hourly-rv", "--dataset", "ohlc-test", *_as_trial("b1-hourly-rv", tmp_path)]
    )

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit), "a refusal ends in an exit, never a traceback"
    assert "b1-hourly-rv over the full history: " in result.output and named in result.output


@pytest.mark.retired
@pytest.mark.parametrize(("start", "bars", "message"), _B1_UNREADABLE_HISTORIES)
def test_a_b1_hourly_rv_history_the_bar_cannot_read_is_refused_before_the_arms_and_the_hourly_reads(
    tmp_path, monkeypatch, start, bars, message
):
    _anchor(monkeypatch, _b1_hourly_rv_dataset(tmp_path, start=start, bars=bars))
    calls = _recording(monkeypatch, "a2_book_returns", lambda arguments, result: result)
    read_series, read = ObservedReader.read_series, []

    def recording_read(self, dataset, relpath, window=None):
        read.append(relpath)
        return read_series(self, dataset, relpath, window)

    monkeypatch.setattr(ObservedReader, "read_series", recording_read)

    result = runner.invoke(
        app, ["research", "eval", "--subject", "b1-hourly-rv", "--dataset", "ohlc-test", *_as_trial("b1-hourly-rv", tmp_path)]
    )

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "b1-hourly-rv over the full history: " in result.output and message in result.output
    assert calls == []
    assert sorted(read) == sorted(f"{a}/EUR/240.parquet" for a in _B2_ASSETS)
