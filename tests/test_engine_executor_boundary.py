"""The boundary's cycle plan: the book read, the table, the window, the carry, the record, the gap gauge.

Its tests reach `cli/config.py`, `cli/engine/probeplan.py`, `cli/engine/tracking.py`, `cli/engine/venue.py` and
`tests/fixtures/rung2/venue-12.json` through `tests/engine_executor_builders.py` and the doubles of
`tests/test_engine_executor.py`; each is named here so `infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import dataclasses
import json
import logging
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from nautilus_trader.model import Currency, CurrencyType, Money
from test_engine_executor import (
    NOW,
    RecordingMetrics,
    StubCache,
    StubClient,
    _all_instruments,
    _fake_instrument,
    _VenueHoldings,
    _VenuePositions,
)

import cli.engine.executor as executor_module
from cli.engine.accumledger import accum_record_path, read_accum_record, write_accum_record
from cli.engine.draftplan import LEGS, Constraints, DraftPlanError, assemble_plans, decide_leg, parse_balance_export, venue_balance
from cli.engine.errors import EngineError
from cli.engine.execgate import ARM_FILE, GateLevel, exec_dir
from cli.engine.execledger import update_submitted_row
from cli.engine.executor import set_executor_hooks
from cli.engine.instruments import INSTRUMENT_IDS
from cli.engine.journal import from_json
from cli.engine.node import ShadowStrategy
from tests import kraken_loopback
from tests.engine_executor_builders import (
    _HEALTHY_FILLS,
    _IN_WEEK,
    _RUNG2_12Z,
    RUNG2,
    _accepted,
    _accum,
    _accum_doc,
    _advance_with_quotes,
    _boundary,
    _boundary_executor,
    _cache_config,
    _config,
    _deliver_fill,
    _drop_plan,
    _executor,
    _executor_errors,
    _intent,
    _intent_entry,
    _intent_outcome,
    _journal_cycle_record,
    _journal_week,
    _left_pending_cancel,
    _loopback_credentials,
    _only,
    _plan_dict,
    _plan_entry,
    _quote,
    _record,
    _rung2_record,
    _rung2_venue,
    _series_start_path,
    _submitted_row,
    _the_ten_at,
    _ticks,
    _tracking_states,
)

_TEN_EUR_LEGS = sorted(executor_module._SPOT_SYMBOL_BY_BASE.values())


def _rung2_holdings() -> dict[str, float]:
    """`balance.json`'s nine coins under their EUR pairs, read by the rung-2 helper's own parse."""
    export = parse_balance_export(json.loads((RUNG2 / "balance.json").read_text()))
    return {f"{base}/EUR": qty for base, qty in export.held.items()}


def _legs(tmp_path: Path, when: datetime = _RUNG2_12Z) -> dict[str, dict]:
    return {leg["symbol"]: leg for leg in _accum(tmp_path, when)["legs"]}


def test_rung_twos_entry_day_drafts_the_ten_legs_at_nav_1000_with_the_notionals_the_floor_arithmetic_gives(tmp_path):
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=RUNG2 / "cycle-12.json",
        holdings={},
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
    )
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    plan = _plan_entry(tmp_path, when=_RUNG2_12Z)
    assert plan["plan_id"] == "r3-20261005-12" and plan["disposition"] == "accepted"
    intents = {i["symbol"]: i for i in plan["plan"]["intents"]}
    assert set(intents) == set(_TEN_EUR_LEGS) and "LINK/EUR" in intents
    # targets 38.6427 and 15.3318, a buy floored to the cent
    assert intents["BTC/EUR"]["notional_eur"] == pytest.approx(38.64, abs=0.005)
    assert intents["LINK/EUR"]["notional_eur"] == pytest.approx(15.33, abs=0.005)
    record = _accum(tmp_path)
    assert record["status"] == "ok" and record["nav"] == 1000.0 and record["eur_free"] == 1500.0
    assert record["plan_id"] == "r3-20261005-12" and all(leg["outcome"] == "placed" for leg in record["legs"])


_TEN_THIRTY_QTY = 0.00109968


def _sell_all_eth(tmp_path, **kwargs):
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=_only("BTC/EUR")),
        holdings={"ETH/EUR": kwargs.pop("held", _TEN_THIRTY_QTY)},
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
        **kwargs,
    )
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    return _legs(tmp_path)["ETH/EUR"]


def test_the_boundary_places_the_ten_thirty_sell_on_the_caches_floor_alone(tmp_path):
    assert _sell_all_eth(tmp_path)["outcome"] == "placed"


def test_the_boundary_carries_the_ten_thirty_sell_under_the_listings_raised_floor(tmp_path):
    leg = _sell_all_eth(tmp_path, listed_floors={"ETH/EUR": 0.002})
    assert leg["outcome"] == "carried" and leg["qty"] is None
    assert leg["reason"] == f"sell {_TEN_THIRTY_QTY:.10g} is under ordermin 0.002"


def test_the_boundary_holds_a_lowered_floor_at_the_caches_and_drafts_no_sell_between_them(tmp_path):
    leg = _sell_all_eth(tmp_path, held=0.0015, cache_ordermin={"ETH/EUR": 0.002}, listed_floors={"ETH/EUR": 0.001})
    assert leg["outcome"] == "carried" and leg["reason"] == "sell 0.0015 is under ordermin 0.002"


def _ten_thirty_plan_run(tmp_path, listed):
    eth = INSTRUMENT_IDS["ETH/EUR"]
    client = StubClient(StubCache(instruments=_all_instruments() | {eth: _fake_instrument(eth, ordermin=0.001)}))
    ex = _executor(tmp_path, client=client, venue_holdings=_VenueHoldings({"ETH/EUR": _TEN_THIRTY_QTY}, ordermin=listed))
    _drop_plan(
        tmp_path,
        _plan_dict(intents=[_intent(symbol="ETH/EUR", side="sell", action="close", notional_eur=None, qty=_TEN_THIRTY_QTY)]),
    )
    ex.on_timer(NOW)
    ex.on_quote(_quote(eth, bid=3000.0, ask=3001.0))
    return client


def test_a_plan_holding_the_ten_thirty_sell_is_submitted_on_the_caches_floor_alone(tmp_path):
    assert len(_ten_thirty_plan_run(tmp_path, None).submitted) == 1


def test_a_plan_holding_the_ten_thirty_sell_is_refused_under_the_listings_raised_floor(tmp_path):
    client = _ten_thirty_plan_run(tmp_path, {"ETH/EUR": 0.002})
    assert client.submitted == []
    assert "is below ordermin 0.002" in _intent_entry(tmp_path, 0)["reasons"][0]


def test_the_boundary_holds_the_floor_of_the_book_it_just_read(tmp_path):
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=_only("BTC/EUR")),
        holdings={"ETH/EUR": _TEN_THIRTY_QTY},
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
        listed_floors={"ETH/EUR": 0.002},
    )
    holdings = ex._venue_holdings
    # The startup pass's book names no floor, the boundary's the raised one.
    ex._venue_holdings = lambda: dataclasses.replace(holdings(), ordermin={}) if holdings.calls == 0 else holdings()
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    leg = _legs(tmp_path)["ETH/EUR"]
    assert holdings.calls == 2 and leg["outcome"] == "carried"
    assert leg["reason"] == f"sell {_TEN_THIRTY_QTY:.10g} is under ordermin 0.002"


def _adapter_figure(code: str, venue_figure: str) -> float:
    """Kraken's balance as `read_venue_book` hands it on, rounded into the adapter's 8-decimal `Money`. A raw 10-decimal
    float would let `decide_leg`'s own floor cut the sell, and a fix that changed nothing would pass."""
    return float(Money.from_decimal(Decimal(venue_figure), Currency(code, 8, 0, code, CurrencyType.CRYPTO)))


