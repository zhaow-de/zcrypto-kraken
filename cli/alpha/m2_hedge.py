"""The second try of family M2 (docs/specs/00188-m2-second-try-design.md), over a `perp_list.Panel`'s arrays alone; a weight
and a result are shares of a constant book."""

from __future__ import annotations

from collections.abc import Mapping
from typing import NamedTuple

import numpy as np

from cli.alpha import perp_book, perp_lines, perp_list
from cli.alpha.coin_ranking import carried

BTC = "PF_XBTUSD"
STEP = 168
LOOKBACK = 720
FEWEST = 10
FEE = 5e-4
STRESS = 1.5
YEARS = ("2023", "2024", "2025", "2026")
KEYS = frozenset({*perp_lines.Lines._fields, "under_stress", "parts", "btc_column", "traded", "decisions"})


def decisions(panel: perp_list.Panel) -> np.ndarray:
    """The decisions' rows, rising: every `STEP` hours from the panel's first month start, and the first hour of each month
    whose list holds fewer than `FEWEST`; none after the row before the panel's last."""
    months = perp_list.month_rows(panel)
    if not months:
        raise perp_list.Refusal(f"the panel holds no month start with {perp_list.WINDOW_HOURS} hours behind it, so no decision")
    last = len(panel.usd) - 1
    weekly = np.arange(months[0], last, STEP, dtype=np.int64)
    short = [row for row in months if row < last and perp_list.month_list(panel, row).sum() < FEWEST]
    return np.union1d(weekly, np.array(short, dtype=np.int64))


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


class Faced(NamedTuple):
    stands: np.ndarray  # (decisions,) bool: whether the book stands at the decision
    sided: np.ndarray  # (decisions, contracts) bool: the coins that have a side, PF_XBTUSD's column never true
    side: np.ndarray  # (decisions, contracts) float: +1.0, -1.0 or 0.0, and 0.0 wherever sided is false


