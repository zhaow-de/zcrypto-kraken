"""Record 35's two-sleeve book rebuilt for the second batch's Tier 6 readings, as
docs/specs/00183-tier6-second-batch-design.md D5 and D11 decide it.

The A sleeve is the mean of record 34's seven held A1 offsets on BTC forward-filled; the B sleeve is record 33's benchmark
positions from the raw prices. Each bar's weights are the two sleeves' trailing 30-bar inverse vols; the combined
positions are capped at 20 % long and 10 % short, charged their own turnover, and governed by `drawdown_governor` on the
capped book's own net. `record35_inputs` builds once at one cost, and at 1.5 × and 2 × it, the series no gap enters;
`record35_figures` builds one combination, each gap a keyword-only parameter with no default whose values are the spec's
candidate names. Every series is a return series on the daily union calendar, return k the move from stamp k to stamp
k + 1. Both sleeves are long-only, so there is no carry.
"""

from __future__ import annotations

import math
import statistics
from datetime import datetime
from functools import partial
from typing import NamedTuple

from cli.alpha.killbar import a1_kill_bar
from cli.portfolio import CombinedSystemConfig, build_combined_system
from cli.portfolio.a_family_books import DAILY_DECISIVE_START, bar_start_year_slices
from cli.portfolio.record43_book import (
    ASSETS,
    COST_PER_SIDE,
    COST_STRESS_RUNGS,
    PPY_DAILY,
    a1_offset_books,
    a1_offset_mean_positions,
    asset_return_grid,
    btc_forward_filled,
    build_b_sleeve,
    net_of_cost,
    sleeve_weights,
)
from cli.portfolio.record44_legs import N_RESAMPLES, REGISTRY_PATH, calendar_year_slices
from cli.registry import TrialRegistry
from cli.risk import apply_position_caps, drawdown_governor
from cli.validation import max_drawdown, sharpe, volatility

# The ×1 rung and the two stressed rungs, each a multiple of the inputs' cost.
RUNGS = (1.0, *COST_STRESS_RUNGS)


def registered_var_trials() -> float:
    """Record 35's registered DSR dispersion in per-period Sharpe² units: the sample variance of records 33's and 35's
    stored `sharpe_full / √365`, read from the registry when called."""
    metrics = {r.trial_id: r.metrics for r in TrialRegistry(REGISTRY_PATH).records}
    return statistics.variance([metrics[t]["sharpe_full"] / math.sqrt(PPY_DAILY) for t in (33, 35)])


class Record35Inputs(NamedTuple):
    """The series no gap enters. `grid_filled` is `asset_return_grid` of the BTC-forward-filled prices and `grid_raw` of
    the raw prices, an absent bar 0.0 in both. `a_net_filled`, `a_net_raw`, `bench` and `record33_net` are keyed by
    rung: the A sleeve's net on each grid, the builder's `benchmark_net_of_cost` (the B sleeve's net and the bar's
    benchmark) and record 33's governed net, each at the rung times `cost_per_side`."""

    ts: list[datetime]
    grid_filled: dict[str, list[float]]
    grid_raw: dict[str, list[float]]
    a_positions: dict[str, list[float]]
    b_positions: dict[str, list[float]]
    a_net_filled: dict[float, list[float]]
    a_net_raw: dict[float, list[float]]
    bench: dict[float, list[float]]
    record33_net: dict[float, list[float]]
    cost_per_side: float


def record35_inputs(
    daily_ts: list[datetime], daily_prices: dict[str, list[float | None]], *, cost_per_side: float = COST_PER_SIDE
) -> Record35Inputs:
    """Record 35's sleeves and its two return grids, and at `cost_per_side` and each stressed rung of it the A sleeve's net
    on each grid and one build of record 33's combined system from the raw prices."""
    n = len(daily_ts) - 1
    prices_ff = btc_forward_filled(daily_prices)
    grid_filled = asset_return_grid(prices_ff)
    grid_raw = asset_return_grid(daily_prices)
    a_positions = a1_offset_mean_positions(a1_offset_books(prices_ff), n)
    b_positions = build_b_sleeve(daily_prices, cost_per_side=cost_per_side)[0]
    a_net_filled: dict[float, list[float]] = {}
    a_net_raw: dict[float, list[float]] = {}
    bench: dict[float, list[float]] = {}
    record33_net: dict[float, list[float]] = {}
    for rung in RUNGS:
        cost = rung * cost_per_side
        a_net_filled[rung] = net_of_cost(a_positions, grid_filled, n, cost_per_side=cost)[0]
        a_net_raw[rung] = net_of_cost(a_positions, grid_raw, n, cost_per_side=cost)[0]
        build = build_combined_system(daily_prices, config=CombinedSystemConfig(spot_fee_per_side=cost))
        bench[rung] = build.benchmark_net_of_cost
        record33_net[rung] = build.net_of_cost
    return Record35Inputs(
        ts=list(daily_ts),
        grid_filled=grid_filled,
        grid_raw=grid_raw,
        a_positions=a_positions,
        b_positions=b_positions,
        a_net_filled=a_net_filled,
        a_net_raw=a_net_raw,
        bench=bench,
        record33_net=record33_net,
        cost_per_side=cost_per_side,
    )


