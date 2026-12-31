from __future__ import annotations

import math
import warnings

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
HAND_Z = (  # a row a weekly row, a column a contract of HAND_NAMES; None where the measure is undefined
    (None,) * 13,  # 720
    (None,) * 13,  # 888
    (None,) * 13,  # 1056
    (None,) * 13,  # 1224
    (  # 1392
        1.35288945019315, -1.3486604833960998, -0.44533342464415004, None, 1.351784685372145, 1.35288945019315, None,
        1.3107008050925053, -1.3500964716365125, None, None, None, None,
    ),
    (  # 1560
        0.5996415108111807, -1.3486604833960998, -0.44533342464415004, None, 1.351784685372145, 1.35288945019315, None,
        1.3107008050925053, -1.3500964716365125, None, None, None, None,
    ),
    (  # 1728
        -0.4476757690529612, -1.3486604833960998, -0.44533342464415004, None, 1.351784685372145, 1.35288945019315, None,
        1.3107008050925053, -1.3500964716365125, None, 1.35288945019315, None, None,
    ),
    (  # 1896
        -0.4476757690529612, 1.3743143652519738, -0.44533342464415004, None, 1.351784685372145, 1.35288945019315, None,
        1.3107008050925053, -1.3500964716365125, None, 1.35288945019315, None, None,
    ),
    (  # 2064
        -1.3384194364233177, 1.3743143652519738, -0.44533342464415004, None, -1.582617696867571, 1.35288945019315, None,
        1.3107008050925053, -1.3500964716365125, None, 1.35288945019315, None, None,
    ),
    (  # 2232
        -1.3384194364233177, 1.3743143652519738, -0.44533342464415004, None, -1.582617696867571, 1.35288945019315,
        2.6890497248835565, 1.3107008050925053, -1.3500964716365125, None, 0.5996415108111807, None, None,
    ),
    (  # 2400
        -0.3644977117574657, 1.3743143652519738, None, None, -1.582617696867571, 1.35288945019315, 2.6890497248835565,
        1.3107008050925053, -1.3500964716365125, None, 0.5996415108111807, None, None,
    ),
    (  # 2568
        0.31855722019721433, 1.7618746709113309, None, None, -1.582617696867571, 1.35288945019315, 2.6890497248835565,
        1.3107008050925053, -1.3500964716365125, None, 0.5996415108111807, None, None,
    ),
    (  # 2736
        1.6891844278178556, 2.527119086000157, 1.7305018049494751, 1.7305018049494751, 1.2210460883288454, 1.7305018049494751,
        2.6890497248835565, 1.7305018049494751, 1.7305018049494751, 1.7305018049494751, 1.8117509647550707, None,
        1.7305018049494751,
    ),
    (  # 2904
        1.7877358082418495, 2.527119086000157, 1.7305018049494751, 1.7305018049494751, 1.2210460883288454, None,
        2.6890497248835565, 1.7305018049494751, 1.7305018049494751, 1.7305018049494751, 1.8117509647550707, None,
        1.7305018049494751,
    ),
    (  # 3072
        2.000975058902749, 2.527119086000157, 1.7305018049494751, 1.7305018049494751, 1.2210460883288454, None,
        2.6890497248835565, 1.7305018049494751, -0.26665217405799463, 1.7305018049494751, 1.6205350180017062, None,
        1.7305018049494751,
    ),
    (  # 3240
        2.000975058902749, 1.7305018049494751, 1.7305018049494751, 1.7305018049494751, 1.2210460883288454, None,
        2.6890497248835565, -0.3962118108623022, -1.1465784144152393, 1.7305018049494751, 1.6205350180017062, None,
        1.7305018049494751,
    ),
    (  # 3408
        2.409814253410695, 1.7305018049494751, 1.7305018049494751, 1.7305018049494751, 1.7305018049494751, None,
        2.6890497248835565, -1.2172050325903068, -1.1465784144152393, 1.7305018049494751, 1.6205350180017062, None,
        1.7305018049494751,
    ),
    (  # 3576
        2.409814253410695, 1.7305018049494751, 1.7305018049494751, 1.7305018049494751, 1.7305018049494751, None, None,
        -1.2172050325903068, -1.1465784144152393, 1.7305018049494751, 1.7305018049494751, None, 1.7305018049494751,
    ),
    (  # 3744
        2.028032460668166, 1.7305018049494751, 1.7305018049494751, 1.7305018049494751, 1.7305018049494751, None,
        0.6048548772799343, -1.2172050325903068, -1.1465784144152393, 1.7305018049494751, 1.7305018049494751, None,
        1.7305018049494751,
    ),
    (  # 3912
        1.7305018049494751, 1.7305018049494751, 1.7305018049494751, 1.7305018049494751, 1.7305018049494751, None,
        0.6048548772799343, -1.2172050325903068, -1.1465784144152393, 1.7305018049494751, 1.7305018049494751, None,
        1.7305018049494751,
    ),
    (  # 4080
        None, None, None, None, None, None, 0.6048548772799343, -2.0481538591885724, -2.052161625218301, None, None, None, None,
    ),
    (  # 4248
        None, None, None, None, None, 0.4453071951788863, 0.6048548772799343, -2.0481538591885724, -2.052161625218301, None,
        None, None, -1.3500964716365125,
    ),
    (  # 4416
        1.3528527541616555, 0.44516402776972297, None, None, None, -1.639822601318793, 0.6048548772799343, -2.0481538591885724,
        -1.4239041205249503, None, None, None, -0.5933970762993602,
    ),
    (None,) * 13,  # 4584
    (None,) * 13,  # 4752
    (None,) * 13,  # 4920
    (None,) * 13,  # 5088
    (None,) * 13,  # 5256
    (None,) * 13,  # 5424
    (None,) * 13,  # 5592
    (None,) * 13,  # 5760
    (  # 5928
        1.3528335469083692, -1.3502764159724256, None, None, None, 0.44544975109250584, -1.3499293895391937, None, None, None,
        None, None, None,
    ),
    (  # 6096
        0.5995158104779305, -1.3502764159724256, None, None, None, 0.44544975109250584, -1.3499293895391937, None, None, None,
        None, None, None,
    ),
    (  # 6264
        0.5995158104779305, 0.7218585979592756, None, None, None, 0.44544975109250584, -1.3499293895391937, None, None, None,
        None, None, None,
    ),
)  # fmt: skip
HAND_LADDER = (  # c0 at weekly row 2736, newest first: (how many of the 57 rows, c0's close, PF_XBTUSD's close)
    (2, 102.75, 88.0), (2, 102.75, 91.0), (3, 102.75, 96.0), (4, 102.75, 100.0), (3, 101.25, 100.0), (4, 100.25, 100.0),
    (3, 98.25, 100.0), (11, 96.75, 100.0), (3, 98.25, 100.0), (11, 99.25, 100.0), (3, 100.25, 100.0), (5, 100.75, 100.0),
    (2, 101.25, 100.0), (1, 101.5, 100.0),
)  # fmt: skip
HAND_Q = (  # c0's q at weekly row 2736, newest first: (how many of the 57 rows, q)
    (2, 0.15496203889813742), (2, 0.12143934685949453), (3, 0.06795066190850818), (4, 0.02712866738825248),
    (3, 0.012422519998557036), (4, 0.0024968801985867373), (3, -0.017654935238721414), (11, -0.03303985407820065),
    (3, -0.017654935238721414), (11, -0.0075282664207918515), (3, 0.0024968801985867373), (5, 0.007472014838700858),
    (2, 0.012422519998557036), (1, 0.014888612493749953),
)  # fmt: skip
HAND_D = {  # c0's d at weekly row 2736, by j; the 43 others are exactly 0.0
    2: 0.03352269203864289, 4: 0.053488684950986354, 7: 0.0408219945202557, 11: 0.014706147389695445,
    14: 0.009925639799970298, 18: 0.02015181543730815, 21: 0.015384918839479234, 32: -0.015384918839479234,
    35: -0.010126668817929563, 46: -0.010025146619378589, 49: -0.0049751346401141205, 54: -0.004950505159856178,
    56: -0.0024660924951929175,
}  # fmt: skip
HAND_S, HAND_Z_2736 = 0.011081145813108902, 1.6891844278178556
HAND_STATES = (
    "0000000000000",  # 720
    "0000000000000",  # 888
    "0000000000000",  # 1056
    "0000000000000",  # 1224
    "+-00++0+-0000",  # 1392
    "+-00++0+-0000",  # 1560
    "0-00++0+-0+00",  # 1728
    "0+00++0+-0+00",  # 1896
    "-+00-+0+-0+00",  # 2064
    "-+00-+++-0+00",  # 2232
    "-+00-+++-0+00",  # 2400
    "0+00-+++-0+00",  # 2568
    "+++++++++++0+",  # 2736
    "+++++0+++++0+",  # 2904
    "+++++0++0++0+",  # 3072
    "+++++0+0-++0+",  # 3240
    "+++++0+--++0+",  # 3408
    "+++++00--++0+",  # 3576
    "+++++00--++0+",  # 3744
    "+++++00--++0+",  # 3912
    "0000000--0000",  # 4080
    "0000000--000-",  # 4248
    "+0000-0--000-",  # 4416
    "0000000000000",  # 4584
    "0000000000000",  # 4752
    "0000000000000",  # 4920
    "0000000000000",  # 5088
    "0000000000000",  # 5256
    "0000000000000",  # 5424
    "0000000000000",  # 5592
    "0000000000000",  # 5760
    "+-0000-000000",  # 5928
    "+-0000-000000",  # 6096
    "+00000-000000",  # 6264
)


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


