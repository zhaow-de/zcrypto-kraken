"""Each in-scope build's cost keywords, by effect: at the maker column's keywords a build holds once every module-level cost
name and every cost-named default it could read in their place is poisoned, and the keywords move its metrics. A
`tier6-<id>` subject, whose build passes its own columns' keywords, is called with none: it holds under the poison, and its
maker figures differ from its taker figures."""

from __future__ import annotations

import inspect
import math
import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import NamedTuple

import pytest

from cli.alpha import coin_ranking
from cli.portfolio import PortfolioError, a_family_books, record35_book, record43_book, record44_legs
from cli.portfolio.builder import CombinedSystemConfig
from cli.portfolio.crossfreq_system import CrossfreqSystemConfig
from cli.portfolio.record43_book import record34_kill_bar, record34_var_trials, rederive_record43_book
from cli.portfolio.record44_legs import a1_family_var_trials_4h, rederive_record44_legs
from cli.registry.observed import ObservedReader
from cli.research import (
    subject_core,
    subjects,
    subjects_p1,
    subjects_tier6,
    subjects_tier6_batch2,
    subjects_tier6_record35,
    tier6_batch2_control,
)
from cli.research.subject_core import _capturing_union, _crossfreq_inputs
from cli.research.subjects_p1 import _combined_result, _twelve_leg_identity
from cli.validation import max_drawdown, sharpe
from tests.research_b2_fixtures import SUBJECT_MODULES
from tests.research_family_fixtures import _declared_series, _twelve_symbol_series
from tests.research_fixtures import _write_series
from tests.retired_subjects import RETIRED_SUBJECTS
from tests.test_portfolio_repricing import _bench_recorder, _spa_recorder
from tests.test_research_subjects_contract import _CONTRACT_DATASETS
from tests.test_research_tier6 import _record43_recorder

# Tier 6's spot fees, `SPOT_FEE_TIERS[5]` (cli/costs/fees.py), S1's short part at Tier 6's futures taker fee with the
# registered 0.0020 allowance, and R1's fee, that taker fee alone.
_SPOT_MAKER_FEE, _SPOT_TAKER_FEE = 0.0012, 0.0025
_S1_FUTURES_COST = 0.002275
_R1_FEE = 0.000275


def _spot() -> CrossfreqSystemConfig:
    return replace(subject_core._RECORD44_CONFIG, fee_per_side=_SPOT_MAKER_FEE)


def _cost() -> dict:
    return {"cost_per_side": _spot().cost_per_side}


def _combined() -> CombinedSystemConfig:
    return replace(subject_core._RECORD33_CONFIG, spot_fee_per_side=_spot().cost_per_side)


def _reprice() -> dict:
    """Record 64's blend of maker and taker fills at Tier 6's two fees, and the registered config its rebuild reads."""
    basis = subjects_p1._P1_REPRICE_CONFIG
    share = (basis.fee_per_side - 0.0040) / (0.0080 - 0.0040)
    fee = (1 - share) * _SPOT_MAKER_FEE + share * _SPOT_TAKER_FEE
    return {"basis": replace(basis, fee_per_side=fee), "registered": subject_core._RECORD44_CONFIG}


def _s1() -> dict:
    return {"config": _spot(), "futures_cost": _S1_FUTURES_COST}


class Entry(NamedTuple):
    build: Callable
    write: Callable[[Path], tuple[Path, datetime]]
    keywords: Callable[[], dict]
    subject: str | None  # None for an earlier record's function, which no registered subject wraps


def _entry(name: str, keywords: Callable[[], dict], build: Callable | None = None) -> Entry:
    def write(tmp_path: Path) -> tuple[Path, datetime]:
        return _CONTRACT_DATASETS.get(name, _declared_series)(tmp_path, subjects.SUBJECTS[name])

    return Entry(build or subjects.SUBJECTS[name].build, write, keywords, name)


def _book_entry(build: Callable, keywords: Callable[[], dict], series: Callable = _declared_series) -> Entry:
    """An earlier record's function over record44-crossfreq's fixture, called as a subject's build is."""

    def write(tmp_path: Path) -> tuple[Path, datetime]:
        return series(tmp_path, subjects.SUBJECTS["record44-crossfreq"])

    return Entry(build, write, keywords, None)


