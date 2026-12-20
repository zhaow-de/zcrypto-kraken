"""Synthetic cases of the helpers other books call in cli/portfolio/record43_book.py: one A2 arm, offsets held at any
cadence, and sleeve weights over any window and sleeve count. They live apart from tests/test_record43_book.py, whose
`pytestmark` gates every case on the canonical data set.
"""

import math
import random
import statistics

import pytest

from cli.alpha import A1Config, A2Config, a1_book_returns, a2_book_returns
from cli.portfolio.record43_book import (
    A2_ARMS,
    A2_LOOKBACK,
    ASSETS,
    COST_PER_SIDE,
    PPY_4H,
    QA_BUILDER_TOLERANCE,
    a1_offset_books,
    a2_arm_book,
    build_a2_sleeve,
    held_offset_books,
    position_turnover,
    sleeve_weights,
)
from cli.validation import sharpe

# Any cost but COST_PER_SIDE: there `build_a2_sleeve` asserts each arm against its registered Sharpe.
COST = 0.004


def _walk(n_bars: int, *, seed: int, drift: float, vol: float) -> dict[str, list[float | None]]:
    rng = random.Random(seed)
    prices: dict[str, list[float | None]] = {}
    for i, asset in enumerate(ASSETS):
        price, series = 10.0 * (i + 1), []
        for _ in range(n_bars):
            series.append(price)
            price *= math.exp(rng.gauss(drift, vol))
        prices[asset] = series
    return prices


@pytest.fixture(scope="module")
def h4_walk() -> dict[str, list[float | None]]:
    return _walk(600, seed=43, drift=0.002, vol=0.02)


@pytest.fixture(scope="module")
def daily_walk() -> dict[str, list[float | None]]:
    return _walk(400, seed=34, drift=0.003, vol=0.04)


def test_one_arm_books_gross_is_a2s_zero_fee_book_and_its_net_charges_its_turnover(h4_walk):
    lookbacks, target_vol = (20, 50, 100), 0.12
    n = len(h4_walk["BTC"]) - 1
    config = A2Config(
        lookbacks=lookbacks,
        short="off",
        target_vol=target_vol,
        vol_lookback=A2_LOOKBACK,
        basket_lookback=A2_LOOKBACK,
        periods_per_year=PPY_4H,
    )
    out = a2_book_returns(h4_walk, config=config)

    book = a2_arm_book(h4_walk, lookbacks=lookbacks, target_vol=target_vol, cost_per_side=COST)

    assert book.positions == out["asset_positions"]
    assert book.gross == out["net_returns"]
    turnover = position_turnover(book.positions, n)
    expected = [book.gross[k] - turnover[k] * COST for k in range(n)]
    assert book.net == pytest.approx(expected, abs=QA_BUILDER_TOLERANCE)
    # The walk trades, so a net charged any other cost parts from this one.
    assert any(abs(net - gross) > 1e3 * QA_BUILDER_TOLERANCE for net, gross in zip(book.net, book.gross))


def test_build_a2_sleeve_is_the_mean_of_its_arms_books(h4_walk):
    assert COST != COST_PER_SIDE
    n = len(h4_walk["BTC"]) - 1
    books = {
        (lookbacks, target_vol): a2_arm_book(h4_walk, lookbacks=lookbacks, target_vol=target_vol, cost_per_side=COST)
        for lookbacks, target_vol in A2_ARMS
    }
    # The arms part, so a sleeve read off one arm alone is no mean of three.
    arms = list(books.values())
    assert all(arms[i].positions != arms[j].positions for i in range(3) for j in range(i))

    sleeve, arm_sharpes = build_a2_sleeve(h4_walk, cost_per_side=COST)

    assert sleeve == {a: [statistics.mean(book.positions[a][k] for book in arms) for k in range(n)] for a in ASSETS}
    assert arm_sharpes == {arm: sharpe(book.net, periods_per_year=PPY_4H) for arm, book in books.items()}


def _held(positions: dict[str, list[float]], rows: list[list[int]]) -> list[dict[str, list[float]]]:
    """The books whose bar k holds bar `row[k]`'s position, one book per row."""
    return [{a: [positions[a][j] for j in row] for a in ASSETS} for row in rows]


def test_held_offsets_hold_bar_0_before_their_offset_and_each_block_start_after():
    # Every asset holds a different value at every bar, so a held book shows which bar it holds.
    positions = {a: [i + k / 100 for k in range(16)] for i, a in enumerate(ASSETS)}
    at_3 = [
        [0, 0, 0, 3, 3, 3, 6, 6],
        [0, 1, 1, 1, 4, 4, 4, 7],
        [0, 0, 2, 2, 2, 5, 5, 5],
    ]
    at_7 = [
        [0, 0, 0, 0, 0, 0, 0, 7, 7, 7, 7, 7, 7, 7, 14, 14],
        [0, 1, 1, 1, 1, 1, 1, 1, 8, 8, 8, 8, 8, 8, 8, 15],
        [0, 0, 2, 2, 2, 2, 2, 2, 2, 9, 9, 9, 9, 9, 9, 9],
        [0, 0, 0, 3, 3, 3, 3, 3, 3, 3, 10, 10, 10, 10, 10, 10],
        [0, 0, 0, 0, 4, 4, 4, 4, 4, 4, 4, 11, 11, 11, 11, 11],
        [0, 0, 0, 0, 0, 5, 5, 5, 5, 5, 5, 5, 12, 12, 12, 12],
        [0, 0, 0, 0, 0, 0, 6, 6, 6, 6, 6, 6, 6, 13, 13, 13],
    ]

    assert held_offset_books(positions, 8, cadence=3) == _held(positions, at_3)
    assert held_offset_books(positions, 16, cadence=7) == _held(positions, at_7)


def test_a1_offset_books_hold_at_cadence_7(daily_walk):
    n = len(daily_walk["BTC"]) - 1
    config = A1Config(base="equal_risk_basket", regime="ensemble", short="off", target_vol=0.12)
    positions = a1_book_returns(daily_walk, daily_walk["BTC"], config=config)["asset_positions"]

    books = a1_offset_books(daily_walk)

    assert books == held_offset_books(positions, n, cadence=7)
    # The positions move inside a week, so the seven offsets hold seven different books.
    assert all(books[o] != books[p] for o in range(7) for p in range(o))


def test_sleeve_weights_split_equally_over_two_sleeves_through_the_window_and_on_a_flat_one():
    window, n = 30, 140
    quiet = [0.01 if k % 2 == 0 else -0.01 for k in range(n)]
    loud = [0.03 if k % 2 == 0 else -0.03 for k in range(n)]
    # The quiet sleeve is flat at zero over bars 40-69 and the loud one at a constant over bars 100-129, so the windows
    # of bar 70 and bar 130 each hold one flat sleeve.
    quiet[40:70] = [0.0] * 30
    loud[100:130] = [0.002] * 30

    weights, warmup_bars, zero_vol_bars = sleeve_weights([quiet, loud], window=window)

    assert (warmup_bars, zero_vol_bars) == (window, 2)
    assert weights[:window] == [(0.5, 0.5)] * window
    assert weights[70] == (0.5, 0.5)
    assert weights[130] == (0.5, 0.5)
    # Past the window the weights are live: 1/0.01 : 1/0.03.
    assert weights[window] == pytest.approx((0.75, 0.25), rel=1e-9)
