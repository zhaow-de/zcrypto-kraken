"""C3's subjects beside the frozen `cli/research/subjects.py`, which merges `C3_SUBJECTS` last into its registry: the
on-chain reading and trial 1's long re-entry, with the code each builds through."""

from __future__ import annotations

import math
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import NamedTuple

import polars as pl

from cli.alpha import c3 as alpha_c3
from cli.alpha.a1 import _asset_returns
from cli.alpha.b1 import book_turnover
from cli.alpha.b2 import (
    event_contrast_blocks,
    net_of_cost,
    per_year_max_drawdown,
    per_year_positions_differ,
    per_year_turnover,
    reentry_counts_per_year,
    reentry_positions,
    stationary_bootstrap_blocks,
)
from cli.alpha.b4 import per_year_counts
from cli.alpha.c3_reentry import full_long_positions, reentry_fires
from cli.alpha.errors import AlphaError
from cli.alpha.killbar import a1_kill_bar, net_of_cost_verdict
from cli.data.manifest import ManifestError, read_manifest
from cli.onchain.freeze import SNAPSHOT_RELPATH
from cli.onchain.series import mvrv_z as onchain_mvrv_z
from cli.onchain.series import priced as onchain_priced
from cli.portfolio.builder import CombinedSystemConfig, build_combined_system
from cli.portfolio.crossfreq_system import _ffill_btc
from cli.portfolio.errors import PortfolioError
from cli.portfolio.record44_legs import calendar_year_slices
from cli.registry.observed import ObservedReader
from cli.research.subject_core import (
    _B2_ARM_A_BAR_FLAGS,
    _B2_ARM_A_BAR_KEYS,
    _B2_COST_PER_SIDE,
    _N_RESAMPLES,
    _RECORD33_CONFIG,
    EVALUATION_ERRORS,
    PPY_DAILY,
    Subject,
    SubjectError,
    _b2_over,
    _capturing_union,
)
from cli.validation import ValidationError, max_drawdown, sharpe


# docs/specs/00164-t0228-btc-onchain-design.md D6, D7, D12: C3's on-chain reading, four valuation features' tails against
# the A1 sleeve's state; no rule, no slot.
class _C3ReadingInputs(NamedTuple):
    grid: list[datetime]
    years: list[int]
    arm: dict[str, dict[str, int]]
    positions: dict[str, list[float]]
    states: dict[str, list[str | None]]
    features: dict[str, dict]
    bands: dict[str, list[str | None]]
    counts: dict[str, dict[str, dict[str, int]]]


def _c3_reads(
    reader: ObservedReader, dataset: str, subject: str
) -> tuple[dict, pl.DataFrame, list[datetime], dict[str, list[float | None]]]:
    """The snapshot's days are held consecutive from its first priced day alone: a day before it may hold no block
    (docs/specs/00164 D12)."""
    over = _b2_over(subject, None)
    try:
        manifest = read_manifest(reader._root / dataset / "manifest.json")
    except (ManifestError, OSError) as exc:
        raise SubjectError(f"{over}: {dataset}/manifest.json cannot be read: {exc}") from exc
    line = manifest.provenance.get("as_of_line")
    if not isinstance(line, dict) or not isinstance(line.get("sha256"), str):
        raise SubjectError(f"{over}: {dataset}/manifest.json's provenance names no as-of line's sha256")
    try:
        snapshot = reader.read_series(dataset, SNAPSHOT_RELPATH).select(
            "ts", "price", "market_cap", "realized_cap", *(feature for feature in alpha_c3.FEATURES if feature != "mvrv_z")
        )
    except (pl.exceptions.PolarsError, OSError) as exc:
        raise SubjectError(f"{dataset}/{SNAPSHOT_RELPATH}: {exc}") from exc
    ts, price = snapshot["ts"].to_list(), snapshot["price"].to_list()
    first = next((i for i, value in enumerate(price) if onchain_priced(value)), None)
    if first is None:
        raise SubjectError(f"{over}: {dataset}/{SNAPSHOT_RELPATH}: no day's price is finite and above 0")
    for before, after in zip(ts[first:], ts[first + 1 :]):
        if after - before != timedelta(days=1):
            raise SubjectError(
                f"{over}: {dataset}/{SNAPSHOT_RELPATH}: its days are not consecutive from its first priced day "
                f"{ts[first].date()}: {before.date()} is followed by {after.date()}"
            )
    daily_ts, daily_prices = _capturing_union(reader, "ohlc-full", 1440, None, None, False)
    return manifest.provenance, snapshot, daily_ts, daily_prices


