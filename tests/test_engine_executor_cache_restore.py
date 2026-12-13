"""The cache's restored orders and positions: a restored copy the library closed, read and cancelled at the venue by its
txid, a restored kept reducer repaired by the passes, and the realized PnL baseline taken at construction.

Its tests reach `cli/config.py`, `cli/engine/journal.py`, `cli/engine/tracking.py` and `cli/engine/venue.py` through
`tests/engine_executor_builders.py` and the doubles of `tests/test_engine_executor.py`; each is named here so
`infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import logging
from datetime import timedelta

import pytest
from nautilus_trader.model import ClientOrderId, Currency, InstrumentId, Money, OrderCanceled, OrderStatus, StrategyId, VenueOrderId
from test_engine_executor import (
    _STUB_STRATEGY_ID,
    NOW,
    RecordingMetrics,
    StubCache,
    StubClient,
    _closed_order,
    _resting_limit_order,
    _VenueCancel,
    _VenueOrders,
)

import cli.engine.executor as executor_module
from cli.engine.execgate import GateLevel
from cli.engine.execledger import update_submitted_row
from cli.engine.executor import set_executor_hooks
from cli.engine.instruments import INSTRUMENT_IDS
from tests.engine_executor_builders import (
    _NO_TXID,
    _OTHER_TXID,
    _TXID,
    _boundary,
    _cache_config,
    _deliver_external_event,
    _event,
    _executor,
    _executor_errors,
    _fill,
    _gate,
    _intent_entry,
    _kill_file,
    _pending_plan_entry,
    _reconnect,
    _record,
    _report,
    _restored_order,
    _submitted_row,
    _unaccepted_order,
)


@pytest.mark.parametrize("enabled", [True, False])
def test_the_restored_set_is_every_order_the_cache_holds_at_construction_only_with_the_cache_enabled(tmp_path, enabled):
    external = _resting_limit_order("OEXTRN-AAAAA-BBBBBB", venue_order_id="OEXTRN-AAAAA-BBBBBB", strategy_id=StrategyId("EXTERNAL"))
    client = StubClient(StubCache(open_orders=[_restored_order(), external]))

    ex = _executor(tmp_path, client=client, config=_cache_config(tmp_path, enabled))

    assert ex._restored == ({"O-restored": _TXID, "OEXTRN-AAAAA-BBBBBB": "OEXTRN-AAAAA-BBBBBB"} if enabled else {})


def test_a_restored_set_the_cache_cannot_read_leaves_every_row_to_the_venue_and_refuses_every_plan(tmp_path):
    class _Unreadable(StubCache):
        def orders(self, *, venue=None, strategy_id=None, **kwargs):
            raise RuntimeError("cache read failed")

    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-restored", reduce_only=True, when=earlier, venue_order_id=_TXID)
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-restored", add_filled_qty=0.0004)
    venue = _VenueOrders(_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0006"))
    with _executor_errors(level=logging.CRITICAL) as records:
        ex = _executor(
            tmp_path,
            client=StubClient(_Unreadable(open_orders=[_restored_order(filled=0.0008)])),
            gate=_gate(tmp_path, GateLevel.REDUCE_ONLY),
            venue_orders=venue,
            config=_cache_config(tmp_path),
        )

    assert ex._restored == {} and ex._reconciliation_refusal is not None
    assert [r.getMessage() for r in records] == [
        "the restored orders could not be read at start -- every ledgered row is read at the venue as a restored one, "
        "and every plan is refused until the engine is restarted"
    ]

    ex.on_timer(NOW)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["filled_qty"], venue.calls) == (pytest.approx(0.0006), [_boundary(earlier) - timedelta(hours=1)])


@pytest.mark.parametrize(
    "enabled, filled_qty, events",
    [(True, 0.0006, ["OrderAccepted", "reconciled"]), (False, 0.0004, ["OrderAccepted"])],
)
def test_the_startup_pass_asks_the_venue_over_a_restored_orders_cache_copy_and_the_report_wins(
    tmp_path, enabled, filled_qty, events
):
    """The Cache's copy is the previous process's view, 0.0004 filled, and the ledger agrees with it;
    the venue says 0.0006. With the cache enabled the venue is read and its figure repairs the row;
    without it the Cache's copy answers and the one read is the classification's."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-restored", reduce_only=True, when=earlier, venue_order_id=_TXID)
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-restored", add_filled_qty=0.0004)
    client = StubClient(StubCache(open_orders=[_restored_order(filled=0.0004)]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0006"))
    ex = _executor(
        tmp_path,
        client=client,
        gate=_gate(tmp_path, GateLevel.REDUCE_ONLY),
        venue_orders=venue,
        config=_cache_config(tmp_path, enabled),
    )

    ex.on_timer(NOW)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["filled_qty"], [e.get("type") or e.get("event") for e in row["events"]]) == (filled_qty, events)
    assert venue.calls == [(_boundary(earlier) if enabled else NOW) - timedelta(hours=1)]
    assert client.canceled == []  # a ledgered reducer, kept on both settings


def test_a_restored_order_the_venue_reports_closed_has_its_row_written_from_the_report_and_no_cancel_sent(tmp_path):
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-restored", reduce_only=False, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_restored_order()]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.FILLED, filled_qty="0.001"))
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex = _executor(
        tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, config=_cache_config(tmp_path)
    )

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], row["filled_qty"]) == ("filled", 0.001)
    assert client.canceled == [] and "O-restored" in ex._attached
    assert _intent_entry(tmp_path, 0, earlier)["outcome"] == "filled"
    assert metrics.orders == ["filled"]
    assert "restored order O-restored is filled at the venue -- its stale open copy stays in the Cache and no cancel is sent" in [
        r.getMessage() for r in records
    ]


