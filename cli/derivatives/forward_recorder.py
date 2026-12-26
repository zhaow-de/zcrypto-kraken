"""The forward recording's one writer (docs/specs/00185-perps-programme-design.md D5, the operating model): what Kraken's
futures services answer from 2026-04-01 on, kept tick by tick under the set `SET`, each tick a directory written once.

It has two parts, each with its own lock in the set's root, staged directory and chain of `index.json` files. The
hourly part keeps what cannot be asked again, the instrument list and each perpetual's order-book cost; the daily part
keeps what can: the spot pairs, the candle service's two market lists and, for each perpetual name, its candles,
recorded cost and funding. `health` reads the indexes alone."""

from __future__ import annotations

import fcntl
import hashlib
import http.client
import json
import math
import os
import time
import zlib
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path
from typing import NamedTuple

from cli.derivatives import kraken_candles
from cli.derivatives.errors import DerivativesError
from cli.derivatives.kraken_candles import BASE, Refused, shape
from cli.vintage.storage import create_exclusive, fsync_dir, gzip_bytes

SET = "kraken-futures-forward"
FIRST = datetime(2026, 4, 1, tzinfo=UTC)
SIZES = (1000, 5000, 10000)
PARTS = ("hourly", "daily")

_FUTURES = "https://futures.kraken.com/derivatives/api/v3"
_PAIRS = "https://api.kraken.com/0/public/AssetPairs"
_SERIES = ("candles-trade", "candles-mark", "cost", "funding")
_SPENT = "not asked: the tick's time was spent"
_WINDOW = {"hourly": 48, "daily": 7}


def _json(body: bytes) -> object:
    try:
        return json.loads(body)
    except ValueError:
        return None


def _text(body: bytes) -> str:
    # A byte that is no UTF-8 comes back through the same handler, so a body is kept whole in a line.
    return body.decode("utf-8", errors="surrogateescape")


def _day(moment: datetime) -> datetime:
    return moment.replace(hour=0, minute=0, second=0, microsecond=0)


def _hour(moment: datetime) -> datetime:
    return moment.replace(minute=0, second=0, microsecond=0)


def _side(levels: object, *, falling: bool) -> list[list[float]] | None:
    """A book's side sorted by price, best first, without its levels of size 0, which add nothing to a walk. None where a
    level is not a pair of a finite price above 0 and a finite size from 0 up, and where every level it has is of size 0."""
    if not isinstance(levels, list):
        return None
    sized = []
    for level in levels:
        if not isinstance(level, list) or len(level) != 2 or not all(type(number) in (int, float) for number in level):
            return None
        price, size = level
        if not (0 < price < math.inf and 0 <= size < math.inf):
            return None
        if size > 0:
            sized.append(level)
    if levels and not sized:
        return None
    return sorted(sized, key=lambda level: level[0], reverse=falling)


def _average(side: list[list[float]], usd: int) -> float | None:
    """The average price of walking `side` from its best level until price × size sums to `usd`."""
    left, size = float(usd), 0.0
    for price, amount in side:
        value = price * amount
        if value >= left:
            return usd / (size + left / price)
        left -= value
        size += amount
    return None


def _walked(side: list[list[float]], usd: int) -> list[list[float]]:
    """`side` up to the level at which price × size sums to `usd`, the whole of it where it does not."""
    total = 0.0
    for count, (price, amount) in enumerate(side, 1):
        total += price * amount
        if total >= usd:
            return side[:count]
    return side


def book_cost(body: bytes) -> dict | None:
    """An order-book answer as prices: the best bid and ask, the average price of buying and of selling each of `SIZES`
    USD, null where the side cannot fill it, and each side's levels, best first, up to the one that reaches the largest
    size. Each side is sorted here, whatever order it came in. None for a book that cannot be read: a body of another
    shape, a side `_side` gives None for, a best bid not below the best ask, an integer on the walk too large for a
    float."""
    answer = _json(body)
    book = answer.get("orderBook") if isinstance(answer, dict) else None
    if not isinstance(book, dict):
        return None
    asks = _side(book.get("asks"), falling=False)
    bids = _side(book.get("bids"), falling=True)
    if asks is None or bids is None:
        return None
    if asks and bids and bids[0][0] >= asks[0][0]:
        return None
    try:
        buy, sell = ({str(usd): _average(side, usd) for usd in SIZES} for side in (asks, bids))
        levels = {"ask": _walked(asks, SIZES[-1]), "bid": _walked(bids, SIZES[-1])}
    except OverflowError:
        return None
    return {
        "server_time": answer.get("serverTime"),
        "bid": bids[0][0] if bids else None,
        "ask": asks[0][0] if asks else None,
        "buy": buy,
        "sell": sell,
        "levels": levels,
    }


