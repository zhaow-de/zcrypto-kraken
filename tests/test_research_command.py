"""`zcrypto research eval` — the committed door to the registry (spec 00086) and to the readings ledger (spec 00129).

Its tests reach `cli/data/__init__.py`, `cli/derivatives/funding.py`, `cli/ohlc/dataset.py`, `cli/registry/budget.py`
and `docs/specs/00086-verifiable-dataset-provenance-design.md` through the research fixtures modules; each is named here
so `infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
from datetime import date
from pathlib import Path

import polars as pl
import pytest
import typer

from cli.__main__ import app
from cli.portfolio.crossfreq_system import CrossfreqSystemConfig
from cli.registry import attempts
from cli.registry.record import compute_hash
from cli.research import command as research_command
from cli.research import subject_core, subjects
from cli.validation import ValidationError
from tests.research_b2_fixtures import _B2_START, _B2_WINDOW_BARS, _b2_dataset, _b2_eval
from tests.research_fixtures import (
    _CLEAN_HEAD,
    _EUR_PAIRS,
    _REPO,
    _STUB_DECLARED,
    _STUB_SPEC,
    _anchor,
    _as_trial,
    _block_and_metrics,
    _daily_dataset,
    _git_repo,
    _kept,
    _log_lines,
    _raising_stub,
    _register_args,
    _rolling_set,
    _stub_dataset,
    _stub_eval,
    _stub_subject,
    runner,
)
from tests.rolling_fixtures import HOLE
from tests.test_trial_registry_provenance import LEDGER, REGISTRY, _trials, live_entries

_COMMITTED_REGISTRY = _REPO / "docs" / "reference" / "trial-registry.jsonl"
# Read at import: `tests/conftest.py`'s autouse nets move both before every test.
_DEFAULT_REGISTRY, _DEFAULT_LEDGER = research_command._REGISTRY, research_command._LEDGER


def _reading_args(ledger: Path) -> list[str]:
    return ["--reading", "--ledger", str(ledger), "--iteration", "iter-001"]


def test_eval_reports_the_block_and_writes_no_record_without_register(tmp_path, monkeypatch):
    root = _stub_dataset(tmp_path)
    registry = tmp_path / "registry.jsonl"
    _stub_subject(monkeypatch, verdict=None, no_verdict=None)
    _anchor(monkeypatch, root, registry)

    result = runner.invoke(app, ["research", "eval", "--subject", "stub", "--dataset", "ohlc-test"])

    assert result.exit_code == 0, result.output
    assert '"rows": 10' in result.output
    assert "inert (0 vouched hashes)" in result.output
    assert not registry.exists(), "a read-only eval must not touch the registry"


def test_register_appends_one_schema_6_record_whose_hash_derives_from_the_observed_block(tmp_path, monkeypatch):
    root = _stub_dataset(tmp_path)
    registry = tmp_path / "registry.jsonl"
    _stub_subject(monkeypatch)
    _anchor(monkeypatch, root, registry)

    result = runner.invoke(
        app,
        ["research", "eval", "--subject", "stub", "--dataset", "ohlc-test", *_register_args(registry, n_trials=1)],
    )

    assert result.exit_code == 0, result.output
    lines = registry.read_text().splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])
    assert record["schema_version"] == 6
    assert record["dataset_hash"] == compute_hash(record["datasets"])
    assert list(record["datasets"]["ohlc-test"]["files"]) == ["BTC/EUR/1440.parquet"]
    assert record["run_ref"].startswith("cli/research/command.py")


def test_a_register_run_that_forgets_to_anchor_lands_off_the_committed_ledger(tmp_path, monkeypatch):
    """The case the autouse fixture exists for: no `_anchor` and no `--registry`, so the append
    resolves the module default, and the row must land on the fixture's file with the committed
    ledger byte-identical. The pre-invoke assertion is what keeps this test from being the hazard
    itself if the fixture ever goes."""
    root = _stub_dataset(tmp_path)
    _stub_subject(monkeypatch)
    monkeypatch.setattr("cli.research.command._DATA_ROOT", root)
    assert research_command._REGISTRY != _COMMITTED_REGISTRY
    before = _COMMITTED_REGISTRY.read_bytes()

    result = runner.invoke(
        app,
        ["research", "eval", "--subject", "stub", "--dataset", "ohlc-test", "--register"]
        + ["--iteration", "iter-001", "--family", "STUB", "--n-trials", "1"],
    )

    assert result.exit_code == 0, result.output
    assert len(research_command._REGISTRY.read_text().splitlines()) == 1
    assert _COMMITTED_REGISTRY.read_bytes() == before


def test_the_commands_default_ledger_is_the_one_every_check_reads():
    assert _DEFAULT_LEDGER == LEDGER


def test_the_commands_default_registry_is_the_one_every_check_reads():
    assert _DEFAULT_REGISTRY == REGISTRY


def test_a_second_trial_in_a_family_needs_n_trials_above_the_recorded_count(tmp_path, monkeypatch):
    """A hardcoded `--n-trials` of 1 would forbid every second trial in a family."""
    root = _stub_dataset(tmp_path)
    registry = tmp_path / "registry.jsonl"
    _stub_subject(monkeypatch)
    _anchor(monkeypatch, root, registry)
    base = ["research", "eval", "--subject", "stub", "--dataset", "ohlc-test"]

    assert runner.invoke(app, [*base, *_register_args(registry, n_trials=1)]).exit_code == 0

    repeat = runner.invoke(app, [*base, *_register_args(registry, n_trials=1)])
    assert repeat.exit_code != 0
    assert "stub declares n_trials 1, and family STUB needs at least 2: 1 records, this run" in repeat.output
    assert "stub's n_trials is frozen by its trial 1: declare a new subject (a new name) for the further trial" in repeat.output
    assert len(registry.read_text().splitlines()) == 1

    _stub_subject(monkeypatch, "stub-2", n_trials=2)
    second = runner.invoke(app, [*_stub_eval("stub-2"), *_register_args(registry, n_trials=2)])
    assert second.exit_code == 0, second.output
    assert len(registry.read_text().splitlines()) == 2


def test_register_without_the_caller_fields_is_refused_naming_them(tmp_path, monkeypatch):
    root = _stub_dataset(tmp_path)
    registry = tmp_path / "registry.jsonl"
    _stub_subject(monkeypatch)
    _anchor(monkeypatch, root, registry)

    result = runner.invoke(
        app,
        ["research", "eval", "--subject", "stub", "--dataset", "ohlc-test", "--register", "--registry", str(registry)],
    )

    assert result.exit_code != 0
    for flag in ("--iteration", "--family", "--n-trials"):
        assert flag in result.output
    assert "--spec-hash" not in result.output and "--verdict" not in result.output
    assert not registry.exists()


# The autouse `_clean_tree` stubs the module's name; the cases over real repositories call the function itself.
_unstubbed_tree_state = research_command._tree_state


def test_the_tree_state_is_the_code_roots_whatever_the_cwd(tmp_path, monkeypatch):
    first = _git_repo(tmp_path / "first", "first.txt")
    second = _git_repo(tmp_path / "second", "second.txt")
    assert first != second
    monkeypatch.chdir(tmp_path / "second")

    assert _unstubbed_tree_state(tmp_path / "first") == (first, "")


@pytest.mark.parametrize("show", [None, "no"], ids=["default", "show-untracked-files-no"])
def test_the_tree_state_lists_an_untracked_file_whatever_the_repository_config_says(tmp_path, show):
    root = tmp_path / "repo"
    _git_repo(root)
    (root / "scratch").mkdir()
    (root / "scratch" / "new-design.md").write_text("draft\n")
    if show is not None:
        subprocess.run(["git", "-C", str(root), "config", "status.showUntrackedFiles", show], check=True)

    assert _unstubbed_tree_state(root)[1] == "?? scratch/new-design.md\n"


def test_a_tree_whose_index_cannot_be_read_is_refused_never_read_clean(tmp_path, capsys):
    root = tmp_path / "repo"
    _git_repo(root)
    with open(root / ".git" / "index", "r+b") as index:
        index.truncate(20)

    with pytest.raises(typer.Exit) as refused:
        _unstubbed_tree_state(root)

    assert refused.value.exit_code == 1
    assert "git status failed" in capsys.readouterr().err


def test_a_directory_that_is_no_repository_is_refused(tmp_path, capsys):
    (tmp_path / "plain").mkdir()

    with pytest.raises(typer.Exit) as refused:
        _unstubbed_tree_state(tmp_path / "plain")

    assert refused.value.exit_code == 1
    assert "is not a git checkout" in capsys.readouterr().err


def test_a_register_run_from_an_unclean_tree_is_refused_before_the_fit_listing_the_paths(tmp_path, monkeypatch):
    registry = tmp_path / "registry.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    calls = _stub_subject(monkeypatch)
    dirt = " M cli/research/subjects.py\n?? docs/specs/00999-scratch-design.md\n"
    monkeypatch.setattr(research_command, "_tree_state", lambda root: (_CLEAN_HEAD, dirt))

    result = runner.invoke(app, [*_stub_eval(), *_register_args(registry, n_trials=1)])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "cli/research/subjects.py" in result.output and "docs/specs/00999-scratch-design.md" in result.output
    assert calls == []
    assert not registry.exists()


@pytest.mark.parametrize(
    "after",
    [pytest.param(("b" * 40, ""), id="head-moved"), pytest.param((_CLEAN_HEAD, "?? scratch.py\n"), id="tree-dirtied")],
)
def test_a_tree_that_changes_during_the_fit_is_refused_and_nothing_recorded(tmp_path, monkeypatch, after):
    registry = tmp_path / "registry.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    calls = _stub_subject(monkeypatch)
    states = iter([(_CLEAN_HEAD, ""), after])
    monkeypatch.setattr(research_command, "_tree_state", lambda root: next(states))

    result = runner.invoke(app, [*_stub_eval(), *_register_args(registry, n_trials=1)])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "changed during the fit" in result.output
    assert calls == ["ohlc-test"]
    assert not registry.exists()


def test_register_refuses_an_evaluate_only_subject_before_the_fit(tmp_path, monkeypatch):
    registry = tmp_path / "registry.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    calls = _stub_subject(monkeypatch, verdict=None, no_verdict=None)

    result = runner.invoke(app, [*_stub_eval(), *_register_args(registry, n_trials=1)])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "declares no verdict rule" in result.output
    assert calls == []
    assert not registry.exists()


@pytest.mark.parametrize("typed", [[], ["--verdict", "park"]], ids=["untyped", "typed-as-the-rule-gives"])
def test_register_records_the_verdict_the_subjects_rule_gives(tmp_path, monkeypatch, typed):
    registry = tmp_path / "registry.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    _stub_subject(monkeypatch, verdict=lambda metrics: "park")

    result = runner.invoke(app, [*_stub_eval(), *typed, *_register_args(registry, n_trials=1)])

    assert result.exit_code == 0, result.output
    assert json.loads(registry.read_text())["verdict"] == "park"


def test_a_typed_verdict_the_rule_does_not_give_is_refused(tmp_path, monkeypatch):
    registry = tmp_path / "registry.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    _stub_subject(monkeypatch, verdict=lambda metrics: "park")

    result = runner.invoke(app, [*_stub_eval(), "--verdict", "adopt", *_register_args(registry, n_trials=1)])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "--verdict adopt" in result.output and "park" in result.output
    assert not registry.exists()


def test_a_verdict_outside_adopt_reject_and_park_is_refused_before_the_fit(tmp_path, monkeypatch):
    registry = tmp_path / "registry.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    calls = _stub_subject(monkeypatch)

    result = runner.invoke(app, [*_stub_eval(), "--verdict", "adpot", *_register_args(registry, n_trials=1)])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "--verdict adpot" in result.output
    assert calls == []
    assert not registry.exists()


def test_a_rule_that_stops_keeps_the_run_as_a_reading_and_spends_no_trial(tmp_path, monkeypatch):
    registry, ledger = tmp_path / "registry.jsonl", tmp_path / "ledger.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    _stub_subject(monkeypatch, verdict=lambda metrics: None, no_verdict="the stub's own stop")

    result = runner.invoke(app, [*_stub_eval(), *_register_args(registry, n_trials=1, ledger=ledger)])

    assert result.exit_code == 0, result.output
    assert "no verdict — the stub's own stop: recorded reading 1; no trial spent" in result.output
    (reading,) = _kept(ledger)
    assert (reading["reading_id"], reading["outcome"], reading["metrics"]) == (1, "the stub's own stop", {"sharpe": 1.0})
    assert not registry.exists()


def test_a_typed_verdict_on_a_run_the_rule_stops_on_is_refused_and_nothing_kept(tmp_path, monkeypatch):
    registry, ledger = tmp_path / "registry.jsonl", tmp_path / "ledger.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    _stub_subject(monkeypatch, verdict=lambda metrics: None, no_verdict="the stub's own stop")

    result = runner.invoke(app, [*_stub_eval(), "--verdict", "reject", *_register_args(registry, n_trials=1, ledger=ledger)])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "--verdict reject" in result.output and "no verdict" in result.output
    assert not ledger.exists()
    assert not registry.exists()


def test_a_clean_run_is_admitted_and_logged_begin_and_end(tmp_path, monkeypatch, _attempts_log):
    registry = tmp_path / "registry.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    _stub_subject(monkeypatch)
    monkeypatch.chdir(tmp_path)

    result = runner.invoke(app, [*_stub_eval(), *_register_args(Path("registry.jsonl"), n_trials=1)])

    assert result.exit_code == 0, result.output
    record = json.loads(registry.read_text())
    log = attempts.AttemptLog(_attempts_log)
    begin, end = log.lines[1:]
    assert record["schema_version"] == 6
    assert record["attempt"] == {"log": log.log_id, "id": 1, "begin": begin["line_hash"], "absorbs": [], "counted": []}
    assert (begin["kind"], begin["attempt"], end["kind"], end["attempt"]) == ("begin", 1, "end", 1)
    assert begin["registry"] == str(registry.resolve())
    assert (begin["invocation"], begin["spec_hash"], begin["family"]) == (record["invocation"], record["spec_hash"], "STUB")
    assert (end["verdict"], end["stop"], end["failed"]) == ("adopt", None, None)
    assert end["metrics_hash"] == compute_hash(record["metrics"])


@pytest.mark.parametrize(
    ("returned", "raised", "failed"),
    [
        pytest.param(None, subjects.SubjectError, "SubjectError: the stub's window is too short", id="the-build-raises"),
        pytest.param(None, ValidationError, "ValidationError: the stub's window is too short", id="a-compute-error"),
        pytest.param(
            {"sharpe": 1.0, "extra": 2.0},
            subjects.SubjectError,
            "SubjectError: stub's build returned keys other than the ones it declares",
            id="the-keys-differ",
        ),
        pytest.param(
            {"sharpe": None},
            subjects.SubjectError,
            "RegistryError: metrics.sharpe: unsupported metric leaf type NoneType",
            id="a-leaf-the-registry-refuses",
        ),
    ],
)
def test_a_failed_build_ends_its_attempt_with_its_class_and_message(tmp_path, monkeypatch, _attempts_log, returned, raised, failed):
    registry = tmp_path / "registry.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    _raising_stub(monkeypatch, returned, raised)

    result = runner.invoke(app, [*_stub_eval(), *_register_args(registry, n_trials=1)])

    assert result.exit_code == 1 and not registry.exists() and '"metrics"' not in result.output, result.output
    end = _log_lines(_attempts_log)[-1]
    assert end["kind"] == "end" and end["failed"].startswith(failed)
    assert (end["verdict"], end["stop"], end["metrics"], end["metrics_hash"]) == (None, None, None, None)


def test_a_stop_ends_its_attempt_with_the_stop_and_its_reading_carries_it(tmp_path, monkeypatch, _attempts_log):
    registry, ledger = tmp_path / "registry.jsonl", tmp_path / "ledger.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    _stub_subject(monkeypatch, verdict=lambda metrics: None)

    result = runner.invoke(app, [*_stub_eval(), *_register_args(registry, n_trials=1, ledger=ledger)])

    assert result.exit_code == 0, result.output
    log = attempts.AttemptLog(_attempts_log)
    (reading,) = _kept(ledger)
    assert (reading["schema_version"], reading["attempt"]) == (
        2,
        {"log": log.log_id, "id": 1, "begin": log.lines[1]["line_hash"], "absorbs": []},
    )
    assert (log.lines[-1]["stop"], log.lines[-1]["verdict"]) == ("the stub's stop", None)


def test_a_ruleless_reading_writes_no_line_and_carries_no_attempt(tmp_path, monkeypatch, _attempts_log):
    ledger = tmp_path / "ledger.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path))
    _stub_subject(monkeypatch, verdict=None, no_verdict=None)

    result = runner.invoke(app, [*_stub_eval(), *_reading_args(ledger)])

    assert result.exit_code == 0, result.output
    assert _kept(ledger)[0]["attempt"] is None and len(_log_lines(_attempts_log)) == 1


def test_a_begin_the_log_refuses_ends_the_run_before_the_build(tmp_path, monkeypatch):
    registry = tmp_path / "registry.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    calls = _stub_subject(monkeypatch)

    def refuse(self, admit, **fields):
        raise OSError("No space left on device")

    monkeypatch.setattr(attempts.AttemptLog, "begin", refuse)

    result = runner.invoke(app, [*_stub_eval(), *_register_args(registry, n_trials=1)])

    assert result.exit_code == 1 and "refused the run's first line: No space left on device; nothing ran" in result.output
    assert calls == [] and not registry.exists()


def test_an_end_the_log_refuses_withholds_the_numbers(tmp_path, monkeypatch):
    registry = tmp_path / "registry.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    _stub_subject(monkeypatch, metrics={"sharpe": 1.2345})

    def refuse(self, attempt, **outcome):
        raise OSError("No space left on device")

    monkeypatch.setattr(attempts.AttemptLog, "end", refuse)

    result = runner.invoke(app, [*_stub_eval(), *_register_args(registry, n_trials=1)])

    assert result.exit_code == 1
    assert (
        "refused the run's last line: No space left on device; the numbers are withheld and the attempt stays open: run again "
        "with the same arguments, which absorbs it"
    ) in result.output
    assert "1.2345" not in result.output and not registry.exists()


_STUB_SPEC_SHA256 = hashlib.sha256((_REPO / _STUB_SPEC).read_bytes()).hexdigest()


@pytest.mark.parametrize("typed", [[], ["--spec-hash", _STUB_SPEC_SHA256]], ids=["untyped", "typed-as-computed"])
def test_register_records_the_sha256_of_the_subjects_spec_and_its_declared_seeds(tmp_path, monkeypatch, typed):
    registry = tmp_path / "registry.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    _stub_subject(monkeypatch, seeds=(11, 5))

    result = runner.invoke(app, [*_stub_eval(), *typed, *_register_args(registry, n_trials=1)])

    assert result.exit_code == 0, result.output
    record = json.loads(registry.read_text())
    assert record["spec_hash"] == _STUB_SPEC_SHA256
    assert record["seeds"] == [11, 5]


def test_a_typed_spec_hash_other_than_the_specs_is_refused_before_the_fit(tmp_path, monkeypatch):
    registry = tmp_path / "registry.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    calls = _stub_subject(monkeypatch)

    result = runner.invoke(app, [*_stub_eval(), "--spec-hash", "0" * 64, *_register_args(registry, n_trials=1)])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert _STUB_SPEC in result.output
    assert calls == []
    assert not registry.exists()


def test_seed_is_no_option(tmp_path, monkeypatch):
    _anchor(monkeypatch, _stub_dataset(tmp_path))
    calls = _stub_subject(monkeypatch)

    result = runner.invoke(app, [*_stub_eval(), "--seed", "1"])

    assert result.exit_code == 2
    # Rendered in colour, as on CI, Typer styles each hyphen of an option apart.
    assert "--seed" in re.sub(r"\x1b\[[0-9;]*m", "", result.output)
    assert calls == []


@pytest.mark.parametrize(
    ("returned", "declared"),
    [
        pytest.param({"sharpe": 1.0, "sortino": 2.0}, {"sharpe"}, id="one-key-more"),
        pytest.param({"sharpe": 1.0}, {"sharpe", "sortino"}, id="one-key-fewer"),
    ],
)
def test_register_refuses_a_build_whose_keys_are_not_the_declared_ones(tmp_path, monkeypatch, returned, declared):
    registry = tmp_path / "registry.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    calls = _stub_subject(monkeypatch, metrics=returned, metric_keys=frozenset(declared))

    result = runner.invoke(app, [*_stub_eval(), *_register_args(registry, n_trials=1)])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "sortino" in result.output
    assert calls == ["ohlc-test"]
    assert not registry.exists()


def _committed_copy(tmp_path: Path) -> Path:
    """The committed registry: the legacy ids the cases name are records there with no invocation."""
    registry = tmp_path / "registry.jsonl"
    shutil.copyfile(_COMMITTED_REGISTRY, registry)
    return registry


def test_a_subject_with_an_incumbent_is_refused_without_a_comparator_trial(tmp_path, monkeypatch):
    registry = _committed_copy(tmp_path)
    before = registry.read_bytes()
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    calls = _stub_subject(monkeypatch, incumbent="record44-crossfreq")

    result = runner.invoke(app, [*_stub_eval(), *_register_args(registry, n_trials=1)])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "pass --comparator-trial" in result.output
    assert calls == []
    assert registry.read_bytes() == before


def test_a_subject_without_an_incumbent_is_refused_a_comparator_trial(tmp_path, monkeypatch):
    registry = _committed_copy(tmp_path)
    before = registry.read_bytes()
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)

    result = runner.invoke(
        app,
        ["research", "eval", "--subject", "b2-funding-derisk", "--dataset", "ohlc-test", "--comparator-trial", "44"]
        + _register_args(registry, n_trials=1),
    )

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "declares no incumbent" in result.output
    assert registry.read_bytes() == before


def test_a_run_refused_for_an_unclean_tree_leaves_a_torn_registry_tail_unhealed(tmp_path, monkeypatch):
    registry = _committed_copy(tmp_path)
    with open(registry, "ab") as torn:
        torn.write(b'{"trial_id": 48, "fami')
    before = registry.read_bytes()
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    calls = _stub_subject(monkeypatch, incumbent="record44-crossfreq")
    monkeypatch.setattr(research_command, "_tree_state", lambda root: (_CLEAN_HEAD, "?? scratch.py\n"))

    result = runner.invoke(app, [*_stub_eval(), "--comparator-trial", "44", *_register_args(registry, n_trials=1)])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "scratch.py" in result.output
    assert registry.read_bytes() == before
    assert calls == []


def test_a_legacy_record_the_incumbent_reproduces_is_recorded_as_the_comparator(tmp_path, monkeypatch):
    registry = _committed_copy(tmp_path)
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    _stub_subject(monkeypatch, incumbent="record44-crossfreq")

    result = runner.invoke(app, [*_stub_eval(), "--comparator-trial", "44", *_register_args(registry, n_trials=1)])

    assert result.exit_code == 0, result.output
    assert json.loads(registry.read_text().splitlines()[-1])["invocation"]["comparator_trial"] == 44


@pytest.mark.parametrize("n", [33, 43], ids=["another-subjects-legacy-record", "a-legacy-record-no-subject-reproduces"])
def test_a_legacy_record_the_incumbent_does_not_reproduce_is_refused_as_the_comparator(tmp_path, monkeypatch, n):
    registry = _committed_copy(tmp_path)
    before = registry.read_bytes()
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    calls = _stub_subject(monkeypatch, incumbent="record44-crossfreq")

    result = runner.invoke(app, [*_stub_eval(), "--comparator-trial", str(n), *_register_args(registry, n_trials=1)])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert f"--comparator-trial {n}" in result.output
    assert calls == []
    assert registry.read_bytes() == before


@pytest.mark.parametrize(
    ("incumbent", "recorded"),
    [pytest.param("stub", True, id="the-incumbents-trial"), pytest.param("record44-crossfreq", False, id="another-subjects-trial")],
)
def test_a_registered_trial_is_the_comparator_only_of_a_subject_naming_its_subject(tmp_path, monkeypatch, incumbent, recorded):
    registry = _committed_copy(tmp_path)
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    _stub_subject(monkeypatch)
    assert runner.invoke(app, [*_stub_eval(), *_register_args(registry, n_trials=1)]).exit_code == 0
    trial = json.loads(registry.read_text().splitlines()[-1])
    assert trial["schema_version"] == 6 and trial["invocation"]["subject"] == "stub"
    before = registry.read_text().splitlines()
    _stub_subject(monkeypatch, "follower", incumbent=incumbent, n_trials=2)

    result = runner.invoke(
        app, [*_stub_eval("follower"), "--comparator-trial", str(trial["trial_id"]), *_register_args(registry, n_trials=2)]
    )

    after = registry.read_text().splitlines()
    if recorded:
        assert result.exit_code == 0, result.output
        assert after[: len(before)] == before and len(after) == len(before) + 1
        assert json.loads(after[-1])["invocation"]["comparator_trial"] == trial["trial_id"]
    else:
        assert result.exit_code == 1
        assert isinstance(result.exception, SystemExit)
        assert after == before


def test_a_reading_of_a_ruleless_subject_is_kept_in_the_ledger_with_no_outcome(tmp_path, monkeypatch):
    registry, ledger = tmp_path / "registry.jsonl", tmp_path / "ledger.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    _stub_subject(monkeypatch, verdict=None, no_verdict=None)

    result = runner.invoke(app, [*_stub_eval(), *_reading_args(ledger)])

    assert result.exit_code == 0, result.output
    assert "recorded reading 1" in result.output
    (reading,) = _kept(ledger)
    assert (reading["reading_id"], reading["iteration"], reading["outcome"]) == (1, "iter-001", None)
    assert reading["metrics"] == {"sharpe": 1.0}
    assert not registry.exists()


def test_a_reading_records_the_sha256_of_the_subjects_spec_and_the_invocation_that_produced_it(tmp_path, monkeypatch):
    ledger = tmp_path / "ledger.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path))
    _stub_subject(monkeypatch, verdict=None, no_verdict=None)

    result = runner.invoke(app, [*_stub_eval(), *_reading_args(ledger)])

    assert result.exit_code == 0, result.output
    (reading,) = _kept(ledger)
    assert reading["spec_hash"] == _STUB_SPEC_SHA256
    assert reading["invocation"] == {
        "subject": "stub",
        "dataset": "ohlc-test",
        "window": None,
        "as_of": None,
        "accept_holes": False,
        "comparator_trial": None,
        "commit": _CLEAN_HEAD,
    }
    assert reading["dataset_hash"] == compute_hash(reading["datasets"])


def test_a_reading_of_a_subject_with_a_rule_is_refused_before_the_fit(tmp_path, monkeypatch):
    ledger = tmp_path / "ledger.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path))
    calls = _stub_subject(monkeypatch)

    result = runner.invoke(app, [*_stub_eval(), *_reading_args(ledger)])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "declares a verdict rule" in result.output
    assert calls == []
    assert not ledger.exists()


def test_a_reading_beside_register_is_refused_before_the_fit(tmp_path, monkeypatch):
    registry, ledger = tmp_path / "registry.jsonl", tmp_path / "ledger.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    calls = _stub_subject(monkeypatch)

    result = runner.invoke(app, [*_stub_eval(), *_reading_args(ledger), *_register_args(registry, n_trials=1)])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "--register and --reading" in result.output
    assert calls == []
    assert not ledger.exists() and not registry.exists()


def test_a_reading_refuses_a_typed_verdict_before_the_fit(tmp_path, monkeypatch):
    ledger = tmp_path / "ledger.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path))
    calls = _stub_subject(monkeypatch, verdict=None, no_verdict=None)

    result = runner.invoke(app, [*_stub_eval(), "--verdict", "adopt", *_reading_args(ledger)])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "--verdict" in result.output
    assert calls == []
    assert not ledger.exists()


_RECORDING_PATHS = [
    pytest.param("reading", "--ledger", {"verdict": None, "no_verdict": None}, id="a-reading-runs-ledger"),
    pytest.param("register", "--ledger", {"verdict": lambda metrics: None}, id="a-stopping-register-runs-ledger"),
    pytest.param("reading", "--registry", {"verdict": None, "no_verdict": None}, id="a-reading-runs-registry"),
    pytest.param("register", "--registry", {}, id="a-register-runs-registry"),
]


@pytest.mark.parametrize(("flags", "flag", "declared"), _RECORDING_PATHS)
def test_a_ledger_or_registry_in_a_missing_directory_is_refused_before_the_fit_naming_it(
    tmp_path, monkeypatch, flags, flag, declared
):
    nodir = tmp_path / "nodir"
    registry = nodir / "r.jsonl" if flag == "--registry" else tmp_path / "registry.jsonl"
    ledger = nodir / "l.jsonl" if flag == "--ledger" else tmp_path / "ledger.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    calls = _stub_subject(monkeypatch, **declared)
    if flags == "register":
        args = _register_args(registry, n_trials=1, ledger=ledger)
    else:
        args = [*_reading_args(ledger), "--registry", str(registry)]

    result = runner.invoke(app, [*_stub_eval(), *args])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert f"{flag} {nodir}" in result.output
    assert calls == []
    assert not nodir.exists() and not registry.exists() and not ledger.exists()


@pytest.mark.parametrize(("flags", "flag", "declared"), _RECORDING_PATHS)
def test_a_ledger_or_registry_that_is_a_directory_is_refused_before_the_fit_naming_it(tmp_path, monkeypatch, flags, flag, declared):
    adir = tmp_path / "adir"
    adir.mkdir()
    registry = adir if flag == "--registry" else tmp_path / "registry.jsonl"
    ledger = adir if flag == "--ledger" else tmp_path / "ledger.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    calls = _stub_subject(monkeypatch, **declared)
    if flags == "register":
        args = _register_args(registry, n_trials=1, ledger=ledger)
    else:
        args = [*_reading_args(ledger), "--registry", str(registry)]

    result = runner.invoke(app, [*_stub_eval(), *args])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert f"{flag} {adir} is a directory" in result.output
    assert calls == []
    assert list(adir.iterdir()) == [] and not (tmp_path / "registry.jsonl").exists() and not (tmp_path / "ledger.jsonl").exists()


def test_a_reading_refuses_a_typed_spec_hash_other_than_the_specs_before_the_fit(tmp_path, monkeypatch):
    ledger = tmp_path / "ledger.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path))
    calls = _stub_subject(monkeypatch, verdict=None, no_verdict=None)

    result = runner.invoke(app, [*_stub_eval(), "--spec-hash", "0" * 64, *_reading_args(ledger)])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert _STUB_SPEC in result.output
    assert calls == []
    assert not ledger.exists()


def test_a_reading_from_an_unclean_tree_is_refused_before_the_fit_listing_the_paths(tmp_path, monkeypatch):
    ledger = tmp_path / "ledger.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path))
    calls = _stub_subject(monkeypatch, verdict=None, no_verdict=None)
    monkeypatch.setattr(research_command, "_tree_state", lambda root: (_CLEAN_HEAD, " M cli/research/subjects.py\n"))

    result = runner.invoke(app, [*_stub_eval(), *_reading_args(ledger)])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "cli/research/subjects.py" in result.output
    assert calls == []
    assert not ledger.exists()


def test_a_reading_whose_head_moves_during_the_fit_is_refused_and_nothing_kept(tmp_path, monkeypatch):
    ledger = tmp_path / "ledger.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path))
    calls = _stub_subject(monkeypatch, verdict=None, no_verdict=None)
    states = iter([(_CLEAN_HEAD, ""), ("b" * 40, "")])
    monkeypatch.setattr(research_command, "_tree_state", lambda root: next(states))

    result = runner.invoke(app, [*_stub_eval(), *_reading_args(ledger)])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "changed during the fit" in result.output
    assert calls == ["ohlc-test"]
    assert not ledger.exists()


@pytest.mark.parametrize(
    ("returned", "declared"),
    [
        pytest.param({"sharpe": 1.0, "sortino": 2.0}, {"sharpe"}, id="one-key-more"),
        pytest.param({"sharpe": 1.0}, {"sharpe", "sortino"}, id="one-key-fewer"),
    ],
)
def test_a_reading_refuses_a_build_whose_keys_are_not_the_declared_ones(tmp_path, monkeypatch, returned, declared):
    ledger = tmp_path / "ledger.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path))
    calls = _stub_subject(monkeypatch, metrics=returned, metric_keys=frozenset(declared), verdict=None, no_verdict=None)

    result = runner.invoke(app, [*_stub_eval(), *_reading_args(ledger)])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "sortino" in result.output
    assert calls == ["ohlc-test"]
    assert not ledger.exists()


@pytest.mark.parametrize(
    ("declared", "flags", "kind"),
    [
        pytest.param({}, "register", "trial", id="a-trial"),
        pytest.param({"verdict": None, "no_verdict": None}, "reading", "reading", id="a-reading"),
        pytest.param({"verdict": lambda metrics: None}, "register", "reading", id="a-stops-reading"),
    ],
)
def test_every_append_prints_the_replay_case_of_its_line(tmp_path, monkeypatch, declared, flags, kind):
    registry, ledger = _committed_copy(tmp_path), tmp_path / "ledger.jsonl"
    _anchor(monkeypatch, _stub_dataset(tmp_path), registry)
    _stub_subject(monkeypatch, **declared)
    args = _register_args(registry, n_trials=1, ledger=ledger) if flags == "register" else _reading_args(ledger)

    result = runner.invoke(app, [*_stub_eval(), *args])

    assert result.exit_code == 0, result.output
    entries = live_entries(registry, ledger)
    if kind == "trial":
        appended = max(_trials(registry))
        (label,) = [label for label, k, entry in entries if k == "trial" and entry["trial_id"] == appended]
    else:
        (label,) = [label for label, k, _ in entries if k == "reading"]
        assert label == "reading-1"
    assert f"uv run pytest tests/test_registry_replay.py -k '[{label}]'" in result.output
    assert "data/ohlc-full" in result.output


def test_a_dataset_missing_required_series_is_refused_naming_every_missing_file(tmp_path, monkeypatch):
    """Plurality is the point: naming one file is indistinguishable from the first read's own
    FileNotFoundError — the sweep must run before any read and report the whole shortfall."""
    root = _daily_dataset(tmp_path, n=20)  # daily only: every 4h series is absent
    _anchor(monkeypatch, root)

    result = runner.invoke(app, ["research", "eval", "--subject", "record44-crossfreq", "--dataset", "ohlc-test"])

    assert result.exit_code != 0
    named = [a for a in CrossfreqSystemConfig().assets if f"{a}/EUR/240.parquet" in result.output]
    assert len(named) >= 2, result.output


def test_an_unknown_subject_is_refused_listing_the_known_ones(tmp_path, monkeypatch):
    _anchor(monkeypatch, _stub_dataset(tmp_path))

    result = runner.invoke(app, ["research", "eval", "--subject", "nope", "--dataset", "ohlc-test"])

    assert result.exit_code != 0
    assert "record44-crossfreq" in result.output
    assert "record33-combined" in result.output


def test_required_relpaths_is_the_cross_product_of_assets_and_intervals():
    subject = subjects.SUBJECTS["record44-crossfreq"]
    relpaths = subjects.required_relpaths(subject)
    assert len(relpaths) == len(subject.assets) * len(subject.intervals)
    assert "BTC/EUR/240.parquet" in relpaths and "BTC/EUR/1440.parquet" in relpaths


_BASE_LINE = "index/2026/09/30.json"


def _rolling_subject(monkeypatch, **declared) -> list:
    """A subject over the ten assets reading 1440 as the production builds do, returning fixed metrics so no fit's minimum
    history applies to a four-day chain; the list it returns gains each build's `as_of`."""
    calls = []

    def build(reader, dataset, window, as_of=None, accept_holes=False):
        calls.append(as_of)
        subject_core._capturing_union(reader, dataset, 1440, window, as_of, accept_holes)
        return {"sharpe": 1.0}

    assets = CrossfreqSystemConfig().assets
    subject = subjects.Subject("rolling-stub", (1440,), assets, build, **(_STUB_DECLARED | declared))
    monkeypatch.setitem(subjects.SUBJECTS, "rolling-stub", subject)
    return calls


