"""The control of the second batch's Tier 6 readings (docs/specs/00183-tier6-second-batch-design.md): for each of
records 17–32 and 35–42 it builds every combination of its group's declared candidates at the registered 0.006 a side,
matches each combination's tested figures with the registry's stored figures and its notes' figures, and names the
combinations that reproduce every one. A tie is built again at the two Tier 6 columns and read only if its combinations
agree there; the matched combinations are printed as the literal the subjects module takes.

Run as `uv run python -m cli.research.tier6_batch2_control <mode>`. The module's import reads no file, nor do
`stored_keys`, `record_gaps` and `grid`, which the subjects module calls at import in an image with no `docs/`; every
other function that needs the registry reads it when called.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import re
import subprocess
import sys
from collections import Counter
from dataclasses import replace
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple

import polars as pl

from cli.ohlc.dataset import read_parquet
from cli.portfolio.a_family_books import (
    POSTWARMUP_START,
    gated_b1_net,
    group_a_figures,
    group_a_inputs,
    group_b_figures,
    group_b_inputs,
    group_d_figures,
    group_d_inputs,
    group_e_figures,
    group_e_inputs,
    registered_var_trials,
)
from cli.portfolio.record35_book import record35_figures, record35_inputs
from cli.portfolio.record35_book import registered_var_trials as record35_var_trials
from cli.portfolio.record43_book import ASSETS, COST_PER_SIDE, DECISIVE_START, PPY_DAILY, QA_BUILDER_TOLERANCE, btc_forward_filled
from cli.portfolio.record44_legs import REGISTRY_PATH, load_union
from cli.registry import TrialRegistry
from cli.registry.record import TrialRecord
from cli.research.subject_core import _RECORD44_CONFIG
from cli.research.subjects_tier6 import _FIRST_UNREAD_BAR, SPOT_MAKER_FEE, SPOT_TAKER_FEE
from cli.validation import reality_check_pvalue, sharpe

_REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_ROOT = _REPO_ROOT / "data" / "ohlc-full"
SPEC = "docs/specs/00183-tier6-second-batch-design.md"

RECORDS: tuple[int, ...] = (17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 35, 36, 37, 38, 39, 40, 41, 42)
GROUP_OF: dict[int, str] = {
    **dict.fromkeys(range(17, 25), "A"),
    **dict.fromkeys(range(25, 33), "B"),
    35: "C",
    **dict.fromkeys(range(36, 40), "D"),
    **dict.fromkeys(range(40, 43), "E"),
}
INTERVAL_OF: dict[str, int] = {"A": 1440, "B": 1440, "C": 1440, "D": 240, "E": 1440}

# Each Tier 6 column's cost: the registered spot config with its fee moved and its spread allowance kept.
COLUMN_COSTS: dict[str, float] = {
    "maker": replace(_RECORD44_CONFIG, fee_per_side=SPOT_MAKER_FEE).cost_per_side,
    "taker": replace(_RECORD44_CONFIG, fee_per_side=SPOT_TAKER_FEE).cost_per_side,
}


class Gap(NamedTuple):
    """A keyword-only parameter of its group's figures function, and its candidates 1 and 2."""

    keyword: str
    candidates: tuple[str, str]


GAPS: dict[str, tuple[Gap, ...]] = {
    "A": (Gap("a_gross", ("positions", "book_base")),),
    "B": (Gap("b_maxdd", ("zero_fee", "net")), Gap("b_bench2014", ("zero_fee", "net"))),
    "C": (
        Gap("c_grid", ("forward_filled", "raw")),
        Gap("c_governed", ("multiplier_times_net", "governed_positions")),
        Gap("c_stress", ("extra_on_book", "rebuilt")),
        Gap("c_stress_final", ("as_governed", "multiplier_times_net")),
        Gap("c_year", ("start", "close")),
    ),
    "D": (Gap("d_maxdd", ("net", "zero_fee")), Gap("d_year", ("start", "close")), Gap("d_seed_block", ("b30", "b102"))),
    "E": (Gap("e_sharpe", ("series", "offset_mean")), Gap("e_year", ("start", "close"))),
}


def record_gaps(record_id: int) -> tuple[Gap, ...]:
    """The gaps one of the record's tested figures reads: its group's, but record 36 stores no seed-stability p-value."""
    gaps = GAPS[GROUP_OF[record_id]]
    if record_id == 36:
        return tuple(gap for gap in gaps if gap.keyword != "d_seed_block")
    return gaps


def grid(record_id: int) -> tuple[tuple[int, ...], ...]:
    """Each combination of candidate numbers over `record_gaps`, in their order. Record 35's `c_stress_final` is read
    only at `c_governed`'s 2 and `c_stress`'s 1, so its 2 is in no other combination."""
    gaps = record_gaps(record_id)
    combinations = itertools.product(*((1, 2) for _ in gaps))
    if GROUP_OF[record_id] == "C":
        at = {gap.keyword: i for i, gap in enumerate(gaps)}
        combinations = (
            c for c in combinations if c[at["c_stress_final"]] == 1 or (c[at["c_governed"]] == 2 and c[at["c_stress"]] == 1)
        )
    return tuple(combinations)


