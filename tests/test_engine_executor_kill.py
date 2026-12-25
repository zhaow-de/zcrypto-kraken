"""`ProbeExecutor`'s automatic kill trips: the first trips, the in-process backstop and the branches that fire only on
failure, the weekly tracking-error trip, and the tracking read's validation.

Its tests reach `cli/config.py`, `cli/engine/instruments.py`, `cli/engine/probeplan.py`, `cli/engine/tracking.py` and
`cli/engine/venue.py` through `tests/engine_executor_builders.py` and the doubles of `tests/test_engine_executor.py`;
each is named here so `infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import json
import logging
import shutil
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest
from nautilus_trader.model import OrderStatus
from test_engine_executor import (
    NOW,
    CountingGate,
    StubCache,
    StubClient,
    _held,
    _open_order,
    _PositionReadFails,
    _venue_order_id,
    _VenueHoldings,
    _VenueOrders,
)

import cli.engine.execledger as execledger_module
import cli.engine.executor as executor_module
from cli.engine.accumledger import accum_record_path, read_accum_record, write_accum_record
from cli.engine.errors import EngineJournalError
from cli.engine.execgate import KILL_FILE, ExecutionGate, GateLevel, exec_dir
from cli.engine.execledger import exec_record_path, read_exec_record
from cli.engine.journal import CycleRecord, to_json
from cli.engine.node import ShadowStrategy
from tests.engine_executor_builders import (
    _BUILD_OUT,
    _HEALTHY_FILLS,
    _IN_WEEK,
    _NINE_LEGS,
    _OPENING,
    _TRACK_EVAL,
    _TRACK_LEAD,
    _TRACK_MONDAY,
    _TRACK_WEIGHTS,
    _accepted,
    _accum_doc,
    _advance_ticks,
    _boundary,
    _canceled,
    _config,
    _deliver_fill,
    _drop_plan,
    _executor,
    _executor_errors,
    _fill,
    _gate,
    _idle_executor,
    _intent,
    _intent_entry,
    _intent_outcome,
    _journal_week,
    _kill_file,
    _plan_dict,
    _plan_path,
    _quote,
    _record,
    _report,
    _resting_executor,
    _submitted_row,
    _track_snapshots,
    _tracking_executor,
    _tracking_states,
    _venue_reader,
    _write_series_start,
)


def test_an_external_fill_with_no_strategy_claim_does_not_trip(tmp_path):
    """The settle's healthy path, proven quiet: the Cache position moves and nothing reaches
    `on_order_event`; a live settle arrives on the OTHER stream, where `_on_external_event`'s
    unmatched early return keeps it from the trip. No intent active, and no kill file."""
    ex, client, state_dir = _idle_executor(tmp_path)
    client.cache.set_external_position("BTC/EUR", 0.0004)  # the settle landed as a holding, attributed to EXTERNAL
    _advance_ticks(ex, minutes=2)
    assert not (exec_dir(state_dir) / KILL_FILE).exists()
    assert client.canceled == []  # and nothing was pulled off the venue for it either


def test_a_fill_for_an_order_this_engine_never_submitted_trips_the_kill_switch(tmp_path, kill_trip_expected):
    """The unknown own-strategy order. The same event SHAPE as the settle above and the opposite
    verdict: what separates them is that this one names an order id, on this engine's own strategy,
    that the ledger has no row for -- so a fill exists that nothing here can account for."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)])
    ex.on_order_event(_accepted(client.last_order_id))
    resting = client.submitted[0][0]

    ex.on_order_event(_fill("O-unknown", 0.001))

    text = _kill_file(tmp_path).read_text()
    assert "no open order record" in text and "O-unknown" in text  # WHICH condition fired
    assert client.canceled == [resting.client_order_id]
    assert _intent_outcome(tmp_path, 0) == "revoked"
    assert _intent_outcome(tmp_path, 1) == "refused"
    assert _record(tmp_path)["submitted"][0]["filled_qty"] == 0.0  # nothing was credited to OUR order


def test_an_order_filling_past_the_quantity_it_was_submitted_for_trips(tmp_path, kill_trip_expected):
    """Per-order overfill: 0.0006 twice against the 0.001 that order carried. Both this condition
    and the per-intent one are true here, and the reason must name THIS one -- an operator sent to
    the ladder's remainder arithmetic would be looking at the wrong thing."""
    ex, client, clock = _resting_executor(tmp_path)
    resting = client.submitted[0][0]
    assert resting.quantity == 0.001
    ex.on_order_event(_accepted(client.last_order_id))

    _deliver_fill(ex, client, client.last_order_id, 0.0006)
    assert not _kill_file(tmp_path).exists()  # 0.0006 of 0.001 is a partial, not a divergence
    _deliver_fill(ex, client, client.last_order_id, 0.0006)

    assert "of the 0.001 it was submitted for" in _kill_file(tmp_path).read_text()
    assert client.canceled == [resting.client_order_id]
    # The overfilling fill is journaled anyway: it happened at the venue, and the row is where the
    # operator reads what the kill reason is talking about.
    assert _record(tmp_path)["submitted"][0]["filled_qty"] == 0.0012


