"""`ProbeExecutor`'s order events and the fill metrics they feed, the two measurements of an order against a real engine
among them, and `_reconcile_terminal` scoped to this engine's own position.

Its tests reach `cli/config.py`, `cli/engine/command.py`, `cli/engine/execledger.py`, `cli/engine/journal.py` and
`cli/engine/venue.py` through `tests/engine_executor_builders.py` and the doubles of `tests/test_engine_executor.py`;
each is named here so `infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import logging
from datetime import timedelta

import pytest
from nautilus_trader.model import (
    Currency,
    InstrumentId,
    LiquiditySide,
    Money,
    OrderAccepted,
    OrderSide,
    OrderStatus,
    QuoteTick,
    StrategyId,
    TraderId,
    VenueOrderId,
)
from test_engine_executor import NOW, RecordingMetrics, StubCache, StubClient, _real_instrument

import cli.engine.executor as executor_module
from cli.engine.execgate import KILL_FILE, exec_dir
from cli.engine.executor import set_executor_hooks
from cli.engine.instruments import INSTRUMENT_IDS
from cli.engine.probeplan import ProbeIntent
from cli.engine.venuestate import InstrumentConstraints
from tests.engine_executor_builders import (
    _TXID,
    _accepted,
    _advance_with_quotes,
    _boundary,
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
    _plan_dict,
    _quote,
    _record,
    _rejected,
    _resting_executor,
    _submitted_row,
)

# One case per liquidity side the venue can report: (member, row value, metric label). The expected
# renderings are written out rather than read back off the member -- an expectation derived from the
# enum would agree with whatever the emit site produced, including a number. Completeness against
# the enum is asserted in the test that consumes this.
_LIQUIDITY_CASES = (
    (LiquiditySide.MAKER, "MAKER", "maker"),
    (LiquiditySide.TAKER, "TAKER", "taker"),
    (LiquiditySide.NO_LIQUIDITY_SIDE, "NO_LIQUIDITY_SIDE", "no_liquidity_side"),
)


def _cache_reads_at_dispatch() -> dict:
    """Run a real order through a real engine and read the Cache from inside the strategy's own event
    handler, at the instant each event is dispatched. A REAL `BacktestEngine` is the only construction
    that can answer this: its ExecutionEngine, Portfolio and Cache are compiled, so there is no source
    to read the ordering off. Two orders: one crosses and fills, one rests and is canceled.

    The readings are RECORDED and asserted by the caller, never here -- the library swallows a raising
    handler, so an assertion inside one is invisible and its test passes green."""
    from nautilus_trader.backtest import BacktestEngine, BacktestEngineConfig
    from nautilus_trader.execution import MakerTakerFeeModel
    from nautilus_trader.model import AccountType, OmsType, Venue
    from nautilus_trader.trading import Strategy

    venue = Venue("KRAKEN")
    instrument_id = InstrumentId.from_str(INSTRUMENT_IDS["BTC/EUR"])
    instrument = _real_instrument("BTC/EUR")
    readings: dict = {}

    class _Probe(Strategy):
        def __init__(self):
            super().__init__()
            self._ticks = 0
            self._resting = None

        def on_start(self):
            self.subscribe_quotes(instrument_id)

        def on_quote(self, tick):
            self._ticks += 1
            if self._ticks == 1:
                self.submit_order(self._limit(30000.0))  # the market comes to it and it fills
                self._resting = self._limit(1000.0)  # far below: it rests untouched
                self.submit_order(self._resting)
            elif self._ticks == 3:
                self.cancel_order(self._resting.client_order_id)

        def _limit(self, price):
            return self.order_factory.limit(
                instrument_id=instrument_id,
                order_side=OrderSide.BUY,
                quantity=instrument.make_qty(0.001),
                price=instrument.make_price(price),
            )

        def on_order_event(self, event):
            name = type(event).__name__
            if name not in ("OrderFilled", "OrderCanceled"):
                # The event a command emits itself -- `OrderInitialized` at submit, `OrderPendingCancel`
                # at cancel -- is dispatched while this strategy's own command still runs, so `self.cache`
                # raises `Already mutably borrowed` there: the strategy's PyO3 cell is what the command
                # holds, not the Cache (`_pending_cancel_read_at_dispatch` reads it through a handle).
                # Only the venue's own answers are read here.
                return
            order = self.cache.order(event.client_order_id)
            readings[name] = {
                "filled_qty": float(order.filled_qty),
                "status": order.status,
                "in_orders_open": [o.client_order_id for o in self.cache.orders_open(venue=venue)],
                "position": sum(
                    float(p.signed_qty)
                    for p in self.cache.positions_open(instrument_id=instrument_id, strategy_id=self.strategy_id)
                ),
            }

    engine = BacktestEngine(config=BacktestEngineConfig(trader_id=TraderId("PROBE-000")))
    engine.add_venue(
        venue=venue,
        oms_type=OmsType.NETTING,
        account_type=AccountType.CASH,
        base_currency=None,
        starting_balances=[Money(100_000, Currency.from_str("EUR")), Money(10, Currency.from_str("BTC"))],
        fee_model=MakerTakerFeeModel(0, 0),
    )
    engine.add_instrument(instrument)
    engine.add_strategy(_Probe())
    engine.add_data(
        [
            # The sizes are minted through the instrument: a quote whose size precision differs from
            # the instrument's is accepted by the tick type and then matches nothing, so the order
            # rests forever and the run measures an ordering it never reached.
            QuoteTick(
                instrument_id,
                instrument.make_price(bid),
                instrument.make_price(bid + 1.0),
                instrument.make_qty(1.0),
                instrument.make_qty(1.0),
                ts,
                ts,
            )
            for ts, bid in ((1, 30001.0), (2_000_000_000, 29998.0), (3_000_000_000, 29998.0))
        ]
    )
    try:
        engine.run()
    finally:
        engine.dispose()
    return readings


def test_the_cache_already_carries_the_fill_when_the_strategy_handler_sees_it():
    """By the time a handler is dispatched an order event, the Cache has already applied it -- the
    premise `_deliver_fill` is built on and the one `_reconcile_terminal` bets the kill switch on,
    since a Cache that moved AFTER the handler would leave every healthy round trip short by the fill
    it is standing in, and nothing in the stubbed harness could tell the two orderings apart.

    The fixture is not degenerate: the position is 0.0 before the fill and 0.001 after, and the order
    is ACCEPTED before and FILLED after. The cancel half is the same premise for terminal events."""
    readings = _cache_reads_at_dispatch()

    assert set(readings) == {"OrderFilled", "OrderCanceled"}, readings  # the run really produced both

    filled = readings["OrderFilled"]
    assert filled["filled_qty"] == 0.001  # the fill is applied, not pending
    assert filled["status"] == OrderStatus.FILLED
    assert filled["position"] == 0.001  # what `_reconcile_terminal` reads, already moved
    canceled = readings["OrderCanceled"]
    assert canceled["status"] == OrderStatus.CANCELED
    assert canceled["filled_qty"] == 0.0
    assert canceled["in_orders_open"] == []  # a settled order has already left the open index


def _pending_cancel_read_at_dispatch(tmp_path) -> dict:
    """Run the adopt pass's cancel through a real engine: an observer strategy holds a resting order
    under its own id, as `node.py`'s external order observer holds an adopted one, and a second
    strategy, the executor's client, cancels it from a tick. The `OrderPendingCancel` that
    `cancel_order` publishes reaches the observer's handler while the client's own PyO3 cell is still
    held by that command -- the strategy's own cell, not the Cache --
    and a REAL engine is the only construction that reaches it. The executor is built inside the
    observer's `on_start`, where the client is not borrowed, as the node's factory builds it.
    Recorded, never asserted here: the library swallows a raising handler."""
    from nautilus_trader.backtest import BacktestEngine, BacktestEngineConfig
    from nautilus_trader.execution import MakerTakerFeeModel
    from nautilus_trader.model import AccountType, OmsType, StrategyId, Venue
    from nautilus_trader.trading import Strategy, StrategyConfig

    venue = Venue("KRAKEN")
    instrument_id = InstrumentId.from_str(INSTRUMENT_IDS["BTC/EUR"])
    instrument = _real_instrument("BTC/EUR")
    readings: dict = {}

    def _config(tag):
        return StrategyConfig(strategy_id=StrategyId(f"PROBE-{tag}"), order_id_tag=tag)

    class _Canceller(Strategy):
        def __new__(cls):
            return super().__new__(cls, _config("002"))

        def __init__(self):
            super().__init__(config=_config("002"))
            self.target = None
            self.ticks = 0

        def on_start(self):
            self.subscribe_quotes(instrument_id)

        def on_quote(self, tick):
            self.ticks += 1
            if self.ticks == 3 and self.target is not None:
                self.cancel_order(self.target)

    class _Observer(Strategy):
        def __new__(cls, canceller):
            return super().__new__(cls, _config("001"))

        def __init__(self, canceller):
            super().__init__(config=_config("001"))
            self.canceller = canceller
            self.executor = None

        def on_start(self):
            self.executor = _executor(tmp_path, client=self.canceller)
            self.subscribe_quotes(instrument_id)
            order = self.order_factory.limit(
                instrument_id=instrument_id,
                order_side=OrderSide.BUY,
                quantity=instrument.make_qty(0.001),
                price=instrument.make_price(1000.0),  # far below: it rests untouched
            )
            self.submit_order(order)
            self.canceller.target = order.client_order_id

        def on_order_event(self, event):
            if type(event).__name__ != "OrderPendingCancel":
                return
            try:
                self.canceller.cache
                readings["client_cache"] = "readable"
            except RuntimeError as exc:
                readings["client_cache"] = str(exc)
            with _executor_errors(level=logging.WARNING) as records:
                readings["terminal_state"] = self.executor._venue_terminal_state(event)
            readings["warnings"] = [r.getMessage() for r in records]
            readings["status"] = self.cache.order(event.client_order_id).status
            readings["handle_status"] = self.executor._cache.order(event.client_order_id).status

    canceller = _Canceller()
    engine = BacktestEngine(config=BacktestEngineConfig(trader_id=TraderId("PROBE-000")))
    engine.add_venue(
        venue=venue,
        oms_type=OmsType.NETTING,
        account_type=AccountType.CASH,
        base_currency=None,
        starting_balances=[Money(100_000, Currency.from_str("EUR")), Money(10, Currency.from_str("BTC"))],
        fee_model=MakerTakerFeeModel(0, 0),
    )
    engine.add_instrument(instrument)
    engine.add_strategy(_Observer(canceller))
    engine.add_strategy(canceller)
    engine.add_data(
        [
            QuoteTick(
                instrument_id,
                instrument.make_price(bid),
                instrument.make_price(bid + 1.0),
                instrument.make_qty(1.0),
                instrument.make_qty(1.0),
                ts,
                ts,
            )
            for ts, bid in ((1, 30001.0), (2_000_000_000, 29998.0), (3_000_000_000, 29998.0), (4_000_000_000, 29998.0))
        ]
    )
    try:
        engine.run()
    finally:
        engine.dispose()
    return readings


def test_the_pending_cancel_of_an_adopted_order_is_read_through_the_handle_taken_at_construction(tmp_path):
    """The adopt pass's cancel of a matched adopted order dispatches `OrderPendingCancel` inside the
    client's own `cancel_order`, where a read through the client's `cache` raises
    `RuntimeError: Already mutably borrowed`. The borrow is the client's, not the Cache's: the first reading pins
    that the construction reaches it, the second that the Cache is free and a handle not held by the
    command reads PENDING_CANCEL -- the observer's own and the executor's, taken in `on_start` before
    the order existed, alike -- and the third that the executor reads through that handle, answers no
    state, and logs nothing. A wheel that moved the borrow onto the
    Cache turns the second reading red rather than surfacing as a `PanicException` that no
    `except Exception` catches."""
    readings = _pending_cancel_read_at_dispatch(tmp_path)

    assert readings["client_cache"] == "Already mutably borrowed"
    assert (readings["status"], readings["handle_status"]) == (OrderStatus.PENDING_CANCEL, OrderStatus.PENDING_CANCEL)
    assert (readings["terminal_state"], readings["warnings"]) == (None, [])


def test_an_acceptance_then_a_full_fill_closes_the_intent_and_the_next_one_starts(tmp_path):
    client = StubClient()
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)]))

    ex.on_timer(NOW)
    ex.on_quote(_quote())
    ex.on_order_event(_accepted("O-1"))
    assert _record(tmp_path)["submitted"][0]["state"] == "accepted"

    _deliver_fill(ex, client, "O-1", 0.001)
    row = _record(tmp_path)["submitted"][0]
    assert row["state"] == "filled" and row["filled_qty"] == 0.001
    assert _intent_entry(tmp_path, 0)["outcome"] == "filled"

    ex.on_timer(NOW + timedelta(seconds=5))
    assert client.subscribed == ["BTC/EUR.KRAKEN", "ETH/EUR.KRAKEN"]


def test_the_acceptance_and_each_fill_record_the_venue_order_id_in_the_row(tmp_path):
    """The only link from a ledger row to its order once this process is gone: the next process's
    Cache names the order by its txid, never by the id this row is keyed on."""
    client = StubClient()
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict())
    ex.on_timer(NOW)
    ex.on_quote(_quote())

    ex.on_order_event(_event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID)))
    _deliver_fill(ex, client, "O-1", 0.0004, venue_order_id=VenueOrderId(_TXID))

    events = _record(tmp_path)["submitted"][0]["events"]
    assert [(e.get("type") or e.get("event"), e["venue_order_id"]) for e in events] == [("OrderAccepted", _TXID), ("fill", _TXID)]
    assert events[0] == {"type": "OrderAccepted", "at": NOW.isoformat(), "venue_order_id": _TXID}


def test_a_superseded_orders_late_acceptance_records_its_venue_order_id_too(tmp_path):
    """The detached path writes the same record: an acceptance that lands after its order was
    replaced is still the only place that order's txid reaches the ledger."""
    ex, client, clock = _resting_executor(tmp_path, bid=30.0, ask=30.05)
    _advance_with_quotes(ex, client, clock, minutes=0.25, bid=30.0, ask=30.05)  # ticks since O-1 was priced, inside `_ACK_WAIT`
    ex.on_order_event(_canceled("O-1"))  # the venue's own cancel, ahead of the acceptance: repriced at once
    assert client.last_order_id == "O-2"  # O-1 is superseded by its replacement

    ex.on_order_event(_event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID)))

    row = next(r for r in _record(tmp_path)["submitted"] if r["client_order_id"] == "O-1")
    assert row["events"][-1] == {"type": "OrderAccepted", "at": clock.now.isoformat(), "venue_order_id": _TXID}


