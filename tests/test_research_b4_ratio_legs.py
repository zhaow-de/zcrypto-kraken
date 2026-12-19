"""`zcrypto research eval` over B4's ratio legs, `b4-ratio-legs` and its preflight, a closed trial's subjects, retired
whole.

Its tests reach `cli/alpha/__init__.py`, `cli/alpha/a1.py`, `cli/data/__init__.py`, `cli/ohlc/dataset.py`,
`cli/portfolio/crossfreq_system.py`, `cli/registry/__init__.py`, `cli/research/command.py`, `cli/validation/dsr.py` and
`tests/rolling_fixtures.py` through the research fixtures modules; each is named here so `infra/scripts/consumers.sh
--direct` maps it to this file."""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta

import polars as pl
import pytest

from cli.__main__ import app
from cli.alpha.b1 import book_turnover
from cli.alpha.b2 import net_of_cost, per_year_max_drawdown, per_year_positions_differ, per_year_turnover
from cli.alpha.b4 import base_exposures, borrow_unavailable, per_year_counts, per_year_means, per_year_sums
from cli.costs.margin import margin_rate
from cli.portfolio.record44_legs import calendar_year_slices
from cli.registry.observed import ObservedReader
from cli.research import subject_core, subjects, subjects_b4
from cli.validation import ValidationError, max_drawdown, sharpe
from tests.research_b2_fixtures import (
    _ARM_A_BAR_FLAGS,
    _ARM_A_BAR_KEYS,
    _B2_ASSETS,
    _B2_GRID,
    _fake_benchmark,
    _fake_head_to_head,
    _fake_kill_bar,
    _not_parquet,
    _patching,
    _recording,
)
from tests.research_family_fixtures import (
    _B4_ETH_MISSES,
    _B4_LEGS,
    _B4_METRIC_KEYS,
    _B4_PREFLIGHT_KEYS,
    _B4_SOL_FROM,
    _b4_built_inputs,
    _b4_dataset,
    _b4_own_books,
    _no_close_column,
)
from tests.research_fixtures import _anchor, _as_trial, _rolling_set, runner

pytestmark = pytest.mark.retired


_B4_SPEC = "docs/specs/00144-b4-ratio-legs-design.md"
_B4_NO_VERDICT = (
    "instrument finding: arm A fails the bar this window sets, or no ratio leg holds a position at any stamp; no verdict, the "
    "trial unspent"
)


def _b4_short_reads(n: int = 480) -> tuple[list[datetime], dict, dict]:
    """A 480-stamp union, for the books alone: BTC, ETH and SOL, BTC missing one stamp, ETH/BTC their cross from the first
    stamp with one missing, SOL/BTC from stamp 150."""
    h4_ts = [datetime(2017, 1, 1, tzinfo=UTC) + timedelta(hours=4 * k) for k in range(n)]
    shapes = {"BTC": (100.0, 1.001, 0.05, 7.0, 0.0), "ETH": (50.0, 1.002, 0.06, 5.0, 1.0), "SOL": (20.0, 1.0005, 0.08, 9.0, 2.0)}
    h4_prices = {
        a: [level * growth**k * (1 + depth * math.sin(k / period + phase)) for k in range(n)]
        for a, (level, growth, depth, period, phase) in shapes.items()
    }
    ratios = {leg: [p / q for p, q in zip(h4_prices[base], h4_prices["BTC"])] for leg, base in _B4_LEGS.items()}
    ratios["ETH/BTC"][400] = None
    ratios["SOL/BTC"][:150] = [None] * 150
    h4_prices["BTC"][300] = None
    return h4_ts, h4_prices, ratios


