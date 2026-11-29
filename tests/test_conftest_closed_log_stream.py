"""`tests/conftest.py`'s guard against a `zcrypto` handler on a closed stream, driven by running pytest over a scratch tree
that carries the shipped conftest and the helper it imports, so a mutation of either file moves these cases."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

CONFTEST = Path(__file__).resolve().parent / "conftest.py"
HELPER = Path(__file__).resolve().parent / "zcrypto_logger.py"
REMEDY = "Wrap that call in tests/zcrypto_logger.py's zcrypto_logger_restored()."

# The module fixture runs before the per-test restore takes its snapshot, as a session fixture's invoke does, and leaves
# what `configure` leaves: a handler, a level and `propagate` off.
LEAKS = """\
import io
import logging

import pytest


@pytest.fixture(scope="module")
def installed():
    stream = io.StringIO()
    lg = logging.getLogger("zcrypto")
    lg.addHandler(logging.StreamHandler(stream))
    lg.setLevel(logging.INFO)
    lg.propagate = False
    stream.{end}


def test_inherits(installed):
    pass


def test_logs_after(capsys):
    lg = logging.getLogger("zcrypto")
    lg.warning("a record")
    assert "Logging error" not in capsys.readouterr().err
    assert (lg.propagate, lg.level) == {after}
"""

OWN = """\
import io
import logging


def test_installs_its_own():
    stream = io.StringIO()
    logging.getLogger("zcrypto").addHandler(logging.StreamHandler(stream))
    stream.close()


def test_logs_after(capsys):
    logging.getLogger("zcrypto").warning("a record")
    assert "Logging error" not in capsys.readouterr().err
"""


def run(tmp_path: Path, body: str) -> subprocess.CompletedProcess:
    tree = tmp_path / "tree"
    (tree / "tests").mkdir(parents=True)
    (tree / "tests" / "conftest.py").write_text(CONFTEST.read_text())
    (tree / "tests" / HELPER.name).write_text(HELPER.read_text())
    (tree / "tests" / "test_scratch.py").write_text(body)
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "no:xdist", "--rootdir", str(tree), "tests"],
        cwd=tree,
        capture_output=True,
        text=True,
    )


def test_a_closed_stream_handler_installed_outside_the_per_test_restore_fails_the_test_that_inherits_it(tmp_path):
    r = run(tmp_path, LEAKS.format(end="close()", after="(True, logging.NOTSET)"))
    out = r.stdout + r.stderr
    assert r.returncode == 1, out
    assert "ERROR at setup of test_inherits" in r.stdout, out
    assert "logger 'zcrypto' carries <StreamHandler" in r.stdout, out
    assert REMEDY in r.stdout, out
    assert "1 passed, 1 error" in r.stdout, out


@pytest.mark.parametrize(
    "body", [LEAKS.format(end="seek(0)", after="(False, logging.INFO)"), OWN], ids=["open-stream", "the-tests-own"]
)
def test_a_handler_on_an_open_stream_or_one_the_per_test_restore_removes_leaves_the_run_unchanged(tmp_path, body):
    r = run(tmp_path, body)
    out = r.stdout + r.stderr
    assert r.returncode == 0, out
    assert "2 passed" in r.stdout and "error" not in r.stdout, out
