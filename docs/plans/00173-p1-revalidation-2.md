# The deployable's second revalidation — record 47's book through 2026-11-29 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A ruled research subject `p1-revalidation-2` beside the frozen `cli/research/subjects.py` that runs spec 00152's revalidation at P1's true count, 8, and lands its run as of 2026-11-29 as a P1 trial on `docs/reference/trial-registry.jsonl`, its rule fixed by spec 00173's sha256 before any return after 2026-03-31 is computed.

**Architecture:** Record 47's book builder and the chain it reads move out of the frozen module to `cli/research/subject_core.py` — the five statements Task 1 Step 1 names — and the frozen module imports them back, so every subject that reads them binds the same objects; the move is proven by bytecode and global-binding identity and lowers the freeze guard's ceiling, and every data-gated test that imports the `cli.research` package names `subject_core`, a census case holding it (spec D4, the routing). A new `cli/research/subjects_p1.py` declares `p1-revalidation-2` over the moved builder and `cli/portfolio/revalidation.py`'s unchanged scoring, `n_trials` 8; the frozen module merges its `P1_SUBJECTS` as it merges `C3_SUBJECTS`. The run is `zcrypto research eval --register`, unchanged.

**Tech Stack:** Python 3.15, `cli.research.subject_core`, `cli.portfolio.revalidation`, `cli.portfolio.record44_legs.benchmark_4h_net_of_cost`, pytest, `infra/scripts/mutate-probe.sh`.

**Spec:** `docs/specs/00173-p1-revalidation-2-design.md` (over `docs/specs/00152-deployable-revalidation-design.md`)

## Global Constraints

