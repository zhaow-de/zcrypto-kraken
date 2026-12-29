"""`ProbeExecutor` after a restart: the startup ledger-attach and cancel pass, its reconcile of each row against venue
truth, the row keying by Kraken txid, the closed-order read for an order the restarted Cache cannot hold, and a row
no venue order matches marked ambiguous.

Its tests reach `cli/config.py`, `cli/engine/instruments.py`, `cli/engine/journal.py`, `cli/engine/probeplan.py`,
`cli/engine/tracking.py` and `cli/engine/venue.py` through `tests/engine_executor_builders.py` and the doubles of
`tests/test_engine_executor.py`; each is named here so `infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import logging
from datetime import timedelta

import pytest
from nautilus_trader.model import OrderAccepted, OrderCancelRejected, OrderPendingCancel, OrderStatus, Quantity, VenueOrderId
from test_engine_executor import (
    NOW,
    RecordingMetrics,
    StubCache,
    StubClient,
    _closed_order,
    _FlakyOrdersCache,
    _open_order,
    _resting_limit_order,
    _VenueOrders,
)

import cli.engine.executor as executor_module
from cli.engine.execgate import ARM_FILE, KILL_FILE, RESTART_HOLD_FILE, ExecutionGate, GateLevel, exec_dir
from cli.engine.execledger import exec_record_path, update_submitted_row
from cli.engine.executor import set_executor_hooks
from tests.engine_executor_builders import (
    _NO_TXID,
    _TXID,
    _accepted,
    _advance_with_quotes,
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
    _intent_entry,
    _kill_file,
    _pending_plan_entry,
    _plan_dict,
    _plan_entry,
    _plan_path,
    _reconciling_executor,
    _record,
    _report,
    _resting_executor,
    _submitted_row,
    _unaccepted_order,
    _venue_reader,
)

# --- D10: the startup ledger-attach/cancel pass ---------------------------------------------------


def test_the_startup_pass_keeps_only_the_ledger_attached_reduce_only_order(tmp_path):
    """The whole matrix in one construction. `O-flagged` is the one that matters most: its report
    says `is_reduce_only=True` and it is canceled anyway -- whether Kraken's echo survives adoption
    truthfully is unverifiable in the installed source, so the write-ahead row is the only witness."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-attached", reduce_only=True, when=earlier)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, index=1)
    cache = StubCache(
        open_orders=[
            _open_order("O-attached"),
            _open_order("O-opener"),
            _open_order("O-flagged", is_reduce_only=True),
            _open_order("O-orphan"),
        ]
    )
    client = StubClient(cache)
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))

    ex.on_timer(NOW)

    assert [str(cid) for cid in client.canceled] == ["O-opener", "O-flagged", "O-orphan"]
    ex.on_timer(NOW + timedelta(seconds=5))
    assert len(client.canceled) == 3  # the pass is a STARTUP pass, not a per-tick sweep


def test_a_terminal_ledger_row_does_not_save_its_order_from_the_startup_pass(tmp_path):
    """The row must be non-terminal to justify keeping the order: a `canceled`/`filled` row says
    this process already accounted for that order, so an order still resting under it is a
    divergence, not something to re-attach to."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-done", reduce_only=True, when=earlier)
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-done", state="canceled")
    client = StubClient(StubCache(open_orders=[_open_order("O-done", is_reduce_only=True)]))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))

    ex.on_timer(NOW)

    assert [str(cid) for cid in client.canceled] == ["O-done"]


def test_an_unreadable_ledger_cancels_every_resting_order(tmp_path, monkeypatch):
    """The pass may cancel; it may never KEEP what it cannot justify from the ledger. With the
    ledger unreadable, nothing is justifiable -- including the order whose row would have saved it."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-attached", reduce_only=True, when=earlier)

    def _raise(*args, **kwargs):
        raise OSError("read-only file system")

    monkeypatch.setattr(executor_module, "open_submitted_rows", _raise)
    client = StubClient(StubCache(open_orders=[_open_order("O-attached")]))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))

    ex.on_timer(NOW)

    assert [str(cid) for cid in client.canceled] == ["O-attached"]


def test_a_post_restart_fill_on_a_re_attached_order_lands_in_its_own_boundarys_row(tmp_path):
    """Spec 00090 D5 across a restart: an adopted order left resting must still have an appender, and
    the appender must write the row's OWN boundary -- the row lives four hours behind the tick that
    adopted it.

    The event is injected DIRECTLY into the own-topic handler, which is the whole scope of the claim:
    what this pins is the appender and its boundary arithmetic, not the delivery. On the live engine
    a reconciled venue order wears the EXTERNAL strategy id and its fills arrive on
    `events.order.EXTERNAL` instead."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-attached", reduce_only=True, when=earlier)
    client = StubClient(StubCache(open_orders=[_open_order("O-attached")]))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))

    ex.on_timer(NOW)
    assert client.canceled == []

    ex.on_order_event(_fill("O-attached", 0.0004, px=30000.0))

    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["filled_qty"] == 0.0004
    assert [e["event"] for e in row["events"]] == ["fill"]
    assert row["events"][0]["px"] == 30000.0 and row["events"][0]["qty"] == 0.0004
    # Nothing was written to the CURRENT boundary: a fill filed under the tick that saw it would be
    # a row this order's forensics never reach.
    assert not exec_record_path(tmp_path / "journal", _boundary(NOW)).exists()


def test_a_late_fill_on_a_superseded_order_shrinks_the_next_resubmission(tmp_path):
    """Reconciliation by ORDER, not only by re-attach. A fill arriving for an order the executor is
    no longer tracking used to be dropped by the client-order-id filter -- which now feeds remainder
    arithmetic, so the next resubmission would over-ask by exactly the dropped 0.1."""
    ex, client, clock = _resting_executor(tmp_path, bid=30.0, ask=30.05)
    assert client.submitted[0][0].quantity == 1.0
    ex.on_order_event(_accepted("O-1"))
    _deliver_fill(ex, client, "O-1", 0.4, px=30.0)

    _advance_with_quotes(ex, client, clock, minutes=16, bid=30.0, ask=30.05)
    ex.on_order_event(_canceled("O-1"))
    assert client.submitted[1][0].quantity == 0.6  # the IOC, sized against the 0.4 already in

    _deliver_fill(ex, client, "O-1", 0.1, px=30.0)  # the late fill, for the order already superseded
    ex.on_order_event(_canceled("O-2"))  # the IOC comes back unfilled

    assert len(client.submitted) == 3
    assert client.submitted[2][0].quantity == 0.5  # not 0.6 -- the late fill was counted
    row = _record(tmp_path)["submitted"][0]
    assert row["client_order_id"] == "O-1" and row["filled_qty"] == 0.5


def test_a_startup_canceled_orders_fill_and_cancel_ack_still_land_in_its_row(tmp_path):
    """The cancel is a request, not an outcome: between it and the venue's answer the order can
    still fill. Attaching only the KEPT orders would drop that fill and the ack with it, leaving the
    row open and underfilled forever -- a fill with no forensic row, which is the one thing the
    write-ahead row exists to make impossible."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier)
    client = StubClient(StubCache(open_orders=[_open_order("O-opener")]))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))

    ex.on_timer(NOW)
    assert [str(cid) for cid in client.canceled] == ["O-opener"]

    ex.on_order_event(_fill("O-opener", 0.0002, px=30000.0))
    ex.on_order_event(_canceled("O-opener"))

    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["filled_qty"] == 0.0002
    assert [e.get("event") or e.get("type") for e in row["events"]] == ["fill", "OrderCanceled"]
    assert row["state"] == "accepted"  # no state claim: this process is not tracking that lifecycle


