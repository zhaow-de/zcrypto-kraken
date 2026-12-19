"""Tier 6's re-run of the registered records beside the frozen `cli/research/subjects.py`, which merges `TIER6_SUBJECTS`
into its registry (docs/specs/00181-tier6-rerun-design.md): `tier6-<id>` runs record `<id>`'s own build once per column,
at Kraken's sixth-tier spot fee as a maker and as a taker, or at its futures taker fee alone, with the spread allowance
and every other cost as registered. No subject here has a rule: its run is kept as a reading, and `column_words` gives each
column's word by its record's own rule."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from typing import NamedTuple

import polars as pl

from cli.alpha.killbar import DSR_PASS_THRESHOLD
from cli.engine.store import PAIR_KEYS
from cli.portfolio.record43_book import (
    DD_AWARE_MAXDD_MARGIN,
    DD_AWARE_SHARPE_TOLERANCE,
    record34_kill_bar,
    record34_var_trials,
    record44_stress_axis,
    rederive_record43_book,
    stressed_sharpe,
)
from cli.portfolio.record44_legs import SPA_GRID, a1_family_var_trials_4h, rederive_record44_legs
from cli.portfolio.revalidation import RECORD_47_RETURNS, RECORD_47_SHARPE, SHARPE_TOLERANCE
from cli.registry.observed import ObservedReader
from cli.research.subject_core import (
    _ASSETS,
    _B4_LEGS,
    _RECORD33_CONFIG,
    _RECORD44_CONFIG,
    PPY_DAILY,
    Subject,
    SubjectError,
    _b2_over,
    _capturing_union,
    _crossfreq_inputs,
)
from cli.research.subjects_b1 import B1_SUBJECTS, _b1_record_matrix
from cli.research.subjects_b2 import B2_SUBJECTS
from cli.research.subjects_b3 import B3_SUBJECTS
from cli.research.subjects_b4 import B4_SUBJECTS
from cli.research.subjects_c3 import C3_SUBJECTS
from cli.research.subjects_p1 import _P1_REPRICE_CONFIG, P1_SUBJECTS, _combined_result, _twelve_leg_identity
from cli.research.subjects_r1 import _R1_LINE, _R1_PANEL, R1_SUBJECTS
from cli.research.subjects_s1 import _S1_DRAWDOWN_BOUND, _S1_SPA_BELOW, _S1_TRIAL_67_CONTRIBUTION, S1_SUBJECTS
from cli.validation import deflated_sharpe_ratio, max_drawdown, sharpe

_SPEC = "docs/specs/00181-tier6-rerun-design.md"
# Every registered record's returns end before it: a bar from it on is one no record read.
_FIRST_UNREAD_BAR = datetime(2026, 4, 1, tzinfo=UTC)
# `SPOT_FEE_TIERS[5]` (cli/costs/fees.py) and the futures schedule's sixth-tier taker fee, literals here so a schedule change
# never moves a reading's columns.
SPOT_MAKER_FEE = 0.0012
SPOT_TAKER_FEE = 0.0025
FUTURES_TAKER_FEE = 0.000275

# The records the 26 subjects re-run, in the registry's order.
_RECORD_IDS = (33, 34, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 60, 61, 62, 64, 65, 67, 68, 69)

# The subject each record's own build is, where one is: the one line of this module that names a record's subject.
RECORD_SUBJECTS: dict[int, str] = {
    33: "record33-combined",
    45: "b1-conditioning",
    46: "b1-window-only",
    48: "b1-hourly-rv",
    49: "b1-volume-confirmation",
    50: "b1-hourly-channel-exits",
    51: "b2-funding-derisk-full",
    52: "b2-oi-derisk",
    53: "b2-ratio-derisk",
    54: "b2-liq-derisk",
    55: "b2-liq-reentry",
    56: "b2-funding-reentry",
    57: "b2-liq-z3-derisk",
    58: "b4-ratio-legs",
    60: "b3-rank-tilt",
    61: "b3-tilt-slow",
    62: "b3-btc-overlay",
    64: "p1-reprice",
    65: "c3-asopr-reentry",
    67: "s1-short-futures",
    68: "s1-hold-futures",
    69: "r1-coin-ranking",
}
_FAMILIES: dict[str, Subject] = {
    **B1_SUBJECTS,
    **B2_SUBJECTS,
    **B3_SUBJECTS,
    **B4_SUBJECTS,
    **P1_SUBJECTS,
    **S1_SUBJECTS,
    **R1_SUBJECTS,
    **C3_SUBJECTS,
}


def _record_subject(record_id: int) -> Subject:
    return _FAMILIES[RECORD_SUBJECTS[record_id]]


class Column(NamedTuple):
    name: str
    keywords: dict


def _record64_maker_fee() -> float:
    """Record 64's maker fill: its registered fee's place between Tier 1's maker and taker fees, 0.0040 and 0.0080, the
    share of its fills taken, carried to Tier 6's two fees."""
    share = (_P1_REPRICE_CONFIG.fee_per_side - 0.0040) / (0.0080 - 0.0040)
    return (1 - share) * SPOT_MAKER_FEE + share * SPOT_TAKER_FEE


