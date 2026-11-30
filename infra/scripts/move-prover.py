#!/usr/bin/env python3
"""Proves a commit a pure move of tests, by four checks over the two trees it joins.

    uv run python infra/scripts/move-prover.py <before> <after> [--allow <path>::<name>]... [--allow-mark <mark>]...

<before> and <after> are clean checkouts of one repository, a detached worktree at the commit's first parent and
the checkout at the commit; the change read is `git diff --no-renames <before HEAD> <after HEAD>`.
  ids      the node ids `pytest --collect-only` collects from the changed test files, each with its file part
           dropped, are one multiset on both sides
  view     each of those ids keeps the fixtures pytest resolves for it, each with where it is defined -- its own
           file, else the conftest or plugin that defines it -- and the marks it carries, which is how a net its
           file covered it with -- an autouse fixture, an override of a conftest fixture, `pytestmark`,
           `setup_module` -- shows; a mark --allow-mark names is left out, and the ids whose mark it changes listed
  ast      the top-level statements of the changed Python files, less imports and a module docstring, are one
           multiset of ASTs on both sides; a statement --allow names, by its file in either tree and its name, is
           left out and listed
  readers  every tracked path the commit leaves unchanged and a changed Python file names by its file name or its
           stem keeps its `consumers.sh --direct` readers, an after file read as each before file whose node ids it
           holds; and each test of a changed test file lands in a file `--direct` lists for every such path its file
           listed it for and the test reaches -- its own statement and its file's statements that cover every test
           of it, and each top-level statement of its file one of those reads by a name, a parameter or a string,
           in turn, naming the path
The `marks` line counts the ids carrying `retired`, `slow` and `data` on each side; the view check judges them.
rc 0 proven; 1 refused, each refusal listed; 2 usage, a checkout that is dirty or of another repository, a before
tree not at the after tree's first parent, a commit that changes no file, an --allow that names no statement, an
--allow-mark that names no mark, a file that does not parse, or a collection or consumers.sh run that failed.
"""

from __future__ import annotations

import argparse
import ast
import collections
import concurrent.futures
import json
import os
import pathlib
import re
import subprocess
import sys

CONSUMERS = pathlib.Path(__file__).resolve().parent / "consumers.sh"
MARKS = ("retired", "slow", "data")
COVERING = ("pytestmark", "setup_module", "teardown_module", "setup_function", "teardown_function", "pytest_generate_tests")
_WORDS = (re.compile(r"[\w-]+\.\w+"), re.compile(r"\w+"))
_ITEM = "move-prover-item "
_VIEW = f"""
import json
import re
import sys

import pytest


def where(item, name):
    info = getattr(item, "_fixtureinfo", None)
    defs = info.name2fixturedefs.get(name) if info is not None else None
    base = defs[-1].baseid if defs else ""
    return "own" if base == item.nodeid.split("::", 1)[0] else base


class View:
    def pytest_collection_finish(self, session):
        for item in session.items:
            marks = sorted({{m.name for m in item.iter_markers()}})
            fixtures = sorted(
                re.sub(r"^(_xunit_setup_(?:module|function)_fixture)_.*", r"\\1", name) + "@" + where(item, name)
                for name in getattr(item, "fixturenames", ())
            )
            print({_ITEM!r} + json.dumps([item.nodeid, fixtures, marks]), flush=True)


sys.exit(pytest.main(sys.argv[1:], plugins=[View()]))
"""


class Unprovable(Exception):
    pass