def _rolling_eval(*args: str) -> list[str]:
    return ["research", "eval", "--subject", "rolling-stub", "--dataset", "ohlc-rolling", *args]


def test_eval_on_a_chained_set_requires_as_of(tmp_path, monkeypatch):
    _anchor(monkeypatch, _rolling_set(tmp_path))
    calls = _rolling_subject(monkeypatch, verdict=None, no_verdict=None)

    result = runner.invoke(app, _rolling_eval())

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "--as-of" in result.output
    assert calls == []


@pytest.mark.parametrize("flags", [["--as-of", "2026-10-03"], ["--accept-holes"]], ids=["as-of", "accept-holes"])
def test_eval_on_an_unchained_set_refuses_as_of(tmp_path, monkeypatch, flags):
    _anchor(monkeypatch, _stub_dataset(tmp_path))
    _stub_subject(monkeypatch, verdict=None, no_verdict=None)

    result = runner.invoke(app, ["research", "eval", "--subject", "stub", "--dataset", "ohlc-test", *flags])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert flags[0] in result.output


def test_eval_on_the_rolling_set_records_the_as_of_line(tmp_path, monkeypatch):
    root = _rolling_set(tmp_path)
    registry = tmp_path / "registry.jsonl"
    _anchor(monkeypatch, root, registry)
    _rolling_subject(monkeypatch)
    line = "index/2026/10/02.json"
    digest = hashlib.sha256((root / "ohlc-rolling" / line).read_bytes()).hexdigest()

    result = runner.invoke(app, _rolling_eval("--as-of", "2026-10-02", *_register_args(registry, n_trials=1)))

    assert result.exit_code == 0, result.output
    printed = result.output.splitlines()
    assert printed[printed.index("window: full history") + 1] == "as of: 2026-10-02"
    record = json.loads(registry.read_text())
    assert record["datasets"] == {
        "ohlc-rolling": {
            "files": {line: digest},
            "rows": 30,
            "span": ["2026-09-30 00:00:00+00:00", "2026-10-02 00:00:00+00:00"],
        }
    }
    assert record["dataset_hash"] == compute_hash(record["datasets"])
    report, _ = json.JSONDecoder().raw_decode(result.output, result.output.index("{"))
    assert report["vouched"] == {"ohlc-rolling": f"chained (as of 2026-10-02, line {digest[:12]})"}
    assert "inert" not in result.output