def test_a_raising_orders_read_leaves_the_startup_pass_able_to_run_again(tmp_path):
    """Latching the pass on a read that classified NOTHING would leave every previous-process order
    resting unclassified for the life of the process. Nothing was canceled on that branch, so the
    retry cannot double-cancel."""
    client = StubClient(_FlakyOrdersCache(open_orders=[_open_order("O-orphan")]))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))

    ex.on_timer(NOW)
    assert client.canceled == []  # the read raised: nothing classified, nothing touched

    ex.on_timer(NOW + timedelta(seconds=5))
    assert [str(cid) for cid in client.canceled] == ["O-orphan"]


def test_no_plan_is_picked_up_before_the_startup_pass_has_run(tmp_path):
    """Until the pass has run, no row is compared with the venue and its one venue read has not gone
    out -- a read that must reach the venue before any order of this process does. A plan waiting on
    disk is picked up on the tick the pass completes, not before."""
    client = StubClient(_FlakyOrdersCache())
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.FULL))
    plan_path = _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)
    assert plan_path.exists() and not exec_record_path(tmp_path / "journal", _boundary(NOW)).exists()

    ex.on_timer(NOW + timedelta(seconds=5))
    assert not plan_path.exists() and _plan_entry(tmp_path)["disposition"] == "accepted"


