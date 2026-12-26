"""The hourly set frozen from its raw answers (docs/specs/00185-perps-programme-design.md D5): each panel contract's hourly
trade and mark candles and its recorded cost of a 10,000 USD order, as `kraken_candles` saved them. The recorded cost of
a 1,000 USD order, read from the same answers by the same lines, is held to the panel set's own before anything is
written, which is all that holds the 10,000 USD one to the venue's record."""

from __future__ import annotations

import gzip
import json
import math
import zlib
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

import polars as pl

from cli.alpha.perp_list import WINDOW_HOURS, Panel, conditions, month_rows
from cli.derivatives import kraken_candles, perp_panel, ranking_sets
from cli.derivatives.errors import DerivativesError

SET, MISSING_SHARE = "kraken-futures-hourly", 0.05

_HOUR = ["ts", "contract"]
_PRICES = ("open", "high", "low", "close")
_CANDLE = {"time": pl.Int64} | dict.fromkeys((*_PRICES, "volume"), pl.String)
_SIZES = {"1k": "slippage_1k", "10k": "slippage_10k"}
_QUOTES = [(size, side) for size in _SIZES for side in ("ask", "bid")]


def _at(ts: datetime) -> str:
    return f"{ts:%Y-%m-%dT%H:%MZ}"


def _answer(path: Path) -> object:
    try:
        return json.loads(gzip.decompress(path.read_bytes()))
    except (OSError, EOFError, zlib.error, ValueError) as exc:
        raise DerivativesError(f"{path} cannot be read as a saved answer: {exc}") from exc


def _count(folder: Path, key: str, what: str) -> object:
    """What `folder`'s `done.json` counts under `key`; a folder without one was not fetched whole."""
    done = folder / "done.json"
    if not done.is_file():
        raise DerivativesError(f"{what}: no done.json in {folder}, so its fetch did not finish")
    try:
        return json.loads(done.read_bytes())[key]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise DerivativesError(f"{done} cannot be read as a count of {key}: {exc}") from exc


def _series(folder: Path, series: str) -> list[pl.DataFrame]:
    """The candles of each saved page of one series, held to the chain the fetch pages by: the pages numbered from 1 with
    none missing, the first asked from `kraken_candles.FIRST` and each later one from an hour after the last candle of
    the page before, `done.json` counting them and the last saying `more_candles` false."""
    counted = _count(folder, "pages", series)
    saved = sorted(folder.glob("*.json.gz"))
    frames, more = [], None
    follows: int | None = int(kraken_candles.FIRST.timestamp())
    for page, path in enumerate(saved, 1):
        number, _, cursor = path.name.removesuffix(".json.gz").partition("-")
        if number != f"{page:04d}":
            raise DerivativesError(f"{series}: page {page} is missing")
        if cursor != str(follows):
            raise DerivativesError(f"{series}: page {page} was asked from {cursor}, where its chain asks from {follows}")
        answer = _answer(path)
        listed = answer.get("candles") if isinstance(answer, dict) else None
        if not isinstance(listed, list):
            raise DerivativesError(f"{series}: page {page} holds no list of candles")
        with ranking_sets._reading(f"{series}: page {page}"):
            frame = pl.DataFrame(listed, schema=_CANDLE)
        last = frame["time"][-1] if frame.height else None
        follows = None if last is None else last // 1000 + 3600
        more = answer.get("more_candles")
        frames.append(frame)
    if counted != len(saved):
        raise DerivativesError(f"{series}: done.json counts {counted} pages, and {len(saved)} are saved")
    if more is not False:
        raise DerivativesError(f"{series}: page {len(saved)}, the last, does not say more_candles false")
    return frames


def candles(raw: Path, tick: str, contracts: Sequence[str]) -> pl.DataFrame:
    """`contracts`' hourly `tick` candles from the pages under `raw`, one row a contract-hour, by `ts` then `contract`:
    `ts`, `contract`, the four prices and `volume`. A candle met twice and told alike is one row. Where a series ends, and
    whether its hours are contiguous, is the service's and is not read."""
    where = f"the {tick} candles"
    frames = [pl.DataFrame(schema={"contract": pl.String} | _CANDLE)]
    for contract in contracts:
        sheets = _series(raw / tick / contract, f"{where} of {contract}")
        frames += [sheet.select(pl.lit(contract).alias("contract"), pl.all()) for sheet in sheets]
    told = pl.concat(frames).select(
        pl.from_epoch("time", "ms").cast(pl.Datetime("us")).dt.replace_time_zone("UTC").alias("ts"),
        "contract",
        pl.col(*_PRICES, "volume").cast(pl.Float64, strict=False),
    )
    refuse = ranking_sets._refuse
    refuse(told, pl.col("ts") != pl.col("ts").dt.truncate("1h"), where, "a stamp off the hour")
    refuse(told, pl.col("ts") > kraken_candles.END, where, f"a candle after {_at(kraken_candles.END)}")
    refuse(told, ranking_sets._no_price(*_PRICES), where, "a price that is no number above 0")
    refuse(told, ~(pl.col("volume").is_finite() & (pl.col("volume") >= 0)), where, "a volume that is no number from 0 up")
    told = told.unique().sort(_HOUR)
    refuse(told, pl.struct(_HOUR).is_duplicated(), where, "an hour told twice and differently")
    return told


