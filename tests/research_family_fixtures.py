"""What more than one research test file reads of the other families', imported from here as
`tests.research_family_fixtures`."""

from __future__ import annotations

import math
import statistics
from datetime import UTC, datetime, timedelta
from pathlib import Path

import polars as pl
import pytest

from cli.alpha import A2Config, a2_book_returns
from cli.alpha.a1 import _asset_returns, _inverse_vol_weights
from cli.alpha.b2 import net_of_cost
from cli.alpha.b3 import b3_book_returns
from cli.alpha.b4 import base_exposures, limit_factors
from cli.alpha.errors import AlphaError
from cli.backtest.errors import BacktestError
from cli.benchmark.errors import BenchmarkError
from cli.derivatives.funding import PERP_SYMBOLS
from cli.features.errors import FeatureError
from cli.ohlc.dataset import to_frame, write_parquet
from cli.portfolio.crossfreq_system import _ffill_btc
from cli.portfolio.errors import PortfolioError
from cli.research import subject_core, subjects, subjects_b3, subjects_s1
from cli.risk.errors import RiskError
from cli.validation import ValidationError
from tests.research_b2_fixtures import (
    _ARM_A_BAR_KEYS,
    _B1_BARS,
    _B1_START,
    _B2_ASSETS,
    _B2_FLAGS,
    _B2_FULL_ANCHORS,
    _B2_START,
    _b2_ohlc_rows,
    _recording,
)
from tests.research_fixtures import _EPOCH_2020, _rows, _write_series

_B4_LEGS = {"ETH/BTC": "ETH", "SOL/BTC": "SOL"}
# Spec 00144 D9's keys, typed from the spec, never read off a subject.
_B4_ENGAGEMENT_KEYS = frozenset(
    {
        "ratio_first_weight",
        "primary_returns",
        "ratio_held_per_year",
        "stamps_positions_differ",
        "positions_differ_per_year",
        "turnover_b",
        "turnover_b_per_year",
        "shortfall_stamps_per_year",
        "shortfall_mean_per_year",
        "carry_per_year",
        "limit_engaged_per_year",
        "arm_a_limit_engaged",
    }
)
_B4_METRIC_KEYS = _B4_ENGAGEMENT_KEYS | {
    "ann_sharpe_noc",
    "ann_sharpe_noc_decisive",
    "per_period_sharpe_4h",
    "arm_a_ann_sharpe_noc",
    "arm_a_ann_sharpe_noc_decisive",
    "benchmark_ann_sharpe_noc",
    "benchmark_ann_sharpe_noc_decisive",
    "dsr_corrected",
    "dsr_pass",
    "spa_pass",
    "spa_p_full",
    "cost_stress_pass",
    "worst_slice_relative_pass",
    "passes",
    "decisive_start",
    "n_resamples",
    "arm_a_passes",
    "spa_p_decisive_b30_s42",
    "spa_p_decisive_b30_s7",
    "spa_p_decisive_b30_s1234",
    "spa_p_decisive_b102_s42",
    "spa_p_decisive_b102_s7",
    "spa_p_decisive_b102_s1234",
    "head_to_head_mean_outperf_full",
    "head_to_head_spa_p_full",
    "head_to_head_mean_outperf_primary",
    "head_to_head_spa_p_primary",
    "no_borrow_head_to_head_mean_outperf_primary",
    "no_borrow_head_to_head_spa_p_primary",
    "no_borrow_ann_sharpe_noc",
    "max_drawdown",
    "arm_a_max_drawdown",
    "max_drawdown_per_year",
    "arm_a_max_drawdown_per_year",
    "turnover_a",
    "turnover_a_per_year",
}
_B4_PREFLIGHT_KEYS = _B2_FULL_ANCHORS | _ARM_A_BAR_KEYS | _B4_ENGAGEMENT_KEYS
# The fixture's ETH/BTC misses this union stamp and holds a bar at a stamp 2 hours past the next, which no EUR asset has;
# SOL/BTC lists at bar `_B4_SOL_FROM`.
_B4_ETH_MISSES = 700
_B4_SOL_FROM = 300


def _b4_dataset(tmp_path: Path, *, start: datetime = _B2_START) -> Path:
    """`_b2_dataset`'s ten 4h series and the two ratio legs, each its base's prices over BTC's."""
    root = tmp_path / "data"
    rows = {asset: _b2_ohlc_rows(i * 0.7, start, False) for i, asset in enumerate(_B2_ASSETS)}
    for asset, asset_rows in rows.items():
        write_parquet(to_frame(asset_rows), root / "ohlc-test" / f"{asset}/EUR/240.parquet")
    for leg, first in (("ETH/BTC", 0), ("SOL/BTC", _B4_SOL_FROM)):
        ratio = [
            [row[0], *(f"{float(x) / float(q)}" for x, q in zip(row[1:6], btc[1:6])), *row[6:]]
            for row, btc in zip(rows[_B4_LEGS[leg]], rows["BTC"])
        ][first:]
        if leg == "ETH/BTC":
            off_grid = [ratio[_B4_ETH_MISSES + 1][0] + 2 * 3600, "1e6", "1e6", "1e6", "1e6", "1e6", "10", 3]
            ratio = [
                *ratio[:_B4_ETH_MISSES],
                *ratio[_B4_ETH_MISSES + 1 : _B4_ETH_MISSES + 2],
                off_grid,
                *ratio[_B4_ETH_MISSES + 2 :],
            ]
        write_parquet(to_frame(ratio), root / "ohlc-test" / f"{leg}/240.parquet")
    return root


