"""`ProbeExecutor`'s maker-first ladder.

Its tests reach `cli/config.py`, `cli/engine/execledger.py`, `cli/engine/instruments.py`, `cli/engine/journal.py`,
`cli/engine/tracking.py` and `cli/engine/venue.py` through `tests/engine_executor_builders.py` and the doubles of
`tests/test_engine_executor.py`; each is named here so `infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import logging
from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest
from nautilus_trader.model import OrderSide, Price, TimeInForce
from test_engine_executor import NOW, RecordingMetrics, StubCache, StubClient, _held

from cli.engine.execgate import KILL_FILE, exec_dir
from cli.engine.executor import _TIME_BOX, set_executor_hooks
from cli.engine.probeplan import MODES
from tests.engine_executor_builders import (
    _accepted,
    _advance_ticks,
    _advance_with_quotes,
    _book_deltas,
    _canceled,
    _deliver_fill,
    _drop_plan,
    _executor,
    _executor_errors,
    _intent,
    _intent_entry,
    _intent_outcome,
    _plan_dict,
    _plan_entry,
    _quote,
    _record,
    _rejected,
    _resting_executor,
)

# --- the maker-first ladder -----------------------------------------------------------------------


def test_a_venue_cancel_off_the_priced_tick_waits_for_the_next_quote_before_repricing(tmp_path):
    """The stored quote priced the order the venue just cancelled as crossing, so repricing off it
    is the same order again. The resubmission waits for a newer tick and prices off that; both
    rows record the tick that priced them."""
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))

    ex.on_order_event(_canceled(client.last_order_id))  # unrequested: the venue's post-only cancel

    assert len(client.submitted) == 1, "a second order means it repriced off the tick that priced the first"
    assert ex._active.phase == "awaiting_reprice"
    assert _record(tmp_path)["submitted"][0]["state"] == "venue_canceled"

    ex.on_quote(_quote(bid=29990.0, ask=29991.0))

    assert len(client.submitted) == 2
    second, _ = client.submitted[1]
    assert (second.price, second.time_in_force, second.post_only) == (29990.0, TimeInForce.GTC, True)
    assert ex._active.phase == "resting"
    rows = _record(tmp_path)["submitted"]
    assert [(r["order"]["bid"], r["order"]["ask"], r["order"]["quote_seq"]) for r in rows] == [
        (30000.0, 30001.0, 1),
        (29990.0, 29991.0, 2),
    ]


def test_a_tick_that_landed_before_the_cancel_reprices_on_the_cancel_itself(tmp_path):
    """The other arm of the comparison: a tick newer than the priced one has already arrived, so
    nothing is waited for. A rule that always waited would pass the case above and lose a tick."""
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))
    ex.on_quote(_quote(bid=29990.0, ask=29991.0))

    ex.on_order_event(_canceled(client.last_order_id))

    assert len(client.submitted) == 2
    assert client.submitted[1][0].price == 29990.0
    assert ex._active.phase == "resting"


def test_alternating_crossings_place_one_order_per_tick_and_the_sixth_crossing_crosses_through_the_ioc(tmp_path):
    """Both crossing surfaces alternated, each answered by one new tick: one order per tick, five
    reprices, six post-only orders. The sixth crossing spends the maker budget and, in `execute`
    mode, crosses through the bounded IOC at the opposite touch instead of ending `unfilled`; three
    returned remainders end it `unfilled` with the fallback's own reason, nine orders in all."""
    ex, client, clock = _resting_executor(tmp_path)
    for i in range(5):
        if i % 2 == 0:
            ex.on_order_event(_rejected(client.last_order_id, "POST_ONLY_REJECTED: would cross", due_post_only=True))
        else:
            ex.on_order_event(_canceled(client.last_order_id))
        assert len(client.submitted) == i + 1, "the reprice fired before its tick"
        ex.on_quote(_quote(bid=30000.0 - i, ask=30001.0 - i))
        assert len(client.submitted) == i + 2
    assert all(order.post_only is True for order, _ in client.submitted)

    ex.on_order_event(_rejected(client.last_order_id, "POST_ONLY_REJECTED: would cross", due_post_only=True))

    assert len(client.submitted) == 7
    ioc, _ = client.submitted[6]
    assert (ioc.price, ioc.time_in_force, ioc.post_only) == (29997.0, TimeInForce.IOC, False)  # the last tick's ask
    assert ex._active.phase == "ioc"

    for _ in range(3):
        ex.on_order_event(_canceled(client.last_order_id))
    assert len(client.submitted) == 9
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "unfilled" and intent["reasons"] == ["the bounded fallback did not fill"]


def test_a_rest_hold_ladder_spent_by_rejections_ends_unfilled_and_never_crosses(tmp_path):
    """The rest modes end `unfilled` on the budget, with no IOC, since a mode built never to fill may
    not take."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)])
    for i in range(5):
        ex.on_order_event(_rejected(client.last_order_id, "POST_ONLY_REJECTED: would cross", due_post_only=True))
        ex.on_quote(_quote(bid=30000.0 - i, ask=30001.0 - i))
    assert len(client.submitted) == 6

    ex.on_order_event(_rejected(client.last_order_id, "POST_ONLY_REJECTED: would cross", due_post_only=True))

    assert len(client.submitted) == 6
    assert all(order.post_only is True for order, _ in client.submitted)
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "unfilled" and intent["reasons"] == ["reprice budget exhausted"]


def test_a_kill_file_landing_while_a_reprice_waits_revokes_on_the_tick_with_no_cancel(tmp_path):
    """No order rests while the reprice waits, so the revoke has nothing to cancel and ends the
    intent on the tick itself; the plan halts as every revoke halts it."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)])
    ex.on_order_event(_accepted(client.last_order_id))
    ex.on_order_event(_canceled(client.last_order_id))
    assert ex._active.phase == "awaiting_reprice"

    (exec_dir(tmp_path) / KILL_FILE).touch()
    clock.now = NOW + timedelta(seconds=5)
    ex.on_timer(clock.now)

    assert client.canceled == [] and len(client.submitted) == 1
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "revoked" and "kill_switch" in intent["reasons"]
    assert _intent_outcome(tmp_path, 1) == "refused"


