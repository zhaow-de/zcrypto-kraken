from __future__ import annotations

import numpy as np

from cli.alpha.perp_list import NEVER, Panel
from tests.funding_read_fixtures import BY_HAND_HOUR0, names

HAND_HOUR0 = BY_HAND_HOUR0 - 720  # 2023-11-01T00:00Z: the first month start is row 720
HAND_HOURS = 6312
HAND_NAMES = (*names(11), "PF_XBTUSD", "PF_ZZZUSD")
HAND_STEPS = {  # a column's price: (first row, level), the level standing until the next; every row a day's first hour
    0: ((0, 100.0), (888, 100.5), (960, 101.5), (1392, 101.25), (1440, 100.75), (1560, 100.25), (1632, 99.25),
        (1896, 98.25), (1968, 96.75), (2232, 98.25), (2304, 100.25), (2400, 101.25), (2472, 102.75),
        (4248, 103.25), (4320, 104.25), (5592, 104.75), (5664, 105.75), (5928, 105.5), (6000, 105.0)),
    1: ((0, 100.0), (1056, 99.0), (1128, 97.0), (1728, 102.0), (1776, 108.0), (1848, 114.0), (4248, 115.0), (4320, 114.5),
        (5760, 114.0), (5832, 113.0), (6096, 114.5), (6168, 116.5)),
    2: ((0, 100.0), (888, 100.5), (960, 99.5)),
    3: ((0, 100.0),),
    4: ((0, 100.0), (1224, 100.1), (1296, 100.3), (1896, 99.3), (1968, 98.1), (2016, 97.0)),
    5: ((0, 100.0), (1224, 100.5), (1320, 101.5), (4080, 102.5), (4152, 102.0), (4248, 99.0), (4296, 95.0), (4368, 91.5),
        (5424, 92.5), (5496, 92.0)),
    6: ((0, 93.0), (2064, 94.0), (2088, 95.0), (2112, 96.5), (2136, 97.5), (2160, 98.5), (2184, 99.5), (2208, 100.0),
        (3576, 89.0), (3600, 90.5), (3624, 91.5), (3648, 90.5), (3672, 89.5), (5760, 89.0), (5856, 88.0)),
    7: ((0, 100.0), (1224, 100.5), (1296, 101.5), (3072, 93.0), (3144, 84.0), (3240, 76.0), (3312, 70.0)),
    8: ((0, 100.0), (1224, 99.5), (1368, 98.5), (2904, 91.0), (2976, 83.5), (3072, 76.0), (3144, 70.0)),
    9: ((0, 100.0),),
    10: ((0, 100.0), (1560, 100.5), (1632, 101.5), (2064, 101.25), (2136, 100.75)),
    11: ((0, 100.0), (2568, 96.0), (2640, 91.0), (2688, 88.0)),
    12: ((0, 100.0), (4080, 99.5), (4152, 98.5), (4248, 98.75), (4320, 99.25)),
}  # fmt: skip


def hand() -> Panel:
    """The by-hand panel of the third M2 try: thirteen contracts over 6,312 hours whose prices are steps on a day's first
    hour, with the lists, the closings and the single cells its typed tables walk."""
    width = len(HAND_NAMES)
    shape = (HAND_HOURS, width)
    level = np.empty(shape)
    for column, steps in HAND_STEPS.items():
        for row, price in steps:
            level[row:, column] = price
    level[2208:3576, 6] = level[2208:3576, 11]
    trade_close, mark_close = level.copy(), level.copy()
    for close in (trade_close, mark_close):
        close[1343, 7] = 101.3
        close[1391, 4] = np.nan
        close[2855, 5] = -5.0
        close[4559, 11] = 0.0
    trade_close[1366, 5], trade_close[1367, 5] = 110.0, np.nan
    closed = np.full(width, NEVER, dtype=np.int64)
    closed[[2, 3, 4, 11]] = 3072, 3168, 3648, 6096
    usd = np.full(shape, 100_000.0)
    usd[:, 11] = 1_000_000.0
    usd[:744, 9] = 0.0
    usd[:1488, 10] = 0.0
    usd[:3648, 12] = 0.0
    cost = np.full(shape, 5.0)
    cost[744:1464, 11] = 15.0
    cost[2184:2904, [7, 9]] = 15.0
    return Panel(
        hour0=HAND_HOUR0,
        contracts=HAND_NAMES,
        opened=np.full(width, -2400, dtype=np.int64),
        closed=closed,
        trade_open=level.copy(),
        trade_close=trade_close,
        usd=usd,
        mark_open=level.copy(),
        mark_close=mark_close,
        cost=cost,
        cost10=np.full(shape, 8.0),
        funding=np.full(shape, 1e-5),
    )


def late() -> Panel:
    """`hand()` from its row 48 on: a panel whose first month start, row 1416, has a close 1,344 hours behind it."""
    whole = hand()
    hourly = ("trade_open", "trade_close", "usd", "mark_open", "mark_close", "cost", "cost10", "funding")
    closed = np.where(whole.closed == NEVER, NEVER, whole.closed - 48)
    cut = {name: getattr(whole, name)[48:] for name in hourly}
    return whole._replace(hour0=whole.hour0 + 48, opened=whole.opened - 48, closed=closed, **cut)