# --- the fill metrics -----------------------------------------------------------------------------


def test_a_fill_publishes_its_liquidity_side_fee_and_the_position_the_cache_now_holds(tmp_path):
    """The live view of the row the fill just wrote: same event, same numbers. The Cache read is the
    point of the position half -- publishing the executor's own running total instead would report
    what this process THINKS it holds, which is exactly the quantity the reconciliation exists to
    doubt."""
    client = StubClient()
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)
    ex.on_quote(_quote())
    _deliver_fill(ex, client, "O-1", 0.001, fee=0.37, liquidity=LiquiditySide.TAKER)

    assert metrics.fills == [("taker", 0.37)]
    assert metrics.positions == [("BTC/EUR", 0.001)]
    assert metrics.realized == [0.0]  # no realized leg on this position yet -- a None contributes zero


@pytest.mark.parametrize(("side", "row_value", "label"), _LIQUIDITY_CASES, ids=["maker", "taker", "unattributed"])
def test_a_fills_liquidity_side_is_named_not_numbered_in_both_the_row_and_the_metric(tmp_path, side, row_value, label):
    """The whole write-ahead path, driven with a REAL `LiquiditySide` member: a plain-string fake
    would make any rendering the emit site produced look correct.

    A number in the forensic row outlives the probe, and a numeric metric child mints an unadmitted
    series while the pre-registered maker/taker ones read zero -- the board reporting nothing traded
    while money moves. The case list is checked against `LiquiditySide.variants()` first, which is
    the enumeration; the class itself is not iterable."""
    assert {case[1] for case in _LIQUIDITY_CASES} == {member.name for member in LiquiditySide.variants()}
    client = StubClient()
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)
    ex.on_quote(_quote())
    _deliver_fill(ex, client, "O-1", 0.001, liquidity=side)

    fill_events = [e for e in _record(tmp_path)["submitted"][0]["events"] if e.get("event") == "fill"]
    assert [e["liquidity"] for e in fill_events] == [row_value]
    assert metrics.fills == [(label, pytest.approx(0.08))]