@pytest.mark.parametrize(
    "level, expected",
    [
        (GateLevel.NONE, ["O-attached"]),  # a latched kill file leaves NOTHING working at the venue
        (GateLevel.REDUCE_ONLY, []),  # the same construction, one level up: the reducer keeps working
    ],
)
def test_a_latched_kill_file_cancels_even_the_ledger_attached_reducer(tmp_path, level, expected):
    """The kill switch's semantics are that a trip cancels resting orders, and `_poll` already
    revokes a resting CLOSE when the level drops to NONE -- so "nothing is working at the venue"
    must not have a restart-shaped hole. Both directions are constructed: without the second case a
    pass that cancelled everything unconditionally would pass the first."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-attached", reduce_only=True, when=earlier)
    client = StubClient(StubCache(open_orders=[_open_order("O-attached")]))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, level))

    ex.on_timer(NOW)

    assert [str(cid) for cid in client.canceled] == expected
    # Attached either way (cancel is a request, not an outcome), so the ack lands in the row.
    ex.on_order_event(_canceled("O-attached"))
    assert [e["type"] for e in _record(tmp_path, earlier)["submitted"][0]["events"]] == ["OrderCanceled"]


@pytest.mark.parametrize(
    "armed_in_config, control_files, reasons",
    [
        # The engine's resting state: disarmed, with the hold every start writes. No kill file exists.
        (False, (RESTART_HOLD_FILE,), "config_not_armed, arm_file_absent, restart_hold"),
        (True, (ARM_FILE, KILL_FILE), "kill_switch"),
    ],
)
def test_the_startup_cancel_at_level_none_names_the_gates_own_reasons(tmp_path, armed_in_config, control_files, reasons):
    """The gate reads `none` for a disarmed engine as surely as for a latched kill file, and the
    operator reading this line during a restart acts on its cause -- a kill switch named over a
    disarmed engine sends them looking for a file and a trip that do not exist."""
    d = exec_dir(tmp_path)
    d.mkdir(parents=True, exist_ok=True)
    for name in control_files:
        (d / name).touch()
    gate = ExecutionGate(armed_in_config=armed_in_config, state_dir=tmp_path, venue_reader=_venue_reader())
    assert gate.evaluate(NOW).level == GateLevel.NONE
    client = StubClient(StubCache(open_orders=[_open_order("O-orphan")]))
    ex = _executor(tmp_path, client=client, gate=gate)

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW)

    assert [str(cid) for cid in client.canceled] == ["O-orphan"]
    assert [r.getMessage() for r in records] == [f"canceling adopted resting order O-orphan -- the gate reads none ({reasons})"]


@pytest.mark.parametrize(
    "ledgered, venue",
    [
        (0.0004, 0.0004 + executor_module._OVERFILL_TOLERANCE / 10),  # venue ahead, inside the dead-band
        # LEDGER ahead: a clean three-fill restart, the sum of per-fill floats over the venue's one figure.
        (0.0003 + 0.0004 + 0.0005, float(Quantity.from_str("0.00120000"))),
        (3458.16297358 + 4506.5067138 + 160.73779341, 8125.40748079),  # the same at thousands of units, where the ulp is wider
    ],
)
def test_a_sub_tolerance_difference_between_ledger_and_venue_is_reconciled_silently(tmp_path, ledgered, venue):
    """The dead-band's arm, which must produce NOTHING. Each case's two figures differ, since an equal
    pair would pass without the dead-band.

    BOTH SIGNS are pinned because only one is survivable to get wrong: the venue-ahead case costs a
    phantom repair, while the LEDGER-ahead case is the ordinary shape of a healthy multi-fill restart
    and reaches `_trip_kill`, which latches at boot and cannot be cleared by any code."""
    ex, _client, earlier = _reconciling_executor(tmp_path, ledgered_filled=ledgered, venue_filled=venue)
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)

    with _executor_errors(logging.WARNING) as records:
        ex.on_timer(NOW)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["events"] == []  # no event
    assert row["filled_qty"] == ledgered and row["state"] == "accepted"  # no state write, no quantity moved
    assert [r.getMessage() for r in records if "reconcil" in r.getMessage()] == []  # and no log
    assert metrics.orders == []
    assert not _kill_file(tmp_path).exists()


def test_a_positive_reconciliation_delta_is_journaled_as_a_repair_and_mirrored(tmp_path):
    """The down-window fill, recovered: the quantity is resident in the reconciled order's own
    `filled_qty` because the engine applies the fill and publishes it in one synchronous body. It is
    journaled as a REPAIR, not a fill -- there is no per-fill detail or fee behind it, and a fills
    increment with no fee would make the two counters disagree in a way the row cannot explain."""
    ex, _client, earlier = _reconciling_executor(tmp_path, venue_filled=0.0004)
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)

    ex.on_timer(NOW)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["filled_qty"] == 0.0004
    assert row["state"] == "accepted"  # short of the ledgered 0.001: still working, no state claim
    assert [e["event"] for e in row["events"]] == ["reconciled"]
    assert row["events"][0]["qty"] == 0.0004 and row["events"][0]["venue_filled_qty"] == 0.0004
    assert ex._attached["O-attached"][1]["filled_qty"] == 0.0004  # the mirror: the trip base moved
    assert metrics.fills == [] and metrics.orders == []  # a repair is not a fill


def test_a_reconciliation_delta_that_completes_the_row_closes_it_and_counts_it_once(tmp_path):
    """A repair restoring the quantity and still leaving the row reading open is the defect the
    completion write exists to prevent -- the row would re-read as possibly-live on every future
    scan. The mirrored `state` is load-bearing too: `_on_external_event`'s once-only guard reads it,
    so a stale mirror would let a later fill re-count the completion."""
    ex, _client, earlier = _reconciling_executor(tmp_path, venue_filled=0.001)
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)

    ex.on_timer(NOW)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["filled_qty"] == 0.001 and row["state"] == "filled"
    assert ex._attached["O-attached"][1]["state"] == "filled"
    assert metrics.orders == ["filled"]  # exactly once, for one completed order


def test_a_venue_quantity_past_the_ledgered_order_trips_after_the_repair_is_journaled(tmp_path, kill_trip_expected):
    """The overshoot arm. The repair is journaled FIRST and the switch latches second: the fill
    happened at the venue, and no-fill-without-a-record has no divergence exemption. The trip's own
    cancel and the classification pass both pull the order, because a latched kill file is exactly
    the state that leaves nothing working at the venue."""
    overfilled = 0.001 + 2 * executor_module._OVERFILL_TOLERANCE
    ex, client, earlier = _reconciling_executor(tmp_path, venue_filled=overfilled)

    ex.on_timer(NOW)

    assert _kill_file(tmp_path).exists()
    assert "O-attached" in _kill_file(tmp_path).read_text()
    row = _record(tmp_path, earlier)["submitted"][0]
    assert [e["event"] for e in row["events"]] == ["reconciled"]  # journaled before the trip
    assert row["filled_qty"] == overfilled
    assert [str(cid) for cid in client.canceled] == ["O-attached", "O-attached"]


def test_a_ledger_ahead_of_the_venue_trips_and_names_both_figures(tmp_path, kill_trip_expected):
    """The dangerous direction: the ledger claims more filled than the venue reports, which makes
    the engine believe it reduced more than it did. Clamping it to zero would swallow exactly that
    signal, so the arm exists to trip -- and the reason carries BOTH figures, because an operator
    reading it mid-incident cannot get the venue's number from anywhere else in this process."""
    ex, _client, earlier = _reconciling_executor(tmp_path, ledgered_filled=0.0006, venue_filled=0.0002)

    ex.on_timer(NOW)

    reason = _kill_file(tmp_path).read_text()
    assert "0.0006" in reason and "0.0002" in reason and "O-attached" in reason
    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["events"] == [] and row["filled_qty"] == 0.0006  # nothing was written down for it


def test_an_order_that_closed_while_the_process_was_down_is_repaired_and_given_its_terminal_state(tmp_path):
    """The window the pre-D7 early return could not reach at all: `orders_open` is EMPTY, so the
    pass used to return before reading a single row, and this order's row kept a stale quantity and
    an open state forever. Reached now through the wide read, it is repaired AND closed, and its row
    is attached -- so a late duplicate event for it lands matched rather than counted as a settle."""
    ex, client, earlier = _reconciling_executor(tmp_path, venue_filled=0.001, closed_status=OrderStatus.FILLED)
    assert client.cache.orders_open() == []  # the construction: nothing is resting
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)

    ex.on_timer(NOW)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["filled_qty"] == 0.001
    assert [e["event"] for e in row["events"]] == ["reconciled"]
    assert row["state"] == "filled"
    assert "O-attached" in ex._attached
    assert client.canceled == []  # nothing resting to classify, and a closed order is never cancelled
    assert metrics.orders == ["filled"]


