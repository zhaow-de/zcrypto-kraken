from __future__ import annotations

from collections.abc import Callable
from functools import partial
from string import ascii_uppercase
from typing import NamedTuple

import numpy as np
import pytest

from cli.alpha import funding_read as fr
from cli.alpha.perp_list import NEVER, Panel, Refusal
from cli.registry.record import validate_metrics
from tests.funding_read_fixtures import (
    BY_HAND_HOUR0,
    REAL_HOUR0,
    REAL_HOURS,
    TEN_RATES,
    TWELVE_RATES,
    drawn,
    names,
    planted,
    price_free,
    rated,
    scattered,
)

_ROW = 744  # 2024-01-01T00:00Z, the one month start of a 1,200-hour panel from `BY_HAND_HOUR0`
_JUNE = 5880  # 2024-06-01T00:00Z on the real calendar's shape
_MONTHS = [
    "2023-11",
    "2023-12",
    *(f"{year}-{month:02d}" for year in (2024, 2025) for month in range(1, 13)),
    "2026-01",
    "2026-02",
    "2026-03",
]
_COUNT_KEYS = ["lists", "cut", "eligible", "unfunded", "unfunded_worst_share", "unranked", "unranked_worst_share", "rebalances"]


def _flat(hours: int, cost: float = 4.0, count: int = 30) -> tuple[np.ndarray, np.ndarray]:
    """`(funding, cost)` of `hours` rows by `count` contracts: a funding rate of 1e-5 and `cost` in every hour."""
    return np.full((hours, count), 1e-5), np.full((hours, count), cost)


def _panel(funding: np.ndarray, cost: np.ndarray, *, hour0: int = BY_HAND_HOUR0, **more) -> Panel:
    """The price-free panel of `funding` and `cost`, the 10,000 USD cost 20.0 everywhere: a cut read from it is the first 25
    names whatever `cost` holds."""
    return price_free(funding, cost, np.full(cost.shape, 20.0), hour0=hour0, **more)


def _but(*off: int, count: int = 30) -> list[bool]:
    return [index not in off for index in range(count)]


def _month(panel: Panel) -> tuple[list[bool], int, int]:
    """The one month of a by-hand panel: its list, and how many are eligible and how many of those unfunded."""
    drawn = fr.lists(panel)
    assert drawn.rows == (_ROW,)
    return drawn.whole[0].tolist(), int(drawn.eligible[0]), int(drawn.unfunded[0])


def _tied() -> tuple[np.ndarray, np.ndarray]:
    """30 contracts, each of the first 24 dearer than the one before and the last six tied above them all."""
    funding, cost = _flat(1200)
    cost[:, :24] = 4.0 + 0.1 * np.arange(24)
    cost[:, 24:] = 9.0
    return funding, cost


def test_a_contract_is_listed_on_three_lines_and_no_volume():
    panel = _panel(*_flat(1200))
    assert not panel.usd.any()
    assert _month(panel) == (_but(), 30, 0)

    opened = panel.opened.copy()
    opened[3] = _ROW - 2159
    assert _month(panel._replace(opened=opened)) == (_but(3), 29, 0)

    closed = panel.closed.copy()
    closed[5] = _ROW
    assert _month(panel._replace(closed=closed)) == (_but(5), 29, 0)
    closed[5] = _ROW + 24
    assert _month(panel._replace(closed=closed)) == (_but(), 30, 0)

    funding, cost = _flat(1200)
    cost[_ROW - 720 : _ROW - 359, 11] = np.nan
    assert _month(_panel(funding, cost)) == (_but(11), 29, 0)
    cost[_ROW - 360, 11] = 4.0
    assert _month(_panel(funding, cost)) == (_but(), 30, 0)

    funding, cost = _flat(1200)
    cost[:, 13] = 15.0
    assert _month(_panel(funding, cost)) == (_but(13), 29, 0)

    funding, cost = _flat(1200)
    funding[_ROW - 720 : _ROW - 647, 17] = np.nan
    assert _month(_panel(funding, cost)) == (_but(17), 30, 1)
    funding[_ROW - 648, 17] = 1e-5
    assert _month(_panel(funding, cost)) == (_but(), 30, 0)

    for pegged in ("PF_USDCUSD", "PF_XAUTUSD"):
        renamed = (*names(30)[:29], pegged)
        assert _month(_panel(*_flat(1200), contracts=renamed)) == (_but(29), 29, 0), pegged


def test_the_cut_is_the_25_cheapest_with_ties_by_name():
    funding, cost = _tied()
    drawn = fr.lists(_panel(funding, cost))
    assert drawn.whole[0].all()
    assert drawn.cheapest[0].tolist() == _but(25, 26, 27, 28, 29)
    assert (drawn.eligible.tolist(), drawn.unfunded.tolist()) == ([30], [0])

    # 361 hours at 1.0 and 359 at 30.0: a median of 1.0 under a mean near 15.46.
    cost[24:385, 29] = 1.0
    cost[385:744, 29] = 30.0
    drawn = fr.lists(_panel(funding, cost))
    assert drawn.whole[0].all()
    assert drawn.cheapest[0].tolist() == _but(24, 25, 26, 27, 28)

    funding, cost = _tied()
    funding[_ROW - 720 : _ROW - 647, :3] = np.nan
    drawn = fr.lists(_panel(funding, cost))
    assert drawn.whole[0].tolist() == _but(0, 1, 2)
    assert drawn.cheapest[0].tolist() == _but(0, 1, 2, 28, 29)
    assert (drawn.eligible.tolist(), drawn.unfunded.tolist()) == ([30], [3])

    for short in (5, 6):
        funding, cost = _tied()
        funding[_ROW - 720 : _ROW - 647, :short] = np.nan
        drawn = fr.lists(_panel(funding, cost))
        assert drawn.whole[0].tolist() == _but(*range(short)), short
        assert drawn.cheapest[0].tolist() == _but(*range(short)), short

    drawn = fr.lists(_panel(*_flat(1200, count=25)))
    assert drawn.whole[0].all() and drawn.cheapest[0].all()


def test_the_cuts_tie_goes_to_the_earlier_name_where_the_columns_are_out_of_name_order():
    # Every median is 4.0 and column 29 holds the first name: the 25 first names are columns 29 down to 5.
    drawn = fr.lists(_panel(*_flat(1200), contracts=names(30)[::-1]))
    assert drawn.whole[0].all()
    assert drawn.cheapest[0].tolist() == _but(0, 1, 2, 3, 4)


def test_the_list_reads_nothing_from_its_month_start_on():
    funding, cost = _flat(1200, cost=8.0)
    funding[100:172, 0] = np.nan  # 72 of the 720 hours unknown
    cost[100:460, 1] = np.nan  # 360 of them unrecorded
    cost[24:384, 2] = 4.0  # 360 at 4.0 and 360 at 10.5: a median of 7.25, the cheapest
    cost[384:, 2] = 10.5
    drawn = fr.lists(_panel(funding, cost))
    assert drawn.whole[0].all()
    assert drawn.cheapest[0].tolist() == _but(25, 26, 27, 28, 29)

    funding[_ROW:, 0] = np.nan
    cost[_ROW:, 1] = np.nan
    drawn = fr.lists(_panel(funding, cost))
    assert drawn.whole[0].all()
    assert drawn.cheapest[0].tolist() == _but(25, 26, 27, 28, 29)


def test_each_months_cut_reads_its_own_720_hours():
    funding, cost = _flat(REAL_HOURS)
    cost[:_JUNE, :5] = 9.0
    cost[_JUNE:, 25:] = 9.0
    panel = _panel(funding, cost, hour0=REAL_HOUR0)
    drawn = fr.lists(panel)
    months = fr.month_names(panel, drawn.rows)
    assert months == _MONTHS
    assert drawn.whole.shape == (29, 30) and drawn.whole.all()
    for month, cut in zip(months, drawn.cheapest.tolist(), strict=True):
        assert cut == (_but(0, 1, 2, 3, 4) if month <= "2024-06" else _but(25, 26, 27, 28, 29)), month
    assert sum(month <= "2024-06" for month in months) == 8


