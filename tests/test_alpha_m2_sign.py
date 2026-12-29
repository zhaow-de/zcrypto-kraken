from __future__ import annotations

import warnings
from collections.abc import Mapping

import numpy as np
import pytest

from cli.alpha import m2_sign, perp_book, perp_list
from cli.alpha.perp_list import Panel, Refusal
from tests.funding_read_fixtures import REAL_HOUR0
from tests.m2_sign_fixtures import hand, redrawn, walks
from tests.perp_fixtures import flat_panel

_HOURLY = ("trade_open", "trade_close", "usd", "mark_open", "mark_close", "cost", "cost10", "funding")
_DECISIONS = [744, 912, 1080, 1248, 1488, 1656, 1824, 1992, 2184, 2352, 2520, 2688, 2928, 3096, 3264, 3432, 3648, 3816]

# The by-hand panel's weights, a row a decision of `_DECISIONS` and a cell a contract of `HAND_NAMES`: c0 to c9, then
# `PF_XBTUSD` and `PF_ZZZUSD`. A weight is `(0.05 * m) / n`, `m` the smaller side's count and `n` its own side's.
HAND_WEIGHTS = [
    # 744 to 1248: a list of ten, and the close 1,440 hours behind on a row below 0.
    [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    # 1488 to 1992: the list of ten that holds c9 and not c0. c1 to c5 long, c6 and c7 short; c8 moved as BTC, 120 over
    # 100; c9 has no close 1,440 hours behind.
    [0.0, (0.05 * 2) / 5, (0.05 * 2) / 5, (0.05 * 2) / 5, (0.05 * 2) / 5, (0.05 * 2) / 5, -(0.05 * 2) / 2, -(0.05 * 2) / 2, 0.0, 0.0, 0.0, 0.0],
    [0.0, (0.05 * 2) / 5, (0.05 * 2) / 5, (0.05 * 2) / 5, (0.05 * 2) / 5, (0.05 * 2) / 5, -(0.05 * 2) / 2, -(0.05 * 2) / 2, 0.0, 0.0, 0.0, 0.0],
    [0.0, (0.05 * 2) / 5, (0.05 * 2) / 5, (0.05 * 2) / 5, (0.05 * 2) / 5, (0.05 * 2) / 5, -(0.05 * 2) / 2, -(0.05 * 2) / 2, 0.0, 0.0, 0.0, 0.0],
    [0.0, (0.05 * 2) / 5, (0.05 * 2) / 5, (0.05 * 2) / 5, (0.05 * 2) / 5, (0.05 * 2) / 5, -(0.05 * 2) / 2, -(0.05 * 2) / 2, 0.0, 0.0, 0.0, 0.0],
    # 2184 to 2688: c5 is off the list, which holds nine.
    [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    # 2928: c5 is on the list again. c1, c5 and c9 long, c2, c3, c4, c6 and c7 short; c8 moved as BTC, 108 over 120.
    [0.0, (0.05 * 3) / 3, -(0.05 * 3) / 5, -(0.05 * 3) / 5, -(0.05 * 3) / 5, (0.05 * 3) / 3, -(0.05 * 3) / 5, -(0.05 * 3) / 5, 0.0, (0.05 * 3) / 3, 0.0, 0.0],
    # 3096: c1's own closing row.
    [0.0, 0.0, -(0.05 * 2) / 5, -(0.05 * 2) / 5, -(0.05 * 2) / 5, (0.05 * 2) / 2, -(0.05 * 2) / 5, -(0.05 * 2) / 5, 0.0, (0.05 * 2) / 2, 0.0, 0.0],
    # 3264: c2 closed at row 3192.
    [0.0, 0.0, 0.0, -(0.05 * 2) / 4, -(0.05 * 2) / 4, (0.05 * 2) / 2, -(0.05 * 2) / 4, -(0.05 * 2) / 4, 0.0, (0.05 * 2) / 2, 0.0, 0.0],
    # 3432: c3 to c7 and c9 beat BTC, c8 moved as it and none lagged: one side is empty.
    [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    # 3648 and 3816: c1, c2 and c3 are gone, and the list holds seven.
    [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
]  # fmt: skip


def _cut(panel: Panel, hours: int) -> Panel:
    """`panel` with every hourly array cut to its first `hours` rows."""
    return panel._replace(**{name: getattr(panel, name)[:hours] for name in _HOURLY})


def _weights(panel: Panel, given: dict[str, np.ndarray] | None = None) -> dict[int, list[float]]:
    """The rule's row of weights by decision row of `panel`, read from `given`, the panel's own `inputs` by default, with
    every warning an error."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        at = m2_sign.decisions(panel)
        weights = m2_sign.rule(m2_sign.column(panel))(m2_sign.inputs(panel) if given is None else given, at)
    assert weights.shape == (len(at), len(panel.contracts))
    assert np.isfinite(weights).all()
    return dict(zip(at.tolist(), weights.tolist(), strict=True))


def test_the_decisions_are_days_1_8_15_22_at_midnight():
    rows = m2_sign.decisions(hand())
    assert rows.dtype == np.int64
    assert rows.tolist() == _DECISIONS

    cut = _cut(hand(), 3817)
    assert len(cut.usd) - 1 == _DECISIONS[-1]
    assert m2_sign.decisions(cut).tolist() == _DECISIONS[:17]
    assert m2_sign.decisions(_cut(hand(), 3818)).tolist() == _DECISIONS

    real = m2_sign.decisions(flat_panel(days=914, hour0=REAL_HOUR0))
    assert (len(real), int(real[0]), int(real[-1])) == (116, 768, 21_696)
    assert not (real % 24).any()
    assert (int(np.diff(real).min()), int(np.diff(real).max())) == (168, 240)


def test_a_panel_without_a_month_start_is_refused():
    with pytest.raises(Refusal, match="no month start"):
        m2_sign.decisions(flat_panel(days=10))


def test_the_three_arrays_by_hand():
    given = m2_sign.inputs(hand())
    assert sorted(given) == ["close", "listed", "standing"]
    assert {name: array.shape for name, array in given.items()} == dict.fromkeys(given, (3984, 12))
    assert given["close"].dtype == np.float64
    assert given["listed"].dtype == np.bool_
    assert given["standing"].dtype == np.bool_

    close = given["close"]
    assert close[1822:1824, 3].tolist() == [110.0, 130.0]
    assert close[1990:1992, 2].tolist() == [140.0, 140.0]
    assert np.isnan(close[:744, 9]).all()
    assert close[744, 9] == 100.0

    def members(row: int) -> list[int]:
        return np.flatnonzero(given["listed"][row]).tolist()

    assert not given["listed"][:743].any()
    assert members(743) == members(1486) == [0, 1, 2, 3, 4, 5, 6, 7, 8, 10]
    assert members(1487) == members(2182) == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    assert members(2183) == members(2926) == [1, 2, 3, 4, 6, 7, 8, 9, 10]
    assert members(2927) == members(3646) == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    assert members(3647) == members(3983) == [4, 5, 6, 7, 8, 9, 10]

    standing = given["standing"]
    assert standing[3094:3096, 1].tolist() == [True, False]
    assert standing[3190:3192, 2].tolist() == [True, False]
    assert standing[3646:3648, 3].tolist() == [True, False]
    assert standing[:, [0, 4, 5, 6, 7, 8, 9, 10, 11]].all()


def test_the_weights_by_hand():
    weights = _weights(hand())
    assert list(weights) == _DECISIONS
    assert len(HAND_WEIGHTS) == 18
    for row, typed in zip(_DECISIONS, HAND_WEIGHTS, strict=True):
        assert weights[row] == typed, row


def test_a_close_of_zero_or_below_is_no_close():
    panel = hand()
    for close in (panel.trade_close, panel.mark_close):
        close[1487, 6], close[1655, 6] = 0.0, -5.0
    weights = _weights(panel)
    newer = [0.0, (0.05 * 1) / 5, (0.05 * 1) / 5, (0.05 * 1) / 5, (0.05 * 1) / 5, (0.05 * 1) / 5, 0.0, -(0.05 * 1) / 1, 0.0, 0.0, 0.0, 0.0]  # fmt: skip
    assert weights[1488] == newer
    assert weights[1656] == newer
    assert weights[1824] == HAND_WEIGHTS[_DECISIONS.index(1824)]
    # Row 1487 is c6's older close at 2928, and c6 is still one of the ten listed there.
    listed = m2_sign.inputs(panel)["listed"][2927]
    assert listed[6] and listed.sum() == 10
    assert weights[2928] == [0.0, (0.05 * 3) / 3, -(0.05 * 3) / 4, -(0.05 * 3) / 4, -(0.05 * 3) / 4, (0.05 * 3) / 3, 0.0, -(0.05 * 3) / 4, 0.0, (0.05 * 3) / 3, 0.0, 0.0]  # fmt: skip


def test_a_panel_without_the_yardstick_is_refused():
    panel = hand()
    assert m2_sign.column(panel) == 10
    renamed = tuple("PF_XBUUSD" if name == "PF_XBTUSD" else name for name in panel.contracts)
    with pytest.raises(Refusal, match="no PF_XBTUSD"):
        m2_sign.column(panel._replace(contracts=renamed))


def test_the_yardsticks_closes_are_read_off_the_list():
    panel = hand()
    given = m2_sign.inputs(panel)
    lengths = given["listed"].sum(axis=1)
    given["listed"][:, 11] = given["listed"][:, 10]
    given["listed"][:, 10] = False
    assert given["listed"].sum(axis=1).tolist() == lengths.tolist()
    weights = _weights(panel, given)
    for row in (1488, 1656, 1824, 1992):
        assert weights[row] == [0.0, (0.05 * 2) / 6, (0.05 * 2) / 6, (0.05 * 2) / 6, (0.05 * 2) / 6, (0.05 * 2) / 6, -(0.05 * 2) / 2, -(0.05 * 2) / 2, 0.0, 0.0, 0.0, (0.05 * 2) / 6], row  # fmt: skip


def _a_row_later(plain: perp_book.Rule, name: str) -> perp_book.Rule:
    """`plain` on arrays whose `name` is laid a row early, so that it reads that array at row `a` where `plain` reads `a - 1`."""

    def copy(given: Mapping[str, np.ndarray], at: np.ndarray) -> np.ndarray:
        x = given[name]
        return plain({**given, name: np.vstack([x[1:], x[-1:]])}, at)

    return copy


def test_the_rule_passes_the_gate_with_every_decision_probed():
    panel = walks(0, coins=11)
    plain = m2_sign.rule(m2_sign.column(panel))
    got = m2_sign.book(panel, plain)
    at, given = m2_sign.decisions(panel), m2_sign.inputs(panel)
    assert len(at) == 116
    assert got.at.tolist() == at.tolist()
    assert got.weights.shape == (116, 12)
    assert np.array_equal(got.weights, plain(given, at))
    assert np.array_equal(got.listed, given["listed"][at - 1])
    assert isinstance(got.result, perp_book.Result)


@pytest.mark.parametrize("name", ["close", "listed", "standing"])
def test_a_copy_that_reads_a_row_too_far_is_caught(name):
    panel = walks(0, coins=11)
    copy = _a_row_later(m2_sign.rule(m2_sign.column(panel)), name)
    with pytest.raises(perp_book.LookAhead, match="the rule reads row"):
        m2_sign.book(panel, copy)


def test_a_copy_that_reads_ahead_at_one_decision_is_caught_by_the_entry():
    panel = walks(0, coins=11)
    plain = m2_sign.rule(m2_sign.column(panel))
    ahead = _a_row_later(plain, "close")

    def copy(given: Mapping[str, np.ndarray], at: np.ndarray) -> np.ndarray:
        weights = plain(given, at)
        weights[6] = ahead(given, at)[6]
        return weights

    at, given = m2_sign.decisions(panel), m2_sign.inputs(panel)
    assert 6 not in np.unique(np.linspace(115, 0, 24).round().astype(int))
    assert plain(given, at)[6].any()
    perp_book.simulate(panel, copy, given, at)
    with pytest.raises(perp_book.LookAhead, match=f"to decide at row {int(at[6])}:"):
        m2_sign.book(panel, copy)


@pytest.mark.parametrize("cut", [2928, 3096, 3647])
def test_nothing_at_or_after_a_cut_moves_what_was_set_before_it(cut):
    p = hand()
    q = redrawn(p, cut, 7)
    at = m2_sign.decisions(p)

    moved = q.closed != p.closed
    assert moved.any()
    assert (p.closed[moved] > cut).all()
    late = at[at >= cut]
    assert not np.array_equal(perp_list.listed(q, late), perp_list.listed(p, late))

    before, after = m2_sign.inputs(p), m2_sign.inputs(q)
    for name in ("close", "listed", "standing"):
        assert np.array_equal(before[name][:cut], after[name][:cut], equal_nan=True), name
    weights = m2_sign.rule(m2_sign.column(p))
    early = at <= cut
    assert np.array_equal(weights(before, at)[early], weights(after, at)[early], equal_nan=True)
    assert weights(before, at).tolist() == HAND_WEIGHTS