def test_quote_silence_while_a_reprice_waits_revokes_on_the_tick_with_no_cancel(tmp_path):
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))
    ex.on_order_event(_canceled(client.last_order_id))
    assert ex._active.phase == "awaiting_reprice"

    clock.now = NOW + timedelta(seconds=31)
    ex.on_timer(clock.now)

    assert client.canceled == [] and len(client.submitted) == 1
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "revoked" and intent["reasons"] == ["quote_silence"]


def test_the_time_box_elapsing_while_a_reprice_waits_fires_the_ioc_with_no_cancel(tmp_path):
    """The box declares the maker attempt over; with nothing resting there is nothing to cancel,
    so the IOC fires on the tick, at the opposite touch of the stored quote. The box is reached
    inside the quote-silence bound because the last tick landed ten seconds before the box."""
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))
    _advance_with_quotes(ex, client, clock, minutes=14.75)
    assert clock.now == NOW + timedelta(minutes=14, seconds=50)
    ex.on_order_event(_canceled(client.last_order_id))  # ticks have arrived since the first order: repriced at once
    assert len(client.submitted) == 2
    ex.on_order_event(_accepted(client.last_order_id))
    ex.on_order_event(_canceled(client.last_order_id))  # none since the second: the reprice waits
    assert ex._active.phase == "awaiting_reprice"

    clock.now = NOW + timedelta(minutes=15, seconds=5)
    ex.on_timer(clock.now)

    assert client.canceled == []
    assert len(client.submitted) == 3
    ioc, _ = client.submitted[2]
    assert (ioc.price, ioc.time_in_force, ioc.post_only) == (30001.0, TimeInForce.IOC, False)


def test_the_hold_elapsing_while_a_rest_hold_reprice_waits_ends_it_expired_with_no_cancel(tmp_path):
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=10)])
    ex.on_order_event(_accepted(client.last_order_id))
    _advance_with_quotes(ex, client, clock, minutes=9.75)
    ex.on_order_event(_rejected(client.last_order_id, "POST_ONLY_REJECTED: would cross", due_post_only=True))
    assert len(client.submitted) == 2
    ex.on_order_event(_rejected(client.last_order_id, "POST_ONLY_REJECTED: would cross", due_post_only=True))
    assert ex._active.phase == "awaiting_reprice"

    clock.now = NOW + timedelta(minutes=10, seconds=5)
    ex.on_timer(clock.now)

    assert client.canceled == [] and len(client.submitted) == 2
    assert _intent_outcome(tmp_path) == "rest_hold_expired"


def test_a_sell_closes_six_accept_then_cancel_crossings_end_in_an_ioc_at_the_bid(tmp_path):
    """A sell, accepted and then cancelled by the venue as crossing six times: the first five
    crossings are each answered by one tick, so each replacement is priced off a newer ask, and the
    sixth fires the IOC, bounded by the last tick's bid, the opposite touch on this side. A margin
    close, so the IOC also carries the closer's reduce-only flag."""
    client = StubClient(StubCache(positions=_held(**{"BTC/EUR": 0.001})))
    ex, client, clock = _resting_executor(
        tmp_path, client=client, intents=[_intent(side="sell", action="close", notional_eur=90.0, leverage=2)]
    )
    for i in range(5):
        ex.on_order_event(_accepted(client.last_order_id))
        ex.on_order_event(_canceled(client.last_order_id))
        assert len(client.submitted) == i + 1, "the reprice fired before its tick"
        ex.on_quote(_quote(bid=30000.0 + i, ask=30001.0 + i))
    assert [order.price for order, _ in client.submitted] == [30001.0, 30001.0, 30002.0, 30003.0, 30004.0, 30005.0]

    ex.on_order_event(_accepted(client.last_order_id))
    ex.on_order_event(_canceled(client.last_order_id))

    assert len(client.submitted) == 7
    ioc, _ = client.submitted[6]
    assert (ioc.price, ioc.time_in_force, ioc.post_only, ioc.reduce_only) == (30004.0, TimeInForce.IOC, False, True)


def test_a_fill_racing_the_venue_cancel_lands_detached_while_the_reprice_waits(tmp_path):
    """`ownTrades` and `openOrders` have no cross-stream ordering, so a fill on the cancelled order can
    land inside the wait. That order is no longer in flight: the fill takes the detached path, which
    appends without a state claim and credits the intent, so the row keeps `venue_canceled` and the
    replacement is sized to the remainder."""
    ex, client, clock = _resting_executor(tmp_path, bid=30.0, ask=30.05)
    ex.on_order_event(_accepted("O-1"))
    _deliver_fill(ex, client, "O-1", 0.4, px=30.0)
    ex.on_order_event(_canceled("O-1"))
    assert ex._active.phase == "awaiting_reprice"

    _deliver_fill(ex, client, "O-1", 0.1, px=30.0)

    row = _record(tmp_path)["submitted"][0]
    assert (row["state"], row["filled_qty"]) == ("venue_canceled", 0.5)
    ex.on_quote(_quote(bid=30.0, ask=30.05))
    assert client.submitted[1][0].quantity == 0.5


def test_a_replacement_asks_for_every_unit_left_and_its_whole_fill_ends_the_intent(tmp_path):
    """0.6 - 0.26808038 is a hair under 0.33191962 in floats. An order one unit short of the rest leaves an intent
    that nothing more will fill waiting for its time-box, the plan's later intents behind it."""
    ex, client, clock = _resting_executor(tmp_path, bid=30.0, ask=30.05, intents=[_intent(notional_eur=18.0)])
    assert client.submitted[0][0].quantity.as_decimal() == Decimal("0.6")
    ex.on_order_event(_accepted("O-1"))
    _deliver_fill(ex, client, "O-1", 0.26808038, px=30.0, trade_id="T-1")
    ex.on_order_event(_canceled("O-1"))
    ex.on_quote(_quote(bid=30.0, ask=30.05))

    replacement = client.submitted[1][0]
    ex.on_order_event(_accepted("O-2"))
    _deliver_fill(ex, client, "O-2", float(replacement.quantity), px=30.0, trade_id="T-2")

    assert _intent_outcome(tmp_path) == "filled"
    assert replacement.quantity.as_decimal() == Decimal("0.33191962")