def test_a_cancel_that_landed_while_the_process_was_down_closes_its_row_without_a_repair(tmp_path):
    """The commonest closed-while-down shape, and the one a naive `if delta == 0: continue` skips
    forever: an order canceled with zero fills has no delta at all, so the terminal write has to be
    independent of all four comparison arms. `canceled` makes no we-requested claim here -- nothing
    at startup can tell a venue cancel from one the previous process sent."""
    ex, client, earlier = _reconciling_executor(tmp_path, venue_filled=0.0, closed_status=OrderStatus.CANCELED)
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)

    ex.on_timer(NOW)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["events"] == []  # no repair: there was no delta
    assert row["state"] == "canceled"  # and the row is closed anyway
    assert row["filled_qty"] == 0.0
    assert "O-attached" in ex._attached
    assert metrics.orders == []  # a terminal state moves no order-outcome counter, as on the D2 path
    assert client.canceled == []


# --- the row keying: after a restart every order is named by its Kraken txid ----------------------
#
# The adapter's order reports carry no client order id, so the startup reconciliation names each
# order it adopts by its txid, on both ids -- the shape `_resting_limit_order(_TXID,
# venue_order_id=_TXID)` builds. The ledger keys every row by the id this engine minted, and the row
# records the txid at acceptance. These tests drive the reconciled shape; every test above names the
# adopted order by the engine's own id, the shape no restart on the pinned wheel produces.


@pytest.mark.parametrize(
    "recorded, canceled",
    [
        (True, []),  # the row recorded its txid: the reducer is found, kept and re-attached
        (False, [_TXID]),  # a row with no txid names nothing the Cache holds: canceled as unledgered
    ],
)
def test_a_ledgered_reducer_reconciled_under_its_txid_is_left_resting(tmp_path, recorded, canceled):
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-reducer", reduce_only=True, when=earlier, venue_order_id=_TXID if recorded else None)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))

    ex.on_timer(NOW)

    assert [str(cid) for cid in client.canceled] == canceled
    assert (_TXID in ex._attached) is recorded


def _txid_adopted_executor(tmp_path, *, reduce_only=True):
    """A previous process's order the ledger recorded under `_TXID`, adopted under that txid and
    attached to its row four hours back."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-reducer", reduce_only=reduce_only, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))
    ex.on_timer(NOW)
    assert _TXID in ex._attached
    return ex, client, earlier


def test_a_post_restart_fill_named_by_the_txid_lands_in_the_row_the_engine_keyed(tmp_path):
    """The fill arrives on the external topic naming the order by its txid; the ledger holds no row
    under that id, so the write must name the row by its own."""
    ex, client, earlier = _txid_adopted_executor(tmp_path)
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)

    _deliver_external_event(ex, client, _fill(_TXID, 0.0004, venue_order_id=VenueOrderId(_TXID)))

    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["client_order_id"] == "O-reducer"
    assert [e.get("event") for e in row["events"]][-1] == "fill" and row["filled_qty"] == 0.0004
    assert metrics.external == ["matched"]
    assert not _kill_file(tmp_path).exists()


def test_a_txid_named_fill_completing_the_ledgered_quantity_closes_the_row(tmp_path):
    """Nautilus publishes no terminal event after a resting order's final fill, so the completion
    write is the only thing that closes this row -- and it too must name the row by its own id."""
    ex, _client, earlier = _txid_adopted_executor(tmp_path)

    ex.on_external_order_event(_fill(_TXID, 0.001, venue_order_id=VenueOrderId(_TXID)))

    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["state"] == "filled" and row["filled_qty"] == 0.001
    assert not _kill_file(tmp_path).exists()


def test_the_startup_cancel_of_an_opener_named_by_its_txid_closes_its_row_on_the_ack(tmp_path):
    """What Drill G reads: the pass cancels the adopted opener, and the venue's ack -- naming the
    order by its txid -- arrives matched and gives the row its terminal state."""
    ex, client, earlier = _txid_adopted_executor(tmp_path, reduce_only=False)
    assert [str(cid) for cid in client.canceled] == [_TXID]
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)

    _deliver_external_event(ex, client, _canceled(_TXID))

    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["state"] == "canceled"
    assert row["events"][-1] == {"type": "OrderCanceled", "at": NOW.isoformat()}
    assert metrics.external == ["matched"]


def test_an_overfill_named_by_the_txid_trips_and_journals_the_fill_under_the_rows_own_id(tmp_path, kill_trip_expected):
    ex, client, earlier = _txid_adopted_executor(tmp_path)

    _deliver_external_event(ex, client, _fill(_TXID, 0.002, venue_order_id=VenueOrderId(_TXID)))

    row = _record(tmp_path, earlier)["submitted"][0]
    assert [e.get("event") for e in row["events"]][-1] == "fill" and row["filled_qty"] == 0.002
    assert f"order O-reducer (Kraken {_TXID}) has now filled 0.002 of the 0.001" in _kill_file(tmp_path).read_text()


def test_an_event_naming_the_order_by_neither_attached_id_is_found_by_its_venue_order_id(tmp_path):
    """The fallback for an event whose client order id is no key the pass attached -- an adopted
    order whose events name it some third way. Its venue order id is the order's own, which no other
    order carries, so the match cannot catch the owner's hand settle: that one's txid is its own."""
    ex, client, earlier = _txid_adopted_executor(tmp_path)

    ex.on_external_order_event(_fill("O-120000-001-000-1", 0.0004, venue_order_id=VenueOrderId(_TXID)))
    ex.on_external_order_event(_fill("O-the-owners-own-hand", 0.5, venue_order_id=VenueOrderId("OOWNER-HANDS-ETTLE1")))

    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["filled_qty"] == 0.0004  # the first landed; the hand settle matched nothing
    assert not _kill_file(tmp_path).exists()


def test_an_open_row_reconciles_against_the_order_the_cache_holds_under_its_txid(tmp_path):
    """The sweep's own lookup, before any classification: the row's own id misses, and the Cache's
    venue-order-id index finds the order the row recorded."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-reducer", reduce_only=True, when=earlier, venue_order_id=_TXID)
    cache = StubCache(open_orders=[_open_order(_TXID, venue_order_id=_TXID, filled_qty=0.0004)])
    ex = _executor(tmp_path, client=StubClient(cache), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))

    ex.on_timer(NOW)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert [e.get("event") or e.get("type") for e in row["events"]] == ["OrderAccepted", "reconciled"]
    assert row["filled_qty"] == 0.0004