def _record34(reader: ObservedReader, dataset: str, window: None, **keywords) -> dict:
    daily_ts, daily_prices = _capturing_union(reader, dataset, 1440, None, None, False)
    return record34_kill_bar(daily_ts, daily_prices, var_trials=record34_var_trials(), **keywords)


def _record43(reader: ObservedReader, dataset: str, window: None, **keywords) -> dict:
    return rederive_record43_book(*_crossfreq_inputs(reader, dataset, None), incumbent=None, **keywords)


def _record44(reader: ObservedReader, dataset: str, window: None, **keywords) -> dict:
    return rederive_record44_legs(*_crossfreq_inputs(reader, dataset, None), var_trials=a1_family_var_trials_4h(), **keywords)


def _record47(reader: ObservedReader, dataset: str, window: None, **keywords) -> dict:
    return _twelve_leg_identity(reader, dataset, **keywords)


def _record34_keywords() -> dict:
    """Record 34's stress extra is half the base cost, as registered."""
    cost = _spot().cost_per_side
    return {"cost_per_side": cost, "stress_extra": 0.5 * cost, "combined_config": _combined()}


ENTRY_POINTS: dict[int | str, Entry] = {
    33: _entry("record33-combined", lambda: {"config": _combined()}, _combined_result),
    34: _book_entry(_record34, _record34_keywords),
    43: _book_entry(_record43, lambda: _cost() | {"combined_config": _combined()}),
    44: _book_entry(_record44, lambda: {"config": _spot()}),
    47: _book_entry(_record47, lambda: {"config": _spot()}, _twelve_symbol_series),
    45: _entry("b1-conditioning", _cost),
    46: _entry("b1-window-only", _cost),
    48: _entry("b1-hourly-rv", _cost),
    49: _entry("b1-volume-confirmation", _cost),
    50: _entry("b1-hourly-channel-exits", _cost),
    51: _entry("b2-funding-derisk-full", _cost),
    52: _entry("b2-oi-derisk", _cost),
    53: _entry("b2-ratio-derisk", _cost),
    54: _entry("b2-liq-derisk", _cost),
    55: _entry("b2-liq-reentry", _cost),
    56: _entry("b2-funding-reentry", _cost),
    57: _entry("b2-liq-z3-derisk", _cost),
    58: _entry("b4-ratio-legs", _cost),
    60: _entry("b3-rank-tilt", _cost),
    61: _entry("b3-tilt-slow", _cost),
    62: _entry("b3-btc-overlay", _cost),
    64: _entry("p1-reprice", _reprice),
    65: _entry("c3-asopr-reentry", lambda: _cost() | {"combined_config": _combined()}),
    67: _entry("s1-short-futures", _s1),
    68: _entry("s1-hold-futures", _s1),
    69: _entry("r1-coin-ranking", lambda: {"fee": _R1_FEE}),
    **{name: _entry(name, dict) for name in sorted(subjects_tier6.TIER6_SUBJECTS)},
    **{name: _entry(name, dict) for name in sorted(subjects_tier6_batch2.TIER6_BATCH2_SUBJECTS)},
    **{name: _entry(name, dict) for name in sorted(subjects_tier6_record35.TIER6_RECORD35_SUBJECTS)},
}

# The closed list of cost names, the parameter names a cost default takes, and the modules whose bindings the poison sets.
_COST_NAMES = (
    "_B1_COST_PER_SIDE",
    "_B2_COST_PER_SIDE",
    "_RECORD33_CONFIG",
    "_RECORD44_CONFIG",
    "_P1_REPRICE_CONFIG",
    "_S1_FUTURES_COST",
    "COST_PER_SIDE",
    "FEE",
)
_COST_KEYWORDS = frozenset({"cost_per_side", "config", "combined_config", "basis", "futures_cost", "fee", "stress_extra"})
_POISONED_MODULES = (
    *SUBJECT_MODULES,
    record43_book,
    record44_legs,
    coin_ranking,
    a_family_books,
    record35_book,
    tier6_batch2_control,
)


