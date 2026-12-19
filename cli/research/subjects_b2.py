"""B2's subjects beside the frozen `cli/research/subjects.py`, which merges `B2_SUBJECTS` into its registry: the A2 4h
ensemble de-risked on a crowding signal or re-entered on one, every trial after the first with its pre-flight, arm A's
bar alone, and the readings of the liquidation tape, the signals and the re-risk."""

from __future__ import annotations

import math
import operator
import statistics
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import NamedTuple

import polars as pl

from cli.alpha import A2Config, a2_book_returns
from cli.alpha.a1 import _asset_returns, _inverse_vol_weights
from cli.alpha.b1 import book_turnover
from cli.alpha.b2 import (
    B2Config,
    close_grid,
    daily_zscore_grid_feature,
    derisk_scales,
    event_contrast,
    event_contrast_blocks,
    event_contrast_chunked,
    full_long_sizes,
    funding_grid_feature,
    liquidation_hourly_totals,
    net_of_cost,
    oi_log_delta_zscore_grid_feature,
    oi_momentum_zscore_grid_feature,
    oi_zscore_grid_feature,
    per_year_engaged_counts,
    per_year_max_drawdown,
    per_year_positions_differ,
    per_year_turnover,
    ratio_max_signal,
    ratio_zscore_grid_features,
    reentry_counts_per_year,
    reentry_positions,
    scale_positions,
    stationary_bootstrap_blocks,
)
from cli.alpha.errors import AlphaError
from cli.alpha.killbar import a1_kill_bar, net_of_cost_verdict
from cli.backtest.errors import BacktestError
from cli.benchmark.errors import BenchmarkError
from cli.derivatives.funding import PERP_SYMBOLS
from cli.features.derivatives import coverage_by_year, funding_zscore
from cli.features.errors import FeatureError
from cli.portfolio.crossfreq_system import _ffill_btc
from cli.portfolio.record44_legs import benchmark_4h_net_of_cost, calendar_year_slices
from cli.registry.observed import ObservedReader
from cli.research.subject_core import (
    _ASSETS,
    _B2_A2_ARMS,
    _B2_ARM_A_BAR_FLAGS,
    _B2_ARM_A_BAR_KEYS,
    _B2_COST_PER_SIDE,
    _B2_LOOKBACK,
    _DECISIVE_START,
    _N_RESAMPLES,
    PPY_4H,
    Subject,
    SubjectError,
    _b2_over,
    _capturing_union,
)
from cli.validation import ValidationError, max_drawdown, sharpe

# The B2 trial's fixed constants (docs/specs/00128 D4-D6, docs/specs/00129 D5): a change to one is a new trial, never an
# edit here, `_B2_N_TRIALS` aside.
_FROM_2021 = datetime(2021, 1, 1, tzinfo=UTC)
_B2_N_TRIALS = 1  # docs/specs/00133 D4: raised in place until a record or reading of the subject lands


class _B2Inputs(NamedTuple):
    h4_ts: list[datetime]
    h4_prices: dict[str, list[float | None]]
    close: list[datetime]
    arm_a: dict[str, list[float]]
    binperp_funding_z30d: dict[str, list[float | None]]
    scales: dict[str, list[float]]


def _b2_inputs(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None,
    accept_holes: bool,
    *,
    subject: str,
) -> _B2Inputs:
    """Arm A's positions, the funding feature and the scales, and no return of arm B: the pre-run engagement read runs on
    this half alone (docs/specs/00128 D6). `subject` is the name a refusal of the window gives."""
    h4_ts, h4_prices = _capturing_union(reader, dataset, 240, window, as_of, accept_holes)
    _b2_refuse_window(subject, h4_ts, window)
    config = B2Config()
    feature = {}
    for asset in _ASSETS:
        relpath = f"{PERP_SYMBOLS[asset]}/funding.parquet"
        try:
            # Read whole, never windowed: the z-score warms on the prints before the window opens.
            prints = reader.read_series("derivatives-funding", relpath)
            feature[asset] = funding_grid_feature(
                prints["ts"].to_list(), prints["funding_rate"].to_list(), prints["interval_hours"].to_list(), h4_ts, config=config
            )
        except (pl.exceptions.PolarsError, AlphaError, FeatureError) as exc:
            raise SubjectError(f"derivatives-funding/{relpath}: {exc}") from exc
    fed = _ffill_btc(h4_prices)
    arms = [
        a2_book_returns(
            fed,
            config=A2Config(
                lookbacks=lookbacks,
                short="off",
                target_vol=target_vol,
                vol_lookback=_B2_LOOKBACK,
                basket_lookback=_B2_LOOKBACK,
                periods_per_year=PPY_4H,
            ),
        )["asset_positions"]
        for lookbacks, target_vol in _B2_A2_ARMS
    ]
    arm_a = {a: [statistics.mean(arm[a][k] for arm in arms) for k in range(len(h4_ts) - 1)] for a in _ASSETS}
    return _B2Inputs(h4_ts, h4_prices, close_grid(h4_ts), arm_a, feature, derisk_scales(feature, config=config))


def _b2_returns(h4_prices: dict[str, list[float | None]]) -> dict[str, list[float | None]]:
    fed = _ffill_btc(h4_prices)
    return {a: _asset_returns(fed[a]) for a in _ASSETS}


def _b2_slices(series: list[float], h4_ts: list[datetime]) -> dict[str, list[float]]:
    """`calendar_year_slices` drops 2026 itself; 2020 is the window's other partial year."""
    return {year: s for year, s in calendar_year_slices(series, h4_ts).items() if year != "2020"}


def _b2_refuse_window(subject: str, h4_ts: list[datetime], window: tuple[str, str] | None) -> None:
    """The refusals `a1_kill_bar` and `net_of_cost_verdict` make of a window too short for them or lying in partial years,
    raised before the arms are built, in the window's terms."""
    close = close_grid(h4_ts)
    from_2021 = sum(t >= _FROM_2021 for t in close)
    if len(close) < _DECISIVE_START + 2:
        raise SubjectError(
            f"{_b2_over(subject, window)}: it holds {len(close)} return indices, and the kill bar's decisive window opens at index "
            f"{_DECISIVE_START} and needs 2"
        )
    if from_2021 < 2:
        raise SubjectError(
            f"{_b2_over(subject, window)}: {from_2021} of its return indices close at or after 2021-01-01T00:00Z, and the from-2021 "
            "head-to-head needs 2"
        )
    if not _b2_slices([0.0] * len(close), h4_ts):
        raise SubjectError(
            f"{_b2_over(subject, window)}: none of its return indices closes in a calendar year the worst-slice leg reads, partial "
            "years left out"
        )


def _b2_arm_a_bar(inputs: _B2Inputs, *, n_trials: int) -> dict:
    """Arm A's headline bar, the instrument check of docs/specs/00128 D6."""
    cost = _B2_COST_PER_SIDE
    returns = _b2_returns(inputs.h4_prices)
    net_a = net_of_cost(inputs.arm_a, returns, cost_per_side=cost)
    net_a_x15 = net_of_cost(inputs.arm_a, returns, cost_per_side=1.5 * cost)
    bench = benchmark_4h_net_of_cost(inputs.h4_prices, cost_per_side=cost)
    return a1_kill_bar(
        net_a,
        bench,
        n_trials=n_trials,
        var_trials=0.0,
        mean_block=30,
        seed=42,
        cost_stressed_returns=net_a_x15,
        regime_slices=_b2_slices(net_a, inputs.h4_ts),
        benchmark_slices=_b2_slices(bench, inputs.h4_ts),
        decisive_start=_DECISIVE_START,
        n_resamples=_N_RESAMPLES,
    )


def _b2_build(
    subject: str,
    compute: Callable[[_B2Inputs], dict],
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None,
    accept_holes: bool,
    **costs,
) -> dict:
    """Reads nothing past `_b2_inputs`, whose block the basis test pins as the trial's."""
    try:
        return compute(_b2_inputs(reader, dataset, window, as_of, accept_holes, subject=subject), **costs)
    except (AlphaError, BacktestError, BenchmarkError, FeatureError, ValidationError) as exc:
        # `_b2_inputs` names a funding file's errors; any other a compute package raises, a bad close included, is named
        # as the window's.
        raise SubjectError(f"{_b2_over(subject, window)}: {exc}") from exc


