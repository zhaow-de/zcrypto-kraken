"""The external topic: an adopted order's own events, and an external event the ledger does not vouch for.

Its tests reach `cli/config.py`, `cli/engine/command.py`, `cli/engine/instruments.py`, `cli/engine/journal.py`,
`cli/engine/probeplan.py`, `cli/engine/tracking.py` and `cli/engine/venue.py` through
`tests/engine_executor_builders.py` and the doubles of `tests/test_engine_executor.py`; each is named here so
`infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import logging
from datetime import timedelta
from pathlib import Path

import pytest
from nautilus_trader.model import (
    ClientOrderId,
    OrderAccepted,
    OrderCancelDenied,
    OrderCanceled,
    OrderCancelRejected,
    OrderExpired,
    OrderModifyRejected,
    OrderPendingCancel,
    OrderPendingUpdate,
    OrderRejected,
    OrderStatus,
    VenueOrderId,
)
from test_engine_executor import NOW, RecordingMetrics, StubCache, StubClient, _resting_limit_order, _VenueOrders

import cli.engine.executor as executor_module
from cli.engine.execgate import GateLevel
from cli.engine.execledger import exec_record_path, open_submitted_rows, update_submitted_row
from cli.engine.executor import set_executor_hooks
from tests.engine_executor_builders import (
    _TXID,
    _adopted_executor,
    _boundary,
    _canceled,
    _deliver_external_event,
    _event,
    _executor,
    _executor_errors,
    _fill,
    _gate,
    _intent,
    _intent_entry,
    _intent_outcome,
    _kill_file,
    _pending_plan_entry,
    _record,
    _report,
    _resting_executor,
    _submitted_row,
)


def test_an_external_fill_completing_an_adopted_order_appends_counts_and_closes_the_row(tmp_path):
    """The matched clean path end to end, and the pin on the DELEGATION ORDER: the trip runs FIRST,
    so this fill is measured against a row not yet credited with it -- swap the two and the mirrored
    quantity is counted twice, latching the kill switch on a perfectly healthy final fill.

    The row's STATE closes here because nautilus publishes no terminal event after a resting order's
    last fill. The entry itself stays attached, so a fill racing the close still journals."""
    ex, client, earlier = _adopted_executor(tmp_path)
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    client.cache.move_position("BTC/EUR", -0.001)  # the venue moves the Cache first, then publishes

    ex.on_external_order_event(_fill("O-attached", 0.001))

    assert not _kill_file(tmp_path).exists()
    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["filled_qty"] == 0.001
    assert [e["event"] for e in row["events"]] == ["fill"]
    assert row["events"][0]["px"] == 30000.0 and row["events"][0]["qty"] == 0.001
    assert row["state"] == "filled"
    assert "O-attached" in ex._attached  # retained: a racing fill must still find its row
    assert metrics.external == ["matched"]
    assert metrics.orders == ["filled"]
    assert metrics.fills == [("maker", 0.08)] and metrics.positions == [("BTC/EUR", -0.001)]


def test_a_partial_external_fill_leaves_the_adopted_row_open_and_attached(tmp_path):
    """The completion rule's other direction, without which a rule that closed the row on ANY fill
    would ship green: a fill short of the ledgered quantity makes no state claim and keeps the entry
    attached for the remainder's own fill. The pair also exercises the tolerance across two float
    additions."""
    ex, _client, earlier = _adopted_executor(tmp_path)
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)

    ex.on_external_order_event(_fill("O-attached", 0.0004))

    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["state"] == "accepted" and row["filled_qty"] == 0.0004
    assert "O-attached" in ex._attached
    assert metrics.orders == []  # nothing completed, so no outcome is counted

    ex.on_external_order_event(_fill("O-attached", 0.0006))  # the remainder

    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["state"] == "filled" and row["filled_qty"] == pytest.approx(0.001)
    assert "O-attached" in ex._attached  # completed, still retained -- neither path pops
    assert metrics.orders == ["filled"]
    assert metrics.external == ["matched", "matched"]


def test_a_fill_beyond_a_completed_adopted_orders_quantity_trips_like_any_other_overfill(tmp_path, kill_trip_expected):
    """The symmetry the retained row buys. A completed row keeps its attachment, so a further fill
    reaches `_trip_on_fill` and latches on the overfill arm -- the same verdict an own order's
    post-completion fill gets. Popping at completion would have made this fill unmatched instead:
    counted, logged, and never journaled, which is a divergence answered with a metric increment."""
    ex, _client, earlier = _adopted_executor(tmp_path)
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex.on_external_order_event(_fill("O-attached", 0.001))  # completes the ledgered quantity
    assert not _kill_file(tmp_path).exists()

    ex.on_external_order_event(_fill("O-attached", 0.0002))  # and then one more

    assert _kill_file(tmp_path).exists()
    row = _record(tmp_path, earlier)["submitted"][0]
    assert [e["event"] for e in row["events"]] == ["fill", "fill"]  # the tripping fill is recorded
    assert row["filled_qty"] == pytest.approx(0.0012)
    assert metrics.external == ["matched", "matched"]  # matched both times, never unmatched


def test_a_dust_fill_on_a_completed_adopted_row_is_journaled_without_recounting_the_completion(tmp_path):
    """The completion write fires ONCE. A fill under `_OVERFILL_TOLERANCE` does not trip (that is
    what the tolerance is for), so it reaches the completion branch a second time -- and an unguarded
    branch would re-write the state and count a second `filled` outcome for one order, inflating the
    outcome counter against a row that completed once. The fill itself is still journaled."""
    ex, _client, earlier = _adopted_executor(tmp_path)
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex.on_external_order_event(_fill("O-attached", 0.001))
    assert metrics.orders == ["filled"]

    ex.on_external_order_event(_fill("O-attached", executor_module._OVERFILL_TOLERANCE / 10))

    assert not _kill_file(tmp_path).exists()
    assert metrics.orders == ["filled"]  # once, for one completed order
    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["state"] == "filled"
    assert [e["event"] for e in row["events"]] == ["fill", "fill"]  # no fill goes unrecorded
    assert "O-attached" in ex._attached


def test_an_external_event_the_ledger_does_not_vouch_for_reaches_no_trip_row_or_cancel(tmp_path):
    """The operator's hand settle, and the whole reason this subscription is safe to have: an event
    on the external topic naming an order no ledgered row vouches for is COUNTED and reaches no trip,
    no row write anywhere, no cancel -- while the engine is armed, a fill arms the re-read pass alone.
    The unknown-order trip stays scoped to this strategy's own topic, where every order arriving IS
    one this engine submitted."""
    ex, client, earlier = _adopted_executor(tmp_path)
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)

    ex.on_external_order_event(_fill("O-the-owners-own-hand", 0.5))

    assert not _kill_file(tmp_path).exists()
    assert client.canceled == []  # nothing was pulled off the venue for it either
    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["filled_qty"] == 0.0 and row["events"] == []  # the adopted row is untouched
    assert not exec_record_path(tmp_path / "journal", _boundary(NOW)).exists()  # and no new record
    assert metrics.external == ["unmatched"]  # the disposition that carries the whole signal
    assert metrics.fills == [] and metrics.orders == []


def test_an_external_overfill_on_an_adopted_row_trips_the_kill_and_still_journals_the_fill(tmp_path, kill_trip_expected):
    """A matched row is this engine's own pre-restart order, so a fill past what the ledger says it
    was submitted for is the same divergence the own-topic per-order trip guards. The fill still
    gets its forensic row -- no-fill-without-a-record has no divergence exemption -- and gets it
    EXACTLY ONCE: a second fill event here would mean the row append ran before the trip."""
    ex, client, earlier = _adopted_executor(tmp_path)
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    overfill = 0.001 + 2 * executor_module._OVERFILL_TOLERANCE

    ex.on_external_order_event(_fill("O-attached", overfill))

    assert _kill_file(tmp_path).exists()
    assert [str(cid) for cid in client.canceled] == ["O-attached"]  # the trip pulls it
    row = _record(tmp_path, earlier)["submitted"][0]
    assert [e["event"] for e in row["events"]] == ["fill"]
    assert row["filled_qty"] == overfill
    assert metrics.external == ["matched"]


@pytest.mark.parametrize(
    "event_cls, expected_state",
    [(OrderCanceled, "canceled"), (OrderExpired, "venue_canceled"), (OrderRejected, "rejected")],
)
def test_an_external_terminal_event_closes_the_row_but_keeps_it_attached_for_a_racing_fill(tmp_path, event_cls, expected_state):
    """The ruled map, written from `validate_exec_record`'s own state names -- `_store` would refuse a
    minted one anyway -- and reached through the venue's ORDER rather than the event's class name: the
    event is applied to the real `LimitOrder` the Cache holds, its status moves by the library's own
    state machine, and the row's state is what that status maps to.

    The row's STATE closes; the ATTACHMENT does not. `ownTrades` and `openOrders` are separate Kraken
    WS channels with no cross-stream ordering guarantee, so a fill can land after the terminal ack,
    and popping here would send it to the unmatched branch to be counted and never journaled -- the
    no-fill-without-a-record invariant broken on the path built to restore it."""
    ex, client, earlier = _adopted_executor(tmp_path, client_order_id="O-opener", reduce_only=False)
    assert [str(cid) for cid in client.canceled] == ["O-opener"]  # the pass's own cancel
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)

    _deliver_external_event(ex, client, _event(event_cls, client_order_id="O-opener"))

    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["state"] == expected_state
    assert [e["type"] for e in row["events"]] == [event_cls.__name__]
    assert row["filled_qty"] == 0.0
    assert "O-opener" in ex._attached

    ex.on_external_order_event(_fill("O-opener", 0.0004))  # the fill that raced the ack

    row = _record(tmp_path, earlier)["submitted"][0]
    assert [e.get("event") or e.get("type") for e in row["events"]] == [event_cls.__name__, "fill"]
    assert row["filled_qty"] == 0.0004  # journaled, not counted-and-dropped
    assert row["state"] == expected_state  # the detached append makes no state claim of its own
    assert metrics.external == ["matched", "matched"]  # never `unmatched`: the row is still vouched
    assert metrics.fills == [("maker", 0.08)]
    assert not _kill_file(tmp_path).exists()


def test_a_terminal_ack_after_the_completing_fill_never_demotes_the_row(tmp_path):
    """A row that is COMPLETE may not be un-said by a later terminal ack: completion is inferred from
    the LEDGERED quantity, so a venue order can outlive it and be canceled afterwards, and an
    unconditional terminal write would rewrite `state` to `canceled` on a full row whose completion
    has already been counted -- permanently, since a terminal row never re-attaches.

    Replayed acks reach here too: a non-fill event the order's own state machine REFUSES is still
    published, and the duplicate-fill and overfill guards do not cover terminal events."""
    ex, client, earlier = _adopted_executor(tmp_path)
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex.on_external_order_event(_fill("O-attached", 0.001))  # completes the ledgered quantity
    assert metrics.orders == ["filled"]

    _deliver_external_event(ex, client, _canceled("O-attached"))

    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["state"] == "filled"  # the completion stands; `canceled` here would be a lie
    assert row["filled_qty"] == pytest.approx(0.001)
    assert [e.get("event") or e.get("type") for e in row["events"]] == ["fill", "OrderCanceled"]  # still evidence
    assert metrics.orders == ["filled"]  # counted once, and the record never contradicts it
    assert ex._attached["O-attached"][1]["state"] == "filled"  # the mirror the guard itself reads
    assert not _kill_file(tmp_path).exists()


def test_a_stale_terminal_ack_never_overwrites_the_state_the_venues_order_actually_reached(tmp_path):
    """Where reading the ORDER and reading the event's NAME part company, on the live trade path.
    `ownTrades` and `openOrders` are separate Kraken WS channels with no cross-stream ordering
    guarantee, so a stale `OrderExpired` can land after a cancel the venue already took; the order's
    own state machine REFUSES that transition and the event is published anyway.

    Keyed on the name, the second ack rewrites the row to `venue_canceled` and the ledger then says
    the venue ended an order this engine cancelled -- permanently, since a terminal row never
    re-attaches. The fixture is not degenerate: the two readings of the SAME event differ."""
    ex, client, earlier = _adopted_executor(tmp_path, client_order_id="O-opener", reduce_only=False)
    assert [str(cid) for cid in client.canceled] == ["O-opener"]  # the pass's own cancel went out

    _deliver_external_event(ex, client, _canceled("O-opener"))
    assert _record(tmp_path, earlier)["submitted"][0]["state"] == "canceled"

    _deliver_external_event(ex, client, _event(OrderExpired, client_order_id="O-opener"))

    assert client.cache.order(ClientOrderId("O-opener")).status == OrderStatus.CANCELED  # the refusal
    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["state"] == "canceled"  # NOT venue_canceled: this engine asked, and the venue took it
    assert [e["type"] for e in row["events"]] == ["OrderCanceled", "OrderExpired"]  # both are evidence
    assert ex._attached["O-opener"][1]["state"] == "canceled"  # the mirror the completion guard reads


def test_an_external_cancel_rejection_is_recorded_without_closing_the_adopted_row(tmp_path):
    """The venue positively says the cancel did NOT take, so the order may still rest: the event is
    evidence, the row keeps its open state, and the entry stays attached for the fill that can still
    arrive. The row is not special-cased -- the venue's order is still ACCEPTED after a refused
    cancel and no OPEN status is in the terminal map -- and the CRITICAL the refusal logs here too,
    unasserted, is pinned by the cancelled opener's case below."""
    ex, client, earlier = _adopted_executor(tmp_path)
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)

    _deliver_external_event(ex, client, _event(OrderCancelRejected, client_order_id="O-attached", reason="EOrder:Unknown order"))

    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["state"] == "accepted"
    assert row["events"] == [{"type": "OrderCancelRejected", "at": NOW.isoformat(), "reason": "EOrder:Unknown order"}]
    assert "O-attached" in ex._attached
    assert metrics.external == ["matched"]


