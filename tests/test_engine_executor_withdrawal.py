"""The venue withdrawing a fill from an order this engine already closed, and the withdrawal check's second source, the
venue's trade history.

Its tests reach `cli/config.py`, `cli/engine/journal.py`, `cli/engine/node.py`, `cli/engine/tracking.py` and
`cli/engine/venue.py` through `tests/engine_executor_builders.py` and the doubles of `tests/test_engine_executor.py`;
each is named here so `infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import logging
from datetime import timedelta

import pytest
from nautilus_trader.core import UUID4
from nautilus_trader.model import (
    AccountId,
    ClientOrderId,
    Currency,
    InstrumentId,
    LimitOrder,
    LiquiditySide,
    OrderAccepted,
    OrderCanceled,
    OrderExpired,
    OrderFilled,
    OrderFillVoided,
    OrderRejected,
    OrderSide,
    OrderStatus,
    OrderType,
    Price,
    Quantity,
    StrategyId,
    Symbol,
    TimeInForce,
    TradeId,
    TraderId,
    VenueOrderId,
)
from test_engine_executor import (
    _ACCOUNT_ID,
    _STUB_STRATEGY_ID,
    _TRADER_ID,
    NOW,
    RecordingMetrics,
    StubCache,
    StubClient,
    _closed_order,
    _resting_limit_order,
    _venue_order_id,
    _VenueCancel,
    _VenueFills,
    _VenueOrders,
)

import cli.engine.execledger as execledger_module
import cli.engine.executor as executor_module
from cli.engine.execgate import GateLevel
from cli.engine.execledger import update_submitted_row
from cli.engine.executor import set_executor_hooks
from cli.engine.instruments import INSTRUMENT_IDS
from tests.engine_executor_builders import (
    _EXTERNAL,
    _TXID,
    _boundary,
    _cache_config,
    _executor,
    _executor_errors,
    _fill,
    _fill_report,
    _gate,
    _kill_file,
    _price,
    _quantity,
    _reconciling_executor,
    _record,
    _report,
    _submitted_row,
)

# --- D16: the venue withdrawing a fill from an order this engine already closed (spec 00100) -----


_FINISHED_QTY = 0.001


def _finished_row_executor(tmp_path, *, withdrawn):
    """A row a previous process CLOSED on `_FINISHED_QTY`, plus the venue order left behind for it,
    with the venue's own fill withdrawal applied or without.

    The order is a REAL `LimitOrder` driven through the library's own events, because only the state
    machine can say what a withdrawal does to one: `OrderFillVoided` lands `OrderStatus.VOIDED` with
    `filled_qty` back at zero, while the arm that skips it stays `FILLED` at the full quantity. The
    event carries `reconciliation=True`, the only shape the framework mints.

    THE PAIR IS THE FIXTURE: both arms are closed and identical on disk, and differ in exactly the
    quantity the sweep compares -- an order the withdrawal does not move would pass under either
    behaviour and prove nothing."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-finished", reduce_only=True, when=earlier)
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-finished", state="filled", add_filled_qty=_FINISHED_QTY)
    order = _resting_limit_order("O-finished", quantity=f"{_FINISHED_QTY:.8f}")
    order.apply(_fill("O-finished", _FINISHED_QTY))
    assert order.status == OrderStatus.FILLED and float(order.filled_qty) == _FINISHED_QTY
    if withdrawn:
        order.apply(_fill_voided("O-finished", _FINISHED_QTY))
        assert order.status == OrderStatus.VOIDED and float(order.filled_qty) == 0.0
    client = StubClient(StubCache(closed_orders=[order]))
    return _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY)), client, earlier


def _fill_voided(client_order_id, qty, *, trade_id="T-1"):
    """The library's own `OrderFillVoided` for a fill `_fill` produced, in the shape the framework's
    reconciliation mints: `reconciliation=True`, the ORIGINAL fill's trade id (a void references the
    trade it undoes, unlike a synthesized fill, which mints one), and a `correction_id` naming the
    report it came from."""
    return OrderFillVoided(
        _TRADER_ID, _STUB_STRATEGY_ID, InstrumentId.from_str(INSTRUMENT_IDS["BTC/EUR"]), ClientOrderId(client_order_id),
        _venue_order_id(client_order_id), _ACCOUNT_ID, f"reconciliation-R-1-{trade_id}", TradeId(trade_id), _quantity(qty),
        OrderSide.BUY, OrderType.LIMIT, _price(30000.0), Currency.from_str("EUR"), LiquiditySide.MAKER,
        UUID4(), 0, 0, True,
    )  # fmt: skip


