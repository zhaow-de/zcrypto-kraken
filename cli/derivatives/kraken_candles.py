"""The hourly set's two fetches from Kraken's futures chart service (docs/specs/00185-perps-programme-design.md D5): the
hourly trade and mark candles of a contract, page by page, and its recorded cost in windows of 60 days, each answer kept
as it came under a raw directory a later call resumes."""

from __future__ import annotations

import gzip
import http.client
import json
import time
import urllib.error
import urllib.request
import zlib
from collections.abc import Callable, Iterator, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path

from cli.derivatives.errors import DerivativesError
from cli.vintage.storage import create_exclusive, gzip_bytes

BASE = "https://futures.kraken.com/api/charts/v1"
FIRST, END = datetime(2022, 1, 1, tzinfo=UTC), datetime(2026, 3, 31, 23, tzinfo=UTC)
TICKS = ("trade", "mark")

_WINDOW = timedelta(days=60)


class Refused(DerivativesError):
    """The service's own refusal of a request: an HTTP 4xx other than 408 and 429."""

    def __init__(self, url: str, status: int, body: bytes) -> None:
        super().__init__(f"HTTP {status} from {url}: {shape(body)}")
        self.status = status
        self.body = body


def _object(body: bytes) -> dict | None:
    try:
        answer = json.loads(body)
    except ValueError:
        return None
    return answer if isinstance(answer, dict) else None


def shape(body: bytes) -> str:
    """What a body is, for a message: its keys where it is a JSON object, and its length."""
    answer = _object(body)
    if answer is None:
        return f"no JSON object; {len(body)} bytes"
    return f"keys {', '.join(sorted(answer))}; {len(body)} bytes"


def getter(
    *, opener=urllib.request.urlopen, waits: Sequence[float] = (5.0, 20.0, 60.0), sleep=time.sleep
) -> Callable[[str], bytes]:
    """A function from a URL to its answer's bytes. A refusal raises `Refused` at once; any other failure is tried again
    after the next of `waits`, and the one after the last raises. The venue's rate limit was not measured: `waits`, and
    the fetches' `pause`, are what stands in for it."""

    def get(url: str) -> bytes:
        request = urllib.request.Request(url, headers={"User-Agent": "research-client"})
        left = iter(waits)
        while True:
            try:
                with opener(request, timeout=30) as response:
                    return response.read()
            except urllib.error.HTTPError as exc:
                with exc:
                    if 400 <= exc.code < 500 and exc.code not in (408, 429):
                        raise Refused(url, exc.code, exc.read()) from exc
                failure: Exception = exc
            except (OSError, http.client.HTTPException) as exc:
                failure = exc
            wait = next(left, None)
            if wait is None:
                raise DerivativesError(
                    f"{url}: no answer in {len(waits) + 1} tries, the last {type(failure).__name__}: {failure}"
                ) from failure
            sleep(wait)

    return get


def _paced(get: Callable[[str], bytes], pause: float, sleep: Callable[[float], object]) -> Callable[[str], bytes]:
    """`get`, sleeping `pause` before every request but its first."""
    asked = False

    def paced(url: str) -> bytes:
        nonlocal asked
        if asked:
            sleep(pause)
        asked = True
        return get(url)

    return paced


def _after(body: bytes, cursor: int, series: str) -> tuple[int | None, bool]:
    """Where the page `body`, asked from `cursor`, leaves its series: the next cursor, or None where the series ends with
    this page, and whether the page says `more_candles` false."""
    answer = _object(body)
    candles = answer.get("candles") if answer is not None else None
    if not isinstance(candles, list):
        raise DerivativesError(f"{series} from {cursor}: no candle answer: {shape(body)}")
    more = answer.get("more_candles")
    if more is False or not candles:
        return None, more is False
    stamp = candles[-1].get("time") if isinstance(candles[-1], dict) else None
    if not isinstance(stamp, int):
        raise DerivativesError(f"{series} from {cursor}: no candle answer, its last candle without a time: {shape(body)}")
    last = stamp // 1000
    # The candle stamped at `to` is served, so a healthy page can hold one candle, stamped at its cursor.
    if last < cursor:
        raise DerivativesError(
            f"{series} from {cursor}: no later candle, the last stamped {last}, in an answer that says more: {shape(body)}"
        )
    return last + 3600, False


def _pages(get: Callable[[str], bytes], tick: str, contract: str, cursor: int | None, to: int) -> Iterator[tuple[int, bytes, bool]]:
    """Each answer of the series from `cursor` on, with the `from` it was asked with and whether it says `more_candles`
    false. An answer `_after` refuses is not yielded."""
    while cursor is not None:
        asked = cursor
        body = get(f"{BASE}/{tick}/{contract}/1h?from={asked}&to={to}")
        cursor, last = _after(body, asked, f"the {tick} candles of {contract}")
        yield asked, body, last


def pages(
    get: Callable[[str], bytes], tick: str, contract: str, *, start: datetime, end: datetime, pause: float = 0.3, sleep=time.sleep
) -> Iterator[bytes]:
    """The answers of `contract`'s hourly `tick` candles from `start` to `end`, until one says `more_candles` false or
    holds no candle. It takes any `end`: `fetch_candles` is what bounds the hourly set."""
    paced = _paced(get, pause, sleep)
    for _, body, _ in _pages(paced, tick, contract, int(start.timestamp()), int(end.timestamp())):
        yield body