def test_a_replayed_cancel_ack_while_the_reprice_waits_counts_no_crossing(tmp_path):
    """A second `OrderCanceled` for the order the venue already ended is evidence on its row, not a
    crossing: it takes the detached path, and the maker budget is not spent on a replay."""
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted("O-1"))
    ex.on_order_event(_canceled("O-1"))
    assert (ex._active.phase, ex._active.reprices) == ("awaiting_reprice", 1)

    ex.on_order_event(_canceled("O-1"))

    assert (ex._active.phase, ex._active.reprices, len(client.submitted)) == ("awaiting_reprice", 1, 1)
    assert [e["type"] for e in _record(tmp_path)["submitted"][0]["events"]] == ["OrderAccepted", "OrderCanceled", "OrderCanceled"]


def test_a_late_fill_completing_the_intent_while_the_reprice_waits_ends_it_filled_on_the_tick(tmp_path):
    """The cancelled order's late fills reach the target inside the wait, so the tick has nothing left
    to order: the intent ends `filled` with the whole quantity, where sizing would refuse the zero
    remainder as below the minimum and end it `partial` carrying that quantity."""
    ex, client, clock = _resting_executor(tmp_path, bid=30.0, ask=30.05)
    ex.on_order_event(_accepted("O-1"))
    _deliver_fill(ex, client, "O-1", 0.4, px=30.0)
    ex.on_order_event(_canceled("O-1"))
    _deliver_fill(ex, client, "O-1", 0.6, px=30.0)

    ex.on_quote(_quote(bid=30.0, ask=30.05))

    assert len(client.submitted) == 1
    intent = _intent_entry(tmp_path, 0)
    assert (intent["outcome"], intent["filled_qty"]) == ("filled", 1.0)


def test_a_late_fill_completing_the_intent_while_the_reprice_waits_ends_it_filled_on_the_timer_too(tmp_path):
    """The completing fill can be the last thing the feed delivers for a while: the timer ends the
    intent `filled` on its next tick, where the wait's revoke arms would otherwise end it `revoked`
    on silence or the kill file, its whole quantity in `filled_qty`, and halt the plan."""
    ex, client, clock = _resting_executor(tmp_path, bid=30.0, ask=30.05)
    ex.on_order_event(_accepted("O-1"))
    _deliver_fill(ex, client, "O-1", 0.4, px=30.0)
    ex.on_order_event(_canceled("O-1"))
    assert ex._active.phase == "awaiting_reprice"
    _deliver_fill(ex, client, "O-1", 0.6, px=30.0)

    clock.now = NOW + timedelta(seconds=31)  # past the silence bound, and no tick since the fill
    ex.on_timer(clock.now)

    assert client.canceled == [] and len(client.submitted) == 1
    intent = _intent_entry(tmp_path, 0)
    assert (intent["outcome"], intent["filled_qty"]) == ("filled", 1.0)


def test_a_half_book_tick_while_a_reprice_waits_prices_nothing(tmp_path):
    """A tick carrying one side is not stored, so it is not the newer tick the reprice waits for:
    priced off the stale touch, the resubmission would be the crossing order again."""
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))
    ex.on_order_event(_canceled(client.last_order_id))
    assert ex._active.phase == "awaiting_reprice"

    ex.on_quote(SimpleNamespace(instrument_id="BTC/EUR.KRAKEN", bid_price=Price(29990.0, 1), ask_price=None))

    assert len(client.submitted) == 1 and ex._active.phase == "awaiting_reprice"
    ex.on_quote(_quote(bid=29990.0, ask=29991.0))
    assert len(client.submitted) == 2 and client.submitted[1][0].price == 29990.0


def test_a_half_book_tick_while_the_order_rests_is_not_the_newer_tick_a_reprice_waits_for(tmp_path):
    """A one-sided tick landing while the order rests advances no count, so the crossing after it
    still waits: counted, it would reprice at once off the touch it crossed on."""
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))
    ex.on_quote(SimpleNamespace(instrument_id="BTC/EUR.KRAKEN", bid_price=Price(29990.0, 1), ask_price=None))

    ex.on_order_event(_canceled(client.last_order_id))

    assert len(client.submitted) == 1 and ex._active.phase == "awaiting_reprice"


def test_quote_silence_outranks_the_time_box_while_a_reprice_waits(tmp_path):
    """The checks are `resting`'s, in `resting`'s order: a feed dead for longer than the silence bound
    ends the intent `revoked` before the box can fire an IOC off that stale quote."""
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))
    _advance_with_quotes(ex, client, clock, minutes=14.75)
    ex.on_order_event(_canceled(client.last_order_id))  # ticks have arrived since the first order: repriced at once
    ex.on_order_event(_accepted(client.last_order_id))
    ex.on_order_event(_canceled(client.last_order_id))
    assert ex._active.phase == "awaiting_reprice"

    clock.now = NOW + timedelta(minutes=15, seconds=25)  # 35 s after the last tick, and past the box
    ex.on_timer(clock.now)

    assert client.canceled == [] and len(client.submitted) == 2
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "revoked" and intent["reasons"] == ["quote_silence"]


def test_a_rest_cancel_ladder_spent_by_rejections_ends_unfilled_and_never_crosses(tmp_path):
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-cancel")])
    for i in range(5):
        ex.on_order_event(_rejected(client.last_order_id, "POST_ONLY_REJECTED: would cross", due_post_only=True))
        ex.on_quote(_quote(bid=30000.0 - i, ask=30001.0 - i))
    assert len(client.submitted) == 6

    ex.on_order_event(_rejected(client.last_order_id, "POST_ONLY_REJECTED: would cross", due_post_only=True))

    assert len(client.submitted) == 6 and client.canceled == []
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "unfilled" and intent["reasons"] == ["reprice budget exhausted"]


