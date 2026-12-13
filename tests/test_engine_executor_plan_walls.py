"""`ProbeExecutor`'s plan walls, and the mixed spot-and-margin inventory check and the free-margin read an opening
intent waits for.

Its tests reach `cli/config.py`, `cli/engine/instruments.py`, `cli/engine/journal.py` and `cli/engine/venue.py`
through `tests/engine_executor_builders.py` and the doubles of `tests/test_engine_executor.py`; each is named here so
`infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone

import pytest
from nautilus_trader.model import ClientOrderId, OrderCanceled, OrderPendingCancel, StrategyId
from test_engine_executor import (
    NOW,
    StubCache,
    StubClient,
    _held,
    _resting_limit_order,
    _VenueFreeMargin,
    _VenueHoldings,
    _VenuePositions,
)

import cli.engine.executor as executor_module
from cli.engine.execgate import ARM_FILE, GateLevel, GateVerdict, exec_dir
from cli.engine.execledger import append_plan_entry, exec_record_path
from cli.engine.probeplan import PLAN_FILENAME, parse_plan
from tests import kraken_loopback
from tests.engine_executor_builders import (
    _SPOT_CLOSE,
    _boundary,
    _cache_config,
    _drop_plan,
    _event,
    _executor,
    _executor_errors,
    _gate,
    _idle_executor,
    _intent,
    _intent_entry,
    _loopback_credentials,
    _plan_dict,
    _plan_entry,
    _plan_path,
    _record,
    _unix_nanos,
)

# --- the plan walls -----------------------------------------------------------------------------


def test_an_expired_plan_is_journaled_refused_and_deleted(tmp_path):
    client = StubClient()
    ex = _executor(tmp_path, client=client)
    path = _drop_plan(tmp_path, _plan_dict(created_at=NOW - timedelta(minutes=61)))

    ex.on_timer(NOW)

    assert client.subscribed == [] and client.submitted == []
    entry = _plan_entry(tmp_path)
    assert entry["disposition"] == "refused"
    assert any("expired" in r for r in entry["reasons"])
    assert not path.exists()


def test_a_plan_id_already_ledgered_is_refused(tmp_path):
    client = StubClient()
    ex = _executor(tmp_path, client=client)
    append_plan_entry(
        tmp_path / "journal",
        _boundary(NOW),
        {"plan_id": "p-1", "received_at": NOW.isoformat(), "disposition": "accepted", "reasons": [], "plan": {}, "intents": []},
        verdict=GateVerdict(level=GateLevel.FULL, reasons=(), inputs={}),
        evaluated_at=NOW,
    )
    _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)

    assert client.subscribed == [] and client.submitted == []
    entry = _record(tmp_path)["plans"][-1]
    assert entry["disposition"] == "refused"
    assert entry["reasons"] == ["plan_id already ledgered"]


def test_an_over_cap_plan_is_refused_naming_the_cap(tmp_path):
    client = StubClient()
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(notional_eur=120.0)]))

    ex.on_timer(NOW)

    assert client.subscribed == [] and client.submitted == []
    entry = _plan_entry(tmp_path)
    assert entry["disposition"] == "refused"
    assert any("exceeds the cap" in r for r in entry["reasons"])


def test_a_margin_floor_violating_plan_is_refused_naming_the_floor(tmp_path):
    """Free margin 50 against 90 EUR at 3x: 30 EUR of margin needs 75 EUR at the 250% floor."""
    client = StubClient()
    ex = _executor(tmp_path, client=client, venue_free_margin=_VenueFreeMargin(50.0))
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(notional_eur=90.0, leverage=3)]))

    ex.on_timer(NOW)

    assert client.subscribed == [] and client.submitted == []
    entry = _plan_entry(tmp_path)
    assert (entry["disposition"], entry["reasons"]) == (
        "refused",
        ["margin floor: 75.00 EUR required exceeds free margin 50.00 EUR"],
    )


@pytest.mark.parametrize(
    ("cache_eur", "kraken_free", "disposition", "reasons"),
    [
        (1_000_000.0, 99.84, "refused", ["margin floor: 112.50 EUR required exceeds free margin 99.84 EUR"]),
        (0.0, 1000.0, "accepted", []),
    ],
    ids=["cache-rich-kraken-short", "cache-empty-kraken-rich"],
)
def test_the_margin_floor_reads_krakens_free_margin_at_the_pickup_and_never_the_caches_account(
    tmp_path, cache_eur, kraken_free, disposition, reasons
):
    """The basis, the owner's of 2026-09-23: free margin, read from Kraken when the plan is picked up. The
    Cache's account summary is set against Kraken's in both directions, so a check reading the Cache flips
    both cases."""
    client = StubClient(StubCache(balances={"EUR": cache_eur, "ZEUR": cache_eur}))
    free = _VenueFreeMargin(kraken_free)
    ex = _executor(tmp_path, client=client, venue_free_margin=free)
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(notional_eur=90.0, leverage=2)]))

    ex.on_timer(NOW)

    entry = _plan_entry(tmp_path)
    assert (entry["disposition"], entry["reasons"], free.calls) == (disposition, reasons, 1)


def test_a_fill_between_connects_moves_the_free_margin_the_next_plans_floor_is_measured_against(tmp_path, _loopback_credentials):
    """One process, one connect: the Cache's account reads the 50 EUR it read then, while the loopback moves
    Kraken's free margin to 1000 EUR between two pickups. The first plan is refused on 50, the second accepted
    on 1000, each read from Kraken's TradeBalance on the real client."""
    client = StubClient(StubCache(balances={"EUR": 50.0}))
    with kraken_loopback.serve() as venue:
        venue.trade_balance |= {"e": "50.0", "mf": "50.0"}
        ex = _executor(tmp_path, client=client, venue_free_margin=lambda: executor_module.read_free_margin(base_url=venue.base_url))
        _drop_plan(tmp_path, _plan_dict(plan_id="p-1", intents=[_intent(notional_eur=90.0, leverage=2)]))
        ex.on_timer(NOW)
        venue.trade_balance |= {"e": "1000.0", "mf": "1000.0"}
        _drop_plan(tmp_path, _plan_dict(plan_id="p-2", intents=[_intent(notional_eur=90.0, leverage=2)]))
        ex.on_timer(NOW + timedelta(seconds=5))
        calls = list(venue.private_calls)

    first, second = _plan_entry(tmp_path, index=0), _plan_entry(tmp_path, index=1)
    assert (first["plan_id"], first["disposition"], first["reasons"]) == (
        "p-1",
        "refused",
        ["margin floor: 112.50 EUR required exceeds free margin 50.00 EUR"],
    )
    assert (second["plan_id"], second["disposition"], second["reasons"]) == ("p-2", "accepted", [])
    assert calls.count("TradeBalance") == 2