def _doge_close_filled_in(tmp_path, ordered, pieces):
    """A spot sale of `ordered` DOGE, resting, then filled in `pieces`."""
    client = StubClient(StubCache(positions=_held(**{"DOGE/EUR": ordered})))
    ex = _executor(
        tmp_path,
        client=client,
        config=_config(tmp_path, exec_max_plan_notional_eur=1e6),
        venue_holdings=_VenueHoldings({"DOGE/EUR": ordered}),
    )
    close = _intent(symbol="DOGE/EUR", side="sell", action="close", notional_eur=None, qty=ordered)
    _drop_plan(tmp_path, _plan_dict(intents=[close]))
    ex.on_timer(NOW)
    ex.on_quote(_quote("DOGE/EUR.KRAKEN", bid=1.0, ask=1.1))
    assert [order.quantity.as_decimal() for order, _ in client.submitted] == [Decimal(str(ordered))]
    ex.on_order_event(_accepted(client.last_order_id))
    for n, piece in enumerate(pieces):
        _deliver_fill(ex, client, client.last_order_id, piece, symbol="DOGE/EUR", side="sell", px=1.1, trade_id=f"T-{n}")


@pytest.mark.parametrize(
    "ordered, pieces",
    [
        (111997.97936114, [111997.97936114]),  # the library's `float()` reads this fill a hair over
        (6005.44297701, [4401.58413424, 1603.85884277]),  # both pieces a hair over
        (8125.40748079, [3458.16297358, 4506.5067138, 160.73779341]),  # the pieces' exact figures add up to a hair over
    ],
)
def test_an_order_of_thousands_of_units_filled_whole_ends_filled(tmp_path, ordered, pieces):
    _doge_close_filled_in(tmp_path, ordered, pieces)

    assert not _kill_file(tmp_path).exists()
    assert _record(tmp_path)["submitted"][0]["state"] == "filled"
    assert _intent_outcome(tmp_path) == "filled"


def test_one_unit_over_an_order_of_thousands_of_units_trips(tmp_path, kill_trip_expected):
    _doge_close_filled_in(tmp_path, 94381.54808858, [94381.54808859])  # the library's `float()` reads this fill a hair under

    assert "it was submitted for" in _kill_file(tmp_path).read_text()


def test_an_intents_orders_filling_past_its_target_between_them_trips(tmp_path, kill_trip_expected):
    """D6's remainder sizing, backstopped. The first order is superseded with 0.4 in; the reprice
    sizes the second to the 0.6 remainder; a LATE fill on the superseded order then lands, and the
    second order fills its whole 0.6 -- 1.3 against a 1.0 target, with NEITHER order overfilled on
    its own. Only the cross-order sum can see it, which is why it is checked separately."""
    ex, client, clock = _resting_executor(tmp_path, bid=30.0, ask=30.05)
    assert client.submitted[0][0].quantity == 1.0
    ex.on_order_event(_accepted("O-1"))
    _deliver_fill(ex, client, "O-1", 0.4, px=30.0)

    ex.on_order_event(_canceled("O-1"))  # the venue's own cancel -> the reprice waits for a tick
    ex.on_quote(_quote(bid=30.0, ask=30.05))
    resting = client.submitted[1][0]
    assert resting.quantity == 0.6

    _deliver_fill(ex, client, "O-1", 0.3, px=30.0)  # the late fill on the superseded order
    assert not _kill_file(tmp_path).exists()  # 0.7 of a 1.0 target, 0.7 of O-1's own 1.0: healthy
    _deliver_fill(ex, client, "O-2", 0.6, px=30.0)

    assert "across its orders" in _kill_file(tmp_path).read_text()
    assert client.canceled == [resting.client_order_id]
    assert _intent_outcome(tmp_path) == "revoked"


def test_a_position_that_contradicts_the_intents_fills_trips_at_the_terminal(tmp_path, kill_trip_expected):
    """Post-terminal reconciliation: the intent's own fills say 0.001 was bought, the Cache says
    0.0005 is held. The adopted reducer the startup pass deliberately left resting is what proves a
    trip cancels resting orders it did not itself place -- a latched kill leaves NOTHING working at
    the venue, which is the same judgment that pass already makes when it starts up onto one."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-attached", reduce_only=True, when=earlier)
    cache = StubCache(open_orders=[_open_order("O-attached")])
    ex, client, clock = _resting_executor(
        tmp_path, client=StubClient(cache), intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)]
    )
    assert client.canceled == []  # the startup pass kept the ledgered reducer
    ex.on_order_event(_accepted(client.last_order_id))

    cache.set_position("BTC/EUR", 0.0005)  # the venue moved by half of what the fill claims
    ex.on_order_event(_fill(client.last_order_id, 0.001))

    assert "not the 0.001" in _kill_file(tmp_path).read_text()
    assert [str(cid) for cid in client.canceled] == ["O-attached"]
    assert _intent_outcome(tmp_path, 0) == "filled"  # it DID fill -- the divergence is what follows
    assert _intent_outcome(tmp_path, 1) == "refused"


def test_a_terminal_whose_position_matches_its_fills_does_not_trip(tmp_path):
    """The reconciliation's other direction, on the identical construction one number apart: the
    Cache agrees with the fills, so the intent ends and the NEXT one starts. Without this a check
    that tripped on every terminal would pass the test above."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)])
    ex.on_order_event(_accepted(client.last_order_id))

    _deliver_fill(ex, client, client.last_order_id, 0.001)

    assert not _kill_file(tmp_path).exists()
    assert _intent_outcome(tmp_path, 0) == "filled"
    ex.on_timer(NOW + timedelta(seconds=5))
    assert client.subscribed == ["BTC/EUR.KRAKEN", "ETH/EUR.KRAKEN"]


