"""The executor's venue reads against a loopback venue, the wheel's own client offline: `read_venue_orders`,
`read_venue_book` and `read_venue_holdings`, and the settle they feed at the two passes.

Its tests reach `cli/config.py`, `cli/engine/execledger.py`, `cli/engine/flatten.py`, `cli/engine/journal.py`,
`cli/engine/tracking.py` and `cli/engine/venue.py` through `tests/engine_executor_builders.py` and the doubles of
`tests/test_engine_executor.py`; each is named here so `infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import logging
import re
import time
from datetime import timedelta
from types import SimpleNamespace

import pytest
from nautilus_trader.model import OrderStatus
from prometheus_client import CollectorRegistry
from test_engine_executor import (
    NOW,
    RecordingMetrics,
    StubCache,
    StubClient,
    _all_instruments,
    _fake_instrument,
    _resting_limit_order,
    _VenueHoldings,
    _VenueOrders,
)

import cli.engine.executor as executor_module
from cli.engine.command import _ExecutionMetrics, _seed_exec_positions
from cli.engine.errors import EngineError
from cli.engine.execgate import ARM_FILE, GateLevel, exec_dir
from cli.engine.executor import read_venue_orders, set_executor_hooks
from cli.engine.instruments import INSTRUMENT_IDS
from cli.engine.probeplan import ProbeIntent
from tests import kraken_loopback
from tests.engine_executor_builders import (
    _TXID,
    _cancel_venue_order,
    _canceled,
    _deliver_external_event,
    _executor,
    _executor_errors,
    _fill,
    _gate,
    _hold_in_cache,
    _idle_executor,
    _loopback_credentials,
    _pending_plan_entry,
    _read_venue_holdings,
    _reconnect,
    _record,
    _report,
    _submitted_row,
)


def test_read_venue_orders_returns_open_and_closed_orders_by_txid_with_no_client_order_id(_loopback_credentials):
    """The reader's whole contract on the pinned wheel, offline: the listing is cached first, so an
    order Kraken spells by its altname (`XBTEUR`) resolves; open and closed orders both come back;
    every report carries `client_order_id` None whatever `cl_ord_id` Kraken stored; and ClosedOrders
    is asked from `since`."""
    since = NOW - timedelta(hours=9)
    btc = {"price": "30000.0", "volume": "0.00100000", "side": "sell"}
    with kraken_loopback.serve() as venue:
        venue.open_orders["OOPENA-XBT00-000001"] = kraken_loopback.open_order("XBTEUR", **btc, cl_ord_id="O-120000-001-000-1")
        venue.closed_orders[_TXID] = kraken_loopback.closed_order(
            "XBTEUR", **btc, status="closed", vol_exec="0.00100000", cl_ord_id="O-080000-001-000-2"
        )
        venue.closed_orders["OCANCL-SOL00-000003"] = kraken_loopback.closed_order(
            "SOLEUR", price="50.00", volume="0.06000000", side="sell", cl_ord_id="O-080000-001-000-3"
        )
        reports = {str(r.venue_order_id): r for r in read_venue_orders(since, base_url=venue.base_url)}

    assert sorted(reports) == sorted(["OOPENA-XBT00-000001", _TXID, "OCANCL-SOL00-000003"])
    assert {txid: r.client_order_id for txid, r in reports.items()} == dict.fromkeys(reports)
    assert (reports[_TXID].order_status, float(reports[_TXID].filled_qty)) == (OrderStatus.FILLED, 0.001)
    assert str(reports[_TXID].instrument_id) == "BTC/EUR.KRAKEN"
    assert reports["OCANCL-SOL00-000003"].order_status == OrderStatus.CANCELED
    assert venue.closed_order_forms[0]["start"] == str(int(since.timestamp()))


def test_read_venue_orders_reads_an_order_kraken_closed_short_as_filled_at_its_executed_volume(_loopback_credentials):
    row = kraken_loopback.closed_order(
        "XBTEUR", price="30000.0", volume="0.00100003", side="sell", status="closed", vol_exec="0.00100000"
    )
    row["reason"] = "Insignificant volume remaining"
    with kraken_loopback.serve() as venue:
        venue.closed_orders[_TXID] = row
        [report] = read_venue_orders(NOW - timedelta(hours=9), base_url=venue.base_url)

    assert (report.order_status, float(report.filled_qty), float(report.quantity), report.cancel_reason) == (
        OrderStatus.FILLED,
        0.001,
        0.00100003,
        "Insignificant volume remaining",
    )


def test_read_venue_orders_answers_past_a_closed_order_on_a_pair_the_listing_lacks(_loopback_credentials):
    with kraken_loopback.serve() as venue:
        venue.open_orders["OOPENA-XBT00-000001"] = kraken_loopback.open_order("XBTEUR", price="30000.0", volume="0.00100000")
        venue.closed_orders[_TXID] = kraken_loopback.closed_order("XBTEUR", price="30000.0", volume="0.00100000")
        venue.closed_orders["OUNLIS-ETH00-000004"] = kraken_loopback.closed_order("ETHEUR", price="1000.0", volume="0.01000000")
        txids = sorted(str(r.venue_order_id) for r in read_venue_orders(NOW - timedelta(hours=9), base_url=venue.base_url))

    assert txids == sorted(["OOPENA-XBT00-000001", _TXID])


def test_read_venue_orders_raises_past_its_bound(_loopback_credentials, monkeypatch):
    monkeypatch.setattr(executor_module, "_VENUE_READ_TIMEOUT_SECONDS", 0.5)
    with kraken_loopback.serve() as venue:
        venue.stalls["ClosedOrders"] = 3.0
        started = time.monotonic()
        with pytest.raises(TimeoutError):
            read_venue_orders(NOW, base_url=venue.base_url)
        assert time.monotonic() - started < 2.5


def test_read_free_margin_reads_tradebalances_mf_on_the_real_client(_loopback_credentials):
    """`mf`, never the equity `e` or the trade balance `tb`, each set apart here, in one private call."""
    with kraken_loopback.serve() as venue:
        venue.trade_balance |= {"eb": "1500.1", "tb": "1400.2", "m": "12.3", "e": "1399.6", "mf": "1387.3"}
        free = executor_module.read_free_margin(base_url=venue.base_url)
        calls = list(venue.private_calls)

    assert (free, calls) == (1387.3, ["TradeBalance"])


@pytest.mark.parametrize(
    ("staging", "raised", "match"),
    [
        ({"errors": {"TradeBalance": "EGeneral:Permission denied"}}, RuntimeError, "EGeneral:Permission denied"),
        ({"stalls": {"TradeBalance": 3.0}}, TimeoutError, None),
    ],
    ids=["kraken-error", "past-its-bound"],
)
def test_read_free_margin_raises_on_a_kraken_error_and_past_its_bound(_loopback_credentials, monkeypatch, staging, raised, match):
    monkeypatch.setattr(executor_module, "_VENUE_READ_TIMEOUT_SECONDS", 0.5)
    with kraken_loopback.serve() as venue:
        for name, value in staging.items():
            setattr(venue, name, value)
        with pytest.raises(raised, match=match):
            executor_module.read_free_margin(base_url=venue.base_url)


def test_read_free_margin_refuses_an_answer_labelled_other_than_eur(_loopback_credentials, monkeypatch):
    """The client labels the answer by the asset asked: a read asked in another one is refused, never compared
    in EUR."""
    monkeypatch.setattr("cli.engine.node._MARGIN_BALANCE_ASSET", "XXBT")
    with kraken_loopback.serve() as venue:
        with pytest.raises(EngineError, match="answered in 'BTC', not EUR"):
            executor_module.read_free_margin(base_url=venue.base_url)


def test_read_venue_orders_refuses_without_credentials_before_building_a_client(monkeypatch):
    monkeypatch.delenv("KRAKEN_SPOT_API_KEY", raising=False)
    monkeypatch.delenv("KRAKEN_SPOT_API_SECRET", raising=False)
    with pytest.raises(EngineError, match="the trade credentials are not in this environment"):
        read_venue_orders(NOW, base_url="http://127.0.0.1:9")


def test_cancel_venue_order_sends_the_txid_on_the_real_client_and_returns_on_count_1_and_count_0_alike(_loopback_credentials):
    """The re-cancel's whole contract on the pinned wheel, offline: the listing is cached first, the
    cancel names the order by its txid alone, and the client returns on the venue's answer without
    reading its `count` -- so `_recancel` writes `canceled` on a `{"count": 0}`, the answer Kraken may
    give for an order gone between the read and the cancel, exactly as on a `{"count": 1}`."""
    with kraken_loopback.serve() as venue:
        _cancel_venue_order(_TXID, "BTC/EUR.KRAKEN", base_url=venue.base_url)
        venue.cancel_count = 0
        _cancel_venue_order(_TXID, "BTC/EUR.KRAKEN", base_url=venue.base_url)

    assert [form["txid"] for form in venue.cancel_forms] == [_TXID, _TXID]
    assert venue.private_calls[-1] == "CancelOrder"


def test_cancel_venue_order_raises_on_the_venues_refusal(_loopback_credentials):
    with kraken_loopback.serve() as venue:
        venue.errors["CancelOrder"] = "EOrder:Unknown order"
        with pytest.raises(Exception, match="Unknown order"):
            _cancel_venue_order(_TXID, "BTC/EUR.KRAKEN", base_url=venue.base_url)
    assert venue.private_calls[-1] == "CancelOrder"  # the refusal came from the venue, not from the client


def test_cancel_venue_order_refuses_without_credentials_before_building_a_client(monkeypatch):
    monkeypatch.delenv("KRAKEN_SPOT_API_KEY", raising=False)
    monkeypatch.delenv("KRAKEN_SPOT_API_SECRET", raising=False)
    with pytest.raises(EngineError, match="the trade credentials are not in this environment"):
        _cancel_venue_order(_TXID, "BTC/EUR.KRAKEN", base_url="http://127.0.0.1:9")


# --- read_venue_book and read_venue_holdings against the loopback, and the settle they feed at the two passes


def test_read_venue_holdings_answers_every_traded_symbol_with_its_margin_position_and_the_coins_spot_lot(_loopback_credentials):
    """The reader's contract on the pinned wheel, offline: the listing is cached first, so a position
    Kraken spells by its altname resolves; a margin position is signed by its side under its
    instrument; a traded coin's spot balance -- its total, the part held against a resting order
    included, under the standard code the adapter reports it by, `XXBT` as `BTC` -- lands under the coin's EUR
    pair; and every basket symbol is answered, 0.0 where the account holds nothing. SOL's short
    against its held lot nets to zero by the total alone: the free part would read -0.01."""
    with kraken_loopback.serve() as venue:
        venue.positions["TPOSAA-BBBBB-CCCCC1"] = kraken_loopback.margin_position("XBTEUR", volume="0.00100000")
        venue.positions["TPOSAA-BBBBB-CCCCC2"] = kraken_loopback.margin_position("SOLEUR", volume="0.06000000", side="sell")
        venue.balances = {
            "XXBT": kraken_loopback.balance("0.0003000000"),
            "ZEUR": kraken_loopback.balance("100.0000"),
            "SOL": kraken_loopback.balance("0.0600000000", hold="0.0100000000"),
            "XXDG": kraken_loopback.balance("12.5000000000"),
        }
        held = _read_venue_holdings(base_url=venue.base_url)

    assert held == pytest.approx(dict.fromkeys(INSTRUMENT_IDS, 0.0) | {"BTC/EUR": 0.0013, "DOGE/EUR": 12.5})
    assert venue.private_calls == ["OpenPositions", "BalanceEx"]


def test_read_venue_holdings_reads_an_empty_positions_list_as_a_flat_margin_book_and_the_settle_publishes_the_coins_spot_lot(
    tmp_path, _loopback_credentials
):
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    reads = []
    with kraken_loopback.serve() as venue:
        venue.balances = {"XXBT": kraken_loopback.balance("0.0003000000"), "ZEUR": kraken_loopback.balance("100.0000")}

        def _holdings():
            reads.append(executor_module.read_venue_book(base_url=venue.base_url))
            return reads[-1]

        ex = _executor(tmp_path, venue_holdings=_holdings)
        ex.on_timer(NOW)

    assert [book.held for book in reads] == [pytest.approx(dict.fromkeys(INSTRUMENT_IDS, 0.0) | {"BTC/EUR": 0.0003})]
    assert metrics.positions == sorted(reads[0].held.items())
    assert venue.private_calls == ["OpenPositions", "BalanceEx"]


def test_read_venue_book_reads_a_balance_whole_so_a_close_of_exactly_that_balance_is_covered(_loopback_credentials):
    """`float()` of the library's 1987.65542518 DOGE is a hair under it, and a close signed for the whole
    balance then asks for more than the book holds."""
    with kraken_loopback.serve() as venue:
        venue.positions["TPOSAA-BBBBB-CCCCC1"] = kraken_loopback.margin_position("SOLEUR", volume="322.67024629")
        venue.balances = {
            "XXDG": kraken_loopback.balance("1987.6554251800"),
            "ZEUR": kraken_loopback.balance("14757.9300", hold="0.0000"),
        }
        book = executor_module.read_venue_book(base_url=venue.base_url)

    assert (book.balances["DOGE"], book.held["SOL/EUR"]) == (1987.65542518, 322.67024629)
    assert (book.eur_total, book.eur_free) == (14757.93, 14757.93)
    close = ProbeIntent(
        symbol="DOGE/EUR", side="sell", action="close", mode="execute", notional_eur=None, qty=1987.65542518, leverage=None
    )
    for level in (GateLevel.FULL, GateLevel.REDUCE_ONLY):
        decision = executor_module._classify_spot_close(close, balances=book.balances, level=level, ordermin=50.0)
        assert (decision.refusal, decision.qty) == (None, 1987.65542518)


def test_read_venue_holdings_refuses_without_credentials_before_building_a_client(monkeypatch):
    monkeypatch.delenv("KRAKEN_SPOT_API_KEY", raising=False)
    monkeypatch.delenv("KRAKEN_SPOT_API_SECRET", raising=False)
    with pytest.raises(EngineError, match="the trade credentials are not in this environment"):
        _read_venue_holdings(base_url="http://127.0.0.1:9")


def test_read_venue_holdings_refuses_an_empty_instrument_listing_and_the_settle_publishes_nothing(tmp_path, _loopback_credentials):
    """An empty listing is a read through which no margin position resolves, not a flat margin book:
    the reader refuses it before any private call, and the startup pass's settle takes its failed-read
    arm, so the gauge keeps its reading. Read through, the spot lot alone would be published over a
    margin book nobody read."""
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    with kraken_loopback.serve(asset_pairs={}) as venue:
        venue.balances = {"XXBT": kraken_loopback.balance("0.0003000000")}
        ex = _executor(tmp_path, venue_holdings=lambda: executor_module.read_venue_book(base_url=venue.base_url))
        with _executor_errors(logging.WARNING) as warnings:
            ex.on_timer(NOW)

    assert (metrics.positions, venue.private_calls) == ([], [])
    assert [(r.getMessage(), str(r.exc_info[1])) for r in warnings if "holdings" in r.getMessage()] == [
        (
            "the venue's holdings could not be read at the startup pass -- the position gauge keeps its reading until the next pass",
            "the venue's instrument listing came back empty -- no margin position resolves through it",
        )
    ]


def test_read_venue_holdings_refuses_a_positions_answer_of_none_and_the_settle_publishes_nothing(tmp_path, monkeypatch):
    """`None` for the margin positions is a venue that answered nothing, not an account holding none,
    and `zcrypto engine flatten` refuses it for the same reason. The adapter answers the loopback with a
    list, so the flatten suite's registered stand-in for the client answers the `None` here; the reader
    refuses it before the balances are asked for, and the settle publishes nothing."""
    from test_engine_flatten import FakeClient, _Instrument

    client = FakeClient(instruments=[_Instrument("BTC/EUR")], positions=[None])
    monkeypatch.setattr(executor_module, "_bare_client", lambda base_url: client)
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex = _executor(tmp_path, venue_holdings=lambda: executor_module.read_venue_book(base_url="http://127.0.0.1:9"))
    with _executor_errors(logging.WARNING) as warnings:
        ex.on_timer(NOW)

    assert metrics.positions == []
    assert [name for name, _ in client.calls] == ["request_instruments", "request_position_status_reports"]
    assert [(r.getMessage(), str(r.exc_info[1])) for r in warnings if "holdings" in r.getMessage()] == [
        (
            "the venue's holdings could not be read at the startup pass -- the position gauge keeps its reading until the next pass",
            "the venue answered nothing for the margin positions -- it is never read as a flat margin book",
        )
    ]


def test_read_venue_book_totals_the_spot_eur_row_and_eur_m_and_the_spot_free_beside_the_holdings(_loopback_credentials):
    with kraken_loopback.serve() as venue:
        venue.balances["ZEUR"] = {"balance": "1000.0000", "hold_trade": "150.0000"}
        # EUR under an earn code: the mark's, never the budget's
        venue.balances["EUR.M"] = {"balance": "100.0000", "hold_trade": "0.0000"}
        # outside the mark: what an EUR.HOLD row holds is unread (spec 00092 D2)
        venue.balances["EUR.HOLD"] = {"balance": "5.0000", "hold_trade": "0.0000"}
        venue.balances["XXBT"] = {"balance": "0.00100000", "hold_trade": "0.00000000"}
        venue.positions["TPOSAA-BBBBB-CCCCC1"] = kraken_loopback.margin_position("XBTEUR", volume="0.00200000")
        book = executor_module.read_venue_book(base_url=venue.base_url)
        held = executor_module.read_venue_holdings(base_url=venue.base_url)
    assert book.eur_total == 1100.0 and book.eur_free == 850.0
    assert book.held["BTC/EUR"] == pytest.approx(0.003) and book.balances["BTC"] == 0.001  # the margin long in held alone
    assert held == book.held


@pytest.mark.parametrize(
    ("earn", "spot", "base"),
    [("SOL.F", "SOL", "SOL"), ("XBT.M", "XXBT", "BTC"), ("XDG.F", "XXDG", "DOGE"), ("XRP.F", "XXRP", "XRP")],
)
def test_read_venue_book_keeps_a_basket_coins_earn_coded_balance_apart_and_the_draft_refuses_its_held(
    _loopback_credentials, earn, spot, base
):
    with kraken_loopback.serve() as venue:
        venue.balances[spot] = {"balance": "0.5000000000", "hold_trade": "0.0000000000"}
        venue.balances[earn] = {"balance": "2.0000000000", "hold_trade": "0.0000000000"}  # served by Kraken's own code
        book = executor_module.read_venue_book(base_url=venue.base_url)
        # the mark's figure, apart from held
        assert book.earn == {base: 2.0} and book.held[f"{base}/EUR"] == 0.5 and book.balances[base] == 0.5
        assert re.search(rf"2 {base} is held outside the spot wallet.*move it back to spot", book.earn_refusal() or "")
        del venue.balances[earn]
        assert executor_module.read_venue_book(base_url=venue.base_url).earn_refusal() is None


def test_read_venue_book_keeps_each_legs_floor_off_the_listing_and_a_moved_row_moves_it(_loopback_credentials):
    with kraken_loopback.serve() as venue:
        venue.asset_pairs["SOLEUR"]["ordermin"] = "0.20000000"
        book = executor_module.read_venue_book(base_url=venue.base_url)
    assert book.ordermin == {"BTC/EUR": 0.00005, "SOL/EUR": 0.2}


def test_a_leg_the_listing_leaves_out_has_no_floor_in_the_book_and_warns_naming_it(_loopback_credentials):
    with kraken_loopback.serve() as venue:
        del venue.asset_pairs["SOLEUR"]
        with _executor_errors(logging.WARNING) as warnings:
            book = executor_module.read_venue_book(base_url=venue.base_url)
    assert book.ordermin == {"BTC/EUR": 0.00005}
    assert [r.getMessage() for r in warnings if "SOL/EUR" in r.getMessage()] == [
        "the venue's listing gives SOL/EUR no ordermin -- the leg stays on the floor the engine loaded at its start"
    ]


@pytest.mark.parametrize("floor", [None, 0.0, -1.0])
def test_a_listing_row_with_no_positive_floor_is_no_floor(floor):
    row = SimpleNamespace(id=INSTRUMENT_IDS["ETH/EUR"], min_quantity=floor)
    with _executor_errors(logging.WARNING) as warnings:
        floors = executor_module._listing_floors([row])
    assert "ETH/EUR" not in floors
    assert [r.getMessage() for r in warnings if "ETH/EUR" in r.getMessage()] == [
        "the venue's listing gives ETH/EUR no ordermin -- the leg stays on the floor the engine loaded at its start"
    ]


def test_a_listing_row_with_a_positive_floor_is_kept_and_warns_nothing_naming_it():
    row = SimpleNamespace(id=INSTRUMENT_IDS["ETH/EUR"], min_quantity=0.002)
    with _executor_errors(logging.WARNING) as warnings:
        floors = executor_module._listing_floors([row])
    assert floors == {"ETH/EUR": 0.002}
    assert [r.getMessage() for r in warnings if "ETH/EUR" in r.getMessage()] == []


def test_a_listing_floor_outside_the_basket_is_not_kept():
    row = SimpleNamespace(id="PEPE/EUR.KRAKEN", min_quantity=1000.0)
    assert set(executor_module._listing_floors([row])) == set()


def test_every_basket_base_has_a_euro_pair_that_carries_its_spot_balance():
    # A base without one would have its lot unread, and the read says nothing about it.
    assert set(executor_module._SPOT_SYMBOL_BY_BASE) == {symbol.split("/")[0] for symbol in INSTRUMENT_IDS}


def test_the_startup_pass_keeps_a_hand_settled_lot_on_the_gauge_from_the_venues_holdings_until_the_engines_own_sale(tmp_path):
    """A hand settle of the engine's BTC/EUR long delivers the lot to the spot balance and the state
    machine refuses the settle's fill, so the Cache keeps the long and the account holds the lot until
    the engine's own sale."""
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    cache = StubCache()
    cache.set_position("BTC/EUR", 0.00026906)
    holdings = _VenueHoldings({"BTC/EUR": 0.00026906})
    ex = _executor(tmp_path, client=StubClient(cache), venue_holdings=holdings)
    with _executor_errors(logging.WARNING) as warnings:
        ex.on_timer(NOW)
    assert (metrics.positions, holdings.calls) == ([("BTC/EUR", 0.00026906)], 1)
    assert [r.getMessage() for r in warnings if "the venue holds" in r.getMessage()] == []

    cache.set_position("BTC/EUR", 0.0)
    ex._publish_fill(_fill("O-sale", 0.00026906, side="sell"))

    assert metrics.positions[-1] == ("BTC/EUR", 0.0)