def test_a_withdrawn_fill_on_a_row_this_engine_closed_latches_the_kill_switch(tmp_path, kill_trip_expected):
    """The one correction that lands on a FINISHED order, which `open_submitted_rows` cannot show
    anyone: the venue reports the order filled for less than the quantity this engine recorded,
    published and sized against.

    The engine never sees the withdrawal as an event -- the library applies it during the node's
    startup reconciliation, before any handler is subscribed -- so the venue order's own lowered
    `filled_qty` is the whole signal. NOTHING is reversed: the ledger records what the venue reported
    when it reported it, and a row silently corrected to match would no longer show that the two
    figures ever disagreed."""
    ex, client, earlier = _finished_row_executor(tmp_path, withdrawn=True)
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)

    ex.on_timer(NOW)

    assert (
        _kill_file(tmp_path)
        .read_text()
        .endswith("order O-finished shows 0 filled at the venue, less than the 0.001 this engine recorded and closed it on\n")
    )
    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["state"] == "filled"  # never demoted: the fills that completed it were reported and counted
    assert row["filled_qty"] == _FINISHED_QTY  # and never subtracted
    assert row["events"] == [{"event": "withdrawn", "at": NOW.isoformat(), "qty": -_FINISHED_QTY, "venue_filled_qty": 0.0}]
    assert "O-finished" not in ex._attached  # a finished row is not re-attached by this sweep
    assert metrics.orders == []  # the outcome counters are never retracted, and none is added
    assert client.canceled == []  # nothing was resting to pull


def test_a_finished_row_the_venue_still_agrees_with_is_swept_silently(tmp_path):
    """The true positive: the same closed row and the same completed order, the withdrawal alone
    removed. A sweep that latched on every finished row -- or on the mere fact that a row is closed --
    would pass the test above and kill the engine at every boot after any order ever filled."""
    ex, client, earlier = _finished_row_executor(tmp_path, withdrawn=False)
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)

    ex.on_timer(NOW)

    assert not _kill_file(tmp_path).exists()
    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["state"] == "filled"
    assert row["filled_qty"] == _FINISHED_QTY
    assert row["events"] == []
    assert metrics.orders == []
    assert client.canceled == []


def test_a_ledger_the_finished_row_sweep_cannot_write_still_latches_the_kill_switch(tmp_path, monkeypatch, kill_trip_expected):
    """The journal write stands IN FRONT of the trip, so a read-only journal must not be able to
    swallow the latch -- `_record_trip_fill`'s ruling, on this path. Guard-proving: the failure is
    constructed, and WHICH log line fired is read rather than merely that one did."""
    ex, _client, _earlier = _finished_row_executor(tmp_path, withdrawn=True)

    def _raise(*args, **kwargs):
        raise OSError("read-only file system")

    monkeypatch.setattr(executor_module, "update_submitted_row", _raise)
    with _executor_errors() as records:
        ex.on_timer(NOW)

    assert "the withdrawal on finished row O-finished could not be journaled" in [r.getMessage() for r in records]
    assert _kill_file(tmp_path).exists()