def grid_part(record_id: int, i: int, n: int) -> tuple[tuple[int, ...], ...]:
    """The `i`th, from 1, of `n` contiguous slices of `grid`, in its order."""
    if not 1 <= i <= n:
        raise ValueError(f"a part is i/n with 1 <= i <= n, got {i}/{n}")
    combinations = grid(record_id)
    return combinations[(i - 1) * len(combinations) // n : i * len(combinations) // n]


def _registered(record_id: int) -> TrialRecord:
    return next(r for r in TrialRegistry(REGISTRY_PATH).records if r.trial_id == record_id)


def registered_dataset_hash(record_id: int) -> str:
    return _registered(record_id).dataset_hash


# A daily group's DSR deflates at its family's total count, not each record's `n_trials_in_family`.
_FAMILY_TOTALS = {"A": 24, "B": 32}
_D_VARIANT = re.compile(r"A2-donchian-4h-(\d+)-(\d+)-(\d+)-v(\d{3})")
_E_VARIANT = re.compile(r"A2-donchian-hold-C(\d+)-(\d+)-(\d+)-(\d+)-v012")


def record_config(record_id: int) -> dict:
    """The keywords the record's inputs function takes, read from its registry record's keys or variant, and `n_trials`,
    the count its DSR deflates at; record 35's figures function deflates at its 2 itself."""
    record = _registered(record_id)
    metrics = record.metrics
    match GROUP_OF[record_id]:
        case "A":
            return {"short_band": metrics["short_band"], "target_vol": metrics["target_vol"], "n_trials": _FAMILY_TOTALS["A"]}
        case "B":
            return {
                "lookbacks": (metrics["lb_min"], metrics["lb_mid"], metrics["lb_max"]),
                "short_on": bool(metrics["short_on"]),
                "target_vol": metrics["target_vol"],
                "n_trials": _FAMILY_TOTALS["B"],
            }
        case "C":
            return {"n_trials": record.n_trials_in_family}
        case "D":
            *lookbacks, vol = _D_VARIANT.fullmatch(record.variant).groups()
            return {
                "lookbacks": tuple(int(x) for x in lookbacks),
                "target_vol": int(vol) / 100,
                "n_trials": record.n_trials_in_family,
            }
        case _:
            cadence, *lookbacks = _E_VARIANT.fullmatch(record.variant).groups()
            return {"lookbacks": tuple(int(x) for x in lookbacks), "cadence": int(cadence), "n_trials": record.n_trials_in_family}


# The figures a reading stores at each column: each group's metric keys, `governor_occupancy` as its three counts, then
# its benchmark's figures and the legs of its record's rule that are no metric key.
_GROUP_KEYS: dict[str, tuple[str, ...]] = {
    "A": (
        "ann_sharpe",
        "cost_pass",
        "dsr",
        "dsr_pass",
        "margin_carry_drag_pct_yr",
        "max_drawdown",
        "net_of_cost_sharpe",
        "passes",
        "per_period_sharpe",
        "short_band",
        "spa_p_value",
        "spa_pass",
        "target_vol",
        "worst_slice_pass",
        "worst_slice_sharpe",
        "gated_b1_net_sharpe",
        "leg_net_of_cost_ge_gated_b1",
    ),
    "B": (
        "ann_sharpe",
        "cost_pass",
        "dsr",
        "dsr_pass",
        "killbar_passes",
        "lb_max",
        "lb_mid",
        "lb_min",
        "margin_drag_pct_yr",
        "max_drawdown",
        "net_of_cost_beats",
        "net_of_cost_sharpe",
        "net_of_cost_sharpe_postwarmup",
        "net_of_cost_spa_p",
        "per_period_sharpe",
        "short_on",
        "spa_p_value",
        "spa_pass",
        "spot_drag_pct_yr",
        "target_vol",
        "worst_slice_pass",
        "worst_slice_sharpe",
        "gated_b1_net_sharpe",
        "gated_b1_net_sharpe_postwarmup",
        "gated_b1_2014_pp_sharpe",
        "leg_net_of_cost_ge_gated_b1",
    ),
    "C": (
        "ann_vol",
        "cap_breach_bars",
        "cost_stress_1_5x_sharpe_ann",
        "cost_stress_2x_sharpe_ann",
        "cost_stress_pass",
        "criterion_b_maxdd_le_15pct",
        "criterion_c_sharpe_ge_record33",
        "decisive_start",
        "dsr",
        "dsr_pass",
        "governor_occupancy_0_25",
        "governor_occupancy_0_5",
        "governor_occupancy_1_0",
        "max_drawdown",
        "mean_w_A",
        "n_resamples",
        "n_slices_compared",
        "passes",
        "record33_max_drawdown",
        "record33_sharpe_full",
        "sharpe_full",
        "sharpe_post_warmup",
        "spa_p_value_decisive",
        "spa_p_value_full",
        "spa_pass",
        "worst_slice_relative_pass",
        "benchmark_net_sharpe_full",
        "benchmark_net_sharpe_decisive",
    ),
    "D": (
        "ann_sharpe_noc",
        "ann_sharpe_noc_decisive",
        "cost_stress_pass",
        "decisive_start",
        "dsr_corrected",
        "dsr_pass",
        "max_drawdown",
        "n_resamples",
        "passes",
        "per_period_sharpe_4h",
        "spa_p_decisive_b102",
        "spa_p_decisive_b30",
        "spa_pass",
        "spot_drag_pct_yr",
        "worst_slice_relative_pass",
        "benchmark_net_sharpe_full",
        "benchmark_net_sharpe_decisive",
        "benchmark_max_drawdown",
    ),
    "E": (
        "ann_sharpe_noc",
        "ann_sharpe_noc_decisive",
        "cost_stress_pass",
        "decisive_start",
        "dsr",
        "dsr_pass",
        "n_resamples",
        "passes",
        "spa_p_decisive",
        "spa_p_full",
        "spa_pass",
        "spot_drag_pct_yr",
        "worst_slice_relative_pass",
        "benchmark_net_sharpe_full",
        "benchmark_net_sharpe_decisive",
    ),
}
# Group D's keys where `d_seed_block` is in the grid: the two seed-stability p-values and the adopt rule's three SPA legs.
_D_SEED_BLOCK_KEYS = ("spa_p_seed1234", "spa_p_seed7", "leg_spa_b102", "leg_spa_seed7", "leg_spa_seed1234")
_OCCUPANCY_LEVELS = {"governor_occupancy_0_25": "0.25", "governor_occupancy_0_5": "0.5", "governor_occupancy_1_0": "1.0"}


def stored_keys(record_id: int) -> tuple[str, ...]:
    keys = _GROUP_KEYS[GROUP_OF[record_id]]
    if any(gap.keyword == "d_seed_block" for gap in record_gaps(record_id)):
        return keys + _D_SEED_BLOCK_KEYS
    return keys


def stored_figures(figures: dict, record_id: int) -> dict[str, float | int]:
    return {
        key: figures["governor_occupancy"][_OCCUPANCY_LEVELS[key]] if key in _OCCUPANCY_LEVELS else figures[key]
        for key in stored_keys(record_id)
    }


def parted(figures_by_combination: dict[tuple[int, ...], dict], record_id: int) -> tuple[str, ...]:
    """The stored keys at which two combinations' figures are not equal, sorted; empty when they agree."""
    stored = [stored_figures(figures, record_id) for figures in figures_by_combination.values()]
    return tuple(sorted(key for key in stored_keys(record_id) if any(s[key] != stored[0][key] for s in stored[1:])))


def record_inputs(
    record_id: int, ts: list[datetime], prices: dict[str, list[float | None]], *, cost_per_side: float = COST_PER_SIDE
):
    """The record's group inputs at its configuration and `cost_per_side`, on the union `ts` and `prices` of its interval."""
    config = {key: value for key, value in record_config(record_id).items() if key != "n_trials"}
    match GROUP_OF[record_id]:
        case "A":
            return group_a_inputs(ts, prices, **config, cost_per_side=cost_per_side)
        case "B":
            return group_b_inputs(ts, prices, **config, cost_per_side=cost_per_side)
        case "C":
            return record35_inputs(ts, prices, **config, cost_per_side=cost_per_side)
        case "D":
            return group_d_inputs(ts, prices, **config, cost_per_side=cost_per_side)
        case _:
            return group_e_inputs(ts, prices, **config, cost_per_side=cost_per_side)


def record_figures(record_id: int, inputs, combination: tuple[int, ...]) -> dict:
    """One combination's figures: each gap's candidate number named, the DSR at the record's count and its group's
    registered dispersion."""
    named = {gap.keyword: dict(zip((1, 2), gap.candidates))[c] for gap, c in zip(record_gaps(record_id), combination, strict=True)}
    group = GROUP_OF[record_id]
    if group == "C":
        return record35_figures(inputs, **named, var_trials=record35_var_trials())
    dispersion = {"n_trials": record_config(record_id)["n_trials"], "var_trials": registered_var_trials(group)}
    match group:
        case "A":
            return group_a_figures(inputs, **named, **dispersion)
        case "B":
            return group_b_figures(inputs, **named, **dispersion)
        case "D":
            return group_d_figures(inputs, **{"d_seed_block": None, **named}, **dispersion)
        case _:
            return group_e_figures(inputs, **named, **dispersion)


class NotesFigure(NamedTuple):
    """A figure a record's notes state: `values` as `text` writes them, in its unit, one a key, or a range's two ends;
    `scales` the factor that puts each key's figure in that unit."""

    text: str
    keys: tuple[str, ...]
    values: tuple[object, ...]
    decimals: int
    scales: tuple[float, ...]
    kind: str  # "value", "range" or "exact"


def _one(text: str, key: str, value: float, decimals: int, scale: float = 1) -> NotesFigure:
    return NotesFigure(text, (key,), (value,), decimals, (scale,), "value")


_GATED_B1_NET = _one("gated-B1 1.047", "gated_b1_net_sharpe", 1.047, 3)
_GATED_B1_2014 = _one("gated-B1 2014 pp-Sharpe -0.1084", "gated_b1_2014_pp_sharpe", -0.1084, 4)
_D_P_KEYS = ("spa_p_decisive_b30", "spa_p_decisive_b102", "spa_p_seed7", "spa_p_seed1234")
_D_NOTES = (
    _one("bench noc 1.2128 full", "benchmark_net_sharpe_full", 1.2128, 4),
    _one("1.2447 decisive", "benchmark_net_sharpe_decisive", 1.2447, 4),
    _one("maxDD 19.4%", "benchmark_max_drawdown", 19.4, 1, 100),
    NotesFigure("0.91-0.95", ("dsr_var33_undivided",), (0.91, 0.95), 2, (1,), "range"),
)
_E_BENCH_WORST = NotesFigure(
    "bench worst 2022=-0.0893", ("worst_benchmark_slice", "worst_benchmark_sharpe"), ("2022", -0.0893), 4, (1, 1), "value"
)
_E_QA = _one("QA 1.2455", "benchmark_net_sharpe_full", 1.2455, 4)
_E_SMALLER_DD = ("n_slices_book_smaller_drawdown", "n_compared")
_E_BOOK_WORST = ("worst_book_slice", "worst_book_sharpe")

# Each record's notes figures about its own book or its benchmark at the registered cost; a family figure is none.
NOTES_FIGURES: dict[int, tuple[NotesFigure, ...]] = {
    17: (_one("net-of-cost 0.400", "net_of_cost_sharpe", 0.400, 3), _GATED_B1_NET),
    18: (_one("net-of-cost 0.417", "net_of_cost_sharpe", 0.417, 3), _GATED_B1_NET),
    19: (_one("net-of-cost 0.444", "net_of_cost_sharpe", 0.444, 3), _GATED_B1_NET),
    20: (_one("net-of-cost 0.461", "net_of_cost_sharpe", 0.461, 3), _GATED_B1_NET),
    21: (_one("net-of-cost 0.535", "net_of_cost_sharpe", 0.535, 3), _GATED_B1_NET),
    22: (_one("net-of-cost 0.549", "net_of_cost_sharpe", 0.549, 3), _GATED_B1_NET),
    23: (_one("net-of-cost 0.474", "net_of_cost_sharpe", 0.474, 3), _GATED_B1_NET),
    24: (_one("net-of-cost 0.493", "net_of_cost_sharpe", 0.493, 3), _GATED_B1_NET),
    25: (_GATED_B1_2014,),
    26: (_GATED_B1_2014,),
    27: (
        _GATED_B1_2014,
        _one("short margin carry 6.24%/yr", "margin_drag_pct_yr", 6.24, 2),
        _one("net-of-cost Sharpe to 0.702", "net_of_cost_sharpe", 0.702, 3),
    ),
    28: (
        _GATED_B1_2014,
        _one("short margin carry 7.42%/yr", "margin_drag_pct_yr", 7.42, 2),
        _one("net-of-cost Sharpe to 0.698", "net_of_cost_sharpe", 0.698, 3),
    ),
    29: (_GATED_B1_2014,),
    30: (_GATED_B1_2014,),
    31: (
        _GATED_B1_2014,
        _one("short margin carry 7.33%/yr", "margin_drag_pct_yr", 7.33, 2),
        _one("net-of-cost Sharpe to 0.614", "net_of_cost_sharpe", 0.614, 3),
    ),
    32: (
        _GATED_B1_2014,
        _one("short margin carry 8.50%/yr", "margin_drag_pct_yr", 8.50, 2),
        _one("net-of-cost Sharpe to 0.623", "net_of_cost_sharpe", 0.623, 3),
    ),
    35: (
        _one("Sharpe 1.3135", "sharpe_full", 1.3135, 4),
        _one("record 33's 1.3263", "record33_sharpe_full", 1.3263, 4),
        _one("maxDD 12.47%", "max_drawdown", 12.47, 2, 100),
        _one("record 33's 14.49%", "record33_max_drawdown", 14.49, 2, 100),
    ),
    36: (
        *_D_NOTES,
        NotesFigure("0.0620/0.0655", ("spa_p_decisive_b30", "spa_p_decisive_b102"), (0.0620, 0.0655), 4, (1, 1), "value"),
    ),
    37: _D_NOTES,
    38: (
        *_D_NOTES,
        NotesFigure("0.040-0.044", _D_P_KEYS, (0.040, 0.044), 3, (1, 1, 1, 1), "range"),
        _one("spot drag 4.7%/yr", "spot_drag_pct_yr", 4.7, 1, 100),
    ),
    39: (
        *_D_NOTES,
        NotesFigure(
            "1.3585 full / 1.3317 decisive", ("ann_sharpe_noc", "ann_sharpe_noc_decisive"), (1.3585, 1.3317), 4, (1, 1), "value"
        ),
        NotesFigure("p 0.0065-0.0110", _D_P_KEYS, (0.0065, 0.0110), 4, (1, 1, 1, 1), "range"),
    ),
    40: (
        _one("decisive 0.0545", "spa_p_decisive", 0.0545, 4),
        _one("decisive 1.1099", "ann_sharpe_noc_decisive", 1.1099, 4),
        _one("bench 1.2781", "benchmark_net_sharpe_decisive", 1.2781, 4),
        NotesFigure("beats_benchmark_worst=True", ("beats_benchmark_worst",), (True,), 0, (1,), "exact"),
        NotesFigure("book worst 2018=-0.0738", _E_BOOK_WORST, ("2018", -0.0738), 4, (1, 1), "value"),
        _E_BENCH_WORST,
        _one("delta 0.0155", "worst_slice_sharpe_delta", 0.0155, 4),
        NotesFigure("book smaller DD 1/11", _E_SMALLER_DD, (1, 11), 0, (1, 1), "exact"),
        _E_QA,
    ),
    41: (
        NotesFigure("beats_benchmark_worst=False", ("beats_benchmark_worst",), (False,), 0, (1,), "exact"),
        NotesFigure("book worst 2018=-0.1451", _E_BOOK_WORST, ("2018", -0.1451), 4, (1, 1), "value"),
        _E_BENCH_WORST,
        _one("delta -0.0558", "worst_slice_sharpe_delta", -0.0558, 4),
        NotesFigure("book smaller DD 1/11", _E_SMALLER_DD, (1, 11), 0, (1, 1), "exact"),
        _E_QA,
    ),
    42: (
        _one("1.4348 full", "ann_sharpe_noc", 1.4348, 4),
        NotesFigure("beats_benchmark_worst=False", ("beats_benchmark_worst",), (False,), 0, (1,), "exact"),
        NotesFigure("book worst 2018=-0.1375", _E_BOOK_WORST, ("2018", -0.1375), 4, (1, 1), "value"),
        _E_BENCH_WORST,
        _one("delta -0.0482", "worst_slice_sharpe_delta", -0.0482, 4),
        NotesFigure("book smaller DD 2/11", _E_SMALLER_DD, (2, 11), 0, (1, 1), "exact"),
        _E_QA,
    ),
}


def tested(record_id: int) -> dict[str, object]:
    """Every metric key of the registry record with its stored value, read when called, then each notes figure by its
    text."""
    return dict(_registered(record_id).metrics) | {entry.text: entry for entry in NOTES_FIGURES[record_id]}


def at_stored_precision(value: float | int, stored: float | int) -> bool:
    """A float rounded to four places, or to the decimals its stored value's `repr` carries where those are more; any
    other value exactly. tests/test_record44_legs.py's rule."""
    if isinstance(value, float):
        return round(value, max(4, -Decimal(repr(stored)).as_tuple().exponent)) == stored
    return value == stored


# Records 17–32's p-values are (1 + a count) / (resamples + 1), a lattice a rebuild lands on exactly or misses.
_LATTICE_RECORDS = range(17, 33)
_LATTICE_KEYS = ("spa_p_value", "net_of_cost_spa_p")


def _matches(record_id: int, key: str, value: object, stored: object) -> bool:
    if isinstance(stored, bool) or not isinstance(stored, float):
        return value == stored
    if record_id in _LATTICE_RECORDS and key in _LATTICE_KEYS:
        return value == stored
    if -Decimal(repr(stored)).as_tuple().exponent >= 12:
        return abs(value - stored) <= QA_BUILDER_TOLERANCE
    return at_stored_precision(value, stored)


def _in_text_unit(figures: dict, entry: NotesFigure) -> tuple[object, ...]:
    return tuple(
        figures[key] * scale if isinstance(figures[key], (int, float)) and not isinstance(figures[key], bool) else figures[key]
        for key, scale in zip(entry.keys, entry.scales, strict=True)
    )


def _notes_hold(values: tuple[object, ...], entry: NotesFigure) -> bool:
    if entry.kind == "range":
        low, high = entry.values
        return all(low <= round(value, entry.decimals) <= high for value in values)
    if entry.kind == "exact":
        return values == entry.values
    return all(
        round(value, entry.decimals) == written if isinstance(written, float) else value == written
        for value, written in zip(values, entry.values, strict=True)
    )


def missed(figures: dict, record_id: int) -> dict[str, tuple[object, object]]:
    """Each tested figure the combination's `figures` do not reproduce, with its computed and stored values; empty on a
    match."""
    out: dict[str, tuple[object, object]] = {}
    for key, stored in tested(record_id).items():
        if isinstance(stored, NotesFigure):
            values = _in_text_unit(figures, stored)
            if not _notes_hold(values, stored):
                out[key] = (values, stored.values)
        elif not _matches(record_id, key, figures[key], stored):
            out[key] = (figures[key], stored)
    return out


class Outcome(NamedTuple):
    kind: str  # "unique", "tie" or "none"
    combinations: tuple[tuple[int, ...], ...]


def outcome(misses: dict[tuple[int, ...], dict]) -> Outcome:
    """The combinations that miss no tested figure, in grid order: one is unique, two or more a tie."""
    matching = tuple(sorted(c for c, missing in misses.items() if not missing))
    if len(matching) == 1:
        return Outcome("unique", matching)
    if matching:
        return Outcome("tie", matching)
    return Outcome("none", ())


def weak_digest(root: Path, interval: int) -> str:
    """The registered `dataset_hash` recipe for one interval: each asset's bar count, first and last stamps and closes,
    sorted and joined, then hashed; a weak digest, not every byte."""
    parts = []
    for asset in ASSETS:
        frame = read_parquet(root / asset / "EUR" / f"{interval}.parquet")
        parts.append(f"{asset}:{len(frame)}:{frame['ts'][0]}:{frame['ts'][-1]}:{frame['close'][0]}:{frame['close'][-1]}")
    return hashlib.sha256("|".join(sorted(parts)).encode()).hexdigest()


def instrument_checks(
    daily_ts: list[datetime], daily_prices: dict[str, list[float | None]]
) -> dict[str, tuple[float, float, bool]]:
    """Gated-B1's annualized Sharpes at zero fee and at the registered cost, over the full window and over k >= 200, each
    with its written value and whether it matches at four decimals; BTC forward-filled first."""
    prices_ff = btc_forward_filled(daily_prices)
    zero_fee = gated_b1_net(prices_ff, cost_per_side=0.0)
    net = gated_b1_net(prices_ff, cost_per_side=COST_PER_SIDE)
    values = {
        "gated_b1_zero_fee_sharpe": (sharpe(zero_fee) * math.sqrt(PPY_DAILY), 1.2441),
        "gated_b1_net_sharpe": (sharpe(net) * math.sqrt(PPY_DAILY), 1.0471),
        "gated_b1_net_sharpe_postwarmup": (sharpe(net[POSTWARMUP_START:]) * math.sqrt(PPY_DAILY), 1.0708),
    }
    return {name: (value, stored, at_stored_precision(value, stored)) for name, (value, stored) in values.items()}


def _provenance() -> tuple[str, str]:
    """HEAD's sha and the spec's sha256, as the checkout holds them now."""
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=_REPO_ROOT, capture_output=True, text=True, check=True).stdout.strip()
    spec = hashlib.sha256((_REPO_ROOT / SPEC).read_bytes()).hexdigest()
    return head, spec


