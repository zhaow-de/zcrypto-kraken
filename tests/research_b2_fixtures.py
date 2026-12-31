"""What more than one research test file reads of B2's: its instrument and datasets, B1's daily set beside them, and the
build spies -- `_recording`, `_patching` and the fake kill bar, benchmark and head-to-head. Every file imports them from
here as `tests.research_b2_fixtures`."""

from __future__ import annotations

import hashlib
import inspect
import math
import operator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import polars as pl

from cli.derivatives.funding import PERP_SYMBOLS
from cli.ohlc.dataset import to_frame, write_parquet
from cli.portfolio.crossfreq_system import CrossfreqSystemConfig
from cli.research import (
    subject_core,
    subjects,
    subjects_b1,
    subjects_b2,
    subjects_b3,
    subjects_b4,
    subjects_c3,
    subjects_m1,
    subjects_m2,
    subjects_m2_band,
    subjects_m2_hedge,
    subjects_p1,
    subjects_r1,
    subjects_s1,
    subjects_tier6,
    subjects_tier6_batch2,
    subjects_tier6_record35,
)
from tests.research_fixtures import _rows

# Spec 00128 D7's metric keys, pinned as literals for the reason `_COMBINED_METRIC_KEYS` is.
_B2_METRIC_KEYS = {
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
    "head_to_head_mean_outperf_2021",
    "head_to_head_spa_p_2021",
    "max_drawdown",
    "arm_a_max_drawdown",
    "max_drawdown_reduction_pct",
    "turnover_a",
    "turnover_b",
    "stamps_positions_differ",
    "engaged_per_year",
    "positions_differ_per_year",
    "turnover_a_per_year",
    "turnover_b_per_year",
    "max_drawdown_per_year",
    "arm_a_max_drawdown_per_year",
    "binperp_funding_z30d_coverage",
}


_B2_GRID = ((30, 42), (30, 7), (30, 1234), (102, 42), (102, 7), (102, 1234))
_B2_FLAGS = ("dsr_pass", "spa_pass", "cost_stress_pass", "worst_slice_pass")
_B2_ASSETS = CrossfreqSystemConfig().assets
_B2_START = datetime(2020, 10, 1, tzinfo=UTC)
_B2_BARS = 1_640
_B2_WINDOW_BARS = 1_620
# (first bar, bars, depth) on every asset: December 2020's fall is the window's deepest, February 2021's the deepest from
# 2021-01-01 and the one the funding spikes sit inside.
_B2_FALLS = ((420, 24, 0.40), (822, 24, 0.25))
_B2_FUNDING_FROM = datetime(2020, 8, 15, tzinfo=UTC)
_B2_PRINTS = 1_000
_B2_SPIKE_PRINTS = 6
_B2_NEVER_SPIKES = "XRP"


def _b2_ohlc_rows(phase: float, start: datetime, flat: bool) -> list[list]:
    rows = []
    for i, row in enumerate(_rows(_B2_BARS, phase=phase, start=int(start.timestamp()), step=4 * 3600)):
        factor = math.prod(1 - depth * min(max((i - first) / bars, 0.0), 1.0) for first, bars, depth in _B2_FALLS)
        prices = ("100.0", "101.0", "99.0", "100.0", "100.0") if flat else (f"{float(v) * factor}" for v in row[1:6])
        rows.append([row[0], *prices, *row[6:]])
    return rows


