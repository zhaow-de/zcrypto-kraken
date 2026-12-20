"""The A family's books rebuilt for the second batch's Tier 6 readings: gated-B1, and groups A (records 17–24, A1 with
its short carry), B (records 25–32, A2 Donchian), D (records 36–39, the 4h A2 arms) and E (records 40–42, the daily A2
arms held at a cadence), as docs/specs/00183-tier6-second-batch-design.md D3, D4, D6, D7 and D11 decide them.

Each group is an inputs function, which builds once at one cost the books and benchmarks that no gap enters, and a
figures function of one combination, each gap a keyword-only parameter with no default whose values are the spec's
candidate names. Every series is a return series on its group's union calendar, daily, or 4h for group D, return k the
move from stamp k to stamp k + 1. BTC is forward-filled before any book is built, since A1 and A2 refuse a None in BTC;
every other asset's absent bar contributes nothing; groups D's and E's benchmarks read the raw prices. The carry is a
margin rate, not a fee: no cost a caller passes moves it.
"""

from __future__ import annotations

import math
import statistics
from datetime import datetime
from typing import NamedTuple

from cli.alpha import A1Config, A2Config, a1_book_returns, a2_book_returns
from cli.alpha.killbar import a1_kill_bar, literal_kill_bar, net_of_cost_verdict
from cli.backtest import run_backtest
from cli.benchmark import returns_from_prices, sma_gate, vol_target
from cli.costs import margin_carry, margin_rate
from cli.portfolio import CombinedSystemConfig, build_combined_system
from cli.portfolio.record43_book import (
    ASSETS,
    COST_PER_SIDE,
    DECISIVE_START,
    PPY_4H,
    PPY_DAILY,
    a1_offset_mean_book,
    a2_arm_book,
    asset_return_grid,
    btc_forward_filled,
    held_offset_books,
    net_of_cost,
    position_turnover,
)
from cli.portfolio.record44_legs import (
    N_RESAMPLES,
    REGISTRY_PATH,
    STUB_YEARS,
    a1_family_var_trials_4h,
    benchmark_4h_net_of_cost,
    calendar_year_slices,
)
from cli.registry import TrialRegistry
from cli.validation import deflated_sharpe_ratio, max_drawdown, reality_check_pvalue, sharpe

# The stored post-warm-up Sharpes read bars k >= 200, after gated-B1's 200-bar gate can first open.
POSTWARMUP_START = 200

DAILY_DECISIVE_START = 230

# The records whose stored per-period Sharpes are a daily group's registered dispersion.
_DISPERSION_RECORDS = {"A": range(17, 25), "B": range(25, 33)}


def bar_start_year_slices(returns: list[float], ts: list[datetime], *, drop_stubs: bool) -> dict[str, list[float]]:
    """Returns grouped by the calendar year of each bar's start stamp, `ts[k]`, the rule the registered year counts
    follow (109 returns in 2013 on the daily set); `drop_stubs` leaves out `STUB_YEARS`, the partial first and last
    years. `record44_legs.calendar_year_slices` is the bar-close rule."""
    out: dict[str, list[float]] = {}
    for k, r in enumerate(returns):
        year = ts[k].year
        if drop_stubs and year in STUB_YEARS:
            continue
        out.setdefault(str(year), []).append(r)
    return out


def gated_b1_positions(daily_prices_ff: dict[str, list[float | None]]) -> list[float]:
    """Gated-B1's BTC position a return: the 200-bar SMA gate times a 10 %/yr vol target on 30 bars of BTC's returns,
    at most fully invested. `daily_prices_ff` is BTC-forward-filled."""
    btc = daily_prices_ff["BTC"]
    gate = sma_gate(btc, window=200)
    vol = vol_target(returns_from_prices(btc), target_vol=0.10 / math.sqrt(365), lookback=30)
    return [gate[k] * vol[k] for k in range(len(gate))]


def gated_b1_net(daily_prices_ff: dict[str, list[float | None]], *, cost_per_side: float = COST_PER_SIDE) -> list[float]:
    """Gated-B1's net return a bar, its own turnover from flat charged `cost_per_side`; at 0.0 its zero-fee series."""
    returns = returns_from_prices(daily_prices_ff["BTC"])
    return run_backtest(returns, gated_b1_positions(daily_prices_ff), fee_rate=cost_per_side, periods_per_year=PPY_DAILY)[
        "net_returns"
    ]


