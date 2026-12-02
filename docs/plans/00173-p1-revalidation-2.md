# The deployable's second revalidation — record 47's book through 2026-11-29 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A ruled research subject `p1-revalidation-2` beside the frozen `cli/research/subjects.py` that runs spec 00152's revalidation at P1's true count, 8, and lands its run as of 2026-11-29 as a P1 trial on `docs/reference/trial-registry.jsonl`, its rule fixed by spec 00173's sha256 before any return after 2026-03-31 is computed.

**Architecture:** The book builder and its inputs move out of the frozen module to `cli/research/subject_core.py` — `_ASSETS`, `_RECORD44_CONFIG`, `_crossfreq_inputs`, `_crossfreq_book` — and the frozen module imports them back, so every subject that reads them binds the same objects; the move is proven by bytecode and global-binding identity and lowers the freeze guard's ceiling. A new `cli/research/subjects_p1.py` declares `p1-revalidation-2` over the moved builder and `cli/portfolio/revalidation.py`'s unchanged scoring, `n_trials` 8; the frozen module merges its `P1_SUBJECTS` as it merges `C3_SUBJECTS`. The run is `zcrypto research eval --register`, unchanged.

**Tech Stack:** Python 3.15, `cli.research.subject_core`, `cli.portfolio.revalidation`, `cli.portfolio.record44_legs.benchmark_4h_net_of_cost`, pytest, `infra/scripts/mutate-probe.sh`.

**Spec:** `docs/specs/00173-p1-revalidation-2-design.md` (over `docs/specs/00152-deployable-revalidation-design.md`)

## Global Constraints

