"""What the executor's behaviour files share, over the doubles of `tests/test_engine_executor.py`, imported under the
bare name pytest loads that file by so every file reads one module object: the config, gate, plan, record, event and
executor builders, and the tracking, cache-restore and boundary builders more than one file reads. The autouse nets
are `tests/conftest.py`'s."""

from __future__ import annotations

import dataclasses
import json
import logging
import shutil
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from nautilus_trader.common import SocketState, SocketStateChanged
from nautilus_trader.core import UUID4
from nautilus_trader.model import (
    AccountId,
    BookAction,
    BookOrder,
    ClientId,
    ClientOrderId,
    Currency,
    FillReport,
    InstrumentId,
    LimitOrder,
    LiquiditySide,
    Money,
    OrderAccepted,
    OrderBookDelta,
    OrderBookDeltas,
    OrderCancelDenied,
    OrderCanceled,
    OrderCancelRejected,
    OrderExpired,
    OrderFilled,
    OrderModifyRejected,
    OrderPendingCancel,
    OrderPendingUpdate,
    OrderRejected,
    OrderSide,
    OrderStatusReport,
    OrderSubmitted,
    OrderType,
    OrderUpdated,
    Price,
    Quantity,
    QuoteTick,
    StrategyId,
    TimeInForce,
    TradeId,
    Venue,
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
    _Clock,
    _closed_order,
    _fake_instrument,
    _open_order,
    _resting_limit_order,
    _step_precision,
    _venue_order_id,
    _VenueFills,
    _VenueFreeMargin,
    _VenueHoldings,
    _VenuePositions,
)

import cli.engine.execledger as execledger_module
import cli.engine.executor as executor_module
from cli.config import CacheSettings, EngineConfig
from cli.engine.accumledger import ACCUM_SCHEMA_VERSION, accum_record_path, read_accum_record, write_accum_record
from cli.engine.execgate import ARM_FILE, KILL_FILE, RESTART_HOLD_FILE, ExecutionGate, GateLevel, GateVerdict, exec_dir
from cli.engine.execledger import (
    append_plan_entry,
    append_submitted_row,
    exec_record_path,
    read_exec_record,
    update_submitted_row,
    write_exec_record,
)
from cli.engine.executor import ProbeExecutor, set_executor_hooks
from cli.engine.instruments import INSTRUMENT_IDS
from cli.engine.journal import CycleRecord, SnapshotEntry, from_json, to_json
from cli.engine.probeplan import PLAN_FILENAME
from cli.engine.tracking import extract_fills
from cli.engine.venue import VenueStatus
from cli.engine.venueledger import write_venue_record
from cli.engine.venuestate import ConcordanceVerdict, VenueState
from tests import kraken_loopback


def _quantity(value) -> Quantity:
    """A `Quantity` carrying `value` exactly, minted at the precision the value is written in -- so
    a fixture quantity is never silently rounded by the fixture itself."""
    return Quantity(float(value), _step_precision(float(value)))


def _price(value) -> Price:
    """A `Price` carrying `value` exactly, on the same terms as `_quantity`."""
    return Price(float(value), _step_precision(float(value)))


def _venue_reader(status="online", ok=True):
    def reader(*, now, opener=None):
        return VenueStatus(status=status, ok=ok, observed_at=now)

    return reader


def _gate(tmp_path: Path, level: str = GateLevel.FULL) -> ExecutionGate:
    """A REAL ExecutionGate with the control files set for `level`. The trailing assert is the
    point: a helper that silently produced FULL for a NONE request would hand every refusal test a
    green it never earned."""
    d = exec_dir(tmp_path)
    d.mkdir(parents=True, exist_ok=True)
    (d / ARM_FILE).touch()
    if level == GateLevel.REDUCE_ONLY:
        (d / RESTART_HOLD_FILE).touch()
    if level == GateLevel.NONE:
        (d / KILL_FILE).touch()
    gate = ExecutionGate(armed_in_config=True, state_dir=tmp_path, venue_reader=_venue_reader())
    assert gate.evaluate(NOW).level == level
    return gate


def _config(tmp_path: Path, **overrides) -> EngineConfig:
    # state_dir is journal_dir.parent (the 00088 convention), so exec/ lands at tmp_path/exec --
    # the same directory _gate() writes its control files into. The loop is switched on unless a case
    # turns it off: the cases here drive it, and its off reading has cases of its own.
    base = dict(journal_dir=tmp_path / "journal", store_dir=tmp_path / "store", accumulation_enabled=True)
    base.update(overrides)
    return EngineConfig(**base)


def _executor(
    tmp_path: Path,
    *,
    client=None,
    gate=None,
    config=None,
    clock=None,
    venue_orders=None,
    venue_cancel=None,
    venue_holdings=None,
    venue_fills=None,
    venue_positions=None,
    venue_free_margin=None,
    instrument_statuses=None,
) -> ProbeExecutor:
    client = client if client is not None else StubClient()
    return ProbeExecutor(
        client=client,
        gate=gate if gate is not None else _gate(tmp_path),
        config=config if config is not None else _config(tmp_path),
        clock=clock if clock is not None else (lambda: NOW),
        # Kraken listing open what the Cache holds open unless a case hands in its own reader: the startup
        # pass reads the venue's orders whenever the Cache holds an open one.
        venue_orders=venue_orders if venue_orders is not None else _ListsOpenWhatTheCacheHolds(client),
        venue_cancel=venue_cancel,
        # An empty trade history unless a case hands one in: a withdrawal test's shortfall then trips
        # as it did before the history became the check's second source.
        venue_fills=venue_fills if venue_fills is not None else _VenueFills(),
        # An empty answer unless a case hands one in: the settle then publishes nothing, and the read
        # every startup pass makes reaches no venue.
        venue_holdings=venue_holdings if venue_holdings is not None else _VenueHoldings(),
        # No margin position unless a case hands one in: the mixed-inventory check then refuses nothing.
        venue_positions=venue_positions if venue_positions is not None else _VenuePositions(),
        # 1000 EUR of free margin unless a case hands in its own: a margin open's floor then passes.
        venue_free_margin=venue_free_margin if venue_free_margin is not None else _VenueFreeMargin(),
        # Every leg listed TRADING unless a case hands in its own: a case that drafts reaches no status read.
        instrument_statuses=instrument_statuses if instrument_statuses is not None else _all_trading,
    )


