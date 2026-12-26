"""The perpetual panel's arrays from the frozen frames (docs/specs/00185-perps-programme-design.md D5): the panel set's
contracts, cost and funding and the hourly set's candles and cost, laid out as `perp_list.Panel`."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import numpy as np
import polars as pl

from cli.alpha.perp_list import NEVER, Panel, Refusal

if TYPE_CHECKING:
    from cli.registry.observed import ObservedReader

START = datetime(2023, 9, 30, tzinfo=UTC)
END = datetime(2026, 4, 1, tzinfo=UTC)

_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def build(
    *,
    contracts: pl.DataFrame,
    costs: pl.DataFrame,
    cost10: pl.DataFrame,
    funding: pl.DataFrame,
    trade: pl.DataFrame,
    mark: pl.DataFrame,
    start: datetime = START,
    end: datetime = END,
) -> Panel:
    """The panel of the hours of `[start, end)`: a row of a frame lands at its hour's row and its contract's column, and one
    outside those hours nowhere. `start` is 00:00 UTC of a day and every hourly array has one length, the two things
    `perp_list` relies on and does not check."""
    if start.utcoffset() is None or (start - _EPOCH) % timedelta(days=1):
        raise Refusal(f"a panel starts at 00:00 UTC of a day, and {start.isoformat()} is not one")
    hour0 = (start - _EPOCH) // timedelta(hours=1)
    hours = (end - start) // timedelta(hours=1)
    listing = contracts.sort("contract")
    names = tuple(listing["contract"])
    columns = pl.DataFrame({"contract": names, "column": np.arange(len(names))})

    def day_rows(dates: str) -> np.ndarray:
        """Per contract, the row of 00:00 of its day of `dates`; `NEVER` where it has none."""
        return ((listing[dates].dt.epoch("d").cast(pl.Int64) - hour0 // 24) * 24).fill_null(NEVER).to_numpy()

    def hourly(frame: pl.DataFrame, table: str, value: str | pl.Expr, empty: float = np.nan) -> np.ndarray:
        """`value` of each row of `frame` at its hour and contract, `empty` in an hour the contract has no row."""
        cells = frame.select("contract", row=pl.col("ts").dt.epoch("s") // 3600 - hour0, value=value).join(
            columns, on="contract", how="left"
        )
        strangers = cells.filter(pl.col("column").is_null())["contract"].unique().sort()
        if len(strangers):
            raise Refusal(f"the {table} rows name {', '.join(strangers)}, which the contracts lack")
        cells = cells.filter(pl.col("row").is_between(0, hours - 1))
        out = np.full((hours, len(names)), empty)
        out[cells["row"].to_numpy(), cells["column"].to_numpy()] = cells["value"].to_numpy()
        return out

    return Panel(
        hour0=hour0,
        contracts=names,
        opened=day_rows("opened"),
        closed=day_rows("closed"),
        trade_open=hourly(trade, "trade", "open"),
        trade_close=hourly(trade, "trade", "close"),
        usd=hourly(trade, "trade", pl.col("volume") * pl.col("close"), empty=0.0),
        mark_open=hourly(mark, "mark", "open"),
        mark_close=hourly(mark, "mark", "close"),
        cost=hourly(costs, "costs", "cost_bp"),
        cost10=hourly(cost10, "cost10", "cost10_bp"),
        funding=hourly(funding, "funding", "funding_rate"),
    )


def load(
    reader: ObservedReader,
    *,
    start: datetime = START,
    end: datetime = END,
    panel_set: str = "kraken-futures-panel",
    hourly_set: str = "kraken-futures-hourly",
) -> Panel:
    """The panel `build` makes of the two frozen sets, each of the six files read whole through `reader`."""
    return build(
        contracts=reader.read_series(panel_set, "contracts.parquet"),
        costs=reader.read_series(panel_set, "costs.parquet"),
        funding=reader.read_series(panel_set, "funding.parquet"),
        trade=reader.read_series(hourly_set, "trade.parquet"),
        mark=reader.read_series(hourly_set, "mark.parquet"),
        cost10=reader.read_series(hourly_set, "cost10.parquet"),
        start=start,
        end=end,
    )
