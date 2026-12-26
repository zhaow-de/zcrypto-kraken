from __future__ import annotations

import fcntl
import gzip
import hashlib
import http.client
import json
import os
import re
import stat
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from cli.derivatives import forward_recorder as fr
from cli.derivatives import kraken_candles
from cli.derivatives.errors import DerivativesError

_A, _B, _C, _D = "PF_AAAUSD", "PF_BBBUSD", "PF_CCCUSD", "PF_DDDUSD"
_FUTURES = "https://futures.kraken.com/derivatives/api/v3"
_CHARTS = "https://futures.kraken.com/api/charts/v1"
_INSTRUMENTS = f"{_FUTURES}/instruments"
_PAIRS = "https://api.kraken.com/0/public/AssetPairs"
_FIRST = datetime(2026, 4, 1, tzinfo=UTC)
_SERVED = "2026-04-03T00:27:01.512Z"
_WRONG = b'{"result": "error", "error": "x"}'
_SPENT = "not asked: the tick's time was spent"
_BIDS, _ASKS = [[98, 10], [99, 5]], [[100, 5], [101, 10]]
_DAILY_FILES = [
    "asset-pairs.json.gz",
    "candles-mark.jsonl.gz",
    "candles-trade.jsonl.gz",
    "cost.jsonl.gz",
    "funding.jsonl.gz",
    "instruments.json.gz",
    "markets-mark.json.gz",
    "markets-trade.json.gz",
]
# A daily tick at `_NOW` with no tick before it starts at `_FIRST` and asks one recorded-cost window.
_NOW = datetime(2026, 4, 3, 0, 40, tzinfo=UTC)
_HOUR = datetime(2026, 4, 3, 0, 27, tzinfo=UTC)


class _Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class _Venue:
    """The getter of a case: its answers by URL, a `DerivativesError` on any other, and every URL it was asked, in
    order. An answer that is an exception is raised, one that is a function is called, and each request moves `clock`
    on by `step`."""

    def __init__(self, answers: dict, clock: _Clock | None = None, step: float = 0.0) -> None:
        self.answers = answers
        self.asked: list[str] = []
        self.clock, self.step = clock, step

    def __call__(self, url: str) -> bytes:
        self.asked.append(url)
        if self.clock is not None:
            self.clock.now += self.step
        if url not in self.answers:
            raise DerivativesError(f"the case holds no answer for {url}")
        answer = self.answers[url]
        if isinstance(answer, BaseException):
            raise answer
        return answer() if callable(answer) else answer


def _utc(*parts: int) -> datetime:
    return datetime(*parts, tzinfo=UTC)


def _epoch(moment: datetime) -> int:
    return int(moment.timestamp())


def _day(moment: datetime) -> datetime:
    return moment.replace(hour=0, minute=0, second=0, microsecond=0)


def _closed(now: datetime) -> datetime:
    return now.replace(minute=0, second=0, microsecond=0) - timedelta(hours=1)


def _compact(answer: object) -> bytes:
    """An answer written as no `json.dumps` default writes it, so that a body parsed and written again is not the body."""
    return json.dumps(answer, separators=(",", ":")).encode() + b"\n"


def _instruments(*symbols: str) -> bytes:
    rows = [{"symbol": symbol, "tradeable": True} for symbol in symbols]
    return _compact({"result": "success", "serverTime": _SERVED, "instruments": rows})


def _book_url(symbol: str) -> str:
    return f"{_FUTURES}/orderbook?symbol={symbol}"


def _book(bids: list, asks: list) -> bytes:
    return _compact({"result": "success", "serverTime": _SERVED, "orderBook": {"bids": bids, "asks": asks}})


def _candle_url(kind: str, name: str, start: datetime, end: datetime) -> str:
    return f"{_CHARTS}/{kind}/{name}/1h?from={_epoch(start)}&to={_epoch(end)}"


def _page(stamps: list[datetime], more: bool = False) -> bytes:
    candles = [
        {"time": _epoch(stamp) * 1000, "open": "1.5", "high": "1.75", "low": "1.25", "close": "1.6", "volume": "3"}
        for stamp in stamps
    ]
    return _compact({"candles": candles, "more_candles": more})


def _windows(start: datetime, now: datetime) -> list[tuple[int, int]]:
    windows, since = [], start
    while since < now:
        windows.append((_epoch(since), _epoch(min(since + timedelta(days=60), now))))
        since += timedelta(days=60)
    return windows


def _cost_url(name: str, since: int, to: int) -> str:
    return f"{_CHARTS}/analytics/{name}/slippage?since={since}&to={to}&interval=3600"


def _cost(since: int, more: bool = False) -> bytes:
    return _compact({"result": {"timestamp": [since], "more": more, "data": {"1000": {"bid": ["1.2"], "ask": ["1.3"]}}}})


def _funding_url(name: str) -> str:
    return f"{_FUTURES}/historical-funding-rates?symbol={name}"


# A row every 12 hours from before `_FIRST`, so that every start of a case has a row at it and one before it.
_RATES = [_utc(2026, 3, 25) + timedelta(hours=12 * step) for step in range(168)]
_FUNDING = _compact(
    {
        "result": "success",
        "serverTime": _SERVED,
        "rates": [
            {"timestamp": f"{stamp:%Y-%m-%dT%H:%M:%S}.000Z", "fundingRate": 0.0001 * step, "relativeFundingRate": 1e-06}
            for step, stamp in enumerate(_RATES)
        ],
    }
)


def _kept(start: datetime | None) -> list[dict]:
    """The funding rows of `_FUNDING` stamped at or after `start`, or all of them."""
    rows = json.loads(_FUNDING)["rates"]
    return [row for stamp, row in zip(_RATES, rows, strict=True) if start is None or stamp >= start]


def _lists(listed: tuple[str, ...] = (_A, _B), trade: tuple = (), mark: tuple = ()) -> dict:
    return {
        _INSTRUMENTS: _instruments(*listed),
        _PAIRS: _compact({"error": [], "result": {"XAAAZUSD": {"altname": "AAAUSD"}}}),
        f"{_CHARTS}/trade": _compact(list(trade)),
        f"{_CHARTS}/mark": _compact(list(mark)),
    }


def _series(what: str, name: str, start: datetime, now: datetime) -> dict:
    """The answers of one `what` of `name` asked from `start` by a daily tick at `now`, each whole."""
    if what == "cost":
        return {_cost_url(name, since, to): _cost(since) for since, to in _windows(start, now)}
    if what == "funding":
        return {_funding_url(name): _FUNDING}
    return {_candle_url(what.removeprefix("candles-"), name, start, _closed(now)): _page([start])}


def _name(name: str, start: datetime, now: datetime) -> dict:
    answers: dict = {}
    for what in ("candles-trade", "candles-mark", "cost", "funding"):
        answers |= _series(what, name, start, now)
    return answers


def _whole(now: datetime, start: datetime = _FIRST, names: tuple[str, ...] = (_A, _B)) -> dict:
    """Every answer of a daily tick at `now` over `names`, all listed, each asked from `start`."""
    answers = _lists(names)
    for name in names:
        answers |= _name(name, start, now)
    return answers


def _books(*symbols: str) -> dict:
    return {_INSTRUMENTS: _instruments(*symbols)} | {_book_url(symbol): _book(_BIDS, _ASKS) for symbol in symbols}


def _record(tmp_path: Path, venue: _Venue, part: str, now: datetime, **given) -> dict:
    given.setdefault("sleep", lambda seconds: None)
    return fr.record(tmp_path / "data", tmp_path / "staging", part=part, now=now, get=venue, **given)


def _root(tmp_path: Path) -> Path:
    return tmp_path / "data" / fr.SET


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _index(tick: Path) -> dict:
    return json.loads((tick / "index.json").read_bytes())


def _raw(tick: Path, name: str) -> bytes:
    return gzip.decompress((tick / name).read_bytes())


def _lines(tick: Path, what: str) -> list[dict]:
    return [json.loads(line) for line in _raw(tick, f"{what}.jsonl.gz").splitlines()]


def _named(failed: list[dict]) -> list[tuple]:
    return [(entry["what"], entry["name"]) for entry in failed]


