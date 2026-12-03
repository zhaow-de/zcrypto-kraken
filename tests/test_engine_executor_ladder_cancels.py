"""The maker-first ladder's fix round: a cancel the venue refuses, denies or never answers, the refusal the venue's
record settles, and the fallback IOC and disposal caps around them.

Its tests reach `cli/config.py`, `cli/engine/accumledger.py`, `cli/engine/instruments.py`, `cli/engine/journal.py`,
`cli/engine/probeplan.py`, `cli/engine/tracking.py`, `cli/engine/venue.py`, `tests/fixtures/rung2/cycle-12.json` and
`tests/fixtures/rung2/venue-12.json` through `tests/engine_executor_builders.py` and the doubles of
`tests/test_engine_executor.py`; each is named here so `infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import logging
from datetime import timedelta

import pytest
from nautilus_trader.common import SocketState
from nautilus_trader.model import (
    OrderCancelDenied,
    OrderCanceled,
    OrderCancelRejected,
    OrderModifyRejected,
    OrderPendingCancel,
    OrderRejected,
    OrderStatus,
    TimeInForce,
)
from test_engine_executor import NOW, RecordingMetrics, StubClient, _Clock, _resting_limit_order, _VenueOrders

import cli.engine.executor as executor_module
from cli.engine.errors import EngineError
from cli.engine.execgate import ARM_FILE, KILL_FILE, exec_dir
from cli.engine.execledger import open_submitted_rows
from cli.engine.executor import set_executor_hooks
from tests.engine_executor_builders import (
    _RUNG2_12Z,
    _accepted,
    _advance_with_quotes,
    _boundary,
    _boundary_executor,
    _canceled,
    _deliver_fill,
    _drop_plan,
    _event,
    _executor,
    _executor_errors,
    _fill,
    _intent,
    _intent_entry,
    _intent_outcome,
    _kill_file,
    _left_pending_cancel,
    _only,
    _plan_dict,
    _quote,
    _record,
    _rejected,
    _report,
    _resting_executor,
    _rung2_record,
    _socket,
    _unix_nanos,
)

# --- the ladder's fix round -----------------------------------------------------------------------


def test_an_accepted_ioc_coming_back_fires_the_next_ioc_never_a_new_gtc(tmp_path):
    """The adapter acknowledges an IOC like any other order. If that acknowledgment put the intent
    back in the resting regime, the IOC's unfilled remainder would read as the venue-cancel crossing
    surface: a reprice burned and a post-only GTC submitted after the time-box already expired --
    up to 7 orders where the design allows 4."""
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))
    _advance_with_quotes(ex, client, clock, minutes=16)
    ex.on_order_event(_canceled(client.last_order_id))
    assert client.submitted[1][0].time_in_force == TimeInForce.IOC

    ex.on_order_event(_accepted(client.last_order_id))  # the venue acknowledges the IOC
    ex.on_order_event(_canceled(client.last_order_id))

    assert len(client.submitted) == 3
    third, _ = client.submitted[2]
    assert third.time_in_force == TimeInForce.IOC and third.post_only is False


def test_a_fill_pair_that_sums_an_ulp_short_still_terminates_the_intent(tmp_path):
    """0.1 + 0.7 == 0.7999999999999999 -- an ulp under the 0.8 that was ordered. An exact
    `filled >= qty` test strands a fully-filled intent on a dead order forever: the time-box then
    cancels it and the venue answers a cancel-rejection. A remainder below one lot step can never be
    ordered anyway, which is the judgment the BelowMinimum path already makes."""
    assert 0.1 + 0.7 < 0.8  # the defect this pins, spelled out
    ex, client, clock = _resting_executor(tmp_path, bid=37.5, ask=37.6)
    assert client.submitted[0][0].quantity == 0.8  # 30 EUR / 37.50
    ex.on_order_event(_accepted(client.last_order_id))

    _deliver_fill(ex, client, client.last_order_id, 0.1, px=37.5)
    _deliver_fill(ex, client, client.last_order_id, 0.7, px=37.5)

    assert _record(tmp_path)["submitted"][0]["state"] == "filled"
    assert _intent_outcome(tmp_path) == "filled"


def test_a_cancel_rejection_parks_the_intent_ambiguous_and_halts_the_plan(tmp_path):
    """The venue positively says the cancel failed, and Kraken's order read does not return the order, so it may
    still rest. Nothing may be submitted against a position this process can no longer describe."""
    venue = _VenueOrders()
    ex, client, clock = _resting_executor(
        tmp_path, intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)], venue_orders=venue
    )
    ex.on_order_event(_accepted(client.last_order_id))
    (exec_dir(tmp_path) / KILL_FILE).touch()
    clock.now = NOW + timedelta(seconds=5)
    ex.on_quote(_quote())
    ex.on_timer(clock.now)
    assert client.canceled

    ex.on_order_event(_event(OrderCancelRejected, client_order_id=client.last_order_id, reason="EOrder:Unknown order"))

    assert len(client.submitted) == 1 and venue.calls == [_boundary(NOW) - timedelta(hours=1)]
    assert _intent_outcome(tmp_path) == "ambiguous"
    # The order may still rest, so the row stays OPEN for re-attach -- never a terminal state.
    assert _record(tmp_path)["submitted"][0]["state"] == "accepted"
    assert _intent_outcome(tmp_path, 1) == "refused"


def test_a_cancel_the_client_denied_before_sending_parks_the_intent_ambiguous_at_once_and_halts_the_plan(tmp_path):
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)])
    ex.on_order_event(_accepted(client.last_order_id))
    (exec_dir(tmp_path) / KILL_FILE).touch()
    clock.now = NOW + timedelta(seconds=5)
    ex.on_quote(_quote())
    ex.on_timer(clock.now)
    assert client.canceled

    with _executor_errors(level=logging.CRITICAL) as records:
        ex.on_order_event(_event(OrderCancelDenied, client_order_id=client.last_order_id, reason="NoExecutionClient"))

    assert [r.getMessage() for r in records] == [
        f"cancel of {client.last_order_id} was DENIED before it was sent (NoExecutionClient) -- the order may still rest; "
        "the plan stops here",
        "plan p-1 dropped after intent 0 ended ambiguous -- 1 later intent(s) will not run",
    ]
    assert len(client.submitted) == 1
    intent = _intent_entry(tmp_path, 0)  # read on the denial's own tick, 25 s inside the `cancelling` deadline
    assert (intent["outcome"], intent["reasons"]) == ("ambiguous", ["cancel denied before it was sent: NoExecutionClient"])
    row = _record(tmp_path)["submitted"][0]
    assert (row["state"], row["events"][-1]["type"]) == ("accepted", "OrderCancelDenied")
    assert _intent_entry(tmp_path, 1)["reasons"] == [
        "not run -- intent 0 ended ambiguous, so the venue state this plan was authorized against is unknown"
    ]


def test_an_order_whose_cancel_the_venue_refused_is_open_and_not_in_flight():
    order = _resting_limit_order("O-1")
    order.apply(_fill("O-1", 0.4))
    order.apply(_event(OrderPendingCancel, client_order_id="O-1"))
    assert order.is_inflight
    order.apply(_event(OrderCancelRejected, client_order_id="O-1", reason="EOrder:Unknown order"))

    assert (order.status, order.is_inflight, order.is_open) == (OrderStatus.PARTIALLY_FILLED, False, True)


# Three lot steps short of the 0.001 ordered.
_SHORT = 0.00099997

_INSIGNIFICANT = "Insignificant volume remaining"


def _refused_after_a_short_fill(tmp_path, *, raises=None, filled=_SHORT):
    """A plan of two intents whose first order, filled `filled` of its 0.001 with no terminal event, has its box's
    cancel out; the venue's orders raise `raises` when given. The refusal is the caller's to deliver."""
    venue = _VenueOrders(raises=raises)
    clock = _Clock()
    client = StubClient()
    ex = _executor(tmp_path, client=client, clock=clock, venue_orders=venue)
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)]))
    ex.on_timer(clock.now)
    ex.on_quote(_quote())
    cid = client.last_order_id
    ex.on_order_event(_accepted(cid))
    if filled:
        _deliver_fill(ex, client, cid, filled)
    _advance_with_quotes(ex, client, clock, minutes=16)
    assert client.canceled == [cid] and ex._active.phase == "cancelling"
    return ex, client, clock, venue, cid


def _closed_short(cid, *, filled_qty=str(_SHORT), status=OrderStatus.FILLED):
    return _report(f"V-{cid}", status, filled_qty=filled_qty, quantity="0.00100000", cancel_reason=_INSIGNIFICANT)


def _refuse(ex, cid):
    ex.on_order_event(_event(OrderCancelRejected, client_order_id=cid, reason="EOrder:Unknown order"))


def test_a_refused_cancel_kraken_reports_closed_with_the_recorded_fill_ends_filled_and_the_plan_goes_on(tmp_path):
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex, client, clock, venue, cid = _refused_after_a_short_fill(tmp_path)
    venue.reports = [_closed_short(cid)]

    with _executor_errors(logging.WARNING) as records:
        _refuse(ex, cid)

    assert [(r.levelno, r.getMessage()) for r in records] == [
        (
            logging.WARNING,
            f"cancel of {cid} was refused by the venue (EOrder:Unknown order), and Kraken reports order V-{cid} closed with "
            f"0.00099997 of 0.001 filled ({_INSIGNIFICANT}) -- its row reads filled, intent 0 ends filled and the plan goes on; "
            "the read took 0.0 s",
        )
    ]
    assert venue.calls == [_boundary(NOW) - timedelta(hours=1)]
    row = _record(tmp_path)["submitted"][0]
    assert (row["state"], row["filled_qty"]) == ("filled", pytest.approx(_SHORT))
    assert row["events"][-2]["type"] == "OrderCancelRejected"
    assert row["events"][-1] == {
        "event": "venue_closed",
        "at": clock.now.isoformat(),
        "venue_order_id": f"V-{cid}",
        "venue_filled_qty": _SHORT,
        "venue_qty": 0.001,
        "reason": _INSIGNIFICANT,
    }
    intent = _intent_entry(tmp_path, 0)
    assert (intent["outcome"], intent["reasons"], intent["filled_qty"]) == ("filled", [], pytest.approx(_SHORT))
    assert metrics.orders.count("filled") == 1 and "ambiguous" not in metrics.orders
    assert ex._active is None and client.unsubscribed == ["BTC/EUR.KRAKEN"]

    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)
    ex.on_quote(_quote("ETH/EUR.KRAKEN", bid=2000.0, ask=2000.1))
    assert [str(order.instrument_id) for order, _ in client.submitted] == ["BTC/EUR.KRAKEN", "ETH/EUR.KRAKEN"]
    assert _intent_entry(tmp_path, 1)["outcome"] == "pending"


@pytest.mark.parametrize("reason", ["EOrder:Unknown order", "EService:Unavailable"])
def test_a_refused_cancel_settles_whatever_reason_the_venue_gives_for_refusing_it(tmp_path, reason):
    ex, client, clock, venue, cid = _refused_after_a_short_fill(tmp_path)
    venue.reports = [_closed_short(cid)]

    ex.on_order_event(_event(OrderCancelRejected, client_order_id=cid, reason=reason))

    assert _intent_entry(tmp_path, 0)["outcome"] == "filled"
    assert _record(tmp_path)["submitted"][0]["state"] == "filled"


def test_a_refused_cancel_of_a_replacement_kraken_reports_closed_ends_its_intent_filled_with_both_orders_fills(tmp_path):
    venue = _VenueOrders()
    ex, client, clock = _resting_executor(
        tmp_path, intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)], venue_orders=venue
    )
    first = client.last_order_id
    ex.on_order_event(_accepted(first))
    _deliver_fill(ex, client, first, 0.0004)
    ex.on_order_event(_canceled(first))
    ex.on_quote(_quote())
    second = client.last_order_id
    assert second != first
    ex.on_order_event(_accepted(second))
    _deliver_fill(ex, client, second, 0.00059997)
    _advance_with_quotes(ex, client, clock, minutes=16)
    assert client.canceled == [second]
    venue.reports = [_report(f"V-{second}", OrderStatus.FILLED, filled_qty="0.00059997", quantity="0.0006")]

    _refuse(ex, second)

    intent = _intent_entry(tmp_path, 0)
    assert (intent["outcome"], intent["filled_qty"]) == ("filled", pytest.approx(0.00099997))


@pytest.mark.parametrize("status", [s for s in OrderStatus.variants() if s != OrderStatus.FILLED], ids=lambda s: s.name)
def test_a_refused_cancel_kraken_reports_in_any_status_but_filled_stays_ambiguous(tmp_path, status):
    """Every status but FILLED, enumerated over the library's own `OrderStatus`, each with the fill this engine recorded."""
    ex, client, clock, venue, cid = _refused_after_a_short_fill(tmp_path)
    venue.reports = [_closed_short(cid, status=status)]

    with _executor_errors(logging.CRITICAL) as records:
        _refuse(ex, cid)

    assert records[0].getMessage() == (
        f"cancel of {cid} was REJECTED by the venue (EOrder:Unknown order), and Kraken reports order V-{cid} {status.name}, "
        "0.00099997 of 0.001 filled, against the 0.00099997 this engine recorded -- its intent ends ambiguous and the plan "
        "stops here"
    )
    _assert_ambiguous_and_dropped(tmp_path, client)