def test_the_start_after_a_red_button_flatten_publishes_the_venues_holdings_flat_over_the_seeds_record(tmp_path):
    """The red button stops the engine before it places anything and writes no exec row, so the next
    start's seed republishes the pre-flatten record's positions while the rebuilt Cache holds none;
    the startup pass's holdings read publishes the flat book over the seed's figures, for every symbol
    the read answers, and logs no disagreement: the Cache and the venue agree, the seed alone was
    behind."""
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    holdings = _VenueHoldings({"BTC/EUR": 0.0, "ETH/EUR": 0.0})
    ex = _executor(tmp_path, client=StubClient(StubCache()), venue_holdings=holdings)

    ex.on_timer(NOW)

    assert (metrics.positions, holdings.calls) == ([("BTC/EUR", 0.0), ("ETH/EUR", 0.0)], 1)


def test_a_start_whose_journal_seeds_no_position_gives_the_gauge_every_basket_child_at_the_first_tick(tmp_path):
    registry = CollectorRegistry()
    exec_metrics = _ExecutionMetrics(registry)
    assert _seed_exec_positions(tmp_path / "journal") is None
    assert [s for s in INSTRUMENT_IDS if registry.get_sample_value("zcrypto_exec_position", {"symbol": s}) is not None] == []
    set_executor_hooks(metrics=exec_metrics)
    held = dict.fromkeys(INSTRUMENT_IDS, 0.0) | {"BTC/EUR": 0.001}
    ex = _executor(tmp_path, client=StubClient(StubCache()), venue_holdings=_VenueHoldings(held))

    ex.on_timer(NOW)

    assert {s: registry.get_sample_value("zcrypto_exec_position", {"symbol": s}) for s in INSTRUMENT_IDS} == held


