from __future__ import annotations

import math
import os
import re
import subprocess
import sys
from itertools import pairwise
from pathlib import Path
from statistics import fmean, pstdev

import numpy as np
import pytest

from cli.alpha import coin_ranking as cr

_PAGE = Path(__file__).parents[1] / "docs/reference/derivations/coin-ranking-checks.md"
_STANDS = 1_000_000  # the closing day of a contract that never closes


def _same(a, b, atol=1e-12):
    np.testing.assert_allclose(a, b, rtol=0, atol=atol)


def _flat_bars(days: int, pairs: int) -> cr.Bars:
    one = np.ones((days, pairs))
    return cr.bars_of(one, one, one, one, 1e6 * one)


def _without_bars(bars: cr.Bars, missing: np.ndarray) -> cr.Bars:
    return bars._replace(traded=bars.traded & ~missing)


def _moving_bars(seed: int, missing: np.ndarray) -> tuple[cr.Bars, np.ndarray, np.ndarray]:
    """Made-up bars but on the days `missing` marks, and the closes and the traded USD they are made from."""
    draw = np.random.default_rng(seed)
    close = 50 * np.exp(np.cumsum(0.03 * draw.standard_t(4, missing.shape), axis=0))
    open_ = close * np.exp(draw.normal(0, 0.01, close.shape))
    high, low = np.maximum(open_, close) * 1.01, np.minimum(open_, close) / np.exp(draw.exponential(0.01, close.shape))
    usd = np.exp(draw.normal(13, 1, close.shape))
    for x in (open_, high, low, close, usd):
        x[missing] = math.nan
    return cr.bars_of(open_, high, low, close, usd), close, usd


def _panel(days: int, contracts: int, **given) -> cr.Panel:
    """Every contract on every line of both lists, on the pair of its own column, unless `given` says otherwise."""
    whole = {
        "bars": _flat_bars(days, contracts),
        "usd": np.full((days, contracts), 1e6),
        "teaches": np.ones(contracts, bool),
        "pair": np.arange(contracts),
        "opened": np.zeros(contracts, int),
        "closed": np.full(contracts, _STANDS),
        "mark": 1.0 + np.arange(days)[:, None] * np.ones(contracts),
        "cost": np.full((24 * days, contracts), 10.0),
        "funding": np.zeros((24 * days, contracts)),
    }
    return cr.Panel(**(whole | given))


def test_the_24_inputs_of_a_series_worked_out_by_hand():
    # Closes 0, 0.02, 0.01, 0.03, 0.02, ...: day 2k stands at 0.01k and day 2k + 1 at 0.01k + 0.02, so today, day 60, at 0.30.
    # The last 20 changes stand 0.015 either side of their mean, 0.005.
    close = np.concatenate([[0.0], np.cumsum(np.tile([0.02, -0.01], 30))])
    volume = np.repeat([1.0, 2.0], [57, 4])
    upper, lower = np.full(61, 0.5), np.full(61, 0.7)
    upper[60], lower[60] = 0.03, 0.006
    two = (np.stack([x, x], -1) for x in (close, volume, upper, lower))
    got = cr.model_inputs(cr.Bars(*two, np.ones((61, 2), bool)), np.array([True, False]), 61)
    s, e = 0.015, math.e
    moved = np.array([0.02, 0.01] * 8 + [0.02 * e, 0.01 * e] * 2)
    by_hand = [
        *(-0.01 / s, 0.0, 0.01 / (s * 5**0.5), 0.05 / (s * 10**0.5), 0.1 / (s * 20**0.5), 0.3 / (s * 60**0.5)),
        *(0.04 / 0.05, 0.09 / 0.10, 0.29 / 0.30),
        *(1.0, 0.14 / s),
        *(0.000216**0.5 / s, s),
        *(3.25**2 / (665 * 0.017), 0.5),
        *(1.0, 1.8 - 65 / 61, 0.4),
        *(0.015 / (0.0045 * 0.95) ** 0.5, 0.16 / (0.017 * 3.2) ** 0.5),
        *(moved.std() / moved.mean(), 18.0),
        *(0.03 / s, 0.006 / s),
    ]
    assert got.shape == (61, 2, 24)
    _same(got[60, 0], by_hand, 1e-6)
    assert np.isnan(got[:60]).all() and np.isnan(got[:, 1]).all()