class _ListsOpenWhatTheCacheHolds:
    """The `venue_orders` reader of a start whose Cache took its open orders from Kraken's open list."""

    def __init__(self, client):
        self._client = client
        self._asked = False

    def __call__(self, since):
        if self._asked:
            pytest.fail("a later venue read reached the builders' default -- pass venue_orders")
        self._asked = True
        cache = getattr(self._client, "cache", None)
        return [
            _report(
                str(order.venue_order_id),
                order.status,
                filled_qty=str(order.filled_qty),
                quantity=str(order.quantity),
            )
            for order in getattr(cache, "_open_orders", [])
            if getattr(order, "venue_order_id", None) is not None
        ]


def _after_the_start(venue, *reports):
    """The venue's answers from here on, the startup pass's own read dropped from `calls`: at the start Kraken
    listed open what the Cache held open, and what a case reads is a later read's answer."""
    venue.reports[:] = list(reports)
    venue.calls.clear()


def _all_trading() -> dict[str, str]:
    return dict.fromkeys(INSTRUMENT_IDS, "TRADING")


def _intent(**overrides):
    base = {"symbol": "BTC/EUR", "side": "buy", "action": "open", "mode": "execute", "notional_eur": 30.0}
    base.update(overrides)
    return base


def _plan_dict(*, plan_id="p-1", created_at=None, intents=None):
    return {
        "plan_id": plan_id,
        "created_at": (created_at if created_at is not None else NOW - timedelta(minutes=5)).isoformat(),
        "intents": intents if intents is not None else [_intent()],
    }


def _plan_path(tmp_path: Path) -> Path:
    return exec_dir(tmp_path) / PLAN_FILENAME


def _drop_plan(tmp_path: Path, plan: dict) -> Path:
    d = exec_dir(tmp_path)
    d.mkdir(parents=True, exist_ok=True)
    path = d / PLAN_FILENAME
    path.write_text(json.dumps(plan))
    return path


def _boundary(when: datetime) -> datetime:
    """The 4 h floor, recomputed here rather than imported from the module under test."""
    when = when.astimezone(timezone.utc)
    return when.replace(hour=when.hour - when.hour % 4, minute=0, second=0, microsecond=0)


def _record(tmp_path: Path, when: datetime = NOW) -> dict:
    return read_exec_record(exec_record_path(tmp_path / "journal", _boundary(when)))


def _plan_entry(tmp_path: Path, when: datetime = NOW, index: int = 0) -> dict:
    return _record(tmp_path, when)["plans"][index]


def _intent_entry(tmp_path: Path, index: int, when: datetime = NOW) -> dict:
    entry = _plan_entry(tmp_path, when)
    return next(i for i in entry["intents"] if i["index"] == index)


def _venue_record(tmp_path: Path, *, balances, positions=None, when: datetime = NOW) -> Path:
    """A REAL schema-2 `venue-<HH>.json` through `write_venue_record`, the shape the engine writes: the
    record whose balances, the Cache's stored account, the sell check never takes for the venue's."""
    state = VenueState(snapshot_at=when, instruments={}, positions=positions or {}, balances=balances)
    return write_venue_record(
        tmp_path / "journal",
        _boundary(when),
        state=state,
        concordance=ConcordanceVerdict(ok=True, failures=()),
        code_version="test",
    )


def _report(txid, status, *, filled_qty="0", quantity="0.001", cancel_reason=None):
    """A REAL `OrderStatusReport` in the shape the adapter builds from Kraken's order rows -- which
    carries no client order id, ever: the txid is the only name the venue's answer has."""
    return OrderStatusReport(
        account_id=AccountId("KRAKEN-001"),
        instrument_id=InstrumentId.from_str(INSTRUMENT_IDS["BTC/EUR"]),
        venue_order_id=VenueOrderId(txid),
        order_side=OrderSide.SELL,
        order_type=OrderType.LIMIT,
        time_in_force=TimeInForce.GTC,
        order_status=status,
        quantity=Quantity.from_str(quantity),
        filled_qty=Quantity.from_str(filled_qty),
        ts_accepted=0,
        ts_last=0,
        ts_init=0,
        client_order_id=None,
        cancel_reason=cancel_reason,
    )


def _fill_report(txid, qty, *, trade_id="T-h1"):
    """A REAL `FillReport` in the shape the adapter builds from Kraken's trade history: the fill named by
    the order's txid and its own trade id, no client order id."""
    return FillReport(
        account_id=AccountId("KRAKEN-001"),
        instrument_id=InstrumentId.from_str(INSTRUMENT_IDS["BTC/EUR"]),
        venue_order_id=VenueOrderId(txid),
        trade_id=TradeId(trade_id),
        order_side=OrderSide.SELL,
        last_qty=Quantity.from_str(qty),
        last_px=Price.from_str("30000.0"),
        commission=Money(0.08, Currency.from_str("EUR")),
        liquidity_side=LiquiditySide.MAKER,
        ts_event=0,
        ts_init=0,
    )


def _cancel_venue_order(*args, **kwargs):
    """`cancel_venue_order` through the module's attribute at the call, the one the autouse refusal
    wraps: a loopback `base_url` passes that wrap, so these cases prove the wrap lets one through."""
    return executor_module.cancel_venue_order(*args, **kwargs)


def _read_venue_holdings(**kwargs):
    """`read_venue_holdings` through the module's attribute at the call, the one the autouse refusal
    wraps, as `_cancel_venue_order` is."""
    return executor_module.read_venue_holdings(**kwargs)


