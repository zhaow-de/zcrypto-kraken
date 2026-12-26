"""The forward recording is read by no file but the ones named here (docs/specs/00185-perps-programme-design.md D5).

Four rules over a file's path and text, and the tables below are the whole of what they admit. Of the four functions of
`kraken_candles` that reach the venue, `fetch_candles` and `fetch_costs` are bounded at its `END`, `pages` takes any
`end` and is held by the third rule, so that no module pages the forward window's candles from the venue without naming
the set, and `getter` takes a URL its caller wrote, which no rule here reads."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
WALKED = ("cli", "infra/scripts", "tests", "docs/reference/derivations")

_SET = "kraken-futures-forward"
_COMMAND = "cli/derivatives/command.py"
_HEALTH = "tests/test_forward_recording_health.py"

# The files that may name the set: its writer, the recording's health check, which opens each tick's index alone, and
# this file. A reader's path joins in the change that writes the reader, never before its file exists.
ADMITTED = (
    "cli/derivatives/forward_recorder.py",
    "tests/test_forward_recording_health.py",
    "tests/test_forward_set_sealed.py",
)
# The files that may import the recorder and may not name the set.
CALLERS = (
    "cli/derivatives/command.py",
    "tests/test_derivatives_forward_recorder.py",
    "tests/test_derivatives_command.py",
)
# The files that, with the admitted recorder, may call `pages`.
PAGERS = (
    "cli/derivatives/kraken_candles.py",
    "tests/test_derivatives_kraken_candles.py",
    "tests/test_derivatives_forward_recorder.py",
)
# The two files that run against the recorded set itself, each with the names it may take from the recorder.
USES = {
    "cli/derivatives/command.py": ("record", "counted"),
    "tests/test_forward_recording_health.py": ("health", "SET"),
}


def _takes_another(text: str, own: tuple[str, ...]) -> bool:
    """Whether `text` takes from the recorder a name outside `own`: an occurrence of the module's name is admitted as
    `forward_recorder.<name>` with the whole `<name>` one of `own`, or bare, with no `.` on either side and no ` as `
    after it."""
    for found in re.finditer(r"(\.?)forward_recorder(\.\w*)?", text):
        if found[1]:
            return True
        if found[2] is None:
            if text.startswith(" as ", found.end()):
                return True
        elif found[2][1:] not in own:
            return True
    return False


def _offenders(files: dict[str, str]) -> list[str]:
    """The paths of `files`, path to text, that break a rule, each once and in order."""
    found = []
    for path, text in files.items():
        code = path.endswith(".py")
        names = _SET in text and path not in ADMITTED
        imports = code and "forward_recorder" in text and path not in (*ADMITTED, *CALLERS)
        calls = re.search(r"(?<![A-Za-z0-9_])pages\(", text) is not None
        pages = code and "kraken_candles" in text and calls and path not in (*ADMITTED, *PAGERS)
        takes = path in USES and _takes_another(text, USES[path])
        if names or imports or pages or takes:
            found.append(path)
    return found


_IMPORT = "from cli.derivatives import forward_recorder\n"
_PAGING = "from cli.derivatives import kraken_candles\n\nbodies = list(kraken_candles.pages(get))\n"


@pytest.mark.parametrize(
    ("path", "text", "offends"),
    [
        ("cli/derivatives/other.py", f'ROOT = "{_SET}"\n', True),
        ("cli/research/forward_read.py", f'ROOT = "{_SET}"\n', True),
        ("tests/test_another.py", f'ROOT = "{_SET}"\n', True),
        ("docs/reference/derivations/a-page.md", f"The rows of `{_SET}`.\n", True),
        ("cli/research/other.py", _IMPORT, True),
        *((path, f'ROOT = "{_SET}"\n', True) for path in CALLERS),
        ("cli/research/other.py", _PAGING, True),
        ("cli/research/other.py", "from cli.derivatives import kraken_candles\n\nraw = raw_pages(root)\n", False),
        (_COMMAND, _IMPORT + "root = forward_recorder.SET\n", True),
        (_COMMAND, "from cli.derivatives.forward_recorder import SET\n", True),
        (_HEALTH, _IMPORT + "done = forward_recorder.record(root)\n", True),
        (_COMMAND, "from cli.derivatives import forward_recorder as fr\n", True),
        (_COMMAND, _IMPORT + "done = forward_recorder.recorded(root)\n", True),
        (_HEALTH, _IMPORT + "root = forward_recorder.SETS\n", True),
        (_COMMAND, _IMPORT + "done = forward_recorder.record(root)\nlisted = forward_recorder.counted(done)\n", False),
        (_HEALTH, _IMPORT + "lines = forward_recorder.health(root, now)\nroot = forward_recorder.SET\n", False),
        *((path, f'ROOT = "{_SET}"\n', False) for path in ADMITTED),
        *((path, "from cli.derivatives import forward_recorder as fr\n\nfr.record(root)\n", False) for path in CALLERS[1:]),
        *((path, _PAGING, False) for path in PAGERS),
    ],
)
def test_the_table_of_what_is_admitted(path: str, text: str, offends: bool) -> None:
    files = {"cli/derivatives/errors.py": "class DerivativesError(Exception):\n    pass\n", path: text}

    assert _offenders(files) == ([path] if offends else [])


def test_no_third_reader_of_the_sealed_set() -> None:
    listed = subprocess.run(["git", "ls-files", "-z", "--", *WALKED], cwd=REPO, capture_output=True, check=True).stdout
    files = {path: (REPO / path).read_text(errors="replace") for path in listed.decode().split("\0") if path}

    assert len(files) > 100
    assert {"tests/test_forward_set_sealed.py", "docs/reference/derivations/coin-ranking-checks.md"} <= set(files)
    assert "cli/derivatives/forward_recorder.py" in [path for path, text in files.items() if _SET in text]
    assert _offenders(files) == []