def _limit_orders_by_status():
    """One REAL `LimitOrder` per `OrderStatus` the library defines, driven there by the library's own
    events, plus the refusals for the statuses this order type cannot wear. `LimitOrder` is the class
    this engine's orders are and the only one the startup pass adopts. Returns `(reached, refused)`:
    requested status -> the order wearing it, and requested status -> the exception the library raised
    refusing to put it there. Built inside a function so the extra library imports are paid only by
    the test that needs them."""
    from nautilus_trader.model import (
        OrderDenied,
        OrderEmulated,
        OrderPendingCancel,
        OrderPendingUpdate,
        OrderReleased,
        OrderSubmitted,
        OrderTriggered,
        Venue,
    )

    head = (TraderId("TESTER-001"), StrategyId("S-1"), InstrumentId(Symbol("BTC/EUR"), Venue("KRAKEN")), ClientOrderId("O-1"))
    account, venue_order_id = AccountId("KRAKEN-001"), VenueOrderId("V-1")
    price, eur = Price.from_str("100.0"), Currency.from_str("EUR")

    def order():
        return LimitOrder(*head, OrderSide.BUY, Quantity.from_str("1.0"), price, TimeInForce.GTC, False, False, False, UUID4(), 0)

    def event(cls, *middle, reconciliation=None):
        # The three-field tail every order event carries, and the `reconciliation` flag the ones
        # published by the venue leg carry after it.
        tail = (UUID4(), 0, 0) if reconciliation is None else (UUID4(), 0, 0, reconciliation)
        return cls(*head, *middle, *tail)

    def fill(qty):
        return OrderFilled(
            *head,
            venue_order_id,
            account,
            TradeId(f"T-{qty}"),
            OrderSide.BUY,
            OrderType.LIMIT,
            Quantity.from_str(qty),
            price,
            eur,
            LiquiditySide.MAKER,
            UUID4(),
            0,
            0,
            False,
        )

    resting = [lambda: event(OrderSubmitted, account), lambda: event(OrderAccepted, venue_order_id, account, reconciliation=False)]
    paths = {
        OrderStatus.INITIALIZED: [],
        OrderStatus.DENIED: [lambda: event(OrderDenied, "the risk engine said no")],
        OrderStatus.EMULATED: [lambda: event(OrderEmulated)],
        OrderStatus.RELEASED: [lambda: event(OrderEmulated), lambda: event(OrderReleased, price)],
        OrderStatus.SUBMITTED: resting[:1],
        OrderStatus.ACCEPTED: resting,
        OrderStatus.REJECTED: [*resting[:1], lambda: event(OrderRejected, account, "insufficient funds", reconciliation=False)],
        OrderStatus.CANCELED: [*resting, lambda: event(OrderCanceled, reconciliation=False)],
        OrderStatus.EXPIRED: [*resting, lambda: event(OrderExpired, reconciliation=False)],
        OrderStatus.TRIGGERED: [*resting, lambda: event(OrderTriggered, reconciliation=False)],
        OrderStatus.PENDING_UPDATE: [*resting, lambda: event(OrderPendingUpdate, account, reconciliation=False)],
        OrderStatus.PENDING_CANCEL: [*resting, lambda: event(OrderPendingCancel, account, reconciliation=False)],
        OrderStatus.PARTIALLY_FILLED: [*resting, lambda: fill("0.4")],
        OrderStatus.FILLED: [*resting, lambda: fill("1.0")],
        OrderStatus.VOIDED: [
            *resting,
            lambda: fill("1.0"),
            lambda: OrderFillVoided(
                *head,
                venue_order_id,
                account,
                "C-1",
                TradeId("T-1.0"),
                Quantity.from_str("1.0"),
                OrderSide.BUY,
                OrderType.LIMIT,
                price,
                eur,
                LiquiditySide.MAKER,
                UUID4(),
                0,
                0,
                False,
            ),
        ],
    }

    reached, refused = {}, {}
    for status, steps in paths.items():
        subject = order()
        try:
            for step in steps:
                subject.apply(step())
        except Exception as exc:
            refused[status] = exc
            continue
        reached[status] = subject
    return reached, refused


def test_the_terminal_state_map_is_total_over_the_librarys_own_closed_statuses():
    """The ONE map both row-state paths write through -- the startup reconciliation and the live
    external stream -- covers every closed status the installed library defines.

    Totality against the library rather than against a hand-written list: a status the map does not
    carry leaves a closed order's row open forever, and the failure is silent. It is also why the
    live path reads the order's status rather than the event's class name -- a name is an open string
    space over which no totality statement is expressible.

    `TRIGGERED` is the one status outside the domain, and it costs the proof nothing: a limit order
    has no trigger, and the rows this pass adopts are this engine's own limit orders."""
    reached, refused = _limit_orders_by_status()

    assert set(reached) | set(refused) == set(OrderStatus.variants())
    assert set(refused) == {OrderStatus.TRIGGERED}
    for status, exc in refused.items():
        assert isinstance(exc, RuntimeError) and "Invalid event for order type" in str(exc), f"{status}: {exc!r}"
    for status, subject in reached.items():
        assert subject.status == status, f"the path for {status} landed on {subject.status}"

    closed = {status for status, subject in reached.items() if subject.is_closed}
    assert len(closed) >= 5

    assert set(executor_module._ADOPTED_TERMINAL_STATES) == closed
    assert set(executor_module._ADOPTED_TERMINAL_STATES.values()) <= execledger_module._ROW_STATES