def test_the_24_inputs_of_drawn_series_are_those_of_a_second_writing_by_the_day():
    draw = np.random.default_rng(24)
    closes, volumes = np.cumsum(draw.normal(0, 0.03, (61, 200)), axis=0), draw.normal(13, 1, (61, 200))
    uppers, lowers = draw.exponential(0.01, (2, 61, 200))
    got = cr.model_inputs(cr.Bars(closes, volumes, uppers, lowers, np.ones((61, 200), bool)), np.ones(200, bool), 61)[60]

    def agree(a: list[float], b: list[float]) -> float:
        a, b = [x - fmean(a) for x in a], [x - fmean(b) for x in b]
        return math.sumprod(a, b) / math.sqrt(math.sumprod(a, a) * math.sumprod(b, b))

    for j in range(200):
        c, v = closes[:, j].tolist(), volumes[:, j].tolist()
        up, more = ([0.0, *(b - a for a, b in pairwise(x))] for x in (c, v))  # day 0 has no change and stands in no slice below
        s = pstdev(up[41:])
        moved = [abs(up[day]) * math.exp(v[day]) for day in range(41, 61)]
        want = [
            *((c[60] - c[60 - k]) / s / math.sqrt(k) for k in (1, 3, 5, 10, 20, 60)),
            *((c[60] - min(c[k:])) / (max(c[k:]) - min(c[k:])) for k in (51, 41, 1)),
            *((c[60] - fmean(c[k:])) / s for k in (51, 1)),
            *(pstdev(up[56:]) / pstdev(up[1:]), s),
            *(agree(c[41:], list(range(20))) ** 2, sum(x > 0 for x in up[41:]) / 20),
            *(sum(more[41:]) / sum(map(abs, more[41:])), fmean(v[56:]) - fmean(v), pstdev(v[41:])),
            *(agree(up[41:], more[41:]), agree(c[41:], v[41:])),
            *(pstdev(moved) / fmean(moved), c.index(max(c[41:])) - 41),
            *(uppers[60, j] / s, lowers[60, j] / s),
        ]
        _same(got[j], want, 1e-5)  # what the small constants move stays under it


def test_a_coin_is_ranked_from_its_61st_day_on_and_only_on_a_day_with_a_bar():
    missing = np.zeros((70, 3), bool)
    missing[:5, 1] = missing[66, 1] = missing[:, 2] = True
    can = cr.rankable(_without_bars(_flat_bars(70, 3), missing))
    assert [np.flatnonzero(can[:, j]).tolist() for j in range(3)] == [list(range(60, 70)), [65, 67, 68, 69], []]


def test_a_missing_bar_carries_the_close_with_no_volume_and_the_wicks_run_from_the_body():
    nan = math.nan
    open_, high, low, close, usd = (
        np.array(x)[:, None]
        for x in ([nan, 1, nan, 8], [nan, 5, nan, 12], [nan, 0.25, nan, 0.8], [nan, 2, nan, 4], [nan, 20, nan, 40])
    )
    bars = cr.bars_of(open_, high, low, close, usd)
    _same(np.exp(bars.close[:, 0]), [nan, 2, 2, 4])
    _same(np.expm1(bars.volume[:, 0]), [0, 20, 0, 40])
    _same(np.exp(bars.upper[[1, 3], 0]), [5 / 2, 12 / 8])
    _same(np.exp(bars.lower[[1, 3], 0]), [1 / 0.25, 4 / 0.8])
    assert bars.traded[:, 0].tolist() == [False, True, False, True]


def test_equal_values_rank_in_column_order_over_the_members_alone():
    x = np.array([3.0, 1.0, math.nan, 1.0])
    _same(cr.scaled_ranks(x, np.array([True, True, False, True])), [1.5**0.5, -(1.5**0.5), 0, 0])
    _same(cr.scaled_ranks(x, np.array([False, True, False, False])), [0, 0, 0, 0])
    places = np.empty(64)
    places[::2], places[1::2] = np.arange(32), np.arange(32, 64)
    _same(cr.scaled_ranks(np.tile([0.0, 1.0], 32), np.ones(64, bool)), (places - 31.5) / np.sqrt((64**2 - 1) / 12))


