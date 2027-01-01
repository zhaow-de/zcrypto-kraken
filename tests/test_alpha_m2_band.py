from __future__ import annotations

import math
import warnings
from collections.abc import Callable, Iterator, Mapping
from functools import partial

import numpy as np
import pytest

from cli.alpha import m2_band, perp_book, perp_lines, perp_list
from cli.alpha.perp_list import Panel, Refusal
from cli.registry.record import validate_metrics
from tests.funding_read_fixtures import REAL_HOUR0, names
from tests.m2_band_fixtures import hand, late
from tests.m2_hedge_fixtures import together
from tests.m2_sign_fixtures import redrawn, walks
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
HAND_COUNTS = (
    (True, 9, 0, 0),  # 720
    (True, 9, 0, 0),  # 888
    (True, 9, 0, 0),  # 1056
    (True, 9, 0, 0),  # 1224
    (True, 9, 4, 2),  # 1392
    (False, 10, 4, 2),  # 1560
    (False, 10, 3, 2),  # 1728
    (False, 10, 4, 1),  # 1896
    (False, 10, 3, 3),  # 2064
    (True, 11, 5, 3),  # 2232
    (True, 11, 5, 3),  # 2400
    (True, 11, 5, 2),  # 2568
    (True, 11, 11, 0),  # 2736
    (True, 9, 8, 0),  # 2904
    (True, 8, 6, 0),  # 3072
    (True, 7, 5, 1),  # 3240
    (True, 7, 5, 1),  # 3408
    (True, 7, 4, 1),  # 3576
    (False, 8, 4, 2),  # 3648
    (False, 8, 4, 2),  # 3744
    (False, 8, 4, 2),  # 3912
    (False, 8, 0, 2),  # 4080
    (False, 8, 0, 2),  # 4248
    (True, 9, 1, 4),  # 4416
    (True, 9, 0, 0),  # 4584
    (True, 9, 0, 0),  # 4752
    (True, 9, 0, 0),  # 4920
    (True, 9, 0, 0),  # 5088
    (True, 9, 0, 0),  # 5256
    (True, 9, 0, 0),  # 5424
    (True, 9, 0, 0),  # 5592
    (True, 9, 0, 0),  # 5760
    (True, 9, 1, 2),  # 5928
    (False, 9, 1, 2),  # 6096
    (False, 9, 1, 1),  # 6264
)
HAND_WEIGHTS = (
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, (0 - 0) / 9, 0.0),  # 720
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, (0 - 0) / 9, 0.0),  # 888
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, (0 - 0) / 9, 0.0),  # 1056
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, (0 - 0) / 9, 0.0),  # 1224
    (1 / 9, -1 / 9, 0.0, 0.0, 1 / 9, 1 / 9, 0.0, 1 / 9, -1 / 9, 0.0, 0.0, (2 - 4) / 9, 0.0),  # 1392
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),  # 1560
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),  # 1728
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),  # 1896
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),  # 2064
    (-1 / 11, 1 / 11, 0.0, 0.0, -1 / 11, 1 / 11, 1 / 11, 1 / 11, -1 / 11, 0.0, 1 / 11, (3 - 5) / 11, 0.0),  # 2232
    (-1 / 11, 1 / 11, 0.0, 0.0, -1 / 11, 1 / 11, 1 / 11, 1 / 11, -1 / 11, 0.0, 1 / 11, (3 - 5) / 11, 0.0),  # 2400
    (0.0, 1 / 11, 0.0, 0.0, -1 / 11, 1 / 11, 1 / 11, 1 / 11, -1 / 11, 0.0, 1 / 11, (2 - 5) / 11, 0.0),  # 2568
    (1 / 11, 1 / 11, 1 / 11, 1 / 11, 1 / 11, 1 / 11, 1 / 11, 1 / 11, 1 / 11, 1 / 11, 1 / 11, (0 - 11) / 11, 0.0),  # 2736
    (1 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 9, 0.0, 1 / 9, 0.0, 1 / 9, 0.0, 1 / 9, (0 - 8) / 9, 0.0),  # 2904
    (1 / 8, 1 / 8, 0.0, 1 / 8, 1 / 8, 0.0, 1 / 8, 0.0, 0.0, 0.0, 1 / 8, (0 - 6) / 8, 0.0),  # 3072
    (1 / 7, 1 / 7, 0.0, 0.0, 1 / 7, 0.0, 1 / 7, 0.0, -1 / 7, 0.0, 1 / 7, (1 - 5) / 7, 0.0),  # 3240
    (1 / 7, 1 / 7, 0.0, 0.0, 1 / 7, 0.0, 1 / 7, 0.0, -1 / 7, 0.0, 1 / 7, (1 - 5) / 7, 0.0),  # 3408
    (1 / 7, 1 / 7, 0.0, 0.0, 1 / 7, 0.0, 0.0, 0.0, -1 / 7, 0.0, 1 / 7, (1 - 4) / 7, 0.0),  # 3576
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),  # 3648
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),  # 3744
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),  # 3912
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),  # 4080
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),  # 4248
    (1 / 9, 0.0, 0.0, 0.0, 0.0, -1 / 9, 0.0, -1 / 9, -1 / 9, 0.0, 0.0, (4 - 1) / 9, -1 / 9),  # 4416
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, (0 - 0) / 9, 0.0),  # 4584
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, (0 - 0) / 9, 0.0),  # 4752
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, (0 - 0) / 9, 0.0),  # 4920
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, (0 - 0) / 9, 0.0),  # 5088
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, (0 - 0) / 9, 0.0),  # 5256
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, (0 - 0) / 9, 0.0),  # 5424
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, (0 - 0) / 9, 0.0),  # 5592
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, (0 - 0) / 9, 0.0),  # 5760
    (1 / 9, -1 / 9, 0.0, 0.0, 0.0, 0.0, -1 / 9, 0.0, 0.0, 0.0, 0.0, (2 - 1) / 9, 0.0),  # 5928
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),  # 6096
    (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),  # 6264
)