@pytest.mark.parametrize("name", ["b4-ratio-legs"])
def test_the_b4_pair_declares_the_4h_grid_the_specs_keys_and_seeds_and_the_trial_alone_a_rule_and_a_count(name):
    trial, preflight = subjects.SUBJECTS[name], subjects.SUBJECTS[f"{name}-preflight"]
    assert (len(_B4_METRIC_KEYS), len(_B4_PREFLIGHT_KEYS)) == (48, 29)
    assert (trial.name, trial.intervals, trial.assets, trial.spec, trial.seeds) == (
        name,
        (240,),
        _B2_ASSETS,
        _B4_SPEC,
        (42, 7, 1234),
    )
    assert trial.build is subjects_b4._build_b4_ratio_legs and trial.metric_keys == _B4_METRIC_KEYS
    assert (trial.verdict, trial.no_verdict, trial.incumbent) == (subjects_b4._b4_ratio_legs_verdict, _B4_NO_VERDICT, None)
    assert (trial.family, trial.n_trials) == ("B4", 1) == ("B4", subjects_b4._B4_N_TRIALS)
    assert (preflight.name, preflight.intervals, preflight.assets, preflight.spec, preflight.seeds) == (
        f"{name}-preflight",
        (240,),
        _B2_ASSETS,
        _B4_SPEC,
        (42,),
    )
    assert preflight.build is subjects_b4._build_b4_ratio_legs_preflight and preflight.metric_keys == _B4_PREFLIGHT_KEYS
    assert (preflight.verdict, preflight.no_verdict, preflight.incumbent, preflight.family, preflight.n_trials) == (None,) * 5
    assert subject_core._B4_CARRY_RATE == margin_rate("BTC", band="high") == 0.0002
    assert subject_core._B4_LEGS == {leg: (base, "BTC") for leg, base in _B4_LEGS.items()}


# Adopting on every key the rule reads, the full window's head-to-head against it, so a rule reading the full window moves
# the adopt row; one leg held in one year, so a rule reading `all` stops it.
_B4_ADOPTING = {
    "arm_a_passes": 1,
    "ratio_held_per_year": {"ETH/BTC": {"2016": 0, "2017": 3}, "SOL/BTC": {"2016": 0, "2017": 0}},
    "passes": 1,
    "head_to_head_mean_outperf_primary": 0.001,
    "head_to_head_spa_p_primary": 0.01,
    "head_to_head_mean_outperf_full": -0.001,
    "head_to_head_spa_p_full": 0.9,
}
_B4_NEVER_HELD = {"ratio_held_per_year": {"ETH/BTC": {"2016": 0, "2017": 0}, "SOL/BTC": {"2016": 0, "2017": 0}}}


@pytest.mark.parametrize("name", ["b4-ratio-legs"])
@pytest.mark.parametrize(
    ("change", "verdict"),
    [
        pytest.param({}, "adopt", id="outperforms-significantly-from-the-first-weight"),
        pytest.param({"arm_a_passes": 0}, None, id="arm-a-fails-its-bar"),
        pytest.param(_B4_NEVER_HELD, None, id="no-leg-ever-held"),
        pytest.param({"arm_a_passes": 0, "passes": 0}, None, id="arm-a-read-before-passes"),
        pytest.param({**_B4_NEVER_HELD, "passes": 0}, None, id="holding-read-before-passes"),
        pytest.param({"passes": 0}, "reject", id="arm-b-fails-its-bar"),
        pytest.param({"head_to_head_spa_p_primary": 0.05}, "park", id="p-at-exactly-0.05"),
        pytest.param({"head_to_head_spa_p_primary": 0.0499}, "adopt", id="p-at-0.0499"),
        pytest.param({"head_to_head_spa_p_primary": 0.2}, "park", id="p-0.2"),
        pytest.param({"head_to_head_mean_outperf_primary": 0.0}, "reject", id="mean-at-exactly-0"),
        pytest.param(
            {"head_to_head_mean_outperf_primary": -0.001, "head_to_head_mean_outperf_full": 0.001}, "reject", id="mean-negative"
        ),
    ],
)
def test_the_b4_rule_maps_its_metrics_to_a_verdict_or_a_stop(name, change, verdict):
    assert subjects.SUBJECTS[name].verdict({**_B4_ADOPTING, **change}) == verdict


