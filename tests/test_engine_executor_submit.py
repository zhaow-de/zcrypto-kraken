"""`ProbeExecutor`'s submit path: the sizing seam, a restored order's fill state, the happy path, the venue value
objects that reach the order factory, the gate refusals, the ledger write-ahead, venue truth, the per-intent dedup
belt, sizing and the quote deadline, the telemetry hooks, the reduce-only classification and the executor's own holds
folded into the verdict it publishes.

Its tests reach `cli/config.py`, `cli/engine/journal.py`, `cli/engine/tracking.py`, `cli/engine/venue.py` and
`cli/engine/venueledger.py` through `tests/engine_executor_builders.py` and the doubles of
`tests/test_engine_executor.py`; each is named here so `infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import logging
from datetime import timedelta
from types import SimpleNamespace

import pytest
from nautilus_trader.model import BookType, OrderAccepted, OrderSide, OrderStatus, Price, Quantity, TimeInForce
from prometheus_client import CollectorRegistry
from test_engine_executor import (
    NOW,
    CountingGate,
    RecordingMetrics,
    StubCache,
    StubClient,
    _all_instruments,
    _Clock,
    _fake_instrument,
    _held,
    _resting_limit_order,
    _rounding_delegate,
    _VenueHoldings,
    _VenueOrders,
)

import cli.engine.execgate as execgate_module
import cli.engine.executor as executor_module
from cli.engine.command import _ExecGauges, _make_exec_sink
from cli.engine.errors import EngineError
from cli.engine.execgate import KILL_FILE, ExecutionGate, GateLevel, GateVerdict, exec_dir
from cli.engine.execledger import exec_record_path, open_submitted_rows, read_exec_record, write_exec_record
from cli.engine.executor import restored_fill_state, set_executor_hooks, size_probe_order
from cli.engine.instruments import INSTRUMENT_IDS, BelowMinimum, SizedOrder, size_order
from cli.engine.probeplan import ProbeIntent
from cli.engine.venue import VenueStatus
from cli.engine.venuestate import InstrumentConstraints, VenueState
from tests.engine_executor_builders import (
    _TXID,
    _accepted,
    _boundary,
    _cache_config,
    _canceled,
    _drop_plan,
    _event,
    _executor,
    _executor_errors,
    _fill,
    _gate,
    _intent,
    _intent_entry,
    _intent_outcome,
    _kill_file,
    _plan_dict,
    _plan_entry,
    _quote,
    _record,
    _resting_executor,
    _submitted_row,
    _venue_record,
)

# --- the sizing seam -------------------------------------------------------------------


def _constraints(**overrides):
    base = dict(
        symbol="BTC/EUR",
        instrument_id="BTC/EUR.KRAKEN",
        ordermin=0.0001,
        costmin=0.45,
        costmin_quote="EUR",
        lot_step=0.00000001,
        tick_size=0.1,
    )
    base.update(overrides)
    return InstrumentConstraints(**base)


def test_the_mismatched_denomination_raises_and_names_the_defect():
    """T0138's constructed defect: a BTC floor against a EUR notional. Assert WHICH failure fired --
    the denomination guard, not a BelowMinimum or an unrelated raise."""
    c = _constraints(symbol="ETH/BTC", instrument_id="ETH/BTC.KRAKEN", costmin=2e-05, costmin_quote="BTC")
    with pytest.raises(EngineError, match="cross-denomination"):
        size_probe_order(0.01, 0.05, c)


def test_the_matched_eur_pair_sizes_through_size_order():
    sized = size_probe_order(0.001, 30000.0, _constraints())
    assert isinstance(sized, SizedOrder)
    assert sized.qty == 0.001 and sized.price == 30000.0


def test_a_below_minimum_result_passes_through_unchanged():
    """Names WHICH floor tripped -- an ordermin drop (e.g. ordermin=0.0) must not survive this
    test, so asserting only the type is not enough."""
    result = size_probe_order(0.00001, 30000.0, _constraints(ordermin=0.0001))
    assert isinstance(result, BelowMinimum)
    assert "ordermin" in result.reason


def test_a_below_costmin_result_names_the_floor():
    """The fail-open direction: a matched EUR pair that clears ordermin but falls under the EUR
    costmin floor. A costmin drop (e.g. costmin=0.0) must not survive this test."""
    result = size_probe_order(0.001, 100.0, _constraints())
    assert isinstance(result, BelowMinimum)
    assert "costmin" in result.reason


# --- a restored order's fill state (spec 00120 D9) ----------------------------------------------


@pytest.mark.parametrize(
    "fills, expected",
    [
        ([], "open"),
        ([0.4], "partial"),
        ([0.4, 0.6], "filled"),
    ],
)
def test_a_restored_orders_fill_state_is_read_off_its_filled_quantity(fills, expected):
    order = _resting_limit_order("O-1")
    for n, qty in enumerate(fills):
        order.apply(_fill("O-1", qty, trade_id=f"T-{n}"))
    assert restored_fill_state(order) == expected


@pytest.mark.parametrize(
    "filled, expected",
    [
        (1.0 - 4e-9, "filled"),
        (1.0 - 1e-8, "partial"),
        (1e-8, "partial"),
        (4e-9, "open"),
    ],
)
def test_a_restored_orders_fill_state_reads_its_quantity_on_the_dead_band(filled, expected):
    # A fixed-point `Quantity` sums its fills exactly, so a real order never reaches the band; the
    # stand-in's floats sit just inside it and one unit outside it.
    order = SimpleNamespace(filled_qty=filled, quantity=1.0)
    assert restored_fill_state(order) == expected


def test_reconciliation_regresses_a_partially_filled_orders_status_and_the_predicate_does_not_follow_it():
    order = _resting_limit_order("O-1")
    order.apply(_fill("O-1", 0.4))
    assert order.status == OrderStatus.PARTIALLY_FILLED
    order.apply(_event(OrderAccepted, client_order_id="O-1", reconciliation=True))
    assert order.status == OrderStatus.ACCEPTED
    assert restored_fill_state(order) == "partial"


# --- the happy path -----------------------------------------------------------------------------


def test_a_valid_plan_subscribes_then_submits_one_post_only_gtc_order_at_the_touch(tmp_path):
    client = StubClient()
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)
    assert client.subscribed == ["BTC/EUR.KRAKEN"]
    assert client.submitted == []  # nothing submits before a quote exists

    ex.on_quote(_quote())
    assert len(client.submitted) == 1
    order, params = client.submitted[0]
    assert order.post_only is True
    assert order.time_in_force == TimeInForce.GTC
    assert order.order_side == OrderSide.BUY
    assert order.price == 30000.0  # the BID -- a buy joins the near touch, it does not cross
    assert order.quantity == 0.001  # 30 EUR / 30000
    assert params is None  # spot: no leverage param

    row = _record(tmp_path)["submitted"][0]
    assert row["state"] == "submitting"  # the write-ahead row, not yet acknowledged by the venue
    assert row["client_order_id"] == "O-1"
    assert row["intent"] == _intent()
    assert row["plan_id"] == "p-1" and row["intent_index"] == 0


def test_a_sell_intent_joins_the_ask_and_a_margin_intent_carries_the_leverage_param(tmp_path):
    client = StubClient()
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(side="sell", leverage=3)]))

    ex.on_timer(NOW)
    ex.on_quote(_quote())

    order, params = client.submitted[0]
    assert order.order_side == OrderSide.SELL
    assert order.price == 30001.0  # the ASK
    assert params == {"leverage": 3}


# --- the venue value objects: what quantity and price actually reach the order factory -----------

# `instrument.make_price` / `instrument.make_qty` round HALF-EVEN on the decimal the value is
# WRITTEN as; the bare `Price(value, precision)` / `Quantity(value, precision)` constructors round
# the binary float and DISAGREE at half-increments, in both directions. Both columns are pinned
# because the pair is the finding -- reading `Quantity(x, instrument.size_precision)` as a free
# substitute for `instrument.make_qty(x)` changes the submitted quantity by one whole increment.
_MAKE_PRICE_CASES = (
    # (value, instrument.make_price at price_precision=2, Price(value, 2))
    (0.015, "0.02", "0.02"),
    (0.025, "0.02", "0.03"),
    (0.045, "0.04", "0.05"),
    (0.355, "0.36", "0.36"),
    (1.005, "1.00", "1.00"),
    (1.015, "1.02", "1.01"),
    (2.005, "2.00", "2.01"),
    (2.675, "2.68", "2.68"),
    (8.835, "8.84", "8.84"),
)

# (value, instrument.make_qty at size_precision=8 or None where it RAISES, Quantity(value, 8))
_MAKE_QTY_CASES = (
    (4.9e-09, None, "0.00000000"),
    (5e-09, None, "0.00000001"),
    (5.1e-09, "0.00000001", "0.00000001"),
    (1.25e-08, "0.00000001", "0.00000001"),
    (1.5e-08, "0.00000002", "0.00000001"),
    (2.5e-08, "0.00000002", "0.00000003"),
    (3.5e-08, "0.00000004", "0.00000004"),
)


@pytest.mark.parametrize("value, made, constructed", _MAKE_PRICE_CASES)
def test_the_instruments_price_rounding_is_not_the_bare_constructors(value, made, constructed):
    instrument = _rounding_delegate("ETH/EUR", 0.00000001, 0.01)
    assert instrument.price_precision == 2
    assert str(instrument.make_price(value)) == made
    assert str(Price(value, 2)) == constructed


@pytest.mark.parametrize("value, made, constructed", _MAKE_QTY_CASES)
def test_the_instruments_quantity_rounding_is_not_the_bare_constructors(value, made, constructed):
    """`make_qty` REFUSES a value that rounds to zero where the constructor returns a zero quantity,
    so the two differ in kind and not only in value below half an increment."""
    instrument = _rounding_delegate("ETH/EUR", 0.00000001, 0.01)
    assert instrument.size_precision == 8
    if made is None:
        with pytest.raises(ValueError, match="rounded to zero"):
            instrument.make_qty(value)
    else:
        assert str(instrument.make_qty(value)) == made
    assert str(Quantity(value, 8)) == constructed


def test_a_submitted_order_carries_the_floored_price_and_quantity_as_venue_value_objects(tmp_path):
    """`size_order` FLOORS to the venue step and what reaches the order factory is that floored
    number wrapped by the instrument's own maker. Both operands are chosen so the two roundings
    answer differently -- the raw touch and the raw quantity each round UP where the floor sends them
    down -- so a `_place` that lost the floor, or that priced off the raw touch, submits a different
    order and this test says which."""
    client = StubClient()
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(side="sell", action="close", notional_eur=None, qty=0.001000015)]))

    ex.on_timer(NOW)
    ex.on_quote(_quote(bid=30000.05, ask=30000.15))

    order, _ = client.submitted[0]
    assert isinstance(order.price, Price) and isinstance(order.quantity, Quantity)
    assert str(order.price) == "30000.1"
    assert str(order.quantity) == "0.00100001"
    # The journal row carries the sized floats, not the value objects -- the same two numbers.
    row = _record(tmp_path)["submitted"][0]["order"]
    assert (row["price"], row["qty"]) == (30000.1, 0.00100001)


@pytest.mark.parametrize("side, bid, ask", [("buy", 46576.9, 46577.0), ("sell", 46576.8, 46576.9)])
def test_an_order_joins_a_touch_the_librarys_float_reads_a_hair_low(tmp_path, side, bid, ask):
    """`float()` of the library's 46576.9 is 46576.899999999994, which the tick floor takes to 46576.8: a
    buy a tick behind the bid, a post-only sell on the bid itself."""
    client = StubClient()
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(side=side)]))

    ex.on_timer(NOW)
    ex.on_quote(_quote(bid=bid, ask=ask))

    order, _ = client.submitted[0]
    assert str(order.price) == "46576.9"


def test_the_floor_is_what_keeps_make_qty_away_from_the_quantity_it_refuses(tmp_path):
    """`instrument.make_qty(sized.qty)` in `_place` sits OUTSIDE the try that wraps sizing and raises
    under half an increment, so the containment argument is that such a value cannot arrive:
    `size_order` floors to `lot_step` and then refuses anything under `ordermin`, which is at least
    one lot on every venue shape. Asserted at the tightest legal shape (`ordermin == lot_step`)."""
    instrument = _rounding_delegate("BTC/EUR", 0.00000001, 0.1)
    with pytest.raises(ValueError, match="rounded to zero"):
        instrument.make_qty(0.4 * 0.00000001)
    assert str(instrument.make_qty(0.00000001)) == "0.00000001"  # one whole lot survives

    below = size_order(0.4 * 0.00000001, 30000.1, ordermin=0.00000001, costmin=0.0, lot_step=0.00000001, tick_size=0.1)
    assert isinstance(below, BelowMinimum) and "ordermin" in below.reason

    # And end to end: the refusal is the intent's, never a ValueError out of the order factory.
    client = StubClient()
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(side="sell", action="close", notional_eur=None, qty=4.9e-09)]))

    ex.on_timer(NOW)
    ex.on_quote(_quote())

    assert client.submitted == []
    assert _intent_entry(tmp_path, 0)["outcome"] == "refused"


def test_pickup_journals_the_plan_verbatim_then_deletes_the_file(tmp_path):
    plan = _plan_dict()
    ex = _executor(tmp_path)
    path = _drop_plan(tmp_path, plan)

    ex.on_timer(NOW)

    assert not path.exists()
    entry = _plan_entry(tmp_path)
    assert entry["disposition"] == "accepted"
    assert entry["plan"] == plan  # verbatim, not a re-serialisation of the parsed model
    assert entry["reasons"] == []
    assert [i["index"] for i in entry["intents"]] == [0]


def test_an_idle_tick_reads_no_gate_inside_the_refresh_period_and_one_per_period_past_it(tmp_path):
    """The cheap-lstat claim, bounded: with no plan file there is no gate evaluation and no venue
    read inside the refresh period, then one per period -- the tick a plan runs on evaluates anyway.
    The plan-file half is what stops this passing vacuously against an executor that never
    evaluates anything."""
    gate = CountingGate()
    ex = _executor(tmp_path, gate=gate)

    ex.on_timer(NOW)
    ex.on_timer(NOW + timedelta(seconds=55))
    assert gate.calls == 0
    ex.on_timer(NOW + timedelta(seconds=60))
    ex.on_timer(NOW + timedelta(seconds=65))
    assert gate.calls == 1
    ex.on_timer(NOW + timedelta(seconds=120))
    assert gate.calls == 2

    _drop_plan(tmp_path, _plan_dict(created_at=NOW + timedelta(seconds=120)))
    ex.on_timer(NOW + timedelta(seconds=125))
    assert gate.calls > 2


def test_a_kill_file_removed_on_an_idle_engine_is_republished_within_the_refresh_period(tmp_path):
    """Drill D's shape: the boot publishes the switch as tripped and the file goes with no intent
    live. The idle tick re-evaluates the gate once a minute and the publish hook --
    `_ExecGauges.update` in production -- sees the file gone within it, with `heartbeat` False, so
    the staleness rule's series stays the boundary path's; the refresh journals nothing."""
    published = []
    set_executor_hooks(
        publish_verdict=lambda verdict, *, evaluated_at, heartbeat: published.append((evaluated_at, verdict, heartbeat))
    )
    ex = _executor(tmp_path, gate=_gate(tmp_path, GateLevel.NONE))  # the kill file stands at the boot

    ex.on_timer(NOW)
    _kill_file(tmp_path).unlink()
    ex.on_timer(NOW + timedelta(seconds=5))
    assert published == []
    ex.on_timer(NOW + timedelta(seconds=60))

    assert [(at, v.level, v.inputs["kill_file"], hb) for at, v, hb in published] == [
        (NOW + timedelta(seconds=60), GateLevel.FULL, False, False)
    ]
    assert not (tmp_path / "journal").exists()


# --- the gate refusals --------------------------------------------------------------------------


def test_the_kill_file_refuses_the_submission_and_no_order_reaches_the_client(tmp_path):
    client = StubClient()
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.NONE))
    _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)
    ex.on_quote(_quote())

    assert client.submitted == []
    assert client.subscribed == []
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "refused"
    assert "kill_switch" in intent["reasons"]
    assert metrics.orders == ["refused"]


def test_a_kill_file_landing_after_the_intent_started_still_refuses_at_the_submit(tmp_path):
    """The taken-never-held property, constructed: the gate reads FULL when the intent starts and
    subscribes, and the kill file lands in the window before the quote arrives. `_submit` evaluates
    for itself, so the order is refused -- an executor carrying the start-time verdict forward, or
    accepting one as a parameter, would submit here."""
    client = StubClient()
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)
    assert client.subscribed == ["BTC/EUR.KRAKEN"]

    (exec_dir(tmp_path) / KILL_FILE).touch()
    ex.on_quote(_quote())

    assert client.submitted == []
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "refused"
    assert "kill_switch" in intent["reasons"]


@pytest.mark.parametrize(
    ("failed_asks", "canceled", "outcomes"),
    [
        pytest.param(1, [], ["pending", "pending"], id="one-failed-ask"),
        pytest.param(2, ["O-1"], ["revoked", "refused"], id="both-asks-failed"),
    ],
)
def test_one_failed_status_ask_leaves_the_order_resting_and_two_revoke_it(tmp_path, monkeypatch, failed_asks, canceled, outcomes):
    """The order is accepted and quoted, so neither `no_venue_acknowledgement` nor `quote_silence` can be what cancels it."""
    monkeypatch.setattr(execgate_module, "_RETRY_PAUSE_SECONDS", 0.0, raising=False)
    asked = []

    def reader(*, now, opener=None):
        asked.append(now)
        failed = 1 < len(asked) <= 1 + failed_asks
        return VenueStatus(status="unreachable" if failed else "online", ok=not failed, observed_at=now)

    _gate(tmp_path)  # every control file permissive
    clock, client = _Clock(), StubClient()
    gate = ExecutionGate(armed_in_config=True, state_dir=tmp_path, venue_reader=reader)
    ex = _executor(tmp_path, client=client, gate=gate, clock=clock)
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)]))
    ex.on_timer(clock.now)
    ex.on_quote(_quote())
    ex.on_order_event(_accepted("O-1"))

    clock.now += timedelta(seconds=35)  # past the snapshot's 30 s
    ex.on_quote(_quote())
    ex.on_timer(clock.now)

    assert [str(order_id) for order_id in client.canceled] == canceled
    assert len(asked) == 3
    if canceled:
        ex.on_order_event(_canceled("O-1"))
        assert _intent_entry(tmp_path, 0)["reasons"] == ["venue_not_online"]
    assert [_intent_outcome(tmp_path, index) for index in (0, 1)] == outcomes


def test_reduce_only_refuses_an_open_intent(tmp_path):
    client = StubClient()
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))
    _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)

    assert client.submitted == [] and client.subscribed == []
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "refused"
    assert "restart_hold" in intent["reasons"]


def test_reduce_only_permits_a_close_intent(tmp_path):
    """The other half of the level rule: a `_level_permits` that refused everything at REDUCE_ONLY
    would pass the test above. Both the 0.001 qty and the venue's balance are load-bearing -- a larger
    qty is refused by the plan cap and a missing balance by the disposal classification (spec 00090
    D10), either of which greens this test for the wrong reason."""
    client = StubClient()
    ex = _executor(
        tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_holdings=_VenueHoldings({"BTC/EUR": 0.002})
    )
    _drop_plan(
        tmp_path, _plan_dict(intents=[{"symbol": "BTC/EUR", "side": "sell", "action": "close", "mode": "execute", "qty": 0.001}])
    )

    ex.on_timer(NOW)
    ex.on_quote(_quote())

    assert client.subscribed == ["BTC/EUR.KRAKEN"]
    assert len(client.submitted) == 1


# --- the ledger write-ahead ---------------------------------------------------------------------


def test_a_failing_ledger_write_refuses_the_submission_and_the_client_is_never_called(tmp_path, monkeypatch):
    """The write-ahead precondition, constructed: `append_submitted_row` raises, so no order may
    exist. Asserts WHICH refusal fired -- the ledger one, not the gate's."""

    def _raise(*args, **kwargs):
        raise OSError("read-only file system")

    client = StubClient()
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)
    monkeypatch.setattr(executor_module, "append_submitted_row", _raise)
    ex.on_quote(_quote())

    assert client.submitted == []
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "refused"
    assert intent["reasons"] == ["exec ledger write failed"]
    assert metrics.orders == ["refused"]