def test_an_hourly_tick_is_its_two_files_and_an_index(tmp_path: Path) -> None:
    now = _utc(2026, 6, 10, 9, 27, 5)
    clock = _Clock()
    listed = _instruments(_B, "FI_AAAUSD", _A)
    thin = _book([[9, 400]], [[10, 400]])
    venue = _Venue({_INSTRUMENTS: listed, _book_url(_A): _book(_BIDS, _ASKS), _book_url(_B): thin}, clock, step=1.5)
    slept: list[float] = []

    done = _record(tmp_path, venue, "hourly", now, clock=clock, sleep=slept.append, pause=0.25)

    tick = _root(tmp_path) / "2026-06-10" / "hourly-092705Z"
    assert done == {"part": "hourly", "tick": tick, "answers": 3, "failed": [], "refused": {}, "left": []}
    assert venue.asked == [_INSTRUMENTS, _book_url(_A), _book_url(_B)]
    assert slept == [0.25, 0.25]
    assert sorted(path.name for path in tick.iterdir()) == ["book-costs.json.gz", "index.json", "instruments.json.gz"]
    assert all(stat.S_IMODE(path.stat().st_mode) == 0o444 for path in tick.iterdir())
    assert _index(tick) == {
        "set": fr.SET,
        "part": "hourly",
        "started": "2026-06-10T09:27:05+00:00",
        "finished": "2026-06-10T09:27:09.500000+00:00",
        "since": None,
        "prev": None,
        "files": {
            name: {"sha256": _sha(tick / name), "bytes": (tick / name).stat().st_size}
            for name in ("instruments.json.gz", "book-costs.json.gz")
        },
        "answers": 3,
        "asked": 2,
        "rows": 2,
        "failed": [],
        "refused": {},
        "behind": None,
    }
    assert _raw(tick, "instruments.json.gz") == listed
    assert json.loads(_raw(tick, "book-costs.json.gz")) == {
        "rows": [{"contract": _A, **fr.book_cost(_book(_BIDS, _ASKS))}, {"contract": _B, **fr.book_cost(thin)}],
        "refused": [],
    }
    assert sorted(path.name for path in _root(tmp_path).iterdir()) == [".hourly.lock", ".producing", "2026-06-10"]
    assert list((tmp_path / "staging").iterdir()) == []


def test_book_cost_walks_each_side_from_its_best_level() -> None:
    assert fr.book_cost(_book(_BIDS, _ASKS)) == {
        "server_time": _SERVED,
        "bid": 99,
        "ask": 100,
        "buy": {"1000": pytest.approx(1000 / (5 + 500 / 101)), "5000": None, "10000": None},
        "sell": {"1000": pytest.approx(1000 / (5 + 505 / 98)), "5000": None, "10000": None},
        "levels": {"ask": [[100, 5], [101, 10]], "bid": [[99, 5], [98, 10]]},
    }

    deep = fr.book_cost(_book(_BIDS, [*_ASKS, [102, 100], [103, 1]]))

    assert deep["levels"]["ask"] == [[100, 5], [101, 10], [102, 100]]
    assert deep["buy"] == {
        "1000": pytest.approx(1000 / (5 + 500 / 101)),
        "5000": pytest.approx(5000 / (15 + 3490 / 102)),
        "10000": pytest.approx(10000 / (15 + 8490 / 102)),
    }


def test_a_book_is_sorted_by_the_recorder() -> None:
    served = fr.book_cost(_book(_BIDS, _ASKS))

    assert fr.book_cost(_book([[99, 5], [98, 10]], [[101, 10], [100, 5]])) == served
    assert (served["bid"], served["ask"]) == (99, 100)
    assert served["levels"] == {"ask": [[100, 5], [101, 10]], "bid": [[99, 5], [98, 10]]}
    assert fr.book_cost(_book([[100, 5]], [[100, 5]])) is None
    assert fr.book_cost(_book([[98, 1], [100, 5]], [[101, 1], [100, 5]])) is None
    assert fr.book_cost(_book([[101, 5]], [[100, 5]])) is None

    one_sided = fr.book_cost(_book(_BIDS, []))

    assert one_sided["ask"] is None
    assert one_sided["buy"] == {"1000": None, "5000": None, "10000": None}
    assert one_sided["levels"] == {"ask": [], "bid": [[99, 5], [98, 10]]}
    assert one_sided["bid"] == 99


@pytest.mark.parametrize(
    "body",
    [
        _WRONG,
        b"no json",
        b"[1, 2]",
        b'{"orderBook": {"bids": []}}',
        b'{"orderBook": {"bids": [], "asks": {}}}',
        _book(_BIDS, [[100, 5, 1]]),
        _book(_BIDS, [[100]]),
        _book(_BIDS, [[100, 0]]),
        _book(_BIDS, [[100, 0], [101, 0.0]]),
        _book([[99, 0], [98, 0]], _ASKS),
        _book(_BIDS, [[100, 5], [0, 0]]),
        _book(_BIDS, [[100, 5], [-101, 0]]),
        _book(_BIDS, [[100, 5], [101, -1]]),
        _book(_BIDS, [[100, 5], ["101", 0]]),
        _book(_BIDS, [[100, 5], [101, 0, 1]]),
        b'{"orderBook": {"bids": [], "asks": [[100, 5], [Infinity, 0]]}}',
        _book([[-98, 10]], _ASKS),
        _book(_BIDS, [[100, "5"]]),
        _book(_BIDS, [[True, 5]]),
        b'{"orderBook": {"bids": [], "asks": [[NaN, 5]]}}',
        b'{"orderBook": {"bids": [], "asks": [[100, Infinity]]}}',
    ],
)
def test_a_book_that_cannot_be_read_is_none(body: bytes) -> None:
    assert fr.book_cost(body) is None


def test_a_level_of_size_0_is_left_out_of_its_side() -> None:
    served = fr.book_cost(_book(_BIDS, _ASKS))

    assert served is not None
    assert fr.book_cost(_book(_BIDS, [[100, 5], [100.5, 0], [101, 10]])) == served
    assert fr.book_cost(_book([[99, 5], [98.5, 0.0], [98, 10]], _ASKS)) == served
    assert fr.book_cost(_book(_BIDS, [[99.5, 0], [100, 5], [101, 10]])) == served


_HUGE = int("1" + "0" * 308)


@pytest.mark.parametrize("level", [[_HUGE, 5], [100, _HUGE]], ids=["as a price", "as a size"])
def test_a_book_holding_a_number_too_large_to_read_is_named_and_the_rest_published(tmp_path: Path, level: list) -> None:
    assert len(str(_HUGE)) == 309
    unread = _book(_BIDS, [level])

    done = _record(tmp_path, _Venue(_books(_A, _B) | {_book_url(_A): unread}), "hourly", _HOUR)

    index = _index(done["tick"])
    reason = f"status 200 without an order book of priced levels, its best bid below its best ask: {kraken_candles.shape(unread)}"
    assert index["failed"] == [{"what": "book", "name": _A, "reason": reason}]
    assert [row["contract"] for row in json.loads(_raw(done["tick"], "book-costs.json.gz"))["rows"]] == [_B]
    assert (index["asked"], index["rows"], done["answers"]) == (2, 1, 3)
    assert list((tmp_path / "staging").iterdir()) == []
    assert fr.book_cost(unread) is None


@pytest.mark.parametrize(
    "fault",
    [ConnectionResetError(104, "Connection reset by peer"), http.client.IncompleteRead(b"", 12)],
    ids=["a reset connection", "a body cut short"],
)
def test_a_fault_the_getter_lets_through_costs_one_name_and_not_the_tick(tmp_path: Path, fault: Exception) -> None:
    done = _record(tmp_path, _Venue(_books(_A, _B) | {_book_url(_A): fault}), "hourly", _HOUR)

    index = _index(done["tick"])
    assert index["failed"] == [{"what": "book", "name": _A, "reason": f"{type(fault).__name__}: {fault}"}]
    assert [row["contract"] for row in json.loads(_raw(done["tick"], "book-costs.json.gz"))["rows"]] == [_B]
    assert (index["asked"], index["rows"], done["answers"]) == (2, 1, 2)
    assert list((tmp_path / "staging").iterdir()) == []


