from __future__ import annotations

import numpy as np
import pytest

import cli.alpha.coin_ranking as cr
from cli.alpha import perp_book as pb
from cli.alpha import perp_list as pl
from cli.research.subject_core import EVALUATION_ERRORS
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


@pytest.mark.parametrize(("at", "kind"), [(np.array([0.0, 24.0]), "float64"), (np.array([True, False]), "bool"), ([0, 24], "list")])
def test_decision_rows_that_are_no_array_of_integers_are_refused(at, kind):
    with pytest.raises(pl.Refusal) as refused:
        pb.run(**_by_hand(at=at))
    assert str(refused.value) == f"the decisions' rows are an array of integers, and at is {kind}"


@pytest.mark.parametrize(
    ("at", "words"),
    [
        (np.array([744.0, 768.0]), "an array of integers, and at is float64"),
        ([744, 768], "an array of integers, and at is list"),
        (np.array([[744, 768]]), "one row of integers, and at has the shape (1, 2)"),
    ],
)
def test_each_entry_that_takes_decision_rows_refuses_what_run_refuses(at, words):
    panel = flat_panel()
    inputs = {"close": panel.trade_close}
    entries = {
        "may_trade": lambda: pb.may_trade(panel, at),
        "decide": lambda: pb.decide(_before, inputs, at),
        "simulate": lambda: pb.simulate(panel, _before, inputs, at),
    }
    for entry, enter in entries.items():
        with pytest.raises(pl.Refusal) as refused:
            enter()
        assert str(refused.value) == f"the decisions' rows are {words}", entry


@pytest.mark.parametrize(
    ("row", "contract"),
    [(24, 0), (24, 2), (10, 2), (48, 0)],
    ids=["a trade's", "of a contract the decision may not trade", "between two decisions", "the last row's"],
)
def test_a_price_of_zero_or_less_is_refused(row, contract):
    for value in (0.0, -1.0):
        worthless = _by_hand()
        worthless["price"][row, contract] = value
        with pytest.raises(pl.Refusal) as refused:
            pb.run(**worthless)
        assert str(refused.value) == f"a price is above 0, and {value} is not: row {row}, contract {contract}, and 0 more"
    worthless["price"][row, 1] = 0.0
    with pytest.raises(pl.Refusal, match=rf"row {row}, contract {min(contract, 1)}, and 1 more$"):
        pb.run(**worthless)


def test_a_cap_that_is_no_weight_from_zero_up_is_refused():
    for value in (np.nan, -0.1):
        cap = np.full((2, 3), np.inf)
        cap[1, 1] = value
        with pytest.raises(pl.Refusal) as refused:
            pb.run(**_by_hand(cap=cap))
        assert str(refused.value) == f"a cap is a weight from 0 up, and {value} is not: row 24, contract 1, and 0 more"
    cap[0, 2] = -0.5
    with pytest.raises(pl.Refusal, match=r"and -0\.5 is not: row 0, contract 2, and 1 more$"):
        pb.run(**_by_hand(cap=cap))
    _eq(pb.run(**_by_hand(cap=np.zeros((2, 3)))).traded.sum(), 0.0)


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


def test_a_decision_row_past_the_panels_last_is_refused():
    panel = flat_panel()
    assert len(panel.usd) == 2880
    for row in (2880, 2884):
        with pytest.raises(pl.Refusal) as refused:
            pb.may_trade(panel, np.array([748, row]))
        assert str(refused.value) == f"a decision's row is one of the panel's 2880 hours, and row {row} is not"
    assert pb.may_trade(panel, np.array([2879])).tolist() == [[True, True, True]]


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


def test_the_fee_is_0_05_percent_of_the_notional_traded_a_side():
    one = np.ones((1, 1))
    whole_book = pb.Result(price=0.0 * one, funding=0.0 * one, traded=one, crossing=0.0 * one)

    assert pb.FEE == 5e-4
    _eq(pb.net(whole_book, fee=pb.FEE), [[-0.0005]])


def test_daily_sums_the_rows_of_a_utc_day():
    hours = np.arange(60.0).reshape(30, 2)
    _eq(pb.daily(hours, _HOUR0), [hours[:24].sum(0), hours[24:].sum(0)])
    _eq(pb.daily(hours, _HOUR0 + 20), [hours[:4].sum(0), hours[4:28].sum(0), hours[28:].sum(0)])
    _eq(pb.daily(hours[:24], _HOUR0), [hours[:24].sum(0)])


@pytest.mark.parametrize("shape", [(0, 2), (0,)])
def test_daily_of_no_rows_is_refused(shape):
    with pytest.raises(pl.Refusal) as refused:
        pb.daily(np.zeros(shape), _HOUR0)
    assert str(refused.value) == f"a day is the sum of its hours' rows, and x, of shape {shape}, holds none"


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


_WEIGHTS = np.array([0.10, -0.05, -0.05])