_AT_WEEK = [*range(18), 17, *range(18, 34)]  # a decision's row of HAND_STATES: 3648 has the states 3576 left


def _cut(panel: Panel, hours: int) -> Panel:
    """`panel` with every hourly array cut to its first `hours` rows."""
    return panel._replace(**{name: getattr(panel, name)[:hours] for name in _HOURLY})


def _typed(week: int) -> list[int]:
    """Row `week` of `HAND_STATES` as numbers."""
    return [{"+": 1, "0": 0, "-": -1}[state] for state in HAND_STATES[week]]


def _marks(state: np.ndarray) -> str:
    """A row of states as a string of `+`, `-` and `0`."""
    return "".join({1: "+", 0: "0", -1: "-"}[value] for value in state.tolist())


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


def test_the_weights_by_hand():
    given, at = m2_band.inputs(hand()), m2_band.decisions(hand())
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        got = m2_band.rule(11, 720)(given, at)
        seen = m2_band.faced(given, at, 11, 720)
    assert (len(HAND_WEIGHTS), len(HAND_COUNTS)) == (35, 35)
    assert got.shape == (35, 13)
    assert got.dtype == np.float64
    assert np.isfinite(got).all()
    assert got.tolist() == [list(row) for row in HAND_WEIGHTS]

    assert (seen.stands.dtype, seen.counted.dtype, seen.measured.dtype) == (np.bool_, np.bool_, np.bool_)
    assert (seen.n.dtype, seen.state.dtype, seen.before.dtype) == (np.int64, np.int64, np.int64)
    n_long = (seen.counted & (seen.state > 0)).sum(axis=1)
    n_short = (seen.counted & (seen.state < 0)).sum(axis=1)
    counts = zip(seen.stands.tolist(), seen.n.tolist(), n_long.tolist(), n_short.tolist(), strict=True)
    assert list(counts) == list(HAND_COUNTS)
    assert seen.n.tolist() == seen.counted.sum(axis=1).tolist()
    assert not seen.counted[:, 11].any()
    assert len(_AT_WEEK) == 35
    assert seen.state.tolist() == [_typed(week) for week in _AT_WEEK]
    assert seen.before.tolist() == [_typed(week - 1) if week else [0] * 13 for week in _AT_WEEK]
    assert seen.measured.tolist() == [[value is not None for value in HAND_Z[week]] for week in _AT_WEEK]


def test_the_state_is_rebuilt_inside_every_call():
    plain = m2_band.rule(11, 720)
    given, at = m2_band.inputs(hand()), m2_band.decisions(hand())
    other = m2_band.inputs(redrawn(hand(), 2904, 7))
    typed = [list(row) for row in HAND_WEIGHTS]

    there = plain(other, at).tolist()
    assert there != typed
    first = plain(given, at).tolist()
    assert first == typed
    assert plain(given, at).tolist() == first
    assert plain(other, at).tolist() == there

    for i in range(35):
        assert plain(given, at[i : i + 1]).tolist() == [typed[i]]
        assert m2_band.faced(given, at[i : i + 1], 11, 720).state.tolist() == [_typed(_AT_WEEK[i])]
    assert plain(given, at[10:]).tolist() == typed[10:]
    gap = [3, 9, 12, 20, 22]
    assert plain(given, at[gap]).tolist() == [typed[i] for i in gap]

    lp = late()
    assert m2_band.column(lp) == 11
    assert m2_band.first_row(lp) == 1416
    late_given, late_at = m2_band.inputs(lp), m2_band.decisions(lp)
    assert (len(late_at), int(late_at[0])) == (29, 1416)
    c0 = m2_band.measure(late_given["close"], late_at[:1], 11)
    assert c0.defined[0, 0]
    assert 0.0 < c0.z[0, 0] < 1.0
    assert HAND_STATES[-1][0] == "+"
    for _ in range(2):
        seen = m2_band.faced(late_given, late_at, 11, 1416)
        assert _marks(seen.state[0]) == "0-00++0+-0000"
        assert _marks(seen.state[-1]) == "+-0000-000000"


