"""The `tier6-<id>` subjects of `cli/research/subjects_tier6.py`: their columns' costs, the records they re-run, the price
bars they refuse, the figures they read and keep, and each column's word by its record's own rule."""

from __future__ import annotations

import json
import math
from dataclasses import replace
from datetime import datetime

import polars as pl
import pytest

from cli.portfolio.builder import CombinedSystemConfig
from cli.portfolio.record44_legs import SPA_GRID
from cli.registry.observed import ObservedReader
from cli.registry.record import validate_metrics
from cli.research import subject_core, subjects, subjects_tier6
from cli.research.subject_core import SubjectError, _capturing_union, _crossfreq_inputs
from cli.research.subjects_b1 import _b1_record_matrix
from cli.research.subjects_p1 import _P1_REPRICE_CONFIG, _twelve_leg_identity
from cli.research.subjects_s1 import _S1_TRIAL_67_CONTRIBUTION, _s1_hold_verdict, _s1_verdict
from cli.research.subjects_tier6 import (
    _SPEC,
    LEGS,
    READ_KEYS,
    RECORD_SUBJECTS,
    RULES,
    TIER6_SUBJECTS,
    _price_files,
    _refuse_late_price_bars,
    column_words,
    columns,
    leg_keys,
)
from tests.research_b2_fixtures import _patching
from tests.research_fixtures import _REPO
from tests.test_research_subjects_contract import _CONTRACT_DATASETS

_IDS = (33, 34, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 60, 61, 62, 64, 65, 67, 68, 69)
_TEN = ("ADA", "AVAX", "BTC", "DOGE", "DOT", "ETH", "LINK", "LTC", "SOL", "XRP")


def _registry() -> dict[int, dict]:
    lines = (_REPO / "docs" / "reference" / "trial-registry.jsonl").read_text().splitlines()
    return {entry["trial_id"]: entry for entry in map(json.loads, filter(None, lines))}


# The floats the spec prints, from each column's config.
_SPOT_FEE = {"maker": 0.0012, "taker": 0.0025}
_SPOT_COST = {"maker": 0.0031999999999999997, "taker": 0.0045000000000000005}
_STRESSED_COST = {
    "maker": {1.5: 0.0048, 2.0: 0.0063999999999999994},
    "taker": {1.5: 0.006750000000000001, 2.0: 0.009000000000000001},
}
_HALF_COST = {"maker": 0.0015999999999999999, "taker": 0.0022500000000000003}
_REPRICE_FEE = {"maker": 0.0012402999999999997, "taker": 0.0025}
_REPRICE_COST = {"maker": 0.0032402999999999998, "taker": 0.0045000000000000005}
_S1_FUTURES_COST = 0.002275
_R1_FEE = 0.000275
_KEYWORDS = {
    33: {"config"},
    34: {"cost_per_side", "stress_extra", "combined_config"},
    43: {"cost_per_side", "combined_config"},
    44: {"config", "cost_per_side", "combined_config"},
    47: {"config"},
    65: {"cost_per_side", "combined_config"},
    67: {"config", "futures_cost"},
    68: {"config", "futures_cost"},
}


def _alone_moved(config, registered, field: str) -> bool:
    return replace(config, **{field: getattr(registered, field)}) == registered


@pytest.mark.parametrize("record_id", _IDS)
def test_the_columns_cost_what_the_spec_prints(record_id):
    cols = columns(record_id)
    assert [column.name for column in cols] == (["taker"] if record_id == 69 else ["maker", "taker"])
    assert [multiplier for _, multiplier in subjects_tier6._STRESS_RUNGS] == [1.5, 2.0]
    for name, keywords in cols:
        if record_id == 69:
            assert keywords == {"fee": _R1_FEE}
            continue
        if record_id == 64:
            assert set(keywords) == {"basis", "registered"}
            basis = keywords["basis"]
            assert (basis.fee_per_side, basis.cost_per_side) == (_REPRICE_FEE[name], _REPRICE_COST[name])
            assert _alone_moved(basis, _P1_REPRICE_CONFIG, "fee_per_side")
            assert keywords["registered"] == subject_core._RECORD44_CONFIG
            continue
        assert set(keywords) == _KEYWORDS.get(record_id, {"cost_per_side"})
        cost = _SPOT_COST[name]
        for key, value in keywords.items():
            if key == "cost_per_side":
                assert value == cost
            elif key == "stress_extra":
                assert value == _HALF_COST[name]
            elif key == "futures_cost":
                assert value == _S1_FUTURES_COST
            elif isinstance(value, CombinedSystemConfig):
                assert value.spot_fee_per_side == cost
                assert _alone_moved(value, subject_core._RECORD33_CONFIG, "spot_fee_per_side")
            else:
                assert (value.fee_per_side, value.cost_per_side) == (_SPOT_FEE[name], cost)
                assert _alone_moved(value, subject_core._RECORD44_CONFIG, "fee_per_side")
        if record_id in (43, 44):
            assert {m: m * keywords["cost_per_side"] for m in (1.5, 2.0)} == _STRESSED_COST[name]


