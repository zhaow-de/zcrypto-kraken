"""`infra/scripts/move-prover.py`, driven over a scratch repository: a commit that moves one test to a file of its
own, and the ways a move stops being pure."""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys

import pytest

_SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "infra" / "scripts" / "move-prover.py"
_HEAD = '"""Beside pkg/gadget.txt."""\n\nimport pytest\n\n'
_KEPT = "from pkg.widget import go\n\n\ndef _one():\n    return 1\n\n\ndef test_go():\n    assert go() == _one()\n"
_TWO = "@pytest.mark.slow\ndef test_two():\n    assert go() + 1 == 2\n"
_BIG = _HEAD + _KEPT + "\n\n" + _TWO
_MOVE = {"tests/test_big.py": _HEAD + _KEPT, "tests/test_big_two.py": "import pytest\n\nfrom pkg.widget import go\n\n\n" + _TWO}
_NET = '@pytest.fixture(autouse=True)\ndef _net():\n    yield "pkg/gadget.txt"\n\n\n'
_DATA = "pytestmark = pytest.mark.data\n\n\n"
_GADGET = '@pytest.fixture\ndef gadget():\n    return "pkg/gadget.txt"\n'
_BY = {
    "parameter": "@pytest.mark.slow\ndef test_two(gadget):\n    assert go() + 1 == 2\n",
    "usefixtures": '@pytest.mark.slow\n@pytest.mark.usefixtures("gadget")\ndef test_two():\n    assert go() + 1 == 2\n',
}


def _git(repo: pathlib.Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def _write(repo: pathlib.Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text)


def _prove(before: pathlib.Path, after: pathlib.Path, *args: str, env=None) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(_SCRIPT), str(before), str(after), *args], capture_output=True, text=True, env=env)


