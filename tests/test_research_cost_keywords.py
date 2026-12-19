"""Each in-scope build's cost keywords, by effect: at the maker column's keywords a build holds once every module-level cost
name and every cost-named default it could read in their place is poisoned, and the keywords move its metrics."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path

import pytest

from cli.alpha import coin_ranking
from cli.portfolio import record43_book, record44_legs
from cli.portfolio.builder import CombinedSystemConfig
from cli.portfolio.crossfreq_system import CrossfreqSystemConfig
from cli.registry.observed import ObservedReader
from cli.research import subject_core, subjects, subjects_p1
from tests.research_b2_fixtures import SUBJECT_MODULES
from tests.research_family_fixtures import _declared_series
from tests.test_research_subjects_contract import _CONTRACT_DATASETS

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
    """Record 64's own blend of maker and taker fills at Tier 6's two fees, and its rebuild at the registered basis."""
    basis = subjects_p1._P1_REPRICE_CONFIG
    share = (basis.fee_per_side - 0.0040) / (0.0080 - 0.0040)
    fee = (1 - share) * _SPOT_MAKER_FEE + share * _SPOT_TAKER_FEE
    return {"basis": replace(basis, fee_per_side=fee), "registered": subject_core._RECORD44_CONFIG}


def _s1() -> dict:
    return {"config": _spot(), "futures_cost": _S1_FUTURES_COST}


def _entry(name: str, keywords: Callable[[], dict]) -> tuple:
    def write(tmp_path: Path) -> tuple[Path, datetime]:
        return _CONTRACT_DATASETS.get(name, _declared_series)(tmp_path, subjects.SUBJECTS[name])

    return subjects.SUBJECTS[name].build, write, keywords


ENTRY_POINTS: dict[int, tuple[Callable, Callable[[Path], tuple[Path, datetime]], Callable[[], dict]]] = {
    33: _entry("record33-combined", lambda: {"config": _combined()}),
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
_POISONED_MODULES = (*SUBJECT_MODULES, record43_book, record44_legs, coin_ranking)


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


_RECORDS = [
    pytest.param(
        record,
        marks=pytest.mark.xfail(strict=True, reason="keyword in the next commit") if record in (65, 67, 68, 69) else (),
    )
    for record in sorted(ENTRY_POINTS)
]


@pytest.mark.parametrize("record", _RECORDS)
def test_a_builds_cost_keyword_reaches_every_site_it_charges(tmp_path, monkeypatch, record):
    build, write, keywords = ENTRY_POINTS[record]
    root, _ = write(tmp_path)
    at = keywords()
    first = build(ObservedReader(root), "ohlc-test", None, **at)

    _poison(monkeypatch)

    assert build(ObservedReader(root), "ohlc-test", None, **at) == first


@pytest.mark.parametrize("record", _RECORDS)
def test_a_builds_cost_keyword_moves_its_metrics(tmp_path, record):
    build, write, keywords = ENTRY_POINTS[record]
    root, _ = write(tmp_path)

    assert build(ObservedReader(root), "ohlc-test", None, **keywords()) != build(ObservedReader(root), "ohlc-test", None)