def test_a_close_filled_while_the_engine_was_down_with_no_catch_up_reads_flat_from_the_venues_holdings_at_the_startup_pass(
    tmp_path,
):
    """The reduce-only close rested at Kraken through a crash-restart inside the gap and filled while
    the engine was down: the seed folds no `reconciled` line, so it republished the record's long, and
    the startup sweep repairs the row from the venue's report over a Cache rebuilt flat. The holdings
    read, made after that report's read and before any cancel, publishes the venue's flat book over
    the seed's long, and the row reads `filled` beside it."""
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-close", reduce_only=True, when=earlier, venue_order_id=_TXID)
    venue = _VenueOrders(_report(_TXID, OrderStatus.FILLED, filled_qty="0.001"))
    holdings = _VenueHoldings({"BTC/EUR": 0.0})
    ex = _executor(
        tmp_path,
        client=StubClient(StubCache()),
        gate=_gate(tmp_path, GateLevel.REDUCE_ONLY),
        venue_orders=venue,
        venue_holdings=holdings,
    )

    ex.on_timer(NOW)

    assert (metrics.positions, len(venue.calls), holdings.calls) == ([("BTC/EUR", 0.0)], 1, 1)
    assert _record(tmp_path, earlier)["submitted"][0]["state"] == "filled"


