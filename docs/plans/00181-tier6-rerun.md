# The registered trials read again at Tier 6 — 26 records' own builds at the owner's assumed fee, kept as readings Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 26 readings on `docs/reference/reading-ledger.jsonl`, one for each record of spec D1's table, subjects `tier6-33` … `tier6-69`: each is the record's own build run at Tier 6's fee in a maker column and a taker column (record 69 in one), appended after the record's own control has reproduced its registered figures at a commit whose code the reading's equals, its `spec_hash` the spec's sha256; nothing on the registry, no verdict moved; then two `[iter-232]` decisions-log entries, the pricing before the run and the result after it.

**Architecture:** Three layers, built in order. First the frozen `cli/research/subjects.py` gives its B1, B2, B3, B4 and P1 statements to `cli/research/subjects_b1.py` … `subjects_b4.py`, `subjects_p1.py` and `subject_core.py`, byte-identical (D7). Then each cost a D1 build charges becomes a keyword-only parameter whose default is its registered literal, passed down every function on the build's path (D3, D7). The seven earlier records' compositions are lifted out of their pins into the modules beside the code they call, so a pin and a reading call one function (D8). Last, a new `cli/research/subjects_tier6.py` holds 26 ruleless subjects: each refuses a price bar from 2026-04-01 on (D10), then calls its record's build once a column with that column's cost, every incumbent or benchmark literal replaced by the incumbent's figure at the same column (D9). Nothing under `cli/registry`, `cli/engine`, `cli/costs`, `cli/capture` or `infra/` changes.

**Tech Stack:** Python 3.15, polars, `cli.research.subject_core`, `cli.registry.observed.ObservedReader`, `cli.registry.record.compute_hash`, `cli.portfolio.record43_book`, `cli.portfolio.record44_legs`, `cli.alpha.coin_ranking`, pytest, `infra/scripts/mutate-probe.sh`, `infra/scripts/tier.py`.

**Spec:** `docs/specs/00181-tier6-rerun-design.md`; decisions cited by number (D1–D11). Measured inputs this plan names besides the spec: `.tmp/author/census.out`, `.tmp/author/census2.out` and `.tmp/author/census3.out`, the outputs of the AST programs beside them, run from the worktree root at `ee563c510`.

## Global Constraints

- **The hash rule (D6).** Until Task 5 Step 4 takes the spec's sha256, nobody builds any D1 record over real data at a cost other than its registered one. Tasks 1–4 prove their code on synthetic sets alone: the contract's fixtures, sets written under pytest's `tmp_path` or `.tmp/implementer/`. The controller's real-data runs before the hash — Task 1 Step 9, Task 3 Step 7, Task 5 Step 3 — build at the registered cost alone and read only figures the registry already holds. Before every dispatch `ls -A data` prints `.gitignore` alone; no dispatch links a set, reads the main checkout's `data/`, or runs `zcrypto research eval`.
- **The data links (operating model).** A controller step links a set with `ln -sT /home/zhaow/Projects/zcrypto-kraken/data/<set> data/<set>`, which refuses a name already there. The run's eight: `ohlc-full`, `ohlc-15m`, `derivatives-funding`, `derivatives-oi`, `liquidations-daily`, `btc-onchain-20261124T162656Z`, `kraken-usd-daily`, `kraken-futures-panel`. Task 1 Step 9 alone also links `ohlc-rolling` and `liquidations-frozen`. `data/ohlc-holdout-*` is never linked. Each step that links names its unlink, `unlink data/<set>` once a set, after which `ls -A data` prints `.gitignore` alone. Before the worktree goes every link is gone, and after it goes `ls /home/zhaow/Projects/zcrypto-kraken/data` is read.
- **The scope is D1's table, a closed list of 26:** 33, 34, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 60, 61, 62, 64, 65, 67, 68, 69. The readings append in that order, one chain.
- **Defaults are the registered literals**, so every existing subject's metrics at its defaults are unchanged: after every commit of Tasks 1–4 the hash program prints the base's lines exactly.
- **The hash program**, `.tmp/implementer/hashes.py`, run from the worktree root as `PYTHONPATH=. uv run python .tmp/implementer/hashes.py <prefix>`. For each name in `sorted(subjects.SUBJECTS)` that starts with `<prefix>` and does not start with `tier6-`, it writes the name's fixture with `_CONTRACT_DATASETS.get(name, _declared_series)(Path(".tmp/implementer/hashes") / name, subject)` from `tests/test_research_subjects_contract.py`, the directory removed first. It builds with `subject.build(ObservedReader(root), "ohlc-test", None)`, as the contract's defaults-move case does, and prints `<name> <compute_hash(metrics)>`. Its prefixes `b1`, `b2`, `b3`, `b4`, `c`, `e`, `p`, `r`, `s` each run in a call of their own, the nine outputs together one line per subject. The base's lines are saved at Task 1 Step 1 as `.tmp/implementer/hashes-base.txt`, and after each commit `diff` of the new nine against them exits 0.
- **The cost names, a closed list.** Its sources are spec item 3, `.tmp/author/census2.out`, and a `git grep` of the bare literals `0.006`, `0.0040`, `0.0020`, `0.0025`, `0.0005`, `5e-4`, `0.003` and `0.004124` over `cli/research`, `record43_book.py`, `record44_legs.py`, `repricing.py`, `revalidation.py`, `coin_ranking.py`, `short_side.py`, `c3.py`, `b2.py` and `b4.py`, which found no other.
  - The names: `_B1_COST_PER_SIDE`, `_B2_COST_PER_SIDE`, `_RECORD33_CONFIG`, `_RECORD44_CONFIG`, `_P1_REPRICE_CONFIG`, `_S1_FUTURES_COST`, `record43_book.COST_PER_SIDE`, `coin_ranking.FEE`.
  - The library defaults: `CrossfreqSystemConfig()` at `cli/portfolio/record44_legs.py:133` and `cli/portfolio/record43_book.py:432`; `build_combined_system`'s default config at `cli/portfolio/record43_book.py:610` and in record 34's composition, `tests/test_portfolio_builder.py:187`; and the stress extra `0.003` at `tests/test_portfolio_builder.py:186`.
  - Kept as registered by design (D3, D9): `_B4_CARRY_RATE`, `_S1_MARGIN_RATES`, R1's `TRADE_COST`, `UNRECORDED_COST` and recorded crossing, every family's dispersion, record 64's `registered=_RECORD44_CONFIG`, and `revalidation.BENCH_COST_PER_SIDE`, which only records 63 and 66 read.
- **The Tier 6 rates are literals of `cli/research/subjects_tier6.py`** (D3): spot fee 0.0012 maker and 0.0025 taker (`SPOT_FEE_TIERS[5]`, `cli/costs/fees.py`), futures taker 0.000275, the 0.0020 spread allowance kept. Each column's config is a `dataclasses.replace` of the record's registered config with the fee alone moved, never a fresh `CrossfreqSystemConfig(...)`, because the contract's defaults-move case moves the class's defaults, its A2 arms among them. Each column's per-side cost is computed once, as that config's `cost_per_side`, and every single-float site in the column gets that one float. The floats, printed in this session from those configs:
  - spot: maker `0.0031999999999999997`, taker `0.0045000000000000005`;
  - spot stress ×1.5: `0.0048` maker, `0.006750000000000001` taker; ×2: `0.0063999999999999994` maker, `0.009000000000000001` taker;
  - half the spot cost, record 34's stress extra: `0.0015999999999999999` maker, `0.0022500000000000003` taker;
  - record 64: taker share `0.030999999999999993`, maker fee `0.0012402999999999997`, maker cost `0.0032402999999999998`, taker cost `0.0045000000000000005`;
  - S1's short part, both columns: `0.002275`;
  - R1's fee: `0.000275`.
- **Operator-read strings** — the README row, an error message, `no_verdict` — name no iteration, spec number or decision number (`tests/test_internal_terms_not_operator_visible.py`); a path is no such reference.
- **Commits.**
  - Conventional Commits; the message says what changed and pastes the result line of the test command it names.
  - One state-changing git command per Bash call. Never an amend, `--no-verify` or `git stash`.
  - Every commit ends with the two trailer lines the dispatch names.
  - `uv run pre-commit run -a` is clean before each.
  - A commit split by kind keeps every piece green.
- **Tests per commit.** `T="$(infra/scripts/consumers.sh --tests --direct <changed paths>)" || true; [ -n "$T" ] && uv run pytest $T -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -m "not slow and not data"`, written `…` below; the controller's form carries `.tmp/controller/pt`.
  - `mkdir -p .tmp/implementer .tmp/controller` runs before the first run.
  - The data-gated family runs only in the controller's named steps, as open-pr Step 0 deselects it from per-commit runs.
  - A case of 10 s or more joins `tests/slow-cases.txt`, in its sort order, in the task that adds it.
- **Probes.** `uv run python infra/scripts/tier.py --paths …` prints `tier: full` for the plan's code and test paths. On their own, `tests/test_research_subjects_frozen.py`, `tests/retired_subjects.py`, `tests/slow-cases.txt`, `README.md` and `docs/reference/reading-ledger.jsonl` print `light`, and `docs/research/10.phase4-decisions.md` prints `none`.
  - Each guard a Probe step lists is a full-tier probe: `bash infra/scripts/mutate-probe.sh --file <path> --control <sed> --mutation <sed> -- <its own case>`, run on the committed tree.
  - A probe's control must fail its case. A probe never runs through a case `tests/slow-cases.txt` lists; such a guard's line reads `probe skipped: slow case`.
  - Each task's verdict lines go into `.tmp/implementer/probes-task-<N>.txt`, carried whole into an empty commit, `git commit --allow-empty`, `test(research): the probes of Task <N>`.
