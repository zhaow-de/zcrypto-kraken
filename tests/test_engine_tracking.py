"""The tracking module's arithmetic, and the `engine tracking-report` end-to-end true-positive.

The end-to-end tests read `/mnt/zhao-crypto/engine-journal` and SKIP when that mount is absent --
which it is in CI, so a green CI run has not exercised the command against real journaled
evidence; that run is a workstation gate, run by hand and recorded at closeout.

Replaying three complete ISO weeks through the real builder is slow, so each distinct command line
is invoked ONCE at session scope and the tests read that single run; the runs are read-only, so
sharing them costs no isolation.
"""

import json
import math
import re
import shutil
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import NamedTuple

import polars as pl
import pytest
from typer.testing import CliRunner

import cli.engine.tracking as tracking_module
from cli.__main__ import app
from cli.config import load_config
from cli.engine.accumledger import ACCUM_SCHEMA_VERSION, accum_record_path, write_accum_record
from cli.engine.command import _tracking_note, _tracking_row
from cli.engine.errors import EngineError
from cli.engine.feeders import CycleStages
from cli.engine.journal import to_json
from cli.engine.tracking import (
    Fill,
    OpeningHoldings,
    cost_blend,
    extract_fills,
    paused_boundaries,
    placing_boundaries,
    read_ledger_export,
    realized_drift,
    reconcile_ledger,
    weekly_tracking,
)
from cli.ohlc.dataset import write_parquet
from cli.portfolio.crossfreq_system import CrossfreqSystemConfig
from tests import basket_fixture
from tests.zcrypto_logger import zcrypto_logger_restored

pytestmark = pytest.mark.data

_BOUNDARY = "2026-09-01T00:00:00+00:00"


def _rec(events, *, symbol="BTC/EUR", side="buy", cycle_ts=_BOUNDARY):
    return {
        "schema_version": 2,
        "cycle_ts": cycle_ts,
        "evaluated_at": cycle_ts,
        "level": "full",
        "reasons": [],
        "inputs": {},
        "plans": [],
        "submitted": [
            {
                "plan_id": "p1",
                "intent_index": 0,
                "client_order_id": "O-1",
                "intent": {
                    "symbol": symbol,
                    "side": side,
                    "action": "open",
                    "mode": "spot",
                    "notional_eur": 50.0,
                    "qty": None,
                    "leverage": None,
                },
                "order": {"qty": 0.001},
                "state": "filled",
                "filled_qty": 0.001,
                "events": events,
            }
        ],
    }


def _fill(**kw):
    base = {
        "event": "fill",
        "at": "2026-09-01T00:01:00+00:00",
        "qty": 0.001,
        "px": 50000.0,
        "fee": 0.05,
        "fee_currency": "EUR",
        "liquidity": "MAKER",
        "trade_id": "T-1",
    }
    base.update(kw)
    return base


def _repair(**kw):
    # The shape `executor._reconcile_adopted_rows` journals: no price, no fee, no trade id.
    base = {"event": "reconciled", "at": "2026-09-01T00:02:00+00:00", "qty": 0.002, "venue_filled_qty": 0.003}
    base.update(kw)
    return base


def test_reads_the_venues_own_uppercase_liquidity_and_the_rows_boundary():
    fills, notes = extract_fills([_rec([_fill()])])
    assert notes == []
    f = fills[0]
    assert (f.base, f.side, f.qty, f.px, f.fee, f.liquidity, f.trade_id) == (
        "BTC",
        "buy",
        0.001,
        50000.0,
        0.05,
        "MAKER",
        "T-1",
    )
    # Attribution is the ROW's boundary, not the fill's wall clock: a fill arriving after the
    # boundary belongs to the decision that produced it.
    assert f.boundary == datetime.fromisoformat(_BOUNDARY)
    assert f.at != f.boundary


def test_a_sell_is_carried_as_a_sell():
    fills, _ = extract_fills([_rec([_fill()], side="sell")])
    assert fills[0].side == "sell"


def test_lowercase_liquidity_is_refused_because_the_ledger_never_writes_it():
    with pytest.raises(EngineError, match="liquidity"):
        extract_fills([_rec([_fill(liquidity="maker")])])


def test_a_liquidity_the_enum_cannot_name_aborts():
    # A number reaching the ledger is the defect this refusal exists for; the repo shipped it once.
    with pytest.raises(EngineError, match="liquidity"):
        extract_fills([_rec([_fill(liquidity="1")])])


def test_no_liquidity_side_is_counted_but_unpriced_and_never_aborts():
    fills, notes = extract_fills([_rec([_fill(liquidity="NO_LIQUIDITY_SIDE")])])
    assert len(fills) == 1 and fills[0].fee is None
    assert any("NO_LIQUIDITY_SIDE" in n for n in notes)


def test_a_fill_reporting_no_fee_is_counted_but_unpriced_and_never_aborts():
    fills, notes = extract_fills([_rec([_fill(fee=None, fee_currency=None)])])
    assert [(f.qty, f.fee) for f in fills] == [(0.001, None)]
    assert notes == [
        "a fill on BTC/EUR reports no fee -- excluded from the fee rate, and in the maker/taker share it may duplicate a real fill"
    ]


def test_zeur_is_a_euro():
    fills, notes = extract_fills([_rec([_fill(fee_currency="ZEUR")])])
    assert notes == [] and fills[0].fee == 0.05


def test_a_btc_denominated_fee_disables_pricing_without_aborting():
    fills, notes = extract_fills([_rec([_fill(fee_currency="XXBT")], symbol="ETH/BTC")])
    assert len(fills) == 1 and fills[0].fee is None
    assert any("XXBT" in n for n in notes)


def test_the_btc_quoted_legs_are_excluded_from_the_drift_half_and_counted():
    # select_model_inputs DROPS ETH/BTC and SOL/BTC, so the model's targets are ten EUR bases.
    # Such a fill carries no model base, so it never dates the series' first model-leg fill.
    fills, notes = extract_fills([_rec([_fill()], symbol="ETH/BTC")])
    assert fills[0].base is None
    assert any("ETH/BTC" in n for n in notes)


def test_a_symbol_outside_the_basket_aborts():
    with pytest.raises(EngineError, match="basket"):
        extract_fills([_rec([_fill()], symbol="PEPE/EUR")])


def test_a_side_outside_buy_sell_aborts():
    with pytest.raises(EngineError, match="side"):
        extract_fills([_rec([_fill()], side="flat")])


def test_every_fill_of_every_row_of_every_record_is_read():
    two_rows = _rec([_fill(trade_id="T-1"), _fill(trade_id="T-2")])
    two_rows["submitted"].append({**two_rows["submitted"][0], "client_order_id": "O-2", "events": [_fill(trade_id="T-3")]})
    fills, _ = extract_fills([two_rows, _rec([_fill(trade_id="T-4")], cycle_ts="2026-09-01T04:00:00+00:00")])
    assert [f.trade_id for f in fills] == ["T-1", "T-2", "T-3", "T-4"]


def test_a_venue_repair_is_real_base_quantity_and_is_counted():
    # `_reconcile_adopted_rows` credits its delta to the row's `filled_qty` -- the only non-fill
    # event that does.
    fills, notes = extract_fills([_rec([_repair()])])
    assert len(fills) == 1
    f = fills[0]
    assert (f.base, f.side, f.qty) == ("BTC", "buy", 0.002)
    # No price and no fee exist for a repair, so it is counted but stays out of the cost blend.
    assert f.px is None and f.fee is None
    assert f.liquidity == "NO_LIQUIDITY_SIDE"
    # the repair path matches ledger rows by trade_id, so a repair's must be non-empty and unmistakable.
    assert f.trade_id.startswith("reconciled:") and f.trade_id.endswith(":2026-09-01T00:02:00+00:00")
    assert any("repair" in n and "0.002" in n for n in notes)


def test_a_sell_side_repair_is_carried_as_a_sell():
    # `filled_qty` is a magnitude, so the delta is signed by the ORDER's direction, not its own.
    fills, _ = extract_fills([_rec([_repair()], side="sell")])
    assert fills[0].side == "sell"


def test_a_lifecycle_event_that_moves_no_quantity_is_skipped():
    # Every non-quantity event is journaled as `{"type": <class name>, "at": ...}` with NO "event"
    # key at all (executor._on_detached_event, written with add_filled_qty=0.0). Only "fill" and
    # "reconciled" ever move filled_qty.
    accepted = {"type": "OrderAccepted", "at": "2026-09-01T00:00:30+00:00"}
    fills, notes = extract_fills([_rec([accepted, _fill()])])
    assert [f.trade_id for f in fills] == ["T-1"]
    assert notes == []


def test_a_fill_line_carrying_credited_is_read_by_what_it_moved_the_row():
    """A line carries `credited` beside `qty` where a writer's cap moved the row by less than the fill -- 0.0 for a
    replay of the fill a `reconciled` repair already carried -- and nowhere else. `Fill.credited` is that figure, or
    `qty` where the line carries none, while `qty` stays the blend's weight and the venue's figure; a repair's is its
    own quantity."""
    fills, _ = extract_fills([_rec([_repair(), _fill(credited=0.0), _fill(trade_id="T-2", at="2026-09-01T00:03:00+00:00")])])
    assert [(f.trade_id[:10], f.qty, f.credited) for f in fills] == [
        ("reconciled", 0.002, 0.002),
        ("T-1", 0.001, 0.0),
        ("T-2", 0.001, 0.001),
    ]


# --- realized drift, ISO weeks, and the rung boundary ---------------------------------------------

_MINIMUMS = {"BTC": (0.00005, 0.45)}


def _stage(ts, *, weight=1.0, close=50000.0):
    # A1 alone carries the book, so `weight=0.0` is a cycle with no active sleeve.
    return CycleStages(
        cycle_ts=datetime.fromisoformat(ts),
        sleeve_positions={"B": {"BTC": 0.0}, "A1": {"BTC": weight}, "A2": {"BTC": 0.0}},
        combined={},
        capped={},
        limited={},
        final={"BTC": weight},
        multiplier=1.0,
        closes={"BTC": close},
        cap_bound=False,
    )


def _after(stages, btc):
    """The book `btc` -- one figure, or one per stage -- journaled at each stage's next boundary."""
    figures = btc if isinstance(btc, list) else [btc] * len(stages)
    return {s.cycle_ts + timedelta(hours=4): {"BTC": q} for s, q in zip(stages, figures, strict=True)}


def _mk(boundary, qty, side="buy", px=50000.0, credited=None):
    b = datetime.fromisoformat(boundary)
    return Fill(b, b, "BTC", side, qty, px, 0.05, "MAKER", f"T-{boundary}-{side}", credited=credited)


def test_a_book_on_the_target_leaves_zero_drift():
    # NAV 1000 at 50k -> target 0.02 BTC.
    stages = [_stage("2026-08-31T00:00:00+00:00")]
    out = realized_drift(stages, 1000.0, books=_after(stages, 0.02))
    assert out["cycles"][0]["drift_bps"] == pytest.approx(0.0)


def test_a_cycle_is_scored_against_the_next_boundarys_book_not_its_own():
    """00Z's own book, read before its trading, holds nothing; 04Z's holds the 0.02 BTC target 00Z's trading bought. 00Z
    reads 0 bps against 04Z's book, where its own would read the whole NAV, 10000."""
    stages = [_stage("2026-08-31T00:00:00+00:00"), _stage("2026-08-31T04:00:00+00:00")]
    books = {stages[0].cycle_ts: {"BTC": 0.0}, **_after(stages, 0.02)}
    out = realized_drift(stages, 1000.0, books=books)
    assert [r["drift_bps"] for r in out["cycles"]] == [pytest.approx(0.0), pytest.approx(0.0)]


def test_a_cycle_whose_next_boundary_journaled_no_book_is_unscored_not_read_as_flat():
    """04Z's draft journals no book -- its venue read failed -- so 00Z is not scored, where a flat read would put the
    whole NAV, 10000 bps, on it; 04Z, with no next boundary at all, is not scored either."""
    stages = [_stage("2026-08-31T00:00:00+00:00"), _stage("2026-08-31T04:00:00+00:00")]
    out = realized_drift(stages, 1000.0, books={stages[0].cycle_ts: {"BTC": 0.0}})
    assert out["cycles"] == []
    assert out["unscored"] == ["2026-08-31T00:00:00+00:00", "2026-08-31T04:00:00+00:00"]


def test_a_book_missing_a_model_leg_is_refused():
    stages = [_stage("2026-08-31T00:00:00+00:00")]
    with pytest.raises(EngineError, match="carries no BTC"):
        realized_drift(stages, 1000.0, books={stages[0].cycle_ts + timedelta(hours=4): {"ETH": 0.5}})


_OPENING_BIRTH = "2026-11-09T00:00:00+00:00"


def _opening_doc() -> dict:
    return {
        "schema_version": 1,
        "birth": _OPENING_BIRTH,
        "rows": [
            {
                "base": base,
                "codes": [f"X{base}" if base == "BTC" else base],
                "balance": 0.25 if base == "BTC" else 0.0,
                "close": 100.0,
            }
            for base in ("ADA", "AVAX", "BTC", "DOGE", "DOT", "ETH", "LINK", "LTC", "SOL", "XRP")
        ],
    }


def _flipped(field: str, value) -> dict:
    """The valid record with one field set or added: a top-level key, `rows.<i>.<key>`, or `rows` mapped by a
    function."""
    doc = _opening_doc()
    if field.startswith("rows."):
        _, index, key = field.split(".")
        doc["rows"][int(index)][key] = value
    elif field == "rows":
        doc["rows"] = value(doc["rows"])
    else:
        doc[field] = value
    return doc


_OPENING_REFUSALS = [
    ("schema_version", lambda: _flipped("schema_version", 2), "schema_version", "2"),
    ("an extra key", lambda: _flipped("written_by", "hand"), "keys", "written_by"),
    ("a duplicated row", lambda: _flipped("rows", lambda rows: [*rows, dict(rows[0])]), "one per basket base", None),
    ("a row's extra key", lambda: _flipped("rows.2.note", "residual"), "has keys other than", "residual"),
    ("codes a string", lambda: _flipped("rows.2.codes", "XXBT"), "codes", "XXBT"),
    ("codes holding a number", lambda: _flipped("rows.2.codes", [7]), "codes", "7"),
    ("a negative balance", lambda: _flipped("rows.2.balance", -0.125), "balance", "-0.125"),
    ("a balance not finite", lambda: _flipped("rows.2.balance", math.nan), "balance", "nan"),
    ("a close at zero", lambda: _flipped("rows.2.close", 0.0), "close", None),
    ("a close not finite", lambda: _flipped("rows.2.close", math.inf), "close", "inf"),
    ("a birth off the 4-hourly grid", lambda: _flipped("birth", "2026-11-09T01:00:00+00:00"), "birth", "01:00"),
    ("a naive birth", lambda: _flipped("birth", "2026-11-09T00:00:00"), "birth", "2026-11-09"),
]