def test_a_restored_orders_stale_open_copy_is_not_cancelled_at_a_later_restart_once_its_row_is_closed(tmp_path):
    """The restart after the one that wrote the row terminal: the row is among the window's closed
    rows, the Cache still lists the copy open, and the classification loop sends it no cancel."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-restored", reduce_only=False, when=earlier, venue_order_id=_TXID)
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-restored", state="filled", add_filled_qty=0.001)
    client = StubClient(StubCache(open_orders=[_restored_order()]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.FILLED, filled_qty="0.001"))
    ex = _executor(
        tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, config=_cache_config(tmp_path)
    )

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW)

    assert client.canceled == [] and venue.calls == [_boundary(earlier) - timedelta(hours=1)]
    assert "restored order O-restored is filled at the venue -- its stale open copy stays in the Cache and no cancel is sent" in [
        r.getMessage() for r in records
    ]
    assert not _kill_file(tmp_path).exists()


@pytest.mark.parametrize(
    "strategy_id, state, filled, status",
    [
        ("EXTERNAL", "filled", 0.001, OrderStatus.FILLED),
        ("EXTERNAL", "canceled", None, OrderStatus.CANCELED),
        (None, "canceled", None, OrderStatus.CANCELED),
    ],
    ids=["external-filled", "external-canceled-unfilled", "own-canceled-unfilled"],
)
def test_a_restored_copy_the_venue_holds_closed_is_sent_no_cancel_at_a_later_restart_whatever_its_id(
    tmp_path, strategy_id, state, filled, status
):
    earlier = NOW - timedelta(hours=4)
    cid = "O-restored" if strategy_id is None else _TXID
    _submitted_row(tmp_path, "O-restored", reduce_only=False, when=earlier, venue_order_id=_TXID)
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-restored", state=state, add_filled_qty=filled or 0.0)
    copy = _resting_limit_order(
        cid, venue_order_id=_TXID, strategy_id=_STUB_STRATEGY_ID if strategy_id is None else StrategyId(strategy_id)
    )
    client = StubClient(StubCache(open_orders=[copy]))
    venue = _VenueOrders(_report(_TXID, status, filled_qty=str(filled or 0)))
    ex = _executor(
        tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, config=_cache_config(tmp_path)
    )

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW)

    assert client.canceled == [] and venue.calls == [_boundary(earlier) - timedelta(hours=1)]
    assert f"restored order {cid} is {state} at the venue -- its stale open copy stays in the Cache and no cancel is sent" in [
        r.getMessage() for r in records
    ]
    assert not _kill_file(tmp_path).exists()


def test_a_restored_row_the_order_read_failed_for_stays_unread_and_the_next_restart_trips_nothing(tmp_path):
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-reducer", reduce_only=True, when=earlier, venue_order_id=_TXID)
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-reducer", add_filled_qty=0.0006)
    reads = (
        _VenueOrders(raises=RuntimeError("timed out")),
        _VenueOrders(_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0006")),
    )
    for restart, venue in enumerate(reads):
        client = StubClient(StubCache(open_orders=[_restored_order("O-reducer", filled=0.0008)]))
        ex = _executor(
            tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, config=_cache_config(tmp_path)
        )

        with _executor_errors(level=logging.CRITICAL):
            ex.on_timer(NOW + timedelta(minutes=restart))

        row = _record(tmp_path, earlier)["submitted"][0]
        reconciled = [e for e in row["events"] if e.get("event") == "reconciled"]
        assert (row["filled_qty"], reconciled, client.canceled) == (0.0006, [], []), restart
        assert "O-reducer" in ex._attached and not _kill_file(tmp_path).exists(), restart


def test_a_restored_row_without_a_txid_is_read_by_its_copys_txid_and_settled_from_the_report(tmp_path):
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-open", reduce_only=False, when=earlier)
    reads = []
    for restart in range(2):
        client = StubClient(StubCache(closed_orders=[_restored_order("O-open", filled=0.001)]))
        venue = _VenueOrders(_report(_TXID, OrderStatus.FILLED, filled_qty="0.001"))
        ex = _executor(
            tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, config=_cache_config(tmp_path)
        )

        ex.on_timer(NOW + timedelta(minutes=restart))

        row = _record(tmp_path, earlier)["submitted"][0]
        types = [e.get("type") or e.get("event") for e in row["events"]]
        assert (row["state"], row["filled_qty"], types) == ("filled", 0.001, ["reconciled"]), restart
        assert _intent_entry(tmp_path, 0, earlier)["outcome"] == "filled", restart
        assert client.canceled == [] and not _kill_file(tmp_path).exists(), restart
        reads.append(venue.calls)
    assert reads[0] == [_boundary(earlier) - timedelta(hours=1)]


def test_a_restored_row_with_no_txid_anywhere_is_marked_ambiguous_at_warning(tmp_path):
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-reducer", reduce_only=True, when=earlier)
    client = StubClient(StubCache(open_orders=[_unaccepted_order("O-reducer")]))
    venue = _VenueOrders()
    ex = _executor(
        tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, config=_cache_config(tmp_path)
    )

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW)

    row = _record(tmp_path, earlier)["submitted"][0]
    marks = [e["what"] for e in row["events"] if e.get("type") == "ambiguous"]
    # The one read is the classification's: no row carries a txid to ask the venue over.
    assert (row["state"], row["filled_qty"], marks, venue.calls) == ("ambiguous", 0.0, [_NO_TXID], [NOW - timedelta(hours=1)])
    line = f"ledgered order O-reducer matches no venue order -- {_NO_TXID}; its row is marked ambiguous"
    assert [r.levelname for r in records if r.getMessage() == line] == ["WARNING"]


@pytest.mark.parametrize("venue_order_id", [None, _TXID], ids=["the-copys-txid", "the-rows-txid"])
def test_a_restored_row_a_good_read_omits_is_marked_ambiguous_at_critical_and_never_repaired(tmp_path, venue_order_id):
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-reducer", reduce_only=True, when=earlier, venue_order_id=venue_order_id)
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-reducer", add_filled_qty=0.0006)
    client = StubClient(StubCache(open_orders=[_restored_order("O-reducer", filled=0.0008)]))
    venue = _VenueOrders()
    ex = _executor(
        tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, config=_cache_config(tmp_path)
    )

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW)

    row = _record(tmp_path, earlier)["submitted"][0]
    reconciled = [e for e in row["events"] if e.get("event") == "reconciled"]
    marks = [e["what"] for e in row["events"] if e.get("type") == "ambiguous"]
    what = f"the venue's order read has no order {_TXID}"
    assert (row["state"], row["filled_qty"], reconciled, marks) == ("ambiguous", 0.0006, [], [what])
    assert venue.calls == [_boundary(earlier) - timedelta(hours=1)]
    line = f"ledgered order O-reducer matches no venue order -- {what}; its row is marked ambiguous"
    assert [r.levelname for r in records if r.getMessage() == line] == ["CRITICAL"]
    assert client.canceled == [] and not _kill_file(tmp_path).exists()

    fill = _fill("O-reducer", 0.0001, venue_order_id=VenueOrderId(_TXID), trade_id="T-after")
    client.cache.order(ClientOrderId("O-reducer")).apply(fill)
    ex.on_order_event(fill)
    ex.on_timer(NOW + timedelta(seconds=5))

    assert len(venue.calls) == 1  # the re-read pass the fill armed leaves the marked row out


def test_a_restored_row_marked_under_its_copys_txid_is_left_out_of_the_re_read_pass(tmp_path):
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-reducer", reduce_only=True, when=earlier)
    copy = _restored_order("O-reducer")
    copy.apply(_event(OrderCanceled, client_order_id="O-reducer", reconciliation=True))
    client = StubClient(StubCache(closed_orders=[copy]))
    venue = _VenueOrders()
    ex = _executor(
        tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, config=_cache_config(tmp_path)
    )
    ex.on_timer(NOW)
    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], [e["what"] for e in row["events"] if e.get("type") == "ambiguous"]) == (
        "ambiguous",
        [f"the venue's order read has no order {_TXID}"],
    )

    _reconnect(ex)
    ex.on_timer(NOW + timedelta(seconds=5))

    assert len(venue.calls) == 1


def test_a_restored_copy_whose_row_is_closed_is_cancelled_when_the_venue_cannot_be_read(tmp_path):
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-restored", reduce_only=False, when=earlier, venue_order_id=_TXID)
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-restored", state="filled", add_filled_qty=0.001)
    copy = _resting_limit_order(_TXID, venue_order_id=_TXID, strategy_id=StrategyId("EXTERNAL"))
    client = StubClient(StubCache(open_orders=[copy]))
    venue = _VenueOrders(raises=RuntimeError("timed out"))
    ex = _executor(
        tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, config=_cache_config(tmp_path)
    )

    with _executor_errors(level=logging.WARNING):
        ex.on_timer(NOW)

    assert [str(cid) for cid in client.canceled] == [_TXID]


@pytest.mark.parametrize("reduce_only, canceled, line", [
    (False, ["O-restored"], "canceling restored order O-restored, partial -- the ledger does not carry it as a resting reducer"),
    (True, [], "adopted resting order O-restored is a ledgered reducer -- left resting and re-attached"),
])  # fmt: skip
def test_a_restored_opener_the_venue_reports_open_is_cancelled_by_the_pass_and_a_kept_reducer_is_not(
    tmp_path, reduce_only, canceled, line
):
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-restored", reduce_only=reduce_only, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_restored_order(filled=0.0004)]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0004"))
    ex = _executor(
        tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, config=_cache_config(tmp_path)
    )

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW)

    assert [str(cid) for cid in client.canceled] == canceled
    assert line in [r.getMessage() for r in records]
    assert _intent_entry(tmp_path, 0, earlier)["outcome"] == ("revoked" if canceled else "pending")


def test_a_finished_row_with_fills_is_read_at_the_venue_over_the_caches_closed_copy_with_the_cache_enabled(
    tmp_path, kill_trip_expected
):
    """The withdrawal check compared against the Cache's restored copy would compare the ledger with
    itself: the copy agrees with the row at 0.001, the venue says the order ended with 0.0006."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-finished", reduce_only=False, when=earlier, venue_order_id=_TXID)
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-finished", state="filled", add_filled_qty=0.001)
    cache = StubCache(closed_orders=[_closed_order("O-finished", OrderStatus.FILLED, filled_qty=0.001, venue_order_id=_TXID)])
    venue = _VenueOrders(_report(_TXID, OrderStatus.CANCELED, filled_qty="0.0006"))
    ex = _executor(
        tmp_path,
        client=StubClient(cache),
        gate=_gate(tmp_path, GateLevel.REDUCE_ONLY),
        venue_orders=venue,
        config=_cache_config(tmp_path),
    )

    ex.on_timer(NOW)

    assert venue.calls == [_boundary(earlier) - timedelta(hours=1)]
    assert _record(tmp_path, earlier)["submitted"][0]["events"][-1]["event"] == "withdrawn"
    assert (
        f"order O-finished (Kraken {_TXID}) shows 0.0006 filled at the venue, less than the 0.001"
        in _kill_file(tmp_path).read_text()
    )