def short_carry(positions: dict[str, list[float]], n: int) -> list[float]:
    """The margin carry a bar: each short position's notional held 24 h at its asset's high-band rate, an opening
    charge and six 4-hourly rollovers; a long or flat position pays none."""
    out: list[float] = []
    for k in range(n):
        carry = 0.0
        for asset in ASSETS:
            position = positions[asset][k]
            if position < 0:
                carry += margin_carry(abs(position), 24, margin_rate(asset, band="high"))
        out.append(carry)
    return out


def registered_var_trials(group: str) -> float:
    """A group's registered DSR dispersion in per-period Sharpe² units: for A and B the sample variance of its eight
    records' stored per-period Sharpes, read from the registry when called; for D the 4h A-family variance, and for E,
    daily, six times it."""
    if group in _DISPERSION_RECORDS:
        metrics = {r.trial_id: r.metrics for r in TrialRegistry(REGISTRY_PATH).records}
        return statistics.variance([metrics[t]["per_period_sharpe"] for t in _DISPERSION_RECORDS[group]])
    if group == "D":
        return a1_family_var_trials_4h()
    if group == "E":
        return 6 * a1_family_var_trials_4h()
    raise ValueError(f"group must be 'A', 'B', 'D' or 'E', got {group!r}")


def _net(gross: list[float], turnover: list[float], carry: list[float], cost_per_side: float) -> list[float]:
    return [g - t * cost_per_side - c for g, t, c in zip(gross, turnover, carry, strict=True)]


class GroupAInputs(NamedTuple):
    ts: list[datetime]
    zero_fee_book: list[float]
    book_base_returns: list[float]
    asset_positions: dict[str, list[float]]
    turnover: list[float]
    carry: list[float]
    gated_b1_zero_fee: list[float]
    gated_b1_net: list[float]
    cost_per_side: float
    short_band: float
    target_vol: float


def group_a_inputs(
    daily_ts: list[datetime],
    daily_prices: dict[str, list[float | None]],
    *,
    short_band: float,
    target_vol: float,
    cost_per_side: float = COST_PER_SIDE,
) -> GroupAInputs:
    """Group A's A1 book at one configuration, its two grosses (the zero-fee book and the book before its vol target),
    its turnover from flat and carry, and gated-B1 at zero fee and at `cost_per_side`; the net is the figures'."""
    prices_ff = btc_forward_filled(daily_prices)
    config = A1Config(
        base="equal_risk_basket", regime="ensemble", short="confirmed_bear", target_vol=target_vol, short_band=short_band
    )
    out = a1_book_returns(prices_ff, prices_ff["BTC"], config=config)
    book = out["net_returns"]
    positions = out["asset_positions"]
    return GroupAInputs(
        ts=list(daily_ts),
        zero_fee_book=book,
        book_base_returns=out["book_base_returns"],
        asset_positions=positions,
        turnover=position_turnover(positions, len(book)),
        carry=short_carry(positions, len(book)),
        gated_b1_zero_fee=gated_b1_net(prices_ff, cost_per_side=0.0),
        gated_b1_net=gated_b1_net(prices_ff, cost_per_side=cost_per_side),
        cost_per_side=cost_per_side,
        short_band=short_band,
        target_vol=target_vol,
    )


