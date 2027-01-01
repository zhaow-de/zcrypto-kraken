"""`--shard K/N`, driven by running pytest over a scratch tree that holds a copy of the conftest that ships."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

CONFTEST = Path(__file__).resolve().parent / "conftest.py"
CASES = 24


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    (tmp_path / "conftest.py").write_text(CONFTEST.read_text())
    (tmp_path / "test_scratch.py").write_text(
        f"import pytest\n\n\n@pytest.mark.parametrize('case', range({CASES}))\ndef test_one(case):\n    pass\n"
    )
    return tmp_path


def run(tree: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-v", "-p", "no:cacheprovider", "--rootdir", str(tree), *args],
        cwd=tree,
        capture_output=True,
        text=True,
    )


def passed(r: subprocess.CompletedProcess) -> list[str]:
    assert r.returncode == 0, r.stdout + r.stderr
    return sorted(word for line in r.stdout.splitlines() if "PASSED" in line for word in line.split() if "::" in word)


@pytest.mark.parametrize("workers", [(), ("-n", "2")], ids=["in-process", "xdist"])
def test_each_case_runs_in_exactly_one_of_the_shards(tree: Path, workers: tuple[str, ...]):
    shards = [passed(run(tree, "--shard", f"{k}/3", *workers)) for k in (1, 2, 3)]
    assert all(shards), shards
    assert sorted(case for shard in shards for case in shard) == sorted(
        f"test_scratch.py::test_one[{case}]" for case in range(CASES)
    )


def test_a_cases_shard_is_the_same_whatever_else_is_collected(tree: Path):
    whole = passed(run(tree, "--shard", "1/3"))
    # Each alone: a shard taken from a case's place among the collected would put every one of them first.
    alone = [f"test_scratch.py::test_one[{case}]" for case in range(6)]
    kept = [case for case in alone if run(tree, "--shard", "1/3", case).returncode == 0]
    assert kept == [case for case in alone if case in whole]
    assert 0 < len(kept) < len(alone), kept


@pytest.mark.parametrize("value", ["0/3", "4/3", "1/0", "3", "1/", "/3", "a/b", "-1/3"])
def test_a_shard_that_names_no_part_is_refused(tree: Path, value: str):
    r = run(tree, f"--shard={value}")
    assert r.returncode == 4, r.stdout + r.stderr
    assert "is not K/N with 1 <= K <= N" in r.stderr, r.stderr


def test_a_k_the_shard_empties_names_the_shard(tree: Path):
    runs = [run(tree, "-k", "test_one[0]", "--shard", f"{k}/3") for k in (1, 2, 3)]
    assert sorted(r.returncode for r in runs) == [0, 5, 5], [r.stdout + r.stderr for r in runs]
    for k, r in enumerate(runs, 1):
        assert (f"Selectors this hook reads: -k 'test_one[0]', --shard {k}/3." in r.stderr) == (r.returncode == 5), r.stderr