@pytest.fixture
def moved(request: pytest.FixtureRequest, tmp_path: pathlib.Path):
    """A repository whose base holds `tests/test_big.py`, `_BIG` or the text a case parametrizes this fixture with, or the
    files of a dict it parametrizes it with, and a detached worktree at the base; the call returned writes files over the
    base, commits them unless told not to, and runs the prover between the two."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "develop")
    for key, value in (("user.email", "t@t"), ("user.name", "t"), ("commit.gpgsign", "false")):
        _git(repo, "config", key, value)
    _write(
        repo,
        {
            "pytest.ini": "[pytest]\nmarkers =\n    slow: a slow case\n    data: a data case\n",
            ".gitignore": "__pycache__/\n",
            "pkg/__init__.py": "",
            "pkg/widget.py": "def go():\n    return 1\n",
            "pkg/gadget.txt": "a\n",
            "tests/test_big.py": _BIG,
            **(base if isinstance(base := getattr(request, "param", _BIG), dict) else {"tests/test_big.py": base}),
        },
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")
    _git(repo, "worktree", "add", "-q", "--detach", str(tmp_path / "before"), "HEAD")

    def run(files: dict[str, str], *args: str, commit: bool = True, env=None) -> subprocess.CompletedProcess[str]:
        _write(repo, files)
        if commit:
            _git(repo, "add", "-A")
            _git(repo, "commit", "-qm", "the move")
        return _prove(tmp_path / "before", repo, *args, env=env)

    return run


def test_a_test_moved_whole_to_a_file_naming_its_subject_is_proven(moved):
    done = moved(_MOVE)
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.stdout.splitlines()[1:] == [
        "ids: 2 before over 1 file(s), 2 after over 2 file(s)",
        "marks: retired 0 -> 0, slow 1 -> 1, data 0 -> 0",
        "view: 2 id(s) compared",
        "ast: 3 statement(s) compared",
        "readers: 3 path(s) named by the changed files, 0 reader(s) gained",
        "move-prover: PROVEN",
    ]


def test_a_moved_test_whose_body_changed_is_refused(moved):
    done = moved({**_MOVE, "tests/test_big_two.py": _MOVE["tests/test_big_two.py"].replace("+ 1 == 2", "+ 2 == 3")})
    assert done.returncode == 1, done.stdout + done.stderr
    assert "  - ast: test_two differs or is gone after the move" in done.stdout.splitlines()
    assert "  - ast: test_two differs or is new after the move" in done.stdout.splitlines()


def test_a_test_dropped_rather_than_moved_is_refused(moved):
    done = moved({"tests/test_big.py": _HEAD + _KEPT})
    assert done.returncode == 1, done.stdout + done.stderr
    assert "  - ids: lost after the move: test_two" in done.stdout.splitlines()


def test_a_moved_test_that_no_longer_names_its_subject_is_refused(moved):
    part = "import pytest\n\nfrom tests.big_helpers import go\n\n\n" + _TWO
    done = moved({**_MOVE, "tests/big_helpers.py": "from pkg.widget import go\n", "tests/test_big_two.py": part})
    assert done.returncode == 1, done.stdout + done.stderr
    lines = done.stdout.splitlines()
    assert (
        "  - readers: tests/test_big.py::test_two reads pkg/widget.py and lands in tests/test_big_two.py, which is no reader of it"
    ) in lines
    assert not any(line.startswith(("  - ast:", "  - ids:")) for line in lines), lines


@pytest.mark.parametrize(
    ("moved", "two"), [(_HEAD + _GADGET + "\n\n" + _KEPT + "\n\n" + t, t) for t in _BY.values()], ids=list(_BY), indirect=["moved"]
)
def test_a_moved_test_that_takes_its_subject_through_a_fixture_is_refused(moved, two):
    part = "import pytest\n\nfrom pkg.widget import go\nfrom tests.big_helpers import gadget\n\n\n" + two
    helpers = "import pytest\n\n\n" + _GADGET
    done = moved({"tests/test_big.py": _HEAD + _KEPT, "tests/big_helpers.py": helpers, "tests/test_big_two.py": part})
    assert done.returncode == 1, done.stdout + done.stderr
    lines = done.stdout.splitlines()
    assert (
        "  - readers: tests/test_big.py::test_two reads pkg/gadget.txt and lands in tests/test_big_two.py, which is no reader of it"
    ) in lines
    assert not any(line.startswith(("  - ast:", "  - ids:", "  - view:")) for line in lines), lines


@pytest.mark.parametrize("moved", [_HEAD + _NET + _KEPT + "\n\n" + _TWO], indirect=True)
def test_a_test_moved_away_from_its_files_autouse_net_is_refused(moved):
    done = moved({**_MOVE, "tests/test_big.py": _HEAD + _NET + _KEPT})
    assert done.returncode == 1, done.stdout + done.stderr
    lines = done.stdout.splitlines()
    assert "  - view: test_two before the move: fixtures ['_net@own'], marks ['slow']" in lines
    assert "  - view: test_two after the move: fixtures [], marks ['slow']" in lines
    assert (
        "  - readers: tests/test_big.py::test_two reads pkg/gadget.txt and lands in tests/test_big_two.py, which is no reader of it"
    ) in lines
    assert not any(line.startswith(("  - ast:", "  - ids:")) for line in lines), lines


@pytest.mark.parametrize("moved", [_HEAD + _DATA + _KEPT + "\n\n" + _TWO], indirect=True)
def test_a_test_moved_out_of_its_files_pytestmark_is_refused_unless_the_mark_is_allowed(moved):
    done = moved({**_MOVE, "tests/test_big.py": _HEAD + _DATA + _KEPT})
    assert done.returncode == 1, done.stdout + done.stderr
    assert "  - view: test_two before the move: fixtures [], marks ['data', 'slow']" in done.stdout.splitlines()
    allowed = moved({}, "--allow-mark", "data", commit=False)
    assert allowed.returncode == 0, allowed.stdout + allowed.stderr
    assert "view: 2 id(s) compared; allowed mark data" in allowed.stdout.splitlines()
    assert "view: allowed mark data on 1 id(s): test_two" in allowed.stdout.splitlines()
    stale = moved({}, "--allow-mark", "retired", commit=False)
    assert stale.returncode == 2 and "--allow-mark names no mark the move changes: retired" in stale.stderr, stale.stderr


@pytest.mark.parametrize("moved", [_HEAD + _DATA + _KEPT + "\n\n" + _TWO], indirect=True)
def test_an_allowed_mark_the_move_leaves_on_every_id_is_rc_2(moved):
    part = "import pytest\n\nfrom pkg.widget import go\n\n" + _DATA + _TWO
    done = moved(
        {"tests/test_big.py": _HEAD + _DATA + _KEPT, "tests/test_big_two.py": part},
        "--allow",
        "tests/test_big_two.py::pytestmark",
        "--allow-mark",
        "data",
    )
    assert done.returncode == 2 and "--allow-mark names no mark the move changes: data" in done.stderr, done.stdout + done.stderr


_GUARD = "import pytest\n\n\n@pytest.fixture(autouse=True)\ndef _guard():\n    yield\n"
_OVERRIDE = '@pytest.fixture(autouse=True)\ndef _guard():\n    yield "pkg/gadget.txt"\n\n\n'


@pytest.mark.parametrize(
    "moved", [{"tests/conftest.py": _GUARD, "tests/test_big.py": _HEAD + _OVERRIDE + _KEPT + "\n\n" + _TWO}], indirect=True
)
def test_a_test_moved_away_from_its_files_override_of_a_conftest_fixture_is_refused(moved):
    done = moved({**_MOVE, "tests/test_big.py": _HEAD + _OVERRIDE + _KEPT})
    assert done.returncode == 1, done.stdout + done.stderr
    lines = done.stdout.splitlines()
    assert "  - view: test_two before the move: fixtures ['_guard@own'], marks ['slow']" in lines
    assert "  - view: test_two after the move: fixtures ['_guard@tests'], marks ['slow']" in lines


_SETUP = "def setup_module():\n    pass\n\n\n"


@pytest.mark.parametrize("moved", [_HEAD + _SETUP + _KEPT + "\n\n" + _TWO], indirect=True)
def test_a_test_moved_with_a_copy_of_its_files_setup_module_is_proven(moved):
    part = "import pytest\n\nfrom pkg.widget import go\n\n\n" + _SETUP + _TWO
    done = moved(
        {"tests/test_big.py": _HEAD + _SETUP + _KEPT, "tests/test_big_two.py": part},
        "--allow",
        "tests/test_big_two.py::setup_module",
    )
    assert done.returncode == 0, done.stdout + done.stderr
    assert "view: 2 id(s) compared" in done.stdout.splitlines()


_DESELECTS = 'import os\n\n\ndef pytest_collection_modifyitems(config, items):\n    if os.environ.get("ZCRYPTO_RERUN_SLOW") != "1":\n        items[:] = []\n'


@pytest.mark.parametrize("moved", [{"tests/conftest.py": _DESELECTS}], indirect=True)
def test_each_side_collects_with_the_slow_ledger_off_and_the_callers_addopts_out(moved):
    env = {k: v for k, v in os.environ.items() if k != "ZCRYPTO_RERUN_SLOW"}
    done = moved(_MOVE, env={**env, "PYTEST_ADDOPTS": "-k nomatch"})
    assert done.returncode == 0, done.stdout + done.stderr
    assert "ids: 2 before over 1 file(s), 2 after over 2 file(s)" in done.stdout.splitlines()


def test_a_changed_test_file_that_stops_naming_a_path_loses_that_reader(moved):
    done = moved({"tests/test_big.py": _BIG.replace('"""Beside pkg/gadget.txt."""\n\n', "")})
    assert done.returncode == 1, done.stdout + done.stderr
    assert "  - readers: pkg/gadget.txt loses ['tests/test_big.py'], its readers before the move" in done.stdout.splitlines()


def test_an_allowed_statement_is_left_out_and_listed_and_one_naming_nothing_is_rc_2(moved):
    changed = {**_MOVE, "tests/test_big_two.py": _MOVE["tests/test_big_two.py"].replace("+ 1 == 2", "+ 2 == 3")}
    done = moved(changed, "--allow", "tests/test_big_two.py::test_two", "--allow", "tests/test_big.py::test_two")
    assert done.returncode == 0, done.stdout + done.stderr
    allowed = "ast: 2 statement(s) compared; allowed tests/test_big.py::test_two; allowed tests/test_big_two.py::test_two"
    assert allowed in done.stdout.splitlines()
    stale = moved({}, "--allow", "tests/test_big.py::test_gone", commit=False)
    assert stale.returncode == 2 and "--allow names no statement: tests/test_big.py::test_gone" in stale.stderr, stale.stderr


def test_a_checkout_with_changes_its_head_does_not_hold_is_rc_2(moved):
    done = moved({**_MOVE, "tests/test_untracked.py": "X = 1\n"}, commit=False)
    assert done.returncode == 2 and "has changes its HEAD does not hold" in done.stderr, done.stdout + done.stderr


def test_two_checkouts_of_two_repositories_are_rc_2(moved, tmp_path: pathlib.Path):
    assert moved(_MOVE).returncode == 0
    other = tmp_path / "other"
    other.mkdir()
    _git(other, "init", "-q", "-b", "develop")
    for key, value in (("user.email", "t@t"), ("user.name", "t"), ("commit.gpgsign", "false")):
        _git(other, "config", key, value)
    _write(other, {"tests/test_big.py": _BIG})
    _git(other, "add", "-A")
    _git(other, "commit", "-qm", "base")
    done = _prove(other, tmp_path / "repo")
    assert done.returncode == 2 and "are checkouts of two repositories" in done.stderr, done.stdout + done.stderr


def test_a_before_tree_not_at_the_commits_first_parent_is_rc_2(moved, tmp_path: pathlib.Path):
    assert moved(_MOVE).returncode == 0
    repo, at = tmp_path / "repo", tmp_path / "at"
    _git(repo, "worktree", "add", "-q", "--detach", str(at), "HEAD")
    for before, after in ((at, repo), (repo, tmp_path / "before")):
        done = _prove(before, after)
        assert done.returncode == 2 and "which is not the first parent of" in done.stderr, done.stdout + done.stderr


def test_a_commit_that_changes_no_file_is_rc_2(moved, tmp_path: pathlib.Path):
    _git(tmp_path / "repo", "commit", "-q", "--allow-empty", "-m", "nothing")
    done = moved({}, commit=False)
    assert done.returncode == 2 and "changes no file" in done.stderr, done.stdout + done.stderr
