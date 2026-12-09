"""`cli/engine/orphans.py` against a real `valkey-server` this file starts, the `engine` user carrying the fleet's ACL
line less every write, and the library's own currency registry: each code a case registers is one no other test names,
since a registration outlives the case in its process."""

from __future__ import annotations

import json
import logging
import time

import pytest
from nautilus_trader.model import Currency

from cli.config import CacheSettings, EngineConfig
from cli.engine import node, orphans
from cli.engine.errors import EngineError
from tests.test_cache_restart import (
    ADMIN_PASSWORD,
    ADMIN_USER,
    ENGINE_PASSWORD,
    ENGINE_USER,
    _engine_acl_rules,
    _free_port,
    _resp,
    _Valkey,
)

P = orphans.PREFIX


def _instrument(variant: str, base: str, quote: str) -> str:
    return json.dumps({variant: {"id": f"{base}/{quote}.KRAKEN", "base_currency": base, "quote_currency": quote}})


def _account(*balances: str, margins: tuple[str, ...] = (), base: str | None = None) -> str:
    return json.dumps(
        {
            "account_id": "KRAKEN-001",
            "account_type": "MARGIN",
            "base_currency": base,
            "balances": [{"currency": c, "total": f"1.00 {c}", "locked": f"0.00 {c}", "free": f"1.00 {c}"} for c in balances],
            "margins": [
                {"initial": f"1.00 {c}", "maintenance": f"1.00 {c}", "currency": c, "instrument_id": None} for c in margins
            ],
        }
    )


def _mint(code: str) -> str:
    return f"Currency(code='{code}', precision=8, iso4217=0, name='{code}', currency_type=CRYPTO)"


def _unknown(*codes: str) -> None:
    for code in codes:
        with pytest.raises(ValueError, match=f"Unknown currency: {code}"):
            Currency.from_str(code, strict=True)


def _read_only(root) -> _Valkey:
    """A server whose `engine` user carries the fleet's line less every write: a write the reader sent is refused, not
    stored, and the refusal lands in an arm each case asserts -- the closed world of "the scan writes nothing"."""
    server = _Valkey(root)
    line = f"user {ENGINE_USER} on >{ENGINE_PASSWORD} {_engine_acl_rules()}\n"
    acl = server.acl.read_text()
    assert acl.count(line) == 1, acl
    server.acl.write_text(acl.replace(line, f"{line[:-1]} -@write\n"))
    return server


def _undecodable(port: int, key: str) -> None:
    """A value that is not UTF-8, which `_resp` cannot send: a script stores the byte 0xff."""
    _resp(port, ADMIN_USER, ADMIN_PASSWORD, "EVAL", "return redis.call('SET', KEYS[1], string.char(255))", "1", key)


@pytest.fixture
def valkey(tmp_path):
    server = _read_only(tmp_path / "valkey")
    server.start()
    try:
        yield server
    finally:
        server.stop()


def _plant(port: int, strings: dict[str, str], lists: dict[str, list[str]] | None = None) -> None:
    for key, value in strings.items():
        _resp(port, ADMIN_USER, ADMIN_PASSWORD, "SET", key, value)
    for key, rows in (lists or {}).items():
        _resp(port, ADMIN_USER, ADMIN_PASSWORD, "RPUSH", key, *rows)


def _config(monkeypatch, port: int, *, enabled: bool = True) -> EngineConfig:
    monkeypatch.setenv(node._CACHE_PASSWORD_VAR, ENGINE_PASSWORD)
    return EngineConfig(cache=CacheSettings(enabled=enabled, host="127.0.0.1", port=port, username=ENGINE_USER))


def _lines(caplog, level: int) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == "zcrypto.engine.orphans" and r.levelno == level]