- **Long runs.** A controller run that would pass 600 s runs as one background command (the Bash tool's `run_in_background`), its output in `.tmp/controller/<name>.log`. The controller waits for its exit notification, never polls it and never wraps it in `timeout`, and reads the result line from the log.
- **The durations below** are those of the nightly of 2026-12-18 at `7bdd3f81e` (`.local/data-gated-runs/latest.json` in the main checkout, its `slowest` 25 entries, the smallest 223.58 s), in seconds:
  - readings: 7 1615, 5 549, 3 498, 6 492, 4 424;
  - trials: 53 413, 59 394, 58 393, 62 364, 55 350, 52 349, 56 348, 60 346, 61 345, 50 337, 54 325, 57 316, 51 315, 48 284, 49 267.
  - Every other replay took under 223.6 s.

## Review Focus

1. Every cost a D1 build charges reaches its keyword, at every site — Task 2's poison case over the closed cost list, its patch of every module-level cost name and of every cost keyword's default, Task 3's additions to it, and Task 4's 26 `tier6-<id>` entries in it.
2. One cost a column (D9): record 33's benchmark in its leg (c); record 33's figures inside 43; 43's inside 44; 44's book inside 47; record 33's builder inside 65; record 47's book as S1's arm A. Each is computed at the column, and each instrument check keyed to the registered cost is out of the Tier 6 word and in the control alone: S1's 27337 returns at 1.5609, 68's trial-1 contribution, and record 43's QA anchors.
3. The move is a move (Task 1): every body byte-identical, no re-export of a moved name, and every test's patch re-pointed to each module that reads the name on its subject's path (`.tmp/author/census3.out`).
4. D10's refusal reads only files the record's build reads, and for 48–69 every price file its registered block holds (Task 4), so a reading's datasets block equals its record's for 48–69 (Task 6 Step 3).
5. The word a reading's figures give (Task 4's `column_words`) is the record's own rule function on one column's keys, proven on synthetic figures and on the registry's own, including 43's, whose kill bar is not read.

### Task 1: the builds leave the frozen module (spec D7)

**Files:**
- Create: `cli/research/subjects_b1.py`, `subjects_b2.py`, `subjects_b3.py` and `subjects_b4.py`.
- Modify: `cli/research/subjects.py`, `cli/research/subject_core.py`, `cli/research/subjects_p1.py`, `tests/test_research_subjects_frozen.py`, `tests/test_research_subjects_contract.py`, `tests/test_registry_replay.py` (its docstring), and the 40 test files of `.tmp/author/census.out` section 4.
- Modify too: the six files that reach a name the frozen module only imports, which census section 4 does not count, each re-pointed in the commit that drops the name from the frozen module's imports: `cli/research/command.py` (`EVALUATION_ERRORS`), `tests/test_registry_replay.py` (`subjects.EVALUATION_ERRORS`), `tests/test_portfolio_repricing.py` (`_RECORD44_CONFIG`), `tests/test_record47_identity.py` (`_RECORD44_CONFIG`, `_crossfreq_book`) and `tests/test_research_command.py` (`_capturing_union`) to `cli.research.subject_core`; `tests/test_research_p1_revalidation.py`'s `_crossfreq_book` and `benchmark_4h_net_of_cost` references and patches to `cli.research.subjects_p1`, in commit 6.

**Interfaces:**
- Produces: `B1_SUBJECTS`, `B2_SUBJECTS`, `B3_SUBJECTS` and `B4_SUBJECTS`, each a `dict[str, Subject]` in its family module. `P1_SUBJECTS` gains `record44-crossfreq`, `record33-combined`, `p1-revalidation` and `p1-reprice`.
- `subject_core` gains the 13 shared names: `PPY_4H`, `_ASSETS`, `_B2_A2_ARMS`, `_B2_LOOKBACK`, `_B4Inputs`, `_B4_CARRY_RATE`, `_B4_LEGS`, `_DECISIVE_START`, `_b4_arm_a_bar`, `_b4_ensemble`, `_b4_limited`, `_b4_net` and `_b4_shortfall`.
- The frozen literal keeps the string entries `c1-maker-fill-reading`, `c2-lead-lag-reading` and `engine-cost-reading`, and merges `**B1_SUBJECTS`, `**B2_SUBJECTS`, `**B3_SUBJECTS`, `**B4_SUBJECTS`, `**P1_SUBJECTS`, `**S1_SUBJECTS`, `**R1_SUBJECTS` and `**C3_SUBJECTS`.
- The frozen module imports each family dict and, from `subject_core`, the names its staying statements read (census section 5: `_ASSETS`). It re-exports no moved name, so a test's patch can only reach the module a build reads.
- The partition, from census section 2 (statements, lines):
  - stays: 22, 873;
  - `subject_core.py`: 13, 62;
  - `subjects_b1.py`: 61, 1143;
  - `subjects_b2.py`: 124, 1665;
  - `subjects_b3.py`: 43, 450;
  - `subjects_b4.py`: 36, 621;
  - `subjects_p1.py`: 7, 73.
- A statement reached by two or more families' subjects goes to `subject_core`; one reached by one family goes to that family's module. The 22 that stay are the three staying subjects' 19 and `LEGACY_INCUMBENTS`, `SUBJECTS` and `required_relpaths`. The literal's keys by family: b1 8, b2 20, b3 6, b4 5, p1 4, stay 3, of 46.
- [ ] **Step 1: The base captures**, before any edit.
  - `git rev-parse HEAD > .tmp/implementer/base.txt`.
  - Write the hash program (Global Constraints), run its nine prefixes, and save their lines in `.tmp/implementer/hashes-base.txt`.
  - Save into `.tmp/implementer/cases-base.txt` the per-file case count of every file Steps 2–7 re-point, from `uv run pytest --collect-only -q <those files>`, and each case's duration, from one run of them with `-m "not slow and not data" --durations=0`. After each of Steps 2–7's commits, the per-file counts of `uv run pytest --collect-only -q <the same files>` equal those it holds, and one run of the same files with `-m "not slow and not data" --durations=0` shows no case past 10 s that was under 10 s here. A case that is past it is a stop, written into the SDD ledger.
  - Write `.tmp/implementer/moved.py`, the byte-identity check, run as `uv run python .tmp/implementer/moved.py`. It reads the base's `cli/research/subjects.py` through `git show "$(cat .tmp/implementer/base.txt)":cli/research/subjects.py`. For each top-level statement absent from HEAD's `subjects.py`, it finds its `ast.get_source_segment` text, with the comment lines directly above it, exactly once in exactly one of HEAD's `subject_core.py`, `subjects_b1.py` … `subjects_b4.py` and `subjects_p1.py`. For each key that left the frozen literal, it finds the same value segment in one family dict. Every statement still in `subjects.py` but the literal is unchanged. It prints `moved <n>, found <n>, changed 0, entries moved <k>, found <k>`.
- [ ] **Step 2: Commit 1, the 13 shared statements to `subject_core`**, cut verbatim in their base order.
  - The frozen module imports them; `CEILING` goes from 306 to 293.
  - Each test reference that census section 4 homes in `subject_core.py` is re-pointed: `research_family_fixtures.py` 4, `test_alpha_b1_rv.py` 1, `test_research_b2.py` 3, `b2_overlays_basis` 2, `b2_reentries_basis` 3, `b2_rerisk_reading_basis` 8, `b2_second_signal_reading_basis` 4, `b2_signal_reading_basis` 4, `b4_leg_reading` 1, `b4_ratio_legs` 5, `b4_ratio_legs_basis` 1, `b4_sol_noborrow_rolling` 4, `b4_sol_noborrow_rolling_basis` 2 and `c2_lead_lag_reading` 1.
  - `test_every_ruled_subjects_kill_bar_deflates_at_its_declared_count` patches `a1_kill_bar` on the build's module and on `subject_core`, so the arm-A bar that `_b4_arm_a_bar` calls from `subject_core` is still counted.
  - `moved.py` prints `moved 13, found 13, changed 0, entries moved 0, found 0`; the hash diff exits 0; `…` passes; Step 1's counts and durations hold.
- [ ] **Steps 3–7: Commits 2–6, one family a commit, in the order b1, b2, b3, b4, p1.** Each cuts that family's statements and literal entries verbatim. The family module imports from `subject_core` and the library, never from `cli.research.subjects`.
  - `CEILING` goes 293 → 232 → 108 → 65 → 29 → 22.
  - `FROZEN_SUBJECTS` loses the family's names: 8, 20, 6, 5, then 4, leaving the three staying ones.
  - `SUBJECT_MODULES` gains the new module, and `tests/test_registry_replay.py`'s docstring list gains its path.
  - The family's tests are re-pointed by census section 4. A `subjects.<name>` reference goes to the module of definition. A `monkeypatch.setattr(subjects, "<name>", …)` goes to each module `.tmp/author/census3.out` lists as reading that name on the patched subject's path. The names read in more than one module: `_capturing_union` in b1–b4 and p1; `a1_kill_bar` in `subject_core` and b1–b4; `benchmark_4h_net_of_cost` in `subject_core`, b1, b2 and p1; `max_drawdown` and `net_of_cost_verdict` in b1–b4.
  - After each commit, `moved.py` prints `changed 0` with every count equal to its pair; the hash diff exits 0; `…` passes; Step 1's counts and durations hold.
- [ ] **Step 8: Probes**, each through its own case in `tests/test_research_subjects_frozen.py` or the contract.
  - **`CEILING` at 22**: `--file cli/research/subjects.py --control 's/^def required_relpaths(/_PROBE_A = 1\n_PROBE_B = 2\ndef required_relpaths(/' --mutation 's/^def required_relpaths(/_PROBE = 1\ndef required_relpaths(/'`, probe `…frozen.py::test_the_frozen_module_binds_no_new_top_level_name`.
  - **`FROZEN_SUBJECTS` without the moved names**: `--file cli/research/subjects.py`. The control adds `"probe-new": None,` as the literal's first entry; the mutation adds `"b1-conditioning": None,` there. Probe `…::test_the_frozen_module_registers_no_new_subject`.
  - **`SUBJECT_MODULES` naming the four**: `--file tests/test_research_subjects_contract.py`. At ten modules the tuple passes 132 columns, so `ruff format` writes it one module a line. The control `'/^SUBJECT_MODULES = ($/,/^)$/{/^    subject_core,$/d}'`; the mutation `'/^SUBJECT_MODULES = ($/,/^)$/{/^    subjects_b1,$/d}'`. Probe `…contract.py::test_the_contract_names_every_subject_module`.
  - **The deflation case's `subject_core` patch**: `probe skipped: slow case`. 19 of `test_every_ruled_subjects_kill_bar_deflates_at_its_declared_count`'s 22 cases are in `tests/slow-cases.txt`, every `b3-*` and `b4-*` among them. The probe it would take: `--file cli/research/subject_core.py --control 's/^def _b4_arm_a_bar(/def _b4_arm_a_bar_gone(/' --mutation '/^def _b4_arm_a_bar(/,/^def /s/        n_trials=n_trials,/        n_trials=1,/'`, through `[b4-ratio-legs]`.
  - The empty commit follows.