def test_a_finished_row_the_caches_closed_copy_agrees_with_is_not_read_at_the_venue_without_the_cache(tmp_path):
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-finished", reduce_only=False, when=earlier, venue_order_id=_TXID)
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-finished", state="filled", add_filled_qty=0.001)
    cache = StubCache(closed_orders=[_closed_order("O-finished", OrderStatus.FILLED, filled_qty=0.001, venue_order_id=_TXID)])
    venue = _VenueOrders(_report(_TXID, OrderStatus.CANCELED, filled_qty="0.0006"))
    ex = _executor(tmp_path, client=StubClient(cache), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)

    ex.on_timer(NOW)

    assert venue.calls == [] and not _kill_file(tmp_path).exists()


def test_a_fill_on_a_restored_row_before_the_first_tick_lands_in_its_row_and_trips_nothing(tmp_path):
    """The attach at construction (spec 00120 D6): a restored order's fill can reach the own topic in
    the seconds between `on_start` and the first tick, where `_trip_on_fill` runs first and an order
    no row is attached for latches the kill switch. Attached at construction, under its own id and
    its txid, the fill takes the detached path -- the row's `fill` line with `credited` 0, no kill
    file, and the re-read pass armed for the repair."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-reducer", reduce_only=True, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_restored_order("O-reducer")]))
    ex = _executor(tmp_path, client=client, config=_cache_config(tmp_path))
    assert not ex._adopted and "O-reducer" in ex._attached and _TXID in ex._attached_by_venue

    fill = _fill("O-reducer", 0.0004, venue_order_id=VenueOrderId(_TXID), trade_id="T-early")
    client.cache.order(ClientOrderId("O-reducer")).apply(fill)
    with _executor_errors(level=logging.WARNING) as records:
        ex.on_order_event(fill)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["filled_qty"], row["state"]) == (0.0, "accepted")
    assert row["events"][-1]["event"] == "fill" and (row["events"][-1]["qty"], row["events"][-1]["credited"]) == (0.0004, 0.0)
    assert not _kill_file(tmp_path).exists() and ex._reread_tries == 3
    assert [r.getMessage() for r in records] == [
        "a fill on restored order O-reducer credits nothing until the venue is read -- the next restart is taken flat"
    ]


def test_a_restored_order_the_cache_holds_closed_is_read_at_the_venue_and_the_report_wins(tmp_path):
    """The restored set takes the Cache's closed copies too: a kept reducer's double-booked copy reads
    FILLED where the venue says partial (spec 00120 D7), and a set read from the open orders alone would
    trust exactly that copy. The row, repaired to 0.0007 by the previous process, stays there: the venue
    is read and its partial report is the figure, and the order Kraken still lists open is cancelled by
    its txid, the copy reading closed."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-reducer", reduce_only=True, when=earlier, venue_order_id=_TXID)
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-reducer", add_filled_qty=0.0007)
    client = StubClient(StubCache(closed_orders=[_restored_order("O-reducer", filled=0.001)]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0007"))
    cancel = _VenueCancel()
    ex = _executor(
        tmp_path,
        client=client,
        gate=_gate(tmp_path, GateLevel.REDUCE_ONLY),
        venue_orders=venue,
        venue_cancel=cancel,
        config=_cache_config(tmp_path),
    )
    assert client.cache.order(ClientOrderId("O-reducer")).status == OrderStatus.FILLED

    ex.on_timer(NOW)

    assert ex._restored == {"O-reducer": _TXID} and venue.calls == [_boundary(earlier) - timedelta(hours=1)]
    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], row["filled_qty"], [e.get("event") for e in row["events"] if e.get("event")]) == (
        "canceled",
        0.0007,
        ["recancelled"],
    )
    assert cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")] and client.canceled == []
    assert not _kill_file(tmp_path).exists() and "O-reducer" in ex._attached