def test_the_time_box_elapsing_while_a_rest_cancel_reprice_waits_ends_it_partial_with_no_cancel(tmp_path):
    """A mode built never to fill takes no IOC when its box elapses inside the wait; a fill that
    landed ahead of the acceptance makes the end `partial`, since the name alone says nothing filled.
    The unfilled twin is not a case: a `rest-cancel` order is cancelled at its acceptance, and one with
    neither an acceptance nor a fill is revoked `_ACK_WAIT` after its submission, so none rests to the box."""
    ex, client, clock = _resting_executor(tmp_path, bid=30.0, ask=30.05, intents=[_intent(mode="rest-cancel")])
    _deliver_fill(ex, client, "O-1", 0.2, px=30.0)  # ahead of the acceptance: the streams' own ordering
    _advance_with_quotes(ex, client, clock, minutes=14.75, bid=30.0, ask=30.05)
    ex.on_order_event(_canceled("O-1"))  # the venue's own cancel; ticks have arrived since: repriced at once
    assert len(client.submitted) == 2
    ex.on_order_event(_canceled(client.last_order_id))  # none since the second: the reprice waits
    assert ex._active.phase == "awaiting_reprice"

    clock.now = NOW + timedelta(minutes=15, seconds=5)
    ex.on_timer(clock.now)

    assert client.canceled == [] and len(client.submitted) == 2
    intent = _intent_entry(tmp_path, 0)
    assert (intent["outcome"], intent["filled_qty"]) == ("partial", 0.2)


def test_a_raise_inside_a_waiting_reprice_journals_the_fills_that_already_happened(tmp_path):
    """A raise inside the resubmission refuses the intent on the tick, and the refusal carries
    `filled`, so a real partial is not erased from the summary."""
    ex, client, clock = _resting_executor(tmp_path, bid=30.0, ask=30.05)
    ex.on_order_event(_accepted("O-1"))
    _deliver_fill(ex, client, "O-1", 0.4, px=30.0)
    ex.on_order_event(_canceled("O-1"))
    assert ex._active.phase == "awaiting_reprice"
    client.cache._raises = True  # the Cache's instrument read raises on the tick

    ex.on_quote(_quote(bid=30.0, ask=30.05))

    assert len(client.submitted) == 1
    intent = _intent_entry(tmp_path, 0)
    assert (intent["outcome"], intent["reasons"], intent["filled_qty"]) == ("refused", ["quote handling failed"], 0.4)


def test_a_raise_inside_a_waiting_reprices_time_box_ioc_refuses_the_intent_with_its_fills(tmp_path):
    ex, client, clock = _resting_executor(tmp_path, bid=30.0, ask=30.05)
    ex.on_order_event(_accepted("O-1"))
    _deliver_fill(ex, client, "O-1", 0.4, px=30.0)
    _advance_with_quotes(ex, client, clock, minutes=14.75, bid=30.0, ask=30.05)
    ex.on_order_event(_canceled("O-1"))  # ticks have arrived since the first order: repriced at once
    ex.on_order_event(_accepted(client.last_order_id))
    ex.on_order_event(_canceled(client.last_order_id))  # none since the second: the reprice waits
    assert ex._active.phase == "awaiting_reprice"
    client.cache._raises = True  # the Cache's instrument read raises inside the IOC's placement

    clock.now = NOW + timedelta(minutes=15, seconds=5)
    ex.on_timer(clock.now)

    assert len(client.submitted) == 2
    intent = _intent_entry(tmp_path, 0)
    assert (intent["outcome"], intent["reasons"], intent["filled_qty"]) == ("refused", ["time-box handling failed"], 0.4)


_CROSSING = "POST_ONLY_REJECTED: would cross"


def _crossed_with_a_newer_tick(ex, client, clock):
    ex.on_quote(_quote(bid=30.0, ask=30.05))
    return _canceled(client.last_order_id)


def _crossed_for_the_sixth_time(ex, client, clock):
    ex.on_order_event(_canceled(client.last_order_id))
    for _ in range(4):
        ex.on_quote(_quote(bid=30.0, ask=30.05))
        ex.on_order_event(_rejected(client.last_order_id, _CROSSING, due_post_only=True))
    ex.on_quote(_quote(bid=30.0, ask=30.05))
    assert len(client.submitted) == 6
    return _rejected(client.last_order_id, _CROSSING, due_post_only=True)


def _ioc_remainder_returned(ex, client, clock):
    ex.on_order_event(_crossed_for_the_sixth_time(ex, client, clock))
    assert ex._active.phase == "ioc"
    return _canceled(client.last_order_id)


def _time_box_cancel_answered(ex, client, clock):
    _advance_with_quotes(ex, client, clock, minutes=15.5, bid=30.0, ask=30.05)
    assert client.canceled
    return _canceled(client.last_order_id)


@pytest.mark.parametrize(
    "arrange",
    [_crossed_with_a_newer_tick, _crossed_for_the_sixth_time, _ioc_remainder_returned, _time_box_cancel_answered],
    ids=["reprice_at_once", "sixth_crossing_ioc", "next_ioc", "time_box_ioc"],
)
def test_a_raise_inside_a_resubmission_the_order_event_dispatch_runs_refuses_the_intent_with_its_fills(tmp_path, arrange):
    ex, client, clock = _resting_executor(
        tmp_path, bid=30.0, ask=30.05, intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)]
    )
    ex.on_order_event(_accepted(client.last_order_id))
    _deliver_fill(ex, client, client.last_order_id, 0.4, px=30.0)
    event = arrange(ex, client, clock)
    placed = len(client.submitted)
    client.cache._raises = True  # the Cache's instrument read raises inside the resubmission's placement

    with _executor_errors() as records:
        ex.on_order_event(event)

    assert len(client.submitted) == placed
    intent = _intent_entry(tmp_path, 0)
    assert (intent["outcome"], intent["reasons"], intent["filled_qty"]) == ("refused", ["order-event handling failed"], 0.4)
    assert ex._plan is not None and ex._index == 1  # not dropped: the next tick starts intent 1
    assert [r.getMessage() for r in records] == ["executor order-event resubmission raised -- refusing the intent"]


def test_an_ambiguous_rejection_halts_with_no_second_order(tmp_path):
    """The double-submit construction, seen refused: a timeout surfaced as a rejection carrying no
    Kraken error code and no post-only marker. The intent halts ambiguous; no reprice, no IOC."""
    ex, client, now = _resting_executor(tmp_path)
    ex.on_order_event(_rejected(client.last_order_id, "request timed out", due_post_only=False))
    _advance_ticks(ex, minutes=20)  # deep past the time-box: still nothing may be emitted
    assert len(client.submitted) == 1
    assert _intent_outcome(tmp_path) == "ambiguous"


