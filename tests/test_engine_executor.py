"""`cli/engine/executor.py`'s `ProbeExecutor`: its test doubles, classified under this file's name in
`tests/test_engine_stub_fidelity.py`, checked against the library, and the structural pins.

Its doubles stand in for what `cli/engine/command.py` dispatches and what `cli/engine/venue.py` reads; each is named
here so `infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import ast
import re
import subprocess
from datetime import datetime, timezone
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

import pytest
from nautilus_trader.core import UUID4
from nautilus_trader.model import (
    AccountId,
    ClientOrderId,
    Currency,
    CurrencyPair,
    InstrumentId,
    LimitOrder,
    Money,
    OrderAccepted,
    OrderFilled,
    OrderSide,
    OrderStatus,
    OrderSubmitted,
    Position,
    PositionId,
    Price,
    Quantity,
    StrategyId,
    Symbol,
    TimeInForce,
    TraderId,
    VenueOrderId,
)

import cli.engine.executor as executor_module
import cli.engine.venuestate as venuestate_module
from cli.engine.execgate import GateLevel, GateVerdict
from cli.engine.instruments import INSTRUMENT_IDS

NOW = datetime(2026, 8, 14, 12, 0, tzinfo=timezone.utc)


# --- the structural pin -------------------------------------------------------------------------


# On the library's order surface and not venue-mutating: the exit's completion hook, the setter for
# which instruments count as external, and the GTD cancel, which stops a local timer and nothing else.
_ORDER_SURFACE_NOT_MUTATING = frozenset({"post_market_exit", "set_external_order_instrument_ids", "cancel_gtd_expiry"})

# On the Kraken HTTP clients and not venue-mutating: the credentials and endpoint they carry, the local
# instrument cache, and the cancel of this process's own in-flight requests. Every `request_*` and
# `get_*` is a read.
_HTTP_CLIENT_NOT_MUTATING = frozenset({"api_key", "api_key_masked", "base_url", "cache_instrument", "cancel_all_requests"})

# The engine's order machine and the red button, and nothing else. `cli/engine/flatten.py` is a
# second venue-mutating module BY DESIGN (spec 00106 D7): the button has to work when the machine
# is what broke, so the two deliberately share no code path, and the price of that is a second
# entry here rather than a guard that reuse would have satisfied.
_VENUE_MUTATING_MODULES = frozenset({"cli/engine/executor.py", "cli/engine/flatten.py"})

_REPO = Path(__file__).resolve().parents[1]


def _reach(name: str) -> re.Pattern:
    """`.name` as a whole attribute, called or bound, and never a longer name it prefixes."""
    return re.compile(rf"\.{re.escape(name)}\b")


def _http_client_order_surface() -> set[str]:
    import nautilus_trader.adapters.kraken as kraken

    clients = [getattr(kraken, name) for name in dir(kraken) if name.endswith("HttpClient")]
    assert len(clients) >= 2, f"the adapter exports only {clients}"
    return {
        name
        for client in clients
        for name in dir(client)
        if not name.startswith(("_", "request_", "get_")) and name not in _HTTP_CLIENT_NOT_MUTATING
    }


def _venue_mutating_reaches() -> list[re.Pattern]:
    """The installed wheel's own order surface, a strategy's and the Kraken HTTP clients' (the engine
    builds the spot one), so a method a later release adds is refused before anyone names it;
    `order_factory` mints the orders the rest submit."""
    from tests.test_engine_node import _order_mutating_surface

    names = (_order_mutating_surface() - _ORDER_SURFACE_NOT_MUTATING) | _http_client_order_surface() | {"order_factory"}
    assert len(names) >= 13, f"the derivation found only {sorted(names)}"
    return [_reach(name) for name in sorted(names)]


def test_the_venue_mutating_names_have_exactly_one_module():
    """Spec 00090 D4's structural pin. A text walk, not an import walk -- a reference in a comment is
    still one a refactor can activate."""
    reaches = _venue_mutating_reaches()
    files = sorted((_REPO / "cli").rglob("*.py"))
    assert len(files) > 100, f"the walk found {len(files)} files under cli/"
    offenders = []
    for path in files:
        rel = path.relative_to(_REPO).as_posix()
        if rel in _VENUE_MUTATING_MODULES:
            continue
        text = path.read_text()
        if any(reach.search(text) for reach in reaches):
            offenders.append(rel)
    assert offenders == []


# On the pinned wheel an instrument-named CancelAllOrders sends Kraken's account-wide CancelAll (upstream
# #5044 scopes it in a later nightly), so a cancel-all written for one pair cancels every pair's orders;
# the red button keeps its reach because its cancel is account-wide by design. A strategy sends it only
# with `strategy_only=False`; the probe's strategy runs live from infra/scripts/, hence the trees below.
# The match refuses the default form too: for a strategy registered under the operator's id it cancels
# the operator's orders (cli/engine/node.py), so narrowing it to `strategy_only=False` opens that door.
# `market_exit` issues that default form on each instrument the strategy holds orders or positions in.
_ACCOUNT_WIDE_CANCELS = {"cancel_all_orders": frozenset({"cli/engine/flatten.py"}), "market_exit": frozenset()}

_RUNTIME_TREES = ("cli", "infra", ".claude")


def test_only_the_red_button_reaches_a_cancel_all():
    """Tracked files only: `.claude/worktrees/` holds gitignored agent checkouts, copies of cli/
    included, which are not this tree's code. A tracked file deleted from the working tree is skipped."""
    listed = subprocess.run(
        ["git", "-C", str(_REPO), "ls-files", "-z", "--", *_RUNTIME_TREES], capture_output=True, text=True, check=True
    ).stdout.split("\0")
    tracked = [path for path in listed if path.endswith(".py") and (_REPO / path).is_file()]
    assert len(tracked) > 100, f"the walk found {len(tracked)} runtime .py files"
    offenders = [
        f"{path}: {name}"
        for path in tracked
        for name, allowed in _ACCOUNT_WIDE_CANCELS.items()
        if path not in allowed and _reach(name).search((_REPO / path).read_text())
    ]
    assert offenders == []