@pytest.mark.parametrize("filled_qty", ["0.00099996", "0.00099998"], ids=["below-the-ledger", "above-the-ledger"])
def test_a_refused_cancel_kraken_reports_filled_with_another_figure_stays_ambiguous(tmp_path, filled_qty):
    ex, client, clock, venue, cid = _refused_after_a_short_fill(tmp_path)
    venue.reports = [_closed_short(cid, filled_qty=filled_qty)]

    with _executor_errors(logging.CRITICAL) as records:
        _refuse(ex, cid)

    assert records[0].getMessage() == (
        f"cancel of {cid} was REJECTED by the venue (EOrder:Unknown order), and Kraken reports order V-{cid} FILLED, "
        f"{float(filled_qty):.12g} of 0.001 filled, against the 0.00099997 this engine recorded -- its intent ends ambiguous "
        "and the plan stops here"
    )
    _assert_ambiguous_and_dropped(tmp_path, client)


def test_a_refused_cancel_of_an_unfilled_order_kraken_reports_closed_with_nothing_filled_stays_ambiguous(tmp_path):
    ex, client, clock, venue, cid = _refused_after_a_short_fill(tmp_path, filled=0.0)
    venue.reports = [_closed_short(cid, filled_qty="0")]

    with _executor_errors(logging.CRITICAL) as records:
        _refuse(ex, cid)

    assert records[0].getMessage() == (
        f"cancel of {cid} was REJECTED by the venue (EOrder:Unknown order), and Kraken reports order V-{cid} FILLED, "
        "0 of 0.001 filled, against the 0 this engine recorded -- its intent ends ambiguous and the plan stops here"
    )
    _assert_ambiguous_and_dropped(tmp_path, client)


