"""`ProbeExecutor`'s re-read pass over the rows the venue has not yet answered.

Its tests reach `cli/config.py`, `cli/engine/command.py`, `cli/engine/execledger.py`, `cli/engine/instruments.py`,
`cli/engine/journal.py`, `cli/engine/probeplan.py`, `cli/engine/tracking.py` and `cli/engine/venue.py` through
`tests/engine_executor_builders.py` and the doubles of `tests/test_engine_executor.py`; each is named here so
`infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import logging
from datetime import timedelta

import pytest
from nautilus_trader.common import SocketState
from nautilus_trader.model import (
    ClientOrderId,
    OrderAccepted,
    OrderCanceled,
    OrderCancelRejected,
    OrderFilled,
    OrderModifyRejected,
    OrderPendingCancel,
    OrderPendingUpdate,
    OrderStatus,
    OrderUpdated,
    VenueOrderId,
)
from test_engine_executor import (
    NOW,
    RecordingMetrics,
    StubCache,
    StubClient,
    _Clock,
    _resting_limit_order,
    _UnreadableOrderCache,
    _VenueCancel,
    _VenueOrders,
)

import cli.engine.executor as executor_module
from cli.engine.execgate import GateLevel
from cli.engine.executor import set_executor_hooks
from tests.engine_executor_builders import (
    _TXID,
    _accepted,
    _adopted_executor,
    _after_the_start,
    _boundary,
    _cache_config,
    _canceled,
    _deliver_external_event,
    _deliver_fill,
    _drop_plan,
    _event,
    _executor,
    _executor_errors,
    _fill,
    _gate,
    _hold_in_cache,
    _intent,
    _intent_entry,
    _intent_outcome,
    _kill_file,
    _pending_plan_entry,
    _plan_dict,
    _quote,
    _reconnect,
    _record,
    _rejected,
    _report,
    _resting_executor,
    _restored_order,
    _socket,
    _submitted_row,
    _unaccepted_order,
    _unix_nanos,
)


def _unanswered_after_a_cut(tmp_path, *, venue_orders=None, venue_cancel=None, terminal=False):
    """Drill F2's shape on the plan's own order: a rest-hold order accepted under `_TXID`, the quote
    feed silent through the cut so the executor sends its one cancel, the venue never answering it,
    and the engine publishing the rejection of its own cancel, flagged -- the Cache's order ACCEPTED
    again and out of flight, the row `ambiguous`, the intent `ambiguous`, the plan dropped. With
    `terminal` the engine mints `OrderCanceled` instead and the Cache's order is closed: the shape a
    flagged terminal still leaves."""
    ex, client, clock = _resting_executor(
        tmp_path,
        intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)],
        venue_orders=venue_orders,
        venue_cancel=venue_cancel,
    )
    order = _resting_limit_order("O-1", venue_order_id=_TXID)
    _hold_in_cache(client, order)
    ex.on_order_event(_event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID)))
    clock.now = NOW + timedelta(seconds=31)
    ex.on_timer(clock.now)  # quote silence: the one cancel goes out into the cut
    assert [str(cid) for cid in client.canceled] == ["O-1"]
    order.apply(_event(OrderPendingCancel, client_order_id="O-1"))
    if terminal:
        undone = _event(OrderCanceled, client_order_id="O-1", reconciliation=True)
    else:
        undone = _event(OrderCancelRejected, client_order_id="O-1", reason="INFLIGHT_TIMEOUT", reconciliation=True)
    order.apply(undone)
    ex.on_order_event(undone)
    assert (order.status, order.is_inflight) == (OrderStatus.CANCELED if terminal else OrderStatus.ACCEPTED, False)
    assert (_record(tmp_path)["submitted"][0]["state"], _intent_outcome(tmp_path)) == ("ambiguous", "ambiguous")
    return ex, client, clock


def test_a_reconnect_after_a_cancel_nobody_answered_re_cancels_the_order_still_resting_and_settles_its_row(tmp_path):
    """The retained shape `_unanswered_after_a_cut` builds: the one cancel sent into the cut is followed by a
    flagged `OrderCancelRejected`, the Cache's copy reads ACCEPTED and out of flight, and the venue's report
    says the order still rests. The sockets' return arms the pass; the next tick with nothing in flight reads
    the venue for the row, whose copy rests on a cancel nobody answered, the cancel goes out by txid on the
    bare client and not through the strategy handle, and its return writes the row `canceled`, the line
    naming a cancel this engine could not get answered. The intent stays `ambiguous`: it ended at the flagged
    rejection, and the row is the re-cancel's record. No counter moves for the re-cancel, and a later tick
    reads nothing."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex, client, clock = _unanswered_after_a_cut(tmp_path, venue_orders=venue, venue_cancel=cancel)
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)

    _reconnect(ex)
    assert venue.calls == [] and cancel.calls == []  # the handler arms; the tick runs
    clock.now += timedelta(seconds=5)
    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(clock.now)

    assert venue.calls == [_boundary(NOW) - timedelta(hours=1)]
    assert cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")]
    assert [str(cid) for cid in client.canceled] == ["O-1"]  # no second cancel through the handle
    row = _record(tmp_path)["submitted"][0]
    assert row["state"] == "canceled"
    assert row["events"][-1] == {"event": "recancelled", "at": clock.now.isoformat(), "venue_order_id": _TXID}
    assert ex._stale_copies == set()  # the re-cancelled copy is not named stale: a later sweep may cancel it again
    assert _intent_outcome(tmp_path) == "ambiguous"
    assert metrics.orders == []
    assert [r.getMessage() for r in records if r.getMessage().startswith("re-cancelled")] == [
        f"re-cancelled O-1 (Kraken {_TXID}) -- it rested at Kraken (ACCEPTED) after a cancel this engine could not get "
        "answered; its row reads canceled"
    ]
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)
    assert len(venue.calls) == 1  # the arm is consumed: a later tick reads nothing


def test_a_reconnect_after_a_minted_terminal_re_cancels_the_order_still_resting_and_names_the_mint(tmp_path):
    """The flagged-terminal shape the pass still reads: the Cache's order closed by a minted `OrderCanceled`, the
    report open, the cancel by txid, and the line naming the terminal."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex, client, clock = _unanswered_after_a_cut(tmp_path, venue_orders=venue, venue_cancel=cancel, terminal=True)

    _reconnect(ex)
    clock.now += timedelta(seconds=5)
    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(clock.now)

    assert cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")]
    assert _record(tmp_path)["submitted"][0]["state"] == "canceled"
    assert [r.getMessage() for r in records if r.getMessage().startswith("re-cancelled")] == [
        f"re-cancelled O-1 (Kraken {_TXID}) -- it rested at Kraken (ACCEPTED) after a terminal this engine minted; "
        "its row reads canceled"
    ]


def _order_after(*kinds, in_flight=False, acknowledged=True):
    """A real order driven from ACCEPTED, or from SUBMITTED where not `acknowledged`, through `kinds`, each
    `(event class, flagged)`; a fill is 0.0002 of its 0.001."""
    order = _resting_limit_order("O-1", quantity="0.001", venue_order_id=_TXID) if acknowledged else _unaccepted_order("O-1")
    for at, (kind, flagged) in enumerate(kinds):
        if kind is OrderFilled:
            event = _fill("O-1", 0.0002, venue_order_id=VenueOrderId(_TXID), trade_id=f"T-{at}", reconciliation=flagged)
        else:
            extra = {"venue_order_id": VenueOrderId(_TXID)} if kind is OrderAccepted else {}
            event = _event(kind, client_order_id="O-1", reconciliation=flagged, **extra)
        order.apply(event)
    assert in_flight is None or order.is_inflight is in_flight
    return order


_FILL_THEN_TIMEOUT = [(OrderPendingCancel, False), (OrderFilled, False), (OrderCancelRejected, True)]


@pytest.mark.parametrize(
    "kinds, in_flight, expected",
    [
        ([(OrderPendingCancel, False), (OrderCancelRejected, True)], False, True),  # the timeout's own rejection
        ([(OrderPendingUpdate, False), (OrderModifyRejected, True)], False, True),  # a modify's, the same way
        ([(OrderPendingCancel, False), (OrderAccepted, True)], False, True),  # the library's re-read acceptance
        ([(OrderPendingCancel, False), (OrderAccepted, False)], False, True),  # the venue's late acceptance answers no cancel
        (_FILL_THEN_TIMEOUT, False, True),  # a fill between the cancel and its timeout answers none either
        ([(OrderPendingCancel, False), (OrderFilled, False), (OrderFilled, False), (OrderCancelRejected, True)], False, True),
        ([(OrderPendingCancel, False), (OrderCancelRejected, True), (OrderFilled, False)], False, True),  # a fill after it
        ([(OrderPendingUpdate, False), (OrderUpdated, True)], False, True),  # a reconciled rewrite is no answer
        ([(OrderPendingCancel, False), (OrderCancelRejected, False)], False, False),  # the venue refused: an answer
        ([(OrderPendingCancel, False), (OrderFilled, False), (OrderCancelRejected, False)], False, False),  # refused after a fill
        (
            [(OrderPendingCancel, False), (OrderCancelRejected, False), (OrderFilled, False)],
            False,
            False,
        ),  # a fill after the refusal
        ([(OrderPendingUpdate, False), (OrderModifyRejected, False)], False, False),  # a modify the venue refused
        ([(OrderPendingUpdate, False), (OrderUpdated, False)], False, False),  # the venue's own update
        ([(OrderPendingCancel, False), (OrderCancelRejected, True), (OrderCancelRejected, False)], False, True),  # refused late
        ([(OrderPendingCancel, False), (OrderCancelRejected, True), (OrderUpdated, False)], False, True),
        ([(OrderPendingCancel, False), (OrderAccepted, True), (OrderUpdated, False)], False, True),
        ([(OrderPendingCancel, False), (OrderUpdated, False), (OrderCancelRejected, True)], False, True),  # no word on a cancel
        ([(OrderPendingCancel, False), (OrderModifyRejected, False), (OrderCancelRejected, True)], False, True),
        ([(OrderPendingUpdate, False), (OrderCancelRejected, False)], True, False),  # the library keeps the modify out
        ([(OrderPendingUpdate, False), (OrderCancelRejected, False), (OrderAccepted, False)], False, True),  # nor on a modify
        ([(OrderPendingUpdate, False), (OrderCancelRejected, False), (OrderModifyRejected, True)], False, True),
        ([*_FILL_THEN_TIMEOUT, (OrderPendingCancel, False)], True, False),  # out again
        ([(OrderPendingCancel, False), (OrderCancelRejected, True), (OrderPendingCancel, False)], True, False),
        # Two commands, out of flight: the last one decides, whatever met the one before it.
        (
            [(OrderPendingCancel, False), (OrderCancelRejected, True), (OrderPendingCancel, False), (OrderCancelRejected, False)],
            False,
            False,
        ),
        (
            [(OrderPendingUpdate, False), (OrderModifyRejected, True), (OrderPendingCancel, False), (OrderCancelRejected, False)],
            False,
            False,
        ),
        (
            [(OrderPendingCancel, False), (OrderCancelRejected, True), (OrderPendingUpdate, False), (OrderModifyRejected, False)],
            False,
            False,
        ),
        (
            [(OrderPendingCancel, False), (OrderCancelRejected, False), (OrderPendingCancel, False), (OrderCancelRejected, True)],
            False,
            True,
        ),
        (
            [(OrderPendingUpdate, False), (OrderModifyRejected, False), (OrderPendingCancel, False), (OrderCancelRejected, True)],
            False,
            True,
        ),
        (
            [(OrderPendingCancel, False), (OrderCancelRejected, False), (OrderPendingUpdate, False), (OrderModifyRejected, True)],
            False,
            True,
        ),
        ([(OrderPendingCancel, False)], True, False),  # still waiting
        ([(OrderPendingCancel, False), (OrderFilled, False)], True, False),  # a fill leaves the cancel out
        ([(OrderPendingCancel, False), (OrderCanceled, True)], False, False),  # closed: `_minted_terminal`'s
        ([], False, False),  # no cancel was ever sent
    ],
)
def test_an_order_rests_on_an_unanswered_cancel_until_the_venue_itself_answers_its_last_pending_command(kinds, in_flight, expected):
    assert executor_module._cancel_unanswered(_order_after(*kinds, in_flight=in_flight)) is expected


@pytest.mark.parametrize(
    "kinds, expected",
    [
        ([(OrderPendingCancel, False), (OrderCancelRejected, False), (OrderAccepted, False)], True),  # refused, then acknowledged
        ([(OrderPendingCancel, False), (OrderCancelRejected, False), (OrderAccepted, True)], True),  # the library's re-read one
        ([(OrderPendingCancel, False), (OrderCancelRejected, False), (OrderFilled, False)], True),  # refused, then filled
        ([(OrderPendingCancel, False), (OrderCancelRejected, False), (OrderCancelRejected, False), (OrderAccepted, False)], True),
        ([(OrderPendingCancel, False), (OrderAccepted, False), (OrderCancelRejected, False)], False),  # Kraken knew the order
        ([(OrderPendingCancel, False), (OrderFilled, False), (OrderCancelRejected, False)], False),  # a fill says so too
        (
            [(OrderPendingCancel, False), (OrderCancelRejected, False), (OrderAccepted, False), (OrderCancelRejected, False)],
            False,
        ),  # the second refusal is of an order Kraken holds
        (
            [
                (OrderPendingCancel, False),
                (OrderCancelRejected, False),
                (OrderAccepted, False),
                (OrderPendingCancel, False),
                (OrderCancelRejected, False),
            ],
            False,
        ),  # an acknowledgement ahead of the last cancel
        ([(OrderPendingUpdate, False), (OrderModifyRejected, False), (OrderAccepted, False)], True),  # a modify's, the same way
        ([(OrderPendingUpdate, False), (OrderAccepted, False), (OrderModifyRejected, False)], False),
    ],
)
def test_a_refusal_answers_a_cancel_only_of_an_order_the_venue_had_acknowledged_by_then(kinds, expected):
    """Each history starts from an order submitted and not yet acknowledged."""
    order = _order_after(*kinds, acknowledged=False)
    assert order.is_open
    assert executor_module._cancel_unanswered(order) is expected


_TABLE_KINDS = [
    OrderPendingCancel,
    OrderPendingUpdate,
    OrderCancelRejected,
    OrderModifyRejected,
    OrderAccepted,
    OrderFilled,
    OrderUpdated,
    OrderCanceled,
]


def _unanswered_by_the_next_event_alone(order):
    """Whether the event after the last pending command carries the flag."""
    history = list(order.events())
    for at in range(len(history) - 1, -1, -1):
        if type(history[at]).__name__ in ("OrderPendingCancel", "OrderPendingUpdate"):
            return at + 1 < len(history) and bool(getattr(history[at + 1], "reconciliation", False))
    return False


@pytest.mark.parametrize("acknowledged, applied_floor, held_floor", [(True, 27000, 5800), (False, 28500, 5200)])
def test_every_history_the_next_event_rule_read_unanswered_still_reads_unanswered(acknowledged, applied_floor, held_floor):
    """Every history of up to four events behind a pending cancel that the library's state machine applies, each kind
    of the table flagged and unflagged, on an order Kraken had acknowledged and on one it had not. `applied_floor`
    sits above the count reached with any one kind missing."""
    steps = [(kind, flagged) for kind in _TABLE_KINDS for flagged in (False, True)]
    applied, count, held, lost = [((OrderPendingCancel, False),)], 0, 0, []
    for _ in range(4):
        longer = []
        for history in applied:
            for step in steps:
                try:
                    order = _order_after(*history, step, in_flight=None, acknowledged=acknowledged)
                except RuntimeError as refused:
                    assert "Invalid order state transition" in str(refused), refused
                    continue
                longer.append((*history, step))
                if order.is_open and not order.is_inflight and _unanswered_by_the_next_event_alone(order):
                    held += 1
                    if not executor_module._cancel_unanswered(order):
                        lost.append([(kind.__name__, flagged) for kind, flagged in (*history, step)])
        applied = longer
        count += len(longer)
    assert count > applied_floor and held > held_floor and lost == [], (count, held, lost[:5])


def test_a_cancel_sent_ahead_of_the_acceptance_is_unanswered_once_the_late_acceptance_takes_the_order_out_of_flight():
    """The cancel by client order id of a submission nobody acknowledged: the order reads PENDING_CANCEL and in flight
    until the venue's own acceptance lands late, which says Kraken holds the order and nothing of the cancel."""
    order = _unaccepted_order("O-1")
    order.apply(_event(OrderPendingCancel, client_order_id="O-1"))
    assert (order.status, order.is_inflight) == (OrderStatus.PENDING_CANCEL, True)
    assert executor_module._cancel_unanswered(order) is False

    order.apply(_event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID)))

    assert (order.status, order.is_inflight) == (OrderStatus.ACCEPTED, False)
    assert executor_module._cancel_unanswered(order) is True


