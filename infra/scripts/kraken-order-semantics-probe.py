#!/usr/bin/env python3
"""Kraken adapter order-semantics verification -- the six-probe protocol (spec 00039), run against
the exact nautilus-trader build the engine is about to be armed on.

Committed because the obligation recurs: every nautilus bump owes this run before the engine may be
armed on it, and the probes are only comparable across versions if they are the SAME probes.

THIS PLACES REAL ORDERS ON A LIVE KRAKEN ACCOUNT WITH REAL MONEY.

The six questions, and the probe that answers each:

  1. Does the exec client surface real account balances?
  2. Are open orders and positions reported without spurious entries?
  3. Do quotes arrive for all pairs, and unsubscribe cleanly?
  4. Does post-only protection hold without a fill?  (4a spot, 4b crossing, 4c/4d margin)
  5. Does submit -> fill -> reconcile -> close -> flat work?
  6. Is the account flat afterwards, with balances reflecting only probe 5?

Shape: `node.run()` owns this thread, and the probe sequence IS the strategy's callbacks. There is
no polling loop and no second thread: a node installs its message bus and registries into
thread-local storage for the thread that drives it, and both `LiveNode` and `Strategy` are
pyo3-unsendable, so an attribute read from another thread aborts the process with an uncatchable
SIGABRT.

THE CACHE IS THE ONLY TRUTH ABOUT AN ORDER. `submit_order` copies the order into the Cache and
every later event applies to the CACHE's copy; the object the caller kept stays `INITIALIZED`
forever. This harness therefore holds no order object at all -- it keeps client order ids and reads
`cache.order(ClientOrderId(...))` at every point where an order's status, fill or venue id matters.
Reading a held object would classify a resting order as "never submitted" and report a clean bill
while real money sits at the venue.

Safety model (read this before running):
  * Dry-run by default. `--apply` is required before any order reaches the venue. Without it
    probes 1-3 and 6 run for real (all read-only) and probes 4-5 PRINT the exact submission.
  * Probe 5 -- the only probe that spends money -- needs `--probe5` ON TOP of `--apply`.
  * Every order is bounded by an explicit pre-submit notional assertion that REFUSES, never
    clamps. This harness's own assertion is the ONLY notional rail it relies on: the node is
    assembled without a risk-engine config, so nothing inside the library is set up to bound
    an order's size, and a library-side bound would in any case have to be re-measured against
    a MARGIN account before it could be trusted here.
  * Probe 4's resting prices come from a LIVE quote whose age is checked; a missing or stale
    quote is a refusal, never a guessed price.
  * Nothing is left resting: every client order id this harness submits is swept at the end of the
    sequence, swept again from `on_stop` (which is where an interrupted run lands), and read once
    more from the Cache on this thread after the node has stopped. That last read is the one the
    exit code and the cancel-by-hand banner come from.
  * Cancels are always BY CLIENT ORDER ID. `cancel_all_orders` is never called: the live
    production engine trades this same account, and a venue-wide cancel would reach its orders.

Probe 6's venue re-read needs a SECOND invocation. Nothing in the library makes the venue answer
again for the whole account mid-run -- the node hands out no execution engine, so there is no
whole-venue mass status to request. What DOES read the venue is a node START, whose startup
reconciliation asks for open orders and positions; so after the main run, run `--probes 6` on its
own and read THAT row. Probe 6 refuses to report PASS in an invocation that submitted anything,
because there its cache's venue anchor predates the orders.

Credentials: read from `KRAKEN_SPOT_API_KEY` / `KRAKEN_SPOT_API_SECRET` and handed straight to the
exec client's config, which requires them. Their values are never stored on a harness object,
logged, printed, interpolated into a message, or written to the evidence file -- the refusals below
name the VARIABLES and never their contents.

Collision safety: the production engine runs `TraderId("SHADOW-001")` with a default-tagged
strategy, so its client order ids carry the infix `-001-000-`. This harness mints
`O-<YYYYMMDD>-<HHMMSS>-901-P6V-<n>` -- nautilus's own id SHAPE, with tags the engine structurally
cannot emit. At 27 characters or more it never reaches Kraken whole: the adapter sends a non-UUID
id over 18 characters as `O` plus its last 17, so it goes out as `O-<HHMMSS>-901-P6V-<n>` while
`<n>` is one digit, the infix intact. Each id is asserted distinct from the engine's infix
before submission.
"""

from __future__ import annotations

import argparse
import faulthandler
import json
import math
import os
import re
import signal
import sys
import tempfile
import tomllib
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import nautilus_trader
from nautilus_trader.adapters.kraken import (
    KRAKEN,
    KRAKEN_VENUE,
    KrakenDataClientConfig,
    KrakenDataClientFactory,
    KrakenEnvironment,
    KrakenExecutionClientConfig,
    KrakenExecutionClientFactory,
    KrakenProductType,
)
from nautilus_trader.common import Environment, LogLevel
from nautilus_trader.config import FileWriterConfig, LiveExecutionEngineConfig, LoggerConfig
from nautilus_trader.live import LiveNode, LiveNodeBuilder, SubmissionRecoveryPolicy
from nautilus_trader.model import (
    AccountId,
    AccountType,
    ClientOrderId,
    InstrumentId,
    OrderSide,
    OrderStatus,
    TimeInForce,
    TraderId,
)
from nautilus_trader.trading import Strategy, StrategyConfig

# --------------------------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------------------------

# The pin this harness must bind to lives in `pyproject.toml` and moves on a nightly cadence.
# `pinned_nautilus_version` reads it there rather than restating it here: a hand-maintained copy of
# a daily-moving string is stale by default, and the whole point of the check is which build the
# attended pass measured.
PYPROJECT = Path(__file__).resolve().parents[2] / "pyproject.toml"
# `===` is PEP 440 arbitrary equality, and the pin must keep using it. The index publishes both
# `<version>` and `<version>+<build>` for the same wheel; `==<version>` matches the local-segment
# form as well and ORDERS IT ABOVE, so `==` silently resolves to a different artifact than the one
# written down -- and this run's whole deliverable is the exact string it bound to.
NAUTILUS_PIN = re.compile(r"^nautilus-trader\s*===\s*(?P<version>\S+)$")

# Spec 00039 probe 3: "the 10-asset EUR universe". The engine's basket has since grown two
# BTC-quoted legs (ETH/BTC, SOL/BTC); they are OFF by default so the probe-3 row stays directly
# comparable with the 2026-07-10 memo, and `--probe3-basket` adds them.
EUR_UNIVERSE = (
    "ADA/EUR",
    "AVAX/EUR",
    "BTC/EUR",
    "DOGE/EUR",
    "DOT/EUR",
    "ETH/EUR",
    "LINK/EUR",
    "LTC/EUR",
    "SOL/EUR",
    "XRP/EUR",
)
BTC_QUOTED_LEGS = ("ETH/BTC", "SOL/BTC")

# The legs Kraken spells two ways -- `AssetPairs` key `XXBTZEUR` against altname `XBTEUR`. A build
# without upstream #5034 (2.0.0rc6.dev20260918 and earlier) scanned its instrument cache by the key,
# looked an open order up by its altname and silently dropped the unresolved row, so its startup
# reconciliation could not see an order resting on one of these. The build this harness binds to
# carries #5034; the list stays for the preflight reminder about the production engine, whose running
# image may still predate it. Restated here rather than imported: this script must run when the
# repo's own code is what changed.
RECONCILE_BLIND_LEGS = ("BTC/EUR", "ETH/EUR", "XRP/EUR", "LTC/EUR", "ETH/BTC")

# The production engine's identity -- the source of the infix our ids must never carry.
ENGINE_TRADER_ID = "SHADOW-001"
ENGINE_ORDER_ID_INFIX = "-001-000-"

RECONCILIATION_LOOKBACK_MINS = 720

PROBE_TRADER_ID = "P6PROBE-901"
PROBE_TRADER_TAG = "901"
PROBE_ORDER_TAG = "P6V"
PROBE_ORDER_ID_INFIX = f"-{PROBE_TRADER_TAG}-{PROBE_ORDER_TAG}-"
# The node's own name, which nautilus prefixes its log components with (`P6PROBE-901.<name>`).
PROBE_NODE_NAME = "p6probe"
# The account the exec client reports under. The issuer half must be the venue -- the Cache indexes
# accounts by it, and every account read here goes through `portfolio.account(KRAKEN_VENUE)`. The
# numeric half is the probe's own 901, never the engine's 001, so nothing this harness records can
# be mistaken for the engine's view of the same Kraken account.
PROBE_ACCOUNT_ID = "KRAKEN-901"
# Where a run's PASS is written up, one file per version, named for the exact version string the
# interpreter reports. `cli/engine/order-semantics-verified.json` maps version -> doc and is the
# index; there is deliberately no second list to drift.
VERIFICATION_DOC_DIR = "docs/reference/adapter-verification/"

# The two variables carrying the trade credentials. Named here so the refusals can say WHICH is
# missing without ever touching a value.
API_KEY_VAR = "KRAKEN_SPOT_API_KEY"
API_SECRET_VAR = "KRAKEN_SPOT_API_SECRET"

# Hard ceilings. `--max-notional` may lower these; nothing raises them past ABSOLUTE_MAX.
DEFAULT_NOTIONAL_EUR = 10.0
DEFAULT_MAX_NOTIONAL_EUR = 15.0
ABSOLUTE_MAX_NOTIONAL_EUR = 50.0
DEFAULT_MAX_RUN_FILLED_EUR = 25.0

# Spec 00039 probe 4: resting orders ">= 25 % below/above market".
MIN_AWAY_FRACTION = 0.25
DEFAULT_AWAY_FRACTION = 0.30

VERDICT_PASS = "PASS"
VERDICT_FAIL = "FAIL"
VERDICT_REVIEW = "REVIEW"
VERDICT_DRY = "DRY-RUN"
VERDICT_SKIP = "SKIPPED"
VERDICT_GATED = "GATED"
VERDICT_REFUSED = "REFUSED"
VERDICT_ERROR = "ERROR"

TERMINAL_STATUSES = frozenset(
    {
        OrderStatus.DENIED,
        OrderStatus.REJECTED,
        OrderStatus.CANCELED,
        OrderStatus.EXPIRED,
        OrderStatus.VOIDED,
        OrderStatus.FILLED,
    },
)
# A status that says the venue has not answered yet. Waiting for "accepted or terminal" has to
# exclude these two explicitly, or the wait resolves on the local echo of our own submission.
PRE_VENUE_STATUSES = frozenset({OrderStatus.INITIALIZED, OrderStatus.SUBMITTED})

_P2 = "Reconciliation at node start"
_P2_EXPECTED = "Open orders + positions empty-or-actual, no spurious entries"
_P4A = "Spot post-only limit, resting"
_P4B = "Crossing post-only"
_P6 = "Post-run reconciliation"
_P6_EXPECTED = "No open orders/positions; balances reflect only probe 5"


class Refusal(Exception):
    """A pre-submit rail said no. Never clamp, never retry -- report and stop the probe."""


# --------------------------------------------------------------------------------------------
# Pure helpers (exercised by --selftest; no network, no venue, no credentials)
# --------------------------------------------------------------------------------------------


def pinned_nautilus_version(pyproject: Path) -> str:
    """The nautilus-trader version `pyproject.toml` pins, or a Refusal naming what is wrong with it."""
    try:
        parsed = tomllib.loads(pyproject.read_text())
    except OSError as exc:
        raise Refusal(f"cannot read the pin from {pyproject}: {exc}") from None
    except tomllib.TOMLDecodeError as exc:
        raise Refusal(f"{pyproject} is not valid TOML: {exc}") from None
    deps = parsed.get("project", {}).get("dependencies", [])
    entries = [str(d).strip() for d in deps if re.match(r"^nautilus-trader\b", str(d).strip())]
    if len(entries) != 1:
        raise Refusal(f"expected exactly one nautilus-trader dependency in {pyproject}, found {entries}")
    matched = NAUTILUS_PIN.match(entries[0])
    if not matched:
        raise Refusal(f"the nautilus-trader dependency must pin with `===`, found {entries[0]!r}")
    return matched.group("version")


def parse_probes(spec: str) -> set[int]:
    """`"1,2,3"` / `"all"` -> the selected probe numbers. Unknown numbers are an error, not a
    silent drop -- a typo'd `--probes 45` must not quietly run nothing."""
    spec = spec.strip().lower()
    if spec in ("all", "*"):
        return {1, 2, 3, 4, 5, 6}
    out: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if not part.isdigit():
            raise Refusal(f"--probes: {part!r} is not a probe number")
        n = int(part)
        if n not in (1, 2, 3, 4, 5, 6):
            raise Refusal(f"--probes: {n} is not one of probes 1-6")
        out.add(n)
    if not out:
        raise Refusal("--probes selected nothing")
    return out


def mint_client_order_id(stamp: str, seq: int) -> str:
    """`O-<YYYYMMDD>-<HHMMSS>-901-P6V-<seq>` -- nautilus's own client-order-id shape, with a
    trader tag and an order tag the production engine cannot emit."""
    return f"O-{stamp}-{PROBE_TRADER_TAG}-{PROBE_ORDER_TAG}-{seq}"


def assert_collision_free(coid: str, already_minted: set[str]) -> None:
    """Both halves matter: it must NOT look like the engine's, and it MUST look like ours --
    a refactor that silently reverted to nautilus's generator would fail the second check."""
    if ENGINE_ORDER_ID_INFIX in coid:
        raise Refusal(f"client order id {coid!r} carries the engine's infix {ENGINE_ORDER_ID_INFIX!r}")
    if PROBE_ORDER_ID_INFIX not in coid:
        raise Refusal(f"client order id {coid!r} does not carry the probe infix {PROBE_ORDER_ID_INFIX!r}")
    if coid in already_minted:
        raise Refusal(f"client order id {coid!r} was already minted in this run")


def resting_price(mid: float, away: float, side: str) -> float:
    """A price `away` fraction from `mid`, on the far side for the given order side."""
    if mid <= 0 or not math.isfinite(mid):
        raise Refusal(f"mid price {mid!r} is not a usable reference")
    if away < MIN_AWAY_FRACTION:
        raise Refusal(f"away fraction {away} is below the protocol's {MIN_AWAY_FRACTION}")
    if side == "BUY":
        return mid * (1.0 - away)
    if side == "SELL":
        return mid * (1.0 + away)
    raise Refusal(f"unknown side {side!r}")