def test_an_ambiguous_rejection_drops_the_later_intents_too(tmp_path):
    """The other half of the halt: a plan's remaining intents were authorized against a venue state
    that an order which may be live has just made unknown."""
    ex, client, _ = _resting_executor(tmp_path, intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)])
    ex.on_order_event(_rejected(client.last_order_id, "request timed out"))
    ex.on_timer(NOW + timedelta(seconds=5))

    assert client.subscribed == ["BTC/EUR.KRAKEN"]  # intent 1 never even subscribed
    assert _record(tmp_path)["submitted"][0]["state"] == "ambiguous"
    assert _intent_outcome(tmp_path, 1) == "refused"


def test_the_time_box_cancels_then_fires_an_ioc_at_the_opposite_touch(tmp_path):
    """The fallback is price-bounded, never a market order: a LIMIT IOC at the opposite touch."""
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))
    resting_order = client.submitted[0][0]

    _advance_with_quotes(ex, client, clock, minutes=16)
    assert client.canceled == [resting_order.client_order_id]
    assert len(client.submitted) == 1  # the cancel is not a submission -- the ack is what fires the IOC

    ex.on_order_event(_canceled(client.last_order_id))
    assert len(client.submitted) == 2
    ioc, _ = client.submitted[1]
    assert ioc.price == 30001.0  # the ASK -- a buy's opposite touch, bounded by a limit
    assert ioc.time_in_force == TimeInForce.IOC
    assert ioc.post_only is False
    assert ioc.order_side == OrderSide.BUY
    assert _record(tmp_path)["submitted"][0]["state"] == "canceled"


def test_the_ioc_reaches_an_ask_the_librarys_float_reads_a_hair_low(tmp_path):
    """A buy IOC one tick under the ask crosses nothing and comes back unfilled."""
    ex, client, clock = _resting_executor(tmp_path, bid=46576.8, ask=46576.9)
    ex.on_order_event(_accepted(client.last_order_id))
    _advance_with_quotes(ex, client, clock, minutes=16, bid=46576.8, ask=46576.9)
    ex.on_order_event(_canceled(client.last_order_id))

    ioc, _ = client.submitted[1]
    assert ioc.time_in_force == TimeInForce.IOC
    assert str(ioc.price) == "46576.9"


def test_a_partial_fill_then_the_time_box_sizes_the_ioc_to_the_remainder(tmp_path):
    """Quantity conservation across orders: 30 EUR at a 30.00 touch is a 1.0 target, 0.4 fills on
    the maker order, so the fallback may only ask for 0.6. A resubmission at full size would
    over-execute the intent by 0.4 -- and every assertion below still passes if it did, except this
    one."""
    ex, client, clock = _resting_executor(tmp_path, bid=30.0, ask=30.05)
    assert client.submitted[0][0].quantity == 1.0
    ex.on_order_event(_accepted(client.last_order_id))
    _deliver_fill(ex, client, client.last_order_id, 0.4, px=30.0)
    assert _record(tmp_path)["submitted"][0]["filled_qty"] == 0.4

    _advance_with_quotes(ex, client, clock, minutes=16, bid=30.0, ask=30.05)
    ex.on_order_event(_canceled(client.last_order_id))

    assert len(client.submitted) == 2
    assert client.submitted[1][0].quantity == 0.6


def test_three_unfilled_iocs_end_the_intent_unfilled_after_exactly_four_submissions(tmp_path):
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))
    _advance_with_quotes(ex, client, clock, minutes=16)

    for _ in range(3):  # the time-box cancel ack, then each IOC's unfilled remainder coming back
        ex.on_order_event(_canceled(client.last_order_id))
    assert len(client.submitted) == 4  # the maker order + three IOC attempts

    ex.on_order_event(_canceled(client.last_order_id))
    assert len(client.submitted) == 4  # the budget is three, not four
    assert _intent_outcome(tmp_path) == "unfilled"


def test_every_returned_ioc_remainder_counts_its_outcome_so_the_board_still_balances(tmp_path):
    """The operator surface, not the ledger: during an unfilled fallback ladder the board must not
    show `submitted` advancing with nothing terminal behind it. Each IOC's unfilled remainder comes
    back as an unrequested cancel, writes row state `venue_canceled`, and must count that outcome --
    which only driving the ladder and reading the counter can establish."""
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))
    _advance_with_quotes(ex, client, clock, minutes=16)

    for _ in range(4):  # the time-box cancel ack, then all three IOC remainders returning
        ex.on_order_event(_canceled(client.last_order_id))

    assert _intent_outcome(tmp_path) == "unfilled"
    assert [row["state"] for row in _record(tmp_path)["submitted"]] == [
        "canceled",
        "venue_canceled",
        "venue_canceled",
        "venue_canceled",
    ]
    # One terminal outcome per order, and the four submissions are fully accounted for.
    assert metrics.orders == [
        "submitted",
        "accepted",
        "canceled",
        "submitted",
        "venue_canceled",
        "submitted",
        "venue_canceled",
        "submitted",
        "venue_canceled",
    ]
    assert metrics.orders.count("venue_canceled") == 3
    terminal = ("canceled", "venue_canceled", "filled", "rejected", "ambiguous")
    assert sum(o in terminal for o in metrics.orders) == metrics.orders.count("submitted") == 4


def test_a_remainder_below_ordermin_ends_the_intent_partial_with_no_further_order(tmp_path):
    """A terminal partial is a legitimate end state -- never an unfillable order the venue rejects."""
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))
    _deliver_fill(ex, client, client.last_order_id, 0.00095)  # of a 0.001 target: 5e-05 left, ordermin is 1e-04

    _advance_with_quotes(ex, client, clock, minutes=16)
    ex.on_order_event(_canceled(client.last_order_id))

    assert len(client.submitted) == 1
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "partial"
    assert any("ordermin" in r for r in intent["reasons"])
    assert intent["filled_qty"] == 0.00095


