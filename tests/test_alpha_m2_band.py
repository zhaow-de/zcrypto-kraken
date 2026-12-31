from __future__ import annotations

import numpy as np
import pytest

from cli.alpha import m2_band, perp_list
from cli.alpha.perp_list import Panel, Refusal
from tests.funding_read_fixtures import REAL_HOUR0, names
from tests.m2_band_fixtures import hand, late
from tests.perp_fixtures import flat_panel

_HOURLY = ("trade_open", "trade_close", "usd", "mark_open", "mark_close", "cost", "cost10", "funding")
_DECISIONS = [
    720, 888, 1056, 1224, 1392, 1560, 1728, 1896, 2064, 2232, 2400, 2568, 2736, 2904, 3072, 3240, 3408, 3576, 3648, 3744,
    3912, 4080, 4248, 4416, 4584, 4752, 4920, 5088, 5256, 5424, 5592, 5760, 5928, 6096, 6264,
]  # fmt: skip


def _cut(panel: Panel, hours: int) -> Panel:
    """`panel` with every hourly array cut to its first `hours` rows."""
    return panel._replace(**{name: getattr(panel, name)[:hours] for name in _HOURLY})


def test_the_decisions_are_weekly_and_a_short_months_first_hour():
    panel = hand()
    rows = m2_band.decisions(panel)
    assert rows.dtype == np.int64
    assert len(_DECISIONS) == 35
    assert rows.tolist() == _DECISIONS

    weekly = m2_band.grid(720, 6312)
    assert weekly.dtype == np.int64
    assert len(weekly) == 34
    assert weekly.tolist() == [row for row in _DECISIONS if row != 3648]
    months = perp_list.month_rows(panel)
    assert months == [720, 1464, 2208, 2904, 3648, 4368, 5112, 5832]
    assert [int(perp_list.month_list(panel, row).sum()) for row in months] == [10, 10, 12, 10, 9, 10, 10, 10]
    assert [row for row in months if row in _DECISIONS] == [720, 2904, 3648]
    assert _DECISIONS.count(2904) == 1

    assert m2_band.first_row(panel) == 720
    assert m2_band.first_row(late()) == 1416

    assert m2_band.decisions(_cut(panel, 6266)).tolist() == _DECISIONS
    assert m2_band.decisions(_cut(panel, 6265)).tolist() == _DECISIONS[:34]
    assert _DECISIONS[33] == 6096
    assert m2_band.decisions(_cut(panel, 3650)).tolist() == _DECISIONS[:19]
    assert _DECISIONS[18] == 3648
    assert m2_band.decisions(_cut(panel, 3649)).tolist() == _DECISIONS[:18]
    assert _DECISIONS[17] == 3576

    weekly = m2_band.decisions(flat_panel(days=914, names=(*names(10), "PF_XBTUSD"), hour0=REAL_HOUR0))
    assert weekly.dtype == np.int64
    assert (len(weekly), int(weekly[0]), int(weekly[-1])) == (126, 768, 21_768)
    assert not (weekly % 24).any()
    assert set(np.diff(weekly).tolist()) == {168}

    short = flat_panel(days=914, hour0=REAL_HOUR0)
    months = perp_list.month_rows(short)
    rows = m2_band.decisions(short)
    assert rows.dtype == np.int64
    assert len(rows) == 151
    assert (np.diff(rows) > 0).all()
    assert len(months) == 29
    assert len(set(months) & set(weekly.tolist())) == 4
    assert rows.tolist() == sorted({*weekly.tolist(), *months})


def test_a_panel_without_a_month_start_is_refused():
    with pytest.raises(Refusal, match="no month start"):
        m2_band.decisions(flat_panel(days=10))
    with pytest.raises(Refusal, match="no month start"):
        m2_band.first_row(flat_panel(days=10))


def test_the_three_arrays_by_hand():
    given = m2_band.inputs(hand())
    assert sorted(given) == ["close", "listed", "standing"]
    assert {name: array.shape for name, array in given.items()} == dict.fromkeys(given, (6312, 13))
    assert given["close"].dtype == np.float64
    assert given["listed"].dtype == np.bool_
    assert given["standing"].dtype == np.bool_

    close = given["close"]
    assert close[1343:1345, 7].tolist() == [101.3, 101.5]
    assert close[1366:1368, 5].tolist() == [110.0, 101.5]
    assert close[1390:1392, 4].tolist() == [100.3, 100.3]
    assert close[2855:2857, 5].tolist() == [-5.0, 101.5]
    assert close[4559:4561, 11].tolist() == [0.0, 88.0]
    assert close[3575, 6] == 88.0

    def members(row: int) -> list[int]:
        return np.flatnonzero(given["listed"][row]).tolist()

    assert not given["listed"][:719].any()
    assert members(719) == members(1462) == [0, 1, 2, 3, 4, 5, 6, 7, 8, 11]
    assert members(1463) == members(2206) == [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]
    assert members(2207) == members(2902) == [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]
    assert members(2903) == members(3646) == [0, 1, 2, 3, 4, 5, 6, 8, 10, 11]
    assert members(3647) == members(4366) == [0, 1, 5, 6, 7, 8, 9, 10, 11]
    assert members(4367) == members(5111) == members(6311) == [0, 1, 5, 6, 7, 8, 9, 10, 11, 12]

    standing = given["standing"]
    assert standing[3070:3072, 2].tolist() == [True, False]
    assert standing[3166:3168, 3].tolist() == [True, False]
    assert standing[3646:3648, 4].tolist() == [True, False]
    assert standing[6094:6096, 11].tolist() == [True, False]
    assert standing[:, [0, 1, 5, 6, 7, 8, 9, 10, 12]].all()


def test_a_panel_without_the_yardstick_is_refused():
    panel = hand()
    assert m2_band.column(panel) == 11
    renamed = tuple("PF_XBUUSD" if name == "PF_XBTUSD" else name for name in panel.contracts)
    assert "PF_XBUUSD" in renamed
    with pytest.raises(Refusal, match="^the panel holds no PF_XBTUSD"):
        m2_band.column(panel._replace(contracts=renamed))