def test_a_raising_submit_marks_the_row_ambiguous_and_leaves_it_in_the_re_attach_set(tmp_path):
    """The transport failing AFTER the write-ahead row is the case the row exists for: the process
    cannot know whether the venue got it, so the row says `ambiguous` -- the honest state, and an
    OPEN one, so re-attach still finds a possibly-live order. Never `refused`, which would claim no
    order exists, and never propagated."""
    client = StubClient(submit_raises=RuntimeError("connection reset"))
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)
    ex.on_quote(_quote())

    assert len(client.submitted) == 1  # exactly one -- a retry wrapped around submit_order is banned
    row = _record(tmp_path)["submitted"][0]
    assert row["state"] == "ambiguous"
    assert [r["client_order_id"] for _, r in open_submitted_rows(tmp_path / "journal", NOW)] == ["O-1"]
    assert _intent_entry(tmp_path, 0)["outcome"] == "ambiguous"


def test_an_ambiguous_submit_drops_the_rest_of_the_plan(tmp_path):
    """Owner ruling: an ambiguous outcome stops the plan -- the order may be live, so the position
    and free balance every LATER intent was authorized against are unknown. The remaining intents are
    journaled naming the ambiguous predecessor."""
    client = StubClient(submit_raises=RuntimeError("connection reset"))
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)]))

    ex.on_timer(NOW)
    ex.on_quote(_quote())
    ex.on_timer(NOW + timedelta(seconds=5))  # the tick that would otherwise start intent 1

    assert len(client.submitted) == 1
    assert client.subscribed == ["BTC/EUR.KRAKEN"]  # intent 1 never even subscribed
    assert _intent_entry(tmp_path, 0)["outcome"] == "ambiguous"
    second = _intent_entry(tmp_path, 1)
    assert second["outcome"] == "refused"
    assert any("ambiguous" in r for r in second["reasons"])
    # The ambiguous intent's row says so, and `ambiguous` is an OPEN state -- re-attach still sees
    # a possibly-live order.
    assert _record(tmp_path)["submitted"][0]["state"] == "ambiguous"