def test_parse_opening_holdings_refuses_a_record_it_cannot_stand_behind():
    """Each refusal above, one flipped field of a valid record at a time."""
    parsed = tracking_module.parse_opening_holdings(_opening_doc())
    assert parsed.birth == datetime.fromisoformat(_OPENING_BIRTH) and parsed.held["BTC"] == 0.25
    assert sorted(parsed.held) == ["ADA", "AVAX", "BTC", "DOGE", "DOT", "ETH", "LINK", "LTC", "SOL", "XRP"]
    for what, build, names, value in _OPENING_REFUSALS:
        with pytest.raises(EngineError, match=names) as refused:
            tracking_module.parse_opening_holdings(build())
        assert value is None or value not in str(refused.value), (what, str(refused.value))


def test_a_price_move_moves_realized_drift_and_that_is_the_signal():
    # Held 0.02 BTC, close 50k -> 60k, NAV pinned at 1000: target falls to 0.016667 while held
    # stays put -> 0.003333 BTC * 60000 = 200 EUR = 2000 bps. An engine that kept placing would
    # have re-placed; one that stopped accumulates exactly this. It is the measurement, not a bug.
    stages = [_stage("2026-08-31T00:00:00+00:00"), _stage("2026-08-31T04:00:00+00:00", close=60000.0)]
    out = realized_drift(stages, 1000.0, books=_after(stages, 0.02))
    assert out["cycles"][0]["drift_bps"] == pytest.approx(0.0)
    assert out["cycles"][1]["drift_bps"] == pytest.approx(2000.0)


def test_a_short_book_is_read_signed():
    # Short 0.01 BTC against a 0.02 target is 0.03 BTC off, 1500 EUR or 15000 bps; read unsigned, it is 0.01 off and 5000.
    stages = [_stage("2026-08-31T00:00:00+00:00")]
    out = realized_drift(stages, 1000.0, books=_after(stages, -0.01))
    assert out["cycles"][0]["drift_bps"] == pytest.approx(15000.0)


def test_a_book_keyed_in_another_offset_is_one_instant():
    # 06:00+02:00 is 04:00Z, the boundary after 00:00Z: the books are keyed by instant, never by isoformat text.
    stages = [_stage("2026-08-31T00:00:00+00:00")]
    out = realized_drift(stages, 1000.0, books={datetime.fromisoformat("2026-08-31T06:00:00+02:00"): {"BTC": 0.02}})
    assert out["cycles"][0]["drift_bps"] == pytest.approx(0.0)


def test_realized_drift_without_books_is_a_type_error_not_an_unscored_window():
    with pytest.raises(TypeError, match="books"):
        realized_drift([_stage("2026-08-31T00:00:00+00:00")], 1000.0)


def test_weekly_tracking_without_books_is_a_type_error_not_an_undecided_week():
    with pytest.raises(TypeError, match="books"):
        weekly_tracking([_stage("2026-08-31T00:00:00+00:00")], [], _MINIMUMS, 1000.0)


def test_an_empty_window_answers_nan_rather_than_none():
    out = realized_drift([], 1000.0, books={})
    assert math.isnan(out["median_drift_bps"]) and math.isnan(out["p95_drift_bps"])


def test_a_partial_iso_week_is_marked_and_carries_no_verdict():
    out = weekly_tracking([_stage("2026-08-31T00:00:00+00:00")], [], _MINIMUMS, 1000.0, books={})
    wk = out["weeks"][0]
    assert (wk["iso_week"], wk["complete"], wk["within_band"]) == ("2026-W36", False, None)
    assert out["verdict"] == "insufficient-data"


def test_no_data_means_the_series_never_started_not_a_quiet_week():
    # THE BLOCKER THIS PINS: an engine that stops placing is maximal tracking error, and is
    # exactly what a tracking-error trip exists to catch. A quiet week must carry a NUMBER.
    stages = [_stage(f"2026-08-31T{h:02d}:00:00+00:00") for h in (0, 4, 8, 12, 16, 20)] + [
        _stage(f"2026-09-07T{h:02d}:00:00+00:00") for h in (0, 4, 8, 12, 16, 20)
    ]
    out = weekly_tracking(stages, [_mk("2026-08-31T00:00:00+00:00", 0.02)], _MINIMUMS, 1000.0, books=_after(stages, 0.02))
    weeks = {w["iso_week"]: w for w in out["weeks"]}
    assert weeks["2026-W36"]["realized_mean_bps"] is not None
    assert weeks["2026-W37"]["realized_mean_bps"] is not None, "a quiet week is not 'no data'"


def test_before_any_fill_the_series_has_not_started():
    out = weekly_tracking([_stage("2026-08-31T00:00:00+00:00")], [], _MINIMUMS, 1000.0, books={})
    assert out["weeks"][0]["realized_mean_bps"] is None


def test_weekly_tracking_starts_the_series_at_the_opening_birth():
    # NAV 1000 at 50k and weight 1: a target of 0.02 BTC. The series is born at 08Z, whose trading leaves the book on target;
    # 12Z's close of 60k re-prices the 0.02 held against a target of 0.01667, EUR 200 or 2000 bps -- a mean of 1000 over the
    # series' two cycles. 00Z and 04Z, off target, are an earlier series', and so is the 00Z fill.
    stages = [_stage(f"2026-08-31T{h:02d}:00:00+00:00") for h in (0, 4, 8)] + [_stage("2026-08-31T12:00:00+00:00", close=60000.0)]
    fills = [_mk("2026-08-31T00:00:00+00:00", 0.01), _mk("2026-08-31T08:00:00+00:00", 0.005)]
    opening = OpeningHoldings(birth=datetime.fromisoformat("2026-08-31T08:00:00+00:00"), held={"BTC": 0.015})
    books = _after(stages, [0.5, 0.5, 0.02, 0.02])
    (week,) = weekly_tracking(stages, fills, _MINIMUMS, 1000.0, opening=opening, books=books)["weeks"]
    assert week["realized_mean_bps"] == pytest.approx(1000.0)
    assert week["cycles"] == 2


def _full_week(monday="2026-08-31", **kw):
    # 42 stages = 6 boundaries x 7 days, so `partial` is False and the rung rule is the ONLY
    # thing that can make the week ineligible. A one-stage week is partial and would pass this
    # test with the rung rule deleted.
    day = date.fromisoformat(monday)
    return [_stage(f"{day + timedelta(days=d)}T{h:02d}:00:00+00:00", **kw) for d in range(7) for h in (0, 4, 8, 12, 16, 20)]


# Eligibility fails closed, so every band/verdict fixture must DECLARE its weeks rung 3 -- the
# rung rule is not what those tests are about, and leaving it absent would make each of them pass
# for the wrong reason (nothing decided at all).
_RUNGS = {"2026-W36": 3, "2026-W37": 3, "2026-W38": 3}


def _on_target(stages, nav=1000.0):
    """The series started by a fill at the first boundary, and the book each cycle's trading left exactly on its target ->
    realized drift 0. Returns (fills, books)."""
    first = stages[0]
    fill = Fill(first.cycle_ts, first.cycle_ts, "BTC", "buy", 0.02, first.closes["BTC"], 0.05, "MAKER", "T-first")
    return [fill], _after(stages, [(nav * st.final["BTC"]) / st.closes["BTC"] for st in stages])


def test_three_complete_weeks_within_band_read_pass():
    # The only test that reaches a `pass` verdict -- without it the _GATE_MIN_WEEKS probe has
    # nothing to fail against, since every other fixture yields insufficient-data either way.
    stages = _full_week("2026-08-31") + _full_week("2026-09-07") + _full_week("2026-09-14")
    fills, books = _on_target(stages)
    out = weekly_tracking(stages, fills, _MINIMUMS, 1000.0, rung_by_week=_RUNGS, books=books)
    assert out["complete_gate_eligible_weeks"] == 3
    assert out["verdict"] == "pass"


def test_a_week_holding_a_cycle_with_no_book_after_it_carries_no_realized_mean():
    """The three passing weeks with the book after one W37 cycle missing -- its next boundary's venue read failed: W37
    carries no realized mean and names that cycle, so two weeks decide and the verdict waits."""
    stages = _full_week("2026-08-31") + _full_week("2026-09-07") + _full_week("2026-09-14")
    fills, books = _on_target(stages)
    books[stages[50].cycle_ts + timedelta(hours=4)] = None
    out = weekly_tracking(stages, fills, _MINIMUMS, 1000.0, rung_by_week=_RUNGS, books=books)
    weeks = {w["iso_week"]: w for w in out["weeks"]}
    assert weeks["2026-W37"]["realized_mean_bps"] is None and weeks["2026-W37"]["within_band"] is None
    assert weeks["2026-W37"]["unscored_from"] == stages[50].cycle_ts.isoformat()
    assert weeks["2026-W36"]["unscored_from"] is None and weeks["2026-W36"]["within_band"] is True
    assert out["complete_gate_eligible_weeks"] == 2 and out["verdict"] == "insufficient-data"


def test_two_complete_weeks_are_not_enough_for_a_verdict():
    # Pins the gate minimum from BELOW; the three-week test pins it only from above. Lowered, these
    # two in-band weeks read `pass` on less evidence than the gate requires, and no other fixture
    # notices: every remaining one has `decided == []`, which is short of any threshold.
    stages = _full_week("2026-08-31") + _full_week("2026-09-07")
    fills, books = _on_target(stages)
    out = weekly_tracking(stages, fills, _MINIMUMS, 1000.0, rung_by_week=_RUNGS, books=books)
    assert out["complete_gate_eligible_weeks"] == 2
    assert out["verdict"] == "insufficient-data"


def _uneven_week(monday):
    # 42 cycles, three of them at ten times the others' weight. A flat week has ONE distinct floor
    # value, which makes its p95 and its median the same number and the band's edge unprovable;
    # here the p95 (nearest rank: the 40th of 42) is 1.0 bps while the median stays at 0.1.
    week = _full_week(monday, weight=1e-5)
    return week[:-3] + [_stage(s.cycle_ts.isoformat(), weight=1e-4) for s in week[-3:]]


def _light_weeks():
    # Three complete weeks whose floor never places: weight 1e-5 puts the target at 2e-7 BTC, under
    # the 0.00005 ordermin and the 0.45 costmin, so every cycle's floor drift is a flat 0.1 bps.
    # Non-zero on BOTH sides is what a fixture needs before it can say anything about a comparison.
    return _full_week("2026-08-31", weight=1e-5) + _full_week("2026-09-07", weight=1e-5) + _full_week("2026-09-14", weight=1e-5)


def test_a_realized_mean_strictly_inside_the_floor_band_reads_pass():
    # A book of 1e-9 BTC against a 2e-7 target leaves the realized side at 0.0995 bps -- inside
    # a 0.1 floor, and inside it strictly. `<=` reads True here and `>=` reads False, which is the
    # only thing in the suite that pins which way the band comparison runs.
    stages = _light_weeks()
    out = weekly_tracking(
        stages, [_mk("2026-08-31T00:00:00+00:00", 1e-9)], _MINIMUMS, 1000.0, rung_by_week=_RUNGS, books=_after(stages, 1e-9)
    )
    wk = out["weeks"][0]
    assert wk["floor_p95_bps"] == pytest.approx(0.1)
    assert wk["realized_mean_bps"] == pytest.approx(0.0995)
    assert wk["within_band"] is True
    assert out["verdict"] == "pass"


def test_a_realized_mean_outside_the_floor_band_reads_fail():
    # The only fixture that reaches `fail`. Same non-placing 0.1 bps floor; a 0.02 BTC book against a
    # 2e-7 target is vastly over-deployed at 9999.9 bps.
    stages = _light_weeks()
    out = weekly_tracking(
        stages, [_mk("2026-08-31T00:00:00+00:00", 0.02)], _MINIMUMS, 1000.0, rung_by_week=_RUNGS, books=_after(stages, 0.02)
    )
    assert out["weeks"][0]["realized_mean_bps"] == pytest.approx(9999.9)
    assert all(w["within_band"] is False for w in out["weeks"])
    assert out["verdict"] == "fail"


def test_the_bands_edge_is_the_floors_p95_not_its_median():
    # The realized mean lands at 0.1638 -- inside the p95 edge at 1.0, outside a median edge at 0.1 --
    # so the two statistics return opposite verdicts on identical data.
    stages = _uneven_week("2026-08-31") + _uneven_week("2026-09-07") + _uneven_week("2026-09-14")
    out = weekly_tracking(
        stages, [_mk("2026-08-31T00:00:00+00:00", 1e-9)], _MINIMUMS, 1000.0, rung_by_week=_RUNGS, books=_after(stages, 1e-9)
    )
    wk = out["weeks"][0]
    assert wk["floor_p95_bps"] == pytest.approx(1.0)
    assert wk["realized_mean_bps"] == pytest.approx(0.1637857142857143)
    assert out["verdict"] == "pass"  # a median edge would read `fail` on the same numbers


def test_a_week_straddling_the_first_fill_is_measured_but_not_gate_eligible():
    # The twenty pre-fill cycles hold nothing and each contribute the full 10000 bps, so a complete
    # week whose trading starts inside it reads 4761.9 -- an artefact of WHEN trading began, not of
    # tracking, and it would bias the first live week toward `fail`. Ruled like a partial week:
    # reported, excluded from the verdict. `complete` is True, so only the straddle rule can do it.
    stages = _full_week("2026-08-31")
    books = _after(stages, [0.0] * 20 + [0.02] * 22)
    out = weekly_tracking(stages, [_mk(stages[20].cycle_ts.isoformat(), 0.02)], _MINIMUMS, 1000.0, rung_by_week=_RUNGS, books=books)
    wk = out["weeks"][0]
    # rung 3 AND complete, so the straddle rule is the only remaining way to make it ineligible.
    assert wk["complete"] is True and wk["rung"] == 3
    assert wk["realized_mean_bps"] == pytest.approx(4761.9047619047615)
    assert wk["gate_eligible"] is False and wk["within_band"] is None
    assert out["complete_gate_eligible_weeks"] == 0


def test_with_no_rung_boundary_nothing_is_gate_eligible():
    # THE SAFE DIRECTION, and the one an earlier draft inverted: absent operator input, a complete
    # week must NOT count toward the verdict. The measurement half still runs -- withholding the
    # verdict is safe, withholding the numbers is merely unhelpful.
    stages = _full_week("2026-08-31")
    fills, books = _on_target(stages)
    out = weekly_tracking(stages, fills, _MINIMUMS, 1000.0, books=books)
    wk = out["weeks"][0]
    assert wk["complete"] is True and wk["rung"] is None and wk["gate_eligible"] is False
    assert wk["floor_p95_bps"] is not None and wk["realized_mean_bps"] is not None
    assert out["complete_gate_eligible_weeks"] == 0 and out["verdict"] == "insufficient-data"