def _boundary_over(tmp_path, holdings, targets=None, **kwargs):
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=_the_ten_at(0.0) if targets is None else targets),
        holdings=holdings,
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
        **kwargs,
    )
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    return ex, client


@pytest.mark.parametrize(
    ("coin", "venue_figure", "ordermin", "reported", "sent", "touch"),
    [
        ("SOL", "0.0533535388", 0.05, "0.05335354", "0.05335353", (186.4, 186.41)),
        ("DOGE", "60.27949807", 50.0, "60.27949807", "60.27949806", (0.2137, 0.2138)),
        ("BTC", "0.0001465538", 5e-05, "0.00014655", "0.00014654", (98250.0, 98250.1)),
        ("DOT", "5.1890957849", 3.9, "5.18909578", "5.18909577", (3.871, 3.8711)),
        ("DOGE", "1500.1234567849", 50.0, "1500.12345678", "1500.12345677", (0.2137, 0.2138)),
    ],
)
def test_a_whole_leg_sell_goes_out_one_unit_under_the_venues_rounded_figure(
    tmp_path, coin, venue_figure, ordermin, reported, sent, touch
):
    symbol = f"{coin}/EUR"
    held = _adapter_figure(coin, venue_figure)
    assert held == float(reported)
    ex, client = _boundary_over(tmp_path, {symbol: held}, cache_ordermin={symbol: ordermin})
    leg = _legs(tmp_path)[symbol]
    assert (leg["outcome"], leg["held_qty"], leg["qty"]) == ("placed", float(reported), float(sent))
    assert leg["reason"] == (
        f"the whole leg: the remainder would be under ordermin; one unit under the venue's {reported}, which the adapter "
        "rounds to 8 decimals"
    )
    intents = _plan_entry(tmp_path, when=_RUNG2_12Z)["plan"]["intents"]
    assert [(i["symbol"], i["qty"]) for i in intents] == [(symbol, float(sent))]
    ex.on_quote(_quote(f"{symbol}.KRAKEN", bid=touch[0], ask=touch[1]))
    assert str(client.submitted[-1][0].quantity) == sent


def test_a_whole_leg_whose_one_unit_cut_falls_under_ordermin_is_carried_and_never_sent(tmp_path):
    ex, client = _boundary_over(tmp_path, {"SOL/EUR": 0.05}, cache_ordermin={"SOL/EUR": 0.05})
    sol = _legs(tmp_path)["SOL/EUR"]
    assert (sol["outcome"], sol["side"], sol["qty"]) == ("carried", "sell", None)
    assert sol["reason"] == (
        "one unit under the venue's 0.05000000, which the adapter rounds to 8 decimals, is under ordermin 0.05"
    )
    assert _accum(tmp_path)["plan_id"] is None
    ex.on_quote(_quote("SOL/EUR.KRAKEN", bid=186.4, ask=186.41))
    assert client.submitted == []


def test_a_whole_leg_whose_one_unit_cut_lands_on_ordermin_is_sent_at_ordermin(tmp_path):
    held = _adapter_figure("SOL", "0.0500000100")
    assert held == 0.05000001
    ex, client = _boundary_over(tmp_path, {"SOL/EUR": held}, cache_ordermin={"SOL/EUR": 0.05})
    sol = _legs(tmp_path)["SOL/EUR"]
    assert (sol["outcome"], sol["held_qty"], sol["qty"]) == ("placed", 0.05000001, 0.05)
    ex.on_quote(_quote("SOL/EUR.KRAKEN", bid=186.4, ask=186.41))
    assert str(client.submitted[-1][0].quantity) == "0.05000000"


def test_a_whole_leg_whose_float_reads_under_its_8_decimal_figure_goes_out_one_unit_under_and_never_two(tmp_path):
    held = _adapter_figure("DOGE", "1236.2200751449")
    assert f"{held:.8f}" == "1236.22007514" and held < 1236.22007514
    ex, client = _boundary_over(tmp_path, {"DOGE/EUR": held}, cache_ordermin={"DOGE/EUR": 50.0})
    leg = _legs(tmp_path)["DOGE/EUR"]
    assert (leg["outcome"], leg["qty"]) == ("placed", 1236.22007513)
    assert leg["reason"] == "the whole leg: the remainder would be under ordermin"
    ex.on_quote(_quote("DOGE/EUR.KRAKEN", bid=0.2137, ask=0.2138))
    assert str(client.submitted[-1][0].quantity) == "1236.22007513"