def counted(refused: Mapping[str, Mapping[str, Mapping]]) -> list[tuple[str, str]]:
    """The one reading of an index's `refused`: the `(what, name)` of every refused name the tick's own instruments
    list, in order and each once. A listed name's refusal is a fault; one off the list is the service's answer for a
    name it removed."""
    found: list[tuple[str, str]] = []
    for what, statuses in refused.items():
        for entry in statuses.values():
            for name in entry["listed"]:
                if (what, name) not in found:
                    found.append((what, name))
    return found


def _symbols(answer: object) -> list[str] | None:
    rows = answer.get("instruments") if isinstance(answer, dict) else None
    if not isinstance(rows, list) or not all(isinstance(row, dict) and isinstance(row.get("symbol"), str) for row in rows):
        return None
    return [row["symbol"] for row in rows]


def _pairs(answer: object) -> dict | None:
    if not isinstance(answer, dict) or answer.get("error") != [] or not isinstance(answer.get("result"), dict):
        return None
    return answer["result"]


def _names(answer: object) -> list[str] | None:
    return answer if isinstance(answer, list) and all(isinstance(name, str) for name in answer) else None


def _when(stamp: object) -> datetime | None:
    try:
        moment = datetime.fromisoformat(stamp)
    except TypeError, ValueError:
        return None
    return moment if moment.tzinfo is not None else None


def _rates(answer: object) -> list[tuple[datetime, dict]] | None:
    """A funding answer's rows, each with its stamp; None where a row has none that carries its offset."""
    rows = answer.get("rates") if isinstance(answer, dict) else None
    if not isinstance(rows, list):
        return None
    stamped = []
    for row in rows:
        moment = _when(row.get("timestamp")) if isinstance(row, dict) else None
        if moment is None:
            return None
        stamped.append((moment, row))
    return stamped


class _Lines:
    """A jsonl file's lines, gzipped as they come, so that a tick's candle text is never held whole."""

    def __init__(self) -> None:
        self._gzip = zlib.compressobj(9, zlib.DEFLATED, 31)
        self._parts: list[bytes] = []

    def add(self, line: dict) -> None:
        self._parts.append(self._gzip.compress(json.dumps(line).encode() + b"\n"))

    def gzipped(self) -> bytes:
        return b"".join(self._parts) + self._gzip.flush()