def test_the_subjects_are_d1s_26_and_carry_no_rule():
    assert sorted(TIER6_SUBJECTS) == sorted(f"tier6-{record_id}" for record_id in _IDS)
    for record_id in _IDS:
        subject = TIER6_SUBJECTS[f"tier6-{record_id}"]
        assert subjects.SUBJECTS[subject.name] is subject
        assert (subject.verdict, subject.no_verdict, subject.incumbent, subject.family, subject.n_trials) == (None,) * 5
        assert subject.spec == _SPEC
        if record_id in RECORD_SUBJECTS:
            record = subjects.SUBJECTS[RECORD_SUBJECTS[record_id]]
            assert (subject.intervals, subject.assets, subject.seeds) == (record.intervals, record.assets, record.seeds)
        else:
            assert (subject.intervals, subject.assets, subject.seeds) == ((1440,) if record_id == 34 else (1440, 240), _TEN, ())
    assert sorted(RECORD_SUBJECTS) == [33, 45, 46, *range(48, 59), 60, 61, 62, 64, 65, 67, 68, 69]
    registry = _registry()
    named = {record_id: registry[record_id]["invocation"]["subject"] for record_id in RECORD_SUBJECTS if record_id >= 48}
    assert {record_id: RECORD_SUBJECTS[record_id] for record_id in named} == named


class _BuildRan(Exception):
    pass


@pytest.mark.parametrize(("stamp", "outcome"), [("2026-04-01 00:00:00+00:00", "refused"), ("2026-03-31 23:59:59+00:00", "read")])
def test_a_price_bar_from_the_first_of_april_is_refused_naming_its_file(tmp_path, monkeypatch, stamp, outcome):
    subject = TIER6_SUBJECTS["tier6-52"]
    root, _ = _CONTRACT_DATASETS["tier6-52"](tmp_path, subject)
    path = root / "ohlc-test" / "ETH/EUR/240.parquet"
    frame = pl.read_parquet(path)
    stamps = frame["ts"].to_list()
    stamps[-1] = datetime.fromisoformat(stamp)
    frame.with_columns(ts=pl.Series(stamps, dtype=frame.schema["ts"])).write_parquet(path)

    def ran(*args, **kwargs):
        raise _BuildRan

    _patching(monkeypatch, "a1_kill_bar", ran)

    with pytest.raises(SubjectError) as refused:
        subject.build(ObservedReader(root), "ohlc-test", None)

    if outcome == "read":
        # The check lets the bar through and the record's build reads it: its own grid refuses a stamp off the 4 h marks.
        assert str(refused.value) == (
            "tier6-52 over the full history: derivatives-oi/ADAUSDT/oi.parquet: union_ts[1640] = 2026-03-31T23:59:59+00:00 "
            "is not on a 4 h mark"
        )
        return
    assert str(refused.value) == (
        "tier6-52 over the full history: ohlc-test/ETH/EUR/240.parquet holds a bar at 2026-04-01 00:00:00+00:00, on or after "
        "2026-04-01 00:00 UTC, past every registered record's returns"
    )


def _record_reads(record_id: int, reader: ObservedReader, dataset: str) -> None:
    """The record's own build, or, where its function takes price lists and opens no file, the read that loads them."""
    if record_id == 34:
        _capturing_union(reader, dataset, 1440, None, None, False)
    elif record_id in (43, 44):
        _crossfreq_inputs(reader, dataset, None)
    elif record_id == 47:
        _twelve_leg_identity(reader, dataset)
    else:
        subjects.SUBJECTS[RECORD_SUBJECTS[record_id]].build(reader, dataset, None)