def test_a_lesson_is_the_five_day_return_less_the_lists_mean_over_the_spread_cut_at_8():
    # The third coin's last close stands at nine times its first and has no bar on the fifth day.
    grows = np.linspace(1.0, np.array([1.10, 1.12, 9.0, 1.50, 5.0]), 6)
    grows[4:, 2] = 9.0, math.nan
    bars = cr.bars_of(grows, grows, grows, grows, np.where(np.isnan(grows), math.nan, 1e6))
    s = np.array([0.02, 0.03, 0.02, 0.03, 0.02])
    inputs = np.random.default_rng(0).normal(size=(1, 5, 24))
    inputs[0, :, 12] = s
    inputs[0, :, 0] = 0.3, 0.1, 0.4, 0.2, 0.25
    listed = np.zeros((6, 5), bool)
    listed[0, :4] = True
    ranked, target = cr.lessons(inputs, bars, listed)
    # 0.24 is the mean of 0.10, 0.12 and 0.50; the fourth, 0.26 above it, is 8.7 of its spreads up.
    _same(target, [[-0.14 / 0.02, -0.12 / 0.03, math.nan, 8.0, math.nan]])
    _same(ranked[0, :, 0], np.array([0.5, -1.5, 1.5, -0.5, 0]) / 1.25**0.5)
    # A day without a bar starts no return, though it carries a close: of seven days, the second coin lacks day 1.
    missing = np.zeros((7, 2), bool)
    missing[1, 1] = True
    there = np.isfinite(cr.moves_ahead(_without_bars(_flat_bars(7, 2), missing)))
    assert there.tolist() == [[True, True], [True, False]] + [[False, False]] * 5


def _ranks_at_unit_spread(values: np.ndarray) -> np.ndarray:
    place = np.empty(len(values))
    for at, j in enumerate(sorted(range(len(values)), key=lambda j: values[j])):
        place[j] = at
    return (place - place.mean()) / place.std()


def test_a_day_is_forecast_from_the_bar_before_it_by_a_fit_that_ends_five_days_earlier():
    days, pairs, last = 140, 12, 135
    missing = np.zeros((days, pairs), bool)
    missing[70:80, 5] = True
    bars, close, _ = _moving_bars(180, missing)
    learning, futures = np.zeros((days, pairs), bool), np.zeros((days, 7), bool)
    learning[:, :10] = True
    futures[100:, :6] = True
    pair = np.array([11, 3, 7, 0, 10, 5, 1])
    got = cr.forecasts(bars, learning, futures, pair, learn_from=65, fits=[100, 120], last=last)
    assert got.shape == (last + 1, 7)
    assert np.isnan(got[:100]).all() and np.isnan(got[:, 6]).all() and np.isfinite(got[100:, :6]).all()

    inputs = cr.model_inputs(bars, np.ones(pairs, bool), days)
    # The bits of a pair's inputs do not hang on which pairs stand beside it.
    for j in range(pairs):
        assert np.array_equal(cr.model_inputs(bars, np.arange(pairs) == j, days)[:, j], inputs[:, j], equal_nan=True)

    def weights(end: int) -> np.ndarray:
        """Of the lessons of day 65 to the day before `end`."""
        x, y = [], []
        for day in range(65, end):
            coins = [j for j in range(10) if not math.isnan(close[day, j])]
            ranks = np.stack([_ranks_at_unit_spread(inputs[day, coins, k]) for k in range(24)], -1)
            ahead = close[day + 5, coins] / close[day, coins] - 1
            there = ~np.isnan(ahead)
            x.append(ranks[there])
            y.append(np.clip((ahead[there] - ahead[there].mean()) / inputs[day, coins, 12][there], -8, 8))
        x, y = np.concatenate(x), np.concatenate(y)
        return np.linalg.inv(x.T @ x + 0.1 * len(x) * np.eye(24)) @ x.T @ (y - y.mean())

    for day, end in ((100, 95), (119, 95), (120, 115), (130, 115)):
        seen = np.stack([_ranks_at_unit_spread(inputs[day - 1, pair[:6], k]) for k in range(24)], -1)
        _same(got[day, :6], seen @ weights(end), 1e-9)


