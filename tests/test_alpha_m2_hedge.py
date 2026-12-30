from __future__ import annotations

import warnings
from collections.abc import Mapping

import numpy as np
import pytest

from cli.alpha import m2_hedge, perp_book, perp_lines, perp_list
from cli.alpha.perp_list import Panel, Refusal
from cli.registry.record import validate_metrics
from tests.funding_read_fixtures import REAL_HOUR0, names
from tests.m2_hedge_fixtures import hand, together
from tests.m2_sign_fixtures import redrawn, walks
from tests.perp_fixtures import flat_panel

_HOURLY = ("trade_open", "trade_close", "usd", "mark_open", "mark_close", "cost", "cost10", "funding")
_DECISIONS = [
    720, 888, 1056, 1224, 1392, 1560, 1728, 1896, 2064, 2232, 2400, 2568, 2736, 2904, 3072, 3240, 3408, 3576, 3648, 3744,
    3912, 4080, 4248, 4416, 4584, 4752, 4920, 5088,
]  # fmt: skip
HAND_WEIGHTS = [  # a row a decision of `_DECISIONS`; a column a contract of `HAND_NAMES`
    [0.0] * 13,  # 720
    [1 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 9, -1 / 9, -1 / 9, 0.0, 0.0, 0.0, (2 - 6) / 9, 0.0],  # 888
    [1 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 9, -1 / 9, -1 / 9, 0.0, 0.0, 0.0, (2 - 6) / 9, 0.0],  # 1056
    [1 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 9, -1 / 9, -1 / 9, 0.0, 0.0, 0.0, (2 - 6) / 9, 0.0],  # 1224
    [1 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 9, -1 / 9, -1 / 9, 0.0, 0.0, 0.0, (2 - 6) / 9, 0.0],  # 1392
    [0.0] * 13,  # 1560
    [0.0] * 13,  # 1728
    [0.0] * 13,  # 1896
    [0.0] * 13,  # 2064
    [0.0, 1 / 8, 1 / 8, 1 / 8, 1 / 8, 0.0, 1 / 8, 1 / 8, 1 / 8, 1 / 8, 0.0, (0 - 8) / 8, 0.0],  # 2232
    [0.0, 1 / 9, 1 / 9, 1 / 9, 1 / 9, 0.0, 1 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 9, (0 - 9) / 9, 0.0],  # 2400
    [0.0, 1 / 9, 1 / 9, 1 / 9, 1 / 9, 0.0, 1 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 9, (0 - 9) / 9, 0.0],  # 2568
    [0.0, 1 / 9, 1 / 9, 1 / 9, 1 / 9, 0.0, 1 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 9, (0 - 9) / 9, 0.0],  # 2736
    [0.0, 1 / 9, 1 / 9, 1 / 9, 1 / 9, 0.0, 1 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 9, (0 - 9) / 9, 0.0],  # 2904
    [0.0, 0.0, -1 / 8, 1 / 8, 1 / 8, 0.0, -1 / 8, -1 / 8, -1 / 8, -1 / 8, 0.0, (5 - 2) / 8, 0.0],  # 3072
    [0.0, 0.0, 0.0, 1 / 7, 1 / 7, 0.0, -1 / 7, -1 / 7, -1 / 7, -1 / 7, 0.0, (4 - 2) / 7, 0.0],  # 3240
    [0.0, 0.0, 0.0, 1 / 7, 1 / 7, 0.0, -1 / 7, -1 / 7, -1 / 7, -1 / 7, 0.0, (4 - 2) / 7, 0.0],  # 3408
    [0.0, 0.0, 0.0, 1 / 7, 1 / 7, 0.0, -1 / 7, -1 / 7, -1 / 7, -1 / 7, 0.0, (4 - 2) / 7, 0.0],  # 3576
    [0.0] * 13,  # 3648
    [0.0] * 13,  # 3744
    [0.0] * 13,  # 3912
    [0.0] * 13,  # 4080
    [0.0] * 13,  # 4248
    [1 / 9, 0.0, 0.0, 0.0, -1 / 9, -1 / 9, 1 / 9, -1 / 9, 1 / 9, -1 / 9, 1 / 9, (5 - 4) / 9, -1 / 9],  # 4416
    [0.0] * 13,  # 4584
    [1 / 8, 0.0, 0.0, 0.0, -1 / 8, -1 / 8, 1 / 8, 0.0, 1 / 8, -1 / 8, 1 / 8, (4 - 4) / 8, -1 / 8],  # 4752
    [0.0] * 13,  # 4920
    [0.0] * 13,  # 5088
]  # fmt: skip
HAND_COUNTS = [  # a decision's: whether the book stands, N, n_long, n_short
    (False, 0, 0, 0),  # 720
    (True, 9, 6, 2),  # 888
    (True, 9, 6, 2),  # 1056
    (True, 9, 6, 2),  # 1224
    (True, 9, 6, 2),  # 1392
    (False, 0, 0, 0),  # 1560
    (False, 0, 0, 0),  # 1728
    (False, 0, 0, 0),  # 1896
    (False, 0, 0, 0),  # 2064
    (True, 8, 8, 0),  # 2232
    (True, 9, 9, 0),  # 2400
    (True, 9, 9, 0),  # 2568
    (True, 9, 9, 0),  # 2736
    (True, 9, 9, 0),  # 2904
    (True, 8, 2, 5),  # 3072
    (True, 7, 2, 4),  # 3240
    (True, 7, 2, 4),  # 3408
    (True, 7, 2, 4),  # 3576
    (False, 0, 0, 0),  # 3648
    (False, 0, 0, 0),  # 3744
    (False, 0, 0, 0),  # 3912
    (False, 0, 0, 0),  # 4080
    (False, 0, 0, 0),  # 4248
    (True, 9, 4, 5),  # 4416
    (False, 0, 0, 0),  # 4584
    (True, 8, 4, 4),  # 4752
    (False, 0, 0, 0),  # 4920
    (False, 0, 0, 0),  # 5088
]