def test_an_order_with_no_history_to_read_is_not_resting_on_an_unanswered_cancel():
    assert executor_module._cancel_unanswered(None) is False
    assert executor_module._cancel_unanswered(object()) is False


def test_an_order_reading_in_flight_is_not_resting_on_an_unanswered_cancel_whatever_its_history_says():
    """The library's own word that a command is out outranks the history: a stand-in carrying the retained
    history and reading in flight is left to the answer it waits for."""
    retained = _order_after((OrderPendingCancel, False), (OrderCancelRejected, True))

    class _InFlight:
        is_open = True
        is_inflight = True
        events = retained.events

    assert executor_module._cancel_unanswered(retained) is True
    assert executor_module._cancel_unanswered(_InFlight()) is False


def test_a_cancel_the_venue_refused_puts_no_row_in_the_re_read_pass(tmp_path):
    """The negative of the retained shape: the same order, the same pending cancel, the rejection unflagged. The
    venue answered, so a socket's return reads nothing for the row and no cancel goes out by txid."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex, client, clock = _resting_executor(
        tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)], venue_orders=venue, venue_cancel=cancel
    )
    order = _resting_limit_order("O-1", venue_order_id=_TXID)
    _hold_in_cache(client, order)
    ex.on_order_event(_event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID)))
    clock.now = NOW + timedelta(seconds=31)
    ex.on_timer(clock.now)
    order.apply(_event(OrderPendingCancel, client_order_id="O-1"))
    refused = _event(OrderCancelRejected, client_order_id="O-1", reason="EOrder:Unknown order")
    order.apply(refused)
    ex.on_order_event(refused)
    reads = len(venue.calls)

    _reconnect(ex)
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)

    assert len(venue.calls) == reads and cancel.calls == []
    assert _record(tmp_path)["submitted"][0]["state"] == "accepted"


def test_the_cache_answers_at_startup_for_an_order_whose_cancel_went_unanswered_and_is_withheld_inside_the_pass(tmp_path):
    """`_cached_order` withholds the open copy from the re-read pass alone: at startup the copy is the
    classification's, and withholding it there would name an order the Cache holds as one it does not."""
    ex, client, clock = _unanswered_after_a_cut(tmp_path, venue_orders=_VenueOrders(), venue_cancel=_VenueCancel())
    row = _record(tmp_path)["submitted"][0]

    assert ex._cached_order(row, _TXID) is client.cache.order(ClientOrderId("O-1"))
    assert ex._cached_order(row, _TXID, in_pass=True) is None


def test_a_reconnect_after_a_minted_cancel_of_an_adopted_opener_re_cancels_it_and_leaves_the_intent_the_sweep_wrote(
    tmp_path,
):
    """The adopted path's twin: the startup pass cancelled the opener and its sweep wrote the intent
    `revoked`; the cut lost the ack and the engine minted the terminal, the row `ambiguous`. The
    re-read pass reads the venue, cancels what still rests by txid and settles the row; the intent
    stands as the sweep wrote it."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, venue_cancel=cancel)
    ex.on_timer(NOW)
    assert [str(cid) for cid in client.canceled] == [_TXID] and _intent_outcome(tmp_path, 0, earlier) == "revoked"
    assert venue.calls == [NOW - timedelta(hours=1)]  # the classification's read alone: the Cache answered for the row
    venue.calls.clear()
    _deliver_external_event(ex, client, _event(OrderCanceled, client_order_id=_TXID, reconciliation=True))
    assert _record(tmp_path, earlier)["submitted"][0]["state"] == "ambiguous"

    _reconnect(ex)
    ex.on_timer(NOW + timedelta(seconds=5))

    assert venue.calls == [_boundary(earlier) - timedelta(hours=1)]
    assert cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")]
    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["state"] == "canceled" and row["events"][-1]["event"] == "recancelled"
    assert _intent_outcome(tmp_path, 0, earlier) == "revoked"


def test_a_venue_report_closed_at_the_reconnect_settles_the_minted_row_without_a_cancel(tmp_path):
    """G's shape met on a reconnect rather than a startup: the venue had executed the cancel and lost
    the ack. The report closes the row as a startup would, and no cancel goes out."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.CANCELED))
    cancel = _VenueCancel()
    ex, client, clock = _unanswered_after_a_cut(tmp_path, venue_orders=venue, venue_cancel=cancel)

    _reconnect(ex)
    clock.now += timedelta(seconds=5)
    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(clock.now)

    assert cancel.calls == []
    row = _record(tmp_path)["submitted"][0]
    assert row["state"] == "canceled"
    assert [e.get("event") or e["type"] for e in row["events"]] == ["OrderAccepted", "OrderCancelRejected"]
    # Nothing closes the Cache's copy in this process: it is named once and nothing is sent to it again.
    assert client.cache.order(ClientOrderId("O-1")).status == OrderStatus.ACCEPTED and ex._stale_copies == {"O-1"}
    assert [r.getMessage() for r in records if "stale open copy" in r.getMessage()] == [
        "order O-1 is canceled at the venue -- its stale open copy stays in the Cache and no cancel is sent"
    ]


def test_a_venue_report_filled_at_the_reconnect_settles_the_minted_row_filled_and_counts_it_as_a_startup_would(tmp_path):
    """The one counter the pass moves, and not for a re-cancel: a report that completes the row takes
    the startup's completion arm, `filled` written and counted once, so the board reads the fill the
    cut hid as a restart's sweep would read it. The intent stays as the mint left it."""
    venue = _VenueOrders()
    ex, client, clock = _unanswered_after_a_cut(tmp_path, venue_orders=venue, venue_cancel=_VenueCancel())
    ordered = executor_module._ordered_qty(_record(tmp_path)["submitted"][0])
    venue.reports.append(_report(_TXID, OrderStatus.FILLED, filled_qty=f"{ordered:.8f}", quantity=f"{ordered:.8f}"))
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)

    _reconnect(ex)
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)

    row = _record(tmp_path)["submitted"][0]
    assert (row["state"], row["filled_qty"], metrics.orders) == ("filled", ordered, ["filled"])
    assert _intent_outcome(tmp_path) == "ambiguous"


def test_a_venue_read_failing_after_the_reconnect_is_tried_on_three_ticks_then_left_to_the_hand_cancel(tmp_path):
    """The sockets' return is the host's network, not Kraken's REST edge answering: the pass asks
    again on the next tick, three ticks in all, then names the hand cancel and the rows it could not
    read for, the ledger read having succeeded, and stops asking; a later return of the sockets arms
    it again, and a startup inside the re-attach window reads the row too, under the restart rule the
    error-logs page names. Unlike the startup read, no plan is refused for it."""
    venue = _VenueOrders(raises=RuntimeError("dns"))
    ex, client, clock = _unanswered_after_a_cut(tmp_path, venue_orders=venue, venue_cancel=_VenueCancel())

    _reconnect(ex)
    with _executor_errors(level=logging.WARNING) as records:
        for _ in range(4):
            clock.now += timedelta(seconds=5)
            ex.on_timer(clock.now)

    assert len(venue.calls) == 3
    lines = [r for r in records if "re-read pass could not read" in r.getMessage()]
    assert [r.levelno for r in lines] == [logging.WARNING, logging.WARNING, logging.CRITICAL]
    assert (
        lines[-1]
        .getMessage()
        .endswith(f"may still rest at Kraken (O-1 (Kraken {_TXID})): cancel it by hand on Kraken's open-orders page")
    )
    assert _record(tmp_path)["submitted"][0]["state"] == "ambiguous"
    assert ex._reconciliation_refusal is None
    _reconnect(ex)
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)
    assert len(venue.calls) == 4


def test_a_reconnect_reads_and_cancels_nothing_for_a_kept_reducer_no_cancel_or_fill_reached(tmp_path):
    """The pass's population is an open row whose Cache order was closed by a terminal this engine minted
    or rests on a cancel nobody answered (`_never_answered`), and a restored row a fill or the startup pass's
    cancel by txid reached and the pass has not yet repaired (`_restored_fills`), less a row this process
    marked unmatched. A kept reducer's row is neither: its order rests ACCEPTED with no cancel in its history,
    and nothing filled or cancelled it, so the sockets' return reads nothing for it and cancels nothing."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-reducer", reduce_only=True, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)
    ex.on_timer(NOW)

    _reconnect(ex)
    ex.on_timer(NOW + timedelta(seconds=5))

    assert venue.calls == [NOW - timedelta(hours=1)] and client.canceled == []  # the startup's one read, and no other


def test_each_socket_reported_down_arms_the_pass_on_its_own_return_and_the_connect_itself_arms_nothing(tmp_path):
    """The stream delivers `CONNECTED` at the connect itself, which owes nothing. With two endpoints
    down, the first back owes the pass whatever the second reports -- the execution socket's name,
    and whether its return arrives under the string its drop carried, are unmeasured offline, and the
    data socket reports its return under its own name -- and the second back owes it again, an empty
    population consuming that arm with no order read. A socket reported down first holds the arm the
    mint set, so the first tick measures the connect's `CONNECTED` alone. Each drop and return logs
    its endpoint, the line F2's Record and the rollout's first hour read the execution socket's off."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.CANCELED))
    ex, client, clock = _unanswered_after_a_cut(tmp_path, venue_orders=venue, venue_cancel=_VenueCancel())
    with _executor_errors(level=logging.INFO) as records:
        ex.on_socket_state(_socket(SocketState.DISCONNECTED, "a-second-endpoint"))  # holds the arm the mint set

        ex.on_socket_state(_socket(SocketState.CONNECTED))  # the connect itself: not held down
        clock.now += timedelta(seconds=5)
        ex.on_timer(clock.now)
        assert venue.calls == []
        ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-data-streams"))
        ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-data-streams"))
        clock.now += timedelta(seconds=5)
        ex.on_timer(clock.now)
        assert len(venue.calls) == 1  # the first return arms it, the second endpoint still down
        assert (ex._reread_tries, set(ex._sockets_down)) == (0, {"a-second-endpoint"})
        ex.on_socket_state(_socket(SocketState.CONNECTED, "a-second-endpoint"))
        assert ex._reread_tries == executor_module._REREAD_ATTEMPTS  # armed again
        clock.now += timedelta(seconds=5)
        ex.on_timer(clock.now)
        assert len(venue.calls) == 1  # the row settled at the first read: the arm is consumed with no order read

    assert [r.getMessage() for r in records if r.getMessage().startswith("socket ")] == [
        "socket a-second-endpoint is down -- an order whose terminal this engine mints meanwhile is re-read at the venue "
        "once a socket is back",
        "socket kraken-spot-data-streams is down -- an order whose terminal this engine mints meanwhile is re-read at the "
        "venue once a socket is back",
        "socket kraken-spot-data-streams is back (a-second-endpoint still down) -- the re-read pass runs on the next tick "
        "with nothing in flight",
        "socket a-second-endpoint is back and none is down -- the re-read pass runs on the next tick with nothing in flight",
    ]


def test_a_socket_down_and_back_log_at_info_and_one_held_down_past_the_grace_freezes_at_critical(tmp_path):
    venue = _VenueOrders(_report(_TXID, OrderStatus.CANCELED))
    ex, client, clock = _unanswered_after_a_cut(tmp_path, venue_orders=venue, venue_cancel=_VenueCancel())
    with _executor_errors(level=logging.DEBUG) as records:
        ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-data-streams"))
        ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-data-streams"))
        ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-user-streams"))
        clock.now += timedelta(seconds=31)
        ex.on_timer(clock.now)
        assert ex._frozen

    lines = [
        (r.levelname, r.getMessage().split(" -- ")[0])
        for r in records
        if r.getMessage().startswith(("socket ", "the execution watchdog froze the loop"))
    ]
    assert lines == [
        ("INFO", "socket kraken-spot-data-streams is down"),
        ("INFO", "socket kraken-spot-data-streams is back and none is down"),
        ("INFO", "socket kraken-spot-user-streams is down"),
        ("CRITICAL", "the execution watchdog froze the loop"),
    ]