def test_a_rung_2_week_is_measured_but_not_gate_eligible():
    # Given a FILL, so the exclusion is what makes it ineligible -- without one this test would
    # pass with the rung-2 rule entirely removed.
    stages = _full_week("2026-08-31")
    fills, books = _on_target(stages)
    out = weekly_tracking(stages, fills, _MINIMUMS, 1000.0, rung_by_week={"2026-W36": 2}, books=books)  # explicitly 2, not absent
    wk = out["weeks"][0]
    assert wk["complete"] is True, "a partial week would be ineligible whatever the rung rule"
    assert wk["rung"] == 2 and wk["gate_eligible"] is False
    assert wk["floor_p95_bps"] is not None
    assert out["complete_gate_eligible_weeks"] == 0


def _a1_then_flat(monday):
    # Monday to Thursday on A1, flat from Friday 00Z: the 24 active cycles' floor is 0.1 bps but for two at 1.0, a p95 of
    # 1.0 over them and of 0.1 over all 42, whose 18 flat cycles' floor is 0.
    week = _full_week(monday, weight=1e-5)
    return (
        week[:22]
        + [_stage(s.cycle_ts.isoformat(), weight=1e-4) for s in week[22:24]]
        + [_stage(s.cycle_ts.isoformat(), weight=0.0) for s in week[24:]]
    )


def _a1_then_flat_books(stages):
    # 1e-9 BTC after each active cycle and 2e-5 after each flat one, EUR 1 of dust against a zero target: the active
    # cycles' mean is 0.1745 bps, inside the 1.0 floor, and over all 42 it would be 4.385, outside it.
    return _after(stages, [1e-9] * 24 + [2e-5] * 18)


def test_a_week_mixing_active_and_flat_cycles_scores_the_active_ones_alone():
    stages = _a1_then_flat("2026-08-31")
    fills = [_mk("2026-08-31T00:00:00+00:00", 1e-9)]
    out = weekly_tracking(stages, fills, _MINIMUMS, 1000.0, rung_by_week=_RUNGS, books=_a1_then_flat_books(stages))
    (wk,) = out["weeks"]
    assert (wk["cycles"], wk["flat"]) == (42, 18)
    assert wk["floor_p95_bps"] == pytest.approx(1.0)
    assert wk["realized_mean_bps"] == pytest.approx(0.1745)
    assert wk["within_band"] is True and out["complete_gate_eligible_weeks"] == 1
    assert _tracking_row(wk).split()[:3] == ["2026-W36", "42", "18"]
    assert _tracking_note(wk) == ""


def test_a_flat_cycle_with_no_book_after_it_withholds_nothing():
    stages = _a1_then_flat("2026-08-31")
    books = _a1_then_flat_books(stages)
    books[stages[30].cycle_ts + timedelta(hours=4)] = None
    out = weekly_tracking(stages, [_mk("2026-08-31T00:00:00+00:00", 1e-9)], _MINIMUMS, 1000.0, rung_by_week=_RUNGS, books=books)
    (wk,) = out["weeks"]
    assert wk["unscored_from"] is None
    assert wk["realized_mean_bps"] == pytest.approx(0.1745)


def test_a_wholly_flat_week_is_measured_not_decided_and_counts_toward_no_verdict():
    # Scored, the third week's dust, 10 bps against its zero floor, would make it the third decided week and the verdict `fail`.
    stages = _full_week("2026-08-31") + _full_week("2026-09-07") + _full_week("2026-09-14", weight=0.0)
    fills, books = _on_target(stages)
    books.update(_after(stages[84:], 2e-5))
    out = weekly_tracking(stages, fills, _MINIMUMS, 1000.0, rung_by_week=_RUNGS, books=books)
    flat = out["weeks"][2]
    assert (flat["iso_week"], flat["cycles"], flat["flat"], flat["within_band"]) == ("2026-W38", 42, 42, None)
    assert [w["flat"] for w in out["weeks"]] == [0, 0, 42]
    assert flat["realized_mean_bps"] is None and math.isnan(flat["floor_p95_bps"])
    assert _tracking_note(flat) == "no cycle with an active sleeve -- measured, not decided"
    assert out["complete_gate_eligible_weeks"] == 2 and out["verdict"] == "insufficient-data"


def test_a_week_with_no_flat_cycle_is_scored_as_before():
    # Each cycle's one active sleeve is B, A1 and A2 in turn: no cycle is flat, so the week reads the figures
    # `test_the_bands_edge_is_the_floors_p95_not_its_median` pins.
    names = ("B", "A1", "A2")
    stages = [
        replace(s, sleeve_positions={name: {"BTC": s.final["BTC"] if name == names[i % 3] else 0.0} for name in names})
        for i, s in enumerate(_uneven_week("2026-08-31"))
    ]
    out = weekly_tracking(
        stages, [_mk("2026-08-31T00:00:00+00:00", 1e-9)], _MINIMUMS, 1000.0, rung_by_week=_RUNGS, books=_after(stages, 1e-9)
    )
    (wk,) = out["weeks"]
    assert wk["flat"] == 0
    assert wk["floor_p95_bps"] == pytest.approx(1.0)
    assert wk["realized_mean_bps"] == pytest.approx(0.1637857142857143)
    assert wk["within_band"] is True


# --- the boundaries that placed: each cycle plan's own orders that Kraken took --------------------


def _plan_row(plan_id, events):
    return _rec(events)["submitted"][0] | {"plan_id": plan_id}


def _exec_doc(cycle_ts, rows):
    return _rec([], cycle_ts=cycle_ts) | {"submitted": rows}


def _placing_at(stages, *indices):
    return {stages[i].cycle_ts: 1 for i in indices}


_ACCEPTED = {"type": "OrderAccepted", "at": "2026-09-01T00:00:30+00:00"}


def test_placing_boundaries_counts_the_cycle_plans_acknowledged_orders_alone():
    # 00Z: its own plan's acceptance and fill count; a drill's, a rejection and a row with no event do not. 04Z: a local
    # denial alone. 08Z: a repaired fill, what a restart's reconciliation journals.
    rejected = {"type": "OrderRejected", "at": "2026-09-01T00:00:31+00:00"}
    denied = {"type": "OrderDenied", "at": "2026-09-01T04:00:30+00:00"}
    records = [
        _exec_doc(
            "2026-09-01T00:00:00+00:00",
            [
                _plan_row("r3-20260901-00", [_ACCEPTED]),
                _plan_row("r3-20260901-00", [_fill()]),
                _plan_row("drill-1", [_ACCEPTED, _fill(trade_id="T-2")]),
                _plan_row("r3-20260901-00", [rejected]),
                _plan_row("r3-20260901-00", []),
            ],
        ),
        _exec_doc("2026-09-01T04:00:00+00:00", [_plan_row("r3-20260901-04", [denied])]),
        _exec_doc("2026-09-01T08:00:00+00:00", [_plan_row("r3-20260901-08", [_repair()])]),
    ]
    assert placing_boundaries(records) == {
        datetime(2026, 9, 1, 0, tzinfo=UTC): 2,
        datetime(2026, 9, 1, 4, tzinfo=UTC): 0,
        datetime(2026, 9, 1, 8, tzinfo=UTC): 1,
    }


def test_a_cycle_plan_row_filed_under_another_boundary_is_refused():
    records = [_exec_doc("2026-09-01T04:00:00+00:00", [_plan_row("r3-20260901-00", [_ACCEPTED])])]
    with pytest.raises(EngineError, match="files a row of plan 'r3-20260901-00', not its own 'r3-20260901-04'"):
        placing_boundaries(records)


def test_a_week_with_exactly_the_floors_placing_boundaries_decides():
    # Thursday 00Z's cycle plan placed nothing, and the next Monday is the next week's.
    stages = _full_week("2026-08-31")
    fills, books = _on_target(stages)
    placing = _placing_at(stages, 0, 6, 12) | {stages[18].cycle_ts: 0, datetime(2026, 9, 7, tzinfo=UTC): 1}
    out = weekly_tracking(stages, fills, _MINIMUMS, 1000.0, rung_by_week=_RUNGS, books=books, placing=placing, min_placing=3)
    (wk,) = out["weeks"]
    assert (wk["placing_boundaries"], wk["placing_floor"], wk["within_band"]) == (3, 3, True)
    assert out["min_placing_boundaries"] == 3
    assert out["complete_gate_eligible_weeks"] == 1 and out["verdict"] == "insufficient-data"


def test_a_week_one_placing_boundary_short_is_measured_not_decided():
    # Two of its own boundaries placed, Monday 00Z with two rows. Each would make a third: Monday's rows counted apart,
    # Thursday 00Z's count of 0 counted, or the next Monday's placing counted in this week.
    stages = _full_week("2026-08-31")
    fills, books = _on_target(stages)
    placing = {stages[0].cycle_ts: 2, stages[6].cycle_ts: 1, stages[18].cycle_ts: 0, datetime(2026, 9, 7, tzinfo=UTC): 1}
    out = weekly_tracking(stages, fills, _MINIMUMS, 1000.0, rung_by_week=_RUNGS, books=books, placing=placing, min_placing=3)
    (wk,) = out["weeks"]
    assert (wk["placing_boundaries"], wk["placing_floor"], wk["within_band"]) == (2, 3, None)
    assert wk["realized_mean_bps"] == pytest.approx(0.0, abs=1e-6)
    assert out["complete_gate_eligible_weeks"] == 0


def test_a_placing_floor_with_no_execution_records_is_refused():
    stages = _full_week("2026-08-31")
    fills, books = _on_target(stages)
    with pytest.raises(EngineError, match="no placing count was handed"):
        weekly_tracking(stages, fills, _MINIMUMS, 1000.0, rung_by_week=_RUNGS, books=books, min_placing=3)


def test_paused_boundaries_reads_the_engine_disarmed_its_kill_latched_or_its_day_held():
    # Each record's level and reasons as the engine journals them: 08Z the arm file off beside a restart hold, 00Z the kill
    # latched, 04Z the config unarmed, 16Z the day hold; a restart hold alone and a free boundary are no pause.
    def gated(cycle_ts, level, *reasons):
        return _exec_doc(cycle_ts, []) | {"level": level, "reasons": list(reasons)}

    records = [
        gated("2026-09-01T08:00:00+00:00", "none", "arm_file_absent", "restart_hold"),
        gated("2026-09-01T00:00:00+00:00", "none", "kill_switch"),
        gated("2026-09-01T04:00:00+00:00", "none", "config_not_armed"),
        gated("2026-09-01T12:00:00+00:00", "reduce_only", "restart_hold"),
        gated("2026-09-01T16:00:00+00:00", "reduce_only", "daily_loss_hold"),
        gated("2026-09-01T20:00:00+00:00", "full"),
    ]
    assert paused_boundaries(records, {}) == [datetime(2026, 9, 1, h, tzinfo=UTC) for h in (0, 4, 8, 16)]


def test_paused_boundaries_reads_a_boundarys_own_draft_never_a_starts_restamp():
    # 00Z drafted inside a pause under a standing restart hold, stamped seconds after its cycle completed: paused. 08Z drafted
    # armed and re-stamped at 10:29:04Z by a start inside a pause that spanned no boundary: not paused. 12Z's day hold, stamped
    # by a sell submitted late in its window with no restart hold: paused. 16Z, a restart hold's stamp with no completion read:
    # read as it stands.
    def stamped(cycle_ts, evaluated_at, level, *reasons):
        return _exec_doc(cycle_ts, []) | {"evaluated_at": evaluated_at, "level": level, "reasons": list(reasons)}

    records = [
        stamped("2026-09-01T00:00:00+00:00", "2026-09-01T00:01:45+00:00", "none", "arm_file_absent", "restart_hold"),
        stamped("2026-09-01T08:00:00+00:00", "2026-09-01T10:29:04+00:00", "none", "arm_file_absent", "restart_hold"),
        stamped("2026-09-01T12:00:00+00:00", "2026-09-01T13:40:00+00:00", "reduce_only", "daily_loss_hold"),
        stamped("2026-09-01T16:00:00+00:00", "2026-09-01T18:29:00+00:00", "none", "kill_switch", "restart_hold"),
    ]
    completed = {datetime(2026, 9, 1, h, tzinfo=UTC): datetime(2026, 9, 1, h, 1, 43, tzinfo=UTC) for h in (0, 8, 12)}
    assert paused_boundaries(records, completed) == [datetime(2026, 9, 1, h, tzinfo=UTC) for h in (0, 12, 16)]


def test_paused_boundaries_reads_a_restart_hold_stamp_to_five_minutes_past_completion_and_drops_one_after():
    records = [
        _exec_doc(ts, []) | {"evaluated_at": at, "level": "none", "reasons": ["arm_file_absent", "restart_hold"]}
        for ts, at in (
            ("2026-09-01T00:00:00+00:00", "2026-09-01T00:06:42+00:00"),
            ("2026-09-01T04:00:00+00:00", "2026-09-01T04:06:44+00:00"),
        )
    ]
    completed = {datetime(2026, 9, 1, h, tzinfo=UTC): datetime(2026, 9, 1, h, 1, 43, tzinfo=UTC) for h in (0, 4)}
    assert paused_boundaries(records, completed) == [datetime(2026, 9, 1, 0, tzinfo=UTC)]


def test_a_week_with_a_paused_boundary_is_measured_not_decided_where_a_floor_applies():
    # Three of its own boundaries placed and the book on target, but Thursday 00Z journals a pause, and the next Monday's is
    # the next week's. Without a floor the week decides on its drift alone.
    stages = _full_week("2026-08-31")
    fills, books = _on_target(stages)
    placing = _placing_at(stages, 0, 6, 12)
    paused = [stages[18].cycle_ts, datetime(2026, 9, 7, tzinfo=UTC)]
    floored = weekly_tracking(
        stages, fills, _MINIMUMS, 1000.0, rung_by_week=_RUNGS, books=books, placing=placing, min_placing=3, paused=paused
    )
    (wk,) = floored["weeks"]
    assert (wk["placing_boundaries"], wk["within_band"], wk["paused_at"]) == (3, None, [stages[18].cycle_ts.isoformat()])
    unfloored = weekly_tracking(stages, fills, _MINIMUMS, 1000.0, rung_by_week=_RUNGS, books=books, placing=placing, paused=paused)
    (wk,) = unfloored["weeks"]
    assert (wk["within_band"], wk["paused_at"]) == (True, [])


