from __future__ import annotations

import numpy as np
import pytest

import cli.alpha.coin_ranking as cr
from cli.alpha import perp_book as pb
from cli.alpha import perp_list as pl
from tests.perp_fixtures import flat_panel

_HOUR0 = 473_352  # 2024-01-01T00:00Z


def _eq(got: np.ndarray, want: object, tolerance: float = 1e-12) -> None:
    assert np.shape(got) == np.shape(want)
    np.testing.assert_allclose(got, want, rtol=0.0, atol=tolerance)


def _by_hand(**changes: object) -> dict:
    """`run`'s arguments for 49 hours of three contracts: A rises a tenth at rows 24 and 48, B falls a tenth and rises one, C
    is flat. The book is long A and short B from row 0, and at row 24 sells A, renews B and may not buy C."""
    price = np.empty((49, 3))
    price[:24], price[24:48], price[48] = [100.0, 50.0, 10.0], [110.0, 45.0, 10.0], [121.0, 49.5, 10.0]
    args = {
        "target": np.array([[0.5, -0.5, 0.0], [0.0, -0.5, 0.5]]),
        "at": np.array([0, 24]),
        "hour0": _HOUR0,
        "price": price,
        "cost": np.tile([4.0, 6.0, 8.0], (49, 1)),
        "funding": np.tile([1e-4, -5e-5, 0.0], (49, 1)),
        "allowed": np.array([[True, True, True], [True, True, False]]),
        "cap": np.full((2, 3), np.inf),
        "gone": np.full(3, pl.NEVER),
    }
    return args | changes


def _flat(**changes: object) -> dict:
    """`_by_hand` with no price moving and no funding, the same weights asked at both decisions, and B capped at 0.3 at the
    second."""
    args = _by_hand(
        target=np.array([[0.5, -0.5, 0.0], [0.5, -0.5, 0.0]]),
        price=np.tile([100.0, 50.0, 10.0], (49, 1)),
        funding=np.zeros((49, 3)),
        cap=np.array([[1.0, 1.0, 1.0], [1.0, 0.3, 1.0]]),
    )
    return args | changes


def test_three_contracts_by_hand():
    result = pb.run(**_by_hand())
    for part in result:
        assert part.shape == (49, 3)
    _eq(result.price[24], [0.05, 0.05, 0.0])
    _eq(result.price[48], [0.0, -0.05, 0.0])
    _eq(result.traded[0], [0.5, 0.5, 0.0])
    _eq(result.traded[24], [0.55, 0.05, 0.0])
    _eq(result.traded[48], [0.0, 0.55, 0.0])
    _eq(result.funding[0], [5e-5, 2.5e-5, 0.0])
    _eq(result.funding[30], [0.0, 2.5e-5, 0.0])
    _eq(result.price.sum(), 0.05)
    _eq(result.traded.sum(0), [1.05, 1.10, 0.0])
    _eq(result.crossing.sum(), 0.00108)
    _eq(result.funding.sum(), 0.0024)
    _eq(pb.net(result, fee=5e-4).sum(), 0.045445)
    _eq(pb.net(result, fee=5e-4, stress=1.5).sum(), 0.0443675)
    _eq(pb.daily(result.price, _HOUR0), [[0.0, 0.0, 0.0], [0.05, 0.05, 0.0], [0.0, -0.05, 0.0]])


def test_an_unrecorded_trade_hour_and_a_gone_contract_are_charged_forty_bp():
    unrecorded = _by_hand()
    unrecorded["cost"][24, 0] = np.nan
    result = pb.run(**unrecorded)
    _eq(result.traded[24], [0.55, 0.05, 0.0])
    _eq(result.crossing[24], [0.0022, 0.00003, 0.0])

    result = pb.run(**_by_hand(gone=np.array([pl.NEVER, 30, pl.NEVER])))
    _eq(result.traded[30], [0.0, 0.5, 0.0])
    _eq(result.crossing[30], [0.0, 0.002, 0.0])
    _eq(result.funding[29], [0.0, 2.5e-5, 0.0])
    assert not result.funding[30:, 1].any()
    assert not result.traded[31:, 1].any()
    assert not result.price[30:, 1].any()


def test_a_missing_rate_is_charged_at_the_last_one():
    gap = _by_hand()
    gap["funding"][10, 0] = np.nan
    gap["funding"][11:, 0] = 2e-4
    result = pb.run(**gap)
    _eq(result.funding[10], [5e-5, 2.5e-5, 0.0])
    _eq(result.funding.sum(), 0.00305)

    unknown = _by_hand()
    unknown["funding"][0, 0] = np.nan
    result = pb.run(**unknown)
    _eq(result.funding[0], [0.0, 2.5e-5, 0.0])
    _eq(result.funding.sum(), 0.00235)


def test_a_decision_off_a_boundary_is_refused():
    with pytest.raises(pl.Refusal, match="boundary"):
        pb.run(**_by_hand(at=np.array([0, 25])))
    with pytest.raises(pl.Refusal, match="boundary"):
        pb.run(**_by_hand(hour0=_HOUR0 + 1))
    pb.run(**_by_hand(hour0=_HOUR0 + 1, at=np.array([3, 27])))


