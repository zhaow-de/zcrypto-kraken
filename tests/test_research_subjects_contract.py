"""Every subject of `cli/research/subjects.py` keeps its contract here, with the hub tables a new subject registers in: its
spec, keys and rule, its window honoured down to the reads, its kill bar deflated at its declared count, its metrics
held when the shared defaults move, and the errors a build raises.

Its tests reach `cli/alpha/__init__.py`, `cli/alpha/b1.py`, `cli/alpha/b1_exit.py`, `cli/alpha/b1_volume.py`,
`cli/alpha/b2.py`, `cli/alpha/b3.py`, `cli/alpha/b4.py`, `cli/alpha/errors.py`, `cli/alpha/m2_band.py`, `cli/alpha/m2_hedge.py`,
`cli/alpha/m2_sign.py`, `cli/backtest/errors.py`, `cli/benchmark/errors.py`, `cli/data/__init__.py`, `cli/derivatives/funding.py`,
`cli/features/__init__.py`, `cli/features/errors.py`, `cli/ohlc/dataset.py`, `cli/portfolio/errors.py`, `cli/registry/attempts.py`,
`cli/research/command.py`, `cli/research/subject_core.py`, `cli/research/subjects_b1.py`, `cli/research/subjects_b2.py`,
`cli/research/subjects_b3.py`, `cli/research/subjects_b4.py`, `cli/research/subjects_c3.py`,
`cli/research/subjects_m1.py`, `cli/research/subjects_m2.py`, `cli/research/subjects_m2_band.py`,
`cli/research/subjects_m2_hedge.py`, `cli/research/subjects_p1.py`,
`cli/research/subjects_r1.py`, `cli/research/subjects_s1.py`, `cli/research/subjects_tier6.py`, `cli/risk/errors.py`,
`cli/validation/dsr.py` and `tests/rolling_fixtures.py` through the research fixtures modules; each is named here so
`infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import ast
import functools
import inspect
import json
import math
import subprocess
import sys
import textwrap
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import polars as pl
import pytest

from cli.__main__ import app
from cli.data.manifest import build_manifest, series_entry
from cli.derivatives import perp_panel
from cli.ohlc.dataset import to_frame, write_parquet
from cli.onchain.freeze import SNAPSHOT_RELPATH
from cli.onchain.series import COLUMNS, SCHEMA
from cli.portfolio.builder import CombinedSystemConfig, build_combined_system
from cli.portfolio.crossfreq_system import CrossfreqSystemConfig
from cli.registry import budget
from cli.registry.observed import ObservedReader
from cli.research import subjects
from cli.research.subjects_tier6 import RECORD_SUBJECTS
from cli.validation import ValidationError
from tests.funding_read_fixtures import planted, write_sets
from tests.l2_fills_fixtures import write_l2_fills_set
from tests.l2_ladder_fixtures import write_l2_ladder_set
from tests.m2_sign_fixtures import walks, write_six
from tests.ranking_fixtures import ranking_dataset
from tests.research_b2_fixtures import (
    _B1_START,
    _B2_FULL_PREFLIGHT_KEYS,
    _B2_LIQ_Z3,
    _B2_METRIC_KEYS,
    _B2_OVERLAYS,
    _B2_READING_2_SPEC_KEYS,
    _B2_READING_SPEC_KEYS,
    _B2_REENTRIES,
    _B2_RERISK_SPEC_KEYS,
    _B2_START,
    _B2_TAPE_SPEC_KEYS,
    _B2_TAPE_START,
    SUBJECT_MODULES,
    _b1_dataset,
    _b2_dataset,
    _b2_overlay_dataset,
    _b2_reentry_dataset,
    _b2_tape_dataset,
    _overlay_metric_keys,
    _overlay_preflight_keys,
    _patching,
)
from tests.research_family_fixtures import (
    _B1_EXIT_METRIC_KEYS,
    _B1_EXIT_PREFLIGHT_KEYS,
    _B1_HOURLY_RV_METRIC_KEYS,
    _B1_HOURLY_RV_PREFLIGHT_KEYS,
    _B1_VOLUME_METRIC_KEYS,
    _B1_VOLUME_PREFLIGHT_KEYS,
    _B3_METRIC_KEYS,
    _B3_OVERLAY_ENGAGEMENT_KEYS,
    _B3_OVERLAY_TWIN_KEYS,
    _B3_PREFLIGHT_KEYS,
    _B4_LEG_SPEC_KEYS,
    _B4_METRIC_KEYS,
    _B4_PREFLIGHT_KEYS,
    _B4_SOL_METRIC_KEYS,
    _B4_SOL_PREFLIGHT_KEYS,
    _B4_SOL_START,
    _COMPUTE_ERRORS,
    _S1_RECENT_FROM,
    _S1_START,
    _b1_hourly_exit_dataset,
    _b1_hourly_rv_bar_sentinels,
    _b1_hourly_rv_dataset,
    _b1_volume_dataset,
    _b4_dataset,
    _b4_sol_dataset,
    _declared_series,
    _p1_revalidation_dataset,
    _s1_recent_dataset,
    _s1_trial_dataset,
    _twelve_symbol_series,
)
from tests.research_fixtures import (
    _COMBINED_METRIC_KEYS,
    _CROSSFREQ_METRIC_KEYS,
    _EPOCH_2020,
    _REPO,
    _anchor,
    _as_trial,
    _block_and_metrics,
    _daily_dataset,
    _rolling_set,
    _rows,
    _stub_dataset,
    _stub_subject,
    _write_series,
    runner,
)


def test_a_production_subject_honours_window_all_the_way_down_to_the_reads(tmp_path, monkeypatch):
    """The pass-through proof: `--window` must reach `ObservedReader.read_series`. If the closure
    drops it the run silently fits FULL history while its block stays self-consistent."""
    root = _daily_dataset(tmp_path, n=600)
    _anchor(monkeypatch, root)
    base = ["research", "eval", "--subject", "record33-combined", "--dataset", "ohlc-test"]

    full = runner.invoke(app, base)
    assert full.exit_code == 0, full.output
    windowed = runner.invoke(app, [*base, "--window", "2020-06-01 00:00:00+00:00", "2021-06-01 00:00:00+00:00"])
    assert windowed.exit_code == 0, windowed.output

    full_report, win_report = _block_and_metrics(full.output), _block_and_metrics(windowed.output)
    full_block = full_report["datasets"]["ohlc-test"]
    win_block = win_report["datasets"]["ohlc-test"]
    assert win_block["rows"] < full_block["rows"]
    assert win_block["span"][0] > full_block["span"][0]
    assert win_block["span"][1] < full_block["span"][1]
    assert set(win_report["metrics"]) == _COMBINED_METRIC_KEYS
    assert set(full_report["metrics"]) == _COMBINED_METRIC_KEYS
    assert win_report["metrics"] != full_report["metrics"], "a windowed fit that matches the full fit read no window"


@pytest.mark.parametrize("name", sorted(subjects.SUBJECTS))
def test_every_subject_declares_a_tracked_spec_its_keys_seeds_rule_and_incumbent(name):
    subject = subjects.SUBJECTS[name]
    tracked = subprocess.run(
        ["git", "-C", str(_REPO), "ls-files", "--error-unmatch", "--", str(subject.spec)], capture_output=True, text=True
    )
    assert tracked.returncode == 0, f"{name} declares the spec {subject.spec!r}, which git does not track: {tracked.stderr}"
    assert subject.metric_keys
    assert (subject.no_verdict is None) == (subject.verdict is None or subject.family in budget.FAMILY_CAP)
    assert subject.incumbent is None or subject.incumbent in subjects.SUBJECTS
    assert type(subject.seeds) is tuple and all(type(seed) is int for seed in subject.seeds)
    if subject.verdict is None:
        assert subject.family is None and subject.n_trials is None
    else:
        assert subject.family in budget.BUCKET_OF and type(subject.n_trials) is int and subject.n_trials >= 1


def test_a_capped_familys_subject_declares_no_stop(monkeypatch):
    monkeypatch.setitem(budget.BUCKET_OF, "STUB", "B")
    monkeypatch.setitem(budget.FAMILY_CAP, "STUB", 1)
    _stub_subject(monkeypatch, no_verdict=None)
    test_every_subject_declares_a_tracked_spec_its_keys_seeds_rule_and_incumbent("stub")

    _stub_subject(monkeypatch)

    with pytest.raises(AssertionError, match=r"\"the stub's stop\" is None\) == "):
        test_every_subject_declares_a_tracked_spec_its_keys_seeds_rule_and_incumbent("stub")


def _two_armed(rule) -> bool:
    """Whether `rule` is one plain `def` whose body, a docstring aside, is `return "park" if <condition> else "reject"`."""
    if inspect.unwrap(rule) is not rule:
        return False
    try:
        nodes = ast.parse(textwrap.dedent(inspect.getsource(rule))).body
    except OSError, TypeError, SyntaxError:
        return False
    if len(nodes) != 1 or type(nodes[0]) is not ast.FunctionDef or nodes[0].decorator_list:
        return False
    body = nodes[0].body[1:] if ast.get_docstring(nodes[0]) is not None else nodes[0].body
    if len(body) != 1:
        return False
    if type(body[0]) is not ast.Return or type(body[0].value) is not ast.IfExp:
        return False
    arms = (body[0].value.body, body[0].value.orelse)
    return [type(arm) is ast.Constant and arm.value for arm in arms] == ["park", "reject"]


def _plain(metrics):
    return "park" if metrics["ahead"] else "reject"


def _below_a_docstring(metrics):
    """The rule of two arms."""
    return "park" if metrics["ahead"] else "reject"


def _nested(metrics):
    return "park" if metrics["ahead"] else ("reject" if metrics["t"] < 2.0 else "adopt")


def _adopting(metrics):
    return "adopt" if metrics["ahead"] else "reject"


def _exchanged(metrics):
    return "reject" if metrics["ahead"] else "park"


def _in_a_statement(metrics):
    if metrics["ahead"]:
        return "park"
    else:
        return "reject"


def _else_none(metrics):
    return "park" if metrics["ahead"] else None


def _after_an_assignment(metrics):
    ahead = metrics["ahead"]
    return "park" if ahead else "reject"


def _before_a_second_statement(metrics):
    return "park" if metrics["ahead"] else "reject"
    return "adopt"


def _park_alone(metrics):
    return "park"


def _adopting_above_three(rule):
    @functools.wraps(rule)
    def wrapped(metrics):
        return "adopt" if metrics["t"] > 3.0 else rule(metrics)

    return wrapped


@_adopting_above_three
def _decorated(metrics):
    return "park" if metrics["ahead"] else "reject"


_a_lambda = lambda metrics: "park" if metrics["ahead"] else "reject"

_wrapped_by_a_call = _adopting_above_three(_plain)


def _unchanged(rule):
    return rule


@_unchanged
def _under_a_decorator_that_changes_nothing(metrics):
    return "park" if metrics["ahead"] else "reject"


_OF_ANOTHER_FORM = (
    _nested,
    _adopting,
    _exchanged,
    _in_a_statement,
    _else_none,
    _after_an_assignment,
    _before_a_second_statement,
    _park_alone,
    _decorated,
    _a_lambda,
    len,
    _wrapped_by_a_call,
    _under_a_decorator_that_changes_nothing,
)


def _capped(registry) -> tuple[str, ...]:
    return tuple(n for n, s in sorted(registry.items()) if s.verdict is not None and s.family in budget.FAMILY_CAP)


_CAPPED_SUBJECTS = _capped(subjects.SUBJECTS)


@pytest.mark.parametrize("name", _CAPPED_SUBJECTS)
def test_a_capped_familys_rule_is_one_conditional_of_park_and_reject(name):
    subject = subjects.SUBJECTS[name]
    if subject.verdict is not None and subject.family in budget.FAMILY_CAP:
        form = 'one plain def whose body is `return "park" if <condition> else "reject"`'
        assert _two_armed(subject.verdict), f"{name}'s rule, of a family with a cap of tries, is not {form}"


def test_a_rule_of_another_form_is_told_from_the_two_armed_one(monkeypatch):
    assert "m2-sign-60d" in _CAPPED_SUBJECTS
    assert _two_armed(_plain)
    assert _two_armed(_below_a_docstring)
    assert _decorated({"ahead": 0, "t": 4.0}) == "adopt"
    assert inspect.getsource(_decorated).startswith("@_adopting_above_three\ndef _decorated(")
    assert _wrapped_by_a_call({"ahead": 0, "t": 4.0}) == "adopt"
    for rule in _OF_ANOTHER_FORM:
        assert not _two_armed(rule), f"{rule!r} is read as the rule of two arms"

    monkeypatch.setitem(budget.BUCKET_OF, "STUB", "B")
    monkeypatch.setitem(budget.FAMILY_CAP, "STUB", 1)
    _stub_subject(monkeypatch, verdict=_plain, no_verdict=None)
    test_a_capped_familys_rule_is_one_conditional_of_park_and_reject("stub")
    plain = subjects.SUBJECTS["stub"]

    _stub_subject(monkeypatch, verdict=_nested, no_verdict=None)
    with pytest.raises(
        AssertionError, match='stub\'s rule, of a family with a cap of tries, is not one plain def whose body is `return "park" if '
    ):
        test_a_capped_familys_rule_is_one_conditional_of_park_and_reject("stub")
    registry = {"stub-b": plain, "stub-a": subjects.SUBJECTS["stub"], "stub-c": replace(plain, verdict=None)}
    assert _capped(registry) == ("stub-a", "stub-b")

    monkeypatch.delitem(budget.FAMILY_CAP, "STUB")
    _stub_subject(monkeypatch)
    test_a_capped_familys_rule_is_one_conditional_of_park_and_reject("stub")
    assert _capped(registry | {"stub": subjects.SUBJECTS["stub"]}) == ()


def test_each_subject_declares_the_metric_keys_its_build_returns():
    assert subjects.SUBJECTS["b2-funding-derisk"].metric_keys == _B2_METRIC_KEYS
    assert subjects.SUBJECTS["record33-combined"].metric_keys == _COMBINED_METRIC_KEYS
    assert subjects.SUBJECTS["record44-crossfreq"].metric_keys == _CROSSFREQ_METRIC_KEYS
    assert subjects.SUBJECTS["b1-hourly-rv"].metric_keys == _B1_HOURLY_RV_METRIC_KEYS
    assert subjects.SUBJECTS["b1-hourly-rv-preflight"].metric_keys == _B1_HOURLY_RV_PREFLIGHT_KEYS
    assert subjects.SUBJECTS["b1-volume-confirmation"].metric_keys == _B1_VOLUME_METRIC_KEYS
    assert subjects.SUBJECTS["b1-volume-confirmation-preflight"].metric_keys == _B1_VOLUME_PREFLIGHT_KEYS
    assert subjects.SUBJECTS["b1-hourly-channel-exits"].metric_keys == _B1_EXIT_METRIC_KEYS
    assert subjects.SUBJECTS["b1-hourly-channel-exits-preflight"].metric_keys == _B1_EXIT_PREFLIGHT_KEYS
    assert subjects.SUBJECTS["b2-funding-derisk-full"].metric_keys == _B2_METRIC_KEYS
    assert subjects.SUBJECTS["b2-funding-derisk-full-preflight"].metric_keys == _B2_FULL_PREFLIGHT_KEYS
    for name, (signal_key, _, _) in _B2_OVERLAYS.items():
        assert subjects.SUBJECTS[name].metric_keys == _overlay_metric_keys(signal_key)
        assert subjects.SUBJECTS[f"{name}-preflight"].metric_keys == _overlay_preflight_keys(signal_key)
    for name, (signal_key, *_) in _B2_REENTRIES.items():
        assert subjects.SUBJECTS[name].metric_keys == _overlay_metric_keys(signal_key)
        assert subjects.SUBJECTS[f"{name}-preflight"].metric_keys == _overlay_preflight_keys(signal_key)
    for name, (signal_key, *_) in _B2_LIQ_Z3.items():
        assert subjects.SUBJECTS[name].metric_keys == _overlay_metric_keys(signal_key)
        assert subjects.SUBJECTS[f"{name}-preflight"].metric_keys == _overlay_preflight_keys(signal_key)
    assert subjects.SUBJECTS["b4-ratio-legs"].metric_keys == _B4_METRIC_KEYS
    assert subjects.SUBJECTS["b4-ratio-legs-preflight"].metric_keys == _B4_PREFLIGHT_KEYS
    assert subjects.SUBJECTS["b4-leg-reading"].metric_keys == _B4_LEG_SPEC_KEYS
    assert subjects.SUBJECTS["b4-sol-noborrow-rolling"].metric_keys == _B4_SOL_METRIC_KEYS
    assert subjects.SUBJECTS["b4-sol-noborrow-rolling-preflight"].metric_keys == _B4_SOL_PREFLIGHT_KEYS
    assert subjects.SUBJECTS["b3-rank-tilt"].metric_keys == _B3_METRIC_KEYS
    assert subjects.SUBJECTS["b3-rank-tilt-preflight"].metric_keys == _B3_PREFLIGHT_KEYS
    assert subjects.SUBJECTS["b3-tilt-slow"].metric_keys == _B3_METRIC_KEYS
    assert subjects.SUBJECTS["b3-tilt-slow-preflight"].metric_keys == _B3_PREFLIGHT_KEYS
    assert subjects.SUBJECTS["b3-btc-overlay"].metric_keys == _B3_METRIC_KEYS | _B3_OVERLAY_ENGAGEMENT_KEYS | _B3_OVERLAY_TWIN_KEYS
    assert subjects.SUBJECTS["b3-btc-overlay-preflight"].metric_keys == _B3_PREFLIGHT_KEYS | _B3_OVERLAY_ENGAGEMENT_KEYS
    assert subjects.SUBJECTS["b2-liq-tape-reading"].metric_keys == _B2_TAPE_SPEC_KEYS
    assert subjects.SUBJECTS["b2-signal-reading"].metric_keys == _B2_READING_SPEC_KEYS
    assert subjects.SUBJECTS["b2-second-signal-reading"].metric_keys == _B2_READING_2_SPEC_KEYS
    assert subjects.SUBJECTS["b2-rerisk-reading"].metric_keys == _B2_RERISK_SPEC_KEYS


_RULED_FIXTURES = {
    "b1-hourly-channel-exits": _b1_hourly_exit_dataset,
    "b1-hourly-rv": _b1_hourly_rv_dataset,
    "b1-volume-confirmation": _b1_volume_dataset,
    "b2-funding-derisk": _b2_dataset,
    "b2-funding-derisk-full": _b2_dataset,
    "b2-funding-reentry": _b2_reentry_dataset,
    "b2-liq-derisk": _b2_overlay_dataset,
    "b2-liq-reentry": _b2_reentry_dataset,
    "b2-liq-z3-derisk": _b2_overlay_dataset,
    "b2-oi-derisk": _b2_overlay_dataset,
    "b2-ratio-derisk": _b2_overlay_dataset,
    "b3-rank-tilt": _b2_dataset,
    "b3-tilt-slow": _b2_dataset,
    "b3-btc-overlay": _b2_dataset,
    "b4-ratio-legs": _b4_dataset,
    "b4-sol-noborrow-rolling": _b4_sol_dataset,
    "c3-asopr-reentry": lambda tmp_path: _c3_dataset(tmp_path, subjects.SUBJECTS["c3-asopr-reentry"])[0],
    "p1-revalidation": _p1_revalidation_dataset,
    "p1-revalidation-2": _p1_revalidation_dataset,
    "p1-revalidation-3": _p1_revalidation_dataset,
    "p1-reprice": lambda tmp_path: _declared_series(tmp_path, subjects.SUBJECTS["p1-reprice"])[0],
    "s1-short-futures": _s1_trial_dataset,
    "s1-hold-futures": _s1_trial_dataset,
}
# Each ruled subject's count constant, which the tie raises so that a literal at a kill-bar site or a deflated Sharpe fails it.
_DECLARED_COUNT = {
    "b1-hourly-channel-exits": "_B1_EXIT_N_TRIALS",
    "b1-hourly-rv": "_B1_HOURLY_RV_N_TRIALS",
    "b1-volume-confirmation": "_B1_VOLUME_N_TRIALS",
    "b2-funding-derisk": "_B2_N_TRIALS",
    "b2-funding-derisk-full": "_B2_FULL_N_TRIALS",
    "b2-funding-reentry": "_B2_FUNDING_REENTRY_N_TRIALS",
    "b2-liq-derisk": "_B2_LIQ_N_TRIALS",
    "b2-liq-reentry": "_B2_LIQ_REENTRY_N_TRIALS",
    "b2-liq-z3-derisk": "_B2_LIQ_Z3_N_TRIALS",
    "b2-oi-derisk": "_B2_OI_N_TRIALS",
    "b2-ratio-derisk": "_B2_RATIO_N_TRIALS",
    "b3-rank-tilt": "_B3_N_TRIALS",
    "b3-tilt-slow": "_B3_SLOW_N_TRIALS",
    "b3-btc-overlay": "_B3_OVERLAY_N_TRIALS",
    "b4-ratio-legs": "_B4_N_TRIALS",
    "b4-sol-noborrow-rolling": "_B4_SOL_N_TRIALS",
    "c3-asopr-reentry": "_C3_ASOPR_REENTRY_N_TRIALS",
    "p1-revalidation": "_P1_REVALIDATION_N_TRIALS",
    "p1-revalidation-2": "_P1_REVALIDATION_2_N_TRIALS",
    "p1-revalidation-3": "_P1_REVALIDATION_3_N_TRIALS",
    "p1-reprice": "_P1_REPRICE_N_TRIALS",
    "s1-short-futures": "_S1_N_TRIALS",
    "s1-hold-futures": "_S1_HOLD_N_TRIALS",
}
# A ruled subject whose rule reads no kill bar, so no count deflates anything in it.
_WITHOUT_A_KILL_BAR = {"r1-coin-ranking", "m2-sign-60d", "m2-hedge-30d", "m2-band-56d"}


def test_the_ruled_subjects_declare_their_families_and_trial_counts():
    declared = {name: (s.family, s.n_trials) for name, s in subjects.SUBJECTS.items() if s.verdict is not None}
    assert declared == {
        "b1-hourly-channel-exits": ("B1", 5),
        "b1-hourly-rv": ("B1", 3),
        "b1-volume-confirmation": ("B1", 4),
        "b2-funding-derisk": ("B2", 1),
        "b2-funding-derisk-full": ("B2", 1),
        "b2-funding-reentry": ("B2", 6),
        "b2-liq-derisk": ("B2", 4),
        "b2-liq-reentry": ("B2", 5),
        "b2-liq-z3-derisk": ("B2", 7),
        "b2-oi-derisk": ("B2", 2),
        "b2-ratio-derisk": ("B2", 3),
        "b3-rank-tilt": ("B3", 1),
        "b3-tilt-slow": ("B3", 2),
        "b3-btc-overlay": ("B3", 3),
        "b4-ratio-legs": ("B4", 1),
        "b4-sol-noborrow-rolling": ("B4", 2),
        "c3-asopr-reentry": ("C3", 1),
        "p1-revalidation": ("P1", 6),
        "p1-revalidation-2": ("P1", 8),
        "p1-revalidation-3": ("P1", 9),
        "p1-reprice": ("P1", 7),
        "s1-short-futures": ("S1", 1),
        "s1-hold-futures": ("S1", 2),
        "r1-coin-ranking": ("R1", 1),
        "m2-sign-60d": ("M2", 1),
        "m2-hedge-30d": ("M2", 2),
        "m2-band-56d": ("M2", 3),
    }
    assert set(_RULED_FIXTURES) == set(_DECLARED_COUNT) == set(declared) - _WITHOUT_A_KILL_BAR


@pytest.mark.parametrize("name", sorted(_RULED_FIXTURES))
def test_every_ruled_subjects_kill_bar_deflates_at_its_declared_count(tmp_path, monkeypatch, name):
    # The module whose globals the build reads: a patch on another module's name reaches nothing.
    module = sys.modules[subjects.SUBJECTS[name].build.__module__]
    assert getattr(module, _DECLARED_COUNT[name]) == subjects.SUBJECTS[name].n_trials
    raised = subjects.SUBJECTS[name].n_trials + 1
    monkeypatch.setattr(module, _DECLARED_COUNT[name], raised)
    monkeypatch.setitem(subjects.SUBJECTS, name, replace(subjects.SUBJECTS[name], n_trials=raised))
    counts = []

    def recorder(*args, n_trials, **kwargs):
        counts.append(n_trials)
        return _b1_hourly_rv_bar_sentinels("B", passes=True)

    def dsr_recorder(*args, n_trials, **kwargs):
        counts.append(n_trials)
        return 0.5

    _patching(monkeypatch, "a1_kill_bar", recorder)
    monkeypatch.setattr("cli.portfolio.revalidation.deflated_sharpe_ratio", dsr_recorder)
    monkeypatch.setattr("cli.portfolio.repricing.deflated_sharpe_ratio", dsr_recorder)

    subjects.SUBJECTS[name].build(ObservedReader(_RULED_FIXTURES[name](tmp_path)), "ohlc-test", None)

    assert counts and set(counts) == {raised}


def _c2_dataset(tmp_path: Path, subject: subjects.Subject) -> tuple[Path, datetime]:
    root = tmp_path / "data"
    relpaths = [f"{asset}/EUR/15.parquet" for asset in subject.assets] + ["ETH/BTC/15.parquet", "SOL/BTC/15.parquet"]
    for i, relpath in enumerate(relpaths):
        _write_series(root, "ohlc-test", relpath, 200, phase=i * 0.7, step=900)
    return root, datetime.fromtimestamp(_EPOCH_2020, UTC)


def _c3_dataset(tmp_path: Path, subject: subjects.Subject) -> tuple[Path, datetime]:
    """A two-year snapshot under `ohlc-test`, from a year before the first day of the ten `ohlc-full` legs it reads by name."""
    root = _daily_dataset(tmp_path, dataset="ohlc-full")
    n = 731
    columns = {column: [1.0 + 0.5 * math.sin(j / 11.0 + i) for j in range(n)] for i, column in enumerate(COLUMNS[3:])}
    columns["price"] = [5000.0 + 10.0 * j for j in range(n)]
    snapshot = pl.DataFrame(
        {
            "ts": [datetime(2019, 1, 1, tzinfo=UTC) + timedelta(days=j) for j in range(n)],
            "last_height": list(range(n)),
            "last_hash": [f"{j:064x}" for j in range(n)],
        }
        | columns,
        schema=SCHEMA,
    )
    (root / "ohlc-test" / "BTC").mkdir(parents=True)
    snapshot.write_parquet(root / "ohlc-test" / SNAPSHOT_RELPATH)
    manifest = build_manifest(
        {SNAPSHOT_RELPATH: series_entry(snapshot, SNAPSHOT_RELPATH)},
        written_at="2021-01-01T00:00:00+00:00",
        provenance={"producer": "zcrypto onchain freeze", "as_of_line": {"relpath": "index/2020/12/31.json", "sha256": "5" * 64}},
    )
    (root / "ohlc-test" / "manifest.json").write_text(json.dumps(manifest))
    return root, datetime.fromtimestamp(_EPOCH_2020, UTC)


# A subject whose build reads a dataset it does not declare brings its own fixture here, and b1-window-only shares
# b1-conditioning's; the ruled B1 subjects and their pre-flights bring theirs, shorter than their declared series —
# `_B1_BARS` 4h bars against `_declared_series`' 600 days — because each row that evaluates them runs arm A's kill bar,
# and the trial's arm B's too, over the whole series; the p1-revalidation subjects bring theirs, their slice reading bars
# from 2026-07-10 that the declared series' 600 days from 2020 never reach; any other is fed its declared series.
_CONTRACT_DATASETS = {
    "b2-funding-derisk": lambda tmp_path, subject: (_b2_dataset(tmp_path), _B2_START),
    "b2-arm-a-bar": lambda tmp_path, subject: (_b2_dataset(tmp_path), _B2_START),
    "b2-funding-derisk-full": lambda tmp_path, subject: (_b2_dataset(tmp_path), _B2_START),
    "b2-funding-derisk-full-preflight": lambda tmp_path, subject: (_b2_dataset(tmp_path), _B2_START),
    "b2-oi-derisk": lambda tmp_path, subject: (_b2_overlay_dataset(tmp_path), _B2_START),
    "b2-oi-derisk-preflight": lambda tmp_path, subject: (_b2_overlay_dataset(tmp_path), _B2_START),
    "b2-ratio-derisk": lambda tmp_path, subject: (_b2_overlay_dataset(tmp_path), _B2_START),
    "b2-ratio-derisk-preflight": lambda tmp_path, subject: (_b2_overlay_dataset(tmp_path), _B2_START),
    "b2-liq-derisk": lambda tmp_path, subject: (_b2_overlay_dataset(tmp_path), _B2_START),
    "b2-liq-derisk-preflight": lambda tmp_path, subject: (_b2_overlay_dataset(tmp_path), _B2_START),
    "b2-liq-tape-reading": lambda tmp_path, subject: (_b2_tape_dataset(tmp_path), _B2_TAPE_START),
    "b2-liq-reentry": lambda tmp_path, subject: (_b2_reentry_dataset(tmp_path), _B2_START),
    "b2-liq-reentry-preflight": lambda tmp_path, subject: (_b2_reentry_dataset(tmp_path), _B2_START),
    "b2-funding-reentry": lambda tmp_path, subject: (_b2_reentry_dataset(tmp_path), _B2_START),
    "b2-funding-reentry-preflight": lambda tmp_path, subject: (_b2_reentry_dataset(tmp_path), _B2_START),
    "b2-signal-reading": lambda tmp_path, subject: (_b2_reentry_dataset(tmp_path), _B2_START),
    "b2-second-signal-reading": lambda tmp_path, subject: (_b2_overlay_dataset(tmp_path), _B2_START),
    "b2-rerisk-reading": lambda tmp_path, subject: (_b2_reentry_dataset(tmp_path), _B2_START),
    "b2-liq-z3-derisk": lambda tmp_path, subject: (_b2_overlay_dataset(tmp_path), _B2_START),
    "b2-liq-z3-derisk-preflight": lambda tmp_path, subject: (_b2_overlay_dataset(tmp_path), _B2_START),
    "b4-ratio-legs": lambda tmp_path, subject: (_b4_dataset(tmp_path), _B2_START),
    "b4-ratio-legs-preflight": lambda tmp_path, subject: (_b4_dataset(tmp_path), _B2_START),
    "b4-leg-reading": lambda tmp_path, subject: (_b4_dataset(tmp_path), _B2_START),
    "b4-sol-noborrow-rolling": lambda tmp_path, subject: (_b4_sol_dataset(tmp_path), _B4_SOL_START),
    "b4-sol-noborrow-rolling-preflight": lambda tmp_path, subject: (_b4_sol_dataset(tmp_path), _B4_SOL_START),
    "b3-rank-tilt": lambda tmp_path, subject: (_b2_dataset(tmp_path), _B2_START),
    "b3-rank-tilt-preflight": lambda tmp_path, subject: (_b2_dataset(tmp_path), _B2_START),
    "b3-tilt-slow": lambda tmp_path, subject: (_b2_dataset(tmp_path), _B2_START),
    "b3-tilt-slow-preflight": lambda tmp_path, subject: (_b2_dataset(tmp_path), _B2_START),
    "b3-btc-overlay": lambda tmp_path, subject: (_b2_dataset(tmp_path), _B2_START),
    "b3-btc-overlay-preflight": lambda tmp_path, subject: (_b2_dataset(tmp_path), _B2_START),
    "b1-conditioning": lambda tmp_path, subject: (_b1_dataset(tmp_path), _B1_START),
    "b1-window-only": lambda tmp_path, subject: (_b1_dataset(tmp_path, m15=False), _B1_START),
    "b1-hourly-rv": lambda tmp_path, subject: (_b1_hourly_rv_dataset(tmp_path), _B1_START),
    "b1-hourly-rv-preflight": lambda tmp_path, subject: (_b1_hourly_rv_dataset(tmp_path), _B1_START),
    "b1-volume-confirmation": lambda tmp_path, subject: (_b1_volume_dataset(tmp_path), _B1_START),
    "b1-volume-confirmation-preflight": lambda tmp_path, subject: (_b1_volume_dataset(tmp_path), _B1_START),
    "b1-hourly-channel-exits": lambda tmp_path, subject: (_b1_hourly_exit_dataset(tmp_path), _B1_START),
    "b1-hourly-channel-exits-preflight": lambda tmp_path, subject: (_b1_hourly_exit_dataset(tmp_path), _B1_START),
    "c2-lead-lag-reading": _c2_dataset,
    "c1-maker-fill-reading": lambda tmp_path, subject: (tmp_path / "data", write_l2_fills_set(tmp_path / "data", "ohlc-test")),
    "p1-revalidation": lambda tmp_path, subject: (_p1_revalidation_dataset(tmp_path), datetime(2025, 1, 1, tzinfo=UTC)),
    "p1-revalidation-2": lambda tmp_path, subject: (_p1_revalidation_dataset(tmp_path), datetime(2025, 1, 1, tzinfo=UTC)),
    "p1-revalidation-3": lambda tmp_path, subject: (_p1_revalidation_dataset(tmp_path), datetime(2025, 1, 1, tzinfo=UTC)),
    "engine-cost-reading": lambda tmp_path, subject: (tmp_path / "data", write_l2_ladder_set(tmp_path / "data", "ohlc-test")),
    "c3-onchain-reading": _c3_dataset,
    "c3-asopr-reentry": _c3_dataset,
    "c3-asopr-reentry-preflight": _c3_dataset,
    "s1-short-futures": lambda tmp_path, subject: (_s1_trial_dataset(tmp_path), _S1_START),
    "s1-hold-futures": lambda tmp_path, subject: (_s1_trial_dataset(tmp_path), _S1_START),
    "s1-short-recent": lambda tmp_path, subject: (_s1_recent_dataset(tmp_path), _S1_RECENT_FROM),
    "s1-hold-recent": lambda tmp_path, subject: (_s1_recent_dataset(tmp_path), _S1_RECENT_FROM),
    "r1-coin-ranking-checks": lambda tmp_path, subject: (ranking_dataset(tmp_path), datetime(2020, 10, 1, tzinfo=UTC)),
    "r1-coin-ranking": lambda tmp_path, subject: (ranking_dataset(tmp_path), datetime(2020, 10, 1, tzinfo=UTC)),
    "m1-funding-read": lambda tmp_path, subject: (write_sets(tmp_path / "data", planted("lasting")), perp_panel.START),
    "m2-sign-60d": lambda tmp_path, subject: (write_six(tmp_path / "data", walks(0, coins=11)), perp_panel.START),
    "m2-hedge-30d": lambda tmp_path, subject: (write_six(tmp_path / "data", walks(0, coins=11)), perp_panel.START),
    "m2-band-56d": lambda tmp_path, subject: (write_six(tmp_path / "data", walks(0, coins=11)), perp_panel.START),
}
_CONTRACT_DATASETS |= {
    **{f"tier6-{record_id}": _CONTRACT_DATASETS.get(name, _declared_series) for record_id, name in RECORD_SUBJECTS.items()},
    "tier6-34": _declared_series,
    "tier6-43": _declared_series,
    "tier6-44": _declared_series,
    "tier6-47": _twelve_symbol_series,
}

# The real daily set's first stamp: a second-batch group-B record reads gated-B1's 2014 slice, which holds bars after its
# 200-bar gate opens at bar 199 only on a set from there.
_FIRST_DAILY_STAMP = datetime(2013, 9, 10, tzinfo=UTC)


def _declared_series_from_2013(tmp_path: Path, subject: subjects.Subject) -> tuple[Path, datetime]:
    """`_declared_series`' 600 days of each declared asset, from the real daily set's first stamp."""
    root = tmp_path / "data"
    start = int(_FIRST_DAILY_STAMP.timestamp())
    for i, asset in enumerate(subject.assets):
        for interval in subject.intervals:
            rows = _rows(600 * 1440 // interval, phase=i * 0.7, start=start, step=60 * interval)
            write_parquet(to_frame(rows), root / "ohlc-test" / f"{asset}/EUR/{interval}.parquet")
    return root, _FIRST_DAILY_STAMP


# Records 25-32's subjects, each read only once `MATCHED` names it.
_CONTRACT_DATASETS |= {f"tier6-{record_id}": _declared_series_from_2013 for record_id in range(25, 33)}


def _a_close_zeroed(path: Path) -> None:
    frame = pl.read_parquet(path)
    closes = frame["close"].to_list()
    closes[len(closes) // 2] = 0.0
    frame.with_columns(close=pl.Series(closes, dtype=frame.schema["close"])).write_parquet(path)


def _no_close(path: Path) -> None:
    frame = pl.read_parquet(path)
    frame.with_columns(close=pl.lit(None, dtype=frame.schema["close"])).write_parquet(path)


def _first_bar_dropped(path: Path) -> None:
    pl.read_parquet(path).slice(1).write_parquet(path)


# Each spoils the named asset's file at one declared interval per row, so a guard holding one grid and not another fails.
_CONTRACT_SPOILS = {
    "a-zero-close": ("ETH", _a_close_zeroed),
    "an-asset-never-closes": ("ETH", _no_close),
    "btc-absent-at-the-first-stamp": ("BTC", _first_bar_dropped),
}
_CONTRACT_WINDOWS = ("1-bar-window", "2-bar-window", "5-bar-window")


def _contract_rows() -> list:
    rows = []
    for name in sorted(subjects.SUBJECTS):
        rows += [pytest.param(name, case, None, id=f"{name}-{case}") for case in ("evaluates", *_CONTRACT_WINDOWS)]
        rows += [
            pytest.param(name, case, interval, id=f"{name}-{case}-on-{interval}")
            for interval in subjects.SUBJECTS[name].intervals
            for case in _CONTRACT_SPOILS
            if subjects.SUBJECTS[name].assets
        ]
    return rows


@pytest.mark.parametrize(("name", "case", "interval"), _contract_rows())
def test_every_subject_evaluates_its_fixture_and_ends_an_input_it_cannot_evaluate_in_an_exit(
    tmp_path, monkeypatch, name, case, interval
):
    subject = subjects.SUBJECTS[name]
    root, start = _CONTRACT_DATASETS.get(name, _declared_series)(tmp_path, subject)
    _anchor(monkeypatch, root)
    args = ["research", "eval", "--subject", name, "--dataset", "ohlc-test"]
    spoilt = None
    if case in _CONTRACT_WINDOWS:
        end = start + timedelta(minutes=max(subject.intervals) * (int(case.split("-")[0]) - 1))
        args += ["--window", str(start), str(end)]
    elif case in _CONTRACT_SPOILS:
        asset, spoil = _CONTRACT_SPOILS[case]
        spoilt = f"ohlc-test/{asset}/EUR/{interval}.parquet"
        spoil(root / spoilt)

    result = runner.invoke(app, [*args, *_as_trial(name, tmp_path)])

    assert result.exception is None or isinstance(result.exception, SystemExit), "a refusal ends in an exit, never a traceback"
    if case == "evaluates":
        assert result.exit_code == 0, result.output
        assert set(_block_and_metrics(result.output)["metrics"]) == subject.metric_keys
    elif case in _CONTRACT_WINDOWS:
        assert result.exit_code == 1
        assert f"{name} over the window {args[-2]} .. {args[-1]}" in result.output
    elif case == "a-zero-close":
        assert result.exit_code == 1
        assert f"{name} over the full history" in result.output
    elif result.exit_code == 1:
        # A subject may evaluate an asset that never closes or a late first BTC bar; one that refuses names where.
        assert f"{name} over the full history" in result.output or spoilt in result.output


def test_the_contract_names_every_subject_module():
    files = {Path(module.__file__).resolve().relative_to(_REPO).as_posix() for module in SUBJECT_MODULES}
    assert files == {path.relative_to(_REPO).as_posix() for path in (_REPO / "cli" / "research").glob("subject*.py")}


@dataclass(frozen=True)
class _MovedCrossfreqDefaults(CrossfreqSystemConfig):
    fee_per_side: float = 0.0045
    spread_per_side: float = 0.0010
    a2_arms: tuple[tuple[tuple[int, int, int], float], ...] = (((10, 30, 60), 0.15), ((40, 80, 160), 0.08))


@pytest.mark.parametrize("name", sorted(subjects.SUBJECTS))
def test_every_subjects_metrics_hold_when_the_shared_defaults_move(tmp_path, monkeypatch, name):
    subject = subjects.SUBJECTS[name]
    root, _ = _CONTRACT_DATASETS.get(name, _declared_series)(tmp_path, subject)
    pinned = subject.build(ObservedReader(root), "ohlc-test", None)
    # The class's own defaults, which every module's build reads, where a patch on one module's name reaches that module alone.
    monkeypatch.setattr(CrossfreqSystemConfig.__init__, "__defaults__", _MovedCrossfreqDefaults.__init__.__defaults__)
    monkeypatch.setitem(build_combined_system.__kwdefaults__, "config", CombinedSystemConfig(spot_fee_per_side=0.0045))

    assert subject.build(ObservedReader(root), "ohlc-test", None) == pinned


def _record44_frozen(tmp_path: Path, asset: str, spoil) -> tuple[Path, list[str]]:
    root, _ = _declared_series(tmp_path, subjects.SUBJECTS["record44-crossfreq"])
    spoil(root / "ohlc-test" / f"{asset}/EUR/1440.parquet")
    return root, ["--dataset", "ohlc-test"]


_ROLLING_FIRST_DAY = ["--window", "2026-10-01 00:00:00+00:00", "2026-10-03 20:00:00+00:00"]


@pytest.mark.parametrize(
    ("dataset", "message"),
    [
        pytest.param(
            lambda tmp_path: _record44_frozen(tmp_path, "ETH", _no_close),
            "ohlc-test/ETH/EUR/1440.parquet: no close in the window read",
            id="frozen-eth-never-closes",
        ),
        pytest.param(
            lambda tmp_path: _record44_frozen(tmp_path, "BTC", _first_bar_dropped),
            "ohlc-test/BTC/EUR/1440.parquet: no close at 2020-01-01 00:00:00+00:00, the first daily stamp of the window read",
            id="frozen-btc-absent-at-the-first-daily-stamp",
        ),
        pytest.param(
            lambda tmp_path: (
                _rolling_set(tmp_path, bar=lambda pair, day: {"close": None} if pair == "ETH/EUR" else {}),
                ["--dataset", "ohlc-rolling", "--as-of", "2026-10-03"],
            ),
            "ohlc-rolling ETH/EUR at 1440 minutes as of 2026-10-03: no close in the window read",
            id="rolling-eth-never-closes",
        ),
        pytest.param(
            lambda tmp_path: (
                _rolling_set(tmp_path, holes={date(2026, 10, 1): {"BTC/EUR"}}),
                ["--dataset", "ohlc-rolling", "--as-of", "2026-10-03", "--accept-holes", *_ROLLING_FIRST_DAY],
            ),
            "ohlc-rolling BTC/EUR at 1440 minutes as of 2026-10-03: no close at 2026-10-01 00:00:00+00:00, the first daily "
            "stamp of the window read",
            id="rolling-btc-absent-at-the-first-daily-stamp",
        ),
    ],
)
def test_record44_refuses_a_grid_it_cannot_feed_naming_the_file_or_the_rolling_pair_and_grid(
    tmp_path, monkeypatch, dataset, message
):
    root, args = dataset(tmp_path)
    _anchor(monkeypatch, root)

    result = runner.invoke(app, ["research", "eval", "--subject", "record44-crossfreq", *args])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit), "a refusal ends in an exit, never a traceback"
    assert message in result.output


def _raising_subject(monkeypatch, error: type[Exception]) -> str:
    def build(reader, dataset, window, as_of=None, accept_holes=False):
        raise error("the stub's cause")

    monkeypatch.setitem(subjects.SUBJECTS, "raising-stub", subjects.Subject("raising-stub", (1440,), ("BTC",), build))
    return f"tests/test_research_subjects_contract.py:{build.__code__.co_firstlineno + 1}"


@pytest.mark.parametrize("error", _COMPUTE_ERRORS, ids=lambda error: error.__name__)
def test_a_compute_package_error_ends_in_an_exit_naming_subject_window_dataset_class_and_raise_site(tmp_path, monkeypatch, error):
    _anchor(monkeypatch, _stub_dataset(tmp_path))
    site = _raising_subject(monkeypatch, error)
    start, end = "2020-01-02 00:00:00+00:00", "2020-01-05 00:00:00+00:00"

    result = runner.invoke(app, ["research", "eval", "--subject", "raising-stub", "--dataset", "ohlc-test", "--window", start, end])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit), "a refusal ends in an exit, never a traceback"
    cause = f"the stub's cause ({error.__name__} raised at {site})"
    assert f"raising-stub over the window {start} .. {end} of ohlc-test: {cause}" in result.output


@pytest.mark.parametrize(
    ("dataset", "flags", "where"),
    [
        pytest.param("ohlc-test", [], "the full history of ohlc-test", id="frozen-full-history"),
        pytest.param("ohlc-rolling", ["--as-of", "2026-10-02"], "the full history of ohlc-rolling as of 2026-10-02", id="as-of"),
    ],
)
def test_a_compute_package_error_names_the_full_history_and_the_as_of_day(tmp_path, monkeypatch, dataset, flags, where):
    _rolling_set(tmp_path)
    _anchor(monkeypatch, _stub_dataset(tmp_path))
    site = _raising_subject(monkeypatch, ValidationError)

    result = runner.invoke(app, ["research", "eval", "--subject", "raising-stub", "--dataset", dataset, *flags])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit), "a refusal ends in an exit, never a traceback"
    assert f"raising-stub over {where}: the stub's cause (ValidationError raised at {site})" in result.output


def test_a_plain_python_exception_in_a_build_escapes_as_itself(tmp_path, monkeypatch):
    _anchor(monkeypatch, _stub_dataset(tmp_path))
    _raising_subject(monkeypatch, ValueError)

    result = runner.invoke(app, ["research", "eval", "--subject", "raising-stub", "--dataset", "ohlc-test"])

    assert type(result.exception) is ValueError, "a plain Python exception is a fault in the code, never a refusal"
    assert str(result.exception) == "the stub's cause"


# A fresh interpreter's start-up, as a container's: every path the six read functions are handed is recorded from before the
# command's import, then each second-batch subject is declared as its module declares the records `MATCHED` names, and
# record 35's as its own module declares it; last, each function reads one file of the repository, so a recorder that misses
# its calls fails the case.
_START_UP = """
import builtins, io, json, os, pathlib, sys