def test_a_failing_plan_journal_leaves_the_file_and_runs_nothing(tmp_path, monkeypatch):
    """Journal first, delete second, run third. A plan that cannot be journaled is neither deleted
    nor run -- the next tick re-picks the file, and only a working ledger ever lets it through."""

    def _raise(*args, **kwargs):
        raise OSError("read-only file system")

    client = StubClient()
    ex = _executor(tmp_path, client=client)
    path = _drop_plan(tmp_path, _plan_dict())
    monkeypatch.setattr(executor_module, "append_plan_entry", _raise)

    ex.on_timer(NOW)

    assert path.exists()
    assert client.subscribed == [] and client.submitted == []


# --- venue truth --------------------------------------------------------------------------------


def test_a_raising_venue_read_refuses_the_plan_with_no_subscribe_and_no_submit(tmp_path):
    client = StubClient(StubCache(raises=True))
    ex = _executor(tmp_path, client=client)
    path = _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)

    assert client.subscribed == [] and client.submitted == []
    entry = _plan_entry(tmp_path)
    assert entry["disposition"] == "refused"
    assert entry["reasons"] == ["no venue truth"]
    assert not path.exists()


def test_a_raising_own_position_read_refuses_the_intent_with_no_subscribe_and_no_submit(tmp_path):
    """`_start_intent` guards its two Cache reads separately and this cache refuses exactly the
    strategy-scoped one: `StubCache(raises=True)` fails `instrument()`, which the FIRST guard
    catches, leaving the second unreachable.

    Unguarded, the exception leaves `_active` unarmed and `_index` unadvanced -- the plan neither
    refused nor progressed -- and a raise after the subscribe would leak the quote subscription until
    restart."""

    class _OwnPositionUnreadable(StubCache):
        def positions_open(self, *, instrument_id=None, strategy_id=None, **kwargs):
            if strategy_id is not None:
                raise RuntimeError("strategy-scoped position read failed")
            return super().positions_open(instrument_id=instrument_id, strategy_id=strategy_id, **kwargs)

    client = StubClient(_OwnPositionUnreadable())
    ex = _executor(tmp_path, client=client)
    path = _drop_plan(tmp_path, _plan_dict())

    with _executor_errors(logging.WARNING) as records:
        ex.on_timer(NOW)

    assert client.subscribed == [] and client.submitted == []
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "refused"
    assert intent["reasons"] == ["no venue truth"]
    assert not path.exists()
    # Both guards journal the same reason, so without this the fixture could silently regress to
    # exercising the FIRST one -- if `venue_state_from_cache` ever passed a strategy_id, this test
    # would go on passing while the guard under test went unreached again.
    assert any("own position unreadable" in r.getMessage() for r in records), (
        "the venue-truth guard refused this, not the own-position guard the test exists for"
    )