def _assert_ambiguous_and_dropped(tmp_path, client, *, reason="EOrder:Unknown order"):
    intent = _intent_entry(tmp_path, 0)
    assert (intent["outcome"], intent["reasons"]) == ("ambiguous", [f"cancel rejected: {reason}"])
    row = _record(tmp_path)["submitted"][0]
    assert (row["state"], row["events"][-1]["type"]) == ("accepted", "OrderCancelRejected")
    assert _intent_entry(tmp_path, 1)["reasons"] == [
        "not run -- intent 0 ended ambiguous, so the venue state this plan was authorized against is unknown"
    ]
    assert len(client.submitted) == 1


def test_a_refused_cancel_kraken_does_not_return_stays_ambiguous(tmp_path):
    ex, client, clock, venue, cid = _refused_after_a_short_fill(tmp_path)
    venue.reports = [_report("OOTHER-AAAAA-BBBBBB", OrderStatus.FILLED, filled_qty=str(_SHORT))]

    with _executor_errors(logging.CRITICAL) as records:
        _refuse(ex, cid)

    assert records[0].getMessage() == (
        f"cancel of {cid} was REJECTED by the venue (EOrder:Unknown order), and Kraken's order read does not return order "
        f"V-{cid} -- its intent ends ambiguous and the plan stops here"
    )
    _assert_ambiguous_and_dropped(tmp_path, client)


def test_a_refused_cancel_whose_read_raises_stays_ambiguous(tmp_path):
    ex, client, clock, venue, cid = _refused_after_a_short_fill(tmp_path, raises=TimeoutError())

    with _executor_errors(logging.CRITICAL) as records:
        _refuse(ex, cid)

    assert venue.calls == [_boundary(NOW) - timedelta(hours=1)]
    assert records[0].getMessage() == (
        f"cancel of {cid} was REJECTED by the venue (EOrder:Unknown order), and Kraken's orders could not be read "
        "(TimeoutError) -- its intent ends ambiguous and the plan stops here"
    )
    _assert_ambiguous_and_dropped(tmp_path, client)


def test_a_refused_cancel_with_no_acceptance_reads_nothing_and_stays_ambiguous(tmp_path):
    """The acknowledgement deadline's cancel of an order Kraken never acknowledged. `EOrder:Unknown order` is what
    Kraken says of an order it never took, and what it says of one that filled and closed before the cancel is
    unmeasured: the unflagged refusal keeps the refused arm, CRITICAL and `ambiguous`, with no txid to read."""
    venue = _VenueOrders()
    ex, client, clock = _resting_executor(
        tmp_path, intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)], venue_orders=venue
    )
    cid = client.last_order_id
    _unacknowledged_for(ex, clock, 35)
    assert [str(c) for c in client.canceled] == [cid]

    with _executor_errors(logging.CRITICAL) as records:
        _refuse(ex, cid)

    assert venue.calls == []
    assert records[0].getMessage() == (
        f"cancel of {cid} was REJECTED by the venue (EOrder:Unknown order), and no Kraken order id reached this engine for "
        "it, so its record was not read -- its intent ends ambiguous and the plan stops here"
    )
    intent = _intent_entry(tmp_path, 0)
    assert (intent["outcome"], intent["reasons"]) == ("ambiguous", ["cancel rejected: EOrder:Unknown order"])


def test_a_refused_cancel_of_a_replacement_not_yet_accepted_reads_nothing(tmp_path):
    venue = _VenueOrders()
    ex, client, clock = _resting_executor(
        tmp_path, intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)], venue_orders=venue
    )
    first = client.last_order_id
    ex.on_order_event(_accepted(first))
    ex.on_order_event(_canceled(first))
    ex.on_quote(_quote())
    second = client.last_order_id
    assert second != first
    _unacknowledged_for(ex, clock, 35)  # the replacement's acknowledgement deadline
    assert client.canceled == [second]

    _refuse(ex, second)

    assert venue.calls == []
    intent = _intent_entry(tmp_path, 0)
    assert (intent["outcome"], intent["reasons"]) == ("ambiguous", ["cancel rejected: EOrder:Unknown order"])


def test_a_refused_cancel_on_a_disarmed_engine_reads_nothing_and_stays_ambiguous(tmp_path):
    venue = _VenueOrders()
    ex, client, clock = _resting_executor(
        tmp_path, intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)], venue_orders=venue
    )
    cid = client.last_order_id
    ex.on_order_event(_accepted(cid))
    _deliver_fill(ex, client, cid, _SHORT)
    (exec_dir(tmp_path) / ARM_FILE).unlink()
    clock.now += timedelta(seconds=5)
    ex.on_quote(_quote())
    ex.on_timer(clock.now)
    assert client.canceled == [cid]
    venue.reports = [_closed_short(cid)]

    with _executor_errors(logging.CRITICAL) as records:
        _refuse(ex, cid)

    assert venue.calls == []
    assert records[0].getMessage() == (
        f"cancel of {cid} was REJECTED by the venue (EOrder:Unknown order), and the engine reads disarmed, so Kraken's "
        "record of the order was not read -- its intent ends ambiguous and the plan stops here"
    )
    _assert_ambiguous_and_dropped(tmp_path, client)