def _b2_dataset(tmp_path: Path, *, start: datetime = _B2_START, flat: bool = False) -> Path:
    """The ten 4h series and a `derivatives-funding` set whose 8h prints open 47 days before `_B2_START`; every perp but
    one spikes inside the second fall, each from its own print, so the overlay de-risks each asset at its own stamps."""
    root = tmp_path / "data"
    for i, asset in enumerate(_B2_ASSETS):
        write_parquet(to_frame(_b2_ohlc_rows(i * 0.7, start, flat)), root / "ohlc-test" / f"{asset}/EUR/240.parquet")
    stamps = [_B2_FUNDING_FROM + timedelta(hours=8 * j) for j in range(_B2_PRINTS)]
    second_fall = _B2_START + timedelta(hours=4 * _B2_FALLS[1][0])
    for i, asset in enumerate(_B2_ASSETS):
        rates = [0.0001 * (1 + 0.5 * math.sin(j + i)) for j in range(_B2_PRINTS)]
        if asset != _B2_NEVER_SPIKES:
            first = stamps.index(second_fall + timedelta(hours=8 * i))
            rates[first : first + _B2_SPIKE_PRINTS] = [0.003] * _B2_SPIKE_PRINTS
        frame = pl.DataFrame(
            {"ts": stamps, "funding_rate": rates, "interval_hours": [8] * _B2_PRINTS},
            schema={"ts": pl.Datetime("us", "UTC"), "funding_rate": pl.Float64, "interval_hours": pl.Int64},
        )
        write_parquet(frame, root / "derivatives-funding" / PERP_SYMBOLS[asset] / "funding.parquet")
    return root


_B1_START = datetime(2015, 6, 1, tzinfo=UTC)
_B1_BARS = 1_600  # 4h bars: 1,599 return indices, 315 of them from 2016-01-01, closes in 2015 and 2016


def _b1_dataset(tmp_path: Path, *, start: datetime = _B1_START, bars: int = _B1_BARS, m15: bool = True) -> Path:
    """Its 15m set's last bar closes four hours past the last 4h decision boundary, so the vol scaler's extent check passes."""
    root = tmp_path / "data"
    for i, asset in enumerate(_B2_ASSETS):
        rows = _rows(bars, phase=i * 0.7, start=int(start.timestamp()), step=4 * 3600)
        write_parquet(to_frame(rows), root / "ohlc-test" / f"{asset}/EUR/240.parquet")
        if m15:
            rows = _rows(bars * 16, phase=i * 0.7, start=int(start.timestamp()), step=900)
            write_parquet(to_frame(rows), root / "ohlc-15m" / f"{asset}/EUR/15.parquet")
    return root


# Every module a subject is built in: `_patching` and `_recording` reach a name on each of them that binds it, and the
# contract holds the tuple to `cli/research/subject*.py`.
SUBJECT_MODULES = (
    subject_core,
    subjects,
    subjects_b1,
    subjects_b2,
    subjects_b3,
    subjects_b4,
    subjects_c3,
    subjects_m1,
    subjects_m2,
    subjects_m2_band,
    subjects_m2_hedge,
    subjects_p1,
    subjects_r1,
    subjects_s1,
    subjects_tier6,
    subjects_tier6_batch2,
    subjects_tier6_record35,
)


def _binding(name: str) -> tuple:
    """Every module of `SUBJECT_MODULES` that binds `name`, which must all bind the one object: a patch on each reaches
    every build that reads it, in whichever module its family's move left the build."""
    modules = tuple(module for module in SUBJECT_MODULES if name in vars(module))
    if not modules:
        raise AssertionError(f"no subject module binds {name}")
    if len({id(vars(module)[name]) for module in modules}) > 1:
        raise AssertionError(f"{name} is bound to different objects in {', '.join(m.__name__ for m in modules)}: name the module")
    return modules


def _patching(monkeypatch, name: str, value) -> None:
    """`<name>` set to `value` on every subject module that binds it."""
    for module in _binding(name):
        monkeypatch.setattr(module, name, value)


def _recording(monkeypatch, name: str, rewrite, module=None) -> list[tuple[dict, dict]]:
    """`<name>` as a pass-through keeping each call's arguments, bound with defaults applied, and the result `rewrite`
    makes of the real one, on `module` or, with none named, on every subject module that binds the name: one wrapper, so
    the calls keep their order across modules."""
    modules = _binding(name) if module is None else (module,)
    real = getattr(modules[0], name)
    signature = inspect.signature(real)
    calls = []

    def wrapper(*args, **kwargs):
        bound = signature.bind(*args, **kwargs)
        bound.apply_defaults()
        result = rewrite(dict(bound.arguments), real(*args, **kwargs))
        calls.append((dict(bound.arguments), result))
        return result

    for target in modules:
        monkeypatch.setattr(target, name, wrapper)
    return calls