def test_a_register_run_records_the_invocation_that_produced_it(tmp_path, monkeypatch):
    root = _rolling_set(tmp_path)
    registry = tmp_path / "registry.jsonl"
    _anchor(monkeypatch, root, registry)
    _rolling_subject(monkeypatch)
    window = ["2026-10-01 00:00:00+00:00", "2026-10-02 00:00:00+00:00"]

    result = runner.invoke(
        app, _rolling_eval("--as-of", "2026-10-03", "--accept-holes", "--window", *window, *_register_args(registry, n_trials=1))
    )

    assert result.exit_code == 0, result.output
    record = json.loads(registry.read_text())
    assert record["schema_version"] == 6
    assert record["invocation"] == {
        "subject": "rolling-stub",
        "dataset": "ohlc-rolling",
        "window": window,
        "as_of": "2026-10-03",
        "accept_holes": True,
        "comparator_trial": None,
        "commit": _CLEAN_HEAD,
    }


def test_eval_refuses_a_hole_and_reads_across_it_with_accept_holes(tmp_path, monkeypatch):
    _anchor(monkeypatch, _rolling_set(tmp_path, holes={date(2026, 10, 2): {"BTC/EUR", "SOL/EUR"}}))
    _rolling_subject(monkeypatch, verdict=None, no_verdict=None)

    refused = runner.invoke(app, _rolling_eval("--as-of", "2026-10-03"))

    assert refused.exit_code == 1
    assert isinstance(refused.exception, SystemExit)
    assert f"BTC/EUR has a hole on 2026-10-02 ({HOLE}) inside the window read (--accept-holes leaves the day out)" in refused.output

    accepted = runner.invoke(app, _rolling_eval("--as-of", "2026-10-03", "--accept-holes"))

    assert accepted.exit_code == 0, accepted.output
    holes = [text for text in accepted.output.splitlines() if text.startswith("hole: ")]
    assert holes == ["hole: BTC/EUR 2026-10-02", "hole: SOL/EUR 2026-10-02"]
    assert _block_and_metrics(accepted.output)["datasets"]["ohlc-rolling"]["rows"] == 38