def test_the_pass_waits_for_a_tick_with_nothing_of_this_process_in_flight(tmp_path):
    """The read and the cancel go out on a second client on the same key -- `read_venue_orders`'
    nonce hazard against the execution client's in-flight queries -- so the pass runs on a tick with
    no order of this process in flight, the arm -- a mint's, here, beside a live intent -- kept until one comes."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    clock = _Clock()
    ex = _executor(tmp_path, client=client, clock=clock, venue_orders=venue, venue_cancel=_VenueCancel())
    ex.on_timer(clock.now)
    _after_the_start(venue, _report(_TXID, OrderStatus.CANCELED))
    _drop_plan(tmp_path, _plan_dict())
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)
    ex.on_quote(_quote())
    assert client.last_order_id == "O-1" and ex._active is not None  # the plan's own order is in flight

    _deliver_external_event(ex, client, _event(OrderCanceled, client_order_id=_TXID, reconciliation=True))  # the mint arms
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)
    assert venue.calls == []
    ex.on_order_event(_accepted("O-1"))
    _deliver_fill(ex, client, "O-1", 0.001)
    assert ex._active is None
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)

    assert len(venue.calls) == 1
    assert _record(tmp_path, earlier)["submitted"][0]["state"] == "canceled"


def test_the_reread_pass_waits_while_a_startup_cancel_of_an_adopted_order_is_still_unanswered(tmp_path):
    """`_active` None is not nothing in flight: the startup pass's cancels of adopted orders, and a
    trip's, leave orders PENDING_CANCEL with no intent live, and the library's in-flight check
    queries those on the same key. The pass waits for a tick on which the Cache holds no order of
    this process the library may still be asking about (`_waited_on`), and the minted terminal that
    ends the library's query is what frees it here."""
    earlier = NOW - timedelta(hours=4)
    minted, pending = _TXID, "OBBBBB-BBBBB-BBBBBB"
    _pending_plan_entry(tmp_path, earlier, n_intents=2)
    _submitted_row(tmp_path, "O-a", reduce_only=False, when=earlier, index=0, venue_order_id=minted)
    _submitted_row(tmp_path, "O-b", reduce_only=False, when=earlier, index=1, venue_order_id=pending)
    orders = [_resting_limit_order(minted, venue_order_id=minted), _resting_limit_order(pending, venue_order_id=pending)]
    client = StubClient(StubCache(open_orders=orders))
    venue = _VenueOrders(_report(minted, OrderStatus.ACCEPTED), _report(pending, OrderStatus.ACCEPTED))
    ex = _executor(
        tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, venue_cancel=_VenueCancel()
    )
    ex.on_timer(NOW)
    _after_the_start(venue, _report(minted, OrderStatus.ACCEPTED))
    assert [str(cid) for cid in client.canceled] == [minted, pending]
    stamp = _unix_nanos(NOW)  # the engine's clock: the library may still be asking about the order
    for order in orders:  # the handle's own `OrderPendingCancel`, which the library applies on the cancel
        order.apply(_event(OrderPendingCancel, client_order_id=str(order.client_order_id), ts_event=stamp, ts_init=stamp))
    _deliver_external_event(ex, client, _event(OrderCanceled, client_order_id=minted, reconciliation=True))

    _reconnect(ex)
    ex.on_timer(NOW + timedelta(seconds=5))
    assert venue.calls == [] and ex._active is None  # the second cancel is still in flight
    _deliver_external_event(ex, client, _event(OrderCanceled, client_order_id=pending, reconciliation=True))
    ex.on_timer(NOW + timedelta(seconds=10))

    assert venue.calls == [_boundary(earlier) - timedelta(hours=1)]


def test_a_re_cancel_the_venue_refuses_leaves_the_row_and_names_the_hand_cancel(tmp_path):
    """The order went between the read and the cancel, or the cut is not over for REST: the venue's
    refusal, or a raise, leaves the row as it was and the line names the hand cancel -- the
    refused-cancel arm's precedent -- and the arm is consumed, since the line is the operator's."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel(raises=RuntimeError("EOrder:Unknown order"))
    ex, client, clock = _unanswered_after_a_cut(tmp_path, venue_orders=venue, venue_cancel=cancel)

    _reconnect(ex)
    clock.now += timedelta(seconds=5)
    with _executor_errors() as records:
        ex.on_timer(clock.now)

    assert cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")]
    assert _record(tmp_path)["submitted"][0]["state"] == "ambiguous"
    assert [r.getMessage() for r in records] == [
        f"the re-read pass's cancel of O-1 (Kraken {_TXID}) raised or was refused -- the order may still rest at "
        "Kraken: cancel it by hand on Kraken's open-orders page"
    ]
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)
    assert len(venue.calls) == 1


def test_a_partial_fill_applied_after_the_mint_keeps_the_row_in_the_reread_pass_which_re_cancels_the_remainder(
    tmp_path,
):
    """The order F2 exists for: a maker at the touch part-fills during the cut, and the private stream
    delivers the fill after the reconnect. The state machine applies it to the order the timeout left
    ACCEPTED -- its last event is then the fill -- so the unanswered cancel is read off the order's
    history, the venue is asked, and the remainder still resting is re-cancelled with the fill on
    the row."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0004"))
    cancel = _VenueCancel()
    ex, client, clock = _unanswered_after_a_cut(tmp_path, venue_orders=venue, venue_cancel=cancel)
    order = client.cache.order(ClientOrderId("O-1"))
    fill = _fill("O-1", 0.0004, venue_order_id=VenueOrderId(_TXID))
    order.apply(fill)
    ex.on_order_event(fill)
    assert (order.status, type(order.last_event).__name__) == (OrderStatus.PARTIALLY_FILLED, "OrderFilled")

    _reconnect(ex)
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)

    assert len(venue.calls) == 1 and cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")]
    row = _record(tmp_path)["submitted"][0]
    assert (row["state"], row["filled_qty"]) == ("canceled", 0.0004)


def test_a_minted_cancel_of_an_adopted_opener_with_the_sockets_up_is_settled_from_the_venue_on_the_next_tick(tmp_path):
    """Drills G's and A1's shape, the one each adopt-pass cancel takes on this wheel: the pass cancels
    the adopted opener, Kraken cancels it at the second asked, nothing it answers is applied, and about
    31 s on the engine mints the cancel's terminal with the sockets up. The mint writes the row
    `ambiguous` at WARNING and arms the re-read pass; the next tick with nothing in flight reads the
    venue for the row, the report says closed, and the row settles `canceled` with no cancel sent, no
    counter moved, no CRITICAL line, and the intent as the sweep wrote it. The row's own evidence of the
    mint is the flag on its `OrderCanceled` event."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, venue_cancel=cancel)
    ex.on_timer(NOW)
    _after_the_start(venue, _report(_TXID, OrderStatus.CANCELED))
    assert [str(cid) for cid in client.canceled] == [_TXID] and _intent_outcome(tmp_path, 0, earlier) == "revoked"
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)

    with _executor_errors(level=logging.WARNING) as records:
        _deliver_external_event(ex, client, _event(OrderCanceled, client_order_id=_TXID, reconciliation=True))
        assert _record(tmp_path, earlier)["submitted"][0]["state"] == "ambiguous"
        ex.on_timer(NOW + timedelta(seconds=5))

    assert venue.calls == [_boundary(earlier) - timedelta(hours=1)] and cancel.calls == []
    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["state"] == "canceled"
    assert row["events"][-1] == {"type": "OrderCanceled", "at": NOW.isoformat(), "reconciliation": True}
    assert _intent_outcome(tmp_path, 0, earlier) == "revoked"
    assert metrics.orders == []
    assert [(r.levelno, r.getMessage()) for r in records] == [
        (
            logging.WARNING,
            f"OrderCanceled for {_TXID} was reconciled, not received -- no venue answer reached this engine; its row reads "
            "ambiguous until the re-read pass settles it from the venue's own report",
        ),
        (logging.WARNING, "the re-read pass reads 1 row(s) this engine minted terminal against the venue"),
    ]
    ex.on_timer(NOW + timedelta(seconds=10))
    assert len(venue.calls) == 1  # the arm is consumed


def test_a_socket_reported_down_holds_the_re_read_a_mint_armed_until_a_socket_is_back(tmp_path):
    """F2's shape, where the mint lands before the socket's own deadline reports the cut: the mint arms
    the pass, the `DISCONNECTED` holds it, so nothing is read inside the cut, and the socket's return
    arms it again."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.CANCELED))
    ex, client, clock = _unanswered_after_a_cut(tmp_path, venue_orders=venue, venue_cancel=_VenueCancel())
    assert ex._reread_tries == executor_module._REREAD_ATTEMPTS  # the mint armed it

    ex.on_socket_state(_socket(SocketState.DISCONNECTED))
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)
    assert venue.calls == [] and ex._reread_tries == 0
    ex.on_socket_state(_socket(SocketState.CONNECTED))
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)

    assert len(venue.calls) == 1
    assert _record(tmp_path)["submitted"][0]["state"] == "canceled"


def test_a_mint_while_a_socket_is_held_down_arms_nothing_and_the_sockets_return_does(tmp_path):
    """The other order of F2's two clocks: the socket reports the cut before the in-flight budget
    mints the terminal. The mint arms nothing while an endpoint is held down, the tick reads
    nothing, and the return arms the pass."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    ex = _executor(
        tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, venue_cancel=_VenueCancel()
    )
    ex.on_timer(NOW)
    _after_the_start(venue, _report(_TXID, OrderStatus.CANCELED))
    ex.on_socket_state(_socket(SocketState.DISCONNECTED))

    _deliver_external_event(ex, client, _event(OrderCanceled, client_order_id=_TXID, reconciliation=True))
    assert ex._reread_tries == 0
    ex.on_timer(NOW + timedelta(seconds=5))
    assert venue.calls == []
    ex.on_socket_state(_socket(SocketState.CONNECTED))
    ex.on_timer(NOW + timedelta(seconds=10))

    assert venue.calls == [_boundary(earlier) - timedelta(hours=1)]
    assert _record(tmp_path, earlier)["submitted"][0]["state"] == "canceled"


def test_a_socket_drop_after_another_sockets_return_leaves_that_returns_arm_and_the_pass_runs(tmp_path):
    """The execution socket drops about hourly on this wheel and reconnects in about 1.5 s, and its
    endpoint string is unmeasured: a `DISCONNECTED` of it landing after the data socket's return
    must not clear the arm that return set, or a return under another string would never re-arm it
    and the order the mint closed would rest until a startup. A mint's arm it does clear, and an
    entry held down under a string no `CONNECTED` matches holds every later mint's arm off, the
    cost the spec names."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.CANCELED))
    ex, client, clock = _unanswered_after_a_cut(tmp_path, venue_orders=venue, venue_cancel=_VenueCancel())
    _reconnect(ex)  # the data socket down and back: the return arms the pass
    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-user-streams"))
    assert (ex._reread_tries, set(ex._sockets_down)) == (executor_module._REREAD_ATTEMPTS, {"kraken-spot-user-streams"})

    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)

    assert len(venue.calls) == 1 and _record(tmp_path)["submitted"][0]["state"] == "canceled"
    ex.on_socket_state(_socket(SocketState.CONNECTED, "another-string"))  # a return under another string arms nothing
    ex._arm_reread_after_mint()  # and the entry it left holds a mint's arm off
    assert (ex._reread_tries, set(ex._sockets_down)) == (0, {"kraken-spot-user-streams"})


@pytest.mark.parametrize(
    "venue_status, venue_filled", [(OrderStatus.PARTIALLY_FILLED, "0.0004"), (OrderStatus.FILLED, "the ordered quantity")]
)
def test_a_fill_the_stream_replays_after_the_pass_repaired_the_row_adds_nothing_and_trips_nothing(
    tmp_path, venue_status, venue_filled
):
    """F2's part-filled maker, the order the pass exists for, with the execution stream resubscribing
    behind the data socket's return: the pass repairs the row from the venue's report and re-cancels
    it, or settles it `filled`, and the stream then replays the fill the repair already carries --
    whether it does on this wheel is unmeasured, F2's Record reading it, and the replay here is
    delivered by hand. A fill credits the row with what the Cache's order holds beyond it, so the
    replay adds nothing: the event's quantity would read the row at twice the venue's figure, latch
    the kill switch at the next startup on a withdrawal that never happened, and on a whole fill's
    replay trip it on an overfill at once. The `fill` line keeps the stream's own quantity and
    carries what the cap credited the row, 0.0, the figure the ledger's readers count into `held`,
    the repair's `reconciled` line already carrying the fill."""
    venue = _VenueOrders()
    ex, client, clock = _unanswered_after_a_cut(tmp_path, venue_orders=venue, venue_cancel=_VenueCancel())
    ordered = executor_module._ordered_qty(_record(tmp_path)["submitted"][0])
    filled = ordered if venue_filled == "the ordered quantity" else float(venue_filled)
    venue.reports.append(_report(_TXID, venue_status, filled_qty=f"{filled:.8f}", quantity=f"{ordered:.8f}"))
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    _reconnect(ex)
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)
    row = _record(tmp_path)["submitted"][0]
    settled = "canceled" if venue_status is OrderStatus.PARTIALLY_FILLED else "filled"
    assert (row["state"], row["filled_qty"]) == (settled, filled)

    order = client.cache.order(ClientOrderId("O-1"))
    replay = _fill("O-1", filled, venue_order_id=VenueOrderId(_TXID))
    order.apply(replay)
    ex.on_order_event(replay)

    row = _record(tmp_path)["submitted"][0]
    assert (row["state"], row["filled_qty"]) == (settled, filled)
    assert (row["events"][-1]["event"], row["events"][-1]["qty"], row["events"][-1]["credited"]) == ("fill", filled, 0.0)
    assert not _kill_file(tmp_path).exists() and metrics.orders == (["filled"] if settled == "filled" else [])
    later_status = OrderStatus.CANCELED if settled == "canceled" else OrderStatus.FILLED
    later = _VenueOrders(_report(_TXID, later_status, filled_qty=f"{filled:.8f}", quantity=f"{ordered:.8f}"))
    ex2 = _executor(tmp_path, client=StubClient(StubCache()), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=later)
    ex2.on_timer(NOW + timedelta(minutes=10))
    assert not _kill_file(tmp_path).exists()  # the next startup reads the venue's figure and the row's as one


