"""The daily coin ranking (docs/specs/00180-coin-ranking-trial-design.md D1 to D4 and D7): its lists, model, book and test values,
over arrays alone.

Row `t` of a daily array is day `t`, and row `24 * t + hour` of an hourly one is that hour's start. The trade of day `t` is made at
01:00 and reads the bar of `t - 1`. Contracts and pairs stand in the order of their names, by which equal values are ranked."""

from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple

import numpy as np

# D1
SLEEVES = 7
SIDE = 0.4
# D2, a cost in bp a side
LIST_DAYS, LIST_TRADED, LIST_HOURS, LIST_COST = 90, 81, 720, 20.0
LEARNING_USD = 100_000.0
# D3
WINDOW = 61
HORIZON = 5
CUT = 8.0
PENALTY = 0.1
# D4, the two costs in bp a side
FEE = 5e-4
TRADE_COST = 40.0
UNRECORDED_COST = 40.0
# D7
CARRY_OVER = 10
# D3, the names that never teach
NOT_COINS = frozenset(
    """
    USD EUR GBP CHF CAD AUD JPY USDT USDC USDG USDD USDS USDE USDQ USDR DAI PYUSD RLUSD TUSD UST USTC EURT EURC EURQ
    EURR EUROP EURI EURS GUSD BUSD FRAX FDUSD USD1 USAT MIM LUSD PAXG XAUT TBTC WBTC CBBTC KBTC LSETH METH CMETH STETH
    WSTETH CBETH RETH MSOL JITOSOL BSOL WETH WAXL ETH2 LUNA2 AUDT CADT GHO RAI SUSD
    """.split()
)

_SPREAD = 12  # the column of `s` among the inputs


class Bars(NamedTuple):
    """Per day and pair: the log close, carried over a missing day; the log of one plus the traded USD, 0 on one; the two wicks;
    whether the day has a bar."""

    close: np.ndarray
    volume: np.ndarray
    upper: np.ndarray
    lower: np.ndarray
    traded: np.ndarray


class Panel(NamedTuple):
    bars: Bars
    usd: np.ndarray  # per day and pair, NaN without a bar
    teaches: np.ndarray  # per pair, whether its name may stand on the learning list
    pair: np.ndarray  # per contract, the column of its USD pair
    opened: np.ndarray  # per contract, a day
    closed: np.ndarray  # per contract, the first day it is gone
    mark: np.ndarray  # per day and contract, the price at 01:00, NaN without one
    cost: np.ndarray  # per hour and contract, bp a side, NaN unrecorded
    funding: np.ndarray  # per hour it starts and contract, a share of the position, NaN unknown


class Plan(NamedTuple):
    """Per day, what the 01:00 trade knows: the lists, the forecasts, the weights wanted of one sleeve and who may be traded."""

    learning: np.ndarray
    futures: np.ndarray
    forecast: np.ndarray
    target: np.ndarray
    allowed: np.ndarray


class Book(NamedTuple):
    """Per day, side (long, short) and coin, shares of NAV; funding is positive when paid."""

    price: np.ndarray
    funding: np.ndarray
    traded: np.ndarray
    crossing: np.ndarray


def carried(x: np.ndarray) -> np.ndarray:
    """Each column's last finite value, NaN before its first."""
    there = np.isfinite(x)
    last = np.maximum.accumulate(np.where(there, np.arange(len(x))[:, None], 0), axis=0)
    return np.take_along_axis(np.where(there, x, np.nan), last, axis=0)


def bars_of(open_: np.ndarray, high: np.ndarray, low: np.ndarray, close: np.ndarray, usd: np.ndarray) -> Bars:
    """From the prices and the traded USD per day and pair, NaN on a day without a bar."""
    traded = np.isfinite(close)
    return Bars(
        close=carried(np.log(close)),
        volume=np.log1p(np.where(traded, usd, 0.0)),
        upper=np.log(high / np.maximum(open_, close)),
        lower=np.log(np.minimum(open_, close) / low),
        traded=traded,
    )


