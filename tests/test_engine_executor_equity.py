"""The equity mark and the two drawdown trips over the NAV, and a position the library's reconciliation booked.

Its tests reach `cli/engine/execledger.py`, `cli/engine/instruments.py`, `cli/engine/probeplan.py`,
`cli/engine/tracking.py`, `cli/engine/venue.py` and `tests/fixtures/rung2/venue-12.json` through
`tests/engine_executor_builders.py` and the doubles of `tests/test_engine_executor.py`; each is named here so
`infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from nautilus_trader.model import OrderSide
from test_engine_executor import NOW, RecordingMetrics, StubCache, StubClient, _Clock, _VenueHoldings

import cli.engine.executor as executor_module
from cli.config import CacheSettings
from cli.engine.accumledger import ACCUM_SCHEMA_VERSION, accum_record_path, write_accum_record
from cli.engine.errors import EngineError
from cli.engine.execgate import GateLevel
from cli.engine.executor import set_executor_hooks
from cli.engine.journal import from_json
from tests.engine_executor_builders import (
    _RUNG2_12Z,
    _SPOT_CLOSE,
    RUNG2,
    _accepted,
    _accum,
    _accum_doc,
    _boundary,
    _boundary_executor,
    _cache_config,
    _deliver_fill,
    _drop_plan,
    _executor,
    _executor_errors,
    _intent,
    _intent_entry,
    _intent_outcome,
    _journal_cycle_record,
    _kill_file,
    _only,
    _plan_dict,
    _plan_entry,
    _quote,
    _record,
    _rung2_record,
    _series_start_path,
    _start_series,
    _the_ten_at,
    _ticks,
)

# --- the equity mark and the two drawdown trips over the NAV -------------------------------------


def _boundary_drafts(ex, clock, boundary: datetime, record_path: Path | None = None) -> None:
    """A later boundary of the same process: its cycle record journaled, the alert, and the tick that drafts it."""
    if record_path is not None:
        _journal_cycle_record(ex._journal_dir.parent, record_path)
    clock.now = boundary + timedelta(minutes=2)
    ex.on_boundary(boundary)
    ex.on_timer(clock.now)


def _carried_under_the_entrys_reason(record: dict, entry: dict) -> set[str]:
    reason = "; ".join(entry["reasons"])
    carried = {leg["symbol"] for leg in record["legs"] if leg["reason"] == reason}
    assert carried and carried == {i["symbol"] for i in entry["plan"]["intents"]}, (carried, reason)
    return carried


def test_equity_is_marked_at_the_eur_balances_total_and_a_resting_bid_on_hold_trips_nothing(tmp_path):
    """total 1,000, free 850, nothing lost: the mark at `total` reads no drawdown."""
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=RUNG2 / "cycle-12.json",
        holdings={},
        eur_total=1000.0,
        eur_free=850.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
        series=[1000.0],
    )
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    record = _accum(tmp_path)
    assert record["status"] == "ok" and record["equity_eur"] == 1000.0 and record["hwm_eur"] == 1000.0
    assert not _kill_file(tmp_path).exists() and record["drawdown_bps"] == 0.0


def test_a_fifteen_percent_fall_from_the_high_water_mark_latches_the_kill_file_with_the_figures(tmp_path, kill_trip_expected):
    """The series' high-water mark at EUR 1,000 and this boundary's equity at 850, 1500 bps of the NAV 1,000: the mark
    latches the kill file with the figures, ahead of the table; the plan the draft still assembles meets the in-process
    backstop, and the boundary's record reads `refused`, every placed leg carried under the plan entry's reason."""
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=RUNG2 / "cycle-12.json",
        holdings={},
        eur_total=850.0,
        eur_free=850.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
        series=[1000.0],
    )
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    kill = _kill_file(tmp_path)
    assert kill.exists() and kill.read_text().split(" ", 1)[1] == (
        "equity 850.00 EUR is 150.00 EUR under the series' high-water mark of 1000.00 EUR, 1500 bps of the 1000 EUR NAV\n"
    )
    record = _accum(tmp_path)
    entry = _plan_entry(tmp_path, when=_RUNG2_12Z)
    assert record["status"] == "refused" and record["drawdown_bps"] == 1500.0 and record["hwm_eur"] == 1000.0
    assert entry["disposition"] == "refused" and entry["reasons"] == [executor_module._TRIPPED_REFUSAL]
    _carried_under_the_entrys_reason(record, entry)
    assert metrics.equity == [850.0] and metrics.drawdowns == [1500.0]


def test_the_hwm_scan_is_bounded_by_the_series_start_and_an_older_drawdown_trips_nothing(tmp_path):
    """A record at equity 1,300 at the boundary before `equity-series-start`'s instant, the same UTC day, and this
    boundary's at 1,000: the bounded scan reads an HWM of 1,000."""
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=RUNG2 / "cycle-12.json",
        holdings={},
        eur_total=1000.0,
        eur_free=1000.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
        series=[1300.0],
    )
    _start_series(tmp_path, _RUNG2_12Z)
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    record = _accum(tmp_path)
    assert record["hwm_eur"] == 1000.0 and record["drawdown_bps"] == 0.0 and not _kill_file(tmp_path).exists()