def _submitted_row(
    tmp_path: Path,
    client_order_id: str,
    *,
    reduce_only: bool,
    when: datetime = NOW,
    index: int = 0,
    venue_order_id: str | None = None,
    qty: float | None = 0.001,
    plan_id: str = "p-before-the-restart",
    symbol: str = "BTC/EUR",
    side: str = "sell",
) -> dict:
    """A write-ahead row an earlier intent left behind, in this process or a previous one, through the
    real `append_submitted_row` -- `state` is one of `_OPEN_ORDER_STATES`, so the row is in the
    re-attach set. With `venue_order_id` it carries the acceptance record `_on_order_event` writes;
    without one it is a row written before that record existed, or one whose order never got an
    acceptance."""
    row = {
        "plan_id": plan_id,
        "intent_index": index,
        "client_order_id": client_order_id,
        "intent": {"symbol": symbol, "side": side, "action": "close", "mode": "execute", "notional_eur": 30.0},
        "order": {
            "symbol": symbol,
            "side": side,
            "qty": qty,
            "price": 30000.0,
            "notional": 30.0,
            "time_in_force": "GTC",
            "post_only": True,
            "leverage": 2,
            "reduce_only": reduce_only,
        },
        "state": "accepted",
        "filled_qty": 0.0,
        "events": (
            [] if venue_order_id is None else [{"type": "OrderAccepted", "at": when.isoformat(), "venue_order_id": venue_order_id}]
        ),
    }
    append_submitted_row(
        tmp_path / "journal",
        _boundary(when),
        row,
        verdict=GateVerdict(level=GateLevel.REDUCE_ONLY, reasons=("restart_hold",), inputs={}),
        evaluated_at=when,
    )
    return row


# Sizes nothing on the executor's quote path reads -- `on_quote` takes the two prices and the
# instrument id. A QuoteTick cannot be built without them.
_QUOTE_SIZE = Quantity.from_str("1.0")


def _quote(instrument_id="BTC/EUR.KRAKEN", bid=30000.0, ask=30001.0):
    """A REAL `QuoteTick`, as the strategy's quote topic delivers it: `bid_price`/`ask_price` are
    `Price` objects, which is what `_as_price` has to coerce. The library REFUSES a tick whose two
    sides carry different precisions, so both are minted at the finer of the pair."""
    precision = max(_step_precision(bid), _step_precision(ask))
    return QuoteTick(
        InstrumentId.from_str(instrument_id), Price(bid, precision), Price(ask, precision), _QUOTE_SIZE, _QUOTE_SIZE, 0, 0
    )


def _book_deltas(instrument_id="BTC/EUR.KRAKEN"):
    """A REAL `OrderBookDeltas`, as the strategy's book topic delivers one frame of the pair's book: a single level's
    update."""
    instrument = InstrumentId.from_str(instrument_id)
    level = BookOrder(OrderSide.BUY, Price(29990.0, 1), _QUOTE_SIZE, 0)
    return OrderBookDeltas(instrument, [OrderBookDelta(instrument, BookAction.UPDATE, level, 0, 0, 0, 0)])


# What each event kind carries beyond the identity fields every one of them has. These are what the
# LIBRARY requires, not what a test happens to read: a real event refuses a missing field, so a
# constructor that grows one fails here loudly instead of leaving a fabricated shape behind. The
# kinds carrying a venue order id get the per-order one `_event` derives.
_EVENT_DEFAULTS = {
    OrderAccepted: {"account_id": _ACCOUNT_ID, "reconciliation": False},
    OrderCanceled: {"reconciliation": False},
    OrderExpired: {"reconciliation": False},
    OrderPendingCancel: {"account_id": _ACCOUNT_ID, "reconciliation": False},
    OrderPendingUpdate: {"account_id": _ACCOUNT_ID, "reconciliation": False},
    OrderRejected: {"account_id": _ACCOUNT_ID, "reason": "the venue said no", "reconciliation": False},
    OrderCancelRejected: {"reason": "the venue said no", "reconciliation": False},
    OrderModifyRejected: {"reason": "the venue said no", "reconciliation": False},
    OrderUpdated: {"quantity": Quantity.from_str("0.001"), "reconciliation": False},
    OrderCancelDenied: {"reason": "NoExecutionClient"},
    OrderFilled: {
        "account_id": _ACCOUNT_ID,
        "order_side": OrderSide.BUY,
        "order_type": OrderType.LIMIT,
        "reconciliation": False,
    },
}

_KINDS_REQUIRING_A_VENUE_ORDER_ID = (OrderAccepted, OrderFilled)


def _event(cls, **overrides):
    """One of the library's own order events, with the identity fields every kind carries baked in.
    The class IS the fixture: the executor dispatches on `type(event).__name__`, so nothing here can
    wear a name the library does not define, nor answer an attribute it does not carry."""
    client_order_id = str(overrides.get("client_order_id", "O-1"))
    kwargs = {
        "trader_id": _TRADER_ID,
        "strategy_id": _STUB_STRATEGY_ID,
        "instrument_id": InstrumentId.from_str(INSTRUMENT_IDS["BTC/EUR"]),
        "event_id": UUID4(),
        "ts_event": 0,
        "ts_init": 0,
        **({"venue_order_id": _venue_order_id(client_order_id)} if cls in _KINDS_REQUIRING_A_VENUE_ORDER_ID else {}),
        **_EVENT_DEFAULTS[cls],
        **overrides,
    }
    kwargs["client_order_id"] = ClientOrderId(client_order_id)
    return cls(**kwargs)


def _unix_nanos(when: datetime) -> int:
    """`when` as an event's `ts_event`, exact to its microsecond, which `_waited_on` reads back to the same instant."""
    return (when - datetime(1970, 1, 1, tzinfo=timezone.utc)) // timedelta(microseconds=1) * 1_000


def _accepted(client_order_id):
    return _event(OrderAccepted, client_order_id=client_order_id)


def _canceled(client_order_id):
    return _event(OrderCanceled, client_order_id=client_order_id)


def _rejected(client_order_id, reason, *, due_post_only=False):
    """The venue's rejection. `due_post_only` is READ-ONLY on the constructor -- the only way to
    mint the adapter's synchronous post-only mapping is the event's own dict round trip, which is
    also the proof that the flag production reads is a field the library really carries."""
    event = _event(OrderRejected, client_order_id=client_order_id, reason=reason)
    if not due_post_only:
        return event
    return OrderRejected.from_dict({**event.to_dict(), "due_post_only": True})


def _intent_outcome(tmp_path, index: int = 0, when: datetime = NOW) -> str:
    return _intent_entry(tmp_path, index, when)["outcome"]


