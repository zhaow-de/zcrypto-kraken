# The large-files program's tooling: tier, consumers, the move-prover and the count Implementation Plan
> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
**Goal:** The carriage's first step (spec D8): `infra/scripts/tier.py` rates a module under `tests/` that imports the closure as full, `infra/scripts/consumers.sh --direct` reads a module directly under `tests/` in an import of its bare stem, `infra/scripts/move-prover.py` proves a commit a pure move of tests, and `infra/scripts/count-list.sh python-files-over-one-read` counts the tracked Python files past the one-read proxy, which the refine round reads as a number to watch.
**Architecture:** `tier.py`'s `is_test_code` widens the test rule to every `.py` file under `tests/` and names a helper's reason (spec D13); `consumers.sh`'s `direct_readers` adds one form for a module directly under `tests/` (spec D13); `move-prover.py` collects node ids, each with its fixtures and marks, in two clean checkouts, compares the changed Python files' top-level ASTs, and runs `consumers.sh --direct` over the paths the changed files name in both, following each test's reads through its file's top-level statements (spec D4); `count-list.sh` gains one entry, `tests/test_count_list.py` its case and its place in `NOT_NAMED`, and `.claude/skills/zcrypto-refine-rules/SKILL.md`'s Step 3 its place among the numbers to watch (spec D10).
**Tech Stack:** Python 3.14, pytest 9.2.0, bash, git 2.47, `infra/scripts/mutate-probe.sh`.
**Spec:** `docs/specs/00170-large-files-design.md`
**Tier** — `uv run python infra/scripts/tier.py --paths infra/scripts/tier.py tests/test_tier.py infra/scripts/consumers.sh tests/test_consumers_sh.py infra/scripts/move-prover.py tests/test_move_prover.py infra/scripts/count-list.sh tests/test_count_list.py .claude/skills/zcrypto-refine-rules/SKILL.md docs/specs/00170-large-files-design.md docs/plans/00170-large-files-tooling.md`, run at `e1572efec`:
```
tier: full
full .claude/skills/zcrypto-refine-rules/SKILL.md — under .claude/, read as a non-prose change
```
**Where the figures were measured.** Every figure below was measured with this file's fences applied, by a script that reads them from it, task by task to a detached scratch worktree at `e1572efec` under the branch worktree's `.tmp/fix/` (never pushed, removed before this plan's commit), each left fence of a replacement matching once where its step places it; each task's command run there with that tree's own `uv run`, as the order of a commit runs it, and each task committed there through the live hooks by the message forms below: Task 1's run read `32 passed in 3.33s`, Task 2's `2786 passed, 44 warnings in 135.50s (0:02:15)`, Task 3's `1166 passed in 8.78s`, Task 4's `1086 passed, 77 warnings in 26.36s` and Task 5's `10 passed in 0.84s`, and Task 4's `bash infra/scripts/count-list.sh python-files-over-one-read` printed `python-files-over-one-read	45`; `message-result-line` admitted all five task commits; every `grep -c` row of Tasks 2 to 4 printed `1` on its task's committed tree; each of those tasks' twenty-five arms printed `mutate-probe: KILLED (control proven, tree restored byte-identically)`, as Task 1's five, whose fences this measure left as they were, printed at the one before it; and `git rev-parse 'HEAD^{tree}'` after Task 5's commit printed `eced8ad4670b71c1341ba5e1520ff5c6d2cdd0b5`. A run's duration is the implementer's own; the counts are what each Expected line holds.
## Global Constraints
- The spec, `docs/specs/00170-large-files-design.md`, is the authority; where it is silent this plan rules, in *Rulings where the spec is silent*.
- The worktree is `/home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/large-files` (branch `feat/large-files-tooling`); every command runs with it as the working directory, and git takes `-C` that path. The main checkout is live.
- This workstation is the fleet host `zcrypto-ops`. No task converges, builds an image, pushes, pulls, calls an endpoint, or runs `ssh`, `docker`, `ansible-playbook`, `ansible-inventory`, `infra/ansible/scripts/converge.sh`, `infra/scripts/host-run.sh`, `infra/scripts/grafana-push.sh`, `infra/scripts/grafana-query.py` or `tests/test_grafana_push_sh.py`. No task touches `CLAUDE.md` or `.claude/` but Task 5, whose one edit to `.claude/skills/zcrypto-refine-rules/SKILL.md` rides its own `claude(skills)` commit.
- Before Task 1's first command, `mkdir -p .tmp/implementer .local/large-files-tooling`, its own call: every pytest run takes `--basetemp=.tmp/implementer/pt`.
- **The order of a commit:** write the task's files; `git -C <the worktree> add <every file the task creates or changes>`, its own call; the gate, `uv run pre-commit run --files <those files>`, re-run until clean, its rewrites staged; the task's test command, its own call, exactly as the task gives it, from the worktree's top level; `git -C <the worktree> add <those files>`, its own call; then the commit, its own call, through `git -C <the worktree> commit -F - <<'EOF'`. Nothing in the worktree changes between the test run and the commit, and the worktree holds no untracked file the commit leaves out: `message-result-line` refuses a line no run over the committed tree printed.
- **A message** says what changed, then names the test command on one line, exactly as it was run, in a code span, followed in the same paragraph by the result line it printed, pasted: `` `<the command>` — <its result line> ``. A command named but not run in that commit is written without its `uv run` launcher. Every message ends with `Co-Authored-By: Claude <actual executing model> <noreply@anthropic.com>`, the implementer's own model in place of the placeholder, and `Claude-Session: https://claude.ai/code/session_018eFiE9ZzjweN7A4N9yBCTV`. One state-changing git command per Bash call; never an amend, `--no-verify` or `git stash`.
- **Probes.** The tier is `full`, Task 5's file under `.claude/` raising it, which owes each guard probed through its own `-k` case (`.claude/skills/zcrypto-plan-review/references/implementer-contract.md`, *The probes*); this plan probes every new or changed case, each arm a task lists run as its own call on that task's committed tree through `infra/scripts/mutate-probe.sh`, exactly as the task's fence gives it. Before each arm, its own call, the pattern's count reads `1`: the `grep -c` line the arm's row gives. `: > .local/large-files-tooling/probes-task-<N>.txt` before a task's arms; after each arm, its own call, `cat >> .local/large-files-tooling/probes-task-<N>.txt <<'EOF'` appends three lines, pasted: the arm's id, its command as the fence gives it, and `printed: ` with the script's last line. A task's verdicts ride an empty commit through `git -C <the worktree> commit --allow-empty -F - <<'EOF'`, the subject the task names, its body the probes file pasted whole, then the trailers; its probe commands sit inside `infra/scripts/mutate-probe.sh` lines, which `message-result-line` does not read as a named command, the verdicts being its result.
- A comment or docstring stays only where a reader would act differently without it, and is correct. No string literal under `infra/scripts/` carries `spec <NNNNN>`, `D<N>`, `T<NNNN>`, `iter-<N>`, `Phase <N>` or `WP<N>` (`tests/test_internal_terms_not_operator_visible.py`); the fences below carry none.
## Rulings where the spec is silent
- **Names.** The prover is `infra/scripts/move-prover.py`, its test `tests/test_move_prover.py`, as `tests/test_scripts_have_tests.py` names a script's test; the count entry is `python-files-over-one-read`.
- **One `consumers.sh` for both trees.** The prover runs the `consumers.sh` beside itself in each checkout, so a branch that changes `consumers.sh` compares like with like; the before tree's own copy is not read.
- **How each tree collects.** `python -c <the view plugin> --collect-only -q --rootdir <tree>`, from the tree's top level, the plugin a string in the script that runs `pytest.main` and prints each item's node id, fixtures and marks, so one collection a side serves the ids, the marks and the view; that tree's `cli` is the one imported, under `ZCRYPTO_RERUN_SLOW=1`, so the slow ledger deselects nothing, and `PYTHONDONTWRITEBYTECODE=1`; an exit of 5, nothing collected, is an empty side.
- **Which paths the reader check reads.** The candidates are matched broadly, any tracked path unchanged by the commit whose file name, or a module's stem, or a package's directory, is a word of a changed Python file; the reach is matched strictly, a test's reached words spelling the path by its file name when no other tracked file carries it, else by every part of it. The broad match costs `consumers.sh` calls; the strict one keeps a shared file name, `main.yml`, from standing for every path that carries it.
- **What a test is, to the reach check.** A top-level function or class whose name opens `test` or `Test`; a helper is followed only as a statement a test reaches.
- **What a test reaches.** Its own statement; the statements of its file that cover every test of the file by sharing it — an autouse fixture, `pytestmark`, `setup_module`, `teardown_module`, `setup_function`, `teardown_function` and `pytest_generate_tests`, the script's `COVERING` with the autouse fixtures beside it; and each top-level statement one of those reads, in turn. A statement reads a name it loads, a parameter it takes, and a string, which is how `usefixtures` and `getfixturevalue` name a fixture; a string equal to no top-level name reaches nothing. The same file-sharing nets are what the view check sees on each item: an autouse fixture, `usefixtures` and a parameter in its fixtures, `pytestmark` in its marks, `setup_module` and `setup_function` as pytest's own autouse fixtures; a fixture taken by `getfixturevalue` is in no item's fixtures, so the view does not see it left behind and the parts' own run errors on it.
- **The count's thresholds are written twice**, in `count-list.sh` and in `tests/test_count_list.py`'s case, as the spec states them; neither reads the spec.
- **What a task writes is in the task, verbatim.** Nothing is written from a description.
## File structure
- Modify `infra/scripts/tier.py`: its docstring's two lines on tests, `is_test_code`, and four call sites. Modify `tests/test_tier.py`: four cases appended.
- Modify `infra/scripts/consumers.sh`: its header's `--direct` line and one form in `direct_readers`. Modify `tests/test_consumers_sh.py`: one case and its table appended.
- Create `infra/scripts/move-prover.py` and `tests/test_move_prover.py`.
- Modify `infra/scripts/count-list.sh`: `c_python_files_over_one_read` and its `emit`. Modify `tests/test_count_list.py`: `NOT_NAMED`, the corpus case's name and docstring, and one case.
- Modify `.claude/skills/zcrypto-refine-rules/SKILL.md`: Step 3's numbers to watch.
## Review Focus
1. The prover's reader check (spec D4): `test_a_moved_test_that_no_longer_names_its_subject_is_refused` holds a test that reaches its subject through its file's import, moved to a file that imports it through a helper module; `test_a_moved_test_that_takes_its_subject_through_a_fixture_is_refused` holds a fixture taken by a parameter and by `usefixtures`, and `test_a_test_moved_away_from_its_files_autouse_net_is_refused` one reached through the file's autouse net; `test_a_changed_test_file_that_stops_naming_a_path_loses_that_reader` holds a reader lost with no test moved; the spec's real move, the docker guard's three tests, reads `PROVEN` with one reader gained.
2. The prover's other checks and its refusals of its input: a changed body (`ast`), a dropped test (`ids`), an autouse net or a `pytestmark` left behind (`view`), an `--allow` or an `--allow-mark` that names nothing, a dirty checkout, a before tree not at the commit's first parent, a commit that changes no file.
3. `tier.py`'s reach: six modules directly under `tests/` read full from this branch on, `tests/conftest.py` among them (spec D13); a helper importing no production module stays light.
4. `consumers.sh`'s new form gains four readers over the tree and loses none (spec *The measured basis*); `tests/deep/widget_fixtures.py`, read in `tests/test_imports_deep.py`, holds that a deeper module keeps its dotted form alone, and `NOTES.txt` that a path which is no module under `tests/` takes no bare form.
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
# A module directly under tests/ that pytest's prepend import mode also loads by its bare stem, beside a deeper module
# and a file that is no module.
_BARE = {
    "tests/widget_fixtures.py": "WIDGET = 1\n",
    "tests/test_widget_reads.py": "X = 1\n",
    "tests/test_imports_bare.py": "import widget_fixtures\n",
    "tests/test_from_bare.py": "from widget_fixtures import WIDGET\n",
    "tests/test_from_bare_paren.py": "from test_widget_reads import (\n    X,\n)\n",
    "tests/test_names_the_word.py": "NAME = 'widget_fixtures'  # import widget_fixtures_two\n",
    "tests/test_imports_longer.py": "import widget_fixtures_two\nfrom widget_fixtures.sub import y\n",
    "tests/test_imports_deep.py": "import deep.widget_fixtures\n",
    "tests/deep/widget_fixtures.py": "",
    "NOTES.txt": "a\n",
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
    assert _direct(repo, "NOTES.txt") == []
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
| C3 | `grep -c -x -F -- '  if [[ "$path" == tests/*.py && "${path#tests/}" != */* ]]; then' infra/scripts/consumers.sh` | `imported_by_its_bare_stem` |
| C4 | `grep -c -x -F -- '  if [[ "$path" == tests/*.py && "${path#tests/}" != */* ]]; then' infra/scripts/consumers.sh` | `imported_by_its_bare_stem` |
```bash
infra/scripts/mutate-probe.sh --file infra/scripts/consumers.sh --control '1,$d' --mutation 's|^  if \[\[ "\$path" == tests/\*\.py && "\${path#tests/}" != \*/\* \]\]; then$|  if false; then|' -- uv run pytest tests/test_consumers_sh.py -k imported_by_its_bare_stem -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/consumers.sh --control '1,$d' --mutation '/mod#tests\./s/(\[^\[:alnum:\]_.\]|\$)//' -- uv run pytest tests/test_consumers_sh.py -k imported_by_its_bare_stem -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/consumers.sh --control '1,$d' --mutation 's|^  if \[\[ "\$path" == tests/\*\.py && |  if [[ |' -- uv run pytest tests/test_consumers_sh.py -k imported_by_its_bare_stem -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/consumers.sh --control '1,$d' --mutation 's| && "\${path#tests/}" != \*/\* \]\]; then$| ]]; then|' -- uv run pytest tests/test_consumers_sh.py -k imported_by_its_bare_stem -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Expected: each arm's last line `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 6: Commit the verdicts** `test(scripts): consumers.sh's four probe arms, through infra/scripts/mutate-probe.sh`, by the Probes constraint.
### Task 3: `move-prover.py` proves a commit a pure move of tests (spec D4)
**Files:**
- Create: `infra/scripts/move-prover.py`
- Test: `tests/test_move_prover.py` (create)
**Interfaces:**
- Consumes: Task 2's `consumers.sh`, beside the script.
- Produces: `uv run python infra/scripts/move-prover.py <before> <after> [--allow <path>::<name>]... [--allow-mark <mark>]...`, rc 0 proven, 1 refused, 2 unprovable; each split's move commit runs it (spec D12).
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


def _prove(before: pathlib.Path, after: pathlib.Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(_SCRIPT), str(before), str(after), *args], capture_output=True, text=True)


@pytest.fixture
def moved(request: pytest.FixtureRequest, tmp_path: pathlib.Path):
    """A repository whose base holds `tests/test_big.py`, `_BIG` or the text a case parametrizes this fixture with, and
    a detached worktree at the base; the call returned writes files over the base, commits them unless told not to,
    and runs the prover between the two."""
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
            "tests/test_big.py": getattr(request, "param", _BIG),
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
        return _prove(tmp_path / "before", repo, *args)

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
    assert "  - view: test_two before the move: fixtures ['_net'], marks ['slow']" in lines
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
    stale = moved({}, "--allow-mark", "retired", commit=False)
    assert stale.returncode == 2 and "--allow-mark names no mark the changed tests carry: retired" in stale.stderr, stale.stderr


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
```
- [ ] **Step 2: The script.** Create `infra/scripts/move-prover.py`:
```python
#!/usr/bin/env python3
"""Proves a commit a pure move of tests, by four checks over the two trees it joins.

    uv run python infra/scripts/move-prover.py <before> <after> [--allow <path>::<name>]... [--allow-mark <mark>]...

<before> and <after> are clean checkouts of one repository, a detached worktree at the commit's first parent and
the checkout at the commit; the change read is `git diff --no-renames <before HEAD> <after HEAD>`.
  ids      the node ids `pytest --collect-only` collects from the changed test files, each with its file part
           dropped, are one multiset on both sides
  view     each of those ids keeps the fixtures pytest resolves for it and the marks it carries, which is how a
           net its file covered it with -- an autouse fixture, `pytestmark`, `setup_module` -- shows; a mark
           --allow-mark names is left out and listed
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
import sys

import pytest


class View:
    def pytest_collection_finish(self, session):
        for item in session.items:
            marks = sorted({{m.name for m in item.iter_markers()}})
            print({_ITEM!r} + json.dumps([item.nodeid, sorted(getattr(item, "fixturenames", ())), marks]), flush=True)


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
    if unmarked := allow_marks - {m for side in view for _, _, k in side for m in k}:
        raise Unprovable(f"--allow-mark names no mark the changed tests carry: {', '.join(sorted(unmarked))}")
    seen = [collections.Counter((i.split("::", 1)[1], f, tuple(sorted(set(k) - allow_marks))) for i, f, k in s) for s in view]
    if seen[0] != seen[1]:
        for when, odd in (("before", seen[0] - seen[1]), ("after", seen[1] - seen[0])):
            refused += [
                f"view: {i} {when} the move: fixtures {list(f)}, marks {list(k)}" for i, f, k in sorted(odd.elements())[:20]
            ]
    lines.append(f"view: {sum(seen[0].values())} id(s) compared" + "".join(f"; allowed mark {m}" for m in sorted(allow_marks)))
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
```
Then `chmod +x infra/scripts/move-prover.py`, its own call, as the other scripts under `infra/scripts/` are.
- [ ] **Step 3: The gate**, then the run, its own call — the direct reader `infra/scripts/consumers.sh --tests --direct infra/scripts/move-prover.py tests/test_move_prover.py` lists, with the two walkers that judge a new script, `tests/test_scripts_have_tests.py` and `tests/test_internal_terms_not_operator_visible.py`:
```bash
uv run pytest tests/test_move_prover.py tests/test_scripts_have_tests.py tests/test_internal_terms_not_operator_visible.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 4
```
Expected: `1166 passed`.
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
| M9 | `grep -c -x -F -- '    if seen[0] != seen[1]:' infra/scripts/move-prover.py` | `autouse_net` |
| M10 | `grep -c -F -- 'tuple(sorted(set(k) - allow_marks))' infra/scripts/move-prover.py` | `pytestmark` |
| M11 | `grep -c -F -- 'raise Unprovable(f"--allow-mark names no mark' infra/scripts/move-prover.py` | `pytestmark` |
| M12 | `grep -c -x -F -- '            if isinstance(n, (ast.Name, ast.arg)) or (isinstance(n, ast.Constant) and isinstance(n.value, str))' infra/scripts/move-prover.py` | `through_a_fixture and parameter` |
| M13 | `grep -c -x -F -- '            if isinstance(n, (ast.Name, ast.arg)) or (isinstance(n, ast.Constant) and isinstance(n.value, str))' infra/scripts/move-prover.py` | `through_a_fixture and usefixtures` |
| M14 | `grep -c -x -F -- '                said = reached(top, [name, *every_test])' infra/scripts/move-prover.py` | `autouse_net` |
| M15 | `grep -c -F -- 'if _git(after, "rev-list", "--parents", "-n", "1", head).split()[1:2] != [base]:' infra/scripts/move-prover.py` | `first_parent` |
| M16 | `grep -c -x -F -- '    if not changed:' infra/scripts/move-prover.py` | `changes_no_file` |
```bash
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/^    if rest\[0\] != rest\[1\]:$/    if False:/' -- uv run pytest tests/test_move_prover.py -k dropped -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/^    if kept\[0\] != kept\[1\]:$/    if False:/' -- uv run pytest tests/test_move_prover.py -k body_changed -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/^        if lost := read\[0\]\[subject\] - now:$/        if lost := set():/' -- uv run pytest tests/test_move_prover.py -k stops_naming -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/^                    for g in sorted(homes\[name, dump\] - read\[1\]\[s\]):$/                    for g in []:/' -- uv run pytest tests/test_move_prover.py -k no_longer_names -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/^        todo += \[n for n in reads - seen if n in top\]$/        todo += []/' -- uv run pytest tests/test_move_prover.py -k no_longer_names -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/raise Unprovable(f"--allow names no statement/print(f"--allow names no statement/' -- uv run pytest tests/test_move_prover.py -k allowed_statement -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/ if (p, n) not in allow) for side in every\]/) for side in every]/' -- uv run pytest tests/test_move_prover.py -k allowed_statement -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/^    if _git(root, "status", "--porcelain"):$/    if False:/' -- uv run pytest tests/test_move_prover.py -k checkout_with_changes -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/^    if seen\[0\] != seen\[1\]:$/    if False:/' -- uv run pytest tests/test_move_prover.py -k autouse_net -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/tuple(sorted(set(k) - allow_marks))/k/' -- uv run pytest tests/test_move_prover.py -k pytestmark -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/raise Unprovable(f"--allow-mark names no mark/print(f"--allow-mark names no mark/' -- uv run pytest tests/test_move_prover.py -k pytestmark -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/^            if isinstance(n, (ast.Name, ast.arg)) or /            if isinstance(n, ast.Name) or /' -- uv run pytest tests/test_move_prover.py -k "through_a_fixture and parameter" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/^\(            if isinstance(n, (ast.Name, ast.arg))\) or (isinstance(n, ast.Constant) and isinstance(n.value, str))$/\1/' -- uv run pytest tests/test_move_prover.py -k "through_a_fixture and usefixtures" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/^                said = reached(top, \[name, \*every_test\])$/                said = reached(top, [name])/' -- uv run pytest tests/test_move_prover.py -k autouse_net -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/if _git(after, "rev-list", "--parents", "-n", "1", head).split()\[1:2\] != \[base\]:/if False:/' -- uv run pytest tests/test_move_prover.py -k first_parent -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/^    if not changed:$/    if False:/' -- uv run pytest tests/test_move_prover.py -k changes_no_file -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Expected: each arm's last line `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 6: Commit the verdicts** `test(scripts): move-prover.py's sixteen probe arms, through infra/scripts/mutate-probe.sh`, by the Probes constraint.
### Task 4: `count-list.sh` counts the tracked Python files past the one-read proxy (spec D10)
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
    under = {"tests/test_under.py": 44_999, "tests/under_fixtures.py": 44_999, "cli/under.py": 59_999, "tests/test_page.md": 90_000}
    assert _over_one_read(repo, under) == "0"
    (repo / "cli" / "untracked.py").write_text("x" * 90_000)
    at = {"tests/test_at.py": 45_000, "tests/at_fixtures.py": 45_000, "cli/at.py": 60_000, "infra/scripts/below.py": 59_999}
    assert _over_one_read(repo, at) == "3"
```
- [ ] **Step 2: The entry.** In `infra/scripts/count-list.sh`, the lines
```bash
c_hosts_off_the_fleets_alloy_version() { uv run python infra/scripts/alloy-version.py off-fleet; }
```
read:
```bash
c_hosts_off_the_fleets_alloy_version() { uv run python infra/scripts/alloy-version.py off-fleet; }

# The tracked Python files past docs/specs/00170-large-files-design.md's one-read proxy: 45,000 bytes or more under
# tests/ and 60,000 or more elsewhere, the sizes under which that spec owes no measure for tests and for logic; a
# data-heavy module elsewhere is read as logic here, and a file past the proxy and under a measured read counts too, so
# the number is one to watch and never the list of files to split.
# retire when: that spec's unit is retired, the read a reader takes in at once no longer its measure
c_python_files_over_one_read() {
  git ls-files -z -- '*.py' | xargs -0 -r stat -c '%s %n' \
    | awk '{ size = $1; sub(/^[0-9]+ /, ""); if (size >= ($0 ~ /^tests\// ? 45000 : 60000)) n++ } END { print n + 0 }'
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
Expected: `1086 passed`. Then the entry itself, its own call, `bash infra/scripts/count-list.sh python-files-over-one-read`: Expected `python-files-over-one-read	45` at `e1572efec`'s tree with this branch's files added, none of them newly past its proxy: `tests/test_count_list.py`, 51686 bytes at the base, is past it already and stays counted.
- [ ] **Step 4: Commit** `feat(scripts): count-list.sh counts the tracked Python files past the one-read proxy`, by the message form above.
- [ ] **Step 5: Probe** each arm on the committed tree, its count first. The control of K1–K4 deletes the script, so the sourced function is gone; K5 mutates the test's own table, its control emptying `NOT_NAMED`.
| Arm | Count, its own call | Case |
|---|---|---|
| K1 | `grep -c -F -- '? 45000 : 60000)' infra/scripts/count-list.sh` | `read_count_holds` |
| K2 | `grep -c -F -- '? 45000 : 60000)' infra/scripts/count-list.sh` | `read_count_holds` |
| K3 | `grep -c -F -- 'if (size >= (' infra/scripts/count-list.sh` | `read_count_holds` |
| K4 | `grep -c -F -- "git ls-files -z -- '*.py'" infra/scripts/count-list.sh` | `read_count_holds` |
| K5 | `grep -c -F -- ', "python-files-over-one-read"}' tests/test_count_list.py` | `corpus_names` |
```bash
infra/scripts/mutate-probe.sh --file infra/scripts/count-list.sh --control '1,$d' --mutation 's/? 45000 : 60000)/? 60000 : 60000)/' -- uv run pytest tests/test_count_list.py -k read_count_holds -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/count-list.sh --control '1,$d' --mutation 's/? 45000 : 60000)/? 45000 : 45000)/' -- uv run pytest tests/test_count_list.py -k read_count_holds -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/count-list.sh --control '1,$d' --mutation 's/if (size >= (/if (size > (/' -- uv run pytest tests/test_count_list.py -k read_count_holds -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/count-list.sh --control '1,$d' --mutation 's/git ls-files -z -- /git ls-files -z --cached --others -- /' -- uv run pytest tests/test_count_list.py -k read_count_holds -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file tests/test_count_list.py --control 's/^NOT_NAMED = .*/NOT_NAMED = set()/' --mutation 's/, "python-files-over-one-read"}$/}/' -- uv run pytest tests/test_count_list.py -k corpus_names -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Expected: each arm's last line `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 6: Commit the verdicts** `test(scripts): the read count's five probe arms, through infra/scripts/mutate-probe.sh`, by the Probes constraint.
### Task 5: The refine round reads the count as a number to watch (spec D10)
**Files:**
- Modify: `.claude/skills/zcrypto-refine-rules/SKILL.md`
- [ ] **Step 1: The exception.** In `.claude/skills/zcrypto-refine-rules/SKILL.md`, the lines
```markdown
- **A non-zero count is a finding**, except where zero is not the healthy value: `prose-chars` and `ambient-bytes`, numbers to watch; `pinned-leaves-the-edge-renders`, the client PEMs the edge renders, healthy at 1; a value that reads `N passed`, a passing suite; `claude-commits-since-the-round-closed`, a state of the moment rather than a violation; and `operator-term-surfaces`' second value, which counts every commit whose diff touches `_WP_CARRIERS` — prose that merely names the allowlist moves it as surely as an edit to it, so read those diffs before calling a rise a widening. A separate set is `tests/test_count_list.py`'s `NOT_NAMED`, the entries no corpus line cites; it overlaps this one and is not it. Resolve a finding in the round: fix the practice, narrow the rule, or delete the rule.
```
read:
```markdown
- **A non-zero count is a finding**, except where zero is not the healthy value: `prose-chars`, `ambient-bytes` and `python-files-over-one-read`, numbers to watch; `pinned-leaves-the-edge-renders`, the client PEMs the edge renders, healthy at 1; a value that reads `N passed`, a passing suite; `claude-commits-since-the-round-closed`, a state of the moment rather than a violation; and `operator-term-surfaces`' second value, which counts every commit whose diff touches `_WP_CARRIERS` — prose that merely names the allowlist moves it as surely as an edit to it, so read those diffs before calling a rise a widening. A separate set is `tests/test_count_list.py`'s `NOT_NAMED`, the entries no corpus line cites; it overlaps this one and is not it. Resolve a finding in the round: fix the practice, narrow the rule, or delete the rule.
```
- [ ] **Step 2: The gate**, then the run, its own call — `infra/scripts/consumers.sh --tests --direct .claude/skills/zcrypto-refine-rules/SKILL.md` lists none, so the walker that reads every skill file's citations runs:
```bash
uv run pytest tests/test_guidance_refs_resolve.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 4
```
Expected: `10 passed`.
- [ ] **Step 3: Commit** `claude(skills): the refine round reads python-files-over-one-read as a number to watch`, the file alone in it, by the message form above; a skill's body is not the always-loaded set, so the message states no ambient growth. No guard changes, so no arm.
### Task 6: Decisions log
- [ ] **Decisions log: none** — the branch is repository tooling, a tier rule, a reader form, a prover and a count, built on the owner's word recorded in the spec; it decides no phase's research or execution subject, so `iteration-closeout` takes no entry.