def test_the_measures_by_hand():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        got = m2_band.measure(m2_band.inputs(hand())["close"], m2_band.grid(720, 6312), 11)
    assert (got.q.shape, got.d.shape, got.s.shape, got.z.shape) == ((34, 57, 13), (34, 56, 13), (34, 13), (34, 13))
    there = np.array([[value is not None for value in row] for row in HAND_Z])
    typed = np.array([[np.nan if value is None else value for value in row] for row in HAND_Z])
    assert there.shape == (34, 13)
    assert got.defined.dtype == np.bool_
    assert got.defined.tolist() == there.tolist()
    assert np.isnan(got.z[~got.defined]).all()
    np.testing.assert_allclose(got.z[there], typed[there], rtol=1e-12, atol=0.0)
    for mark in (1.0, -1.0, 0.0):
        assert (np.abs(typed[there] - mark) >= 0.1).all()

    q = [value for count, value in HAND_Q for _ in range(count)]
    d = [HAND_D.get(j, 0.0) for j in range(1, 57)]
    assert (len(q), len(d)) == (57, 56)
    np.testing.assert_allclose(got.q[12, :, 0], q, rtol=1e-12, atol=0.0)
    np.testing.assert_allclose(got.d[12, :, 0], d, rtol=1e-12, atol=0.0)
    np.testing.assert_allclose(q, [math.log(c) - math.log(b) for count, c, b in HAND_LADDER for _ in range(count)], rtol=1e-12)
    np.testing.assert_allclose(d, [q[j - 1] - q[j] for j in range(1, 57)], rtol=1e-12)
    assert sorted(HAND_D) == [2, 4, 7, 11, 14, 18, 21, 32, 35, 46, 49, 54, 56]
    assert all(HAND_D.values())
    assert (np.flatnonzero(got.d[12, :, 0]) + 1).tolist() == sorted(HAND_D)
    np.testing.assert_allclose(got.s[12, 0], HAND_S, rtol=1e-12)
    np.testing.assert_allclose(got.z[12, 0], HAND_Z_2736, rtol=1e-12)
    assert HAND_Z_2736 == HAND_Z[12][0]