@pytest.mark.parametrize("enabled", [False, True], ids=["cache-off", "cache-on"])
@pytest.mark.parametrize(
    ("beside", "subscribed"),
    [
        (_intent(side="sell", action="close", notional_eur=30.0, leverage=2), "BTC/EUR.KRAKEN"),
        (_intent(symbol="SOL/EUR", notional_eur=20.0), "SOL/EUR.KRAKEN"),
    ],
    ids=["margin-close", "spot-open"],
)
def test_a_free_margin_read_that_fails_refuses_the_margin_opens_naming_the_read_and_runs_a_close_or_a_spot_open(
    tmp_path, beside, subscribed, enabled
):
    """No fallback to the Cache's account summary, however much it reads, and nothing but the margin open
    refused by the read's failure: the open is refused at its start, and the intent beside it, a margin close on
    a live position or a spot open, starts -- under the cache past the mixed-inventory check, which reads an empty
    margin book and passes."""
    client = StubClient(StubCache(balances={"EUR": 1_000_000.0}, positions=_held(**{"BTC/EUR": 0.001})))
    free = _VenueFreeMargin(raises=RuntimeError("API error: EGeneral:Permission denied"))
    positions = _VenuePositions()
    ex = _executor(
        tmp_path, client=client, config=_cache_config(tmp_path, enabled), venue_positions=positions, venue_free_margin=free
    )
    path = _drop_plan(tmp_path, _plan_dict(intents=[_intent(symbol="ETH/EUR", notional_eur=30.0, leverage=2), beside]))

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW)

    reason = "Kraken's free margin could not be read for the margin floor -- RuntimeError: API error: EGeneral:Permission denied"
    entry, opened = _plan_entry(tmp_path), _intent_entry(tmp_path, 0)
    assert (entry["disposition"], entry["reasons"], free.calls, positions.calls, path.exists()) == (
        "accepted",
        [],
        1,
        1 if enabled else 0,
        False,
    )
    assert (opened["outcome"], opened["reasons"]) == ("refused", [reason])
    assert (_intent_entry(tmp_path, 1)["outcome"], client.subscribed) == ("pending", [subscribed])
    assert [(r.levelname, r.getMessage()) for r in records] == [
        ("WARNING", f"probe plan p-1: {reason}"),
        ("WARNING", f"intent 0 of plan p-1 (ETH/EUR) ended refused {[reason]}"),
    ]