@pytest.mark.parametrize("name", ["b4-ratio-legs"])
def test_the_b4_reads_map_each_legs_closes_onto_the_union_and_read_no_other_stamp(tmp_path, name):
    root = _b4_dataset(tmp_path)
    frames = {i: pl.read_parquet(root / "ohlc-test" / f"{i}/EUR/240.parquet") for i in _B2_ASSETS}
    union = sorted(set().union(*(frame["ts"].to_list() for frame in frames.values())))
    reader = ObservedReader(root)

    h4_ts, h4_prices, ratios = subjects_b4._b4_reads(name, reader, "ohlc-test", None, False)

    assert h4_ts == union and set(h4_prices) == set(_B2_ASSETS)
    for leg in _B4_LEGS:
        frame = pl.read_parquet(root / "ohlc-test" / f"{leg}/240.parquet")
        closes = dict(zip(frame["ts"].to_list(), frame["close"].to_list()))
        assert ratios[leg] == [closes.get(t) for t in union]
    assert next(k for k, r in enumerate(ratios["SOL/BTC"]) if r is not None) == _B4_SOL_FROM
    assert ratios["ETH/BTC"][_B4_ETH_MISSES] is None and max(r for r in ratios["ETH/BTC"] if r is not None) < 1e6
    assert set(reader.block()["ohlc-test"]["files"]) == {f"{i}/EUR/240.parquet" for i in _B2_ASSETS} | {
        f"{leg}/240.parquet" for leg in _B4_LEGS
    }


@pytest.mark.parametrize("name", ["b4-ratio-legs"])
def test_the_b4_arms_agree_bit_for_bit_until_a_ratio_leg_takes_weight(monkeypatch, name):
    reads = _b4_short_reads()
    n = len(reads[0]) - 1
    ensembles = _recording(monkeypatch, "_b4_ensemble", lambda arguments, result: result)

    inputs = subjects_b4._b4_inputs(subjects_b4._B4Reads(*reads))

    (_, raw_a), (_, raw_b) = ensembles
    start = min(inputs.first_weight.values())
    differ = [k for k in range(n) if any(raw_b[a][k] != raw_a[a][k] for a in raw_a)]
    assert 0 < start == inputs.first_weight["ETH/BTC"] < inputs.first_weight["SOL/BTC"] < n
    assert differ and differ[0] >= start
    assert all(p == 0.0 for leg in _B4_LEGS for p in raw_b[leg][:start])
    assert any(p != 0.0 for leg in _B4_LEGS for p in raw_b[leg])


@pytest.mark.parametrize("name", ["b4-ratio-legs"])
def test_the_b4_inputs_build_each_book_and_cost_each_leg_on_its_own_return(name):
    reads = _b4_short_reads()
    own = _b4_own_books(*reads)
    # The short union moves each book the inputs build: both legs held, the book short of BTC at some stamps, so the
    # no-borrow book differs from arm B.
    assert all(any(p != 0 for p in own["limited_b"][0][leg]) for leg in _B4_LEGS)
    assert own["no_borrow"] != own["limited_b"][0]

    inputs = subjects_b4._b4_inputs(subjects_b4._B4Reads(*reads))

    assert (inputs.h4_ts, inputs.h4_prices, inputs.close) == (reads[0], reads[1], [t + timedelta(hours=4) for t in reads[0][:-1]])
    assert inputs.first_weight == own["first"] and inputs.returns == own["returns"]
    assert (inputs.arm_a, inputs.engaged_a) == own["limited_a"] and (inputs.arm_b, inputs.engaged_b) == own["limited_b"]
    assert inputs.no_borrow == own["no_borrow"]


