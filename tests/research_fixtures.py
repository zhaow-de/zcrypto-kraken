"""What the research command's test files share: the command's stubs -- the stub subject, its datasets and its eval and
register arguments -- the scratch repository, the rolling set and the attempts log's real functions, kept before a net
replaces them. Every file imports them from here as `tests.research_fixtures`, so each reads one module object; the
autouse nets are `tests/conftest.py`'s."""

from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

from typer.testing import CliRunner

from cli.ohlc.dataset import to_frame, write_parquet
from cli.portfolio.crossfreq_system import CrossfreqSystemConfig
from cli.registry import attempts
from cli.research import subjects
from tests.rolling_fixtures import write_chain

runner = CliRunner()

_DAY = 86400
_EPOCH_2020 = 1577836800  # 2020-01-01T00:00:00Z
_REPO = Path(__file__).resolve().parents[1]
_CLEAN_HEAD = "a" * 40


def _rows(n: int, *, phase: float = 0.0, start: int = _EPOCH_2020, step: int = _DAY):
    """A trending, oscillating close series — non-degenerate enough that the gated, vol-targeted
    book the production builders produce has non-zero variance (Sharpe is undefined otherwise)."""
    out = []
    for i in range(n):
        close = 100.0 * (1.001**i) * (1 + 0.05 * math.sin(i / 7.0 + phase))
        out.append([start + i * step, f"{close}", f"{close * 1.01}", f"{close * 0.99}", f"{close}", f"{close}", "10", 3])
    return out


def _write_series(root: Path, dataset: str, relpath: str, n: int, *, phase: float = 0.0, step: int = _DAY) -> None:
    write_parquet(to_frame(_rows(n, phase=phase, step=step)), root / dataset / relpath)


def _stub_dataset(tmp_path: Path, dataset: str = "ohlc-test") -> Path:
    root = tmp_path / "data"
    _write_series(root, dataset, "BTC/EUR/1440.parquet", 10)
    return root


def _daily_dataset(tmp_path: Path, n: int = 600, dataset: str = "ohlc-test") -> Path:
    """One daily file per production asset — enough bars to clear the 200-bar gate warm-up."""
    root = tmp_path / "data"
    for i, asset in enumerate(CrossfreqSystemConfig().assets):
        _write_series(root, dataset, f"{asset}/EUR/1440.parquet", n, phase=i * 0.7)
    return root


_STUB_SPEC = "docs/specs/00086-verifiable-dataset-provenance-design.md"
# What a stub declares unless its case overrides a keyword: a ruled subject, so a register run reaches the append.
_STUB_DECLARED = {
    "spec": _STUB_SPEC,
    "metric_keys": frozenset({"sharpe"}),
    "verdict": lambda metrics: "adopt",
    "no_verdict": "the stub's stop",
    "family": "STUB",
    "n_trials": 1,
}


def _stub_subject(monkeypatch, name: str = "stub", *, metrics: dict | None = None, **declared) -> list:
    """A subject returning fixed metrics over whatever the reader hands it, declaring only BTC so
    `required_relpaths` demands just the one file `_stub_dataset` writes; the list it returns gains each build's dataset."""
    calls = []

    def build(reader, dataset, window, as_of=None, accept_holes=False):
        calls.append(dataset)
        reader.read_series(dataset, "BTC/EUR/1440.parquet", window=window)
        return {"sharpe": 1.0} if metrics is None else metrics

    subject = subjects.Subject(name, (1440,), ("BTC",), build, **(_STUB_DECLARED | declared))
    monkeypatch.setitem(subjects.SUBJECTS, name, subject)
    return calls


def _stub_eval(name: str = "stub") -> list[str]:
    return ["research", "eval", "--subject", name, "--dataset", "ohlc-test"]


def _anchor(monkeypatch, data_root: Path, registry: Path | None = None):
    monkeypatch.setattr("cli.research.command._DATA_ROOT", data_root)
    monkeypatch.setattr("cli.research.command._REGISTRY", registry if registry is not None else data_root / "never.jsonl")


# The real functions, kept before a fixture can replace them.
_unstubbed_landed, _unstubbed_log_path, _unstubbed_allowed = attempts.landed, attempts.log_path, attempts.allowed_log_ids


def _register_args(registry: Path, *, n_trials: int, family: str = "STUB", ledger: Path | None = None) -> list[str]:
    return [
        "--register",
        "--registry",
        str(registry),
        "--iteration",
        "iter-001",
        "--family",
        family,
        "--n-trials",
        str(n_trials),
        *([] if ledger is None else ["--ledger", str(ledger)]),
    ]


def _as_trial(name: str, tmp_path: Path) -> list[str]:
    known = subjects.SUBJECTS[name]
    if known.verdict is None:
        return []
    return [
        "--register",
        "--registry",
        str(tmp_path / "registry.jsonl"),
        "--ledger",
        str(tmp_path / "ledger.jsonl"),
        "--iteration",
        "iter-001",
        "--family",
        known.family,
        "--n-trials",
        str(known.n_trials),
    ]


def _kept(ledger: Path) -> list[dict]:
    return [json.loads(line) for line in ledger.read_text().splitlines()]


def _log_lines(path: Path) -> list[dict]:
    return list(attempts.AttemptLog(path).lines)


# Passed on every commit: CI's runner has no git identity.
_GIT_IDENTITY = ("-c", "user.name=zcrypto-test", "-c", "user.email=zcrypto-test@example.invalid", "-c", "commit.gpgsign=false")


def _git_repo(root: Path, *paths: str) -> str:
    root.mkdir(parents=True, exist_ok=True)
    tracked = paths or ("tracked.txt",)

    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout

    git("init", "-q")
    for path in tracked:
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(f"{path}\n")
    git("add", "--", *tracked)
    git(*_GIT_IDENTITY, "commit", "-q", "-m", "fixture")
    return git("rev-parse", "HEAD").strip()


def _raising_stub(monkeypatch, returned: dict | None = None, raised: type[Exception] = subjects.SubjectError) -> None:
    def build(reader, dataset, window, as_of=None, accept_holes=False):
        reader.read_series(dataset, "BTC/EUR/1440.parquet", window=window)
        if returned is None:
            raise raised("the stub's window is too short")
        return returned

    monkeypatch.setitem(subjects.SUBJECTS, "stub", subjects.Subject("stub", (1440,), ("BTC",), build, **_STUB_DECLARED))


def _block_and_metrics(output: str) -> dict:
    """The JSON report the command prints, read without the lines before or after it."""
    return json.JSONDecoder().raw_decode(output, output.index("{"))[0]


# `record33-combined`'s committed headline keys, pinned here as literals: reading them back off the
# subject under test would assert nothing about which metrics the command actually reports.
_COMBINED_METRIC_KEYS = {"ann_sharpe_noc", "per_period_sharpe", "bench_ann_sharpe", "cap_breach_bars", "n_periods"}
_CROSSFREQ_METRIC_KEYS = {
    "ann_sharpe_noc",
    "per_period_sharpe_4h",
    "ann_sharpe_ungoverned",
    "cap_breach_bars",
    "governor_engaged_bars",
    "n_periods",
}


_EUR_PAIRS = tuple(f"{a}/EUR" for a in CrossfreqSystemConfig().assets)


def _rolling_set(tmp_path: Path, *, pairs: tuple[str, ...] = _EUR_PAIRS, **chain) -> Path:
    root = tmp_path / "data"
    write_chain(root / "ohlc-rolling", pairs=pairs, **chain)
    return root