def test_an_intent_symbol_absent_from_venue_truth_is_refused(tmp_path, monkeypatch):
    """A venue state that parsed and balanced but carries no entry for the intent's symbol. Without
    the guard this is a KeyError/AttributeError at a submission site, which has no safe direction."""
    client = StubClient()
    ex = _executor(tmp_path, client=client)

    def _stateless(cache, *, clock, listed):
        return VenueState(snapshot_at=clock(), instruments={}, positions={}, balances={"ZEUR": 1000.0})

    monkeypatch.setattr(executor_module, "venue_state_from_cache", _stateless)
    _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)

    assert client.subscribed == [] and client.submitted == []
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "refused"
    assert intent["reasons"] == ["BTC/EUR is absent from venue truth"]


# --- the per-intent dedup belt ------------------------------------------------------------------


def test_a_restored_plan_whose_intent_already_submitted_is_refused_at_the_plan_wall(tmp_path):
    """The realistic restart: the plan file is restored after intent 0 already reached the venue.
    `ledgered_plan_ids` unions plan entries AND submitted rows' plan_ids, so the outer wall stops
    it before any intent starts -- no resubmission across a restart."""
    client = StubClient()
    first = _executor(tmp_path, client=client)
    plan = _plan_dict(intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)])
    _drop_plan(tmp_path, plan)
    first.on_timer(NOW)
    first.on_quote(_quote())
    assert len(client.submitted) == 1

    restored = StubClient()
    second = _executor(tmp_path, client=restored)
    _drop_plan(tmp_path, plan)
    second.on_timer(NOW)

    assert restored.submitted == [] and restored.subscribed == []
    assert _record(tmp_path)["plans"][-1]["reasons"] == ["plan_id already ledgered"]