def test_a_tripped_kill_switch_refuses_every_later_plan(tmp_path, kill_trip_expected):
    """The trip's DURABLE half, isolated the only way it can be: a restarted process carries no
    memory of the trip, so what refuses its plan is the file itself -- the gate's own input. The
    same-process refusal is a different mechanism, proven separately below; run here it would hide
    this one. Nothing in either process cleared the file; nothing in either process can."""
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))
    ex.on_order_event(_fill("O-unknown", 0.001))
    assert _kill_file(tmp_path).exists()

    # The trip cancelled the resting order, and after the restart the venue says so: the row that
    # recorded its txid at acceptance is read at the venue, which the restarted Cache cannot answer.
    canceled = _VenueOrders(_report(str(_venue_order_id(client.last_order_id)), OrderStatus.CANCELED))
    restarted_client = StubClient()
    restarted = _executor(tmp_path, client=restarted_client, gate=_gate(tmp_path, GateLevel.NONE), venue_orders=canceled)
    later = NOW + timedelta(seconds=5)
    _drop_plan(tmp_path, _plan_dict(plan_id="p-2", created_at=later - timedelta(minutes=1)))
    restarted.on_timer(later)
    restarted.on_quote(_quote())

    assert restarted_client.submitted == []  # nothing reached the venue after the restart either
    entry = _record(tmp_path)["plans"][-1]
    assert entry["plan_id"] == "p-2"
    assert entry["intents"][0]["outcome"] == "refused"
    assert "kill_switch" in entry["intents"][0]["reasons"]


def test_a_superseded_orders_late_fills_are_summed_against_that_orders_own_quantity(tmp_path, kill_trip_expected):
    """Per-order accounting has to survive the order ceasing to be the one in flight: 0.4 while it
    rested plus 0.7 in late fills afterwards is 1.1 of the 1.0 that order carried. Both overfill
    conditions are true by then, and the reason still names the ORDER -- which it can only do if the
    detached path kept that order's own running total."""
    ex, client, clock = _resting_executor(tmp_path, bid=30.0, ask=30.05)
    ex.on_order_event(_accepted("O-1"))
    _deliver_fill(ex, client, "O-1", 0.4, px=30.0)
    ex.on_order_event(_canceled("O-1"))  # superseded by the reprice, once its tick arrives
    ex.on_quote(_quote(bid=30.0, ask=30.05))

    _deliver_fill(ex, client, "O-1", 0.3, px=30.0)
    _deliver_fill(ex, client, "O-1", 0.4, px=30.0)

    assert "order O-1 has now filled" in _kill_file(tmp_path).read_text()  # not the cross-order sum
    assert "it was submitted for" in _kill_file(tmp_path).read_text()


def test_a_closer_that_flattens_its_position_reconciles_against_what_it_started_holding(tmp_path):
    """The reconciliation's other operand, and the only construction that can see it: an intent that
    starts holding 0.001 and sells exactly that ends FLAT, not short. Read `position_before` as zero
    -- or drop the term -- and this healthy close trips instead."""
    client = StubClient(StubCache(positions=_held(**{"BTC/EUR": 0.001})))
    ex, client, clock = _resting_executor(
        tmp_path, client=client, intents=[_intent(side="sell", action="close", notional_eur=90.0, leverage=2)]
    )
    assert client.submitted[0][0].quantity == 0.001
    ex.on_order_event(_accepted(client.last_order_id))

    _deliver_fill(ex, client, client.last_order_id, 0.001, side="sell", px=30001.0)

    assert not _kill_file(tmp_path).exists()
    assert _intent_outcome(tmp_path) == "filled"


# --- D11 fix round: the in-process backstop, and the branches that only fire on failure ------------


def test_a_kill_file_that_could_not_be_written_still_refuses_the_next_plan(tmp_path, kill_trip_expected):
    """The kill FILE is the durable latch; when it cannot be written the only thing left is this
    process's own memory that it tripped, and that must be a refusal. A directory in the kill file's
    place stands in for any write failure, and it is removed afterwards so the gate reads `full`
    again -- from there nothing on disk refuses anything, which is what makes the memory the subject."""
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))
    obstruction = exec_dir(tmp_path) / KILL_FILE
    obstruction.mkdir()

    ex.on_order_event(_fill("O-unknown", 0.001))

    assert not obstruction.is_file()  # the latch never reached disk
    obstruction.rmdir()
    _gate(tmp_path)  # its trailing assert: nothing on disk refuses anything any more

    clock.now = NOW + timedelta(seconds=5)
    _drop_plan(tmp_path, _plan_dict(plan_id="p-2", created_at=clock.now - timedelta(minutes=1)))
    ex.on_timer(clock.now)
    ex.on_quote(_quote())

    assert len(client.submitted) == 1  # nothing new reached the venue
    entry = _record(tmp_path)["plans"][-1]
    assert entry["plan_id"] == "p-2" and entry["disposition"] == "refused"
    assert entry["reasons"] == ["the kill switch tripped in this process"]
    assert not _plan_path(tmp_path).exists()  # journaled AND deleted, never re-read every tick


def test_the_chokepoint_refuses_once_this_process_has_tripped(tmp_path):
    """The backstop BEHIND the plan-pickup refusal, at the one place every order goes through. The
    flag is set directly because after a real trip nothing can reach the chokepoint any more -- the
    plan is gone -- which is exactly what makes this a belt behind a belt rather than the belt."""
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))
    ex._kill_tripped = True

    ex.on_order_event(_canceled(client.last_order_id))  # would reprice, once its tick arrives
    ex.on_quote(_quote())

    assert len(client.submitted) == 1
    intent = _intent_entry(tmp_path, 0)
    assert intent["outcome"] == "refused"
    assert intent["reasons"] == ["the kill switch tripped in this process"]