def _closed_copy_executor(tmp_path, *, reduce_only=False, status=OrderStatus.ACCEPTED, cancel=None, level=GateLevel.REDUCE_ONLY):
    """A restored row, 0 filled, whose Cache copy a `trade` frame with no `order_qty` rewrote to its 0.0004
    filled, FILLED, and whose order Kraken reports in `status` at 0.0004 of 0.001."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-restored", reduce_only=reduce_only, when=earlier, venue_order_id=_TXID)
    copy = _restored_order("O-restored", filled=0.0004, quantity="0.0004")
    assert copy.status == OrderStatus.FILLED
    client = StubClient(StubCache(closed_orders=[copy]))
    venue = _VenueOrders(_report(_TXID, status, filled_qty="0.0004"))
    cancel = cancel if cancel is not None else _VenueCancel()
    ex = _executor(
        tmp_path,
        client=client,
        gate=_gate(tmp_path, level),
        venue_orders=venue,
        venue_cancel=cancel,
        config=_cache_config(tmp_path),
    )
    return ex, client, venue, cancel, earlier


@pytest.mark.parametrize("reduce_only, kind", [(False, "restored opener"), (True, "kept reducer")], ids=["opener", "kept-reducer"])
def test_a_restored_copy_the_library_closed_while_kraken_lists_the_order_open_is_cancelled_by_its_txid_and_the_re_read_pass_settles_it(
    tmp_path, reduce_only, kind
):
    ex, client, venue, cancel, earlier = _closed_copy_executor(tmp_path, reduce_only=reduce_only)

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], row["filled_qty"]) == ("canceled", 0.0004)
    assert [e.get("event") for e in row["events"] if e.get("event")] == ["reconciled", "recancelled"]
    assert cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")] and client.canceled == []
    assert [r.getMessage() for r in records if "by its txid" in r.getMessage()] == [
        f"cancelled O-restored (Kraken {_TXID}) at Kraken by its txid -- Kraken listed it open (ACCEPTED, 0.0004 of 0.001 "
        "filled) while the Cache reads it FILLED, which no cancel through the Cache reaches; its row reads canceled"
    ]
    assert [r.levelname for r in records if "by its txid" in r.getMessage()] == ["WARNING"]
    assert _intent_entry(tmp_path, 0, earlier)["outcome"] == "pending"

    venue.reports = [_report(_TXID, OrderStatus.CANCELED, filled_qty="0.0007")]
    ex._evaluate(NOW)  # the gate read armed, as the idle refresh reads it
    ex.on_timer(NOW + timedelta(seconds=5))

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], row["filled_qty"]) == ("canceled", pytest.approx(0.0007))
    assert [e.get("qty") for e in row["events"] if e.get("event") == "reconciled"] == [0.0004, pytest.approx(0.0003)]
    assert len(cancel.calls) == 1 and len(venue.calls) == 2
    entry = _intent_entry(tmp_path, 0, earlier)
    assert (entry["outcome"], entry["filled_qty"], entry["reasons"]) == (
        "revoked",
        pytest.approx(0.0007),
        [f"the {kind} ended partly filled"],
    )


@pytest.mark.parametrize("status", list(OrderStatus.variants()), ids=lambda s: s.name)
def test_a_restored_copy_the_library_closed_is_cancelled_by_its_txid_only_while_kraken_reports_the_order_open(tmp_path, status):
    ex, client, venue, cancel, earlier = _closed_copy_executor(tmp_path, status=status)

    with _executor_errors(level=logging.WARNING):
        ex.on_timer(NOW)

    row = _record(tmp_path, earlier)["submitted"][0]
    ended = status in executor_module._ADOPTED_TERMINAL_STATES
    assert cancel.calls == ([] if ended else [(_TXID, "BTC/EUR.KRAKEN")])
    assert row["state"] == (executor_module._ADOPTED_TERMINAL_STATES[status] if ended else "canceled")
    assert client.canceled == []


def test_a_startup_cancel_by_txid_kraken_refuses_names_the_hand_cancel_and_the_re_read_pass_books_krakens_record(tmp_path):
    """The remainder filled whole between the startup's read and its cancel, which Kraken then refuses: the
    row stays open at the read's figure until the re-read pass reads Kraken's closed record."""
    ex, client, venue, cancel, earlier = _closed_copy_executor(
        tmp_path, cancel=_VenueCancel(raises=RuntimeError("EOrder:Unknown order"))
    )

    with _executor_errors(level=logging.CRITICAL) as records:
        ex.on_timer(NOW)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], row["filled_qty"]) == ("accepted", 0.0004)
    assert [r.getMessage() for r in records] == [
        f"the startup pass's cancel of O-restored (Kraken {_TXID}) raised or was refused -- Kraken lists it open while the "
        "Cache reads it FILLED, so it may still rest at Kraken: cancel it by hand on Kraken's open-orders page"
    ]

    venue.reports = [_report(_TXID, OrderStatus.FILLED, filled_qty="0.001")]
    ex._evaluate(NOW)  # the gate read armed, as the idle refresh reads it
    ex.on_timer(NOW + timedelta(seconds=5))

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], row["filled_qty"]) == ("filled", pytest.approx(0.001))
    assert len(venue.calls) == 2 and len(cancel.calls) == 1
    assert _intent_entry(tmp_path, 0, earlier)["outcome"] == "filled"


def test_the_re_read_pass_sends_no_second_cancel_for_a_closed_copy_kraken_still_lists_open(tmp_path):
    """The startup's cancel returned and Kraken still lists the order open, `{"count": 0}`'s shape: the
    re-read pass reads it and settles the row's intent, and sends no cancel of its own."""
    ex, client, venue, cancel, earlier = _closed_copy_executor(tmp_path)
    with _executor_errors(level=logging.WARNING):
        ex.on_timer(NOW)

    ex._evaluate(NOW)
    ex.on_timer(NOW + timedelta(seconds=5))

    assert len(cancel.calls) == 1 and len(venue.calls) == 2
    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], row["filled_qty"]) == ("canceled", 0.0004)
    assert _intent_entry(tmp_path, 0, earlier)["outcome"] == "revoked"