def test_a_chained_set_missing_a_required_pair_is_refused_naming_it(tmp_path, monkeypatch):
    held = tuple(pair for pair in _EUR_PAIRS if pair not in ("AVAX/EUR", "XRP/EUR"))
    _anchor(monkeypatch, _rolling_set(tmp_path, pairs=held))
    calls = _rolling_subject(monkeypatch, verdict=None, no_verdict=None)

    result = runner.invoke(app, _rolling_eval("--as-of", "2026-10-03"))

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "AVAX/EUR" in result.output and "XRP/EUR" in result.output
    assert [pair for pair in held if pair in result.output] == []
    assert calls == []


def test_eval_refuses_a_chained_set_whose_base_line_cannot_be_read(tmp_path, monkeypatch):
    root = _rolling_set(tmp_path)
    (root / "ohlc-rolling" / _BASE_LINE).write_bytes(b"{}")
    _anchor(monkeypatch, root)
    _rolling_subject(monkeypatch, verdict=None, no_verdict=None)

    result = runner.invoke(app, _rolling_eval("--as-of", "2026-10-03"))

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert _BASE_LINE in result.output


@pytest.mark.skipif(os.geteuid() == 0, reason="root bypasses directory permissions")
def test_eval_refuses_a_rolling_index_it_cannot_list_in_one_line(tmp_path, monkeypatch):
    root = _rolling_set(tmp_path)
    month = root / "ohlc-rolling" / "index/2026/10"
    _anchor(monkeypatch, root)
    calls = _rolling_subject(monkeypatch, verdict=None, no_verdict=None)
    os.chmod(month, 0o000)
    try:
        result = runner.invoke(app, _rolling_eval("--as-of", "2026-10-03"))
    finally:
        os.chmod(month, 0o755)

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert f"dataset 'ohlc-rolling': [Errno 13] Permission denied: '{month}'" in result.output
    assert calls == []