@pytest.mark.parametrize(
    "reconciled, expected_state, expected_open",
    [
        # The venue's own ack, and it is what makes the fixture non-degenerate: the same event class,
        # the same row, driving the same order to the same CANCELED status -- and the two arms end on
        # DIFFERENT states, one of them terminal and one of them re-attachable.
        (False, "canceled", []),
        (True, "ambiguous", ["O-opener"]),
    ],
)
def test_a_terminal_the_engine_minted_marks_the_adopted_row_ambiguous_where_the_venues_ack_closes_it(
    tmp_path, reconciled, expected_state, expected_open
):
    """A terminal the execution engine minted for itself is not a venue outcome, so the row takes the
    active path's word for an outcome the venue never established, `ambiguous`, and no venue claim.

    The construction is the production one: the startup pass cancels an adopted opener, the venue
    never answers on the stream, and past the in-flight retry budget the
    engine publishes the `OrderCanceled` itself. It is applied to the order before dispatch, so the
    Cache says CANCELED either way and only the flag can tell the two apart. `canceled` on it would
    put a venue claim in the ledger nobody made; `accepted` would claim the order still rests where
    the venue may have cancelled it. `ambiguous` keeps the row open, so the re-read pass settles it
    from the venue's own report on the next tick with nothing in flight, and a startup inside the
    re-attach window where the pass could not read. The line is a WARNING, the mint being the expected
    end of an adopt-pass cancel on this wheel, and the row's event records the flag so the ledger
    can tell the mint once the row is settled.

    Read as a pair: the false arm is the true positive, and the `open_submitted_rows` reading IS what
    the re-read pass and a startup inside the re-attach window read the row from."""
    ex, client, earlier = _adopted_executor(tmp_path, client_order_id="O-opener", reduce_only=False)
    assert [str(cid) for cid in client.canceled] == ["O-opener"]  # this process asked; the venue is what did not answer
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)

    with _executor_errors(level=logging.WARNING) as records:
        _deliver_external_event(ex, client, _event(OrderCanceled, client_order_id="O-opener", reconciliation=reconciled))

    assert client.cache.order(ClientOrderId("O-opener")).status == OrderStatus.CANCELED  # both arms, so the status cannot decide
    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["state"] == expected_state
    assert row["events"] == [  # evidence either way, the flag recorded where the engine minted it
        {"type": "OrderCanceled", "at": NOW.isoformat(), **({"reconciliation": True} if reconciled else {})}
    ]
    assert ex._attached["O-opener"][1]["state"] == expected_state  # the mirror stays with the row
    assert [r["client_order_id"] for _, r in open_submitted_rows(tmp_path / "journal", NOW)] == expected_open
    assert [(r.levelno, r.getMessage()) for r in records] == (
        [
            (
                logging.WARNING,
                "OrderCanceled for O-opener was reconciled, not received -- no venue answer reached this engine; its row "
                "reads ambiguous until the re-read pass settles it from the venue's own report",
            )
        ]
        if reconciled
        else []
    )
    assert metrics.external == ["matched"]
    assert not _kill_file(tmp_path).exists()


