# The large-files program, one PR: the tooling, the five splits, the freeze, C3's move and the section maps Implementation Plan
> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
**Goal:** The whole program of the spec in one PR (spec D8): `infra/scripts/tier.py` rates a module under `tests/` that imports the closure as full, `infra/scripts/consumers.sh --direct` reads a module directly under `tests/` in an import of its bare stem, `infra/scripts/move-prover.py` proves a commit a pure move of tests, and `infra/scripts/count-list.sh python-files-over-one-read` counts the tracked Python files past the one-read proxy, which the refine round reads as a number to watch; then the five splits in the carriage's order, each a pure move the prover proves, their safety nets in `tests/conftest.py` held by `tests/test_conftest_nets.py`; the freeze of `cli/research/subjects.py` held by `tests/test_research_subjects_frozen.py`; C3's move to `cli/research/subjects_c3.py`; the section maps of `cli/engine/executor.py` and `cli/engine/command.py`; and one T0231 reading.
**Architecture:** Tasks 1 to 5 are the tooling the first review read (spec D13, D4, D10), Task 3 folding the three Minors of its scoped read, the two cases its fix skipped and the extension's first review's `PYTEST_ADDOPTS` pop. Tasks 6 to 10 are the splits (spec D7, D14, D15): each moves top-level statements verbatim by a map, with a fixtures module for what two files share, every guard reading the old path repointed in the move commit, and the prover's `PROVEN` its proof; ops daily, research and the executor each move their nets to `tests/conftest.py` in a commit before their move (spec D5). Task 11 freezes `cli/research/subjects.py` (spec D9), Task 12 moves C3 out of it (spec D16), Task 13 adds the section maps (spec D17), Task 14 reads T0231 (spec D11), Task 15 is the decisions log.
**Tech Stack:** Python 3.14, pytest 9.2.0, bash, git 2.47, `infra/scripts/mutate-probe.sh`.
**Spec:** `docs/specs/00170-large-files-design.md`
**Tier** — `uv run python infra/scripts/tier.py --paths <every path this plan touches that exists at 5814c26b1>`, the tooling's nine and the extension's existing files, run at `5814c26b1`, the new files absent there:
```
tier: full
full .claude/skills/zcrypto-refine-rules/SKILL.md — under .claude/, read as a non-prose change
full cli/engine/command.py — under cli/engine/, read as a non-prose change
full cli/engine/executor.py — under cli/engine/, read as a non-prose change
full infra/ansible/roles/cache/tasks/main.yml — under infra/ansible/, read as a non-prose change
full infra/ansible/roles/cache_link/defaults/main.yml — under infra/ansible/, read as a non-prose change
full infra/ansible/roles/capture/tasks/main.yml — under infra/ansible/roles/capture/, read as a non-prose change
full infra/ansible/roles/ops/tasks/main.yml — under infra/ansible/, read as a non-prose change
full tests/test_engine_executor.py — a test importing cli.config, read as a non-prose change
full tests/test_engine_metrics.py — a test importing cli.config, read as a non-prose change
full tests/test_engine_soak.py — a test importing cli.engine.command, read as a non-prose change
full tests/test_ops_daily.py — a test importing cli.engine.command, read as a non-prose change
full tests/test_ops_daily_soak.py — a test importing cli.engine, read as a non-prose change
full tests/test_registry_replay.py — a test importing cli.registry.observed, read as a non-prose change
full tests/test_research_c3_asopr_reentry.py — a test importing cli.alpha.a1, read as a non-prose change
full tests/test_research_c3_asopr_reentry_basis.py — a test importing cli.alpha.b1, read as a non-prose change
full tests/test_research_c3_onchain_reading.py — a test importing cli.alpha.errors, read as a non-prose change
full tests/test_research_c3_onchain_reading_basis.py — a test importing cli.registry.observed, read as a non-prose change
full tests/test_research_command.py — a test importing cli.alpha, read as a non-prose change
full tests/test_research_p1_reprice.py — a test importing cli.portfolio.crossfreq_system, read as a non-prose change
full tests/test_research_p1_revalidation.py — a test importing cli.registry.observed, read as a non-prose change
```
**Where the figures were measured.** Tasks 1, 2, 4 and 5: every figure was measured with this file's fences applied, by a script that reads them from it, task by task to a detached scratch worktree at `e1572efec` under the branch worktree's `.tmp/fix/` (never pushed, removed before this plan's commit), each left fence of a replacement matching once where its step places it; each task's command run there with that tree's own `uv run`, as the order of a commit runs it, and each task committed there through the live hooks by the message forms below: Task 1's run read `32 passed in 3.33s`, Task 2's `2786 passed, 44 warnings in 135.50s (0:02:15)`, Task 4's `1086 passed, 77 warnings in 26.36s` and Task 5's `10 passed in 0.84s`, and Task 4's `bash infra/scripts/count-list.sh python-files-over-one-read` printed `python-files-over-one-read	45`; `message-result-line` admitted the task commits; every `grep -c` row of Tasks 2 and 4 printed `1` on its task's committed tree; each of those tasks' arms printed `mutate-probe: KILLED (control proven, tree restored byte-identically)`, as Task 1's five, whose fences this measure left as they were, printed at the one before it. Task 3 and Tasks 6 to 14 were measured for this revision in detached scratch worktrees under `.tmp/author/` at `5814c26b1` (removed before this plan's commit): Task 3's fences in a tree carrying Task 2's `consumers.sh`, its run `1171 passed in 10.85s` and each of its 22 arms `mutate-probe: KILLED (control proven, tree restored byte-identically)` — M21 after its case was made to clear `ZCRYPTO_RERUN_SLOW`, which `infra/scripts/mutate-probe.sh` exports and the first fence's case inherited, so that arm read `SURVIVED`; Tasks 6 to 13 in one tree without Tasks 1 to 5, each commit through the live hooks, each move proven by Task 3's prover run from outside the tree beside Task 2's `consumers.sh`. Task 3's arm M23, and Task 8's case `test_the_subject_scan_sees_each_spelling_of_an_import` and arm O4, came after these measures: each one's mutation was seen to fail its case in a scratch copy of its fence, and none has run through `infra/scripts/mutate-probe.sh`. Task 10's arm E4 and Task 12's arms F7 and F8 came after them too, and none has run through it: E4's mutation, made at `012d9bbad` to the metrics file's own book refusal that Task 10 deletes, failed its case on `EngineError: the trade credentials are not in this environment`; F7 and F8 are F1 and F2 over Task 12's lowered values, which no scratch tree has carried. The extension's second review added figures measured at `bdd4a587f`, each run by the branch worktree's `.venv` python: in a detached scratch worktree under `.tmp/fix-e2/` (removed before this plan's commit) whose `tests/conftest.py` carried Tasks 8 to 10's three nets fences, beside Task 2's form and Task 3's two files, the readers each nets run adds (its Step 3) — the ten conftest readers `test_ci_suite_scope`, `test_conftest_closed_log_stream`, `test_conftest_run_log`, `test_conftest_sealed_tmp`, `test_memo_guard`, `test_message_result_line`, `test_retired_subjects`, `test_slow_ledger`, `test_trial_attempts` and `test_valkey_compat_probe` `260 passed`, `tests/test_engine_metrics.py` `89 passed`, `tests/test_consumers_sh.py` `28 passed`, `tests/test_move_prover.py` `18 passed`, `tests/test_nautilus_interface_pin.py` with `tests/test_data_command.py` `99 passed`; in a scratch copy of `tests/` carrying the same conftest and Task 10's state of `tests/test_conftest_nets.py`, the effect half probing every test file of the tree passed, and each of O2's, R4's and E2's mutations, and one widening `LIQUIDATIONS_TESTS` onto `tests/test_research_b2_liq_derisk_threshold_basis.py`, failed it on that file's own probe, none through `infra/scripts/mutate-probe.sh`; and in the branch worktree, Task 8 Step 12's and Task 9 Step 12's and Task 12 Step 5's added readers, each command's line pasted in its step. The extension's floor fix measured at `572f06f9c`, in the branch worktree by its `.venv`: `tests/test_ops_daily_soak.py` under `-m "not slow"` `37 passed`; the not-slow ids of `tests/test_research_command.py` Task 9 Step 7's map keeps, by an AST walk that assigns each top-level statement to the span the map's table names, `84` of the `941` `--collect-only` lists, and the run of the file and its four importers `1021 passed, 2 skipped`, both skips `tests/test_registry_replay.py`'s; with Task 12 Step 7's two links made and removed, the C3 basis files' command `3 passed in 20.30s`; and `uv run ruff check --isolated --select F821 tests/ cli/` `All checks passed!`, while a copy of `tests/test_engine_soak.py` without its `import math` printed `Found 20 errors.`, each an `F821 Undefined name` over `math`. How a task reads these figures is the Global Constraints' *The figures*.
## Global Constraints
- The spec, `docs/specs/00170-large-files-design.md`, is the authority; where it is silent this plan rules, in *Rulings where the spec is silent*.
- The worktree is `/home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/large-files` (branch `feat/large-files-tooling`); every command runs with it as the working directory, and git takes `-C` that path. The main checkout is live.
- **The develop merge.** The coordinator merges `origin/develop` into the branch before Task 1, the build's first step. At this plan's writing that brings 39 non-merge commits past `e1572efec`, four of them on files this plan changes: `1df5040b9` (`tests/test_ops_daily.py` and `infra/scripts/ops_daily.py`: one `curl --retry` row in `test_the_real_reads_survive_the_allowlists`, a classifier case Task 8 moves to `tests/test_ops_daily_classify.py`); `2b68fa45e` and `6afe7199b` (`infra/scripts/count-list.sh` and `tests/test_count_list.py`: the `kraken-window-bypasses` entry, which moves Task 4's count, as develop's changes to `tests/test_converge_sh.py`, in the same run, do; Task 4's left fences still match); and `4d796ef03` (`infra/runbooks/drills-order-path.md` and `infra/runbooks/order-semantics-verification.md`, whose lines Task 10 Step 8 repoints still read as it quotes them).
- **The later develop merges** (spec D8). The coordinator merges `origin/develop` in again once every task is complete, before the branch's pre-review; a `develop` that moves after the branch read is merged in before the undraft, and again before `merge-pr` if it moves after that. Before each merge, its own call, `git -C <the worktree> log --oneline HEAD..origin/develop -- tests/test_engine_soak.py tests/test_infra_converge_guards.py tests/test_ops_daily.py tests/test_research_command.py tests/test_engine_executor.py cli/research/subjects.py` names the `develop` commits on a file the branch moves statements out of, and after a merge the parts of each file it names run, its own call, under `-m "not slow"`. A merge after the branch read that merges clean is the head `open-pr`'s Body item 3 admits past the read tip, its base merged in with every resolution kept, judged by `git merge-tree`; one after it that conflicts takes a delta pre-review and a re-review over it before the undraft, or before `merge-pr` for the merge that precedes it. In any of these merges, a conflict on one of those files is resolved by carrying `develop`'s change to the part that now holds its statement. A merge after Task 14's readings commit moves the tree that merges past the code tip the rows name, which Step 4's line keeps apart (spec D11).
- **The figures.** Every Expected count, prover block and size below was measured before the merge, as *Where the figures were measured* says; a run's duration is the implementer's own. A run holds, over its Expected count, one case for each of these it collects: each file-parametrized walker's case for `tests/test_move_prover.py`, which Task 3 adds (`tests/test_data_gated_marker.py` and `tests/test_config_selectors_are_parsed.py` are such walkers); Task 2's case in `tests/test_consumers_sh.py`; Task 8's `test_the_subject_scan_sees_each_spelling_of_an_import` in `tests/test_conftest_nets.py`; and each case the merge adds, `1df5040b9`'s row among them. A figure the merge moves otherwise is re-measured by the implementer and stated in the report beside the plan's. A prover's Expected block is the measured run's but for the two hashes of its `move-prover:` line, which name the measured scratch commits, and but for Task 8's `_importing` and its case, which came after the measures and add to the blocks of Tasks 8 to 10, whose changed files hold `tests/test_conftest_nets.py`, one id to the `ids` and `view` counts and two statements to the `ast` count; its changed-file count holds. It is the measured run's too but for the two repoints that now ride the commit after their move (*A citation the move leaves behind*): Task 8's block counts `9 changed file(s)` and an `ast` count 178 lower, the top-level statements of `infra/scripts/ops_daily.py`, and Task 9's `34 changed file(s)` and an `ast` count 351 lower, those of `cli/research/subjects.py`; in each, `readers` holds that file, which the check now reads, and drops the paths only that file's words named, so its path count, like its `reader(s) gained`, is the implementer's, read off the run and stated in the report; a refusal over that file is cleared by the ruling *A part's docstring*, the path it names going into the report. It is the measured run's too but for Task 7's `reader(s) gained`, which its parts' docstrings, naming since the measure every file their spans read, raise from 44 by one for each path the split file was no `--direct` reader of at the parent and no measured docstring named — the capture site's `base`, `chrony`, `fail2ban`, `firewall` and `hc` role files, eight, its `infra/ansible/roles/engine/defaults/main.yml`, one, and the access part's `infra/ansible/host_vars/zcrypto-valkey1/vars.yml`, `infra/ansible/host_vars/zcrypto-valkey2/vars.yml` and `infra/ansible/host_vars/zcrypto-valkey3/vars.yml`, three, the cache part's three templates adding none, since a file name of two suffixes, `valkey.conf.j2`, is no word the prover's `_WORDS` matches whole, so no path its readers check takes — so the run prints `56 reader(s) gained`; a run that prints otherwise is stated in the report beside it.
- This workstation is the fleet host `zcrypto-ops`. No task of the SDD loop, Tasks 1 to 13, converges, builds an image, pushes, pulls, calls an endpoint, or runs `ssh`, `docker`, `ansible-playbook`, `ansible-inventory`, `infra/ansible/scripts/converge.sh`, `infra/scripts/host-run.sh`, `infra/scripts/grafana-push.sh`, `infra/scripts/grafana-query.py` or `tests/test_grafana_push_sh.py`; Task 14's push, its PR and its `gh` calls are the coordinator's, at the PR, outside the loop. No task touches `CLAUDE.md` or `.claude/` but Task 5, whose one edit to `.claude/skills/zcrypto-refine-rules/SKILL.md` rides its own `claude(skills)` commit. Task 5's skill edit and Task 10's runbook edits each load `zcrypto-refine-rules` before they are made. A merge builds an engine image (Tasks 9, 10, 12 and 13 change `cli/`); nothing here rolls it out.
- Before Task 1's first command, `mkdir -p .tmp/implementer .local/large-files`, its own call: every pytest run takes `--basetemp=.tmp/implementer/pt`.
- **The order of a commit:** write the task's files; `git -C <the worktree> add <every file the task creates or changes>`, its own call; the gate, `uv run pre-commit run --files <those files>`, re-run until clean, its rewrites staged; the task's test command, its own call, exactly as the task gives it, from the worktree's top level; `git -C <the worktree> add <those files>`, its own call; then the commit, its own call, through `git -C <the worktree> commit -F - <<'EOF'`. Nothing in the worktree changes between the test run and the commit, and the worktree holds no untracked file the commit leaves out: `message-result-line` refuses a line no run over the committed tree printed.
- **A message** says what changed, then names the test command on one line, exactly as it was run, in a code span, followed in the same paragraph by the result line it printed, pasted: `` `<the command>` — <its result line> ``. A command named but not run in that commit is written without its `uv run` launcher. Every message ends with `Co-Authored-By: Claude <actual executing model> <noreply@anthropic.com>`, the implementer's own model in place of the placeholder, and `Claude-Session: https://claude.ai/code/session_018eFiE9ZzjweN7A4N9yBCTV`. One state-changing git command per Bash call; never an amend, `--no-verify` or `git stash`.
- **Probes.** The tier is `full` (the Tier block above), which owes each guard probed through its own `-k` case (`.claude/skills/zcrypto-plan-review/references/implementer-contract.md`, *The probes*); this plan probes every new or changed case, each arm a task lists run as its own call on that task's committed tree through `infra/scripts/mutate-probe.sh`, exactly as the task's fence gives it. Before each arm, its own call, the pattern's count reads `1`: the `grep -c` line the arm's row gives. `: > .local/large-files/probes-task-<N>.txt` before a task's arms; after each arm, its own call, `cat >> .local/large-files/probes-task-<N>.txt <<'EOF'` appends three lines, pasted: the arm's id, its command as the fence gives it, and `printed: ` with the script's last line. A task's verdicts ride an empty commit through `git -C <the worktree> commit --allow-empty -F - <<'EOF'`, the subject the task names, its body the probes file pasted whole, then the trailers; its probe commands sit inside `infra/scripts/mutate-probe.sh` lines, which `message-result-line` does not read as a named command, the verdicts being its result.
- A comment or docstring stays only where a reader would act differently without it, and is correct. No string literal under `infra/scripts/` carries `spec <NNNNN>`, `D<N>`, `T<NNNN>`, `iter-<N>`, `Phase <N>` or `WP<N>` (`tests/test_internal_terms_not_operator_visible.py`); the fences below carry none. That walker holds one case for each Python file under `cli/` and `infra/scripts/`, each shell file under `infra/` and each runbook page, so a commit that creates or changes such a file runs, beside its task's command, its own call, and named in its message the same way, `uv run pytest tests/test_internal_terms_not_operator_visible.py -k "<each such path, joined by or>" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt`, one passed for each path and the walker's other cases deselected: Task 1's `infra/scripts/tier.py`; Task 2's `infra/scripts/consumers.sh`; Task 4's `infra/scripts/count-list.sh`; Task 8 Step 12's `infra/scripts/host_run_sh.py` and `infra/scripts/ops_daily.py`; Task 9 Step 12's `cli/research/subjects.py`; Task 10's move commit's `infra/runbooks/drills-order-path.md` and `infra/runbooks/order-semantics-verification.md`, and its Step 12's `cli/engine/executor.py`; Task 12's `cli/research/subjects.py`, `cli/research/subject_core.py` and `cli/research/subjects_c3.py`; Task 13's `cli/engine/executor.py` and `cli/engine/command.py`. Task 3's run holds the whole walker.
- **A move's before tree.** Before a move commit's prover run, `git -C <the worktree> worktree add --detach .tmp/implementer/before HEAD^`, its own call; after the run, `git -C <the worktree> worktree remove --force .tmp/implementer/before`, its own call. The prover runs from the worktree's top level as `uv run python infra/scripts/move-prover.py .tmp/implementer/before . <the task's --allow flags>`, and its output goes whole into the task's report.
- **A move task's report** carries, for *The PR body*: the prover's output whole, with each `--allow` and `--allow-mark` and its reason; the F821 check's line (*A name a moved body reads*); the enumeration spec D4 defines, `infra/scripts/consumers.sh <old path>` and `git grep -l -F <old file name>` over the paths outside `VAULT_EXCLUDES`, as they printed, each hit with its disposition — the task's *guards that read the old path* step names the live hits, and three classes every split meets are dispositioned here once: the specs and plans that cite the file and the archived topics are records, left as written; the tree walkers `consumers.sh` lists that read the directory stay true while every part sits in it; and three walkers glob a file name, so they read every part and no fixtures module — `tests/test_config_selectors_are_parsed.py` and `tests/test_data_gated_marker.py` over `test_*.py`, `tests/test_engine_stub_fidelity.py` over `test_engine_*.py` — and each move that creates one records the reach it loses, this PR repairing none, for the reason spec D4 gives: Task 8's `tests/ops_daily_fixtures.py` takes `_SCRIPT`, `_RUNBOOKS` and `_HOST_RUN_SH`, so the parts' reads of infra through them leave the selector guard's per-file `_path_consts`; Task 9's three research fixtures modules and Task 10's `tests/engine_executor_builders.py` take no constant the selector guard counts as an infra path; no fixtures module of Tasks 8 to 10 takes a data-absence skip, their three source files holding none; and the builders take no double, the executor's staying in the kept file (spec D15); so beyond Task 8's three constants the loss is later reach alone — a data-absence skip or a substring selector over an infra read added to any of the five, or a library stand-in added to the builders, goes unread; Task 7's `tests/ansible_tasks.py` loses nothing, its source being `_GRANDFATHERED` and holding no data-absence skip; and `wc -c` of each file the move creates or keeps, with, for each at or past its proxy or within 10 % under it (spec D1), the read of a two-fold copy, halved.
- **A citation the move leaves behind** (spec D4) rides a commit of its own right after the move when the move commit would take it out of a check: a file whose `infra/scripts/consumers.sh --direct` readers at the parent include the file the move splits drops out of the prover's *readers* check once the commit changes it, and a docstring is a statement *ast* compares. Its members, each file's readers read off `--direct` at `bdd4a587f`: `infra/scripts/host_run_sh.py` and `infra/scripts/ops_daily.py` (Task 8 Step 12); `cli/research/subjects.py` (Task 9 Step 12); `cli/engine/executor.py`, and `tests/test_cache_restart.py`'s docstring (Task 10 Step 12). The other repoints ride their move commit: an importer's, which the move needs, and those in a file the split file is no `--direct` reader of — Task 7's four role files and `tests/test_infra_compose_templates.py`, and Task 10's two runbooks and `tests/test_nautilus_interface_pin.py`.
### Rulings where the spec is silent
- **Names.** The prover is `infra/scripts/move-prover.py`, its test `tests/test_move_prover.py`, as `tests/test_scripts_have_tests.py` names a script's test; the count entry is `python-files-over-one-read`.
- **One `consumers.sh` for both trees.** The prover runs the `consumers.sh` beside itself in each checkout, so a branch that changes `consumers.sh` compares like with like; the before tree's own copy is not read.
- **How each tree collects.** `python -c <the view plugin> --collect-only -q --rootdir <tree>`, from the tree's top level, the plugin a string in the script that runs `pytest.main` and prints each item's node id, fixtures and marks, so one collection a side serves the ids, the marks and the view; that tree's `cli` is the one imported, under `ZCRYPTO_RERUN_SLOW=1`, so the slow ledger deselects nothing, and `PYTHONDONTWRITEBYTECODE=1`, the caller's `PYTEST_ADDOPTS` out, so a `-m` or `-k` the caller's shell carries deselects nothing either; an exit of 5, nothing collected, is an empty side.
- **Which paths the reader check reads.** The candidates are matched broadly, any tracked path unchanged by the commit whose file name, or a module's stem, or a package's directory, is a word of a changed Python file; the reach is matched strictly, a test's reached words spelling the path by its file name when no other tracked file carries it, else by every part of it. The broad match costs `consumers.sh` calls; the strict one keeps a shared file name, `main.yml`, from standing for every path that carries it.
- **What a test is, to the reach check.** A top-level function or class whose name opens `test` or `Test`; a helper is followed only as a statement a test reaches.
- **What a test reaches.** Its own statement; the statements of its file that cover every test of the file by sharing it — an autouse fixture, `pytestmark`, `setup_module`, `teardown_module`, `setup_function`, `teardown_function` and `pytest_generate_tests`, the script's `COVERING` with the autouse fixtures beside it; and each top-level statement one of those reads, in turn. A statement reads a name it loads, a parameter it takes, and a string, which is how `usefixtures` and `getfixturevalue` name a fixture; a string equal to no top-level name reaches nothing. The same file-sharing nets are what the view check sees on each item: an autouse fixture, `usefixtures` and a parameter in its fixtures, `pytestmark` in its marks, `setup_module` and `setup_function` as pytest's own autouse fixtures; a fixture taken by `getfixturevalue` is in no item's fixtures, so the view does not see it left behind and the parts' own run errors on it.
- **The count's thresholds are written twice**, in `count-list.sh` and in `tests/test_count_list.py`'s case, as the spec states them; neither reads the spec.
- **What a task writes is in the task, verbatim** — new code in a fence, nothing written from a description; a split's content is the existing code, moved, so a split task states its map, its edits to the guards that read the old path, its commands and their Expected results, never the moved code.
- **How a move is made.** Each top-level statement of the source moves whole with the comment lines between it and the statement above, in the source's order; a section header moves with the statement below it. A part's import block holds the source's imports it uses, `from __future__ import annotations` first, and an import from the split's fixtures module of each name it reads there. A name two files read moves to the fixtures module with every name it reads, so no part imports another. The implementer may make the move by hand or by a script of their own: the prover is the proof, and the gate's `ruff` folds the import blocks.
- **A name a moved body reads.** The prover's *ast* leaves imports out, and the gate's `ruff` selects the import order alone (`ruff.toml`'s `select = ["I"]`), so a name a moved body reads that its file no longer binds — a stdlib import left out, a helper gone to a fixtures module unimported — is seen only when the body runs; and the parts' own run executes no body it skips for want of data (Task 6's soak cases, C3's basis files), none `-m "not slow"` deselects (each case `tests/slow-cases.txt` lists), and CI's `-m "not retired"` none of Task 9's family files. So each move commit — Task 6 Step 4, Task 7 Step 4, Task 8 Step 10, Task 9 Step 10, Task 10 Step 10 — and Task 12 Step 6's commit run, after the gate and before the task's test run, its own call, `uv run ruff check --isolated --select F821 $(git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/large-files diff --cached --name-only --diff-filter=AM -- '*.py')`, which prints `All checks passed!`, the line going into the task's report; F401 stays out, since Task 12's frozen module re-imports `EVALUATION_ERRORS` for its importers and reads it nowhere. A fixture a body takes by `getfixturevalue` is a string, which F821 does not read, so it too is seen only when the body runs: the five files' one such body, `tests/test_engine_executor.py`'s `test_a_restored_row_is_read_by_its_read_id_and_the_venues_report_alone_decides_it`, is neither data-gated nor slow, and the two fixtures it takes so are pytest's own `monkeypatch` and `kill_trip_expected`, conftest's from Task 10 Step 1.
- **A part's docstring.** Each new file opens with a docstring naming its subject, and, where the prover's *readers* check asks it, the paths its tests reach through a fixtures module, closing `each is named here so \`infra/scripts/consumers.sh --direct\` maps it to this file.`; each task lists the paths the measured run's refusals named. A kept file keeps its docstring and gains such a clause where its task says so.
- **A split task's run** is the parts, the files whose import of the old module it repoints, and the walkers the task names, under `-m "not slow"` with the worker count its command gives: the research and executor runs take `-n 16`, since their cases are heavy and 16 workers keep each run under 600 s.
## File structure
- Modify `infra/scripts/tier.py`: its docstring's two lines on tests, `is_test_code`, and four call sites. Modify `tests/test_tier.py`: four cases appended.
- Modify `infra/scripts/consumers.sh`: its header's `--direct` line and one form in `direct_readers`. Modify `tests/test_consumers_sh.py`: one case and its table appended.
- Create `infra/scripts/move-prover.py` and `tests/test_move_prover.py`.
- Modify `infra/scripts/count-list.sh`: `c_python_files_over_one_read` and its `emit`. Modify `tests/test_count_list.py`: `NOT_NAMED`, the corpus case's name and docstring, and one case.
- Modify `.claude/skills/zcrypto-refine-rules/SKILL.md`: Step 3's numbers to watch.
- Move `tests/test_engine_soak.py`'s four data-gated cases and its `pytestmark` to `tests/test_engine_soak_data.py` (Task 6).
- Split `tests/test_infra_converge_guards.py` into `tests/ansible_tasks.py`, `tests/test_infra_capture_site.py`, `tests/test_infra_engine_arming.py`, `tests/test_infra_ops_role.py`, `tests/test_infra_nas_pull.py`, `tests/test_infra_access_and_tunnels.py` and `tests/test_infra_cache_role.py`, the engine gates kept; repoint its 20 importers, four role comments and one test comment (Task 7).
- Modify `tests/conftest.py`: the nets of ops daily (Task 8), research (Task 9) and the executor (Task 10), each with its file set. Create `tests/test_conftest_nets.py` (Task 8), its rows grown by Tasks 9 and 10.
- Split `tests/test_ops_daily.py` into `tests/ops_daily_fixtures.py`, `tests/test_ops_daily_readers.py`, `tests/test_ops_daily_classify.py`, `tests/test_ops_daily_classify_hosts.py` and `tests/test_ops_daily_hosts.py`, the rest kept; modify `tests/test_ops_daily_soak.py`, one comment of `infra/scripts/ops_daily.py` and the docstring of `infra/scripts/host_run_sh.py` (Task 8).
- Split `tests/test_research_command.py` into `tests/research_fixtures.py`, `tests/research_b2_fixtures.py`, `tests/research_family_fixtures.py`, `tests/test_research_command_attempts.py`, `tests/test_research_subjects_contract.py` and 19 family files, the command tests kept; modify `tests/test_registry_replay.py`, `tests/test_research_c3_asopr_reentry.py`, `tests/test_research_p1_reprice.py`, `tests/test_research_p1_revalidation.py`, `tests/slow-cases.txt`, `tests/retired_subjects.py`, `tests/test_retired_subjects.py` and one comment of `cli/research/subjects.py` (Task 9).
- Split `tests/test_engine_executor.py` into `tests/engine_executor_builders.py` and 17 `tests/test_engine_executor_<area>.py`, the doubles kept; modify `tests/test_engine_metrics.py`, one comment of `tests/test_nautilus_interface_pin.py`, `infra/runbooks/drills-order-path.md`, `infra/runbooks/order-semantics-verification.md`, three citations in `cli/engine/executor.py` and one in `tests/test_cache_restart.py` (Task 10).
- Create `tests/test_research_subjects_frozen.py` (Task 11).
- Create `cli/research/subject_core.py` and `cli/research/subjects_c3.py` out of `cli/research/subjects.py`; modify `tests/research_b2_fixtures.py`, `tests/test_research_subjects_contract.py`, `tests/test_research_subjects_frozen.py` and C3's four test files (Task 12).
- Modify `cli/engine/executor.py` and `cli/engine/command.py`: eight comment headers each (Task 13).
- Modify `docs/open-topics/archive/T0231-the-ci-full-suite-stall-near-its-end.md`: its readings (Task 14).
## Review Focus
1. The prover's reader check (spec D4): `test_a_moved_test_that_no_longer_names_its_subject_is_refused` holds a test that reaches its subject through its file's import, moved to a file that imports it through a helper module; `test_a_moved_test_that_takes_its_subject_through_a_fixture_is_refused` holds a fixture taken by a parameter and by `usefixtures`, and `test_a_test_moved_away_from_its_files_autouse_net_is_refused` one reached through the file's autouse net; `test_a_changed_test_file_that_stops_naming_a_path_loses_that_reader` holds a reader lost with no test moved; the spec's real move, the docker guard's three tests, reads `PROVEN` with one reader gained.
2. The prover's other checks and its refusals of its input: a changed body (`ast`), a dropped test (`ids`), an autouse net or a `pytestmark` left behind (`view`), an `--allow` or an `--allow-mark` that names nothing, a dirty checkout, a before tree not at the commit's first parent, a commit that changes no file.
3. `tier.py`'s reach: six modules directly under `tests/` read full from this branch on, `tests/conftest.py` among them (spec D13); a helper importing no production module stays light.
4. `consumers.sh`'s new form gains four readers over the tree and loses none (spec *The measured basis*); `tests/deep/widget_fixtures.py`, read in `tests/test_imports_deep.py`, holds that a deeper module keeps its dotted form alone, and `NOTES.txt` that a path which is no module under `tests/` takes no bare form.
5. The folded view (spec D4): `test_a_test_moved_away_from_its_files_override_of_a_conftest_fixture_is_refused` holds a fixture's definition site, `test_a_test_moved_with_a_copy_of_its_files_setup_module_is_proven` the xunit names, `test_an_allowed_mark_the_move_leaves_on_every_id_is_rc_2` an `--allow-mark` the move does not need; `test_each_side_collects_with_the_slow_ledger_off_and_the_callers_addopts_out` and `test_two_checkouts_of_two_repositories_are_rc_2` the two paths the first fix skipped, the first also holding the caller's `PYTEST_ADDOPTS` out of each side's collection.
6. The nets (spec D5): each conftest net returns at once outside its tuple; `tests/test_conftest_nets.py`'s table is its own, not read from the conftest, and its effect half probes every test file of the tree, so each widening arm widens onto a real file outside the set; the liquidations net reaches none of the four research importers; `tests/test_engine_metrics.py` loses its weaker copy.
7. Each split's map and its guard edits: the enumeration of the guards reading each old path, and every `--allow` with its reason; the docstrings that name paths for the prover, which must be true; the executor's doubles kept by name (spec D15).
8. C3's move (spec D16): the identity proof, the frozen module's re-imports, every C3 patch on `subjects_c3`, the three guards made module-aware.
9. The section maps (spec D17): comments and blank lines alone; prove-inert's refusal and its arms' verdict; the gate cache's one rebuild named in the PR.
## The PR body (spec D12)
The coordinator writes the body at `open-pr`, and no task writes it; it is read against this list, each item from where it lands:
- Each move commit, Tasks 6 to 10: from the task's report, by *A move task's report*, the prover's output with its allowances and their reasons, the F821 check's line, the old path's enumeration with each hit's disposition, and each new or kept file's bytes or its measured read.
- Each nets commit and each guard: the probes file of its task, which its verdicts commit carries.
- C3's move: the identity proof's three lines, from Task 12 Step 6's commit body, its F821 check's line, from Task 12's report, and the replay's and the basis files' result lines, from Task 12 Step 7.
- The section maps: prove-inert's refusal and its arms' two lines, from Task 13 Step 2.
- Once, the coordinator's own reads, each its own call: `uv run pytest --collect-only -q -m "not retired"` at the merge base and at the code tip; `uv run python infra/scripts/tier.py <base>..<head>`; D2's figures re-read at the merge base by the commands of the spec's *The measured basis*; and D11's table, Task 14.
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

import os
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


def _prove(before: pathlib.Path, after: pathlib.Path, *args: str, env=None) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(_SCRIPT), str(before), str(after), *args], capture_output=True, text=True, env=env)