def test_an_unrecognisable_liquidity_side_is_recorded_verbatim_rather_than_raised():
    """`_liquidity` sits on the write-ahead path, where a raise costs the fill its row, and it reads
    an attribute off a value arriving from outside this process: a value the enum cannot name is
    recorded verbatim and logged, never dropped. `tracking.py` is where a liquidity outside the
    venue's own names is refused.

    Driven at the function rather than through a fill, because the library will not build the input --
    an `OrderFilled` takes a `LiquiditySide` member and nothing else -- so the branch is reachable
    only from a value no real event can carry."""
    with _executor_errors(logging.WARNING) as records:
        assert executor_module._liquidity("WHO KNOWS") == "WHO KNOWS"

    assert [r.getMessage() for r in records] == [
        "fill carries an unrecognisable liquidity side 'WHO KNOWS' -- recording it verbatim"
    ]


def test_a_non_eur_commission_reaches_the_metric_as_no_fee_at_all(tmp_path):
    """A BTC-denominated commission may never be added to a EUR total. The FILL still counts."""
    client = StubClient()
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)
    ex.on_quote(_quote())
    _deliver_fill(ex, client, "O-1", 0.001, fee=0.00002, fee_code="XXBT")

    assert metrics.fills == [("maker", None)]


def test_the_venues_other_euro_spelling_reaches_the_metric_as_a_euro_fee(tmp_path):
    """`EUR_CODES` carries both spellings and `_fee_eur` reads the constant, not a literal -- the
    fills elsewhere in this file are `EUR`, so a `_fee_eur` narrowed to `== "EUR"` would drop every
    `ZEUR` fee out of the counter with the whole module still green. The counter's VALUE is what is
    read: a fee excluded from a EUR total is `None`, not zero."""
    client = StubClient()
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)
    ex.on_quote(_quote())
    _deliver_fill(ex, client, "O-1", 0.001, fee=0.08, fee_code="ZEUR")

    assert metrics.fills == [("maker", 0.08)]