@pytest.mark.parametrize("name", ["b4-ratio-legs"])
def test_the_b4_books_scale_each_bar_by_the_limits_factor_of_their_per_base_exposures(monkeypatch, name):
    positions = {"BTC": [0.5, 0.25, 0.0], "ETH": [0.25, 0.0, 0.125], "SOL": [0.0, 0.0, 0.0]}
    positions |= {"ETH/BTC": [0.25, 0.5, 0.125], "SOL/BTC": [0.0, 0.25, 0.0]}
    calls = _recording(monkeypatch, "limit_factors", lambda arguments, result: ([1.0, 0.5, 1.0], result[1]))

    limited, engaged = subject_core._b4_limited(positions)

    ((arguments, (_, flags)),) = calls
    assert arguments["exposures"] == base_exposures(positions, {leg: (base, "BTC") for leg, base in _B4_LEGS.items()})
    assert limited == {i: [v[0], v[1] * 0.5, v[2]] for i, v in positions.items()} and engaged is flags


@pytest.mark.parametrize("name", ["b4-ratio-legs"])
def test_the_b4_inputs_pass_arm_a_arm_b_and_the_twin_each_through_the_limits(monkeypatch, name):
    reads = _b4_short_reads()
    ensembles = _recording(monkeypatch, "_b4_ensemble", lambda arguments, result: result)
    # A factor below 1 at every bar, so a book the limits never scale keeps its raw positions and fails the comparison.
    _recording(monkeypatch, "limit_factors", lambda arguments, result: ([0.5] * len(result[0]), result[1]))

    inputs = subjects_b4._b4_inputs(subjects_b4._B4Reads(*reads))

    (_, raw_a), (_, raw_b) = ensembles
    twin = borrow_unavailable(raw_b, {leg: (base, "BTC") for leg, base in _B4_LEGS.items()}, "BTC")
    assert all(any(p != 0 for v in book.values() for p in v) for book in (raw_a, raw_b, twin))
    halved = [{i: [p * 0.5 for p in v] for i, v in book.items()} for book in (raw_a, raw_b, twin)]
    assert [inputs.arm_a, inputs.arm_b, inputs.no_borrow] == halved


def _b4_own_net(inputs: subject_core._B4Inputs, positions: dict, stress: float) -> list[float]:
    n = len(inputs.close)
    gross = net_of_cost(positions, {i: inputs.returns[i] for i in positions}, cost_per_side=stress * 0.006)
    held = (
        positions["BTC"]
        if "ETH/BTC" not in positions
        else [positions["BTC"][k] - positions["ETH/BTC"][k] - positions["SOL/BTC"][k] for k in range(n)]
    )
    short = [max(0.0, -x) for x in held]
    carry = [stress * 0.0002 * (s + max(0.0, s - p)) for s, p in zip(short, [0.0, *short[:-1]])]
    return [g - c for g, c in zip(gross, carry)]


def _b4_own_engagement(inputs: subject_core._B4Inputs) -> dict:
    close, arm_b, n = inputs.close, inputs.arm_b, len(inputs.close)
    held = [arm_b["BTC"][k] - arm_b["ETH/BTC"][k] - arm_b["SOL/BTC"][k] for k in range(n)]
    short = [max(0.0, -x) for x in held]
    differ = per_year_positions_differ(inputs.arm_a | {leg: [0.0] * n for leg in _B4_LEGS}, arm_b, close)
    return {
        "ratio_first_weight": inputs.first_weight,
        "primary_returns": n - min(inputs.first_weight.values()),
        "ratio_held_per_year": {leg: per_year_counts([p != 0 for p in arm_b[leg]], close) for leg in _B4_LEGS},
        "stamps_positions_differ": sum(differ.values()),
        "positions_differ_per_year": differ,
        "turnover_b": book_turnover(arm_b),
        "turnover_b_per_year": per_year_turnover(arm_b, close),
        "shortfall_stamps_per_year": per_year_counts([s > 0 for s in short], close),
        "shortfall_mean_per_year": per_year_means(short, close),
        "carry_per_year": per_year_sums([0.0002 * (s + max(0.0, s - p)) for s, p in zip(short, [0.0, *short[:-1]])], close),
        "limit_engaged_per_year": {limit: per_year_counts(flags, close) for limit, flags in inputs.engaged_b.items()},
        "arm_a_limit_engaged": {limit: sum(flags) for limit, flags in inputs.engaged_a.items()},
    }


