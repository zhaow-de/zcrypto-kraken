# A commit message's pytest result line is checked against a logged run over the tree being committed Implementation Plan
> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
**Goal:** Every pytest run of this repository's tests, less the runs the spec's *Sessions and processes* says log nothing, appends the summary line it printed, with the tree it ran over and its arguments, to a log in the common git dir; a commit-msg hook, `message-result-line`, beside `message-stamps`, refuses a named `uv run pytest` command with no result line after it in its paragraph and a result line the last logged run of that command from the top level over the tree being committed did not print.
**Architecture:** `tests/conftest.py`'s `pytest_terminal_summary` wraps the reporter's `summary_stats` for its one call and hands the line it prints to `_log_run`, which takes the working tree's tree id through a copy of the index, as `pytest_configure` took it at the run's start, and appends one JSON line under a `flock` when the two agree (spec D1–D3); `infra/scripts/message-result-line.py` reads the message paragraph by paragraph, pairs each named command with the result line after it, and compares each pair with the log against `git write-tree` (spec D4–D6); `CLAUDE.md`'s bullet drops the clause the hook now makes (spec D7), and `.claude/workflows/pre-review.js`'s CLAIMS step names the hook (spec D10).
**Tech Stack:** Python 3.14, pytest 9.2.0, pytest-xdist 3.8.0, git 2.47, pre-commit, `infra/scripts/mutate-probe.sh`.
**Spec:** `docs/specs/00169-commit-result-line-design.md`
**Tier** — `uv run python infra/scripts/tier.py --paths tests/conftest.py tests/test_conftest_run_log.py infra/scripts/message-result-line.py tests/test_message_result_line.py .pre-commit-config.yaml CLAUDE.md .claude/workflows/pre-review.js`, run at `b9d180228`:
```
tier: full
full CLAUDE.md — under CLAUDE.md, read as a non-prose change
full .claude/workflows/pre-review.js — under .claude/, read as a non-prose change
```
**Where the figures were measured.** Every figure below was measured with this file's fences applied, by a script that reads them from it, to a detached scratch worktree at `8a086e785` under the branch worktree's `.tmp/fixer-review/` (never pushed, removed before this plan's commit), each left fence of a replacement matching once where its step places it, each task's command run with that tree's own `uv run` outside `CI` and `GITHUB_ACTIONS`, as the order of a commit runs it, and each task committed there through the commit-msg hooks by the message form below: Task 1's run read `280 passed in 22.86s`, Task 2's `1337 passed in 6.82s`, Task 3's `3231 passed in 40.00s` and Task 4's `32 passed in 1.06s`, each logged with the tree its commit then recorded, and `message-result-line` admitted the commits of Tasks 2-4 and Task 2's verdicts; every `grep -c` row printed `1` on its task's committed tree; each of the fifty-four arms printed `mutate-probe: KILLED (control proven, tree restored byte-identically)`; and the four tasks left the tree `6d8fec994169ca6dab2d0a1df457c208ff13f545`. A run's duration is the implementer's own; the counts are what each Expected line holds.
## Global Constraints
- The spec, `docs/specs/00169-commit-result-line-design.md`, is the authority; where it is silent this plan rules, in *Rulings where the spec is silent*.
- The worktree is `/home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/iter-216` (branch `feat/iter-216-commit-result-line`); every command runs with it as the working directory, and git takes `-C` that path. The main checkout is live.
- No task converges, builds an image, pushes, pulls or calls an endpoint; no task runs `infra/scripts/grafana-push.sh`, `infra/scripts/grafana-query.py`, `infra/scripts/host-run.sh`, `infra/ansible/scripts/converge.sh` or `tests/test_grafana_push_sh.py`. Task 3 alone touches `CLAUDE.md`, and Task 4 alone touches `.claude/`.
- Before Task 1's first command, `mkdir -p .tmp/implementer .local/commit-result-line`, its own call: every pytest run takes `--basetemp=.tmp/implementer/pt`.
- **The order of a commit, from Task 1 on:** write the task's files; `git -C <the worktree> add <every file the task creates>`, its own call, so the gate reads them; the gate, `uv run pre-commit run -a`, re-run until clean, its rewrites staged; the task's test command, its own call, exactly as the task gives it, from the worktree's top level; `git -C <the worktree> add <every path the commit changes>`, its own call; then the commit, its own call, through `git -C <the worktree> commit -F - <<'EOF'`. Nothing in the worktree changes between the test run and the commit, and the worktree holds no untracked file the commit leaves out: from Task 2's commit on, `message-result-line` refuses a line no run over the committed tree printed, and a run before the gate's rewrite is over another tree.
- **A message** says what changed, then names the test command on one line, exactly as it was run, in a code span, followed in the same paragraph by the result line it printed, pasted: `` `<the command>` — <its result line> ``. A command named but not run in that commit is written without its `uv run` launcher. Every message ends with `Co-Authored-By: Claude <actual executing model> <noreply@anthropic.com>`, the implementer's own model in place of the placeholder, and `Claude-Session: https://claude.ai/code/session_018eFiE9ZzjweN7A4N9yBCTV`. One state-changing git command per Bash call; never an amend, `--no-verify` or `git stash`.
- **Probes** (the tier is `full`): each arm a task lists runs as its own call on that task's committed tree, through `infra/scripts/mutate-probe.sh`, exactly as the task's fence gives it. Before each arm, its own call, the pattern's count reads `1`: the `grep -c` line the arm's row gives. `: > .local/commit-result-line/probes-task-<N>.txt` before a task's arms; after each arm, its own call, `cat >> .local/commit-result-line/probes-task-<N>.txt <<'EOF'` appends three lines, pasted: the arm's id, its command as the fence gives it, and `printed: ` with the script's last line. A task's verdicts ride an empty commit through `git -C <the worktree> commit --allow-empty -F - <<'EOF'`, the subject the task names, its body the probes file pasted whole, then the trailers; it names its probe commands inside `infra/scripts/mutate-probe.sh` lines, which `message-result-line` does not read as a named command, the verdicts being its result.
- A comment or docstring stays only where a reader would act differently without it, and is correct. No string literal under `infra/scripts/` carries `spec <NNNNN>`, `D<N>`, `T<NNNN>`, `iter-<N>`, `Phase <N>` or `WP<N>` (`tests/test_internal_terms_not_operator_visible.py`); the fences below carry none.
## Rulings where the spec is silent
- **Two test files, one per guard:** `tests/test_conftest_run_log.py` drives the writer through a scratch repository holding a copy of the conftest, as `tests/test_slow_ledger.py` does; `tests/test_message_result_line.py` drives the hook, its end-to-end case running the copied conftest and the script together.
- **A scratch run strips `CI` and `GITHUB_ACTIONS`** from its environment, so the writer's cases hold on the CI runner too.
- **The constants are written more than once:** the log's name as `RUN_LOG` in the conftest and in the script and as `LOG` in `tests/test_conftest_run_log.py`, the cap as `RUN_LOG_CAP` in the conftest and as `CAP` in that test, as `message-stamps.py` copies memo-guard's pattern: a script loaded by path imports nothing from `tests/`. The end-to-end case fails if the conftest's and the script's names part, and the writer's cases fail if the test's `LOG` and the conftest's `RUN_LOG` do.
- **The hook sits directly after `message-stamps`** in `.pre-commit-config.yaml`, with a comment naming its writer; the wiring case pins the order.
- **What a task writes is in the task, verbatim.** Nothing is written from a description.
## File structure
- Modify `tests/conftest.py`: five imports; `RUN_LOG`, `RUN_LOG_CAP`, `_ANSI`, `_RUN_START`, `_working_tree`, `_run_tree`, `pytest_configure`, `_log_run`, `_tee_summary` above `pytest_terminal_summary`; two lines at its head.
- Create `tests/test_conftest_run_log.py`, `infra/scripts/message-result-line.py`, `tests/test_message_result_line.py`.
- Modify `.pre-commit-config.yaml`: the `message-result-line` hook. Modify `CLAUDE.md`: one clause out. Modify `.claude/workflows/pre-review.js`: one sentence of its CLAIMS step.
## Review Focus
1. The writer changes no run: `test_the_log_changes_no_run_s_output_or_exit_code_and_its_failure_is_silent` holds `--noconftest`, a logging run, a run whose log cannot be written and a run git fails at the start of (an untracked file it cannot read) equal in exit code, stdout less durations and stderr; arms W2 and W12 drop the wrapper's suppression and the start's, and the case fails.
2. The tree is the working tree's, in the common dir, once per run, and only a run whose tree held still and whose conftest's checkout is the top level: `test_the_logged_tree_is_the_working_tree_untracked_files_and_all`, `test_a_run_in_a_detached_worktree_logs_to_the_common_git_dir`, `test_an_xdist_run_logs_the_controller_s_summary_once`, `test_a_run_whose_tree_changes_while_it_runs_logs_nothing`, `test_a_copy_in_a_tree_that_is_no_repository_logs_nothing`.
3. The hook compares the last run of the named command, from the top level, over the committed tree, and nothing looser: `test_an_earlier_run_s_line_is_refused_with_the_last_run_s`, `test_a_run_over_another_tree_is_refused`, `test_a_run_from_a_subdirectory_is_refused_with_its_directory`, `test_another_command_s_run_is_not_this_command_s`, and the end-to-end `test_a_commit_pasting_its_run_s_line_lands_and_one_typed_or_stale_is_refused`.
4. The reading: `REFUSED` and `READ` are the enumeration of the message forms the hook knows, and `ENDS` of where a command's arguments end before its result line (spec D4); a form a reader finds outside them is a row.
---
### Task 1: The conftest logs each run's summary line over the tree it ran over (spec D1–D3)
**Files:**
- Modify: `tests/conftest.py`
- Test: `tests/test_conftest_run_log.py` (create)
**Interfaces:**
- Produces: `<git-common-dir>/zcrypto-pytest-runs.jsonl`, one JSON line per logged run with the keys `ts`, `tree`, `head`, `dir`, `args`, `summary`, which Task 2's script reads.
- [ ] **Step 1: Write the cases.** Create `tests/test_conftest_run_log.py`:
```python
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
```
- [ ] **Step 2: The imports.** In `tests/conftest.py`, the lines
```python
import logging
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
```
read:
```python
import contextlib
import fcntl
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
```
- [ ] **Step 3: The writer.** In `tests/conftest.py`, the lines
```python
def pytest_terminal_summary(terminalreporter, config):
    if count := config.stash.get(_SLOW_DESELECTED, 0):
```
read:
```python
# The run log under the common git dir, one line per run `_log_run` logs; `infra/scripts/message-result-line.py` reads it
# by this name.
RUN_LOG = "zcrypto-pytest-runs.jsonl"
RUN_LOG_CAP = 2 * 1024 * 1024
_ANSI = re.compile(r"\x1b\[[0-9;]*m")
_RUN_START = pytest.StashKey[tuple[str, str, str] | None]()


def _working_tree(top: str, index: str) -> str:
    """The tree `git add -A` would stage, built in a copy of the index so the real one is untouched."""
    with tempfile.TemporaryDirectory(dir=TMP_ROOT) as scratch:
        copy = Path(scratch) / "index"
        if Path(index).is_file():
            shutil.copy2(index, copy)
        env = {**os.environ, "GIT_INDEX_FILE": str(copy)}
        subprocess.run(["git", "-C", top, "add", "-A"], env=env, check=True, capture_output=True)
        return subprocess.run(["git", "-C", top, "write-tree"], env=env, check=True, capture_output=True, text=True).stdout.strip()


def _run_tree() -> tuple[str, str, str] | None:
    """The working tree's tree id, the top level and the common git dir; None under CI, outside a repository, and where
    this file's checkout is not the top level, as a copy in a scratch tree that is no repository finds the enclosing one."""
    if "CI" in os.environ or "GITHUB_ACTIONS" in os.environ:
        return None
    paths = _git("rev-parse", "--path-format=absolute", "--show-toplevel", "--git-common-dir", "--git-path", "index")
    if paths.returncode != 0:
        return None
    top, common, index = paths.stdout.splitlines()[:3]
    if Path(top).resolve() != TMP_ROOT.parent.resolve():
        return None
    return _working_tree(top, index), top, common


def pytest_configure(config):
    # A run is logged only over the tree it started over, so a file changed while it runs is in no entry; an xdist
    # worker's summary is printed nowhere, so a worker takes no start and logs nothing.
    with contextlib.suppress(Exception):
        config.stash[_RUN_START] = None if hasattr(config, "workerinput") else _run_tree()


def _log_run(config: pytest.Config, summary: str) -> None:
    start = config.stash.get(_RUN_START, None)
    if not summary or start is None or _run_tree() != start:
        return
    tree, top, common = start
    entry = {
        "ts": datetime.now(UTC).isoformat(timespec="seconds"),
        "tree": tree,
        "head": _git("rev-parse", "--verify", "-q", "HEAD").stdout.strip(),
        "dir": os.path.relpath(Path(config.invocation_params.dir).resolve(), Path(top).resolve()),
        "args": list(config.invocation_params.args),
        "summary": summary,
    }
    log = Path(common) / RUN_LOG
    with (Path(common) / "zcrypto-pytest-runs.flock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with log.open("a") as f:
            f.write(json.dumps(entry) + "\n")
        if log.stat().st_size > RUN_LOG_CAP:
            kept = log.read_bytes()[-(RUN_LOG_CAP // 2) :]
            fresh = log.with_name(RUN_LOG + ".new")
            fresh.write_bytes(kept[kept.index(b"\n") + 1 :])
            os.replace(fresh, log)


def _tee_summary(reporter: pytest.TerminalReporter, config: pytest.Config) -> None:
    """The summary line the reporter prints next also goes to `_log_run`, whose failure the run never sees."""
    summary_stats, write_sep, write_line = reporter.summary_stats, reporter.write_sep, reporter.write_line
    printed: list[str] = []

    def tee_sep(sep, title=None, *args, **kwargs):
        printed.append(title or "")
        return write_sep(sep, title, *args, **kwargs)

    def tee_line(line, *args, **kwargs):
        printed.append(str(line))
        return write_line(line, *args, **kwargs)

    def tee() -> None:
        reporter.write_sep, reporter.write_line = tee_sep, tee_line
        try:
            summary_stats()
        finally:
            reporter.write_sep, reporter.write_line = write_sep, write_line
        with contextlib.suppress(Exception):
            if printed:
                _log_run(config, _ANSI.sub("", printed[-1]).strip())

    reporter.summary_stats = tee


def pytest_terminal_summary(terminalreporter, config):
    with contextlib.suppress(Exception):
        _tee_summary(terminalreporter, config)
    if count := config.stash.get(_SLOW_DESELECTED, 0):
```
- [ ] **Step 4: The gate**, then the run, its own call:
```bash
uv run pytest tests/test_conftest_run_log.py tests/test_ci_suite_scope.py tests/test_conftest_sealed_tmp.py tests/test_empty_k_guard.py tests/test_engine_metrics.py tests/test_memo_guard.py tests/test_retired_subjects.py tests/test_slow_ledger.py tests/test_trial_attempts.py tests/test_valkey_compat_probe.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 4
```
Expected: `280 passed`.
- [ ] **Step 5: Commit** `test(conftest): each pytest run logs the summary line it printed with the tree it ran over`, its body what changed and Step 4's command and result line by the message form above.
- [ ] **Step 6: Probe** each arm on the committed tree, its count first; every case of `tests/test_conftest_run_log.py` has an arm. The control deletes the conftest, which every case reads through its copy. Each arm's pytest runs under `env CI=1 GITHUB_ACTIONS=1`, so the mutated conftest it loads writes no log; every case strips both for the runs it starts.
| Arm | Count, its own call | Case |
|---|---|---|
| W1 | `grep -c -F -- 'None if hasattr(config, "workerinput") else _run_tree()' tests/conftest.py` | `xdist` |
| W2 | `grep -c -x -F -- '        with contextlib.suppress(Exception):' tests/conftest.py` | `changes_no_run` |
| W3 | `grep -c -x -F -- '    return _working_tree(top, index), top, common' tests/conftest.py` | `untracked_files_and_all` |
| W4 | `grep -c -F -- '"--git-common-dir", "--git-path", "index")' tests/conftest.py` | `detached_worktree` |
| W5 | `grep -c -x -F -- '    if "CI" in os.environ or "GITHUB_ACTIONS" in os.environ:' tests/conftest.py` | `under_ci` |
| W6 | `grep -c -x -F -- '        if log.stat().st_size > RUN_LOG_CAP:' tests/conftest.py` | `past_its_cap` |
| W7 | `grep -c -F -- 'start is None or _run_tree() != start' tests/conftest.py` | `changes_while_it_runs` |
| W8 | `grep -c -x -F -- '    if Path(top).resolve() != TMP_ROOT.parent.resolve():' tests/conftest.py` | `no_repository` |
| W9 | `grep -c -x -F -- '    if "CI" in os.environ or "GITHUB_ACTIONS" in os.environ:' tests/conftest.py` | `under_ci` |
| W10 | `grep -c -F -- '_log_run(config, _ANSI.sub("", printed[-1]).strip())' tests/conftest.py` | `summary_it_printed` |
| W11 | `grep -c -F -- '"dir": os.path.relpath(Path(config.invocation_params.dir).resolve(), Path(top).resolve()),' tests/conftest.py` | `from_a_subdirectory` |
| W12 | `grep -c -F -- 'with contextlib.suppress(Exception):' <(sed -n '/^def pytest_configure/,/^$/p' tests/conftest.py)` | `changes_no_run` |
```bash
infra/scripts/mutate-probe.sh --file tests/conftest.py --control '1,$d' --mutation 's/None if hasattr(config, "workerinput") else _run_tree()/_run_tree()/' -- env CI=1 GITHUB_ACTIONS=1 uv run pytest tests/test_conftest_run_log.py -k xdist -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file tests/conftest.py --control '1,$d' --mutation 's/^        with contextlib.suppress(Exception):$/        with contextlib.suppress(ValueError):/' -- env CI=1 GITHUB_ACTIONS=1 uv run pytest tests/test_conftest_run_log.py -k changes_no_run -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file tests/conftest.py --control '1,$d' --mutation 's/^    return _working_tree(top, index), top, common$/    return _git("rev-parse", "HEAD^{tree}").stdout.strip(), top, common/' -- env CI=1 GITHUB_ACTIONS=1 uv run pytest tests/test_conftest_run_log.py -k untracked_files_and_all -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file tests/conftest.py --control '1,$d' --mutation 's/"--git-common-dir", "--git-path", "index")/"--git-dir", "--git-path", "index")/' -- env CI=1 GITHUB_ACTIONS=1 uv run pytest tests/test_conftest_run_log.py -k detached_worktree -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file tests/conftest.py --control '1,$d' --mutation 's/^    if "CI" in os.environ or "GITHUB_ACTIONS" in os.environ:$/    if "GITHUB_ACTIONS" in os.environ:/' -- env CI=1 GITHUB_ACTIONS=1 uv run pytest tests/test_conftest_run_log.py -k under_ci -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file tests/conftest.py --control '1,$d' --mutation 's/^        if log.stat().st_size > RUN_LOG_CAP:$/        if False:/' -- env CI=1 GITHUB_ACTIONS=1 uv run pytest tests/test_conftest_run_log.py -k past_its_cap -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file tests/conftest.py --control '1,$d' --mutation 's/start is None or _run_tree() != start/start is None/' -- env CI=1 GITHUB_ACTIONS=1 uv run pytest tests/test_conftest_run_log.py -k changes_while_it_runs -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file tests/conftest.py --control '1,$d' --mutation 's/^    if Path(top).resolve() != TMP_ROOT.parent.resolve():$/    if False:/' -- env CI=1 GITHUB_ACTIONS=1 uv run pytest tests/test_conftest_run_log.py -k no_repository -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file tests/conftest.py --control '1,$d' --mutation 's/^    if "CI" in os.environ or "GITHUB_ACTIONS" in os.environ:$/    if "CI" in os.environ:/' -- env CI=1 GITHUB_ACTIONS=1 uv run pytest tests/test_conftest_run_log.py -k under_ci -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file tests/conftest.py --control '1,$d' --mutation 's/_log_run(config, _ANSI.sub("", printed\[-1\]).strip())/_log_run(config, printed[-1])/' -- env CI=1 GITHUB_ACTIONS=1 uv run pytest tests/test_conftest_run_log.py -k summary_it_printed -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file tests/conftest.py --control '1,$d' --mutation 's/"dir": os.path.relpath(Path(config.invocation_params.dir).resolve(), Path(top).resolve()),/"dir": ".",/' -- env CI=1 GITHUB_ACTIONS=1 uv run pytest tests/test_conftest_run_log.py -k from_a_subdirectory -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file tests/conftest.py --control '1,$d' --mutation '/^def pytest_configure/,/^$/s/with contextlib.suppress(Exception):/if True:/' -- env CI=1 GITHUB_ACTIONS=1 uv run pytest tests/test_conftest_run_log.py -k changes_no_run -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Expected: each arm's last line `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 7: Commit the verdicts** `test(conftest): the run log's twelve probe arms, through infra/scripts/mutate-probe.sh`, by the Probes constraint.
### Task 2: The commit-msg hook reads a message's result lines against the log (spec D4–D6)
**Files:**
- Create: `infra/scripts/message-result-line.py`
- Modify: `.pre-commit-config.yaml`
- Test: `tests/test_message_result_line.py` (create)
**Interfaces:**
- Consumes: Task 1's log and its keys.
- Produces: the commit-msg hook `message-result-line`; from this task's own commit on, every commit in the worktree passes through it.
- [ ] **Step 1: Write the cases.** Create `tests/test_message_result_line.py`:
```python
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

# (message, the line of its one refusal): a command with no result line after it in its paragraph
REFUSED = [
    (f"fix: x\n\n`{CMD}` — all pass\n", 3),
    (f"fix: x\n\n`{CMD}`\n\nThe cases pass, {LINE}.\n", 3),
    (f"fix: x\n\n{CMD}\n10299 passed\n", 3),
    (f"fix: x\n\n`{CMD}` and `uv run pytest tests/test_b.py` — {LINE}\n", 3),
    (f"docs: x\n\nThe probe is\n`{CMD}`,\nits verdict below.\n", 4),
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
    "a mutate-probe line": (
        "test: x\n\ninfra/scripts/mutate-probe.sh --file f --control 'c' --mutation 'm' -- uv run pytest t.py\n"
        "mutate-probe: KILLED (control proven, tree restored byte-identically)\n",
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


def test_the_words_before_the_launcher_are_not_its_arguments():
    for prefix in ("mkdir -p .tmp/p && ", '[ -n "$T" ] || exit; ', "timeout 600 ", "$ "):
        assert _check([_run()], command=prefix + CMD) == [], prefix


def test_a_shell_tail_is_not_read_as_an_argument():
    assert _check([_run()], command=f"{CMD} 2>&1 | tail -1") == []


# (a message's paragraph, the logged run's arguments): where a command's arguments end before its result line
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
```
- [ ] **Step 2: The script.** Create `infra/scripts/message-result-line.py`:
```python
"""The commit-msg guard over a message's pytest result lines. A command the message names -- a code span, or a whole
line, a fenced block's lines among them, in which `uv run pytest` opens or follows a prompt's `$ `, a `&&`, a `;` or a
`timeout <N>` -- is followed in its paragraph by its result line, and that line is the summary the last logged run of
that command printed from the checkout's top level over the tree being committed (`git write-tree`); a result line no
command precedes is one some run from the top level over that tree printed, or a quotation in a code span outside a
fence. The log is RUN_LOG under the common git dir, the name `tests/conftest.py` writes. A `<...>`, a `$NAME` or a
`$(...)` in the command stands for one or more of the run's arguments, which end at ARGS_END; the words before `uv run`
are not compared. Below git's scissors line is the diff `commit -v` appends."""

from __future__ import annotations

import json
import pathlib
import re
import shlex
import subprocess
import sys
from typing import NamedTuple

SCISSORS = "# ------------------------ >8 ------------------------"
FENCE = re.compile(r"\s*`{3,}[^`]*")
RUN_LOG = "zcrypto-pytest-runs.jsonl"
SPAN = re.compile(r"`([^`\n]*)`")
COMMAND = re.compile(
    r"(?:^(?:\$\s+)?|&&\s*|;\s*)(?:timeout \S+\s+)?"
    r"(?:env )?(?:[A-Z_][A-Z0-9_]*=\S*\s+)*uv run (?:-{1,2}[a-z][a-z-]*(?:[ =][^\s-]\S*)?\s+)*(?:python -m )?pytest(?=\s|$)"
)
# pytest's outcome words, `_pytest.terminal.KNOWN_TYPES` pluralized, which tests/test_message_result_line.py holds to it;
# and its duration.
_OUTCOME = r"(?:failed|passed|skipped|deselected|xfailed|xpassed|warnings?|errors?|subtests (?:passed|failed|skipped))"
_COLLECTED = r"(?:\d+(?:/\d+)? tests?|no tests) collected(?: \(\d+ deselected\))?"
SUMMARY = re.compile(rf"(?:\d+ {_OUTCOME}(?:, \d+ {_OUTCOME})*|no tests ran|{_COLLECTED}) in \d+\.\d\ds(?: \(\d+:\d\d:\d\d\))?")
PLACEHOLDER = re.compile(r"<[^<>\n]*>|\$\{?[A-Za-z_][A-Za-z0-9_]*\}?|\$\([^()\n]*\)")
# Where a command's arguments end: a shell tail (`|`, `||`, `&&`, `;`, a redirect, spaced or not; a comment; a subshell's
# `)`), or the arrow, aside, dash, colon or comma a message puts before its result line; a quoted word is skipped.
ARGS_END = re.compile(r"""("(?:[^"\\]|\\.)*"|'[^']*')|(?:\|\|?|&&|;|[&\d]?>)|\)|\s(?:#|->|→|\()|\s[—–]|:\s|,\s""")
HOLE = "\0"
CONTINUES = re.compile(r"\s*(?:-[-\w]|[\w.]*/)")


class Claim(NamedTuple):
    line: int
    command: str | None
    summary: str


def read(raw: str) -> tuple[list[Claim], list[tuple[int, str]]]:
    """Each named command with the result line after it in its paragraph, a result line no command precedes there
    (`command` None) unless it sits in a code span, and a refusal for a command with no result line. A paragraph is
    read as one line, so a wrapped code span holds."""
    claims: list[Claim] = []
    refusals: list[tuple[int, str]] = []
    paragraphs: list[list[tuple[int, str, bool]]] = [[]]
    fenced = False
    for number, line in enumerate(raw.split("\n"), 1):
        if line.startswith(SCISSORS):
            break
        if FENCE.fullmatch(line):
            fenced = not fenced
        elif line.strip():
            paragraphs[-1].append((number, line.replace("`", " ") if fenced else line, fenced))
        elif paragraphs[-1]:
            paragraphs.append([])
    for paragraph in filter(None, paragraphs):
        starts, text = [], ""
        for number, line, _ in paragraph:
            starts.append((len(text), number, len(line)))
            text += line + " "
        quoted = SPAN.sub(lambda m: " " * len(m.group()), text)
        events = [(m.start(), "command", m.group(1).strip()) for m in SPAN.finditer(text) if COMMAND.search(m.group(1).strip())]
        launchers = []
        for (start, _, length), (_, _, in_fence) in zip(starts, paragraph):
            whole = quoted[start : start + length]
            if launcher := COMMAND.search(whole.strip()):
                lead = start + len(whole) - len(whole.lstrip())
                launchers.append((lead, lead + launcher.start(), lead + launcher.end(), start + length if in_fence else None))
        # A whole line's command reads on to its result line: inside a fence its line ends it; outside one, the next
        # command, the next fenced line or the next line that does not open with a flag or a path (CONTINUES), its
        # wrapped arguments, does.
        bounds = [at for _, at, _, _ in launchers] + [at for at, _, _ in events] + [len(text)]
        bounds += [start for (start, _, _), (_, line, in_fence) in zip(starts, paragraph) if in_fence or not CONTINUES.match(line)]
        for lead, at, end, own in launchers:
            stop = own or min(b for b in bounds if b > at)
            cut = SUMMARY.search(text, end, stop)
            events.append((at, "command", quoted[lead : cut.start() if cut else stop].rstrip(" :—–-")))
        spans = [m.span() for m in SPAN.finditer(text)]
        for m in SUMMARY.finditer(text):
            inside = any(a < m.start() and m.end() < b for a, b in spans)
            events.append((m.start(), "quoted" if inside else "summary", m.group()))
        pending: tuple[int, str] | None = None
        for offset, kind, found in sorted(events):
            number = max(n for s, n, _ in starts if s <= offset)
            if kind == "command":
                if pending:
                    refusals.append(_unanswered(*pending))
                pending = (number, found)
            elif pending:
                claims.append(Claim(pending[0], pending[1], found))
                pending = None
            elif kind == "summary":
                claims.append(Claim(number, None, found))
        if pending:
            refusals.append(_unanswered(*pending))
    return claims, refusals


def _unanswered(line: int, command: str) -> tuple[int, str]:
    return line, f"`{command}` names a run, and no result line follows it in its paragraph"


def _pattern(command: str) -> list[str]:
    args = command[COMMAND.search(command).end() :]
    words = PLACEHOLDER.sub(HOLE, args)
    end = next((m.start() for m in ARGS_END.finditer(words) if not m.group(1)), len(words))
    return shlex.split(words[:end])


def _fits(pattern: list[str], args: list[str]) -> bool:
    if not pattern:
        return not args
    head, rest = pattern[0], pattern[1:]
    if head == HOLE:
        return any(_fits(rest, args[n:]) for n in range(1, len(args) + 1))
    word = re.compile(".+".join(map(re.escape, head.split(HOLE))))
    return bool(args) and word.fullmatch(args[0]) is not None and _fits(rest, args[1:])


def runs(log: pathlib.Path) -> list[dict]:
    """The log's entries in the order they were written; a line that does not parse is skipped."""
    found = []
    for line in log.read_text(errors="replace").splitlines() if log.is_file() else []:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and isinstance(entry.get("args"), list) and all(isinstance(a, str) for a in entry["args"]):
            found.append(entry)
    return found


def check(claims: list[Claim], logged: list[dict], tree: str) -> list[tuple[int, str]]:
    refusals: list[tuple[int, str]] = []
    for claim in claims:
        if claim.command is None:
            if not any(run.get("tree") == tree and run.get("dir") == "." and run.get("summary") == claim.summary for run in logged):
                refusals.append((claim.line, f"no run over this tree printed '{claim.summary}'"))
            continue
        try:
            pattern = _pattern(claim.command)
        except ValueError:
            refusals.append((claim.line, f"`{claim.command}` does not read as a command: an unclosed quote"))
            continue
        own = [run for run in logged if _fits(pattern, run["args"])]
        here = [run for run in own if run.get("tree") == tree and run.get("dir") == "."]
        if here and here[-1].get("summary") == claim.summary:
            continue
        if here:
            last = here[-1]
            said = f"'{last.get('summary')}' at {last.get('ts')}"
            refusals.append(
                (claim.line, f"'{claim.summary}' is not what the last run of `{claim.command}` over this tree printed: {said}")
            )
        elif any(run.get("tree") == tree for run in own):
            away = sorted({str(run.get("dir")) for run in own if run.get("tree") == tree})
            refusals.append((claim.line, f"`{claim.command}` ran over this tree only from {', '.join(away)}, not the top level"))
        elif own:
            refusals.append(
                (
                    claim.line,
                    f"no run of `{claim.command}` over this tree is logged; its last, at {own[-1].get('ts')}, ran over another",
                )
            )
        else:
            refusals.append((claim.line, f"no run of `{claim.command}` is logged"))
    return refusals


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout.strip()


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: message-result-line.py <commit-message-file>", file=sys.stderr)
        return 2
    try:
        raw = pathlib.Path(argv[1]).read_bytes().decode("utf-8", errors="replace")
    except OSError as exc:
        print(f"message-result-line: cannot read {argv[1]}: {exc.strerror or exc}", file=sys.stderr)
        return 2
    claims, refusals = read(raw)
    if claims:
        try:
            tree = _git("write-tree")
            log = pathlib.Path(_git("rev-parse", "--path-format=absolute", "--git-common-dir")) / RUN_LOG
        except (OSError, subprocess.CalledProcessError) as exc:
            said = str(getattr(exc, "stderr", None) or exc).strip()
            print(f"message-result-line: cannot read the tree being committed: {said}", file=sys.stderr)
            return 2
        try:
            logged = runs(log)
        except OSError as exc:
            print(f"message-result-line: cannot read the run log {log}: {exc.strerror or exc}", file=sys.stderr)
            return 2
        refusals += check(claims, logged, tree)
    if not refusals:
        return 0
    print("message-result-line: refused")
    for number, reason in sorted(refusals):
        print(f"  - line {number}: {reason}")
    print(
        "  a result line is pasted from the run of the command beside it, made from the checkout's top level after the"
        " last change the commit stages (a detached worktree at the same tree counts), the command on one line and its"
        " line after it; a run is over the working tree, untracked files included, so a change or an untracked file the"
        " commit leaves out puts every run here over another tree; a run under `CI` or `GITHUB_ACTIONS` or whose files"
        f" changed while it ran logs nothing, and so, silently, does one whose writer fails (its log `{RUN_LOG}` in the"
        " common git dir or the lock beside it not writable, or git failing) and the first run after a writer crashed"
        " mid-line; a command named and not run is written without its `uv run` launcher, and a result line quoted from"
        " a record, not this commit's run, goes in a code span outside a fenced block and not as the first result line"
        " after a named command in its paragraph; a run's output pasted under a whole-line command goes in a fenced"
        " block, since an unfenced line under it that opens with a flag or a path reads as its wrapped arguments"
    )
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
```
- [ ] **Step 3: The wiring.** In `.pre-commit-config.yaml`, the lines
```yaml
      - id: message-stamps
        name: no placeholder stamp in the message
        entry: uv run python infra/scripts/message-stamps.py
        language: system
        stages: [commit-msg]
        always_run: true
```
read:
```yaml
      - id: message-stamps
        name: no placeholder stamp in the message
        entry: uv run python infra/scripts/message-stamps.py
        language: system
        stages: [commit-msg]
        always_run: true
      # Its run log's writer is tests/conftest.py.
      - id: message-result-line
        name: a quoted pytest result line is the one its run over the commit's tree printed
        entry: uv run python infra/scripts/message-result-line.py
        language: system
        stages: [commit-msg]
        always_run: true
```
- [ ] **Step 4: The gate**, then the run, its own call:
```bash
uv run pytest tests/test_message_result_line.py tests/test_message_citations.py tests/test_message_stamps.py tests/test_plan_trailers.py tests/test_pre_push_stage.py tests/test_vendored_rrsync_integrity.py tests/test_internal_terms_not_operator_visible.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 4
```
Expected: `1337 passed`.
- [ ] **Step 5: Commit** `feat(scripts): a commit message's pytest result line is the one its run over the commit's tree printed`, by the message form above; the hook this commit adds reads its message, so a refusal is read and the line re-pasted from the run, never the command re-worded to pass.
- [ ] **Step 6: Probe** each arm on the committed tree, its count first; every case of `tests/test_message_result_line.py` has an arm. The control deletes the script: each arm's case calls it, by name or as the commit-msg hook, and the emptied file defines nothing and refuses nothing; H10's case passes over a script that refuses nothing, so its control makes the script refuse every message, and H24's control deletes `.pre-commit-config.yaml`, which its case reads.
| Arm | Count, its own call | Case |
|---|---|---|
| H1 | `grep -c -x -F -- '        if pending:' infra/scripts/message-result-line.py` | `paragraph_is_refused` |
| H2 | `grep -c -F -- 'if here and here[-1].get("summary") == claim.summary:' infra/scripts/message-result-line.py` | `earlier_run_s_line` |
| H3 | `grep -c -F -- 'here = [run for run in own if run.get("tree") == tree and run.get("dir") == "."]' infra/scripts/message-result-line.py` | `another_tree_is_refused` |
| H4 | `grep -c -F -- ' and run.get("dir") == "."]' infra/scripts/message-result-line.py` | `subdirectory` |
| H5 | `grep -c -F -- 'own = [run for run in logged if _fits(pattern, run["args"])]' infra/scripts/message-result-line.py` | `another_command` |
| H6 | `grep -c -F -- '            if not any(run.get("tree") == tree' infra/scripts/message-result-line.py` | `no_command_precedes_is_admitted` |
| H7 | `grep -c -x -F -- '        refusals += check(claims, logged, tree)' infra/scripts/message-result-line.py` | `pasting_its_run` |
| H8 | `grep -c -F -- ' and run.get("summary") == claim.summary for run in logged)' infra/scripts/message-result-line.py` | `no_command_precedes_is_admitted` |
| H9 | `grep -c -F -- '"--git-common-dir"' infra/scripts/message-result-line.py` | `linked_worktree` |
| H10 | `grep -c -x -F -- '    if claims:' infra/scripts/message-result-line.py` | `naming_no_run_lands` |
| H11 | `grep -c -F -- 'said = str(getattr(exc, "stderr", None) or exc).strip()' infra/scripts/message-result-line.py` | `tree_git_cannot_write` |
| H12 | `grep -c -x -F -- '        if FENCE.fullmatch(line):' infra/scripts/message-result-line.py` | `each_named_command` |
| H13 | `grep -c -F -- 'if COMMAND.search(m.group(1).strip())]' infra/scripts/message-result-line.py` | `each_named_command` |
| H14 | `grep -c -F -- 'if here and here[-1].get("summary") == claim.summary:' infra/scripts/message-result-line.py` | `over_the_tree_is_admitted` |
| H15 | `grep -c -F -- 'for n in range(1, len(args) + 1)' infra/scripts/message-result-line.py` | `placeholder_stands` |
| H16 | `grep -c -F -- 'end = next((m.start() for m in ARGS_END.finditer(words) if not m.group(1)), len(words))' infra/scripts/message-result-line.py` | `shell_tail` |
| H17 | `grep -c -x -F -- '    args = command[COMMAND.search(command).end() :]' infra/scripts/message-result-line.py` | `before_the_launcher` |
| H18 | `grep -c -F -- 'except ValueError:' <(sed -n '/pattern = _pattern/,/except/p' infra/scripts/message-result-line.py)` | `unclosed_quote` |
| H19 | `grep -c -F -- 'if isinstance(entry, dict) and isinstance(entry.get("args"), list)' infra/scripts/message-result-line.py` | `does_not_parse` |
| H20 | `grep -c -x -F -- '    except OSError as exc:' infra/scripts/message-result-line.py` | `message_it_cannot_read` |
| H21 | `grep -c -x -F -- '        except OSError as exc:' infra/scripts/message-result-line.py` | `run_log_it_cannot_read` |
| H22 | `grep -c -F -- 'in sorted(refusals):' infra/scripts/message-result-line.py` | `refusal_lists_each_line` |
| H23 | `grep -c -F -- 'subtests (?:passed' infra/scripts/message-result-line.py` | `every_outcome_word` |
| H24 | `grep -c -x -F -- '      - id: message-result-line' .pre-commit-config.yaml` | `wired_at_the_commit_msg` |
| H25 | `grep -c -F -- '|\s(?:#|->|→|\()' infra/scripts/message-result-line.py` | `arguments_end` |
| H26 | `grep -c -F -- ' if not m.group(1)), len(words))' infra/scripts/message-result-line.py` | `arguments_end` |
| H27 | `grep -c -x -F -- '    words = PLACEHOLDER.sub(HOLE, args)' infra/scripts/message-result-line.py` | `arguments_end` |
| H28 | `grep -c -F -- 'cut = SUMMARY.search(text, end, stop)' infra/scripts/message-result-line.py` | `each_named_command` |
| H29 | `grep -c -F -- 'lead + launcher.start(), ' infra/scripts/message-result-line.py` | `each_named_command` |
| H30 | `grep -c -F -- 'FENCE.fullmatch(line)' infra/scripts/message-result-line.py` | `each_named_command` |
| H31 | `grep -c -F -- ' if in_fence or not CONTINUES.match(line)]' infra/scripts/message-result-line.py` | `each_named_command` |
| H32 | `grep -c -F -- ' if in_fence or not CONTINUES.match(line)]' infra/scripts/message-result-line.py` | `each_named_command` |
| H33 | `grep -c -F -- 'start + length if in_fence else None' infra/scripts/message-result-line.py` | `each_named_command` |
| H34 | `grep -c -F -- '|\s[—–]' infra/scripts/message-result-line.py` | `arguments_end` |
| H35 | `grep -c -F -- '|:\s|' infra/scripts/message-result-line.py` | `arguments_end` |
| H36 | `grep -c -F -- '|,\s"""' infra/scripts/message-result-line.py` | `arguments_end` |
| H37 | `grep -c -F -- '|(?:\|\|?|&&' infra/scripts/message-result-line.py` | `arguments_end` |
| H38 | `grep -c -F -- '[^"\\]|\\.)' infra/scripts/message-result-line.py` | `arguments_end` |
| H39 | `grep -c -F -- '{3,}[^`]*")' infra/scripts/message-result-line.py` | `each_named_command` |
| H40 | `grep -c -F -- '(?:[ =][^\s-]\S*)?' infra/scripts/message-result-line.py` | `each_named_command` |
| H41 | `grep -c -F -- '[&\d]?>' infra/scripts/message-result-line.py` | `arguments_end` |
| H42 | `grep -c -F -- ' if in_fence or not CONTINUES' infra/scripts/message-result-line.py` | `each_named_command` |
```bash
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/^        if pending:$/        if False:/' -- uv run pytest tests/test_message_result_line.py -k paragraph_is_refused -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/if here and here\[-1\].get("summary") == claim.summary:/if any(run.get("summary") == claim.summary for run in here):/' -- uv run pytest tests/test_message_result_line.py -k earlier_run_s_line -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/here = \[run for run in own if run.get("tree") == tree and run.get("dir") == "."\]/here = [run for run in own if run.get("dir") == "."]/' -- uv run pytest tests/test_message_result_line.py -k another_tree_is_refused -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/ and run.get("dir") == "."\]$/]/' -- uv run pytest tests/test_message_result_line.py -k subdirectory -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/own = \[run for run in logged if _fits(pattern, run\["args"\])\]/own = list(logged)/' -- uv run pytest tests/test_message_result_line.py -k another_command -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/^            if not any(run.get("tree") == tree/            if False and any(run.get("tree") == tree/' -- uv run pytest tests/test_message_result_line.py -k no_command_precedes_is_admitted -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/^        refusals += check(claims, logged, tree)$/        pass/' -- uv run pytest tests/test_message_result_line.py -k pasting_its_run -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/ and run.get("summary") == claim.summary for run in logged)/ for run in logged)/' -- uv run pytest tests/test_message_result_line.py -k no_command_precedes_is_admitted -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/"--git-common-dir"/"--git-dir"/' -- uv run pytest tests/test_message_result_line.py -k linked_worktree -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control 's/^    if not refusals:$/    if False:/' --mutation 's/^    if claims:$/    if True:/' -- uv run pytest tests/test_message_result_line.py -k naming_no_run_lands -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/said = str(getattr(exc, "stderr", None) or exc).strip()/said = str(exc)/' -- uv run pytest tests/test_message_result_line.py -k tree_git_cannot_write -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/^        if FENCE.fullmatch(line):$/        if False:/' -- uv run pytest tests/test_message_result_line.py -k each_named_command -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/if COMMAND.search(m.group(1).strip())\]/if COMMAND.match(m.group(1).strip())]/' -- uv run pytest tests/test_message_result_line.py -k each_named_command -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/if here and here\[-1\].get("summary") == claim.summary:/if here and here[0].get("summary") == claim.summary:/' -- uv run pytest tests/test_message_result_line.py -k over_the_tree_is_admitted -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/for n in range(1, len(args) + 1)/for n in range(len(args) + 1)/' -- uv run pytest tests/test_message_result_line.py -k placeholder_stands -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/end = next((m.start() for m in ARGS_END.finditer(words) if not m.group(1)), len(words))/end = len(words)/' -- uv run pytest tests/test_message_result_line.py -k shell_tail -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/^    args = command\[COMMAND.search(command).end() :\]$/    args = command[len("uv run pytest") :]/' -- uv run pytest tests/test_message_result_line.py -k before_the_launcher -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation '/pattern = _pattern/,/except/s/except ValueError:/except KeyError:/' -- uv run pytest tests/test_message_result_line.py -k unclosed_quote -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/if isinstance(entry, dict) and isinstance(entry.get("args"), list) and all(isinstance(a, str) for a in entry\["args"\]):/if isinstance(entry, dict):/' -- uv run pytest tests/test_message_result_line.py -k does_not_parse -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/^    except OSError as exc:$/    except LookupError as exc:/' -- uv run pytest tests/test_message_result_line.py -k message_it_cannot_read -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/^        except OSError as exc:$/        except LookupError as exc:/' -- uv run pytest tests/test_message_result_line.py -k run_log_it_cannot_read -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/in sorted(refusals):/in reversed(refusals):/' -- uv run pytest tests/test_message_result_line.py -k refusal_lists_each_line -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/|subtests (?:passed|failed|skipped))"/)"/' -- uv run pytest tests/test_message_result_line.py -k every_outcome_word -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file .pre-commit-config.yaml --control '1,$d' --mutation 's/^      - id: message-result-line$/      - id: message-result-lines/' -- uv run pytest tests/test_message_result_line.py -k wired_at_the_commit_msg -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/|\\s(?:#|->|→|\\()//' -- uv run pytest tests/test_message_result_line.py -k arguments_end -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/ if not m.group(1)), len(words))/ if True), len(words))/' -- uv run pytest tests/test_message_result_line.py -k arguments_end -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/^    words = PLACEHOLDER.sub(HOLE, args)$/    words = args/;s/^    return shlex.split(words\[:end\])$/    return shlex.split(PLACEHOLDER.sub(HOLE, words[:end]))/' -- uv run pytest tests/test_message_result_line.py -k arguments_end -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/cut = SUMMARY.search(text, end, stop)/cut = SUMMARY.search(text, lead, stop)/' -- uv run pytest tests/test_message_result_line.py -k each_named_command -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/lead + launcher.start(), /lead, /' -- uv run pytest tests/test_message_result_line.py -k each_named_command -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/FENCE.fullmatch(line)/FENCE.match(line)/' -- uv run pytest tests/test_message_result_line.py -k each_named_command -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/ if in_fence or not CONTINUES.match(line)\]/]/' -- uv run pytest tests/test_message_result_line.py -k each_named_command -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/ if in_fence or not CONTINUES.match(line)\]/ if False]/' -- uv run pytest tests/test_message_result_line.py -k each_named_command -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/start + length if in_fence else None/None/' -- uv run pytest tests/test_message_result_line.py -k each_named_command -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/|\\s\[—–]//' -- uv run pytest tests/test_message_result_line.py -k arguments_end -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/|:\\s|/|/' -- uv run pytest tests/test_message_result_line.py -k arguments_end -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/|,\\s"""/"""/' -- uv run pytest tests/test_message_result_line.py -k arguments_end -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/|(?:\\|\\|?|&&/|\\s(?:\\|\\|?|\&\&/' -- uv run pytest tests/test_message_result_line.py -k arguments_end -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/\[^"\\\\]|\\\\\.)/[^"])/' -- uv run pytest tests/test_message_result_line.py -k arguments_end -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/\[^`]\*")/[\\w+-]*\\s*")/' -- uv run pytest tests/test_message_result_line.py -k each_named_command -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/(?:\[ =]\[^\\s-]\\S\*)?//' -- uv run pytest tests/test_message_result_line.py -k each_named_command -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/\[&\\d\]?>/\\d?>/' -- uv run pytest tests/test_message_result_line.py -k arguments_end -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/message-result-line.py --control '1,$d' --mutation 's/ if in_fence or not CONTINUES/ if not CONTINUES/' -- uv run pytest tests/test_message_result_line.py -k each_named_command -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Expected: each arm's last line `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 7: Commit the verdicts** `test(scripts): message-result-line's forty-two probe arms, through infra/scripts/mutate-probe.sh`, by the Probes constraint.
### Task 3: `CLAUDE.md` gives the clause the hook makes to the hook (spec D7)
**Files:**
- Modify: `CLAUDE.md`
- [ ] **Step 1: Load `zcrypto-refine-rules`** (`.claude/skills/zcrypto-refine-rules/SKILL.md`), as its description asks before an edit to `CLAUDE.md`.
- [ ] **Step 2: The bullet.** In `CLAUDE.md`, the line
```markdown
- A comment or docstring earns its place only if a reader would act differently without it, and one that stays is correct — state and decisions stay; an event (what was measured, read, found or corrected) goes to the PR body; a commit message says what changed and the result line of the test command it names, run over the commit's own tree (set: every comment and docstring under `cli/`, `tests/`, `infra/`, and every Ansible play or task name; count: `infra/scripts/count-list.sh prose-chars` — their mass, to watch, not a gate).
```
reads:
```markdown
- A comment or docstring earns its place only if a reader would act differently without it, and one that stays is correct — state and decisions stay; an event (what was measured, read, found or corrected) goes to the PR body; a commit message says what changed and the result line of the test command it names (set: every comment and docstring under `cli/`, `tests/`, `infra/`, and every Ansible play or task name; count: `infra/scripts/count-list.sh prose-chars` — their mass, to watch, not a gate).
```
- [ ] **Step 3: The gate**, then the run, its own call:
```bash
uv run pytest tests/test_count_list.py tests/test_guidance_guard.py tests/test_guidance_refs_resolve.py tests/test_internal_terms_not_operator_visible.py tests/test_live_venue_opt_in.py tests/test_merge_gate.py tests/test_open_topics_frontmatter.py tests/test_ops_daily.py tests/test_staged_kind_check.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 4
```
Expected: `3231 passed`.
- [ ] **Step 4: Commit** `claude(rules): the result-line clause the commit-msg hook makes leaves CLAUDE.md`, `CLAUDE.md` alone staged (the `staged-kind` hook refuses a mix), by the message form above; the ambient set shrinks by 32 bytes, so the message carries no `Ambient grows` line, and `guidance-guard` refuses one.
### Task 4: `pre-review.js`'s CLAIMS step names the hook (spec D10)
**Files:**
- Modify: `.claude/workflows/pre-review.js`
- [ ] **Step 1: Load `zcrypto-refine-rules`** (`.claude/skills/zcrypto-refine-rules/SKILL.md`) before the edit; the sentence is in the workflow's prompt body, outside its `name`, `description` and `whenToUse`, so the ambient set does not move.
- [ ] **Step 2: The sentence.** In `.claude/workflows/pre-review.js`, inside the CLAIMS step's line, the text
```
A pytest result line is NOT re-run here: the review's lenses run the files and CI runs the suite; it is disposition not-checkable, its \`by\` saying whether a command stands beside it (none beside it is the Minor; a stale line under a rebase is never Important).
```
reads:
```
A pytest result line on a commit made through the \`message-result-line\` commit-msg hook was checked when it was made, against the logged runs over the tree committed — a commit made before the hook, or past it, was not: it is disposition not-checkable here, its \`by\` saying whether a command stands beside it (none beside it is the Minor; a stale line under a rebase is never Important).
```
- [ ] **Step 3: The gate**, then the run, its own call — the one direct reader `infra/scripts/consumers.sh --tests --direct .claude/workflows/pre-review.js` lists:
```bash
uv run pytest tests/test_review_workflows.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 4
```
Expected: `32 passed`.
- [ ] **Step 4: Commit** `claude(workflows): pre-review's CLAIMS step names the commit-msg hook that checks a pytest result line`, `.claude/workflows/pre-review.js` alone staged (the `staged-kind` hook refuses a mix), by the message form above; the message carries no `Ambient grows` line.
### Task 5: Decisions log
- [ ] **Decisions log: none** — the branch is repository tooling, a commit-msg hook and the conftest log it reads, built on the owner's word recorded in the spec; it decides no phase's research or execution subject, so `iteration-closeout` takes no entry.
