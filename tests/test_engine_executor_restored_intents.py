"""A restored row's intent: read again by the re-read pass, written by its cancel ack, its mint or the startup's answer,
and read at the venue when its copy cannot be read.

Its tests reach `cli/config.py`, `cli/engine/executor.py`, `cli/engine/instruments.py`, `cli/engine/journal.py` and
`cli/engine/venue.py` through `tests/engine_executor_builders.py` and the doubles of `tests/test_engine_executor.py`;
each is named here so `infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import logging
from datetime import timedelta

import pytest
from nautilus_trader.model import ClientOrderId, OrderCanceled, OrderStatus, StrategyId, VenueOrderId
from test_engine_executor import _STUB_STRATEGY_ID, NOW, StubCache, StubClient, _resting_limit_order, _VenueOrders

from cli.engine.execgate import GateLevel
from cli.engine.execledger import update_submitted_row
from tests.engine_executor_builders import (
    _TXID,
    _adopted_executor,
    _boundary,
    _cache_config,
    _canceled,
    _deliver_external_event,
    _event,
    _executor,
    _executor_errors,
    _fill,
    _gate,
    _intent_entry,
    _kill_file,
    _pending_plan_entry,
    _record,
    _report,
    _restored_order,
    _submitted_row,
)


def test_a_restored_row_an_earlier_process_marked_is_read_again_by_the_re_read_pass_once_this_process_answers_it(tmp_path):
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-restored", reduce_only=True, when=earlier, venue_order_id=_TXID)
    mark = {"type": "ambiguous", "at": earlier.isoformat(), "what": f"the venue's order read has no order {_TXID}"}
    update_submitted_row(
        tmp_path / "journal", _boundary(earlier), "O-restored", state="ambiguous", event=mark, add_filled_qty=0.0004
    )
    venue = _VenueOrders(_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0006"))
    ex = _executor(
        tmp_path,
        client=StubClient(StubCache(open_orders=[_restored_order("O-restored", filled=0.0009)])),
        gate=_gate(tmp_path, GateLevel.REDUCE_ONLY),
        venue_orders=venue,
        config=_cache_config(tmp_path),
    )
    ex.on_timer(NOW)
    ex.on_order_event(_fill("O-restored", 0.0002, venue_order_id=VenueOrderId(_TXID), trade_id="T-credit-0"))
    venue.reports = [_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0008")]

    ex.on_timer(NOW + timedelta(seconds=5))

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], row["filled_qty"], len(venue.calls)) == ("ambiguous", pytest.approx(0.0008), 2)


@pytest.mark.parametrize(
    "reports, filled, outcome",
    [([], 0.0, "pending"), ([_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0002")], 0.0002, "revoked")],
    ids=["the-startup-marked-it", "the-startup-read-answered-it"],
)
def test_the_cancel_ack_of_a_restored_row_writes_its_intent_unless_the_startup_marked_it(tmp_path, reports, filled, outcome):
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-restored", reduce_only=True, when=earlier, venue_order_id=_TXID)
    credit_0 = {"event": "fill", "at": earlier.isoformat(), "qty": 0.0002, "px": 30000.0, "venue_order_id": _TXID, "credited": 0.0}
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-restored", event=credit_0)
    copy = _restored_order("O-restored", filled=0.0008)
    ex = _executor(
        tmp_path,
        client=StubClient(StubCache(open_orders=[copy])),
        gate=_gate(tmp_path, GateLevel.REDUCE_ONLY),
        venue_orders=_VenueOrders(*reports),
        config=_cache_config(tmp_path),
    )
    with _executor_errors(level=logging.WARNING):
        ex.on_timer(NOW)
    assert _intent_entry(tmp_path, 0, earlier)["outcome"] == "pending"

    canceled = _event(OrderCanceled, client_order_id="O-restored")
    copy.apply(canceled)
    ex.on_order_event(canceled)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], row["filled_qty"], _intent_entry(tmp_path, 0, earlier)["outcome"]) == (
        "canceled",
        pytest.approx(filled),
        outcome,
    )


@pytest.mark.parametrize(
    "reread, filled, outcome",
    [(False, 0.0, "pending"), (True, 0.0006, "revoked")],
    ids=["no-read-answered-it", "a-re-read-answered-it"],
)
def test_the_cancel_ack_of_a_restored_row_a_failed_startup_read_left_unread_writes_its_intent_once_a_read_answers(
    tmp_path, reread, filled, outcome
):
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-restored", reduce_only=True, when=earlier, venue_order_id=_TXID)
    credit_0 = {"event": "fill", "at": earlier.isoformat(), "qty": 0.0002, "px": 30000.0, "venue_order_id": _TXID, "credited": 0.0}
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-restored", event=credit_0)
    copy = _restored_order("O-restored", filled=0.0008)
    venue = _VenueOrders(raises=RuntimeError("timed out"))
    ex = _executor(
        tmp_path,
        client=StubClient(StubCache(open_orders=[copy])),
        gate=_gate(tmp_path, GateLevel.REDUCE_ONLY),
        venue_orders=venue,
        config=_cache_config(tmp_path),
    )
    with _executor_errors(level=logging.WARNING):
        ex.on_timer(NOW)
        if reread:
            ex.on_order_event(_fill("O-restored", 0.0002, venue_order_id=VenueOrderId(_TXID), trade_id="T-credit-0"))
            venue._raises = None
            venue.reports = [_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0006")]
            ex.on_timer(NOW + timedelta(seconds=5))

    canceled = _event(OrderCanceled, client_order_id="O-restored")
    copy.apply(canceled)
    ex.on_order_event(canceled)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], row["filled_qty"], _intent_entry(tmp_path, 0, earlier)["outcome"]) == (
        "canceled",
        pytest.approx(filled),
        outcome,
    )
    assert len(venue.calls) == (2 if reread else 1)


def test_the_cancel_ack_of_an_adopted_reducer_outside_the_restored_set_writes_no_intent(tmp_path):
    ex, client, earlier = _adopted_executor(tmp_path)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)

    _deliver_external_event(ex, client, _canceled("O-attached"))

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], _intent_entry(tmp_path, 0, earlier)["outcome"]) == ("canceled", "pending")


@pytest.mark.parametrize("external", [False, True], ids=["own-copy", "external-copy"])
def test_a_mint_on_a_restored_row_the_startup_answered_keeps_its_intent_pending_at_a_later_venue_ack(tmp_path, external):
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-reducer", reduce_only=True, when=earlier, venue_order_id=_TXID)
    cid, strategy_id = (_TXID, StrategyId("EXTERNAL")) if external else ("O-reducer", _STUB_STRATEGY_ID)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(cid, venue_order_id=_TXID, strategy_id=strategy_id)]))
    ex = _executor(
        tmp_path,
        client=client,
        gate=_gate(tmp_path, GateLevel.REDUCE_ONLY),
        venue_orders=_VenueOrders(_report(_TXID, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0002")),
        config=_cache_config(tmp_path),
    )
    ex.on_timer(NOW)
    assert _record(tmp_path, earlier)["submitted"][0]["filled_qty"] == pytest.approx(0.0002)

    with _executor_errors(level=logging.WARNING):
        for reconciliation in (True, False):
            event = _event(OrderCanceled, client_order_id=cid, strategy_id=strategy_id, reconciliation=reconciliation)
            if external:
                _deliver_external_event(ex, client, event)
            else:
                if reconciliation:
                    client.cache.order(ClientOrderId(cid)).apply(event)
                ex.on_order_event(event)

    row = _record(tmp_path, earlier)["submitted"][0]
    assert (row["state"], row["filled_qty"], _intent_entry(tmp_path, 0, earlier)["outcome"]) == (
        "canceled",
        pytest.approx(0.0002),
        "pending",
    )


def test_a_finished_restored_row_the_venue_answers_at_its_own_figure_has_its_intent_settled_at_startup(tmp_path):
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-restored", reduce_only=False, when=earlier, venue_order_id=_TXID)
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-restored", state="filled", add_filled_qty=0.001)
    venue = _VenueOrders(_report(_TXID, OrderStatus.FILLED, filled_qty="0.001"))
    ex = _executor(
        tmp_path,
        client=StubClient(StubCache(closed_orders=[_restored_order("O-restored", filled=0.001)])),
        gate=_gate(tmp_path, GateLevel.REDUCE_ONLY),
        venue_orders=venue,
        config=_cache_config(tmp_path),
    )

    ex.on_timer(NOW)

    entry = _intent_entry(tmp_path, 0, earlier)
    assert (entry["outcome"], entry["filled_qty"], len(venue.calls)) == ("filled", 0.001, 1)


def test_a_restored_row_is_read_at_the_venue_when_a_read_of_its_copy_raises(tmp_path, kill_trip_expected):
    class _NoOrderRead(StubCache):
        def order(self, client_order_id):
            raise RuntimeError("cache read failed")

    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-restored", reduce_only=False, when=earlier, venue_order_id=_TXID)
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-restored", state="filled", add_filled_qty=0.001)
    venue = _VenueOrders(_report(_TXID, OrderStatus.CANCELED, filled_qty="0.0005"))
    ex = _executor(
        tmp_path,
        client=StubClient(_NoOrderRead(closed_orders=[_restored_order(filled=0.001)])),
        gate=_gate(tmp_path, GateLevel.REDUCE_ONLY),
        venue_orders=venue,
        config=_cache_config(tmp_path),
    )

    with _executor_errors(level=logging.CRITICAL):
        ex.on_timer(NOW)

    assert venue.calls == [_boundary(earlier) - timedelta(hours=1)]
    assert _kill_file(tmp_path).exists() and _intent_entry(tmp_path, 0, earlier)["outcome"] == "pending"