def test_the_cut_bounds_a_sell_by_the_spot_balance_where_a_margin_long_sits_on_the_pair(tmp_path):
    spot = _adapter_figure("SOL", "0.0533535388")
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=_the_ten_at(0.0)),
        holdings={"SOL/EUR": spot},
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
        cache_ordermin={"SOL/EUR": 0.05},
    )
    holdings = ex._venue_holdings
    ex._venue_holdings = lambda: dataclasses.replace(holdings(), held=holdings.held | {"SOL/EUR": 0.15335354})
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    sol = _legs(tmp_path)["SOL/EUR"]
    assert (sol["outcome"], sol["held_qty"], sol["qty"]) == ("placed", 0.15335354, 0.05335353)
    assert sol["reason"] == (
        "the whole leg: the remainder would be under ordermin; one unit under the venue's 0.05335354, which the adapter "
        "rounds to 8 decimals"
    )
    ex.on_quote(_quote("SOL/EUR.KRAKEN", bid=186.4, ask=186.41))
    assert str(client.submitted[-1][0].quantity) == "0.05335353"


def test_the_cut_leaves_buys_partial_sells_and_the_venues_figure_alone(tmp_path):
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    sol = _adapter_figure("SOL", "0.0533535388")
    assert sol == 0.05335354
    holdings = {"SOL/EUR": sol, "ETH/EUR": 0.02, "DOT/EUR": 3e-08}
    with _executor_errors(level=logging.WARNING) as records:
        _boundary_over(tmp_path, holdings, _only("BTC/EUR", "ETH/EUR"), cache_ordermin={"SOL/EUR": 0.05})
    legs = _legs(tmp_path)
    assert (legs["ETH/EUR"]["outcome"], legs["ETH/EUR"]["qty"], legs["ETH/EUR"]["reason"]) == ("placed", 0.01213909, "")
    assert (legs["BTC/EUR"]["outcome"], legs["BTC/EUR"]["notional_eur"]) == ("placed", 38.64)
    assert legs["SOL/EUR"]["held_qty"] == 0.05335354
    assert (
        "the venue holds 0.05335354 SOL/EUR where the Cache reads 0 -- the position gauge takes the venue's figure at the boundary read"
    ) in [r.getMessage() for r in records]
    assert {("SOL/EUR", 0.05335354), ("DOT/EUR", 3e-08)} <= set(metrics.positions)
    dot = legs["DOT/EUR"]
    assert (dot["held_qty"], dot["outcome"], dot["reason"]) == (3e-08, "carried", "sell 3e-08 is under ordermin 3.9")


@pytest.mark.parametrize(("listed", "disposition"), [(None, "refused"), ({"BTC/EUR": 0.001}, "accepted")])
def test_the_mixed_inventory_floor_is_the_floor_the_engine_holds(tmp_path, listed, disposition):
    """0.0005 BTC is over the stub's 0.0001 and under a listing floor of 0.001: inventory on the Cache's floor alone, dust under the one held."""
    ex = _executor(
        tmp_path,
        client=StubClient(),
        config=_cache_config(tmp_path),
        venue_holdings=_VenueHoldings({"BTC/EUR": 0.0005}, ordermin=listed),
        venue_positions=_VenuePositions({}),
    )
    _drop_plan(tmp_path, _plan_dict(intents=[_intent(leverage=2)]))
    ex.on_timer(NOW)
    assert _plan_entry(tmp_path)["disposition"] == disposition


@pytest.mark.parametrize(
    ("cached", "listed", "held", "lines"),
    [(0.0001, 0.01, 0.005, 0), (0.0001, 0.001, 0.005, 1), (0.02, 0.001, 0.01, 0), (None, 0.01, 0.005, 0)],
)
def test_the_dust_floor_is_the_floor_the_engine_holds(tmp_path, cached, listed, held, lines):
    btc = INSTRUMENT_IDS["BTC/EUR"]
    instruments = _all_instruments() | {btc: _fake_instrument(btc, ordermin=cached)}
    ex = _executor(tmp_path, client=StubClient(StubCache(instruments=instruments)), venue_holdings=_VenueHoldings())
    book = _VenueHoldings({"BTC/EUR": held}, ordermin={"BTC/EUR": listed})()
    with _executor_errors(logging.WARNING) as warnings:
        ex._settle_from_book(book, "the startup pass")
    assert len([r for r in warnings if "the venue holds" in r.getMessage()]) == lines


def test_a_boundarys_snapshot_holds_the_floor_of_the_executors_newest_book(tmp_path):
    eth = INSTRUMENT_IDS["ETH/EUR"]
    cache = StubCache(instruments=_all_instruments() | {eth: _fake_instrument(eth, ordermin=0.001)})
    ex = _executor(tmp_path, client=StubClient(cache), venue_holdings=_VenueHoldings({}, ordermin={"ETH/EUR": 0.002}))
    strategy = SimpleNamespace(cache=cache, _now=lambda: NOW, _executor=ex)
    assert ShadowStrategy._snapshot_venue_state(strategy).instruments["ETH/EUR"].ordermin == 0.001
    ex._settle_positions_from_venue("the startup pass")
    assert ShadowStrategy._snapshot_venue_state(strategy).instruments["ETH/EUR"].ordermin == 0.002


def test_a_process_that_has_read_no_book_lists_no_floors(tmp_path):
    assert _executor(tmp_path, venue_holdings=_VenueHoldings()).listed_ordermin() is None


def test_a_book_read_that_fails_leaves_the_previous_floors_standing(tmp_path):
    holdings = _VenueHoldings({}, ordermin={"ETH/EUR": 0.002})
    ex = _executor(tmp_path, venue_holdings=holdings)
    assert ex._settle_positions_from_venue("the startup pass") is True
    holdings._raises = EngineError("the read failed")
    assert ex._settle_positions_from_venue("the re-read pass") is False
    assert ex.listed_ordermin() == {"ETH/EUR": 0.002}