class _Tick:
    """A tick being assembled under `staged`: its requests counted and paced, its files written once, and what its
    requests did not bring."""

    def __init__(self, staged: Path, get: Callable[[str], bytes], pause: float, sleep: Callable[[float], object]) -> None:
        self.staged = staged
        self.answers = 0
        self.failed: list[dict] = []
        self.files: dict[str, dict] = {}
        self.listed: frozenset[str] = frozenset()
        self.since: dict[tuple[str, str], datetime] = {}
        self._get, self._pause, self._sleep = get, pause, sleep
        self._asked = False
        self._refusals: dict[tuple[str, int], set[str]] = {}

    def get(self, url: str) -> bytes:
        """One request, counted where the venue answered it, with a body or with a refusal."""
        self._asked = True
        try:
            body = self._get(url)
        except Refused:
            self.answers += 1
            raise
        self.answers += 1
        return body

    def gap(self) -> None:
        """The pause before a request that is not the tick's first. `kraken_candles.pages` paces the requests of one
        series after its first, and this is the pause before that first."""
        if self._asked:
            self._sleep(self._pause)

    def fail(self, what: str, name: str | None, reason: str) -> None:
        self.failed.append({"what": what, "name": name, "reason": reason})

    def lacks(self, what: str, name: str | None, lacking: str, body: bytes) -> None:
        self.fail(what, name, f"status 200 without {lacking}: {shape(body)}")

    def refuse(self, what: str, name: str, status: int) -> None:
        self._refusals.setdefault((what, status), set()).add(name)

    def fetch(self, what: str, name: str | None, url: str) -> bytes | Refused | None:
        """The answer of one request; the refusal of one that has a name, which is the service's answer for that name;
        or None where the request is named in `failed`."""
        self.gap()
        try:
            return self.get(url)
        except Refused as exc:
            if name is None:
                self.fail(what, None, str(exc))
                return None
            self.refuse(what, name, exc.status)
            return exc
        except DerivativesError as exc:
            self.fail(what, name, str(exc))
            return None
        except (OSError, http.client.HTTPException) as exc:
            self.fail(what, name, f"{type(exc).__name__}: {exc}")
            return None

    def write(self, name: str, data: bytes) -> None:
        create_exclusive(self.staged / name, data)
        self.files[name] = {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}

    def raw(self, what: str, url: str, read: Callable[[object], object], lacking: str) -> object:
        """A request that has no name: its answer kept as it came in `<what>.json.gz`, and what `read` takes from it,
        None where the request failed or the answer lacks its shape."""
        body = self.fetch(what, None, url)
        if body is None:
            return None
        self.write(f"{what}.json.gz", gzip_bytes(body))
        taken = read(_json(body))
        if taken is None:
            self.lacks(what, None, lacking, body)
        return taken

    def instruments(self) -> list[str]:
        """The instrument list's symbols, which are also the names a refusal is counted as listed by."""
        symbols = self.raw("instruments", f"{_FUTURES}/instruments", _symbols, "a list of instruments, each with a symbol")
        self.listed = frozenset(symbols or ())
        return symbols or []

    def refused(self) -> dict:
        """The index's `refused`: by `what` and status, how many names were refused and which of them are listed."""
        index: dict = {}
        for (what, status), names in sorted(self._refusals.items()):
            listed = [name for name in sorted(names) if name in self.listed]
            index.setdefault(what, {})[str(status)] = {"names": len(names), "listed": listed}
        return index


def _hourly(tick: _Tick, limit_s: float, clock: Callable[[], float], began: float) -> dict:
    names = sorted({symbol for symbol in tick.instruments() if symbol.startswith("PF_")})
    rows, refused = [], []
    for name in names:
        if clock() - began > limit_s:
            tick.fail("book", name, _SPENT)
            continue
        answer = tick.fetch("book", name, f"{_FUTURES}/orderbook?symbol={name}")
        if isinstance(answer, Refused):
            refused.append({"name": name, "status": answer.status, "body": _text(answer.body)})
        elif answer is not None:
            cost = book_cost(answer)
            if cost is None:
                tick.lacks("book", name, "an order book of priced levels, its best bid below its best ask", answer)
            else:
                rows.append({"contract": name, **cost})
    tick.write("book-costs.json.gz", gzip_bytes(json.dumps({"rows": rows, "refused": refused}).encode()))
    return {"since": None, "asked": len(names), "rows": len(rows), "behind": None}


def _candles(tick: _Tick, lines: _Lines, kind: str, name: str, start: datetime, end: datetime, pause: float, sleep) -> None:
    what = f"candles-{kind}"
    page = 0
    tick.gap()
    try:
        for body in kraken_candles.pages(tick.get, kind, name, start=start, end=end, pause=pause, sleep=sleep):
            page += 1
            lines.add({"name": name, "page": page, "body": _text(body)})
    except Refused as exc:
        tick.refuse(what, name, exc.status)
        lines.add({"name": name, "page": page + 1, "status": exc.status, "body": _text(exc.body)})
    except DerivativesError as exc:
        tick.fail(what, name, str(exc))


def _cost(tick: _Tick, lines: _Lines, name: str, start: datetime, now: datetime) -> None:
    for since, to in kraken_candles.cost_windows(start, now):
        window = {"name": name, "since": since, "to": to}
        answer = tick.fetch("cost", name, kraken_candles.cost_url(name, since, to))
        if isinstance(answer, Refused):
            lines.add({**window, "status": answer.status, "body": _text(answer.body)})
        elif answer is not None:
            lines.add({**window, "body": _text(answer)})
            parsed = _json(answer)
            result = parsed.get("result") if isinstance(parsed, dict) else None
            if not isinstance(result, dict) or not isinstance(result.get("timestamp"), list):
                tick.lacks("cost", name, "a result with a timestamp list", answer)
            elif result.get("more") is True:
                tick.fail("cost", name, f"the window from {since} to {to} says more, and a window is asked once: {shape(answer)}")


