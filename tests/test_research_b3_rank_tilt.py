"""`zcrypto research eval` over B3's rank tilt, `b3-rank-tilt` and its preflight, a closed trial's subjects, retired whole,
with the cases B3's trials share.

Its tests reach `cli/alpha/__init__.py`, `cli/alpha/a1.py`, `cli/alpha/b3.py`, `cli/data/__init__.py`,
`cli/derivatives/funding.py`, `cli/ohlc/dataset.py`, `cli/portfolio/crossfreq_system.py`, `cli/registry/__init__.py`,
`cli/research/command.py`, `cli/validation/dsr.py` and `tests/rolling_fixtures.py` through the research fixtures
modules; each is named here so `infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import statistics
from datetime import timedelta

import polars as pl
import pytest

from cli.__main__ import app
from cli.alpha.b1 import book_turnover
from cli.alpha.b2 import per_year_max_drawdown, per_year_positions_differ, per_year_turnover
from cli.alpha.b4 import per_year_counts
from cli.portfolio.record44_legs import calendar_year_slices
from cli.registry.observed import ObservedReader
from cli.research import subjects, subjects_b3
from cli.validation import ValidationError, max_drawdown, sharpe
from tests.research_b2_fixtures import (
    _ARM_A_BAR_FLAGS,
    _ARM_A_BAR_KEYS,
    _B2_ASSETS,
    _B2_BARS,
    _B2_GRID,
    _B2_IN_2026,
    _B2_START,
    _b2_dataset,
    _fake_benchmark,
    _fake_head_to_head,
    _fake_kill_bar,
    _patching,
    _recording,
)
from tests.research_family_fixtures import (
    _B3_METRIC_KEYS,
    _B3_NO_VERDICT,
    _B3_PREFLIGHT_KEYS,
    _b3_built_inputs,
    _b3_own_books,
    _b3_own_net,
    _b3_short_reads,
    _b4_dataset,
)
from tests.research_fixtures import _anchor, _as_trial, _rolling_set, runner

pytestmark = pytest.mark.retired


_B3_SPEC = "docs/specs/00147-b3-rank-tilt-design.md"


@pytest.mark.parametrize("name", ["b3-rank-tilt"])
def test_the_b3_pair_declares_the_4h_grid_the_specs_keys_and_seeds_and_the_trial_alone_a_rule_and_a_count(name):
    trial, preflight = subjects.SUBJECTS[name], subjects.SUBJECTS[f"{name}-preflight"]
    assert (len(_B3_METRIC_KEYS), len(_B3_PREFLIGHT_KEYS)) == (44, 28)
    assert (trial.name, trial.intervals, trial.assets, trial.spec, trial.seeds) == (
        name,
        (240,),
        _B2_ASSETS,
        _B3_SPEC,
        (42, 7, 1234),
    )
    assert trial.build is subjects_b3._build_b3_rank_tilt and trial.metric_keys == _B3_METRIC_KEYS
    assert (trial.verdict, trial.no_verdict, trial.incumbent) == (subjects_b3._b3_rank_tilt_verdict, _B3_NO_VERDICT, None)
    assert (trial.family, trial.n_trials) == ("B3", 1) == ("B3", subjects_b3._B3_N_TRIALS)
    assert (preflight.name, preflight.intervals, preflight.assets, preflight.spec, preflight.seeds) == (
        f"{name}-preflight",
        (240,),
        _B2_ASSETS,
        _B3_SPEC,
        (42,),
    )
    assert preflight.build is subjects_b3._build_b3_rank_tilt_preflight and preflight.metric_keys == _B3_PREFLIGHT_KEYS
    assert (preflight.verdict, preflight.no_verdict, preflight.incumbent, preflight.family, preflight.n_trials) == (None,) * 5
    assert (subjects_b3._B3_SCORE_LOOKBACK, subjects_b3._B3_STRENGTH, subjects_b3._B3_FLOOR) == (180, 0.5, 8)


# Adopting on every key the rule reads, the full window's head-to-head against it, so a rule reading the full window moves
# the adopt row.
_B3_ADOPTING = {
    "arm_a_passes": 1,
    "stamps_positions_differ": 3,
    "passes": 1,
    "head_to_head_mean_outperf_primary": 0.001,
    "head_to_head_spa_p_primary": 0.01,
    "head_to_head_mean_outperf_full": -0.001,
    "head_to_head_spa_p_full": 0.9,
}


@pytest.mark.parametrize("name", ["b3-rank-tilt", "b3-tilt-slow"])
@pytest.mark.parametrize(
    ("change", "verdict"),
    [
        pytest.param({}, "adopt", id="outperforms-significantly-from-the-first-engagement"),
        pytest.param({"arm_a_passes": 0}, None, id="arm-a-fails-its-bar"),
        pytest.param({"stamps_positions_differ": 0}, None, id="no-position-ever-moved"),
        pytest.param({"arm_a_passes": 0, "passes": 0}, None, id="arm-a-read-before-passes"),
        pytest.param({"stamps_positions_differ": 0, "passes": 0}, None, id="engagement-read-before-passes"),
        pytest.param({"passes": 0}, "reject", id="arm-b-fails-its-bar"),
        pytest.param({"head_to_head_spa_p_primary": 0.05}, "park", id="p-at-exactly-0.05"),
        pytest.param({"head_to_head_spa_p_primary": 0.2}, "park", id="p-0.2"),
        pytest.param({"head_to_head_mean_outperf_primary": 0.0}, "reject", id="mean-at-exactly-0"),
        pytest.param(
            {"head_to_head_mean_outperf_primary": -0.001, "head_to_head_mean_outperf_full": 0.001}, "reject", id="mean-negative"
        ),
    ],
)
def test_the_b3_rule_maps_its_metrics_to_a_verdict_or_a_stop(name, change, verdict):
    assert subjects.SUBJECTS[name].verdict({**_B3_ADOPTING, **change}) == verdict


@pytest.mark.parametrize("name", ["b3-rank-tilt"])
def test_the_b3_reads_read_the_ten_4h_series_and_no_other_file(tmp_path, name):
    root = _b4_dataset(tmp_path)
    frames = {i: pl.read_parquet(root / "ohlc-test" / f"{i}/EUR/240.parquet") for i in _B2_ASSETS}
    union = sorted(set().union(*(frame["ts"].to_list() for frame in frames.values())))
    closes = {i: dict(zip(frame["ts"].to_list(), frame["close"].to_list())) for i, frame in frames.items()}
    reader = ObservedReader(root)

    h4_ts, h4_prices = subjects_b3._b3_reads(name, reader, "ohlc-test", None, False)

    assert h4_ts == union and h4_prices == {i: [closes[i].get(t) for t in union] for i in _B2_ASSETS}
    assert set(reader.block()["ohlc-test"]["files"]) == {f"{i}/EUR/240.parquet" for i in _B2_ASSETS}


@pytest.mark.parametrize("name", ["b3-rank-tilt", "b3-rank-tilt-preflight"])
@pytest.mark.parametrize(
    ("start", "bars", "cause"),
    [
        pytest.param(
            _B2_START,
            1_382,
            "it holds 1381 return indices, and the kill bar's decisive window opens at index 1380 and needs 2",
            id="one-index-short",
        ),
        pytest.param(
            _B2_IN_2026,
            _B2_BARS,
            "none of its return indices closes in a calendar year the worst-slice leg reads",
            id="inside-2026",
        ),
    ],
)
def test_a_b3_subject_refuses_a_window_it_cannot_evaluate_before_any_book(tmp_path, monkeypatch, name, start, bars, cause):
    _anchor(monkeypatch, _b2_dataset(tmp_path, start=start))
    books = _recording(monkeypatch, "_b3_inputs", lambda arguments, result: result)
    end = start + timedelta(hours=4 * (bars - 1))
    args = ["research", "eval", "--subject", name, "--dataset", "ohlc-test", "--window", str(start), str(end)]

    result = runner.invoke(app, [*args, *_as_trial(name, tmp_path)])

    assert result.exit_code == 1 and isinstance(result.exception, SystemExit), result.output
    assert f"{name} over the window {start} .. {end}: {cause}" in result.output and books == []


@pytest.mark.parametrize("name", ["b3-rank-tilt"])
def test_the_b3_arms_agree_bit_for_bit_until_the_tilt_first_moves_a_position(monkeypatch, name):
    reads = _b3_short_reads()
    n = len(reads[0]) - 1
    untilted = _recording(monkeypatch, "_b4_ensemble", lambda arguments, result: result)
    tilted = _recording(monkeypatch, "_b3_ensemble", lambda arguments, result: result)

    inputs = subjects_b3._b3_inputs(reads)

    ((_, raw_a),), ((_, (raw_b, _, longs)),) = untilted, tilted
    differ = [k for k in range(n) if any(raw_b[a][k] != raw_a[a][k] for a in raw_a)]
    first_tilted = min(next(k for k, c in enumerate(counts) if c) for counts in longs.values())
    assert differ and first_tilted <= differ[0] == subjects_b3._b3_first_engaged(inputs) < n - 2
    assert all(raw_b[a][:first_tilted] == raw_a[a][:first_tilted] for a in raw_a)


@pytest.mark.parametrize("name", ["b3-rank-tilt"])
def test_the_b3_inputs_build_arm_a_untilted_and_arm_b_tilted_each_through_the_limits(name):
    reads = _b3_short_reads()
    own = _b3_own_books(*reads)
    # Non-vacuity: the fixture tilts every arm, so the equalities below compare moved books.
    assert all(max(counts) >= 2 for counts in own["tilted"].values()) and own["limited_b"][0] != own["limited_a"][0]

    inputs = subjects_b3._b3_inputs(reads)

    assert (inputs.h4_ts, inputs.h4_prices, inputs.close) == (reads[0], reads[1], [t + timedelta(hours=4) for t in reads[0][:-1]])
    assert inputs.returns == own["returns"] and (inputs.ranked, inputs.tilted) == (own["ranked"], own["tilted"])
    assert (inputs.arm_a, inputs.engaged_a) == own["limited_a"] and (inputs.arm_b, inputs.engaged_b) == own["limited_b"]


@pytest.mark.parametrize("name", ["b3-rank-tilt"])
def test_the_b3_inputs_pass_both_arms_through_the_limits(monkeypatch, name):
    reads = _b3_short_reads()
    untilted = _recording(monkeypatch, "_b4_ensemble", lambda arguments, result: result)
    tilted = _recording(monkeypatch, "_b3_ensemble", lambda arguments, result: result)
    # A factor below 1 at every bar, so a book the limits never scale keeps its raw positions and fails the comparison.
    _recording(monkeypatch, "limit_factors", lambda arguments, result: ([0.5] * len(result[0]), result[1]))

    inputs = subjects_b3._b3_inputs(reads)

    ((_, raw_a),), ((_, (raw_b, _, _)),) = untilted, tilted
    halved = [{i: [p * 0.5 for p in v] for i, v in book.items()} for book in (raw_a, raw_b)]
    assert [inputs.arm_a, inputs.arm_b] == halved


def _b3_own_engagement(inputs: subjects_b3._B3Inputs) -> dict:
    close, n = inputs.close, len(inputs.close)
    start = next(k for k in range(n) if any(inputs.arm_b[a][k] != inputs.arm_a[a][k] for a in inputs.arm_a))
    differ = per_year_positions_differ(inputs.arm_a, inputs.arm_b, close)
    return {
        "tilt_first_engaged": start,
        "primary_returns": n - start,
        "stamps_positions_differ": sum(differ.values()),
        "positions_differ_per_year": differ,
        "tilted_per_year": {arm: per_year_counts([c > 0 for c in counts], close) for arm, counts in inputs.tilted.items()},
        "ranked_assets_histogram": {arm: {str(m): counts.count(m) for m in range(4)} for arm, counts in inputs.ranked.items()},
        "ranked_assets_mean": {arm: statistics.fmean(counts) for arm, counts in inputs.ranked.items()},
        "turnover_b": book_turnover(inputs.arm_b),
        "turnover_b_per_year": per_year_turnover(inputs.arm_b, close),
        "limit_engaged_per_year": {limit: per_year_counts(flags, close) for limit, flags in inputs.engaged_b.items()},
        "arm_a_limit_engaged": {limit: sum(flags) for limit, flags in inputs.engaged_a.items()},
    }


@pytest.mark.parametrize("name", ["b3-rank-tilt"])
def test_the_b3_trial_reads_each_metric_from_its_own_call(monkeypatch, name):
    inputs = _b3_built_inputs()
    close, start = inputs.close, 200
    net_a, net_b = (_b3_own_net(inputs, book, 1.0) for book in (inputs.arm_a, inputs.arm_b))
    net_a_x15, net_b_x15 = (_b3_own_net(inputs, book, 1.5) for book in (inputs.arm_a, inputs.arm_b))
    _patching(monkeypatch, "a1_kill_bar", _fake_kill_bar)
    _patching(monkeypatch, "net_of_cost_verdict", _fake_head_to_head)
    _patching(monkeypatch, "benchmark_4h_net_of_cost", _fake_benchmark)
    bars = _recording(monkeypatch, "a1_kill_bar", lambda arguments, result: result)
    heads = _recording(monkeypatch, "net_of_cost_verdict", lambda arguments, result: result)

    metrics = subjects_b3._b3_metrics(inputs, n_trials=1)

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
    ]
    bar_a, headline = bars[0][1], bars[1][1]
    full, primary = (result for _, result in heads)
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
        "max_drawdown": max_drawdown(net_b),
        "arm_a_max_drawdown": max_drawdown(net_a),
        "max_drawdown_per_year": per_year_max_drawdown(net_b, close),
        "arm_a_max_drawdown_per_year": per_year_max_drawdown(net_a, close),
        "turnover_a": book_turnover(inputs.arm_a),
        "turnover_a_per_year": per_year_turnover(inputs.arm_a, close),
        **_b3_own_engagement(inputs),
    }
    assert (metrics["tilt_first_engaged"], metrics["primary_returns"]) == (200, 1_200)


@pytest.mark.parametrize("name", ["b3-rank-tilt"])
def test_the_b3_trial_refuses_fewer_than_2_returns_from_the_tilts_first_engagement_before_any_bar(monkeypatch, name):
    built = _b3_built_inputs()
    n = len(built.close)

    def moved_from(k: int) -> dict:
        return {a: [*built.arm_a[a][:k], *(p + 0.01 for p in built.arm_a[a][k:])] for a in built.arm_a}

    _patching(monkeypatch, "a1_kill_bar", _fake_kill_bar)
    _patching(monkeypatch, "net_of_cost_verdict", _fake_head_to_head)
    _patching(monkeypatch, "benchmark_4h_net_of_cost", _fake_benchmark)
    bars = _recording(monkeypatch, "a1_kill_bar", lambda arguments, result: result)

    for refused, never in ((1, False), (0, True)):
        with pytest.raises(ValidationError) as caught:
            subjects_b3._b3_metrics(built._replace(arm_b=built.arm_a if never else moved_from(n - refused)), n_trials=1)
        assert str(caught.value) == (
            f"{refused} of its return indices follow the tilt's first engagement, and the head-to-head from it needs 2"
        )
    assert bars == []
    admitted = subjects_b3._b3_metrics(built._replace(arm_b=moved_from(n - 2)), n_trials=1)
    assert (admitted["tilt_first_engaged"], admitted["primary_returns"]) == (n - 2, 2)


@pytest.mark.parametrize("name", ["b3-rank-tilt"])
def test_the_b3_preflight_reads_arm_a_and_the_engagement_and_costs_no_other_book(monkeypatch, name):
    inputs = _b3_built_inputs()
    net_a = _b3_own_net(inputs, inputs.arm_a, 1.0)

    def refused(*args, **kwargs):
        raise AssertionError("the pre-flight read a head-to-head")

    _patching(monkeypatch, "net_of_cost_verdict", refused)
    _patching(monkeypatch, "a1_kill_bar", _fake_kill_bar)
    _patching(monkeypatch, "benchmark_4h_net_of_cost", _fake_benchmark)
    costed = _recording(monkeypatch, "_b4_net", lambda arguments, result: result)
    bars = _recording(monkeypatch, "a1_kill_bar", lambda arguments, result: result)

    metrics = subjects_b3._b3_preflight_metrics(inputs, n_trials=1)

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
        **_b3_own_engagement(inputs),
    }


@pytest.mark.parametrize(
    "name",
    [
        "b3-rank-tilt",
        "b3-rank-tilt-preflight",
        "b3-tilt-slow",
        "b3-tilt-slow-preflight",
        "b3-btc-overlay",
        "b3-btc-overlay-preflight",
    ],
)
def test_a_b3_subject_refuses_as_of_before_any_read(tmp_path, monkeypatch, name):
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


@pytest.mark.parametrize("name", ["b3-rank-tilt"])
@pytest.mark.parametrize("plain", [True, False], ids=["plain-eval", "another-count"])
def test_the_b3_trial_refuses_a_plain_eval_and_another_count_before_any_read(tmp_path, monkeypatch, name, plain):
    _anchor(monkeypatch, tmp_path / "no-data", tmp_path / "registry.jsonl")
    reads = _recording(monkeypatch, "_b3_reads", lambda arguments, result: result)
    flags = [] if plain else ["--register", "--iteration", "iter-192", "--family", "B3", "--n-trials", "2"]
    refused = (
        f"{name} declares a verdict rule, so every run of it is a trial: run it with --register"
        if plain
        else f"--n-trials 2 is not 1, the count {name} declares and deflates at: pass --n-trials 1"
    )

    result = runner.invoke(app, ["research", "eval", "--subject", name, "--dataset", "ohlc-test", *flags])

    assert result.exit_code == 1 and isinstance(result.exception, SystemExit), result.output
    assert refused in result.output and reads == []