def test_the_loops_rows_at_eur_720_on_the_nine_legs_equal_the_helpers_decision_rows(tmp_path, monkeypatch):
    """The helper's rows are recomputed here -- `decide_leg` at its hand-window defaults over the same fixtures, the
    box's own decision log being gitignored -- and the loop's are its table's, as `decide_leg` returns them before the
    cash trim and the plan, where the two differ by design: the reserve, the split and the cap."""
    rows: list = []
    real = executor_module.decide_leg
    monkeypatch.setattr(executor_module, "decide_leg", lambda *args, **kwargs: rows.append(real(*args, **kwargs)) or rows[-1])
    holdings = _rung2_holdings()
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, nav=720.0),
        holdings=holdings,
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
    )
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)

    record = from_json((RUNG2 / "cycle-12.json").read_text())
    venue = _rung2_venue()["state"]
    helper = [
        decide_leg(
            symbol,
            weight=record.final_targets[symbol],
            price=record.closes[symbol.split("/")[0]],
            constraints=Constraints(
                ordermin=venue["instruments"][symbol]["ordermin"], lot_step=venue["instruments"][symbol]["lot_step"]
            ),
            kraken_held=holdings[symbol],
            engine_held=None,
            venue_b=venue_balance(venue["balances"], symbol.split("/")[0]),
        )
        for symbol in LEGS
    ]

    def _row(leg):
        return (leg.symbol, leg.outcome, leg.side, leg.notional_eur, leg.qty, leg.reason)

    loop = {leg.symbol: _row(leg) for leg in rows}
    assert sorted(loop) == _TEN_EUR_LEGS
    assert [loop[leg.symbol] for leg in helper] == [_row(leg) for leg in helper]
    assert {leg.outcome for leg in helper} == {"placed", "carried"}


def test_a_sidecar_boundary_writes_no_cycle_and_drafts_nothing(tmp_path):
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=RUNG2 / "cycle-12.json",
        holdings={},
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
    )
    (tmp_path / "journal" / f"{_RUNG2_12Z:%Y-%m-%d}" / "failed-cycle-12.json").write_text("{}")
    ex.on_boundary(_RUNG2_12Z)
    _ticks(ex, clock, 2)
    record = _accum(tmp_path)
    assert record["status"] == "no-cycle" and record["legs"] == [] and record["plan_id"] is None
    assert _record(tmp_path, _RUNG2_12Z)["plans"] == [] and metrics.not_drafted == [True]


@pytest.mark.parametrize("sidecar", [False, True], ids=["a-cycle-record", "a-failed-cycle-sidecar"])
@pytest.mark.parametrize("enter", ["the-boundary-alert", "the-first-ticks-re-arm"])
def test_with_the_loop_switched_off_no_boundary_drafts_marks_mints_or_submits_though_both_keys_are_up(tmp_path, enter, sidecar):
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=RUNG2 / "cycle-12.json",
        holdings={},
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
        accumulation_enabled=False,
        exec_armed=True,
    )
    assert (exec_dir(tmp_path) / ARM_FILE).exists() and ex._gate.evaluate(clock.now).level == GateLevel.FULL
    if sidecar:
        (tmp_path / "journal" / f"{_RUNG2_12Z:%Y-%m-%d}" / "failed-cycle-12.json").write_text("{}")
    with _executor_errors(logging.INFO) as records:
        if enter == "the-boundary-alert":
            ex.on_boundary(_RUNG2_12Z)
        _ticks(ex, clock, 3)
    assert not accum_record_path(tmp_path / "journal", _RUNG2_12Z).exists()
    assert not _series_start_path(tmp_path).exists()
    assert client.submitted == [] and ex._plan is None and ex._pending_draft is None
    assert (metrics.gaps, metrics.equity, metrics.drawdowns, metrics.not_drafted) == ([], [], [], [])
    assert [r.getMessage() for r in records if "accumulation loop" in r.getMessage()] == [
        "accumulation loop disabled by config; the boundary drafts nothing"
    ]
    if enter == "the-boundary-alert":
        assert _record(tmp_path, _RUNG2_12Z)["plans"] == [] and metrics.tracking == [executor_module._TRACKING_DISARMED]


def test_with_the_loop_switched_off_a_hand_placed_plan_is_picked_up_and_submitted(tmp_path):
    client = StubClient()
    ex = _executor(tmp_path, client=client, config=_config(tmp_path, accumulation_enabled=False))
    _drop_plan(tmp_path, _plan_dict())
    ex.on_timer(NOW)
    ex.on_quote(_quote())
    assert len(client.submitted) == 1 and _plan_entry(tmp_path)["plan_id"] == "p-1"


def test_a_book_read_that_fails_three_ticks_writes_book_unread_and_the_next_boundary_absorbs_the_gap(tmp_path):
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=RUNG2 / "cycle-12.json",
        holdings={},
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
    )
    holdings = ex._venue_holdings
    holdings._raises = RuntimeError("EAPI:Invalid nonce")
    ex.on_boundary(_RUNG2_12Z)
    _ticks(ex, clock, 3)
    assert accum_record_path(tmp_path / "journal", _RUNG2_12Z).exists()
    record = _accum(tmp_path)
    assert record["status"] == "book-unread" and record["legs"] == [] and record["eur_free"] is None
    assert _record(tmp_path, _RUNG2_12Z)["plans"] == [] and holdings.calls == 4  # the startup pass's, then three

    later = _RUNG2_12Z + timedelta(hours=4)
    _journal_cycle_record(tmp_path, _rung2_record(tmp_path, cycle_ts=later))
    holdings._raises = None
    clock.now = later + timedelta(minutes=2)
    ex.on_boundary(later)
    ex.on_timer(clock.now)
    plan = _plan_entry(tmp_path, when=later)
    assert plan["plan_id"] == "r3-20261005-16" and plan["disposition"] == "accepted"
    assert {i["symbol"] for i in plan["plan"]["intents"]} == set(_TEN_EUR_LEGS)