def test_the_variable_is_the_mean_of_the_720_hours_that_end_an_hour_before():
    funding = np.repeat(np.arange(1200.0)[:, None], 4, axis=1)
    funding[79:151, 1] = np.nan  # 72 of rows 79 to 798
    funding[79:152, 2] = np.nan  # 73 of them
    funding[799:, 3] = 1e9
    out = fr.variable(funding, 800)
    assert out[0] == 438.5
    assert out[1] == 474.5  # the mean of rows 151 to 798
    assert np.isnan(out[2])
    assert out[3] == 438.5
    assert fr.variable(funding, 800, 24, 20)[0] == 786.5  # the mean of rows 775 to 798


def test_the_rebalances_start_an_hour_after_the_first_list_and_step_a_week():
    panel = _panel(*_flat(REAL_HOURS), hour0=REAL_HOUR0)
    rows = fr.lists(panel).rows
    assert type(rows) is tuple and len(rows) == 29 and rows[0] == 768
    assert fr.rebalance_rows(panel).tolist() == (769 + 168 * np.arange(126)).tolist()
    assert fr.month_names(panel, rows) == _MONTHS

    monthless = _panel(*_flat(700))
    assert fr.lists(monthless).rows == ()
    assert fr.rebalance_rows(monthless).tolist() == []


def _counts(panel: Panel) -> dict:
    """The coverage counts of `panel`, every leaf a builtin and a month's entry under each per-month key."""
    counts = fr.coverage(panel, fr.lists(panel))
    assert list(counts) == _COUNT_KEYS
    for key in ("lists", "cut", "eligible", "unfunded", "unranked"):
        assert list(counts[key]) == _MONTHS, key
        assert {type(value) for value in counts[key].values()} == {int}, key
    assert type(counts["unfunded_worst_share"]) is float and type(counts["unranked_worst_share"]) is float
    assert type(counts["rebalances"]) is int
    return counts


def _by_month(default: int, **other: int) -> dict[str, int]:
    """`default` in every month but those `other` gives, `june=4` for 2024-06."""
    named = {{"november": "2023-11", "december": "2023-12", "june": "2024-06"}[month]: value for month, value in other.items()}
    return {month: named.get(month, default) for month in _MONTHS}


def test_the_month_line_counts_each_month_on_its_own():
    funding, cost = _flat(REAL_HOURS)
    funding[_JUNE - 100 : _JUNE, 10:14] = np.nan
    counts = _counts(_panel(funding, cost, hour0=REAL_HOUR0))
    assert counts["unfunded"] == _by_month(0, june=4)
    assert counts["eligible"] == _by_month(30)
    assert counts["lists"] == _by_month(30, june=26)
    assert counts["cut"] == _by_month(25)
    assert counts["unranked"] == _by_month(0)
    assert counts["unfunded_worst_share"] == 4 / 30
    assert counts["unranked_worst_share"] == 0.0
    assert counts["rebalances"] == 126
    assert sum(counts["unfunded"].values()) / sum(counts["eligible"].values()) == 4 / 870  # what pooling the months gives

    young = _counts(_panel(funding, cost, hour0=REAL_HOUR0, opened=np.zeros(30, dtype=np.int64)))
    assert young["eligible"] == _by_month(30, november=0, december=0)
    assert young["lists"] == _by_month(30, november=0, december=0, june=26)
    assert young["unfunded"] == _by_month(0, june=4)
    assert young["unranked"] == _by_month(0)
    assert young["unfunded_worst_share"] == 4 / 30
    assert young["unranked_worst_share"] == 0.0

    unopened = _counts(_panel(funding, cost, hour0=REAL_HOUR0, opened=np.full(30, REAL_HOURS - 1, dtype=np.int64)))
    assert unopened["eligible"] == _by_month(0)
    assert unopened["lists"] == _by_month(0)
    assert unopened["unranked"] == _by_month(0)
    assert unopened["unfunded_worst_share"] == 0.0
    assert unopened["unranked_worst_share"] == 0.0
    assert unopened["rebalances"] == 126

    funding, cost = _flat(REAL_HOURS)
    funding[_JUNE - 100 : _JUNE, 10:13] = np.nan
    three = _counts(_panel(funding, cost, hour0=REAL_HOUR0))
    assert three["unfunded"] == _by_month(0, june=3)
    assert three["unfunded_worst_share"] == 0.1


def test_the_rebalance_line_counts_members_without_the_variable():
    funding, cost = _flat(REAL_HOURS)
    funding[_JUNE - 50 : _JUNE + 50, 10:14] = np.nan
    counts = _counts(_panel(funding, cost, hour0=REAL_HOUR0))
    assert counts["unfunded"] == _by_month(0)
    assert counts["lists"] == _by_month(30)
    assert counts["unranked"] == _by_month(0, june=4)
    assert counts["unranked_worst_share"] == 4 / 30

    # Contract 29 closes a row before 2024-06's second rebalance, at 6145, and has no rate from then on: the rebalances at
    # 6313 and 6481 find it without the variable, a fifth beside the four, and it is no member of either.
    closed = np.full(30, NEVER, dtype=np.int64)
    closed[29] = 6144
    funding[6144:, 29] = np.nan
    counts = _counts(_panel(funding, cost, hour0=REAL_HOUR0, closed=closed))
    assert fr.rebalance_rows(_panel(funding, cost, hour0=REAL_HOUR0))[31:35].tolist() == [5977, 6145, 6313, 6481]
    assert counts["unfunded"] == _by_month(0)
    assert counts["lists"] == {month: 30 if month <= "2024-06" else 29 for month in _MONTHS}
    assert counts["unranked"] == _by_month(0, june=4)
    assert counts["unranked_worst_share"] == 4 / 29


A, B, C, D, E, F, G, H, I, J, K, L, M, N = range(14)  # a by-hand book's contracts, in name order
_NOVEMBER, _MAY = 480_672, 476_256  # 2024-11-01T00:00Z and 2024-05-01T00:00Z
_ROW_KEYS = ["funding", "funding_paid", "funding_long", "funding_short", "turnover", "fee", "crossing", "net", "net_stressed"]
_PLACE_KEYS = [f"place_{kind}_{lag}d" for kind in ("variable", "day") for lag in (1, 7, 30)]
_WHOLE_KEYS = ["net_without_best", "best_share", "gross_mean", "net_position_mean", "net_position_largest"]
_BOOK_KEYS = [
    "held_hours",
    "missing_hours",
    "missing_share",
    "rebalances_without_a_book",
    "ranked_mean",
    "held_mean",
    "trades_wanted",
    "trades_blocked",
    "trades_unrecorded",
]


class _Case(NamedTuple):
    panel: Panel
    rows: tuple[int, ...]
    members: np.ndarray
    run: fr.Book


def _case(
    funding: np.ndarray,
    cost: np.ndarray,
    cost10: np.ndarray,
    *,
    rows: tuple[int, ...] = (_ROW,),
    members: np.ndarray | None = None,
    hour0: int = BY_HAND_HOUR0,
    closed: dict[int, int] | None = None,
) -> _Case:
    """The book of a price-free panel, with what `fr.figures` takes before it: every contract a member at each of `rows`
    unless `members` says otherwise, and none closed but those of `closed`, a row by contract."""
    width = funding.shape[1]
    closing = np.full(width, NEVER, dtype=np.int64)
    for contract, row in (closed or {}).items():
        closing[contract] = row
    panel = price_free(funding, cost, cost10, hour0=hour0, closed=closing)
    members = np.ones((len(rows), width), dtype=bool) if members is None else members
    return _Case(panel, rows, members, fr.book(panel, rows, members))


def _named(count: int, **amount: float) -> list[float]:
    """An amount per contract of `count`, by letter, 0.0 for one not named."""
    assert set(amount) <= set(ascii_uppercase[:count])
    return [amount.get(letter, 0.0) for letter in ascii_uppercase[:count]]


def _near(actual, expected, within: float = 1e-15) -> None:
    np.testing.assert_allclose(actual, expected, rtol=0.0, atol=within)


def _figures_are(row: dict[str, float], expected: dict[str, float]) -> None:
    for key, value in expected.items():
        _near(row[key], value, 1e-9)