@pytest.mark.parametrize("name", ["b4-ratio-legs"])
def test_the_b4_trial_reads_each_metric_from_its_own_call(monkeypatch, name):
    inputs = _b4_built_inputs()
    n, close, start = len(inputs.close), inputs.close, min(inputs.first_weight.values())
    net_a, net_b, net_t = (_b4_own_net(inputs, book, 1.0) for book in (inputs.arm_a, inputs.arm_b, inputs.no_borrow))
    net_a_x15, net_b_x15 = (_b4_own_net(inputs, book, 1.5) for book in (inputs.arm_a, inputs.arm_b))
    # Arm B is short of BTC at some stamps, so the carry moves its net.
    assert net_b != net_of_cost(inputs.arm_b, {i: inputs.returns[i] for i in inputs.arm_b}, cost_per_side=0.006)
    _patching(monkeypatch, "a1_kill_bar", _fake_kill_bar)
    _patching(monkeypatch, "net_of_cost_verdict", _fake_head_to_head)
    _patching(monkeypatch, "benchmark_4h_net_of_cost", _fake_benchmark)
    bars = _recording(monkeypatch, "a1_kill_bar", lambda arguments, result: result)
    heads = _recording(monkeypatch, "net_of_cost_verdict", lambda arguments, result: result)

    metrics = subjects_b4._b4_metrics(inputs, n_trials=1)

    bench = _fake_benchmark(inputs.h4_prices, cost_per_side=0.006)
    common = {"n_trials": 1, "var_trials": 0.0, "benchmark_net_returns": bench, "decisive_start": 1380, "n_resamples": 2000}
    common |= {"benchmark_slices": calendar_year_slices(bench, inputs.h4_ts)}
    arm_b_bar = {
        "book_net_returns": net_b,
        "cost_stressed_returns": net_b_x15,
        "regime_slices": calendar_year_slices(net_b, inputs.h4_ts),
    }
    assert [arguments for arguments, _ in bars] == [
        common
        | {
            "book_net_returns": net_a,
            "cost_stressed_returns": net_a_x15,
            "regime_slices": calendar_year_slices(net_a, inputs.h4_ts),
            "mean_block": 30,
            "seed": 42,
        },
        *(common | arm_b_bar | {"mean_block": block, "seed": seed} for block, seed in _B2_GRID),
    ]
    reads = {"mean_block": 30, "seed": 42, "n_resamples": 2000}
    assert [arguments for arguments, _ in heads] == [
        reads | {"book_net_of_cost": net_b, "benchmark_net_of_cost": net_a},
        reads | {"book_net_of_cost": net_b[start:], "benchmark_net_of_cost": net_a[start:]},
        reads | {"book_net_of_cost": net_t[start:], "benchmark_net_of_cost": net_a[start:]},
    ]
    bar_a, headline = bars[0][1], bars[1][1]
    full, primary, no_borrow = (result for _, result in heads)
    assert metrics == {
        "ann_sharpe_noc": sharpe(net_b, periods_per_year=2190),
        "ann_sharpe_noc_decisive": sharpe(net_b[1380:], periods_per_year=2190),
        "per_period_sharpe_4h": sharpe(net_b),
        "arm_a_ann_sharpe_noc": sharpe(net_a, periods_per_year=2190),
        "arm_a_ann_sharpe_noc_decisive": sharpe(net_a[1380:], periods_per_year=2190),
        "benchmark_ann_sharpe_noc": sharpe(bench, periods_per_year=2190),
        "benchmark_ann_sharpe_noc_decisive": sharpe(bench[1380:], periods_per_year=2190),
        "dsr_corrected": headline["dsr"],
        "dsr_pass": headline["dsr_pass"],
        "spa_pass": headline["spa_pass"],
        "spa_p_full": headline["spa_p_value_full"],
        "cost_stress_pass": headline["cost_stress_pass"],
        "worst_slice_relative_pass": headline["worst_slice_pass"],
        "passes": headline["passes"],
        "decisive_start": 1380,
        "n_resamples": 2000,
        "arm_a_passes": bar_a["passes"],
        **{f"spa_p_decisive_b{block}_s{seed}": bars[1 + j][1]["spa_p_value"] for j, (block, seed) in enumerate(_B2_GRID)},
        "head_to_head_mean_outperf_full": full["mean_outperformance"],
        "head_to_head_spa_p_full": full["spa_p_value"],
        "head_to_head_mean_outperf_primary": primary["mean_outperformance"],
        "head_to_head_spa_p_primary": primary["spa_p_value"],
        "no_borrow_head_to_head_mean_outperf_primary": no_borrow["mean_outperformance"],
        "no_borrow_head_to_head_spa_p_primary": no_borrow["spa_p_value"],
        "no_borrow_ann_sharpe_noc": sharpe(net_t, periods_per_year=2190),
        "max_drawdown": max_drawdown(net_b),
        "arm_a_max_drawdown": max_drawdown(net_a),
        "max_drawdown_per_year": per_year_max_drawdown(net_b, close),
        "arm_a_max_drawdown_per_year": per_year_max_drawdown(net_a, close),
        "turnover_a": book_turnover(inputs.arm_a),
        "turnover_a_per_year": per_year_turnover(inputs.arm_a, close),
        **_b4_own_engagement(inputs),
    }
    assert n - start == metrics["primary_returns"] == 1_200