def _cut(panel: Panel, hours: int) -> Panel:
    """`panel` with every hourly array cut to its first `hours` rows."""
    return panel._replace(**{name: getattr(panel, name)[:hours] for name in _HOURLY})


def test_the_decisions_are_weekly_and_a_short_months_first_hour():
    rows = m2_hedge.decisions(hand())
    assert rows.dtype == np.int64
    assert len(_DECISIONS) == 28
    assert rows.tolist() == _DECISIONS

    assert m2_hedge.decisions(_cut(hand(), 5090)).tolist() == _DECISIONS
    assert m2_hedge.decisions(_cut(hand(), 5089)).tolist() == _DECISIONS[:27]
    assert _DECISIONS[26] == 4920
    assert m2_hedge.decisions(_cut(hand(), 3650)).tolist() == _DECISIONS[:19]
    assert _DECISIONS[18] == 3648
    assert m2_hedge.decisions(_cut(hand(), 3649)).tolist() == _DECISIONS[:18]
    assert _DECISIONS[17] == 3576

    weekly = m2_hedge.decisions(flat_panel(days=914, names=(*names(10), "PF_XBTUSD"), hour0=REAL_HOUR0))
    assert weekly.dtype == np.int64
    assert (len(weekly), int(weekly[0]), int(weekly[-1])) == (126, 768, 21_768)
    assert not (weekly % 24).any()
    assert set(np.diff(weekly).tolist()) == {168}

    short = flat_panel(days=914, hour0=REAL_HOUR0)
    months = perp_list.month_rows(short)
    rows = m2_hedge.decisions(short)
    assert rows.dtype == np.int64
    assert len(rows) == 151
    assert (np.diff(rows) > 0).all()
    assert len(months) == 29
    assert len(set(months) & set(weekly.tolist())) == 4
    assert rows.tolist() == sorted({*weekly.tolist(), *months})


def test_a_panel_without_a_month_start_is_refused():
    with pytest.raises(Refusal, match="no month start"):
        m2_hedge.decisions(flat_panel(days=10))


def test_the_three_arrays_by_hand():
    given = m2_hedge.inputs(hand())
    assert sorted(given) == ["close", "listed", "standing"]
    assert {name: array.shape for name, array in given.items()} == dict.fromkeys(given, (5112, 13))
    assert given["close"].dtype == np.float64
    assert given["listed"].dtype == np.bool_
    assert given["standing"].dtype == np.bool_

    close = given["close"]
    assert close[1222:1224, 3].tolist() == [110.0, 130.0]
    assert close[1390:1392, 2].tolist() == [140.0, 140.0]
    assert np.isnan(close[:1600, 10]).all()
    assert close[1600, 10] == 100.0
    assert close[4583, 11] == 0.0
    assert close[4751, 7] == -5.0

    def members(row: int) -> list[int]:
        return np.flatnonzero(given["listed"][row]).tolist()

    assert not given["listed"][:719].any()
    assert members(719) == members(1462) == [0, 1, 2, 3, 4, 5, 6, 7, 8, 11]
    assert members(1463) == members(2206) == [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]
    assert members(2207) == members(2902) == members(2903) == members(3646) == [1, 2, 3, 4, 6, 7, 8, 9, 10, 11]
    assert members(3647) == members(4366) == [0, 4, 5, 6, 7, 8, 9, 10, 11]
    assert members(4367) == members(5111) == [0, 4, 5, 6, 7, 8, 9, 10, 11, 12]

    standing = given["standing"]
    assert standing[3070:3072, 1].tolist() == [True, False]
    assert standing[3166:3168, 2].tolist() == [True, False]
    assert standing[3646:3648, 3].tolist() == [True, False]
    assert standing[4918:4920, 11].tolist() == [True, False]
    assert standing[:, [0, 4, 5, 6, 7, 8, 9, 10, 12]].all()