def _resting_executor(
    tmp_path, *, intents=None, bid=30000.0, ask=30001.0, client=None, venue_orders=None, venue_cancel=None, venue_holdings=None
):
    """A plan accepted and its first intent resting: exactly one order at the venue. The trailing
    assert is the point -- a helper that quietly submitted nothing would hand every ladder test
    below a green it never earned."""
    clock = _Clock()
    client = client if client is not None else StubClient()
    ex = _executor(
        tmp_path, client=client, clock=clock, venue_orders=venue_orders, venue_cancel=venue_cancel, venue_holdings=venue_holdings
    )
    _drop_plan(tmp_path, _plan_dict(intents=intents))
    ex.on_timer(clock.now)
    ex.on_quote(_quote(bid=bid, ask=ask))
    assert len(client.submitted) == 1
    return ex, client, clock


def _advance_ticks(ex, *, minutes):
    """Bare timer ticks from NOW, no quotes and no clock movement -- for a plan that must emit
    nothing whatever the timer does."""
    for step in range(1, int(minutes * 60 // 5) + 1):
        ex.on_timer(NOW + timedelta(seconds=5 * step))


def _advance_with_quotes(ex, client, clock, *, minutes, bid=30000.0, ask=30001.0):
    """Ticks every 10 s carrying a live quote on each, so quote silence never revokes the resting order.
    An order with neither an acceptance nor a fill is still cancelled `_ACK_WAIT` after its submission,
    so a case that means to reach the time-box delivers one of them first. Stops the moment a cancel
    goes out, so each test delivers the venue's answer itself."""
    end = clock.now + timedelta(minutes=minutes)
    while clock.now < end:
        clock.now += timedelta(seconds=10)
        ex.on_quote(_quote(bid=bid, ask=ask))
        ex.on_timer(clock.now)
        if client.canceled:
            return


# --- order events -------------------------------------------------------------------------------


def _fill(
    client_order_id,
    last_qty,
    *,
    px=30000.0,
    fee=0.08,
    fee_code="EUR",
    symbol="BTC/EUR",
    side="buy",
    liquidity=LiquiditySide.MAKER,
    trade_id="T-1",
    **overrides,
):
    """A REAL `OrderFilled`, carrying every field the executor's fill row reads in the venue's own
    types.

    `fee_code` is `EUR`, the currency a Kraken fill's commission carries
    (`docs/reference/adapter-verification/2.0.0rc4.dev20260825.md`, observation 4); `cli.engine.instruments.EUR_CODES`
    also accepts Kraken's own `ZEUR`. Fee values are amounts two decimals can hold,
    for the reason `test_a_real_money_answers_both_accessors_the_fill_row_reads` measures; `fee=None`
    builds the commission-less fill that reaches the row builder's absent-fee branch.

    `liquidity_side` is a `LiquiditySide` member -- only a member has the `.name` the ledger row and
    the metric label are written from -- and `order_side` follows `side` so the library's own
    `Position` can compute what this fill does to a holding instead of the fixture asserting it. No
    `position_id`: `apply_fill` mints it there, because a fill carrying one makes a subsequent
    `OrderFillVoided` raise `Invalid event for order type`."""
    return _event(
        OrderFilled,
        client_order_id=client_order_id,
        instrument_id=InstrumentId.from_str(INSTRUMENT_IDS[symbol]),
        trade_id=TradeId(trade_id),
        order_side=OrderSide.BUY if side == "buy" else OrderSide.SELL,
        last_qty=_quantity(last_qty),
        last_px=_price(px),
        currency=Currency.from_str(symbol.split("/")[1]),
        liquidity_side=liquidity,
        commission=None if fee is None else Money(fee, Currency.from_str(fee_code)),
        **overrides,
    )


def _deliver_fill(ex, client, client_order_id, qty, *, symbol="BTC/EUR", side="buy", px=30000.0, **kwargs):
    """Deliver a fill the way the venue does: the Cache position moves FIRST, then the strategy sees
    the event -- the ordering `test_the_cache_already_carries_the_fill_when_the_strategy_handler_sees_it`
    measures, and the one `_reconcile_terminal` bets on, since it runs synchronously inside this
    dispatch and latches the kill switch on a disagreement.

    The MOVE is derived: `apply_fill` lets the library's own `Position` read the event's side and
    quantity, so this helper cannot move the position one way while the event says the other."""
    fill = _fill(client_order_id, qty, px=px, symbol=symbol, side=side, **kwargs)
    client.cache.apply_fill(symbol, fill)
    ex.on_order_event(fill)


# A Kraken txid in the venue's own shape. After a restart the reconciled order carries it as BOTH its
# client and its venue order id, because the adapter's reports carry no client order id.
_TXID = "OQCLML-BW3P3-BUCMWZ"


# --- the external topic: an adopted order's own events (spec 00098) ------------------------------


@contextmanager
def _executor_errors(level=logging.ERROR):
    """The executor logger's own records at `level` and above. Not `caplog`, blind here for the
    reasons `_the_tick_backstop_never_fires` gives."""
    records: list[logging.LogRecord] = []

    class _Collect(logging.Handler):
        def emit(self, record):
            records.append(record)

    log = logging.getLogger("zcrypto.engine.executor")
    handler = _Collect(level=level)
    previous_level = log.level
    log.setLevel(logging.DEBUG)
    log.addHandler(handler)
    try:
        yield records
    finally:
        log.removeHandler(handler)
        log.setLevel(previous_level)


def _adopted_executor(tmp_path, *, client_order_id="O-attached", reduce_only=True):
    """A previous process's resting order, adopted by the startup pass and attached to its OWN
    boundary's row four hours back -- the only state the external topic's matched path is reachable
    from. The trailing assert is the point: a construction that attached nothing would hand every
    test below the unmatched path's green instead."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, client_order_id, reduce_only=reduce_only, when=earlier)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(client_order_id)]))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))
    ex.on_timer(NOW)
    assert client_order_id in ex._attached
    return ex, client, earlier


def _deliver_external_event(ex, client, event):
    """Deliver an event on the external topic the way the venue does: the order the Cache holds takes
    it FIRST, then the strategy sees it. The resulting status is DERIVED, never stated -- the
    library's own state machine decides it, which is what makes a stale ack behave here as it does in
    production: the transition is refused, the order keeps the status it had, and the event is
    dispatched anyway."""
    order = client.cache.order(event.client_order_id)
    assert order is not None, f"{event.client_order_id} is not in the cache -- the delivery would prove nothing"
    try:
        order.apply(event)
    except RuntimeError as exc:  # the state machine declining a stale or replayed ack: still published
        assert "Invalid order state transition" in str(exc), exc
    ex.on_external_order_event(event)


def _pending_plan_entry(tmp_path, when, *, plan_id="p-before-the-restart", n_intents=2, settled=None):
    """The plan entry a previous process journaled at pickup and never finished: every intent still
    `pending`, under the same boundary `_submitted_row` files that plan's rows; `settled` is one
    more intent, already terminal, that the sweep must leave as it is."""
    intents = [
        {"index": i, "intent": {"symbol": "BTC/EUR"}, "outcome": "pending", "reasons": [], "filled_qty": 0.0}
        for i in range(n_intents)
    ]
    append_plan_entry(
        tmp_path / "journal",
        _boundary(when),
        {
            "plan_id": plan_id,
            "received_at": when.isoformat(),
            "disposition": "accepted",
            "reasons": [],
            "plan": {},
            "intents": intents + ([settled] if settled is not None else []),
        },
        verdict=GateVerdict(level=GateLevel.FULL, reasons=(), inputs={}),
        evaluated_at=when,
    )


# --- the re-read pass (drills F2, G and A1) ---------------------------------------------------------------


def _socket(state, endpoint="kraken-spot-data-streams"):
    """A REAL `SocketStateChanged`, as the client's socket-state stream delivers it once the strategy
    subscribed: the Kraken client's id and the socket's own endpoint name, `kraken-spot-data-streams`
    for the data socket, the name its loopback drop reports. The execution socket's name is unmeasured
    offline, which is why the executor keys on the set of endpoints down and never on a name."""
    return SocketStateChanged(_TRADER_ID, ClientId("KRAKEN"), Venue("KRAKEN"), endpoint, state, UUID4(), 0, 0)


def _reconnect(ex, *endpoints):
    """The cut and the return as the stream reports them: each endpoint down, then each one back."""
    endpoints = endpoints or ("kraken-spot-data-streams",)
    for endpoint in endpoints:
        ex.on_socket_state(_socket(SocketState.DISCONNECTED, endpoint))
    for endpoint in endpoints:
        ex.on_socket_state(_socket(SocketState.CONNECTED, endpoint))


def _hold_in_cache(client, order):
    """Put a REAL order into the stub Cache after the startup pass ran, as the library's own submit
    does for an order this process places: held from construction, the pass at the first tick would
    cancel it as an order with no row."""
    client.cache._open_orders.append(order)


# --- D7: the startup pass reconciles each row against venue truth (spec 00098) -------------------


def _reconciling_executor(
    tmp_path,
    *,
    venue_filled,
    ledgered_filled=0.0,
    closed_status=None,
    client_order_id="O-attached",
    reduce_only=True,
):
    """A previous process's ledgered row plus the cache order reconciliation left behind for it, with
    the two quantities set independently -- the delta between them is what the startup sweep reads.
    `closed_status` builds the closed-while-down shape, reachable only through the wide read.

    Returned BEFORE the first tick so a test can install its metrics hooks first: the completion
    counter fires inside `on_timer`."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, client_order_id, reduce_only=reduce_only, when=earlier)
    if ledgered_filled:
        update_submitted_row(tmp_path / "journal", _boundary(earlier), client_order_id, add_filled_qty=ledgered_filled)
    if closed_status is None:
        cache = StubCache(open_orders=[_open_order(client_order_id, filled_qty=venue_filled)])
    else:
        cache = StubCache(closed_orders=[_closed_order(client_order_id, closed_status, filled_qty=venue_filled)])
    client = StubClient(cache)
    return _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY)), client, earlier