def test_a_repair_then_an_external_fill_for_the_remainder_completes_the_row_exactly_once(tmp_path):
    """Spec 00098's D7 meeting D1, the sequence where a mis-mirror costs money: the sweep repairs the
    down-window partial and the subscription delivers the remainder, so the row must read the full
    ledgered quantity, state `filled`, counted once, with no trip. Unmirrored, the repair never moves
    the trip base and the completion never fires; double-mirrored, this fill overshoots and
    false-kills."""
    ex, _client, earlier = _reconciling_executor(tmp_path, venue_filled=0.0004)
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex.on_timer(NOW)
    assert metrics.orders == []  # 0.0004 of 0.001: nothing completed yet

    ex.on_external_order_event(_fill("O-attached", 0.0006))

    assert not _kill_file(tmp_path).exists()
    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["filled_qty"] == pytest.approx(0.001)
    assert row["state"] == "filled"
    assert [e.get("event") for e in row["events"]] == ["reconciled", "fill"]
    assert metrics.orders == ["filled"]


def test_a_later_fill_on_a_row_a_repair_completed_trips_the_overfill_arm(tmp_path, kill_trip_expected):
    """The mirror of the sequence above, and what proves the repair moved the TRIP BASE rather than
    merely a stored number: once the sweep has completed the row, the next fill is an overfill and
    must latch. Without the mirror this fill would read as the row's first 0.0002 and pass."""
    ex, _client, earlier = _reconciling_executor(tmp_path, venue_filled=0.001)
    ex.on_timer(NOW)
    assert not _kill_file(tmp_path).exists()

    ex.on_external_order_event(_fill("O-attached", 0.0002))

    assert _kill_file(tmp_path).exists()
    row = _record(tmp_path, earlier)["submitted"][0]
    assert [e.get("event") for e in row["events"]] == ["reconciled", "fill"]  # the tripping fill is recorded
    assert row["filled_qty"] == pytest.approx(0.0012)


def test_a_repair_that_cannot_be_journaled_still_leaves_the_resting_opener_canceled(tmp_path, monkeypatch):
    """The sweep introduces raising calls the pass never had, and `_adopted` is set before it -- so
    an escape would leave a previous process's resting opener working at the venue, uncanceled and
    unattached, for the life of this process. The write is wrapped where it is made, so it logs and
    classifies anyway. Guard-proving: WHICH log line fired is read, not just that one did."""
    ex, client, _earlier = _reconciling_executor(tmp_path, venue_filled=0.0004, client_order_id="O-opener", reduce_only=False)

    def _raise(*args, **kwargs):
        raise OSError("read-only file system")

    monkeypatch.setattr(executor_module, "update_submitted_row", _raise)
    with _executor_errors(logging.CRITICAL) as records:
        ex.on_timer(NOW)

    assert [str(cid) for cid in client.canceled] == ["O-opener"]
    assert [r.getMessage() for r in records] == ["the repair for adopted order O-opener could not be journaled"]
    assert records[0].exc_info is not None


def test_a_row_the_sweep_cannot_read_at_all_is_logged_and_the_pass_classifies_anyway(tmp_path):
    """The per-row wrapper's own proof, kept separate from the ledger-write one now that each write
    is wrapped where it is made: this failure is upstream of every write, in the read of the venue's
    own quantity, so only the outer wrapper can catch it. Delete that wrapper and the classification
    pass dies here, leaving the opener working at the venue."""
    ex, client, earlier = _reconciling_executor(tmp_path, venue_filled=0.0004, client_order_id="O-opener", reduce_only=False)
    ex._client.cache._open_orders[0].filled_qty = "not a quantity"

    with _executor_errors(logging.CRITICAL) as records:
        ex.on_timer(NOW)

    assert [str(cid) for cid in client.canceled] == ["O-opener"]
    assert [r.getMessage() for r in records] == ["adopted row O-opener could not be reconciled against the venue"]
    assert _record(tmp_path, earlier)["submitted"][0]["events"] == []  # nothing was written from an unreadable figure


