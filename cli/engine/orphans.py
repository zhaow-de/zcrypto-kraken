"""The currency codes a stored record names that the store holds no key for and this wheel does not know, registered
before the node is built (spec 00176).

The library writes an instrument's or an account's currencies without waiting on the write, and the record itself
after them, so a write lost to a cut of the cache link can leave a record whose currency key was never stored; on
`2.0.0rc11.dev20261201` one such record fails the whole load at `node.run()`, at every start after it. A code registered
here as the Kraken adapter mints one it does not know lets the load decode the record, and the start's own write of a
record naming the code stores the key again: the listing's re-publish for a pair Kraken still lists, the account's for a
coin Kraken still reports. A code no such write names, a pair Kraken no longer lists, is registered at every start until
the store is cleared: the scan comes out only once the library writes a record's currencies, an instrument's and an
account's, in the record's own write and `infra/scripts/cache-prefix-clear.py orphans` reads none in the production
store.
"""

from __future__ import annotations

import json
import socket
import time
from dataclasses import dataclass, field

from nautilus_trader.model import Currency, CurrencyType

from cli.config import EngineConfig
from cli.engine.node import _TRADER_ID, _redis_cache_config
from cli.logging import get_logger

logger = get_logger("engine.orphans")

PREFIX = f"trader-{_TRADER_ID}:"
CURRENCIES = f"{PREFIX}currencies:"
INSTRUMENTS = f"{PREFIX}instruments:"
ACCOUNTS = f"{PREFIX}accounts:"
# The instrument variants the Kraken spot listing stores and each one's currency fields: the closed set a record is
# read against.
INSTRUMENT_CURRENCY_FIELDS = {
    "CurrencyPair": ("base_currency", "quote_currency"),
    "TokenizedAsset": ("base_currency", "quote_currency"),
}
# `Currency::get_or_create_crypto`'s mint, which the Kraken adapter's parse calls for a code it does not know.
PRECISION = 8
_MGET_BATCH = 500
# How many keys a line names before it only counts the rest.
_SHOWN = 5
# The error replies of a node still loading its data, cut from its primary or running a script: the cache not yet
# readable, retried as a refused connection is. Any other reply is the store's own answer, and is not retried.
_TRANSIENT = ("LOADING", "MASTERDOWN", "BUSY")


class _ErrorReply(Exception):
    """The server's error answer to one command, its first word."""


class _Unanswered(Exception):
    """No attempt inside the backing's own budget read the store."""


@dataclass
class _Scan:
    orphans: dict[str, set[str]] = field(default_factory=dict)
    instruments: int = 0
    accounts: int = 0
    unread: list[str] = field(default_factory=list)


def instrument_codes(record: str) -> set[str]:
    [(variant, body)] = json.loads(record).items()
    fields = INSTRUMENT_CURRENCY_FIELDS.get(variant)
    if fields is None:
        raise ValueError(f"no row for the variant {variant}")
    return {body[name] for name in fields}


def account_codes(row: str) -> set[str]:
    state = json.loads(row)
    codes = {balance["currency"] for balance in state["balances"]} | {margin["currency"] for margin in state["margins"]}
    if state["base_currency"] is not None:
        codes.add(state["base_currency"])
    return codes


def _encode(*words: str) -> bytes:
    return b"*%d\r\n" % len(words) + b"".join(b"$%d\r\n%s\r\n" % (len(w.encode()), w.encode()) for w in words)


def _decode(reader):
    line = reader.readline()
    if not line.endswith(b"\r\n"):
        raise ConnectionError("the cache closed the connection mid-reply")
    kind, body = line[:1], line[1:-2]
    if kind == b"+":
        return body.decode()
    if kind == b"-":
        raise _ErrorReply(body.decode("ascii", "replace").split(" ")[0])
    if kind == b":":
        return int(body)
    if kind == b"$":
        n = int(body)
        return None if n < 0 else reader.read(n + 2)[:-2]
    if kind == b"*":
        n = int(body)
        return None if n < 0 else [_decode(reader) for _ in range(n)]
    raise ConnectionError("the cache answered in a shape this does not read")


class _Store:
    """One authenticated connection, each connect and each reply bounded as the backing bounds its own."""

    def __init__(self, database):
        self._sock = socket.create_connection((database.host, database.port), timeout=database.connection_timeout)
        self._sock.settimeout(database.response_timeout)
        self._reader = self._sock.makefile("rb")
        try:
            self("AUTH", database.username, database.password)
        except BaseException:
            self.close()
            raise

    def __call__(self, *words: str):
        self._sock.sendall(_encode(*words))
        return _decode(self._reader)

    def keys(self, pattern: str) -> set[str]:
        # A set: `SCAN` can return a key twice while the table rehashes.
        cursor, keys = "0", set()
        while True:
            cursor, batch = self("SCAN", cursor, "MATCH", pattern, "COUNT", "1000")
            cursor = cursor.decode()
            keys.update(key.decode() for key in batch)
            if cursor == "0":
                return keys

    def close(self) -> None:
        self._reader.close()
        self._sock.close()