def test_an_answer_of_the_wrong_shape_is_named(tmp_path: Path) -> None:
    venue = _Venue(_books(_A, _B) | {_book_url(_A): _WRONG})

    index = _index(_record(tmp_path / "book", venue, "hourly", _HOUR)["tick"])

    [failure] = index["failed"]
    assert (failure["what"], failure["name"]) == ("book", _A)
    assert failure["reason"].startswith("status 200 without an order book")
    assert failure["reason"].endswith(": keys error, result; 33 bytes")
    rows = json.loads(_raw(_root(tmp_path / "book") / "2026-04-03" / "hourly-002700Z", "book-costs.json.gz"))["rows"]
    assert [row["contract"] for row in rows] == [_B]
    assert (index["asked"], index["rows"], index["answers"]) == (2, 1, 3)

    venue = _Venue(_books(_A) | {_INSTRUMENTS: _WRONG})

    tick = _record(tmp_path / "list", venue, "hourly", _HOUR)["tick"]

    index = _index(tick)
    [failure] = index["failed"]
    assert (failure["what"], failure["name"]) == ("instruments", None)
    assert failure["reason"].startswith("status 200 without a list of instruments")
    assert failure["reason"].endswith(": keys error, result; 33 bytes")
    assert _raw(tick, "instruments.json.gz") == _WRONG
    assert (index["asked"], index["rows"], index["answers"]) == (0, 0, 1)
    assert venue.asked == [_INSTRUMENTS]
    assert tick == _root(tmp_path / "list") / "2026-04-03" / "hourly-002700Z"


_WINDOW = _windows(_FIRST, _NOW)[0]
_NEXT_PAGE = _FIRST + timedelta(hours=1)
_BUSY = b'{"error":["EService:Busy"],"result":{}}'
_NOT_NAMES = b'["PF_ZZZUSD",5]'
_WRONG_SHAPES = {
    "asset-pairs": ("asset-pairs", None, {_PAIRS: _WRONG}, "status 200 without an empty error list"),
    "asset-pairs-error": ("asset-pairs", None, {_PAIRS: _BUSY}, "status 200 without an empty error list"),
    "markets-trade": ("markets-trade", None, {f"{_CHARTS}/trade": _WRONG}, "status 200 without a list of names"),
    "markets-mark": ("markets-mark", None, {f"{_CHARTS}/mark": _NOT_NAMES}, "status 200 without a list of names"),
    "candles-trade": (
        "candles-trade",
        _A,
        {
            _candle_url("trade", _A, _FIRST, _closed(_NOW)): _page([_FIRST], more=True),
            _candle_url("trade", _A, _NEXT_PAGE, _closed(_NOW)): _WRONG,
        },
        "no candle answer",
    ),
    "candles-mark": (
        "candles-mark",
        _A,
        {
            _candle_url("mark", _A, _FIRST, _closed(_NOW)): _page([_FIRST], more=True),
            _candle_url("mark", _A, _NEXT_PAGE, _closed(_NOW)): _WRONG,
        },
        "no candle answer",
    ),
    "cost": ("cost", _A, {_cost_url(_A, *_WINDOW): _WRONG}, "status 200 without a result with a timestamp list"),
    "cost-more": ("cost", _A, {_cost_url(_A, *_WINDOW): _cost(_WINDOW[0], more=True)}, "says more"),
    "funding": ("funding", _A, {_funding_url(_A): _WRONG}, "status 200 without a list of rates"),
    "funding-stamp": (
        "funding",
        _A,
        {_funding_url(_A): b'{"rates":[{"timestamp":"2026-04-01T00:00:00"}]}'},
        "status 200 without a list of rates",
    ),
}


@pytest.mark.parametrize("case", list(_WRONG_SHAPES))
def test_an_answer_of_the_wrong_shape_is_named_by_its_what(tmp_path: Path, case: str) -> None:
    what, name, changed, reason = _WRONG_SHAPES[case]
    venue = _Venue(_whole(_NOW) | changed)

    done = _record(tmp_path, venue, "daily", _NOW)

    tick = done["tick"]
    assert tick == _root(tmp_path) / "2026-04-03" / "daily-004000Z"
    [failure] = _index(tick)["failed"]
    assert (failure["what"], failure["name"]) == (what, name)
    assert reason in failure["reason"]
    assert sorted(path.name for path in tick.iterdir()) == sorted([*_DAILY_FILES, "index.json"])
    body = list(changed.values())[-1]
    if name is None:
        assert _raw(tick, f"{what}.json.gz") == body
        assert not any("PF_ZZZUSD" in asked for asked in venue.asked)
    elif what.startswith("candles-"):
        first = {"name": _A, "page": 1, "body": _page([_FIRST], more=True).decode()}
        assert [line for line in _lines(tick, what) if line["name"] == _A] == [first]
    elif what == "cost":
        assert {"name": _A, "since": _WINDOW[0], "to": _WINDOW[1], "body": body.decode()} in _lines(tick, "cost")
    else:
        assert [line["name"] for line in _lines(tick, "funding")] == [_B]
    assert [line["name"] for line in _lines(tick, "candles-mark" if what != "candles-mark" else "candles-trade")] == [_A, _B]


def test_a_refused_name_is_recorded_and_not_failed(tmp_path: Path) -> None:
    gone = b'{"result":"error","error":"contract not found"}'
    refusal = {"name": _A, "status": 404, "body": gone.decode()}

    for case, listed, on_the_list in (("off-the-list", (_B,), []), ("listed", (_A, _B), [_A])):
        url = _funding_url(_A)
        venue = _Venue(_whole(_NOW) | _lists(listed) | {url: kraken_candles.Refused(url, 404, gone)})
        done = _record(tmp_path / case, venue, "daily", _NOW, panel_names=[_A])
        index = _index(done["tick"])
        assert _lines(done["tick"], "funding") == [
            refusal,
            {"name": _B, "rows": _kept(None), "answer_sha256": hashlib.sha256(_FUNDING).hexdigest(), "answer_bytes": len(_FUNDING)},
        ]
        assert index["failed"] == done["failed"] == []
        assert venue.asked.count(url) == 1
        assert index["refused"] == done["refused"] == {"funding": {"404": {"names": 1, "listed": on_the_list}}}
        assert index["answers"] == len(venue.asked)
        assert index["behind"] == ({"funding": {_A: "2026-04-01T00:00:00+00:00"}} if on_the_list else {})

    url = _book_url(_A)
    venue = _Venue(_books(_A, _B) | {url: kraken_candles.Refused(url, 404, gone)})
    done = _record(tmp_path / "book", venue, "hourly", _HOUR)
    index = _index(done["tick"])
    costs = json.loads(_raw(done["tick"], "book-costs.json.gz"))
    assert costs["refused"] == [refusal]
    assert [row["contract"] for row in costs["rows"]] == [_B]
    assert index["failed"] == []
    assert venue.asked.count(url) == 1
    assert index["refused"] == {"book": {"404": {"names": 1, "listed": [_A]}}}
    assert (index["asked"], index["rows"], index["answers"]) == (2, 1, 3)

    now = _utc(2026, 6, 10, 0, 40)
    (first, second) = _windows(_FIRST, now)
    url = _cost_url(_A, *first)
    venue = _Venue(_whole(now) | {url: kraken_candles.Refused(url, 404, gone)})
    done = _record(tmp_path / "cost", venue, "daily", now)
    index = _index(done["tick"])
    assert [line for line in _lines(done["tick"], "cost") if line["name"] == _A] == [
        {"name": _A, "since": first[0], "to": first[1], "status": 404, "body": gone.decode()},
        {"name": _A, "since": second[0], "to": second[1], "body": _cost(second[0]).decode()},
    ]
    assert index["failed"] == []
    assert venue.asked.count(url) == venue.asked.count(_cost_url(_A, *second)) == 1
    assert index["refused"] == {"cost": {"404": {"names": 1, "listed": [_A]}}}

    venue = _Venue(_books(_A) | {_INSTRUMENTS: kraken_candles.Refused(_INSTRUMENTS, 403, gone)})
    done = _record(tmp_path / "list", venue, "hourly", _HOUR)
    index = _index(done["tick"])
    [failure] = index["failed"]
    assert (failure["what"], failure["name"]) == ("instruments", None)
    assert failure["reason"].startswith(f"HTTP 403 from {_INSTRUMENTS}")
    assert index["refused"] == {}
    assert (index["asked"], index["answers"]) == (0, 1)
    assert sorted(path.name for path in done["tick"].iterdir()) == ["book-costs.json.gz", "index.json"]