# --- a row no venue order matches is marked ambiguous ---------------------------------------------

_NO_TXID = "no Kraken order id is recorded for it, so a restart cannot match it to a venue order"


# --- read_venue_orders against a loopback venue: the wheel's own client, offline ----------------------


@pytest.fixture
def _loopback_credentials(monkeypatch):
    monkeypatch.setenv("KRAKEN_SPOT_API_KEY", kraken_loopback.API_KEY)
    monkeypatch.setenv("KRAKEN_SPOT_API_SECRET", kraken_loopback.API_SECRET)


# --- D11: the first automatic kill trips ----------------------------------------------------------


def _kill_file(tmp_path: Path) -> Path:
    return exec_dir(tmp_path) / KILL_FILE


def _idle_executor(tmp_path):
    """An armed executor with no plan running -- the state the probe sits in between plans, and the
    state the owner's manual settle happens in. Returns the state dir the kill file would appear
    under (`journal_dir.parent`, the 00088 convention `_config` follows)."""
    client = StubClient()
    return _executor(tmp_path, client=client), client, tmp_path


# --- the weekly tracking-error trip --------------------------------------------------------------
#
# The call site is the 4-HOURLY BOUNDARY ALERT, never `on_timer`: a tick-path trip would sit behind
# an operator-written probe-plan.json and could never fire in the stopped-placing state it exists for.

_TRACK_MONDAY = datetime(2026, 9, 7, tzinfo=timezone.utc)  # ISO 2026-W37, the week under test

_TRACK_LEAD = _TRACK_MONDAY - timedelta(days=1)  # six boundaries before it, so the book is built

_TRACK_EVAL = _TRACK_MONDAY + timedelta(days=7)  # the boundary alert that scores W37

_TRACK_BAND = 120.0

_TRACK_NAV = 1000.0