def _booked(run: fr.Book, row: int) -> list[float]:
    """What row `row` holds over all contracts: the weight traded, the fee and the crossing cost."""
    return [run.traded[row].sum(), run.fee[row].sum(), run.crossing[row].sum()]


def _traded_rows(run: fr.Book, expected: dict[int, float]) -> None:
    """The rows with a trade are `expected`'s, each with its weight traded."""
    assert np.flatnonzero(run.traded.any(axis=1)).tolist() == list(expected)
    _near(run.traded.sum(axis=1)[list(expected)], list(expected.values()))


def _counts_of(run: fr.Book) -> tuple[list[int], list[int], list[int], int]:
    return run.ranked.tolist(), run.wanted.tolist(), run.blocked.tolist(), run.unrecorded


_STILL = _named(10, A=0.25, B=0.25, I=-0.25, J=-0.25)
_TWELVE = _named(12, A=0.25, B=0.25, K=-0.25, L=-0.25)


def test_a_still_book_by_hand():
    case = _case(*rated(TEN_RATES))
    run = case.run
    assert run.at.tolist() == [745, 913, 1081]
    _near(run.weights, [_STILL] * 3)
    assert _counts_of(run) == ([10, 10, 10], [4, 0, 0], [0, 0, 0], 0)
    _near(run.received.sum(), 0.002043)
    _near(run.received[run.earning > 0.0].sum(), 0.0010215)
    _near(run.received[run.earning < 0.0].sum(), 0.0010215)
    _traded_rows(run, {745: 1.0, 1199: 1.0})
    _near(run.fee.sum(), 0.001)
    _near(run.crossing.sum(), 0.0016)
    assert not run.earning[:746].any()
    _near(np.abs(run.earning[746:]).sum(axis=1), 1.0)
    assert not run.missing.any()
    assert fr.paid(run).shape == (50,) and fr.paid(run).sum() == 0.0

    out = fr.figures(*case)
    assert list(out) == ["whole", "2024", "2024H1"]
    places = [key for key in _PLACE_KEYS if not key.endswith("_30d")]  # 19 days of 01:00 from row 745: no pair 30 apart
    assert list(out["whole"]) == _ROW_KEYS + places + _WHOLE_KEYS
    assert {type(value) for row in out.values() for value in row.values()} == {float}
    _figures_are(
        out["whole"],
        {
            "funding": 3.942,
            "funding_paid": 0.0,
            "funding_long": 1.971,
            "funding_short": 1.971,
            "fee": 1.9295154185022028,
            "crossing": 3.087224669603524,
            "net": -1.0747400881057265,
            "net_stressed": -3.58311013215859,
            "turnover": 38.590308370044056,
            "gross_mean": 1.0,
            "net_position_mean": 0.0,
            "net_position_largest": 0.0,
            # Each of the four held ends down, so the largest receipts less charges are the 0.0 of a contract never held.
            "net_without_best": -1.0747400881057265,
            "best_share": 0.0,
            **dict.fromkeys(places, 1.0),
        },
    )
    for period in ("2024", "2024H1"):
        assert list(out[period]) == _ROW_KEYS + places
        _figures_are(out[period], {key: out["whole"][key] for key in out[period]})


def _moving() -> _Case:
    """Twelve contracts on the still case's shape. From row 745 D's rate is -100e-6 and L's -50e-6; J's cost is 50.0 in row
    912; D has no 10,000 USD cost in row 913; A has no rate and no cost from row 913 on; B closes at row 1008, its rate
    standing after it."""
    funding, cost, cost10 = rated(TWELVE_RATES)
    funding[745:, D] = -100e-6
    funding[745:, L] = -50e-6
    cost[912, J] = 50.0
    cost10[913, D] = np.nan
    funding[913:, A] = np.nan
    cost[913:, A] = np.nan
    return _case(funding, cost, cost10, closed={B: 1008})


def test_a_moving_book_by_hand():
    case = _moving()
    panel, run = case.panel, case.run
    assert run.at.tolist() == [745, 913, 1081]
    # At 913 A and B stay inside the band, at places 3 and 4 of the four lowest; L leaves the short side for the long;
    # J's trade is blocked.
    _near(
        run.weights,
        [
            _TWELVE,
            _named(12, A=0.125, B=0.125, D=0.125, L=0.125, K=-0.25),
            _named(12, D=0.25, L=0.25, J=-0.25, K=-0.25),
        ],
    )
    assert _counts_of(run) == ([12, 12, 10], [4, 5, 3], [0, 1, 0], 1)

    _traded_rows(run, {745: 1.0, 913: 0.75, 1008: 0.125, 1081: 0.625, 1199: 1.0})
    _near(_booked(run, 913), [0.75, 0.000375, 0.001])
    _near(run.crossing[913, D], 0.0005)  # at 40 bp
    _near(_booked(run, 1008), [0.125, 6.25e-05, 0.0005])
    assert np.flatnonzero(run.traded[1008]).tolist() == [B]
    _near(_booked(run, 1081), [0.625, 0.0003125, 0.0009])
    _near(run.crossing[1081, A], 0.0005)
    _near(_booked(run, 1199), [1.0, 0.0005, 0.0008])

    _near(run.received.sum(), 0.00667975)
    _near(run.fee.sum(), 0.00175)
    _near(run.crossing.sum(), 0.004)
    _near(run.traded.sum(), 3.5)
    _near(np.abs(run.earning).sum(), 402.75)
    assert (int(run.missing.sum()), int((run.earning != 0.0).sum()), int(run.missing[:, A].sum())) == (169, 1910, 169)
    assert np.isfinite(panel.funding[1008:, B]).all()
    assert not run.received[1008:, B].any() and run.received[1007, B] > 0.0
    assert not run.received[913:, A].any() and run.received[912, A] > 0.0

    # L pays 0.0000125 an hour as a short from row 746 to row 913. On the UTC day of rows 912 to 935 it receives more as
    # a long than it paid, so that day's two paying hours count nothing.
    _near(fr.paid(run).sum(), 0.002075)
    _near(-run.received[run.received < 0.0].sum(), 0.0021)
    _near(
        (run.received - run.fee - run.crossing).sum(axis=0) * 1e6,
        _named(12, A=-799.5, B=-781.25, D=4000.0, J=-532.0, K=-82.5, L=-875.0),
        1e-9,
    )

    out = fr.figures(*case)
    assert list(out) == ["whole", "2024", "2024H1"]
    _figures_are(
        out["whole"],
        {
            "funding": 14.528767225325888,
            "funding_paid": 4.513221601489757,
            "funding_long": 17.60537057728119,
            "funding_short": -3.0766033519553075,
            "fee": 3.8063314711359406,
            "crossing": 8.700186219739292,
            "net": 2.0222495344506553,
            "net_stressed": -6.487620111731842,
            "turnover": 76.1266294227188,
            "net_without_best": -6.677936685288633,
            "best_share": 4.302231782737313,
            "gross_mean": 0.887114537444934,
            "net_position_mean": 0.07213656387665199,
            "net_position_largest": 0.25,
        },
    )

    counts = fr.book_counts(panel, run)
    assert list(counts) == _BOOK_KEYS
    assert counts["held_hours"] == {"2024-01": 1910} and counts["missing_hours"] == {"2024-01": 169}
    _near(counts["missing_share"], 169 / 1910)
    assert counts["rebalances_without_a_book"] == 0
    _near(counts["ranked_mean"], 34 / 3)
    _near(counts["held_mean"], 13 / 3)  # the 4, 5 and 4 weights standing after the three rebalances
    assert (counts["trades_wanted"], counts["trades_blocked"], counts["trades_unrecorded"]) == (12, 1, 1)
    assert [type(counts[key]) for key in _BOOK_KEYS[2:]] == [float, int, float, float, int, int, int]
    assert {type(value) for key in _BOOK_KEYS[:2] for value in counts[key].values()} == {int}