def test_a_commission_less_fill_still_gets_its_forensic_row_with_a_null_fee(tmp_path):
    """`OrderFilled.commission` is `Money | None`, and reading it bare would raise inside
    `on_order_event`'s blanket except, DROPPING the fill's row after `_on_fill` already credited
    `active.filled` -- a quantity the ledger cannot describe. A null fee is the truthful way to say
    the venue reported none, and the EUR total is untouched by a fee that does not exist."""
    client = StubClient()
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)
    ex.on_quote(_quote())
    _deliver_fill(ex, client, "O-1", 0.001, fee=None)

    row = _record(tmp_path)["submitted"][0]
    assert row["filled_qty"] == 0.001
    fill_events = [e for e in row["events"] if e.get("event") == "fill"]
    assert len(fill_events) == 1, "the fill's row is the thing that must never be dropped"
    assert fill_events[0]["fee"] is None
    assert fill_events[0]["fee_currency"] is None
    assert fill_events[0]["qty"] == 0.001
    assert metrics.fills == [("maker", None)]


def test_realized_pnl_sums_open_and_closed_positions_and_skips_a_non_eur_one(tmp_path):
    """`Position.realized_pnl` is `Money | None`. The None is skipped rather than `float()`-ed, the
    CLOSED positions are summed too (a round trip's PnL lives nowhere else), and a non-EUR position
    is left out rather than added to a EUR total. The round trips close after the executor is built:
    what the Cache holds at construction is the baseline the gauge subtracts."""
    client = StubClient()
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex = _executor(tmp_path, client=client)
    client.cache.close_position("BTC/EUR", Money(-4.5, Currency.from_str("ZEUR")))
    client.cache.close_position("BTC/EUR", Money(1.25, Currency.from_str("EUR")))
    client.cache.close_position("BTC/EUR", Money(9999.0, Currency.from_str("XXBT")))  # never summed into a EUR total
    _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)
    ex.on_quote(_quote())
    _deliver_fill(ex, client, "O-1", 0.001)

    assert metrics.realized == [pytest.approx(-3.25)]