def test_a_fill_after_the_pass_re_cancelled_an_adopted_order_completes_its_row_on_the_passs_own_mirror(tmp_path):
    """The adopted path's row sits in `_attached` under its txid, the id the Cache names the order by,
    from the startup's mirror; the pass reads fresh rows from the ledger and re-attaches each under
    the Cache order's own id too, so a later fill reads the pass's row and not the startup's stale
    copy. The stream then replays the fill the repair carries, adding nothing, and delivers one
    beyond it, which completes the row on the pass's figure and counts once."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    order = _resting_limit_order(_TXID, quantity="0.001", venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[order]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0006", quantity="0.001"))
    ex = _executor(
        tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, venue_cancel=_VenueCancel()
    )
    ex.on_timer(NOW)
    _deliver_external_event(ex, client, _event(OrderCanceled, client_order_id=_TXID, reconciliation=True))
    ex.on_timer(NOW + timedelta(seconds=5))  # the mint armed the pass: the row is repaired to 0.0006 and re-cancelled
    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], row["filled_qty"]) == ("canceled", 0.0006)
    assert ex._attached[_TXID][1] is ex._attached["O-opener"][1]  # one row dict under both ids
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)

    _deliver_external_event(ex, client, _fill(_TXID, 0.0006, venue_order_id=VenueOrderId(_TXID)))  # the replay
    _deliver_external_event(ex, client, _fill(_TXID, 0.0004, venue_order_id=VenueOrderId(_TXID), trade_id="T-2"))  # beyond it

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], metrics.orders) == ("filled", ["filled"])
    assert row["filled_qty"] == pytest.approx(0.001)
    # `credited` only where the cap moved the row by less: the replay's line carries 0.0, the fill beyond it none.
    assert [(e["qty"], e.get("credited")) for e in row["events"] if e.get("event") == "fill"] == [(0.0006, 0.0), (0.0004, None)]
    assert not _kill_file(tmp_path).exists()


def test_a_fill_beyond_the_passs_repair_that_the_cache_holds_whole_is_credited_whole_and_its_line_carries_no_credited(tmp_path):
    """The cap reads the Cache order's figure less the row's, two sums a float's rounding apart: the
    Cache at 0.0003 after a 0.0001 fill, less the row's 0.0002, reads 9.999999999999996e-05, which
    written as `credited` would tell the ledger's readers the fill moved the row by less than it did.
    A credit within `_OVERFILL_TOLERANCE` of the fill's quantity is that quantity, the sweep's own dead
    band, so the line carries none."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    order = _resting_limit_order(_TXID, quantity="0.001", venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[order]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0002", quantity="0.001"))
    ex = _executor(
        tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, venue_cancel=_VenueCancel()
    )
    ex.on_timer(NOW)
    _deliver_external_event(ex, client, _event(OrderCanceled, client_order_id=_TXID, reconciliation=True))
    ex.on_timer(NOW + timedelta(seconds=5))  # the mint armed the pass: the row is repaired to 0.0002 and re-cancelled

    _deliver_external_event(ex, client, _fill(_TXID, 0.0002, venue_order_id=VenueOrderId(_TXID)))  # the replay
    _deliver_external_event(ex, client, _fill(_TXID, 0.0001, venue_order_id=VenueOrderId(_TXID), trade_id="T-2"))  # beyond it

    row = _record(tmp_path, earlier)["submitted"][0]
    assert [(e["qty"], e.get("credited")) for e in row["events"] if e.get("event") == "fill"] == [(0.0002, 0.0), (0.0001, None)]
    assert row["filled_qty"] == pytest.approx(0.0003)


def test_a_mint_landing_detached_after_the_cancelling_deadline_stranded_the_intent_arms_the_pass_which_re_cancels_the_order(
    tmp_path,
):
    """The third mint site: the `cancelling` deadline fires on the first tick after 30 s and the
    library's mint, past its own in-flight budget, can land later, so a tick between the two strands
    the intent first and the minted terminal lands detached, for an order no intent holds. It arms
    the pass as the other two sites do, and the next tick reads the venue and re-cancels the order
    still resting; without the arm the row would stay `accepted` and the order rest until a
    socket's return or a startup."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex, client, clock = _resting_executor(
        tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)], venue_orders=venue, venue_cancel=cancel
    )
    order = _resting_limit_order("O-1", venue_order_id=_TXID)
    _hold_in_cache(client, order)
    ex.on_order_event(_event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID)))
    clock.now = NOW + timedelta(seconds=31)
    ex.on_timer(clock.now)  # quote silence: the cancel goes out
    for _ in range(7):  # 35 s on, past `_ACK_WAIT`: the deadline strands the intent first
        clock.now += timedelta(seconds=5)
        ex.on_timer(clock.now)
    assert (_intent_outcome(tmp_path), ex._active) == ("ambiguous", None)
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)  # the strand's own arm: the order reads answered so far, and the pass reads nothing for it
    assert (ex._reread_tries, venue.calls) == (0, [])
    minted = _event(OrderCanceled, client_order_id="O-1", reconciliation=True)
    order.apply(minted)
    ex.on_order_event(minted)
    assert ex._reread_tries == executor_module._REREAD_ATTEMPTS  # the detached site armed it

    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)

    assert len(venue.calls) == 1 and cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")]
    row = _record(tmp_path)["submitted"][0]
    assert (row["state"], row["events"][-1]["event"]) == ("canceled", "recancelled")
    assert _intent_outcome(tmp_path) == "ambiguous"


def test_a_returns_arm_pending_behind_a_live_intent_is_cleared_by_the_cut_and_the_return_settles_the_row(tmp_path):
    """The execution socket drops and returns while an order rests, about hourly on this wheel: its
    return arms the pass, which waits behind the live intent. Then the cut: both endpoints report
    down, the quote silence sends the one cancel into it, and the engine mints the terminal. The
    arming endpoint's own drop cleared its arm, so nothing is read into the cut -- an arm every drop
    but its own left standing would read into it and page the CRITICAL over an order the return
    then settles -- and the return arms the pass, which settles the row. Past the grace the watchdog
    freezes, its one CRITICAL the only line at ERROR or above, and its sweep finds nothing open: the
    real Cache lists the minted order closed. The return's pass lifts the freeze on its own tick. The
    drops here lead the mint; the case below takes F2's order, the timeout ahead of the first drop."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex, client, clock = _resting_executor(
        tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)], venue_orders=venue, venue_cancel=cancel
    )
    order = _resting_limit_order("O-1", venue_order_id=_TXID)
    _hold_in_cache(client, order)
    ex.on_order_event(_event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID)))
    _reconnect(ex, "kraken-spot-user-streams")
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)
    assert venue.calls == [] and ex._reread_tries == executor_module._REREAD_ATTEMPTS  # the intent is live: the arm waits
    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-data-streams"))
    assert ex._reread_tries == executor_module._REREAD_ATTEMPTS  # another endpoint's drop leaves it
    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-user-streams"))
    assert ex._reread_tries == 0  # its own endpoint's drop clears it
    clock.now = NOW + timedelta(seconds=31)
    ex.on_timer(clock.now)  # quote silence: the one cancel goes out into the cut
    assert [str(cid) for cid in client.canceled] == ["O-1"]
    minted = _event(OrderCanceled, client_order_id="O-1", reconciliation=True)
    order.apply(minted)
    client.cache._open_orders.remove(order)
    client.cache._closed_orders.append(order)
    ex.on_order_event(minted)
    with _executor_errors(level=logging.WARNING) as records:
        clock.now += timedelta(seconds=5)
        ex.on_timer(clock.now)  # 31 s after both drops: the freeze
        assert ex._frozen
        for _ in range(2):
            clock.now += timedelta(seconds=5)
            ex.on_timer(clock.now)
    assert venue.calls == [] and [str(cid) for cid in client.canceled] == ["O-1"]
    assert [r.getMessage() for r in records if r.levelno >= logging.ERROR] == [
        "the execution watchdog froze the loop -- socket kraken-spot-data-streams, kraken-spot-user-streams down past "
        "the 30s grace: a cancel is sent for the active intent's order and each order the Cache holds open, a resting "
        "intent revoked with socket_down, and every new intent is refused until the sockets are back and the re-read "
        "pass has settled, or on a disarmed engine whose ledger holds no open or ambiguous row until the sockets are back"
    ]

    ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-data-streams"))
    ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-user-streams"))
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)

    assert len(venue.calls) == 1 and cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")]
    assert _record(tmp_path)["submitted"][0]["state"] == "canceled" and not ex._frozen


def test_a_returns_arm_pending_behind_a_live_intent_that_the_other_endpoints_drop_left_standing_is_closed_by_its_first_failed_read_into_the_cut(
    tmp_path,
):
    """The case above in F2's order: the timeout ahead of the first `DISCONNECTED`, and the execution
    socket's own drop, the one that clears the arm its return set, later, its time unmeasured. The
    mint ends the intent, so nothing holds the arm back when the data socket reports down, and the
    tick reads into the cut: the first read that fails while an endpoint is held down
    closes the arm at WARNING -- one read, no CRITICAL -- where a budget spent into the cut would
    page over an order the return then settles. The return arms three again and settles the row."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex, client, clock = _resting_executor(
        tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)], venue_orders=venue, venue_cancel=cancel
    )
    order = _resting_limit_order("O-1", venue_order_id=_TXID)
    _hold_in_cache(client, order)
    ex.on_order_event(_event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID)))
    _reconnect(ex, "kraken-spot-user-streams")
    clock.now = NOW + timedelta(seconds=31)
    ex.on_timer(clock.now)  # quote silence: the one cancel goes out into the cut, the return's arm waiting behind the intent
    assert [str(cid) for cid in client.canceled] == ["O-1"] and venue.calls == []
    minted = _event(OrderCanceled, client_order_id="O-1", reconciliation=True)
    order.apply(minted)
    ex.on_order_event(minted)
    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-data-streams"))
    assert (ex._active, ex._reread_tries, ex._reread_armed_by) == (
        None,
        executor_module._REREAD_ATTEMPTS,
        "kraken-spot-user-streams",
    )
    venue._raises = RuntimeError("dns")
    with _executor_errors(level=logging.WARNING) as records:
        for _ in range(3):
            clock.now += timedelta(seconds=5)
            ex.on_timer(clock.now)

    assert len(venue.calls) == 1 and (ex._reread_tries, ex._reread_armed_by) == (0, None)
    lines = [r for r in records if "re-read pass could not read" in r.getMessage()]
    assert [r.levelno for r in lines] == [logging.WARNING]
    assert "while socket kraken-spot-data-streams is down -- the arm closes" in lines[0].getMessage()

    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-user-streams"))
    venue._raises = None
    ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-data-streams"))
    ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-user-streams"))
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)

    assert len(venue.calls) == 2 and cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")]
    assert _record(tmp_path)["submitted"][0]["state"] == "canceled"


def test_a_row_the_read_has_no_order_for_is_marked_once_and_left_out_of_the_passs_later_arms(tmp_path):
    """A row whose txid the venue read does not return -- a closed order the adapter cannot resolve
    -- no read of this process settles: the pass marks it `ambiguous` with the unmatched event, once,
    its CRITICAL the operator's line, and leaves it out of every later arm, where re-reading it on
    each socket return, about hourly on this wheel, would page the same line each time over a row
    already read. A startup inside the re-attach window reads it again, the startup's own rule."""
    venue = _VenueOrders()
    ex, client, clock = _unanswered_after_a_cut(tmp_path, venue_orders=venue, venue_cancel=_VenueCancel())
    _reconnect(ex)
    clock.now += timedelta(seconds=5)
    marked_at = clock.now
    with _executor_errors() as records:
        ex.on_timer(clock.now)
        _reconnect(ex)
        clock.now += timedelta(seconds=5)
        ex.on_timer(clock.now)

    assert len(venue.calls) == 1
    assert [r.getMessage() for r in records] == [
        f"ledgered order O-1 matches no venue order -- the venue's order read has no order {_TXID}; its row is marked ambiguous"
    ]
    row = _record(tmp_path)["submitted"][0]
    assert row["state"] == "ambiguous"
    assert [e for e in row["events"] if e.get("type") == "ambiguous"] == [
        {"type": "ambiguous", "at": marked_at.isoformat(), "what": f"the venue's order read has no order {_TXID}"}
    ]


def test_a_fill_after_the_re_cancel_on_a_cache_behind_the_venues_report_is_credited_beyond_the_caches_lag_alone(tmp_path):
    """The cut's partial never reaches the stream, so the Cache's order holds nothing of the 0.0004
    the pass repaired the row to from the report; a 0.0003 fill landing between the pass's read and
    its cancel is then delivered, and the cap credits what the Cache holds beyond the row -- nothing,
    the Cache behind by more than the fill, the cap unable to tell it from a replay. The row keeps
    the report's figure with the `fill` line carrying the fill and `credited` 0.0: the shortfall the
    row keeps, and a reader counting the line by `credited` with it."""
    venue = _VenueOrders()
    ex, client, clock = _unanswered_after_a_cut(tmp_path, venue_orders=venue, venue_cancel=_VenueCancel())
    ordered = executor_module._ordered_qty(_record(tmp_path)["submitted"][0])
    venue.reports.append(_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.00040000", quantity=f"{ordered:.8f}"))
    _reconnect(ex)
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)
    row = _record(tmp_path)["submitted"][0]
    assert (row["state"], row["filled_qty"]) == ("canceled", 0.0004)

    order = client.cache.order(ClientOrderId("O-1"))
    later = _fill("O-1", 0.0003, venue_order_id=VenueOrderId(_TXID), trade_id="T-2")
    order.apply(later)
    ex.on_order_event(later)

    row = _record(tmp_path)["submitted"][0]
    assert (row["state"], row["filled_qty"], float(order.filled_qty)) == ("canceled", 0.0004, 0.0003)
    moving = [(e["event"], e["qty"], e.get("credited")) for e in row["events"] if e.get("event") in ("fill", "reconciled")]
    assert moving == [("reconciled", 0.0004, None), ("fill", 0.0003, 0.0)]