def test_a_ledger_that_cannot_be_written_never_costs_the_overshoot_trip(tmp_path, monkeypatch, kill_trip_expected):
    """A ledger failure may never cost the trip, which is why `_record_trip_fill`'s own `try` is
    scoped to the write alone: the repair write comes FIRST on this arm, so a wrapper spanning both
    would let a read-only journal swallow the latch and the gate would then read normal over a live
    venue-vs-ledger divergence. The in-process quantity is credited either way, since it tracks what
    filled rather than what could be written down."""
    overfilled = 0.001 + 2 * executor_module._OVERFILL_TOLERANCE
    ex, _client, _earlier = _reconciling_executor(tmp_path, venue_filled=overfilled)

    def _raise(*args, **kwargs):
        raise OSError("read-only file system")

    monkeypatch.setattr(executor_module, "update_submitted_row", _raise)
    with _executor_errors(logging.CRITICAL) as records:
        ex.on_timer(NOW)

    assert _kill_file(tmp_path).exists()
    assert "O-attached" in _kill_file(tmp_path).read_text()
    assert "the repair for adopted order O-attached could not be journaled" in [r.getMessage() for r in records]
    assert ex._attached["O-attached"][1]["filled_qty"] == overfilled


def test_a_ledger_that_cannot_be_written_never_costs_the_closed_orders_negative_delta_trip(
    tmp_path, monkeypatch, kill_trip_expected
):
    """The same ruling on the arm where the preceding write is the TERMINAL one rather than a repair
    -- a closed order whose row claims more filled than the venue reports. The negative arm journals
    nothing itself, so nothing but the state write stands between this divergence and the latch, and
    a wrapper spanning both would swallow exactly the dangerous direction."""
    ex, _client, _earlier = _reconciling_executor(
        tmp_path, ledgered_filled=0.0006, venue_filled=0.0002, closed_status=OrderStatus.CANCELED
    )

    def _raise(*args, **kwargs):
        raise OSError("read-only file system")

    monkeypatch.setattr(executor_module, "update_submitted_row", _raise)
    with _executor_errors(logging.CRITICAL) as records:
        ex.on_timer(NOW)

    reason = _kill_file(tmp_path).read_text()
    assert "0.0006" in reason and "0.0002" in reason
    assert "the startup state for adopted row O-attached could not be journaled" in [r.getMessage() for r in records]


def test_a_second_tick_after_the_startup_pass_reconciles_nothing_further(tmp_path):
    """Idempotence is structural: the pass runs once per process, reads each order's `filled_qty`
    exactly once, and journals a difference -- so a repeat tick has no second delta to find. A sweep
    that re-ran would append the same repair again on every tick."""
    ex, _client, earlier = _reconciling_executor(tmp_path, venue_filled=0.0004)

    ex.on_timer(NOW)
    ex.on_timer(NOW + timedelta(seconds=5))

    row = _record(tmp_path, earlier)["submitted"][0]
    assert [e["event"] for e in row["events"]] == ["reconciled"]
    assert row["filled_qty"] == 0.0004


# --- the withdrawal check's second source: the venue's trade history (spec 00120 D19) ---------------