def test_a_raising_fill_metrics_hook_never_costs_the_fill_its_row(tmp_path):
    """Guard-proving: the hook object raises on every call, which is the failure the wrap exists to
    isolate. The ledger row, the intent outcome and the ladder must be untouched -- metrics are
    observation, and observation may never change what this engine does with real money."""

    class _RaisingMetrics:
        def inc_order(self, outcome):
            raise RuntimeError("registry is gone")

        def inc_external(self, disposition):
            raise RuntimeError("registry is gone")

        def inc_fill(self, liquidity, fee_eur):
            raise RuntimeError("registry is gone")

        def set_position(self, symbol, qty):
            raise RuntimeError("registry is gone")

        def set_realized(self, value):
            raise RuntimeError("registry is gone")

    client = StubClient()
    set_executor_hooks(metrics=_RaisingMetrics())
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)
    ex.on_quote(_quote())
    _deliver_fill(ex, client, "O-1", 0.001)

    row = _record(tmp_path)["submitted"][0]
    assert row["state"] == "filled" and row["filled_qty"] == 0.001
    assert _intent_entry(tmp_path, 0)["outcome"] == "filled"


def test_a_late_fill_on_a_superseded_order_is_published_too(tmp_path):
    """The detached path. Its own ledger row is written in exactly the same terms as an in-flight
    one, and its fee is just as real -- counting only in-flight fills would under-report the money
    actually paid while every test stayed green."""
    ex, client, _ = _resting_executor(tmp_path, bid=30.0, ask=30.05)
    ex.on_order_event(_accepted("O-1"))
    ex.on_order_event(_canceled("O-1"))  # the venue's own cancel -> the reprice waits for a tick
    ex.on_quote(_quote(bid=30.0, ask=30.05))
    assert len(client.submitted) == 2

    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    _deliver_fill(ex, client, "O-1", 0.0004, fee=0.05)  # the superseded order fills late

    assert metrics.fills == [("maker", 0.05)]
    assert metrics.positions == [("BTC/EUR", 0.0004)]