def _files(reader: ObservedReader) -> dict[str, set[str]]:
    return {held: set(block["files"]) for held, block in reader.block().items()}


@pytest.mark.parametrize("record_id", _IDS)
def test_the_price_check_reads_only_files_its_records_build_reads(tmp_path, record_id):
    name = f"tier6-{record_id}"
    root, _ = _CONTRACT_DATASETS[name](tmp_path, TIER6_SUBJECTS[name])
    checked, built = ObservedReader(root), ObservedReader(root)
    _refuse_late_price_bars(checked, record_id, "ohlc-test", name)
    _record_reads(record_id, built, "ohlc-test")

    checked_files, built_files = _files(checked), _files(built)
    assert all(files <= built_files.get(held, set()) for held, files in checked_files.items())
    if record_id <= 47:
        assert checked_files == built_files
        return
    entry = _registry()[record_id]
    listed: dict[str, set[str]] = {}
    for held, relpath in _price_files(record_id, entry["invocation"]["dataset"]):
        listed.setdefault(held, set()).add(relpath)
    block = entry["datasets"]
    price_sets = ("ohlc-full", "kraken-usd-daily")
    assert {held: files for held, files in listed.items() if held in price_sets} == {
        held: set(block[held]["files"]) for held in price_sets if held in block
    }
    if record_id == 69:
        assert listed["kraken-futures-panel"] == {"marks.parquet"} and "marks.parquet" in block["kraken-futures-panel"]["files"]


@pytest.mark.parametrize("name", sorted(TIER6_SUBJECTS))
def test_each_subjects_metrics_pass_the_registrys_leaf_check(tmp_path, name):
    subject = TIER6_SUBJECTS[name]
    root, _ = _CONTRACT_DATASETS[name](tmp_path, subject)

    metrics = subject.build(ObservedReader(root), "ohlc-test", None)

    validate_metrics(metrics, name)
    assert set(metrics) == subject.metric_keys


def _record43_recorder(calls: list):
    """`rederive_record43_book`'s stand-in: each call's keywords kept, every figure a tier6 build reads of it returned."""

    def book(daily_ts, daily_prices, h4_ts, h4_prices, **keywords):
        calls.append(keywords)
        return dict.fromkeys(READ_KEYS[43] | {"ann_sharpe_noc", "maxdd", "stress_axis", "qa"}, 0.5)

    return book


def test_record43s_criteria_are_judged_against_record_33_at_the_column(tmp_path, monkeypatch):
    subject = TIER6_SUBJECTS["tier6-43"]
    root, _ = _CONTRACT_DATASETS["tier6-43"](tmp_path, subject)
    calls = []
    monkeypatch.setattr(subjects_tier6, "rederive_record43_book", _record43_recorder(calls))
    monkeypatch.setattr(subjects_tier6, "stressed_sharpe", lambda *args, **kwargs: 0.5)

    subject.build(ObservedReader(root), "ohlc-test", None)

    assert len(calls) == len(columns(43)) == 2
    for call, (_, keywords) in zip(calls, columns(43), strict=True):
        assert call["incumbent"] is None
        assert (call["cost_per_side"], call["combined_config"]) == (keywords["cost_per_side"], keywords["combined_config"])


@pytest.mark.parametrize("record_id", _IDS)
def test_each_records_word_on_its_registered_figures_is_its_registered_verdict(record_id):
    entry = _registry()[record_id]

    word = RULES[record_id](entry["metrics"])

    if record_id == 43:
        assert (entry["metrics"]["criterion_dd_aware"], entry["metrics"]["criterion_sharpe_primary"], word) == (0, 1, None)
    else:
        assert word == entry["verdict"]


@pytest.mark.parametrize("record_id", [34, 43, 44])
def test_each_records_legs_on_its_registered_figures_are_its_registered_flags(record_id):
    metrics = _registry()[record_id]["metrics"]

    legs = {name: int(predicate(metrics)) for name, predicate in LEGS[record_id]}

    assert legs == {name: metrics[name] for name in leg_keys(record_id)}