def _keywords(record_id: int, fee: float) -> dict:
    """Each config a `dataclasses.replace` of the registered one with the fee alone moved, never a fresh one, whose other
    fields would follow the class's defaults; each cost its config's `cost_per_side`, the one place a fee meets the spread."""
    spot = replace(_RECORD44_CONFIG, fee_per_side=fee)
    cost = spot.cost_per_side
    combined = replace(_RECORD33_CONFIG, spot_fee_per_side=cost)
    match record_id:
        case 33:
            return {"config": combined}
        case 34:
            # Record 34's stress extra was half its base cost.
            return {"cost_per_side": cost, "stress_extra": 0.5 * cost, "combined_config": combined}
        case 43 | 65:
            return {"cost_per_side": cost, "combined_config": combined}
        case 44:
            return {"config": spot, "cost_per_side": cost, "combined_config": combined}
        case 47:
            return {"config": spot}
        case 64:
            return {"basis": replace(_P1_REPRICE_CONFIG, fee_per_side=fee), "registered": _RECORD44_CONFIG}
        case 67 | 68:
            return {"config": spot, "futures_cost": replace(_RECORD44_CONFIG, fee_per_side=FUTURES_TAKER_FEE).cost_per_side}
        case _:
            return {"cost_per_side": cost}


def columns(record_id: int) -> tuple[Column, ...]:
    """Record 69's one fee is a futures taker's, so it has the taker column alone."""
    if record_id == 69:
        return (Column("taker", {"fee": FUTURES_TAKER_FEE}),)
    maker = _record64_maker_fee() if record_id == 64 else SPOT_MAKER_FEE
    return (Column("maker", _keywords(record_id, maker)), Column("taker", _keywords(record_id, SPOT_TAKER_FEE)))


def _shape(record_id: int) -> tuple[tuple[int, ...], tuple[str, ...], tuple[int, ...]]:
    """Intervals, assets and seeds: its record subject's, or, for a record with none, its book's grids and no seed."""
    if record_id in RECORD_SUBJECTS:
        subject = _record_subject(record_id)
        return subject.intervals, subject.assets, subject.seeds
    return ((1440,) if record_id == 34 else (1440, 240)), _ASSETS, ()


def _price_files(record_id: int, dataset: str) -> list[tuple[str, str]]:
    """The price files the record's build opens, read off its code: a set it names is named here, and `dataset` where it
    reads its argument."""
    if record_id == 47:
        return [(dataset, f"{symbol}/{interval}.parquet") for interval in (1440, 240) for symbol in PAIR_KEYS]
    if record_id == 65:
        return [("ohlc-full", f"{asset}/EUR/1440.parquet") for asset in _ASSETS]
    if record_id == 69:
        return [(dataset, "bars.parquet"), (_R1_PANEL, "marks.parquet")]
    intervals, assets, _ = _shape(record_id)
    files = [(dataset, f"{asset}/EUR/{interval}.parquet") for asset in assets for interval in intervals]
    if record_id == 45:
        files += [("ohlc-15m", f"{asset}/EUR/15.parquet") for asset in assets]
    if record_id == 58:
        files += [(dataset, f"{leg}/240.parquet") for leg in _B4_LEGS]
    return files