def _cold_start_row(tmp_path, *, finished=False):
    """A cold start's shape: the ledger recorded 0.4 filled on an order the Cache holds under the venue's
    txid at ACCEPTED with no fill applied -- the library created it from the venue's report and applied
    none of the trade history's fills to it. `finished` closes the row on that quantity instead."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-cold", reduce_only=False, when=earlier, venue_order_id=_TXID, qty=1.0)
    update_submitted_row(
        tmp_path / "journal", _boundary(earlier), "O-cold", add_filled_qty=0.4, state="filled" if finished else None
    )
    return earlier


@pytest.mark.parametrize("finished", [False, True])
def test_a_cold_starts_order_figure_short_of_the_ledger_is_no_withdrawal_when_the_trade_history_covers_it(tmp_path, finished):
    earlier = _cold_start_row(tmp_path, finished=finished)
    order = _resting_limit_order(_TXID, venue_order_id=_TXID, strategy_id=StrategyId("EXTERNAL"))
    cache = (
        StubCache(closed_orders=[_closed_order("O-cold", OrderStatus.FILLED, filled_qty=0.0, venue_order_id=_TXID)])
        if finished
        else StubCache(open_orders=[order])
    )
    client = StubClient(cache)
    fills = _VenueFills(_fill_report(_TXID, "0.4"))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_fills=fills)

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW)

    assert not _kill_file(tmp_path).exists()
    assert fills.calls == [_boundary(earlier) - timedelta(hours=1)]
    row = _record(tmp_path, earlier)["submitted"][0]
    assert (
        row["filled_qty"] == 0.4 and [e.get("event") for e in row["events"] if e.get("event") in ("withdrawn", "reconciled")] == []
    )
    kind = "finished order" if finished else "adopted order"
    assert f"{kind} O-cold (Kraken {_TXID}) reads 0 filled on its order figure against the 0.4" in " ".join(
        r.getMessage() for r in records
    )
    if not finished:
        assert [str(cid) for cid in client.canceled] == [_TXID]  # cancelled as an order the ledger carries as no reducer
        assert "O-cold" in ex._rows_the_pass_repaired  # a fill the library infers at the ack credits nothing beyond the Cache


_BY_THE_REPORT = (
    "the figure is Kraken's order report as this engine read it, below the trade history it read: compare the order's "
    "executed volume with its trades at Kraken, no withdrawal"
)

_BY_THE_COPY = "the figure is the library's copy without its fills applied, no withdrawal"


@pytest.mark.parametrize(
    "figure, cache, said, unsaid",
    [
        ("restored-report", True, _BY_THE_REPORT, _BY_THE_COPY),
        ("restored-closed-copy", True, _BY_THE_REPORT, _BY_THE_COPY),
        ("report-without-a-copy", False, _BY_THE_REPORT, _BY_THE_COPY),
        ("copy", False, _BY_THE_COPY, _BY_THE_REPORT),
    ],
    ids=["restored-report", "restored-closed-copy", "report-without-a-copy", "copy"],
)
def test_the_cover_warning_names_the_figure_that_fell_short_of_the_trade_history(tmp_path, figure, cache, said, unsaid):
    """The restored copies read at or above the ledger's 0.4, so a line reading 0 in those cases was read off the report."""
    earlier = _cold_start_row(tmp_path)
    copy = _resting_limit_order(_TXID, venue_order_id=_TXID, strategy_id=_EXTERNAL)
    if figure.startswith("restored"):
        qty = 1.0 if figure == "restored-closed-copy" else 0.4
        copy.apply(_fill(_TXID, qty, venue_order_id=VenueOrderId(_TXID), trade_id="T-before", strategy_id=_EXTERNAL))
    held = {"report-without-a-copy": StubCache(), "restored-closed-copy": StubCache(closed_orders=[copy])}
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED, filled_qty="0", quantity="1.0"))
    if figure == "report-without-a-copy":
        venue = _VenueOrders(_report(_TXID, OrderStatus.CANCELED, filled_qty="0", quantity="1.0"))
    fills = _VenueFills(_fill_report(_TXID, "0.4"))
    ex = _executor(
        tmp_path,
        client=StubClient(held.get(figure, StubCache(open_orders=[copy]))),
        gate=_gate(tmp_path, GateLevel.REDUCE_ONLY),
        venue_orders=venue,
        venue_cancel=_VenueCancel(),
        venue_fills=fills,
        config=_cache_config(tmp_path, cache),
    )

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW)

    messages = [r.getMessage() for r in records]
    head = (
        f"adopted order O-cold (Kraken {_TXID}) reads 0 filled on its order figure against the 0.4 recorded here, "
        "and the venue's trade history covers the ledger -- "
    )
    assert head + said in messages, messages
    assert not any(unsaid in m for m in messages)
    assert not _kill_file(tmp_path).exists()
    assert fills.calls == [_boundary(earlier) - timedelta(hours=1)]