def test_a_failed_free_margin_read_is_held_for_its_plan_alone(tmp_path):
    """The read's failure refuses the margin opens of the plan it was read for, never a later plan's: the next
    plan's read answers, and its margin open starts."""
    client = StubClient()
    free = _VenueFreeMargin(raises=RuntimeError("API error: EService:Unavailable"))
    ex = _executor(tmp_path, client=client, venue_free_margin=free)
    _drop_plan(tmp_path, _plan_dict(plan_id="p-1", intents=[_intent(notional_eur=30.0, leverage=2)]))
    ex.on_timer(NOW)
    free.raises = None
    _drop_plan(tmp_path, _plan_dict(plan_id="p-2", intents=[_intent(notional_eur=30.0, leverage=2)]))
    ex.on_timer(NOW + timedelta(seconds=5))

    first, second = _plan_entry(tmp_path, index=0), _plan_entry(tmp_path, index=1)
    assert (first["plan_id"], first["intents"][0]["outcome"], free.calls) == ("p-1", "refused", 2)
    assert (second["plan_id"], second["disposition"], second["intents"][0]["outcome"]) == ("p-2", "accepted", "pending")
    assert client.subscribed == ["BTC/EUR.KRAKEN"]


@pytest.mark.parametrize(("hold", "reason"), [(True, "restart_hold"), (False, "arm_file_absent")], ids=["restart-hold", "disarmed"])
def test_a_margin_open_the_gate_refuses_keeps_the_gates_reason_over_a_failed_free_margin_read(tmp_path, hold, reason):
    gate = _gate(tmp_path, GateLevel.REDUCE_ONLY if hold else GateLevel.FULL)
    if not hold:
        (exec_dir(tmp_path) / ARM_FILE).unlink()
    free = _VenueFreeMargin(raises=RuntimeError("API error: EService:Unavailable"))
    ex = _executor(tmp_path, gate=gate, venue_free_margin=free)
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(notional_eur=30.0, leverage=2)]))

    ex.on_timer(NOW)

    opened = _intent_entry(tmp_path, 0)
    assert (_plan_entry(tmp_path)["disposition"], free.calls, opened["outcome"], opened["reasons"]) == (
        "accepted",
        1,
        "refused",
        [reason],
    )


def test_a_failed_free_margin_read_still_takes_the_mixed_inventory_check_under_the_cache(tmp_path):
    free = _VenueFreeMargin(raises=RuntimeError("API error: EService:Unavailable"))
    positions = _VenuePositions({"BTC/EUR": 0.001})
    ex = _executor(tmp_path, config=_cache_config(tmp_path), venue_positions=positions, venue_free_margin=free)
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(symbol="ETH/EUR", notional_eur=30.0, leverage=2), _intent(notional_eur=20.0)]))

    ex.on_timer(NOW)

    entry = _plan_entry(tmp_path)
    assert (entry["disposition"], entry["reasons"], free.calls, positions.calls) == (
        "refused",
        [
            "intent 1: a spot open on BTC/EUR beside a margin position of 0.001 there -- the cache's restore does not distinguish them"
        ],
        1,
        1,
    )