def _refuse_late_price_bars(reader: ObservedReader, record_id: int, dataset: str, name: str) -> None:
    """Each file read as the build reads it, whole, so the reader records the one read both make."""
    for held, relpath in _price_files(record_id, dataset):
        try:
            late = reader.read_series(held, relpath).filter(pl.col("ts") >= _FIRST_UNREAD_BAR)["ts"]
        except pl.exceptions.PolarsError as exc:
            raise SubjectError(f"{_b2_over(name, None)}: {held}/{relpath}: {exc}") from exc
        if len(late):
            raise SubjectError(
                f"{_b2_over(name, None)}: {held}/{relpath} holds a bar at {late.min()}, on or after "
                f"{_FIRST_UNREAD_BAR:%Y-%m-%d %H:%M} UTC, past every registered record's returns"
            )


_STRESS_RUNGS = (("1_5x", 1.5), ("2x", 2.0))


def _stressed(axis: dict, cost: float) -> dict:
    return {
        f"cost_stress_{label}_sharpe_ann": stressed_sharpe(axis, cost_multiplier=multiplier, cost_per_side=cost)
        for label, multiplier in _STRESS_RUNGS
    }


def _record33_figures(reader: ObservedReader, dataset: str, cols: tuple[Column, ...]) -> list[dict]:
    out = []
    for column in cols:
        result = _combined_result(reader, dataset, None, config=column.keywords["config"])
        net = result.net_of_cost
        per_period = sharpe(net)
        rungs = result.governor.rung_bars
        out.append(
            {
                "sharpe_full": sharpe(net, periods_per_year=PPY_DAILY),
                "benchmark_sharpe_full": sharpe(result.benchmark_net_of_cost, periods_per_year=PPY_DAILY),
                "cap_breach_bars": result.cap_breach_bars,
                "max_drawdown": max_drawdown(net),
                "governor_rung_bars_1_0": rungs.get(1.0, 0),
                "governor_rung_bars_0_5": rungs.get(0.5, 0),
                "governor_rung_bars_0_25": rungs.get(0.25, 0),
                "per_period_sharpe": per_period,
                "dsr": deflated_sharpe_ratio(per_period, len(net), 1, 0.0),
            }
        )
    return out


def _record34_figures(reader: ObservedReader, dataset: str, cols: tuple[Column, ...]) -> list[dict]:
    daily_ts, daily_prices = _capturing_union(reader, dataset, 1440, None, None, False)
    var_trials = record34_var_trials()
    return [record34_kill_bar(daily_ts, daily_prices, **column.keywords, var_trials=var_trials) for column in cols]


def _record43_figures(reader: ObservedReader, dataset: str, cols: tuple[Column, ...]) -> list[dict]:
    inputs = _crossfreq_inputs(reader, dataset, None)
    var_trials = a1_family_var_trials_4h()
    out = []
    for column in cols:
        # Record 33 at the column, which `None` has the book build beside it, never the registered pair.
        book = rederive_record43_book(*inputs, **column.keywords, incumbent=None, var_trials=var_trials)
        out.append(book | _stressed(book["stress_axis"], column.keywords["cost_per_side"]))
    return out


def _record44_figures(reader: ObservedReader, dataset: str, cols: tuple[Column, ...]) -> list[dict]:
    inputs = _crossfreq_inputs(reader, dataset, None)
    var_trials = a1_family_var_trials_4h()
    out = []
    for column in cols:
        config, cost, combined = (column.keywords[key] for key in ("config", "cost_per_side", "combined_config"))
        legs = rederive_record44_legs(*inputs, var_trials=var_trials, config=config)
        axis = record44_stress_axis(*inputs, config=config)
        incumbent = rederive_record43_book(*inputs, cost_per_side=cost, combined_config=combined, incumbent=None)
        trial43 = {"incumbent_trial43_sharpe": incumbent["ann_sharpe_noc"], "incumbent_trial43_maxdd": incumbent["maxdd"]}
        out.append(legs | _stressed(axis, cost) | trial43)
    return out