# Ten EUR legs at DISTINCT non-zero weights, one of them negative (a short leg signs `held`, so a
# sell booked as a buy would double the apparent position); the two /BTC legs at 0.0, which is what
# `final_targets` really carries -- symbol-keyed TWELVE against base-keyed TEN closes. A uniform or
# all-zero book cannot tell a wrong key space, a lost sign or a dropped leg from a healthy read.
_TRACK_WEIGHTS = {
    "BTC/EUR": 0.20,
    "ETH/EUR": 0.15,
    "SOL/EUR": 0.12,
    "ADA/EUR": 0.10,
    "DOGE/EUR": 0.08,
    "XRP/EUR": 0.07,
    "DOT/EUR": 0.06,
    "LINK/EUR": 0.05,
    "LTC/EUR": 0.04,
    "AVAX/EUR": -0.03,
    "ETH/BTC": 0.0,
    "SOL/BTC": 0.0,
}

# Base-keyed, spanning five orders of magnitude: a close is a DIVISOR in drift_bps, so a fixture
# whose prices are all ~1 would score identically however the legs were mixed up.
_TRACK_CLOSES = {
    "BTC": 60000.0,
    "ETH": 3200.0,
    "SOL": 145.0,
    "LTC": 85.0,
    "AVAX": 22.0,
    "LINK": 14.0,
    "DOT": 4.2,
    "XRP": 0.62,
    "ADA": 0.45,
    "DOGE": 0.13,
}

_TRACK_BASES = tuple(_TRACK_CLOSES)

_OPENING = _TRACK_LEAD + timedelta(hours=4)  # the fixtures' first fill, a boundary after the journal's oldest

_BUILD_OUT = _TRACK_LEAD + timedelta(hours=16)

_IN_WEEK = _TRACK_MONDAY + timedelta(hours=40)  # 2026-09-08 16:00, boundary 10 of the week

# Asymmetric by construction: ten different sizes, one sell, and BTC arriving in two slices at two
# different boundaries -- so a reader that ignored the boundary a fill was filed under, or summed
# magnitudes unsigned, would land on a different number.
_NINE_LEGS = [
    ("ETH/EUR", "buy", 0.0468),
    ("SOL/EUR", "buy", 0.825),
    ("ADA/EUR", "buy", 220.0),
    ("DOGE/EUR", "buy", 610.0),
    ("XRP/EUR", "buy", 112.0),
    ("DOT/EUR", "buy", 14.2),
    ("LINK/EUR", "buy", 3.55),
    ("LTC/EUR", "buy", 0.468),
    ("AVAX/EUR", "sell", 1.36),
]

# ~46 bps: the book is deployed and tracks. THE TRUE POSITIVE -- a band that refused this would ship
# an always-tripping switch.
_HEALTHY_FILLS = {
    _OPENING: [("BTC/EUR", "buy", 0.00042)],
    _BUILD_OUT: [("BTC/EUR", "buy", 0.00290), *_NINE_LEGS],
}


def _track_snapshots(boundary):
    """One pair x grid pair, shaped to the no-peek invariant so `validate_record` ACCEPTS the fixture.

    Not a record the writer could have emitted: `content_hash` is a placeholder and `n_bars=400` is declared over
    a 90-day window, which is 540 bars on the 4h grid. Nothing these cases reach recomputes either. A test that
    does needs a fixture built by the writer's own arithmetic."""
    midnight = boundary.replace(hour=0, minute=0, second=0, microsecond=0)
    return tuple(
        SnapshotEntry(
            pair="BTC/EUR",
            grid=grid,
            n_bars=400,
            first_ts=boundary - timedelta(days=90),
            last_ts=last,
            content_hash="a" * 64,
            path=f"{boundary:%Y-%m-%d}/snapshots/cycle-{boundary:%H}/BTC-EUR-{grid}.parquet",
        )
        for grid, last in (("240", boundary - timedelta(hours=4)), ("1440", midnight - timedelta(days=1)))
    )


def _track_fill_row(index, symbol, side, qty):
    px = _TRACK_CLOSES[symbol.split("/")[0]] if symbol.endswith("/EUR") else 0.05
    return {
        "plan_id": f"plan-{index}",
        "intent_index": 0,
        "client_order_id": f"O-{index}",
        "intent": {"symbol": symbol, "side": side, "action": "open", "mode": "execute", "notional_eur": qty * px},
        "order": {"symbol": symbol, "side": side, "qty": qty, "price": px},
        "state": "filled",
        "filled_qty": qty,
        "events": [
            {
                "event": "fill",
                "at": None,  # stamped by the caller, which knows the boundary
                "qty": qty,
                "px": px,
                "fee": 0.02,
                "fee_currency": "EUR",
                "liquidity": "MAKER",
                "trade_id": f"T-{index}",
            }
        ],
    }


def _track_legs(book, cache):
    """A draft record's ten EUR legs: each `held_qty` Kraken's figure in `book`, each `cache_net` the Cache's in `cache`."""
    return [
        {
            "symbol": f"{base}/EUR",
            "weight": _TRACK_WEIGHTS[f"{base}/EUR"],
            "target_eur": _TRACK_WEIGHTS[f"{base}/EUR"] * _TRACK_NAV,
            "close": _TRACK_CLOSES[base],
            "held_qty": book[base],
            "cache_net": cache[base],
            "delta_eur": _TRACK_WEIGHTS[f"{base}/EUR"] * _TRACK_NAV - book[base] * _TRACK_CLOSES[base],
            "outcome": "on-target",
            "side": None,
            "qty": None,
            "notional_eur": None,
            "reason": "",
        }
        for base in _TRACK_BASES
    ]