def _medians(x: np.ndarray, columns: np.ndarray) -> np.ndarray:
    """The median of what each of `columns` holds, NaN for the others."""
    out = np.full(x.shape[1], np.nan)
    out[columns] = np.nanmedian(x[:, columns], axis=0)
    return out


def futures_list(start: int, panel: Panel) -> np.ndarray:
    """Per contract, whether it is on the list of the quarter that starts on day `start`, by the `LIST_DAYS` days before it."""
    traded = panel.bars.traded[start - LIST_DAYS : start, panel.pair].sum(0)
    cost = panel.cost[24 * (start - LIST_DAYS) : 24 * start]
    recorded = np.isfinite(cost).sum(0) >= LIST_HOURS
    open_then = (panel.opened < start) & (panel.closed > start)
    return open_then & (traded >= LIST_TRADED) & (_medians(cost, recorded) <= LIST_COST)


def learning_list(start: int, panel: Panel) -> np.ndarray:
    """Per pair, whether the model learns from it in the quarter that starts on day `start`, by the `LIST_DAYS` days before it."""
    days = slice(start - LIST_DAYS, start)
    often = panel.bars.traded[days].sum(0) >= LIST_TRADED
    return panel.teaches & (_medians(panel.usd[days], often) >= LEARNING_USD)


def lists(panel: Panel, quarters: Sequence[int], first: int) -> tuple[np.ndarray, np.ndarray]:
    """Per day, the learning list by pair and the futures list by contract, the latter from day `first` on and a contract off it
    from its closing day; `quarters` are the days they start on."""
    days = np.arange(len(panel.mark))[:, None]
    learning, futures = np.zeros(panel.usd.shape, bool), np.zeros(panel.mark.shape, bool)
    for start, end in zip(quarters, [*quarters[1:], len(days)]):
        learning[start:end] = learning_list(start, panel)
        futures[start:end] = futures_list(start, panel)
    return learning, futures & (days >= first) & (days < panel.closed)


def rankable(bars: Bars) -> np.ndarray:
    """Per day and pair: a bar that day, and the pair's first at least `WINDOW` - 1 days earlier."""
    days = np.arange(len(bars.traded))[:, None]
    return (days - bars.traded.argmax(0) >= WINDOW - 1) & bars.traded