def _venue_holds_warnings(tmp_path, cache, held, symbol="BTC/EUR"):
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex = _executor(tmp_path, client=StubClient(cache), venue_holdings=_VenueHoldings())
    with _executor_errors(logging.WARNING) as warnings:
        ex._settle_from_book(_VenueHoldings({symbol: held})(), "the startup pass")
    return metrics.positions, [r.getMessage() for r in warnings if "the venue holds" in r.getMessage()]


@pytest.mark.parametrize("held", [1e-08, 0.00009999])
def test_a_balance_under_ordermin_on_a_leg_the_cache_holds_flat_logs_nothing_and_the_gauge_still_takes_it(tmp_path, held):
    assert _venue_holds_warnings(tmp_path, StubCache(), held) == ([("BTC/EUR", held)], [])


def test_a_balance_at_ordermin_on_a_leg_the_cache_holds_flat_still_warns(tmp_path):
    assert _venue_holds_warnings(tmp_path, StubCache(), 0.0001)[1] == [
        "the venue holds 0.0001 BTC/EUR where the Cache reads 0 -- the position gauge takes the venue's figure at the startup pass"
    ]


@pytest.mark.parametrize(
    ("symbol", "held", "spot"),
    [
        pytest.param("BTC/EUR", 5e-05, {}, id="margin-long-remainder"),
        pytest.param("BTC/EUR", -5e-05, {}, id="margin-short-remainder"),
        pytest.param("BTC/EUR", 0.01 - 0.00999, {"BTC": 0.01}, id="spot-lot-beside-an-offsetting-margin-short"),
        pytest.param("ETH/BTC", 5e-05, {"ETH": 5e-05}, id="a-pair-that-is-not-the-coins-spot-symbol"),
        pytest.param("BTC/EUR", -1e-08, {"BTC": -1e-08}, id="a-negative-spot-balance"),
    ],
)
def test_a_reading_under_ordermin_that_is_not_a_spot_balance_alone_still_warns(tmp_path, symbol, held, spot):
    book = executor_module.VenueBook(
        held={symbol: held},
        balances=dict.fromkeys(executor_module._SPOT_SYMBOL_BY_BASE, 0.0) | spot,
        earn={},
        eur_total=0.0,
        eur_free=0.0,
        read_at=NOW,
    )
    ex = _executor(tmp_path, client=StubClient(StubCache()), venue_holdings=_VenueHoldings())
    with _executor_errors(logging.WARNING) as warnings:
        ex._settle_from_book(book, "the startup pass")
    assert [r.getMessage() for r in warnings if "the venue holds" in r.getMessage()] == [
        f"the venue holds {held} {symbol} where the Cache reads 0 -- the position gauge takes the venue's figure at the startup pass"
    ]