def test_a_refused_cancel_with_an_order_in_flight_reads_nothing_and_stays_ambiguous(tmp_path):
    ex, client, clock, venue, cid = _refused_after_a_short_fill(tmp_path)
    venue.reports = [_closed_short(cid)]
    client.cache._open_orders.append(_left_pending_cancel(stamped_at=clock.now))  # the library may still be asking

    with _executor_errors(logging.CRITICAL) as records:
        _refuse(ex, cid)

    assert venue.calls == []
    assert records[0].getMessage() == (
        f"cancel of {cid} was REJECTED by the venue (EOrder:Unknown order), and order O-left-by-the-last-process of this "
        "engine is in flight, so Kraken's record of the order was not read -- its intent ends ambiguous and the plan stops here"
    )
    _assert_ambiguous_and_dropped(tmp_path, client)


def test_a_refused_cancel_whose_cache_cannot_say_what_is_in_flight_reads_nothing_and_stays_ambiguous(tmp_path, monkeypatch):
    ex, client, clock, venue, cid = _refused_after_a_short_fill(tmp_path)
    venue.reports = [_closed_short(cid)]

    def _unreadable(**kwargs):
        raise RuntimeError("cache read failed")

    monkeypatch.setattr(client.cache, "orders_inflight", _unreadable)
    with _executor_errors(logging.CRITICAL) as records:
        _refuse(ex, cid)

    assert venue.calls == []
    assert records[0].getMessage() == (
        f"cancel of {cid} was REJECTED by the venue (EOrder:Unknown order), and the Cache's in-flight orders could not be "
        "read, so Kraken's record of the order was not read -- its intent ends ambiguous and the plan stops here"
    )
    _assert_ambiguous_and_dropped(tmp_path, client)


def test_a_refused_cancel_whose_settled_row_cannot_be_written_stays_ambiguous(tmp_path, monkeypatch):
    ex, client, clock, venue, cid = _refused_after_a_short_fill(tmp_path)
    venue.reports = [_closed_short(cid)]
    write = executor_module.update_submitted_row

    def _refuse_the_settle(*args, state=None, **kwargs):
        if state == "filled":
            raise EngineError("the journal is read-only")
        return write(*args, state=state, **kwargs)

    monkeypatch.setattr(executor_module, "update_submitted_row", _refuse_the_settle)
    with _executor_errors(logging.CRITICAL) as records:
        _refuse(ex, cid)

    assert [r.getMessage() for r in records][:2] == [
        f"the row of {cid} could not be written filled from Kraken's record",
        f"cancel of {cid} was REJECTED by the venue (EOrder:Unknown order), and Kraken reports order V-{cid} closed, but "
        "its row could not be written filled -- its intent ends ambiguous and the plan stops here",
    ]
    _assert_ambiguous_and_dropped(tmp_path, client)


def test_a_cancel_the_client_denied_reads_nothing(tmp_path):
    ex, client, clock, venue, cid = _refused_after_a_short_fill(tmp_path)
    venue.reports = [_closed_short(cid)]

    ex.on_order_event(_event(OrderCancelDenied, client_order_id=cid, reason="NoExecutionClient"))

    assert venue.calls == [] and _intent_entry(tmp_path, 0)["outcome"] == "ambiguous"


def test_a_settled_refusal_leaves_no_open_row_to_carry_its_leg_or_hold_the_freeze(tmp_path):
    ex, client, clock, venue, cid = _refused_after_a_short_fill(tmp_path)
    venue.reports = [_closed_short(cid)]
    assert [r["client_order_id"] for _, r in open_submitted_rows(tmp_path / "journal", clock.now)] == [cid]

    _refuse(ex, cid)

    assert open_submitted_rows(tmp_path / "journal", clock.now) == [] and ex._stranded_rows() == ""


def test_a_settled_refusal_whose_fill_the_caches_position_contradicts_trips_the_kill_switch(tmp_path, kill_trip_expected):
    ex, client, clock, venue, cid = _refused_after_a_short_fill(tmp_path)
    venue.reports = [_closed_short(cid)]
    client.cache.set_position("BTC/EUR", _SHORT / 2)

    _refuse(ex, cid)

    assert "not the 0.00099997" in _kill_file(tmp_path).read_text()
    assert _intent_entry(tmp_path, 0)["outcome"] == "filled"
    assert _intent_entry(tmp_path, 1)["outcome"] == "refused"


def test_a_refused_cancel_that_settles_past_the_windows_close_carries_the_next_intent(tmp_path):
    venue = _VenueOrders()
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=_only("BTC/EUR", "ETH/EUR")),
        holdings={},
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(hours=3, minutes=20),
        venue_orders=venue,
    )
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    ex.on_quote(_quote(bid=98250.0, ask=98250.1))
    order = client.submitted[-1][0]
    cid, qty = str(order.client_order_id), float(order.quantity)
    short = round(qty - 0.00000003, 8)
    ex.on_order_event(_accepted(cid))
    _deliver_fill(ex, client, cid, short, px=98250.0)
    _advance_with_quotes(ex, client, clock, minutes=16, bid=98250.0, ask=98250.1)
    assert client.canceled == [cid] and clock.now > _RUNG2_12Z + timedelta(hours=3, minutes=30)
    venue.reports = [_report(f"V-{cid}", OrderStatus.FILLED, filled_qty=f"{short:.8f}", quantity=f"{qty:.8f}")]

    _refuse(ex, cid)
    ex.on_timer(clock.now)

    assert _intent_entry(tmp_path, 0, when=_RUNG2_12Z)["outcome"] == "filled"
    second = _intent_entry(tmp_path, 1, when=_RUNG2_12Z)
    assert (second["outcome"], second["reasons"]) == ("carried", ["the submission window closed"])
    assert client.subscribed == ["BTC/EUR.KRAKEN"]


def test_a_refused_cancel_after_a_kill_file_settles_and_the_later_intents_are_refused_by_the_gate(tmp_path):
    ex, client, clock, venue, cid = _refused_after_a_short_fill(tmp_path)
    venue.reports = [_closed_short(cid)]
    (exec_dir(tmp_path) / KILL_FILE).touch()

    _refuse(ex, cid)
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)

    assert _intent_entry(tmp_path, 0)["outcome"] == "filled"
    second = _intent_entry(tmp_path, 1)
    assert (second["outcome"], second["reasons"]) == ("refused", ["kill_switch"])
    assert len(client.submitted) == 1