def _record47_figures(reader: ObservedReader, dataset: str, cols: tuple[Column, ...]) -> list[dict]:
    inputs = _crossfreq_inputs(reader, dataset, None)
    var_trials = a1_family_var_trials_4h()
    out = []
    for column in cols:
        config = column.keywords["config"]
        identity = _twelve_leg_identity(reader, dataset, config=config)
        # Record 47 deflated its book's Sharpe at the family's count with itself; the cap and governor counts are the legs'.
        legs = rederive_record44_legs(*inputs, var_trials=var_trials, config=config, n_trials=5)
        out.append(identity | legs)
    return out


def _record_figures(record_id: int, reader: ObservedReader, dataset: str, cols: tuple[Column, ...]) -> list[dict]:
    build = _record_subject(record_id).build
    return [build(reader, dataset, None, **column.keywords) for column in cols]


_FIGURES = {33: _record33_figures, 34: _record34_figures, 43: _record43_figures, 44: _record44_figures, 47: _record47_figures}

_RECORD33_BOOK_KEYS = frozenset(
    {
        "sharpe_full",
        "benchmark_sharpe_full",
        "cap_breach_bars",
        "max_drawdown",
        "governor_rung_bars_1_0",
        "governor_rung_bars_0_5",
        "governor_rung_bars_0_25",
        "per_period_sharpe",
        "dsr",
    }
)
_RECORD34_KILL_BAR_KEYS = frozenset(
    {
        "ann_sharpe_noc",
        "per_period_sharpe",
        "max_drawdown",
        "cost_stress_1_5x_sharpe_ann",
        "var_trials",
        "dsr",
        "dsr_pass",
        "spa_p_value_full",
        "spa_p_value_decisive",
        "spa_pass",
        "cost_stress_pass",
        "worst_slice_relative_pass",
        "n_slices_book_smaller_drawdown",
        "n_slices_compared",
        "passes",
    }
)
_RECORD43_BOOK_KEYS = frozenset(
    {
        "ann_sharpe_noc",
        "ann_sharpe_noc_decisive",
        "bench4h_sharpe_full",
        "bench4h_sharpe_decisive",
        "maxdd",
        "maxdd_pre_governor",
        "cap_breach_bars",
        "governor_engaged_bars",
        "weight_warmup_bars",
        "weight_zero_vol_fallback_bars",
        "spot_drag_pct_yr",
        "per_period_sharpe_4h",
        "record33_sharpe_full",
        "record33_maxdd",
        "criterion_dd_aware",
        "criterion_sharpe_primary",
        "dsr",
    }
)
_RECORD44_LEG_KEYS = frozenset(
    {
        "ann_sharpe_noc",
        "ann_sharpe_noc_decisive",
        "bench4h_sharpe_full",
        "bench4h_sharpe_decisive",
        "maxdd",
        "maxdd_pre_governor",
        "cap_breach_bars",
        "governor_engaged_bars",
        "per_period_sharpe_4h",
        "var_trials_4h",
        "dsr",
        "spa_p_full",
        "spa_p_decisive",
        *(f"spa_grid_b{block}_s{seed}" for block, seed in SPA_GRID),
        "worst_slice_relative_pass",
    }
)
_IDENTITY_KEYS = frozenset(
    {
        "g1_grids",
        "g2_book",
        "g4_btc_legs_zero",
        "criterion_identity",
        "governed_net_max_abs_diff_vs_record44",
        "ungoverned_net_max_abs_diff_vs_record44",
        "eur_targets_max_abs_diff_vs_record44",
        "n_bars_compared_4h",
        "n_target_rows_compared",
        "daily_union_bars",
        "h4_union_bars",
        "cap_breach_bars",
        "governor_engaged_bars",
    }
)
_STRESS_KEYS = frozenset(f"cost_stress_{label}_sharpe_ann" for label, _ in _STRESS_RUNGS)