- The hash rule (spec D5): before spec 00173's sha256 is taken nobody computes a return after 2026-03-31 over the real data; Tasks 1–2 prove everything on synthetic series. A dispatch never links or reads `data/ohlc-rolling`.
- The constants, verbatim (spec's measured basis, D2, D3): the as-of `2026-11-29`, its line `4dd0c93ea470fff8b0bc7a901b07e6c8d68f89f7ffb67cd48b53384b6b578b03`; the slice 857 returns; the band at 857, 4184 windows, its 5th-percentile Sharpe −2.4811 and 95th-percentile drawdown 0.0884; the instrument check's 27337 returns at Sharpe 1.5609 within 0.00005; `n_trials` 8; every constant `cli/portfolio/revalidation.py` holds unchanged.
- Commits: Conventional Commits; the message says what changed and the result line of the test command it names, pasted; one state-changing git command per Bash call; never an amend, `--no-verify` or `git stash`; every commit ends with the two trailer lines the dispatch names.
- A comment or docstring stays only where a reader would do something differently without it; a spec citation names the D-section.
- Probes: each guard a task's Probe step lists, through its own case, with `infra/scripts/mutate-probe.sh` on a committed tree; the verdict lines into `.local/iter217/probes-task-<N>.txt` (`mkdir -p .local/iter217` once, each file started by `: > <file>`), carried whole into the next commit's message.
- The worktree is `.claude/worktrees/revalidation-2`; the main checkout's `data/` is never written. `mkdir -p .tmp/implementer` before the first pytest run.

## Review Focus

1. The move changes no behaviour: every moved name's bytecode and the objects its globals bind are those of the frozen module at the parent commit, and `record44-crossfreq`, `p1-revalidation` and `p1-reprice` still read them (Task 1 Step 3).
2. The freeze holds with the new sibling: the frozen module registers no new subject (`**P1_SUBJECTS` is a merged entry), binds no new top-level statement (imports are outside the count), and no sibling imports it; the ceiling falls by exactly the four moved statements.
3. The two subjects differ in count and spec alone: `p1-revalidation-2`'s metrics equal `revalidation_metrics(..., n_trials=8)` over the same build, `p1-revalidation`'s still `n_trials=6`.

---

### Task 1: the book builder moves to `cli/research/subject_core.py` (spec D4)

**Files:**
- Modify: `cli/research/subject_core.py` (gains `_ASSETS`, `_RECORD44_CONFIG`, `_crossfreq_inputs`, `_crossfreq_book`, each verbatim, with the imports they read: `CrossfreqSystemConfig`, `CrossfreqSystemResult`, `build_crossfreq_system_fast` from `cli.portfolio.crossfreq_system`), `cli/research/subjects.py` (the four definitions removed, the four names added to its `from cli.research.subject_core import (...)`), `tests/test_research_subjects_frozen.py` (`CEILING = 311` → `307`)

- [ ] **Step 1: Move** the four top-level statements verbatim — `_RECORD44_CONFIG` (subjects.py:195), `_crossfreq_inputs` (:198), `_crossfreq_book` (:211), `_ASSETS` (:259) — into `subject_core.py` after `_capturing_union`, `_ASSETS` below the config it reads; import them back into the frozen module's existing `from cli.research.subject_core import (...)`, alphabetized as ruff's isort orders it; drop any import the frozen module no longer reads (`uv run ruff check cli/research/subjects.py` names it).
- [ ] **Step 2: Lower the ceiling** — `tests/test_research_subjects_frozen.py`'s `CEILING = 311` → `CEILING = 307`; its comment unchanged.
- [ ] **Step 3: The identity proof**, after the gate and before the commit, against the committed parent: write `.tmp/implementer/p1_identity.py` from plan 00170 Task 12 Step 4's `c3_identity.py` fence (`docs/plans/00170-large-files.md`, the fence under that step) with its sibling dropped — `c3` and `cli.research.subjects_c3` removed, `home` every name's `core` — and run `uv run python .tmp/implementer/p1_identity.py HEAD`; expected: its success line naming the four moved names and no failure.
- [ ] **Step 4: Run** `uv run pytest tests/test_research_subjects_frozen.py tests/test_research_subjects_contract.py tests/test_research_p1_revalidation.py tests/test_research_p1_reprice.py tests/test_research_command.py -m "not slow" -q -p no:cacheprovider -n 6 --basetemp=.tmp/implementer/pt`; expected: all pass.
- [ ] **Step 5: Commit** `refactor(research): record 47's book builder moves to cli/research/subject_core.py, the freeze's ceiling 307 (spec 00173 D4)`, the message carrying Step 3's success line and Step 4's result line.
- [ ] **Probe** — the lowered ceiling bites where 311 would not: `bash infra/scripts/mutate-probe.sh --file cli/research/subjects.py --control '$a raise ImportError("mutate-probe control")' --mutation '$a _PROBE_STATEMENT = 1' -- uv run pytest tests/test_research_subjects_frozen.py -k binds_no_new_top_level_name -q -p no:cacheprovider --basetemp=.tmp/implementer/pt-mp`; expected `KILLED (control proven, …)`, the verdict line into `.local/iter217/probes-task-1.txt`.

### Task 2: the subject `p1-revalidation-2` in `cli/research/subjects_p1.py` (spec D3, D4)

**Files:**
- Create: `cli/research/subjects_p1.py`, `tests/test_research_p1_revalidation_2.py`
- Modify: `cli/research/subjects.py` (`from cli.research.subjects_p1 import P1_SUBJECTS` beside the `C3_SUBJECTS` import; `**P1_SUBJECTS,` after `**C3_SUBJECTS,` in `SUBJECTS`), `tests/test_research_subjects_contract.py` (`SUBJECT_MODULES` gains `subjects_p1`; the `p1-revalidation-2` rows beside `p1-revalidation`'s in `_CONTRACT_DATASETS`, `_DECLARED_COUNT` (`"_P1_REVALIDATION_2_N_TRIALS"`), the families test's `("P1", 8)` and the fixture-lambda table), `tests/conftest.py` and `tests/test_conftest_nets.py` (the new test file beside `test_research_p1_revalidation.py` in each set it sits in), `README.md` (the `--subject` row of `zcrypto research eval`)
- Modify, when Step 5's timing lists one: `tests/slow-cases.txt` (the new subject's `[p1-revalidation-2]` row beside `[p1-revalidation]`'s)

**Interfaces:**
- `cli/research/subjects_p1.py` imports from `cli.research.subject_core` (`Subject`, `SubjectError`, `_ASSETS`, `_b2_over`, `_crossfreq_book`), `cli.portfolio.revalidation` (`BENCH_COST_PER_SIDE`, `METRIC_KEYS`, `RevalidationError`, `revalidation_metrics`, `revalidation_verdict`), `cli.portfolio.record44_legs` (`benchmark_4h_net_of_cost`), `cli.registry.observed` (`ObservedReader`), and never `cli.research.subjects`.
- It binds `_P1_REVALIDATION_2_N_TRIALS = 8`; `_build_p1_revalidation_2(reader, dataset, window, as_of=None, accept_holes=False) -> dict`, the frozen `_build_p1_revalidation`'s body with `'p1-revalidation-2'` in both `_b2_over` calls and `n_trials=_P1_REVALIDATION_2_N_TRIALS`; and `P1_SUBJECTS: dict[str, Subject] = {"p1-revalidation-2": Subject("p1-revalidation-2", (1440, 240), _ASSETS, _build_p1_revalidation_2, spec="docs/specs/00173-p1-revalidation-2-design.md", metric_keys=METRIC_KEYS, seeds=(), verdict=revalidation_verdict, no_verdict=<p1-revalidation's text verbatim>, family="P1", n_trials=_P1_REVALIDATION_2_N_TRIALS)}`.

- [ ] **Step 1: Write the failing tests** — `tests/test_research_p1_revalidation_2.py`, `tests/test_research_p1_revalidation.py` copied whole with these changes alone: `from cli.research import subjects, subjects_p1`; `SUBJECT = "p1-revalidation-2"`; every `monkeypatch.setattr(subjects, …)` on `subjects_p1` instead; `subjects._crossfreq_book` read as `subjects_p1._crossfreq_book`; `n_trials=8` in the governed-book case; the window and short-set refusals' expected text opening `p1-revalidation-2 over`; the declares case's `("P1", 8, ())` and spec `docs/specs/00173-p1-revalidation-2-design.md`; and one case more, `test_the_two_revalidations_differ_in_count_and_spec_alone`: over one fixture, with the benchmark recorder patched on both modules, `SUBJECTS["p1-revalidation-2"]`'s build equals `SUBJECTS["p1-revalidation"]`'s but for `slice_dsr`, and the two subjects' fields are equal but for `name`, `build`, `spec` and `n_trials`.
- [ ] **Step 2: The contract rows**, as Files lists them.
- [ ] **Step 3: Run them to see them fail** — `uv run pytest tests/test_research_p1_revalidation_2.py tests/test_research_subjects_contract.py -k "p1_revalidation_2 or p1-revalidation-2 or every_subject_module" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt`; expected: each fails on the missing module or key.
- [ ] **Step 4: Implement** `cli/research/subjects_p1.py` per Interfaces and the frozen module's two lines; add `p1-revalidation-2` (record 47's book scored after the spent holdout as of a later day, spec 00173) to the README's `--subject` row.
- [ ] **Step 5: Run them to see them pass** — Step 3's command, then `uv run pytest tests/test_research_p1_revalidation_2.py tests/test_research_p1_revalidation.py tests/test_research_subjects_frozen.py tests/test_research_subjects_contract.py tests/test_research_command.py tests/test_conftest_nets.py tests/test_internal_terms_not_operator_visible.py -q -p no:cacheprovider -n 6 --basetemp=.tmp/implementer/pt --durations=0`; expected all pass; a contract case over the new subject slower than its `[p1-revalidation]` twin's slow line takes the twin's `tests/slow-cases.txt` row.
- [ ] **Step 6: Commit** `feat(research): p1-revalidation-2, record 47's revalidation at P1's true count 8 beside the frozen module (spec 00173 D4)`, the message carrying Task 1's probe verdict and this task's result line.
- [ ] **Probe** (`--file cli/research/subjects_p1.py` over `tests/test_research_p1_revalidation_2.py`, each through its own case): the count `s/^_P1_REVALIDATION_2_N_TRIALS = 8$/_P1_REVALIDATION_2_N_TRIALS = 6/` (`-k declares_family`); the window refusal `s/    if window is not None:/    if False:/` (`-k window_is_refused`); each with `--control '$a raise ImportError("mutate-probe control")'`; expected `KILLED` each, the lines into `.local/iter217/probes-task-2.txt`.

### Task 3 (the controller): the entry, the reads, the hash, the run and the record

- [ ] **Step 1: The pick entry** — through `iteration-closeout`, `docs/research/14.phase6-decisions.md` takes `[iter-217] The deployable's second revalidation — as of which day, and at which count (Decision: 1)`, the owner's two words of spec D1 verbatim with their stamps, options 1 the rolling head 2026-11-29 at the true count 8, 2 wait for a later head, 3 skip the month; committed before the reads.
- [ ] **Step 2: The reads, the basis check, then the hash** — the trio over `develop..HEAD` (`pre-review`, `review`, `re-review` over each fix range, each launched by `infra/scripts/launch-read.py args` on Opus, D5's hash rule in every brief); then, in the worktree with `data/ohlc-rolling` linked to the main checkout's (listed in `.tmp/iter-217/linked.txt`), 00152's Task 3 Step 2 fence with `"2026-10-27"` → `"2026-11-29"`, `659` → `857` and `subjects._crossfreq_book` → `subject_core._crossfreq_book`; expected `27337 1.560907676587497 25957 4184`, then two values rounding to −2.4811 and 0.0884; any other line stops the task. Then `sha256sum docs/specs/00173-p1-revalidation-2-design.md`, pasted into the SDD ledger.
- [ ] **Step 3: The run** — the develop check first, each its own call: `git fetch origin develop`, then `git diff --quiet $(git merge-base HEAD origin/develop) origin/develop -- docs/reference/trial-registry.jsonl docs/reference/reading-ledger.jsonl; echo rc=$?` — `rc=0`, else STOP. Then:

```bash
spec_hash='<the sha256 Step 2 pasted into the SDD ledger>'
test -L data/ohlc-rolling || ln -snT /home/zhaow/Projects/zcrypto-kraken/data/ohlc-rolling data/ohlc-rolling
uv run zcrypto research eval --subject p1-revalidation-2 --dataset ohlc-rolling --as-of 2026-11-29 --register \
  --iteration iter-217 --family P1 --spec-hash "$spec_hash" --n-trials 8 \
  --variant P1-revalidation-record47-asof-2026-11-29 \
  --notes 'Record 47 (P1-crossfreq-fixedthird-twelve-leg-basket-btczero) revalidated over ohlc-rolling as of 2026-11-29, line 4dd0c93ea470fff8b0bc7a901b07e6c8d68f89f7ffb67cd48b53384b6b578b03: its governed book scored on the 857 returns from the close of the 2026-07-10 00:00 bar to the close of the 2026-11-29 20:00 bar, the spent holdout window read as history and never scored, against the band of its own 857-return windows over the decisive in-sample returns.'
echo "rc=$?"
```

  expected: `rc=0`, `in_sample_returns` 27337, `reference_returns` 25957, `slice_returns` 857, `band_windows` 4184, one record appended (trial 66) or, on the instrument finding, one reading; a flat-slice refusal (00152 D6) writes nothing and stops here.
- [ ] **Step 4: The verdict entry and the record's commit** — 00152's Task 3 Step 4 with `iter-217`, trial 66 and `family P1 n=8`.
- [ ] **Step 5: The replay** — 00152's Task 3 Step 5 with `-k "trial-66"`; expected `1 passed`.
- [ ] **Step 6: T0122** — through `topic-ops`, the monthly bullet records this run as the second and names the next (spec D6); on PARK, the finding to the owner by value.
- [ ] **Step 7: The delta read, the push, the unlink** — 00152's Task 3 Step 7; the link unlinked before the worktree goes, the main checkout's `data/` listed after.

Decisions log: Task 3 Steps 1 and 4.