def test_a_position_that_cannot_be_read_at_the_terminal_trips(tmp_path, kill_trip_expected):
    """An unverifiable position after a fill is not something to place the next order against. The
    venue-truth read at intent start proved this same Cache readable minutes earlier, so a raise
    here is an anomaly rather than routine -- and the branch runs inside an exception handler inside
    an event catch-all, which is where an untested one is only ever found in the field."""
    cache = _PositionReadFails()
    ex, client, clock = _resting_executor(tmp_path, client=StubClient(cache))
    ex.on_order_event(_accepted(client.last_order_id))

    cache.broken = True
    ex.on_order_event(_fill(client.last_order_id, 0.001))

    text = _kill_file(tmp_path).read_text()
    assert "could not be read" in text and "BTC/EUR" in text


def test_a_ledger_row_with_no_readable_order_quantity_trips_on_any_fill(tmp_path, kill_trip_expected):
    """A fill this process cannot BOUND is itself the divergence, so an order payload carrying no
    quantity reads 0.0 rather than being waved through. The shape is one this engine never writes --
    a write-ahead row always carries the sized order -- so it can only be a foreign or damaged
    record, which is not one to reason from."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-shapeless", reduce_only=True, when=earlier)
    path = exec_record_path(tmp_path / "journal", _boundary(earlier))
    doc = read_exec_record(path)
    doc["submitted"][0]["order"] = {}
    path.write_text(json.dumps(doc))

    client = StubClient(StubCache(open_orders=[_open_order("O-shapeless")]))
    ex = _executor(tmp_path, client=client)
    ex.on_timer(NOW)

    ex.on_order_event(_fill("O-shapeless", 0.0004))

    assert "of the 0 it was submitted for" in _kill_file(tmp_path).read_text()


_TRACK_NEXT_EVAL = _TRACK_EVAL + timedelta(days=7)

# ~317 bps: the same book with BTC 26 EUR short of its target, plus one in-week DOGE top-up, so the
# per-cycle series is not flat across the week and boundary attribution is load-bearing.
_BREACH_FILLS = {
    _OPENING: [("BTC/EUR", "buy", 0.00042)],
    _BUILD_OUT: [("BTC/EUR", "buy", 0.00248), *_NINE_LEGS],
    _IN_WEEK: [("DOGE/EUR", "buy", 30.0)],
}

# The same shortfall with NOTHING filled inside the week: started, quiet, and fully measured.
_QUIET_FILLS = {b: rows for b, rows in _BREACH_FILLS.items() if b != _IN_WEEK}

# The same book, opened a day earlier, so the day-dir holding the opening slice can be deleted
# WHOLE -- which is the only cut `zcrypto-engine-journal-prune.sh` actually makes. What survives is
# a day whose 00:00 boundary is quiet and whose 16:00 carries the build-out.
_EARLY_OPENING = _TRACK_MONDAY - timedelta(days=2) + timedelta(hours=4)

_PRUNABLE_FILLS = {
    _EARLY_OPENING: [("BTC/EUR", "buy", 0.00042)],
    _BUILD_OUT: [("BTC/EUR", "buy", 0.00290), *_NINE_LEGS],
}

# ~5500 bps: only two legs were ever opened. Started (so it is not the never-traded case) and
# violently outside any band, so a partial week that was scored would be unmistakable.
_PARTIAL_FILLS = {_OPENING: [("BTC/EUR", "buy", 0.00332), ("ETH/EUR", "buy", 0.0468)]}


def test_the_boundary_alert_reaches_the_executors_tracking_trip_with_no_plan_file(tmp_path, kill_trip_expected):
    """The whole design in one test: the strategy's 4-hourly alert, with NO probe plan on disk, no
    resting order and nothing in flight, reaches the executor and latches the kill file. No tick is
    driven here, so a trip hooked on the tick's `_evaluate` could not fire here -- and the kill file
    has no other producer in this construction."""
    _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6)
    _write_series_start(tmp_path, _TRACK_LEAD)
    assert not _plan_path(tmp_path).exists()
    executor = _tracking_executor(tmp_path)
    strategy = SimpleNamespace(
        clock=None,
        _engine_config=executor._config,
        _run_cycle_fn=lambda cycle_ts, *, config, venue_state=None: None,
        _snapshot_venue_state=lambda: None,
        _next_cycle_ts=_TRACK_EVAL,
        _executor=executor,
    )
    strategy._schedule_alert = lambda boundary, alert_time: setattr(strategy, "_next_cycle_ts", boundary)

    ShadowStrategy._on_cycle_alert(strategy, None)

    assert "2026-W37" in _kill_file(tmp_path).read_text()
    assert executor._plan is None and not _plan_path(tmp_path).exists()


def test_an_unset_band_never_trips(tmp_path):
    """Ships disarmed: the same breaching week, with no band configured, decides nothing."""
    _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6)

    tripped, states = _tracking_states(tmp_path, band=None)

    assert not tripped
    assert states == [executor_module._TRACKING_DISARMED]


def test_a_complete_week_beyond_the_band_latches_the_kill_file(tmp_path, kill_trip_expected):
    """The constructed defect: a fully-eligible week whose realized mean is ~317 bps against a 120
    bps band. The reason names the week and both numbers -- it is what an operator finds mid-incident."""
    _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6)

    tripped, states = _tracking_states(tmp_path)

    assert tripped
    text = _kill_file(tmp_path).read_text()
    assert "2026-W37" in text and "317" in text and "120" in text
    assert states == [executor_module._TRACKING_BREACHED]


def test_the_week_is_scored_from_the_journaled_book_with_the_ledger_short_of_its_fills(tmp_path, kill_trip_expected):
    """The breaching week with the build-out's and the in-week top-up's fills taken off the ledger: the books the records
    journaled still read 317.4 bps, so the position is the journal's, never the fills'. 317.4 is each cycle scored
    against the NEXT boundary's book -- its own, read before its trading, puts the top-up a cycle late at 316.8."""
    journal = _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6)
    for boundary in (_BUILD_OUT, _IN_WEEK):
        path = exec_record_path(journal, boundary)
        doc = read_exec_record(path)
        doc["submitted"] = []
        path.write_text(json.dumps(doc))

    tripped, states = _tracking_states(tmp_path)

    assert tripped and states == [executor_module._TRACKING_BREACHED]
    assert "2026-W37 tracked 317.4 bps" in _kill_file(tmp_path).read_text()