def group_a_figures(inputs: GroupAInputs, *, a_gross: str, n_trials: int, var_trials: float) -> dict:
    """Records 17–24's figures at one `a_gross`, the gross the cost is charged against: `"positions"`, the zero-fee
    book, whose return is the sum of each asset's position times its return; or `"book_base"`, the book before its vol
    target. That gross less turnover × cost less carry is the net, read by `net_of_cost_sharpe` and by the bar's cost
    leg. The bar's other legs read the zero-fee book against zero-fee gated-B1, and `ann_sharpe`, `per_period_sharpe`
    and `max_drawdown` are the zero-fee book's. Each flag is an int."""
    if a_gross == "positions":
        net = _net(inputs.zero_fee_book, inputs.turnover, inputs.carry, inputs.cost_per_side)
    elif a_gross == "book_base":
        net = _net(inputs.book_base_returns, inputs.turnover, inputs.carry, inputs.cost_per_side)
    else:
        raise ValueError(f"a_gross must be 'positions' or 'book_base', got {a_gross!r}")
    bar = literal_kill_bar(
        inputs.zero_fee_book,
        inputs.gated_b1_zero_fee,
        n_trials=n_trials,
        var_trials=var_trials,
        mean_block=17,
        seed=42,
        cost_stressed_returns=net,
        regime_slices=bar_start_year_slices(inputs.zero_fee_book, inputs.ts, drop_stubs=False),
    )
    per_period = sharpe(inputs.zero_fee_book)
    net_sharpe = sharpe(net) * math.sqrt(PPY_DAILY)
    gated_b1_net_sharpe = sharpe(inputs.gated_b1_net) * math.sqrt(PPY_DAILY)
    return {
        "ann_sharpe": per_period * math.sqrt(PPY_DAILY),
        "per_period_sharpe": per_period,
        "max_drawdown": max_drawdown(inputs.zero_fee_book),
        "dsr": bar["dsr"],
        "dsr_pass": int(bar["dsr_pass"]),
        "spa_p_value": bar["spa_p_value"],
        "spa_pass": int(bar["spa_pass"]),
        "cost_pass": int(bar["cost_stress_pass"]),
        "worst_slice_sharpe": bar["worst_slice_sharpe"],
        "worst_slice_pass": int(bar["worst_slice_pass"]),
        "passes": int(bar["passes"]),
        "net_of_cost_sharpe": net_sharpe,
        "margin_carry_drag_pct_yr": 100 * PPY_DAILY * statistics.mean(inputs.carry),
        "short_band": inputs.short_band,
        "target_vol": inputs.target_vol,
        "gated_b1_net_sharpe": gated_b1_net_sharpe,
        "leg_net_of_cost_ge_gated_b1": int(net_sharpe >= gated_b1_net_sharpe),
    }


class GroupBInputs(NamedTuple):
    ts: list[datetime]
    zero_fee_book: list[float]
    asset_positions: dict[str, list[float]]
    turnover: list[float]
    carry: list[float]
    net: list[float]
    gated_b1_zero_fee: list[float]
    gated_b1_net: list[float]
    cost_per_side: float
    lookbacks: tuple[int, int, int]
    short_on: bool
    target_vol: float


def group_b_inputs(
    daily_ts: list[datetime],
    daily_prices: dict[str, list[float | None]],
    *,
    lookbacks: tuple[int, int, int],
    short_on: bool,
    target_vol: float,
    cost_per_side: float = COST_PER_SIDE,
) -> GroupBInputs:
    """Group B's A2 book at one configuration, its turnover from flat and carry, its net (the zero-fee book less
    turnover × `cost_per_side` less carry), and gated-B1 at zero fee and at `cost_per_side`."""
    prices_ff = btc_forward_filled(daily_prices)
    config = A2Config(lookbacks=lookbacks, short="on" if short_on else "off", target_vol=target_vol)
    out = a2_book_returns(prices_ff, config=config)
    book = out["net_returns"]
    positions = out["asset_positions"]
    turnover = position_turnover(positions, len(book))
    carry = short_carry(positions, len(book))
    return GroupBInputs(
        ts=list(daily_ts),
        zero_fee_book=book,
        asset_positions=positions,
        turnover=turnover,
        carry=carry,
        net=_net(book, turnover, carry, cost_per_side),
        gated_b1_zero_fee=gated_b1_net(prices_ff, cost_per_side=0.0),
        gated_b1_net=gated_b1_net(prices_ff, cost_per_side=cost_per_side),
        cost_per_side=cost_per_side,
        lookbacks=lookbacks,
        short_on=short_on,
        target_vol=target_vol,
    )


