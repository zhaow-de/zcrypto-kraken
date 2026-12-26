from __future__ import annotations

import gzip
import io
import json
import urllib.error
from datetime import UTC, datetime, timedelta
from email.message import Message
from itertools import pairwise
from pathlib import Path

import pytest

from cli.derivatives import kraken_candles as kc
from cli.derivatives.errors import DerivativesError

_A, _B = "PF_AAAUSD", "PF_BBBUSD"
_FIRST, _END = 1640995200, 1774998000
_CHARTS = "https://futures.kraken.com/api/charts/v1"
_NO_CANDLE = {False: b'{"candles":[],"more_candles":false}\n', True: b'{"candles":[],"more_candles":true}\n'}
_WRONG = b'{"result": "error", "error": "x"}'


class _Venue:
    """The getter of a case: its answers by URL, and every URL it was asked, in order."""

    def __init__(self, answers: dict[str, bytes]) -> None:
        self.answers = answers
        self.asked: list[str] = []

    def __call__(self, url: str) -> bytes:
        self.asked.append(url)
        if url not in self.answers:
            raise DerivativesError(f"the case holds no answer for {url}")
        return self.answers[url]


def _at(hour: int) -> int:
    return _FIRST + 3600 * hour


def _candle_url(tick: str, contract: str, cursor: int, to: int = _END) -> str:
    return f"{_CHARTS}/{tick}/{contract}/1h?from={cursor}&to={to}"


def _page(hours: list[int], more: bool) -> bytes:
    """A candle answer with a candle at each of `hours` after `_FIRST`, written as no `json.dumps` default writes it, so
    that a body parsed and written again is not the body."""
    candles = [
        {
            "time": _at(hour) * 1000,
            "open": f"{hour}.5",
            "high": f"{hour}.75",
            "low": f"{hour}.25",
            "close": f"{hour}.6",
            "volume": "3",
        }
        for hour in hours
    ]
    return json.dumps({"candles": candles, "more_candles": more}, separators=(",", ":")).encode() + b"\n"


def _series(tick: str, contract: str, pages: list[tuple[int, bytes]]) -> dict[str, bytes]:
    return {_candle_url(tick, contract, cursor): body for cursor, body in pages}


def _save(folder: Path, name: str, body: bytes) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(gzip.compress(body))


def _kept(folder: Path) -> dict[str, bytes]:
    """Every file of `folder` by name: a saved answer's body, and `done.json`'s text."""
    return {
        path.name: gzip.decompress(path.read_bytes()) if path.name.endswith(".gz") else path.read_bytes()
        for path in sorted(folder.iterdir())
    }


def _fetch_candles(contracts: list[str], raw: Path, venue: _Venue, slept: list[float] | None = None, **changed: object) -> dict:
    return kc.fetch_candles(contracts, raw, get=venue, pause=0.25, sleep=(slept if slept is not None else []).append, **changed)


def test_the_names_of_the_service() -> None:
    assert kc.BASE == _CHARTS
    assert kc.FIRST == datetime(2022, 1, 1, tzinfo=UTC)
    assert kc.END == datetime(2026, 3, 31, 23, tzinfo=UTC)
    assert kc.TICKS == ("trade", "mark")
    assert (int(kc.FIRST.timestamp()), int(kc.END.timestamp())) == (_FIRST, _END)


def test_three_pages_are_asked_in_order_and_kept_byte_for_byte(tmp_path: Path) -> None:
    raw = tmp_path / "set" / "raw"
    first, second, third = _page([1000, 1001], True), _page([1002, 1004], True), _page([1005, 1006], False)
    mark = _page([1000], False)
    venue = _Venue(
        _series("trade", _A, [(_FIRST, first), (_at(1002), second), (_at(1005), third)]) | _series("mark", _A, [(_FIRST, mark)])
    )
    slept: list[float] = []

    told = _fetch_candles([_A], raw, venue, slept)

    assert venue.asked == [
        "https://futures.kraken.com/api/charts/v1/trade/PF_AAAUSD/1h?from=1640995200&to=1774998000",
        "https://futures.kraken.com/api/charts/v1/trade/PF_AAAUSD/1h?from=1644602400&to=1774998000",
        "https://futures.kraken.com/api/charts/v1/trade/PF_AAAUSD/1h?from=1644613200&to=1774998000",
        "https://futures.kraken.com/api/charts/v1/mark/PF_AAAUSD/1h?from=1640995200&to=1774998000",
    ]
    assert _kept(raw / "trade" / _A) == {
        "0001-1640995200.json.gz": first,
        "0002-1644602400.json.gz": second,
        "0003-1644613200.json.gz": third,
        "done.json": b'{"pages": 3}',
    }
    assert _kept(raw / "mark" / _A) == {"0001-1640995200.json.gz": mark, "done.json": b'{"pages": 1}'}
    assert told == {"contracts": 1, "pages": 4, "skipped": 0}
    assert slept == [0.25, 0.25, 0.25]


