"""The third try of family M2 (docs/specs/00189-m2-third-try-design.md), over a `perp_list.Panel`'s arrays alone."""

from __future__ import annotations

from typing import NamedTuple

import numpy as np

from cli.alpha import perp_list
from cli.alpha.coin_ranking import carried

BTC = "PF_XBTUSD"
STEP = 168
DAY = 24
MOVES = 56
BAND = 1.0
FEWEST = 10


def first_row(panel: perp_list.Panel) -> int:
    """The grid's first row: the panel's first month start with `perp_list.WINDOW_HOURS` rows behind it, whatever its list
    holds."""
    months = perp_list.month_rows(panel)
    if not months:
        raise perp_list.Refusal(f"the panel holds no month start with {perp_list.WINDOW_HOURS} hours behind it, so no decision")
    return months[0]


def grid(first: int, hours: int) -> np.ndarray:
    """The weekly rows of an array of `hours` rows, rising: every `STEP` hours from `first`, none after the row before the
    last. The one place the weekly rows are laid."""
    return np.arange(first, hours - 1, STEP, dtype=np.int64)


def decisions(panel: perp_list.Panel) -> np.ndarray:
    """The decisions' rows, rising: the weekly rows from the panel's first month start, and the first hour of each month
    whose list holds fewer than `FEWEST`; none after the row before the panel's last."""
    hours = len(panel.usd)
    weekly = grid(first_row(panel), hours)
    months = [row for row in perp_list.month_rows(panel) if row < hours - 1]
    short = [row for row in months if perp_list.month_list(panel, row).sum() < FEWEST]
    return np.union1d(weekly, np.array(short, dtype=np.int64))


def inputs(panel: perp_list.Panel) -> dict[str, np.ndarray]:
    """The rule's three arrays, each per hour and contract. `close`: the hour's trade close, else its mark close, else the
    last earlier of either, NaN before a contract's first. Row `r` of `listed` is the list of the month that holds row
    `r + 1`, and of `standing` whether the contract's closing row is after `r + 1`, so that row `a - 1` holds the list and
    the standing of a decision at row `a`."""
    hours = len(panel.usd)
    ahead = np.arange(hours) + 1
    return {
        "close": carried(np.where(np.isfinite(panel.trade_close), panel.trade_close, panel.mark_close)),
        "listed": perp_list.listed(panel, np.minimum(ahead, hours - 1)),
        "standing": panel.closed > ahead[:, None],
    }


def column(panel: perp_list.Panel) -> int:
    """The place of `BTC` among the panel's contracts."""
    if BTC not in panel.contracts:
        raise perp_list.Refusal(f"the panel holds no {BTC}, the contract every move is measured against")
    return panel.contracts.index(BTC)


class Measure(NamedTuple):
    q: np.ndarray  # (rows, 57, contracts): the log of each contract's close less the log of BTC's, the newest first
    d: np.ndarray  # (rows, 56, contracts): the daily changes, d[:, j - 1] = q[:, j - 1] - q[:, j]
    s: np.ndarray  # (rows, contracts): the sample deviation of the 56 changes
    z: np.ndarray  # (rows, contracts): the measure, NaN wherever defined is false
    defined: np.ndarray  # (rows, contracts) bool


def measure(close: np.ndarray, rows: np.ndarray, btc: int) -> Measure:
    """The measure of every contract at each row of `rows`, on `inputs`' `close`, `BTC` at column `btc`.

    A row `a` reads the `MOVES + 1` closes `DAY` hours apart whose newest is at row `a - 1`. `q` is the difference of two
    logarithms, never the logarithm of the quotient: the two forms part where a coin's closes are a fixed multiple of
    BTC's. `s` is numpy's `std(axis=1, ddof=1)` over the 56 changes, and `z` is `(q_0 - q_56) / (s * sqrt(56))`, the
    numerator one difference and the denominator one product. A measure is defined where each of the coin's closes and of
    BTC's is there, its row 0 or more and its value finite and above 0, and `s` is not 0.0, compared exactly; a row below 0
    is no close, never a row counted from the array's end. No numpy warning is raised on a close that is not there."""
    ladder = (rows - 1)[:, None] - DAY * np.arange(MOVES + 1)
    value = close[ladder]
    there = (ladder >= 0)[:, :, None] & np.isfinite(value) & (value > 0.0)
    with np.errstate(all="ignore"):
        q = np.log(value) - np.log(value[:, :, [btc]])
        d = q[:, :-1] - q[:, 1:]
        s = d.std(axis=1, ddof=1)
        z = (q[:, 0] - q[:, -1]) / (s * np.sqrt(MOVES))
    whole = there.all(axis=1)
    defined = whole & whole[:, [btc]] & (s != 0.0)
    z[~defined] = np.nan
    return Measure(q, d, s, z, defined)


def step(state: np.ndarray, z: np.ndarray, defined: np.ndarray) -> np.ndarray:
    """The states after one weekly row, int64, from the states before it, each +1, 0 or -1, and the row's measure. The first
    that applies: an undefined measure gives 0; `z` above `BAND` +1; `z` below `-BAND` -1; a +1 with `z` below 0, or a -1
    with `z` above 0, gives 0; otherwise the state stays. Every inequality is strict, and `defined` alone says which
    measure is undefined, never a NaN of `z`."""
    long, short = state == 1, state == -1
    cases = [~defined, z > BAND, z < -BAND, (long & (z < 0.0)) | (short & (z > 0.0))]
    return np.select(cases, [0, 1, -1, 0], default=state).astype(np.int64)


def states(close: np.ndarray, rows: np.ndarray, btc: int) -> np.ndarray:
    """The state of every contract after each row of `rows`, int64: `step` run from 0 through the rows in order, each row's
    measure `measure`'s. It is of `close` alone and keeps nothing between calls."""
    taken = measure(close, rows, btc)
    state = np.zeros(close.shape[1], dtype=np.int64)
    after = np.empty(taken.z.shape, dtype=np.int64)
    for row in range(len(rows)):
        state = step(state, taken.z[row], taken.defined[row])
        after[row] = state
    return after