def _grid(p: float) -> dict:
    return {f"spa_grid_b{block}_s{seed}": p for block, seed in SPA_GRID}


# The registered lines, literals here and never the module's names, so a drifted module line fails the flip case. A figure
# a flip moves sits at its leg's line where the comparison is strict, and one ULP past it where it is inclusive.
_SPA_LINE = 0.05
_DSR_LINE = 0.95
_TURNOVER_CUT_LINE = 20.0
_DRAWDOWN_CUT_LINE = 1e-6
_REENTRY_BOUND_LINE = -20.0
_R1_T_LINE = 1.645
_S1_BOUND = 1.2
_RECORD33_BUDGET = 0.15
_DD_AWARE_TOLERANCE, _DD_AWARE_MARGIN = 0.02, 0.015
_RECORD47_RETURNS, _RECORD47_SHARPE, _SHARPE_TOLERANCE = 27337, 1.5609, 5e-05


def _over(line: float) -> float:
    """The first figure above an inclusive upper line."""
    return math.nextafter(line, math.inf)


def _under(line: float) -> float:
    """The first figure below an inclusive lower line."""
    return math.nextafter(line, -math.inf)


_BAR_ON = {"spa_p_decisive": 0.01, **_grid(0.01), "dsr": 0.99, "worst_slice_relative_pass": 1, "cost_stress_1_5x_sharpe_ann": 1.0}
_BAR_OFF = (
    ("spa_pass", {"spa_p_decisive": _SPA_LINE}),
    ("spa_pass", {"spa_grid_b102_s1234": _SPA_LINE}),
    ("dsr_pass", {"dsr": _DSR_LINE}),
    ("worst_slice_relative_pass", {"worst_slice_relative_pass": 0}),
    ("cost_stress_pass", {"cost_stress_1_5x_sharpe_ann": 0.0}),
)
_RECORD33_BASE = {"max_drawdown": 0.15, "sharpe_full": 1.45, "benchmark_sharpe_full": 1.40}
# Record 44's Sharpe-primary branch on, the drawdown-aware off by its drawdown alone.
_SHARPE_PRIMARY_BASE = _BAR_ON | {
    "ann_sharpe_noc": 1.41,
    "incumbent_trial43_sharpe": 1.40,
    "maxdd": 0.20,
    "incumbent_trial43_maxdd": 0.20,
}
# Its drawdown-aware branch alone on, which reads no bar leg. The incumbent's Sharpe and the drawdown sit where the lines
# computed here, `0.20 - 0.02`, `0.20 + 0.02` and `0.12 + 0.015`, are floats the comparison holds at.
_DD_AWARE_BASE = _BAR_ON | {
    "ann_sharpe_noc": 0.19,
    "incumbent_trial43_sharpe": 0.20,
    "maxdd": 0.12,
    "incumbent_trial43_maxdd": 0.20,
}
# The literal table for the five records whose rule is their spec's text: (figures, word, [(leg off, moved figures, word)]).
_TABLE: dict[int, list[tuple[dict, str | None, list[tuple[str, dict, str | None]]]]] = {
    33: [
        (
            _RECORD33_BASE,
            "adopt",
            [
                ("leg_max_drawdown", {"max_drawdown": _over(_RECORD33_BUDGET)}, "reject"),
                ("leg_sharpe_full", {"sharpe_full": _under(_RECORD33_BASE["benchmark_sharpe_full"])}, "reject"),
                ("leg_sharpe_full", {"benchmark_sharpe_full": _over(_RECORD33_BASE["sharpe_full"])}, "reject"),
            ],
        )
    ],
    34: [
        (
            dict.fromkeys(("dsr_pass", "spa_pass", "cost_stress_pass", "worst_slice_relative_pass"), 1),
            "adopt",
            [(leg, {leg: 0}, "reject") for leg in ("dsr_pass", "spa_pass", "cost_stress_pass", "worst_slice_relative_pass")],
        )
    ],
    43: [
        (
            {"criterion_dd_aware": 1, "criterion_sharpe_primary": 1},
            "adopt",
            [
                ("criterion_dd_aware", {"criterion_dd_aware": 0}, None),
                ("criterion_sharpe_primary", {"criterion_sharpe_primary": 0}, "adopt"),
                ("criterion_dd_aware", {"criterion_dd_aware": 0, "criterion_sharpe_primary": 0}, "reject"),
            ],
        ),
        # The drawdown-aware criterion off, where the Sharpe-primary alone moves the word.
        (
            {"criterion_dd_aware": 0, "criterion_sharpe_primary": 1},
            None,
            [("criterion_sharpe_primary", {"criterion_sharpe_primary": 0}, "reject")],
        ),
    ],
    44: [
        (
            _SHARPE_PRIMARY_BASE,
            "adopt",
            [
                *((leg, moved, "reject") for leg, moved in _BAR_OFF),
                (
                    "criterion_sharpe_primary",
                    {"ann_sharpe_noc": _under(_SHARPE_PRIMARY_BASE["incumbent_trial43_sharpe"])},
                    "reject",
                ),
                ("criterion_sharpe_primary", {"incumbent_trial43_sharpe": _over(_SHARPE_PRIMARY_BASE["ann_sharpe_noc"])}, "reject"),
            ],
        ),
        (
            _DD_AWARE_BASE,
            "adopt",
            [
                ("criterion_dd_aware", {"maxdd": _over(_DD_AWARE_BASE["incumbent_trial43_maxdd"] - _DD_AWARE_MARGIN)}, "reject"),
                ("criterion_dd_aware", {"incumbent_trial43_maxdd": _under(_DD_AWARE_BASE["maxdd"] + _DD_AWARE_MARGIN)}, "reject"),
                (
                    "criterion_dd_aware",
                    {"ann_sharpe_noc": _under(_DD_AWARE_BASE["incumbent_trial43_sharpe"] - _DD_AWARE_TOLERANCE)},
                    "reject",
                ),
                # Above the band's upper edge the Sharpe-primary holds, so the word stays.
                (
                    "criterion_dd_aware",
                    {"ann_sharpe_noc": _over(_DD_AWARE_BASE["incumbent_trial43_sharpe"] + _DD_AWARE_TOLERANCE)},
                    "adopt",
                ),
                *((leg, moved, "adopt") for leg, moved in _BAR_OFF),
            ],
        ),
    ],
    47: [
        (
            {"criterion_identity": 1, "g1_grids": 1, "g2_book": 1, "g4_btc_legs_zero": 1},
            "adopt",
            [(leg, {leg: 0, "criterion_identity": 0}, "reject") for leg in ("g1_grids", "g2_book", "g4_btc_legs_zero")],
        )
    ],
}