def _scaled(positions: dict[str, list[float]], multipliers: list[float]) -> dict[str, list[float]]:
    return {a: [multipliers[k] * series[k] for k in range(len(multipliers))] for a, series in positions.items()}


class _Book(NamedTuple):
    weights: list[tuple[float, ...]]
    combined: dict[str, list[float]]
    capped: dict[str, list[float]]
    capped_net: list[float]
    turnover: list[float]
    multipliers: list[float]
    final: list[float]


def _book(
    inputs: Record35Inputs,
    grid: dict[str, list[float]],
    a_net: dict[float, list[float]],
    rung: float,
    cost: float,
    governed_positions: bool,
) -> _Book:
    """The book at one rung: its sleeves' nets at that rung weighted, combined, capped, charged `cost` on `grid` and
    governed; the final book the multipliers × the capped book's net, or with `governed_positions` the multipliers × the
    capped positions charged their own turnover."""
    n = len(inputs.bench[rung])
    weights = sleeve_weights([a_net[rung], inputs.bench[rung]], window=30)[0]
    combined = {
        a: [weights[k][0] * inputs.a_positions[a][k] + weights[k][1] * inputs.b_positions[a][k] for k in range(n)] for a in ASSETS
    }
    capped = apply_position_caps(combined, long_cap=0.20, short_cap=0.10)
    capped_net, turnover = net_of_cost(capped, grid, n, cost_per_side=cost)
    multipliers = drawdown_governor(capped_net).multipliers
    if governed_positions:
        final = net_of_cost(_scaled(capped, multipliers), grid, n, cost_per_side=cost)[0]
    else:
        final = [multipliers[k] * capped_net[k] for k in range(n)]
    return _Book(weights, combined, capped, capped_net, turnover, multipliers, final)