@pytest.mark.parametrize("enabled", [True, False], ids=["cache-on", "cache-off"])
def test_a_spot_only_plan_reads_no_free_margin(tmp_path, enabled):
    """The floor gates margin opens only: a read that would refuse is never made, the cache on or off."""
    free = _VenueFreeMargin(raises=RuntimeError("must not be read"))
    ex = _executor(tmp_path, config=_cache_config(tmp_path, enabled), venue_free_margin=free)
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(notional_eur=30.0)]))

    ex.on_timer(NOW)

    assert (_plan_entry(tmp_path)["disposition"], free.calls) == ("accepted", 0)


def test_a_leveraged_plan_the_walls_refuse_reads_no_free_margin(tmp_path):
    free = _VenueFreeMargin(raises=RuntimeError("must not be read"))
    ex = _executor(tmp_path, venue_free_margin=free)
    created_at = NOW - timedelta(minutes=61)
    _drop_plan(tmp_path, _plan_dict(created_at=created_at, intents=[_intent(notional_eur=30.0, leverage=2)]))

    ex.on_timer(NOW)

    entry = _plan_entry(tmp_path)
    assert (entry["disposition"], entry["reasons"], free.calls) == (
        "refused",
        [f"plan expired: created_at {created_at.isoformat()} is over 60 minutes old"],
        0,
    )


def test_the_free_margin_read_logs_the_figure_it_measured_against(tmp_path):
    ex = _executor(tmp_path, venue_free_margin=_VenueFreeMargin(812.5))
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(notional_eur=30.0, leverage=2)]))

    with _executor_errors(level=logging.INFO) as records:
        ex.on_timer(NOW)

    figure = ("INFO", "probe plan p-1: Kraken's free margin reads 812.50 EUR at its pickup")
    assert figure in [(r.levelname, r.getMessage()) for r in records]


def test_an_unparseable_plan_is_journaled_and_deleted(tmp_path):
    ex = _executor(tmp_path)
    d = exec_dir(tmp_path)
    d.mkdir(parents=True, exist_ok=True)
    path = d / PLAN_FILENAME
    path.write_text("{not json")

    ex.on_timer(NOW)

    entry = _plan_entry(tmp_path)
    assert entry["plan_id"] == "unparseable"
    assert entry["plan"] == {}
    assert entry["disposition"] == "refused" and entry["reasons"]
    assert not path.exists()


def _raw_plan_text(**fields: str) -> str:
    """One plan document as TEXT, each named field replaced by a raw JSON fragment -- a 5000-digit
    integer is not a value `json.dumps` can be handed."""
    intent = {"symbol": '"BTC/EUR"', "side": '"buy"', "action": '"open"', "mode": '"execute"', "notional_eur": "30.0"}
    intent.update(fields)
    body = ", ".join(f'"{key}": {value}' for key, value in intent.items())
    created = (NOW - timedelta(minutes=5)).isoformat()
    return f'{{"plan_id": "p-1", "created_at": "{created}", "intents": [{{{body}}}]}}'


# Measured against this tree: each fragment drives `parse_plan` past its own ProbePlanError into the
# named builtin -- an unhashable value on a frozenset membership test, an integer too large for
# `float()`, and one longer than the 4300 digits `int()` will convert.
@pytest.mark.parametrize(
    ("field", "exception_class"),
    [
        ({"side": '["buy"]'}, "TypeError"),
        ({"notional_eur": "1" + "0" * 400}, "OverflowError"),
        ({"notional_eur": "1" + "0" * 5000}, "ValueError"),
    ],
    ids=["side-is-a-json-list", "notional-is-a-400-digit-integer", "notional-is-a-5000-digit-integer"],
)
def test_a_plan_whose_parse_raises_past_probeplanerror_is_journaled_by_class_and_deleted(tmp_path, field, exception_class):
    """A malformed document that leaves `parse_plan` as a builtin rather than a ProbePlanError is
    journaled under its class and deleted, so no later tick re-reads it."""
    ex = _executor(tmp_path)
    path = _plan_path(tmp_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_raw_plan_text(**field))

    ex.on_timer(NOW)
    ex.on_timer(NOW)  # the tick that re-reads a file the refusal failed to delete

    assert not path.exists()
    entry = _plan_entry(tmp_path)
    assert entry["plan_id"] == "unparseable" and entry["disposition"] == "refused"
    assert entry["reasons"][0].startswith(f"{exception_class}: ")
    assert len(_record(tmp_path)["plans"]) == 1