def test_a_week_short_of_the_placing_floor_says_so_in_its_row():
    stages = _full_week("2026-08-31")
    fills, books = _on_target(stages)
    placing = _placing_at(stages, 0, 6)
    out = weekly_tracking(stages, fills, _MINIMUMS, 1000.0, rung_by_week=_RUNGS, books=books, placing=placing, min_placing=3)
    (wk,) = out["weeks"]
    assert _tracking_note(wk) == "2 of the 3 placing boundaries a decided week needs -- measured, not decided"
    assert _tracking_row(wk).split()[:4] == ["2026-W36", "42", "0", "2"]


def test_a_short_week_above_its_floor_p95_says_so_in_its_row():
    # Two placing boundaries, and a book that never followed its target: its mean above its floor p95.
    stages = _full_week("2026-08-31")
    fills, _ = _on_target(stages)
    placing = _placing_at(stages, 0, 6)
    out = weekly_tracking(
        stages, fills, _MINIMUMS, 1000.0, rung_by_week=_RUNGS, books=_after(stages, 0.0), placing=placing, min_placing=3
    )
    (wk,) = out["weeks"]
    assert wk["within_band"] is None and wk["realized_mean_bps"] > wk["floor_p95_bps"]
    assert _tracking_note(wk) == (
        "2 of the 3 placing boundaries a decided week needs -- measured, not decided; "
        "its mean above its floor p95 brings a checkpoint for the owner's word"
    )


def test_a_week_holding_a_paused_boundary_says_so_in_its_row():
    # Short of the floor and off target, so the floor's note and the checkpoint would name it, but Thursday 00Z journals a
    # pause: the row names the pause alone.
    stages = _full_week("2026-08-31")
    fills, _ = _on_target(stages)
    out = weekly_tracking(
        stages,
        fills,
        _MINIMUMS,
        1000.0,
        rung_by_week=_RUNGS,
        books=_after(stages, 0.0),
        placing=_placing_at(stages, 0, 6),
        min_placing=3,
        paused=[stages[18].cycle_ts],
    )
    (wk,) = out["weeks"]
    assert wk["within_band"] is None and wk["realized_mean_bps"] > wk["floor_p95_bps"]
    assert _tracking_note(wk) == (
        "paused at 1 of its boundaries, the engine disarmed, its kill latched or its day hold set, the first "
        "2026-09-03T00:00:00+00:00 -- measured, not decided"
    )


def _cf(liquidity="MAKER", qty=1.0, px=100.0, fee=0.1, base="BTC"):
    b = datetime.fromisoformat("2026-08-31T00:00:00+00:00")
    return Fill(b, b, base, "buy", qty, px, fee, liquidity, "T-1")


def test_the_blend_is_share_of_NOTIONAL_not_a_count_of_fills():
    # One large taker fill beside nine tiny maker ones is a taker-heavy book; a count-weighted
    # blend would call it 90% maker and under-price the cost.
    #
    # The two sides are deliberately heterogeneous in PRICE as well as quantity: at a shared px
    # every fixture makes `abs(qty) * px` and `abs(qty)` yield the identical share, so a uniform
    # one cannot tell notional-weighting from QUANTITY-weighting -- the likelier error across a
    # basket whose prices span BTC to DOGE. Here notional reads 0.99108 and quantity 0.01099.
    out = cost_blend([_cf("TAKER", qty=1.0, px=10000.0)] + [_cf("MAKER", qty=10.0, px=1.0) for _ in range(9)])
    assert out["taker_share"] > 0.98
    # Asserted, not assumed: without this the two shares could be the same number.
    assert out["maker_share"] == pytest.approx(1 - out["taker_share"])


def test_realized_fee_per_side_is_fees_over_priced_notional():
    out = cost_blend([_cf(qty=1.0, px=100.0, fee=0.25)])
    assert out["realized_fee_per_side"] == pytest.approx(0.0025)


def test_unpriced_fills_are_counted_but_excluded_from_the_rate():
    out = cost_blend([_cf(fee=0.1), _cf(fee=None)])
    assert (out["n_fills"], out["n_priced"]) == (2, 1)
    # The RATE is what the mutation moves: dividing by gross (200) instead of priced notional
    # (100) halves it, and a count-only assertion cannot see that.
    assert out["realized_fee_per_side"] == pytest.approx(0.001)


def test_no_priced_fills_proposes_nothing_rather_than_zero():
    out = cost_blend([_cf(fee=None)])
    assert out["realized_fee_per_side"] is None and out["proposed_fee_per_side"] is None
    assert "no euro-denominated fills" in out["basis"]


def test_it_prices_the_fee_term_and_leaves_the_spread_alone():
    out = cost_blend([_cf(qty=1.0, px=100.0, fee=0.25)])
    cfg = CrossfreqSystemConfig()
    assert out["current_fee_per_side"] == cfg.fee_per_side == 0.0040
    assert out["current_spread_per_side"] == cfg.spread_per_side == 0.0020
    assert out["proposed_fee_per_side"] == pytest.approx(0.0025)


def test_the_dispersion_is_a_spread_not_a_deviation():
    out = cost_blend([_cf(qty=1.0, px=100.0, fee=f) for f in (0.1, 0.2, 0.6)])
    assert (out["per_fill_min"], out["per_fill_median"], out["per_fill_max"]) == (
        pytest.approx(0.001),
        pytest.approx(0.002),
        pytest.approx(0.006),
    )
    assert "std" not in out and "stdev" not in out


def test_an_unpriceable_side_is_left_out_of_the_blends_denominator():
    # A NO_LIQUIDITY_SIDE fill nine times the maker's size. It is real trading and it is counted,
    # but it carries no side to attribute, so putting its notional in `gross` would make BOTH
    # shares understate the book they claim to split: maker reads 1.0 here, 0.1 if it is included.
    out = cost_blend([_cf(qty=1.0, px=100.0), _cf("NO_LIQUIDITY_SIDE", qty=9.0, px=100.0, fee=None)])
    assert out["n_fills"] == 2
    assert out["maker_share"] == pytest.approx(1.0)
    assert out["taker_share"] == pytest.approx(0.0)


def test_a_repair_carries_no_price_and_is_skipped_rather_than_multiplied():
    # The shape `extract_fills` emits for a venue repair: px None, fee None. Reaching it without
    # the guard is `abs(qty) * None` -- a TypeError that takes the whole report down on the first
    # repair in a real window.
    out = cost_blend([_cf(qty=1.0, px=100.0, fee=0.1), _cf("NO_LIQUIDITY_SIDE", qty=5.0, px=None, fee=None)])
    assert (out["n_fills"], out["n_priced"]) == (2, 1)
    assert out["maker_share"] == pytest.approx(1.0)
    assert out["realized_fee_per_side"] == pytest.approx(0.001)


def test_a_zero_notional_fill_does_not_inflate_the_headline_rate():
    # Its fee in the numerator with no notional in the denominator doubles the headline while the
    # dispersion -- which already drops it -- still reads 0.001, so one payload contradicts itself.
    out = cost_blend([_cf(qty=0.0, fee=0.1), _cf(qty=1.0, fee=0.1)])
    assert out["realized_fee_per_side"] == pytest.approx(0.001)
    assert out["realized_fee_per_side"] == pytest.approx(out["per_fill_median"])


def test_priced_fills_carrying_no_notional_say_so_rather_than_claiming_none_were_priced():
    # `basis` is a payload key `--json` consumers read straight out, so the sentence has to be true
    # at source: these fills WERE euro-denominated, they just cannot carry a rate.
    out = cost_blend([_cf(qty=0.0, fee=0.1)])
    assert out["n_priced"] == 1
    assert out["proposed_fee_per_side"] is None
    assert "carry no notional" in out["basis"]


# --- the owner's ledger export: the rollover cost, and the reconciliation --------------------------

_HEADER = "txid,refid,time,type,subtype,aclass,asset,amount,fee,balance"


def _export(tmp_path, rows, header=_HEADER):
    p = tmp_path / "ledgers.csv"
    p.write_text(header + "\n" + "\n".join(rows) + "\n")
    return p


def _lfill(trade_id="T-1"):
    b = datetime.fromisoformat("2026-08-31T00:00:00+00:00")
    return Fill(b, b, "BTC", "buy", 0.001, 50000.0, 0.05, "MAKER", trade_id)


def test_a_missing_column_is_refused_by_name(tmp_path):
    p = _export(tmp_path, [], header="txid,time,type,asset,amount")
    with pytest.raises(EngineError, match="fee"):
        read_ledger_export(p)


def test_a_row_is_read_into_its_own_fields(tmp_path):
    p = _export(tmp_path, ['"L1","R1","2026-08-31 04:05:06","rollover","","currency","ZEUR","-0.12","0.13","900.0"'])
    (row,) = read_ledger_export(p)
    assert (row.txid, row.refid, row.type, row.asset) == ("L1", "R1", "rollover", "ZEUR")
    # The export writes no offset; the venue stamps it UTC, and a naive datetime beside the
    # journal's aware boundaries is a comparison that raises the first time anyone tries it.
    assert row.at == datetime(2026, 8, 31, 4, 5, 6, tzinfo=UTC)
    assert (row.amount, row.fee) == pytest.approx((-0.12, 0.13))


def test_rollover_rows_are_summed_as_a_cost_in_both_spellings_of_the_euro(tmp_path):
    # The rows carry DIFFERENT amounts and fees on purpose: with `-amount == fee` on every row, an
    # implementation summing the balance movement is indistinguishable from one summing the fee.
    # And BOTH euro spellings appear, so neither hand-written `== "ZEUR"` nor `== "EUR"` survives --
    # with one spelling only, whichever half the fixture omits is untested.
    p = _export(
        tmp_path,
        [
            '"L1","R1","2026-08-31 00:00:00","rollover","","currency","ZEUR","-0.12","0.12","900.0"',
            '"L2","R2","2026-08-31 04:00:00","rollover","","currency","ZEUR","-7.50","0.30","892.5"',
            '"L3","R3","2026-08-31 08:00:00","rollover","","currency","EUR","-1.25","0.05","891.2"',
        ],
    )
    out = reconcile_ledger(read_ledger_export(p), [])
    assert out["rollover_fees_eur"] == pytest.approx(0.47)


def test_a_non_euro_rollover_is_not_summed_into_a_euro_total(tmp_path):
    p = _export(tmp_path, ['"L1","R1","2026-08-31 00:00:00","rollover","","currency","XXBT","-0.0001","0.0001","1.0"'])
    out = reconcile_ledger(read_ledger_export(p), [])
    assert out["rollover_fees_eur"] == pytest.approx(0.0)


def test_a_trade_row_matching_no_journaled_fill_FAILS_the_reconciliation(tmp_path):
    # The account did something the engine's record does not know about -- the one thing this
    # component exists to detect. Named, never averaged away.
    p = _export(tmp_path, ['"L2","T-UNKNOWN","2026-08-31 00:00:00","trade","","currency","ZEUR","-50.0","0.05","850.0"'])
    out = reconcile_ledger(read_ledger_export(p), [])
    assert out["status"] == "FAILED" and out["unmatched"] == ["T-UNKNOWN"]


def test_a_trade_row_matching_a_journaled_fill_reconciles(tmp_path):
    p = _export(tmp_path, ['"L3","T-1","2026-08-31 00:00:00","trade","","currency","ZEUR","-50.0","0.05","850.0"'])
    out = reconcile_ledger(read_ledger_export(p), [_lfill("T-1")])
    assert out["status"] == "ok" and out["matched"] == 1 and out["unmatched"] == []


def test_an_unmatched_trade_row_does_not_hide_a_matched_one(tmp_path):
    # Both halves of the count in one export: a reader that stopped at the first unmatched row, or
    # one that counted every trade row as matched, passes each single-row test above.
    p = _export(
        tmp_path,
        [
            '"L3","T-1","2026-08-31 00:00:00","trade","","currency","ZEUR","-50.0","0.05","850.0"',
            '"L4","T-UNKNOWN","2026-08-31 00:00:00","trade","","currency","ZEUR","-20.0","0.02","830.0"',
            '"L5","T-1","2026-08-31 00:00:00","trade","","currency","XXBT","0.001","0.0","0.001"',
        ],
    )
    out = reconcile_ledger(read_ledger_export(p), [_lfill("T-1")])
    # Two rows carry T-1: a venue trade writes one ledger row per asset leg, so `matched` counts
    # ROWS and both legs of the known trade are accounted for.
    assert out["status"] == "FAILED" and out["matched"] == 2 and out["unmatched"] == ["T-UNKNOWN"]


def test_a_no_fill_row_type_is_counted_as_known_never_matched(tmp_path):
    # A deposit has no fill behind it by construction; failing the reconciliation on one would make
    # every real export FAILED and the signal worthless. It is counted under `known`, apart from a
    # type the reader has not met.
    p = _export(tmp_path, ['"L6","Q1","2026-08-31 00:00:00","deposit","","currency","ZEUR","500.0","0.0","1350.0"'])
    out = reconcile_ledger(read_ledger_export(p), [])
    assert out["status"] == "insufficient-data" and out["matched"] == 0 and out["unmatched"] == []
    assert out["known"] == {"deposit": 1} and out["ignored"] == {}


def test_a_row_type_this_reader_has_not_met_is_counted_by_type(tmp_path):
    p = _export(
        tmp_path,
        [
            '"L7","X1","2026-08-31 00:00:00","adjustment","","currency","ZEUR","0.01","0.0","848.0"',
            '"LA","Q1","2026-08-31 04:00:00","withdrawal","","currency","ZEUR","-10.0","0.0","835.0"',
        ],
    )
    out = reconcile_ledger(read_ledger_export(p), [])
    assert out["ignored"] == {"adjustment": 1} and out["known"] == {"withdrawal": 1}
    assert out["status"] == "insufficient-data" and out["matched"] == 0 and out["unmatched"] == []


def test_a_margin_row_matching_a_journaled_fill_reconciles_and_carries_its_fee_not_its_pnl(tmp_path):
    # A margin open or close writes no `trade` row: its `margin` row carries the fill's own trade id,
    # the realized PnL as `amount` and the fill's fee as `fee`. The PnL is positive on purpose, so a
    # reader summing `amount` as a cost reads 0.1379 where 0.0795 belongs.
    p = _export(tmp_path, ['"L8","T-1","2026-08-31 00:00:00","margin","","currency","ZEUR","0.1379","0.0795","848.0"'])
    out = reconcile_ledger(read_ledger_export(p), [_lfill("T-1")])
    assert out["status"] == "ok" and out["matched"] == 1 and out["unmatched"] == []
    assert out["matched_fees_eur"] == pytest.approx(0.0795)
    assert out["known"] == {} and out["ignored"] == {}