def _header() -> tuple[str, str]:
    """`_provenance`, printed as a mode's first two lines."""
    head, spec = _provenance()
    print(f"# HEAD {head}")
    print(f"# spec {spec}")
    return head, spec


def _refuse(refusals: list[str]) -> int:
    for line in refusals:
        print(line, file=sys.stderr)
    return 2


def _write(out: Path, document: dict) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    temporary = out.with_name(f".{out.name}.tmp")
    temporary.write_text(json.dumps(document, indent=1) + "\n")
    temporary.replace(out)


def _set_refusals(record_ids: list[int]) -> list[str]:
    """Each named record whose registered `dataset_hash` is not its interval's weak digest of the set, and each file of the
    set holding a bar on or after the first one no registered record read."""
    refusals = []
    digests: dict[int, str] = {}
    for record_id in record_ids:
        interval = INTERVAL_OF[GROUP_OF[record_id]]
        if interval not in digests:
            digests[interval] = weak_digest(DATA_ROOT, interval)
        registered = registered_dataset_hash(record_id)
        if digests[interval] != registered:
            refusals.append(
                f"record {record_id}: the {interval}-minute set at {DATA_ROOT} has weak digest {digests[interval]}, "
                f"not its registered dataset_hash {registered}"
            )
    for interval in digests:
        for asset in ASSETS:
            path = DATA_ROOT / asset / "EUR" / f"{interval}.parquet"
            late = read_parquet(path).filter(pl.col("ts") >= _FIRST_UNREAD_BAR)["ts"]
            if len(late):
                refusals.append(
                    f"{path} holds a bar at {late.min()}, on or after {_FIRST_UNREAD_BAR:%Y-%m-%d %H:%M} UTC, "
                    "past every registered record's returns"
                )
    return refusals


