"""The evaluable subjects: committed systems, each a record's reproduction, a trial or a reading.

A subject declares its `--dataset` series, so the command can refuse an incomplete dataset before any read; a second
dataset its `build` reads goes undeclared, and the build names a file of it that it cannot read."""

from __future__ import annotations

import math
import statistics
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from typing import NamedTuple

import polars as pl

from cli.alpha import A2Config
from cli.alpha import c1 as alpha_c1
from cli.alpha.a1 import _asset_returns, _inverse_vol_weights
from cli.alpha.b1 import (
    book_turnover,
)
from cli.alpha.b2 import (
    close_grid,
    net_of_cost,
    per_year_max_drawdown,
    per_year_positions_differ,
    per_year_turnover,
)
from cli.alpha.b3 import b3_book_returns
from cli.alpha.b3_overlay import btc_short_state, overlay_short, with_btc_short
from cli.alpha.b4 import (
    borrow_unavailable,
    per_year_counts,
    per_year_means,
    per_year_sums,
    ratio_eur_returns,
    shortfall_carry,
)
from cli.alpha.c2 import (
    COST_ROUND_TRIP,
    FOLLOWERS,
    HORIZONS,
    LAGS,
    LEADER,
    MEAN_BLOCK,
    N_RESAMPLES,
    SEED,
    SIDES,
    SIGMA_WINDOW,
    STEP,
    THRESHOLDS,
    cell_name,
    cell_reads,
    forward_returns,
    log_returns,
    moves,
    on_grid,
    per_year,
    rank_ic,
    signals,
    trailing_std,
)
from cli.alpha.errors import AlphaError
from cli.alpha.killbar import a1_kill_bar, net_of_cost_verdict
from cli.backtest.errors import BacktestError
from cli.benchmark.errors import BenchmarkError
from cli.costs import ladder as costs_ladder
from cli.data.manifest import ManifestError, read_manifest
from cli.features.errors import FeatureError
from cli.panel import ladder as panel_ladder
from cli.portfolio.builder import build_combined_system
from cli.portfolio.crossfreq_system import _ffill_btc
from cli.portfolio.record44_legs import benchmark_4h_net_of_cost, calendar_year_slices
from cli.portfolio.repricing import METRIC_KEYS as REPRICING_KEYS
from cli.portfolio.repricing import RepricingError, repricing_metrics, repricing_verdict
from cli.portfolio.revalidation import (
    BENCH_COST_PER_SIDE,
    METRIC_KEYS,
    RevalidationError,
    revalidation_metrics,
    revalidation_verdict,
)
from cli.registry.observed import ObservedReader
from cli.research.subject_core import (
    _ASSETS,
    _B2_A2_ARMS,
    _B2_ARM_A_BAR_FLAGS,
    _B2_ARM_A_BAR_KEYS,
    _B2_COST_PER_SIDE,
    _B2_LOOKBACK,
    _B4_CARRY_RATE,
    _B4_LEGS,
    _DECISIVE_START,
    _N_RESAMPLES,
    _RECORD33_CONFIG,
    _RECORD44_CONFIG,
    PPY_4H,
    PPY_DAILY,
    Subject,
    SubjectError,
    _b2_over,
    _b4_arm_a_bar,
    _b4_ensemble,
    _b4_limited,
    _b4_net,
    _b4_shortfall,
    _B4Inputs,
    _capturing_union,
    _crossfreq_book,
    _crossfreq_inputs,
)
from cli.research.subjects_b1 import B1_SUBJECTS
from cli.research.subjects_b2 import B2_SUBJECTS
from cli.research.subjects_c3 import C3_SUBJECTS
from cli.research.subjects_p1 import P1_SUBJECTS
from cli.research.subjects_r1 import R1_SUBJECTS
from cli.research.subjects_s1 import S1_SUBJECTS
from cli.risk.errors import RiskError
from cli.validation import ValidationError, max_drawdown, sharpe


def required_relpaths(subject: Subject) -> list[str]:
    return [f"{a}/EUR/{i}.parquet" for a in subject.assets for i in subject.intervals]


def _build_crossfreq(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    *_, result = _crossfreq_book(reader, dataset, window, as_of, accept_holes)
    return {
        "ann_sharpe_noc": sharpe(result.governed_net, periods_per_year=PPY_4H),
        "per_period_sharpe_4h": sharpe(result.governed_net),
        "ann_sharpe_ungoverned": sharpe(result.ungoverned_net, periods_per_year=PPY_4H),
        "cap_breach_bars": result.cap_breach_bars,
        "governor_engaged_bars": result.governor_engaged_bars,
        "n_periods": result.n_periods,
    }


def _build_combined(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    _, daily_prices = _capturing_union(reader, dataset, 1440, window, as_of, accept_holes)
    result = build_combined_system(daily_prices, config=_RECORD33_CONFIG)
    return {
        "ann_sharpe_noc": sharpe(result.net_of_cost, periods_per_year=PPY_DAILY),
        "per_period_sharpe": sharpe(result.net_of_cost),
        "bench_ann_sharpe": sharpe(result.benchmark_net_of_cost, periods_per_year=PPY_DAILY),
        "cap_breach_bars": result.cap_breach_bars,
        "n_periods": result.n_periods,
    }


# docs/specs/00144 D2-D9: B4's trial 1, the ETH/BTC and SOL/BTC ratio legs added to the adopted A2-4h ensemble as two more
# instruments, on a frozen set's full history.
_B4_N_TRIALS = 1  # docs/specs/00144 D8: fixed by the spec's hash; a different count is a new subject


class _B4Reads(NamedTuple):
    h4_ts: list[datetime]
    h4_prices: dict[str, list[float | None]]
    ratios: dict[str, list[float | None]]


def _b4_reads(subject: str, reader: ObservedReader, dataset: str, window: tuple[str, str] | None, accept_holes: bool) -> _B4Reads:
    """The union, the window's refusal and the two legs' closes on its stamps, and no compute."""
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
    ratios = {}
    for leg in _B4_LEGS:
        relpath = f"{leg}/240.parquet"
        try:
            frame = reader.read_series(dataset, relpath, window=window)
            closes = dict(zip(frame["ts"].to_list(), frame["close"].to_list(), strict=True))
        except pl.exceptions.PolarsError as exc:
            raise SubjectError(f"{dataset}/{relpath}: {exc}") from exc
        # A bar at a stamp no EUR asset has is not read (docs/specs/00144 D2).
        ratios[leg] = [closes.get(t) for t in h4_ts]
    return _B4Reads(h4_ts, h4_prices, ratios)


def _b4_inputs(reads: _B4Reads) -> _B4Inputs:
    """Both arms' positions, the twin's and the returns they are costed on, and no return of a book: of the build, the
    pre-flight reads this half and arm A's bar alone (`_b4_preflight_metrics`)."""
    h4_ts, h4_prices, ratios = reads
    fed = _ffill_btc(h4_prices)
    priced = fed | ratios
    arm_a, engaged_a = _b4_limited(_b4_ensemble(fed))
    raw_b = _b4_ensemble(priced)
    arm_b, engaged_b = _b4_limited(raw_b)
    no_borrow, _ = _b4_limited(borrow_unavailable(raw_b, _B4_LEGS, "BTC"))
    weights = _inverse_vol_weights(priced, lookback=_B2_LOOKBACK)
    first_weight = {leg: next((k for k, w in enumerate(weights) if leg in w), len(weights)) for leg in _B4_LEGS}
    returns = {a: _asset_returns(fed[a]) for a in h4_prices} | {leg: ratio_eur_returns(ratios[leg], fed["BTC"]) for leg in _B4_LEGS}
    return _B4Inputs(h4_ts, h4_prices, close_grid(h4_ts), returns, first_weight, arm_a, arm_b, no_borrow, engaged_a, engaged_b)


def _b4_engagement(inputs: _B4Inputs) -> dict:
    close, arm_b = inputs.close, inputs.arm_b
    shortfall = _b4_shortfall(arm_b)
    differ = per_year_positions_differ(inputs.arm_a | {leg: [0.0] * len(close) for leg in _B4_LEGS}, arm_b, close)
    return {
        "ratio_first_weight": inputs.first_weight,
        "primary_returns": len(close) - min(inputs.first_weight.values()),
        "ratio_held_per_year": {leg: per_year_counts([p != 0 for p in arm_b[leg]], close) for leg in _B4_LEGS},
        "stamps_positions_differ": sum(differ.values()),
        "positions_differ_per_year": differ,
        "turnover_b": book_turnover(arm_b),
        "turnover_b_per_year": per_year_turnover(arm_b, close),
        "shortfall_stamps_per_year": per_year_counts([s > 0 for s in shortfall], close),
        "shortfall_mean_per_year": per_year_means(shortfall, close),
        "carry_per_year": per_year_sums(shortfall_carry(shortfall, rate=_B4_CARRY_RATE), close),
        "limit_engaged_per_year": {name: per_year_counts(flags, close) for name, flags in inputs.engaged_b.items()},
        "arm_a_limit_engaged": {name: sum(flags) for name, flags in inputs.engaged_a.items()},
    }


def _b4_metrics(inputs: _B4Inputs, *, n_trials: int) -> dict:
    close, start = inputs.close, min(inputs.first_weight.values())
    if len(close) - start < 2:
        raise ValidationError(
            f"{len(close) - start} of its return indices follow a ratio leg's first weight, and the head-to-head from it needs 2"
        )
    net_b = _b4_net(inputs.arm_b, inputs.returns, stress=1.0)
    net_b_x15 = _b4_net(inputs.arm_b, inputs.returns, stress=1.5)
    net_t = _b4_net(inputs.no_borrow, inputs.returns, stress=1.0)
    bar_a, net_a, bench = _b4_arm_a_bar(inputs, n_trials=n_trials)
    slices_b, slices_bench = calendar_year_slices(net_b, inputs.h4_ts), calendar_year_slices(bench, inputs.h4_ts)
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
    for prefix, book, label, first in (
        ("", net_b, "full", 0),
        ("", net_b, "primary", start),
        ("no_borrow_", net_t, "primary", start),
    ):
        verdict = net_of_cost_verdict(book[first:], net_a[first:], mean_block=30, seed=42, n_resamples=_N_RESAMPLES)
        head_to_head[f"{prefix}head_to_head_mean_outperf_{label}"] = verdict["mean_outperformance"]
        head_to_head[f"{prefix}head_to_head_spa_p_{label}"] = verdict["spa_p_value"]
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
        "arm_a_passes": int(bar_a["passes"]),
        **{f"spa_p_decisive_b{block}_s{seed}": result["spa_p_value"] for (block, seed), result in grid.items()},
        **head_to_head,
        "no_borrow_ann_sharpe_noc": sharpe(net_t, periods_per_year=PPY_4H),
        "max_drawdown": max_drawdown(net_b),
        "arm_a_max_drawdown": max_drawdown(net_a),
        "max_drawdown_per_year": per_year_max_drawdown(net_b, close),
        "arm_a_max_drawdown_per_year": per_year_max_drawdown(net_a, close),
        "turnover_a": book_turnover(inputs.arm_a),
        "turnover_a_per_year": per_year_turnover(inputs.arm_a, close),
        **_b4_engagement(inputs),
    }


def _b4_preflight_metrics(inputs: _B4Inputs, *, n_trials: int) -> dict:
    """Arm A's anchors and bar and the engagement: no return of arm B or of the twin."""
    bar, net_a, bench = _b4_arm_a_bar(inputs, n_trials=n_trials)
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
        **_b4_engagement(inputs),
    }