def test_a_refused_candle_series_keeps_the_pages_before_it(tmp_path: Path) -> None:
    barred = b'{"error":"forbidden"}'
    first = _candle_url("trade", _A, _FIRST, _closed(_NOW))
    second = _candle_url("trade", _A, _NEXT_PAGE, _closed(_NOW))
    page = _page([_FIRST], more=True)
    venue = _Venue(_whole(_NOW) | {first: page, second: kraken_candles.Refused(second, 403, barred)})

    done = _record(tmp_path, venue, "daily", _NOW)

    assert [line for line in _lines(done["tick"], "candles-trade") if line["name"] == _A] == [
        {"name": _A, "page": 1, "body": page.decode()},
        {"name": _A, "page": 2, "status": 403, "body": barred.decode()},
    ]
    assert done["failed"] == []
    assert done["refused"] == {"candles-trade": {"403": {"names": 1, "listed": [_A]}}}


def test_counted_reads_each_listed_name_once() -> None:
    assert fr.counted({}) == []
    assert fr.counted({"funding": {"404": {"names": 1, "listed": []}}}) == []
    assert fr.counted({"funding": {"404": {"names": 1, "listed": [_A]}}}) == [("funding", _A)]
    two_statuses = {"cost": {"403": {"names": 1, "listed": [_A]}, "404": {"names": 2, "listed": [_A, _B]}}}
    assert fr.counted(two_statuses) == [("cost", _A), ("cost", _B)]
    assert fr.counted(two_statuses | {"funding": {"404": {"names": 1, "listed": [_A]}}}) == [
        ("cost", _A),
        ("cost", _B),
        ("funding", _A),
    ]


def test_a_failed_answer_is_named_and_the_rest_published(tmp_path: Path) -> None:
    answers = _books(_A, _B)
    del answers[_book_url(_A)]

    done = _record(tmp_path, _Venue(answers), "hourly", _HOUR)

    index = _index(done["tick"])
    assert index["failed"] == [{"what": "book", "name": _A, "reason": f"the case holds no answer for {_book_url(_A)}"}]
    assert [row["contract"] for row in json.loads(_raw(done["tick"], "book-costs.json.gz"))["rows"]] == [_B]
    assert (index["answers"], index["asked"], index["rows"]) == (2, 2, 1)
    assert done["answers"] == 2


def test_a_tick_past_its_time_publishes_what_it_has(tmp_path: Path) -> None:
    clock = _Clock()

    def stalls() -> bytes:
        clock.now += 150
        raise DerivativesError("the venue gave no answer in time")

    venue = _Venue(_books(_A, _B, _C) | {_book_url(_B): stalls})

    done = _record(tmp_path, venue, "hourly", _HOUR, clock=clock, limit_s=100)

    index = _index(done["tick"])
    assert [row["contract"] for row in json.loads(_raw(done["tick"], "book-costs.json.gz"))["rows"]] == [_A]
    assert index["failed"] == [
        {"what": "book", "name": _B, "reason": "the venue gave no answer in time"},
        {"what": "book", "name": _C, "reason": _SPENT},
    ]
    assert _book_url(_C) in venue.answers
    assert venue.asked == [_INSTRUMENTS, _book_url(_A), _book_url(_B)]
    assert (index["asked"], index["rows"]) == (3, 1)
    assert index["finished"] == "2026-04-03T00:29:30+00:00"


def test_the_limit_is_passed_only_beyond_it(tmp_path: Path) -> None:
    clock = _Clock()
    venue = _Venue(_books(_A, _B, _C), clock, step=50)

    done = _record(tmp_path, venue, "hourly", _HOUR, clock=clock, limit_s=100)

    assert _named(done["failed"]) == [("book", _C)]
    assert venue.asked == [_INSTRUMENTS, _book_url(_A), _book_url(_B)]


def test_the_daily_part_runs_once_a_day(tmp_path: Path) -> None:
    venue = _Venue(_whole(_NOW))
    slept: list[float] = []

    first = _record(tmp_path, venue, "daily", _NOW, sleep=slept.append, pause=0.25)

    tick = _root(tmp_path) / "2026-04-03" / "daily-004000Z"
    assert first == {"part": "daily", "tick": tick, "answers": len(venue.asked), "failed": [], "refused": {}, "left": []}
    assert sorted(path.name for path in tick.iterdir()) == sorted([*_DAILY_FILES, "index.json"])
    assert all(stat.S_IMODE(path.stat().st_mode) == 0o444 for path in tick.iterdir())
    index = _index(tick)
    assert sorted(index["files"]) == _DAILY_FILES
    assert all(
        entry == {"sha256": _sha(tick / name), "bytes": (tick / name).stat().st_size} for name, entry in index["files"].items()
    )
    assert (index["since"], index["asked"], index["rows"], index["behind"]) == ("2026-04-01T00:00:00+00:00", None, None, {})
    assert _raw(tick, "asset-pairs.json.gz") == venue.answers[_PAIRS]
    assert _raw(tick, "markets-trade.json.gz") == venue.answers[f"{_CHARTS}/trade"]
    assert _lines(tick, "candles-mark") == [{"name": name, "page": 1, "body": _page([_FIRST]).decode()} for name in (_A, _B)]
    assert len(venue.asked) == 4 + 2 * 4
    assert slept == [0.25] * (len(venue.asked) - 1)

    idle = _Venue({})
    assert _record(tmp_path, idle, "daily", _NOW + timedelta(hours=12)) == {
        "part": "daily",
        "tick": None,
        "answers": 0,
        "failed": [],
        "refused": {},
        "left": [],
    }
    assert idle.asked == []

    tomorrow = _NOW + timedelta(days=1)
    second = _record(tmp_path, _Venue(_whole(tomorrow)), "daily", tomorrow)
    assert (second["tick"], second["failed"]) == (_root(tmp_path) / "2026-04-04" / "daily-004000Z", [])

    since, later = _utc(2026, 4, 2), tomorrow + timedelta(hours=12)
    third = _record(tmp_path, _Venue(_whole(later, since)), "daily", later, since=since)
    assert (third["tick"], third["failed"]) == (_root(tmp_path) / "2026-04-04" / "daily-124000Z", [])
    assert _index(third["tick"])["since"] == "2026-04-02T00:00:00+00:00"


def test_a_day_is_taken_by_a_daily_tick_whose_request_raised(tmp_path: Path) -> None:
    answers = _whole(_NOW)
    del answers[_PAIRS]

    first = _record(tmp_path, _Venue(answers), "daily", _NOW)

    assert _named(first["failed"]) == [("asset-pairs", None)]
    assert sorted(path.name for path in first["tick"].iterdir()) == sorted({*_DAILY_FILES, "index.json"} - {"asset-pairs.json.gz"})
    idle = _Venue({})
    assert _record(tmp_path, idle, "daily", _NOW + timedelta(hours=12))["tick"] is None
    assert idle.asked == []


def test_a_daily_part_that_raises_leaves_the_hourly_chain_whole(tmp_path: Path) -> None:
    one = _record(tmp_path, _Venue(_books(_A, _B)), "hourly", _HOUR)
    with pytest.raises(KeyboardInterrupt):
        _record(tmp_path, _Venue(_whole(_NOW) | {_funding_url(_A): KeyboardInterrupt()}), "daily", _NOW)
    two = _record(tmp_path, _Venue(_books(_A, _B)), "hourly", _HOUR + timedelta(hours=1))

    assert one["tick"].is_dir() and two["tick"].is_dir()
    assert _index(two["tick"])["prev"] == _sha(one["tick"] / "index.json")
    assert two["left"] == []
    assert list(_root(tmp_path).glob("*/daily-*")) == []

    later = _NOW + timedelta(hours=12)
    done = _record(tmp_path, _Venue(_whole(later)), "daily", later)

    assert done["left"] == ["daily-20260403T004000Z"]
    assert (done["tick"], done["failed"]) == (_root(tmp_path) / "2026-04-03" / "daily-124000Z", [])
    assert _index(done["tick"])["prev"] is None
    assert (tmp_path / "staging" / "daily-20260403T004000Z").is_dir()