def _figure_line(record_id: int, combination: tuple[int, ...], key: str, figures: dict, stored: object, misses: dict) -> str:
    if isinstance(stored, NotesFigure):
        computed, shown = _in_text_unit(figures, stored), stored.values
    else:
        computed, shown = figures[key], stored
    return f"{record_id} {combination} {key} | computed {computed!r} | stored {shown!r} | {'miss' if key in misses else 'match'}"


def _control(args: argparse.Namespace) -> int:
    record_ids = list(dict.fromkeys(args.records))
    refusals = _set_refusals(record_ids)
    if refusals:
        return _refuse(refusals)
    head, spec = _header()
    unions: dict[int, tuple] = {}
    document: dict = {"mode": "control", "head": head, "spec": spec, "part": args.part, "records": {}}
    checks_hold = True
    if any(GROUP_OF[r] in ("A", "B") for r in record_ids):
        unions[1440] = load_union(1440, root=DATA_ROOT)
        checks = instrument_checks(*unions[1440])
        for name, (value, stored, match) in checks.items():
            print(f"instrument {name} | computed {value!r} | stored {stored!r} | {'match' if match else 'miss'}")
        checks_hold = all(match for _, _, match in checks.values())
        document["instrument_checks"] = {name: list(check) for name, check in checks.items()}
    for record_id in record_ids:
        interval = INTERVAL_OF[GROUP_OF[record_id]]
        if interval not in unions:
            unions[interval] = load_union(interval, root=DATA_ROOT)
        inputs = record_inputs(record_id, *unions[interval])
        combinations = grid(record_id) if args.part is None else grid_part(record_id, *args.part)
        runs = {}
        for combination in combinations:
            figures = record_figures(record_id, inputs, combination)
            misses = missed(figures, record_id)
            for key, stored in tested(record_id).items():
                print(_figure_line(record_id, combination, key, figures, stored, misses))
            runs[combination] = misses
        if combinations == grid(record_id):
            result = outcome(runs)
            print(f"{record_id} outcome {result.kind} {result.combinations}")
        if GROUP_OF[record_id] in ("A", "B") and not checks_hold:
            print(f"{record_id} instrument finding (gated-B1 check)")
        document["records"][str(record_id)] = [{"combination": list(c), "misses": misses} for c, misses in runs.items()]
    _write(args.out, document)
    return 0