def test_the_dedup_window_is_computed_in_utc_not_the_callers_offset(tmp_path):
    """A plan ledgered early on one UTC day, re-dropped a few hours later while the caller's clock
    carries a negative offset: `now.date()` in that offset is still the PREVIOUS day, so an
    uncoerced scanner window ([08-13, 08-12]) misses the 08-14 record entirely and the plan runs a
    second time. The executor coerces to UTC at every ledger call site."""
    journal_dir = tmp_path / "journal"
    ledgered_at = datetime(2026, 8, 14, 0, 0, tzinfo=timezone.utc)
    append_plan_entry(
        journal_dir,
        ledgered_at,
        {
            "plan_id": "p-1",
            "received_at": ledgered_at.isoformat(),
            "disposition": "accepted",
            "reasons": [],
            "plan": {},
            "intents": [],
        },
        verdict=GateVerdict(level=GateLevel.FULL, reasons=(), inputs={}),
        evaluated_at=ledgered_at,
    )
    # 2026-08-14T04:00Z, spelled in UTC-5 where `.date()` reads 2026-08-13.
    now = datetime(2026, 8, 13, 23, 0, tzinfo=timezone(timedelta(hours=-5)))
    assert now.astimezone(timezone.utc) == datetime(2026, 8, 14, 4, 0, tzinfo=timezone.utc)

    client = StubClient()
    ex = _executor(tmp_path, client=client, clock=lambda: now)
    _drop_plan(tmp_path, _plan_dict(created_at=now - timedelta(minutes=30)))

    ex.on_timer(now)

    assert client.subscribed == [] and client.submitted == []
    entry = _record(tmp_path, now)["plans"][-1]
    assert entry["reasons"] == ["plan_id already ledgered"]


def test_a_plan_handed_in_memory_runs_through_the_pickups_refusals_and_journals_under_the_boundary_it_is_given(tmp_path):
    ex, client, _ = _idle_executor(tmp_path)
    ex.on_timer(NOW)
    plan = parse_plan(json.dumps(_plan_dict(plan_id="r3-20261109-00")))
    boundary = _boundary(NOW) - timedelta(hours=4)
    assert ex._accept_plan(plan, cycle_ts=boundary, now=NOW) == "accepted"
    assert not exec_record_path(tmp_path / "journal", _boundary(NOW)).exists()
    assert ex._plan is plan and ex._plan_cycle_ts == boundary and _plan_entry(tmp_path, boundary)["plan_id"] == "r3-20261109-00"
    assert ex._accept_plan(plan, cycle_ts=boundary, now=NOW) == "refused"
    assert _plan_entry(tmp_path, boundary, index=1)["reasons"] == ["plan_id already ledgered"]
    assert not _plan_path(tmp_path).exists()


def test_a_plan_the_other_checks_refused_takes_no_mixed_inventory_read(tmp_path):
    positions = _VenuePositions({"BTC/EUR": 0.001})
    ex = _executor(
        tmp_path, client=StubClient(StubCache(balances={"ZEUR": 1000.0})), config=_cache_config(tmp_path), venue_positions=positions
    )
    _drop_plan(tmp_path, _plan_dict(created_at=NOW + timedelta(minutes=5)))

    ex.on_timer(NOW)

    entry = _plan_entry(tmp_path)
    assert (entry["disposition"], entry["reasons"], positions.calls) == ("refused", ["created_at is in the future"], 0)


_MARGIN_OPEN = _intent(leverage=2)

_MARGIN_CLOSE = _intent(side="sell", action="close", leverage=2)


