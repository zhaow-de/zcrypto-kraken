"""`ProbeExecutor`'s stale-socket watchdog: the grace, the freeze, the lift.

Its tests reach `cli/config.py`, `cli/engine/execledger.py`, `cli/engine/instruments.py`, `cli/engine/journal.py`,
`cli/engine/probeplan.py`, `cli/engine/tracking.py` and `cli/engine/venue.py` through
`tests/engine_executor_builders.py` and the doubles of `tests/test_engine_executor.py`; each is named here so
`infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from nautilus_trader.common import SocketState
from nautilus_trader.model import (
    ClientOrderId,
    OrderAccepted,
    OrderCanceled,
    OrderCancelRejected,
    OrderPendingCancel,
    OrderStatus,
    VenueOrderId,
)
from test_engine_executor import (
    NOW,
    RecordingMetrics,
    StubCache,
    StubClient,
    _Clock,
    _resting_limit_order,
    _VenueCancel,
    _VenueHoldings,
    _VenueOrders,
)

import cli.engine.executor as executor_module
from cli.engine.execgate import ARM_FILE, GateLevel, exec_dir
from cli.engine.executor import set_executor_hooks
from tests.engine_executor_builders import (
    _OTHER_TXID,
    _TXID,
    _advance_ticks,
    _advance_with_quotes,
    _boundary,
    _cache_config,
    _canceled,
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
    _pending_plan_entry,
    _plan_dict,
    _reconnect,
    _record,
    _report,
    _resting_executor,
    _restored_order,
    _socket,
    _submitted_row,
)

# --- the stale-socket watchdog: the grace, the freeze, the lift ----------------------------------------


def _frozen_executor(tmp_path, *, venue_orders=None, venue_cancel=None, venue_holdings=None):
    """The cut carried to the timeout: a rest-hold order accepted under `_TXID` and held in the Cache, both
    endpoints reported down, ticks with quotes past the grace so the freeze's cancel is the one, then
    the engine's own flagged rejection of that cancel, which gives the re-read pass a row to read. The
    order stays in the Cache's open list, ACCEPTED again and out of flight."""
    ex, client, clock = _resting_executor(
        tmp_path,
        intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)],
        venue_orders=venue_orders if venue_orders is not None else _VenueOrders(_report(_TXID, OrderStatus.CANCELED)),
        venue_cancel=venue_cancel if venue_cancel is not None else _VenueCancel(),
        venue_holdings=venue_holdings,
    )
    order = _resting_limit_order("O-1", venue_order_id=_TXID)
    _hold_in_cache(client, order)
    ex.on_order_event(_event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID)))
    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-data-streams"))
    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-user-streams"))
    _advance_with_quotes(ex, client, clock, minutes=1)
    order.apply(_event(OrderPendingCancel, client_order_id="O-1"))
    undone = _event(OrderCancelRejected, client_order_id="O-1", reason="INFLIGHT_TIMEOUT", reconciliation=True)
    order.apply(undone)
    ex.on_order_event(undone)
    assert (order.status, order.is_inflight) == (OrderStatus.ACCEPTED, False)
    assert _record(tmp_path)["submitted"][0]["state"] == "ambiguous"  # the timeout landed: the pass has a row to read
    return ex, client, clock


def test_a_three_second_blip_revokes_nothing_and_a_partial_cut_past_the_grace_revokes_the_resting_intent_on_its_ack(tmp_path):
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)])
    ex.on_order_event(_event(OrderAccepted, client_order_id=client.last_order_id, venue_order_id=VenueOrderId(_TXID)))
    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-user-streams"))
    clock.now += timedelta(seconds=3)
    ex.on_timer(clock.now)  # a tick inside the blip, so a grace shorter than the blip would freeze here
    ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-user-streams"))
    _advance_with_quotes(ex, client, clock, minutes=1)
    assert client.canceled == [] and not ex._frozen
    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-data-streams"))  # the execution socket stays up
    _advance_with_quotes(ex, client, clock, minutes=1)  # a tick every 10 s, past the 30 s grace
    assert ex._frozen and client.canceled == [client.last_order_id]
    ex.on_order_event(_canceled(client.last_order_id))  # the ack the execution socket carries
    assert _intent_outcome(tmp_path) == "revoked" and "socket_down" in _intent_entry(tmp_path, 0)["reasons"]


