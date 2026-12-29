"""The single venue-mutating module (spec 00090, the D4 walk test's anchor): every place this
engine talks to the venue lives here -- `submit_order`, `cancel_order`, and the `order_factory`
that builds what they carry. Two properties are structural rather than conventional:

- **The gate is TAKEN, never held.** `_submit` evaluates the gate itself, as its first act,
  immediately before the venue call, and takes no verdict parameter. There is no permission token a
  caller could hold while the arm file, the kill file or the venue change underneath it.
- **The ledger write PRECEDES the venue call.** The write-ahead row lands before `submit_order`,
  and a write that fails refuses the submission -- so a fill can never exist without a record of
  the order that produced it.

Refusal by default: every error, ambiguity or absent input on this path ends in "no order". A raise
becomes a journaled refusal here and never propagates out of a submission site, where an unhandled
exception has no safe direction. The one thing that is NOT a refusal is an outcome the venue never
established -- that is `ambiguous`, and saying "refused" there would be a claim this process cannot
make. An ambiguous intent's ROW says `ambiguous` too, which is one of
`execledger._OPEN_ORDER_STATES`: the record has to keep pointing at a possibly-live order.

Every ledger scanner call site is handed an aware-UTC `now` (`_aware_utc`): `execledger._day_dirs`
takes its window from `now.date()`, so a caller-tz `now` would slide the dedup window off
the day the records are actually filed under.
"""

from __future__ import annotations

import asyncio
import json
import math
import os
import re
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

from nautilus_trader.common import SocketState
from nautilus_trader.model import (
    AccountId,
    AccountType,
    BookType,
    ClientOrderId,
    InstrumentId,
    OrderSide,
    OrderStatus,
    TimeInForce,
    Venue,
    VenueOrderId,
)

from cli.config import EngineConfig
from cli.engine.accumledger import (
    ACCUM_SCHEMA_VERSION,
    accum_record_path,
    accum_records_since,
    read_accum_record,
    validate_accum_record,
    venue_books,
    write_accum_record,
)
from cli.engine.draftplan import (
    Constraints,
    LegDecision,
    assemble_plans,
    decide_leg,
    plan_document,
    trim_buys_to_cash,
    trim_to_plan_cap,
)
from cli.engine.errors import EngineError, EngineJournalError
from cli.engine.execgate import KILL_FILE, ExecutionGate, GateLevel, GateVerdict, exec_dir
from cli.engine.execledger import (
    _OPEN_ORDER_STATES,
    FLAT_TOLERANCE,
    append_plan_entry,
    append_submitted_row,
    closed_submitted_rows,
    exec_record_path,
    exec_records_through,
    ledgered_intent_keys,
    ledgered_plan_ids,
    open_submitted_rows,
    pending_plan_intents,
    read_exec_record,
    update_plan_intent,
    update_submitted_row,
    write_exec_record,
)
from cli.engine.feeders import CycleStages
from cli.engine.instruments import EUR_CODES, INSTRUMENT_IDS, BelowMinimum, SizedOrder, _floor_to_step, exact_float, size_order
from cli.engine.journal import CycleRecord, from_json, require_comparable_cycle_ts, validate_record
from cli.engine.probeplan import (
    MODES,
    PLAN_FILENAME,
    ProbeIntent,
    ProbePlanError,
    _extends_margin,
    extends_margin,
    margin_floor_refusals,
    parse_plan,
    plan_refusals,
)
from cli.engine.store import BASKET
from cli.engine.tracking import extract_fills, realized_drift
from cli.engine.venuestate import (
    InstrumentConstraints,
    held_ordermin,
    reconciliation_booked_positions,
    reconciliation_tagged_orders,
    venue_state_from_cache,
)
from cli.logging import get_logger

logger = get_logger("engine.executor")

_TICK_SECONDS = 5.0
_QUOTE_WAIT = timedelta(seconds=30)
# The escalation envelope's remaining constants live here rather than at their use sites so the
# whole risk surface of the order path reads in one block. `_QUOTE_SILENCE`, `_TIME_BOX`,
# `_MAX_REPRICES`, `_MAX_IOC_ATTEMPTS` and `_REST_CANCEL_OFFSET` bound the reprice/IOC ladder; the
# two marker tuples classify the venue's own error text on an order event.
_QUOTE_SILENCE = timedelta(seconds=30)
# The depth `on_book_deltas`' book is subscribed at: one Kraken's `book` channel takes -- at any other the adapter logs
# one WARN and subscribes nothing -- and the shallowest whose book a thin pair changes inside `_QUOTE_SILENCE` (spec
# 00178 D2).
_BOOK_DEPTH = 100
_TIME_BOX = timedelta(minutes=15)
# A liveness bound on this process's OWN bookkeeping: how long a cancel or
# an IOC may sit without the venue answering either way. Past it the intent is ambiguous, because an
# unanswered order is exactly an unknown venue outcome -- and without the bound the intent parks
# forever, which leaves `self._plan` non-None and makes the executor ignore every later plan file
# until a restart: a dead engine that looks alive. It bounds too, as a trading behaviour, a resting
# order with no acceptance and nothing filled since its submission: past it the order is revoked by a
# cancel by its client order id (`_poll`), a healthy acceptance slower than the bound among them.
_ACK_WAIT = timedelta(seconds=30)
# How long after its last event an order reading in flight still holds the bare client's signed requests off. The
# library's in-flight check asks the venue about such an order `inflight_check_retries` times and then stops for good
# -- under `RETAIN_UNRESOLVED` leaving it in flight, across every restart -- so past its whole ladder nothing of the
# execution client's can race a bare read for the key's nonce. `tests/test_engine_node.py` holds this above the ladder
# `_exec_engine_config` states.
_INFLIGHT_SETTLED = timedelta(seconds=60)
_MAX_REPRICES = 5
_MAX_IOC_ATTEMPTS = 3
_REST_CANCEL_OFFSET = 0.05
# How long after its boundary an intent of the cycle plan may still start (`_start_intent`); one that has not started by
# then carries to the next boundary. The latest start, its `_TIME_BOX` and three IOC attempts each bounded by `_ACK_WAIT`
# end every order by about B+3h47, before the next boundary's cycle can hold the event loop.
_SUBMISSION_WINDOW = timedelta(hours=3, minutes=30)
# What the cycle plan's buys leave of the sleeve's free cash, for the fees of the plan it bounds; the rung-2 helper's
# `CASH_RESERVE_EUR` is its own.
_LOOP_CASH_RESERVE_EUR = 10.0
# How long a socket endpoint may stay reported down before the watchdog freezes the loop
# (`_watch_sockets`): the execution socket drops about hourly on this wheel and reports back within
# three seconds, and a freeze on that blip would cancel a resting maker order every hour.
_SOCKET_DOWN_GRACE = timedelta(seconds=30)
# The overfill trips compare a SUM of per-fill floats against a single sized float, so an exactly
# complete order routinely lands a rounding over or under what it asked for, the wider the larger the
# order. Half of 1e-8, the smallest quantity Kraken lets any leg express: the rounding of a million
# units stays inside it, and a fill one unit over still trips.
_OVERFILL_TOLERANCE = 5e-9
# What the in-process backstop journals when it refuses. The kill FILE is the durable latch and the
# gate's own input; this is what is left when the file could not be written, and it says so.
_TRIPPED_REFUSAL = "the kill switch tripped in this process"
# The write-once record of when the equity series began, the `cycle_ts` of the first boundary that
# marked equity, written by that mark. It bounds both the high-water mark's scan and the day-loss base,
# so the owner re-mints the series by removing it -- after a deposit or a withdrawal taken with the loop
# paused, or a drawdown trip's post-mortem -- and the next mark writes it again; nothing here rewrites it.
EQUITY_SERIES_FILE = "equity-series-start"
# The tracking series' first boundary, beside the arm and kill files: written by the operator at rung 3's entry and after
# each attended act on the book, and only read here.
TRACKING_SERIES_START_FILE = "series-start"
_TRACKING_SERIES_START_LINE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\n?")
# The two drawdown trips, in basis points of the cycle record's NAV, the book the draft sizes, never of
# the account's equity, whose EUR above the book would dilute every loss: a fall from the series'
# high-water mark that latches the kill switch, and a UTC day's loss that holds opens for the rest of
# that date.
_DRAWDOWN_KILL_BPS = 1500
_DAY_LOSS_HOLD_BPS = 300
# The draft record's figures a boundary's equity mark writes (`_mark_equity`).
_MARK_FIGURES = ("equity_eur", "hwm_eur", "drawdown_bps", "day_loss_bps", "day_loss_hold")
_KRAKEN_ERROR_MARKERS = ("EOrder:", "EGeneral:", "EAccount:")
_POST_ONLY_MARKER = "POST_ONLY_REJECTED:"
# The terminal order events the execution engine can MINT rather than receive, carrying `reconciliation=True`: its
# reconciliation publishes one where a venue report rather than an order event closes an order, and under
# `RESOLVE_LOCALLY`, past `inflight_check_retries`, it stops waiting on an unanswered in-flight order and publishes one
# of these itself. `OrderFilled` carries the same flag and is deliberately absent -- `_on_order_event` says why.
#
# `OrderFillVoided` carries it too and is absent for a different reason: it cannot be dispatched to
# a strategy here at all. The only route to one at this venue is the mass-status reconciliation the
# node runs before it starts the trader, so no handler is subscribed when it publishes; what reaches
# this engine is the venue order the library already lowered, and `_reconcile_finished_rows` is what
# reads it (spec 00100 D16).
_RECONCILED_TERMINALS = frozenset({"OrderRejected", "OrderCanceled", "OrderExpired"})
# What the execution engine publishes instead under `RETAIN_UNRESOLVED` when a cancel or a modify times out: the
# rejection of its own command, flagged, the order restored to the status it had. Read by name and flag, never by
# the reason text, which is upstream's.
_RECONCILED_REFUSALS = frozenset({"OrderCancelRejected", "OrderModifyRejected"})
_UNANSWERED = _RECONCILED_TERMINALS | _RECONCILED_REFUSALS
# What an ADOPTED order's row writes as its state, on BOTH paths that write one -- the startup
# reconciliation and the live external stream -- taken from `execledger._ROW_STATES`' existing names
# rather than minting one.
#
# Keyed on the order's own status, never on an event class name, and that is the whole point: the
# library's closed statuses are a finite declared set, so this map can be PROVEN total over them and
# is; a class name is an open string space where no such proof is even expressible. It also reaches
# what no event could -- the commonest closed-while-down shape is a cancel with zero fills, which
# publishes no event this process is alive to hear and leaves no quantity delta to notice it by.
#
# A status outside the map leaves the row's state untouched rather than minting one, since `_store`
# refuses a state outside `_ROW_STATES` and a raise here would cost the caller its pass. The open
# statuses fall through that way on purpose: an order the venue REFUSED to move -- a rejected
# cancel, a stale ack the state machine declined -- is still resting, and its row has to keep
# pointing at a possibly-live order.
#
# `canceled` makes no we-requested claim -- nothing here can tell a venue cancel from one this
# engine sent -- and `VOIDED`, the venue undoing an order's fills, reads `venue_canceled` for the
# reason `EXPIRED` does: the venue ended it and this engine did not ask.
_ADOPTED_TERMINAL_STATES = {
    OrderStatus.FILLED: "filled",
    OrderStatus.CANCELED: "canceled",
    OrderStatus.EXPIRED: "venue_canceled",
    OrderStatus.VOIDED: "venue_canceled",
    OrderStatus.REJECTED: "rejected",
    OrderStatus.DENIED: "rejected",
}