# --- the stub harness ---------------------------------------------------------------------------

# The two /BTC legs carry BTC-denominated attributes, deliberately distinct from the /EUR legs'
# defaults (tests/test_engine_venuestate.py's fixture reasoning): a bug that reused the EUR values
# for these two symbols would otherwise go undetected.
_BTC_LEG_ATTRS = {
    "ETH/BTC": {"ordermin": 0.004, "lot_step": 0.00001, "tick_size": 0.0000001},
    "SOL/BTC": {"ordermin": 0.1, "lot_step": 0.001, "tick_size": 0.0000001},
}


def _step_precision(step: float) -> int:
    """The decimal precision one venue step implies -- 0.1 -> 1, 0.00000001 -> 8. Kraken publishes
    `pair_decimals`/`lot_decimals` alongside `tick_size`, and across the whole basket the step is
    exactly `10 ** -decimals`, so deriving one from the other keeps the fixture's instrument
    self-consistent the way a Cache instrument is."""
    return -Decimal(str(step)).as_tuple().exponent


@lru_cache(maxsize=None)
def _rounding_delegate(symbol: str, lot_step: float, tick_size: float) -> CurrencyPair:
    """A REAL nautilus instrument at one leg's precisions. Only `make_qty`/`make_price` are read off
    it: their rounding is HALF-EVEN on the decimal the value is written as, and it is not the rule
    the bare `Quantity(value, precision)` / `Price(value, precision)` constructors use -- the two
    disagree at half-increments, so a stub restating either would be restating the wrong one."""
    base, quote = symbol.split("/")
    return CurrencyPair(
        instrument_id=InstrumentId.from_str(f"{symbol}.KRAKEN"),
        raw_symbol=Symbol(base + quote),
        base_currency=Currency.from_str(base),
        quote_currency=Currency.from_str(quote),
        price_precision=_step_precision(tick_size),
        size_precision=_step_precision(lot_step),
        price_increment=Price(tick_size, _step_precision(tick_size)),
        size_increment=Quantity(lot_step, _step_precision(lot_step)),
        ts_event=0,
        ts_init=0,
    )


def _real_instrument(symbol: str) -> CurrencyPair:
    """The library instrument for one leg, at the same precisions `_fake_instrument` gives it -- what
    `Position` needs to do a fill's arithmetic in the venue's own terms."""
    attrs = _BTC_LEG_ATTRS.get(symbol, {})
    return _rounding_delegate(symbol, attrs.get("lot_step", 0.00000001), attrs.get("tick_size", 0.1))


def _fake_instrument(instrument_id: str, *, ordermin=0.0001, lot_step=0.00000001, tick_size=0.1):
    # min_notional mirrors observed live reality (cli/engine/venuestate.py, D5a): the installed
    # Kraken adapter never populates it. make_qty/make_price are BOUND FROM A REAL INSTRUMENT at
    # this leg's precisions: the executor hands the order factory whatever they return, so a stub
    # returning the value unchanged would agree with a `_place` that had lost the calls entirely.
    real = _rounding_delegate(instrument_id.rsplit(".", 1)[0], lot_step, tick_size)
    return SimpleNamespace(
        id=instrument_id,
        min_quantity=ordermin,
        min_notional=None,
        size_increment=lot_step,
        price_increment=tick_size,
        make_qty=real.make_qty,
        make_price=real.make_price,
    )


def _all_instruments(**overrides):
    instruments = {iid: _fake_instrument(iid, **_BTC_LEG_ATTRS.get(symbol, {})) for symbol, iid in INSTRUMENT_IDS.items()}
    instruments.update(overrides)
    return instruments


_STUB_STRATEGY_ID = StrategyId("ShadowStrategy-000")


def _orders_under(strategy_id, held):
    """`held` under `strategy_id`, the real Cache's own filter: every order when none is given, else
    the ones whose id equals it exactly, and a plain str refused as the typed accessor refuses it."""
    if strategy_id is None:
        return held
    if not isinstance(strategy_id, StrategyId):
        raise TypeError(f"Argument 'strategy_id' has incorrect type (expected StrategyId, got {type(strategy_id).__name__})")
    return [o for o in held if str(getattr(o, "strategy_id", None)) == str(strategy_id)]


