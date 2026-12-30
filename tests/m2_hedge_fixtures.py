"""What the test files of family M2's second try share."""

from __future__ import annotations

import numpy as np

from cli.alpha.perp_list import NEVER, Panel
from tests.funding_read_fixtures import BY_HAND_HOUR0, names

HAND_HOUR0 = BY_HAND_HOUR0 - 720  # 2023-11-01T00:00Z: the first month start is row 720
HAND_HOURS = 5112
HAND_NAMES = (*names(11), "PF_XBTUSD", "PF_ZZZUSD")
HAND_STARTS = (0, 744, 1464, 2208, 2928, 3648, 4368)  # the first row of each of seven stretches
HAND_LEVELS = (  # a stretch's price of each contract, in HAND_NAMES' order
    (100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 300.0),
    (160.0, 150.0, 140.0, 130.0, 125.0, 121.0, 110.0, 90.0, 120.0, 100.0, 100.0, 120.0, 300.0),
    (150.0, 150.0, 140.0, 104.0, 125.0, 121.0, 88.0, 90.0, 108.0, 100.0, 100.0, 108.0, 300.0),
    (450.0, 165.0, 154.0, 130.0, 150.0, 242.0, 110.0, 99.0, 135.0, 110.0, 120.0, 108.0, 330.0),
    (450.0, 330.0, 154.0, 195.0, 225.0, 242.0, 110.0, 110.0, 108.0, 121.0, 150.0, 135.0, 330.0),
    (400.0, 330.0, 154.0, 195.0, 250.0, 250.0, 100.0, 110.0, 108.0, 121.0, 150.0, 135.0, 330.0),
    (480.0, 330.0, 154.0, 195.0, 250.0, 260.0, 120.0, 110.0, 135.0, 121.0, 180.0, 150.0, 300.0),
)


def hand() -> Panel:
    """The by-hand panel: `HAND_HOURS` hours from `HAND_HOUR0`, its month starts rows 720, 1464, 2208, 2904, 3648 and 4368,
    of `HAND_NAMES`, c0 to c10 below for the first eleven. Every price is its stretch's level, but single cells of the
    closes.

    The lists turn on three arrays: c9 trades nothing before row 744, c10 nothing before row 1600 and `PF_ZZZUSD` nothing
    before row 3648; `PF_XBTUSD` costs 15.0 in rows 744 to 1463, and c0 and c5 in rows 1488 to 2927; c1, c2, c3 and
    `PF_XBTUSD` close at rows 3072, 3168, 3648 and 4920."""
    width = len(HAND_NAMES)
    shape = (HAND_HOURS, width)
    level = np.repeat(np.array(HAND_LEVELS), np.diff([*HAND_STARTS, HAND_HOURS]), axis=0)
    level[:1600, 10] = np.nan
    trade_close, mark_close = level.copy(), level.copy()
    for close in (trade_close, mark_close):
        close[[166, 168], 4] = 200.0
        close[1056, 5] = 100.0
        close[1391, 2] = np.nan
        close[4583, 11] = 0.0
        close[4751, 7] = -5.0
    trade_close[1222, 3], trade_close[1223, 3] = 110.0, np.nan
    closed = np.full(width, NEVER, dtype=np.int64)
    closed[[1, 2, 3, 11]] = 3072, 3168, 3648, 4920
    usd = np.full(shape, 100_000.0)
    usd[:, 11] = 1_000_000.0
    usd[:744, 9] = 0.0
    usd[:1600, 10] = 0.0
    usd[:3648, 12] = 0.0
    cost = np.full(shape, 5.0)
    cost[1488:2928, [0, 5]] = 15.0
    cost[744:1464, 11] = 15.0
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