def test_the_startup_pass_settles_the_intent_of_the_opener_it_cancels_and_the_ones_that_never_ran(tmp_path):
    """A rest-hold opener cancelled by the pass leaves its intent `pending` for good: the hold's timer
    died with the old process and nothing else writes an intent after a restart. The pass writes it
    `revoked` at its own boundary, and the plan's later intent, which no process will ever start,
    `refused` as not run."""
    earlier = NOW - timedelta(hours=4)
    done = {"index": 2, "intent": {}, "outcome": "filled", "reasons": [], "filled_qty": 0.001}
    _pending_plan_entry(tmp_path, earlier, settled=done)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))

    ex.on_timer(NOW)

    assert [str(cid) for cid in client.canceled] == [_TXID]
    assert _intent_entry(tmp_path, 2, earlier) == done  # an intent already terminal is not the sweep's to rewrite
    first = _intent_entry(tmp_path, 0, earlier)
    assert (first["outcome"], first["reasons"], first["filled_qty"]) == (
        "revoked",
        ["the engine restarted while the intent was in flight"],
        0.0,
    )
    second = _intent_entry(tmp_path, 1, earlier)
    assert (second["outcome"], second["reasons"]) == ("refused", ["not run -- the engine restarted before it ran"])
    assert _record(tmp_path, earlier)["submitted"][0]["state"] == "accepted"  # the row still waits on the venue's answer