def test_a_margin_row_matching_no_journaled_fill_FAILS_the_reconciliation(tmp_path):
    p = _export(tmp_path, ['"L8","T-UNKNOWN","2026-08-31 00:00:00","margin","","currency","ZEUR","-0.2","0.08","848.0"'])
    out = reconcile_ledger(read_ledger_export(p), [_lfill("T-1")])
    assert out["status"] == "FAILED" and out["unmatched"] == ["T-UNKNOWN"] and out["matched_fees_eur"] == 0.0


def test_a_rollover_charged_in_eurc_is_summed_at_par_beside_a_euro_one(tmp_path):
    # The rollover arm reads the same asset set as the matched arm: a EURC rollover counts at par
    # rather than falling out of the figure.
    p = _export(
        tmp_path,
        [
            '"L5","T-2","2026-08-31 14:33:50","rollover","","currency","EUR","-0.0040","0.0040","900.0"',
            '"L6","T-2","2026-08-31 18:33:52","rollover","","currency","EURC","-0.0040","0.0040","0.0800"',
        ],
    )
    out = reconcile_ledger(read_ledger_export(p), [])
    assert out["rollover_fees_eur"] == pytest.approx(0.0080)


_REAL_HEADER = (
    "txid,refid,time,type,subtype,aclass,subclass,asset,wallet,amount,fee,balance,amountusd,feeusd,balanceusd,feecurrency"
)


def _real_row(txid, refid, time, type_, subtype, asset, amount, fee, feecurrency="EUR"):
    """One line in the shape of the venue's own export, all sixteen columns, the usd columns blank."""
    return (
        f'"{txid}","{refid}","{time}","{type_}","{subtype}","currency","","{asset}","spot / main",'
        f'"{amount}","{fee}","0","","","","{feecurrency}"'
    )


def test_every_row_type_of_the_real_export_lands_in_exactly_one_place(tmp_path):
    """Six of the export's row types, one arm each. The shape and the asset spellings are the export's;
    the figures are synthetic."""
    p = _export(
        tmp_path,
        [
            _real_row("L1", "T-1", "2026-09-25 20:44:53", "trade", "tradespot", "EUR", "19.86", "0.0800"),
            _real_row("L2", "T-1", "2026-09-25 20:44:53", "trade", "tradespot", "BTC", "-0.00027", "0.0000027", "BTC"),
            _real_row("L3", "T-2", "2026-09-25 10:32:05", "margin", "", "EUR", "0", "0.0800"),
            _real_row("L4", "T-3", "2026-09-25 10:32:03", "margin", "", "EURC", "0", "0.084000", "EURC"),
            _real_row("L5", "T-2", "2026-09-25 14:33:50", "rollover", "", "EUR", "-0.0040", "0.0040"),
            _real_row("L6", "T-2", "2026-09-25 18:33:52", "rollover", "", "EUR", "-0.0040", "0.0040"),
            _real_row("L7", "T-3", "2026-09-25 10:32:03", "collateralconversion", "", "EUR", "-0.0840", "0", ""),
            _real_row("L8", "T-3", "2026-09-25 10:32:03", "collateralconversion", "", "EURC", "0.084000", "0", ""),
            _real_row("L9", "S-1", "2026-09-25 20:30:26", "settled", "", "EUR", "-20.00", "0", ""),
            _real_row("LA", "S-1", "2026-09-25 20:30:26", "settled", "", "BTC", "0.00027", "0", ""),
            _real_row("LB", "Q-1", "2026-07-01 09:00:00", "deposit", "", "EUR", "100.0", "0", ""),
        ],
        header=_REAL_HEADER,
    )
    out = reconcile_ledger(read_ledger_export(p), [_lfill("T-1"), _lfill("T-2"), _lfill("T-3")])
    assert out["status"] == "ok" and out["n_rows"] == 11
    assert out["matched"] == 4 and out["unmatched"] == []
    assert out["matched_fees_eur"] == pytest.approx(0.2440)
    assert out["rollover_fees_eur"] == pytest.approx(0.0080)
    assert out["known"] == {"collateralconversion": 2, "settled": 2, "deposit": 1}
    assert out["ignored"] == {}


def test_a_staking_reward_row_is_a_known_no_fill_type(tmp_path):
    reward = _real_row("L1", "ST-1", "2026-10-01 14:02:58", "staking", "", "SOL", "0.0000000171", "0.0000000051", "SOL")
    out = reconcile_ledger(read_ledger_export(_export(tmp_path, [reward], header=_REAL_HEADER)), [])
    assert (out["known"], out["ignored"], out["unmatched"]) == ({"staking": 1}, {}, [])
    assert out["status"] == "insufficient-data"


def test_an_earn_reward_row_is_a_known_no_fill_type_and_another_earn_subtype_is_not(tmp_path):
    reward = _real_row("L1", "EX-1", "2031-03-25 14:00:00", "earn", "reward", "NEAR", "0.0000035", "0.00000105", "NEAR")
    allocation = _real_row("L2", "EX-2", "2031-03-25 14:00:00", "earn", "allocation", "NEAR", "0.0000035", "0", "")
    out = reconcile_ledger(read_ledger_export(_export(tmp_path, [reward, allocation], header=_REAL_HEADER)), [])
    assert (out["known"], out["ignored"], out["unmatched"]) == ({"earn": 1}, {"earn": 1}, [])
    assert out["status"] == "insufficient-data"


def test_a_transfer_row_is_a_known_no_fill_type(tmp_path):
    transfer = _real_row("L1", "TR-1", "2026-10-01 14:02:58", "transfer", "", "EUR", "25.00", "0", "")
    out = reconcile_ledger(read_ledger_export(_export(tmp_path, [transfer], header=_REAL_HEADER)), [])
    assert (out["known"], out["ignored"], out["unmatched"]) == ({"transfer": 1}, {}, [])
    assert out["status"] == "insufficient-data"


_DUST_REFID_AND_TIME = ("TSX3N62-E5ELZ-R6K74Z", "2026-10-01 22:28:44")
_DUST_CONVERSION = [
    _real_row("LODHU3-H4F6C-STWVQ5", *_DUST_REFID_AND_TIME, "spend", "dustsweeping", "SOL", "-0.0000000117", "0.0000000003", "SOL"),
    _real_row("LMM375-VGYQ5-6SB757", *_DUST_REFID_AND_TIME, "spend", "dustsweeping", "BNB", "-0.00000007", "0", "BNB"),
    _real_row("LRFCN6-7GM5S-ST6GOT", *_DUST_REFID_AND_TIME, "receive", "dustsweeping", "EUR", "0.0001", "0"),
]


def test_the_small_balance_conversions_spend_and_receive_rows_are_known_no_fill_rows_counted_as_dustsweeping(tmp_path):
    out = reconcile_ledger(read_ledger_export(_export(tmp_path, _DUST_CONVERSION, header=_REAL_HEADER)), [])
    assert (out["known"], out["ignored"], out["unmatched"]) == ({"dustsweeping": 3}, {}, [])
    assert out["status"] == "insufficient-data"


@pytest.mark.parametrize("subtype", ["", "anything-else"])
def test_a_spend_or_receive_row_of_any_other_subtype_is_a_type_the_reader_has_not_met(tmp_path, subtype):
    rows = [
        _real_row("L1", "R-1", "2026-10-01 22:28:44", "spend", subtype, "SOL", "-0.06", "0", "SOL"),
        _real_row("L2", "R-1", "2026-10-01 22:28:44", "receive", subtype, "EUR", "6.20", "0.09"),
    ]
    out = reconcile_ledger(read_ledger_export(_export(tmp_path, rows, header=_REAL_HEADER)), [])
    assert (out["known"], out["ignored"]) == ({}, {"spend": 1, "receive": 1})


def test_the_dustsweeping_subtype_excuses_no_row_but_a_spend_or_a_receive(tmp_path):
    rows = [
        _real_row("L1", "T-UNKNOWN", "2026-10-01 22:28:44", "trade", "dustsweeping", "EUR", "0.0001", "0"),
        _real_row("L2", "X-1", "2026-10-01 22:28:44", "adjustment", "dustsweeping", "SOL", "-0.0000000117", "0", "SOL"),
    ]
    out = reconcile_ledger(read_ledger_export(_export(tmp_path, rows, header=_REAL_HEADER)), [])
    assert (out["status"], out["unmatched"]) == ("FAILED", ["T-UNKNOWN"])
    assert (out["known"], out["ignored"]) == ({}, {"adjustment": 1})


def test_an_export_without_the_subtype_column_is_refused_by_name(tmp_path):
    p = _export(tmp_path, [], header="txid,refid,time,type,aclass,asset,amount,fee,balance")
    with pytest.raises(EngineError, match="has no subtype column"):
        read_ledger_export(p)


def test_a_header_only_export_reads_no_rows_and_decides_nothing(tmp_path):
    # "ok" here would be a clean bill over a comparison that never happened, indistinguishable from an
    # export whose every trade or margin row matched; `n_rows` separates it from one carrying neither.
    empty = reconcile_ledger(read_ledger_export(_export(tmp_path, [])), [])
    assert empty["n_rows"] == 0
    assert empty["status"] == "insufficient-data" and empty["rollover_fees_eur"] == pytest.approx(0.0)


def test_the_row_count_is_every_row_read_not_only_the_consumed_ones(tmp_path):
    p = _export(
        tmp_path,
        [
            '"L1","R1","2026-08-31 00:00:00","rollover","","currency","ZEUR","-0.12","0.12","900.0"',
            '"L6","Q1","2026-08-31 00:00:00","deposit","","currency","ZEUR","500.0","0.0","1400.0"',
            '"L7","T-1","2026-08-31 00:00:00","margin","","currency","ZEUR","-2.0","0.0","1398.0"',
        ],
    )
    assert reconcile_ledger(read_ledger_export(p), [])["n_rows"] == 3


def test_a_byte_order_mark_does_not_hide_the_first_column(tmp_path):
    # An Excel "CSV UTF-8" round-trip adds one, and the runbook has the owner opening this very file
    # by hand. Read as plain utf-8 the refusal reads "has no txid column -- its header reads txid",
    # which tells the operator the column both is and is not there.
    p = tmp_path / "ledgers.csv"
    p.write_bytes(
        b"\xef\xbb\xbf"
        + (_HEADER + "\n" + '"L1","R1","2026-08-31 00:00:00","rollover","","currency","ZEUR","-0.12","0.12","900.0"\n').encode()
    )
    (row,) = read_ledger_export(p)
    assert row.txid == "L1"


def test_a_header_that_drops_a_column_this_reader_never_uses_is_accepted(tmp_path):
    # Only the columns the arithmetic is keyed on are required. A reader demanding all ten documented
    # columns refuses an export it could read perfectly, and every other test here passes either way.
    p = _export(
        tmp_path,
        ['"L1","R1","2026-08-31 00:00:00","rollover","","currency","ZEUR","-0.12","0.12"'],
        header="txid,refid,time,type,subtype,aclass,asset,amount,fee",
    )
    assert reconcile_ledger(read_ledger_export(p), [])["rollover_fees_eur"] == pytest.approx(0.12)


def test_an_undecodable_byte_is_refused_as_this_modules_error_not_a_traceback(tmp_path):
    # The command catches EngineError and OSError only, so a UnicodeDecodeError escaping this reader
    # reaches the operator as a traceback rather than as the one-line refusal every other bad export
    # gets.
    p = tmp_path / "ledgers.csv"
    p.write_bytes(
        (_HEADER + "\n").encode() + b'"L1","R1","2026-08-31 00:00:00","rollover","","currency","\xff\xfe","-0.12","0.12","900.0"\n'
    )
    with pytest.raises(EngineError, match="ledger export"):
        read_ledger_export(p)


_ROLLOVER_ROW = '"L1","R1","2026-08-31 04:05:06","rollover","","currency","ZEUR","-0.12","0.13","900.0"'


@pytest.mark.parametrize(
    "row,refusal",
    [
        (_ROLLOVER_ROW + ',"x"', "has a field count of 11 at data row 2, against its header's 10"),
        # Every column after the insert moves one to the right and still parses: the fee would read -0.12, not 0.13.
        (_ROLLOVER_ROW.replace('"ZEUR",', '"ZEUR","-0.50",'), "has a field count of 11 at data row 2, against its header's 10"),
        # Only the balance is missing, a column this reader never reads, so no value read would refuse the row.
        (_ROLLOVER_ROW.removesuffix(',"900.0"'), "has a field count of 9 at data row 2, against its header's 10"),
        # Two fields off, so the printed count is pinned beyond the header's width plus or minus one.
        (_ROLLOVER_ROW + ',"x","y"', "has a field count of 12 at data row 2, against its header's 10"),
        (_ROLLOVER_ROW.removesuffix(',"0.13","900.0"'), "has a field count of 8 at data row 2, against its header's 10"),
    ],
    ids=["long_row", "mid_row_insert", "short_row", "long_row_by_two", "short_row_by_two"],
)
def test_a_row_whose_field_count_is_not_the_headers_is_refused_by_its_data_row(tmp_path, row, refusal):
    p = _export(tmp_path, ['"L6","Q1","2026-08-31 00:00:00","deposit","","currency","ZEUR","500.0","0.0","1400.0"', row])
    with pytest.raises(EngineError, match=re.escape(f"the ledger export {p} {refusal}. Refusing rather than defaulting")):
        read_ledger_export(p)


# --- the command ---------------------------------------------------------------------------------

runner = CliRunner()

_JOURNAL_MOUNT = Path("/mnt/zhao-crypto/engine-journal")
_REFDATA = Path(__file__).resolve().parents[1] / "data" / "snapshots" / "kraken-refdata-20260804T104009Z.json"
# 2026-W29..W31, 42 cycles each: the shortest real slice that can decide a verdict at all (three
# complete gate-eligible weeks is the floor `weekly_tracking` refuses below).
_COMPLETE_WEEKS = ("2026-07-13", "2026-08-02")
_FIRST_COMPLETE_WEEK = "2026-W29"
# 2026-W28 -- the journal's own first, partial week (12 cycles).
_PARTIAL_WEEK = ("2026-07-11", "2026-07-12")
_SYNTH_TS = basket_fixture.CYCLE_TS
# A Monday 00:00, so 42 consecutive 4h boundaries are exactly one COMPLETE ISO week -- the
# smallest window in which a week can be gate-eligible at all, and mount-free, so the
# fail-closed proof runs in CI rather than only where the journal is mounted.
_SYNTH_WEEK_START = datetime(2026, 7, 13, tzinfo=UTC)
_SYNTH_WEEK = "2026-W29"
_MODEL_BASES = tuple(CrossfreqSystemConfig().assets)


class _Slice(NamedTuple):
    """A journal slice and the venue snapshot the run reads its minimums from.

    `root` holds BOTH, and every mtime diff is taken over it: with `--minimums` pointing outside the
    tree the diff walks, a write to the snapshot would be invisible to the writes-nothing test.
    """

    root: Path
    journal: Path
    minimums: Path


