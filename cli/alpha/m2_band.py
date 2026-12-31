"""The third try of family M2 (docs/specs/00189-m2-third-try-design.md), over a `perp_list.Panel`'s arrays alone."""

from __future__ import annotations

from collections.abc import Mapping
from typing import NamedTuple

import numpy as np

from cli.alpha import perp_book, perp_lines, perp_list
from cli.alpha.coin_ranking import carried

BTC = "PF_XBTUSD"
STEP = 168
DAY = 24
MOVES = 56
BAND = 1.0
FEWEST = 10
FEE = 5e-4
STRESS = 1.5
YEARS = ("2023", "2024", "2025", "2026")
KEYS = frozenset({*perp_lines.Lines._fields, "under_stress", "parts", "btc_column", "traded", "decisions"})


def first_row(panel: perp_list.Panel) -> int:
    """The grid's first row: the panel's first month start with `perp_list.WINDOW_HOURS` rows behind it, whatever its list
    holds."""
    months = perp_list.month_rows(panel)
    if not months:
        raise perp_list.Refusal(f"the panel holds no month start with {perp_list.WINDOW_HOURS} hours behind it, so no decision")
    return months[0]


def grid(first: int, hours: int) -> np.ndarray:
    """The weekly rows of an array of `hours` rows, rising: every `STEP` hours from `first`, none after the row before the
    last. The one place the weekly rows are laid."""
    return np.arange(first, hours - 1, STEP, dtype=np.int64)


def decisions(panel: perp_list.Panel) -> np.ndarray:
    """The decisions' rows, rising: the weekly rows from the panel's first month start, and the first hour of each month
    whose list holds fewer than `FEWEST`; none after the row before the panel's last."""
    hours = len(panel.usd)
    weekly = grid(first_row(panel), hours)
    months = [row for row in perp_list.month_rows(panel) if row < hours - 1]
    short = [row for row in months if perp_list.month_list(panel, row).sum() < FEWEST]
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


class Measure(NamedTuple):
    q: np.ndarray  # (rows, 57, contracts): the log of each contract's close less the log of BTC's, the newest first
    d: np.ndarray  # (rows, 56, contracts): the daily changes, d[:, j - 1] = q[:, j - 1] - q[:, j]
    s: np.ndarray  # (rows, contracts): the sample deviation of the 56 changes
    z: np.ndarray  # (rows, contracts): the measure, NaN wherever defined is false
    defined: np.ndarray  # (rows, contracts) bool


def measure(close: np.ndarray, rows: np.ndarray, btc: int) -> Measure:
    """The measure of every contract at each row of `rows`, on `inputs`' `close`, `BTC` at column `btc`.

    A row `a` reads the `MOVES + 1` closes `DAY` hours apart whose newest is at row `a - 1`. `q` is the difference of two
    logarithms, never the logarithm of the quotient: the two forms part where a coin's closes are a fixed multiple of
    BTC's. `s` is numpy's `std(axis=1, ddof=1)` over the 56 changes, and `z` is `(q_0 - q_56) / (s * sqrt(56))`, the
    numerator one difference and the denominator one product. A measure is defined where each of the coin's closes and of
    BTC's is there, its row 0 or more and its value finite and above 0, and `s` is not 0.0, compared exactly; a row below 0
    is no close, never a row counted from the array's end. No numpy warning is raised on a close that is not there."""
    ladder = (rows - 1)[:, None] - DAY * np.arange(MOVES + 1)
    value = close[ladder]
    there = (ladder >= 0)[:, :, None] & np.isfinite(value) & (value > 0.0)
    with np.errstate(all="ignore"):
        q = np.log(value) - np.log(value[:, :, [btc]])
        d = q[:, :-1] - q[:, 1:]
        s = d.std(axis=1, ddof=1)
        z = (q[:, 0] - q[:, -1]) / (s * np.sqrt(MOVES))
    whole = there.all(axis=1)
    defined = whole & whole[:, [btc]] & (s != 0.0)
    z[~defined] = np.nan
    return Measure(q, d, s, z, defined)


def step(state: np.ndarray, z: np.ndarray, defined: np.ndarray) -> np.ndarray:
    """The states after one weekly row, int64, from the states before it, each +1, 0 or -1, and the row's measure. The first
    that applies: an undefined measure gives 0; `z` above `BAND` +1; `z` below `-BAND` -1; a +1 with `z` below 0, or a -1
    with `z` above 0, gives 0; otherwise the state stays. Every inequality is strict, and `defined` alone says which
    measure is undefined, never a NaN of `z`."""
    long, short = state == 1, state == -1
    cases = [~defined, z > BAND, z < -BAND, (long & (z < 0.0)) | (short & (z > 0.0))]
    return np.select(cases, [0, 1, -1, 0], default=state).astype(np.int64)