@pytest.fixture
def moved(request: pytest.FixtureRequest, tmp_path: pathlib.Path):
    """A repository whose base holds `tests/test_big.py`, `_BIG` or the text a case parametrizes this fixture with, or the
    files of a dict it parametrizes it with, and a detached worktree at the base; the call returned writes files over the
    base, commits them unless told not to, and runs the prover between the two."""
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
            "tests/test_big.py": _BIG,
            **(base if isinstance(base := getattr(request, "param", _BIG), dict) else {"tests/test_big.py": base}),
        },
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")
    _git(repo, "worktree", "add", "-q", "--detach", str(tmp_path / "before"), "HEAD")

    def run(files: dict[str, str], *args: str, commit: bool = True, env=None) -> subprocess.CompletedProcess[str]:
        _write(repo, files)
        if commit:
            _git(repo, "add", "-A")
            _git(repo, "commit", "-qm", "the move")
        return _prove(tmp_path / "before", repo, *args, env=env)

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
    assert "  - view: test_two before the move: fixtures ['_net@own'], marks ['slow']" in lines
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
    assert "view: allowed mark data on 1 id(s): test_two" in allowed.stdout.splitlines()
    stale = moved({}, "--allow-mark", "retired", commit=False)
    assert stale.returncode == 2 and "--allow-mark names no mark the move changes: retired" in stale.stderr, stale.stderr


@pytest.mark.parametrize("moved", [_HEAD + _DATA + _KEPT + "\n\n" + _TWO], indirect=True)
def test_an_allowed_mark_the_move_leaves_on_every_id_is_rc_2(moved):
    part = "import pytest\n\nfrom pkg.widget import go\n\n" + _DATA + _TWO
    done = moved(
        {"tests/test_big.py": _HEAD + _DATA + _KEPT, "tests/test_big_two.py": part},
        "--allow",
        "tests/test_big_two.py::pytestmark",
        "--allow-mark",
        "data",
    )
    assert done.returncode == 2 and "--allow-mark names no mark the move changes: data" in done.stderr, done.stdout + done.stderr


_GUARD = "import pytest\n\n\n@pytest.fixture(autouse=True)\ndef _guard():\n    yield\n"
_OVERRIDE = '@pytest.fixture(autouse=True)\ndef _guard():\n    yield "pkg/gadget.txt"\n\n\n'


@pytest.mark.parametrize(
    "moved", [{"tests/conftest.py": _GUARD, "tests/test_big.py": _HEAD + _OVERRIDE + _KEPT + "\n\n" + _TWO}], indirect=True
)
def test_a_test_moved_away_from_its_files_override_of_a_conftest_fixture_is_refused(moved):
    done = moved({**_MOVE, "tests/test_big.py": _HEAD + _OVERRIDE + _KEPT})
    assert done.returncode == 1, done.stdout + done.stderr
    lines = done.stdout.splitlines()
    assert "  - view: test_two before the move: fixtures ['_guard@own'], marks ['slow']" in lines
    assert "  - view: test_two after the move: fixtures ['_guard@tests'], marks ['slow']" in lines


_SETUP = "def setup_module():\n    pass\n\n\n"


@pytest.mark.parametrize("moved", [_HEAD + _SETUP + _KEPT + "\n\n" + _TWO], indirect=True)
def test_a_test_moved_with_a_copy_of_its_files_setup_module_is_proven(moved):
    part = "import pytest\n\nfrom pkg.widget import go\n\n\n" + _SETUP + _TWO
    done = moved(
        {"tests/test_big.py": _HEAD + _SETUP + _KEPT, "tests/test_big_two.py": part},
        "--allow",
        "tests/test_big_two.py::setup_module",
    )
    assert done.returncode == 0, done.stdout + done.stderr
    assert "view: 2 id(s) compared" in done.stdout.splitlines()


_DESELECTS = 'import os\n\n\ndef pytest_collection_modifyitems(config, items):\n    if os.environ.get("ZCRYPTO_RERUN_SLOW") != "1":\n        items[:] = []\n'


@pytest.mark.parametrize("moved", [{"tests/conftest.py": _DESELECTS}], indirect=True)
def test_each_side_collects_with_the_slow_ledger_off_and_the_callers_addopts_out(moved):
    env = {k: v for k, v in os.environ.items() if k != "ZCRYPTO_RERUN_SLOW"}
    done = moved(_MOVE, env={**env, "PYTEST_ADDOPTS": "-k nomatch"})
    assert done.returncode == 0, done.stdout + done.stderr
    assert "ids: 2 before over 1 file(s), 2 after over 2 file(s)" in done.stdout.splitlines()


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


def test_two_checkouts_of_two_repositories_are_rc_2(moved, tmp_path: pathlib.Path):
    assert moved(_MOVE).returncode == 0
    other = tmp_path / "other"
    other.mkdir()
    _git(other, "init", "-q", "-b", "develop")
    for key, value in (("user.email", "t@t"), ("user.name", "t"), ("commit.gpgsign", "false")):
        _git(other, "config", key, value)
    _write(other, {"tests/test_big.py": _BIG})
    _git(other, "add", "-A")
    _git(other, "commit", "-qm", "base")
    done = _prove(other, tmp_path / "repo")
    assert done.returncode == 2 and "are checkouts of two repositories" in done.stderr, done.stdout + done.stderr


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
```
Then `chmod +x infra/scripts/move-prover.py`, its own call, as the other scripts under `infra/scripts/` are.
- [ ] **Step 3: The gate**, then the run, its own call — the direct reader `infra/scripts/consumers.sh --tests --direct infra/scripts/move-prover.py tests/test_move_prover.py` lists, with the two walkers that judge a new script, `tests/test_scripts_have_tests.py` and `tests/test_internal_terms_not_operator_visible.py`:
```bash
uv run pytest tests/test_move_prover.py tests/test_scripts_have_tests.py tests/test_internal_terms_not_operator_visible.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 4
```
Expected: `1171 passed`.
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
| M17 | `grep -c -F -- 'return "own" if base == item.nodeid.split("::", 1)[0] else base' infra/scripts/move-prover.py` | `override` |
| M18 | `grep -c -F -- '^(_xunit_setup_' infra/scripts/move-prover.py` | `setup_module` |
| M19 | `grep -c -F -- 'if unmoved := sorted(m for m in allow_marks if carried[0][m] == carried[1][m]):' infra/scripts/move-prover.py` | `leaves_on_every_id` |
| M20 | `grep -c -x -F -- '    for m in sorted(allow_marks):' infra/scripts/move-prover.py` | `pytestmark` |
| M21 | `grep -c -F -- '"ZCRYPTO_RERUN_SLOW": "1", ' infra/scripts/move-prover.py` | `slow_ledger` |
| M22 | `grep -c -x -F -- '        if common != other:' infra/scripts/move-prover.py` | `two_repositories` |
| M23 | `grep -c -x -F -- '    env.pop("PYTEST_ADDOPTS", None)' infra/scripts/move-prover.py` | `addopts` |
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
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/^    return "own" if base == item.nodeid.split("::", 1)\[0\] else base$/    return ""/' -- uv run pytest tests/test_move_prover.py -k override -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/\^(_xunit_setup_/^(_never_/' -- uv run pytest tests/test_move_prover.py -k setup_module -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/^    if unmoved := sorted(m for m in allow_marks if carried\[0\]\[m\] == carried\[1\]\[m\]):$/    if unmoved := []:/' -- uv run pytest tests/test_move_prover.py -k "leaves_on_every_id" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/^    for m in sorted(allow_marks):$/    for m in []:/' -- uv run pytest tests/test_move_prover.py -k pytestmark -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/"ZCRYPTO_RERUN_SLOW": "1", //' -- uv run pytest tests/test_move_prover.py -k slow_ledger -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation 's/^        if common != other:$/        if False:/' -- uv run pytest tests/test_move_prover.py -k two_repositories -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file infra/scripts/move-prover.py --control '1,$d' --mutation '/^    env.pop("PYTEST_ADDOPTS", None)$/d' -- uv run pytest tests/test_move_prover.py -k addopts -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Expected: each arm's last line `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 6: Commit the verdicts** `test(scripts): move-prover.py's twenty-three probe arms, through infra/scripts/mutate-probe.sh`, by the Probes constraint.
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
### Task 6: The soak data move (spec D7, D8 step 1)
**Files:**
- Modify: `tests/test_engine_soak.py`
- Create: `tests/test_engine_soak_data.py`
- [ ] **Step 1: The map.** Out of `tests/test_engine_soak.py`, into a new `tests/test_engine_soak_data.py`, in the source's order: `pytestmark = pytest.mark.data`, `test_build_null_on_real_canonical`, `test_instrument_self_check_reproduces_the_deployable_record`, `test_instrument_self_check_flags_mismatch` and `test_realized_internals_on_real_journal`, each with its `skipif` gate; every other statement stays. The new file's docstring: `The soak cases that read a real dataset or the journal mirror, each gated on it, apart from` / `` `tests/test_engine_soak.py` so a `-m "not data"` run deselects these four alone. ``
- [ ] **Step 2: The guards that read the old path.** `infra/scripts/consumers.sh tests/test_engine_soak.py` and `git grep -l -F test_engine_soak.py` over the paths outside `VAULT_EXCLUDES` list: `tests/test_engine_soak_command.py`, whose comments cite builders and a case that stay; `tests/test_engine_stub_fidelity.py`, whose `TABLE` keys `_fake_result`, which stays; the walker `tests/test_data_gated_marker.py`, which holds the mark on exactly the gated files and passes with both; six archived topics, records left as written. Nothing changes.
- [ ] **Step 3: The gate**, then the run, its own call:
```bash
uv run pytest tests/test_engine_soak.py tests/test_engine_soak_data.py tests/test_engine_soak_command.py tests/test_engine_stub_fidelity.py tests/test_data_gated_marker.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 4
```
Expected: `664 passed, 3 skipped`.
- [ ] **Step 4: Commit** `test(engine): the four data-gated soak cases move to tests/test_engine_soak_data.py with the module mark`, by the message form above.
- [ ] **Step 5: Prove the move**, by the before-tree constraint, with the one mark the move changes on purpose: `uv run python infra/scripts/move-prover.py .tmp/implementer/before . --allow-mark data`. Expected:
```
move-prover: 5814c26b197b..35720c9679c4, 2 changed file(s)
ids: 180 before over 1 file(s), 180 after over 2 file(s)
marks: retired 0 -> 0, slow 0 -> 0, data 180 -> 4
view: 180 id(s) compared; allowed mark data
view: allowed mark data on 176 id(s): test_a_non_finite_snapshot_close_degrades_with_a_reason_rather_than_escaping, test_a_tail_drop_and_an_absent_close_drop_carry_no_reason, test_an_all_active_window_judges_concentration_over_every_bar, test_an_all_flat_window_has_no_concentration_to_judge, test_analyze_soak_both_nulls_agree_on_planted_consistent_no_spurious_fragility, test_analyze_soak_both_nulls_agree_on_planted_inconsistent_no_spurious_fragility, test_analyze_soak_context_and_d4, test_analyze_soak_context_rates_over_an_empty_null_report_no_rate, test_analyze_soak_d4_bias_over_an_empty_null_is_unmeasured, test_analyze_soak_degenerate_zero_exposure, test_analyze_soak_degrades_without_internals, test_analyze_soak_fragility_flag_fires_and_requires_reconciliation, test_analyze_soak_guards_against_missing_internals_key, test_analyze_soak_invalid_null_mode_raises, test_analyze_soak_null_mode_block_bootstrap_uses_only_bootstrap, test_analyze_soak_null_mode_both_deterministic_across_runs, test_analyze_soak_null_mode_windows_matches_both_modes_gating_verdicts, test_analyze_soak_null_mode_windows_never_calls_block_bootstrap, test_analyze_soak_null_mode_windows_reproduces_todays_verdict, test_analyze_soak_planted_consistent, ...
ast: 194 statement(s) compared
readers: 91 path(s) named by the changed files, 0 reader(s) gained
move-prover: PROVEN
```
### Task 7: The converge guards split by role (spec D7, D14, D8 step 2)
**Files:**
- Modify: `tests/test_infra_converge_guards.py`, its 20 importers, `tests/test_infra_compose_templates.py`, `infra/ansible/roles/{cache,capture,ops}/tasks/main.yml`, `infra/ansible/roles/cache_link/defaults/main.yml`
- Create: `tests/ansible_tasks.py`, `tests/test_infra_capture_site.py`, `tests/test_infra_engine_arming.py`, `tests/test_infra_ops_role.py`, `tests/test_infra_nas_pull.py`, `tests/test_infra_access_and_tunnels.py`, `tests/test_infra_cache_role.py`
- [ ] **Step 1: The map**, by the decision's clusters at the base, each span by its first and last top-level statement, in the source's order, each span and the kept one less what the paragraph under the table sends to `tests/ansible_tasks.py`, several of them opening at such a name; what is not listed stays in `tests/test_infra_converge_guards.py` — the engine role's gates from `ENGINE` through `test_engine_canary_parity_is_gone`, and the cache proxy's from `PROXY_PINS_BASE` through `test_no_stat_over_a_file_that_carries_a_secret_registers_its_checksum`:

| span | to |
|---|---|
| `REPO` .. `task_index` | `tests/ansible_tasks.py` |
| `CAPTURE` .. `test_the_records_floor_and_arm_are_the_asserts_own_expression`; `DOCKER` .. `test_the_other_public_nodes_bootstrap_under_the_capture_plays_guards`; `DOCKER_HANDLERS` .. `test_the_daemon_json_task_notifies_a_handler_that_restarts_dockerd`; `ROLES` .. `test_every_register_a_preview_guard_reads_is_set_in_its_own_role` | `tests/test_infra_capture_site.py` |
| `ARMING` .. `test_arming_backstop_reads_the_real_committed_files` | `tests/test_infra_engine_arming.py` |
| `OPS` .. `test_ops_pins_override_echo_fires_only_on_an_accepted_override`; `OPS_TIMER_ENABLE` .. `test_the_chain_root_has_one_writer`; `_unit_install` .. `test_every_ops_probe_never_fails_the_play`; `OPS_DIGEST_GATE` .. `test_every_image_consuming_ops_task_is_gated_on_the_digest`; `OPS_PINS_ECHO` .. `test_the_copied_role_alone_reds_nothing` | `tests/test_infra_ops_role.py` |
| `NAS` .. `test_nas_hash_scope_guard_refuses_what_the_cli_would`; `NAS_ENV_TEMPLATE` .. `test_the_vintages_source_the_env_renders_reaches_the_pull_through_compose` | `tests/test_infra_nas_pull.py` |
| `ACCESS_TASKS` .. `test_no_early_boot_unit_waits_on_or_binds_to_a_later_unit`; `CACHE_LINK` .. `test_the_zcache_ports_are_one_value_in_every_declaration` | `tests/test_infra_access_and_tunnels.py` |
| `CACHE` .. `test_cache_alloy_drift_assert_runs_only_where_it_cannot_be_repaired` | `tests/test_infra_cache_role.py` |

Every name an importer takes, and every name two of the files read, goes to `tests/ansible_tasks.py`, which every part imports as `tests.ansible_tasks`, the importers' spelling, so the module is one object (spec D5); the measured move put there `REPO`, `ANSIBLE`, `load_tasks`, `find_task`, `truthy`, `assert_that`, `when_conditions`, `set_facts`, `refreshes_the_apt_cache`, `task_index`, `CAPTURE`, `BOUNDARY`, `ENGINE`, `_render`, `OPS`, `NAS`, `iter_tasks`, `_first_balanced_group`, `CACHE_LINK`, `CACHE_LINK_TASKS` and `CACHE`. Docstrings: `tests/ansible_tasks.py` — what the converge-guard tests and the role tests beside them share, and that a path named only there maps to no test; each part — its subject and, in full, the files it reads, closing with the clause of the ruling *A part's docstring*; each list below is every tracked file the part's span reaches through a path its code builds from `REPO`, `ANSIBLE`, `ROLES` or a constant of them, by an AST walk of the file at the base that evaluates `/` over those names and string constants, and, read by hand, the three builds that walk leaves unevaluated, each listed below beside its part: a loop over a constant tuple, `ANSIBLE / "host_vars" / host / "vars.yml"` over `MESH_MEMBERS` in `_mesh_vars` and `test_each_zcache_peer_key_is_one_variable_every_member_renders`; a constant's parent, `SITE.parent / "roles" / "engine" / "defaults" / "main.yml"` in `test_journal_probe_path_matches_the_engine_role_default`; and a name the test pins to a literal, `CACHE.parents[1] / "templates" / f"{f}.j2"` over the three daemon files `test_cache_render_covers_the_daemon_files_and_each_has_a_template` asserts; a path reached only through a glob or through names read from data the test does not pin — `ROLES.iterdir()`, `OPS_ROLE.rglob("*")` and a task's `src:` resolved by `path_dwim_relative` — left out (spec D4): capture site `infra/ansible/roles/capture/tasks/main.yml`, `infra/ansible/roles/engine/defaults/main.yml`, `infra/ansible/site.yml`, `infra/ansible/bootstrap.yml`, `infra/ansible/roles/docker/tasks/main.yml`, `infra/ansible/roles/docker/handlers/main.yml`, `infra/ansible/roles/base/tasks/main.yml`, `infra/ansible/roles/chrony/tasks/main.yml`, `infra/ansible/roles/chrony/handlers/main.yml`, `infra/ansible/roles/fail2ban/tasks/main.yml`, `infra/ansible/roles/fail2ban/handlers/main.yml`, `infra/ansible/roles/firewall/tasks/main.yml`, `infra/ansible/roles/firewall/handlers/main.yml`, `infra/ansible/roles/hc/tasks/main.yml`, `infra/ansible/roles/ops/tasks/main.yml`, `infra/scripts/deploy-log-audit.py`; arming `infra/ansible/roles/engine/tasks/main.yml`, `infra/ansible/host_vars/zcrypto/vars.yml`, `cli/engine/order-semantics-verified.json`, `pyproject.toml`; ops role `infra/ansible/roles/ops/tasks/main.yml`, `.../ops/defaults/main.yml`, `.../ops/templates/compose.yaml.j2`, `infra/ansible/host_vars/zcrypto-ops/vars.yml`, and `infra/ansible/host_vars/zcrypto/vars.yml` with the reason `infra/scripts/move-prover.py` reads `zcrypto-ops` as the word `zcrypto` (spec D18); NAS pull `infra/ansible/roles/nas/tasks/main.yml`, `.../nas/templates/env.j2`, `infra/nas/compose.yaml`, `infra/nas/pull-entrypoint.sh`; access and tunnels `infra/ansible/roles/access/tasks/main.yml`, `infra/ansible/roles/access/defaults/main.yml`, `infra/ansible/roles/access/templates/zaccess0.conf.j2`, `infra/ansible/roles/access_ops/tasks/main.yml`, `infra/ansible/roles/access_ops/defaults/main.yml`, `infra/ansible/roles/access_ops/templates/zaccess0.conf.j2`, `infra/ansible/roles/access_ops/templates/zaccess-agentboard.service.j2`, `infra/ansible/roles/access_ops/templates/zaccess-agentboard-start.sh.j2`, `infra/ansible/roles/cache_link/tasks/main.yml`, `infra/ansible/roles/cache_link/defaults/main.yml`, `infra/ansible/roles/cache_link/templates/zcache0.conf.j2`, `infra/ansible/group_vars/access_host/vars.yml`, `infra/ansible/group_vars/cache_host/vars.yml`, `infra/ansible/host_vars/zcrypto/vars.yml`, `infra/ansible/host_vars/zcrypto-valkey1/vars.yml`, `infra/ansible/host_vars/zcrypto-valkey2/vars.yml`, `infra/ansible/host_vars/zcrypto-valkey3/vars.yml`; cache role `infra/ansible/roles/cache/{tasks,defaults,handlers}/main.yml` spelled out, `infra/ansible/roles/cache/templates/valkey.conf.j2`, `infra/ansible/roles/cache/templates/sentinel.conf.j2`, `infra/ansible/roles/cache/templates/users.acl.j2` and `infra/ansible/roles/cache_link/tasks/main.yml`; the kept file keeps its docstring and names `infra/ansible/roles/engine/tasks/main.yml` and `infra/ansible/roles/capture/tasks/main.yml`.
- [ ] **Step 2: The guards that read the old path**, changed in this commit:
  - Each of the 20 importers' `from tests.test_infra_converge_guards import` reads `from tests.ansible_tasks import`: `tests/alloy_part.py`, `tests/role_render.py` and the 18 `tests/test_*.py` the measured `git grep` lists.
  - `infra/ansible/roles/cache/tasks/main.yml`'s `Tests: tests/test_infra_converge_guards.py.` reads `Tests: tests/test_infra_cache_role.py.`; `infra/ansible/roles/capture/tasks/main.yml`'s reads `Tests: tests/test_infra_capture_site.py.`; `infra/ansible/roles/ops/tasks/main.yml`'s reads `Tests: tests/test_infra_ops_role.py.`; `infra/ansible/roles/cache_link/defaults/main.yml`'s `tests/test_infra_converge_guards.py holds the three to one value.` reads `tests/test_infra_access_and_tunnels.py holds the three to one value.`
  - `tests/test_infra_compose_templates.py`'s comment `test_infra_converge_guards.py pins the probe` reads `test_infra_ops_role.py pins the probe`.
  - `tests/test_config_selectors_are_parsed.py` keeps its `_GRANDFATHERED` entry for the kept file; the one site the guard newly reads in a part, `tests/test_infra_nas_pull.py`'s `walked = [key for key in keys if any(key in line for line in entrypoint)]`, takes on the line above it `    # config-selector-ok: each key is searched for on the transport lines, which the comprehension above selected` — a comment, so the move stays pure.
  - `.claude/rules/fleet-deploys.md` cites the kept file and two of its cases, which stay. The archived topics and `docs/reference/ops-journal/2026-10.md` are records, left as written.
- [ ] **Step 3: The gate**, then the run, its own call — the changed test files and the selector guard:
```bash
uv run pytest tests/test_access_alloy_tag.py tests/test_alloy_container_recreate.py tests/test_alloy_tag.py tests/test_cache_alloy_tag.py tests/test_capture_alloy_tag.py tests/test_data_gated_run.py tests/test_hc_selfcheck.py tests/test_infra_access_and_tunnels.py tests/test_infra_alloy_apt.py tests/test_infra_caddy_mirror.py tests/test_infra_cache_role.py tests/test_infra_capture_site.py tests/test_infra_compose_templates.py tests/test_infra_converge_guards.py tests/test_infra_edge_role.py tests/test_infra_engine_arming.py tests/test_infra_grafana_watchdog.py tests/test_infra_hc_role.py tests/test_infra_mon_role.py tests/test_infra_mon_token.py tests/test_infra_nas_pull.py tests/test_infra_node_common.py tests/test_infra_ops_role.py tests/test_mon_selfcheck.py tests/test_nas_alloy_tag.py tests/test_ops_alloy_tag.py tests/test_config_selectors_are_parsed.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 16
```
Expected: `1709 passed, 44 warnings`.
- [ ] **Step 4: Commit** `test(infra): the converge guards split by role, their shared helpers in tests/ansible_tasks.py`, by the message form above.
- [ ] **Step 5: Prove the move**: `uv run python infra/scripts/move-prover.py .tmp/implementer/before .`. Expected:
```
move-prover: 35720c9679c4..c4ea43aa0b7c, 33 changed file(s)
ids: 1288 before over 20 file(s), 1288 after over 26 file(s)
marks: retired 0 -> 0, slow 0 -> 0, data 0 -> 0
view: 1288 id(s) compared
ast: 1345 statement(s) compared
readers: 266 path(s) named by the changed files, 44 reader(s) gained
move-prover: PROVEN
```
`tests/test_infra_ops_role.py`, 45798 bytes, is past the tests proxy; its two-fold copy's read refused at 38375 tokens, so it reads 19,188.
### Task 8: Ops daily — the nets to conftest, the guard, then the split (spec D5, D7, D8 step 3)
**Files:**
- Modify: `tests/conftest.py`, `tests/test_ops_daily.py`, `tests/test_ops_daily_soak.py`, `infra/scripts/ops_daily.py`, `infra/scripts/host_run_sh.py`
- Create: `tests/test_conftest_nets.py`, `tests/ops_daily_fixtures.py`, `tests/test_ops_daily_readers.py`, `tests/test_ops_daily_classify.py`, `tests/test_ops_daily_classify_hosts.py`, `tests/test_ops_daily_hosts.py`
- [ ] **Step 1: The nets.** In `tests/conftest.py`, before the lines
```python
@pytest.hookimpl(wrapper=True)
def pytest_collection_modifyitems(config, items):
```
insert:
```python
# The nets a test file once carried by defining them, each keyed on the test files it covers, named one by one and never
# by a prefix: a file renamed out of its set loses the net silently, which tests/test_conftest_nets.py refuses for a file
# that imports the net's subject. Each net's body returns at once for a test outside its set.
OPS_DAILY_TESTS = ("test_ops_daily.py", "test_ops_daily_soak.py")


@pytest.fixture(autouse=True)
def statements_off_the_mount(request, monkeypatch, tmp_path):
    """Under a parent that lists one entry, which the mount check reads as mounted."""
    if request.path.name not in OPS_DAILY_TESTS:
        return None
    root = tmp_path / "mnt" / "kraken-statements"
    (root.parent / "kraken-trades").mkdir(parents=True)
    monkeypatch.setattr(request.module.ops_daily, "STATEMENTS", root)
    return root


@pytest.fixture(autouse=True)
def live_soak_run(request, monkeypatch):
    """Every test of `OPS_DAILY_TESTS` gets a refusing `soak_run`: a test that drives `main(["report"])` and forgets to
    stub it then fails loudly here instead of starting a real `soak-check` against the production journal mount from
    inside the suite. The cases that drive the runner itself take this fixture's value, which is the real one --
    `monkeypatch` has already replaced the module attribute by the time they run."""
    if request.path.name not in OPS_DAILY_TESTS:
        return None
    ops_daily = request.module.ops_daily
    real = ops_daily.soak_run

    def refuse(journal_dir):
        raise AssertionError(f"soak_run reached the live runner with {journal_dir} -- this test must stub it")

    monkeypatch.setattr(ops_daily, "soak_run", refuse)
    return real


@pytest.fixture(autouse=True)
def passing_rolling_head(request, monkeypatch):
    """Every test of `OPS_DAILY_TESTS` reads an ok rolling head, so a case driving `main(["report"])` keeps its exit code
    with no hub mounted. The reader's own cases take this fixture's value, which is the real reader."""
    if request.path.name not in OPS_DAILY_TESTS:
        return None
    ops_daily = request.module.ops_daily
    real = ops_daily.read_rolling_head

    def passing(*, now, root, tape_root):
        return ops_daily.Check(ops_daily.ROLLING_CHECK, str(root), ok=True, value="head stubbed by the suite")

    monkeypatch.setattr(ops_daily, "read_rolling_head", passing)
    return real
```
Out of `tests/test_ops_daily.py`, delete `statements_off_the_mount`, `live_soak_run` and `passing_rolling_head` with their decorators. In `tests/test_ops_daily_soak.py`, delete the two import lines `    live_soak_run,  # noqa: F401 -- autouse: this import is what registers it in this module` and `    passing_rolling_head,  # noqa: F401 -- autouse, registered here by this import as \`live_soak_run\` is`, and the lines
```python
`tests/test_ops_daily.py`, which still names both scripts for `tests/test_scripts_have_tests.py` and still
holds the payload builders and the autouse refusal, because report cases there stub `soak_run` with them."""
```
read:
```python
`tests/test_ops_daily.py`, which still names both scripts for `tests/test_scripts_have_tests.py` and still
holds the payload builders, because report cases there stub `soak_run` with them; the autouse refusals are
`tests/conftest.py`'s, keyed on this file by name."""
```
- [ ] **Step 2: The guard.** Create `tests/test_conftest_nets.py`:
```python
"""`tests/conftest.py`'s nets keyed on a file set, proven by effect: the conftest that ships is copied into a scratch tree
beside one probe file for each test file of the tree, each covered file among them, and each probe asserts which nets
reached it, none outside its sets. A listing cannot prove it, since a gated net is on every item by name, inside its set
or out."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

CONFTEST = Path(__file__).resolve().parent / "conftest.py"
TESTS = Path(__file__).resolve().parent


def _importing(*modules: str) -> re.Pattern[str]:
    """An import of any of the modules, under each spelling the suite admits: the bare stem pytest's prepend mode loads a
    module under, `tests.<stem>`, and `from tests import <stem>`, a parenthesized list's among them."""
    names = "|".join(modules)
    spellings = (
        rf"^\s*(?:from|import)\s+(?:tests\.)?(?:{names})\b",
        rf"^\s*from\s+tests\s+import\s+(?:\([^)]*?|[^\n(]*?)\b(?:{names})\b",
    )
    return re.compile("|".join(spellings), re.M)


# Each covered file and the nets that reach it, written here rather than read from the conftest, so a set narrowed or
# widened there disagrees with this table; every other test file is reached by none.
COVERED = {
    "test_ops_daily.py": {"ops_daily"},
    "test_ops_daily_soak.py": {"ops_daily"},
}
# An import of the module a net moved out of, under any spelling `_importing` reads: a file that borrows the subject
# borrows the net.
SUBJECTS = {"ops_daily": _importing("test_ops_daily", "ops_daily_fixtures")}
# Each net's stand-in subject in a probe file, and what holds of it once the net has run.
PROBES = {
    "ops_daily": (
        "ops_daily = types.SimpleNamespace(STATEMENTS=None, soak_run=None, read_rolling_head=None)",
        (
            "ops_daily.STATEMENTS is not None",
            "getattr(ops_daily.soak_run, '__name__', None) == 'refuse'",
            "getattr(ops_daily.read_rolling_head, '__name__', None) == 'passing'",
        ),
    ),
}


def _probed() -> list[str]:
    """Every test file of the tree and every covered name: a set widened onto any file the tree holds meets a probe that
    expects no net there."""
    return sorted({path.name for path in TESTS.glob("test_*.py")} | set(COVERED))


def _probe(nets: set[str]) -> str:
    head = "import types\n\n" + "\n".join(setup for setup, _ in PROBES.values()) + "\n\n\ndef test_the_nets():\n"
    return head + "".join(
        f"    assert ({check}) is {net in nets}, {check!r}\n" for net, (_, checks) in PROBES.items() for check in checks
    )


def test_each_net_reaches_the_files_of_its_set_and_no_other(tmp_path):
    (tmp_path / "conftest.py").write_text(CONFTEST.read_text())
    names = _probed()
    for name in names:
        (tmp_path / name).write_text(_probe(COVERED.get(name, set())))
    run = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--rootdir", str(tmp_path)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert run.returncode == 0 and f"{len(names)} passed" in run.stdout, run.stdout + run.stderr


def test_every_test_file_that_imports_a_nets_subject_sits_in_its_set():
    stray = sorted(
        (path.name, net)
        for path in TESTS.glob("test_*.py")
        for net, form in SUBJECTS.items()
        if form.search(path.read_text()) and net not in COVERED.get(path.name, set())
    )
    assert stray == []


def test_the_subject_scan_sees_each_spelling_of_an_import():
    form = _importing("test_widget", "widget_fixtures")
    seen = (
        "import test_widget\n",
        "from widget_fixtures import X\n",
        "from tests.test_widget import X\n",
        "import tests.widget_fixtures as w\n",
        "from tests import widget_fixtures\n",
        "from tests import kit, test_widget as w\n",
        "from tests import (\n    kit,\n    widget_fixtures,\n)\n",
    )
    unseen = (
        "from tests import kit\nNAME = 'widget_fixtures'\n",
        "import widget_fixtures_two\n",
        "from tests import test_widgets\n",
    )
    assert [bool(form.search(text)) for text in seen + unseen] == [True] * len(seen) + [False] * len(unseen)
```
- [ ] **Step 3: The gate**, then the run, its own call — the direct readers of the four changed files:
```bash
T="$(infra/scripts/consumers.sh --tests --direct tests/conftest.py tests/test_conftest_nets.py tests/test_ops_daily.py tests/test_ops_daily_soak.py 2>.tmp/implementer/cons.err)"
uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 4
```
Expected: `1039 passed` — the measured `644 passed` of `tests/test_conftest_nets.py`, the two ops-daily files and `tests/test_empty_k_guard.py`, and the 395 of the readers it adds: the ten conftest readers' 260, `tests/test_engine_metrics.py`'s 89, `tests/test_consumers_sh.py`'s 28 and `tests/test_move_prover.py`'s 18.
- [ ] **Step 4: Commit** `test(scripts): the ops-daily nets move to tests/conftest.py keyed on their file set, held by tests/test_conftest_nets.py`, by the message form above; it is no move, so the prover does not run.
- [ ] **Step 5: Probe** each arm on the committed tree, its count first. O1 narrows the set, O2 widens it onto `tests/test_host_run_sh.py`, a file of the tree outside every set, O3 drops a borrower's row from the guard's own table, O4 blinds the scan to `from tests import`.

