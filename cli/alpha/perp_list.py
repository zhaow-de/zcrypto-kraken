"""The perpetuals' monthly tradable list and the cap of a position (docs/specs/00185-perps-programme-design.md D3), over
arrays alone.

Row `r` of an hourly array is the hour that starts `r` hours after `hour0`, itself 00:00 UTC of a day, so a row that is a
multiple of 24 starts a day. A month's list reads the 720 hours before the month's first row and nothing at or after it."""

from __future__ import annotations

from typing import NamedTuple

import numpy as np

from cli.alpha.errors import AlphaError


class Refusal(AlphaError, ValueError):
    """The one class of every refusal of the list, the book, the lines and the panel's build."""


class Panel(NamedTuple):
    hour0: int  # hours since the epoch of row 0, a multiple of 24
    contracts: tuple[str, ...]  # in name order
    opened: np.ndarray  # per contract, the row of 00:00 on its opening day; may be negative
    closed: np.ndarray  # per contract, the row of 00:00 on its closing day; NEVER where it has none
    trade_open: np.ndarray  # (hours, contracts), NaN in an hour without a trade candle
    trade_close: np.ndarray
    usd: np.ndarray  # the hour's traded USD, 0.0 without a trade candle
    mark_open: np.ndarray  # NaN without a mark candle
    mark_close: np.ndarray
    cost: np.ndarray  # bp a side of a 1,000 USD order, NaN unrecorded
    cost10: np.ndarray  # bp a side of a 10,000 USD order, NaN unrecorded
    funding: np.ndarray  # NaN unknown


NEVER = np.iinfo(np.int64).max
PEGGED = ("USDC", "USDT", "PAXG", "XAUT")
MIN_AGE_HOURS, WINDOW_HOURS, VOLUME_DAYS = 2160, 720, 30
MIN_DAILY_USD, MIN_COST_HOURS, MAX_COST_BP, MIN_FUNDING_HOURS = 1_000_000.0, 360, 10.0, 648
BOOK_USD, CAP_SHARE = 100_000.0, 0.01

_PEGGED_NAMES = frozenset(f"PF_{coin}USD" for coin in PEGGED)


def _median_daily_usd(usd: np.ndarray) -> np.ndarray:
    """Per contract, the median of the daily sums of `VOLUME_DAYS` whole days of hourly `usd`."""
    return np.median(usd.reshape(VOLUME_DAYS, 24, -1).sum(axis=1), axis=0)


def conditions(panel: Panel, row: int) -> dict[str, np.ndarray]:
    """The four lines of the list of the month that starts at `row`, each per contract."""
    if row < WINDOW_HOURS:
        raise Refusal(f"a month start needs {WINDOW_HOURS} hours behind it, and row {row} has {max(row, 0)}")
    if row % 24:
        raise Refusal(f"a month start is the first hour of a day, and row {row} is hour {row % 24} of its day")
    cost = np.ma.masked_invalid(panel.cost[row - WINDOW_HOURS : row])
    funding = np.isfinite(panel.funding[row - WINDOW_HOURS : row])
    return {
        "open": (panel.opened <= row - MIN_AGE_HOURS) & (panel.closed > row),
        "volume": _median_daily_usd(panel.usd[row - WINDOW_HOURS : row]) >= MIN_DAILY_USD,
        "cost": (cost.count(axis=0) >= MIN_COST_HOURS) & (np.ma.median(cost, axis=0).filled(np.inf) <= MAX_COST_BP),
        "funding": funding.sum(axis=0) >= MIN_FUNDING_HOURS,
    }


def month_list(panel: Panel, row: int) -> np.ndarray:
    """Per contract, whether it is on the list of the month that starts at `row`: all four lines, and no pegged name."""
    lines = conditions(panel, row)
    pegged = np.array([name in _PEGGED_NAMES for name in panel.contracts], dtype=bool)
    return lines["open"] & lines["volume"] & lines["cost"] & lines["funding"] & ~pegged


def month_rows(panel: Panel) -> list[int]:
    """The row of each calendar month's first 00:00 that has `WINDOW_HOURS` rows behind it."""
    rows = np.arange(0, len(panel.usd), 24)
    days = np.datetime64(panel.hour0 // 24, "D") + rows // 24
    firsts = rows[days == days.astype("datetime64[M]")]
    return [int(row) for row in firsts if row >= WINDOW_HOURS]


def listed(panel: Panel, at: np.ndarray) -> np.ndarray:
    """Per decision row of `at` and contract, the list of the decision's month; all False before the first month start."""
    months = month_rows(panel)
    month = np.searchsorted(months, at, side="right") - 1
    out = np.zeros((len(at), len(panel.contracts)), dtype=bool)
    for index, row in enumerate(months):
        out[month == index] = month_list(panel, row)
    return out


def position_caps(panel: Panel, at: np.ndarray) -> np.ndarray:
    """Per decision row of `at` and contract, the largest weight: `CAP_SHARE` of the median daily USD of the `VOLUME_DAYS`
    whole days before the decision's day, as a share of the book; 0.0 where fewer whole days lie behind that day."""
    day_starts = np.asarray(at) // 24 * 24
    caps = np.zeros((len(at), len(panel.contracts)))
    for start in np.unique(day_starts[day_starts >= VOLUME_DAYS * 24]):
        usd = panel.usd[start - VOLUME_DAYS * 24 : start]
        caps[day_starts == start] = CAP_SHARE * _median_daily_usd(usd) / BOOK_USD
    return caps