def test_a_plan_dropped_during_a_cut_starts_behind_the_re_cancel_on_the_same_tick(tmp_path):
    """The tick runs the pass before the pickup and the pump: a plan dropped while the sockets were
    down starts on the tick after the return, once the pass has re-cancelled the order the cut left
    resting, and never ahead of it. The pump first would arm its intent, and the pass, which waits
    for nothing of this process in flight, would wait behind that plan's every intent."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex, client, clock = _unanswered_after_a_cut(tmp_path, venue_orders=venue, venue_cancel=cancel)
    ex.on_socket_state(_socket(SocketState.DISCONNECTED))
    _drop_plan(tmp_path, _plan_dict(plan_id="p-2", created_at=clock.now))
    ex.on_socket_state(_socket(SocketState.CONNECTED))
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)

    assert cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")] and ex._active is not None
    assert _record(tmp_path)["submitted"][0]["state"] == "canceled"


@pytest.mark.parametrize(
    "unreadable, expected_state, expected_warnings",
    [
        # The healthy read, and it is what makes the fixture non-degenerate: the same event, the
        # same row, and the two arms end on DIFFERENT states.
        (False, "canceled", []),
        (True, "accepted", ["the venue order behind O-attached could not be read -- its row keeps the state it has"]),
    ],
)
def test_an_unreadable_cache_costs_the_terminal_state_and_never_the_event(tmp_path, unreadable, expected_state, expected_warnings):
    """A Cache read that RAISES must cost the row its terminal state and nothing else.

    No read here raises in production, since the executor reads through the handle taken at
    construction -- the borrow was the client's, inside its own command's dispatch, never the
    Cache's -- so this is the arm for a read failing for any other reason. Letting it escape would
    abandon the whole handler, and with it the forensic event payload, to decide a state the event
    never carried -- so the event still appends, the entry stays attached, and the row keeps the
    state it has. Read as a pair: without the readable arm an unconditional `None` would pass, and
    without the raising arm a narrowed `except` is invisible."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-attached", reduce_only=True, when=earlier)
    cache = _UnreadableOrderCache(open_orders=[_resting_limit_order("O-attached")])
    client = StubClient(cache)
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))
    ex.on_timer(NOW)
    assert "O-attached" in ex._attached  # a construction that attached nothing proves nothing below
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)

    # The venue's own order takes the event first, exactly as `_deliver_external_event` does -- then
    # the read the handler takes afterwards is the one under test.
    event = _canceled("O-attached")
    cache.order(ClientOrderId("O-attached")).apply(event)
    cache.fail_order_reads = unreadable
    with _executor_errors(level=logging.WARNING) as records:
        ex.on_external_order_event(event)

    assert cache.refused == (1 if unreadable else 0)  # the branch under test was the one that ran
    assert [r.getMessage() for r in records] == expected_warnings
    assert all(r.exc_info is not None for r in records)  # logged with the traceback, not bare
    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["state"] == expected_state
    assert row["events"] == [{"type": "OrderCanceled", "at": NOW.isoformat()}]  # evidence, either way
    assert row["filled_qty"] == 0.0
    assert ex._attached["O-attached"][1]["state"] == expected_state  # the mirror stays with the row
    assert metrics.external == ["matched"]
    assert not _kill_file(tmp_path).exists()


def test_the_external_handler_logs_and_continues_when_the_ledger_write_raises(tmp_path, monkeypatch):
    """A raise out of this handler is the event loop's problem, not this process's to take -- so the
    one thing on this path that touches disk is made to fail and the handler must swallow it, loudly.
    Guard-proving: the failure is constructed, and WHICH log line fired is read, not just that one
    did."""
    ex, _client, _earlier = _adopted_executor(tmp_path)
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)

    def _raise(*args, **kwargs):
        raise OSError("read-only file system")

    monkeypatch.setattr(executor_module, "update_submitted_row", _raise)
    with _executor_errors() as records:
        ex.on_external_order_event(_fill("O-attached", 0.0004))

    assert [r.getMessage() for r in records] == ["executor external-order-event handling raised -- continuing"]
    assert records[0].exc_info is not None  # logger.exception, so the traceback is in the record
    assert metrics.external == ["matched"]
    assert not _kill_file(tmp_path).exists()


def _rest_cancel_re_read_while_its_cancel_is_out(tmp_path, *, venue_orders=None, venue_cancel=None):
    """A `rest-cancel` order accepted under `_TXID`, its one cancel out, and the library's flagged re-read
    acceptance applied to the Cache's order: ACCEPTED again, out of flight, the acceptance not yet delivered."""
    ex, client, clock = _resting_executor(
        tmp_path, intents=[_intent(mode="rest-cancel")], venue_orders=venue_orders, venue_cancel=venue_cancel
    )
    order = _resting_limit_order("O-1", venue_order_id=_TXID)
    _hold_in_cache(client, order)
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex.on_order_event(_event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID)))
    assert [str(cid) for cid in client.canceled] == ["O-1"] and metrics.orders == ["accepted"]
    order.apply(_event(OrderPendingCancel, client_order_id="O-1"))
    re_read = _event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID), reconciliation=True)
    order.apply(re_read)
    return ex, client, clock, metrics, re_read


def test_a_flagged_acceptance_while_the_cancel_is_out_is_recorded_and_moves_nothing(tmp_path):
    ex, client, clock, metrics, re_read = _rest_cancel_re_read_while_its_cancel_is_out(tmp_path)
    deadline = ex._active.phase_deadline
    clock.now += timedelta(seconds=10)

    ex.on_order_event(re_read)

    assert [str(cid) for cid in client.canceled] == ["O-1"] and metrics.orders == ["accepted"]
    row = _record(tmp_path)["submitted"][0]
    assert row["state"] == "accepted"
    assert row["events"][-1] == {
        "type": "OrderAccepted",
        "at": clock.now.isoformat(),
        "reconciliation": True,
        "venue_order_id": _TXID,
    }
    assert (ex._active.phase, ex._active.phase_deadline) == ("cancelling", deadline)


def test_a_flagged_acceptance_with_no_cancel_out_takes_the_acceptance_arm(tmp_path):
    """The negative: the same flagged event on an order nobody asked to cancel is its acceptance."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)])
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)

    ex.on_order_event(_event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID), reconciliation=True))

    row = _record(tmp_path)["submitted"][0]
    assert (row["state"], metrics.orders, ex._active.venue_order_id) == ("accepted", ["accepted"], _TXID)
    assert row["events"][-1] == {"type": "OrderAccepted", "at": clock.now.isoformat(), "venue_order_id": _TXID}


def test_the_cancelling_deadline_after_a_flagged_acceptance_sends_the_pass_to_the_order_which_it_re_cancels(tmp_path):
    """After the re-read acceptance the order reads ACCEPTED and out of flight, so no timeout event follows: the
    `cancelling` deadline's strand is what arms the pass, and the pass reads the open copy as an unanswered cancel."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex, client, clock, metrics, re_read = _rest_cancel_re_read_while_its_cancel_is_out(
        tmp_path, venue_orders=venue, venue_cancel=cancel
    )
    ex.on_order_event(re_read)
    for _ in range(7):  # 35 s, past `_ACK_WAIT`
        clock.now += timedelta(seconds=5)
        ex.on_timer(clock.now)
    assert (_intent_outcome(tmp_path), ex._active, cancel.calls) == ("ambiguous", None, [])

    clock.now += timedelta(seconds=5)
    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(clock.now)

    assert cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")] and [str(cid) for cid in client.canceled] == ["O-1"]
    assert _record(tmp_path)["submitted"][0]["state"] == "canceled"
    assert [r.getMessage() for r in records if r.getMessage().startswith("re-cancelled")] == [
        f"re-cancelled O-1 (Kraken {_TXID}) -- it rested at Kraken (ACCEPTED) after a cancel this engine could not get "
        "answered; its row reads canceled"
    ]


def _stuck_in_flight(client, *, stamped_at=None):
    """A real order held PENDING_CANCEL in the Cache, its last event stamped `stamped_at`, or unstamped."""
    order = _resting_limit_order("O-stuck", venue_order_id="OSTUCK-AAAAA-BBBBBB")
    stamp = 0 if stamped_at is None else _unix_nanos(stamped_at)
    order.apply(_event(OrderPendingCancel, client_order_id="O-stuck", ts_event=stamp, ts_init=stamp))
    assert order.is_inflight and order.ts_last == stamp
    _hold_in_cache(client, order)


def test_the_pass_stops_waiting_on_an_order_the_library_has_stopped_asking_about_and_names_it_once(tmp_path):
    """A cancel by client id nobody answered, or a submission the library retained, reads in flight for good. The
    pass waits on it for `_INFLIGHT_SETTLED` from its last event -- the library's whole ladder and more -- and then
    runs, the order named at WARNING once however many ticks follow."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex, client, clock = _unanswered_after_a_cut(tmp_path, venue_orders=venue, venue_cancel=cancel)
    since = clock.now
    _stuck_in_flight(client, stamped_at=since)
    _reconnect(ex)

    with _executor_errors(level=logging.WARNING) as records:
        for _ in range(11):  # 55 s: the library may still be asking
            clock.now += timedelta(seconds=5)
            ex.on_timer(clock.now)
        assert venue.calls == [] and cancel.calls == []
        for _ in range(3):  # 60 s and on
            clock.now += timedelta(seconds=5)
            ex.on_timer(clock.now)
        _reconnect(ex)  # a second arm reads the in-flight orders again, past the same order
        clock.now += timedelta(seconds=5)
        ex.on_timer(clock.now)
        assert ex._reread_tries == 0

    assert len(venue.calls) == 1 and cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")]
    assert [r.getMessage() for r in records if "nothing waits on it" in r.getMessage()] == [
        f"order O-stuck has read PENDING_CANCEL and in flight since {since.isoformat()} with no answer -- nothing waits on it"
    ]


def test_an_in_flight_order_whose_stamp_reads_zero_holds_the_pass_however_long_it_has_stood(tmp_path):
    """The negative: a stamp of zero ages nothing, so the order counts as in flight and the pass waits."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    ex, client, clock = _unanswered_after_a_cut(tmp_path, venue_orders=venue, venue_cancel=_VenueCancel())
    _stuck_in_flight(client)
    _reconnect(ex)

    with _executor_errors(level=logging.WARNING) as records:
        for _ in range(24):  # two minutes
            clock.now += timedelta(seconds=5)
            ex.on_timer(clock.now)

    assert venue.calls == [] and ex._reread_tries == executor_module._REREAD_ATTEMPTS
    assert [r.getMessage() for r in records if "nothing waits on it" in r.getMessage()] == []


# --- a cancel nobody answered with another event between it and the evidence -------------------------------------


def _stamped(kind, client_order_id, when, **overrides):
    """`kind` for `client_order_id` stamped `when`, the instant `_waited_on` ages an order in flight from."""
    stamp = _unix_nanos(when)
    return _event(kind, client_order_id=client_order_id, ts_event=stamp, ts_init=stamp, **overrides)


def _take(ex, order, event):
    """Deliver `event` on the own topic as the library does: the Cache's order takes it first."""
    order.apply(event)
    ex.on_order_event(event)


_TIMED_OUT = "OrderCancelRejected was reconciled, not received -- the venue never answered"
_DEADLINE = "no venue answer within 30s of the cancelling"
_PASSES_LINE = (
    f"re-cancelled O-1 (Kraken {_TXID}) -- it rested at Kraken (%s) after a cancel this engine could not get answered; "
    "its row reads canceled"
)


def _a_fill_while_the_cancel_is_out(tmp_path, *, mode, first, venue_orders, venue_cancel):
    """The plan's own order, accepted under `_TXID`, its one cancel out -- `rest-cancel`'s at the acceptance, the
    other modes' at the quote's silence -- then a 0.0004 fill of its 0.001 and the library's flagged rejection of the
    cancel. `first` is which of the timeout's rejection and the `cancelling` deadline ends the intent: with the
    deadline first the rejection lands detached, and with it ahead of the fill the fill does too."""
    extra = {} if mode != "rest-hold" else {"offset_pct": 5.0, "hold_minutes": 45}
    ex, client, clock = _resting_executor(
        tmp_path, intents=[_intent(mode=mode, **extra)], venue_orders=venue_orders, venue_cancel=venue_cancel
    )
    order = _resting_limit_order("O-1", quantity="0.001", venue_order_id=_TXID)
    _hold_in_cache(client, order)
    ex.on_order_event(_event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID)))
    if mode != "rest-cancel":
        clock.now = NOW + timedelta(seconds=31)
        ex.on_timer(clock.now)  # quote silence
    assert [str(cid) for cid in client.canceled] == ["O-1"] and ex._active.phase == "cancelling"
    order.apply(_stamped(OrderPendingCancel, "O-1", clock.now))
    fill = _fill("O-1", 0.0004, venue_order_id=VenueOrderId(_TXID))
    rejected = _stamped(OrderCancelRejected, "O-1", clock.now, reason="INFLIGHT_TIMEOUT", reconciliation=True)

    def past_the_deadline():
        for _ in range(7):  # 35 s, past `_ACK_WAIT`
            clock.now += timedelta(seconds=5)
            ex.on_timer(clock.now)
        assert (_intent_outcome(tmp_path), ex._active, _intent_entry(tmp_path, 0)["reasons"]) == ("ambiguous", None, [_DEADLINE])

    if first == "the-deadline-ahead-of-the-fill":
        past_the_deadline()
    client.cache.apply_fill("BTC/EUR", fill)
    _take(ex, order, fill)
    assert (order.status, order.is_inflight) == (OrderStatus.PENDING_CANCEL, True)  # the fill leaves the cancel out
    if first == "the-deadline":
        past_the_deadline()
    assert venue_orders.calls == [] and executor_module._cancel_unanswered(order) is False  # in flight: nothing is read yet
    _take(ex, order, rejected)
    assert (order.status, order.is_inflight) == (OrderStatus.PARTIALLY_FILLED, False)
    assert [type(e).__name__ for e in order.events()][-3:] == ["OrderPendingCancel", "OrderFilled", "OrderCancelRejected"]
    reasons = [_TIMED_OUT] if first == "the-timeout" else [_DEADLINE]
    assert (_intent_outcome(tmp_path), ex._active, _intent_entry(tmp_path, 0)["reasons"]) == ("ambiguous", None, reasons)
    assert ex._reread_tries == executor_module._REREAD_ATTEMPTS and venue_cancel.calls == []
    return ex, client, clock


_LADDER_MODES = ["execute", "rest-hold", "rest-cancel"]
_ENDED_BY = ["the-timeout", "the-deadline", "the-deadline-ahead-of-the-fill"]


@pytest.mark.parametrize("first", _ENDED_BY)
@pytest.mark.parametrize("mode", _LADDER_MODES)
def test_a_fill_between_the_cancel_and_its_timeout_leaves_the_remainder_to_the_pass_which_re_cancels_it(tmp_path, mode, first):
    """The fill, not the flagged rejection, is the event behind the pending cancel."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0004"))
    cancel = _VenueCancel()
    ex, client, clock = _a_fill_while_the_cancel_is_out(tmp_path, mode=mode, first=first, venue_orders=venue, venue_cancel=cancel)

    clock.now += timedelta(seconds=5)
    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(clock.now)

    assert venue.calls == [_boundary(NOW) - timedelta(hours=1)]
    assert cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")]
    assert [str(cid) for cid in client.canceled] == ["O-1"]  # no second cancel through the handle
    row = _record(tmp_path)["submitted"][0]
    assert (row["state"], row["filled_qty"]) == ("canceled", 0.0004)
    assert row["events"][-1] == {"event": "recancelled", "at": clock.now.isoformat(), "venue_order_id": _TXID}
    assert [r.getMessage() for r in records if r.getMessage().startswith("re-cancelled")] == [_PASSES_LINE % "PARTIALLY_FILLED"]
    assert _intent_outcome(tmp_path) == "ambiguous"
    if first != "the-deadline-ahead-of-the-fill":  # a fill that reached the intent before its strand is on both records
        assert _intent_entry(tmp_path, 0)["filled_qty"] == row["filled_qty"]
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)
    assert len(venue.calls) == 1 and ex._reread_tries == 0  # the arm is consumed


@pytest.mark.parametrize("mode", _LADDER_MODES)
def test_a_remainder_kraken_reports_closed_behind_a_fill_and_a_timed_out_cancel_is_settled_from_the_report(tmp_path, mode):
    """Kraken executed the cancel and its answer was lost: the report is closed, the row takes its state and figure,
    and no cancel is sent."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.CANCELED, filled_qty="0.0004"))
    cancel = _VenueCancel()
    ex, client, clock = _a_fill_while_the_cancel_is_out(
        tmp_path, mode=mode, first="the-timeout", venue_orders=venue, venue_cancel=cancel
    )

    clock.now += timedelta(seconds=5)
    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(clock.now)

    assert len(venue.calls) == 1 and cancel.calls == [] and [str(cid) for cid in client.canceled] == ["O-1"]
    row = _record(tmp_path)["submitted"][0]
    assert (row["state"], row["filled_qty"]) == ("canceled", 0.0004)
    assert [r.getMessage() for r in records if "stale open copy" in r.getMessage()] == [
        "order O-1 is canceled at the venue -- its stale open copy stays in the Cache and no cancel is sent"
    ]


