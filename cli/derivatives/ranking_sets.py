from __future__ import annotations

import hashlib
import json
import os
import re
import zipfile
from collections.abc import Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import UTC, date, datetime
from pathlib import Path

import polars as pl

from cli.data.manifest import build_manifest, series_entry
from cli.derivatives.errors import DerivativesError
from cli.ohlc.dataset import write_parquet

_TS = pl.Datetime("us", "UTC")
_LAST_DAY = datetime(2026, 3, 31, tzinfo=UTC)
_END = datetime(2026, 4, 1, tzinfo=UTC)
# The first trade, at 01:00 on 2023-10-01, needs the price of the day before.
_FROM = datetime(2023, 9, 30, tzinfo=UTC)
_FIRST_QUARTER = "2023Q4"
_FUNDING_FLOOR = 0.99

_ARCHIVE_NAME = {"BTC": "XBT", "DOGE": "XDG"}
# Archive names that end in `USD` and are priced in PYUSD, PYUSD, RLUSD and AUSD.
_NOT_IN_USD = ("ETHPY", "XBTPY", "XRPRL", "XBTA")
_PRICES = ("open", "high", "low", "close")
_ARCHIVE_COLUMNS = {"ts": pl.Int64, **dict.fromkeys((*_PRICES, "volume"), pl.Float64), "trades": pl.String}


@contextmanager
def _reading(where: str) -> Iterator[None]:
    try:
        yield
    except (AttributeError, KeyError, TypeError, ValueError, zipfile.BadZipFile, pl.exceptions.PolarsError) as exc:
        raise DerivativesError(f"{where}: not in the expected shape: {exc}") from exc


def _refuse(frame: pl.DataFrame, bad: pl.Expr, where: str, why: str) -> None:
    """Refuse `frame` where `bad` holds for a row, or is null for one, as it is over a missing number."""
    rows = frame.filter(bad.fill_null(True))
    if rows.height:
        raise DerivativesError(f"{where}: {why}: {rows.height} of {frame.height}, the first {' '.join(map(str, rows.row(0)))}")


def _no_price(*columns: str) -> pl.Expr:
    # polars orders NaN above every number, so `> 0` alone lets it through.
    return pl.any_horizontal(~(pl.col(*columns).is_finite() & (pl.col(*columns) > 0)))


def _refuse_existing(out_root: Path) -> None:
    if os.path.lexists(out_root):
        raise DerivativesError(f"{out_root} exists; a frozen set is written once")


def _sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _write(frames: Mapping[str, pl.DataFrame], out_root: Path, written_at: str, provenance: dict) -> dict:
    series = {relpath: series_entry(frame, relpath) for relpath, frame in frames.items()}
    manifest = build_manifest(series, written_at=written_at, provenance=provenance)
    for relpath, frame in frames.items():
        write_parquet(frame, out_root / relpath)
    (out_root / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))
    return manifest


def _bars(body: bytes, where: str) -> pl.DataFrame:
    with _reading(where):
        bars = pl.read_csv(body, has_header=False, schema=_ARCHIVE_COLUMNS)
    # A row short of one field is read with its trade count as the volume.
    _refuse(bars, pl.col("trades").is_null(), where, "a row without its seventh field")
    bars = bars.with_columns(pl.from_epoch("ts", "s").dt.replace_time_zone("UTC"))
    _refuse(bars, pl.col("ts") >= _END, where, "a row after 2026-03-31")
    _refuse(bars, pl.col("ts") != pl.col("ts").dt.truncate("1d"), where, "a stamp off midnight")
    _refuse(bars, _no_price(*_PRICES), where, "a price that is no number above 0")
    inside = (pl.col("high") < pl.max_horizontal("open", "close")) | (pl.col("low") > pl.min_horizontal("open", "close"))
    _refuse(bars, inside, where, "a high or a low inside the open and the close")
    _refuse(bars, ~(pl.col("volume").is_finite() & (pl.col("volume") >= 0)), where, "a volume that is no number from 0 up")
    return bars