def test_eval_on_an_absent_dataset_names_it_and_the_fetch(tmp_path, monkeypatch):
    root = tmp_path / "data"
    root.mkdir()
    _anchor(monkeypatch, root)
    calls = _rolling_subject(monkeypatch, verdict=None, no_verdict=None)

    result = runner.invoke(app, _rolling_eval("--as-of", "2026-10-03"))

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert f"dataset 'ohlc-rolling' is absent: no directory {root / 'ohlc-rolling'}; zcrypto data fetch" in result.output
    assert "frozen" not in result.output
    assert calls == []


_TORN = b'{"seq": 2, "kind": "beg'


def _refused_run(mode: str, tmp_path: Path, log: Path) -> tuple[dict, list[str], tuple[Path, ...]]:
    """What the stub declares and the flags of a run in `mode`, over a registry, a ledger and the log that each end in a
    torn line, which the first read of any of them truncates."""
    registry, ledger = tmp_path / "registry.jsonl", tmp_path / "ledger.jsonl"
    if mode == "comparator":
        _committed_copy(tmp_path)
    kept = (registry, ledger, log)
    for path in kept:
        with open(path, "ab") as tail:
            tail.write(_TORN)
    ruleless = {"verdict": None, "no_verdict": None}
    registering = _register_args(registry, n_trials=1, ledger=ledger)
    declared, flags = {
        "plain": (ruleless, []),
        "reading": (ruleless, _reading_args(ledger)),
        "register": ({}, registering),
        "comparator": ({"incumbent": "record44-crossfreq"}, [*registering, "--comparator-trial", "44"]),
    }[mode]
    return declared, flags, kept