def test_a_cut_of_both_endpoints_past_the_grace_sends_the_cancel_and_the_row_ends_ambiguous_on_the_flagged_rejection(tmp_path):
    ex, client, clock = _frozen_executor(tmp_path)  # both endpoints down, the freeze's one cancel out and timed out
    assert ex._frozen and [str(cid) for cid in client.canceled] == ["O-1"]
    assert _intent_outcome(tmp_path) == "ambiguous" and ex._plan is None
    assert "was reconciled, not received" in _intent_entry(tmp_path, 0)["reasons"][0]


def test_the_freezes_sweep_cancels_the_active_order_and_every_other_open_order_once(tmp_path):
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)])
    _hold_in_cache(client, _resting_limit_order("O-1", venue_order_id=_TXID))  # the active's own order, as the library holds it
    _hold_in_cache(client, _resting_limit_order("O-other"))
    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-data-streams"))
    _advance_with_quotes(ex, client, clock, minutes=1)
    assert ex._frozen and sorted(str(cid) for cid in client.canceled) == ["O-1", "O-other"]


def test_a_freeze_with_no_intent_live_refuses_the_next_plans_every_intent_with_socket_down(tmp_path):
    clock = _Clock()
    ex = _executor(tmp_path, clock=clock)
    ex.on_timer(clock.now)  # the startup pass
    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-user-streams"))
    clock.now += timedelta(seconds=31)
    ex.on_timer(clock.now)
    assert ex._frozen
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)]))
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)
    intents = [_intent_entry(tmp_path, index) for index in (0, 1)]
    assert [entry["outcome"] for entry in intents] == ["refused", "refused"]
    assert all("socket_down" in entry["reasons"] for entry in intents)


def test_the_freeze_lifts_only_once_the_set_is_empty_and_a_completed_pass_has_settled(tmp_path):
    holdings = _VenueHoldings({})
    ex, client, clock = _frozen_executor(tmp_path, venue_holdings=holdings)  # helper: the cut above, frozen
    ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-data-streams"))
    assert ex._frozen  # one endpoint still down
    ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-user-streams"))
    assert ex._frozen  # the set is empty but no pass has run
    with _executor_errors(level=logging.INFO) as records:
        ex.on_timer(clock.now)  # the pass runs with nothing in flight and settles
        ex.on_timer(clock.now + timedelta(seconds=5))  # the lift's condition still holds: nothing lifts twice
    assert not ex._frozen and holdings.calls >= 2
    assert sum("freeze lifted" in r.getMessage() for r in records) == 1


def test_the_freeze_and_its_lift_publish_the_watchdog_gauge(tmp_path):
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex, client, clock = _frozen_executor(tmp_path)
    ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-data-streams"))
    ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-user-streams"))
    ex.on_timer(clock.now)
    assert metrics.frozen == [True, False]


def test_a_stale_entry_holds_the_freeze_and_the_published_level_at_none(tmp_path):
    ex, client, clock = _frozen_executor(tmp_path)
    ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-data-streams"))
    # the execution socket's return under another string
    ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-user-streams-2"))
    _advance_ticks(ex, minutes=20)
    verdict = ex._evaluate(clock.now)
    assert ex._frozen and verdict.level == GateLevel.NONE and "socket_down" in verdict.reasons


def test_a_pass_whose_budget_is_spent_leaves_the_freeze_standing(tmp_path):
    ex, client, clock = _frozen_executor(tmp_path, venue_orders=_VenueOrders(raises=RuntimeError("down")))
    ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-data-streams"))
    ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-user-streams"))
    _advance_ticks(ex, minutes=1)
    assert ex._frozen and ex._reread_tries == 0


