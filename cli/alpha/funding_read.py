"""The funding read of the perpetuals (docs/specs/00186-funding-read-design.md D3 to D10): each month's list and its cut,
the ranking variable, the weekly rebalance rows and the coverage counts; the weekly book, its charges and a period's
figures; the read itself, the line it stands on and that line's word — over a `perp_list.Panel`'s arrays alone.

A weight and every amount of a book are shares of a book of gross 1, and a cost is bp a side."""

from __future__ import annotations

import math
from bisect import bisect_right
from collections.abc import Mapping, Sequence
from typing import NamedTuple

import numpy as np

from cli.alpha.perp_list import PEGGED, WINDOW_HOURS, Panel, Refusal, conditions, month_rows

RANK_HOURS, RANK_ENOUGH, LAG = 720, 648, 1  # the 720 hours that end one hour before the rebalance, 648 of them known
STEP, MIN_RANKED, CHEAPEST = 168, 10, 25
MIN_LIST, LIST_FROM = 25, np.datetime64("2024-01")
MOST_UNFUNDED, MOST_UNRANKED, MOST_MISSING = 0.10, 0.10, 0.03
QUIET_HOURS, STRESS = 168, 1.5
FEE_BP, NO_TRADE_BP, UNRECORDED_BP, GONE_BP = 5.0, 40.0, 40.0, 40.0
PLACE_LAGS, DAY_ENOUGH = (1, 7, 30), 20
NO_TRY, AHEAD = 8.18, 14.12  # % of gross a year
WHOLE_YEARS, WHOLE_HALVES = ("2024", "2025"), ("2024H1", "2024H2", "2025H1", "2025H2")
KEYS = frozenset({"line_not_measured", "line_no_try", "line_between", "line_ahead", "counts", "whole_list", "cheapest"})
WORDS = {"line_not_measured": "NOT MEASURED", "line_no_try": "NO TRY", "line_between": "BETWEEN", "line_ahead": "AHEAD"}


class Lists(NamedTuple):
    rows: tuple[int, ...]  # the month starts, `perp_list.month_rows(panel)`
    whole: np.ndarray  # (months, contracts) bool: the month's list
    cheapest: np.ndarray  # (months, contracts) bool: the list's `CHEAPEST` cheapest to cross
    eligible: np.ndarray  # per month, the contracts passing the listing and cost lines, no pegged name among them
    unfunded: np.ndarray  # per month, those of them short of the funding line


def lists(panel: Panel) -> Lists:
    """Each month's list and its cut. A contract is listed on the listing, cost and funding lines of `perp_list.conditions`,
    with no volume line, and under no pegged name; the cut is the list's `CHEAPEST` lowest medians of the cost recorded in
    the `WINDOW_HOURS` hours before the month start, a tie going to the earlier name, and the whole list where it is no
    longer."""
    rows = tuple(month_rows(panel))
    pegged = np.isin(panel.contracts, [f"PF_{coin}USD" for coin in PEGGED])
    by_name = np.argsort(panel.contracts, kind="stable")
    whole = np.zeros((len(rows), len(panel.contracts)), dtype=bool)
    cheapest = np.zeros_like(whole)
    eligible = np.zeros(len(rows), dtype=np.int64)
    unfunded = np.zeros(len(rows), dtype=np.int64)
    for index, row in enumerate(rows):
        lines = conditions(panel, row)
        passing = lines["open"] & lines["cost"] & ~pegged
        whole[index] = passing & lines["funding"]
        eligible[index] = passing.sum()
        unfunded[index] = (passing & ~lines["funding"]).sum()
        recorded = np.ma.masked_invalid(panel.cost[row - WINDOW_HOURS : row])
        median = np.ma.median(recorded, axis=0).filled(np.inf)
        order = by_name[np.argsort(median[by_name], kind="stable")]
        listed = order[whole[index, order]]
        cheapest[index, listed[:CHEAPEST]] = True
    return Lists(rows, whole, cheapest, eligible, unfunded)