@pytest.mark.parametrize("level", [GateLevel.NONE, GateLevel.REDUCE_ONLY, GateLevel.FULL])
def test_the_startup_pass_cancels_a_closed_copys_order_by_its_txid_whatever_the_gates_level(tmp_path, level):
    ex, client, venue, cancel, earlier = _closed_copy_executor(tmp_path, level=level)

    with _executor_errors(level=logging.WARNING):
        ex.on_timer(NOW)

    assert cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")] and client.canceled == []
    assert _record(tmp_path, earlier)["submitted"][0]["state"] == "canceled"


def test_a_startup_cancel_by_txid_whose_row_cannot_be_journaled_arms_the_re_read_pass_all_the_same(tmp_path, monkeypatch):
    ex, client, venue, cancel, earlier = _closed_copy_executor(tmp_path)
    write = executor_module.update_submitted_row

    def _refuse_the_cancel(*args, state=None, **kwargs):
        if state == "canceled":
            raise OSError("read-only file system")
        return write(*args, state=state, **kwargs)

    monkeypatch.setattr(executor_module, "update_submitted_row", _refuse_the_cancel)
    with _executor_errors(level=logging.CRITICAL) as records:
        ex.on_timer(NOW)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], row["filled_qty"]) == ("accepted", 0.0004)
    assert [r.getMessage() for r in records] == [
        f"the re-cancel of O-restored (Kraken {_TXID}) could not be journaled -- its row keeps the state it has"
    ]
    assert cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")] and "O-restored" in ex._restored_fills

    monkeypatch.setattr(executor_module, "update_submitted_row", write)
    venue.reports = [_report(_TXID, OrderStatus.CANCELED, filled_qty="0.0007")]
    ex._evaluate(NOW)  # the gate read armed, as the idle refresh reads it
    ex.on_timer(NOW + timedelta(seconds=5))

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], row["filled_qty"]) == ("canceled", pytest.approx(0.0007))
    assert len(cancel.calls) == 1 and len(venue.calls) == 2
    assert _intent_entry(tmp_path, 0, earlier)["outcome"] == "revoked"