READ_KEYS: dict[int, frozenset[str]] = {
    33: _RECORD33_BOOK_KEYS,
    34: _RECORD34_KILL_BAR_KEYS,
    43: _RECORD43_BOOK_KEYS | _STRESS_KEYS,
    44: _RECORD44_LEG_KEYS | _STRESS_KEYS | {"incumbent_trial43_sharpe", "incumbent_trial43_maxdd"},
    47: _IDENTITY_KEYS | _RECORD44_LEG_KEYS,
    **{record_id: _record_subject(record_id).metric_keys for record_id in RECORD_SUBJECTS if record_id != 33},
}

_SPA_BELOW = 0.05
# Record 33's adopt rule: a drawdown within the budget and a Sharpe at or above its benchmark's.
_RECORD33_DRAWDOWN_BUDGET = 0.15

_Leg = tuple[str, Callable[[dict], bool]]


def _flag(key: str) -> _Leg:
    """A 0/1 figure the build returns, stored once under its own name."""
    return key, lambda m: bool(m[key])


def _on(key: str) -> _Leg:
    return f"leg_{key}", lambda m: bool(m[key])


def _above(key: str, line: float) -> _Leg:
    return f"leg_{key}", lambda m: m[key] > line


def _at_least(key: str, line: float) -> _Leg:
    return f"leg_{key}", lambda m: m[key] >= line


def _below(key: str, line: float) -> _Leg:
    return f"leg_{key}", lambda m: m[key] < line


def _any_year(key: str) -> _Leg:
    return f"leg_{key}", lambda m: any(m[key].values())


def _record44_spa(m: dict) -> bool:
    return all(m[key] < _SPA_BELOW for key in ("spa_p_decisive", *(f"spa_grid_b{block}_s{seed}" for block, seed in SPA_GRID)))


_RECORD44_BAR = (
    ("spa_pass", _record44_spa),
    ("dsr_pass", lambda m: m["dsr"] > DSR_PASS_THRESHOLD),
    _flag("worst_slice_relative_pass"),
    ("cost_stress_pass", lambda m: m["cost_stress_1_5x_sharpe_ann"] > 0),
)


def _record44_dd_aware(m: dict) -> bool:
    """Record 44's drawdown-aware branch against record 43 at the column: a Sharpe within the tolerance of its, and a
    drawdown lower by the margin."""
    return (
        abs(m["ann_sharpe_noc"] - m["incumbent_trial43_sharpe"]) <= DD_AWARE_SHARPE_TOLERANCE
        and m["maxdd"] <= m["incumbent_trial43_maxdd"] - DD_AWARE_MAXDD_MARGIN
    )


def _record44_sharpe_primary(m: dict) -> bool:
    return m["ann_sharpe_noc"] >= m["incumbent_trial43_sharpe"] and all(predicate(m) for _, predicate in _RECORD44_BAR)


def _b1_trial_legs(stamps: str, cut: _Leg) -> tuple[_Leg, ...]:
    return (
        _on("arm_a_passes"),
        _on(stamps),
        _on("passes"),
        _above("head_to_head_mean_outperf_full", 0),
        cut,
        _below("head_to_head_spa_p_full", _SPA_BELOW),
        _below("spa_p_decisive_b102_s42", _SPA_BELOW),
    )


def _primary_legs(engaged: _Leg, *more: _Leg) -> tuple[_Leg, ...]:
    return (
        _on("arm_a_passes"),
        engaged,
        _on("passes"),
        _above("head_to_head_mean_outperf_primary", 0),
        _below("head_to_head_spa_p_primary", _SPA_BELOW),
        *more,
    )