def test_a_code_a_stored_record_names_with_no_key_and_no_registry_entry_is_registered_at_the_adapters_mint(
    valkey, monkeypatch, caplog
):
    _unknown("ZQOA", "ZQOTx", "ZQOK", "ZQOY", "ZQOM", "ZQOE")
    _plant(
        valkey.port,
        {
            f"{P}instruments:ZQOA/EUR.KRAKEN": _instrument("CurrencyPair", "ZQOA", "EUR"),
            f"{P}instruments:ZQOTx/USD.KRAKEN": _instrument("TokenizedAsset", "ZQOTx", "USD"),
            # A code with its key is the load's own, and one the wheel registers at import decodes without a key.
            f"{P}instruments:ZQOK/EUR.KRAKEN": _instrument("CurrencyPair", "ZQOK", "EUR"),
            f"{P}currencies:ZQOK": '{"code":"ZQOK","precision":8,"iso4217":0,"name":"ZQOK","currency_type":"CRYPTO"}',
            f"{P}instruments:BTC/EUR.KRAKEN": _instrument("CurrencyPair", "BTC", "EUR"),
        },
        # The older row names a code in each of its three fields and the newest only EUR: a read of the newest row
        # alone, or of fewer fields, misses one.
        {f"{P}accounts:KRAKEN-001": [_account("ZQOY", "EUR", margins=("ZQOM",), base="ZQOE"), _account("EUR")]},
    )
    with caplog.at_level(logging.INFO, logger="zcrypto.engine.orphans"):
        registered = orphans.register_orphan_currencies(_config(monkeypatch, valkey.port))

    assert registered == ["ZQOA", "ZQOE", "ZQOM", "ZQOTx", "ZQOY"]
    assert [repr(Currency.from_str(code, strict=True)) for code in registered] == [_mint(code) for code in registered]
    _unknown("ZQOK")
    assert _lines(caplog, logging.WARNING) == [
        "orphan currency ZQOA registered at precision 8: the store holds no key for it and 1 stored record(s) name it, "
        f"{P}instruments:ZQOA/EUR.KRAKEN",
        f"orphan currency ZQOE registered at precision 8: the store holds no key for it and 1 stored record(s) name it, {P}accounts:KRAKEN-001",
        f"orphan currency ZQOM registered at precision 8: the store holds no key for it and 1 stored record(s) name it, {P}accounts:KRAKEN-001",
        "orphan currency ZQOTx registered at precision 8: the store holds no key for it and 1 stored record(s) name it, "
        f"{P}instruments:ZQOTx/USD.KRAKEN",
        f"orphan currency ZQOY registered at precision 8: the store holds no key for it and 1 stored record(s) name it, {P}accounts:KRAKEN-001",
    ]
    [summary] = _lines(caplog, logging.INFO)
    assert summary.startswith("orphan currency scan: 4 instrument(s) and 1 account(s) read, 5 code(s) registered in ")
    assert _lines(caplog, logging.ERROR) == []


def test_a_store_past_one_scan_page_and_one_mget_batch_is_read_whole(valkey, monkeypatch, caplog):
    _unknown("ZQOS")
    # 1994 instruments of known codes sort ahead of the six naming ZQOS: a read that drops the last batch, or a key at a
    # batch's end, misses one of the six; one that drops a later SCAN page reads fewer than 2000.
    _resp(
        valkey.port,
        ADMIN_USER,
        ADMIN_PASSWORD,
        "EVAL",
        "for i = 1, 1994 do redis.call('SET', ARGV[1] .. string.format('%04d', i), ARGV[2]) end",
        "0",
        f"{P}instruments:F",
        _instrument("CurrencyPair", "BTC", "EUR"),
    )
    named = [f"{P}instruments:ZQOS-{n}" for n in range(1, 7)]
    _plant(valkey.port, dict.fromkeys(named, _instrument("CurrencyPair", "ZQOS", "EUR")))
    with caplog.at_level(logging.INFO, logger="zcrypto.engine.orphans"):
        registered = orphans.register_orphan_currencies(_config(monkeypatch, valkey.port))

    assert (registered, repr(Currency.from_str("ZQOS", strict=True))) == (["ZQOS"], _mint("ZQOS"))
    assert _lines(caplog, logging.WARNING) == [
        "orphan currency ZQOS registered at precision 8: the store holds no key for it and 6 stored record(s) name it, "
        f"{', '.join(named[:5])} and 1 more"
    ]
    [summary] = _lines(caplog, logging.INFO)
    assert summary.startswith("orphan currency scan: 2000 instrument(s) and 0 account(s) read, 1 code(s) registered in ")