def _closes(close: np.ndarray, rows: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Per row of `rows` and contract, the close and whether it is there: its row 0 or more, its value finite and above 0."""
    value = close[rows]
    return value, (rows >= 0)[:, None] & np.isfinite(value) & (value > 0.0)


def faced(given: Mapping[str, np.ndarray], at: np.ndarray, btc: int) -> Faced:
    """What each decision of `at` faces on `inputs`' arrays, `BTC` at column `btc`.

    A decision at row `a` reads rows `a - 1` and `a - 1 - LOOKBACK` and no other. `FEWEST` is held to the list as it was
    drawn, BTC and a listed contract without a side counted among them. A move is the logarithm of the two closes' quotient,
    so that two contracts whose quotients are one float are level. A coin that has a side keeps it where its move against
    BTC is no number, and that side is 0.0."""
    close, listed, standing = given["close"], given["listed"], given["standing"]
    last = at - 1
    new, new_there = _closes(close, last)
    old, old_there = _closes(close, last - LOOKBACK)
    with np.errstate(all="ignore"):
        move = np.log(new / old)
        against = move - move[:, [btc]]
    there = new_there & old_there
    on, up = listed[last], standing[last]
    stands = (on.sum(axis=1) >= FEWEST) & on[:, btc] & up[:, btc] & there[:, btc]
    sided = stands[:, None] & on & up & there
    sided[:, btc] = False
    side = np.where(sided & (against > 0.0), 1.0, 0.0) - np.where(sided & (against < 0.0), 1.0, 0.0)
    return Faced(stands, sided, side)


def rule(btc: int) -> perp_book.Rule:
    """The rule of a panel whose `BTC` stands at column `btc`, a function of `inputs`' arrays and the decisions' rows `at`:
    per decision and contract, the weight. A coin's is its side over the count of the coins that have one. BTC's is the count
    of the short coins less the count of the long ones, over the same count: one quotient of counts and never a sum of the
    coins' weights, whose float turns on the columns the coins stand in."""

    def weights(given: Mapping[str, np.ndarray], at: np.ndarray) -> np.ndarray:
        seen = faced(given, at, btc)
        n = seen.sided.sum(axis=1)
        n_long, n_short = (seen.side > 0.0).sum(axis=1), (seen.side < 0.0).sum(axis=1)
        over = np.where(n > 0, n, 1)  # 1 where no coin has a side: every side is 0.0 there, and so is every weight
        out = seen.side / over[:, None]
        out[:, btc] = (n_short - n_long) / over
        return out

    return weights


class Book(NamedTuple):
    at: np.ndarray  # the decisions' rows
    seen: Faced  # what each decision faces, of the arrays whole
    weights: np.ndarray  # (decisions, contracts): the rule's weights, as it returned them
    result: perp_book.Result


def book(panel: perp_list.Panel, weights: perp_book.Rule) -> Book:
    """The try's one entry: the book of the rule `weights` over `panel`, at `decisions(panel)` on `inputs(panel)`. The gate
    probes every decision, where the substrate's default probes 24 of them, so a rule that reads ahead at one decision
    alone is refused as `perp_book.LookAhead`. `Book.weights` is a further call of the rule on the same arrays, its rows
    as it returned them and not the holdings the simulator booked; `Book.seen` is `faced` on those arrays, outside the gate."""
    at, given = decisions(panel), inputs(panel)
    result = perp_book.simulate(panel, weights, given, at, probes=len(at))
    return Book(at, faced(given, at, column(panel)), np.asarray(weights(given, at)), result)


class Tables(NamedTuple):
    net: np.ndarray  # (days, contracts): each contract's daily net, the array line 4 reads
    stressed: np.ndarray  # (days, contracts): the same under the stress
    days: np.ndarray  # (days,) datetime64[D]
    market: np.ndarray  # (days,): PF_XBTUSD's daily return


def tables(panel: perp_list.Panel, result: perp_book.Result) -> Tables:
    """The four arrays the lines are read from, of the book `result` over `panel`: each over the UTC days from the first
    month start's on, before which no list stands and the book holds nothing."""
    net = perp_book.daily(perp_book.net(result, fee=FEE), panel.hour0)
    stressed = perp_book.daily(perp_book.net(result, fee=FEE, stress=STRESS), panel.hour0)
    days = np.datetime64(panel.hour0 // 24, "D") + np.arange(len(net))
    market = perp_lines.market_days(perp_book.fills(panel)[:, column(panel)], panel.hour0)
    first = perp_list.month_rows(panel)[0] // 24
    return Tables(net[first:], stressed[first:], days[first:], market[first:])


def lines(cut: Tables) -> tuple[perp_lines.Lines, perp_lines.Lines]:
    """The five lines of the book whose tables `cut` holds, and the same lines of that book under stress. `BTC`'s column
    stays in the table line 4 reads, as it stands."""
    plain = perp_lines.read(cut.net, cut.stressed, cut.days, cut.market)
    under = perp_lines.read(cut.stressed, cut.stressed, cut.days, cut.market)
    return plain, under


def parts(panel: perp_list.Panel, result: perp_book.Result) -> dict[str, dict[str, dict[str, float]]]:
    """What the net is made of, for `coins`, every column but `BTC`'s together, and for `btc`, its column apart: over
    `window`, the days from the first month start's on, and over each year of `YEARS`, `price` as earned, and `fee`,
    `crossing` and `funding` as paid, the fee at `FEE` and never the stressed one. A day of another year stands in `window`
    alone."""
    cut = perp_list.month_rows(panel)[0] // 24
    hourly = {"price": result.price, "fee": FEE * result.traded, "crossing": result.crossing, "funding": result.funding}
    daily = {name: perp_book.daily(x, panel.hour0)[cut:] for name, x in hourly.items()}
    days = np.datetime64(panel.hour0 // 24 + cut, "D") + np.arange(len(daily["price"]))
    years = days.astype("datetime64[Y]")
    spans = {"window": np.ones(len(days), dtype=bool), **{year: years == np.datetime64(year) for year in YEARS}}
    btc = np.arange(len(panel.contracts)) == column(panel)
    groups = {"coins": ~btc, "btc": btc}
    return {
        group: {span: {name: float(x[rows][:, columns].sum()) for name, x in daily.items()} for span, rows in spans.items()}
        for group, columns in groups.items()
    }


def btc_column(net: np.ndarray, btc: int) -> dict[str, int | float]:
    """Of a daily table per contract, `BTC` at column `btc`: `net`, its column's sum, and `largest`, 1 where no column's sum
    is above it, which is where line 4 took out an amount equal to it, and 0 where line 4 took out a coin's."""
    each = net.sum(axis=0)
    return {"net": float(each[btc]), "largest": int(each[btc] == each.max())}


def traded(panel: perp_list.Panel, result: perp_book.Result) -> dict[str, float]:
    """What the book traded, in times the book a year over the days from the first month start's to the panel's last, the
    coins together and `BTC` apart; and `unrecorded_share`, the share of all of it traded in an hour whose cost of a 10,000
    USD order is not recorded."""
    days = len(perp_book.daily(result.traded, panel.hour0)) - perp_list.month_rows(panel)[0] // 24
    btc = column(panel)
    return {
        "coins_per_year": float(np.delete(result.traded, btc, axis=1).sum() / (days / 365)),
        "btc_per_year": float(result.traded[:, btc].sum() / (days / 365)),
        "unrecorded_share": float(result.traded[~np.isfinite(panel.cost10)].sum() / result.traded.sum()),
    }


def counts(seen: Faced, weights: np.ndarray, btc: int) -> dict[str, int | float]:
    """Over a `Book`'s decisions, from its `seen` and its `weights`, `BTC` at column `btc`: `count` of them; `not_standing`,
    those at which the book does not stand; `no_coin`, those of the others at which no coin has a side; and over the
    decisions that are neither, the mean counts of the coins that have a side, of the long and of the short ones, the mean
    of BTC's weight and of its absolute value, and the share of them at which it is below 0."""
    n = seen.sided.sum(axis=1)
    held = seen.stands & (n > 0)
    own = weights[held, btc]
    return {
        "count": len(weights),
        "not_standing": int((~seen.stands).sum()),
        "no_coin": int((seen.stands & (n == 0)).sum()),
        "n_mean": float(n[held].mean()),
        "n_long_mean": float((seen.side[held] > 0.0).sum(axis=1).mean()),
        "n_short_mean": float((seen.side[held] < 0.0).sum(axis=1).mean()),
        "btc_weight_mean": float(own.mean()),
        "btc_size_mean": float(np.abs(own).mean()),
        "btc_short_share": float((own < 0.0).mean()),
    }


def read(panel: perp_list.Panel) -> dict:
    """The try's metrics over `panel`, their keys `KEYS`, each leaf a builtin number. `column` refuses a panel without `BTC`
    before anything else, and `book` one with no month start before `tables` takes the first. The lines are read before
    the figures, so a book that never held anything is refused there and no figure divides by 0."""
    btc = column(panel)
    made = book(panel, rule(btc))
    cut = tables(panel, made.result)
    plain, under = lines(cut)
    return {
        **plain._asdict(),
        "ahead": int(plain.ahead),
        "under_stress": {**under._asdict(), "ahead": int(under.ahead)},
        "parts": parts(panel, made.result),
        "btc_column": btc_column(cut.net, btc),
        "traded": traded(panel, made.result),
        "decisions": counts(made.seen, made.weights, btc),
    }


def verdict(metrics: Mapping) -> str:
    """The rule of two arms: ahead parks and anything else, a near miss included, rejects. A try gives no third value."""
    return "park" if metrics["ahead"] else "reject"