_H4 = 4
# What a complete ISO week holds -- derived, not the literal 42, so the two halves of the sentence
# cannot drift apart.
_WEEK_BOUNDARIES = 7 * (24 // _H4)
# The MODEL's key space: the ten EUR bases. `final_targets` is symbol-keyed TWELVE (the two /BTC
# legs ride in it at 0.0) while a journaled `closes` is base-keyed TEN, so a record's targets are
# contracted to these before any drift arithmetic -- `drift_bps` indexes closes by the key it finds
# in the targets, and handed the raw record it raises KeyError on the first /EUR symbol. Taken from
# BASKET so this and `tracking.extract_fills` are provably the same ten.
_MODEL_BASES = frozenset(symbol.split("/")[0] for symbol in BASKET if symbol.endswith("/EUR"))
# What the tracking trip publishes about the most recently closed week. The alphabet starts at 1 on
# purpose: this gauge is registered on first use, and a 0 -- eager or accidental -- would render as
# a legitimate reading on the board rather than as the absence it is.
_TRACKING_DISARMED = 1
_TRACKING_UNSCORED = 2
_TRACKING_WITHIN_BAND = 3
_TRACKING_BREACHED = 4

_VENUE = Venue("KRAKEN")
# The instrument-id -> symbol direction, for labelling a fill's metric. Inverted from the ratified
# map rather than string-split off the id, so an id this engine never ratified raises instead of
# inventing a label.
_SYMBOL_BY_INSTRUMENT_ID = {instrument_id: symbol for symbol, instrument_id in INSTRUMENT_IDS.items()}
# The one symbol a traded coin's spot balance is counted under by the venue's holdings read, its EUR pair, so a base
# with two pairs is counted once.
_SPOT_SYMBOL_BY_BASE = {symbol.split("/")[0]: symbol for symbol in INSTRUMENT_IDS if symbol.endswith("/EUR")}
# The startup pass's and the re-read pass's reads of the venue's orders run on the node's main thread,
# on the tick, and the refused cancel's settle's on an order event inside a running plan, so this bound
# is also the longest any of them can hold that thread. The client's own request timeout is no bound:
# it retries with backoff underneath it.
_VENUE_READ_TIMEOUT_SECONDS = 30.0
# How far before the earliest row's boundary that read reaches. A row's order is submitted after the
# boundary it is filed under; the margin covers clock skew against the venue, not a real gap.
_VENUE_READ_MARGIN = timedelta(hours=1)
# How many ticks the re-read pass may fail to read the venue before it stops asking: the sockets'
# return says the host's network is back, not that Kraken's REST edge answers yet, and a pass that
# asked on every tick until it did would be the retry storm the engine runbook's socket section
# forbids. Past the budget the rows keep their state and the line names the hand cancel.
_REREAD_ATTEMPTS = 3
# The idle cadence the gate is re-evaluated and its readings republished at, against the kill-switch
# rule's `for: 5m`: a refresh, a scrape and the rule's evaluation are a minute each at most, so a
# switch removed on an idle engine reaches the rule within three minutes, and one removed inside the
# first two minutes of the rule's pending period pages no one. While a plan runs the tick evaluates
# anyway. The refresh moves no heartbeat: `_ExecGauges.update`'s `heartbeat` says why.
_GATE_REFRESH = timedelta(seconds=60)
# Why a row that names no venue order cannot be matched after a restart: written into the row as the
# `what` of its `ambiguous` event, and compared there so a later restart does not append it again.
_NO_VENUE_ORDER_ID = "no Kraken order id is recorded for it, so a restart cannot match it to a venue order"
# The spot sell check's and the mixed-inventory check's one refusal while `_venue_book` is None.
_BALANCES_UNREAD = "the venue's balances have not been read in this process"

# --- the hooks: module-level, installed by command.run() ------------------------------------------

# Module-level, None-safe, installed by command.run() -- the `cycle.set_metrics_sink` pattern. Left
# unset (the default), every call below is a no-op, so a one-shot subcommand or a test that never
# installs them runs unaffected.
_publish_verdict = None
_metrics = None


def set_executor_hooks(*, publish_verdict=None, metrics=None) -> None:
    """Install (or clear, with the defaults) the executor's telemetry hooks: `publish_verdict` is
    called `(verdict, evaluated_at=..., heartbeat=...)` after EVERY gate evaluation, `metrics` is a
    `command._ExecutionMetrics` or an object with its methods. Neither can affect an order -- both
    are wrapped."""
    global _publish_verdict, _metrics
    _publish_verdict = publish_verdict
    _metrics = metrics


def _publish(verdict: GateVerdict, evaluated_at: datetime, *, heartbeat: bool = True) -> None:
    if _publish_verdict is None:
        return
    try:
        _publish_verdict(verdict, evaluated_at=evaluated_at, heartbeat=heartbeat)
    except Exception:
        logger.exception("executor verdict hook raised -- continuing")


def _inc_order(outcome: str) -> None:
    if _metrics is None:
        return
    try:
        _metrics.inc_order(outcome)
    except Exception:
        logger.exception("executor metrics hook raised -- continuing")


def _set_resting_age(mode: str, seconds: float) -> None:
    if _metrics is None:
        return
    try:
        _metrics.set_resting_age(mode, seconds)
    except Exception:
        logger.exception("executor metrics hook raised -- continuing")


def _inc_external(disposition: str) -> None:
    if _metrics is None:
        return
    try:
        _metrics.inc_external(disposition)
    except Exception:
        logger.exception("executor metrics hook raised -- continuing")


def _set_tracking_state(state: int) -> None:
    if _metrics is None:
        return
    try:
        _metrics.set_tracking_state(state)
    except Exception:
        logger.exception("executor metrics hook raised -- continuing")


def _set_gap(symbol: str, eur: float) -> None:
    if _metrics is None:
        return
    try:
        _metrics.set_gap(symbol, eur)
    except Exception:
        logger.exception("executor metrics hook raised -- continuing")


def _set_equity(value: float) -> None:
    if _metrics is None:
        return
    try:
        _metrics.set_equity(value)
    except Exception:
        logger.exception("executor metrics hook raised -- continuing")


def _set_drawdown(bps: float) -> None:
    if _metrics is None:
        return
    try:
        _metrics.set_drawdown(bps)
    except Exception:
        logger.exception("executor metrics hook raised -- continuing")


def _set_frozen(flag: bool) -> None:
    if _metrics is None:
        return
    try:
        _metrics.set_watchdog_frozen(flag)
    except Exception:
        logger.exception("executor metrics hook raised -- continuing")


def _set_boundary_not_drafted(flag: bool) -> None:
    if _metrics is None:
        return
    try:
        _metrics.set_boundary_not_drafted(flag)
    except Exception:
        logger.exception("executor metrics hook raised -- continuing")


# --- the pure helpers -----------------------------------------------------------------------------


def _liquidity(side) -> str:
    """The venue's own NAME for a fill's liquidity side -- `LiquiditySide.name`, so the forensic row
    and the metric label both read `MAKER`/`TAKER`/`NO_LIQUIDITY_SIDE` rather than a number.

    Anything the enum cannot name is recorded verbatim and logged: this sits on the write-ahead path
    where a raise costs the fill its row, so an unnameable side is never allowed to become an
    exception. `tracking.py` refuses a liquidity outside the venue's own names downstream, where a
    refusal is affordable."""
    name = getattr(side, "name", None)
    if isinstance(name, str):
        return name
    logger.warning("fill carries an unrecognisable liquidity side %r -- recording it verbatim", side)
    return str(side)


def _fee_eur(commission) -> float | None:
    """One fill's commission in EUR, or `None` when it is denominated in anything else.

    A fee is NEVER summed across currencies: the counter this feeds is EUR by name, and a `/BTC`
    leg's BTC-denominated commission added to it would be a number with no unit. Converting one
    needs the BTC/EUR close (`cli.engine.instruments.fx_eur_notional`, the one proven conversion),
    which no fill event carries -- so the honest answer here is "not a EUR fee", logged."""
    code = getattr(getattr(commission, "currency", None), "code", None)
    if code not in EUR_CODES:
        logger.warning("fill commission is denominated in %s, not EUR -- it is left out of the EUR fee total", code)
        return None
    return float(commission)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _aware_utc(now: datetime) -> datetime:
    if not isinstance(now, datetime) or now.utcoffset() is None:
        raise EngineError(f"now must be an aware datetime, got {now!r}")
    return now.astimezone(timezone.utc)


def _boundary(now: datetime) -> datetime:
    """The most recent 00/04/08/12/16/20 UTC boundary <= `now` -- which exec record this plan's
    rows are filed under. A local copy of `cli.engine.node.most_recent_boundary`'s arithmetic:
    importing node here would be an import cycle, since node imports this module."""
    now = _aware_utc(now)
    return now.replace(hour=now.hour - now.hour % _H4, minute=0, second=0, microsecond=0)


def size_probe_order(target_qty: float, touch_price: float, constraints: InstrumentConstraints) -> SizedOrder | BelowMinimum:
    """THE sizing call site (spec 00090 D8): every probe order is sized here, on the constraints
    `venue_state_from_cache` froze and the committed costmin, through the one proven size_order. The comparison this
    module makes is EUR-denominated end to end (an EUR intent notional, an EUR-quoted touch), so the
    guard T0138 holds lands immediately where the notional meets constraints.costmin: a floor
    denominated in anything but EUR must never be compared here -- a /BTC leg's 2e-05 BTC floor
    against a EUR notional passes everything silently (the fail-open defect)."""
    if constraints.costmin_quote != "EUR":
        raise EngineError(
            f"{constraints.symbol}: costmin is denominated in {constraints.costmin_quote!r} but this "
            "path compares an EUR notional against it -- refusing a cross-denomination comparison "
            "(convert through fx_eur_notional before sizing a non-EUR-quoted leg)"
        )
    return size_order(
        target_qty,
        touch_price,
        ordermin=constraints.ordermin,
        costmin=constraints.costmin,
        lot_step=constraints.lot_step,
        tick_size=constraints.tick_size,
    )


def _as_price(raw) -> float | None:
    """A usable touch, or None. Anything non-numeric, non-finite or non-positive is not a price --
    and a tick that carries one is not a quote, so it neither prices an order nor counts as the
    liveness that holds the quote-silence guard open."""
    try:
        value = exact_float(raw)
    except TypeError, ValueError:
        return None
    return value if math.isfinite(value) and value > 0 else None


def _level_permits(level: str, intent: ProbeIntent) -> bool:
    """An OPEN intent needs the full level; a CLOSE intent is permitted at reduce-only too -- the
    restart hold exists to let the engine flatten, not to trap it."""
    if intent.action == "close":
        return level in (GateLevel.REDUCE_ONLY, GateLevel.FULL)
    return level == GateLevel.FULL


def _spot_balance(balances: dict, base: str) -> float:
    """What `balances` holds of `base`, or 0.0 when no spelling of it is present: a
    code is `base`'s when `resolve_base` maps it there, the rule `read_venue_holdings` reads the
    balances by, so Kraken's `XDG` is DOGE and `XBT` BTC. Raises on a present-but-unreadable value --
    the caller turns that into a refusal, because a balance this process cannot parse is not a
    balance it may reason about."""
    from cli.engine.flatten import resolve_base

    bases = frozenset((base,))
    for code, value in balances.items():
        if resolve_base(code, bases) == base:
            return float(value)
    return 0.0


def _ordered_qty(row: dict) -> float:
    """What the ledger says an order was submitted for -- the only figure the per-order overfill
    trip may trust, because an order a PREVIOUS process placed is knowable no other way. A row
    carrying no readable qty reads 0.0, so any fill on it trips: a fill this process cannot bound is
    exactly the divergence the trip exists for, and a row shaped like that is not one to reason
    from."""
    try:
        return float(row.get("order", {}).get("qty"))
    except AttributeError, TypeError, ValueError:
        return 0.0


def restored_fill_state(order) -> str:
    """How far a restored order has filled, read off `filled_qty` against `quantity` and never off its
    status: reconciliation appends `OrderAccepted(reconciliation=True)` to a partially filled restored
    order, since Kraken's `open` maps to ACCEPTED whatever `vol_exec` says, so the status reads open
    where the fills say partial."""
    filled = float(order.filled_qty)
    if filled >= float(order.quantity) - _OVERFILL_TOLERANCE:
        return "filled"
    return "partial" if filled > _OVERFILL_TOLERANCE else "open"


def _minted_terminal(order) -> bool:
    """Whether `order` was closed by a terminal the execution engine minted rather than received: it
    is closed and an event in its history is one of `_RECONCILED_TERMINALS` carrying the
    `reconciliation` flag -- the set the two minted arms key on; an `OrderFillVoided` carries the
    flag from the venue's own report and is not one. The history, not the last event: the state
    machine refuses a venue's later cancel ack of an order already closed but applies a later fill,
    which leaves a whole fill FILLED and a partial one CANCELED with `last_event` `OrderFilled`, so a
    last-event test would drop from the re-read pass the maker order that part-filled during the
    cut, the one it exists for. A stand-in without those attributes reads as not minted."""
    if order is None or not bool(getattr(order, "is_closed", False)):
        return False
    events = getattr(order, "events", None)
    return any(
        type(event).__name__ in _RECONCILED_TERMINALS and bool(getattr(event, "reconciliation", False))
        for event in (events() if callable(events) else ())
    )


_COMMAND_ANSWERS = {
    "OrderPendingCancel": frozenset({"OrderCancelRejected"}),
    "OrderPendingUpdate": frozenset({"OrderModifyRejected", "OrderUpdated"}),
}
_VENUE_HOLDS = frozenset({"OrderAccepted", "OrderFilled"})


def _cancel_unanswered(order) -> bool:
    """Whether `order` is open, out of flight and its last cancel or modify got no unflagged answer that an acceptance
    or a fill precedes, ahead of a flagged event."""
    if order is None or not bool(getattr(order, "is_open", False)) or bool(getattr(order, "is_inflight", False)):
        return False
    events = getattr(order, "events", None)
    history = list(events()) if callable(events) else []
    for at in range(len(history) - 1, -1, -1):
        answers = _COMMAND_ANSWERS.get(type(history[at]).__name__)
        if answers is None:
            continue
        held = any(type(event).__name__ in _VENUE_HOLDS for event in history[:at])
        for event in history[at + 1 :]:
            if bool(getattr(event, "reconciliation", False)):
                return True
            if held and type(event).__name__ in answers:
                return False
            held = held or type(event).__name__ in _VENUE_HOLDS
        return True
    return False


def _unread_what(venue_order_id: str) -> str:
    """The `what` of the `ambiguous` mark on a row whose txid (`_read_id`) the venue read does not return."""
    return f"the venue's order read has no order {venue_order_id}"


def _mark_what(row: dict, venue_order_id: str | None) -> str:
    """The `what` of `_mark_unmatched`'s mark on `row` read by `venue_order_id`, the executor's `_read_id`."""
    return _unmatchable_what(row) if venue_order_id is None else _unread_what(venue_order_id)


def _marked_unmatched(row: dict, what: str) -> bool:
    """Whether `row` carries `_mark_unmatched`'s `ambiguous` event for `what`. The strand's `ambiguous`
    event carries another `what`."""
    return any(isinstance(e, dict) and e.get("type") == "ambiguous" and e.get("what") == what for e in row.get("events") or ())


def _venue_order_id_of(order_or_event) -> str | None:
    venue_order_id = getattr(order_or_event, "venue_order_id", None)
    return None if venue_order_id is None else str(venue_order_id)


def _row_venue_order_ids(row: dict) -> set[str]:
    return {
        event["venue_order_id"]
        for event in row.get("events") or ()
        if isinstance(event, dict) and isinstance(event.get("venue_order_id"), str) and event["venue_order_id"]
    }


def _row_venue_order_id(row: dict) -> str | None:
    """The Kraken txid this row's order was accepted under, read off the row's own events: the
    acceptance, or a fill where no acceptance reached the ledger.

    None when no event carries one, and None when two disagree: a row naming two venue orders vouches
    for neither, so it is handled as a row that names none, and `_unmatchable_what` says which of the
    two it is."""
    found = _row_venue_order_ids(row)
    return next(iter(found)) if len(found) == 1 else None


def _unmatchable_what(row: dict) -> str:
    """The `what` of the `ambiguous` mark on a row the executor's `_read_id` gives no txid. Sorted, so a
    later restart writes the same text and `_mark_unmatched` finds its mark already there."""
    found = sorted(_row_venue_order_ids(row))
    if len(found) < 2:
        return _NO_VENUE_ORDER_ID
    return (
        f"its events record {len(found)} different Kraken order ids ({', '.join(found)}), so a restart cannot tell "
        "which venue order is its own"
    )


def _row_label(row: dict, venue_order_id: str | None) -> str:
    """How a log line or a kill reason names a row's order: the id this engine keys it by, and the
    txid an operator finds it under on Kraken's own pages when the row recorded one."""
    own = row["client_order_id"]
    return own if venue_order_id is None else f"{own} (Kraken {venue_order_id})"


# The ends `_log_intent_end` writes at INFO, each a completed intent and no fault. `filled`, whose fills the library's
# own order events log, and `carried`, whose own INFO line in `_start_intent` names it, take none (spec 00178 D10).
_PASSED_ENDS = frozenset({"rest_cancel_ok", "rest_hold_expired", "rest_hold_venue_canceled"})
_UNLOGGED_ENDS = frozenset({"filled", "carried"})


def _log_intent_end(index: int, plan_id: str, pair: str, outcome: str, reasons) -> None:
    """An intent's end as its journal entry holds it, one line in the engine's log, written ahead of the entry."""
    if outcome in _UNLOGGED_ENDS:
        return
    log = logger.info if outcome in _PASSED_ENDS else logger.warning
    log("intent %d of plan %s (%s) ended %s %s", index, plan_id, pair, outcome, list(reasons))


# --- the venue reads ------------------------------------------------------------------------------


def _log_resting_outside_the_cache(label: str, report) -> None:
    """Pages a report Kraken lists open for a row whose order the Cache holds no open copy of (`_cached_order`
    withholds a minted-closed one): no sweep and no kill trip reaches it, only a hand cancel."""
    if report.order_status in _ADOPTED_TERMINAL_STATES:
        return
    logger.critical(
        "ledgered order %s rests at Kraken (%s) but this process's Cache does not hold it, so neither the startup "
        "pass nor a kill trip can cancel it -- cancel it by hand on Kraken's open-orders page",
        label,
        report.order_status.name,
    )


def read_venue_orders(since: datetime, *, base_url: str | None = None) -> list:
    """Every order the venue reports open, or closed since `since`, as the adapter's
    `OrderStatusReport`s: the startup pass's only source for an order the Cache cannot hold. The
    startup reconciliation reads closed orders and trades only inside its 720-minute lookback
    (`_exec_engine_config` in `cli/engine/node.py`), importing what closed there, and the ledger rows
    this read is for can reach back past it; nothing on the strategy's surface reaches the execution
    client's closed-order read, so this is a bare HTTP client beside that one, on the same trade
    credentials -- the construction `zcrypto engine flatten` uses. `base_url` is None on the
    engine, which is the venue's own.

    A second client on one key is a nonce hazard: the adapter serialises signed requests per client,
    so this client's can reach the venue out of order against the execution client's, and one of them
    is answered `Invalid nonce`. The startup pass therefore makes this read once, before this process
    has sent anything -- before its own cancels, and no plan is picked up before the pass has run --
    and never retries it; the re-read pass reads again on a tick with no intent live and no order
    of this process in flight in the Cache's terms that the library may still be asking the venue
    about (`_nothing_in_flight`), and `cancel_venue_order`
    follows it on the same terms -- at startup, after this read and before the classification's cancels
    through the strategy handle; the refused cancel's settle (`_settle_refused_cancel`) reads once at
    the refusal, its intent live, with the engine armed and no order of this process in flight on
    those terms. What those gates cannot see is the execution client's own signed token request while
    its socket is still reconnecting, or at startup the cancels a kill trip earlier in the same sweep
    has sent through the strategy handle: a collision there costs the library one reconnect attempt,
    the trip one of its cancels, the startup's cancel by txid its one send, refused with the CRITICAL
    that names the hand cancel, or the reader one try, and the library's retry of an `Invalid nonce`
    is unmeasured.

    The listing is cached into the client first because the order read resolves every row through
    that cache and its altname index: an open order it cannot resolve fails the whole read, and a
    closed one it cannot resolve is skipped. `asyncio.run` needs no event loop running on the calling
    thread: the node runs the strategy's timer callbacks and order events on its main thread, with
    no asyncio loop running there. If that ever changes, this raises and the caller fails closed.
    Anything short of a complete answer inside `_VENUE_READ_TIMEOUT_SECONDS` raises."""
    # Imported here rather than at the top: node.py imports this module.
    from cli.engine.node import _ACCOUNT_ID

    client = _bare_client(base_url)

    async def _read():
        for instrument in await client.request_instruments() or ():
            client.cache_instrument(instrument)
        return await client.request_order_status_reports(AccountId(_ACCOUNT_ID), start=since, open_only=False)

    return list(asyncio.run(asyncio.wait_for(_read(), timeout=_VENUE_READ_TIMEOUT_SECONDS)) or ())


def read_venue_fills(since: datetime, *, base_url: str | None = None) -> list:
    """The venue's own fills since `since`, as the adapter's `FillReport`s from Kraken's trade history, on
    a client of its own (`_bare_client`) and on `read_venue_orders`' terms: the withdrawal check's second
    source (spec 00120 D19), whose reason `_trades_cover` states. A timeout past
    `_VENUE_READ_TIMEOUT_SECONDS` raises, and an answer of None reads as no fills, which leaves the trip
    standing."""
    from cli.engine.node import _ACCOUNT_ID

    client = _bare_client(base_url)

    async def _read():
        for instrument in await client.request_instruments() or ():
            client.cache_instrument(instrument)
        return await client.request_fill_reports(AccountId(_ACCOUNT_ID), start=since)

    return list(asyncio.run(asyncio.wait_for(_read(), timeout=_VENUE_READ_TIMEOUT_SECONDS)) or ())


def cancel_venue_order(venue_order_id: str, instrument_id: str, *, base_url: str | None = None) -> None:
    """Cancel one order at the venue by its txid, on a client of its own (`_bare_client`) and on
    `read_venue_orders`' terms: the re-read pass's cancel of an order whose Cache copy reads closed by
    a terminal this engine minted or open on a cancel nobody answered, and the startup pass's of a
    restored order whose copy the library closed while Kraken lists it open; the strategy handle refuses
    to cancel a closed copy (`Cannot cancel order: state is ...`, sent nowhere). The listing is cached first because the client
    resolves the pair through it. Returns on the venue's answer without reading its `count` --
    `{"count": 0}` and `{"count": 1}` return alike, which the loopback cases pin -- and raises on a
    refusal the venue phrases as an error, `EOrder:Unknown order` for a txid already closed, or on
    anything short of an answer inside `_VENUE_READ_TIMEOUT_SECONDS`."""
    from cli.engine.node import _ACCOUNT_ID

    client = _bare_client(base_url)

    async def _cancel():
        for instrument in await client.request_instruments() or ():
            client.cache_instrument(instrument)
        await client.cancel_order(
            AccountId(_ACCOUNT_ID), InstrumentId.from_str(instrument_id), venue_order_id=VenueOrderId(venue_order_id)
        )

    asyncio.run(asyncio.wait_for(_cancel(), timeout=_VENUE_READ_TIMEOUT_SECONDS))


def _bare_client(base_url: str | None):
    """The bare `KrakenSpotHttpClient` the venue functions beside this one build, on the trade
    credentials -- the construction `zcrypto engine flatten` uses -- refused before it is built when
    the environment lacks them. `base_url` is None on the engine, which is the venue's own."""
    from nautilus_trader.adapters.kraken import KrakenSpotHttpClient

    # Imported here rather than at the top: node.py imports this module.
    from cli.engine.node import _credentials

    credentials = _credentials()
    if credentials is None:
        raise EngineError("the trade credentials are not in this environment")
    api_key, api_secret = credentials
    return KrakenSpotHttpClient(api_key=api_key, api_secret=api_secret, base_url=base_url)


@dataclass(frozen=True)
class VenueBook:
    held: dict[str, float]  # per INSTRUMENT_IDS symbol: spot plus signed margin
    balances: dict[str, float]  # per basket base, the CASH read's spot totals alone
    earn: dict[str, float]  # per basket base held under an earn or staking code, its total: the mark's, never held
    eur_total: float  # the spot EUR row's total and EUR.M's, no other EUR row: the equity mark's figure
    eur_free: float  # the spot EUR row's free, net of hold_trade: one bound of the cash budget
    read_at: datetime
    ordermin: dict[str, float] = field(default_factory=dict)  # per INSTRUMENT_IDS symbol, the listing's floor where it gave one

    def earn_refusal(self) -> str | None:
        """Why the draft may not read `held`, or None while `earn` holds nothing: a basket coin under an
        earn or staking code is outside the spot wallet, so a book short by it drafts a buy of coin the
        account holds, at every boundary. It refuses what the loop can draft and sell against, never
        what the account is worth, which the mark counts `earn` into. It names the first such base in
        sorted order and no code."""
        if not self.earn:
            return None
        base = min(self.earn)
        return (
            f"{self.earn[base]:.10g} {base} is held outside the spot wallet under an earn or staking code -- the book would "
            "read the leg short by it; move it back to spot"
        )


# EUR held under an earn code that `eur_total` counts (spec 00092 D2, D8): every other EUR row,
# `EUR.HOLD` among them, stays out of it. The pinned adapter reads `EUR.HOLD` as a currency of its
# own beside the spot `EUR`; a resting order's amount is the spot row's `hold_trade`, inside its
# `total`, with no `EUR.HOLD` row, and what such a row holds when one appears is unread.
_MARKED_EUR_EARN_CODES = frozenset({"EUR.M"})


def _listing_floors(instruments) -> dict[str, float]:
    listed = {str(instrument.id): instrument for instrument in instruments}
    floors: dict[str, float] = {}
    for symbol, instrument_id in INSTRUMENT_IDS.items():
        instrument = listed.get(instrument_id)
        floor = 0.0 if instrument is None or instrument.min_quantity is None else float(instrument.min_quantity)
        if floor > 0.0:
            floors[symbol] = floor
        else:
            logger.warning(
                "the venue's listing gives %s no ordermin -- the leg stays on the floor the engine loaded at its start", symbol
            )
    return floors


def read_venue_book(*, base_url: str | None = None) -> VenueBook:
    """The account's book from the venue's own two reads on a client each call builds for itself
    (`_bare_client`). `held` is what the account holds under every `INSTRUMENT_IDS` symbol: each margin
    position, signed by its side, under its instrument, and each traded coin's spot balance -- its
    total, the part held against a resting order included -- under the coin's EUR pair
    (`_SPOT_SYMBOL_BY_BASE`), so a base is counted once and `ETH/BTC` carries its margin positions
    alone. The balances are read beside the positions because a settled margin position is a spot lot
    the account holds until it is sold. A margin position on a pair outside the basket, and a coin
    outside it, are not read: the gauge's children are the basket's. A symbol within `FLAT_TOLERANCE` of
    zero reads 0.0, the seed's own snap.

    The listing is cached first because the position read resolves its rows through it, and its floors
    are kept as `ordermin`. Anything short of both answers inside `_VENUE_READ_TIMEOUT_SECONDS` raises,
    and so does a position side that is not LONG, SHORT or FLAT. An empty listing, through which no
    margin position resolves, and a positions answer of `None` raise too, the two shapes
    `zcrypto engine flatten` refuses: neither is read as a flat margin book, which an empty positions
    list from a venue that answered is."""
    from cli.engine.flatten import QUOTE_CURRENCY, wallet_base
    from cli.engine.node import _ACCOUNT_ID

    client = _bare_client(base_url)

    async def _read():
        instruments = await client.request_instruments()
        if not instruments:
            raise EngineError("the venue's instrument listing came back empty -- no margin position resolves through it")
        for instrument in instruments:
            client.cache_instrument(instrument)
        positions = await client.request_position_status_reports(
            AccountId(_ACCOUNT_ID), account_type=AccountType.MARGIN, use_spot_position_reports=False, quote_currency=QUOTE_CURRENCY
        )
        if positions is None:
            raise EngineError("the venue answered nothing for the margin positions -- it is never read as a flat margin book")
        state = await client.request_account_state(AccountId(_ACCOUNT_ID), account_type=AccountType.CASH)
        return list(positions), state, _listing_floors(instruments)

    positions, state, floors = asyncio.run(asyncio.wait_for(_read(), timeout=_VENUE_READ_TIMEOUT_SECONDS))
    read_at = _utc_now()
    held = _margin_positions(positions)
    balances = dict.fromkeys(_SPOT_SYMBOL_BY_BASE, 0.0)
    earn: dict[str, float] = {}
    eur_total = eur_free = 0.0
    bases = frozenset(_SPOT_SYMBOL_BY_BASE) | {"EUR"}
    for balance in state.balances:
        code = balance.currency.code
        resolved = wallet_base(code, bases)
        if resolved is None:
            continue
        base, earn_coded = resolved
        total = exact_float(balance.total)
        if base == "EUR":
            if not earn_coded:
                eur_total += total
                eur_free += exact_float(balance.free)
            elif code in _MARKED_EUR_EARN_CODES:
                eur_total += total
        elif earn_coded:
            if total:
                earn[base] = earn.get(base, 0.0) + total
        else:
            held[_SPOT_SYMBOL_BY_BASE[base]] += total
            balances[base] += total
    return VenueBook(
        held={symbol: 0.0 if abs(qty) <= FLAT_TOLERANCE else qty for symbol, qty in held.items()},
        balances=balances,
        earn=earn,
        eur_total=eur_total,
        eur_free=eur_free,
        read_at=read_at,
        ordermin=floors,
    )


def read_venue_holdings(*, base_url: str | None = None) -> dict[str, float]:
    return read_venue_book(base_url=base_url).held


def _book_coin_eur(book: VenueBook, closes: dict[str, float]) -> float:
    """The book's basket coin at `closes` over the ten EUR legs, each base's `held` under its EUR pair plus what it holds
    under an earn code: the cycle plan's cash budget reads it, and so does the equity mark. A base `closes` lacks raises
    KeyError."""
    return sum((book.held[symbol] + book.earn.get(base, 0.0)) * closes[base] for base, symbol in _SPOT_SYMBOL_BY_BASE.items())


def _record_ts(doc: dict) -> datetime:
    return datetime.fromisoformat(doc["cycle_ts"])


def _day_loss_held(records) -> bool:
    """Whether `records` hold the date: one at `_DAY_LOSS_HOLD_BPS` or more, or a mark that carried the hold forward --
    a boundary re-marked after a restart writes its record over the one that latched. A record that marked no equity
    is not read for its hold, which a failed derivation may have written."""
    return any(
        (r["day_loss_bps"] is not None and r["day_loss_bps"] >= _DAY_LOSS_HOLD_BPS)
        or (r["equity_eur"] is not None and r["day_loss_hold"])
        for r in records
    )


def _day_base(records: list[dict], boundary: datetime, equity: float) -> float:
    """The equity `boundary`'s day loss is taken from -- the date's earliest mark where the series started on the date.
    `records` are the series' draft records before `boundary`, oldest first; one that marked no equity is passed over."""
    day = boundary.replace(hour=0, minute=0, second=0, microsecond=0)
    marks = [(_record_ts(r), r["equity_eur"]) for r in records if r["equity_eur"] is not None] + [(boundary, equity)]
    opening = [e for at, e in marks if at == day]
    if opening:
        return opening[0]
    previous = [e for at, e in marks if day - timedelta(days=1) <= at < day]
    if previous:
        return previous[-1]
    return next(e for at, e in marks if at >= day)


def _margin_positions(reports) -> dict[str, float]:
    held = dict.fromkeys(INSTRUMENT_IDS, 0.0)
    for report in reports:
        symbol = _SYMBOL_BY_INSTRUMENT_ID.get(str(report.instrument_id))
        if symbol is None:
            continue
        qty = exact_float(report.quantity)
        held[symbol] += {"LONG": qty, "SHORT": -qty, "FLAT": 0.0}[str(report.position_side).rsplit(".", 1)[-1]]
    return held


def read_venue_positions(*, base_url: str | None = None) -> dict[str, float]:
    """The venue's margin positions under every `INSTRUMENT_IDS` symbol, signed by side, on a client of its
    own (`_bare_client`) and on `read_venue_holdings`' terms: the mixed-inventory refusal's source (spec
    00120 D12), since no Cache read tells a margin lot from a spot lot, which the Cache books as a position
    too."""
    from cli.engine.flatten import QUOTE_CURRENCY
    from cli.engine.node import _ACCOUNT_ID

    client = _bare_client(base_url)

    async def _read():
        instruments = await client.request_instruments()
        if not instruments:
            raise EngineError("the venue's instrument listing came back empty -- no margin position resolves through it")
        for instrument in instruments:
            client.cache_instrument(instrument)
        positions = await client.request_position_status_reports(
            AccountId(_ACCOUNT_ID), account_type=AccountType.MARGIN, use_spot_position_reports=False, quote_currency=QUOTE_CURRENCY
        )
        if positions is None:
            raise EngineError("the venue answered nothing for the margin positions -- it is never read as a flat margin book")
        return list(positions)

    return _margin_positions(asyncio.run(asyncio.wait_for(_read(), timeout=_VENUE_READ_TIMEOUT_SECONDS)))


def read_free_margin(*, base_url: str | None = None) -> float:
    """Kraken's free margin in EUR, TradeBalance's `mf` for `_MARGIN_BALANCE_ASSET`, on a client of its own
    (`_bare_client`) and on `read_venue_holdings`' terms: the margin floor's figure (`_margin_floor_refusals`). One
    private call. An answer labelled other than EUR raises -- the client labels it by the asset asked, an omitted one
    reading USD -- and so do a Kraken error, an `mf` missing or unparseable, and anything short of an answer inside
    `_VENUE_READ_TIMEOUT_SECONDS`."""
    from cli.engine.node import _MARGIN_BALANCE_ASSET

    client = _bare_client(base_url)

    async def _read():
        return await client.request_margin_metrics(asset=_MARGIN_BALANCE_ASSET)

    metrics = asyncio.run(asyncio.wait_for(_read(), timeout=_VENUE_READ_TIMEOUT_SECONDS))
    asset = None if metrics is None else metrics.get("asset")
    if asset != "EUR":
        raise EngineError(f"the venue's trade balance answered in {asset!r}, not EUR -- the margin floor is measured in EUR")
    return float(metrics["free_margin"])


def read_instrument_statuses(*, base_url: str | None = None) -> dict[str, str]:
    """Each `INSTRUMENT_IDS` symbol's status as the venue lists it, on a client of its own (`_bare_client`): the name of
    the `MarketStatusAction` the client reads Kraken's per-pair `status` as -- `TRADING` for `online`, `HALT` for
    `cancel_only`, `PAUSE` for `post_only`, `limit_only` and `reduce_only` -- and `absent` for a symbol the answer does
    not name. The client asks two public listings, the currency pairs and the tokenized ones, and sends no private
    call. A Kraken error answer, a status word the client cannot parse, an answer of `None` and anything short of an
    answer inside `_VENUE_READ_TIMEOUT_SECONDS` raise: `None` read as every instrument absent would carry every leg
    under an `ok` record."""
    client = _bare_client(base_url)

    async def _read():
        return await client.request_instrument_statuses()

    answer = asyncio.run(asyncio.wait_for(_read(), timeout=_VENUE_READ_TIMEOUT_SECONDS))
    if answer is None:
        raise EngineError("the venue answered nothing for the instrument statuses -- it is never read as every one absent")
    statuses = dict.fromkeys(INSTRUMENT_IDS, "absent")
    for instrument_id, action in answer.items():
        symbol = _SYMBOL_BY_INSTRUMENT_ID.get(str(instrument_id))
        if symbol is not None:
            statuses[symbol] = action.name
    return statuses


# --- the journal readers --------------------------------------------------------------------------


def _cycle_records_through(journal_dir: Path, until: datetime) -> dict[datetime, CycleRecord]:
    """Every success record stamped at or before `until`, keyed by the boundary it names.

    Keyed by the record's OWN `cycle_ts`, not by its path, because that is the stamp
    `realized_drift` pairs a cycle with the next boundary's book on: a record filed under a path
    that disagrees with its content must miss rather than silently pair one cycle's targets with
    another's book.

    Sidecars are `failed-cycle-<HH>.json` and this glob never sees them -- a boundary the engine
    failed has no targets to compare anything against, and it reads here as the absence it is.
    """
    out: dict[datetime, CycleRecord] = {}
    for path in sorted(Path(journal_dir).glob("*/cycle-*.json")):
        record = from_json(path.read_text())
        require_comparable_cycle_ts(record)
        if record.cycle_ts > until:
            # Filter first, validate second: a record this pass discards must not refuse it for a SCHEMA fault.
            # Validating above the filter let one invalid artifact from any week -- including one no pass will
            # ever score -- refuse every later scoring pass, and the refusal lands as a WARNING with no alert
            # behind it.
            continue
        # `_stage` reads final, closes and nav straight out of these on the live trade path, so the read's own
        # guarantee is not enough here and a refusal propagates (T0194).
        validate_record(record)
        out[record.cycle_ts] = record
    return out


def _stage(record: CycleRecord) -> CycleStages:
    """One journaled cycle as the shape `tracking.realized_drift` reads.

    The fields that function does not read are structural and carry no meaning for this caller -- the
    alternative, a private per-cycle drift loop here, is the one thing this must not be: the number a
    human bands and the number the engine trips on have to come from the same function.

    Raises when the record cannot be turned into a comparable stage. Both refusals are the
    fail-CLOSED direction of a fail-open trap: a missing `closes` (every artifact written before the
    key existed) cannot be reconstructed afterwards and a guessed price moves every leg at once,
    while a leg missing from `final_targets` contributes NO drift, so a book that dropped one reads
    better than it is.
    """
    targets = {symbol.split("/")[0]: weight for symbol, weight in record.final_targets.items() if symbol.endswith("/EUR")}
    if set(targets) != _MODEL_BASES:
        raise EngineError(
            f"the cycle record for {record.cycle_ts.isoformat()} carries targets for "
            f"{sorted(targets)}, not the model's {sorted(_MODEL_BASES)}"
        )
    if record.closes is None or not _MODEL_BASES <= set(record.closes):
        raise EngineError(
            f"the cycle record for {record.cycle_ts.isoformat()} does not journal the closes it "
            "priced every model leg at, and a close cannot be recovered after the fact"
        )
    return CycleStages(
        cycle_ts=record.cycle_ts,
        sleeve_positions={},
        combined={},
        capped={},
        limited={},
        final=targets,
        multiplier=1.0,
        closes=dict(record.closes),
        cap_bound=False,
        # Carried through so the boundary scores each cycle under the NAV it actually priced
        # against (T0150). None for records written before the key existed.
        nav=record.nav,
    )


# --- the intent types and the executor ------------------------------------------------------------


@dataclass
class _PendingDraft:
    """A boundary's cycle plan armed and not yet drafted."""

    boundary: datetime
    record: CycleRecord
    tries: int
    window_close: datetime
    minted_series: bool = False
    marked: dict | None = None


def _accum_leg(leg: LegDecision) -> dict:
    return {
        "symbol": leg.symbol,
        "weight": leg.weight,
        "target_eur": leg.target_eur,
        "close": leg.price,
        "held_qty": leg.kraken_held,
        "cache_net": leg.engine_held,
        "delta_eur": leg.delta_eur,
        "outcome": leg.outcome,
        "side": leg.side,
        "qty": leg.qty,
        "notional_eur": leg.notional_eur,
        "reason": leg.reason,
    }


@dataclass(frozen=True)
class _CloseDecision:
    """D10's verdict on a close intent: the quantity that may be ordered and whether the venue's own
    `reduce_only` flag rides with it -- or `refusal`, which means no order at all."""

    qty: float = 0.0
    reduce_only: bool = False
    refusal: str | None = None


def _classify_margin_close(intent: ProbeIntent, held: float) -> _CloseDecision:
    """A margin closer is sized from the Cache's LIVE position, never from the plan (the plan's
    `notional_eur` on a closer is advisory): an over-|held| closer is thereby unconstructible rather
    than merely refused. The venue's own `reduce_only` flag rides too, so the same bound is enforced
    at both ends."""
    if held == 0.0:
        return _CloseDecision(refusal="no position to close")
    if (held > 0) != (intent.side == "sell"):
        return _CloseDecision(refusal="side does not reduce the position")
    return _CloseDecision(qty=abs(held), reduce_only=True)


def _classify_spot_close(intent: ProbeIntent, *, balances: dict, level: str, ordermin: float) -> _CloseDecision:
    """The spot sell, bounded by `balances`: the newest venue book's spot totals (`ProbeExecutor._venue_book`),
    never the Cache's stored account, which a restart adds to and never drops from. A balance under the
    pair's `ordermin` is dust no order can sell, so it reads 0.0.

    At `full` a zero balance proves nothing -- a coin that lands after the book's `read_at` is in none of its
    balances -- so the sell proceeds on the signed figure, the venue's own insufficient-funds rejection its
    backstop; at `reduce_only` it refuses.

    NO venue-side flag either way: Kraken's `reduce_only` is a margin-order concept a spot order
    cannot carry, so this bound plus the venue backstop IS the whole guard.
    """
    if intent.qty is None:
        # Neither closer shape: nothing to size against a position, nothing for the balance to bound.
        return _CloseDecision(refusal="a spot close needs an explicit qty")
    if intent.side != "sell":
        return _CloseDecision(refusal="a spot close must be a sell")
    balance = _spot_balance(balances, intent.symbol.split("/")[0])
    if balance < ordermin:
        balance = 0.0
    if level == GateLevel.REDUCE_ONLY:
        if intent.qty > balance:
            return _CloseDecision(refusal="the venue's balance does not cover the signed qty")
        return _CloseDecision(qty=intent.qty)
    if 0.0 < balance < intent.qty:
        return _CloseDecision(refusal="the venue's balance refutes the signed qty")
    return _CloseDecision(qty=intent.qty)


@dataclass
class _ActiveIntent:
    """The one intent in flight. Mutable and process-local -- everything durable about it is the
    exec ledger's submitted row, which is written before the order exists.

    `filled` is cumulative across ALL of this intent's orders and `order_filled` across the live one
    only: every resubmission is sized `target_qty - filled`, because successive full-size orders
    would over-execute the intent by whatever the earlier ones already got. `target_qty` is the
    FIRST order's sized quantity, not the raw target -- a notional intent's raw target rarely lands
    on the lot step, and a remainder of one flooring residue would never terminate.
    """

    index: int
    intent: ProbeIntent
    raw_intent: dict
    instrument_id: InstrumentId
    constraints: InstrumentConstraints
    phase: str
    started_at: datetime
    quote_deadline: datetime
    timebox_at: datetime
    # When the pair's feed last spoke: a stored quote or a message of its book. The quote-silence revoke reads this, not
    # the quotes' own age, since the quotes tick only when the touch moves and a still touch over a live book is no dead
    # feed (spec 00178 D1).
    feed_at: datetime | None = None
    bid: float | None = None
    ask: float | None = None
    reprices: int = 0
    ioc_attempts: int = 0
    filled: float = 0.0
    target_qty: float = 0.0
    # D10's classification, decided once at intent start: the quantity a close intent may ask for
    # (None for an opener, which sizes from the plan) and whether the order carries the venue's own
    # reduce-only flag.
    close_qty: float | None = None
    reduce_only: bool = False
    # What the Cache said was held in this symbol when the intent started, off the SAME frozen venue
    # truth the intent was authorized against. Instrument-scoped, because SIZING trades the real
    # book: what the operator holds is part of what this engine must size against.
    position_before: float = 0.0
    # The same read scoped to THIS engine's strategy, which the post-terminal reconciliation
    # subtracts against instead: NETTING position ids are `f"{instrument_id}-{strategy_id}"`, so an
    # external fill lands in a separate position and a scoped read excludes it by construction.
    # The two baselines are never compared to each other, so they need not be simultaneous.
    own_position_before: float = 0.0
    # Signed fills of THIS strategy's other orders on this instrument since the baseline -- an earlier
    # intent's row still open, filling late (`_net_foreign_fill`). They move the strategy-scoped
    # position the post-terminal reconciliation reads, so its expectation carries them.
    foreign_filled: float = 0.0
    order: object | None = None
    order_payload: dict | None = None
    client_order_id: str | None = None
    order_qty: float = 0.0
    order_filled: float = 0.0
    cancel_requested: bool = False
    falling_back: bool = False
    revoke_reasons: tuple[str, ...] = ()
    # When the venue owes an answer by, for the phases that are waiting on one (`cancelling`,
    # `ioc`). None in the phases where nothing is outstanding.
    phase_deadline: datetime | None = None
    # Set whenever an order enters `resting`, so it tracks the CURRENT order rather than the intent:
    # a post-only rejection's reprice replaces the order, and its age restarts with it.
    placed_at: datetime | None = None
    # A rest-hold order reaching `_on_cancel_ack` got there one of two ways -- its hold elapsed, or
    # the kill file revoked it -- and only the first is `rest_hold_expired`. Matching on
    # `revoke_reasons`' text instead would tie the outcome to a string written for a human.
    hold_expired: bool = False
    # Likewise a rest-cancel order ends `rest_cancel_ok` only off the drill's own cancel, marked where that cancel is
    # sent; a revoke's cancel leaves it False.
    drill_cancel: bool = False
    # `quote_seq` counts the ticks stored since the intent started and `priced_seq` is its value when
    # the live order was priced, so a reprice can tell a tick that arrived after that order from the
    # one that priced it.
    quote_seq: int = 0
    priced_seq: int = 0
    # The live order's Kraken txid, from its acceptance: the name the refused-cancel arm reads Kraken's record of the
    # order by (`_settle_refused_cancel`), and, None with nothing filled `_ACK_WAIT` after the submission, the
    # acknowledgement deadline's sign that the venue never acknowledged the order (`_poll`). None until the
    # acceptance lands, and again for each new order.
    venue_order_id: str | None = None


class ProbeExecutor:
    """Owns every venue-mutating call in this repository.

    `client` is the strategy handle (or a stub with the same surface): `.cache`,
    `.order_factory.limit(...)`, `.submit_order(order, params=...)`, `.cancel_order(client_order_id)`,
    `.subscribe_quotes(id)`, `.unsubscribe_quotes(id)`, `.subscribe_book_deltas(id, book_type, depth=...)`,
    `.unsubscribe_book_deltas(id)`.

    `venue_orders` is `read_venue_orders`' signature, `venue_cancel` is `cancel_venue_order`'s,
    `venue_holdings` is `read_venue_book`', `venue_free_margin` is `read_free_margin`'s and
    `instrument_statuses` is `read_instrument_statuses`'.
    None, the engine's construction, reads the module's own at call time, so a test can replace it
    before any executor exists.
    """

    def __init__(
        self,
        *,
        client,
        gate: ExecutionGate,
        config: EngineConfig,
        clock=_utc_now,
        venue_orders=None,
        venue_cancel=None,
        venue_holdings=None,
        venue_fills=None,
        venue_positions=None,
        venue_free_margin=None,
        instrument_statuses=None,
    ) -> None:
        self._client = client
        # The Cache and the strategy id, taken here, inside `on_start`, where the strategy is not
        # borrowed, and read through these handles ever after: `client.cache` is a getter on the
        # strategy, and inside the dispatch of an event the strategy's own command publishes before
        # it returns -- `OrderPendingCancel` from `cancel_order`, `OrderInitialized` from
        # `submit_order` -- it raises `Already mutably borrowed`, the strategy's PyO3 cell being held
        # by that command, while the Cache itself is free and a handle taken earlier reads it
        # (tests/test_engine_executor_events.py measures both against a real engine).
        self._cache = client.cache
        self._strategy_id = client.strategy_id
        self._gate = gate
        self._config = config
        self._now = clock
        self._venue_orders = venue_orders
        self._venue_cancel = venue_cancel
        self._venue_holdings = venue_holdings
        self._venue_fills = venue_fills
        self._venue_positions = venue_positions
        self._venue_free_margin = venue_free_margin
        self._instrument_statuses = instrument_statuses
        # The pass's trade-history read (`_trades_cover`), reset at each pass by `_reset_fills_read`.
        self._venue_fills_read: dict[str, float] | None = None
        self._venue_fills_failed = False
        self._venue_fills_floor: datetime | None = None
        # The venue's figure less the Cache's, per symbol, at the last settle of the position gauge
        # (`_settle_positions_from_venue`): `_publish_fill` adds it to the Cache's net, so a fill
        # between two passes moves the gauge from the venue's figure and not from a position the
        # Cache never let go -- a hand close the state machine refused, or a settled lot the Cache
        # holds as a margin position.
        self._venue_correction: dict[str, float] = {}
        # The newest book a settle's read answered (`_settle_positions_from_venue`), None until one
        # does: a read that fails leaves the previous book standing, its `read_at` its age.
        self._venue_book: VenueBook | None = None
        # The socket endpoints the client has reported down and not yet back, each with the moment its
        # first `DISCONNECTED` arrived, which the watchdog's grace reads (`_watch_sockets`); the re-read
        # pass's tries left and the endpoint whose return set them (`on_socket_state`, `_reread_pass`); and
        # whether the pass waits owed to the first tick that reads the engine armed (`on_timer`).
        self._sockets_down: dict[str, datetime] = {}
        self._reread_tries = 0
        self._reread_armed_by: str | None = None
        self._reread_owed = False
        # The two moments the watchdog's freeze lifts on (`_lift_freeze`): when a return last emptied
        # `_sockets_down`, and when a re-read pass last completed with its reads and its settle answered.
        self._sockets_emptied_at: datetime | None = None
        self._reread_completed_at: datetime | None = None
        # The rows the re-read pass repaired from the venue's report in this process, whose later
        # fills `_fill_credit` caps at what the Cache's order holds beyond the row.
        self._rows_the_pass_repaired: set[str] = set()
        self._inflight_disregarded: set[str] = set()  # the orders `_waited_on` has named, each once per process
        self._reconciliation_positions_logged: set[str] = set()
        # When the gate was last evaluated, for the idle refresh: the process's startup evaluation
        # published moments before this construction.
        self._gate_evaluated_at: datetime = self._now()
        # Whether that newest evaluation read both arming keys (`GateVerdict.armed`); False until this
        # process's first `_evaluate`, the idle refresh's a minute after construction at the latest.
        self._gate_armed = False
        # Set once, when the startup pass could not read the venue's orders or the restored set could not
        # be read at construction (`_read_restored`), and never cleared: every plan is refused with it for
        # the life of this process, and a restart is the retry.
        self._reconciliation_refusal: str | None = None
        # The other two holds `_fold_holds` publishes into the gate's level: `socket_down` while the
        # watchdog's `_frozen` stands (`_watch_sockets`), `daily_loss_hold` while `_day_loss_hold` does,
        # re-derived from the date's draft records at each boundary, each equity mark and the first tick.
        self._frozen = False
        # The freeze's moment while it stands, None otherwise: the `since` its ledger reads take, back to the
        # day before its own, so no UTC day roll drops a row the freeze holds.
        self._frozen_at: datetime | None = None
        # The rows the standing freeze's CRITICAL last named (`_lift_freeze`), so each set logs once.
        self._stranded_named: str | None = None
        self._day_loss_hold = False
        self._day_loss_hold_derived = False
        self._journal_dir = Path(config.journal_dir)
        # The 00088 convention: the control-file tree sits beside the journal, not inside it.
        self._state_dir = Path(config.journal_dir).parent
        self._plan = None
        self._plan_cycle_ts: datetime | None = None
        # The running plan's submission window, None for a drill plan: `_start_intent` carries an intent past its close.
        self._plan_window_close: datetime | None = None
        # The running plan's failed free-margin read, its reason, or None: `_start_intent` refuses each of the
        # plan's margin opens by it.
        self._free_margin_unread: str | None = None
        # The boundary's cycle plan armed and not yet drafted (`_arm_cycle_draft`), and whether the first tick after the
        # startup pass has looked for one a previous process armed and never recorded (`_rearm_cycle_draft`).
        self._pending_draft: _PendingDraft | None = None
        self._draft_rearm_checked = False
        # The newest draft's (delta_eur, close) per leg, which an intent of its plan re-reads at its terminal
        # (`_set_cycle_gap`).
        self._cycle_legs: dict[str, tuple[float, float]] = {}
        self._index = 0
        self._active: _ActiveIntent | None = None
        # intent index -> the EUR notional a `qty` intent only acquired at sizing time. Kept for the
        # running plan so a second disposal cumulates against the first one's real notional rather
        # than against the 0.00 the plan wall had to assume for it.
        self._resolved_notional: dict[int, float] = {}
        # client_order_id -> (the boundary whose exec record holds its row, the row). EVERY order
        # this process knows about is here: the ones it submitted, and the ones the startup pass
        # adopted from a previous process. It is what makes a fill land in a forensic row even when
        # the order is not the one currently in flight -- without it, a fill for a superseded or
        # adopted order is dropped by the client-order-id filter, which costs the row (D5) and
        # understates the remainder the next resubmission is sized against.
        self._attached: dict[str, tuple[datetime, dict]] = {}
        # The same entries by the order's Kraken txid, for an event whose client order id is none of
        # the keys above. A row's own id is the key of every ledger write, whichever map found it.
        self._attached_by_venue: dict[str, tuple[datetime, dict]] = {}
        # Instrument ids this process has actually filled in, for the realized-PnL sum. Scoped to
        # them rather than to the whole basket so a leg this process never touched cannot drag a
        # previous run's closed positions into a number presented as this window's. Held as
        # `InstrumentId`, never as its string: the Cache accessors are Cython-typed and REFUSE a
        # str, so a set of strings would raise on every read into the swallowing `except`.
        self._traded: set[InstrumentId] = set()
        # The startup pass runs on the first tick, once, whatever it finds.
        self._adopted = False
        # Set by the first trip and never cleared. NOT a substitute for the kill file -- the file is
        # the latch, this only stops a second divergence from rewriting the first one's reason and
        # re-halting a plan that is already gone.
        self._kill_tripped = False
        # The restored set (`_read_restored`): the txid of every order the Cache held for the venue at
        # construction, by client order id, for the process's life; empty without the cache.
        self._restored: dict[str, str | None] = {}
        # Set when the restored set could not be read at construction: which rows the Cache holds a copy
        # of is then unknown, so every row is read as a restored one (`_restored_row`).
        self._restored_unread = False
        # The (row, `what`) pairs a sweep of this process marked unmatched (`_mark_unmatched`), which the
        # re-read pass leaves out.
        self._marked: set[tuple[str, str]] = set()
        # Restored rows a report of this process vouched for since their last fill or mint: the only ones whose intent is written.
        self._answered: set[str] = set()
        # The restored rows a fill reached, or the startup pass cancelled by its txid (`_cancel_closed_copy`), and
        # the re-read pass has not repaired since: a fill's credit is nothing (`_fill_credit`) and the pass repairs
        # the row from the venue's cumulative figure.
        self._restored_fills: set[str] = set()
        # The Cache's open orders Kraken has reported closed or does not list, kept for the life of the process. A
        # cancel of one is refused, which is why a reader of this set sends it none.
        self._stale_copies: set[str] = set()
        # The venue's orders by txid as the startup pass's one read returned them, for the classification of the
        # Cache's open orders; None while no read has returned, when no copy is called stale (`_read_venue_orders`).
        self._startup_listing: dict | None = None
        # The realized PnL the Cache held per instrument at construction, what a restored position
        # carried in from a previous run, subtracted from the gauge so it reads this process's own.
        self._realized_baseline: dict[InstrumentId, float] = {}
        cache_settings = config.cache
        self._cache_enabled = cache_settings.enabled
        if self._cache_enabled:
            self._read_restored()
        self._read_realized_baseline()

    def _read_restored(self) -> None:
        """The restored set (spec 00120 D6): every order the Cache holds for the venue at construction,
        open or closed, own and EXTERNAL -- a closed copy can be the double booking's FILLED (D7), and a
        restored EXTERNAL copy is one nothing tells from a copy this boot's reconciliation created. Each
        whose row the ledger's window carries is attached here, so a fill on it before the first tick lands
        in its row and never in the unknown-order trip."""
        try:
            orders = list(self._cache.orders(venue=_VENUE))
        except Exception:
            self._restored_unread = True
            self._reconciliation_refusal = (
                "the restored orders could not be read at start, so no ledgered row can be told from one the Cache "
                "restored -- restart the engine to retry"
            )
            logger.critical(
                "the restored orders could not be read at start -- every ledgered row is read at the venue as a restored "
                "one, and every plan is refused until the engine is restarted",
                exc_info=True,
            )
            return
        self._restored = {str(order.client_order_id): _venue_order_id_of(order) for order in orders}
        if not self._restored:
            return
        try:
            rows = open_submitted_rows(self._journal_dir, self._now())
        except Exception:
            logger.critical(
                "the exec ledger could not be read at start -- the restored orders are attached at the startup pass", exc_info=True
            )
            return
        by_own = {row["client_order_id"]: (boundary, row) for boundary, row in rows}
        by_venue = {}
        for boundary, row in rows:
            venue_order_id = _row_venue_order_id(row)
            if venue_order_id is not None:
                by_venue[venue_order_id] = (boundary, row)
        for client_order_id, venue_order_id in self._restored.items():
            entry = by_own.get(client_order_id)
            if entry is None and venue_order_id is not None:
                entry = by_venue.get(venue_order_id)
            if entry is not None:
                self._attach(entry, client_order_id, venue_order_id=venue_order_id)

    def _read_realized_baseline(self) -> None:
        """`_realized_eur`'s baseline (spec 00120 D10): per basket instrument, the realized PnL the Cache
        holds at construction, after reconciliation's fills and before any of this process's. Telemetry: a
        read that fails logs, and an instrument it did not reach keeps no baseline."""
        try:
            for instrument_id in (InstrumentId.from_str(value) for value in INSTRUMENT_IDS.values()):
                held = self._realized_on(instrument_id)
                if held:
                    self._realized_baseline[instrument_id] = held
        except Exception:
            logger.exception("the realized baseline could not be read at start -- the gauge counts every restored realization")

    # --- the gate ------------------------------------------------------------------------------

    def _evaluate(self, now: datetime, *, heartbeat: bool = True) -> GateVerdict:
        """The ONE gate read, its verdict folded with the executor's own holds (`_fold_holds`): the
        level every caller decides on and every publish and journal write carries, the startup pass's
        keep-or-cancel alone reading the gate's own level beside it (`_adopt_resting_orders` says
        why). Every evaluation reaches the publish hook (D4's cadence ruling), so the gate's
        published state is seconds-fresh for as long as a plan is running and at most
        `_GATE_REFRESH` old while none is (`_refresh_gate`), since the board's kill-switch rule reads
        the gauge and a switch removed on an idle engine would otherwise page until the boundary.
        `heartbeat` False publishes the readings and not the staleness rule's series."""
        verdict = self._fold_holds(self._gate.evaluate(now))
        self._gate_evaluated_at = now
        self._gate_armed = verdict.armed
        _publish(verdict, now, heartbeat=heartbeat)
        return verdict

    def _fold_holds(self, verdict: GateVerdict) -> GateVerdict:
        """The gate's verdict with the executor's own holds folded in, so the gauge, the board and the
        exec record's `level` never read the gate's `full` while the executor refuses intents."""
        frozen = self._frozen
        unread = self._reconciliation_refusal is not None
        day_loss = self._day_loss_hold
        level = verdict.level
        reasons = list(verdict.reasons)
        if frozen:
            reasons.append("socket_down")
            level = GateLevel.NONE
        if unread:
            reasons.append("reconciliation_unread")
            level = GateLevel.NONE
        if day_loss:
            reasons.append("daily_loss_hold")
            if level != GateLevel.NONE:
                level = GateLevel.REDUCE_ONLY
        inputs = {**verdict.inputs, "socket_down": frozen, "reconciliation_unread": unread, "daily_loss_hold": day_loss}
        return GateVerdict(level=level, reasons=tuple(reasons), inputs=inputs)

    # --- the chokepoint ------------------------------------------------------------------------

    def _submit(self, ctx: _ActiveIntent, order, params) -> str:
        """THE chokepoint: the only path from this repository to a live order.

        Takes no verdict and reads no stored one -- it evaluates the gate itself, first, so there is
        no holdable token to go stale between a caller's decision and the venue call. Then it writes
        the forensic row and only then submits, exactly once -- there is no retry on this path.

        Returns the intent's outcome: `"submitted"`, `"refused"` (no order exists) or `"ambiguous"`
        (the venue may hold one). Both non-submitted paths have already journaled and counted
        themselves; the caller decides what happens to the rest of the plan.
        """
        verdict = self._evaluate(self._now())
        if self._kill_tripped:
            # The backstop BEHIND the kill file, at the one place every order goes through. It reads
            # process memory rather than the gate, which is the whole point: if the file could not be
            # written, the gate reads permissive and this is the last thing that refuses. Tripping
            # direction only -- it can refuse an order, never permit one, and never clear anything.
            self._journal_intent(ctx.index, "refused", (_TRIPPED_REFUSAL,), ctx.filled)
            _inc_order("refused")
            return "refused"
        if not _level_permits(verdict.level, ctx.intent):
            # `ctx.filled` on every journal call here, not 0.0: `update_plan_intent` SETS the field
            # rather than accumulating, and a resubmission refused after earlier orders already
            # filled would otherwise erase what was really bought from the operator's summary.
            self._journal_intent(ctx.index, "refused", verdict.reasons, ctx.filled)
            _inc_order("refused")
            return "refused"

        client_order_id = str(order.client_order_id)
        row = {
            "plan_id": self._plan.plan_id,
            "intent_index": ctx.index,
            "client_order_id": client_order_id,
            "intent": dict(ctx.raw_intent),
            "order": dict(ctx.order_payload or {}),
            "state": "submitting",
            "filled_qty": 0.0,
            "events": [],
        }
        try:
            append_submitted_row(self._journal_dir, self._plan_cycle_ts, row, verdict=verdict, evaluated_at=self._now())
        except Exception:
            logger.critical("write-ahead row for %s could not be stored -- refusing to submit", client_order_id, exc_info=True)
            if not self._journal_intent(ctx.index, "refused", ("exec ledger write failed",), ctx.filled):
                # Not even the refusal could be recorded: the ledger is down, so nothing may trade.
                logger.critical("the exec ledger is unavailable -- no order may be submitted while it stays down")
            _inc_order("refused")
            return "refused"

        ctx.client_order_id = client_order_id
        # Attached BEFORE the venue call, for the same reason the row is written before it: an order
        # whose submit raises may still be live, and its fill must have somewhere to land.
        self._attached[client_order_id] = (self._plan_cycle_ts, row)
        try:
            self._client.submit_order(order, params=params)
        except Exception:
            # Exactly one attempt: no retry. The row is marked `ambiguous` -- the honest state, since
            # this process cannot tell whether the venue received the order -- and `ambiguous` is one
            # of `execledger._OPEN_ORDER_STATES`, so re-attach still finds a possibly-live order.
            # Calling this "refused" would assert no order exists, which is precisely what is
            # unknown.
            logger.critical("submit of %s raised -- outcome unknown, the write-ahead row stands", client_order_id, exc_info=True)
            self._mark_ambiguous(ctx, "submit raised")
            self._journal_intent(ctx.index, "ambiguous", ("submit raised -- venue outcome unknown",), ctx.filled)
            _inc_order("ambiguous")
            return "ambiguous"
        _inc_order("submitted")
        return "submitted"

    # --- the timer -----------------------------------------------------------------------------

    def on_timer(self, now: datetime) -> None:
        try:
            now = _aware_utc(now)
            if not self._day_loss_hold_derived:
                # Ahead of the startup pass, so a restart inside a date that latched the hold refuses
                # opens from its first evaluation.
                self._day_loss_hold_derived = True
                self._derive_day_loss_hold(now)
            if not self._adopted:
                self._adopt_resting_orders(now)
            self._watch_sockets(now)
            # The pass signs its reads, so it runs only on a tick whose gate reads armed.
            if not self._gate_armed:
                self._reread_owed = self._reread_owed or self._reread_tries > 0
            elif self._reread_owed:
                self._reread_owed = False
                self._reread_tries = self._reread_tries or _REREAD_ATTEMPTS
            # Before the pickup and the pump, so a plan dropped during a cut starts behind the re-cancel
            # on this tick and never ahead of it, where the pass would wait behind its every intent;
            # with nothing in flight, `read_venue_orders`' nonce terms.
            if self._gate_armed and self._reread_tries and self._nothing_in_flight():
                self._reread_pass(now)
                # The watcher ran ahead of the pass, so the tick whose pass completes lifts a freeze here.
                self._lift_freeze()
            # No plan before the startup pass has run: until it has, no row is reconciled against the
            # venue, and the pass's one venue read must reach the venue before any order of this
            # process does (`read_venue_orders` says why). The boundary's draft goes ahead of the
            # pickup, so a drill file waits while the cycle plan it hands over runs.
            if self._adopted and not self._draft_rearm_checked:
                self._rearm_cycle_draft(now)
            if self._adopted and self._pending_draft is not None and self._plan is None:
                self._draft_cycle_plan(now)
            if self._plan is None and self._adopted:
                self._pickup(now)
            self._pump(now)
            self._publish_resting_age(now)
            self._refresh_gate(now)
        except Exception:
            # Refusal by default: whatever broke, stop running this plan. Anything already resting
            # at the venue stays in the ledger as an open row for reconciliation to pick up.
            logger.exception("executor tick raised -- dropping the running plan")
            self._plan = None
            self._active = None
            self._index = 0

    def _publish_resting_age(self, now: datetime) -> None:
        """Eagerly zero for every mode, then set the one that is resting: the board's convention is
        that execution numbers read flat zero rather than absent, and a panel over an absent series
        cannot distinguish 'nothing rests' from 'the engine stopped publishing'.

        Wrapped WHOLE, not just at the metrics call. `_set_resting_age`'s try/except is a
        helper-level guard; everything computed around it -- the mode loop, the phase read, the age
        arithmetic -- would otherwise raise into `on_timer`'s catch-all, which drops the plan and
        nulls `_active`. A live order would then rest at the venue with nothing left to end it:
        `_poll` is unreachable with no `_active`, the adopt pass has already run, and a kill file
        would sweep nothing. A telemetry defect may never end a plan.
        """
        try:
            active = self._active
            resting = active is not None and active.phase == "resting" and active.placed_at is not None
            for mode in MODES:
                age = 0.0
                if resting and active.intent.mode == mode:
                    age = max(0.0, (now - active.placed_at).total_seconds())
                _set_resting_age(mode, age)
        except Exception:
            logger.exception("executor resting-age publish raised -- continuing")

    def _refresh_gate(self, now: datetime) -> None:
        """The idle refresh: one evaluation, published, once `_GATE_REFRESH` has passed since the last
        -- the tick a plan runs on evaluates anyway and stamps it. What it publishes is what the gate
        reads, its own fail-closed readings included, and not the heartbeat; it journals nothing, the
        exec record's verdict being the boundary's (`on_boundary`).
        It reads the reconciliation count too: with the gate unarmed and no boundary drafting, no other read of it recurs.
        Wrapped as `_publish_resting_age` is: telemetry may never end a plan."""
        try:
            if now - self._gate_evaluated_at >= _GATE_REFRESH:
                self._publish_reconciliation_positions()
                self._evaluate(now, heartbeat=False)
        except Exception:
            logger.exception("executor gate refresh raised -- continuing")

    # --- the sockets ---------------------------------------------------------------------------

    def on_socket_state(self, event) -> None:
        """The client's socket-state stream, the strategy's `on_socket_state` once it subscribed:
        `DISCONNECTED` names an endpoint down, `CONNECTED` one back. The re-read pass is owed on each
        return of an endpoint held down -- the data socket's, whatever the execution socket reports, and
        a second socket's later return owes it again, an empty population consuming that arm with the
        holdings read alone -- and runs on the tick, never here: it reads the Cache and the venue, which
        the tick does on the main thread with no loop running (`read_venue_orders`). A `CONNECTED` for
        no endpoint held down, the connect itself, owes nothing; a `DISCONNECTED` holds off a pass a
        mint armed (`_arm_reread_after_mint`), so a mint inside a cut reads at most once, on a tick inside the
        mint-to-`DISCONNECTED` gap, and the return arms it again; a pass a return armed or owed
        (`_reread_owed`) that has not run yet it clears only when the endpoint whose return set it
        (`_reread_armed_by`) drops again -- a
        cut drops both endpoints, so an arm left pending behind a live intent goes with the cut; where
        the other endpoint's drop leads and the mint has ended the intent, the arm stands until the
        first read that fails with an endpoint held down closes it (`_reread_pass`) -- and never on
        another endpoint's drop, since the execution socket drops about hourly on this wheel and a drop
        of it behind the data socket's return would otherwise hold that return's pass off until a
        `CONNECTED` under its own string. Arming once the set empties, both sockets resubscribed, was
        set aside: it rests on the execution client reporting `CONNECTED` under the string its
        `DISCONNECTED` carried, unmeasured offline, and an entry whose return never comes under that
        string would hold the pass off for the life of the process.
        A return arms the pass only while the engine is armed (`_gate_armed`), as an unmatched fill does:
        the attended passes that sign on the engine's key run with it disarmed, and the pass's holdings
        read is signed.
        Bookkeeping, never a submission: log and continue."""
        try:
            endpoint = str(getattr(event, "endpoint", "?"))
            state = getattr(event, "state", None)
            if state == SocketState.DISCONNECTED:
                # A repeated drop keeps the first one's moment: a socket reporting down again and again is
                # still the one cut, and the grace runs from its start.
                self._sockets_down.setdefault(endpoint, self._now())
                if self._reread_armed_by in (None, endpoint):
                    self._reread_tries = 0  # a mint's arm, or this endpoint's own return's: a return arms the pass again
                    self._reread_owed = False
                    self._reread_armed_by = None
                # INFO, as is the return's: the execution socket drops about hourly, and one held down past the grace
                # freezes the loop at CRITICAL (`_watch_sockets`).
                logger.info(
                    "socket %s is down -- an order whose terminal this engine mints meanwhile is re-read at the venue "
                    "once a socket is back",
                    endpoint,
                )
            elif state == SocketState.CONNECTED and endpoint in self._sockets_down:
                del self._sockets_down[endpoint]
                if not self._sockets_down:
                    self._sockets_emptied_at = self._now()
                self._reread_armed_by = endpoint
                if self._gate_armed:
                    self._reread_tries = _REREAD_ATTEMPTS
                else:
                    self._reread_owed = True
                logger.info(
                    "socket %s is back%s -- %s",
                    endpoint,
                    f" ({', '.join(sorted(self._sockets_down))} still down)" if self._sockets_down else " and none is down",
                    "the re-read pass runs on the next tick with nothing in flight"
                    if self._gate_armed
                    else "the engine is disarmed, so the re-read pass waits for the first tick that reads it armed",
                )
                if not self._gate_armed:
                    self._lift_freeze()
        except Exception:
            logger.exception("executor socket-state handling raised -- continuing")

    def _arm_reread_after_mint(self) -> None:
        """Arm the re-read pass unless a socket is held down, whose return arms it instead (`on_socket_state`).
        The cost is a stale entry, an endpoint whose `CONNECTED` never comes under its `DISCONNECTED`'s
        string, holding every later arm off, and the watchdog's freeze with it, which pages, until a
        restart, whose startup reads the rows inside the re-attach window."""
        if not self._sockets_down:
            self._reread_tries = _REREAD_ATTEMPTS

    def _watch_sockets(self, now: datetime) -> None:
        """The account-wide stale-socket watchdog. Frozen, it asks for the lift (`_lift_freeze`); not
        frozen, an endpoint held down past `_SOCKET_DOWN_GRACE` freezes the loop and cancels in
        `_trip_kill`'s order (`_cancel_resting`). A resting active intent then takes only the two lines of
        `_revoke` the sweep lacks: `_revoke` itself, or the sweep with the level path left to revoke, would
        send the active's cancel twice, since the sweep cancels the active itself and skips only what it
        has just requested and a stale copy. Wrapped whole: `_frozen` is set before the cancels, so a raise in them leaves
        the level path to revoke the intent, and no plan is dropped."""
        try:
            self._lift_freeze()
            if self._frozen:
                return
            stale = sorted(endpoint for endpoint, since in self._sockets_down.items() if now - since > _SOCKET_DOWN_GRACE)
            if not stale:
                return
            self._frozen = True
            self._frozen_at = self._now()
            _set_frozen(True)
            logger.critical(
                "the execution watchdog froze the loop -- socket %s down past the %ds grace: a cancel is sent for the "
                "active intent's order and each order the Cache holds open, a resting intent revoked with socket_down, "
                "and every new intent is refused until the sockets are back and the re-read pass has settled, or on a "
                "disarmed engine whose ledger holds no open or ambiguous row until the sockets are back",
                ", ".join(stale),
                int(_SOCKET_DOWN_GRACE.total_seconds()),
            )
            active = self._active
            self._cancel_resting(active)
            if active is not None and active.phase == "resting":
                active.revoke_reasons = ("socket_down",)
                self._enter(active, "cancelling")
        except Exception:
            logger.exception("executor socket watchdog raised -- continuing")

    def _lift_freeze(self) -> None:
        """Lift the watchdog's freeze once no endpoint is held down and a re-read pass has completed since
        the return that emptied the set, so the loop resumes on the venue's own account of the cut; a
        disarmed engine whose pass waits owed lifts with no pass, as it refuses every intent until it is
        armed again, unless the ledger holds a row open or `ambiguous` (`_stranded_rows`), an order the cut
        may have left resting at Kraken. Returns at once unless frozen: once the condition holds it keeps
        holding on every quiet tick after, so without the guard the lift would log on each."""
        if not self._frozen:
            return
        emptied, completed = self._sockets_emptied_at, self._reread_completed_at
        if self._sockets_down or emptied is None:
            return
        owed = self._reread_owed and not self._gate_armed
        if owed:
            stranded = self._stranded_rows()
            if stranded:
                if stranded != self._stranded_named:
                    self._stranded_named = stranded
                    logger.critical(
                        "the execution watchdog's freeze stands -- the sockets are back and the engine is disarmed, but "
                        "the cut may have left an order resting at Kraken unread, the ledger's open or ambiguous rows: "
                        "%s; while the engine stays disarmed, cancel each by hand on Kraken's open-orders page",
                        stranded,
                    )
                return
        elif completed is None or completed < emptied:
            return
        self._frozen = False
        self._frozen_at = None
        self._stranded_named = None
        _set_frozen(False)
        logger.info(
            "the execution watchdog's freeze lifted -- the sockets are back and %s",
            "the engine is disarmed, so the re-read pass waits for the first tick that reads it armed"
            if owed
            else "the re-read pass has settled",
        )

    # --- the startup pass: stranded rows, adoption and the settle ------------------------------

    def _stranded_rows(self) -> str:
        """The rows a disarmed engine's lift waits on: the open rows less those this process marked unmatched,
        which the pass leaves out too. Wider than the pass's open rows, `_never_answered`'s and `_restored_fills`':
        an order whose cancel the cut swallowed rests at Kraken before its timeout lands as after. Read from the day before the
        cut's (`_frozen_at`) through today, not over the two-day window, whose roll would drop a row the cut left
        open while the engine stays disarmed and lift the freeze with no read. A ledger that cannot be read
        holds the freeze."""
        try:
            rows = open_submitted_rows(self._journal_dir, self._now(), since=self._frozen_at)
        except Exception:
            return "the exec ledger could not be read"
        return ", ".join(_row_label(row, self._read_id(row)) for _, row in rows if not self._marked_here(row))

    def _adopt_resting_orders(self, now: datetime) -> None:
        """The startup pass (D10), run once on the first tick: decide, per resting order this
        process just adopted, whether it may keep resting.

        Classified against the LEDGER, never against the adopted report's own flags -- whether
        Kraken's OpenOrders echo survives adoption with a truthful `is_reduce_only` is unverifiable
        in the installed source (the population happens in the opaque Rust layer), so the
        write-ahead row is the only trusted witness. An order matching a non-terminal row whose
        LEDGERED order was reduce-only is left resting, and its row is preserved, unless a cancel this
        engine sent it went unanswered and Kraken lists it open, when the cancel is owed and sent. Its later fills
        are preserved with it: the live engine reconciles a venue-resting order under the EXTERNAL
        strategy id (the instrument is never claimed) and routes its events to the strategy
        registered under that id -- `node.py`'s external order observer, which forwards them into
        `_on_external_event` (spec 00098 D1, 00100 D2) -- so the `_attached` entry this pass writes
        below is precisely what that filter matches a post-restart fill against, and a matched fill
        appends to the row, moves the counters, and latches the overfill trip exactly as an own
        order's does. The claim list stays
        empty, so a genuinely external act -- the owner's sanctioned hand settle -- still matches no
        ledgered row and takes `_on_external_event`'s unmatched branch. Everything else is canceled
        but a stale copy (`_stale_copies`): a resting opener is a pending widening the hold exists to
        forbid, and an order with no row would fill with no appender.
        Cancelling is always available to this pass; keeping is not -- an unreadable ledger
        justifies nothing, so it cancels everything but a stale copy rather than keeping what it cannot vouch for.
        A canceled close leg is re-dropped as a new signed-off plan.

        At the gate's own level NONE the pass cancels everything the Cache holds open but a stale copy, ledgered
        reducers included, as a kill file that survived the restart demands -- the gate's own level, never the folded
        one (`_fold_holds`), under which an unread reconciliation would cancel every ledgered reducer it should keep
        resting for the next restart's read.

        EVERY matched row is attached, canceled ones included, before any cancel goes out: a cancel
        is a request, not an outcome, and an order can still fill between it and the venue's answer.
        Attaching costs nothing (the detached path makes no state claim, and credits a running
        intent only on a plan-and-index match) and is the only thing that keeps that fill, and the
        ack itself, in a forensic row.

        BEFORE any of that, the pass reconciles every row it can match against the venue's own
        figure (spec 00098 D7), because the stream above cannot reach backwards: a fill applied
        during nautilus's own reconciliation is published before this pass has attached a single
        row, so it matches nothing and is dropped as a genuinely external act.
        The quantity is not lost with it -- an order event is applied to the order and to the Cache
        BEFORE it is dispatched, so the fill is resident in the reconciled order's own `filled_qty`
        by the time this runs, and that is what `_reconcile_adopted_rows` reads. That ordering is a
        measurement, not a reading: the execution engine is compiled and offers no source, so
        tests/test_engine_executor_events.py drives a real order through a real engine and reads the Cache
        from inside the handler.

        The classification population below is `orders_open`, but the row sweep is NOT: with the cache
        off, an order that filled, was canceled or expired while this process was down is in the Cache,
        closed, only when it closed inside the startup reconciliation's 720-minute lookback, and not at
        all when it closed earlier -- so the pass cannot return early when nothing is resting: an idle
        startup can still owe row repairs.

        With the cache enabled the Cache may already hold this engine's OWN orders and positions from a
        previous process (spec 00120 D6, D7): the sweep takes the venue's report over the Cache's copy for
        every order of the restored set (`_venue_answers`); one the venue reports closed has its row
        written from the report and is sent no cancel, any open copy left stale in the Cache, and one it
        reports open is cancelled by txid in the sweep when the library closed its copy, whatever its row's
        `reduce_only` (`_cancel_closed_copy`; a copy a minted terminal closed `_cached_order` withholds, and
        the sweep's tail names its hand cancel), and otherwise classified as an adopted one is -- cancelled
        unless its row is a ledgered reducer with no cancel owed.

        LAST, the window's `pending` intents are settled (`_settle_pending_intents` names the ones it leaves `pending`).
        """
        try:
            resting = list(self._cache.orders_open(venue=_VENUE))
        except Exception:
            # Nothing can be adopted OR canceled without the list, and nothing has been touched --
            # so the pass does NOT latch: leaving a previous process's orders unclassified for the
            # life of this one is worse than reading again next tick, and there is no cancel to
            # duplicate.
            logger.critical("venue orders could not be read at startup -- retrying on the next tick", exc_info=True)
            return
        self._adopted = True  # the read succeeded: this pass classified what there was to classify

        ledger_read = True
        try:
            rows = {row["client_order_id"]: (boundary, row) for boundary, row in open_submitted_rows(self._journal_dir, now)}
            # The two reads partition the same window's rows and come from the same records, so one
            # failing means neither is available -- hence one `try` around both. Only `rows` reaches
            # the classification loop below: a resting order matching a CLOSED row is a ledger that
            # disagrees with the venue about the order's lifecycle, and letting such a row vouch for
            # it as a resting reducer would leave a live order working on a stale claim.
            finished = {row["client_order_id"]: (boundary, row) for boundary, row in closed_submitted_rows(self._journal_dir, now)}
        except Exception:
            # The claim is scoped to what is actually resting: the rows are now read on every
            # startup, including idle ones where nothing could be canceled at all.
            logger.critical(
                "the exec ledger could not be read at startup -- no row can be reconciled against venue truth%s",
                " and every resting order the Cache holds will be canceled" if resting else "",
                exc_info=True,
            )
            rows, finished, ledger_read = {}, {}, False
        self._reset_fills_read([*rows.values(), *finished.values()])
        venue_orders = self._read_venue_orders(rows, finished, resting=resting, now=now)
        self._settle_positions_from_venue("the startup pass")
        self._reconcile_adopted_rows(rows, venue_orders)
        self._reconcile_finished_rows(finished, venue_orders)
        if not resting:
            self._settle_pending_intents(now, rows, finished, set(), venue_orders, ledger_read=ledger_read)
            return  # nothing adopted -- and no gate read, so an idle startup stays the cheap path

        # Read AFTER both sweeps: a repair or a withdrawal that latched the kill switch above makes
        # the gate's own level `none`, and then the pass cancels everything but a stale copy, ledgered
        # reducers included. A kill file is only one of the reasons the gate reads `none` -- a disarmed engine
        # reads it too -- so the cancel line names the published verdict's reasons rather than
        # assuming one. The second evaluation, at the same `now`, reuses the venue snapshot the first took.
        verdict = self._evaluate(now)
        cancel_all = self._gate.evaluate(now).level == GateLevel.NONE

        # A resting order a previous process placed is named by its Kraken txid in the Cache, so the
        # row it belongs to is found by the txid the row recorded when its own id misses.
        rows_by_venue = {}
        for entry in rows.values():
            venue_order_id = _row_venue_order_id(entry[1])
            if venue_order_id is not None:
                rows_by_venue[venue_order_id] = entry
        cancelled: set[str] = set()
        for order in resting:
            client_order_id = str(getattr(order, "client_order_id", ""))
            venue_order_id = _venue_order_id_of(order)
            attached = rows.get(client_order_id)
            if attached is None and venue_order_id is not None:
                attached = rows_by_venue.get(venue_order_id)
            if attached is not None:
                self._attach(attached, client_order_id, venue_order_id=venue_order_id)
            own = self._cache_enabled and str(getattr(order, "strategy_id", "")) == str(self._strategy_id)
            listing = self._startup_listing
            report = None if listing is None or venue_order_id is None else listing.get(venue_order_id)
            listed_open = report is not None and report.order_status not in _ADOPTED_TERMINAL_STATES
            if listing is not None and venue_order_id is not None and not listed_open:
                # The venue's read alone decides: a row a mint closed can stand for an order still resting, and a
                # cancel of an order Kraken has closed is refused -- the refusal unapplied on an EXTERNAL copy, which
                # then reads in flight for the life of the process, and paged twice on a copy under this engine's id.
                self._stale_copies.add(client_order_id)
                logger.warning(
                    "%s order %s is %s at the venue -- its stale open copy stays in the Cache and no cancel is sent",
                    "restored" if client_order_id in self._restored else "adopted",
                    client_order_id,
                    "not listed" if report is None else _ADOPTED_TERMINAL_STATES[report.order_status],
                )
                continue
            payload = attached[1].get("order") if attached is not None else None
            # A reducer rests on its row's word; a cancel this engine sent it that nobody answered is its later word.
            owed = listed_open and _cancel_unanswered(order)
            if isinstance(payload, dict) and payload.get("reduce_only") is True and not cancel_all and not owed:
                logger.warning("adopted resting order %s is a ledgered reducer -- left resting and re-attached", client_order_id)
                continue
            reason = (
                f"the gate reads none ({', '.join(verdict.reasons) or '-'})"
                if cancel_all
                else "a cancel this engine sent it went unanswered"
                if owed
                else "the ledger does not carry it as a resting reducer"
            )
            if own:
                # An order under this engine's own id at startup is one the cache restored (spec 00120 D9).
                logger.warning("canceling restored order %s, %s -- %s", client_order_id, restored_fill_state(order), reason)
            else:
                logger.warning("canceling adopted resting order %s -- %s", client_order_id, reason)
            try:
                self._client.cancel_order(order.client_order_id)
            except Exception:
                logger.critical(
                    "cancel of adopted order %s raised -- it may still rest at the venue", client_order_id, exc_info=True
                )
                continue
            if attached is not None:
                # The cancel went out, so this row holds its intent `pending` no longer; a fill racing the ack lands on the row.
                cancelled.add(attached[1]["client_order_id"])
        self._settle_pending_intents(now, rows, finished, cancelled, venue_orders, ledger_read=ledger_read)

    def _settle_pending_intents(
        self,
        now: datetime,
        rows: dict,
        finished: dict,
        cancelled: set,
        venue_orders: dict | None,
        *,
        ledger_read: bool,
    ) -> None:
        """A `pending` intent in the window belongs to a plan no process runs, so nothing else would
        ever end it. Each is written from what its rows show -- `filled` when they carry the first
        order's quantity, `revoked` when it ran and its order did not survive the restart, `refused`
        when it never ran -- except one with an open row this pass sent no cancel for: an order left
        resting, kept as a reducer or beyond the pass's reach, is still live and its row the live
        record -- and one with a restored row outside `_answered`. Skipped whole when either read
        failed or this pass latched the kill switch, since the rows' fills were then never compared,
        never read, or refuted by the venue, and are no figure to journal."""
        if venue_orders is None or not ledger_read or self._kill_tripped:
            return
        try:
            pending = pending_plan_intents(self._journal_dir, now)
        except Exception:
            logger.critical(
                "the plan entries could not be read at startup -- pending intents keep the state they have", exc_info=True
            )
            return
        filled: dict[tuple[str, int], float] = {}
        ordered: dict[tuple[str, int], float] = {}
        left: set[tuple[str, int]] = set()
        for _, row in [*rows.values(), *finished.values()]:
            key = (row["plan_id"], row["intent_index"])
            filled[key] = filled.get(key, 0.0) + float(row["filled_qty"])
            # The first order carries the intent's whole quantity and every later one a remainder, so
            # the largest of them is the target.
            ordered[key] = max(ordered.get(key, 0.0), _ordered_qty(row))
            if (row.get("state") in _OPEN_ORDER_STATES and row["client_order_id"] not in cancelled) or (
                self._restored_row(row) and row["client_order_id"] not in self._answered
            ):
                left.add(key)
        for boundary, plan_id, index, symbol in pending:
            key = (plan_id, index)
            if key in left:
                continue
            if key not in filled:
                outcome, reasons = "refused", ("not run -- the engine restarted before it ran",)
            elif ordered[key] > 0.0 and filled[key] >= ordered[key] - _OVERFILL_TOLERANCE:
                outcome, reasons = "filled", ()
            else:
                outcome, reasons = "revoked", ("the engine restarted while the intent was in flight",)
            _log_intent_end(index, plan_id, symbol, outcome, reasons)
            try:
                update_plan_intent(
                    self._journal_dir, boundary, plan_id, index, outcome=outcome, reasons=reasons, filled_qty=filled.get(key, 0.0)
                )
            except Exception:
                logger.critical(
                    "intent %d of plan %s could not be journaled as %s at startup", index, plan_id, outcome, exc_info=True
                )

    def _nothing_in_flight(self) -> bool:
        """No intent of this process live, and no order of it in flight in the Cache's own terms --
        `orders_inflight`, the set the library's in-flight check queries, less the ones it has stopped
        asking about (`_waited_on`) -- so the pass's signed
        requests race nothing of the execution client's: `_active` None alone leaves the startup
        pass's cancels of adopted orders, and a trip's, PENDING_CANCEL with no intent live. A Cache
        that cannot be read holds the pass, and the pickup of a plan with a margin open (`extends_margin`), or under the
        cache an opening intent (`_accept_plan`), until the read answers, when its expiry refuses the file; never a plan
        otherwise."""
        try:
            return self._active is None and not self._waited_on()
        except Exception:
            logger.exception("executor in-flight read raised -- the re-read pass and a held pickup wait for the next tick")
            return False

    def _waited_on(self) -> list:
        """The Cache's in-flight orders whose last event is younger than `_INFLIGHT_SETTLED` by `ts_last` against this
        engine's clock: the ones the library may still be asking the venue about. An older one is named once per process
        at WARNING and waited on by nothing. Raises when the Cache cannot be read; each caller has its own answer to that."""
        now = self._now()
        waited = []
        for order in self._cache.orders_inflight(venue=_VENUE):
            try:
                stamp = int(order.ts_last)
                if stamp <= 0:
                    raise ValueError(stamp)
                since = datetime.fromtimestamp(stamp / 1e9, tz=timezone.utc)
            except Exception:
                waited.append(order)
                continue
            if now - since < _INFLIGHT_SETTLED:
                waited.append(order)
                continue
            client_order_id = str(order.client_order_id)
            if client_order_id not in self._inflight_disregarded:
                self._inflight_disregarded.add(client_order_id)
                logger.warning(
                    "order %s has read %s and in flight since %s with no answer -- nothing waits on it",
                    client_order_id,
                    order.status.name,
                    since.isoformat(),
                )
        return waited

    def _reread_pass(self, now: datetime) -> None:
        """The startup sweep at one more moment -- after the sockets come back, or after a cancel nobody
        answered with no socket held down -- over every open row of the window whose Cache order never
        got its answer (`_never_answered`): the cancel the venue never acknowledged, on the plan's own
        order (drill F2's shape) or on one the startup pass adopted (drills G's and A1's). The venue's
        report settles each: a closed report as at startup, any open copy left stale in the Cache, an
        open one by a cancel, since the Cache's own order is the guess the venue must answer. The
        restored rows a fill reached or the startup pass cancelled by txid (`_restored_fills`) are read
        too, open or closed: one whose Cache copy got its answer is repaired from its report and sent no
        cancel, and any other settles as above.
        The rows are read from the ledger and the Cache when the pass runs, not collected at the
        timeout: one can land before the socket's own deadline reports the cut, F2's order, and one the
        `cancelling` deadline had already stranded lands detached. No intent is written
        but a restored row's, once the pass's report has answered it (`_settle_restored_intent`): each
        other is terminal at its strand or by the startup sweep, and a plan may be running beside the pass.
        A read that fails spends one try and the tick asks again; past the budget the rows keep their
        state and the line names the hand cancel and, when the ledger read succeeded, each row it could
        not read for, and a startup inside the re-attach window reads them too, under the restart rule
        the error-logs page names. A read that fails while an endpoint is held down closes the arm at
        WARNING instead of spending a try: the cut stands and a socket's return arms three again, so a
        return's arm the other endpoint's drop left standing -- F2's order, the timeout ahead of the first
        `DISCONNECTED` and the execution socket's own drop later -- spends no budget into the cut; a
        stale entry, an endpoint whose `CONNECTED` never comes under its drop's string, then closes
        every return's arm at its first failed read, the read's CRITICAL never reaching the page while
        it stands. A row this process marked unmatched (`_marked_here`) is left out: each arm would
        re-read it and page the same line. A run whose reads answer -- the ledger's, and the venue's
        orders when the population is not empty -- ends by settling the position gauge from the
        venue's holdings (`_settle_positions_from_venue`), so an opposing hand trade the state machine
        refused settles at the next such arm; a run whose read fails returns before the settle. A settle
        that fails spends one try whether or not an endpoint is held down, so the next tick runs the pass
        again under the same budget over the rows not yet settled; a run whose settle answers closes the arm and stamps
        `_reread_completed_at`, the completion the watchdog's freeze lifts on (`_lift_freeze`).
        Wrapped whole: a raise here may never drop a plan."""
        self._reread_armed_by = None  # a return's arm is consumed by this run, whatever it reads
        rows: dict = {}
        try:
            rows = {
                row["client_order_id"]: (boundary, row)
                for boundary, row in open_submitted_rows(self._journal_dir, now, since=self._frozen_at)
                if (self._never_answered(row) or row["client_order_id"] in self._restored_fills) and not self._marked_here(row)
            }
            # A restored row a fill reached and a terminal then closed before this pass -- the venue's
            # cancel ack, an expiry -- or one the startup pass cancelled by its txid (`_cancel_closed_copy`)
            # is in the window's closed rows: its fill, credited nothing (spec 00120 D8) or dropped by the
            # library against the closed copy, is repaired here all the same, and its intent waits for that repair.
            rows.update(
                {
                    row["client_order_id"]: (boundary, row)
                    for boundary, row in closed_submitted_rows(self._journal_dir, now, since=self._frozen_at)
                    if row["client_order_id"] in self._restored_fills and not self._marked_here(row)
                }
            )
            self._reset_fills_read(rows.values())
            reports = []
            if rows:
                since = min(boundary for boundary, _ in rows.values()) - _VENUE_READ_MARGIN
                reports = (self._venue_orders or read_venue_orders)(since)
        except Exception:
            if self._sockets_down:
                self._reread_tries = 0
                self._reread_armed_by = None
                logger.warning(
                    "the re-read pass could not read the ledger or the venue while socket %s is down -- the arm closes, and "
                    "a socket's return arms it again",
                    ", ".join(sorted(self._sockets_down)),
                    exc_info=True,
                )
                return
            self._reread_tries -= 1
            if self._reread_tries:
                logger.warning("the re-read pass could not read the ledger or the venue -- asking again next tick", exc_info=True)
            else:
                labels = ", ".join(_row_label(row, self._read_id(row)) for _, row in rows.values())
                logger.critical(
                    "the re-read pass could not read the ledger or the venue on %d ticks -- an order this engine minted "
                    "terminal may still rest at Kraken%s: cancel it by hand on Kraken's open-orders page",
                    _REREAD_ATTEMPTS,
                    f" ({labels})" if labels else " (the ledger read failed, so no row is named)",
                    exc_info=True,
                )
            return
        if rows:
            restored = [cid for cid in rows if cid in self._restored_fills]
            if len(rows) > len(restored):
                logger.warning(
                    "the re-read pass reads %d row(s) this engine minted terminal against the venue", len(rows) - len(restored)
                )
            if restored:
                logger.warning(
                    "the re-read pass reads %d restored row(s) with a fill since its last read against the venue", len(restored)
                )
            self._reconcile_adopted_rows(rows, {str(report.venue_order_id): report for report in reports}, recancel=True)
        if not self._settle_positions_from_venue("the re-read pass"):
            self._reread_tries -= 1
            if self._reread_tries:
                logger.warning("the re-read pass could not read the venue's holdings -- asking again next tick")
            else:
                logger.critical(
                    "the re-read pass could not read the venue's holdings on %d ticks -- the position gauge keeps its reading%s",
                    _REREAD_ATTEMPTS,
                    " and the execution watchdog's freeze stands" if self._frozen else "",
                )
            return
        self._reread_tries = 0
        self._reread_completed_at = self._now()

    def _reset_fills_read(self, entries) -> None:
        """A pass's trade-history state (`_trades_cover`): nothing read yet, no failure, and the floor
        at the earliest boundary among the pass's rows, so the one read a shortfall triggers covers
        every row the pass holds."""
        self._venue_fills_read = None
        self._venue_fills_failed = False
        self._venue_fills_floor = min((boundary for boundary, _ in entries), default=None)

    def _never_answered(self, row: dict) -> bool:
        """Whether the Cache's order for `row` was closed by a terminal this engine minted (`_minted_terminal`) or
        rests on a cancel nobody answered (`_cancel_unanswered`), read off its history. A Cache that cannot be read
        answers no."""
        try:
            order = self._cache_lookup(row, self._read_id(row))
        except Exception:
            return False
        return _minted_terminal(order) or _cancel_unanswered(order)

    # --- the startup reconciliation of the adopted rows ----------------------------------------

    def _reconcile_adopted_rows(self, rows: dict, venue_orders: dict | None, *, recancel: bool = False) -> None:
        """The startup reconciliation sweep (spec 00098 D7): every open ledgered row, compared
        against its order's own quantity and status, before anything is classified -- and the
        re-read pass's, with `recancel`, over the rows it reads, ledger-closed restored rows among them,
        which take the report's figure and keep their closed state whatever status it reads.

        The ROWS drive it, and each asks for exactly the order it names. The alternative -- reading
        the account's whole order history and matching it against the rows -- reads a population with
        no bound on it, while the rows are the ledger's window, two days or back to a standing freeze's
        cut; the one venue read the pass makes (`_read_venue_orders`) is bounded by the earliest of those
        rows instead.

        Each row finds its order by the id this engine minted and, when that misses, by the txid the
        row recorded at acceptance: in the Cache first (`_cached_order`), where a restart leaves every
        resting order under its txid alone, and then in `venue_orders` -- the venue's own report, by
        txid, for an order that filled, was canceled or expired while this process was down before the
        startup reconciliation's 720-minute lookback, which that reconciliation does not import; one that
        closed inside the lookback it imports under its txid, and the Cache answers first. Both answers
        take the same arms in `_reconcile_adopted_row`, so a closed-while-down order gets its repair,
        its terminal state and both trips exactly as a resting one does. A report that is still open
        is an order reconciliation dropped, which `_log_resting_outside_the_cache` logs CRITICAL at
        startup; the re-read pass cancels it instead (`_recancel`), by txid on the bare client, since
        the row is this engine's own record of an order it placed or adopted and no cancel through the
        strategy handle reaches a closed copy. At startup a restored row whose
        copy the library closed while its report reads open is cancelled the same way
        (`_cancel_closed_copy`), after the pass's one read and before the classification.

        A row neither answers is never given a venue truth nobody read: `_mark_unmatched` marks it by
        its ledger state unless the venue read it needed failed, which `_read_venue_orders` has already
        turned into a refusal of every plan. Outside the restored set the order behind such a row is neither
        attached nor kept by the pass above, and `_on_external_event` says what becomes of its later fills; a
        restored copy is attached at construction and, resting in the Cache, kept as a ledgered reducer or
        cancelled through the strategy handle -- or sent nothing as a stale copy where the venue's read does not
        list its txid.

        Wrapped twice, and both wrappings earn their place. PER ROW, so one row's failure -- its
        lookup, its repair, or its trip -- costs only that row and the rest still get their repairs.
        And around the whole sweep, because `_adopted` is already set when this runs: an escape would
        leave a previous process's resting opener working at the venue, uncanceled and unattached,
        for the life of this process.

        Neither of those is what protects the kill trips, and the difference is load-bearing: each
        ledger write inside `_reconcile_adopted_row` carries its OWN `try` (`_record_trip_fill`'s
        precedent), because both trip arms are preceded by a write. Catching those here instead
        would let a read-only journal swallow the latch over a live divergence -- one CRITICAL
        logged, no kill file, and the gate reading normal.
        """
        try:
            for client_order_id, (boundary, row) in rows.items():
                try:
                    venue_order_id = self._read_id(row)
                    order = self._cached_order(row, venue_order_id, in_pass=recancel)
                    report = None if venue_orders is None or venue_order_id is None else venue_orders.get(venue_order_id)
                    restored = order is not None and self._venue_answers(row, finished=False)
                    if (
                        restored
                        and report is not None
                        and not recancel
                        and order.status in _ADOPTED_TERMINAL_STATES
                        and report.order_status not in _ADOPTED_TERMINAL_STATES
                    ):
                        self._cancel_closed_copy(
                            boundary,
                            row,
                            venue_order_id,
                            report,
                            order_id=str(order.client_order_id),
                            cache_status=order.status.name,
                        )
                        continue
                    if restored and report is not None:
                        # A restored order the venue answered for: the report over the Cache's copy, the
                        # previous process's view (spec 00120 D6), and no re-cancel -- a restored order is
                        # cancelled or kept by the startup's classification, or above where its copy reads closed.
                        answered = self._reconcile_adopted_row(
                            boundary,
                            row,
                            float(report.filled_qty),
                            report.order_status,
                            order_id=str(order.client_order_id),
                            venue_order_id=venue_order_id,
                            from_report=True,
                        )
                        self._answer(client_order_id, answered)
                        if recancel:
                            self._restored_fills.discard(client_order_id)
                            self._settle_restored_intent(boundary, row)
                        continue
                    if order is not None and not restored:
                        self._reconcile_adopted_row(
                            boundary,
                            row,
                            float(order.filled_qty),
                            order.status,
                            order_id=str(order.client_order_id),
                            venue_order_id=venue_order_id or _venue_order_id_of(order),
                            from_report=False,
                        )
                        continue
                    # A restored row no report answered for takes the tail below as a row outside the restored set does,
                    # never repaired from the Cache's copy, which runs ahead of the venue on a kept reducer (spec 00120 D8).
                    if venue_order_id is not None and venue_orders is None:
                        continue  # the read failed: unread, not unknowable, and every plan is refused
                    if report is None:
                        self._mark_unmatched(boundary, row, venue_order_id)
                        continue
                    # Re-attached under the id the Cache holds the order by -- closed by a mint or left open by an unanswered
                    # cancel, this process's in the pass or a previous process's on a restored copy -- so no mirror
                    # `_attached` holds for the row, the one `_read_restored` built under an EXTERNAL copy's id included,
                    # keeps a figure a later fill or a terminal's intent write would read stale.
                    order = self._cache_lookup(row, venue_order_id) if recancel or self._restored_row(row) else None
                    order_id = None if order is None else str(order.client_order_id)
                    unanswered = recancel and _cancel_unanswered(order)
                    if recancel:
                        self._rows_the_pass_repaired.add(client_order_id)
                    if recancel and report.order_status not in _ADOPTED_TERMINAL_STATES:
                        answered = self._recancel(boundary, row, venue_order_id, report, order_id=order_id, unanswered=unanswered)
                        if self._restored_row(row):
                            # A restored row whose minted terminal or unanswered cancel stood for an order still resting: the
                            # re-cancel writes it `canceled` from the repaired figure, and its intent is
                            # written then, as the closed report's arm below writes it.
                            self._answer(client_order_id, answered)
                            self._restored_fills.discard(client_order_id)
                            self._settle_restored_intent(boundary, row)
                        continue
                    _log_resting_outside_the_cache(_row_label(row, venue_order_id), report)
                    answered = self._reconcile_adopted_row(
                        boundary,
                        row,
                        float(report.filled_qty),
                        report.order_status,
                        order_id=order_id,
                        venue_order_id=venue_order_id,
                        from_report=True,
                    )
                    if unanswered:
                        # The row is settled from Kraken's closed report and nothing closes the Cache's copy in this process.
                        self._stale_copies.add(order_id)
                        logger.warning(
                            "order %s is %s at the venue -- its stale open copy stays in the Cache and no cancel is sent",
                            order_id,
                            _ADOPTED_TERMINAL_STATES[report.order_status],
                        )
                    if self._restored_row(row):
                        self._answer(client_order_id, answered)
                        if recancel:
                            # A restored row a fill reached whose terminal the library minted -- D7's race,
                            # the ack flagged `reconciliation` -- or whose copy rests on a cancel nobody answered
                            # takes this path, and the repair is what its intent waited for.
                            self._restored_fills.discard(client_order_id)
                            self._settle_restored_intent(boundary, row)
                except Exception:
                    logger.critical("adopted row %s could not be reconciled against the venue", client_order_id, exc_info=True)
        except Exception:
            logger.critical("the startup reconciliation sweep raised -- classifying resting orders anyway", exc_info=True)

    def _cancel_closed_copy(
        self, boundary: datetime, row: dict, venue_order_id: str, report, *, order_id: str, cache_status: str
    ) -> None:
        """The startup pass's cancel of a restored order Kraken reports open while its Cache copy reads closed
        (`cache_status`): a `trade` frame with no `order_qty` rewrites a restored copy to its filled quantity and
        FILLED, and a double booking can carry one to FILLED ahead of Kraken's figure. The strategy handle sends
        nothing for a closed order and the classification reads the open orders alone, so the cancel goes by txid
        (`_recancel`). A fill racing it is one the library drops against the closed copy, so the row then waits for
        the re-read pass's read, which books it and writes the intent -- whether the cancel went, raised or could
        not be journaled: a remainder that fills whole before the cancel arrives leaves Kraken nothing open to
        cancel, and only that read books it in this process."""
        self._recancel(boundary, row, venue_order_id, report, order_id=order_id, cache_status=cache_status)
        self._restored_fills.add(row["client_order_id"])
        self._arm_reread_after_mint()

    def _recancel(
        self,
        boundary: datetime,
        row: dict,
        venue_order_id: str,
        report,
        *,
        order_id: str | None = None,
        cache_status: str | None = None,
        unanswered: bool = False,
    ) -> bool:
        """The re-read pass's cancel of an order the venue still reports open, and the startup pass's of a
        restored copy that reads `cache_status` (`_cancel_closed_copy`), whose lines name it: the report's fills
        repair the row first, through the arms and trips a startup's repair takes, the row re-attached
        under the Cache order's own id (`order_id`) so a later fill reads this row, then the cancel
        goes out by txid on the bare client, and its return writes the row `canceled` with a
        `recancelled` event -- the client reads no `count` from the venue's answer and the library
        drops the stream's later event for an order it already holds closed, so `canceled` says the
        pass read the order open and its cancel returned; on the re-read pass's, a fill landing between
        the two is in the row once the stream delivers it, `_fill_credit` crediting what the Cache's order
        holds beyond the repair -- the fill whole where the Cache had the report's fills, only what exceeds
        the Cache's lag where the stream never delivered them -- and on the adopted path completes it
        `filled` off this pass's own mirror, and one the stream never delivers is on Kraken's closed
        orders alone, which the page has the operator read; on the startup pass's, the library drops that
        fill against the closed copy, and the re-read pass `_cancel_closed_copy` arms books it. A cancel
        that raises -- the cut not over for REST, or a refusal the venue phrases as an error --
        leaves the row and names the hand cancel, the refused-cancel arm's precedent. No counter
        moves for the re-cancel and no intent is written here -- a restored row's the re-read pass writes
        (`_settle_restored_intent`), after its own re-cancel once the row reads `canceled`, from the repair's
        answer, which this returns, and after the startup pass's from its own read of the row; a closed report
        that completes the row counts `filled` through `_reconcile_adopted_row`'s arm, the startup's rule."""
        label = _row_label(row, venue_order_id)
        answered = self._reconcile_adopted_row(
            boundary,
            row,
            float(report.filled_qty),
            report.order_status,
            order_id=order_id,
            venue_order_id=venue_order_id,
            from_report=True,
        )
        try:
            (self._venue_cancel or cancel_venue_order)(venue_order_id, str(report.instrument_id))
        except Exception:
            if cache_status is None:
                logger.critical(
                    "the re-read pass's cancel of %s raised or was refused -- the order may still rest at Kraken: cancel it "
                    "by hand on Kraken's open-orders page",
                    label,
                    exc_info=True,
                )
            else:
                logger.critical(
                    "the startup pass's cancel of %s raised or was refused -- Kraken lists it open while the Cache reads it "
                    "%s, so it may still rest at Kraken: cancel it by hand on Kraken's open-orders page",
                    label,
                    cache_status,
                    exc_info=True,
                )
            return answered
        event = {"event": "recancelled", "at": self._now().isoformat(), "venue_order_id": venue_order_id}
        try:
            update_submitted_row(self._journal_dir, boundary, row["client_order_id"], state="canceled", event=event)
        except Exception:
            logger.critical("the re-cancel of %s could not be journaled -- its row keeps the state it has", label, exc_info=True)
            return answered
        row["state"] = "canceled"
        if cache_status is None:
            logger.warning(
                "re-cancelled %s -- it rested at Kraken (%s) after %s; its row reads canceled",
                label,
                report.order_status.name,
                "a cancel this engine could not get answered" if unanswered else "a terminal this engine minted",
            )
        else:
            logger.warning(
                "cancelled %s at Kraken by its txid -- Kraken listed it open (%s, %.10g of %.10g filled) while the Cache "
                "reads it %s, which no cancel through the Cache reaches; its row reads canceled",
                label,
                report.order_status.name,
                float(report.filled_qty),
                float(report.quantity),
                cache_status,
            )
        return answered

    def _mark_unmatched(self, boundary: datetime, row: dict, venue_order_id: str | None) -> None:
        """A row no venue report answers for, read by `venue_order_id` (`_read_id`), marked in the
        ledger's own word for an outcome this process could not establish: `ambiguous`, with the event
        `_mark_ambiguous` writes, its `what` the missing txid (`_unmatchable_what`) or the one the read
        omits (`_unread_what`).

        An open row takes the state as well. It is one of `execledger._OPEN_ORDER_STATES`, so the row
        stays in the re-attach set, pointing at an order that may still rest. A finished row takes the
        event only: its order ended, so the state would falsely claim it may be resting, and what is
        unestablished is only whether the venue has since withdrawn a fill.

        The line is a WARNING, except for an open row whose txid the venue read does not return: CRITICAL,
        the level `_log_resting_outside_the_cache` logs at, since that read skips an order row the adapter
        cannot parse (`_cancel_resting`), so the order may still rest at Kraken.

        A row already carrying the mark -- the event, for this `what` (`_marked_unmatched`) -- is left
        alone, so a row that stays unmatched does not gain an event every restart; its line is logged
        every restart all the same, and the re-read pass leaves a row this process marked out of its
        later arms (`_marked_here`), an open row's `ambiguous` state being the mint's or the strand's as
        readily as a mark's. Nothing is refused and nothing trips: the operator reads the row against
        Kraken's own open and closed orders. The write is not wrapped: the caller's per-row `try` logs
        its failure, and no trip stands behind it."""
        client_order_id = row["client_order_id"]
        open_row = row.get("state") in _OPEN_ORDER_STATES
        what = _mark_what(row, venue_order_id)
        log = logger.critical if open_row and venue_order_id is not None else logger.warning
        log("ledgered order %s matches no venue order -- %s; its row is marked ambiguous", client_order_id, what)
        self._marked.add((client_order_id, what))
        if _marked_unmatched(row, what):
            return
        event = {"type": "ambiguous", "at": self._now().isoformat(), "what": what}
        update_submitted_row(self._journal_dir, boundary, client_order_id, state="ambiguous" if open_row else None, event=event)
        if open_row:
            row["state"] = "ambiguous"

    def _read_venue_orders(self, rows: dict, finished: dict, *, resting=(), now: datetime | None = None) -> dict | None:
        """The venue's own orders by txid, for the rows the Cache cannot answer for: `{}` when no row
        needs them, which is every startup with nothing ledgered to compare; the
        holdings read the pass makes next (`_settle_positions_from_venue`) builds a client of its own at
        every startup. The one read is made all the same, from the pass's own `now`, when the Cache holds an
        open order (`resting`), kept in `_startup_listing` for the classification alone; its failure refuses no plan.

        A read that fails leaves those rows unread and returns None, and that is a refusal, not a
        retry: the read is not repeated in this process (`read_venue_orders` says why), and every
        plan is refused until a restart reads again. The kill switch is not tripped -- an unread
        figure is no divergence, and a trip would cancel reducers the pass may keep."""
        needed: list[datetime] = []
        for is_finished, entries in ((False, rows.values()), (True, finished.values())):
            for boundary, row in entries:
                try:
                    if is_finished and not row["filled_qty"] > _OVERFILL_TOLERANCE and not self._restored_row(row):
                        continue
                    venue_order_id = self._read_id(row)
                    if venue_order_id is None:
                        continue
                    # The venue first, so a row it answers for is read whatever a read of its copy does.
                    if self._venue_answers(row, finished=is_finished) or self._cached_order(row, venue_order_id) is None:
                        needed.append(boundary)
                except Exception:
                    continue  # the sweep reads this row again, and logs what fails there
        if not needed:
            if resting:
                try:
                    reports = (self._venue_orders or read_venue_orders)(now - _VENUE_READ_MARGIN)
                    self._startup_listing = {str(report.venue_order_id): report for report in reports}
                except Exception:
                    logger.warning(
                        "the venue's orders could not be read for the startup classification -- no ledgered row needed "
                        "the read, and every open order the Cache holds is classified without it",
                        exc_info=True,
                    )
            return {}
        try:
            reports = (self._venue_orders or read_venue_orders)(min(needed) - _VENUE_READ_MARGIN)
            self._startup_listing = {str(report.venue_order_id): report for report in reports}
            return self._startup_listing
        except Exception:
            self._reconciliation_refusal = (
                f"the startup reconciliation could not read the venue's orders, so {len(needed)} ledgered row(s) "
                "were never compared against venue truth -- restart the engine to retry"
            )
            logger.critical(
                "the venue's orders could not be read at startup -- %d ledgered row(s) were never compared "
                "against venue truth; every plan is refused until the engine is restarted",
                len(needed),
                exc_info=True,
            )
            return None

    def _trades_cover(self, boundary: datetime, venue_order_id: str | None, ledgered: float) -> bool | None:
        """Whether the venue's trade history holds fills for `venue_order_id` summing to at least
        `ledgered`, the withdrawal check's second source (spec 00120 D19): an order's figure -- the Cache's
        copy the library created with none of its fills applied, a cold start's shape, or Kraken's own order
        report -- can fall short of the ledger without a withdrawal. None -- the check then trips on the
        order's figure -- for a row with no txid and, for the rest of the pass, once the history's one read
        (`_reset_fills_read`) has failed, since an unread history is no evidence either way."""
        if venue_order_id is None or self._venue_fills_failed:
            return None
        if self._venue_fills_read is None:
            since = (boundary if self._venue_fills_floor is None else self._venue_fills_floor) - _VENUE_READ_MARGIN
            try:
                reports = (self._venue_fills or read_venue_fills)(since)
            except Exception:
                self._venue_fills_failed = True
                logger.critical(
                    "the venue's trade history could not be read for the withdrawal check -- the order's figure decides",
                    exc_info=True,
                )
                return None
            filled: dict[str, float] = {}
            for report in reports:
                key = str(report.venue_order_id)
                filled[key] = filled.get(key, 0.0) + float(report.last_qty)
            self._venue_fills_read = filled
        return self._venue_fills_read.get(venue_order_id, 0.0) >= ledgered - _OVERFILL_TOLERANCE

    def _cached_order(self, row: dict, venue_order_id: str | None, *, in_pass: bool = False):
        """The Cache's answer for `row`: its order (`_cache_lookup`), unless that order was closed by
        a terminal this engine minted (`_minted_terminal`), when the Cache holds this engine's own
        guess and answers nothing, so the venue is asked. Inside the re-read pass (`in_pass`) an open order
        resting on a cancel nobody answered (`_cancel_unanswered`) is withheld the same way; at startup it is
        the classification's (`_adopt_resting_orders`). With the cache, an order a previous process closed with
        a minted terminal is restored closed and withheld here at startup too, and `_venue_answers` says which
        restored rows the venue is asked over."""
        order = self._cache_lookup(row, venue_order_id)
        return None if _minted_terminal(order) or (in_pass and _cancel_unanswered(order)) else order

    def _cache_lookup(self, row: dict, venue_order_id: str | None):
        """The Cache's order for `row`: by the id this engine minted, then by the txid the row
        recorded. The second lookup is the one every order a restart reconciled needs, since the
        adapter's reports carry no client order id and reconciliation names the order by its txid;
        it goes through the Cache's own venue-order-id index rather than an assumption about how
        reconciliation names what it adopts. `cache.order` serves closed orders as readily as open
        ones, and both accessors are typed and refuse a plain str. With the cache enabled the first
        lookup answers for an order a previous process placed too, restored under the id this engine
        minted; `_venue_answers` says which of those the venue is asked over."""
        cache = self._cache
        order = cache.order(ClientOrderId(row["client_order_id"]))
        if order is None and venue_order_id is not None:
            client_order_id = cache.client_order_id(VenueOrderId(venue_order_id))
            order = None if client_order_id is None else cache.order(client_order_id)
        return order

    def _venue_answers(self, row: dict, *, finished: bool) -> bool:
        """Whether the venue is asked over an order the Cache holds (spec 00120 D6): with the cache
        enabled, every finished row with fills, whatever the Cache's copy, and every row of the restored
        set, whatever its copy's status -- the copy is the previous process's view, or the double
        booking's, which reads an order FILLED where the venue says partial (D7), and a check against it
        would compare the ledger with itself. Without the cache the Cache holds only what this boot's
        reconciliation adopted, and it answers as before."""
        if not self._cache_enabled:
            return False
        return finished or self._restored_row(row)

    def _read_id(self, row: dict) -> str | None:
        """The txid a row is read at the venue by: the one it recorded, else its restored copy's
        (`_restored`), which carries the acceptance a ledger row can miss."""
        return _row_venue_order_id(row) or self._restored.get(row["client_order_id"])

    def _marked_here(self, row: dict) -> bool:
        """Whether a sweep of this process marked `row` unmatched under the id it is read by now (`_read_id`)."""
        return (row["client_order_id"], _mark_what(row, self._read_id(row))) in self._marked

    def _restored_row(self, row: dict) -> bool:
        """Whether the Cache held `row`'s order at construction (`_read_restored`): under the id this
        engine minted, or, for an EXTERNAL copy, under the txid the row recorded, which is that copy's
        own client order id. Every row when that read failed, since any row may then have a copy."""
        return self._restored_unread or row["client_order_id"] in self._restored or _row_venue_order_id(row) in self._restored

    def _answer(self, client_order_id: str, answered: bool) -> None:
        """A report that refutes the row's figure takes back an answer an earlier read gave."""
        if answered:
            self._answered.add(client_order_id)
        else:
            self._answered.discard(client_order_id)

    def _settle_restored_intent(self, boundary: datetime, row: dict) -> None:
        """A restored row's intent, written once at the row's terminal while it still reads `pending` (spec
        00120 D8), by the path that ends the row, at the row's own boundary without `self._plan`, the
        sweep's shape: `filled`, or `revoked` naming the row's kind and whether it filled. A row no venue
        report of this process has answered since its last fill or mint (`_answered`), the credit-0 one
        among them, waits, its intent `pending`."""
        if not self._restored_row(row) or row.get("state") in _OPEN_ORDER_STATES:
            return
        if row["client_order_id"] not in self._answered:
            return
        key = (row.get("plan_id"), row.get("intent_index"))
        try:
            pending = {
                (plan_id, index)
                for _, plan_id, index, _ in pending_plan_intents(self._journal_dir, self._now(), since=self._frozen_at)
            }
        except Exception:
            logger.critical(
                "the plan entries could not be read -- the intent of restored row %s keeps the state it has",
                row["client_order_id"],
                exc_info=True,
            )
            return
        if key not in pending:
            return
        if row.get("state") == "filled":
            outcome, reasons = "filled", ()
        else:
            payload = row.get("order")
            kind = "kept reducer" if isinstance(payload, dict) and payload.get("reduce_only") is True else "restored opener"
            how = "partly filled" if float(row["filled_qty"]) > _OVERFILL_TOLERANCE else "without filling"
            outcome, reasons = "revoked", (f"the {kind} ended {how}",)
        _log_intent_end(key[1], key[0], row["intent"]["symbol"], outcome, reasons)
        try:
            update_plan_intent(
                self._journal_dir, boundary, key[0], key[1], outcome=outcome, reasons=reasons, filled_qty=float(row["filled_qty"])
            )
        except Exception:
            logger.critical("intent %s of plan %s could not be journaled as %s", key[1], key[0], outcome, exc_info=True)

    def _attach(self, entry: tuple[datetime, dict], *client_order_ids: str, venue_order_id: str | None) -> None:
        for client_order_id in client_order_ids:
            self._attached[client_order_id] = entry
        if venue_order_id is not None:
            self._attached_by_venue[venue_order_id] = entry

    def _attached_for(self, event) -> tuple[datetime, dict] | None:
        """The row an order event belongs to: by the event's client order id, then by its venue order
        id, which finds a row whose order the event names by an id no key in `_attached` holds."""
        attached = self._attached.get(str(getattr(event, "client_order_id", "")))
        venue_order_id = _venue_order_id_of(event)
        if attached is None and venue_order_id is not None:
            attached = self._attached_by_venue.get(venue_order_id)
        return attached

    def _reconcile_adopted_row(
        self,
        boundary: datetime,
        row: dict,
        venue_filled: float,
        status,
        *,
        order_id: str | None,
        venue_order_id: str | None,
        from_report: bool,
    ) -> bool:
        """One ledgered row against the venue truth its order carries: the quantity the venue says
        filled, and the order's status. Returns whether the venue vouches for the row's figure now --
        the report's, or the ledger's where the trade history covers it (`_answer`). `from_report` says
        whether `venue_filled` is Kraken's order report or the Cache's copy, the figure the trade
        history's cover WARNING names as short.

        The comparison takes exactly one of four arms, on a dead-band of `_OVERFILL_TOLERANCE`: the
        ledgered figure is a SUM of per-fill floats and the venue's is one
        `float(Quantity)`, so a clean multi-fill restart differs by ulps and must be silent. Without
        the dead-band every healthy restart would journal a phantom repair and log a warning.

        A repair is journaled as a REPAIR, not as a fill, and is deliberately not published to the
        fill/fee counters: there is no per-fill detail and no fee behind it, and a fills increment
        with no fee would make the two counters disagree in a way the row cannot explain. One
        knock-on, named rather than discovered later: `_publish_fill` is what admits an instrument
        to `self._traded`, so a leg whose only fill happened while this process was down does not
        enter the realized-PnL gauge until it fills live again.

        The terminal-state write is INDEPENDENT of all four arms, because the commonest
        closed-while-down shape -- a cancel with zero fills -- has no delta at all, and a
        `delta == 0 -> skip` sweep would leave its row open forever. A repair that COMPLETES the
        ledgered quantity writes `filled` and counts the outcome by the same arithmetic and the same
        once-only guard the external path's completion uses; the terminal write alone moves no
        outcome counter, exactly as a terminal event on that path does not.

        When both could speak, the venue's status wins -- it is truth about the ORDER's lifecycle,
        where the completion is an inference from the ledgered quantity -- and the outcome is
        counted only when the state actually written is `filled`, so the counter can never say
        `filled` over a row that says `canceled`. No test pins that precedence, deliberately: neither
        source of the status can produce the conflict. A Cache order's status comes from the
        library's own state machine, where an order filled to its quantity is FILLED and never
        CANCELED/EXPIRED/REJECTED/DENIED. A venue report's status is the adapter's mapping of
        Kraken's own, where an order executed to its full volume is `closed`, and `closed` maps to
        FILLED. The one shape that could fake the conflict on either (an unreadable ledgered qty,
        which reads 0.0) routes to the overshoot trip before the completion arm is consulted.
        Pinning an input the venue cannot produce would be a guard on a door with no caller.

        Every ledger write here is wrapped where it is MADE, never by the caller's per-row wrapper:
        both trip arms have a write in front of them -- the repair on the overshoot arm, the
        terminal state on a closed order's negative one -- so a wrapper spanning the arm would let a
        ledger failure suppress the kill switch on exactly the divergences it exists for. The
        in-process figures are mirrored either way, `_record_trip_fill`'s ruling: they track what
        the venue says filled, not what could be written down.

        The row is attached here rather than left to the classification loop, which only ever sees
        the RESTING orders: that is what puts a closed order's row in the maps too, so a late
        duplicate or racing event for it lands matched rather than counted as the operator's hand
        settle. It is attached under the row's own id, the id the Cache names the order by, and the
        txid, since an event names the order the Cache's way; every ledger write here keys on the
        row's own id whichever of them found it. The mirror carries `state` as well as the quantity
        -- the external path's once-only completion guard reads that state, and its overfill trip
        reads that quantity.
        """
        client_order_id = row["client_order_id"]
        label = _row_label(row, venue_order_id)
        ledgered = row["filled_qty"]
        delta = venue_filled - ledgered
        ordered = _ordered_qty(row)
        repairs = delta > _OVERFILL_TOLERANCE
        if repairs:
            payload = {"event": "reconciled", "at": self._now().isoformat(), "qty": delta, "venue_filled_qty": venue_filled}
            try:
                update_submitted_row(self._journal_dir, boundary, client_order_id, event=payload, add_filled_qty=delta)
            except Exception:
                logger.critical("the repair for adopted order %s could not be journaled", label, exc_info=True)
            row["filled_qty"] = ledgered + delta
            logger.warning(
                "adopted order %s reconciled against the venue: %.10g filled there against the %.10g recorded here",
                label,
                venue_filled,
                ledgered,
            )
        total = row["filled_qty"]
        overshoots = repairs and total > ordered + _OVERFILL_TOLERANCE
        completes = repairs and not overshoots and row.get("state") != "filled" and total >= ordered - _OVERFILL_TOLERANCE
        state = _ADOPTED_TERMINAL_STATES.get(status) or ("filled" if completes else None)
        if state is not None:
            try:
                update_submitted_row(self._journal_dir, boundary, client_order_id, state=state)
            except Exception:
                logger.critical("the startup state for adopted row %s could not be journaled", label, exc_info=True)
            row["state"] = state
        self._attach((boundary, row), client_order_id, *([order_id] if order_id else []), venue_order_id=venue_order_id)
        if completes and state == "filled":
            _inc_order("filled")
        if delta < -_OVERFILL_TOLERANCE and self._trades_cover(boundary, venue_order_id, ledgered) is True:
            # The row keeps its figure and joins the repaired set, so a fill the library later infers for
            # this order credits only what the Cache holds beyond the row.
            self._rows_the_pass_repaired.add(client_order_id)
            logger.warning(
                (
                    "adopted order %s reads %.10g filled on its order figure against the %.10g recorded here, and the venue's "
                    "trade history covers the ledger -- the figure is Kraken's order report as this engine read it, below the "
                    "trade history it read: compare the order's executed volume with its trades at Kraken, no withdrawal"
                )
                if from_report
                else (
                    "adopted order %s reads %.10g filled on its order figure against the %.10g recorded here, and the venue's "
                    "trade history covers the ledger -- the figure is the library's copy without its fills applied, no withdrawal"
                ),
                label,
                venue_filled,
                ledgered,
            )
        elif delta < -_OVERFILL_TOLERANCE:
            # The dangerous direction: the ledger claims more filled than the venue reports, so this
            # engine believes it reduced more than it did. Clamping it to zero would swallow the
            # signal, and it is the same class of divergence the per-order fill trip already guards.
            self._trip_kill(
                f"adopted order {label} shows {venue_filled:.10g} filled at the venue, "
                f"less than the {ledgered:.10g} this engine has already recorded"
            )
            return False
        elif overshoots:
            # The repair is journaled above, before this: the fill happened at the venue, and
            # no-fill-without-a-record has no divergence exemption.
            self._trip_kill(
                f"adopted order {label} shows {total:.10g} filled at the venue, "
                f"more than the {ordered:.10g} the ledger says it was submitted for"
            )
        return True

    def _reconcile_finished_rows(self, rows: dict, venue_orders: dict | None) -> None:
        """The rows the sweep above cannot reach (spec 00100 D16): every ledgered row this engine
        already closed, asked the one question a finished order can still answer wrongly.

        The population is the whole reason this exists. `_reconcile_adopted_rows` runs over the
        re-attach set, which by definition holds only the states an order can still be live in -- so
        a row that reads `filled`, `canceled`, `venue_canceled` or `rejected` is compared against
        nothing, ever. That is fine for everything an order can do going forward and wrong for the
        one thing it can do backwards: the venue withdrawing a fill it already reported. A withdrawal
        lands on a COMPLETED order by construction, which is exactly the row the re-attach set omits.
        A row with no fills has none to withdraw, so only rows with fills are asked, and the restored rows below.

        This engine never sees the withdrawal as an event: it happens to an order this process may
        never have held, and what shows it is the venue's own `filled_qty` for the order having come
        DOWN while the ledger row still carries the quantity this engine recorded, published and
        sized against. The row finds that order, and is marked when it finds none, as an open row
        does in `_reconcile_adopted_rows`; `_mark_unmatched` says how a finished row's mark differs. A
        row of the restored set finds it in the venue's report alone, fills or none, since a credit-0
        fill no re-read pass repaired leaves its figure below the venue's (spec 00120 D8).

        Wrapped per row and around the whole loop for `_reconcile_adopted_rows`' reasons, and the
        ledger write carries its own `try` for the same one: the trip stands behind it, so a
        read-only journal may never swallow a latch.
        """
        try:
            for client_order_id, (boundary, row) in rows.items():
                try:
                    restored = self._restored_row(row)
                    venue_order_id = self._read_id(row)
                    if not row["filled_qty"] > _OVERFILL_TOLERANCE and not (restored and venue_order_id is not None):
                        continue
                    label = _row_label(row, venue_order_id)
                    order = None if restored else self._cached_order(row, venue_order_id)
                    if order is not None and (venue_order_id is None or not self._venue_answers(row, finished=True)):
                        self._reconcile_finished_row(boundary, row, float(order.filled_qty), label, venue_order_id=venue_order_id)
                        continue
                    if venue_order_id is not None and venue_orders is None:
                        continue  # the read failed: unread, not unknowable, and every plan is refused
                    report = None if venue_order_id is None else venue_orders.get(venue_order_id)
                    if report is None:
                        self._mark_unmatched(boundary, row, venue_order_id)
                        continue
                    if not restored and order is None:
                        _log_resting_outside_the_cache(label, report)
                    if restored and float(report.filled_qty) > row["filled_qty"] + _OVERFILL_TOLERANCE:
                        # The copy's own id, where `_read_restored` attached the row while it was open: the repaired
                        # row is re-attached under it, as the open sweep's tail re-attaches its row.
                        held = self._cache_lookup(row, venue_order_id)
                        answered = self._reconcile_adopted_row(
                            boundary,
                            row,
                            float(report.filled_qty),
                            report.order_status,
                            order_id=None if held is None else str(held.client_order_id),
                            venue_order_id=venue_order_id,
                            from_report=True,
                        )
                    else:
                        answered = self._reconcile_finished_row(
                            boundary, row, float(report.filled_qty), label, venue_order_id=venue_order_id
                        )
                    if restored:
                        self._answer(client_order_id, answered)
                    # A restored row's copy is never read for its figure or status: for its own id above, and for
                    # whether the Cache holds it open in the line below.
                    if (
                        restored
                        and report.order_status not in _ADOPTED_TERMINAL_STATES
                        and self._cached_order(row, venue_order_id) is None
                    ):
                        _log_resting_outside_the_cache(label, report)
                except Exception:
                    logger.critical("finished row %s could not be reconciled against the venue", client_order_id, exc_info=True)
        except Exception:
            logger.critical("the finished-row sweep raised -- classifying resting orders anyway", exc_info=True)

    def _reconcile_finished_row(
        self, boundary: datetime, row: dict, venue_filled: float, label: str, *, venue_order_id: str | None = None
    ) -> bool:
        """One closed row against the venue's own figure: does the venue still report the quantity
        this row was closed on? Returns whether the venue vouches for the row's figure, by the order's own
        figure or by the trade history (`_answer`).

        ONE direction, on the same `_OVERFILL_TOLERANCE` dead-band the sweep above uses and for the
        same reason. A shortfall is the withdrawal's whole signature, and it means this engine holds
        less than every figure downstream of the row already says it does: `held`, the position the
        ladder sizes against, the fills and fee counters. That is the same divergence 00098 D7's
        negative arm latches on for an open row, reaching the rows D7 cannot see.

        NOTHING is repaired, reversed or restated, and that is the decision rather than an omission.
        The row records what the venue reported when it reported it, and the withdrawal appends
        beside it, so the two readings sit together for whoever reads the kill. Subtracting instead
        would move the overfill trip's base under it, and would leave a ledger that agrees with the
        venue and no longer shows that they ever disagreed -- deleting exactly the evidence the trip
        is about. There is no next order to size correctly either: a latched kill is the last thing
        this process decides about trading.
        """
        ledgered = row["filled_qty"]
        if venue_filled >= ledgered - _OVERFILL_TOLERANCE:
            return True
        if self._trades_cover(boundary, venue_order_id, ledgered) is True:
            logger.warning(
                "finished order %s reads %.10g filled on its order figure against the %.10g it was closed on, and the venue's "
                "trade history covers the ledger -- no withdrawal",
                label,
                venue_filled,
                ledgered,
            )
            return True
        payload = {
            "event": "withdrawn",
            "at": self._now().isoformat(),
            "qty": venue_filled - ledgered,
            "venue_filled_qty": venue_filled,
        }
        try:
            update_submitted_row(self._journal_dir, boundary, row["client_order_id"], event=payload)
        except Exception:
            logger.critical("the withdrawal on finished row %s could not be journaled", label, exc_info=True)
        self._trip_kill(
            f"order {label} shows {venue_filled:.10g} filled at the venue, less than the "
            f"{ledgered:.10g} this engine recorded and closed it on"
        )
        return False

    # --- the plan's pickup ---------------------------------------------------------------------

    def _pickup(self, now: datetime) -> None:
        path = exec_dir(self._state_dir) / PLAN_FILENAME
        try:
            os.lstat(path)
        except FileNotFoundError:
            # The cheap idle path: no gate read, no venue read, nothing published here -- the tick's
            # `_refresh_gate` is the idle path's one gate read, once a period.
            return
        except OSError, ValueError:
            logger.warning("probe plan %s cannot be stat'd -- no pickup this tick", path, exc_info=True)
            return

        cycle_ts = _boundary(now)

        try:
            plan = parse_plan(path.read_text())
        except (ProbePlanError, OSError, TypeError, ValueError, OverflowError) as exc:
            # An unreadable file cannot be journaled verbatim, so it is journaled as the refusal it
            # is -- and still deleted, or the next tick re-reads the same broken file forever. The
            # builtins join ProbePlanError because a malformed document can leave the parser as one
            # of them, and the reason carries the class: str(exc) alone never says which refused.
            verdict = self._evaluate(now)
            if self._journal_plan(
                cycle_ts,
                verdict,
                now,
                plan_id="unparseable",
                plan={},
                disposition="refused",
                reasons=(f"{type(exc).__name__}: {exc}",),
            ):
                self._delete(path)
            return

        self._accept_plan(plan, cycle_ts=cycle_ts, now=now, path=path)

    def _accept_plan(self, plan, *, cycle_ts: datetime, now: datetime, path: Path | None = None) -> str:
        """The pickup's walls over a parsed plan, its entry journaled under `cycle_ts` with the verdict
        this call evaluates: `"accepted"` sets it running; `"waiting"` is the in-flight wait, nothing
        journaled; `"refused"` is every other exit, an entry the journal could not take among them, and
        the plan does not run. `path` is the drill file's, deleted once its entry is journaled; a plan
        handed in memory has none."""
        verdict = self._evaluate(now)
        if self._kill_tripped:
            # A trip stops THIS plan through `_halt_plan`; without this it would stop nothing else,
            # and a plan dropped afterwards would be picked up and run whenever the kill file could
            # not be written. Journaled and deleted like any other refusal, or the next tick re-reads
            # the same file forever.
            logger.critical("probe plan %s refused: %s", plan.plan_id, _TRIPPED_REFUSAL)
            if self._journal_plan(
                cycle_ts, verdict, now, plan_id=plan.plan_id, plan=plan.raw, disposition="refused", reasons=(_TRIPPED_REFUSAL,)
            ):
                self._delete(path)
            return "refused"

        if self._reconciliation_refusal is not None:
            # The startup pass could not read the venue's orders, so ledgered rows were never compared
            # with what the venue did while this process was down -- a withdrawn fill among them would
            # have latched the kill switch -- or the restored set could not be read, so any order's fill
            # may be a restored copy's, credited nothing. Refused the way the backstop above refuses, for
            # the life of this process.
            logger.critical("probe plan %s refused: %s", plan.plan_id, self._reconciliation_refusal)
            if self._journal_plan(
                cycle_ts,
                verdict,
                now,
                plan_id=plan.plan_id,
                plan=plan.raw,
                disposition="refused",
                reasons=(self._reconciliation_refusal,),
            ):
                self._delete(path)
            return "refused"

        try:
            state = venue_state_from_cache(self._cache, clock=self._now, listed=self.listed_ordermin())
        except Exception:
            logger.warning("venue truth unavailable -- refusing plan %s", plan.plan_id, exc_info=True)
            if self._journal_plan(
                cycle_ts, verdict, now, plan_id=plan.plan_id, plan=plan.raw, disposition="refused", reasons=("no venue truth",)
            ):
                self._delete(path)
            return "refused"

        reads_venue = extends_margin(plan) or (self._cache_enabled and any(intent.action == "open" for intent in plan.intents))
        if reads_venue and not self._nothing_in_flight():
            # The free-margin read (`_margin_floor_refusals`) and the mixed-inventory check's
            # (`_mixed_inventory_refusals`) are signed reads on the trade key, on the passes' nonce terms: on
            # the first tick the startup pass's cancels are still PENDING_CANCEL, so the plan waits in its
            # file for a tick with nothing in flight.
            logger.info("probe plan %s waits for a tick with nothing in flight -- it takes a signed venue read", plan.plan_id)
            return "waiting"
        reasons = plan_refusals(
            plan,
            now=now,
            ledgered=ledgered_plan_ids(self._journal_dir, now),
            max_plan_notional_eur=self._config.exec_max_plan_notional_eur,
        )
        unread = None
        if not reasons and extends_margin(plan):
            reasons, unread = self._margin_floor_refusals(plan)
        if self._cache_enabled and not reasons:
            reasons = [*reasons, *self._mixed_inventory_refusals(plan, state)]
        intents = [
            {"index": i, "intent": raw, "outcome": "pending", "reasons": [], "filled_qty": 0.0}
            for i, raw in enumerate(plan.raw["intents"])
        ]
        # Journal FIRST, delete SECOND, run THIRD. A crash in between re-picks the file next tick,
        # where the now-ledgered plan_id refuses it and the delete still runs; only a filesystem
        # restore brings it back, straight into the TTL and dedup walls.
        if not self._journal_plan(
            cycle_ts,
            verdict,
            now,
            plan_id=plan.plan_id,
            plan=plan.raw,
            disposition="refused" if reasons else "accepted",
            reasons=reasons,
            intents=[] if reasons else intents,
        ):
            return "refused"
        self._delete(path)
        if reasons:
            logger.warning("probe plan %s refused: %s", plan.plan_id, "; ".join(reasons))
            return "refused"
        self._plan = plan
        self._plan_cycle_ts = cycle_ts
        if path is not None:
            self._plan_window_close = None
        self._index = 0
        self._resolved_notional = {}
        self._free_margin_unread = unread
        return "accepted"

    def _margin_floor_refusals(self, plan) -> tuple[list[str], str | None]:
        """The margin floor against Kraken's free margin read now (`read_free_margin`), never the Cache's account
        summary: the floor's refusals of the plan, and the read's failure or None. A read that fails is logged and
        refuses nothing here: `_start_intent` refuses each of the plan's margin opens by it, and no other intent."""
        try:
            free = (self._venue_free_margin or read_free_margin)()
        except Exception as exc:
            unread = f"Kraken's free margin could not be read for the margin floor -- {type(exc).__name__}: {exc}"
            logger.warning("probe plan %s: %s", plan.plan_id, unread)
            return [], unread
        logger.info("probe plan %s: Kraken's free margin reads %.2f EUR at its pickup", plan.plan_id, free)
        return list(margin_floor_refusals(plan, free_margin_eur=free)), None

    def _mixed_inventory_refusals(self, plan, state) -> list[str]:
        """Spec 00120 D12's refusal of an opening intent that would put a spot lot beside a margin lot on
        one pair, the margin figure the venue's (`read_venue_positions`) and the spot figure the newest
        venue book's balances (`_venue_book`), a process that has read none refusing every opening intent
        before the margin read; the spot floor is the pair's `ordermin`, since a lot under it is dust the
        engine cannot sell and would refuse every margin open on the pair while the cache is enabled."""
        opens = [(index, intent) for index, intent in enumerate(plan.intents) if intent.action == "open"]
        if not opens:
            return []
        if self._venue_book is None:
            return [f"intent {index}: {_BALANCES_UNREAD}" for index, _ in opens]
        try:
            margin = (self._venue_positions or read_venue_positions)()
        except Exception as exc:
            return [
                f"intent {index}: the venue's margin positions could not be read for the mixed-inventory check -- "
                f"{type(exc).__name__}: {exc}"
                for index, _ in opens
            ]
        out: list[str] = []
        for index, intent in opens:
            base = intent.symbol.split("/")[0]
            try:
                spot = _spot_balance(self._venue_book.balances, base)
            except Exception as exc:
                out.append(f"intent {index}: {intent.symbol} spot inventory could not be read -- {type(exc).__name__}: {exc}")
                continue
            held = margin.get(intent.symbol, 0.0)
            floor = max(state.instruments[intent.symbol].ordermin, FLAT_TOLERANCE)
            if intent.leverage is None and abs(held) > FLAT_TOLERANCE:
                out.append(
                    f"intent {index}: a spot open on {intent.symbol} beside a margin position of {held:.10g} there"
                    " -- the cache's restore does not distinguish them"
                )
            elif intent.leverage is not None and spot >= floor:
                out.append(
                    f"intent {index}: a margin open on {intent.symbol} beside {spot:.10g} {base} spot inventory"
                    " -- the cache's restore does not distinguish them"
                )
        return out

    def _pump(self, now: datetime) -> None:
        if self._plan is None:
            return
        # A plan is running: publish a fresh verdict on every tick -- and this ONE evaluation is
        # also what an order in flight is polled against, so a tick never reads the gate twice.
        verdict = self._evaluate(now)
        if self._active is not None:
            self._poll(now, verdict)
            return
        while self._active is None and self._plan is not None:
            if self._index >= len(self._plan.intents):
                logger.info("probe plan %s has no intents left to run", self._plan.plan_id)
                self._plan = None
                return
            self._start_intent(now)

    def _poll(self, now: datetime, verdict: GateVerdict) -> None:
        """The timer's whole authority over an in-flight intent. A RESTING order, or a reprice
        waiting for its tick, is revocable or time-boxable: a cancel is already outstanding in
        `cancelling`, and an IOC resolves at the venue within the tick rather than sitting there."""
        active = self._active
        if active.phase == "awaiting_quote":
            if now > active.quote_deadline:
                self._finish_active("refused", (f"no quote within {int(_QUOTE_WAIT.total_seconds())}s",))
            return
        if active.phase == "awaiting_reprice":
            # Nothing rests, so a revoke ends the intent on this tick with no cancel to wait on; the
            # checks are `resting`'s, in `resting`'s order, after `_resubmit`'s completion test: a
            # detached fill can complete the intent inside the wait, and a feed silent from then on
            # would otherwise revoke what has already filled.
            if active.target_qty - active.filled < active.constraints.lot_step:
                self._finish_active("filled", (), active.filled)
            elif not _level_permits(verdict.level, active.intent):
                active.revoke_reasons = tuple(verdict.reasons)
                self._finish_revoked(active)
            elif active.feed_at is not None and now - active.feed_at > _QUOTE_SILENCE:
                active.revoke_reasons = ("quote_silence",)
                self._finish_revoked(active)
            elif now > active.timebox_at:
                try:
                    self._time_box_with_nothing_resting(active)
                except Exception:
                    # In `execute` mode the box fires the IOC, a resubmission, so a raise takes the quote
                    # handler's refusal, `filled` carried, `_submit`'s rule.
                    logger.exception("executor time-box handling raised -- refusing the intent")
                    if self._active is not None:
                        self._finish_active("refused", ("time-box handling failed",), self._active.filled)
            return
        if active.phase != "resting":
            # `cancelling` and `ioc` are both waiting on the venue. An answer that never comes is an
            # unknown outcome, and the intent takes the same ambiguity exit as any other.
            if active.phase_deadline is not None and now > active.phase_deadline:
                if active.phase == "cancelling":
                    # The order may rest with no timeout event left to arm the pass: an acceptance landing while the
                    # cancel is out, the library's flagged re-read or the venue's own late one, leaves it ACCEPTED and
                    # out of flight.
                    self._arm_reread_after_mint()
                self._strand_ambiguous(active, f"no venue answer within {int(_ACK_WAIT.total_seconds())}s of the {active.phase}")
            return

        if (
            active.venue_order_id is None
            and active.order_filled == 0.0
            and active.placed_at is not None
            and now - active.placed_at > _ACK_WAIT
        ):
            # No acceptance and no fill since the submission: under `RETAIN_UNRESOLVED` the library keeps such an
            # order SUBMITTED and in flight for good and publishes nothing a strategy receives, and `orders_open`
            # -- the trip's sweep, the startup classification -- never lists it. The cancel by client order id is
            # the one that reaches it; its answer, or the `cancelling` deadline, ends the intent.
            logger.warning(
                "order %s has no venue acknowledgement %ds after its submission -- cancelling it by its client order id",
                active.client_order_id,
                int((now - active.placed_at).total_seconds()),
            )
            self._revoke(active, ("no_venue_acknowledgement",))
            return
        # The kill file, a disarm, the restart hold latching, and the venue leaving online all reach
        # here as a level this intent no longer clears -- one condition, read off the same verdict.
        if not _level_permits(verdict.level, active.intent):
            self._revoke(active, verdict.reasons)
            return
        if active.feed_at is not None and now - active.feed_at > _QUOTE_SILENCE:
            # The order rests at a touch nobody is updating.
            self._revoke(active, ("quote_silence",))
            return
        if now > active.timebox_at:
            # Only `execute` crosses when its box elapses. Both resting modes exist never to fill,
            # so for them the box cancels and stops there. Written `== "execute"` rather than
            # `!= "rest-cancel"` so a fourth mode inherits the arm that cannot cross; the pin on
            # `MODES` is what forces this line to be re-read when one arrives.
            active.cancel_requested = True
            active.falling_back = active.intent.mode == "execute"
            active.hold_expired = active.intent.mode == "rest-hold"
            active.drill_cancel = active.intent.mode == "rest-cancel"
            active.revoke_reasons = ("time box elapsed",)
            self._enter(active, "cancelling")
            self._cancel(active)

    def _time_box_with_nothing_resting(self, active: _ActiveIntent) -> None:
        """The time-box elapsing while a reprice waits: `_on_cancel_ack`'s requested arm less the
        cancel, since no order is out to cancel."""
        if active.intent.mode == "execute":
            self._fallback(active)
        elif active.intent.mode == "rest-cancel":
            self._finish_active("rest_cancel_ok" if active.filled == 0.0 else "partial", (), active.filled)
        else:
            self._finish_active("rest_hold_expired" if active.filled == 0.0 else "partial", (), active.filled)

    def _start_intent(self, now: datetime) -> None:
        """Always either arms `_active` or advances `_index` -- `_pump`'s loop depends on it."""
        plan = self._plan
        index = self._index
        intent = plan.intents[index]

        if self._plan_window_close is not None and now > self._plan_window_close:
            logger.info(
                "intent %d of plan %s carries to the next boundary -- the submission window closed at %s",
                index,
                plan.plan_id,
                self._plan_window_close.isoformat(),
            )
            self._journal_intent(index, "carried", ("the submission window closed",))
            _inc_order("carried")
            self._index += 1
            return

        # The per-intent belt behind the plan-level wall: a submitted row for this key means the
        # order already exists, whatever this process remembers.
        if (plan.plan_id, index) in ledgered_intent_keys(self._journal_dir, now):
            logger.warning("intent %d of plan %s already has a submitted row -- not resubmitting", index, plan.plan_id)
            self._journal_intent(index, "already_ledgered", ())
            self._index += 1
            return

        verdict = self._evaluate(now)
        if not _level_permits(verdict.level, intent):
            self._refuse_intent(index, verdict.reasons)
            return

        if self._free_margin_unread is not None and _extends_margin(intent):
            self._refuse_intent(index, (self._free_margin_unread,))
            return

        try:
            state = venue_state_from_cache(self._cache, clock=self._now, listed=self.listed_ordermin())
        except Exception:
            logger.warning("venue truth unavailable -- refusing intent %d of plan %s", index, plan.plan_id, exc_info=True)
            self._refuse_intent(index, ("no venue truth",))
            return

        constraints = state.instruments.get(intent.symbol)
        if constraints is None:
            self._refuse_intent(index, (f"{intent.symbol} is absent from venue truth",))
            return

        decision = _CloseDecision()
        if intent.action == "close":
            decision = self._classify_close(intent, state, verdict.level)
            if decision.refusal is not None:
                self._refuse_intent(index, (decision.refusal,))
                return

        instrument_id = InstrumentId.from_str(INSTRUMENT_IDS[intent.symbol])
        try:
            # Before the subscribe, and guarded like the venue-truth read above: this is the second
            # Cache read of the same instant, and a raise after subscribing would leak the quote
            # subscription until restart.
            own_position_before = sum(
                float(p.signed_qty) for p in self._cache.positions_open(instrument_id=instrument_id, strategy_id=self._strategy_id)
            )
        except Exception:
            logger.warning("own position unreadable -- refusing intent %d of plan %s", index, plan.plan_id, exc_info=True)
            self._refuse_intent(index, ("no venue truth",))
            return
        self._client.subscribe_quotes(instrument_id)
        self._client.subscribe_book_deltas(instrument_id, BookType.L2_MBP, depth=_BOOK_DEPTH)
        self._active = _ActiveIntent(
            index=index,
            intent=intent,
            raw_intent=plan.raw["intents"][index],
            instrument_id=instrument_id,
            constraints=constraints,
            phase="awaiting_quote",
            started_at=now,
            quote_deadline=now + _QUOTE_WAIT,
            timebox_at=now + (timedelta(minutes=intent.hold_minutes) if intent.mode == "rest-hold" else _TIME_BOX),
            close_qty=decision.qty if intent.action == "close" else None,
            reduce_only=decision.reduce_only,
            position_before=state.positions.get(intent.symbol, 0.0),
            own_position_before=own_position_before,
        )

    def _classify_close(self, intent: ProbeIntent, state, level: str) -> _CloseDecision:
        """D10's classification, taken at intent start off the venue truth this intent was resolved
        against. A margin closer (leverage present) reads the Cache's live position -- the same
        `sum(signed_qty)` the frozen snapshot already computed, so the sizing and the venue-truth
        artifact can never disagree; a spot disposal reads the spot balances of the newest venue book this
        process has read (`_venue_book`), and a process that has read none refuses: an empty book would read
        every balance as zero, which at `full` admits the sell on the signed figure alone."""
        if intent.leverage is not None:
            return _classify_margin_close(intent, state.positions.get(intent.symbol, 0.0))
        if self._venue_book is None:
            return _CloseDecision(refusal=_BALANCES_UNREAD)
        try:
            return _classify_spot_close(
                intent, balances=self._venue_book.balances, level=level, ordermin=state.instruments[intent.symbol].ordermin
            )
        except Exception:
            logger.warning("the venue's balance for %s is unreadable -- refusing", intent.symbol, exc_info=True)
            return _CloseDecision(refusal="the venue's balance could not be read")

    # --- quotes --------------------------------------------------------------------------------

    def on_quote(self, tick) -> None:
        try:
            active = self._active
            if active is None:
                return
            if str(getattr(tick, "instrument_id", "")) != str(active.instrument_id):
                return
            bid = _as_price(getattr(tick, "bid_price", None))
            ask = _as_price(getattr(tick, "ask_price", None))
            stored = bid is not None and ask is not None
            if stored:
                # Both sides or neither: a reprice needs the near touch and the IOC fallback the
                # far one, and half a book is not a book to price either against.
                active.bid, active.ask = bid, ask
                active.feed_at = self._now()
                active.quote_seq += 1
            if active.phase == "awaiting_quote":
                self._first_submission(active)
            elif active.phase == "awaiting_reprice" and stored:
                self._reprice_at_touch(active)
        except Exception:
            logger.exception("executor quote handling raised -- refusing the intent")
            if self._active is not None:
                # `filled` carried, `_submit`'s rule: a resubmission runs here, and a raise after
                # earlier orders filled must not erase what was bought from the operator's summary.
                self._finish_active("refused", ("quote handling failed",), self._active.filled)

    def on_book_deltas(self, deltas) -> None:
        """A message of the active pair's book proves its feed alive, and does nothing else: the touch is the quote's,
        both sides or neither (`on_quote`), so a delta never prices an order."""
        active = self._active
        if active is not None and str(getattr(deltas, "instrument_id", "")) == str(active.instrument_id):
            active.feed_at = self._now()

    def _limit_price(self, active: _ActiveIntent) -> float | None:
        """The resting price for this intent's side and mode, or None when no usable touch is known.

        `execute` joins the touch -- a buy the bid, a sell the ask; crossing the spread would be
        taking. `rest-cancel` is a drill that must never fill, so it prices `_REST_CANCEL_OFFSET`
        away on the passive side instead: joining the touch can fill in the instant between the
        venue's acknowledgment and this process's cancel. `rest-hold` rests the same way but at the
        distance its own intent declared, because an order meant to sit for many minutes chooses how
        far from the touch it is willing to sit.
        """
        touch = active.bid if active.intent.side == "buy" else active.ask
        if touch is None:
            return None
        if active.intent.mode == "rest-cancel":
            offset = _REST_CANCEL_OFFSET
        elif active.intent.mode == "rest-hold":
            offset = active.intent.offset_pct / 100.0  # the field is PERCENT; the arithmetic is a fraction
        else:
            return touch
        return touch * (1 - offset) if active.intent.side == "buy" else touch * (1 + offset)

    def _opposite_touch(self, active: _ActiveIntent) -> float | None:
        """What the marketable fallback is bounded by: a buy's ask, a sell's bid. A limit, always --
        a market order has no price bound at all, which is the one thing this path may not emit."""
        return active.ask if active.intent.side == "buy" else active.bid

    def _over_cap_reason(self, active: _ActiveIntent, target_qty: float, price: float) -> str | None:
        """D8's sizing-time half of the plan-notional cap, and the only place a `qty` intent meets
        it: `plan_refusals` had no price to convert its base quantity with, so it counted the intent
        as 0.00 EUR. There is no exclusion -- the disposal's real notional cumulates with the plan's
        declared ones. Checked on the PRE-floor target, which can only overstate the order.
        """
        if active.intent.qty is None:
            return None  # a notional intent was already summed, in EUR, at the plan wall
        notional = target_qty * price
        cap = self._config.exec_max_plan_notional_eur
        declared = sum(i.notional_eur or 0.0 for i in self._plan.intents)
        resolved = sum(value for index, value in self._resolved_notional.items() if index != active.index)
        total = declared + resolved + notional
        if total > cap:
            return f"plan notional {total:.2f} EUR exceeds the cap {cap:.2f} EUR"
        self._resolved_notional[active.index] = notional
        return None

    def _place(self, active: _ActiveIntent, target_qty: float, price: float, *, time_in_force, post_only: bool) -> tuple[str, str]:
        """Size, build and submit ONE order through the chokepoint. Returns
        `(result, detail)` where result is `_submit`'s outcome or the local `"below_minimum"` /
        `"error"` -- the caller owns what each means for the intent, because the same sizing failure
        is a refusal before the first order and a terminal partial after one has filled.
        """
        intent = active.intent
        try:
            sized = size_probe_order(target_qty, price, active.constraints)
        except EngineError as exc:
            return "error", str(exc)
        if isinstance(sized, BelowMinimum):
            return "below_minimum", sized.reason

        instrument = self._cache.instrument(active.instrument_id)
        if instrument is None:
            return "error", f"{intent.symbol}: instrument not found in Cache"

        # `reduce_only` is passed ONLY when the classification set it (a margin closer). Kraken's
        # reduce-only is a margin-order concept, so a spot order never carries it at all.
        flag = {"reduce_only": True} if active.reduce_only else {}
        # `make_qty` REFUSES a quantity that rounds to zero, and it is called outside the try above.
        # What keeps that unreachable is `size_order`: it floors to `lot_step`, so `sized.qty` is a
        # whole number of increments, and the notional floors refuse zero of them. `ordermin` is the
        # usual one, but it reads 0.0 when the venue reports no minimum, and 0.0 < 0.0 refuses
        # nothing -- the floor that always holds is the committed `costmin`, positive on every leg.
        order = self._client.order_factory.limit(
            instrument_id=active.instrument_id,
            order_side=OrderSide.BUY if intent.side == "buy" else OrderSide.SELL,
            quantity=instrument.make_qty(sized.qty),
            price=instrument.make_price(sized.price),
            time_in_force=time_in_force,
            post_only=post_only,
            **flag,
        )
        active.order = order
        active.order_qty = sized.qty
        active.order_filled = 0.0
        active.venue_order_id = None
        # A new order carries none of the previous one's in-flight state: a cancel ack arriving for
        # THIS order must not be read as the ack of the cancel that ended the last one.
        active.cancel_requested = False
        active.falling_back = False
        active.order_payload = {
            "symbol": intent.symbol,
            "side": intent.side,
            "qty": sized.qty,
            "price": sized.price,
            "notional": sized.notional,
            "time_in_force": "IOC" if time_in_force == TimeInForce.IOC else "GTC",
            "post_only": post_only,
            "leverage": intent.leverage,
            # The startup pass's ONLY witness: whether the order this row stands for was a reducer.
            "reduce_only": active.reduce_only,
            # The quote this order was priced from: two rows of one intent sharing a `quote_seq` were priced off one tick.
            "bid": active.bid,
            "ask": active.ask,
            "quote_seq": active.quote_seq,
        }
        active.priced_seq = active.quote_seq
        params = {"leverage": intent.leverage} if intent.leverage is not None else None
        return self._submit(active, order, params), ""

    def _first_submission(self, active: _ActiveIntent) -> None:
        price = self._limit_price(active)
        if price is None:
            self._finish_active("refused", (f"no usable touch price for {active.intent.symbol}",))
            return
        # A close intent's quantity is D10's, not the plan's: a margin closer is sized from the live
        # position, and a disposal from the qty the venue's balance did not refute.
        if active.close_qty is not None:
            target_qty = active.close_qty
        elif active.intent.qty is not None:
            target_qty = active.intent.qty
        else:
            target_qty = active.intent.notional_eur / price
        over_cap = self._over_cap_reason(active, target_qty, price)
        if over_cap is not None:
            self._finish_active("refused", (over_cap,))
            return

        result, detail = self._place(active, target_qty, price, time_in_force=TimeInForce.GTC, post_only=True)
        if result in ("below_minimum", "error"):
            self._finish_active("refused", (detail,))
            return
        if result == "ambiguous":
            self._drop_remainder_after_ambiguity(active)
            return
        if result == "refused":
            self._finish_active()
            return
        active.target_qty = active.order_qty
        self._enter(active, "resting")

    def _reprice(self, active: _ActiveIntent) -> None:
        """Two callers: the venue's synchronous post-only rejection and its accept-then-cancel. The
        rejection arm is unconditional; the accept-then-cancel arm is filtered before it arrives,
        since a rest-hold order's venue cancel is terminal. The counter counts RESUBMISSIONS -- the
        first submission was never a reprice -- so `_MAX_REPRICES` of them happen; the next crossing
        spends the maker budget, and in `execute` mode that crosses through the bounded IOC rather
        than ending the intent, since an unfilled leg strands the probe.

        A crossing says the stored touch is behind the venue's book, so the resubmission prices off
        a tick newer than the one that priced the order it replaces: at once when one has already
        arrived, else from `awaiting_reprice` when `on_quote` stores one; without the wait each
        resubmission rides its own rejection or cancel dispatch, and the whole budget is spent off
        one tick. The wait is entered with the ended order detached, so a fill racing the cancel or
        a replayed ack takes the detached path -- a row append with no state claim, the fill
        credited to the intent -- and spends no budget."""
        if active.cancel_requested:
            # A cancel is already out, so this order is over either way -- but WHY it is out decides
            # what happens next, and the two answers are opposites. A revoke (kill file, disarm,
            # hold, venue offline, quote silence) declared the book untradeable: stop, and never
            # reprice onto exactly that book. The time-box declared only the MAKER attempt over:
            # cross now. Conflating them would silently drop the fallback, and the fallback is why
            # maker-first is acceptable at all -- an unfilled leg strands the probe. Guarded HERE so
            # both crossing surfaces get the distinction from one check.
            if active.falling_back:
                self._fallback(active)
            else:
                self._finish_revoked(active)
            return
        active.reprices += 1
        if active.reprices > _MAX_REPRICES:
            if active.intent.mode == "execute":
                self._fallback(active)
            else:
                self._finish_active("unfilled", ("reprice budget exhausted",), active.filled)
            return
        if active.quote_seq > active.priced_seq:
            self._reprice_at_touch(active)
            return
        active.client_order_id = active.order = None
        self._enter(active, "awaiting_reprice")

    def _reprice_at_touch(self, active: _ActiveIntent) -> None:
        price = self._limit_price(active)
        if price is None:
            self._finish_active("refused", (f"no usable touch price for {active.intent.symbol}",), active.filled)
            return
        self._resubmit(active, price, time_in_force=TimeInForce.GTC, post_only=True, next_phase="resting")

    def _fallback(self, active: _ActiveIntent) -> None:
        """The bounded marketable fallback: at most `_MAX_IOC_ATTEMPTS` limit-IOC orders at the
        opposite touch, each sized to what is still owed. The budget spent unfilled is a terminal
        `unfilled` for the operator, never a further attempt."""
        if active.ioc_attempts >= _MAX_IOC_ATTEMPTS:
            self._finish_active("unfilled", ("the bounded fallback did not fill",), active.filled)
            return
        active.ioc_attempts += 1
        price = self._opposite_touch(active)
        if price is None:
            self._finish_active("refused", (f"no usable touch price for {active.intent.symbol}",), active.filled)
            return
        self._resubmit(active, price, time_in_force=TimeInForce.IOC, post_only=False, next_phase="ioc")

    def _resubmit(self, active: _ActiveIntent, price: float, *, time_in_force, post_only: bool, next_phase: str) -> None:
        """Every order after the first, sized to `target_qty - filled`. Quantity conservation is the
        whole point: a resubmission at the intent's full size would re-buy what the earlier orders
        already got. A remainder the venue cannot accept is a terminal `partial` -- a legitimate end
        state -- never an order that would only be rejected.
        """
        if active.target_qty - active.filled < active.constraints.lot_step:
            # A late fill on the order this one replaces can complete the intent before the tick
            # arrives: `_on_fill`'s completion test, so the intent ends `filled`, where sizing would
            # refuse the zero remainder as below the minimum and end it `partial` carrying its whole
            # quantity.
            self._finish_active("filled", (), active.filled)
            return
        # The target and every fill are whole lots, so the nearest lot is the remainder itself; flooring the float
        # subtraction would leave a lot unasked wherever it lands a hair under.
        lot_step = active.constraints.lot_step
        remainder = _floor_to_step(active.target_qty - active.filled + lot_step / 2, lot_step)
        result, detail = self._place(active, remainder, price, time_in_force=time_in_force, post_only=post_only)
        if result == "below_minimum":
            self._finish_active("partial", (detail,), active.filled)
            return
        if result == "error":
            self._finish_active("refused", (detail,), active.filled)
            return
        if result == "ambiguous":
            self._drop_remainder_after_ambiguity(active)
            return
        if result == "refused":
            self._finish_active(None, (), active.filled)
            return
        self._enter(active, next_phase)

    def _enter(self, active: _ActiveIntent, phase: str) -> None:
        """Move to `phase`, arming the venue-answer deadline for the two phases that wait on one and
        clearing it everywhere else -- a stale deadline would strand an intent that is not waiting.

        Entering `resting` also stamps `placed_at`. Both submission paths funnel through here, so an
        order that replaced an earlier one carries its OWN placement time, never the intent's.
        """
        active.phase = phase
        active.phase_deadline = self._now() + _ACK_WAIT if phase in ("cancelling", "ioc") else None
        if phase == "resting":
            active.placed_at = self._now()

    def _strand_ambiguous(self, active: _ActiveIntent, reason: str) -> None:
        """The one exit for an outcome the venue never established: journal the intent ambiguous and
        halt the plan. Nothing is submitted, and the executor is free to pick up a later plan --
        parking the intent instead would leave `self._plan` set and silently ignore every one."""
        logger.critical("intent %d of plan %s: %s -- the plan stops here", active.index, self._plan.plan_id, reason)
        self._journal_intent(active.index, "ambiguous", (reason,), active.filled)
        _inc_order("ambiguous")
        self._drop_remainder_after_ambiguity(active)

    def _revoke(self, active: _ActiveIntent, reasons) -> None:
        """Pull the resting order and stop: NO fallback follows a revocation. Whatever revoked it --
        the kill file, a disarm, the hold, the venue going offline, a dead quote feed, an order the
        venue has not acknowledged `_ACK_WAIT` after its submission -- is a reason
        not to be at the venue at all, and a marketable IOC would be the most aggressive order this
        path can emit. Terminal on the cancel ack, where the row is written."""
        active.cancel_requested = True
        active.falling_back = False
        active.revoke_reasons = tuple(reasons)
        self._enter(active, "cancelling")
        self._cancel(active)

    def _cancel(self, active: _ActiveIntent) -> None:
        try:
            self._client.cancel_order(active.order.client_order_id)
        except Exception:
            # No retry and no fallback: the order may still rest, and the intent stays in
            # `cancelling` -- an open ledger row for reconciliation, and no further order.
            logger.critical("cancel of %s raised -- the order may still rest at the venue", active.client_order_id, exc_info=True)

    # --- the weekly tracking-error trip ----------------------------------------------------------

    def on_boundary(self, boundary: datetime) -> None:
        """The 4-hourly boundary alert's one call into the executor, made after that boundary's
        cycle has journaled.

        Its first act journals the folded verdict (`_fold_holds`) into the boundary's exec record, over
        the gate's bare one the boundary sink wrote there: the merge replaces the verdict fields alone,
        so the record's `level` is the one `held_back` reads, and a boundary whose cycle raised and
        wrote no record gets one. Its publish is the boundary's first folded write of the gate level,
        the sink leaving it, and leaves the heartbeat to the sink, so a failing sink write still starves
        the staleness rule; a raise before it leaves the level the last publish set: the executor's
        folded one, or in its first minute `run()`'s startup one, which the restart hold keeps at
        reduce-only or below.

        Its second act scores the most recently closed week (`_evaluate_tracking`), and this is THE
        call site of that trip: the alert chain fires once per boundary, after the cycle has
        journaled, whether or not anything is trading -- the stopped-placing state the trip exists to
        catch included -- and it reads neither the plan file nor the venue.

        Its third act arms the boundary's cycle plan (`_arm_cycle_draft`), which the tick drafts: the
        draft's book read waits for a tick with nothing in flight, and the alert holds the event loop.

        Wrapped, and the wrapping is not defensive habit: the caller invokes this from a `finally`,
        so a raise here would either reach the alert chain or REPLACE an in-flight exception from the
        cycle with one from a measurement. The third act is wrapped on its own and runs whatever the
        first two raised: a scoring defect never stops the boundary's plan.
        """
        try:
            now = self._now()
            self._derive_day_loss_hold(_aware_utc(boundary))
            verdict = self._evaluate(now, heartbeat=False)
            write_exec_record(self._journal_dir, boundary, verdict, evaluated_at=now)
            self._evaluate_tracking(boundary)
        except Exception:
            # Publishes, rather than falling silent: an escape here leaves the last verdict standing
            # on the board, so a trip that has stopped working reads exactly like one that keeps
            # passing. Same opening phrase as every other refusal, so ONE grep finds them all --
            # this one carries a traceback under it. The metrics hook is itself exception-guarded.
            logger.exception("the most recently closed week is not scored: the evaluation itself raised")
            _set_tracking_state(_TRACKING_UNSCORED)
        self._arm_cycle_draft(boundary)

    # --- the cycle plan ------------------------------------------------------------------------

    def _read_cycle_record(self, boundary: datetime) -> CycleRecord | None:
        """The boundary's cycle record, validated, or None when the boundary has none to draft from: no
        `cycle-<HH>.json`, or a failed cycle's `failed-cycle-<HH>.json` sidecar beside it. A record that will not
        validate, or that names another cycle than its path's, raises."""
        day = self._journal_dir / f"{boundary:%Y-%m-%d}"
        path = day / f"cycle-{boundary:%H}.json"
        if (day / f"failed-cycle-{boundary:%H}.json").exists() or not path.exists():
            return None
        record = from_json(path.read_text())
        require_comparable_cycle_ts(record)
        validate_record(record)
        if record.cycle_ts != boundary:
            raise EngineJournalError(f"{path} names the cycle {record.cycle_ts.isoformat()}, not {boundary.isoformat()}")
        return record

    def _arm_cycle_draft(self, boundary: datetime) -> None:
        """Arm the boundary's cycle plan, drafted on the tick (`_draft_cycle_plan`), or write the boundary's draft record
        `no-cycle` when it has no cycle record to draft from -- none, a sidecar beside it, or one that will not
        validate -- and arm nothing. A draft still pending from an earlier boundary is closed `window-closed` first.
        Once a boundary is armed in this process the first tick's re-arm (`_rearm_cycle_draft`) has nothing to look
        for. Wrapped whole: it runs from the boundary alert's `finally` and from the tick.

        With `accumulation_enabled` off it arms and writes nothing, and every act of the loop follows a draft armed here."""
        self._draft_rearm_checked = True
        try:
            if not self._config.accumulation_enabled:
                logger.info("accumulation loop disabled by config; the boundary drafts nothing")
                return
            boundary = _aware_utc(boundary)
            now = self._now()
            if self._pending_draft is not None:
                logger.warning(
                    "the boundary %s drafted nothing before the boundary %s was armed -- its plan is not drafted",
                    self._pending_draft.boundary.isoformat(),
                    boundary.isoformat(),
                )
                self._finish_draft(now, "window-closed")
            try:
                record = self._read_cycle_record(boundary)
            except Exception:
                logger.warning(
                    "the cycle record for %s will not validate -- the boundary drafts nothing", boundary.isoformat(), exc_info=True
                )
                record = None
            if record is None:
                logger.warning(
                    "the boundary %s has no cycle record to draft from -- it drafts nothing, and the next boundary's draft "
                    "absorbs the gap",
                    boundary.isoformat(),
                )
                self._write_draft_record(boundary, now, "no-cycle", {}, (), None)
                return
            self._pending_draft = _PendingDraft(
                boundary=boundary, record=record, tries=_REREAD_ATTEMPTS, window_close=boundary + _SUBMISSION_WINDOW
            )
        except Exception:
            logger.exception("the boundary's cycle plan could not be armed -- it drafts nothing")

    def _rearm_cycle_draft(self, now: datetime) -> None:
        """The first tick after the startup pass, once: a boundary inside its submission window whose cycle record
        exists and whose draft record is absent or names no plan is armed again -- its alert fired in a previous
        process. A record that names a plan says the boundary drafted, and is left as it stands; a plan journaled with
        no record written meets the dedup wall when it is drafted again."""
        self._draft_rearm_checked = True
        if self._pending_draft is not None:
            return
        boundary = _boundary(now)
        try:
            if boundary + _SUBMISSION_WINDOW < now:
                return
            if not (self._journal_dir / f"{boundary:%Y-%m-%d}" / f"cycle-{boundary:%H}.json").exists():
                return
            path = accum_record_path(self._journal_dir, boundary)
            if path.exists() and read_accum_record(path).get("plan_id") is not None:
                return
        except Exception:
            logger.warning(
                "the boundary %s's draft record could not be read at start -- its plan is not drafted again",
                boundary.isoformat(),
                exc_info=True,
            )
            return
        self._arm_cycle_draft(boundary)

    def _mark_equity(self, book: VenueBook, record: CycleRecord, now: datetime, *, draft: _PendingDraft) -> dict:
        """The boundary's equity mark, the figures its draft record carries. `equity_eur` is the book's EUR total -- the
        spot row and `EUR.M` -- and its basket coin, spot and earn-coded, at the record's closes (`_book_coin_eur`), so a
        move into Auto Earn or into `EUR.M` reads as no loss. A drawdown of `_DRAWDOWN_KILL_BPS` latches the kill switch
        here, ahead of the table, so the plan the draft still assembles meets the backstop.

        A record whose closes lack a base, or that carries no NAV, marks nothing: an unpriced coin is not a total loss."""
        boundary = record.cycle_ts
        unpriced = sorted(base for base in _SPOT_SYMBOL_BY_BASE if record.closes is None or base not in record.closes)
        if unpriced or record.nav is None:
            logger.warning(
                "the boundary %s marks no equity: the cycle record carries %s -- neither drawdown trip is evaluated",
                boundary.isoformat(),
                f"no close for {', '.join(unpriced)}" if unpriced else "no NAV",
            )
            return dict.fromkeys(("equity_eur", "hwm_eur", "drawdown_bps", "day_loss_bps")) | {"day_loss_hold": self._day_loss_hold}
        nav = record.nav
        equity = book.eur_total + _book_coin_eur(book, record.closes)
        start = self._series_start()
        minted = start is None or draft.minted_series
        scan = accum_records_since(self._journal_dir, boundary if minted else start, boundary)
        # The replaced record: out of the HWM and the base, in the hold unless this draft minted the series it predates.
        records = [r for r in scan if _record_ts(r) != boundary]
        hwm = max([r["equity_eur"] for r in records if r["equity_eur"] is not None] + [equity])
        drawdown_bps = (hwm - equity) * 10_000 / nav
        day_loss_bps = (_day_base(records, boundary, equity) - equity) * 10_000 / nav
        day = boundary.replace(hour=0, minute=0, second=0, microsecond=0)
        held = records if minted else scan
        hold = day_loss_bps >= _DAY_LOSS_HOLD_BPS or _day_loss_held(r for r in held if _record_ts(r) >= day)
        if start is None:
            # Once the mark's figures stand, so a scan that raises starts no series and the retry mints again.
            self._mint_series_start(boundary)
            draft.minted_series = True
        self._day_loss_hold = hold
        _set_equity(equity)
        _set_drawdown(drawdown_bps)
        if drawdown_bps >= _DRAWDOWN_KILL_BPS:
            figures = (
                f"equity {equity:.2f} EUR is {hwm - equity:.2f} EUR under the series' high-water mark of {hwm:.2f} EUR, "
                f"{drawdown_bps:.0f} bps of the {nav:.0f} EUR NAV"
            )
            # A kill file already latched keeps its first reason, as the tracking trip's does.
            if (exec_dir(self._state_dir) / KILL_FILE).exists():
                logger.warning("%s -- the kill switch is already latched and keeps its first reason", figures)
            else:
                self._trip_kill(figures)
        return {
            "equity_eur": equity,
            "hwm_eur": hwm,
            "drawdown_bps": drawdown_bps,
            "day_loss_bps": day_loss_bps,
            "day_loss_hold": self._day_loss_hold,
        }

    def _series_start(self) -> datetime | None:
        """The equity series' start (`EQUITY_SERIES_FILE`), or None while there is no record. A record that does not read
        as an aware instant raises: a series is never re-dated over a record this process cannot read."""
        path = exec_dir(self._state_dir) / EQUITY_SERIES_FILE
        try:
            text = path.read_text()
        except FileNotFoundError:
            return None
        try:
            start = datetime.fromisoformat(text.strip())
        except ValueError as exc:
            raise EngineJournalError(f"the equity series' start record {path} is not an ISO 8601 instant") from exc
        if start.utcoffset() is None:
            raise EngineJournalError(f"the equity series' start record {path} names no UTC offset")
        return start

    def _mint_series_start(self, cycle_ts: datetime) -> None:
        """Write the equity series' start, `cycle_ts`, through a temporary sibling renamed over it, so a reader never
        meets a partial record. The caller writes only an absent one."""
        path = exec_dir(self._state_dir) / EQUITY_SERIES_FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = path.with_suffix(".tmp")
        tmp_path.write_text(f"{cycle_ts.isoformat()}\n")
        os.replace(tmp_path, path)
        logger.info("the equity series starts at %s", cycle_ts.isoformat())

    def _derive_day_loss_hold(self, at: datetime) -> None:
        """`_day_loss_held` over `at`'s UTC date from the series' start, through `at`; a read that fails holds it."""
        try:
            start = self._series_start()
            day = at.replace(hour=0, minute=0, second=0, microsecond=0)
            records = [] if start is None else accum_records_since(self._journal_dir, max(start, day), at)
            self._day_loss_hold = _day_loss_held(records)
        except Exception:
            logger.warning(
                "the date's draft records could not be read -- the daily loss hold refuses opens until they can be",
                exc_info=True,
            )
            self._day_loss_hold = True

    def _draft_cycle_plan(self, now: datetime) -> None:
        """Draft the armed boundary's plan, `target - held` over the ten EUR legs, and hand it to the pickup's walls
        (`_accept_plan`) -- on the tick after the startup pass, with no plan running and nothing of this process in
        flight, the venue book read's nonce terms. Past the submission window it drafts nothing.

        `held` is the venue's own book, never the Cache's. Its equity is marked (`_mark_equity`) ahead of the earn
        refusal and the table, so a book the draft refuses is still marked and a drawdown trip leaves the plan the table
        drafts to the kill switch's backstop.

        The buys are trimmed to the sleeve's free cash, never more than the account's free EUR, then the plan to the cap
        the walls judge it by, so the walls never refuse it whole for its size; a plan they leave waiting is drafted
        again on a later tick."""
        draft = self._pending_draft
        if now > draft.window_close:
            logger.warning(
                "the boundary %s drafted nothing before its submission window closed at %s",
                draft.boundary.isoformat(),
                draft.window_close.isoformat(),
            )
            self._finish_draft(now, "window-closed")
            return
        if not self._nothing_in_flight():
            return
        record = draft.record
        figures: dict = {"nav": record.nav}
        try:
            try:
                self._publish_reconciliation_positions()
                book = (self._venue_holdings or read_venue_book)()
                statuses = (self._instrument_statuses or read_instrument_statuses)()
                state = venue_state_from_cache(self._cache, clock=self._now, listed=book.ordermin)
            except Exception as exc:
                self._spend_draft_try(
                    now, f"the venue's book could not be read -- {type(exc).__name__}: {exc}", "book-unread", figures, exc
                )
                return
            self._venue_book = book
            self._settle_from_book(book, "the boundary read")
            figures = {
                **figures,
                "eur_total": book.eur_total,
                "eur_free": book.eur_free,
                **self._mark_equity(book, record, now, draft=draft),
            }
            if figures["equity_eur"] is not None:
                draft.marked = figures
            refusal = book.earn_refusal()
            if refusal is not None:
                self._spend_draft_try(now, refusal, "book-unread", figures)
                return
            decisions = self._draft_table(draft, book, statuses, state, now)
            if decisions is None:
                self._finish_draft(now, "refused", figures)
                return
            free = min(book.eur_free, record.nav - _book_coin_eur(book, record.closes))
            decisions = trim_buys_to_cash(decisions, free, cash_reserve_eur=_LOOP_CASH_RESERVE_EUR)
            decisions = trim_to_plan_cap(decisions, self._config.exec_max_plan_notional_eur)
            plans = assemble_plans(decisions, max_intents=None, plan_cap_eur=None)
            if not plans:
                self._finish_draft(now, "ok", figures, decisions, None)
                return
            plan = parse_plan(json.dumps(plan_document(f"r3-{draft.boundary:%Y%m%d}-{draft.boundary:%H}", now, plans[0])))
            self._plan_window_close = draft.window_close
            outcome = self._accept_plan(plan, cycle_ts=draft.boundary, now=now)
        except Exception as exc:
            self._spend_draft_try(now, f"the plan could not be drafted -- {type(exc).__name__}: {exc}", "refused", figures, exc)
            return
        if outcome == "waiting":
            return
        if outcome == "accepted":
            self._finish_draft(now, "ok", figures, decisions, plan.plan_id)
            return
        reason = self._refused_plan_reason(draft.boundary, plan.plan_id, now)
        carried = reason if reason is not None else "the plan was refused and not run"
        decisions = [
            replace(d, outcome="carried", qty=None, notional_eur=None, reason=carried) if d.outcome == "placed" else d
            for d in decisions
        ]
        self._finish_draft(now, "refused", figures, decisions, plan.plan_id if reason is not None else None)

    def _draft_table(self, draft: _PendingDraft, book: VenueBook, statuses: dict, state, now: datetime) -> list | None:
        """The ten EUR legs' decisions, in symbol order, or None -- at WARNING -- when the record or the venue truth
        lacks one of them: a half-drafted book is the drift the loop exists to close."""
        from cli.engine.flatten import certain_balance

        record = draft.record
        symbols = sorted(_SPOT_SYMBOL_BY_BASE.values())
        for symbol in symbols:
            base = symbol.split("/")[0]
            missing = (
                "the cycle record's NAV"
                if record.nav is None
                else f"the cycle record's targets for {symbol}"
                if symbol not in record.final_targets
                else f"the cycle record's closes for {base}"
                if record.closes is None or base not in record.closes
                else f"the venue truth for {symbol}"
                if symbol not in state.instruments
                else None
            )
            if missing is not None:
                logger.warning("the boundary %s drafts nothing: %s is absent", draft.boundary.isoformat(), missing)
                return None
        resting = {row["intent"]["symbol"] for _, row in open_submitted_rows(self._journal_dir, now)}
        decisions = []
        for symbol in symbols:
            base = symbol.split("/")[0]
            pair = state.instruments[symbol]
            leg = decide_leg(
                symbol,
                weight=record.final_targets[symbol],
                price=record.closes[base],
                constraints=Constraints(ordermin=pair.ordermin, lot_step=pair.lot_step),
                kraken_held=book.held[symbol],
                engine_held=self._cache_net(symbol),
                venue_b=0.0,
                eur_per_weight=record.nav,
            )
            if leg.outcome == "placed" and symbol in resting:
                leg = replace(
                    leg,
                    outcome="carried",
                    qty=None,
                    notional_eur=None,
                    reason="an order of this symbol may still rest at the venue",
                )
            status = statuses.get(symbol, "absent")
            if leg.outcome == "placed" and status != "TRADING":
                logger.warning("the venue lists %s %s, not TRADING -- the leg carries to the next boundary", symbol, status)
                leg = replace(
                    leg,
                    outcome="carried",
                    side=None,
                    qty=None,
                    notional_eur=None,
                    reason=f"the venue lists the instrument {status}, not TRADING",
                )
            if leg.outcome == "placed" and leg.side == "sell":
                # The spot balance, never `held` (spot plus margin): Kraken's funds check for a spot sell reads spot.
                balance = book.balances[base]
                bound = certain_balance(balance, pair.lot_step)
                if leg.qty > bound:
                    cut = f"one unit under the venue's {balance:.8f}, which the adapter rounds to 8 decimals"
                    if bound >= pair.ordermin:
                        leg = replace(leg, qty=bound, reason="; ".join(filter(None, (leg.reason, cut))))
                    else:
                        leg = replace(leg, outcome="carried", qty=None, reason=f"{cut}, is under ordermin {pair.ordermin:.10g}")
            decisions.append(leg)
        return decisions

    def _spend_draft_try(self, now: datetime, why: str, status: str, figures: dict, exc: BaseException | None = None) -> None:
        """One of the draft's tries spent at WARNING, and past the last the boundary's record written `status`."""
        draft = self._pending_draft
        draft.tries -= 1
        if draft.tries:
            logger.warning(
                "the boundary %s's plan is not drafted on this tick -- %s; asking again next tick",
                draft.boundary.isoformat(),
                why,
                exc_info=exc,
            )
            return
        logger.warning(
            "the boundary %s drafts nothing -- %s, on %d ticks", draft.boundary.isoformat(), why, _REREAD_ATTEMPTS, exc_info=exc
        )
        self._finish_draft(now, status, figures)

    def _refused_plan_reason(self, boundary: datetime, plan_id: str, now: datetime) -> str | None:
        """The reasons of the entry `_accept_plan` journaled on this tick for the plan it refused, or None when it
        journaled none -- the journal write failed -- or the exec record cannot be read back."""
        try:
            doc = read_exec_record(exec_record_path(self._journal_dir, boundary))
            entry = next(
                (e for e in reversed(doc.get("plans", [])) if e["plan_id"] == plan_id and e["received_at"] == now.isoformat()),
                None,
            )
        except Exception:
            logger.exception("the refused plan %s's entry could not be read back -- its legs carry without its reasons", plan_id)
            return None
        return None if entry is None else "; ".join(entry["reasons"])

    def _finish_draft(
        self, now: datetime, status: str, figures: dict | None = None, decisions=(), plan_id: str | None = None
    ) -> None:
        """A terminal of the boundary's draft: the gap gauge at each leg's `delta_eur` and the legs an intent of its plan
        re-reads at its terminal, the boundary's draft record, the boundary's exec record re-journaled at the level the
        boundary ends at -- the merge keeps its plan entries -- and the draft cleared. Each part is wrapped: telemetry
        and records never drop a plan the walls accepted."""
        draft, self._pending_draft = self._pending_draft, None
        if (figures is None or figures.get("equity_eur") is None) and draft.marked is not None:
            # A terminal tick that marked nothing writes the draft's own last mark, never the replaced record's.
            figures = draft.marked
        try:
            if decisions:
                self._cycle_legs = {d.symbol: (d.delta_eur, d.price) for d in decisions}
                for d in decisions:
                    _set_gap(d.symbol, d.delta_eur)
        except Exception:
            logger.exception("executor gap publish raised -- continuing")
        self._write_draft_record(
            draft.boundary, now, status, figures if figures is not None else {"nav": draft.record.nav}, decisions, plan_id
        )
        try:
            verdict = self._evaluate(now, heartbeat=False)
            write_exec_record(self._journal_dir, draft.boundary, verdict, evaluated_at=now)
        except Exception:
            logger.exception(
                "the boundary %s's exec record could not be journaled again after its draft", draft.boundary.isoformat()
            )

    def _write_draft_record(
        self, boundary: datetime, now: datetime, status: str, figures: dict, decisions, plan_id: str | None
    ) -> None:
        """The boundary's `accum-<HH>.json`; a draft that marked nothing keeps the replaced record's mark, its hold with it."""
        _set_boundary_not_drafted(status != "ok")
        try:
            path = accum_record_path(self._journal_dir, boundary)
            if figures.get("equity_eur") is None and path.exists():
                replaced = read_accum_record(path)
                if replaced["equity_eur"] is not None:
                    figures = figures | {key: replaced[key] for key in _MARK_FIGURES}
                    logger.info(
                        "the boundary %s's draft marked no equity -- its record keeps the mark an earlier process wrote at %s",
                        boundary.isoformat(),
                        replaced["drafted_at"],
                    )
            write_accum_record(
                self._journal_dir,
                boundary,
                {
                    "schema_version": ACCUM_SCHEMA_VERSION,
                    "cycle_ts": boundary.isoformat(),
                    "drafted_at": now.isoformat(),
                    "status": status,
                    "nav": figures.get("nav"),
                    "eur_total": figures.get("eur_total"),
                    "eur_free": figures.get("eur_free"),
                    "equity_eur": figures.get("equity_eur"),
                    "hwm_eur": figures.get("hwm_eur"),
                    "drawdown_bps": figures.get("drawdown_bps"),
                    "day_loss_bps": figures.get("day_loss_bps"),
                    "day_loss_hold": bool(figures.get("day_loss_hold", self._day_loss_hold)),
                    "plan_id": plan_id,
                    "legs": [_accum_leg(d) for d in decisions],
                },
            )
        except Exception:
            logger.exception("the boundary %s's draft record (%s) could not be written", boundary.isoformat(), status)

    def _set_cycle_gap(self, index: int, filled_qty: float) -> None:
        """At an intent's terminal, an intent of the cycle plan re-sets its leg on the gap gauge to the draft's delta less
        what it filled at the record's close, signed by side, so an intent that filled nothing reads its whole delta and
        a filled one about 0. Telemetry: wrapped."""
        if self._plan_window_close is None:
            return
        try:
            intent = self._plan.intents[index]
            leg = self._cycle_legs.get(intent.symbol)
            if leg is None:
                return
            delta_eur, close = leg
            filled_eur = filled_qty * close
            _set_gap(intent.symbol, delta_eur - filled_eur if intent.side == "buy" else delta_eur + filled_eur)
        except Exception:
            logger.exception("executor gap publish raised -- continuing")

    def _tracking_series_start(self) -> datetime:
        """The instant `TRACKING_SERIES_START_FILE` names, or EngineError naming the file."""
        path = exec_dir(self._state_dir) / TRACKING_SERIES_START_FILE
        try:
            text = path.read_text()
        except FileNotFoundError:
            raise EngineError(f"no series start is recorded: {path} is absent") from None
        except (OSError, UnicodeDecodeError) as exc:
            raise EngineError(f"the series start {path} could not be read: {type(exc).__name__}") from exc
        try:
            start = datetime.strptime(text.strip(), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        except ValueError:
            start = None
        if _TRACKING_SERIES_START_LINE.fullmatch(text) is None or start is None or start.hour % _H4 or start.minute or start.second:
            raise EngineError(f"the series start {path} is not one YYYY-MM-DDTHH:MM:SSZ line naming a 4-hourly boundary")
        return start

    def _refuse_tracking(self, reason: str) -> None:
        """No verdict this boundary. Published as its own state so an operator can tell a week that
        was measured and passed from one nothing could score."""
        logger.warning("the most recently closed week is not scored: %s", reason)
        _set_tracking_state(_TRACKING_UNSCORED)

    def _evaluate_tracking(self, boundary: datetime) -> None:
        """Score the most recently CLOSED ISO week and latch the kill switch when its realized mean
        drift exceeds the configured band.

        Carries no durable state whatsoever: the week is re-derived at every boundary, and idempotence comes from the kill
        file plus `_kill_tripped`.

        Eligibility is each boundary's JOURNALED level and its draft record (`_undrafted`), never live
        config: `restart_hold` is written unconditionally at every engine start and cleared only by
        hand, so a week spent under it reads as fully armed while the engine never traded -- `held`
        frozen, targets moving, and the kill file latched on a perfectly healthy engine. The journaled
        level is the one field that reduces arm file, kill file, restart hold, config and venue status
        together.

        Every other exit is a refusal, never a guess: refusing costs a week of coverage; guessing halts
        live trading.
        """
        band = self._config.tracking_band_bps
        if band is None:
            _set_tracking_state(_TRACKING_DISARMED)  # ships disarmed: with no band nothing can be exceeded
            return
        if not self._config.exec_armed:
            self._refuse_tracking("order submission is not armed in this engine's config")
            return
        if self._kill_tripped or (exec_dir(self._state_dir) / KILL_FILE).exists():
            # The latch is the idempotence. Re-deriving here would rewrite the FIRST reason -- the
            # one that explains why the engine stopped -- with a restatement of it hours later.
            self._refuse_tracking("the kill switch is already latched")
            return
        try:
            self._score_closed_week(_aware_utc(boundary), band)
        except EngineError as exc:
            # Every refusal this scoring can raise is a reason not to decide -- not a reason to take the engine's telemetry
            # down with a traceback every four hours.
            self._refuse_tracking(str(exc))

    def _undrafted(self, boundary: datetime) -> bool:
        """Whether the boundary's draft record says it drafted nothing. No record holds nothing back: a boundary before
        the draft existed, or one whose process ended before writing it. A record that will not validate raises."""
        path = accum_record_path(self._journal_dir, boundary)
        if not path.exists():
            return False
        doc = read_accum_record(path)
        validate_accum_record(doc)
        return doc["status"] != "ok"

    def _score_closed_week(self, boundary: datetime, band: float) -> None:
        week_end = (boundary - timedelta(days=boundary.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
        week_start = week_end - timedelta(days=7)
        last = week_end - timedelta(hours=_H4)
        label = f"{week_start.isocalendar().year}-W{week_start.isocalendar().week:02d}"
        expected = [week_start + timedelta(hours=_H4 * i) for i in range(_WEEK_BOUNDARIES)]

        exec_docs = exec_records_through(self._journal_dir, last)
        cycles = _cycle_records_through(self._journal_dir, last)
        week = [b for b in expected if b in exec_docs and b in cycles]
        if len(week) < _WEEK_BOUNDARIES:
            self._refuse_tracking(
                f"{label} has {len(week)} of the {_WEEK_BOUNDARIES} boundaries a complete week holds -- "
                "a week the engine did not live through is not comparable to one it did"
            )
            return
        held_back = [b for b in week if exec_docs[b]["level"] != GateLevel.FULL or self._undrafted(b)]
        if held_back:
            self._refuse_tracking(
                f"{label} spent {len(held_back)} of its {_WEEK_BOUNDARIES} boundaries below the full "
                f"level or undrafted (first at {held_back[0].isoformat()}) -- the engine was not free to trade it"
            )
            return
        # Each cycle is scored against Kraken's book at the NEXT boundary, which its plan has ended before
        # (`_SUBMISSION_WINDOW`), as that boundary's draft record journals it: the week's closing boundary drafts after
        # this scoring, so a week is first scored at the boundary after it.
        after = [*expected[1:], week_end]
        books = venue_books(self._journal_dir, after)
        unbooked = [b for b in after if b not in books]
        if unbooked:
            self._refuse_tracking(
                f"{label} is scored against Kraken's book at the next boundary, and the draft record at "
                f"{unbooked[0].isoformat()} journals none -- not drafted yet, absent, or its draft wrote no legs"
            )
            return

        # `>=`, never `>`, in both refusals: a start or first fill ON the Monday boundary leaves its week, the one D10 excludes, scored.
        start = self._tracking_series_start()
        if start >= week_start:
            where = f"inside {label}" if start < week_end else f"after {label} ended"
            self._refuse_tracking(
                f"the tracking series started at {start.isoformat()}, {where} -- a week holding or before the series' start is not scored"
            )
            return
        fills, _notes = extract_fills([exec_docs[b] for b in sorted(exec_docs)])
        first_fill = min((f.boundary for f in fills if f.base is not None and f.boundary >= start), default=None)
        if first_fill is None:
            self._refuse_tracking(
                f"no model-leg fill has been journaled since the series started at {start.isoformat()} -- the realized "
                "series has not started"
            )
            return
        if first_fill >= week_start:
            self._refuse_tracking(
                f"the realized series made its first fill at {first_fill.isoformat()}, "
                f"at or after {label} began -- the week the series' first fill falls in is measurable on only the "
                "part that follows it"
            )
            return

        # NAV sets both halves of the comparison (a target is `weight * nav / close`, and the
        # drift is divided by `nav`), so a `shadow_nav_eur` converge used to re-score weeks that
        # closed under the OLD value against the new one. Each record now journals the NAV it was
        # priced against and is scored under THAT; the scalar below is the fallback for records
        # written before the field existed, which age out with the journal's retention.
        stages = [_stage(cycles[b]) for b in expected]
        rows = realized_drift(stages, self._config.shadow_nav_eur, books=books)["cycles"]
        values = [row["drift_bps"] for row in rows]
        mean = sum(values) / len(values)
        logger.info("%s tracked %.1f bps of NAV across %d cycles, against a %.1f bps band", label, mean, len(values), band)
        if mean > band:
            _set_tracking_state(_TRACKING_BREACHED)
            self._trip_kill(
                f"{label} tracked {mean:.1f} bps of NAV across its {len(values)} cycles, outside the "
                f"{band:.1f} bps band this engine is allowed to drift from its targets"
            )
            return
        _set_tracking_state(_TRACKING_WITHIN_BAND)

    # --- the kill switch -----------------------------------------------------------------------

    def _trip_kill(self, reason: str) -> None:
        """Latch the execution kill switch: create the kill file, pull everything the Cache reports
        still working at the venue, and stop the plan. "Everything the Cache reports" is narrower
        than "everything working" by any order the Cache does not hold; `_cancel_resting` says which.

        The file's semantics are `00088`'s, untouched -- presence is the whole protocol, the contents
        are for the human who finds it, and NO code path anywhere clears it. That is what makes this
        the LAST thing this process decides about trading: from here every gate evaluation reads
        `none`, so every further intent refuses, across restarts, until a person says otherwise.

        Idempotent through a process-local flag, which is not a clear: a second divergence must not
        overwrite the first one's reason -- the first is the one that explains the state -- nor
        re-halt a plan that is already gone.
        """
        if self._kill_tripped:
            return
        self._kill_tripped = True
        logger.critical("execution kill switch tripped -- %s; cancelling resting orders and stopping the plan", reason)
        self._write_kill_file(reason)
        active = self._active
        self._cancel_resting(active)
        if active is not None:
            self._unsubscribe_feed(active.instrument_id)
            # The intent was mid-flight, so nothing else will ever journal it: without this its line
            # in the operator's summary stays `pending` forever, next to a plan that plainly stopped.
            self._journal_intent(active.index, "revoked", (f"kill switch tripped -- {reason}",), active.filled)
        if self._plan is not None:
            self._halt_plan(
                active.index if active is not None else self._index - 1,
                f"not run -- the kill switch tripped: {reason}",
            )
        self._active = None
        self._plan = None
        self._index = 0
        # Publish now rather than waiting for the tick: with no plan running, the idle path reads
        # the gate once a period (`_refresh_gate`), so the trip gauge would otherwise sit at its
        # pre-trip value for up to `_GATE_REFRESH`. This evaluation stamps the heartbeat too, its
        # `heartbeat` left at the default True.
        self._evaluate(self._now())

    def _write_kill_file(self, reason: str) -> None:
        """Presence is load-bearing, the text is not -- so the text is written for whoever finds it
        mid-incident: what diverged, on which order or intent, and when."""
        path = exec_dir(self._state_dir) / KILL_FILE
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"{self._now().isoformat()} {reason}\n")
        except OSError:
            logger.critical(
                "the kill file %s could not be written -- this process refuses every further plan and order from "
                "here, but NOTHING ON DISK will stop the next one: stop the engine by hand",
                path,
                exc_info=True,
            )

    def _cancel_resting(self, active: _ActiveIntent | None) -> None:
        """A trip must leave NOTHING working at the venue: the in-flight order AND everything else
        the Cache reports open, which after a restart includes orders the startup pass deliberately
        left resting. That pass makes the same call when it starts up onto a latched kill -- a
        tripped switch has no order it is willing to leave working, however well justified. A copy in
        `_stale_copies` is sent nothing, which leaves nothing working only while every id in the set is
        one Kraken has reported closed or does not list.

        An order ALREADY RESTING at the venue when this process started -- a previous process's, or
        one placed by hand before the start -- reaches the Cache only through startup reconciliation:
        the executions subscription carries `snap_orders:false`, so no WS event heals it afterwards.
        On the pinned wheel that reconciliation reads open orders unscoped and resolves both of
        Kraken's pair spellings through the listing's altname index, and an open order whose pair it
        cannot resolve fails the read and stops the node from starting. So the list below holds the
        orders resting at the start, named by their Kraken txid rather than this engine's id, and
        the cancel goes out by that name. `filter_unclaimed_external_orders=False` in
        `cli/engine/node.py` is what keeps such an order in the Cache at all.

        Not every resting order reaches the list, though: an order row the adapter cannot parse, or
        whose report the library cannot build an order from, is dropped with a log line of the
        library's own, and the node starts without it. The cancel is issued PER ORDER off the list,
        where flatten's is account-wide, so such an order is never requested. No retry of the trip
        reaches one, and neither does a wider Cache query, which reads the same populated set: only a
        venue-side open-order read at trip time would. The startup pass logs one CRITICAL only when a
        ledger row recorded its txid, and an order no row names is seen by nothing in this process.

        Best-effort throughout, and never able to stop the trip: a cancel is a request rather than an
        outcome, the rows keep their open states, and a fill racing a cancel still lands through the
        attachment map.
        """
        requested: set[str] = set()
        if active is not None and active.order is not None:
            active.cancel_requested = True
            active.falling_back = False
            requested.add(str(active.client_order_id))
            self._cancel(active)
        try:
            resting = list(self._cache.orders_open(venue=_VENUE))
        except Exception:
            logger.critical("open orders could not be read while tripping -- others may still rest at the venue", exc_info=True)
            return
        for order in resting:
            client_order_id = str(getattr(order, "client_order_id", ""))
            if client_order_id in requested or client_order_id in self._stale_copies:
                continue  # a copy Kraken has reported closed or does not list cannot rest, and its cancel is refused
            try:
                self._client.cancel_order(order.client_order_id)
            except Exception:
                logger.critical(
                    "cancel of %s raised while tripping -- it may still rest at the venue", client_order_id, exc_info=True
                )

    def _trip_on_fill(self, event) -> bool:
        """The three fill-time divergences, checked in this order and BEFORE the fill is dispatched
        anywhere. Returns True when one fired, and the caller then drops the event: the plan is gone
        and nothing further may be decided from a fill that should not exist.

        The unknown-order trip only ever sees fills the engine's own ledger vouches for, and that is
        what makes it safe to have at all: a sanctioned account-external fill -- the owner settling a
        position by hand in the venue's UI, mid-probe -- must never reach this check, and stay what
        it is, venue truth for reconciliation to read. Latching the kill switch on the probe's own
        final act is the failure this scoping exists to prevent. Two paths reach here and each keeps
        that scoping its own way: `on_order_event` carries only the strategy's own order topic, whose
        events are by construction this engine's own orders -- this process's submissions, and the
        ones the cache restored under its id, attached at construction (`_read_restored`); `_on_external_event` carries the
        `events.order.EXTERNAL` topic, which is account-wide, and it is that method's unmatched
        early-return -- no `_attached` row, so counted, logged, and dropped -- that keeps the hand
        settle away from here. Delete that early-return and this trip becomes account-wide.

        Per-order before per-intent, because when both are true the per-order one is the more
        specific fact: it names the one order that did it, where the cross-order sum would send an
        operator to the ladder's remainder arithmetic instead.
        """
        client_order_id = str(getattr(event, "client_order_id", ""))
        attached = self._attached_for(event)
        if attached is None:
            # Says "no open record", not "never submitted": a terminal row, or one older than the
            # ledger scan window, is not in the attachment map either, and firing is still right
            # there -- a fill on an order this process already accounted for is its own divergence.
            self._trip_kill(f"a fill arrived for order {client_order_id}, for which this engine holds no open order record")
            return True
        boundary, row = attached
        qty = self._fill_credit(event, row, float(event.last_qty))
        ordered = _ordered_qty(row)
        if row["filled_qty"] + qty > ordered + _OVERFILL_TOLERANCE:
            self._record_trip_fill(boundary, row, event, qty)
            self._trip_kill(
                f"order {_row_label(row, _row_venue_order_id(row))} has now filled {row['filled_qty']:.10g} "
                f"of the {ordered:.10g} it was submitted for"
            )
            return True
        active = self._active
        if active is not None and self._claims(row, active) and active.filled + qty > active.target_qty + _OVERFILL_TOLERANCE:
            self._record_trip_fill(boundary, row, event, qty)
            self._trip_kill(
                f"intent {active.index} has now filled {active.filled:.10g} across its orders, "
                f"more than the {active.target_qty:.10g} it asked for"
            )
            return True
        return False

    def _record_trip_fill(self, boundary: datetime, row: dict, event, qty: float) -> None:
        """The fill that is about to trip the switch still gets its forensic row. It HAPPENED at the
        venue, and the no-fill-without-a-record invariant has no divergence exemption -- the operator
        reading the kill reason needs the fill itself sitting next to it. Wrapped, because a ledger
        failure may never cost the trip; the in-process quantities are credited either way, since
        they track what filled rather than what could be written down.
        """
        client_order_id = row["client_order_id"]
        try:
            update_submitted_row(
                self._journal_dir, boundary, client_order_id, event=self._fill_payload(event, qty), add_filled_qty=qty
            )
        except Exception:
            logger.critical("the fill that tripped the kill switch could not be journaled for %s", client_order_id, exc_info=True)
        row["filled_qty"] = row["filled_qty"] + qty
        active = self._active
        if active is not None and self._claims(row, active):
            active.filled += qty
        self._publish_fill(event)

    def _claims(self, row: dict, active: _ActiveIntent) -> bool:
        """Whether `row`'s order belongs to the intent running right now -- same plan, same index.
        That, and never the order id, is what makes another order's fill part of THIS intent's
        cumulative quantity."""
        return self._plan is not None and row.get("plan_id") == self._plan.plan_id and row.get("intent_index") == active.index

    def _net_foreign_fill(self, active: _ActiveIntent, row: dict, event, qty: float) -> None:
        """Net a fill of a row the running intent does not claim into its `foreign_filled`, signed by
        the row's own side, when the fill is on the intent's instrument and the row's Cache order
        carries this strategy's id -- the two things that put it in the strategy-scoped position
        `_reconcile_terminal` reads. An `EXTERNAL` copy the startup pass adopted books its fill under
        `EXTERNAL`, outside that position, so it nets nothing. A Cache order that cannot be found or
        read is no evidence of the strategy's id: it nets nothing and logs WARNING naming the order, the
        read's error under it where it raised, and a position the fill did move then trips the
        reconciliation, on the side of stopping."""
        if str(getattr(event, "instrument_id", "")) != str(active.instrument_id):
            return
        try:
            order, unread = self._cache_lookup(row, self._read_id(row)), None
        except Exception as exc:
            order, unread = None, exc
        if order is None:
            logger.warning(
                "a fill of order %s on %s landed while intent %d runs, and the Cache answers no order for it -- "
                "it is not netted into that intent's expected position, and the reconciliation at its end may trip",
                row["client_order_id"],
                active.intent.symbol,
                active.index,
                exc_info=unread,
            )
        elif str(order.strategy_id) == str(self._strategy_id):
            active.foreign_filled += qty if row["intent"]["side"] == "buy" else -qty

    def _mirror_row_fill(self, client_order_id: str, qty: float) -> None:
        """`update_submitted_row` mutates the STORED document, never the row dict this process holds
        in `_attached`. Without this mirror the per-order overfill trip would compare every fill
        after the first against a `filled_qty` frozen at write-ahead time, and an order could double
        its quantity unnoticed."""
        attached = self._attached.get(client_order_id)
        if attached is not None:
            attached[1]["filled_qty"] = attached[1]["filled_qty"] + qty

    def _reconcile_terminal(self, active: _ActiveIntent) -> None:
        """The post-terminal reconciliation: what this intent's fills, and the late fills it nets, say this
        engine's OWN position should now be, against what the Cache says it is.

        Scoped to this engine's strategy on BOTH ends, never to the instrument: an instrument-scoped
        read carries holdings this engine never ordered, and an operator's hand settle must reach no
        trip, no row and no cancel (spec 00098 D1). `position_before` stays instrument-scoped
        because SIZING trades the real book; only this comparison is narrowed.

        The tolerance is the instrument's own lot step -- the smallest quantity the venue can even
        express, so nothing tradeable hides under it. Anything larger is either a fill this engine
        never saw or one it saw and mis-accounted, and both are reasons to stop rather than to place
        the next order against a position it cannot describe.

        DELIBERATELY NOT reached from the five ambiguous exits (`_drop_remainder_after_ambiguity` names
        them): each of those means an order may still be live and may still legitimately fill, so
        `filled` is not an expectation to hold the Cache to, and checking there would fire on a delayed
        venue answer rather than on a divergence. The cost is real and accepted: a divergence born during an
        ambiguous intent is not caught here, and the next intent's `position_before` baselines it
        away. What covers it instead is that an ambiguous outcome already stops the whole plan and
        leaves an open row for the attended operator, which is the state that path exists to produce.
        A refused cancel Kraken's record settles (`_settle_refused_cancel`) is none of them: the
        venue answered, so it reaches this as any terminal does.
        """
        own_delta = active.filled if active.intent.side == "buy" else -active.filled
        expected = active.own_position_before + own_delta + active.foreign_filled
        try:
            actual = sum(
                float(p.signed_qty)
                for p in self._cache.positions_open(instrument_id=active.instrument_id, strategy_id=self._strategy_id)
            )
        except Exception:
            # The venue-truth read at intent start proved this same Cache readable minutes ago, so a
            # raise here is an anomaly rather than routine -- and an unverifiable position after a
            # fill is not something to trade on.
            logger.critical("the %s position could not be read after intent %d", active.intent.symbol, active.index, exc_info=True)
            self._trip_kill(
                f"the {active.intent.symbol} position could not be read after intent {active.index}, so nothing can "
                "confirm what this engine's orders did to it"
            )
            return
        if abs(actual - expected) > active.constraints.lot_step:
            netted = f", {active.foreign_filled:+.10g} of it another order's late fills" if active.foreign_filled else ""
            self._trip_kill(
                f"{active.intent.symbol} holds {actual:.10g} in this engine's own position after intent "
                f"{active.index}, not the {expected:.10g} its fills account for{netted}"
            )

    # --- order events --------------------------------------------------------------------------

    def on_order_event(self, event) -> None:
        try:
            self._on_order_event(event)
        except Exception:
            # Bookkeeping, not a submission: log it and leave the row as it stands rather than
            # dropping a plan whose order may be live.
            logger.exception("executor order-event handling raised -- continuing")

    def _resubmit_on_event(self, active: _ActiveIntent, resubmission) -> None:
        """The quote handler's rule for a raise inside a resubmission: `on_order_event`'s catch-all
        refuses nothing, and would leave the intent on the order the venue has just ended."""
        try:
            resubmission(active)
        except Exception:
            logger.exception("executor order-event resubmission raised -- refusing the intent")
            if self._active is not None:
                self._finish_active("refused", ("order-event handling failed",), self._active.filled)

    def _on_order_event(self, event) -> None:
        # D11's fill-time trips run FIRST, before any row update and before the in-flight/detached
        # split: an unknown order has no row to update, and an overfill must not be credited to a
        # ladder that would then size its next order against it.
        if type(event).__name__ == "OrderFilled" and self._trip_on_fill(event):
            return
        active = self._active
        client_order_id = str(getattr(event, "client_order_id", ""))
        if active is None or active.client_order_id is None or client_order_id != active.client_order_id:
            self._on_detached_event(event)
            return

        name = type(event).__name__
        payload = {"type": name, "at": self._now().isoformat()}
        reason = getattr(event, "reason", None)
        if reason is not None:
            payload["reason"] = str(reason)

        if name in _UNANSWERED and getattr(event, "reconciliation", False):
            # A flagged event -- the library's own timeout, or its transcription of a venue report -- is read as no
            # venue answer, the order possibly still resting (the ambiguous exit; where the venue had answered, an
            # intent stranded and a row the re-read pass settles), and is taken ABOVE the dispatch so no arm below --
            # `_fallback`, `_reprice`, `_finish_revoked`, the refused-cancel read of Kraken's record, an entry added to
            # `_KRAKEN_ERROR_MARKERS` -- can read it as a venue refusal or turn it into a resubmission.
            #
            # `OrderFilled` is excluded deliberately. A reconciled fill is the venue's OWN report
            # transcribed late -- its quantity and price are the venue's, and only the trade id is
            # minted, because the report carries none -- so it is a fill that HAPPENED, and its row,
            # its quantity credit and its published fill are all owed for money that moved: no fill
            # without a record. Dropping the credit would also make the next resubmission over-ask
            # by exactly that quantity, which is this same double exposure in the other direction.
            #
            # What covers a fill that did NOT happen is narrower than it looks, and naming the limit
            # is the point. Reconciliation tops an order up to the venue report's CUMULATIVE
            # quantity and infers nothing unless the report exceeds what the order already holds, so
            # a stale or replayed report cannot over-report; upstream's `check_overfill`, with
            # `allow_overfills` False, refuses an application past the order's own quantity; and the
            # fill-time trips above latch on anything past the quantity the row was submitted for.
            # `_reconcile_terminal` is NOT one of them: a minted fill reaches the order and the Cache
            # before it is dispatched, so it moves `active.filled` and the strategy-scoped position
            # that comparison holds it against by the same amount, and the check passes. A phantom
            # INSIDE the remaining quantity, born of a venue misreport, is past every guard this
            # process has.
            payload["reconciliation"] = True  # the ledger's own evidence of the mint, once the venue's report settles the row
            self._update_row(active, state="ambiguous", event=payload)
            self._arm_reread_after_mint()  # the plan's own order: F2's shape, where the cut's DISCONNECTED then holds it
            self._strand_ambiguous(active, f"{name} was reconciled, not received -- the venue never answered")
            return

        if name == "OrderAccepted":
            # Deliberately does NOT set `phase = "resting"`. The submission paths already did, and
            # the adapter acknowledges an IOC exactly like a GTC: forcing `resting` here would put
            # a fallback attempt back in the reprice regime, so its unfilled remainder returning as
            # an unrequested cancel would read as the crossing surface and submit a new post-only
            # GTC after the time-box had already expired.
            #
            # The venue order id is recorded here because nothing else can find this order after a
            # restart: the adapter's order reports carry no client order id, so reconciliation names
            # the order by its Kraken txid and this engine's own id no longer resolves it.
            if active.cancel_requested and getattr(event, "reconciliation", False):
                # The library's re-read of Kraken's open list while this intent's cancel is out, not a venue event: evidence on
                # the row, and nothing else.
                payload["reconciliation"] = True
                payload["venue_order_id"] = str(event.venue_order_id)
                self._update_row(active, event=payload)
                return
            active.venue_order_id = str(event.venue_order_id)
            payload["venue_order_id"] = active.venue_order_id
            self._update_row(active, state="accepted", event=payload)
            _inc_order("accepted")
            if active.intent.mode == "rest-cancel":
                # The drill's whole shape: rest, be acknowledged, come straight back off the book. With a cancel already
                # out -- a revoke's or the time box's -- this one is its second, and the mark stays as that one left it.
                if not active.cancel_requested:
                    active.drill_cancel = True
                active.cancel_requested = True
                self._enter(active, "cancelling")
                self._cancel(active)
            return

        if name == "OrderFilled":
            self._on_fill(active, event)
            return

        if name == "OrderRejected":
            self._on_rejected(active, str(reason), payload, due_post_only=bool(getattr(event, "due_post_only", False)))
            return

        if name == "OrderDenied":
            # A LOCAL refusal -- nothing reached the venue, so there is nothing ambiguous about it.
            self._update_row(active, state="rejected", event=payload)
            _inc_order("rejected")
            self._finish_active("rejected", (str(reason),) if reason is not None else (), active.filled)
            return

        if name in ("OrderCanceled", "OrderExpired"):
            self._on_cancel_ack(active, payload)
            return

        if name in ("OrderCancelRejected", "OrderCancelDenied"):
            # The venue positively says the cancel did NOT take (`OrderCancelRejected`), or the
            # client refused it before sending (`OrderCancelDenied`) and the venue never saw it.
            # A refusal Kraken's own record settles -- the order closed with exactly the fill this
            # process recorded -- ends the intent `filled` and the plan goes on
            # (`_settle_refused_cancel`). Otherwise the order may still rest while whatever asked for
            # the cancel (a kill file, the time-box) says it must not, and nothing further may be
            # submitted against a position this process can no longer describe: the row keeps its
            # OPEN state, and only the intent is journaled.
            denied = name == "OrderCancelDenied"
            if denied:
                logger.critical(
                    "cancel of %s was DENIED before it was sent (%s) -- the order may still rest; the plan stops here",
                    active.client_order_id,
                    reason,
                )
            self._update_row(active, event=payload)
            if not denied:
                answer = self._settle_refused_cancel(active, reason)
                if answer is None:
                    return
                logger.critical(
                    "cancel of %s was REJECTED by the venue (%s), and %s -- its intent ends ambiguous and the plan stops here",
                    active.client_order_id,
                    reason,
                    answer,
                )
            refusal = "cancel denied before it was sent" if denied else "cancel rejected"
            self._journal_intent(active.index, "ambiguous", (f"{refusal}: {reason}",), active.filled)
            _inc_order("ambiguous")
            self._drop_remainder_after_ambiguity(active)
            return

        self._update_row(active, event=payload)  # recorded as evidence, no state claim

    def _settle_refused_cancel(self, active: _ActiveIntent, reason) -> str | None:
        """Kraken's own record of the order whose cancel the venue just refused, read at the refusal and
        settled from: an order Kraken reports closed -- FILLED, whatever its reason -- with a fill above
        `_OVERFILL_TOLERANCE` and within it of the one this process recorded for it, has its row written
        `filled` with a `venue_closed` event, counts `filled`, ends its intent `filled` and returns None, the
        plan's next intent starting on the next tick under that tick's own window, gate and box. Every other
        answer returns what the refused-cancel arm's CRITICAL line names, the row and the intent left to it:
        any other status, a figure that disagrees or is nothing, an order the read does not return, a read that
        raises, a row write that fails, and a read not made -- no txid recorded, the engine disarmed, or an
        order of this process in flight that the library may still be asking about (`_waited_on`) or a Cache
        that cannot say, the terms `read_venue_orders` reads on.

        The read holds the node's main thread for its duration, up to `_VENUE_READ_TIMEOUT_SECONDS`. A figure
        that disagrees is left to a restart's startup pass, which repairs or trips on it: a repair here would
        put the row ahead of the Cache's position, which `_reconcile_terminal` holds the fill to."""
        txid = active.venue_order_id
        if txid is None:
            return "no Kraken order id reached this engine for it, so its record was not read"
        if not self._gate_armed:
            return "the engine reads disarmed, so Kraken's record of the order was not read"
        try:
            in_flight = [str(order.client_order_id) for order in self._waited_on()]
        except Exception:
            logger.warning("the Cache's in-flight orders could not be read at the refused cancel", exc_info=True)
            return "the Cache's in-flight orders could not be read, so Kraken's record of the order was not read"
        if in_flight:
            return f"order {', '.join(in_flight)} of this engine is in flight, so Kraken's record of the order was not read"
        started = self._now()
        try:
            reports = list((self._venue_orders or read_venue_orders)(self._plan_cycle_ts - _VENUE_READ_MARGIN))
        except Exception as exc:
            logger.warning("Kraken's orders could not be read at the refused cancel of %s", active.client_order_id, exc_info=True)
            return f"Kraken's orders could not be read ({type(exc).__name__})"
        seconds = (self._now() - started).total_seconds()
        report = next((r for r in reports if str(r.venue_order_id) == txid), None)
        if report is None:
            return f"Kraken's order read does not return order {txid}"
        venue_filled = float(report.filled_qty)
        if not (
            report.order_status == OrderStatus.FILLED
            and venue_filled > _OVERFILL_TOLERANCE
            and abs(venue_filled - active.order_filled) <= _OVERFILL_TOLERANCE
        ):
            return (
                f"Kraken reports order {txid} {report.order_status.name}, {venue_filled:.12g} of "
                f"{float(report.quantity):.12g} filled, against the {active.order_filled:.12g} this engine recorded"
            )
        why = None if report.cancel_reason is None else str(report.cancel_reason)
        event = {
            "event": "venue_closed",
            "at": self._now().isoformat(),
            "venue_order_id": txid,
            "venue_filled_qty": venue_filled,
            "venue_qty": float(report.quantity),
            "reason": why,
        }
        try:
            self._update_row(active, state="filled", event=event)
        except Exception:
            logger.critical("the row of %s could not be written filled from Kraken's record", active.client_order_id, exc_info=True)
            return f"Kraken reports order {txid} closed, but its row could not be written filled"
        _inc_order("filled")
        logger.warning(
            "cancel of %s was refused by the venue (%s), and Kraken reports order %s closed with %.12g of %.12g filled (%s) "
            "-- its row reads filled, intent %d ends filled and the plan goes on; the read took %.1f s",
            active.client_order_id,
            reason,
            txid,
            venue_filled,
            float(report.quantity),
            why or "no reason given",
            active.index,
            seconds,
        )
        self._finish_active("filled", (), active.filled)
        return None

    def _on_rejected(self, active: _ActiveIntent, reason: str, payload: dict, *, due_post_only: bool) -> None:
        """Three verdicts, and telling them apart is the whole safety of this branch.

        A post-only rejection is the venue saying the touch moved -- the order does not exist, so
        repricing it is safe. A Kraken error code is a positive verdict on the same terms, and one
        this process must not argue with. ANYTHING ELSE is not a verdict at all: the installed
        adapter maps any submit failure onto a rejection, so the order may be live at the venue --
        no resubmission, no fallback, and the plan halts until an open-orders re-read says what
        actually reached it.

        A rejection this engine minted for itself never arrives here: `_on_order_event` routes it
        straight to the ambiguous exit above the dispatch. So a marker added to
        `_KRAKEN_ERROR_MARKERS` is a statement about the VENUE's error text only, and cannot
        promote an in-flight timeout into a terminal verdict.
        """
        if due_post_only or _POST_ONLY_MARKER in reason:
            self._update_row(active, state="rejected", event=payload)
            _inc_order("rejected")
            self._resubmit_on_event(active, self._reprice)
            return
        if any(marker in reason for marker in _KRAKEN_ERROR_MARKERS):
            self._update_row(active, state="rejected", event=payload)
            _inc_order("rejected")
            self._finish_active("rejected", (reason,), active.filled)
            return
        self._update_row(active, state="ambiguous", event=payload)
        _inc_order("ambiguous")
        self._journal_intent(active.index, "ambiguous", (reason,), active.filled)
        self._drop_remainder_after_ambiguity(active)

    def _on_cancel_ack(self, active: _ActiveIntent, payload: dict) -> None:
        """A cancel WE asked for writes its row terminal here -- the mid-rest revoke, the time-box
        cancel and the rest-cancel drill alike -- before anything decides what the intent becomes.
        One that we did NOT ask for is the venue's own doing: the accept-then-venue-cancel crossing
        surface while resting, or an IOC's unfilled remainder coming back.
        """
        if active.cancel_requested:
            self._update_row(active, state="canceled", event=payload)
            _inc_order("canceled")
            if active.falling_back:
                self._resubmit_on_event(active, self._fallback)
                return
            if active.intent.mode == "rest-cancel" and active.drill_cancel:
                self._finish_active("rest_cancel_ok" if active.filled == 0.0 else "partial", (), active.filled)
                return
            if active.intent.mode == "rest-hold" and active.hold_expired:
                self._finish_active("rest_hold_expired" if active.filled == 0.0 else "partial", (), active.filled)
                return
            self._finish_revoked(active)
            return

        # Both unrequested cases write the SAME row state, so both count it -- written once above
        # the branch rather than in each arm, because the arms drifting apart is exactly how an
        # unfilled fallback ladder came to advance `submitted` with no terminal outcome behind it.
        self._update_row(active, state="venue_canceled", event=payload)
        _inc_order("venue_canceled")
        if active.phase == "ioc":
            self._resubmit_on_event(active, self._fallback)
            return
        if active.intent.mode == "rest-hold":
            # Spec 00108 D5. This arm runs for ANY venue-originated cancel or expiry while the
            # phase is not `ioc` -- it tests nothing about crossing -- and a resting rest-hold order
            # is a drill's SUBJECT. Re-placing it at the current touch under a new client-order-id
            # swaps the subject mid-induction, silently undoes an operator's own cancel at the
            # venue, and contaminates exactly the continuity drill G exists to measure.
            self._finish_active("rest_hold_venue_canceled" if active.filled == 0.0 else "partial", (), active.filled)
            return
        self._resubmit_on_event(active, self._reprice)

    def on_external_order_event(self, event) -> None:
        try:
            self._on_external_event(event)
        except Exception:
            # Bookkeeping on an adopted order, never a submission: log and continue (the
            # on_order_event idiom).
            logger.exception("executor external-order-event handling raised -- continuing")

    def _venue_terminal_state(self, event) -> str | None:
        """The row state a non-fill event writes: `ambiguous` for a terminal the engine minted or a
        cancel its library timed out, else read off the VENUE's own order, and none for a cancel the
        venue refused, which logs CRITICAL.

        An event the execution engine MINTED for itself writes `ambiguous`, and that is decided
        first, before the order is even read. Past its in-flight retry budget the engine stops
        waiting on an unanswered order and publishes, flagged `reconciliation`, that order's terminal
        itself under `RESOLVE_LOCALLY`, or under `RETAIN_UNRESOLVED` the refusal of its own timed-out
        cancel or modify; the Cache's order has already taken it, so its status reads CANCELED or
        EXPIRED or REJECTED exactly as a venue answer would, or the open status the refusal restored.
        It is not one. Nobody at the venue
        confirmed anything and the adopted order may still be resting, so a terminal state here
        would put a venue claim in the ledger on this engine's own authority -- and close a row that
        `_OPEN_ORDER_STATES` then never re-attaches, leaving a live order untracked for the life of
        the process. `ambiguous` claims nothing about the venue, is the active path's word for the
        same event, and keeps the row in the re-attach set: the event appends as evidence, with the
        flag recorded so the ledger can tell the mint from the venue's own ack once the row is
        settled, the entry stays in `_attached` for a fill that can still arrive, and the venue's own
        report settles the row -- the re-read pass's on the next tick with nothing in flight
        (`_arm_reread_after_mint`), or a startup's inside the re-attach window where the pass could
        not read; until then the pages have the operator read Kraken's open orders, which tell a
        cancel the venue executed unacknowledged from one that did not reach it, and the pass cancels
        one still resting by txid on the bare client, the hand cancel being the fallback its CRITICAL
        lines name. The line is a
        WARNING and pages nothing: on the pinned wheel the venue's answer to a cancel of an order
        reconciled as external is not one this engine applies, so the library's flagged event is
        the expected end of an adopt-pass cancel and not a fault. Keyed on the flag and the event's name (`_UNANSWERED`), as the
        own-order path is, and never on the mechanism that set the flag: a synthesis route nothing
        here enumerates is covered by construction, while the library's other events carry the flag
        too and a flagged acceptance writes nothing; the cost when the flag
        sits on a venue-derived terminal is one row the re-read pass settles on its next tick, the direction
        to be wrong in. `OrderFilled` never reaches this method -- the caller's fill branch returns
        above it -- so a reconciled fill keeps its row, its credit and its counter without anything
        here having to exempt it.

        The order already carries the event by the time this runs -- an order event is applied to the
        order and to the Cache before it is dispatched, which tests/test_engine_executor_events.py measures
        against a real engine -- so its status is the settled answer to what the event did, and
        `_ADOPTED_TERMINAL_STATES` is proven total over every closed status the library defines.

        It is also the more truthful answer wherever the order's status and the event's name
        disagree, and they do exactly when the state machine REFUSED the event and it was published
        anyway. `ownTrades` and `openOrders` are separate Kraken WS channels with no cross-stream
        ordering guarantee, so a stale `OrderExpired` can land after a cancel this engine asked for
        and got: the name claims the venue ended the order, the order says CANCELED, and the order
        is right.

        Three things write nothing here -- no terminal state, row untouched: a status outside the
        map (every OPEN one, PENDING_CANCEL among them, the status behind the `OrderPendingCancel`
        the adopt pass's and a trip's cancels put on this path), an order the Cache does not hold,
        and a Cache that cannot be read at all; a cancel the venue refused, its `OrderCancelRejected`
        unflagged, or the client denied writes nothing too, decided before
        the read and logged CRITICAL, since the order may still rest where the cancel is not re-sent
        and, where the pass cancelled it and its sweep ran, after the sweep has written its intent;
        absent from Kraken's open orders, the venue had already ended it. The read goes through the
        handle taken at construction and not through the client: `OrderPendingCancel` is dispatched
        while the client's own `cancel_order` still runs, and the client's `cache` getter raises
        `Already mutably borrowed` there -- the strategy's PyO3 cell is what that command holds; the
        Cache itself is free, and the handle reads PENDING_CANCEL. A read that raises all the same
        is caught rather than let escape, which would abandon the whole handler and cost the row its
        event payload -- the forensic record this path exists to keep -- to decide a state those
        events never carried anyway.
        """
        if type(event).__name__ in _UNANSWERED and getattr(event, "reconciliation", False):
            logger.warning(
                "%s for %s was reconciled, not received -- no venue answer reached this engine; its row reads ambiguous "
                "until the re-read pass settles it from the venue's own report",
                type(event).__name__,
                getattr(event, "client_order_id", "?"),
            )
            self._arm_reread_after_mint()
            return "ambiguous"
        if type(event).__name__ in ("OrderCancelRejected", "OrderCancelDenied"):
            # The venue positively says the cancel did not take (`OrderCancelRejected`), or the client refused it before
            # sending (`OrderCancelDenied`) and the venue never saw it. Either way the order may still rest where the cancel
            # is not re-sent and, where the pass cancelled it and its sweep ran, after the sweep has written its intent;
            # absent from Kraken's open orders, the venue had already ended it. The hand cancel is the operator's, the
            # own-order path's line.
            refusal = (
                f"DENIED before it was sent ({getattr(event, 'reason', None)})"
                if type(event).__name__ == "OrderCancelDenied"
                else "REJECTED by the venue"
            )
            logger.critical(
                "cancel of adopted order %s was %s -- the order may still rest, and the cancel is not re-sent: cancel it "
                "by hand on Kraken's open-orders page",
                getattr(event, "client_order_id", "?"),
                refusal,
            )
            return None
        try:
            order = self._cache.order(event.client_order_id)
        except Exception:
            logger.warning(
                "the venue order behind %s could not be read -- its row keeps the state it has",
                getattr(event, "client_order_id", "?"),
                exc_info=True,
            )
            return None
        return None if order is None else _ADOPTED_TERMINAL_STATES.get(order.status)

    def _on_external_event(self, event) -> None:
        """Events from `events.order.EXTERNAL` (spec 00098 D1): the delivery path for orders this process
        adopted at startup under the venue's txid, filtered by disposition BEFORE anything else runs. A
        restored own order keeps its own id and its events reach the own topic (spec 00120 D12); an
        EXTERNAL copy the store restored keeps this path and is handled here as a restored own order is
        (`_restored_row`).

        Matched (the ledger vouches for the order): delegate into the existing pipeline --
        `_trip_on_fill` FIRST, exactly as the own-topic path does, so a matched overfill trips the
        kill with the same arithmetic; a clean fill lands in `_on_detached_event`, which already
        appends the row by the order's own boundary, mirrors the quantity, and publishes counters.
        A fill completing the ledgered quantity additionally writes the row's state `filled` --
        nautilus publishes no terminal event after a resting order's final fill, so without that the
        row would read open forever -- and every other event asks `_venue_terminal_state`, which
        reads the VENUE's own order rather than the event's class name. `canceled` there makes no
        we-requested claim: the dominant real source on this path is a cancel THIS process sent --
        from the adopt pass, or from a trip -- whose ack now arrives matched, and `venue_canceled`
        would be false for exactly those.

        What NEITHER of those does is end tracking: no path here pops `_attached`, exactly as the own
        path does not. `ownTrades` and `openOrders` are separate Kraken WS channels with no
        cross-stream ordering guarantee, so a fill can arrive after the terminal ack or after the
        completing fill -- and an entry popped at either point would send it to the unmatched branch
        to be counted and never journaled, breaking no-fill-without-a-record on the one path built to
        restore it. Retained, that fill journals as a detached append when it fits inside the
        ledgered quantity and latches the overfill trip when it does not: the own path's semantics,
        on both paths.

        Unmatched (the operator's hand settle, any genuinely external act): counted, logged, and a fill
        arms the re-read pass only while the engine is armed (`_gate_armed`): the attended passes that sign
        on the engine's key run with it disarmed, where a holdings read beside their fills would race
        their nonce (`read_venue_orders`). NOTHING else -- it must never reach `_trip_on_fill`, a row
        write, or a cancel. That filter is what keeps the unknown-order trip scoped while this second
        stream exists at all.
        The set is wider than "no ledgered row" by the rows the startup pass could not match to an
        order: a row that recorded no single txid names an order the Cache holds only under its
        txid, so it was never attached, and a fill on it lands here -- no row write, no counters, no
        overfill trip -- with nothing in the log line saying the ledger knew the order.
        """
        client_order_id = str(getattr(event, "client_order_id", ""))
        attached = self._attached_for(event)
        name = type(event).__name__
        if attached is None:
            _inc_external("unmatched")
            logger.info(
                "external order event ignored: %s for %s on %s -- no ledgered adopted row",
                name,
                client_order_id,
                getattr(event, "instrument_id", "?"),
            )
            if name == "OrderFilled" and self._gate_armed:
                self._arm_reread_after_mint()
            return
        _inc_external("matched")
        if name == "OrderFilled":
            if self._trip_on_fill(event):
                return
            self._on_detached_event(event)
            # `_on_detached_event` mirrored the fill into the attached row, so this reads the
            # post-fill total. The unpack stays inside each branch deliberately: the early return
            # above is meant to be the ONLY thing between an unmatched event and this pipeline, and
            # a hoisted unpack would quietly become a second one.
            boundary, row = attached
            # Guarded on the MIRRORED state so the completion fires once: a further fill on a
            # completed row is an overfill, and `_trip_on_fill` above has already latched for it.
            # A row whose ledgered qty is unreadable reads 0.0 and never arrives here at all --
            # its first fill trips there too.
            if row.get("state") != "filled" and row["filled_qty"] >= _ordered_qty(row) - _OVERFILL_TOLERANCE:
                update_submitted_row(self._journal_dir, boundary, row["client_order_id"], state="filled")
                row["state"] = "filled"
                _inc_order("filled")
                self._settle_restored_intent(boundary, row)
            return
        payload = {"type": name, "at": self._now().isoformat()}
        reason = getattr(event, "reason", None)
        if reason is not None:
            payload["reason"] = str(reason)
        boundary, row = attached
        if name in _UNANSWERED and getattr(event, "reconciliation", False):
            payload["reconciliation"] = True  # the flag a minted terminal or refusal carries: the ledger's own evidence of the mint
            self._answered.discard(row["client_order_id"])  # a mint answers nothing: the intent waits for a report
        if name == "OrderAccepted" and self._left_unanswered(event):
            # No `cancelling` deadline runs for an adopted order: the acceptance that takes it out of flight is the arm.
            self._arm_reread_after_mint()
        terminal_state = self._venue_terminal_state(event)
        if row.get("state") == "filled":
            # A completed row is never demoted by a later or replayed terminal ack: the fills that
            # completed it happened and `_inc_order("filled")` already counted them, and the venue
            # can legitimately cancel the REMAINDER of an order whose ledgered quantity is full.
            terminal_state = None
        update_submitted_row(self._journal_dir, boundary, row["client_order_id"], state=terminal_state, event=payload)
        if terminal_state is not None:
            row["state"] = terminal_state  # the mirror the completion guard and D7 both read
            self._settle_restored_intent(boundary, row)

    def _cache_net(self, symbol: str) -> float:
        """The Cache's instrument-scoped net position under `symbol`, the gauge's own basis."""
        held = self._cache.positions_open(instrument_id=InstrumentId.from_str(INSTRUMENT_IDS[symbol]))
        return sum(float(p.signed_qty) for p in held)

    def listed_ordermin(self) -> dict[str, float] | None:
        return None if self._venue_book is None else self._venue_book.ordermin

    def _publish_reconciliation_positions(self) -> None:
        """Page-only (spec 00157 D3): nothing the engine does reads this. No series without the cache:
        the count there reads this boot's memory and not the store (D4)."""
        if not self._cache_enabled:
            return
        try:
            positions = reconciliation_booked_positions(self._cache)
            for position in positions:
                if str(position.id) not in self._reconciliation_positions_logged:
                    logger.warning(
                        "position %s under %s, %s, holds an order nautilus's reconciliation minted, %s -- see infra/runbooks/engine.md#zcrypto-engine-reconciliation-position",
                        position.id,
                        position.strategy_id,
                        position.signed_qty,
                        [str(cid) for cid in reconciliation_tagged_orders(self._cache, position)],
                    )
                    self._reconciliation_positions_logged.add(str(position.id))
            if _metrics is not None:
                _metrics.set_reconciliation_positions(len(positions))
        except Exception:
            logger.exception("the reconciliation position read raised -- continuing")

    def _settle_positions_from_venue(self, moment: str) -> bool:
        """The venue's own book, read and kept on `self._venue_book`, settles the position gauge where the
        Cache disagrees (`_settle_from_book`): at the startup pass, after its order read and before its
        cancels, and at the end of every re-read pass whose reads answered -- on the two passes' nonce
        terms, nothing of this process sent or in flight. A read that fails logs WARNING and returns False,
        the previous book and the gauge's reading standing until the next pass, the seed's fold at the
        first; a read that answers returns True."""
        self._publish_reconciliation_positions()
        try:
            book = (self._venue_holdings or read_venue_book)()
        except Exception:
            logger.warning(
                "the venue's holdings could not be read at %s -- the position gauge keeps its reading until the next pass",
                moment,
                exc_info=True,
            )
            return False
        self._venue_book = book
        self._settle_from_book(book, moment)
        return True

    def _is_flat_dust(self, symbol: str, book: VenueBook, cache_qty: float) -> bool:
        """The Cache flat and the venue under the pair's `ordermin`: a balance no order can sell."""
        base = symbol.split("/")[0]
        venue_qty = book.held[symbol]
        # `held` folds margin into the coin's spot figure, and the two are summed alike: equal is spot alone.
        if abs(cache_qty) > FLAT_TOLERANCE or _SPOT_SYMBOL_BY_BASE.get(base) != symbol or venue_qty != book.balances.get(base):
            return False
        instrument = self._cache.instrument(InstrumentId.from_str(INSTRUMENT_IDS[symbol]))
        return instrument is not None and 0.0 < venue_qty < held_ordermin(instrument.min_quantity, book.ordermin.get(symbol))

    def _settle_from_book(self, book: VenueBook, moment: str) -> None:
        """The settle's apply half over a book in hand: the venue's figure is published for every symbol
        `book.held` answers, and its difference from the Cache's net is kept for `_publish_fill`, so a fill
        between two passes moves the gauge from the venue's figure. A disagreement logs WARNING per symbol,
        since it names a hand act or a fill this engine never saw, `_is_flat_dust` excepted. Wrapped as
        `_publish_fill` is: telemetry never alters what this engine does."""
        try:
            for symbol, venue_qty in sorted(book.held.items()):
                cache_qty = self._cache_net(symbol)
                self._venue_correction[symbol] = venue_qty - cache_qty
                if abs(venue_qty - cache_qty) > FLAT_TOLERANCE and not self._is_flat_dust(symbol, book, cache_qty):
                    logger.warning(
                        "the venue holds %s %s where the Cache reads %s -- the position gauge takes the venue's figure at %s",
                        venue_qty,
                        symbol,
                        cache_qty,
                        moment,
                    )
                if _metrics is not None:
                    _metrics.set_position(symbol, venue_qty)
        except Exception:
            logger.exception("executor position settle raised -- continuing")

    def _publish_fill(self, event) -> None:
        """The live view of the fill that just went into the ledger row -- same event, same numbers.

        Called from every path that records A FILL EVENT -- in-flight, detached, and the overfill
        trips -- because each of those fills cost real money: publishing only the in-flight ones
        would under-report the fees actually paid with every test still green. Those paths are
        mutually exclusive by construction, so nothing is counted twice.

        TWO row writes deliberately publish nothing, for one reason in both cases: the metric is the
        live view of a fill, and an increment the ledger row cannot explain would make the counter
        and the forensic record disagree -- with the record, which is the authority, on the losing
        side. The unknown-order trip is the first, where `_trip_on_fill` finds no attachment and so
        has no row to append to either; that fill is not unreported, it latches the kill switch,
        `zcrypto_exec_kill_tripped` goes to 1, and the kill file names the order id an operator then
        reads the venue for. The startup reconciliation's repair (spec 00098 D7) is the second: it
        writes a row from the venue's AGGREGATE quantity, with no per-fill detail and no fee behind
        it, so a fills increment there would leave the fills and fees counters disagreeing in a way
        the row cannot explain. Its knock-on is `self._traded`, admitted here and nowhere else: a
        leg whose only fill happened while this process was down does not enter the realized-PnL
        gauge until it fills live again.

        The position comes from the CACHE, never from this process's own running total, plus the
        correction the last venue settle left (`_settle_positions_from_venue`): the venue's figure
        then, carried through what the Cache took since. Note this read is instrument-scoped, so it
        carries any holding this engine never ordered too -- `_reconcile_terminal` doubts the
        strategy-scoped quantity, not this one.

        Wrapped whole, `_inc_order`'s contract: the Cache reads here are telemetry and a metrics
        failure may never alter what this engine does with a fill. `inc_fill` runs first, so a
        Cache that cannot be read still costs only the position/PnL half.
        """
        if _metrics is None:
            return
        try:
            _metrics.inc_fill(_liquidity(event.liquidity_side).lower(), _fee_eur(event.commission))
            instrument_id = event.instrument_id
            self._traded.add(instrument_id)
            symbol = _SYMBOL_BY_INSTRUMENT_ID[str(instrument_id)]
            _metrics.set_position(symbol, self._cache_net(symbol) + self._venue_correction.get(symbol, 0.0))
            _metrics.set_realized(self._realized_eur())
        except Exception:
            logger.exception("executor fill metrics hook raised -- continuing")

    def _realized_eur(self) -> float:
        """Realized PnL over every instrument this process has traded, EUR only.

        Both halves are needed: an OPEN position accrues realized PnL as it is partly closed, and a
        round trip's final PnL lives only on the CLOSED one. `Position.realized_pnl` is
        `Money | None` -- a `None` contributes zero and is never `float()`-ed -- and a position
        denominated in anything but EUR is logged and skipped rather than added to a EUR total.

        Instrument-scoped on purpose, unlike the post-terminal reconciliation: a hand settle of a
        leg this engine opened realizes an outcome that is genuinely this engine's, and scoping to
        our own strategy would systematically miss exactly that case. Telemetry answers what the
        account did; the reconciliation answers what our own orders did.

        Less the baseline read at construction (spec 00120 D10): with the cache enabled the Cache
        holds a previous run's closed positions and a restored open one's earlier partial closes,
        and their realizations are that run's, not this window's."""
        total = 0.0
        for instrument_id in self._traded:
            total += self._realized_on(instrument_id) - self._realized_baseline.get(instrument_id, 0.0)
        return total

    def _realized_on(self, instrument_id: InstrumentId) -> float:
        """The Cache's realized PnL on one instrument, open and closed positions both, EUR only."""
        cache = self._cache
        total = 0.0
        positions = list(cache.positions_open(instrument_id=instrument_id)) + list(
            cache.positions_closed(instrument_id=instrument_id)
        )
        for position in positions:
            pnl = position.realized_pnl
            if pnl is None:
                continue
            code = getattr(getattr(pnl, "currency", None), "code", None)
            if code not in EUR_CODES:
                logger.warning(
                    "realized pnl on %s is denominated in %s, not EUR -- it is left out of the EUR total",
                    instrument_id,
                    code,
                )
                continue
            total += float(pnl)
        return total

    def _fill_payload(self, event, credited: float | None = None) -> dict:
        """The forensic shape of one fill. Shared by the in-flight path and the detached one so an
        adopted order's fill is recorded in exactly the same terms as an order this process placed.

        It carries the venue order id beside the acceptance's copy: an order can reach FILLED with no
        acceptance in the ledger -- the library admits SUBMITTED to FILLED, and an acceptance whose
        write failed leaves none -- and a filled row with no venue id cannot be checked for a
        withdrawn fill after a restart. `credited` is what the fill moved the row's `filled_qty` by
        where `_fill_credit` capped it below the event's quantity, written as `credited` beside `qty`
        and only then, so every line whose quantity moved the row whole reads as before and the
        ledger's readers count what moved the row (`execledger.credited_qty`)."""
        commission = event.commission
        payload = {
            "event": "fill",
            "at": self._now().isoformat(),
            "qty": float(event.last_qty),
            "px": float(event.last_px),
            # `commission` is optional on the event, and a fee-less fill still gets its row: the
            # quantity and price ARE the fill, and "no fee reported" is a truthful null. Read bare,
            # an absent commission raises inside the handler's blanket except, dropping the row
            # entirely -- while `_on_fill` has ALREADY credited the quantity to the ladder. That is
            # a split brain on the one invariant this path exists to hold, so the row never gives
            # way. `_fee_eur` guards the same field for the EUR counter.
            "fee": None if commission is None else float(commission),
            "fee_currency": None if commission is None else commission.currency.code,
            "liquidity": _liquidity(event.liquidity_side),
            "trade_id": str(event.trade_id),
            "venue_order_id": _venue_order_id_of(event),
        }
        if credited is not None and credited != payload["qty"]:
            payload["credited"] = credited
        return payload

    def _fill_credit(self, event, row: dict, qty: float) -> float:
        """What a fill adds to `row`'s `filled_qty`: the event's own quantity, capped, for a row the
        re-read pass repaired from the venue's report in this process, at what the Cache's order has
        filled beyond the row -- so that fill, should the stream replay it after the pass (F2's shape,
        the execution socket resubscribing behind the data socket's return; whether it replays is
        unmeasured on this wheel, and F2's Record reads it), adds nothing, where the event's quantity
        would count it twice, a false overfill trip on a whole fill and a false withdrawal trip at the
        next startup on a partial. The `fill` line keeps the event's own quantity either way, the
        stream's record, and carries `credited` where the cap moved the row by less (`_fill_payload`),
        the figure the ledger's readers count into `held` beside the repair's `reconciled` line. The cap
        under-credits a fill the Cache is behind on, the safe direction: a fill after the pass on an
        order whose cut fills the stream never delivered is credited only beyond the Cache's lag,
        nothing where the lag exceeds it, and the row keeps the shortfall with the `fill` line carrying
        the fill -- a row whose re-cancel returned, or whose closed report settled it, being terminal,
        outside the open rows a startup repairs and read at a startup for a withdrawal alone, which a
        shortfall never trips, while one whose re-cancel raised stays open, a row a startup inside the
        re-attach window reads against the venue's report. Every other row, and a Cache that
        cannot be read or does not hold the order, credits the event's quantity: the startup's repair
        rebuilds the Cache from the venue first, so nothing replays behind it."""
        if self._restored_row(row):
            # A restored row's fill credits nothing (spec 00120 D8): the library books a trade frame on a
            # restored open order twice, so the event's quantity would trip a false overfill, and the re-read
            # pass repairs the row from the venue's cumulative figure. Nothing here tells a double booking
            # from a single one, so the WARNING an operator searches before a restart is logged once per row
            # until the pass repairs it; the trip check and the row's append both ask this credit.
            if row["client_order_id"] not in self._restored_fills:
                logger.warning(
                    "a fill on restored order %s credits nothing until the venue is read -- the next restart is taken flat",
                    row["client_order_id"],
                )
            self._restored_fills.add(row["client_order_id"])
            self._answered.discard(row["client_order_id"])
            self._arm_reread_after_mint()
            return 0.0
        if row["client_order_id"] not in self._rows_the_pass_repaired:
            return qty
        try:
            held = self._cache.order(event.client_order_id)
        except Exception:
            return qty
        if held is None:
            return qty
        beyond = float(held.filled_qty) - row["filled_qty"]
        # The sweep's dead band: the two figures are float sums a rounding apart, and a credit that rounding short of
        # the event's quantity would write a `credited` saying the fill moved the row by less than it did.
        if beyond >= qty - _OVERFILL_TOLERANCE:
            return qty
        return max(0.0, min(qty, beyond))

    def _on_detached_event(self, event) -> None:
        """An event for an order that is not the one in flight: an order this process superseded, one
        it already finished with, or one the startup pass adopted from a previous process.

        It still gets its ledger row -- that is the no-fill-without-a-forensic-row invariant, and the row
        is chosen by the boundary the ORDER was filed under, never the boundary of the tick that saw the
        event. No state claim is made for an order of this process: it is not tracking that order's
        lifecycle, so the row keeps whatever open state it has and stays visible to the next re-attach. A
        RESTORED order's events land here too, under its own id (spec 00120 D12), and for its row this path
        makes the external path's two writes and settles its intent (`_settle_restored_intent`).

        A fill on an order belonging to the RUNNING intent also grows `filled`, so the next
        resubmission is sized against it. Without that the remainder over-asks by exactly the
        dropped quantity. Journal first, count second: a fill this process could not record is not
        one it may account for.

        That credit is inert for a row the startup pass ADOPTED, and deliberately so: `_claims`
        needs the row's `plan_id` to be the running plan's, while `plan_refusals` refuses any
        `plan_id` already in `ledgered_plan_ids` -- scanned over the same two-UTC-day window
        `open_submitted_rows` re-attaches from, so a plan accepted today cannot share a plan_id
        with a row adopted from that window. The boundary is that `_attached` outlives the window:
        a process still running two days past an adopted row's boundary could accept a plan reusing
        its plan_id, and that fill would then be credited to the running intent.
        """
        attached = self._attached_for(event)
        if attached is None:
            return  # an order this process never ledgered -- nothing to append to
        boundary, row = attached
        is_fill = type(event).__name__ == "OrderFilled"
        qty = self._fill_credit(event, row, float(event.last_qty)) if is_fill else 0.0
        payload = self._fill_payload(event, qty) if is_fill else {"type": type(event).__name__, "at": self._now().isoformat()}
        if not is_fill and type(event).__name__ in _UNANSWERED and getattr(event, "reconciliation", False):
            # The third mint site: the engine minted a terminal or a refusal for an order no intent holds --
            # the `cancelling` or `ioc` deadline stranded the intent first, or a reprice superseded the order -- and it lands here.
            payload["reconciliation"] = True  # the mint's own evidence on the detached path
            self._arm_reread_after_mint()  # the detached site: the order may rest, and no intent of this process will ask
            self._answered.discard(row["client_order_id"])  # a mint answers nothing: the intent waits for a report
        if type(event).__name__ == "OrderAccepted":
            # A superseded order's acceptance can land after the order it was replaced by: the same
            # record `_on_order_event` writes for the one in flight.
            payload["venue_order_id"] = str(event.venue_order_id)
        if type(event).__name__ in _VENUE_HOLDS and self._left_unanswered(event):
            # An acceptance or a fill can take the order out of flight, its cancel unanswered, with no timeout to follow,
            # and the pass the `cancelling` deadline armed may have run on it in flight and closed its arm.
            self._arm_reread_after_mint()
        update_submitted_row(self._journal_dir, boundary, row["client_order_id"], event=payload, add_filled_qty=qty)
        if qty:
            # The mirror `_mirror_row_fill` makes, on the row already in hand: the event's own id
            # may be no key of `_attached`.
            row["filled_qty"] = row["filled_qty"] + qty
            active = self._active
            if active is not None and self._claims(row, active):
                active.filled += qty
            elif active is not None:
                self._net_foreign_fill(active, row, event, qty)
        if self._restored_row(row):
            if is_fill:
                if row.get("state") != "filled" and row["filled_qty"] >= _ordered_qty(row) - _OVERFILL_TOLERANCE:
                    update_submitted_row(self._journal_dir, boundary, row["client_order_id"], state="filled")
                    row["state"] = "filled"
                    _inc_order("filled")
                    self._settle_restored_intent(boundary, row)
            else:
                terminal_state = None if row.get("state") == "filled" else self._venue_terminal_state(event)
                if terminal_state is not None:
                    update_submitted_row(self._journal_dir, boundary, row["client_order_id"], state=terminal_state)
                    row["state"] = terminal_state
                    self._settle_restored_intent(boundary, row)
        elif type(event).__name__ == "OrderCancelRejected" and not getattr(event, "reconciliation", False):
            # The venue's own refusal of a cancel no running intent waits on can read as that cancel's answer, and no
            # pass then reads the order again: where it still rests, the hand cancel is the operator's. A restored row's
            # refusal takes the adopted order's line above (`_venue_terminal_state`).
            resting = self._resting_order(event)
            if resting is not None:
                venue_order_id = self._read_id(row) or (None if resting.venue_order_id is None else str(resting.venue_order_id))
                logger.critical(
                    "cancel of %s was REJECTED by the venue (%s) on an order no running intent holds -- it reads open and "
                    "may still rest at Kraken: cancel it by hand on Kraken's open-orders page",
                    _row_label(row, venue_order_id),
                    getattr(event, "reason", None),
                )
        if is_fill:
            self._publish_fill(event)

    def _resting_order(self, event):
        """The Cache's order for `event`, which carries it by now, where it reads open and out of flight, else None.
        A Cache that cannot be read answers None."""
        try:
            order = self._cache.order(event.client_order_id)
        except Exception:
            return None
        if order is None or not bool(order.is_open) or bool(order.is_inflight):
            return None
        return order

    def _left_unanswered(self, event) -> bool:
        """Whether the Cache's order for `event`, which carries it by now, rests on a cancel nobody answered
        (`_cancel_unanswered`). A Cache that cannot be read answers no."""
        try:
            return _cancel_unanswered(self._cache.order(event.client_order_id))
        except Exception:
            return False

    def _on_fill(self, active: _ActiveIntent, event) -> None:
        qty = float(event.last_qty)
        active.filled += qty
        active.order_filled += qty
        payload = self._fill_payload(event)
        # Both completion tests carry a one-lot-step tolerance, because both compare a SUM of
        # per-fill floats against a single sized float: 0.1 + 0.7 == 0.7999999999999999, an ulp
        # under the 0.8 that was ordered. Exact tests strand a fully-filled intent on a dead order
        # -- the time-box then cancels it and the venue answers a cancel-rejection. A remainder
        # below one lot step could never be ordered anyway, which is the same judgment the
        # BelowMinimum path already makes; the tolerance is the venue's own granularity, not an
        # invented epsilon.
        lot_step = active.constraints.lot_step
        order_done = active.order_qty - active.order_filled < lot_step
        self._update_row(active, state="filled" if order_done else "accepted", event=payload, add_filled_qty=qty)
        self._mirror_row_fill(active.client_order_id, qty)
        self._publish_fill(event)
        if order_done:
            _inc_order("filled")
        if active.target_qty - active.filled < lot_step:
            self._finish_active("filled", (), active.filled)
        # A partial on a resting GTC keeps resting: the remainder is still working at the touch.

    # --- journaling ----------------------------------------------------------------------------

    def _journal_plan(
        self,
        cycle_ts: datetime,
        verdict: GateVerdict,
        now: datetime,
        *,
        plan_id: str,
        plan: dict,
        disposition: str,
        reasons=(),
        intents=(),
    ) -> bool:
        entry = {
            "plan_id": plan_id,
            "received_at": now.isoformat(),
            "disposition": disposition,
            "reasons": list(reasons),
            "plan": plan,
            "intents": list(intents),
        }
        try:
            append_plan_entry(self._journal_dir, cycle_ts, entry, verdict=verdict, evaluated_at=now)
        except Exception:
            # Neither delete nor run: an unjournaled plan is an unrunnable plan.
            logger.critical("plan %s could not be journaled -- it will not be run", plan_id, exc_info=True)
            return False
        return True

    def _refuse_intent(self, index: int, reasons) -> None:
        """Refuse an intent that never became active -- nothing is subscribed yet, so unlike
        `_finish_active` there is nothing to unsubscribe."""
        self._journal_intent(index, "refused", reasons)
        _inc_order("refused")
        self._index += 1

    def _journal_intent(self, index: int, outcome: str, reasons, filled_qty: float = 0.0) -> bool:
        """Every terminal of an intent of the running plan passes through here, so it is where a cycle-plan intent
        re-sets its gap."""
        _log_intent_end(index, self._plan.plan_id, self._plan.intents[index].symbol, outcome, reasons)
        self._set_cycle_gap(index, filled_qty)
        try:
            update_plan_intent(
                self._journal_dir,
                self._plan_cycle_ts,
                self._plan.plan_id,
                index,
                outcome=outcome,
                reasons=tuple(reasons),
                filled_qty=filled_qty,
            )
        except Exception:
            logger.exception("intent %d of plan %s could not be journaled as %s", index, self._plan.plan_id, outcome)
            return False
        return True

    def _mark_ambiguous(self, active: _ActiveIntent, what: str) -> None:
        """Flip the row to the one OPEN state that says the venue outcome is unknown. Wrapped
        because this is a SECOND ledger write and its failure must not cost the refusal journaling
        that follows it."""
        try:
            self._update_row(active, state="ambiguous", event={"type": "ambiguous", "at": self._now().isoformat(), "what": what})
        except Exception:
            logger.critical("could not mark %s ambiguous -- its row stands as it was", active.client_order_id, exc_info=True)

    def _update_row(
        self, active: _ActiveIntent, *, state: str | None = None, event: dict | None = None, add_filled_qty: float = 0.0
    ) -> None:
        update_submitted_row(
            self._journal_dir,
            self._plan_cycle_ts,
            active.client_order_id,
            state=state,
            event=event,
            add_filled_qty=add_filled_qty,
        )

    def _finish_active(self, outcome: str | None = None, reasons=(), filled_qty: float = 0.0) -> None:
        """`outcome=None` means `_submit` already journaled and counted this one -- it knows whether the order
        was refused or left ambiguous, and this does not."""
        active = self._active
        self._unsubscribe_feed(active.instrument_id)
        if outcome is not None:
            self._journal_intent(active.index, outcome, reasons, filled_qty)
            if outcome == "refused":
                _inc_order("refused")
        self._enter(active, "done")
        self._active = None
        self._index += 1
        # Reconciled AFTER the teardown, so a trip cannot re-enter this method through the very
        # intent it is ending -- by here `self._active` is None, and the plan pointer is all
        # `_trip_kill` still needs to refuse the rest.
        self._reconcile_terminal(active)

    def _unsubscribe_feed(self, instrument_id) -> None:
        try:
            self._client.unsubscribe_quotes(instrument_id)
        except Exception:
            logger.warning("unsubscribe failed for %s -- continuing", instrument_id, exc_info=True)
        try:
            self._client.unsubscribe_book_deltas(instrument_id)
        except Exception:
            logger.warning("book unsubscribe failed for %s -- continuing", instrument_id, exc_info=True)

    def _finish_revoked(self, active: _ActiveIntent) -> None:
        """End a revoked intent and stop the plan -- whatever revoked this one applies to the rest."""
        index = active.index
        self._finish_active("revoked", active.revoke_reasons, active.filled)
        self._halt_plan(index, f"not run -- intent {index} was revoked mid-flight")

    def _halt_plan(self, from_index: int, reason: str) -> None:
        """The ledger, not this process's memory, is what says the intents after `from_index` never ran."""
        if self._plan is None:
            return  # a trip inside the terminal that led here already dropped it -- nothing left to stop
        for index in range(from_index + 1, len(self._plan.intents)):
            self._journal_intent(index, "refused", (reason,))
            _inc_order("refused")
        self._active = None
        self._plan = None
        self._index = 0

    def _drop_remainder_after_ambiguity(self, active: _ActiveIntent) -> None:
        """An ambiguous outcome ends the WHOLE plan, not just its intent (owner ruling).

        The order may be live at the venue, so the account's real position and free balance are
        unknown -- and the notional cap and margin floor that authorized every LATER intent in this
        plan were computed against a venue state that may no longer hold. Submitting the next one
        would be authorizing an order on unknown state, which is exactly what refusal by default
        forbids. Rung-1 plans carry one or two intents and the operator is attended, so the cost of
        stopping is a re-drop after reading the venue.

        Five callers, one meaning -- "this process cannot say what reached the venue": a raising
        submit, an unclassifiable rejection, a cancel the venue rejected or the client denied, a cancel or IOC it never
        answered, and a terminal or a refusal the library flagged rather than received. Each has
        already journaled its own intent by the time it gets here, and each leaves the row in one of
        `execledger._OPEN_ORDER_STATES` so re-attach still sees the order.
        """
        self._unsubscribe_feed(active.instrument_id)
        logger.critical(
            "plan %s dropped after intent %d ended ambiguous -- %d later intent(s) will not run",
            self._plan.plan_id,
            active.index,
            len(self._plan.intents) - active.index - 1,
        )
        self._halt_plan(
            active.index,
            f"not run -- intent {active.index} ended ambiguous, so the venue state this plan was authorized against is unknown",
        )

    def _delete(self, path: Path | None) -> None:
        if path is None:
            return
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        except OSError:
            logger.critical(
                "probe plan %s could not be deleted -- it is already journaled, so the dedup wall refuses it next tick",
                path,
                exc_info=True,
            )