def _copy_slice(root: Path, first: str, last: str) -> _Slice:
    """Copy the mount's day directories in `[first, last]` -- records and the snapshot parquets they
    reference -- plus a refdata snapshot, into a scratch tree. Never writes to the mount."""
    if not _JOURNAL_MOUNT.is_dir():
        pytest.skip("engine journal mount not present")
    if not _REFDATA.exists():
        pytest.skip("gitignored refdata snapshot absent")
    journal = root / "journal"
    journal.mkdir(parents=True)
    for day in sorted(p for p in _JOURNAL_MOUNT.iterdir() if p.is_dir() and first <= p.name <= last):
        shutil.copytree(day, journal / day.name)
    minimums = root / _REFDATA.name
    shutil.copy2(_REFDATA, minimums)
    return _Slice(root, journal, minimums)


def _synth_slice(root: Path, schema_versions: tuple[int, ...], *, start: datetime | None = None) -> _Slice:
    """A mount-free journal of one record per entry in `schema_versions`, on consecutive boundaries.

    Built from `tests.basket_fixture`'s REAL builds, so every record genuinely replays: a fixture
    whose records all failed to replay would run the renderer over an empty report and could not
    tell a working pipeline from a broken one.
    """
    journal = root / "journal"
    for offset, schema_version in enumerate(schema_versions):
        cycle_ts = (start or _SYNTH_TS) + timedelta(hours=4 * offset)
        grids = basket_fixture.grids(cycle_ts)
        record = basket_fixture.record(grids, schema_version=schema_version, cycle_ts=cycle_ts)
        rel = Path(f"{cycle_ts:%Y-%m-%d}") / "snapshots" / f"cycle-{cycle_ts:%H}"
        entries = tuple(
            replace(entry, path=str(rel / f"{entry.pair.replace('/', '-')}-{entry.grid}.parquet")) for entry in record.snapshots
        )
        for entry in entries:
            ts, by_symbol = grids[int(entry.grid)]
            closes = by_symbol[entry.pair if entry.pair in by_symbol else f"{entry.pair}/EUR"]
            frame = pl.DataFrame(
                {"ts": list(ts), "close": list(closes)}, schema={"ts": pl.Datetime("us", "UTC"), "close": pl.Float64}
            )
            write_parquet(frame, journal / entry.path)
        day_dir = journal / f"{cycle_ts:%Y-%m-%d}"
        day_dir.mkdir(parents=True, exist_ok=True)
        (day_dir / f"cycle-{cycle_ts:%H}.json").write_text(to_json(replace(record, snapshots=entries)) + "\n")
    minimums = root / "kraken-refdata-20260710T000000Z.json"
    minimums.write_text(
        json.dumps(
            {
                "fetched_at": "2026-07-10T00:00:00+00:00",
                "universe": [{"base": b, "quote": "EUR", "ordermin": "0.0001", "costmin": "0.45"} for b in _MODEL_BASES],
            }
        )
    )
    return _Slice(root, journal, minimums)


def _tracking_argv(sliced: _Slice, *extra: str, nav: str | None = "1000") -> list[str]:
    """`--minimums` is passed on EVERY invocation: left absent, `_resolve_minimums` globs the
    configured data dir, so the run would silently depend on this workstation's own snapshots
    directory instead of on the fixture -- and a write there would sit outside every mtime diff."""
    argv = ["engine", "tracking-report", "--journal-dir", str(sliced.journal), "--minimums", str(sliced.minimums)]
    if nav is not None:
        argv += ["--nav", nav]
    return argv + list(extra)


def _mtimes(root: Path) -> dict[Path, int]:
    return {p: p.stat().st_mtime_ns for p in root.rglob("*") if p.is_file()}


class _Run(NamedTuple):
    exit_code: int
    stdout: str
    before: dict[Path, int]
    after: dict[Path, int]


def _invoke(sliced: _Slice, argv: list[str]) -> _Run:
    before = _mtimes(sliced.root)
    with zcrypto_logger_restored():
        result = runner.invoke(app, argv)
    return _Run(result.exit_code, result.output, before, _mtimes(sliced.root))


@pytest.fixture(scope="session")
def real_journal_fixture(tmp_path_factory):
    return _copy_slice(tmp_path_factory.mktemp("real-journal"), *_COMPLETE_WEEKS)


@pytest.fixture(scope="session")
def short_journal_fixture(tmp_path_factory):
    return _copy_slice(tmp_path_factory.mktemp("short-journal"), *_PARTIAL_WEEK)


@pytest.fixture(scope="session")
def tracking_json(real_journal_fixture):
    return _invoke(
        real_journal_fixture,
        _tracking_argv(real_journal_fixture, "--simulated-fills", "--gate-from", _FIRST_COMPLETE_WEEK, "--json"),
    )


@pytest.fixture(scope="session")
def accum_json(real_journal_fixture):
    return _invoke(
        real_journal_fixture,
        [
            "engine",
            "accum-replay",
            "--journal-dir",
            str(real_journal_fixture.journal),
            "--minimums",
            str(real_journal_fixture.minimums),
            "--nav",
            "1000",
            "--json",
        ],
    )


@pytest.fixture
def mixed_schema_fixture(tmp_path) -> _Slice:
    return _synth_slice(tmp_path / "mixed", (1, 2))


@pytest.fixture(scope="session")
def complete_week_fixture(tmp_path_factory) -> _Slice:
    """42 synthetic cycles = one complete ISO week. Built once per session (~seconds)."""
    return _synth_slice(tmp_path_factory.mktemp("complete-week"), (2,) * 42, start=_SYNTH_WEEK_START)


@pytest.fixture
def single_schema_fixture(tmp_path) -> _Slice:
    """The mixed fixture's control: same builder, same shape, ONE schema version."""
    return _synth_slice(tmp_path / "single", (2, 2))


def test_simulated_fills_produce_a_non_degenerate_report(tracking_json):
    assert tracking_json.exit_code == 0, tracking_json.stdout
    payload = json.loads(tracking_json.stdout)
    weeks = payload["tracking"]["weeks"]
    assert weeks, "the replay produced no weeks at all"
    # `_p95` returns NaN on an empty list and `_payload_json` maps non-finite floats to null, so a
    # bare `> 0` would raise TypeError -- a red exit proving nothing about the pipeline.
    assert any(isinstance(w["floor_p95_bps"], (int, float)) and w["floor_p95_bps"] > 0 for w in weeks), (
        "a silently zeroed pipeline would pass 'it ran'"
    )
    # The true-positive proper. Everything above still passes with the REALIZED half dead: the floor
    # is computed without a single fill. Three complete weeks with fills must therefore DECIDE --
    # an always-refusing realized half leaves every week undecided and the verdict at
    # insufficient-data.
    assert payload["tracking"]["complete_gate_eligible_weeks"] == 3
    assert payload["tracking"]["verdict"] == "pass"
    assert payload["cost"]["n_fills"] > 0 and payload["cost"]["realized_fee_per_side"] > 0
    # And the realized half must reproduce the book it was HANDED, week for week. Fed the books the
    # floor policy's own placements leave, `realized_drift` scores each cycle against the book after
    # it, so its weekly mean must equal the floor's -- the one assertion here that a wrong side, a
    # wrong quantity or a book read at the wrong boundary cannot survive, while "it produced three
    # decided weeks" survives all three.
    floor_means = [w["mean_drift_bps"] for w in sorted(payload["floor"]["weeks"], key=lambda w: (w["iso_year"], w["iso_week"]))]
    assert [w["realized_mean_bps"] for w in weeks] == pytest.approx(floor_means, rel=1e-9)


def test_a_gate_boundary_is_required_before_any_week_decides(complete_week_fixture):
    # The fail-open defect this pair exists to prevent, on the smallest window that can show it:
    # ONE complete week with fills, decided or not decided purely by whether the operator named the
    # boundary. Under the inverted default the same week decided itself.
    argv = ("--simulated-fills",)
    without = _invoke(complete_week_fixture, _tracking_argv(complete_week_fixture, *argv))
    named = _invoke(complete_week_fixture, _tracking_argv(complete_week_fixture, *argv, "--gate-from", _SYNTH_WEEK, "--json"))
    assert without.exit_code == 0 and named.exit_code == 0, without.stdout + named.stdout
    # Wired: the SAME week decides once the boundary is named, so the refusal below is not merely a
    # report that can never decide anything.
    assert json.loads(named.stdout)["tracking"]["complete_gate_eligible_weeks"] == 1
    assert "0 decided week(s)" in without.stdout
    assert "--gate-from" in without.stdout, "fail-closed without naming the remedy is the useless version"
    table = without.stdout.split("Verdict:")[0]
    assert "no gate boundary -- pass --gate-from" in table  # the row says why, not just the footer
    assert "no data" not in table, "only the verdict is withheld -- the week still carries both measurements"


def test_the_floor_figures_match_accum_replay_for_the_same_window(tracking_json, accum_json):
    # One implementation, two callers -- and the two paths genuinely differ (accum-replay goes
    # through accumulation_report with its own NAV list and stamp), so this is not redundant.
    assert json.loads(accum_json.stdout)["by_nav"]["1000.0"]["p95_drift_bps"] == pytest.approx(
        json.loads(tracking_json.stdout)["floor"]["p95_drift_bps"]
    )


def test_the_verdict_is_insufficient_data_before_three_complete_weeks(short_journal_fixture):
    run = _invoke(
        short_journal_fixture,
        _tracking_argv(short_journal_fixture, "--simulated-fills", "--gate-from", "2026-W28", "--json"),
    )
    payload = json.loads(run.stdout)
    assert payload["tracking"]["verdict"] == "insufficient-data"
    # Not vacuously, and not because the boundary was withheld -- it is named here, and the week is
    # excluded solely for being partial. Both halves measured it.
    (week,) = payload["tracking"]["weeks"]
    assert week["rung"] == 3 and week["complete"] is False and week["gate_eligible"] is False
    assert isinstance(week["realized_mean_bps"], (int, float)) and week["realized_mean_bps"] > 0


def test_the_compared_nav_defaults_to_the_configured_shadow_size(mixed_schema_fixture):
    # The other fail-open default: every other invocation in this file passes --nav, so the default
    # was unexercised. Read from the config rather than hardcoded, because the point is that the two
    # cannot drift apart -- the engine trips at this size, so the human must band at it.
    run = _invoke(mixed_schema_fixture, _tracking_argv(mixed_schema_fixture, "--simulated-fills", "--json", nav=None))
    assert run.exit_code == 0, run.stdout
    assert json.loads(run.stdout)["nav"] == load_config().engine.shadow_nav_eur == 1000.0


def test_a_record_that_cannot_replay_is_named_counted_and_exits_non_zero(mixed_schema_fixture):
    # The n_failed/failures path, which nothing else reaches: an implementation hardcoding zero
    # passes every other test in this file while the README promises `decompose`'s behaviour.
    # A tampered content hash is the shape a partial rsync leaves behind.
    record_path = sorted(mixed_schema_fixture.journal.rglob("cycle-*.json"))[0]
    doc = json.loads(record_path.read_text())
    doc["snapshots"][0]["content_hash"] = "0" * 64
    record_path.write_text(json.dumps(doc))

    run = _invoke(mixed_schema_fixture, _tracking_argv(mixed_schema_fixture, "--simulated-fills"))

    assert run.exit_code != 0, run.stdout  # a silent skip would render a smaller window and exit 0
    assert "failed to replay: 1" in run.stdout
    assert doc["cycle_ts"] in run.stdout  # the cycle is named, not just tallied


def test_the_command_writes_nothing(mixed_schema_fixture):
    run = _invoke(mixed_schema_fixture, _tracking_argv(mixed_schema_fixture, "--simulated-fills"))
    assert run.before == run.after
    assert run.before, "the mtime diff walked an empty tree and would pass on any command"


def test_the_minimums_snapshot_stamp_is_quoted(mixed_schema_fixture):
    run = _invoke(mixed_schema_fixture, _tracking_argv(mixed_schema_fixture, "--simulated-fills"))
    assert "minimums read" in run.stdout.lower()


def test_a_window_straddling_the_schema_bump_says_so(mixed_schema_fixture):
    # Schema 1 records are base-keyed, schema 2 symbol-keyed; a straddling run must say so rather
    # than mixing key spaces silently.
    run = _invoke(mixed_schema_fixture, _tracking_argv(mixed_schema_fixture, "--simulated-fills"))
    assert run.exit_code == 0, run.stdout
    assert "schema" in run.stdout.lower()
    assert "straddles a journal schema change" in run.stdout
    assert "1, 2" in run.stdout  # both versions named, not merely "more than one"


def test_a_single_schema_window_does_not_claim_a_straddle(single_schema_fixture):
    # The other half of the straddle line: a renderer that always prints it would pass the test
    # above and say nothing true. Same builder, same two cycles, one schema version.
    run = _invoke(single_schema_fixture, _tracking_argv(single_schema_fixture, "--simulated-fills"))
    assert run.exit_code == 0, run.stdout
    assert "straddles a journal schema change" not in run.stdout


def test_a_simulated_run_is_labelled_as_simulated(mixed_schema_fixture):
    # The number is real-shaped but not real. An unlabelled one read in the go/no-go window is the
    # whole hazard -- and the modelled fee is exactly the assumed one, so a run mistaken for real
    # would "confirm" the rate it was handed.
    run = _invoke(mixed_schema_fixture, _tracking_argv(mixed_schema_fixture, "--simulated-fills", "--json"))
    text = _invoke(mixed_schema_fixture, _tracking_argv(mixed_schema_fixture, "--simulated-fills"))
    assert "simulated" in text.stdout.lower()
    cost = json.loads(run.stdout)["cost"]
    assert cost["realized_fee_per_side"] == pytest.approx(cost["current_fee_per_side"])


def test_a_run_without_simulated_fills_is_not_labelled_simulated(mixed_schema_fixture):
    # The negative the label needs: with no test running WITHOUT the flag, an unconditional banner
    # passes the test above and lies on every real run.
    run = _invoke(mixed_schema_fixture, _tracking_argv(mixed_schema_fixture))
    assert run.exit_code == 0, run.stdout
    assert "simulated" not in run.stdout.lower()
    assert json.loads(_invoke(mixed_schema_fixture, _tracking_argv(mixed_schema_fixture, "--json")).stdout)["simulated"] is False


