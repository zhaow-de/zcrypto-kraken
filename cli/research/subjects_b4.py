"""B4's subjects beside the frozen `cli/research/subjects.py`, which merges `B4_SUBJECTS` into its registry: the A2 4h
ensemble with the ETH/BTC and SOL/BTC ratio legs, and with the SOL/BTC leg alone held to the book's own BTC, each trial
with its pre-flight, and the reading of each leg alone."""

from __future__ import annotations

import math
from collections.abc import Callable
from datetime import UTC, datetime
from typing import NamedTuple

import polars as pl

from cli.alpha.a1 import _asset_returns, _inverse_vol_weights
from cli.alpha.b1 import book_turnover
from cli.alpha.b2 import close_grid, net_of_cost, per_year_max_drawdown, per_year_positions_differ, per_year_turnover
from cli.alpha.b4 import borrow_unavailable, per_year_counts, per_year_means, per_year_sums, ratio_eur_returns, shortfall_carry
from cli.alpha.errors import AlphaError
from cli.alpha.killbar import a1_kill_bar, net_of_cost_verdict
from cli.backtest.errors import BacktestError
from cli.benchmark.errors import BenchmarkError
from cli.features.errors import FeatureError
from cli.portfolio.crossfreq_system import _ffill_btc
from cli.portfolio.record44_legs import calendar_year_slices
from cli.registry.observed import ObservedReader
from cli.research.subject_core import (
    _ASSETS,
    _B2_ARM_A_BAR_FLAGS,
    _B2_ARM_A_BAR_KEYS,
    _B2_COST_PER_SIDE,
    _B2_LOOKBACK,
    _B4_CARRY_RATE,
    _B4_LEGS,
    _DECISIVE_START,
    _N_RESAMPLES,
    PPY_4H,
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
)
from cli.risk.errors import RiskError
from cli.validation import ValidationError, max_drawdown, sharpe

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


def _b4_metrics(inputs: _B4Inputs, *, n_trials: int, cost_per_side: float = _B2_COST_PER_SIDE) -> dict:
    close, start = inputs.close, min(inputs.first_weight.values())
    if len(close) - start < 2:
        raise ValidationError(
            f"{len(close) - start} of its return indices follow a ratio leg's first weight, and the head-to-head from it needs 2"
        )
    net_b = _b4_net(inputs.arm_b, inputs.returns, stress=1.0, cost_per_side=cost_per_side)
    net_b_x15 = _b4_net(inputs.arm_b, inputs.returns, stress=1.5, cost_per_side=cost_per_side)
    net_t = _b4_net(inputs.no_borrow, inputs.returns, stress=1.0, cost_per_side=cost_per_side)
    bar_a, net_a, bench = _b4_arm_a_bar(inputs, n_trials=n_trials, cost_per_side=cost_per_side)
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
    **costs,
) -> dict:
    if as_of is not None:
        raise SubjectError(
            f"{subject} evaluates a frozen set's 4h series, never the rolling dataset as of a day: drop --as-of and pass a "
            "frozen --dataset"
        )
    try:
        return compute(_b4_inputs(_b4_reads(subject, reader, dataset, window, accept_holes)), n_trials=_B4_N_TRIALS, **costs)
    except (AlphaError, BacktestError, BenchmarkError, FeatureError, RiskError, ValidationError) as exc:
        raise SubjectError(f"{_b2_over(subject, window)}: {exc}") from exc


def _build_b4_ratio_legs(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
    *,
    cost_per_side: float = _B2_COST_PER_SIDE,
) -> dict:
    return _b4_build("b4-ratio-legs", _b4_metrics, reader, dataset, window, as_of, accept_holes, cost_per_side=cost_per_side)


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


B4_SUBJECTS: dict[str, Subject] = {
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
}