# For the records whose rule is a function: figures on which it gives its passing word, each leg on, a figure another leg
# reads off its registered value; the legs, by name; and each leg's figure moved alone to its line.
_B1_TRIAL = {"arm_a_passes": 1, "passes": 1, "head_to_head_mean_outperf_full": 1e-4}
_B1_TRIAL |= {"head_to_head_spa_p_full": 0.01, "spa_p_decisive_b102_s42": 0.01}
_TURNOVER = {"turnover_b": 150.0, "turnover_a": 200.0}
_PRIMARY = {"arm_a_passes": 1, "passes": 1, "head_to_head_mean_outperf_primary": 1e-4, "head_to_head_spa_p_primary": 0.01}
_S1_PASSING = _PRIMARY | {"arm_a_returns": 27337, "arm_a_ann_sharpe_noc": 1.5609}
_S1_PASSING |= {"max_drawdown_primary": 0.20, "arm_a_max_drawdown_primary": 0.30}
_PASSING: dict[int, dict] = {
    **dict.fromkeys(
        (45, 46),
        {"passes": 1, "head_to_head_mean_outperf_2016": 1e-4, "head_to_head_spa_p_2016": 0.01, "turnover_reduction_pct": 20.0},
    ),
    48: _B1_TRIAL | {"stamps_weights_differ": 10} | _TURNOVER,
    49: _B1_TRIAL | {"stamps_directions_differ": 10} | _TURNOVER,
    50: _B1_TRIAL | {"hourly_closes_directions_differ": 10, "max_drawdown_reduction_pct": 5.0},
    51: {
        "arm_a_passes": 1,
        "engaged_per_year": {"2021": 3, "2022": 0},
        "passes": 1,
        "head_to_head_mean_outperf_2021": 1e-4,
        "max_drawdown_reduction_pct": 5.0,
        "head_to_head_spa_p_2021": 0.01,
    },
    **dict.fromkeys((52, 53, 54, 57), _PRIMARY | {"engaged_per_year": {"2021": 3, "2022": 0}, "max_drawdown_reduction_pct": 5.0}),
    **dict.fromkeys((55, 56), _PRIMARY | {"engaged_per_year": {"2021": 3, "2022": 0}, "max_drawdown_reduction_pct": -20.0}),
    58: _PRIMARY | {"ratio_held_per_year": {"ETH/BTC": {"2021": 0, "2022": 0}, "SOL/BTC": {"2021": 3, "2022": 0}}},
    **dict.fromkeys((60, 61), _PRIMARY | {"stamps_positions_differ": 10}),
    62: _PRIMARY | {"overlay_per_year": {"2021": 3, "2022": 0}},
    64: {"registered_basis_returns": 27337, "registered_basis_sharpe": 1.5609, "passes": 1},
    65: _PRIMARY | {"reentered_per_year": {"2021": 3, "2022": 0}, "max_drawdown_reduction_pct": -20.0},
    67: _S1_PASSING,
    68: _S1_PASSING | {"trial_1_contribution_pct_nav_yr": _S1_TRIAL_67_CONTRIBUTION},
    69: {"t_net": 2.0, "t_rest": 2.0},
}
_B1_TRIAL_LEGS = ("leg_arm_a_passes", "leg_passes", "leg_head_to_head_mean_outperf_full", "leg_head_to_head_spa_p_full")
_B1_TRIAL_LEGS += ("leg_spa_p_decisive_b102_s42",)
_PRIMARY_LEGS = ("leg_arm_a_passes", "leg_passes", "leg_head_to_head_mean_outperf_primary", "leg_head_to_head_spa_p_primary")
_LEG_NAMES: dict[int, tuple[str, ...]] = {
    **dict.fromkeys(
        (45, 46), ("leg_passes", "leg_head_to_head_mean_outperf_2016", "leg_head_to_head_spa_p_2016", "leg_turnover_reduction_pct")
    ),
    48: (*_B1_TRIAL_LEGS, "leg_stamps_weights_differ", "leg_turnover_b"),
    49: (*_B1_TRIAL_LEGS, "leg_stamps_directions_differ", "leg_turnover_b"),
    50: (*_B1_TRIAL_LEGS, "leg_hourly_closes_directions_differ", "leg_max_drawdown_reduction_pct"),
    51: (
        "leg_arm_a_passes",
        "leg_engaged_per_year",
        "leg_passes",
        "leg_head_to_head_mean_outperf_2021",
        "leg_max_drawdown_reduction_pct",
        "leg_head_to_head_spa_p_2021",
    ),
    **dict.fromkeys((52, 53, 54, 55, 56, 57), (*_PRIMARY_LEGS, "leg_engaged_per_year", "leg_max_drawdown_reduction_pct")),
    58: (*_PRIMARY_LEGS, "leg_ratio_held_per_year"),
    **dict.fromkeys((60, 61), (*_PRIMARY_LEGS, "leg_stamps_positions_differ")),
    62: (*_PRIMARY_LEGS, "leg_overlay_per_year"),
    64: ("leg_registered_basis_returns", "leg_registered_basis_sharpe", "leg_passes"),
    65: (*_PRIMARY_LEGS, "leg_reentered_per_year", "leg_max_drawdown_reduction_pct"),
    **dict.fromkeys((67, 68), (*_PRIMARY_LEGS, "leg_max_drawdown_primary")),
    69: ("leg_t_net", "leg_t_rest"),
}
_NO_YEAR = {"2021": 0, "2022": 0}
_OFF: dict[str, dict] = {
    "leg_arm_a_passes": {"arm_a_passes": 0},
    "leg_passes": {"passes": 0},
    "leg_stamps_weights_differ": {"stamps_weights_differ": 0},
    "leg_stamps_directions_differ": {"stamps_directions_differ": 0},
    "leg_hourly_closes_directions_differ": {"hourly_closes_directions_differ": 0},
    "leg_stamps_positions_differ": {"stamps_positions_differ": 0},
    "leg_head_to_head_mean_outperf_full": {"head_to_head_mean_outperf_full": 0.0},
    "leg_head_to_head_mean_outperf_2016": {"head_to_head_mean_outperf_2016": 0.0},
    "leg_head_to_head_mean_outperf_2021": {"head_to_head_mean_outperf_2021": 0.0},
    "leg_head_to_head_mean_outperf_primary": {"head_to_head_mean_outperf_primary": 0.0},
    "leg_head_to_head_spa_p_full": {"head_to_head_spa_p_full": _SPA_LINE},
    "leg_head_to_head_spa_p_2016": {"head_to_head_spa_p_2016": _SPA_LINE},
    "leg_head_to_head_spa_p_2021": {"head_to_head_spa_p_2021": _SPA_LINE},
    "leg_head_to_head_spa_p_primary": {"head_to_head_spa_p_primary": _SPA_LINE},
    "leg_spa_p_decisive_b102_s42": {"spa_p_decisive_b102_s42": _SPA_LINE},
    "leg_turnover_b": {"turnover_b": _TURNOVER["turnover_a"]},
    "leg_turnover_reduction_pct": {"turnover_reduction_pct": _under(_TURNOVER_CUT_LINE)},
    "leg_engaged_per_year": {"engaged_per_year": _NO_YEAR},
    "leg_overlay_per_year": {"overlay_per_year": _NO_YEAR},
    "leg_reentered_per_year": {"reentered_per_year": _NO_YEAR},
    "leg_ratio_held_per_year": {"ratio_held_per_year": {"ETH/BTC": _NO_YEAR, "SOL/BTC": _NO_YEAR}},
    "leg_registered_basis_returns": {"registered_basis_returns": _RECORD47_RETURNS - 1},
    "leg_registered_basis_sharpe": {"registered_basis_sharpe": _RECORD47_SHARPE + _SHARPE_TOLERANCE},
    "leg_max_drawdown_primary": {"max_drawdown_primary": _over(_S1_BOUND * _S1_PASSING["arm_a_max_drawdown_primary"])},
    "leg_t_net": {"t_net": _R1_T_LINE},
    "leg_t_rest": {"t_rest": _R1_T_LINE},
}
_DRAWDOWN_CUT_OFF = {
    **dict.fromkeys((50, 51, 52, 53, 54, 57), {"max_drawdown_reduction_pct": _DRAWDOWN_CUT_LINE}),
    **dict.fromkeys((55, 56, 65), {"max_drawdown_reduction_pct": _under(_REENTRY_BOUND_LINE)}),
}
# The legs that compare the challenger with another figure of its column: that figure moved alone to the line the
# challenger's figure sets.
_OTHER_OFF = {
    "leg_turnover_b": {"turnover_a": _TURNOVER["turnover_b"]},
    "leg_max_drawdown_primary": {"arm_a_max_drawdown_primary": _under(_S1_PASSING["max_drawdown_primary"] / _S1_BOUND)},
}
# The two-sided legs, a band or an equality: their figure moved alone past the other edge.
_OTHER_EDGE_OFF = {
    "leg_registered_basis_returns": {"registered_basis_returns": _RECORD47_RETURNS + 1},
    "leg_registered_basis_sharpe": {"registered_basis_sharpe": _RECORD47_SHARPE - _SHARPE_TOLERANCE},
}