@pytest.mark.parametrize(("cache_net", "held"), [(0.001, 0.00100001), (0.00005, 0.00006), (-0.00005, 0.00006), (1e-08, 0.00005)])
def test_a_difference_under_ordermin_on_a_leg_the_cache_holds_still_warns(tmp_path, cache_net, held):
    cache = StubCache()
    cache.set_position("BTC/EUR", cache_net)
    assert _venue_holds_warnings(tmp_path, cache, held)[1] == [
        f"the venue holds {held} BTC/EUR where the Cache reads {cache_net} -- the position gauge takes the venue's figure at the startup pass"
    ]


@pytest.mark.parametrize(("ordermin", "held", "lines"), [(0.02, 0.01, 0), (0.00001, 0.00005, 1)])
def test_the_dust_floor_is_the_legs_own_ordermin(tmp_path, ordermin, held, lines):
    sol = INSTRUMENT_IDS["SOL/EUR"]
    instruments = _all_instruments() | {sol: _fake_instrument(sol, ordermin=ordermin)}
    assert len(_venue_holds_warnings(tmp_path, StubCache(instruments=instruments), held, symbol="SOL/EUR")[1]) == lines


def test_a_leg_the_cache_holds_no_instrument_for_still_warns(tmp_path):
    instruments = {key: value for key, value in _all_instruments().items() if key != INSTRUMENT_IDS["BTC/EUR"]}
    assert len(_venue_holds_warnings(tmp_path, StubCache(instruments=instruments), 1e-08)[1]) == 1


