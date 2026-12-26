"""What more than one test file reads of the perpetuals': the panel no line of the list refuses, a made-up panel set, and
the raw answers of a made-up fetch of the hourly set."""

from __future__ import annotations

import gzip
import json
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np
import polars as pl

from cli.alpha.perp_list import NEVER, Panel
from cli.derivatives import ranking_sets

NAMES = ("PF_AAAUSD", "PF_BBBUSD", "PF_CCCUSD")
LAST_DAY = datetime(2026, 3, 31, tzinfo=UTC)
FIRST_CURSOR, LAST_HOUR = 1640995200, 1774998000  # 2022-01-01T00:00Z and 2026-03-31T23:00Z
# The recorded cost's 16 windows of 60 days from 2023-09-30, `(since, to)`, the last cut at the last hour.
COST_WINDOWS = [(since, min(since + 5_184_000, LAST_HOUR)) for since in range(1696032000, LAST_HOUR, 5_184_000)]

_TS = pl.Datetime("us", "UTC")


def flat_panel(days: int = 120, names: tuple[str, ...] = ("PF_AAAUSD", "PF_BBBUSD", "PF_CCCUSD"), hour0: int = 473_352) -> Panel:
    """`days` whole days from `hour0`, 2024-01-01T00:00Z by default, of contracts long open and never closed. The two costs
    differ, so that a reader of the wrong one fails the case of the right one."""
    shape = (days * 24, len(names))
    return Panel(
        hour0=hour0,
        contracts=names,
        opened=np.full(len(names), -2400, dtype=np.int64),
        closed=np.full(len(names), NEVER, dtype=np.int64),
        trade_open=np.full(shape, 100.0),
        trade_close=np.full(shape, 100.0),
        usd=np.full(shape, 50_000.0),
        mark_open=np.full(shape, 100.0),
        mark_close=np.full(shape, 100.0),
        cost=np.full(shape, 5.0),
        cost10=np.full(shape, 10.0),
        funding=np.full(shape, 1e-5),
    )


def panel_hours(days: int = 4) -> list[datetime]:
    """Each hour of the `days` days to 2026-03-31."""
    first = LAST_DAY - timedelta(days=days - 1)
    return [first + timedelta(hours=hour) for hour in range(24 * days)]


def panel_frames(names: Sequence[str] = NAMES, days: int = 4) -> dict[str, pl.DataFrame]:
    """The panel set's `contracts`, `costs` and `funding` of `names`, long open and never closed: a cost of 5.0 bp and a
    funding rate on each hour of the `days` days to 2026-03-31."""
    hours = [(hour, name) for hour in panel_hours(days) for name in names]
    return {
        "contracts": pl.DataFrame(
            [(LAST_DAY, name, name[3:6], date(2023, 6, 1), None) for name in names],
            schema={"ts": _TS, "contract": pl.String, "pair": pl.String, "opened": pl.Date, "closed": pl.Date},
            orient="row",
        ),
        "costs": pl.DataFrame(
            [(*hour, 5.0) for hour in hours], schema={"ts": _TS, "contract": pl.String, "cost_bp": pl.Float64}, orient="row"
        ),
        "funding": pl.DataFrame(
            [(*hour, 1e-5) for hour in hours], schema={"ts": _TS, "contract": pl.String, "funding_rate": pl.Float64}, orient="row"
        ),
    }


def write_panel_set(root: Path, frames: Mapping[str, pl.DataFrame] | None = None) -> Path:
    """`frames`, `panel_frames()` by default, as the panel set under the data root `root`, written with its manifest as
    the set's freeze writes it; the set's directory."""
    folder = root / "kraken-futures-panel"
    named = {f"{name}.parquet": frame for name, frame in (panel_frames() if frames is None else frames).items()}
    ranking_sets._write(named, folder, "2026-12-26T00:00:00+00:00", {"source": "made-up frames"})
    return folder


def candle(at: datetime, price: float = 100.0, volume: str = "3") -> dict:
    """A raw candle of the hour `at`, every value but its `time` a string and its four prices apart."""
    stamp = int(at.timestamp()) * 1000
    return {
        "time": stamp,
        "open": f"{price}",
        "high": f"{price + 2}",
        "low": f"{price - 1}",
        "close": f"{price + 1}",
        "volume": volume,
    }