@pytest.mark.parametrize(
    "history",
    [(), (("0.2", _TXID), ("0.4", f"{_TXID}-other"))],
    ids=["no-fill", "short-on-the-txid-and-covered-on-another"],
)
@pytest.mark.parametrize("finished", [False, True])
def test_a_true_withdrawal_with_no_fill_in_the_trade_history_trips_the_kill_switch_as_today(
    tmp_path, finished, history, kill_trip_expected
):
    """The cover is the row's own txid's sum: a history short on that txid trips however much another
    order's fills would make up, and presence alone is no cover."""
    earlier = _cold_start_row(tmp_path, finished=finished)
    order = _resting_limit_order(_TXID, venue_order_id=_TXID, strategy_id=StrategyId("EXTERNAL"))
    cache = (
        StubCache(closed_orders=[_closed_order("O-cold", OrderStatus.FILLED, filled_qty=0.0, venue_order_id=_TXID)])
        if finished
        else StubCache(open_orders=[order])
    )
    fills = _VenueFills(*(_fill_report(txid, qty, trade_id=f"T-h{i}") for i, (qty, txid) in enumerate(history)))
    ex = _executor(tmp_path, client=StubClient(cache), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_fills=fills)

    ex.on_timer(NOW)

    assert fills.calls == [_boundary(earlier) - timedelta(hours=1)]
    assert f"O-cold (Kraken {_TXID}) shows 0 filled at the venue, less than the 0.4" in _kill_file(tmp_path).read_text()
    last = _record(tmp_path, earlier)["submitted"][0]["events"][-1]
    assert (last.get("event"), last.get("type")) == (("withdrawn", None) if finished else (None, "OrderAccepted"))


def test_a_trade_history_read_that_fails_leaves_the_withdrawal_check_on_the_order_figure(tmp_path, kill_trip_expected):
    earlier = _cold_start_row(tmp_path)
    order = _resting_limit_order(_TXID, venue_order_id=_TXID, strategy_id=StrategyId("EXTERNAL"))
    fills = _VenueFills(raises=RuntimeError("timed out"))
    ex = _executor(
        tmp_path, client=StubClient(StubCache(open_orders=[order])), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_fills=fills
    )

    with _executor_errors(level=logging.CRITICAL) as records:
        ex.on_timer(NOW)

    assert len(fills.calls) == 1 and f"O-cold (Kraken {_TXID}) shows 0 filled at the venue" in _kill_file(tmp_path).read_text()
    assert "the venue's trade history could not be read for the withdrawal check -- the order's figure decides" in [
        r.getMessage() for r in records
    ]
    _ = earlier


def test_the_trade_history_is_read_once_per_pass_from_the_earliest_rows_boundary_and_a_failed_read_is_not_retried(
    tmp_path, kill_trip_expected
):
    """D19's once per pass: two finished rows short of the ledger, under two boundaries, and a reader
    that raises -- one call, from one hour before the earlier boundary, both rows tripping on their
    order figure."""
    rows = {"O-cold-1": (NOW - timedelta(hours=4), f"{_TXID}-1"), "O-cold-2": (NOW - timedelta(hours=8), f"{_TXID}-2")}
    for cid, (when, txid) in rows.items():
        _submitted_row(tmp_path, cid, reduce_only=False, when=when, venue_order_id=txid, qty=1.0)
        update_submitted_row(tmp_path / "journal", _boundary(when), cid, add_filled_qty=0.4, state="filled")
    cache = StubCache(
        closed_orders=[
            _closed_order(cid, OrderStatus.FILLED, filled_qty=0.0, venue_order_id=txid) for cid, (_, txid) in rows.items()
        ]
    )
    fills = _VenueFills(raises=RuntimeError("timed out"))
    ex = _executor(tmp_path, client=StubClient(cache), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_fills=fills)

    ex.on_timer(NOW)

    assert fills.calls == [_boundary(NOW - timedelta(hours=8)) - timedelta(hours=1)]
    assert _kill_file(tmp_path).exists()