def test_a_cancel_the_venue_refused_behind_a_fill_puts_no_row_in_the_re_read_pass(tmp_path):
    """The negative: the same fill behind the same pending cancel, the rejection the venue's own. Its answer is the
    refused-cancel arm's, and a socket's return reads nothing more for the row."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0004"))
    cancel = _VenueCancel()
    ex, client, clock = _resting_executor(
        tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)], venue_orders=venue, venue_cancel=cancel
    )
    order = _resting_limit_order("O-1", quantity="0.001", venue_order_id=_TXID)
    _hold_in_cache(client, order)
    ex.on_order_event(_event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID)))
    clock.now = NOW + timedelta(seconds=31)
    ex.on_timer(clock.now)
    order.apply(_event(OrderPendingCancel, client_order_id="O-1"))
    fill = _fill("O-1", 0.0004, venue_order_id=VenueOrderId(_TXID))
    client.cache.apply_fill("BTC/EUR", fill)
    _take(ex, order, fill)
    _take(ex, order, _event(OrderCancelRejected, client_order_id="O-1", reason="EOrder:Unknown order"))
    assert (order.status, order.is_inflight, _intent_outcome(tmp_path)) == (OrderStatus.PARTIALLY_FILLED, False, "ambiguous")
    reads = len(venue.calls)  # the refused cancel's own read of Kraken's record

    _reconnect(ex)
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)

    assert len(venue.calls) == reads and cancel.calls == []
    assert _record(tmp_path)["submitted"][0]["state"] == "accepted"


def _cancelled_before_its_acceptance(tmp_path, *, mode, venue_orders, venue_cancel):
    """The plan's own order with no acknowledgement `_ACK_WAIT` after its submission: SUBMITTED in the Cache, then
    cancelled by its client order id, PENDING_CANCEL and in flight from the cancel's own instant."""
    extra = {} if mode != "rest-hold" else {"offset_pct": 5.0, "hold_minutes": 45}
    ex, client, clock = _resting_executor(
        tmp_path, intents=[_intent(mode=mode, **extra)], venue_orders=venue_orders, venue_cancel=venue_cancel
    )
    order = _unaccepted_order("O-1")
    _hold_in_cache(client, order)
    for _ in range(7):  # 35 s with a live quote on each tick: nothing but the order's age revokes it
        clock.now += timedelta(seconds=5)
        ex.on_quote(_quote())
        ex.on_timer(clock.now)
    assert [str(cid) for cid in client.canceled] == ["O-1"] and ex._active.revoke_reasons == ("no_venue_acknowledgement",)
    order.apply(_stamped(OrderPendingCancel, "O-1", clock.now))
    assert (order.status, order.is_inflight) == (OrderStatus.PENDING_CANCEL, True)
    return ex, client, clock, order


@pytest.mark.parametrize("mode", ["execute", "rest-hold"])
def test_a_late_acceptance_of_an_order_cancelled_unacknowledged_leaves_it_to_the_deadlines_pass_which_re_cancels_it(tmp_path, mode):
    """The venue's own acceptance lands after the cancel by client order id and nothing answers the cancel: the order
    reads ACCEPTED and out of flight, so the library has nothing left to time out. The `cancelling` deadline strands
    the intent and arms the pass, which reads Kraken on the next tick and re-cancels by the txid the acceptance gave."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex, client, clock, order = _cancelled_before_its_acceptance(tmp_path, mode=mode, venue_orders=venue, venue_cancel=cancel)
    clock.now += timedelta(seconds=5)
    _take(ex, order, _stamped(OrderAccepted, "O-1", clock.now, venue_order_id=VenueOrderId(_TXID)))
    assert (order.status, order.is_inflight) == (OrderStatus.ACCEPTED, False)
    assert [type(e).__name__ for e in order.events()][-2:] == ["OrderPendingCancel", "OrderAccepted"]
    assert (_record(tmp_path)["submitted"][0]["state"], ex._active.phase) == ("accepted", "cancelling")
    for _ in range(6):  # past the deadline, 30 s after the cancel
        clock.now += timedelta(seconds=5)
        ex.on_timer(clock.now)
    assert (_intent_outcome(tmp_path), ex._active, _intent_entry(tmp_path, 0)["reasons"]) == ("ambiguous", None, [_DEADLINE])
    assert venue.calls == [] and cancel.calls == []

    clock.now += timedelta(seconds=5)
    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(clock.now)

    assert venue.calls == [_boundary(NOW) - timedelta(hours=1)]
    assert cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")]
    assert [str(cid) for cid in client.canceled] == ["O-1"]  # the one cancel by client order id, and none after it
    row = _record(tmp_path)["submitted"][0]
    assert (row["state"], row["events"][-1]["event"]) == ("canceled", "recancelled")
    assert [r.getMessage() for r in records if r.getMessage().startswith("re-cancelled")] == [_PASSES_LINE % "ACCEPTED"]


@pytest.mark.parametrize("mode", ["execute", "rest-hold"])
def test_an_acceptance_landing_detached_after_the_deadlines_pass_has_run_arms_the_pass_again_which_re_cancels_the_order(
    tmp_path, mode
):
    """The acceptance is later still: the deadline strands the intent, the pass it armed waits out the order in
    flight, runs with nothing to read and closes its arm. The acceptance then lands on a row no intent holds and takes
    the order out of flight; it arms the pass, which reads Kraken and re-cancels."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex, client, clock, order = _cancelled_before_its_acceptance(tmp_path, mode=mode, venue_orders=venue, venue_cancel=cancel)
    for _ in range(12):  # the deadline 30 s after the cancel, and `_INFLIGHT_SETTLED` 60 s after it
        clock.now += timedelta(seconds=5)
        ex.on_timer(clock.now)
    assert (_intent_outcome(tmp_path), ex._active) == ("ambiguous", None)
    assert (ex._reread_tries, ex._reread_completed_at, venue.calls) == (0, clock.now, [])  # the deadline's pass ran, on nothing
    assert _record(tmp_path)["submitted"][0]["state"] == "submitting"

    clock.now += timedelta(seconds=2)
    _take(ex, order, _stamped(OrderAccepted, "O-1", clock.now, venue_order_id=VenueOrderId(_TXID)))
    assert (order.status, order.is_inflight) == (OrderStatus.ACCEPTED, False)
    assert ex._reread_tries == executor_module._REREAD_ATTEMPTS and [str(cid) for cid in client.canceled] == ["O-1"]
    clock.now += timedelta(seconds=3)
    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(clock.now)

    assert venue.calls == [_boundary(NOW) - timedelta(hours=1)]
    assert cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")] and [str(cid) for cid in client.canceled] == ["O-1"]
    row = _record(tmp_path)["submitted"][0]
    assert (row["state"], row["events"][-1]["event"]) == ("canceled", "recancelled")
    assert [r.getMessage() for r in records if r.getMessage().startswith("re-cancelled")] == [_PASSES_LINE % "ACCEPTED"]


def test_a_detached_acceptance_of_an_order_nobody_asked_to_cancel_arms_nothing(tmp_path):
    """The negative: a superseded order's acceptance lands after its replacement, no cancel in its history."""
    ex, client, clock = _resting_executor(tmp_path)
    superseded = _unaccepted_order("O-1")
    _hold_in_cache(client, superseded)
    ex.on_order_event(_rejected("O-1", "POST_ONLY_REJECTED: would cross", due_post_only=True))
    ex.on_quote(_quote())
    assert client.last_order_id == "O-2"

    _take(ex, superseded, _event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID)))

    assert (superseded.status, superseded.is_inflight, ex._reread_tries) == (OrderStatus.ACCEPTED, False, 0)
    assert _record(tmp_path)["submitted"][0]["events"][-1]["venue_order_id"] == _TXID


def test_a_detached_fill_of_an_order_nobody_asked_to_cancel_arms_nothing(tmp_path):
    """The negative: a superseded order's fill lands after its replacement, no cancel in its history."""
    ex, client, clock = _resting_executor(tmp_path)
    superseded = _unaccepted_order("O-1")
    _hold_in_cache(client, superseded)
    ex.on_order_event(_rejected("O-1", "POST_ONLY_REJECTED: would cross", due_post_only=True))
    ex.on_quote(_quote())
    assert client.last_order_id == "O-2"

    fill = _fill("O-1", 0.0004, venue_order_id=VenueOrderId(_TXID))
    client.cache.apply_fill("BTC/EUR", fill)
    _take(ex, superseded, fill)

    assert (superseded.status, superseded.is_inflight, ex._reread_tries) == (OrderStatus.PARTIALLY_FILLED, False, 0)
    assert _record(tmp_path)["submitted"][0]["filled_qty"] == 0.0004


_REFUSED_UNREAD = (
    "cancel of O-1 was REJECTED by the venue (EOrder:Unknown order), and no Kraken order id reached this engine for it, "
    "so its record was not read -- its intent ends ambiguous and the plan stops here"
)


def _the_pass_re_cancels_on_the_next_tick(tmp_path, ex, client, clock, venue, cancel, *, rested, filled=0.0):
    """One tick on: one read of Kraken, one cancel by the txid, the row `canceled` with `filled` booked."""
    clock.now += timedelta(seconds=5)
    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(clock.now)
    assert venue.calls == [_boundary(NOW) - timedelta(hours=1)]
    assert cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")]
    assert [str(cid) for cid in client.canceled] == ["O-1"]  # the one cancel by client order id, and none after it
    row = _record(tmp_path)["submitted"][0]
    assert (row["state"], row["filled_qty"], row["events"][-1]["event"]) == ("canceled", filled, "recancelled")
    assert [r.getMessage() for r in records if r.getMessage().startswith("re-cancelled")] == [_PASSES_LINE % rested]


@pytest.mark.parametrize("mode", ["execute", "rest-hold"])
def test_a_refusal_ahead_of_the_acknowledgement_leaves_the_order_the_late_acknowledgement_brings_to_the_pass_which_re_cancels_it(
    tmp_path, mode
):
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex, client, clock, order = _cancelled_before_its_acceptance(tmp_path, mode=mode, venue_orders=venue, venue_cancel=cancel)
    clock.now += timedelta(seconds=5)
    with _executor_errors(level=logging.CRITICAL) as pages:
        _take(ex, order, _stamped(OrderCancelRejected, "O-1", clock.now, reason="EOrder:Unknown order"))
    assert (order.status, order.is_inflight) == (OrderStatus.SUBMITTED, True)
    assert [r.getMessage() for r in pages if r.getMessage().startswith("cancel of")] == [_REFUSED_UNREAD]
    assert (_intent_outcome(tmp_path), ex._active) == ("ambiguous", None)
    assert _intent_entry(tmp_path, 0)["reasons"] == ["cancel rejected: EOrder:Unknown order"]
    assert (_record(tmp_path)["submitted"][0]["state"], ex._reread_tries) == ("submitting", 0)

    clock.now += timedelta(seconds=5)
    _take(ex, order, _stamped(OrderAccepted, "O-1", clock.now, venue_order_id=VenueOrderId(_TXID)))

    assert (order.status, order.is_inflight) == (OrderStatus.ACCEPTED, False)
    assert [type(e).__name__ for e in order.events()][-3:] == ["OrderPendingCancel", "OrderCancelRejected", "OrderAccepted"]
    assert ex._reread_tries == executor_module._REREAD_ATTEMPTS and venue.calls == [] and cancel.calls == []
    _the_pass_re_cancels_on_the_next_tick(tmp_path, ex, client, clock, venue, cancel, rested="ACCEPTED")
    assert _intent_entry(tmp_path, 0)["reasons"] == ["cancel rejected: EOrder:Unknown order"]


@pytest.mark.parametrize("mode", ["execute", "rest-hold"])
def test_a_refusal_and_the_acknowledgement_behind_it_both_landing_after_the_deadlines_pass_arm_the_pass_which_re_cancels_the_order(
    tmp_path, mode
):
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex, client, clock, order = _cancelled_before_its_acceptance(tmp_path, mode=mode, venue_orders=venue, venue_cancel=cancel)
    for _ in range(12):  # the deadline 30 s after the cancel, and `_INFLIGHT_SETTLED` 60 s after it
        clock.now += timedelta(seconds=5)
        ex.on_timer(clock.now)
    assert (_intent_outcome(tmp_path), ex._active, _intent_entry(tmp_path, 0)["reasons"]) == ("ambiguous", None, [_DEADLINE])
    assert (ex._reread_tries, ex._reread_completed_at, venue.calls) == (0, clock.now, [])  # the deadline's pass ran, on nothing

    clock.now += timedelta(seconds=2)
    _take(ex, order, _stamped(OrderCancelRejected, "O-1", clock.now, reason="EOrder:Unknown order"))
    assert (order.status, order.is_inflight, ex._reread_tries) == (OrderStatus.SUBMITTED, True, 0)
    _take(ex, order, _stamped(OrderAccepted, "O-1", clock.now, venue_order_id=VenueOrderId(_TXID)))

    assert (order.status, order.is_inflight) == (OrderStatus.ACCEPTED, False)
    assert ex._reread_tries == executor_module._REREAD_ATTEMPTS and venue.calls == [] and cancel.calls == []
    _the_pass_re_cancels_on_the_next_tick(tmp_path, ex, client, clock, venue, cancel, rested="ACCEPTED")
    assert (_intent_outcome(tmp_path), _intent_entry(tmp_path, 0)["reasons"]) == ("ambiguous", [_DEADLINE])