def test_a_same_day_re_mint_puts_the_days_earlier_records_outside_the_day_loss_base(tmp_path):
    """EUR 160 withdrawn paused at 10Z from a book of 1,000 and the file re-minted at the 12Z boundary: the 12Z base is
    its own equity (840, a loss of 0) and the 16Z base is 12Z's."""
    flat = _the_ten_at(0.0)
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=flat),
        holdings={},
        eur_total=840.0,
        eur_free=840.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
        series=[1000.0, 1000.0, 1000.0],
    )
    _series_start_path(tmp_path).unlink()  # the owner's re-mint, after the withdrawal
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    noon = _accum(tmp_path)
    assert _series_start_path(tmp_path).read_text() == f"{_RUNG2_12Z.isoformat()}\n"
    assert noon["equity_eur"] == 840.0 and noon["drawdown_bps"] == 0.0
    assert noon["day_loss_bps"] == 0.0 and noon["day_loss_hold"] is False

    later = _RUNG2_12Z + timedelta(hours=4)
    ex._venue_holdings.eur_total = 830.0
    _boundary_drafts(ex, clock, later, _rung2_record(tmp_path, final_targets=flat, cycle_ts=later))
    afternoon = _accum(tmp_path, later)
    assert afternoon["day_loss_bps"] == 100.0 and afternoon["day_loss_hold"] is False and not ex._day_loss_hold


def test_a_three_percent_day_loss_latches_the_hold_for_the_date_and_a_recovery_does_not_lift_it(tmp_path):
    """The date's 00Z record at EUR 1,000 and the 12Z mark at 970, 300 bps of the NAV: the hold latches and the 12Z
    record carries it; the 16Z mark back at 1,000 reads a loss of 0, and the hold stands on the 12Z record, in the 16Z
    draft record and the 16Z exec record."""
    flat = _the_ten_at(0.0)
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=flat),
        holdings={},
        eur_total=970.0,
        eur_free=970.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
        series=[1000.0, 1000.0, 1000.0],
    )
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    noon = _accum(tmp_path)
    assert noon["day_loss_bps"] == 300.0 and noon["day_loss_hold"] is True and not _kill_file(tmp_path).exists()

    later = _RUNG2_12Z + timedelta(hours=4)
    ex._venue_holdings.eur_total = 1000.0
    _boundary_drafts(ex, clock, later, _rung2_record(tmp_path, final_targets=flat, cycle_ts=later))
    afternoon = _accum(tmp_path, later)
    assert afternoon["day_loss_bps"] == 0.0 and afternoon["day_loss_hold"] is True
    exec_16 = _record(tmp_path, later)
    assert exec_16["level"] == GateLevel.REDUCE_ONLY and "daily_loss_hold" in exec_16["reasons"]


def test_the_hold_is_derived_after_a_restart_from_the_dates_records(tmp_path):
    """The date's 04Z record latched the hold at 400 bps: a process started at 06Z holds opens from its first tick, its
    verdict `reduce_only` with `daily_loss_hold`, before any boundary of its own."""
    day = _RUNG2_12Z.replace(hour=0)
    journal = tmp_path / "journal"
    write_accum_record(journal, day, _accum_doc(day, "ok", equity_eur=1000.0, day_loss_bps=0.0))
    dawn = day + timedelta(hours=4)
    write_accum_record(journal, dawn, _accum_doc(dawn, "ok", equity_eur=960.0, day_loss_bps=400.0, day_loss_hold=True))
    clock = _Clock(day + timedelta(hours=6))
    ex = _executor(tmp_path, clock=clock)
    _start_series(tmp_path, day)
    assert ex._day_loss_hold is False

    ex.on_timer(clock.now)

    verdict = ex._evaluate(clock.now)
    assert verdict.level == GateLevel.REDUCE_ONLY and "daily_loss_hold" in verdict.reasons


def test_a_hold_latched_yesterday_is_dropped_at_the_new_dates_first_boundary_whether_or_not_it_marks(tmp_path):
    """The hold latched at 20Z; the 00Z cycle a sidecar (`no-cycle`, no mark): 00Z's exec record reads
    `full` with no `daily_loss_hold`, and the 04Z mark derives afresh."""
    flat = _the_ten_at(0.0)
    evening = _RUNG2_12Z + timedelta(hours=8)
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=flat, cycle_ts=evening),
        holdings={},
        eur_total=960.0,
        eur_free=960.0,
        now=evening + timedelta(minutes=2),
        series=[1000.0] * 5,
    )
    ex.on_boundary(evening)
    ex.on_timer(clock.now)
    assert _accum(tmp_path, evening)["day_loss_hold"] is True
    assert _record(tmp_path, evening)["level"] == GateLevel.REDUCE_ONLY

    midnight = evening + timedelta(hours=4)
    day = tmp_path / "journal" / f"{midnight:%Y-%m-%d}"
    day.mkdir(parents=True, exist_ok=True)
    (day / "failed-cycle-00.json").write_text("{}")
    _boundary_drafts(ex, clock, midnight)
    exec_00 = _record(tmp_path, midnight)
    assert exec_00["level"] == GateLevel.FULL and "daily_loss_hold" not in exec_00["reasons"]
    assert exec_00["inputs"]["daily_loss_hold"] is False
    assert _accum(tmp_path, midnight)["status"] == "no-cycle" and _accum(tmp_path, midnight)["day_loss_hold"] is False

    dawn = midnight + timedelta(hours=4)
    _boundary_drafts(ex, clock, dawn, _rung2_record(tmp_path, final_targets=flat, cycle_ts=dawn))
    record = _accum(tmp_path, dawn)
    assert record["day_loss_bps"] == 0.0 and record["day_loss_hold"] is False