def _b4_build(
    subject: str,
    compute: Callable[..., dict],
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None,
    accept_holes: bool,
) -> dict:
    if as_of is not None:
        raise SubjectError(
            f"{subject} evaluates a frozen set's 4h series, never the rolling dataset as of a day: drop --as-of and pass a "
            "frozen --dataset"
        )
    try:
        return compute(_b4_inputs(_b4_reads(subject, reader, dataset, window, accept_holes)), n_trials=_B4_N_TRIALS)
    except (AlphaError, BacktestError, BenchmarkError, FeatureError, RiskError, ValidationError) as exc:
        raise SubjectError(f"{_b2_over(subject, window)}: {exc}") from exc


def _build_b4_ratio_legs(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    return _b4_build("b4-ratio-legs", _b4_metrics, reader, dataset, window, as_of, accept_holes)


def _build_b4_ratio_legs_preflight(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    return _b4_build("b4-ratio-legs-preflight", _b4_preflight_metrics, reader, dataset, window, as_of, accept_holes)


# docs/specs/00144 D8's matrix and the two instrument findings its metrics show: a change to it is a new spec and a new
# trial, never an edit here.
def _b4_ratio_legs_verdict(m: dict) -> str | None:
    if not m["arm_a_passes"] or not any(*held.values() for held in m["ratio_held_per_year"].values()):
        return None
    if not m["passes"]:
        return "reject"
    if m["head_to_head_mean_outperf_primary"] > 0:
        return "adopt" if m["head_to_head_spa_p_primary"] < 0.05 else "park"
    return "reject"


# docs/specs/00144 D9's keys: the engagement both subjects carry, the trial's and the pre-flight's.
_B4_ENGAGEMENT_KEYS = frozenset(
    {
        "ratio_first_weight",
        "primary_returns",
        "ratio_held_per_year",
        "stamps_positions_differ",
        "positions_differ_per_year",
        "turnover_b",
        "turnover_b_per_year",
        "shortfall_stamps_per_year",
        "shortfall_mean_per_year",
        "carry_per_year",
        "limit_engaged_per_year",
        "arm_a_limit_engaged",
    }
)
_B4_METRIC_KEYS = _B4_ENGAGEMENT_KEYS | {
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
    "head_to_head_mean_outperf_primary",
    "head_to_head_spa_p_primary",
    "no_borrow_head_to_head_mean_outperf_primary",
    "no_borrow_head_to_head_spa_p_primary",
    "no_borrow_ann_sharpe_noc",
    "max_drawdown",
    "arm_a_max_drawdown",
    "max_drawdown_per_year",
    "arm_a_max_drawdown_per_year",
    "turnover_a",
    "turnover_a_per_year",
}
_B4_PREFLIGHT_KEYS = (
    _B2_ARM_A_BAR_KEYS
    | _B4_ENGAGEMENT_KEYS
    | {
        "arm_a_ann_sharpe_noc",
        "arm_a_ann_sharpe_noc_decisive",
        "arm_a_max_drawdown_full",
        "turnover_a",
        "arm_a_spot_drag_pct_yr",
        "benchmark_ann_sharpe_noc",
        "benchmark_ann_sharpe_noc_decisive",
    }
)


# docs/specs/00145 D2-D6: B4's leg reading, trial 58's books taken apart on a frozen set's full history — each ratio leg
# alone beside the ten EUR assets, as trial 58 costed arm B and as its borrow-free twin, and arm B's head-to-head by cost;
# no rule, no slot.
class _B4LegInputs(NamedTuple):
    trial: _B4Inputs
    first_weight: dict[str, int]
    books: dict[str, dict[str, dict[str, list[float]]]]
    engaged: dict[str, dict[str, dict[str, list[bool]]]]


def _b4_leg_inputs(reads: _B4Reads) -> _B4LegInputs:
    """Trial 58's books and each leg's two, keyed `carried` and `no_borrow`: positions, and no return of a book."""
    trial = _b4_inputs(reads)
    fed = _ffill_btc(reads.h4_prices)
    first_weight: dict[str, int] = {}
    books: dict[str, dict[str, dict[str, list[float]]]] = {}
    engaged: dict[str, dict[str, dict[str, list[bool]]]] = {}
    for leg in _B4_LEGS:
        priced = fed | {leg: reads.ratios[leg]}
        raw = _b4_ensemble(priced)
        weights = _inverse_vol_weights(priced, lookback=_B2_LOOKBACK)
        first_weight[leg] = next((k for k, w in enumerate(weights) if leg in w), len(weights))
        carried, engaged_carried = _b4_limited(raw)
        no_borrow, engaged_no_borrow = _b4_limited(borrow_unavailable(raw, _B4_LEGS, "BTC"))
        books[leg] = {"carried": carried, "no_borrow": no_borrow}
        engaged[leg] = {"carried": engaged_carried, "no_borrow": engaged_no_borrow}
    return _B4LegInputs(trial, first_weight, books, engaged)


def _b4_leg_engagement(inputs: _B4LegInputs) -> dict:
    trial, close = inputs.trial, inputs.trial.close
    n = len(close)
    cells: dict[str, dict] = {}
    for leg, by_funding in inputs.books.items():
        flat = trial.arm_a | {leg: [0.0] * n}
        for funding, book in by_funding.items():
            shortfall = _b4_shortfall(book)
            cell = {
                "held_per_year": per_year_counts([p != 0 for p in book[leg]], close),
                "positions_differ_per_year": per_year_positions_differ(flat, book, close),
                "turnover": book_turnover(book),
                "shortfall_stamps_per_year": per_year_counts([s > 0 for s in shortfall], close),
                "shortfall_mean_per_year": per_year_means(shortfall, close),
                "carry_per_year": per_year_sums(shortfall_carry(shortfall, rate=_B4_CARRY_RATE), close),
                "limit_engaged": {name: sum(flags) for name, flags in inputs.engaged[leg][funding].items()},
            }
            for key, value in cell.items():
                cells.setdefault(key, {}).setdefault(leg, {})[funding] = value
    carry = shortfall_carry(_b4_shortfall(trial.arm_b), rate=_B4_CARRY_RATE)
    legs_held = [sum(trial.arm_b[leg][k] for leg in _B4_LEGS) for k in range(n)]
    return {
        "first_weight": inputs.first_weight,
        "primary_returns": {leg: n - first for leg, first in inputs.first_weight.items()},
        **cells,
        "turnover_a": book_turnover(trial.arm_a),
        "turnover_b": book_turnover(trial.arm_b),
        # docs/specs/00145 D5: trial 58's BTC carry apportioned to its legs pro rata to their positions at each bar.
        "context_carry_by_leg": {
            leg: math.fsum(c * p / held if held else 0.0 for c, p, held in zip(carry, trial.arm_b[leg], legs_held))
            for leg in _B4_LEGS
        },
        "context_turnover_by_leg": {leg: book_turnover({leg: trial.arm_b[leg]}) for leg in _B4_LEGS}
        | {"EUR": book_turnover({a: trial.arm_b[a] for a in trial.arm_a})},
    }


def _b4_cost_layers(trial: _B4Inputs) -> dict[str, tuple[list[float], list[float]]]:
    """Arm B's book and arm A's, gross, net of their trading cost alone, and net of it and the carry, as trial 58 costed
    them (docs/specs/00145 D5)."""

    def trading(book: dict[str, list[float]], cost_per_side: float) -> list[float]:
        return net_of_cost(book, {i: trial.returns[i] for i in book}, cost_per_side=cost_per_side)

    return {
        "gross": (trading(trial.arm_b, 0.0), trading(trial.arm_a, 0.0)),
        "net_of_trading": (trading(trial.arm_b, _B2_COST_PER_SIDE), trading(trial.arm_a, _B2_COST_PER_SIDE)),
        "net": (_b4_net(trial.arm_b, trial.returns, stress=1.0), _b4_net(trial.arm_a, trial.returns, stress=1.0)),
    }


def _b4_leg_metrics(inputs: _B4LegInputs) -> dict:
    trial, close = inputs.trial, inputs.trial.close
    n = len(close)
    for leg, first in inputs.first_weight.items():
        if n - first < 2:
            raise ValidationError(
                f"{n - first} of its return indices follow {leg}'s first weight, and the head-to-head from it needs 2"
            )
    net_a = _b4_net(trial.arm_a, trial.returns, stress=1.0)
    cells: dict[str, dict] = {}
    for leg, by_funding in inputs.books.items():
        first = inputs.first_weight[leg]
        for funding, book in by_funding.items():
            net = _b4_net(book, trial.returns, stress=1.0)
            primary = net_of_cost_verdict(net[first:], net_a[first:], mean_block=30, seed=42, n_resamples=_N_RESAMPLES)
            full = net_of_cost_verdict(net, net_a, mean_block=30, seed=42, n_resamples=_N_RESAMPLES)
            cell = {
                "head_to_head_mean_outperf_primary": primary["mean_outperformance"],
                "head_to_head_spa_p_primary": primary["spa_p_value"],
                "head_to_head_mean_outperf_full": full["mean_outperformance"],
                "head_to_head_spa_p_full": full["spa_p_value"],
                "mean_outperf_per_year": per_year_means([x - a for x, a in zip(net, net_a, strict=True)], close),
                "ann_sharpe_noc_primary": sharpe(net[first:], periods_per_year=PPY_4H),
                "ann_sharpe_noc_full": sharpe(net, periods_per_year=PPY_4H),
                "max_drawdown_primary": max_drawdown(net[first:]),
                "max_drawdown_full": max_drawdown(net),
            }
            for key, value in cell.items():
                cells.setdefault(key, {}).setdefault(leg, {})[funding] = value
    start = min(trial.first_weight.values())
    context: dict[str, dict] = {"context_head_to_head_mean_outperf": {}, "context_head_to_head_spa_p": {}}
    for layer, (book, bench) in _b4_cost_layers(trial).items():
        verdict = net_of_cost_verdict(book[start:], bench[start:], mean_block=30, seed=42, n_resamples=_N_RESAMPLES)
        context["context_head_to_head_mean_outperf"][layer] = verdict["mean_outperformance"]
        context["context_head_to_head_spa_p"][layer] = verdict["spa_p_value"]
    return {
        **cells,
        "arm_a_ann_sharpe_noc_primary": {
            leg: sharpe(net_a[first:], periods_per_year=PPY_4H) for leg, first in inputs.first_weight.items()
        },
        "arm_a_ann_sharpe_noc_full": sharpe(net_a, periods_per_year=PPY_4H),
        "arm_a_max_drawdown_primary": {leg: max_drawdown(net_a[first:]) for leg, first in inputs.first_weight.items()},
        "arm_a_max_drawdown_full": max_drawdown(net_a),
        **context,
        **_b4_leg_engagement(inputs),
        "mean_block": 30,
        "seed": 42,
        "n_resamples": _N_RESAMPLES,
    }


def _build_b4_leg_reading(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    subject = "b4-leg-reading"
    if as_of is not None:
        raise SubjectError(
            f"{subject} evaluates a frozen set's 4h series, never the rolling dataset as of a day: drop --as-of and pass a "
            "frozen --dataset"
        )
    try:
        return _b4_leg_metrics(_b4_leg_inputs(_b4_reads(subject, reader, dataset, window, accept_holes)))
    except (AlphaError, BacktestError, BenchmarkError, FeatureError, RiskError, ValidationError) as exc:
        raise SubjectError(f"{_b2_over(subject, window)}: {exc}") from exc


# docs/specs/00145 D6's keys of the reading.
_B4_LEG_KEYS = frozenset(
    {
        "head_to_head_mean_outperf_primary",
        "head_to_head_spa_p_primary",
        "head_to_head_mean_outperf_full",
        "head_to_head_spa_p_full",
        "mean_outperf_per_year",
        "ann_sharpe_noc_primary",
        "ann_sharpe_noc_full",
        "max_drawdown_primary",
        "max_drawdown_full",
        "arm_a_ann_sharpe_noc_primary",
        "arm_a_ann_sharpe_noc_full",
        "arm_a_max_drawdown_primary",
        "arm_a_max_drawdown_full",
        "context_head_to_head_mean_outperf",
        "context_head_to_head_spa_p",
        "context_carry_by_leg",
        "context_turnover_by_leg",
        "first_weight",
        "primary_returns",
        "held_per_year",
        "positions_differ_per_year",
        "turnover",
        "shortfall_stamps_per_year",
        "shortfall_mean_per_year",
        "carry_per_year",
        "limit_engaged",
        "turnover_a",
        "turnover_b",
        "mean_block",
        "seed",
        "n_resamples",
    }
)


# docs/specs/00146 D2-D9: B4's trial 2, SOL/BTC alone beside the ten EUR assets in the adopted A2-4h ensemble, held each close
# to the book's own BTC, on the rolling set as of a day: trial 58's books, costing, limits, bar and rule.
_B4_SOL = "SOL/BTC"
_B4_SOL_N_TRIALS = 2  # docs/specs/00146 D8: B4's true count with this trial, fixed by the spec's hash; another is a new subject
_B4_SOL_SEEN_TO = datetime(2026, 3, 31, 20, tzinfo=UTC)  # docs/specs/00146 D6: the last close reading 6 read


def _b4_sol_reads(
    subject: str,
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None,
    accept_holes: bool,
) -> _B4Reads:
    """The union, the window's refusals and SOL/BTC's closes on its stamps, and no compute."""
    h4_ts, h4_prices = _capturing_union(reader, dataset, 240, window, as_of, accept_holes)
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
    try:
        if as_of is None:
            frame = reader.read_series(dataset, f"{_B4_SOL}/240.parquet", window=window)
        else:
            frame = reader.read_rolling(dataset, _B4_SOL, 240, as_of, window=window, accept_holes=accept_holes)
        closes = dict(zip(frame["ts"].to_list(), frame["close"].to_list(), strict=True))
    except pl.exceptions.PolarsError as exc:
        where = f"{dataset}/{_B4_SOL}/240.parquet" if as_of is None else f"{dataset} {_B4_SOL} at 240 minutes as of {as_of}"
        raise SubjectError(f"{where}: {exc}") from exc
    return _B4Reads(h4_ts, h4_prices, {_B4_SOL: [closes.get(t) for t in h4_ts]})


def _b4_sol_inputs(reads: _B4Reads) -> _B4Inputs:
    """Arm A and arm B in trial 58's shape, arm B — the ten EUR assets and SOL/BTC, the leg held to the book's own BTC — its
    own borrow-free book, so both `arm_b` and `no_borrow`; positions, and no return of a book."""
    h4_ts, h4_prices, ratios = reads
    fed = _ffill_btc(h4_prices)
    priced = fed | ratios
    arm_a, engaged_a = _b4_limited(_b4_ensemble(fed))
    arm_b, engaged_b = _b4_limited(borrow_unavailable(_b4_ensemble(priced), _B4_LEGS, "BTC"))
    weights = _inverse_vol_weights(priced, lookback=_B2_LOOKBACK)
    first_weight = {_B4_SOL: next((k for k, w in enumerate(weights) if _B4_SOL in w), len(weights))}
    returns = {a: _asset_returns(fed[a]) for a in h4_prices} | {_B4_SOL: ratio_eur_returns(ratios[_B4_SOL], fed["BTC"])}
    return _B4Inputs(h4_ts, h4_prices, close_grid(h4_ts), returns, first_weight, arm_a, arm_b, arm_b, engaged_a, engaged_b)


def _b4_sol_unseen(close: list[datetime]) -> int:
    return next((k for k, t in enumerate(close) if t > _B4_SOL_SEEN_TO), len(close))


def _b4_sol_engagement(inputs: _B4Inputs) -> dict:
    close, arm_b = inputs.close, inputs.arm_b
    shortfall = _b4_shortfall(arm_b)
    differ = per_year_positions_differ(inputs.arm_a | {_B4_SOL: [0.0] * len(close)}, arm_b, close)
    return {
        "ratio_first_weight": inputs.first_weight,
        "primary_returns": len(close) - inputs.first_weight[_B4_SOL],
        "unseen_returns": len(close) - _b4_sol_unseen(close),
        "ratio_held_per_year": {_B4_SOL: per_year_counts([p != 0 for p in arm_b[_B4_SOL]], close)},
        "stamps_positions_differ": sum(differ.values()),
        "positions_differ_per_year": differ,
        "turnover_b": book_turnover(arm_b),
        "turnover_b_per_year": per_year_turnover(arm_b, close),
        "shortfall_stamps_per_year": per_year_counts([s > 0 for s in shortfall], close),
        "shortfall_mean_per_year": per_year_means(shortfall, close),
        "shortfall_max": max(shortfall),
        "carry_per_year": per_year_sums(shortfall_carry(shortfall, rate=_B4_CARRY_RATE), close),
        "limit_engaged_per_year": {name: per_year_counts(flags, close) for name, flags in inputs.engaged_b.items()},
        "arm_a_limit_engaged": {name: sum(flags) for name, flags in inputs.engaged_a.items()},
    }


def _b4_sol_metrics(inputs: _B4Inputs, *, n_trials: int) -> dict:
    close = inputs.close
    start, unseen = inputs.first_weight[_B4_SOL], _b4_sol_unseen(close)
    if len(close) - start < 2:
        raise ValidationError(
            f"{len(close) - start} of its return indices follow SOL/BTC's first weight, and the head-to-head from it needs 2"
        )
    if len(close) - unseen < 2:
        raise ValidationError(
            f"{len(close) - unseen} of its return indices close after {_B4_SOL_SEEN_TO}, and the head-to-head over them needs 2"
        )
    net_b = _b4_net(inputs.arm_b, inputs.returns, stress=1.0)
    net_b_x15 = _b4_net(inputs.arm_b, inputs.returns, stress=1.5)
    bar_a, net_a, bench = _b4_arm_a_bar(inputs, n_trials=n_trials)
    slices_b, slices_bench = calendar_year_slices(net_b, inputs.h4_ts), calendar_year_slices(bench, inputs.h4_ts)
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
    for label, first in (("full", 0), ("primary", start), ("unseen", unseen)):
        verdict = net_of_cost_verdict(net_b[first:], net_a[first:], mean_block=30, seed=42, n_resamples=_N_RESAMPLES)
        head_to_head[f"head_to_head_mean_outperf_{label}"] = verdict["mean_outperformance"]
        head_to_head[f"head_to_head_spa_p_{label}"] = verdict["spa_p_value"]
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
        "arm_a_passes": int(bar_a["passes"]),
        **{f"spa_p_decisive_b{block}_s{seed}": result["spa_p_value"] for (block, seed), result in grid.items()},
        **head_to_head,
        "max_drawdown": max_drawdown(net_b),
        "arm_a_max_drawdown": max_drawdown(net_a),
        "max_drawdown_per_year": per_year_max_drawdown(net_b, close),
        "arm_a_max_drawdown_per_year": per_year_max_drawdown(net_a, close),
        "turnover_a": book_turnover(inputs.arm_a),
        "turnover_a_per_year": per_year_turnover(inputs.arm_a, close),
        **_b4_sol_engagement(inputs),
    }


def _b4_sol_preflight_metrics(inputs: _B4Inputs, *, n_trials: int) -> dict:
    bar, net_a, bench = _b4_arm_a_bar(inputs, n_trials=n_trials)
    seen = _b4_sol_unseen(inputs.close)
    turnover_a = book_turnover(inputs.arm_a)
    return {
        "arm_a_ann_sharpe_noc": sharpe(net_a, periods_per_year=PPY_4H),
        "arm_a_ann_sharpe_noc_decisive": sharpe(net_a[_DECISIVE_START:], periods_per_year=PPY_4H),
        "arm_a_max_drawdown_full": max_drawdown(net_a),
        "turnover_a": turnover_a,
        "arm_a_spot_drag_pct_yr": turnover_a / len(inputs.close) * _B2_COST_PER_SIDE * PPY_4H,
        "benchmark_ann_sharpe_noc": sharpe(bench, periods_per_year=PPY_4H),
        "benchmark_ann_sharpe_noc_decisive": sharpe(bench[_DECISIVE_START:], periods_per_year=PPY_4H),
        "arm_a_ann_sharpe_noc_seen": sharpe(net_a[:seen], periods_per_year=PPY_4H),
        "arm_a_ann_sharpe_noc_decisive_seen": sharpe(net_a[_DECISIVE_START:seen], periods_per_year=PPY_4H),
        "arm_a_max_drawdown_seen": max_drawdown(net_a[:seen]),
        **{key: int(bar[key]) if key in _B2_ARM_A_BAR_FLAGS else bar[key] for key in sorted(_B2_ARM_A_BAR_KEYS)},
        **_b4_sol_engagement(inputs),
    }


def _b4_sol_build(
    subject: str,
    compute: Callable[..., dict],
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None,
    accept_holes: bool,
) -> dict:
    try:
        reads = _b4_sol_reads(subject, reader, dataset, window, as_of, accept_holes)
        return compute(_b4_sol_inputs(reads), n_trials=_B4_SOL_N_TRIALS)
    except (AlphaError, BacktestError, BenchmarkError, FeatureError, RiskError, ValidationError) as exc:
        raise SubjectError(f"{_b2_over(subject, window)}: {exc}") from exc


def _build_b4_sol_noborrow_rolling(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    return _b4_sol_build("b4-sol-noborrow-rolling", _b4_sol_metrics, reader, dataset, window, as_of, accept_holes)


def _build_b4_sol_noborrow_rolling_preflight(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    return _b4_sol_build(
        "b4-sol-noborrow-rolling-preflight", _b4_sol_preflight_metrics, reader, dataset, window, as_of, accept_holes
    )


# docs/specs/00146 D9's keys.
_B4_SOL_ENGAGEMENT_KEYS = _B4_ENGAGEMENT_KEYS | {"unseen_returns", "shortfall_max"}
_B4_SOL_METRIC_KEYS = (
    (
        _B4_METRIC_KEYS
        - {"no_borrow_head_to_head_mean_outperf_primary", "no_borrow_head_to_head_spa_p_primary", "no_borrow_ann_sharpe_noc"}
    )
    | _B4_SOL_ENGAGEMENT_KEYS
    | {"head_to_head_mean_outperf_unseen", "head_to_head_spa_p_unseen"}
)
_B4_SOL_PREFLIGHT_KEYS = (
    _B4_PREFLIGHT_KEYS
    | _B4_SOL_ENGAGEMENT_KEYS
    | {"arm_a_ann_sharpe_noc_seen", "arm_a_ann_sharpe_noc_decisive_seen", "arm_a_max_drawdown_seen"}
)


# docs/specs/00147 D2-D9: B3's trial 1, the adopted A2-4h ensemble's long weights tilted at each close by their rank in the
# basket on trailing momentum, on a frozen set's full history: trial 58's arm A, limits, costing and bar.
_B3_SCORE_LOOKBACK = 180  # docs/specs/00147 D3: M, the closes a momentum score spans; another value is a new trial
_B3_STRENGTH = 0.5  # docs/specs/00147 D3: k, the tilt's strength; another value is a new trial
_B3_FLOOR = 8  # docs/specs/00147 D3: the basket size below which no close tilts, master plan §3's ~8 names to rank
_B3_N_TRIALS = 1  # docs/specs/00147 D7: B3's true count with this trial, fixed by the spec's hash; another is a new subject


class _B3Inputs(NamedTuple):
    h4_ts: list[datetime]
    h4_prices: dict[str, list[float | None]]
    close: list[datetime]
    returns: dict[str, list[float | None]]
    arm_a: dict[str, list[float]]
    arm_b: dict[str, list[float]]
    engaged_a: dict[str, list[bool]]
    engaged_b: dict[str, list[bool]]
    ranked: dict[str, list[int]]
    tilted: dict[str, list[int]]


def _b3_reads(
    subject: str, reader: ObservedReader, dataset: str, window: tuple[str, str] | None, accept_holes: bool
) -> tuple[list[datetime], dict[str, list[float | None]]]:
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
    return h4_ts, h4_prices


def _b3_ensemble(
    prices: dict[str, list[float | None]],
) -> tuple[dict[str, list[float]], dict[str, list[int]], dict[str, list[int]]]:
    """`_b4_ensemble` with each arm's book tilted; each arm's basket size and count of longs tilted per close, keyed by the
    arm."""
    books = {
        f"{'-'.join(map(str, lookbacks))}@{target_vol}": b3_book_returns(
            prices,
            config=A2Config(
                lookbacks=lookbacks,
                short="off",
                target_vol=target_vol,
                vol_lookback=_B2_LOOKBACK,
                basket_lookback=_B2_LOOKBACK,
                periods_per_year=PPY_4H,
            ),
            score_lookback=_B3_SCORE_LOOKBACK,
            strength=_B3_STRENGTH,
            floor=_B3_FLOOR,
        )
        for lookbacks, target_vol in _B2_A2_ARMS
    }
    arms = [book["asset_positions"] for book in books.values()]
    positions = {i: [statistics.mean(arm[i][k] for arm in arms) for k in range(len(prices["BTC"]) - 1)] for i in prices}
    return positions, {arm: book["ranked"] for arm, book in books.items()}, {arm: book["tilted"] for arm, book in books.items()}


def _b3_inputs(reads: tuple[list[datetime], dict[str, list[float | None]]]) -> _B3Inputs:
    """Both arms' positions and the returns they are costed on, and no return of a book."""
    h4_ts, h4_prices = reads
    fed = _ffill_btc(h4_prices)
    arm_a, engaged_a = _b4_limited(_b4_ensemble(fed))
    raw_b, ranked, tilted = _b3_ensemble(fed)
    arm_b, engaged_b = _b4_limited(raw_b)
    returns = {a: _asset_returns(fed[a]) for a in h4_prices}
    return _B3Inputs(h4_ts, h4_prices, close_grid(h4_ts), returns, arm_a, arm_b, engaged_a, engaged_b, ranked, tilted)


def _b3_first_engaged(inputs: _B3Inputs) -> int:
    """The first return index at which arm B's positions differ from arm A's, the length when none does."""
    n = len(inputs.close)
    return next((k for k in range(n) if any(inputs.arm_b[a][k] != inputs.arm_a[a][k] for a in inputs.arm_a)), n)


def _b3_engagement(inputs: _B3Inputs) -> dict:
    close, start = inputs.close, _b3_first_engaged(inputs)
    differ = per_year_positions_differ(inputs.arm_a, inputs.arm_b, close)
    return {
        "tilt_first_engaged": start,
        "primary_returns": len(close) - start,
        "stamps_positions_differ": sum(differ.values()),
        "positions_differ_per_year": differ,
        "tilted_per_year": {arm: per_year_counts([c > 0 for c in counts], close) for arm, counts in inputs.tilted.items()},
        "ranked_assets_histogram": {
            arm: {str(m): counts.count(m) for m in range(len(inputs.arm_a) + 1)} for arm, counts in inputs.ranked.items()
        },
        "ranked_assets_mean": {arm: statistics.fmean(counts) for arm, counts in inputs.ranked.items()},
        "turnover_b": book_turnover(inputs.arm_b),
        "turnover_b_per_year": per_year_turnover(inputs.arm_b, close),
        "limit_engaged_per_year": {name: per_year_counts(flags, close) for name, flags in inputs.engaged_b.items()},
        "arm_a_limit_engaged": {name: sum(flags) for name, flags in inputs.engaged_a.items()},
    }


def _b3_metrics(inputs: _B3Inputs, *, n_trials: int) -> dict:
    close, start = inputs.close, _b3_first_engaged(inputs)
    if len(close) - start < 2:
        raise ValidationError(
            f"{len(close) - start} of its return indices follow the tilt's first engagement, and the head-to-head from it needs 2"
        )
    net_b = _b4_net(inputs.arm_b, inputs.returns, stress=1.0)
    net_b_x15 = _b4_net(inputs.arm_b, inputs.returns, stress=1.5)
    bar_a, net_a, bench = _b4_arm_a_bar(inputs, n_trials=n_trials)
    slices_b, slices_bench = calendar_year_slices(net_b, inputs.h4_ts), calendar_year_slices(bench, inputs.h4_ts)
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
        "arm_a_passes": int(bar_a["passes"]),
        **{f"spa_p_decisive_b{block}_s{seed}": result["spa_p_value"] for (block, seed), result in grid.items()},
        **head_to_head,
        "max_drawdown": max_drawdown(net_b),
        "arm_a_max_drawdown": max_drawdown(net_a),
        "max_drawdown_per_year": per_year_max_drawdown(net_b, close),
        "arm_a_max_drawdown_per_year": per_year_max_drawdown(net_a, close),
        "turnover_a": book_turnover(inputs.arm_a),
        "turnover_a_per_year": per_year_turnover(inputs.arm_a, close),
        **_b3_engagement(inputs),
    }


def _b3_preflight_metrics(inputs: _B3Inputs, *, n_trials: int) -> dict:
    """Arm A's anchors and bar and the engagement: no return of arm B."""
    bar, net_a, bench = _b4_arm_a_bar(inputs, n_trials=n_trials)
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
        **_b3_engagement(inputs),
    }


def _b3_build(
    subject: str,
    compute: Callable[..., dict],
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None,
    accept_holes: bool,
) -> dict:
    if as_of is not None:
        raise SubjectError(
            f"{subject} evaluates a frozen set's 4h series, never the rolling dataset as of a day: drop --as-of and pass a "
            "frozen --dataset"
        )
    try:
        return compute(_b3_inputs(_b3_reads(subject, reader, dataset, window, accept_holes)), n_trials=_B3_N_TRIALS)
    except (AlphaError, BacktestError, BenchmarkError, FeatureError, RiskError, ValidationError) as exc:
        raise SubjectError(f"{_b2_over(subject, window)}: {exc}") from exc


def _build_b3_rank_tilt(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    return _b3_build("b3-rank-tilt", _b3_metrics, reader, dataset, window, as_of, accept_holes)


def _build_b3_rank_tilt_preflight(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    return _b3_build("b3-rank-tilt-preflight", _b3_preflight_metrics, reader, dataset, window, as_of, accept_holes)


# docs/specs/00147 D7's matrix and the two instrument findings its metrics show: a change to it is a new spec and a new
# trial, never an edit here.
def _b3_rank_tilt_verdict(m: dict) -> str | None:
    if not m["arm_a_passes"] or not m["stamps_positions_differ"]:
        return None
    if not m["passes"]:
        return "reject"
    if m["head_to_head_mean_outperf_primary"] > 0:
        return "adopt" if m["head_to_head_spa_p_primary"] < 0.05 else "park"
    return "reject"


# docs/specs/00147 D8's keys: the engagement both subjects carry, the trial's and the pre-flight's.
_B3_ENGAGEMENT_KEYS = frozenset(
    {
        "tilt_first_engaged",
        "primary_returns",
        "stamps_positions_differ",
        "positions_differ_per_year",
        "tilted_per_year",
        "ranked_assets_histogram",
        "ranked_assets_mean",
        "turnover_b",
        "turnover_b_per_year",
        "limit_engaged_per_year",
        "arm_a_limit_engaged",
    }
)
_B3_METRIC_KEYS = _B3_ENGAGEMENT_KEYS | {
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
    "head_to_head_mean_outperf_primary",
    "head_to_head_spa_p_primary",
    "max_drawdown",
    "arm_a_max_drawdown",
    "max_drawdown_per_year",
    "arm_a_max_drawdown_per_year",
    "turnover_a",
    "turnover_a_per_year",
}
_B3_PREFLIGHT_KEYS = (
    _B2_ARM_A_BAR_KEYS
    | _B3_ENGAGEMENT_KEYS
    | {
        "arm_a_ann_sharpe_noc",
        "arm_a_ann_sharpe_noc_decisive",
        "arm_a_max_drawdown_full",
        "turnover_a",
        "arm_a_spot_drag_pct_yr",
        "benchmark_ann_sharpe_noc",
        "benchmark_ann_sharpe_noc_decisive",
    }
)


# docs/specs/00148 D2-D8: B3's trial 2, trial 1's tilt on a 540-close score; trial 1's ensemble, inputs and build
# copied, not parameterised, since record 60's replay reads them unchanged.
_B3_SLOW_SCORE_LOOKBACK = 540  # docs/specs/00148 D3: M, 90 days of 4h closes; another value is a new trial
_B3_SLOW_N_TRIALS = 2  # docs/specs/00148 D7: B3's true count with this trial, fixed by the spec's hash; another is a new subject


def _b3_slow_ensemble(
    prices: dict[str, list[float | None]],
) -> tuple[dict[str, list[float]], dict[str, list[int]], dict[str, list[int]]]:
    """`_b3_ensemble` on the 540-close score."""
    books = {
        f"{'-'.join(map(str, lookbacks))}@{target_vol}": b3_book_returns(
            prices,
            config=A2Config(
                lookbacks=lookbacks,
                short="off",
                target_vol=target_vol,
                vol_lookback=_B2_LOOKBACK,
                basket_lookback=_B2_LOOKBACK,
                periods_per_year=PPY_4H,
            ),
            score_lookback=_B3_SLOW_SCORE_LOOKBACK,
            strength=_B3_STRENGTH,
            floor=_B3_FLOOR,
        )
        for lookbacks, target_vol in _B2_A2_ARMS
    }
    arms = [book["asset_positions"] for book in books.values()]
    positions = {i: [statistics.mean(arm[i][k] for arm in arms) for k in range(len(prices["BTC"]) - 1)] for i in prices}
    return positions, {arm: book["ranked"] for arm, book in books.items()}, {arm: book["tilted"] for arm, book in books.items()}


def _b3_slow_inputs(reads: tuple[list[datetime], dict[str, list[float | None]]]) -> _B3Inputs:
    """`_b3_inputs` with arm B on the 540-close score."""
    h4_ts, h4_prices = reads
    fed = _ffill_btc(h4_prices)
    arm_a, engaged_a = _b4_limited(_b4_ensemble(fed))
    raw_b, ranked, tilted = _b3_slow_ensemble(fed)
    arm_b, engaged_b = _b4_limited(raw_b)
    returns = {a: _asset_returns(fed[a]) for a in h4_prices}
    return _B3Inputs(h4_ts, h4_prices, close_grid(h4_ts), returns, arm_a, arm_b, engaged_a, engaged_b, ranked, tilted)


def _b3_slow_build(
    subject: str,
    compute: Callable[..., dict],
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None,
    accept_holes: bool,
) -> dict:
    if as_of is not None:
        raise SubjectError(
            f"{subject} evaluates a frozen set's 4h series, never the rolling dataset as of a day: drop --as-of and pass a "
            "frozen --dataset"
        )
    try:
        return compute(_b3_slow_inputs(_b3_reads(subject, reader, dataset, window, accept_holes)), n_trials=_B3_SLOW_N_TRIALS)
    except (AlphaError, BacktestError, BenchmarkError, FeatureError, RiskError, ValidationError) as exc:
        raise SubjectError(f"{_b2_over(subject, window)}: {exc}") from exc


def _build_b3_tilt_slow(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    return _b3_slow_build("b3-tilt-slow", _b3_metrics, reader, dataset, window, as_of, accept_holes)


def _build_b3_tilt_slow_preflight(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    return _b3_slow_build("b3-tilt-slow-preflight", _b3_preflight_metrics, reader, dataset, window, as_of, accept_holes)


# docs/specs/00149 D2-D9: B3's trial 3, trial 1's tilt with a BTC short while A1's confirmed-bear state holds on BTC: trial
# 1's reads, ensemble, metrics and engagement, trial 58's arm A, limits, costing and bar.
_B3_OVERLAY_WINDOW = 1200  # docs/specs/00149 D3: A1's 200-day SMA in 4h closes; another value is a new trial
_B3_OVERLAY_BAND = 0.0  # docs/specs/00149 D3: A1's short band, records 15-16's; another value is a new trial
_B3_OVERLAY_LOOKBACKS = (120, 360, 720)  # docs/specs/00149 D3: A1's 20, 60 and 120 days in 4h closes
_B3_OVERLAY_FRACTION = 0.5  # docs/specs/00149 D3: the short, a fraction of the book's long gross; another is a new trial
_B3_OVERLAY_N_TRIALS = 3  # docs/specs/00149 D8: B3's true count with this trial, fixed by the spec's hash; another is a new subject


class _B3OverlayInputs(NamedTuple):
    trial: _B3Inputs
    no_borrow: dict[str, list[float]]
    state: list[bool]
    short: list[float]


def _b3_overlay_inputs(reads: tuple[list[datetime], dict[str, list[float | None]]]) -> _B3OverlayInputs:
    """`_b3_inputs` with arm B carrying the BTC short, its borrow-free twin beside it, and no return of a book."""
    h4_ts, h4_prices = reads
    fed = _ffill_btc(h4_prices)
    arm_a, engaged_a = _b4_limited(_b4_ensemble(fed))
    raw_b, ranked, tilted = _b3_ensemble(fed)
    state = btc_short_state(fed["BTC"], window=_B3_OVERLAY_WINDOW, band=_B3_OVERLAY_BAND, lookbacks=_B3_OVERLAY_LOOKBACKS)
    short = overlay_short(raw_b, state, fraction=_B3_OVERLAY_FRACTION)
    arm_b, engaged_b = _b4_limited(with_btc_short(raw_b, short, borrow=True))
    no_borrow, _ = _b4_limited(with_btc_short(raw_b, short, borrow=False))
    returns = {a: _asset_returns(fed[a]) for a in h4_prices}
    trial = _B3Inputs(h4_ts, h4_prices, close_grid(h4_ts), returns, arm_a, arm_b, engaged_a, engaged_b, ranked, tilted)
    return _B3OverlayInputs(trial, no_borrow, state, short)


def _b3_overlay_engagement(inputs: _B3OverlayInputs) -> dict:
    close, short = inputs.trial.close, inputs.short
    shortfall = _b4_shortfall(inputs.trial.arm_b)
    return {
        "short_state_per_year": per_year_counts(inputs.state, close),
        "overlay_per_year": per_year_counts([s > 0 for s in short], close),
        "overlay_first_engaged": next((k for k, s in enumerate(short) if s > 0), len(close)),
        "shortfall_stamps_per_year": per_year_counts([s > 0 for s in shortfall], close),
        "shortfall_mean_per_year": per_year_means(shortfall, close),
        "shortfall_max": max(shortfall),
        "carry_per_year": per_year_sums(shortfall_carry(shortfall, rate=_B4_CARRY_RATE), close),
    }


def _b3_overlay_metrics(inputs: _B3OverlayInputs, *, n_trials: int) -> dict:
    trial = inputs.trial
    metrics = _b3_metrics(trial, n_trials=n_trials)
    start = _b3_first_engaged(trial)
    net_a = _b4_net(trial.arm_a, trial.returns, stress=1.0)
    net_t = _b4_net(inputs.no_borrow, trial.returns, stress=1.0)
    verdict = net_of_cost_verdict(net_t[start:], net_a[start:], mean_block=30, seed=42, n_resamples=_N_RESAMPLES)
    return {
        **metrics,
        "no_borrow_ann_sharpe_noc": sharpe(net_t, periods_per_year=PPY_4H),
        "no_borrow_head_to_head_mean_outperf_primary": verdict["mean_outperformance"],
        "no_borrow_head_to_head_spa_p_primary": verdict["spa_p_value"],
        **_b3_overlay_engagement(inputs),
    }


def _b3_overlay_preflight_metrics(inputs: _B3OverlayInputs, *, n_trials: int) -> dict:
    """No return of arm B or of its twin."""
    return {**_b3_preflight_metrics(inputs.trial, n_trials=n_trials), **_b3_overlay_engagement(inputs)}


def _b3_overlay_build(
    subject: str,
    compute: Callable[..., dict],
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None,
    accept_holes: bool,
) -> dict:
    if as_of is not None:
        raise SubjectError(
            f"{subject} evaluates a frozen set's 4h series, never the rolling dataset as of a day: drop --as-of and pass a "
            "frozen --dataset"
        )
    try:
        return compute(_b3_overlay_inputs(_b3_reads(subject, reader, dataset, window, accept_holes)), n_trials=_B3_OVERLAY_N_TRIALS)
    except (AlphaError, BacktestError, BenchmarkError, FeatureError, RiskError, ValidationError) as exc:
        raise SubjectError(f"{_b2_over(subject, window)}: {exc}") from exc


def _build_b3_btc_overlay(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    return _b3_overlay_build("b3-btc-overlay", _b3_overlay_metrics, reader, dataset, window, as_of, accept_holes)


def _build_b3_btc_overlay_preflight(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    return _b3_overlay_build(
        "b3-btc-overlay-preflight", _b3_overlay_preflight_metrics, reader, dataset, window, as_of, accept_holes
    )


# docs/specs/00149 D8's matrix and the two instrument findings its metrics show: a change to it is a new spec and a new
# trial, never an edit here.
def _b3_btc_overlay_verdict(m: dict) -> str | None:
    if not m["arm_a_passes"] or not any(m["overlay_per_year"].values()):
        return None
    if not m["passes"]:
        return "reject"
    if m["head_to_head_mean_outperf_primary"] > 0:
        return "adopt" if m["head_to_head_spa_p_primary"] < 0.05 else "park"
    return "reject"


# docs/specs/00149 D9's keys.
_B3_OVERLAY_ENGAGEMENT_KEYS = frozenset(
    {
        "short_state_per_year",
        "overlay_per_year",
        "overlay_first_engaged",
        "shortfall_stamps_per_year",
        "shortfall_mean_per_year",
        "shortfall_max",
        "carry_per_year",
    }
)
_B3_OVERLAY_METRIC_KEYS = (
    _B3_METRIC_KEYS
    | _B3_OVERLAY_ENGAGEMENT_KEYS
    | {"no_borrow_ann_sharpe_noc", "no_borrow_head_to_head_mean_outperf_primary", "no_borrow_head_to_head_spa_p_primary"}
)
_B3_OVERLAY_PREFLIGHT_KEYS = _B3_PREFLIGHT_KEYS | _B3_OVERLAY_ENGAGEMENT_KEYS


# docs/specs/00150 D2-D6: C2's lead-lag reading.
class _C2ReadingInputs(NamedTuple):
    grid: list[datetime]
    years: list[int]
    leader: dict
    returns: list[float | None]
    sigma: list[float | None]
    signals: dict[str, list[int]]
    followers: dict[str, dict]


def _c2_reads(reader: ObservedReader, dataset: str, subject: str) -> dict[str, tuple[list[datetime], list[float]]]:
    reads = {}
    for pair in (LEADER, *FOLLOWERS):
        relpath = f"{pair}/15.parquet"
        try:
            frame = reader.read_series(dataset, relpath)
            ts, close = frame["ts"].to_list(), frame["close"].to_list()
        except (pl.exceptions.PolarsError, OSError) as exc:
            raise SubjectError(f"{dataset}/{relpath}: {exc}") from exc
        for stamp, value in zip(ts, close, strict=True):
            if value is None or not value > 0:
                raise SubjectError(
                    f"{_b2_over(subject, None)}: {dataset}/{relpath}: a close that is not a positive number at {stamp.isoformat()}"
                )
        reads[pair] = (ts, close)
    return reads


def _c2_reading_inputs(reads: dict[str, tuple[list[datetime], list[float]]], subject: str) -> _C2ReadingInputs:
    """The half the data-gated case runs over the real set, so it computes no forward return (docs/specs/00150 D6, D7)."""
    grid, leader_close = reads[LEADER]
    returns = log_returns(grid, leader_close)
    sigma = trailing_std(returns, window=SIGMA_WINDOW)
    signed = {
        f"L{lag}|th{threshold}": signals(moves(returns, lag=lag), sigma, lag=lag, threshold=threshold)
        for lag in LAGS
        for threshold in THRESHOLDS
    }
    followers = {}
    for follower in FOLLOWERS:
        ts, close = reads[follower]
        closes, n_on, n_off = on_grid(grid, ts, close)
        if n_on == 0:
            raise SubjectError(f"{subject}: {follower} has no stamp on the leader's grid")
        followers[follower] = {
            "closes": closes,
            "bars": len(ts),
            "first_stamp": int(ts[0].timestamp()),
            "on_grid": n_on,
            "off_grid": n_off,
        }
    leader = {
        "bars": len(grid),
        "first_stamp": int(grid[0].timestamp()),
        "last_stamp": int(grid[-1].timestamp()),
        "non_15m_steps": sum(grid[i] - grid[i - 1] != STEP for i in range(1, len(grid))),
        "sigma_warm_index": next((i for i, s in enumerate(sigma) if s is not None), -1),
    }
    return _C2ReadingInputs(grid, [stamp.year for stamp in grid], leader, returns, sigma, signed, followers)


def _c2_reading_metrics(inputs: _C2ReadingInputs) -> dict:
    grid, years = inputs.grid, inputs.years
    forward = {f: {h: forward_returns(grid, c["closes"], horizon=h) for h in HORIZONS} for f, c in inputs.followers.items()}
    cells = {}
    for follower in FOLLOWERS:
        for lag in LAGS:
            for threshold in THRESHOLDS:
                signal = inputs.signals[f"L{lag}|th{threshold}"]
                for horizon in HORIZONS:
                    for side in SIDES:
                        cell = cell_reads(signal, side, forward[follower][horizon], years)
                        cells[cell_name(follower, lag, threshold, horizon, side)] = cell
    move = {lag: moves(inputs.returns, lag=lag) for lag in LAGS}
    # Each year's moves masked to None outside it, so each meets its own stamp's forward return in `rank_ic`.
    masked = {
        lag: {year: [x if y == year else None for x, y in zip(move[lag], years, strict=True)] for year in set(years)}
        for lag in LAGS
    }
    context: dict[str, dict] = {}
    for follower in FOLLOWERS:
        for lag in LAGS:
            for horizon in HORIZONS:
                ahead = forward[follower][horizon]
                ics = {str(year): rank_ic(masked[lag][year], ahead) for year in sorted(set(years))}
                context.setdefault(follower, {})[f"L{lag}|H{horizon}"] = {
                    "rank_ic_per_year": {year: ic for year, ic in ics.items() if ic is not None},
                    "drift_per_year": {year: statistics.fmean(ys) for year, ys in per_year(ahead, years).items() if ys},
                }
    counts = {}
    for key, signal in inputs.signals.items():
        for side in SIDES:
            want = 1 if side == "up" else -1
            by_year = {year: len(hits) for year, hits in per_year([1.0 if s == want else None for s in signal], years).items()}
            counts[f"{key}|{side}"] = {"per_year": by_year, "total": sum(by_year.values())}
    return {
        "cells": cells,
        "context": context,
        "signals": counts,
        "followers": {f: {k: v for k, v in c.items() if k != "closes"} for f, c in inputs.followers.items()},
        "leader": inputs.leader,
        "cost_round_trip": COST_ROUND_TRIP,
        "sigma_window": SIGMA_WINDOW,
        "mean_block": MEAN_BLOCK,
        "n_resamples": N_RESAMPLES,
        "seed": SEED,
    }


def _build_c2_lead_lag_reading(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    subject = "c2-lead-lag-reading"
    if as_of is not None:
        raise SubjectError(f"{subject} evaluates the frozen 15m set whole, never the rolling dataset as of a day: drop --as-of")
    if window is not None:
        raise SubjectError(
            f"{_b2_over(subject, window)}: it reads the frozen 15m set whole, and the scale's trailing day reaches back past any "
            "window's first stamp; drop --window"
        )
    try:
        return _c2_reading_metrics(_c2_reading_inputs(_c2_reads(reader, dataset, subject), subject))
    except (AlphaError, ValidationError) as exc:
        raise SubjectError(f"{_b2_over(subject, window)}: {exc}") from exc


# docs/specs/00150 D6's keys.
_C2_READING_KEYS = frozenset(
    {"cells", "context", "signals", "followers", "leader", "cost_round_trip", "sigma_window", "mean_block", "n_resamples", "seed"}
)


# docs/specs/00151 D3-D5: C1's maker-fill reading. The columns known at the post, the inputs half's whole view of a row.
_C1_INPUT_COLUMNS = (
    "ts",
    "pair",
    "side",
    "size",
    "mid_at_post",
    "spread_at_post_bps",
    "stale_seconds_at_post",
    "queue_ahead_qty",
    "queue_ahead_notional",
    "our_qty",
)
_C1_FILL_PARAMS = {
    "grid_s": 15,
    "horizon_s": 900,
    "cancel_after_s": 5,
    "stale_s": 30,
    "size_rungs": [0, 1],
    "mid_offsets_s": [60, 900, 3600],
    "depth": 100,
}


def _frozen_pair_set_reads(
    reader: ObservedReader, dataset: str, subject: str, *, params: dict, whose: str
) -> tuple[dict, dict[str, pl.DataFrame]]:
    """The build receives the reader alone, whose root is the data root the manifest sits under."""
    over = _b2_over(subject, None)
    try:
        manifest = read_manifest(reader._root / dataset / "manifest.json")
    except (ManifestError, OSError) as exc:
        raise SubjectError(f"{over}: {dataset}/manifest.json cannot be read: {exc}") from exc
    relpaths: dict[str, list[str]] = {}
    for relpath in sorted(manifest.series):
        relpaths.setdefault("/".join(relpath.split("/")[:2]), []).append(relpath)
    missing = [pair for pair in alpha_c1.PAIRS if pair not in relpaths]
    extra = sorted(set(relpaths) - set(alpha_c1.PAIRS))
    if missing or extra:
        raise SubjectError(
            f"{over}: {dataset}/manifest.json's pairs are not the twelve it reads: missing {', '.join(missing) or 'none'}, "
            f"extra {', '.join(extra) or 'none'}"
        )
    outside = [
        relpath
        for relpath, leaf in sorted(manifest.series.items())
        if leaf["first_ts"] is not None
        and (
            datetime.fromisoformat(leaf["first_ts"]) < alpha_c1.SPAN[0]
            or datetime.fromisoformat(leaf["last_ts"]) >= alpha_c1.SPAN[1]
        )
    ]
    if outside:
        raise SubjectError(
            f"{over}: {dataset}/manifest.json's day files {', '.join(outside)} lie outside the span "
            f"[{alpha_c1.SPAN[0].isoformat()}, {alpha_c1.SPAN[1].isoformat()})"
        )
    records = manifest.provenance.get("pairs")
    lacking = [pair for pair in alpha_c1.PAIRS if not isinstance(records, dict) or not isinstance(records.get(pair), dict)]
    if lacking:
        raise SubjectError(f"{over}: {dataset}/manifest.json's provenance holds no day records for {', '.join(lacking)}")
    held = manifest.provenance.get("params")
    held = held if isinstance(held, dict) else {}
    off = [f"{name} {held.get(name)!r}, not {value!r}" for name, value in params.items() if held.get(name) != value]
    if off:
        raise SubjectError(f"{over}: {dataset}/manifest.json's params are not {whose}: {'; '.join(off)}")
    frames = {}
    for pair in alpha_c1.PAIRS:
        days = []
        for relpath in relpaths[pair]:
            try:
                days.append(reader.read_series(dataset, relpath))
            except (pl.exceptions.PolarsError, OSError) as exc:
                raise SubjectError(f"{dataset}/{relpath}: {exc}") from exc
        frames[pair] = pl.concat(days)
    return manifest.provenance, frames


def _c1_reads(reader: ObservedReader, dataset: str, subject: str) -> tuple[dict, dict[str, pl.DataFrame]]:
    return _frozen_pair_set_reads(reader, dataset, subject, params=_C1_FILL_PARAMS, whose="the fill model's")


def _c1_reading_inputs(frames: dict[str, pl.DataFrame], provenance: dict) -> dict:
    coverage = {}
    for pair, frame in frames.items():
        entries = list(provenance["pairs"][pair].values())
        posts = frame.with_columns(month=pl.col("ts").dt.strftime("%Y-%m"))
        months: dict[str, dict] = {}
        for month in alpha_c1.MONTHS:
            for side in alpha_c1.SIDES:
                for size in alpha_c1.SIZES:
                    rows = posts.filter((pl.col("month") == month) & (pl.col("side") == side) & (pl.col("size") == size))
                    leaves = {"posts": rows.height, "stale_seconds_null": rows["stale_seconds_at_post"].null_count()}
                    if rows.height:
                        leaves["queue_ahead_notional_mean"] = rows["queue_ahead_notional"].mean()
                        leaves["spread_at_post_bps_mean"] = rows["spread_at_post_bps"].mean()
                    months.setdefault(month, {})[f"{side}|S{size}"] = leaves
        coverage[pair] = {
            "days": frame["ts"].dt.date().n_unique(),
            "skipped_no_quote": sum(entry["skipped_no_quote"] for entry in entries),
            "skipped_stale": sum(entry["skipped_stale"] for entry in entries),
            "hours_unanchored": sum(len(entry["hours_unanchored"]) for entry in entries),
            "hours_absent": sum(len(entry["hours_absent"]) for entry in entries),
            "trades_absent": sum(len(entry["trades_absent"]) for entry in entries),
            "months": months,
        }
    return coverage


def _c1_reading_metrics(frames: dict[str, pl.DataFrame]) -> dict:
    return {
        "fill_table": {pair: alpha_c1.fill_table(frame) for pair, frame in frames.items()},
        "cells": {
            alpha_c1.cell_name(pair, threshold, size, side): alpha_c1.reversal_cells(
                frame, threshold=threshold, size=size, side=side
            )
            for pair, frame in frames.items()
            for threshold in alpha_c1.THRESHOLDS
            for size in alpha_c1.SIZES
            for side in alpha_c1.SIDES
        },
        "constants": {
            "maker_round_trip": alpha_c1.MAKER_ROUND_TRIP,
            "horizons_s": list(alpha_c1.HORIZONS_S),
            "thresholds": list(alpha_c1.THRESHOLDS),
            "mean_block": alpha_c1.MEAN_BLOCK,
            "n_resamples": alpha_c1.N_RESAMPLES,
            "seed": alpha_c1.SEED,
            "grid_s": _C1_FILL_PARAMS["grid_s"],
            "horizon_s": _C1_FILL_PARAMS["horizon_s"],
        },
    }


def _build_c1_maker_fill_reading(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    subject = "c1-maker-fill-reading"
    if as_of is not None:
        raise SubjectError(f"{subject} evaluates a frozen l2-fills set whole, never the rolling dataset as of a day: drop --as-of")
    if window is not None:
        raise SubjectError(
            f"{_b2_over(subject, window)}: it reads the frozen l2-fills set whole, and the scale's trailing day reaches back "
            "past any window's first stamp; drop --window"
        )
    try:
        provenance, frames = _c1_reads(reader, dataset, subject)
        coverage = _c1_reading_inputs({pair: frame.select(_C1_INPUT_COLUMNS) for pair, frame in frames.items()}, provenance)
        return {**_c1_reading_metrics(frames), "coverage": coverage}
    except (AlphaError, ValidationError) as exc:
        raise SubjectError(f"{_b2_over(subject, window)}: {exc}") from exc


# docs/specs/00151 D3 and D4's keys.
_C1_READING_KEYS = frozenset({"fill_table", "cells", "coverage", "constants"})


# docs/specs/00152 D7: P1's true count with this record.
_P1_REVALIDATION_N_TRIALS = 6


def _build_p1_revalidation(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    if window is not None:
        raise SubjectError(
            f"{_b2_over('p1-revalidation', window)}: it scores a slice of the full build, so it reads no window; drop --window"
        )
    *_, h4_ts, h4_prices, result = _crossfreq_book(reader, dataset, None, as_of, accept_holes)
    bench = benchmark_4h_net_of_cost(h4_prices, cost_per_side=BENCH_COST_PER_SIDE)
    try:
        return revalidation_metrics(result.governed_net, result.ungoverned_net, bench, h4_ts, n_trials=_P1_REVALIDATION_N_TRIALS)
    except RevalidationError as exc:
        raise SubjectError(f"{_b2_over('p1-revalidation', None)} of {dataset}: {exc}") from exc


# docs/specs/00154 D7: P1's true count with this record.
_P1_REPRICE_N_TRIALS = 7
# docs/specs/00154 D3's pick, a-rung2-box.
_P1_REPRICE_CONFIG = replace(_RECORD44_CONFIG, fee_per_side=0.004124, spread_per_side=0.0020)


def _build_p1_reprice(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    if window is not None:
        raise SubjectError(
            f"{_b2_over('p1-reprice', window)}: it rebuilds record 47's book over the full history, so it reads no window; "
            "drop --window"
        )
    try:
        return repricing_metrics(
            *_crossfreq_inputs(reader, dataset, None, as_of, accept_holes),
            registered=_RECORD44_CONFIG,
            basis=_P1_REPRICE_CONFIG,
            n_trials=_P1_REPRICE_N_TRIALS,
        )
    except RepricingError as exc:
        raise SubjectError(f"{_b2_over('p1-reprice', None)} of {dataset}: {exc}") from exc


# docs/specs/00153 D3: the engine's execution cost read from its ladder replayed at the cycle boundaries.
_ENGINE_COST_PARAMS = {**panel_ladder.LADDER_PARAMS, "depth": 100}
_ENGINE_COST_LEGS = tuple(f"{asset}/EUR" for asset in _ASSETS)
_ENGINE_COST_KEYS = frozenset({"cost_table", "blend", "coverage", "constants"})


def _engine_cost_coverage(records: dict) -> dict:
    entries = list(records.values())
    return {
        "days": len(entries),
        "episodes": sum(entry["hours"] for entry in entries),
        **{name: sum(entry[name] for entry in entries) for name in ("posts", "skipped_no_quote", "skipped_stale")},
        **{name: sum(len(entry[name]) for entry in entries) for name in ("hours_unanchored", "hours_absent", "trades_absent")},
    }


def _build_engine_cost_reading(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    subject = "engine-cost-reading"
    if as_of is not None:
        raise SubjectError(f"{subject} evaluates a frozen l2-ladder set whole, never the rolling dataset as of a day: drop --as-of")
    if window is not None:
        raise SubjectError(
            f"{_b2_over(subject, window)}: it reads the frozen l2-ladder set whole, its span and its months fixed; drop --window"
        )
    provenance, frames = _frozen_pair_set_reads(reader, dataset, subject, params=_ENGINE_COST_PARAMS, whose="the ladder's")
    try:
        return {
            "cost_table": {pair: costs_ladder.cost_table(frame) for pair, frame in frames.items()},
            "blend": costs_ladder.blend(frames, _ENGINE_COST_LEGS),
            "coverage": {pair: _engine_cost_coverage(provenance["pairs"][pair]) for pair in frames},
            "constants": {
                "maker_fee": costs_ladder.MAKER_FEE,
                "taker_fee": costs_ladder.TAKER_FEE,
                "registered_per_side": costs_ladder.REGISTERED_PER_SIDE,
                "mean_block": costs_ladder.MEAN_BLOCK,
                "n_resamples": costs_ladder.N_RESAMPLES,
                "seed": costs_ladder.SEED,
            },
        }
    except ValidationError as exc:
        raise SubjectError(f"{_b2_over(subject, window)}: {exc}") from exc


SUBJECTS: dict[str, Subject] = {
    "record44-crossfreq": Subject(
        "record44-crossfreq",
        (1440, 240),
        _ASSETS,
        _build_crossfreq,
        spec="docs/specs/00038-cross-frequency-combination-design.md",
        metric_keys=frozenset(
            {
                "ann_sharpe_noc",
                "per_period_sharpe_4h",
                "ann_sharpe_ungoverned",
                "cap_breach_bars",
                "governor_engaged_bars",
                "n_periods",
            }
        ),
    ),
    "record33-combined": Subject(
        "record33-combined",
        (1440,),
        _ASSETS,
        _build_combined,
        spec="docs/specs/00035-combination-trial-design.md",
        metric_keys=frozenset({"ann_sharpe_noc", "per_period_sharpe", "bench_ann_sharpe", "cap_breach_bars", "n_periods"}),
    ),
    "b4-ratio-legs": Subject(
        "b4-ratio-legs",
        (240,),
        _ASSETS,
        _build_b4_ratio_legs,
        spec="docs/specs/00144-b4-ratio-legs-design.md",
        metric_keys=_B4_METRIC_KEYS,
        seeds=(42, 7, 1234),
        verdict=_b4_ratio_legs_verdict,
        no_verdict=(
            "instrument finding: arm A fails the bar this window sets, or no ratio leg holds a position at any stamp; no "
            "verdict, the trial unspent"
        ),
        family="B4",
        n_trials=_B4_N_TRIALS,
    ),
    "b4-ratio-legs-preflight": Subject(
        "b4-ratio-legs-preflight",
        (240,),
        _ASSETS,
        _build_b4_ratio_legs_preflight,
        spec="docs/specs/00144-b4-ratio-legs-design.md",
        metric_keys=_B4_PREFLIGHT_KEYS,
        seeds=(42,),
    ),
    "b4-leg-reading": Subject(
        "b4-leg-reading",
        (240,),
        _ASSETS,
        _build_b4_leg_reading,
        spec="docs/specs/00145-b4-leg-reading-design.md",
        metric_keys=_B4_LEG_KEYS,
        seeds=(42,),
    ),
    "b4-sol-noborrow-rolling": Subject(
        "b4-sol-noborrow-rolling",
        (240,),
        _ASSETS,
        _build_b4_sol_noborrow_rolling,
        spec="docs/specs/00146-b4-sol-noborrow-rolling-design.md",
        metric_keys=_B4_SOL_METRIC_KEYS,
        seeds=(42, 7, 1234),
        verdict=_b4_ratio_legs_verdict,
        no_verdict=(
            "instrument finding: arm A fails the bar this window sets, or SOL/BTC holds no position at any stamp; no "
            "verdict, the trial unspent"
        ),
        family="B4",
        n_trials=_B4_SOL_N_TRIALS,
    ),
    "b4-sol-noborrow-rolling-preflight": Subject(
        "b4-sol-noborrow-rolling-preflight",
        (240,),
        _ASSETS,
        _build_b4_sol_noborrow_rolling_preflight,
        spec="docs/specs/00146-b4-sol-noborrow-rolling-design.md",
        metric_keys=_B4_SOL_PREFLIGHT_KEYS,
        seeds=(42,),
    ),
    "b3-rank-tilt": Subject(
        "b3-rank-tilt",
        (240,),
        _ASSETS,
        _build_b3_rank_tilt,
        spec="docs/specs/00147-b3-rank-tilt-design.md",
        metric_keys=_B3_METRIC_KEYS,
        seeds=(42, 7, 1234),
        verdict=_b3_rank_tilt_verdict,
        no_verdict=(
            "instrument finding: arm A fails the bar this window sets, or the tilt moves no position at any stamp; no "
            "verdict, the trial unspent"
        ),
        family="B3",
        n_trials=_B3_N_TRIALS,
    ),
    "b3-rank-tilt-preflight": Subject(
        "b3-rank-tilt-preflight",
        (240,),
        _ASSETS,
        _build_b3_rank_tilt_preflight,
        spec="docs/specs/00147-b3-rank-tilt-design.md",
        metric_keys=_B3_PREFLIGHT_KEYS,
        seeds=(42,),
    ),
    "b3-tilt-slow": Subject(
        "b3-tilt-slow",
        (240,),
        _ASSETS,
        _build_b3_tilt_slow,
        spec="docs/specs/00148-b3-tilt-slow-design.md",
        metric_keys=_B3_METRIC_KEYS,
        seeds=(42, 7, 1234),
        verdict=_b3_rank_tilt_verdict,
        no_verdict=(
            "instrument finding: arm A fails the bar this window sets, or the tilt moves no position at any stamp; no "
            "verdict, the trial unspent"
        ),
        family="B3",
        n_trials=_B3_SLOW_N_TRIALS,
    ),
    "b3-tilt-slow-preflight": Subject(
        "b3-tilt-slow-preflight",
        (240,),
        _ASSETS,
        _build_b3_tilt_slow_preflight,
        spec="docs/specs/00148-b3-tilt-slow-design.md",
        metric_keys=_B3_PREFLIGHT_KEYS,
        seeds=(42,),
    ),
    "b3-btc-overlay": Subject(
        "b3-btc-overlay",
        (240,),
        _ASSETS,
        _build_b3_btc_overlay,
        spec="docs/specs/00149-b3-btc-overlay-design.md",
        metric_keys=_B3_OVERLAY_METRIC_KEYS,
        seeds=(42, 7, 1234),
        verdict=_b3_btc_overlay_verdict,
        no_verdict=(
            "instrument finding: arm A fails the bar this window sets, or the overlay shorts no BTC at any stamp; no "
            "verdict, the trial unspent"
        ),
        family="B3",
        n_trials=_B3_OVERLAY_N_TRIALS,
    ),
    "b3-btc-overlay-preflight": Subject(
        "b3-btc-overlay-preflight",
        (240,),
        _ASSETS,
        _build_b3_btc_overlay_preflight,
        spec="docs/specs/00149-b3-btc-overlay-design.md",
        metric_keys=_B3_OVERLAY_PREFLIGHT_KEYS,
        seeds=(42,),
    ),
    "c2-lead-lag-reading": Subject(
        "c2-lead-lag-reading",
        (15,),
        _ASSETS,
        _build_c2_lead_lag_reading,
        spec="docs/specs/00150-c2-lead-lag-reading-design.md",
        metric_keys=_C2_READING_KEYS,
        seeds=(SEED,),
    ),
    # No assets: the set's own manifest names the files it reads, so `required_relpaths` asks for none.
    "c1-maker-fill-reading": Subject(
        "c1-maker-fill-reading",
        (15,),
        (),
        _build_c1_maker_fill_reading,
        spec="docs/specs/00151-c1-maker-fill-reading-design.md",
        metric_keys=_C1_READING_KEYS,
        seeds=(alpha_c1.SEED,),
    ),
    "p1-revalidation": Subject(
        "p1-revalidation",
        (1440, 240),
        _ASSETS,
        _build_p1_revalidation,
        spec="docs/specs/00152-deployable-revalidation-design.md",
        metric_keys=METRIC_KEYS,
        seeds=(),
        verdict=revalidation_verdict,
        no_verdict=(
            "instrument finding: the read's in-sample prefix does not rebuild record 47's book, 27337 returns at Sharpe 1.5609; "
            "no verdict, the trial unspent"
        ),
        family="P1",
        n_trials=_P1_REVALIDATION_N_TRIALS,
    ),
    "p1-reprice": Subject(
        "p1-reprice",
        (1440, 240),
        _ASSETS,
        _build_p1_reprice,
        spec="docs/specs/00154-cost-basis-repricing-design.md",
        metric_keys=REPRICING_KEYS,
        seeds=(42, 7, 1234),
        verdict=repricing_verdict,
        no_verdict=(
            "instrument finding: the data does not rebuild record 47's book at its registered cost, 27337 returns at Sharpe "
            "1.5609; no verdict, the trial unspent"
        ),
        family="P1",
        n_trials=_P1_REPRICE_N_TRIALS,
    ),
    "engine-cost-reading": Subject(
        "engine-cost-reading",
        (15,),
        (),
        _build_engine_cost_reading,
        spec="docs/specs/00153-engine-execution-cost-design.md",
        metric_keys=_ENGINE_COST_KEYS,
        seeds=(costs_ladder.SEED,),
    ),
    **B1_SUBJECTS,
    **B2_SUBJECTS,
    **P1_SUBJECTS,
    **S1_SUBJECTS,
    **R1_SUBJECTS,
    **C3_SUBJECTS,
}

# docs/specs/00129 D3: the records at or below 47 a --comparator-trial may name, each mapped to the subject that reproduces
# its book.
LEGACY_INCUMBENTS: dict[int, str] = {
    33: "record33-combined",
    44: "record44-crossfreq",
    45: "b1-conditioning",
    46: "b1-window-only",
    47: "record44-crossfreq",
}