def _read(sources: list[str]) -> list[dict]:
    return [json.loads(Path(source).read_text()) for source in sources]


def _provenance_refusals(sources: list[str], documents: list[dict]) -> list[str]:
    """Each --from document whose `head` or `spec` is not the checkout's, or that carries none: every part, the ties and
    the literal run at one commit, so such a document is stale and its outcomes never go under this checkout's header."""
    head, spec = _provenance()
    refusals = []
    for source, document in zip(sources, documents, strict=True):
        for field, expected in (("head", head), ("spec", spec)):
            if field not in document:
                refusals.append(f"{source}: its {field} is missing, not the checkout's {expected}")
            elif document[field] != expected:
                refusals.append(f"{source}: its {field} is {document[field]}, not the checkout's {expected}")
    return refusals


def _merged(documents: list[dict], record_ids: tuple[int, ...]) -> tuple[dict[int, dict[tuple[int, ...], dict]], list[str]]:
    """Each record's combinations, the union over the control files, and a refusal for each record whose union is not its
    grid exactly once."""
    runs: dict[int, list[tuple[tuple[int, ...], dict]]] = {}
    for document in documents:
        if document["mode"] != "control":
            continue
        for record_id, entries in document["records"].items():
            runs.setdefault(int(record_id), []).extend((tuple(e["combination"]), e["misses"]) for e in entries)
    merged, refusals = {}, []
    for record_id in record_ids:
        counts = Counter(c for c, _ in runs.get(record_id, []))
        expected = grid(record_id)
        faults = [
            f"{word} {', '.join(str(c) for c in combinations)}"
            for word, combinations in (
                ("missing", [c for c in expected if counts[c] == 0]),
                ("doubled", [c for c in expected if counts[c] > 1]),
                ("not in its grid", [c for c in counts if c not in expected]),
            )
            if combinations
        ]
        if faults:
            refusals.append(
                f"record {record_id}: its combinations over the --from files are not its grid once: {'; '.join(faults)}"
            )
        merged[record_id] = {c: misses for c, misses in sorted(runs.get(record_id, []), key=lambda run: run[0])}
    return merged, refusals