def test_a_last_page_of_one_candle_at_its_cursor_ends_the_series(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    last = _page([14], False)
    venue = _Venue(
        _series("trade", _A, [(_FIRST, _page([10, 11], True)), (_at(12), _page([12, 13], True)), (_at(14), last)])
        | _series("mark", _A, [(_FIRST, _NO_CANDLE[False])])
    )

    _fetch_candles([_A], raw, venue)

    kept = _kept(raw / "trade" / _A)
    assert sorted(kept) == ["0001-1640995200.json.gz", f"0002-{_at(12)}.json.gz", f"0003-{_at(14)}.json.gz", "done.json"]
    assert kept[f"0003-{_at(14)}.json.gz"] == last
    assert json.loads(kept["done.json"]) == {"pages": 3}


def test_a_page_that_does_not_advance_is_refused() -> None:
    first = _page([10, 11], True)
    venue = _Venue(_series("trade", _A, [(_FIRST, first), (_at(12), _page([9, 10], True))]))
    answers = kc.pages(venue, "trade", _A, start=kc.FIRST, end=kc.END, pause=0.0, sleep=lambda _: None)

    assert next(answers) == first
    with pytest.raises(DerivativesError, match=rf"{_A}.*no later candle"):
        next(answers)
    assert venue.asked == [_candle_url("trade", _A, _FIRST), _candle_url("trade", _A, _at(12))]


@pytest.mark.parametrize("more", [False, True])
def test_an_answer_of_no_candle_ends_the_series(tmp_path: Path, more: bool) -> None:
    raw = tmp_path / "raw"
    venue = _Venue(_series("trade", _A, [(_FIRST, _NO_CANDLE[more])]) | _series("mark", _A, [(_FIRST, _NO_CANDLE[more])]))
    done = {} if more else {"done.json": b'{"pages": 1}'}

    told = _fetch_candles([_A], raw, venue)

    assert told == {"contracts": 1, "pages": 2, "skipped": 0}
    for tick in kc.TICKS:
        assert _kept(raw / tick / _A) == {"0001-1640995200.json.gz": _NO_CANDLE[more]} | done
    asked = list(venue.asked)
    assert _fetch_candles([_A], raw, venue) == {"contracts": 1, "pages": 0, "skipped": 0 if more else 1}
    assert venue.asked == asked


@pytest.mark.parametrize(
    ("body", "shape"),
    [
        (_WRONG, "keys error, result; 33 bytes"),
        (b"<html>", "no JSON object; 6 bytes"),
        (b'{"candles": {"time": 1}, "more_candles": true}', "keys candles, more_candles; 46 bytes"),
        (b'{"candles": [{"open": "1"}], "more_candles": true}', "keys candles, more_candles; 50 bytes"),
    ],
)
def test_a_body_that_is_no_candle_answer_is_refused_with_its_shape(tmp_path: Path, body: bytes, shape: str) -> None:
    raw = tmp_path / "raw"
    venue = _Venue(_series("trade", _A, [(_FIRST, body)]))

    with pytest.raises(DerivativesError, match=rf"trade.*{_A}.*{shape}"):
        _fetch_candles([_A], raw, venue)

    assert venue.asked == [_candle_url("trade", _A, _FIRST)]
    assert _kept(raw / "trade" / _A) == {}


def test_shape_names_an_objects_keys_and_the_byte_count() -> None:
    assert kc.shape(b'{"result": "error", "error": "x"}') == "keys error, result; 33 bytes"
    assert kc.shape(b"<html>") == "no JSON object; 6 bytes"
    assert kc.shape(b"[1, 2]") == "no JSON object; 6 bytes"
    assert kc.shape(b"\xff\xfe") == "no JSON object; 2 bytes"


def test_an_end_past_the_last_hour_is_refused(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    late = kc.END + timedelta(hours=1)
    url = _candle_url("trade", _A, _FIRST, _END + 3600)
    venue = _Venue({url: _NO_CANDLE[False]})

    with pytest.raises(DerivativesError, match=r"ends at 2026-03-31T23:00:00\+00:00.*2026-04-01T00:00:00\+00:00"):
        _fetch_candles([_A], raw, venue, end=late)
    assert venue.asked == []

    with pytest.raises(DerivativesError, match=r"ends at 2026-03-31T23:00:00\+00:00.*2026-04-01T00:00:00\+00:00"):
        kc.fetch_costs([_A], raw, start=kc.END - timedelta(days=60), end=late, get=venue, pause=0.0, sleep=lambda _: None)
    assert venue.asked == []
    assert not raw.exists()

    assert list(kc.pages(venue, "trade", _A, start=kc.FIRST, end=late, pause=0.0, sleep=lambda _: None)) == [_NO_CANDLE[False]]
    assert venue.asked == [url]


def test_a_resumed_fetch_asks_from_the_last_saved_candle(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    for tick in kc.TICKS:
        (raw / tick / _A).mkdir(parents=True)
        (raw / tick / _A / "done.json").write_text('{"pages": 7}')
    _save(raw / "trade" / _B, "0001-1640995200.json.gz", _page([10, 11], True))
    second, third, mark = _page([12, 13], True), _page([14, 15], False), _page([10, 11], False)
    venue = _Venue(_series("trade", _B, [(_at(12), second), (_at(14), third)]) | _series("mark", _B, [(_FIRST, mark)]))

    told = _fetch_candles([_A, _B], raw, venue)

    assert venue.asked == [_candle_url("trade", _B, _at(12)), _candle_url("trade", _B, _at(14)), _candle_url("mark", _B, _FIRST)]
    assert told == {"contracts": 2, "pages": 3, "skipped": 1}
    assert _kept(raw / "trade" / _B) == {
        "0001-1640995200.json.gz": _page([10, 11], True),
        f"0002-{_at(12)}.json.gz": second,
        f"0003-{_at(14)}.json.gz": third,
        "done.json": b'{"pages": 3}',
    }
    assert _kept(raw / "mark" / _B) == {"0001-1640995200.json.gz": mark, "done.json": b'{"pages": 1}'}
    for tick in kc.TICKS:
        assert _kept(raw / tick / _A) == {"done.json": b'{"pages": 7}'}


def test_a_saved_last_page_is_marked_done_with_no_request(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    _save(raw / "trade" / _A, "0001-1640995200.json.gz", _page([10, 11], True))
    _save(raw / "trade" / _A, f"0002-{_at(12)}.json.gz", _page([12], False))
    _save(raw / "mark" / _A, "0001-1640995200.json.gz", _NO_CANDLE[False])
    venue = _Venue({})

    told = _fetch_candles([_A], raw, venue)

    assert venue.asked == []
    assert told == {"contracts": 1, "pages": 0, "skipped": 0}
    assert (raw / "trade" / _A / "done.json").read_bytes() == b'{"pages": 2}'
    assert (raw / "mark" / _A / "done.json").read_bytes() == b'{"pages": 1}'


def test_a_saved_page_that_cannot_be_read_is_refused(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    folder = raw / "trade" / _A
    folder.mkdir(parents=True)
    (folder / "0001-1640995200.json.gz").write_bytes(gzip.compress(_page([10, 11], True))[:20])
    venue = _Venue({})

    with pytest.raises(DerivativesError, match=r"0001-1640995200\.json\.gz.*cannot be read"):
        _fetch_candles([_A], raw, venue)

    assert venue.asked == []


class _Opener:
    """`urlopen`'s stand-in: each call takes the next of `outcomes`, raising an exception and answering bytes."""

    def __init__(self, *outcomes: bytes | Exception) -> None:
        self.outcomes = list(outcomes)
        self.calls: list[tuple[object, float]] = []

    def __call__(self, request: object, *, timeout: float) -> io.BytesIO:
        self.calls.append((request, timeout))
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return io.BytesIO(outcome)


def _http(status: int, body: bytes = b"") -> urllib.error.HTTPError:
    return urllib.error.HTTPError("https://example.invalid/x", status, "said so", Message(), io.BytesIO(body))


def _getter(opener: _Opener, slept: list[float]):
    return kc.getter(opener=opener, sleep=slept.append)


def test_the_getter_tries_again_after_each_wait() -> None:
    opener = _Opener(urllib.error.URLError("down"), urllib.error.URLError("down"), b"the body")
    slept: list[float] = []

    assert _getter(opener, slept)("https://example.invalid/x") == b"the body"

    assert len(opener.calls) == 3
    assert slept == [5.0, 20.0]


def test_the_getter_gives_up_after_the_last_wait() -> None:
    opener = _Opener(urllib.error.URLError("down"), TimeoutError("slow"), _http(503), urllib.error.URLError("the fourth"))
    slept: list[float] = []

    with pytest.raises(DerivativesError, match=r"https://example\.invalid/x.*4 tries.*the fourth") as refusal:
        _getter(opener, slept)("https://example.invalid/x")

    assert refusal.type is DerivativesError
    assert len(opener.calls) == 4
    assert slept == [5.0, 20.0, 60.0]


def test_a_404_is_the_services_answer() -> None:
    opener = _Opener(_http(404, b'{"error": "no such market"}'), b"never reached")
    slept: list[float] = []

    with pytest.raises(kc.Refused, match=r"404.*https://example\.invalid/x") as refusal:
        _getter(opener, slept)("https://example.invalid/x")

    assert isinstance(refusal.value, DerivativesError)
    assert refusal.value.status == 404
    assert refusal.value.body == b'{"error": "no such market"}'
    assert len(opener.calls) == 1
    assert slept == []


@pytest.mark.parametrize("status", [408, 429, 500])
def test_a_status_that_may_pass_is_slept_on_and_tried_again(status: int) -> None:
    opener = _Opener(_http(status), b"the body")
    slept: list[float] = []

    assert _getter(opener, slept)("https://example.invalid/x") == b"the body"

    assert len(opener.calls) == 2
    assert slept == [5.0]


def test_the_getter_names_its_client_and_its_timeout() -> None:
    opener = _Opener(b"the body")

    _getter(opener, [])("https://example.invalid/x?from=1&to=2")

    ((request, timeout),) = opener.calls
    assert request.full_url == "https://example.invalid/x?from=1&to=2"
    assert request.get_header("User-agent") == "research-client"
    assert timeout == 30


def _cost(stamps: list[int], more: bool = False) -> bytes:
    """A recorded-cost answer with a row at each of `stamps`, written as no `json.dumps` default writes it."""
    sizes = {"slippage_1k": [f"{100 + i}.5" for i in range(len(stamps))], "slippage_10k": [None] * len(stamps)}
    answer = {"result": {"timestamp": stamps, "data": {"ask": sizes, "bid": sizes}, "more": more}, "errors": []}
    return json.dumps(answer, separators=(",", ":")).encode() + b"\n"


def _cost_url(contract: str, since: int, to: int) -> str:
    return f"{_CHARTS}/analytics/{contract}/slippage?since={since}&to={to}&interval=3600"


def _fetch_costs(contracts: list[str], raw: Path, venue: _Venue, slept: list[float] | None = None) -> dict:
    start = kc.END - timedelta(days=100)
    return kc.fetch_costs(contracts, raw, start=start, get=venue, pause=0.25, sleep=(slept if slept is not None else []).append)


_SINCE, _CUT = 1766358000, 1771542000  # 100 days before `_END`, and 60 days on


def test_cost_windows_are_sixty_days_cut_at_the_end() -> None:
    windows = kc.cost_windows(datetime(2023, 9, 30, tzinfo=UTC), kc.END)
    assert len(windows) == 16
    assert windows[0] == (1696032000, 1701216000)
    assert windows[-1] == (1773792000, 1774998000)
    assert all(after[0] == before[1] for before, after in pairwise(windows))

    end = datetime(2025, 3, 2, 5, tzinfo=UTC)
    assert kc.cost_windows(end - timedelta(days=60), end) == [(int(end.timestamp()) - 5184000, int(end.timestamp()))]
    assert kc.cost_windows(kc.END - timedelta(days=100), kc.END) == [(_SINCE, _CUT), (_CUT, _END)]


def test_the_cost_windows_are_fetched_and_kept(tmp_path: Path) -> None:
    raw = tmp_path / "set" / "raw"
    bodies = [_cost([]), _cost([_CUT, _CUT + 3600]), _cost([_SINCE + 7200]), _cost([_END - 3600, _END])]
    urls = [
        "https://futures.kraken.com/api/charts/v1/analytics/PF_AAAUSD/slippage?since=1766358000&to=1771542000&interval=3600",
        "https://futures.kraken.com/api/charts/v1/analytics/PF_AAAUSD/slippage?since=1771542000&to=1774998000&interval=3600",
        "https://futures.kraken.com/api/charts/v1/analytics/PF_BBBUSD/slippage?since=1766358000&to=1771542000&interval=3600",
        "https://futures.kraken.com/api/charts/v1/analytics/PF_BBBUSD/slippage?since=1771542000&to=1774998000&interval=3600",
    ]
    venue = _Venue(dict(zip(urls, bodies, strict=True)))
    slept: list[float] = []

    told = _fetch_costs([_A, _B], raw, venue, slept)

    assert venue.asked == urls
    done = {"done.json": b'{"windows": 2}'}
    assert _kept(raw / "cost" / _A) == {"1766358000.json.gz": bodies[0], "1771542000.json.gz": bodies[1]} | done
    assert _kept(raw / "cost" / _B) == {"1766358000.json.gz": bodies[2], "1771542000.json.gz": bodies[3]} | done
    assert told == {"contracts": 2, "windows": 4, "skipped": 0}
    assert slept == [0.25, 0.25, 0.25]


def test_a_resumed_cost_fetch_asks_what_is_missing(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    (raw / "cost" / _A).mkdir(parents=True)
    (raw / "cost" / _A / "done.json").write_text('{"windows": 2}')
    _save(raw / "cost" / _B, f"{_SINCE}.json.gz", _cost([_SINCE]))
    second = _cost([_CUT])
    venue = _Venue({_cost_url(_B, _CUT, _END): second})

    told = _fetch_costs([_A, _B], raw, venue)

    assert venue.asked == [_cost_url(_B, _CUT, _END)]
    assert told == {"contracts": 2, "windows": 1, "skipped": 1}
    assert _kept(raw / "cost" / _B) == {
        f"{_SINCE}.json.gz": _cost([_SINCE]),
        f"{_CUT}.json.gz": second,
        "done.json": b'{"windows": 2}',
    }
    assert _kept(raw / "cost" / _A) == {"done.json": b'{"windows": 2}'}


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        (_cost([_SINCE], more=True), rf"{_A}.*{_SINCE}.*says more.*keys errors, result; \d+ bytes"),
        (_WRONG, rf"{_A}.*{_SINCE}.*keys error, result; 33 bytes"),
        (b'{"result": {"timestamp": [], "data": {}}}', rf"{_A}.*{_SINCE}.*keys result; 41 bytes"),
    ],
)
def test_a_cost_answer_that_says_more_is_refused(tmp_path: Path, body: bytes, reason: str) -> None:
    raw = tmp_path / "raw"
    venue = _Venue({_cost_url(_A, _SINCE, _CUT): body, _cost_url(_A, _CUT, _END): _cost([_CUT])})

    with pytest.raises(DerivativesError, match=reason):
        _fetch_costs([_A], raw, venue)

    assert venue.asked == [_cost_url(_A, _SINCE, _CUT)]
    assert _kept(raw / "cost" / _A) == {}