def test_a_finished_row_is_compared_with_the_order_the_cache_holds_under_its_txid(tmp_path, kill_trip_expected):
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-finished", reduce_only=False, when=earlier, venue_order_id=_TXID)
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-finished", state="filled", add_filled_qty=0.001)
    cache = StubCache(closed_orders=[_closed_order(_TXID, OrderStatus.FILLED, filled_qty=0.0, venue_order_id=_TXID)])
    ex = _executor(tmp_path, client=StubClient(cache), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))

    ex.on_timer(NOW)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["events"][-1]["event"] == "withdrawn"
    assert f"order O-finished (Kraken {_TXID}) shows 0 filled at the venue" in _kill_file(tmp_path).read_text()


# --- the closed-order read: what the venue says about an order the restarted Cache cannot hold ------


@pytest.mark.parametrize(
    "status, venue_filled, state, events",
    [
        # The commonest closed-while-down shape: cancelled with no fill, so no delta, only the state.
        (OrderStatus.CANCELED, "0", "canceled", ["OrderAccepted"]),
        (OrderStatus.FILLED, "0.001", "filled", ["OrderAccepted", "reconciled"]),
    ],
)
def test_an_order_that_closed_while_down_is_read_at_the_venue_by_its_txid(tmp_path, status, venue_filled, state, events):
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-reducer", reduce_only=True, when=earlier, venue_order_id=_TXID)
    venue = _VenueOrders(_report(_TXID, status, filled_qty=venue_filled))
    ex = _executor(tmp_path, client=StubClient(StubCache()), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)

    ex.on_timer(NOW)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["state"] == state
    assert [e.get("type") or e.get("event") for e in row["events"]] == events
    assert venue.calls == [_boundary(earlier) - timedelta(hours=1)]


def test_a_closed_while_down_order_the_ledger_is_ahead_of_trips_the_kill_switch(tmp_path, kill_trip_expected):
    """The boot divergence latch on a closed order, which only the venue read can reach: the ledger
    says 0.0006 filled and the venue says the order ended with 0.0002."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-reducer", reduce_only=True, when=earlier, venue_order_id=_TXID)
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-reducer", add_filled_qty=0.0006)
    venue = _VenueOrders(_report(_TXID, OrderStatus.CANCELED, filled_qty="0.0002"))
    ex = _executor(tmp_path, client=StubClient(StubCache()), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)

    ex.on_timer(NOW)

    assert _record(tmp_path, earlier)["submitted"][0]["state"] == "canceled"
    assert (
        f"adopted order O-reducer (Kraken {_TXID}) shows 0.0002 filled at the venue, less than the 0.0006"
        in _kill_file(tmp_path).read_text()
    )


def test_a_withdrawn_fill_on_a_finished_row_is_read_at_the_venue_by_its_txid(tmp_path, kill_trip_expected):
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-finished", reduce_only=False, when=earlier, venue_order_id=_TXID)
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-finished", state="filled", add_filled_qty=0.001)
    venue = _VenueOrders(_report(_TXID, OrderStatus.CANCELED, filled_qty="0"))
    ex = _executor(tmp_path, client=StubClient(StubCache()), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)

    ex.on_timer(NOW)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["events"][-1] == {"event": "withdrawn", "at": NOW.isoformat(), "qty": -0.001, "venue_filled_qty": 0.0}
    assert "shows 0 filled at the venue, less than the 0.001" in _kill_file(tmp_path).read_text()


def test_the_venue_is_read_once_from_the_earliest_row_that_needs_it_and_from_now_when_none_does(tmp_path):
    """No row needing it -- nothing ledgered, a row the Cache answers, a finished row with no fill --
    leaves the one read to the classification; rows that need it share that ONE read."""
    early, late = NOW - timedelta(hours=8), NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-cached", reduce_only=True, when=late, venue_order_id="OCACHE-D0000-000001")
    _submitted_row(tmp_path, "O-unfilled", reduce_only=False, when=early, index=1, venue_order_id="OUNFIL-LED00-000002")
    update_submitted_row(tmp_path / "journal", _boundary(early), "O-unfilled", state="canceled")
    cache = StubCache(open_orders=[_open_order("OCACHE-D0000-000001", venue_order_id="OCACHE-D0000-000001")])
    idle = _VenueOrders(_report("OCACHE-D0000-000001", OrderStatus.ACCEPTED))
    _executor(tmp_path, client=StubClient(cache), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=idle).on_timer(NOW)
    assert idle.calls == [NOW - timedelta(hours=1)]

    _submitted_row(tmp_path, "O-closed", reduce_only=True, when=late, index=2, venue_order_id=_TXID)
    _submitted_row(tmp_path, "O-finished", reduce_only=False, when=early, index=3, venue_order_id="OFINIS-HED00-000003")
    update_submitted_row(tmp_path / "journal", _boundary(early), "O-finished", state="filled", add_filled_qty=0.001)
    needed = _VenueOrders(
        _report(_TXID, OrderStatus.CANCELED), _report("OFINIS-HED00-000003", OrderStatus.FILLED, filled_qty="0.001")
    )
    ex = _executor(tmp_path, client=StubClient(cache), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=needed)
    ex.on_timer(NOW)
    ex.on_timer(NOW + timedelta(seconds=5))

    assert needed.calls == [_boundary(early) - timedelta(hours=1)]


def test_a_failed_venue_read_leaves_the_rows_and_refuses_every_plan_for_the_life_of_the_process(tmp_path):
    """Fail closed without a trip: the rows keep what they say -- the open row the read was for and
    the finished one with fills alike, neither marked as a row the read has no order for -- the
    resting reducer the Cache still answers is classified as ever, the read is not repeated, and every
    plan is refused with the reason until a restart reads again."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-closed", reduce_only=True, when=earlier, venue_order_id=_TXID)
    _submitted_row(tmp_path, "O-reducer", reduce_only=True, when=earlier, index=1, venue_order_id="ORESTI-NG000-000001")
    _submitted_row(tmp_path, "O-finished", reduce_only=False, when=earlier, index=2, venue_order_id="OFINIS-HED00-000003")
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-finished", state="filled", add_filled_qty=0.001)
    before = _record(tmp_path, earlier)["submitted"]
    client = StubClient(StubCache(open_orders=[_resting_limit_order("ORESTI-NG000-000001", venue_order_id="ORESTI-NG000-000001")]))
    venue = _VenueOrders(raises=RuntimeError("EAPI:Invalid nonce"))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)

    with _executor_errors(level=logging.CRITICAL) as records:
        ex.on_timer(NOW)
        _drop_plan(tmp_path, _plan_dict())
        ex.on_timer(NOW + timedelta(seconds=5))

    reason = (
        "the startup reconciliation could not read the venue's orders, so 2 ledgered row(s) were never compared "
        "against venue truth -- restart the engine to retry"
    )
    assert [r.getMessage() for r in records] == [
        "the venue's orders could not be read at startup -- 2 ledgered row(s) were never compared against venue "
        "truth; every plan is refused until the engine is restarted",
        f"probe plan p-1 refused: {reason}",
    ]
    assert venue.calls == [_boundary(earlier) - timedelta(hours=1)]  # read once, never retried
    assert client.canceled == [] and "ORESTI-NG000-000001" in ex._attached  # the resting reducer is kept
    assert _record(tmp_path, earlier)["submitted"] == before
    entry = _plan_entry(tmp_path)
    assert (entry["disposition"], entry["reasons"]) == ("refused", [reason])
    assert client.submitted == [] and not _plan_path(tmp_path).exists()