def _journal_week(
    tmp_path, *, fills, start=_TRACK_MONDAY, n_cycles=42, lead=0, level="full", overrides=None, cache_lots=None, venue_lots=None
):
    """`lead` boundaries before `start` plus `n_cycles` from it, each with the cycle record, the draft
    record AND the exec record the engine writes at that boundary, and the cycle and draft records of
    the boundary after them. `fills` maps a boundary to (symbol, side, qty) tuples; `overrides` maps a
    boundary to any of `level`/`weights`/`closes`/`held`/`book`. The book every fill on disk filed
    under an earlier boundary leaves, the ten bases at 0.0 else, is Kraken's: each draft record's
    `held_qty`, `venue_lots` added, or `book`, None writing no draft record. Each cycle record's `held`
    and each draft record's `cache_net` are the Cache's: that book with `cache_lots` added, or `held`."""
    journal = tmp_path / "journal"
    overrides = overrides or {}
    boundaries = [start - timedelta(hours=4 * (lead - i)) for i in range(lead)]
    boundaries += [start + timedelta(hours=4 * i) for i in range(n_cycles)]
    index = 0
    for boundary in boundaries:
        verdict = GateVerdict(level=overrides.get(boundary, {}).get("level", level), reasons=(), inputs={})
        write_exec_record(journal, boundary, verdict, evaluated_at=boundary)
        for symbol, side, qty in fills.get(boundary, ()):
            index += 1
            row = _track_fill_row(index, symbol, side, qty)
            row["events"][0]["at"] = (boundary + timedelta(minutes=3)).isoformat()
            append_submitted_row(journal, boundary, row, verdict=verdict, evaluated_at=boundary)
    on_disk, _notes = extract_fills(list(execledger_module.exec_records_through(journal, boundaries[-1]).values()))
    for boundary in (*boundaries, boundaries[-1] + timedelta(hours=4)):
        override = overrides.get(boundary, {})
        weights = override.get("weights", _TRACK_WEIGHTS)
        closes = override.get("closes", _TRACK_CLOSES) if "closes" in override else _TRACK_CLOSES
        book = dict.fromkeys(_TRACK_BASES, 0.0)
        for fill in on_disk:
            if fill.base is not None and fill.boundary < boundary:
                book[fill.base] += fill.credited if fill.side == "buy" else -fill.credited
        cache = override["held"] if "held" in override else {b: q + (cache_lots or {}).get(b, 0.0) for b, q in book.items()}
        venue = override["book"] if "book" in override else {b: q + (venue_lots or {}).get(b, 0.0) for b, q in book.items()}
        record = CycleRecord(
            schema_version=2,
            cycle_ts=boundary,
            snapshots=_track_snapshots(boundary),
            final_targets=dict(weights),
            started_at=boundary + timedelta(seconds=90),
            completed_at=boundary + timedelta(minutes=2),
            code_version="1.0.0",
            builder_path="fast",
            closes=None if closes is None else dict(closes),
            held=cache,
        )
        day = journal / f"{boundary:%Y-%m-%d}"
        day.mkdir(parents=True, exist_ok=True)
        (day / f"cycle-{boundary:%H}.json").write_text(to_json(record))
        if venue is not None:
            legs = _track_legs(venue, book if cache is None else cache)
            write_accum_record(journal, boundary, _accum_doc(boundary, "ok", legs=legs))
    return journal


def _tracking_executor(tmp_path, *, band=_TRACK_BAND, armed=True, clock=None, gate=None, at=_TRACK_EVAL):
    # The clock sits just past the boundary being scored, as the live one does: the alert fires at
    # `boundary + settle delay`.
    config = _config(tmp_path, exec_armed=armed, tracking_band_bps=band, shadow_nav_eur=_TRACK_NAV)
    return _executor(tmp_path, config=config, clock=clock or (lambda: at + timedelta(minutes=2)), gate=gate)


def _write_series_start(tmp_path, start):
    """`exec/series-start` as the operator writes it: `start`'s instant as its one line, a string written as it stands, or
    no file for None. Spelled as the procedures spell it, never through the module's constant: the operator writes it."""
    path = exec_dir(tmp_path) / "series-start"
    path.parent.mkdir(parents=True, exist_ok=True)
    if start is None:
        path.unlink(missing_ok=True)
    else:
        path.write_text(start if isinstance(start, str) else f"{start:%Y-%m-%dT%H:%M:%SZ}\n")
    return path


def _tracking_states(tmp_path, boundary=_TRACK_EVAL, series_start=_TRACK_LEAD, **kwargs):
    """Fire one boundary alert against a fresh executor and return (kill-file-exists, states), with `exec/series-start`
    written by `_write_series_start` -- the journal's first boundary unless the case names another."""
    _write_series_start(tmp_path, series_start)
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    _tracking_executor(tmp_path, at=boundary, **kwargs).on_boundary(boundary)
    return _kill_file(tmp_path).exists(), metrics.tracking


# --- the cache's restored orders and positions (spec 00120 D6 to D10, D12) ------------------------


def _cache_config(tmp_path, enabled=True):
    return _config(tmp_path, cache=CacheSettings(enabled=enabled))


def _restored_order(client_order_id="O-restored", *, filled=None, quantity="0.001"):
    """The Cache's copy of an order a previous process placed, restored under this engine's own id and
    the txid it recorded, with the previous process's fills applied when `filled` is given."""
    order = _resting_limit_order(client_order_id, quantity=quantity, venue_order_id=_TXID)
    if filled is not None:
        order.apply(_fill(client_order_id, filled, venue_order_id=VenueOrderId(_TXID), trade_id="T-before"))
    return order


def _unaccepted_order(client_order_id):
    head = (_TRADER_ID, _STUB_STRATEGY_ID, InstrumentId.from_str(INSTRUMENT_IDS["BTC/EUR"]), ClientOrderId(client_order_id))
    order = LimitOrder(
        *head, OrderSide.BUY, Quantity.from_str("0.001"), Price.from_str("30000.0"), TimeInForce.GTC,
        False, False, False, UUID4(), 0,
    )  # fmt: skip
    order.apply(OrderSubmitted(*head, _ACCOUNT_ID, UUID4(), 0, 0))
    assert order.venue_order_id is None
    return order


# --- the one door: a restored row read by `_read_id` and answered by the venue's report alone ---------

_OTHER_TXID = "OOTHER-ORDER-000009"

_EXTERNAL = StrategyId("EXTERNAL")

_SPOT_CLOSE = _intent(side="sell", action="close", notional_eur=None, qty=0.001)


# --- the boundary's cycle plan: the book read, the table, the window, the carry, the record, the gap gauge ---

RUNG2 = Path(__file__).parent / "fixtures" / "rung2"

_RUNG2_12Z = datetime(2026, 10, 5, 12, 0, tzinfo=timezone.utc)  # the fixture's cycle_ts


def _rung2_venue() -> dict:
    return json.loads((RUNG2 / "venue-12.json").read_text())