def test_under_the_hold_the_boundarys_sells_run_and_its_buys_are_refused_with_the_reason(tmp_path):
    """The boundary whose mark latches the hold: its sells run, its buys are refused with the reason,
    and its own `exec-<HH>.json` reads `reduce_only` with `daily_loss_hold` — journaled with the plan
    entry, whose verdict `_accept_plan` evaluated after the mark latched."""
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=_only("BTC/EUR", "ETH/EUR")),
        holdings={"SOL/EUR": 0.1},
        eur_total=930.0,
        eur_free=930.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
        series=[1000.0, 1000.0, 1000.0],
    )
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    assert _accum(tmp_path)["day_loss_hold"] is True
    entry = _plan_entry(tmp_path, when=_RUNG2_12Z)
    assert [(i["symbol"], i["side"]) for i in entry["plan"]["intents"]] == [
        ("SOL/EUR", "sell"),
        ("BTC/EUR", "buy"),
        ("ETH/EUR", "buy"),
    ]
    exec_12 = _record(tmp_path, _RUNG2_12Z)
    assert exec_12["level"] == GateLevel.REDUCE_ONLY and "daily_loss_hold" in exec_12["reasons"]

    ex.on_quote(_quote("SOL/EUR.KRAKEN", bid=186.4, ask=186.41))
    order = client.submitted[-1][0]
    assert str(order.instrument_id) == "SOL/EUR.KRAKEN" and order.order_side == OrderSide.SELL
    ex.on_order_event(_accepted(str(order.client_order_id)))
    _deliver_fill(ex, client, str(order.client_order_id), float(order.quantity), symbol="SOL/EUR", side="sell", px=186.41)
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)

    assert _intent_outcome(tmp_path, 0, when=_RUNG2_12Z) == "filled"
    for index in (1, 2):
        intent = _intent_entry(tmp_path, index, when=_RUNG2_12Z)
        assert intent["outcome"] == "refused" and "daily_loss_hold" in intent["reasons"], intent
    assert len(client.submitted) == 1


def test_a_day_loss_hold_latched_at_a_boundary_that_places_nothing_reads_in_its_own_exec_record(tmp_path):
    """The mark latches the hold at a boundary whose free EUR is under the reserve, every buy carried
    and no sell owed: the record is `ok` with `plan_id: None` and no plan entry is journaled, so the
    draft's terminal re-journal alone puts `reduce_only` with `daily_loss_hold` in the boundary's own
    exec record, over the first act's `full`."""
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=RUNG2 / "cycle-12.json",
        holdings={},
        eur_total=950.0,
        eur_free=5.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
        series=[1000.0, 1000.0, 1000.0],
    )
    ex.on_boundary(_RUNG2_12Z)
    assert _record(tmp_path, _RUNG2_12Z)["level"] == GateLevel.FULL
    ex.on_timer(clock.now)
    record = _accum(tmp_path)
    assert record["status"] == "ok" and record["plan_id"] is None and record["day_loss_hold"] is True
    assert {leg["outcome"] for leg in record["legs"]} == {"carried"}
    exec_12 = _record(tmp_path, _RUNG2_12Z)
    assert exec_12["plans"] == [] and exec_12["level"] == GateLevel.REDUCE_ONLY and "daily_loss_hold" in exec_12["reasons"]


def test_the_series_file_is_written_once_at_the_first_mark_and_never_rewritten(tmp_path):
    """No series file before the first mark: the 12Z mark writes its own `cycle_ts`, and the 16Z mark reads it and
    leaves it, its high-water mark reaching back to 12Z's equity."""
    flat = _the_ten_at(0.0)
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=flat),
        holdings={},
        eur_total=1000.0,
        eur_free=1000.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
    )
    assert not _series_start_path(tmp_path).exists()
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    assert _series_start_path(tmp_path).read_text() == f"{_RUNG2_12Z.isoformat()}\n"

    later = _RUNG2_12Z + timedelta(hours=4)
    ex._venue_holdings.eur_total = 990.0
    _boundary_drafts(ex, clock, later, _rung2_record(tmp_path, final_targets=flat, cycle_ts=later))
    assert _series_start_path(tmp_path).read_text() == f"{_RUNG2_12Z.isoformat()}\n"
    assert _accum(tmp_path, later)["hwm_eur"] == 1000.0