def test_what_the_book_cannot_run_is_refused():
    for at in ([24, 0], [24, 24]):
        with pytest.raises(pl.Refusal, match="rise strictly"):
            pb.run(**_by_hand(at=np.array(at)))
    for at in ([-4, 24], [0, 48]):
        with pytest.raises(pl.Refusal, match="lies in"):
            pb.run(**_by_hand(at=np.array(at)))
    pb.run(**_by_hand(at=np.array([0, 44])))

    for value in (np.nan, np.inf):
        target = _by_hand()["target"]
        target[1, 2] = value
        with pytest.raises(pl.Refusal, match="finite"):
            pb.run(**_by_hand(target=target))

    for name, value in (
        ("cap", np.full((2, 2), np.inf)),
        ("allowed", np.ones((3, 3), dtype=bool)),
        ("target", np.zeros((1, 3))),
        ("cost", np.full((48, 3), 4.0)),
        ("funding", np.zeros((49, 2))),
        ("gone", np.full(2, pl.NEVER)),
        ("price", np.full(49, 100.0)),
        ("at", np.array([[0, 24]])),
    ):
        with pytest.raises(pl.Refusal, match="shapes disagree"):
            pb.run(**_by_hand(**{name: value}))


def test_an_allowed_trade_at_a_missing_price_is_refused():
    blind = _by_hand()
    blind["price"][24, 0] = np.nan
    with pytest.raises(pl.Refusal, match="no price"):
        pb.run(**blind)
    refused = _by_hand()
    refused["price"][24, 2] = np.nan  # C may not trade at row 24
    _eq(pb.run(**refused).traded.sum(0), [1.05, 1.10, 0.0])


def test_a_refused_contract_is_sized_at_no_less_than_its_holding():
    refused = np.array([[True, True, True], [True, False, True]])
    result = pb.run(**_flat(allowed=refused))
    _eq(result.traded[24], [0.0, 0.0, 0.0])
    _eq(result.traded[48], [0.5, 0.5, 0.0])

    result = pb.run(**_flat(allowed=np.ones((2, 3), dtype=bool)))
    _eq(result.traded[24], [0.2, 0.2, 0.0])
    _eq(result.traded[48], [0.3, 0.3, 0.0])

    across = np.array([[0.5, -0.5, 0.0], [-0.5, 0.5, 0.0]])
    result = pb.run(**_flat(allowed=refused, target=across))
    _eq(result.traded[24], [0.8, 0.0, 0.0])
    _eq(result.traded[48], [0.3, 0.5, 0.0])


def test_sized_scales_to_the_gross_cuts_to_the_caps_and_levels_the_sides():
    third = 0.31666666666666665
    _eq(pb.sized(np.array([0.6, 0.6, -0.4, -0.8]), np.array([0.5, 1.0, 1.0, 0.3])), [third, third, -0.3333333333333333, -0.3])
    assert pb.sized(np.array([0.5, -0.3]), np.array([1.0, 1.0])).tolist() == [0.5, -0.3]
    _eq(pb.sized(np.array([1.5, -0.9]), np.array([np.inf, np.inf])), [1.25, -0.75])
    _eq(pb.sized(np.array([0.5, -0.3, 0.2]), np.array([1.0, 0.0, 1.0])), [0.0, 0.0, 0.0])


def test_a_contract_may_trade_at_forty_bp_in_the_hour_before():
    at = np.array([748])
    assert pb.may_trade(flat_panel(), at).tolist() == [[True, True, True]]
    for cost, may in ((40.0, True), (40.01, False), (np.nan, False)):
        panel = flat_panel()
        panel.cost[747, 0] = cost
        assert panel.cost10[747, 0] == 10.0
        assert pb.may_trade(panel, at).tolist() == [[may, True, True]], cost
    panel = flat_panel()
    panel.cost[746, 0] = panel.cost[748, 0] = np.nan
    assert pb.may_trade(panel, at).tolist() == [[True, True, True]]


def test_a_closed_contract_and_a_first_day_may_not_trade():
    panel = flat_panel()
    panel.closed[0] = 744
    assert pb.may_trade(panel, np.array([740, 744, 748])).tolist() == [[True, True, True], [False, True, True], [False, True, True]]
    assert pb.may_trade(flat_panel(), np.array([0, 20, 24])).tolist() == [[False] * 3, [False] * 3, [True] * 3]