def test_the_futures_list_holds_what_stands_on_every_line_and_drops_what_misses_one():
    # The window is days 10 to 99. On days 9 and 100 the first has no bar and no cost, so a window moved by a day drops it, and the
    # second and the fourth have every one, so a wider window lists them.
    at_the_lines, days_80, dear, hours_719, opened_late, closed_at_start, closed_after, opened_before, unrecorded = range(9)
    missing = np.zeros((130, 9), bool)
    missing[40:49, at_the_lines] = missing[[9, 100], at_the_lines] = missing[40:50, days_80] = True
    cost = np.full((24 * 130, 9), 10.0)
    hours = slice(24 * 10, 24 * 100)
    cost[:, at_the_lines] = math.nan
    cost[hours, at_the_lines] = np.repeat([20.0, math.nan, 90.0], [400, 1440, 320])
    cost[hours, dear] = 20.01
    cost[hours, hours_719] = np.repeat([math.nan, 10.0], [1441, 719])
    cost[:, unrecorded] = math.nan
    opened, closed = np.zeros(9, int), np.full(9, _STANDS)
    opened[opened_late], opened[opened_before] = 100, 99
    closed[closed_at_start], closed[closed_after] = 100, 101
    # The pairs stand in the reverse order of the contracts.
    bars = _without_bars(_flat_bars(130, 9), missing[:, ::-1])
    panel = _panel(130, 9, bars=bars, pair=np.arange(9)[::-1], cost=cost, opened=opened, closed=closed)
    assert np.flatnonzero(cr.futures_list(100, panel)).tolist() == [at_the_lines, closed_after, opened_before]


def test_the_learning_list_holds_81_days_at_a_median_of_100_000_usd_and_no_name_left_out():
    at_both_lines, days_80, thin, named, plain = range(5)
    usd = np.full((130, 5), 1e6)
    usd[10:100, at_both_lines] = np.repeat([1_000.0, math.nan, 100_000.0], [40, 9, 41])
    usd[[9, 100], at_both_lines] = math.nan  # so a window moved by a day holds 80 of its days
    usd[40:50, days_80] = math.nan
    usd[10:100, thin] = 99_999.0
    bars = _without_bars(_flat_bars(130, 5), np.isnan(usd))
    panel = _panel(130, 5, bars=bars, usd=usd, teaches=np.arange(5) != named)
    assert np.flatnonzero(cr.learning_list(100, panel)).tolist() == [at_both_lines, plain]
    left_out = _PAGE.read_text(encoding="utf-8").split("## The names left out of the learning list")[1]
    assert cr.NOT_COINS == set(re.findall(r"`([^`]+)`", left_out)) and len(cr.NOT_COINS) == 61


def test_a_list_stands_for_its_quarter_to_a_closing_day_and_the_plan_buys_its_highest_forecasts_and_shorts_the_lowest():
    pair = np.array([4, 7, 1, 8, 0, 5, 2, 9, 3, 6])
    missing = np.zeros((200, 10), bool)
    missing[110:, pair[2]] = True  # ten bars in the 90 days before the second quarter
    missing[155, pair[4]] = True
    cost = np.full((24 * 200, 10), 10.0)
    cost[24 * 120, 0] = cost[24 * 121 + 1, 0] = 41.0
    opened, closed = np.zeros(10, int), np.full(10, _STANDS)
    closed[1], opened[9] = 130, 100  # the last one's first list is that of the second quarter
    bars, _, usd = _moving_bars(221, missing)
    panel = _panel(200, 10, bars=bars, usd=usd, pair=pair, cost=cost, opened=opened, closed=closed)
    learning, futures = cr.lists(panel, [100, 190], 100)
    assert learning.shape == futures.shape == (200, 10)
    trades = [range(100, 200)] * 10
    trades[1], trades[2], trades[9] = range(100, 130), range(100, 190), range(190, 200)
    for j in range(10):
        assert np.flatnonzero(learning[:, pair[j]]).tolist() == list(range(100, 190 if j == 2 else 200))
        assert np.flatnonzero(futures[:, j]).tolist() == list(trades[j])
    later, none_yet = cr.lists(panel, [100, 190], 190)
    assert np.array_equal(later, learning) and np.flatnonzero(none_yet.any(-1)).tolist() == list(range(190, 200))

    # A trade is permitted by the cost of the hour before its own: dear at 00:00 on day 120, and at 01:00 on day 121.
    plan = cr.plan(panel, quarters=[100, 190], learn_from=105, fits=[125, 150], first=100, last=192)
    assert {len(x) for x in plan} == {193}
    assert np.array_equal(plan.learning, learning[:193]) and np.array_equal(plan.futures, futures[:193])
    assert np.flatnonzero(~plan.allowed[:, 0]).tolist() == [120]
    assert np.flatnonzero(~plan.allowed[:, 1]).tolist() == list(range(130, 193))

    _same(plan.forecast, cr.forecasts(bars, learning[:193], futures[:193], pair, learn_from=105, fits=[125, 150], last=192))
    assert np.isnan(plan.forecast[:125]).all() and not plan.target[:125].any()
    # The contract whose pair has no bar on day 155 is neither forecast nor wanted on 156, and on the days beside it is forecast.
    assert np.isnan(plan.forecast[156, 4]) and plan.target[156, 4] == 0 and np.isfinite(plan.forecast[[155, 157], 4]).all()
    for day in range(125, 193):
        ranked = [j for j in range(10) if day in trades[j] and not missing[day - 1, pair[j]]]
        assert np.flatnonzero(np.isfinite(plan.forecast[day])).tolist() == ranked
        lowest_first = sorted(ranked, key=lambda j: plan.forecast[day, j])
        picked = 1 if 130 <= day < 190 else 2  # a fifth of the seven ranked, on day 156 of six, and else of eight
        want = np.zeros(10)
        want[lowest_first[:picked]], want[lowest_first[-picked:]] = -1 / picked, 1 / picked
        _same(plan.target[day], want)


