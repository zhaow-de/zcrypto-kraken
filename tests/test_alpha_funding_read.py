from __future__ import annotations

import numpy as np

from cli.alpha import funding_read as fr
from cli.alpha.perp_list import NEVER, Panel
from tests.funding_read_fixtures import BY_HAND_HOUR0, REAL_HOUR0, REAL_HOURS, names, price_free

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