def test_a_rejection_closes_the_intent_as_rejected(tmp_path):
    client = StubClient()
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)
    ex.on_quote(_quote())
    ex.on_order_event(_rejected("O-1", "EOrder:Post only order"))

    assert _record(tmp_path)["submitted"][0]["state"] == "rejected"
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "rejected"
    assert intent["reasons"] == ["EOrder:Post only order"]


# --- _reconcile_terminal is scoped to this engine's own position (the operator's hand settle) ----


def _terminal_intent(*, filled, symbol="BTC/EUR", side="buy", position_before=0.0, own_position_before=0.0):
    """An intent already at its terminal exit, carrying only what `_reconcile_terminal` reads."""
    instrument_id = InstrumentId.from_str(INSTRUMENT_IDS[symbol])
    return executor_module._ActiveIntent(
        index=0,
        intent=ProbeIntent(symbol=symbol, side=side, action="open", mode="execute", notional_eur=30.0, qty=None, leverage=None),
        raw_intent={},
        instrument_id=instrument_id,
        constraints=InstrumentConstraints(
            symbol=symbol,
            instrument_id=str(instrument_id),
            ordermin=0.0001,
            costmin=0.5,
            costmin_quote="EUR",
            lot_step=1e-08,
            tick_size=0.1,
        ),
        phase="terminal",
        started_at=NOW,
        quote_deadline=NOW,
        timebox_at=NOW,
        filled=filled,
        position_before=position_before,
        own_position_before=own_position_before,
    )


def test_an_operator_holding_present_at_intent_start_never_reaches_the_terminal_comparison(tmp_path):
    """The CAPTURE end of the scoping, driven through production because the three
    `_reconcile_terminal` tests below never execute `_start_intent`'s own read. The operator is
    already holding when the intent starts and the intent fills exactly what it asked for: an
    instrument-scoped capture would carry the operator's 0.5 into `own_position_before`, the
    strategy-scoped terminal read would exclude it, and the kill switch would latch on a sanctioned
    hand settle."""
    cache = StubCache()
    cache.set_external_position("BTC/EUR", 0.5)
    ex, client, clock = _resting_executor(tmp_path, client=StubClient(cache))
    ex.on_order_event(_accepted(client.last_order_id))

    _deliver_fill(ex, client, client.last_order_id, 0.001)  # moves OUR position, as the venue does

    assert not _kill_file(tmp_path).exists(), (
        "an operator holding that predates the intent entered this engine's own baseline -- the "
        "capture read must be scoped to this strategy, not to the instrument"
    )
    assert _intent_outcome(tmp_path, 0) == "filled"


def test_reconcile_terminal_ignores_a_holding_this_engine_never_ordered(tmp_path):
    """The operator hand-settles on a symbol this engine also trades, while an intent is running:
    spec 00098 D1's scope property says that reaches no trip, no row and no cancel, and an
    instrument-scoped position read breaks it -- the operator's holding lands in the post-terminal
    comparison and latches the kill switch on a sanctioned action."""
    cache = StubCache()
    cache.set_position("BTC/EUR", 0.001)  # exactly what our own fill bought
    cache.set_external_position("BTC/EUR", 0.5)  # the operator's, mid-intent
    ex = _executor(tmp_path, client=StubClient(cache=cache))

    ex._reconcile_terminal(_terminal_intent(filled=0.001))

    assert not (exec_dir(tmp_path) / KILL_FILE).exists(), (
        "a holding this engine never ordered tripped the kill switch -- spec 00098 D1's scope "
        "property says an operator's hand settle reaches no trip"
    )