@pytest.mark.parametrize(("ranked", "picked"), [(1, 0), (2, 1), (7, 1), (8, 2), (12, 2), (13, 3)])
def test_a_fifth_is_the_rounded_count_of_the_ranked_coins_and_at_least_one(ranked, picked):
    forecast = np.full((1, 20), math.nan)
    forecast[0, :ranked] = np.arange(ranked)
    forecast[0, 19] = 99.0  # off the list
    want = np.zeros(20)
    if picked:
        want[:picked], want[ranked - picked : ranked] = -1 / picked, 1 / picked
    _same(cr.target_weights(forecast, np.arange(20)[None] != 19), want[None])


def test_equal_forecasts_go_by_name_on_either_side():
    forecast = np.array([[5, 1, 5, 1, 3, 3, 2, math.nan, 9]])
    listed = np.array([[True] * 8 + [False]])
    _same(cr.target_weights(forecast, listed), [[1, -1, 0, 0, 0, 0, 0, 0, 0]])


def test_a_coin_is_traded_only_at_a_known_cost_and_a_price_that_moved():
    nan = math.nan
    #                at 40, above, unrecorded, no price, same price, closed, back after a gap
    mark = np.array([[1, 1, 1, 1, 1, 1, nan], [2, 2, 2, nan, 1, 2, 2]])
    cost = np.array([[10.0] * 7, [40, 40.01, nan, 10, 10, 10, 10]])
    gone = np.array([[False] * 7, [False] * 5 + [True, False]])
    may = cr.may_trade(mark, cost, gone)
    assert may.tolist() == [[True] * 6 + [False], [True] + [False] * 5 + [True]]


def _book(target, *, allowed=None, gone=None, move=None, funding=None, crossing=None) -> cr.Book:
    """At 0.7 a side, so that a sleeve holds 0.1 of NAV."""
    target = np.array(target, float)
    nothing, every = np.zeros(target.shape), np.ones(target.shape, bool)
    return cr.book(
        target,
        every if allowed is None else allowed,
        ~every if gone is None else gone,
        nothing if move is None else move,
        nothing if funding is None else funding,
        nothing if crossing is None else crossing,
        side=0.7,
    )


def test_a_sleeve_drifts_with_its_price_and_everything_is_closed_on_the_last_day():
    b = _book(
        [[1, -1, 0], [0, 0, 1]],
        allowed=np.array([[True, True, True], [True, False, True]]),
        move=np.array([[0.5, 0.5, 0.5], [0.10, -0.20, 0.0]]),
        funding=np.array([[0.5, 0.5, 0.5], [0.01, 0.02, 0.0]]),
        crossing=np.array([[0.001, 0.002, 0.003], [0.004, 0.005, 0.006]]),
    )
    _same(b.price, [np.zeros((2, 3)), [[0.01, 0, 0], [0, 0.02, 0]]])
    _same(b.funding, [np.zeros((2, 3)), [[0.001, 0, 0], [0, -0.002, 0]]])
    _same(b.traded, [[[0.1, 0, 0], [0, 0.1, 0]], [[0.11, 0, 0], [0, 0.08, 0]]])
    _same(b.crossing, [[[1e-4, 0, 0], [0, 2e-4, 0]], [[4.4e-4, 0, 0], [0, 4e-4, 0]]])


