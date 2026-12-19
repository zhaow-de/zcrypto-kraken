"""`zcrypto research eval` over B2's three overlays, `b2-oi-derisk`, `b2-ratio-derisk` and `b2-liq-derisk`, with their
preflights, a closed trial's subjects, retired whole.

Its tests reach `cli/alpha/__init__.py`, `cli/data/__init__.py`, `cli/features/__init__.py`, `cli/ohlc/dataset.py`,
`cli/portfolio/builder.py`, `cli/registry/__init__.py`, `cli/research/command.py`, `cli/validation/dsr.py`,
`docs/specs/00138-b2-three-overlays-design.md` and `tests/rolling_fixtures.py` through the research fixtures modules;
each is named here so `infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import polars as pl
import pytest

from cli.__main__ import app
from cli.alpha.a1 import _asset_returns
from cli.alpha.b1 import book_turnover
from cli.alpha.b2 import (
    B2Config,
    daily_zscore_grid_feature,
    derisk_scales,
    net_of_cost,
    oi_zscore_grid_feature,
    per_year_engaged_counts,
    ratio_max_signal,
    ratio_zscore_grid_features,
)
from cli.derivatives.funding import PERP_SYMBOLS
from cli.features.derivatives import coverage_by_year
from cli.portfolio.crossfreq_system import _ffill_btc
from cli.portfolio.record44_legs import calendar_year_slices
from cli.registry.observed import ObservedReader
from cli.research import subject_core, subjects, subjects_b2
from cli.validation import max_drawdown, sharpe
from tests.research_b2_fixtures import (
    _ARM_A_BAR_FLAGS,
    _ARM_A_BAR_KEYS,
    _B2_ASSETS,
    _B2_BARS,
    _B2_NEVER_SPIKES,
    _B2_OVERLAY_NEVER_ENGAGED,
    _B2_OVERLAY_NO_VERDICT,
    _B2_OVERLAY_RATIOS,
    _B2_OVERLAY_SPEC,
    _B2_OVERLAYS,
    _B2_SPOILT,
    _b2_overlay_dataset,
    _fake_benchmark,
    _fake_head_to_head,
    _fake_kill_bar,
    _not_parquet,
    _overlay_metric_keys,
    _overlay_preflight_keys,
    _patching,
    _recording,
)
from tests.research_fixtures import _anchor, _as_trial, _block_and_metrics, _rolling_set, runner

pytestmark = pytest.mark.retired


def _overlay_threshold(name: str):
    threshold = _B2_OVERLAYS[name][1]
    return subjects_b2._b2_engagement_threshold if threshold is None else threshold


def _overlay_signal(name: str):
    return {
        "b2-oi-derisk": subjects_b2._b2_oi_signal,
        "b2-ratio-derisk": subjects_b2._b2_ratio_signal,
        "b2-liq-derisk": subjects_b2._b2_liq_signal,
    }[name]


@pytest.mark.parametrize("name", sorted(_B2_OVERLAYS))
def test_each_b2_overlay_pair_declares_the_4h_grid_the_specs_keys_and_seeds_and_the_trial_alone_a_rule_and_a_count(name):
    signal_key, _, count = _B2_OVERLAYS[name]
    trial, preflight = subjects.SUBJECTS[name], subjects.SUBJECTS[f"{name}-preflight"]
    builder = f"_build_{name.replace('-', '_')}"
    assert (len(_overlay_metric_keys(signal_key)), len(_overlay_preflight_keys(signal_key))) == (42, 22)
    assert (trial.name, trial.intervals, trial.assets, trial.spec, trial.seeds) == (
        name,
        (240,),
        _B2_ASSETS,
        _B2_OVERLAY_SPEC,
        (42, 7, 1234),
    )
    assert trial.build is getattr(subjects_b2, builder) and trial.metric_keys == _overlay_metric_keys(signal_key)
    assert (trial.verdict, trial.no_verdict, trial.incumbent) == (subjects_b2._b2_overlay_verdict, _B2_OVERLAY_NO_VERDICT, None)
    assert (trial.family, trial.n_trials) == ("B2", count)
    assert (preflight.intervals, preflight.assets, preflight.spec, preflight.seeds) == ((240,), _B2_ASSETS, _B2_OVERLAY_SPEC, (42,))
    assert preflight.build is getattr(subjects_b2, f"{builder}_preflight")
    assert preflight.metric_keys == _overlay_preflight_keys(signal_key)
    assert (preflight.verdict, preflight.no_verdict, preflight.incumbent, preflight.family, preflight.n_trials) == (None,) * 5


# Adopting on every key the rule reads, the full-window head-to-head and the block-102 cell set against the verdict, so a
# rule reading either in place of the primary read or the headline cell moves the first row.
_B2_OVERLAY_ADOPTING = {
    "arm_a_passes": 1,
    "engaged_per_year": {"2013": 0, "2023": 4},
    "passes": 1,
    "head_to_head_mean_outperf_primary": 0.001,
    "head_to_head_spa_p_primary": 0.01,
    "head_to_head_mean_outperf_full": -0.001,
    "head_to_head_spa_p_full": 0.9,
    "spa_p_decisive_b102_s42": 0.9,
    "max_drawdown_reduction_pct": 5.0,
}


@pytest.mark.retired
@pytest.mark.parametrize(
    ("change", "verdict"),
    [
        pytest.param({}, "adopt", id="row-1-outperforms-significantly-from-the-start-and-draws-down-less"),
        pytest.param({"head_to_head_spa_p_primary": 0.0499}, "adopt", id="row-1-p-at-0.0499"),
        pytest.param({"max_drawdown_reduction_pct": 2e-6}, "adopt", id="row-1-reduction-past-1e-6"),
        pytest.param({"head_to_head_spa_p_primary": 0.2}, "park", id="row-2-outperforms-insignificantly-from-the-start"),
        pytest.param({"head_to_head_spa_p_primary": 0.05}, "park", id="row-2-p-at-exactly-0.05"),
        pytest.param({"head_to_head_mean_outperf_primary": -0.001}, "reject", id="row-3-underperforms-from-the-start"),
        pytest.param({"head_to_head_mean_outperf_primary": 0.0}, "reject", id="row-3-mean-at-exactly-0"),
        pytest.param({"max_drawdown_reduction_pct": -5.0}, "reject", id="row-3-draws-down-more"),
        pytest.param({"max_drawdown_reduction_pct": 1e-6}, "reject", id="row-3-reduction-at-exactly-1e-6"),
        pytest.param(
            {"head_to_head_mean_outperf_primary": -0.001, "head_to_head_mean_outperf_full": 0.001, "head_to_head_spa_p_full": 0.01},
            "reject",
            id="row-3-outperforms-over-the-full-window-alone",
        ),
        pytest.param({"passes": 0}, "reject", id="row-4-arm-b-fails-its-bar"),
        pytest.param({"arm_a_passes": 0}, None, id="arm-a-fails-its-bar"),
        pytest.param(_B2_OVERLAY_NEVER_ENGAGED, None, id="the-overlay-never-engages"),
        pytest.param({"arm_a_passes": 0, "passes": 0}, None, id="arm-a-read-before-passes"),
        pytest.param({**_B2_OVERLAY_NEVER_ENGAGED, "passes": 0}, None, id="engagement-read-before-passes"),
    ],
)
def test_the_b2_overlay_rule_maps_the_matrix_to_a_verdict_or_a_stop(change, verdict):
    assert subjects_b2._b2_overlay_verdict({**_B2_OVERLAY_ADOPTING, **change}) == verdict


@pytest.mark.parametrize("name", sorted(_B2_OVERLAYS))
def test_a_b2_overlays_metrics_are_trial_2s_read_from_its_signals_own_start_at_its_count(tmp_path, monkeypatch, name):
    signal_key, threshold, count = _B2_OVERLAYS[name]
    scalings = _recording(monkeypatch, "derisk_scales", lambda arguments, result: result)
    reader = ObservedReader(_b2_overlay_dataset(tmp_path))
    inputs = subjects_b2._b2_overlay_inputs(name, _overlay_signal(name), _overlay_threshold(name), reader, "ohlc-test", None, False)
    start = next(k for k in range(len(inputs.close)) if all(inputs.signal[a][k] is not None for a in _B2_ASSETS))
    assert 0 < start < len(inputs.close) - 2
    ruled = subjects_b2._b2_engagement_threshold(inputs.signal, inputs.arm_a) if threshold is None else threshold
    assert [(arguments["z_by_asset"], arguments["config"]) for arguments, _ in scalings] == [
        (inputs.signal, B2Config(z_threshold=ruled))
    ]
    assert inputs.threshold == ruled
    _patching(monkeypatch, "a1_kill_bar", _fake_kill_bar)
    _patching(monkeypatch, "benchmark_4h_net_of_cost", _fake_benchmark)
    _patching(monkeypatch, "net_of_cost_verdict", _fake_head_to_head)
    bars = _recording(monkeypatch, "a1_kill_bar", lambda arguments, result: result)

    metrics = subjects_b2._b2_overlay_metrics(inputs, signal_key=signal_key, n_trials=count)

    assert set(metrics) == _overlay_metric_keys(signal_key) and {arguments["n_trials"] for arguments, _ in bars} == {count}
    # Trial 2's metrics over the same positions and signal, its from-2021 read moved to this signal's start and its count to
    # this trial's: `_b2_full_metrics`' own test proves it against a hand computation.
    _patching(monkeypatch, "_FROM_2021", inputs.close[start])
    _patching(monkeypatch, "_B2_FULL_N_TRIALS", count)
    trial_2 = subjects_b2._b2_full_metrics(subjects_b2._B2Inputs(*inputs[:6]))
    renamed = {
        "head_to_head_mean_outperf_2021": "head_to_head_mean_outperf_primary",
        "head_to_head_spa_p_2021": "head_to_head_spa_p_primary",
        "binperp_funding_z30d_coverage": f"{signal_key}_coverage",
    }
    assert {renamed.get(key, key): value for key, value in trial_2.items()} | {
        "primary_returns": len(inputs.close) - start,
        "threshold": ruled,
    } == metrics


@pytest.mark.retired
def test_where_no_signal_crosses_its_threshold_a_b2_overlays_arm_b_is_arm_a_bit_for_bit(tmp_path, monkeypatch):
    reader = ObservedReader(_b2_overlay_dataset(tmp_path))
    inputs = subjects_b2._b2_overlay_inputs("b2-oi-derisk", subjects_b2._b2_oi_signal, 2.5, reader, "ohlc-test", None, False)
    calm = {a: [0.0] * len(inputs.close) for a in _B2_ASSETS}
    inputs = inputs._replace(signal=calm, scales=derisk_scales(calm, config=B2Config(z_threshold=2.5)))
    _patching(monkeypatch, "a1_kill_bar", _fake_kill_bar)
    _patching(monkeypatch, "benchmark_4h_net_of_cost", _fake_benchmark)
    _patching(monkeypatch, "net_of_cost_verdict", _fake_head_to_head)
    head_to_heads = _recording(monkeypatch, "net_of_cost_verdict", lambda arguments, result: result)

    metrics = subjects_b2._b2_overlay_metrics(inputs, signal_key="binperp_oi_z30d", n_trials=2)

    assert [arguments["book_net_of_cost"] == arguments["benchmark_net_of_cost"] for arguments, _ in head_to_heads] == [True] * 2
    assert (
        metrics["stamps_positions_differ"],
        metrics["turnover_b"],
        metrics["max_drawdown"],
        metrics["max_drawdown_reduction_pct"],
    ) == (
        0,
        metrics["turnover_a"],
        metrics["arm_a_max_drawdown"],
        0.0,
    )
    assert metrics["primary_returns"] == len(inputs.close) and set(metrics["engaged_per_year"].values()) == {0}


@pytest.mark.parametrize("name", sorted(_B2_OVERLAYS))
def test_a_b2_overlays_preflight_reads_arm_a_and_the_engagement_and_never_builds_arm_b(tmp_path, monkeypatch, name):
    signal_key, threshold, count = _B2_OVERLAYS[name]
    _patching(monkeypatch, "a1_kill_bar", _fake_kill_bar)
    _patching(monkeypatch, "benchmark_4h_net_of_cost", _fake_benchmark)

    def arm_b(*args, **kwargs):
        raise AssertionError("the pre-flight built arm B's positions")

    _patching(monkeypatch, "scale_positions", arm_b)
    reads = _recording(monkeypatch, "_b2_overlay_inputs", lambda arguments, result: result)
    bars = _recording(monkeypatch, "a1_kill_bar", lambda arguments, result: result)

    metrics = subjects.SUBJECTS[f"{name}-preflight"].build(ObservedReader(_b2_overlay_dataset(tmp_path)), "ohlc-test", None)

    ((read, inputs),) = reads
    assert (read["subject"], read["read_signal"], read["threshold"]) == (
        f"{name}-preflight",
        _overlay_signal(name),
        _overlay_threshold(name),
    )
    returns = {a: _asset_returns(_ffill_btc(inputs.h4_prices)[a]) for a in _B2_ASSETS}
    net_a, net_a_x15 = (net_of_cost(inputs.arm_a, returns, cost_per_side=cost) for cost in (0.006, 1.5 * 0.006))
    bench = _fake_benchmark(inputs.h4_prices, cost_per_side=0.006)
    turnover_a, n = book_turnover(inputs.arm_a), len(inputs.close)
    start = next((k for k in range(n) if all(inputs.signal[a][k] is not None for a in _B2_ASSETS)), n)
    ((arguments, bar),) = bars
    assert arguments == {
        "book_net_returns": net_a,
        "benchmark_net_returns": bench,
        "n_trials": count,
        "var_trials": 0.0,
        "mean_block": 30,
        "seed": 42,
        "cost_stressed_returns": net_a_x15,
        "regime_slices": calendar_year_slices(net_a, inputs.h4_ts),
        "benchmark_slices": calendar_year_slices(bench, inputs.h4_ts),
        "decisive_start": 1380,
        "n_resamples": 2000,
    }
    engaged = {a: sum(p > 0 and s < 1 for p, s in zip(inputs.arm_a[a], inputs.scales[a])) for a in _B2_ASSETS}
    assert metrics == {
        "arm_a_ann_sharpe_noc": sharpe(net_a, periods_per_year=2190),
        "arm_a_ann_sharpe_noc_decisive": sharpe(net_a[1380:], periods_per_year=2190),
        "arm_a_max_drawdown_full": max_drawdown(net_a),
        "turnover_a": turnover_a,
        "arm_a_spot_drag_pct_yr": turnover_a / n * 0.006 * 2190,
        "benchmark_ann_sharpe_noc": sharpe(bench, periods_per_year=2190),
        "benchmark_ann_sharpe_noc_decisive": sharpe(bench[1380:], periods_per_year=2190),
        **{key: int(bar[key]) if key in _ARM_A_BAR_FLAGS else bar[key] for key in _ARM_A_BAR_KEYS},
        "engaged_per_asset": engaged,
        "engaged_per_year": per_year_engaged_counts(inputs.arm_a, inputs.scales, inputs.close),
        f"{signal_key}_coverage": {
            a: {str(year): [c.non_null, c.total] for year, c in coverage_by_year(inputs.close, inputs.signal[a]).items()}
            for a in _B2_ASSETS
        },
        "primary_returns": n - start,
        "threshold": inputs.threshold,
    }
    assert set(metrics) == _overlay_preflight_keys(signal_key) and 0 < start < n - 2
    assert inputs.threshold == (
        subjects_b2._b2_engagement_threshold(inputs.signal, inputs.arm_a) if threshold is None else threshold
    )
    assert sum(engaged.values()) == sum(metrics["engaged_per_year"].values()) > 0
    assert metrics["engaged_per_asset"][_B2_NEVER_SPIKES] == 0


@pytest.mark.retired
def test_a_b2_overlay_preflight_whose_signal_no_close_carries_prints_its_figures_at_zero(tmp_path, monkeypatch):
    # The daily block opening where the union ends: no close carries the signal, and the rule reads no long stamp.
    root = _b2_overlay_dataset(tmp_path, from_bar=_B2_BARS)
    _anchor(monkeypatch, root)
    _patching(monkeypatch, "a1_kill_bar", _fake_kill_bar)
    _patching(monkeypatch, "benchmark_4h_net_of_cost", _fake_benchmark)

    result = runner.invoke(app, ["research", "eval", "--subject", "b2-liq-derisk-preflight", "--dataset", "ohlc-test"])

    assert result.exit_code == 0, result.output
    metrics = _block_and_metrics(result.output)["metrics"]
    assert (metrics["primary_returns"], set(metrics["engaged_per_year"].values()), set(metrics["engaged_per_asset"].values())) == (
        0,
        {0},
        {0},
    )
    assert {count for years in metrics["binperp_liq_long_z30d_coverage"].values() for count, _ in years.values()} == {0}
    assert metrics["threshold"] == 2.5


@pytest.mark.parametrize("name", sorted({*_B2_OVERLAYS, *(f"{name}-preflight" for name in _B2_OVERLAYS)}))
def test_a_b2_overlay_subject_refuses_as_of_before_any_read(tmp_path, monkeypatch, name):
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


@pytest.mark.parametrize("name", sorted(_B2_OVERLAYS))
@pytest.mark.parametrize("plain", [True, False], ids=["plain-eval", "another-count"])
def test_a_b2_overlay_trial_refuses_a_plain_eval_and_another_count_before_any_read(tmp_path, monkeypatch, name, plain):
    count = _B2_OVERLAYS[name][2]
    _anchor(monkeypatch, tmp_path / "no-data", tmp_path / "registry.jsonl")
    reads = _recording(monkeypatch, "_b2_overlay_inputs", lambda arguments, result: result)
    flags = [] if plain else ["--register", "--iteration", "iter-182", "--family", "B2", "--n-trials", str(count + 1)]
    refused = (
        f"{name} declares a verdict rule, so every run of it is a trial: run it with --register"
        if plain
        else f"--n-trials {count + 1} is not {count}, the count {name} declares and deflates at: pass --n-trials {count}"
    )

    result = runner.invoke(app, ["research", "eval", "--subject", name, "--dataset", "ohlc-test", *flags])

    assert result.exit_code == 1 and isinstance(result.exception, SystemExit), result.output
    assert refused in result.output and reads == []


@pytest.mark.parametrize(
    ("name", "from_bar", "cause"),
    [
        pytest.param(
            "b2-oi-derisk",
            1_460,
            "1 of its return indices carry every asset's binperp_oi_z30d, and the head-to-head from the signal's own start needs 2",
            id="oi-one-index-from-the-start",
        ),
        pytest.param(
            "b2-liq-derisk",
            1_460,
            "0 of its return indices carry every asset's binperp_liq_long_z30d, and the head-to-head from the signal's own "
            "start needs 2",
            id="liquidations-no-index-from-the-start",
        ),
        pytest.param(
            "b2-oi-derisk",
            1_459,
            "arm A never draws down from the signal's own start, so max_drawdown_reduction_pct divides by zero",
            id="oi-arm-a-never-draws-down-from-the-start",
        ),
    ],
)
def test_a_b2_overlay_trial_refuses_a_start_it_cannot_evaluate_before_any_bar(tmp_path, monkeypatch, name, from_bar, cause):
    _anchor(monkeypatch, _b2_overlay_dataset(tmp_path, from_bar=from_bar))
    kill_bars = _recording(monkeypatch, "a1_kill_bar", lambda arguments, result: result)

    result = runner.invoke(app, ["research", "eval", "--subject", name, "--dataset", "ohlc-test", *_as_trial(name, tmp_path)])

    assert result.exit_code == 1 and isinstance(result.exception, SystemExit), result.output
    assert f"{name} over the full history: {cause}" in result.output
    assert kill_bars == []


@pytest.mark.parametrize(
    ("name", "relpath", "spoil", "cause"),
    [
        pytest.param("b2-oi-derisk", f"derivatives-oi/{_B2_SPOILT}/oi.parquet", _not_parquet, "File out of specification", id="oi"),
        pytest.param(
            "b2-ratio-derisk-preflight",
            f"derivatives-oi/{_B2_SPOILT}/oi.parquet",
            lambda path: pl.read_parquet(path).drop("count_long_short_ratio").write_parquet(path),
            '"count_long_short_ratio" not found',
            id="ratio",
        ),
        pytest.param(
            "b2-liq-derisk",
            "liquidations-daily/SOL/daily.parquet",
            lambda path: pl.read_parquet(path).drop("long_usd").write_parquet(path),
            '"long_usd" not found',
            id="liquidation-daily",
        ),
        pytest.param(
            "b2-liq-derisk-preflight",
            "liquidations-daily/BTC/daily.parquet",
            _not_parquet,
            "File out of specification",
            id="liquidation-daily-preflight",
        ),
    ],
)
def test_a_b2_overlay_subject_refuses_a_file_of_its_signal_it_cannot_read_naming_it(
    tmp_path, monkeypatch, name, relpath, spoil, cause
):
    root = _b2_overlay_dataset(tmp_path)
    spoil(root / relpath)
    _anchor(monkeypatch, root)

    result = runner.invoke(app, ["research", "eval", "--subject", name, "--dataset", "ohlc-test", *_as_trial(name, tmp_path)])

    assert result.exit_code == 1 and isinstance(result.exception, SystemExit), result.output
    assert f"{relpath}: " in result.output and cause in result.output


@pytest.mark.parametrize("name", sorted(_B2_OVERLAYS))
def test_each_b2_overlay_reads_its_signal_off_its_own_columns(tmp_path, name):
    root = _b2_overlay_dataset(tmp_path)
    h4_ts, _ = subject_core._capturing_union(ObservedReader(root), "ohlc-test", 240, None, None, False)
    expected = {}
    for asset in _B2_ASSETS:
        oi = pl.read_parquet(root / "derivatives-oi" / PERP_SYMBOLS[asset] / "oi.parquet")
        daily = pl.read_parquet(root / "liquidations-daily" / asset / "daily.parquet")
        if name == "b2-oi-derisk":
            expected[asset] = oi_zscore_grid_feature(oi["ts"].to_list(), oi["sum_open_interest"].to_list(), h4_ts)
        elif name == "b2-ratio-derisk":
            ratios = {column: oi[column].to_list() for column in _B2_OVERLAY_RATIOS}
            expected[asset] = ratio_max_signal(ratio_zscore_grid_features(oi["ts"].to_list(), ratios, h4_ts))
        else:
            expected[asset] = daily_zscore_grid_feature(daily["ts"].to_list(), daily["long_usd"].to_list(), h4_ts)

    signal = _overlay_signal(name)(ObservedReader(root), h4_ts)

    assert signal == expected
    assert sum(v is not None and v > 2.5 for v in signal["BTC"]) > 0


def _ruled_signal(held: list[float | None], flat: list[float]) -> tuple[dict, dict]:
    """BTC's signal at its long stamps `held` and at its flat ones `flat`, every other asset's flat and unread."""
    n = len(held) + len(flat)
    signal = {a: [None] * n for a in _B2_ASSETS} | {"BTC": [*held, *flat]}
    arm_a = {a: [0.0] * n for a in _B2_ASSETS} | {"BTC": [0.3] * len(held) + [0.0] * len(flat)}
    return signal, arm_a


@pytest.mark.retired
@pytest.mark.parametrize(
    ("held", "flat", "share", "threshold"),
    [
        # Shares of 6 % above 2.0 and 2 % above 2.5: the first is nearer 4.93 %.
        pytest.param([2.2] * 40 + [2.6] * 20 + [0.0] * 940, [], None, 2.0, id="2.0-nearer"),
        # 15 % and 6 %: the second is nearer.
        pytest.param([2.2] * 90 + [2.6] * 60 + [0.0] * 850, [], None, 2.5, id="2.5-nearer"),
        # 50 % and 0 % against a share of 25 %: a tie, read as 2.5.
        pytest.param([2.2, 2.3, 0.0, 0.0], [], 0.25, 2.5, id="a-tie"),
        # Flat stamps at 9.0 count for neither share: read over the long stamps alone, 6 % and 2 % again.
        pytest.param([2.2] * 40 + [2.6] * 20 + [0.0] * 940, [9.0] * 500, None, 2.0, id="flat-stamps-left-out"),
        # Long stamps the signal does not reach count for neither share: 8 % and 5 % over the 1,000 it reads, 4 % and 2.5 %
        # over all 2,000.
        pytest.param([2.2] * 30 + [2.6] * 50 + [0.0] * 920 + [None] * 1000, [], None, 2.5, id="unread-long-stamps-left-out"),
        pytest.param([], [9.0] * 10, None, 2.5, id="no-long-stamp-holds-the-signal"),
    ],
)
def test_the_engagement_threshold_is_the_nearer_of_2_0_and_2_5_to_trial_2s_share(monkeypatch, held, flat, share, threshold):
    if share is not None:
        _patching(monkeypatch, "_B2_TRIAL_2_ENGAGED_SHARE", share)
    assert subjects_b2._B2_TRIAL_2_ENGAGED_SHARE == (share if share is not None else 3_486 / 70_682)
    assert subjects_b2._b2_engagement_threshold(*_ruled_signal(held, flat)) == threshold
