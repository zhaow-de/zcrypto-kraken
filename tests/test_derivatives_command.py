"""`zcrypto derivatives` through its registered names, on a `tmp_path` data root and a getter of made-up answers: each
command's last line, and what it refuses."""

from __future__ import annotations

import fcntl
import functools
import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.__main__ import app
from cli.alpha.perp_list import Refusal
from cli.derivatives import command, forward_recorder, hourly_set, kraken_candles, perp_panel
from cli.derivatives.errors import DerivativesError
from tests.perp_fixtures import NAMES, candle, flat_panel, hour_costs, panel_frames, panel_hours, raw_pages, write_panel_set

runner = CliRunner()

_A, _B, _C = NAMES
_FIFTEEN = tuple(f"PF_{letter * 3}USD" for letter in "ABCDEFGHIJKLMNO")
_PANEL_SET = "kraken-futures-panel"
_FUTURES = "https://futures.kraken.com/derivatives/api/v3"
_INSTRUMENTS = f"{_FUTURES}/instruments"
_NO_CANDLE = b'{"candles":[],"more_candles":false}'
_NO_COST = b'{"result":{"timestamp":[],"data":{},"more":false}}'
_HOURLY_AT = datetime(2026, 6, 10, 9, 27, 5, tzinfo=UTC)
_DAILY_AT = datetime(2026, 4, 3, 0, 40, tzinfo=UTC)


def _lines(result) -> list[str]:
    return result.output.splitlines()


def _derivatives(*argv: object):
    return runner.invoke(app, ["derivatives", *map(str, argv)])


def _refused(result, message: str) -> None:
    """`result` is a refusal: the command's own exit 1, where a traceback is another exception's, and a last line
    ending in `message`."""
    assert isinstance(result.exception, SystemExit), repr(result.exception)
    assert result.exit_code == 1
    assert _lines(result)[-1].endswith(message), _lines(result)[-1]


def _manifests(root: Path) -> Path:
    """The two frozen sets as far as a command looks before a patched `perp_panel.load` reads them: each one's
    `manifest.json`."""
    for name in (_PANEL_SET, hourly_set.SET):
        (root / name).mkdir(parents=True)
        (root / name / "manifest.json").write_text("{}")
    return root


class _Venue:
    """The getter of a case, patched in for `kraken_candles.getter()`: an answer for each kind of URL the commands ask,
    a `DerivativesError` for a URL of `failing`, a refusal of status 404 for one of `refused`, every URL it was asked,
    in order, and how often the getter was made."""

    def __init__(self, listed: tuple[str, ...] = (), failing: tuple[str, ...] = (), refused: tuple[str, ...] = ()) -> None:
        self.listed, self.failing, self.refused = listed, failing, refused
        self.asked: list[str] = []
        self.made = 0

    def getter(self) -> _Venue:
        self.made += 1
        return self

    def __call__(self, url: str) -> bytes:
        self.asked.append(url)
        if url in self.failing:
            raise DerivativesError(f"the case gives no answer for {url}")
        if url in self.refused:
            raise kraken_candles.Refused(url, 404, b'{"error":"unknown"}')
        if url == _INSTRUMENTS:
            return json.dumps({"instruments": [{"symbol": symbol} for symbol in self.listed]}).encode()
        if url.startswith(f"{_FUTURES}/orderbook?"):
            return b'{"orderBook":{"bids":[[98,10],[99,5]],"asks":[[100,5],[101,10]]}}'
        if url.startswith(f"{_FUTURES}/historical-funding-rates?"):
            return b'{"rates":[]}'
        if url.startswith("https://api.kraken.com/"):
            return b'{"error":[],"result":{}}'
        if url in (f"{kraken_candles.BASE}/trade", f"{kraken_candles.BASE}/mark"):
            return b"[]"
        return _NO_COST if "/slippage?" in url else _NO_CANDLE