def test_a_refused_cancel_of_a_kill_files_revoke_settles_and_the_later_intents_are_refused_by_the_gate(tmp_path):
    """The cancel is the kill file's own revoke, `falling_back` off; `after_a_kill_file`'s is the box's, the file placed after it."""
    venue = _VenueOrders()
    ex, client, clock = _resting_executor(
        tmp_path, intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)], venue_orders=venue
    )
    cid = client.last_order_id
    ex.on_order_event(_accepted(cid))
    _deliver_fill(ex, client, cid, _SHORT)
    (exec_dir(tmp_path) / KILL_FILE).touch()
    clock.now += timedelta(seconds=5)
    ex.on_quote(_quote())
    ex.on_timer(clock.now)
    assert client.canceled == [cid] and not ex._active.falling_back
    venue.reports = [_closed_short(cid)]

    _refuse(ex, cid)
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)

    assert _intent_entry(tmp_path, 0)["outcome"] == "filled"
    assert _intent_entry(tmp_path, 1)["reasons"] == ["kill_switch"]
    assert len(client.submitted) == 1


def test_a_refused_cancel_of_a_rest_hold_intents_order_settles_like_an_execute_one(tmp_path):
    venue = _VenueOrders()
    ex, client, clock = _resting_executor(
        tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=1)], venue_orders=venue
    )
    order = client.submitted[0][0]
    cid, qty = str(order.client_order_id), float(order.quantity)
    short = round(qty - 0.00000003, 8)
    ex.on_order_event(_accepted(cid))
    _deliver_fill(ex, client, cid, short)
    _advance_with_quotes(ex, client, clock, minutes=3)
    assert client.canceled == [cid] and ex._active.phase == "cancelling"
    venue.reports = [_report(f"V-{cid}", OrderStatus.FILLED, filled_qty=f"{short:.8f}", quantity=f"{qty:.8f}")]

    _refuse(ex, cid)

    intent = _intent_entry(tmp_path, 0)
    assert (intent["outcome"], intent["filled_qty"]) == ("filled", pytest.approx(short))
    assert len(client.submitted) == 1


def test_a_cancel_the_venue_never_answers_ends_ambiguous_and_frees_the_engine(tmp_path):
    """Without a bound on our own bookkeeping the intent parks forever -- and the plan pointer stays
    non-None, so the executor silently ignores EVERY later plan file until a process restart: a dead
    engine that looks alive. The second half of this test is that claim, constructed."""
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))

    clock.now = NOW + timedelta(seconds=31)
    ex.on_timer(clock.now)  # quote silence revokes -- and the venue never answers the cancel
    assert client.canceled

    clock.now = NOW + timedelta(seconds=62)
    ex.on_timer(clock.now)

    assert len(client.submitted) == 1
    assert _intent_outcome(tmp_path) == "ambiguous"
    assert ex._reread_tries == executor_module._REREAD_ATTEMPTS  # the order may rest: the strand sends the pass to Kraken

    _drop_plan(tmp_path, _plan_dict(plan_id="p-2", created_at=clock.now - timedelta(minutes=1)))
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)
    assert _record(tmp_path, clock.now)["plans"][-1]["plan_id"] == "p-2"


def test_an_ioc_the_venue_never_answers_ends_ambiguous_rather_than_parking_the_plan(tmp_path):
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))
    _advance_with_quotes(ex, client, clock, minutes=16)
    ex.on_order_event(_canceled(client.last_order_id))
    assert len(client.submitted) == 2  # the IOC is out at the venue

    clock.now += timedelta(seconds=31)
    ex.on_timer(clock.now)

    assert len(client.submitted) == 2
    assert _intent_outcome(tmp_path) == "ambiguous"
    assert ex._reread_tries == 0  # an IOC never rests: only a `cancelling` strand arms the pass


def test_a_kill_file_landing_during_the_time_box_cancel_refuses_the_fallback_ioc(tmp_path):
    """The fallback IOC goes through `_submit`, which evaluates the gate first: the kill file lands
    after the time-box cancel is out and before the venue answers it, the IOC is refused with nothing
    submitted, and the next intent is refused at its start by the same gate."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)])
    ex.on_order_event(_accepted(client.last_order_id))
    _advance_with_quotes(ex, client, clock, minutes=16)
    assert client.canceled  # the time-box cancel is out and the fallback is armed
    assert len(client.submitted) == 1

    (exec_dir(tmp_path) / KILL_FILE).touch()
    ex.on_order_event(_canceled(client.last_order_id))

    assert len(client.submitted) == 1, "the fallback IOC reached the client past a tripped gate"
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "refused"
    assert "kill_switch" in intent["reasons"]
    ex.on_timer(clock.now + timedelta(seconds=10))
    assert _intent_outcome(tmp_path, 1) == "refused"  # intent 1 starts on this tick and meets the same gate
    assert "kill_switch" in _intent_entry(tmp_path, 1)["reasons"]  # the gate, not a halt or a venue-truth refusal
    assert client.subscribed == ["BTC/EUR.KRAKEN"]  # so it never subscribed


def _time_boxed_cancel_answered_by(tmp_path, event) -> dict:
    """A funded two-intent plan driven to its time-box cancel, then answered by `event(coid)`.

    Everything up to the answer is identical between the two arms below, which is the point: the
    ONLY difference the readings can be attributed to is the flag the answering event carries."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)])
    ex.on_order_event(_accepted(client.last_order_id))
    _advance_with_quotes(ex, client, clock, minutes=16)
    assert client.canceled  # the time-box cancel is out and the fallback is armed
    assert len(client.submitted) == 1

    ex.on_order_event(event(client.last_order_id))
    return {
        "submissions": len(client.submitted),
        "row_state": _record(tmp_path)["submitted"][0]["state"],
        "intent": _intent_outcome(tmp_path),
        "next_intent": _intent_outcome(tmp_path, 1),
        "flagged": _record(tmp_path)["submitted"][0]["events"][-1].get("reconciliation"),
    }


def test_a_cancel_ack_the_engine_minted_halts_where_the_venues_own_ack_falls_back(tmp_path):
    """The pair that can tell reading the `reconciliation` flag from ignoring it: the same event
    class, the same time-boxed intent waiting on the same cancel, the flag false and true, opposite
    outcomes -- an implementation that halted on EVERY cancel ack would pass the true arm and break
    maker-first outright.

    False is the venue's ack, so the bounded IOC fires at the opposite touch. True is the execution
    engine minting the ack itself: nobody at the venue confirmed it, the original may still be
    resting, and crossing there would put a second order on the book against the first."""
    venue = _time_boxed_cancel_answered_by(tmp_path / "venue", _canceled)
    minted = _time_boxed_cancel_answered_by(
        tmp_path / "minted",
        lambda coid: _event(OrderCanceled, client_order_id=coid, reconciliation=True),
    )

    assert venue == {"submissions": 2, "row_state": "canceled", "intent": "pending", "next_intent": "pending", "flagged": None}
    # No IOC, the row stays OPEN for re-attach because the order may still rest, and the ETH intent
    # never runs: the venue state that authorized it is no longer known. The row's event carries the flag.
    assert minted == {"submissions": 1, "row_state": "ambiguous", "intent": "ambiguous", "next_intent": "refused", "flagged": True}