def test_a_leg_whose_instrument_carries_no_ordermin_still_warns(tmp_path):
    btc = INSTRUMENT_IDS["BTC/EUR"]
    instruments = _all_instruments() | {btc: _fake_instrument(btc, ordermin=None)}
    assert len(_venue_holds_warnings(tmp_path, StubCache(instruments=instruments), 1e-08)[1]) == 1


def test_an_opposing_hand_trade_the_running_engine_refused_settles_from_the_venues_holdings_at_the_re_read_pass_and_the_next_fill_moves_from_that_figure(
    tmp_path,
):
    """The engine's long closed by an opposing trade on Kraken's page: the state machine refuses the
    EXTERNAL fill, the Cache keeps the long and the gauge with it. The next re-read pass -- a socket's
    return arms it here, a mint arms it too -- reads the venue flat, logs the disagreement and publishes
    the venue's figure; the engine's next fill on the instrument then moves the gauge from that figure
    through what the Cache took since, not from the long the Cache never let go: the Cache reads 0.002
    after a fresh 0.001 long, the gauge 0.001."""
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    cache = StubCache()
    holdings = _VenueHoldings({"BTC/EUR": 0.0})
    ex = _executor(tmp_path, client=StubClient(cache), venue_holdings=holdings)
    ex.on_timer(NOW)
    ex.on_timer(NOW + executor_module._GATE_REFRESH)  # the idle refresh reads the gate armed, which a return's arm reads
    cache.set_position("BTC/EUR", 0.001)  # the engine's own long, which the hand trade then closes at the venue
    _reconnect(ex)
    with _executor_errors(logging.WARNING) as warnings:
        ex.on_timer(NOW + executor_module._GATE_REFRESH + timedelta(seconds=5))
    assert (metrics.positions, holdings.calls) == ([("BTC/EUR", 0.0), ("BTC/EUR", 0.0)], 2)
    assert [r.getMessage() for r in warnings if "the venue holds" in r.getMessage()] == [
        "the venue holds 0.0 BTC/EUR where the Cache reads 0.001 -- the position gauge takes the venue's figure at the re-read pass"
    ]

    cache.set_position("BTC/EUR", 0.002)
    ex._publish_fill(_fill("O-next", 0.001))

    assert metrics.positions[-1] == ("BTC/EUR", pytest.approx(0.001))