| Arm | Count, its own call | Case |
|---|---|---|
| O1 | `grep -c -x -F -- 'OPS_DAILY_TESTS = ("test_ops_daily.py", "test_ops_daily_soak.py")' tests/conftest.py` | `each_net_reaches` |
| O2 | `grep -c -x -F -- 'OPS_DAILY_TESTS = ("test_ops_daily.py", "test_ops_daily_soak.py")' tests/conftest.py` | `each_net_reaches` |
| O3 | `grep -c -x -F -- '    "test_ops_daily_soak.py": {"ops_daily"},' tests/test_conftest_nets.py` | `imports_a_nets_subject` |
| O4 | `grep -c -F -- 'tests\s+import' tests/test_conftest_nets.py` | `each_spelling` |
```bash
infra/scripts/mutate-probe.sh --file tests/conftest.py --control '1,$d' --mutation 's/^OPS_DAILY_TESTS = ("test_ops_daily.py", "test_ops_daily_soak.py")$/OPS_DAILY_TESTS = ("test_ops_daily.py",)/' -- uv run pytest tests/test_conftest_nets.py -k each_net_reaches -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file tests/conftest.py --control '1,$d' --mutation 's/^OPS_DAILY_TESTS = ("test_ops_daily.py", /OPS_DAILY_TESTS = ("test_host_run_sh.py", "test_ops_daily.py", /' -- uv run pytest tests/test_conftest_nets.py -k each_net_reaches -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file tests/test_conftest_nets.py --control 's/^SUBJECTS = .*/SUBJECTS = {"ops_daily": re.compile(r".")}/' --mutation '/^    "test_ops_daily_soak.py": {"ops_daily"},$/d' -- uv run pytest tests/test_conftest_nets.py -k imports_a_nets_subject -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file tests/test_conftest_nets.py --control 's/^    names = "|".join(modules)$/    names = "(?!)"/' --mutation '/tests\\s+import/d' -- uv run pytest tests/test_conftest_nets.py -k each_spelling -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Expected: each arm's last line `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 6: Commit the verdicts** `test(scripts): the ops-daily nets' four probe arms, through infra/scripts/mutate-probe.sh`, by the Probes constraint.
- [ ] **Step 7: The map.** Out of `tests/test_ops_daily.py`, each statement by the facts' assignment (`/home/zhaow/Projects/zcrypto-kraken/.local/reads-archive/claude/refine-round-26/round/scripts/opsdaily_assign.json`, the main checkout's, read in place, since the worktree's `.local/` holds no copy; its `assign` table keyed by name), and the ten statements the base added since, which the table does not hold, by name in the bullets below:
  - `tests/ops_daily_fixtures.py`: the module load of `infra/scripts/ops_daily.py` and of `host_run_sh.py`, from `_SCRIPT` through `_fleet_spec.loader.exec_module(host_run_sh)`; every statement the table calls `harness` but the three nets; `DAY`, `_canned`, `_recording`, `_raises`, `_rules`, `_EMPTY_HISTORY` and `_identity`; and what two files read — the measured move put there `_RUNBOOKS`, `_DESTRUCTIVE`, `_destructive`, `_runbook_commands`, `_wrapper_runs`, `_HOST_RUN_SH` and `_assert_the_wrapper_route` beside them.
  - `tests/test_ops_daily_readers.py`: the table's `alerts`, `verdict`, `deadmen` and `logs`.
  - `tests/test_ops_daily_classify.py`: its `classifier` statements whose line at `67e0631df` falls in 697-1193, 1519-1844 or 2718-2810 — the shapes, the escapes, the read-safe roots and the grep pins.
  - `tests/test_ops_daily_classify_hosts.py`: its other `classifier` statements — on-host resolution, the ssh and fleet tables, the telemetry hosts, the engine read shapes, the rolling classify cases — and `test_the_live_resolver_follows_links_batched_through_the_wrapper`.
  - `tests/test_ops_daily_hosts.py`: the table's `hostreads` and `rolling`, and `test_the_measured_host_reading_passes_and_costs_exactly_one_host_read`, `test_the_judge_admits_every_block_ops_daily_hands_the_wrapper`, `test_a_refusal_the_wrapper_names_on_stderr_reaches_the_rows_value`, `test_each_host_check_reads_through_the_wrapper_with_its_block_on_stdin`, `test_no_field_the_upgrade_reader_reads_is_dropped_from_the_block` and `test_the_agentboard_block_is_read_only_and_names_the_ops_host`.
  - Kept in `tests/test_ops_daily.py`, its docstring as it is: `reminders`, `report`, `descriptions`, `deploys`, `shim`.
Every file imports `ops_daily` and what else it reads from `tests.ops_daily_fixtures`. Docstrings, each naming `infra/scripts/ops_daily.py`: the fixtures module — the one load, registered as `ops_daily`, imported under this one spelling so every file patches one module object, the nets being conftest's; readers — the Grafana- and Loki-side readers, through `infra/scripts/grafana_auth.py`; classify — the classifier's shapes, escapes, read-safe roots and grep pins, held to the commands `infra/runbooks/engine.md` runs and the destructive ones `CLAUDE.md` forbids; classify hosts — on-host resolution through `infra/scripts/host-run.sh`, the tables of `infra/scripts/host_run_sh.py`, held to `infra/runbooks/engine.md` and `infra/ansible/scripts/converge.sh`'s destructive token; hosts — the reads through `infra/scripts/host_run_sh.py`'s judge, the pass they reach reading `infra/scripts/grafana_auth.py`.
- [ ] **Step 8: The guards that read the old path.** In `tests/conftest.py`, `OPS_DAILY_TESTS = ("test_ops_daily.py", "test_ops_daily_soak.py")` reads
```python
OPS_DAILY_TESTS = (
    "test_ops_daily.py",
    "test_ops_daily_classify.py",
    "test_ops_daily_classify_hosts.py",
    "test_ops_daily_hosts.py",
    "test_ops_daily_readers.py",
    "test_ops_daily_soak.py",
)
```
and `tests/test_conftest_nets.py`'s `COVERED` gains, after its `test_ops_daily.py` row, the four rows `"test_ops_daily_classify.py": {"ops_daily"},`, `"test_ops_daily_classify_hosts.py": {"ops_daily"},`, `"test_ops_daily_hosts.py": {"ops_daily"},` and `"test_ops_daily_readers.py": {"ops_daily"},`. In `tests/test_ops_daily_soak.py`, `from test_ops_daily import (` reads `from tests.ops_daily_fixtures import (`, and its docstring's last sentence reads `` `tests/test_ops_daily.py`, which still names both scripts for `tests/test_scripts_have_tests.py`; the payload `` / `` builders are `tests/ops_daily_fixtures.py`'s, because report cases stub `soak_run` with them, and the autouse `` / `` refusals are `tests/conftest.py`'s, keyed on this file by name.""" ``. Unchanged and still true: `tests/test_scripts_have_tests.py` (the kept file names both scripts), `tests/test_consumers_sh.py`'s walker case (the kept file still globs `infra/`), `.claude/skills/zcrypto-refdata-sweep/SKILL.md` and `infra/runbooks/drills-telemetry.md` (their cited cases stay in the kept file); `docs/reference/ops-journal/2026-10.md` is a record. `infra/scripts/host_run_sh.py`'s docstring, which names the old file as the fleet table's other reader, and `infra/scripts/ops_daily.py`'s comment citing `tests/test_ops_daily.py::_ENGINE_OPTIONS_LEFT_OUT` are Step 12's (*A citation the move leaves behind*).
- [ ] **Step 9: The gate**, then the run, its own call:
```bash
uv run pytest tests/test_ops_daily.py tests/test_ops_daily_classify.py tests/test_ops_daily_classify_hosts.py tests/test_ops_daily_hosts.py tests/test_ops_daily_readers.py tests/test_ops_daily_soak.py tests/test_conftest_nets.py tests/test_scripts_have_tests.py tests/test_consumers_sh.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 4
```
Expected: `667 passed`.
- [ ] **Step 10: Commit** `test(scripts): the ops-daily tests split into six files over tests/ops_daily_fixtures.py`, by the message form above.
- [ ] **Step 11: Prove the move**, the set and the guard's table named as the guard edits of this commit: `uv run python infra/scripts/move-prover.py .tmp/implementer/before . --allow tests/conftest.py::OPS_DAILY_TESTS --allow tests/test_conftest_nets.py::COVERED`. Expected:
```
move-prover: 504df2850a9f..a6afd105824d, 10 changed file(s)
ids: 634 before over 3 file(s), 634 after over 7 file(s)
marks: retired 0 -> 0, slow 0 -> 0, data 0 -> 0
view: 634 id(s) compared
ast: 592 statement(s) compared; allowed tests/conftest.py::OPS_DAILY_TESTS; allowed tests/test_conftest_nets.py::COVERED
readers: 237 path(s) named by the changed files, 0 reader(s) gained
move-prover: PROVEN
```
Every file is under the tests proxy, the largest `tests/test_ops_daily_classify.py` at 43898 bytes, within 10 % under it, so its two-fold copy is read too (*A move task's report*).
- [ ] **Step 12: The citations the move leaves behind.** In `infra/scripts/host_run_sh.py`'s docstring, the lines
```python
`fleet_ssh_aliases` is the one parse of docs/reference/fleet.md's host table; tests/test_ops_daily.py reads the table
through it too.
```
read:
```python
`fleet_ssh_aliases` is the one parse of docs/reference/fleet.md's host table.
```
naming no reader, since `infra/scripts/consumers.sh --direct` names them and a later move would leave a list here stale; and in `infra/scripts/ops_daily.py`, `` `tests/test_ops_daily.py::_ENGINE_OPTIONS_LEFT_OUT` `` reads `` `tests/test_ops_daily_classify_hosts.py::_ENGINE_OPTIONS_LEFT_OUT` ``. Then the gate, and the run, its own call — the two scripts' direct readers: `tests/test_host_run_sh.py`, every ops-daily file, `tests/test_engine_soak.py` and `tests/test_infra_alert_rules.py`:
```bash
uv run pytest tests/test_host_run_sh.py tests/test_ops_daily.py tests/test_ops_daily_classify.py tests/test_ops_daily_classify_hosts.py tests/test_ops_daily_hosts.py tests/test_ops_daily_readers.py tests/test_ops_daily_soak.py tests/test_engine_soak.py tests/test_infra_alert_rules.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 4
```
Expected: `1756 passed`, what the same files print at the base with `tests/test_engine_soak.py`'s four data-gated cases deselected, since Task 6 moved them out, the move keeping every id. Commit `fix(scripts): the citations the ops-daily move leaves behind -- host_run_sh.py names no test file, ops_daily.py names the classifier's hosts file`, by the message form above.
### Task 9: The research command tests — the nets, then the split (spec D5, D7, D14, D8 step 4)
**Files:**
- Modify: `tests/conftest.py`, `tests/test_conftest_nets.py`, `tests/test_research_command.py`, `tests/test_registry_replay.py`, `tests/test_research_c3_asopr_reentry.py`, `tests/test_research_p1_reprice.py`, `tests/test_research_p1_revalidation.py`, `tests/slow-cases.txt`, `tests/retired_subjects.py`, `tests/test_retired_subjects.py`, `cli/research/subjects.py`
- Create: `tests/research_fixtures.py`, `tests/research_b2_fixtures.py`, `tests/research_family_fixtures.py`, `tests/test_research_command_attempts.py`, `tests/test_research_subjects_contract.py`, and the 19 family files the map names
- [ ] **Step 1: The nets.** In `tests/conftest.py`, before the `pytest_collection_modifyitems` hook, insert:
```python
# The research command's tests and those that borrow their helpers: no case reaches the committed registry, ledger or
# trial-attempts log, or reads the checkout's own HEAD.
RESEARCH_TESTS = (
    "test_registry_replay.py",
    "test_research_c3_asopr_reentry.py",
    "test_research_command.py",
    "test_research_p1_reprice.py",
    "test_research_p1_revalidation.py",
)
# The research command's own tests alone: the replays read the real liquidations blocks.
LIQUIDATIONS_TESTS = ("test_research_command.py",)


@pytest.fixture(autouse=True)
def _registry_default_off_the_committed_ledger(request, tmp_path, monkeypatch):
    """`TrialRegistry(registry or _REGISTRY).append` writes wherever `_REGISTRY` points, so no test of `RESEARCH_TESTS`
    may start or end with it on the committed ledger."""
    if request.path.name not in RESEARCH_TESTS:
        yield
        return
    from cli.research import command as research_command

    monkeypatch.setattr("cli.research.command._REGISTRY", tmp_path / "unanchored-registry.jsonl")
    yield
    assert research_command._REGISTRY != TMP_ROOT.parent / "docs" / "reference" / "trial-registry.jsonl", (
        "this test left cli.research.command._REGISTRY on the committed trial registry"
    )


@pytest.fixture(autouse=True)
def _ledger_default_off_the_committed_file(request, tmp_path, monkeypatch):
    """`ReadingLedger(ledger or _LEDGER).append` writes wherever `_LEDGER` points, so no test of `RESEARCH_TESTS` may
    start or end with it on the committed readings ledger."""
    if request.path.name not in RESEARCH_TESTS:
        yield
        return
    from cli.research import command as research_command
    from tests.test_trial_registry_provenance import LEDGER

    monkeypatch.setattr("cli.research.command._LEDGER", tmp_path / "unanchored-ledger.jsonl")
    yield
    assert research_command._LEDGER != LEDGER, "this test left cli.research.command._LEDGER on the committed readings ledger"


@pytest.fixture(autouse=True)
def _clean_tree(request, monkeypatch):
    """The register path reads the code root's HEAD and status: no verdict of `RESEARCH_TESTS` may depend on the checkout
    it runs in."""
    if request.path.name not in RESEARCH_TESTS:
        return
    from cli.research import command as research_command

    monkeypatch.setattr(research_command, "_tree_state", lambda root: ("a" * 40, ""))


@pytest.fixture(autouse=True)
def _attempts_log(request, tmp_path, monkeypatch, _attempts_log_in_tmp_path) -> Path | None:
    if request.path.name not in RESEARCH_TESTS:
        return None
    from cli.registry import budget

    path = attempts.log_path(TMP_ROOT.parent)
    path.parent.mkdir(parents=True)
    log_id = attempts.init_log(path, host="zcrypto-test")
    (tmp_path / "trial-attempt-logs.txt").write_text(f"{log_id} zcrypto-test\n")
    monkeypatch.setattr(attempts, "landed", lambda code_root, registry, ledger: attempts.files_landed(registry, ledger))
    monkeypatch.setitem(budget.BUCKET_OF, "STUB", None)
    return path


@pytest.fixture(autouse=True)
def _liquidations_blocks_unattested(request, monkeypatch):
    """Keeps the read guard inert over a fixture's synthetic `liquidations-daily` and `liquidations-frozen`."""
    if request.path.name not in LIQUIDATIONS_TESTS:
        return
    from cli.data import sync

    attested = sync._sidecar_by_dataset()
    blocks = ("liquidations-daily", "liquidations-frozen")
    monkeypatch.setattr(sync, "_sidecar_by_dataset", lambda: {name: s for name, s in attested.items() if name not in blocks})
```
Out of `tests/test_research_command.py`, delete `_registry_default_off_the_committed_ledger`, `_ledger_default_off_the_committed_file`, `_clean_tree`, `_attempts_log` and `_liquidations_blocks_unattested` with their decorators, and the import `from cli.data import sync`, which only the last read; its comment `# Read at import: the autouse fixtures below move both before every test.` reads ``# Read at import: `tests/conftest.py`'s autouse nets move both before every test.``. In `tests/test_registry_replay.py`, delete the four import lines that apply the first four nets by name (`_attempts_log`, `_clean_tree`, `_ledger_default_off_the_committed_file`, `_registry_default_off_the_committed_ledger`, each with its `# noqa: F401 -- autouse` comment).
- [ ] **Step 2: The guard's rows.** In `tests/test_conftest_nets.py`, the lines
```python
    "test_ops_daily_soak.py": {"ops_daily"},
}
# An import of the module a net moved out of, under any spelling `_importing` reads: a file that borrows the subject
# borrows the net.
SUBJECTS = {"ops_daily": _importing("test_ops_daily", "ops_daily_fixtures")}
```
read:
```python
    "test_ops_daily_soak.py": {"ops_daily"},
    "test_registry_replay.py": {"research"},
    "test_research_c3_asopr_reentry.py": {"research"},
    "test_research_command.py": {"research", "liquidations"},
    "test_research_p1_reprice.py": {"research"},
    "test_research_p1_revalidation.py": {"research"},
}
# An import of the module a net moved out of, under any spelling `_importing` reads: a file that borrows the subject
# borrows the net, but for the files named beside it, with the reason.
_RESEARCH = _importing("test_research_command", "research_fixtures")
SUBJECTS = {
    "ops_daily": (_importing("test_ops_daily", "ops_daily_fixtures"), ()),
    "research": (_RESEARCH, ()),
    # These borrow helpers alone, and the replay reads the real liquidations blocks the net drops.
    "liquidations": (
        _RESEARCH,
        (
            "test_registry_replay.py",
            "test_research_c3_asopr_reentry.py",
            "test_research_p1_reprice.py",
            "test_research_p1_revalidation.py",
        ),
    ),
}
```
the lines
```python
            "getattr(ops_daily.read_rolling_head, '__name__', None) == 'passing'",
        ),
    ),
}
```
read:
```python
            "getattr(ops_daily.read_rolling_head, '__name__', None) == 'passing'",
        ),
    ),
    "research": (
        "import cli.research.command as research_command\nfrom cli.registry import budget",
        (
            "research_command._REGISTRY.name == 'unanchored-registry.jsonl'",
            "research_command._LEDGER.name == 'unanchored-ledger.jsonl'",
            "research_command._tree_state.__name__ == '<lambda>'",
            "budget.BUCKET_OF.get('STUB', 0) is None",
        ),
    ),
    "liquidations": ("from cli.data import sync", ("sync._sidecar_by_dataset.__name__ == '<lambda>'",)),
}
```
and the lines
```python
        for net, form in SUBJECTS.items()
        if form.search(path.read_text()) and net not in COVERED.get(path.name, set())
```
read:
```python
        for net, (form, exempt) in SUBJECTS.items()
        if path.name not in exempt and form.search(path.read_text()) and net not in COVERED.get(path.name, set())
```
- [ ] **Step 3: The gate**, then the run, its own call — the direct readers of the four changed files:
```bash
T="$(infra/scripts/consumers.sh --tests --direct tests/conftest.py tests/test_conftest_nets.py tests/test_research_command.py tests/test_registry_replay.py 2>.tmp/implementer/cons.err)"
uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 16
```
Expected: `1437 passed, 2 skipped` — the measured `1033 passed, 2 skipped` of the research command file, its four importers, `tests/test_conftest_nets.py` and `tests/test_empty_k_guard.py`, and the 404 of the readers it adds: the ten conftest readers' 260, `tests/test_engine_metrics.py`'s 89, `tests/test_move_prover.py`'s 18 and `tests/test_ops_daily_soak.py`'s 37, whose docstring Task 8 makes name `tests/conftest.py`.
- [ ] **Step 4: Commit** `test(research): the research command tests' five nets move to tests/conftest.py keyed on their file sets`, by the message form above.
- [ ] **Step 5: Probe** each arm on the committed tree, its count first. R1 deletes line 256, the command file's row in `RESEARCH_TESTS`; R2 empties `LIQUIDATIONS_TESTS`; R3 widens it onto the replay; R4 widens `RESEARCH_TESTS` onto `tests/test_research_b2_liq_derisk_threshold_basis.py`, a file of the tree outside every set; R5 drops a borrower's row.

