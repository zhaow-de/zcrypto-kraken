"""The live book's numbers, held without a dataset. The engine trades registry record 44 as cli/portfolio/crossfreq_system.py
builds it, and the frozen figures that hold it otherwise need data/ohlc-full, which CI does not have. A number moved here
is another book: it takes its own trial, never an edit of the expected value."""

import dataclasses
import math
import re
from datetime import datetime, timedelta

import pytest

from cli.portfolio import CrossfreqSystemConfig, build_crossfreq_system, build_crossfreq_system_fast, crossfreq_system

ASSETS = ("BTC", "ETH", "SOL")
N_DAYS = 420


def test_the_live_books_named_constants():
    constants = {name: value for name, value in vars(crossfreq_system).items() if re.fullmatch(r"_[A-Z][A-Z0-9_]*", name)}
    assert constants == {
        "_PPY_DAILY": 365,
        "_PPY_4H": 2190,
        "_B_BASKET_LOOKBACK": 30,
        "_B_GATE_WINDOW": 200,
        "_B_TARGET_VOL_ANNUAL": 0.10,
        "_B_VOL_LOOKBACK": 30,
        "_B_MAX_LEVERAGE": 1.0,
        "_A1_CADENCE": 7,
        "_A2_LOOKBACK": 180,
    }


def test_the_live_books_default_config():
    """The engine builds the book from the defaults, so a default is the live value."""
    assert dataclasses.asdict(CrossfreqSystemConfig()) == {
        "assets": ("ADA", "AVAX", "BTC", "DOGE", "DOT", "ETH", "LINK", "LTC", "SOL", "XRP"),
        "fee_per_side": 0.0040,
        "spread_per_side": 0.0020,
        "long_cap": 0.20,
        "short_cap": 0.10,
        "a2_arms": (((20, 50, 100), 0.12), ((60, 120, 240), 0.10), ((60, 120, 240), 0.12)),
        "governor": {
            "daily_loss_limit": 0.03,
            "daily_loss_multiplier": 0.5,
            "daily_loss_cooldown": 5,
            "ladder": ((0.075, 0.5), (0.11, 0.25), (0.15, 0.0)),
            "restart_after": 30,
        },
    }


def _grids():
    """Integer-seeded walks. The quiet and loud 60-day blocks run the vol targets both at and below full leverage, and the
    drift turns every 40 days so that each of the A1 trend windows decides some days: at 90 the 120-day one decided none."""
    start, n = datetime(2024, 1, 1), 6 * N_DAYS
    h4, state = {}, 20240101
    for asset in ASSETS:
        price, h4[asset] = 100.0, []
        for k in range(n):
            state = (1103515245 * state + 12345) % 2**31
            step = (state >> 16) % 2001 - 1000
            scale = 2 if (k // 360) % 2 else 24
            drift = 1200 if (k // 240) % 3 else -1600
            price *= 1 + (step * scale + drift) / 1_000_000
            h4[asset].append(price)
    daily = {asset: closes[5::6] for asset, closes in h4.items()}
    return daily, [start + timedelta(days=k) for k in range(N_DAYS)], h4, [start + timedelta(hours=4 * k) for k in range(n)]


@pytest.mark.parametrize("builder", [build_crossfreq_system_fast, build_crossfreq_system])
def test_the_live_books_positions_on_a_fixed_price_path(builder):
    """What the two cases above cannot name: the A1 sleeve's windows and vol target, the thirds and the leverage limits,
    written inside each builder's own code."""
    result = builder(*_grids(), config=CrossfreqSystemConfig(assets=ASSETS))
    books = {**result.sleeve_positions, "final": result.final_targets}
    totals = {name: math.fsum(math.fsum(series) for series in book.values()) for name, book in books.items()}
    assert totals == pytest.approx(
        {"B": 589.2407773696178, "A1": 654.5532176147779, "A2": 1107.1486563830179, "final": 544.9159329256761}, rel=1e-9
    )