def test_the_cold_start():
    given, at = m2_band.inputs(hand()), m2_band.decisions(hand())
    rows = m2_band.grid(720, 6312)
    got = m2_band.measure(given["close"], rows, 11)
    after = m2_band.states(given["close"], rows, 11)
    weights = m2_band.rule(11, 720)(given, at)
    seen = m2_band.faced(given, at, 11, 720)
    assert rows[:5].tolist() == at[:5].tolist() == [720, 888, 1056, 1224, 1392]
    assert (rows[:5] - 1 - 1344).tolist() == [-625, -457, -289, -121, 47]
    assert not got.defined[:4].any()
    assert not after[:4].any()
    assert not seen.state[:4].any()
    assert (weights[:4] == 0.0).all()
    assert [stands for stands, *_ in HAND_COUNTS[:4]] == [True] * 4

    above = [column for column, z in enumerate(HAND_Z[4]) if z is not None and z > 1.0]
    below = [column for column, z in enumerate(HAND_Z[4]) if z is not None and z < -1.0]
    assert (above, below) == ([0, 4, 5, 7], [1, 8])
    for state in (after[4], seen.state[4]):
        assert np.flatnonzero(state == 1).tolist() == above
        assert np.flatnonzero(state == -1).tolist() == below
    assert got.defined[4, 2]
    assert HAND_Z[4][2] == -0.44533342464415004
    assert after[4, 2] == 0

    panel = walks(0, coins=11)
    drawn = m2_band.inputs(panel)
    assert drawn["close"].shape == (21_936, 12)
    assert m2_band.first_row(panel) == 768
    rows = m2_band.grid(768, 21_936)
    assert rows[:5].tolist() == m2_band.decisions(panel)[:5].tolist() == [768, 936, 1104, 1272, 1440]
    got = m2_band.measure(drawn["close"], rows, 11)
    after = m2_band.states(drawn["close"], rows, 11)
    assert not got.defined[:4].any()
    assert not after[:4].any()
    assert got.defined[4, :11].all()
    banded = np.where(got.z[4] > 1.0, 1, np.where(got.z[4] < -1.0, -1, 0))
    assert not got.defined[4, 11]
    assert banded[11] == 0
    assert after[4].tolist() == banded.tolist()
    assert after[4].tolist() == [0, 1, 0, 0, 0, 0, -1, 0, 1, -1, 1, 0]
    weights = m2_band.rule(11, 768)(drawn, m2_band.decisions(panel))
    assert (weights[:4] == 0.0).all()
    assert weights[4].any()


def test_blanked_rows_give_nothing():
    shape = (6312, 13)
    given = {"close": np.full(shape, np.nan), "listed": np.zeros(shape, dtype=bool), "standing": np.zeros(shape, dtype=bool)}
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        got = m2_band.rule(11, 720)(given, m2_band.decisions(hand()))
    assert got.shape == (35, 13)
    assert (got == 0.0).all()


@pytest.mark.parametrize("n", [9, 26, 39])
def test_a_row_at_the_panels_width(n):
    shape = (1370, 345)
    coins = np.arange(n) * 8 + 3
    assert 200 not in coins
    assert coins[-1] < 345
    listed = np.zeros(shape, dtype=bool)
    listed[1367, [*coins, 200]] = True
    plain = m2_band.rule(200, 1368)
    for (sooner, later), side in (((101.0, 103.0), 1), ((99.0, 97.0), -1)):
        close = np.full(shape, 100.0)
        close[1200:, coins] = sooner
        close[1296:, coins] = later
        given = {"close": close, "listed": listed, "standing": np.ones(shape, dtype=bool)}
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            got = plain(given, np.array([1368]))
        assert got.shape == (1, 345)
        typed = [0.0] * 345
        for column in coins:
            typed[column] = side / n
        typed[200] = float(-side)
        assert got[0].tolist() == typed


def test_a_book_with_no_counted_coin_does_not_stand():
    shape = (1370, 12)
    close = np.full(shape, 100.0)
    close[1200:, :11] = 101.0
    close[1296:, :11] = 103.0
    listed = np.zeros(shape, dtype=bool)
    listed[1367] = True
    gone = np.ones(shape, dtype=bool)
    gone[1367, :11] = False
    at = np.array([1368])
    plain = m2_band.rule(11, 1368)

    given = {"close": close, "listed": listed, "standing": gone}
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        seen = m2_band.faced(given, at, 11, 1368)
        got = plain(given, at)
    assert seen.stands.tolist() == [False]
    assert seen.n.tolist() == [0]
    assert not seen.counted.any()
    assert seen.state.tolist() == [[*[1] * 11, 0]]
    assert got.tolist() == [[0.0] * 12]

    given = {"close": close, "listed": listed, "standing": np.ones(shape, dtype=bool)}
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        seen = m2_band.faced(given, at, 11, 1368)
        got = plain(given, at)
    assert seen.stands.tolist() == [True]
    assert seen.n.tolist() == [11]
    assert seen.state.tolist() == [[*[1] * 11, 0]]
    assert got.tolist() == [[*[1 / 11] * 11, -1.0]]