def test_a_150_eur_fall_from_the_high_water_mark_latches_the_kill_at_nav_1000_on_an_account_of_1443(tmp_path, kill_trip_expected):
    """Rung 2's deposit reused: the series' high-water mark at EUR 1,443 and this boundary's equity at 1,293, the book
    sized at the record's NAV 1,000. 150 EUR is 1500 bps of the NAV and latches the kill."""
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=RUNG2 / "cycle-12.json",
        holdings={},
        eur_total=1293.0,
        eur_free=1293.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
        series=[1443.0],
    )
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    record = _accum(tmp_path)
    assert _kill_file(tmp_path).exists() and record["drawdown_bps"] == 1500.0
    assert "1500 bps of the 1000 EUR NAV" in _kill_file(tmp_path).read_text()
    entry = _plan_entry(tmp_path, when=_RUNG2_12Z)
    assert record["status"] == "refused" and entry["reasons"] == [executor_module._TRIPPED_REFUSAL]
    _carried_under_the_entrys_reason(record, entry)


def test_a_30_eur_day_loss_latches_the_hold_at_nav_1000_on_an_account_of_1443(tmp_path):
    """The date's 00Z record at EUR 1,443 and this boundary's equity at 1,413: 300 bps of the NAV latches the hold, and
    300 bps under the high-water mark trips no kill."""
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=RUNG2 / "cycle-12.json",
        holdings={},
        eur_total=1413.0,
        eur_free=1413.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
        series=[1443.0, 1443.0, 1443.0],
    )
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    record = _accum(tmp_path)
    assert record["day_loss_bps"] == 300.0 and record["day_loss_hold"] is True
    assert record["drawdown_bps"] == 300.0 and not _kill_file(tmp_path).exists()


def test_equity_counts_an_earn_coded_basket_coin_at_its_close_and_a_move_into_earn_reads_no_loss(tmp_path):
    """SOL 0.5 under `SOL.F` and none spot (`earn={"SOL": 0.5}`), the series' high-water mark the equity that counts it:
    the draft refuses `held`, and the third tick's `book-unread` record carries `equity_eur` with SOL's 0.5 x close in
    it and `drawdown_bps` 0.0."""
    sol = from_json((RUNG2 / "cycle-12.json").read_text()).closes["SOL"]
    equity = 1000.0 + 0.5 * sol
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=RUNG2 / "cycle-12.json",
        holdings={},
        eur_total=1000.0,
        eur_free=1000.0,
        earn={"SOL": 0.5},
        now=_RUNG2_12Z + timedelta(minutes=2),
        series=[equity],
    )
    ex.on_boundary(_RUNG2_12Z)
    _ticks(ex, clock, 3)
    record = _accum(tmp_path)
    assert record["status"] == "book-unread" and record["equity_eur"] == equity and record["drawdown_bps"] == 0.0


def test_a_cycle_record_missing_a_close_marks_no_equity_and_names_the_base(tmp_path):
    """A record whose closes lack SOL: the mark's figures read None, at WARNING naming the base, and no trip is
    evaluated -- the draft refuses on the same absence."""
    closes = {base: close for base, close in from_json((RUNG2 / "cycle-12.json").read_text()).closes.items() if base != "SOL"}
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, closes=closes),
        holdings={},
        eur_total=100.0,
        eur_free=100.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
        series=[1000.0],
    )
    ex.on_boundary(_RUNG2_12Z)
    with _executor_errors(logging.WARNING) as records:
        ex.on_timer(clock.now)
    record = _accum(tmp_path)
    assert record["status"] == "refused" and record["equity_eur"] is None and record["drawdown_bps"] is None
    assert not _kill_file(tmp_path).exists()
    assert any("marks no equity: the cycle record carries no close for SOL" in r.getMessage() for r in records)


def test_a_00z_that_marked_nothing_takes_the_previous_dates_last_mark_as_the_days_base(tmp_path):
    """The previous date's 20Z mark at EUR 1,000, the date's 00Z a sidecar's `no-cycle` record with no equity, and the
    04Z mark at 970: the day's base is the 20Z mark, 300 bps of the NAV, and the hold latches."""
    dawn = _RUNG2_12Z + timedelta(hours=16)
    midnight = dawn - timedelta(hours=4)
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=_the_ten_at(0.0), cycle_ts=dawn),
        holdings={},
        eur_total=970.0,
        eur_free=970.0,
        now=dawn + timedelta(minutes=2),
        series=[1000.0, 1000.0],
    )
    write_accum_record(tmp_path / "journal", midnight, _accum_doc(midnight, "no-cycle"))
    ex.on_boundary(dawn)
    ex.on_timer(clock.now)
    record = _accum(tmp_path, dawn)
    assert record["day_loss_bps"] == 300.0 and record["day_loss_hold"] is True


def test_the_dates_00z_mark_is_the_days_base_ahead_of_the_previous_dates_last(tmp_path):
    """The previous date's 20Z mark at EUR 1,000, the date's 00Z mark at 960 and the 04Z mark at 940: the day's base is
    the 00Z mark, 200 bps of the NAV, and nothing holds."""
    dawn = _RUNG2_12Z + timedelta(hours=16)
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=_the_ten_at(0.0), cycle_ts=dawn),
        holdings={},
        eur_total=940.0,
        eur_free=940.0,
        now=dawn + timedelta(minutes=2),
        series=[1000.0, 960.0],
    )
    ex.on_boundary(dawn)
    ex.on_timer(clock.now)
    record = _accum(tmp_path, dawn)
    assert record["day_loss_bps"] == 200.0 and record["day_loss_hold"] is False