_SPELLINGS = [
    ("trailing-slash", "ohlc-test/", "ohlc-test"),
    ("dot-slash", "./ohlc-test", "ohlc-test"),
    ("dot-dot-segment", "ohlc-test/../ohlc-test", "ohlc-test"),
    ("absolute", "{root}/ohlc-test", "ohlc-test"),
    ("backslash", "data\\ohlc-test", "ohlc-test"),
    ("dot-dot", "..", None),
    ("dot", ".", None),
    ("empty", "", None),
]


@pytest.mark.parametrize(
    ("spelling", "last", "mode"),
    [
        *(
            pytest.param(spelling, last, mode, id=f"{row}-{mode}")
            for row, spelling, last in _SPELLINGS
            for mode in ("register", "plain")
        ),
        pytest.param("ohlc-test/../ohlc-test", "ohlc-test", "comparator", id="dot-dot-segment-comparator"),
        pytest.param("./ohlc-test", "ohlc-test", "reading", id="dot-slash-reading"),
    ],
)
def test_a_dataset_named_by_a_paths_spelling_is_refused_before_any_read(tmp_path, monkeypatch, _attempts_log, spelling, last, mode):
    root = _stub_dataset(tmp_path)
    declared, flags, kept = _refused_run(mode, tmp_path, _attempts_log)
    before = [path.read_bytes() for path in kept]
    _anchor(monkeypatch, root, kept[0])
    calls = _stub_subject(monkeypatch, **declared)
    dataset = spelling.format(root=root)

    result = runner.invoke(app, ["research", "eval", "--subject", "stub", "--dataset", dataset, *flags])

    assert result.exit_code == 1, result.output
    assert isinstance(result.exception, SystemExit)
    hint = last or "the directory's name alone"
    refusal = f"--dataset {dataset!r} is not the bare name of a dataset's directory under the data root: pass {hint}\n"
    assert refusal in result.output
    assert calls == []
    assert [path.read_bytes() for path in kept] == before