def test_a_closed_cache_order_kraken_lists_open_is_not_cancelled_by_its_txid_with_the_cache_disabled(tmp_path):
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-closed", reduce_only=False, when=earlier, venue_order_id=_TXID)
    # A row the Cache does not hold, so the venue is read and the closed order's open report reaches the sweep:
    # without the cache a row the Cache answers for is never read at the venue.
    _submitted_row(tmp_path, "O-uncached", reduce_only=False, when=earlier, index=1, venue_order_id=_OTHER_TXID)
    copy = _restored_order("O-closed", filled=0.0004, quantity="0.0004")
    assert copy.status == OrderStatus.FILLED
    client = StubClient(StubCache(closed_orders=[copy]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED, filled_qty="0.0004"), _report(_OTHER_TXID, OrderStatus.CANCELED))
    cancel = _VenueCancel()
    ex = _executor(
        tmp_path,
        client=client,
        gate=_gate(tmp_path, GateLevel.REDUCE_ONLY),
        venue_orders=venue,
        venue_cancel=cancel,
        config=_cache_config(tmp_path, enabled=False),
    )

    with _executor_errors(level=logging.WARNING):
        ex.on_timer(NOW)

    assert ex._restored == {} and len(venue.calls) == 1
    assert cancel.calls == [] and client.canceled == []


def test_a_restored_external_copy_of_a_kept_reducer_credits_its_fills_nothing_and_the_pass_repairs_the_row(tmp_path):
    """The store persists the EXTERNAL copy a previous process adopted by its txid and restores it with
    that process's fills, the library state a restored own order has and the same double booking on a
    trade frame: the copy is in the restored set under its txid, the venue answers for it, its fills
    credit the row nothing, and the re-read pass repairs the row from the venue's figure."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-reducer", reduce_only=True, when=earlier, venue_order_id=_TXID)
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-reducer", add_filled_qty=0.0004)
    copy = _resting_limit_order(_TXID, venue_order_id=_TXID, strategy_id=StrategyId("EXTERNAL"))
    copy.apply(_fill(_TXID, 0.0004, venue_order_id=VenueOrderId(_TXID), trade_id="T-before", strategy_id=StrategyId("EXTERNAL")))
    client = StubClient(StubCache(open_orders=[copy]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0004"))
    ex = _executor(
        tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, config=_cache_config(tmp_path)
    )

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW)

    assert ex._restored == {_TXID: _TXID} and venue.calls == [_boundary(earlier) - timedelta(hours=1)]
    assert client.canceled == [] and f"adopted resting order {_TXID} is a ledgered reducer -- left resting and re-attached" in [
        r.getMessage() for r in records
    ]
    for trade_id in ("T-inferred", "T-frame"):
        fill = _fill(_TXID, 0.0003, venue_order_id=VenueOrderId(_TXID), trade_id=trade_id, strategy_id=StrategyId("EXTERNAL"))
        _deliver_external_event(ex, client, fill)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["filled_qty"], row["state"]) == (0.0004, "accepted") and not _kill_file(tmp_path).exists()
    assert [(e["qty"], e.get("credited")) for e in row["events"] if e.get("event") == "fill"] == [(0.0003, 0.0), (0.0003, 0.0)]

    venue.reports = [_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0007")]
    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW + timedelta(seconds=5))

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["filled_qty"], row["state"], row["events"][-1]["event"]) == (0.0007, "accepted", "reconciled")
    assert "the re-read pass reads 1 restored row(s) with a fill since its last read against the venue" in [
        r.getMessage() for r in records
    ]
    assert _intent_entry(tmp_path, 0, earlier)["outcome"] == "pending" and len(venue.calls) == 2


def _kept_reducer(tmp_path, venue, *, reduce_only=True, client_type=None):
    """A restored reducer the startup pass keeps: its row, its pending intent, the Cache's copy under
    this engine's own id, and the pass run against `venue`'s first report. With `reduce_only` False
    and a `client_type` whose cancel raises, it is a restored opener the pass could not cancel."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-reducer", reduce_only=reduce_only, when=earlier, venue_order_id=_TXID)
    client = (client_type or StubClient)(StubCache(open_orders=[_restored_order("O-reducer")]))
    ex = _executor(
        tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, config=_cache_config(tmp_path)
    )
    ex.on_timer(NOW)
    assert client.canceled == [] and ex._restored == {"O-reducer": _TXID}
    return ex, client, earlier