def _b4_own_books(h4_ts: list[datetime], h4_prices: dict, ratios: dict) -> dict:
    """The books of the reads, built here, never through the subject's halves."""
    n = len(h4_ts) - 1
    fed = _ffill_btc(h4_prices)
    priced = fed | ratios
    configs = [
        A2Config(lookbacks=lb, short="off", target_vol=tv, vol_lookback=180, basket_lookback=180, periods_per_year=2190)
        for lb, tv in (((20, 50, 100), 0.12), ((60, 120, 240), 0.10), ((60, 120, 240), 0.12))
    ]

    def ensemble(prices):
        books = [a2_book_returns(prices, config=c)["asset_positions"] for c in configs]
        return {i: [statistics.mean(book[i][k] for book in books) for k in range(n)] for i in prices}

    legs = {leg: (base, "BTC") for leg, base in _B4_LEGS.items()}

    def limited(positions):
        factors, engaged = limit_factors(base_exposures(positions, legs))
        return {i: [p * f for p, f in zip(v, factors)] for i, v in positions.items()}, engaged

    raw_a, raw_b = ensemble(fed), ensemble(priced)
    covered = [
        1.0
        if raw_b["ETH/BTC"][k] + raw_b["SOL/BTC"][k] == 0
        else min(1.0, raw_b["BTC"][k] / (raw_b["ETH/BTC"][k] + raw_b["SOL/BTC"][k]))
        for k in range(n)
    ]
    weights = _inverse_vol_weights(priced, lookback=180)
    btc = fed["BTC"]
    return {
        "limited_a": limited(raw_a),
        "limited_b": limited(raw_b),
        "no_borrow": limited(raw_b | {leg: [p * c for p, c in zip(raw_b[leg], covered)] for leg in _B4_LEGS})[0],
        "first": {leg: next((k for k, w in enumerate(weights) if leg in w), n) for leg in _B4_LEGS},
        "returns": {a: _asset_returns(fed[a]) for a in h4_prices}
        | {
            leg: [None if r[k] is None or r[k + 1] is None else (r[k + 1] / r[k] - 1) * (btc[k + 1] / btc[k]) for k in range(n)]
            for leg, r in ratios.items()
        },
    }


def _b4_built_inputs(n: int = 1_400) -> subject_core._B4Inputs:
    """Books made by hand over `n` return indices — three assets and both legs, arm B short of BTC wherever the legs
    outweigh its BTC, a missing return on each leg, each limit engaged at a stamp of its own — for the metrics alone."""
    h4_ts = [datetime(2016, 6, 1, tzinfo=UTC) + timedelta(hours=4 * k) for k in range(n + 1)]
    first = {"ETH/BTC": 200, "SOL/BTC": 600}

    def wave(k: int, phase: float, depth: float) -> float:
        return depth * (1 + math.sin(k / 11 + phase)) / 2

    arm_a = {a: [wave(k, i, 0.2) for k in range(n)] for i, a in enumerate(("BTC", "ETH", "SOL"))}
    arm_b = {a: [0.9 * p for p in v] for a, v in arm_a.items()}
    arm_b |= {leg: [0.0 if k < first[leg] else wave(k, 3 + i, 0.15) for k in range(n)] for i, leg in enumerate(first)}
    no_borrow = arm_b | {leg: [0.5 * p for p in arm_b[leg]] for leg in first}
    returns = {i: [0.01 * math.sin(k / (3 + j) + j) for k in range(n)] for j, i in enumerate(arm_b)}
    for leg in first:
        returns[leg][first[leg] + 7] = None
    engaged_a = {limit: [False] * n for limit in ("gross", "net", "margin")}
    engaged_b = {limit: [k == 900 + j for k in range(n)] for j, limit in enumerate(("gross", "net", "margin"))}
    h4_prices = {"BTC": [100.0 + k for k in range(n + 1)]}
    close = [t + timedelta(hours=4) for t in h4_ts[:-1]]
    return subject_core._B4Inputs(h4_ts, h4_prices, close, returns, first, arm_a, arm_b, no_borrow, engaged_a, engaged_b)


def _no_close_column(path: Path) -> None:
    pl.read_parquet(path).drop("close").write_parquet(path)


# Spec 00145 D6's keys, typed from the spec, never read off the subject.
_B4_LEG_SPEC_KEYS = frozenset(
    {
        "head_to_head_mean_outperf_primary",
        "head_to_head_spa_p_primary",
        "head_to_head_mean_outperf_full",
        "head_to_head_spa_p_full",
        "mean_outperf_per_year",
        "ann_sharpe_noc_primary",
        "ann_sharpe_noc_full",
        "max_drawdown_primary",
        "max_drawdown_full",
        "arm_a_ann_sharpe_noc_primary",
        "arm_a_ann_sharpe_noc_full",
        "arm_a_max_drawdown_primary",
        "arm_a_max_drawdown_full",
        "context_head_to_head_mean_outperf",
        "context_head_to_head_spa_p",
        "context_carry_by_leg",
        "context_turnover_by_leg",
        "first_weight",
        "primary_returns",
        "held_per_year",
        "positions_differ_per_year",
        "turnover",
        "shortfall_stamps_per_year",
        "shortfall_mean_per_year",
        "carry_per_year",
        "limit_engaged",
        "turnover_a",
        "turnover_b",
        "mean_block",
        "seed",
        "n_resamples",
    }
)