def _saved(path: Path) -> bytes:
    try:
        return gzip.decompress(path.read_bytes())
    except (OSError, EOFError, zlib.error) as exc:
        raise DerivativesError(f"{path} cannot be read as a saved answer: {exc}") from exc


def _fetch_series(get: Callable[[str], bytes], tick: str, contract: str, folder: Path, to: int) -> int:
    """Page one series into `folder` from where its saved pages leave it, and mark it done after a page that says
    `more_candles` false; the pages written."""
    if (folder / "done.json").exists():
        return 0
    folder.mkdir(parents=True, exist_ok=True)
    page, cursor, last = 0, int(FIRST.timestamp()), False
    saved = sorted(folder.glob("*.json.gz"))
    if saved:
        number, _, since = saved[-1].name.removesuffix(".json.gz").partition("-")
        page = int(number)
        cursor, last = _after(_saved(saved[-1]), int(since), f"the {tick} candles of {contract}")
    written = 0
    for asked, body, last in _pages(get, tick, contract, cursor, to):
        page += 1
        create_exclusive(folder / f"{page:04d}-{asked}.json.gz", gzip_bytes(body))
        written += 1
    if last:
        create_exclusive(folder / "done.json", json.dumps({"pages": page}).encode())
    return written


def fetch_candles(
    contracts: Sequence[str], raw: Path, *, end: datetime = END, get: Callable[[str], bytes], pause: float = 0.3, sleep=time.sleep
) -> dict:
    """Fetch each contract's trade and mark candles from `FIRST` to `end` into `raw/<tick>/<contract>/`, a page a file
    and `done.json` once the series is whole; a series with `done.json` is asked nothing, and one without is asked from
    its last saved candle. The counts of the call."""
    if end > END:
        raise DerivativesError(f"the hourly set ends at {END.isoformat()}, and the candles were asked to {end.isoformat()}")
    raw.mkdir(parents=True, exist_ok=True)
    skipped = sum(all((raw / tick / contract / "done.json").exists() for tick in TICKS) for contract in contracts)
    paced = _paced(get, pause, sleep)
    written = 0
    for contract in contracts:
        for tick in TICKS:
            written += _fetch_series(paced, tick, contract, raw / tick / contract, int(end.timestamp()))
    return {"contracts": len(contracts), "pages": written, "skipped": skipped}


def cost_windows(start: datetime, end: datetime) -> list[tuple[int, int]]:
    """The recorded cost's windows from `start` to `end`, `(since, to)` in epoch seconds: 60 days each, the last cut at
    `end`. The fetch and the freeze both read them here."""
    windows = []
    since = start
    while since < end:
        windows.append((int(since.timestamp()), int(min(since + _WINDOW, end).timestamp())))
        since += _WINDOW
    return windows


def cost_url(contract: str, since: int, to: int) -> str:
    return f"{BASE}/analytics/{contract}/slippage?since={since}&to={to}&interval=3600"


def _whole_cost(body: bytes, window: str) -> None:
    """Refuse a recorded-cost answer the fetch does not keep: one of another shape, or one that says `more`, which is
    never paged around — a window is one request."""
    answer = _object(body)
    result = answer.get("result") if answer is not None else None
    if (
        not isinstance(result, dict)
        or not isinstance(result.get("timestamp"), list)
        or not isinstance(result.get("data"), dict)
        or not isinstance(result.get("more"), bool)
    ):
        raise DerivativesError(f"{window}: no recorded-cost answer: {shape(body)}")
    if result["more"]:
        raise DerivativesError(f"{window}: the answer says more, and a window is asked once: {shape(body)}")


def fetch_costs(
    contracts: Sequence[str],
    raw: Path,
    *,
    start: datetime,
    end: datetime = END,
    get: Callable[[str], bytes],
    pause: float = 0.3,
    sleep=time.sleep,
) -> dict:
    """Fetch each contract's recorded cost over `cost_windows(start, end)` into `raw/cost/<contract>/`, a window a file
    named by its `since` and `done.json` once every window's file stands; a window whose file stands is not asked again.
    An answer with no stamp is kept. The counts of the call."""
    if end > END:
        raise DerivativesError(f"the hourly set ends at {END.isoformat()}, and the cost was asked to {end.isoformat()}")
    raw.mkdir(parents=True, exist_ok=True)
    skipped = sum((raw / "cost" / contract / "done.json").exists() for contract in contracts)
    windows = cost_windows(start, end)
    paced = _paced(get, pause, sleep)
    written = 0
    for contract in contracts:
        folder = raw / "cost" / contract
        if (folder / "done.json").exists():
            continue
        folder.mkdir(parents=True, exist_ok=True)
        for since, to in windows:
            path = folder / f"{since}.json.gz"
            if path.exists():
                continue
            body = paced(cost_url(contract, since, to))
            _whole_cost(body, f"the recorded cost of {contract} from {since}")
            create_exclusive(path, gzip_bytes(body))
            written += 1
        create_exclusive(folder / "done.json", json.dumps({"windows": len(windows)}).encode())
    return {"contracts": len(contracts), "windows": written, "skipped": skipped}