def test_a_record_the_scan_cannot_read_is_named_at_error_and_every_other_record_is_read(valkey, monkeypatch, caplog):
    _unknown("ZQOR", "ZQOP")
    _plant(
        valkey.port,
        {
            f"{P}instruments:ZQOR/EUR.KRAKEN": _instrument("CurrencyPair", "ZQOR", "EUR"),
            f"{P}instruments:ZQOP/USD.KRAKEN": _instrument("CryptoPerpetual", "ZQOP", "USD"),
            f"{P}instruments:ZQON/EUR.KRAKEN": json.dumps({"CurrencyPair": {"base_currency": None, "quote_currency": "EUR"}}),
            # An account key holding a string: its LRANGE draws an error reply.
            f"{P}accounts:KRAKEN-002": "{}",
        },
        {f"{P}accounts:KRAKEN-001": ["{}"]},
    )
    _undecodable(valkey.port, f"{P}instruments:ZQOU/EUR.KRAKEN")
    with caplog.at_level(logging.INFO, logger="zcrypto.engine.orphans"):
        registered = orphans.register_orphan_currencies(_config(monkeypatch, valkey.port))

    assert registered == ["ZQOR"]
    _unknown("ZQOP")
    assert _lines(caplog, logging.ERROR) == [
        "orphan currency scan: 5 stored record(s) not read, their codes not registered -- a start their load fails names "
        f"the key: {P}accounts:KRAKEN-001 (KeyError: 'balances'), {P}accounts:KRAKEN-002 (the cache answered WRONGTYPE), "
        f"{P}instruments:ZQON/EUR.KRAKEN (ValueError: a currency field that is not a string: ['EUR', None]), "
        f"{P}instruments:ZQOP/USD.KRAKEN (ValueError: no row for the variant CryptoPerpetual), "
        f"{P}instruments:ZQOU/EUR.KRAKEN (UnicodeDecodeError: 'utf-8' codec can't decode byte 0xff in position 0: invalid "
        "start byte)"
    ]


def test_a_code_the_registry_refuses_is_named_at_error_and_every_other_code_is_registered(valkey, monkeypatch, caplog):
    _unknown("ZQOG")
    _plant(
        valkey.port,
        {
            f"{P}instruments:/EUR.KRAKEN": _instrument("CurrencyPair", "", "EUR"),
            f"{P}instruments:ZQOG/EUR.KRAKEN": _instrument("CurrencyPair", "ZQOG", "EUR"),
        },
    )
    with caplog.at_level(logging.INFO, logger="zcrypto.engine.orphans"):
        registered = orphans.register_orphan_currencies(_config(monkeypatch, valkey.port))

    assert (registered, repr(Currency.from_str("ZQOG", strict=True))) == (["ZQOG"], _mint("ZQOG"))
    assert _lines(caplog, logging.ERROR) == [
        "orphan currency '' not registered, ValueError: invalid string for 'code', was empty -- a start whose load fails "
        f"on it names the key: {P}instruments:/EUR.KRAKEN"
    ]


def test_a_cache_that_never_answers_is_retried_on_the_backings_own_budget_and_the_start_goes_on_unscanned(monkeypatch, caplog):
    config = _config(monkeypatch, _free_port())
    budget = node._redis_cache_config(config)
    backoff = sum(budget.factor * budget.exponent_base**n for n in range(budget.number_of_retries)) / 1000
    started = time.monotonic()
    with caplog.at_level(logging.INFO, logger="zcrypto.engine.orphans"):
        registered = orphans.register_orphan_currencies(config)
    elapsed = time.monotonic() - started

    assert registered == []
    [line] = _lines(caplog, logging.WARNING)
    assert line.startswith("orphan currency scan: the cache was not read in 11 attempt(s), the last ConnectionRefusedError")
    assert line.endswith(" -- the start goes on unscanned")
    assert backoff <= elapsed < backoff + 5, (backoff, elapsed)
    assert _lines(caplog, logging.ERROR) == []