def _record_rule(record_id: int):
    return _b1_record_matrix if record_id in (45, 46) else subjects.SUBJECTS[RECORD_SUBJECTS[record_id]].verdict


# Records 45's and 46's park branch, their SPA p at its line: there the turnover cut decides between park and reject, which
# on the adopt base it never reaches.
_B1_PARK_BRANCH = {"head_to_head_spa_p_2016": _SPA_LINE}
_B1_PARK_LEGS = ("leg_passes", "leg_head_to_head_mean_outperf_2016", "leg_turnover_reduction_pct")


def _moves(record_id: int, base: dict, legs: tuple[str, ...], rule) -> list[tuple[str, dict, str | None]]:
    cases = []
    for leg in legs:
        moved = _DRAWDOWN_CUT_OFF[record_id] if leg == "leg_max_drawdown_reduction_pct" else _OFF[leg]
        cases.append((leg, moved, rule(base | moved)))
        for other in (_OTHER_OFF, _OTHER_EDGE_OFF):
            if leg in other:
                cases.append((leg, other[leg], rule(base | other[leg])))
    return cases


def _flips(record_id: int) -> list[tuple[dict, str | None, list[tuple[str, dict, str | None]]]]:
    """Each base, its word and its flips; the first base of a function-ruled record has every leg on."""
    if record_id in _TABLE:
        return _TABLE[record_id]
    passing, rule = _PASSING[record_id], _record_rule(record_id)
    if record_id not in (45, 46):
        return [(passing, "park" if record_id == 69 else "adopt", _moves(record_id, passing, _LEG_NAMES[record_id], rule))]
    park = passing | _B1_PARK_BRANCH
    adopt_legs = tuple(leg for leg in _LEG_NAMES[record_id] if leg != "leg_turnover_reduction_pct")
    return [
        (passing, "adopt", _moves(record_id, passing, adopt_legs, rule)),
        (park, "park", _moves(record_id, park, _B1_PARK_LEGS, rule)),
    ]


