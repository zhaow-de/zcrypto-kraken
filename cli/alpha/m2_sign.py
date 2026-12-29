"""The first try of family M2 (docs/specs/00187-m2-first-try-design.md D1 to D5, D7 and D10): its decisions, the three
hourly arrays its rule reads, the rule, the entry that books it, the lines the book is read against, the figures reported
beside them and the rule of two arms, over a `perp_list.Panel`'s arrays alone.

Row `r` of an hourly array is the hour that starts `r` hours after the panel's `hour0`; a weight and a result are shares of
a constant book."""

from __future__ import annotations

from collections.abc import Mapping
from typing import NamedTuple

import numpy as np

from cli.alpha import perp_book, perp_lines, perp_list
from cli.alpha.coin_ranking import carried

BTC = "PF_XBTUSD"
DAYS_OF_MONTH = (1, 8, 15, 22)
LOOKBACK = 1440
WEIGHT = 0.05
FEWEST = 10
FEE = 5e-4
STRESS = 1.5
YEARS = ("2023", "2024", "2025", "2026")
KEYS = frozenset({*perp_lines.Lines._fields, "under_stress", "parts", "traded", "decisions"})


def decisions(panel: perp_list.Panel) -> np.ndarray:
    """The decisions' rows, rising: 00:00 UTC on each day of `DAYS_OF_MONTH`, from the panel's first month start to the row
    before its last."""
    months = perp_list.month_rows(panel)
    if not months:
        raise perp_list.Refusal(f"the panel holds no month start with {perp_list.WINDOW_HOURS} hours behind it, so no decision")
    rows = np.arange(0, len(panel.usd) - 1, 24, dtype=np.int64)
    days = np.datetime64(panel.hour0 // 24, "D") + rows // 24
    day_of_month = (days - days.astype("datetime64[M]")).astype(np.int64) + 1
    return rows[(rows >= months[0]) & np.isin(day_of_month, DAYS_OF_MONTH)]


def inputs(panel: perp_list.Panel) -> dict[str, np.ndarray]:
    """The rule's three arrays, each per hour and contract. `close`: the hour's trade close, else its mark close, else the
    last earlier of either, NaN before a contract's first. Row `r` of `listed` is the list of the month that holds row
    `r + 1`, and of `standing` whether the contract's closing row is after `r + 1`, so that row `a - 1` holds the list and
    the standing of a decision at row `a`."""
    hours = len(panel.usd)
    ahead = np.arange(hours) + 1
    return {
        "close": carried(np.where(np.isfinite(panel.trade_close), panel.trade_close, panel.mark_close)),
        "listed": perp_list.listed(panel, np.minimum(ahead, hours - 1)),
        "standing": panel.closed > ahead[:, None],
    }


def column(panel: perp_list.Panel) -> int:
    """The place of `BTC` among the panel's contracts."""
    if BTC not in panel.contracts:
        raise perp_list.Refusal(f"the panel holds no {BTC}, the contract every move is measured against")
    return panel.contracts.index(BTC)


def _closes(close: np.ndarray, rows: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Per row of `rows` and contract, the close and whether it is there: its row 0 or more, its value finite and above 0."""
    value = close[rows]
    return value, (rows >= 0)[:, None] & np.isfinite(value) & (value > 0.0)


def rule(btc: int) -> perp_book.Rule:
    """The rule of a panel whose `BTC` stands at column `btc`, a function of `inputs`' arrays and the decisions' rows `at`:
    per decision and contract, the weight.

    A decision at row `a` reads rows `a - 1` and `a - 1 - LOOKBACK` and no other. A contract's move is the log of its newer
    close over its older, and its side the sign of that move less BTC's. It is held where it is listed and standing at row
    `a - 1`, is not BTC, and its two closes and BTC's two are there. With `m` the smaller of the two sides' counts, each
    held long weighs `WEIGHT * m` over the longs' count and each held short as much over the shorts', negative; every
    weight is 0.0 where a side is empty or the list of row `a - 1` holds fewer than `FEWEST` contracts, BTC and a listed
    contract that is not held counted among them."""

    def weights(given: Mapping[str, np.ndarray], at: np.ndarray) -> np.ndarray:
        close, listed, standing = given["close"], given["listed"], given["standing"]
        last = at - 1
        new, new_there = _closes(close, last)
        old, old_there = _closes(close, last - LOOKBACK)
        with np.errstate(all="ignore"):
            move = np.log(new / old)
            against = move - move[:, [btc]]
        there = new_there & old_there
        held = listed[last] & standing[last] & there & there[:, [btc]]
        held[:, btc] = False
        long, short = held & (against > 0.0), held & (against < 0.0)
        n_long, n_short = long.sum(axis=1), short.sum(axis=1)
        enough = listed[last].sum(axis=1) >= FEWEST
        m = np.where(enough, np.minimum(n_long, n_short), 0)
        up, down = (WEIGHT * m) / np.maximum(n_long, 1), (WEIGHT * m) / np.maximum(n_short, 1)
        return np.where(long, up[:, None], 0.0) - np.where(short, down[:, None], 0.0)

    return weights


class Book(NamedTuple):
    at: np.ndarray  # the decisions' rows
    listed: np.ndarray  # (decisions, contracts) bool: row a - 1 of the listed array, the list each decision faces
    weights: np.ndarray  # (decisions, contracts): the rule's weights, as it returned them
    result: perp_book.Result


def book(panel: perp_list.Panel, weights: perp_book.Rule) -> Book:
    """The try's one entry: the book of the rule `weights` over `panel`, at `decisions(panel)` on `inputs(panel)`. The gate
    probes every decision, where the substrate's default probes 24 of them, so a rule that reads ahead at one decision
    alone is refused as `perp_book.LookAhead`. `Book.weights` is a further call of the rule on the same arrays, the array
    the simulator booked for a rule that is a function of its arguments alone."""
    at, given = decisions(panel), inputs(panel)
    result = perp_book.simulate(panel, weights, given, at, probes=len(at))
    return Book(at, given["listed"][at - 1], np.asarray(weights(given, at)), result)


def _first_day(panel: perp_list.Panel) -> int:
    """The day of the panel's first month start, counted from the panel's first: the day the lines and the figures start."""
    return perp_list.month_rows(panel)[0] // 24


def lines(panel: perp_list.Panel, result: perp_book.Result) -> tuple[perp_lines.Lines, perp_lines.Lines]:
    """The lines of the book `result` over `panel`, and the same lines of the book under stress: per UTC day from the
    first month start's on, the net at a fee of `FEE`, the same with the fee and the crossing cost times `STRESS`, and
    `BTC`'s return at the price the book fills at. The second reads the stressed net where the first reads the net."""
    net = perp_book.daily(perp_book.net(result, fee=FEE), panel.hour0)
    stressed = perp_book.daily(perp_book.net(result, fee=FEE, stress=STRESS), panel.hour0)
    days = np.datetime64(panel.hour0 // 24, "D") + np.arange(len(net))
    market = perp_lines.market_days(perp_book.fills(panel)[:, column(panel)], panel.hour0)
    cut = _first_day(panel)
    net, stressed, days, market = net[cut:], stressed[cut:], days[cut:], market[cut:]
    return perp_lines.read(net, stressed, days, market), perp_lines.read(stressed, stressed, days, market)


def parts(panel: perp_list.Panel, result: perp_book.Result) -> dict[str, dict[str, float]]:
    """What the net is made of, over `window`, the days from the first month start's on, and over each year of `YEARS`:
    `price` as earned, and `fee`, `crossing` and `funding` as paid, the fee at `FEE` and never the stressed one. A day of
    another year stands in `window` alone."""
    cut = _first_day(panel)
    hourly = {"price": result.price, "fee": FEE * result.traded, "crossing": result.crossing, "funding": result.funding}
    daily = {name: perp_book.daily(x, panel.hour0)[cut:].sum(axis=1) for name, x in hourly.items()}
    days = np.datetime64(panel.hour0 // 24 + cut, "D") + np.arange(len(daily["price"]))
    years = days.astype("datetime64[Y]")
    spans = {"window": np.ones(len(days), dtype=bool), **{year: years == np.datetime64(year) for year in YEARS}}
    return {span: {name: float(x[rows].sum()) for name, x in daily.items()} for span, rows in spans.items()}


def traded(panel: perp_list.Panel, result: perp_book.Result) -> dict[str, float]:
    """`per_year`: what the book traded, times the book a year, over the days from the first month start's to the panel's
    last. `unrecorded_share`: the share of it traded in an hour whose cost of a 10,000 USD order is not recorded."""
    days = len(perp_book.daily(result.traded, panel.hour0)) - _first_day(panel)
    return {
        "per_year": float(result.traded.sum() / (days / 365)),
        "unrecorded_share": float(result.traded[~np.isfinite(panel.cost10)].sum() / result.traded.sum()),
    }


def counts(listed: np.ndarray, weights: np.ndarray) -> dict[str, int | float]:
    """Over a `Book`'s decisions, from its `listed` and its `weights`: `count` of them; `short_list`, those whose list
    holds fewer than `FEWEST`; `one_sided`, those of the others that weigh nothing; and over the decisions that are
    neither, the mean count of longs and of shorts and the mean of the absolute weights' sum."""
    short = listed.sum(axis=1) < FEWEST
    idle = ~short & ~weights.any(axis=1)
    held = weights[~short & ~idle]
    return {
        "count": len(weights),
        "short_list": int(short.sum()),
        "one_sided": int(idle.sum()),
        "n_long_mean": float((held > 0.0).sum(axis=1).mean()),
        "n_short_mean": float((held < 0.0).sum(axis=1).mean()),
        "gross_mean": float(np.abs(held).sum(axis=1).mean()),
    }


def read(panel: perp_list.Panel) -> dict:
    """The try's metrics over `panel`, their keys `KEYS`: the lines' twelve fields, the same under stress in
    `under_stress`, then `parts`, `traded` and `decisions`, every leaf a builtin `int` or `float`. The lines are read
    before the figures, so a book that never held anything is refused there and no figure divides by 0."""
    made = book(panel, rule(column(panel)))
    plain, under = lines(panel, made.result)
    return {
        **plain._asdict(),
        "ahead": int(plain.ahead),
        "under_stress": {**under._asdict(), "ahead": int(under.ahead)},
        "parts": parts(panel, made.result),
        "traded": traded(panel, made.result),
        "decisions": counts(made.listed, made.weights),
    }


def verdict(metrics: Mapping) -> str:
    """The rule of two arms: AHEAD parks the try and anything else rejects it, a near miss among it."""
    return "park" if metrics["ahead"] else "reject"