def test_a_contract_closing_in_the_last_hour_pays_the_gone_charge_once():
    run = _case(*rated(TEN_RATES), closed={A: 1199}).run
    assert np.flatnonzero(run.traded[:, A]).tolist() == [745, 1199]
    _near([run.traded[1199, A], run.fee[1199, A], run.crossing[1199, A]], [0.25, 0.000125, 0.001])  # at 45 bp
    assert run.earning[1198, A] == 0.25 and run.earning[1199, A] == 0.0
    _near(_booked(run, 1199), [1.0, 0.0005, 0.0016])
    assert run.unrecorded == 0


def test_fewer_than_ten_ranked_is_a_flat_target():
    case = _case(*rated(TEN_RATES[:9]))
    assert case.run.weights.shape == (3, 9) and not case.run.weights.any()
    assert _counts_of(case.run) == ([9, 9, 9], [0, 0, 0], [0, 0, 0], 0)
    assert fr.figures(*case) == {}
    counts = fr.book_counts(case.panel, case.run)
    assert counts["held_hours"] == {"2024-01": 0} and counts["missing_hours"] == {"2024-01": 0}
    assert (counts["missing_share"], counts["rebalances_without_a_book"], counts["held_mean"]) == (0.0, 3, 0.0)


def test_a_period_the_book_sits_out_has_no_row():
    members = np.ones((3, 12), dtype=bool)
    members[0] = False
    case = _case(*rated(TWELVE_RATES, 2400), rows=(720, 1464, 2208), members=members, hour0=_NOVEMBER)
    run = case.run
    assert run.at.tolist() == (721 + 168 * np.arange(10)).tolist()
    assert run.ranked.tolist() == [0] * 5 + [12] * 5
    assert np.flatnonzero(run.traded.any(axis=1))[0] == 1561
    assert np.flatnonzero(run.earning.any(axis=1))[0] == 1562
    assert list(fr.figures(*case)) == ["whole", "2025", "2025H1"]