def test_an_open_row_with_no_recorded_txid_is_marked_ambiguous_once(tmp_path):
    """A row written before the acceptance recorded a txid, or one whose order never got an
    acceptance: nothing can match it to the venue's orders, which name themselves by txid alone. It
    takes the ledger's own word for that, keeps pointing at a possibly-live order, and asks no venue
    read -- and a second restart does not mark it again."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-legacy", reduce_only=True, when=earlier)
    venue = _VenueOrders()

    with _executor_errors(level=logging.WARNING) as records:
        _executor(
            tmp_path, client=StubClient(StubCache()), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue
        ).on_timer(NOW)
        _executor(
            tmp_path, client=StubClient(StubCache()), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue
        ).on_timer(NOW)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["state"] == "ambiguous"
    assert row["events"] == [{"type": "ambiguous", "at": NOW.isoformat(), "what": _NO_TXID}]
    assert [(r.levelname, r.getMessage()) for r in records] == 2 * [
        ("WARNING", f"ledgered order O-legacy matches no venue order -- {_NO_TXID}; its row is marked ambiguous")
    ]
    assert venue.calls == []


def test_a_finished_row_with_fills_and_no_recorded_txid_takes_the_mark_but_keeps_its_state(tmp_path):
    """Its order ended, so the state `ambiguous` -- "may be resting" -- would be false; what nobody can
    establish is only whether the venue withdrew a fill since. A finished row with no fill has none
    to withdraw and is not marked at all."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-filled", reduce_only=False, when=earlier)
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-filled", state="filled", add_filled_qty=0.001)
    _submitted_row(tmp_path, "O-unfilled", reduce_only=False, when=earlier, index=1)
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-unfilled", state="canceled")

    for _ in range(2):
        _executor(
            tmp_path, client=StubClient(StubCache()), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=_VenueOrders()
        ).on_timer(NOW)

    filled, unfilled = _record(tmp_path, earlier)["submitted"]
    assert filled["state"] == "filled"
    assert filled["events"] == [{"type": "ambiguous", "at": NOW.isoformat(), "what": _NO_TXID}]
    assert (unfilled["state"], unfilled["events"]) == ("canceled", [])