def save_answer(path: Path, answer: object) -> None:
    """`answer` where the fetch keeps a raw one: gzipped JSON at `path`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(json.dumps(answer).encode()))


def saved_answer(path: Path) -> dict:
    return json.loads(gzip.decompress(path.read_bytes()))


def write_series(raw: Path, tick: str, contract: str, sheets: Sequence[Sequence[dict]]) -> None:
    """One series' raw pages, a list of candles each, chained as the fetch chains them: page 1 asked from 2022-01-01, each
    later page from an hour after the last candle of the one before, the last alone saying `more_candles` false, and
    `done.json` with their count."""
    folder = raw / tick / contract
    cursor = FIRST_CURSOR
    for number, candles in enumerate(sheets, 1):
        save_answer(folder / f"{number:04d}-{cursor}.json.gz", {"candles": list(candles), "more_candles": number < len(sheets)})
        if candles:
            cursor = candles[-1]["time"] // 1000 + 3600
    (folder / "done.json").write_text(json.dumps({"pages": len(sheets)}))


def cost_answer(costs: Mapping[int, tuple[float | None, float | None]]) -> dict:
    """A recorded-cost answer with a row at each stamp of `costs`, in epoch seconds: for the 1,000 USD size and the 10,000
    USD one, the ask and bid strings that give its cost in bp, and null on both sides where it is given none. A third size
    stands between them, so that a size read by its place is read wrong."""

    def side(size: int, sign: int) -> list[str | None]:
        return [None if pair[size] is None else repr(100 + sign * pair[size] / 100) for pair in costs.values()]

    other = [f"{300 + index}.5" for index in range(len(costs))]
    data = {
        name: {"slippage_1k": side(0, sign), "slippage_5k": other, "slippage_10k": side(1, sign)}
        for name, sign in (("ask", 1), ("bid", -1))
    }
    return {"result": {"timestamp": list(costs), "data": data, "more": False}, "errors": []}


def hour_costs(
    days: int = 4, cost1k: float | None = 5.0, cost10: float | None = 10.0
) -> dict[int, tuple[float | None, float | None]]:
    """`(cost1k, cost10)` at each hour of the `days` days to 2026-03-31, by its stamp in epoch seconds."""
    return {int(hour.timestamp()): (cost1k, cost10) for hour in panel_hours(days)}


def write_costs(raw: Path, contract: str, costs: Mapping[int, tuple[float | None, float | None]]) -> None:
    """`contract`'s 16 cost windows and their `done.json`: each stamp of `costs` in the answer of the window that holds it,
    both ends the window's own, so that the hour one window ends on and the next begins on is told by both."""
    folder = raw / "cost" / contract
    for since, to in COST_WINDOWS:
        inside = {stamp: pair for stamp, pair in costs.items() if since <= stamp <= to}
        save_answer(folder / f"{since}.json.gz", cost_answer(inside))
    (folder / "done.json").write_text(json.dumps({"windows": len(COST_WINDOWS)}))


def raw_pages(
    root: Path,
    *,
    names: Sequence[str] = NAMES,
    trade: Mapping[str, Sequence[Sequence[dict]]] | None = None,
    mark: Mapping[str, Sequence[Sequence[dict]]] | None = None,
    costs: Mapping[str, Mapping[int, tuple[float | None, float | None]]] | None = None,
) -> Path:
    """The raw directory of a whole fetch of `names`, made under `root`: each contract's trade and mark pages and its 16
    cost windows, each with its `done.json`. A contract `trade`, `mark` or `costs` names gets what it is given there;
    every other gets one page of a candle on each hour of `panel_frames`' four days, traded on the trade side, and a
    cost of 5.0 bp at 1,000 USD and 10.0 bp at 10,000 USD on each of those hours with no stamp elsewhere."""
    raw = root / "raw"
    hours = panel_hours()
    for name in names:
        traded = [candle(at, 100.0 + index) for index, at in enumerate(hours)]
        marked = [candle(at, 100.5 + index, volume="0") for index, at in enumerate(hours)]
        write_series(raw, "trade", name, (trade or {}).get(name, [traded]))
        write_series(raw, "mark", name, (mark or {}).get(name, [marked]))
        write_costs(raw, name, (costs or {}).get(name, hour_costs()))
    return raw