def group_b_figures(inputs: GroupBInputs, *, b_maxdd: str, b_bench2014: str, n_trials: int, var_trials: float) -> dict:
    """Records 25–32's figures at one combination: `b_maxdd` names the series of `max_drawdown`, and `b_bench2014` the
    gated-B1 series whose 2014 per-period Sharpe is read, each `"zero_fee"` or `"net"`. The bar reads the zero-fee
    book against zero-fee gated-B1, its cost leg the net; the head-to-head SPA is the net against gated-B1's net.
    Each flag is an int."""
    if b_maxdd == "zero_fee":
        drawdown_series = inputs.zero_fee_book
    elif b_maxdd == "net":
        drawdown_series = inputs.net
    else:
        raise ValueError(f"b_maxdd must be 'zero_fee' or 'net', got {b_maxdd!r}")
    if b_bench2014 == "zero_fee":
        gated_b1_2014 = inputs.gated_b1_zero_fee
    elif b_bench2014 == "net":
        gated_b1_2014 = inputs.gated_b1_net
    else:
        raise ValueError(f"b_bench2014 must be 'zero_fee' or 'net', got {b_bench2014!r}")
    bar = literal_kill_bar(
        inputs.zero_fee_book,
        inputs.gated_b1_zero_fee,
        n_trials=n_trials,
        var_trials=var_trials,
        mean_block=17,
        seed=42,
        cost_stressed_returns=inputs.net,
        regime_slices=bar_start_year_slices(inputs.zero_fee_book, inputs.ts, drop_stubs=False),
    )
    verdict = net_of_cost_verdict(inputs.net, inputs.gated_b1_net, mean_block=17, seed=42)
    per_period = sharpe(inputs.zero_fee_book)
    net_sharpe = sharpe(inputs.net) * math.sqrt(PPY_DAILY)
    net_sharpe_post = sharpe(inputs.net[POSTWARMUP_START:]) * math.sqrt(PPY_DAILY)
    gated_b1_net_sharpe = sharpe(inputs.gated_b1_net) * math.sqrt(PPY_DAILY)
    gated_b1_net_sharpe_post = sharpe(inputs.gated_b1_net[POSTWARMUP_START:]) * math.sqrt(PPY_DAILY)
    lb_min, lb_mid, lb_max = inputs.lookbacks
    return {
        "ann_sharpe": per_period * math.sqrt(PPY_DAILY),
        "per_period_sharpe": per_period,
        "max_drawdown": max_drawdown(drawdown_series),
        "dsr": bar["dsr"],
        "dsr_pass": int(bar["dsr_pass"]),
        "spa_p_value": bar["spa_p_value"],
        "spa_pass": int(bar["spa_pass"]),
        "cost_pass": int(bar["cost_stress_pass"]),
        "worst_slice_sharpe": bar["worst_slice_sharpe"],
        "worst_slice_pass": int(bar["worst_slice_pass"]),
        "killbar_passes": int(bar["passes"]),
        "net_of_cost_spa_p": verdict["spa_p_value"],
        "net_of_cost_beats": int(verdict["beats"]),
        "net_of_cost_sharpe": net_sharpe,
        "net_of_cost_sharpe_postwarmup": net_sharpe_post,
        "spot_drag_pct_yr": 100 * PPY_DAILY * inputs.cost_per_side * statistics.mean(inputs.turnover),
        "margin_drag_pct_yr": 100 * PPY_DAILY * statistics.mean(inputs.carry),
        "lb_min": lb_min,
        "lb_mid": lb_mid,
        "lb_max": lb_max,
        "short_on": int(inputs.short_on),
        "target_vol": inputs.target_vol,
        "gated_b1_2014_pp_sharpe": sharpe(bar_start_year_slices(gated_b1_2014, inputs.ts, drop_stubs=False)["2014"]),
        "gated_b1_net_sharpe": gated_b1_net_sharpe,
        "gated_b1_net_sharpe_postwarmup": gated_b1_net_sharpe_post,
        "leg_net_of_cost_ge_gated_b1": int(net_sharpe >= gated_b1_net_sharpe and net_sharpe_post >= gated_b1_net_sharpe_post),
    }