@pytest.mark.parametrize("record_id", _IDS)
def test_each_leg_flips_alone_and_the_word_follows_the_rule_function(record_id):
    predicates = dict(LEGS[record_id])
    flipped, decided = set(), set()
    for index, (passing, word, cases) in enumerate(_flips(record_id)):
        assert RULES[record_id](passing) == word
        if record_id not in _TABLE:
            assert _record_rule(record_id)(passing) == word
            assert index > 0 or all(predicate(passing) for predicate in predicates.values())
        for leg, moved, moved_word in cases:
            assert predicates[leg](passing), leg
            assert not predicates[leg](passing | moved), (leg, moved)
            assert RULES[record_id](passing | moved) == moved_word, (leg, moved)
            if moved_word != word:
                decided.add(leg)
            else:
                # A table record's base may hold a leg its rule does not decide there, as record 44's bar on its
                # drawdown-aware branch; every move of a function-ruled record decides.
                assert record_id in _TABLE, (leg, moved, word)
            # A float moved to its line: one ULP back toward the base, the leg holds and the word is the base's, so the
            # line is pinned from both sides. A dict or a 0/1 flag has no ULP, and an integer moves by whole units:
            # `registered_basis_returns`'s equality takes a move on each side of it.
            for key, figure in moved.items():
                if isinstance(figure, float):
                    back = passing | {key: math.nextafter(figure, passing[key])}
                    assert predicates[leg](back), (leg, key, back[key])
                    assert RULES[record_id](back) == word, (leg, key, back[key])
            flipped.add(leg)
    assert flipped == decided == leg_keys(record_id)
    if record_id not in _TABLE:
        assert leg_keys(record_id) == set(_LEG_NAMES[record_id])