def test_a_day_loss_hold_whose_records_will_not_read_holds_opens_and_lets_closes_run(tmp_path):
    """The date's 08Z draft record will not validate: the 12Z boundary's derivation fails at WARNING and holds -- its
    exec record `reduce_only` with `daily_loss_hold` -- and a plan of an open and a close refuses the open with the
    reason and starts the close."""
    boundary = _boundary(NOW)
    _start_series(tmp_path, boundary.replace(hour=0))
    broken = accum_record_path(tmp_path / "journal", boundary - timedelta(hours=4))
    broken.parent.mkdir(parents=True, exist_ok=True)
    broken.write_text(json.dumps({"schema_version": ACCUM_SCHEMA_VERSION}))
    client = StubClient()
    ex = _executor(tmp_path, client=client, venue_holdings=_VenueHoldings({"BTC/EUR": 0.001}))
    with _executor_errors(logging.WARNING) as records:
        ex.on_boundary(boundary)
    exec_12 = _record(tmp_path, boundary)
    assert exec_12["level"] == GateLevel.REDUCE_ONLY and "daily_loss_hold" in exec_12["reasons"]
    assert "the date's draft records could not be read -- the daily loss hold refuses opens until they can be" in [
        r.getMessage() for r in records
    ]

    _drop_plan(tmp_path, _plan_dict(intents=[_intent(), _SPOT_CLOSE]))
    ex.on_timer(NOW)

    opened = _intent_entry(tmp_path, 0)
    assert opened["outcome"] == "refused" and "daily_loss_hold" in opened["reasons"], opened
    assert _intent_outcome(tmp_path, 1) == "pending" and client.subscribed == ["BTC/EUR.KRAKEN"]


def test_an_unreadable_series_start_refuses_the_draft_and_is_never_minted_over(tmp_path):
    """`equity-series-start` reading `not-a-date` under a 15 % drawdown against the series' record: the mark raises on
    each of the draft's three tries, the record reads `refused` with no figure, the file is byte-identical and nothing
    trips."""
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=RUNG2 / "cycle-12.json",
        holdings={},
        eur_total=850.0,
        eur_free=850.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
        series=[1000.0],
    )
    _series_start_path(tmp_path).write_text("not-a-date\n")
    ex.on_boundary(_RUNG2_12Z)
    with _executor_errors(logging.WARNING) as records:
        _ticks(ex, clock, 3)
    record = _accum(tmp_path)
    assert record["status"] == "refused" and record["legs"] == [] and record["equity_eur"] is None
    assert _series_start_path(tmp_path).read_text() == "not-a-date\n" and not _kill_file(tmp_path).exists()
    assert sum("is not an ISO 8601 instant" in r.getMessage() for r in records) == 3


def test_a_drawdown_under_a_latched_kill_file_keeps_its_first_reason_and_trips_again_once_it_is_cleared(
    tmp_path, kill_trip_expected
):
    """A kill file an earlier trip latched and a 15 % drawdown: the mark leaves the file's text as it was and logs the
    figures at WARNING; the file cleared and the series not re-minted, the next boundary's mark trips again with the
    figures."""
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=RUNG2 / "cycle-12.json",
        holdings={},
        eur_total=850.0,
        eur_free=850.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
        series=[1000.0],
    )
    first = "2026-10-05T09:13:00+00:00 the reason an earlier trip wrote\n"
    _kill_file(tmp_path).write_text(first)
    figures = "equity 850.00 EUR is 150.00 EUR under the series' high-water mark of 1000.00 EUR, 1500 bps of the 1000 EUR NAV"
    ex.on_boundary(_RUNG2_12Z)
    with _executor_errors(logging.WARNING) as records:
        ex.on_timer(clock.now)
    assert _kill_file(tmp_path).read_text() == first and _accum(tmp_path)["drawdown_bps"] == 1500.0
    assert f"{figures} -- the kill switch is already latched and keeps its first reason" in [r.getMessage() for r in records]

    _kill_file(tmp_path).unlink()
    later = _RUNG2_12Z + timedelta(hours=4)
    _boundary_drafts(ex, clock, later, _rung2_record(tmp_path, cycle_ts=later))
    kill = _kill_file(tmp_path)
    assert kill.exists() and kill.read_text().split(" ", 1)[1] == f"{figures}\n"
    assert _accum(tmp_path, later)["status"] == "refused"