@pytest.fixture
def venue(monkeypatch: pytest.MonkeyPatch) -> _Venue:
    made = _Venue()
    monkeypatch.setattr(kraken_candles, "getter", made.getter)
    return made


def _book_url(symbol: str) -> str:
    return f"{_FUTURES}/orderbook?symbol={symbol}"


def _funding_url(symbol: str) -> str:
    return f"{_FUTURES}/historical-funding-rates?symbol={symbol}"


class _Now(datetime):
    """`datetime` for the command module, its `now` the case's own."""

    at = _HOURLY_AT

    @classmethod
    def now(cls, tz=None):
        return cls.at.astimezone(tz) if tz is not None else cls.at.replace(tzinfo=None)


@pytest.fixture
def recorder(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, venue: _Venue):
    """`forward-record` on `tmp_path` at the case's `now`, with no sleep between two requests; the set's directory."""
    monkeypatch.setattr(command, "datetime", _Now)
    monkeypatch.setattr(_Now, "at", _HOURLY_AT)
    monkeypatch.setattr(forward_recorder, "record", functools.partial(forward_recorder.record, sleep=lambda seconds: None))

    def record(*argv: object):
        return _derivatives("forward-record", *argv, "--data-root", tmp_path / "data", "--staging", tmp_path / "staging")

    record.root = tmp_path / "data" / forward_recorder.SET
    return record


def _index(tick: Path) -> dict:
    return json.loads((tick / "index.json").read_bytes())


def test_hourly_fetch_pages_the_panels_contracts_in_name_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, venue: _Venue
) -> None:
    root, raw = tmp_path / "data", tmp_path / "raw"
    write_panel_set(root, panel_frames(names=(_C, _B, _A)))
    for folder in (raw / "trade" / _A, raw / "mark" / _A, raw / "cost" / _A, raw / "cost" / _B):
        folder.mkdir(parents=True)
        (folder / "done.json").write_text("{}")
    paused = []
    for name in ("fetch_candles", "fetch_costs"):
        fetch = getattr(kraken_candles, name)
        monkeypatch.setattr(
            kraken_candles, name, lambda *given, _fetch=fetch, **named: paused.append(named["pause"]) or _fetch(*given, **named)
        )

    result = _derivatives("hourly-fetch", "--raw", raw, "--pause", 0, "--data-root", root)

    assert result.exit_code == 0, result.output
    assert _lines(result)[-1] == "hourly-fetch: contracts=3 pages=4 skipped=1 cost windows=16 cost skipped=2"
    assert (venue.made, paused) == (1, [0.0, 0.0])
    first, last = int(kraken_candles.FIRST.timestamp()), int(kraken_candles.END.timestamp())
    since = int(perp_panel.START.timestamp())
    assert venue.asked[:5] == [
        *(f"{kraken_candles.BASE}/{tick}/{name}/1h?from={first}&to={last}" for name in (_B, _C) for tick in ("trade", "mark")),
        kraken_candles.cost_url(_C, since, since + 60 * 86_400),
    ]
    assert len(venue.asked) == 20
    assert (raw / "trade" / _B / f"0001-{first}.json.gz").is_file()
    assert json.loads((raw / "cost" / _C / "done.json").read_bytes()) == {"windows": 16}


def test_hourly_freeze_writes_the_set_under_the_data_root(tmp_path: Path) -> None:
    root = tmp_path / "data"
    write_panel_set(root)
    quiet = [candle(at, 100.0 + index, volume="0" if index == 0 else "3") for index, at in enumerate(panel_hours())]
    raw = raw_pages(tmp_path, trade={_A: [quiet]}, costs={_B: hour_costs(cost10=None)})
    before = datetime.now(UTC).replace(microsecond=0)

    result = _derivatives("hourly-freeze", "--raw", raw, "--data-root", root)

    assert result.exit_code == 0, result.output
    assert _lines(result)[-1] == (
        "hourly-freeze: trade=287 mark=288 cost10=192 zero-volume dropped=1 without a trade candle=0 of 0 "
        "without a 10,000 USD cost=96 panel hours without an answered cost=0"
    )
    manifest = json.loads((root / hourly_set.SET / "manifest.json").read_bytes())
    assert manifest["provenance"]["source"] == kraken_candles.BASE
    written = datetime.fromisoformat(manifest["written_at"])
    assert written.utcoffset() is not None and before <= written <= datetime.now(UTC)
    assert manifest["written_at"] == written.isoformat(timespec="seconds")