def variable(funding: np.ndarray, at: int, hours: int = RANK_HOURS, enough: int = RANK_ENOUGH) -> np.ndarray:
    """Per contract, the mean of the known rates of the `hours` hours that end `LAG` hours before row `at` starts; NaN where
    fewer than `enough` of them are known."""
    end = at - LAG
    window = funding[end - hours : end]
    known = np.isfinite(window)
    count = known.sum(axis=0)
    return np.where(count >= enough, np.where(known, window, 0.0).sum(axis=0) / np.maximum(count, 1), np.nan)


def rebalance_rows(panel: Panel) -> np.ndarray:
    """The rebalances: the hour after the first month start, then every `STEP` hours while a row of the panel; none on a
    panel without a month start."""
    months = month_rows(panel)
    return np.arange(months[0] + 1, len(panel.usd), STEP) if months else np.zeros(0, dtype=np.int64)


def coverage(panel: Panel, drawn: Lists) -> dict:
    """The coverage counts of `drawn`, the lists of `panel`. By month: `lists` and `cut`, the two lengths; `eligible` and
    `unfunded`, as `Lists` has them; `unranked`, the most list members not yet closed that one rebalance of the month
    finds without the ranking variable. `unfunded_worst_share` is the largest `unfunded` over `eligible` of a month and
    `unranked_worst_share` the largest share of its open members a rebalance finds unranked, each over the months or
    rebalances whose base is above 0 and 0.0 without one. `rebalances` is their number."""
    months = month_names(panel, drawn.rows)
    eligible = dict(zip(months, drawn.eligible.tolist(), strict=True))
    unfunded = dict(zip(months, drawn.unfunded.tolist(), strict=True))
    unranked = dict.fromkeys(months, 0)
    found, bases = [], []
    for row in rebalance_rows(panel).tolist():
        month = bisect_right(drawn.rows, row) - 1
        members = drawn.whole[month] & (panel.closed > row)
        found.append(int((members & np.isnan(variable(panel.funding, row))).sum()))
        bases.append(int(members.sum()))
        unranked[months[month]] = max(unranked[months[month]], found[-1])
    return {
        "lists": dict(zip(months, drawn.whole.sum(axis=1).tolist(), strict=True)),
        "cut": dict(zip(months, drawn.cheapest.sum(axis=1).tolist(), strict=True)),
        "eligible": eligible,
        "unfunded": unfunded,
        "unfunded_worst_share": max((unfunded[month] / eligible[month] for month in months if eligible[month] > 0), default=0.0),
        "unranked": unranked,
        "unranked_worst_share": max((count / base for count, base in zip(found, bases, strict=True) if base > 0), default=0.0),
        "rebalances": len(found),
    }