_B1_RECORD_LEGS = (
    _on("passes"),
    _above("head_to_head_mean_outperf_2016", 0),
    _below("head_to_head_spa_p_2016", _SPA_BELOW),
    _at_least("turnover_reduction_pct", 20),
)
_TURNOVER_CUT = ("leg_turnover_b", lambda m: m["turnover_b"] < m["turnover_a"])
_REENTRY_BOUND = _at_least("max_drawdown_reduction_pct", -20.0)
_S1_LEGS = (
    _on("arm_a_passes"),
    _on("passes"),
    _above("head_to_head_mean_outperf_primary", 0),
    _below("head_to_head_spa_p_primary", _S1_SPA_BELOW),
    ("leg_max_drawdown_primary", lambda m: m["max_drawdown_primary"] <= _S1_DRAWDOWN_BOUND * m["arm_a_max_drawdown_primary"]),
)

# Each record's legs, the comparisons of the rule it names, each a predicate over one column's figures.
LEGS: dict[int, tuple[_Leg, ...]] = {
    33: (
        ("leg_max_drawdown", lambda m: m["max_drawdown"] <= _RECORD33_DRAWDOWN_BUDGET),
        ("leg_sharpe_full", lambda m: m["sharpe_full"] >= m["benchmark_sharpe_full"]),
    ),
    34: tuple(_flag(key) for key in ("dsr_pass", "spa_pass", "cost_stress_pass", "worst_slice_relative_pass")),
    43: (_flag("criterion_dd_aware"), _flag("criterion_sharpe_primary")),
    44: (*_RECORD44_BAR, ("criterion_dd_aware", _record44_dd_aware), ("criterion_sharpe_primary", _record44_sharpe_primary)),
    45: _B1_RECORD_LEGS,
    46: _B1_RECORD_LEGS,
    47: (_flag("g1_grids"), _flag("g2_book"), _flag("g4_btc_legs_zero")),
    48: _b1_trial_legs("stamps_weights_differ", _TURNOVER_CUT),
    49: _b1_trial_legs("stamps_directions_differ", _TURNOVER_CUT),
    50: _b1_trial_legs("hourly_closes_directions_differ", _above("max_drawdown_reduction_pct", 1e-6)),
    51: (
        _on("arm_a_passes"),
        _any_year("engaged_per_year"),
        _on("passes"),
        _above("head_to_head_mean_outperf_2021", 0),
        _above("max_drawdown_reduction_pct", 1e-6),
        _below("head_to_head_spa_p_2021", _SPA_BELOW),
    ),
    **dict.fromkeys((52, 53, 54, 57), _primary_legs(_any_year("engaged_per_year"), _above("max_drawdown_reduction_pct", 1e-6))),
    **dict.fromkeys((55, 56), _primary_legs(_any_year("engaged_per_year"), _REENTRY_BOUND)),
    58: _primary_legs(("leg_ratio_held_per_year", lambda m: any(*held.values() for held in m["ratio_held_per_year"].values()))),
    **dict.fromkeys((60, 61), _primary_legs(_on("stamps_positions_differ"))),
    62: _primary_legs(_any_year("overlay_per_year")),
    64: (
        ("leg_registered_basis_returns", lambda m: m["registered_basis_returns"] == RECORD_47_RETURNS),
        ("leg_registered_basis_sharpe", lambda m: abs(m["registered_basis_sharpe"] - RECORD_47_SHARPE) < SHARPE_TOLERANCE),
        _on("passes"),
    ),
    65: _primary_legs(_any_year("reentered_per_year"), _REENTRY_BOUND),
    67: _S1_LEGS,
    68: _S1_LEGS,
    69: (_above("t_net", _R1_LINE), _above("t_rest", _R1_LINE)),
}


def leg_keys(record_id: int) -> frozenset[str]:
    return frozenset(name for name, _ in LEGS[record_id])


def _record33_rule(m: dict) -> str:
    return (
        "adopt" if m["max_drawdown"] <= _RECORD33_DRAWDOWN_BUDGET and m["sharpe_full"] >= m["benchmark_sharpe_full"] else "reject"
    )


def _record34_rule(m: dict) -> str:
    return "adopt" if all(predicate(m) for _, predicate in LEGS[34]) else "reject"


def _record43_rule(m: dict) -> str | None:
    """With the drawdown-aware criterion off and the Sharpe-primary on, the word rests on the kill bar, which is not read."""
    if m["criterion_dd_aware"]:
        return "adopt"
    if not m["criterion_sharpe_primary"]:
        return "reject"
    return None


