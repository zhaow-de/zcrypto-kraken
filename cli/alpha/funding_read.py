"""The funding read of the perpetuals (docs/specs/00186-funding-read-design.md D3, D4, D5, D7): each month's list and its
cut, the ranking variable, the weekly rebalance rows and the coverage counts, over a `perp_list.Panel`'s arrays alone."""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Sequence
from typing import NamedTuple

import numpy as np

from cli.alpha.perp_list import PEGGED, WINDOW_HOURS, Panel, conditions, month_rows

RANK_HOURS, RANK_ENOUGH, LAG = 720, 648, 1  # the 720 hours that end one hour before the rebalance, 648 of them known
STEP, MIN_RANKED, CHEAPEST = 168, 10, 25
MIN_LIST, LIST_FROM = 25, np.datetime64("2024-01")
MOST_UNFUNDED, MOST_UNRANKED, MOST_MISSING = 0.10, 0.10, 0.03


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