def test_the_startup_pass_writes_each_intent_it_settles_to_the_log_as_a_running_plans_intent_does(tmp_path):
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW)

    assert [(r.levelname, r.getMessage()) for r in records] == [
        ("WARNING", f"canceling adopted resting order {_TXID} -- the ledger does not carry it as a resting reducer"),
        (
            "WARNING",
            "intent 0 of plan p-before-the-restart (BTC/EUR) ended revoked ['the engine restarted while the intent was in flight']",
        ),
        (
            "WARNING",
            "intent 1 of plan p-before-the-restart (BTC/EUR) ended refused ['not run -- the engine restarted before it ran']",
        ),
    ]


def test_the_startup_pass_leaves_the_intent_of_a_reducer_it_keeps_pending(tmp_path):
    """A kept reducer's order is live and its row is the record of it; the intent stays `pending`
    beside that open row, while the plan's later intent is still refused as never run."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier)
    _submitted_row(tmp_path, "O-reducer", reduce_only=True, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))

    ex.on_timer(NOW)

    assert client.canceled == []
    assert _intent_outcome(tmp_path, 0, earlier) == "pending"
    assert _intent_outcome(tmp_path, 1, earlier) == "refused"


def test_a_restart_with_nothing_resting_still_settles_the_windows_pending_intents(tmp_path):
    """The intent that was awaiting its first quote when the process stopped has no row at all, so no
    order-side event will ever reach it; the pass's early return on an empty Cache must not skip it."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    ex = _executor(tmp_path, client=StubClient(StubCache()), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))

    ex.on_timer(NOW)

    entry = _intent_entry(tmp_path, 0, earlier)
    assert (entry["outcome"], entry["reasons"]) == ("refused", ["not run -- the engine restarted before it ran"])


