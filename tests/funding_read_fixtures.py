"""What the funding read's test files share: made-up contract names, a panel of funding and cost alone, and the two
calendars the cases stand on."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from itertools import islice, product
from pathlib import Path
from string import ascii_uppercase

import numpy as np
import polars as pl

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


def planted(kind: str, seed: int = 0) -> Panel:
    """30 contracts on the real calendar's shape, a cost of 4.0 and a 10,000 USD cost of 8.0 in every hour. `"lasting"`:
    contracts 0 to 5 at a rate of -2.5e-5 an hour and 6 to 11 at +2.5e-5, every other rate a normal draw of sd 1e-6;
    `"redrawn"`: the two levels held by six and six contracts drawn afresh from the 30 every 720 hours; `"null"`: every
    rate a normal draw of sd 1e-5."""
    rng = np.random.default_rng(seed)
    shape = (REAL_HOURS, 30)
    funding = rng.normal(0.0, 1e-5 if kind == "null" else 1e-6, shape)
    if kind == "lasting":
        funding[:, :6], funding[:, 6:12] = -2.5e-5, 2.5e-5
    elif kind == "redrawn":
        for start in range(0, REAL_HOURS, 720):
            low, high = np.split(rng.permutation(30)[:12], 2)
            funding[start : start + 720, low], funding[start : start + 720, high] = -2.5e-5, 2.5e-5
    elif kind != "null":
        raise ValueError(f"no planted panel of kind {kind!r}")
    return price_free(funding, np.full(shape, 4.0), np.full(shape, 8.0), hour0=REAL_HOUR0)


def drawn(seed: int, hours: int = 3600, width: int = 30) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """`(funding, cost, cost10)` of scattered cells: rates of sd 3e-5 around 1e-5, 3 % of them NaN; a cost log-normal around
    6 bp, a tenth of its cells above 40 and a twentieth NaN; a 10,000 USD cost of twice the cost, NaN in a tenth of its
    cells more."""
    rng = np.random.default_rng(seed)
    shape = (hours, width)
    funding = rng.normal(1e-5, 3e-5, shape)
    funding[rng.random(shape) < 0.03] = np.nan
    cost = 6.0 * rng.lognormal(0.0, 0.25, shape)
    cost[rng.random(shape) < 0.10] += 40.0
    cost[rng.random(shape) < 0.05] = np.nan
    cost10 = 2.0 * cost
    cost10[rng.random(shape) < 0.10] = np.nan
    return funding, cost, cost10


def scattered(seed: int) -> Panel:
    """30 contracts over 3,600 hours from `REAL_HOUR0`, their cells `drawn(seed)`'s. Five contracts open inside the calendar,
    on one of its first three day starts, so that each joins the lists from the third on; five close inside it on a day
    start, two before row 2232, the third list's month start, and three more than a week after it; none of the ten is a
    contract of 0 to 3. Contracts 0 to 3 cost 4.0 in every hour; 0 and 1 never close and are on every list; 2 and 3 have a
    rate in every hour and close at rows 1512 and 2256, a day after the month starts 1488 and 2232. The third list, 27
    contracts where every line but the listing's passes, is longer than its cut."""
    funding, cost, cost10 = drawn(seed)
    rng = np.random.default_rng([seed, 1])
    cost[:, :4] = 4.0
    cost10[:, :4] = np.where(np.isnan(cost10[:, :4]), np.nan, 8.0)
    funding[:, 2:4] = rng.normal(1e-5, 3e-5, (len(funding), 2))
    others = rng.permutation(np.arange(4, 30))
    opened = np.full(30, -2400, dtype=np.int64)
    opened[others[:5]] = 24 * rng.integers(1, 4, 5)
    closed = np.full(30, NEVER, dtype=np.int64)
    closed[others[5:7]] = 24 * rng.integers(40, 93, 2)
    closed[others[7:10]] = 24 * rng.integers(101, 150, 3)
    closed[2:4] = 1512, 2256
    return price_free(funding, cost, cost10, hour0=REAL_HOUR0, opened=opened, closed=closed)


def write_sets(root: Path, panel: Panel, panel_set: str = "ohlc-test") -> Path:
    """`panel` as the two sets the funding read's subject opens under the data root `root`, each file in its set's schema:
    its contracts, cost and funding as `<panel_set>/{contracts,costs,funding}.parquet` and its 10,000 USD cost as
    `kraken-futures-hourly/cost10.parquet`, a NaN cell no row; `root`."""
    stamp = pl.Datetime("us", "UTC")
    day0 = date(1970, 1, 1) + timedelta(days=panel.hour0 // 24)

    def days(rows: np.ndarray) -> list[date | None]:
        return [None if row == NEVER else day0 + timedelta(days=row // 24) for row in rows.tolist()]

    def cells(values: np.ndarray, column: str) -> pl.DataFrame:
        rows, columns = np.nonzero(~np.isnan(values))
        return pl.DataFrame(
            {
                "ts": pl.Series((panel.hour0 + rows) * 3_600_000_000, dtype=pl.Int64).cast(stamp),
                "contract": pl.Series(panel.contracts, dtype=pl.String).gather(columns),
                column: values[rows, columns],
            },
            schema={"ts": stamp, "contract": pl.String, column: pl.Float64},
        )

    last_day = datetime(1970, 1, 1, tzinfo=UTC) + timedelta(hours=panel.hour0 + (len(panel.funding) - 1) // 24 * 24)
    contracts = pl.DataFrame(
        {
            "ts": [last_day] * len(panel.contracts),
            "contract": panel.contracts,
            "pair": [name[3:-3] for name in panel.contracts],
            "opened": days(panel.opened),
            "closed": days(panel.closed),
        },
        schema={"ts": stamp, "contract": pl.String, "pair": pl.String, "opened": pl.Date, "closed": pl.Date},
    )
    files = {
        f"{panel_set}/contracts.parquet": contracts,
        f"{panel_set}/costs.parquet": cells(panel.cost, "cost_bp"),
        f"{panel_set}/funding.parquet": cells(panel.funding, "funding_rate"),
        "kraken-futures-hourly/cost10.parquet": cells(panel.cost10, "cost10_bp"),
    }
    for relpath, frame in files.items():
        (root / relpath).parent.mkdir(parents=True, exist_ok=True)
        frame.write_parquet(root / relpath)
    return root
