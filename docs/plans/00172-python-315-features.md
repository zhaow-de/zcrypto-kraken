# Python 3.15's features applied where they leave behaviour unchanged Implementation Plan
> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
**Goal:** Unpacking in comprehensions at the 82 sites under `cli/` and `tests/` the AST rule finds, `sentinel` at the 3 module-level identity sentinels under `tests/`, and `bytearray.take_bytes()` at `cli/vintage/fetch.py`'s one site, with no result any test reads moved; and the `/usr/bin/python3` load test holding `infra/scripts/host_run_sh.py` and `infra/scripts/cache-prefix-clear.py` beside the converge gate (spec D5).
**Architecture:** A `language_version` pin on the commit gate's `debug-statements` hook lands first, so the shared git hook parses the new forms (spec D1), proven by `infra/scripts/mutate-probe.sh`. One rewrite script, run from the implementer's scratch and never committed, lists the comprehension sites, compares the list with the one this plan carries, rewrites them and lists again (spec D1); four one-line replacements carry D2 and D3. Last, `tests/test_kraken_window.py`'s load under `/usr/bin/python3` takes the two scripts (D5), proven by the same script; the sweep adds no other guard (D4).
**Tech Stack:** Python 3.15, pytest, ruff 0.17.6, `infra/scripts/mutate-probe.sh`.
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
**Where the figures were measured.** The site list and the counts below were measured at `94673ce0f` with the runtime on 3.15.2; the script was run whole against a detached copy of that commit: every site rewrote, every file compiled, a second listing printed `sites 0`, and `ruff format cli tests` printed `6 files reformatted, 668 files left unchanged`. Task 1's fences were applied to a detached scratch worktree at `4bf9a9602` and Task 4's to one at `583da1f65`, each committed there through the commit hooks: Task 4's command read `55 passed`, and Task 1's arm and Task 4's two arms each printed `mutate-probe: KILLED (control proven, tree restored byte-identically)`; Task 2's rewrite of `tests/test_kraken_window.py` touches line 57 alone, neither of Task 4's anchors.
## Global Constraints
- The spec, `docs/specs/00172-python-315-features-design.md`, is the authority, and a task that names one of its decisions reads it there; where it is silent this plan rules, in *Rulings where the spec is silent*.
- The worktree is `/home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/engine-arm-rc11` (branch `feat/engine-arm-2.0.0rc11.dev20261201`); every command runs with it as the working directory, and git takes `-C` that path. The main checkout is live.
- No task converges, builds an image, pushes, pulls or calls an endpoint, none reads `/mnt/zhao-crypto/`, a fleet host or a Kraken account export, and none runs `infra/scripts/grafana-push.sh` or `tests/test_grafana_push_sh.py`.
- Before Task 1's first command, `mkdir -p .tmp/implementer`, its own call: every pytest run takes `--basetemp=.tmp/implementer/pt`.
- No file under `infra/` changes: a bare `python3` older than 3.15 runs `infra/scripts/` (spec D1). Task 4's arms mutate two of its scripts, and `infra/scripts/mutate-probe.sh` restores each byte-identically.
- **A replacement** is applied as the step gives it: the first fence after `Replace in <path>:` matches the file once, before the step, and is replaced whole by the fence after `with:`.
- **The order of a commit:** write the task's files; the gate, `uv run pre-commit run -a`, re-run until clean; `git -C <the worktree> add <every path the commit changes>`, its own call, the gate's rewrites among them; the task's test command, its own call, exactly as the task gives it; `git -C <the worktree> commit -F <a message file>`, its own call.
- **A message** says what changed, then names the test command on one line, exactly as it was run, in a code span, followed in the same paragraph by the result line it printed, pasted: `` `<the command>` — <its result line> ``. The test command runs over the staged tree: everything the commit changes is staged before it runs.
- A comment or docstring stays only where a reader would act differently without it, and is correct; this plan adds three: the comment on Task 1's pin, and Task 4's comment above `_LOAD_BY_PATH` and its new test's docstring.
- **Probes** (the tier is `full`): each arm a task lists runs as its own call on that task's committed tree, the script refusing a dirty one, exactly as the fence gives it. `: > .tmp/implementer/probes-task-<N>.txt` before a task's arms; after each arm, its own call, `cat >> .tmp/implementer/probes-task-<N>.txt <<'EOF'` appends three lines, pasted: the arm's id, its command as the fence gives it, and `printed: ` with the script's last line. An arm whose last line is not `mutate-probe: KILLED (control proven, tree restored byte-identically)` stops the task, and no verdict is committed. The verdicts ride an empty commit, `git -C <the worktree> commit --allow-empty -F .tmp/implementer/task<N>-probes-msg.txt`, its own call: the subject the task names, the probes file pasted whole as the body, then the trailers; it names no test run, the verdicts being its result.
## Rulings where the spec is silent
- **The rewrite script lives in `.tmp/implementer/` and is never committed**: the sweep is one-shot, and a committed rewriter would be a tool nothing runs again.
- **The test command of a task is the direct readers of the files it changes**, computed by `infra/scripts/consumers.sh --tests --direct`, under `-m "not slow"` with the record replay deselected by `-k 'not test_every_record_past_47_replays_at_head'` in every task; a data-gated case among them skips where its dataset is absent, the rest of its file running. The branch's data-gated run is the pull request's (`open-pr`), which never replays a record: the replay of every record over the rewritten research and validation sites, the Goal's record-replay reader, is the nightly `zcrypto-data-gated-tests.timer` run at the data-bearing checkout's HEAD, once the merge is in it.
- **`ruff format` runs over `cli` and `tests` after the rewrite**, and its result is part of Task 2's commit.
- **What a task writes is in the task, verbatim.** Nothing is written from a description.
- **The pin is a hook change, so CLAUDE.md's probe rule binds it** (the controller's ruling): it is proven with `infra/scripts/mutate-probe.sh`, never by hand readings — the control deleting the pin, the probe running pre-commit's `debug-statements` under the shared git hook's interpreter, `/home/zhaow/Projects/zcrypto-kraken/.venv/bin/python3 -m pre_commit`, over Task 1's file holding one starred comprehension. The arm runs on Task 1's committed tree, and its verdict rides the commit after Task 1's (*Probes*).
- **Task 4 is an owner-directed fold-in**, the owner's word of 2026-12-01 (17:58:34Z) (spec D5), and the pull request's body names it as one.
- **A PEP 798 rewrite inside a test is not a guard change.** The new form is the nested one by the PEP's definition (D1), so an assertion it touches asserts what it asserted; Task 2 runs no probe, and its message says so without the verdict words.
- **T0225 is resolved and archived by the coordinator** in the branch's closing commits, after the attended pass's write-up (`zcrypto-bump-nautilus` Step 5), its resolution naming this plan's commits with the bump's; no task here touches it.
## File structure
- Task 1 modifies `.pre-commit-config.yaml`.
- Task 2 modifies the 57 files under `cli/` and `tests/` that hold a site of the list in its Step 2.
- Task 3 modifies `tests/test_infra_engine_arming.py`, `tests/test_registry_replay.py`, `tests/test_vintage_record.py` and `cli/vintage/fetch.py`.
- Task 4 modifies `tests/test_kraken_window.py`, one of Task 2's 57, so the tasks change 61 files in all.
## Review Focus
1. Nothing under `infra/` changes: the closed world D1 names is the directory.
2. Each rewrite is its nested form by PEP 798's definition: a two-generator comprehension, the inner loop unfiltered, synchronous and binding the bare name its element is; the operand parenthesized below `bitwise_or`; a generator's brackets kept.
3. D2's failure mode holds for each of the three sentinels.
4. `received` is read nowhere after `cli/vintage/fetch.py`'s take.
5. The pin is `debug-statements`' one change, its comment states what moves it and what drops it, and its arm kills.
6. Task 4's load registers the module in `sys.modules`, so the two scripts' dataclasses build under it; `infra/scripts/merge-gate.py` stays outside the test (spec D5).
### Task 1: `debug-statements` on Python 3.15 (spec D1)
**Files:** `.pre-commit-config.yaml`.
- [ ] **Step 1: The probe's file and interpreter.** Each its own call:
```bash
printf 'x = [*y for y in [[1], [2]]]\n' > .tmp/implementer/pep798-probe.py
```
```bash
sed -n 's/^INSTALL_PYTHON=//p' "$(git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/engine-arm-rc11 rev-parse --git-common-dir)/hooks/pre-commit"; /home/zhaow/Projects/zcrypto-kraken/.venv/bin/python3 -V
```
Expected: `/home/zhaow/Projects/zcrypto-kraken/.venv/bin/python3`, then `Python 3.14.6`: the shared git hook's interpreter, which Step 6's arm runs, trails `.python-version`. Any other output stops the task and goes to the controller.
- [ ] **Step 2: The pin.** Replace in `.pre-commit-config.yaml`:
```yaml
      - id: debug-statements
```
with:
```yaml
      - id: debug-statements
        # It parses every staged .py file under the shared git hook's interpreter, the main checkout's venv, which can
        # trail .python-version: pinned to python3.15, it moves with .python-version, or goes once that venv runs it.
        language_version: python3.15
```
- [ ] **Step 3: The gate, then stage.** `uv run pre-commit run -a` until clean; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/engine-arm-rc11 add .pre-commit-config.yaml
```
- [ ] **Step 4: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests --direct .pre-commit-config.yaml 2>.tmp/implementer/consumers1.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task1-tests.txt; uv run pytest $T -m "not slow" -k 'not test_every_record_past_47_replays_at_head' -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 5: Commit.** The message, written to `.tmp/implementer/task1-msg.txt`: a subject `chore(config): debug-statements runs on Python 3.15, which the shared git hook's interpreter trails`; a body saying what the pin changes and that its proof by `infra/scripts/mutate-probe.sh` is the next commit; then the Step 4 command with its file list from `.tmp/implementer/task1-tests.txt`, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
- [ ] **Step 6: The arm, on the committed tree** (*Probes*). The pin's count, its own call:
```bash
grep -c -x '        language_version: python3.15' .pre-commit-config.yaml
```
Expected: `1`. Then the arm `pin`, its own call:
```bash
infra/scripts/mutate-probe.sh --file .pre-commit-config.yaml --control '/^        language_version: python3.15$/d' --mutation 's/^        language_version: python3.15$/        language_version: python3.14/' -- /home/zhaow/Projects/zcrypto-kraken/.venv/bin/python3 -m pre_commit run debug-statements --files .tmp/implementer/pep798-probe.py
```
The control deletes the pin and the mutation pins the interpreter `.python-version` has left; under each, `debug-statements` runs on 3.14 and cannot parse Step 1's file. Expected: `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 7: Commit the verdict**, subject `test(config): debug-statements on Python 3.15 proven by infra/scripts/mutate-probe.sh`, by *Probes*.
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
- [ ] **Step 3: The test command over the staged tree.** First whether the attended pass has recorded the pin, its own call:
```bash
grep -c 2.0.0rc11.dev20261201 cli/engine/order-semantics-verified.json
```
It prints `0`, exiting 1, until `zcrypto-bump-nautilus` Step 5's write-up records the pin on this branch, and a count above `0` after. Then the command, its own call:
```bash
T="$(infra/scripts/consumers.sh --tests --direct tests/test_infra_engine_arming.py tests/test_registry_replay.py tests/test_vintage_record.py cli/vintage/fetch.py 2>.tmp/implementer/consumers3.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task3-tests.txt; uv run pytest $T -m "not slow" -k 'not test_every_record_past_47_replays_at_head' -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected, where the count read `0`: exactly one `failed`, `tests/test_infra_engine_arming.py::test_arming_backstop_reads_the_real_committed_files` — the arming backstop refusing the pin `2.0.0rc11.dev20261201`, whose attended order-semantics pass is not yet recorded — and every other case passed or skipped, `tests/test_registry_replay.py`'s data-gated case among the skipped; at this plan's base the command printed `1 failed, 344 passed, 1 skipped`. Where the count read above `0`: no `failed` or `error`. Any other failure stops the task. No task edits `cli/engine/order-semantics-verified.json`: only the attended pass records a version there.
- [ ] **Step 4: Commit.** Subject `refactor: sentinel for three test sentinels, take_bytes for the vintage fetch body`; the body names the four sites and how each sentinel is compared, as D2's failure mode states it, and, only where Step 3 printed it, the one known failure with its cause; the Step 3 command with its file list from `.tmp/implementer/task3-tests.txt`, in a code span, and its result line; the trailers. Commit, its own call.
### Task 4: The `/usr/bin/python3` load test takes host-run's judge and the cache clear (spec D5)
**Files:** `tests/test_kraken_window.py`.
- [ ] **Step 1: The two replacements.**
Replace in `tests/test_kraken_window.py`:
```python
_LOAD_BY_PATH = (
    "import importlib.util, sys; spec = importlib.util.spec_from_file_location('kraken_window', sys.argv[1]); "
    "spec.loader.exec_module(importlib.util.module_from_spec(spec))"
)


