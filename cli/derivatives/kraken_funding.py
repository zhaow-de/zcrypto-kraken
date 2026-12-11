from __future__ import annotations

import hashlib
import json
import math
import os
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path

import polars as pl

from cli.data.manifest import build_manifest, series_entry
from cli.derivatives.errors import DerivativesError
from cli.ohlc.dataset import write_parquet

_HOUR = timedelta(hours=1)


def _utc(text: str) -> datetime:
    stamp = datetime.fromisoformat(text)
    if stamp.tzinfo is None:
        raise ValueError(f"the stamp {text} carries no offset")
    return stamp.astimezone(UTC)


def _parse_rates(path: Path, body: bytes) -> tuple[pl.DataFrame, list[str]]:
    """The funding series in `body`, the bytes of `path`, and the settlement of each hour it lacks."""
    try:
        rates = [(_utc(row["timestamp"]), float(row["relativeFundingRate"])) for row in json.loads(body)["rates"]]
    except (KeyError, TypeError, ValueError) as exc:
        raise DerivativesError(f"{path}: not a funding answer: {exc}") from exc
    if not rates:
        raise DerivativesError(f"{path}: holds no rate")
    for stamp, rate in rates:
        if not math.isfinite(rate):
            raise DerivativesError(f"{path}: the rate stamped {stamp} is not finite: {rate}")

    missing = []
    for (before, _), (after, _) in pairwise(rates):
        if after - before not in (_HOUR, 2 * _HOUR):
            raise DerivativesError(f"{path}: the stamp {after} comes neither one hour nor two after {before}")
        if after - before == 2 * _HOUR:
            missing.append(after.isoformat())  # the missing hour settles as the next one starts

    frame = pl.DataFrame(
        {
            # Kraken's historical-funding-rates page defines `timestamp` as "Start of the period to which the funding
            # rate applies.", so the rate settles an hour after it.
            "ts": [stamp + _HOUR for stamp, _ in rates],
            "funding_rate": [rate for _, rate in rates],
            "interval_hours": [1] * len(rates),
        },
        schema={"ts": pl.Datetime("us", "UTC"), "funding_rate": pl.Float64, "interval_hours": pl.Int64},
    )
    return frame, missing


def freeze_kraken_funding(raw: Mapping[str, Path], out_root: Path, *, written_at: str, source: str) -> dict:
    """Freeze `raw`, each symbol's saved historical-funding-rates answer, into `out_root`, a directory this call makes;
    the manifest. Every read and refusal comes before `out_root` is made."""
    if os.path.lexists(out_root):
        raise DerivativesError(f"{out_root} exists; a frozen set is written once")

    frames: dict[str, pl.DataFrame] = {}
    raw_sha256: dict[str, str] = {}
    missing_hours: dict[str, list[str]] = {}
    for symbol, path in raw.items():
        body = path.read_bytes()
        raw_sha256[path.name] = hashlib.sha256(body).hexdigest()
        frames[f"{symbol}/funding.parquet"], missing_hours[symbol] = _parse_rates(path, body)
    manifest = build_manifest(
        {relpath: series_entry(frame, relpath) for relpath, frame in frames.items()},
        written_at=written_at,
        provenance={"source": source, "raw_sha256": raw_sha256, "missing_hours": missing_hours},
    )

    for relpath, frame in frames.items():
        write_parquet(frame, out_root / relpath)
    (out_root / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))
    return manifest
