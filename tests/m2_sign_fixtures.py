"""What the test files of family M2's first try share."""

from __future__ import annotations

import numpy as np

from cli.alpha.perp_list import NEVER, Panel
from tests.funding_read_fixtures import BY_HAND_HOUR0, names

HAND_HOURS = 3984
HAND_NAMES = (*names(10), "PF_XBTUSD", "PF_ZZZUSD")
HAND_STARTS = (0, 744, 2184, 3408)  # the first row of each of four stretches
HAND_LEVELS = (  # a stretch's price of each contract, in HAND_NAMES' order
    (100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, np.nan, 100.0, 100.0),
    (160.0, 150.0, 140.0, 130.0, 125.0, 121.0, 110.0, 90.0, 120.0, 100.0, 120.0, 300.0),
    (160.0, 150.0, 112.0, 104.0, 100.0, 121.0, 88.0, 72.0, 108.0, 100.0, 108.0, 300.0),
    (160.0, 150.0, 112.0, 130.0, 125.0, 121.0, 110.0, 90.0, 108.0, 100.0, 108.0, 300.0),
)


def hand() -> Panel:
    """The by-hand panel: `HAND_HOURS` hours from `BY_HAND_HOUR0`, its month starts rows 744, 1488, 2184, 2928 and 3648, of
    `HAND_NAMES`, c0 to c9 below for the first ten. Every price is its stretch's level, but single cells of the closes.

    The lists turn on three arrays: c9 trades nothing before row 744 and joins at 1488; c0 costs 15.0 from row 768 and
    leaves at 1488; c5 costs 15.0 in rows 1464 to 2183 and is off the list of 2184 alone; `PF_ZZZUSD` costs 15.0 always and
    is on none. c1, c2 and c3 close at rows 3096, 3192 and 3648."""
    width = len(HAND_NAMES)
    shape = (HAND_HOURS, width)
    level = np.repeat(np.array(HAND_LEVELS), np.diff([*HAND_STARTS, HAND_HOURS]), axis=0)
    trade_close, mark_close = level.copy(), level.copy()
    for close in (trade_close, mark_close):
        close[[46, 48], 4] = 200.0
        close[1656, 5] = 100.0
        close[1991, 2] = np.nan
    trade_close[1822, 3], trade_close[1823, 3] = 110.0, np.nan
    closed = np.full(width, NEVER, dtype=np.int64)
    closed[[1, 2, 3]] = 3096, 3192, 3648
    usd = np.full(shape, 100_000.0)
    usd[:744, 9] = 0.0
    cost = np.full(shape, 5.0)
    cost[768:, 0] = 15.0
    cost[1464:2184, 5] = 15.0
    cost[:, 11] = 15.0
    cost10 = np.full(shape, 8.0)
    cost10[2184] = np.nan
    funding = np.full(shape, 1e-5)
    funding[:, 1] = 3e-5
    return Panel(
        hour0=BY_HAND_HOUR0,
        contracts=HAND_NAMES,
        opened=np.full(width, -2400, dtype=np.int64),
        closed=closed,
        trade_open=level.copy(),
        trade_close=trade_close,
        usd=usd,
        mark_open=level.copy(),
        mark_close=mark_close,
        cost=cost,
        cost10=cost10,
        funding=funding,
    )