def test_an_earn_coded_basket_coin_refuses_the_drafts_held_and_three_ticks_write_book_unread(tmp_path):
    """`SOL.F` holding 2.0 beside a spot 0.5 (`earn={"SOL": 2.0}`): the book answers, the draft refuses `held` at
    WARNING with `2 SOL is held outside the spot wallet` three ticks running, and the third writes `book-unread` with no
    plan entry."""
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=RUNG2 / "cycle-12.json",
        holdings={"SOL/EUR": 0.5},
        eur_total=1500.0,
        eur_free=1500.0,
        earn={"SOL": 2.0},
        now=_RUNG2_12Z + timedelta(minutes=2),
    )
    ex.on_boundary(_RUNG2_12Z)
    with _executor_errors(level=logging.WARNING) as records:
        _ticks(ex, clock, 3)
    assert accum_record_path(tmp_path / "journal", _RUNG2_12Z).exists()
    record = _accum(tmp_path)
    assert record["status"] == "book-unread" and record["legs"] == [] and record["eur_free"] == 1500.0
    assert _record(tmp_path, _RUNG2_12Z)["plans"] == []
    assert sum("2 SOL is held outside the spot wallet" in r.getMessage() for r in records) == 3


def test_the_whole_draft_waits_on_a_tick_with_nothing_in_flight_and_created_at_is_that_ticks_now(tmp_path):
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=RUNG2 / "cycle-12.json",
        holdings={},
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
    )
    client.cache._open_orders.append(_left_pending_cancel(stamped_at=clock.now))  # the library may still be asking
    ex.on_boundary(_RUNG2_12Z)
    _ticks(ex, clock, 2)
    assert _record(tmp_path, _RUNG2_12Z)["plans"] == [] and ex._venue_holdings.calls == 1  # the startup pass's alone

    client.cache._open_orders.clear()
    clock.now = _RUNG2_12Z + timedelta(minutes=7)
    ex.on_timer(clock.now)
    plans = _record(tmp_path, _RUNG2_12Z)["plans"]
    assert len(plans) == 1 and plans[0]["disposition"] == "accepted"
    assert plans[0]["plan"]["created_at"] == plans[0]["received_at"] == clock.now.isoformat()


def test_a_draft_still_waiting_past_the_window_writes_window_closed(tmp_path):
    """What holds the draft for 3h31 is an order in flight whose stamp cannot be read, which `_waited_on` waits on
    however long it stands."""
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=RUNG2 / "cycle-12.json",
        holdings={},
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
    )
    client.cache._open_orders.append(_left_pending_cancel())
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    clock.now = _RUNG2_12Z + timedelta(hours=3, minutes=31)
    ex.on_timer(clock.now)
    assert accum_record_path(tmp_path / "journal", _RUNG2_12Z).exists()
    record = _accum(tmp_path)
    assert record["status"] == "window-closed" and record["legs"] == [] and metrics.not_drafted == [True]
    assert _record(tmp_path, _RUNG2_12Z)["evaluated_at"] == clock.now.isoformat() and ex._pending_draft is None


@pytest.mark.parametrize(
    ("ends", "starts"), [(timedelta(hours=3, minutes=29), True), (timedelta(hours=3, minutes=31), False)], ids=["3h29", "3h31"]
)
def test_an_intent_does_not_start_past_the_windows_close_and_is_journaled_carried(tmp_path, ends, starts):
    """An intent whose predecessor ends at B+3h31 is carried with `the submission window closed`; at B+3h29 it
    starts."""
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=_only("BTC/EUR", "ETH/EUR")),
        holdings={},
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + ends - timedelta(minutes=5),
    )
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    ex.on_quote(_quote(bid=98250.0, ask=98250.1))
    order = client.submitted[-1][0]
    ex.on_order_event(_accepted(str(order.client_order_id)))
    _advance_with_quotes(ex, client, clock, minutes=5, bid=98250.0, ask=98250.1)
    assert clock.now == _RUNG2_12Z + ends and not client.canceled
    _deliver_fill(ex, client, str(order.client_order_id), float(order.quantity), px=98250.0)
    ex.on_timer(clock.now)

    second = _intent_entry(tmp_path, 1, when=_RUNG2_12Z)
    if starts:
        assert second["outcome"] == "pending" and client.subscribed == ["BTC/EUR.KRAKEN", "ETH/EUR.KRAKEN"]
    else:
        assert second["outcome"] == "carried" and second["reasons"] == ["the submission window closed"]
        assert client.subscribed == ["BTC/EUR.KRAKEN"]


def test_an_intent_carried_past_the_windows_close_writes_its_own_line_and_no_end_of_intent_line(tmp_path):
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=_only("BTC/EUR", "ETH/EUR")),
        holdings={},
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(hours=3, minutes=26),
    )
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    ex.on_quote(_quote(bid=98250.0, ask=98250.1))
    order = client.submitted[-1][0]
    ex.on_order_event(_accepted(str(order.client_order_id)))
    _advance_with_quotes(ex, client, clock, minutes=5, bid=98250.0, ask=98250.1)
    _deliver_fill(ex, client, str(order.client_order_id), float(order.quantity), px=98250.0)

    with _executor_errors(logging.INFO) as records:
        ex.on_timer(clock.now)

    assert _intent_outcome(tmp_path, 1, when=_RUNG2_12Z) == "carried"
    assert [(r.levelname, r.getMessage()) for r in records] == [
        (
            "INFO",
            "intent 1 of plan r3-20261005-12 carries to the next boundary -- the submission window closed at 2026-10-05T15:30:00+00:00",
        ),
        ("INFO", "probe plan r3-20261005-12 has no intents left to run"),
    ]