def freeze_usd_daily(archives: Sequence[Path], out_root: Path, *, written_at: str, source: str) -> dict:
    """Freeze the daily bars of every USD pair in `archives`, Kraken's zips in order of time, into `out_root`, a directory this
    call makes; the manifest. A day that several tell is the last one's. Every refusal comes before `out_root` is made."""
    _refuse_existing(out_root)

    tellings = []
    for archive in archives:
        with _reading(archive.name), zipfile.ZipFile(archive) as z:
            for entry in z.namelist():
                name = re.fullmatch(r"(?:.*/)?([^/]+)USD_1440\.csv", entry)
                if name is None or name[1] in _NOT_IN_USD or entry.startswith("__MACOSX/"):
                    continue
                bars = _bars(z.read(entry), f"{archive.name}/{entry}")
                tellings.append(bars.select("ts", pl.lit(name[1]).alias("pair"), *_PRICES, "volume"))
    if not any(bars.height for bars in tellings):
        raise DerivativesError(f"{', '.join(archive.name for archive in archives)}: no bar of a USD pair")
    told = pl.concat(tellings)
    bars = told.unique(subset=["ts", "pair"], keep="last", maintain_order=True).sort("ts", "pair")
    differently = told.unique().group_by("ts", "pair").len().filter(pl.col("len") > 1).group_by("pair").len().sort("pair")

    provenance = {
        "source": source,
        "raw_sha256": {archive.name: _sha256(archive) for archive in archives},
        "days_told_differently": dict(differently.iter_rows()),
    }
    return _write({"bars.parquet": bars}, out_root, written_at, provenance)


def _stack(answers: Mapping[str, Mapping[str, float | None]], contracts: Iterable[str], value: str) -> pl.DataFrame:
    """A row for each stamp, still text, that `answers` tells of one of `contracts`."""
    schema = {"ts": pl.String, value: pl.Float64}
    told = ((contract, answers.get(contract, {})) for contract in contracts)
    return pl.concat(
        pl.DataFrame({"ts": list(hours), value: list(hours.values())}, schema=schema).select(
            pl.lit(contract).alias("contract"), "ts", value
        )
        for contract, hours in told
    )


def _hours(frame: pl.DataFrame, where: str) -> pl.DataFrame:
    _refuse(frame, pl.col("ts") >= _END, where, "a row after 2026-03-31")
    _refuse(frame, pl.col("ts") != pl.col("ts").dt.truncate("1h"), where, "a stamp off the hour")
    return frame


def _told_once(frame: pl.DataFrame, where: str) -> pl.DataFrame:
    frame = frame.unique()
    _refuse(frame, pl.struct("contract", "ts").is_duplicated(), where, "an hour told twice and differently")
    return frame


def _rates(frame: pl.DataFrame, where: str) -> pl.DataFrame:
    frame = _hours(frame, where).filter(pl.col("ts") >= _FROM)
    _refuse(frame, ~pl.col("funding_rate").is_finite(), where, "a value that is no number")
    return _told_once(frame, where)