def test_a_coin_blocked_at_its_turn_stays_as_it_drifted_until_the_next():
    target, move, allowed = np.zeros((17, 1)), np.zeros((17, 1)), np.ones((17, 1), bool)
    target[0], allowed[7], move[3], move[9] = 1.0, False, 1.0, 0.5
    traded = _book(target, move=move, allowed=allowed).traded
    want = np.zeros((17, 2, 1))
    want[0, 0], want[14, 0] = 0.1, 0.1 * 2 * 1.5
    _same(traded, want)


def test_a_blocked_coin_keeps_its_rank_and_the_next_one_does_not_take_its_place():
    target = cr.target_weights(np.array([[4.0, 3, 2, 1], [4, 3, 2, 1]]), np.ones((2, 4), bool))
    traded = _book(target, allowed=np.array([[False, True, True, True]] * 2)).traded
    _same(traded[0], [[0, 0, 0, 0], [0, 0, 0, 0.1]])


def test_a_contract_removed_while_held_is_closed_at_its_last_price_and_the_dear_cost():
    target, move, gone = np.zeros((6, 2)), np.zeros((6, 2)), np.zeros((6, 2), bool)
    target[:2], move[2], gone[3:] = (1.0, -1.0), 0.5, True
    b = _book(target, move=move, gone=gone, allowed=~gone, crossing=cr.crossing_cost(np.full((6, 2), 10.0), gone))
    for k, sign in enumerate((1, -1)):
        _same(b.traded[:, k, k], [0.1, 0.1, 0, 0.3, 0, 0])
        _same(b.crossing[:, k, k], [1e-4, 1e-4, 0, 0.3 * 40e-4, 0, 0])
        _same(b.price[:, k, k], [0, 0, sign * 0.1, 0, 0, 0])


def test_a_missing_price_moves_nothing_and_its_return_books_the_whole_move():
    mark = np.array([math.nan, 2, math.nan, math.nan, 3, 1.5])[:, None]
    _same(cr.moves(mark)[:, 0], [0, 0, 0, 0, 0.5, -0.5])


def test_an_hour_without_a_recorded_cost_and_a_removed_contract_pay_40_bp():
    got = cr.crossing_cost(np.array([[10.0, math.nan, 10.0, 90.0]]), np.array([[False, False, True, False]]))
    _same(got, [[0.0010, 0.0040, 0.0040, 0.0090]])


def test_a_days_funding_is_the_24_hours_from_01_00_the_day_before():
    funding = np.zeros((24 * 5, 2))
    funding[[24, 25, 48, 49, 72, 73], 0] = 1, 10, 100, 1000, 10000, 100000
    funding[30, 1] = 7
    _same(cr.daily_funding(funding, 2, 3), [[110, 7], [11000, 0]])


def test_an_unknown_hour_takes_the_contracts_mean_over_its_quarter():
    funding = np.full((24 * 5, 2), math.nan)
    funding[[24, 30, 71], 0] = 1, 2, 6  # days 1 and 2, the first quarter
    funding[[72, 119], 0] = 10, 30  # days 3 and 4, the second
    given = funding.copy()
    got = cr.with_stand_in(funding, [1, 3])
    assert np.array_equal(funding, given, equal_nan=True)
    assert np.isnan(got[:24]).all()
    want = np.zeros((96, 2))
    want[:48, 0], want[48:, 0] = 3, 20
    want[[0, 6, 47, 48, 95], 0] = 1, 2, 6, 10, 30
    _same(got[24:], want)


def test_stress_raises_every_cost_and_a_coins_net_payment_and_no_receipt():
    price = np.array([[[0.10, 0.0], [0.0, 0.20]]])
    funding = np.array([[[0.03, 0.0], [-0.01, -0.04]]])
    traded = np.array([[[2.0, 0.0], [4.0, 10.0]]])
    crossing = np.array([[[0.002, 0.0], [0.001, 0.005]]])
    b = cr.Book(price, funding, traded, crossing)
    # 5 bp on 6 and on 10 traded, and 0.003 and 0.005 to cross: 0.006 and 0.010.
    _same(cr.net_by_coin(b), [[0.10 - 0.006 - 0.02, 0.20 - 0.010 + 0.04]])
    _same(cr.net_by_coin(b, stress=1.5), [[0.10 - 0.009 - 0.03, 0.20 - 0.015 + 0.04]])
    _same(cr.net_by_coin(b, receipts=False), [[0.10 - 0.006 - 0.02, 0.20 - 0.010]])