def test_the_venues_holdings_failing_to_read_keeps_the_gauges_reading_and_logs_a_warning(tmp_path):
    """The venue unreachable at the startup pass: nothing is published, so the gauge keeps the seed's
    fold, and the WARNING says the next pass reads again; the pass's own order read is untouched."""
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    holdings = _VenueHoldings(raises=RuntimeError("dns"))
    ex = _executor(tmp_path, client=StubClient(StubCache()), venue_holdings=holdings)

    with _executor_errors(logging.WARNING) as warnings:
        ex.on_timer(NOW)

    assert (metrics.positions, holdings.calls) == ([], 1)
    assert [r.getMessage() for r in warnings if "holdings" in r.getMessage()] == [
        "the venue's holdings could not be read at the startup pass -- the position gauge keeps its reading until the next pass"
    ]


def test_the_settle_keeps_the_book_it_read_and_reads_with_no_metrics_hook_installed(tmp_path):
    set_executor_hooks()
    holdings = _VenueHoldings({"BTC/EUR": 0.001}, eur_total=1000.0, eur_free=850.0)
    ex = _executor(tmp_path, venue_holdings=holdings)
    ex.on_timer(NOW)  # the startup pass's settle
    assert holdings.calls == 1 and ex._venue_book.eur_free == 850.0 and ex._venue_book.held["BTC/EUR"] == 0.001