_NO_DAY = "is not a YYYY-MM-DD day: pass it as in 2026-10-03"
_UNSTORABLE = [
    ("as-of-short-day", True, ["--as-of", "2026-10-2"], f"--as-of '2026-10-2' {_NO_DAY}"),
    ("as-of-short-month", True, ["--as-of", "2026-1-02"], f"--as-of '2026-1-02' {_NO_DAY}"),
    ("as-of-long-day", True, ["--as-of", "2026-10-021"], f"--as-of '2026-10-021' {_NO_DAY}"),
    ("as-of-empty", True, ["--as-of", ""], f"--as-of '' {_NO_DAY}"),
    ("iteration-empty", False, ["--iteration", ""], "--iteration '' is empty: pass the iteration's label"),
    ("variant-empty", False, ["--variant", ""], "--variant '' is empty: pass the variant's label, or drop --variant"),
]


@pytest.mark.parametrize(
    ("rolling", "typed", "refusal", "mode"),
    [
        *(pytest.param(*row, mode, id=f"{name}-{mode}") for name, *row in _UNSTORABLE for mode in ("register", "plain")),
        pytest.param(*_UNSTORABLE[0][1:], "comparator", id="as-of-short-day-comparator"),
        pytest.param(*_UNSTORABLE[0][1:], "reading", id="as-of-short-day-reading"),
    ],
)
def test_an_argument_the_store_refuses_is_refused_before_any_read(
    tmp_path, monkeypatch, _attempts_log, rolling, typed, refusal, mode
):
    root = _rolling_set(tmp_path) if rolling else _stub_dataset(tmp_path)
    declared, flags, kept = _refused_run(mode, tmp_path, _attempts_log)
    before = [path.read_bytes() for path in kept]
    _anchor(monkeypatch, root, kept[0])
    calls = _rolling_subject(monkeypatch, **declared) if rolling else _stub_subject(monkeypatch, **declared)

    result = runner.invoke(app, [*(_rolling_eval() if rolling else _stub_eval()), *flags, *typed])

    assert result.exit_code == 1, result.output
    assert isinstance(result.exception, SystemExit)
    assert f"{refusal}\n" in result.output
    assert calls == []
    assert [path.read_bytes() for path in kept] == before