def _b4_leg_short_reads(n: int = 480) -> tuple[list[datetime], dict, dict]:
    """`_b4_short_reads`' union with BTC's drift taken out, so that each leg alone outweighs the book's BTC at some
    stamps."""
    h4_ts = [datetime(2017, 1, 1, tzinfo=UTC) + timedelta(hours=4 * k) for k in range(n)]
    shapes = {"BTC": (100.0, 1.0, 0.05, 7.0, 0.0), "ETH": (50.0, 1.002, 0.06, 5.0, 1.0), "SOL": (20.0, 1.0005, 0.08, 9.0, 2.0)}
    h4_prices = {
        a: [level * growth**k * (1 + depth * math.sin(k / period + phase)) for k in range(n)]
        for a, (level, growth, depth, period, phase) in shapes.items()
    }
    ratios = {leg: [p / q for p, q in zip(h4_prices[base], h4_prices["BTC"])] for leg, base in _B4_LEGS.items()}
    ratios["ETH/BTC"][400] = None
    ratios["SOL/BTC"][:150] = [None] * 150
    h4_prices["BTC"][300] = None
    return h4_ts, h4_prices, ratios


def _b4_own_leg_books(h4_ts: list[datetime], h4_prices: dict, ratios: dict) -> dict:
    """Each leg alone beside the reads' EUR assets, built here, never through the reading's halves."""
    n = len(h4_ts) - 1
    fed = _ffill_btc(h4_prices)
    configs = [
        A2Config(lookbacks=lb, short="off", target_vol=tv, vol_lookback=180, basket_lookback=180, periods_per_year=2190)
        for lb, tv in (((20, 50, 100), 0.12), ((60, 120, 240), 0.10), ((60, 120, 240), 0.12))
    ]
    legs = {leg: (base, "BTC") for leg, base in _B4_LEGS.items()}

    def limited(positions):
        factors, engaged = limit_factors(base_exposures(positions, legs))
        return {i: [p * f for p, f in zip(v, factors)] for i, v in positions.items()}, engaged

    own = {}
    for leg in _B4_LEGS:
        priced = fed | {leg: ratios[leg]}
        books = [a2_book_returns(priced, config=c)["asset_positions"] for c in configs]
        raw = {i: [statistics.mean(book[i][k] for book in books) for k in range(n)] for i in priced}
        covered = [1.0 if raw[leg][k] == 0 else min(1.0, max(0.0, raw["BTC"][k]) / raw[leg][k]) for k in range(n)]
        weights = _inverse_vol_weights(priced, lookback=180)
        own[leg] = {
            "first": next((k for k, w in enumerate(weights) if leg in w), n),
            "carried": limited(raw),
            "no_borrow": limited(raw | {leg: [p * c for p, c in zip(raw[leg], covered)]}),
        }
    return own


# Spec 00146 D9's keys, typed from the spec as record 58's and their changes, never read off a subject.
_B4_SOL_ENGAGEMENT_KEYS = _B4_ENGAGEMENT_KEYS | {"unseen_returns", "shortfall_max"}
_B4_SOL_METRIC_KEYS = (
    (
        _B4_METRIC_KEYS
        - {"no_borrow_head_to_head_mean_outperf_primary", "no_borrow_head_to_head_spa_p_primary", "no_borrow_ann_sharpe_noc"}
    )
    | _B4_SOL_ENGAGEMENT_KEYS
    | {"head_to_head_mean_outperf_unseen", "head_to_head_spa_p_unseen"}
)
_B4_SOL_PREFLIGHT_KEYS = (
    _B4_PREFLIGHT_KEYS
    | _B4_SOL_ENGAGEMENT_KEYS
    | {"arm_a_ann_sharpe_noc_seen", "arm_a_ann_sharpe_noc_decisive_seen", "arm_a_max_drawdown_seen"}
)
# `_b4_sol_dataset`'s bars: 2025's last closes come after the frozen benchmark's gate opens, `record44_legs.BENCH_GATE_WINDOW`
# bars in, and 54 return indices close after the last close reading 6 read.
_B4_SOL_START = datetime(2025, 5, 15, tzinfo=UTC)
_B4_SOL_BARS = 1_980


def _b4_sol_dataset(tmp_path: Path) -> Path:
    """The ten 4h series from `_B4_SOL_START` and SOL/BTC, SOL's prices over BTC's from bar `_B4_SOL_FROM`."""
    root = tmp_path / "data"
    start = int(_B4_SOL_START.timestamp())
    rows = {a: _rows(_B4_SOL_BARS, phase=i * 0.7, start=start, step=4 * 3600) for i, a in enumerate(_B2_ASSETS)}
    for asset, asset_rows in rows.items():
        write_parquet(to_frame(asset_rows), root / "ohlc-test" / f"{asset}/EUR/240.parquet")
    ratio = [
        [row[0], *(f"{float(x) / float(q)}" for x, q in zip(row[1:6], btc[1:6])), *row[6:]]
        for row, btc in zip(rows["SOL"], rows["BTC"])
    ]
    write_parquet(to_frame(ratio[_B4_SOL_FROM:]), root / "ohlc-test" / "SOL/BTC/240.parquet")
    return root