def _c3_flags(band: list[str | None], states: dict[str, list[str | None]], tail: str, state: str) -> dict[str, list[bool | None]]:
    return {asset: alpha_c3.flags(band, held, tail=tail, in_state=state) for asset, held in states.items()}


def _c3_reading_inputs(
    snapshot: pl.DataFrame, daily_ts: list[datetime], daily_prices: dict[str, list[float | None]]
) -> _C3ReadingInputs:
    """The half the data-gated case runs over the real sets before the spec's hash, so it computes no forward return
    (docs/specs/00164 D12)."""
    grid, years = daily_ts, [stamp.year for stamp in daily_ts]
    positions = alpha_c3.a1_daily_positions(daily_prices)
    states = alpha_c3.states(positions, _ffill_btc(daily_prices))
    arm = {asset: {state: held.count(state) for state in alpha_c3.STATES} for asset, held in states.items()}
    days, price = [stamp.date() for stamp in snapshot["ts"].to_list()], snapshot["price"].to_list()
    features: dict[str, dict] = {}
    bands: dict[str, list[str | None]] = {}
    # Not the snapshot's `mvrv_z`, whose σ counts from BRK's first priced day (docs/specs/00164 D7).
    own_z = onchain_mvrv_z(alpha_c3.from_first_day(days, snapshot["market_cap"].to_list()), snapshot["realized_cap"].to_list())
    for feature in alpha_c3.FEATURES:
        column = alpha_c3.from_first_day(days, own_z if feature == "mvrv_z" else snapshot[feature].to_list())
        if feature in ("mvrv", "mvrv_z", "asopr"):
            column = [value if onchain_priced(p) else None for value, p in zip(column, price, strict=True)]
        bands[feature] = alpha_c3.lagged(dict(zip(days, alpha_c3.bands(column), strict=True)), grid)
        read: list = []
        band_days: dict[str, dict[str, int]] = {}
        for k, band in enumerate(bands[feature]):
            if band is not None:
                read.append(grid[k].date() - timedelta(days=alpha_c3.LAG_DAYS))
                band_days.setdefault(str(read[-1].year), dict.fromkeys(("low", "mid", "high"), 0))[band] += 1
        span = {"first": int(read[0].strftime("%Y%m%d")), "last": int(read[-1].strftime("%Y%m%d"))} if read else {}
        values = alpha_c3.lagged(dict(zip(days, column, strict=True)), grid)
        features[feature] = {"values": values, **span, "band_days": band_days}
    counts = {
        f"{feature}|{tail}|{state}": {
            asset: {"events": flag.count(True), "others": flag.count(False)}
            for asset, flag in _c3_flags(bands[feature], states, tail, state).items()
        }
        for feature in alpha_c3.FEATURES
        for tail in alpha_c3.TAILS
        for state in alpha_c3.STATES
    }
    return _C3ReadingInputs(grid, years, arm, positions, states, features, bands, counts)


def _c3_reading_metrics(inputs: _C3ReadingInputs, daily_prices: dict[str, list[float | None]]) -> dict:
    prices = _ffill_btc(daily_prices)
    forwards = {
        horizon: {asset: alpha_c3.forwards(closes, horizon) for asset, closes in prices.items()} for horizon in alpha_c3.HORIZONS
    }
    # One draw over every union index serves every cell; the last index, decided at the last close, has no forward.
    blocks = stationary_bootstrap_blocks(
        len(inputs.grid), mean_block=alpha_c3.MEAN_BLOCK, n_resamples=alpha_c3.N_RESAMPLES, seed=alpha_c3.SEED
    )
    cells: dict[str, dict] = {}
    event_years: dict[str, dict[str, int]] = {}
    for feature in alpha_c3.FEATURES:
        for tail in alpha_c3.TAILS:
            for state in alpha_c3.STATES:
                flags = _c3_flags(inputs.bands[feature], inputs.states, tail, state)
                for horizon in alpha_c3.HORIZONS:
                    log = {asset: forwards[horizon][asset][0] for asset in flags}
                    summed = {asset: forwards[horizon][asset][1] for asset in flags}
                    name = alpha_c3.cell_name(feature, tail, state, horizon)
                    cells[name] = event_contrast_blocks(flags, {"log": log, "summed": summed}, blocks, far=alpha_c3.FAR)
                    event_years[name] = alpha_c3.event_years(flags, log, inputs.years)
    return {
        "cells": cells,
        "event_years": event_years,
        "counts": inputs.counts,
        "features": {feature: {k: v for k, v in block.items() if k != "values"} for feature, block in inputs.features.items()},
        "arm": inputs.arm,
        "constants": {
            "low": alpha_c3.LOW,
            "high": alpha_c3.HIGH,
            "min_history": alpha_c3.MIN_HISTORY,
            "lag_days": alpha_c3.LAG_DAYS,
            "horizons": list(alpha_c3.HORIZONS),
            "mean_block": alpha_c3.MEAN_BLOCK,
            "n_resamples": alpha_c3.N_RESAMPLES,
            "seed": alpha_c3.SEED,
            "far": list(alpha_c3.FAR),
            "cost_round_trip": alpha_c3.COST_ROUND_TRIP,
            "min_event_years": alpha_c3.MIN_EVENT_YEARS,
        },
    }