def test_a_settle_that_fails_on_the_returns_pass_spends_one_try_and_the_next_ticks_pass_lifts_the_freeze(tmp_path):
    holdings = _VenueHoldings({})
    ex, client, clock = _frozen_executor(tmp_path, venue_holdings=holdings)
    holdings._raises = RuntimeError("down")  # the startup's settle answered; the return's fails
    ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-data-streams"))
    ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-user-streams"))
    ex.on_timer(clock.now)  # the pass's reads answer, its settle fails: one try spent, the freeze stands
    assert ex._frozen and ex._reread_tries == 2
    holdings._raises = None
    ex.on_timer(clock.now + timedelta(seconds=5))
    assert not ex._frozen and ex._reread_tries == 0


def test_a_pass_completed_before_the_cut_lifts_nothing_until_both_endpoints_are_back_and_a_pass_after_the_return_completes(
    tmp_path,
):
    holdings = _VenueHoldings({})
    clock = _Clock()
    ex = _executor(tmp_path, clock=clock, venue_holdings=holdings)
    ex.on_timer(clock.now)  # the startup pass
    clock.now += executor_module._GATE_REFRESH
    ex.on_timer(clock.now)  # the idle refresh reads the gate armed, which a return's arm reads
    _reconnect(ex)  # a blip before the cut: its return arms the pass
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)  # the pass completes, so both moments the lift reads are set before the cut
    assert ex._sockets_emptied_at is not None and ex._reread_completed_at is not None
    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-data-streams"))
    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-user-streams"))
    clock.now += timedelta(seconds=31)
    ex.on_timer(clock.now)
    assert ex._frozen
    clock.now += timedelta(seconds=5)
    ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-data-streams"))
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)  # the data socket's pass completes with the execution socket still down
    assert ex._frozen
    holdings._raises = RuntimeError("down")
    clock.now += timedelta(seconds=5)
    ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-user-streams"))
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)  # the last return's pass fails its holdings read: none has completed since that return
    assert ex._frozen
    holdings._raises = None
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)  # the pass after the last return completes
    assert not ex._frozen


def test_a_disarmed_return_over_a_row_the_cut_stranded_leaves_the_freeze_standing_with_no_read_until_the_first_armed_pass_re_cancels_it(
    tmp_path,
):
    venue, cancel, holdings = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED)), _VenueCancel(), _VenueHoldings({})
    ex, client, clock = _frozen_executor(tmp_path, venue_orders=venue, venue_cancel=cancel, venue_holdings=holdings)
    arm = exec_dir(tmp_path) / ARM_FILE
    arm.unlink()
    clock.now += executor_module._GATE_REFRESH
    ex.on_timer(clock.now)  # the idle refresh reads the gate disarmed
    reads = (len(venue.calls), holdings.calls)
    with _executor_errors(level=logging.CRITICAL) as records:
        ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-data-streams"))
        ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-user-streams"))
        for _ in range(50):
            clock.now += timedelta(seconds=5)
            ex.on_timer(clock.now)
    assert ex._frozen and (len(venue.calls), holdings.calls, cancel.calls) == (*reads, [])
    assert [r.getMessage() for r in records] == [
        "the execution watchdog's freeze stands -- the sockets are back and the engine is disarmed, but the cut may "
        "have left an order resting at Kraken unread, the ledger's open or ambiguous rows: "
        f"O-1 (Kraken {_TXID}); while the engine stays disarmed, cancel each by hand on Kraken's open-orders page"
    ]
    arm.touch()
    clock.now += executor_module._GATE_REFRESH
    ex.on_timer(clock.now)  # the idle refresh at this tick's end reads the gate armed
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)
    assert (len(venue.calls), holdings.calls, cancel.calls) == (reads[0] + 1, reads[1] + 1, [(_TXID, "BTC/EUR.KRAKEN")])
    assert _record(tmp_path)["submitted"][0]["state"] == "canceled" and not ex._frozen