def test_the_rule_passes_the_gate_with_every_decision_probed():
    panel = walks(0, coins=11)
    assert (m2_band.column(panel), m2_band.first_row(panel)) == (11, 768)
    given, at = m2_band.inputs(panel), m2_band.decisions(panel)
    made = m2_band.book(panel, m2_band.rule(m2_band.column(panel), m2_band.first_row(panel)))
    assert made.at.shape == (126,)
    assert np.array_equal(made.at, at)
    assert made.weights.shape == (126, 12)
    assert np.array_equal(made.weights, m2_band.rule(11, 768)(given, at))
    assert isinstance(made.seen, m2_band.Faced)
    for got, want in zip(made.seen, m2_band.faced(given, at, 11, 768), strict=True):
        assert got.dtype == want.dtype
        assert np.array_equal(got, want)
    assert made.seen.stands.tolist() == [True] * 126
    assert made.seen.n.tolist() == [11] * 126
    assert [array.shape for array in made.result] == [(21_936, 12)] * 4

    made = m2_band.book(hand(), m2_band.rule(11, 720))
    assert made.weights.tolist() == [list(row) for row in HAND_WEIGHTS]

    probed = []

    def watched(arrays: Mapping[str, np.ndarray], rows: np.ndarray) -> np.ndarray:
        probed.extend(np.flatnonzero(np.isnan(arrays["close"]).all(axis=1))[:1].tolist())
        return m2_band.rule(11, 720)(arrays, rows)

    m2_band.book(hand(), watched)
    assert probed == _DECISIONS


def _a_row_late(plain: perp_book.Rule, name: str) -> perp_book.Rule:
    """A copy of the rule `plain` that reads the array `name` at row `a` where `plain` reads it at row `a - 1`."""

    def copy(given: Mapping[str, np.ndarray], at: np.ndarray) -> np.ndarray:
        x = given[name]
        return plain({**given, name: np.vstack([x[1:], x[-1:]])}, at)

    return copy


@pytest.mark.parametrize(("build", "row"), [(partial(walks, 0, coins=11), 1440), (hand, 1392)], ids=["walks", "hand"])
@pytest.mark.parametrize("name", ["close", "listed", "standing"])
def test_a_copy_that_reads_a_row_too_far_is_caught(name: str, build: Callable[[], Panel], row: int):
    panel = build()
    copy = _a_row_late(m2_band.rule(m2_band.column(panel), m2_band.first_row(panel)), name)
    with pytest.raises(perp_book.LookAhead, match=f"^the rule reads row {row} or a later one to decide at row {row}: "):
        m2_band.book(panel, copy)


def test_a_copy_that_reads_ahead_at_one_decision_is_caught_by_the_entry():
    panel = walks(0, coins=11)
    given, at = m2_band.inputs(panel), m2_band.decisions(panel)
    plain = m2_band.rule(m2_band.column(panel), m2_band.first_row(panel))
    ahead = _a_row_late(plain, "close")

    def copy(arrays: Mapping[str, np.ndarray], rows: np.ndarray) -> np.ndarray:
        out = plain(arrays, rows)
        out[6] = ahead(arrays, rows)[6]
        return out

    assert len(at) == 126
    assert 6 not in np.unique(np.linspace(125, 0, 24).round().astype(int)).tolist()
    assert (plain(given, at)[6] != 0.0).any()
    perp_book.simulate(panel, copy, given, at)
    with pytest.raises(perp_book.LookAhead, match="^the rule reads row 1776 or a later one to decide at row 1776: "):
        m2_band.book(panel, copy)


def moved(
    states_of: Callable[[Mapping[str, np.ndarray]], np.ndarray], given: Mapping[str, np.ndarray], rows: np.ndarray
) -> list[int]:
    """The rows of `rows`, the weekly rows in order, at which `states_of` gives a state after the row, of any contract, on a
    copy of `given` blanked from that row on, `close` NaN and `listed` and `standing` false, other than the one it gives
    on `given`."""
    whole = states_of(given)
    out = []
    for week, row in enumerate(rows.tolist()):
        blanked = {name: array.copy() for name, array in given.items()}
        blanked["close"][row:] = np.nan
        blanked["listed"][row:] = False
        blanked["standing"][row:] = False
        if not np.array_equal(states_of(blanked)[week], whole[week]):
            out.append(row)
    return out


def _own(g: Mapping[str, np.ndarray], first: int, btc: int) -> np.ndarray:
    """The module's `states` after each weekly row of the arrays `g`."""
    return m2_band.states(g["close"], m2_band.grid(first, len(g["close"])), btc)


def _ruled(g: Mapping[str, np.ndarray], first: int, btc: int) -> np.ndarray:
    """The states the rule returns on the arrays `g`, a decision at every weekly row."""
    return m2_band.faced(g, m2_band.grid(first, len(g["close"])), btc, first).state


def test_the_state_is_held_where_the_gate_is_blind():
    for panel, first, idle in ((hand(), 720, 10), (redrawn(hand(), 2904, 7), 720, 20), (walks(0, coins=11), 768, 0)):
        assert (m2_band.column(panel), m2_band.first_row(panel)) == (11, first)
        given, rows = m2_band.inputs(panel), m2_band.grid(first, len(panel.usd))
        assert int((~m2_band.faced(given, rows, 11, first).stands).sum()) == idle
        assert moved(partial(_own, first=first, btc=11), given, rows) == []
        assert moved(partial(_ruled, first=first, btc=11), given, rows) == []

    def blind(g: Mapping[str, np.ndarray]) -> np.ndarray:
        rows = m2_band.grid(720, len(g["close"]))
        true = m2_band.measure(g["close"], rows, 11)
        ahead = m2_band.measure(np.vstack([g["close"][1:], g["close"][-1:]]), rows, 11)
        stands = m2_band.faced(g, rows, 11, 720).stands[:, None]
        z, defined = np.where(stands, true.z, ahead.z), np.where(stands, true.defined, ahead.defined)
        state = np.zeros(g["close"].shape[1], dtype=np.int64)
        after = np.empty(z.shape, dtype=np.int64)
        for week in range(len(rows)):
            state = m2_band.step(state, z[week], defined[week])
            after[week] = state
        return after

    def copy(g: Mapping[str, np.ndarray], at: np.ndarray) -> np.ndarray:
        rows = m2_band.grid(720, len(g["close"]))
        after = blind(g)
        state = np.vstack([np.zeros_like(after[:1]), after])[np.searchsorted(rows, at, side="right")]
        return m2_band.asked(m2_band.faced(g, at, 11, 720)._replace(state=state), 11)

    m2_band.book(hand(), copy)
    unseen = [row for row, (stands, *_) in zip(_DECISIONS, HAND_COUNTS, strict=True) if not stands and row != 3648]
    assert unseen == [1560, 1728, 1896, 2064, 3744, 3912, 4080, 4248, 6096, 6264]
    assert moved(blind, m2_band.inputs(hand()), m2_band.grid(720, 6312)) == unseen