def _git(root: pathlib.Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    if done.returncode != 0:
        raise Unprovable(f"git {' '.join(args)} in {root}: {done.stderr.strip()}")
    return done.stdout


def checkout(path: str) -> tuple[pathlib.Path, str, str]:
    root = pathlib.Path(_git(pathlib.Path(path), "rev-parse", "--show-toplevel").strip())
    if _git(root, "status", "--porcelain"):
        raise Unprovable(f"{root} has changes its HEAD does not hold, so its tree is not a commit's")
    common = _git(root, "rev-parse", "--path-format=absolute", "--git-common-dir").strip()
    return root, _git(root, "rev-parse", "HEAD").strip(), common


def is_test(path: str) -> bool:
    name = pathlib.PurePosixPath(path).name
    return path.startswith("tests/") and name.startswith("test_") and name.endswith(".py")


def collect(root: pathlib.Path, files: list[str]) -> list[tuple[str, tuple[str, ...], tuple[str, ...]]]:
    """(node id, fixtures, marks) of each item pytest collects from the files."""
    if not files:
        return []
    env = {**os.environ, "ZCRYPTO_RERUN_SLOW": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    env.pop("PYTEST_ADDOPTS", None)
    args = [sys.executable, "-c", _VIEW, "--collect-only", "-q", "--rootdir", str(root), "-p", "no:cacheprovider", *files]
    done = subprocess.run(args, cwd=root, capture_output=True, text=True, env=env)
    if done.returncode not in (0, 5):
        raise Unprovable(f"collection in {root} exited {done.returncode}:\n{done.stdout[-3000:]}{done.stderr[-3000:]}")
    items = [json.loads(line.removeprefix(_ITEM)) for line in done.stdout.splitlines() if line.startswith(_ITEM)]
    return [(i, tuple(f), tuple(m)) for i, f, m in items]


def units(root: pathlib.Path, path: str) -> list[tuple[str, str, str]]:
    """(path, name, dump) of each top-level statement but an import and the module docstring."""
    try:
        tree = ast.parse((root / path).read_text(), filename=path)
    except SyntaxError as exc:
        raise Unprovable(f"{root / path} does not parse: {exc}") from exc
    out = []
    for i, node in enumerate(tree.body):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        if i == 0 and isinstance(node, ast.Expr) and isinstance(getattr(node.value, "value", None), str):
            continue
        out.append((path, statement_name(node), ast.dump(node, include_attributes=False)))
    return out


def statement_name(node: ast.stmt) -> str:
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return node.name
    targets = node.targets if isinstance(node, ast.Assign) else [getattr(node, "target", None)]
    names = [t.id for t in targets if isinstance(t, ast.Name)]
    return ",".join(names) if names and len(names) == len(targets) else type(node).__name__


def readers(root: pathlib.Path, path: str) -> frozenset[str]:
    done = subprocess.run(["bash", str(CONSUMERS), "--direct", path], cwd=root, capture_output=True, text=True)
    if done.returncode != 0:
        raise Unprovable(f"consumers.sh --direct {path} in {root} exited {done.returncode}: {done.stderr.strip()}")
    return frozenset(line for line in done.stdout.splitlines() if line)


def vault_excludes() -> list[str]:
    line = next(ln for ln in CONSUMERS.read_text().splitlines() if ln.startswith("VAULT_EXCLUDES=("))
    return re.findall(r"'([^']*)'", line)


def words(text: str) -> set[str]:
    return {w for pattern in _WORDS for w in pattern.findall(text)}


def named(said: set[str], paths: set[str]) -> list[str]:
    """The paths whose file name, or a module's stem or a package's directory, is a word of `said`."""
    out = []
    for path in sorted(paths):
        p = pathlib.PurePosixPath(path)
        if p.name in said or (p.suffix == ".py" and (p.parent.name if p.stem == "__init__" else p.stem) in said):
            out.append(path)
    return out


def spelled(path: str, said: set[str], unique: set[str]) -> bool:
    """Whether the words spell the path: its file name when no other tracked file carries it, else every part of it."""
    p = pathlib.PurePosixPath(path)
    parts = [*p.parent.parts, *([] if p.name == "__init__.py" else [p.stem if p.suffix == ".py" else p.name])]
    return (p.name in unique and p.name in said) or all(part in said for part in parts)


def code_words(node: ast.AST) -> set[str]:
    """The words a statement's code and strings say, its comments out."""
    out: set[str] = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            out |= words(n.value)
        elif isinstance(n, (ast.Name, ast.Attribute, ast.alias, ast.ImportFrom)):
            out |= words(getattr(n, "id", None) or getattr(n, "attr", None) or getattr(n, "name", None) or n.module or "")
    return out


def autouse(node: ast.stmt) -> bool:
    return isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and any(
        isinstance(d, ast.Call) and any(k.arg == "autouse" and getattr(k.value, "value", None) is True for k in d.keywords)
        for d in node.decorator_list
    )


def bindings(src: str) -> tuple[dict[str, tuple[set[str], set[str]]], list[str]]:
    """Each name a file binds at its top level, with the words of the binding statement and the names that statement
    reads -- a name it loads, a parameter it takes, a string such as a `usefixtures` argument; and the names whose
    statements cover every test of the file, its autouse fixtures and `COVERING`."""
    out, every = {}, []
    for node in ast.parse(src).body:
        if isinstance(node, ast.Import):
            bound = [a.asname or a.name.split(".")[0] for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            bound = [a.asname or a.name for a in node.names]
        else:
            bound = statement_name(node).split(",")
        reads = {
            n.id if isinstance(n, ast.Name) else n.arg if isinstance(n, ast.arg) else n.value
            for n in ast.walk(node)
            if isinstance(n, (ast.Name, ast.arg)) or (isinstance(n, ast.Constant) and isinstance(n.value, str))
        }
        for name in bound:
            out[name] = (code_words(node), reads)
        every += [name for name in bound if name in COVERING or autouse(node)]
    return out, every


def reached(top: dict[str, tuple[set[str], set[str]]], start: list[str]) -> set[str]:
    """The words of the start names' statements and of every top-level statement they read, in turn."""
    seen, todo, said = set(start), list(start), set()
    while todo:
        words_of, reads = top.get(todo.pop(), (set(), set()))
        said |= words_of
        todo += [n for n in reads - seen if n in top]
        seen |= reads
    return said


def prove(
    before: pathlib.Path, after: pathlib.Path, base: str, head: str, allow: set[tuple[str, str]], allow_marks: set[str]
) -> list[str]:
    changed = [p for p in _git(after, "diff", "--name-only", "--no-renames", "-z", base, head).split("\0") if p]
    if not changed:
        raise Unprovable(f"{base[:12]}..{head[:12]} changes no file, so it holds no move to prove")
    lines, refused = [f"move-prover: {base[:12]}..{head[:12]}, {len(changed)} changed file(s)"], []
    sides = (before, after)
    tests = [[p for p in changed if is_test(p) and (root / p).is_file()] for root in sides]
    view = [collect(root, files) for root, files in zip(sides, tests)]
    ids = [[i for i, _, _ in side] for side in view]
    rest = [collections.Counter(i.split("::", 1)[1] for i in side) for side in ids]
    if rest[0] != rest[1]:
        refused += [f"ids: lost after the move: {n}" for n in sorted((rest[0] - rest[1]).elements())[:20]]
        refused += [f"ids: new after the move: {n}" for n in sorted((rest[1] - rest[0]).elements())[:20]]
    lines.append(f"ids: {len(ids[0])} before over {len(tests[0])} file(s), {len(ids[1])} after over {len(tests[1])} file(s)")
    counts = [[sum(mark in k for _, _, k in side) for mark in MARKS] for side in view]
    lines.append("marks: " + ", ".join(f"{m} {a} -> {b}" for m, a, b in zip(MARKS, *counts)))
    carried = [{m: collections.Counter((i.split("::", 1)[1], m in k) for i, _, k in side) for m in allow_marks} for side in view]
    if unmoved := sorted(m for m in allow_marks if carried[0][m] == carried[1][m]):
        raise Unprovable(f"--allow-mark names no mark the move changes: {', '.join(unmoved)}")
    seen = [collections.Counter((i.split("::", 1)[1], f, tuple(sorted(set(k) - allow_marks))) for i, f, k in s) for s in view]
    if seen[0] != seen[1]:
        for when, odd in (("before", seen[0] - seen[1]), ("after", seen[1] - seen[0])):
            refused += [
                f"view: {i} {when} the move: fixtures {list(f)}, marks {list(k)}" for i, f, k in sorted(odd.elements())[:20]
            ]
    lines.append(f"view: {sum(seen[0].values())} id(s) compared" + "".join(f"; allowed mark {m}" for m in sorted(allow_marks)))
    for m in sorted(allow_marks):
        moved = sorted({i for i, _ in (carried[0][m] - carried[1][m]) + (carried[1][m] - carried[0][m])})
        lines.append(
            f"view: allowed mark {m} on {len(moved)} id(s): " + ", ".join(moved[:20]) + (", ..." if len(moved) > 20 else "")
        )
    py = [[p for p in changed if p.endswith(".py") and (root / p).is_file()] for root in sides]
    every = [[u for p in files for u in units(root, p)] for root, files in zip(sides, py)]
    if unused := allow - {(p, n) for side in every for p, n, _ in side}:
        raise Unprovable(f"--allow names no statement: {', '.join(f'{p}::{n}' for p, n in sorted(unused))}")
    kept = [collections.Counter((n, d) for p, n, d in side if (p, n) not in allow) for side in every]
    if kept[0] != kept[1]:
        refused += [f"ast: {n} differs or is gone after the move" for n, _ in sorted((kept[0] - kept[1]).elements())]
        refused += [f"ast: {n} differs or is new after the move" for n, _ in sorted((kept[1] - kept[0]).elements())]
    lines.append(f"ast: {sum(kept[0].values())} statement(s) compared" + "".join(f"; allowed {p}::{n}" for p, n in sorted(allow)))
    tracked = [set(_git(root, "ls-files", "-z", "--", ".", *vault_excludes()).split("\0")) - {""} for root in sides]
    said = set().union(*(words((root / p).read_text()) for root, files in zip(sides, py) for p in files))
    subjects = named(said, (tracked[0] & tracked[1]) - set(changed))
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        read = [dict(zip(subjects, pool.map(lambda s, r=root: readers(r, s), subjects))) for root in sides]
    held = collections.defaultdict(set)
    for i in ids[0]:
        held[i.split("::", 1)[1]].add(i.split("::", 1)[0])
    back = collections.defaultdict(set)
    for i in ids[1]:
        back[i.split("::", 1)[0]] |= held[i.split("::", 1)[1]]
    gained = 0
    for subject in subjects:
        now = set().union(*(back[g] | ({g} if g in tracked[0] else set()) for g in read[1][subject]))
        if lost := read[0][subject] - now:
            refused.append(f"readers: {subject} loses {sorted(lost)}, its readers before the move")
        gained += len(now - read[0][subject])
    homes = collections.defaultdict(set)
    for p, n, d in every[1]:
        if is_test(p):
            homes[n, d].add(p)
    names = collections.Counter(pathlib.PurePosixPath(t).name for t in tracked[0])
    unique = {n for n, k in names.items() if k == 1}
    for f in tests[0]:
        top, every_test = bindings((before / f).read_text())
        mine = sorted(s for s in subjects if f in read[0][s])
        for _, name, dump in units(before, f):
            if name.startswith(("test", "Test")):
                said = reached(top, [name, *every_test])
                for s in (s for s in mine if spelled(s, said, unique)):
                    for g in sorted(homes[name, dump] - read[1][s]):
                        refused.append(f"readers: {f}::{name} reads {s} and lands in {g}, which is no reader of it")
    lines.append(f"readers: {len(subjects)} path(s) named by the changed files, {gained} reader(s) gained")
    lines += [f"  - {r}" for r in refused]
    lines.append("move-prover: " + ("REFUSED" if refused else "PROVEN"))
    return lines


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="move-prover.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("before")
    parser.add_argument("after")
    parser.add_argument("--allow", action="append", default=[], metavar="PATH::NAME")
    parser.add_argument("--allow-mark", action="append", default=[], metavar="MARK")
    args = parser.parse_args(argv[1:])
    if bad := [a for a in args.allow if "::" not in a]:
        parser.error(f"--allow takes <path>::<name>, not {bad[0]!r}")
    allow = {tuple(a.split("::", 1)) for a in args.allow}
    try:
        (before, base, common), (after, head, other) = checkout(args.before), checkout(args.after)
        if common != other:
            raise Unprovable(f"{before} and {after} are checkouts of two repositories")
        if _git(after, "rev-list", "--parents", "-n", "1", head).split()[1:2] != [base]:
            raise Unprovable(f"{before} is at {base[:12]}, which is not the first parent of {after}'s HEAD {head[:12]}")
        lines = prove(before, after, base, head, allow, set(args.allow_mark))
    except Unprovable as exc:
        print(f"move-prover: {exc}", file=sys.stderr)
        return 2
    print("\n".join(lines))
    return 1 if lines[-1].endswith("REFUSED") else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