def test_a_settle_whose_read_fails_leaves_the_book_an_earlier_pass_kept(tmp_path):
    holdings = _VenueHoldings({"BTC/EUR": 0.001})
    ex = _executor(tmp_path, venue_holdings=holdings)
    ex.on_timer(NOW)  # the startup pass keeps the book it read
    book = ex._venue_book
    assert book is not None and book.held["BTC/EUR"] == 0.001
    ex.on_timer(NOW + executor_module._GATE_REFRESH)  # the idle refresh reads the gate armed, which a return's arm reads
    holdings._raises = RuntimeError("dns")
    _reconnect(ex)
    ex.on_timer(NOW + executor_module._GATE_REFRESH + timedelta(seconds=5))  # the re-read pass's settle fails its read
    assert holdings.calls == 2 and ex._venue_book is book


def test_an_unmatched_external_fill_arms_the_re_read_pass_and_the_next_tick_settles_the_holdings(tmp_path):
    holdings = _VenueHoldings({"BTC/EUR": 0.5})
    ex, client, _ = _idle_executor(tmp_path)
    ex._venue_holdings = holdings
    ex.on_timer(NOW)  # the startup pass: one read
    ex.on_timer(NOW + executor_module._GATE_REFRESH)  # the idle refresh reads the gate armed
    _hold_in_cache(client, _resting_limit_order("O-hand"))  # the delivery helper reads the order from the Cache
    _deliver_external_event(ex, client, _fill("O-hand", 0.5, symbol="BTC/EUR", side="buy"))
    assert ex._reread_tries == 3
    ex.on_timer(NOW + executor_module._GATE_REFRESH + timedelta(seconds=5))
    assert holdings.calls == 2 and ex._reread_tries == 0


def test_an_unmatched_external_cancel_arms_nothing(tmp_path):
    ex, client, _ = _idle_executor(tmp_path)
    ex.on_timer(NOW)
    ex.on_timer(NOW + executor_module._GATE_REFRESH)  # armed, so only the event's kind keeps the pass unarmed
    _hold_in_cache(client, _resting_limit_order("O-hand"))
    _deliver_external_event(ex, client, _canceled("O-hand"))
    assert ex._reread_tries == 0


def test_an_unmatched_external_fill_arms_nothing_while_the_engine_is_disarmed(tmp_path):
    ex, client, _ = _idle_executor(tmp_path)
    (exec_dir(tmp_path) / ARM_FILE).unlink()  # disarmed, as the attended passes on the engine's key run it
    ex.on_timer(NOW)
    ex.on_timer(NOW + executor_module._GATE_REFRESH)  # the idle refresh reads the gate disarmed
    _hold_in_cache(client, _resting_limit_order("O-hand"))
    _deliver_external_event(ex, client, _fill("O-hand", 0.5, symbol="BTC/EUR", side="buy"))
    assert ex._reread_tries == 0


def test_a_socket_return_arms_nothing_while_the_engine_is_disarmed_and_signs_no_read(tmp_path):
    venue, holdings = _VenueOrders(), _VenueHoldings({})
    ex = _executor(tmp_path, venue_orders=venue, venue_holdings=holdings)
    (exec_dir(tmp_path) / ARM_FILE).unlink()  # disarmed, as the attended passes on the engine's key run it
    ex.on_timer(NOW)  # the startup pass: its one book read
    ex.on_timer(NOW + executor_module._GATE_REFRESH)  # the idle refresh reads the gate disarmed
    _reconnect(ex, "kraken-spot-data-streams", "kraken-spot-user-streams")
    assert ex._reread_tries == 0
    ex.on_timer(NOW + executor_module._GATE_REFRESH + timedelta(seconds=5))
    assert (holdings.calls, venue.calls) == (1, [])