def test_a_disarmed_hold_over_a_stranded_row_stands_across_two_utc_day_rolls_and_the_first_armed_pass_reads_it_from_the_cuts_day(
    tmp_path,
):
    venue, cancel, holdings = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED)), _VenueCancel(), _VenueHoldings({})
    ex, client, clock = _frozen_executor(tmp_path, venue_orders=venue, venue_cancel=cancel, venue_holdings=holdings)
    arm = exec_dir(tmp_path) / ARM_FILE
    arm.unlink()
    clock.now += executor_module._GATE_REFRESH
    ex.on_timer(clock.now)  # the idle refresh reads the gate disarmed
    reads = (len(venue.calls), holdings.calls)
    until = datetime(2026, 8, 16, 6, tzinfo=timezone.utc)  # the row's record, filed on the 14th, is outside the two-day window
    with _executor_errors(level=logging.CRITICAL) as records:
        ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-data-streams"))
        ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-user-streams"))
        while clock.now < until:
            clock.now += timedelta(hours=1)
            ex.on_timer(clock.now)
            assert ex._frozen, clock.now
    assert (len(venue.calls), holdings.calls, cancel.calls) == (*reads, [])
    assert [r.getMessage() for r in records] == [
        "the execution watchdog's freeze stands -- the sockets are back and the engine is disarmed, but the cut may "
        "have left an order resting at Kraken unread, the ledger's open or ambiguous rows: "
        f"O-1 (Kraken {_TXID}); while the engine stays disarmed, cancel each by hand on Kraken's open-orders page"
    ]
    arm.touch()
    clock.now += executor_module._GATE_REFRESH
    ex.on_timer(clock.now)  # the idle refresh at this tick's end reads the gate armed
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)
    assert (len(venue.calls), holdings.calls, cancel.calls) == (reads[0] + 1, reads[1] + 1, [(_TXID, "BTC/EUR.KRAKEN")])
    assert venue.calls[-1] == _boundary(NOW) - executor_module._VENUE_READ_MARGIN
    assert _record(tmp_path)["submitted"][0]["state"] == "canceled" and _intent_outcome(tmp_path) == "ambiguous"
    assert not ex._frozen and ex._frozen_at is None