def test_the_per_intent_belt_skips_a_ledgered_intent_and_starts_the_next(tmp_path):
    """The inner belt, reached the only way it can be: the plan wall above fires first for any
    restored FILE, so the belt is proved against a resumed plan whose intent 0 carries a REAL
    submitted row written by the real `_submit` path. A crash loses the in-memory queue, not the
    row -- so the belt must never resubmit index 0."""
    client = StubClient()
    first = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)]))
    first.on_timer(NOW)
    first.on_quote(_quote())
    assert len(client.submitted) == 1

    resumed_client = StubClient()
    resumed = _executor(tmp_path, client=resumed_client)
    resumed._plan = first._plan
    resumed._plan_cycle_ts = first._plan_cycle_ts
    resumed._index = 0

    resumed.on_timer(NOW)

    assert _intent_entry(tmp_path, 0)["outcome"] == "already_ledgered"
    assert resumed_client.submitted == []
    assert resumed_client.subscribed == ["ETH/EUR.KRAKEN"]


# --- sizing and the quote deadline ---------------------------------------------------------------


def test_a_below_minimum_sizing_refuses_the_intent(tmp_path):
    instruments = _all_instruments(**{INSTRUMENT_IDS["BTC/EUR"]: _fake_instrument(INSTRUMENT_IDS["BTC/EUR"], ordermin=1.0)})
    client = StubClient(StubCache(instruments=instruments))
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)
    ex.on_quote(_quote())

    assert client.submitted == []
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "refused"
    assert any("ordermin" in r for r in intent["reasons"])


def test_no_quote_inside_the_wait_refuses_the_intent(tmp_path):
    client = StubClient()
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)
    assert client.subscribed == ["BTC/EUR.KRAKEN"]
    ex.on_timer(NOW + timedelta(seconds=31))

    assert client.submitted == []
    assert client.unsubscribed == ["BTC/EUR.KRAKEN"]
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "refused"
    assert any("no quote" in r for r in intent["reasons"])