@pytest.mark.parametrize("unbooked", [_IN_WEEK + timedelta(hours=8), _TRACK_EVAL], ids=["mid-week", "the-boundary-after"])
def test_a_week_whose_cycle_scores_against_a_boundary_that_journaled_no_book_is_refused_naming_it(tmp_path, unbooked):
    """A later boundary of the week or the boundary after it, each the book one of the week's cycles is scored against,
    with no draft record."""
    _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6, overrides={unbooked: {"book": None}})

    with _executor_errors(logging.WARNING) as records:
        tripped, states = _tracking_states(tmp_path)

    assert not tripped and states == [executor_module._TRACKING_UNSCORED]
    refused = [m for m in (r.getMessage() for r in records) if "is not scored" in m]
    assert f"the draft record at {unbooked.isoformat()} journals none" in refused[-1], refused


def test_a_week_whose_first_boundary_journaled_no_book_is_scored(tmp_path, kill_trip_expected):
    """That book is the one the week before scores its last cycle against; each of this week's cycles has its own."""
    _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6, overrides={_TRACK_MONDAY: {"book": None}})

    tripped, states = _tracking_states(tmp_path)

    assert tripped and states == [executor_module._TRACKING_BREACHED]
    assert "2026-W37 tracked 317.4 bps" in _kill_file(tmp_path).read_text()


def test_a_week_whose_following_boundary_drafted_no_book_is_refused_and_scored_at_the_boundary_after(tmp_path, kill_trip_expected):
    """The boundary after the week failed its cycle, so its draft record reads `no-cycle` and carries no legs: the week is
    refused there, naming it; with that boundary's book drafted, the next boundary's alert scores it."""
    journal = _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6)
    drafted = read_accum_record(accum_record_path(journal, _TRACK_EVAL))
    (journal / f"{_TRACK_EVAL:%Y-%m-%d}" / f"cycle-{_TRACK_EVAL:%H}.json").unlink()
    write_accum_record(journal, _TRACK_EVAL, _accum_doc(_TRACK_EVAL, "no-cycle"))

    with _executor_errors(logging.WARNING) as records:
        tripped, states = _tracking_states(tmp_path)

    assert not tripped and states == [executor_module._TRACKING_UNSCORED]
    refused = [m for m in (r.getMessage() for r in records) if "is not scored" in m]
    assert f"the draft record at {_TRACK_EVAL.isoformat()} journals none" in refused[-1], refused

    write_accum_record(journal, _TRACK_EVAL, drafted)
    tripped, states = _tracking_states(tmp_path, boundary=_TRACK_EVAL + timedelta(hours=4))
    assert tripped and states == [executor_module._TRACKING_BREACHED]
    assert "2026-W37 tracked 317.4 bps" in _kill_file(tmp_path).read_text()


# The two lots the drills left in the Cache and Kraken did not hold.
_DRILL_LOTS = {"BTC": -0.00035577, "AVAX": 0.60312937}


def test_a_week_is_scored_against_krakens_book_and_never_the_caches(tmp_path):
    """The healthy week with the drills' two lots in the Cache alone, every cycle record's `held` and draft record's
    `cache_net`."""
    _journal_week(tmp_path, fills=_HEALTHY_FILLS, lead=6, cache_lots=_DRILL_LOTS)

    with _executor_errors(logging.INFO) as records:
        tripped, states = _tracking_states(tmp_path)

    assert not tripped and states == [executor_module._TRACKING_WITHIN_BAND]
    assert "2026-W37 tracked 46.4 bps of NAV across 42 cycles, against a 120.0 bps band" in [r.getMessage() for r in records]


def test_the_same_lots_in_krakens_book_trip_the_week(tmp_path, kill_trip_expected):
    """The true positive beside it: the two lots in Kraken's book, every draft record's `held_qty`."""
    _journal_week(tmp_path, fills=_HEALTHY_FILLS, lead=6, venue_lots=_DRILL_LOTS)

    tripped, states = _tracking_states(tmp_path)

    assert tripped and states == [executor_module._TRACKING_BREACHED]
    assert "2026-W37 tracked 392.5 bps" in _kill_file(tmp_path).read_text()


def _refusal(records) -> str:
    refused = [m for m in (r.getMessage() for r in records) if "is not scored" in m]
    assert refused, "the scorer refused nothing -- the week was scored, or its refusal wording moved"
    return refused[-1]


@pytest.mark.parametrize("start", [_TRACK_MONDAY, _IN_WEEK], ids=["its-first-boundary", "mid-week"])
def test_a_week_holding_the_series_start_is_refused_naming_it(tmp_path, start):
    """The breaching week with the series started inside it -- on its first boundary, the `>=` edge, or mid-week."""
    _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6)

    with _executor_errors(logging.WARNING) as records:
        tripped, states = _tracking_states(tmp_path, series_start=start)

    assert not tripped and states == [executor_module._TRACKING_UNSCORED]
    assert f"the tracking series started at {start.isoformat()}, inside 2026-W37" in _refusal(records)