def _rung2_record(tmp_path: Path, **changes) -> Path:
    """The fixture's cycle record with `changes`, written beside the case: a later `cycle_ts` moves the 4-hourly
    snapshots with it and re-dates the daily ones, so the copy still validates."""
    record = from_json((RUNG2 / "cycle-12.json").read_text())
    if "cycle_ts" in changes:
        at = changes["cycle_ts"]
        shift = at - record.cycle_ts
        daily_last = at.replace(hour=0) - timedelta(days=1)
        changes["snapshots"] = tuple(
            dataclasses.replace(s, first_ts=s.first_ts + shift, last_ts=s.last_ts + shift)
            if s.grid == "240"
            else dataclasses.replace(s, first_ts=daily_last - (s.last_ts - s.first_ts), last_ts=daily_last)
            for s in record.snapshots
        )
        changes.setdefault("started_at", record.started_at + shift)
        changes.setdefault("completed_at", record.completed_at + shift)
    record = dataclasses.replace(record, **changes)
    path = tmp_path / "records" / f"cycle-{record.cycle_ts:%Y%m%d%H}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(to_json(record))
    return path


def _journal_cycle_record(tmp_path: Path, record_path: Path) -> CycleRecord:
    record = from_json(record_path.read_text())
    day = tmp_path / "journal" / f"{record.cycle_ts:%Y-%m-%d}"
    day.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(record_path, day / f"cycle-{record.cycle_ts:%H}.json")
    return record


def _accum_doc(at: datetime, status: str, **fields) -> dict:
    doc = dict.fromkeys(("nav", "eur_total", "eur_free", "equity_eur", "hwm_eur", "drawdown_bps", "day_loss_bps"))
    return (
        doc
        | {
            "schema_version": ACCUM_SCHEMA_VERSION,
            "cycle_ts": at.isoformat(),
            "drafted_at": at.isoformat(),
            "status": status,
            "day_loss_hold": False,
            "plan_id": None,
            "legs": [],
        }
        | fields
    )


def _boundary_executor(
    tmp_path,
    *,
    record_path,
    holdings,
    eur_total,
    eur_free,
    now,
    statuses=None,
    earn=None,
    series=(),
    plan_cap=1000.0,
    cache_ordermin=None,
    listed_floors=None,
    venue_orders=None,
    **settings,
):
    """An executor at a boundary whose cycle record is `record_path`'s, journaled under its own day: the venue truth
    is `venue-12.json`'s instruments, `cache_ordermin` overriding those floors and `listed_floors` being the book's,
    the book every `INSTRUMENT_IDS` symbol -- 0.0 where `holdings` names none, as `read_venue_book` answers all twelve
    -- and every leg `TRADING` but the ones `statuses` names. `series` is the equities of the boundaries before it,
    oldest first, journaled as their `ok` draft records, the equity series started at the first of them; with none,
    the boundary's mark starts it."""
    record = _journal_cycle_record(tmp_path, record_path)
    for i, equity in enumerate(series):
        at = record.cycle_ts - timedelta(hours=4 * (len(series) - i))
        write_accum_record(tmp_path / "journal", at, _accum_doc(at, "ok", equity_eur=equity))
    if series:
        _start_series(tmp_path, record.cycle_ts - timedelta(hours=4 * len(series)))
    venue = _rung2_venue()["state"]
    instruments = {
        entry["instrument_id"]: _fake_instrument(
            entry["instrument_id"],
            ordermin=(cache_ordermin or {}).get(symbol, entry["ordermin"]),
            lot_step=entry["lot_step"],
            tick_size=entry["tick_size"],
        )
        for symbol, entry in venue["instruments"].items()
    }
    client = StubClient(StubCache(instruments=instruments, balances=venue["balances"]))
    clock = _Clock(now)
    listed = dict.fromkeys(INSTRUMENT_IDS, "TRADING") | dict(statuses or {})
    ex = _executor(
        tmp_path,
        client=client,
        clock=clock,
        config=_config(tmp_path, exec_max_plan_notional_eur=plan_cap, **settings),
        venue_holdings=_VenueHoldings(
            dict.fromkeys(INSTRUMENT_IDS, 0.0) | dict(holdings),
            eur_total=eur_total,
            eur_free=eur_free,
            earn=earn,
            ordermin=listed_floors,
        ),
        instrument_statuses=lambda: dict(listed),
        venue_orders=venue_orders,
    )
    return ex, client, clock


def _series_start_path(tmp_path: Path) -> Path:
    # Spelled as the owner's procedures spell it, never through the module's constant: the re-mint is a hand `rm`.
    return exec_dir(tmp_path) / "equity-series-start"


def _start_series(tmp_path: Path, at: datetime) -> None:
    _series_start_path(tmp_path).parent.mkdir(parents=True, exist_ok=True)
    _series_start_path(tmp_path).write_text(f"{at.isoformat()}\n")


def _accum(tmp_path: Path, when: datetime = _RUNG2_12Z) -> dict:
    return read_accum_record(accum_record_path(tmp_path / "journal", when))


def _ticks(ex, clock, n: int) -> None:
    for _ in range(n):
        ex.on_timer(clock.now)
        clock.now += timedelta(seconds=5)


def _only(*symbols: str) -> dict[str, float]:
    """The fixture's targets with every leg but `symbols` at 0.0."""
    targets = from_json((RUNG2 / "cycle-12.json").read_text()).final_targets
    return {symbol: weight if symbol in symbols else 0.0 for symbol, weight in targets.items()}


def _the_ten_at(weight: float) -> dict[str, float]:
    return {symbol: weight if symbol.endswith("/EUR") else 0.0 for symbol in INSTRUMENT_IDS}


def _left_pending_cancel(*, stamped_at: datetime | None = None):
    """An order the startup pass cancels and the venue has not answered, in flight in the Cache's terms, its last
    event at `stamped_at`, or with no stamp to read."""
    order = _open_order("O-left-by-the-last-process", venue_order_id="OLEFT-AAAAA-BBBBBB")
    order.is_inflight = True
    if stamped_at is not None:
        order.ts_last = _unix_nanos(stamped_at)
    return order