def _ties(args: argparse.Namespace) -> int:
    record_id = args.record
    refusals = _set_refusals([record_id])
    if refusals:
        return _refuse(refusals)
    documents = _read(args.sources)
    refusals = _provenance_refusals(args.sources, documents)
    if refusals:
        return _refuse(refusals)
    merged, refusals = _merged(documents, (record_id,))
    if refusals:
        return _refuse(refusals)
    result = outcome(merged[record_id])
    if result.kind != "tie":
        return _refuse([f"record {record_id}: its outcome is {result.kind}, not a tie"])
    head, spec = _header()
    ts, prices = load_union(INTERVAL_OF[GROUP_OF[record_id]], root=DATA_ROOT)
    columns = {}
    for name, cost in COLUMN_COSTS.items():
        inputs = record_inputs(record_id, ts, prices, cost_per_side=cost)
        figures = {c: record_figures(record_id, inputs, c) for c in result.combinations}
        stored = {c: stored_figures(f, record_id) for c, f in figures.items()}
        keys = parted(figures, record_id)
        if not keys:
            print(f"{record_id} {name} agree")
        for key in keys:
            print(f"{record_id} {name} parted {key} " + " ".join(f"{c} {stored[c][key]!r}" for c in result.combinations))
        columns[name] = {"parted": {key: [stored[c][key] for c in result.combinations] for key in keys}}
    combinations = [list(c) for c in result.combinations]
    _write(
        args.out,
        {"mode": "ties", "head": head, "spec": spec, "record": record_id, "combinations": combinations, "columns": columns},
    )
    return 0