def _record44_rule(m: dict) -> str:
    return "adopt" if _record44_dd_aware(m) or _record44_sharpe_primary(m) else "reject"


def _record47_rule(m: dict) -> str:
    return "adopt" if m["criterion_identity"] else "reject"


# Arm A's figures as registered, which S1's rule checks to know its instrument rebuilt record 47's book at the registered
# cost: at another cost they move, and the word is the rule's on the rest.
_S1_INSTRUMENT_AT_REGISTRATION = {
    "arm_a_returns": RECORD_47_RETURNS,
    "arm_a_ann_sharpe_noc": RECORD_47_SHARPE,
    "trial_1_contribution_pct_nav_yr": _S1_TRIAL_67_CONTRIBUTION,
}


def _at_registered_instrument(verdict: Callable[[dict], str | None]) -> Callable[[dict], str | None]:
    def rule(m: dict) -> str | None:
        return verdict(m | _S1_INSTRUMENT_AT_REGISTRATION)

    return rule


# Each a function of a column's figures, never of the stored leg keys, so it judges the registry's own figures too.
RULES: dict[int, Callable[[dict], str | None]] = {
    33: _record33_rule,
    34: _record34_rule,
    43: _record43_rule,
    44: _record44_rule,
    45: _b1_record_matrix,
    46: _b1_record_matrix,
    47: _record47_rule,
    **{record_id: _record_subject(record_id).verdict for record_id in RECORD_SUBJECTS if record_id >= 48},
    **{record_id: _at_registered_instrument(_record_subject(record_id).verdict) for record_id in (67, 68)},
}


def column_words(metrics: dict, record_id: int) -> dict[str, str | None]:
    words = {}
    for column in columns(record_id):
        prefix = f"{column.name}_"
        words[column.name] = RULES[record_id]({key.removeprefix(prefix): v for key, v in metrics.items() if key.startswith(prefix)})
    return words


def _build(record_id: int, reader: ObservedReader, dataset: str, window: tuple[str, str] | None, as_of: str | None) -> dict:
    name = f"tier6-{record_id}"
    if window is not None:
        raise SubjectError(f"{_b2_over(name, window)}: it reads each record's full history; drop --window")
    if as_of is not None:
        raise SubjectError(f"{_b2_over(name, None)}: it reads each record's full history; drop --as-of")
    _refuse_late_price_bars(reader, record_id, dataset, name)
    cols = columns(record_id)
    try:
        if record_id in _FIGURES:
            built = _FIGURES[record_id](reader, dataset, cols)
        else:
            built = _record_figures(record_id, reader, dataset, cols)
    except SubjectError as exc:
        raise SubjectError(f"{_b2_over(name, None)}: {exc}") from exc
    metrics = {}
    for column, figures in zip(cols, built, strict=True):
        read = {key: figures[key] for key in sorted(READ_KEYS[record_id])}
        legs = {leg: int(predicate(read)) for leg, predicate in LEGS[record_id]}
        metrics |= {f"{column.name}_{key}": value for key, value in (read | legs).items()}
    return metrics


def _tier6_build(record_id: int) -> Callable[..., dict]:
    def build(
        reader: ObservedReader,
        dataset: str,
        window: tuple[str, str] | None,
        as_of: str | None = None,
        accept_holes: bool = False,
    ) -> dict:
        return _build(record_id, reader, dataset, window, as_of)

    return build


def _subject(record_id: int) -> Subject:
    intervals, assets, seeds = _shape(record_id)
    keys = READ_KEYS[record_id] | leg_keys(record_id)
    return Subject(
        f"tier6-{record_id}",
        intervals,
        assets,
        _tier6_build(record_id),
        spec=_SPEC,
        metric_keys=frozenset(f"{column.name}_{key}" for column in columns(record_id) for key in keys),
        seeds=seeds,
    )


TIER6_SUBJECTS: dict[str, Subject] = {f"tier6-{record_id}": _subject(record_id) for record_id in _RECORD_IDS}