@pytest.mark.parametrize(
    "status, venue_filled, outcome, filled_qty",
    [
        (OrderStatus.CANCELED, "0", "revoked", 0.0),
        (OrderStatus.CANCELED, "0.0004", "revoked", 0.0004),
        (OrderStatus.FILLED, "0.001", "filled", 0.001),
    ],
)
def test_an_intent_whose_order_closed_while_down_is_settled_from_its_rows(tmp_path, status, venue_filled, outcome, filled_qty):
    """The row sweep reads the venue's own figure into the row first; the intent is then written
    from the rows -- `filled` once they carry the first order's quantity, `revoked` otherwise, a
    partial's fills carried either way."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    venue = _VenueOrders(_report(_TXID, status, filled_qty=venue_filled))
    ex = _executor(tmp_path, client=StubClient(StubCache()), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)

    ex.on_timer(NOW)

    entry = _intent_entry(tmp_path, 0, earlier)
    assert (entry["outcome"], entry["filled_qty"]) == (outcome, filled_qty)


def test_a_failed_venue_read_leaves_the_pending_intents_as_they_are(tmp_path):
    """With the venue unread the rows' fills were never compared -- a finished row's for a withdrawal,
    an open row's against its venue figure -- so an intent written from them would carry a figure
    nobody checked; the pending intents wait for the restart that reads again. The row here is
    already closed on its fill, the one shape the open-row rule alone would settle."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-opener", state="filled", add_filled_qty=0.001)
    venue = _VenueOrders(raises=RuntimeError("the venue read failed"))
    ex = _executor(tmp_path, client=StubClient(StubCache()), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)

    ex.on_timer(NOW)

    assert _intent_outcome(tmp_path, 0, earlier) == "pending"


def test_a_failed_ledger_read_leaves_the_pending_intents_as_they_are(tmp_path, monkeypatch):
    """The pass's row read raised, so it holds no rows at all; run over none, the sweep would write
    every intent `refused` as never run, an intent that filled included. The rows were never read,
    the venue-read skip's own reason, and the pending intents wait for the restart that reads again."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)

    def _unreadable(journal_dir, now):
        raise OSError("the exec ledger could not be read")

    monkeypatch.setattr(executor_module, "open_submitted_rows", _unreadable)
    ex = _executor(tmp_path, client=StubClient(StubCache()), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))

    ex.on_timer(NOW)

    assert _intent_outcome(tmp_path, 0, earlier) == "pending"


def test_an_intents_two_orders_closed_while_down_are_summed_against_the_first_orders_quantity(tmp_path):
    """A first order of 0.001 filled 0.0004 and was cancelled as crossing; its reprice, a remainder of
    0.0006, filled 0.0003 and closed while the engine was down. The target is the first order's
    quantity, the largest among the intent's rows, and 0.0007 against it is `revoked` with the sum
    carried -- read off the remainder row it would be `filled`."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-first", reduce_only=False, when=earlier, venue_order_id=_TXID)
    _submitted_row(tmp_path, "O-remainder", reduce_only=False, when=earlier, venue_order_id="OREMDR-AAAAA-BBBBBB", qty=0.0006)
    venue = _VenueOrders(
        _report(_TXID, OrderStatus.CANCELED, filled_qty="0.0004"),
        _report("OREMDR-AAAAA-BBBBBB", OrderStatus.CANCELED, filled_qty="0.0003", quantity="0.0006"),
    )
    ex = _executor(tmp_path, client=StubClient(StubCache()), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)

    ex.on_timer(NOW)

    entry = _intent_entry(tmp_path, 0, earlier)
    assert (entry["outcome"], entry["filled_qty"]) == ("revoked", pytest.approx(0.0007))


def test_a_row_with_no_readable_quantity_settles_its_intent_revoked_never_filled(tmp_path):
    """A row whose `order.qty` is unreadable reads 0.0, and nothing filled against 0.0 must not read
    as complete: `revoked`, since such a row is not one to reason from."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID, qty=None)
    venue = _VenueOrders(_report(_TXID, OrderStatus.CANCELED))
    ex = _executor(tmp_path, client=StubClient(StubCache()), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)

    ex.on_timer(NOW)

    assert _intent_outcome(tmp_path, 0, earlier) == "revoked"


def test_an_order_resting_at_kraken_outside_the_cache_leaves_its_intent_pending(tmp_path):
    """The venue read returns the order still open and the Cache does not hold it: the pass can send
    it no cancel, so the order is live and its intent is not the sweep's to end."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    ex = _executor(tmp_path, client=StubClient(StubCache()), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)

    ex.on_timer(NOW)

    assert _record(tmp_path, earlier)["submitted"][0]["state"] == "accepted"
    assert _intent_outcome(tmp_path, 0, earlier) == "pending"