_B3_NO_VERDICT = (
    "instrument finding: arm A fails the bar this window sets, or the tilt moves no position at any stamp; no verdict, the "
    "trial unspent"
)
_B3_ARMS = ("20-50-100@0.12", "60-120-240@0.1", "60-120-240@0.12")
# Spec 00147 D8's keys, typed from the spec, never read off a subject.
_B3_ENGAGEMENT_KEYS = frozenset(
    {
        "tilt_first_engaged",
        "primary_returns",
        "stamps_positions_differ",
        "positions_differ_per_year",
        "tilted_per_year",
        "ranked_assets_histogram",
        "ranked_assets_mean",
        "turnover_b",
        "turnover_b_per_year",
        "limit_engaged_per_year",
        "arm_a_limit_engaged",
    }
)
_B3_METRIC_KEYS = _B3_ENGAGEMENT_KEYS | {
    "ann_sharpe_noc",
    "ann_sharpe_noc_decisive",
    "per_period_sharpe_4h",
    "arm_a_ann_sharpe_noc",
    "arm_a_ann_sharpe_noc_decisive",
    "benchmark_ann_sharpe_noc",
    "benchmark_ann_sharpe_noc_decisive",
    "dsr_corrected",
    "dsr_pass",
    "spa_pass",
    "spa_p_full",
    "cost_stress_pass",
    "worst_slice_relative_pass",
    "passes",
    "decisive_start",
    "n_resamples",
    "arm_a_passes",
    "spa_p_decisive_b30_s42",
    "spa_p_decisive_b30_s7",
    "spa_p_decisive_b30_s1234",
    "spa_p_decisive_b102_s42",
    "spa_p_decisive_b102_s7",
    "spa_p_decisive_b102_s1234",
    "head_to_head_mean_outperf_full",
    "head_to_head_spa_p_full",
    "head_to_head_mean_outperf_primary",
    "head_to_head_spa_p_primary",
    "max_drawdown",
    "arm_a_max_drawdown",
    "max_drawdown_per_year",
    "arm_a_max_drawdown_per_year",
    "turnover_a",
    "turnover_a_per_year",
}
_B3_PREFLIGHT_KEYS = _B2_FULL_ANCHORS | _ARM_A_BAR_KEYS | _B3_ENGAGEMENT_KEYS


def _b3_own_books(h4_ts: list[datetime], h4_prices: dict, *, score_lookback: int = 180) -> dict:
    """The books of the reads, built here through `a2_book_returns`, `b3_book_returns` and the limits, never through the
    subject's halves."""
    n = len(h4_ts) - 1
    fed = _ffill_btc(h4_prices)
    configs = [
        A2Config(lookbacks=lb, short="off", target_vol=tv, vol_lookback=180, basket_lookback=180, periods_per_year=2190)
        for lb, tv in (((20, 50, 100), 0.12), ((60, 120, 240), 0.10), ((60, 120, 240), 0.12))
    ]

    def mean(books):
        return {i: [statistics.mean(book[i][k] for book in books) for k in range(n)] for i in fed}

    def limited(positions):
        factors, engaged = limit_factors(dict(positions))
        return {i: [p * f for p, f in zip(v, factors)] for i, v in positions.items()}, engaged

    tilted = [b3_book_returns(fed, config=c, score_lookback=score_lookback, strength=0.5, floor=8) for c in configs]
    return {
        "limited_a": limited(mean([a2_book_returns(fed, config=c)["asset_positions"] for c in configs])),
        "limited_b": limited(mean([book["asset_positions"] for book in tilted])),
        "ranked": dict(zip(_B3_ARMS, (book["ranked"] for book in tilted), strict=True)),
        "tilted": dict(zip(_B3_ARMS, (book["tilted"] for book in tilted), strict=True)),
        "returns": {a: _asset_returns(fed[a]) for a in h4_prices},
    }


def _b3_short_reads(n: int = 480) -> tuple[list[datetime], dict]:
    """A 480-stamp union of the ten assets, BTC missing one stamp, DOT listing at 120, SOL at 250 and AVAX at 330: the
    basket holds exactly 7 from return index 180 to 299, 8 from 300 to 429 and 9 after it, so arm A holds untilted
    positions from 181 and the tilt first moves one at 300."""
    h4_ts = [datetime(2017, 1, 1, tzinfo=UTC) + timedelta(hours=4 * k) for k in range(n)]
    h4_prices = {
        a: [
            10.0 * (i + 1) * (1 + 0.0004 * (i % 4 + 1)) ** k * (1 + (0.04 + 0.01 * (i % 5)) * math.sin(k / (5 + i) + 0.7 * i))
            for k in range(n)
        ]
        for i, a in enumerate(_B2_ASSETS)
    }
    h4_prices["BTC"][300] = None
    h4_prices["DOT"][:120] = [None] * 120
    h4_prices["SOL"][:250] = [None] * 250
    h4_prices["AVAX"][:330] = [None] * 330
    return h4_ts, h4_prices