def _correlation(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    a, b = a - a.mean(-1, keepdims=True), b - b.mean(-1, keepdims=True)
    return (a * b).sum(-1) / (np.sqrt((a * a).sum(-1) * (b * b).sum(-1)) + 1e-12)


def _inputs(close: np.ndarray, volume: np.ndarray, upper: np.ndarray, lower: np.ndarray) -> np.ndarray:
    """(coins, 24) from each coin's window of `WINDOW` days, the last one today, and today's wicks."""
    d, dv = np.diff(close), np.diff(volume)
    last, d20, v20, dv20 = close[:, -20:], d[:, -20:], volume[:, -20:], dv[:, -20:]
    s = d20.std(-1) + 1e-9
    out = [(close[:, -1] - close[:, -1 - k]) / (s * np.sqrt(k)) for k in (1, 3, 5, 10, 20, 60)]
    for k in (10, 20, 60):
        low, high = close[:, -k:].min(-1), close[:, -k:].max(-1)
        out.append((close[:, -1] - low) / (high - low + 1e-9))
    out += [(close[:, -1] - close[:, -k:].mean(-1)) / s for k in (10, 60)]
    out += [d[:, -5:].std(-1) / (d.std(-1) + 1e-9), s]
    time, level = np.arange(20) - 9.5, last - last.mean(-1, keepdims=True)
    out.append((level * time).sum(-1) ** 2 / ((time * time).sum() * (level * level).sum(-1) + 1e-12))
    out.append((d20 > 0).mean(-1))
    out.append(dv20.sum(-1) / (np.abs(dv20).sum(-1) + 1e-9))
    out += [volume[:, -5:].mean(-1) - volume.mean(-1), v20.std(-1)]
    out += [_correlation(d20, dv20), _correlation(last, v20)]
    moved = np.abs(d20) * np.exp(v20 - v20[:, -1:])
    out.append(moved.std(-1) / (moved.mean(-1) + 1e-12))
    out += [last.argmax(-1).astype(float), upper / s, lower / s]
    return np.stack(out, -1)


def model_inputs(bars: Bars, columns: np.ndarray, end: int) -> np.ndarray:
    """(end, pairs, 24) for the pairs `columns` marks, NaN where the day cannot rank the pair."""
    out = np.full((end, len(columns), 24), np.nan)
    ranked = rankable(bars) & columns
    for day in range(WINDOW - 1, end):
        who = np.flatnonzero(ranked[day])
        close, volume = (x[day - WINDOW + 1 : day + 1, who].T for x in (bars.close, bars.volume))
        out[day, who] = _inputs(close, volume, bars.upper[day, who], bars.lower[day, who])
    return out


def moves_ahead(bars: Bars) -> np.ndarray:
    """Per day and pair, the plain return over the next `HORIZON` days, NaN without a bar at either end."""
    out = np.full(bars.close.shape, np.nan)
    both = bars.traded[:-HORIZON] & bars.traded[HORIZON:]
    out[:-HORIZON] = np.where(both, np.expm1(bars.close[HORIZON:] - bars.close[:-HORIZON]), np.nan)
    return out


def _places(x: np.ndarray, member: np.ndarray) -> np.ndarray:
    """Along the last axis, each member's place from the lowest, equal values in column order."""
    return np.argsort(np.argsort(np.where(member, x, np.inf), axis=-1, kind="stable"), axis=-1)


def scaled_ranks(x: np.ndarray, member: np.ndarray) -> np.ndarray:
    """Along the last axis, the members' ranks at mean 0 and standard deviation 1; 0 for the rest."""
    n = member.sum(-1, keepdims=True)
    return np.where(member, (_places(x, member) - (n - 1) / 2) / np.sqrt(np.maximum(n * n - 1, 1) / 12), 0.0)


def ridge(x: np.ndarray, y: np.ndarray, penalty: float) -> np.ndarray:
    # Each sum over one column at a time: a matrix product's last digits change with the number of threads.
    gram = np.stack([(x * x[:, [j]]).sum(0) for j in range(x.shape[1])])
    return np.linalg.solve(gram + penalty * np.eye(len(gram)), (x * y[:, None]).sum(0))


def lessons(inputs: np.ndarray, bars: Bars, learning: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Per day and pair, the inputs ranked over the day's learning list and the target, NaN where the row teaches nothing."""
    end = len(inputs)
    member = learning[:end] & np.isfinite(inputs[..., 0])
    ranked = np.stack([scaled_ranks(inputs[..., j], member) for j in range(inputs.shape[-1])], -1)
    ahead = np.where(member, moves_ahead(bars)[:end], np.nan)
    there = np.isfinite(ahead)
    mean = np.where(there, ahead, 0.0).sum(-1, keepdims=True) / np.maximum(there.sum(-1, keepdims=True), 1)
    return ranked, np.clip((ahead - mean) / inputs[..., _SPREAD], -CUT, CUT)


def forecasts(
    bars: Bars, learning: np.ndarray, futures: np.ndarray, pair: np.ndarray, *, learn_from: int, fits: Sequence[int], last: int
) -> np.ndarray:
    """(days to `last`, contracts): what the trade of each day reads, from the bar of the day before ranked over the day's own
    list, by the fit of the latest of `fits` at or before the day; NaN off the list or where the bar cannot rank the coin."""
    columns = learning.any(0)
    columns[pair[futures.any(0)]] = True
    inputs = model_inputs(bars, columns, last)
    ranked, target = lessons(inputs, bars, learning)
    out = np.full((last + 1, len(pair)), np.nan)
    for start, end in zip(fits, [*fits[1:], last + 1]):
        if start > last:
            break
        rows = slice(learn_from, start - HORIZON)
        there = np.isfinite(target[rows])
        x, y = ranked[rows][there], target[rows][there]
        weights = ridge(x, y - y.mean(), PENALTY * len(x))
        for day in range(start, min(end, last + 1)):
            seen = inputs[day - 1, pair]
            member = futures[day] & np.isfinite(seen[:, 0])
            out[day] = np.where(member, (scaled_ranks(seen.T, member).T * weights).sum(-1), np.nan)
    return out


def target_weights(forecast: np.ndarray, eligible: np.ndarray) -> np.ndarray:
    """Per day, the top fifth of the ranked coins long and the bottom fifth short, at 1.0 a side."""
    member = eligible & np.isfinite(forecast)
    n = np.maximum(1, np.round(member.sum(-1, keepdims=True) / 5))
    long, short = _places(-forecast, member) < n, _places(forecast, member) < n
    return np.where(member, (long.astype(float) - short) / n, 0.0)


def may_trade(mark: np.ndarray, cost_before: np.ndarray, gone: np.ndarray) -> np.ndarray:
    """Per day and contract; `cost_before` is that of the hour before the trade's, in bp a side."""
    still = np.zeros(mark.shape, bool)
    still[1:] = mark[1:] == mark[:-1]
    return ~still & np.isfinite(mark) & (cost_before <= TRADE_COST) & ~gone


def plan(panel: Panel, *, quarters: Sequence[int], learn_from: int, fits: Sequence[int], first: int, last: int) -> Plan:
    """Rows 0 to `last`; every fit's lessons start on the day `learn_from`."""
    end = last + 1
    learning, futures = (x[:end] for x in lists(panel, quarters, first))
    forecast = forecasts(panel.bars, learning, futures, panel.pair, learn_from=learn_from, fits=fits, last=last)
    gone = np.arange(end)[:, None] >= panel.closed
    allowed = may_trade(panel.mark[:end], panel.cost[::24][:end], gone)
    return Plan(learning, futures, forecast, target_weights(forecast, futures), allowed)


def with_stand_in(funding: np.ndarray, quarters: Sequence[int]) -> np.ndarray:
    """An unknown hour at the contract's mean over that quarter, 0 where the quarter has none; an hour before the first of
    `quarters` stays unknown."""
    out = funding.copy()
    for start, end in zip(quarters, [*quarters[1:], len(funding)]):
        hours = out[24 * start : 24 * end]
        known = np.isfinite(hours)
        mean = np.where(known, hours, 0.0).sum(0) / np.maximum(known.sum(0), 1)
        hours[:] = np.where(known, hours, mean)
    return out


def daily_funding(funding: np.ndarray, first: int, last: int) -> np.ndarray:
    """Per day from `first` to `last` and contract, the 24 hours that start from 01:00 the day before to 00:00 on the day."""
    return funding[24 * (first - 1) + 1 : 24 * last + 1].reshape(-1, 24, funding.shape[1]).sum(1)


def moves(mark: np.ndarray) -> np.ndarray:
    """Per day and contract, the plain return since the day before; a missing price keeps the last, and its return books the whole
    move."""
    price = carried(mark)
    out = np.zeros(mark.shape)
    out[1:] = np.where(np.isfinite(price[:-1]), price[1:] / price[:-1] - 1.0, 0.0)
    return out


def crossing_cost(cost: np.ndarray, gone: np.ndarray) -> np.ndarray:
    """The cost of the trade's own hour as a share, from bp; `UNRECORDED_COST` for a contract that is gone or an hour without one."""
    return np.where(gone | ~np.isfinite(cost), UNRECORDED_COST, cost) / 1e4


def book(
    target: np.ndarray,
    allowed: np.ndarray,
    gone: np.ndarray,
    move: np.ndarray,
    funding: np.ndarray,
    crossing: np.ndarray,
    *,
    side: float = SIDE,
) -> Book:
    """The sleeves over the rows given, which start empty; nothing is renewed on the last, where everything held is closed."""
    price, paid, traded = (np.zeros((len(target), 2, target.shape[1])) for _ in range(3))
    held = np.zeros((SLEEVES, 2, target.shape[1]))
    for day in range(len(target)):
        whole = held.sum(0)
        price[day], paid[day] = whole * move[day], whole * funding[day]
        held = held * (1.0 + move[day])
        if day == len(target) - 1:
            traded[day] = np.abs(held).sum(0)
            break
        traded[day] = np.where(gone[day], np.abs(held).sum(0), 0.0)
        held = np.where(gone[day], 0.0, held)
        sleeve = day % SLEEVES
        wanted = np.stack([np.maximum(target[day], 0.0), np.minimum(target[day], 0.0)]) * side / SLEEVES
        renewed = np.where(allowed[day], wanted, held[sleeve])
        traded[day] += np.abs(renewed - held[sleeve])
        held[sleeve] = renewed
    return Book(price, paid, traded, traded * crossing[:, None])


def net_by_coin(b: Book, *, stress: float = 1.0, receipts: bool = True, fee: float = FEE) -> np.ndarray:
    """Per day and coin. `stress` multiplies every cost and every coin's payment, never a receipt; a coin's funding is that of its
    sleeves together."""
    funding = b.funding.sum(1)
    charged = stress * np.maximum(funding, 0.0) + (np.minimum(funding, 0.0) if receipts else 0.0)
    return b.price.sum(1) - stress * (fee * b.traded + b.crossing).sum(1) - charged


def without_market(
    daily: np.ndarray, market: np.ndarray, years: np.ndarray, *, turning: Sequence[int] = ()
) -> tuple[np.ndarray, np.ndarray]:
    """`daily` less its slope on `market`, and the slopes: one a calendar year, fitted with one common mean. Each span of `turning`
    lets every slope move with the sum of `market` over that many days before."""
    past = [np.array([market[max(0, day - span) : day].sum() for day in range(len(market))]) for span in turning]
    x = np.column_stack([np.ones(len(daily)), *(market * (years == y) for y in np.unique(years)), *(market * p for p in past)])
    b = ridge(x, daily, 0.0)
    return daily - (x[:, 1:] * b[1:]).sum(-1), b[1 : 1 + len(np.unique(years))]


def t_value(daily: np.ndarray) -> float:
    """The mean over its standard error, the error allowing for `CARRY_OVER` days of carry-over (Newey and West, Bartlett
    weights)."""
    e = daily - daily.mean()
    v = (e * e).sum() + sum(2 * (1 - gap / (CARRY_OVER + 1)) * (e[gap:] * e[:-gap]).sum() for gap in range(1, CARRY_OVER + 1))
    return float(daily.mean() / (np.sqrt(v) / len(daily)))


def list_average(move: np.ndarray, listed: np.ndarray, priced: np.ndarray) -> np.ndarray:
    """Per day, the mean move of the coins listed on the row before and priced on both; 0 on row 0, which no list precedes."""
    counted = listed[:-1] & priced[:-1] & priced[1:]
    out = np.zeros(len(move))
    out[1:] = np.where(counted, move[1:], 0.0).sum(-1) / np.maximum(counted.sum(-1), 1)
    return out


def largest_fall(daily: np.ndarray) -> float:
    """From the highest sum so far, the start's 0 included."""
    total = np.cumsum(daily)
    return float((np.maximum.accumulate(np.maximum(total, 0.0)) - total).max())


def tax(daily: np.ndarray, years: np.ndarray, rate: float) -> float:
    """`rate` on each calendar year's net gain, a year's loss set against later years alone."""
    due = loss = 0.0
    for year in np.unique(years):
        gain = float(daily[years == year].sum()) + loss
        due, loss = due + rate * max(gain, 0.0), min(gain, 0.0)
    return due


def rank_correlation(forecast: np.ndarray, bars: Bars, pair: np.ndarray, first: int) -> float:
    """The mean, over the days from `first` on whose `HORIZON` days are over, of the rank correlation between the day's forecast
    and the moves from the bar of the day before."""
    ahead = moves_ahead(bars)[:, pair]
    daily = []
    for day in range(first, min(len(forecast), len(ahead) - HORIZON + 1)):
        member = np.isfinite(forecast[day]) & np.isfinite(ahead[day - 1])
        both = scaled_ranks(forecast[day], member) * scaled_ranks(ahead[day - 1], member)
        daily.append(both.sum() / max(member.sum(), 1))
    return float(np.mean(daily))