def test_a_boundary_re_marked_after_a_restart_keeps_the_hold_its_replaced_record_latched(tmp_path):
    """The 12Z record an earlier process wrote latched the hold at 400 bps and named no plan; a process started at 12:30
    re-arms the boundary and re-marks it at a loss of 100 bps: the record it writes in its place carries the hold, and
    the 16Z boundary, back at the 00Z equity, still holds the date."""
    flat = _the_ten_at(0.0)
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=flat),
        holdings={},
        eur_total=990.0,
        eur_free=990.0,
        now=_RUNG2_12Z + timedelta(minutes=30),
        series=[1000.0, 1000.0, 1000.0],
    )
    replaced = _accum_doc(_RUNG2_12Z, "ok", equity_eur=960.0, day_loss_bps=400.0, day_loss_hold=True)
    write_accum_record(tmp_path / "journal", _RUNG2_12Z, replaced)
    ex.on_timer(clock.now)
    noon = _accum(tmp_path)
    assert noon["drafted_at"] == clock.now.isoformat() and noon["day_loss_bps"] == 100.0 and noon["day_loss_hold"] is True

    later = _RUNG2_12Z + timedelta(hours=4)
    ex._venue_holdings.eur_total = 1000.0
    _boundary_drafts(ex, clock, later, _rung2_record(tmp_path, final_targets=flat, cycle_ts=later))
    assert _accum(tmp_path, later)["day_loss_hold"] is True
    assert _record(tmp_path, later)["level"] == GateLevel.REDUCE_ONLY


def test_the_hold_reads_no_record_before_a_series_re_minted_inside_the_date(tmp_path):
    """The date's 04Z record latched the hold at 400 bps and the owner re-minted the series at 08Z: the 12Z boundary's
    exec record reads `full`."""
    boundary = _boundary(NOW)
    dawn = boundary.replace(hour=4)
    latched = _accum_doc(dawn, "ok", equity_eur=960.0, day_loss_bps=400.0, day_loss_hold=True)
    write_accum_record(tmp_path / "journal", dawn, latched)
    ex = _executor(tmp_path)
    _start_series(tmp_path, boundary.replace(hour=8))
    ex.on_boundary(boundary)
    exec_12 = _record(tmp_path, boundary)
    assert exec_12["level"] == GateLevel.FULL and exec_12["inputs"]["daily_loss_hold"] is False


def test_a_boundary_re_armed_after_a_restart_whose_draft_marks_nothing_keeps_the_hold_its_replaced_record_latched(tmp_path):
    """The 12Z record an earlier process wrote latched the hold at 400 bps and named no plan; a process started at 12:30
    re-arms the boundary and its book read fails on all three tries: the `book-unread` record written in its place keeps
    the replaced record's mark, and the 16Z boundary, back at the 00Z equity, still holds the date."""
    flat = _the_ten_at(0.0)
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=flat),
        holdings={},
        eur_total=1000.0,
        eur_free=1000.0,
        now=_RUNG2_12Z + timedelta(minutes=30),
        series=[1000.0, 1000.0, 1000.0],
    )
    written = _RUNG2_12Z + timedelta(minutes=2)
    replaced = _accum_doc(
        _RUNG2_12Z, "ok", equity_eur=960.0, day_loss_bps=400.0, day_loss_hold=True, drafted_at=written.isoformat()
    )
    write_accum_record(tmp_path / "journal", _RUNG2_12Z, replaced)
    ex._venue_holdings._raises = RuntimeError("down")
    with _executor_errors(logging.INFO) as records:
        _ticks(ex, clock, 3)
    noon = _accum(tmp_path)
    assert (noon["status"], noon["equity_eur"], noon["day_loss_bps"], noon["day_loss_hold"]) == ("book-unread", 960.0, 400.0, True)
    assert (
        f"the boundary {_RUNG2_12Z.isoformat()}'s draft marked no equity -- its record keeps the mark an earlier process "
        f"wrote at {written.isoformat()}"
    ) in [r.getMessage() for r in records]

    later = _RUNG2_12Z + timedelta(hours=4)
    ex._venue_holdings._raises = None
    _boundary_drafts(ex, clock, later, _rung2_record(tmp_path, final_targets=flat, cycle_ts=later))
    assert _record(tmp_path, later)["level"] == GateLevel.REDUCE_ONLY


def test_a_re_armed_boundary_whose_mark_mints_the_series_reads_no_hold_from_the_record_it_replaces(tmp_path):
    """The 12Z record an earlier series wrote latched the hold at 400 bps and named no plan, and the series' start was
    removed before a process started at 12:30: the re-armed boundary's mark mints the series at 12Z, the record it writes
    in the old one's place reads no hold, and the 16Z exec record reads `full`."""
    flat = _the_ten_at(0.0)
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=flat),
        holdings={},
        eur_total=990.0,
        eur_free=990.0,
        now=_RUNG2_12Z + timedelta(minutes=30),
    )
    replaced = _accum_doc(_RUNG2_12Z, "ok", equity_eur=960.0, day_loss_bps=400.0, day_loss_hold=True)
    write_accum_record(tmp_path / "journal", _RUNG2_12Z, replaced)
    ex.on_timer(clock.now)
    noon = _accum(tmp_path)
    assert noon["drafted_at"] == clock.now.isoformat() and noon["day_loss_bps"] == 0.0 and noon["day_loss_hold"] is False
    assert _series_start_path(tmp_path).read_text() == f"{_RUNG2_12Z.isoformat()}\n"

    later = _RUNG2_12Z + timedelta(hours=4)
    _boundary_drafts(ex, clock, later, _rung2_record(tmp_path, final_targets=flat, cycle_ts=later))
    assert _record(tmp_path, later)["level"] == GateLevel.FULL