def test_a_cancelled_row_beside_an_order_resting_outside_the_cache_leaves_its_intent_pending(tmp_path):
    """The rule is per row: the pass's cancel of one of an intent's orders does not end the intent
    while another of its rows rests where no cancel of this pass reached."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    _submitted_row(tmp_path, "O-outside", reduce_only=False, when=earlier, venue_order_id="OOUTSD-AAAAA-BBBBBB")
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    venue = _VenueOrders(_report("OOUTSD-AAAAA-BBBBBB", OrderStatus.ACCEPTED), _report(_TXID, OrderStatus.ACCEPTED))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)

    ex.on_timer(NOW)

    assert [str(cid) for cid in client.canceled] == [_TXID] and venue.calls != []
    assert [row["state"] for row in _record(tmp_path, earlier)["submitted"]] == ["accepted", "accepted"]
    assert _intent_outcome(tmp_path, 0, earlier) == "pending"


def test_a_row_the_venue_read_does_not_return_leaves_its_intent_pending(tmp_path):
    """The row's txid is in neither the Cache nor the venue's read, so the order may rest where no
    cancel of this process reaches it; the row reads `ambiguous` and the intent waits with it."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    ex = _executor(
        tmp_path, client=StubClient(StubCache()), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=_VenueOrders()
    )

    ex.on_timer(NOW)

    assert _record(tmp_path, earlier)["submitted"][0]["state"] == "ambiguous"
    assert _intent_outcome(tmp_path, 0, earlier) == "pending"


def test_a_cancel_that_raised_leaves_its_intent_pending(tmp_path):
    """The pass's own cancel raised, so the opener may still rest: an intent is settled once a cancel
    went out, never on the attempt."""

    class _CancelRaises(StubClient):
        def cancel_order(self, client_order_id):
            raise RuntimeError("the cancel could not be sent")

    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    client = _CancelRaises(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))

    ex.on_timer(NOW)

    assert _intent_outcome(tmp_path, 0, earlier) == "pending"


def test_a_reducer_cancelled_on_a_latched_kill_has_its_intent_revoked(tmp_path):
    """At level NONE the pass cancels ledgered reducers too, and a cancelled reducer's intent is
    settled like an opener's: keeping is what leaves an intent `pending`, not the row's flag."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-reducer", reduce_only=True, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.NONE))

    ex.on_timer(NOW)

    assert [str(cid) for cid in client.canceled] == [_TXID]
    assert _intent_outcome(tmp_path, 0, earlier) == "revoked"


def test_a_flagged_non_terminal_on_an_adopted_row_leaves_its_state_as_it_is(tmp_path):
    """The `reconciliation` flag rides on the library's non-terminals too, `OrderAccepted` among
    them, and only a minted TERMINAL says the venue never answered: a flagged acceptance on a kept
    reducer's row appends as evidence and moves nothing."""
    ex, client, earlier = _adopted_executor(tmp_path)
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)

    with _executor_errors(level=logging.WARNING) as records:
        _deliver_external_event(ex, client, _event(OrderAccepted, client_order_id="O-attached", reconciliation=True))

    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["state"] == "accepted" and [e["type"] for e in row["events"]] == ["OrderAccepted"]
    assert records == [] and metrics.external == ["matched"]


def test_a_failed_ledger_read_with_an_opener_resting_cancels_it_and_leaves_the_pending_intents_as_they_are(tmp_path, monkeypatch):
    """The restart every drill takes: an opener rests, and the row read raises. The pass cancels the
    opener as unmatched, and the sweep, run over no rows, would write its intent `refused` as never
    run -- it is skipped, and the intent stays `pending`."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)

    def _unreadable(journal_dir, now):
        raise OSError("the exec ledger could not be read")

    monkeypatch.setattr(executor_module, "open_submitted_rows", _unreadable)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))

    ex.on_timer(NOW)

    assert [str(cid) for cid in client.canceled] == [_TXID]
    assert _intent_outcome(tmp_path, 0, earlier) == "pending"


def test_a_failed_venue_read_with_an_opener_resting_cancels_it_and_leaves_the_pending_intents_as_they_are(tmp_path):
    """The same restart with a second row whose txid the Cache lacks, so the pass reaches the venue,
    and the read raises: the opener is cancelled, and both intents stay `pending` -- the sweep run
    over the rows would write the cancelled opener's `revoked` from fills the venue never vouched
    for."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    _submitted_row(tmp_path, "O-gone", reduce_only=False, when=earlier, index=1, venue_order_id="OGONE0-AAAAA-BBBBBB")
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    venue = _VenueOrders(raises=RuntimeError("the venue read failed"))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)

    ex.on_timer(NOW)

    assert [str(cid) for cid in client.canceled] == [_TXID] and venue.calls != []
    assert (_intent_outcome(tmp_path, 0, earlier), _intent_outcome(tmp_path, 1, earlier)) == ("pending", "pending")