def test_a_leg_with_an_open_ledger_row_is_carried_until_the_venue_has_answered_it(tmp_path):
    """A BTC/EUR row `ambiguous` inside the window: the draft carries BTC/EUR with the open-row reason and drafts no
    second sell; with the row closed the next draft sells."""
    earlier = _RUNG2_12Z - timedelta(hours=4)
    _submitted_row(tmp_path, "O-ambiguous", reduce_only=True, when=earlier)
    update_submitted_row(tmp_path / "journal", earlier, "O-ambiguous", state="ambiguous")
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=_only("BTC/EUR")),
        holdings={"BTC/EUR": 0.001},
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
    )
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    assert _record(tmp_path, _RUNG2_12Z)["plans"] == []
    btc = _legs(tmp_path)["BTC/EUR"]
    assert btc["outcome"] == "carried" and btc["reason"] == "an order of this symbol may still rest at the venue"

    update_submitted_row(tmp_path / "journal", earlier, "O-ambiguous", state="canceled")
    later = _RUNG2_12Z + timedelta(hours=4)
    _journal_cycle_record(tmp_path, _rung2_record(tmp_path, final_targets=_only("BTC/EUR"), cycle_ts=later))
    clock.now = later + timedelta(minutes=2)
    ex.on_boundary(later)
    ex.on_timer(clock.now)
    intents = _plan_entry(tmp_path, when=later)["plan"]["intents"]
    assert [(i["symbol"], i["side"]) for i in intents] == [("BTC/EUR", "sell")]


def test_a_re_armed_draft_after_a_restart_inside_the_window_is_refused_by_the_dedup_wall(tmp_path):
    """The previous process journaled the boundary's plan and ended before its draft record was written: the first
    tick after the restart arms the boundary again, and the plan it drafts is refused `plan_id already ledgered`. A
    third process finds the record naming the plan and arms nothing."""
    kwargs = dict(record_path=RUNG2 / "cycle-12.json", holdings={}, eur_total=1500.0, eur_free=1500.0)
    ex, client, clock = _boundary_executor(tmp_path, now=_RUNG2_12Z + timedelta(minutes=2), **kwargs)
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    assert _plan_entry(tmp_path, when=_RUNG2_12Z)["disposition"] == "accepted"
    accum_record_path(tmp_path / "journal", _RUNG2_12Z).unlink()

    restarted, _, restart_clock = _boundary_executor(tmp_path, now=_RUNG2_12Z + timedelta(minutes=10), **kwargs)
    restarted.on_timer(restart_clock.now)
    assert accum_record_path(tmp_path / "journal", _RUNG2_12Z).exists()
    record = _accum(tmp_path)
    entry = _plan_entry(tmp_path, when=_RUNG2_12Z, index=1)
    assert record["status"] == "refused" and record["plan_id"] == "r3-20261005-12"
    assert entry["plan_id"] == "r3-20261005-12" and entry["reasons"] == ["plan_id already ledgered"]
    carried = {leg["symbol"] for leg in record["legs"] if leg["reason"] == "plan_id already ledgered"}
    assert carried and carried == {i["symbol"] for i in entry["plan"]["intents"]}

    third, _, third_clock = _boundary_executor(tmp_path, now=_RUNG2_12Z + timedelta(minutes=20), **kwargs)
    third.on_timer(third_clock.now)
    assert _accum(tmp_path) == record and len(_record(tmp_path, _RUNG2_12Z)["plans"]) == 2


def test_a_drill_plan_dropped_during_a_cycle_plan_waits_in_its_file(tmp_path):
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=_only("BTC/EUR", "ETH/EUR")),
        holdings={},
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
    )
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    drill = _drop_plan(tmp_path, _plan_dict(plan_id="drill-1", created_at=clock.now))
    _ticks(ex, clock, 2)
    assert drill.exists() and [e["plan_id"] for e in _record(tmp_path, _RUNG2_12Z)["plans"]] == ["r3-20261005-12"]

    _ticks(ex, clock, 20)  # each intent of the cycle plan ends with no quote inside its wait
    assert not drill.exists()
    assert [e["plan_id"] for e in _record(tmp_path, _RUNG2_12Z)["plans"]] == ["r3-20261005-12", "drill-1"]


def test_a_eur_160_leg_at_nav_1000_is_drafted_into_the_boundarys_one_plan(tmp_path):
    """A synthetic record with BTC/EUR at weight 0.16: the loop drafts the leg where the helper's `assemble_plans`
    raises at the 95 EUR cap."""
    targets = {**_only(*_TEN_EUR_LEGS), "BTC/EUR": 0.16}
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=targets),
        holdings={},
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
    )
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    plans = _record(tmp_path, _RUNG2_12Z)["plans"]
    assert len(plans) == 1 and plans[0]["disposition"] == "accepted"
    assert {i["symbol"]: i["notional_eur"] for i in plans[0]["plan"]["intents"]}["BTC/EUR"] == 160.0
    leg = decide_leg(
        "BTC/EUR",
        weight=0.16,
        price=98250.0,
        constraints=Constraints(ordermin=5e-05, lot_step=1e-08),
        kraken_held=0.0,
        engine_held=None,
        venue_b=0.0,
        eur_per_weight=1000.0,
    )
    with pytest.raises(DraftPlanError, match="over the 95 EUR plan cap on its own"):
        assemble_plans([leg])