def _filled_detached_with_no_acknowledgement(tmp_path, *, mode, venue, cancel):
    """The cancel by client order id times out on an order nobody acknowledged, which ends the intent and leaves the
    order in flight; the timeout's pass runs on nothing; then a 0.0004 fill of the 0.001 carries the txid."""
    ex, client, clock, order = _cancelled_before_its_acceptance(tmp_path, mode=mode, venue_orders=venue, venue_cancel=cancel)
    clock.now += timedelta(seconds=5)
    _take(ex, order, _stamped(OrderCancelRejected, "O-1", clock.now, reason="INFLIGHT_TIMEOUT", reconciliation=True))
    assert (order.status, order.is_inflight) == (OrderStatus.SUBMITTED, True)
    assert (_intent_outcome(tmp_path), ex._active, _intent_entry(tmp_path, 0)["reasons"]) == ("ambiguous", None, [_TIMED_OUT])
    for _ in range(14):  # past `_INFLIGHT_SETTLED`, 60 s after the cancel
        clock.now += timedelta(seconds=5)
        ex.on_timer(clock.now)
    assert (ex._reread_tries, ex._reread_completed_at is not None, venue.calls) == (0, True, [])  # the timeout's pass, on nothing
    fill = _fill("O-1", 0.0004, venue_order_id=VenueOrderId(_TXID))
    client.cache.apply_fill("BTC/EUR", fill)
    _take(ex, order, fill)
    assert (order.status, order.is_inflight) == (OrderStatus.PARTIALLY_FILLED, False)
    return ex, client, clock, order


@pytest.mark.parametrize("mode", ["execute", "rest-hold"])
def test_a_fill_landing_detached_with_no_acknowledgement_ahead_arms_the_pass_which_re_cancels_the_remainder(tmp_path, mode):
    venue = _VenueOrders(_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0004"))
    cancel = _VenueCancel()
    ex, client, clock, order = _filled_detached_with_no_acknowledgement(tmp_path, mode=mode, venue=venue, cancel=cancel)

    assert ex._reread_tries == executor_module._REREAD_ATTEMPTS and venue.calls == [] and cancel.calls == []
    assert _record(tmp_path)["submitted"][0]["filled_qty"] == 0.0004
    _the_pass_re_cancels_on_the_next_tick(tmp_path, ex, client, clock, venue, cancel, rested="PARTIALLY_FILLED", filled=0.0004)
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)
    assert len(venue.calls) == 1 and ex._reread_tries == 0  # the arm is consumed


@pytest.mark.parametrize("mode", ["execute", "rest-hold"])
def test_a_second_fill_between_the_passs_cancel_and_the_venues_canceled_is_booked_once_and_sends_no_second_cancel(tmp_path, mode):
    """The order still reads resting on the unanswered cancel, so the fill arms the pass again, whose population the
    row, `canceled`, has left."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0004"))
    cancel = _VenueCancel()
    ex, client, clock, order = _filled_detached_with_no_acknowledgement(tmp_path, mode=mode, venue=venue, cancel=cancel)
    _the_pass_re_cancels_on_the_next_tick(tmp_path, ex, client, clock, venue, cancel, rested="PARTIALLY_FILLED", filled=0.0004)

    second = _fill("O-1", 0.0003, venue_order_id=VenueOrderId(_TXID), trade_id="T-2")
    client.cache.apply_fill("BTC/EUR", second)
    _take(ex, order, second)
    assert (order.status, order.is_inflight, ex._reread_tries) == (
        OrderStatus.PARTIALLY_FILLED,
        False,
        executor_module._REREAD_ATTEMPTS,
    )
    for _ in range(4):
        clock.now += timedelta(seconds=5)
        ex.on_timer(clock.now)
    assert (ex._reread_tries, len(venue.calls)) == (0, 1)  # the pass ran with no row to read Kraken for
    _take(ex, order, _stamped(OrderCanceled, "O-1", clock.now, venue_order_id=VenueOrderId(_TXID)))
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)

    assert len(venue.calls) == 1 and cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")] and [str(c) for c in client.canceled] == ["O-1"]
    row = _record(tmp_path)["submitted"][0]
    assert (row["state"], row["filled_qty"]) == ("canceled", pytest.approx(0.0007))
    assert [e.get("event") or e["type"] for e in row["events"]][-3:] == ["recancelled", "fill", "OrderCanceled"]
    assert [(e["qty"], e.get("credited")) for e in row["events"] if e.get("event") == "fill"] == [(0.0004, None), (0.0003, None)]
    assert (ex._reread_tries, order.status) == (0, OrderStatus.CANCELED)
    assert not _kill_file(tmp_path).exists()


def _opener_cancelled_at_the_start(tmp_path, order, *, venue, cancel, config=None):
    """A previous process's resting opener `order`, its row and its pending intent four hours back, cancelled
    through the handle by the startup pass, whose sweep writes the intent `revoked`."""
    earlier = NOW - timedelta(hours=4)
    cid = str(order.client_order_id)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[order]))
    ex = _executor(
        tmp_path,
        client=client,
        gate=_gate(tmp_path, GateLevel.REDUCE_ONLY),
        venue_orders=venue,
        venue_cancel=cancel,
        config=config,
    )
    ex.on_timer(NOW)
    assert [str(c) for c in client.canceled] == [cid] and _intent_outcome(tmp_path, 0, earlier) == "revoked"
    venue.calls.clear()
    return ex, client, earlier


def test_an_adopted_openers_startup_cancel_that_times_out_behind_a_fill_is_re_cancelled_by_the_pass(tmp_path):
    """The adopted path: the startup pass's cancel goes unanswered, a fill lands on the external topic while it is
    out, and the library's flagged rejection writes the row `ambiguous` at WARNING and arms the pass, which reads
    Kraken on the next tick and re-cancels the remainder."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    order = _resting_limit_order(_TXID, quantity="0.001", venue_order_id=_TXID)
    ex, client, earlier = _opener_cancelled_at_the_start(tmp_path, order, venue=venue, cancel=cancel)
    venue.reports[:] = [_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0004")]
    _deliver_external_event(ex, client, _event(OrderPendingCancel, client_order_id=_TXID))
    _deliver_external_event(ex, client, _fill(_TXID, 0.0004, side="sell", venue_order_id=VenueOrderId(_TXID)))
    assert (order.status, order.is_inflight) == (OrderStatus.PENDING_CANCEL, True)
    _deliver_external_event(
        ex, client, _event(OrderCancelRejected, client_order_id=_TXID, reason="INFLIGHT_TIMEOUT", reconciliation=True)
    )
    assert (order.status, order.is_inflight) == (OrderStatus.PARTIALLY_FILLED, False)
    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], row["filled_qty"], venue.calls) == ("ambiguous", 0.0004, [])

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW + timedelta(seconds=5))

    assert venue.calls == [_boundary(earlier) - timedelta(hours=1)]
    assert cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")] and [str(c) for c in client.canceled] == [_TXID]
    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], row["filled_qty"], row["events"][-1]["event"]) == ("canceled", 0.0004, "recancelled")
    assert [r.getMessage() for r in records if r.getMessage().startswith("re-cancelled")] == [
        f"re-cancelled O-opener (Kraken {_TXID}) -- it rested at Kraken (PARTIALLY_FILLED) after a cancel this engine could "
        "not get answered; its row reads canceled"
    ]
    assert _intent_outcome(tmp_path, 0, earlier) == "revoked"


def test_a_restored_openers_startup_cancel_that_times_out_behind_a_fill_is_re_cancelled_by_the_pass(tmp_path):
    """The restored path under the cache: the copy is this engine's own, its fill credits nothing until the venue is
    read, and the flagged rejection leaves it resting on the startup pass's unanswered cancel. The pass withholds the
    copy, repairs the row from Kraken's report and re-cancels the remainder by txid."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    order = _restored_order("O-opener")
    ex, client, earlier = _opener_cancelled_at_the_start(
        tmp_path, order, venue=venue, cancel=cancel, config=_cache_config(tmp_path)
    )
    venue.reports[:] = [_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0004")]
    order.apply(_event(OrderPendingCancel, client_order_id="O-opener"))
    _take(ex, order, _fill("O-opener", 0.0004, side="sell", venue_order_id=VenueOrderId(_TXID), trade_id="T-2"))
    assert (order.status, order.is_inflight) == (OrderStatus.PENDING_CANCEL, True)
    _take(ex, order, _event(OrderCancelRejected, client_order_id="O-opener", reason="INFLIGHT_TIMEOUT", reconciliation=True))
    assert (order.status, order.is_inflight) == (OrderStatus.PARTIALLY_FILLED, False)
    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], row["filled_qty"], venue.calls) == ("ambiguous", 0.0, [])

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW + timedelta(seconds=5))

    assert venue.calls == [_boundary(earlier) - timedelta(hours=1)]
    assert cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")] and [str(c) for c in client.canceled] == ["O-opener"]
    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], row["filled_qty"], row["events"][-1]["event"]) == ("canceled", 0.0004, "recancelled")
    assert [r.getMessage() for r in records if r.getMessage().startswith("re-cancelled")] == [
        f"re-cancelled O-opener (Kraken {_TXID}) -- it rested at Kraken (PARTIALLY_FILLED) after a cancel this engine could "
        "not get answered; its row reads canceled"
    ]
    assert ex._restored_fills == set() and _intent_outcome(tmp_path, 0, earlier) == "revoked"


@pytest.mark.parametrize("late", [OrderCancelRejected, OrderUpdated])
def test_the_venues_word_landing_after_the_timeout_ended_the_intent_leaves_the_order_to_the_pass_which_re_cancels_it(
    tmp_path, late
):
    """The timeout has ended the intent, so the venue's later word lands detached and no arm reads Kraken's record
    for it."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex, client, clock = _unanswered_after_a_cut(tmp_path, venue_orders=venue, venue_cancel=cancel)
    order = client.cache.order(ClientOrderId("O-1"))
    assert (ex._active, ex._reread_tries) == (None, executor_module._REREAD_ATTEMPTS)
    said = {"reason": "EOrder:Unknown order"} if late is OrderCancelRejected else {"quantity": order.quantity}
    _take(ex, order, _event(late, client_order_id="O-1", **said))
    assert (order.status, order.is_inflight) == (OrderStatus.ACCEPTED, False)
    assert [(type(e).__name__, e.reconciliation) for e in list(order.events())[-3:]] == [
        ("OrderPendingCancel", False),
        ("OrderCancelRejected", True),
        (late.__name__, False),
    ]
    assert venue.calls == [] and cancel.calls == []

    clock.now += timedelta(seconds=5)
    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(clock.now)

    assert venue.calls == [_boundary(NOW) - timedelta(hours=1)]
    assert cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")] and [str(cid) for cid in client.canceled] == ["O-1"]
    row = _record(tmp_path)["submitted"][0]
    assert (row["state"], row["events"][-1]["event"]) == ("canceled", "recancelled")
    assert [r.getMessage() for r in records if r.getMessage().startswith("re-cancelled")] == [_PASSES_LINE % "ACCEPTED"]


@pytest.mark.parametrize("flagged", [True, False])
def test_an_acceptance_on_the_external_topic_behind_an_adopted_orders_unanswered_cancel_arms_the_pass_which_re_cancels_it(
    tmp_path, flagged
):
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    order = _resting_limit_order(_TXID, quantity="0.001", venue_order_id=_TXID)
    ex, client, earlier = _opener_cancelled_at_the_start(tmp_path, order, venue=venue, cancel=cancel)
    _deliver_external_event(ex, client, _event(OrderPendingCancel, client_order_id=_TXID))
    assert (order.status, order.is_inflight, ex._reread_tries) == (OrderStatus.PENDING_CANCEL, True, 0)

    _deliver_external_event(
        ex, client, _event(OrderAccepted, client_order_id=_TXID, venue_order_id=VenueOrderId(_TXID), reconciliation=flagged)
    )
    assert (order.status, order.is_inflight) == (OrderStatus.ACCEPTED, False)
    assert ex._reread_tries == executor_module._REREAD_ATTEMPTS and venue.calls == []
    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW + timedelta(seconds=5))

    assert venue.calls == [_boundary(earlier) - timedelta(hours=1)]
    assert cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")] and [str(c) for c in client.canceled] == [_TXID]
    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], row["events"][-1]["event"]) == ("canceled", "recancelled")
    assert [r.getMessage() for r in records if r.getMessage().startswith("re-cancelled")] == [
        f"re-cancelled O-opener (Kraken {_TXID}) -- it rested at Kraken (ACCEPTED) after a cancel this engine could not get "
        "answered; its row reads canceled"
    ]
    assert _intent_outcome(tmp_path, 0, earlier) == "revoked"


def test_an_acceptance_on_the_external_topic_of_an_adopted_order_with_no_cancel_out_arms_nothing(tmp_path):
    """The negative: the same acceptance on an order whose history holds no pending cancel."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    order = _resting_limit_order(_TXID, quantity="0.001", venue_order_id=_TXID)
    ex, client, earlier = _opener_cancelled_at_the_start(tmp_path, order, venue=venue, cancel=_VenueCancel())

    _deliver_external_event(
        ex, client, _event(OrderAccepted, client_order_id=_TXID, venue_order_id=VenueOrderId(_TXID), reconciliation=True)
    )

    assert (order.status, order.is_inflight, ex._reread_tries) == (OrderStatus.ACCEPTED, False, 0)
    assert _record(tmp_path, earlier)["submitted"][0]["events"][-1]["type"] == "OrderAccepted"


_REFUSED_ADOPTED = (
    "cancel of adopted order %s was REJECTED by the venue -- the order may still rest, and the cancel is not re-sent: cancel it "
    "by hand on Kraken's open-orders page"
)
_REFUSED_UNHELD = (
    f"cancel of O-1 (Kraken {_TXID}) was REJECTED by the venue (EOrder:Unknown order) on an order no running intent holds "
    "-- it reads open and may still rest at Kraken: cancel it by hand on Kraken's open-orders page"
)


def _stranded_by_the_deadline(tmp_path, *, venue, cancel):
    """The order cancelled unacknowledged, its intent stranded by the deadline and the deadline's pass run on nothing."""
    ex, client, clock, order = _cancelled_before_its_acceptance(tmp_path, mode="execute", venue_orders=venue, venue_cancel=cancel)
    for _ in range(12):  # the deadline 30 s after the cancel, and `_INFLIGHT_SETTLED` 60 s after it
        clock.now += timedelta(seconds=5)
        ex.on_timer(clock.now)
    assert (_intent_outcome(tmp_path), ex._active, ex._reread_tries, venue.calls) == ("ambiguous", None, 0, [])
    clock.now += timedelta(seconds=2)
    return ex, client, clock, order


def _refused(clock, **overrides):
    return _stamped(OrderCancelRejected, "O-1", clock.now, **{"reason": "EOrder:Unknown order", **overrides})