- [ ] **Step 9 (the controller): The move proof on the data**, at the branch's tip, clean.
  - Link `ohlc-full`, `ohlc-15m`, `derivatives-funding`, `derivatives-oi`, `liquidations-daily`, `ohlc-rolling` and `liquidations-frozen`.
  - With `R=tests/test_registry_replay.py::test_every_record_past_47_replays_at_head`, one background run: `ZCRYPTO_RERUN_SLOW=1 uv run pytest tests/test_research_subjects_frozen.py tests/test_research_control.py tests/test_b1_records_reproduce.py "$R[trial-48]" … "$R[trial-64]" "$R[reading-1]" … "$R[reading-6]" -n 8 --dist worksteal -q -p no:cacheprovider --basetemp=.tmp/controller/pt > .tmp/controller/move-proof.log 2>&1; echo "rc=$?" >> .tmp/controller/move-proof.log`.
  - Node ids, never `-k`: `reading-1` would select readings 10–12, whose sets are not linked.
  - The 23 replays are records 48–64 and readings 1–6. By the listed durations they take at most about 8000 s of worker time, so about 1000 s of wall time over 8 workers, plus the pins; reading 5's 549 s is the longest single case.
  - Expected: `rc=0`, every case passed, nothing skipped. A failure is a code fault of Steps 2–7, fixed by a new commit, and the step runs again.
  - Then unlink the seven and read `ls -A data`.

### Task 2: the cost keywords of the family builds (spec D3, D7, D9)

**Files:**
- Modify: `cli/research/subject_core.py`, `subjects_b1.py` … `subjects_b4.py`, `subjects_p1.py`, `subjects_c3.py`, `subjects_s1.py`, `subjects_r1.py` and `cli/alpha/coin_ranking.py`.
- Create: `tests/test_research_cost_keywords.py`.

**Interfaces:**
- Every function `.tmp/author/census2.out` lists on an in-scope build's path gains the keyword-only parameter its cost site reads, its default the registered name, and passes it down to each callee on that list.
- The keywords:
  - `cost_per_side: float = _B1_COST_PER_SIDE` on the B1 sites, `= _B2_COST_PER_SIDE` on the B2, B3, B4 and C3 sites;
  - `config: CrossfreqSystemConfig = _RECORD44_CONFIG` on `_crossfreq_book` and the S1 sites;
  - `config: CombinedSystemConfig = _RECORD33_CONFIG` on `_build_combined`;
  - `combined_config: CombinedSystemConfig = _RECORD33_CONFIG` on C3's `_c3_reentry_benchmark` path;
  - `basis: CrossfreqSystemConfig = _P1_REPRICE_CONFIG` and `registered: CrossfreqSystemConfig = _RECORD44_CONFIG` on `_build_p1_reprice`;
  - `futures_cost: float = _S1_FUTURES_COST` on the S1 sites;
  - `fee: float = FEE` on `coin_ranking.net_by_coin` and R1's `_r1_side`, `_r1_results` and `_build_r1`; `_r1_side` charges `fee * b.traded`, and `_r1_results` passes `fee=fee` to its two `_r1_side` calls and to each of its three `cr.net_by_coin` calls.
- Each build entry point takes them after its five positional parameters, `(reader, dataset, window, as_of=None, accept_holes=False, *, …)`.
- A stress rung stays a multiple of the keyword, as the site multiplied the literal: `1.5 * cost_per_side`, `stress * cost_per_side` in `_b4_net`, the carry rate `stress * _B4_CARRY_RATE` unchanged.
- The census2 paths, by record:
  - 33: `_build_combined`;
  - 45, 46: `_b1_metrics`;
  - 48: `_b1_hourly_rv_arm_a`, `_b1_hourly_rv_metrics`;
  - 49: `_b1_volume_arm_a`, `_b1_volume_metrics`;
  - 50: `_b1_hourly_exit_arm_a`, `_b1_hourly_exit_metrics`;
  - 51: `_b2_full_arm_a_bar`, `_b2_full_metrics`;
  - 52, 53, 54, 57: `_b2_overlay_arm_a_bar`, `_b2_overlay_metrics`;
  - 55, 56: `_b2_overlay_arm_a_bar`, `_b2_reentry_metrics`;
  - 58: `_b4_arm_a_bar`, `_b4_net`, via `_b4_metrics`;
  - 60, 61: `_b4_arm_a_bar`, `_b4_net`, via `_b3_metrics`;
  - 62: the same, via `_b3_metrics` and `_b3_overlay_metrics`;
  - 64: `_build_p1_reprice`;
  - 65: `_c3_reentry_benchmark` and `_c3_reentry_net`, via `_c3_reentry_arm_a_bar`, `_c3_reentry_metrics` and `_build_c3_asopr_reentry`;
  - 67, 68: `_s1_books`, `_s1_futures`, `_s1_held`, `_s1_margin`, `_s1_metrics`, `_s1_nets`, `_s1_side` and `_s1_turnover` read a cost, and `_build_s1_short_futures`, `_build_s1_hold_futures`, `_s1_hold_metrics`, `_s1_shape` and `_s1_trial_1` pass it down;
  - 69: `_r1_side`, via `_r1_results` and `_build_r1`.
- Each callee between an entry point and a listed site passes the keyword too. A pre-flight or reading subject the scope does not name keeps reading its constant.
- `tests/test_research_cost_keywords.py`: `ENTRY_POINTS: dict[int, tuple[Callable, Callable[[Path, Subject], tuple[Path, datetime]], Callable[[], dict]]]`, record id to the build, its contract fixture writer in `_CONTRACT_DATASETS`' shape, and the maker column's keywords. The keywords are computed when called, before any patch: the configs from Global Constraints' Tier 6 rates; S1 with `futures_cost=0.002275`; R1 with `fee=0.000275`; 64 with `registered=_RECORD44_CONFIG` passed explicitly. Its 22 ids: 33, 45, 46, 48–58, 60–62, 64, 65, 67, 68, 69.
- [ ] **Step 1: The failing tests**, in `tests/test_research_cost_keywords.py`, each parametrized over `ENTRY_POINTS`.
  - `test_a_builds_cost_keyword_reaches_every_site_it_charges`: the build at the explicit maker keywords is computed once. The poison is then applied: every name of the closed cost list, on every module of `SUBJECT_MODULES` and `cli.portfolio.record43_book`, `cli.portfolio.record44_legs` and `cli.alpha.coin_ranking` that binds it, is set to its poisoned value. So is every default of every function those modules bind, defined there or imported (`build_crossfreq_system_fast` and `build_combined_system` among them), in `__kwdefaults__` and, by `__code__.co_varnames`, in `__defaults__`, whose parameter is named `cost_per_side`, `config`, `combined_config`, `basis`, `futures_cost`, `fee` or `stress_extra` and holds a float, a `CrossfreqSystemConfig` or a `CombinedSystemConfig`. `CrossfreqSystemConfig.__init__.__defaults__` is poisoned as the contract's defaults-move case moves it. A float becomes `0.25`; a `CrossfreqSystemConfig` becomes `replace(c, fee_per_side=0.25, spread_per_side=0.25)`; a `CombinedSystemConfig` becomes `replace(c, spot_fee_per_side=0.25)`. The build again at the same keywords equals the first, `==`.
  - `test_a_builds_cost_keyword_moves_its_metrics`: the build at the maker keywords differs from the build at its defaults in at least one key.
  - Run `uv run pytest tests/test_research_cost_keywords.py …`: every case fails with `TypeError` on an unexpected keyword.