def test_the_window_reaches_the_rolling_reads(tmp_path, monkeypatch):
    _anchor(monkeypatch, _rolling_set(tmp_path))
    _rolling_subject(monkeypatch, verdict=None, no_verdict=None)

    result = runner.invoke(
        app, _rolling_eval("--as-of", "2026-10-03", "--window", "2026-10-01 00:00:00+00:00", "2026-10-02 00:00:00+00:00")
    )

    assert result.exit_code == 0, result.output
    block = _block_and_metrics(result.output)["datasets"]["ohlc-rolling"]
    assert block["rows"] == 20
    assert block["span"] == ["2026-10-01 00:00:00+00:00", "2026-10-02 00:00:00+00:00"]


@pytest.mark.parametrize(
    ("spoil", "cause"),
    [
        pytest.param(lambda path: path.write_bytes(b"not a parquet file"), "File out of specification", id="not-parquet"),
        pytest.param(lambda path: pl.read_parquet(path).drop("close").write_parquet(path), "no close column", id="no-close-column"),
    ],
)
def test_a_price_file_the_union_cannot_read_is_refused_naming_it(tmp_path, monkeypatch, spoil, cause):
    root = _b2_dataset(tmp_path)
    spoil(root / "ohlc-test" / "ETH/EUR/240.parquet")
    _anchor(monkeypatch, root)

    result = runner.invoke(app, [*_b2_eval(_B2_START, _B2_WINDOW_BARS), *_as_trial("b2-funding-derisk", tmp_path)])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit), "a refusal ends in an exit, never a traceback"
    assert "ohlc-test/ETH/EUR/240.parquet" in result.output
    assert cause in result.output


@pytest.mark.parametrize("name", ["c3-asopr-reentry"])
@pytest.mark.parametrize("plain", [True, False], ids=["plain-eval", "another-count"])
def test_the_c3_reentry_trial_refuses_a_plain_eval_and_another_count_before_any_read(tmp_path, monkeypatch, name, plain):
    _anchor(monkeypatch, tmp_path / "no-data", tmp_path / "registry.jsonl")
    flags = [] if plain else ["--register", "--iteration", "iter-210", "--family", "C3", "--n-trials", "2"]
    refused = (
        f"{name} declares a verdict rule, so every run of it is a trial: run it with --register"
        if plain
        else f"--n-trials 2 is not 1, the count {name} declares and deflates at: pass --n-trials 1"
    )

    result = runner.invoke(app, ["research", "eval", "--subject", name, "--dataset", "btc-onchain-test", *flags])

    assert result.exit_code == 1 and isinstance(result.exception, SystemExit), result.output
    assert refused in result.output