def _funding(tick: _Tick, lines: _Lines, name: str, start: datetime) -> None:
    answer = tick.fetch("funding", name, f"{_FUTURES}/historical-funding-rates?symbol={name}")
    if isinstance(answer, Refused):
        lines.add({"name": name, "status": answer.status, "body": _text(answer.body)})
    elif answer is not None:
        rates = _rates(_json(answer))
        if rates is None:
            tick.lacks("funding", name, "a list of rates, each with a timestamp that carries its offset", answer)
            return
        rows = [row for moment, row in rates if start == FIRST or moment >= start]
        lines.add({"name": name, "rows": rows, "answer_sha256": hashlib.sha256(answer).hexdigest(), "answer_bytes": len(answer)})


def _start(now: datetime, since: datetime | None, newest: _Seen | None) -> datetime:
    """Where the daily part asks from: `since` where it is given, `FIRST` for the first daily tick, and otherwise the
    earlier of three days before `now` and the day the newest daily tick started on, so that a gap of any length since
    that tick is asked again; never before `FIRST`."""
    if since is not None:
        return max(since, FIRST)
    if newest is None:
        return FIRST
    return max(FIRST, min(_day(now) - timedelta(days=3), _day(newest.started)))


def _daily(
    tick: _Tick, now: datetime, since: datetime | None, newest: _Seen | None, panel_names: Sequence[str], pause: float, sleep
) -> dict:
    start = _start(now, since, newest)
    earlier = newest.index["behind"] if newest is not None else {}
    symbols = tick.instruments()
    tick.raw("asset-pairs", _PAIRS, _pairs, "an empty error list and a result object")
    lists = [tick.raw(f"markets-{kind}", f"{BASE}/{kind}", _names, "a list of names") for kind in ("trade", "mark")]
    given = (panel_names, symbols, *(names or () for names in lists))
    # The candle stamped at the start of the hour before `now`'s is the last one closed.
    end = _hour(now) - timedelta(hours=1)
    lines = {what: _Lines() for what in _SERIES}
    for name in sorted({name for names in given for name in names if name.startswith("PF_")}):
        for what in _SERIES:
            left = earlier.get(what, {}).get(name)
            tick.since[what, name] = start if left is None else min(start, datetime.fromisoformat(left))
        for kind in ("trade", "mark"):
            _candles(tick, lines[f"candles-{kind}"], kind, name, tick.since[f"candles-{kind}", name], end, pause, sleep)
        _cost(tick, lines["cost"], name, tick.since["cost", name], now)
        _funding(tick, lines["funding"], name, tick.since["funding", name])
    for what in _SERIES:
        tick.write(f"{what}.jsonl.gz", lines[what].gzipped())
    # What the tick asked and holds no answer for, which the next daily tick asks from the start this one asked it
    # from. A request without a name has no start and is not in it.
    missed = [(entry["what"], entry["name"]) for entry in tick.failed] + counted(tick.refused())
    behind: dict = {}
    for what, name in sorted(key for key in set(missed) if key in tick.since):
        behind.setdefault(what, {})[name] = tick.since[what, name].isoformat()
    return {"since": start.isoformat(), "asked": None, "rows": None, "behind": behind}


class _Seen(NamedTuple):
    """A published tick, read from its `index.json` alone."""

    at: str
    sha256: str
    index: dict

    @property
    def started(self) -> datetime:
        return datetime.fromisoformat(self.index["started"])

    @property
    def since(self) -> datetime:
        return datetime.fromisoformat(self.index["since"])


def _seen(tick: Path) -> _Seen:
    raw = (tick / "index.json").read_bytes()
    return _Seen(f"{tick.parent.name}/{tick.name}", hashlib.sha256(raw).hexdigest(), json.loads(raw))