@pytest.mark.parametrize(
    "intent, margin, spot, refused",
    [
        (_intent(), {"BTC/EUR": 0.001}, {}, "a spot open on BTC/EUR beside a margin position of 0.001 there"),
        (_MARGIN_OPEN, {}, {"BTC/EUR": 0.01}, "a margin open on BTC/EUR beside 0.01 BTC spot inventory"),
        (_MARGIN_OPEN, {}, {"BTC/EUR": 0.0001}, "a margin open on BTC/EUR beside 0.0001 BTC spot inventory"),
        (_MARGIN_OPEN, {}, {"BTC/EUR": 0.00005}, None),
        (
            _intent(symbol="DOGE/EUR", leverage=2),
            {},
            {"DOGE/EUR": 12.5},
            "a margin open on DOGE/EUR beside 12.5 DOGE spot inventory",
        ),
        (_intent(), {}, {"BTC/EUR": 0.01}, None),
        (_MARGIN_OPEN, {"BTC/EUR": 0.001}, {}, None),
        (_SPOT_CLOSE, {"BTC/EUR": 0.001}, {"BTC/EUR": 0.001}, None),
        (_MARGIN_CLOSE, {"BTC/EUR": 0.001}, {"BTC/EUR": 0.001}, None),
    ],
    ids=[
        "spot-open-beside-margin",
        "margin-open-beside-spot",
        "margin-open-beside-spot-at-ordermin",
        "margin-open-beside-spot-dust",
        "margin-open-beside-spot-on-doge",
        "spot-beside-spot",
        "margin-beside-margin",
        "spot-close",
        "margin-close",
    ],
)
def test_an_opening_intent_that_would_mix_spot_and_margin_inventory_on_its_pair_is_refused_and_a_close_never_is(
    tmp_path, intent, margin, spot, refused
):
    """The refusal 00118 D11 carries into spec 00120 D12, on what can create the mixed shape alone: a
    spot open where the venue's margin positions hold the pair, a margin open where the venue's book
    holds spot inventory of the base at or above the pair's `ordermin` (0.0001 on the stub's BTC/EUR)
    -- a lot under it is dust the engine cannot sell. The same kind beside itself, and a close of
    either kind beside both, are admitted -- the Cache's own position would read a spot lot as the
    margin one, so the margin figure is the venue's, and a close takes inventory off."""
    positions = _VenuePositions(margin)
    ex = _executor(
        tmp_path,
        client=StubClient(),
        config=_cache_config(tmp_path),
        venue_holdings=_VenueHoldings(spot),
        venue_positions=positions,
    )
    _drop_plan(tmp_path, _plan_dict(intents=[intent]))

    ex.on_timer(NOW)

    entry = _plan_entry(tmp_path)
    expected = [f"intent 0: {refused} -- the cache's restore does not distinguish them"] if refused else []
    reads = 1 if intent["action"] == "open" else 0  # a plan of closes reads no venue position
    assert (entry["disposition"], entry["reasons"], positions.calls) == ("refused" if refused else "accepted", expected, reads)


def test_the_mixed_inventory_check_reads_no_venue_position_for_a_plan_of_closes_or_without_the_cache(tmp_path):
    positions = _VenuePositions({"BTC/EUR": 0.001})
    ex = _executor(tmp_path, client=StubClient(StubCache(balances={"ZEUR": 1000.0, "XXBT": 0.01})), venue_positions=positions)
    _drop_plan(tmp_path, _plan_dict())
    ex.on_timer(NOW)
    assert (_plan_entry(tmp_path)["disposition"], positions.calls) == ("accepted", 0)

    ex = _executor(
        tmp_path,
        client=StubClient(StubCache(balances={"ZEUR": 1000.0, "XXBT": 0.01})),
        config=_cache_config(tmp_path),
        venue_positions=positions,
    )
    _drop_plan(tmp_path, _plan_dict(plan_id="p-2", intents=[_SPOT_CLOSE]))
    ex.on_timer(NOW + timedelta(seconds=5))
    assert (_plan_entry(tmp_path, index=1)["disposition"], positions.calls) == ("accepted", 0)


def _pending_cancel_client():
    """A client whose startup cancel of its one adopted order leaves the order PENDING_CANCEL, in flight until a case
    applies `OrderCanceled`, its last event at the engine's `NOW`, so the library may still be asking about it; and
    that order's id."""

    class _PendingCancel(StubClient):
        def cancel_order(self, client_order_id):
            super().cancel_order(client_order_id)
            stamp = _unix_nanos(NOW)
            self.cache.order(client_order_id).apply(
                _event(
                    OrderPendingCancel,
                    client_order_id=str(client_order_id),
                    strategy_id=StrategyId("EXTERNAL"),
                    ts_event=stamp,
                    ts_init=stamp,
                )
            )

    adopted = "OADOPT-AAAAA-BBBBBB"
    client = _PendingCancel(
        StubCache(open_orders=[_resting_limit_order(adopted, venue_order_id=adopted, strategy_id=StrategyId("EXTERNAL"))])
    )
    return client, adopted