@pytest.mark.parametrize("name", ["b4-ratio-legs"])
def test_the_b4_trial_refuses_fewer_than_2_returns_from_the_first_weight_before_any_bar(monkeypatch, name):
    built = _b4_built_inputs()
    n = len(built.close)
    inputs = built._replace(first_weight={"ETH/BTC": n - 1, "SOL/BTC": n})
    _patching(monkeypatch, "a1_kill_bar", _fake_kill_bar)
    _patching(monkeypatch, "net_of_cost_verdict", _fake_head_to_head)
    _patching(monkeypatch, "benchmark_4h_net_of_cost", _fake_benchmark)
    bars = _recording(monkeypatch, "a1_kill_bar", lambda arguments, result: result)

    with pytest.raises(ValidationError) as refused:
        subjects_b4._b4_metrics(inputs, n_trials=1)

    assert str(refused.value) == "1 of its return indices follow a ratio leg's first weight, and the head-to-head from it needs 2"
    assert bars == []


@pytest.mark.parametrize("name", ["b4-ratio-legs"])
def test_the_b4_preflight_reads_arm_a_and_the_engagement_and_costs_no_other_book(monkeypatch, name):
    inputs = _b4_built_inputs()
    net_a = _b4_own_net(inputs, inputs.arm_a, 1.0)

    def refused(*args, **kwargs):
        raise AssertionError("the pre-flight read a head-to-head")

    _patching(monkeypatch, "net_of_cost_verdict", refused)
    _patching(monkeypatch, "a1_kill_bar", _fake_kill_bar)
    _patching(monkeypatch, "benchmark_4h_net_of_cost", _fake_benchmark)
    costed = _recording(monkeypatch, "_b4_net", lambda arguments, result: result)
    bars = _recording(monkeypatch, "a1_kill_bar", lambda arguments, result: result)

    metrics = subjects_b4._b4_preflight_metrics(inputs, n_trials=1)

    bench = _fake_benchmark(inputs.h4_prices, cost_per_side=0.006)
    ((arguments, bar),) = bars
    assert costed and all(arguments["positions"] is inputs.arm_a for arguments, _ in costed)
    assert arguments["book_net_returns"] == net_a and arguments["n_trials"] == 1
    turnover_a = book_turnover(inputs.arm_a)
    assert metrics == {
        "arm_a_ann_sharpe_noc": sharpe(net_a, periods_per_year=2190),
        "arm_a_ann_sharpe_noc_decisive": sharpe(net_a[1380:], periods_per_year=2190),
        "arm_a_max_drawdown_full": max_drawdown(net_a),
        "turnover_a": turnover_a,
        "arm_a_spot_drag_pct_yr": turnover_a / len(inputs.close) * 0.006 * 2190,
        "benchmark_ann_sharpe_noc": sharpe(bench, periods_per_year=2190),
        "benchmark_ann_sharpe_noc_decisive": sharpe(bench[1380:], periods_per_year=2190),
        **{key: int(bar[key]) if key in _ARM_A_BAR_FLAGS else bar[key] for key in _ARM_A_BAR_KEYS},
        **_b4_own_engagement(inputs),
    }