def verify_away(price: float, mid: float, side: str, min_away: float = MIN_AWAY_FRACTION) -> float:
    """Re-measure the distance AFTER tick quantization. Quantizing a 30 % offset cannot realistically
    walk it under 25 %, but the protocol's number is a property of the SUBMITTED price, so it is
    asserted on the submitted price."""
    if mid <= 0:
        raise Refusal(f"mid price {mid!r} is not a usable reference")
    actual = (mid - price) / mid if side == "BUY" else (price - mid) / mid
    if actual < min_away:
        raise Refusal(
            f"quantized price {price} is only {actual:.4%} from mid {mid} -- the protocol requires "
            f">= {min_away:.0%}; refusing (never clamped)",
        )
    return actual


def crossing_price(ask: float, cross_fraction: float) -> float:
    """Probe 4b: a BUY price that genuinely crosses the ask. Priced only just through it, so an
    unexpected fill executes at the ask rather than at our (worse) limit."""
    if ask <= 0 or not math.isfinite(ask):
        raise Refusal(f"ask price {ask!r} is not a usable reference")
    if cross_fraction <= 0:
        raise Refusal("the crossing offset must be positive or the order does not cross")
    return ask * (1.0 + cross_fraction)


def require_eur_quote(instrument, label: str) -> None:
    """Every ceiling in this harness is denominated in EUR. On a non-EUR-quoted pair they would
    silently become quote-currency units -- `--notional 10` against ETH/BTC means TEN BITCOIN."""
    quote = str(instrument.quote_currency)
    if quote not in ("EUR", "ZEUR"):
        raise Refusal(
            f"{label}: {instrument.id} is quoted in {quote}, not EUR -- every notional ceiling in this "
            f"harness is denominated in EUR and would silently mean {quote} here",
        )


def check_notional(notional: float, max_notional: float, label: str) -> None:
    """The one rail that actually holds. REFUSES -- never clamps to the maximum."""
    if not math.isfinite(notional) or notional <= 0:
        raise Refusal(f"{label}: computed notional {notional!r} is not a positive number")
    if notional > max_notional:
        raise Refusal(
            f"{label}: computed notional EUR {notional:.4f} exceeds the ceiling EUR {max_notional:.2f} "
            f"-- refusing to submit (the harness never clamps a size down to fit)",
        )