def freeze_futures_panel(
    *,
    universe: Path,
    lists: Path,
    export: Path,
    service: Path,
    costs: Path,
    marks: Path,
    out_root: Path,
    written_at: str,
    source: str,
) -> dict:
    """Freeze the contracts of `universe` that have a USD pair, their 01:00 marks, costs and funding into `out_root`, a directory
    this call makes; the manifest. `ts` in `funding` and `costs` is the start of the hour, where `kraken_funding.py` stamps a rate
    at its settlement. Every refusal comes before `out_root` is made."""
    _refuse_existing(out_root)
    raw_sha256 = {export.name: _sha256(export)}

    def read(path: Path):
        body = path.read_bytes()
        raw_sha256[path.name] = hashlib.sha256(body).hexdigest()
        with _reading(path.name):
            return json.loads(body)

    dates = read(universe)
    with _reading(universe.name):
        contracts = pl.DataFrame(
            [
                (
                    _LAST_DAY,  # every row's stamp, so that no opening day shows in the set's span
                    contract,
                    _ARCHIVE_NAME.get(told["base"], told["base"]),
                    date.fromisoformat(told["open"]),
                    None if told["close"] is None else date.fromisoformat(told["close"]),
                )
                for contract, told in sorted(dates.items())
                if told["spot_first"] is not None
            ],
            schema={"ts": _TS, "contract": pl.String, "pair": pl.String, "opened": pl.Date, "closed": pl.Date},
            orient="row",
        )
    closed = dict(contracts.select("contract", "closed").iter_rows())

    quarters = read(lists)
    with _reading(lists.name):
        listed = [
            (contract, datetime(int(quarter[:4]), 3 * int(quarter[5:]) - 2, 1, tzinfo=UTC))
            for quarter, members in quarters.items()
            if quarter >= _FIRST_QUARTER
            for contract in members
        ]
    ever_listed = sorted({contract for contract, _ in listed})
    for contract in ever_listed:
        if contract not in closed:
            raise DerivativesError(f"{lists.name}: {contract} is listed and has no USD pair")
    listed_hours = (
        pl.DataFrame(listed, schema={"contract": pl.String, "start": _TS}, orient="row")
        .join(contracts.select("contract", pl.col("closed").cast(pl.Datetime("us")).dt.replace_time_zone("UTC")), on="contract")
        .with_columns(end=pl.min_horizontal(pl.col("start").dt.offset_by("1q"), "closed"))
        .select("contract", pl.datetime_ranges("start", "end", "1h", closed="left").alias("ts"))
        .explode("ts")
    )
    if listed_hours.is_empty():
        raise DerivativesError(f"{lists.name}: no listed hour from {_FIRST_QUARTER} on")

    hour = ["contract", "ts"]
    with _reading(export.name), zipfile.ZipFile(export) as z:
        entries = set(z.namelist())
        exported = pl.concat(
            pl.read_csv(
                z.read(f"exports/{contract}.csv"),
                columns=["timestamp", "relative_rate"],
                schema_overrides={"timestamp": pl.String, "relative_rate": pl.Float64},
            ).select(
                pl.lit(contract).alias("contract"),
                pl.col("timestamp").str.to_datetime("%Y-%m-%d %H:%M:%S", time_unit="us", time_zone="UTC").alias("ts"),
                pl.col("relative_rate").alias("funding_rate"),
            )
            for contract in closed
            if f"exports/{contract}.csv" in entries
        )
    exported = _rates(exported, export.name)
    answers = read(service)
    with _reading(service.name):
        served = _stack(answers, closed, "funding_rate").with_columns(
            pl.col("ts").str.to_datetime("%Y-%m-%dT%H:%M:%SZ", time_unit="us", time_zone="UTC")
        )
    served = _rates(served, service.name)
    both = exported.join(served, on=hour, suffix="_served")
    apart = (pl.col("funding_rate") - pl.col("funding_rate_served")).abs()
    _refuse(
        both,
        apart > 1e-12 + 1e-6 * pl.col("funding_rate_served").abs(),
        f"{export.name} and {service.name}",
        "the export and the service differ",
    )
    funding = pl.concat([exported, served.join(exported, on=hour, how="anti")])
    held = listed_hours.join(funding, on=hour, how="semi").height
    if held / listed_hours.height < _FUNDING_FLOOR:
        raise DerivativesError(f"funding: {held} of {listed_hours.height} listed hours held, under {_FUNDING_FLOOR:.0%}")

    answers = read(costs)
    with _reading(costs.name):
        paid = (
            _stack(answers, closed, "cost_bp")
            .drop_nulls("cost_bp")
            .with_columns(pl.from_epoch(pl.col("ts").cast(pl.Int64), "s").dt.replace_time_zone("UTC"))
        )
    paid = _hours(paid, costs.name)
    _refuse(paid, ~(pl.col("cost_bp").is_finite() & (pl.col("cost_bp") >= 0)), costs.name, "a cost that is no number from 0 up")
    paid = _told_once(paid, costs.name)

    candles = [pl.DataFrame(schema={"contract": pl.String, "ts": _TS, "open": pl.String})]
    for contract in closed:
        path = marks / f"{contract}.json"
        if path.is_file():
            answer = read(path)
            with _reading(path.name):
                candles.append(
                    pl.DataFrame(answer["candles"], schema={"time": pl.Int64, "open": pl.String}).select(
                        pl.lit(contract).alias("contract"),
                        pl.from_epoch("time", "ms").cast(pl.Datetime("us")).dt.replace_time_zone("UTC").alias("ts"),
                        "open",
                    )
                )
    priced = (
        _hours(pl.concat(candles), marks.name)
        .filter(pl.col("ts").dt.hour() == 1, pl.col("ts") >= _FROM)
        .with_columns(mark=pl.col("open").cast(pl.Float64, strict=False))
    )
    _refuse(priced, _no_price("mark"), marks.name, "a price that is no number above 0")
    priced = _told_once(priced.drop("open"), marks.name)
    needed = ((funding, "funding: no hour"), (paid, f"{costs.name}: no cost"), (priced, f"{marks.name}: no 01:00 price"))
    for rows, none in needed:
        if untold := sorted(set(ever_listed) - set(rows["contract"].unique())):
            raise DerivativesError(f"{none} of the listed {untold[0]}")

    frames = {
        "contracts.parquet": contracts,
        "marks.parquet": priced.select("ts", "contract", "mark").sort("ts", "contract"),
        "costs.parquet": paid.select("ts", "contract", "cost_bp").sort("ts", "contract"),
        "funding.parquet": funding.select("ts", "contract", "funding_rate").sort("ts", "contract"),
    }
    counts = {"listed_hours": listed_hours.height, "listed_hours_held": held, "hours_both_hold": both.height}
    return _write(frames, out_root, written_at, {"source": source, "raw_sha256": raw_sha256, "funding": counts})
