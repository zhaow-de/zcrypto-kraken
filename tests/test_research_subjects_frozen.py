"""`cli/research/subjects.py` is frozen: a new family's subjects live in `cli/research/subjects_<family>.py`, which never
imports it, and the frozen file registers no new subject and binds no new top-level name. A helper a new family needs
moves out to `cli/research/subject_core.py`, which lowers the ceiling below in the same commit. CI skips the data-gated
tests, and `infra/scripts/consumers.sh --direct` maps a change only to a test that names the changed file, so each
data-gated test that imports the `cli.research` package names `cli/research/subject_core.py`."""

from __future__ import annotations

import ast
import itertools
import subprocess
from pathlib import Path

from cli.research import subjects
from tests.test_data_gated_marker import _module_marks

REPO = Path(__file__).resolve().parents[1]
FROZEN = "cli/research/subjects.py"
CORE = "cli/research/subject_core.py"
# The subjects its own registry literal holds at the freeze; one leaves with its family's move, none arrives.
FROZEN_SUBJECTS = frozenset(
    {
        "record44-crossfreq",
        "record33-combined",
        "b2-funding-derisk",
        "b2-arm-a-bar",
        "b1-conditioning",
        "b1-window-only",
        "b1-hourly-rv",
        "b1-hourly-rv-preflight",
        "b1-volume-confirmation",
        "b1-volume-confirmation-preflight",
        "b1-hourly-channel-exits",
        "b1-hourly-channel-exits-preflight",
        "b2-funding-derisk-full",
        "b2-funding-derisk-full-preflight",
        "b2-oi-derisk",
        "b2-oi-derisk-preflight",
        "b2-ratio-derisk",
        "b2-ratio-derisk-preflight",
        "b2-liq-derisk",
        "b2-liq-derisk-preflight",
        "b2-liq-tape-reading",
        "b2-liq-reentry",
        "b2-liq-reentry-preflight",
        "b2-funding-reentry",
        "b2-funding-reentry-preflight",
        "b2-signal-reading",
        "b2-second-signal-reading",
        "b2-rerisk-reading",
        "b2-liq-z3-derisk",
        "b2-liq-z3-derisk-preflight",
        "b4-ratio-legs",
        "b4-ratio-legs-preflight",
        "b4-leg-reading",
        "b4-sol-noborrow-rolling",
        "b4-sol-noborrow-rolling-preflight",
        "b3-rank-tilt",
        "b3-rank-tilt-preflight",
        "b3-tilt-slow",
        "b3-tilt-slow-preflight",
        "b3-btc-overlay",
        "b3-btc-overlay-preflight",
        "c2-lead-lag-reading",
        "c1-maker-fill-reading",
        "p1-revalidation",
        "p1-reprice",
        "engine-cost-reading",
    }
)
# Its top-level statements, imports and the module docstring out, at the freeze: a move out lowers it, nothing raises it.
CEILING = 306


def _tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(), filename=str(path))


def _statements(tree: ast.Module) -> list[ast.stmt]:
    body = tree.body[1:] if ast.get_docstring(tree) is not None else tree.body
    return [node for node in body if not isinstance(node, (ast.Import, ast.ImportFrom))]


def _subjects_literal(tree: ast.Module) -> ast.Dict:
    for node in tree.body:
        target = node.targets[0] if isinstance(node, ast.Assign) else getattr(node, "target", None)
        if isinstance(target, ast.Name) and target.id == "SUBJECTS" and isinstance(node.value, ast.Dict):
            return node.value
    raise AssertionError(f"{FROZEN} binds no dict literal to SUBJECTS")


def _registered(tree: ast.Module) -> set[str]:
    """The string keys of the dict literal the module binds to `SUBJECTS`, a merged sibling's `**` entry out."""
    return {key.value for key in _subjects_literal(tree).keys if isinstance(key, ast.Constant)}