opened = []


def _recording(owner, name):
    real = getattr(owner, name)

    def record(first, *args, **kwargs):
        if isinstance(first, (str, bytes, os.PathLike)):
            opened.append(os.fsdecode(first))
        return real(first, *args, **kwargs)

    setattr(owner, name, record)


READS = (
    (builtins, "open", lambda path: open(path).close()),
    (io, "open", lambda path: io.open(path).close()),
    (os, "open", lambda path: os.close(os.open(path, os.O_RDONLY))),
    (pathlib.Path, "open", lambda path: pathlib.Path(path).open().close()),
    (pathlib.Path, "read_text", lambda path: pathlib.Path(path).read_text()),
    (pathlib.Path, "read_bytes", lambda path: pathlib.Path(path).read_bytes()),
)
for owner, name, _ in READS:
    _recording(owner, name)

import cli.__main__
from cli.research import subjects_tier6_batch2, subjects_tier6_record35, tier6_batch2_control

for record_id in tier6_batch2_control.RECORDS:
    subjects_tier6_batch2._subject(record_id, (tier6_batch2_control.grid(record_id)[0],))
subjects_tier6_record35._subject((tier6_batch2_control.grid(35)[0],))

at_start_up = list(opened)
recorded = {}
for owner, name, read in READS:
    before = len(opened)
    read("pyproject.toml")
    recorded[f"{owner.__name__}.{name}"] = "pyproject.toml" in opened[before:]
tests = sorted(module for module in sys.modules if module == "tests" or module.startswith("tests."))
control = "cli.research.tier6_record35_control" in sys.modules
print(json.dumps({"cwd": os.getcwd(), "prefix": sys.prefix, "opened": at_start_up, "recorded": recorded, "tests": tests, "control": control}))
"""


def test_the_start_up_closure_reads_no_file_and_imports_no_test_module():
    run = subprocess.run([sys.executable, "-c", _START_UP], cwd=_REPO, capture_output=True, text=True)

    assert run.returncode == 0, run.stderr
    seen = json.loads(run.stdout.splitlines()[-1])
    assert seen["recorded"] == dict.fromkeys(
        ("builtins.open", "io.open", "os.open", "Path.open", "Path.read_text", "Path.read_bytes"), True
    )
    prefix = Path(seen["prefix"]).resolve()
    read = [(Path(seen["cwd"]) / path).resolve() for path in seen["opened"]]
    assert [path for path in read if path.is_relative_to(_REPO) and not path.is_relative_to(prefix)] == []
    assert seen["tests"] == []
    assert seen["control"] is False, "record 35's control entered the start-up closure"