class GroupDInputs(NamedTuple):
    ts: list[datetime]
    net: list[float]
    gross: list[float]
    turnover: list[float]
    cost_stressed: list[float]
    bench: list[float]
    decisive: list[list[float]]
    cost_per_side: float
    lookbacks: tuple[int, int, int]
    target_vol: float


def group_d_inputs(
    h4_ts: list[datetime],
    h4_prices: dict[str, list[float | None]],
    *,
    lookbacks: tuple[int, int, int],
    target_vol: float,
    cost_per_side: float = COST_PER_SIDE,
) -> GroupDInputs:
    """Group D's 4h A2 arm at one configuration: its net at `cost_per_side`, its zero-fee gross and turnover from flat,
    and the ×1.5 series, the gross charged 1.5 × the cost on the same turnover; the 4h benchmark at the cost, from the
    raw prices; and the decisive outperformance column, the arm's net less the benchmark's from `DECISIVE_START`."""
    prices_ff = btc_forward_filled(h4_prices)
    arm = a2_arm_book(prices_ff, lookbacks=lookbacks, target_vol=target_vol, cost_per_side=cost_per_side)
    n = len(arm.net)
    turnover = position_turnover(arm.positions, n)
    bench = benchmark_4h_net_of_cost(h4_prices, cost_per_side=cost_per_side)
    return GroupDInputs(
        ts=list(h4_ts),
        net=arm.net,
        gross=arm.gross,
        turnover=turnover,
        cost_stressed=[arm.gross[k] - turnover[k] * (1.5 * cost_per_side) for k in range(n)],
        bench=bench,
        decisive=[[arm.net[k] - bench[k]] for k in range(DECISIVE_START, n)],
        cost_per_side=cost_per_side,
        lookbacks=lookbacks,
        target_vol=target_vol,
    )


def group_d_figures(
    inputs: GroupDInputs, *, d_maxdd: str, d_year: str, d_seed_block: str | None, n_trials: int, var_trials: float
) -> dict:
    """Records 36–39's figures at one combination: `d_maxdd` names the series of `max_drawdown`, `"net"` or
    `"zero_fee"`; `d_year` the stamp a bar's year is read from, `"start"` or `"close"`, the stub years dropped; and
    `d_seed_block` the block of the seed-7 and seed-1234 SPAs on the decisive column, `"b30"` or `"b102"`, or `None` for
    record 36, which stores neither and none of the three SPA legs. The ratified bar reads the arm's net against the
    4h benchmark, its cost leg the ×1.5 series. Each flag is an int."""
    if d_maxdd == "net":
        drawdown_series = inputs.net
    elif d_maxdd == "zero_fee":
        drawdown_series = inputs.gross
    else:
        raise ValueError(f"d_maxdd must be 'net' or 'zero_fee', got {d_maxdd!r}")
    if d_year == "start":
        book_slices = bar_start_year_slices(inputs.net, inputs.ts, drop_stubs=True)
        bench_slices = bar_start_year_slices(inputs.bench, inputs.ts, drop_stubs=True)
    elif d_year == "close":
        book_slices = calendar_year_slices(inputs.net, inputs.ts)
        bench_slices = calendar_year_slices(inputs.bench, inputs.ts)
    else:
        raise ValueError(f"d_year must be 'start' or 'close', got {d_year!r}")
    if d_seed_block == "b30":
        seed_block = 30
    elif d_seed_block == "b102":
        seed_block = 102
    elif d_seed_block is None:
        seed_block = None
    else:
        raise ValueError(f"d_seed_block must be 'b30', 'b102' or None, got {d_seed_block!r}")
    bar = a1_kill_bar(
        inputs.net,
        inputs.bench,
        n_trials=n_trials,
        var_trials=var_trials,
        mean_block=30,
        seed=42,
        cost_stressed_returns=inputs.cost_stressed,
        regime_slices=book_slices,
        benchmark_slices=bench_slices,
        decisive_start=DECISIVE_START,
        n_resamples=N_RESAMPLES,
    )
    b102 = reality_check_pvalue(inputs.decisive, mean_block=102, n_resamples=N_RESAMPLES, seed=42)["p_value"]
    per_period = sharpe(inputs.net)
    figures = {
        "ann_sharpe_noc": sharpe(inputs.net, periods_per_year=PPY_4H),
        "ann_sharpe_noc_decisive": sharpe(inputs.net[DECISIVE_START:], periods_per_year=PPY_4H),
        "cost_stress_pass": int(bar["cost_stress_pass"]),
        "decisive_start": DECISIVE_START,
        "dsr_corrected": bar["dsr"],
        "dsr_pass": int(bar["dsr_pass"]),
        "max_drawdown": max_drawdown(drawdown_series),
        "n_resamples": N_RESAMPLES,
        "passes": int(bar["passes"]),
        "per_period_sharpe_4h": per_period,
        "spa_p_decisive_b102": b102,
        "spa_p_decisive_b30": bar["spa_p_value"],
        "spa_pass": int(bar["spa_pass"]),
        "spot_drag_pct_yr": inputs.cost_per_side * PPY_4H * statistics.mean(inputs.turnover),
        "worst_slice_relative_pass": int(bar["worst_slice_pass"]),
        "benchmark_net_sharpe_full": sharpe(inputs.bench, periods_per_year=PPY_4H),
        "benchmark_net_sharpe_decisive": sharpe(inputs.bench[DECISIVE_START:], periods_per_year=PPY_4H),
        "benchmark_max_drawdown": max_drawdown(inputs.bench),
        "dsr_var33_undivided": deflated_sharpe_ratio(per_period, len(inputs.net), n_trials, 6 * var_trials),
    }
    if seed_block is not None:
        seed7 = reality_check_pvalue(inputs.decisive, mean_block=seed_block, n_resamples=N_RESAMPLES, seed=7)["p_value"]
        seed1234 = reality_check_pvalue(inputs.decisive, mean_block=seed_block, n_resamples=N_RESAMPLES, seed=1234)["p_value"]
        figures["spa_p_seed7"] = seed7
        figures["spa_p_seed1234"] = seed1234
        figures["leg_spa_b102"] = int(b102 < 0.05)
        figures["leg_spa_seed7"] = int(seed7 < 0.05)
        figures["leg_spa_seed1234"] = int(seed1234 < 0.05)
    return figures