def _build_b2_funding_derisk(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    return _b2_build("b2-funding-derisk", _b2_metrics, reader, dataset, window, as_of, accept_holes)


def _b2_arm_a_bar_metrics(inputs: _B2Inputs) -> dict:
    # 1, the count reading 1 was kept at: `_B2_N_TRIALS` moving never moves that landed reading's replay.
    bar = _b2_arm_a_bar(inputs, n_trials=1)
    return {key: int(bar[key]) if key in _B2_ARM_A_BAR_FLAGS else bar[key] for key in sorted(_B2_ARM_A_BAR_KEYS)}


def _build_b2_arm_a_bar(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    return _b2_build("b2-arm-a-bar", _b2_arm_a_bar_metrics, reader, dataset, window, as_of, accept_holes)


def _b2_metrics(inputs: _B2Inputs) -> dict:
    arm_a, scales, close = inputs.arm_a, inputs.scales, inputs.close
    arm_b = scale_positions(arm_a, scales)
    cost = _B2_COST_PER_SIDE
    returns = _b2_returns(inputs.h4_prices)
    net_a = net_of_cost(arm_a, returns, cost_per_side=cost)
    net_b = net_of_cost(arm_b, returns, cost_per_side=cost)
    net_b_x15 = net_of_cost(arm_b, returns, cost_per_side=1.5 * cost)
    bench = benchmark_4h_net_of_cost(inputs.h4_prices, cost_per_side=cost)
    slices_b, slices_bench = _b2_slices(net_b, inputs.h4_ts), _b2_slices(bench, inputs.h4_ts)
    k21 = next((k for k, t in enumerate(close) if t >= _FROM_2021), len(close))
    drawdown_b = max_drawdown(net_b[k21:])
    drawdown_a = max_drawdown(net_a[k21:])
    if drawdown_a == 0:
        raise ValidationError("arm A never draws down from 2021-01-01T00:00Z, so max_drawdown_reduction_pct divides by zero")
    grid = {
        (block, seed): a1_kill_bar(
            net_b,
            bench,
            n_trials=_B2_N_TRIALS,
            var_trials=0.0,
            mean_block=block,
            seed=seed,
            cost_stressed_returns=net_b_x15,
            regime_slices=slices_b,
            benchmark_slices=slices_bench,
            decisive_start=_DECISIVE_START,
            n_resamples=_N_RESAMPLES,
        )
        for block in (30, 102)
        for seed in (42, 7, 1234)
    }
    headline = grid[(30, 42)]
    head_to_head = {}
    for label, start in (("full", 0), ("2021", k21)):
        verdict = net_of_cost_verdict(net_b[start:], net_a[start:], mean_block=30, seed=42, n_resamples=_N_RESAMPLES)
        head_to_head[f"head_to_head_mean_outperf_{label}"] = verdict["mean_outperformance"]
        head_to_head[f"head_to_head_spa_p_{label}"] = verdict["spa_p_value"]
    positions_differ = per_year_positions_differ(arm_a, arm_b, close)
    return {
        "ann_sharpe_noc": sharpe(net_b, periods_per_year=PPY_4H),
        "ann_sharpe_noc_decisive": sharpe(net_b[_DECISIVE_START:], periods_per_year=PPY_4H),
        "per_period_sharpe_4h": sharpe(net_b),
        "arm_a_ann_sharpe_noc": sharpe(net_a, periods_per_year=PPY_4H),
        "arm_a_ann_sharpe_noc_decisive": sharpe(net_a[_DECISIVE_START:], periods_per_year=PPY_4H),
        "benchmark_ann_sharpe_noc": sharpe(bench, periods_per_year=PPY_4H),
        "benchmark_ann_sharpe_noc_decisive": sharpe(bench[_DECISIVE_START:], periods_per_year=PPY_4H),
        "dsr_corrected": headline["dsr"],
        "dsr_pass": int(headline["dsr_pass"]),
        "spa_pass": int(headline["spa_pass"]),
        "spa_p_full": headline["spa_p_value_full"],
        "cost_stress_pass": int(headline["cost_stress_pass"]),
        "worst_slice_relative_pass": int(headline["worst_slice_pass"]),
        "passes": int(headline["passes"]),
        "decisive_start": _DECISIVE_START,
        "n_resamples": _N_RESAMPLES,
        "arm_a_passes": int(_b2_arm_a_bar(inputs, n_trials=_B2_N_TRIALS)["passes"]),
        **{f"spa_p_decisive_b{block}_s{seed}": result["spa_p_value"] for (block, seed), result in grid.items()},
        **head_to_head,
        "max_drawdown": drawdown_b,
        "arm_a_max_drawdown": drawdown_a,
        "max_drawdown_reduction_pct": 100 * (drawdown_a - drawdown_b) / drawdown_a,
        "turnover_a": book_turnover(arm_a),
        "turnover_b": book_turnover(arm_b),
        "stamps_positions_differ": sum(positions_differ.values()),
        "engaged_per_year": per_year_engaged_counts(arm_a, scales, close),
        "positions_differ_per_year": positions_differ,
        "turnover_a_per_year": per_year_turnover(arm_a, close),
        "turnover_b_per_year": per_year_turnover(arm_b, close),
        "max_drawdown_per_year": per_year_max_drawdown(net_b, close),
        "arm_a_max_drawdown_per_year": per_year_max_drawdown(net_a, close),
        "binperp_funding_z30d_coverage": {
            asset: {str(year): [c.non_null, c.total] for year, c in coverage_by_year(close, feature).items()}
            for asset, feature in inputs.binperp_funding_z30d.items()
        },
    }


# docs/specs/00128 D7's metric keys.
_B2_METRIC_KEYS = frozenset(
    {
        "ann_sharpe_noc",
        "ann_sharpe_noc_decisive",
        "per_period_sharpe_4h",
        "arm_a_ann_sharpe_noc",
        "arm_a_ann_sharpe_noc_decisive",
        "benchmark_ann_sharpe_noc",
        "benchmark_ann_sharpe_noc_decisive",
        "dsr_corrected",
        "dsr_pass",
        "spa_pass",
        "spa_p_full",
        "cost_stress_pass",
        "worst_slice_relative_pass",
        "passes",
        "decisive_start",
        "n_resamples",
        "arm_a_passes",
        "spa_p_decisive_b30_s42",
        "spa_p_decisive_b30_s7",
        "spa_p_decisive_b30_s1234",
        "spa_p_decisive_b102_s42",
        "spa_p_decisive_b102_s7",
        "spa_p_decisive_b102_s1234",
        "head_to_head_mean_outperf_full",
        "head_to_head_spa_p_full",
        "head_to_head_mean_outperf_2021",
        "head_to_head_spa_p_2021",
        "max_drawdown",
        "arm_a_max_drawdown",
        "max_drawdown_reduction_pct",
        "turnover_a",
        "turnover_b",
        "stamps_positions_differ",
        "engaged_per_year",
        "positions_differ_per_year",
        "turnover_a_per_year",
        "turnover_b_per_year",
        "max_drawdown_per_year",
        "arm_a_max_drawdown_per_year",
        "binperp_funding_z30d_coverage",
    }
)


# docs/specs/00128 D6's matrix plus the two instrument findings its metrics show (docs/specs/00129 D4): a change to it is a
# new spec and a new trial, never an edit here.
def _b2_verdict(m: dict) -> str | None:
    if not m["arm_a_passes"] or not any(m["engaged_per_year"].values()):
        return None
    if not m["passes"]:
        return "reject"
    if m["head_to_head_mean_outperf_2021"] > 0 and m["max_drawdown_reduction_pct"] > 1e-6:
        return "adopt" if m["head_to_head_spa_p_2021"] < 0.05 else "park"
    return "reject"


# docs/specs/00137 D5, D9: spec 00128's trial on a frozen set's full history, 2020 a slice — the bars call
# `calendar_year_slices`, never trial 1's `_b2_slices`.
_B2_FULL_N_TRIALS = 1  # docs/specs/00137 D10: fixed by the spec's hash; a different count is a new subject, never this one raised


def _b2_full_arm_a_bar(inputs: _B2Inputs, *, cost_per_side: float = _B2_COST_PER_SIDE) -> tuple[dict, list[float], list[float]]:
    cost = cost_per_side
    returns = _b2_returns(inputs.h4_prices)
    net_a = net_of_cost(inputs.arm_a, returns, cost_per_side=cost)
    net_a_x15 = net_of_cost(inputs.arm_a, returns, cost_per_side=1.5 * cost)
    bench = benchmark_4h_net_of_cost(inputs.h4_prices, cost_per_side=cost)
    bar = a1_kill_bar(
        net_a,
        bench,
        n_trials=_B2_FULL_N_TRIALS,
        var_trials=0.0,
        mean_block=30,
        seed=42,
        cost_stressed_returns=net_a_x15,
        regime_slices=calendar_year_slices(net_a, inputs.h4_ts),
        benchmark_slices=calendar_year_slices(bench, inputs.h4_ts),
        decisive_start=_DECISIVE_START,
        n_resamples=_N_RESAMPLES,
    )
    return bar, net_a, bench


def _b2_full_engagement(inputs: _B2Inputs) -> dict:
    arm_a, scales, close = inputs.arm_a, inputs.scales, inputs.close
    return {
        "engaged_per_asset": {a: sum(p > 0 and s < 1 for p, s in zip(arm_a[a], scales[a])) for a in _ASSETS},
        "engaged_per_year": per_year_engaged_counts(arm_a, scales, close),
        "binperp_funding_z30d_coverage": {
            asset: {str(year): [c.non_null, c.total] for year, c in coverage_by_year(close, feature).items()}
            for asset, feature in inputs.binperp_funding_z30d.items()
        },
    }


def _b2_full_metrics(inputs: _B2Inputs, *, cost_per_side: float = _B2_COST_PER_SIDE) -> dict:
    arm_a, scales, close = inputs.arm_a, inputs.scales, inputs.close
    arm_b = scale_positions(arm_a, scales)
    cost = cost_per_side
    returns = _b2_returns(inputs.h4_prices)
    net_a = net_of_cost(arm_a, returns, cost_per_side=cost)
    net_b = net_of_cost(arm_b, returns, cost_per_side=cost)
    net_b_x15 = net_of_cost(arm_b, returns, cost_per_side=1.5 * cost)
    bench = benchmark_4h_net_of_cost(inputs.h4_prices, cost_per_side=cost)
    slices_b, slices_bench = calendar_year_slices(net_b, inputs.h4_ts), calendar_year_slices(bench, inputs.h4_ts)
    k21 = next((k for k, t in enumerate(close) if t >= _FROM_2021), len(close))
    drawdown_b = max_drawdown(net_b[k21:])
    drawdown_a = max_drawdown(net_a[k21:])
    if drawdown_a == 0:
        raise ValidationError("arm A never draws down from 2021-01-01T00:00Z, so max_drawdown_reduction_pct divides by zero")
    grid = {
        (block, seed): a1_kill_bar(
            net_b,
            bench,
            n_trials=_B2_FULL_N_TRIALS,
            var_trials=0.0,
            mean_block=block,
            seed=seed,
            cost_stressed_returns=net_b_x15,
            regime_slices=slices_b,
            benchmark_slices=slices_bench,
            decisive_start=_DECISIVE_START,
            n_resamples=_N_RESAMPLES,
        )
        for block in (30, 102)
        for seed in (42, 7, 1234)
    }
    headline = grid[(30, 42)]
    head_to_head = {}
    for label, start in (("full", 0), ("2021", k21)):
        verdict = net_of_cost_verdict(net_b[start:], net_a[start:], mean_block=30, seed=42, n_resamples=_N_RESAMPLES)
        head_to_head[f"head_to_head_mean_outperf_{label}"] = verdict["mean_outperformance"]
        head_to_head[f"head_to_head_spa_p_{label}"] = verdict["spa_p_value"]
    positions_differ = per_year_positions_differ(arm_a, arm_b, close)
    engagement = _b2_full_engagement(inputs)
    return {
        "ann_sharpe_noc": sharpe(net_b, periods_per_year=PPY_4H),
        "ann_sharpe_noc_decisive": sharpe(net_b[_DECISIVE_START:], periods_per_year=PPY_4H),
        "per_period_sharpe_4h": sharpe(net_b),
        "arm_a_ann_sharpe_noc": sharpe(net_a, periods_per_year=PPY_4H),
        "arm_a_ann_sharpe_noc_decisive": sharpe(net_a[_DECISIVE_START:], periods_per_year=PPY_4H),
        "benchmark_ann_sharpe_noc": sharpe(bench, periods_per_year=PPY_4H),
        "benchmark_ann_sharpe_noc_decisive": sharpe(bench[_DECISIVE_START:], periods_per_year=PPY_4H),
        "dsr_corrected": headline["dsr"],
        "dsr_pass": int(headline["dsr_pass"]),
        "spa_pass": int(headline["spa_pass"]),
        "spa_p_full": headline["spa_p_value_full"],
        "cost_stress_pass": int(headline["cost_stress_pass"]),
        "worst_slice_relative_pass": int(headline["worst_slice_pass"]),
        "passes": int(headline["passes"]),
        "decisive_start": _DECISIVE_START,
        "n_resamples": _N_RESAMPLES,
        "arm_a_passes": int(_b2_full_arm_a_bar(inputs, cost_per_side=cost_per_side)[0]["passes"]),
        **{f"spa_p_decisive_b{block}_s{seed}": result["spa_p_value"] for (block, seed), result in grid.items()},
        **head_to_head,
        "max_drawdown": drawdown_b,
        "arm_a_max_drawdown": drawdown_a,
        "max_drawdown_reduction_pct": 100 * (drawdown_a - drawdown_b) / drawdown_a,
        "turnover_a": book_turnover(arm_a),
        "turnover_b": book_turnover(arm_b),
        "stamps_positions_differ": sum(positions_differ.values()),
        "engaged_per_year": engagement["engaged_per_year"],
        "positions_differ_per_year": positions_differ,
        "turnover_a_per_year": per_year_turnover(arm_a, close),
        "turnover_b_per_year": per_year_turnover(arm_b, close),
        "max_drawdown_per_year": per_year_max_drawdown(net_b, close),
        "arm_a_max_drawdown_per_year": per_year_max_drawdown(net_a, close),
        "binperp_funding_z30d_coverage": engagement["binperp_funding_z30d_coverage"],
    }


def _b2_full_preflight_metrics(inputs: _B2Inputs) -> dict:
    """Arm A's anchors and bar and the engagement (docs/specs/00137 D7): no position or return of arm B."""
    bar, net_a, bench = _b2_full_arm_a_bar(inputs)
    turnover_a = book_turnover(inputs.arm_a)
    return {
        "arm_a_ann_sharpe_noc": sharpe(net_a, periods_per_year=PPY_4H),
        "arm_a_ann_sharpe_noc_decisive": sharpe(net_a[_DECISIVE_START:], periods_per_year=PPY_4H),
        "arm_a_max_drawdown_full": max_drawdown(net_a),
        "turnover_a": turnover_a,
        "arm_a_spot_drag_pct_yr": turnover_a / len(inputs.close) * _B2_COST_PER_SIDE * PPY_4H,
        "benchmark_ann_sharpe_noc": sharpe(bench, periods_per_year=PPY_4H),
        "benchmark_ann_sharpe_noc_decisive": sharpe(bench[_DECISIVE_START:], periods_per_year=PPY_4H),
        **{key: int(bar[key]) if key in _B2_ARM_A_BAR_FLAGS else bar[key] for key in sorted(_B2_ARM_A_BAR_KEYS)},
        **_b2_full_engagement(inputs),
    }


def _b2_full_build(
    subject: str,
    compute: Callable[[_B2Inputs], dict],
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None,
    accept_holes: bool,
    **costs,
) -> dict:
    if as_of is not None:
        raise SubjectError(
            f"{subject} evaluates a frozen set's 4h series, never the rolling dataset as of a day: drop --as-of and pass a "
            "frozen --dataset"
        )
    return _b2_build(subject, compute, reader, dataset, window, None, accept_holes, **costs)


def _build_b2_funding_derisk_full(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
    *,
    cost_per_side: float = _B2_COST_PER_SIDE,
) -> dict:
    return _b2_full_build(
        "b2-funding-derisk-full", _b2_full_metrics, reader, dataset, window, as_of, accept_holes, cost_per_side=cost_per_side
    )


def _build_b2_funding_derisk_full_preflight(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    return _b2_full_build(
        "b2-funding-derisk-full-preflight", _b2_full_preflight_metrics, reader, dataset, window, as_of, accept_holes
    )


# docs/specs/00137 D9's keys of the pre-flight.
_B2_FULL_PREFLIGHT_KEYS = _B2_ARM_A_BAR_KEYS | {
    "arm_a_ann_sharpe_noc",
    "arm_a_ann_sharpe_noc_decisive",
    "arm_a_max_drawdown_full",
    "turnover_a",
    "arm_a_spot_drag_pct_yr",
    "benchmark_ann_sharpe_noc",
    "benchmark_ann_sharpe_noc_decisive",
    "engaged_per_asset",
    "engaged_per_year",
    "binperp_funding_z30d_coverage",
}


# docs/specs/00138 D3-D10: B2's trials 3-5, spec 00128's half-scale de-risk on three signals of their own, each on a frozen
# set's full history with trial 2's bars.
_B2_OI_N_TRIALS = 2  # docs/specs/00138 D8: each count fixed by the spec's hash; a different one is a new subject
_B2_RATIO_N_TRIALS = 3
_B2_LIQ_N_TRIALS = 4
_B2_OI_THRESHOLD = 2.5
_B2_RATIO_THRESHOLD = 2.5
_B2_LIQ_SET = "liquidations-daily"
# Spec 00137's measured basis: trial 2's engaged long asset-stamps over those where its funding z-score is defined.
_B2_TRIAL_2_ENGAGED_SHARE = 3_486 / 70_682
_B2_RATIO_COLUMNS = (
    "count_toptrader_long_short_ratio",
    "sum_toptrader_long_short_ratio",
    "count_long_short_ratio",
    "sum_taker_long_short_vol_ratio",
)


class _B2OverlayInputs(NamedTuple):
    h4_ts: list[datetime]
    h4_prices: dict[str, list[float | None]]
    close: list[datetime]
    arm_a: dict[str, list[float]]
    signal: dict[str, list[float | None]]
    scales: dict[str, list[float]]
    threshold: float


def _b2_oi_signal(reader: ObservedReader, h4_ts: list[datetime]) -> dict[str, list[float | None]]:
    signal = {}
    for asset in _ASSETS:
        relpath = f"{PERP_SYMBOLS[asset]}/oi.parquet"
        try:
            rows = reader.read_series("derivatives-oi", relpath)
            signal[asset] = oi_zscore_grid_feature(rows["ts"].to_list(), rows["sum_open_interest"].to_list(), h4_ts)
        except (pl.exceptions.PolarsError, AlphaError, FeatureError) as exc:
            raise SubjectError(f"derivatives-oi/{relpath}: {exc}") from exc
    return signal


def _b2_ratio_signal(reader: ObservedReader, h4_ts: list[datetime]) -> dict[str, list[float | None]]:
    signal = {}
    for asset in _ASSETS:
        relpath = f"{PERP_SYMBOLS[asset]}/oi.parquet"
        try:
            rows = reader.read_series("derivatives-oi", relpath)
            ratios = {column: rows[column].to_list() for column in _B2_RATIO_COLUMNS}
            signal[asset] = ratio_max_signal(ratio_zscore_grid_features(rows["ts"].to_list(), ratios, h4_ts))
        except (pl.exceptions.PolarsError, AlphaError, FeatureError) as exc:
            raise SubjectError(f"derivatives-oi/{relpath}: {exc}") from exc
    return signal


def _b2_liq_signal(reader: ObservedReader, h4_ts: list[datetime]) -> dict[str, list[float | None]]:
    """The long side's daily notional, the side a long-only book's de-risk reads (docs/specs/00138 D6)."""
    signal = {}
    for asset in _ASSETS:
        relpath = f"{asset}/daily.parquet"
        try:
            rows = reader.read_series(_B2_LIQ_SET, relpath)
            signal[asset] = daily_zscore_grid_feature(rows["ts"].to_list(), rows["long_usd"].to_list(), h4_ts)
        except (pl.exceptions.PolarsError, AlphaError, FeatureError) as exc:
            raise SubjectError(f"{_B2_LIQ_SET}/{relpath}: {exc}") from exc
    return signal


def _b2_engagement_threshold(signal: dict[str, list[float | None]], arm_a: dict[str, list[float]]) -> float:
    """Of spec 00128's two thresholds, the one whose share of arm A's long asset-stamps where the signal is defined the
    signal exceeds lies nearer trial 2's share, 2.5 on a tie or where no long stamp holds the signal (docs/specs/00138
    D3)."""
    held = [z for a in _ASSETS for p, z in zip(arm_a[a], signal[a]) if p > 0 and z is not None]
    if not held:
        return 2.5
    return min((2.5, 2.0), key=lambda t: abs(sum(z > t for z in held) / len(held) - _B2_TRIAL_2_ENGAGED_SHARE))


def _b2_overlay_inputs(
    subject: str,
    read_signal: Callable[[ObservedReader, list[datetime]], dict[str, list[float | None]]],
    threshold: float | Callable[[dict[str, list[float | None]], dict[str, list[float]]], float],
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    accept_holes: bool,
) -> _B2OverlayInputs:
    """Arm A's positions, the signal and its scales, and no return of arm B: the pre-flight reads this half alone."""
    h4_ts, h4_prices = _capturing_union(reader, dataset, 240, window, None, accept_holes)
    close = close_grid(h4_ts)
    if len(close) < _DECISIVE_START + 2:
        raise SubjectError(
            f"{_b2_over(subject, window)}: it holds {len(close)} return indices, and the kill bar's decisive window opens at index "
            f"{_DECISIVE_START} and needs 2"
        )
    if not calendar_year_slices([0.0] * len(close), h4_ts):
        raise SubjectError(
            f"{_b2_over(subject, window)}: none of its return indices closes in a calendar year the worst-slice leg reads, the "
            "stub years left out"
        )
    signal = read_signal(reader, h4_ts)
    # `_b2_inputs`' arm A, built here because that half also reads the funding set.
    fed = _ffill_btc(h4_prices)
    arms = [
        a2_book_returns(
            fed,
            config=A2Config(
                lookbacks=lookbacks,
                short="off",
                target_vol=target_vol,
                vol_lookback=_B2_LOOKBACK,
                basket_lookback=_B2_LOOKBACK,
                periods_per_year=PPY_4H,
            ),
        )["asset_positions"]
        for lookbacks, target_vol in _B2_A2_ARMS
    ]
    arm_a = {a: [statistics.mean(arm[a][k] for arm in arms) for k in range(len(h4_ts) - 1)] for a in _ASSETS}
    if callable(threshold):
        threshold = threshold(signal, arm_a)
    scales = derisk_scales(signal, config=B2Config(z_threshold=threshold))
    return _B2OverlayInputs(h4_ts, h4_prices, close, arm_a, signal, scales, threshold)


def _b2_overlay_start(inputs: _B2OverlayInputs) -> int:
    """The first return index at which every asset's signal is defined, the length when none is (docs/specs/00138 D8)."""
    signal = inputs.signal
    return next((k for k in range(len(inputs.close)) if all(signal[a][k] is not None for a in _ASSETS)), len(inputs.close))


def _b2_overlay_arm_a_bar(
    inputs: _B2OverlayInputs, *, n_trials: int, cost_per_side: float = _B2_COST_PER_SIDE
) -> tuple[dict, list[float], list[float]]:
    cost = cost_per_side
    returns = _b2_returns(inputs.h4_prices)
    net_a = net_of_cost(inputs.arm_a, returns, cost_per_side=cost)
    net_a_x15 = net_of_cost(inputs.arm_a, returns, cost_per_side=1.5 * cost)
    bench = benchmark_4h_net_of_cost(inputs.h4_prices, cost_per_side=cost)
    bar = a1_kill_bar(
        net_a,
        bench,
        n_trials=n_trials,
        var_trials=0.0,
        mean_block=30,
        seed=42,
        cost_stressed_returns=net_a_x15,
        regime_slices=calendar_year_slices(net_a, inputs.h4_ts),
        benchmark_slices=calendar_year_slices(bench, inputs.h4_ts),
        decisive_start=_DECISIVE_START,
        n_resamples=_N_RESAMPLES,
    )
    return bar, net_a, bench


def _b2_overlay_engagement(inputs: _B2OverlayInputs, signal_key: str) -> dict:
    arm_a, scales, close = inputs.arm_a, inputs.scales, inputs.close
    return {
        "engaged_per_asset": {a: sum(p > 0 and s < 1 for p, s in zip(arm_a[a], scales[a])) for a in _ASSETS},
        "engaged_per_year": per_year_engaged_counts(arm_a, scales, close),
        f"{signal_key}_coverage": {
            asset: {str(year): [c.non_null, c.total] for year, c in coverage_by_year(close, values).items()}
            for asset, values in inputs.signal.items()
        },
        "primary_returns": len(close) - _b2_overlay_start(inputs),
        "threshold": inputs.threshold,
    }


def _b2_overlay_metrics(
    inputs: _B2OverlayInputs, *, signal_key: str, n_trials: int, cost_per_side: float = _B2_COST_PER_SIDE
) -> dict:
    arm_a, scales, close = inputs.arm_a, inputs.scales, inputs.close
    start = _b2_overlay_start(inputs)
    if len(close) - start < 2:
        raise ValidationError(
            f"{len(close) - start} of its return indices carry every asset's {signal_key}, and the head-to-head from the "
            "signal's own start needs 2"
        )
    arm_b = scale_positions(arm_a, scales)
    cost = cost_per_side
    returns = _b2_returns(inputs.h4_prices)
    net_a = net_of_cost(arm_a, returns, cost_per_side=cost)
    net_b = net_of_cost(arm_b, returns, cost_per_side=cost)
    net_b_x15 = net_of_cost(arm_b, returns, cost_per_side=1.5 * cost)
    bench = benchmark_4h_net_of_cost(inputs.h4_prices, cost_per_side=cost)
    slices_b, slices_bench = calendar_year_slices(net_b, inputs.h4_ts), calendar_year_slices(bench, inputs.h4_ts)
    drawdown_b = max_drawdown(net_b[start:])
    drawdown_a = max_drawdown(net_a[start:])
    if drawdown_a == 0:
        raise ValidationError("arm A never draws down from the signal's own start, so max_drawdown_reduction_pct divides by zero")
    grid = {
        (block, seed): a1_kill_bar(
            net_b,
            bench,
            n_trials=n_trials,
            var_trials=0.0,
            mean_block=block,
            seed=seed,
            cost_stressed_returns=net_b_x15,
            regime_slices=slices_b,
            benchmark_slices=slices_bench,
            decisive_start=_DECISIVE_START,
            n_resamples=_N_RESAMPLES,
        )
        for block in (30, 102)
        for seed in (42, 7, 1234)
    }
    headline = grid[(30, 42)]
    head_to_head = {}
    for label, first in (("full", 0), ("primary", start)):
        verdict = net_of_cost_verdict(net_b[first:], net_a[first:], mean_block=30, seed=42, n_resamples=_N_RESAMPLES)
        head_to_head[f"head_to_head_mean_outperf_{label}"] = verdict["mean_outperformance"]
        head_to_head[f"head_to_head_spa_p_{label}"] = verdict["spa_p_value"]
    positions_differ = per_year_positions_differ(arm_a, arm_b, close)
    engagement = _b2_overlay_engagement(inputs, signal_key)
    del engagement["engaged_per_asset"]
    return {
        "ann_sharpe_noc": sharpe(net_b, periods_per_year=PPY_4H),
        "ann_sharpe_noc_decisive": sharpe(net_b[_DECISIVE_START:], periods_per_year=PPY_4H),
        "per_period_sharpe_4h": sharpe(net_b),
        "arm_a_ann_sharpe_noc": sharpe(net_a, periods_per_year=PPY_4H),
        "arm_a_ann_sharpe_noc_decisive": sharpe(net_a[_DECISIVE_START:], periods_per_year=PPY_4H),
        "benchmark_ann_sharpe_noc": sharpe(bench, periods_per_year=PPY_4H),
        "benchmark_ann_sharpe_noc_decisive": sharpe(bench[_DECISIVE_START:], periods_per_year=PPY_4H),
        "dsr_corrected": headline["dsr"],
        "dsr_pass": int(headline["dsr_pass"]),
        "spa_pass": int(headline["spa_pass"]),
        "spa_p_full": headline["spa_p_value_full"],
        "cost_stress_pass": int(headline["cost_stress_pass"]),
        "worst_slice_relative_pass": int(headline["worst_slice_pass"]),
        "passes": int(headline["passes"]),
        "decisive_start": _DECISIVE_START,
        "n_resamples": _N_RESAMPLES,
        "arm_a_passes": int(_b2_overlay_arm_a_bar(inputs, n_trials=n_trials, cost_per_side=cost_per_side)[0]["passes"]),
        **{f"spa_p_decisive_b{block}_s{seed}": result["spa_p_value"] for (block, seed), result in grid.items()},
        **head_to_head,
        "max_drawdown": drawdown_b,
        "arm_a_max_drawdown": drawdown_a,
        "max_drawdown_reduction_pct": 100 * (drawdown_a - drawdown_b) / drawdown_a,
        "turnover_a": book_turnover(arm_a),
        "turnover_b": book_turnover(arm_b),
        "stamps_positions_differ": sum(positions_differ.values()),
        "positions_differ_per_year": positions_differ,
        "turnover_a_per_year": per_year_turnover(arm_a, close),
        "turnover_b_per_year": per_year_turnover(arm_b, close),
        "max_drawdown_per_year": per_year_max_drawdown(net_b, close),
        "arm_a_max_drawdown_per_year": per_year_max_drawdown(net_a, close),
        **engagement,
    }


def _b2_overlay_preflight_metrics(inputs: _B2OverlayInputs, *, signal_key: str, n_trials: int) -> dict:
    """Arm A's anchors and bar and the engagement (docs/specs/00138 D9): no position or return of arm B."""
    bar, net_a, bench = _b2_overlay_arm_a_bar(inputs, n_trials=n_trials)
    turnover_a = book_turnover(inputs.arm_a)
    return {
        "arm_a_ann_sharpe_noc": sharpe(net_a, periods_per_year=PPY_4H),
        "arm_a_ann_sharpe_noc_decisive": sharpe(net_a[_DECISIVE_START:], periods_per_year=PPY_4H),
        "arm_a_max_drawdown_full": max_drawdown(net_a),
        "turnover_a": turnover_a,
        "arm_a_spot_drag_pct_yr": turnover_a / len(inputs.close) * _B2_COST_PER_SIDE * PPY_4H,
        "benchmark_ann_sharpe_noc": sharpe(bench, periods_per_year=PPY_4H),
        "benchmark_ann_sharpe_noc_decisive": sharpe(bench[_DECISIVE_START:], periods_per_year=PPY_4H),
        **{key: int(bar[key]) if key in _B2_ARM_A_BAR_FLAGS else bar[key] for key in sorted(_B2_ARM_A_BAR_KEYS)},
        **_b2_overlay_engagement(inputs, signal_key),
    }


def _b2_overlay_build(
    subject: str,
    signal_key: str,
    read_signal: Callable[[ObservedReader, list[datetime]], dict[str, list[float | None]]],
    threshold: float | Callable[[dict[str, list[float | None]], dict[str, list[float]]], float],
    compute: Callable[..., dict],
    n_trials: int,
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None,
    accept_holes: bool,
    **costs,
) -> dict:
    if as_of is not None:
        raise SubjectError(
            f"{subject} evaluates a frozen set's 4h series, never the rolling dataset as of a day: drop --as-of and pass a "
            "frozen --dataset"
        )
    try:
        inputs = _b2_overlay_inputs(subject, read_signal, threshold, reader, dataset, window, accept_holes)
        return compute(inputs, signal_key=signal_key, n_trials=n_trials, **costs)
    except (AlphaError, BacktestError, BenchmarkError, FeatureError, ValidationError) as exc:
        raise SubjectError(f"{_b2_over(subject, window)}: {exc}") from exc


def _build_b2_oi_derisk(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
    *,
    cost_per_side: float = _B2_COST_PER_SIDE,
) -> dict:
    return _b2_overlay_build(
        "b2-oi-derisk",
        "binperp_oi_z30d",
        _b2_oi_signal,
        _B2_OI_THRESHOLD,
        _b2_overlay_metrics,
        _B2_OI_N_TRIALS,
        reader,
        dataset,
        window,
        as_of,
        accept_holes,
        cost_per_side=cost_per_side,
    )


def _build_b2_oi_derisk_preflight(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    return _b2_overlay_build(
        "b2-oi-derisk-preflight",
        "binperp_oi_z30d",
        _b2_oi_signal,
        _B2_OI_THRESHOLD,
        _b2_overlay_preflight_metrics,
        _B2_OI_N_TRIALS,
        reader,
        dataset,
        window,
        as_of,
        accept_holes,
    )


def _build_b2_ratio_derisk(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
    *,
    cost_per_side: float = _B2_COST_PER_SIDE,
) -> dict:
    return _b2_overlay_build(
        "b2-ratio-derisk",
        "binperp_ratio_max_z30d",
        _b2_ratio_signal,
        _B2_RATIO_THRESHOLD,
        _b2_overlay_metrics,
        _B2_RATIO_N_TRIALS,
        reader,
        dataset,
        window,
        as_of,
        accept_holes,
        cost_per_side=cost_per_side,
    )


def _build_b2_ratio_derisk_preflight(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    return _b2_overlay_build(
        "b2-ratio-derisk-preflight",
        "binperp_ratio_max_z30d",
        _b2_ratio_signal,
        _B2_RATIO_THRESHOLD,
        _b2_overlay_preflight_metrics,
        _B2_RATIO_N_TRIALS,
        reader,
        dataset,
        window,
        as_of,
        accept_holes,
    )


def _build_b2_liq_derisk(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
    *,
    cost_per_side: float = _B2_COST_PER_SIDE,
) -> dict:
    return _b2_overlay_build(
        "b2-liq-derisk",
        "binperp_liq_long_z30d",
        _b2_liq_signal,
        _b2_engagement_threshold,
        _b2_overlay_metrics,
        _B2_LIQ_N_TRIALS,
        reader,
        dataset,
        window,
        as_of,
        accept_holes,
        cost_per_side=cost_per_side,
    )


def _build_b2_liq_derisk_preflight(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    return _b2_overlay_build(
        "b2-liq-derisk-preflight",
        "binperp_liq_long_z30d",
        _b2_liq_signal,
        _b2_engagement_threshold,
        _b2_overlay_preflight_metrics,
        _B2_LIQ_N_TRIALS,
        reader,
        dataset,
        window,
        as_of,
        accept_holes,
    )


# docs/specs/00138 D8's matrix, spec 00128's with the head-to-head read from the signal's own start, and the two instrument
# findings its metrics show: a change to it is a new spec and a new trial, never an edit here.
def _b2_overlay_verdict(m: dict) -> str | None:
    if not m["arm_a_passes"] or not any(m["engaged_per_year"].values()):
        return None
    if not m["passes"]:
        return "reject"
    if m["head_to_head_mean_outperf_primary"] > 0 and m["max_drawdown_reduction_pct"] > 1e-6:
        return "adopt" if m["head_to_head_spa_p_primary"] < 0.05 else "park"
    return "reject"


# docs/specs/00138 D9's keys.
def _b2_overlay_metric_keys(signal_key: str) -> frozenset[str]:
    moved = {"head_to_head_mean_outperf_2021", "head_to_head_spa_p_2021", "binperp_funding_z30d_coverage"}
    return (_B2_METRIC_KEYS - moved) | {
        "head_to_head_mean_outperf_primary",
        "head_to_head_spa_p_primary",
        "primary_returns",
        "threshold",
        f"{signal_key}_coverage",
    }


def _b2_overlay_preflight_keys(signal_key: str) -> frozenset[str]:
    return (_B2_FULL_PREFLIGHT_KEYS - {"binperp_funding_z30d_coverage"}) | {
        "primary_returns",
        "threshold",
        f"{signal_key}_coverage",
    }


# docs/specs/00143 D3-D5: B2's trial 8, trial 5's daily long-side liquidation de-risk at the threshold one step up.
_B2_LIQ_Z3_THRESHOLD = 3.0
_B2_LIQ_Z3_N_TRIALS = 7  # docs/specs/00143 D4: fixed by the spec's hash; a different count is a new subject


def _build_b2_liq_z3_derisk(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
    *,
    cost_per_side: float = _B2_COST_PER_SIDE,
) -> dict:
    return _b2_overlay_build(
        "b2-liq-z3-derisk",
        "binperp_liq_long_z30d",
        _b2_liq_signal,
        _B2_LIQ_Z3_THRESHOLD,
        _b2_overlay_metrics,
        _B2_LIQ_Z3_N_TRIALS,
        reader,
        dataset,
        window,
        as_of,
        accept_holes,
        cost_per_side=cost_per_side,
    )


def _build_b2_liq_z3_derisk_preflight(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    return _b2_overlay_build(
        "b2-liq-z3-derisk-preflight",
        "binperp_liq_long_z30d",
        _b2_liq_signal,
        _B2_LIQ_Z3_THRESHOLD,
        _b2_overlay_preflight_metrics,
        _B2_LIQ_Z3_N_TRIALS,
        reader,
        dataset,
        window,
        as_of,
        accept_holes,
    )


# docs/specs/00139 D3-D6: B2's trials 6-7.
_B2_LIQ_REENTRY_THRESHOLD = 2.5
_B2_LIQ_REENTRY_HOLD = 1
_B2_LIQ_REENTRY_N_TRIALS = 5  # docs/specs/00139 D5: each count fixed by the spec's hash; a different one is a new subject
_B2_FUNDING_REENTRY_THRESHOLD = -2.0
_B2_FUNDING_REENTRY_HOLD = 6
_B2_FUNDING_REENTRY_N_TRIALS = 6


class _B2ReentryInputs(NamedTuple):
    h4_ts: list[datetime]
    h4_prices: dict[str, list[float | None]]
    close: list[datetime]
    arm_a: dict[str, list[float]]
    signal: dict[str, list[float | None]]
    full_long: dict[str, list[float]]
    arm_b: dict[str, list[float]]
    threshold: float


def _b2_funding_signal(reader: ObservedReader, h4_ts: list[datetime]) -> dict[str, list[float | None]]:
    """Trial 2's funding z-score, `_b2_inputs`' own loop, read whole (docs/specs/00139 D4)."""
    config = B2Config()
    signal = {}
    for asset in _ASSETS:
        relpath = f"{PERP_SYMBOLS[asset]}/funding.parquet"
        try:
            prints = reader.read_series("derivatives-funding", relpath)
            signal[asset] = funding_grid_feature(
                prints["ts"].to_list(), prints["funding_rate"].to_list(), prints["interval_hours"].to_list(), h4_ts, config=config
            )
        except (pl.exceptions.PolarsError, AlphaError, FeatureError) as exc:
            raise SubjectError(f"derivatives-funding/{relpath}: {exc}") from exc
    return signal


def _b2_reentry_inputs(
    subject: str,
    read_signal: Callable[[ObservedReader, list[datetime]], dict[str, list[float | None]]],
    fire: Callable[[float, float], bool],
    hold: int,
    threshold: float,
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    accept_holes: bool,
) -> _B2ReentryInputs:
    """No return of either arm: the pre-flight reads this half alone."""
    h4_ts, h4_prices = _capturing_union(reader, dataset, 240, window, None, accept_holes)
    close = close_grid(h4_ts)
    if len(close) < _DECISIVE_START + 2:
        raise SubjectError(
            f"{_b2_over(subject, window)}: it holds {len(close)} return indices, and the kill bar's decisive window opens at index "
            f"{_DECISIVE_START} and needs 2"
        )
    if not calendar_year_slices([0.0] * len(close), h4_ts):
        raise SubjectError(
            f"{_b2_over(subject, window)}: none of its return indices closes in a calendar year the worst-slice leg reads, the "
            "stub years left out"
        )
    signal = read_signal(reader, h4_ts)
    # `_b2_overlay_inputs`' arm A, its books kept for the levels the full-long size reads.
    fed = _ffill_btc(h4_prices)
    books = [
        a2_book_returns(
            fed,
            config=A2Config(
                lookbacks=lookbacks,
                short="off",
                target_vol=target_vol,
                vol_lookback=_B2_LOOKBACK,
                basket_lookback=_B2_LOOKBACK,
                periods_per_year=PPY_4H,
            ),
        )
        for lookbacks, target_vol in _B2_A2_ARMS
    ]
    arm_a = {a: [statistics.mean(book["asset_positions"][a][k] for book in books) for k in range(len(h4_ts) - 1)] for a in _ASSETS}
    weights = _inverse_vol_weights(fed, lookback=_B2_LOOKBACK)
    full_long = full_long_sizes(weights, [book["vol_target_positions"] for book in books], _ASSETS)
    fires = {a: [z is not None and fire(z, threshold) for z in signal[a]] for a in _ASSETS}
    arm_b = reentry_positions(arm_a, full_long, fires, hold=hold)
    return _B2ReentryInputs(h4_ts, h4_prices, close, arm_a, signal, full_long, arm_b, threshold)


def _b2_reentry_start(inputs: _B2ReentryInputs) -> int:
    """docs/specs/00139 D5's read start."""
    n = len(inputs.close)
    defined = next((k for k in range(n) if all(inputs.signal[a][k] is not None for a in _ASSETS)), n)
    k21 = next((k for k, t in enumerate(inputs.close) if t >= _FROM_2021), n)
    return max(defined, k21)


def _b2_reentry_engagement(inputs: _B2ReentryInputs, signal_key: str) -> dict:
    arm_a, arm_b, close = inputs.arm_a, inputs.arm_b, inputs.close
    return {
        "engaged_per_asset": {a: sum(p == 0 and q > 0 for p, q in zip(arm_a[a], arm_b[a])) for a in _ASSETS},
        "engaged_per_year": reentry_counts_per_year(arm_a, arm_b, close),
        f"{signal_key}_coverage": {
            asset: {str(year): [c.non_null, c.total] for year, c in coverage_by_year(close, values).items()}
            for asset, values in inputs.signal.items()
        },
        "primary_returns": len(close) - _b2_reentry_start(inputs),
        "threshold": inputs.threshold,
    }


def _b2_reentry_metrics(
    inputs: _B2ReentryInputs, *, signal_key: str, n_trials: int, cost_per_side: float = _B2_COST_PER_SIDE
) -> dict:
    """`_b2_overlay_metrics`' body with arm B the re-entry's positions, the read's start the re-entry's and the
    engagement the re-entered stamps (docs/specs/00139 D6)."""
    arm_a, arm_b, close = inputs.arm_a, inputs.arm_b, inputs.close
    start = _b2_reentry_start(inputs)
    if len(close) - start < 2:
        raise ValidationError(
            f"{len(close) - start} of its return indices lie from the read's start, every asset's {signal_key} held and 2021 "
            "begun, and the head-to-head from it needs 2"
        )
    cost = cost_per_side
    returns = _b2_returns(inputs.h4_prices)
    net_a = net_of_cost(arm_a, returns, cost_per_side=cost)
    net_b = net_of_cost(arm_b, returns, cost_per_side=cost)
    net_b_x15 = net_of_cost(arm_b, returns, cost_per_side=1.5 * cost)
    bench = benchmark_4h_net_of_cost(inputs.h4_prices, cost_per_side=cost)
    slices_b, slices_bench = calendar_year_slices(net_b, inputs.h4_ts), calendar_year_slices(bench, inputs.h4_ts)
    drawdown_b = max_drawdown(net_b[start:])
    drawdown_a = max_drawdown(net_a[start:])
    if drawdown_a == 0:
        raise ValidationError("arm A never draws down from the read's start, so max_drawdown_reduction_pct divides by zero")
    grid = {
        (block, seed): a1_kill_bar(
            net_b,
            bench,
            n_trials=n_trials,
            var_trials=0.0,
            mean_block=block,
            seed=seed,
            cost_stressed_returns=net_b_x15,
            regime_slices=slices_b,
            benchmark_slices=slices_bench,
            decisive_start=_DECISIVE_START,
            n_resamples=_N_RESAMPLES,
        )
        for block in (30, 102)
        for seed in (42, 7, 1234)
    }
    headline = grid[(30, 42)]
    head_to_head = {}
    for label, first in (("full", 0), ("primary", start)):
        verdict = net_of_cost_verdict(net_b[first:], net_a[first:], mean_block=30, seed=42, n_resamples=_N_RESAMPLES)
        head_to_head[f"head_to_head_mean_outperf_{label}"] = verdict["mean_outperformance"]
        head_to_head[f"head_to_head_spa_p_{label}"] = verdict["spa_p_value"]
    positions_differ = per_year_positions_differ(arm_a, arm_b, close)
    engagement = _b2_reentry_engagement(inputs, signal_key)
    del engagement["engaged_per_asset"]
    return {
        "ann_sharpe_noc": sharpe(net_b, periods_per_year=PPY_4H),
        "ann_sharpe_noc_decisive": sharpe(net_b[_DECISIVE_START:], periods_per_year=PPY_4H),
        "per_period_sharpe_4h": sharpe(net_b),
        "arm_a_ann_sharpe_noc": sharpe(net_a, periods_per_year=PPY_4H),
        "arm_a_ann_sharpe_noc_decisive": sharpe(net_a[_DECISIVE_START:], periods_per_year=PPY_4H),
        "benchmark_ann_sharpe_noc": sharpe(bench, periods_per_year=PPY_4H),
        "benchmark_ann_sharpe_noc_decisive": sharpe(bench[_DECISIVE_START:], periods_per_year=PPY_4H),
        "dsr_corrected": headline["dsr"],
        "dsr_pass": int(headline["dsr_pass"]),
        "spa_pass": int(headline["spa_pass"]),
        "spa_p_full": headline["spa_p_value_full"],
        "cost_stress_pass": int(headline["cost_stress_pass"]),
        "worst_slice_relative_pass": int(headline["worst_slice_pass"]),
        "passes": int(headline["passes"]),
        "decisive_start": _DECISIVE_START,
        "n_resamples": _N_RESAMPLES,
        "arm_a_passes": int(_b2_overlay_arm_a_bar(inputs, n_trials=n_trials, cost_per_side=cost_per_side)[0]["passes"]),
        **{f"spa_p_decisive_b{block}_s{seed}": result["spa_p_value"] for (block, seed), result in grid.items()},
        **head_to_head,
        "max_drawdown": drawdown_b,
        "arm_a_max_drawdown": drawdown_a,
        "max_drawdown_reduction_pct": 100 * (drawdown_a - drawdown_b) / drawdown_a,
        "turnover_a": book_turnover(arm_a),
        "turnover_b": book_turnover(arm_b),
        "stamps_positions_differ": sum(positions_differ.values()),
        "positions_differ_per_year": positions_differ,
        "turnover_a_per_year": per_year_turnover(arm_a, close),
        "turnover_b_per_year": per_year_turnover(arm_b, close),
        "max_drawdown_per_year": per_year_max_drawdown(net_b, close),
        "arm_a_max_drawdown_per_year": per_year_max_drawdown(net_a, close),
        **engagement,
    }


def _b2_reentry_preflight_metrics(inputs: _B2ReentryInputs, *, signal_key: str, n_trials: int) -> dict:
    """Arm A's anchors and bar and the engagement (docs/specs/00139 D6): no return of arm B."""
    bar, net_a, bench = _b2_overlay_arm_a_bar(inputs, n_trials=n_trials)
    turnover_a = book_turnover(inputs.arm_a)
    return {
        "arm_a_ann_sharpe_noc": sharpe(net_a, periods_per_year=PPY_4H),
        "arm_a_ann_sharpe_noc_decisive": sharpe(net_a[_DECISIVE_START:], periods_per_year=PPY_4H),
        "arm_a_max_drawdown_full": max_drawdown(net_a),
        "turnover_a": turnover_a,
        "arm_a_spot_drag_pct_yr": turnover_a / len(inputs.close) * _B2_COST_PER_SIDE * PPY_4H,
        "benchmark_ann_sharpe_noc": sharpe(bench, periods_per_year=PPY_4H),
        "benchmark_ann_sharpe_noc_decisive": sharpe(bench[_DECISIVE_START:], periods_per_year=PPY_4H),
        **{key: int(bar[key]) if key in _B2_ARM_A_BAR_FLAGS else bar[key] for key in sorted(_B2_ARM_A_BAR_KEYS)},
        **_b2_reentry_engagement(inputs, signal_key),
    }


def _b2_reentry_build(
    subject: str,
    signal_key: str,
    read_signal: Callable[[ObservedReader, list[datetime]], dict[str, list[float | None]]],
    fire: Callable[[float, float], bool],
    hold: int,
    threshold: float,
    compute: Callable[..., dict],
    n_trials: int,
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None,
    accept_holes: bool,
    **costs,
) -> dict:
    if as_of is not None:
        raise SubjectError(
            f"{subject} evaluates a frozen set's 4h series, never the rolling dataset as of a day: drop --as-of and pass a "
            "frozen --dataset"
        )
    try:
        inputs = _b2_reentry_inputs(subject, read_signal, fire, hold, threshold, reader, dataset, window, accept_holes)
        return compute(inputs, signal_key=signal_key, n_trials=n_trials, **costs)
    except (AlphaError, BacktestError, BenchmarkError, FeatureError, ValidationError) as exc:
        raise SubjectError(f"{_b2_over(subject, window)}: {exc}") from exc


def _build_b2_liq_reentry(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
    *,
    cost_per_side: float = _B2_COST_PER_SIDE,
) -> dict:
    return _b2_reentry_build(
        "b2-liq-reentry",
        "binperp_liq_long_z30d",
        _b2_liq_signal,
        operator.gt,
        _B2_LIQ_REENTRY_HOLD,
        _B2_LIQ_REENTRY_THRESHOLD,
        _b2_reentry_metrics,
        _B2_LIQ_REENTRY_N_TRIALS,
        reader,
        dataset,
        window,
        as_of,
        accept_holes,
        cost_per_side=cost_per_side,
    )


def _build_b2_liq_reentry_preflight(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    return _b2_reentry_build(
        "b2-liq-reentry-preflight",
        "binperp_liq_long_z30d",
        _b2_liq_signal,
        operator.gt,
        _B2_LIQ_REENTRY_HOLD,
        _B2_LIQ_REENTRY_THRESHOLD,
        _b2_reentry_preflight_metrics,
        _B2_LIQ_REENTRY_N_TRIALS,
        reader,
        dataset,
        window,
        as_of,
        accept_holes,
    )


def _build_b2_funding_reentry(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
    *,
    cost_per_side: float = _B2_COST_PER_SIDE,
) -> dict:
    return _b2_reentry_build(
        "b2-funding-reentry",
        "binperp_funding_z30d",
        _b2_funding_signal,
        operator.lt,
        _B2_FUNDING_REENTRY_HOLD,
        _B2_FUNDING_REENTRY_THRESHOLD,
        _b2_reentry_metrics,
        _B2_FUNDING_REENTRY_N_TRIALS,
        reader,
        dataset,
        window,
        as_of,
        accept_holes,
        cost_per_side=cost_per_side,
    )


def _build_b2_funding_reentry_preflight(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    return _b2_reentry_build(
        "b2-funding-reentry-preflight",
        "binperp_funding_z30d",
        _b2_funding_signal,
        operator.lt,
        _B2_FUNDING_REENTRY_HOLD,
        _B2_FUNDING_REENTRY_THRESHOLD,
        _b2_reentry_preflight_metrics,
        _B2_FUNDING_REENTRY_N_TRIALS,
        reader,
        dataset,
        window,
        as_of,
        accept_holes,
    )


# docs/specs/00139 D5's matrix, the drawdown bounded at 1.2 x arm A's: a change to it is a new spec and a new trial, never
# an edit here.
def _b2_reentry_verdict(m: dict) -> str | None:
    if not m["arm_a_passes"] or not any(m["engaged_per_year"].values()):
        return None
    if not m["passes"]:
        return "reject"
    if m["head_to_head_mean_outperf_primary"] > 0:
        bounded = m["max_drawdown_reduction_pct"] >= -20.0
        return "adopt" if m["head_to_head_spa_p_primary"] < 0.05 and bounded else "park"
    return "reject"


# docs/specs/00138 D12: the 1-minute tape's event study, read on ohlc-rolling: a frozen set misses the tape's span.
_B2_TAPE_SET = "liquidations-frozen"
_B2_TAPE_ZSCORE_HOURS = 720
_B2_TAPE_THRESHOLD = 2.0
_B2_TAPE_HORIZONS = (1, 4, 24)
_B2_TAPE_BLOCK = 24
_HOUR = timedelta(hours=1)
_QUARTER = timedelta(minutes=15)


def _b2_tape_reads(reader: ObservedReader) -> tuple[list[datetime], dict[str, tuple[list, list, list]]]:
    try:
        covered = reader.read_series(_B2_TAPE_SET, "covered-hours.parquet")["ts"].to_list()
    except pl.exceptions.PolarsError as exc:
        raise SubjectError(f"{_B2_TAPE_SET}/covered-hours.parquet: {exc}") from exc
    buckets = {}
    for asset in _ASSETS:
        relpath = f"{asset}/buckets.parquet"
        try:
            rows = reader.read_series(_B2_TAPE_SET, relpath)
            buckets[asset] = (rows["ts"].to_list(), rows["long_usd"].to_list(), rows["short_usd"].to_list())
        except pl.exceptions.PolarsError as exc:
            raise SubjectError(f"{_B2_TAPE_SET}/{relpath}: {exc}") from exc
    return covered, buckets


def _b2_tape_forwards(
    hours: list[datetime],
    hourly: dict[str, list[float | None]],
    quarters: list[datetime],
    quarterly: dict[str, list[float | None]],
) -> dict[str, dict[str, list[float | None]]]:
    """Per hour h, from the price at h + 1 h, the close of h's own hourly bar, forward over each horizon H: the log return
    to the close of the hourly bar opening at h + H, and the realized volatility from the 15-minute closes at h + 1 h, h +
    1 h 15 min, ..., h + 1 h + H, each the close of the bar opening 15 minutes before it, a missing one merging its
    neighbours' returns and a missing first or last one leaving the hour None (docs/specs/00138 D12)."""
    for prices in (hourly, quarterly):
        for asset, closes in prices.items():
            if any(c is not None and c <= 0 for c in closes):
                raise ValidationError(f"{asset} holds a close at or below zero, which carries no log return")
    hour_at = {t: k for k, t in enumerate(hours)}
    quarter_at = {t: k for k, t in enumerate(quarters)}
    out: dict[str, dict[str, list[float | None]]] = {}
    for horizon in _B2_TAPE_HORIZONS:
        returns, vols = {}, {}
        for asset in _ASSETS:
            closes, fine = hourly[asset], quarterly[asset]
            returns[asset], vols[asset] = [], []
            for h in hours:
                start, k_end = closes[hour_at[h]], hour_at.get(h + horizon * _HOUR)
                end = None if k_end is None else closes[k_end]
                returns[asset].append(None if start is None or end is None else math.log(end / start))
                opens = [h + 3 * _QUARTER + j * _QUARTER for j in range(4 * horizon + 1)]
                path = [fine[quarter_at[t]] if t in quarter_at else None for t in opens]
                if path[0] is None or path[-1] is None:
                    vols[asset].append(None)
                    continue
                kept = [c for c in path if c is not None]
                vols[asset].append(math.sqrt(sum(math.log(b / a) ** 2 for a, b in zip(kept, kept[1:]))))
        out[f"fwd_logret_{horizon}h"], out[f"fwd_rv_{horizon}h"] = returns, vols
    return out


def _build_b2_liq_tape_reading(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    subject = "b2-liq-tape-reading"
    hours, hourly = _capturing_union(reader, dataset, 60, window, as_of, accept_holes)
    need = _B2_TAPE_ZSCORE_HOURS + max(_B2_TAPE_HORIZONS) + 1
    if len(hours) < need:
        raise SubjectError(
            f"{_b2_over(subject, window)}: it holds {len(hours)} hourly bars, and the {_B2_TAPE_ZSCORE_HOURS}-hour z-score and "
            f"the {max(_B2_TAPE_HORIZONS)}-hour forward read need {need}"
        )
    quarters, quarterly = _capturing_union(reader, dataset, 15, window, as_of, accept_holes)
    covered, buckets = _b2_tape_reads(reader)
    flags = {}
    for asset in _ASSETS:
        try:
            totals = liquidation_hourly_totals(*buckets[asset], hours, covered)
            zscores = funding_zscore(totals, window=_B2_TAPE_ZSCORE_HOURS)
        except (AlphaError, FeatureError) as exc:
            raise SubjectError(f"{_B2_TAPE_SET}/{asset}/buckets.parquet: {exc}") from exc
        flags[asset] = [None if z is None else z > _B2_TAPE_THRESHOLD for z in zscores]
    try:
        forwards = _b2_tape_forwards(hours, hourly, quarters, quarterly)
    except ValidationError as exc:
        raise SubjectError(f"{_b2_over(subject, window)}: {exc}") from exc
    longest = forwards[f"fwd_logret_{max(_B2_TAPE_HORIZONS)}h"]
    if not any(flag is not None and ret is not None for a in _ASSETS for flag, ret in zip(flags[a], longest[a])):
        span = f"the hours {min(covered)} .. {max(covered)}" if covered else "no hour"
        raise SubjectError(
            f"{_b2_over(subject, window)}: no coin holds an hour with both the {_B2_TAPE_ZSCORE_HOURS}-hour z-score and the "
            f"{max(_B2_TAPE_HORIZONS)}-hour forward log return; the tape asserts {span}"
        )
    try:
        contrast = event_contrast(flags, forwards, mean_block=_B2_TAPE_BLOCK, n_resamples=_N_RESAMPLES, seed=42)
    except (AlphaError, ValidationError) as exc:
        raise SubjectError(f"{_b2_over(subject, window)}: {exc}") from exc
    return {
        **contrast,
        "events_per_asset": {a: sum(flag is True for flag in flags[a]) for a in _ASSETS},
        "zscore_hours_per_asset": {a: sum(flag is not None for flag in flags[a]) for a in _ASSETS},
        "threshold": _B2_TAPE_THRESHOLD,
        "zscore_hours": _B2_TAPE_ZSCORE_HOURS,
        "mean_block": _B2_TAPE_BLOCK,
        "n_resamples": _N_RESAMPLES,
    }


# docs/specs/00138 D12's keys of the reading.
_B2_TAPE_KEYS = frozenset(
    {
        *(f"fwd_{kind}_{horizon}h" for kind in ("logret", "rv") for horizon in _B2_TAPE_HORIZONS),
        "events_per_asset",
        "zscore_hours_per_asset",
        "threshold",
        "zscore_hours",
        "mean_block",
        "n_resamples",
    }
)


# docs/specs/00140 D2-D7: B2's signal reading, the four trialled 4h-grid signals' forward returns by tail and by arm A's
# state, on a frozen set's full history; no rule, no slot.
_B2_READING_THRESHOLD = 2.0
_B2_READING_TAILS = ("above", "below")
_B2_READING_STATES = ("long", "flat")
_B2_READING_HORIZONS = (1, 6, 24)
_B2_READING_BLOCK = 102
_B2_READING_SIGNALS = ("binperp_funding_z30d", "binperp_oi_z30d", "binperp_ratio_max_z30d", "binperp_liq_long_z30d")


class _B2ReadingInputs(NamedTuple):
    h4_ts: list[datetime]
    h4_prices: dict[str, list[float | None]]
    close: list[datetime]
    arm_a: dict[str, list[float]]
    signals: dict[str, dict[str, list[float | None]]]


def _b2_reading_inputs(
    subject: str, reader: ObservedReader, dataset: str, window: tuple[str, str] | None, accept_holes: bool
) -> _B2ReadingInputs:
    """The reading's inputs and never a forward return, so the basis test reads the data before the spec's hash
    (docs/specs/00140 D3, D4, D7)."""
    overlay = _b2_overlay_inputs(subject, _b2_funding_signal, _B2_READING_THRESHOLD, reader, dataset, window, accept_holes)
    signals = {
        "binperp_funding_z30d": overlay.signal,
        "binperp_oi_z30d": _b2_oi_signal(reader, overlay.h4_ts),
        "binperp_ratio_max_z30d": _b2_ratio_signal(reader, overlay.h4_ts),
        "binperp_liq_long_z30d": _b2_liq_signal(reader, overlay.h4_ts),
    }
    return _B2ReadingInputs(overlay.h4_ts, overlay.h4_prices, overlay.close, overlay.arm_a, signals)


def _b2_reading_flags(
    signal: dict[str, list[float | None]], arm_a: dict[str, list[float]], tail: str, state: str
) -> dict[str, list[bool | None]]:
    threshold = _B2_READING_THRESHOLD
    past = {"above": lambda z: z > threshold, "below": lambda z: z < -threshold}[tail]
    held = {"long": lambda p: p > 0, "flat": lambda p: p == 0}[state]
    return {a: [None if z is None or not held(p) else past(z) for z, p in zip(zs, arm_a[a])] for a, zs in signal.items()}


def _b2_reading_counts(inputs: _B2ReadingInputs) -> dict:
    """Per signal, tail and state, each asset's events and others, read before any forward (docs/specs/00140 D7)."""
    counts: dict[str, dict] = {"events_per_asset": {}, "others_per_asset": {}}
    for key, signal in inputs.signals.items():
        events, others = counts["events_per_asset"].setdefault(key, {}), counts["others_per_asset"].setdefault(key, {})
        for tail in _B2_READING_TAILS:
            for state in _B2_READING_STATES:
                flags = _b2_reading_flags(signal, inputs.arm_a, tail, state)
                events.setdefault(tail, {})[state] = {a: flag.count(True) for a, flag in flags.items()}
                others.setdefault(tail, {})[state] = {a: flag.count(False) for a, flag in flags.items()}
    return counts


def _b2_reading_forwards(h4_prices: dict[str, list[float | None]]) -> dict[str, dict[str, list[float | None]]]:
    """The log forwards and the summed returns over the prices the arms are charged on, a missing return counted 0 as
    `net_of_cost` counts it (docs/specs/00140 D5)."""
    fed = _ffill_btc(h4_prices)
    returns = _b2_returns(h4_prices)
    out: dict[str, dict[str, list[float | None]]] = {}
    for horizon in _B2_READING_HORIZONS:
        out[f"fwd_logret_{4 * horizon}h"] = {
            a: [
                None
                if k + horizon >= len(fed[a]) or fed[a][k] is None or fed[a][k + horizon] is None
                else math.log(fed[a][k + horizon] / fed[a][k])
                for k in range(len(fed[a]) - 1)
            ]
            for a in _ASSETS
        }
    for horizon in _B2_READING_HORIZONS:
        logret = out[f"fwd_logret_{4 * horizon}h"]
        out[f"fwd_sumret_{4 * horizon}h"] = {
            a: [
                None if v is None else sum(0.0 if r is None else r for r in returns[a][k : k + horizon])
                for k, v in enumerate(logret[a])
            ]
            for a in _ASSETS
        }
    return out


def _b2_reading_metrics(inputs: _B2ReadingInputs) -> dict:
    forwards = _b2_reading_forwards(inputs.h4_prices)
    contrast: dict[str, dict] = {}
    for key, signal in inputs.signals.items():
        for tail in _B2_READING_TAILS:
            for state in _B2_READING_STATES:
                flags = _b2_reading_flags(signal, inputs.arm_a, tail, state)
                rows = event_contrast_chunked(flags, forwards, mean_block=_B2_READING_BLOCK, n_resamples=_N_RESAMPLES, seed=42)
                for series, by_name in rows.items():
                    contrast.setdefault(f"{key}_{series}", {}).setdefault(tail, {})[state] = by_name
    return {
        **contrast,
        **_b2_reading_counts(inputs),
        "threshold": _B2_READING_THRESHOLD,
        "mean_block": _B2_READING_BLOCK,
        "n_resamples": _N_RESAMPLES,
    }


def _build_b2_signal_reading(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    subject = "b2-signal-reading"
    if as_of is not None:
        raise SubjectError(
            f"{subject} evaluates a frozen set's 4h series, never the rolling dataset as of a day: drop --as-of and pass a "
            "frozen --dataset"
        )
    try:
        return _b2_reading_metrics(_b2_reading_inputs(subject, reader, dataset, window, accept_holes))
    except (AlphaError, BacktestError, BenchmarkError, FeatureError, ValidationError) as exc:
        raise SubjectError(f"{_b2_over(subject, window)}: {exc}") from exc


# docs/specs/00140 D7's keys of the reading.
_B2_READING_KEYS = frozenset(
    {
        *(
            f"{key}_fwd_{kind}_{4 * horizon}h"
            for key in _B2_READING_SIGNALS
            for kind in ("logret", "sumret")
            for horizon in _B2_READING_HORIZONS
        ),
        "events_per_asset",
        "others_per_asset",
        "threshold",
        "mean_block",
        "n_resamples",
    }
)


# docs/specs/00141 D2-D7: B2's second signal reading, the eight crowding signals no trial read, by reading 3's tails, states
# and forwards; no rule, no slot.
_B2_READING_2_SIGNALS = (
    "binperp_oi_log_delta_z30d",
    "binperp_oi_momentum_z30d",
    "binperp_count_toptrader_long_short_ratio_z30d",
    "binperp_sum_toptrader_long_short_ratio_z30d",
    "binperp_count_long_short_ratio_z30d",
    "binperp_sum_taker_long_short_vol_ratio_z30d",
    "binperp_liq_short_z30d",
    "binperp_liq_total_z30d",
)
_B2_READING_2_RESAMPLES = 40_000
# Bonferroni at 5 % two-sided over the 96 pooled cells: 8 signals, 2 tails, 2 states, 3 horizons.
_B2_READING_2_FAR = (2.5 / 96, 100 - 2.5 / 96)


def _b2_oi_log_delta_signal(reader: ObservedReader, h4_ts: list[datetime]) -> dict[str, list[float | None]]:
    signal = {}
    for asset in _ASSETS:
        relpath = f"{PERP_SYMBOLS[asset]}/oi.parquet"
        try:
            rows = reader.read_series("derivatives-oi", relpath)
            signal[asset] = oi_log_delta_zscore_grid_feature(rows["ts"].to_list(), rows["sum_open_interest"].to_list(), h4_ts)
        except (pl.exceptions.PolarsError, AlphaError, FeatureError) as exc:
            raise SubjectError(f"derivatives-oi/{relpath}: {exc}") from exc
    return signal


def _b2_oi_momentum_signal(reader: ObservedReader, h4_ts: list[datetime]) -> dict[str, list[float | None]]:
    signal = {}
    for asset in _ASSETS:
        relpath = f"{PERP_SYMBOLS[asset]}/oi.parquet"
        try:
            rows = reader.read_series("derivatives-oi", relpath)
            signal[asset] = oi_momentum_zscore_grid_feature(rows["ts"].to_list(), rows["sum_open_interest"].to_list(), h4_ts)
        except (pl.exceptions.PolarsError, AlphaError, FeatureError) as exc:
            raise SubjectError(f"derivatives-oi/{relpath}: {exc}") from exc
    return signal


def _b2_ratio_signals(reader: ObservedReader, h4_ts: list[datetime]) -> dict[str, dict[str, list[float | None]]]:
    """Trial 4's four ratio z-scores, each a signal of its own under its z-score's name (docs/specs/00141 D4)."""
    signals: dict[str, dict[str, list[float | None]]] = {}
    for asset in _ASSETS:
        relpath = f"{PERP_SYMBOLS[asset]}/oi.parquet"
        try:
            rows = reader.read_series("derivatives-oi", relpath)
            ratios = {column: rows[column].to_list() for column in _B2_RATIO_COLUMNS}
            for key, values in ratio_zscore_grid_features(rows["ts"].to_list(), ratios, h4_ts).items():
                signals.setdefault(key, {})[asset] = values
        except (pl.exceptions.PolarsError, AlphaError, FeatureError) as exc:
            raise SubjectError(f"derivatives-oi/{relpath}: {exc}") from exc
    return signals


def _b2_liq_side_signals(reader: ObservedReader, h4_ts: list[datetime]) -> dict[str, dict[str, list[float | None]]]:
    """The short side's daily notional and the day's total, each z-scored as trial 5's long side is (docs/specs/00141
    D4)."""
    signals: dict[str, dict[str, list[float | None]]] = {"binperp_liq_short_z30d": {}, "binperp_liq_total_z30d": {}}
    for asset in _ASSETS:
        relpath = f"{asset}/daily.parquet"
        try:
            rows = reader.read_series(_B2_LIQ_SET, relpath)
            days, longs, shorts = rows["ts"].to_list(), rows["long_usd"].to_list(), rows["short_usd"].to_list()
            totals = [a + b for a, b in zip(longs, shorts)]
            signals["binperp_liq_short_z30d"][asset] = daily_zscore_grid_feature(days, shorts, h4_ts)
            signals["binperp_liq_total_z30d"][asset] = daily_zscore_grid_feature(days, totals, h4_ts)
        except (pl.exceptions.PolarsError, AlphaError, FeatureError) as exc:
            raise SubjectError(f"{_B2_LIQ_SET}/{relpath}: {exc}") from exc
    return signals


def _b2_reading_2_inputs(
    subject: str, reader: ObservedReader, dataset: str, window: tuple[str, str] | None, accept_holes: bool
) -> _B2ReadingInputs:
    """Reading 3's inputs on the eight signals, the first handed to `_b2_overlay_inputs` for its arm A: never a forward
    return, so the basis test reads no forward (docs/specs/00141 D3, D4, D7)."""
    overlay = _b2_overlay_inputs(subject, _b2_oi_log_delta_signal, _B2_READING_THRESHOLD, reader, dataset, window, accept_holes)
    signals = {
        "binperp_oi_log_delta_z30d": overlay.signal,
        "binperp_oi_momentum_z30d": _b2_oi_momentum_signal(reader, overlay.h4_ts),
        **_b2_ratio_signals(reader, overlay.h4_ts),
        **_b2_liq_side_signals(reader, overlay.h4_ts),
    }
    return _B2ReadingInputs(overlay.h4_ts, overlay.h4_prices, overlay.close, overlay.arm_a, signals)


def _b2_reading_2_metrics(inputs: _B2ReadingInputs) -> dict:
    forwards = _b2_reading_forwards(inputs.h4_prices)
    blocks = stationary_bootstrap_blocks(
        len(inputs.close), mean_block=_B2_READING_BLOCK, n_resamples=_B2_READING_2_RESAMPLES, seed=42
    )
    contrast: dict[str, dict] = {}
    for key, signal in inputs.signals.items():
        for tail in _B2_READING_TAILS:
            for state in _B2_READING_STATES:
                flags = _b2_reading_flags(signal, inputs.arm_a, tail, state)
                rows = event_contrast_blocks(flags, forwards, blocks, far=_B2_READING_2_FAR)
                for series, by_name in rows.items():
                    contrast.setdefault(f"{key}_{series}", {}).setdefault(tail, {})[state] = by_name
    return {
        **contrast,
        **_b2_reading_counts(inputs),
        "threshold": _B2_READING_THRESHOLD,
        "mean_block": _B2_READING_BLOCK,
        "n_resamples": _B2_READING_2_RESAMPLES,
        "far_percentiles": list(_B2_READING_2_FAR),
    }


def _build_b2_second_signal_reading(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    subject = "b2-second-signal-reading"
    if as_of is not None:
        raise SubjectError(
            f"{subject} evaluates a frozen set's 4h series, never the rolling dataset as of a day: drop --as-of and pass a "
            "frozen --dataset"
        )
    try:
        return _b2_reading_2_metrics(_b2_reading_2_inputs(subject, reader, dataset, window, accept_holes))
    except (AlphaError, BacktestError, BenchmarkError, FeatureError, ValidationError) as exc:
        raise SubjectError(f"{_b2_over(subject, window)}: {exc}") from exc


# docs/specs/00141 D7's keys of the reading.
_B2_READING_2_KEYS = frozenset(
    {
        *(
            f"{key}_fwd_{kind}_{4 * horizon}h"
            for key in _B2_READING_2_SIGNALS
            for kind in ("logret", "sumret")
            for horizon in _B2_READING_HORIZONS
        ),
        "events_per_asset",
        "others_per_asset",
        "threshold",
        "mean_block",
        "n_resamples",
        "far_percentiles",
    }
)


# docs/specs/00142 D2-D7: B2's re-risk reading, the twelve crowding signals of readings 3 and 4 where arm A is long below
# its full-long size, by their tails and forwards; no rule, no slot.
_B2_RERISK_STATE = "below_full"
# Arm A equals its full-long size to rounding where every arm is long, so "below" is below it by more than this.
_B2_RERISK_TOLERANCE = 1e-12


class _B2ReriskInputs(NamedTuple):
    h4_ts: list[datetime]
    h4_prices: dict[str, list[float | None]]
    close: list[datetime]
    arm_a: dict[str, list[float]]
    full_long: dict[str, list[float]]
    signals: dict[str, dict[str, list[float | None]]]


def _b2_full_long(h4_prices: dict[str, list[float | None]]) -> dict[str, list[float]]:
    """`_b2_reentry_inputs`' full-long size, its books rebuilt over the union's prices, since `_b2_overlay_inputs` returns
    arm A and never its books (docs/specs/00142 D3)."""
    fed = _ffill_btc(h4_prices)
    levels = [
        a2_book_returns(
            fed,
            config=A2Config(
                lookbacks=lookbacks,
                short="off",
                target_vol=target_vol,
                vol_lookback=_B2_LOOKBACK,
                basket_lookback=_B2_LOOKBACK,
                periods_per_year=PPY_4H,
            ),
        )["vol_target_positions"]
        for lookbacks, target_vol in _B2_A2_ARMS
    ]
    return full_long_sizes(_inverse_vol_weights(fed, lookback=_B2_LOOKBACK), levels, _ASSETS)


def _b2_rerisk_inputs(
    subject: str, reader: ObservedReader, dataset: str, window: tuple[str, str] | None, accept_holes: bool
) -> _B2ReriskInputs:
    """Reading 3's arm A beside its full-long size, and readings 3's and 4's twelve signals: never a forward return, so the
    basis test reads no forward (docs/specs/00142 D3, D4, D7)."""
    overlay = _b2_overlay_inputs(subject, _b2_funding_signal, _B2_READING_THRESHOLD, reader, dataset, window, accept_holes)
    full_long = _b2_full_long(overlay.h4_prices)
    signals = {
        "binperp_funding_z30d": overlay.signal,
        "binperp_oi_z30d": _b2_oi_signal(reader, overlay.h4_ts),
        "binperp_ratio_max_z30d": _b2_ratio_signal(reader, overlay.h4_ts),
        "binperp_liq_long_z30d": _b2_liq_signal(reader, overlay.h4_ts),
        "binperp_oi_log_delta_z30d": _b2_oi_log_delta_signal(reader, overlay.h4_ts),
        "binperp_oi_momentum_z30d": _b2_oi_momentum_signal(reader, overlay.h4_ts),
        **_b2_ratio_signals(reader, overlay.h4_ts),
        **_b2_liq_side_signals(reader, overlay.h4_ts),
    }
    return _B2ReriskInputs(overlay.h4_ts, overlay.h4_prices, overlay.close, overlay.arm_a, full_long, signals)


def _b2_rerisk_flags(
    signal: dict[str, list[float | None]], arm_a: dict[str, list[float]], full_long: dict[str, list[float]], tail: str
) -> dict[str, list[bool | None]]:
    """`_b2_reading_flags` in the one state a re-risk acts in, arm A long below its full-long size (docs/specs/00142
    D3)."""
    threshold = _B2_READING_THRESHOLD
    past = {"above": lambda z: z > threshold, "below": lambda z: z < -threshold}[tail]
    return {
        a: [None if z is None or not 0 < p < f - _B2_RERISK_TOLERANCE else past(z) for z, p, f in zip(zs, arm_a[a], full_long[a])]
        for a, zs in signal.items()
    }


def _b2_rerisk_counts(inputs: _B2ReriskInputs) -> dict:
    """Per signal and tail, each asset's events and others below full-long, read before any forward (docs/specs/00142
    D7)."""
    counts: dict[str, dict] = {"events_per_asset": {}, "others_per_asset": {}}
    for key, signal in inputs.signals.items():
        for tail in _B2_READING_TAILS:
            flags = _b2_rerisk_flags(signal, inputs.arm_a, inputs.full_long, tail)
            counts["events_per_asset"].setdefault(key, {})[tail] = {_B2_RERISK_STATE: {a: f.count(True) for a, f in flags.items()}}
            counts["others_per_asset"].setdefault(key, {})[tail] = {_B2_RERISK_STATE: {a: f.count(False) for a, f in flags.items()}}
    return counts


_B2_RERISK_SIGNALS = (*_B2_READING_SIGNALS, *_B2_READING_2_SIGNALS)
# Bonferroni at 5 % two-sided over the 72 pooled cells: 12 signals, 2 tails, 1 state, 3 horizons.
_B2_RERISK_FAR = (2.5 / 72, 100 - 2.5 / 72)


def _b2_rerisk_metrics(inputs: _B2ReriskInputs) -> dict:
    forwards = _b2_reading_forwards(inputs.h4_prices)
    blocks = stationary_bootstrap_blocks(
        len(inputs.close), mean_block=_B2_READING_BLOCK, n_resamples=_B2_READING_2_RESAMPLES, seed=42
    )
    contrast: dict[str, dict] = {}
    for key, signal in inputs.signals.items():
        for tail in _B2_READING_TAILS:
            flags = _b2_rerisk_flags(signal, inputs.arm_a, inputs.full_long, tail)
            rows = event_contrast_blocks(flags, forwards, blocks, far=_B2_RERISK_FAR)
            for series, by_name in rows.items():
                contrast.setdefault(f"{key}_{series}", {})[tail] = {_B2_RERISK_STATE: by_name}
    return {
        **contrast,
        **_b2_rerisk_counts(inputs),
        "threshold": _B2_READING_THRESHOLD,
        "full_long_tolerance": _B2_RERISK_TOLERANCE,
        "mean_block": _B2_READING_BLOCK,
        "n_resamples": _B2_READING_2_RESAMPLES,
        "far_percentiles": list(_B2_RERISK_FAR),
    }


def _build_b2_rerisk_reading(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    subject = "b2-rerisk-reading"
    if as_of is not None:
        raise SubjectError(
            f"{subject} evaluates a frozen set's 4h series, never the rolling dataset as of a day: drop --as-of and pass a "
            "frozen --dataset"
        )
    try:
        return _b2_rerisk_metrics(_b2_rerisk_inputs(subject, reader, dataset, window, accept_holes))
    except (AlphaError, BacktestError, BenchmarkError, FeatureError, ValidationError) as exc:
        raise SubjectError(f"{_b2_over(subject, window)}: {exc}") from exc


# docs/specs/00142 D7's keys of the reading.
_B2_RERISK_KEYS = frozenset(
    {
        *(
            f"{key}_fwd_{kind}_{4 * horizon}h"
            for key in _B2_RERISK_SIGNALS
            for kind in ("logret", "sumret")
            for horizon in _B2_READING_HORIZONS
        ),
        "events_per_asset",
        "others_per_asset",
        "threshold",
        "full_long_tolerance",
        "mean_block",
        "n_resamples",
        "far_percentiles",
    }
)


B2_SUBJECTS: dict[str, Subject] = {
    "b2-funding-derisk": Subject(
        "b2-funding-derisk",
        (240,),
        _ASSETS,
        _build_b2_funding_derisk,
        spec="docs/specs/00128-b2-family-opening-design.md",
        metric_keys=_B2_METRIC_KEYS,
        seeds=(42, 7, 1234),
        verdict=_b2_verdict,
        no_verdict=(
            "instrument finding: arm A fails the bar this window sets, or the overlay engages at no stamp; no verdict, "
            "the trial unspent"
        ),
        family="B2",
        n_trials=_B2_N_TRIALS,
    ),
    "b2-arm-a-bar": Subject(
        "b2-arm-a-bar",
        (240,),
        _ASSETS,
        _build_b2_arm_a_bar,
        spec="docs/specs/00128-b2-family-opening-design.md",
        metric_keys=_B2_ARM_A_BAR_KEYS,
        seeds=(42,),
    ),
    "b2-funding-derisk-full": Subject(
        "b2-funding-derisk-full",
        (240,),
        _ASSETS,
        _build_b2_funding_derisk_full,
        spec="docs/specs/00137-b2-trial-2-ohlc-full-design.md",
        metric_keys=_B2_METRIC_KEYS,
        seeds=(42, 7, 1234),
        verdict=_b2_verdict,
        no_verdict=(
            "instrument finding: arm A fails the bar this window sets, or the overlay engages at no stamp; no verdict, "
            "the trial unspent"
        ),
        family="B2",
        n_trials=_B2_FULL_N_TRIALS,
    ),
    "b2-funding-derisk-full-preflight": Subject(
        "b2-funding-derisk-full-preflight",
        (240,),
        _ASSETS,
        _build_b2_funding_derisk_full_preflight,
        spec="docs/specs/00137-b2-trial-2-ohlc-full-design.md",
        metric_keys=_B2_FULL_PREFLIGHT_KEYS,
        seeds=(42,),
    ),
    "b2-oi-derisk": Subject(
        "b2-oi-derisk",
        (240,),
        _ASSETS,
        _build_b2_oi_derisk,
        spec="docs/specs/00138-b2-three-overlays-design.md",
        metric_keys=_b2_overlay_metric_keys("binperp_oi_z30d"),
        seeds=(42, 7, 1234),
        verdict=_b2_overlay_verdict,
        no_verdict=(
            "instrument finding: arm A fails the bar this window sets, or the overlay engages at no stamp; no verdict, "
            "the trial unspent"
        ),
        family="B2",
        n_trials=_B2_OI_N_TRIALS,
    ),
    "b2-oi-derisk-preflight": Subject(
        "b2-oi-derisk-preflight",
        (240,),
        _ASSETS,
        _build_b2_oi_derisk_preflight,
        spec="docs/specs/00138-b2-three-overlays-design.md",
        metric_keys=_b2_overlay_preflight_keys("binperp_oi_z30d"),
        seeds=(42,),
    ),
    "b2-ratio-derisk": Subject(
        "b2-ratio-derisk",
        (240,),
        _ASSETS,
        _build_b2_ratio_derisk,
        spec="docs/specs/00138-b2-three-overlays-design.md",
        metric_keys=_b2_overlay_metric_keys("binperp_ratio_max_z30d"),
        seeds=(42, 7, 1234),
        verdict=_b2_overlay_verdict,
        no_verdict=(
            "instrument finding: arm A fails the bar this window sets, or the overlay engages at no stamp; no verdict, "
            "the trial unspent"
        ),
        family="B2",
        n_trials=_B2_RATIO_N_TRIALS,
    ),
    "b2-ratio-derisk-preflight": Subject(
        "b2-ratio-derisk-preflight",
        (240,),
        _ASSETS,
        _build_b2_ratio_derisk_preflight,
        spec="docs/specs/00138-b2-three-overlays-design.md",
        metric_keys=_b2_overlay_preflight_keys("binperp_ratio_max_z30d"),
        seeds=(42,),
    ),
    "b2-liq-derisk": Subject(
        "b2-liq-derisk",
        (240,),
        _ASSETS,
        _build_b2_liq_derisk,
        spec="docs/specs/00138-b2-three-overlays-design.md",
        metric_keys=_b2_overlay_metric_keys("binperp_liq_long_z30d"),
        seeds=(42, 7, 1234),
        verdict=_b2_overlay_verdict,
        no_verdict=(
            "instrument finding: arm A fails the bar this window sets, or the overlay engages at no stamp; no verdict, "
            "the trial unspent"
        ),
        family="B2",
        n_trials=_B2_LIQ_N_TRIALS,
    ),
    "b2-liq-derisk-preflight": Subject(
        "b2-liq-derisk-preflight",
        (240,),
        _ASSETS,
        _build_b2_liq_derisk_preflight,
        spec="docs/specs/00138-b2-three-overlays-design.md",
        metric_keys=_b2_overlay_preflight_keys("binperp_liq_long_z30d"),
        seeds=(42,),
    ),
    "b2-liq-tape-reading": Subject(
        "b2-liq-tape-reading",
        (60, 15),
        _ASSETS,
        _build_b2_liq_tape_reading,
        spec="docs/specs/00138-b2-three-overlays-design.md",
        metric_keys=_B2_TAPE_KEYS,
        seeds=(42,),
    ),
    "b2-liq-reentry": Subject(
        "b2-liq-reentry",
        (240,),
        _ASSETS,
        _build_b2_liq_reentry,
        spec="docs/specs/00139-b2-reentries-design.md",
        metric_keys=_b2_overlay_metric_keys("binperp_liq_long_z30d"),
        seeds=(42, 7, 1234),
        verdict=_b2_reentry_verdict,
        no_verdict=(
            "instrument finding: arm A fails the bar this window sets, or the overlay engages at no stamp; no verdict, "
            "the trial unspent"
        ),
        family="B2",
        n_trials=_B2_LIQ_REENTRY_N_TRIALS,
    ),
    "b2-liq-reentry-preflight": Subject(
        "b2-liq-reentry-preflight",
        (240,),
        _ASSETS,
        _build_b2_liq_reentry_preflight,
        spec="docs/specs/00139-b2-reentries-design.md",
        metric_keys=_b2_overlay_preflight_keys("binperp_liq_long_z30d"),
        seeds=(42,),
    ),
    "b2-funding-reentry": Subject(
        "b2-funding-reentry",
        (240,),
        _ASSETS,
        _build_b2_funding_reentry,
        spec="docs/specs/00139-b2-reentries-design.md",
        metric_keys=_b2_overlay_metric_keys("binperp_funding_z30d"),
        seeds=(42, 7, 1234),
        verdict=_b2_reentry_verdict,
        no_verdict=(
            "instrument finding: arm A fails the bar this window sets, or the overlay engages at no stamp; no verdict, "
            "the trial unspent"
        ),
        family="B2",
        n_trials=_B2_FUNDING_REENTRY_N_TRIALS,
    ),
    "b2-funding-reentry-preflight": Subject(
        "b2-funding-reentry-preflight",
        (240,),
        _ASSETS,
        _build_b2_funding_reentry_preflight,
        spec="docs/specs/00139-b2-reentries-design.md",
        metric_keys=_b2_overlay_preflight_keys("binperp_funding_z30d"),
        seeds=(42,),
    ),
    "b2-signal-reading": Subject(
        "b2-signal-reading",
        (240,),
        _ASSETS,
        _build_b2_signal_reading,
        spec="docs/specs/00140-b2-signal-reading-design.md",
        metric_keys=_B2_READING_KEYS,
        seeds=(42,),
    ),
    "b2-second-signal-reading": Subject(
        "b2-second-signal-reading",
        (240,),
        _ASSETS,
        _build_b2_second_signal_reading,
        spec="docs/specs/00141-b2-signal-reading-2-design.md",
        metric_keys=_B2_READING_2_KEYS,
        seeds=(42,),
    ),
    "b2-rerisk-reading": Subject(
        "b2-rerisk-reading",
        (240,),
        _ASSETS,
        _build_b2_rerisk_reading,
        spec="docs/specs/00142-b2-rerisk-reading-design.md",
        metric_keys=_B2_RERISK_KEYS,
        seeds=(42,),
    ),
    "b2-liq-z3-derisk": Subject(
        "b2-liq-z3-derisk",
        (240,),
        _ASSETS,
        _build_b2_liq_z3_derisk,
        spec="docs/specs/00143-b2-liq-derisk-threshold-design.md",
        metric_keys=_b2_overlay_metric_keys("binperp_liq_long_z30d"),
        seeds=(42, 7, 1234),
        verdict=_b2_overlay_verdict,
        no_verdict=(
            "instrument finding: arm A fails the bar this window sets, or the overlay engages at no stamp; no verdict, "
            "the trial unspent"
        ),
        family="B2",
        n_trials=_B2_LIQ_Z3_N_TRIALS,
    ),
    "b2-liq-z3-derisk-preflight": Subject(
        "b2-liq-z3-derisk-preflight",
        (240,),
        _ASSETS,
        _build_b2_liq_z3_derisk_preflight,
        spec="docs/specs/00143-b2-liq-derisk-threshold-design.md",
        metric_keys=_b2_overlay_preflight_keys("binperp_liq_long_z30d"),
        seeds=(42,),
    ),
}