def test_a_week_before_the_series_start_is_refused_naming_it(tmp_path):
    start = _TRACK_EVAL + timedelta(hours=8)
    _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6)

    with _executor_errors(logging.WARNING) as records:
        tripped, states = _tracking_states(tmp_path, series_start=start)

    assert not tripped and states == [executor_module._TRACKING_UNSCORED]
    assert f"the tracking series started at {start.isoformat()}, after 2026-W37 ended" in _refusal(records)


def test_the_week_after_the_series_start_is_scored(tmp_path, kill_trip_expected):
    """The breaching week with the series started at the build-out, the Sunday before it: scored, and it trips."""
    _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6)

    tripped, states = _tracking_states(tmp_path, series_start=_BUILD_OUT)

    assert tripped and states == [executor_module._TRACKING_BREACHED]


def test_the_series_first_fill_is_the_first_at_or_after_its_start(tmp_path):
    """The breaching week with the series started at Sunday 20Z, after the opening slice and the build-out: its first fill
    is the in-week top-up, so the week is the one that fill falls in and is refused, where the opening slice would date
    the series before it and score the week."""
    _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6)

    with _executor_errors(logging.WARNING) as records:
        tripped, states = _tracking_states(tmp_path, series_start=_BUILD_OUT + timedelta(hours=4))

    assert not tripped and states == [executor_module._TRACKING_UNSCORED]
    assert f"the realized series made its first fill at {_IN_WEEK.isoformat()}, at or after 2026-W37 began" in _refusal(records)


def test_an_absent_series_start_refuses_the_week_naming_the_file(tmp_path):
    _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6)

    with _executor_errors(logging.WARNING) as records:
        tripped, states = _tracking_states(tmp_path, series_start=None)

    assert not tripped and states == [executor_module._TRACKING_UNSCORED]
    assert f"no series start is recorded: {exec_dir(tmp_path) / 'series-start'} is absent" in _refusal(records)


@pytest.mark.parametrize(
    "line",
    [
        "2026-09-06T00:00:00+00:00\n",
        "2026-09-06T00:00:00Z\n\n",
        "2026-09-06T01:00:00Z\n",
        "2026-09-06T04:01:00Z\n",
        "2026-09-06T04:00:30Z\n",
        "2026-02-30T00:00:00Z\n",
        "",
    ],
    ids=["an-offset", "a-second-line", "off-the-4-hourly-grid", "a-minute-past-it", "a-second-past-it", "no-such-day", "empty"],
)
def test_a_malformed_series_start_refuses_the_week_naming_the_file(tmp_path, line):
    _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6)

    with _executor_errors(logging.WARNING) as records:
        tripped, states = _tracking_states(tmp_path, series_start=line)

    assert not tripped and states == [executor_module._TRACKING_UNSCORED]
    path = exec_dir(tmp_path) / "series-start"
    assert f"the series start {path} is not one YYYY-MM-DDTHH:MM:SSZ line naming a 4-hourly boundary" in _refusal(records)


def test_a_healthy_complete_week_does_not_trip(tmp_path):
    """THE TRUE POSITIVE, and the reason the band is compared in the direction it is: the same
    fixture with the book fully deployed reads ~46 bps, strictly the other side of 120, and must
    pass. A guard that refused this would be an always-refusing guard shipping green."""
    _journal_week(tmp_path, fills=_HEALTHY_FILLS, lead=6)

    tripped, states = _tracking_states(tmp_path)

    assert not tripped
    assert states == [executor_module._TRACKING_WITHIN_BAND]


def test_a_quiet_week_with_a_started_series_still_trips(tmp_path, kill_trip_expected):
    """ "No data" means the realized series never STARTED, never that a week was quiet. A week with
    no fills at all but a `held` that stopped tracking its targets is fully measured -- and is
    precisely the stopped-placing state this trip exists to catch."""
    _journal_week(tmp_path, fills=_QUIET_FILLS, lead=6)

    tripped, states = _tracking_states(tmp_path)

    assert tripped
    assert states == [executor_module._TRACKING_BREACHED]


def test_a_partial_week_never_trips_however_bad_it_looks(tmp_path):
    """41 boundaries, not 0, at ~5500 bps: a week the engine did not fully live through is not
    comparable to one it did, and the fixture is far enough outside the band that scoring it would
    be unmistakable."""
    _journal_week(tmp_path, fills=_PARTIAL_FILLS, lead=6, n_cycles=41)

    tripped, states = _tracking_states(tmp_path)

    assert not tripped
    assert states == [executor_module._TRACKING_UNSCORED]


def test_a_week_the_gate_never_reached_full_does_not_trip(tmp_path):
    """Eligibility is the JOURNALED level, not live config: `restart_hold` is written at every
    engine start and cleared only by hand, so a week spent held reads as fully armed while the
    engine never traded. The fixture is the breaching one but for ONE boundary's level, so only
    eligibility can tell the two apart."""
    _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6, overrides={_TRACK_MONDAY + timedelta(hours=80): {"level": "reduce_only"}})

    tripped, states = _tracking_states(tmp_path)

    assert not tripped
    assert states == [executor_module._TRACKING_UNSCORED]


def test_the_week_containing_the_first_fill_is_not_scored(tmp_path):
    """A week holding cycles on BOTH sides of the first fill averages an undeployed book (10000 bps
    a cycle) with a deployed one, so the first week of live trading is biased toward a trip. It is
    excluded -- and the NEXT week, on the same held, must still be SCORED and pass: a rule that
    refused both would be indistinguishable here."""
    _journal_week(tmp_path, fills={_TRACK_MONDAY + timedelta(hours=80): [("BTC/EUR", "buy", 0.00332), *_NINE_LEGS]}, lead=6)
    _journal_week(tmp_path, fills={}, start=_TRACK_EVAL)

    straddling, straddling_states = _tracking_states(tmp_path)
    settled, settled_states = _tracking_states(tmp_path, boundary=_TRACK_NEXT_EVAL)

    assert not straddling and straddling_states == [executor_module._TRACKING_UNSCORED]
    assert not settled and settled_states == [executor_module._TRACKING_WITHIN_BAND]


