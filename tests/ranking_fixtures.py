"""The made-up sets of the coin ranking's subjects: 126 perpetual contracts over USD pairs of their own and one pair whose name is
left out of the learning list, on lists as long as the subjects' check holds them.

Prices are drawn at random and hold no pattern. No file stands in the order of the names: the contracts open in the reverse of it,
and so do the pairs' first bars."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from functools import cache
from pathlib import Path

import numpy as np
import polars as pl

from cli.ohlc.dataset import write_parquet
from cli.research.subjects_r1 import _DAYS, _END, _QUARTERS, _R1_LEARNING, _R1_LISTED, _START, _row

_CONTRACTS = 126
_PAIRS = ["AUD", *(f"C{j:03d}" for j in range(_CONTRACTS))]
_NAMES = [f"PF_C{j:03d}USD" for j in range(_CONTRACTS)]
_COSTS_FROM, _PRICES_FROM = _row(2023, 5, 31), _row(2023, 9, 30)
# Nine: eight hours a day make exactly the 720 the list asks of 90 days, and one that is missing would drop the contract.
_COST_HOURS = 9

# The exceptions: a contract's number and the days it turns on. At the seed below the plan holds `_GONE` when it closes and
# `_UNFUNDED` through its days without funding.
_GONE, _GONE_ON = 3, _row(2024, 8, 20)
_STILL, _STILL_FROM, _UNPRICED_FROM, _PRICED_AGAIN = 5, _row(2024, 11, 4), _row(2024, 12, 4), _row(2024, 12, 14)
_SILENT, _SILENT_FROM = 7, _QUARTERS["2026Q1"]
_UNFUNDED, _UNFUNDED_FROM, _FUNDED_AGAIN = 60, _row(2024, 3, 1), _row(2024, 3, 21)
_LATE, _LATE_FROM = 100, _row(2023, 12, 5)


def _led_up_to(quarters: dict[str, int], member: Callable[[str, int], np.ndarray]) -> np.ndarray:
    """(days, contracts): `member` of the quarter each day leads up to, the last one's to the end."""
    out, begin = np.zeros((_DAYS, _CONTRACTS), bool), 0
    for quarter, start in quarters.items():
        out[begin:] = member(quarter, start)
        begin = start
    return out


def _long(there: np.ndarray, key: str, order: list[str], first_hour: int, hours: int, **values: np.ndarray) -> pl.DataFrame:
    """A row for each place `there` marks, by stamp and name; the rows of the arrays start at `first_hour`, `hours` apart."""
    row, place = np.nonzero(there)
    stamps = np.datetime64(_START.replace(tzinfo=None), "us") + (first_hour + hours * row) * np.timedelta64(1, "h")
    stamps = pl.Series(stamps).dt.replace_time_zone("UTC")
    return pl.DataFrame({"ts": stamps, key: pl.Series(order).gather(place)} | {name: x[there] for name, x in values.items()})


@cache
def _frames() -> dict[str, pl.DataFrame]:
    draw = np.random.default_rng(180)
    days, every, pairs = np.arange(_DAYS)[:, None], np.arange(_CONTRACTS), len(_PAIRS)

    common = 0.02 * draw.standard_normal((_DAYS, 1)) * draw.uniform(0.5, 1.5, pairs)
    change = common + draw.uniform(0.015, 0.04, pairs) * draw.standard_t(5, (_DAYS, pairs))
    log_close = np.log(draw.uniform(0.5, 50.0, pairs)) + np.cumsum(change, axis=0)
    close, open_ = np.exp(log_close), np.exp(log_close - change + draw.normal(0.0, 0.002, change.shape))
    high = np.maximum(open_, close) * np.exp(draw.exponential(0.010, change.shape))
    low = np.minimum(open_, close) / np.exp(draw.exponential(0.008, change.shape))
    busy = np.ones((_DAYS, pairs), bool)
    busy[:, 1:] = _led_up_to(_QUARTERS, lambda quarter, start: every < _R1_LEARNING[quarter])
    volume = np.where(busy, 2e6, 2e4) * np.exp(draw.normal(0.0, 0.4, change.shape)) / close
    has_bar = days >= (pairs - 1 - np.arange(pairs)) * 10 // pairs
    has_bar[_SILENT_FROM:, 1 + _SILENT] = False

    opened = _row(2022, 3, 1) + every[::-1]
    opened[_LATE] = _LATE_FROM
    closed = np.where(every == _GONE, _GONE_ON, _DAYS)
    opening, closing = ([_START.date() + timedelta(days=int(day)) for day in x] for x in (opened, closed))
    contracts = pl.DataFrame(
        {
            "ts": [_END - timedelta(days=1)] * _CONTRACTS,
            "contract": _NAMES,
            "pair": _PAIRS[1:],
            "opened": opening,
            "closed": [day if j == _GONE else None for j, day in enumerate(closing)],
        },
        schema={"ts": pl.Datetime("us", "UTC"), "contract": pl.String, "pair": pl.String, "opened": pl.Date, "closed": pl.Date},
    )

    # At 01:00 a price has gone one twenty-fourth of the way from the close of the day before to the day's own.
    mark = np.exp(log_close - change * 23 / 24)[:, 1:]
    mark[_STILL_FROM:_UNPRICED_FROM, _STILL] = mark[_STILL_FROM, _STILL]
    trades = (days >= np.where(every == _LATE, _LATE_FROM, 0)) & (days < closed)
    priced = (days >= _PRICES_FROM) & (trades | (days == closed))
    priced[_UNPRICED_FROM:_PRICED_AGAIN, _STILL] = False

    def cheap(quarter: str, start: int) -> np.ndarray:
        living = (opened < start) & (closed > start)
        return living & (np.cumsum(living) <= _R1_LISTED[quarter])

    level = np.where(_led_up_to({quarter: _QUARTERS[quarter] for quarter in _R1_LISTED}, cheap), 8.0, 30.0)
    cost = level[:, None] * draw.uniform(0.9, 1.1, (_DAYS, 24, _CONTRACTS))
    cost[:, 0][draw.random(level.shape) < 0.03] = 90.0
    recorded = np.repeat((days >= _COSTS_FROM) & trades, 24, axis=0).reshape(cost.shape)
    recorded[:, _COST_HOURS:] = False
    recorded[:, 1] &= draw.random(level.shape) >= 0.01

    funding = draw.normal(1e-5, 3e-5, cost.shape)
    funded = (days >= _PRICES_FROM) & trades
    funded[_UNFUNDED_FROM:_FUNDED_AGAIN, _UNFUNDED] = False

    return {
        "bars": _long(has_bar, "pair", _PAIRS, 0, 24, open=open_, high=high, low=low, close=close, volume=volume),
        "contracts": contracts.sort("opened"),
        "marks": _long(priced, "contract", _NAMES, 1, 24, mark=mark),
        "costs": _long(recorded.reshape(-1, _CONTRACTS), "contract", _NAMES, 0, 1, cost_bp=cost.reshape(-1, _CONTRACTS)),
        "funding": _long(np.repeat(funded, 24, axis=0), "contract", _NAMES, 0, 1, funding_rate=funding.reshape(-1, _CONTRACTS)),
    }


def ranking_dataset(tmp_path: Path) -> Path:
    """A data root with the daily bars as `ohlc-test` and the contracts, prices, costs and funding as `kraken-futures-panel`."""
    root = tmp_path / "data"
    for name, frame in _frames().items():
        write_parquet(frame, root / ("ohlc-test" if name == "bars" else "kraken-futures-panel") / f"{name}.parquet")
    return root