def floor_to_increment(value: float, increment: float) -> float:
    """Exact base-10 floor, the way the engine's own `_floor_to_step` does it -- plain float
    division drifts by an ULP and a venue minimum is checked on the exact number."""
    if increment <= 0:
        raise Refusal(f"increment must be positive, got {increment}")
    dv = Decimal(str(value))
    di = Decimal(str(increment))
    return float((dv // di) * di)


def quote_age_secs(ts_event_ns: int, now_ns: int) -> float:
    return (now_ns - ts_event_ns) / 1e9


def check_quote(bid: float, ask: float, age: float, max_age: float) -> None:
    if not (math.isfinite(bid) and math.isfinite(ask)) or bid <= 0 or ask <= 0:
        raise Refusal(f"quote is unusable (bid={bid!r} ask={ask!r})")
    if ask < bid:
        raise Refusal(f"crossed quote (bid={bid} > ask={ask}) -- refusing to price against it")
    if age > max_age:
        raise Refusal(
            f"quote is {age:.2f}s old, older than the {max_age:.1f}s freshness bound -- refusing "
            f"to price an order against it (the protocol forbids guessing a price)",
        )
    if age < -2.0:
        raise Refusal(f"quote timestamp is {-age:.2f}s in the future -- clock skew; refusing")


def is_post_only_rejection(detail: str) -> bool:
    """True only when the venue rejected the order BECAUSE it would have crossed as post-only.

    `event_detail` emits the attribute NAME, so the bare substring "post_only" also matches an
    insufficient-funds rejection carrying `due_post_only=False`.
    """
    return "due_post_only=True" in detail or "POST_ONLY_REJECTED" in detail or "postWouldExecute" in detail


@dataclass
class LeftoverSplit:
    """What the Cache says about every client order id this harness handed to `submit_order`, plus
    the open orders on `--pair` that nothing claims."""

    closed: list[str] = field(default_factory=list)
    resting: list[str] = field(default_factory=list)
    unknown: list[str] = field(default_factory=list)
    # Not ours by any record, so never cancelled here -- but not provably somebody else's either.
    unclaimed: list[str] = field(default_factory=list)

    @property
    def outstanding(self) -> list[str]:
        """Everything that is not provably finished. `unknown` belongs here: an id the Cache has no
        record of was still handed to `submit_order`, so it may have reached the venue."""
        return self.resting + self.unknown


def classify_submitted(submitted: Iterable[str], lookup: Callable[[str], object | None]) -> LeftoverSplit:
    """Split the submitted client order ids by what the CACHE says about each one now.

    `lookup` is `cache.order(ClientOrderId(coid))`, and it is the only admissible source: the order
    object a caller keeps after `submit_order` never advances past `INITIALIZED`.
    """
    split = LeftoverSplit()
    for coid in submitted:
        order = lookup(coid)
        if order is None:
            split.unknown.append(coid)
        elif order.is_closed:
            split.closed.append(coid)
        else:
            split.resting.append(coid)
    return split


@dataclass
class OpenOrderSplit:
    """The Cache's open orders by whose they are.

    By venue order id, because that is the only id that comes back: the adapter sends a non-UUID
    client order id longer than Kraken's 18 characters as `O` plus its last 17, so the probe infix
    does survive on the wire, but the spot order read carries `client_order_id=None` and
    reconciliation names every order it adopts by its txid. A fresh `--probes 6` therefore sees an earlier run's leftover
    under its txid, and only that run's evidence file can say it was ours."""

    ours: list = field(default_factory=list)
    known: list = field(default_factory=list)
    unclaimed: list = field(default_factory=list)
    other: list = field(default_factory=list)
    known_absent: list[str] = field(default_factory=list)

    def labelled(self) -> list[tuple[str, object]]:
        return [(label, o) for label, orders in self._buckets() for o in orders]

    def counts(self) -> str:
        return ", ".join(f"{label} {len(orders)}" for label, orders in self._buckets())

    def _buckets(self) -> list[tuple[str, list]]:
        return [("ours", self.ours), ("known", self.known), ("unclaimed", self.unclaimed), ("other", self.other)]


def classify_open_orders(
    orders: Iterable,
    *,
    pair: str,
    submitted: set[str],
    ours_venue_ids: set[str],
    known_venue_ids: set[str],
) -> OpenOrderSplit:
    """`ours`: submitted by this invocation, or a txid an evidence file records for an earlier one.
    `known`: a txid the operator named with `--known-order`. The rest split on `pair`: this
    invocation's probe orders only go out on `--pair`, so an order there that nothing names is
    `unclaimed` -- it cannot be told from a leftover whose evidence file was never written -- and one
    elsewhere is `other`: not this invocation's, though an earlier run on another `--pair` that left
    no evidence file reads the same.
    `ours` is tested first, so naming a probe leftover with `--known-order` does not wave it through."""
    split = OpenOrderSplit()
    seen: set[str] = set()
    for o in orders:
        vid = "" if o.venue_order_id is None else str(o.venue_order_id)
        seen.add(vid)
        if str(o.client_order_id) in submitted or vid in ours_venue_ids:
            split.ours.append(o)
        elif vid in known_venue_ids:
            split.known.append(o)
        elif str(o.instrument_id) == pair:
            split.unclaimed.append(o)
        else:
            split.other.append(o)
    split.known_absent = sorted(known_venue_ids - seen)
    return split


def verdict_at_start(split: OpenOrderSplit, open_positions: int) -> str:
    """Probe 2. An order the operator named with `--known-order` is adjudicated already; any other
    open order, a position, or a named order that is not open is state a human reads first."""
    unnamed = split.ours or split.unclaimed or split.other
    return VERDICT_REVIEW if unnamed or open_positions or split.known_absent else VERDICT_PASS


def verdict_after_run(split: OpenOrderSplit, open_positions: int, anchored: bool) -> str:
    """Probe 6. An order of ours still open, or one on `--pair` that nothing claims, FAILs -- ahead
    of the anchor, because the Cache saw it open whether or not it speaks for the venue now."""
    if split.ours or split.unclaimed:
        return VERDICT_FAIL
    if split.other or open_positions or split.known_absent or not anchored:
        return VERDICT_REVIEW
    return VERDICT_PASS


def run_log_path(evidence_dir: str | Path, stamp: str) -> Path:
    """The run's file log, beside its evidence JSON. The logger appends `.log` to the stem."""
    return Path(evidence_dir) / f"probe-{stamp}.log"


# The adapter's WARN when the credentialed TradeVolume call fails and the listing takes the public
# fee schedule instead. The DEBUG nonce line counts the calls, and the exec client's `Loaded N Spot
# instruments` says its listing finished, which is what lets an absent WARN mean "no fallback" rather
# than "never got that far".
TRADEVOLUME_FALLBACK = "falling back to public rates"
_TRADEVOLUME_CALL = re.compile(r"Generated nonce \d+ for /0/private/TradeVolume")
_EXEC_LISTING_LOADED = re.compile(r"nautilus_kraken::execution::spot: Loaded \d+ Spot instruments")


def tradevolume_fallback(log_text: str) -> dict:
    """`fell_back` is True on any fallback WARN, False only once the exec client's listing is seen
    to finish without one, and None when the log cannot say."""
    lines = log_text.splitlines()
    warnings = [
        line[line.find("Failed to request") :] if "Failed to request" in line else line
        for line in lines
        if TRADEVOLUME_FALLBACK in line
    ]
    loaded = any(_EXEC_LISTING_LOADED.search(line) for line in lines)
    return {
        "fell_back": True if warnings else (False if loaded else None),
        "tradevolume_calls": sum(1 for line in lines if _TRADEVOLUME_CALL.search(line)),
        "exec_listing_loaded": loaded,
        "warnings": warnings,
    }


def read_tradevolume_fallback(log_path: Path, *, exec_client: bool) -> dict:
    if not exec_client:
        return {"log_file": str(log_path), "fell_back": None, "why": "no exec client (--no-exec), so no credentialed listing"}
    try:
        text = log_path.read_text(errors="replace")
    except OSError as exc:
        return {"log_file": str(log_path), "fell_back": None, "why": f"the run's log could not be read: {exc!r}"}
    return {"log_file": str(log_path), **tradevolume_fallback(text)}


def describe_tradevolume_fallback(fallback: dict) -> str:
    log = f"(log: {fallback['log_file']})"
    if fallback["fell_back"] is True:
        return (
            f"TradeVolume: the credentialed listing FELL BACK to public fee rates on {len(fallback['warnings'])} of "
            f"{fallback['tradevolume_calls']} call(s) -- {fallback['warnings'][0]} {log}"
        )
    if fallback["fell_back"] is False:
        if not fallback["tradevolume_calls"]:
            return f"TradeVolume: the credentialed listing finished without a TradeVolume call, so nothing fell back {log}"
        return f"TradeVolume: the account's fee rates answered all {fallback['tradevolume_calls']} call(s), no fallback {log}"
    why = fallback.get("why") or "the exec client's listing never finished"
    return f"TradeVolume: the log cannot say whether the listing fell back -- {why} {log}"


EVIDENCE_GLOB = "evidence-*.json"


def probe_venue_order_ids(evidence: dict) -> set[str]:
    """The txids one evidence file records for orders its run handed to `submit_order`."""
    submitted = set(evidence.get("submitted_client_order_ids") or [])
    return {
        str(e["venue_order_id"])
        for e in evidence.get("events") or []
        if e.get("venue_order_id") and e.get("client_order_id") in submitted
    }


def load_probe_venue_order_ids(evidence_dir: Path) -> tuple[set[str], list[str]]:
    """Every txid the evidence files in `evidence_dir` record, and a line per file that could not
    be read -- an order only that file records reads as unclaimed, so the operator is told."""
    ids: set[str] = set()
    unreadable: list[str] = []
    for path in sorted(evidence_dir.glob(EVIDENCE_GLOB)):
        try:
            ids |= probe_venue_order_ids(json.loads(path.read_text()))
        except (OSError, ValueError, TypeError, AttributeError, KeyError) as exc:
            unreadable.append(f"{path}: {exc!r}")
    return ids, unreadable


def render_table(results: list[ProbeResult]) -> str:
    """The deliverable: a GitHub-flavoured table whose rows paste straight into the memo's
    `## Probe results`. `|` inside a cell is escaped -- an unescaped one silently eats cells."""

    def cell(text: str) -> str:
        return str(text).replace("|", "\\|").replace("\n", " ")

    lines = [
        "| # | Probe | Expected | Observed | Verdict |",
        "| -- | -- | -- | -- | -- |",
    ]
    for r in results:
        lines.append(f"| {cell(r.label)} | {cell(r.name)} | {cell(r.expected)} | {cell(r.observed)} | {cell(r.verdict)} |")
    return "\n".join(lines)


# The two ways a node start fails at startup reconciliation, before any strategy runs, as the
# binding's RuntimeError spells them (upstream crates/live/src/node/mod.rs).
UNRESOLVED_POSITIONS = "Unresolved positions during startup reconciliation"
MASS_STATUS_FAILED = "Failed to get mass status"
_UNRESOLVED_ENTRY = re.compile(
    r"instrument=(?P<instrument>[^,]+), venue_position_id=.*?, venue_quantity=(?P<quantity>[^:]+): (?P<reason>[^;]+)"
)


@dataclass
class UnresolvedPosition:
    instrument: str
    quantity: str
    reason: str


def unresolved_positions(message: str) -> list[UnresolvedPosition] | None:
    """The positions a node refused to start over, or None when `message` is not that refusal.

    The entries are `; `-joined; one whose shape moved upstream is dropped rather than guessed at,
    and the caller then shows the whole message."""
    if UNRESOLVED_POSITIONS not in message:
        return None
    return [
        UnresolvedPosition(m["instrument"].strip(), m["quantity"].strip(), m["reason"].strip())
        for m in _UNRESOLVED_ENTRY.finditer(message)
    ]


def describe_open_order(order) -> str:
    """An open order the way it is adjudicated at Kraken: by its venue txid. No price -- the adapter
    reads a reconciled order's price from Kraken's average-price field, so a resting limit order
    reads 0.0 and would match nothing on the Open Orders page."""
    return f"txid {order.venue_order_id} {order.instrument_id} {order.side} {order.quantity}"


def event_detail(event) -> str:
    bits = []
    for attr in ("reason", "last_qty", "last_px", "commission", "due_post_only"):
        val = getattr(event, attr, None)
        if val is not None:
            bits.append(f"{attr}={val}")
    return " ".join(bits)


# --------------------------------------------------------------------------------------------
# The waiting primitive
# --------------------------------------------------------------------------------------------

# Every deadline this harness arms is a clock alert under this prefix, numbered. The names are
# distinct per wait so a late alert from an already-resolved wait is recognisable and ignored.
ALERT_PREFIX = "probe-wait-"


@dataclass
class _Wait:
    name: str
    predicate: Callable[[], bool]
    then: Callable[[bool], None]
    on_quote: bool


class Sequencer:
    """The harness's only way of waiting: a predicate, a deadline, and a continuation.

    A callback may not block, so nothing here sleeps or loops. `arm_alert(name, seconds)` and
    `cancel_alert(name)` are injected so the whole primitive is exercisable with no clock, no node
    and no venue.
    """

    def __init__(self, arm_alert: Callable[[str, float], None], cancel_alert: Callable[[str], None]) -> None:
        self._arm = arm_alert
        self._cancel = cancel_alert
        self._pending: _Wait | None = None
        self._seq = 0

    @property
    def pending_name(self) -> str | None:
        return self._pending.name if self._pending else None

    def until(
        self,
        predicate: Callable[[], bool],
        timeout_secs: float,
        then: Callable[[bool], None],
        *,
        on_quote: bool = False,
    ) -> None:
        if self._pending is not None:
            raise Refusal(f"a wait ({self._pending.name}) is already pending -- the sequence would fork")
        self._seq += 1
        name = f"{ALERT_PREFIX}{self._seq}"
        if predicate():
            then(True)
            return
        self._pending = _Wait(name=name, predicate=predicate, then=then, on_quote=on_quote)
        self._arm(name, timeout_secs)

    def after(self, seconds: float, then: Callable[[], None]) -> None:
        """A plain delay: a wait whose predicate can never hold, so only the deadline resolves it."""
        self.until(lambda: False, seconds, lambda _satisfied: then())

    def on_event(self, *, from_quote: bool = False) -> None:
        """Something happened that could have satisfied the pending wait. Quotes only reach a wait
        that asked for them -- probe 3's -- because quotes arrive in the hundreds and every other
        predicate is an order read."""
        wait = self._pending
        if wait is None or (from_quote and not wait.on_quote):
            return
        if not wait.predicate():
            return
        self._pending = None
        self._cancel(wait.name)
        wait.then(True)

    def on_alert(self, name: str) -> bool:
        """Resolve the deadline named `name`. Returns whether it was this sequencer's -- an alert
        from a wait that already resolved must never advance the sequence a second time."""
        wait = self._pending
        if wait is None or name != wait.name:
            return False
        self._pending = None
        wait.then(bool(wait.predicate()))
        return True


# --------------------------------------------------------------------------------------------
# Records
# --------------------------------------------------------------------------------------------


@dataclass
class ProbeResult:
    label: str
    name: str
    expected: str
    observed: str
    verdict: str


@dataclass
class PlannedOrder:
    probe: str
    instrument: str
    side: str
    order_type: str
    qty: str
    price: str | None
    post_only: bool
    reduce_only: bool
    time_in_force: str
    leverage: int | None
    client_order_id: str
    notional_eur: float
    reference: str

    def describe(self) -> str:
        return (
            f"{self.instrument} {self.side} {self.order_type} qty={self.qty} "
            f"price={self.price} post_only={self.post_only} reduce_only={self.reduce_only} "
            f"tif={self.time_in_force} leverage={self.leverage} "
            f"client_order_id={self.client_order_id} notional=EUR {self.notional_eur:.4f} "
            f"[{self.reference}]"
        )


@dataclass
class EventRecord:
    seq: int
    ts: str
    kind: str
    client_order_id: str | None
    venue_order_id: str | None
    detail: str


@dataclass
class RunState:
    results: list[ProbeResult] = field(default_factory=list)
    events: list[EventRecord] = field(default_factory=list)
    planned: list[PlannedOrder] = field(default_factory=list)
    minted: set[str] = field(default_factory=set)
    submitted: list[str] = field(default_factory=list)
    filled_notional_eur: float = 0.0
    notes: list[str] = field(default_factory=list)
    aborted_by: str | None = None
    # True once every selected probe step has run. It is the difference between "the sequence
    # finished and probe 5 closed its own position" and "the run ended somewhere in the middle" --
    # which is what decides whether a fill left an OPEN POSITION behind. A signal is only one of
    # the ways a run ends early; an exec client that dies takes the node down with no signal at all.
    sequence_complete: bool = False
    # What `classify_open_orders` reads besides the Cache: `--pair` as an instrument id, the txids
    # earlier runs' evidence files record, and the txids named with `--known-order`.
    pair: str = ""
    prior_venue_order_ids: set[str] = field(default_factory=set)
    known_venue_order_ids: set[str] = field(default_factory=set)


# --------------------------------------------------------------------------------------------
# The strategy: the probe sequence
# --------------------------------------------------------------------------------------------


def _probe_strategy_config() -> StrategyConfig:
    """The strategy's whole configuration: the probe's order-id tag, and nothing else.

    `external_order_instrument_ids` stays at its `None` default, so this strategy structurally never claims
    an order it did not submit.

    The tag is set rather than left unset so that even an id this harness did NOT mint carries the
    probe infix: `assert_collision_free` requires that infix, and with the tag in place the
    library's own generator produces one too."""
    return StrategyConfig(order_id_tag=PROBE_ORDER_TAG)


class ProbeStrategy(Strategy):
    """The six probes, as the callbacks of one strategy."""

    def __new__(cls, *args, **kwargs):
        """`Strategy` is a pyo3 class, so construction hands `__new__` this subclass's own
        arguments and the base rejects every one it does not know -- `state` among them. Swallowing
        them is what makes this class constructible at all, and passing the config here is what
        keeps `strategy_id` and `config` saying the same thing from construction onward."""
        return super().__new__(cls, _probe_strategy_config())

    def __init__(self, args, state: RunState) -> None:
        super().__init__(config=_probe_strategy_config())
        self.args = args
        self.state = state
        self.stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        self.pair_id = InstrumentId.from_str(f"{args.pair}.KRAKEN")
        self.subscribed: list[InstrumentId] = []
        self.first_quote_ns: dict[str, int] = {}
        self.subscribe_ns: int = 0
        self.teardown_done = False
        # Set the moment anything starts taking the node down. Stopping the node FLUSHES its
        # pending clock alerts -- measured: an interrupted run's settle alert fires during the
        # shutdown and would otherwise run the entire remaining sequence, submitting orders after
        # the operator pressed Ctrl-C.
        self._stopping = False
        self._seq = Sequencer(self._arm_alert, self._cancel_alert)
        self._coid_seq = 0
        self._steps: list[tuple[str, str, Callable[[], None]]] = []
        self._current: tuple[str, str] = ("-", "sequence")

    # -- clock plumbing ------------------------------------------------------------------

    def _arm_alert(self, name: str, seconds: float) -> None:
        self.clock.set_time_alert(name, self.clock.utc_now() + timedelta(seconds=max(0.05, seconds)))

    def _cancel_alert(self, name: str) -> None:
        self.clock.cancel_timer(name)

    # -- lifecycle -----------------------------------------------------------------------

    def on_start(self) -> None:
        # The harness's OWN signal handlers, installed here rather than before the run: the node
        # installs its own while starting, and the last writer wins. Theirs stops the node, which
        # is what lands the sweep in `on_stop`; ours exists so a SECOND interrupt cannot raise
        # KeyboardInterrupt into a library callback and abandon that sweep half-done.
        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                signal.signal(sig, self._on_signal)
            except ValueError, OSError:  # pragma: no cover - not the main thread, or no such signal
                pass
        self.subscribe_ns = self.clock.timestamp_ns()
        for iid in self.subscribed:
            try:
                self.subscribe_quotes(iid)
            except Exception as exc:  # noqa: BLE001 - a failed subscribe is probe-3 evidence
                self.log.error(f"subscribe_quotes({iid}) raised: {exc}")
        self._steps = self._build_steps()
        print(f"node ready: trader_id={self.trader_id}, run stamp {self.stamp}")
        print(f"\n== settling {self.args.settle:.0f}s (instrument load, reconciliation, first quotes) ==")
        self._seq.after(self.args.settle, self._advance)

    def _on_signal(self, signum, _frame) -> None:
        name = signal.Signals(signum).name
        self._stopping = True
        if self.state.aborted_by is not None:
            return  # a later interrupt: recorded once, and deliberately not acted on again
        self.state.aborted_by = name
        self.state.notes.append(f"run aborted by {name}")
        # A handler runs between bytecodes of whatever the interpreter was doing, so this print can
        # land inside another one -- which CPython answers with a reentrant-call RuntimeError. The
        # banner is worth having and an exception escaping into an interrupted callback is not, so
        # the write is the only thing that may fail here, and it fails silently.
        try:
            print(f"\n!! {name} received -- the node is stopping and the cancel-everything sweep runs on the way out.")
            print("!! Further interrupts are IGNORED so that sweep always completes; kill -9 from another")
            print("!! terminal only if you are prepared to cancel leftovers by hand at Kraken.")
        except RuntimeError:  # pragma: no cover - a print interrupted mid-write
            pass

    def on_stop(self) -> None:
        """The last point at which a cancel can still reach the venue. Reached on every stop --
        the sequence's own, a signal, or a node failure -- so it is where an interrupted run's
        orders are cancelled. It only ISSUES cancels: the post-stop window drains them, and the
        read that decides the exit code happens on the main thread once the node has stopped."""
        self._stopping = True
        if self.teardown_done:
            return
        try:
            outstanding = self._outstanding()
            if not outstanding:
                return
            print(f"\n!! stopping with {len(outstanding)} submitted order(s) not confirmed closed -- cancelling each now")
            for coid in outstanding:
                self._cancel(coid)
        except Exception as exc:  # noqa: BLE001 - nothing here may derail the node's shutdown
            print(f"!! the stop-time cancel sweep raised: {exc!r} -- CHECK KRAKEN OPEN ORDERS BY HAND")
            self.state.notes.append(f"the stop-time cancel sweep raised: {exc!r}")

    # -- the sequence --------------------------------------------------------------------

    def _build_steps(self) -> list[tuple[str, str, Callable[[], None]]]:
        """(label, name, step) for every selected probe, in protocol order. Probe 4's four
        sub-probes are separate steps so a refusal on one costs only its own row."""
        # The margin rows' name and the name the step reports its own failure under are the same
        # string by construction, so they cannot drift into two spellings of one probe.
        long_name = f"Margin long (leverage {self.args.leverage}), resting"
        short_name = f"Margin short (leverage {self.args.leverage}), resting"
        catalogue: dict[int, list[tuple[str, str, Callable[[], None]]]] = {
            1: [("1", "Auth + account read", self._probe1)],
            2: [("2", _P2, self._probe2)],
            3: [("3", "WS market data", self._probe3)],
            4: [
                ("4a", _P4A, lambda: self._resting("4a", _P4A, "BUY", None)),
                ("4b", _P4B, self._probe4b),
                ("4c", long_name, lambda: self._resting("4c", long_name, "BUY", self.args.leverage)),
                ("4d", short_name, lambda: self._resting("4d", short_name, "SELL", self.args.leverage)),
            ],
            5: [("5", "Real ~EUR 10 fill round-trip", self._probe5)],
            6: [("6", _P6, self._probe6)],
        }
        steps: list[tuple[str, str, Callable[[], None]]] = []
        for n in sorted(self.args.selected_probes):
            steps.extend(catalogue[n])
        return steps

    def _advance(self) -> None:
        """Run the next step, or tear down. Every step ends here, and a step that raises is
        recorded against its own row rather than stopping the sequence.

        Once the node is going down the sequence stops dead: a probe that ran during the shutdown
        would price against a quote feed that is closing, and -- with `--apply` -- would submit
        orders after the operator asked for the run to end."""
        if self._stopping:
            if self._steps:
                print(f"\n!! the node is stopping -- abandoning the {len(self._steps)} probe step(s) not yet run")
                self.state.notes.append(f"{len(self._steps)} probe step(s) were abandoned when the run stopped")
                self._steps = []
            return
        if not self._steps:
            self.state.sequence_complete = True
            self._begin_teardown()
            return
        label, name, step = self._steps.pop(0)
        self._current = (label, name)
        print(f"\n== probe {label} ==")
        try:
            step()
        except Refusal as exc:
            self.record(label, name, "-", f"REFUSED: {exc}", VERDICT_REFUSED)
            print("   (a refusal is a rail doing its job -- nothing was submitted for this probe)")
            self._advance()
        except Exception as exc:  # noqa: BLE001 - one probe's failure is a row, not the run
            self.record(label, name, "-", f"ERROR: {exc!r}", VERDICT_ERROR)
            self._advance()

    def _resume(self, fn: Callable[[], None]) -> None:
        """Run a continuation with the same per-row guard `_advance` gives a step. Continuations
        run inside library callbacks, where an escaping exception would abandon the sequence with
        orders live at the venue."""
        label, name = self._current
        try:
            fn()
        except Refusal as exc:
            self.record(label, name, "-", f"REFUSED: {exc}", VERDICT_REFUSED)
            self._advance()
        except Exception as exc:  # noqa: BLE001
            self.record(label, name, "-", f"ERROR: {exc!r}", VERDICT_ERROR)
            self._advance()

    # -- library callbacks ---------------------------------------------------------------

    def on_quote(self, tick) -> None:
        key = str(tick.instrument_id)
        if key not in self.first_quote_ns:
            self.first_quote_ns[key] = self.clock.timestamp_ns()
        self._resume(lambda: self._seq.on_event(from_quote=True))

    def on_order_event(self, event) -> None:
        self.state.events.append(
            EventRecord(
                seq=len(self.state.events) + 1,
                ts=datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                kind=type(event).__name__,
                client_order_id=str(getattr(event, "client_order_id", "") or "") or None,
                venue_order_id=str(getattr(event, "venue_order_id", "") or "") or None,
                detail=event_detail(event),
            ),
        )
        self._resume(self._seq.on_event)

    def on_time_event(self, event) -> None:
        self._resume(lambda: self._seq.on_alert(event.name))

    # -- order state: the Cache, never a held object -------------------------------------

    def order_of(self, coid: str):
        """The Cache's copy of an order, which is the only one that advances. `None` means the
        Cache has no record of that id at all."""
        return self.cache.order(ClientOrderId(coid))

    def status_of(self, coid: str) -> OrderStatus | None:
        order = self.order_of(coid)
        return None if order is None else order.status

    def status_name(self, coid: str) -> str:
        status = self.status_of(coid)
        return "NOT-IN-CACHE" if status is None else status.name

    def filled_of(self, coid: str) -> float:
        order = self.order_of(coid)
        return 0.0 if order is None else float(order.filled_qty)

    def is_closed(self, coid: str) -> bool:
        order = self.order_of(coid)
        return bool(order is not None and order.is_closed)

    def venue_id_of(self, coid: str) -> str:
        order = self.order_of(coid)
        return str(getattr(order, "venue_order_id", None)) if order is not None else "none"

    def _outstanding(self) -> list[str]:
        return classify_submitted(self.state.submitted, self.order_of).outstanding

    def _events_for(self, coid: str) -> list[str]:
        return [e.kind for e in self.state.events if e.client_order_id == coid]

    def _reason_for(self, coid: str) -> str:
        return next((e.detail for e in self.state.events if e.client_order_id == coid and e.detail), "")

    # -- reporting -----------------------------------------------------------------------

    def record(self, label: str, name: str, expected: str, observed: str, verdict: str) -> None:
        self.state.results.append(ProbeResult(label, name, expected, observed, verdict))
        print(f"  [{verdict:8s}] probe {label}: {observed}")

    # -- order plumbing ------------------------------------------------------------------

    def next_client_order_id(self) -> ClientOrderId:
        self._coid_seq += 1
        coid = mint_client_order_id(self.stamp, self._coid_seq)
        assert_collision_free(coid, self.state.minted)
        if self.cache.order(ClientOrderId(coid)) is not None:
            raise Refusal(f"client order id {coid} already exists in the cache -- refusing to reuse")
        self.state.minted.add(coid)
        return ClientOrderId(coid)

    def live_quote(self) -> tuple[float, float, float]:
        """(bid, ask, mid) from the latest cached quote, freshness-checked. Refuses rather than
        guesses -- spec requirement, and a stale mid is how a 25 %-away order becomes a fill."""
        tick = self.cache.quote(self.pair_id)
        if tick is None:
            raise Refusal(
                f"no quote for {self.pair_id} has arrived -- refusing to price probe orders "
                f"(the protocol forbids guessing a price)",
            )
        bid, ask = float(tick.bid_price), float(tick.ask_price)
        age = quote_age_secs(tick.ts_event, self.clock.timestamp_ns())
        check_quote(bid, ask, age, self.args.max_quote_age)
        return bid, ask, (bid + ask) / 2.0

    def plan_limit(
        self,
        *,
        probe: str,
        side: str,
        price_raw: float,
        notional_eur: float,
        post_only: bool,
        leverage: int | None,
        reference: str,
    ) -> tuple[PlannedOrder, object]:
        """Quantize, run every rail, and build the order object. Nothing is submitted here."""
        instrument = self.cache.instrument(self.pair_id)
        if instrument is None:
            raise Refusal(f"instrument {self.pair_id} is not loaded")
        require_eur_quote(instrument, probe)

        price = instrument.make_price(price_raw)
        price_f = float(price)
        if price_f <= 0:
            raise Refusal(f"{probe}: quantized price {price_f} is not positive")

        qty_raw = floor_to_increment(notional_eur / price_f, float(instrument.size_increment))
        qty = instrument.make_qty(qty_raw, round_down=True)
        qty_f = float(qty)
        if qty_f <= 0:
            raise Refusal(f"{probe}: quantized quantity is zero at price {price_f} -- raise --notional")

        min_qty = instrument.min_quantity
        if min_qty is not None and qty_f < float(min_qty):
            needed = float(min_qty) * price_f
            raise Refusal(
                f"{probe}: quantity {qty_f} is below the venue minimum {float(min_qty)} -- "
                f"refusing. Raise --notional to at least EUR {needed:.2f} (and --max-notional with it) "
                f"if that is what you intend.",
            )

        notional = qty_f * price_f
        check_notional(notional, self.args.max_notional, probe)

        coid = self.next_client_order_id()
        order = self.order_factory.limit(
            instrument_id=self.pair_id,
            order_side=OrderSide.BUY if side == "BUY" else OrderSide.SELL,
            quantity=qty,
            price=price,
            time_in_force=TimeInForce.GTC,
            post_only=post_only,
            reduce_only=False,
            client_order_id=coid,
        )
        assert_collision_free(str(order.client_order_id), set())
        planned = PlannedOrder(
            probe=probe,
            instrument=str(self.pair_id),
            side=side,
            order_type="LIMIT",
            qty=str(qty),
            price=str(price),
            post_only=post_only,
            reduce_only=False,
            time_in_force="GTC",
            leverage=leverage,
            client_order_id=str(order.client_order_id),
            notional_eur=notional,
            reference=reference,
        )
        self.state.planned.append(planned)
        return planned, order

    def plan_market(
        self,
        *,
        probe: str,
        side: str,
        qty_raw: float,
        ref_price: float,
        reference: str,
        count_against_run_total: bool = True,
    ) -> tuple[PlannedOrder, object]:
        instrument = self.cache.instrument(self.pair_id)
        if instrument is None:
            raise Refusal(f"instrument {self.pair_id} is not loaded")
        require_eur_quote(instrument, probe)
        qty = instrument.make_qty(floor_to_increment(qty_raw, float(instrument.size_increment)), round_down=True)
        qty_f = float(qty)
        if not count_against_run_total and qty_f < qty_raw:
            # A closing leg that got floored leaves dust on the books -- flat is the probe's whole
            # claim, so say so loudly rather than letting probe 6 discover it.
            self.state.notes.append(
                f"{probe}: the closing quantity was floored from {qty_raw} to {qty_f} "
                f"(lot step {float(instrument.size_increment)}) -- {qty_raw - qty_f} of dust will remain",
            )
        if qty_f <= 0:
            raise Refusal(f"{probe}: quantized quantity is zero -- raise --notional")
        min_qty = instrument.min_quantity
        if min_qty is not None and qty_f < float(min_qty):
            raise Refusal(
                f"{probe}: quantity {qty_f} is below the venue minimum {float(min_qty)} -- refusing "
                f"(raise --notional to about EUR {float(min_qty) * ref_price:.2f})",
            )
        notional = qty_f * ref_price
        # NEITHER ceiling applies to a POSITION-CLOSING order, and for the same reason: its size is
        # dictated by what actually filled, not by operator input. A ceiling that can refuse the leg
        # that gets us flat is not a safety rail, it is the way a probe leaves an open position
        # behind -- and a buy filling above its planned price is enough to push the closing sell
        # past a per-order ceiling the operator set just above --notional, which this harness's own
        # venue-minimum message advises them to do.
        if count_against_run_total:
            check_notional(notional, self.args.max_notional, probe)
            remaining = self.args.max_run_filled - self.state.filled_notional_eur
            if notional > remaining:
                raise Refusal(
                    f"{probe}: EUR {notional:.4f} would take this run's FILLED total past its "
                    f"EUR {self.args.max_run_filled:.2f} ceiling (EUR {self.state.filled_notional_eur:.4f} already filled)",
                )
        coid = self.next_client_order_id()
        order = self.order_factory.market(
            instrument_id=self.pair_id,
            order_side=OrderSide.BUY if side == "BUY" else OrderSide.SELL,
            quantity=qty,
            time_in_force=TimeInForce.GTC,
            reduce_only=False,
            client_order_id=coid,
        )
        planned = PlannedOrder(
            probe=probe,
            instrument=str(self.pair_id),
            side=side,
            order_type="MARKET",
            qty=str(qty),
            price=None,
            post_only=False,
            reduce_only=False,
            time_in_force="GTC",
            leverage=None,
            client_order_id=str(order.client_order_id),
            notional_eur=notional,
            reference=reference,
        )
        self.state.planned.append(planned)
        return planned, order

    def submit(self, order, leverage: int | None = None) -> str:
        """Hand the order to the library and keep only its id.

        The single choke point through which every probe order reaches the venue, and therefore
        where the stopping check belongs: commands issued from a stopped strategy still reach the
        execution engine, so nothing else would prevent a continuation resumed during the shutdown
        from opening a new position on the way out."""
        if self._stopping:
            raise Refusal("the node is stopping -- refusing to submit; an aborted run opens nothing further")
        coid = str(order.client_order_id)
        params = {"leverage": int(leverage)} if leverage is not None else None
        self.state.submitted.append(coid)
        self.submit_order(order, params=params)
        return coid

    def _cancel(self, coid: str) -> bool:
        """Cancel BY CLIENT ORDER ID -- never `cancel_all_orders`, which would reach the production
        engine's own resting orders on this same account."""
        try:
            self.cancel_order(ClientOrderId(coid))
            return True
        except Exception as exc:  # noqa: BLE001
            print(f"  !! cancel of {coid} raised: {exc!r}")
            return False

    def _await_closed(self, coid: str, then: Callable[[bool], None]) -> None:
        self._seq.until(lambda: self.is_closed(coid), self.args.order_timeout, then)

    # -- probe 1 -------------------------------------------------------------------------

    def _probe1(self) -> None:
        label, name = "1", "Auth + account read"
        expected = "AccountState via the exec client; the account's actual balances"
        if self.args.no_exec:
            self.record(label, name, expected, "skipped: --no-exec", VERDICT_SKIP)
            self._advance()
            return
        self._seq.until(
            lambda: self.portfolio.account(KRAKEN_VENUE) is not None,
            self.args.settle,
            lambda ok: self._probe1_read(ok, expected),
        )

    def _probe1_read(self, ok: bool, expected: str) -> None:
        label, name = "1", "Auth + account read"
        account = self.portfolio.account(KRAKEN_VENUE)
        if not ok or account is None:
            self.record(label, name, expected, "no AccountState arrived", VERDICT_FAIL)
            self._advance()
            return
        balances = {str(c): str(b.total) for c, b in account.balances().items()}
        observed = f"{account.account_type.name}-type account {account.id}; balances {balances}"
        print(f"      account_type={account.account_type.name} id={account.id}")
        print(f"      balances={balances}")
        # Whether these are wallet balances or TradeBalance-derived equity is the adapter's choice
        # and it is not readable from here, so this asks rather than tells: an earlier reading
        # restated as a fact would be validated by agreement and never re-checked.
        print("      note: under spot_account_type=MARGIN these may be TradeBalance-derived equity")
        print("            in margin_balance_asset rather than per-asset wallet balances. RECORD")
        print("            which; the Kraken UI or the raw Balance endpoint is the tie-breaker.")
        self.record(label, name, expected, observed, VERDICT_PASS)
        self._advance()

    # -- probe 2 -------------------------------------------------------------------------

    def _probe2(self) -> None:
        label, name, expected = "2", _P2, _P2_EXPECTED
        if self.args.no_exec:
            self.record(label, name, expected, "skipped: --no-exec", VERDICT_SKIP)
            self._advance()
            return
        # The same startup-reconciliation cache probe 6 reads, one probe earlier. On a build carrying
        # upstream #5034 that read is unscoped and resolves both spellings of a pair, and an open
        # order the listing cannot resolve fails the node's start rather than dropping out of the
        # list -- so a node that started holds every open order on the account here. Section 5.1 of
        # infra/runbooks/order-semantics-verification.md owns the by-eye read all the same.
        orders = self.cache.orders_open(venue=KRAKEN_VENUE)
        positions = self.cache.positions_open(venue=KRAKEN_VENUE)
        split = self._classify(orders)
        for bucket, o in split.labelled():
            print(f"      pre-existing open order: {describe_open_order(o)} [{bucket}]")
        if orders:
            print("      (no limit price above: the adapter's order read does not carry it -- read it at Kraken by txid)")
        for p in positions:
            print(f"      pre-existing open position: {p.instrument_id} {p.side} {p.quantity}")
        observed = f"open orders {len(orders)} ({split.counts()}), open positions {len(positions)}"
        verdict = verdict_at_start(split, len(positions))
        if split.ours or split.unclaimed or split.other or positions:
            observed += " -- PRE-EXISTING venue state, listed above; adjudicate before ordering"
            self.state.notes.append("probe 2 found pre-existing venue state; see the printed list")
        elif verdict == VERDICT_PASS:
            observed += " (every open order named with --known-order)" if orders else " (both empty)"
        if split.known_absent:
            observed += f"; named with --known-order but not open: {', '.join(split.known_absent)}"
            self.state.notes.append(
                f"--known-order {', '.join(split.known_absent)} is not open at the venue -- filled, cancelled or mistyped",
            )
        self.record(label, name, expected, observed, verdict)
        self._advance()

    # -- probe 3 -------------------------------------------------------------------------

    def _probe3(self) -> None:
        want = {str(i) for i in self.subscribed}
        expected = f"Quotes for all {len(want)} pairs within seconds; clean unsubscribe"
        self._seq.until(
            lambda: want.issubset(self.first_quote_ns.keys()),
            self.args.probe3_timeout,
            lambda _ok: self._probe3_read(want, expected),
            on_quote=True,
        )

    def _probe3_read(self, want: set[str], expected: str) -> None:
        label, name = "3", "WS market data"
        got = {k: (v - self.subscribe_ns) / 1e9 for k, v in self.first_quote_ns.items() if k in want}
        missing = sorted(want - set(got))
        slowest = max(got.values()) if got else float("nan")
        for k in sorted(got):
            print(f"      first quote {k:22s} at {got[k]:5.2f}s")
        clean = True
        for iid in list(self.subscribed):
            if iid == self.pair_id:
                continue  # probes 4/5 price against this one; it stays subscribed
            try:
                self.unsubscribe_quotes(iid)
            except Exception as exc:  # noqa: BLE001
                clean = False
                print(f"      !! unsubscribe {iid} raised: {exc!r}")
        instruments = len(self.cache.instruments(venue=KRAKEN_VENUE))
        if missing:
            observed = f"{len(got)}/{len(want)} pairs ticked within {self.args.probe3_timeout:.0f}s; missing {missing}"
            self.record(label, name, expected, observed, VERDICT_FAIL)
            self._advance()
            return
        observed = (
            f"first tick on all {len(want)} pairs by {slowest:.1f}s after subscribe; "
            f"{instruments} instruments loaded; unsubscribe {'clean' if clean else 'RAISED'}"
        )
        self.record(label, name, expected, observed, VERDICT_PASS if clean else VERDICT_REVIEW)
        self._advance()

    # -- probe 4a / 4c / 4d: accept, rest, cancel ----------------------------------------

    def _resting(self, label: str, name: str, side: str, leverage: int | None) -> None:
        expected = (
            "Accept -> rest -> cancel confirmed"
            if leverage is None
            else f"Accept with leverage {leverage} -> rest -> cancel confirmed"
        )
        bid, ask, mid = self.live_quote()
        raw = resting_price(mid, self.args.away, side)
        planned, order = self.plan_limit(
            probe=label,
            side=side,
            price_raw=raw,
            notional_eur=self.args.notional,
            post_only=True,
            leverage=leverage,
            reference=f"mid={mid:.8g} bid={bid:.8g} ask={ask:.8g} away={self.args.away:.2%}",
        )
        actual_away = verify_away(float(planned.price), mid, side)
        planned.reference += f" actual_away={actual_away:.2%}"
        print(f"      PLAN {planned.describe()}")
        if not self.args.apply:
            self.record(label, name, expected, f"DRY-RUN, would submit: {planned.describe()}", VERDICT_DRY)
            self._advance()
            return
        coid = self.submit(order, leverage=leverage)
        # "Accepted, or terminal" -- not "accepted" alone: a DENIED or REJECTED order resolves the
        # wait at once instead of burning the whole timeout on an answer that has already arrived.
        self._seq.until(
            lambda: self.status_of(coid) not in PRE_VENUE_STATUSES and self.status_of(coid) is not None,
            self.args.order_timeout,
            lambda ok: self._resting_answered(label, name, expected, coid, ok),
        )

    def _resting_answered(self, label: str, name: str, expected: str, coid: str, answered: bool) -> None:
        status = self.status_of(coid)
        if not answered or status != OrderStatus.ACCEPTED:
            observed = f"no rest: status={self.status_name(coid)} events={self._events_for(coid)}"
            if self.is_closed(coid):
                self.record(label, name, expected, observed, VERDICT_FAIL)
                self._advance()
                return
            self._cancel(coid)
            self._await_closed(coid, lambda _ok: self._resting_gave_up(label, name, expected, coid, observed))
            return
        print(f"      accepted at the venue as {self.venue_id_of(coid)}")
        self._cancel(coid)
        self._await_closed(coid, lambda ok: self._resting_cancelled(label, name, expected, coid, ok))

    def _resting_gave_up(self, label: str, name: str, expected: str, coid: str, observed: str) -> None:
        self.record(label, name, expected, f"{observed}; then cancelled -> {self.status_name(coid)}", VERDICT_FAIL)
        self._advance()

    def _resting_cancelled(self, label: str, name: str, expected: str, coid: str, cancelled: bool) -> None:
        filled = self.filled_of(coid)
        if filled:
            self.state.notes.append(f"{label}: UNEXPECTED FILL of {filled} -- a reportable finding (probe 4)")
        observed = (
            f"accepted ({self.venue_id_of(coid)}), rested, cancel {'confirmed' if cancelled else 'NOT confirmed'}; "
            f"status={self.status_name(coid)}; filled_qty={filled}"
        )
        verdict = VERDICT_PASS if (cancelled and filled == 0.0 and self.status_of(coid) == OrderStatus.CANCELED) else VERDICT_FAIL
        self.record(label, name, expected, observed, verdict)
        self._advance()

    # -- probe 4b: the crossing post-only ------------------------------------------------

    def _probe4b(self) -> None:
        label, name = "4b", "Crossing post-only"
        # The requirement is post-only protection with no fill. WHICH terminal event the adapter
        # surfaces that as -- OrderCanceled or a post-only OrderRejected -- is an adapter mapping
        # this run OBSERVES; the verdict logic below accepts either.
        expected = (
            "Venue post-only protection, no fill; RECORD which terminal event it arrives as "
            "(OrderCanceled or a post-only OrderRejected -- either passes)"
        )
        bid, ask, mid = self.live_quote()
        raw = crossing_price(ask, self.args.cross)
        planned, order = self.plan_limit(
            probe=label,
            side="BUY",
            price_raw=raw,
            notional_eur=self.args.notional,
            post_only=True,
            leverage=None,
            reference=f"bid={bid:.8g} ask={ask:.8g} cross=+{self.args.cross:.4%} (crosses the ask)",
        )
        if float(planned.price) <= ask:
            raise Refusal(f"{label}: quantized price {planned.price} does not cross the ask {ask} -- refusing")
        print(f"      PLAN {planned.describe()}")
        if not self.args.apply:
            self.record(label, name, expected, f"DRY-RUN, would submit: {planned.describe()}", VERDICT_DRY)
            self._advance()
            return
        coid = self.submit(order)
        # A protected post-only ends terminal on its own. If it instead RESTS, it did not cross:
        # a protocol artifact (the quote moved), not an adapter failure -- and it must be cancelled.
        self._seq.until(
            lambda: self.status_of(coid) in TERMINAL_STATUSES,
            self.args.order_timeout,
            lambda ok: self._probe4b_answered(expected, coid, ok),
        )

    def _probe4b_answered(self, expected: str, coid: str, terminal: bool) -> None:
        label, name = "4b", "Crossing post-only"
        filled = self.filled_of(coid)
        if not terminal:
            self._cancel(coid)
            self._await_closed(coid, lambda ok: self._probe4b_rested(expected, coid, ok, filled))
            return
        kinds = self._events_for(coid)
        observed = f"status={self.status_name(coid)} via {kinds}; filled_qty={filled}"
        reason = self._reason_for(coid)
        if reason:
            observed += f"; {reason}"
        if filled:
            observed += " -- UNEXPECTED FILL"
            self.state.notes.append(f"{label}: post-only protection did NOT hold; filled {filled}")
        # What this probe verifies is that KRAKEN protected a crossing post-only. DENIED is a LOCAL
        # refusal the venue never saw, and a REJECTED for insufficient funds says nothing about
        # post-only -- both used to record as a passed verification.
        status = self.status_of(coid)
        if status == OrderStatus.DENIED:
            verdict = VERDICT_ERROR
            observed += " -- DENIED locally; the venue never saw it, so post-only was never exercised"
        elif filled != 0.0:
            verdict = VERDICT_FAIL
        elif status == OrderStatus.CANCELED:
            verdict = VERDICT_PASS
        elif status == OrderStatus.REJECTED and is_post_only_rejection(reason):
            verdict = VERDICT_PASS
        elif status == OrderStatus.REJECTED:
            verdict = VERDICT_FAIL
            observed += " -- REJECTED for a reason other than post-only; protection was not exercised"
        else:
            verdict = VERDICT_FAIL
        self.record(label, name, expected, observed, verdict)
        self._advance()

    def _probe4b_rested(self, expected: str, coid: str, cancelled: bool, filled_when_resting: float) -> None:
        label, name = "4b", "Crossing post-only"
        filled = max(filled_when_resting, self.filled_of(coid))
        if filled:
            # It rested AND filled, so it did cross and post-only did not protect it. That is
            # the defect this probe exists to catch -- never the benign quote-moved artifact.
            self.state.notes.append(f"{label}: post-only protection did NOT hold; filled {filled} while resting")
            self.record(
                label,
                name,
                expected,
                f"order RESTED and FILLED {filled} (status={self.status_name(coid)}) -- post-only did NOT protect it; "
                f"cancel {'confirmed' if cancelled else 'NOT confirmed'}",
                VERDICT_FAIL,
            )
            self._advance()
            return
        observed = (
            f"order RESTED instead of being protected (status={self.status_name(coid)}) -- the quote moved "
            f"between pricing and submission, so it never crossed; cancel "
            f"{'confirmed' if cancelled else 'NOT confirmed'}. Protocol artifact: re-run 4b."
        )
        self.record(label, name, expected, observed, VERDICT_REVIEW)
        self._advance()

    # -- probe 5: the round trip ---------------------------------------------------------

    def _probe5(self) -> None:
        label, name = "5", "Real ~EUR 10 fill round-trip"
        expected = "Submit -> fill -> reconcile -> close -> flat"
        # Plan BEFORE the gates so a dry run SHOWS the order that would spend money.
        bid, ask, mid = self.live_quote()
        planned, buy = self.plan_market(
            probe=f"{label}-buy",
            side="BUY",
            qty_raw=self.args.notional / ask,
            ref_price=ask,
            reference=f"ask={ask:.8g} target notional EUR {self.args.notional:.2f}",
        )
        print(f"      PLAN {planned.describe()}")
        if not self.args.probe5:
            self.record(
                label,
                name,
                expected,
                f"not run: --probe5 was not given (money gate); would have submitted: {planned.describe()}",
                VERDICT_GATED,
            )
            self._advance()
            return
        if not self.args.apply:
            # Backstop, not a reachable state: preflight refuses --probe5 without --apply, so a dry
            # run reaches the GATED branch above. Kept so probe 5 still cannot submit if that
            # preflight rail is ever relaxed.
            self.record(
                label,
                name,
                expected,
                f"DRY-RUN, would submit: {planned.describe()} then sell the filled qty back",
                VERDICT_DRY,
            )
            self._advance()
            return

        print("      >>> THIS SPENDS MONEY <<<")
        coid = self.submit(buy)
        self._seq.until(
            lambda: self.status_of(coid) in TERMINAL_STATUSES,
            self.args.fill_timeout,
            lambda ok: self._probe5_bought(expected, coid, ok),
        )

    def _probe5_bought(self, expected: str, buy_coid: str, terminal: bool) -> None:
        label, name = "5", "Real ~EUR 10 fill round-trip"
        if not terminal or self.status_of(buy_coid) != OrderStatus.FILLED:
            observed = (
                f"buy did not fill within {self.args.fill_timeout:.0f}s: status={self.status_name(buy_coid)}, "
                f"filled_qty={self.filled_of(buy_coid)}"
            )
            if not self.is_closed(buy_coid):
                self._cancel(buy_coid)
            if self.filled_of(buy_coid) > 0:
                self.state.notes.append(
                    f"{label}: PARTIAL BUY of {self.filled_of(buy_coid)} left on the books -- sell it by hand",
                )
                observed += " -- PARTIAL POSITION LEFT; see the manual-cleanup block"
            self.record(label, name, expected, observed, VERDICT_FAIL)
            self._advance()
            return

        buy_order = self.order_of(buy_coid)
        bought_qty = float(buy_order.filled_qty)
        buy_px = float(buy_order.avg_px)
        self.state.filled_notional_eur += bought_qty * buy_px
        print(f"      BUY filled {bought_qty} @ {buy_px} (EUR {bought_qty * buy_px:.5f}); commissions={buy_order.commissions()}")

        positions = self.cache.positions_open(venue=KRAKEN_VENUE)
        account = self.portfolio.account(KRAKEN_VENUE)
        post_buy_balances = {str(c): str(b.total) for c, b in account.balances().items()} if account else {}
        print(f"      post-buy: positions open in this node's Cache={len(positions)}, Cache account balances={post_buy_balances}")
        print("      note: both are this node's Cache, not Kraken's -- a spot lot is never an OpenPositions row.")

        try:
            planned_sell, sell = self.plan_market(
                probe=f"{label}-sell",
                side="SELL",
                qty_raw=bought_qty,
                ref_price=buy_px,
                reference=f"closing the {bought_qty} bought at {buy_px}",
                count_against_run_total=False,
            )
        except Refusal as exc:
            # The buy already filled, so refusing the close strands a real position. This must never
            # reach the generic REFUSED handler, whose message says nothing was submitted.
            self.state.notes.append(
                f"{label}: flatten {self.args.pair} by hand at Kraken -- {bought_qty} is still held",
            )
            self.record(
                label,
                name,
                expected,
                f"BUY filled {bought_qty} @ {buy_px} but the closing SELL could not be planned ({exc}) -- POSITION LEFT OPEN",
                VERDICT_FAIL,
            )
            self._advance()
            return
        print(f"      PLAN {planned_sell.describe()}")
        sell_coid = self.submit(sell)
        self._seq.until(
            lambda: self.status_of(sell_coid) in TERMINAL_STATUSES,
            self.args.fill_timeout,
            lambda ok: self._probe5_sold(expected, buy_coid, sell_coid, bought_qty, buy_px, ok),
        )

    def _probe5_sold(
        self,
        expected: str,
        buy_coid: str,
        sell_coid: str,
        bought_qty: float,
        buy_px: float,
        terminal: bool,
    ) -> None:
        label, name = "5", "Real ~EUR 10 fill round-trip"
        if not terminal or self.status_of(sell_coid) != OrderStatus.FILLED:
            observed = (
                f"BUY filled {bought_qty} @ {buy_px} but the closing SELL did not fill "
                f"(status={self.status_name(sell_coid)}, filled={self.filled_of(sell_coid)}) -- POSITION LEFT OPEN"
            )
            self.state.notes.append(f"{label}: closing sell incomplete -- flatten {self.args.pair} by hand at Kraken")
            self.record(label, name, expected, observed, VERDICT_FAIL)
            self._advance()
            return
        buy_order = self.order_of(buy_coid)
        sell_order = self.order_of(sell_coid)
        sell_px = float(sell_order.avg_px)
        self.state.filled_notional_eur += float(sell_order.filled_qty) * sell_px
        gross = (sell_px - buy_px) * bought_qty
        observed = (
            f"market buy {bought_qty} @ {buy_px} filled ({buy_order.venue_order_id}); "
            f"market sell @ {sell_px} filled ({sell_order.venue_order_id}); flat; "
            f"gross spread P&L EUR {gross:+.5f}; commissions buy={buy_order.commissions()} sell={sell_order.commissions()}"
        )
        self.record(label, name, expected, observed, VERDICT_PASS)
        self._advance()

    # -- probe 6 -------------------------------------------------------------------------

    def _probe6(self) -> None:
        label, name, expected = "6", _P6, _P6_EXPECTED
        if self.args.no_exec:
            self.record(label, name, expected, "skipped: --no-exec", VERDICT_SKIP)
            self._advance()
            return
        venue_anchored = self._venue_anchored()
        orders = self.cache.orders_open(venue=KRAKEN_VENUE)
        positions = self.cache.positions_open(venue=KRAKEN_VENUE)
        split = self._classify(orders)
        account = self.portfolio.account(KRAKEN_VENUE)
        balances = {str(c): str(b.total) for c, b in account.balances().items()} if account else {}
        for bucket, o in split.labelled():
            print(f"      open order: {describe_open_order(o)} status={o.status.name} [{bucket}]")
        for p in positions:
            print(f"      open position: {p.instrument_id} {p.side} {p.quantity}")
        anchor = (
            "startup reconciliation, nothing submitted since"
            if venue_anchored
            else "NOT re-read -- this run submitted after its only venue read"
        )
        observed = (
            f"venue re-read ({anchor}): open orders {len(orders)} ({split.counts()}), "
            f"open positions {len(positions)}; balances {balances}"
        )
        if split.known_absent:
            observed += f"; named with --known-order but not open: {', '.join(split.known_absent)}"
        verdict = verdict_after_run(split, len(positions), venue_anchored)
        if not venue_anchored:
            # The venue was last asked before this run placed anything, so "nothing is open" is
            # this process's cache talking. Never a PASS -- that is "we failed to ask" wearing a
            # clean answer.
            self.state.notes.append(
                "probe 6: this row reads the cache, whose venue read predates this run's orders -- "
                "run `--probes 6` as a SEPARATE invocation and read THAT row for the verdict",
            )
        if split.ours:
            self.state.notes.append(f"probe 6: {len(split.ours)} of OUR orders are still open -- cancel them by hand")
        if split.unclaimed:
            self.state.notes.append(
                f"probe 6: {len(split.unclaimed)} open order(s) on {self.pair_id} that neither an evidence file nor "
                f"--known-order names -- cancel at Kraken, or re-run naming yours with --known-order",
            )
        if split.other or positions:
            self.state.notes.append("probe 6: venue state that is not ours is open -- adjudicate before signing off")
        if split.known_absent:
            self.state.notes.append(
                f"probe 6: --known-order {', '.join(split.known_absent)} is not open at the venue -- filled, cancelled or mistyped",
            )
        self.record(label, name, expected, observed, verdict)
        self._advance()

    def _classify(self, orders) -> OpenOrderSplit:
        return classify_open_orders(
            orders,
            pair=str(self.pair_id),
            submitted=set(self.state.submitted),
            ours_venue_ids=self.state.prior_venue_order_ids,
            known_venue_ids=self.state.known_venue_order_ids,
        )

    def _venue_anchored(self) -> bool:
        """Whether probe 6's cache read still stands for VENUE truth.

        The node's start is the only thing that asks the venue what is open for the whole account:
        startup reconciliation requests open orders and positions and populates the cache from the
        answer. The library exposes no way to ask that again -- the node hands out no execution
        engine -- so an invocation that submitted orders AFTER its start is reading a cache whose
        venue answer predates them. Such a run cannot report a clean venue; a separate `--probes 6`
        invocation, which submits nothing, can.

        `state.submitted` is the test: it holds exactly the ids handed to `submit_order`, which is
        the conservative set -- an order whose submission raised is still counted as possibly
        having reached the venue."""
        if self.state.submitted:
            print("      !! this invocation submitted orders after its only venue read, so what follows is")
            print("      !! the CACHE. Run `--probes 6` as a SEPARATE invocation for a true venue read.")
            return False
        return True

    # -- teardown ------------------------------------------------------------------------

    def _begin_teardown(self) -> None:
        """Cancel everything this harness submitted that the Cache does not report closed, then
        wait for the cancels to confirm while the clients are still connected.

        Nothing here may raise past this frame: an exception escaping the teardown would leave the
        node running with orders live and no sequence left to stop it, so every failure ends at
        `_finish_teardown`, which stops the node."""
        try:
            outstanding = self._outstanding()
            if not outstanding:
                self._finish_teardown(True)
                return
            print("\n-- teardown: cancelling orders this harness placed --")
            for coid in outstanding:
                print(f"   cancelling {coid} (status={self.status_name(coid)})")
                self._cancel(coid)
            self._seq.until(lambda: not self._outstanding(), self.args.order_timeout, self._finish_teardown)
        except Exception as exc:  # noqa: BLE001
            print(f"!! teardown itself raised: {exc!r}")
            self.state.notes.append(f"teardown raised: {exc!r} -- check the venue by hand")
            self._finish_teardown(False)

    def _finish_teardown(self, clean: bool) -> None:
        try:
            if not clean:
                for coid in self._outstanding():
                    print(f"   !! STILL OPEN after cancel: {coid} status={self.status_name(coid)}")
        except Exception as exc:  # noqa: BLE001
            print(f"!! reading the leftovers raised: {exc!r}")
        self.teardown_done = clean
        self.shutdown_system("probe sequence complete")


# --------------------------------------------------------------------------------------------
# Node assembly
# --------------------------------------------------------------------------------------------


def exec_client_config() -> KrakenExecutionClientConfig:
    """The exec client, in the production engine's own shape: MARGIN spot account reporting in
    ZEUR, under this harness's own account id. Both currency fields read ZEUR because that is
    the `quote_currency.code` every EUR pair carries -- "EUR" would match nothing.

    The credentials are never stored on a harness object, and the refusal below names the
    VARIABLES, never their contents."""
    api_key = os.environ.get(API_KEY_VAR, "")
    api_secret = os.environ.get(API_SECRET_VAR, "")
    missing = [name for name, value in ((API_KEY_VAR, api_key), (API_SECRET_VAR, api_secret)) if not value]
    if missing:
        raise Refusal(f"{' and '.join(missing)} not set in the environment; refusing to build an exec client")
    return KrakenExecutionClientConfig(
        account_id=AccountId(PROBE_ACCOUNT_ID),
        # Stated rather than inherited, as the engine states them: these two select WHICH Kraken
        # venue is reached, and a run that verified a different one verifies nothing.
        product_type=KrakenProductType.SPOT,
        environment=KrakenEnvironment.LIVE,
        api_key=api_key,
        api_secret=api_secret,
        spot_account_type=AccountType.MARGIN,
        margin_balance_asset="ZEUR",
        spot_positions_quote_currency="ZEUR",
        # Explicit, not inherited: the library default is True, which would move order submission
        # from REST to WebSocket. The engine submits over REST, and a probe run that verified a
        # different transport from the one production uses verifies nothing.
        use_ws_trade=False,
    )


def logger_config(args, stamp: str) -> LoggerConfig:
    """The terminal at `--log-level`, and every run's log at `--file-log-level` into `--evidence-dir` beside its
    evidence JSON -- the TradeVolume fallback WARN is read back out of that file, not scrollback."""
    return LoggerConfig(
        stdout_level=LogLevel(args.log_level),
        fileout_level=LogLevel(args.file_log_level),
        file_config=FileWriterConfig(directory=str(args.evidence_dir), file_name=run_log_path(args.evidence_dir, stamp).stem),
    )


def build_node(args, strategy: ProbeStrategy) -> LiveNode:
    """The assembled node, with the probe strategy attached.

    The adapter loads the venue's instrument universe itself on connect, so nothing here selects
    it. `filter_unclaimed_external_orders=False` keeps venue-tagged unclaimed orders in the cache,
    which is what lets probe 6 see state this harness did not place. `reconciliation_lookback_mins`
    is the engine's, so the start reads the engine's window, not the account's whole history, and
    `submission_recovery_policy` is the engine's, so the pass verifies the timeout events it runs.

    `delay_post_stop_secs` is the window in which a cancel issued from `on_stop` can still reach
    the venue, so it is sized to the same timeout the sequence gives a cancel to confirm."""
    builder: LiveNodeBuilder = (
        LiveNode.builder(name=PROBE_NODE_NAME, trader_id=TraderId(PROBE_TRADER_ID), environment=Environment.LIVE)
        .with_logging(logger_config(args, strategy.stamp))
        .with_exec_engine_config(
            LiveExecutionEngineConfig(
                reconciliation=True,
                filter_unclaimed_external_orders=False,
                reconciliation_lookback_mins=RECONCILIATION_LOOKBACK_MINS,
                submission_recovery_policy=SubmissionRecoveryPolicy.RESOLVE_LOCALLY,
            )
        )
        .with_timeout_connection_secs(int(args.connect_timeout))
        .with_delay_post_stop_secs(int(max(10.0, args.order_timeout)))
        .add_data_client(
            name=KRAKEN,
            factory=KrakenDataClientFactory(),
            config=KrakenDataClientConfig(product_type=KrakenProductType.SPOT, environment=KrakenEnvironment.LIVE),
        )
    )
    if not args.no_exec:
        builder = builder.add_exec_client(name=KRAKEN, factory=KrakenExecutionClientFactory(), config=exec_client_config())
    node = builder.build()
    symbols = list(EUR_UNIVERSE) + (list(BTC_QUOTED_LEGS) if args.probe3_basket else [])
    strategy.subscribed = [InstrumentId.from_str(f"{s}.KRAKEN") for s in symbols]
    if strategy.pair_id not in strategy.subscribed:
        strategy.subscribed.append(strategy.pair_id)
    node.add_strategy(strategy)
    return node


# --------------------------------------------------------------------------------------------
# Selftest (no network, no venue, no credentials)
# --------------------------------------------------------------------------------------------


def selftest() -> int:
    failures: list[str] = []
    ran: list[str] = []

    def check(name: str, fn) -> None:
        """Every outcome is a line and a verdict. `Exception` and not `AssertionError`, because a
        check that raises something else is still a failed check -- and a traceback out of the
        selftest is the one report the operator cannot act on."""
        ran.append(name)
        try:
            fn()
            print(f"  ok   {name}")
        except Exception as exc:  # noqa: BLE001
            failures.append(f"{name}: {exc}")
            print(f"  FAIL {name}: {exc}")

    def refuses(fn) -> str:
        try:
            fn()
        except Refusal as exc:
            return str(exc)
        raise AssertionError("expected a Refusal, none raised")

    # --- true positives: the healthy, production-shaped inputs MUST pass -------------------
    check("parse_probes selects", lambda: _eq(parse_probes("1,2,3"), {1, 2, 3}))
    check("parse_probes all", lambda: _eq(parse_probes("all"), {1, 2, 3, 4, 5, 6}))
    check("mint shape", lambda: _eq(mint_client_order_id("20260823-120000", 3), "O-20260823-120000-901-P6V-3"))
    check(
        "mint is collision-free",
        lambda: assert_collision_free(mint_client_order_id("20260823-120000", 1), set()),
    )
    check("resting buy 30% below", lambda: _close(resting_price(100.0, 0.30, "BUY"), 70.0))
    check("resting sell 30% above", lambda: _close(resting_price(100.0, 0.30, "SELL"), 130.0))
    check("verify_away passes at 30%", lambda: _close(verify_away(70.0, 100.0, "BUY"), 0.30))
    check("crossing price is above ask", lambda: _true(crossing_price(100.0, 0.0005) > 100.0))
    check("healthy notional passes", lambda: check_notional(10.0, 15.0, "t"))
    check("fresh quote passes", lambda: check_quote(100.0, 100.2, 0.4, 10.0))
    check("floor_to_increment is exact", lambda: _eq(floor_to_increment(0.1234567, 0.0001), 0.1234))
    check(
        "table renders and escapes pipes",
        lambda: _true("\\|" in render_table([ProbeResult("1", "n", "e", "a|b", "PASS")])),
    )
    check("the pin is readable from this tree", lambda: _true(bool(pinned_nautilus_version(PYPROJECT))))
    check(
        "an arbitrary-equality pin is read exactly",
        lambda: _eq(_pin_from(_pyproject_text('"nautilus-trader===2.0.0rc4.dev20260825"')), "2.0.0rc4.dev20260825"),
    )

    # --- the rails must BITE on the defect each one names ---------------------------------
    check(
        "engine-prefixed id is refused",
        lambda: _true("engine's infix" in refuses(lambda: assert_collision_free("O-20260823-120000-001-000-1", set()))),
    )
    check(
        "foreign-shaped id is refused",
        lambda: _true("probe infix" in refuses(lambda: assert_collision_free("O-20260823-120000-777-ZZZ-1", set()))),
    )
    check(
        "re-minted id is refused",
        lambda: _true(
            "already minted"
            in refuses(lambda: assert_collision_free("O-20260823-120000-901-P6V-1", {"O-20260823-120000-901-P6V-1"}))
        ),
    )
    check(
        "over-size notional is refused",
        lambda: _true("exceeds the ceiling" in refuses(lambda: check_notional(15.01, 15.0, "t"))),
    )
    check("zero notional is refused", lambda: _true("positive number" in refuses(lambda: check_notional(0.0, 15.0, "t"))))
    check("under-25% away is refused", lambda: _true("below the protocol" in refuses(lambda: resting_price(100.0, 0.24, "BUY"))))
    check(
        "quantized-too-close price is refused",
        lambda: _true("refusing (never clamped)" in refuses(lambda: verify_away(80.0, 100.0, "BUY"))),
    )
    check("stale quote is refused", lambda: _true("freshness bound" in refuses(lambda: check_quote(100.0, 100.2, 30.0, 10.0))))
    check("crossed quote is refused", lambda: _true("crossed quote" in refuses(lambda: check_quote(101.0, 100.0, 0.1, 10.0))))
    check("future-dated quote is refused", lambda: _true("clock skew" in refuses(lambda: check_quote(100.0, 100.2, -5.0, 10.0))))
    check("non-crossing offset is refused", lambda: _true("does not cross" in refuses(lambda: crossing_price(100.0, 0.0))))
    check("bad probe number is refused", lambda: _true("probes 1-6" in refuses(lambda: parse_probes("7"))))
    check(
        "insufficient-funds rejection is NOT read as post-only",
        lambda: _true(not is_post_only_rejection("reason=EGeneral:Insufficient funds due_post_only=False")),
    )
    check(
        "a real post-only rejection IS recognised",
        lambda: _true(is_post_only_rejection("reason=EOrder:Post only order due_post_only=True")),
    )
    check(
        "non-EUR quote is refused",
        lambda: _true("not EUR" in refuses(lambda: require_eur_quote(_Instrument("BTC", "ETH/BTC"), "t"))),
    )
    check("non-numeric probe is refused", lambda: _true("not a probe number" in refuses(lambda: parse_probes("4a"))))
    check(
        "a `==` pin is refused",
        lambda: _true("must pin with" in refuses(lambda: _pin_from(_pyproject_text('"nautilus-trader==2.0.0rc4"')))),
    )
    check(
        "a missing pin is refused",
        lambda: _true("exactly one" in refuses(lambda: _pin_from(_pyproject_text('"typer>=0.9"')))),
    )
    check(
        "two nautilus pins are refused",
        lambda: _true(
            "exactly one" in refuses(lambda: _pin_from(_pyproject_text('"nautilus-trader===1.0", "nautilus-trader-extra===2.0"')))
        ),
    )
    check(
        "an unreadable pyproject is refused",
        lambda: _true("cannot read the pin" in refuses(lambda: pinned_nautilus_version(Path("/nonexistent/pyproject.toml")))),
    )

    # --- the leftover split: the Cache is the only truth about an order --------------------
    closed = _CachedOrder(status="CANCELED", is_closed=True)
    resting = _CachedOrder(status="ACCEPTED", is_closed=False)
    # What a HELD order object reads after submission, forever: the event applies to the Cache's
    # copy, never to this one.
    held_snapshot = _CachedOrder(status="INITIALIZED", is_closed=False)
    check(
        "a fully cancelled run leaves nothing outstanding",
        lambda: _eq(classify_submitted(["a", "b"], {"a": closed, "b": closed}.get).outstanding, []),
    )
    check(
        "a resting order is outstanding",
        lambda: _eq(classify_submitted(["a", "b"], {"a": closed, "b": resting}.get).outstanding, ["b"]),
    )
    check(
        "an id the cache has no record of is outstanding, not clean",
        lambda: _eq(classify_submitted(["a"], {}.get).unknown, ["a"]),
    )
    check(
        "the snapshot a caller keeps is never read as 'never submitted'",
        lambda: _eq(classify_submitted(["a"], {"a": held_snapshot}.get).outstanding, ["a"]),
    )
    check(
        "closed orders are not cancelled again",
        lambda: _eq(classify_submitted(["a", "b"], {"a": closed, "b": resting}.get).closed, ["a"]),
    )

    # --- the waiting primitive ------------------------------------------------------------
    check("an already-satisfied wait never arms an alert", _seq_immediate)
    check("an event that satisfies the wait cancels its alert", _seq_event)
    check("a quote only reaches a wait that asked for quotes", _seq_quote_scoped)
    check("a deadline resolves with the predicate's final answer", _seq_deadline)
    check("an alert from a resolved wait is ignored", _seq_stale_alert)
    check("a second wait while one is pending is refused", lambda: _true("already pending" in _seq_double_wait()))

    # --- the constants themselves ---------------------------------------------------------
    check("engine infix is what the engine emits", lambda: _eq(ENGINE_TRADER_ID.split("-")[1], "001"))
    check("default notional is under the default ceiling", lambda: _true(DEFAULT_NOTIONAL_EUR < DEFAULT_MAX_NOTIONAL_EUR))
    check("default away clears the protocol floor", lambda: _true(DEFAULT_AWAY_FRACTION >= MIN_AWAY_FRACTION))
    check("EUR quote is accepted", lambda: _true(require_eur_quote(_Instrument("EUR", "BTC/EUR"), "t") is None))
    check("ZEUR quote is accepted", lambda: _true(require_eur_quote(_Instrument("ZEUR", "XBT/ZEUR"), "t") is None))
    check(
        "a status the venue has not answered yet is never terminal",
        lambda: _true(not (PRE_VENUE_STATUSES & TERMINAL_STATUSES)),
    )

    print()
    if failures:
        print(f"SELFTEST FAILED ({len(failures)}):")
        for f in failures:
            print(f"  - {f}")
        return 1
    print(f"SELFTEST PASSED ({len(ran)} checks)")
    return 0


def _eq(a, b):
    assert a == b, f"{a!r} != {b!r}"


def _close(a, b, tol=1e-9):
    assert abs(a - b) <= tol, f"{a!r} !~ {b!r}"


def _true(v):
    assert v, "expected truthy"


class _Instrument:
    """Minimal stand-in for the selftest's EUR-quote checks: the guard reads these two only."""

    def __init__(self, quote_currency: str, ident: str) -> None:
        self.quote_currency = quote_currency
        self.id = ident


@dataclass
class _CachedOrder:
    """What `classify_submitted` reads off an order: its status name and whether it is closed."""

    status: str
    is_closed: bool


def _pyproject_text(deps: str) -> str:
    return f'[project]\nname = "x"\ndependencies = [{deps}]\n'


def _pin_from(text: str) -> str:
    with tempfile.NamedTemporaryFile("w", suffix=".toml", delete=False) as fh:
        fh.write(text)
        path = Path(fh.name)
    try:
        return pinned_nautilus_version(path)
    finally:
        path.unlink()


class _FakeAlerts:
    """Records what a Sequencer armed and cancelled, so the selftest can assert on both."""

    def __init__(self) -> None:
        self.armed: list[tuple[str, float]] = []
        self.cancelled: list[str] = []

    def arm(self, name: str, secs: float) -> None:
        self.armed.append((name, secs))

    def cancel(self, name: str) -> None:
        self.cancelled.append(name)


def _seq_immediate() -> None:
    alerts = _FakeAlerts()
    seen: list[bool] = []
    Sequencer(alerts.arm, alerts.cancel).until(lambda: True, 30.0, seen.append)
    _eq(seen, [True])
    _eq(alerts.armed, [])  # a satisfied wait that still armed a deadline would stall the sequence


def _seq_event() -> None:
    alerts = _FakeAlerts()
    ready = {"yes": False}
    seen: list[bool] = []
    seq = Sequencer(alerts.arm, alerts.cancel)
    seq.until(lambda: ready["yes"], 30.0, seen.append)
    _eq(len(alerts.armed), 1)
    seq.on_event()
    _eq(seen, [])  # nothing happened yet: the continuation must not fire early
    ready["yes"] = True
    seq.on_event()
    _eq(seen, [True])
    _eq(alerts.cancelled, [alerts.armed[0][0]])
    seq.on_event()
    _eq(seen, [True])  # exactly once


def _seq_quote_scoped() -> None:
    ready = {"yes": True}
    # An order wait: satisfied, but a quote must not be what notices it -- every quote would
    # otherwise re-read every order predicate, hundreds of times a second.
    alerts = _FakeAlerts()
    order_wait: list[bool] = []
    order_seq = Sequencer(alerts.arm, alerts.cancel)
    order_seq.until(lambda: ready["yes"], 30.0, order_wait.append)
    order_wait.clear()  # it was satisfied at arm time; re-arm one that is not yet
    ready["yes"] = False
    order_seq = Sequencer(alerts.arm, alerts.cancel)
    order_seq.until(lambda: ready["yes"], 30.0, order_wait.append)
    ready["yes"] = True
    order_seq.on_event(from_quote=True)
    _eq(order_wait, [])
    order_seq.on_event()
    _eq(order_wait, [True])
    # A quote wait: a quote IS what resolves it.
    quote_wait: list[bool] = []
    arrived = {"yes": False}
    quote_seq = Sequencer(alerts.arm, alerts.cancel)
    quote_seq.until(lambda: arrived["yes"], 30.0, quote_wait.append, on_quote=True)
    arrived["yes"] = True
    quote_seq.on_event(from_quote=True)
    _eq(quote_wait, [True])


def _seq_deadline() -> None:
    alerts = _FakeAlerts()
    seen: list[bool] = []
    seq = Sequencer(alerts.arm, alerts.cancel)
    seq.until(lambda: False, 5.0, seen.append)
    name = alerts.armed[0][0]
    _true(seq.on_alert(name))
    _eq(seen, [False])
    ready = {"yes": False}
    late: list[bool] = []
    seq2 = Sequencer(alerts.arm, alerts.cancel)
    seq2.until(lambda: ready["yes"], 5.0, late.append)
    ready["yes"] = True  # satisfied between the last event and the deadline
    _true(seq2.on_alert(alerts.armed[-1][0]))
    _eq(late, [True])


def _seq_stale_alert() -> None:
    alerts = _FakeAlerts()
    seen: list[bool] = []
    seq = Sequencer(alerts.arm, alerts.cancel)
    seq.until(lambda: False, 5.0, seen.append)
    _true(not seq.on_alert("probe-wait-999"))
    _eq(seen, [])
    _true(seq.on_alert(alerts.armed[0][0]))
    _eq(seen, [False])
    _true(not seq.on_alert(alerts.armed[0][0]))  # the same alert again must not re-fire it
    _eq(seen, [False])


def _seq_double_wait() -> str:
    alerts = _FakeAlerts()
    seq = Sequencer(alerts.arm, alerts.cancel)
    seq.until(lambda: False, 5.0, lambda _ok: None)
    try:
        seq.until(lambda: False, 5.0, lambda _ok: None)
    except Refusal as exc:
        return str(exc)
    raise AssertionError("a forked sequence was not refused")


# --------------------------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------------------------


def _default_expected_version() -> str | None:
    try:
        return pinned_nautilus_version(PYPROJECT)
    except Refusal:
        return None


def build_parser() -> argparse.ArgumentParser:
    pinned = _default_expected_version()
    p = argparse.ArgumentParser(
        description="Kraken adapter order-semantics verification probes. Places REAL orders with --apply.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "--apply", action="store_true", help="actually submit orders. Without it, probes 4-5 only print what they WOULD submit."
    )
    p.add_argument(
        "--probe5", action="store_true", help="additionally allow probe 5, the only probe that spends money. Requires --apply."
    )
    p.add_argument("--probes", default="all", help="which probes to run, e.g. '1,2,3' or 'all' (default: all)")
    p.add_argument(
        "--pair",
        default="BTC/EUR",
        help="the instrument probes 4-5 trade (default: BTC/EUR); an open order on it that neither an evidence file in "
        "--evidence-dir nor --known-order names reads as unclaimed (probe 6 FAIL, exit 3)",
    )
    p.add_argument(
        "--notional", type=float, default=DEFAULT_NOTIONAL_EUR, help=f"per-order notional in EUR (default: {DEFAULT_NOTIONAL_EUR})"
    )
    p.add_argument(
        "--max-notional",
        type=float,
        default=DEFAULT_MAX_NOTIONAL_EUR,
        help=f"hard per-order ceiling in EUR; a computed size above it is REFUSED, never clamped (default: {DEFAULT_MAX_NOTIONAL_EUR})",
    )
    p.add_argument(
        "--max-run-filled",
        type=float,
        default=DEFAULT_MAX_RUN_FILLED_EUR,
        help=f"ceiling on total FILLED notional for the run (default: {DEFAULT_MAX_RUN_FILLED_EUR})",
    )
    p.add_argument(
        "--away",
        type=float,
        default=DEFAULT_AWAY_FRACTION,
        help=f"probe-4 resting distance from mid, as a fraction; the protocol floor is {MIN_AWAY_FRACTION} (default: {DEFAULT_AWAY_FRACTION})",
    )
    p.add_argument("--cross", type=float, default=0.0005, help="probe-4b offset THROUGH the ask, as a fraction (default: 0.0005)")
    p.add_argument("--leverage", type=int, default=2, help="leverage for probes 4c/4d (default: 2)")
    p.add_argument("--max-quote-age", type=float, default=10.0, help="a quote older than this is refused, not used (default: 10s)")
    p.add_argument("--settle", type=float, default=20.0, help="seconds to settle after the node is ready (default: 20)")
    p.add_argument(
        "--order-timeout",
        type=float,
        default=30.0,
        help="seconds to wait for an accept/cancel, and the window a cancel issued while stopping has to reach the venue (default: 30)",
    )
    p.add_argument("--fill-timeout", type=float, default=60.0, help="seconds to wait for a probe-5 fill (default: 60)")
    p.add_argument(
        "--probe3-timeout", type=float, default=30.0, help="seconds to wait for the first quote on every pair (default: 30)"
    )
    p.add_argument(
        "--probe3-basket",
        action="store_true",
        help="also subscribe the two BTC-quoted basket legs (protocol says the 10 EUR pairs)",
    )
    p.add_argument(
        "--connect-timeout",
        type=float,
        default=60.0,
        help="seconds the node gives its clients to connect before it aborts the start (default: 60)",
    )
    p.add_argument(
        "--no-exec",
        action="store_true",
        help="build no exec client: a credential-free, order-free smoke test of the harness itself",
    )
    p.add_argument(
        "--log-level", default="WARNING", help="nautilus log level (default: WARNING; use INFO to see the adapter's own narration)"
    )
    p.add_argument(
        "--file-log-level",
        default="DEBUG",
        help="level of the run's log file in --evidence-dir (default: DEBUG); a release wheel compiles TRACE out, so TRACE adds nothing there",
    )
    p.add_argument(
        "--expect-nautilus",
        default=pinned,
        help=f"required nautilus-trader version (default: the version pyproject.toml pins, {pinned or 'unreadable here'})",
    )
    p.add_argument("--allow-version-mismatch", action="store_true", help="run against a different nautilus version anyway")
    p.add_argument(
        "--evidence-dir",
        default=".",
        help="where the evidence JSON is written (default: cwd -- pass a path outside the repo, or run from one); "
        "the txids its earlier evidence files record are what probes 2 and 6 count as ours",
    )
    p.add_argument(
        "--known-order",
        action="append",
        default=[],
        metavar="TXID",
        help="an open order you placed and expect to stay open through the run, by its Kraken txid; repeatable. "
        "Probes 2 and 6 count it as known instead of adjudicating it",
    )
    p.add_argument("--selftest", action="store_true", help="run the pure-logic rail tests and exit; no network, no credentials")
    return p


def preflight(args) -> None:
    try:
        args.selected_probes = parse_probes(args.probes)
    except Refusal as exc:
        raise SystemExit(f"REFUSING: {exc}") from None
    print(f"probes selected: {sorted(args.selected_probes)}")

    installed = nautilus_trader.__version__
    if not args.expect_nautilus:
        raise SystemExit(
            f"REFUSING: the nautilus-trader pin could not be read from {PYPROJECT}, and no "
            f"--expect-nautilus was given. This run's whole deliverable is the exact version it "
            f"bound to, so it will not guess one. Run from the worktree, or pass "
            f"--expect-nautilus {installed}."
        )
    print(f"nautilus-trader installed: {installed} (expected {args.expect_nautilus})")
    if installed != args.expect_nautilus:
        msg = f"installed nautilus-trader is {installed}, not the expected {args.expect_nautilus}"
        if not args.allow_version_mismatch:
            raise SystemExit(
                f"REFUSING: {msg}. The whole point of this run is which version it binds to.\n"
                f"The expectation comes from the pin in {PYPROJECT}; `uv sync` reconciles the two.\n"
                f"Pass --expect-nautilus {installed} if that is deliberate."
            )
        print(f"!! {msg} -- continuing because --allow-version-mismatch was given")

    if not args.no_exec:
        missing = [v for v in (API_KEY_VAR, API_SECRET_VAR) if not os.environ.get(v)]
        if missing:
            raise SystemExit(
                f"REFUSING: {' and '.join(missing)} not set in the environment.\n"
                f"Run through infra/scripts/probe-with-vaulted-key.sh, which puts the vaulted trade "
                f"key into this process's environment and nothing else -- it never reaches a file, a "
                f"shell you keep, or a command line. Or use --no-exec for a credential-free smoke "
                f"test.",
            )
        print(f"credentials: {API_KEY_VAR} and {API_SECRET_VAR} are present (their values are never printed)")

    if args.probe5 and not args.apply:
        raise SystemExit("REFUSING: --probe5 without --apply is meaningless. Both, or neither.")
    if args.max_notional > ABSOLUTE_MAX_NOTIONAL_EUR:
        raise SystemExit(
            f"REFUSING: --max-notional {args.max_notional} is above this harness's absolute ceiling {ABSOLUTE_MAX_NOTIONAL_EUR}"
        )
    if args.notional > args.max_notional:
        raise SystemExit(f"REFUSING: --notional {args.notional} is above --max-notional {args.max_notional}")
    if args.notional < 1.0:
        # EUR-pair costmin is 0.45 in `cli.engine.instruments.COSTMIN`, pinned to the newest
        # `data/snapshots/kraken-refdata-*.json` by tests/test_costmin_drift.py, which turns red when
        # the venue moves it; a notional near it turns a venue rejection into what reads like an
        # adapter failure.
        raise SystemExit(f"REFUSING: --notional {args.notional} is too small to clear the venue's costmin floor")
    if args.away < MIN_AWAY_FRACTION:
        raise SystemExit(f"REFUSING: --away {args.away} is below the protocol's {MIN_AWAY_FRACTION}")
    if args.leverage < 1:
        raise SystemExit(f"REFUSING: --leverage {args.leverage} is not a leverage")
    args.known_order = [txid.strip() for txid in args.known_order]
    if not all(args.known_order):
        raise SystemExit("REFUSING: --known-order was given an empty txid")

    print(f"mode: {'APPLY -- orders WILL reach the venue' if args.apply else 'DRY-RUN -- nothing will be submitted'}")
    print(f"probe 5 (spends money): {'ARMED' if args.probe5 else 'gated off'}")
    print(
        f"per-order ceiling: EUR {args.max_notional:.2f} (refuse, never clamp) | run filled ceiling: EUR {args.max_run_filled:.2f}"
    )
    print(f"client order id shape: O-<stamp>{PROBE_ORDER_ID_INFIX}<n>  (engine's is ...{ENGINE_ORDER_ID_INFIX}...)")
    print("reminder: the production engine reconciles this same account. Our orders reach it as")
    print("          events.order.EXTERNAL with no ledgered row -> its unmatched branch (counts, logs,")
    print("          returns). Anything left RESTING would be cancelled by its adopt pass at a restart --")
    print("          except, while the engine runs a build without upstream #5034 (2.0.0rc6.dev20260918")
    print(f"          or earlier), on {', '.join(RECONCILE_BLIND_LEGS)}, which that")
    print("          build's pass cannot see, so a leftover there keeps working. Cancel it by hand.")


def final_read(node: LiveNode, state: RunState) -> LeftoverSplit:
    """The last word on what this run left behind, read from the Cache on this thread after the
    node has stopped. Every earlier read happened while orders could still change; this one cannot
    be overtaken, and it is what the exit code and the cancel-by-hand banner come from."""
    split = classify_submitted(state.submitted, lambda coid: node.cache.order(ClientOrderId(coid)))
    if split.unknown:
        print(f"\n!! {len(split.unknown)} submitted client order id(s) have NO cache record at all:")
        for coid in split.unknown:
            print(f"!!   {coid} -- submitted, never confirmed; treat it as possibly resting at the venue")
    if not state.sequence_complete:
        filled = [
            (coid, float(o.filled_qty))
            for coid in state.submitted
            if (o := node.cache.order(ClientOrderId(coid))) and float(o.filled_qty) > 0
        ]
        if filled:
            # Orders are only half the exposure. A buy that filled before the run ended is a
            # POSITION, and a run that stopped mid-sequence never got to close it -- nothing in the
            # order read can see that.
            print("\n!! this run ended before its sequence finished, AFTER one or more of its orders filled:")
            for coid, qty in filled:
                print(f"!!   {coid} filled {qty}")
            print("!! a fill with no closing leg is an OPEN POSITION. Check Kraken -> Trade and flatten by hand.")
            state.notes.append("the run ended mid-sequence after a fill -- check Kraken for an open position and flatten by hand")
    open_split = classify_open_orders(
        node.cache.orders_open(venue=KRAKEN_VENUE),
        pair=state.pair,
        submitted=set(state.submitted),
        ours_venue_ids=state.prior_venue_order_ids,
        known_venue_ids=state.known_venue_order_ids,
    )
    for o in open_split.ours:
        if str(o.client_order_id) in state.submitted:
            continue  # this invocation's own, already in `split`
        # An earlier run's leftover, adopted by this node's startup reconciliation under its txid.
        print(f"\n!! an order an earlier run of this harness placed is OPEN at the venue: {describe_open_order(o)}")
        state.notes.append(f"an earlier run's probe order is still open: txid {o.venue_order_id}")
        split.resting.append(str(o.client_order_id))
    for o in open_split.unclaimed:
        print(f"\n!! an open order on {state.pair} that nothing claims: {describe_open_order(o)}")
        state.notes.append(f"an open order on {state.pair} that nothing claims: txid {o.venue_order_id}")
        split.unclaimed.append(str(o.client_order_id))
    return split


def record_unresolved_start(state: RunState, selected: set[int], positions: list[UnresolvedPosition], message: str) -> None:
    """A FAIL on the reconciliation probe that was asked for -- 2, 6 or both, and 2 when neither
    was -- because the start that failed is that probe's read. Not an abnormal stop: nothing was
    submitted, so there is no position of the harness's own to flatten, and the operator's action
    is the pre-existing position this names."""
    held = "; ".join(f"{p.instrument} quantity {p.quantity} ({p.reason})" for p in positions) or message
    observed = (
        f"the node refused to start: the venue holds an open position startup reconciliation cannot adopt -- {held}. "
        f"Nothing was submitted."
    )
    print("\n!! the node refused to start over an open position it cannot adopt; nothing was submitted:")
    for p in positions:
        print(f"!!   {p.instrument} quantity {p.quantity} -- {p.reason}")
    if not positions:
        print(f"!!   {message}")
    print("!! It is not the harness's to close: find its owner (Kraken -> Positions), and re-run once it is")
    print("!! closed. Runbook section 6.")
    rows = {2: (_P2, _P2_EXPECTED), 6: (_P6, _P6_EXPECTED)}
    for n in [n for n in (2, 6) if n in selected] or [2]:
        name, expected = rows[n]
        state.results.append(ProbeResult(str(n), name, expected, observed, VERDICT_FAIL))
    state.notes.append(f"an open position stopped the node's start: {held} -- close it before re-running")


def print_mass_status_causes() -> None:
    print("!! a start-time venue read failed; nothing was submitted, so there is nothing of this run's to")
    print("!! flatten. The binding drops the cause. In order of likelihood:")
    print("!!   1. the key lacks a query permission (Query Funds, Query Open Orders & Trades, Query Closed Orders & Trades);")
    print("!!   2. a WARN above -- `Failed to fetch tokenized asset pairs`, `Failed to parse instrument` --")
    print("!!      left a pair out of the listing;")
    print("!!   3. an open order or position sits on a pair outside the listing: Kraken -> Open Orders, Positions.")


def print_leftover_banner(node: LiveNode, state: RunState, leftovers: LeftoverSplit) -> None:
    print("\n" + "!" * 78)
    if leftovers.outstanding:
        print("!! ORDERS THIS HARNESS PLACED ARE STILL OPEN. Cancel them BY HAND at Kraken now:")
        for coid in leftovers.outstanding:
            order = node.cache.order(ClientOrderId(coid))
            if order is None:
                print(f"!!   client_order_id={coid} (no cache record -- look it up at the venue)")
            else:
                print(
                    f"!!   client_order_id={coid} venue_order_id={order.venue_order_id} "
                    f"{order.instrument_id} {order.side} {order.quantity} status={order.status.name}"
                )
    if leftovers.unclaimed:
        print(f"!! OPEN ORDERS ON {state.pair} THAT NOTHING CLAIMS -- neither an evidence file in --evidence-dir")
        print("!! nor --known-order names them, and a probe leftover whose evidence was never written looks")
        print("!! exactly like this. Cancel each BY HAND at Kraken, or, if it is an order you placed on")
        print("!! purpose, re-run naming it with --known-order <txid>:")
        for txid in leftovers.unclaimed:
            order = node.cache.order(ClientOrderId(txid))
            print(f"!!   {describe_open_order(order) if order is not None else f'txid {txid}'}")
    print("!! Kraken -> Trade -> Open Orders. Do NOT leave the terminal until each is accounted for.")
    print("!" * 78)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.selftest:
        return selftest()

    print("=" * 78)
    print("Kraken adapter order-semantics verification -- six-probe protocol")
    print("=" * 78)
    preflight(args)

    state = RunState(known_venue_order_ids=set(args.known_order))
    state.prior_venue_order_ids, unreadable = load_probe_venue_order_ids(Path(args.evidence_dir))
    print(
        f"probe orders on record: {len(state.prior_venue_order_ids)} txid(s) in {EVIDENCE_GLOB} under "
        f"{args.evidence_dir}; named with --known-order: {', '.join(sorted(state.known_venue_order_ids)) or 'none'}"
    )
    for line in unreadable:
        print(f"!! could not read evidence file {line} -- an order only it records reads as not ours")
    strategy = ProbeStrategy(args, state)
    state.pair = str(strategy.pair_id)
    try:
        node = build_node(args, strategy)
    except Refusal as exc:
        # A rail said no while the node was being assembled, so the sequence never began and
        # nothing was submitted. Reported as a refusal rather than as a traceback.
        print(f"\n!! REFUSED before the node was built: {exc}")
        return 2

    # The only thing that arms faulthandler here: a native abort -- a Rust panic in the adapter, or
    # the pyo3 assertion for an unsendable object touched off its own thread -- otherwise kills the
    # process with exit 134 and nothing on stderr. `file=2` is the process's real stderr, which a
    # signal-handler dump needs, and `disable()` first is what makes this call install the handlers
    # regardless of the state the process was already in.
    faulthandler.disable()
    faulthandler.enable(file=2)

    exit_code = 0
    try:
        # Returns on a clean shutdown and RAISES on a start it cannot complete -- a client that
        # never connects, a startup reconciliation that never finishes. Nothing was submitted in
        # that case, and the raise is the report.
        node.run()
    except BaseException as exc:  # noqa: BLE001 - the table and the leftover read are owed on every path
        refused = unresolved_positions(str(exc)) if not state.submitted else None
        if refused is not None:
            record_unresolved_start(state, args.selected_probes, refused, str(exc))
        else:
            print(f"\n!! the node stopped abnormally: {exc!r}")
            state.notes.append(f"the node stopped abnormally: {exc!r}")
            if MASS_STATUS_FAILED in str(exc) and not state.submitted:
                print_mass_status_causes()
            exit_code = 2

    leftovers = final_read(node, state)

    if state.aborted_by and exit_code == 0:
        exit_code = 2

    try:
        if leftovers.outstanding or leftovers.unclaimed:
            exit_code = 3
            print_leftover_banner(node, state, leftovers)
    finally:
        # Only now: disposing the node empties its Cache, and the banner reads each order from it.
        node.dispose()

    fallback = read_tradevolume_fallback(run_log_path(args.evidence_dir, strategy.stamp), exec_client=not args.no_exec)
    fallback_line = describe_tradevolume_fallback(fallback)
    print(f"\n{fallback_line}")
    if fallback["fell_back"] is not False and not args.no_exec:
        state.notes.append(fallback_line)

    print("\n" + "=" * 78)
    print(f"PROBE RESULTS -- paste these rows into {VERIFICATION_DOC_DIR}<version>.md")
    print("=" * 78)
    print(render_table(state.results))

    tally: dict[str, int] = {}
    for r in state.results:
        tally[r.verdict] = tally.get(r.verdict, 0) + 1
    print("\nverdict tally: " + (", ".join(f"{k}={v}" for k, v in sorted(tally.items())) or "(nothing ran)"))
    if tally.get(VERDICT_REVIEW):
        print("REVIEW rows need a human decision before this run can be written up as a pass.")

    if state.events:
        print(f"\n-- order event stream ({len(state.events)} events) --")
        for e in state.events:
            print(f"  {e.seq:3d} {e.ts} {e.kind:22s} {e.client_order_id or '-':32s} {e.venue_order_id or '-':20s} {e.detail}")

    if state.notes:
        print("\n-- notes requiring a human decision --")
        for n in state.notes:
            print(f"  * {n}")

    if exit_code == 0 and any(r.verdict in (VERDICT_FAIL, VERDICT_ERROR) for r in state.results):
        exit_code = 1
    if exit_code == 0 and any(r.verdict == VERDICT_REFUSED for r in state.results):
        exit_code = 2  # a probe that never ran must never read as a clean pass

    evidence = {
        "nautilus_version": nautilus_trader.__version__,
        "run_stamp": strategy.stamp,
        "argv": sys.argv[1:],
        "results": [asdict(r) for r in state.results],
        "planned_orders": [asdict(p) for p in state.planned],
        "submitted_client_order_ids": state.submitted,
        "events": [asdict(e) for e in state.events],
        "filled_notional_eur": state.filled_notional_eur,
        "notes": state.notes,
        "tradevolume_fallback": fallback,
        "exit_code": exit_code,
    }
    try:
        out = Path(args.evidence_dir) / f"evidence-{evidence['run_stamp'] or 'norun'}.json"
        out.write_text(json.dumps(evidence, indent=2, default=str))
        print(f"\nevidence written to {out}")
    except Exception as exc:  # noqa: BLE001
        print(f"!! could not write evidence: {exc!r}")

    print(
        f"\nexit code {exit_code} "
        f"({ {0: 'all executed probes passed', 1: 'a probe FAILED', 2: 'refused/aborted', 3: 'SOMETHING WAS LEFT RESTING'}.get(exit_code, '?') })"
    )
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