def test_the_seven_values_in_the_three_states():
    assert np.nextafter(1.0, 2.0) == 1.0000000000000002
    assert np.nextafter(0.0, 1.0) == 5e-324
    for value, after in (
        (1.0, [1, 0, 0]),
        (-1.0, [0, 0, -1]),
        (0.0, [1, 0, -1]),
        (1.0000000000000002, [1, 1, 1]),
        (-1.0000000000000002, [-1, -1, -1]),
        (5e-324, [1, 0, 0]),
        (-5e-324, [0, 0, -1]),
    ):
        got = m2_band.step(np.array([1, 0, -1]), np.full(3, value), np.ones(3, dtype=bool))
        assert got.dtype == np.int64
        assert got.tolist() == after

    got = m2_band.step(np.array([1, 0, -1]), np.array([5.0, np.nan, -5.0]), np.zeros(3, dtype=bool))
    assert got.dtype == np.int64
    assert got.tolist() == [0, 0, 0]


def test_the_states_by_hand():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        got = m2_band.states(m2_band.inputs(hand())["close"], m2_band.grid(720, 6312), 11)
    assert got.shape == (34, 13)
    assert got.dtype == np.int64
    assert got.tolist() == [[{"+": 1, "0": 0, "-": -1}[state] for state in row] for row in HAND_STATES]
    assert not got[:, 11].any()


@pytest.mark.parametrize("cell", [np.inf, 0.0], ids=["infinite", "zero"])
def test_a_close_that_is_not_there_sends_a_side_to_nothing(cell):
    close = m2_band.inputs(hand())["close"].copy()
    close[2879, 1] = cell
    rows = m2_band.grid(720, 6312)
    assert rows[13] - 1 - 24 == 2879
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        got = m2_band.measure(close, rows, 11)
        after = m2_band.states(close, rows, 11)
    assert not got.defined[13, 1]
    assert after[13, 1] == 0
    assert HAND_STATES[12][1] == HAND_STATES[13][1] == "+"
    assert got.defined[12, 1]


def test_a_coin_in_step_with_btc_by_other_closes():
    path = 100.0 * np.exp(np.cumsum(np.random.default_rng(5).normal(0.0, 0.02, 1370)))
    close = np.column_stack([2.0 * path, path, path])
    assert close.shape == (1370, 3)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        got = m2_band.measure(close, np.array([1368]), 2)
    assert got.defined[0, 0]
    assert not got.defined[0, 1]
    assert got.s[0, 1] == 0.0


def test_blanked_closes_give_no_measure():
    close = np.full((6312, 13), np.nan)
    rows = m2_band.grid(720, 6312)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        got = m2_band.measure(close, rows, 11)
        after = m2_band.states(close, rows, 11)
    assert not got.defined.any()
    assert after.shape == (34, 13)
    assert not after.any()
