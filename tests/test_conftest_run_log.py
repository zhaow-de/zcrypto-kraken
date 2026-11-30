"""`tests/conftest.py`'s run log, driven by running pytest over a scratch repository (`tree`) with the conftest that
ships copied into it, so a mutation of the file moves these cases and no run here writes the checkout's own log."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CONFTEST = ROOT / "tests" / "conftest.py"
LOG = Path(".git") / "zcrypto-pytest-runs.jsonl"
CAP = 2 * 1024 * 1024
SCRATCH = "def test_alpha():\n    assert True\n\n\ndef test_beta():\n    assert True\n"
FAILING = "def test_gamma():\n    assert False\n"
_CI = ("CI", "GITHUB_ACTIONS")
_ID = ("-c", "user.email=s@test", "-c", "user.name=s")


def _git(tree: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(tree), *args], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    root = tmp_path / "tree"
    (root / "tests").mkdir(parents=True)
    (root / ".gitignore").write_text(".tmp/\n__pycache__/\n")
    (root / "pytest.ini").write_text("[pytest]\n")
    (root / "tests" / "conftest.py").write_text(CONFTEST.read_text())
    (root / "tests" / "test_scratch.py").write_text(SCRATCH)
    _git(root, "init", "-q", "-b", "develop")
    _git(root, "add", ".")
    _git(root, *_ID, "commit", "-q", "-m", "seed")
    return root


def run(cwd: Path, *args: str, flags: tuple[str, ...] = ("-q",), **env: str) -> subprocess.CompletedProcess[str]:
    local = {k: v for k, v in os.environ.items() if k not in _CI}
    return subprocess.run(
        [sys.executable, "-m", "pytest", *flags, "-p", "no:cacheprovider", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        env={**local, **env},
    )


def entries(tree: Path) -> list[dict]:
    log = tree / LOG
    return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


def _timeless(text: str) -> str:
    return re.sub(r"\d+\.\d\ds", "<s>", text)


@pytest.mark.parametrize("flags", [("-q",), (), ("-q", "--color=yes")], ids=["quiet", "default", "colour"])
def test_a_run_logs_the_summary_it_printed_over_the_tree_it_ran_over(tree: Path, flags: tuple[str, ...]):
    r = run(tree, "tests/test_scratch.py", flags=flags)
    assert r.returncode == 0, r.stdout + r.stderr
    [entry] = entries(tree)
    assert entry["summary"] == re.sub(r"\x1b\[[0-9;]*m", "", r.stdout.splitlines()[-1]).strip("= "), r.stdout
    assert entry["tree"] == _git(tree, "rev-parse", "HEAD^{tree}") and entry["head"] == _git(tree, "rev-parse", "HEAD")
    assert (entry["dir"], entry["args"]) == (".", [*flags, "-p", "no:cacheprovider", "tests/test_scratch.py"])


def test_the_logged_tree_is_the_working_tree_untracked_files_and_all(tree: Path):
    (tree / "tests" / "test_scratch.py").write_text(SCRATCH + "\n\ndef test_delta():\n    assert True\n")
    (tree / "tests" / "test_new.py").write_text(SCRATCH)
    r = run(tree, "tests")
    assert r.returncode == 0, r.stdout + r.stderr
    [entry] = entries(tree)
    assert "5 passed" in entry["summary"], entry
    assert _git(tree, "status", "--porcelain") == "M tests/test_scratch.py\n?? tests/test_new.py", "the index moved"
    _git(tree, "add", "-A")
    assert entry["tree"] == _git(tree, "write-tree") != _git(tree, "rev-parse", "HEAD^{tree}")


def test_a_run_from_a_subdirectory_logs_that_directory(tree: Path):
    r = run(tree / "tests", "test_scratch.py")
    assert r.returncode == 0, r.stdout + r.stderr
    [entry] = entries(tree)
    assert (entry["dir"], entry["args"][-1]) == ("tests", "test_scratch.py")


def test_a_run_in_a_detached_worktree_logs_to_the_common_git_dir(tree: Path, tmp_path: Path):
    wt = tmp_path / "wt"
    _git(tree, "worktree", "add", "-q", "--detach", str(wt), "HEAD")
    r = run(wt, "tests/test_scratch.py")
    assert r.returncode == 0, r.stdout + r.stderr
    [entry] = entries(tree)
    assert entry["tree"] == _git(tree, "rev-parse", "HEAD^{tree}") and entry["dir"] == "."
    assert not (tree / ".git" / "worktrees" / "wt" / LOG.name).exists()


def test_an_xdist_run_logs_the_controller_s_summary_once(tree: Path):
    r = run(tree, "-n", "2", "tests/test_scratch.py")
    assert r.returncode == 0, r.stdout + r.stderr
    [entry] = entries(tree)
    assert entry["summary"] == r.stdout.splitlines()[-1] and entry["args"][-3:] == ["-n", "2", "tests/test_scratch.py"]


def test_a_run_under_ci_logs_nothing(tree: Path):
    for name in _CI:
        r = run(tree, "tests/test_scratch.py", **{name: "true"})
        assert r.returncode == 0 and not (tree / LOG).exists(), name + r.stdout + r.stderr
    assert run(tree, "tests/test_scratch.py").returncode == 0 and len(entries(tree)) == 1, "the run outside CI logged nothing"


def test_a_run_whose_tree_changes_while_it_runs_logs_nothing(tree: Path):
    edit = f"from pathlib import Path\n\nPath(__file__).with_name('test_scratch.py').write_text({FAILING!r})\n"
    (tree / "tests" / "test_zz_edits.py").write_text(edit)
    r = run(tree, "tests")
    assert r.returncode == 0 and "2 passed" in r.stdout, r.stdout + r.stderr
    assert entries(tree) == [], "a run whose tree changed while it ran was logged"
    assert run(tree, "tests").returncode == 1 and len(entries(tree)) == 1, "the run over a tree that held still logged nothing"


def test_a_copy_in_a_tree_that_is_no_repository_logs_nothing(tree: Path):
    plain = tree / "plain"
    (plain / "tests").mkdir(parents=True)
    (plain / "pytest.ini").write_text("[pytest]\n")
    (plain / "tests" / "conftest.py").write_text(CONFTEST.read_text())
    (plain / "tests" / "test_scratch.py").write_text(SCRATCH)
    r = run(plain, "tests/test_scratch.py")
    assert r.returncode == 0, r.stdout + r.stderr
    assert entries(tree) == [], "a run whose conftest's checkout is not the repository's top level was logged"
    assert run(tree, "tests/test_scratch.py").returncode == 0 and len(entries(tree)) == 1, "the repository's own run logged nothing"


def test_past_its_cap_the_log_keeps_its_newest_half_in_whole_lines(tree: Path):
    filler = "".join(json.dumps({"n": n, "pad": "x" * 200}) + "\n" for n in range(CAP // 200))
    (tree / LOG).write_text(filler)
    r = run(tree, "tests/test_scratch.py")
    assert r.returncode == 0, r.stdout + r.stderr
    lines = (tree / LOG).read_text().splitlines()
    assert (tree / LOG).stat().st_size <= CAP // 2, (tree / LOG).stat().st_size
    assert all(json.loads(line) for line in lines) and json.loads(lines[-1])["summary"] == r.stdout.splitlines()[-1]


def test_the_log_changes_no_run_s_output_or_exit_code_and_its_failure_is_silent(tree: Path):
    (tree / "tests" / "test_failing.py").write_text(FAILING)
    plain = run(tree, "--noconftest", "tests")
    logged = run(tree, "tests")
    assert len(entries(tree)) == 1, "the run that should have logged did not"
    (tree / LOG).unlink()
    (tree / LOG).mkdir()
    failed = run(tree, "tests")
    (tree / "unreadable").write_text("x")
    (tree / "unreadable").chmod(0)
    blocked = run(tree, "tests")
    runs = (plain, logged, failed, blocked)
    assert [r.returncode for r in runs] == [1, 1, 1, 1], [r.stdout + r.stderr for r in runs]
    assert len({_timeless(r.stdout) for r in runs}) == 1, [r.stdout for r in runs]
    assert [r.stderr for r in runs] == ["", "", "", ""], [r.stderr for r in runs]