def test_a_long_book_over_the_cap_from_a_flat_book_drafts_one_plan_at_the_cap_and_carries_the_rest(tmp_path):
    """A synthetic record with the ten EUR legs at 0.12 (long gross 1.2) from a flat book with `eur_free` 1,500 and
    `plan_cap=500.0`, a cap under the sleeve's free cash: the cash trim takes the buys to EUR 990, the sleeve's free
    cash less the reserve, then the table trims them from the smallest until the plan fits
    `exec_max_plan_notional_eur` 500.0, the plan is `accepted` with Σ `notional_eur` ≤ 500 and the legs the cap
    carries name it."""
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=_the_ten_at(0.12)),
        holdings={},
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
        plan_cap=500.0,
    )
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    plans = _record(tmp_path, _RUNG2_12Z)["plans"]
    assert len(plans) == 1 and plans[0]["disposition"] == "accepted"
    intents = {i["symbol"]: i["notional_eur"] for i in plans[0]["plan"]["intents"]}
    assert intents == dict.fromkeys(("LINK/EUR", "LTC/EUR", "SOL/EUR", "XRP/EUR"), 120.0)  # 480, the cap's fit
    capped = {s for s, leg in _legs(tmp_path).items() if leg["reason"] == "over the plan cap 500 EUR; carries to the next boundary"}
    assert capped == {"AVAX/EUR", "BTC/EUR", "DOGE/EUR", "DOT/EUR", "ETH/EUR"}


def test_the_buys_are_bounded_by_the_sleeves_free_cash_and_never_by_the_accounts(tmp_path):
    """A synthetic record with the ten EUR legs at 0.12, the book holding each leg at EUR 60 at the record's close
    (EUR 600 of coin) on an account whose `eur_free` is 1,500: the sleeve's free cash is 400, so the buys, about EUR 60
    a leg, trim to Σ `notional_eur` ≤ 390 with the cash trim's reason on the legs it carries; a second build with
    `eur_free` 200 trims them to ≤ 190, the account's cash the bound."""
    closes = from_json((RUNG2 / "cycle-12.json").read_text()).closes
    holdings = {f"{base}/EUR": 60.0 / close for base, close in closes.items()}
    for eur_free, bound in ((1500.0, 390.0), (200.0, 190.0)):
        case = tmp_path / f"free-{eur_free:.0f}"
        case.mkdir()
        ex, client, clock = _boundary_executor(
            case,
            record_path=_rung2_record(case, final_targets=_the_ten_at(0.12)),
            holdings=holdings,
            eur_total=eur_free,
            eur_free=eur_free,
            now=_RUNG2_12Z + timedelta(minutes=2),
        )
        ex.on_boundary(_RUNG2_12Z)
        ex.on_timer(clock.now)
        plans = _record(case, _RUNG2_12Z)["plans"]
        assert len(plans) == 1 and plans[0]["disposition"] == "accepted"
        total = sum(i["notional_eur"] for i in plans[0]["plan"]["intents"])
        assert 0.0 < total <= bound + 1e-9, (eur_free, total)
        assert any(leg["reason"] == "buys beyond free EUR - 10 trim from the smallest" for leg in _legs(case).values())


def test_a_closed_week_holding_an_undrafted_boundary_is_refused_naming_it(tmp_path):
    """42 `full` exec records with a `book-unread` record at one boundary: `_score_closed_week` refuses the week at that
    boundary; with the record `ok` it scores."""
    journal = _journal_week(tmp_path, fills=_HEALTHY_FILLS, lead=6)
    undrafted = _IN_WEEK
    drafted = read_accum_record(accum_record_path(journal, undrafted))
    write_accum_record(journal, undrafted, _accum_doc(undrafted, "book-unread"))
    with _executor_errors(level=logging.WARNING) as records:
        tripped, states = _tracking_states(tmp_path)
    assert not tripped and states == [executor_module._TRACKING_UNSCORED]
    assert any(f"below the full level or undrafted (first at {undrafted.isoformat()})" in r.getMessage() for r in records)

    write_accum_record(journal, undrafted, drafted)
    tripped, states = _tracking_states(tmp_path)
    assert not tripped and states == [executor_module._TRACKING_WITHIN_BAND]


def test_an_intent_of_the_cycle_plan_re_sets_its_legs_gap_by_what_it_filled_and_a_refused_one_reads_its_whole_delta(
    tmp_path,
):
    """The draft reads each leg's whole delta; BTC's intent fills and its leg reads the delta less the fill at the
    close, about 0, and ETH's, refused at its start under a gate disarmed meanwhile, reads its whole delta."""
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=_rung2_record(tmp_path, final_targets=_only("BTC/EUR", "ETH/EUR")),
        holdings={},
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
    )
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    legs = _legs(tmp_path)
    assert dict(metrics.gaps) == {symbol: leg["delta_eur"] for symbol, leg in legs.items()}

    ex.on_quote(_quote(bid=98250.0, ask=98250.1))
    order = client.submitted[-1][0]
    ex.on_order_event(_accepted(str(order.client_order_id)))
    _deliver_fill(ex, client, str(order.client_order_id), float(order.quantity), px=98240.0)  # off the record's close
    (exec_dir(tmp_path) / ARM_FILE).unlink()
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)

    assert _intent_outcome(tmp_path, 0, when=_RUNG2_12Z) == "filled" and _intent_outcome(tmp_path, 1, when=_RUNG2_12Z) == "refused"
    gaps = dict(metrics.gaps)
    assert gaps["BTC/EUR"] == pytest.approx(legs["BTC/EUR"]["delta_eur"] - float(order.quantity) * 98250.0)
    assert abs(gaps["BTC/EUR"]) < 0.01 and gaps["ETH/EUR"] == legs["ETH/EUR"]["delta_eur"]


def test_a_draft_still_pending_when_the_next_boundary_arms_is_written_window_closed(tmp_path):
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=RUNG2 / "cycle-12.json",
        holdings={},
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
    )
    ex.on_boundary(_RUNG2_12Z)  # armed, and no tick drafts it
    later = _RUNG2_12Z + timedelta(hours=4)
    _journal_cycle_record(tmp_path, _rung2_record(tmp_path, cycle_ts=later))
    clock.now = later + timedelta(minutes=2)
    with _executor_errors(logging.WARNING) as records:
        ex.on_boundary(later)
    path = accum_record_path(tmp_path / "journal", _RUNG2_12Z)
    assert path.exists() and read_accum_record(path)["status"] == "window-closed" and ex._pending_draft.boundary == later
    assert (
        f"the boundary {_RUNG2_12Z.isoformat()} drafted nothing before the boundary {later.isoformat()} was armed -- "
        "its plan is not drafted"
    ) in [r.getMessage() for r in records]