def test_a_kraken_coded_rejection_the_engine_minted_is_ambiguous_rather_than_terminal(tmp_path):
    """`_on_rejected` reads the venue's error text to decide a rejection is a positive verdict; a
    rejection the engine minted carries no verdict at all, so the guard sits ABOVE the dispatch and a
    marker added to `_KRAKEN_ERROR_MARKERS` later cannot silently promote one. The reason string here
    would classify as terminal on the venue-sourced side, which is what makes the two arms differ on
    the same words."""
    reason = "EOrder:Insufficient funds"
    venue = _time_boxed_cancel_answered_by(tmp_path / "venue", lambda coid: _rejected(coid, reason))
    minted = _time_boxed_cancel_answered_by(
        tmp_path / "minted",
        lambda coid: _event(OrderRejected, client_order_id=coid, reason=reason, reconciliation=True),
    )

    # The venue's coded rejection is a positive verdict: the intent ends `rejected` and the ETH
    # intent stays runnable -- it is `pending` rather than submitted only because starting it is the
    # next tick's business. The minted one halts the plan instead, and ETH never runs at all.
    assert venue == {"submissions": 1, "row_state": "rejected", "intent": "rejected", "next_intent": "pending", "flagged": None}
    assert minted == {"submissions": 1, "row_state": "ambiguous", "intent": "ambiguous", "next_intent": "refused", "flagged": True}


def test_a_fill_the_engine_reconciled_still_gets_its_row_its_credit_and_its_counter(tmp_path):
    """The deliberate exception to the rule above: a reconciled fill is the venue's own report
    transcribed late, so it is money that MOVED and the ambiguous exit would drop the row, the
    quantity credit and the published fill. `reconciliation` true and false must produce the SAME
    reading, and the sizing assertion is why -- a dropped credit makes the next resubmission over-ask
    by exactly the fill."""
    readings = []
    for reconciled in (False, True):
        path = tmp_path / f"reconciled-{reconciled}"
        ex, client, clock = _resting_executor(path, bid=30.0, ask=30.05)
        ex.on_order_event(_accepted(client.last_order_id))
        _deliver_fill(ex, client, client.last_order_id, 0.4, px=30.0, reconciliation=reconciled)

        _advance_with_quotes(ex, client, clock, minutes=16, bid=30.0, ask=30.05)
        ex.on_order_event(_canceled(client.last_order_id))
        row = _record(path)["submitted"][0]
        # `submitted[-1]`, never `[1]`: an implementation that halted here would leave one
        # submission and raise IndexError, which is a crash rather than a reading -- and a reading
        # is what names WHICH property the defect moved.
        readings.append((row["filled_qty"], len(row["events"]), len(client.submitted), client.submitted[-1][0].quantity))

    assert readings[0] == (0.4, 3, 2, 0.6)  # accepted, fill, cancel -- and the IOC asks for the remainder
    assert readings[1] == readings[0]


def test_a_refused_resubmission_journals_the_fills_that_already_happened(tmp_path):
    """`update_plan_intent` SETS filled_qty rather than accumulating, so a resubmission refused at
    the gate would otherwise overwrite the intent's summary with 0.0 -- the operator's summary
    surface saying nothing was bought when 0.4 was."""
    ex, client, clock = _resting_executor(tmp_path, bid=30.0, ask=30.05)
    ex.on_order_event(_accepted(client.last_order_id))
    _deliver_fill(ex, client, client.last_order_id, 0.4, px=30.0)

    (exec_dir(tmp_path) / KILL_FILE).touch()
    ex.on_order_event(_canceled(client.last_order_id))  # the venue's own cancel
    ex.on_quote(_quote(bid=30.0, ask=30.05))  # the tick the reprice waits for

    assert len(client.submitted) == 1  # the gate refused the reprice
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "refused"
    assert intent["filled_qty"] == 0.4


def test_a_rejection_during_a_time_box_cancel_still_proceeds_to_the_fallback(tmp_path):
    """A time-box cancel declares the maker attempt over and says CROSS NOW; a revoke declares the
    book untradeable and says STOP. Conflating the two silently drops the fallback, and the fallback
    existing at all is why maker-first was acceptable, since an unfilled leg strands the probe."""
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))
    _advance_with_quotes(ex, client, clock, minutes=16)
    assert client.canceled  # the time-box cancel is out, and the venue answers with a rejection

    ex.on_order_event(_rejected(client.last_order_id, "POST_ONLY_REJECTED: would cross", due_post_only=True))

    assert len(client.submitted) == 2
    ioc, _ = client.submitted[1]
    assert ioc.time_in_force == TimeInForce.IOC and ioc.post_only is False
    assert ioc.price == 30001.0  # the ask -- the fallback, not a reprice at the bid
    assert _record(tmp_path)["submitted"][0]["state"] == "rejected"