def test_reconcile_terminal_still_trips_when_our_own_position_diverges(tmp_path, kill_trip_expected):
    """The true positive, without which the scoping fix above could ship as an always-passing guard:
    the same shape with the divergence in THIS engine's own position -- a fill it never saw or one it
    mis-accounted."""
    cache = StubCache()
    cache.set_position("BTC/EUR", 0.002)  # twice what our fills account for
    ex = _executor(tmp_path, client=StubClient(cache=cache))

    ex._reconcile_terminal(_terminal_intent(filled=0.001))

    assert (exec_dir(tmp_path) / KILL_FILE).exists(), "a divergence in this engine's own position must still latch the kill switch"


def test_a_trip_whose_expectation_nets_another_orders_late_fills_names_them_in_its_reason(tmp_path, kill_trip_expected):
    cache = StubCache()
    cache.set_position("BTC/EUR", 0.002)
    ex = _executor(tmp_path, client=StubClient(cache=cache))
    active = _terminal_intent(filled=0.001)
    active.foreign_filled = -0.0005

    ex._reconcile_terminal(active)

    assert _kill_file(tmp_path).read_text().split(" ", 1)[1] == (
        "BTC/EUR holds 0.002 in this engine's own position after intent 0, not the 0.0005 its fills account for, "
        "-0.0005 of it another order's late fills\n"
    )


def test_reconcile_terminal_baselines_against_our_own_holding_not_the_instrument(tmp_path):
    """Scoping the READ alone is not the fix: the baseline has to be scoped too. The operator was
    already holding 0.5 when the intent started, so the instrument-scoped `position_before` and this
    engine's own genuinely disagree, and a fix that narrowed only the post-terminal read would expect
    0.501, see its own 0.001, and trip."""
    cache = StubCache()
    cache.set_position("BTC/EUR", 0.001)
    cache.set_external_position("BTC/EUR", 0.5)
    ex = _executor(tmp_path, client=StubClient(cache=cache))

    ex._reconcile_terminal(_terminal_intent(filled=0.001, position_before=0.5, own_position_before=0.0))

    assert not (exec_dir(tmp_path) / KILL_FILE).exists(), (
        "the post-terminal comparison baselined against the whole instrument -- both ends must be "
        "scoped to this engine's own position or a pre-existing operator holding trips it"
    )