def _loads_under_the_system_interpreter() -> None:
    assert SYSTEM_PYTHON.is_file(), f"{SYSTEM_PYTHON} is missing, and the gate's bound on its syntax is unproven"
    loaded = subprocess.run([str(SYSTEM_PYTHON), "-I", "-c", _LOAD_BY_PATH, str(GATE)], capture_output=True, text=True)
    assert loaded.returncode == 0, loaded.stderr
```
with:
```python
# Registered in sys.modules as a run registers __main__: a dataclass looks its own module up there while it is built.
_LOAD_BY_PATH = (
    "import importlib.util, sys; spec = importlib.util.spec_from_file_location('loaded', sys.argv[1]); "
    "module = sys.modules['loaded'] = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)"
)


def _loads_under_the_system_interpreter(path: pathlib.Path = GATE) -> None:
    assert SYSTEM_PYTHON.is_file(), f"{SYSTEM_PYTHON} is missing, and {path.name}'s bound on its syntax is unproven"
    loaded = subprocess.run([str(SYSTEM_PYTHON), "-I", "-c", _LOAD_BY_PATH, str(path)], capture_output=True, text=True)
    assert loaded.returncode == 0, loaded.stderr
```
Replace in `tests/test_kraken_window.py`:
```python
    third-party module, and no syntax or load-time call that interpreter refuses, in the gate or the audit it loads."""
    arm()
```
with:
```python
    third-party module, and no syntax or load-time call that interpreter refuses, in the gate or the audit it loads."""
    arm()