def test_a_failed_reconciliation_makes_the_command_exit_non_zero(tmp_path, mixed_schema_fixture):
    p = _export(tmp_path, ['"L2","T-UNKNOWN","2026-08-31 00:00:00","trade","","currency","ZEUR","-50.0","0.05","850.0"'])
    run = _invoke(mixed_schema_fixture, _tracking_argv(mixed_schema_fixture, "--simulated-fills", "--ledger-export", str(p)))
    assert run.exit_code != 0, run.stdout  # no script may read a failed reconciliation as a pass
    assert "T-UNKNOWN" in run.stdout  # every unmatched id named, not merely tallied
    # The drift half still prints: denying the operator the numbers they need to investigate with is
    # the wrong proportion, and the replay itself did not fail.
    assert "Verdict:" in run.stdout and "failed to replay" not in run.stdout


def test_a_failed_reconciliation_withdraws_the_proposed_rate_from_the_payload(tmp_path, mixed_schema_fixture):
    # The fail-OPEN direction, and the only one that reaches a config: a `--json` consumer reads
    # `cost.proposed_fee_per_side` without ever looking at `n_failed`, so a rate computed over a book
    # the reconciliation just declared incomplete must not be there to read. The MEASUREMENT stays --
    # the operator still needs it to investigate with.
    p = _export(tmp_path, ['"L2","T-UNKNOWN","2026-08-31 00:00:00","trade","","currency","ZEUR","-50.0","0.05","850.0"'])
    argv = _tracking_argv(mixed_schema_fixture, "--simulated-fills", "--ledger-export", str(p), "--json")
    cost = json.loads(_invoke(mixed_schema_fixture, argv).stdout)["cost"]
    assert cost["proposed_fee_per_side"] is None
    assert cost["realized_fee_per_side"] is not None
    assert "1" in cost["basis"] and "no rate proposed" in cost["basis"]  # the unmatched count, named
    assert "venue trade id(s) matched no journaled fill" in cost["basis"]


def test_a_rollover_only_export_exits_zero_and_keeps_the_proposed_rate(tmp_path, mixed_schema_fixture):
    # The negative the FAILED tests need: a block that always failed, or a proposal always withdrawn,
    # would pass both tests above. Only a FAILED match moves either, never an export with no trade or
    # margin row to compare.
    p = _export(tmp_path, ['"L1","R1","2026-08-31 00:00:00","rollover","","currency","ZEUR","-0.12","0.12","900.0"'])
    argv = _tracking_argv(mixed_schema_fixture, "--simulated-fills", "--ledger-export", str(p))
    run = _invoke(mixed_schema_fixture, argv)
    assert run.exit_code == 0, run.stdout
    payload = json.loads(_invoke(mixed_schema_fixture, argv + ["--json"]).stdout)
    assert payload["reconciliation"]["status"] == "insufficient-data"
    assert payload["reconciliation"]["rollover_fees_eur"] == pytest.approx(0.12)
    assert payload["cost"]["proposed_fee_per_side"] is not None
    # The cost a fill can never carry is printed, and so is how much was read to find it.
    assert "0.12" in run.stdout and "1 row(s) read" in run.stdout


def test_a_row_type_the_reader_has_not_met_is_named_in_the_report(tmp_path, mixed_schema_fixture):
    # Carried in the payload AND printed: the operator reading the rendered block is the one who has
    # to decide what a type the reader has not met means, and a count only a `--json` consumer sees
    # is invisible.
    p = _export(tmp_path, ['"L7","X1","2026-08-31 00:00:00","adjustment","","currency","ZEUR","0.01","0.0","848.0"'])
    argv = _tracking_argv(mixed_schema_fixture, "--simulated-fills", "--ledger-export", str(p))
    run = _invoke(mixed_schema_fixture, argv)
    assert run.exit_code == 0, run.stdout
    assert json.loads(_invoke(mixed_schema_fixture, argv + ["--json"]).stdout)["reconciliation"]["ignored"] == {"adjustment": 1}
    assert "adjustment 1" in run.stdout


def test_the_rollover_figure_prints_at_four_decimals_and_the_no_fill_rows_are_named(tmp_path, mixed_schema_fixture):
    # Four rollover rows of 0.0040 sum to 0.016, which a two-decimal print shows as 0.02, a figure the
    # runbook's equality check with the hand read cannot accept. A deposit lands on the known no-fill line.
    rows = [
        f'"L{i}","T-OPEN","2026-08-31 0{i}:00:00","rollover","","currency","ZEUR","-0.0040","0.0040","900.0"' for i in range(1, 5)
    ]
    rows.append('"L9","Q1","2026-08-31 00:00:00","deposit","","currency","ZEUR","500.0","0.0","1400.0"')
    p = _export(tmp_path, rows)
    run = _invoke(mixed_schema_fixture, _tracking_argv(mixed_schema_fixture, "--simulated-fills", "--ledger-export", str(p)))
    assert run.exit_code == 0, run.stdout
    assert "rollover fees 0.0160 EUR" in run.stdout
    assert "rows with no fill behind them by construction: deposit 1" in run.stdout
    assert "fees on the matched rows" not in run.stdout  # nothing matched: a 0.0000 there would mean nothing


def test_the_matched_fee_figure_is_rendered_beside_the_rollover_line(tmp_path, mixed_schema_fixture, monkeypatch):
    # No synthetic journal carries a venue trade id, so the reconciliation is stood in for by what a
    # matched export produces; the render path under it is the real one.
    import cli.engine.command as command_module

    matched = {
        "status": "ok",
        "n_rows": 5,
        "matched": 3,
        "matched_fees_eur": 0.1594,
        "rollover_fees_eur": 0.016,
        "unmatched": [],
        "known": {"settled": 2},
        "ignored": {},
    }
    monkeypatch.setattr(command_module, "reconcile_ledger", lambda rows, fills: matched)
    p = _export(tmp_path, ['"L1","R1","2026-08-31 00:00:00","rollover","","currency","ZEUR","-0.12","0.12","900.0"'])
    run = _invoke(mixed_schema_fixture, _tracking_argv(mixed_schema_fixture, "--simulated-fills", "--ledger-export", str(p)))
    assert run.exit_code == 0, run.stdout
    assert "3 ledger trade or margin row(s) matched a journaled fill" in run.stdout
    assert "rollover fees 0.0160 EUR" in run.stdout
    assert "fees on the matched rows 0.1594 EUR" in run.stdout
    assert "rows with no fill behind them by construction: settled 2" in run.stdout


def test_a_simulated_run_says_its_reconciliation_cannot_mean_anything(tmp_path, mixed_schema_fixture):
    # `--simulated-fills` + `--ledger-export` is a guaranteed FAILED: the modelled fills carry no
    # venue trade id, so every real ledger trade or margin row is unmatched by construction.
    p = _export(tmp_path, ['"L2","T-UNKNOWN","2026-08-31 00:00:00","trade","","currency","ZEUR","-50.0","0.05","850.0"'])
    simulated = _invoke(mixed_schema_fixture, _tracking_argv(mixed_schema_fixture, "--simulated-fills", "--ledger-export", str(p)))
    real = _invoke(mixed_schema_fixture, _tracking_argv(mixed_schema_fixture, "--ledger-export", str(p)))
    assert "a modelled fill carries no venue trade id" in simulated.stdout
    # The negative: on a real run the same export is a genuine finding, and an unconditional
    # disclaimer would explain the one alarm this component exists to raise away.
    assert "a modelled fill carries no venue trade id" not in real.stdout and real.exit_code != 0


def test_without_an_export_the_report_omits_the_reconciliation(mixed_schema_fixture):
    # Most runs have no export -- it is an attended artifact -- so its absence omits the block
    # rather than refusing the run.
    run = _invoke(mixed_schema_fixture, _tracking_argv(mixed_schema_fixture, "--simulated-fills", "--json"))
    assert run.exit_code == 0, run.stdout
    assert json.loads(run.stdout)["reconciliation"] is None


def test_an_export_whose_header_cannot_be_mapped_aborts_the_command(tmp_path, mixed_schema_fixture):
    # A header the reader cannot map yields no rows at all, so there is nothing to reconcile and
    # nothing to report -- unlike an unmatched row, which fails only the reconciliation.
    p = _export(tmp_path, [], header="txid,time,type,asset,amount")
    run = _invoke(mixed_schema_fixture, _tracking_argv(mixed_schema_fixture, "--simulated-fills", "--ledger-export", str(p)))
    assert run.exit_code != 0
    assert "fee" in run.stdout


_SERIES_BIRTH = datetime(2026, 7, 10, 20, tzinfo=UTC)


def test_tracking_report_reads_the_series_from_its_birth_and_refuses_a_window_that_starts_after_it(tmp_path):
    # Three synthetic cycles from the birth, Friday 20Z to Saturday 04Z, and the opening holdings stamped for it.
    sliced = _synth_slice(tmp_path / "opening", (2, 2, 2), start=_SERIES_BIRTH)
    doc = _opening_doc()
    doc["birth"] = _SERIES_BIRTH.isoformat()
    record = tmp_path / "opening-holdings.json"
    record.write_text(json.dumps(doc))

    opened = _invoke(sliced, _tracking_argv(sliced, "--opening-holdings", str(record), "--json"))
    assert opened.exit_code == 0, opened.stdout
    assert json.loads(opened.stdout)["opening_birth"] == _SERIES_BIRTH.isoformat()

    late = _invoke(sliced, _tracking_argv(sliced, "--opening-holdings", str(record), "--since", "2026-07-11"))
    assert late.exit_code != 0
    assert "--since 2026-07-11 starts after the series' birth at 2026-07-10T20:00:00+00:00" in late.stdout


def _draft_book(journal: Path, at: datetime, book: dict[str, float]) -> Path:
    """`at`'s draft record as the boundary's draft writes it, each leg's `held_qty` Kraken's figure in `book` and its
    `cache_net` the Cache's, a lot of 0.001 BTC Kraken does not hold."""
    legs = [
        {
            "symbol": f"{base}/EUR",
            "weight": 0.0,
            "target_eur": 0.0,
            "close": 1.0,
            "held_qty": qty,
            "cache_net": qty + (0.001 if base == "BTC" else 0.0),
            "delta_eur": 0.0,
            "outcome": "on-target",
            "side": None,
            "qty": None,
            "notional_eur": None,
            "reason": "",
        }
        for base, qty in sorted(book.items())
    ]
    figures = dict.fromkeys(("nav", "eur_total", "eur_free", "equity_eur", "hwm_eur", "drawdown_bps", "day_loss_bps"))
    doc = figures | {
        "schema_version": ACCUM_SCHEMA_VERSION,
        "cycle_ts": at.isoformat(),
        "drafted_at": at.isoformat(),
        "status": "ok",
        "day_loss_hold": False,
        "plan_id": None,
        "legs": legs,
    }
    return write_accum_record(journal, at, doc)


def test_tracking_report_scores_each_cycle_against_krakens_book_the_next_draft_record_journaled(tmp_path):
    # Four synthetic cycles, Friday 16Z to Saturday 04Z, the window ending on Friday, a fill at 16Z starting the series.
    # 16Z is scored against the book 20Z's draft record journals and 20Z against Saturday 00Z's, read past the window.
    # Each book is the target of the cycle before it, so the week reads 0 bps; each cycle record's `held` and each draft
    # record's `cache_net`, the Cache's, carry a lot of 0.001 BTC Kraken does not hold.
    # Without Saturday 00Z's draft record 20Z is not scored, and the week carries no realized mean and names it.
    start = _SERIES_BIRTH - timedelta(hours=4)
    sliced = _synth_slice(tmp_path / "books", (2, 2, 2, 2), start=start)
    fill = _fill(at=(start + timedelta(minutes=1)).isoformat(), trade_id="T-16")
    (sliced.journal / f"{start:%Y-%m-%d}" / f"exec-{start:%H}.json").write_text(
        json.dumps(_rec([fill], cycle_ts=start.isoformat()))
    )
    argv = _tracking_argv(sliced, "--until", start.date().isoformat(), "--json")
    targets = [cycle["target_qty"] for cycle in json.loads(_invoke(sliced, argv).stdout)["floor"]["cycles"]]
    assert len(targets) == 2
    for offset, book in enumerate((dict.fromkeys(targets[0], 0.0), targets[0], targets[1])):
        at = start + timedelta(hours=4 * offset)
        _draft_book(sliced.journal, at, book)
        path = sliced.journal / f"{at:%Y-%m-%d}" / f"cycle-{at:%H}.json"
        path.write_text(json.dumps(json.loads(path.read_text()) | {"held": book | {"BTC": book["BTC"] + 0.001}}))

    run = _invoke(sliced, argv)
    assert run.exit_code == 0, run.stdout
    (week,) = json.loads(run.stdout)["tracking"]["weeks"]
    assert (week["realized_mean_bps"], week["unscored_from"]) == (pytest.approx(0.0, abs=1e-6), None)

    accum_record_path(sliced.journal, start + timedelta(hours=8)).unlink()
    (week,) = json.loads(_invoke(sliced, argv).stdout)["tracking"]["weeks"]
    assert (week["realized_mean_bps"], week["unscored_from"]) == (None, _SERIES_BIRTH.isoformat())


def test_tracking_report_aborts_on_an_unreadable_draft_record_past_the_window_naming_it(tmp_path):
    # Two synthetic cycles, Friday 16Z and 20Z, the window ending on Friday, and Saturday 00Z's draft record past it corrupt.
    start = _SERIES_BIRTH - timedelta(hours=4)
    sliced = _synth_slice(tmp_path / "corrupt", (2, 2), start=start)
    path = accum_record_path(sliced.journal, start + timedelta(hours=8))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("not json")

    run = _invoke(sliced, _tracking_argv(sliced, "--until", start.date().isoformat()))

    assert run.exit_code == 1
    assert f"accum record unreadable: {path}:" in run.stdout
    assert "it journals Kraken's book a cycle of the window is scored against" in run.stdout


def test_tracking_report_notes_a_week_whose_record_past_it_journals_no_book(tmp_path):
    # Next Monday's draft record, past the window, is absent and the week's other 41 boundaries journal a flat book, so
    # the week's last cycle is the first it cannot score.
    sliced = _synth_slice(tmp_path / "week", (2,) * 43, start=_SYNTH_WEEK_START)
    last = _SYNTH_WEEK_START + timedelta(days=7) - timedelta(hours=4)
    for offset in range(1, 42):
        _draft_book(sliced.journal, _SYNTH_WEEK_START + timedelta(hours=4 * offset), dict.fromkeys(_MODEL_BASES, 0.0))
    fill = _fill(at=(_SYNTH_WEEK_START + timedelta(minutes=1)).isoformat(), trade_id="T-00")
    (sliced.journal / f"{_SYNTH_WEEK_START:%Y-%m-%d}" / "exec-00.json").write_text(
        json.dumps(_rec([fill], cycle_ts=_SYNTH_WEEK_START.isoformat()))
    )

    run = _invoke(sliced, _tracking_argv(sliced, "--until", last.date().isoformat(), "--gate-from", _SYNTH_WEEK))

    assert run.exit_code == 0, run.stdout
    assert f"no journaled book after {last.isoformat()}" in run.stdout