def test_a_withdrawal_the_pass_latched_the_kill_switch_on_leaves_the_pending_intents_as_they_are(tmp_path, kill_trip_expected):
    """The venue reports less filled than the finished row carries, so the pass latches the kill
    switch and repairs nothing; the rows' figures are the ones the venue just refuted, and an intent
    written from them would read `filled` for a leg the venue says never filled."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-opener", state="filled", add_filled_qty=0.001)
    venue = _VenueOrders(_report(_TXID, OrderStatus.CANCELED, filled_qty="0"))
    ex = _executor(tmp_path, client=StubClient(StubCache()), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)

    ex.on_timer(NOW)

    assert _kill_file(tmp_path).exists()  # the withdrawal tripped
    assert _intent_outcome(tmp_path, 0, earlier) == "pending"


def test_a_cancel_the_venue_refused_on_an_adopted_order_logs_the_hand_cancel_and_leaves_the_row_accepted(tmp_path):
    """The pass cancelled the opener and wrote its intent `revoked` before the venue answered; the
    venue then refuses the cancel, so the order rests beside a terminal-looking intent and no cancel
    is re-sent. The own-order path's CRITICAL is the precedent: the line names the hand cancel, the
    row keeps its open state, and the intent stands as the pass wrote it."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))
    ex.on_timer(NOW)
    assert [str(cid) for cid in client.canceled] == [_TXID] and _intent_outcome(tmp_path, 0, earlier) == "revoked"

    with _executor_errors(level=logging.WARNING) as records:
        _deliver_external_event(ex, client, _event(OrderCancelRejected, client_order_id=_TXID, reason="EService:Busy"))

    assert [(r.levelno, r.getMessage()) for r in records] == [
        (
            logging.CRITICAL,
            f"cancel of adopted order {_TXID} was REJECTED by the venue -- the order may still rest, and the cancel is "
            "not re-sent: cancel it by hand on Kraken's open-orders page",
        )
    ]
    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], [e["type"] for e in row["events"]]) == ("accepted", ["OrderAccepted", "OrderCancelRejected"])
    assert client.cache.order(ClientOrderId(_TXID)).status == OrderStatus.ACCEPTED
    assert _intent_outcome(tmp_path, 0, earlier) == "revoked"  # the pass's write stands; the line sends the operator to the page


def test_a_cancel_the_client_denied_on_an_adopted_order_logs_the_hand_cancel_and_leaves_the_row_accepted(tmp_path):
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))
    ex.on_timer(NOW)
    assert [str(cid) for cid in client.canceled] == [_TXID] and _intent_outcome(tmp_path, 0, earlier) == "revoked"

    with _executor_errors(level=logging.WARNING) as records:
        _deliver_external_event(ex, client, _event(OrderCancelDenied, client_order_id=_TXID, reason="NoExecutionClient"))

    assert [(r.levelno, r.getMessage()) for r in records] == [
        (
            logging.CRITICAL,
            f"cancel of adopted order {_TXID} was DENIED before it was sent (NoExecutionClient) -- the order may still rest, "
            "and the cancel is not re-sent: cancel it by hand on Kraken's open-orders page",
        )
    ]
    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], [e["type"] for e in row["events"]]) == ("accepted", ["OrderAccepted", "OrderCancelDenied"])
    assert _intent_outcome(tmp_path, 0, earlier) == "revoked"