@dataclass(frozen=True)
class _PoisonedCrossfreqDefaults(CrossfreqSystemConfig):
    fee_per_side: float = 0.25
    spread_per_side: float = 0.25


def _poisoned(value):
    """None for a value that holds no cost."""
    if isinstance(value, float):
        return 0.25
    if isinstance(value, CrossfreqSystemConfig):
        return replace(value, fee_per_side=0.25, spread_per_side=0.25)
    if isinstance(value, CombinedSystemConfig):
        return replace(value, spot_fee_per_side=0.25)
    return None


def _poison(monkeypatch) -> None:
    for module in _POISONED_MODULES:
        for name in _COST_NAMES:
            if name in vars(module):
                poisoned = _poisoned(vars(module)[name])
                assert poisoned is not None, f"{module.__name__}.{name} holds no float or config"
                monkeypatch.setattr(module, name, poisoned)
    functions = {id(f): f for module in _POISONED_MODULES for f in vars(module).values() if inspect.isfunction(f)}
    for function in functions.values():
        for name, value in list((function.__kwdefaults__ or {}).items()):
            if name in _COST_KEYWORDS and (poisoned := _poisoned(value)) is not None:
                monkeypatch.setitem(function.__kwdefaults__, name, poisoned)
        if function.__defaults__:
            code = function.__code__
            names = code.co_varnames[: code.co_argcount][-len(function.__defaults__) :]
            defaults, changed = [], False
            for name, value in zip(names, function.__defaults__, strict=True):
                poisoned = _poisoned(value) if name in _COST_KEYWORDS else None
                defaults.append(value if poisoned is None else poisoned)
                changed |= poisoned is not None
            if changed:
                monkeypatch.setattr(function, "__defaults__", tuple(defaults))
    # The class's own defaults, which a body building a config at call time reads.
    monkeypatch.setattr(CrossfreqSystemConfig.__init__, "__defaults__", _PoisonedCrossfreqDefaults.__init__.__defaults__)


def _marked(records: list[int | str]) -> list:
    """By the subject each entry builds: a record number names none."""
    retired = {record for record in records if ENTRY_POINTS[record].subject in RETIRED_SUBJECTS}
    return [pytest.param(record, marks=pytest.mark.retired) if record in retired else record for record in records]


@pytest.mark.parametrize("record", _marked(sorted(ENTRY_POINTS, key=str)))
def test_a_builds_cost_keyword_reaches_every_site_it_charges(tmp_path, monkeypatch, record):
    build, write, keywords, _ = ENTRY_POINTS[record]
    root, _ = write(tmp_path)
    at = keywords()
    first = build(ObservedReader(root), "ohlc-test", None, **at)
    if isinstance(record, str):
        # Its columns, fixed on the module whose columns the subject's build reads: the first batch's are computed from the
        # registered configs the poison sets.
        batch2 = record in subjects_tier6_batch2.TIER6_BATCH2_SUBJECTS or record in subjects_tier6_record35.TIER6_RECORD35_SUBJECTS
        owner = subjects_tier6_batch2 if batch2 else subjects_tier6
        fixed = owner.columns(int(record.removeprefix("tier6-")))
        monkeypatch.setattr(owner, "columns", lambda record_id: fixed)

    _poison(monkeypatch)

    assert build(ObservedReader(root), "ohlc-test", None, **at) == first