def test_a_row_whose_events_record_two_txids_vouches_for_neither_order(tmp_path):
    """Its acceptance names one Kraken order and a fill another, so the row matches neither: the
    reducer resting under the acceptance's txid is not kept on its word, no venue read is asked for
    it, and the mark says what the row records rather than that it records nothing."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-conflict", reduce_only=True, when=earlier, venue_order_id=_TXID)
    other = "OOTHER-ORDER-000009"
    fill = {"event": "fill", "at": earlier.isoformat(), "qty": 0.0004, "px": 30000.0, "venue_order_id": other}
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-conflict", event=fill, add_filled_qty=0.0004)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))

    for _ in range(2):
        _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue).on_timer(NOW)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["state"] == "ambiguous"
    assert [e for e in row["events"] if e.get("type") == "ambiguous"] == [
        {
            "type": "ambiguous",
            "at": NOW.isoformat(),
            "what": f"its events record 2 different Kraken order ids ({other}, {_TXID}), so a restart cannot tell "
            "which venue order is its own",
        }
    ]
    assert [str(cid) for cid in client.canceled] == [_TXID, _TXID]  # canceled as unledgered, by each process
    assert venue.calls == [NOW - timedelta(hours=1)] * 2  # each process's classification read; none for the row


@pytest.mark.parametrize("finished", [False, True])
def test_a_row_whose_txid_the_venue_read_does_not_return_is_marked_ambiguous(tmp_path, finished):
    """The read skips an order row the adapter cannot parse, so an open row's order may still rest at
    Kraken beyond every cancel this process can issue, and its line is CRITICAL. A finished row's
    order ended, and its line stays a WARNING. Outside the restored set the mark leaves a finished
    row's intent to the ledger's figure."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-gone", reduce_only=True, when=earlier, venue_order_id=_TXID)
    if finished:
        update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-gone", state="filled", add_filled_qty=0.001)
    venue = _VenueOrders(_report("OOTHER-ORDER-000009", OrderStatus.CANCELED))

    with _executor_errors(level=logging.WARNING) as records:
        _executor(
            tmp_path, client=StubClient(StubCache()), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue
        ).on_timer(NOW)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], _intent_entry(tmp_path, 0, earlier)["outcome"]) == (
        ("filled", "filled") if finished else ("ambiguous", "pending")
    )
    assert row["events"][-1] == {"type": "ambiguous", "at": NOW.isoformat(), "what": f"the venue's order read has no order {_TXID}"}
    assert [(r.levelname, r.getMessage()) for r in records] == [
        (
            "WARNING" if finished else "CRITICAL",
            f"ledgered order O-gone matches no venue order -- the venue's order read has no order {_TXID}; its row is "
            "marked ambiguous",
        )
    ]
    assert len(venue.calls) == 1


@pytest.mark.parametrize("finished", [False, True])
@pytest.mark.parametrize(
    "status, resting",
    [
        (OrderStatus.ACCEPTED, True),  # Kraken's `open`
        (OrderStatus.INITIALIZED, True),  # Kraken's `pending`
        (OrderStatus.CANCELED, False),
    ],
)
def test_a_venue_report_still_resting_for_an_order_the_cache_lacks_is_logged_critical(tmp_path, finished, status, resting):
    """The Cache holds no order under the row's ids, yet the venue reports one still resting: startup
    reconciliation dropped it, and no cancel this process can issue reaches it. A report that ended
    says nothing of the kind."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-dropped", reduce_only=False, when=earlier, venue_order_id=_TXID)
    if finished:
        update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-dropped", state="canceled", add_filled_qty=0.0004)
    venue = _VenueOrders(_report(_TXID, status, filled_qty="0.0004" if finished else "0"))

    with _executor_errors(level=logging.CRITICAL) as records:
        _executor(
            tmp_path, client=StubClient(StubCache()), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue
        ).on_timer(NOW)

    assert [r.getMessage() for r in records] == (
        [
            f"ledgered order O-dropped (Kraken {_TXID}) rests at Kraken ({status.name}) but this process's Cache does not "
            "hold it, so neither the startup pass nor a kill trip can cancel it -- cancel it by hand on Kraken's "
            "open-orders page"
        ]
        if resting
        else []
    )
    assert not _kill_file(tmp_path).exists()


# --- the classification reads Kraken's own list ----------------------------------------------------


@pytest.mark.parametrize(
    "reports, stale, said",
    [
        ([], True, "not listed"),  # Kraken lists nothing under the txid: closed before the read's hour, or never open
        ([(OrderStatus.CANCELED,)], True, "canceled"),
        ([(OrderStatus.FILLED,)], True, "filled"),
        ([(OrderStatus.ACCEPTED,)], False, None),  # the order rests: cancelled as an order with no row
    ],
)
def test_the_startup_pass_cancels_a_cache_open_order_only_when_kraken_lists_it_open(tmp_path, reports, stale, said):
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    venue = _VenueOrders(*[_report(_TXID, *status) for status in reports])
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW)

    assert venue.calls == [NOW - timedelta(hours=1)]
    assert [str(cid) for cid in client.canceled] == ([] if stale else [_TXID])
    assert ex._stale_copies == ({_TXID} if stale else set())
    assert [r.getMessage() for r in records if "stale open copy" in r.getMessage()] == (
        [f"adopted order {_TXID} is {said} at the venue -- its stale open copy stays in the Cache and no cancel is sent"]
        if stale
        else []
    )
    assert ex._reconciliation_refusal is None


def test_the_builders_default_venue_reader_answers_one_read_and_fails_a_later_one(tmp_path):
    reader = _executor(tmp_path, client=StubClient())._venue_orders
    assert reader(NOW) == []
    with pytest.raises(pytest.fail.Exception, match="pass venue_orders"):
        reader(NOW)


def test_an_open_copy_with_no_kraken_id_is_cancelled_on_a_listing_that_holds_no_order(tmp_path):
    """An open copy that carries no Kraken id -- a submission nobody acknowledged, its cancel out -- is cancelled by
    its client order id on a listing that holds no order, and is never called stale."""
    order = _unaccepted_order("O-unacked")
    order.apply(_event(OrderPendingCancel, client_order_id="O-unacked"))
    assert order.venue_order_id is None and order.is_open
    client = StubClient(StubCache(open_orders=[order]))
    venue = _VenueOrders()
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW)

    assert venue.calls == [NOW - timedelta(hours=1)]  # the listing was read, and holds no order
    assert [str(cid) for cid in client.canceled] == ["O-unacked"] and ex._stale_copies == set()
    assert [r.getMessage() for r in records if "stale open copy" in r.getMessage()] == []


def test_a_classification_read_that_fails_refuses_no_plan_and_cancels_what_the_cache_holds_open(tmp_path):
    """The read no row needed is the classification's alone: failing, it costs the stale-copy reading and nothing else."""
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    venue = _VenueOrders(raises=RuntimeError("timed out"))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW)

    assert [str(cid) for cid in client.canceled] == [_TXID] and ex._stale_copies == set()
    assert ex._reconciliation_refusal is None
    assert [(r.levelno, r.getMessage()) for r in records if "could not be read" in r.getMessage()] == [
        (
            logging.WARNING,
            "the venue's orders could not be read for the startup classification -- no ledgered row needed the read, "
            "and every open order the Cache holds is classified without it",
        )
    ]