def _literal(args: argparse.Namespace) -> int:
    documents = _read(args.sources)
    refusals = _provenance_refusals(args.sources, documents)
    if refusals:
        return _refuse(refusals)
    merged, refusals = _merged(documents, RECORDS)
    if refusals:
        return _refuse(refusals)
    carried = [document["instrument_checks"] for document in documents if "instrument_checks" in document]
    checks_hold = bool(carried) and all(check[2] for checks in carried for check in checks.values())
    ties = [document for document in documents if document["mode"] == "ties"]
    matched, unread = {}, []
    for record_id in RECORDS:
        result = outcome(merged[record_id])
        if GROUP_OF[record_id] in ("A", "B") and not checks_hold:
            unread.append(f"# {record_id} instrument finding (gated-B1 check)")
        elif result.kind == "unique":
            matched[record_id] = result.combinations
        elif result.kind == "none":
            unread.append(f"# {record_id} instrument finding")
        else:
            columns = [
                t["columns"][name]["parted"]
                for t in ties
                if t["record"] == record_id and tuple(tuple(c) for c in t["combinations"]) == result.combinations
                for name in COLUMN_COSTS
            ]
            if not columns:
                unread.append(f"# {record_id} tie {result.combinations}, its ties output missing")
            elif not any(columns):
                matched[record_id] = result.combinations
            else:
                unread.append(f"# {record_id} ambiguous {result.combinations}")
    _header()
    print("MATCHED = {" if matched else "MATCHED = {}")
    for record_id, combinations in matched.items():
        print(f"    {record_id}: {combinations!r},")
    if matched:
        print("}")
    for line in unread:
        print(line)
    return 0