def test_a_record_that_marked_no_equity_is_not_read_for_the_hold_a_failed_derivation_wrote_into_it(tmp_path):
    """The date's 08Z `no-cycle` record carries `day_loss_hold` with no equity, what a derivation that failed writes: the
    12Z boundary's exec record reads `full`."""
    boundary = _boundary(NOW)
    _start_series(tmp_path, boundary.replace(hour=0))
    eight = boundary - timedelta(hours=4)
    write_accum_record(tmp_path / "journal", eight, _accum_doc(eight, "no-cycle", day_loss_hold=True))
    ex = _executor(tmp_path)
    ex.on_boundary(boundary)
    exec_12 = _record(tmp_path, boundary)
    assert exec_12["level"] == GateLevel.FULL and exec_12["inputs"]["daily_loss_hold"] is False


def test_a_minting_mark_whose_scan_raises_starts_no_series_and_its_retry_reads_no_hold_from_the_record_it_replaces(tmp_path):
    """The re-mint above with the date's 08Z record unreadable for one tick: the minting mark's scan raises and spends a
    try, no series is started, and the retry, the record repaired, mints 12Z and writes no hold."""
    flat = _the_ten_at(0.0)
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=flat),
        holdings={},
        eur_total=990.0,
        eur_free=990.0,
        now=_RUNG2_12Z + timedelta(minutes=30),
    )
    replaced = _accum_doc(_RUNG2_12Z, "ok", equity_eur=960.0, day_loss_bps=400.0, day_loss_hold=True)
    write_accum_record(tmp_path / "journal", _RUNG2_12Z, replaced)
    broken = accum_record_path(tmp_path / "journal", _RUNG2_12Z - timedelta(hours=4))
    broken.write_text("{}")
    ex.on_timer(clock.now)  # the minting mark's scan meets the 08Z record and raises
    assert not _series_start_path(tmp_path).exists()
    broken.unlink()
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)
    noon = _accum(tmp_path)
    assert noon["drafted_at"] == clock.now.isoformat() and noon["day_loss_hold"] is False
    assert _series_start_path(tmp_path).read_text() == f"{_RUNG2_12Z.isoformat()}\n"


def test_a_re_armed_draft_that_mints_the_series_and_spends_its_tries_on_an_earn_coded_coin_reads_no_hold_from_the_record_it_replaces(
    tmp_path,
):
    flat = _the_ten_at(0.0)
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=flat),
        holdings={},
        eur_total=990.0,
        eur_free=990.0,
        now=_RUNG2_12Z + timedelta(minutes=30),
        earn={"SOL": 0.0001},
    )
    replaced = _accum_doc(_RUNG2_12Z, "ok", equity_eur=960.0, day_loss_bps=400.0, day_loss_hold=True)
    write_accum_record(tmp_path / "journal", _RUNG2_12Z, replaced)
    _ticks(ex, clock, 3)
    noon = _accum(tmp_path)
    assert (noon["status"], noon["day_loss_bps"], noon["day_loss_hold"]) == ("book-unread", 0.0, False)

    later = _RUNG2_12Z + timedelta(hours=4)
    ex._venue_holdings.earn = {}
    _boundary_drafts(ex, clock, later, _rung2_record(tmp_path, final_targets=flat, cycle_ts=later))
    assert _record(tmp_path, later)["level"] == GateLevel.FULL


def test_a_re_armed_draft_that_minted_the_series_and_ends_on_a_tick_that_marks_nothing_writes_its_own_mark(tmp_path):
    flat = _the_ten_at(0.0)
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=flat),
        holdings={},
        eur_total=990.0,
        eur_free=990.0,
        now=_RUNG2_12Z + timedelta(minutes=30),
        earn={"SOL": 0.0001},
    )
    replaced = _accum_doc(_RUNG2_12Z, "ok", equity_eur=1500.0, hwm_eur=1500.0, day_loss_bps=400.0, day_loss_hold=True)
    write_accum_record(tmp_path / "journal", _RUNG2_12Z, replaced)
    _ticks(ex, clock, 1)  # marks 990, mints 12Z, and spends a try on the earn-coded coin
    ex._venue_holdings._raises = RuntimeError("down")
    _ticks(ex, clock, 2)
    noon = _accum(tmp_path)
    assert noon["status"] == "book-unread" and noon["equity_eur"] == pytest.approx(990.0, abs=0.1)
    assert noon["day_loss_hold"] is False

    later = _RUNG2_12Z + timedelta(hours=4)
    ex._venue_holdings._raises = None
    ex._venue_holdings.earn = {}
    _boundary_drafts(ex, clock, later, _rung2_record(tmp_path, final_targets=flat, cycle_ts=later))
    assert not _kill_file(tmp_path).exists() and _accum(tmp_path, later)["drawdown_bps"] == pytest.approx(0.0, abs=1.0)


# --- a position the library's reconciliation booked (spec 00157 D2 to D4) -------------------------


def _reconciliation_line(position_id, quantity):
    return (
        f"position {position_id} under EXTERNAL, {quantity}, holds an order nautilus's reconciliation minted, ['O-TAGGED'] "
        "-- see infra/runbooks/engine.md#zcrypto-engine-reconciliation-position"
    )