def states(close: np.ndarray, rows: np.ndarray, btc: int) -> np.ndarray:
    """The state of every contract after each row of `rows`, int64: `step` run from 0 through the rows in order, each row's
    measure `measure`'s. It is of `close` alone and keeps nothing between calls."""
    taken = measure(close, rows, btc)
    state = np.zeros(close.shape[1], dtype=np.int64)
    after = np.empty(taken.z.shape, dtype=np.int64)
    for row in range(len(rows)):
        state = step(state, taken.z[row], taken.defined[row])
        after[row] = state
    return after


class Faced(NamedTuple):
    stands: np.ndarray  # (decisions,) bool: whether the book stands at the decision
    counted: np.ndarray  # (decisions, contracts) bool: the coins counted, PF_XBTUSD's column never true
    n: np.ndarray  # (decisions,) int64: N, the count of the counted coins, the book standing or not
    state: np.ndarray  # (decisions, contracts) int64: every contract's state at the decision
    before: np.ndarray  # (decisions, contracts) int64: its state after the weekly row before that state's own, 0 where none
    measured: np.ndarray  # (decisions, contracts) bool: whether its measure at that state's weekly row is defined


def faced(given: Mapping[str, np.ndarray], at: np.ndarray, btc: int, first: int) -> Faced:
    """What each decision of `at` faces on `inputs`' arrays, `BTC` at column `btc`, the weekly rows laid from row `first`.

    The states are those of the whole grid, rebuilt from `close` alone whatever rows `at` holds, and a decision takes the
    state after the last weekly row at or before it, 0 where there is none: a decision off the grid updates nothing. A state
    is of price alone, kept for every contract, on the list or off it, standing or closed, and where the book does not
    stand. A decision at row `a` reads the list and the standing of row `a - 1`. `FEWEST` is held to the list as it was
    drawn, `BTC` and a listed contract that has closed since among them, and the book holds no test of `BTC`'s closes."""
    close, listed, standing = given["close"], given["listed"], given["standing"]
    rows = grid(first, len(close))
    after = states(close, rows, btc)
    defined = measure(close, rows, btc).defined
    week = np.searchsorted(rows, at, side="right")
    none = np.zeros((1, close.shape[1]), dtype=np.int64)
    state = np.vstack([none, after])[week]
    before = np.vstack([none, none, after])[week]
    measured = np.vstack([none.astype(bool), defined])[week]
    on, up = listed[at - 1], standing[at - 1]
    counted = on & up
    counted[:, btc] = False
    n = counted.sum(axis=1)
    stands = (on.sum(axis=1) >= FEWEST) & on[:, btc] & up[:, btc] & (n >= 1)
    return Faced(stands, counted, n, state, before, measured)


def asked(seen: Faced, btc: int) -> np.ndarray:
    """The weights of what the decisions of `seen` face, float, `BTC` at column `btc`: 0.0 everywhere where the book does not
    stand; where it stands a counted coin's is its state over `N`, and `BTC`'s the count of the short coins less the count
    of the long ones, over `N`, one quotient of counts and never a sum of the coins' weights, whose float turns on the
    columns the coins stand in. Every weight is finite."""
    held = np.where(seen.stands[:, None] & seen.counted, seen.state, 0)
    over = np.maximum(seen.n, 1)  # 1 where no coin is counted: the book does not stand there, and every weight is 0.0
    out = held / over[:, None]
    n_long, n_short = (held > 0).sum(axis=1), (held < 0).sum(axis=1)
    out[:, btc] = (n_short - n_long) / over
    return out


def rule(btc: int, first: int) -> perp_book.Rule:
    """The rule of a panel whose `BTC` stands at column `btc` and whose first month start is row `first`: a function of
    `inputs`' arrays and the decisions' rows `at` alone, which keeps nothing between calls and returns, per decision and
    contract, the weight `asked` gives what `faced` finds, the reduction behind `s` named in `measure`'s docstring."""

    def weights(given: Mapping[str, np.ndarray], at: np.ndarray) -> np.ndarray:
        return asked(faced(given, at, btc, first), btc)

    return weights


class Book(NamedTuple):
    at: np.ndarray  # the decisions' rows
    seen: Faced  # what each decision faces, of the arrays whole
    weights: np.ndarray  # (decisions, contracts): the rule's weights, as it returned them
    result: perp_book.Result