@pytest.mark.parametrize(
    "script",
    [pytest.param("host_run_sh.py", id="host_run_sh"), pytest.param("cache-prefix-clear.py", id="cache_prefix_clear")],
)
def test_a_script_a_system_python3_runs_loads_under_it(script):
    """host-run.sh runs its judge, and the bash guard loads it, under the bare `python3` of a PATH that may lack uv's
    install, and the engine host's `sudo python3` runs cache-prefix-clear.py: no syntax or load-time call
    `/usr/bin/python3` refuses, in either."""
    _loads_under_the_system_interpreter(REPO / "infra" / "scripts" / script)
```
- [ ] **Step 2: The gate, then stage.** `uv run pre-commit run -a` until clean; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/engine-arm-rc11 add tests/test_kraken_window.py
```
- [ ] **Step 3: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests --direct tests/test_kraken_window.py 2>.tmp/implementer/consumers4.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task4-tests.txt; uv run pytest $T -m "not slow" -k 'not test_every_record_past_47_replays_at_head' -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: the list `tests/test_kraken_window.py`, and a result line with `passed` and no `failed` or `error`.
- [ ] **Step 4: Commit.** The message, written to `.tmp/implementer/task4-msg.txt`: a subject `test(infra): host-run's judge and the cache clear load under /usr/bin/python3`; a body naming the two scripts and the `python3` each runs under, `infra/scripts/merge-gate.py`'s exclusion with spec D5's reason, the load's registration in `sys.modules`, and that its proof by `infra/scripts/mutate-probe.sh` is the next commit; then the Step 3 command with its file list from `.tmp/implementer/task4-tests.txt`, in a code span, and its result line; then the trailers. Commit, its own call.
- [ ] **Step 5: The arms, on the committed tree** (*Probes*). Each arm's sed is `$a`, which appends a line at module level and so always changes its file. The control's line fails the load under any interpreter, and raises `ImportError`, which `.claude/hooks/bash-guard.sh` catches while it loads host-run's judge, so a fleet-host command during the run is refused rather than run unjudged; the mutation's is a 3.15-only form that parses on 3.15, as the script's parse check requires, and that `/usr/bin/python3` refuses at load. Arm `host_run_sh`, its own call:
```bash
infra/scripts/mutate-probe.sh --file infra/scripts/host_run_sh.py --control '$a raise ImportError("mutate-probe control")' --mutation '$a _PROBE = [*y for y in [[1]]]' -- uv run pytest tests/test_kraken_window.py -k 'a_system_python3_runs and host_run_sh' -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Arm `cache_prefix_clear`, its own call:
```bash
infra/scripts/mutate-probe.sh --file infra/scripts/cache-prefix-clear.py --control '$a raise ImportError("mutate-probe control")' --mutation '$a _PROBE = sentinel("_PROBE")' -- uv run pytest tests/test_kraken_window.py -k 'a_system_python3_runs and cache_prefix_clear' -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Each selection collects one case. Expected, each: `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 6: Commit the verdicts**, subject `test(infra): the /usr/bin/python3 load of host-run's judge and the cache clear proven by infra/scripts/mutate-probe.sh`, by *Probes*.
Decisions log: none — the sweep decides code form only; the branch's decisions on rung 3's subject (the bump's timing and its submission recovery policy) are the bump's, written by its write-up.