def _ticks(ex, clock, count):
    for _ in range(count):
        clock.now += timedelta(seconds=5)
        ex.on_timer(clock.now)


def test_a_refusal_behind_the_acknowledgement_of_an_order_no_intent_holds_pages_the_hand_cancel_once(tmp_path):
    """The refusal lands inside the tick between the acknowledgement's arm and the pass: it reads as the cancel's
    answer, so the pass finds no row, and the one line is the page."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex, client, clock, order = _stranded_by_the_deadline(tmp_path, venue=venue, cancel=cancel)
    with _executor_errors(level=logging.WARNING) as records:
        _take(ex, order, _stamped(OrderAccepted, "O-1", clock.now, venue_order_id=VenueOrderId(_TXID)))
        assert (ex._reread_tries, records) == (executor_module._REREAD_ATTEMPTS, [])

        _take(ex, order, _refused(clock))
        _ticks(ex, clock, 6)

    assert [(r.levelname, r.getMessage()) for r in records] == [("CRITICAL", _REFUSED_UNHELD)]
    assert (order.status, order.is_inflight, ex._reread_tries) == (OrderStatus.ACCEPTED, False, 0)
    assert venue.calls == [] and cancel.calls == [] and [str(cid) for cid in client.canceled] == ["O-1"]
    row = _record(tmp_path)["submitted"][0]
    assert (row["state"], [e["type"] for e in row["events"]][-2:]) == ("submitting", ["OrderAccepted", "OrderCancelRejected"])
    assert not _kill_file(tmp_path).exists()


def test_a_refusal_behind_a_fill_with_no_acknowledgement_of_an_order_no_intent_holds_pages_the_hand_cancel_once(tmp_path):
    """The fill leaves the cancel out and the order in flight, so nothing arms; the refusal then takes the order out
    of flight, part-filled."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0004"))
    cancel = _VenueCancel()
    ex, client, clock, order = _stranded_by_the_deadline(tmp_path, venue=venue, cancel=cancel)
    with _executor_errors(level=logging.WARNING) as records:
        fill = _fill("O-1", 0.0004, venue_order_id=VenueOrderId(_TXID))
        client.cache.apply_fill("BTC/EUR", fill)
        _take(ex, order, fill)
        assert (order.status, order.is_inflight, ex._reread_tries, records) == (OrderStatus.PENDING_CANCEL, True, 0, [])

        _take(ex, order, _refused(clock))
        _ticks(ex, clock, 6)

    assert [(r.levelname, r.getMessage()) for r in records] == [("CRITICAL", _REFUSED_UNHELD)]
    assert (order.status, order.is_inflight, ex._reread_tries) == (OrderStatus.PARTIALLY_FILLED, False, 0)
    assert venue.calls == [] and cancel.calls == [] and [str(cid) for cid in client.canceled] == ["O-1"]
    row = _record(tmp_path)["submitted"][0]
    assert (row["state"], row["filled_qty"], row["events"][-1]["type"]) == ("submitting", 0.0004, "OrderCancelRejected")
    assert not _kill_file(tmp_path).exists()


def test_a_flagged_refusal_of_an_order_no_intent_holds_arms_the_pass_and_pages_nothing(tmp_path):
    """The timeout's refusal behind the same acknowledgement: the cancel stays unanswered and the pass re-cancels."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex, client, clock, order = _stranded_by_the_deadline(tmp_path, venue=venue, cancel=cancel)
    with _executor_errors(level=logging.ERROR) as pages:
        _take(ex, order, _stamped(OrderAccepted, "O-1", clock.now, venue_order_id=VenueOrderId(_TXID)))
        _take(ex, order, _refused(clock, reason="INFLIGHT_TIMEOUT", reconciliation=True))
        assert (order.status, order.is_inflight) == (OrderStatus.ACCEPTED, False)
        _ticks(ex, clock, 1)

    assert pages == [] and cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")]
    assert _record(tmp_path)["submitted"][0]["state"] == "canceled"


def test_a_refusal_that_leaves_an_order_no_intent_holds_open_and_in_flight_pages_nothing(tmp_path):
    """The one history the library reads open and in flight behind an unflagged refusal: a modify out when the
    cancel's refusal lands, applied here by hand."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    ex, client, clock, order = _stranded_by_the_deadline(tmp_path, venue=venue, cancel=_VenueCancel())
    _take(ex, order, _stamped(OrderAccepted, "O-1", clock.now, venue_order_id=VenueOrderId(_TXID)))
    order.apply(_event(OrderPendingUpdate, client_order_id="O-1"))
    with _executor_errors(level=logging.WARNING) as records:
        _take(ex, order, _refused(clock))

    assert (order.status, order.is_open, order.is_inflight) == (OrderStatus.PENDING_UPDATE, True, True)
    assert records == [] and _record(tmp_path)["submitted"][0]["events"][-1]["type"] == "OrderCancelRejected"


def test_a_refusal_that_puts_an_unacknowledged_order_no_intent_holds_back_in_flight_pages_nothing(tmp_path):
    """The refusal ahead of the acknowledgement: the order is back in flight, and the acknowledgement's arm follows."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    ex, client, clock, order = _stranded_by_the_deadline(tmp_path, venue=venue, cancel=_VenueCancel())
    with _executor_errors(level=logging.WARNING) as records:
        _take(ex, order, _refused(clock))

    assert (order.status, order.is_open, order.is_inflight) == (OrderStatus.SUBMITTED, False, True)
    assert records == [] and _record(tmp_path)["submitted"][0]["events"][-1]["type"] == "OrderCancelRejected"


def test_a_refusal_landing_on_an_order_the_venue_has_closed_pages_nothing(tmp_path):
    """Kraken's cancellation is on the order when a refusal of the earlier cancel arrives: the library refuses the
    transition, the event is dispatched all the same, and the order reads closed."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    ex, client, clock, order = _stranded_by_the_deadline(tmp_path, venue=venue, cancel=_VenueCancel())
    _take(ex, order, _stamped(OrderAccepted, "O-1", clock.now, venue_order_id=VenueOrderId(_TXID)))
    _take(ex, order, _stamped(OrderCanceled, "O-1", clock.now, venue_order_id=VenueOrderId(_TXID)))
    assert (order.status, order.is_open, order.is_inflight) == (OrderStatus.CANCELED, False, False)
    refused = _refused(clock)
    with pytest.raises(RuntimeError, match="Invalid order state transition"):
        order.apply(refused)
    with _executor_errors(level=logging.WARNING) as records:
        ex.on_order_event(refused)

    assert records == [] and _record(tmp_path)["submitted"][0]["events"][-1]["type"] == "OrderCancelRejected"


def test_a_refusal_of_the_running_intents_cancel_that_leaves_its_order_resting_takes_that_intents_page_alone(tmp_path):
    """The order is acknowledged and its intent live when Kraken refuses the cancel: the order reads open and out of
    flight, and the line is the running intent's, with Kraken's record of the order in it."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    ex, client, clock = _resting_executor(
        tmp_path,
        intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)],
        venue_orders=venue,
        venue_cancel=_VenueCancel(),
    )
    order = _resting_limit_order("O-1", venue_order_id=_TXID)
    _hold_in_cache(client, order)
    ex.on_order_event(_event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID)))
    clock.now = NOW + timedelta(seconds=31)
    ex.on_timer(clock.now)
    order.apply(_event(OrderPendingCancel, client_order_id="O-1"))
    with _executor_errors(level=logging.CRITICAL) as pages:
        _take(ex, order, _event(OrderCancelRejected, client_order_id="O-1", reason="EOrder:Unknown order"))

    assert (order.status, order.is_inflight, ex._active) == (OrderStatus.ACCEPTED, False, None)
    assert [r.getMessage() for r in pages if r.getMessage().startswith("cancel of")] == [
        f"cancel of O-1 was REJECTED by the venue (EOrder:Unknown order), and Kraken reports order {_TXID} ACCEPTED, 0 of 0.001 "
        "filled, against the 0 this engine recorded -- its intent ends ambiguous and the plan stops here"
    ]


def test_a_refusal_of_an_adopted_orders_cancel_on_the_external_topic_takes_the_adopted_orders_page_alone(tmp_path):
    order = _resting_limit_order(_TXID, quantity="0.001", venue_order_id=_TXID)
    ex, client, earlier = _opener_cancelled_at_the_start(
        tmp_path, order, venue=_VenueOrders(_report(_TXID, OrderStatus.ACCEPTED)), cancel=_VenueCancel()
    )
    _deliver_external_event(ex, client, _event(OrderPendingCancel, client_order_id=_TXID))
    with _executor_errors(level=logging.WARNING) as records:
        _deliver_external_event(ex, client, _event(OrderCancelRejected, client_order_id=_TXID, reason="EOrder:Unknown order"))

    assert (order.status, order.is_inflight) == (OrderStatus.ACCEPTED, False)
    assert [(r.levelname, r.getMessage()) for r in records] == [("CRITICAL", _REFUSED_ADOPTED % _TXID)]


def test_a_refusal_of_a_restored_orders_cancel_on_its_own_topic_takes_the_adopted_orders_page_alone(tmp_path):
    """A restored order's events reach the own topic under its own id, where no intent of this process holds it."""
    order = _restored_order("O-opener")
    ex, client, earlier = _opener_cancelled_at_the_start(
        tmp_path,
        order,
        venue=_VenueOrders(_report(_TXID, OrderStatus.ACCEPTED)),
        cancel=_VenueCancel(),
        config=_cache_config(tmp_path),
    )
    order.apply(_event(OrderPendingCancel, client_order_id="O-opener"))
    with _executor_errors(level=logging.WARNING) as records:
        _take(ex, order, _event(OrderCancelRejected, client_order_id="O-opener", reason="EOrder:Unknown order"))

    assert (order.status, order.is_inflight) == (OrderStatus.ACCEPTED, False)
    assert [(r.levelname, r.getMessage()) for r in records] == [("CRITICAL", _REFUSED_ADOPTED % "O-opener")]


def test_a_refusal_landing_after_the_pass_re_cancelled_the_order_pages_once_and_the_row_stays_canceled(tmp_path):
    """The pass's cancel goes out by the txid past the library, so the Cache's order still reads open when the old
    cancel's refusal lands: the page fires on an order Kraken is closing, and Kraken's cancellation behind it adds
    nothing."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex, client, clock, order = _stranded_by_the_deadline(tmp_path, venue=venue, cancel=cancel)
    _take(ex, order, _stamped(OrderAccepted, "O-1", clock.now, venue_order_id=VenueOrderId(_TXID)))
    _the_pass_re_cancels_on_the_next_tick(tmp_path, ex, client, clock, venue, cancel, rested="ACCEPTED")
    assert (order.status, order.is_inflight) == (OrderStatus.ACCEPTED, False)
    with _executor_errors(level=logging.WARNING) as records:
        _take(ex, order, _refused(clock))
        assert [(r.levelname, r.getMessage()) for r in records] == [("CRITICAL", _REFUSED_UNHELD)]

        _take(ex, order, _stamped(OrderCanceled, "O-1", clock.now, venue_order_id=VenueOrderId(_TXID)))
        _ticks(ex, clock, 3)

    assert len(records) == 1 and (order.status, ex._reread_tries) == (OrderStatus.CANCELED, 0)
    assert len(venue.calls) == 1 and cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")] and [str(c) for c in client.canceled] == ["O-1"]
    row = _record(tmp_path)["submitted"][0]
    assert (row["state"], [e.get("event") or e["type"] for e in row["events"]][-3:]) == (
        "canceled",
        ["recancelled", "OrderCancelRejected", "OrderCanceled"],
    )


def test_a_refusal_behind_the_timeouts_flagged_one_pages_once_and_the_pass_still_re_cancels_the_order(tmp_path):
    """The flagged refusal stands ahead of the venue's own, so the cancel stays unanswered and the armed pass
    re-cancels on the next tick: the page is on an order the engine then cancels itself."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex, client, clock = _unanswered_after_a_cut(tmp_path, venue_orders=venue, venue_cancel=cancel)
    order = client.cache.order(ClientOrderId("O-1"))
    assert (ex._active, ex._reread_tries) == (None, executor_module._REREAD_ATTEMPTS)
    with _executor_errors(level=logging.ERROR) as pages:
        _take(ex, order, _event(OrderCancelRejected, client_order_id="O-1", reason="EOrder:Unknown order"))
        assert (order.status, order.is_inflight) == (OrderStatus.ACCEPTED, False)
        _ticks(ex, clock, 1)

    assert [(r.levelname, r.getMessage()) for r in pages] == [("CRITICAL", _REFUSED_UNHELD)]
    assert cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")] and _record(tmp_path)["submitted"][0]["state"] == "canceled"


def test_a_fill_on_the_external_topic_of_an_adopted_order_resting_on_an_unanswered_cancel_arms_the_pass_which_retries_the_cancel(
    tmp_path,
):
    """The startup pass's cancel of an adopted opener timed out and the pass's re-cancel raised, so the order still
    rests when a fill lands on the external topic: the detached arm reads it there too."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel(raises=RuntimeError("EService:Unavailable"))
    order = _resting_limit_order(_TXID, quantity="0.001", venue_order_id=_TXID)
    ex, client, earlier = _opener_cancelled_at_the_start(tmp_path, order, venue=venue, cancel=cancel)
    _deliver_external_event(ex, client, _event(OrderPendingCancel, client_order_id=_TXID))
    _deliver_external_event(
        ex, client, _event(OrderCancelRejected, client_order_id=_TXID, reason="INFLIGHT_TIMEOUT", reconciliation=True)
    )
    ex.on_timer(NOW + timedelta(seconds=5))
    row = _record(tmp_path, earlier)["submitted"][0]
    assert (len(venue.calls), len(cancel.calls), ex._reread_tries, row["state"]) == (1, 1, 0, "ambiguous")

    venue.reports[:] = [_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0004")]
    _deliver_external_event(ex, client, _fill(_TXID, 0.0004, side="sell", venue_order_id=VenueOrderId(_TXID)))
    assert (order.status, order.is_inflight) == (OrderStatus.PARTIALLY_FILLED, False)
    assert (ex._reread_tries, len(venue.calls)) == (executor_module._REREAD_ATTEMPTS, 1)
    ex.on_timer(NOW + timedelta(seconds=10))

    assert (len(venue.calls), cancel.calls, ex._reread_tries) == (2, [(_TXID, "BTC/EUR.KRAKEN")] * 2, 0)
    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], row["filled_qty"]) == ("ambiguous", 0.0004)
    assert [(e["qty"], e.get("credited")) for e in row["events"] if e.get("event") == "fill"] == [(0.0004, None)]
    assert not _kill_file(tmp_path).exists()