def _ticks(root: Path, part: str) -> list[Path]:
    """The published ticks of `part`, oldest first: a tick's path sorts by its day and time."""
    return sorted(root.glob(f"????-??-??/{part}-??????Z"))


def _tick(
    root: Path,
    staging: Path,
    part: str,
    now: datetime,
    since: datetime | None,
    panel_names: Sequence[str],
    get: Callable[[str], bytes],
    pause: float,
    sleep: Callable[[float], object],
    limit_s: float,
    clock: Callable[[], float],
    began: float,
) -> dict:
    """One tick of `part`, under the part's lock."""
    (root / ".producing").touch()
    left = sorted(path.name for path in staging.iterdir() if path.is_dir() and path.name.startswith(f"{part}-"))
    ticks = _ticks(root, part)
    day = now.strftime("%Y-%m-%d")
    if part == "daily" and since is None and any(tick.parent.name == day for tick in ticks):
        return {"part": part, "tick": None, "answers": 0, "failed": [], "refused": {}, "left": left}
    target = root / day / f"{part}-{now.strftime('%H%M%S')}Z"
    if target.exists():
        raise DerivativesError(f"{target} exists: a tick is written once, and this second's is published")
    newest = _seen(ticks[-1]) if ticks else None
    staged = staging / f"{part}-{now.strftime('%Y%m%dT%H%M%SZ')}"
    try:
        staged.mkdir()
    except FileExistsError as exc:
        raise DerivativesError(f"{staged} exists: a tick is assembled in a directory its run makes") from exc
    tick = _Tick(staged, get, pause, sleep)
    if part == "hourly":
        own = _hourly(tick, limit_s, clock, began)
    else:
        own = _daily(tick, now, since, newest, panel_names, pause, sleep)
    refused = tick.refused()
    index = {
        "set": SET,
        "part": part,
        "started": now.isoformat(),
        "finished": (now + timedelta(seconds=clock() - began)).isoformat(),
        "since": own["since"],
        "prev": newest.sha256 if newest is not None else None,
        "files": tick.files,
        "answers": tick.answers,
        "asked": own["asked"],
        "rows": own["rows"],
        "failed": tick.failed,
        "refused": refused,
        "behind": own["behind"],
    }
    create_exclusive(staged / "index.json", json.dumps(index, indent=1).encode() + b"\n")
    fsync_dir(staged)
    target.parent.mkdir(exist_ok=True)
    os.rename(staged, target)
    fsync_dir(target.parent)
    return {"part": part, "tick": target, "answers": tick.answers, "failed": tick.failed, "refused": refused, "left": left}