class StubCache:
    """Duck-types the Cache accessors `venue_state_from_cache` and the executor call, matching
    their real signatures. `raises=True` is the no-venue-truth construction."""

    def __init__(self, *, instruments=None, balances=None, positions=None, open_orders=None, closed_orders=None, raises=False):
        self._instruments = _all_instruments() if instruments is None else instruments
        self._balances = {"ZEUR": 1000.0} if balances is None else balances
        self._positions = positions or {}
        self._external: dict[str, list] = {}
        self._closed: dict[str, list] = {}
        self._open_orders = open_orders or []
        self._closed_orders = closed_orders or []
        self._raises = raises

    def instrument(self, instrument_id):
        if self._raises:
            raise RuntimeError("cache read failed")
        return self._instruments.get(str(instrument_id))

    @staticmethod
    def _position_key(instrument_id):
        """The installed Cache's accessors are typed and REFUSE a str (`TypeError: Argument
        'instrument_id' has incorrect type`), so this stub refuses one too: a coercing stub accepts
        what production cannot, and every live `_publish_fill` would raise into its swallowing
        `except` with the whole suite green."""
        if not isinstance(instrument_id, InstrumentId):
            raise TypeError(
                f"Argument 'instrument_id' has incorrect type (expected InstrumentId, got {type(instrument_id).__name__})"
            )
        return str(instrument_id)

    def positions_open(self, *, instrument_id=None, strategy_id=None, **kwargs):
        """Honours `strategy_id`: NETTING position ids are `f"{instrument_id}-{strategy_id}"`, so an
        external fill lands in a SEPARATE position and only a strategy-scoped read excludes the
        operator's book -- a stub that swallowed the filter could not tell a fixed
        `_reconcile_terminal` from a broken one."""
        if strategy_id is not None and not isinstance(strategy_id, StrategyId):
            raise TypeError(f"Argument 'strategy_id' has incorrect type (expected StrategyId, got {type(strategy_id).__name__})")
        if instrument_id is None and strategy_id is None:
            return [position for held in (self._positions, self._external) for each in held.values() for position in each]
        key = self._position_key(instrument_id)
        own = self._positions.get(key, [])
        external = self._external.get(key, [])
        if strategy_id is None:
            return own + external
        if str(strategy_id) == "EXTERNAL":
            return external
        # An id that is neither ours nor EXTERNAL owns NOTHING -- the real Cache indexes positions by
        # the exact strategy id, so a wrong id returns []. Returning `own` here would let a caller
        # reading under the wrong identity look correct in tests and latch the kill switch in
        # production, which is the whole defect class this stub exists to keep visible.
        return own if str(strategy_id) == str(_STUB_STRATEGY_ID) else []

    def positions_closed(self, *, instrument_id=None, **kwargs):
        return self._closed.get(self._position_key(instrument_id), [])

    def set_position(self, symbol, signed_qty, *, realized_pnl=None):
        """What the Cache says is held, in the shape `_held()` builds -- the one accessor a test
        needs to make the venue disagree with the ledger, or to land a holding the engine never
        ordered (the manual settle). `realized_pnl` is `Money | None` on a real Position, and the
        None is the ordinary case for a leg with no closed round trip yet."""
        self._positions[INSTRUMENT_IDS[symbol]] = [
            SimpleNamespace(signed_qty=signed_qty, realized_pnl=realized_pnl, client_order_ids=list)
        ]

    def set_external_position(self, symbol, signed_qty):
        """A holding attributed to `StrategyId("EXTERNAL")` -- what an operator's hand settle, or
        any order this engine never placed, leaves in the Cache. Instrument-scoped reads see it;
        reads scoped to this engine's own strategy must not."""
        self._external[INSTRUMENT_IDS[symbol]] = [SimpleNamespace(signed_qty=signed_qty, realized_pnl=None, client_order_ids=list)]

    def hold_tagged_position(self, symbol, signed_qty):
        """An `EXTERNAL` position under the id the real wheel gives it, holding an untagged order and one
        the library's reconciliation minted."""
        instrument_id = INSTRUMENT_IDS[symbol]
        plain, tagged = ClientOrderId("O-PLAIN"), ClientOrderId("O-TAGGED")
        self._closed_orders.extend(
            [SimpleNamespace(client_order_id=plain, tags=None), SimpleNamespace(client_order_id=tagged, tags=["RECONCILIATION"])]
        )
        self._external[instrument_id] = [
            SimpleNamespace(
                id=PositionId(f"{instrument_id}-EXTERNAL"),
                strategy_id=StrategyId("EXTERNAL"),
                signed_qty=signed_qty,
                realized_pnl=None,
                client_order_ids=lambda: [plain, tagged],
            )
        ]

    def hold_strategy_order(self, client_order_id, *, strategy_id, venue_order_id=None):
        """A REAL resting order under `strategy_id`, which `order` serves by `client_order_id` and the
        venue-order-id index by `venue_order_id` -- the Cache copy whose strategy a late fill's netting
        reads. Its ids and its strategy alone are the row's: it is `_resting_limit_order`'s BTC/EUR buy of
        1.0 whatever the row's instrument, side and quantity. `StubClient.submit_order` holds nothing here,
        so an order this process placed is absent from the Cache until a test holds it."""
        self._open_orders.append(_resting_limit_order(client_order_id, venue_order_id=venue_order_id, strategy_id=strategy_id))

    def close_position(self, symbol, realized_pnl):
        """A CLOSED position carrying realized PnL -- what `positions_closed` serves once a round
        trip is done, and the half a sum over open positions alone would silently lose."""
        self._closed.setdefault(INSTRUMENT_IDS[symbol], []).append(SimpleNamespace(signed_qty=0.0, realized_pnl=realized_pnl))

    def move_position(self, symbol, delta):
        held = self._positions.get(INSTRUMENT_IDS[symbol], [])
        realized = held[0].realized_pnl if held else None
        self.set_position(symbol, sum(float(p.signed_qty) for p in held) + delta, realized_pnl=realized)

    def apply_fill(self, symbol, fill):
        """Move the held position the way a fill does, with the library's own `Position` doing the
        arithmetic off the event's `order_side` and `last_qty` -- a fixture that named the delta
        itself would agree with a mis-signed or mis-sized fill.

        The NETTING position id is stamped onto a copy only here: opening a `Position` needs one, and
        a dispatched fill carrying one cannot be voided afterwards. Rebuilt field by field rather
        than round-tripped through `to_dict`/`from_dict`, which answers `Unknown currency` for the
        venue's alias codes, so a commission denominated `ZEUR` or `XXBT` never survives the trip."""
        identified = OrderFilled(
            fill.trader_id, fill.strategy_id, fill.instrument_id, fill.client_order_id, fill.venue_order_id,
            fill.account_id, fill.trade_id, fill.order_side, fill.order_type, fill.last_qty, fill.last_px,
            fill.currency, fill.liquidity_side, fill.event_id, fill.ts_event, fill.ts_init, fill.reconciliation,
            PositionId(f"{INSTRUMENT_IDS[symbol]}-{_STUB_STRATEGY_ID}"), fill.commission,
        )  # fmt: skip
        delta = float(Position(_real_instrument(symbol), identified).signed_qty)
        self.move_position(symbol, delta)

    def order(self, client_order_id):
        """One order by id across the whole index, open or closed, and None for an id it does not
        hold -- the closed half is what every closed-while-down test rests on, since such an order is
        by definition absent from `orders_open`.

        Typed like the real one, which REFUSES a str (`'str' object is not an instance of
        'ClientOrderId'`): a stub that accepted one would let production hand it the plain string it
        carries everywhere else, and every live read would raise into a swallowing `except`."""
        if not isinstance(client_order_id, ClientOrderId):
            raise TypeError(
                f"Argument 'client_order_id' has incorrect type (expected ClientOrderId, got {type(client_order_id).__name__})"
            )
        wanted = str(client_order_id)
        return next((o for o in [*self._open_orders, *self._closed_orders] if str(o.client_order_id) == wanted), None)

    def client_order_id(self, venue_order_id):
        """The Cache's venue-order-id index: the client order id it holds an order under, None when
        it holds none. Typed like the real one, which refuses a str (`'str' object is not an
        instance of 'VenueOrderId'`)."""
        if not isinstance(venue_order_id, VenueOrderId):
            raise TypeError(f"'{type(venue_order_id).__name__}' object is not an instance of 'VenueOrderId'")
        wanted = str(venue_order_id)
        return next(
            (
                ClientOrderId(str(o.client_order_id))
                for o in [*self._open_orders, *self._closed_orders]
                if str(getattr(o, "venue_order_id", None)) == wanted
            ),
            None,
        )

    def orders(self, *, venue=None, strategy_id=None, **kwargs):
        """The whole index, open and closed, with `strategy_id` honoured as the real Cache honours it,
        by the exact id."""
        return _orders_under(strategy_id, [*self._open_orders, *self._closed_orders])

    def orders_open(self, *, venue=None, strategy_id=None, **kwargs):
        """The open half, `strategy_id` honoured the same way: the boot line's read."""
        return _orders_under(strategy_id, list(self._open_orders))

    def orders_inflight(self, *, venue=None, **kwargs):
        """The orders the library's in-flight check queries, derived from each held order's own
        `is_inflight` -- SUBMITTED, PENDING_UPDATE or PENDING_CANCEL on the real state machine -- so
        a test moves it only by applying the library's own events to a REAL order."""
        return [o for o in self._open_orders if getattr(o, "is_inflight", False)]

    def account_for_venue(self, *, venue=None, **kwargs):
        # `balances_free()` in the real account's own terms: dict[Currency, Money]. Both halves are
        # library types the reader has to coerce, and a real Currency keys the dict directly --
        # it is hashable and value-equal, which is what a plain namespace is not.
        balances = {Currency.from_str(code): Money(value, Currency.from_str(code)) for code, value in self._balances.items()}
        return SimpleNamespace(balances_free=lambda: balances)


