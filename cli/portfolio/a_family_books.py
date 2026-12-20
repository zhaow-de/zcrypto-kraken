"""The A family's books rebuilt for the second batch's Tier 6 readings: gated-B1, and groups A (records 17–24, A1 with
its short carry) and B (records 25–32, A2 Donchian), as docs/specs/00183-tier6-second-batch-design.md D3, D4 and D11
decide them.

Each group is an inputs function, every series that no gap enters built once at one cost, and a figures function of
one combination, each gap a keyword-only parameter with no default whose values are the spec's candidate names. Every
series is a daily return series on the union calendar, return k the move from stamp k to stamp k + 1. BTC is
forward-filled before any build, since A1 and A2 refuse a None in BTC; every other asset's absent bar contributes
nothing. The carry is a margin rate, not a fee: no cost a caller passes moves it.
"""

from __future__ import annotations

import math
import statistics
from datetime import datetime
from typing import NamedTuple

from cli.alpha import A1Config, A2Config, a1_book_returns, a2_book_returns
from cli.alpha.killbar import literal_kill_bar, net_of_cost_verdict
from cli.backtest import run_backtest
from cli.benchmark import returns_from_prices, sma_gate, vol_target
from cli.costs import margin_carry, margin_rate
from cli.portfolio.record43_book import ASSETS, COST_PER_SIDE, PPY_DAILY, btc_forward_filled, position_turnover
from cli.portfolio.record44_legs import REGISTRY_PATH, STUB_YEARS, a1_family_var_trials_4h
from cli.registry import TrialRegistry
from cli.validation import max_drawdown, sharpe

# The stored post-warm-up Sharpes read bars k >= 200, after gated-B1's 200-bar gate can first open.
POSTWARMUP_START = 200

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