def test_a_restored_row_a_fill_reached_and_a_terminal_closed_before_the_cut_is_repaired_by_the_first_armed_pass_two_day_rolls_on(
    tmp_path,
):
    clock = _Clock()
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=2)
    _submitted_row(tmp_path, "O-reducer", reduce_only=True, when=earlier, venue_order_id=_TXID)
    _submitted_row(tmp_path, "O-other", reduce_only=True, when=earlier, index=1, venue_order_id=_OTHER_TXID)
    order, other = _restored_order("O-reducer"), _resting_limit_order("O-other", venue_order_id=_OTHER_TXID)
    client = StubClient(StubCache(open_orders=[order, other]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED), _report(_OTHER_TXID, OrderStatus.ACCEPTED))
    cancel, holdings = _VenueCancel(), _VenueHoldings({})
    ex = _executor(
        tmp_path,
        client=client,
        gate=_gate(tmp_path, GateLevel.REDUCE_ONLY),
        clock=clock,
        venue_orders=venue,
        venue_cancel=cancel,
        venue_holdings=holdings,
        config=_cache_config(tmp_path),
    )
    ex.on_timer(clock.now)  # the startup pass keeps both reducers
    arm = exec_dir(tmp_path) / ARM_FILE
    arm.unlink()
    clock.now += executor_module._GATE_REFRESH
    ex.on_timer(clock.now)  # the idle refresh reads the gate disarmed
    fill = _fill("O-reducer", 0.0004, venue_order_id=VenueOrderId(_TXID), trade_id="T-race")
    order.apply(fill)
    ex.on_order_event(fill)
    canceled = _event(OrderCanceled, client_order_id="O-reducer")
    order.apply(canceled)
    client.cache._open_orders.remove(order)
    client.cache._closed_orders.append(order)
    ex.on_order_event(canceled)
    assert (_record(tmp_path, earlier)["submitted"][0]["state"], ex._restored_fills) == ("canceled", {"O-reducer"})
    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-data-streams"))
    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-user-streams"))
    clock.now += timedelta(seconds=31)
    ex.on_timer(clock.now)
    assert ex._frozen
    reads = (len(venue.calls), holdings.calls)
    until = datetime(2026, 8, 16, 6, tzinfo=timezone.utc)  # the rows' record, filed on the 14th, is outside the two-day window
    with _executor_errors(level=logging.CRITICAL) as records:
        ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-data-streams"))
        ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-user-streams"))
        while clock.now < until:
            clock.now += timedelta(hours=1)
            ex.on_timer(clock.now)
            assert ex._frozen, clock.now
    assert (len(venue.calls), holdings.calls, cancel.calls) == (*reads, [])
    assert [r.getMessage() for r in records] == [
        "the execution watchdog's freeze stands -- the sockets are back and the engine is disarmed, but the cut may "
        "have left an order resting at Kraken unread, the ledger's open or ambiguous rows: "
        f"O-other (Kraken {_OTHER_TXID}); while the engine stays disarmed, cancel each by hand on Kraken's open-orders page"
    ]
    venue.reports = [_report(_TXID, OrderStatus.CANCELED, filled_qty="0.0004"), _report(_OTHER_TXID, OrderStatus.ACCEPTED)]
    arm.touch()
    clock.now += executor_module._GATE_REFRESH
    ex.on_timer(clock.now)  # the idle refresh at this tick's end reads the gate armed
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)
    assert venue.calls[reads[0] :] == [_boundary(earlier) - executor_module._VENUE_READ_MARGIN]
    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], row["filled_qty"], row["events"][-1]["event"]) == ("canceled", 0.0004, "reconciled")
    entry = _intent_entry(tmp_path, 0, earlier)
    assert (entry["outcome"], entry["filled_qty"]) == ("revoked", 0.0004)
    assert ex._restored_fills == set() and not ex._frozen


def test_a_disarmed_return_with_no_open_row_lifts_the_freeze_with_no_read_and_the_first_armed_tick_runs_the_owed_pass(tmp_path):
    holdings = _VenueHoldings({})
    clock = _Clock()
    ex = _executor(tmp_path, clock=clock, venue_holdings=holdings)
    arm = exec_dir(tmp_path) / ARM_FILE
    arm.unlink()
    ex.on_timer(clock.now)  # the startup pass: its one book read
    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-data-streams"))
    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-user-streams"))
    clock.now += executor_module._GATE_REFRESH
    ex.on_timer(clock.now)  # past the grace the watchdog freezes; the idle refresh reads the gate disarmed
    assert ex._frozen
    ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-data-streams"))
    assert ex._frozen  # one endpoint still down
    ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-user-streams"))
    assert not ex._frozen  # no row open: the return that empties the set lifts it, with no pass
    clock.now += executor_module._GATE_REFRESH
    ex.on_timer(clock.now)
    assert (ex._reread_tries, holdings.calls) == (0, 1)
    arm.touch()
    clock.now += executor_module._GATE_REFRESH
    ex.on_timer(clock.now)  # the idle refresh at this tick's end reads the gate armed
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)  # the first armed tick runs the owed pass
    assert (ex._reread_tries, holdings.calls) == (0, 2)