def _rising() -> np.ndarray:
    """72 hours of three contracts, every value its own."""
    return np.arange(216.0).reshape(72, 3)


def _before(inputs: dict, at: np.ndarray) -> np.ndarray:
    return inputs["close"][at - 1]


def _fixed(inputs: dict, at: np.ndarray) -> np.ndarray:
    """`_WEIGHTS` at every decision, read off the candle before it."""
    return _WEIGHTS + 0.0 * inputs["close"][at - 1]


def _thinned() -> pl.Panel:
    """`flat_panel` with B at 720,000 USD a day from row 744 on: off the list from row 1440, and still trading."""
    panel = flat_panel()
    panel.usd[744:, 1] = 30_000.0
    return panel


def _net_held(result: pb.Result) -> np.ndarray:
    """Per hour, the book's net after the row's trades: `flat_panel`'s rate is 1e-5 for every contract."""
    return result.funding.sum(axis=1) / 1e-5


def test_a_rule_reading_the_candle_before_decides():
    close, at = _rising(), np.array([24, 48, 68])
    close[47, 2] = np.nan
    weights = pb.decide(_before, {"close": close}, at)
    np.testing.assert_array_equal(weights, close[at - 1])
    assert np.isnan(weights[1, 2])

    live = np.ones((72, 3), dtype=bool)
    weights = pb.decide(
        lambda inputs, at: np.where(inputs["live"][at - 1], inputs["close"][at - 1], 0.0), {"close": close, "live": live}, at
    )
    np.testing.assert_array_equal(weights, close[at - 1])


def test_decide_probes_decisions_spread_evenly_and_always_the_last():
    blanked: list[int] = []

    def counting(inputs: dict, at: np.ndarray) -> np.ndarray:
        blanked.append(int(np.isnan(inputs["close"][:, 0]).sum()))
        return inputs["close"][at - 1]

    at = np.arange(4, 72, 4)
    pb.decide(counting, {"close": _rising()}, at, probes=3)
    assert blanked == [0, 68, 36, 4]
    blanked.clear()
    pb.decide(counting, {"close": _rising()}, at)
    assert blanked == [0, *range(68, 0, -4)]
    blanked.clear()
    pb.decide(counting, {"close": _rising()}, at, probes=0)
    assert blanked == [0, 4]


def test_a_rule_reading_the_boundary_candle_is_caught():
    close, at = _rising(), np.array([24, 48, 68])
    with pytest.raises(pb.LookAhead, match="decide at row 24: contract 0"):
        pb.decide(lambda inputs, at: inputs["close"][at], {"close": close}, at)
    with pytest.raises(pb.LookAhead, match="decide at row 68: contract 0"):
        pb.decide(lambda inputs, at: inputs["close"][at], {"close": close}, at, probes=1)

    def second_ahead(inputs: dict, at: np.ndarray) -> np.ndarray:
        weights = inputs["close"][at - 1].copy()
        weights[:, 1] = inputs["close"][at, 1]
        return weights

    with pytest.raises(pb.LookAhead, match="decide at row 24: contract 1"):
        pb.decide(second_ahead, {"close": close}, at)

    live = np.ones((72, 3), dtype=bool)
    with pytest.raises(pb.LookAhead, match="decide at row 24: contract 0"):
        pb.decide(lambda inputs, at: np.where(inputs["live"][at], 1.0, 0.0), {"live": live}, at)


def test_an_input_that_cannot_be_blanked_is_refused():
    close, at = _rising(), np.array([24, 48, 68])
    with pytest.raises(pl.Refusal, match="'count' is int64"):
        pb.decide(_before, {"close": close, "count": np.zeros((72, 3), dtype=np.int64)}, at)


def test_a_rule_returning_the_wrong_shape_is_refused():
    close, at = _rising(), np.array([24, 48, 68])
    with pytest.raises(pl.Refusal, match=r"3 rows by contracts, and this one returned \(2, 3\)"):
        pb.decide(lambda inputs, at: inputs["close"][at[:-1] - 1], {"close": close}, at)
    with pytest.raises(pl.Refusal, match=r"3 rows by contracts, and this one returned \(3,\)"):
        pb.decide(lambda inputs, at: inputs["close"][at - 1, 0], {"close": close}, at)


@pytest.mark.parametrize("columns", [2, 1])
def test_a_rule_answering_the_blanked_run_in_another_shape_is_refused(columns):
    close, at = _rising(), np.array([24, 48, 68])

    def narrower_when_blanked(inputs: dict, at: np.ndarray) -> np.ndarray:
        weights = inputs["close"][at - 1]
        return weights[:, :columns] if np.isnan(inputs["close"][-1]).all() else weights

    shapes = rf"\(3, 3\) on the arrays whole and \(3, {columns}\) with every row from 24 on blanked"
    with pytest.raises(pl.Refusal, match=shapes):
        pb.decide(narrower_when_blanked, {"close": close}, at)