def record35_figures(
    inputs: Record35Inputs, *, c_grid: str, c_governed: str, c_stress: str, c_stress_final: str, c_year: str, var_trials: float
) -> dict:
    """Record 35's figures at one combination. `c_grid` names the returns every series charged on a grid reads, the A
    sleeve's net among them: `"forward_filled"` or `"raw"`. `c_governed` the final book's net: `"multiplier_times_net"`,
    the multipliers × the capped book's net, or `"governed_positions"`, the multipliers × the capped positions charged
    their own turnover. `c_stress` the ×1.5 and ×2 rungs: `"extra_on_book"`, the capped book's ×1 net less its turnover ×
    the extra cost, governed again, or `"rebuilt"`, the whole book rebuilt at the rung's cost, its final book by
    `c_governed`. `c_stress_final` an `"extra_on_book"` rung's final book from its new multipliers: `"as_governed"`,
    `c_governed`'s form at the rung's cost, or `"multiplier_times_net"`, the multipliers × the stressed net. `c_year` the
    stamp a bar's year is read from, `"start"` or `"close"`, the stub years dropped. The ratified bar reads the final book
    against the benchmark at the cost, its cost leg the ×1.5 rung; the criteria read record 33's figures at the cost.
    Beside the stored keys, the benchmark's full and decisive Sharpes. Each flag is an int."""
    if c_grid == "forward_filled":
        grid, a_net = inputs.grid_filled, inputs.a_net_filled
    elif c_grid == "raw":
        grid, a_net = inputs.grid_raw, inputs.a_net_raw
    else:
        raise ValueError(f"c_grid must be 'forward_filled' or 'raw', got {c_grid!r}")
    if c_governed == "multiplier_times_net":
        governed_positions = False
    elif c_governed == "governed_positions":
        governed_positions = True
    else:
        raise ValueError(f"c_governed must be 'multiplier_times_net' or 'governed_positions', got {c_governed!r}")
    if c_stress == "extra_on_book":
        rebuilt = False
    elif c_stress == "rebuilt":
        rebuilt = True
    else:
        raise ValueError(f"c_stress must be 'extra_on_book' or 'rebuilt', got {c_stress!r}")
    if c_stress_final == "as_governed":
        stressed_as_governed = True
    elif c_stress_final == "multiplier_times_net":
        stressed_as_governed = False
    else:
        raise ValueError(f"c_stress_final must be 'as_governed' or 'multiplier_times_net', got {c_stress_final!r}")
    if c_year == "start":
        year_slices = partial(bar_start_year_slices, drop_stubs=True)
    elif c_year == "close":
        year_slices = calendar_year_slices
    else:
        raise ValueError(f"c_year must be 'start' or 'close', got {c_year!r}")

    cost = inputs.cost_per_side
    x1 = _book(inputs, grid, a_net, 1.0, cost, governed_positions)
    n = len(x1.final)
    stressed_books: dict[float, list[float]] = {}
    for m in COST_STRESS_RUNGS:
        if rebuilt:
            stressed_books[m] = _book(inputs, grid, a_net, m, m * cost, governed_positions).final
            continue
        stressed = [x1.capped_net[k] - x1.turnover[k] * (m - 1) * cost for k in range(n)]
        mult = drawdown_governor(stressed).multipliers
        if stressed_as_governed and governed_positions:
            stressed_books[m] = net_of_cost(_scaled(x1.capped, mult), grid, n, cost_per_side=m * cost)[0]
        else:
            stressed_books[m] = [mult[k] * stressed[k] for k in range(n)]

    bench = inputs.bench[1.0]
    bar = a1_kill_bar(
        x1.final,
        bench,
        n_trials=2,
        var_trials=var_trials,
        mean_block=17,
        seed=42,
        cost_stressed_returns=stressed_books[1.5],
        regime_slices=year_slices(x1.final, inputs.ts),
        benchmark_slices=year_slices(bench, inputs.ts),
        decisive_start=DAILY_DECISIVE_START,
        n_resamples=N_RESAMPLES,
    )
    record33 = inputs.record33_net[1.0]
    record33_sharpe = sharpe(record33, periods_per_year=PPY_DAILY)
    record33_maxdd = max_drawdown(record33)
    sharpe_full = sharpe(x1.final, periods_per_year=PPY_DAILY)
    maxdd = max_drawdown(x1.final)
    criterion_b = maxdd <= 0.15
    criterion_c = sharpe_full >= record33_sharpe
    return {
        "ann_vol": volatility(x1.final, periods_per_year=PPY_DAILY),
        "cap_breach_bars": sum(1 for k in range(n) if any(x1.capped[a][k] != x1.combined[a][k] for a in ASSETS)),
        "cost_stress_1_5x_sharpe_ann": sharpe(stressed_books[1.5], periods_per_year=PPY_DAILY),
        "cost_stress_2x_sharpe_ann": sharpe(stressed_books[2.0], periods_per_year=PPY_DAILY),
        "cost_stress_pass": int(bar["cost_stress_pass"]),
        "criterion_b_maxdd_le_15pct": int(criterion_b),
        "criterion_c_sharpe_ge_record33": int(criterion_c),
        "decisive_start": DAILY_DECISIVE_START,
        "dsr": bar["dsr"],
        "dsr_pass": int(bar["dsr_pass"]),
        "governor_occupancy": {key: x1.multipliers.count(level) for key, level in (("0.25", 0.25), ("0.5", 0.5), ("1.0", 1.0))},
        "max_drawdown": maxdd,
        "mean_w_A": statistics.mean(w[0] for w in x1.weights),
        "n_resamples": N_RESAMPLES,
        "n_slices_compared": bar["worst_slice_relative"]["n_compared"],
        "passes": int(criterion_b and criterion_c),
        "record33_max_drawdown": record33_maxdd,
        "record33_sharpe_full": record33_sharpe,
        "sharpe_full": sharpe_full,
        "sharpe_post_warmup": sharpe(x1.final[DAILY_DECISIVE_START:], periods_per_year=PPY_DAILY),
        "spa_p_value_decisive": bar["spa_p_value"],
        "spa_p_value_full": bar["spa_p_value_full"],
        "spa_pass": int(bar["spa_pass"]),
        "worst_slice_relative_pass": int(bar["worst_slice_pass"]),
        "benchmark_net_sharpe_full": sharpe(bench, periods_per_year=PPY_DAILY),
        "benchmark_net_sharpe_decisive": sharpe(bench[DAILY_DECISIVE_START:], periods_per_year=PPY_DAILY),
    }