def test_an_intent_subscribes_its_pairs_book_at_depth_100_beside_its_quotes_and_releases_both(tmp_path):
    client = StubClient()
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)
    assert (client.subscribed, client.book_subscribed) == (["BTC/EUR.KRAKEN"], [("BTC/EUR.KRAKEN", BookType.L2_MBP, 100)])
    ex.on_timer(NOW + timedelta(seconds=31))

    assert (client.unsubscribed, client.book_unsubscribed) == (["BTC/EUR.KRAKEN"], ["BTC/EUR.KRAKEN"])


def test_a_quote_release_that_raises_leaves_the_books_release_standing(tmp_path, monkeypatch):
    client = StubClient()

    def refuse(instrument_id):
        raise RuntimeError("the data engine refused the unsubscribe")

    monkeypatch.setattr(client, "unsubscribe_quotes", refuse)
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)
    ex.on_timer(NOW + timedelta(seconds=31))

    assert client.book_unsubscribed == ["BTC/EUR.KRAKEN"]
    assert _intent_outcome(tmp_path) == "refused"


def test_a_kill_trip_mid_intent_releases_the_pairs_book_with_its_quotes(tmp_path, kill_trip_expected):
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_event(OrderAccepted, client_order_id=client.last_order_id))
    assert client.book_subscribed == [("BTC/EUR.KRAKEN", BookType.L2_MBP, 100)]

    ex.on_order_event(_fill("O-unknown", 0.001))

    assert "no open order record" in _kill_file(tmp_path).read_text()
    assert (client.unsubscribed, client.book_unsubscribed) == (["BTC/EUR.KRAKEN"], ["BTC/EUR.KRAKEN"])


def test_an_ambiguous_submit_releases_the_pairs_book_with_its_quotes(tmp_path):
    client = StubClient(submit_raises=RuntimeError("connection reset"))
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)
    assert client.book_subscribed == [("BTC/EUR.KRAKEN", BookType.L2_MBP, 100)]
    ex.on_quote(_quote())

    intent = _intent_entry(tmp_path, 0)
    assert (intent["outcome"], intent["reasons"]) == ("ambiguous", ["submit raised -- venue outcome unknown"])
    assert (client.unsubscribed, client.book_unsubscribed) == (["BTC/EUR.KRAKEN"], ["BTC/EUR.KRAKEN"])


# --- the telemetry hooks -------------------------------------------------------------------------


def test_the_verdict_hook_sees_every_evaluation_and_a_raising_hook_never_stops_a_submission(tmp_path):
    seen = []

    def _publish(verdict, *, evaluated_at, heartbeat):
        seen.append((verdict.level, evaluated_at, heartbeat))
        raise RuntimeError("gauge registry is gone")

    metrics = RecordingMetrics()
    set_executor_hooks(publish_verdict=_publish, metrics=metrics)
    client = StubClient()
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)
    ex.on_quote(_quote())

    assert len(client.submitted) == 1
    assert seen and all(level == GateLevel.FULL and heartbeat for level, _, heartbeat in seen)  # a plan's evaluations stamp it
    assert metrics.orders == ["submitted"]


# --- D10: the reduce-only classification ----------------------------------------------------------


def test_a_margin_closer_is_sized_from_the_live_position_and_carries_the_venue_flag(tmp_path):
    """The plan's 90 EUR would be 0.003 at the fixture ask; the position is 0.001. Sizing from the
    Cache's live position is what makes an over-|held| closer unconstructible rather than merely
    refused -- so the assertion is on the QUANTITY, not on the submission happening. The venue's own
    `reduce_only` flag rides too, so the venue enforces the same bound this process just computed."""
    client = StubClient(StubCache(positions=_held(**{"BTC/EUR": 0.001})))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(side="sell", action="close", notional_eur=90.0, leverage=2)]))

    ex.on_timer(NOW)
    ex.on_quote(_quote())

    assert len(client.submitted) == 1
    order, params = client.submitted[0]
    assert order.quantity == 0.001  # abs(held) -- NOT 90 EUR / 30001, which is 0.00299
    assert order.reduce_only is True
    assert params == {"leverage": 2}
    assert _record(tmp_path)["submitted"][0]["order"]["reduce_only"] is True


@pytest.mark.parametrize(
    "signed_qty, reason",
    [
        (-0.001, "side does not reduce the position"),  # a sell against a SHORT would double it
        (0.0, "no position to close"),
    ],
)
def test_a_margin_closer_that_does_not_reduce_is_refused(tmp_path, signed_qty, reason):
    client = StubClient(StubCache(positions=_held(**{"BTC/EUR": signed_qty})))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(side="sell", action="close", notional_eur=30.0, leverage=2)]))

    ex.on_timer(NOW)
    ex.on_quote(_quote())

    assert client.submitted == [] and client.subscribed == []
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "refused"
    assert intent["reasons"] == [reason]  # WHICH branch refused, not merely that one did


def test_the_venues_balance_refutes_a_disposal_larger_than_itself(tmp_path):
    """The refutation half of D10: a POSITIVE balance smaller than the signed qty is the venue's
    balance contradicting the plan, and a contradiction refuses."""
    client = StubClient()
    ex = _executor(tmp_path, client=client, venue_holdings=_VenueHoldings({"BTC/EUR": 0.0005}))
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(side="sell", action="close", notional_eur=None, qty=0.0006)]))

    ex.on_timer(NOW)
    ex.on_quote(_quote())

    assert client.submitted == [] and client.subscribed == []
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "refused"
    assert intent["reasons"] == ["the venue's balance refutes the signed qty"]