def test_a_position_the_library_booked_sets_the_gauge_and_logs_one_warning_per_process(tmp_path):
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    cache = StubCache()
    cache.hold_tagged_position("BTC/EUR", 0.5)
    cache.hold_tagged_position("ETH/EUR", -0.25)
    cache.set_position("SOL/EUR", 1.5)
    ex = _executor(tmp_path, client=StubClient(cache), config=_cache_config(tmp_path))

    with _executor_errors(logging.WARNING) as records:
        ex._publish_reconciliation_positions()
        ex._publish_reconciliation_positions()

    assert metrics.reconciliation_positions == [2, 2]
    assert [(r.levelno, r.getMessage()) for r in records] == [
        (logging.WARNING, _reconciliation_line("BTC/EUR.KRAKEN-EXTERNAL", 0.5)),
        (logging.WARNING, _reconciliation_line("ETH/EUR.KRAKEN-EXTERNAL", -0.25)),
    ]


def test_a_raise_while_the_warnings_arguments_are_built_leaves_the_warning_to_the_next_read(tmp_path):
    class _ArgumentsReadRaisesOnce(StubCache):
        # The reader reads the position's two orders first, so the third read is the WARNING's arguments'.
        order_reads = 0

        def order(self, client_order_id):
            self.order_reads += 1
            if self.order_reads == 3:
                raise RuntimeError("the order store is not readable")
            return super().order(client_order_id)

    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    cache = _ArgumentsReadRaisesOnce()
    cache.hold_tagged_position("BTC/EUR", 0.5)
    ex = _executor(tmp_path, client=StubClient(cache), config=_cache_config(tmp_path))

    with _executor_errors(logging.WARNING) as records:
        ex._publish_reconciliation_positions()
        assert [(r.levelno, r.getMessage()) for r in records] == [
            (logging.ERROR, "the reconciliation position read raised -- continuing"),
        ]
        assert metrics.reconciliation_positions == []
        ex._publish_reconciliation_positions()

    assert [(r.levelno, r.getMessage()) for r in records[1:]] == [
        (logging.WARNING, _reconciliation_line("BTC/EUR.KRAKEN-EXTERNAL", 0.5)),
    ]
    assert metrics.reconciliation_positions == [1]


def test_the_gauge_falls_to_zero_when_the_position_goes(tmp_path):
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    cache = StubCache()
    cache.hold_tagged_position("BTC/EUR", 0.5)
    clock = _Clock()
    ex = _executor(tmp_path, client=StubClient(cache), config=_cache_config(tmp_path), clock=clock)

    ex.on_timer(clock.now)
    assert metrics.reconciliation_positions == [1]

    cache._external.clear()
    clock.now += executor_module._GATE_REFRESH
    ex.on_timer(clock.now)
    assert metrics.reconciliation_positions == [1, 0]


def test_a_raise_in_the_reconciliation_read_changes_nothing_the_engine_does(tmp_path):
    class _ReaderRaises(StubCache):
        # `_cache_net` reads this accessor by instrument; on the executor's path the reader alone reads it whole.
        def positions_open(self, *, instrument_id=None, **kwargs):
            if instrument_id is None:
                raise RuntimeError("the position store is not readable")
            return super().positions_open(instrument_id=instrument_id, **kwargs)

    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex = _executor(
        tmp_path,
        client=StubClient(_ReaderRaises()),
        config=_cache_config(tmp_path),
        venue_holdings=_VenueHoldings({"BTC/EUR": 0.0}),
    )

    with _executor_errors() as errors:
        settled = ex._settle_positions_from_venue("the startup pass")

    assert settled is True
    assert [r.getMessage() for r in errors] == ["the reconciliation position read raised -- continuing"]
    assert metrics.positions == [("BTC/EUR", 0.0)]


def test_the_read_runs_before_a_book_read_that_fails(tmp_path):
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    cache = StubCache()
    cache.hold_tagged_position("BTC/EUR", 0.5)
    ex = _executor(
        tmp_path,
        client=StubClient(cache),
        config=_cache_config(tmp_path),
        venue_holdings=_VenueHoldings(raises=EngineError("the read failed")),
    )

    assert ex._settle_positions_from_venue("the startup pass") is False
    assert metrics.reconciliation_positions == [1]


def test_the_boundary_read_reads_it_before_its_book(tmp_path):
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=RUNG2 / "cycle-12.json",
        holdings={},
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
        cache=CacheSettings(enabled=True),
    )
    client.cache.hold_tagged_position("BTC/EUR", 0.5)
    ex._venue_holdings._raises = RuntimeError("EAPI:Invalid nonce")

    ex.on_boundary(_RUNG2_12Z)
    ex._draft_cycle_plan(clock.now)

    assert metrics.reconciliation_positions == [1]


def test_an_engine_without_the_cache_publishes_no_series(tmp_path):
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    cache = StubCache()
    cache.hold_tagged_position("BTC/EUR", 0.5)
    ex = _executor(tmp_path, client=StubClient(cache))

    with _executor_errors(logging.WARNING) as records:
        ex._publish_reconciliation_positions()

    assert metrics.reconciliation_positions == []
    assert records == []