def _build_c3_onchain_reading(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    subject = "c3-onchain-reading"
    if as_of is not None:
        raise SubjectError(f"{subject} evaluates a frozen snapshot whole, never the rolling dataset as of a day: drop --as-of")
    if window is not None:
        raise SubjectError(
            f"{_b2_over(subject, window)}: it reads its frozen sets whole, and the bands' history reaches back past any "
            "window's first day; drop --window"
        )
    try:
        _, snapshot, daily_ts, daily_prices = _c3_reads(reader, dataset, subject)
        return _c3_reading_metrics(_c3_reading_inputs(snapshot, daily_ts, daily_prices), daily_prices)
    except (AlphaError, PortfolioError, ValidationError) as exc:
        raise SubjectError(f"{_b2_over(subject, window)}: {exc}") from exc


# docs/specs/00164 D12's keys.
_C3_READING_KEYS = frozenset({"cells", "event_years", "counts", "features", "arm", "constants"})


# docs/specs/00165-c3-trial-1-asopr-reentry-design.md D2-D14: C3's trial 1, a long re-entry in each asset the A1 sleeve
# holds flat at a close under aSOPR's low band, on the two sets reading 10 read; a changed constant is a new trial.
_C3_ASOPR_REENTRY_N_TRIALS = 1  # docs/specs/00165 D2: fixed by the spec's hash; a different count is a new subject
_C3_REENTRY_HOLD = 7
_C3_REENTRY_DECISIVE_START = 230
_C3_REENTRY_BLOCKS = (17, 102)
_C3_REENTRY_SEEDS = (42, 7, 1234)


class _C3ReentryInputs(NamedTuple):
    daily_ts: list[datetime]
    daily_prices: dict[str, list[float | None]]
    close: list[datetime]
    returns: dict[str, list[float | None]]
    arm_a: dict[str, list[float]]
    arm_b: dict[str, list[float]]
    fires: dict[str, list[bool]]
    size: dict[str, list[float]]


def _c3_reentry_inputs(
    snapshot: pl.DataFrame, daily_ts: list[datetime], daily_prices: dict[str, list[float | None]]
) -> _C3ReentryInputs:
    """Both arms' positions and the returns they are costed on, and no return of a book: the half the data-gated case runs
    over the real sets before the spec's hash (docs/specs/00165 D15). The forming row has no return and is dropped."""
    reading = _c3_reading_inputs(snapshot, daily_ts, daily_prices)
    n = len(daily_ts) - 1
    arm_a = {asset: held[:n] for asset, held in reading.positions.items()}
    fires = {asset: fired[:n] for asset, fired in reentry_fires(reading.bands["asopr"], reading.states).items()}
    size = {asset: sized[:n] for asset, sized in full_long_positions(daily_prices).items()}
    arm_b = reentry_positions(arm_a, size, fires, hold=_C3_REENTRY_HOLD)
    fed = _ffill_btc(daily_prices)
    returns = {asset: _asset_returns(fed[asset]) for asset in arm_a}
    return _C3ReentryInputs(daily_ts, daily_prices, daily_ts[1:], returns, arm_a, arm_b, fires, size)


def _c3_reentry_first_engaged(inputs: _C3ReentryInputs) -> int:
    """The first return index at which arm B's positions differ from arm A's, the length when none does."""
    n = len(inputs.close)
    return next((k for k in range(n) if any(inputs.arm_b[a][k] != inputs.arm_a[a][k] for a in inputs.arm_a)), n)


def _c3_reentry_engagement(inputs: _C3ReentryInputs) -> dict:
    close, arm_a, arm_b, fires, size = inputs.close, inputs.arm_a, inputs.arm_b, inputs.fires, inputs.size
    n, start = len(close), _c3_reentry_first_engaged(inputs)
    differ = per_year_positions_differ(arm_a, arm_b, close)
    fired = [per_year_counts(flags, close) for flags in fires.values()]
    reentered = {asset: [arm_a[asset][k] == 0 and arm_b[asset][k] > 0 for k in range(n)] for asset in arm_a}
    return {
        "reentry_first_engaged": start,
        "primary_returns": n - start,
        "stamps_positions_differ": sum(differ.values()),
        "positions_differ_per_year": differ,
        "events_per_year": {year: sum(counts[year] for counts in fired) for year in fired[0]},
        "reentered_per_year": reentry_counts_per_year(arm_a, arm_b, close),
        "reentry_entries": sum(held[k] and not (k and held[k - 1]) for held in reentered.values() for k in range(n)),
        "events_without_size": sum(fires[asset][k] and size[asset][k] == 0 for asset in fires for k in range(n)),
        "turnover_b": book_turnover(arm_b),
        "turnover_b_per_year": per_year_turnover(arm_b, close),
        "gross_max": max(math.fsum(held[k] for held in arm_b.values()) for k in range(n)),
    }


def _c3_reentry_net(
    positions: dict[str, list[float]], inputs: _C3ReentryInputs, *, stress: float, cost_per_side: float = _B2_COST_PER_SIDE
) -> list[float]:
    return net_of_cost(positions, inputs.returns, cost_per_side=stress * cost_per_side)


def _c3_reentry_bar(
    net: list[float], stressed: list[float], bench: list[float], inputs: _C3ReentryInputs, *, n_trials: int, block: int, seed: int
) -> dict:
    """Record 34's call of the ratified bar on the daily grid (docs/specs/00165 D6, D12)."""
    return a1_kill_bar(
        net,
        bench,
        n_trials=n_trials,
        var_trials=0.0,
        mean_block=block,
        seed=seed,
        cost_stressed_returns=stressed,
        regime_slices=calendar_year_slices(net, inputs.daily_ts),
        benchmark_slices=calendar_year_slices(bench, inputs.daily_ts),
        decisive_start=_C3_REENTRY_DECISIVE_START,
        n_resamples=_N_RESAMPLES,
    )


def _c3_reentry_benchmark(inputs: _C3ReentryInputs, *, combined_config: CombinedSystemConfig = _RECORD33_CONFIG) -> list[float]:
    """Record 33's frozen daily benchmark on the raw union closes, the series record 34's bar read."""
    return build_combined_system(inputs.daily_prices, config=combined_config).benchmark_net_of_cost


def _c3_reentry_arm_a_bar(
    inputs: _C3ReentryInputs, net_a: list[float], bench: list[float], *, n_trials: int, cost_per_side: float = _B2_COST_PER_SIDE
) -> dict:
    stressed = _c3_reentry_net(inputs.arm_a, inputs, stress=1.5, cost_per_side=cost_per_side)
    block, seed = _C3_REENTRY_BLOCKS[0], _C3_REENTRY_SEEDS[0]
    return _c3_reentry_bar(net_a, stressed, bench, inputs, n_trials=n_trials, block=block, seed=seed)


def _c3_reentry_metrics(
    inputs: _C3ReentryInputs,
    *,
    n_trials: int,
    cost_per_side: float = _B2_COST_PER_SIDE,
    combined_config: CombinedSystemConfig = _RECORD33_CONFIG,
) -> dict:
    close, start = inputs.close, _c3_reentry_first_engaged(inputs)
    if len(close) - start < 2:
        raise ValidationError(
            f"{len(close) - start} of its return indices follow the re-entry's first engagement, and the head-to-head from it "
            "needs 2"
        )
    net_a = _c3_reentry_net(inputs.arm_a, inputs, stress=1.0, cost_per_side=cost_per_side)
    net_b = _c3_reentry_net(inputs.arm_b, inputs, stress=1.0, cost_per_side=cost_per_side)
    drawdown_a, drawdown_b = max_drawdown(net_a[start:]), max_drawdown(net_b[start:])
    if drawdown_a == 0:
        raise ValidationError(
            "arm A never draws down from the re-entry's first engagement, so max_drawdown_reduction_pct divides by zero"
        )
    bench = _c3_reentry_benchmark(inputs, combined_config=combined_config)
    bar_a = _c3_reentry_arm_a_bar(inputs, net_a, bench, n_trials=n_trials, cost_per_side=cost_per_side)
    net_b_x15 = _c3_reentry_net(inputs.arm_b, inputs, stress=1.5, cost_per_side=cost_per_side)
    grid = {
        (block, seed): _c3_reentry_bar(net_b, net_b_x15, bench, inputs, n_trials=n_trials, block=block, seed=seed)
        for block in _C3_REENTRY_BLOCKS
        for seed in _C3_REENTRY_SEEDS
    }
    headline = grid[(_C3_REENTRY_BLOCKS[0], _C3_REENTRY_SEEDS[0])]
    head_to_head = {}
    for label, first in (("full", 0), ("primary", start)):
        verdict = net_of_cost_verdict(
            net_b[first:], net_a[first:], mean_block=_C3_REENTRY_BLOCKS[0], seed=_C3_REENTRY_SEEDS[0], n_resamples=_N_RESAMPLES
        )
        head_to_head[f"head_to_head_mean_outperf_{label}"] = verdict["mean_outperformance"]
        head_to_head[f"head_to_head_spa_p_{label}"] = verdict["spa_p_value"]
    return {
        "ann_sharpe_noc": sharpe(net_b, periods_per_year=PPY_DAILY),
        "ann_sharpe_noc_decisive": sharpe(net_b[_C3_REENTRY_DECISIVE_START:], periods_per_year=PPY_DAILY),
        "per_period_sharpe": sharpe(net_b),
        "arm_a_ann_sharpe_noc": sharpe(net_a, periods_per_year=PPY_DAILY),
        "arm_a_ann_sharpe_noc_decisive": sharpe(net_a[_C3_REENTRY_DECISIVE_START:], periods_per_year=PPY_DAILY),
        "benchmark_ann_sharpe_noc": sharpe(bench, periods_per_year=PPY_DAILY),
        "benchmark_ann_sharpe_noc_decisive": sharpe(bench[_C3_REENTRY_DECISIVE_START:], periods_per_year=PPY_DAILY),
        "dsr_corrected": headline["dsr"],
        "dsr_pass": int(headline["dsr_pass"]),
        "spa_pass": int(headline["spa_pass"]),
        "spa_p_full": headline["spa_p_value_full"],
        "cost_stress_pass": int(headline["cost_stress_pass"]),
        "worst_slice_relative_pass": int(headline["worst_slice_pass"]),
        "passes": int(headline["passes"]),
        "decisive_start": _C3_REENTRY_DECISIVE_START,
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
        "max_drawdown_primary": drawdown_b,
        "arm_a_max_drawdown_primary": drawdown_a,
        "max_drawdown_reduction_pct": 100 * (drawdown_a - drawdown_b) / drawdown_a,
        **_c3_reentry_engagement(inputs),
    }


def _c3_reentry_preflight_metrics(inputs: _C3ReentryInputs, *, n_trials: int) -> dict:
    """Arm A's anchors and bar and the engagement: no return of arm B."""
    net_a = _c3_reentry_net(inputs.arm_a, inputs, stress=1.0)
    bench = _c3_reentry_benchmark(inputs)
    bar = _c3_reentry_arm_a_bar(inputs, net_a, bench, n_trials=n_trials)
    turnover_a = book_turnover(inputs.arm_a)
    return {
        "arm_a_ann_sharpe_noc": sharpe(net_a, periods_per_year=PPY_DAILY),
        "arm_a_ann_sharpe_noc_decisive": sharpe(net_a[_C3_REENTRY_DECISIVE_START:], periods_per_year=PPY_DAILY),
        "arm_a_max_drawdown_full": max_drawdown(net_a),
        "turnover_a": turnover_a,
        "arm_a_spot_drag_pct_yr": turnover_a / len(inputs.close) * _B2_COST_PER_SIDE * PPY_DAILY,
        "benchmark_ann_sharpe_noc": sharpe(bench, periods_per_year=PPY_DAILY),
        "benchmark_ann_sharpe_noc_decisive": sharpe(bench[_C3_REENTRY_DECISIVE_START:], periods_per_year=PPY_DAILY),
        **{key: int(bar[key]) if key in _B2_ARM_A_BAR_FLAGS else bar[key] for key in sorted(_B2_ARM_A_BAR_KEYS)},
        **_c3_reentry_engagement(inputs),
    }


def _c3_reentry_build(
    subject: str,
    compute: Callable[..., dict],
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None,
    **costs,
) -> dict:
    if as_of is not None:
        raise SubjectError(f"{subject} evaluates a frozen snapshot whole, never the rolling dataset as of a day: drop --as-of")
    if window is not None:
        raise SubjectError(
            f"{_b2_over(subject, window)}: it reads its frozen sets whole, and the bands' history reaches back past any "
            "window's first day; drop --window"
        )
    try:
        _, snapshot, daily_ts, daily_prices = _c3_reads(reader, dataset, subject)
        return compute(_c3_reentry_inputs(snapshot, daily_ts, daily_prices), n_trials=_C3_ASOPR_REENTRY_N_TRIALS, **costs)
    except EVALUATION_ERRORS as exc:
        raise SubjectError(f"{_b2_over(subject, window)}: {exc}") from exc


def _build_c3_asopr_reentry(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
    *,
    cost_per_side: float = _B2_COST_PER_SIDE,
    combined_config: CombinedSystemConfig = _RECORD33_CONFIG,
) -> dict:
    return _c3_reentry_build(
        "c3-asopr-reentry",
        _c3_reentry_metrics,
        reader,
        dataset,
        window,
        as_of,
        cost_per_side=cost_per_side,
        combined_config=combined_config,
    )


def _build_c3_asopr_reentry_preflight(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    return _c3_reentry_build("c3-asopr-reentry-preflight", _c3_reentry_preflight_metrics, reader, dataset, window, as_of)


# docs/specs/00165 D13's matrix: a change to it is a new spec and a new trial, never an edit here.
def _c3_asopr_reentry_verdict(m: dict) -> str | None:
    if not m["arm_a_passes"] or not any(m["reentered_per_year"].values()):
        return None
    if not m["passes"]:
        return "reject"
    if m["head_to_head_mean_outperf_primary"] > 0:
        bounded = m["max_drawdown_reduction_pct"] >= -20.0
        return "adopt" if m["head_to_head_spa_p_primary"] < 0.05 and bounded else "park"
    return "reject"


# docs/specs/00165 D14's keys.
_C3_REENTRY_ENGAGEMENT_KEYS = frozenset(
    {
        "reentry_first_engaged",
        "primary_returns",
        "stamps_positions_differ",
        "positions_differ_per_year",
        "events_per_year",
        "reentered_per_year",
        "reentry_entries",
        "events_without_size",
        "turnover_b",
        "turnover_b_per_year",
        "gross_max",
    }
)
_C3_REENTRY_METRIC_KEYS = _C3_REENTRY_ENGAGEMENT_KEYS | {
    "ann_sharpe_noc",
    "ann_sharpe_noc_decisive",
    "per_period_sharpe",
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
    "spa_p_decisive_b17_s42",
    "spa_p_decisive_b17_s7",
    "spa_p_decisive_b17_s1234",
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
    "max_drawdown_primary",
    "arm_a_max_drawdown_primary",
    "max_drawdown_reduction_pct",
}
_C3_REENTRY_PREFLIGHT_KEYS = (
    _B2_ARM_A_BAR_KEYS
    | _C3_REENTRY_ENGAGEMENT_KEYS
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


C3_SUBJECTS: dict[str, Subject] = {
    # No assets: the snapshot is the one file of its set, and the `ohlc-full` legs are read by name.
    "c3-onchain-reading": Subject(
        "c3-onchain-reading",
        (1440,),
        (),
        _build_c3_onchain_reading,
        spec="docs/specs/00164-t0228-btc-onchain-design.md",
        metric_keys=_C3_READING_KEYS,
        seeds=(alpha_c3.SEED,),
    ),
    # No assets, as `c3-onchain-reading`.
    "c3-asopr-reentry": Subject(
        "c3-asopr-reentry",
        (1440,),
        (),
        _build_c3_asopr_reentry,
        spec="docs/specs/00165-c3-trial-1-asopr-reentry-design.md",
        metric_keys=_C3_REENTRY_METRIC_KEYS,
        seeds=(42, 7, 1234),
        verdict=_c3_asopr_reentry_verdict,
        no_verdict=(
            "instrument finding: arm A fails the bar this window sets, or the re-entry holds no asset at any close; no "
            "verdict, the trial unspent"
        ),
        family="C3",
        n_trials=_C3_ASOPR_REENTRY_N_TRIALS,
    ),
    "c3-asopr-reentry-preflight": Subject(
        "c3-asopr-reentry-preflight",
        (1440,),
        (),
        _build_c3_asopr_reentry_preflight,
        spec="docs/specs/00165-c3-trial-1-asopr-reentry-design.md",
        metric_keys=_C3_REENTRY_PREFLIGHT_KEYS,
        seeds=(42,),
    ),
}