def test_a_kill_file_mid_rest_cancels_with_no_fallback_and_halts_the_plan(tmp_path):
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)])
    ex.on_order_event(_accepted(client.last_order_id))
    resting_order = client.submitted[0][0]

    (exec_dir(tmp_path) / KILL_FILE).touch()
    clock.now = NOW + timedelta(seconds=5)
    ex.on_quote(_quote())  # a live quote: what revokes here is the gate, not silence
    ex.on_timer(clock.now)
    assert client.canceled == [resting_order.client_order_id]

    ex.on_order_event(_canceled(client.last_order_id))
    assert len(client.submitted) == 1  # a revoked intent NEVER falls back
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "revoked"
    assert "kill_switch" in intent["reasons"]
    assert _record(tmp_path)["submitted"][0]["state"] == "canceled"

    ex.on_timer(NOW + timedelta(seconds=10))
    assert client.subscribed == ["BTC/EUR.KRAKEN"]  # the plan halted: intent 1 never subscribed
    assert _intent_outcome(tmp_path, 1) == "refused"


def test_quote_silence_past_the_window_cancels_and_halts_the_plan(tmp_path):
    """The second intent is what makes the halt half of this name testable: on a single-intent plan
    there is no later intent for a missing halt to wrongly run."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)])
    ex.on_order_event(_accepted(client.last_order_id))

    clock.now = NOW + timedelta(seconds=31)
    ex.on_timer(clock.now)
    assert client.canceled == [client.submitted[0][0].client_order_id]

    ex.on_order_event(_canceled(client.last_order_id))
    assert len(client.submitted) == 1
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "revoked"
    assert intent["reasons"] == ["quote_silence"]

    clock.now = NOW + timedelta(seconds=36)
    ex.on_timer(clock.now)
    assert client.subscribed == ["BTC/EUR.KRAKEN"]  # the plan halted: intent 1 never subscribed
    assert _intent_outcome(tmp_path, 1) == "refused"


def test_a_quote_silence_revoke_and_the_intent_it_halts_each_write_one_warning_line(tmp_path):
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)])
    ex.on_order_event(_accepted(client.last_order_id))

    with _executor_errors(logging.WARNING) as records:
        clock.now = NOW + timedelta(seconds=35)
        ex.on_timer(clock.now)
        ex.on_order_event(_canceled(client.last_order_id))

    assert [(r.levelname, r.getMessage()) for r in records] == [
        ("WARNING", "intent 0 of plan p-1 (BTC/EUR) ended revoked ['quote_silence']"),
        ("WARNING", "intent 1 of plan p-1 (ETH/EUR) ended refused ['not run -- intent 0 was revoked mid-flight']"),
    ]


@pytest.mark.parametrize(
    ("intent", "minutes", "outcome"),
    [
        ({"mode": "rest-cancel"}, 0, "rest_cancel_ok"),
        ({"mode": "rest-hold", "offset_pct": 5.0, "hold_minutes": 1}, 3, "rest_hold_expired"),
        ({"mode": "rest-hold", "offset_pct": 5.0, "hold_minutes": 45}, 0, "rest_hold_venue_canceled"),
    ],
    ids=["drill-pass", "hold-expired", "venue-canceled"],
)
def test_a_rest_mode_pass_writes_its_line_at_info_and_nothing_at_warning(tmp_path, intent, minutes, outcome):
    """An operator reading the log at WARNING for what went wrong reads no drill pass among the faults."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(**intent)])

    with _executor_errors(logging.INFO) as records:
        ex.on_order_event(_accepted(client.last_order_id))
        _advance_with_quotes(ex, client, clock, minutes=minutes)
        ex.on_order_event(_canceled(client.last_order_id))

    assert _intent_outcome(tmp_path) == outcome
    assert [(r.levelname, r.getMessage()) for r in records] == [("INFO", f"intent 0 of plan p-1 (BTC/EUR) ended {outcome} []")]


def test_rest_cancel_mode_rests_five_percent_passive_and_never_executes(tmp_path):
    """The drill: it must never be fillable in the instant between acknowledgment and the cancel,
    so it prices 5% away on the passive side instead of joining the touch."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-cancel")])
    order, _ = client.submitted[0]
    assert order.price == 28500.0  # 5% BELOW the 30000 bid
    assert order.post_only is True and order.time_in_force == TimeInForce.GTC

    ex.on_order_event(_accepted(client.last_order_id))
    assert client.canceled == [order.client_order_id]  # cancelled on the acknowledgment, not on a timer

    ex.on_order_event(_canceled(client.last_order_id))
    assert len(client.submitted) == 1  # exactly one submission, ever
    row = _record(tmp_path)["submitted"][0]
    assert row["state"] == "canceled" and row["filled_qty"] == 0.0
    assert _intent_outcome(tmp_path) == "rest_cancel_ok"


def test_a_part_filled_rest_cancel_order_with_no_acceptance_rests_to_its_time_box_and_never_falls_back(tmp_path):
    """A fill ahead of any acceptance leaves neither the cancel-on-ack nor the acknowledgement deadline to end
    the drill's order, so the time-box is what ends it. A drill that fell back would emit the most aggressive
    order on this path -- a marketable IOC -- from an intent whose entire point is that it must not execute."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-cancel")])
    cid = client.last_order_id
    _deliver_fill(ex, client, cid, 0.0001, px=28500.0)  # ahead of the acceptance: the streams' own ordering

    _advance_with_quotes(ex, client, clock, minutes=16)
    assert client.canceled == [cid] and clock.now >= NOW + _TIME_BOX  # the box's cancel, not the deadline's
    ex.on_order_event(_canceled(cid))

    assert len(client.submitted) == 1
    assert _intent_outcome(tmp_path) == "partial"


def test_a_rest_hold_order_never_crosses_the_spread_when_its_hold_elapses(tmp_path):
    """The mode exists to rest, so the one thing it must never do is what the time box does for
    `execute`: cancel and then cross with a marketable IOC. The defect is a single character --
    `!=` where `==` belongs at the fallback -- and it puts the most aggressive order on the path
    from the intent built least to want it."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=1)])
    ex.on_order_event(_accepted(client.last_order_id))
    _advance_with_quotes(ex, client, clock, minutes=3)
    assert client.canceled == [client.submitted[0][0].client_order_id]

    ex.on_order_event(_canceled(client.last_order_id))
    assert len(client.submitted) == 1, "a second order means it fell back and crossed"
    assert client.submitted[0][0].post_only is True
    assert _intent_outcome(tmp_path) == "rest_hold_expired"


def test_a_rest_hold_order_is_not_cancelled_when_the_venue_acknowledges_it(tmp_path):
    """`rest-cancel`'s defining behaviour, inverted. Without this the drills have no subject: an
    order cancelled on the ack leaves no window for any induction to act in."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)])
    ex.on_order_event(_accepted(client.last_order_id))
    assert client.canceled == []
    assert ex._active.phase == "resting"