def test_a_disposal_within_the_venues_balance_submits_a_plain_spot_sell(tmp_path):
    """No venue-side `reduce_only` on a spot order -- Kraken's flag is a margin concept, so the
    executor-side quantity bound plus the venue's insufficient-funds rejection is the whole guard."""
    client = StubClient()
    ex = _executor(tmp_path, client=client, venue_holdings=_VenueHoldings({"BTC/EUR": 0.0005}))
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(side="sell", action="close", notional_eur=None, qty=0.0004)]))

    ex.on_timer(NOW)
    ex.on_quote(_quote())

    assert len(client.submitted) == 1
    order, params = client.submitted[0]
    assert order.quantity == 0.0004
    assert order.order_side == OrderSide.SELL
    assert not hasattr(order, "reduce_only")  # never passed to the factory at all
    assert params is None  # spot: no leverage param
    assert _record(tmp_path)["submitted"][0]["order"]["reduce_only"] is False


@pytest.mark.parametrize(
    "qty, held, submits",
    [
        (0.0004, {"BTC/EUR": 0.0005}, True),
        (0.0006, {"BTC/EUR": 0.0005}, False),  # the full qty <= balance bound, not merely refutation
        (0.0004, {}, False),  # absent reads 0.0
    ],
)
def test_the_post_restart_disposal_takes_the_full_balance_bound(tmp_path, qty, held, submits):
    """At `reduce_only`, the restart hold's level, the whole `qty <= balance` bound applies over the
    venue's balance, in both directions."""
    client = StubClient()
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_holdings=_VenueHoldings(held))
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(side="sell", action="close", notional_eur=None, qty=qty)]))

    ex.on_timer(NOW)
    ex.on_quote(_quote())

    if submits:
        assert len(client.submitted) == 1
        assert not hasattr(client.submitted[0][0], "reduce_only")  # still no venue-side flag
        return
    assert client.submitted == [] and client.subscribed == []
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "refused"
    assert intent["reasons"] == ["the venue's balance does not cover the signed qty"]


def test_a_spot_close_that_is_not_a_sell_is_refused(tmp_path):
    """A `close` that BUYS spot grows exposure whatever it is labelled -- the classification judges
    the order, never the label."""
    client = StubClient()
    ex = _executor(tmp_path, client=client, venue_holdings=_VenueHoldings({"BTC/EUR": 0.002}))
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(side="buy", action="close", notional_eur=None, qty=0.0004)]))

    ex.on_timer(NOW)
    ex.on_quote(_quote())

    assert client.submitted == [] and client.subscribed == []
    assert _intent_entry(tmp_path, 0)["reasons"] == ["a spot close must be a sell"]


def test_a_spot_close_without_an_explicit_qty_is_refused(tmp_path):
    """Neither closer shape: no leverage to size against a position, no `qty` for the venue's balance to
    bound. Nothing here is a reducer this process can vouch for, so it refuses."""
    client = StubClient()
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(side="sell", action="close", notional_eur=30.0)]))

    ex.on_timer(NOW)
    ex.on_quote(_quote())

    assert client.submitted == [] and client.subscribed == []
    assert _intent_entry(tmp_path, 0)["reasons"] == ["a spot close needs an explicit qty"]


def test_a_dust_balance_under_ordermin_reads_as_absent_in_both_arms():
    close = ProbeIntent(symbol="BTC/EUR", side="sell", action="close", mode="execute", notional_eur=None, qty=0.001, leverage=None)
    full = executor_module._classify_spot_close(close, balances={"BTC": 1e-08}, level=GateLevel.FULL, ordermin=5e-05)
    held = executor_module._classify_spot_close(close, balances={"BTC": 1e-08}, level=GateLevel.REDUCE_ONLY, ordermin=5e-05)
    assert full.refusal is None and full.qty == 0.001
    assert held.refusal == "the venue's balance does not cover the signed qty"


def test_a_balance_at_exactly_ordermin_is_no_dust_and_covers_its_sale_at_reduce_only():
    close = ProbeIntent(symbol="BTC/EUR", side="sell", action="close", mode="execute", notional_eur=None, qty=5e-05, leverage=None)
    held = executor_module._classify_spot_close(close, balances={"BTC": 5e-05}, level=GateLevel.REDUCE_ONLY, ordermin=5e-05)
    assert held.refusal is None and held.qty == 5e-05


def test_a_venue_balance_that_will_not_read_refuses_the_disposal_with_its_own_reason(tmp_path):
    client = StubClient()
    book = executor_module.VenueBook(held={}, balances={"BTC": "x"}, earn={}, eur_total=0.0, eur_free=0.0, read_at=NOW)
    ex = _executor(tmp_path, client=client, venue_holdings=lambda: book)
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(symbol="BTC/EUR", side="sell", action="close", notional_eur=None, qty=0.001)]))
    ex.on_timer(NOW)
    ex.on_quote(_quote())
    assert client.submitted == [] and _intent_entry(tmp_path, 0)["reasons"] == ["the venue's balance could not be read"]


def test_the_disposal_is_bounded_by_the_venues_book_and_not_by_the_record_it_refused_under(tmp_path):
    _venue_record(tmp_path, balances={"XXBT": 0.0005})
    ex, client, clock = _resting_executor(
        tmp_path,
        intents=[_intent(symbol="BTC/EUR", side="sell", action="close", notional_eur=None, qty=0.001)],
        client=StubClient(StubCache(balances={"ZEUR": 1000.0, "XXBT": 0.0005})),  # the stored account, the record's source
        venue_holdings=_VenueHoldings({"BTC/EUR": 0.001}),
    )
    assert len(client.submitted) == 1 and client.submitted[0][0].order_side == OrderSide.SELL


def test_a_process_that_has_read_no_book_refuses_the_disposal(tmp_path):
    client = StubClient()
    ex = _executor(tmp_path, client=client, venue_holdings=_VenueHoldings(raises=RuntimeError("down")))
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(symbol="BTC/EUR", side="sell", action="close", notional_eur=None, qty=0.001)]))
    ex.on_timer(NOW)
    ex.on_quote(_quote())
    assert client.submitted == [] and _intent_outcome(tmp_path) == "refused"
    assert _intent_entry(tmp_path, 0)["reasons"] == [executor_module._BALANCES_UNREAD]