def test_a_journal_pruned_of_the_series_first_fill_still_scores_the_healthy_week_within_band(tmp_path):
    """The healthy week opened a day early, the series starting at its opening slice, with the day-dir holding that slice
    deleted whole, as the retention prune cuts: the books the week's records journaled still hold it, so the week scores
    within the band."""
    journal = _journal_week(tmp_path, fills=_PRUNABLE_FILLS, lead=12)
    shutil.rmtree(journal / f"{_EARLY_OPENING:%Y-%m-%d}")

    tripped, states = _tracking_states(tmp_path, series_start=_EARLY_OPENING)

    assert not tripped
    assert states == [executor_module._TRACKING_WITHIN_BAND]


def test_it_is_refused_while_exec_armed_is_false(tmp_path):
    """Every journaled level still reads `full`, so only the config gate can stop this one."""
    _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6)

    tripped, states = _tracking_states(tmp_path, armed=False)

    assert not tripped
    assert states == [executor_module._TRACKING_UNSCORED]


def test_a_week_missing_journaled_closes_is_refused_not_guessed(tmp_path):
    """Every artifact written before the closes key existed reads None. The price a cycle actually
    used is not recoverable afterwards, and a guessed one moves every leg's drift at once."""
    _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6, overrides={_TRACK_MONDAY + timedelta(hours=80): {"closes": None}})

    tripped, states = _tracking_states(tmp_path)

    assert not tripped
    assert states == [executor_module._TRACKING_UNSCORED]


def test_a_week_whose_targets_miss_a_model_leg_is_refused(tmp_path):
    """A leg absent from `final_targets` contributes no drift at all, so a book that dropped one
    reads BETTER than it is -- the fail-open direction, and the one a trip must never take."""
    thin = {s: w for s, w in _TRACK_WEIGHTS.items() if s != "ADA/EUR"}
    _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6, overrides={_TRACK_MONDAY + timedelta(hours=80): {"weights": thin}})

    tripped, states = _tracking_states(tmp_path)

    assert not tripped
    assert states == [executor_module._TRACKING_UNSCORED]


def test_an_unreadable_journal_does_not_raise_onto_the_trade_path(tmp_path):
    """A measurement may never take the engine down. The refusal is published as one, so an
    operator can tell "not scored" from "nothing ran"."""
    journal = _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6)
    (journal / f"{_TRACK_MONDAY:%Y-%m-%d}" / "exec-08.json").write_text("{not json")

    tripped, states = _tracking_states(tmp_path)

    assert not tripped
    assert states == [executor_module._TRACKING_UNSCORED]


def test_the_trip_keeps_the_first_reason_across_a_restart(tmp_path, kill_trip_expected):
    """The kill file IS the durable state -- there is no marker, no checkpoint. A restarted process
    re-derives the same breaching week and must leave the first reason exactly as it found it: that
    text, with its timestamp, is what the operator reads to know when the engine stopped."""
    _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6)
    _write_series_start(tmp_path, _TRACK_LEAD)
    _tracking_executor(tmp_path).on_boundary(_TRACK_EVAL)
    first = _kill_file(tmp_path).read_text()

    # A REAL gate over the latched tree -- `_gate()` asserts FULL and a kill file makes it `none`,
    # which is exactly the state a restart into a tripped engine starts in.
    gate = ExecutionGate(armed_in_config=True, state_dir=tmp_path, venue_reader=_venue_reader())
    later = _tracking_executor(tmp_path, clock=lambda: _TRACK_EVAL + timedelta(days=30), gate=gate)
    later.on_boundary(_TRACK_EVAL + timedelta(hours=4))

    assert _kill_file(tmp_path).read_text() == first
    assert later._kill_tripped is False  # nothing tripped again -- the latch on disk was enough


def test_the_idle_tick_never_evaluates_tracking(tmp_path):
    """`on_timer` is not a call site for this. A week-wide read on a 5-second tick would be 17280
    journal scans a day, and the idle tick is contracted to read no gate inside the refresh period
    (`_refresh_gate`); the three ticks here precede the period's first elapse from the executor's
    construction."""
    journal = _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6)
    _write_series_start(tmp_path, _TRACK_LEAD)
    # The boundary the ticks fall in has drafted, so the first tick re-arms no draft (`_rearm_cycle_draft`). Its legs
    # stay the fixture's and the series start is written, so a tick that scored the breached week would latch the kill
    # file; without either the week is refused and the assert below could not fail.
    drafted = read_accum_record(accum_record_path(journal, _TRACK_EVAL))
    write_accum_record(journal, _TRACK_EVAL, drafted | {"plan_id": "r3-20260914-00"})
    gate = CountingGate()
    executor = _tracking_executor(tmp_path)
    executor._gate = gate

    for minute in range(3):
        executor.on_timer(_TRACK_EVAL + timedelta(minutes=minute))

    assert not _kill_file(tmp_path).exists()
    assert gate.calls == 0  # the three ticks fall before the first refresh


# The ramp an operator arming exactly ON a week boundary produces: the first slice lands at the
# week's own first boundary, the rest ten boundaries in -- an undeployed book averaged with a
# deployed one, which is the WEEK THE SERIES STARTED IN wearing a settled week's clothes.
_BOUNDARY_RAMP_FILLS = {
    _TRACK_MONDAY: [("BTC/EUR", "buy", 0.00042)],
    _IN_WEEK: [("BTC/EUR", "buy", 0.00290), *_NINE_LEGS],
}


