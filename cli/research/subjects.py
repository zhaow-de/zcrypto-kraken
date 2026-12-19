"""The evaluable subjects: committed systems, each a record's reproduction, a trial or a reading.

A subject declares its `--dataset` series, so the command can refuse an incomplete dataset before any read; a second
dataset its `build` reads goes undeclared, and the build names a file of it that it cannot read."""

from __future__ import annotations

import statistics
from dataclasses import replace
from datetime import datetime
from typing import NamedTuple

import polars as pl

from cli.alpha import c1 as alpha_c1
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
from cli.costs import ladder as costs_ladder
from cli.data.manifest import ManifestError, read_manifest
from cli.panel import ladder as panel_ladder
from cli.portfolio.builder import build_combined_system
from cli.portfolio.record44_legs import benchmark_4h_net_of_cost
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
    _RECORD33_CONFIG,
    _RECORD44_CONFIG,
    PPY_4H,
    PPY_DAILY,
    Subject,
    SubjectError,
    _b2_over,
    _capturing_union,
    _crossfreq_book,
    _crossfreq_inputs,
)
from cli.research.subjects_b1 import B1_SUBJECTS
from cli.research.subjects_b2 import B2_SUBJECTS
from cli.research.subjects_b3 import B3_SUBJECTS
from cli.research.subjects_b4 import B4_SUBJECTS
from cli.research.subjects_c3 import C3_SUBJECTS
from cli.research.subjects_p1 import P1_SUBJECTS
from cli.research.subjects_r1 import R1_SUBJECTS
from cli.research.subjects_s1 import S1_SUBJECTS
from cli.validation import ValidationError, sharpe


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
    **B3_SUBJECTS,
    **B4_SUBJECTS,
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