def test_a_process_that_has_read_no_book_refuses_an_opening_plan_with_the_same_sentence(tmp_path):
    client = StubClient()
    ex = _executor(
        tmp_path, client=client, config=_cache_config(tmp_path), venue_holdings=_VenueHoldings(raises=RuntimeError("down"))
    )
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(symbol="BTC/EUR", side="buy", action="open", notional_eur=20.0)]))
    ex.on_timer(NOW)
    assert client.submitted == [] and _plan_entry(tmp_path)["reasons"] == [f"intent 0: {executor_module._BALANCES_UNREAD}"]


# --- the executor's own holds, folded into the verdict it publishes -------------------------------


def _verdict(*, level):
    return GateVerdict(
        level=level,
        reasons=(),
        inputs={"armed_in_config": True, "arm_file": True, "kill_file": False, "restart_hold": False, "venue_status": "online"},
    )


def _unreconciled_executor(tmp_path):
    _submitted_row(tmp_path, "O-open", reduce_only=True, when=NOW - timedelta(hours=4), venue_order_id=_TXID)
    ex = _executor(tmp_path, venue_orders=_VenueOrders(raises=RuntimeError("down")))
    with _executor_errors(level=logging.CRITICAL):
        ex.on_timer(NOW)
    return ex


def test_an_unread_startup_reconciliation_reads_none_with_its_reason_in_the_published_verdict(tmp_path):
    metrics = RecordingMetrics()
    set_executor_hooks(publish_verdict=lambda verdict, **_: metrics.verdicts.append(verdict), metrics=metrics)
    ex = _unreconciled_executor(tmp_path)
    verdict = ex._evaluate(NOW)
    assert verdict.level == GateLevel.NONE and verdict.reasons[-1] == "reconciliation_unread"
    assert verdict.inputs["reconciliation_unread"] is True and metrics.verdicts[-1] is verdict


def test_the_boundary_re_journals_the_folded_verdict_over_the_sinks_bare_one(tmp_path):
    ex = _unreconciled_executor(tmp_path)
    write_exec_record(ex._journal_dir, _boundary(NOW), _verdict(level=GateLevel.FULL), evaluated_at=NOW)
    ex.on_boundary(_boundary(NOW))
    doc = read_exec_record(exec_record_path(ex._journal_dir, _boundary(NOW)))
    assert doc["level"] == "none" and "reconciliation_unread" in doc["reasons"]


def test_the_boundary_re_journal_publishes_the_readings_and_leaves_the_heartbeat_a_failed_sink_write_froze(tmp_path, monkeypatch):
    registry = CollectorRegistry()
    gauges = _ExecGauges(registry)
    gate = _gate(tmp_path)
    sink = _make_exec_sink(gate, tmp_path / "journal", None, gauges, None)
    earlier = NOW - timedelta(hours=4)
    sink(SimpleNamespace(cycle_ts=earlier), earlier, 1.0)
    set_executor_hooks(publish_verdict=gauges.update)
    ex = _executor(tmp_path, gate=gate)

    def _raise(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr("cli.engine.command.write_exec_record", _raise)
    with pytest.raises(OSError):
        sink(SimpleNamespace(cycle_ts=_boundary(NOW)), NOW, 1.0)
    _kill_file(tmp_path).touch()  # what the re-journal's publish must carry, so it is read by value
    ex.on_boundary(_boundary(NOW))

    assert registry.get_sample_value("zcrypto_exec_kill_tripped") == 1
    assert registry.get_sample_value("zcrypto_exec_last_evaluation_timestamp_seconds") == earlier.timestamp()


def test_the_boundary_sink_leaves_the_gate_level_to_the_executors_folded_verdict(tmp_path):
    registry = CollectorRegistry()
    gauges = _ExecGauges(registry)
    set_executor_hooks(publish_verdict=gauges.update)
    ex = _unreconciled_executor(tmp_path)
    ex._evaluate(NOW)
    assert ex._gate.evaluate(NOW).level == GateLevel.FULL
    assert registry.get_sample_value("zcrypto_exec_gate_level") == 0

    sink = _make_exec_sink(ex._gate, ex._journal_dir, None, gauges, None)
    later = NOW + timedelta(seconds=5)
    sink(SimpleNamespace(cycle_ts=_boundary(NOW)), later, 1.0)

    assert registry.get_sample_value("zcrypto_exec_gate_level") == 0
    assert registry.get_sample_value("zcrypto_exec_armed") == 1
    assert registry.get_sample_value("zcrypto_exec_last_evaluation_timestamp_seconds") == later.timestamp()
    assert read_exec_record(exec_record_path(ex._journal_dir, _boundary(NOW)))["level"] == "full"
    ex.on_boundary(_boundary(NOW))
    assert registry.get_sample_value("zcrypto_exec_gate_level") == 0
    assert read_exec_record(exec_record_path(ex._journal_dir, _boundary(NOW)))["level"] == "none"


def test_on_boundary_publishes_a_hold_that_appeared_between_plans_over_the_full_level_the_gauge_held(tmp_path):
    registry = CollectorRegistry()
    gauges = _ExecGauges(registry)
    set_executor_hooks(publish_verdict=gauges.update)
    ex = _executor(tmp_path)
    ex._evaluate(NOW)
    assert registry.get_sample_value("zcrypto_exec_gate_level") == 2

    ex._frozen = True
    ex.on_boundary(_boundary(NOW))

    assert registry.get_sample_value("zcrypto_exec_gate_level") == 0
    assert read_exec_record(exec_record_path(ex._journal_dir, _boundary(NOW)))["level"] == "none"


def test_a_day_loss_hold_on_a_level_already_none_leaves_it_none(tmp_path):
    ex = _unreconciled_executor(tmp_path)
    ex._day_loss_hold = True
    verdict = ex._evaluate(NOW)
    assert verdict.level == GateLevel.NONE and verdict.reasons[-2:] == ("reconciliation_unread", "daily_loss_hold")