def month_names(panel: Panel, rows: Sequence[int]) -> list[str]:
    """The calendar month, `2023-11`, of each row of `rows`."""
    day0 = np.datetime64(panel.hour0 // 24, "D")
    return [str((day0 + np.timedelta64(row // 24, "D")).astype("datetime64[M]")) for row in rows]


class Book(NamedTuple):
    at: np.ndarray  # the rebalance rows
    weights: np.ndarray  # (rebalances, contracts): the weights standing after each rebalance
    ranked: np.ndarray  # per rebalance: the members ranked
    wanted: np.ndarray  # per rebalance: contracts whose target differs from their weight
    blocked: np.ndarray  # per rebalance: those of them the no-trade rule left
    unrecorded: int  # trades charged `UNRECORDED_BP` for want of a 10,000 USD cost, the final close's among them
    earning: np.ndarray  # (hours, contracts): the weight that earns in the hour, 0.0 from a contract's closing hour on
    received: np.ndarray  # (hours, contracts): funding received, negative where paid
    missing: np.ndarray  # (hours, contracts) bool: a weight earning in an hour without a rate
    traded: np.ndarray  # (hours, contracts): the absolute change of weight booked in the hour
    fee: np.ndarray  # (hours, contracts)
    crossing: np.ndarray  # (hours, contracts)


def _side(place: np.ndarray, k: int, mine: np.ndarray) -> np.ndarray:
    """One side of the book: the contracts at the `k` first places, and each of `mine`, the names the side holds, among the
    `2 * k` first."""
    return (place < k) | (mine & (place < 2 * k))


def _targets(value: np.ndarray, able: np.ndarray, held: np.ndarray) -> np.ndarray:
    """Per contract, the weight the ranking asks for. The `able` are ranked by `value`, low to high, ties by position; with
    `n` of them and `k = max(1, round(n / 5))`, the `k` lowest are long and the `k` highest short, a contract `held` on a
    side stays on it inside that side's `2 * k`, and each side's names share 0.5 equally. Every other contract's is 0.0,
    and every contract's where `n` is under `MIN_RANKED`."""
    n = int(able.sum())
    if n < MIN_RANKED:
        return np.zeros(len(held))
    k = max(1, round(n / 5))
    order = np.flatnonzero(able)[np.argsort(value[able], kind="stable")]
    low, high = np.full(len(held), n), np.full(len(held), n)
    low[order], high[order] = np.arange(n), np.arange(n)[::-1]
    longs, shorts = _side(low, k, held > 0.0), _side(high, k, held < 0.0)
    return 0.5 * longs / longs.sum() - 0.5 * shorts / shorts.sum()


def book(panel: Panel, rows: Sequence[int], members: np.ndarray) -> Book:
    """The weekly book of `members`, one list per month start of `rows`, a rebalance taking the list of the last month start
    at or before it. At a rebalance `at`, in order: the weights standing earn up to and including `at`; a held contract
    closed at or before `at` leaves in its `closed` row, and one with neither a rate nor a 1,000 USD cost in any of the
    `QUIET_HOURS` rows before `at` leaves at `at`, each at `FEE_BP + GONE_BP`; the members that have the variable and are
    not closed are ranked; and a contract moves to its target only where the 1,000 USD cost of the row before `at` is
    recorded and at most `NO_TRADE_BP`, at `FEE_BP` and the 10,000 USD cost of `at`, `UNRECORDED_BP` where it has none.
    After the last rebalance the weights earn to the last row, where every contract not closed by then is closed as a move
    is charged. A contract earns in no hour from its `closed` row on or without a rate, and `-weight * rate` in every other."""
    hours, width = panel.funding.shape
    at = rebalance_rows(panel)
    if at.size and len(rows) == 0:
        raise Refusal("the book has a rebalance and no list to read at it: no month start was given")
    if at.size and at[0] < rows[0]:
        raise Refusal(f"the first rebalance, row {int(at[0])}, is before the first list's month start, row {rows[0]}")
    earning, traded, fee, crossing = (np.zeros((hours, width)) for _ in range(4))
    weights = np.zeros((len(at), width))
    ranked, wanted, blocked = (np.zeros(len(at), dtype=np.int64) for _ in range(3))
    held, unrecorded, start = np.zeros(width), 0, 0

    def charge(when: np.ndarray, change: np.ndarray, bp: np.ndarray | float) -> None:
        """Book each contract's `change` of weight in its row of `when`, at `FEE_BP` and a crossing cost of `bp`."""
        who = np.flatnonzero(change)
        size = np.abs(change[who])
        traded[when[who], who] += size
        fee[when[who], who] += size * FEE_BP / 1e4
        crossing[when[who], who] += size * np.broadcast_to(bp, width)[who] / 1e4

    for index, row in enumerate(at.tolist()):
        earning[start : row + 1] = held
        start = row + 1
        window = slice(row - QUIET_HOURS, row)
        quiet = np.isnan(panel.funding[window]).all(axis=0) & np.isnan(panel.cost[window]).all(axis=0)
        gone = panel.closed <= row
        leaving = np.where(gone | quiet, held, 0.0)
        charge(np.minimum(panel.closed, row), leaving, GONE_BP)
        held = held - leaving
        value = variable(panel.funding, row)
        listed = members[bisect_right(rows, row) - 1]
        able = listed & np.isfinite(value) & (panel.closed > row)
        target = _targets(value, able, held)
        differs = target != held
        free = panel.cost[row - 1] <= NO_TRADE_BP
        moves = differs & free
        bare = np.isnan(panel.cost10[row])
        bp = np.where(bare, UNRECORDED_BP, panel.cost10[row])
        charge(np.full(width, row), np.where(moves, target - held, 0.0), bp)
        held = np.where(moves, target, held)
        weights[index] = held
        ranked[index], wanted[index], blocked[index] = able.sum(), differs.sum(), (differs & ~free).sum()
        unrecorded += int((moves & bare).sum())
    earning[start:] = held
    last = hours - 1
    gone = panel.closed <= last
    charge(np.minimum(panel.closed, last), np.where(gone, held, 0.0), GONE_BP)
    bare = np.isnan(panel.cost10[last])
    bp = np.where(bare, UNRECORDED_BP, panel.cost10[last])
    charge(np.full(width, last), np.where(gone, 0.0, held), bp)
    unrecorded += int((bare & ~gone & (held != 0.0)).sum())
    earning[np.arange(hours)[:, None] >= panel.closed] = 0.0
    received = np.where(np.isnan(panel.funding), 0.0, -earning * panel.funding)
    missing = (earning != 0.0) & np.isnan(panel.funding)
    return Book(at, weights, ranked, wanted, blocked, unrecorded, earning, received, missing, traded, fee, crossing)


def paid(run: Book) -> np.ndarray:
    """Per UTC day, the funding the book paid: the sum over the contracts of what each paid in the day net of what it
    received in it, a contract that received the more counting nothing."""
    day = np.arange(len(run.received)) // 24
    net = np.add.reduceat(run.received, np.flatnonzero(np.diff(day, prepend=-1)), axis=0)
    return np.where(net < 0.0, -net, 0.0).sum(axis=1)


def _months(panel: Panel, hours: int) -> np.ndarray:
    """Per row of the first `hours`, the calendar month it starts in, in months since 1970-01."""
    return (np.datetime64(panel.hour0, "h") + np.arange(hours)).astype("datetime64[M]").astype(np.int64)


def book_counts(panel: Panel, run: Book) -> dict:
    """One book's counts. By calendar month, `2024-01`, with an hour after the first rebalance: `held_hours`, the
    contract-hours whose earning weight is not 0.0, and `missing_hours`, those of them without a rate; `missing_share` is
    all the second over all the first, 0.0 with none held. Over the rebalances: `rebalances_without_a_book`, those with
    fewer than `MIN_RANKED` ranked; `ranked_mean`; `held_mean`, the mean number of weights standing after one that are not
    0.0; `trades_wanted` and `trades_blocked`, the two sums. `trades_unrecorded` is the book's `unrecorded`."""
    month = _months(panel, len(run.earning))
    held, missing = (run.earning != 0.0).sum(axis=1), run.missing.sum(axis=1)
    after = np.unique(month[int(run.at[0]) + 1 :]).tolist()
    held_hours = {str(np.datetime64(each, "M")): int(held[month == each].sum()) for each in after}
    missing_hours = {str(np.datetime64(each, "M")): int(missing[month == each].sum()) for each in after}
    total = sum(held_hours.values())
    return {
        "held_hours": held_hours,
        "missing_hours": missing_hours,
        "missing_share": sum(missing_hours.values()) / total if total else 0.0,
        "rebalances_without_a_book": int((run.ranked < MIN_RANKED).sum()),
        "ranked_mean": float(run.ranked.mean()),
        "held_mean": float((run.weights != 0.0).sum(axis=1).mean()),
        "trades_wanted": int(run.wanted.sum()),
        "trades_blocked": int(run.blocked.sum()),
        "trades_unrecorded": run.unrecorded,
    }


def _periods(panel: Panel, first: int, hours: int) -> dict[str, np.ndarray]:
    """Per period, its hours: `whole`, then each calendar year with an hour from row `first` on, `2024`, then each half of
    those years, `2024H1`."""
    month = _months(panel, hours)
    year, half = 1970 + month // 12, 1 + (month % 12 >= 6)
    years = np.unique(year[first:]).tolist()
    out = {"whole": np.ones(hours, dtype=bool)}
    out |= {str(each): year == each for each in years}
    out |= {f"{each}H{part}": (year == each) & (half == part) for each in years for part in (1, 2)}
    return out


def _spearman(one: np.ndarray, other: np.ndarray) -> float:
    """Spearman's rank correlation of two readings of the same contracts, tied values at their mean rank; NaN where either
    reading is constant."""
    centred = []
    for values in (one, other):
        _, index, count = np.unique(values, return_inverse=True, return_counts=True)
        rank = (count.cumsum() - (count - 1) / 2.0)[index]
        centred.append(rank - rank.mean())
    scale = np.sqrt((centred[0] ** 2).sum() * (centred[1] ** 2).sum())
    return float((centred[0] * centred[1]).sum() / scale) if scale > 0.0 else np.nan


def _places(panel: Panel, rows: Sequence[int], members: np.ndarray, first: int) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """The day rows `first, first + 24, …` and, per place, a value per day, NaN without one. A day reads the ranking
    variable and the day's own, the mean of the 24 hours that end an hour before with `DAY_ENOUGH` of them known; a place
    of a lag is the rank correlation of a reading between day `d` and the day the lag later, over the contracts on the
    list of `d`'s month with a value on both days, `MIN_RANKED` of them or more."""
    days = np.arange(first, len(panel.funding), 24)
    listed = members[np.searchsorted(rows, days, side="right") - 1]
    readings = {
        "variable": np.array([variable(panel.funding, day) for day in days.tolist()]),
        "day": np.array([variable(panel.funding, day, 24, DAY_ENOUGH) for day in days.tolist()]),
    }
    out = {}
    for kind, values in readings.items():
        known = np.isfinite(values)
        for lag in PLACE_LAGS:
            kept = np.full(len(days), np.nan)
            for day in range(len(days) - lag):
                both = listed[day] & known[day] & known[day + lag]
                if both.sum() >= MIN_RANKED:
                    kept[day] = _spearman(values[day, both], values[day + lag, both])
            out[f"place_{kind}_{lag}d"] = kept
    return days, out


def _of_gross(amounts: np.ndarray, years: float) -> float:
    """`amounts` in % of gross a year, `years` the gross-years they fell in."""
    return 100.0 * float(amounts.sum()) / years


def figures(panel: Panel, rows: Sequence[int], members: np.ndarray, run: Book) -> dict[str, dict[str, float]]:
    """The figures of `run`, the book of `members` at the month starts `rows`, by period: `whole`, each calendar year and
    each half-year, a period without gross having no row and a figure without a value being left out of its row.

    Of a period's hours, in % of gross a year: `funding`, the funding received less paid, and its parts `funding_long` and
    `funding_short` by the sign of the earning weight; `funding_paid`, `paid` over its days; `fee` and `crossing`; `net`,
    `funding - fee - crossing`; `net_stressed`, the funding paid and the charges each `STRESS` times theirs. `turnover` is
    the weight traded over the gross-years. A `place_…` is the mean of that place over the period's days.

    `whole` has also `net_without_best`, `net` less the contract whose receipts less charges are largest, and
    `best_share`, that contract's part of the total; and, over the hours after the first rebalance, `gross_mean`, and
    `net_position_mean` and `net_position_largest`, the mean and the largest of the absolute sum of the earning weights."""
    hours, first = len(run.earning), int(run.at[0])
    if len(rows) == 0:
        raise Refusal("the book's figures have no list to read: no month start was given")
    if first < rows[0]:
        raise Refusal(f"the book's first rebalance, row {first}, is before the first list's month start, row {rows[0]}")
    gross = np.abs(run.earning).sum(axis=1)
    received, traded, fees, crossings = (each.sum(axis=1) for each in (run.received, run.traded, run.fee, run.crossing))
    long = np.where(run.earning > 0.0, run.received, 0.0).sum(axis=1)
    short = np.where(run.earning < 0.0, run.received, 0.0).sum(axis=1)
    daily = paid(run)
    days, places = _places(panel, rows, members, first)
    out = {}
    for name, within in _periods(panel, first, hours).items():
        years = float(gross[within].sum()) / 8760.0
        if years == 0.0:
            continue
        funding, fee, crossing = (_of_gross(each[within], years) for each in (received, fees, crossings))
        funding_paid = _of_gross(daily[within[::24]], years)
        out[name] = {
            "funding": funding,
            "funding_paid": funding_paid,
            "funding_long": _of_gross(long[within], years),
            "funding_short": _of_gross(short[within], years),
            "turnover": float(traded[within].sum()) / years,
            "fee": fee,
            "crossing": crossing,
            "net": funding - fee - crossing,
            "net_stressed": funding - (STRESS - 1.0) * funding_paid - STRESS * (fee + crossing),
        }
        for place, kept in places.items():
            mine = kept[within[days]]
            if np.isfinite(mine).any():
                out[name][place] = float(np.nanmean(mine))
    if "whole" in out:
        earned = (run.received - run.fee - run.crossing).sum(axis=0)
        best = int(np.argmax(earned))
        total = float(earned.sum())
        position = np.abs(run.earning[first + 1 :].sum(axis=1))
        out["whole"]["net_without_best"] = 100.0 * (total - float(earned[best])) / (float(gross.sum()) / 8760.0)
        if total != 0.0:
            out["whole"]["best_share"] = float(earned[best]) / total
        out["whole"]["gross_mean"] = float(gross[first + 1 :].mean())
        out["whole"]["net_position_mean"] = float(position.mean())
        out["whole"]["net_position_largest"] = float(position.max())
    return out


def _gains(rows: Mapping, period: str) -> bool:
    """Whether `rows`, a book's figures, have a row for `period` whose `net` is above 0."""
    return period in rows and rows[period]["net"] > 0.0


def lines(whole_list: Mapping, cheapest: Mapping) -> dict[str, int]:
    """The line a measured read stands on, 1 under its key and 0 under the other two, from the two books' figures.
    `line_no_try`: the whole list's `net` over the whole calendar is under `NO_TRY`, or its `net` of a year of
    `WHOLE_YEARS` that has a row is below 0. Else `line_ahead`: over the whole calendar the whole list's `net` is `AHEAD`
    or more and its `net_stressed` and `net_without_best` each `NO_TRY` or more, every half-year of `WHOLE_HALVES` has a
    row whose `net` is above 0, and so has the cheapest book over the whole calendar. Else `line_between`."""
    whole = whole_list["whole"]
    no_try = whole["net"] < NO_TRY or any(whole_list[year]["net"] < 0.0 for year in WHOLE_YEARS if year in whole_list)
    ahead = (
        whole["net"] >= AHEAD
        and whole["net_stressed"] >= NO_TRY
        and whole["net_without_best"] >= NO_TRY
        and all(_gains(whole_list, half) for half in WHOLE_HALVES)
        and _gains(cheapest, "whole")
    )
    line = "line_no_try" if no_try else "line_ahead" if ahead else "line_between"
    return {key: int(key == line) for key in ("line_no_try", "line_between", "line_ahead")}


def _not_measured(counts: dict) -> dict:
    """The result of a read a coverage line ended: `counts`, and no figure of either book."""
    return {
        "line_not_measured": 1,
        "line_no_try": 0,
        "line_between": 0,
        "line_ahead": 0,
        "counts": counts,
        "whole_list": {},
        "cheapest": {},
    }


def _leaves(value, path: str = ""):
    """`value`, a reading or the part of one under the key path `path`, each numpy integer or floating leaf the builtin of
    its value; refused where a key is no `str`, or a leaf is then no `int` or `float` — a `bool` is neither — or is not
    finite."""
    if type(value) is dict:
        for key in value:
            if type(key) is not str:
                at = f"{path}.{key!r}" if path else repr(key)
                raise Refusal(f"the reading's key {at} is of type {type(key).__name__}, and a reading's key is a str")
        return {key: _leaves(each, f"{path}.{key}" if path else key) for key, each in value.items()}
    plain = value.item() if isinstance(value, (np.integer, np.floating)) else value
    if type(plain) not in (int, float):
        raise Refusal(f"the reading's leaf {path} is of type {type(plain).__name__}, and a reading holds an int or a float")
    if not math.isfinite(plain):
        raise Refusal(f"the reading's leaf {path} is not finite: {plain!r}")
    return plain


def read(panel: Panel) -> dict:
    """The reading of `panel`, its keys `KEYS`: the four line keys, one of them 1; `counts`, the coverage counts and under
    `whole_list` and `cheapest` each book's; and `whole_list` and `cheapest`, each book's figures by period. Every leaf is
    a finite builtin `int` or `float`: `_leaves` walks whatever `_reading` returns.

    A panel without a month start is refused, and one whose list of a month from `LIST_FROM` on holds fewer than
    `MIN_LIST`. The read is not measured, `line_not_measured` 1 and both books' figures `{}`, where the worst unfunded
    share of a month is above `MOST_UNFUNDED` or the worst unranked share of a rebalance above `MOST_UNRANKED`, no book
    built and none in `counts`; and where the whole list's book is missing a rate in more than `MOST_MISSING` of its held
    hours. A panel without a rebalance is refused, and a whole list's book that held nothing in any hour."""
    return _leaves(_reading(panel))


def _reading(panel: Panel) -> dict:
    """`read`'s result before its leaves are walked."""
    drawn = lists(panel)
    if not drawn.rows:
        raise Refusal(f"the panel holds no month start with {WINDOW_HOURS} hours behind it, so no list to read")
    for month, length in zip(month_names(panel, drawn.rows), drawn.whole.sum(axis=1).tolist(), strict=True):
        if np.datetime64(month) >= LIST_FROM and length < MIN_LIST:
            raise Refusal(f"the list of {month} holds {length} contracts, and a month from {LIST_FROM} on needs {MIN_LIST}")
    counts = coverage(panel, drawn)
    if counts["rebalances"] == 0:
        raise Refusal(f"the panel holds no rebalance: its first month start, row {drawn.rows[0]}, is its last row")
    if counts["unfunded_worst_share"] > MOST_UNFUNDED or counts["unranked_worst_share"] > MOST_UNRANKED:
        return _not_measured(counts)
    whole_book = book(panel, drawn.rows, drawn.whole)
    cheapest_book = book(panel, drawn.rows, drawn.cheapest)
    books = {"whole_list": book_counts(panel, whole_book), "cheapest": book_counts(panel, cheapest_book)}
    if books["whole_list"]["missing_share"] > MOST_MISSING:
        return _not_measured(counts | books)
    if not whole_book.earning.any():
        raise Refusal("the whole list's book held no contract in any hour, so the read has no figure")
    whole_list = figures(panel, drawn.rows, drawn.whole, whole_book)
    cheapest = figures(panel, drawn.rows, drawn.cheapest, cheapest_book)
    return {
        "line_not_measured": 0,
        **lines(whole_list, cheapest),
        "counts": counts | books,
        "whole_list": whole_list,
        "cheapest": cheapest,
    }


def word(metrics: Mapping) -> str:
    """The word of the line a reading's `metrics` stand on; refused unless each of the four line keys holds the `int` 0 or
    1 and exactly one of them 1."""
    faults = [
        f"{metrics[key]!r} under {key}" if key in metrics else f"no {key}"
        for key in WORDS
        if key not in metrics or type(metrics[key]) is not int or metrics[key] not in (0, 1)
    ]
    if faults:
        raise Refusal(f"a reading holds the int 0 or 1 under each of its four line keys, and this one has {'; '.join(faults)}")
    held = [key for key in WORDS if metrics[key] == 1]
    if len(held) != 1:
        found = f"{len(held)} of its four line keys: {', '.join(held)}" if held else "none of its four line keys"
        raise Refusal(f"a reading stands on one line, and this one holds 1 under {found}")
    return WORDS[held[0]]
