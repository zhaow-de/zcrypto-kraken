# Python 3.15's features applied where they leave behaviour unchanged Implementation Plan
> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
**Goal:** Unpacking in comprehensions at the 82 sites under `cli/` and `tests/` the AST rule finds, `sentinel` at the 3 module-level identity sentinels under `tests/`, and `bytearray.take_bytes()` at `cli/vintage/fetch.py`'s one site, with no result any test reads moved.
**Architecture:** A `language_version` pin on the commit gate's `debug-statements` hook lands first, so the shared git hook parses the new forms (spec D1). One rewrite script, run from the implementer's scratch and never committed, lists the comprehension sites, compares the list with the one this plan carries, rewrites them and lists again (spec D1); four one-line replacements carry D2 and D3. No guard is added (D4).
**Tech Stack:** Python 3.15, pytest, ruff 0.17.6.
**Spec:** `docs/specs/00172-python-315-features-design.md`
**Tier** — `uv run python infra/scripts/tier.py --paths <the 61 files the tasks change>`:
```
tier: full
full cli/engine/cycle.py — under cli/engine/, read as a non-prose change
full cli/engine/feeders.py — under cli/engine/, read as a non-prose change
full cli/engine/soak.py — under cli/engine/, read as a non-prose change
full cli/portfolio/crossfreq_system.py — in the engine's and capture's load-time closure, cli.engine.command > cli.portfolio.crossfreq_system, read as a non-prose change
full cli/validation/cpcv.py — in the engine's and capture's load-time closure, cli.engine.command > cli.portfolio.crossfreq_system > cli.alpha > cli.alpha.killbar > cli.validation > cli.validation.cpcv, read as a non-prose change
full cli/validation/pbo.py — in the engine's and capture's load-time closure, cli.engine.command > cli.portfolio.crossfreq_system > cli.alpha > cli.alpha.killbar > cli.validation > cli.validation.pbo, read as a non-prose change
full tests/test_alpha_b1_exit.py — a test importing cli.alpha.a1, read as a non-prose change
full tests/test_alpha_b2.py — a test importing cli.alpha.b1, read as a non-prose change
full tests/test_archive_reconcile.py — a test importing cli.capture.errors, read as a non-prose change
full tests/test_costs_ladder.py — a test importing cli.validation.bootstrap, read as a non-prose change
full tests/test_count_list.py — a test reaching cli.config through its helpers, tests/test_count_list.py > tests/skip_gates.py > cli.config, read as a non-prose change
full tests/test_decisions_log_ties.py — a test importing cli.registry, read as a non-prose change
full tests/test_engine_concordance.py — a test importing cli.engine, read as a non-prose change
full tests/test_engine_cycle.py — a test importing cli.config, read as a non-prose change
full tests/test_infra_alert_rules.py — a test importing cli.engine.store, read as a non-prose change
full tests/test_infra_hc_role.py — a test reaching cli.config through its helpers, tests/test_infra_hc_role.py > tests/test_infra_alloy_stages.py > tests/skip_gates.py > cli.config, read as a non-prose change
full tests/test_infra_onchain_templates.py — a test importing cli.capture.command, read as a non-prose change
full tests/test_infra_vintage_record_template.py — a test importing cli.logging.formatters, read as a non-prose change
full tests/test_ops_daily_classify_hosts.py — a test importing cli.engine.command, read as a non-prose change
full tests/test_registry_replay.py — a test importing cli.registry.observed, read as a non-prose change
full tests/test_research_b1_hourly_exit.py — a test importing cli.alpha, read as a non-prose change
full tests/test_research_b2_basis.py — a test importing cli.portfolio.crossfreq_system, read as a non-prose change
full tests/test_research_b2_full_basis.py — a test importing cli.alpha.b1, read as a non-prose change
full tests/test_research_c1_maker_fill_reading_basis.py — a test importing cli.registry.observed, read as a non-prose change
full tests/test_research_c1_maker_fill_reading.py — a test importing cli.registry.observed, read as a non-prose change
full tests/test_rolling_extend.py — a test importing cli.data.manifest, read as a non-prose change
full tests/test_trial_registry_provenance.py — a test importing cli.registry, read as a non-prose change
full tests/test_validation_cpcv.py — a test importing cli.validation, read as a non-prose change
full tests/test_vintage_record.py — a test importing cli.capture.command, read as a non-prose change
```
**Where the figures were measured.** The site list and the counts below were measured at `94673ce0f` with the runtime on 3.15.2; the script was run whole against a detached copy of that commit: every site rewrote, every file compiled, a second listing printed `sites 0`, and `ruff format cli tests` printed `6 files reformatted, 668 files left unchanged`.
## Global Constraints
- The spec, `docs/specs/00172-python-315-features-design.md`, is the authority, and a task that names one of its decisions reads it there; where it is silent this plan rules, in *Rulings where the spec is silent*.
- The worktree is `/home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/engine-arm-rc11` (branch `feat/engine-arm-2.0.0rc11.dev20261201`); every command runs with it as the working directory, and git takes `-C` that path. The main checkout is live.
- No task converges, builds an image, pushes, pulls or calls an endpoint, none reads `/mnt/zhao-crypto/`, a fleet host or a Kraken account export, and none runs `infra/scripts/grafana-push.sh` or `tests/test_grafana_push_sh.py`.
- Before Task 1's first command, `mkdir -p .tmp/implementer`, its own call: every pytest run takes `--basetemp=.tmp/implementer/pt`.
- No file under `infra/` changes: a bare `python3` older than 3.15 runs `infra/scripts/` (spec D1).
- **A replacement** is applied as the step gives it: the first fence after `Replace in <path>:` matches the file once, before the step, and is replaced whole by the fence after `with:`.
- **The order of a commit:** write the task's files; the gate, `uv run pre-commit run -a`, re-run until clean; `git -C <the worktree> add <every path the commit changes>`, its own call, the gate's rewrites among them; the task's test command, its own call, exactly as the task gives it; `git -C <the worktree> commit -F <a message file>`, its own call.
- **A message** says what changed, then names the test command on one line, exactly as it was run, in a code span, followed in the same paragraph by the result line it printed, pasted: `` `<the command>` — <its result line> ``. The test command runs over the staged tree: everything the commit changes is staged before it runs.
- A comment or docstring stays only where a reader would act differently without it, and is correct; this plan adds one, above Task 1's pin.
## Rulings where the spec is silent
- **The rewrite script lives in `.tmp/implementer/` and is never committed**: the sweep is one-shot, and a committed rewriter would be a tool nothing runs again.
- **The test command of a task is the direct readers of the files it changes**, computed by `infra/scripts/consumers.sh --tests --direct`, under `-m "not slow"` with the record replay deselected; a data-gated case among them skips where its dataset is absent, the rest of its file running, and the branch's data-gated run is the pull request's (`open-pr`).
- **`ruff format` runs over `cli` and `tests` after the rewrite**, and its result is part of Task 2's commit.
- **What a task writes is in the task, verbatim.** Nothing is written from a description.
- **The pin is proven by the hook's two readings, not a probe.** It moves the interpreter `debug-statements` runs on, not a rule the hook holds: Task 1 reads the hook under the shared git hook's own interpreter over a scratch file holding one starred comprehension, before the edit and after it.
- **A PEP 798 rewrite inside a test is not a guard change.** The new form is the nested one by the PEP's definition (D1), so an assertion it touches asserts what it asserted; Task 2 runs no probe, and its message says so without the verdict words.
- **T0225 is resolved and archived by the coordinator** in the branch's closing commits, after the attended pass's write-up (`zcrypto-bump-nautilus` Step 5), its resolution naming this plan's commits with the bump's; no task here touches it.
## File structure
- Task 1 modifies `.pre-commit-config.yaml`.
- Task 2 modifies the 57 files under `cli/` and `tests/` that hold a site of the list in its Step 2.
- Task 3 modifies `tests/test_infra_engine_arming.py`, `tests/test_registry_replay.py`, `tests/test_vintage_record.py` and `cli/vintage/fetch.py`.
## Review Focus
1. Nothing under `infra/` changes: the closed world D1 names is the directory.
2. Each rewrite is its nested form by PEP 798's definition: a two-generator comprehension, the inner loop unfiltered, synchronous and binding the bare name its element is; the operand parenthesized below `bitwise_or`; a generator's brackets kept.
3. D2's failure mode holds for each of the three sentinels.
4. `received` is read nowhere after `cli/vintage/fetch.py`'s take.
5. The pin is `debug-statements`' one change, and its comment names what it follows.
### Task 1: `debug-statements` on Python 3.15 (spec D1)
**Files:** `.pre-commit-config.yaml`.
- [ ] **Step 1: The red reading.** Each its own call:
```bash
printf 'x = [*y for y in [[1], [2]]]\n' > .tmp/implementer/pep798-probe.py
```
```bash
P="$(sed -n 's/^INSTALL_PYTHON=//p' "$(git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/engine-arm-rc11 rev-parse --git-common-dir)/hooks/pre-commit")"; [ -x "$P" ] || exit 1; "$P" -V; "$P" -m pre_commit run debug-statements --files .tmp/implementer/pep798-probe.py
```
Expected: `Python 3.14.6`, then `debug statements (python)` … `Failed` with `.tmp/implementer/pep798-probe.py - Could not parse ast`, exit 1. Any other output stops the task and goes to the controller.
- [ ] **Step 2: The pin.** Replace in `.pre-commit-config.yaml`:
```yaml
      - id: debug-statements
```
with:
```yaml
      - id: debug-statements
        # It parses every staged .py file: pinned to `.python-version`'s Python, which the main checkout's venv above can trail.
        language_version: python3.15
```
- [ ] **Step 3: The green reading.** Step 1's second command again, its own call. Expected: `Python 3.14.6`, then `debug statements (python)` … `Passed`, exit 0.
- [ ] **Step 4: The gate, then stage.** `uv run pre-commit run -a` until clean; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/engine-arm-rc11 add .pre-commit-config.yaml
```
- [ ] **Step 5: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests --direct .pre-commit-config.yaml 2>.tmp/implementer/consumers1.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task1-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 6: Commit.** The message, written to `.tmp/implementer/task1-msg.txt`: a subject `chore(config): debug-statements runs on Python 3.15, which the shared git hook's interpreter trails`; a body saying what the pin changes and pasting Step 1's and Step 3's readings of the hook, each with the interpreter line; then the Step 5 command with its file list from `.tmp/implementer/task1-tests.txt`, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
### Task 2: Unpacking in comprehensions at the 82 sites (spec D1)
**Files:** the 57 files under `cli/` and `tests/` that Step 2's list names.
- [ ] **Step 1: Write the rewrite script.** Create `.tmp/implementer/pep798.py`:
```python
"""PEP 798 sites: a list, set or generator comprehension of exactly two generators whose inner loop is
unfiltered, synchronous, binds a bare name, and whose element is that name. `list` prints each site and
its rewrite; `apply` rewrites them in place, innermost-last per file, and compiles each file on 3.15."""

import ast
import subprocess
import sys
from pathlib import Path

LOWER_THAN_BITWISE_OR = (ast.BoolOp, ast.Compare, ast.IfExp, ast.Lambda, ast.NamedExpr)


def _segment(src: str, node: ast.AST) -> str:
    return ast.get_source_segment(src, node)


def _starred(src: str, node: ast.expr) -> str:
    text = _segment(src, node)
    needs = isinstance(node, LOWER_THAN_BITWISE_OR) or (isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not))
    return f"*({text})" if needs else f"*{text}"


def sites(path: Path):
    src = path.read_text()
    tree = ast.parse(src)
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.ListComp, ast.SetComp, ast.GeneratorExp)):
            continue
        if len(node.generators) != 2:
            continue
        outer, inner = node.generators
        if inner.ifs or inner.is_async or outer.is_async:
            continue
        if not isinstance(inner.target, ast.Name) or not isinstance(node.elt, ast.Name) or node.elt.id != inner.target.id:
            continue
        body = f"{_starred(src, inner.iter)} for {_segment(src, outer.target)} in {_segment(src, outer.iter)}"
        body += "".join(f" if {_segment(src, cond)}" for cond in outer.ifs)
        old = _segment(src, node)
        if isinstance(node, ast.ListComp):
            new = f"[{body}]"
        elif isinstance(node, ast.SetComp):
            new = "{" + body + "}"
        else:
            # A generator's own parentheses may be a call's: keep whatever bracketed the original.
            new = f"({body})" if old.startswith("(") else body
        found.append((node.lineno, node.col_offset, node.end_lineno, node.end_col_offset, old, new))
    return found


def tracked() -> list[Path]:
    out = subprocess.run(["git", "ls-files", "--", "cli", "tests"], capture_output=True, text=True, check=True).stdout
    return [Path(p) for p in out.split() if p.endswith(".py")]


def main(mode: str) -> int:
    total = 0
    for path in tracked():
        found = sites(path)
        if not found:
            continue
        total += len(found)
        if mode == "list":
            for line, _col, _el, _ec, old, new in found:
                print(f"{path}:{line}\t{' '.join(old.split())}\t->\t{' '.join(new.split())}")
            continue
        lines = path.read_text().splitlines(keepends=True)
        offsets = [0]
        for chunk in lines:
            offsets.append(offsets[-1] + len(chunk.encode()))
        data = path.read_bytes()
        for line, col, end_line, end_col, old, new in sorted(found, key=lambda s: (s[0], s[1]), reverse=True):
            start = offsets[line - 1] + col
            end = offsets[end_line - 1] + end_col
            assert data[start:end].decode() == old, (path, line)
            data = data[:start] + new.encode() + data[end:]
        path.write_bytes(data)
        compile(data, str(path), "exec")
    print(f"sites {total}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
```
- [ ] **Step 2: List the sites and compare them with this plan's list.** Create `.tmp/implementer/pep798-expected.txt`:
```
cli/engine/cycle.py:270
cli/engine/feeders.py:55
cli/engine/soak.py:1310
cli/portfolio/crossfreq_system.py:601
cli/research/subjects.py:1638
cli/research/subjects.py:3687
cli/snapshot/command.py:47
cli/validation/cpcv.py:71
cli/validation/pbo.py:44
cli/validation/pbo.py:45
cli/vintage/table.py:329
tests/alloy_part.py:117
tests/alloy_part.py:96
tests/alloy_part.py:112
tests/alloy_part.py:322
tests/test_access_alloy_tag.py:64
tests/test_alloy_tag.py:113
tests/test_alloy_tag.py:54
tests/test_alpha_b1_exit.py:130
tests/test_alpha_b2.py:1114
tests/test_archive_reconcile.py:284
tests/test_archive_reconcile.py:285
tests/test_archive_reconcile.py:313
tests/test_cache_alloy_tag.py:64
tests/test_capture_alloy_tag.py:58
tests/test_ci_suite_scope.py:33
tests/test_ci_suite_scope.py:82
tests/test_config_selectors_are_parsed.py:104
tests/test_converge_sh.py:1185
tests/test_costs_ladder.py:184
tests/test_costs_ladder.py:142
tests/test_count_list.py:44
tests/test_decisions_log_ties.py:71
tests/test_decisions_log_ties.py:72
tests/test_decisions_log_ties.py:34
tests/test_engine_concordance.py:122
tests/test_engine_concordance.py:194
tests/test_engine_concordance.py:210
tests/test_engine_concordance.py:226
tests/test_engine_concordance.py:255
tests/test_engine_concordance.py:261
tests/test_engine_concordance.py:269
tests/test_engine_cycle.py:1105
tests/test_engine_cycle.py:1323
tests/test_hc_alloy_tag.py:58
tests/test_infra_access_and_tunnels.py:391
tests/test_infra_alert_rules.py:1546
tests/test_infra_alert_rules.py:1611
tests/test_infra_capture_site.py:827
tests/test_infra_converge_guards.py:666
tests/test_infra_edge_role.py:141
tests/test_infra_hc_role.py:635
tests/test_infra_mon_role.py:398
tests/test_infra_mon_role.py:632
tests/test_infra_node_common.py:541
tests/test_infra_onchain_templates.py:458
tests/test_infra_vintage_record_template.py:107
tests/test_internal_terms_not_operator_visible.py:278
tests/test_internal_terms_not_operator_visible.py:320
tests/test_kraken_window.py:57
tests/test_mon_alloy_tag.py:59
tests/test_ops_alloy_tag.py:57
tests/test_ops_daily_classify.py:765
tests/test_ops_daily_classify_hosts.py:43
tests/test_ops_daily_readers.py:216
tests/test_ops_daily_readers.py:826
tests/test_ops_docker_waits_for_resolver.py:144
tests/test_prune_host_images.py:106
tests/test_research_b1_hourly_exit.py:278
tests/test_research_b2_basis.py:66
tests/test_research_b2_full_basis.py:154
tests/test_research_c1_maker_fill_reading.py:128
tests/test_research_c1_maker_fill_reading_basis.py:335
tests/test_review_ledger.py:128
tests/test_rolling_extend.py:203
tests/test_rolling_extend.py:525
tests/test_trial_registry_provenance.py:304
tests/test_validation_cpcv.py:73
tests/test_vintage_record.py:1508
tests/test_vintage_sources.py:373
tests/vintage_fixtures.py:133
tests/vintage_fixtures.py:193
```
Run, its own call:
```bash
uv run python -I .tmp/implementer/pep798.py list > .tmp/implementer/pep798-sites.tsv
```
Expected on stderr: `sites 82`. Then, its own call:
```bash
cut -f1 .tmp/implementer/pep798-sites.tsv | diff - .tmp/implementer/pep798-expected.txt && echo SAME
```
Expected: `SAME`. Any other output stops the task: the tree has moved under the plan, and the list is re-derived by the plan's author, never edited here.
- [ ] **Step 3: Rewrite, format, list again.** Each its own call:
```bash
uv run python -I .tmp/implementer/pep798.py apply
```
Expected on stderr: `sites 82`, exit 0 (each file compiled after its rewrite).
```bash
uv run ruff format cli tests
```
Expected: `6 files reformatted, 668 files left unchanged`.
```bash
uv run python -I .tmp/implementer/pep798.py list
```
Expected: no stdout, `sites 0` on stderr.
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/engine-arm-rc11 diff --name-only | grep -v -E '^(cli|tests)/' | wc -l
```
Expected: `0`, exit 0.
- [ ] **Step 4: The gate, then stage.** `uv run pre-commit run -a` until clean, its own call each time; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/engine-arm-rc11 add -u cli tests
```
- [ ] **Step 5: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests --direct $(git diff --cached --name-only) 2>.tmp/implementer/consumers2.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task2-tests.txt; uv run pytest $T -m "not slow" -k 'not test_every_record_past_47_replays_at_head' -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`. A failure stops the task: a rewrite that moves a result is the spec's question, not a fix here.
- [ ] **Step 6: Commit.** The message, written to `.tmp/implementer/task2-msg.txt`: a subject `refactor: unpacking in comprehensions at 82 sites under cli and tests`, a body saying the AST rule's population, that nothing under `infra/` changed and that no probe ran, each rewrite being its nested form by PEP 798's definition, then the Step 5 command as `uv run pytest <the file list from .tmp/implementer/task2-tests.txt> -m "not slow" -k 'not test_every_record_past_47_replays_at_head' -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8`, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
### Task 3: `sentinel` at three sites and `take_bytes` at one (spec D2, D3)
**Files:** `tests/test_infra_engine_arming.py`, `tests/test_registry_replay.py`, `tests/test_vintage_record.py`, `cli/vintage/fetch.py`.
- [ ] **Step 1: The four replacements.**
Replace in `tests/test_infra_engine_arming.py`:
```python
_UNSET = object()  # so a test can pass record=None and mean it
```
with:
```python
_UNSET = sentinel("_UNSET")  # so a test can pass record=None and mean it
```
Replace in `tests/test_registry_replay.py`:
```python
_ABSENT = object()
```
with:
```python
_ABSENT = sentinel("_ABSENT")
```
Replace in `tests/test_vintage_record.py`:
```python
_MISSING = object()
```
with:
```python
_MISSING = sentinel("_MISSING")
```
Replace in `cli/vintage/fetch.py`:
```python
        answer = _Answer(attempt, response, failure, bytes(received) if complete else None)
