"""What the test files of family M2's second try share."""

from __future__ import annotations

import numpy as np

from cli.alpha.perp_list import NEVER, Panel
from tests.funding_read_fixtures import BY_HAND_HOUR0, names
from tests.m2_sign_fixtures import YEAR_HOURS, walks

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


def together(seed: int, drift: float, run_days: int = 90, *, coins: int = 25) -> Panel:
    """`walks(seed, 0.0, coins=coins)` with `drift` a year added to every coin against BTC, its direction drawn afresh every
    `run_days` days for all coins at once."""
    base = walks(seed, 0.0, coins=coins)
    plant = np.random.default_rng([20261230, seed])
    hours = len(base.usd)
    run = (np.arange(hours) + plant.integers(0, run_days * 24)) // (run_days * 24)
    direction = plant.choice((-1.0, 1.0), int(run.max()) + 1)
    planted = np.concatenate([[0.0], np.cumsum(drift / YEAR_HOURS * direction[run])])
    lift = np.ones((hours + 1, coins + 1))
    lift[:, :coins] = np.exp(planted)[:, None]
    opens, closes = base.trade_open * lift[:-1], base.trade_close * lift[1:]
    return base._replace(trade_open=opens, trade_close=closes, mark_open=opens, mark_close=closes)