def _number(value: object) -> float | None:
    """`value` as a number where it is a string that reads as a finite one."""
    if not isinstance(value, str):
        return None
    try:
        number = float(value)
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def _window(path: Path, since: int, to: int, where: str) -> pl.DataFrame:
    """The rows of one window's answer: each stamp with the ask and the bid of the two sizes as numbers, a null left
    null, the service's form of a missing value."""
    answer = _answer(path)
    try:
        result = answer["result"]
        stamps = result["timestamp"]
        quotes = {(size, side): result["data"][side][_SIZES[size]] for size, side in _QUOTES}
    except (KeyError, TypeError) as exc:
        raise DerivativesError(f"{where}: no recorded-cost answer: it lacks {exc}") from exc
    if not all(isinstance(told, list) for told in (stamps, *quotes.values())):
        raise DerivativesError(f"{where}: no recorded-cost answer: its stamps or a size's asks or bids are no list")
    off = [stamp for stamp in stamps if not isinstance(stamp, int) or stamp % 3600]
    if off:
        raise DerivativesError(f"{where}: a stamp off the hour: {off[0]!r}")
    outside = [stamp for stamp in stamps if not since <= stamp <= to]
    if outside:
        raise DerivativesError(f"{where}: a stamp outside its window: {outside[0]}, and the window ends at {to}")
    columns: dict[str, list] = {"ts": stamps}
    for (size, side), told in quotes.items():
        if len(told) != len(stamps):
            raise DerivativesError(f"{where}: {len(told)} {side}s of {_SIZES[size]} for {len(stamps)} stamps")
        numbers = [_number(value) for value in told]
        unread = [value for value, number in zip(told, numbers, strict=True) if number is None and value is not None]
        if unread:
            raise DerivativesError(
                f"{where}: {'an ask' if side == 'ask' else 'a bid'} of {_SIZES[size]} that is neither a string that reads "
                f"as a number nor null: {unread[0]!r}"
            )
        columns[f"{side}_{size}"] = numbers
    return pl.DataFrame(columns, schema={"ts": pl.Int64} | {f"{side}_{size}": pl.Float64 for size, side in _QUOTES})


def _bp(size: str) -> pl.Expr:
    """The cost of `size` in bp a side, by the formula the panel set's `cost_bp` was built by
    (docs/reference/derivations/coin-ranking-checks.md); null where the ask and the bid give none."""
    a, b = pl.col(f"ask_{size}"), pl.col(f"bid_{size}")
    return pl.when((a >= b) & (b > 0)).then((a - b) / (a + b) * 1e4)


def recorded_costs(raw: Path, contracts: Sequence[str]) -> pl.DataFrame:
    """One row an hour that an answer under `raw` tells of one of `contracts`, by `ts` then `contract`: `cost1k_bp` and
    `cost10_bp`, the recorded cost of a 1,000 USD order and of a 10,000 USD one, each null where the answer gives none.
    A contract's files are those of `kraken_candles.cost_windows` from `perp_panel.START`, one a window."""
    windows = kraken_candles.cost_windows(perp_panel.START, kraken_candles.END)
    frames = [
        pl.DataFrame(schema={"ts": pl.Int64, "contract": pl.String} | {f"{side}_{size}": pl.Float64 for size, side in _QUOTES})
    ]
    for contract in contracts:
        where = f"the recorded cost of {contract}"
        folder = raw / "cost" / contract
        counted = _count(folder, "windows", where)
        names = {f"{since}.json.gz" for since, _ in windows}
        strays = sorted(names ^ {path.name for path in folder.iterdir() if path.name != "done.json"})
        if strays or counted != len(windows):
            what = (
                f"done.json counts {counted}"
                if not strays
                else f"{strays[0]} is {'missing' if strays[0] in names else 'none of them'}"
            )
            raise DerivativesError(f"{where}: its files are not those of its {len(windows)} windows: {what}")
        for since, to in windows:
            rows = _window(folder / f"{since}.json.gz", since, to, f"{where} from {since}")
            frames.append(rows.select("ts", pl.lit(contract).alias("contract"), pl.exclude("ts")))
    told = (
        pl.concat(frames)
        .unique()
        .with_columns(pl.from_epoch("ts", "s").cast(pl.Datetime("us")).dt.replace_time_zone("UTC"))
        .sort(_HOUR)
    )
    twice = told.filter(pl.struct(_HOUR).is_duplicated())
    if twice.height:
        raise DerivativesError(f"the recorded cost of {twice['contract'][0]}: two windows tell {_at(twice['ts'][0])} differently")
    return told.select(*_HOUR, cost1k_bp=_bp("1k"), cost10_bp=_bp("10k"))