def test_a_rejection_arriving_during_a_revoke_terminates_rather_than_repricing(tmp_path):
    """The revoke declared this book untradeable; a post-only rejection is the reprice trigger, so
    repricing here would put a brand-new order on exactly that book. Paired with the time-box test
    above: the branch is only proven with both directions constructed."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)])
    ex.on_order_event(_accepted(client.last_order_id))
    (exec_dir(tmp_path) / KILL_FILE).touch()
    clock.now = NOW + timedelta(seconds=5)
    ex.on_quote(_quote())
    ex.on_timer(clock.now)
    assert client.canceled

    ex.on_order_event(_rejected(client.last_order_id, "POST_ONLY_REJECTED: would cross", due_post_only=True))

    assert len(client.submitted) == 1
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "revoked"
    assert "kill_switch" in intent["reasons"]
    assert _intent_outcome(tmp_path, 1) == "refused"


def test_a_disposal_under_the_cap_alone_is_refused_once_the_plans_declared_notional_is_added(tmp_path):
    """Cumulation, not the single-intent breach: 60.00 EUR declared plus 0.0015 ETH at the 30001 ask
    (45.00 EUR) is 105.00 against the 100 EUR cap, and neither half breaches it alone."""
    client = StubClient()
    ex = _executor(tmp_path, client=client)
    _drop_plan(
        tmp_path,
        _plan_dict(
            intents=[
                _intent(notional_eur=60.0),
                _intent(symbol="ETH/EUR", side="sell", action="close", notional_eur=None, qty=0.0015),
            ]
        ),
    )

    ex.on_timer(NOW)
    ex.on_quote(_quote())
    ex.on_order_event(_accepted(client.last_order_id))
    _deliver_fill(ex, client, client.last_order_id, client.submitted[0][0].quantity)
    assert _intent_outcome(tmp_path, 0) == "filled"

    ex.on_timer(NOW + timedelta(seconds=5))
    ex.on_quote(_quote(instrument_id="ETH/EUR.KRAKEN"))

    assert len(client.submitted) == 1
    intent = _intent_entry(tmp_path, 1)
    assert intent["outcome"] == "refused"
    assert any("exceeds the cap" in r for r in intent["reasons"])


def test_a_second_disposal_cumulates_against_the_first_ones_resolved_notional(tmp_path):
    """Two disposals the plan wall had to count as 0.00 EUR each: 0.002 at the fixture ask is 60.00
    EUR apiece, 120.00 together. The first is under the cap and submits; the second may not."""
    client = StubClient()
    ex = _executor(tmp_path, client=client)
    disposal = dict(side="sell", action="close", notional_eur=None, qty=0.002)
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(**disposal), _intent(symbol="ETH/EUR", **disposal)]))

    ex.on_timer(NOW)
    ex.on_quote(_quote())
    assert len(client.submitted) == 1  # 60.00 EUR alone clears the cap
    ex.on_order_event(_accepted(client.last_order_id))
    _deliver_fill(ex, client, client.last_order_id, 0.002, side="sell")

    ex.on_timer(NOW + timedelta(seconds=5))
    ex.on_quote(_quote(instrument_id="ETH/EUR.KRAKEN"))

    assert len(client.submitted) == 1
    intent = _intent_entry(tmp_path, 1)
    assert intent["outcome"] == "refused"
    assert any("exceeds the cap" in r for r in intent["reasons"])


@pytest.mark.parametrize("kind", [OrderCancelRejected, OrderModifyRejected])
def test_a_refusal_the_engine_minted_strands_the_intent_and_reads_no_kraken_record(tmp_path, kind):
    """Under `RETAIN_UNRESOLVED` a cancel or modify that times out is answered by the engine's own flagged rejection
    of the command, which the refused-cancel arm never reads.
    `test_a_cancel_rejection_parks_the_intent_ambiguous_and_halts_the_plan` is the unflagged arm."""
    venue = _VenueOrders()
    ex, client, clock = _resting_executor(
        tmp_path, intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)], venue_orders=venue
    )
    ex.on_order_event(_accepted(client.last_order_id))
    (exec_dir(tmp_path) / KILL_FILE).touch()
    clock.now = NOW + timedelta(seconds=5)
    ex.on_quote(_quote())
    ex.on_timer(clock.now)
    assert client.canceled

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_order_event(_event(kind, client_order_id=client.last_order_id, reason="EOrder:Unknown order", reconciliation=True))

    row = _record(tmp_path)["submitted"][0]
    assert (row["state"], row["events"][-1]["type"], row["events"][-1]["reconciliation"]) == ("ambiguous", kind.__name__, True)
    assert _intent_entry(tmp_path, 0)["reasons"] == [f"{kind.__name__} was reconciled, not received -- the venue never answered"]
    assert venue.calls == []
    assert not [r for r in records if "REJECTED by the venue" in r.getMessage()]


# --- an order the venue never acknowledged ---------------------------------------------------------


def _unacknowledged_for(ex, clock, seconds):
    """Ticks every 5 s with a live quote on each, so nothing but the order's own age can revoke it."""
    for _ in range(seconds // 5):
        clock.now += timedelta(seconds=5)
        ex.on_quote(_quote())
        ex.on_timer(clock.now)


def test_an_order_with_no_acknowledgement_past_the_ack_wait_is_cancelled_by_its_client_id_and_ends_revoked(tmp_path):
    """Under `RETAIN_UNRESOLVED` a submission nobody answers stays SUBMITTED and in flight for good and no event
    reaches a strategy, so the executor's own clock is the bound: past `_ACK_WAIT` the order is cancelled by its
    client order id at WARNING, and Kraken's acknowledgement of the cancel ends the intent `revoked` and the plan with it,
    the next intent not run for the revoke."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)])
    cid = client.last_order_id
    _unacknowledged_for(ex, clock, 30)
    assert client.canceled == [] and ex._active.phase == "resting"  # 30 s is the bound itself: not past it

    with _executor_errors(level=logging.WARNING) as records:
        _unacknowledged_for(ex, clock, 5)

    assert [str(c) for c in client.canceled] == [cid] and ex._active.phase == "cancelling"
    assert [(r.levelno, r.getMessage()) for r in records] == [
        (
            logging.WARNING,
            f"order {cid} has no venue acknowledgement 35s after its submission -- cancelling it by its client order id",
        )
    ]
    ex.on_order_event(_accepted(cid))
    ex.on_order_event(_canceled(cid))
    entry = _intent_entry(tmp_path, 0)
    assert (entry["outcome"], entry["reasons"]) == ("revoked", ["no_venue_acknowledgement"])
    assert _record(tmp_path)["submitted"][0]["state"] == "canceled" and len(client.submitted) == 1
    following = _intent_entry(tmp_path, 1)
    assert (following["outcome"], following["reasons"]) == ("refused", ["not run -- intent 0 was revoked mid-flight"])


def test_a_rest_cancel_order_with_no_acknowledgement_past_the_ack_wait_ends_revoked_not_rest_cancel_ok(tmp_path):
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-cancel")])
    cid = client.last_order_id
    _unacknowledged_for(ex, clock, 35)
    ex.on_order_event(_canceled(cid))

    entry = _intent_entry(tmp_path, 0)
    assert (entry["outcome"], entry["reasons"]) == ("revoked", ["no_venue_acknowledgement"])
    assert _record(tmp_path)["submitted"][0]["state"] == "canceled"
    assert [str(c) for c in client.canceled] == [cid]


def test_a_rest_cancel_order_accepted_after_its_ack_wait_cancel_is_cancelled_again_and_still_ends_revoked(tmp_path):
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-cancel")])
    cid = client.last_order_id
    _unacknowledged_for(ex, clock, 35)
    ex.on_order_event(_accepted(cid))
    ex.on_order_event(_canceled(cid))

    entry = _intent_entry(tmp_path, 0)
    assert (entry["outcome"], entry["reasons"]) == ("revoked", ["no_venue_acknowledgement"])
    assert _record(tmp_path)["submitted"][0]["state"] == "canceled"
    assert [str(c) for c in client.canceled] == [cid, cid]


def test_a_rest_cancel_order_the_kill_file_pulled_before_its_acceptance_ends_revoked_not_rest_cancel_ok(tmp_path):
    ex, client, clock = _resting_executor(
        tmp_path, intents=[_intent(mode="rest-cancel"), _intent(symbol="ETH/EUR", notional_eur=20.0)]
    )
    cid = client.last_order_id
    (exec_dir(tmp_path) / KILL_FILE).touch()
    _unacknowledged_for(ex, clock, 5)
    assert [str(c) for c in client.canceled] == [cid]
    ex.on_order_event(_canceled(cid))

    entry = _intent_entry(tmp_path, 0)
    assert (entry["outcome"], entry["reasons"]) == ("revoked", ["kill_switch"])
    assert _record(tmp_path)["submitted"][0]["state"] == "canceled" and len(client.submitted) == 1
    following = _intent_entry(tmp_path, 1)
    assert (following["outcome"], following["reasons"]) == ("refused", ["not run -- intent 0 was revoked mid-flight"])


def test_a_rest_cancel_order_quote_silence_pulled_before_its_acceptance_ends_revoked_not_rest_cancel_ok(tmp_path):
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-cancel")])
    _unacknowledged_for(ex, clock, 10)
    clock.now += timedelta(seconds=10)
    # Replaced 20 s in off the tick of 10 s in, so the feed falls silent ahead of the replacement's own `_ACK_WAIT`.
    ex.on_order_event(_rejected(client.last_order_id, "POST_ONLY_REJECTED: would cross", due_post_only=True))
    cid = client.last_order_id
    assert len(client.submitted) == 2
    for _ in range(5):
        clock.now += timedelta(seconds=5)
        ex.on_timer(clock.now)
    assert [str(c) for c in client.canceled] == [cid]
    ex.on_order_event(_canceled(cid))

    entry = _intent_entry(tmp_path, 0)
    assert (entry["outcome"], entry["reasons"]) == ("revoked", ["quote_silence"])
    assert _record(tmp_path)["submitted"][1]["state"] == "canceled"


def test_a_rest_cancel_order_the_watchdogs_freeze_pulled_before_its_acceptance_ends_revoked_not_rest_cancel_ok(tmp_path):
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-cancel")])
    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-data-streams"))
    _unacknowledged_for(ex, clock, 20)
    # Replaced 20 s into the cut, so the freeze falls due ahead of the replacement's own `_ACK_WAIT`.
    ex.on_order_event(_rejected(client.last_order_id, "POST_ONLY_REJECTED: would cross", due_post_only=True))
    cid = client.last_order_id
    assert len(client.submitted) == 2
    _unacknowledged_for(ex, clock, 15)
    assert ex._frozen and [str(c) for c in client.canceled] == [cid]
    ex.on_order_event(_canceled(cid))

    entry = _intent_entry(tmp_path, 0)
    assert (entry["outcome"], entry["reasons"]) == ("revoked", ["socket_down"])
    assert _record(tmp_path)["submitted"][1]["state"] == "canceled"


def test_the_cancel_of_an_unacknowledged_order_nobody_answers_is_stranded_by_the_deadline_which_arms_the_pass(tmp_path):
    ex, client, clock = _resting_executor(tmp_path)
    _unacknowledged_for(ex, clock, 35)
    assert ex._reread_tries == 0

    with _executor_errors() as records:
        _unacknowledged_for(ex, clock, 35)

    assert _intent_outcome(tmp_path) == "ambiguous" and len(client.canceled) == 1
    assert [r.getMessage() for r in records if r.levelno == logging.CRITICAL][0].endswith(
        "no venue answer within 30s of the cancelling -- the plan stops here"
    )
    assert ex._reread_tries == executor_module._REREAD_ATTEMPTS


@pytest.mark.parametrize("answer", ["acceptance", "fill"])
def test_an_order_the_venue_acknowledged_or_filled_is_not_revoked_by_its_age(tmp_path, answer):
    """The negatives: an acceptance, or a fill landing ahead of one, is the venue's word that it holds the order."""
    ex, client, clock = _resting_executor(tmp_path)
    cid = client.last_order_id
    if answer == "acceptance":
        ex.on_order_event(_accepted(cid))
    else:
        _deliver_fill(ex, client, cid, 0.0001)

    _unacknowledged_for(ex, clock, 60)

    assert client.canceled == [] and ex._active.phase == "resting"


def test_a_replacement_order_is_aged_from_its_own_submission(tmp_path):
    """A post-only rejection's reprice replaces the order 25 s in, and the replacement's 30 s start there."""
    ex, client, clock = _resting_executor(tmp_path)
    _unacknowledged_for(ex, clock, 25)
    ex.on_order_event(_rejected(client.last_order_id, "POST_ONLY_REJECTED: would cross", due_post_only=True))
    ex.on_quote(_quote())
    assert len(client.submitted) == 2

    _unacknowledged_for(ex, clock, 30)
    assert client.canceled == []
    _unacknowledged_for(ex, clock, 5)
    assert [str(c) for c in client.canceled] == [client.last_order_id]


# --- an order the library has stopped asking about --------------------------------------------------


def _left_in_flight_since(when):
    """A real order the Cache reads in flight since `when`: PENDING_CANCEL, its last event stamped then."""
    order = _resting_limit_order("O-left-by-the-last-process", venue_order_id="OLEFT-AAAAA-BBBBBB")
    stamp = _unix_nanos(when)
    order.apply(_event(OrderPendingCancel, client_order_id="O-left-by-the-last-process", ts_event=stamp, ts_init=stamp))
    assert order.is_inflight and order.ts_last == stamp
    return order


@pytest.mark.parametrize("age, read", [(timedelta(seconds=59), False), (timedelta(seconds=60), True)])
def test_a_refused_cancel_reads_krakens_record_past_an_order_the_library_has_stopped_asking_about(tmp_path, age, read):
    """The in-flight gate exists so the bare client's signed read does not race the library's query; past the
    library's whole ladder it sends none, so an order in flight for 60 s holds nothing off and is named once.
    One second younger, it holds the read, and the refused cancel's line names it."""
    ex, client, clock, venue, cid = _refused_after_a_short_fill(tmp_path)
    venue.reports = [_closed_short(cid)]
    clock.now += timedelta(microseconds=250_000)
    client.cache._open_orders.append(_left_in_flight_since(clock.now - age))

    with _executor_errors(logging.WARNING) as records:
        _refuse(ex, cid)

    assert (venue.calls != []) is read
    held = "order O-left-by-the-last-process of this engine is in flight, so Kraken's record of the order was not read"
    refused = [r.getMessage() for r in records if r.levelno == logging.CRITICAL and "REJECTED by the venue" in r.getMessage()]
    assert [held in line for line in refused] == ([] if read else [True])
    assert [r.getMessage() for r in records if "nothing waits on it" in r.getMessage()] == (
        [
            f"order O-left-by-the-last-process has read PENDING_CANCEL and in flight since {(clock.now - age).isoformat()} "
            "with no answer -- nothing waits on it"
        ]
        if read
        else []
    )