- The hash rule (spec D5): before spec 00173's sha256 is taken nobody computes a return after 2026-03-31 over the real data; Tasks 1–2 prove everything on synthetic series. A dispatch never links or reads `data/ohlc-rolling`: before Task 1 is dispatched the controller unlinks the worktree's link, `test -L data/ohlc-rolling && unlink data/ohlc-rolling`, its own call, and Task 3 Step 2's fence links it again; a stop between that fence and Task 3 Step 7 runs the same unlink first, its own call, and the fence that resumes the task links it again.
- The constants, verbatim (spec's measured basis, D2, D3): the as-of `2026-11-29`, its line `4dd0c93ea470fff8b0bc7a901b07e6c8d68f89f7ffb67cd48b53384b6b578b03`; the slice 857 returns; the band at 857, 4184 windows, its 5th-percentile Sharpe −2.4811 and 95th-percentile drawdown 0.0884; the instrument check's 27337 returns at Sharpe 1.5609 within 0.00005; `n_trials` 8; every constant `cli/portfolio/revalidation.py` holds unchanged.
- Commits: Conventional Commits; the message says what changed and the result line of the test command it names, pasted; one state-changing git command per Bash call; never an amend, `--no-verify` or `git stash`; every commit ends with the two trailer lines the dispatch names.
- A comment or docstring stays only where a reader would do something differently without it; a spec citation names the D-section.
- Probes: each guard a task's Probe step lists, through its own case, with `infra/scripts/mutate-probe.sh` on a committed tree; the verdict lines into `.local/iter217/probes-task-<N>.txt` (`mkdir -p .local/iter217` once, each file started by `: > <file>`), carried whole into the next commit's message.
- The worktree is `.claude/worktrees/revalidation-2`; the main checkout's `data/` is never written. `mkdir -p .tmp/implementer` before the first write under it or the first pytest run.

## Review Focus

1. The move changes no behaviour: every moved name's bytecode and the objects its globals bind are those of the frozen module at the parent commit, and `record44-crossfreq`, `p1-revalidation` and `p1-reprice` still read them (Task 1 Step 3).
2. The freeze holds with the new sibling: the frozen module registers no new subject (`**P1_SUBJECTS` is a merged entry), binds no new top-level statement (imports are outside the count), and no sibling imports it; the ceiling falls by exactly the five moved statements.
3. The two subjects differ in count and spec alone: `p1-revalidation-2`'s metrics equal `revalidation_metrics(..., n_trials=8)` over the same build, `p1-revalidation`'s still `n_trials=6`.

---

### Task 1: the book builder moves to `cli/research/subject_core.py` (spec D4)

**Files:**
- Modify: `cli/research/subject_core.py` (gains Step 1's five statements, each verbatim, with the imports they read: `datetime` from `datetime`; `CrossfreqSystemConfig`, `CrossfreqSystemResult`, `build_crossfreq_system_fast` from `cli.portfolio.crossfreq_system`), `cli/research/subjects.py` (the five removed and imported back, two imports dropped, Step 1), `tests/test_research_subjects_frozen.py` (`CEILING = 311` → `306` and the routing census, Step 2), `tests/test_research_p1_reprice.py` (three patch targets, Step 2), the census's 25 files (a module docstring naming `cli/research/subject_core.py`, `tests/test_registry_replay.py`'s the subject modules it reaches, Step 2)

- [ ] **Step 1: Move** the five top-level statements verbatim, each with the comment lines above it — `_series` (subjects.py:166), `_refuse_unfed_grids` (:173), `_RECORD44_CONFIG` (:195), `_crossfreq_inputs` (:198), `_crossfreq_book` (:211) — into `subject_core.py` after `_capturing_union`, in that order; `_ASSETS` (:259) stays, the frozen module's other builders reading it. Import the five back into the frozen module's existing `from cli.research.subject_core import (...)`, alphabetized as ruff's isort orders it — `_series` and `_refuse_unfed_grids` too, which nothing left there reads: Step 3's proof refuses a name `subject_core` defines that the frozen module does not bind to the same object. Drop `CrossfreqSystemResult` and `build_crossfreq_system_fast` from the frozen module's `cli.portfolio.crossfreq_system` import, which nothing left in it reads; `CrossfreqSystemConfig` and `_ffill_btc` stay. The gate's `ruff` selects the import order alone (`ruff.toml`), so a name a moved body reads that its new file does not bind shows only in `uv run ruff check --isolated --select F821 cli/research/subject_core.py cli/research/subjects.py`, its own call, expected `All checks passed!`.
- [ ] **Step 2: The guards that read the moved code, and its routing** — `tests/test_research_subjects_frozen.py`'s `CEILING = 311` → `CEILING = 306`, its comment unchanged. A moved body reads `subject_core`'s globals, so a patch on the frozen module's binding of a name it reads reaches it no longer: `git grep -n -E "(\"cli\.research\.subjects\.|setattr\(subjects, \")(_series|_refuse_unfed_grids|_RECORD44_CONFIG|_crossfreq_inputs|_crossfreq_book|_capturing_union|build_crossfreq_system_fast|SubjectError)\"" -- tests/`, before this step's edits, prints 18 rows — the B families' 13 `_capturing_union` patches and `tests/test_research_p1_revalidation.py:98`, each over a builder that stays in the frozen module, and four in `tests/test_research_p1_reprice.py`, three of which read `cli.research.subject_core` in place of `cli.research.subjects`: `_crossfreq_inputs` (:93) and `build_crossfreq_system_fast` (:94), which `_crossfreq_book` reads, and `build_crossfreq_system_fast` (:151), which Step 1 leaves unbound in the frozen module and a build through the moved builder would read; :137 stays, `p1-reprice`'s own build reading the frozen module's `_crossfreq_inputs`. The routing (spec D4): `tests/test_research_subjects_frozen.py` takes `import subprocess` after `import ast`, `from tests.test_data_gated_marker import _module_marks` as its own block after the standard-library imports, `CORE = "cli/research/subject_core.py"` under `FROZEN`, the first fence below as its module docstring and the second at its end; then `uv run pytest tests/test_research_subjects_frozen.py -k names_subject_core -q -p no:cacheprovider --basetemp=.tmp/implementer/pt`, its own call, expected `1 failed`, its message listing the census's 25 files — the 21 `tests/test_research_*_basis.py`, `tests/test_b1_records_reproduce.py`, `tests/test_record47_identity.py`, `tests/test_registry_replay.py` and `tests/test_research_control.py`. Then `tests/test_registry_replay.py`'s one-line docstring becomes the fourth fence, and every other listed file's module docstring ends with the third fence's text as its own paragraph, the closing `"""` after it, or is the third fence whole where the file has none — `tests/test_record47_identity.py` and the C1, C2 and C3 basis files; the same run again, expected `1 passed`.

```python
"""`cli/research/subjects.py` is frozen: a new family's subjects live in `cli/research/subjects_<family>.py`, which never
imports it, and the frozen file registers no new subject and binds no new top-level name. A helper a new family needs
moves out to `cli/research/subject_core.py`, which lowers the ceiling below in the same commit. CI skips the data-gated
tests, and `infra/scripts/consumers.sh --direct` maps a change only to a test that names the changed file, so each
data-gated test that imports the `cli.research` package names `cli/research/subject_core.py`."""
```

```python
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
    census = []
    for path in sorted((REPO / "tests").glob("test_*.py")):
        tree = _tree(path)
        if "data" in _module_marks(tree) and _imports_the_research_package(tree):
            census.append(path.relative_to(REPO).as_posix())
    assert census, "no data-gated test imports the cli.research package: the census reads nothing"
    unrouted = [path for path in census if path not in readers]
    assert unrouted == [], f"name {CORE} in each one's module docstring: {unrouted}"
```

```python
"""`cli/research/subject_core.py` is named here so `infra/scripts/consumers.sh --direct` maps it to this file."""
```

```python
"""Every record past 47 and every reading replayed at HEAD: block, metrics and verdict or outcome equal, no tolerance.

A replay builds through `cli.research.subjects`' registry, which reaches the modules beside it, each named here so
`infra/scripts/consumers.sh --direct` maps it to this file:
`cli/research/subject_core.py`, `cli/research/subjects_c3.py`."""
```

- [ ] **Step 3: The identity proof**, after the gate and before the commit, against the committed parent: write `.tmp/implementer/p1_identity.py` from plan 00170 Task 12 Step 4's `c3_identity.py` fence (`docs/plans/00170-large-files.md`, the fence under that step) with its sibling dropped — `c3` and `cli.research.subjects_c3` removed, `home` every name's `core` — and run `uv run python .tmp/implementer/p1_identity.py HEAD`; expected these three lines, the fence's label unchanged, its seven moved names Step 1's five and the two imports Step 1 drops, which `subject_core` alone now binds:

```
moved: 7 name(s), 5 function(s), 1 class(es), 1 other binding(s); re-exported by the frozen module: 16
registry: 49 subject(s), names and order equal
c3-identity: PROVEN
```

- [ ] **Step 4: Run** `uv run pytest tests/test_research_subjects_frozen.py tests/test_research_subjects_contract.py tests/test_research_p1_revalidation.py tests/test_research_p1_reprice.py tests/test_research_command.py -m "not slow" -q -p no:cacheprovider -n 6 --basetemp=.tmp/implementer/pt`; expected: all pass, the census among them. The census's 25 files change in their docstrings alone, which its case parses; their own cases skip here, the link gone (Global Constraints).
- [ ] **Step 5: Commit** `refactor(research): record 47's book builder moves to cli/research/subject_core.py, its data-gated readers name it, the freeze's ceiling 306 (spec 00173 D4)`, the message carrying Step 3's three lines, Step 1's F821 line and Step 4's result line.
- [ ] **Probe** — each arm its own call, through its own case, on the committed tree; expected `KILLED (control proven, …)` each, the verdict lines into `.local/iter217/probes-task-1.txt`: the lowered ceiling bites where 311 would not; the repointed :93–:94 see the moved builder drop its `as_of`; the repointed :151 sees a build through the moved builder, which a patch left on the frozen module's binding lets pass; the census refuses a member naming `subject_core` only by its bare stem, a form `consumers.sh --direct` does not read:

```bash
bash infra/scripts/mutate-probe.sh --file cli/research/subjects.py --control '$a raise ImportError("mutate-probe control")' --mutation '$a _PROBE_STATEMENT = 1' -- uv run pytest tests/test_research_subjects_frozen.py -k binds_no_new_top_level_name -q -p no:cacheprovider --basetemp=.tmp/implementer/pt-mp
bash infra/scripts/mutate-probe.sh --file cli/research/subject_core.py --control '$a raise ImportError("mutate-probe control")' --mutation 's/_crossfreq_inputs(reader, dataset, window, as_of, accept_holes)/_crossfreq_inputs(reader, dataset, window, None, accept_holes)/' -- uv run pytest tests/test_research_p1_reprice.py -k crossfreq_book_forwards -q -p no:cacheprovider --basetemp=.tmp/implementer/pt-mp
bash infra/scripts/mutate-probe.sh --file cli/research/subjects.py --control '$a raise ImportError("mutate-probe control")' --mutation 's/\*_crossfreq_inputs(reader, dataset, None, as_of, accept_holes),/*_crossfreq_book(reader, dataset, None, as_of, accept_holes)[:4],/' -- uv run pytest tests/test_research_p1_reprice.py -k reaching_past_the_in_sample_end -q -p no:cacheprovider --basetemp=.tmp/implementer/pt-mp
bash infra/scripts/mutate-probe.sh --file tests/test_research_control.py --control 's/subject_core/subject_gone/' --mutation 's#`cli/research/subject_core.py`#`subject_core`#' -- uv run pytest tests/test_research_subjects_frozen.py -k names_subject_core -q -p no:cacheprovider --basetemp=.tmp/implementer/pt-mp
```

### Task 2: the subject `p1-revalidation-2` in `cli/research/subjects_p1.py` (spec D3, D4)

**Files:**
- Create: `cli/research/subjects_p1.py`, `tests/test_research_p1_revalidation_2.py`
- Modify: `cli/research/subjects.py` (`from cli.research.subjects_p1 import P1_SUBJECTS` beside the `C3_SUBJECTS` import; `**P1_SUBJECTS,` before `**C3_SUBJECTS,` in `SUBJECTS`, so `C3_SUBJECTS` stays the last merged, as `cli/research/subjects_c3.py`'s docstring says), `tests/test_research_subjects_contract.py` (`subjects_p1` joins its `from cli.research import …` and `SUBJECT_MODULES`; a `p1-revalidation-2` row beside `p1-revalidation`'s in `_RULED_FIXTURES` (`_p1_revalidation_dataset`), `_DECLARED_COUNT` (`"_P1_REVALIDATION_2_N_TRIALS"`), the families test's dict (`("P1", 8)`) and `_CONTRACT_DATASETS` (`p1-revalidation`'s lambda), the comment above `_CONTRACT_DATASETS` reading `p1-revalidation and p1-revalidation-2 bring their own, their slice` where it reads `p1-revalidation brings its own, its slice`, its last two lines reflowed as Step 2 gives them), `tests/test_registry_replay.py` (the last line of the docstring Task 1 Step 2 gives it reading `` `cli/research/subject_core.py`, `cli/research/subjects_c3.py`, `cli/research/subjects_p1.py`.""" ``, for trial 66's replay), `tests/conftest.py` and `tests/test_conftest_nets.py` (the new test file beside `test_research_p1_revalidation.py` in each set it sits in), `README.md` (the `--subject` row of `zcrypto research eval`)
- Modify, when Step 5's timing lists one: `tests/slow-cases.txt` (the new subject's `[p1-revalidation-2]` row beside `[p1-revalidation]`'s)

**Interfaces:**
- `cli/research/subjects_p1.py` imports from `cli.research.subject_core` (`Subject`, `SubjectError`, `_RECORD44_CONFIG`, `_b2_over`, `_crossfreq_book`), `cli.portfolio.revalidation` (`BENCH_COST_PER_SIDE`, `METRIC_KEYS`, `RevalidationError`, `revalidation_metrics`, `revalidation_verdict`), `cli.portfolio.record44_legs` (`benchmark_4h_net_of_cost`), `cli.registry.observed` (`ObservedReader`), `cli.alpha.killbar` (`a1_kill_bar`, under the comment `# Bound so the subject contract can patch it on this module; no build here reads it.` — `test_every_ruled_subjects_kill_bar_deflates_at_its_declared_count` sets it on the build's module with `monkeypatch.setattr`'s default `raising=True`), and never `cli.research.subjects`.
- It binds `_P1_REVALIDATION_2_N_TRIALS = 8`; `_build_p1_revalidation_2(reader, dataset, window, as_of=None, accept_holes=False) -> dict`, the frozen `_build_p1_revalidation`'s body with `'p1-revalidation-2'` in both `_b2_over` calls and `n_trials=_P1_REVALIDATION_2_N_TRIALS`; and `P1_SUBJECTS: dict[str, Subject] = {"p1-revalidation-2": Subject("p1-revalidation-2", (1440, 240), _RECORD44_CONFIG.assets, _build_p1_revalidation_2, spec="docs/specs/00173-p1-revalidation-2-design.md", metric_keys=METRIC_KEYS, seeds=(), verdict=revalidation_verdict, no_verdict=<p1-revalidation's text verbatim>, family="P1", n_trials=_P1_REVALIDATION_2_N_TRIALS)}` — `_RECORD44_CONFIG.assets` the very tuple the frozen module's `_ASSETS` binds, `CrossfreqSystemConfig`'s default, and the assets of the book the build reads.

- [ ] **Step 1: Write the failing tests** — `tests/test_research_p1_revalidation_2.py`, `tests/test_research_p1_revalidation.py` copied whole with these changes alone: `from cli.research import subjects, subjects_p1`; `SUBJECT = "p1-revalidation-2"`; every `monkeypatch.setattr(subjects, …)` on `subjects_p1` instead; `subjects._crossfreq_book` read as `subjects_p1._crossfreq_book`; `n_trials=8` in the governed-book case; the window and short-set refusals' expected text opening `p1-revalidation-2 over`; the declares case's `("P1", 8, ())` and spec `docs/specs/00173-p1-revalidation-2-design.md`; and one case more, `test_the_two_revalidations_differ_in_count_and_spec_alone`: over one fixture, with the benchmark recorder patched on both modules, `SUBJECTS["p1-revalidation-2"]`'s build equals `SUBJECTS["p1-revalidation"]`'s on every key but `slice_dsr`, and the two `slice_dsr` differ (`assert two["slice_dsr"] != one["slice_dsr"]`), and the two subjects' fields are equal but for `name`, `build`, `spec` and `n_trials`.
- [ ] **Step 2: The contract rows**, as Files lists them; the comment's last two lines, the ones beginning `# and the trial's arm B's too` and `# 2026-07-10 that the declared series'`, become these two, each inside `ruff.toml`'s 132 columns, which the gate's `ruff format` does not rewrap in a comment:

```python
# and the trial's arm B's too, over the whole series; p1-revalidation and p1-revalidation-2 bring their own, their slice
# reading bars from 2026-07-10 that the declared series' 600 days from 2020 never reach; any other is fed its declared series.
```

- [ ] **Step 3: Run them to see them fail** — `uv run pytest tests/test_research_p1_revalidation_2.py tests/test_research_subjects_contract.py -k "p1_revalidation_2 or p1-revalidation-2 or every_subject_module" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt`; expected: both files error at collection, an `ImportError` on `subjects_p1`, no case run.
- [ ] **Step 4: Implement** `cli/research/subjects_p1.py` per Interfaces and the frozen module's two lines; add `p1-revalidation-2` (record 47's book scored after the spent holdout as of a later day) to the README's `--subject` row.
- [ ] **Step 5: Run them to see them pass** — Step 3's command, then `uv run pytest tests/test_research_p1_revalidation_2.py tests/test_research_p1_revalidation.py tests/test_research_subjects_frozen.py tests/test_research_subjects_contract.py tests/test_research_command.py tests/test_conftest_nets.py tests/test_internal_terms_not_operator_visible.py -q -p no:cacheprovider -n 6 --basetemp=.tmp/implementer/pt --durations=0`; expected all pass. Read the new subject's contract cases off `--durations=0`: a case at 10 s or more takes its `tests/slow-cases.txt` row at its `sorted()` place beside `[p1-revalidation]`'s; then that second command again, its result line the one Step 6 carries, since the commit-msg guard admits a result line only from a run over the tree being committed. Then `infra/scripts/consumers.sh --tests --direct cli/research/subjects_p1.py`, its own call; expected: its list holds `tests/test_registry_replay.py`.
- [ ] **Step 6: Commit** `feat(research): p1-revalidation-2, record 47's revalidation at P1's true count 8 beside the frozen module (spec 00173 D4)`, the message carrying `.local/iter217/probes-task-1.txt` whole, naming `infra/scripts/mutate-probe.sh`, and this task's result line.
- [ ] **Probe** (`--file cli/research/subjects_p1.py` over `tests/test_research_p1_revalidation_2.py`, each through its own case): the count `s/^_P1_REVALIDATION_2_N_TRIALS = 8$/_P1_REVALIDATION_2_N_TRIALS = 6/` (`-k declares_family`); the window refusal `s/    if window is not None:/    if False:/` (`-k window_is_refused`); the count the build deflates at, which the first arm moves together with the Subject's, `s/h4_ts, n_trials=_P1_REVALIDATION_2_N_TRIALS)/h4_ts, n_trials=6)/` (`-k differ_in_count`), `h4_ts, ` before the count on the build's return line alone; each with `--control '$a raise ImportError("mutate-probe control")'`; expected `KILLED` each, the lines into `.local/iter217/probes-task-2.txt`.

### Task 3 (the controller): the entry, the reads, the hash, the run and the record

- [ ] **Step 1: The pick entry** — through `iteration-closeout`, `docs/research/14.phase6-decisions.md` takes `[iter-217] The deployable's second revalidation — as of which day, and at which count (Decision: 1)`, the owner's two words of spec D1 verbatim with their stamps, options 1 the rolling head 2026-11-29 at the true count 8, 2 wait for a later head, 3 skip the month; committed before the reads, the message carrying `.local/iter217/probes-task-2.txt` whole, naming `infra/scripts/mutate-probe.sh`.
- [ ] **Step 2: The reads, the basis check, then the hash** — the trio over `develop..HEAD` (`pre-review`, `review`, `re-review` over each fix range, each launched by `infra/scripts/launch-read.py args` on Opus, D5's hash rule in every brief). The step goes on once the trio has closed with no open Critical or Important and nothing changed since: `git diff --quiet <the tip the last read names> -- cli/ tests/ README.md docs/specs/00173-p1-revalidation-2-design.md docs/plans/00173-p1-revalidation-2.md docs/research/14.phase6-decisions.md` exits 0, its own call; a change after that tip is its own fix range, `pre-review` then `re-review`, before the hash. Then spec D1's two words and their stamps, checked character for character against the session that holds them. Then, from the worktree root, 00152's Task 3 Step 2 fence, whose first line links `data/ohlc-rolling` to the main checkout's, with `"2026-10-27"` → `"2026-11-29"` and `659` → `857`, its `subjects._crossfreq_book` left as it is — the frozen module's import of the moved builder, the same object (Task 1 Step 3); expected `27337 1.560907676587497 25957 4184`, then two values rounding to −2.4811 and 0.0884; any other line stops the task, the link unlinked first (Global Constraints). Then `sha256sum docs/specs/00173-p1-revalidation-2-design.md`, pasted into the SDD ledger.
- [ ] **Step 3: The run** — the develop check first, each its own call: `git fetch origin develop`, then `git diff --quiet $(git merge-base HEAD origin/develop) origin/develop -- docs/reference/trial-registry.jsonl docs/reference/reading-ledger.jsonl; echo rc=$?` — `rc=0`, else STOP; and Step 2's `git diff --quiet <the tip the last read names> -- …` again, exiting 0, else STOP; either STOP unlinks first (Global Constraints). Then:

```bash
spec_hash='<the sha256 Step 2 pasted into the SDD ledger>'
test -L data/ohlc-rolling || ln -snT /home/zhaow/Projects/zcrypto-kraken/data/ohlc-rolling data/ohlc-rolling
uv run zcrypto research eval --subject p1-revalidation-2 --dataset ohlc-rolling --as-of 2026-11-29 --register \
  --iteration iter-217 --family P1 --spec-hash "$spec_hash" --n-trials 8 \
  --variant P1-revalidation-record47-asof-2026-11-29 \
  --notes 'Record 47 (P1-crossfreq-fixedthird-twelve-leg-basket-btczero) revalidated over ohlc-rolling as of 2026-11-29, line 4dd0c93ea470fff8b0bc7a901b07e6c8d68f89f7ffb67cd48b53384b6b578b03: its governed book scored on the 857 returns from the close of the 2026-07-10 00:00 bar to the close of the 2026-11-29 20:00 bar, the spent holdout window read as history and never scored, against the band of its own 857-return windows over the decisive in-sample returns.'
echo "rc=$?"
```

  expected: `rc=0`, `in_sample_returns` 27337, `reference_returns` 25957, `slice_returns` 857, `band_windows` 4184, one record appended (trial 66) or, on the instrument finding, one reading; a flat-slice refusal (00152 D6) writes nothing and counts no trial: Steps 4 and 5 are skipped, and Step 6 records the stop.
- [ ] **Step 4: The verdict entry and the record's commit** — 00152's Task 3 Step 4 with each of its own values replaced wherever it stands: `[iter-217]` for `[iter-198]`, trial 66 for trial 63, `family P1 n=8` for `family P1 n=6`, `2026-07-10 → 2026-11-29` for `2026-07-10 → 2026-10-27`; on a record, `"p1-revalidation-2": 8` added to `LANDED_N_TRIALS` and to the literal `test_each_landed_subjects_n_trials_is_frozen_at_its_literal` holds; the message carrying the run's printed metrics and that test run's result line, and no probe file, Task 2's having ridden Step 1's commit. On a record, the guard that commit changed is then probed on its committed tree, its own call, its verdict lines into `.local/iter217/probes-task-3.txt`:

```bash
bash infra/scripts/mutate-probe.sh --file cli/research/subjects_p1.py --control 's/^def _build_p1_revalidation_2(/def _build_p1_revalidation_2_gone(/' --mutation 's/^_P1_REVALIDATION_2_N_TRIALS = 8$/_P1_REVALIDATION_2_N_TRIALS = 9/' -- uv run pytest tests/test_trial_registry_provenance.py::test_each_landed_subjects_n_trials_is_frozen_at_its_literal -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```

- [ ] **Step 5: The replay** — 00152's Task 3 Step 5 with `-k "trial-66"`; expected `1 passed`.
- [ ] **Step 6: T0122** — 00152's Task 3 Step 6 through `topic-ops`, with this run recorded as the second: on a record, the monthly bullet names the next run (spec D6) — on PARK, the park as a finding to the owner by value — and `ripe_when:` becomes `'any one arm: 6b produces its first weeks of paired live-vs-simulation cycles with real fills; or a date: 2026-12-31, the day the hub''s line for 2026-12-29, a month past trial 66''s as-of, is due, for the next revalidation subject — check: date -u +%F reads 2026-12-31 or later'`; on the instrument finding and on the flat-slice stop, the bullet records the finding or the stop as 00152's step does, names no next run and leaves `ripe_when:` as it is; the index re-rendered; committed with Step 5's `tests/slow-cases.txt` line when it has one and, on a record, `.local/iter217/probes-task-3.txt` pasted whole, the message naming `infra/scripts/mutate-probe.sh`.
- [ ] **Step 7: The delta read, the push, the unlink** — 00152's Task 3 Step 7; the link unlinked before the worktree goes, the main checkout's `data/` listed after.

Decisions log: Task 3 Steps 1 and 4.