def test_an_unrequested_cancel_ends_a_rest_hold_intent_instead_of_re_placing_it(tmp_path):
    """Spec 00108 D5. `_on_cancel_ack`'s unrequested arm reprices for ANY venue-originated cancel while
    the phase is not `ioc` -- it tests nothing about crossing -- so without this branch the venue's
    (or the operator's) cancel of a resting drill order silently puts a fresh one back at a new
    price, swapping the drill's subject mid-induction."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)])
    ex.on_order_event(_accepted(client.last_order_id))

    ex.on_order_event(_canceled(client.last_order_id))  # unrequested: the venue's own doing

    assert len(client.submitted) == 1, "a second order means the venue's cancel was undone"
    assert _intent_outcome(tmp_path) == "rest_hold_venue_canceled"
    assert _record(tmp_path)["submitted"][0]["state"] == "venue_canceled"


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [({"side": "buy"}, 28500.0), ({"side": "sell", "leverage": 3}, 33180.0)],
    ids=["buy-off-the-bid", "sell-off-the-ask"],
)
def test_a_rest_hold_order_is_priced_the_declared_percent_passive_of_the_touch(tmp_path, overrides, expected):
    """5.0 means five percent. The dangerous misreading is the quiet one: an author copying
    `_REST_CANCEL_OFFSET`'s fractional 0.05 would rest five hundredths of a percent off the touch
    and fill. The arithmetic here is `rest-cancel`'s own, with the constant made per-intent --
    30000 x 0.95 off the bid, 31600 x 1.05 off the ask."""
    ex, client, clock = _resting_executor(
        tmp_path,
        intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45, **overrides)],
        bid=30000.0,
        ask=31600.0,
    )
    assert client.submitted[0][0].price == expected


def test_the_kill_file_revokes_a_resting_rest_hold_order_within_one_tick(tmp_path):
    """Drill E's subject: the LEVEL bound in `_poll`, which is the arm a kill file reaches while an
    order rests. Its two siblings there, quote silence and the box, have their own tests."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)])
    ex.on_order_event(_accepted(client.last_order_id))
    resting_order = client.submitted[0][0]

    (exec_dir(tmp_path) / KILL_FILE).touch()
    clock.now = NOW + timedelta(seconds=5)
    ex.on_quote(_quote())  # a live quote: what revokes here is the gate, not silence
    ex.on_timer(clock.now)
    assert client.canceled == [resting_order.client_order_id]

    ex.on_order_event(_canceled(client.last_order_id))
    assert len(client.submitted) == 1  # a revoked intent NEVER falls back
    assert _intent_outcome(tmp_path) == "revoked", "a kill is a revoke, never an expiry"


def test_quote_silence_still_revokes_a_resting_rest_hold_order(tmp_path):
    """Drill F2 has no subject without it: 30 s of silence, one cancel attempt, no retry. Exempting
    this mode would delete the drill whose result decides whether re-cancel-on-reconnect is built."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)])
    ex.on_order_event(_accepted(client.last_order_id))

    clock.now = NOW + timedelta(seconds=31)
    ex.on_timer(clock.now)

    assert client.canceled == [client.submitted[0][0].client_order_id]
    ex.on_order_event(_canceled(client.last_order_id))
    assert _intent_entry(tmp_path, 0)["reasons"] == ["quote_silence"]


# --- the feed's pulse: the pair's book keeps a still touch alive ----------------------------------


def _advance_with_book(ex, client, clock, *, seconds, instrument_id="BTC/EUR.KRAKEN"):
    """Ticks every 5 s, each after one message of a pair's book and none after a quote: a live feed whose touch stands
    still. Stops the moment a cancel goes out, so each test delivers the venue's answer itself."""
    end = clock.now + timedelta(seconds=seconds)
    while clock.now < end:
        clock.now += timedelta(seconds=5)
        ex.on_book_deltas(_book_deltas(instrument_id))
        ex.on_timer(clock.now)
        if client.canceled:
            return


def test_a_book_still_speaking_keeps_the_order_resting_past_the_bound_to_its_time_box(tmp_path):
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))
    resting_order = client.submitted[0][0]

    _advance_with_book(ex, client, clock, seconds=16 * 60)

    assert client.canceled == [resting_order.client_order_id]
    assert clock.now == NOW + _TIME_BOX + timedelta(seconds=5), "the cancel came before the box: the bound fired"
    ex.on_order_event(_canceled(client.last_order_id))
    ioc, _ = client.submitted[1]
    assert (ioc.price, ioc.time_in_force, ioc.post_only) == (30001.0, TimeInForce.IOC, False)


def test_the_book_falling_silent_too_revokes_the_resting_order_on_the_first_tick_past_the_bound(tmp_path):
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))
    _advance_with_book(ex, client, clock, seconds=60)
    last_message = clock.now

    clock.now = last_message + timedelta(seconds=30)
    ex.on_timer(clock.now)
    assert client.canceled == []
    clock.now = last_message + timedelta(seconds=35)
    ex.on_timer(clock.now)

    assert client.canceled == [client.submitted[0][0].client_order_id]
    ex.on_order_event(_canceled(client.last_order_id))
    intent = _intent_entry(tmp_path, 0)
    assert (intent["outcome"], intent["reasons"]) == ("revoked", ["quote_silence"])


def test_a_book_still_speaking_keeps_a_waiting_reprice_and_its_falling_silent_revokes_it(tmp_path):
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))
    ex.on_order_event(_canceled(client.last_order_id))
    assert ex._active.phase == "awaiting_reprice"

    _advance_with_book(ex, client, clock, seconds=60)
    assert ex._active is not None and ex._active.phase == "awaiting_reprice"
    clock.now += timedelta(seconds=35)
    ex.on_timer(clock.now)

    assert client.canceled == [] and len(client.submitted) == 1
    intent = _intent_entry(tmp_path, 0)
    assert (intent["outcome"], intent["reasons"]) == ("revoked", ["quote_silence"])