class StubOrderFactory:
    def __init__(self):
        self._n = 0

    def limit(self, **kwargs):
        self._n += 1
        return SimpleNamespace(client_order_id=f"O-{self._n}", **kwargs)


class StubClient:
    """The strategy handle's surface, stubbed: nothing here reaches a venue. `submit_raises` is the
    constructed transport failure -- a submission whose outcome this process cannot know."""

    def __init__(self, cache=None, *, submit_raises=None):
        self.cache = cache if cache is not None else StubCache()
        # A real StrategyId, not a str: `Cache.positions_open(strategy_id=...)` is typed and
        # refuses a str, so a stubbed str would accept what production cannot.
        self.strategy_id = _STUB_STRATEGY_ID
        self.order_factory = StubOrderFactory()
        self.submitted = []
        self.canceled = []
        self.subscribed = []
        self.unsubscribed = []
        self.book_subscribed = []
        self.book_unsubscribed = []
        self._submit_raises = submit_raises

    @property
    def last_order_id(self):
        """The client_order_id of the most recent submission -- every reprice and every IOC attempt
        mints a new one, so a ladder test must never hardcode `O-1`."""
        return str(self.submitted[-1][0].client_order_id)

    def submit_order(self, order, params=None):
        self.submitted.append((order, params))
        if self._submit_raises is not None:
            raise self._submit_raises

    def cancel_order(self, client_order_id):
        self.canceled.append(client_order_id)

    def subscribe_quotes(self, instrument_id):
        self.subscribed.append(str(instrument_id))

    def unsubscribe_quotes(self, instrument_id):
        self.unsubscribed.append(str(instrument_id))

    def subscribe_book_deltas(self, instrument_id, book_type, depth=None):
        self.book_subscribed.append((str(instrument_id), book_type, depth))

    def unsubscribe_book_deltas(self, instrument_id):
        self.book_unsubscribed.append(str(instrument_id))


class CountingGate:
    """Counts evaluations. The idle-tick claim -- that with no plan on disk no gate is read inside
    the refresh period and one is per period past it -- is only checkable against something that
    records being asked."""

    def __init__(self, level=GateLevel.FULL):
        self.calls = 0
        self._level = level

    def evaluate(self, now):
        self.calls += 1
        return GateVerdict(level=self._level, reasons=(), inputs={})


def _held(**by_symbol):
    """`StubCache(positions=...)`: namespaces keyed by instrument id -- exactly the shape
    `Cache.positions_open(instrument_id=...)` returns (negative = SHORT). `realized_pnl` is
    `Money | None` on a real Position and None is the ordinary case."""
    return {
        INSTRUMENT_IDS[symbol]: [SimpleNamespace(signed_qty=qty, realized_pnl=None, client_order_ids=list)]
        for symbol, qty in by_symbol.items()
    }