def test_the_test_value_is_the_mean_over_an_error_with_ten_days_of_carry_over():
    daily = np.random.default_rng(7).normal(0.1, 1.0, 40).cumsum() / 5
    e = daily - daily.mean()
    v = sum((1 - abs(i - j) / 11) * e[i] * e[j] for i in range(40) for j in range(40) if abs(i - j) <= 10)
    assert cr.t_value(daily) == pytest.approx(daily.mean() / (math.sqrt(v) / 40), rel=1e-12)


def test_the_lists_average_is_over_the_coins_listed_the_day_before_and_priced_on_both():
    move = np.array([[9.0] * 5, [0.1, 0.3, 5.0, 6.0, 7.0]])
    listed = np.array([[True, True, True, False, True], [True, False, True, True, True]])
    priced = np.array([[True, True, True, True, False], [True, True, False, True, True]])
    _same(cr.list_average(move, listed, priced), [0, 0.2])


def test_what_is_left_after_a_slope_a_year_and_a_slope_that_turns_with_the_market():
    market = np.random.default_rng(3).normal(0.0, 0.03, 300)
    years = np.repeat([2023, 2024, 2025], 100)
    daily = 0.5 + np.repeat([2.0, -1.0, 0.0], 100) * market
    rest, slopes = cr.without_market(daily, market, years)
    _same(rest, np.full(300, 0.5), 1e-9)
    _same(slopes, [2, -1, 0], 1e-9)
    past = np.array([sum(market[max(0, day - 20) : day]) for day in range(300)])
    turns = daily + 4 * past * market
    rest, slopes = cr.without_market(turns, market, years, turning=(20, 60))
    _same(rest, np.full(300, 0.5), 1e-9)
    _same(slopes, [2, -1, 0], 1e-9)
    assert np.abs(cr.without_market(turns, market, years)[0] - 0.5).max() > 0.01


def test_the_largest_fall_counts_from_the_start_at_zero():
    assert cr.largest_fall(np.array([-0.1, 0.3, -0.05, -0.1, 0.4])) == pytest.approx(0.15)
    assert cr.largest_fall(np.array([-0.1, 0.3])) == pytest.approx(0.1)


def test_a_years_loss_is_carried_to_later_years_and_never_back():
    daily = np.array([0.04, 0.06, -0.3, 0.1, 0.15, 0.2])
    years = np.array([2023, 2023, 2024, 2024, 2025, 2026])
    assert cr.tax(daily, years, 0.5) == pytest.approx(0.5 * (0.1 + 0.15))


def test_the_rank_correlation_is_of_a_days_forecast_with_the_five_days_from_the_bar_before_it():
    nan = math.nan
    close = np.ones((7, 5))
    close[5] = 1.1, 1.2, 1.3, 1.4, 1.5  # from the bar of day 0, the trade of day 1
    close[6] = 1.4, 1.3, 1.2, nan, 1.05  # from the bar of day 1, the trade of day 2
    bars = cr.bars_of(close, close, close, close, np.where(np.isnan(close), nan, 1e6))
    forecast = np.full((7, 5), nan)
    forecast[0] = forecast[3:] = 5, 4, 3, 2, 1
    forecast[1] = 1, 2, 3, 4, 5
    forecast[2] = 2, 3, 1, 9, nan  # the moves order the three 3, 2, 1
    pair = np.arange(5)
    assert cr.rank_correlation(forecast[:2], bars, pair, 1) == pytest.approx(1.0)
    assert cr.rank_correlation(forecast, bars, pair, 1) == pytest.approx(0.75)
    # The contracts in the reverse order of their pairs.
    assert cr.rank_correlation(forecast[:, ::-1], bars, pair[::-1], 2) == pytest.approx(0.5)


def test_a_fit_has_the_same_bits_at_every_thread_count():
    program = (
        "import hashlib; import numpy as np; from cli.alpha import coin_ranking as cr; g = np.random.default_rng(5);"
        "x = g.normal(size=(60_000, 24)); y = x[:, 3] + g.normal(size=60_000);"
        "print(hashlib.sha256(cr.ridge(x, y, 6_000.0).tobytes()).hexdigest())"
    )
    prints = {
        subprocess.run(
            [sys.executable, "-c", program],
            env=os.environ | {"OPENBLAS_NUM_THREADS": n},
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        for n in ("1", "8")
    }
    assert len(prints) == 1 and re.fullmatch(r"[0-9a-f]{64}\n", prints.pop())