def _merged(tree: ast.Module) -> list[str]:
    literal = _subjects_literal(tree)
    entries = [value for key, value in zip(literal.keys, literal.values) if key is None]
    assert all(isinstance(value, ast.Name) for value in entries), f"a `**` entry of {FROZEN}'s SUBJECTS is not a bare name"
    return [value.id for value in entries]


def _imports_the_frozen_module(tree: ast.Module) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import) and any(alias.name == "cli.research.subjects" for alias in node.names):
            return True
        if isinstance(node, ast.ImportFrom):
            module = ("." * node.level) + (node.module or "")
            if module in ("cli.research.subjects", ".subjects"):
                return True
            if module in ("cli.research", ".") and any(alias.name == "subjects" for alias in node.names):
                return True
    return False


def siblings_importing_it(root: Path) -> list[str]:
    return sorted(
        path.relative_to(root).as_posix()
        for path in (root / "cli" / "research").glob("subject*.py")
        if path.relative_to(root).as_posix() != FROZEN and _imports_the_frozen_module(_tree(path))
    )


def test_the_frozen_module_registers_no_new_subject():
    assert _registered(_tree(REPO / FROZEN)) <= FROZEN_SUBJECTS


def test_no_key_of_the_registry_literal_has_two_owners():
    tree = _tree(REPO / FROZEN)
    merged = _merged(tree)
    assert merged, f"{FROZEN}'s SUBJECTS literal merges no family with `**`: the check reads nothing"
    owners = {FROZEN: _registered(tree)} | {f"**{name}": set(getattr(subjects, name)) for name in merged}
    shared = [
        f"{key}: {first} and {second}"
        for (first, first_keys), (second, second_keys) in itertools.combinations(owners.items(), 2)
        for key in sorted(first_keys & second_keys)
    ]
    assert shared == [], f"two owners of one SUBJECTS key, the later's entry winning: {shared}"


def test_the_frozen_module_binds_no_new_top_level_name():
    assert len(_statements(_tree(REPO / FROZEN))) <= CEILING


def test_no_sibling_imports_the_frozen_module():
    assert siblings_importing_it(REPO) == []


def test_the_sibling_scan_sees_each_spelling_of_the_import(tmp_path):
    (tmp_path / "cli" / "research").mkdir(parents=True)
    spellings = (
        "from cli.research.subjects import SUBJECTS\n",
        "from cli.research import subjects\n",
        "import cli.research.subjects\n",
        "from .subjects import Subject\n",
        "from . import subjects as frozen\n",
    )
    for i, text in enumerate(spellings):
        (tmp_path / "cli" / "research" / f"subjects_family{i}.py").write_text(text)
    (tmp_path / "cli" / "research" / "subjects_clean.py").write_text("from cli.research.subject_core import Subject\n")
    assert siblings_importing_it(tmp_path) == [f"cli/research/subjects_family{i}.py" for i in range(len(spellings))]


def _imports_the_research_package(tree: ast.Module) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [f"{node.module}.{alias.name}" for alias in node.names]
        else:
            continue
        if any(f"{name}.".startswith("cli.research.") for name in names):
            return True
    return False


def test_every_data_gated_reader_of_the_research_package_names_subject_core():
    consumers = [str(REPO / "infra" / "scripts" / "consumers.sh"), "--tests", "--direct", CORE]
    readers = set(subprocess.run(["bash", *consumers], cwd=REPO, capture_output=True, text=True, check=True).stdout.split())
    tracked = subprocess.run(
        ["git", "ls-files", "--", ":(glob)tests/test_*.py"], cwd=REPO, capture_output=True, text=True, check=True
    )
    census = []
    for path in sorted(tracked.stdout.split()):
        # Deleted or moved and not yet staged: the readers' `git grep` skips it too.
        if not (REPO / path).is_file():
            continue
        tree = _tree(REPO / path)
        if "data" in _module_marks(tree) and _imports_the_research_package(tree):
            census.append(path)
    assert census, "no data-gated test imports the cli.research package: the census reads nothing"
    unrouted = [path for path in census if path not in readers]
    assert unrouted == [], f"name {CORE} in each one's module docstring: {unrouted}"