def test_a_fill_on_a_restored_row_credits_nothing_and_the_re_read_pass_repairs_the_row_from_the_venue(tmp_path):
    """D8's credit rule and the pass that follows it: the frame's fill lands in the row as the stream's
    record with `credited` 0, the row's quantity waits for the venue's cumulative figure, and the
    pass reads it on the next tick with nothing in flight; the completing repair writes the row
    `filled`, counts it, and writes the kept reducer's intent."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    ex, client, earlier = _kept_reducer(tmp_path, venue)
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    order = client.cache.order(ClientOrderId("O-reducer"))

    fill = _fill("O-reducer", 0.0004, venue_order_id=VenueOrderId(_TXID), trade_id="T-2")
    order.apply(fill)
    with _executor_errors(level=logging.WARNING) as records:
        ex.on_order_event(fill)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["filled_qty"], row["state"]) == (0.0, "accepted")
    assert row["events"][-1]["event"] == "fill" and (row["events"][-1]["qty"], row["events"][-1]["credited"]) == (0.0004, 0.0)
    assert not _kill_file(tmp_path).exists() and ex._reread_tries == 3
    assert [r.getMessage() for r in records] == [
        "a fill on restored order O-reducer credits nothing until the venue is read -- the next restart is taken flat"
    ]

    venue.reports = [_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0004")]
    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW + timedelta(seconds=5))

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["filled_qty"], row["state"], row["events"][-1]["event"]) == (0.0004, "accepted", "reconciled")
    assert len(venue.calls) == 2 and _intent_entry(tmp_path, 0, earlier)["outcome"] == "pending"
    assert [r.getMessage() for r in records][:1] == [
        "the re-read pass reads 1 restored row(s) with a fill since its last read against the venue"
    ]

    last = _fill("O-reducer", 0.0006, venue_order_id=VenueOrderId(_TXID), trade_id="T-3")
    order.apply(last)
    ex.on_order_event(last)
    venue.reports = [_report(_TXID, OrderStatus.FILLED, filled_qty="0.001")]
    ex.on_timer(NOW + timedelta(seconds=10))

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["filled_qty"], row["state"]) == (0.001, "filled")
    entry = _intent_entry(tmp_path, 0, earlier)
    assert (entry["outcome"], entry["filled_qty"]) == ("filled", 0.001)
    assert metrics.orders == ["filled"] and len(venue.calls) == 3


@pytest.mark.parametrize(
    "reduce_only, reconciliation, state, outcome, reasons",
    [
        (True, False, "canceled", "revoked", ["the kept reducer ended without filling"]),
        (True, True, "ambiguous", "pending", []),
        (False, False, "canceled", "revoked", ["the restored opener ended without filling"]),
    ],
    ids=["kept-reducer", "kept-reducer-minted", "opener-whose-cancel-raised"],
)
def test_a_terminal_on_a_restored_kept_reducer_writes_the_venues_state_and_its_intent(
    tmp_path, reduce_only, reconciliation, state, outcome, reasons
):
    """The own topic's detached path makes the external path's writes for a restored row: the venue's
    cancel closes the row and writes the intent, a minted one reads ambiguous and leaves the intent for
    the pass that settles the row."""

    class _CancelRaises(StubClient):
        def cancel_order(self, client_order_id):
            raise RuntimeError("the cancel could not be sent")

    ex, client, earlier = _kept_reducer(
        tmp_path,
        _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED)),
        reduce_only=reduce_only,
        client_type=None if reduce_only else _CancelRaises,
    )
    canceled = _event(OrderCanceled, client_order_id="O-reducer", reconciliation=reconciliation)
    client.cache.order(ClientOrderId("O-reducer")).apply(canceled)

    ex.on_order_event(canceled)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["state"] == state and row["events"][-1]["type"] == "OrderCanceled"
    entry = _intent_entry(tmp_path, 0, earlier)
    assert (entry["outcome"], entry["reasons"]) == (outcome, reasons)


def test_a_restored_rows_intent_writes_its_end_to_the_log_as_a_running_plans_intent_does(tmp_path):
    ex, client, earlier = _kept_reducer(tmp_path, _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED)))
    canceled = _event(OrderCanceled, client_order_id="O-reducer", reconciliation=False)
    client.cache.order(ClientOrderId("O-reducer")).apply(canceled)

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_order_event(canceled)

    assert _intent_entry(tmp_path, 0, earlier)["outcome"] == "revoked"
    assert [(r.levelname, r.getMessage()) for r in records] == [
        ("WARNING", "intent 0 of plan p-before-the-restart (BTC/EUR) ended revoked ['the kept reducer ended without filling']")
    ]


@pytest.mark.parametrize("minted", [False, True], ids=["venue-ack", "minted-terminal"])
@pytest.mark.parametrize("reduce_only", [True, False], ids=["kept-reducer", "cancelled-opener"])
def test_a_fill_then_a_terminal_on_a_restored_row_before_the_next_tick_is_repaired_by_the_pass(tmp_path, reduce_only, minted):
    """D7's race on the event path: a restored row takes a fill, credited nothing, and a terminal
    closes it before the re-read pass runs -- the venue's cancel ack, or one the library flagged
    `reconciliation`, which the row reads `ambiguous`. The pass reads the row either way, names it
    among the restored rows with a fill, and repairs it to the
    venue's figure; a kept reducer's intent is written then, at the repaired quantity, never at the
    terminal's credit-0 figure, and a cancelled opener's the startup sweep already wrote."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-restored", reduce_only=reduce_only, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_restored_order()]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    ex = _executor(
        tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, config=_cache_config(tmp_path)
    )
    ex.on_timer(NOW)
    assert [str(cid) for cid in client.canceled] == ([] if reduce_only else ["O-restored"])
    order = client.cache.order(ClientOrderId("O-restored"))

    fill = _fill("O-restored", 0.0004, venue_order_id=VenueOrderId(_TXID), trade_id="T-race")
    order.apply(fill)
    ex.on_order_event(fill)
    canceled = _event(OrderCanceled, client_order_id="O-restored", reconciliation=minted)
    order.apply(canceled)
    ex.on_order_event(canceled)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], row["filled_qty"]) == ("ambiguous" if minted else "canceled", 0.0)
    assert _intent_entry(tmp_path, 0, earlier)["outcome"] == ("pending" if reduce_only else "revoked")

    venue.reports = [_report(_TXID, OrderStatus.CANCELED, filled_qty="0.0004")]
    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW + timedelta(seconds=5))

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], row["filled_qty"], row["events"][-1]["event"]) == ("canceled", 0.0004, "reconciled")
    assert [r.getMessage() for r in records if r.getMessage().startswith("the re-read pass reads")] == [
        "the re-read pass reads 1 restored row(s) with a fill since its last read against the venue"
    ]
    entry = _intent_entry(tmp_path, 0, earlier)
    assert (entry["outcome"], entry["filled_qty"]) == ("revoked", 0.0004 if reduce_only else 0.0)
    assert entry["reasons"] == (
        ["the kept reducer ended partly filled"] if reduce_only else ["the engine restarted while the intent was in flight"]
    )
    assert ex._restored_fills == set() and len(venue.calls) == 2