@pytest.mark.parametrize("enabled", [True, False])
def test_a_plan_with_an_opening_intent_waits_for_a_tick_with_nothing_in_flight_before_the_mixed_inventory_read(tmp_path, enabled):
    """The startup pass's cancel of an adopted order is PENDING_CANCEL on the tick it goes out, and the
    mixed-inventory check's positions read is a signed read on the same key: with the cache enabled
    the plan waits in its file for a tick with nothing in flight, and is picked up on the next one;
    without the cache no venue read is made and the plan is picked up on the first tick."""

    client, adopted = _pending_cancel_client()
    positions = _VenuePositions()
    ex = _executor(tmp_path, client=client, config=_cache_config(tmp_path, enabled), venue_positions=positions)
    _drop_plan(tmp_path, _plan_dict())

    with _executor_errors(level=logging.INFO) as records:
        ex.on_timer(NOW)

    assert [str(cid) for cid in client.canceled] == [adopted] and client.cache.order(ClientOrderId(adopted)).is_inflight
    held = ("INFO", "probe plan p-1 waits for a tick with nothing in flight -- it takes a signed venue read")
    if enabled:
        assert _plan_path(tmp_path).exists() and positions.calls == 0
        assert held in [(r.levelname, r.getMessage()) for r in records]
        client.cache.order(ClientOrderId(adopted)).apply(
            _event(OrderCanceled, client_order_id=adopted, strategy_id=StrategyId("EXTERNAL"))
        )
        ex.on_timer(NOW + timedelta(seconds=5))
    else:
        assert held[1] not in [r.getMessage() for r in records]
    assert not _plan_path(tmp_path).exists()
    assert (_plan_entry(tmp_path)["disposition"], positions.calls) == ("accepted", 1 if enabled else 0)


@pytest.mark.parametrize(
    ("intent", "reads"),
    [(_intent(leverage=2), 1), (_intent(side="sell", action="close", leverage=2), 0)],
    ids=["margin-open", "margin-close"],
)
def test_a_margin_open_waits_for_a_tick_with_nothing_in_flight_before_the_free_margin_read_and_a_close_never_does(
    tmp_path, intent, reads
):
    """The free-margin read is signed on the trade key, so without the cache too a plan opening on margin waits
    in its file while the startup pass's cancel is PENDING_CANCEL, and is read and picked up on the next tick; a
    margin close extends no margin, so its plan reads nothing and is picked up on the first."""

    client, adopted = _pending_cancel_client()
    free = _VenueFreeMargin()
    ex = _executor(tmp_path, client=client, config=_cache_config(tmp_path, False), venue_free_margin=free)
    _drop_plan(tmp_path, _plan_dict(intents=[intent]))

    ex.on_timer(NOW)

    assert client.cache.order(ClientOrderId(adopted)).is_inflight
    if reads:
        assert _plan_path(tmp_path).exists() and free.calls == 0
        client.cache.order(ClientOrderId(adopted)).apply(
            _event(OrderCanceled, client_order_id=adopted, strategy_id=StrategyId("EXTERNAL"))
        )
        ex.on_timer(NOW + timedelta(seconds=5))
    assert not _plan_path(tmp_path).exists()
    assert (_plan_entry(tmp_path)["disposition"], free.calls) == ("accepted", reads)


def test_a_margin_position_read_that_fails_refuses_the_opening_intents_by_name(tmp_path):
    positions = _VenuePositions(raises=RuntimeError("timed out"))
    ex = _executor(tmp_path, client=StubClient(StubCache()), config=_cache_config(tmp_path), venue_positions=positions)
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(), _SPOT_CLOSE]))

    ex.on_timer(NOW)

    entry = _plan_entry(tmp_path)
    assert (entry["disposition"], entry["reasons"]) == (
        "refused",
        ["intent 0: the venue's margin positions could not be read for the mixed-inventory check -- RuntimeError: timed out"],
    )