@pytest.mark.parametrize("name", ["b4-ratio-legs", "b4-ratio-legs-preflight"])
def test_a_b4_subject_refuses_as_of_before_any_read(tmp_path, monkeypatch, name):
    _anchor(monkeypatch, _rolling_set(tmp_path))

    def read(*args, **kwargs):
        raise AssertionError("the subject read a series before refusing --as-of")

    _patching(monkeypatch, "_capturing_union", read)
    args = ["research", "eval", "--subject", name, "--dataset", "ohlc-rolling", "--as-of", "2026-10-03"]

    result = runner.invoke(app, [*args, *_as_trial(name, tmp_path)])

    assert result.exit_code == 1 and isinstance(result.exception, SystemExit), result.output
    assert (
        f"{name} evaluates a frozen set's 4h series, never the rolling dataset as of a day: drop --as-of and pass a frozen "
        "--dataset"
    ) in result.output


@pytest.mark.parametrize("name", ["b4-ratio-legs"])
@pytest.mark.parametrize("plain", [True, False], ids=["plain-eval", "another-count"])
def test_the_b4_trial_refuses_a_plain_eval_and_another_count_before_any_read(tmp_path, monkeypatch, name, plain):
    _anchor(monkeypatch, tmp_path / "no-data", tmp_path / "registry.jsonl")
    reads = _recording(monkeypatch, "_b4_reads", lambda arguments, result: result)
    flags = [] if plain else ["--register", "--iteration", "iter-189", "--family", "B4", "--n-trials", "2"]
    refused = (
        f"{name} declares a verdict rule, so every run of it is a trial: run it with --register"
        if plain
        else f"--n-trials 2 is not 1, the count {name} declares and deflates at: pass --n-trials 1"
    )

    result = runner.invoke(app, ["research", "eval", "--subject", name, "--dataset", "ohlc-test", *flags])

    assert result.exit_code == 1 and isinstance(result.exception, SystemExit), result.output
    assert refused in result.output and reads == []


@pytest.mark.parametrize("name", ["b4-ratio-legs", "b4-ratio-legs-preflight"])
@pytest.mark.parametrize("leg", sorted(_B4_LEGS))
@pytest.mark.parametrize("spoil", [_no_close_column, _not_parquet], ids=["no-close-column", "not-parquet"])
def test_a_b4_subject_refuses_a_ratio_legs_file_it_cannot_read_naming_it(tmp_path, monkeypatch, name, leg, spoil):
    root = _b4_dataset(tmp_path)
    spoil(root / "ohlc-test" / f"{leg}/240.parquet")
    _anchor(monkeypatch, root)
    books = _recording(monkeypatch, "_b4_inputs", lambda arguments, result: result)

    result = runner.invoke(app, ["research", "eval", "--subject", name, "--dataset", "ohlc-test", *_as_trial(name, tmp_path)])

    assert result.exit_code == 1 and isinstance(result.exception, SystemExit), result.output
    assert f"ohlc-test/{leg}/240.parquet: " in result.output and books == []