def test_tracking_report_with_an_opening_record_leaves_the_earlier_series_out_of_every_block(tmp_path):
    # Four synthetic cycles, Friday 16Z to Saturday 04Z, the series born at 20Z: a fill at 16Z, an earlier series', at
    # 0.5 % of its notional, and one at the birth at 0.1 %. Only the birth's cycles and its fill reach the payload.
    sliced = _synth_slice(tmp_path / "earlier", (2, 2, 2, 2), start=_SERIES_BIRTH - timedelta(hours=4))
    symbol = "BTC/EUR"
    close = basket_fixture.grids(_SERIES_BIRTH)[240][1][symbol][-1]
    for at, fee in ((_SERIES_BIRTH - timedelta(hours=4), 0.005), (_SERIES_BIRTH, 0.001)):
        fill = _fill(
            at=(at + timedelta(minutes=1)).isoformat(), qty=0.001, px=close, fee=fee * 0.001 * close, trade_id=f"T-{at:%H}"
        )
        (sliced.journal / f"{at:%Y-%m-%d}" / f"exec-{at:%H}.json").write_text(
            json.dumps(_rec([fill], symbol=symbol, cycle_ts=at.isoformat()))
        )
    doc = _opening_doc()
    doc["birth"] = _SERIES_BIRTH.isoformat()
    record = tmp_path / "opening-holdings.json"
    record.write_text(json.dumps(doc))

    run = _invoke(sliced, _tracking_argv(sliced, "--opening-holdings", str(record), "--json"))
    assert run.exit_code == 0, run.stdout
    payload = json.loads(run.stdout)
    assert payload["n_cycles"] == 3
    series = [(_SERIES_BIRTH + timedelta(hours=4 * i)).isoformat() for i in range(3)]
    assert [cycle["cycle_ts"] for cycle in payload["floor"]["cycles"]] == series
    assert (payload["cost"]["n_fills"], payload["cost"]["realized_fee_per_side"]) == (1, pytest.approx(0.001))


def test_tracking_report_with_an_opening_record_reconciles_the_export_from_the_birth(tmp_path):
    # The earlier series' 16Z fill and the birth's 20Z fill, each with its trade row in the export: the row before the
    # birth is neither matched nor unmatched, and the reconciliation reads ok on the birth's row alone.
    sliced = _synth_slice(tmp_path / "earlier", (2, 2, 2, 2), start=_SERIES_BIRTH - timedelta(hours=4))
    symbol = "BTC/EUR"
    close = basket_fixture.grids(_SERIES_BIRTH)[240][1][symbol][-1]
    rows = []
    for at in (_SERIES_BIRTH - timedelta(hours=4), _SERIES_BIRTH):
        fill = _fill(
            at=(at + timedelta(minutes=1)).isoformat(), qty=0.001, px=close, fee=0.001 * 0.001 * close, trade_id=f"T-{at:%H}"
        )
        (sliced.journal / f"{at:%Y-%m-%d}" / f"exec-{at:%H}.json").write_text(
            json.dumps(_rec([fill], symbol=symbol, cycle_ts=at.isoformat()))
        )
        rows.append(
            f'"L-{at:%H}","T-{at:%H}","{at + timedelta(minutes=1):%Y-%m-%d %H:%M:%S}","trade","","currency","XXBT","0.001","0","0.001"'
        )
    export = _export(tmp_path, rows)
    doc = _opening_doc()
    doc["birth"] = _SERIES_BIRTH.isoformat()
    record = tmp_path / "opening-holdings.json"
    record.write_text(json.dumps(doc))

    run = _invoke(sliced, _tracking_argv(sliced, "--opening-holdings", str(record), "--ledger-export", str(export), "--json"))
    assert run.exit_code == 0, run.stdout
    reconciliation = json.loads(run.stdout)["reconciliation"]
    assert (reconciliation["status"], reconciliation["matched"], reconciliation["unmatched"]) == ("ok", 1, [])


def test_tracking_report_with_an_opening_record_opens_no_record_before_the_birth(tmp_path):
    # A cycle record and an execution record at 16Z, the earlier series', that will not read: handed the opening record,
    # the read never opens them and exits 0 over the birth's three cycles.
    sliced = _synth_slice(tmp_path / "earlier", (2, 2, 2, 2), start=_SERIES_BIRTH - timedelta(hours=4))
    before = _SERIES_BIRTH - timedelta(hours=4)
    day = sliced.journal / f"{before:%Y-%m-%d}"
    (day / f"cycle-{before:%H}.json").write_text("not json")
    (day / f"exec-{before:%H}.json").write_text("not json")
    doc = _opening_doc()
    doc["birth"] = _SERIES_BIRTH.isoformat()
    record = tmp_path / "opening-holdings.json"
    record.write_text(json.dumps(doc))

    run = _invoke(sliced, _tracking_argv(sliced, "--opening-holdings", str(record), "--json"))
    assert run.exit_code == 0, run.stdout
    assert json.loads(run.stdout)["n_cycles"] == 3


# --- the journaled per-cycle NAV (T0150) ----------------------------------------------------------


def _stage_at(ts, *, nav=None):
    """One minimal stage: a single BTC leg priced at 100.0, target weight 1.0."""
    return CycleStages(
        cycle_ts=ts,
        sleeve_positions={},
        combined={"BTC": 1.0},
        capped={"BTC": 1.0},
        limited={"BTC": 1.0},
        final={"BTC": 1.0},
        multiplier=1.0,
        closes={"BTC": 100.0},
        cap_bound=False,
        nav=nav,
    )


def _flat_after(*stamps):
    """A flat book -- no BTC -- at the boundary after each stamp."""
    return {ts + timedelta(hours=4): {"BTC": 0.0} for ts in stamps}


def test_the_journaled_nav_moves_drift_bps_itself_not_only_the_eur_restatement():
    """`drift_bps` -- the operand the kill switch trips on -- must come from the journaled NAV.

    The sibling tests run a FLAT book, where drift_eur reduces to `nav * sum|weight|` and the bps
    ratio is NAV-INVARIANT by construction: they can only ever discriminate via drift_eur. A held
    book breaks that symmetry, so this is the one test that fails if bps is taken from the live
    scalar while drift_eur is taken from the journaled value.
    """
    ts = datetime(2026, 8, 1, tzinfo=UTC)
    # Holding exactly the target the journaled NAV implies: 1.0 * 1000 / 100 = 10 BTC. Under the
    # journaled 1000 the book is perfectly on target -> 0 bps. Under the live 2000 the target
    # would be 20 BTC, so the same book is 10 BTC short -> 1000 EUR / 2000 NAV = 5000 bps.
    held_the_journaled_target = {ts + timedelta(hours=4): {"BTC": 10.0}}
    out = realized_drift([_stage_at(ts, nav=1000.0)], 2000.0, books=held_the_journaled_target)
    assert out["cycles"][0]["drift_bps"] == pytest.approx(0.0)
    assert out["cycles"][0]["drift_eur"] == pytest.approx(0.0)

    # The same book scored with NO journaled NAV falls back to the live scalar, and then reads the
    # full 5000 bps -- which is what the assertion above is discriminating against.
    fallback = realized_drift([_stage_at(ts, nav=None)], 2000.0, books=held_the_journaled_target)
    assert fallback["cycles"][0]["drift_bps"] == pytest.approx(5000.0)


def test_a_cycle_is_scored_under_its_own_journaled_nav():
    """The fix T0150 exists for: a `shadow_nav_eur` change must not re-score a closed week against a
    denominator nobody traded under. A cycle carrying its own NAV is scored under THAT."""
    ts = datetime(2026, 8, 1, tzinfo=UTC)
    # Journaled 1000, live 2000. Flat book, so drift is the whole target: 1000/100 * 100 = 1000 EUR
    # over a 1000 NAV = 10_000 bps. Scored under the LIVE nav it would read 10_000 too (2000/100*100
    # over 2000) -- so the discriminating assertion is drift_eur, which is bps/10_000 * nav.
    out = realized_drift([_stage_at(ts, nav=1000.0)], 2000.0, books=_flat_after(ts))
    assert out["cycles"][0]["drift_eur"] == pytest.approx(1000.0)  # journaled, not the live 2000


def test_a_cycle_without_a_journaled_nav_falls_back_to_the_live_one():
    """Every record written before the key existed. The fallback is what keeps those weeks
    scoreable at all, and it reproduces exactly today's behaviour."""
    ts = datetime(2026, 8, 1, tzinfo=UTC)
    out = realized_drift([_stage_at(ts, nav=None)], 2000.0, books=_flat_after(ts))
    assert out["cycles"][0]["drift_eur"] == pytest.approx(2000.0)


def test_a_week_straddling_the_widening_scores_each_cycle_under_its_own_nav():
    """The straddle case: some cycles predate the key, some carry it. Each is scored under the NAV
    that was live for IT -- mixing is correct here, because drift is a per-cycle quantity."""
    a, b = datetime(2026, 8, 1, tzinfo=UTC), datetime(2026, 8, 1, 4, tzinfo=UTC)
    out = realized_drift([_stage_at(a, nav=None), _stage_at(b, nav=1000.0)], 2000.0, books=_flat_after(a, b))
    assert [r["drift_eur"] for r in out["cycles"]] == [pytest.approx(2000.0), pytest.approx(1000.0)]


def test_a_journaled_nav_that_is_not_positive_is_refused():
    """Same refusal the scalar gets: a zero divides by zero and a negative signs every reading."""
    ts = datetime(2026, 8, 1, tzinfo=UTC)
    for bad in (0.0, -1.0, float("nan")):
        with pytest.raises(EngineError, match="NAV"):
            realized_drift([_stage_at(ts, nav=bad)], 2000.0, books=_flat_after(ts))


# --- the placing floor and the compared NAV, from the command ----------------------------------------


def test_tracking_report_counts_the_cycle_plans_placing_boundaries_at_a_floor_of_3_by_default(tmp_path):
    # Four synthetic cycles, Friday 16Z to Saturday 04Z: 16Z's execution record holds its own plan's acknowledged order and
    # a drill's fill, 20Z's its own plan's rejected order, Saturday 00Z's the arm file off, Saturday 04Z's a start's re-stamp
    # inside its gap. One boundary placed, one paused, and a bare run's floor is 3.
    start = _SERIES_BIRTH - timedelta(hours=4)
    sliced = _synth_slice(tmp_path / "placing", (2, 2, 2, 2), start=start)
    drill_fill = _fill(at=(start + timedelta(minutes=1)).isoformat())
    rejected = {"type": "OrderRejected", "at": _SERIES_BIRTH.isoformat()}
    paused = _SERIES_BIRTH + timedelta(hours=4)
    restamped = paused + timedelta(hours=4)
    rows = {
        start: [_plan_row("r3-20260710-16", [_ACCEPTED]), _plan_row("drill-1", [drill_fill])],
        _SERIES_BIRTH: [_plan_row("r3-20260710-20", [rejected])],
        paused: [],
        restamped: [],
    }
    gates = {
        paused: {"level": "none", "reasons": ["arm_file_absent"]},
        restamped: {
            "level": "none",
            "reasons": ["arm_file_absent", "restart_hold"],
            "evaluated_at": (restamped + timedelta(hours=2, minutes=29)).isoformat(),
        },
    }
    for at, submitted in rows.items():
        (sliced.journal / f"{at:%Y-%m-%d}" / f"exec-{at:%H}.json").write_text(
            json.dumps(_exec_doc(at.isoformat(), submitted) | gates.get(at, {}))
        )

    run = _invoke(sliced, _tracking_argv(sliced, "--json"))
    assert run.exit_code == 0, run.stdout
    tracking = json.loads(run.stdout)["tracking"]
    assert tracking["min_placing_boundaries"] == 3
    assert [(week["placing_boundaries"], week["paused_at"]) for week in tracking["weeks"]] == [(1, [paused.isoformat()])]

    floored = _invoke(sliced, _tracking_argv(sliced))
    assert floored.exit_code == 0, floored.stdout
    header = next(line for line in floored.stdout.splitlines() if line.startswith("week "))
    verdict = next(line for line in floored.stdout.splitlines() if line.startswith("Verdict:"))
    assert "placing" in header.split() and "holds at least 3 placing boundaries, and has no boundary under a pause." in verdict

    unfloored = _invoke(sliced, _tracking_argv(sliced, "--min-placing-boundaries", "0"))
    assert unfloored.exit_code == 0, unfloored.stdout
    assert "No placing floor was applied (--min-placing-boundaries 0)" in unfloored.stdout


def test_tracking_report_refuses_a_nav_the_windows_cycle_records_do_not_journal(tmp_path):
    # Two synthetic cycles journaling NAV 2,500: a read at 1,000 quotes the floor too wide, so it is refused, naming the NAV.
    sliced = _synth_slice(tmp_path / "nav", (2, 2))
    for path in sorted(sliced.journal.rglob("cycle-*.json")):
        path.write_text(json.dumps(json.loads(path.read_text()) | {"nav": 2500.0}))

    refused = _invoke(sliced, _tracking_argv(sliced, "--simulated-fills"))
    assert refused.exit_code != 0
    assert "the window's cycle records journal NAV 2500 and this read compares at 1000 -- pass --nav 2500" in refused.stdout

    read = _invoke(sliced, _tracking_argv(sliced, "--simulated-fills", "--json", nav="2500"))
    assert read.exit_code == 0, read.stdout
    assert json.loads(read.stdout)["nav"] == 2500.0

    simulated = _invoke(sliced, _tracking_argv(sliced, "--simulated-fills", nav="2500"))
    assert simulated.exit_code == 0, simulated.stdout
    verdict = next(line for line in simulated.stdout.splitlines() if line.startswith("Verdict:"))
    assert "placing boundaries" not in verdict and "No placing floor" not in simulated.stdout


def test_tracking_report_reads_a_window_across_two_journaled_navs_as_before(tmp_path):
    # A window across a NAV change, 1,000 then 2,500, is read at the compared NAV as before, not refused; compared at
    # 2,500, a refusal reading only the first journaled NAV would fire here.
    sliced = _synth_slice(tmp_path / "two-navs", (2, 2))
    first, last = sorted(sliced.journal.rglob("cycle-*.json"))
    first.write_text(json.dumps(json.loads(first.read_text()) | {"nav": 1000.0}))
    last.write_text(json.dumps(json.loads(last.read_text()) | {"nav": 2500.0}))

    read = _invoke(sliced, _tracking_argv(sliced, "--simulated-fills", "--json", nav="2500"))
    assert read.exit_code == 0, read.stdout
    assert json.loads(read.stdout)["nav"] == 2500.0