@pytest.mark.parametrize(("reply", "code"), [("LOADING", "ZQOL"), ("MASTERDOWN", "ZQOD"), ("BUSY", "ZQOB")])
def test_a_transient_reply_is_retried_as_a_refused_connection_is(valkey, monkeypatch, caplog, reply, code):
    _unknown(code)
    _plant(valkey.port, {f"{P}instruments:{code}/EUR.KRAKEN": _instrument("CurrencyPair", code, "EUR")})
    calls: list = []
    scan = orphans._scan

    def once(store):
        calls.append(store)
        if len(calls) == 1:
            raise orphans._ErrorReply(reply)
        return scan(store)

    monkeypatch.setattr(orphans, "_scan", once)
    with caplog.at_level(logging.INFO, logger="zcrypto.engine.orphans"):
        registered = orphans.register_orphan_currencies(_config(monkeypatch, valkey.port))

    assert (registered, len(calls), _lines(caplog, logging.ERROR)) == ([code], 2, [])
    assert repr(Currency.from_str(code, strict=True)) == _mint(code)


def test_a_transient_reply_to_an_account_read_is_retried_and_its_codes_registered(valkey, monkeypatch, caplog):
    _unknown("ZQOW")
    _plant(valkey.port, {}, {f"{P}accounts:KRAKEN-001": [_account("ZQOW")]})
    reads: list = []
    call = orphans._Store.__call__

    def busy_once(store, *words):
        if words[0] == "LRANGE":
            reads.append(words)
            if len(reads) == 1:
                raise orphans._ErrorReply("BUSY")
        return call(store, *words)

    monkeypatch.setattr(orphans._Store, "__call__", busy_once)
    with caplog.at_level(logging.INFO, logger="zcrypto.engine.orphans"):
        registered = orphans.register_orphan_currencies(_config(monkeypatch, valkey.port))

    assert (registered, len(reads), _lines(caplog, logging.ERROR)) == (["ZQOW"], 2, [])
    assert repr(Currency.from_str("ZQOW", strict=True)) == _mint("ZQOW")


def test_any_other_reply_is_not_retried_and_the_start_goes_on_unscanned_at_error(valkey, monkeypatch, caplog):
    config = _config(monkeypatch, valkey.port)
    monkeypatch.setenv(node._CACHE_PASSWORD_VAR, "not-the-engines-password")
    with caplog.at_level(logging.INFO, logger="zcrypto.engine.orphans"):
        assert orphans.register_orphan_currencies(config) == []
    assert _lines(caplog, logging.WARNING) == []
    assert _lines(caplog, logging.ERROR) == ["orphan currency scan failed, _ErrorReply: WRONGPASS -- the start goes on unscanned"]


def test_a_defect_in_the_scan_is_logged_at_error_and_the_start_goes_on_unscanned(valkey, monkeypatch, caplog):
    def defect(store):
        raise RuntimeError("a defect")

    monkeypatch.setattr(orphans, "_scan", defect)
    with caplog.at_level(logging.INFO, logger="zcrypto.engine.orphans"):
        assert orphans.register_orphan_currencies(_config(monkeypatch, valkey.port)) == []
    assert _lines(caplog, logging.ERROR) == ["orphan currency scan failed, RuntimeError: a defect -- the start goes on unscanned"]


def test_a_stop_signal_inside_the_scan_is_not_swallowed(valkey, monkeypatch):
    def interrupted(store):
        raise KeyboardInterrupt

    monkeypatch.setattr(orphans, "_scan", interrupted)
    with pytest.raises(KeyboardInterrupt):
        orphans.register_orphan_currencies(_config(monkeypatch, valkey.port))


def _reads(monkeypatch) -> list:
    opened: list = []
    monkeypatch.setattr(orphans, "_read_store", lambda database: (opened.append(database), orphans._Scan())[1])
    return opened


def test_no_cache_backing_means_no_scan(monkeypatch):
    opened = _reads(monkeypatch)
    assert (orphans.register_orphan_currencies(_config(monkeypatch, _free_port(), enabled=False)), opened) == ([], [])


def test_a_missing_cache_password_refuses_as_the_build_does_before_any_connection(monkeypatch):
    opened = _reads(monkeypatch)
    config = _config(monkeypatch, _free_port())
    monkeypatch.delenv(node._CACHE_PASSWORD_VAR)
    with pytest.raises(EngineError, match="the cache is enabled but its password is missing"):
        orphans.register_orphan_currencies(config)
    assert opened == []