def test_a_late_fill_of_an_earlier_intent_on_the_same_instrument_does_not_trip_the_terminal_reconciliation(tmp_path):
    """Cycle N's sell of BTC/EUR, its row open, fills while cycle N+1's buy of BTC/EUR runs: the
    strategy-scoped position moves by the sell, which is in `actual` and not in the intent's own
    fills. Netted, the terminal reads clean; un-netted it latches the kill file."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(symbol="BTC/EUR", side="buy", notional_eur=30.0)])
    earlier = _submitted_row(
        tmp_path,
        "O-earlier",
        reduce_only=False,
        when=NOW - timedelta(hours=4),
        plan_id="r3-20261109-00",
        symbol="BTC/EUR",
        side="sell",
        qty=0.001,
    )
    ex._attach((_boundary(NOW - timedelta(hours=4)), earlier), "O-earlier", venue_order_id=None)
    client.cache.hold_strategy_order("O-earlier", strategy_id=client.strategy_id)
    _deliver_fill(ex, client, "O-earlier", 0.001, symbol="BTC/EUR", side="sell")
    _deliver_fill(ex, client, client.last_order_id, 0.001, symbol="BTC/EUR", side="buy")  # the active buy fills whole
    assert not _kill_file(tmp_path).exists()
    assert _intent_outcome(tmp_path) == "filled"


def test_a_late_fill_of_an_earlier_intent_on_another_instrument_is_not_netted(tmp_path):
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(symbol="BTC/EUR", side="buy", notional_eur=30.0)])
    earlier = _submitted_row(
        tmp_path,
        "O-earlier",
        reduce_only=False,
        when=NOW - timedelta(hours=4),
        plan_id="r3-20261109-00",
        symbol="ETH/EUR",
        side="sell",
        qty=0.01,
    )
    ex._attach((_boundary(NOW - timedelta(hours=4)), earlier), "O-earlier", venue_order_id=None)
    client.cache.hold_strategy_order("O-earlier", strategy_id=client.strategy_id)  # so the instrument alone keeps it out
    _deliver_fill(ex, client, "O-earlier", 0.01, symbol="ETH/EUR", side="sell")
    _deliver_fill(ex, client, client.last_order_id, 0.001, symbol="BTC/EUR", side="buy")
    assert not _kill_file(tmp_path).exists()
    assert _intent_outcome(tmp_path) == "filled"


def test_a_fill_on_a_restored_external_copy_is_not_netted(tmp_path):
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(symbol="BTC/EUR", side="buy", notional_eur=30.0)])
    earlier = _submitted_row(
        tmp_path,
        "O-earlier",
        reduce_only=False,
        when=NOW - timedelta(hours=4),
        plan_id="r3-20261109-00",
        symbol="BTC/EUR",
        side="sell",
        qty=0.001,
        venue_order_id=_TXID,
    )
    ex._attach((_boundary(NOW - timedelta(hours=4)), earlier), _TXID, venue_order_id=_TXID)
    client.cache.hold_strategy_order(_TXID, strategy_id=StrategyId("EXTERNAL"), venue_order_id=_TXID)
    client.cache.set_external_position("BTC/EUR", -0.001)  # the copy's fill books under EXTERNAL, not this strategy
    ex.on_external_order_event(
        _fill(_TXID, 0.001, side="sell", venue_order_id=VenueOrderId(_TXID), strategy_id=StrategyId("EXTERNAL"))
    )
    _deliver_fill(ex, client, client.last_order_id, 0.001, symbol="BTC/EUR", side="buy")
    assert not _kill_file(tmp_path).exists()
    assert _intent_outcome(tmp_path) == "filled"


def test_a_late_fill_of_the_running_intents_superseded_order_is_credited_once_and_not_netted(tmp_path):
    ex, client, clock = _resting_executor(tmp_path, bid=30.0, ask=30.05)
    client.cache.hold_strategy_order("O-1", strategy_id=client.strategy_id)  # so `_claims` alone keeps its late fill out
    ex.on_order_event(_accepted("O-1"))
    _deliver_fill(ex, client, "O-1", 0.4, px=30.0)
    ex.on_order_event(_canceled("O-1"))
    _deliver_fill(ex, client, "O-1", 0.6, px=30.0)

    ex.on_quote(_quote(bid=30.0, ask=30.05))

    intent = _intent_entry(tmp_path, 0)
    assert (intent["outcome"], intent["filled_qty"]) == ("filled", 1.0)
    assert not _kill_file(tmp_path).exists()


def test_a_late_fill_of_an_earlier_intent_whose_cache_order_cannot_be_read_is_not_netted_and_trips_the_terminal(
    tmp_path, kill_trip_expected
):
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(symbol="BTC/EUR", side="buy", notional_eur=30.0)])
    earlier = _submitted_row(
        tmp_path,
        "O-earlier",
        reduce_only=False,
        when=NOW - timedelta(hours=4),
        plan_id="r3-20261109-00",
        symbol="BTC/EUR",
        side="sell",
        qty=0.001,
    )
    ex._attach((_boundary(NOW - timedelta(hours=4)), earlier), "O-earlier", venue_order_id=None)
    with _executor_errors(logging.WARNING) as records:
        _deliver_fill(ex, client, "O-earlier", 0.001, symbol="BTC/EUR", side="sell")
        _deliver_fill(ex, client, client.last_order_id, 0.001, symbol="BTC/EUR", side="buy")
    assert [r.getMessage() for r in records if r.levelno == logging.WARNING and "O-earlier" in r.getMessage()] != []
    assert _kill_file(tmp_path).exists()


def test_a_late_fill_whose_cache_order_read_raises_is_logged_naming_its_order_and_still_published(tmp_path):
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(symbol="BTC/EUR", side="buy", notional_eur=30.0)])
    earlier = _submitted_row(
        tmp_path,
        "O-earlier",
        reduce_only=False,
        when=NOW - timedelta(hours=4),
        plan_id="r3-20261109-00",
        symbol="BTC/EUR",
        side="sell",
        qty=0.001,
    )
    ex._attach((_boundary(NOW - timedelta(hours=4)), earlier), "O-earlier", venue_order_id=None)
    order = client.cache.order

    def _order(client_order_id):
        if str(client_order_id) == "O-earlier":
            raise RuntimeError("the Cache read failed")
        return order(client_order_id)

    client.cache.order = _order
    with _executor_errors(logging.WARNING) as records:
        _deliver_fill(ex, client, "O-earlier", 0.001, symbol="BTC/EUR", side="sell")
    assert [(r.levelno, r.exc_info and str(r.exc_info[1])) for r in records if "O-earlier" in r.getMessage()] == [
        (logging.WARNING, "the Cache read failed")
    ]
    assert len(metrics.fills) == 1