def missing_share(panel: Panel) -> tuple[int, int]:
    """`(n, m)`: of the contract-months, over `panel`'s month starts, that pass the list's lines `open`, `cost` and
    `funding`, `m` in all and `n` with no trade candle in the 720 hours before the month."""
    n = m = 0
    for row in month_rows(panel):
        lines = conditions(panel, row)
        passing = lines["open"] & lines["cost"] & lines["funding"]
        quiet = ~panel.usd[row - WINDOW_HOURS : row].any(axis=0)
        n, m = n + int((passing & quiet).sum()), m + int(passing.sum())
    return n, m


def freeze_futures_hourly(*, raw: Path, panel_dir: Path, out_root: Path, written_at: str, source: str) -> dict:
    """Freeze the raw answers under `raw`, for the contracts of the panel set at `panel_dir`, into `out_root`, a directory
    this call makes: `trade.parquet`, the candles with a volume above zero, `mark.parquet` and `cost10.parquet`, each by
    `ts` then `contract`, and the manifest. The set's counts. Every refusal comes before `out_root` is made."""
    ranking_sets._refuse_existing(out_root)
    panel = {name: pl.read_parquet(panel_dir / f"{name}.parquet") for name in ("contracts", "costs", "funding")}
    names = panel["contracts"]["contract"].sort().to_list()
    told = candles(raw, "trade", names)
    trade = told.filter(pl.col("volume") > 0)
    mark = candles(raw, "mark", names).drop("volume")
    costs = recorded_costs(raw, names)
    cost10 = costs.filter(pl.col("cost10_bp").is_not_null()).select(*_HOUR, "cost10_bp")

    answered = costs.filter(pl.col("cost1k_bp").is_not_null())
    held = panel["costs"].filter(pl.col("cost_bp").is_not_null())
    both = answered.join(held, on=_HOUR).sort(_HOUR)
    apart = both.filter((pl.col("cost1k_bp") - pl.col("cost_bp")).abs() > 1e-4)
    if apart.height:
        raise DerivativesError(
            f"the answers' cost of a 1,000 USD order is not the panel's: {apart.height} of {both.height} hours both hold "
            f"differ, the first {apart['contract'][0]} at {_at(apart['ts'][0])}"
        )
    if both.is_empty():
        raise DerivativesError("the answers' cost of a 1,000 USD order and the panel's: no hour holds both")
    unanswered = held.filter(pl.col("ts") >= perp_panel.START).join(answered, on=_HOUR, how="anti").sort(_HOUR)
    panel_only = unanswered.height
    if panel_only > 0:
        raise DerivativesError(
            f"panel hours without an answered cost: {panel_only}, the first {unanswered['contract'][0]} at {_at(unanswered['ts'][0])}"
        )

    built = perp_panel.build(
        contracts=panel["contracts"], costs=panel["costs"], cost10=cost10, funding=panel["funding"], trade=trade, mark=mark
    )
    n, m = missing_share(built)
    if n > MISSING_SHARE * m:
        raise DerivativesError(
            f"{n} of {m} contract-months that pass the list's other lines have no trade candle, above {MISSING_SHARE:.0%}"
        )

    counts = {
        "zero_volume_dropped": told.height - trade.height,
        "without_10k": costs.filter(pl.col("cost1k_bp").is_not_null() & pl.col("cost10_bp").is_null()).height,
        "panel_only": panel_only,
    }
    raw_files = sum(len(list((raw / part / name).glob("*.json.gz"))) for part in (*kraken_candles.TICKS, "cost") for name in names)
    provenance = {"source": source, "raw_files": raw_files, "missing": {"n": n, "m": m}} | counts
    ranking_sets._write({"trade.parquet": trade, "mark.parquet": mark, "cost10.parquet": cost10}, out_root, written_at, provenance)
    return {"trade": trade.height, "mark": mark.height, "cost10": cost10.height, "missing": (n, m)} | counts