def _open_order(client_order_id, *, is_reduce_only=False, filled_qty=0.0, venue_order_id=None):
    """A resting order as reconciliation adopts it. `is_reduce_only` is here because the real adopted
    report carries it and the startup pass must be seen NOT to consult it; `filled_qty` and `status`
    are what `_reconcile_adopted_row` reads instead. On the pinned wheel a reconciled order's
    `client_order_id` IS its txid, since the adapter's reports carry none -- pass the txid as both."""
    return SimpleNamespace(
        client_order_id=client_order_id,
        venue_order_id=None if venue_order_id is None else VenueOrderId(venue_order_id),
        is_reduce_only=is_reduce_only,
        filled_qty=filled_qty,
        is_open=True,
        status=OrderStatus.ACCEPTED,
    )


class _VenueOrders:
    """The executor's `venue_orders` reader: answers `reports`, or raises `raises`, and records the `since` of every call."""

    def __init__(self, *reports, raises=None):
        self.reports = list(reports)
        self.calls: list[datetime] = []
        self._raises = raises

    def __call__(self, since):
        self.calls.append(since)
        if self._raises is not None:
            raise self._raises
        return list(self.reports)


class _VenueFills:
    """The executor's `venue_fills` reader: answers `reports`, or raises `raises`, and records the `since`
    of every call."""

    def __init__(self, *reports, raises=None):
        self.reports = list(reports)
        self.calls: list[datetime] = []
        self._raises = raises

    def __call__(self, since):
        self.calls.append(since)
        if self._raises is not None:
            raise self._raises
        return list(self.reports)


class _VenueCancel:
    """The executor's `venue_cancel`: records each `(venue_order_id, instrument_id)` it is asked to
    cancel, and raises `raises` instead when set -- the venue's refusal, or the cut not over."""

    def __init__(self, *, raises=None):
        self.calls: list[tuple[str, str]] = []
        self._raises = raises

    def __call__(self, venue_order_id, instrument_id):
        self.calls.append((venue_order_id, instrument_id))
        if self._raises is not None:
            raise self._raises


class _VenueHoldings:
    """The executor's `venue_holdings` reader: answers a book of `held`, which a test moves between two
    passes as the account moves, and of the EUR and earn figures and the listing's floors it is handed,
    or raises `raises` instead, and counts its calls. A stub carries no margin, so its spot `balances`
    are its `held` per base, and 0.0 for every other basket base, as `read_venue_book` seeds them."""

    def __init__(self, held=None, *, raises=None, eur_total=0.0, eur_free=0.0, earn=None, ordermin=None):
        self.held = {} if held is None else dict(held)
        self.eur_total = eur_total
        self.eur_free = eur_free
        self.earn = {} if earn is None else dict(earn)
        self.ordermin = {} if ordermin is None else dict(ordermin)
        self.calls = 0
        self._raises = raises

    def __call__(self):
        self.calls += 1
        if self._raises is not None:
            raise self._raises
        return executor_module.VenueBook(
            held=dict(self.held),
            balances=dict.fromkeys(executor_module._SPOT_SYMBOL_BY_BASE, 0.0)
            | {symbol.split("/")[0]: qty for symbol, qty in self.held.items() if symbol.endswith("/EUR")},
            eur_total=self.eur_total,
            eur_free=self.eur_free,
            earn=dict(self.earn),
            read_at=NOW,
            ordermin=dict(self.ordermin),
        )


class _VenuePositions:
    """The executor's `venue_positions` reader: answers `held`, the venue's margin positions by symbol,
    or raises `raises`, and counts its calls."""

    def __init__(self, held=None, *, raises=None):
        self.held = {} if held is None else dict(held)
        self.calls = 0
        self._raises = raises

    def __call__(self):
        self.calls += 1
        if self._raises is not None:
            raise self._raises
        return dict(self.held)


class _VenueFreeMargin:
    """The executor's `venue_free_margin` reader: answers `free`, Kraken's free margin in EUR, or raises
    `raises` while a case leaves it set, and counts its calls."""

    def __init__(self, free=1000.0, *, raises=None):
        self.free = free
        self.calls = 0
        self.raises = raises

    def __call__(self):
        self.calls += 1
        if self.raises is not None:
            raise self.raises
        return self.free


def _closed_order(client_order_id, status, *, filled_qty=0.0, venue_order_id=None):
    """The order reconciliation leaves behind for one that reached a terminal state while this
    process was down. It is absent from `orders_open` entirely, which is exactly what made it
    invisible to the pass before the wide read."""
    return SimpleNamespace(
        client_order_id=client_order_id,
        venue_order_id=None if venue_order_id is None else VenueOrderId(venue_order_id),
        is_reduce_only=False,
        filled_qty=filled_qty,
        is_open=False,
        status=status,
    )


_TRADER_ID = TraderId("TESTER-001")

_ACCOUNT_ID = AccountId("KRAKEN-001")


def _venue_order_id(client_order_id) -> VenueOrderId:
    """One venue order id per order, as the venue assigns them. A single shared id would make two
    different orders' events look like one order's, which the executor's venue-id lookup would then
    match -- the owner's hand settle included -- on a coincidence the venue never produces."""
    return VenueOrderId(f"V-{client_order_id}")


class _Clock:
    """A movable clock. The executor timestamps `feed_at`, the clock its quote-silence revoke reads,
    off its own clock, so a fixed `lambda: NOW` would make every advanced tick look like 30 s of quote
    silence and revoke the order long before the 15-minute time-box could ever elapse."""

    def __init__(self, start=NOW):
        self.now = start

    def __call__(self):
        return self.now