@pytest.mark.parametrize("cut", [2904, 3240, 3647, 3648, 3744])
def test_nothing_at_or_after_a_cut_moves_what_was_set_before_it(cut: int):
    p = hand()
    q = redrawn(p, cut, 7)
    d_p, d_q = m2_band.decisions(p), m2_band.decisions(q)
    rows = m2_band.grid(720, 6312)
    given_p, given_q = m2_band.inputs(p), m2_band.inputs(q)
    s_p, s_q = m2_band.states(given_p["close"], rows, 11), m2_band.states(given_q["close"], rows, 11)
    f_p, f_q = m2_band.faced(given_p, rows, 11, 720).state, m2_band.faced(given_q, rows, 11, 720).state

    redrew = q.closed != p.closed
    assert redrew.any()
    assert (p.closed[redrew] > cut).all()
    assert int(q.closed[4]) == (3648 if cut >= 3648 else 3696)
    after = d_p[d_p >= cut]
    assert not np.array_equal(perp_list.listed(q, after), perp_list.listed(p, after))
    assert perp_list.month_list(p, 4368).sum() == 10
    assert perp_list.month_list(q, 4368).sum() < 10
    assert 4368 in d_q.tolist()
    assert 4368 not in d_p.tolist()
    assert not np.array_equal(s_p[rows > cut], s_q[rows > cut])
    assert not np.array_equal(f_p[rows > cut], f_q[rows > cut])

    for name in ("close", "listed", "standing"):
        assert np.array_equal(given_p[name][:cut], given_q[name][:cut], equal_nan=True), name
    assert np.array_equal(d_p[d_p <= cut], d_q[d_q <= cut], equal_nan=True)
    assert m2_band.first_row(p) == m2_band.first_row(q) == 720
    assert np.array_equal(s_p[rows <= cut], s_q[rows <= cut], equal_nan=True)
    assert np.array_equal(f_p[rows <= cut], f_q[rows <= cut], equal_nan=True)
    weigh = m2_band.rule(11, 720)
    before = weigh(given_p, d_p)[d_p <= cut]
    assert np.array_equal(before, weigh(given_q, d_q)[d_q <= cut], equal_nan=True)
    assert (before != 0.0).any()


def test_the_short_month_and_the_month_without_the_yardstick_through_the_book():
    made = m2_band.book(hand(), m2_band.rule(11, 720))
    traded, funding = made.result.traded, made.result.funding
    assert made.weights.tolist() == [list(row) for row in HAND_WEIGHTS]
    assert np.flatnonzero((traded != 0.0).any(axis=1)).tolist() == [
        1392, 1560, 2232, 2400, 2568, 2736, 2904, 3072, 3168, 3240, 3576, 3648, 4416, 4584, 5928, 6096,
    ]  # fmt: skip

    assert np.flatnonzero(traded[3648] > 0.0).tolist() == [0, 1, 4, 8, 10, 11]
    assert np.flatnonzero(funding[3647] != 0.0).tolist() == [0, 1, 4, 8, 10, 11]
    assert not (traded[3649:4416] != 0.0).any()
    assert not (funding[3649:4416] != 0.0).any()
    assert np.flatnonzero(traded[4416] > 0.0).tolist() == [0, 5, 7, 8, 11, 12]

    assert not (traded[1464] != 0.0).any()
    assert np.flatnonzero(funding[1559] != 0.0).tolist() == [0, 1, 4, 5, 7, 8, 11]
    assert np.flatnonzero(traded[1560] > 0.0).tolist() == [0, 1, 4, 5, 7, 8, 11]
    assert not (funding[1561:2232] != 0.0).any()

    assert np.flatnonzero(traded[3168] > 0.0).tolist() == [3]

    assert np.flatnonzero(traded[6096] > 0.0).tolist() == [0, 1, 6, 11]
    assert not (traded[6097:] != 0.0).any()


