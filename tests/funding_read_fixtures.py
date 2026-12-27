"""What the funding read's test files share: made-up contract names, a panel of funding and cost alone, and the two
calendars the cases stand on."""

from __future__ import annotations

from collections.abc import Sequence
from itertools import islice, product
from string import ascii_uppercase

import numpy as np

from cli.alpha.perp_list import NEVER, Panel

BY_HAND_HOUR0 = 472_608  # 2023-12-01T00:00Z: row 744 is the one month start of a 1,200-hour panel
REAL_HOUR0, REAL_HOURS = 471_120, 21_936  # 2023-09-30T00:00Z to 2026-04-01T00:00Z
TEN_RATES = (-5, -4, -3, -2, -1, 1, 2, 3, 4, 5)
TWELVE_RATES = (-6, -5, -4, -3, -2, -1, 1, 2, 3, 4, 5, 6)


def names(count: int) -> tuple[str, ...]:
    """`count` made-up contract names in name order: `PF_AAAUSD`, `PF_AABUSD`, …"""
    return tuple(f"PF_{''.join(code)}USD" for code in islice(product(ascii_uppercase, repeat=3), count))


def price_free(
    funding: np.ndarray,
    cost: np.ndarray,
    cost10: np.ndarray,
    *,
    hour0: int,
    opened: np.ndarray | None = None,
    closed: np.ndarray | None = None,
    contracts: Sequence[str] | None = None,
) -> Panel:
    """A panel of `funding`, `cost` and `cost10` alone, each (hours, contracts) and kept as given: no trade or mark price in
    any hour and no traded USD; every contract opened 2,400 hours before row 0 and never closed, and named `names` of the
    width, unless `opened`, `closed` or `contracts` says otherwise."""
    hours, width = funding.shape

    def unpriced() -> np.ndarray:
        return np.full((hours, width), np.nan)

    return Panel(
        hour0=hour0,
        contracts=names(width) if contracts is None else tuple(contracts),
        opened=np.full(width, -2400, dtype=np.int64) if opened is None else np.asarray(opened, dtype=np.int64),
        closed=np.full(width, NEVER, dtype=np.int64) if closed is None else np.asarray(closed, dtype=np.int64),
        trade_open=unpriced(),
        trade_close=unpriced(),
        usd=np.zeros((hours, width)),
        mark_open=unpriced(),
        mark_close=unpriced(),
        cost=cost,
        cost10=cost10,
        funding=funding,
    )


def rated(rates: Sequence[float], hours: int = 1200) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """`(funding, cost, cost10)` of `hours` rows by a contract a rate: its rate times 1e-6 in every hour, a cost of 4.0 and
    a 10,000 USD cost of 8.0."""
    shape = (hours, len(rates))
    return np.tile(np.asarray(rates, dtype=np.float64) * 1e-6, (hours, 1)), np.full(shape, 4.0), np.full(shape, 8.0)