| Arm | Count, its own call | Case |
|---|---|---|
| R1 | `sed -n 256p tests/conftest.py`, printing `    "test_research_command.py",` | `each_net_reaches` |
| R2 | `grep -c -x -F -- 'LIQUIDATIONS_TESTS = ("test_research_command.py",)' tests/conftest.py` | `each_net_reaches` |
| R3 | `grep -c -x -F -- 'LIQUIDATIONS_TESTS = ("test_research_command.py",)' tests/conftest.py` | `each_net_reaches` |
| R4 | `grep -c -x -F -- 'RESEARCH_TESTS = (' tests/conftest.py` | `each_net_reaches` |
| R5 | `grep -c -x -F -- '    "test_research_c3_asopr_reentry.py": {"research"},' tests/test_conftest_nets.py` | `imports_a_nets_subject` |
```bash
infra/scripts/mutate-probe.sh --file tests/conftest.py --control '1,$d' --mutation '256d' -- uv run pytest tests/test_conftest_nets.py -k each_net_reaches -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file tests/conftest.py --control '1,$d' --mutation 's/^LIQUIDATIONS_TESTS = ("test_research_command.py",)$/LIQUIDATIONS_TESTS = ()/' -- uv run pytest tests/test_conftest_nets.py -k each_net_reaches -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file tests/conftest.py --control '1,$d' --mutation 's/^LIQUIDATIONS_TESTS = (/LIQUIDATIONS_TESTS = ("test_registry_replay.py", /' -- uv run pytest tests/test_conftest_nets.py -k each_net_reaches -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file tests/conftest.py --control '1,$d' --mutation 's/^RESEARCH_TESTS = ($/RESEARCH_TESTS = ("test_research_b2_liq_derisk_threshold_basis.py",/' -- uv run pytest tests/test_conftest_nets.py -k each_net_reaches -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file tests/test_conftest_nets.py --control 's/^_RESEARCH = .*/_RESEARCH = re.compile(r".")/' --mutation '/^    "test_research_c3_asopr_reentry.py": {"research"},$/d' -- uv run pytest tests/test_conftest_nets.py -k imports_a_nets_subject -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Expected: each arm's last line `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 6: Commit the verdicts** `test(research): the research nets' five probe arms, through infra/scripts/mutate-probe.sh`, by the Probes constraint.
- [ ] **Step 7: The map.** The file has no section headers and has taken no commit since `67e0631df`, so its clusters are `loc-subjects.md`'s at that commit, each span by its first and last top-level statement, in the source's order; what is not listed stays in `tests/test_research_command.py` — the command's register, eval, reading, tree and rolling cases, `test_a_price_file_the_union_cannot_read_is_refused_naming_it` (a live case of the union read) and the stray C3 case `test_the_c3_reentry_trial_refuses_a_plain_eval_and_another_count_before_any_read`, an eval refusal of the command's own (spec D14):

| span | to |
|---|---|
| `test_a_production_subject_honours_window_all_the_way_down_to_the_reads`; `test_every_subject_declares_a_tracked_spec_its_keys_seeds_rule_and_incumbent` .. `test_each_subject_declares_the_metric_keys_its_build_returns`; `_B1_HOURLY_RV_BTC_GAPS` .. `test_every_ruled_subjects_kill_bar_deflates_at_its_declared_count`; `_declared_series` .. `test_a_plain_python_exception_in_a_build_escapes_as_itself` | `tests/test_research_subjects_contract.py` |
| `test_attempts_init_writes_one_genesis_line_and_prints_its_allowlist_row` .. the file's end | `tests/test_research_command_attempts.py` |
| `test_the_b2_subject_is_registered_over_the_ten_assets_4h_series` .. `_B2_METRIC_KEYS`; `_B2_ADOPTING` .. `test_the_b2_subject_refuses_a_funding_file_it_may_not_open_naming_it`; `test_the_b2_subject_refuses_a_window_it_cannot_evaluate_naming_it` .. `test_the_b2_subject_refuses_a_window_its_benchmark_never_trades_naming_it` | `tests/test_research_b2.py` |
| `_B2_FULL_SPEC` .. `test_the_b2_full_subject_refuses_a_funding_file_it_cannot_read_naming_it` | `tests/test_research_b2_full.py` |
| `_B2_OVERLAY_SPEC` .. `test_each_b2_overlay_reads_its_signal_off_its_own_columns`; `_ruled_signal` .. `test_the_engagement_threshold_is_the_nearer_of_2_0_and_2_5_to_trial_2s_share` | `tests/test_research_b2_overlays.py` |
| `_B2_REENTRY_SPEC` .. `test_each_b2_reentry_reads_its_signal_off_its_own_columns` | `tests/test_research_b2_reentries.py` |
| `_B2_READING_SPEC` .. `test_the_signal_reading_refuses_a_file_of_a_signals_set_it_cannot_read_naming_it` | `tests/test_research_b2_signal_reading.py` |
| `_B2_READING_2_SPEC` .. `test_the_second_signal_reading_refuses_a_file_of_a_signals_set_it_cannot_read_naming_it` | `tests/test_research_b2_second_signal_reading.py` |
| `_B2_RERISK_SIGNAL_KEYS` .. `test_the_rerisk_reading_refuses_a_file_of_a_signals_set_it_cannot_read_naming_it` | `tests/test_research_b2_rerisk_reading.py` |
| `_B2_LIQ_Z3_SPEC` .. `test_the_b2_liq_z3_trial_refuses_a_plain_eval_and_another_count_before_any_read` | `tests/test_research_b2_liq_derisk_threshold.py` |
| `_B2_TAPE_SPEC_KEYS` .. `test_the_tape_reading_refuses_744_hourly_bars_and_reads_745_with_no_event` | `tests/test_research_b2_liq_tape_reading.py` |
| `_B4_SPEC` .. `test_a_b4_subject_refuses_a_ratio_legs_file_it_cannot_read_naming_it` | `tests/test_research_b4_ratio_legs.py` |
| `_B4_LEG_SPEC` .. `test_the_b4_leg_reading_refuses_as_of_before_any_read` | `tests/test_research_b4_leg_reading.py` |
| `_B4_SOL_SPEC` .. `test_a_b4_sol_subject_refuses_a_sol_btc_day_it_cannot_read_on_the_rolling_set_naming_the_pair_and_the_day` | `tests/test_research_b4_sol_noborrow_rolling.py` |
| `_B3_SPEC` .. `test_the_b3_trial_refuses_a_plain_eval_and_another_count_before_any_read` | `tests/test_research_b3_rank_tilt.py` |
| `_B3_SLOW_SPEC` .. `test_the_b3_slow_trial_refuses_a_plain_eval_and_another_count_before_any_read` | `tests/test_research_b3_tilt_slow.py` |
| `_B3_OVERLAY_SPEC` .. `test_the_b3_overlay_trial_refuses_a_plain_eval_and_another_count_before_any_read` | `tests/test_research_b3_btc_overlay.py` |
| `_B1_REGISTERED_KEYS` .. `test_a_b1_history_the_bar_cannot_read_is_refused_before_the_arms` | `tests/test_research_b1_conditioning.py` |
| `_B1_HOURLY_RV_SPEC` .. `test_a_b1_hourly_rv_history_the_bar_cannot_read_is_refused_before_the_arms_and_the_hourly_reads` | `tests/test_research_b1_hourly_rv.py` |
| `_B1_VOLUME_SPEC` .. `test_b1_volume_reads_its_volumes_under_the_unions_window` | `tests/test_research_b1_volume.py` |
| `_B1_EXIT_SPEC` .. `test_a_b1_hourly_exit_window_off_the_4h_grid_is_refused_naming_an_hourly_bar_its_240_read_lacks` | `tests/test_research_b1_hourly_exit.py` |

What two files read goes to a fixtures module by where it stood (spec D14): from a B2 span to `tests/research_b2_fixtures.py`, from a later family's span to `tests/research_family_fixtures.py`, else to `tests/research_fixtures.py`, a statement moving on to a later module of the three when it reads one there, and each importer's names going there too. Every file, the three fixtures modules among them, imports a fixtures module as `tests.<stem>`, the importers' spelling, so each module is one object (spec D5). The measured move put in `tests/research_fixtures.py` `runner`, `_DAY`, `_EPOCH_2020`, `_REPO`, `_CLEAN_HEAD`, `_rows`, `_write_series`, `_stub_dataset`, `_daily_dataset`, `_STUB_SPEC`, `_STUB_DECLARED`, `_stub_subject`, `_stub_eval`, `_anchor`, the three `_unstubbed_*`, `_register_args`, `_as_trial`, `_kept`, `_log_lines`, `_GIT_IDENTITY`, `_git_repo`, `_raising_stub`, `_block_and_metrics`, `_COMBINED_METRIC_KEYS`, `_CROSSFREQ_METRIC_KEYS`, `_EUR_PAIRS` and `_rolling_set`; in `tests/research_b2_fixtures.py` B2's instrument and datasets, `_B1_START`, `_B1_BARS`, `_b1_dataset`, `_recording`, `_fingerprint`, `_fake_kill_bar`, `_fake_benchmark`, `_fake_head_to_head` and `_not_parquet`, 55 statements; in `tests/research_family_fixtures.py` B4's, B3's and B1's keys, datasets and builders, `_p1_revalidation_dataset`, `_declared_series` and `_COMPUTE_ERRORS`, 54. Each family file opens, after its imports, with `pytestmark = pytest.mark.retired`. Docstrings: each family file `` `zcrypto research eval` over <the trial>, a closed trial's subjects, retired whole. ``; the contract file that every subject of `cli/research/subjects.py` keeps its contract here, with the hub tables a new subject registers in; the attempts file its subject, logged through `cli/registry/attempts.py`; the kept file its own; and every file the prover's first refusals named, by the ruling *A part's docstring*, the measured run's being: command — `cli/data/__init__.py`, `cli/derivatives/funding.py`, `cli/ohlc/dataset.py`, `cli/registry/budget.py`, `docs/specs/00086-verifiable-dataset-provenance-design.md`; attempts — `cli/data/__init__.py`, `cli/ohlc/dataset.py`, `cli/validation/__init__.py`, the same spec; and each other file as this table lists:

| file | the paths its docstring names |
|---|---|
| `tests/test_research_b1_conditioning.py` | `cli/alpha/__init__.py`, `cli/alpha/b1.py`, `cli/data/__init__.py`, `cli/ohlc/dataset.py`, `cli/portfolio/crossfreq_system.py`, `cli/registry/__init__.py`, `cli/research/command.py`, `cli/validation/__init__.py` |
| `tests/test_research_b1_hourly_exit.py` | `cli/data/__init__.py`, `cli/ohlc/dataset.py`, `cli/registry/__init__.py`, `cli/registry/record.py`, `cli/research/command.py`, `tests/rolling_fixtures.py` |
| `tests/test_research_b1_hourly_rv.py` | `cli/data/__init__.py`, `cli/ohlc/dataset.py`, `cli/registry/__init__.py`, `cli/registry/record.py`, `cli/research/command.py`, `cli/validation/dsr.py`, `tests/rolling_fixtures.py` |
| `tests/test_research_b1_volume.py` | `cli/data/__init__.py`, `cli/ohlc/dataset.py`, `cli/registry/__init__.py`, `cli/registry/record.py`, `cli/research/command.py`, `cli/validation/dsr.py`, `tests/rolling_fixtures.py` |
| `tests/test_research_b2.py` | `cli/alpha/__init__.py`, `cli/data/__init__.py`, `cli/features/__init__.py`, `cli/ohlc/dataset.py`, `cli/registry/__init__.py`, `cli/research/command.py`, `cli/validation/dsr.py` |
| `tests/test_research_b2_full.py` | `cli/alpha/__init__.py`, `cli/data/__init__.py`, `cli/derivatives/funding.py`, `cli/features/__init__.py`, `cli/ohlc/dataset.py`, `cli/registry/__init__.py`, `cli/research/command.py`, `cli/validation/dsr.py`, `tests/rolling_fixtures.py` |
| `tests/test_research_b2_liq_derisk_threshold.py` | `cli/alpha/__init__.py`, `cli/data/__init__.py`, `cli/derivatives/funding.py`, `cli/ohlc/dataset.py`, `cli/portfolio/builder.py`, `cli/portfolio/crossfreq_system.py`, `cli/portfolio/record44_legs.py`, `cli/registry/__init__.py`, `cli/research/command.py`, `cli/validation/__init__.py`, `cli/validation/dsr.py`, `tests/rolling_fixtures.py` |
| `tests/test_research_b2_liq_tape_reading.py` | `cli/alpha/__init__.py`, `cli/data/__init__.py`, `cli/features/__init__.py`, `cli/portfolio/crossfreq_system.py`, `cli/registry/__init__.py`, `cli/research/command.py`, `docs/specs/00138-b2-three-overlays-design.md` |
| `tests/test_research_b2_overlays.py` | `cli/alpha/__init__.py`, `cli/data/__init__.py`, `cli/features/__init__.py`, `cli/ohlc/dataset.py`, `cli/portfolio/builder.py`, `cli/registry/__init__.py`, `cli/research/command.py`, `cli/validation/dsr.py`, `docs/specs/00138-b2-three-overlays-design.md`, `tests/rolling_fixtures.py` |
| `tests/test_research_b2_reentries.py` | `cli/data/__init__.py`, `cli/features/__init__.py`, `cli/ohlc/dataset.py`, `cli/portfolio/builder.py`, `cli/registry/__init__.py`, `cli/research/command.py`, `cli/validation/dsr.py`, `tests/rolling_fixtures.py` |
| `tests/test_research_b2_rerisk_reading.py` | `cli/data/__init__.py`, `cli/derivatives/funding.py`, `cli/ohlc/dataset.py`, `cli/registry/__init__.py`, `cli/research/command.py`, `tests/rolling_fixtures.py` |
| `tests/test_research_b2_second_signal_reading.py` | `cli/alpha/__init__.py`, `cli/data/__init__.py`, `cli/features/__init__.py`, `cli/features/derivatives.py`, `cli/ohlc/dataset.py`, `cli/portfolio/crossfreq_system.py`, `cli/registry/__init__.py`, `cli/research/command.py`, `tests/rolling_fixtures.py` |
| `tests/test_research_b2_signal_reading.py` | `cli/data/__init__.py`, `cli/derivatives/funding.py`, `cli/ohlc/dataset.py`, `cli/portfolio/crossfreq_system.py`, `cli/registry/__init__.py`, `cli/research/command.py`, `tests/rolling_fixtures.py` |
| `tests/test_research_b3_btc_overlay.py` | `cli/data/__init__.py`, `cli/ohlc/dataset.py`, `cli/registry/__init__.py`, `cli/research/command.py`, `cli/validation/dsr.py` |
| `tests/test_research_b3_rank_tilt.py` | `cli/alpha/__init__.py`, `cli/alpha/a1.py`, `cli/alpha/b3.py`, `cli/data/__init__.py`, `cli/derivatives/funding.py`, `cli/ohlc/dataset.py`, `cli/portfolio/crossfreq_system.py`, `cli/registry/__init__.py`, `cli/research/command.py`, `cli/validation/dsr.py`, `tests/rolling_fixtures.py` |
| `tests/test_research_b3_tilt_slow.py` | `cli/alpha/__init__.py`, `cli/alpha/a1.py`, `cli/alpha/b3.py`, `cli/alpha/b4.py`, `cli/data/__init__.py`, `cli/ohlc/dataset.py`, `cli/portfolio/crossfreq_system.py`, `cli/registry/__init__.py`, `cli/research/command.py`, `cli/validation/__init__.py`, `cli/validation/dsr.py` |
| `tests/test_research_b4_leg_reading.py` | `cli/alpha/__init__.py`, `cli/alpha/a1.py`, `cli/data/__init__.py`, `cli/ohlc/dataset.py`, `cli/portfolio/crossfreq_system.py`, `cli/portfolio/record44_legs.py`, `cli/registry/__init__.py`, `cli/research/command.py`, `tests/rolling_fixtures.py` |
| `tests/test_research_b4_ratio_legs.py` | `cli/alpha/__init__.py`, `cli/alpha/a1.py`, `cli/data/__init__.py`, `cli/ohlc/dataset.py`, `cli/portfolio/crossfreq_system.py`, `cli/registry/__init__.py`, `cli/research/command.py`, `cli/validation/dsr.py`, `tests/rolling_fixtures.py` |
| `tests/test_research_b4_sol_noborrow_rolling.py` | `cli/alpha/__init__.py`, `cli/alpha/a1.py`, `cli/data/__init__.py`, `cli/ohlc/dataset.py`, `cli/portfolio/crossfreq_system.py`, `cli/registry/__init__.py`, `cli/research/command.py`, `cli/validation/dsr.py` |
| `tests/test_research_command.py` | `cli/data/__init__.py`, `cli/derivatives/funding.py`, `cli/ohlc/dataset.py`, `cli/registry/budget.py`, `docs/specs/00086-verifiable-dataset-provenance-design.md` |
| `tests/test_research_command_attempts.py` | `cli/data/__init__.py`, `cli/ohlc/dataset.py`, `cli/validation/__init__.py`, `docs/specs/00086-verifiable-dataset-provenance-design.md` |
| `tests/test_research_subjects_contract.py` | `cli/alpha/__init__.py`, `cli/alpha/b1.py`, `cli/alpha/b1_exit.py`, `cli/alpha/b1_volume.py`, `cli/alpha/b2.py`, `cli/alpha/b3.py`, `cli/alpha/b4.py`, `cli/alpha/errors.py`, `cli/backtest/errors.py`, `cli/benchmark/errors.py`, `cli/data/__init__.py`, `cli/derivatives/funding.py`, `cli/features/__init__.py`, `cli/features/errors.py`, `cli/ohlc/dataset.py`, `cli/portfolio/errors.py`, `cli/registry/attempts.py`, `cli/research/command.py`, `cli/risk/errors.py`, `cli/validation/dsr.py`, `tests/rolling_fixtures.py` |
- [ ] **Step 8: The guards that read the old path**, changed in this commit:
  - `tests/slow-cases.txt`: each of the 130 `tests/test_research_command.py::<case>` ids names the file its case moved to, the list's order kept.
  - `tests/retired_subjects.py`: `SUBJECT_TESTS = "test_research_command.py"` reads `SUBJECT_TESTS = "test_research_subjects_contract.py"`; `tests/test_retired_subjects.py`: `SUBJECT_TESTS = "tests/test_research_command.py"` reads `SUBJECT_TESTS = "tests/test_research_subjects_contract.py"`.
  - `_raising_subject`'s `return f"tests/test_research_command.py:{build.__code__.co_firstlineno + 1}"` reads `return f"tests/test_research_subjects_contract.py:{build.__code__.co_firstlineno + 1}"`.
  - The importers: `tests/test_registry_replay.py` takes its nine names from `tests.research_fixtures`; `tests/test_research_c3_asopr_reentry.py` takes `_fake_head_to_head`, `_fake_kill_bar` and `_recording` from `tests.research_b2_fixtures` and `_COMPUTE_ERRORS` from `tests.research_family_fixtures`; `tests/test_research_p1_reprice.py` takes `_declared_series` and `_p1_revalidation_dataset`, and `tests/test_research_p1_revalidation.py` `_p1_revalidation_dataset`, from `tests.research_family_fixtures`.
  - `tests/conftest.py`: `RESEARCH_TESTS` gains the 21 new test files after its `test_research_command.py` row, and `LIQUIDATIONS_TESTS` is the 22 files of the split, the kept file among them, one per line in sorted order. `tests/test_conftest_nets.py`: the `test_research_command.py` row of `COVERED` is replaced by one `{"research", "liquidations"}` row for each of those 22 files, sorted, and `_RESEARCH = _importing("test_research_command", "research_fixtures")` reads `_RESEARCH = _importing("test_research_command", "research_fixtures", "research_b2_fixtures", "research_family_fixtures")`.
  - Left as written: `docs/open-topics/archive/T0231-the-ci-full-suite-stall-near-its-end.md`, a record; the specs and plans that cite the file, one of them hash-pinned. `cli/research/subjects.py`'s comment naming the file that holds `_COMPUTE_ERRORS` is Step 12's (*A citation the move leaves behind*).