def test_a_part_runs_under_its_own_lock(tmp_path: Path) -> None:
    _root(tmp_path).mkdir(parents=True)
    lock = _root(tmp_path) / ".daily.lock"
    held = os.open(lock, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert _record(tmp_path, _Venue(_books(_A, _B)), "hourly", _HOUR)["tick"].is_dir()
        venue = _Venue(_whole(_NOW))
        with pytest.raises(DerivativesError, match=rf"^the lock {re.escape(str(lock))} is held: another run of the daily part"):
            _record(tmp_path, venue, "daily", _NOW)
        assert venue.asked == []
    finally:
        os.close(held)
    assert _record(tmp_path, _Venue(_whole(_NOW)), "daily", _NOW)["tick"].is_dir()


@pytest.mark.parametrize("staging", ["staging", "elsewhere"], ids=["from the same staging", "from another staging"])
def test_a_data_root_has_one_writer_of_a_part(tmp_path: Path, staging: str) -> None:
    second = _Venue(_books(_A, _B))
    raised: list[str] = []

    def in_flight() -> bytes:
        try:
            later = _HOUR + timedelta(seconds=5)
            fr.record(tmp_path / "data", tmp_path / staging, part="hourly", now=later, get=second, sleep=lambda seconds: None)
        except DerivativesError as exc:
            raised.append(str(exc))
        return _instruments(_A, _B)

    first = _record(tmp_path, _Venue(_books(_A, _B) | {_INSTRUMENTS: in_flight}), "hourly", _HOUR)

    lock = _root(tmp_path) / ".hourly.lock"
    assert raised == [f"the lock {lock} is held: another run of the hourly part is recording"]
    assert second.asked == []
    assert list(_root(tmp_path).glob("*/hourly-*")) == [first["tick"]]
    assert not any((tmp_path / staging).glob("hourly-*"))


def test_a_daily_run_in_flight_does_not_refuse_an_hourly_one(tmp_path: Path) -> None:
    hourly: list[dict] = []

    def in_flight() -> bytes:
        hourly.append(_record(tmp_path, _Venue(_books(_A, _B)), "hourly", _HOUR))
        return _instruments(_A, _B)

    daily = _record(tmp_path, _Venue(_whole(_NOW) | {_INSTRUMENTS: in_flight}), "daily", _NOW)

    assert hourly[0]["tick"].is_dir() and daily["tick"].is_dir()
    assert (hourly[0]["failed"], daily["failed"]) == ([], [])
    marks = sorted(path.name for path in _root(tmp_path).iterdir() if path.is_file())
    assert marks == [".daily.lock", ".hourly.lock", ".producing"]


def test_a_part_the_recorder_does_not_have_is_refused(tmp_path: Path) -> None:
    with pytest.raises(DerivativesError, match="no part 'weekly'"):
        _record(tmp_path, _Venue({}), "weekly", _NOW)
    assert not (tmp_path / "data").exists()


def test_the_daily_part_asks_every_perpetual_name_it_is_given(tmp_path: Path) -> None:
    answers = _lists((_A, "FI_AAAUSD"), trade=(_B, "FF_BBBUSD"), mark=(_D, "PI_CCCUSD"))
    for name in (_A, _B, _C, _D):
        answers |= _name(name, _FIRST, _NOW)
    venue = _Venue(answers)

    done = _record(tmp_path, venue, "daily", _NOW, panel_names=[_C, "PV_DDDEEE", _A])

    assert done["failed"] == []
    for what in ("candles-trade", "candles-mark", "cost", "funding"):
        assert [line["name"] for line in _lines(done["tick"], what)] == [_A, _B, _C, _D]
    assert not any(other in url for url in venue.asked for other in ("FI_", "FF_", "PI_", "PV_"))
    assert done["refused"] == {}


@pytest.mark.parametrize("kind", ["trade", "mark"])
def test_a_fault_on_a_candle_request_costs_that_series_and_not_the_daily_tick(tmp_path: Path, kind: str) -> None:
    fault = ConnectionResetError(104, "Connection reset by peer")
    answers = _lists((_A, _B))
    for name in (_A, _B):
        answers |= _name(name, _FIRST, _NOW)
    [url] = [url for url in answers if f"/{kind}/{_A}/" in url]

    done = _record(tmp_path, _Venue(answers | {url: fault}), "daily", _NOW, panel_names=[_A, _B])

    failed = [{"what": f"candles-{kind}", "name": _A, "reason": f"{type(fault).__name__}: {fault}"}]
    assert _index(done["tick"])["failed"] == failed
    assert [line["name"] for line in _lines(done["tick"], f"candles-{kind}")] == [_B]
    assert list((tmp_path / "staging").iterdir()) == []


@pytest.mark.parametrize(
    ("newest", "since", "start"),
    [
        pytest.param(None, None, _FIRST, id="no-daily-tick"),
        pytest.param(_utc(2026, 6, 9, 0, 40), None, _utc(2026, 6, 7), id="yesterday"),
        pytest.param(_utc(2026, 6, 4, 12, 40), None, _utc(2026, 6, 4), id="six-days-ago"),
        pytest.param(_utc(2026, 6, 9, 0, 40), _utc(2026, 5, 20, 12), _utc(2026, 5, 20, 12), id="since"),
        pytest.param(_utc(2026, 6, 9, 0, 40), _utc(2026, 3, 1), _FIRST, id="since-before-the-first-day"),
    ],
)
def test_the_daily_part_starts_where_the_last_one_did(
    tmp_path: Path, newest: datetime | None, since: datetime | None, start: datetime
) -> None:
    now = _utc(2026, 6, 10, 0, 40)
    if newest is not None:
        _put(_root(tmp_path), "daily", newest)
    venue = _Venue(_whole(now, start))

    done = _record(tmp_path, venue, "daily", now, since=since)

    assert done["failed"] == []
    assert _index(done["tick"])["since"] == start.isoformat()
    candles = [url for url in venue.asked if "/1h?" in url]
    assert len(candles) == 4 and all(f"/1h?from={_epoch(start)}&" in url for url in candles)
    if start == _FIRST:
        assert f"{_CHARTS}/trade/{_A}/1h?from=1775001600&to=1781046000" in venue.asked
    assert f"since={_epoch(start)}&" in next(url for url in venue.asked if "/slippage?" in url)
    rows = _kept(None if start == _FIRST else start)
    assert len(rows) == {_FIRST: 168, _utc(2026, 6, 7): 20, _utc(2026, 6, 4): 26, _utc(2026, 5, 20, 12): 55}[start]
    assert _lines(done["tick"], "funding") == [
        {"name": name, "rows": rows, "answer_sha256": hashlib.sha256(_FUNDING).hexdigest(), "answer_bytes": len(_FUNDING)}
        for name in (_A, _B)
    ]


def test_candles_are_asked_to_the_last_closed_hour(tmp_path: Path) -> None:
    now = _utc(2026, 6, 10, 0, 40, 10)
    venue = _Venue(_whole(now))

    done = _record(tmp_path, venue, "daily", now)

    assert sorted(url for url in venue.asked if "/1h?" in url) == sorted(
        f"{_CHARTS}/{kind}/{name}/1h?from=1775001600&to=1781046000" for kind in ("trade", "mark") for name in (_A, _B)
    )
    assert done["failed"] == []
    assert f"{_CHARTS}/analytics/{_A}/slippage?since=1780185600&to=1781052010&interval=3600" in venue.asked


_LAGGING = _utc(2026, 6, 8)
_THREE = [("candles-trade", _A), ("cost", _A), ("funding", _A)]
_BEHIND = {what: {_A: "2026-06-08T00:00:00+00:00"} for what, _ in _THREE}


def _daily_tick(tmp_path: Path, kind: str, now: datetime, own: datetime, lagging: datetime | None = None, **given) -> tuple:
    """A daily tick at `now` whose getter answers everything asked from `own`, but `PF_AAAUSD`'s trade candles, recorded
    cost and funding from `lagging`: all three where `kind` is `c`, none where it is `f`, the getter lacking their
    URLs, and a 403 for each where it is `r`."""
    late = own if lagging is None else lagging
    three: dict = {}
    for what, name in _THREE:
        three |= _series(what, name, late, now)
    answers = _lists() | _name(_B, own, now) | _series("candles-mark", _A, own, now)
    if kind == "c":
        answers |= three
    elif kind == "r":
        answers |= {url: kraken_candles.Refused(url, 403, b'{"error":"forbidden"}') for url in three}
    venue = _Venue(answers)
    return _record(tmp_path, venue, "daily", now, **given), venue


def _asked_behind(venue: _Venue, now: datetime) -> bool:
    """Whether `PF_AAAUSD`'s trade candles and recorded cost were asked from 2026-06-08."""
    candles = f"{_CHARTS}/trade/{_A}/1h?from=1780876800&to={_epoch(_closed(now))}"
    cost = f"{_CHARTS}/analytics/{_A}/slippage?since=1780876800&to={_epoch(now)}&interval=3600"
    return venue.asked.count(candles) == 1 and venue.asked.count(cost) == 1


@pytest.mark.parametrize(
    ("ticks", "last"), [("cf--c", _utc(2026, 6, 11)), ("cff-c", _utc(2026, 6, 11)), ("cffrrc", _utc(2026, 6, 12))]
)
def test_a_name_behind_is_asked_from_where_it_was_first_asked(tmp_path: Path, ticks: str, last: datetime) -> None:
    started = None
    for day, kind in enumerate(ticks):
        if kind == "-":
            continue
        now = _utc(2026, 6, 10, 0, 40) + timedelta(days=day)
        own = _utc(2026, 6, 7) if day == 0 else min(_day(now) - timedelta(days=3), started)
        given = {"since": own} if day == 0 else {}
        done, venue = _daily_tick(tmp_path, kind, now, own, _LAGGING if day > 1 else None, **given)
        index = _index(done["tick"])
        assert index["since"] == own.isoformat()
        if day == 1:
            assert own == _LAGGING
        if day > 1:
            assert _asked_behind(venue, now)
        if kind == "f":
            assert sorted(set(_named(index["failed"]))) == _THREE
            assert index["refused"] == {}
        else:
            assert index["failed"] == []
        if kind == "r":
            assert fr.counted(index["refused"]) == _THREE
        assert index["behind"] == ({} if kind == "c" else _BEHIND)
        started = _day(now)

    assert own == last
    assert venue.asked.count(_candle_url("mark", _A, last, _closed(now))) == 1
    assert venue.asked.count(_candle_url("trade", _B, last, _closed(now))) == 1
    assert {line["name"]: line["rows"] for line in _lines(done["tick"], "funding")} == {_A: _kept(_LAGGING), _B: _kept(last)}
    assert len(_kept(_LAGGING)) > len(_kept(last))


def test_a_name_behind_is_asked_from_where_it_was_first_asked_with_since_and_while_it_is_given(tmp_path: Path) -> None:
    for case in ("since", "dropped"):
        root = tmp_path / case
        _daily_tick(root, "c", _utc(2026, 6, 10, 0, 40), _utc(2026, 6, 7), since=_utc(2026, 6, 7))
        done, _ = _daily_tick(root, "f", _utc(2026, 6, 11, 0, 40), _LAGGING)
        assert _index(done["tick"])["behind"] == _BEHIND

    now, since = _utc(2026, 6, 11, 12, 40), _utc(2026, 6, 10)
    done, venue = _daily_tick(tmp_path / "since", "c", now, since, _LAGGING, since=since)
    index = _index(done["tick"])
    assert (index["failed"], index["since"], index["behind"]) == ([], "2026-06-10T00:00:00+00:00", {})
    assert _asked_behind(venue, now)
    assert venue.asked.count(_candle_url("mark", _A, since, _closed(now))) == 1
    assert venue.asked.count(_candle_url("trade", _B, since, _closed(now))) == 1
    assert {line["name"]: line["rows"] for line in _lines(done["tick"], "funding")} == {_A: _kept(_LAGGING), _B: _kept(since)}

    now = _utc(2026, 6, 12, 0, 40)
    venue = _Venue(_lists((_B,)) | _name(_B, _utc(2026, 6, 9), now))
    done = _record(tmp_path / "dropped", venue, "daily", now)
    index = _index(done["tick"])
    assert (index["failed"], index["since"], index["behind"]) == ([], "2026-06-09T00:00:00+00:00", {})
    assert not any(_A in url for url in venue.asked)


def test_a_tick_never_overwrites_one(tmp_path: Path) -> None:
    tick = _record(tmp_path, _Venue(_books(_A, _B)), "hourly", _HOUR)["tick"]
    first = {path.name: path.read_bytes() for path in tick.iterdir()}
    venue = _Venue(_books(_A, _B) | {_book_url(_A): _book([[9, 400]], [[10, 400]])})

    with pytest.raises(DerivativesError, match=rf"^{re.escape(str(tick))} exists: a tick is written once"):
        _record(tmp_path, venue, "hourly", _HOUR)

    assert {path.name: path.read_bytes() for path in tick.iterdir()} == first
    assert venue.asked == []
    assert list((tmp_path / "staging").iterdir()) == []


def test_a_staged_directory_of_the_ticks_second_is_refused(tmp_path: Path) -> None:
    staged = tmp_path / "staging" / "hourly-20260403T002700Z"
    staged.mkdir(parents=True)
    venue = _Venue(_books(_A, _B))

    with pytest.raises(DerivativesError, match=rf"^{re.escape(str(staged))} exists: a tick is assembled in a directory"):
        _record(tmp_path, venue, "hourly", _HOUR)

    assert venue.asked == [] and list(staged.iterdir()) == []
    assert list(_root(tmp_path).glob("*-*-*")) == []
    later = _record(tmp_path, _Venue(_books(_A, _B)), "hourly", _HOUR + timedelta(seconds=1))
    assert later["tick"].is_dir() and later["left"] == [staged.name]


def test_the_second_tick_of_a_part_names_its_first(tmp_path: Path) -> None:
    tomorrow = _NOW + timedelta(days=1)
    hour_one = _record(tmp_path, _Venue(_books(_A, _B)), "hourly", _HOUR)["tick"]
    day_one = _record(tmp_path, _Venue(_whole(_NOW)), "daily", _NOW)["tick"]
    hour_two = _record(tmp_path, _Venue(_books(_A, _B)), "hourly", _HOUR + timedelta(hours=1))["tick"]
    day_two = _record(tmp_path, _Venue(_whole(tomorrow)), "daily", tomorrow)["tick"]

    assert _index(hour_one)["prev"] is None and _index(day_one)["prev"] is None
    assert _index(hour_two)["prev"] == _sha(hour_one / "index.json")
    assert _index(day_two)["prev"] == _sha(day_one / "index.json")
    assert _sha(hour_one / "index.json") != _sha(day_one / "index.json")


def test_a_staging_directory_on_another_device_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    staging = tmp_path / "staging"
    real = os.stat

    def elsewhere(path, *args, **kwargs):
        found = real(path, *args, **kwargs)
        if isinstance(path, (str, os.PathLike)) and Path(path) == staging:
            return os.stat_result((*found[:2], found.st_dev + 1, *found[3:10]))
        return found

    monkeypatch.setattr(fr.os, "stat", elsewhere)
    venue = _Venue(_books(_A, _B))

    with pytest.raises(DerivativesError, match="are on different devices"):
        _record(tmp_path, venue, "hourly", _HOUR)

    assert venue.asked == []
    assert list(_root(tmp_path).iterdir()) == []


# `health`. A case's ticks are indexes alone, written here as `record` writes one.

_READ = _utc(2026, 6, 20, 12, 40)
_HOURS = [_READ - timedelta(minutes=13, hours=back) for back in (2, 1, 0)]
_DAYS = [_utc(2026, 6, day, 0, 40) for day in (18, 19, 20)]
_SIX = [f"PF_{letter * 3}USD" for letter in "ABCDEF"]
_NO_HOURLY = "no hourly tick started in the 2 hours before 2026-06-20T12:40:00Z"
_APART = "started more than 90 minutes apart"
_PREV = "holds a prev that is not the sha256 of the index of"
_NO_DAILY = "no daily tick started in the 28 hours before 2026-06-20T12:40:00Z"
_DAYS_APART = "started on UTC days more than one apart"
_FAILING = "in failed"
_FEW_ROWS = "book rows for the"
_LATE = "later than the UTC day"
_MANY_REFUSED = "was refused the book of 6 listed names"
_REFUSED = "were refused the"


def _put(root: Path, part: str, started: datetime, **changed) -> str:
    """A published tick that is its `index.json` alone, chained to the newest of its part; its name in a line."""
    ticks = sorted(root.glob(f"*/{part}-*Z"))
    index = {
        "set": fr.SET,
        "part": part,
        "started": started.isoformat(),
        "finished": started.isoformat(),
        "since": None,
        "prev": _sha(ticks[-1] / "index.json") if ticks else None,
        "files": {},
        "answers": 3,
        "asked": 2,
        "rows": 2,
        "failed": [],
        "refused": {},
        "behind": None,
    }
    if part == "daily":
        index |= {"since": (_day(started) - timedelta(days=3)).isoformat(), "asked": None, "rows": None, "behind": {}}
    tick = root / f"{started:%Y-%m-%d}" / f"{part}-{started:%H%M%S}Z"
    tick.mkdir(parents=True)
    (tick / "index.json").write_text(json.dumps(index | changed))
    return f"{tick.parent.name}/{tick.name}"


def _chain(tmp_path: Path, part: str, starts: list[datetime], changed: dict[int, dict] | None = None) -> list[str]:
    """A tick of `part` at each of `starts`, oldest first, the one at position `n` with `changed[n]`; their names."""
    return [_put(tmp_path / fr.SET, part, started, **(changed or {}).get(at, {})) for at, started in enumerate(starts)]


def _failing(what: str, name: str) -> dict:
    return {"failed": [{"what": what, "name": name, "reason": "the venue gave no answer in time"}]}


def _refusing(what: str, status: int, *listed: str, names: int | None = None) -> dict:
    return {"refused": {what: {str(status): {"names": len(listed) if names is None else names, "listed": list(listed)}}}}


def test_the_made_up_index_has_the_keys_of_a_recorded_one(tmp_path: Path) -> None:
    for part, venue, now in (("hourly", _Venue(_books(_A, _B)), _HOUR), ("daily", _Venue(_whole(_NOW)), _NOW)):
        recorded = _index(_record(tmp_path, venue, part, now)["tick"])
        _put(tmp_path / "made-up" / fr.SET, part, now)
        made_up = _index(tmp_path / "made-up" / fr.SET / f"{now:%Y-%m-%d}" / f"{part}-{now:%H%M%S}Z")
        assert list(made_up) == list(recorded)
        assert {key: type(value) for key, value in made_up.items()} == {key: type(value) for key, value in recorded.items()}


def test_health_of_a_clean_recording_is_empty(tmp_path: Path) -> None:
    for day, start in ((3, _FIRST), (4, _FIRST), (5, _utc(2026, 4, 2))):
        now = _utc(2026, 4, day, 0, 40)
        assert _record(tmp_path, _Venue(_whole(now, start)), "daily", now)["failed"] == []
    for hour in (10, 11, 12):
        assert _record(tmp_path, _Venue(_books(_A, _B)), "hourly", _utc(2026, 4, 5, hour, 27))["failed"] == []

    assert fr.health(tmp_path / "data", _utc(2026, 4, 5, 12, 40)) == []
    assert len(list(_root(tmp_path).glob("*/*/index.json"))) == 6


def _stale_hourly(tmp_path: Path) -> tuple[str, list[str]]:
    names = _chain(tmp_path, "hourly", [_READ - timedelta(minutes=13, hours=back) for back in (5, 4, 3)])
    _chain(tmp_path, "daily", _DAYS)
    return _NO_HOURLY, [f"the newest is {names[-1]}"]


def _broken_prev(tmp_path: Path) -> tuple[str, list[str]]:
    names = _chain(tmp_path, "hourly", _HOURS, {2: {"prev": "0" * 64}})
    _chain(tmp_path, "daily", _DAYS)
    return _PREV, names[1:]


def _stale_daily(tmp_path: Path) -> tuple[str, list[str]]:
    _chain(tmp_path, "hourly", _HOURS)
    names = _chain(tmp_path, "daily", [day - timedelta(days=1) for day in _DAYS])
    return _NO_DAILY, [f"the newest is {names[-1]}"]


def _failed_thrice(tmp_path: Path) -> tuple[str, list[str]]:
    names = _chain(tmp_path, "hourly", _HOURS, dict.fromkeys(range(3), _failing("book", _A)))
    _chain(tmp_path, "daily", _DAYS)
    return _FAILING, ["3 hourly ticks in a row", names[0], names[2], f"the book of {_A}"]


def _few_rows(tmp_path: Path) -> tuple[str, list[str]]:
    names = _chain(tmp_path, "hourly", _HOURS, {2: {"asked": 10, "rows": 4}})
    _chain(tmp_path, "daily", _DAYS)
    return _FEW_ROWS, [names[2], "4 book rows for the 10 names"]


def _late_since(tmp_path: Path) -> tuple[str, list[str]]:
    _chain(tmp_path, "hourly", _HOURS)
    names = _chain(tmp_path, "daily", _DAYS, {2: {"since": "2026-06-20T00:00:00+00:00"}})
    return _LATE, names[1:]


def _books_refused(tmp_path: Path) -> tuple[str, list[str]]:
    names = _chain(tmp_path, "hourly", _HOURS, {2: {"asked": 12, "rows": 6} | _refusing("book", 404, *_SIX)})
    _chain(tmp_path, "daily", _DAYS)
    return _MANY_REFUSED, [names[2]]


def _funding_refused(tmp_path: Path) -> tuple[str, list[str]]:
    _chain(tmp_path, "hourly", _HOURS)
    names = _chain(tmp_path, "daily", _DAYS, dict.fromkeys(range(3), _refusing("funding", 403, _A)))
    return _REFUSED, ["3 daily ticks in a row", names[0], names[2], f"the funding of {_A}"]


@pytest.mark.parametrize(
    "fault",
    [_stale_hourly, _broken_prev, _stale_daily, _failed_thrice, _few_rows, _late_since, _books_refused, _funding_refused],
    ids=lambda fault: fault.__name__.lstrip("_"),
)
def test_health_names_each_fault(tmp_path: Path, fault) -> None:
    phrase, named = fault(tmp_path)

    lines = fr.health(tmp_path, _READ)

    assert len(lines) == 1, lines
    assert phrase in lines[0]
    assert all(name in lines[0] for name in named), lines


def test_health_of_made_up_ticks_without_a_fault_is_empty(tmp_path: Path) -> None:
    _chain(tmp_path, "hourly", _HOURS)
    _chain(tmp_path, "daily", _DAYS)

    assert fr.health(tmp_path, _READ) == []


@pytest.mark.parametrize(("minutes", "stale"), [(119, False), (121, True)])
def test_health_reads_whether_the_hourly_part_is_running(tmp_path: Path, minutes: int, stale: bool) -> None:
    newest = _READ - timedelta(minutes=minutes)
    names = _chain(tmp_path, "hourly", [newest - timedelta(hours=back) for back in (2, 1, 0)])
    _chain(tmp_path, "daily", _DAYS)

    lines = fr.health(tmp_path, _READ)

    assert lines == ([f"{_NO_HOURLY}: the newest is {names[-1]}"] if stale else [])


def test_health_names_a_recording_with_no_hourly_tick(tmp_path: Path) -> None:
    _chain(tmp_path, "daily", _DAYS)

    assert fr.health(tmp_path, _READ) == [f"{_NO_HOURLY}: the newest is none"]


def test_health_names_a_recording_with_no_tick(tmp_path: Path) -> None:
    assert fr.health(tmp_path, _READ) == [f"{_NO_HOURLY}: the newest is none", f"{_NO_DAILY}: the newest is none"]


@pytest.mark.parametrize(("minutes", "apart"), [(89, False), (91, True)])
def test_health_reads_two_hourly_ticks_by_how_far_apart_they_started(tmp_path: Path, minutes: int, apart: bool) -> None:
    names = _chain(tmp_path, "hourly", [_HOURS[-1] - timedelta(minutes=minutes), _HOURS[-1]])
    _chain(tmp_path, "daily", _DAYS)

    lines = fr.health(tmp_path, _READ)

    assert lines == ([f"the hourly ticks {names[0]} and {names[1]} {_APART}"] if apart else [])


@pytest.mark.parametrize(("asked", "rows", "few"), [(10, 5, False), (10, 4, True), (0, 0, True), (1, 1, False)])
def test_health_reads_an_hourly_tick_s_rows_against_what_it_asked(tmp_path: Path, asked: int, rows: int, few: bool) -> None:
    names = _chain(tmp_path, "hourly", _HOURS, {1: {"asked": asked, "rows": rows}})
    _chain(tmp_path, "daily", _DAYS)

    lines = fr.health(tmp_path, _READ)

    assert lines == ([f"{names[1]} wrote {rows} {_FEW_ROWS} {asked} names it had to ask"] if few else [])


def _sixty(tmp_path: Path, fault: str, back: int) -> tuple[str, list[str]]:
    """Sixty hourly ticks an hour apart with `fault` at the tick `back` ticks before the newest, and a clean daily
    part; the fault's line and the ticks it names."""
    behind = list(range(59, -1, -1))
    changed = {
        "taken_out": {},
        "few_rows": {back: {"asked": 10, "rows": 4}},
        "books_refused": {back: {"asked": 12, "rows": 6} | _refusing("book", 404, *_SIX)},
        "failed_thrice": dict.fromkeys((back, back - 1, back - 2), _failing("book", _A)),
    }[fault]
    if fault == "taken_out":
        behind.remove(back)
    starts = [_READ - timedelta(minutes=13, hours=hours) for hours in behind]
    placed = {behind.index(at): change for at, change in changed.items()}
    names = dict(zip(behind, _chain(tmp_path, "hourly", starts, placed), strict=True))
    _chain(tmp_path, "daily", _DAYS)
    return {
        "taken_out": (_APART, [names.get(back + 1), names.get(back - 1)]),
        "few_rows": (_FEW_ROWS, [names.get(back)]),
        "books_refused": (_MANY_REFUSED, [names.get(back)]),
        "failed_thrice": (_FAILING, [names.get(back), names.get(back - 2)]),
    }[fault]


@pytest.mark.parametrize("fault", ["taken_out", "few_rows", "books_refused", "failed_thrice"])
def test_health_reads_a_fault_forty_ticks_back(tmp_path: Path, fault: str) -> None:
    phrase, named = _sixty(tmp_path, fault, 40)

    lines = fr.health(tmp_path, _READ)

    assert len(lines) == 1, lines
    assert phrase in lines[0]
    assert all(name in lines[0] for name in named), lines


@pytest.mark.parametrize("fault", ["taken_out", "few_rows", "books_refused", "failed_thrice"])
def test_health_reads_no_fault_fifty_ticks_back(tmp_path: Path, fault: str) -> None:
    _sixty(tmp_path, fault, 50)

    assert fr.health(tmp_path, _READ) == []


def test_health_reads_the_window_s_last_tick_and_not_the_one_before_it(tmp_path: Path) -> None:
    _sixty(tmp_path / "in", "few_rows", 47)
    _sixty(tmp_path / "out", "few_rows", 48)

    assert len(fr.health(tmp_path / "in", _READ)) == 1
    assert fr.health(tmp_path / "out", _READ) == []


def test_health_passes_a_daily_tick_27_hours_old(tmp_path: Path) -> None:
    newest = _READ - timedelta(hours=27)
    _chain(tmp_path, "hourly", _HOURS)
    _chain(tmp_path, "daily", [newest - timedelta(days=2), newest - timedelta(days=1), newest])

    assert fr.health(tmp_path, _READ) == []


def _two_days(tmp_path: Path, first: datetime, second: datetime, following: int = 0) -> tuple[list[str], datetime]:
    """Daily ticks at `first` and `second` and on each of the `following` days after, with a clean hourly part; their
    names, and a time an hour after the newest."""
    names = _chain(tmp_path, "daily", [first, second, *(second + timedelta(days=more) for more in range(1, following + 1))])
    now = second + timedelta(days=following, hours=1)
    _chain(tmp_path, "hourly", [now - timedelta(minutes=13, hours=back) for back in (2, 1, 0)])
    return names, now


def test_health_reads_daily_ticks_by_the_days_they_started_on(tmp_path: Path) -> None:
    _, now = _two_days(tmp_path / "next-day", _utc(2026, 6, 18, 0, 40), _utc(2026, 6, 19, 12, 40))
    assert fr.health(tmp_path / "next-day", now) == []

    names, now = _two_days(tmp_path / "two-days-on", _utc(2026, 6, 18, 12, 40), _utc(2026, 6, 20, 0, 40))
    assert fr.health(tmp_path / "two-days-on", now) == [f"the daily ticks {names[0]} and {names[1]} {_DAYS_APART}"]

    names, now = _two_days(tmp_path / "six-newer", _utc(2026, 6, 18, 12, 40), _utc(2026, 6, 20, 0, 40), following=5)
    assert fr.health(tmp_path / "six-newer", now) == [f"the daily ticks {names[0]} and {names[1]} {_DAYS_APART}"]

    _, now = _two_days(tmp_path / "seven-newer", _utc(2026, 6, 18, 12, 40), _utc(2026, 6, 20, 0, 40), following=6)
    assert fr.health(tmp_path / "seven-newer", now) == []


def test_health_names_a_name_three_daily_ticks_running(tmp_path: Path) -> None:
    days = [_utc(2026, 6, day, 0, 40) for day in (16, 17, 18, 19, 20)]
    _chain(tmp_path / "failed", "hourly", _HOURS)
    names = _chain(tmp_path / "failed", "daily", days, dict.fromkeys((1, 2, 3), _failing("cost", _A)))
    assert fr.health(tmp_path / "failed", _READ) == [
        f"3 daily ticks in a row, {names[1]} to {names[3]}, name the cost of {_A} in failed"
    ]

    _chain(tmp_path / "refused", "hourly", _HOURS)
    names = _chain(tmp_path / "refused", "daily", days, dict.fromkeys((1, 2, 3), _refusing("cost", 403, _A)))
    assert fr.health(tmp_path / "refused", _READ) == [
        f"3 daily ticks in a row, {names[1]} to {names[3]}, were refused the cost of {_A}, a listed name"
    ]

    _chain(tmp_path / "list", "hourly", _HOURS)
    names = _chain(tmp_path / "list", "daily", days, dict.fromkeys(range(5), _failing("asset-pairs", None)))
    assert fr.health(tmp_path / "list", _READ) == [f"5 daily ticks in a row, {names[0]} to {names[4]}, name asset-pairs in failed"]


_NO_FAULT = {
    "two_of_the_newest_three": ("daily", dict.fromkeys((0, 1, 3, 4), _failing("cost", _A))),
    "five_books_refused": ("hourly", {2: _refusing("book", 404, *_SIX[:5])}),
    "off_the_list": ("daily", dict.fromkeys((2, 3, 4), _refusing("funding", 404, names=1))),
    "different_names": ("daily", {at: _refusing("funding", 403, name) for at, name in zip((2, 3, 4), _SIX[:3], strict=True)}),
    "a_late_since_reached_back_to": (
        "daily",
        {3: {"since": "2026-06-19T00:00:00+00:00"}, 4: {"since": "2026-06-18T00:00:00+00:00"}},
    ),
}


@pytest.mark.parametrize("case", list(_NO_FAULT))
def test_health_passes_what_is_no_fault(tmp_path: Path, case: str) -> None:
    part, changed = _NO_FAULT[case]
    days = [_utc(2026, 6, day, 0, 40) for day in (16, 17, 18, 19, 20)]
    _chain(tmp_path, "hourly", _HOURS, changed if part == "hourly" else None)
    _chain(tmp_path, "daily", days, changed if part == "daily" else None)

    assert fr.health(tmp_path, _READ) == []