def test_a_refusal_ends_the_attempt():
    assert issubclass(pl.Refusal, EVALUATION_ERRORS)
    assert issubclass(pl.Refusal, ValueError)
    assert issubclass(pb.LookAhead, EVALUATION_ERRORS)


def test_an_input_on_another_clock_is_refused():
    close, at = _rising(), np.array([24, 48, 68])
    with pytest.raises(pl.Refusal, match="'close': 72, 'daily': 3"):
        pb.decide(_before, {"close": close, "daily": np.zeros((3, 3))}, at)
    with pytest.raises(pl.Refusal, match="'close': 72, 'daily': 70"):
        pb.decide(_before, {"close": close, "daily": np.zeros((70, 3))}, at)
    with pytest.raises(pl.Refusal, match="the last decision's row 68, and these are not: {'close': 68}"):
        pb.decide(_before, {"close": close[:68]}, at)
    np.testing.assert_array_equal(pb.decide(_before, {"close": close[:69]}, at), close[at - 1])


def test_a_contract_off_the_list_is_closed():
    panel = _thinned()
    panel.closed[2] = 1992
    at = np.array([748, 1444, 2188])
    assert pl.listed(panel, at).tolist() == [[True, True, True], [True, False, True], [True, False, False]]
    assert pb.may_trade(panel, at).tolist() == [[True, True, True], [True, True, True], [True, True, False]]
    result = pb.simulate(panel, _fixed, {"close": panel.trade_close}, at)
    _eq(result.traded[748], [0.10, 0.05, 0.05])
    _eq(result.traded[1444], [0.05, 0.05, 0.0])
    _eq(result.funding[1443], [1e-6, -5e-7, -5e-7])
    assert not result.funding[1444:, 1].any()
    _eq(result.traded[1992, 2], 0.05)
    _eq(result.crossing[1992, 2], 0.0002)
    _eq(result.funding[1991, 2], -5e-7)
    assert not result.funding[1992:, 2].any()
    _eq(result.traded[2188], [0.05, 0.0, 0.0])
    _eq(result.traded[-1], [0.0, 0.0, 0.0])
    net = _net_held(result)
    _eq(net[at], [0.0, 0.0, 0.0])
    _eq(net[1992:2188], np.full(196, 0.05))

    panel = _thinned()
    panel.cost[[1443, 2187], 1] = 40.01
    at = np.array([748, 1444, 1448, 2188])
    assert pb.may_trade(panel, at)[:, 1].tolist() == [True, False, True, False]
    result = pb.simulate(panel, _fixed, {"close": panel.trade_close}, at)
    _eq(result.traded[748], [0.10, 0.05, 0.05])
    _eq(result.traded[1444], [0.0, 0.0, 0.0])
    _eq(result.traded[1448], [0.05, 0.05, 0.0])
    _eq(result.funding[1447], [1e-6, -5e-7, -5e-7])
    assert not result.funding[1448:, 1].any()
    _eq(result.traded[2188], [0.0, 0.0, 0.0])
    _eq(result.traded[-1], [0.05, 0.0, 0.05])
    _eq(_net_held(result), np.zeros(2880))


def test_a_trade_is_charged_the_cost_of_a_10_000_usd_order():
    panel, at = flat_panel(), np.array([748])
    assert panel.cost[748].tolist() == [5.0] * 3 and panel.cost10[748].tolist() == [10.0] * 3
    result = pb.simulate(panel, _fixed, {"close": panel.trade_close}, at)
    _eq(result.traded[748], [0.10, 0.05, 0.05])
    _eq(result.crossing[748], [0.0001, 0.00005, 0.00005])

    panel.cost10[748, 0] = np.nan
    result = pb.simulate(panel, _fixed, {"close": panel.trade_close}, at)
    _eq(result.traded[748], [0.10, 0.05, 0.05])
    _eq(result.crossing[748], [0.0004, 0.00005, 0.00005])


def test_what_the_panel_does_not_hold_is_refused():
    panel = flat_panel()
    with pytest.raises(pl.Refusal, match="the panel's 2880 hours, and these do not: {'close': 2879}"):
        pb.simulate(panel, _fixed, {"close": panel.trade_close[:-1]}, np.array([748]))

    def unread(inputs: dict, at: np.ndarray) -> np.ndarray:
        return np.tile(_WEIGHTS, (len(at), 1))

    for row in (-4, 2880, 2904):
        with pytest.raises(pl.Refusal, match=f"the panel's 2880 hours, and row {row} is not"):
            pb.simulate(panel, unread, {}, np.array([748, row]))
    with pytest.raises(pl.Refusal, match="the panel's 2880 hours, and row -4 is not"):
        pb.simulate(panel, _fixed, {"close": panel.trade_close}, np.array([-4, 748]))