def book(panel: perp_list.Panel, weights: perp_book.Rule) -> Book:
    """The try's one entry: the book of the rule `weights` over `panel`, at `decisions(panel)` on `inputs(panel)`. The gate
    probes every decision, where the substrate's default probes 24 of them, so a rule that reads ahead at one decision
    alone is refused as `perp_book.LookAhead`. It compares rows of weights, and so proves nothing of how the arrays and
    the decisions were built, nor of a state no weight of its row shows: that of a contract not counted, and every state
    where the book does not stand. `Book.seen` and `Book.weights` are further calls on those arrays, outside the gate."""
    at, given = decisions(panel), inputs(panel)
    result = perp_book.simulate(panel, weights, given, at, probes=len(at))
    return Book(at, faced(given, at, column(panel), first_row(panel)), np.asarray(weights(given, at)), result)


class Tables(NamedTuple):
    net: np.ndarray  # (days, contracts): each contract's daily net, the array line 4 reads
    stressed: np.ndarray  # (days, contracts): the same under the stress
    days: np.ndarray  # (days,) datetime64[D]
    market: np.ndarray  # (days,): PF_XBTUSD's daily return


def tables(panel: perp_list.Panel, result: perp_book.Result) -> Tables:
    """The arrays the lines are read from, of the book `result` over `panel`, each from the first month start's day on."""
    net = perp_book.daily(perp_book.net(result, fee=FEE), panel.hour0)
    stressed = perp_book.daily(perp_book.net(result, fee=FEE, stress=STRESS), panel.hour0)
    days = np.datetime64(panel.hour0 // 24, "D") + np.arange(len(net))
    market = perp_lines.market_days(perp_book.fills(panel)[:, column(panel)], panel.hour0)
    first = first_row(panel) // 24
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
    cut = first_row(panel) // 24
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
    days = len(perp_book.daily(result.traded, panel.hour0)) - first_row(panel) // 24
    btc = column(panel)
    return {
        "coins_per_year": float(np.delete(result.traded, btc, axis=1).sum() / (days / 365)),
        "btc_per_year": float(result.traded[:, btc].sum() / (days / 365)),
        "unrecorded_share": float(result.traded[~np.isfinite(panel.cost10)].sum() / result.traded.sum()),
    }


def counts(seen: Faced, weights: np.ndarray, btc: int, years: float) -> dict[str, int | float]:
    """Over a `Book`'s decisions, from its `seen` and its `weights`, `BTC` at column `btc`, the window `years` long: `count`
    of them; `not_standing`, those at which the book does not stand; `no_side`, those of the others at which no counted
    coin has a side, a state other than 0. The ten others are over the decisions at which the book stands, with a side or
    without: the mean of `N` and of the counts of the counted coins with a side, long, short and with an undefined measure;
    the mean of `BTC`'s weight as the rule returned it and of its absolute value, and the shares of them at which it is
    below 0 and at which it is 0.0; and `state_changes_per_year`, the count a year of the counted coins whose state differs
    from the one after the weekly row before, whether or not the book stood at that row."""
    held = np.where(seen.counted, seen.state, 0)
    sided = (held != 0).sum(axis=1)
    stood = seen.stands
    own = weights[stood, btc]
    changed = (seen.counted & (seen.state != seen.before)).sum(axis=1)
    return {
        "count": len(weights),
        "not_standing": int((~seen.stands).sum()),
        "no_side": int((seen.stands & (sided == 0)).sum()),
        "n_mean": float(seen.n[stood].mean()),
        "sided_mean": float(sided[stood].mean()),
        "n_long_mean": float((held[stood] == 1).sum(axis=1).mean()),
        "n_short_mean": float((held[stood] == -1).sum(axis=1).mean()),
        "undefined_mean": float((seen.counted & ~seen.measured)[stood].sum(axis=1).mean()),
        "btc_weight_mean": float(own.mean()),
        "btc_size_mean": float(np.abs(own).mean()),
        "btc_short_share": float((own < 0.0).mean()),
        "btc_zero_share": float((own == 0.0).mean()),
        "state_changes_per_year": float(changed[stood].sum() / years),
    }


def read(panel: perp_list.Panel) -> dict:
    """The try's metrics over `panel`, their keys `KEYS`, each leaf a finite builtin number. The lines are read before the
    figures, so a book that never held anything is refused there and no figure divides by 0."""
    btc = column(panel)
    made = book(panel, rule(btc, first_row(panel)))
    cut = tables(panel, made.result)
    plain, under = lines(cut)
    return {
        **plain._asdict(),
        "ahead": int(plain.ahead),
        "under_stress": {**under._asdict(), "ahead": int(under.ahead)},
        "parts": parts(panel, made.result),
        "btc_column": btc_column(cut.net, btc),
        "traded": traded(panel, made.result),
        "decisions": counts(made.seen, made.weights, btc, len(cut.days) / 365),
    }


def verdict(metrics: Mapping) -> str:
    return "park" if metrics["ahead"] else "reject"