def test_the_s1_words_hold_off_the_registered_arm_a():
    figures = _PASSING[68] | {"arm_a_ann_sharpe_noc": 1.7, "trial_1_contribution_pct_nav_yr": -0.3}

    assert (RULES[67](figures), RULES[68](figures)) == ("adopt", "adopt")
    assert (_s1_verdict(figures), _s1_hold_verdict(figures)) == (None, None)


def _reading(figures: dict[str, dict]) -> dict:
    """A reading's metrics, each column's figures and legs under its prefix."""
    return {f"{name}_{key}": value for name, held in figures.items() for key, value in held.items()}


def test_a_reading_metrics_words_are_its_columns_rules():
    maker = {"max_drawdown": 0.10, "sharpe_full": 1.45, "benchmark_sharpe_full": 1.40, "leg_max_drawdown": 1, "leg_sharpe_full": 1}
    taker = maker | {"max_drawdown": 0.20, "leg_max_drawdown": 0}

    assert column_words(_reading({"maker": maker, "taker": taker}), 33) == {"maker": "adopt", "taker": "reject"}
    assert column_words(_reading({"taker": {"t_net": 2.0, "t_rest": 2.0}}), 69) == {"taker": "park"}
    for record_id in _IDS:
        passing, _, cases = _flips(record_id)[0]
        _, moved, _ = cases[0]
        held = {"maker": passing, "taker": passing | moved} if record_id != 69 else {"taker": passing | moved}
        assert column_words(_reading(held), record_id) == {name: RULES[record_id](figures) for name, figures in held.items()}
