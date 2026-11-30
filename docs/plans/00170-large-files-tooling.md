# The large-files program's tooling: tier, consumers, the move-prover and the count Implementation Plan
> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
**Goal:** The carriage's first step (spec D8): `infra/scripts/tier.py` rates a module under `tests/` that imports the closure as full, `infra/scripts/consumers.sh --direct` reads a module directly under `tests/` in an import of its bare stem, `infra/scripts/move-prover.py` proves a commit a pure move of tests, and `infra/scripts/count-list.sh python-files-over-one-read` counts the tracked Python files over one read.
**Architecture:** `tier.py`'s `is_test_code` widens the test rule to every `.py` file under `tests/` and names a helper's reason (spec D13); `consumers.sh`'s `direct_readers` adds one form for a module directly under `tests/` (spec D13); `move-prover.py` collects node ids in two clean checkouts, compares the changed Python files' top-level ASTs, and runs `consumers.sh --direct` over the paths the changed files name in both, following each test's reads through its file's top-level statements (spec D4); `count-list.sh` gains one entry and `tests/test_count_list.py` its case and its place in `NOT_NAMED` (spec D10).
**Tech Stack:** Python 3.14, pytest 9.2.0, bash, git 2.47, `infra/scripts/mutate-probe.sh`.
**Spec:** `docs/specs/00170-large-files-design.md`
**Tier** — `uv run python infra/scripts/tier.py --paths infra/scripts/tier.py tests/test_tier.py infra/scripts/consumers.sh tests/test_consumers_sh.py infra/scripts/move-prover.py tests/test_move_prover.py infra/scripts/count-list.sh tests/test_count_list.py docs/specs/00170-large-files-design.md docs/plans/00170-large-files-tooling.md`, run at `e1572efec`:
```
tier: light
light infra/scripts/tier.py
light tests/test_tier.py
light infra/scripts/consumers.sh
light tests/test_consumers_sh.py
light infra/scripts/move-prover.py
light tests/test_move_prover.py
light infra/scripts/count-list.sh
light tests/test_count_list.py
```
**Where the figures were measured.** Every figure below was measured with this file's fences applied, by a script that reads them from it, task by task to a detached scratch worktree at `e1572efec` under the branch worktree's `.tmp/author/` (never pushed, removed before this plan's commit), each left fence of a replacement matching once where its step places it; each task's command run there with that tree's own `uv run`, as the order of a commit runs it, and each task and each task's verdicts committed there through the live hooks by the message forms below: Task 1's run read `32 passed in 2.79s`, Task 2's `2786 passed, 44 warnings in 177.37s (0:02:57)`, Task 3's `1160 passed in 17.06s` and Task 4's `1086 passed, 77 warnings in 32.61s`, and Task 4's `bash infra/scripts/count-list.sh python-files-over-one-read` printed `python-files-over-one-read	45`; `message-result-line` admitted all eight commits; every `grep -c` row printed `1` on its task's committed tree; each of the twenty arms printed `mutate-probe: KILLED (control proven, tree restored byte-identically)`; and `git rev-parse 'HEAD^{tree}'` after the eighth commit printed `9fea643c3fafe54775697a1372520eec6eda1b84`. A run's duration is the implementer's own; the counts are what each Expected line holds.
## Global Constraints
- The spec, `docs/specs/00170-large-files-design.md`, is the authority; where it is silent this plan rules, in *Rulings where the spec is silent*.
- The worktree is `/home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/large-files` (branch `feat/large-files-tooling`); every command runs with it as the working directory, and git takes `-C` that path. The main checkout is live.
- This workstation is the fleet host `zcrypto-ops`. No task converges, builds an image, pushes, pulls, calls an endpoint, or runs `ssh`, `docker`, `ansible-playbook`, `ansible-inventory`, `infra/ansible/scripts/converge.sh`, `infra/scripts/host-run.sh`, `infra/scripts/grafana-push.sh`, `infra/scripts/grafana-query.py` or `tests/test_grafana_push_sh.py`. No task touches `CLAUDE.md` or `.claude/`.
- Before Task 1's first command, `mkdir -p .tmp/implementer .local/large-files-tooling`, its own call: every pytest run takes `--basetemp=.tmp/implementer/pt`.
- **The order of a commit:** write the task's files; `git -C <the worktree> add <every file the task creates or changes>`, its own call; the gate, `uv run pre-commit run --files <those files>`, re-run until clean, its rewrites staged; the task's test command, its own call, exactly as the task gives it, from the worktree's top level; `git -C <the worktree> add <those files>`, its own call; then the commit, its own call, through `git -C <the worktree> commit -F - <<'EOF'`. Nothing in the worktree changes between the test run and the commit, and the worktree holds no untracked file the commit leaves out: `message-result-line` refuses a line no run over the committed tree printed.
- **A message** says what changed, then names the test command on one line, exactly as it was run, in a code span, followed in the same paragraph by the result line it printed, pasted: `` `<the command>` — <its result line> ``. A command named but not run in that commit is written without its `uv run` launcher. Every message ends with `Co-Authored-By: Claude <actual executing model> <noreply@anthropic.com>`, the implementer's own model in place of the placeholder, and `Claude-Session: https://claude.ai/code/session_018eFiE9ZzjweN7A4N9yBCTV`. One state-changing git command per Bash call; never an amend, `--no-verify` or `git stash`.
- **Probes.** The tier is `light`, which owes one probe per new guard file (`.claude/skills/zcrypto-plan-review/references/implementer-contract.md`, *The probes*); this plan probes every new or changed case, each arm a task lists run as its own call on that task's committed tree through `infra/scripts/mutate-probe.sh`, exactly as the task's fence gives it. Before each arm, its own call, the pattern's count reads `1`: the `grep -c` line the arm's row gives. `: > .local/large-files-tooling/probes-task-<N>.txt` before a task's arms; after each arm, its own call, `cat >> .local/large-files-tooling/probes-task-<N>.txt <<'EOF'` appends three lines, pasted: the arm's id, its command as the fence gives it, and `printed: ` with the script's last line. A task's verdicts ride an empty commit through `git -C <the worktree> commit --allow-empty -F - <<'EOF'`, the subject the task names, its body the probes file pasted whole, then the trailers; its probe commands sit inside `infra/scripts/mutate-probe.sh` lines, which `message-result-line` does not read as a named command, the verdicts being its result.
- A comment or docstring stays only where a reader would act differently without it, and is correct. No string literal under `infra/scripts/` carries `spec <NNNNN>`, `D<N>`, `T<NNNN>`, `iter-<N>`, `Phase <N>` or `WP<N>` (`tests/test_internal_terms_not_operator_visible.py`); the fences below carry none.
## Rulings where the spec is silent
- **Names.** The prover is `infra/scripts/move-prover.py`, its test `tests/test_move_prover.py`, as `tests/test_scripts_have_tests.py` names a script's test; the count entry is `python-files-over-one-read`.
- **One `consumers.sh` for both trees.** The prover runs the `consumers.sh` beside itself in each checkout, so a branch that changes `consumers.sh` compares like with like; the before tree's own copy is not read.
- **How each tree collects.** `python -m pytest --collect-only -q --rootdir <tree>`, from the tree's top level, so that tree's `cli` is the one imported, under `ZCRYPTO_RERUN_SLOW=1`, so the slow ledger deselects nothing, and `PYTHONDONTWRITEBYTECODE=1`; an exit of 5, nothing collected, is an empty side.
- **Which paths the reader check reads.** The candidates are matched broadly, any tracked path unchanged by the commit whose file name, or a module's stem, or a package's directory, is a word of a changed Python file; the reach is matched strictly, a test's reached words spelling the path by its file name when no other tracked file carries it, else by every part of it. The broad match costs `consumers.sh` calls; the strict one keeps a shared file name, `main.yml`, from standing for every path that carries it.
- **What a test is, to the reach check.** A top-level function or class whose name opens `test` or `Test`; a helper is followed only as a statement a test reads.
- **The count's thresholds are written twice**, in `count-list.sh` and in `tests/test_count_list.py`'s case, as the spec states them; neither reads the spec.
- **What a task writes is in the task, verbatim.** Nothing is written from a description.
## File structure
- Modify `infra/scripts/tier.py`: its docstring's two lines on tests, `is_test_code`, and four call sites. Modify `tests/test_tier.py`: four cases appended.
- Modify `infra/scripts/consumers.sh`: its header's `--direct` line and one form in `direct_readers`. Modify `tests/test_consumers_sh.py`: one case and its table appended.
- Create `infra/scripts/move-prover.py` and `tests/test_move_prover.py`.
- Modify `infra/scripts/count-list.sh`: `c_python_files_over_one_read` and its `emit`. Modify `tests/test_count_list.py`: `NOT_NAMED`, the corpus case's name and docstring, and one case.
## Review Focus
1. The prover's reader check (spec D4): `test_a_moved_test_that_no_longer_names_its_subject_is_refused` holds a test that reaches its subject through its file's import, moved to a file that imports it through a helper module; `test_a_changed_test_file_that_stops_naming_a_path_loses_that_reader` holds a reader lost with no test moved; the spec's real move, the docker guard's three tests, reads `PROVEN` with one reader gained.
2. The prover's other two checks and its refusals of its input: a changed body (`ast`), a dropped test (`ids`), an `--allow` that names nothing, a dirty checkout.
3. `tier.py`'s reach: six modules directly under `tests/` read full from this branch on, `tests/conftest.py` among them (spec D13); a helper importing no production module stays light.
4. `consumers.sh`'s new form gains four readers over the tree and loses none (spec *The measured basis*); `tests/deep/widget_fixtures.py` holds that a deeper module keeps its dotted form alone.
---
### Task 1: `tier.py` rates a test helper by what it imports (spec D13)
**Files:**
- Modify: `infra/scripts/tier.py`
- Test: `tests/test_tier.py`
- [ ] **Step 1: Write the cases.** Append to `tests/test_tier.py`, two blank lines after its last line:
```python
def test_a_test_helper_importing_cli_engine_is_full(repo: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    before = "from cli.engine import x\n\n\ndef stub():\n    return 1\n"
    out = _change(
        repo, capsys, {"tests/engine_harness.py": before}, {"tests/engine_harness.py": before.replace("return 1", "return 2")}
    )
    assert out == [
        "tier: full",
        "full tests/engine_harness.py — a test helper importing cli.engine; prove-inert exit 1 (CODE CHANGED)",
    ]


def test_a_test_helper_importing_a_module_the_engine_loads_is_full(repo: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    helper = "from cli.risk import apply_position_caps\n\nBOOK = 1\n"
    out = _change(
        repo, capsys, {**ENGINE_TREE, "tests/caps_fixtures.py": helper}, {"tests/caps_fixtures.py": helper.replace("= 1", "= 2")}
    )
    assert out == [
        "tier: full",
        "full tests/caps_fixtures.py — a test helper importing cli.risk; prove-inert exit 1 (CODE CHANGED)",
    ]


def test_a_test_helper_importing_no_production_module_stays_light(repo: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = _change(repo, capsys, {"tests/plain_fixtures.py": "X = 1\n"}, {"tests/plain_fixtures.py": "X = 2\n"})
    assert out == ["tier: light", "light tests/plain_fixtures.py"]


def test_a_plan_naming_a_test_helper_is_full_when_it_imports_one(repo: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    _commit(
        repo, {"tests/registry_fixtures.py": "from cli.registry import errors\n", "tests/plain_fixtures.py": "X = 1\n"}, "helpers"
    )
    out = _run(repo, capsys, "--paths", "tests/registry_fixtures.py", "tests/plain_fixtures.py")
    assert out == [
        "tier: full",
        "full tests/registry_fixtures.py — a test helper importing cli.registry, read as a non-prose change",
    ]
```
- [ ] **Step 2: The rule.** In `infra/scripts/tier.py`, the lines
```python
<head>, a file with `vault` in its path or a changed line naming ohlc-holdout, or a changed
         tests/**/test_*.py importing a module of that closure or under cli/registry -- unless
         `prove-inert.py <base> <file>` exits 0 or 3 for it
```
read:
```python
<head>, a file with `vault` in its path or a changed line naming ohlc-holdout, or a changed
         tests/**/*.py -- a test, or a helper the tests import -- importing a module of that closure or
         under cli/registry -- unless `prove-inert.py <base> <file>` exits 0 or 3 for it
```
In `infra/scripts/tier.py`, the lines
```python
diff, no prove-inert, no ohlc-holdout line -- the closure is read from the working tree, and a listed test file is
full when it exists and imports one of those modules.
```
read:
```python
diff, no prove-inert, no ohlc-holdout line -- the closure is read from the working tree, and a listed test or test
helper is full when it exists and imports one of those modules.
```
In `infra/scripts/tier.py`, the lines
```python
    return path.startswith("tests/") and name.startswith("test_") and name.endswith(".py")
```
read:
```python
    return path.startswith("tests/") and name.startswith("test_") and name.endswith(".py")


def is_test_code(path: str) -> bool:
    return path.startswith("tests/") and path.endswith(".py")
```
In `infra/scripts/tier.py`, the lines
```python
    if is_test(path):
        for src in test_sources:
            found = production_imports(src, closure)
            if found is None:
                return "a test that does not parse, so its imports cannot be read"
            if found:
                return f"a test importing {found[0]}"
```
read:
```python
    if is_test_code(path):
        kind = "a test" if is_test(path) else "a test helper"
        for src in test_sources:
            found = production_imports(src, closure)
            if found is None:
                return f"{kind} that does not parse, so its imports cannot be read"
            if found:
                return f"{kind} importing {found[0]}"
```
In `infra/scripts/tier.py`, the lines
```python
    if any(module_name(p) or is_test(p) for p in paths):
```
read:
```python
    if any(module_name(p) or is_test_code(p) for p in paths):
```
In `infra/scripts/tier.py`, the lines
```python
        sources = [s for s in (_at(root, base, path), _at(root, head, path)) if s is not None] if is_test(path) else []
```
read:
```python
        sources = [s for s in (_at(root, base, path), _at(root, head, path)) if s is not None] if is_test_code(path) else []
```
In `infra/scripts/tier.py`, the lines
```python
        sources = [file.read_text()] if is_test(path) and file.is_file() else []
```
read:
```python
        sources = [file.read_text()] if is_test_code(path) and file.is_file() else []
```
- [ ] **Step 3: The gate**, then the run, its own call — the one direct reader `infra/scripts/consumers.sh --tests --direct infra/scripts/tier.py tests/test_tier.py` lists:
```bash
uv run pytest tests/test_tier.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 4
```
Expected: `32 passed`.
- [ ] **Step 4: Commit** `fix(scripts): tier.py rates a test helper that imports the closure full, as it rates a test`, its body what changed and Step 3's command and result line by the message form above.
- [ ] **Step 5: Probe** each arm on the committed tree, its count first; every new case has an arm. The control deletes the script, which the test file loads at import.
| Arm | Count, its own call | Case |
|---|---|---|
| T1 | `grep -c -x -F -- '    return path.startswith("tests/") and path.endswith(".py")' infra/scripts/tier.py` | `test_helper` |
| T2 | `grep -c -x -F -- '        kind = "a test" if is_test(path) else "a test helper"' infra/scripts/tier.py` | `test_helper` |
| T3 | `grep -c -x -F -- '    if any(module_name(p) or is_test_code(p) for p in paths):' infra/scripts/tier.py` | `test_helper_importing_a_module` |
| T4 | `grep -c -F -- 'sources = [file.read_text()] if is_test_code(path) and file.is_file() else []' infra/scripts/tier.py` | `plan_naming_a_test_helper` |
| T5 | `grep -c -F -- 'if s is not None] if is_test_code(path) else []' infra/scripts/tier.py` | `test_helper_importing_cli_engine` |
```bash
infra/scripts/mutate-probe.sh --file infra/scripts/tier.py --control '1,$d' --mutation 's/^    return path.startswith("tests\/") and path.endswith(".py")$/    return is_test(path)/' -- uv run pytest tests/test_tier.py -k test_helper -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/tier.py --control '1,$d' --mutation 's/^        kind = "a test" if is_test(path) else "a test helper"$/        kind = "a test"/' -- uv run pytest tests/test_tier.py -k test_helper -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/tier.py --control '1,$d' --mutation 's/^    if any(module_name(p) or is_test_code(p) for p in paths):$/    if any(module_name(p) or is_test(p) for p in paths):/' -- uv run pytest tests/test_tier.py -k test_helper_importing_a_module -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/tier.py --control '1,$d' --mutation 's/sources = \[file.read_text()\] if is_test_code(path)/sources = [file.read_text()] if is_test(path)/' -- uv run pytest tests/test_tier.py -k plan_naming_a_test_helper -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/tier.py --control '1,$d' --mutation 's/if s is not None\] if is_test_code(path) else \[\]/if s is not None] if is_test(path) else []/' -- uv run pytest tests/test_tier.py -k test_helper_importing_cli_engine -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Expected: each arm's last line `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 6: Commit the verdicts** `test(scripts): tier.py's five probe arms, through infra/scripts/mutate-probe.sh`, by the Probes constraint.
### Task 2: `consumers.sh --direct` reads a module under `tests/` in an import of its bare stem (spec D13)
**Files:**
- Modify: `infra/scripts/consumers.sh`
- Test: `tests/test_consumers_sh.py`
- [ ] **Step 1: Write the case.** Append to `tests/test_consumers_sh.py`, two blank lines after its last line:
```python
# A module directly under tests/ that pytest's prepend import mode also loads by its bare stem; the other names are no
# tracked file's, so no real path lists this file.
_BARE = {
    "tests/widget_fixtures.py": "WIDGET = 1\n",
    "tests/test_widget_reads.py": "X = 1\n",
    "tests/test_imports_bare.py": "import widget_fixtures\n",
    "tests/test_from_bare.py": "from widget_fixtures import WIDGET\n",
    "tests/test_from_bare_paren.py": "from test_widget_reads import (\n    X,\n)\n",
    "tests/test_names_the_word.py": "NAME = 'widget_fixtures'  # import widget_fixtures_two\n",
    "tests/test_imports_longer.py": "import widget_fixtures_two\nfrom widget_fixtures.sub import y\n",
    "tests/deep/widget_fixtures.py": "",
}


def test_direct_reads_a_module_under_tests_imported_by_its_bare_stem(tmp_path):
    repo = tmp_path / "repo"
    for rel, text in _BARE.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text)
    _commit(repo)
    assert _direct(repo, "tests/widget_fixtures.py") == ["tests/test_from_bare.py", "tests/test_imports_bare.py"]
    assert _direct(repo, "tests/test_widget_reads.py") == ["tests/test_widget_reads.py", "tests/test_from_bare_paren.py"]
    assert _direct(repo, "tests/deep/widget_fixtures.py") == []
```
- [ ] **Step 2: The form.** In `infra/scripts/consumers.sh`, the lines
```bash
# --direct lists only the tests/test_*.py files that name the path in a full form, never by its bare stem, and no walkers.
```
read:
```bash
# --direct lists only the tests/test_*.py files that name the path in a full form, never by its bare stem as a word, and
# no walkers; a module directly under tests/ is also read in an import of its bare stem, pytest's prepend import name.
```
In `infra/scripts/consumers.sh`, the lines
```bash
    forms+=(-e "${L}(import|from)[[:space:]]+$(ere "$mod")([^[:alnum:]_.]|$)")
  fi
```
read:
```bash
    forms+=(-e "${L}(import|from)[[:space:]]+$(ere "$mod")([^[:alnum:]_.]|$)")
  fi
  if [[ "$path" == tests/*.py && "${path#tests/}" != */* ]]; then
    forms+=(-e "${L}(import|from)[[:space:]]+$(ere "${mod#tests.}")([^[:alnum:]_.]|$)")
  fi
```
- [ ] **Step 3: The gate**, then the run, its own call — the direct readers `infra/scripts/consumers.sh --tests --direct infra/scripts/consumers.sh tests/test_consumers_sh.py` lists:
```bash
uv run pytest tests/test_bash_guard.py tests/test_consumers_sh.py tests/test_infra_converge_guards.py tests/test_slow_ledger.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 4
```
Expected: `2786 passed`.
- [ ] **Step 4: Commit** `fix(scripts): consumers.sh --direct reads a module under tests/ in an import of its bare stem`, by the message form above.
- [ ] **Step 5: Probe** each arm on the committed tree, its count first. The control deletes the script, so every `--direct` run prints nothing.
| Arm | Count, its own call | Case |
|---|---|---|
| C1 | `grep -c -x -F -- '  if [[ "$path" == tests/*.py && "${path#tests/}" != */* ]]; then' infra/scripts/consumers.sh` | `imported_by_its_bare_stem` |
| C2 | `grep -c -F -- '$(ere "${mod#tests.}")([^[:alnum:]_.]|$)' infra/scripts/consumers.sh` | `imported_by_its_bare_stem` |
```bash
infra/scripts/mutate-probe.sh --file infra/scripts/consumers.sh --control '1,$d' --mutation 's|^  if \[\[ "\$path" == tests/\*\.py && "\${path#tests/}" != \*/\* \]\]; then$|  if false; then|' -- uv run pytest tests/test_consumers_sh.py -k imported_by_its_bare_stem -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/consumers.sh --control '1,$d' --mutation '/mod#tests\./s/(\[^\[:alnum:\]_.\]|\$)//' -- uv run pytest tests/test_consumers_sh.py -k imported_by_its_bare_stem -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Expected: each arm's last line `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 6: Commit the verdicts** `test(scripts): consumers.sh's two probe arms, through infra/scripts/mutate-probe.sh`, by the Probes constraint.
### Task 3: `move-prover.py` proves a commit a pure move of tests (spec D4)
**Files:**
- Create: `infra/scripts/move-prover.py`
- Test: `tests/test_move_prover.py` (create)
**Interfaces:**
- Consumes: Task 2's `consumers.sh`, beside the script.
- Produces: `uv run python infra/scripts/move-prover.py <before> <after> [--allow <path>::<name>]...`, rc 0 proven, 1 refused, 2 unprovable; each split's move commit runs it (spec D12).
- [ ] **Step 1: Write the cases.** Create `tests/test_move_prover.py`:
```python
"""`infra/scripts/move-prover.py`, driven over a scratch repository: a commit that moves one test to a file of its
own, and the ways a move stops being pure."""

from __future__ import annotations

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


def _git(repo: pathlib.Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def _write(repo: pathlib.Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text)


@pytest.fixture
def moved(tmp_path: pathlib.Path):
    """A repository whose base holds `tests/test_big.py`, with a detached worktree at the base; the call returned
    writes files over the base, commits them unless told not to, and runs the prover between the two."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "develop")
    for key, value in (("user.email", "t@t"), ("user.name", "t"), ("commit.gpgsign", "false")):
        _git(repo, "config", key, value)
    _write(
        repo,
        {
            "pytest.ini": "[pytest]\nmarkers =\n    slow: a slow case\n",
            ".gitignore": "__pycache__/\n",
            "pkg/__init__.py": "",
            "pkg/widget.py": "def go():\n    return 1\n",
            "pkg/gadget.txt": "a\n",
            "tests/test_big.py": _BIG,
        },
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")
    _git(repo, "worktree", "add", "-q", "--detach", str(tmp_path / "before"), "HEAD")

    def run(files: dict[str, str], *args: str, commit: bool = True) -> subprocess.CompletedProcess[str]:
        _write(repo, files)
        if commit:
            _git(repo, "add", "-A")
            _git(repo, "commit", "-qm", "the move")
        return subprocess.run(
            [sys.executable, str(_SCRIPT), str(tmp_path / "before"), str(repo), *args], capture_output=True, text=True
        )

    return run


def test_a_test_moved_whole_to_a_file_naming_its_subject_is_proven(moved):
    done = moved(_MOVE)
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.stdout.splitlines()[1:] == [
        "ids: 2 before over 1 file(s), 2 after over 2 file(s)",
        "marks: retired 0 -> 0, slow 1 -> 1, data 0 -> 0",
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
```
- [ ] **Step 2: The script.** Create `infra/scripts/move-prover.py`:
```python
#!/usr/bin/env python3
"""Proves a commit a pure move of tests, by three checks over the two trees it joins.

    uv run python infra/scripts/move-prover.py <before> <after> [--allow <path>::<name>]...

<before> and <after> are clean checkouts of one repository, a detached worktree at the commit's parent and the
checkout at the commit; the change read is `git diff --no-renames <before HEAD> <after HEAD>`.
  ids      the node ids `pytest --collect-only` collects from the changed test files, each with its file part
           dropped, are one multiset on both sides
  ast      the top-level statements of the changed Python files, less imports and a module docstring, are one
           multiset of ASTs on both sides; a statement --allow names, by its file in either tree and its name, is
           left out and listed
  readers  every tracked path the commit leaves unchanged and a changed Python file names by its file name or its
           stem keeps its `consumers.sh --direct` readers, an after file read as each before file whose node ids it
           holds; and each test of a changed test file lands in a file `--direct` lists for every such path its file
           listed it for and the test reaches -- its own statement, or a top-level one of its file it reads, in turn,
           naming the path
The `marks` line counts the ids under `-m retired`, `-m slow` and `-m data` on each side, and judges nothing.
rc 0 proven; 1 refused, each refusal listed; 2 usage, a checkout that is dirty or of another repository, an --allow
that names no statement, a file that does not parse, or a collection or consumers.sh run that failed.
"""

from __future__ import annotations

import argparse
import ast
import collections
import concurrent.futures
import os
import pathlib
import re
import subprocess
import sys

CONSUMERS = pathlib.Path(__file__).resolve().parent / "consumers.sh"
MARKS = ("retired", "slow", "data")
_WORDS = (re.compile(r"[\w-]+\.\w+"), re.compile(r"\w+"))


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


def collect(root: pathlib.Path, files: list[str], mark: str | None = None) -> list[str]:
    if not files:
        return []
    env = {**os.environ, "ZCRYPTO_RERUN_SLOW": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    args = [
        sys.executable,
        "-m",
        "pytest",
        "--collect-only",
        "-q",
        "--rootdir",
        str(root),
        "-p",
        "no:cacheprovider",
        *(["-m", mark] if mark else []),
        *files,
    ]
    done = subprocess.run(args, cwd=root, capture_output=True, text=True, env=env)
    if done.returncode not in (0, 5):
        raise Unprovable(f"collection in {root} exited {done.returncode}:\n{done.stdout[-3000:]}{done.stderr[-3000:]}")
    return [line for line in done.stdout.splitlines() if "::" in line]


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


def bindings(src: str) -> dict[str, tuple[set[str], set[str]]]:
    """Each name a file binds at its top level: the words of the binding statement and the names that statement reads."""
    out = {}
    for node in ast.parse(src).body:
        if isinstance(node, ast.Import):
            bound = [a.asname or a.name.split(".")[0] for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            bound = [a.asname or a.name for a in node.names]
        else:
            bound = statement_name(node).split(",")
        reads = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
        for name in bound:
            out[name] = (code_words(node), reads)
    return out


def reached(top: dict[str, tuple[set[str], set[str]]], name: str) -> set[str]:
    """The words of every top-level statement the name's own statement reads, through each name it reads in turn."""
    seen, todo, said = {name}, [name], set()
    while todo:
        words_of, reads = top.get(todo.pop(), (set(), set()))
        said |= words_of
        todo += [n for n in reads - seen if n in top]
        seen |= reads
    return said


def prove(before: pathlib.Path, after: pathlib.Path, base: str, head: str, allow: set[tuple[str, str]]) -> list[str]:
    changed = [p for p in _git(after, "diff", "--name-only", "--no-renames", "-z", base, head).split("\0") if p]
    lines, refused = [f"move-prover: {base[:12]}..{head[:12]}, {len(changed)} changed file(s)"], []
    sides = (before, after)
    tests = [[p for p in changed if is_test(p) and (root / p).is_file()] for root in sides]
    ids = [collect(root, files) for root, files in zip(sides, tests)]
    rest = [collections.Counter(i.split("::", 1)[1] for i in side) for side in ids]
    if rest[0] != rest[1]:
        refused += [f"ids: lost after the move: {n}" for n in sorted((rest[0] - rest[1]).elements())[:20]]
        refused += [f"ids: new after the move: {n}" for n in sorted((rest[1] - rest[0]).elements())[:20]]
    lines.append(f"ids: {len(ids[0])} before over {len(tests[0])} file(s), {len(ids[1])} after over {len(tests[1])} file(s)")
    counts = [[len(collect(root, files, mark)) for mark in MARKS] for root, files in zip(sides, tests)]
    lines.append("marks: " + ", ".join(f"{m} {a} -> {b}" for m, a, b in zip(MARKS, *counts)))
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
        top = bindings((before / f).read_text())
        mine = sorted(s for s in subjects if f in read[0][s])
        for _, name, dump in units(before, f):
            if name.startswith(("test", "Test")):
                said = reached(top, name)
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
    args = parser.parse_args(argv[1:])
    if bad := [a for a in args.allow if "::" not in a]:
        parser.error(f"--allow takes <path>::<name>, not {bad[0]!r}")
    allow = {tuple(a.split("::", 1)) for a in args.allow}
    try:
        (before, base, common), (after, head, other) = checkout(args.before), checkout(args.after)
        if common != other:
            raise Unprovable(f"{before} and {after} are checkouts of two repositories")
        lines = prove(before, after, base, head, allow)
    except Unprovable as exc:
        print(f"move-prover: {exc}", file=sys.stderr)
        return 2
    print("\n".join(lines))
    return 1 if lines[-1].endswith("REFUSED") else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
```
Then `chmod +x infra/scripts/move-prover.py`, its own call, as the other scripts under `infra/scripts/` are.
- [ ] **Step 3: The gate**, then the run, its own call — the direct reader `infra/scripts/consumers.sh --tests --direct infra/scripts/move-prover.py tests/test_move_prover.py` lists, with the two walkers that judge a new script, `tests/test_scripts_have_tests.py` and `tests/test_internal_terms_not_operator_visible.py`:
```bash
uv run pytest tests/test_move_prover.py tests/test_scripts_have_tests.py tests/test_internal_terms_not_operator_visible.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 4
```
Expected: `1160 passed`.
- [ ] **Step 4: Commit** `feat(scripts): move-prover.py proves a commit a pure move of tests`, by the message form above.
- [ ] **Step 5: Probe** each arm on the committed tree, its count first; every refusal the cases hold has an arm. The control deletes the script, which each case runs.
| Arm | Count, its own call | Case |
|---|---|---|
| M1 | `grep -c -x -F -- '    if rest[0] != rest[1]:' infra/scripts/move-prover.py` | `dropped` |
| M2 | `grep -c -x -F -- '    if kept[0] != kept[1]:' infra/scripts/move-prover.py` | `body_changed` |
| M3 | `grep -c -x -F -- '        if lost := read[0][subject] - now:' infra/scripts/move-prover.py` | `stops_naming` |
| M4 | `grep -c -x -F -- '                    for g in sorted(homes[name, dump] - read[1][s]):' infra/scripts/move-prover.py` | `no_longer_names` |
| M5 | `grep -c -x -F -- '        todo += [n for n in reads - seen if n in top]' infra/scripts/move-prover.py` | `no_longer_names` |
| M6 | `grep -c -F -- 'raise Unprovable(f"--allow names no statement' infra/scripts/move-prover.py` | `allowed_statement` |
| M7 | `grep -c -F -- ' if (p, n) not in allow) for side in every]' infra/scripts/move-prover.py` | `allowed_statement` |
| M8 | `grep -c -x -F -- '    if _git(root, "status", "--porcelain"):' infra/scripts/move-prover.py` | `checkout_with_changes` |
```bash
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/^    if rest\[0\] != rest\[1\]:$/    if False:/' -- uv run pytest tests/test_move_prover.py -k dropped -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/^    if kept\[0\] != kept\[1\]:$/    if False:/' -- uv run pytest tests/test_move_prover.py -k body_changed -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/^        if lost := read\[0\]\[subject\] - now:$/        if lost := set():/' -- uv run pytest tests/test_move_prover.py -k stops_naming -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/^                    for g in sorted(homes\[name, dump\] - read\[1\]\[s\]):$/                    for g in []:/' -- uv run pytest tests/test_move_prover.py -k no_longer_names -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/^        todo += \[n for n in reads - seen if n in top\]$/        todo += []/' -- uv run pytest tests/test_move_prover.py -k no_longer_names -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/raise Unprovable(f"--allow names no statement/print(f"--allow names no statement/' -- uv run pytest tests/test_move_prover.py -k allowed_statement -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/ if (p, n) not in allow) for side in every\]/) for side in every]/' -- uv run pytest tests/test_move_prover.py -k allowed_statement -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/^    if _git(root, "status", "--porcelain"):$/    if False:/' -- uv run pytest tests/test_move_prover.py -k checkout_with_changes -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Expected: each arm's last line `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 6: Commit the verdicts** `test(scripts): move-prover.py's eight probe arms, through infra/scripts/mutate-probe.sh`, by the Probes constraint.
### Task 4: `count-list.sh` counts the tracked Python files over one read (spec D10)
**Files:**
- Modify: `infra/scripts/count-list.sh`
- Test: `tests/test_count_list.py`
- [ ] **Step 1: Write the case.** In `tests/test_count_list.py`, the lines
```python
NOT_NAMED = {"claude-commits-since-the-round-closed", "ambient-bytes"}
```
read:
```python
# Read outside the corpus: the refine round's two, and the number docs/specs/00170-large-files-design.md watches.
NOT_NAMED = {"claude-commits-since-the-round-closed", "ambient-bytes", "python-files-over-one-read"}
```
In `tests/test_count_list.py`, the lines
```python
def test_the_corpus_names_every_entry_but_the_two_the_script_carries_on_its_own():
    """A corpus count names an entry that exists, and an entry the corpus does not name is one of the two -- a universal whose count is not run here is the finding."""
```
read:
```python
def test_the_corpus_names_every_entry_but_those_read_outside_it():
    """A corpus count names an entry that exists, and an entry the corpus does not name is one of `NOT_NAMED` -- a universal whose count is not run here is the finding."""
```
In `tests/test_count_list.py`, the lines
```python
def test_the_readonly_key_count_sees_healthchecks_ios_spelling_as_well(repo):
    key = "K={{ healthchecks_readonly_api_key }}\n"
    assert _readonly_key_in_a_role(repo, {"infra/ansible/roles/capture/templates/compose.yaml.j2": key}) == "1"
```
read:
```python
def test_the_readonly_key_count_sees_healthchecks_ios_spelling_as_well(repo):
    key = "K={{ healthchecks_readonly_api_key }}\n"
    assert _readonly_key_in_a_role(repo, {"infra/ansible/roles/capture/templates/compose.yaml.j2": key}) == "1"


def _over_one_read(repo: pathlib.Path, sizes: dict[str, int]) -> str:
    for rel, size in sizes.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text("x" * size)
        _git(repo, "add", rel)
    script = f'source "{SCRIPT}"; cd "{repo}"; c_python_files_over_one_read'
    return subprocess.run(["bash", "-c", script], capture_output=True, text=True).stdout.strip()


def test_the_read_count_holds_a_file_under_tests_to_45_kb_and_any_other_python_file_to_60_kb(repo):
    at = {"tests/test_at.py": 45_000, "tests/at_fixtures.py": 45_000, "cli/at.py": 60_000, "tests/test_page.md": 90_000}
    assert _over_one_read(repo, at) == "0"
    (repo / "cli" / "untracked.py").write_text("x" * 90_000)
    over = {"tests/test_over.py": 45_001, "tests/over_fixtures.py": 45_001, "cli/over.py": 60_001, "infra/scripts/under.py": 59_999}
    assert _over_one_read(repo, over) == "3"
```
- [ ] **Step 2: The entry.** In `infra/scripts/count-list.sh`, the lines
```bash
c_hosts_off_the_fleets_alloy_version() { uv run python infra/scripts/alloy-version.py off-fleet; }
```
read:
```bash
c_hosts_off_the_fleets_alloy_version() { uv run python infra/scripts/alloy-version.py off-fleet; }

# The tracked Python files over one read by docs/specs/00170-large-files-design.md's proxy: past 45,000 bytes under
# tests/ and 60,000 elsewhere, the sizes that spec admits as one read unmeasured; a file past the proxy and under a
# measured read counts too, so the number is one to watch and never the list of files to split.
# retire when: that spec's unit is retired, the read a reader takes in at once no longer its measure
c_python_files_over_one_read() {
  git ls-files -z -- '*.py' | xargs -0 -r stat -c '%s %n' \
    | awk '{ size = $1; sub(/^[0-9]+ /, ""); if (size > ($0 ~ /^tests\// ? 45000 : 60000)) n++ } END { print n + 0 }'
}
```
In `infra/scripts/count-list.sh`, the lines
```bash
  emit "hosts-off-the-fleets-alloy-version" c_hosts_off_the_fleets_alloy_version
```
read:
```bash
  emit "hosts-off-the-fleets-alloy-version" c_hosts_off_the_fleets_alloy_version
  emit "python-files-over-one-read" c_python_files_over_one_read
```
- [ ] **Step 3: The gate**, then the run, its own call — the direct readers `infra/scripts/consumers.sh --tests --direct infra/scripts/count-list.sh tests/test_count_list.py` lists:
```bash
uv run pytest tests/test_consumers_sh.py tests/test_converge_sh.py tests/test_count_list.py tests/test_guidance_guard.py tests/test_host_run_sh.py tests/test_infra_unattended_upgrades.py tests/test_message_citations.py tests/test_scripts_have_tests.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 4
```
Expected: `1086 passed`. Then the entry itself, its own call, `bash infra/scripts/count-list.sh python-files-over-one-read`: Expected `python-files-over-one-read	45` at `e1572efec`'s tree with this branch's files added, none of them past its proxy.
- [ ] **Step 4: Commit** `feat(scripts): count-list.sh counts the tracked Python files over one read`, by the message form above.
- [ ] **Step 5: Probe** each arm on the committed tree, its count first. The control of K1–K4 deletes the script, so the sourced function is gone; K5 mutates the test's own table, its control emptying `NOT_NAMED`.
| Arm | Count, its own call | Case |
|---|---|---|
| K1 | `grep -c -F -- '? 45000 : 60000)' infra/scripts/count-list.sh` | `read_count_holds` |
| K2 | `grep -c -F -- '? 45000 : 60000)' infra/scripts/count-list.sh` | `read_count_holds` |
| K3 | `grep -c -F -- 'if (size > (' infra/scripts/count-list.sh` | `read_count_holds` |
| K4 | `grep -c -F -- "git ls-files -z -- '*.py'" infra/scripts/count-list.sh` | `read_count_holds` |
| K5 | `grep -c -F -- ', "python-files-over-one-read"}' tests/test_count_list.py` | `corpus_names` |
```bash
infra/scripts/mutate-probe.sh --file infra/scripts/count-list.sh --control '1,$d' --mutation 's/? 45000 : 60000)/? 60000 : 60000)/' -- uv run pytest tests/test_count_list.py -k read_count_holds -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/count-list.sh --control '1,$d' --mutation 's/? 45000 : 60000)/? 45000 : 45000)/' -- uv run pytest tests/test_count_list.py -k read_count_holds -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/count-list.sh --control '1,$d' --mutation 's/if (size > (/if (size >= (/' -- uv run pytest tests/test_count_list.py -k read_count_holds -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/count-list.sh --control '1,$d' --mutation 's/git ls-files -z -- /git ls-files -z --cached --others -- /' -- uv run pytest tests/test_count_list.py -k read_count_holds -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file tests/test_count_list.py --control 's/^NOT_NAMED = .*/NOT_NAMED = set()/' --mutation 's/, "python-files-over-one-read"}$/}/' -- uv run pytest tests/test_count_list.py -k corpus_names -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Expected: each arm's last line `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 6: Commit the verdicts** `test(scripts): the read count's five probe arms, through infra/scripts/mutate-probe.sh`, by the Probes constraint.
### Task 5: Decisions log
- [ ] **Decisions log: none** — the branch is repository tooling, a tier rule, a reader form, a prover and a count, built on the owner's word recorded in the spec; it decides no phase's research or execution subject, so `iteration-closeout` takes no entry.