- [ ] **Step 9: The gate**, then the run, its own call:
```bash
uv run pytest tests/test_research_*.py tests/test_registry_replay.py tests/test_retired_subjects.py tests/test_slow_cases.py tests/test_conftest_nets.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 16
```
Expected: `1100 passed, 13 skipped`.
- [ ] **Step 10: Commit** `test(research): the research command tests split by family over three fixtures modules`, by the message form above.
- [ ] **Step 11: Prove the move**, each `pytestmark` and each guard edit named: `uv run python infra/scripts/move-prover.py .tmp/implementer/before . $(for f in tests/test_research_b[1-4]*.py; do case $f in *_basis.py) ;; *) printf -- '--allow %s::pytestmark ' "$f";; esac; done) --allow tests/conftest.py::RESEARCH_TESTS --allow tests/conftest.py::LIQUIDATIONS_TESTS --allow tests/test_conftest_nets.py::COVERED --allow tests/test_conftest_nets.py::_RESEARCH --allow tests/retired_subjects.py::SUBJECT_TESTS --allow tests/test_retired_subjects.py::SUBJECT_TESTS --allow tests/test_research_command.py::_raising_subject --allow tests/test_research_subjects_contract.py::_raising_subject`. Expected:
```
move-prover: c8b63a04fafd..ae875ec2b22a, 35 changed file(s)
ids: 1187 before over 7 file(s), 1187 after over 28 file(s)
marks: retired 891 -> 891, slow 157 -> 157, data 46 -> 46
view: 1187 id(s) compared
ast: 1055 statement(s) compared; allowed tests/conftest.py::LIQUIDATIONS_TESTS; allowed tests/conftest.py::RESEARCH_TESTS; allowed tests/retired_subjects.py::SUBJECT_TESTS; allowed tests/test_conftest_nets.py::COVERED; allowed tests/test_conftest_nets.py::_RESEARCH; allowed tests/test_research_b1_conditioning.py::pytestmark; allowed tests/test_research_b1_hourly_exit.py::pytestmark; allowed tests/test_research_b1_hourly_rv.py::pytestmark; allowed tests/test_research_b1_volume.py::pytestmark; allowed tests/test_research_b2.py::pytestmark; allowed tests/test_research_b2_full.py::pytestmark; allowed tests/test_research_b2_liq_derisk_threshold.py::pytestmark; allowed tests/test_research_b2_liq_tape_reading.py::pytestmark; allowed tests/test_research_b2_overlays.py::pytestmark; allowed tests/test_research_b2_reentries.py::pytestmark; allowed tests/test_research_b2_rerisk_reading.py::pytestmark; allowed tests/test_research_b2_second_signal_reading.py::pytestmark; allowed tests/test_research_b2_signal_reading.py::pytestmark; allowed tests/test_research_b3_btc_overlay.py::pytestmark; allowed tests/test_research_b3_rank_tilt.py::pytestmark; allowed tests/test_research_b3_tilt_slow.py::pytestmark; allowed tests/test_research_b4_leg_reading.py::pytestmark; allowed tests/test_research_b4_ratio_legs.py::pytestmark; allowed tests/test_research_b4_sol_noborrow_rolling.py::pytestmark; allowed tests/test_research_command.py::_raising_subject; allowed tests/test_research_subjects_contract.py::_raising_subject; allowed tests/test_retired_subjects.py::SUBJECT_TESTS
readers: 206 path(s) named by the changed files, 8 reader(s) gained
move-prover: PROVEN
```
`tests/test_research_command.py`, 47133 bytes, is past the tests proxy; its two-fold copy's read refused at 41765 tokens, so it reads 20,883.
- [ ] **Step 12: The citation the move leaves behind.** In `cli/research/subjects.py`, the comment `` `_COMPUTE_ERRORS` in tests/test_research_command.py. `` reads `` `_COMPUTE_ERRORS` in tests/research_family_fixtures.py. ``. Then the gate, and the run of its direct readers, its own call — Step 9's files and the five readers outside them, `tests/test_trial_registry_provenance.py`, `tests/test_alpha_b1_rv.py`, `tests/test_b1_records_reproduce.py`, `tests/test_portfolio_repricing.py` and `tests/test_record47_identity.py`:
```bash
uv run pytest tests/test_research_*.py tests/test_registry_replay.py tests/test_retired_subjects.py tests/test_slow_cases.py tests/test_conftest_nets.py tests/test_trial_registry_provenance.py tests/test_alpha_b1_rv.py tests/test_b1_records_reproduce.py tests/test_portfolio_repricing.py tests/test_record47_identity.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 16
```
Expected: `1223 passed, 14 skipped` — Step 9's `1100 passed, 13 skipped`, `tests/test_trial_registry_provenance.py`'s `59 passed` and the other four's `64 passed, 1 skipped`, measured at the base, none of the five in a net's set or touched by this task. Commit `fix(research): the comment naming the file that holds _COMPUTE_ERRORS follows it to tests/research_family_fixtures.py`, by the message form above.
### Task 10: The engine executor tests — the nets, then the split (spec D5, D7, D15, D8 step 5)
**Files:**
- Modify: `tests/conftest.py`, `tests/test_conftest_nets.py`, `tests/test_engine_executor.py`, `tests/test_engine_metrics.py`, `tests/test_nautilus_interface_pin.py`, `infra/runbooks/drills-order-path.md`, `infra/runbooks/order-semantics-verification.md`, `cli/engine/executor.py`, `tests/test_cache_restart.py`
- Create: `tests/engine_executor_builders.py` and the 17 behaviour files the map names
- [ ] **Step 1: The nets.** In `tests/conftest.py`, before the `pytest_collection_modifyitems` hook, insert:
```python
# The engine executor's tests and the one file that borrows their doubles. `cli.engine.executor` is imported inside each
# net's gated branch alone, so a run that never touches the executor pays no nautilus import.
EXECUTOR_TESTS = ("test_engine_executor.py", "test_engine_metrics.py")
_VERIFIED_VERSION = "1.230.0"  # in cli/engine/order-semantics-verified.json


# The running-nautilus gate input is held VERIFIED so it contributes no reason to any verdict of `EXECUTOR_TESTS`: left
# to the real interpreter those files would assert against whatever version happens to be installed, and would flip
# wholesale on the next bump.
@pytest.fixture(autouse=True)
def _nautilus_verified(request, monkeypatch):
    if request.path.name not in EXECUTOR_TESTS:
        return
    monkeypatch.setattr("cli.engine.execgate._installed_nautilus_version", lambda: _VERIFIED_VERSION)


@pytest.fixture(autouse=True)
def _no_production_venue_read(request, monkeypatch):
    """The executor's default venue read, venue cancel and holdings read are a real client on the
    trade credentials, and a developer's shell may hold them. A test of `EXECUTOR_TESTS` that needs the venue's orders
    hands the executor its own reader, one that needs the re-cancel its own canceller, and `_executor`
    hands every case an empty holdings answer and every leg `TRADING`; reaching a default fails the
    test through every `except Exception` on the way, because `pytest.fail` raises a BaseException. The
    cancel's wrap, the two holdings reads' -- `read_venue_book`, the seam's default, and
    `read_venue_holdings`, which answers through it -- the status read's and the free-margin read's let a call with a
    `base_url` through, the loopback cases' own, since those reach the real client on purpose."""
    if request.path.name not in EXECUTOR_TESTS:
        return
    import cli.engine.executor as executor_module

    def _refuse(since, **kwargs):
        pytest.fail(f"a test reached the production venue read (since {since.isoformat()}) -- pass venue_orders")

    cancel = executor_module.cancel_venue_order

    def _refuse_cancel(venue_order_id, instrument_id, *, base_url=None):
        if base_url is None:
            pytest.fail(f"a test reached the production venue cancel ({venue_order_id}) -- pass venue_cancel")
        return cancel(venue_order_id, instrument_id, base_url=base_url)

    holdings = executor_module.read_venue_holdings

    def _refuse_holdings(*, base_url=None):
        if base_url is None:
            pytest.fail("a test reached the production venue holdings read -- pass venue_holdings")
        return holdings(base_url=base_url)

    book = executor_module.read_venue_book

    def _refuse_book(*, base_url=None):
        if base_url is None:
            pytest.fail("a test reached the production venue book read -- pass venue_holdings")
        return book(base_url=base_url)

    statuses = executor_module.read_instrument_statuses

    def _refuse_statuses(*, base_url=None):
        if base_url is None:
            pytest.fail("a test reached the production instrument status read -- pass instrument_statuses")
        return statuses(base_url=base_url)

    def _refuse_fills(since, **kwargs):
        pytest.fail(f"a test reached the production venue fills read (since {since.isoformat()}) -- pass venue_fills")

    def _refuse_positions(**kwargs):
        pytest.fail("a test reached the production venue positions read -- pass venue_positions")

    free_margin = executor_module.read_free_margin

    def _refuse_free_margin(*, base_url=None):
        if base_url is None:
            pytest.fail("a test reached the production free-margin read -- pass venue_free_margin")
        return free_margin(base_url=base_url)

    monkeypatch.setattr(executor_module, "read_venue_orders", _refuse)
    monkeypatch.setattr(executor_module, "cancel_venue_order", _refuse_cancel)
    monkeypatch.setattr(executor_module, "read_venue_holdings", _refuse_holdings)
    monkeypatch.setattr(executor_module, "read_venue_book", _refuse_book)
    monkeypatch.setattr(executor_module, "read_instrument_statuses", _refuse_statuses)
    # `raising=False`: the two reads land with their source fence, and the cases fail on their own terms before it.
    monkeypatch.setattr(executor_module, "read_venue_fills", _refuse_fills, raising=False)
    monkeypatch.setattr(executor_module, "read_venue_positions", _refuse_positions, raising=False)
    monkeypatch.setattr(executor_module, "read_free_margin", _refuse_free_margin)


@pytest.fixture(autouse=True)
def _the_tick_backstop_never_fires(request):
    """`on_timer`'s catch-all is a backstop for the unforeseen, not a mechanism any test may lean on:
    every refusal below has its own named path, so a test that goes green WHILE the backstop fires
    fails instead.

    Deliberately NOT `caplog`, blind here twice over: its handler sits on the ROOT logger and
    `cli.logging.config.configure` sets `zcrypto.propagate = False`, and `caplog.records` is
    PHASE-scoped, so a teardown-time read returns a list emptied moments earlier. An own handler on
    the executor's own logger, with the logger's level forced for the duration, dodges both."""
    if request.path.name not in EXECUTOR_TESTS:
        yield
        return
    records: list[logging.LogRecord] = []

    class _Collect(logging.Handler):
        def emit(self, record):
            records.append(record)

    log = logging.getLogger("zcrypto.engine.executor")
    handler = _Collect(level=logging.ERROR)
    previous_level = log.level
    log.setLevel(logging.DEBUG)  # a logger's own level wins over any ancestor a CLI test configured
    log.addHandler(handler)
    try:
        yield
    finally:
        log.removeHandler(handler)
        log.setLevel(previous_level)
    assert [r.getMessage() for r in records if "dropping the running plan" in r.getMessage()] == []


@pytest.fixture
def kill_trip_expected():
    """Requested by the tests that CONSTRUCT a kill trip. Requesting it is also what disarms the
    guard below, so a test that trips the switch without saying so fails."""
    return None


@pytest.fixture(autouse=True)
def _no_unannounced_kill_trip(request):
    """A trip creates a latching file no code may clear and stops this engine for good, so every
    OTHER test of `EXECUTOR_TESTS` is a healthy neighbour that must not cause one. Runs both ways: an
    announcing test that does NOT trip fails too. Watches the executor's own logger for the reasons
    `_the_tick_backstop_never_fires` gives."""
    if request.path.name not in EXECUTOR_TESTS:
        yield
        return
    records: list[logging.LogRecord] = []

    class _Collect(logging.Handler):
        def emit(self, record):
            records.append(record)

    log = logging.getLogger("zcrypto.engine.executor")
    handler = _Collect(level=logging.CRITICAL)
    previous_level = log.level
    log.setLevel(logging.DEBUG)
    log.addHandler(handler)
    try:
        yield
    finally:
        log.removeHandler(handler)
        log.setLevel(previous_level)
    tripped = [r.getMessage() for r in records if "kill switch tripped" in r.getMessage()]
    if "kill_trip_expected" in request.fixturenames:
        assert tripped, "this construction was supposed to trip the kill switch and did not"
    else:
        assert tripped == []
```
Out of `tests/test_engine_executor.py`, delete the `_VERIFIED_VERSION` line, its inline comment with it — header 0 above it stays, to sit over the statement that now follows it — and `_nautilus_verified` with the comment above it, `_no_production_venue_read`, `_reset_executor_hooks` (conftest's own covers every file), `_the_tick_backstop_never_fires`, `kill_trip_expected` and `_no_unannounced_kill_trip`. Out of `tests/test_engine_metrics.py`, delete its `_no_production_venue_read`, so the full net reaches it, and in `test_a_production_venue_read_is_refused_here_before_any_client_is_built` the book read's `match="the production venue holdings read"` reads `match="the production venue book read"`, the full net's message.
- [ ] **Step 2: The guard's rows.** In `tests/test_conftest_nets.py`, `COVERED = {` is followed by `    "test_engine_executor.py": {"executor"},` and `    "test_engine_metrics.py": {"executor"},`; after `    "research": (_RESEARCH, ()),` come
```python
    "executor": (_importing("test_engine_executor", "engine_executor_builders"), ()),
```
and after the `"liquidations": ("from cli.data import sync", ...)` line of `PROBES` come
```python
    "executor": (
        "import logging\n\nimport cli.engine.execgate as execgate\nimport cli.engine.executor as executor_module",
        (
            "execgate._installed_nautilus_version.__name__ == '<lambda>'",
            "executor_module.read_venue_orders.__name__ == '_refuse'",
            "[type(h).__name__ for h in logging.getLogger('zcrypto.engine.executor').handlers].count('_Collect') == 2",
        ),
    ),
```
- [ ] **Step 3: The gate**, then the run, its own call — the direct readers of the four changed files and `tests/test_engine_execgate.py`, whose installed-version read the first net stubs:
```bash
T="$(infra/scripts/consumers.sh --tests --direct tests/conftest.py tests/test_conftest_nets.py tests/test_engine_executor.py tests/test_engine_metrics.py 2>.tmp/implementer/cons.err)"
uv run pytest $T tests/test_engine_execgate.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 16
```
Expected: `1574 passed` — the measured `1076 passed` of `tests/test_conftest_nets.py`, the executor and metrics files, `tests/test_engine_execgate.py`, `tests/test_empty_k_guard.py`, `tests/test_cache_restart.py` and `tests/test_engine_stub_fidelity.py`, and the 498 of the readers it adds: the ten conftest readers' 260, `tests/test_move_prover.py`'s 18, the 99 of `tests/test_nautilus_interface_pin.py` and `tests/test_data_command.py`, `tests/test_ops_daily_soak.py`'s 37, and the 84 not-slow cases Task 9 keeps in `tests/test_research_command.py`, whose comment Task 9 Step 1 makes name `tests/conftest.py`.
- [ ] **Step 4: Commit** `test(engine): the executor tests' nets move to tests/conftest.py keyed on their file set, tests/test_engine_metrics.py among it`, by the message form above.
- [ ] **Step 5: Probe** each arm on the committed tree, its count first. E1 narrows the set, E2 widens it onto `tests/test_engine_flatten.py`, a file of the tree outside every set, E3 drops a borrower's row, E4 lifts the book read's refusal off `tests/test_engine_metrics.py`'s own refusal case, which Step 1 changed; that case clears the trade credentials first, so the read it reaches refuses before any client is built.

| Arm | Count, its own call | Case |
|---|---|---|
| E1 | `grep -c -x -F -- 'EXECUTOR_TESTS = ("test_engine_executor.py", "test_engine_metrics.py")' tests/conftest.py` | `each_net_reaches` |
| E2 | `grep -c -x -F -- 'EXECUTOR_TESTS = ("test_engine_executor.py", "test_engine_metrics.py")' tests/conftest.py` | `each_net_reaches` |
| E3 | `grep -c -x -F -- '    "test_engine_metrics.py": {"executor"},' tests/test_conftest_nets.py` | `imports_a_nets_subject` |
| E4 | `grep -c -x -F -- '    monkeypatch.setattr(executor_module, "read_venue_book", _refuse_book)' tests/conftest.py` | `production_venue_read_is_refused_here` |
```bash
infra/scripts/mutate-probe.sh --file tests/conftest.py --control '1,$d' --mutation 's/^EXECUTOR_TESTS = ("test_engine_executor.py", "test_engine_metrics.py")$/EXECUTOR_TESTS = ("test_engine_executor.py",)/' -- uv run pytest tests/test_conftest_nets.py -k each_net_reaches -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file tests/conftest.py --control '1,$d' --mutation 's/^EXECUTOR_TESTS = (/EXECUTOR_TESTS = ("test_engine_flatten.py", /' -- uv run pytest tests/test_conftest_nets.py -k each_net_reaches -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file tests/test_conftest_nets.py --control 's/^    "executor": (_importing(.*), ()),$/    "executor": (re.compile(r"."), ()),/' --mutation '/^    "test_engine_metrics.py": {"executor"},$/d' -- uv run pytest tests/test_conftest_nets.py -k imports_a_nets_subject -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file tests/conftest.py --control '1,$d' --mutation '/^    monkeypatch.setattr(executor_module, "read_venue_book", _refuse_book)$/d' -- uv run pytest tests/test_engine_metrics.py -k production_venue_read_is_refused_here -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Expected: each arm's last line `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 6: Commit the verdicts** `test(engine): the executor nets' four probe arms, through infra/scripts/mutate-probe.sh`, by the Probes constraint.
- [ ] **Step 7: The map**, by the file's own 43 `# --- ` headers, counted from 0 in the file's order (`grep -n '^# --- ' tests/test_engine_executor.py`), each section with the statements below its header:

| sections | to |
|---|---|
| 3 (the stub harness), less the 16 doubles it holds and what they read, which the paragraph under the table keeps | `tests/engine_executor_builders.py` |
| 0, 1, 4, 5, 6, 7, 8, 10, 11, 14, 17, 26 | `tests/test_engine_executor_submit.py` |
| 9; in 38, `test_a_plan_the_other_checks_refused_takes_no_mixed_inventory_read` and `_MARGIN_OPEN` .. the section's end | `tests/test_engine_executor_plan_walls.py` |
| 15 | `tests/test_engine_executor_ladder.py` |
| 16 | `tests/test_engine_executor_ladder_cancels.py` |
| 12, 13, 33, and `_LIQUIDITY_CASES`, above header 0, which section 13 alone reads | `tests/test_engine_executor_events.py` |
| 19 | `tests/test_engine_executor_external.py` |
| 23, 39 | `tests/test_engine_executor_withdrawal.py` |
| 18, less its double `_FlakyOrdersCache`, kept; 22, 24, 25, 27 | `tests/test_engine_executor_restart.py` |
| 37; in 38, `test_a_restored_copy_whose_row_is_closed_is_cancelled_when_the_venue_cannot_be_read` .. `test_realized_pnl_takes_the_caches_realizations_at_construction_as_a_baseline` | `tests/test_engine_executor_cache_restore.py` |
| 38's head, `_ANCHOR_TXID` .. `test_every_read_of_a_rows_txid_or_its_cache_copy_goes_through_the_one_door_and_every_intent_writer_is_listed`, less the next row's seven | `tests/test_engine_executor_one_door.py` |
| in 38, `test_a_restored_row_an_earlier_process_marked_is_read_again_by_the_re_read_pass_once_this_process_answers_it` .. `test_a_restored_row_is_read_at_the_venue_when_a_read_of_its_copy_raises` | `tests/test_engine_executor_restored_intents.py` |
| 20, less its double `_UnreadableOrderCache`, kept | `tests/test_engine_executor_reread.py` |
| 21 | `tests/test_engine_executor_watchdog.py` |
| 28, 29 | `tests/test_engine_executor_venue_reads.py` |
| 30; 31, less its double `_PositionReadFails`, kept; 32, 36 | `tests/test_engine_executor_kill.py` |
| 40 | `tests/test_engine_executor_boundary.py` |
| 41, 42 | `tests/test_engine_executor_equity.py` |

Kept in `tests/test_engine_executor.py` (spec D15): sections 2, 34 and 35 — the structural pins and the checks of this file's stand-ins, the join on `TABLE[Path(__file__).name]` among them — and the 19 doubles `CountingGate`, `RecordingMetrics`, `StubCache`, `StubClient`, `StubOrderFactory`, `_Clock`, `_FlakyOrdersCache`, `_PositionReadFails`, `_UnreadableOrderCache`, `_VenueCancel`, `_VenueFills`, `_VenueFreeMargin`, `_VenueHoldings`, `_VenueOrders`, `_VenuePositions`, `_closed_order`, `_fake_instrument`, `_held` and `_open_order`, with every name they and the kept sections read. Every other name two files read goes to `tests/engine_executor_builders.py`, which imports the doubles as `from test_engine_executor import (...)`, the bare spelling pytest itself loads the file under; the measured move put 88 statements there, `_executor`, `_gate`, `_intent`, `_record`, `_TXID`, `_executor_errors`, `_kill_file`, `_cache_config`, `_boundary_executor` and the tracking and rung-2 builders among them. Each behaviour file takes the doubles as `from test_engine_executor import (...)` and the builders as `from tests.engine_executor_builders import (...)`, so each module is one object (spec D15). Docstrings: the kept file — `cli/engine/executor.py`'s `ProbeExecutor`: its test doubles, classified under this file's name, checked against the library, and the structural pins; the builders — what the tests share, over the doubles of `tests/test_engine_executor.py`; each behaviour file its sections' subject and the paths its first proof's refusals named, by the ruling *A part's docstring* as this table lists:

| file | the paths its docstring names |
|---|---|
| `tests/test_engine_executor.py` | `cli/engine/command.py`, `cli/engine/venue.py` |
| `tests/test_engine_executor_boundary.py` | `cli/config.py`, `cli/engine/probeplan.py`, `cli/engine/tracking.py`, `cli/engine/venue.py`, `tests/fixtures/rung2/venue-12.json` |
| `tests/test_engine_executor_cache_restore.py` | `cli/config.py`, `cli/engine/journal.py`, `cli/engine/tracking.py`, `cli/engine/venue.py` |
| `tests/test_engine_executor_equity.py` | `cli/engine/execledger.py`, `cli/engine/instruments.py`, `cli/engine/probeplan.py`, `cli/engine/tracking.py`, `cli/engine/venue.py`, `tests/fixtures/rung2/venue-12.json` |
| `tests/test_engine_executor_events.py` | `cli/config.py`, `cli/engine/command.py`, `cli/engine/execledger.py`, `cli/engine/journal.py`, `cli/engine/venue.py` |
| `tests/test_engine_executor_external.py` | `cli/config.py`, `cli/engine/command.py`, `cli/engine/instruments.py`, `cli/engine/journal.py`, `cli/engine/probeplan.py`, `cli/engine/tracking.py`, `cli/engine/venue.py` |
| `tests/test_engine_executor_kill.py` | `cli/config.py`, `cli/engine/instruments.py`, `cli/engine/probeplan.py`, `cli/engine/tracking.py`, `cli/engine/venue.py` |
| `tests/test_engine_executor_ladder.py` | `cli/config.py`, `cli/engine/execledger.py`, `cli/engine/instruments.py`, `cli/engine/journal.py`, `cli/engine/tracking.py`, `cli/engine/venue.py` |
| `tests/test_engine_executor_ladder_cancels.py` | `cli/config.py`, `cli/engine/accumledger.py`, `cli/engine/instruments.py`, `cli/engine/journal.py`, `cli/engine/probeplan.py`, `cli/engine/tracking.py`, `cli/engine/venue.py`, `tests/fixtures/rung2/cycle-12.json`, `tests/fixtures/rung2/venue-12.json` |
| `tests/test_engine_executor_one_door.py` | `cli/config.py`, `cli/engine/journal.py`, `cli/engine/node.py`, `cli/engine/venue.py` |
| `tests/test_engine_executor_plan_walls.py` | `cli/config.py`, `cli/engine/instruments.py`, `cli/engine/journal.py`, `cli/engine/venue.py` |
| `tests/test_engine_executor_reread.py` | `cli/config.py`, `cli/engine/command.py`, `cli/engine/execledger.py`, `cli/engine/instruments.py`, `cli/engine/journal.py`, `cli/engine/probeplan.py`, `cli/engine/tracking.py`, `cli/engine/venue.py` |
| `tests/test_engine_executor_restart.py` | `cli/config.py`, `cli/engine/instruments.py`, `cli/engine/journal.py`, `cli/engine/probeplan.py`, `cli/engine/tracking.py`, `cli/engine/venue.py` |
| `tests/test_engine_executor_restored_intents.py` | `cli/config.py`, `cli/engine/instruments.py`, `cli/engine/journal.py`, `cli/engine/venue.py` |
| `tests/test_engine_executor_submit.py` | `cli/config.py`, `cli/engine/journal.py`, `cli/engine/tracking.py`, `cli/engine/venue.py`, `cli/engine/venueledger.py` |
| `tests/test_engine_executor_venue_reads.py` | `cli/config.py`, `cli/engine/execledger.py`, `cli/engine/flatten.py`, `cli/engine/journal.py`, `cli/engine/tracking.py`, `cli/engine/venue.py` |
| `tests/test_engine_executor_watchdog.py` | `cli/config.py`, `cli/engine/execledger.py`, `cli/engine/instruments.py`, `cli/engine/journal.py`, `cli/engine/probeplan.py`, `cli/engine/tracking.py`, `cli/engine/venue.py` |
| `tests/test_engine_executor_withdrawal.py` | `cli/config.py`, `cli/engine/journal.py`, `cli/engine/node.py`, `cli/engine/tracking.py`, `cli/engine/venue.py` |

- [ ] **Step 8: The guards that read the old path**, changed in this commit:
  - `tests/conftest.py`: `EXECUTOR_TESTS` is the kept file, the 17 behaviour files and `test_engine_metrics.py`, one per line, sorted; `tests/test_conftest_nets.py`'s `COVERED` gains a `{"executor"}` row for each behaviour file after the kept file's.
  - `tests/test_engine_metrics.py`: in `test_the_reconciliation_count_is_absent_until_the_first_read_and_the_read_moves_the_real_gauge`, `    from test_engine_executor import StubCache, StubClient, _cache_config, _executor, _executor_errors` reads `    from test_engine_executor import StubCache, StubClient`, a blank line, and `    from tests.engine_executor_builders import _cache_config, _executor, _executor_errors`; its other in-function import takes doubles alone and stays.
  - `tests/test_nautilus_interface_pin.py`'s comment `` `LiquiditySide.variants()` by tests/test_engine_executor.py `` reads `` by tests/test_engine_executor_events.py ``.
  - `infra/runbooks/drills-order-path.md`: `` the kill-switch tests in `tests/test_engine_execgate.py` and `tests/test_engine_executor.py` hold it `` reads `` the kill-switch tests in `tests/test_engine_execgate.py` and the `tests/test_engine_executor*.py` files hold it ``. `infra/runbooks/order-semantics-verification.md`: `` `tests/test_engine_executor.py::test_an_external_event_the_ledger_does_not_vouch_for_reaches_no_trip_row_or_cancel` `` names `tests/test_engine_executor_external.py`, and `` `tests/test_engine_executor.py::test_an_unmatched_external_fill_arms_nothing_while_the_engine_is_disarmed` `` names `tests/test_engine_executor_venue_reads.py`.
  - Unchanged and still true: `tests/test_engine_stub_fidelity.py` (its table keys the kept file, which holds every double), `cli/engine/flatten.py`'s citation of the structural pin, `tests/slow-cases.txt`'s selector id for the kept file, `tests/test_engine_journal_readers.py`'s keys on `cli/engine/executor.py`. `docs/reference/adapter-verification/2.0.0rc6.dev20260921.md` is a record. `cli/engine/executor.py`'s three citations of the real-engine measurements, and `tests/test_cache_restart.py`'s citation of the withdrawal cover in `test_an_empty_cache_beside_open_ledger_rows_is_a_cold_start_the_pass_reconciles_as_today`, are Step 12's.
- [ ] **Step 9: The gate**, then the run, its own call:
```bash
uv run pytest tests/test_engine_executor.py tests/test_engine_executor_boundary.py tests/test_engine_executor_cache_restore.py tests/test_engine_executor_equity.py tests/test_engine_executor_events.py tests/test_engine_executor_external.py tests/test_engine_executor_kill.py tests/test_engine_executor_ladder.py tests/test_engine_executor_ladder_cancels.py tests/test_engine_executor_one_door.py tests/test_engine_executor_plan_walls.py tests/test_engine_executor_reread.py tests/test_engine_executor_restart.py tests/test_engine_executor_restored_intents.py tests/test_engine_executor_submit.py tests/test_engine_executor_venue_reads.py tests/test_engine_executor_watchdog.py tests/test_engine_executor_withdrawal.py tests/test_engine_metrics.py tests/test_engine_stub_fidelity.py tests/test_conftest_nets.py tests/test_nautilus_interface_pin.py tests/test_config_selectors_are_parsed.py tests/test_cache_restart.py tests/test_prove_inert.py tests/test_engine_journal_readers.py tests/test_live_venue_opt_in.py tests/test_guidance_refs_resolve.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 16
```
Expected: `1710 passed`.
- [ ] **Step 10: Commit** `test(engine): the executor tests split into seventeen behaviour files over tests/engine_executor_builders.py`, by the message form above.
- [ ] **Step 11: Prove the move**: `uv run python infra/scripts/move-prover.py .tmp/implementer/before . --allow tests/conftest.py::EXECUTOR_TESTS --allow tests/test_conftest_nets.py::COVERED --allow tests/test_engine_metrics.py::test_the_reconciliation_count_is_absent_until_the_first_read_and_the_read_moves_the_real_gauge`. Expected:
```
move-prover: 6a47f9d7bc5c..7196d56d7d55, 25 changed file(s)
ids: 1030 before over 4 file(s), 1030 after over 21 file(s)
marks: retired 0 -> 0, slow 0 -> 0, data 0 -> 0
view: 1030 id(s) compared
ast: 951 statement(s) compared; allowed tests/conftest.py::EXECUTOR_TESTS; allowed tests/test_conftest_nets.py::COVERED; allowed tests/test_engine_metrics.py::test_the_reconciliation_count_is_absent_until_the_first_read_and_the_read_moves_the_real_gauge
readers: 190 path(s) named by the changed files, 1 reader(s) gained
move-prover: PROVEN
```
Past the tests proxy, each read off its two-fold copy: the kept file, 47239 bytes, 17,884 tokens (35767/2); `tests/test_engine_executor_cache_restore.py`, 48122 bytes, 21,632 (43263/2); `tests/test_engine_executor_reread.py`, 52246 bytes, 22,456 (44911/2). `tests/test_engine_executor_one_door.py`, 44245 bytes, is within 10 % under the proxy, so its two-fold copy is read too (*A move task's report*).
- [ ] **Step 12: The citations the move leaves behind.** In `cli/engine/executor.py`, `(tests/test_engine_executor.py measures both against a real engine)`, `        tests/test_engine_executor.py drives a real order through a real engine` and `order and to the Cache before it is dispatched, which tests/test_engine_executor.py measures` each name `tests/test_engine_executor_events.py` in place of `tests/test_engine_executor.py`; in `tests/test_cache_restart.py`'s `test_an_empty_cache_beside_open_ledger_rows_is_a_cold_start_the_pass_reconciles_as_today`, `` `tests/test_engine_executor.py`'s `` reads `` `tests/test_engine_executor_withdrawal.py`'s ``, the file section 39 moved to. Then `uv run python infra/scripts/prove-inert.py HEAD cli/engine/executor.py`, its own call, prints `cli/engine/executor.py: REFUSED -- \`replay_fingerprint\` digests this file, so any byte of it rebuilds the gate cache` and `exit 4` (spec D17); write `.local/large-files/inert_arms.py`, its own call, which Task 13 runs again and which `.local/`, kept, holds until then:
```python
"""prove-inert.py's own arms over one file at a revision and in the tree, past its replay-closure refusal."""

import pathlib, runpy, subprocess, sys

mod = runpy.run_path("infra/scripts/prove-inert.py", run_name="arms")
rev, path = sys.argv[1], sys.argv[2]
before = subprocess.run(["git", "show", f"{rev}:{path}"], capture_output=True, text=True, check=True).stdout
after = pathlib.Path(path).read_text()
names, _ = mod["output_names_in"](pathlib.Path.cwd())
r = mod["compare"](before, after, output_names=names)
print(f"{path}: ast_inert={r.ast_inert} comments_same={r.comments_same} output_docstring_changed={r.output_docstring_changed}")
```
and run `uv run python .local/large-files/inert_arms.py HEAD cli/engine/executor.py`, its own call. Expected: `cli/engine/executor.py: ast_inert=True comments_same=False output_docstring_changed=False`, a comment and two docstrings. Then the gate, and the run of both files' direct readers, its own call:
```bash
T="$(infra/scripts/consumers.sh --tests --direct cli/engine/executor.py tests/test_cache_restart.py 2>.tmp/implementer/cons.err)"
uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 16
```
Expected: `1757 passed, 5 skipped` — the measured `1728 passed, 5 skipped` of `cli/engine/executor.py`'s readers, and the 29 cases of the three readers `tests/test_cache_restart.py` adds, `tests/test_cache_prefix_clear.py`, `tests/test_ci_suite_scope.py` and `tests/test_nautilus_adapter.py`, which pass at the base. Commit `fix(engine): the citations the executor move leaves behind name the parts that hold the cases`, by the message form above, its body the arms' line.
### Task 11: The freeze of `cli/research/subjects.py` (spec D9)
**Files:**
- Create: `tests/test_research_subjects_frozen.py`
- [ ] **Step 1: The guard.** Create `tests/test_research_subjects_frozen.py`:
```python
"""`cli/research/subjects.py` is frozen: a new family's subjects live in `cli/research/subjects_<family>.py`, which never
imports it, and the frozen file registers no new subject and binds no new top-level name. A helper a new family needs
moves out to `cli/research/subject_core.py`, which lowers the ceiling below in the same commit."""

from __future__ import annotations

import ast
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FROZEN = "cli/research/subjects.py"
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
        "c3-onchain-reading",
        "c3-asopr-reentry",
        "c3-asopr-reentry-preflight",
    }
)
# Its top-level statements, imports and the module docstring out, at the freeze: a move out lowers it, nothing raises it.
CEILING = 351


def _tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(), filename=str(path))


def _statements(tree: ast.Module) -> list[ast.stmt]:
    body = tree.body[1:] if ast.get_docstring(tree) is not None else tree.body
    return [node for node in body if not isinstance(node, (ast.Import, ast.ImportFrom))]


def _registered(tree: ast.Module) -> set[str]:
    """The string keys of the dict literal the module binds to `SUBJECTS`, a merged sibling's `**` entry out."""
    for node in tree.body:
        target = node.targets[0] if isinstance(node, ast.Assign) else getattr(node, "target", None)
        if isinstance(target, ast.Name) and target.id == "SUBJECTS" and isinstance(node.value, ast.Dict):
            return {key.value for key in node.value.keys if isinstance(key, ast.Constant)}
    raise AssertionError(f"{FROZEN} binds no dict literal to SUBJECTS")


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
```
- [ ] **Step 2: The gate**, then the run, its own call:
```bash
uv run pytest tests/test_research_subjects_frozen.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Expected: `4 passed`.
- [ ] **Step 3: Commit** `test(research): cli/research/subjects.py is frozen -- no sibling imports it, and it neither registers nor binds anything new`, by the message form above.
- [ ] **Step 4: Probe** each arm on the committed tree, its count first. F1 grows the frozen module by a statement, F2 its registry by a subject; F3 to F5 each blind the scan to a spelling, the control making the scan see nothing.

| Arm | Count, its own call | Case |
|---|---|---|
| F1 | `grep -c -x -F -- 'SUBJECTS: dict[str, Subject] = {' cli/research/subjects.py` | `binds_no_new` |
| F2 | `grep -c -x -F -- 'SUBJECTS: dict[str, Subject] = {' cli/research/subjects.py` | `registers_no_new` |
| F3 | `grep -c -F -- 'if module in ("cli.research.subjects", ".subjects"):' tests/test_research_subjects_frozen.py` | `each_spelling` |
| F4 | `grep -c -F -- 'if module in ("cli.research", ".") and' tests/test_research_subjects_frozen.py` | `each_spelling` |
| F5 | `grep -c -F -- 'any(alias.name == "cli.research.subjects" for alias in node.names)' tests/test_research_subjects_frozen.py` | `each_spelling` |
```bash
infra/scripts/mutate-probe.sh --file cli/research/subjects.py --control '1,$p' --mutation '$a def _grown_past_the_freeze(): pass' -- uv run pytest tests/test_research_subjects_frozen.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k binds_no_new
infra/scripts/mutate-probe.sh --file cli/research/subjects.py --control '1,$p' --mutation 's/^SUBJECTS: dict\[str, Subject\] = {$/SUBJECTS: dict[str, Subject] = {"grown-past-the-freeze": None,/' -- uv run pytest tests/test_research_subjects_frozen.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k registers_no_new
infra/scripts/mutate-probe.sh --file tests/test_research_subjects_frozen.py --control 's/^def siblings_importing_it(root: Path) -> list\[str\]:$/&\n    return []/' --mutation 's/if module in ("cli.research.subjects", ".subjects"):/if False:/' -- uv run pytest tests/test_research_subjects_frozen.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k each_spelling
infra/scripts/mutate-probe.sh --file tests/test_research_subjects_frozen.py --control 's/^def siblings_importing_it(root: Path) -> list\[str\]:$/&\n    return []/' --mutation 's/if module in ("cli.research", ".") and/if False and/' -- uv run pytest tests/test_research_subjects_frozen.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k each_spelling
infra/scripts/mutate-probe.sh --file tests/test_research_subjects_frozen.py --control 's/^def siblings_importing_it(root: Path) -> list\[str\]:$/&\n    return []/' --mutation 's/any(alias.name == "cli.research.subjects" for alias in node.names)/False/' -- uv run pytest tests/test_research_subjects_frozen.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k each_spelling
```
Expected: each arm's last line `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 5: Commit the verdicts** `test(research): the freeze guard's five probe arms, through infra/scripts/mutate-probe.sh`, by the Probes constraint.
### Task 12: C3 moves to `cli/research/subjects_c3.py` (spec D16)
**Files:**
- Create: `cli/research/subject_core.py`, `cli/research/subjects_c3.py`
- Modify: `cli/research/subjects.py`, `tests/research_b2_fixtures.py`, `tests/test_research_subjects_contract.py`, `tests/test_research_subjects_frozen.py`, `tests/test_research_c3_asopr_reentry.py`, `tests/test_research_c3_onchain_reading.py`, `tests/test_research_c3_asopr_reentry_basis.py`, `tests/test_research_c3_onchain_reading_basis.py`
- [ ] **Step 1: The map.** Out of `cli/research/subjects.py`, verbatim with the comment lines above each:
  - To `cli/research/subject_core.py`, in the source's order, the eleven names C3 reads from the frozen module: `Subject`, `SubjectError`, `EVALUATION_ERRORS`, `PPY_DAILY`, `_B2_ARM_A_BAR_FLAGS`, `_B2_ARM_A_BAR_KEYS`, `_B2_COST_PER_SIDE`, `_N_RESAMPLES`, `_RECORD33_CONFIG`, `_b2_over` and `_capturing_union`, with the imports they use; its docstring: `What every subject module shares: the subject's declaration, its refusal, the errors an evaluation ends in, and the` / `` frozen helpers a family beside `cli/research/subjects.py` reads, moved here so no sibling imports the frozen module. ``
  - To `cli/research/subjects_c3.py`, in the source's order, C3's two sections, `_C3ReadingInputs` .. `_C3_REENTRY_PREFLIGHT_KEYS`, the 29 statements under `# docs/specs/00164-...` and `# docs/specs/00165-...`; then `C3_SUBJECTS: dict[str, Subject] = {` holding the registry's three entries `"c3-onchain-reading"`, `"c3-asopr-reentry"` and `"c3-asopr-reentry-preflight"`, each with its comment line, and `}`; its imports the ones they use, the eleven names from `cli.research.subject_core`; its docstring: ``C3's subjects beside the frozen `cli/research/subjects.py`, which merges `C3_SUBJECTS` last into its registry: the`` / `on-chain reading and trial 1's long re-entry, with the code each builds through.`
  - In `cli/research/subjects.py`: the registry's three C3 entries give way to `    **C3_SUBJECTS,` as its last line; its imports keep what the frozen rest reads, then `from cli.research.subject_core import EVALUATION_ERRORS, PPY_DAILY, Subject, SubjectError, _B2_ARM_A_BAR_FLAGS, _B2_ARM_A_BAR_KEYS, _B2_COST_PER_SIDE, _N_RESAMPLES, _RECORD33_CONFIG, _b2_over, _capturing_union` and `from cli.research.subjects_c3 import C3_SUBJECTS`, which `ruff` folds.
- [ ] **Step 2: C3's tests read C3's module.** In `tests/test_research_c3_asopr_reentry.py`, `tests/test_research_c3_onchain_reading.py` and the two C3 basis files: every `subjects.<name>` but `subjects.SUBJECTS` reads `subjects_c3.<name>`; every `setattr(subjects, `, `getattr(subjects, ` and `(subjects, "` reads `subjects_c3`; each `_recording(monkeypatch, "<name>", lambda arguments, result: result)` gains `, module=subjects_c3`; the import `from cli.research import subjects` reads `from cli.research import subjects, subjects_c3` where the file still reads `subjects.SUBJECTS`, else `from cli.research import subjects_c3`. In `tests/research_b2_fixtures.py`, the lines
```python
def _recording(monkeypatch, name: str, rewrite) -> list[tuple[dict, dict]]:
    """`subjects.<name>` as a pass-through keeping each call's arguments, bound with defaults applied, and the result
    `rewrite` makes of the real one."""
    real = getattr(subjects, name)
```
read:
```python
def _recording(monkeypatch, name: str, rewrite, module=subjects) -> list[tuple[dict, dict]]:
    """`<module>.<name>` as a pass-through keeping each call's arguments, bound with defaults applied, and the result
    `rewrite` makes of the real one; the module is the one whose build reads the name, `cli.research.subjects` unless a
    family's own."""
    real = getattr(module, name)
```
and its `    monkeypatch.setattr(subjects, name, wrapper)` reads `    monkeypatch.setattr(module, name, wrapper)`.
- [ ] **Step 3: The every-subject guards follow a build to its module.** In `tests/test_research_subjects_contract.py`: `import sys` joins the imports, and `from cli.research import subjects` reads `from cli.research import subject_core, subjects, subjects_c3`; the lines
```python
def test_every_ruled_subjects_kill_bar_deflates_at_its_declared_count(tmp_path, monkeypatch, name):
    assert getattr(subjects, _DECLARED_COUNT[name]) == subjects.SUBJECTS[name].n_trials
    raised = subjects.SUBJECTS[name].n_trials + 1
    monkeypatch.setattr(subjects, _DECLARED_COUNT[name], raised)
```
read:
```python
def test_every_ruled_subjects_kill_bar_deflates_at_its_declared_count(tmp_path, monkeypatch, name):
    # The module whose globals the build reads: a patch on another module's name reaches nothing.
    module = sys.modules[subjects.SUBJECTS[name].build.__module__]
    assert getattr(module, _DECLARED_COUNT[name]) == subjects.SUBJECTS[name].n_trials
    raised = subjects.SUBJECTS[name].n_trials + 1
    monkeypatch.setattr(module, _DECLARED_COUNT[name], raised)
```
and its `    monkeypatch.setattr(subjects, "a1_kill_bar", recorder)` reads `    monkeypatch.setattr(module, "a1_kill_bar", recorder)`; before `@dataclass(frozen=True)` over `class _MovedCrossfreqDefaults` come
```python
# Every module a subject is built in, by name, so `infra/scripts/consumers.sh --direct` maps a change to any of them here.
SUBJECT_MODULES = (subject_core, subjects, subjects_c3)


def test_the_contract_names_every_subject_module():
    files = {Path(module.__file__).resolve().relative_to(_REPO).as_posix() for module in SUBJECT_MODULES}
    assert files == {path.relative_to(_REPO).as_posix() for path in (_REPO / "cli" / "research").glob("subject*.py")}


```
and `    monkeypatch.setattr(subjects, "CrossfreqSystemConfig", _MovedCrossfreqDefaults)` reads
```python
    # The class's own defaults, which every module's build reads, where a patch on one module's name reaches that module alone.
    monkeypatch.setattr(CrossfreqSystemConfig.__init__, "__defaults__", _MovedCrossfreqDefaults.__init__.__defaults__)
```
In `tests/test_research_subjects_frozen.py`, the rows `"c3-onchain-reading",`, `"c3-asopr-reentry",` and `"c3-asopr-reentry-preflight",` leave `FROZEN_SUBJECTS`, and `CEILING = 351` reads `CEILING = 311`.
- [ ] **Step 4: The identity proof**, after the gate and before the commit, against the committed parent. Write `.tmp/implementer/c3_identity.py`, its own call — a proof, never committed:
```python
"""C3's move, proven by bytecode and global-binding identity: the frozen module at <rev> and the three modules in the tree.

uv run python .tmp/implementer/c3_identity.py <rev>
"""

import ast
import dataclasses
import dis
import importlib
import pathlib
import subprocess
import sys
import types

rev = sys.argv[1]
before_src = subprocess.run(["git", "show", f"{rev}:cli/research/subjects.py"], capture_output=True, text=True, check=True).stdout
before = types.ModuleType("_subjects_before")
before.__file__ = "cli/research/subjects.py"
sys.modules["_subjects_before"] = before
exec(compile(before_src, "cli/research/subjects.py", "exec"), before.__dict__)
subjects = importlib.import_module("cli.research.subjects")
core = importlib.import_module("cli.research.subject_core")
c3 = importlib.import_module("cli.research.subjects_c3")

moved = {n for n in vars(before) if not n.startswith("__") and n != "annotations" and (n in vars(core) or n in vars(c3))}
moved = {n for n in moved if not (n in vars(subjects) and vars(subjects)[n] is vars(before)[n])}  # an import both bind
home = {n: (core if n in vars(core) else c3) for n in moved}
failures = []


def code_equal(a, b, where):
    for attr in (
        "co_code",
        "co_names",
        "co_varnames",
        "co_freevars",
        "co_cellvars",
        "co_argcount",
        "co_kwonlyargcount",
        "co_flags",
        "co_name",
    ):
        if getattr(a, attr) != getattr(b, attr):
            failures.append(f"{where}: {attr} differs")
            return
    if len(a.co_consts) != len(b.co_consts):
        failures.append(f"{where}: co_consts differ")
        return
    for x, y in zip(a.co_consts, b.co_consts):
        if isinstance(x, types.CodeType):
            code_equal(x, y, f"{where}.{x.co_name}")
        elif x != y and not (x != x and y != y):
            failures.append(f"{where}: a constant differs, {x!r} against {y!r}")


def names_read(code):
    """The global names a code object and those nested in it load, an attribute's name out."""
    out = {i.argval for i in dis.get_instructions(code) if i.opname in ("LOAD_GLOBAL", "LOAD_NAME", "STORE_GLOBAL")}
    for c in code.co_consts:
        if isinstance(c, types.CodeType):
            out |= names_read(c)
    return out


def bindings_equal(fn_before, fn_after, where):
    gb, ga = fn_before.__globals__, fn_after.__globals__
    for name in sorted(names_read(fn_before.__code__)):
        if name not in gb and name not in ga:
            continue  # a builtin or an attribute name
        if name not in ga:
            failures.append(f"{where}: reads {name}, which its new module does not bind")
            continue
        if name not in gb:
            failures.append(f"{where}: reads {name}, which the frozen module did not bind")
            continue
        if name in moved:
            if ga[name] is not vars(home[name])[name]:
                failures.append(f"{where}: {name} is not bound to its moved counterpart")
        elif ga[name] is not gb[name]:
            failures.append(f"{where}: {name} is bound to another object than the frozen module's")


functions = classes = constants = 0
for name in sorted(moved):
    b, a = vars(before)[name], vars(home[name])[name]
    if isinstance(b, types.FunctionType):
        functions += 1
        code_equal(b.__code__, a.__code__, name)
        bindings_equal(b, a, name)
        if b.__defaults__ != a.__defaults__ or b.__kwdefaults__ != a.__kwdefaults__:
            failures.append(f"{name}: its defaults differ")
    elif isinstance(b, type):
        classes += 1
        for attr, value in vars(b).items():
            other = vars(a).get(attr)
            if isinstance(value, types.FunctionType):
                code_equal(value.__code__, other.__code__, f"{name}.{attr}")
                bindings_equal(value, other, f"{name}.{attr}")
        fields = lambda c: [f.name for f in dataclasses.fields(c)] if dataclasses.is_dataclass(c) else getattr(c, "_fields", None)
        if fields(b) != fields(a):
            failures.append(f"{name}: its fields differ")
    else:
        constants += 1
        if not (b == a or repr(b) == repr(a)):
            failures.append(f"{name}: its value differs")
core_defined = set()
for node in ast.parse(pathlib.Path(core.__file__).read_text()).body:
    if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
        core_defined.add(node.name)
    elif isinstance(node, (ast.Assign, ast.AnnAssign)):
        for t in node.targets if isinstance(node, ast.Assign) else [node.target]:
            core_defined |= {x.id for x in ast.walk(t) if isinstance(x, ast.Name)}
reexported = sorted(core_defined)
for name in reexported:
    if vars(subjects).get(name) is not vars(core)[name]:
        failures.append(f"cli.research.subjects.{name} is not cli.research.subject_core.{name}")
if list(subjects.SUBJECTS) != list(before.SUBJECTS):
    failures.append("the registry's names or their order differ")
for key, entry in before.SUBJECTS.items():
    after_entry = subjects.SUBJECTS[key]
    for field in dataclasses.fields(entry):
        x, y = getattr(entry, field.name), getattr(after_entry, field.name)
        if callable(x) and not isinstance(x, type):
            if x.__name__ in moved:
                if y is not vars(home[x.__name__])[x.__name__]:
                    failures.append(f"SUBJECTS[{key!r}].{field.name} is not the moved {x.__name__}")
            elif y is not x and not (hasattr(x, "__code__") and getattr(subjects, x.__name__, None) is y):
                failures.append(f"SUBJECTS[{key!r}].{field.name} differs")
        elif x != y:
            failures.append(f"SUBJECTS[{key!r}].{field.name} differs")
print(
    f"moved: {len(moved)} name(s), {functions} function(s), {classes} class(es), {constants} other binding(s); re-exported by the frozen module: {len(reexported)}"
)
print(
    f"registry: {len(subjects.SUBJECTS)} subject(s), names and order {'equal' if list(subjects.SUBJECTS) == list(before.SUBJECTS) else 'DIFFER'}"
)
for f in failures:
    print("  - " + f)
print("c3-identity: " + ("REFUSED" if failures else "PROVEN"))
sys.exit(1 if failures else 0)
```
Run `uv run python .tmp/implementer/c3_identity.py HEAD`. Expected:
```
moved: 51 name(s), 26 function(s), 7 class(es), 18 other binding(s); re-exported by the frozen module: 11
registry: 49 subject(s), names and order equal
c3-identity: PROVEN
```
- [ ] **Step 5: The runs**, each its own call: the research files and the four other direct readers of `cli/research/subjects.py`,
```bash
uv run pytest tests/test_research_*.py tests/test_registry_replay.py tests/test_retired_subjects.py tests/test_trial_registry_provenance.py tests/test_conftest_nets.py tests/test_alpha_b1_rv.py tests/test_b1_records_reproduce.py tests/test_portfolio_repricing.py tests/test_record47_identity.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 16
```
Expected: `1226 passed, 14 skipped` — the measured `1162 passed, 13 skipped` of the research files, and the four readers' `64 passed, 1 skipped` at the base, which no task touches; then the slow every-subject rows the class-default patch reaches, `ZCRYPTO_RERUN_SLOW=1 uv run pytest tests/test_research_subjects_contract.py tests/test_research_command.py -m slow -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 16`, expected `98 passed`, near 340 s.
- [ ] **Step 6: Commit** `refactor(research): C3 moves whole to cli/research/subjects_c3.py, the frozen helpers it reads to cli/research/subject_core.py`, by the message form above, the identity proof's three lines in its body.
- [ ] **Step 7: The replay of C3's records**, by the operating model's data: `ls -A data/`, its own call, lists `.gitignore` alone; then `ln -sT /home/zhaow/Projects/zcrypto-kraken/data/ohlc-full data/ohlc-full`, its own call, and `ln -sT /home/zhaow/Projects/zcrypto-kraken/data/btc-onchain-20261124T162656Z data/btc-onchain-20261124T162656Z`, its own call — `-T`, since a plain `ln -s` over a link already there writes a new link inside the canonical directory it points at, where `-T` refuses with `File exists`; `git status --short` prints nothing; then
```bash
uv run pytest tests/test_registry_replay.py -k "trial-65 or reading-10" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Expected: `2 passed, 44 deselected`. Then the two C3 basis files, which recompute reading 10's inputs, events and engagement through the functions Step 2 repointed them to, and which skip without the data, so no earlier run executed them, their slow case among them under `ZCRYPTO_RERUN_SLOW=1`, its own call:
```bash
ZCRYPTO_RERUN_SLOW=1 uv run pytest tests/test_research_c3_asopr_reentry_basis.py tests/test_research_c3_onchain_reading_basis.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Expected: `3 passed`, none skipped. Then `rm data/ohlc-full data/btc-onchain-20261124T162656Z`, its own call, and `ls -A data/` lists `.gitignore` alone, and both directories are still listed under the main checkout's `data/`. The two result lines go to the report, for *The PR body*.
- [ ] **Step 8: Probe** each arm on the committed tree, its count first. G1 drops the C3 module from the contract's tuple; G2 patches the frozen module for every build; G3 makes a C3 build read the shared default at call time, which the class-default patch must see; F6 makes a sibling import the frozen module; F7 is F1 over the lowered ceiling and F8 F2 with a C3 name, so a ceiling left above the frozen module's count, or a C3 row left in `FROZEN_SUBJECTS`, survives.

| Arm | Count, its own call | Case |
|---|---|---|
| G1 | `grep -c -x -F -- 'SUBJECT_MODULES = (subject_core, subjects, subjects_c3)' tests/test_research_subjects_contract.py` | `names_every_subject_module` |
| G2 | `grep -c -x -F -- '    module = sys.modules[subjects.SUBJECTS[name].build.__module__]' tests/test_research_subjects_contract.py` | `kill_bar_deflates and c3` |
| G3 | `grep -c -x -F -- '    return _c3_reentry_build("c3-asopr-reentry-preflight", _c3_reentry_preflight_metrics, reader, dataset, window, as_of)' cli/research/subjects_c3.py` | `shared_defaults_move and c3-asopr-reentry-preflight` |
| F6 | `grep -c -x -F -- 'C3_SUBJECTS: dict[str, Subject] = {' cli/research/subjects_c3.py`, the file the arm writes an import into | `no_sibling` |
| F7 | `grep -c -x -F -- 'SUBJECTS: dict[str, Subject] = {' cli/research/subjects.py` | `binds_no_new` |
| F8 | `grep -c -x -F -- 'SUBJECTS: dict[str, Subject] = {' cli/research/subjects.py` | `registers_no_new` |
```bash
infra/scripts/mutate-probe.sh --file tests/test_research_subjects_contract.py --control 's/^SUBJECT_MODULES = .*/SUBJECT_MODULES = ()/' --mutation 's/^SUBJECT_MODULES = (subject_core, subjects, subjects_c3)$/SUBJECT_MODULES = (subject_core, subjects)/' -- uv run pytest tests/test_research_subjects_contract.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k names_every_subject_module
infra/scripts/mutate-probe.sh --file tests/test_research_subjects_contract.py --control 's/^    assert counts and set(counts) == {raised}$/    assert False/' --mutation 's/^    module = sys.modules\[subjects.SUBJECTS\[name\].build.__module__\]$/    module = subjects/' -- uv run pytest tests/test_research_subjects_contract.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k "kill_bar_deflates and c3"
infra/scripts/mutate-probe.sh --file cli/research/subjects_c3.py --control '1,$d' --mutation 's/^    return _c3_reentry_build("c3-asopr-reentry-preflight", \(.*\))$/    return {**_c3_reentry_build("c3-asopr-reentry-preflight", \1), "fee": __import__("cli.portfolio.crossfreq_system", fromlist=["_"]).CrossfreqSystemConfig().fee_per_side}/' -- env ZCRYPTO_RERUN_SLOW=1 uv run pytest tests/test_research_subjects_contract.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k "shared_defaults_move and c3-asopr-reentry-preflight"
infra/scripts/mutate-probe.sh --file cli/research/subjects_c3.py --control '1i import cli.research.subjects' --mutation '1i from cli.research import subjects as frozen' -- uv run pytest tests/test_research_subjects_frozen.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k no_sibling
infra/scripts/mutate-probe.sh --file cli/research/subjects.py --control '1,$p' --mutation '$a def _grown_past_the_freeze(): pass' -- uv run pytest tests/test_research_subjects_frozen.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k binds_no_new
infra/scripts/mutate-probe.sh --file cli/research/subjects.py --control '1,$p' --mutation 's/^SUBJECTS: dict\[str, Subject\] = {$/SUBJECTS: dict[str, Subject] = {"c3-asopr-reentry": None,/' -- uv run pytest tests/test_research_subjects_frozen.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k registers_no_new
```
Expected: each arm's last line `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 9: Commit the verdicts** `test(research): C3's move's six probe arms, through infra/scripts/mutate-probe.sh`, by the Probes constraint.
### Task 13: The section maps (spec D9, D17)
**Files:**
- Modify: `cli/engine/executor.py`, `cli/engine/command.py`
- [ ] **Step 1: The headers.** Above each anchor's comment block and decorators, a header line and, under it, at module level two blank lines — one above an assignment anchor, `_publish_verdict` and `logger` — and in-class one, a layout the gate's `ruff format` leaves as it is; a module header is padded with `-` to 100 columns, an in-class one to 97, as the files' own are:
  - `cli/engine/executor.py`: `# --- the hooks: module-level, installed by command.run() ` above `_publish_verdict`'s comment; `# --- the pure helpers ` above `_liquidity`; `# --- the venue reads ` above `_log_resting_outside_the_cache`; `# --- the journal readers ` above `_cycle_records_through`; `# --- the intent types and the executor ` above `@dataclass` over `_PendingDraft`; and in `ProbeExecutor`, `    # --- the startup pass: stranded rows, adoption and the settle ` above `_stranded_rows`, `    # --- the startup reconciliation of the adopted rows ` above `_reconcile_adopted_rows`, `    # --- the plan's pickup ` above `_pickup`.
  - `cli/engine/command.py`: `# --- the shared plumbing ` above `logger`; `# --- the gate evaluation ` above `@dataclass(frozen=True)` over `JournalCounts`; `# --- seed ` above `@engine_app.command()` over `seed`; `# --- the run and its telemetry ` above `_CycleGauges`; `# --- the cycle ` above `_echo_cycle_result`; `# --- the reports ` above `replay`'s decorator; `# --- the exec operations ` above `exec_status`'s; `# --- the drafts ` above `_read_draft_record`.
- [ ] **Step 2: The proof.** `uv run python infra/scripts/prove-inert.py HEAD cli/engine/executor.py cli/engine/command.py`, its own call, prints each file `REFUSED -- \`replay_fingerprint\` digests this file, so any byte of it rebuilds the gate cache` and `exit 4`. Then `.local/large-files/inert_arms.py`, which Task 10 Step 12 wrote, on each file, its own call each: `uv run python .local/large-files/inert_arms.py HEAD cli/engine/executor.py`. Expected: `cli/engine/executor.py: ast_inert=True comments_same=False output_docstring_changed=False`, and the same for `cli/engine/command.py`; `git diff --stat` prints `cli/engine/command.py | 23 +++++++++++++++++++++++` and `cli/engine/executor.py | 20 ++++++++++++++++++++`, insertions alone.
- [ ] **Step 3: The gate**, then the run of the two files' direct readers, its own call:
```bash
T="$(infra/scripts/consumers.sh --tests --direct cli/engine/executor.py cli/engine/command.py 2>.tmp/implementer/cons.err)"
uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 16
```
Expected: `2806 passed, 13 skipped, 4 warnings`.
- [ ] **Step 4: Commit** `docs(engine): the section maps of cli/engine/executor.py and cli/engine/command.py, eight comment headers each`, by the message form above, its body naming the two arms' lines, the refusal's reason, and that the merge builds an engine image which nothing rolls out until the owner's next engine converge, whose first `--cache` gate export rebuilds the scoring cache once.
### Task 14: T0231's reading (spec D11) — the coordinator's, at the PR, outside the SDD loop
The push, the draft PR's open through `open-pr` after the floor read, and every `gh` call here are the coordinator's, never an implementer's.
**Files:**
- Modify: `docs/open-topics/archive/T0231-the-ci-full-suite-stall-near-its-end.md`
- [ ] **Step 1: The log half's parser.** Write `.tmp/implementer/t0231_log.py`, its own call — a reader, never committed:
```python
"""The log half of one T0231 row, from one attempt of a `Full test suite` run, read while GitHub serves its step files:
`gh run view <id> --attempt <n> --log | python t0231_log.py`. A log holding no line of either step is refused, since
`gh run view --log` prints nothing with exit 0 once GitHub serves the job's file alone."""

import re
import sys
from datetime import datetime

STEPS = ("Run the rest of the suite", "Run the cache restart harness")
STAMP = re.compile(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d+)Z (.*)$")
PROGRESS = re.compile(r"\[\s*(\d+)%\]\s*$")
RESULT = re.compile(r"^=+ (.* in [\d.]+s.*?) =+$")

lines = {step: [] for step in STEPS}
for raw in sys.stdin:
    parts = raw.rstrip("\n").split("\t", 2)
    if len(parts) == 3 and parts[1] in lines and (m := STAMP.match(parts[2])):
        lines[parts[1]].append((datetime.fromisoformat(m.group(1)[:26]), m.group(2)))
for step in STEPS:
    if not lines[step]:
        sys.exit(f"the log holds no line of {step!r}")
row = []
for step in STEPS:
    result = next((m.group(1) for _, text in reversed(lines[step]) if (m := RESULT.match(text.strip()))), "no result line")
    row.append(f"{step}: {result}")
rest = lines[STEPS[0]]
progress = [(t, int(m.group(1))) for t, text in rest if (m := PROGRESS.search(text))]
gaps = [((b[0] - a[0]).total_seconds(), b[1]) for a, b in zip(progress, progress[1:])]
gap, at = max(gaps) if gaps else (0.0, 0)
row.append(f"longest gap {gap:.0f} s, ending on the {at}% line")
texts = [text for _, text in rest]
head = next((i for i, text in enumerate(texts) if "slowest 30 durations" in text), None)
row.append("slowest: " + ("; ".join(t.strip() for t in texts[head + 1 : head + 4]) if head is not None else "no durations block"))
print(" | ".join(row))
```
- **An attempt's row** is two halves, each its own call. The timings half, from the Actions API's job and step timings, which stay readable:
```bash
gh api 'repos/{owner}/{repo}/actions/runs/<id>/attempts/<n>/jobs' --jq '.jobs[] | select(.name == "Full test suite") | "\(.run_id)/\(.run_attempt) | " + ([.steps[] | select(.name == "Run the rest of the suite" or .name == "Run the cache restart harness") | "\(.name): \(.conclusion), \((.completed_at | fromdate) - (.started_at | fromdate)) s"] | join(" | "))'
```
The log half, `gh run view <id> --attempt <n> --log | python3 -I .tmp/implementer/t0231_log.py`. The row, one line of the PR body's table, is `before` or `after`, the timings half, then the log half, or, where the parser exits 1, `log: ` and the line it printed on stderr, which says what the log lacked and never why. Over `46429608194`'s attempt 1, read half an hour after it completed, the timings half printed `46429608194/1 | Run the cache restart harness: success, 265 s | Run the rest of the suite: success, 869 s` and the log half `Run the rest of the suite: 18584 passed, 117 skipped, 163 warnings in 866.39s (0:14:26) | Run the cache restart harness: 25 passed in 262.34s (0:04:22) | longest gap 43 s, ending on the 99% line | slowest: 124.14s call     tests/test_count_list.py::test_the_script_prints_one_shaped_line_per_entry; 85.81s call     tests/test_config_selectors_are_parsed.py::test_no_substring_selector_over_a_hand_edited_config[test_engine_executor.py]; 72.29s call     tests/test_config_selectors_are_parsed.py::test_no_substring_selector_over_a_hand_edited_config[test_research_command.py]`; over `46402695245`'s attempt 1, three and a half hours after it completed, the timings half printed `46402695245/1 | Run the cache restart harness: success, 268 s | Run the rest of the suite: success, 627 s`, while `gh run view`, its cache bypassed by a fresh `TMPDIR`, printed nothing with exit 0 and the parser exited 1 with `the log holds no line of 'Run the rest of the suite'`.
- [ ] **Step 2: Before.** When the PR opens, each its own call: `gh pr list --base develop --state all --limit 100 --json headRefName`, the branches of the PRs into `develop`, since a run names its branch and never its PR's base; `gh run list --workflow test-suite.yml --event pull_request --status completed --limit 50 --json databaseId,headBranch,createdAt`; the three most recent runs whose `headBranch` is one of those branches, this PR's own `feat/large-files-tooling` out, are the before runs. Each is read at its latest attempt, `gh api repos/{owner}/{repo}/actions/runs/<id> --jq .run_attempt`, by *An attempt's row*; its log half answers only while GitHub still serves the attempt's step files, and the row says which it carries.
- [ ] **Step 3: After.** At the code tip, the PR's head before Step 4's commit: the PR's own run, attempt 1, then `gh run rerun <its id>`, its own call, twice, each after the last completes, attempts 2 and 3 of the same id; each attempt, once `gh run watch <id>`, its own call, returns, read at once by *An attempt's row*, so its log half answers, before the undraft.
- [ ] **Step 4: The record.** Append to `docs/open-topics/archive/T0231-the-ci-full-suite-stall-near-its-end.md` a `## Readings` section: one line naming this PR and the code tip the after rows ran over, then the six rows, one line each as *An attempt's row* gives it. The gate, then the walker that reads topic files, its own call: `uv run pytest tests/test_open_topics_frontmatter.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt`, its result line pasted. Commit `docs(open-topics): T0231's readings before and after the large-files PR`, by the message form above, the branch's last commit before the undraft but a `develop` merged in after it; no body or file of this reading is edited after the merge.
- [ ] **Step 5: The read of the readings commit.** Step 4's commit lands above the tip the whole-branch read named and is none of the heads `open-pr`'s Body item 3 admits past it, so before the undraft the commits `git log --first-parent --no-merges <read tip>..HEAD` prints, Step 4's commit and the change-index row commit, each read as its own `<commit>^..<commit>` range, take `pre-review`, then `re-review`, a `develop` merge among them left to the Global Constraints' *The later develop merges*, a clean one judged by `git merge-tree` and a conflicted one its own delta read, and the body's `Read before push by:` line names `HEAD`; the PR body carries the same rows.
### Task 15: Decisions log
- [ ] **Decisions log: none** — the branch is repository tooling, test layout, a freeze guard, a proven move of research code and comment headers, built on the owner's words recorded in the spec; it decides no phase's research or execution subject — C3's move changes no subject's build, its records replaying at HEAD — so `iteration-closeout` takes no entry.