class GroupEInputs(NamedTuple):
    ts: list[datetime]
    positions: dict[str, list[float]]
    offset_nets: list[list[float]]
    offset_turnovers: list[list[float]]
    book: list[float]
    bench: list[float]
    cost_per_side: float
    lookbacks: tuple[int, int, int]
    cadence: int


def group_e_inputs(
    daily_ts: list[datetime],
    daily_prices: dict[str, list[float | None]],
    *,
    lookbacks: tuple[int, int, int],
    cadence: int,
    cost_per_side: float = COST_PER_SIDE,
) -> GroupEInputs:
    """Group E's daily A2 arm at one configuration, held at `cadence` from every offset: each offset's net and turnover
    from flat at `cost_per_side`, the book, the offsets' mean net, and the daily benchmark at the cost, from the raw
    prices."""
    prices_ff = btc_forward_filled(daily_prices)
    positions = a2_book_returns(prices_ff, config=A2Config(lookbacks=lookbacks, short="off", target_vol=0.12))["asset_positions"]
    n = len(prices_ff["BTC"]) - 1
    offset_books = held_offset_books(positions, n, cadence=cadence)
    returns = asset_return_grid(prices_ff)
    offsets = [net_of_cost(book, returns, n, cost_per_side=cost_per_side) for book in offset_books]
    return GroupEInputs(
        ts=list(daily_ts),
        positions=positions,
        offset_nets=[net for net, _ in offsets],
        offset_turnovers=[turnover for _, turnover in offsets],
        book=a1_offset_mean_book(offset_books, returns, n, cost_per_side=cost_per_side),
        bench=build_combined_system(
            daily_prices, config=CombinedSystemConfig(spot_fee_per_side=cost_per_side)
        ).benchmark_net_of_cost,
        cost_per_side=cost_per_side,
        lookbacks=lookbacks,
        cadence=cadence,
    )