def test_a_mint_landing_detached_after_the_cancelling_deadline_stranded_the_intent_records_the_flag_on_its_row(tmp_path):
    """The third mint site. The `cancelling` deadline fires on the first tick after 30 s, and the library's
    mint, past its own in-flight budget, can land later, so a tick between the two strands the intent
    first and the minted terminal then lands detached, for an order no intent holds: the row keeps
    its state, no state claim being the detached path's rule, and the event carries the flag as at
    the other two sites, so the ledger tells the mint from the venue's own ack once the row is
    settled."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)])
    order = _resting_limit_order("O-1", venue_order_id=_TXID)
    client.cache._open_orders.append(order)
    ex.on_order_event(_event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID)))
    clock.now = NOW + timedelta(seconds=31)
    ex.on_timer(clock.now)  # quote silence: the cancel goes out
    assert [str(cid) for cid in client.canceled] == ["O-1"]
    for _ in range(7):  # 35 s on, past `_ACK_WAIT`: the deadline strands the intent first
        clock.now += timedelta(seconds=5)
        ex.on_timer(clock.now)
    assert (_intent_outcome(tmp_path), ex._active) == ("ambiguous", None)

    minted = _event(OrderCanceled, client_order_id="O-1", reconciliation=True)
    order.apply(minted)
    ex.on_order_event(minted)

    row = _record(tmp_path)["submitted"][0]
    assert row["state"] == "accepted"
    assert row["events"][-1] == {"type": "OrderCanceled", "at": clock.now.isoformat(), "reconciliation": True}


def test_the_adopt_pass_cancel_of_a_matched_opener_reads_its_pending_cancel_through_the_handle_and_logs_no_traceback(
    tmp_path,
):
    """The stub twin of the real-engine reading: the client refuses the two attributes the executor
    reads, `cache` and `strategy_id`, while its own `cancel_order` runs and dispatches the
    `OrderPendingCancel` inside it, as the library does. The row keeps `accepted` with the event
    appended, the pass's own line is the one WARNING, and the client's refusal is not reached: the
    read went through the handle taken at construction."""

    class _HeldByItsOwnCancel(StubClient):
        def __init__(self, cache):
            self._held = False
            super().__init__(cache)
            self.executor = None

        @property
        def cache(self):
            if self._held:
                raise RuntimeError("Already mutably borrowed")
            return self._cache

        @cache.setter
        def cache(self, value):
            self._cache = value

        @property
        def strategy_id(self):
            if self._held:
                raise RuntimeError("Already mutably borrowed")
            return self._strategy_id

        @strategy_id.setter
        def strategy_id(self, value):
            self._strategy_id = value

        def cancel_order(self, client_order_id):
            super().cancel_order(client_order_id)
            self._held = True
            try:
                event = _event(OrderPendingCancel, client_order_id=str(client_order_id))
                self._cache.order(client_order_id).apply(event)
                self.executor.on_external_order_event(event)
            finally:
                self._held = False

    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    client = _HeldByItsOwnCancel(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))
    client.executor = ex

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW)

    assert [str(cid) for cid in client.canceled] == [_TXID]
    assert client.cache.order(ClientOrderId(_TXID)).status == OrderStatus.PENDING_CANCEL  # applied inside the cancel
    assert [(r.levelno, r.getMessage()) for r in records] == [
        (logging.WARNING, f"canceling adopted resting order {_TXID} -- the ledger does not carry it as a resting reducer")
    ]
    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], [e["type"] for e in row["events"]]) == ("accepted", ["OrderAccepted", "OrderPendingCancel"])


def test_every_cache_and_strategy_id_read_in_the_executor_goes_through_the_handles():
    """The rule the real-engine case and its stub twin prove at one site, held over the module: a read
    through the client inside its own command's dispatch raises, and on `_reconcile_terminal`'s path
    a raise latches a false kill, so no site reads through the client."""
    source = Path(executor_module.__file__).read_text()
    assert (source.count("self._client.cache"), source.count("self._client.strategy_id")) == (0, 0)


@pytest.mark.parametrize("kind, pending", [(OrderCancelRejected, OrderPendingCancel), (OrderModifyRejected, OrderPendingUpdate)])
def test_a_refusal_the_engine_minted_on_an_adopted_order_marks_its_row_ambiguous_and_pages_nobody(tmp_path, kind, pending):
    """The opener's command -- the pass's cancel, or a modify -- goes unanswered: under `RETAIN_UNRESOLVED` the library
    publishes its rejection, flagged, and restores the order ACCEPTED. The row takes `ambiguous` with the flag, the one
    line is the mint's WARNING, and the hand-cancel CRITICAL of a refusal the venue sent is not logged.
    `test_a_cancel_the_venue_refused_on_an_adopted_order_logs_the_hand_cancel_and_leaves_the_row_accepted` is the
    unflagged arm."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))
    ex.on_timer(NOW)
    assert [str(cid) for cid in client.canceled] == [_TXID]
    _deliver_external_event(ex, client, _event(pending, client_order_id=_TXID))  # the library's, on the command
    assert client.cache.order(ClientOrderId(_TXID)).status != OrderStatus.ACCEPTED

    with _executor_errors(level=logging.WARNING) as records:
        _deliver_external_event(ex, client, _event(kind, client_order_id=_TXID, reason="EOrder:Unknown order", reconciliation=True))

    assert [(r.levelno, r.getMessage()) for r in records] == [
        (
            logging.WARNING,
            f"{kind.__name__} for {_TXID} was reconciled, not received -- no venue answer reached this engine; its row "
            "reads ambiguous until the re-read pass settles it from the venue's own report",
        )
    ]
    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["state"] == "ambiguous"
    assert [e["type"] for e in row["events"]] == ["OrderAccepted", pending.__name__, kind.__name__]
    assert row["events"][-1] == {
        "type": kind.__name__,
        "at": NOW.isoformat(),
        "reason": "EOrder:Unknown order",
        "reconciliation": True,
    }
    assert client.cache.order(ClientOrderId(_TXID)).status == OrderStatus.ACCEPTED


def test_a_refusal_the_engine_minted_landing_detached_records_the_flag_and_arms_the_re_read(tmp_path):
    """The `cancelling` deadline strands the intent first, then the engine's own flagged `OrderCancelRejected` lands on a
    row no intent holds: its event carries the flag, and the re-read pass is armed for the order that may rest."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)])
    order = _resting_limit_order("O-1", venue_order_id=_TXID)
    client.cache._open_orders.append(order)
    ex.on_order_event(_event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID)))
    clock.now = NOW + timedelta(seconds=31)
    ex.on_timer(clock.now)
    assert [str(cid) for cid in client.canceled] == ["O-1"]
    for _ in range(7):
        clock.now += timedelta(seconds=5)
        ex.on_timer(clock.now)
    assert (_intent_outcome(tmp_path), ex._active) == ("ambiguous", None)
    ex._reread_tries = 0

    ex.on_order_event(_event(OrderCancelRejected, client_order_id="O-1", reason="EOrder:Unknown order", reconciliation=True))

    row = _record(tmp_path)["submitted"][0]
    assert row["events"][-1] == {"type": "OrderCancelRejected", "at": clock.now.isoformat(), "reconciliation": True}
    assert ex._reread_tries == executor_module._REREAD_ATTEMPTS
