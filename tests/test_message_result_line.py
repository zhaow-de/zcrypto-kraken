from __future__ import annotations

import importlib.util
import json
import os
import pathlib
import subprocess
import sys

import pytest
import yaml
from _pytest.terminal import KNOWN_TYPES, pluralize

_ROOT = pathlib.Path(__file__).resolve().parents[1]
_SCRIPT = _ROOT / "infra" / "scripts" / "message-result-line.py"
_CONFTEST = _ROOT / "tests" / "conftest.py"
_CI = ("CI", "GITHUB_ACTIONS")


def _load(path: pathlib.Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


guard = _load(_SCRIPT, "message_result_line")
CMD = 'uv run pytest tests/test_a.py -q -m "not slow"'
ARGS = ["tests/test_a.py", "-q", "-m", "not slow"]
LINE = "5 passed in 1.23s"
TREE = "a" * 40
PROBE = "infra/scripts/mutate-probe.sh --file f --control 'c' --mutation 'm'"
VERDICT = "mutate-probe: KILLED (control proven, tree restored byte-identically)"
OVER_THE_PROBE = f'T="$(infra/scripts/consumers.sh --tests --direct infra/scripts/mutate-probe.sh)" || true; [ -n "$T" ] && {CMD}'

# (message, the line of its one refusal)
REFUSED = [
    (f"fix: x\n\n`{CMD}` — all pass\n", 3),
    (f"fix: x\n\n`{CMD}`\n\nThe cases pass, {LINE}.\n", 3),
    (f"fix: x\n\n{CMD}\n10299 passed\n", 3),
    (f"fix: x\n\n`{CMD}` and `uv run pytest tests/test_b.py` — {LINE}\n", 3),
    (f"docs: x\n\nThe probe is\n`{CMD}`,\nits verdict below.\n", 4),
    (f"test: x\n\n`bash -c 'touch seed && {CMD}'` → `{VERDICT}`\n", 3),
    (f"test: x\n\n`{PROBE} -- bash -c 'touch seed && uv run pytest t.py'` → `{VERDICT}`, and `{CMD}` — all pass\n", 3),
    (f"test: x\n\n`{OVER_THE_PROBE}` — all pass\n", 3),
    (f"test: x\n\n`{PROBE} -- true; {CMD}` → `{VERDICT}`\n", 3),
    (f"test: x\n\n`bash -c 'true' -- 'touch seed && {CMD}'` → `{VERDICT}`\n", 3),
    (f"test: x\n\n`{PROBE} -- true; bash -c 'touch seed && {CMD}'` → `{VERDICT}`\n", 3),
    (f"test: x\n\n`{PROBE} -- true && {CMD}` → `{VERDICT}`\n", 3),
    (f"test: x\n\n`{PROBE} -- true | bash -c 'touch seed && {CMD}'` → `{VERDICT}`\n", 3),
    (f'test: x\n\n`infra/scripts/mutate-probe.sh --file f --control c --mutation s/a\\"/b/ -- true; {CMD}` → `{VERDICT}`\n', 3),
    (f"test: x\n\n`{PROBE} -- bash -c 'touch seed && uv run pytest t.py'; {CMD}` → `{VERDICT}`\n", 3),
]

# (message, the claims it makes)
READ = {
    "same line, em dash": (f"fix: x\n\n`{CMD}` — {LINE}\n", [(3, CMD, LINE)]),
    "same line, colon": (f"fix: x\n\n`{CMD}`: {LINE}\n", [(3, CMD, LINE)]),
    "the next line": (f"fix: x\n\n{CMD}\n{LINE}\n", [(3, CMD, LINE)]),
    "a bare line with its result": (f"fix: x\n\n{CMD} — {LINE}\n", [(3, CMD, LINE)]),
    "a bare line wrapped onto the next": (
        f'fix: x\n\nuv run pytest tests/test_a.py -q\n-m "not slow": {LINE}\n',
        [(3, CMD, LINE)],
    ),
    "a bare line, its output, then its line": (
        f"fix: x\n\n{CMD} --durations=1\n0.01s call tests/test_a.py::test_one\n{LINE}\n",
        [(3, f"{CMD} --durations=1", LINE)],
    ),
    "two runs": (
        f"fix: x\n\n`{CMD}` — {LINE}\n`uv run pytest tests/test_b.py` — 2 passed, 1 skipped in 0.50s\n",
        [(3, CMD, LINE), (4, "uv run pytest tests/test_b.py", "2 passed, 1 skipped in 0.50s")],
    ),
    "a wrapped code span and its line": (
        f'fix: x\n\nThe readers, `uv run pytest tests/test_a.py\n-q -m "not slow"`, read\n{LINE}\n',
        [(3, CMD, LINE)],
    ),
    "uv's flag with a value": (
        f"fix: x\n\n`uv run --with pytest-timeout -q pytest tests/test_a.py` — {LINE}\n",
        [(3, "uv run --with pytest-timeout -q pytest tests/test_a.py", LINE)],
    ),
    "an environment and uv's own flags": (
        f"fix: x\n\n`env TMPDIR=/t uv run --offline --no-sync pytest $T -q` — {LINE}\n",
        [(3, "env TMPDIR=/t uv run --offline --no-sync pytest $T -q", LINE)],
    ),
    "an assignment without env": (
        f"fix: x\n\n`ZCRYPTO_RERUN_SLOW=1 uv run pytest tests/test_a.py` — {LINE}\n",
        [(3, "ZCRYPTO_RERUN_SLOW=1 uv run pytest tests/test_a.py", LINE)],
    ),
    "python -m": (
        f"fix: x\n\n`uv run python -m pytest tests/test_a.py` — {LINE}\n",
        [(3, "uv run python -m pytest tests/test_a.py", LINE)],
    ),
    "a braced placeholder": (f"fix: x\n\n`uv run pytest ${{T}} -q` — {LINE}\n", [(3, "uv run pytest ${T} -q", LINE)]),
    "after and-and": (f"fix: x\n\n`mkdir -p .tmp/p && {CMD}` — {LINE}\n", [(3, f"mkdir -p .tmp/p && {CMD}", LINE)]),
    "after a semicolon": (
        f'fix: x\n\n`[ -n "$T" ] || exit; uv run pytest $T -q` — {LINE}\n',
        [(3, '[ -n "$T" ] || exit; uv run pytest $T -q', LINE)],
    ),
    "after timeout": (f"fix: x\n\n`timeout 600 {CMD}` — {LINE}\n", [(3, f"timeout 600 {CMD}", LINE)]),
    "after a prompt": (f"fix: x\n\n$ {CMD}\n{LINE}\n", [(3, f"$ {CMD}", LINE)]),
    "a fenced command and its line": (f"fix: x\n\n```\n{CMD}\n{LINE}\n```\n", [(4, CMD, LINE)]),
    "a fence opening with another command": (
        f"fix: x\n\nThe runs:\n```bash\nmkdir -p .tmp/p\ncd /w && {CMD}\n{LINE}\n```\n",
        [(6, f"cd /w && {CMD}", LINE)],
    ),
    "a fenced command, its output, then its line": (
        f"fix: x\n\n```\n{CMD} -v\ntests/test_a.py::test_one PASSED\n{LINE}\n```\n",
        [(4, f"{CMD} -v", LINE)],
    ),
    "a bare command, its fenced output, then its line": (
        f"fix: x\n\n{CMD} -v\n```\ntests/test_a.py::test_one PASSED\n{LINE}\n```\n",
        [(3, f"{CMD} -v", LINE)],
    ),
    "a fenced command, then a path-led line after its fence": (
        f"fix: x\n\n```\n{CMD}\n```\ntests/test_a.py reads {LINE}\n",
        [(4, CMD, LINE)],
    ),
    "a fence with a spaced info string": (
        f"fix: x\n\n``` bash\n{CMD}\n{LINE}\n```\nThe record: `3 passed in 0.10s`.\n",
        [(4, CMD, LINE)],
    ),
    "a line opening with a triple-backtick span": (f"fix: x\n\n```{CMD}``` — {LINE}\n", [(3, CMD, LINE)]),
    "a fenced record's span": (f"fix: x\n\n```\nthe record: `{LINE}`\n```\n", [(4, None, LINE)]),
    "a result line before the command": (
        f"fix: x\n\nThe base read 1 failed in 0.20s; {CMD} — {LINE}\n",
        [(3, None, "1 failed in 0.20s"), (3, f"The base read 1 failed in 0.20s; {CMD}", LINE)],
    ),
    "a comment line": (f"fix: x\n\n# `{CMD}` — {LINE}\n", [(3, CMD, LINE)]),
    "no tests ran": (
        "fix: x\n\n`uv run pytest tests/test_none.py` — no tests ran in 0.01s\n",
        [(3, "uv run pytest tests/test_none.py", "no tests ran in 0.01s")],
    ),
    "one test collected": (
        "fix: x\n\n`uv run pytest --co -q tests/test_a.py` — 1 test collected in 0.01s\n",
        [(3, "uv run pytest --co -q tests/test_a.py", "1 test collected in 0.01s")],
    ),
    "none collected, some deselected": (
        "fix: x\n\n`uv run pytest --co -q -k zz` — no tests collected (3 deselected) in 0.01s\n",
        [(3, "uv run pytest --co -q -k zz", "no tests collected (3 deselected) in 0.01s")],
    ),
    "a collection": (
        "fix: x\n\n`uv run pytest --co -q` — 18502/19462 tests collected (960 deselected) in 13.05s\n",
        [(3, "uv run pytest --co -q", "18502/19462 tests collected (960 deselected) in 13.05s")],
    ),
    "a line no command precedes": (f"fix: x\n\ntests/test_a.py {LINE}\n", [(3, None, LINE)]),
    "a long run": (
        f"fix: x\n\n`{CMD}` — 10299 passed, 2 skipped, 130 warnings in 229.08s (0:03:49)\n",
        [(3, CMD, "10299 passed, 2 skipped, 130 warnings in 229.08s (0:03:49)")],
    ),
    "no run named": ("docs: x\n\nThis commit changes no file, so it runs no test.\n", []),
    "a quoted result line": (f"docs: x\n\nIts message read `{LINE}`.\n", []),
    "a mutate-probe line": (f"test: x\n\n{PROBE} -- uv run pytest t.py\n{VERDICT}\n", []),
    "a probe's shell string in a span": (
        f"test: x\n\n`{PROBE} -- bash -c 'touch seed && uv run pytest t.py -q'` → `{VERDICT}`\n",
        [],
    ),
    "a probe's shell string on a bare line": (
        f"test: x\n\n{PROBE} -- bash -c 'touch seed; uv run pytest t.py -q'\n{VERDICT}\n",
        [],
    ),
    "a probe's shell string, then a named run": (
        f"test: x\n\n`{PROBE} -- bash -c 'touch seed && uv run pytest t.py'` → `{VERDICT}`, and `{CMD}` — {LINE}\n",
        [(3, CMD, LINE)],
    ),
    "a run over the probe's own script": (f"test: x\n\n`{OVER_THE_PROBE}` → `{LINE}`\n", [(3, OVER_THE_PROBE, LINE)]),
    "a run after the probe's script is checked, on a bare line": (
        f"test: x\n\nbash -n infra/scripts/mutate-probe.sh && {CMD}\n{LINE}\n",
        [(3, f"bash -n infra/scripts/mutate-probe.sh && {CMD}", LINE)],
    ),
    "a probe's shell string in double quotes": (
        f'test: x\n\n`{PROBE} -- bash -c "touch seed && uv run pytest t.py"` → `{VERDICT}`\n',
        [],
    ),
    "a probe after another command": (
        f"test: x\n\n`cd x && {PROBE} -- bash -c 'touch seed && uv run pytest t.py'` → `{VERDICT}`\n",
        [],
    ),
    "below the scissors": (f"docs: x\n{'# ' + '-' * 24 + ' >8 ' + '-' * 24}\n+`{CMD}` — all pass\n", []),
}


@pytest.mark.parametrize(("message", "line"), REFUSED, ids=[str(n) for n in range(len(REFUSED))])
def test_a_command_with_no_result_line_after_it_in_its_paragraph_is_refused(message: str, line: int):
    _, refusals = guard.read(message)
    assert [n for n, _ in refusals] == [line], refusals
    assert refusals[0][1].endswith("names a run, and no result line follows it in its paragraph"), refusals


@pytest.mark.parametrize(("message", "claims"), READ.values(), ids=READ.keys())
def test_each_named_command_is_read_with_the_result_line_after_it(message: str, claims: list):
    assert guard.read(message) == ([guard.Claim(*c) for c in claims], [])


def _run(summary: str = LINE, *, args: list[str] = ARGS, tree: str = TREE, dir: str = ".", ts: str = "t1") -> dict:
    return {"ts": ts, "tree": tree, "head": "h", "dir": dir, "args": args, "summary": summary}


def _check(logged: list[dict], summary: str = LINE, command: str = CMD) -> list[tuple[int, str]]:
    return guard.check([guard.Claim(3, command, summary)], logged, TREE)


def test_the_last_run_of_the_command_over_the_tree_is_admitted():
    assert _check([_run("1 failed, 4 passed in 1.00s"), _run()]) == []


def test_an_earlier_run_s_line_is_refused_with_the_last_run_s():
    [(line, reason)] = _check([_run(), _run("5 passed in 1.31s", ts="t2")])
    assert line == 3 and reason.endswith("over this tree printed: '5 passed in 1.31s' at t2"), reason


def test_a_line_no_command_precedes_is_admitted_when_a_run_over_the_tree_printed_it():
    claim = guard.Claim(3, None, LINE)
    assert guard.check([claim], [_run(args=["tests/test_z.py"])], TREE) == []
    [(_, reason)] = guard.check([claim], [_run(tree="b" * 40), _run(dir="tests"), _run("5 passed in 9.99s")], TREE)
    assert reason == f"no run over this tree printed '{LINE}'", reason


def test_a_run_over_another_tree_is_refused():
    [(_, reason)] = _check([_run(tree="b" * 40, ts="t0")])
    assert reason == f"no run of `{CMD}` over this tree is logged; its last, at t0, ran over another", reason


def test_a_run_from_a_subdirectory_is_refused_with_its_directory():
    [(_, reason)] = _check([_run(dir="tests")])
    assert reason == f"`{CMD}` ran over this tree only from tests, not the top level", reason


def test_another_command_s_run_is_not_this_command_s():
    [(_, reason)] = _check([_run(args=["tests/test_b.py", "-q", "-m", "not slow"])])
    assert reason == f"no run of `{CMD}` is logged", reason


def test_a_placeholder_stands_for_one_or_more_arguments():
    for command in ("uv run pytest <the 2 files> -q -n 4", "uv run pytest $(cat .tmp/T.txt) -q -n 4"):
        assert _check([_run(args=["tests/a.py", "tests/b.py", "-q", "-n", "4"])], command=command) == [], command
        assert _check([_run(args=["-q", "-n", "4"])], command=command) != [], command


def test_a_run_after_a_probe_s_own_is_the_run_compared():
    assert _check([_run()], command=f"{PROBE} -- bash -c 'touch seed && uv run pytest t.py'; {CMD}") == []


def test_the_words_before_the_launcher_are_not_its_arguments():
    for prefix in ("mkdir -p .tmp/p && ", '[ -n "$T" ] || exit; ', "timeout 600 ", "$ "):
        assert _check([_run()], command=prefix + CMD) == [], prefix


def test_a_shell_tail_is_not_read_as_an_argument():
    assert _check([_run()], command=f"{CMD} 2>&1 | tail -1") == []


# (a message's paragraph, the logged run's arguments)
ENDS = {
    "an arrow": (f"{CMD} -> {LINE}", ARGS),
    "a unicode arrow": (f"{CMD} → {LINE}", ARGS),
    "an aside": (f"{CMD} (the direct readers): {LINE}", ARGS),
    "an aside with an apostrophe": (f"{CMD} (the file's direct reader): {LINE}", ARGS),
    "a dash aside": (f"{CMD} — the direct readers — {LINE}", ARGS),
    "a colon aside": (f"{CMD}: the direct readers, {LINE}", ARGS),
    "a comma aside": (
        f"uv run pytest tests/test_a.py tests/test_b.py, this commit's two readers: {LINE}",
        ["tests/test_a.py", "tests/test_b.py"],
    ),
    "a shell comment": (f"{CMD}    # T: the readers\n{LINE}", ARGS),
    "an unspaced shell tail": (f"uv run pytest tests/test_a.py -q; echo done -> {LINE}", ["tests/test_a.py", "-q"]),
    "a redirect of both streams": (f"uv run pytest tests/test_a.py -q &>out.txt -> {LINE}", ["tests/test_a.py", "-q"]),
    "a subshell": (f"(cd /w && {CMD})\n→ {LINE}", ARGS),
    "quoted parentheses": (
        f"uv run pytest tests/test_a.py -k \"a or (b)\" -m 'not (slow)' -> {LINE}",
        ["tests/test_a.py", "-k", "a or (b)", "-m", "not (slow)"],
    ),
    "an escaped quote": (f'uv run pytest tests/test_a.py -k "a\\"b (c)" -q -> {LINE}', ["tests/test_a.py", "-k", 'a"b (c)', "-q"]),
    "a placeholder holding a shell tail": (f"`uv run pytest $(cat T.txt | sort -u) -q` — {LINE}", ["tests/a.py", "-q"]),
}


@pytest.mark.parametrize(("paragraph", "args"), ENDS.values(), ids=ENDS.keys())
def test_a_command_s_arguments_end_where_its_message_ends_them(paragraph: str, args: list[str]):
    claims, refusals = guard.read(f"fix: x\n\n{paragraph}\n")
    assert refusals == [] and [c.summary for c in claims] == [LINE], (claims, refusals)
    assert guard.check(claims, [_run(args=args)], TREE) == [], claims


def test_an_unclosed_quote_is_refused_by_name():
    [(_, reason)] = _check([_run()], command='uv run pytest -k "a or b')
    assert reason.endswith("does not read as a command: an unclosed quote"), reason


def test_every_outcome_word_pytest_prints_reads_as_a_result_line():
    for word in KNOWN_TYPES:
        for n in (1, 2):
            count, noun = pluralize(n, word)
            assert guard.SUMMARY.fullmatch(f"{count} {noun} in 0.01s"), noun


def test_the_refusal_lists_each_line_in_order_and_ends_with_its_remedy(tmp_path: pathlib.Path, capsys):
    (tmp_path / "MSG").write_text(f"fix: x\n\n`{CMD}` — all pass\n\n`uv run pytest tests/test_b.py`, its line lost\n")
    assert guard.main(["message-result-line.py", str(tmp_path / "MSG")]) == 1
    out = capsys.readouterr().out
    assert out.startswith(
        f"message-result-line: refused\n  - line 3: `{CMD}` names a run, and no result line follows it in its paragraph\n"
        "  - line 5: `uv run pytest tests/test_b.py` names a run, and no result line follows it in its paragraph\n"
        "  a result line is pasted from the run of the command beside it, "
    ), out


def _git(repo: pathlib.Path, *args: str, **env: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env={**os.environ, **env})


@pytest.fixture
def repo(tmp_path: pathlib.Path) -> pathlib.Path:
    """A repository whose commit-msg hook is this script, with this checkout's conftest and one test file."""
    root = tmp_path / "repo"
    (root / "tests").mkdir(parents=True)
    (root / ".gitignore").write_text(".tmp/\n__pycache__/\n")
    (root / "pytest.ini").write_text("[pytest]\n")
    (root / "tests" / "conftest.py").write_text(_CONFTEST.read_text())
    (root / "tests" / "test_a.py").write_text("def test_one():\n    assert True\n")
    _git(root, "init", "-q")
    for key, value in (("user.email", "guard@test"), ("user.name", "guard"), ("commit.gpgsign", "false")):
        _git(root, "config", key, value)
    hook = root / ".git" / "hooks" / "commit-msg"
    hook.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{_SCRIPT}" "$1"\n')
    hook.chmod(0o755)
    return root


def _pytest(repo: pathlib.Path) -> str:
    env = {k: v for k, v in os.environ.items() if k not in _CI}
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/test_a.py"],
        cwd=repo,
        capture_output=True,
        text=True,
        env=env,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout.splitlines()[-1]


def test_a_commit_pasting_its_run_s_line_lands_and_one_typed_or_stale_is_refused(repo: pathlib.Path, tmp_path: pathlib.Path):
    msg = tmp_path / "MSG"
    printed = _pytest(repo)
    _git(repo, "add", ".")
    msg.write_text(f"test: seed\n\n`uv run pytest -q -p no:cacheprovider tests/test_a.py` — 1 passed in 9.99s\n")
    refused = _git(repo, "commit", "-q", "-F", str(msg))
    said = "message-result-line: refused\n  - line 3: '1 passed in 9.99s' is not what the last run of"
    assert refused.returncode != 0 and said in refused.stderr, refused.stdout + refused.stderr
    assert _git(repo, "rev-parse", "-q", "--verify", "HEAD").returncode != 0, "the refused commit landed"
    msg.write_text(f"test: seed\n\n`uv run pytest -q -p no:cacheprovider tests/test_a.py` — {printed}\n")
    landed = _git(repo, "commit", "-q", "-F", str(msg))
    assert landed.returncode == 0, landed.stdout + landed.stderr
    (repo / "tests" / "test_a.py").write_text("def test_one():\n    assert 1\n")
    _git(repo, "add", ".")
    stale = _git(repo, "commit", "-q", "-F", str(msg))
    assert stale.returncode != 0 and "over this tree is logged; its last, at" in stale.stderr, stale.stdout + stale.stderr


def test_a_commit_in_a_linked_worktree_reads_the_log_in_the_common_git_dir(repo: pathlib.Path, tmp_path: pathlib.Path):
    msg = tmp_path / "MSG"
    msg.write_text("test: seed\n\nThe seed names no run.\n")
    _git(repo, "add", ".")
    assert _git(repo, "commit", "-q", "-F", str(msg)).returncode == 0, "the seed did not land"
    wt = tmp_path / "wt"
    assert _git(repo, "worktree", "add", "-q", "--detach", str(wt), "HEAD").returncode == 0, "no linked worktree"
    printed = _pytest(repo)
    msg.write_text("test: x\n\n`uv run pytest -q -p no:cacheprovider tests/test_a.py` — 1 passed in 9.99s\n")
    typed = _git(wt, "commit", "-q", "--allow-empty", "-F", str(msg))
    assert typed.returncode != 0 and "is not what the last run of" in typed.stderr, typed.stdout + typed.stderr
    msg.write_text(f"test: x\n\n`uv run pytest -q -p no:cacheprovider tests/test_a.py` — {printed}\n")
    landed = _git(wt, "commit", "-q", "--allow-empty", "-F", str(msg))
    assert landed.returncode == 0, landed.stdout + landed.stderr


def test_a_message_naming_no_run_lands_without_a_log(repo: pathlib.Path, tmp_path: pathlib.Path):
    (tmp_path / "MSG").write_text("docs: x\n\nThis commit changes no file, so it runs no test.\n")
    landed = _git(repo, "commit", "-q", "--allow-empty", "-F", str(tmp_path / "MSG"))
    assert landed.returncode == 0 and landed.stdout == "", landed.stdout + landed.stderr
    bare = subprocess.run([sys.executable, str(_SCRIPT), str(tmp_path / "MSG")], cwd=tmp_path, capture_output=True, text=True)
    assert bare.returncode == 0 and bare.stdout == bare.stderr == "", "outside a repository, a message naming no run read git"


def test_a_log_line_that_does_not_parse_is_skipped(tmp_path: pathlib.Path):
    log = tmp_path / guard.RUN_LOG
    log.write_text("not json\n" + json.dumps(_run()) + "\n" + json.dumps({"args": "x"}) + '\n{"tree": "a')
    assert guard.runs(log) == [_run()]


def test_the_script_names_a_message_it_cannot_read_and_exits_2(tmp_path: pathlib.Path):
    proc = subprocess.run([sys.executable, str(_SCRIPT), "missing"], cwd=tmp_path, capture_output=True, text=True)
    assert proc.returncode == 2 and "cannot read" in proc.stderr and "Traceback" not in proc.stderr
    proc = subprocess.run([sys.executable, str(_SCRIPT)], cwd=tmp_path, capture_output=True, text=True)
    assert proc.returncode == 2 and proc.stderr.startswith("usage:")


def test_a_run_log_it_cannot_read_is_named_and_exits_2(repo: pathlib.Path, tmp_path: pathlib.Path):
    log = repo / ".git" / guard.RUN_LOG
    log.write_text(json.dumps(_run()) + "\n")
    log.chmod(0)
    (tmp_path / "MSG").write_text(f"test: x\n\n`{CMD}` — {LINE}\n")
    proc = subprocess.run([sys.executable, str(_SCRIPT), str(tmp_path / "MSG")], cwd=repo, capture_output=True, text=True)
    assert proc.returncode == 2 and "cannot read the run log " in proc.stderr, proc.stdout + proc.stderr
    assert "Permission denied" in proc.stderr and "Traceback" not in proc.stderr, proc.stderr


def test_a_tree_git_cannot_write_is_named_and_exits_2(tmp_path: pathlib.Path):
    (tmp_path / "MSG").write_text(f"test: x\n\n`{CMD}` — {LINE}\n")
    proc = subprocess.run([sys.executable, str(_SCRIPT), str(tmp_path / "MSG")], cwd=tmp_path, capture_output=True, text=True)
    assert proc.returncode == 2 and "cannot read the tree being committed" in proc.stderr, proc.stdout + proc.stderr
    assert "not a git repository" in proc.stderr and "Traceback" not in proc.stderr, proc.stderr


def test_the_hook_is_wired_at_the_commit_msg_stage_beside_message_stamps():
    config = yaml.safe_load((_ROOT / ".pre-commit-config.yaml").read_text())
    ids = [h["id"] for repo in config["repos"] if repo["repo"] == "local" for h in repo["hooks"]]
    [hook] = [h for repo in config["repos"] if repo["repo"] == "local" for h in repo["hooks"] if h["id"] == "message-result-line"]
    assert hook["stages"] == ["commit-msg"] and hook["always_run"] is True
    assert hook["entry"] == "uv run python infra/scripts/message-result-line.py"
    assert ids.index("message-result-line") == ids.index("message-stamps") + 1
