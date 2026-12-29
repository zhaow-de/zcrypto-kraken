from __future__ import annotations

import warnings
from collections.abc import Mapping

import numpy as np
import pytest

from cli.alpha import m2_sign, perp_book, perp_lines, perp_list
from cli.alpha.perp_list import Panel, Refusal
from cli.registry.record import validate_metrics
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


def _made(panel: Panel) -> m2_sign.Book:
    return m2_sign.book(panel, m2_sign.rule(m2_sign.column(panel)))


def _near(got: float, want: float) -> bool:
    return abs(got - want) <= 1e-12


def _leaves(value):
    if isinstance(value, dict):
        for inner in value.values():
            yield from _leaves(inner)
    else:
        yield value


def test_the_lines_are_the_recipes():
    panel = walks(0, coins=11)
    made = _made(panel)
    result = made.result
    net = perp_book.daily(perp_book.net(result, fee=5e-4), panel.hour0)
    stressed = perp_book.daily(perp_book.net(result, fee=5e-4, stress=1.5), panel.hour0)
    days = np.datetime64(panel.hour0 // 24, "D") + np.arange(len(net))
    market = perp_lines.market_days(perp_book.fills(panel)[:, panel.contracts.index("PF_XBTUSD")], panel.hour0)
    cut = 768 // 24
    net, stressed, days, market = net[cut:], stressed[cut:], days[cut:], market[cut:]
    plain = perp_lines.read(net, stressed, days, market)
    under = perp_lines.read(stressed, stressed, days, market)

    got = m2_sign.lines(panel, result)
    assert got == (plain, under)
    assert got[0].t != got[1].t

    metrics = m2_sign.read(panel)
    assert {name: metrics[name] for name in perp_lines.Lines._fields} == {**plain._asdict(), "ahead": int(plain.ahead)}
    assert metrics["under_stress"] == {**under._asdict(), "ahead": int(under.ahead)}
    assert metrics["parts"] == m2_sign.parts(panel, made.result)
    assert metrics["traded"] == m2_sign.traded(panel, made.result)
    assert metrics["decisions"] == m2_sign.counts(made.listed, made.weights)


def test_a_planted_pattern_is_found():
    metrics = m2_sign.read(walks(0, 3.0))
    assert metrics["t"] > perp_lines.T_MARK
    assert metrics["ahead"] == 1
    assert m2_sign.verdict(metrics) == "park"


@pytest.mark.parametrize("seed", range(5))
def test_a_null_reads_near_zero(seed):
    panel = walks(seed)
    made = _made(panel)
    assert abs(perp_lines.t_stats(perp_book.daily(made.result.price, panel.hour0).sum(axis=1))[1]) < 3
    metrics = m2_sign.read(panel)
    assert metrics["net"] < metrics["parts"]["window"]["price"]
    assert metrics["under_stress"]["net"] < metrics["net"]


def test_the_figures_by_hand():
    panel = hand()
    made = _made(panel)
    assert made.weights.tolist() == HAND_WEIGHTS
    assert made.listed.sum(axis=1).tolist() == [10] * 8 + [9] * 4 + [10] * 4 + [7] * 2

    result = made.result
    hourly = result.traded.sum(axis=1)
    rows = [1488, 2184, 2928, 3096, 3192, 3264, 3432]
    assert np.flatnonzero(hourly).tolist() == rows
    for row, typed in zip(rows, [0.2, 0.168, 0.3, 0.1, 0.02, 0.02, 0.225], strict=True):
        assert _near(hourly[row], typed), row
    assert np.isnan(panel.cost10[2184]).all()
    assert np.isfinite(np.delete(panel.cost10, 2184, axis=0)).all()
    assert _near(result.traded[3096, 1], 0.05)
    assert np.flatnonzero(result.traded[3192]).tolist() == [2]
    assert _near(hourly.sum(), 1.033)

    paid = {"price": -0.017, "fee": 5e-4 * 1.033, "crossing": 0.001588, "funding": 0.0004548}
    nothing = dict.fromkeys(paid, 0.0)
    parts = m2_sign.parts(panel, result)
    typed_parts = {"window": paid, "2023": nothing, "2024": paid, "2025": nothing, "2026": nothing}
    assert set(parts) == set(typed_parts)
    for span, typed in typed_parts.items():
        assert set(parts[span]) == {"price", "fee", "crossing", "funding"}, span
        for name, value in typed.items():
            assert _near(parts[span][name], value), (span, name)

    traded = m2_sign.traded(panel, result)
    assert set(traded) == {"per_year", "unrecorded_share"}
    assert _near(traded["per_year"], 1.033 / (135 / 365))  # the 166 days less the first 31
    assert _near(traded["unrecorded_share"], 0.168 / 1.033)

    counts = m2_sign.counts(made.listed, made.weights)
    assert set(counts) == {"count", "short_list", "one_sided", "n_long_mean", "n_short_mean", "gross_mean"}
    assert (counts["count"], counts["short_list"], counts["one_sided"]) == (18, 6, 5)
    assert [type(counts[name]) for name in ("count", "short_list", "one_sided")] == [int, int, int]
    assert _near(counts["n_long_mean"], 27 / 7)
    assert _near(counts["n_short_mean"], 22 / 7)
    assert _near(counts["gross_mean"], 1.5 / 7)


def test_the_parts_sum_to_the_net_and_fall_in_their_years():
    panel = walks(0)
    made = _made(panel)
    metrics = m2_sign.read(panel)
    parts = metrics["parts"]
    window = parts["window"]
    assert _near(window["price"] - window["fee"] - window["crossing"] - window["funding"], metrics["net"])
    stressed = window["price"] - 1.5 * (window["fee"] + window["crossing"]) - window["funding"]
    assert _near(stressed, metrics["under_stress"]["net"])
    for name in ("price", "fee", "crossing", "funding"):
        assert _near(sum(parts[year][name] for year in ("2023", "2024", "2025", "2026")), window[name]), name
    assert _near(parts["2024"]["price"], made.result.price[2232:11016].sum())


def test_each_arm_from_typed_metrics():
    assert m2_sign.verdict({"ahead": 1}) == "park"
    assert m2_sign.verdict({"ahead": 0}) == "reject"


@pytest.mark.parametrize("drift", [3.0, 0.0])
def test_every_leaf_is_a_finite_builtin_number(drift):
    panel = walks(0, drift)
    metrics = m2_sign.read(panel)
    assert len(m2_sign.KEYS) == 16
    assert set(metrics) == m2_sign.KEYS
    validate_metrics(metrics, "metrics")
    assert {type(leaf) for leaf in _leaves(metrics)} <= {int, float}
    assert m2_sign.read(panel) == metrics


def _five(held: Mapping) -> int:
    return int(
        held["t"] >= 2.0
        and held["stressed"] > 0.0
        and held["worst_year"] > 0.0
        and held["without_best"] > 0.0
        and held["without_market"] > 0.0
    )


def test_ahead_is_one_exactly_where_the_five_conditions_hold(monkeypatch):
    planted, null = m2_sign.read(walks(0, 3.0)), m2_sign.read(walks(0))
    for metrics in (planted, null):
        for held in (metrics, metrics["under_stress"]):
            assert type(held["ahead"]) is int
            assert held["ahead"] == _five(held)
    assert (planted["ahead"], null["ahead"]) == (1, 0)
    assert m2_sign.verdict(planted) == "park"
    assert m2_sign.verdict(null) == "reject"

    # In both the two `Lines` agree on `ahead`; a typed pair that does not parts the top level's from `under_stress`'s.
    up = perp_lines.Lines(3.0, 0.11, 0.12, 0.13, 0.14, 0.15, 0.16, 0.17, 0.18, 0.19, 0.2, True)
    down = perp_lines.Lines(1.0, 0.21, 0.22, 0.23, 0.24, 0.25, 0.26, 0.27, 0.28, 0.29, 0.3, False)
    assert all(one != other for one, other in zip(up, down, strict=True))
    panel = walks(0)
    for first, second, ahead, arm in ((up, down, (1, 0), "park"), (down, up, (0, 1), "reject")):
        monkeypatch.setattr(m2_sign, "lines", lambda panel, result, pair=(first, second): pair)
        metrics = m2_sign.read(panel)
        assert set(metrics) == m2_sign.KEYS
        assert {name: metrics[name] for name in perp_lines.Lines._fields} == {**first._asdict(), "ahead": ahead[0]}
        assert metrics["under_stress"] == {**second._asdict(), "ahead": ahead[1]}
        assert (type(metrics["ahead"]), type(metrics["under_stress"]["ahead"])) == (int, int)
        assert m2_sign.verdict(metrics) == arm


def test_a_book_that_never_holds_is_refused(monkeypatch):
    panel = walks(0, coins=8)
    assert m2_sign.inputs(panel)["listed"][m2_sign.decisions(panel) - 1].sum(axis=1).tolist() == [9] * 116
    for figure in ("parts", "traded", "counts"):
        reason = f"read computed `{figure}` before the lines refused the book"
        monkeypatch.setattr(m2_sign, figure, lambda *args, reason=reason: pytest.fail(reason))
    with pytest.raises(Refusal, match="a series that varies"), warnings.catch_warnings():
        warnings.simplefilter("error")
        m2_sign.read(panel)