# Record 43's build at its defaults asserts the registered anchors, which a synthetic set fails; record 47's identity holds at
# every cost, and on its fixture neither path breaches a cap or engages the governor at either, so none of its figures moves.
# A tier6 subject's maker column against its taker column, which record 69's one column has none of.
@pytest.mark.parametrize("record", _marked(sorted(set(ENTRY_POINTS) - {43, 47, "tier6-69"}, key=str)))
def test_a_builds_cost_keyword_moves_its_metrics(tmp_path, record):
    build, write, keywords, _ = ENTRY_POINTS[record]
    root, _ = write(tmp_path)
    if isinstance(record, str):
        metrics = build(ObservedReader(root), "ohlc-test", None)
        maker, taker = ({k.removeprefix(c): v for k, v in metrics.items() if k.startswith(c)} for c in ("maker_", "taker_"))
        assert set(maker) == set(taker) and maker != taker
        return
    maker = build(ObservedReader(root), "ohlc-test", None, **keywords())
    default = build(ObservedReader(root), "ohlc-test", None)

    assert maker != default
    if record == 34:
        # The two charges record 34's pin wrote as literals, which no poisoned name reaches: the base cost alone moves the
        # offset book's own figures, and the stress extra alone moves the stress between these two builds.
        for key in ("ann_sharpe_noc", "per_period_sharpe"):
            assert maker[key] != default[key], key
        base_only = {key: value for key, value in keywords().items() if key != "stress_extra"}
        stressed = build(ObservedReader(root), "ohlc-test", None, **base_only)["cost_stress_1_5x_sharpe_ann"]
        assert maker["cost_stress_1_5x_sharpe_ann"] != stressed


def test_record44s_dsr_deflates_at_the_count_it_is_given(tmp_path, monkeypatch):
    root, _ = _declared_series(tmp_path, subjects.SUBJECTS["record44-crossfreq"])
    inputs = _crossfreq_inputs(ObservedReader(root), "ohlc-test", None)
    counts = []

    def dsr(sr, n_obs, n_trials, var_trials):
        counts.append(n_trials)
        return 0.5

    monkeypatch.setattr(record44_legs, "benchmark_4h_net_of_cost", _bench_recorder([]))
    monkeypatch.setattr(record44_legs, "reality_check_pvalue", _spa_recorder([]))
    monkeypatch.setattr(record44_legs, "deflated_sharpe_ratio", dsr)

    legs = rederive_record44_legs(*inputs, var_trials=a1_family_var_trials_4h(), n_trials=5)

    assert counts == [5]
    assert legs["dsr"] == 0.5

    # The two tier6 builds that call it, once a column: record 47's at its family's count with itself, record 44's at the
    # function's own. Record 44's incumbent stands in for record 43's book, which is slow.
    monkeypatch.setattr(subjects_tier6, "rederive_record43_book", _record43_recorder([]))
    for name, count in (("tier6-47", 5), ("tier6-44", 4)):
        counts.clear()
        root, _ = _CONTRACT_DATASETS[name](tmp_path / name, subjects.SUBJECTS[name])
        subjects.SUBJECTS[name].build(ObservedReader(root), "ohlc-test", None)
        assert counts == [count] * len(subjects_tier6.columns(int(name.removeprefix("tier6-")))), name


_BOOK_DAYS = 240