def test_a_read_a_row_needed_that_fails_leaves_the_classification_cancelling_and_still_refuses_every_plan(tmp_path):
    """The other failed read: a row needed it, so the refusal stands as before, and with no listing no copy is
    called stale -- the open order with no row is cancelled."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-closed", reduce_only=True, when=earlier, venue_order_id="OCLOSE-D0000-000001")
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    venue = _VenueOrders(raises=RuntimeError("timed out"))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)

    ex.on_timer(NOW)

    assert [str(cid) for cid in client.canceled] == [_TXID] and ex._stale_copies == set()
    assert ex._reconciliation_refusal is not None


@pytest.mark.parametrize(
    "unanswered, read, kept", [(False, True, True), (True, True, False), (True, False, True)], ids=["answered", "owed", "unread"]
)
def test_a_ledgered_reducer_whose_cancel_went_unanswered_is_cancelled_where_one_nobody_cancelled_is_kept(
    tmp_path, unanswered, read, kept
):
    """A reducer rests on its row's word that it should. A cancel this engine sent it that nobody answered --
    the open copy's history ending on the flagged rejection -- is the engine's later word that it should not, so
    the pass cancels it while Kraken lists it open, whatever its row's `reduce_only`. With Kraken's orders unread,
    nothing lists it open and it is kept as with no cancel sent; the Cache answering for the row, the read was the
    classification's alone, and its failure refuses no plan."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-reducer", reduce_only=True, when=earlier, venue_order_id=_TXID)
    order = _resting_limit_order(_TXID, venue_order_id=_TXID)
    if unanswered:
        order.apply(_event(OrderPendingCancel, client_order_id=_TXID))
        order.apply(_event(OrderCancelRejected, client_order_id=_TXID, reason="INFLIGHT_TIMEOUT", reconciliation=True))
    client = StubClient(StubCache(open_orders=[order]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED)) if read else _VenueOrders(raises=RuntimeError("timed out"))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW)

    assert [str(cid) for cid in client.canceled] == ([] if kept else [_TXID])
    assert [r.getMessage() for r in records if _TXID in r.getMessage()] == [
        f"adopted resting order {_TXID} is a ledgered reducer -- left resting and re-attached"
        if kept
        else f"canceling adopted resting order {_TXID} -- a cancel this engine sent it went unanswered"
    ]
    assert ex._reconciliation_refusal is None
    assert [r.getMessage() for r in records if "could not be read" in r.getMessage()] == (
        []
        if read
        else [
            "the venue's orders could not be read for the startup classification -- no ledgered row needed the read, "
            "and every open order the Cache holds is classified without it"
        ]
    )


def _restored_reducer_whose_cancel_met(history):
    """The Cache's copy of a reducer a previous process placed, 0.001 under this engine's own id and `_TXID`, whose
    one cancel met `history`: a late acceptance of a submission cancelled unacknowledged, with or without the
    venue's refusal ahead of it, or a rejection, the timeout's flagged one or the venue's own, with or without a
    0.0004 fill landing first."""
    cid = "O-reducer"
    if history in ("a-late-acceptance", "the-venues-refusal-then-a-late-acceptance"):
        order = _unaccepted_order(cid)
        order.apply(_event(OrderPendingCancel, client_order_id=cid))
        if history != "a-late-acceptance":
            order.apply(_event(OrderCancelRejected, client_order_id=cid, reason="EOrder:Unknown order"))
        order.apply(_event(OrderAccepted, client_order_id=cid, venue_order_id=VenueOrderId(_TXID)))
        return order
    order = _resting_limit_order(cid, quantity="0.001", venue_order_id=_TXID)
    order.apply(_event(OrderPendingCancel, client_order_id=cid))
    if history.startswith("a-fill-then"):
        order.apply(_fill(cid, 0.0004, venue_order_id=VenueOrderId(_TXID)))
    timed_out = history.endswith("the-timeout")
    reason = "INFLIGHT_TIMEOUT" if timed_out else "EOrder:Unknown order"
    order.apply(_event(OrderCancelRejected, client_order_id=cid, reason=reason, reconciliation=timed_out))
    return order


@pytest.mark.parametrize(
    "history, filled, kept",
    [
        ("a-fill-then-the-timeout", "0.0004", False),
        ("a-late-acceptance", "0", False),
        ("the-venues-refusal-then-a-late-acceptance", "0", False),
        ("the-venues-refusal", "0", True),
        ("a-fill-then-the-venues-refusal", "0.0004", True),
    ],
)
def test_a_restored_reducer_is_cancelled_for_a_cancel_nobody_answered_whatever_landed_behind_it_and_kept_for_one_the_venue_refused(
    tmp_path, history, filled, kept
):
    """The cache restores a reducer's history with its copy, so the classification reads what followed its cancel."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-reducer", reduce_only=True, when=earlier, venue_order_id=_TXID)
    order = _restored_reducer_whose_cancel_met(history)
    assert (order.is_open, order.is_inflight, str(order.venue_order_id)) == (True, False, _TXID)
    client = StubClient(StubCache(open_orders=[order]))
    venue = _VenueOrders(_report(_TXID, order.status, filled_qty=filled))
    ex = _executor(
        tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, config=_cache_config(tmp_path)
    )

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW)

    assert [str(cid) for cid in client.canceled] == ([] if kept else ["O-reducer"])
    assert [r.getMessage() for r in records if r.getMessage().startswith(("canceling", "adopted resting order"))] == [
        "adopted resting order O-reducer is a ledgered reducer -- left resting and re-attached"
        if kept
        else f"canceling restored order O-reducer, {'open' if filled == '0' else 'partial'} -- a cancel this engine sent it "
        "went unanswered"
    ]
    assert _intent_entry(tmp_path, 0, earlier)["outcome"] == ("pending" if kept else "revoked")