def test_a_panel_without_the_yardstick_is_refused():
    panel = hand()
    assert m2_hedge.column(panel) == 11
    renamed = tuple("PF_XBUUSD" if name == "PF_XBTUSD" else name for name in panel.contracts)
    assert "PF_XBUUSD" in renamed
    with pytest.raises(Refusal, match="^the panel holds no PF_XBTUSD"):
        m2_hedge.column(panel._replace(contracts=renamed))


def _read(given: Mapping[str, np.ndarray], at: np.ndarray, btc: int) -> tuple[np.ndarray, m2_hedge.Faced]:
    """The rule's rows at `at` and what each of those decisions faces, every warning an error."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        return m2_hedge.rule(btc)(given, at), m2_hedge.faced(given, at, btc)


def test_the_weights_by_hand():
    panel = hand()
    given, at, btc = m2_hedge.inputs(panel), m2_hedge.decisions(panel), m2_hedge.column(panel)
    weights, seen = _read(given, at, btc)
    assert weights.shape == (28, 13)
    assert np.isfinite(weights).all()
    assert len(HAND_WEIGHTS) == len(HAND_COUNTS) == 28
    assert {len(typed) for typed in HAND_WEIGHTS} == {13}
    for row, got, typed in zip(at.tolist(), weights.tolist(), HAND_WEIGHTS, strict=True):
        assert got == typed, row
    counts = [
        (bool(stands), int(sided.sum()), int((side > 0.0).sum()), int((side < 0.0).sum()))
        for stands, sided, side in zip(seen.stands, seen.sided, seen.side, strict=True)
    ]
    assert counts == HAND_COUNTS


def test_a_move_that_is_not_finite_and_a_close_that_is_not_there():
    given, at = m2_hedge.inputs(hand()), np.array([888])
    close = given["close"].copy()
    close[887, [0, 11]] = 1e308
    close[167, [0, 11]] = 1e-300
    close[887, 1] = np.inf
    close[167, 2] = 0.0
    weights, seen = _read({**given, "close": close}, at, 11)
    assert np.isfinite(weights).all()
    assert weights.tolist() == [[0.0, 0.0, 0.0, -1 / 7, -1 / 7, -1 / 7, -1 / 7, -1 / 7, -1 / 7, 0.0, 0.0, (6 - 0) / 7, 0.0]]
    assert seen.stands.tolist() == [True]
    assert np.flatnonzero(seen.sided[0]).tolist() == [0, 3, 4, 5, 6, 7, 8]
    assert seen.side[0, 0] == 0.0

    close = given["close"].copy()
    close[887, [column for column in range(13) if column != 11]] = np.nan
    weights, seen = _read({**given, "close": close}, at, 11)
    assert weights.tolist() == [[0.0] * 13]
    assert seen.stands.tolist() == [True]
    assert not seen.sided.any()
    assert all(n > 0 for stands, n, _, _ in HAND_COUNTS if stands)


def test_a_coin_level_with_btc_by_other_closes():
    close = np.full((722, 12), 100.0)
    close[720] = 110.0
    close[[0, 720], 0] = 3.0, 2.0
    close[[0, 720], 11] = 9.0, 6.0
    listed = np.zeros((722, 12), dtype=bool)
    listed[720] = True
    given = {"close": close, "listed": listed, "standing": np.ones((722, 12), dtype=bool)}
    weights, seen = _read(given, np.array([721]), 11)
    assert weights.tolist() == [[0.0, *[1 / 11] * 10, (0 - 10) / 11]]
    assert seen.stands.tolist() == [True]
    assert np.flatnonzero(seen.sided[0]).tolist() == list(range(11))
    assert seen.side[0, 0] == 0.0


def test_blanked_rows_give_nothing():
    shape = (5112, 13)
    given = {"close": np.full(shape, np.nan), "listed": np.zeros(shape, dtype=bool), "standing": np.zeros(shape, dtype=bool)}
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        weights = m2_hedge.rule(11)(given, m2_hedge.decisions(hand()))
    assert weights.shape == (28, 13)
    assert weights.tolist() == [[0.0] * 13] * 28


@pytest.mark.parametrize("coins", [9, 26, 39])
def test_a_row_at_the_panels_width(coins: int):
    shape = (722, 345)
    columns = np.arange(coins) * 8 + 3
    close = np.full(shape, 100.0)
    close[720, columns] = 110.0
    listed = np.zeros(shape, dtype=bool)
    listed[720, [*columns, 200]] = True
    given = {"close": close, "listed": listed, "standing": np.ones(shape, dtype=bool)}

    def row(coin: float, btc: float) -> list[float]:
        return [coin if column in columns else btc if column == 200 else 0.0 for column in range(345)]

    assert m2_hedge.rule(200)(given, np.array([721]))[0].tolist() == row(1 / coins, -1.0)
    close[720, columns] = 90.0
    assert m2_hedge.rule(200)(given, np.array([721]))[0].tolist() == row(-1 / coins, 1.0)


def test_the_rule_passes_the_gate_with_every_decision_probed():
    panel = walks(0, coins=11)
    btc = m2_hedge.column(panel)
    given, at = m2_hedge.inputs(panel), m2_hedge.decisions(panel)
    made = m2_hedge.book(panel, m2_hedge.rule(btc))
    assert made.at.shape == (126,)
    assert np.array_equal(made.at, at)
    assert made.weights.shape == (126, 12)
    assert np.array_equal(made.weights, m2_hedge.rule(btc)(given, at))
    assert isinstance(made.seen, m2_hedge.Faced)
    for got, want in zip(made.seen, m2_hedge.faced(given, at, btc), strict=True):
        assert got.dtype == want.dtype
        assert np.array_equal(got, want)
    assert made.seen.stands.tolist() == [True] * 126
    assert made.seen.sided.sum(axis=1).tolist() == [11] * 126
    assert [array.shape for array in made.result] == [(21_936, 12)] * 4


def _a_row_late(plain: perp_book.Rule, name: str) -> perp_book.Rule:
    """A copy of the rule `plain` that reads the array `name` at row `a` where `plain` reads it at row `a - 1`."""

    def copy(given: Mapping[str, np.ndarray], at: np.ndarray) -> np.ndarray:
        x = given[name]
        return plain({**given, name: np.vstack([x[1:], x[-1:]])}, at)

    return copy


@pytest.mark.parametrize("name", ["close", "listed", "standing"])
def test_a_copy_that_reads_a_row_too_far_is_caught(name: str):
    panel = walks(0, coins=11)
    copy = _a_row_late(m2_hedge.rule(m2_hedge.column(panel)), name)
    with pytest.raises(perp_book.LookAhead, match="^the rule reads row 768 or a later one to decide at row 768: "):
        m2_hedge.book(panel, copy)


def test_a_copy_that_reads_ahead_at_one_decision_is_caught_by_the_entry():
    panel = walks(0, coins=11)
    given, at = m2_hedge.inputs(panel), m2_hedge.decisions(panel)
    plain = m2_hedge.rule(m2_hedge.column(panel))
    late = _a_row_late(plain, "close")

    def copy(arrays: Mapping[str, np.ndarray], rows: np.ndarray) -> np.ndarray:
        out = plain(arrays, rows)
        out[6] = late(arrays, rows)[6]
        return out

    assert len(at) == 126
    assert 6 not in np.unique(np.linspace(125, 0, 24).round().astype(int)).tolist()
    assert plain(given, at)[6].any()
    perp_book.simulate(panel, copy, given, at)
    with pytest.raises(perp_book.LookAhead, match="^the rule reads row 1776 or a later one to decide at row 1776: "):
        m2_hedge.book(panel, copy)


@pytest.mark.parametrize("cut", [2904, 3240, 3647, 3648])
def test_nothing_at_or_after_a_cut_moves_what_was_set_before_it(cut: int):
    p = hand()
    q = redrawn(p, cut, 7)
    d_p, d_q = m2_hedge.decisions(p), m2_hedge.decisions(q)

    moved = q.closed != p.closed
    assert moved.any()
    assert (p.closed[moved] > cut).all()
    late = d_p[d_p >= cut]
    assert not np.array_equal(perp_list.listed(q, late), perp_list.listed(p, late))
    assert perp_list.month_list(p, 4368).sum() == 10
    assert perp_list.month_list(q, 4368).sum() < 10
    assert 4368 in d_q.tolist()
    assert 4368 not in d_p.tolist()

    given_p, given_q = m2_hedge.inputs(p), m2_hedge.inputs(q)
    for name in ("close", "listed", "standing"):
        assert np.array_equal(given_p[name][:cut], given_q[name][:cut], equal_nan=True), name
    before = d_p[d_p <= cut]
    assert np.array_equal(before, d_q[d_q <= cut], equal_nan=True)
    weigh = m2_hedge.rule(m2_hedge.column(p))
    assert np.array_equal(weigh(given_p, before), weigh(given_q, before), equal_nan=True)
    assert weigh(given_p, d_p).tolist() == HAND_WEIGHTS


def test_the_short_month_and_the_month_without_the_yardstick_through_the_book():
    panel = hand()
    made = m2_hedge.book(panel, m2_hedge.rule(m2_hedge.column(panel)))
    traded, funding = made.result.traded, made.result.funding
    assert made.weights.tolist() == HAND_WEIGHTS
    assert np.flatnonzero((traded != 0.0).any(axis=1)).tolist() == [
        888, 1560, 2232, 2400, 3072, 3168, 3240, 3648, 4416, 4584, 4752, 4920,
    ]  # fmt: skip

    assert np.flatnonzero(traded[3648] > 0.0).tolist() == [3, 4, 6, 7, 8, 9, 11]
    assert np.flatnonzero(funding[3647] != 0.0).tolist() == [3, 4, 6, 7, 8, 9, 11]
    assert not (traded[3649:4416] != 0.0).any()
    assert not (funding[3649:4416] != 0.0).any()

    assert not (traded[1464] != 0.0).any()
    assert np.flatnonzero(funding[1559] != 0.0).tolist() == [0, 1, 2, 3, 4, 5, 6, 7, 11]
    assert np.flatnonzero(traded[1560] > 0.0).tolist() == [0, 1, 2, 3, 4, 5, 6, 7, 11]
    assert not (funding[1561:2232] != 0.0).any()

    assert np.flatnonzero(traded[3168] > 0.0).tolist() == [2]


def test_the_lines_are_the_recipes():
    panel = walks(0, coins=11)
    made = m2_hedge.book(panel, m2_hedge.rule(m2_hedge.column(panel)))
    cut = m2_hedge.tables(panel, made.result)
    assert isinstance(cut, m2_hedge.Tables)
    assert [len(array) for array in cut] == [882] * 4
    assert cut.net.shape == cut.stressed.shape == (882, 12)
    assert cut.days[0] == np.datetime64("2023-11-01")
    assert cut.days[-1] == np.datetime64("2026-03-31")

    result = made.result
    net = perp_book.daily(perp_book.net(result, fee=5e-4), panel.hour0)
    stressed = perp_book.daily(perp_book.net(result, fee=5e-4, stress=1.5), panel.hour0)
    days = np.datetime64(panel.hour0 // 24, "D") + np.arange(len(net))
    market = perp_lines.market_days(perp_book.fills(panel)[:, panel.contracts.index("PF_XBTUSD")], panel.hour0)
    first = 768 // 24
    net, stressed, days, market = net[first:], stressed[first:], days[first:], market[first:]
    plain = perp_lines.read(net, stressed, days, market)
    under = perp_lines.read(stressed, stressed, days, market)

    got = m2_hedge.lines(cut)
    assert got == (plain, under)
    assert got[0].t != got[1].t


@pytest.mark.parametrize("build", [walks, together])
def test_a_planted_pattern_is_found(build):
    panel = build(0, 3.0)
    made = m2_hedge.book(panel, m2_hedge.rule(m2_hedge.column(panel)))
    plain, _ = m2_hedge.lines(m2_hedge.tables(panel, made.result))
    assert plain.t > perp_lines.T_MARK
    assert plain.ahead is True
    assert m2_hedge.verdict({"ahead": int(plain.ahead)}) == "park"


@pytest.mark.parametrize("seed", range(5))
def test_a_null_reads_near_zero(seed: int):
    panel = walks(seed)
    made = m2_hedge.book(panel, m2_hedge.rule(m2_hedge.column(panel)))
    assert abs(perp_lines.t_stats(perp_book.daily(made.result.price, panel.hour0).sum(axis=1))[1]) < 3
    plain, under = m2_hedge.lines(m2_hedge.tables(panel, made.result))
    assert plain.net < made.result.price.sum()
    assert under.net < plain.net


def test_each_arm_from_typed_metrics():
    assert m2_hedge.verdict({"ahead": 1}) == "park"
    assert m2_hedge.verdict({"ahead": 0}) == "reject"


_SPANS = ("window", "2023", "2024", "2025", "2026")
_PARTS = ("price", "fee", "crossing", "funding")
_TRADED = ("coins_per_year", "btc_per_year", "unrecorded_share")
_WHOLE = ("count", "not_standing", "no_coin")
_MEANS = ("n_mean", "n_long_mean", "n_short_mean", "btc_weight_mean", "btc_size_mean", "btc_short_share")


def _near(got: float, typed: float) -> bool:
    return abs(got - typed) <= 1e-12


def test_the_parts_and_the_traded_of_a_typed_result():
    panel = flat_panel(days=914, names=(*names(2), "PF_XBTUSD"), hour0=REAL_HOUR0)
    panel.cost10[3000, 1] = np.nan
    assert perp_list.month_rows(panel)[0] == 768
    days = np.datetime64(REAL_HOUR0 // 24, "D") + np.array([800, 3000, 12000, 20000]) // 24
    assert days.astype("datetime64[Y]").astype(str).tolist() == ["2023", "2024", "2025", "2026"]

    price, funding, traded, crossing = (np.zeros((21_936, 3)) for _ in range(4))
    price[800, 0], price[800, 2] = 0.01, -0.004
    price[3000, 1], price[3000, 2] = 0.02, 0.006
    price[12000, 0], price[20000, 2] = -0.03, 0.05
    traded[800, 0], traded[800, 2], traded[3000, 1], traded[12000, 2] = 0.1, 0.3, 0.2, 0.4
    crossing[800, 0], crossing[3000, 2] = 0.0002, 0.0001
    funding[3000, 0], funding[12000, 2], funding[20000, 1] = 0.0003, -0.0002, 0.0004
    price[100, 0], crossing[100, 1], funding[100, 2] = 9.0, 7.0, 5.0  # before the cut: in no span
    result = perp_book.Result(price=price, funding=funding, traded=traded, crossing=crossing)

    typed = {  # a cell not named is 0.0
        "coins": {
            "2023": {"price": 0.01, "fee": 5e-4 * 0.1, "crossing": 0.0002},
            "2024": {"price": 0.02, "fee": 5e-4 * 0.2, "funding": 0.0003},
            "2025": {"price": -0.03},
            "2026": {"funding": 0.0004},
            "window": {"price": 0.0, "fee": 5e-4 * 0.3, "crossing": 0.0002, "funding": 0.0007},
        },
        "btc": {
            "2023": {"price": -0.004, "fee": 5e-4 * 0.3},
            "2024": {"price": 0.006, "crossing": 0.0001},
            "2025": {"fee": 5e-4 * 0.4, "funding": -0.0002},
            "2026": {"price": 0.05},
            "window": {"price": 0.052, "fee": 5e-4 * 0.7, "crossing": 0.0001, "funding": -0.0002},
        },
    }
    parts = m2_hedge.parts(panel, result)
    assert set(parts) == {"coins", "btc"}
    for group, spans in typed.items():
        assert set(parts[group]) == set(_SPANS) == set(spans), group
        for span, cells in spans.items():
            assert set(parts[group][span]) == set(_PARTS), (group, span)
            for name in _PARTS:
                assert _near(parts[group][span][name], cells.get(name, 0.0)), (group, span, name)

    got = m2_hedge.traded(panel, result)
    assert set(got) == set(_TRADED)
    assert _near(got["coins_per_year"], 0.3 / (882 / 365))
    assert _near(got["btc_per_year"], 0.7 / (882 / 365))
    assert _near(got["unrecorded_share"], 0.2 / 1.0)

    doubled = m2_hedge.traded(panel, result._replace(traded=2 * traded))
    assert _near(doubled["coins_per_year"], 2 * 0.3 / (882 / 365))
    assert _near(doubled["btc_per_year"], 2 * 0.7 / (882 / 365))
    assert _near(doubled["unrecorded_share"], 0.2 / 1.0)


def test_the_counts_by_hand():
    given, at, btc = m2_hedge.inputs(hand()), m2_hedge.decisions(hand()), 11
    stood = [(n, n_long, n_short) for stands, n, n_long, n_short in HAND_COUNTS if stands]
    assert (len(stood), *np.sum(stood, axis=0).tolist()) == (15, 126, 84, 34)

    def counted(arrays: Mapping[str, np.ndarray]) -> dict[str, int | float]:
        weights, seen = _read(arrays, at, btc)
        got = m2_hedge.counts(seen, weights, btc)
        assert set(got) == {*_WHOLE, *_MEANS}
        assert [type(got[name]) for name in _WHOLE] == [int] * 3
        assert [type(got[name]) for name in _MEANS] == [float] * 6
        return got

    got = counted(given)
    assert [got[name] for name in _WHOLE] == [28, 13, 0]
    typed = {
        "n_mean": 126 / 15,
        "n_long_mean": 84 / 15,
        "n_short_mean": 34 / 15,
        "btc_weight_mean": (4 * (-4 / 9) + 5 * -1.0 + 3 / 8 + 3 * (2 / 7) + 1 / 9 + 0.0) / 15,
        "btc_size_mean": (4 * (4 / 9) + 5 * 1.0 + 3 / 8 + 3 * (2 / 7) + 1 / 9 + 0.0) / 15,
        "btc_short_share": 9 / 15,
    }
    for name, value in typed.items():
        assert _near(got[name], value), name

    close = given["close"].copy()
    close[887, [column for column in range(13) if column != 11]] = np.nan  # decision 888: the book stands, no coin has a side
    got = counted({**given, "close": close})
    assert [got[name] for name in _WHOLE] == [28, 13, 1]
    typed = {
        "n_mean": 117 / 14,
        "n_long_mean": 78 / 14,
        "n_short_mean": 32 / 14,
        "btc_weight_mean": (3 * (-4 / 9) + 5 * -1.0 + 3 / 8 + 3 * (2 / 7) + 1 / 9 + 0.0) / 14,
        "btc_size_mean": (3 * (4 / 9) + 5 * 1.0 + 3 / 8 + 3 * (2 / 7) + 1 / 9 + 0.0) / 14,
        "btc_short_share": 8 / 14,
    }
    for name, value in typed.items():
        assert _near(got[name], value), name


def test_the_parts_sum_to_the_net_and_fall_in_their_years():
    panel = walks(0, coins=11)
    made = m2_hedge.book(panel, m2_hedge.rule(m2_hedge.column(panel)))
    out = m2_hedge.read(panel)
    parts = out["parts"]
    whole = {name: parts["coins"]["window"][name] + parts["btc"]["window"][name] for name in _PARTS}
    assert _near(whole["price"] - whole["fee"] - whole["crossing"] - whole["funding"], out["net"])
    stressed = whole["price"] - 1.5 * (whole["fee"] + whole["crossing"]) - whole["funding"]
    assert _near(stressed, out["under_stress"]["net"])
    for group in ("coins", "btc"):
        for name in _PARTS:
            years = sum(parts[group][year][name] for year in ("2023", "2024", "2025", "2026"))
            assert _near(years, parts[group]["window"][name]), (group, name)
    assert _near(parts["coins"]["2024"]["price"], np.delete(made.result.price, 11, axis=1)[2232:11016].sum())
    assert _near(parts["btc"]["2024"]["price"], made.result.price[2232:11016, 11].sum())

    assert out["btc_column"]["net"] == float(m2_hedge.tables(panel, made.result).net.sum(axis=0)[11])
    assert out["traded"] == m2_hedge.traded(panel, made.result)
    assert out["decisions"] == m2_hedge.counts(made.seen, made.weights, 11)


def test_the_yardsticks_column_against_line_4():
    days = np.datetime64("2024-01-01", "D") + np.arange(366)
    market = np.where(np.arange(366) % 2 == 0, 0.01, -0.01)
    net = np.tile([0.0002, -0.0001, 0.0003], (366, 1))
    net[5, 2] = 0.0103

    def both(table: np.ndarray) -> tuple[dict[str, int | float], perp_lines.Lines]:
        got = m2_hedge.btc_column(table, 2)
        assert set(got) == {"net", "largest"}
        assert type(got["largest"]) is int
        return got, perp_lines.read(table, table, days, market)

    got, lines = both(net)
    assert _near(got["net"], 365 * 0.0003 + 0.0103)
    assert got["largest"] == 1
    assert lines.without_best == lines.net - got["net"]

    got, lines = both(net[:, [2, 1, 0]])  # a coin's column the largest
    assert got["largest"] == 0
    assert lines.without_best != lines.net - got["net"]

    got, lines = both(net[:, [2, 1, 2]])  # a coin's column ties the yardstick's and stands before it
    assert got["largest"] == 1
    assert lines.without_best == lines.net - got["net"]


def _leaves(value: object):
    if isinstance(value, Mapping):
        for inner in value.values():
            yield from _leaves(inner)
    else:
        yield value


def _five(held: Mapping) -> int:
    return int(
        held["t"] >= 2.0
        and held["stressed"] > 0.0
        and held["worst_year"] > 0.0
        and held["without_best"] > 0.0
        and held["without_market"] > 0.0
    )


def _flags_by_the_five(planted: Mapping, null: Mapping) -> None:
    """Each stored `ahead` of the two unpatched results is an `int` and the five conditions of the figures beside it."""
    for metrics in (planted, null):
        for held in (metrics, metrics["under_stress"]):
            assert type(held["ahead"]) is int
            assert held["ahead"] == _five(held)
        assert m2_hedge.verdict(metrics) == {1: "park", 0: "reject"}[metrics["ahead"]]
    assert (planted["ahead"], null["ahead"]) == (1, 0)


def test_every_leaf_is_a_finite_builtin_number():
    panels = walks(0, 3.0), walks(0)
    planted, null = (m2_hedge.read(panel) for panel in panels)
    assert len(m2_hedge.KEYS) == 17
    for panel, metrics in zip(panels, (planted, null), strict=True):
        assert set(metrics) == m2_hedge.KEYS
        validate_metrics(metrics, "metrics")
        assert {type(leaf) for leaf in _leaves(metrics)} <= {int, float}
        assert set(metrics["parts"]) == {"coins", "btc"}
        for group in metrics["parts"].values():
            assert set(group) == set(_SPANS)
            assert all(set(span) == set(_PARTS) for span in group.values())
        assert set(metrics["btc_column"]) == {"net", "largest"}
        assert set(metrics["traded"]) == set(_TRADED)
        assert set(metrics["decisions"]) == {*_WHOLE, *_MEANS}
        assert metrics["decisions"]["count"] == 126
        assert m2_hedge.read(panel) == metrics
    _flags_by_the_five(planted, null)


def test_ahead_is_one_exactly_where_the_five_conditions_hold(monkeypatch):
    _flags_by_the_five(m2_hedge.read(walks(0, 3.0)), m2_hedge.read(walks(0)))

    # In both the two `Lines` agree on `ahead`, and each flag is what the figures beside it give. In the typed pair neither
    # holds: a stored `ahead` worked out again from the figures beside it fails one of the two orders.
    up = perp_lines.Lines(1.0, 0.11, 0.12, 0.13, 0.14, 0.15, 0.16, 0.17, 0.18, 0.19, 0.2, True)
    down = perp_lines.Lines(3.0, 0.21, 0.22, 0.23, 0.24, 0.25, 0.26, 0.27, 0.28, 0.29, 0.3, False)
    assert all(one != other for one, other in zip(up, down, strict=True))
    assert (_five(up._asdict()), _five(down._asdict())) == (0, 1)
    panel = walks(0, coins=11)
    for first, second, ahead, arm in ((up, down, (1, 0), "park"), (down, up, (0, 1), "reject")):
        monkeypatch.setattr(m2_hedge, "lines", lambda cut, pair=(first, second): pair)
        metrics = m2_hedge.read(panel)
        assert set(metrics) == m2_hedge.KEYS
        assert {name: metrics[name] for name in perp_lines.Lines._fields} == {**first._asdict(), "ahead": ahead[0]}
        assert metrics["under_stress"] == {**second._asdict(), "ahead": ahead[1]}
        assert (type(metrics["ahead"]), type(metrics["under_stress"]["ahead"])) == (int, int)
        assert m2_hedge.verdict(metrics) == arm


def _refused(panel: Panel, reason: str) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(Refusal, match=reason):
            m2_hedge.read(panel)


def test_the_faults_after_the_load_are_refusals():
    _refused(flat_panel(days=10), "^the panel holds no PF_XBTUSD")
    _refused(flat_panel(days=10, names=(*names(2), "PF_XBTUSD")), "no month start")
    never = walks(0, coins=8)
    assert set(m2_hedge.inputs(never)["listed"][m2_hedge.decisions(never) - 1].sum(axis=1).tolist()) == {9}
    _refused(never, "a series that varies")
    _refused(hand(), "no whole calendar year")
