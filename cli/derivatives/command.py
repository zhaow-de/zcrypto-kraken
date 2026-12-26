"""The `zcrypto derivatives` Typer sub-app: the hourly set's fetch and freeze, the monthly list's count and the forward
recorder's ticks. Wiring, each command's last line and its exit code; what a command does is its module's."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Optional

import numpy as np
import typer

from cli.alpha.perp_list import Refusal, month_list, month_rows
from cli.config import ConfigError, load_config, resolve_data_dir
from cli.derivatives import forward_recorder, hourly_set, kraken_candles, perp_panel
from cli.derivatives.errors import DerivativesError
from cli.logging import get_logger
from cli.registry.errors import RegistryError
from cli.registry.observed import ObservedReader

logger = get_logger("derivatives.command")

derivatives_app = typer.Typer(
    no_args_is_help=True,
    help="Kraken perpetuals: fetch and freeze the hourly candle set, count the monthly tradable list, record the forward set.",
)

STAGING = Path(__file__).resolve().parents[2] / ".local" / "forward-record"

_FIRST_MONTH, _MIN_LISTED = "2024-01", 15
_PANEL_SET = "kraken-futures-panel"
_SET_FILES = {
    _PANEL_SET: ("contracts.parquet", "costs.parquet", "funding.parquet"),
    hourly_set.SET: ("trade.parquet", "mark.parquet", "cost10.parquet"),
}
_REFUSALS = (DerivativesError, Refusal, RegistryError)
_DATA_ROOT_OPTION = typer.Option(
    None, "--data-root", help="The data root the sets are under; the configured data_dir when omitted."
)


def _abort(message: str) -> typer.Exit:
    """Usage: `raise _abort(...)` -- it RETURNS the exception."""
    logger.error(message)
    return typer.Exit(code=1)


def _root(given: Path | None) -> Path:
    if given is not None:
        return given
    try:
        return resolve_data_dir(load_config())
    except ConfigError as exc:
        raise _abort(str(exc)) from exc


@contextmanager
def _reading(data_root: Path, *sets: str) -> Iterator[None]:
    """A read of the frozen `sets` under `data_root`: refused where one has no manifest there, and where a file the
    read opens is missing, each missing one of `_SET_FILES` named by its path."""
    for name in sets:
        if not (data_root / name / "manifest.json").is_file():
            raise DerivativesError(f"the data root {data_root} holds no {name} set: --data-root names the root that holds it")
    try:
        yield
    except FileNotFoundError as exc:
        gone = [path for name in sets for file in _SET_FILES[name] if not (path := data_root / name / file).is_file()]
        which = ", ".join(map(str, gone)) if gone else exc
        raise DerivativesError(f"the {' or '.join(sets)} set under {data_root} lacks a file: {which}") from exc


def _panel_names(data_root: Path) -> list[str]:
    with _reading(data_root, _PANEL_SET):
        return ObservedReader(data_root).read_series(_PANEL_SET, "contracts.parquet")["contract"].sort().to_list()


@derivatives_app.command("hourly-fetch")
def hourly_fetch(
    raw: Path = typer.Option(..., "--raw", help="The directory the answers are kept under, as they came; a later run resumes it."),
    pause: float = typer.Option(0.3, "--pause", help="Seconds between two requests."),
    data_root: Optional[Path] = _DATA_ROOT_OPTION,
) -> None:
    """Fetch the hourly trade and mark candles, and the recorded cost, of each contract of the panel set.

    A series or a contract's cost already whole under --raw is asked nothing. Prints the counts of the run; exits 1 on a
    refusal.
    """
    root = _root(data_root)
    try:
        names = _panel_names(root)
        get = kraken_candles.getter()
        candles = kraken_candles.fetch_candles(names, raw, get=get, pause=pause)
        costs = kraken_candles.fetch_costs(names, raw, start=perp_panel.START, get=get, pause=pause)
    except _REFUSALS as exc:
        raise _abort(str(exc)) from exc
    typer.echo(
        f"hourly-fetch: contracts={candles['contracts']} pages={candles['pages']} skipped={candles['skipped']} "
        f"cost windows={costs['windows']} cost skipped={costs['skipped']}"
    )


@derivatives_app.command("hourly-freeze")
def hourly_freeze(
    raw: Path = typer.Option(..., "--raw", help="The directory a whole hourly-fetch kept its answers under."),
    data_root: Optional[Path] = _DATA_ROOT_OPTION,
) -> None:
    """Freeze the fetched answers into the hourly set under the data root, a directory the run makes.

    Prints the set's counts; exits 1 on a refusal, with nothing written.
    """
    root = _root(data_root)
    try:
        with _reading(root, _PANEL_SET):
            counts = hourly_set.freeze_futures_hourly(
                raw=raw,
                panel_dir=root / _PANEL_SET,
                out_root=root / hourly_set.SET,
                written_at=datetime.now(UTC).isoformat(timespec="seconds"),
                source=kraken_candles.BASE,
            )
    except _REFUSALS as exc:
        raise _abort(str(exc)) from exc
    quiet, passing = counts["missing"]
    typer.echo(
        f"hourly-freeze: trade={counts['trade']} mark={counts['mark']} cost10={counts['cost10']} "
        f"zero-volume dropped={counts['zero_volume_dropped']} without a trade candle={quiet} of {passing} "
        f"without a 10,000 USD cost={counts['without_10k']} panel hours without an answered cost={counts['panel_only']}"
    )


@derivatives_app.command("list-count")
def list_count(data_root: Optional[Path] = _DATA_ROOT_OPTION) -> None:
    """Print how many contracts the tradable list holds at each month start of the panel, and the least of them.

    Exits 1 when a month from 2024-01 on lists fewer than 15, and on a refusal.
    """
    root = _root(data_root)
    try:
        with _reading(root, _PANEL_SET, hourly_set.SET):
            panel = perp_panel.load(ObservedReader(root))
        counts = []
        for row in month_rows(panel):
            month = str(np.datetime64(panel.hour0 + row, "h").astype("datetime64[M]"))
            counts.append((int(month_list(panel, row).sum()), month))
    except _REFUSALS as exc:
        raise _abort(str(exc)) from exc
    for count, month in counts:
        typer.echo(f"{month} {count}")
    least, where = min(counts)
    typer.echo(f"list-count: least {least} in {where}")
    if any(month >= _FIRST_MONTH and count < _MIN_LISTED for count, month in counts):
        raise _abort(f"a month from {_FIRST_MONTH} on lists fewer than {_MIN_LISTED} contracts")


@derivatives_app.command("forward-record")
def forward_record(
    daily: bool = typer.Option(
        False, "--daily", help="Record the daily part, which takes a UTC day once; without it, the hourly part."
    ),
    since: Optional[str] = typer.Option(
        None, "--since", help="With --daily: ask from this YYYY-MM-DD day on, on a day already taken too."
    ),
    staging: Optional[Path] = typer.Option(
        None,
        "--staging",
        help="Where a tick is assembled before it is published, on the data root's device; .local/forward-record under "
        "the checkout when omitted.",
    ),
    data_root: Optional[Path] = _DATA_ROOT_OPTION,
) -> None:
    """Record one tick of the forward set and publish it under the data root.

    Exits 0 once the tick is published, whatever it counts as failed or refused, and on a day whose daily tick is
    published already; exits 1 on a refusal, a part's held lock among them.
    """
    if since is not None and not daily:
        raise _abort("--since is the daily part's alone: give it with --daily")
    try:
        start = None if since is None else datetime.strptime(since, "%Y-%m-%d").replace(tzinfo=UTC)
    except ValueError as exc:
        raise typer.BadParameter(f"--since {since!r} is not a YYYY-MM-DD date") from exc
    root = _root(data_root)
    part = "daily" if daily else "hourly"
    try:
        done = forward_recorder.record(
            root,
            STAGING if staging is None else staging,
            part=part,
            now=datetime.now(UTC),
            since=start,
            panel_names=_panel_names(root) if daily else (),
            get=kraken_candles.getter(),
        )
    except _REFUSALS as exc:
        raise _abort(str(exc)) from exc
    tick = done["tick"]
    if tick is None:
        typer.echo(f"forward-record: part={part} already taken")
        return
    typer.echo(
        f"forward-record: part={part} tick={tick.parent.name}/{tick.name} answers={done['answers']} "
        f"failed={len(done['failed'])} refused={len(forward_recorder.counted(done['refused']))} left={len(done['left'])}"
    )