_B2_SPOILT = PERP_SYMBOLS["SOL"]
# From here 1,469 return indices close before 2021-01-01.
_B2_FROM_MAY_2020 = datetime(2020, 5, 1, tzinfo=UTC)
_B2_IN_2026 = datetime(2026, 1, 1, tzinfo=UTC)


def _b2_eval(start: datetime, bars: int) -> list[str]:
    end = start + timedelta(hours=4 * (bars - 1))
    return ["research", "eval", "--subject", "b2-funding-derisk", "--dataset", "ohlc-test", "--window", str(start), str(end)]


# Spec 00129 D7's ten keys of arm A's bar, pinned as literals for the reason `_COMBINED_METRIC_KEYS` is.
_ARM_A_BAR_KEYS = {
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
}
_ARM_A_BAR_FLAGS = {"dsr_pass", "spa_pass", "cost_stress_pass", "worst_slice_pass", "passes"}
_B2_FULL_ANCHORS = frozenset(
    {
        "arm_a_ann_sharpe_noc",
        "arm_a_ann_sharpe_noc_decisive",
        "arm_a_max_drawdown_full",
        "turnover_a",
        "arm_a_spot_drag_pct_yr",
        "benchmark_ann_sharpe_noc",
        "benchmark_ann_sharpe_noc_decisive",
    }
)
_B2_FULL_ENGAGEMENT = frozenset({"engaged_per_asset", "engaged_per_year", "binperp_funding_z30d_coverage"})
# Spec 00137 D9's keys of the pre-flight, typed from the spec, never read off the subject.
_B2_FULL_PREFLIGHT_KEYS = _B2_FULL_ANCHORS | _ARM_A_BAR_KEYS | _B2_FULL_ENGAGEMENT


def _fingerprint(*parts) -> bytes:
    return hashlib.sha256(repr(parts).encode()).digest()


def _fake_kill_bar(
    book_net_returns,
    benchmark_net_returns,
    *,
    n_trials,
    var_trials,
    mean_block,
    seed,
    cost_stressed_returns,
    regime_slices,
    benchmark_slices,
    decisive_start=0,
    n_resamples=1000,
):
    """Each value a function of every argument: two builds making the same calls get the same results, and a key read off
    another call or another key differs; the flags are ints other than 0 and 1."""
    d = _fingerprint(
        book_net_returns,
        benchmark_net_returns,
        n_trials,
        var_trials,
        mean_block,
        seed,
        cost_stressed_returns,
        regime_slices,
        benchmark_slices,
        decisive_start,
        n_resamples,
    )
    floats = ("dsr", "spa_p_value", "spa_p_value_full", "cost_stress_sharpe", "worst_slice_sharpe")
    return (
        {key: d[i] / 256 + i for i, key in enumerate(floats)}
        | {key: 2 + d[10 + i] for i, key in enumerate(_B2_FLAGS)}
        | {"passes": 2 + d[20]}
    )


def _fake_benchmark(h4_prices, *, cost_per_side):
    d = _fingerprint(h4_prices, cost_per_side)
    return [(d[k % 32] - 128) / 1e5 for k in range(len(h4_prices["BTC"]) - 1)]


def _fake_head_to_head(book_net_of_cost, benchmark_net_of_cost, *, mean_block, seed, n_resamples=2000):
    d = _fingerprint(book_net_of_cost, benchmark_net_of_cost, mean_block, seed, n_resamples)
    return {
        "spa_p_value": d[0] / 256,
        "beats": False,
        "book_sharpe": 0.0,
        "benchmark_sharpe": 0.0,
        "mean_outperformance": d[1] - 128,
    }


_B2_OVERLAY_SPEC = "docs/specs/00138-b2-three-overlays-design.md"
_B2_OVERLAY_NO_VERDICT = (
    "instrument finding: arm A fails the bar this window sets, or the overlay engages at no stamp; no verdict, the trial unspent"
)
# Spec 00138's three trials: each signal's key, threshold and count, typed from the spec, never read off a subject; the
# liquidations trial's threshold is the one its build reads off the engagement rule, `None` here.
_B2_OVERLAYS = {
    "b2-oi-derisk": ("binperp_oi_z30d", 2.5, 2),
    "b2-ratio-derisk": ("binperp_ratio_max_z30d", 2.5, 3),
    "b2-liq-derisk": ("binperp_liq_long_z30d", None, 4),
}
_B2_OVERLAY_RATIOS = (
    "count_toptrader_long_short_ratio",
    "sum_toptrader_long_short_ratio",
    "count_long_short_ratio",
    "sum_taker_long_short_vol_ratio",
)
_B2_OVERLAY_FROM_BAR = 300
_B2_OVERLAY_SPIKE_BARS = 12