def _every_second_day(hours: int) -> np.ndarray:
    return (np.arange(hours) // 24) % 2 == 1


def test_a_place_is_kept_or_lost():
    funding, cost, cost10 = rated(TWELVE_RATES, 2400)
    whole = fr.figures(*_case(funding, cost, cost10))["whole"]
    _figures_are(whole, dict.fromkeys(_PLACE_KEYS, 1.0))

    odd = _every_second_day(2400)
    funding[odd] = funding[odd, ::-1]
    whole = fr.figures(*_case(funding, cost, cost10))["whole"]
    _figures_are(whole, {"place_day_1d": -1.0, "place_day_7d": -1.0, "place_day_30d": 1.0})


def _read_on(day: int) -> slice:
    """The 24 rows the day's own reading takes on day `day` of a by-hand book's 19, counted from 0: a whole UTC day."""
    return slice(720 + 24 * day, 744 + 24 * day)


def test_a_days_reading_needs_twenty_of_its_24_hours():
    funding, cost, cost10 = rated(TWELVE_RATES)
    funding[_read_on(10), A] = 100e-6  # the highest of the twelve, where A's rate is the lowest on every other day
    funding[960:965, A] = np.nan
    assert int(np.isfinite(funding[_read_on(10), A]).sum()) == 19
    # A has no reading on day 10 and the other eleven stand as on every day: each pair of days reads 1.0.
    whole = fr.figures(*_case(funding, cost, cost10))["whole"]
    _figures_are(whole, {"place_day_1d": 1.0, "place_day_7d": 1.0})

    funding[964, A] = 100e-6
    assert int(np.isfinite(funding[_read_on(10), A]).sum()) == 20
    # A is last of twelve on day 10 and first on every other, each of the other eleven a place lower there: the squared
    # differences of rank sum to 11 * 11 + 11 = 132, and Spearman's is 1 - 6 * 132 / (12 * 143) = 7 / 13 in the two pairs
    # that hold day 10, of the 18 a day apart and of the 12 a week apart.
    whole = fr.figures(*_case(funding, cost, cost10))["whole"]
    _figures_are(whole, {"place_day_1d": (16 + 2 * 7 / 13) / 18, "place_day_7d": (10 + 2 * 7 / 13) / 12})


def test_tied_values_of_a_place_take_their_mean_rank():
    funding, cost, cost10 = rated(TWELVE_RATES)
    odd = _every_second_day(1200)
    funding[odd, B] = funding[odd, C]
    # Each pair of days a day or a week apart sets twelve distinct readings, ranks 1 to 12, against a day on which B and C
    # share rank 2.5. About the mean rank of 6.5 the first day's squares sum to 143; the second has -4 and -4 where the
    # first has -4.5 and -3.5, so its squares sum to 143 - 32.5 + 32 and its products with the first to the same 142.5.
    whole = fr.figures(*_case(funding, cost, cost10))["whole"]
    _figures_are(whole, dict.fromkeys(("place_day_1d", "place_day_7d"), 142.5 / (143 * 142.5) ** 0.5))


def test_a_pair_of_days_needs_ten_contracts_with_a_reading_on_both():
    funding, cost, cost10 = rated(TEN_RATES)
    funding[_read_on(10)] = funding[_read_on(10), ::-1]
    # Ten contracts in the opposite order on day 10: -1.0 in the two pairs of days that hold it, 1.0 in every other.
    whole = fr.figures(*_case(funding, cost, cost10))["whole"]
    _figures_are(whole, {"place_day_1d": (16 - 2) / 18, "place_day_7d": (10 - 2) / 12})

    funding[_read_on(10), A] = np.nan
    # Nine have a reading on day 10, in the opposite order still: its pairs have no value and every other reads 1.0.
    whole = fr.figures(*_case(funding, cost, cost10))["whole"]
    _figures_are(whole, {"place_day_1d": 1.0, "place_day_7d": 1.0})


def test_fourteen_ranked_hold_three_a_side_inside_a_band_of_six():
    funding, cost, cost10 = rated((-7, -6, -5, -4, -3, -2, -1, 1, 2, 3, 4, 5, 6, 7))
    funding[745:912, [A, B, M, L]] = np.array([20.0, 19.0, -19.0, -15.0]) * 1e-6
    for at in (913, 1081):
        assert np.argsort(fr.variable(funding, at), kind="stable").tolist() == [C, D, E, F, G, A, B, M, L, H, I, J, K, N]
    run = _case(funding, cost, cost10).run
    # Three a side, where a floor of n / 5 holds two at 0.25. Then A, held long at the sixth place from the bottom, stays and
    # B at the seventh leaves; L, held short at the sixth place from the top, stays and M at the seventh leaves.
    later = _named(14, A=0.125, C=0.125, D=0.125, E=0.125, J=-0.125, K=-0.125, L=-0.125, N=-0.125)
    _near(run.weights, [_named(14, A=1 / 6, B=1 / 6, C=1 / 6, L=-1 / 6, M=-1 / 6, N=-1 / 6), later, later])
    assert _counts_of(run) == ([14, 14, 14], [6, 10, 0], [0, 0, 0], 0)
    _traded_rows(run, {745: 1.0, 913: 1.0, 1199: 1.0})


def test_a_trade_without_a_cost_the_hour_before_is_blocked_and_the_net_position_is_absolute():
    funding, cost, cost10 = rated(TEN_RATES)
    cost[744, [A, B]] = np.nan
    cost10[745, A] = np.nan  # the hour of A's blocked trade
    case = _case(funding, cost, cost10, closed={J: 1150})
    run = case.run
    _near(run.weights, [_named(10, I=-0.25, J=-0.25), _STILL, _STILL])
    assert _counts_of(run) == ([10, 10, 10], [4, 2, 0], [2, 0, 0], 0)
    assert run.traded[745, A] == 0.0
    _traded_rows(run, {745: 0.5, 913: 0.5, 1150: 0.25, 1199: 0.75})
    assert np.flatnonzero(run.traded[1150]).tolist() == [J]
    _near(_booked(run, 1150), [0.25, 0.000125, 0.001])  # J's closing, at 45 bp

    net = run.earning.sum(axis=1)
    _near(net[746:914], -0.5)
    _near(net[914:1150], 0.0)
    _near(net[1150:], 0.25)
    _near([net[746:].mean(), net[746:].max()], [-0.15748898678414097, 0.25], 1e-9)  # the signed mean and the signed largest
    _figures_are(
        fr.figures(*case)["whole"],
        {"net_position_mean": 0.21255506607929514, "net_position_largest": 0.5, "gross_mean": 0.7874449339207048},
    )


def test_a_final_close_without_a_recorded_cost_is_charged_as_unrecorded():
    funding, cost, cost10 = rated(TEN_RATES)
    cost10[1199, A] = np.nan
    run = _case(funding, cost, cost10).run
    assert run.unrecorded == 1
    _near(run.crossing[1199], _named(10, A=0.001, B=0.0002, I=0.0002, J=0.0002))
    _near(run.crossing.sum(), 0.0024)


def test_the_final_closes_unrecorded_count_is_of_the_contracts_held_and_open():
    funding, cost, cost10 = rated(TEN_RATES)

    def unrecorded() -> int:
        run = _case(funding, cost, cost10, closed={J: 1150}).run
        _near(run.weights[2], _STILL)
        return run.unrecorded

    cost10[1199, C] = np.nan  # C is never held
    assert unrecorded() == 0
    cost10[1199, J] = np.nan  # J, held to its closing at row 1150, is charged there and closes nothing in the last row
    assert unrecorded() == 0
    cost10[1199, B] = np.nan  # B is held and open
    assert unrecorded() == 1


def test_a_contract_quiet_on_one_side_or_for_part_of_the_week_stays():
    still = _case(*rated(TEN_RATES)).run

    def stays(funding: np.ndarray, cost: np.ndarray, cost10: np.ndarray) -> None:
        run = _case(funding, cost, cost10).run
        for field in ("weights", "traded", "fee", "crossing"):
            _near(getattr(run, field), getattr(still, field))
        assert run.crossing[1081].sum() == 0.0  # a closing of A as quiet makes it 0.001

    funding, cost, cost10 = rated(TEN_RATES)
    cost[913:, A] = np.nan
    stays(funding, cost, cost10)
    funding[1000, A] = np.nan
    stays(funding, cost, cost10)

    funding, cost, cost10 = rated(TEN_RATES)
    funding[1010:, A] = np.nan
    cost[1010:, A] = np.nan
    assert int(np.isnan(funding[913:1081, A]).sum()) == 71  # of the 168 rows before 1081
    assert int(np.isnan(funding[360:1080, A]).sum()) == 70  # of the variable's 720
    stays(funding, cost, cost10)

    # A, without a rate for the week, is not ranked at 1081 and leaves for its target of 0.0 at its recorded cost, C taking
    # its place; a quiet closing of A makes the row's crossing 0.0012.
    funding, cost, cost10 = rated(TWELVE_RATES)
    funding[913:1081, A] = np.nan
    for unrecorded_hour in (False, True):
        if unrecorded_hour:
            cost[1000, A] = np.nan
        run = _case(funding, cost, cost10).run
        _near(run.weights[2], _named(12, B=0.25, C=0.25, K=-0.25, L=-0.25))
        assert (run.ranked.tolist(), run.wanted.tolist()) == ([12, 12, 11], [4, 0, 2])
        _near(_booked(run, 1081), [0.5, 0.00025, 0.0004])


def test_a_period_ends_where_its_year_or_half_year_does():
    funding, cost, cost10 = rated(TWELVE_RATES, 2400)
    funding[1464:] *= 2.0

    # Row 1464 is 2025-01-01T00:00Z.
    out = fr.figures(*_case(funding, cost, cost10, rows=(720, 1464, 2208), hour0=_NOVEMBER))
    assert list(out) == ["whole", "2024", "2025", "2024H2", "2025H1"]
    _near([out[period]["funding"] for period in ("2024", "2024H2", "2025", "2025H1")], [4.818, 4.818, 9.636, 9.636], 1e-9)

    # Row 1464 is 2024-07-01T00:00Z.
    out = fr.figures(*_case(funding, cost, cost10, rows=(744, 1464, 2208), hour0=_MAY))
    assert list(out) == ["whole", "2024", "2024H1", "2024H2"]
    _near([out["2024H1"]["funding"], out["2024H2"]["funding"]], [4.818, 9.636], 1e-9)


def test_a_place_reads_its_own_months_list():
    funding, cost, cost10 = rated(TEN_RATES + TEN_RATES, 2400)
    odd = _every_second_day(2400)
    funding[odd, 10:] = funding[odd, :9:-1]
    members = np.zeros((3, 20), dtype=bool)
    members[0, :10] = True
    members[1:, 10:] = True
    out = fr.figures(*_case(funding, cost, cost10, rows=(720, 1464, 2208), members=members, hour0=_NOVEMBER))
    # A place read over the first month's list on every day gives 1.0 in both.
    _near([out["2024"]["place_day_1d"], out["2025"]["place_day_1d"]], [1.0, -1.0], 1e-9)


def test_a_held_name_off_the_months_list_is_not_ranked():
    members = np.ones((2, 12), dtype=bool)
    members[1, A] = False
    run = _case(*rated(TWELVE_RATES), rows=(744, 1056), members=members).run
    # A book that ranks the names it holds beside the members keeps A at 0.25 and wants nothing at 1081.
    _near(run.weights, [_TWELVE, _TWELVE, _named(12, B=0.25, C=0.25, K=-0.25, L=-0.25)])
    assert _counts_of(run) == ([12, 12, 11], [4, 0, 2], [0, 0, 0], 0)
    _near(_booked(run, 1081), [0.5, 0.00025, 0.0004])


def test_the_best_contract_is_the_one_whose_receipts_less_charges_are_largest():
    funding, cost, cost10 = rated((-7, -5, -4, -3, -2, -1, 1, 2, 3, 4, 5, 6), 2400)
    cost10[745, A] = np.nan
    case = _case(funding, cost, cost10)
    run = case.run
    _near(run.weights, [_TWELVE] * 10)
    assert int(run.earning.any(axis=1).sum()) == 1654
    # A received most and L contributed most.
    _near(run.received.sum(axis=0) * 1e6, _named(12, A=2894.5, B=2067.5, K=2067.5, L=2481.0), 1e-9)
    _near(
        (run.received - run.fee - run.crossing).sum(axis=0) * 1e6,
        _named(12, A=1444.5, B=1417.5, K=1417.5, L=1831.0),
        1e-9,
    )
    _figures_are(
        fr.figures(*case)["whole"],
        # Leaving out A gives a share of 1444.5 / 6110.5.
        {"net": 3.236274486094316, "net_without_best": 2.2665308343409953, "best_share": 1831 / 6110.5},
    )


def test_a_book_whose_receipts_less_charges_sum_to_nothing_has_no_best_share():
    case = _case(*rated(TEN_RATES))
    received, fee, crossing = (np.zeros_like(case.run.received) for _ in range(3))
    received[800, A] = 0.5
    fee[745, J], crossing[745, J] = 0.25, 0.25
    run = case.run._replace(received=received, fee=fee, crossing=crossing)
    assert (received - fee - crossing).sum(axis=0).tolist() == _named(10, A=0.5, J=-0.5)

    whole = fr.figures(case.panel, case.rows, case.members, run)["whole"]
    places = [key for key in _PLACE_KEYS if not key.endswith("_30d")]
    assert list(whole) == _ROW_KEYS + places + [key for key in _WHOLE_KEYS if key != "best_share"]
    # The still book's gross is 1.0 in each of its 454 hours; without A the rest ends 0.5 down.
    _figures_are(whole, {"net": 0.0, "net_without_best": -50.0 * 8760 / 454})


def test_a_cost_of_exactly_forty_the_hour_before_trades():
    funding, cost, cost10 = rated(TEN_RATES)
    cost[744, A] = 40.0
    run = _case(funding, cost, cost10).run
    _near(run.weights[0], _STILL)
    assert run.blocked.tolist() == [0, 0, 0]


def test_equal_values_are_ranked_by_position():
    # B's rate is C's at the long side's last place and H's is I's at the short side's.
    run = _case(*rated((-5, -4, -4, -2, -1, 1, 2, 4, 4, 5))).run
    _near(run.weights[0], _STILL)


def test_a_contract_quiet_for_167_of_the_168_rows_stays():
    funding, cost, cost10 = rated(TWELVE_RATES)
    funding[914:, A] = np.nan
    cost[914:, A] = np.nan
    assert int(np.isnan(funding[913:1081, A]).sum()) == 167  # of the 168 rows before 1081
    assert int(np.isnan(funding[360:1080, A]).sum()) == 166  # of the variable's 720
    run = _case(funding, cost, cost10).run
    # A is not quiet, is not ranked at 1081, and its move to 0.0 is blocked for want of a cost in row 1080. A quiet test
    # that reads rows 914 to 1081 closes it at 1081 at 45 bp, a crossing of 0.0012 there.
    _near(run.weights[2], _named(12, A=0.25, B=0.25, C=0.25, K=-0.25, L=-0.25))
    assert _counts_of(run) == ([12, 12, 11], [4, 0, 2], [0, 0, 1], 0)
    _near(_booked(run, 1081)[::2], [0.25, 0.0002])
    _near(run.traded[1199].sum(), 1.25)


def test_a_book_whose_first_rebalance_is_before_its_first_list_is_refused():
    funding, cost, cost10 = rated(TWELVE_RATES)
    panel = price_free(funding, cost, cost10, hour0=BY_HAND_HOUR0)
    with pytest.raises(Refusal, match="the first rebalance, row 745, is before the first list's month start, row 1056"):
        fr.book(panel, (1056,), np.ones((1, 12), dtype=bool))
    with pytest.raises(Refusal, match="the book has a rebalance and no list to read at it: no month start was given"):
        fr.book(panel, (), np.ones((0, 12), dtype=bool))


def test_figures_whose_first_rebalance_is_before_the_first_list_are_refused():
    case = _case(*rated(TWELVE_RATES))
    assert case.run.at[0] == 745
    with pytest.raises(Refusal, match="the book's first rebalance, row 745, is before the first list's month start, row 1056"):
        fr.figures(case.panel, (1056,), case.members, case.run)
    with pytest.raises(Refusal, match="the book's figures have no list to read: no month start was given"):
        fr.figures(case.panel, (), case.members[:0], case.run)


_LINE_KEYS = ["line_not_measured", "line_no_try", "line_between", "line_ahead"]
_YEARS = ("2024", "2025")
_HALVES = ("2024H1", "2024H2", "2025H1", "2025H2")
_PERIODS = ["whole", "2023", "2024", "2025", "2026", "2023H2", "2024H1", "2024H2", "2025H1", "2025H2", "2026H1"]


def _typed(moved: dict[str, float] | None = None, *, absent: str = "", cheapest: float | None = 0.01) -> tuple[dict, dict]:
    """The two dicts `lines` reads, holding nothing else: the whole list's, with the three figures of AHEAD's `whole` row at
    their edges, each year's `net` 0.0 and each half-year's 0.01, and the cheapest book's, its `whole` row's `net` `cheapest`
    and no row where that is None. `moved` gives a figure of the `whole` row or a period's `net` another value, and the
    period `absent` has no row."""
    whole = {"net": 14.12, "net_stressed": 8.18, "net_without_best": 8.18}
    nets = dict.fromkeys(_YEARS, 0.0) | dict.fromkeys(_HALVES, 0.01)
    for key, value in (moved or {}).items():
        assert key in whole or key in nets, key
        (whole if key in whole else nets)[key] = value
    whole_list = {"whole": whole} | {period: {"net": net} for period, net in nets.items() if period != absent}
    return whole_list, {} if cheapest is None else {"whole": {"net": cheapest}}


_TYPED = {
    "every_edge": ("line_ahead", _typed()),
    "net_14.11": ("line_between", _typed({"net": 14.11})),
    "net_stressed_8.17": ("line_between", _typed({"net_stressed": 8.17})),
    "net_without_best_8.17": ("line_between", _typed({"net_without_best": 8.17})),
    **{f"{half}_at_0.0": ("line_between", _typed({half: 0.0})) for half in _HALVES},
    **{f"{half}_absent": ("line_between", _typed(absent=half)) for half in _HALVES},
    "cheapest_at_0.0": ("line_between", _typed(cheapest=0.0)),
    "cheapest_without_a_row": ("line_between", _typed(cheapest=None)),
    "net_8.18": ("line_between", _typed({"net": 8.18})),
    "net_8.17": ("line_no_try", _typed({"net": 8.17})),
    **{f"{year}_at_-0.01": ("line_no_try", _typed({"net": 20.0, year: -0.01})) for year in _YEARS},
    # With a year's row absent the read is not NO TRY, and AHEAD by the five that stand at their edges.
    **{f"{year}_absent": ("line_ahead", _typed({"net": 20.0}, absent=year)) for year in _YEARS},
}


@pytest.mark.parametrize(("line", "typed"), _TYPED.values(), ids=_TYPED)
def test_each_line_from_typed_figures(line: str, typed: tuple[dict, dict]):
    assert fr.lines(*typed) == {key: int(key == line) for key in _LINE_KEYS[1:]}


def test_the_word_is_the_line_that_holds_one():
    for line, word in zip(_LINE_KEYS, ["NOT MEASURED", "NO TRY", "BETWEEN", "AHEAD"], strict=True):
        metrics = {key: int(key == line) for key in _LINE_KEYS} | {"counts": {}, "whole_list": {}, "cheapest": {}}
        assert fr.word(metrics) == word
    with pytest.raises(Refusal, match="holds 1 under 2 of its four line keys: line_no_try, line_ahead"):
        fr.word(dict.fromkeys(_LINE_KEYS, 0) | {"line_no_try": 1, "line_ahead": 1})
    with pytest.raises(Refusal, match="holds 1 under none of its four line keys$"):
        fr.word(dict.fromkeys(_LINE_KEYS, 0))

    ahead = dict.fromkeys(_LINE_KEYS, 0) | {"line_ahead": 1}
    for moved, fault in (
        ({"line_ahead": True}, "this one has True under line_ahead$"),
        ({"line_ahead": 1.0}, r"this one has 1\.0 under line_ahead$"),
        ({"line_no_try": 2}, "this one has 2 under line_no_try$"),
    ):
        with pytest.raises(Refusal, match=fault):
            fr.word(ahead | moved)
    with pytest.raises(Refusal, match="this one has no line_between$"):
        fr.word({key: value for key, value in ahead.items() if key != "line_between"})


def _close(actual: float, expected: float) -> None:
    np.testing.assert_allclose(actual, expected, rtol=1e-9, atol=0.0)


def test_a_planted_level_is_found():
    out = fr.read(planted("lasting"))
    assert [out[key] for key in _LINE_KEYS] == [0, 0, 0, 1]
    whole, counts = out["whole_list"]["whole"], out["counts"]
    _close(whole["funding"], 21.9)
    _close(whole["fee"], 100 * 0.001 * 8760 / 21166)
    _close(whole["crossing"], 100 * 0.0016 * 8760 / 21166)
    _close(whole["net_without_best"], whole["net"] * 11 / 12)
    _close(whole["best_share"], 1 / 12)
    _close(out["cheapest"]["whole"]["funding"], 21.9)
    assert list(out["whole_list"]) == _PERIODS and list(out["cheapest"]) == _PERIODS

    assert list(counts) == [*_COUNT_KEYS, "whole_list", "cheapest"]
    assert counts["lists"] == _by_month(30) and len(counts["lists"]) == 29
    assert counts["cut"] == _by_month(25)
    books = counts["whole_list"], counts["cheapest"]
    assert [list(each) for each in books] == [_BOOK_KEYS, _BOOK_KEYS]
    by_key = {key: [each[key] for each in books] for key in _BOOK_KEYS[2:]}
    assert by_key == {
        "missing_share": [0.0, 0.0],
        "rebalances_without_a_book": [0, 0],
        "ranked_mean": [30.0, 25.0],
        "held_mean": [12.0, 10.0],
        "trades_wanted": [12, 10],
        "trades_blocked": [0, 0],
        "trades_unrecorded": [0, 0],
    }
    held = counts["whole_list"]["held_hours"]
    assert list(held) == _MONTHS
    # The first rebalance is row 769, so the book earns from row 770: 718 of 2023-11's 720 hours.
    assert (held["2023-11"], held["2024-02"]) == (12 * 718, 12 * 696)


def test_a_null_reads_no_try():
    out = fr.read(planted("null"))
    assert [out[key] for key in _LINE_KEYS] == [0, 1, 0, 0]
    assert out["whole_list"]["whole"]["net"] < 0.0


def test_a_level_redrawn_every_720_hours_reads_lower_than_one_that_lasts():
    lasting = fr.read(planted("lasting"))["whole_list"]["whole"]
    redrawn = fr.read(planted("redrawn"))["whole_list"]["whole"]
    assert redrawn["net"] < lasting["net"]
    assert redrawn["turnover"] > lasting["turnover"]


def test_the_two_books_are_told_apart():
    panel = planted("lasting")
    panel.cost[:, :5] = 9.0  # the cut is contracts 5 to 29: one of the six low levels and the six high
    out = fr.read(panel)
    counts, whole, cheapest = out["counts"], out["whole_list"]["whole"], out["cheapest"]["whole"]
    assert counts["lists"] == _by_month(30) and counts["cut"] == _by_month(25)
    assert out["line_ahead"] == 1
    _close(whole["funding"], 21.9)
    assert (counts["whole_list"]["ranked_mean"], counts["cheapest"]["ranked_mean"]) == (30.0, 25.0)
    assert 0.0 < cheapest["net"] < 14.12
    assert cheapest["place_day_1d"] < whole["place_day_1d"]  # seven planted names of 25 against twelve of 30


def _month_spoil(count: int, panel: Panel) -> None:
    """No rate in the last 100 hours before 2024-06 for `count` contracts from the thirteenth on: 620 of the list's 720."""
    panel.funding[_JUNE - 100 : _JUNE, 12 : 12 + count] = np.nan


def _rebalance_spoil(count: int, panel: Panel) -> None:
    """No rate in the 100 hours around the start of 2024-06 for `count` contracts from the thirteenth on: 670 of the 720
    hours of each list that reads them, and 620 of the variable's at the rebalance of row 5977."""
    panel.funding[_JUNE - 50 : _JUNE + 50, 12 : 12 + count] = np.nan


def _unrated(every: int, contracts: list[int], panel: Panel) -> None:
    """No rate in every `every`th row from the first rebalance, row 769, on for `contracts`."""
    panel.funding[769::every, contracts] = np.nan


def _missing_off_the_cut(panel: Panel) -> None:
    """Five of the twelve planted names dearer than the other 25, so off the cut, and without a rate in every twelfth row:
    1,763 of the 21,166 hours the whole list's book holds each of them."""
    panel.cost[:, [0, 1, 2, 6, 7]] = 9.0
    _unrated(12, [0, 1, 2, 6, 7], panel)


def _missing_in_the_cut(panel: Panel) -> None:
    """Each planted level its own, so the cut's book of five a side holds contracts 0 to 4 and 7 to 11, and those ten
    without a rate in every thirtieth row: 705 of the 21,166 hours each is held."""
    panel.funding[:, :6] = -2.5e-5 - (5 - np.arange(6)) * 1e-7
    panel.funding[:, 6:12] = 2.5e-5 + np.arange(6) * 1e-7
    _unrated(30, [0, 1, 2, 3, 4, 7, 8, 9, 10, 11], panel)


def _missing_in_a_late_book(panel: Panel) -> None:
    """Every trade of the first twelve rebalances blocked, so the book opens at the thirteenth, row 2785, and earns over
    19,150 hours; contracts 0 to 5 without a rate in 1,149 of them."""
    panel.cost[768 + 168 * np.arange(12)] = 41.0
    panel.funding[2800 + 16 * np.arange(1149), :6] = np.nan


class _Line(NamedTuple):
    spoil: Callable[[Panel], None]
    ends: str  # where a coverage line ends the read, "before a book" or "after the books"; "" where the read is measured
    counts: dict[str, float]  # a count by its key, one of a book's as `whole_list.missing_share`
    funding: float | None = None  # the whole list's `funding` over the whole calendar


_LINES = {
    "four_unfunded": _Line(
        partial(_month_spoil, 4), "before a book", {"unfunded_worst_share": 4 / 30, "unranked_worst_share": 0.0}
    ),
    "four_unranked": _Line(
        partial(_rebalance_spoil, 4), "before a book", {"unfunded_worst_share": 0.0, "unranked_worst_share": 4 / 30}
    ),
    "a_twentieth_missing": _Line(
        partial(_unrated, 20, list(range(12))), "after the books", {"whole_list.missing_share": 1058 / 21166}
    ),
    # An hour without a rate earns nothing and stays in the gross.
    "a_fiftieth_missing": _Line(
        partial(_unrated, 50, list(range(12))), "", {"whole_list.missing_share": 423 / 21166}, 21.9 * (1 - 423 / 21166)
    ),
    "missing_off_the_cut": _Line(
        _missing_off_the_cut,
        "after the books",
        {"whole_list.missing_share": 5 * 1763 / (12 * 21166), "cheapest.missing_share": 0.0},
    ),
    "missing_in_the_cut": _Line(
        _missing_in_the_cut, "", {"whole_list.missing_share": 10 * 705 / (12 * 21166), "cheapest.missing_share": 705 / 21166}
    ),
    "three_unfunded": _Line(partial(_month_spoil, 3), "", {"unfunded_worst_share": 0.1}),
    "three_unranked": _Line(partial(_rebalance_spoil, 3), "", {"unranked_worst_share": 0.1}),
    "three_in_a_hundred_missing": _Line(_missing_in_a_late_book, "", {"whole_list.missing_share": 0.03}),
}


def _no_book(*_) -> None:
    raise AssertionError("a book was built after a coverage line that ends the read before one")


def _count(counts: dict, key: str) -> float:
    for part in key.split("."):
        counts = counts[part]
    return counts


@pytest.mark.parametrize("line", _LINES.values(), ids=_LINES)
def test_each_coverage_line_ends_the_read_without_a_figure(line: _Line, monkeypatch: pytest.MonkeyPatch):
    panel = planted("lasting")
    line.spoil(panel)
    if line.ends == "before a book":
        monkeypatch.setattr(fr, "book", _no_book)
    out = fr.read(panel)
    counts = out["counts"]
    for key, expected in line.counts.items():
        assert _count(counts, key) == expected, key

    books = [] if line.ends == "before a book" else ["whole_list", "cheapest"]
    assert list(counts) == _COUNT_KEYS + books
    for key in books:
        assert list(counts[key]) == _BOOK_KEYS, key
    if line.ends:
        assert [out[key] for key in _LINE_KEYS] == [1, 0, 0, 0]
        assert out["whole_list"] == {} and out["cheapest"] == {}
        assert fr.word(out) == "NOT MEASURED"
    else:
        assert out["line_not_measured"] == 0
    if line.ends == "after the books":
        assert counts["whole_list"]["missing_share"] > 0.03
    if line.funding is not None:
        _close(out["whole_list"]["whole"]["funding"], line.funding)


def _dear(before: int, count: int) -> Panel:
    """`planted("lasting")` with a cost of 15.0, over the list's line, in the 720 hours before row `before` for `count`
    contracts that carry no planted level."""
    panel = planted("lasting")
    panel.cost[before - 720 : before, 24 : 24 + count] = 15.0
    return panel


def test_a_short_list_is_refused():
    with pytest.raises(Refusal, match="the list of 2024-06 holds 24 contracts"):
        fr.read(_dear(_JUNE, 6))
    counts = fr.read(_dear(_JUNE, 5))["counts"]
    assert (counts["lists"]["2024-06"], counts["cut"]["2024-06"]) == (25, 25)

    with pytest.raises(Refusal, match="the list of 2024-01 holds 24 contracts"):
        fr.read(_dear(2232, 6))
    for before, month in ((1488, "2023-12"), (768, "2023-11")):
        assert fr.read(_dear(before, 6))["counts"]["lists"][month] == 24, month


def test_a_panel_whose_contracts_are_out_of_name_order_is_refused():
    earlier, later = names(30)[28:]
    reason = "the panel's contracts are not in strictly ascending name order: "
    with pytest.raises(Refusal, match=f"{reason}{earlier} stands after {later}$"):
        fr.read(planted("lasting")._replace(contracts=(*names(30)[:28], later, earlier)))
    with pytest.raises(Refusal, match=f"{reason}{earlier} stands after {earlier}$"):
        fr.read(planted("lasting")._replace(contracts=(*names(30)[:29], earlier)))
    # The first of the read's stops: a panel that has no month start either is refused for its names.
    with pytest.raises(Refusal, match=reason):
        fr.read(_panel(*_flat(700), contracts=names(30)[::-1]))


def test_a_panel_without_a_month_start_is_refused():
    with pytest.raises(Refusal, match="no month start"):
        fr.read(_panel(*_flat(700)))


def test_a_panel_without_a_rebalance_is_refused():
    panel = _panel(*_flat(745))  # its one month start, row 744, is its last row
    assert (fr.lists(panel).rows, fr.rebalance_rows(panel).tolist()) == ((_ROW,), [])
    with pytest.raises(Refusal, match="no rebalance"):
        fr.read(panel)


def test_a_book_that_never_holds_is_refused():
    before = 768 + 168 * np.arange(126)  # the row before each rebalance
    panel = planted("lasting")
    panel.cost[before] = 41.0
    with pytest.raises(Refusal, match="the whole list's book held no contract in any hour"):
        fr.read(panel)

    panel = planted("lasting")
    panel.cost[:, :5] = 9.0
    panel.cost[before, 5:] = 41.0
    out = fr.read(panel)
    counts = out["counts"]
    assert counts["cut"] == _by_month(25)
    assert (counts["cheapest"]["ranked_mean"], counts["cheapest"]["held_mean"]) == (25.0, 0.0)
    assert counts["whole_list"]["held_mean"] == 5.0
    _close(out["whole_list"]["whole"]["gross_mean"], 5 / 12)
    assert out["cheapest"] == {}
    assert [out[key] for key in _LINE_KEYS] == [0, 0, 1, 0]


def _reclosed(closed: np.ndarray, cut: int) -> np.ndarray:
    """`closed` with every row after `cut` moved: every second of them and those of contracts 2 and 3 to `NEVER`, each
    other to the first day start after `cut`, or to the one after that where it is the row it had."""
    out = closed.copy()
    day = (cut // 24 + 1) * 24
    later = np.flatnonzero((closed > cut) & (closed != NEVER))
    for turn, contract in enumerate(later.tolist()):
        out[contract] = NEVER if contract in (2, 3) or turn % 2 else day + 24 * (closed[contract] == day)
    return out


@pytest.mark.parametrize("seed", [0, 1])
@pytest.mark.parametrize("cut", [1273, 2449, 1488, 2232])
def test_nothing_at_or_after_a_cut_moves_what_was_set_before_it(cut: int, seed: int):
    p = scattered(seed)
    lists_p = fr.lists(p)
    assert lists_p.rows == (768, 1488, 2232, 2976)
    runs = {mask: fr.book(p, lists_p.rows, getattr(lists_p, mask)) for mask in ("whole", "cheapest")}
    whole = runs["whole"]
    assert cut in whole.at or cut in lists_p.rows
    closing = np.flatnonzero(p.closed != NEVER)
    assert whole.blocked.sum() > 0
    assert (whole.earning[p.closed[closing] - 1, closing] != 0.0).any()  # a contract held in the hour before it closes
    assert (lists_p.whole[1:] != lists_p.whole[:-1]).any()
    assert (lists_p.cheapest != lists_p.whole).any()

    # Contracts 0 and 1 take, from the cut on, a rate that outweighs a month of the others': a rank that reads one such row
    # puts each at the end where `p` does not hold it at the first rebalance at or after the cut.
    funding, cost, cost10 = (
        np.concatenate([mine[:cut], fresh[cut:]])
        for mine, fresh in zip((p.funding, p.cost, p.cost10), drawn(seed + 100), strict=True)
    )
    at = int(np.searchsorted(whole.at, cut))
    funding[cut:, 0] = 1.0 if whole.weights[at, 0] > 0.0 else -1.0
    funding[cut:, 1] = -1.0 if whole.weights[at, 1] < 0.0 else 1.0
    closed = _reclosed(p.closed, cut)
    moved = closed != p.closed
    assert moved.any()
    assert (closed[moved] > cut).all() and (closed[2:4][p.closed[2:4] > cut] == NEVER).all()
    q = p._replace(funding=funding, cost=cost, cost10=cost10, closed=closed)

    lists_q = fr.lists(q)
    months = sum(row <= cut for row in lists_p.rows)
    for field in ("whole", "cheapest", "eligible", "unfunded"):
        assert np.array_equal(getattr(lists_q, field)[:months], getattr(lists_p, field)[:months]), field
    for mask, run in runs.items():
        again = fr.book(q, lists_q.rows, getattr(lists_q, mask))
        rebalances = int((run.at <= cut).sum())
        assert np.array_equal(again.weights[:rebalances], run.weights[:rebalances]), mask
        for field in ("received", "fee", "crossing", "traded"):
            assert np.array_equal(getattr(again, field)[:cut], getattr(run, field)[:cut]), (mask, field)


def _leaf_types(value) -> set[type]:
    if type(value) is dict:
        return set().union(*(_leaf_types(each) for each in value.values()))
    return {type(value)}


def test_every_leaf_is_a_finite_builtin_number():
    unfunded = planted("lasting")
    _month_spoil(4, unfunded)
    for panel, line in ((planted("lasting"), "line_ahead"), (planted("null"), "line_no_try"), (unfunded, "line_not_measured")):
        out = fr.read(panel)
        assert out[line] == 1
        validate_metrics(out, line)
        assert set(out) == fr.KEYS
        assert _leaf_types(out) <= {int, float}, line
        assert fr.read(panel) == out


def _respelled(name: str, respell: Callable[[dict], None], monkeypatch: pytest.MonkeyPatch) -> None:
    """`fr`'s function `name` made to return its own result after `respell` has written to it."""
    real = getattr(fr, name)

    def patched(*args) -> dict:
        out = real(*args)
        respell(out)
        return out

    monkeypatch.setattr(fr, name, patched)


def test_a_numpy_leaf_leaves_the_read_as_the_builtin_of_its_value(monkeypatch: pytest.MonkeyPatch):
    panel = planted("lasting")
    expected = fr.read(panel)

    def net(rows: dict) -> None:
        rows["whole"]["net"] = np.float64(rows["whole"]["net"])

    def rebalances(counts: dict) -> None:
        counts["rebalances"] = np.int64(counts["rebalances"])

    _respelled("figures", net, monkeypatch)
    _respelled("coverage", rebalances, monkeypatch)
    out = fr.read(panel)
    assert out == expected
    assert _leaf_types(out) == {int, float}
    assert (type(out["whole_list"]["whole"]["net"]), type(out["counts"]["rebalances"])) == (float, int)


@pytest.mark.parametrize("value", [float("nan"), float("inf")], ids=["nan", "inf"])
def test_a_leaf_that_is_not_finite_is_refused(value: float, monkeypatch: pytest.MonkeyPatch):
    def turnover(rows: dict) -> None:
        rows["2024H1"]["turnover"] = value

    _respelled("figures", turnover, monkeypatch)
    with pytest.raises(Refusal, match=r"whole_list\.2024H1\.turnover is not finite"):
        fr.read(planted("lasting"))


def test_a_line_key_that_is_a_bool_is_refused(monkeypatch: pytest.MonkeyPatch):
    def ahead(lines: dict) -> None:
        lines["line_ahead"] = True

    _respelled("lines", ahead, monkeypatch)
    with pytest.raises(Refusal, match="leaf line_ahead is of type bool"):
        fr.read(planted("lasting"))


def test_a_key_that_is_not_a_str_is_refused(monkeypatch: pytest.MonkeyPatch):
    def june(counts: dict) -> None:
        counts["lists"][202406] = counts["lists"].pop("2024-06")

    _respelled("coverage", june, monkeypatch)
    with pytest.raises(Refusal, match=r"key counts\.lists\.202406 is of type int"):
        fr.read(planted("lasting"))