def test_the_lines_are_the_recipes():
    panel = walks(0, coins=11)
    made = m2_band.book(panel, m2_band.rule(11, 768))
    cut = m2_band.tables(panel, made.result)
    assert [len(array) for array in cut] == [882] * 4
    assert cut.net.shape == cut.stressed.shape == (882, 12)
    assert cut.days[0] == np.datetime64("2023-11-01")
    assert cut.days[-1] == np.datetime64("2026-03-31")

    result = made.result
    net = perp_book.daily(perp_book.net(result, fee=5e-4), panel.hour0)
    stressed = perp_book.daily(perp_book.net(result, fee=5e-4, stress=1.5), panel.hour0)
    days = np.datetime64(panel.hour0 // 24, "D") + np.arange(len(net)).astype("timedelta64[D]")
    market = perp_lines.market_days(perp_book.fills(panel)[:, panel.contracts.index("PF_XBTUSD")], panel.hour0)
    first = 768 // 24
    net, stressed, days, market = net[first:], stressed[first:], days[first:], market[first:]
    plain = perp_lines.read(net, stressed, days, market)
    under = perp_lines.read(stressed, stressed, days, market)

    got = m2_band.lines(cut)
    assert got == (plain, under)
    assert got[0].t != got[1].t


@pytest.mark.parametrize("build", [walks, together])
def test_a_planted_pattern_is_found(build: Callable[[int, float], Panel]):
    panel = build(0, 3.0)
    made = m2_band.book(panel, m2_band.rule(m2_band.column(panel), m2_band.first_row(panel)))
    plain, _ = m2_band.lines(m2_band.tables(panel, made.result))
    assert plain.t > perp_lines.T_MARK
    assert plain.ahead is True
    assert m2_band.verdict({"ahead": int(plain.ahead)}) == "park"


@pytest.mark.parametrize("seed", range(5))
def test_a_null_reads_near_zero(seed: int):
    panel = walks(seed)
    made = m2_band.book(panel, m2_band.rule(m2_band.column(panel), m2_band.first_row(panel)))
    assert abs(perp_lines.t_stats(perp_book.daily(made.result.price, panel.hour0).sum(axis=1))[1]) < 3
    plain, under = m2_band.lines(m2_band.tables(panel, made.result))
    assert plain.net < made.result.price.sum()
    assert under.net < plain.net


def test_each_arm_from_typed_metrics():
    assert m2_band.verdict({"ahead": 1}) == "park"
    assert m2_band.verdict({"ahead": 0}) == "reject"


_SPANS = ("window", "2023", "2024", "2025", "2026")
_PARTS = ("price", "fee", "crossing", "funding")
_TRADED = ("coins_per_year", "btc_per_year", "unrecorded_share")
_WHOLE = ("count", "not_standing", "no_side")
_MEANS = (
    "n_mean", "sided_mean", "n_long_mean", "n_short_mean", "undefined_mean", "btc_weight_mean", "btc_size_mean",
    "btc_short_share", "btc_zero_share", "state_changes_per_year",
)  # fmt: skip


def _near(got: float, typed: float) -> bool:
    return abs(got - typed) <= 1e-12


def test_the_parts_and_the_traded_of_a_typed_result():
    panel = flat_panel(days=914, names=(*names(2), "PF_XBTUSD"), hour0=REAL_HOUR0)
    panel.cost10[3000, 1] = np.nan
    assert m2_band.first_row(panel) == 768
    assert 914 - 768 // 24 == 882
    days = np.datetime64(REAL_HOUR0 // 24, "D") + (np.array([800, 3000, 12000, 20000]) // 24).astype("timedelta64[D]")
    assert days.astype("datetime64[Y]").astype(str).tolist() == ["2023", "2024", "2025", "2026"]

    price, funding, traded, crossing = (np.zeros((21_936, 3)) for _ in range(4))
    price[800, 0], price[800, 2] = 0.01, -0.004
    price[3000, 1], price[3000, 2] = 0.02, 0.006
    price[12000, 0], price[20000, 2] = -0.03, 0.05
    traded[800, 0], traded[800, 2], traded[3000, 1], traded[12000, 2] = 0.2, 0.6, 0.4, 0.8
    crossing[800, 0], crossing[3000, 2] = 0.0002, 0.0001
    funding[3000, 0], funding[12000, 2], funding[20000, 1] = 0.0003, -0.0002, 0.0004
    price[100, 0], crossing[100, 1], funding[100, 2] = 9.0, 7.0, 5.0  # before the cut: in no span
    result = perp_book.Result(price=price, funding=funding, traded=traded, crossing=crossing)

    typed = {  # a cell not named is 0.0
        "coins": {
            "2023": {"price": 0.01, "fee": 5e-4 * 0.2, "crossing": 0.0002},
            "2024": {"price": 0.02, "fee": 5e-4 * 0.4, "funding": 0.0003},
            "2025": {"price": -0.03},
            "2026": {"funding": 0.0004},
            "window": {"price": 0.0, "fee": 5e-4 * 0.6, "crossing": 0.0002, "funding": 0.0007},
        },
        "btc": {
            "2023": {"price": -0.004, "fee": 5e-4 * 0.6},
            "2024": {"price": 0.006, "crossing": 0.0001},
            "2025": {"fee": 5e-4 * 0.8, "funding": -0.0002},
            "2026": {"price": 0.05},
            "window": {"price": 0.052, "fee": 5e-4 * 1.4, "crossing": 0.0001, "funding": -0.0002},
        },
    }
    parts = m2_band.parts(panel, result)
    assert set(parts) == {"coins", "btc"}
    for group, spans in typed.items():
        assert set(parts[group]) == set(_SPANS) == set(spans), group
        for span, cells in spans.items():
            assert set(parts[group][span]) == set(_PARTS), (group, span)
            for name in _PARTS:
                assert _near(parts[group][span][name], cells.get(name, 0.0)), (group, span, name)

    got = m2_band.traded(panel, result)
    assert set(got) == set(_TRADED)
    assert _near(got["coins_per_year"], 0.6 / (882 / 365))
    assert _near(got["btc_per_year"], 1.4 / (882 / 365))
    assert _near(got["unrecorded_share"], 0.4 / 2.0)


def test_the_counts_by_hand():
    given, at = m2_band.inputs(hand()), m2_band.decisions(hand())
    seen = m2_band.faced(given, at, 11, 720)
    weights = m2_band.rule(11, 720)(given, at)
    stood = [(n, n_long, n_short) for stands, n, n_long, n_short in HAND_COUNTS if stands]
    assert (len(stood), *np.sum(stood, axis=0).tolist()) == (24, 217, 60, 19)
    assert [(n_long, n_short) for _, n_long, n_short in stood].count((0, 0)) == 12
    rows = [row for row, (stands, *_) in zip(_DECISIONS, HAND_COUNTS, strict=True) if stands]
    undefined = {720: 9, 888: 9, 1056: 9, 1224: 9, 1392: 2, 2232: 2, 2400: 3, 2568: 3, 2736: 0, 2904: 1, 3072: 1, 3240: 1}
    undefined |= {3408: 1, 3576: 2, 4416: 2, **dict.fromkeys(range(4584, 5761, 168), 9), 5928: 5}
    changes = {1392: 6, 2232: 1, 2568: 1, 2736: 6, 2904: 1, 3072: 1, 3240: 1, 3576: 1, 4416: 2, 4584: 5, 5928: 3}
    assert (sorted(undefined), sum(undefined.values()), sum(changes.values())) == (rows, 131, 28)
    assert (seen.counted & ~seen.measured).sum(axis=1)[seen.stands].tolist() == [undefined[row] for row in rows]
    changed = (seen.counted & (seen.state != seen.before)).sum(axis=1)[seen.stands]
    assert changed.tolist() == [changes.get(row, 0) for row in rows]

    got = m2_band.counts(seen, weights, 11, 233 / 365)
    assert [got[name] for name in _WHOLE] == [35, 11, 12]
    assert [type(got[name]) for name in _WHOLE] == [int] * 3
    typed = {
        "n_mean": 217 / 24,
        "sided_mean": 79 / 24,
        "n_long_mean": 60 / 24,
        "n_short_mean": 19 / 24,
        "undefined_mean": 131 / 24,
        "btc_weight_mean": (-2 / 9 - 2 / 11 - 2 / 11 - 3 / 11 - 1.0 - 8 / 9 - 6 / 8 - 4 / 7 - 4 / 7 - 3 / 7 + 3 / 9 + 1 / 9) / 24,
        "btc_size_mean": (2 / 9 + 2 / 11 + 2 / 11 + 3 / 11 + 1.0 + 8 / 9 + 6 / 8 + 4 / 7 + 4 / 7 + 3 / 7 + 3 / 9 + 1 / 9) / 24,
        "btc_short_share": 10 / 24,
        "btc_zero_share": 12 / 24,
        "state_changes_per_year": 28 / (233 / 365),
    }
    assert set(typed) == set(_MEANS)
    for name, value in typed.items():
        assert _near(got[name], value), name

    # A decision the by-hand panel does not hold: the book stands with a side and as many longs as shorts. On `hand()` the
    # twelve standing decisions without a side are the twelve at which PF_XBTUSD's weight is 0.0.
    one = m2_band.Faced(
        stands=np.array([True]),
        counted=np.array([[True, True, False]]),
        n=np.array([2]),
        state=np.array([[1, -1, 0]]),
        before=np.zeros((1, 3), dtype=np.int64),
        measured=np.array([[True, True, False]]),
    )
    assert m2_band.asked(one, 2).tolist() == [[1 / 2, -1 / 2, 0.0]]
    got = m2_band.counts(one, m2_band.asked(one, 2), 2, 1.0)
    assert (got["no_side"], got["btc_zero_share"], got["btc_short_share"]) == (0, 1.0, 0.0)


def test_the_parts_sum_to_the_net_and_fall_in_their_years():
    panel = walks(0, coins=11)
    made = m2_band.book(panel, m2_band.rule(11, 768))
    out = m2_band.read(panel)
    parts = out["parts"]
    whole = {name: parts["coins"]["window"][name] + parts["btc"]["window"][name] for name in _PARTS}
    assert _near(whole["price"] - whole["fee"] - whole["crossing"] - whole["funding"], out["net"])
    stressed = whole["price"] - 1.5 * (whole["fee"] + whole["crossing"]) - whole["funding"]
    assert _near(stressed, out["under_stress"]["net"])
    for group in ("coins", "btc"):
        for name in _PARTS:
            years = sum(parts[group][year][name] for year in ("2023", "2024", "2025", "2026"))
            assert _near(years, parts[group]["window"][name]), (group, name)
    assert _near(parts["coins"]["2024"]["price"], np.delete(made.result.price, 11, axis=1)[2232:11016].sum())
    assert _near(parts["btc"]["2024"]["price"], made.result.price[2232:11016, 11].sum())

    assert out["btc_column"]["net"] == float(m2_band.tables(panel, made.result).net.sum(axis=0)[11])
    assert out["traded"] == m2_band.traded(panel, made.result)
    assert out["decisions"] == m2_band.counts(made.seen, made.weights, 11, 882 / 365)


def test_the_yardsticks_column_against_line_4():
    days = np.datetime64("2024-01-01", "D") + np.arange(366).astype("timedelta64[D]")
    market = np.where(np.arange(366) % 2 == 0, 0.01, -0.01)
    net = np.tile([0.0002, -0.0001, 0.0003], (366, 1))
    net[5, 2] = 0.0103

    def both(table: np.ndarray) -> tuple[dict[str, int | float], perp_lines.Lines]:
        return m2_band.btc_column(table, 2), perp_lines.read(table, table, days, market)

    got, lines = both(net)
    assert _near(got["net"], 365 * 0.0003 + 0.0103)
    assert got["largest"] == 1
    assert type(got["largest"]) is int
    assert lines.without_best == lines.net - got["net"]

    got, lines = both(net[:, [2, 1, 0]])  # a coin's column the largest
    assert got["largest"] == 0
    assert lines.without_best != lines.net - got["net"]

    got, lines = both(net[:, [2, 1, 2]])  # a coin's column ties the yardstick's and stands before it
    assert got["largest"] == 1
    assert lines.without_best == lines.net - got["net"]


def _leaves(value: object) -> Iterator[object]:
    if isinstance(value, Mapping):
        for inner in value.values():
            yield from _leaves(inner)
    else:
        yield value


def _five(held: Mapping) -> int:
    return int(
        held["t"] >= 2.0
        and held["stressed"] > 0.0
        and held["worst_year"] > 0.0
        and held["without_best"] > 0.0
        and held["without_market"] > 0.0
    )


def test_every_leaf_is_a_finite_builtin_number():
    panels = walks(0, 3.0), walks(0)
    planted, null = (m2_band.read(panel) for panel in panels)
    for panel, metrics in zip(panels, (planted, null), strict=True):
        assert set(metrics) == m2_band.KEYS
        validate_metrics(metrics, "metrics")
        assert {type(leaf) for leaf in _leaves(metrics)} <= {int, float}
        assert set(metrics["parts"]) == {"coins", "btc"}
        for group in metrics["parts"].values():
            assert set(group) == set(_SPANS)
            assert all(set(span) == set(_PARTS) for span in group.values())
        assert set(metrics["btc_column"]) == {"net", "largest"}
        assert set(metrics["traded"]) == set(_TRADED)
        assert set(metrics["decisions"]) == {*_WHOLE, *_MEANS}
        assert metrics["decisions"]["count"] == 126
        for held in (metrics, metrics["under_stress"]):
            assert type(held["ahead"]) is int
            assert m2_band.verdict(held) == {1: "park", 0: "reject"}[held["ahead"]]
        assert m2_band.read(panel) == metrics
    assert (planted["ahead"], null["ahead"]) == (1, 0)


def test_ahead_is_one_exactly_where_the_five_conditions_hold(monkeypatch):
    for metrics in (m2_band.read(walks(0, 3.0)), m2_band.read(walks(0))):
        for held in (metrics, metrics["under_stress"]):
            assert held["ahead"] == _five(held)

    # In both the two `Lines` agree on `ahead`, and each flag is what the figures beside it give. In the typed pair neither
    # holds: a stored `ahead` worked out again from the figures beside it fails one of the two orders.
    up = perp_lines.Lines(1.0, 0.11, 0.12, 0.13, 0.14, 0.15, 0.16, 0.17, 0.18, 0.19, 0.2, True)
    down = perp_lines.Lines(3.0, 0.21, 0.22, 0.23, 0.24, 0.25, 0.26, 0.27, 0.28, 0.29, 0.3, False)
    assert all(one != other for one, other in zip(up, down, strict=True))
    assert (_five(up._asdict()), _five(down._asdict())) == (0, 1)
    panel = walks(0, coins=11)
    for first, second, ahead, arm in ((up, down, (1, 0), "park"), (down, up, (0, 1), "reject")):
        monkeypatch.setattr(m2_band, "lines", lambda cut, pair=(first, second): pair)
        metrics = m2_band.read(panel)
        assert {name: metrics[name] for name in perp_lines.Lines._fields} == {**first._asdict(), "ahead": ahead[0]}
        assert metrics["under_stress"] == {**second._asdict(), "ahead": ahead[1]}
        assert (type(metrics["ahead"]), type(metrics["under_stress"]["ahead"])) == (int, int)
        assert m2_band.verdict(metrics) == arm


def _refused(panel: Panel, reason: str) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(Refusal, match=reason):
            m2_band.read(panel)


def test_the_faults_after_the_load_are_refusals():
    _refused(flat_panel(days=10), "the panel holds no PF_XBTUSD")
    _refused(flat_panel(days=10, names=(*names(2), "PF_XBTUSD")), "no month start")
    never = walks(0, coins=8)
    given, at = m2_band.inputs(never), m2_band.decisions(never)
    assert set(given["listed"][at - 1].sum(axis=1).tolist()) == {9}
    assert not m2_band.faced(given, at, 8, 768).stands.any()
    _refused(never, "a series that varies")
    _refused(hand(), "no whole calendar year")