def _overlay_metric_keys(signal_key: str) -> frozenset[str]:
    moved = {"head_to_head_mean_outperf_2021", "head_to_head_spa_p_2021", "binperp_funding_z30d_coverage"}
    return frozenset(_B2_METRIC_KEYS - moved) | {
        "head_to_head_mean_outperf_primary",
        "head_to_head_spa_p_primary",
        "primary_returns",
        "threshold",
        f"{signal_key}_coverage",
    }


def _overlay_preflight_keys(signal_key: str) -> frozenset[str]:
    return (_B2_FULL_PREFLIGHT_KEYS - {"binperp_funding_z30d_coverage"}) | {
        "primary_returns",
        "threshold",
        f"{signal_key}_coverage",
    }


def _b2_overlay_dataset(
    tmp_path: Path, *, start: datetime = _B2_START, flat: bool = False, from_bar: int = _B2_OVERLAY_FROM_BAR
) -> Path:
    """`_b2_dataset`'s ten 4h series, a `derivatives-oi` set and a daily liquidations block, each running 30 days past the
    union: BTC's OI rows open 47 days before it, every other asset's at bar `from_bar` and the daily rows at the first day
    after it; every asset but one spikes in its OI level and one of its four ratios for twelve bars, and in its long
    notional for two days, from its own bar inside the second fall, so each overlay de-risks each asset at its own
    stamps."""
    root = tmp_path / "data"
    for i, asset in enumerate(_B2_ASSETS):
        write_parquet(to_frame(_b2_ohlc_rows(i * 0.7, start, flat)), root / "ohlc-test" / f"{asset}/EUR/240.parquet")
    opens, end = start + timedelta(hours=4 * from_bar), start + timedelta(hours=4 * _B2_BARS, days=30)
    day0 = (opens + timedelta(days=1)).replace(hour=0)
    days = [day0 + timedelta(days=d) for d in range((end - day0) // timedelta(days=1))]
    for i, asset in enumerate(_B2_ASSETS):
        spike = start + timedelta(hours=4 * (_B2_FALLS[1][0] + 2 * i))

        def hot(t: datetime) -> bool:
            return asset != _B2_NEVER_SPIKES and spike <= t < spike + timedelta(hours=4 * _B2_OVERLAY_SPIKE_BARS)

        first = _B2_FUNDING_FROM if asset == "BTC" else opens
        marks = [first + timedelta(hours=4 * j) for j in range((end - first) // timedelta(hours=4))]
        columns = {
            "ts": marks,
            "sum_open_interest": [2_000.0 if hot(t) else 1_000.0 + 10 * math.sin(j / 3 + i) for j, t in enumerate(marks)],
            "sum_open_interest_value": [1e7] * len(marks),
        }
        for c, ratio in enumerate(_B2_OVERLAY_RATIOS):
            columns[ratio] = [3.0 if hot(t) and c == i % 4 else 1.0 + 0.05 * math.sin(j / 5 + i + c) for j, t in enumerate(marks)]
        schema = {"ts": pl.Datetime("us", "UTC")} | dict.fromkeys(list(columns)[1:], pl.Float64)
        write_parquet(pl.DataFrame(columns, schema=schema), root / "derivatives-oi" / PERP_SYMBOLS[asset] / "oi.parquet")
        spike_day = spike.replace(hour=0)
        daily = {
            "ts": days,
            "long_usd": [
                1e7
                if asset != _B2_NEVER_SPIKES and spike_day <= d <= spike_day + timedelta(days=1)
                else 1e4 + 3e3 * math.sin(k / 3 + i)
                for k, d in enumerate(days)
            ],
            "short_usd": [8e3 + 2e3 * math.cos(k / 5 + i) for k in range(len(days))],
        }
        schema = {"ts": pl.Datetime("us", "UTC"), "long_usd": pl.Float64, "short_usd": pl.Float64}
        write_parquet(pl.DataFrame(daily, schema=schema), root / "liquidations-daily" / asset / "daily.parquet")
    return root


_B2_OVERLAY_NEVER_ENGAGED = {"engaged_per_year": {"2013": 0, "2023": 0}}


def _not_parquet(path: Path) -> None:
    path.write_bytes(b"not a parquet file")


# Spec 00139's two trials: each signal's key, threshold, comparison, hold and count, typed from the spec, never read off a
# subject.
_B2_REENTRIES = {
    "b2-liq-reentry": ("binperp_liq_long_z30d", 2.5, operator.gt, 1, 5),
    "b2-funding-reentry": ("binperp_funding_z30d", -2.0, operator.lt, 6, 6),
}


def _b2_reentry_dataset(
    tmp_path: Path, *, start: datetime = _B2_START, flat: bool = False, from_bar: int = _B2_OVERLAY_FROM_BAR
) -> Path:
    """`_b2_overlay_dataset`'s sets and a `derivatives-funding` set whose 8h prints open 47 days before `_B2_START`; every perp
    but one dips far below its usual rate inside the second fall, each from its own print, so each re-entry takes flat stamps
    on several assets and none on `_B2_NEVER_SPIKES`."""
    root = _b2_overlay_dataset(tmp_path, start=start, flat=flat, from_bar=from_bar)
    stamps = [_B2_FUNDING_FROM + timedelta(hours=8 * j) for j in range(_B2_PRINTS)]
    second_fall = _B2_START + timedelta(hours=4 * _B2_FALLS[1][0])
    for i, asset in enumerate(_B2_ASSETS):
        rates = [0.0001 * (1 + 0.5 * math.sin(j + i)) for j in range(_B2_PRINTS)]
        if asset != _B2_NEVER_SPIKES:
            first = stamps.index(second_fall + timedelta(hours=8 * i))
            rates[first : first + _B2_SPIKE_PRINTS] = [-0.003] * _B2_SPIKE_PRINTS
        frame = pl.DataFrame(
            {"ts": stamps, "funding_rate": rates, "interval_hours": [8] * _B2_PRINTS},
            schema={"ts": pl.Datetime("us", "UTC"), "funding_rate": pl.Float64, "interval_hours": pl.Int64},
        )
        write_parquet(frame, root / "derivatives-funding" / PERP_SYMBOLS[asset] / "funding.parquet")
    return root


# Spec 00140's four signals, in the order its keys and its contrasts take them, typed from the spec, never read off the
# subject.
_B2_READING_SIGNAL_KEYS = ("binperp_funding_z30d", "binperp_oi_z30d", "binperp_ratio_max_z30d", "binperp_liq_long_z30d")
_B2_READING_SPEC_KEYS = frozenset(
    {
        *(
            f"{key}_fwd_{kind}_{hours}h"
            for key in _B2_READING_SIGNAL_KEYS
            for kind in ("logret", "sumret")
            for hours in (4, 24, 96)
        ),
        "events_per_asset",
        "others_per_asset",
        "threshold",
        "mean_block",
        "n_resamples",
    }
)
# Spec 00141's eight signals, in the order its keys and its contrasts take them, typed from the spec, never read off the
# subject.
_B2_READING_2_SIGNAL_KEYS = (
    "binperp_oi_log_delta_z30d",
    "binperp_oi_momentum_z30d",
    "binperp_count_toptrader_long_short_ratio_z30d",
    "binperp_sum_toptrader_long_short_ratio_z30d",
    "binperp_count_long_short_ratio_z30d",
    "binperp_sum_taker_long_short_vol_ratio_z30d",
    "binperp_liq_short_z30d",
    "binperp_liq_total_z30d",
)
_B2_READING_2_SPEC_KEYS = frozenset(
    {
        *(
            f"{key}_fwd_{kind}_{hours}h"
            for key in _B2_READING_2_SIGNAL_KEYS
            for kind in ("logret", "sumret")
            for hours in (4, 24, 96)
        ),
        "events_per_asset",
        "others_per_asset",
        "threshold",
        "mean_block",
        "n_resamples",
        "far_percentiles",
    }
)


_B2_RERISK_SIGNAL_KEYS = (*_B2_READING_SIGNAL_KEYS, *_B2_READING_2_SIGNAL_KEYS)
_B2_RERISK_SPEC_KEYS = frozenset(
    {
        *(f"{key}_fwd_{kind}_{hours}h" for key in _B2_RERISK_SIGNAL_KEYS for kind in ("logret", "sumret") for hours in (4, 24, 96)),
        "events_per_asset",
        "others_per_asset",
        "threshold",
        "full_long_tolerance",
        "mean_block",
        "n_resamples",
        "far_percentiles",
    }
)
# Spec 00143's trial: its signal's key, threshold and count, typed from the spec, never read off a subject.
_B2_LIQ_Z3 = {"b2-liq-z3-derisk": ("binperp_liq_long_z30d", 3.0, 7)}


_B2_TAPE_SPEC_KEYS = frozenset(
    {
        "fwd_logret_1h",
        "fwd_logret_4h",
        "fwd_logret_24h",
        "fwd_rv_1h",
        "fwd_rv_4h",
        "fwd_rv_24h",
        "events_per_asset",
        "zscore_hours_per_asset",
        "threshold",
        "zscore_hours",
        "mean_block",
        "n_resamples",
    }
)
_B2_TAPE_START = datetime(2026, 7, 14, tzinfo=UTC)
_B2_TAPE_HOURS = 900


def _b2_tape_dataset(tmp_path: Path, *, hours: int = _B2_TAPE_HOURS, gap: range = range(0)) -> Path:
    """Hourly and 15-minute series, and a one-bucket-an-hour tape over every hour but `gap`'s, spiking past the warm-up."""
    root = tmp_path / "data"
    start = int(_B2_TAPE_START.timestamp())
    stamps = [_B2_TAPE_START + timedelta(hours=h) for h in range(hours)]
    write_parquet(
        pl.DataFrame({"ts": [t for h, t in enumerate(stamps) if h not in gap]}, schema={"ts": pl.Datetime("us", "UTC")}),
        root / "liquidations-frozen" / "covered-hours.parquet",
    )
    for i, asset in enumerate(_B2_ASSETS):
        quarter = [100.0 * (1 + 0.02 * math.sin(q / 9 + i)) * (1.0001**q) for q in range(4 * hours)]
        rows15 = [[start + 900 * q, f"{c}", f"{c * 1.01}", f"{c * 0.99}", f"{c}", f"{c}", "10", 3] for q, c in enumerate(quarter)]
        rows60 = [
            [start + 3600 * h, f"{c}", f"{c * 1.01}", f"{c * 0.99}", f"{c}", f"{c}", "40", 12] for h, c in enumerate(quarter[3::4])
        ]
        write_parquet(to_frame(rows15), root / "ohlc-test" / f"{asset}/EUR/15.parquet")
        write_parquet(to_frame(rows60), root / "ohlc-test" / f"{asset}/EUR/60.parquet")
        hot = set() if asset == _B2_NEVER_SPIKES else {760 + 13 * i + 7 * j for j in range(10)}
        buckets = {
            "ts": [t + timedelta(minutes=1) for t in stamps],
            "symbol": [f"{asset}USDT_PERP.A"] * hours,
            "long_usd": [5e4 if h in hot else 600.0 + 400 * math.sin(h / 5 + i) for h in range(hours)],
            "short_usd": [500.0 + 300 * math.cos(h / 7 + i) for h in range(hours)],
            "event_id": [f"{asset}USDT_PERP.A-{start + 3600 * h + 60}" for h in range(hours)],
        }
        schema = {
            "ts": pl.Datetime("us", "UTC"),
            "symbol": pl.String,
            "long_usd": pl.Float64,
            "short_usd": pl.Float64,
            "event_id": pl.String,
        }
        write_parquet(pl.DataFrame(buckets, schema=schema), root / "liquidations-frozen" / asset / "buckets.parquet")
    return root