def test_no_trade_candle_in_24_hours_keeps_the_holding():
    at = np.array([744, 748])
    panel = flat_panel()
    panel.usd[700:748, 0] = 0.0
    panel.usd[723, 0] = 1.0  # the only candle, in the 24 hours before row 744 and not in those before row 748
    assert panel.usd[748, 0] > 0.0
    assert pb.may_trade(panel, at).tolist() == [[True, True, True], [False, True, True]]
    panel.usd[724, 0] = 1.0
    assert pb.may_trade(panel, at).tolist() == [[True, True, True], [True, True, True]]
    panel.usd[724, 0] = 0.0

    result = pb.run(
        np.array([[0.5, -0.5, 0.0], [0.0, 0.0, 0.0]]),
        at,
        hour0=panel.hour0,
        price=pb.fills(panel),
        cost=panel.cost10,
        funding=panel.funding,
        allowed=pb.may_trade(panel, at),
        cap=np.full((2, 3), np.inf),
        gone=panel.closed,
    )
    _eq(result.traded[744], [0.5, 0.5, 0.0])
    _eq(result.crossing[744], [0.0005, 0.0005, 0.0])
    _eq(result.traded[748], [0.0, 0.5, 0.0])
    _eq(result.funding[749], [5e-6, 0.0, 0.0])
    _eq(result.traded[-1], [0.5, 0.0, 0.0])
    _eq(result.traded.sum(0), [1.0, 1.0, 0.0])


def test_a_fill_is_the_trade_open_then_the_mark_open_then_the_last_of_either():
    panel = flat_panel(days=1)
    panel.mark_open[:] = 101.0
    panel.trade_close[:], panel.mark_close[:] = 7.0, 8.0
    panel.trade_open[3:6, 0] = np.nan  # the mark candle's open at rows 3 and 4, nothing at row 5
    panel.mark_open[5, 0] = np.nan
    panel.trade_open[:4, 1], panel.mark_open[:3, 1] = np.nan, np.nan  # B's first price is row 3's mark open
    panel.trade_open[10:, 2], panel.mark_open[10:, 2] = np.nan, np.nan  # C has nothing from row 10
    panel.trade_open[9, 2] = 99.0
    price = pb.fills(panel)
    assert price.shape == (24, 3)
    assert price[:7, 0].tolist() == [100.0, 100.0, 100.0, 101.0, 101.0, 101.0, 100.0]
    assert np.isnan(price[:3, 1]).all()
    assert price[3:5, 1].tolist() == [101.0, 100.0]
    assert price[8:, 2].tolist() == [100.0] + [99.0] * 15


def test_daily_sums_the_rows_of_a_utc_day():
    hours = np.arange(60.0).reshape(30, 2)
    _eq(pb.daily(hours, _HOUR0), [hours[:24].sum(0), hours[24:].sum(0)])
    _eq(pb.daily(hours, _HOUR0 + 20), [hours[:4].sum(0), hours[4:28].sum(0), hours[28:].sum(0)])
    _eq(pb.daily(hours[:24], _HOUR0), [hours[:24].sum(0)])


def test_the_book_agrees_with_the_records_book(monkeypatch):
    monkeypatch.setattr(cr, "SLEEVES", 1)
    rng = np.random.default_rng(185)
    days, contracts = 29, 6
    move = rng.normal(0, 0.03, (days, contracts))
    move[0] = 0.0
    price = 100 * np.cumprod(1 + move, 0)
    rate = rng.normal(0, 2e-5, (days, contracts))
    bp = rng.uniform(1, 12, (days, contracts))
    target = np.zeros((days, contracts))
    for day in range(days - 1):
        weights = rng.normal(size=contracts)
        target[day] = weights / np.abs(weights).sum()
    allowed = np.ones((days, contracts), dtype=bool)
    allowed[7, 1] = allowed[14, 4] = False
    allowed[17:, 5] = False
    gone = np.zeros((days, contracts), dtype=bool)
    gone[17:, 5] = True
    funding = np.zeros((days, contracts))
    funding[1:] = 24 * rate[:-1]

    b = cr.book(target, allowed, gone, move, funding, cr.crossing_cost(bp, gone), side=1.0)
    theirs = cr.net_by_coin(b, stress=1.0, fee=5e-4)
    their_trades = b.traded.sum(1)
    assert their_trades[7, 1] == 0.0 and their_trades[14, 4] == 0.0
    assert their_trades[17, 5] > 0.01 and not their_trades[18:, 5].any()
    assert np.abs(theirs).sum(0).min() > 0.01

    day_of = np.arange(24 * (days - 1) + 1) // 24
    result = pb.run(
        target[:-1],
        24 * np.arange(days - 1),
        hour0=0,
        price=price[day_of],
        cost=bp[day_of],
        funding=rate[day_of],
        allowed=allowed[:-1],
        cap=np.full((days - 1, contracts), np.inf),
        gone=np.array([pl.NEVER] * 5 + [408]),
    )
    assert result.price.shape == (673, contracts)
    within = np.arange(673) % 24 != 0
    assert not result.price[within].any() and not result.traded[within].any()
    for day in range(days):
        row = 24 * day
        paid = result.funding[row - 24 : row].sum(0) if day else 0.0
        mine = result.price[row] - 5e-4 * result.traded[row] - result.crossing[row] - paid
        _eq(mine, theirs[day], 1e-9)
        _eq(result.traded[row], their_trades[day], 1e-9)