def group_e_figures(inputs: GroupEInputs, *, e_sharpe: str, e_year: str, n_trials: int, var_trials: float) -> dict:
    """Records 40–42's figures at one combination: `e_sharpe` names what `ann_sharpe_noc` and
    `ann_sharpe_noc_decisive` read, `"series"` the book's Sharpe or `"offset_mean"` the mean of the offsets' own
    Sharpes; `e_year` the stamp a bar's year is read from, `"start"` or `"close"`, the stub years dropped. The ratified
    bar reads the book against the daily benchmark, its cost leg the book less the offsets' mean turnover × half the
    cost; beside the stored keys, the bar's worst-slice detail. Each flag is an int."""
    if e_sharpe == "series":
        sharpe_full = sharpe(inputs.book, periods_per_year=PPY_DAILY)
        sharpe_decisive = sharpe(inputs.book[DAILY_DECISIVE_START:], periods_per_year=PPY_DAILY)
    elif e_sharpe == "offset_mean":
        sharpe_full = statistics.mean(sharpe(net, periods_per_year=PPY_DAILY) for net in inputs.offset_nets)
        sharpe_decisive = statistics.mean(
            sharpe(net[DAILY_DECISIVE_START:], periods_per_year=PPY_DAILY) for net in inputs.offset_nets
        )
    else:
        raise ValueError(f"e_sharpe must be 'series' or 'offset_mean', got {e_sharpe!r}")
    if e_year == "start":
        book_slices = bar_start_year_slices(inputs.book, inputs.ts, drop_stubs=True)
        bench_slices = bar_start_year_slices(inputs.bench, inputs.ts, drop_stubs=True)
    elif e_year == "close":
        book_slices = calendar_year_slices(inputs.book, inputs.ts)
        bench_slices = calendar_year_slices(inputs.bench, inputs.ts)
    else:
        raise ValueError(f"e_year must be 'start' or 'close', got {e_year!r}")
    n = len(inputs.book)
    mean_turnover = [statistics.mean(turnover[k] for turnover in inputs.offset_turnovers) for k in range(n)]
    bar = a1_kill_bar(
        inputs.book,
        inputs.bench,
        n_trials=n_trials,
        var_trials=var_trials,
        mean_block=17,
        seed=42,
        cost_stressed_returns=[inputs.book[k] - mean_turnover[k] * (0.5 * inputs.cost_per_side) for k in range(n)],
        regime_slices=book_slices,
        benchmark_slices=bench_slices,
        decisive_start=DAILY_DECISIVE_START,
        n_resamples=N_RESAMPLES,
    )
    relative = bar["worst_slice_relative"]
    return {
        "ann_sharpe_noc": sharpe_full,
        "ann_sharpe_noc_decisive": sharpe_decisive,
        "cost_stress_pass": int(bar["cost_stress_pass"]),
        "decisive_start": DAILY_DECISIVE_START,
        "dsr": bar["dsr"],
        "dsr_pass": int(bar["dsr_pass"]),
        "n_resamples": N_RESAMPLES,
        "passes": int(bar["passes"]),
        "spa_p_decisive": bar["spa_p_value"],
        "spa_p_full": bar["spa_p_value_full"],
        "spa_pass": int(bar["spa_pass"]),
        "spot_drag_pct_yr": inputs.cost_per_side * PPY_DAILY * statistics.mean(mean_turnover),
        "worst_slice_relative_pass": int(bar["worst_slice_pass"]),
        "benchmark_net_sharpe_full": sharpe(inputs.bench, periods_per_year=PPY_DAILY),
        "benchmark_net_sharpe_decisive": sharpe(inputs.bench[DAILY_DECISIVE_START:], periods_per_year=PPY_DAILY),
        "worst_book_slice": relative["worst_book_slice"],
        "worst_book_sharpe": relative["worst_book_sharpe"],
        "worst_benchmark_slice": relative["worst_benchmark_slice"],
        "worst_benchmark_sharpe": relative["worst_benchmark_sharpe"],
        "worst_slice_sharpe_delta": relative["worst_slice_sharpe_delta"],
        "beats_benchmark_worst": int(relative["beats_benchmark_worst"]),
        "n_slices_book_smaller_drawdown": relative["n_slices_book_smaller_drawdown"],
        "n_compared": relative["n_compared"],
    }