_FAMILY_RECORDS = {"B": tuple(range(25, 33)), "D": tuple(range(36, 40))}


def _family(args: argparse.Namespace) -> int:
    refusals = _set_refusals(list(_FAMILY_RECORDS[args.group]))
    if refusals:
        return _refuse(refusals)
    cost = COST_PER_SIDE if args.cost == "registered" else COLUMN_COSTS[args.cost]
    ts, prices = load_union(INTERVAL_OF[args.group], root=DATA_ROOT)
    inputs = [record_inputs(record_id, ts, prices, cost_per_side=cost) for record_id in _FAMILY_RECORDS[args.group]]
    if args.group == "B":
        rows = [[book.net[k] - book.gated_b1_net[k] for book in inputs] for k in range(len(inputs[0].net))]
        figures = (("full", rows, 17, 0.034, 3), ("post-warm-up", rows[POSTWARMUP_START:], 17, 0.0565, 4))
    else:
        rows = [[book.net[k] - book.bench[k] for book in inputs] for k in range(DECISIVE_START, len(inputs[0].net))]
        figures = (("block 30", rows, 30, 0.0145, 4), ("block 102", rows, 102, 0.0165, 4))
    _header()
    for label, matrix, block, stored, decimals in figures:
        p = reality_check_pvalue(matrix, mean_block=block, n_resamples=2000, seed=42)["p_value"]
        line = f"{args.group} family {label} at {args.cost} {cost!r}: p {p!r}"
        if args.cost == "registered":
            line += f" | stored {stored!r} | {'match' if round(p, decimals) == stored else 'miss'}"
        print(line)
    return 0


def _part(text: str) -> tuple[int, int]:
    try:
        i, n = (int(x) for x in text.split("/"))
    except ValueError:
        raise argparse.ArgumentTypeError(f"a part is i/n, got {text!r}") from None
    if not 1 <= i <= n:
        raise argparse.ArgumentTypeError(f"a part is i/n with 1 <= i <= n, got {text!r}")
    return i, n


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m cli.research.tier6_batch2_control",
        description="Match each registered record's rebuild against its stored figures at the registered cost.",
    )
    modes = parser.add_subparsers(dest="mode", required=True)
    control = modes.add_parser("control", help="build each combination of the named records at the registered cost")
    control.add_argument("--records", nargs="+", type=int, choices=RECORDS, required=True, metavar="ID")
    control.add_argument("--part", type=_part, help="the i/n slice of each record's grid, in its order")
    control.add_argument("--out", type=Path, required=True, help="the JSON file the run writes")
    control.set_defaults(run=_control)
    ties = modes.add_parser("ties", help="build a tied record's matching combinations at the maker and taker costs")
    ties.add_argument("--from", dest="sources", nargs="+", required=True, help="the control files, read as one")
    ties.add_argument("--record", type=int, choices=RECORDS, required=True, metavar="ID")
    ties.add_argument("--out", type=Path, required=True, help="the JSON file the run writes")
    ties.set_defaults(run=_ties)
    literal = modes.add_parser("literal", help="print the matched combinations as a Python literal")
    literal.add_argument("--from", dest="sources", nargs="+", required=True, help="the control and ties files, read as one")
    literal.set_defaults(run=_literal)
    family = modes.add_parser("family", help="recompute a group's family p-values at one cost")
    family.add_argument("--group", choices=("B", "D"), required=True)
    family.add_argument("--cost", choices=("registered", "maker", "taker"), required=True)
    family.set_defaults(run=_family)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
