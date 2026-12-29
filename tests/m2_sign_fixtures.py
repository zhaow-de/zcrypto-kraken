"""What the test files of family M2's first try share."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import polars as pl

from cli.alpha.perp_list import NEVER, Panel
from tests.funding_read_fixtures import BY_HAND_HOUR0, REAL_HOUR0, REAL_HOURS, names, write_sets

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


YEAR_HOURS = 8760
BTC_VOL, COMMON_VOL, OWN_VOL, OWN_SPREAD = 0.50, 0.30, 0.60, (0.6, 2.0)


def walks(seed: int, drift: float = 0.0, run_days: int = 90, *, coins: int = 25) -> Panel:
    """`coins` made-up contracts and PF_XBTUSD on the real calendar's hours: a walk a contract, BTC's move and a common move
    in each coin, and `drift` a year of each coin against BTC in a direction drawn afresh every `run_days` days."""
    noise, plant = (np.random.default_rng(child) for child in np.random.SeedSequence([20261229, seed]).spawn(2))
    hours = REAL_HOURS
    step = 1.0 / np.sqrt(YEAR_HOURS)
    btc = noise.normal(0.0, BTC_VOL * step, hours)
    common = noise.normal(0.0, COMMON_VOL * step, hours)
    own = noise.normal(0.0, step, (hours, coins)) * OWN_VOL * np.linspace(*OWN_SPREAD, coins)
    run = (np.arange(hours)[:, None] + plant.integers(0, run_days * 24, coins)) // (run_days * 24)
    direction = plant.choice((-1.0, 1.0), (int(run.max()) + 1, coins))
    planted = drift / YEAR_HOURS * np.take_along_axis(direction, run, axis=0)
    moves = np.column_stack([btc[:, None] + common[:, None] + own + planted, btc])
    level = np.vstack([np.zeros((1, coins + 1)), np.cumsum(moves, axis=0)])
    opens, closes = 100.0 * np.exp(level[:-1]), 100.0 * np.exp(level[1:])
    shape = (hours, coins + 1)
    return Panel(
        hour0=REAL_HOUR0,
        contracts=(*names(coins), "PF_XBTUSD"),
        opened=np.full(coins + 1, -2400, dtype=np.int64),
        closed=np.full(coins + 1, NEVER, dtype=np.int64),
        trade_open=opens,
        trade_close=closes,
        usd=np.full(shape, 5_000_000.0),
        mark_open=opens,
        mark_close=closes,
        cost=np.full(shape, 5.0),
        cost10=np.full(shape, 6.96),
        funding=np.zeros(shape),
    )


def redrawn(panel: Panel, cut: int, seed: int) -> Panel:
    """`panel` with every hourly value at or after row `cut` drawn afresh and every closing row after it moved 48 rows on."""
    rng = np.random.default_rng(seed)
    shape = panel.usd[cut:].shape

    def fresh(array: np.ndarray, values: np.ndarray, holes: float) -> np.ndarray:
        out = array.copy()
        out[cut:] = np.where(rng.random(shape) < holes, np.nan, values)
        return out

    def price() -> np.ndarray:
        return 100.0 * np.exp(rng.normal(0.0, 0.5, shape))

    usd = panel.usd.copy()
    usd[cut:] = rng.lognormal(np.log(20_000.0), 0.5, shape)
    closed = panel.closed.copy()
    closed[(panel.closed > cut) & (panel.closed != NEVER)] += 48
    return panel._replace(
        closed=closed,
        trade_open=fresh(panel.trade_open, price(), 0.1),
        trade_close=fresh(panel.trade_close, price(), 0.1),
        usd=usd,
        mark_open=fresh(panel.mark_open, price(), 0.02),
        mark_close=fresh(panel.mark_close, price(), 0.02),
        cost=fresh(panel.cost, rng.uniform(1.0, 30.0, shape), 0.05),
        cost10=fresh(panel.cost10, rng.uniform(2.0, 60.0, shape), 0.1),
        funding=fresh(panel.funding, rng.normal(0.0, 3e-5, shape), 0.2),
    )


def write_six(root: Path, panel: Panel, panel_set: str = "ohlc-test") -> Path:
    """`panel` as the six files `perp_panel.load` reads under the data root `root`: `write_sets`' four, and beside its
    `cost10.parquet` the hourly set's `trade.parquet` and `mark.parquet`, a row for each hour and contract whose open and
    close are both finite, its high and low the larger and the smaller of the two, a trade row's volume the hour's traded
    USD over its close; `root`."""
    write_sets(root, panel, panel_set)

    def candles(opens: np.ndarray, closes: np.ndarray, usd: np.ndarray | None = None) -> pl.DataFrame:
        rows, columns = np.nonzero(np.isfinite(opens) & np.isfinite(closes))
        first, last = opens[rows, columns], closes[rows, columns]
        frame = pl.DataFrame(
            {
                "ts": pl.Series((panel.hour0 + rows) * 3_600_000_000, dtype=pl.Int64).cast(pl.Datetime("us", "UTC")),
                "contract": pl.Series(panel.contracts, dtype=pl.String).gather(columns),
                "open": first,
                "high": np.maximum(first, last),
                "low": np.minimum(first, last),
                "close": last,
            }
        )
        return frame if usd is None else frame.with_columns(volume=pl.Series(usd[rows, columns] / last))

    candles(panel.trade_open, panel.trade_close, panel.usd).write_parquet(root / "kraken-futures-hourly" / "trade.parquet")
    candles(panel.mark_open, panel.mark_close).write_parquet(root / "kraken-futures-hourly" / "mark.parquet")
    return root