def _b3_built_inputs(n: int = 1_400) -> subjects_b3._B3Inputs:
    """Books made by hand over `n` return indices — three assets, arm B moving ETH down from index 200, SOL from 300 and BTC
    up from 400, each limit engaged at a stamp of its own, each arm's basket sizes and tilted closes a pattern of its own —
    for the metrics alone."""
    h4_ts = [datetime(2016, 6, 1, tzinfo=UTC) + timedelta(hours=4 * k) for k in range(n + 1)]

    def wave(k: int, phase: float, depth: float) -> float:
        return depth * (1 + math.sin(k / 11 + phase)) / 2

    arm_a = {a: [wave(k, i, 0.2) for k in range(n)] for i, a in enumerate(("BTC", "ETH", "SOL"))}
    moved = {"ETH": (200, lambda k: 0.8), "SOL": (300, lambda k: 1 + 0.3 * math.sin(k / 7)), "BTC": (400, lambda k: 1.1)}
    arm_b = {a: [p if k < moved[a][0] else p * moved[a][1](k) for k, p in enumerate(v)] for a, v in arm_a.items()}
    returns = {a: [0.01 * math.sin(k / (3 + j) + j) for k in range(n)] for j, a in enumerate(arm_a)}
    returns["ETH"][207] = None
    engaged_a = {limit: [False] * n for limit in ("gross", "net", "margin")}
    engaged_b = {limit: [k == 900 + j for k in range(n)] for j, limit in enumerate(("gross", "net", "margin"))}
    ranked = {arm: [(k * (j + 1)) % 4 for k in range(n)] for j, arm in enumerate(_B3_ARMS)}
    tilted = {arm: [2 * ((k + j) % 2) for k in range(n)] for j, arm in enumerate(_B3_ARMS)}
    h4_prices = {"BTC": [100.0 + k for k in range(n + 1)]}
    close = [t + timedelta(hours=4) for t in h4_ts[:-1]]
    return subjects_b3._B3Inputs(h4_ts, h4_prices, close, returns, arm_a, arm_b, engaged_a, engaged_b, ranked, tilted)


def _b3_own_net(inputs: subjects_b3._B3Inputs, positions: dict, stress: float) -> list[float]:
    """Net of each asset's turnover at 0.006 a side times `stress`: a long-only book borrows nothing."""
    return net_of_cost(positions, {i: inputs.returns[i] for i in positions}, cost_per_side=stress * 0.006)


# Spec 00149 D9's keys added to trial 1's, typed from the spec, never read off a subject.
_B3_OVERLAY_ENGAGEMENT_KEYS = frozenset(
    {
        "short_state_per_year",
        "overlay_per_year",
        "overlay_first_engaged",
        "shortfall_stamps_per_year",
        "shortfall_mean_per_year",
        "shortfall_max",
        "carry_per_year",
    }
)
_B3_OVERLAY_TWIN_KEYS = frozenset(
    {"no_borrow_ann_sharpe_noc", "no_borrow_head_to_head_mean_outperf_primary", "no_borrow_head_to_head_spa_p_primary"}
)


_B1_UNREADABLE_HISTORIES = [
    pytest.param(datetime(2020, 1, 1, tzinfo=UTC), 1_300, "it holds 1299 return indices", id="short-of-the-decisive-window"),
    pytest.param(
        datetime(2015, 1, 1, tzinfo=UTC),
        _B1_BARS,
        "0 of its return indices open at or after 2016-01-01T00:00Z",
        id="before-2016",
    ),
    pytest.param(
        datetime(2026, 1, 1, tzinfo=UTC), _B1_BARS, "none of its return indices closes in a calendar year", id="all-in-2026"
    ),
]


# BTC's two 4h buckets with no hourly bar: the first inside the stamps arm A weights, the second past the from-2016 cut.
_B1_HOURLY_RV_BTC_GAPS = (400, 1_500)