def test_an_owed_pass_is_cleared_by_its_endpoints_next_drop_so_the_first_armed_tick_reads_nothing_inside_the_cut(tmp_path):
    holdings = _VenueHoldings({})
    clock = _Clock()
    ex = _executor(tmp_path, clock=clock, venue_holdings=holdings)
    arm = exec_dir(tmp_path) / ARM_FILE
    arm.unlink()
    ex.on_timer(clock.now)  # the startup pass: its one book read
    clock.now += executor_module._GATE_REFRESH
    ex.on_timer(clock.now)  # the idle refresh reads the gate disarmed
    _reconnect(ex)  # the data socket down and back while disarmed
    assert ex._reread_owed
    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-data-streams"))
    assert not ex._reread_owed
    arm.touch()
    clock.now += executor_module._GATE_REFRESH
    ex.on_timer(clock.now)  # the idle refresh at this tick's end reads the gate armed
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)
    assert holdings.calls == 1
    ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-data-streams"))  # the armed return arms it
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)
    assert holdings.calls == 2


def test_a_pass_an_armed_return_set_waits_owed_while_the_gate_reads_disarmed_and_resumes_on_the_tries_it_kept(tmp_path):
    holdings = _VenueHoldings({})
    clock = _Clock()
    ex = _executor(tmp_path, clock=clock, venue_holdings=holdings)
    ex.on_timer(clock.now)  # the startup pass: its one book read
    clock.now += executor_module._GATE_REFRESH
    ex.on_timer(clock.now)  # the idle refresh reads the gate armed
    _reconnect(ex)  # the armed return arms the pass
    holdings._raises = RuntimeError("down")
    arm = exec_dir(tmp_path) / ARM_FILE
    arm.unlink()
    clock.now += executor_module._GATE_REFRESH
    ex.on_timer(clock.now)  # the pass's settle fails; the idle refresh at the tick's end reads disarmed
    assert (holdings.calls, ex._reread_tries) == (2, 2)
    for _ in range(3):
        clock.now += timedelta(seconds=5)
        ex.on_timer(clock.now)
    assert (holdings.calls, ex._reread_tries, ex._reread_owed) == (2, 2, True)
    arm.touch()
    clock.now += executor_module._GATE_REFRESH
    ex.on_timer(clock.now)  # the idle refresh at this tick's end reads the gate armed
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)
    assert (holdings.calls, ex._reread_tries, ex._reread_owed) == (3, 1, False)
    holdings._raises = None
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)
    assert (holdings.calls, ex._reread_tries) == (4, 0)


def test_a_repeated_drop_of_one_endpoint_keeps_the_grace_running_from_its_first_drop(tmp_path):
    clock = _Clock()
    ex = _executor(tmp_path, clock=clock)
    ex.on_timer(clock.now)
    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-user-streams"))
    clock.now += timedelta(seconds=20)
    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-user-streams"))  # the same cut, reported again
    clock.now += timedelta(seconds=11)
    ex.on_timer(clock.now)  # 31 s after the first drop, 11 s after the second
    assert ex._frozen


def test_the_freeze_lifts_over_an_order_whose_cancel_timed_out_and_a_later_sweep_sends_its_stale_copy_nothing(tmp_path):
    """The cut's own order rests on a cancel nobody answered: the return's pass reads it, Kraken reports it closed,
    the row settles and the freeze lifts, the Cache's copy left open and stale. A sweep after that cancels every
    other open order and sends the stale copy nothing, since Kraken refuses a cancel of an order it has closed."""
    ex, client, clock = _frozen_executor(tmp_path)  # Kraken reports the order CANCELED
    ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-data-streams"))
    ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-user-streams"))
    ex.on_timer(clock.now)
    assert not ex._frozen and _record(tmp_path)["submitted"][0]["state"] == "canceled"
    assert ex._stale_copies == {"O-1"} and client.cache.order(ClientOrderId("O-1")).is_open
    _hold_in_cache(client, _resting_limit_order("O-other"))

    ex._cancel_resting(None)

    assert [str(cid) for cid in client.canceled] == ["O-1", "O-other"]  # the freeze's one cancel of O-1, and no second