def test_another_pairs_book_proves_nothing_of_this_pairs_feed(tmp_path):
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))

    _advance_with_book(ex, client, clock, seconds=60, instrument_id="ETH/EUR.KRAKEN")

    assert client.canceled == [client.submitted[0][0].client_order_id]
    assert clock.now == NOW + timedelta(seconds=35)


def test_the_resting_order_age_is_published_under_its_own_mode_and_returns_to_zero(tmp_path):
    """A mode that deliberately leaves an order resting for up to an hour ships with the instrument
    that shows it. The label is what keeps the panel legible across the eras: a drill's artifact and
    a rung-1 trading order are the same shape, and only the mode tells them apart."""
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)])
    ex.on_order_event(_accepted(client.last_order_id))

    clock.now = NOW + timedelta(seconds=120)
    ex.on_quote(_quote())
    ex.on_timer(clock.now)

    published = dict(metrics.resting_ages[-len(MODES) :])
    assert published["rest-hold"] == pytest.approx(120.0, abs=6)
    # The true positive: without a second label asserted zero, a gauge stuck at the resting value
    # for every mode would pass.
    assert published["execute"] == 0.0

    ex.on_order_event(_canceled(client.last_order_id))  # the venue takes it off the book
    ex.on_timer(NOW + timedelta(seconds=125))
    assert dict(metrics.resting_ages[-len(MODES) :])["rest-hold"] == 0.0


def test_an_outstanding_cancel_zeroes_the_resting_age_though_the_order_may_still_be_at_the_venue(tmp_path):
    """The publish reads a THREE-part condition -- `_active` set, phase `resting`, `placed_at`
    stamped -- and this fixture negates exactly the phase term: the kill file revoked the order, so
    the intent is live and `placed_at` still holds NOW, but a cancel is outstanding at the venue.
    Zero is the declared reading, because the gauge is the engine's BELIEF about an order it has
    already asked back; without the phase term the age would climb through a cancel and past a
    revocation.

    The third term is unreachable by construction: `_enter` is the only writer of the `resting` phase
    and stamps `placed_at` in the same breath. It guards the `None` deref below it."""
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)])
    ex.on_order_event(_accepted(client.last_order_id))

    (exec_dir(tmp_path) / KILL_FILE).touch()
    clock.now = NOW + timedelta(seconds=30)
    ex.on_quote(_quote())  # a live quote: what revokes here is the gate, not silence
    ex.on_timer(clock.now)

    assert client.canceled == [client.submitted[0][0].client_order_id]
    assert ex._active is not None and ex._active.placed_at == NOW, "the other two terms still hold"
    assert ex._active.phase == "cancelling"
    assert dict(metrics.resting_ages[-len(MODES) :]) == dict.fromkeys(MODES, 0.0)


def test_a_raise_inside_the_resting_age_publish_never_ends_the_running_plan(tmp_path, monkeypatch):
    """`on_timer`'s catch-all drops the plan and nulls `_active`, so a raise anywhere in the publish
    would leave a live order at the venue with nothing tracking it -- `_poll` is unreachable with no
    `_active`. The publish is wrapped WHOLE: `_set_resting_age`'s own try/except covers neither the
    loop, the phase read, nor the arithmetic around it."""

    def _boom(mode, seconds):
        raise RuntimeError("the resting-age publish is broken")

    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)])
    ex.on_order_event(_accepted(client.last_order_id))
    monkeypatch.setattr("cli.engine.executor._set_resting_age", _boom)

    clock.now = NOW + timedelta(seconds=10)
    ex.on_quote(_quote())
    ex.on_timer(clock.now)

    assert ex._plan is not None and ex._active is not None
    assert ex._active.phase == "resting"
    assert client.canceled == []


def test_a_resting_orders_placement_time_belongs_to_the_order_and_to_no_other_phase(tmp_path):
    """Any age bound reads `placed_at`, so it must track the ORDER: a post-only rejection's reprice
    replaces the order and the replacement's age starts with it, where an intent-scoped stamp would
    age the new order from the old one's placement. `cancelling` is a phase this intent passes
    through, never a placement."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)])
    assert ex._active.placed_at == NOW

    clock.now = NOW + timedelta(minutes=7)
    ex.on_order_event(_rejected(client.last_order_id, "POST_ONLY_REJECTED: would cross", due_post_only=True))
    ex.on_quote(_quote())  # the tick the reprice waits for, newer than the one that priced the rejected order
    assert len(client.submitted) == 2  # the rejection repriced: nothing was ever resting
    assert ex._active.placed_at == clock.now, "the replacement order's age starts with it"
    ex.on_order_event(_accepted(client.last_order_id))  # acknowledged: the kill file, not the deadline, revokes it

    replaced_at = clock.now
    clock.now = NOW + timedelta(minutes=8)
    (exec_dir(tmp_path) / KILL_FILE).touch()
    ex.on_quote(_quote())
    ex.on_timer(clock.now)
    assert ex._active.phase == "cancelling"
    assert ex._active.placed_at == replaced_at, "entering `cancelling` is not a placement"


def test_a_disposal_intent_over_the_plan_cap_is_refused_naming_the_cap(tmp_path):
    """D8's sizing-time half: a `qty` intent's EUR notional exists only here (`qty x the chosen
    limit price`), so `plan_refusals` counted it as 0.00 at the plan wall. 0.01 BTC at 30001 is
    300 EUR against the 100 EUR cap -- and the cap has no exclusion for a disposal."""
    client = StubClient()
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(side="sell", action="close", notional_eur=None, qty=0.01)]))

    ex.on_timer(NOW)
    assert _plan_entry(tmp_path)["disposition"] == "accepted"  # the plan wall could not see it
    ex.on_quote(_quote())

    assert client.submitted == []
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "refused"
    assert any("exceeds the cap" in r for r in intent["reasons"])


def test_a_kraken_coded_rejection_is_terminal_with_no_retry(tmp_path):
    """A positive venue verdict -- the order does not exist and never will. No reprice, no IOC."""
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_rejected(client.last_order_id, "EOrder:Insufficient funds"))
    _advance_with_quotes(ex, client, clock, minutes=16)

    assert len(client.submitted) == 1
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "rejected"
    assert intent["reasons"] == ["EOrder:Insufficient funds"]
    assert _record(tmp_path)["submitted"][0]["state"] == "rejected"