def _book_set(tmp_path: Path) -> tuple:
    """Record44-crossfreq's ten assets at both grids over 240 days, written as `_declared_series` writes its 600: past the
    B sleeve's 200-day gate on the daily grid and `DECISIVE_START`'s 1380 bars on the 4h grid."""
    root = tmp_path / "data"
    subject = subjects.SUBJECTS["record44-crossfreq"]
    for i, asset in enumerate(subject.assets):
        for interval in subject.intervals:
            relpath = f"{asset}/EUR/{interval}.parquet"
            _write_series(root, "ohlc-test", relpath, _BOOK_DAYS * 1440 // interval, phase=i * 0.7, step=60 * interval)
    return _crossfreq_inputs(ObservedReader(root), "ohlc-test", None)


def _stand_ins(monkeypatch) -> None:
    """Record 43's two slow callees, its 4h benchmark and its A2 sleeve."""
    monkeypatch.setattr(record43_book, "benchmark_4h_net_of_cost", _bench_recorder([]))

    def a2_sleeve(h4_prices_ff, **keywords):
        n = len(h4_prices_ff["BTC"]) - 1
        return {a: [0.3 * math.sin(k / 40 + i) for k in range(n)] for i, a in enumerate(record43_book.ASSETS)}, {}

    monkeypatch.setattr(record43_book, "build_a2_sleeve", a2_sleeve)


def _maker43() -> dict:
    return _cost() | {"combined_config": _combined()}


def test_record43s_registered_anchors_are_asserted_at_the_registered_cost_alone(tmp_path, monkeypatch):
    inputs = _book_set(tmp_path)
    _stand_ins(monkeypatch)
    build = record43_book.build_combined_system
    nets = []

    # On this set record 33's net and its benchmark agree to rounding: a figure read off the benchmark in place of the
    # net would pass, so one bar of the net is lowered.
    def lowered(daily_prices, **kwargs):
        real = build(daily_prices, **kwargs)
        net = [r - 0.5 if k == len(real.net_of_cost) // 2 else r for k, r in enumerate(real.net_of_cost)]
        nets.append(net)
        return replace(real, net_of_cost=net)

    monkeypatch.setattr(record43_book, "build_combined_system", lowered)

    anchor = re.escape(f"!= {record43_book.QA_BENCH_DAILY}")
    with pytest.raises(AssertionError, match=rf"^daily bench Sharpe -?\d+\.\d{{4}} {anchor}$"):
        rederive_record43_book(*inputs, incumbent=None)

    book = rederive_record43_book(*inputs, incumbent=None, **_maker43())

    assert isinstance(book["qa"]["b_sleeve_daily_sharpe"], float)
    assert (book["record33_sharpe_full"], book["record33_maxdd"]) == (
        sharpe(nets[-1], periods_per_year=365),
        max_drawdown(nets[-1]),
    )


def test_record43s_criteria_follow_the_incumbent_they_are_given(tmp_path, monkeypatch):
    inputs = _book_set(tmp_path)
    _stand_ins(monkeypatch)

    def criteria(incumbent: tuple[float, float]) -> tuple[int, int]:
        book = rederive_record43_book(*inputs, incumbent=incumbent, **_maker43())
        return book["criterion_sharpe_primary"], book["criterion_dd_aware"]

    first = rederive_record43_book(*inputs, incumbent=(1e9, 0.0), **_maker43())

    assert (first["criterion_sharpe_primary"], first["criterion_dd_aware"]) == (0, 0)
    assert criteria((first["ann_sharpe_noc"], first["maxdd"] + 1.0)) == (1, 1)
    assert criteria((first["ann_sharpe_noc"], 0.0)) == (1, 0)


@pytest.mark.parametrize("row", ["34-daily", "43-daily", "43-h4"])
def test_record34s_and_43s_builds_refuse_a_close_before_they_divide_by_it(tmp_path, row):
    record, grid = row.split("-")
    daily_ts, daily_prices, h4_ts, h4_prices = _book_set(tmp_path)
    prices = daily_prices if grid == "daily" else h4_prices
    prices["ETH"] = [0.0 if k == len(prices["ETH"]) // 2 else close for k, close in enumerate(prices["ETH"])]

    with pytest.raises(PortfolioError, match=re.escape(f"{grid}_prices['ETH']")):
        if record == "34":
            record34_kill_bar(daily_ts, daily_prices, var_trials=0.01)
        else:
            rederive_record43_book(daily_ts, daily_prices, h4_ts, h4_prices, incumbent=None)


def _book_figure_spoilt(position: int, spoil: Callable) -> Callable[[Callable], Callable]:
    def wrap(real: Callable) -> Callable:
        def book(*args, **kwargs):
            figures = list(real(*args, **kwargs))
            figures[position] = spoil(figures[position])
            return tuple(figures)

        return book

    return wrap


def _book_result_spoilt(field: str, spoil: Callable) -> Callable[[Callable], Callable]:
    return _book_figure_spoilt(4, lambda result: replace(result, **{field: spoil(getattr(result, field))}))


def _last_moved(values: list, move: Callable) -> list:
    return [*values[:-1], move(values[-1])]


def _stamp_moved(stamps: list[datetime]) -> list[datetime]:
    return _last_moved(stamps, lambda stamp: stamp + timedelta(hours=1))


def _first_asset_moved(prices: dict[str, list]) -> dict[str, list]:
    asset = next(iter(prices))
    return prices | {asset: _last_moved(prices[asset], lambda close: close * 1.01)}


def _return_moved(net: list[float]) -> list[float]:
    return _last_moved(net, lambda r: r + 1e-3)


def _first_asset_dropped(targets: dict[str, list[float]]) -> dict[str, list[float]]:
    """An asset dropped from the book's targets, so the engine holds an EUR leg the book lacks."""
    dropped = next(iter(targets))
    return {asset: weights for asset, weights in targets.items() if asset != dropped}


def _engine_btc_leg_held(real: Callable) -> Callable:
    def expand(row: dict[str, float]) -> dict[str, float]:
        expanded = real(row)
        return expanded | {next(symbol for symbol in expanded if symbol.endswith("/BTC")): 0.1}

    return expand


_GATES = ("g1_grids", "g2_book", "g4_btc_legs_zero")
# Each spoil, one clause of its gate's conjunction moved alone: the gate, and the name `_twelve_leg_identity` reads in
# `subjects_p1` with its wrapper.
_SPOILS = {
    "g1-daily_ts": ("g1_grids", "_crossfreq_book", _book_figure_spoilt(0, _stamp_moved)),
    "g1-daily_prices": ("g1_grids", "_crossfreq_book", _book_figure_spoilt(1, _first_asset_moved)),
    "g1-h4_ts": ("g1_grids", "_crossfreq_book", _book_figure_spoilt(2, _stamp_moved)),
    "g1-h4_prices": ("g1_grids", "_crossfreq_book", _book_figure_spoilt(3, _first_asset_moved)),
    "g2-governed_net": ("g2_book", "_crossfreq_book", _book_result_spoilt("governed_net", _return_moved)),
    "g2-ungoverned_net": ("g2_book", "_crossfreq_book", _book_result_spoilt("ungoverned_net", _return_moved)),
    "g2-eur_targets": ("g2_book", "_crossfreq_book", _book_result_spoilt("final_targets", _first_asset_dropped)),
    "g2-cap_breach_bars": ("g2_book", "_crossfreq_book", _book_result_spoilt("cap_breach_bars", lambda n: n + 1)),
    "g2-governor_engaged_bars": ("g2_book", "_crossfreq_book", _book_result_spoilt("governor_engaged_bars", lambda n: n + 1)),
    "g4-btc_leg": ("g4_btc_legs_zero", "_expand_to_basket", _engine_btc_leg_held),
}


def test_record47s_identity_compares_its_two_paths_at_the_column(tmp_path):
    root, _ = _twelve_symbol_series(tmp_path, subjects.SUBJECTS["record44-crossfreq"])
    keywords = ENTRY_POINTS[47].keywords

    identity = _twelve_leg_identity(ObservedReader(root), "ohlc-test", **keywords())

    # Neither path breaches a cap or engages the governor here, so a G2 that compared the counts with record 47's registered
    # ones would read 0.
    assert (identity["cap_breach_bars"], identity["governor_engaged_bars"]) == (0, 0)
    flags = (*_GATES, "criterion_identity")
    assert {key: identity[key] for key in flags} == dict.fromkeys(flags, 1)
    assert subjects_tier6.RULES[47](identity) == "adopt"


@pytest.mark.parametrize("spoil", sorted(_SPOILS))
def test_record47s_word_rejects_when_one_gate_reads_0(tmp_path, monkeypatch, spoil):
    root, _ = _twelve_symbol_series(tmp_path, subjects.SUBJECTS["record44-crossfreq"])
    keywords = ENTRY_POINTS[47].keywords
    gate, name, wrap = _SPOILS[spoil]
    monkeypatch.setattr(subjects_p1, name, wrap(getattr(subjects_p1, name)))

    identity = _twelve_leg_identity(ObservedReader(root), "ohlc-test", **keywords())

    # A net differs only under its own spoil, so the spoilt gate reads 0 by its own compare.
    nets = {net: identity[f"{net}_max_abs_diff_vs_record44"] > 0 for net in ("governed_net", "ungoverned_net")}
    assert nets == {net: spoil == f"g2-{net}" for net in nets}
    assert {key: identity[key] for key in _GATES} == {key: int(key != gate) for key in _GATES}
    assert identity["criterion_identity"] == 0
    assert subjects_tier6.RULES[47](identity) == "reject"