class RecordingMetrics:
    """`_ExecutionMetrics`' surface, recorded. Every method is on it because the executor's hooks
    are wrapped and log-and-continue: a stub missing one would turn a wiring regression into a log
    line no test reads."""

    def __init__(self):
        self.orders = []
        self.fills = []
        self.positions = []
        self.realized = []
        self.external = []
        self.tracking = []
        self.resting_ages = []
        self.gaps = []
        self.equity = []
        self.drawdowns = []
        self.frozen = []
        self.not_drafted = []
        self.verdicts = []
        self.reconciliation_positions = []

    def set_reconciliation_positions(self, count):
        self.reconciliation_positions.append(count)

    def set_gap(self, symbol, eur):
        self.gaps.append((symbol, eur))

    def set_equity(self, value):
        self.equity.append(value)

    def set_drawdown(self, bps):
        self.drawdowns.append(bps)

    def set_watchdog_frozen(self, flag):
        self.frozen.append(flag)

    def set_boundary_not_drafted(self, flag):
        self.not_drafted.append(flag)

    def set_resting_age(self, mode, seconds):
        self.resting_ages.append((mode, seconds))

    def set_tracking_state(self, state):
        self.tracking.append(state)

    def inc_order(self, outcome):
        self.orders.append(outcome)

    def inc_external(self, disposition):
        self.external.append(disposition)

    def inc_fill(self, liquidity, fee_eur):
        self.fills.append((liquidity, fee_eur))

    def set_position(self, symbol, qty):
        self.positions.append((symbol, qty))

    def set_realized(self, value):
        self.realized.append(value)


class _FlakyOrdersCache(StubCache):
    """`orders_open` raises the first time and answers the second -- the transient a startup pass must
    survive rather than latch through. It is `orders_open` because that is the only read the pass
    takes for its population; aimed elsewhere this class would raise nowhere the pass can see."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.calls = 0

    def orders_open(self, *, venue=None, **kwargs):
        self.calls += 1
        if self.calls == 1:
            raise RuntimeError("the cache is not populated yet")
        return super().orders_open(venue=venue, **kwargs)


def _resting_limit_order(client_order_id, *, quantity="1.0", venue_order_id=None, strategy_id=_STUB_STRATEGY_ID):
    """A REAL `LimitOrder` resting at the venue, driven to ACCEPTED by the library's own events.

    Real because the terminal-state write reads `cache.order(...).status`, and only the library's own
    state machine can say what an event does to that status -- including for the stale and replayed
    acks it REFUSES, which is where reading the order rather than the event's name earns its place.
    `_resting_limit_order(_TXID, venue_order_id=_TXID)` is the shape a restart's reconciliation
    leaves on the pinned wheel: the order named by its txid on both ids. Under the stub's own
    `strategy_id` with the id this engine minted, it is the shape the cache restores."""
    head = (_TRADER_ID, strategy_id, InstrumentId.from_str(INSTRUMENT_IDS["BTC/EUR"]), ClientOrderId(client_order_id))
    order = LimitOrder(
        *head, OrderSide.BUY, Quantity.from_str(quantity), Price.from_str("30000.0"), TimeInForce.GTC,
        False, False, False, UUID4(), 0,
    )  # fmt: skip
    order.apply(OrderSubmitted(*head, _ACCOUNT_ID, UUID4(), 0, 0))
    venue = _venue_order_id(client_order_id) if venue_order_id is None else VenueOrderId(venue_order_id)
    order.apply(OrderAccepted(*head, venue, _ACCOUNT_ID, UUID4(), 0, 0, False))
    assert order.status == OrderStatus.ACCEPTED  # a fixture that started closed would adopt nothing
    return order


class _UnreadableOrderCache(StubCache):
    """A Cache whose `order()` refuses, with the text the client's `cache` getter raises inside its own
    command's dispatch -- raised here by the Cache itself, so the except arm for a read failing for any
    reason has a case. Switchable, because the startup pass reads the same accessor and the row has to
    attach against a readable Cache first."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.fail_order_reads = False
        self.refused = 0

    def order(self, client_order_id):
        if self.fail_order_reads:
            self.refused += 1
            raise RuntimeError("Already mutably borrowed")
        return super().order(client_order_id)