def _scan(store: _Store) -> _Scan:
    keys = store.keys(f"{PREFIX}*")
    held = {key.removeprefix(CURRENCIES) for key in keys if key.startswith(CURRENCIES)}
    instruments = sorted(key for key in keys if key.startswith(INSTRUMENTS))
    accounts = sorted(key for key in keys if key.startswith(ACCOUNTS))
    scan = _Scan(instruments=len(instruments), accounts=len(accounts))

    def take(key: str, read, value: bytes) -> None:
        # Each value is decoded and read here, so one the scan cannot read is one record named, not the scan stopped.
        try:
            codes = read(value.decode())
            if not all(isinstance(code, str) for code in codes):
                raise ValueError(f"a currency field that is not a string: {sorted(codes, key=repr)}")
        except Exception as exc:
            scan.unread.append(f"{key} ({type(exc).__name__}: {exc})")
            return
        for code in codes - held:
            scan.orphans.setdefault(code, set()).add(key)

    for start in range(0, len(instruments), _MGET_BATCH):
        batch = instruments[start : start + _MGET_BATCH]
        for key, value in zip(batch, store("MGET", *batch), strict=True):
            if value is not None:
                take(key, instrument_codes, value)
    for key in accounts:
        try:
            rows = store("LRANGE", key, "0", "-1")
        except _ErrorReply as exc:
            if str(exc) in _TRANSIENT:
                raise
            scan.unread.append(f"{key} (the cache answered {exc})")
            continue
        for row in rows:
            take(key, account_codes, row)
    return scan


def _read_store(database) -> _Scan:
    """The backing's own budget: one attempt and `number_of_retries` more, `factor` ms times `exponent_base` to the
    retry's power apart, bounded by `max_delay` s. A refused, timed-out or cut connection and a transient reply are
    retried; any other reply is raised."""
    last: Exception | None = None
    for attempt in range(database.number_of_retries + 1):
        if attempt:
            time.sleep(min(database.factor * database.exponent_base ** (attempt - 1) / 1000, database.max_delay))
        store = None
        try:
            store = _Store(database)
            return _scan(store)
        except OSError as exc:
            last = exc
        except _ErrorReply as exc:
            if str(exc) not in _TRANSIENT:
                raise
            last = exc
        finally:
            if store is not None:
                store.close()
    raise _Unanswered(f"{database.number_of_retries + 1} attempt(s), the last {type(last).__name__}: {last}")


def _known(code: str) -> bool:
    try:
        Currency.from_str(code, strict=True)
    except ValueError:
        return False
    return True


def _named(keys) -> str:
    keys = sorted(keys)
    more = f" and {len(keys) - _SHOWN} more" if len(keys) > _SHOWN else ""
    return ", ".join(keys[:_SHOWN]) + more


def register_orphan_currencies(config: EngineConfig) -> list[str]:
    """Run before `build_shadow_node`, never inside it, which reaches no network. A missing password refuses as the
    build would; past that it fails open: whatever stops the scan is logged and the start goes on as it would without
    it, and a code registered before the stop stays registered."""
    if not config.cache.enabled:
        return []
    database = _redis_cache_config(config)
    started = time.monotonic()
    registered: list[str] = []
    try:
        scan = _read_store(database)
        if scan.unread:
            logger.error(
                "orphan currency scan: %d stored record(s) not read, their codes not registered -- a start their load "
                "fails names the key: %s",
                len(scan.unread),
                _named(scan.unread),
            )
        for code in sorted(scan.orphans):
            # One code the registry refuses is named, and every other code is still registered.
            try:
                if _known(code):
                    continue
                Currency.register(Currency(code, PRECISION, 0, code, CurrencyType.CRYPTO))
            except Exception as exc:
                logger.error(
                    "orphan currency %r not registered, %s: %s -- a start whose load fails on it names the key: %s",
                    code,
                    type(exc).__name__,
                    exc,
                    _named(scan.orphans[code]),
                )
                continue
            registered.append(code)
            logger.warning(
                "orphan currency %s registered at precision %d: the store holds no key for it and %d stored record(s) name it, %s",
                code,
                PRECISION,
                len(scan.orphans[code]),
                _named(scan.orphans[code]),
            )
        logger.info(
            "orphan currency scan: %d instrument(s) and %d account(s) read, %d code(s) registered in %.1f s",
            scan.instruments,
            scan.accounts,
            len(registered),
            time.monotonic() - started,
        )
    except _Unanswered as exc:
        logger.warning("orphan currency scan: the cache was not read in %s -- the start goes on unscanned", exc)
    except Exception as exc:
        logger.error("orphan currency scan failed, %s: %s -- the start goes on unscanned", type(exc).__name__, exc)
    return registered