def _b1_hourly_rv_dataset(tmp_path: Path, *, start: datetime = _B1_START, bars: int = _B1_BARS) -> Path:
    """The ten hourly series and the 4h series aggregated from their present rows, so each 4h close is its bucket's last
    present hourly close. Each asset's closes bounce by a size of their own, which lifts its hourly realized variance against
    its 4h variance by its own amount; every other asset misses single hours and BTC two whole 4h buckets, which the union
    keeps and `_ffill_btc` fills."""
    root = tmp_path / "data"
    for i, asset in enumerate(_B2_ASSETS):
        hourly = []
        for k, row in enumerate(_rows(bars * 4, phase=i * 0.7, start=int(start.timestamp()), step=3600)):
            if (k // 4 in _B1_HOURLY_RV_BTC_GAPS) if asset == "BTC" else (k % (89 + 2 * i) == 5):
                continue
            hourly.append([*row[:4], f"{float(row[4]) * (1 + 0.002 * (i + 1) * (-1) ** k)}", *row[5:]])
        write_parquet(to_frame(hourly), root / "ohlc-test" / f"{asset}/EUR/60.parquet")
        write_parquet(to_frame(_h4_bars(hourly)), root / "ohlc-test" / f"{asset}/EUR/240.parquet")
    return root


def _h4_bars(hourly: list[list]) -> list[list]:
    """Each 4h bucket's bar from its present hourly rows: the first open, their high and low, the last close."""
    buckets: dict[int, list[list]] = {}
    for row in hourly:
        buckets.setdefault(row[0] // 14_400 * 14_400, []).append(row)
    return [
        [
            ts,
            rows[0][1],
            f"{max(float(r[2]) for r in rows)}",
            f"{min(float(r[3]) for r in rows)}",
            rows[-1][4],
            rows[-1][5],
            f"{sum(float(r[6]) for r in rows)}",
            sum(r[7] for r in rows),
        ]
        for ts, rows in buckets.items()
    ]


# BTC's two missing 4h bars: the first among BTC's first 180 bars, where every entry is accepted, the second past them.
_B1_VOLUME_BTC_GAPS = (100, 1_500)


def _b1_volume_dataset(tmp_path: Path, *, start: datetime = _B1_START, bars: int = _B1_BARS) -> Path:
    """Each bar's volume moves on a phase of its own asset's, so the gate rejects entries past the warm-up."""
    root = tmp_path / "data"
    for i, asset in enumerate(_B2_ASSETS):
        rows = [
            [*row[:6], f"{10.0 + 9.0 * math.sin(2.7 * k + i)}", row[7]]
            for k, row in enumerate(_rows(bars, phase=i * 0.7, start=int(start.timestamp()), step=4 * 3600))
            if not (asset == "BTC" and k in _B1_VOLUME_BTC_GAPS)
        ]
        write_parquet(to_frame(rows), root / "ohlc-test" / f"{asset}/EUR/240.parquet")
    return root


def _b1_volume_args(name: str, tmp_path: Path, *, dataset: str = "ohlc-test") -> list[str]:
    # A ruled subject's command-path cases register into tmp_path: spec 00133 D7 admits no plain eval of a subject with a rule.
    args = ["research", "eval", "--subject", name, "--dataset", dataset]
    if subjects.SUBJECTS[name].verdict is None:
        return args
    flags = ["--register", "--registry", str(tmp_path / "registry.jsonl"), "--ledger", str(tmp_path / "ledger.jsonl")]
    return [*args, *flags, "--iteration", "iter-001", "--family", "B1", "--n-trials", "4"]


def _b1_hourly_exit_dataset(tmp_path: Path, *, start: datetime = _B1_START, bars: int = _B1_BARS) -> Path:
    """Hourly closes on a slow cycle, so the 4h series makes new channel lows as well as highs, each 4h bucket's second
    hourly close dipped by a size of its asset's own, so an hourly close breaches a channel its 4h close then holds or
    breaks. BTC misses the two 4h buckets of `_B1_HOURLY_RV_BTC_GAPS`, which `_ffill_btc` fills, and every other asset
    single hours."""
    root = tmp_path / "data"
    for i, asset in enumerate(_B2_ASSETS):
        hourly = []
        for k in range(bars * 4):
            if (k // 4 in _B1_HOURLY_RV_BTC_GAPS) if asset == "BTC" else (k % (89 + 2 * i) == 5):
                continue
            close = 100.0 * (1 + 0.25 * math.sin(k / 400.0 + i)) * (1 + 0.03 * math.sin(k / 9.0 + 0.7 * i))
            close *= 1 - 0.004 * (i + 1) if k % 4 == 1 else 1.0
            ts = int(start.timestamp()) + k * 3600
            hourly.append([ts, f"{close}", f"{close * 1.01}", f"{close * 0.99}", f"{close}", f"{close}", "10", 3])
        write_parquet(to_frame(hourly), root / "ohlc-test" / f"{asset}/EUR/60.parquet")
        write_parquet(to_frame(_h4_bars(hourly)), root / "ohlc-test" / f"{asset}/EUR/240.parquet")
    return root


def _p1_revalidation_dataset(tmp_path: Path, *, end: datetime = datetime(2026, 10, 10, 20, tzinfo=UTC)) -> Path:
    """The drop from 2026-08-20 is one the governor engages on inside the slice."""
    root = tmp_path / "data"
    start, drop = datetime(2025, 1, 1, tzinfo=UTC), int(datetime(2026, 8, 20, tzinfo=UTC).timestamp())
    for i, asset in enumerate(subject_core._ASSETS):
        for interval in (1440, 240):
            n = (end - start) // timedelta(minutes=interval) + 1
            rows = [
                [row[0], *(f"{float(x) * 0.75}" if row[0] >= drop else x for x in row[1:6]), *row[6:]]
                for row in _rows(n, phase=i * 0.7, start=int(start.timestamp()), step=60 * interval)
            ]
            write_parquet(to_frame(rows), root / "ohlc-test" / f"{asset}/EUR/{interval}.parquet")
    return root


_S1_START = datetime(2020, 1, 1, tzinfo=UTC)


def _s1_series(root: Path, *, start: datetime, end: datetime, peak: datetime) -> None:
    """A rise to `peak`, then a fall, so BTC's confirmed-bear state holds and the arms turn short."""
    top = (peak - start) / timedelta(hours=1)
    for i, asset in enumerate(subject_core._ASSETS):
        for interval in (1440, 240):
            rows = []
            for k in range((end - start) // timedelta(minutes=interval) + 1):
                h = (k + 1) * interval / 60
                trend = math.exp(0.0001 * min(h, top) - 0.00025 * max(0.0, h - top))
                close = 100.0 * trend * (1 + 0.05 * math.sin(h / 28 + 0.7 * i))
                ts = int(start.timestamp()) + 60 * interval * k
                rows.append([ts, f"{close}", f"{close * 1.01}", f"{close * 0.99}", f"{close}", f"{close}", "10", 3])
            write_parquet(to_frame(rows), root / "ohlc-test" / f"{asset}/EUR/{interval}.parquet")


def _s1_funding_set(
    root: Path, dataset: str, symbols: dict[str, str], *, first: datetime, step: int, prints: int, rate: float
) -> None:
    frame = pl.DataFrame(
        {
            "ts": [first + timedelta(hours=step * j) for j in range(prints)],
            "funding_rate": [rate] * prints,
            "interval_hours": [step] * prints,
        },
        schema={"ts": pl.Datetime("us", "UTC"), "funding_rate": pl.Float64, "interval_hours": pl.Int64},
    )
    for asset in subjects_s1._S1_CORE:
        write_parquet(frame, root / dataset / symbols[asset] / "funding.parquet")


def _s1_trial_dataset(tmp_path: Path) -> Path:
    """Funded from two months after the first bar; the prints run on past the last close."""
    root = tmp_path / "data"
    _s1_series(root, start=_S1_START, end=datetime(2021, 3, 1, 20, tzinfo=UTC), peak=datetime(2020, 11, 16, tzinfo=UTC))
    first = datetime(2020, 3, 1, tzinfo=UTC)
    _s1_funding_set(root, "derivatives-funding", PERP_SYMBOLS, first=first, step=8, prints=1300, rate=0.0001)
    return root


_S1_RECENT_FROM = datetime(2025, 1, 1, tzinfo=UTC)


def _s1_recent_dataset(tmp_path: Path) -> Path:
    """Kraken's 8055 prints are the fewest the reading takes, the last an hour before the last close; the proxy's end 13 days
    before it."""
    root = tmp_path / "data"
    end, peak = datetime(2026, 11, 10, 20, tzinfo=UTC), datetime(2026, 8, 20, tzinfo=UTC)
    _s1_series(root, start=_S1_RECENT_FROM, end=end, peak=peak)
    _s1_funding_set(root, "derivatives-funding-20261211", PERP_SYMBOLS, first=_S1_RECENT_FROM, step=8, prints=1998, rate=0.0001)
    _s1_funding_set(
        root,
        "kraken-futures-funding-20261211",
        subjects_s1._S1_KRAKEN_SYMBOLS,
        first=datetime(2025, 12, 10, 9, tzinfo=UTC),
        step=1,
        prints=8055,
        rate=0.00002,
    )
    return root


# Spec 00132 D8's keys of the trial and of its pre-flight, pinned as literals for the reason `_COMBINED_METRIC_KEYS` is.
_B1_HOURLY_RV_METRIC_KEYS = frozenset(
    {
        "ann_sharpe_noc",
        "ann_sharpe_noc_decisive",
        "per_period_sharpe_4h",
        "arm_a_ann_sharpe_noc",
        "arm_a_ann_sharpe_noc_decisive",
        "benchmark_ann_sharpe_noc",
        "benchmark_ann_sharpe_noc_decisive",
        "var_trials",
        "dsr_corrected",
        "dsr_pass",
        "spa_pass",
        "spa_p_full",
        "cost_stress_pass",
        "worst_slice_relative_pass",
        "passes",
        "decisive_start",
        "n_resamples",
        "arm_a_var_trials",
        "arm_a_passes",
        "spa_p_decisive_b30_s42",
        "spa_p_decisive_b30_s7",
        "spa_p_decisive_b30_s1234",
        "spa_p_decisive_b102_s42",
        "spa_p_decisive_b102_s7",
        "spa_p_decisive_b102_s1234",
        "head_to_head_mean_outperf_full",
        "head_to_head_spa_p_full",
        "head_to_head_mean_outperf_2016",
        "head_to_head_spa_p_2016",
        "max_drawdown",
        "arm_a_max_drawdown",
        "spot_drag_pct_yr",
        "arm_a_spot_drag_pct_yr",
        "turnover_a",
        "turnover_b",
        "turnover_reduction_pct",
        "stamps_weights_differ",
        "stamps_positions_differ",
        "weight_tv_a",
        "weight_tv_b",
        "weight_tv_ratio",
        "mean_weight_per_year",
    }
)
_B1_HOURLY_RV_ANCHORS = frozenset(
    {
        "arm_a_ann_sharpe_noc",
        "arm_a_ann_sharpe_noc_decisive",
        "arm_a_max_drawdown",
        "turnover_a",
        "arm_a_spot_drag_pct_yr",
        "benchmark_ann_sharpe_noc",
        "benchmark_ann_sharpe_noc_decisive",
    }
)
_B1_HOURLY_RV_PREFLIGHT_KEYS = frozenset(
    {
        *_B1_HOURLY_RV_ANCHORS,
        "arm_a_var_trials",
        "dsr",
        "dsr_pass",
        "spa_p_value",
        "spa_p_value_full",
        "spa_pass",
        "cost_stress_sharpe",
        "cost_stress_pass",
        "worst_slice_sharpe",
        "worst_slice_pass",
        "passes",
        "stamps_weights_differ",
    }
)


_B1_HOURLY_RV_CELLS = ((30, 42), (30, 7), (30, 1234), (102, 42), (102, 7), (102, 1234))
# Records 45 and 46's three A2 arms, typed here rather than read off the subject.
_B1_HOURLY_RV_ARMS = tuple(
    A2Config(lookbacks=lookbacks, short="off", target_vol=target_vol, vol_lookback=180, basket_lookback=180, periods_per_year=2190)
    for lookbacks, target_vol in (((20, 50, 100), 0.12), ((60, 120, 240), 0.10), ((60, 120, 240), 0.12))
)


def _b1_hourly_rv_bar_sentinels(cell: str, *, passes) -> dict:
    """Per-call sentinels for the eight keys of a kill-bar result the subject reads, as `_kill_bar_sentinels` makes them:
    the floats distinct across keys and the two calls, the flags ints other than 0 and 1, `passes` apart from them."""
    i = ("B", "A").index(cell)
    floats = {"dsr": 0.11 + i / 100, "spa_p_value": 0.21 + i / 100, "spa_p_value_full": 0.31 + i / 100}
    return floats | {"passes": passes} | {flag: 10 * (i + 1) + j for j, flag in enumerate(_B2_FLAGS)}


def _arm_a_flat(monkeypatch) -> None:
    def flat(arguments, result):
        return result | {"asset_positions": {a: [0.0] * len(p) for a, p in result["asset_positions"].items()}}

    _recording(monkeypatch, "a2_book_returns", flat)


_B1_VOLUME_ENGAGEMENT = frozenset(
    {
        "entry_events",
        "entry_events_rejected",
        "share_rejected",
        "entry_events_per_year",
        "stamps_directions_differ",
        "stamps_directions_differ_per_year",
    }
)
# Typed from the spec's key list, never read off the subject.
_B1_VOLUME_METRIC_KEYS = _B1_VOLUME_ENGAGEMENT | {
    "ann_sharpe_noc",
    "ann_sharpe_noc_decisive",
    "per_period_sharpe_4h",
    "arm_a_ann_sharpe_noc",
    "arm_a_ann_sharpe_noc_decisive",
    "benchmark_ann_sharpe_noc",
    "benchmark_ann_sharpe_noc_decisive",
    "var_trials",
    "dsr_corrected",
    "dsr_pass",
    "spa_pass",
    "spa_p_full",
    "cost_stress_pass",
    "worst_slice_relative_pass",
    "passes",
    "decisive_start",
    "n_resamples",
    "arm_a_var_trials",
    "arm_a_passes",
    "spa_p_decisive_b30_s42",
    "spa_p_decisive_b30_s7",
    "spa_p_decisive_b30_s1234",
    "spa_p_decisive_b102_s42",
    "spa_p_decisive_b102_s7",
    "spa_p_decisive_b102_s1234",
    "head_to_head_mean_outperf_full",
    "head_to_head_spa_p_full",
    "head_to_head_mean_outperf_2016",
    "head_to_head_spa_p_2016",
    "max_drawdown",
    "arm_a_max_drawdown",
    "spot_drag_pct_yr",
    "arm_a_spot_drag_pct_yr",
    "turnover_a",
    "turnover_b",
    "turnover_reduction_pct",
    "stamps_positions_differ",
}
_B1_VOLUME_PREFLIGHT_KEYS = _B1_VOLUME_ENGAGEMENT | _B1_HOURLY_RV_ANCHORS | _ARM_A_BAR_KEYS | {"arm_a_var_trials"}
_B1_EXIT_ENGAGEMENT = frozenset(
    {
        "exit_events",
        "exit_events_early",
        "exit_events_false",
        "share_false",
        "exit_events_per_year",
        "hourly_closes_directions_differ",
        "hourly_closes_directions_differ_per_year",
    }
)
# Typed from the spec's key list, never read off the subject.
_B1_EXIT_METRIC_KEYS = _B1_EXIT_ENGAGEMENT | {
    "ann_sharpe_noc",
    "ann_sharpe_noc_decisive",
    "per_period_sharpe_4h",
    "arm_a_ann_sharpe_noc",
    "arm_a_ann_sharpe_noc_decisive",
    "benchmark_ann_sharpe_noc",
    "benchmark_ann_sharpe_noc_decisive",
    "var_trials",
    "dsr_corrected",
    "dsr_pass",
    "spa_pass",
    "spa_p_full",
    "cost_stress_pass",
    "worst_slice_relative_pass",
    "passes",
    "decisive_start",
    "n_resamples",
    "arm_a_var_trials",
    "arm_a_passes",
    "spa_p_decisive_b30_s42",
    "spa_p_decisive_b30_s7",
    "spa_p_decisive_b30_s1234",
    "spa_p_decisive_b102_s42",
    "spa_p_decisive_b102_s7",
    "spa_p_decisive_b102_s1234",
    "head_to_head_mean_outperf_full",
    "head_to_head_spa_p_full",
    "head_to_head_mean_outperf_2016",
    "head_to_head_spa_p_2016",
    "max_drawdown",
    "arm_a_max_drawdown",
    "max_drawdown_reduction_pct",
    "spot_drag_pct_yr",
    "arm_a_spot_drag_pct_yr",
    "turnover_a",
    "turnover_b",
    "turnover_b_intra",
    "turnover_reduction_pct",
    "stamps_positions_differ",
}
_B1_EXIT_PREFLIGHT_KEYS = _B1_EXIT_ENGAGEMENT | _B1_HOURLY_RV_ANCHORS | _ARM_A_BAR_KEYS | {"arm_a_var_trials"}


def _declared_series(tmp_path: Path, subject: subjects.Subject) -> tuple[Path, datetime]:
    root = tmp_path / "data"
    for i, asset in enumerate(subject.assets):
        for interval in subject.intervals:
            relpath = f"{asset}/EUR/{interval}.parquet"
            _write_series(root, "ohlc-test", relpath, 600 * 1440 // interval, phase=i * 0.7, step=60 * interval)
    return root, datetime.fromtimestamp(_EPOCH_2020, UTC)


def _twelve_symbol_series(tmp_path: Path, subject: subjects.Subject) -> tuple[Path, datetime]:
    """`_declared_series` with the engine basket's two /BTC legs beside its ten EUR legs, at both grids."""
    root, start = _declared_series(tmp_path, subject)
    for i, base in enumerate(("ETH", "SOL"), start=len(subject.assets)):
        for interval in subject.intervals:
            _write_series(
                root, "ohlc-test", f"{base}/BTC/{interval}.parquet", 600 * 1440 // interval, phase=i * 0.7, step=60 * interval
            )
    return root, start


# Listed here, never read off `subjects.EVALUATION_ERRORS`: a class dropped from the tuple must fail a row, not lose it.
_COMPUTE_ERRORS = (AlphaError, BacktestError, BenchmarkError, FeatureError, PortfolioError, RiskError, ValidationError)