class _PositionReadFails(StubCache):
    """`positions_open` answers until `broken` is set: the intent has to be able to START -- venue
    truth reads the same accessor -- and only then lose the read."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.broken = False

    def positions_open(self, *, instrument_id=None, **kwargs):
        if self.broken:
            raise RuntimeError("the position store is not readable")
        return super().positions_open(instrument_id=instrument_id, **kwargs)


# --- the client handle is the real Strategy, and this file's stub is only a restatement of it ----


def _client_surface_reached_by_the_executor() -> set[str]:
    """Every name `ProbeExecutor` reaches through `self._client`, read off the executor's own
    source. Derived rather than listed: a hand-written list is a second restatement of the same
    contract, and would go stale at exactly the moment a new call site appears."""
    tree = ast.parse(Path(executor_module.__file__).read_text())
    return {
        n.attr
        for n in ast.walk(tree)
        if isinstance(n, ast.Attribute)
        and isinstance(n.value, ast.Attribute)
        and n.value.attr == "_client"
        and isinstance(n.value.value, ast.Name)
        and n.value.value.id == "self"
    }


def test_every_client_surface_the_executor_reaches_exists_on_the_real_strategy():
    """Production hands `ProbeExecutor` a nautilus `Strategy` and every test here hands it
    `StubClient`, so this reads production's call set against the REAL class and never against the
    stub: a name the library does not have raises inside an `except` that refuses an intent or trips
    the kill switch, while the suite stays green because the stub still carries it. The two halves
    are deliberately independent -- a name planted in the stub cannot trip this test, and one planted
    in production cannot be rescued by the stub."""
    from nautilus_trader.trading import Strategy

    surface = _client_surface_reached_by_the_executor()
    assert len(surface) >= 5, f"the walk found only {sorted(surface)} -- vacuous"
    missing = sorted(name for name in surface if not hasattr(Strategy, name))
    assert missing == [], f"the executor reaches {missing} on its client, which the real Strategy does not carry"


# --- this file's other nautilus stand-ins, checked against the library ---------------------------
#
# tests/test_engine_stub_fidelity.py classifies every test double in the engine suite and names the
# guards below; the reasoning that makes them worth having lives there.


def _cache_accessors_the_engine_reaches() -> set[str]:
    """Every accessor production calls through a nautilus `Cache`, read off the two modules that
    hold one: the executor (through the handle `self._cache` taken at construction, and the local
    `cache` it aliases it to) and the venue-state reader (through its `cache` argument). Derived
    rather than listed, for the same reason the client surface is."""
    reached: set[str] = set()
    for module in (executor_module, venuestate_module):
        tree = ast.parse(Path(module.__file__).read_text())
        for n in ast.walk(tree):
            if not isinstance(n, ast.Attribute):
                continue
            holder = n.value
            if (isinstance(holder, ast.Attribute) and holder.attr in ("cache", "_cache")) or (
                isinstance(holder, ast.Name) and holder.id == "cache"
            ):
                reached.add(n.attr)
    return reached


def test_every_cache_accessor_the_engine_reaches_exists_on_the_real_cache():
    """`StubCache` restates the Cache, and the executor reaches it on the live trade path inside
    `except` blocks that refuse an intent or trip the kill switch -- so an accessor the library has
    dropped is a silent refusal in production and a green suite here."""
    from nautilus_trader.common import Cache

    reached = _cache_accessors_the_engine_reaches()
    assert len(reached) >= 5, f"the walk found only {sorted(reached)} -- vacuous"
    missing = sorted(name for name in reached if not hasattr(Cache, name))
    assert missing == [], f"the engine reaches {missing} on the Cache, which the real Cache does not carry"


def _limit_call_the_executor_makes() -> tuple[int, set[str]]:
    """The positional count and keyword names of the executor's one `order_factory.limit(...)`
    call, `**flag` resolved to the keys of the dict it is built from. Read off production rather
    than restated: `StubOrderFactory.limit(**kwargs)` accepts literally anything, so nothing else
    in this file can tell a keyword the real factory takes from one it does not."""
    tree = ast.parse(Path(executor_module.__file__).read_text())
    calls = [
        n
        for n in ast.walk(tree)
        if isinstance(n, ast.Call)
        and isinstance(n.func, ast.Attribute)
        and n.func.attr == "limit"
        and isinstance(n.func.value, ast.Attribute)
        and n.func.value.attr == "order_factory"
    ]
    assert len(calls) == 1, f"expected exactly one order_factory.limit call, found {len(calls)}"
    call = calls[0]
    names = {kw.arg for kw in call.keywords if kw.arg is not None}
    splatted = {kw.value.id for kw in call.keywords if kw.arg is None and isinstance(kw.value, ast.Name)}
    for name in splatted:
        assigns = [
            n
            for n in ast.walk(tree)
            if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in n.targets)
        ]
        assert len(assigns) == 1, (
            f"`{name}` is splatted into the limit call and assigned {len(assigns)} times -- cannot resolve its keys"
        )
        keys = {
            k.value
            for a in assigns
            for d in ast.walk(a.value)
            if isinstance(d, ast.Dict)
            for k in d.keys
            if isinstance(k, ast.Constant)
        }
        assert keys, f"`**{name}` resolved to no keys -- the resolution is checking nothing"
        names |= keys
    return len(call.args), names


def test_the_limit_call_the_executor_makes_binds_against_the_real_order_factory():
    """`StubOrderFactory`'s whole surface is `limit(**kwargs)`, which agrees with every keyword
    including one the real factory would reject, so binding production's call against the REAL
    signature is what makes the keywords checkable: a renamed or dropped parameter is red here
    instead of raising at the first live submission, inside the `except` that refuses the intent."""
    import inspect

    from nautilus_trader.common import OrderFactory

    positional, names = _limit_call_the_executor_makes()
    assert len(names) >= 5, f"the walk found only {sorted(names)} -- vacuous"
    # A placeholder per argument: `bind` checks arity and keyword names, never the values.
    inspect.signature(OrderFactory.limit).bind(None, *[None] * positional, **dict.fromkeys(names))


def test_the_book_calls_the_executor_makes_bind_against_the_real_strategy():
    """`StubClient`'s two book methods restate the library's signatures, so binding production's own calls against the
    REAL ones is what checks them: a parameter a wheel renames or drops is red here."""
    import inspect

    from nautilus_trader.trading import Strategy

    tree = ast.parse(Path(executor_module.__file__).read_text())
    bound = []
    for call in ast.walk(tree):
        if (
            isinstance(call, ast.Call)
            and isinstance(call.func, ast.Attribute)
            and call.func.attr in ("subscribe_book_deltas", "unsubscribe_book_deltas")
            and isinstance(call.func.value, ast.Attribute)
            and call.func.value.attr == "_client"
        ):
            keywords = dict.fromkeys(kw.arg for kw in call.keywords)
            # A placeholder per argument: `bind` checks arity and keyword names, never the values.
            inspect.signature(getattr(Strategy, call.func.attr)).bind(None, *[None] * len(call.args), **keywords)
            bound.append(call.func.attr)
    assert sorted(bound) == ["subscribe_book_deltas", "unsubscribe_book_deltas"], bound


def test_a_real_money_answers_both_accessors_the_fill_row_reads():
    """The two accessors the fill path takes off a commission -- `float(...)` for the amount and
    `.currency.code` for its denomination -- pinned by VALUE rather than by a name-existence walk.
    Only `_fee_eur`'s currency read is `getattr`-wrapped; its amount read and both of
    `_fill_payload`'s are bare, so a dropped accessor raises rather than quietly defaulting.

    The second half is the quantization every fee number in this file rests on: a `Money` quantizes
    to its currency's precision, so a `EUR` fee written to two decimals survives it and a finer one
    does not -- a fixture written that way would be asserting its own rounding."""
    real = Money(1.25, Currency.from_str("EUR"))
    assert float(real) == pytest.approx(1.25)
    assert real.currency.code == "EUR"

    assert Currency.from_str("EUR").precision == 2
    assert float(Money(0.08, Currency.from_str("EUR"))) == pytest.approx(0.08)
    assert float(Money(0.012, Currency.from_str("EUR"))) == pytest.approx(0.01)
    assert Currency.from_str("XXBT").precision == 8
    assert float(Money(0.00002, Currency.from_str("XXBT"))) == pytest.approx(0.00002)


# Names each stub below carries for the harness's own sake, modelling nothing on the real type: the
# storage it answers from, and the mutators tests drive it with. Listed one by one on purpose -- a
# blanket "underscore-prefixed names are plumbing" rule would exempt exactly the shape this guard
# exists to catch.
_STUB_CACHE_PLUMBING = frozenset(
    {
        "_instruments",
        "_balances",
        "_positions",
        "_external",
        "_closed",
        "_open_orders",
        "_closed_orders",
        "_raises",
        "_position_key",
        "set_position",
        "set_external_position",
        "hold_tagged_position",
        "hold_strategy_order",
        "close_position",
        "move_position",
        "apply_fill",
    }
)


def _nautilus_standins():
    """(label, stub instance, real class, plumbing) for every test double in this file that stands
    in for a nautilus type. Built inside a function so the extra library imports are paid only by
    the test that needs them."""
    from nautilus_trader.common import Cache, OrderFactory
    from nautilus_trader.model import Position
    from nautilus_trader.trading import Strategy

    return [
        ("_fake_instrument", _fake_instrument("BTC/EUR.KRAKEN"), CurrencyPair, frozenset()),
        ("StubCache", StubCache(), Cache, _STUB_CACHE_PLUMBING),
        ("_FlakyOrdersCache", _FlakyOrdersCache(), Cache, _STUB_CACHE_PLUMBING | {"calls"}),
        ("_PositionReadFails", _PositionReadFails(), Cache, _STUB_CACHE_PLUMBING | {"broken"}),
        ("_UnreadableOrderCache", _UnreadableOrderCache(), Cache, _STUB_CACHE_PLUMBING | {"fail_order_reads", "refused"}),
        ("StubOrderFactory", StubOrderFactory(), OrderFactory, frozenset({"_n"})),
        (
            "StubClient",
            StubClient(),
            Strategy,
            frozenset(
                {
                    "submitted",
                    "canceled",
                    "subscribed",
                    "unsubscribed",
                    "book_subscribed",
                    "book_unsubscribed",
                    "_submit_raises",
                    "last_order_id",
                }
            ),
        ),
        ("_held", _held(**{"BTC/EUR": 0.1})[INSTRUMENT_IDS["BTC/EUR"]][0], Position, frozenset()),
        ("_open_order", _open_order("O-1"), LimitOrder, frozenset()),
        ("_closed_order", _closed_order("O-1", OrderStatus.FILLED), LimitOrder, frozenset()),
    ]


def test_no_stub_in_this_file_offers_a_name_its_real_nautilus_type_lacks():
    """A stub MISSING something production calls fails loudly the first time a test runs it; a stub
    OFFERING something the real type lacks fails NOTHING -- every test believes the fabricated
    attribute forever, and production is the only place the read comes back wrong. Every violation is
    collected rather than raised at the first, so one red run names all of them."""
    violations = []
    for label, stub, real, plumbing in _nautilus_standins():
        offered = {name for name in dir(stub) if not name.startswith("__")} - plumbing
        assert offered, f"{label} offers nothing outside its plumbing list -- the check is vacuous"
        stale = sorted(name for name in plumbing if hasattr(real, name))
        extra = sorted(name for name in offered if not hasattr(real, name))
        if extra:
            violations.append(f"{label} offers {extra}, which {real.__name__} does not carry")
        if stale:
            violations.append(f"{label}'s plumbing list exempts {stale}, which {real.__name__} DOES carry -- check them instead")
    assert violations == [], "; ".join(violations)


def test_the_offers_walk_reaches_every_stub_the_fidelity_table_points_at_it():
    """`_nautilus_standins` is the entire reach of the guard above, and
    tests/test_engine_stub_fidelity.py's table is what CLAIMS that guard covers a given stub; nothing
    joined the two, so a stub could wear the claim while sitting outside the list. The join is a set
    equality both ways: a table row the walk omits is coverage claimed and not delivered, and a
    walked stub the table does not point here is a library stand-in nobody classified. Imported
    rather than restated, so it cannot be satisfied by a copy that drifts."""
    from test_engine_stub_fidelity import _OFFERS_EXECUTOR, TABLE

    named = {name for name, entry in TABLE[Path(__file__).name].items() if _OFFERS_EXECUTOR in entry.guards}
    assert len(named) > 5, f"the table points only {sorted(named)} at this guard -- the join is checking nothing"
    walked = {label for label, *_ in _nautilus_standins()}
    assert named == walked, f"{sorted(named ^ walked)} is claimed on one side of the join and absent from the other"