```
with:
```python
        answer = _Answer(attempt, response, failure, received.take_bytes() if complete else None)
```
- [ ] **Step 2: The gate, then stage.** `uv run pre-commit run -a` until clean; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/engine-arm-rc11 add tests/test_infra_engine_arming.py tests/test_registry_replay.py tests/test_vintage_record.py cli/vintage/fetch.py
```
- [ ] **Step 3: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests --direct tests/test_infra_engine_arming.py tests/test_registry_replay.py tests/test_vintage_record.py cli/vintage/fetch.py 2>.tmp/implementer/consumers3.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task3-tests.txt; uv run pytest $T -m "not slow" -k 'not test_every_record_past_47_replays_at_head' -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: exactly one `failed`, `tests/test_infra_engine_arming.py::test_arming_backstop_reads_the_real_committed_files` — the arming backstop refusing the pin `2.0.0rc11.dev20261201`, whose attended order-semantics pass is not yet recorded — and every other case passed or skipped, `tests/test_registry_replay.py`'s data-gated case among the skipped; at this plan's base the command printed `1 failed, 344 passed, 1 skipped`. Any other failure stops the task. No task edits `cli/engine/order-semantics-verified.json`: only the attended pass records a version there.
- [ ] **Step 4: Commit.** Subject `refactor: sentinel for three test sentinels, take_bytes for the vintage fetch body`; the body names the four sites and how each sentinel is compared, as D2's failure mode states it, and the one known failure with its cause; the Step 3 command with its file list from `.tmp/implementer/task3-tests.txt`, in a code span, and its result line; the trailers. Commit, its own call.
Decisions log: none — the sweep decides code form only; the branch's decisions on rung 3's subject (the bump's timing and its submission recovery policy) are the bump's, written by its write-up.