def test_a_minted_terminal_on_a_restored_kept_reducer_the_venue_holds_open_is_re_cancelled_and_its_intent_written(tmp_path):
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-reducer", reduce_only=True, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_restored_order("O-reducer")]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex = _executor(
        tmp_path,
        client=client,
        gate=_gate(tmp_path, GateLevel.REDUCE_ONLY),
        venue_orders=venue,
        venue_cancel=cancel,
        config=_cache_config(tmp_path),
    )
    ex.on_timer(NOW)
    order = client.cache.order(ClientOrderId("O-reducer"))
    fill = _fill("O-reducer", 0.0004, venue_order_id=VenueOrderId(_TXID), trade_id="T-race")
    order.apply(fill)
    ex.on_order_event(fill)
    canceled = _event(OrderCanceled, client_order_id="O-reducer", reconciliation=True)
    order.apply(canceled)
    ex.on_order_event(canceled)
    assert _record(tmp_path, earlier)["submitted"][0]["state"] == "ambiguous"
    assert _intent_entry(tmp_path, 0, earlier)["outcome"] == "pending"

    venue.reports = [_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0004")]
    with _executor_errors(level=logging.WARNING):
        ex.on_timer(NOW + timedelta(seconds=5))

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], row["filled_qty"], row["events"][-1]["event"]) == ("canceled", 0.0004, "recancelled")
    assert [venue_order_id for venue_order_id, _ in cancel.calls] == [_TXID]
    entry = _intent_entry(tmp_path, 0, earlier)
    assert (entry["outcome"], entry["filled_qty"]) == ("revoked", 0.0004)


@pytest.mark.parametrize("raised", [False, True], ids=["marked-by-a-good-read", "its-reconcile-raised"])
def test_a_restored_row_the_re_read_pass_could_not_repair_stays_among_the_rows_a_fill_reached(tmp_path, raised):
    class _OrderReadRaises(StubCache):
        raises = False

        def order(self, client_order_id):
            if self.raises:
                raise RuntimeError("cache read failed")
            return super().order(client_order_id)

    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-reducer", reduce_only=True, when=earlier, venue_order_id=_TXID)
    cache = _OrderReadRaises(open_orders=[_restored_order("O-reducer")])
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    ex = _executor(
        tmp_path,
        client=StubClient(cache),
        gate=_gate(tmp_path, GateLevel.REDUCE_ONLY),
        venue_orders=venue,
        config=_cache_config(tmp_path),
    )
    ex.on_timer(NOW)

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_order_event(_fill("O-reducer", 0.0004, venue_order_id=VenueOrderId(_TXID), trade_id="T-1"))
        venue.reports = [_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0004")] if raised else []
        cache.raises = raised
        ex.on_timer(NOW + timedelta(seconds=5))
        cache.raises = False
        if raised:
            _reconnect(ex)
            ex.on_timer(NOW + timedelta(seconds=10))
        else:
            ex.on_order_event(_fill("O-reducer", 0.0001, venue_order_id=VenueOrderId(_TXID), trade_id="T-2"))

    row = _record(tmp_path, earlier)["submitted"][0]
    assert [r.getMessage() for r in records if "credits nothing" in r.getMessage()] == [
        "a fill on restored order O-reducer credits nothing until the venue is read -- the next restart is taken flat"
    ]
    assert (row["state"], row["filled_qty"], len(venue.calls)) == (
        ("accepted", pytest.approx(0.0004), 3) if raised else ("ambiguous", 0.0, 2)
    )


def test_realized_pnl_takes_the_caches_realizations_at_construction_as_a_baseline(tmp_path):
    """A restored closed position carries a previous run's realization; the gauge reads this
    process's own from the baseline read at construction."""
    client = StubClient()
    client.cache.close_position("BTC/EUR", Money(5.0, Currency.from_str("EUR")))
    ex = _executor(tmp_path, client=client, config=_cache_config(tmp_path))
    ex._traded.add(InstrumentId.from_str(INSTRUMENT_IDS["BTC/EUR"]))

    assert ex._realized_eur() == 0.0
    client.cache.close_position("BTC/EUR", Money(-1.5, Currency.from_str("EUR")))
    assert ex._realized_eur() == pytest.approx(-1.5)