def test_a_cycle_record_that_will_not_validate_writes_no_cycle_and_arms_nothing(tmp_path):
    ex = _executor(tmp_path)
    boundary = _boundary(NOW)
    day = tmp_path / "journal" / f"{boundary:%Y-%m-%d}"
    day.mkdir(parents=True, exist_ok=True)
    (day / f"cycle-{boundary:%H}.json").write_text("{}")
    ex.on_boundary(boundary)
    path = accum_record_path(tmp_path / "journal", boundary)
    assert path.exists() and read_accum_record(path)["status"] == "no-cycle" and ex._pending_draft is None


def test_the_cross_check_logs_the_venue_holds_warning_and_drafts_from_the_venues_figure(tmp_path):
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=RUNG2 / "cycle-12.json",
        holdings={"BTC/EUR": 0.0002},
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
    )
    ex.on_boundary(_RUNG2_12Z)
    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(clock.now)
    assert (
        "the venue holds 0.0002 BTC/EUR where the Cache reads 0 -- the position gauge takes the venue's figure at the boundary read"
    ) in [r.getMessage() for r in records]
    btc = _legs(tmp_path)["BTC/EUR"]
    assert btc["held_qty"] == 0.0002 and btc["cache_net"] == 0.0
    assert btc["delta_eur"] == pytest.approx(38.6427 - 0.0002 * 98250.0) and btc["notional_eur"] == 18.99


def test_the_gap_gauge_reads_each_legs_delta_at_the_draft_placed_or_carried(tmp_path):
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=RUNG2 / "cycle-12.json",
        holdings={"BTC/EUR": 0.0002},
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
        statuses={"SOL/EUR": "PAUSE"},
    )
    ex.on_boundary(_RUNG2_12Z)
    ex.on_timer(clock.now)
    legs = _legs(tmp_path)
    assert legs["SOL/EUR"]["outcome"] == "carried" and legs["BTC/EUR"]["outcome"] == "placed"
    assert sorted(metrics.gaps) == sorted((symbol, leg["delta_eur"]) for symbol, leg in legs.items())


def test_a_leg_whose_instrument_is_not_online_at_the_boundary_is_carried_with_the_status_in_its_reason(tmp_path):
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=RUNG2 / "cycle-12.json",
        holdings={},
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
        statuses={"SOL/EUR": "HALT"},
    )
    ex.on_boundary(_RUNG2_12Z)
    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(clock.now)
    plan = _plan_entry(tmp_path, when=_RUNG2_12Z)
    assert plan["disposition"] == "accepted"
    assert {i["symbol"] for i in plan["plan"]["intents"]} == set(_TEN_EUR_LEGS) - {"SOL/EUR"}
    sol = _legs(tmp_path)["SOL/EUR"]
    assert sol["outcome"] == "carried" and sol["side"] is None and "HALT, not TRADING" in sol["reason"]
    assert sol["delta_eur"] == pytest.approx(24.71, abs=0.01)
    assert "the venue lists SOL/EUR HALT, not TRADING -- the leg carries to the next boundary" in [r.getMessage() for r in records]


def test_a_status_read_that_raises_spends_the_book_reads_try_and_three_write_book_unread(tmp_path):
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=RUNG2 / "cycle-12.json",
        holdings={},
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
    )

    def _unanswered():
        raise RuntimeError("EService:Unavailable")

    ex._instrument_statuses = _unanswered
    ex.on_boundary(_RUNG2_12Z)
    _ticks(ex, clock, 3)
    assert accum_record_path(tmp_path / "journal", _RUNG2_12Z).exists()
    assert _accum(tmp_path)["status"] == "book-unread" and _record(tmp_path, _RUNG2_12Z)["plans"] == []


def test_a_boundary_armed_before_the_startup_pass_has_run_drafts_nothing_until_it_has(tmp_path):
    ex, client, clock = _boundary_executor(
        tmp_path,
        record_path=RUNG2 / "cycle-12.json",
        holdings={},
        eur_total=1500.0,
        eur_free=1500.0,
        now=_RUNG2_12Z + timedelta(minutes=2),
    )

    unread = [True]
    orders_open = client.cache.orders_open

    def _orders_open(**kwargs):
        if unread[0]:
            raise RuntimeError("cache read failed")
        return orders_open(**kwargs)

    client.cache.orders_open = _orders_open
    ex.on_boundary(_RUNG2_12Z)
    with _executor_errors(level=logging.CRITICAL):
        ex.on_timer(clock.now)
    assert not ex._adopted and _record(tmp_path, _RUNG2_12Z)["plans"] == []

    unread[0] = False
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)
    assert ex._adopted and _plan_entry(tmp_path, when=_RUNG2_12Z)["disposition"] == "accepted"


def test_read_instrument_statuses_reads_the_action_per_symbol_from_the_loopback(_loopback_credentials):
    pairs = json.loads(kraken_loopback.ASSET_PAIRS_FIXTURE.read_text())
    pairs["SOLEUR"]["status"] = "cancel_only"
    with kraken_loopback.serve(pairs) as venue:
        statuses = executor_module.read_instrument_statuses(base_url=venue.base_url)
        assert statuses["SOL/EUR"] == "HALT" and statuses["BTC/EUR"] == "TRADING" and statuses["ADA/EUR"] == "absent"
        assert venue.private_calls == []
        venue.errors["AssetPairs"] = "EService:Unavailable"
        with pytest.raises(RuntimeError, match="EService:Unavailable"):
            executor_module.read_instrument_statuses(base_url=venue.base_url)


def test_read_instrument_statuses_refuses_an_answer_of_none(monkeypatch):
    async def _none():
        return None

    monkeypatch.setattr(executor_module, "_bare_client", lambda base_url: SimpleNamespace(request_instrument_statuses=_none))
    with pytest.raises(EngineError, match="the venue answered nothing for the instrument statuses"):
        executor_module.read_instrument_statuses(base_url="http://127.0.0.1:9")