def test_hourly_freeze_prints_each_of_the_freezes_figures(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    given = {}
    figures = {
        "trade": 11,
        "mark": 12,
        "cost10": 13,
        "zero_volume_dropped": 14,
        "missing": (15, 16),
        "without_10k": 17,
        "panel_only": 18,
    }
    monkeypatch.setattr(hourly_set, "freeze_futures_hourly", lambda **named: given.update(named) or figures)
    write_panel_set(tmp_path / "data")

    result = _derivatives("hourly-freeze", "--raw", tmp_path / "raw", "--data-root", tmp_path / "data")

    assert result.exit_code == 0, result.output
    assert _lines(result)[-1] == (
        "hourly-freeze: trade=11 mark=12 cost10=13 zero-volume dropped=14 without a trade candle=15 of 16 "
        "without a 10,000 USD cost=17 panel hours without an answered cost=18"
    )
    assert {name: given[name] for name in ("raw", "panel_dir", "out_root", "source")} == {
        "raw": tmp_path / "raw",
        "panel_dir": tmp_path / "data" / _PANEL_SET,
        "out_root": tmp_path / "data" / hourly_set.SET,
        "source": kraken_candles.BASE,
    }


def test_a_refusal_of_the_freeze_is_its_message_and_exit_1(tmp_path: Path) -> None:
    root = tmp_path / "data"
    write_panel_set(root)
    (root / hourly_set.SET).mkdir()

    result = _derivatives("hourly-freeze", "--raw", raw_pages(tmp_path), "--data-root", root)

    assert result.exit_code == 1
    assert _lines(result)[-1].endswith(f"{root / hourly_set.SET} exists; a frozen set is written once")


def _counted(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, short: slice | None = None):
    """`list-count` over a panel from 2023-09-30 of 15 contracts all listed in each of its months, 2023-11 to 2024-02, but
    for one whose cost is above the list's line in the rows of `short`."""
    panel = flat_panel(days=150, names=_FIFTEEN, hour0=471_120)
    if short is not None:
        panel.cost[short, 3] = 10.01
    monkeypatch.setattr(perp_panel, "load", lambda reader: panel)
    return _derivatives("list-count", "--data-root", _manifests(tmp_path / "data"))


def test_list_count_prints_each_months_count_and_the_least(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    result = _counted(monkeypatch, tmp_path)

    assert result.exit_code == 0, result.output
    assert _lines(result) == ["2023-11 15", "2023-12 15", "2024-01 15", "2024-02 15", "list-count: least 15 in 2023-11"]


def test_a_short_month_before_2024_01_does_not_count(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    result = _counted(monkeypatch, tmp_path, slice(768, 1488))

    assert result.exit_code == 0, result.output
    assert _lines(result) == ["2023-11 15", "2023-12 14", "2024-01 15", "2024-02 15", "list-count: least 14 in 2023-12"]


def test_a_short_month_from_2024_01_on_exits_1(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    result = _counted(monkeypatch, tmp_path, slice(1512, 2232))

    assert result.exit_code == 1
    assert _lines(result)[:5] == ["2023-11 15", "2023-12 15", "2024-01 14", "2024-02 15", "list-count: least 14 in 2024-01"]
    assert len(_lines(result)) == 6
    assert _lines(result)[5].endswith("a month from 2024-01 on lists fewer than 15 contracts")


def test_list_count_reads_the_two_sets_under_the_data_root(tmp_path: Path) -> None:
    root = tmp_path / "data"
    assert _derivatives("hourly-freeze", "--raw", raw_pages(tmp_path), "--data-root", write_panel_set(root).parent).exit_code == 0

    result = _derivatives("list-count", "--data-root", root)

    assert result.exit_code == 1
    months = [f"{year}-{month:02d} 0" for year in (2023, 2024, 2025, 2026) for month in range(1, 13)][10:39]
    assert _lines(result)[:-1] == [*months, "list-count: least 0 in 2023-11"]
    assert (months[0], months[-1]) == ("2023-11 0", "2026-03 0")


def test_a_refusal_of_the_panel_is_its_message_and_exit_1(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def load(reader):
        raise Refusal("the trade rows name PF_ZZZUSD, which the contracts lack")

    monkeypatch.setattr(perp_panel, "load", load)

    result = _derivatives("list-count", "--data-root", _manifests(tmp_path / "data"))

    assert result.exit_code == 1
    assert _lines(result)[-1].endswith("the trade rows name PF_ZZZUSD, which the contracts lack")


def test_the_data_root_is_the_configured_one_by_default(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, venue: _Venue) -> None:
    write_panel_set(tmp_path / "sets")
    raw = raw_pages(tmp_path)
    (tmp_path / "zcrypto.toml").write_text(f'[zcrypto]\ndata_dir = "{tmp_path / "sets"}"\n')
    monkeypatch.chdir(tmp_path)

    result = _derivatives("hourly-fetch", "--raw", raw)

    assert result.exit_code == 0, result.output
    assert _lines(result)[-1] == "hourly-fetch: contracts=3 pages=0 skipped=3 cost windows=0 cost skipped=3"
    assert venue.asked == []


def test_no_configured_data_root_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, venue: _Venue) -> None:
    monkeypatch.chdir(tmp_path)

    result = _derivatives("hourly-fetch", "--raw", tmp_path / "raw")

    assert result.exit_code == 1
    assert "no data_dir configured" in _lines(result)[-1]
    assert venue.made == 0 and not (tmp_path / "raw").exists()


_READERS = {
    "hourly-fetch": ("hourly-fetch", "--raw", "raw"),
    "hourly-freeze": ("hourly-freeze", "--raw", "raw"),
    "list-count": ("list-count",),
    "forward-record --daily": ("forward-record", "--daily", "--staging", "staging"),
}


def _read(tmp_path: Path, command_name: str):
    """One of the four commands that read the panel set, on the data root `tmp_path / "data"`, its other directories
    under `tmp_path` too."""
    argv = [tmp_path / word if word in ("raw", "staging") else word for word in _READERS[command_name]]
    return _derivatives(*argv, "--data-root", tmp_path / "data")


@pytest.mark.parametrize("command_name", list(_READERS))
def test_a_data_root_without_the_panel_set_is_refused(tmp_path: Path, venue: _Venue, command_name: str) -> None:
    root = tmp_path / "data"
    root.mkdir()

    result = _read(tmp_path, command_name)

    _refused(result, f"the data root {root} holds no {_PANEL_SET} set: --data-root names the root that holds it")
    assert venue.made == 0
    assert list(tmp_path.iterdir()) == [root] and list(root.iterdir()) == []


def test_list_count_without_the_hourly_set_is_refused(tmp_path: Path) -> None:
    root = tmp_path / "data"
    write_panel_set(root)

    result = _derivatives("list-count", "--data-root", root)

    _refused(result, f"the data root {root} holds no {hourly_set.SET} set: --data-root names the root that holds it")
    assert [path.name for path in root.iterdir()] == [_PANEL_SET]


@pytest.mark.parametrize(
    ("command_name", "gone"),
    [
        ("hourly-fetch", f"{_PANEL_SET}/contracts.parquet"),
        ("hourly-freeze", f"{_PANEL_SET}/costs.parquet"),
        ("forward-record --daily", f"{_PANEL_SET}/contracts.parquet"),
        ("list-count", f"{_PANEL_SET}/funding.parquet"),
        ("list-count", f"{hourly_set.SET}/trade.parquet"),
    ],
)
def test_a_set_whose_file_is_gone_is_refused_by_the_files_path(tmp_path: Path, venue: _Venue, command_name: str, gone: str) -> None:
    root = tmp_path / "data"
    write_panel_set(root)
    if command_name == "list-count":
        assert _derivatives("hourly-freeze", "--raw", raw_pages(tmp_path / "pages"), "--data-root", root).exit_code == 0
    (root / gone).unlink()
    held = sorted(path.relative_to(tmp_path) for path in tmp_path.rglob("*"))

    result = _read(tmp_path, command_name)

    _refused(result, f"under {root} lacks a file: {root / gone}")
    assert venue.made == 0
    assert sorted(path.relative_to(tmp_path) for path in tmp_path.rglob("*")) == held


def test_a_set_the_reader_refuses_is_its_message_and_exit_1(tmp_path: Path, venue: _Venue) -> None:
    root = tmp_path / "data"
    panel_dir = write_panel_set(root)
    panel_frames(names=(_A,))["contracts"].write_parquet(panel_dir / "contracts.parquet")

    result = _derivatives("hourly-fetch", "--raw", tmp_path / "raw", "--data-root", root)

    _refused(result, "the data changed since the freeze, or two series were swapped")
    assert f"{_PANEL_SET}/contracts.parquet" in _lines(result)[-1]
    assert venue.made == 0 and not (tmp_path / "raw").exists()


def test_an_hourly_tick_with_a_failing_request_is_published(tmp_path: Path, venue: _Venue, recorder) -> None:
    venue.listed, venue.failing = (_A, _B), (_book_url(_B),)
    for left in ("hourly-20260609T092705Z", "hourly-20260609T102705Z"):
        (tmp_path / "staging" / left).mkdir(parents=True)

    result = recorder()

    assert result.exit_code == 0, result.output
    assert _lines(result)[-1] == "forward-record: part=hourly tick=2026-06-10/hourly-092705Z answers=2 failed=1 refused=0 left=2"
    index = _index(recorder.root / "2026-06-10" / "hourly-092705Z")
    assert index["started"] == "2026-06-10T09:27:05+00:00"
    assert index["failed"] == [{"what": "book", "name": _B, "reason": f"the case gives no answer for {_book_url(_B)}"}]
    assert (venue.made, venue.asked) == (1, [_INSTRUMENTS, _book_url(_A), _book_url(_B)])


def test_a_refused_book_of_a_listed_symbol_is_counted(venue: _Venue, recorder) -> None:
    venue.listed, venue.refused = (_A, _B), (_book_url(_A),)

    result = recorder()

    assert result.exit_code == 0, result.output
    assert _lines(result)[-1] == "forward-record: part=hourly tick=2026-06-10/hourly-092705Z answers=3 failed=0 refused=1 left=0"


def _daily(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, venue: _Venue) -> None:
    """A daily case at `_DAILY_AT`: the panel set names two contracts, and the instrument list the first alone."""
    write_panel_set(tmp_path / "data", panel_frames(names=(_B, _A)))
    monkeypatch.setattr(_Now, "at", _DAILY_AT)
    venue.listed = (_A,)


def test_the_daily_part_counts_the_refusals_of_listed_names_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, venue: _Venue, recorder
) -> None:
    _daily(tmp_path, monkeypatch, venue)
    venue.refused = (_funding_url(_A), _funding_url(_B))

    result = recorder("--daily")

    assert result.exit_code == 0, result.output
    assert _lines(result)[-1] == "forward-record: part=daily tick=2026-04-03/daily-004000Z answers=12 failed=0 refused=1 left=0"
    index = _index(recorder.root / "2026-04-03" / "daily-004000Z")
    assert index["refused"] == {"funding": {"404": {"names": 2, "listed": [_A]}}}
    assert index["since"] == "2026-04-01T00:00:00+00:00"


def test_a_day_already_taken_is_said_and_asked_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, venue: _Venue, recorder
) -> None:
    _daily(tmp_path, monkeypatch, venue)
    assert recorder("--daily").exit_code == 0
    asked = len(venue.asked)
    monkeypatch.setattr(_Now, "at", _DAILY_AT.replace(hour=12))

    result = recorder("--daily")

    assert result.exit_code == 0, result.output
    assert _lines(result)[-1] == "forward-record: part=daily already taken"
    assert len(venue.asked) == asked == 12
    assert [path.name for path in (recorder.root / "2026-04-03").iterdir()] == ["daily-004000Z"]


def test_since_takes_a_taken_day_again_from_that_days_midnight(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, venue: _Venue, recorder
) -> None:
    _daily(tmp_path, monkeypatch, venue)
    assert recorder("--daily").exit_code == 0
    monkeypatch.setattr(_Now, "at", _DAILY_AT.replace(hour=12))

    result = recorder("--daily", "--since", "2026-04-02")

    assert result.exit_code == 0, result.output
    assert _lines(result)[-1] == "forward-record: part=daily tick=2026-04-03/daily-124000Z answers=12 failed=0 refused=0 left=0"
    assert _index(recorder.root / "2026-04-03" / "daily-124000Z")["since"] == "2026-04-02T00:00:00+00:00"


def test_since_without_daily_is_refused(venue: _Venue, recorder) -> None:
    result = recorder("--since", "2026-04-02")

    assert result.exit_code == 1
    assert _lines(result)[-1].endswith("--since is the daily part's alone: give it with --daily")
    assert venue.made == 0 and not recorder.root.exists()


def test_a_since_that_is_no_day_is_a_usage_error(venue: _Venue, recorder) -> None:
    result = recorder("--daily", "--since", "2026-04-02T00:00")

    assert result.exit_code == 2
    assert "is not a YYYY-MM-DD date" in re.sub(r"\x1b\[[0-9;]*m", "", result.output)
    assert venue.made == 0 and not recorder.root.exists()


def test_a_held_lock_is_refused(tmp_path: Path, venue: _Venue, recorder) -> None:
    recorder.root.mkdir(parents=True)
    held = recorder.root / ".hourly.lock"
    lock = os.open(held, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)

        result = recorder()
    finally:
        os.close(lock)

    assert result.exit_code == 1
    assert _lines(result)[-1].endswith(f"the lock {held} is held: another run of the hourly part is recording")
    assert venue.asked == [] and list(recorder.root.glob("*-*-*")) == []


def test_a_tick_whose_second_is_published_is_refused(venue: _Venue, recorder) -> None:
    venue.listed = (_A,)
    assert recorder().exit_code == 0
    tick = recorder.root / "2026-06-10" / "hourly-092705Z"
    asked = list(venue.asked)

    result = recorder()

    _refused(result, f"{tick} exists: a tick is written once, and this second's is published")
    assert venue.asked == asked and [path.name for path in tick.parent.iterdir()] == [tick.name]


def test_staging_is_under_the_checkout_by_default(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, venue: _Venue, recorder) -> None:
    assert command.STAGING == Path(__file__).resolve().parents[1] / ".local" / "forward-record"
    monkeypatch.setattr(command, "STAGING", tmp_path / "elsewhere")
    (tmp_path / "elsewhere" / "hourly-20260609T092705Z").mkdir(parents=True)
    venue.listed = (_A,)

    result = _derivatives("forward-record", "--data-root", tmp_path / "data")

    assert result.exit_code == 0, result.output
    assert _lines(result)[-1].endswith("answers=2 failed=0 refused=0 left=1")
    assert [path.name for path in (tmp_path / "elsewhere").iterdir()] == ["hourly-20260609T092705Z"]