- [ ] **Step 2: Commit 1, the B families' and P1's keywords** (`subject_core`, `subjects_b1.py` … `subjects_b4.py`, `subjects_p1.py`). The hash diff exits 0; the cases for 33, 45, 46, 48–58, 60–62 and 64 pass, and the rest are marked `xfail(strict=True)` with the reason "keyword in the next commit".
- [ ] **Step 3: Commit 2, C3's, S1's and R1's keywords**, `coin_ranking.net_by_coin` with them, the xfail marks removed. The hash diff exits 0; every case passes; `…` passes. Slow cases join `tests/slow-cases.txt`.
- [ ] **Step 4: Probes.**
  - **The keyword's reach**: `--file cli/research/subjects_r1.py --control 's/^def _build_r1(/def _build_r1_gone(/' --mutation '/^def _r1_results(/,/^def /s/fee=fee/fee=cr.FEE/'`, probe `tests/test_research_cost_keywords.py::test_a_builds_cost_keyword_reaches_every_site_it_charges[69]`. The mutated calls read the poisoned `cr.FEE`.
  - **A dropped keyword's float default**: the same file and control, `--mutation '/^def _r1_results(/,/^def /s/, fee=fee)/)/'`, the same probe. The mutated `_r1_side` and `cr.net_by_coin` calls fall back on their `fee` defaults, floats the poison sets to 0.25.
  - **A config-valued cost name**: `--file cli/research/subjects_p1.py --control 's/^def _build_combined(/def _build_combined_gone(/' --mutation '/^def _build_combined(/,/^def /s/config=config)/config=_RECORD33_CONFIG)/'`, probe `…::test_a_builds_cost_keyword_reaches_every_site_it_charges[33]`. The mutated builder call reads the poisoned `subjects_p1._RECORD33_CONFIG` by name.
  - The poison sets values on two paths, module names and function defaults, each holding a float, a `CrossfreqSystemConfig` or a `CombinedSystemConfig`, and each of the six has its probe: float names, the reach probe above and Task 3's `[34]`; `CombinedSystemConfig` names, the probe above this line; `CrossfreqSystemConfig` names, Task 3's `[47]` on `_crossfreq_book`; float defaults, the `_r1_results` probe; `CrossfreqSystemConfig` defaults, Task 3's `[47]` on `_twelve_leg_identity`; `CombinedSystemConfig` defaults, Task 4's `[tier6-33]`. `CrossfreqSystemConfig.__init__`'s own defaults, which the poison also sets, have none: once Task 3 moves record 43's and 44's call-time `CrossfreqSystemConfig()` into their `config` defaults, no body in the listed modules builds one for its cost.
  - **The keyword moves the figures**: `--file cli/research/subjects_p1.py --control 's/^def _build_combined(/def _build_combined_gone(/' --mutation '/^def _build_combined(/,/^def /s/config=config)/config=_RECORD33_CONFIG)/'`, probe `…::test_a_builds_cost_keyword_moves_its_metrics[33]`. The mutated build charges the registered cost whatever its keyword. Record 33's case builds in about a second; a B2 id's builds are the contract's slow cases.
  - The empty commit follows.

### Task 3: the seven earlier records' hooks (spec D8, D9)

**Files:**
- Modify: `cli/portfolio/record43_book.py`, `cli/portfolio/record44_legs.py`, `cli/research/subjects_p1.py`, `cli/research/subjects_b1.py`, `tests/test_portfolio_builder.py`, `tests/test_record43_book.py`, `tests/test_record44_legs.py`, `tests/test_b1_records_reproduce.py`, `tests/test_record47_identity.py`, `tests/test_research_cost_keywords.py` and `tests/research_family_fixtures.py`.

**Interfaces:**
- **Record 33**, `cli/research/subjects_p1.py`: `_combined_result(reader, dataset, window, as_of=None, accept_holes=False, *, config=_RECORD33_CONFIG) -> CombinedSystemResult` is `_build_combined`'s read and build, lifted. `_build_combined` returns its same five keys from it.
- **Record 34**, `cli/portfolio/record43_book.py`, beside `a1_offset_mean_book`:
  - `record34_kill_bar(daily_ts, daily_prices, *, var_trials: float, cost_per_side: float = COST_PER_SIDE, stress_extra: float = 0.003, combined_config: CombinedSystemConfig = CombinedSystemConfig()) -> dict` is the composition of `tests/test_portfolio_builder.py:140` lifted whole: its cadence, read as `A1_CADENCE` (7), `a1_kill_bar(n_trials=33, mean_block=17, seed=42, decisive_start=230, n_resamples=2000)`, and the slices that skip 2013 and 2026. Its benchmark is `build_combined_system(daily_prices, config=combined_config).benchmark_net_of_cost`. It returns each of record 34's 19 registry keys that the bar's result and the book give.
  - `record34_var_trials(*, registry_path: Path = REGISTRY_PATH) -> float` is the pin's `statistics.variance(pps[:32])`.
- **Record 43**, `cli/portfolio/record43_book.py`:
  - `cost_per_side: float = COST_PER_SIDE`, keyword-only after a `*` as every cost keyword is (D7), on `net_of_cost`, `build_b_sleeve`, `a1_offset_mean_book`, `build_a2_sleeve`, `stressed_ungoverned`, `stressed_governed_net`, `stressed_sharpe` and `rederive_record43_book`.
  - `config: CrossfreqSystemConfig = CrossfreqSystemConfig()`, keyword-only after a `*`, on `record44_stress_axis`.
  - On `rederive_record43_book` also `combined_config: CombinedSystemConfig = CombinedSystemConfig()`, `incumbent: tuple[float, float] | None = (RECORD33_SHARPE, RECORD33_MAXDD)` and `var_trials: float | None = None`.
  - The function makes one `builder = build_combined_system(daily_prices, config=combined_config)`. Its B-sleeve check reads `builder.benchmark_net_of_cost`. `incumbent=None` takes record 33's Sharpe (365 a year) and max drawdown from `builder.net_of_cost`. They are returned as `record33_sharpe_full` and `record33_maxdd`, record 43's own key names, and both criteria compare against them.
  - Every QA assert that compares with a registered literal runs only when `cost_per_side == COST_PER_SIDE`: 1.2455, 1.3798, the A2 arms, `QA_BENCH_4H`, and the expansion band. Its measured value is returned under `qa` at every cost. The builder elementwise check and the weight-engagement asserts run at every cost.
  - `per_period_sharpe_4h`, the governed net's per-period Sharpe, joins the returned keys; with `var_trials` given, so does `dsr`, `deflated_sharpe_ratio(per_period_sharpe_4h, n, 3, var_trials)`. Record 43's SPA grid and worst slice are not ported.
- **Record 44**, `cli/portfolio/record44_legs.py`: `rederive_record44_legs(..., *, var_trials, config: CrossfreqSystemConfig = CrossfreqSystemConfig(), n_trials: int = N_TRIALS_IN_FAMILY)` builds at `config`. Its DSR deflates at `n_trials`: the `dsr` call's `N_TRIALS_IN_FAMILY` becomes `n_trials`. It also returns `maxdd` and `maxdd_pre_governor` of the book.
- **Records 45, 46**, `cli/research/subjects_b1.py`: `_b1_record_matrix(m: dict) -> str` is `tests/test_b1_records_reproduce.py`'s `_matrix`, moved; the test imports it.
- **Record 47**, `cli/research/subjects_p1.py`: `_twelve_leg_identity(reader, dataset, *, config: CrossfreqSystemConfig = _RECORD44_CONFIG) -> dict`.
  - It reads the 24 files `f"{symbol}/{interval}.parquet"` for `symbol in PAIR_KEYS`, `interval in (1440, 240)` through `reader.read_series(dataset, …)`. It hands each `(frame["ts"].to_list(), frame["close"].to_list())` to `select_model_inputs`, and builds `build_crossfreq_system_fast(..., config=config)` and `_crossfreq_book(reader, dataset, None, config=config)`.
  - It returns the 0/1 keys `g1_grids`, `g2_book`, `g4_btc_legs_zero` and `criterion_identity` (all three). It also returns `governed_net_max_abs_diff_vs_record44`, `ungoverned_net_max_abs_diff_vs_record44`, `eur_targets_max_abs_diff_vs_record44`, `n_bars_compared_4h`, `n_target_rows_compared`, `daily_union_bars`, `h4_union_bars`, `cap_breach_bars` and `governor_engaged_bars`.
  - G2 at a column compares the two paths with each other, the registered integers being the control's. G3 follows from G2, the same function over equal series, so record 44's legs are taken once, on the book's path.
- The docstrings these changes make false are corrected in the commit that changes each: `stressed_ungoverned`'s formula reads `noc[k] - turn[k] * cost_per_side * (m - 1)`; `record44_stress_axis` builds "from the committed builder at `config`, the registered one by default"; `rederive_record44_legs` builds at `config` and its "the own-series `cost_stress_*` and `maxdd*` legs are not among them" loses `maxdd*`; and `_b1_record_matrix` keeps "docs/specs/00045's decision matrix, the from-2016 read primary", without "the test's check, no subject's rule".
- [ ] **Step 1: The failing tests.**
  - `tests/test_research_cost_keywords.py::test_record44s_dsr_deflates_at_the_count_it_is_given`, on record44-crossfreq's `_declared_series` fixture read through `_crossfreq_inputs`. `record44_legs.benchmark_4h_net_of_cost` and `record44_legs.reality_check_pvalue` are stubbed as `tests/test_portfolio_repricing.py`'s recorders stub them, and `record44_legs.deflated_sharpe_ratio` is a recorder `(sr, n_obs, n_trials, var_trials)` returning 0.5 that records its third argument. Record 44's `dsr` call stays positional, so Step 4's count probe matches it. `rederive_record44_legs(…, var_trials=a1_family_var_trials_4h(), n_trials=5)` hands the recorder the count 5 and returns 0.5 as `dsr`. The stubs keep it at about a second, where the unstubbed build is a slow case.
  - `tests/test_record43_book.py::test_record43s_registered_anchors_are_asserted_at_the_registered_cost_alone`, on a synthetic daily and 4h set its own helper writes. At the default cost `rederive_record43_book` raises `AssertionError` naming the daily benchmark anchor. At `cost_per_side=0.0031999999999999997`, `combined_config` at the same spot fee and `incumbent=None` it returns, its `qa["b_sleeve_daily_sharpe"]` a float, and `record33_sharpe_full` equals the Sharpe of `build_combined_system(daily_prices, config=combined_config).net_of_cost` at 365.
  - `tests/test_research_cost_keywords.py`'s `ENTRY_POINTS` gains 34, 43, 44 and 47, and 33 moves to `_combined_result`, with fixtures of `_declared_series` shape. The 12-symbol one, `_twelve_symbol_series(tmp_path, subject) -> tuple[Path, datetime]` in `tests/research_family_fixtures.py` beside `_declared_series`, adds `ETH/BTC` and `SOL/BTC` files at both grids. 34's, 43's and 44's functions take price lists, so each entry's build loads them from the reader and calls the function on them: 34's with `_capturing_union(reader, dataset, 1440, None, None, False)`, 43's and 44's with `_crossfreq_inputs(reader, dataset, None)`, both of `subject_core`. The 43 case passes the maker cost, where no registered anchor is asserted.
  - The data pins are tightened:
    - `test_trial34_verdict_regression` calls `record34_kill_bar` and asserts each returned key at its stored precision, by `test_b1_records_reproduce.py`'s `_DECIMALS` rule;
    - `test_record43_stage1_reproduces_the_registered_row` passes `var_trials=a1_family_var_trials_4h()` and asserts `dsr` and `per_period_sharpe_4h` at their stored precision;
    - `test_record44_legs_reproduce_the_registered_basis` asserts `maxdd` and `maxdd_pre_governor` at theirs;
    - `test_the_twelve_leg_engine_path_is_record44_crossfreqs_book_on_the_ten_eur_legs` calls `_twelve_leg_identity(ObservedReader(_DATA_ROOT), "ohlc-full")`, asserts its figures as the test asserts them now, and asserts that each observed `(ts, closes)` equals `read_store_series`'s over the same file.
  - Each data pin skips here, `data/` being empty.
  - `uv run pytest tests/test_record43_book.py tests/test_research_cost_keywords.py …` fails: a file that names a function Steps 2–3 define at its top level, `tests/test_research_cost_keywords.py`'s `ENTRY_POINTS` among them, errors at collection, and every other file fails on its new cases alone.
- [ ] **Step 2: Commit 1, `record43_book.py` and `record44_legs.py`.** The non-data cases pass; the hash diff exits 0.
- [ ] **Step 3: Commit 2, `subjects_p1.py` and `subjects_b1.py`** (`_combined_result`, `_twelve_leg_identity`, `_b1_record_matrix`), with the tests that call them. The hash diff exits 0; `…` passes.
- [ ] **Step 4: Probes.**
  - **The anchors at the registered cost alone**: `--file cli/portfolio/record43_book.py --control 's/^def rederive_record43_book(/def rederive_record43_book_gone(/' --mutation 's/if cost_per_side == COST_PER_SIDE:/if False:/'`, probe `tests/test_record43_book.py::test_record43s_registered_anchors_are_asserted_at_the_registered_cost_alone`.
  - **The reach on the lifted record 34**: `--file cli/portfolio/record43_book.py --control 's/^def record34_kill_bar(/def record34_kill_bar_gone(/' --mutation '/^def record34_kill_bar(/,/^def /s/\* stress_extra/* 0.5 * COST_PER_SIDE/'`, probe `tests/test_research_cost_keywords.py::test_a_builds_cost_keyword_reaches_every_site_it_charges[34]`. The mutated site reads the poisoned `COST_PER_SIDE`.
  - **Record 33 at the column inside 43**: the same file, the control `s/^def rederive_record43_book(/def rederive_record43_book_gone(/`, the mutation `/^def rederive_record43_book(/,/^def /s/build_combined_system(daily_prices, config=combined_config)/build_combined_system(daily_prices)/`, probe `tests/test_record43_book.py::test_record43s_registered_anchors_are_asserted_at_the_registered_cost_alone`. The mutated builder runs at the registered config, and the B-sleeve elementwise check raises at the column's cost.
  - **The reach inside record 43**: `probe skipped: slow case`, its case two `rederive_record43_book` builds. The probe it would take: the same file and control, the mutation `/^def rederive_record43_book(/,/^def /s/net_of_cost(pos, h4_returns, n_4h, cost_per_side=cost_per_side)/net_of_cost(pos, h4_returns, n_4h)/`, through `tests/test_research_cost_keywords.py::test_a_builds_cost_keyword_reaches_every_site_it_charges[43]`. The mutated sleeve nets fall back on `net_of_cost`'s poisoned default.
  - **47's count at its DSR**: `--file cli/portfolio/record44_legs.py --control 's/^def rederive_record44_legs(/def rederive_record44_legs_gone(/' --mutation 's/deflated_sharpe_ratio(per_period, len(book), n_trials, var_trials)/deflated_sharpe_ratio(per_period, len(book), N_TRIALS_IN_FAMILY, var_trials)/'`, probe `tests/test_research_cost_keywords.py::test_record44s_dsr_deflates_at_the_count_it_is_given`.
  - **A dropped config's `CrossfreqSystemConfig` default**: `--file cli/research/subjects_p1.py --control 's/^def _twelve_leg_identity(/def _twelve_leg_identity_gone(/' --mutation '/^def _twelve_leg_identity(/,/^def /s/_crossfreq_book(reader, dataset, None, config=config)/_crossfreq_book(reader, dataset, None)/'`, probe `tests/test_research_cost_keywords.py::test_a_builds_cost_keyword_reaches_every_site_it_charges[47]`. The mutated book falls back on `_crossfreq_book`'s poisoned `config` default. If `--durations=0` shows the case at 10 s or more, its line reads `probe skipped: slow case`.
  - **A `CrossfreqSystemConfig` cost name**: `--file cli/research/subject_core.py --control 's/^def _crossfreq_book(/def _crossfreq_book_gone(/' --mutation '/^def _crossfreq_book(/,/^def /s/config=config)/config=_RECORD44_CONFIG)/'`, the same probe, under the same 10 s condition. The mutated builder call reads the poisoned `subject_core._RECORD44_CONFIG` by name.
  - The data pins are probed in Step 7.
  - The empty commit follows.
- [ ] **Step 5:** `tests/test_research_cost_keywords.py`'s new slow cases join `tests/slow-cases.txt`.
- [ ] **Step 6:** `ls -A data` prints `.gitignore`.
- [ ] **Step 7 (the controller): The seven's pins on the data, at the registered cost.**
  - Link `ohlc-full` and `ohlc-15m`.
  - One background run: `ZCRYPTO_RERUN_SLOW=1 uv run pytest` over the node ids below, `-n 8 --dist worksteal -q -p no:cacheprovider --basetemp=.tmp/controller/pt --durations=0`, into `.tmp/controller/pins.log`.
    - `tests/test_research_control.py::test_record33_combined_reproduces_record_33s_sharpes_and_cap_breaches` and `::test_the_committed_loading_path_reproduces_record_44s_figures_and_slice`;
    - `tests/test_portfolio_builder.py::test_frozen_figures_regression` and `::test_trial34_verdict_regression`;
    - `tests/test_record43_book.py::test_record43_stage1_reproduces_the_registered_row` and `::test_both_books_reproduce_every_registered_cost_stress_anchor`;
    - `tests/test_record44_legs.py::test_record44_legs_reproduce_the_registered_basis`;
    - `tests/test_b1_records_reproduce.py::test_the_b1_subject_reproduces_its_record`;
    - `tests/test_record47_identity.py::test_the_twelve_leg_engine_path_is_record44_crossfreqs_book_on_the_ten_eur_legs`;
    - `tests/test_crossfreq_system.py::test_frozen_figures_regression`.
  - Expected `rc=0`, every case passed, nothing skipped.
  - A key the tightened 34, 43 or 44 pin cannot reproduce at its stored precision is not read (D8). Its name and the assertion line go into the SDD ledger as a Step 7 drop; it leaves the pin by a fix commit, and Task 4's `READ_KEYS` takes it out; the run goes again.
  - The Step 7 drops, or `none`, are the SDD ledger's input to Task 4's dispatch.
  - The data probes, on this tree with the two sets still linked (`data/.gitignore` ignores the links, so the tree reads clean), each through its own case. The tightened 43 and 44 pins are slow-listed, so their line is `probe skipped: slow case`. Each probe is a foreground call when it ends inside 600 s, else a background one:
    - `--file cli/portfolio/record43_book.py --control 's/^def record34_kill_bar(/def record34_kill_bar_gone(/' --mutation '/^def record34_kill_bar(/,/^def /s/A1_CADENCE/6/g'` through `tests/test_portfolio_builder.py::test_trial34_verdict_regression`;
    - `--file cli/research/subjects_p1.py --control 's/^def _twelve_leg_identity(/def _twelve_leg_identity_gone(/' --mutation '/^def _twelve_leg_identity(/,/^def /s/== 0\.0/== 1.0/'` through the identity test.
    - Their verdicts go into an empty commit.
  - Then unlink both sets and read `ls -A data`.

### Task 4: the 26 subjects, `tier6-<id>` (spec D4, D9, D10)

**Files:**
- Create: `cli/research/subjects_tier6.py` and `tests/test_research_tier6.py`.
- Modify: `cli/research/subjects.py` (one `**TIER6_SUBJECTS` entry, an import), `tests/test_research_subjects_contract.py` (`SUBJECT_MODULES`, `_CONTRACT_DATASETS`), `tests/test_registry_replay.py` (its docstring), `tests/test_research_cost_keywords.py` (`ENTRY_POINTS`), `tests/test_b1_records_reproduce.py` (its two subject names), `README.md` (the `--subject` row) and `tests/slow-cases.txt`.

**Interfaces:**
- Constants: `_SPEC = "docs/specs/00181-tier6-rerun-design.md"`; `_FIRST_UNREAD_BAR = datetime(2026, 4, 1, tzinfo=UTC)`; `SPOT_MAKER_FEE = 0.0012`, `SPOT_TAKER_FEE = 0.0025`, `FUTURES_TAKER_FEE = 0.000275`.
- `Column(NamedTuple)`: `name: str`, `"maker"` or `"taker"`, and `keywords: dict`, the keyword arguments of that record's build at that column.
- `columns(record_id: int) -> tuple[Column, ...]`: two for every id but 69, which has `("taker",)` alone. Every config in a column is a `dataclasses.replace` of its registered one with the fee alone moved; every float is that config's `cost_per_side`, or Global Constraints' S1 and R1 floats.
- `_price_files(record_id: int, dataset: str) -> list[tuple[str, str]]`, the price files its record's build reads:
  - 33–64, 67 and 68: `ohlc-full`'s `{a}/EUR/{i}.parquet` over the record's assets and intervals;
  - 45 adds `ohlc-15m`'s `{a}/EUR/15.parquet`;
  - 58 adds `ohlc-full`'s `ETH/BTC/240.parquet` and `SOL/BTC/240.parquet`;
  - 47: `ohlc-full`'s 24 `{symbol}/{interval}.parquet` of `PAIR_KEYS`;
  - 65: `ohlc-full`'s ten `{a}/EUR/1440.parquet`;
  - 69: `kraken-usd-daily/bars.parquet` and `kraken-futures-panel/marks.parquet`.
- `_refuse_late_price_bars(reader: ObservedReader, record_id: int, dataset: str, name: str) -> None` (D10) reads each price file through `reader.read_series(set, relpath)`, the same read the build makes, which the reader records once. On the first file whose `ts` reaches `_FIRST_UNREAD_BAR`, it raises `SubjectError(f"{name} over the full history: {set}/{relpath} holds a bar at {ts}, on or after 2026-04-01 00:00 UTC, past every registered record's returns")`.
- `RECORD_SUBJECTS: dict[int, str]`, the name of the record subject of 33, 45, 46 and D1's 19 of 48–69, 22 keys, one a line as `ruff format` writes it. "Its record subject" and "the record's build" below mean the subject it names, and no other line of the module names a record's subject. For 33 that subject gives `tier6-33` its seeds, intervals and assets alone; 33's build, like 34's, 43's, 44's and 47's, is its function in the call list below. 34, 43, 44 and 47 have no record subject.
- `TIER6_SUBJECTS: dict[str, Subject]`, 26 entries `tier6-<id>`: `spec=_SPEC`; `verdict`, `no_verdict`, `incumbent`, `family` and `n_trials` are `None`; `seeds` is its record subject's, or `()`; `intervals` and `assets` are its record's. Those are its record subject's for 33, 45, 46 and 48–69; for 34 `(1440,)`; for 43, 44 and 47 `(1440, 240)`; the ten EUR assets for all four.
- The `tier6-<id>` build refuses a window with `SubjectError(f"{_b2_over(name, window)}: it reads each record's full history; drop --window")`, and an as-of the same way. It calls `_refuse_late_price_bars` before any build. It then calls the record's build at each column, one reader for all. An inner `SubjectError` is raised again as `f"{_b2_over(name, None)}: {exc}"`.
- `READ_KEYS: dict[int, frozenset[str]]`, the figures a reading reads of its record at each column (D8):
  - 33: the nine its bullet below names;
  - 34: every key `record34_kill_bar` returns;
  - 43: every key `rederive_record43_book` returns under `incumbent=None` and a `var_trials` but `stress_axis` and `qa`, with `cost_stress_1_5x_sharpe_ann` and `cost_stress_2x_sharpe_ann`;
  - 44: every key `rederive_record44_legs` returns but `worst_slice_relative`, with the two stress Sharpes, `incumbent_trial43_sharpe` and `incumbent_trial43_maxdd`;
  - 47: every key `_twelve_leg_identity` returns, and every key `rederive_record44_legs` returns but `worst_slice_relative`;
  - 45, 46 and 48–69: the record subject's `metric_keys`;
  - less, for 34, 43 and 44, each key the SDD ledger lists as a Task 3 Step 7 drop, which Task 4's dispatch carries.
- `leg_keys(id)` is `frozenset(name for name, _ in LEGS[id])`, and `metric_keys` is `frozenset(f"{column.name}_{key}" for column in columns(id) for key in READ_KEYS[id] | leg_keys(id))`. Every value is a finite int or float.
- What each build calls, a closed list (`c`: the column's spot cost; `spot(f)`: `replace(_RECORD44_CONFIG, fee_per_side=f)`; `comb(c)`: `replace(_RECORD33_CONFIG, spot_fee_per_side=c)`). Every cost and config a build passes is read from its column's `keywords`, which `columns()` computes, never rebuilt in the build. `…` is the reader and dataset, and for 34, 43 and 44 their price lists, loaded once for both columns as Task 3's `ENTRY_POINTS` loads them:
  - 33: `_combined_result(…, config=comb(c))`. It reads record 33's own names — `sharpe_full` (the net's Sharpe at 365), `benchmark_sharpe_full`, `cap_breach_bars`, `max_drawdown` — plus `governor_rung_bars_1_0`, `governor_rung_bars_0_5` and `governor_rung_bars_0_25`, `per_period_sharpe`, the net's per-period Sharpe as `_build_combined` computes it, and `dsr`, `deflated_sharpe_ratio` of the net at n=1 with `var_trials=0.0`; neither of the last two has a registered figure behind it, which Task 6 Step 2's note and Task 7 Step 2 say. Its legs: `leg_max_drawdown_within_budget` (≤ 0.15) and `leg_sharpe_at_or_above_benchmark` (the benchmark at the same column).
  - 34: `record34_kill_bar(…, cost_per_side=c, stress_extra=0.5 * c, combined_config=comb(c), var_trials=record34_var_trials())`. Its legs are `dsr_pass`, `spa_pass`, `cost_stress_pass` and `worst_slice_relative_pass`.
  - 43: `rederive_record43_book(…, cost_per_side=c, combined_config=comb(c), incumbent=None, var_trials=a1_family_var_trials_4h())`, and `stressed_sharpe(result["stress_axis"], cost_multiplier=m, cost_per_side=c)` for m in 1.5 and 2.0 as `cost_stress_1_5x_sharpe_ann` and `cost_stress_2x_sharpe_ann`. Its legs are `criterion_dd_aware` and `criterion_sharpe_primary`, against record 33 at the column.
  - 44: `rederive_record44_legs(…, var_trials=a1_family_var_trials_4h(), config=spot(f))`, and `axis = record44_stress_axis(…, config=spot(f))` with `stressed_sharpe(axis, cost_multiplier=m, cost_per_side=c)` for m in 1.5 and 2.0 as `cost_stress_1_5x_sharpe_ann` and `cost_stress_2x_sharpe_ann`. The incumbent is `rederive_record43_book(…, cost_per_side=c, combined_config=comb(c), incumbent=None)` at the same column, whose `ann_sharpe_noc` and `maxdd` are `incumbent_trial43_sharpe` and `incumbent_trial43_maxdd`. Its legs, spec 00038's two branches: `spa_pass` (`spa_p_decisive` and the five grid keys each < 0.05), `dsr_pass` (> 0.95), `worst_slice_relative_pass`, `cost_stress_pass` (the 1.5× Sharpe > 0), `criterion_dd_aware`, and `criterion_sharpe_primary`, the Sharpe ≥ the incumbent's with the four bar legs.
  - 45, 46: the record's build with `cost_per_side=c`. Its legs are `_b1_record_matrix`'s: `passes`, the from-2016 outperformance > 0, its SPA p < 0.05, the turnover cut ≥ 20.
  - 47: `_twelve_leg_identity(…, config=spot(f))` and `rederive_record44_legs(…, var_trials=a1_family_var_trials_4h(), config=spot(f), n_trials=5)`. Its legs are `g1_grids`, `g2_book` and `g4_btc_legs_zero`.
  - 48–58, 60–62: the record's build with `cost_per_side=c`.
  - 64: `basis=replace(_P1_REPRICE_CONFIG, fee_per_side=<the blend fee, or 0.0025>)`, `registered=_RECORD44_CONFIG`.
  - 65: `cost_per_side=c`, `combined_config=comb(c)`.
  - 67, 68: `config=spot(f)`, `futures_cost=0.002275`.
  - 69: `fee=0.000275`.
  - For 48–69 the legs are the comparisons of the record's own rule function, each a 0/1 `leg_<metric it reads>`.
  - Records 67 and 68 carry no per-period Sharpe, and 69 neither one nor a DSR: their builds return none (D4, D9).
- `LEGS: dict[int, tuple[tuple[str, Callable[[dict], bool]], ...]]`: each record's legs above, a predicate each over one column's figures, transcribed from the rule it names. A build stores `int(predicate(figures))` under each name. A leg that is a figure the record's own function returns (43's criteria, 47's G keys) is stored as that figure.
- `RULES: dict[int, Callable[[dict], str | None]]`, bound with that annotation, the rule a column's figures, prefix stripped, are judged by, each a function of the figures and never of the stored `leg_` keys, so it applies to the registry's own figures too:
  - 48–69: the record subject's `verdict`. For 67 and 68 it is called on the figures updated by `_S1_INSTRUMENT_AT_REGISTRATION`, bound as `_S1_INSTRUMENT_AT_REGISTRATION = {` with one key a line, as `ruff format` writes a literal past 132 columns: `arm_a_returns` to `RECORD_47_RETURNS`, `arm_a_ann_sharpe_noc` to `RECORD_47_SHARPE`, and `trial_1_contribution_pct_nav_yr` to `_S1_TRIAL_67_CONTRIBUTION`. So the instrument check keyed to the registered cost (`cli/research/subjects_s1.py`'s `_s1_verdict` and `_s1_hold_verdict`) is out of the word (D9).
  - 33: adopt if `max_drawdown` ≤ 0.15 and `sharpe_full` ≥ `benchmark_sharpe_full`, else reject.
  - 34: adopt if its four legs' predicates all hold on the figures, else reject.
  - 43: adopt if `criterion_dd_aware`; reject if neither criterion holds; `None` otherwise, the word then resting on its kill bar, which is not read.
  - 44: adopt if either criterion's predicate holds on the figures, else reject.
  - 45, 46: `_b1_record_matrix`.
  - 47: adopt if `criterion_identity`, else reject.
- `column_words(metrics: dict, record_id: int) -> dict[str, str | None]`: each column's word, from a reading's metrics.
- [ ] **Step 1: The failing tests**, in `tests/test_research_tier6.py`.
  - `test_the_columns_cost_what_the_spec_prints`: each record's columns give, exactly, Global Constraints' floats, its stress rungs computed as its build computes them.
  - `test_the_subjects_are_d1s_26_and_carry_no_rule`: `sorted(TIER6_SUBJECTS)` is the 26 ids. Each has `verdict`, `family` and `n_trials` `None`, and `spec` `_SPEC`. For 48–69, `RECORD_SUBJECTS[id]` is record `<id>`'s `invocation.subject` in `docs/reference/trial-registry.jsonl`, which the test reads itself; it fails on any 48–69 entry naming another record's subject.
  - `test_a_price_bar_from_the_first_of_april_is_refused_naming_its_file`, parametrized `("2026-04-01 00:00:00+00:00", refused)` and `("2026-03-31 23:59:59+00:00", read)`. On record 52's fixture, one price file's last bar is restamped. The message names `ohlc-test/ETH/EUR/240.parquet` and `2026-04-01`, and no build has run (`a1_kill_bar` patched to fail).
  - `test_the_price_check_reads_only_files_its_records_build_reads`, over the 26: on each record's contract fixture, the files of a reader that ran `_refuse_late_price_bars` alone are a subset, set by set, of a reader that ran the record's own build. For 48–69 the `ohlc-full` and `kraken-usd-daily` files `_price_files` lists at the record's dataset equal those sets' files in its registered block, and 69's `kraken-futures-panel` entry, `marks.parquet`, is among that set's.
  - `tests/test_research_cost_keywords.py`'s `ENTRY_POINTS`, its key type widened to `int | str`, gains the 26 `tier6-<id>`: each the subject's build, the writer `_CONTRACT_DATASETS` holds for it, and no keywords. So Task 2's two cases run over the tier6 layer's own calls. For a `tier6-` entry the poison case patches `subjects_tier6.columns` to return the columns computed before the poison, `subjects_tier6` being in `SUBJECT_MODULES`. The moves case asserts instead that the maker figures differ from the taker figures in at least one key, and `tier6-69`, one column, is not among its ids.
  - `test_record44s_dsr_deflates_at_the_count_it_is_given` gains the two tier6 builds that call `rederive_record44_legs`, under its stubs and recorder: `tier6-47`'s build on its contract fixture hands the recorder 5 at each column, and `tier6-44`'s hands it 4 at each. Its parts, measured on record44-crossfreq's fixture at 0.62 s for a stubbed `rederive_record44_legs` and 0.59 s for an engine path and book, put it under 10 s. If `--durations=0` shows it at 10 s or more, its probe line reads `probe skipped: slow case`.
  - `test_each_records_word_on_its_registered_figures_is_its_registered_verdict`, over the 26. The registry's metrics of each record are taken as one column's figures, the S1 override applied, which moves only the instrument keys (67's and 68's words stay `reject`). `RULES[id]` gives the registered verdict, except 43, whose rule gives `None` on its registered figures (DD-aware 0, Sharpe-primary 1).
  - `test_each_records_legs_on_its_registered_figures_are_its_registered_flags`, over 34, 43 and 44: `LEGS` over the registry's figures gives each flag the registry holds under the leg's name (`spa_pass`, `dsr_pass`, `cost_stress_pass`, `worst_slice_relative_pass`, `criterion_dd_aware`, `criterion_sharpe_primary`). Record 47's G keys are no registry key; its `criterion_identity` is read by the word case above.
  - `test_each_leg_flips_alone_and_the_word_follows_the_rule_function`, over the 26. Figures on which the rule gives its passing word are built per rule, the S1 instrument keys at their registered values. Each leg's figure is moved across its threshold alone; its predicate turns false. For 45, 46 and 48–69 the word equals the record's own function on the moved figures, `_b1_record_matrix` or the record subject's `verdict`, called by the test directly, never through `RULES`. For the other five it equals a literal table the test writes from each spec's rule text, calling no function of `subjects_tier6`:
    - 33: both legs on, adopt; either off, reject.
    - 34: the four legs on, adopt; any off, reject.
    - 43: both criteria on, adopt; `criterion_dd_aware` off, `None`; `criterion_sharpe_primary` off, adopt; both off, reject.
    - 44, two bases. The four bar legs and the Sharpe-primary branch on, the DD-aware off by its drawdown: adopt; any bar leg off, or the Sharpe below the incumbent's, reject. The DD-aware branch alone on, the Sharpe below the incumbent's within 0.02: adopt; its drawdown moved past the margin, reject.
    - 47: `criterion_identity` on, adopt; a G key off, with `criterion_identity`, their conjunction, off beside it, reject.
  - `test_the_s1_words_hold_off_the_registered_arm_a`: on figures every leg of 67's and 68's rule passes, with `arm_a_ann_sharpe_noc` 1.7 and `trial_1_contribution_pct_nav_yr` -0.3, `RULES[67]` and `RULES[68]` give the rule's passing word, while `_s1_verdict` and `_s1_hold_verdict` themselves give `None`.
  - `test_a_reading_metrics_words_are_its_columns_rules`: `column_words` over a synthetic reading gives each column's `RULES` word, and record 69's dict has `taker` alone.
  - The contract's `_CONTRACT_DATASETS` gains `tier6-<id>` → its record's fixture. 34, 43 and 44 take `_declared_series`; 47 takes Task 3's `_twelve_symbol_series`.
  - `tests/test_b1_records_reproduce.py`'s two cases take their subject names from `RECORD_SUBJECTS[45]` and `RECORD_SUBJECTS[46]`. Records 45 and 46 carry no `invocation`, so the data pin that reproduces each, one of Task 5's controls, is what ties each name to its record.
  - `SUBJECT_MODULES` gains `subjects_tier6`.
  - Run `uv run pytest tests/test_research_tier6.py tests/test_research_cost_keywords.py tests/test_b1_records_reproduce.py …`: each file errors at collection on the import of `cli.research.subjects_tier6`.
- [ ] **Step 2: The module, its merge, and the README row.**
  - The README row adds: "`tier6-33` … `tier6-69` (26 subjects, one per registered record: the record's own build run twice, at Kraken's sixth-tier spot fee as a maker and as a taker, futures at its sixth-tier taker fee, the spread allowance and every other cost as registered, each incumbent and benchmark read at the same fee; it refuses a window, an as-of and a price set holding a bar from 2026-04-01 on; it has no rule, so its run is kept with `--reading`)".
  - The replay docstring gains `cli/research/subjects_tier6.py`.
  - `uv run pytest tests/test_research_tier6.py tests/test_research_subjects_contract.py tests/test_research_cost_keywords.py -k tier6 -q -p no:cacheprovider --basetemp=.tmp/implementer/pt --durations=0` runs in parts, under 600 s each, split by id. Each case of 10 s or more joins `tests/slow-cases.txt`.
  - The hash diff exits 0 on the pre-existing names.
  - Then one commit, the full `…` passing.
- [ ] **Step 3: Probes.**
  - **D10's line**: `--file cli/research/subjects_tier6.py --control 's/^def _refuse_late_price_bars(/def _refuse_late_price_bars_gone(/' --mutation 's/^_FIRST_UNREAD_BAR = datetime(2026, 4, 1,/_FIRST_UNREAD_BAR = datetime(2026, 4, 2,/'`, probe `tests/test_research_tier6.py::test_a_price_bar_from_the_first_of_april_is_refused_naming_its_file`.
  - **The maker fee**: the same file, `--control 's/^def columns(/def columns_gone(/' --mutation 's/^SPOT_MAKER_FEE = 0.0012$/SPOT_MAKER_FEE = 0.0013/'`, probe `…::test_the_columns_cost_what_the_spec_prints`.
  - **The instrument check out of the word**: the same file, `--control 's/^RULES: /RULES_GONE: /' --mutation '/^_S1_INSTRUMENT_AT_REGISTRATION = {$/,/^}$/{/^    /d}'`, probe `…::test_the_s1_words_hold_off_the_registered_arm_a`. The mutated dict is empty, so arm A's registered figures no longer stand in.
  - **The tier6 layer's own cost**: the same file, `--control 's/^def columns(/def columns_gone(/' --mutation 's/\(_combined_result([^)]*\), config=[^)]*)/\1)/'`, probe `tests/test_research_cost_keywords.py::test_a_builds_cost_keyword_reaches_every_site_it_charges[tier6-33]`. It drops the column's config from 33's `_combined_result` call when the call sits on one line and the value holds no `)`, as `config=column.keywords["config"]` does. The mutated call falls back on `_combined_result`'s poisoned `config` default.
  - **43's stress rungs at the column's cost**: `probe skipped: slow case`, its case four `rederive_record43_book` builds. The probe it would take: the same file and control, `--mutation 's/\(stressed_sharpe([^)]*cost_multiplier=[^,)]*\), cost_per_side=[^)]*)/\1)/'`, through `…reaches_every_site_it_charges[tier6-43]`.
  - **The columns move the figures**: the same file, `--control 's/^def columns(/def columns_gone(/' --mutation 's/^SPOT_TAKER_FEE = 0.0025$/SPOT_TAKER_FEE = 0.0012/'`, probe `tests/test_research_cost_keywords.py::test_a_builds_cost_keyword_moves_its_metrics[tier6-33]`. The mutated taker column costs what the maker column does, so the two columns' figures are equal.
  - **The record a tier6 build reads**: the same file, `--control 's/^RECORD_SUBJECTS: /RECORD_SUBJECTS_GONE: /' --mutation 's/^    61: "b3-tilt-slow",$/    61: "b3-rank-tilt",/'`, probe `tests/test_research_tier6.py::test_the_subjects_are_d1s_26_and_carry_no_rule`. `b3-rank-tilt`, record 60's subject, shares 61's subject's metric keys, verdict and intervals, and record 60's registered block equals 61's.
  - **47's count at the tier6 build**: the same file, `--control 's/^def columns(/def columns_gone(/' --mutation 's/n_trials=5\([,)]\)/n_trials=4\1/'`, probe `tests/test_research_cost_keywords.py::test_record44s_dsr_deflates_at_the_count_it_is_given`. The mutation matches the call on one line or split one argument a line.
  - **The B1 names**: `probe skipped: slow case`, its cases the slow-listed, data-gated B1 pins. The probe it would take, on the data: the same file, `--control 's/^RECORD_SUBJECTS: /RECORD_SUBJECTS_GONE: /' --mutation 's/^    45: "b1-conditioning",$/    45: "b1-window-only",/'`, probe `tests/test_b1_records_reproduce.py::test_the_b1_subject_reproduces_its_record[record-45]`.
  - The empty commit follows.

### Task 5 (the controller): the reads, the controls and the hash (spec D5, D6)

- [ ] **Step 1: The reads.**
  - Task 7 Step 1's entry is committed first.
  - With `ls -A data` printing `.gitignore` alone, the reads run over `develop..HEAD`: `pre-review`, `review`, then `re-review` over each fix range. Each brief carries the hash rule.
  - The step goes on once they have closed with no Critical or Important open and `git diff --quiet <the tip the last read names> -- cli/ tests/ README.md docs/` exits 0.
  - **The return**: a stop at Step 3, or at Task 6 Step 2 while no Tier 6 line is appended, whose cause is code comes back here. Every link is unlinked and `ls -A data` read before a fix is dispatched. The fix range takes `pre-review`, then `review`, and `re-review` only over what `review` asks for. Then Step 3 runs again whole.
  - Once a Tier 6 line is appended, a stop at Task 6 Step 2 or 3 whose cause is code goes to the owner, and no fix is dispatched and nothing more is appended until the owner's word: a fix then would leave the landed lines on a path HEAD no longer runs (D6).
- [ ] **Step 2: The links.** Link the run's eight sets. Write `C=$(git rev-parse HEAD)` into the SDD ledger; `git status --short` prints nothing.
- [ ] **Step 3: The controls (D5)**, at `C`, one background run into `.tmp/controller/controls.log`, with `R=tests/test_registry_replay.py::test_every_record_past_47_replays_at_head` set in the same command, `ZCRYPTO_RERUN_SLOW=1 … -n 8 --dist worksteal --durations=0`, over:
  - the replays of the 19, `"$R[trial-<id>]"` for 48–58, 60–62, 64, 65 and 67–69;
  - readings 3, 4, 5, 6 and 10, whose code Tasks 1–2 touched and whose sets are linked;
  - Task 3 Step 7's eleven pin cases.
  - Expected: `rc=0`, `35 passed` (more if Task 3 added a pin case), nothing skipped. By the listed durations the 19 replays and four readings take 6715 s of worker time, and the six cases not listed at most 223.6 s each, so at most 8056.6 s, about 1007 s of wall time over 8 workers, plus the pins.
  - Readings 1 and 2 (`ohlc-rolling`, `liquidations-frozen`) and records 59 and 63 are proven on the data by Task 1 Step 9, where the move touched them, by the hash program for Tasks 2–4, and by the first nightly after the merge. Readings 7 and 9, which the move touches through `_ASSETS`, readings 8, 11 and 12, and record 66, whose `_crossfreq_book` Task 2 gives a keyword, by the hash program and the first nightly alone.
  - A failure whose cause is this branch's code goes by Step 1's return. One whose cause is not leaves its record out of the run, and the SDD ledger takes its failing test and result line for D11. From there on each "26" of Tasks 6 and 7 counts the records the run keeps, as the SDD ledger lists them.
- [ ] **Step 4: The hash (D6).** `git status --short` prints nothing. `sha256sum docs/specs/00181-tier6-rerun-design.md` is pasted into the SDD ledger. From here the spec is immutable, and a fix that would change it goes to the owner.

### Task 6 (the controller): the 26 readings, once each (spec D1, D4)

- [ ] **Step 1: The develop check**, each command its own call: `git fetch origin develop`, then `git diff --quiet $(git merge-base HEAD origin/develop) origin/develop -- docs/reference/trial-registry.jsonl docs/reference/reading-ledger.jsonl; echo rc=$?` → `rc=0`, else STOP and go to the owner.
- [ ] **Step 2: The run, in D1's order** (33, 34, 43, 44, 45, 46, 47, 48 … 69), one record at a time.
  - First, `C='<the sha Task 5 Step 2 wrote into the SDD ledger>'; git diff --quiet "$C" HEAD -- cli/ tests/ pyproject.toml uv.lock .python-version zcrypto.toml docs/specs/; echo rc=$?` → `rc=0`.
  - Then, in the background, into `.tmp/controller/eval-<id>.log`:
    ```bash
    spec_hash='<the sha256 Task 5 Step 4 pasted into the SDD ledger>'
    C='<the sha Task 5 Step 2 wrote into the SDD ledger>'
    uv run zcrypto research eval --subject tier6-<id> --dataset <ohlc-full | btc-onchain-20261124T162656Z | kraken-usd-daily> --reading \
      --iteration iter-232 --spec-hash "$spec_hash" \
      --notes "Registered record <id> re-read at Tier 6: its own build at a spot fee of 0.0012 as maker and 0.0025 as taker a side, futures 0.000275 as taker, the 0.0020 spread allowance and every other cost as registered, each incumbent and benchmark at the same column; its control passed at $C, whose code this commit's equals; not a trial, not holdout evidence.<the record's unread clause>"
    echo "rc=$?"
    ```
  - The dataset is `ohlc-full` for 33–64, 67 and 68; `btc-onchain-20261124T162656Z` for 65; `kraken-usd-daily` for 69.
  - The record's unread clause names what its reading does not carry, one sentence each, after a space, plain text with no backtick or `$` inside the double quotes; a record with none of them gets none:
    - 33: `Its SPA and worst-slice keys were not read. Its dsr and per_period_sharpe have no registered figure behind them.`
    - 43: `Its kill-bar legs, SPA, the DSR pass and worst slice, were not read: none is ported from git history.`, and while `dsr` is in `READ_KEYS[43]`, `Its dsr is computed in this branch's code at its count of 3, not ported from git history, and pinned to its registered figure.`
    - 34, 43 and 44: `<the keys> were not read: they did not reproduce at the registered cost.`, for the SDD ledger's Task 3 Step 7 drops;
    - 67 and 68: `It carries no per-period Sharpe: its build returns none.`
    - 69: `It carries no DSR and no per-period Sharpe: its build returns neither.`
  - Expected, read from the log: `rc=0` and `recorded reading <N>`, `N` the ledger's next id, 13 for record 33 if Step 1 held.
  - Each record's run takes about twice its replay's duration in Global Constraints: 826 s for 53, twice its 413 s.
  - Then `git add docs/reference/reading-ledger.jsonl` and, in the next call, `git commit -m "docs(reference): reading <N>, record <id> at Tier 6"`. The message body pastes the `recorded reading <N>` line and says that `tests/test_decisions_log_ties.py::test_the_committed_decisions_logs_tie_every_verdict_to_its_record` fails until Task 7 Step 2's entry names the 26 (the eval refuses an uncommitted ledger, and that header can only follow the last line). It ends with the trailers.
  - Per-commit tests: the ledger's direct readers, `tests/test_cited_sets_reach_the_hub.py` and `tests/test_trial_registry_provenance.py`, `-m "not slow and not data"`.
  - A run that stops before it appends lands nothing: the same line runs again once its cause is gone, a code cause as Task 5 Step 1 rules for a stop here. A line once appended is that record's reading and is never run again.
- [ ] **Step 3: The block check**, after each append for 48–69: `uv run python -c` prints whether the reading's `datasets` equals its record's in `docs/reference/trial-registry.jsonl`, set by set — files, rows, span. A difference stops the run and goes to the owner; the reading stays as appended.
- [ ] **Step 4: The words**, after the 26th append. `.tmp/controller/words.py` reads each `tier6-*` line of the ledger. It prints, a record a line, the id, `reading_id` and `record_hash`; then each column's word by `column_words`, its legs, its DSR, and, for the adopted 33, 34, 43, 44, 47 and 64, each comparison of its rule as its two sides. For 47 it compares every key 47's reading shares with 44's, `maker_dsr` and `taker_dsr` apart, and prints `47 vs 44: equal` or the keys that differ (D8). Its output is pasted into the SDD ledger, the source of Task 7 Step 2.
- [ ] **Step 5: The replays**, after Task 7 Step 2's commit: the 26 readings' node ids, one background run, `ZCRYPTO_RERUN_SLOW=1 … -n 8 --dist worksteal --durations=0`, into `.tmp/controller/reading-replays.log`. Expected `26 passed`. A failure of an entry just landed changes nothing and goes to the owner. Each of the 26 cases joins `tests/slow-cases.txt` in sort order, in a commit of its own.
- [ ] **If a reading lands on `develop` before the merge** (open-pr's develop check, or Step 1 on a re-run): the 26 are not re-chained by hand.
  - One commit restores `docs/reference/reading-ledger.jsonl` to its state at `C`. Each later commit made for the landed readings is reverted by one commit of its own: Step 5's `tests/slow-cases.txt` lines, Task 7 Step 2's entry and Task 7 Step 3's retirement, those that have landed.
  - `origin/develop` is merged, and Task 5 runs again from Step 1. The hash is the same while the spec is unchanged.

### Task 7: the decisions-log entries, the retirement and the push (spec D11, D4)

- [ ] **Step 1: The scope and the pricing, before the run** — any time after Task 4's commit and before Task 5 Step 1, through `iteration-closeout`, appended to `docs/research/10.phase4-decisions.md`. Its header is `[iter-232] Which registered trials are read again at Tier 6, and at what cost? (Decision: 1)`. The body is indented lines, as `[iter-226]`'s:
  - the owner's three sentences of the spec's Ruling, verbatim;
  - option 1, D1's 26 as readings priced by D3's split (spot fee 0.0012 or 0.0025 plus the 0.0020 allowance; record 64's blend; futures 0.000275), chosen, the owner's pick quoted verbatim as D3 quotes it: "and a "yes" to the earlier question about spec 00181";
  - option 2, the 1.5 × 0.0012 = 0.0018 reading of the spot cost, rejected with D3's reason;
  - option 3, each record registered again as a trial, rejected with D4's;
  - the records left out with D2's reasons, the second batch named as `T0235`.
  - `uv run pytest tests/test_decisions_log_ties.py -q -p no:cacheprovider --basetemp=.tmp/controller/pt` passes; one commit, `docs(research): which trials are read at Tier 6, and at what cost`.
- [ ] **Step 2: The result, after the run.** Its header names the 26 as the ties test reads them, `(reading <N>)` each, `N` from Task 6 Step 4's output, and no `(registry trial`. It is `[iter-232] What do the 26 records read again at Tier 6 say (reading 13) (reading 14) … (reading 38)? (Decision: <option>)` with the ids as printed and `<option>` the number of the option taken. Its body:
  - for each record, its reading id and `record_hash`; whether its control reproduced, and if not the failing test and result line;
  - each column's legs, its word and its DSR at its own count;
  - the keys not read and why: Task 3 Step 7's, 43's kill bar, 33's SPA and worst slice, 67's and 68's per-period Sharpe and 69's DSR and per-period Sharpe;
  - the keys read with no pin behind them: 33's `dsr` and `per_period_sharpe`, which have no registered figure, both of the net whose Sharpe its pins reproduce;
  - 47's shared figures against 44's reading, from Task 6 Step 4: equal, or the keys that differ, an instrument finding (D8);
  - each rejected or parked record whose rule passes at a column, put to the owner as a candidate for a fresh trial at its family's registered count plus one;
  - whether `[iter-221]`'s "lower fees rescue no rejected trial" holds over the 26;
  - each adopted record's margin over its bar at each column.
  - Its options follow the closeout form, 2–3 with a tradeoff each, the one taken marked.
  - The ties test passes; one commit, `docs(research): the 26 Tier 6 readings, read`.
- [ ] **Step 3: The retirement**, after Task 6 Step 5: `tests/retired_subjects.py`'s `RETIRED_SUBJECTS` gains the 26 names under the comment `# The Tier 6 readings, landed.` `uv run pytest tests/test_retired_subjects.py -q -p no:cacheprovider --basetemp=.tmp/controller/pt` passes; one commit. A deselection list is no guard, so no probe is owed.
- [ ] **Step 4: The push.**
  - The commits after the tip Task 5 Step 1 closed at take a delta read: `pre-review`, then `review`.
  - The pull request and its change-index row are `open-pr`'s. Its Step 0 data-gated run (the direct readers' data files, `-k 'not test_every_record_past_47_replays_at_head'`) runs with the eight still linked.
  - Then the eight are unlinked before the worktree goes, and the main checkout's `data/` is listed after.
- [ ] **Step 5: The nightly's cost, after the merge.** The 26 replays enter the nightly. D4's estimate is about 1187.5 s more over its 8 workers, from the 14 listed in-scope replays' 4750 s of worker time alone, against 3623.42 s and its 10800 s timeout.
  - The standing check is `zcrypto-daily-ops`'s nightly row over `.local/data-gated-runs/latest.json`. It FAILs on a run absent, older than 26 h, `ok` false, or `error` set, a timeout among them.
  - On the first morning after the merge, the daily pass's read of that file, the main checkout's `.local/data-gated-runs/latest.json` (`zcrypto-daily-ops`: `ok`, `exit_code`, `slowest`), also sets the night's `duration_s`, with the `tier6` replays in `slowest`, beside the 2026-12-18 night's `duration_s` of 3626.2 s and the 10800 s timeout, for the owner. A run the timeout kills is that read's FAIL row.