def record(
    data_root: Path,
    staging: Path,
    *,
    part: str,
    now: datetime,
    since: datetime | None = None,
    panel_names: Sequence[str] = (),
    get: Callable[[str], bytes],
    pause: float = 0.3,
    sleep=time.sleep,
    limit_s: float = 2400.0,
    clock: Callable[[], float] = time.monotonic,
) -> dict:
    """Record one tick of `part` at `now`, a UTC time, and publish it by one rename to
    `data_root/SET/<day>/<part>-<HHMMSS>Z/`, its files read-only and its `index.json` written last, naming the sha256
    of the part's tick before it. `staging` is where the tick is assembled, on the set's device; a directory a killed
    run left there is named in `left` and never removed. The part's lock is `.<part>.lock` in the set's root, so a data
    root has one writer of a part whatever `staging` a run is given, and the two parts never exclude each other.

    Past `limit_s` seconds by `clock` the hourly part asks no further book, so that the tick is published with the rows
    it has. The daily part takes a UTC day once: without `since`, on a day that holds a daily tick, it asks nothing and
    returns `tick` None.

    A request that fails is named in the index's `failed` and the tick goes on; a refusal of a request that has a name
    is kept where the answer would be and counted in `refused`, which `counted` reads. The return is the tick's
    directory, its count of answers, its `failed` and `refused`, and `left`."""
    began = clock()
    if part not in PARTS:
        raise DerivativesError(f"the recorder has no part {part!r}: its parts are {', '.join(PARTS)}")
    root = data_root / SET
    staging.mkdir(parents=True, exist_ok=True)
    root.mkdir(parents=True, exist_ok=True)
    if os.stat(staging).st_dev != os.stat(root).st_dev:
        raise DerivativesError(f"{staging} and {root} are on different devices, and a tick is published by one rename")
    held = root / f".{part}.lock"
    lock = os.open(held, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise DerivativesError(f"the lock {held} is held: another run of the {part} part is recording") from exc
        return _tick(root, staging, part, now, since, panel_names, get, pause, sleep, limit_s, clock, began)
    finally:
        os.close(lock)


def _runs(window: Sequence[_Seen], named: Callable[[_Seen], Iterable[tuple]]) -> list[tuple[tuple, list[_Seen]]]:
    """Each key the ticks of `window` name, with every unbroken run of ticks that name it."""
    held = [list(named(tick)) for tick in window]
    runs = []
    for key in dict.fromkeys(key for names in held for key in names):
        run: list[_Seen] = []
        for tick, names in zip(window, held, strict=True):
            if key in names:
                run.append(tick)
                continue
            if run:
                runs.append((key, run))
            run = []
        if run:
            runs.append((key, run))
    return runs


def _failed(tick: _Seen) -> list[tuple]:
    return [(entry["what"], entry["name"]) for entry in tick.index["failed"]]


def _refused(tick: _Seen) -> list[tuple]:
    return counted(tick.index["refused"])


def health(data_root: Path, now: datetime) -> list[str]:
    """The recording's faults at `now`, one line each and none when it is healthy, read from the `index.json` of the
    ticks in each part's `_WINDOW` and from no other file."""
    root = data_root / SET
    windows = {part: [_seen(tick) for tick in _ticks(root, part)[-_WINDOW[part] :]] for part in PARTS}
    hourly, daily = windows["hourly"], windows["daily"]
    read = f"{now:%Y-%m-%dT%H:%M:%SZ}"
    lines = []
    if not hourly or now - hourly[-1].started > timedelta(hours=2):
        lines.append(f"no hourly tick started in the 2 hours before {read}: the newest is {hourly[-1].at if hourly else 'none'}")
    # Ticks start an hour apart and one missed leaves two hours, which a bound of two hours would read by the seconds a
    # tick starts late.
    for before, after in pairwise(hourly):
        if after.started - before.started > timedelta(minutes=90):
            lines.append(f"the hourly ticks {before.at} and {after.at} started more than 90 minutes apart")
    for window in windows.values():
        for before, after in pairwise(window):
            if after.index["prev"] != before.sha256:
                lines.append(f"{after.at} holds a prev that is not the sha256 of the index of {before.at}, the tick before it")
    if not daily or now - daily[-1].started > timedelta(hours=28):
        lines.append(f"no daily tick started in the 28 hours before {read}: the newest is {daily[-1].at if daily else 'none'}")
    for before, after in pairwise(daily):
        if (after.started.date() - before.started.date()).days > 1:
            lines.append(f"the daily ticks {before.at} and {after.at} started on UTC days more than one apart")
    for part, window in windows.items():
        for (what, name), run in _runs(window, _failed):
            if len(run) >= 3:
                subject = what if name is None else f"the {what} of {name}"
                lines.append(f"{len(run)} {part} ticks in a row, {run[0].at} to {run[-1].at}, name {subject} in failed")
    for tick in hourly:
        if tick.index["asked"] == 0 or tick.index["rows"] < tick.index["asked"] / 2:
            lines.append(f"{tick.at} wrote {tick.index['rows']} book rows for the {tick.index['asked']} names it had to ask")
    for at, (before, after) in enumerate(pairwise(daily), 1):
        day = before.started.date()
        if after.since.date() > day and not any(later.since.date() <= day for later in daily[at + 1 :]):
            lines.append(
                f"{after.at} is asked from {after.index['since']}, later than the UTC day {before.at} started on, "
                "and no later daily tick is asked from that day or before"
            )
    for tick in hourly:
        for what, count in Counter(what for what, _ in _refused(tick)).items():
            if count > 5:
                lines.append(f"{tick.at} was refused the {what} of {count} listed names")
    for part, window in windows.items():
        for (what, name), run in _runs(window, _refused):
            if len(run) >= 3:
                lines.append(
                    f"{len(run)} {part} ticks in a row, {run[0].at} to {run[-1].at}, were refused the {what} of {name}, a listed name"
                )
    return lines