def test_the_first_fill_landing_on_the_week_boundary_is_not_scored_either(tmp_path):
    """A first fill exactly ON Monday 00:00 -- what arming at a week boundary produces -- is still
    the week the series started in. The WEEK-START arm refuses it, read off that arm's own message
    since every arm publishes `_TRACKING_UNSCORED`, and `>` for `>=` there latches the kill file."""
    _journal_week(tmp_path, fills=_BOUNDARY_RAMP_FILLS, lead=6)

    with _executor_errors(logging.WARNING) as records:
        tripped, states = _tracking_states(tmp_path)

    assert not tripped
    assert states == [executor_module._TRACKING_UNSCORED]
    refused = [m for m in (r.getMessage() for r in records) if "is not scored" in m]
    assert refused, "the scorer refused nothing -- the week was scored, or its refusal wording moved"
    assert f"at or after {_TRACK_MONDAY:%G-W%V} began" in refused[-1], refused


def test_a_malformed_fill_event_does_not_raise_onto_the_trade_path(tmp_path):
    """The outer catch's own defect, constructed rather than assumed: `validate_exec_record` checks a
    row's KEY SET and that `events` is a list, never an event's contents -- so a fill event missing
    `px` passes every ledger check and `KeyError`s inside `extract_fills`, which is not an
    `EngineError` and escapes the refusal arm. The catch publishes because a measurement may neither
    take the engine down nor leave the previous verdict standing on the board."""
    journal = _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6)
    path = journal / f"{_BUILD_OUT:%Y-%m-%d}" / f"exec-{_BUILD_OUT:%H}.json"
    doc = read_exec_record(path)
    del doc["submitted"][0]["events"][0]["px"]
    path.write_text(json.dumps(doc))
    execledger_module.validate_exec_record(doc)  # the ledger's own checks still pass it

    tripped, states = _tracking_states(tmp_path)

    assert not tripped
    assert states == [executor_module._TRACKING_UNSCORED]


# --- the tracking read validates what it keeps, and refuses what it orders (T0194) ----------------
# Two fixes met in `_cycle_records_through` and the first review of them missed that they collide: the
# `cycle_ts <= until` filter moved ABOVE `validate_record` so an artifact no pass will score cannot refuse every
# pass, and the filter orders two stamps, which on a naive `cycle_ts` raised TypeError straight past the
# `except EngineError` the caller holds. Both halves are asserted here; neither was, and restoring the pre-fix
# ordering exactly left the suite green.


def _journal_with(tmp_path, boundary, *, mangle=None):
    """One `cycle-<HH>.json` under a day directory, optionally mangled after serialisation."""
    from cli.engine.executor import _cycle_records_through  # noqa: PLC0415 -- the private reader IS the subject

    record = CycleRecord(
        schema_version=2,
        cycle_ts=boundary,
        snapshots=_track_snapshots(boundary),
        final_targets={"BTC/EUR": 0.1},
        started_at=boundary + timedelta(seconds=90),
        completed_at=boundary + timedelta(minutes=2),
        code_version="1.0.0",
        builder_path="fast",
    )
    journal = tmp_path / "journal"
    day = journal / f"{boundary:%Y-%m-%d}"
    day.mkdir(parents=True, exist_ok=True)
    text = to_json(record)
    if mangle is not None:
        text = mangle(text)
    (day / f"cycle-{boundary:%H}.json").write_text(text)
    return journal, _cycle_records_through


def _drop_snapshots(text: str) -> str:
    """A record that loads and does not validate: `snapshots` emptied, which validate_record refuses."""
    payload = json.loads(text)
    payload["snapshots"] = []
    return json.dumps(payload)


def test_an_invalid_record_outside_the_window_does_not_refuse_the_pass(tmp_path):
    """The reorder's point. One schema-invalid artifact from a week nothing will ever score used to refuse every
    later scoring pass, and the refusal lands as a WARNING with no alert rule behind it."""
    boundary = datetime(2026, 7, 10, 4, tzinfo=timezone.utc)
    journal, reader = _journal_with(tmp_path, boundary, mangle=_drop_snapshots)
    assert reader(journal, boundary - timedelta(hours=4)) == {}


def test_an_invalid_record_inside_the_window_refuses_the_pass(tmp_path):
    """The other half: a record this pass WILL score is validated, and its refusal propagates, because `_stage`
    reads final, closes and nav straight out of it on the live trade path."""
    boundary = datetime(2026, 7, 10, 4, tzinfo=timezone.utc)
    journal, reader = _journal_with(tmp_path, boundary, mangle=_drop_snapshots)
    with pytest.raises(EngineJournalError, match="snapshots"):
        reader(journal, boundary)


def test_a_naive_cycle_ts_is_refused_with_this_modules_error_not_a_typeerror(tmp_path):
    """The collision the second read found: the filter orders `cycle_ts` against an aware boundary BEFORE
    validate_record can see it, so a naive stamp escaped as TypeError past the caller's `except EngineError`.
    The reader refuses it first, with the error the caller handles."""
    boundary = datetime(2026, 7, 10, 4, tzinfo=timezone.utc)

    def naive_cycle_ts(text: str) -> str:
        payload = json.loads(text)
        payload["cycle_ts"] = boundary.replace(tzinfo=None).isoformat()
        return json.dumps(payload)

    journal, reader = _journal_with(tmp_path, boundary, mangle=naive_cycle_ts)
    with pytest.raises(EngineJournalError, match="timezone-aware"):
        reader(journal, boundary)
