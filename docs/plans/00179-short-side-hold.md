# The short side's second trial — the 4h arms' short held through a BTC bear, judged as Kraken futures Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One S1 trial record on `docs/reference/trial-registry.jsonl`, `s1-hold-futures`, trial 2 of 3 — record 47's book carrying the 4h arms' short opened at the first short signal of a BTC bear and held, deepening, until the bear ends or a stop fires, priced for Kraken futures and judged by 00177 D8's matrix — then one reading of the same book over 2026-04-01 to 2026-12-09, `s1-hold-recent`, the rule fixed by the spec's sha256 before any return of an arm holding the held short is computed over real data.

**Architecture:** The rule is two pure functions beside trial 1's in `cli/alpha/short_side.py`: `bears` merges the state's episodes, `held_short` holds the sleeve through them and names each exit. `cli/research/subjects_s1.py` swaps that path into trial 1's own books and calls trial 1's functions on them, so one builder, one pricing and one judge serve both trials, and trial 1's own arm B, still in the books, is the instrument check and the comparison. Nothing under `cli/registry`, `cli/engine`, `cli/capture` or `infra/` changes, unless Task 4 Step 6 fires.

**Tech Stack:** Python 3.15, polars, `cli.alpha.short_side`, `cli.alpha.b1.book_turnover`, `cli.research.subjects_s1`, `cli.registry.observed.ObservedReader`, pytest, `infra/scripts/mutate-probe.sh`.

**Spec:** `docs/specs/00179-short-side-hold-design.md`, over `docs/specs/00177-short-side-trial-design.md` by decision number.

## Global Constraints

- **The hash rule (spec D8):** until the controller takes the spec's sha256 in Task 4, nobody computes a return, Sharpe, head-to-head or governed series of an arm holding the held short over real data. Tasks 1–3 prove everything on hand-built series and the sets the fixtures write under `tmp_path`. Before Task 1 is dispatched every link under the worktree's `data/` is gone (`unlink data/<set>`) and `ls -A data` prints `.gitignore` alone until Task 4 Step 2, and again through every return to Task 4 Step 1; no dispatch links a set, reads the main checkout's `data/` or runs `zcrypto research eval`.
- **No test runs a new subject over real data by itself:** the data-gated replay (`tests/test_registry_replay.py`) reads landed records alone, the contract builds its own sets, and no test added here names a path under `data/`. The first real run of either subject is the controller's, after the hash.
- **The rule's values (spec D1), each a literal of this trial:** 30 quiet closes end a bear; 120 closes are the hard stop's high and the time-stop's read; the core four BTC, ETH, SOL, XRP; trial 1's short cap 0.10; the short part at 0.0025 a side, the long part at 0.006.
- **The instrument (spec D2):** arm A 27337 returns at a Sharpe within 0.00005 of 1.5609, and trial 1's arm B, rebuilt by this trial's code, at a `contribution_pct_nav_yr` of −0.4145982042798396, compared with `==`.
- **The bar (spec D5):** 00177 D8's matrix at `n_trials` 2, `decisive_start` 1380, `var_trials` 0.0, SPA p < 0.05, the 1.2 drawdown bound. `cli/registry/budget.py` is unchanged.
- **Trial 1 stays replayable (spec D8):** its subjects, keys, constants and numbers do not move by a bit. Called as they are: `short_sleeve`, `spells`, `short_part`, `book_positions`, `_s1_funding`, `_s1_futures`, `_s1_futures_books`, `_s1_nets`, `_s1_side`, `_s1_window_start`, `_s1_verdict`. Changed, each change inert for trial 1: in Task 2 `_S1Books` gains a last field `sleeve`, which `_s1_books` fills with the `short_sleeve` it already computes, and `_s1_metrics` gains `margin: bool = True`; in Task 3 `_s1_recent_metrics` gains the same keyword. Proof on the data: trial 1's contribution and trial 67's replay in Task 4 Steps 2 and 3, reading 11's replay in Task 5 Step 1. Proof on synthetic sets, before Task 2's commit and again before Task 3's: the program below, saved as `.tmp/implementer/trial_1.py` and run from the worktree root as `PYTHONPATH=. uv run python .tmp/implementer/trial_1.py`, about 35 s, prints exactly the base tree's two lines, under it:

```python
from pathlib import Path

from cli.registry.observed import ObservedReader
from cli.registry.record import compute_hash
from cli.research import subjects
from tests.research_family_fixtures import _s1_recent_dataset, _s1_trial_dataset

for name, write in (("s1-short-futures", _s1_trial_dataset), ("s1-short-recent", _s1_recent_dataset)):
    root = write(Path(".tmp/implementer/trial-1") / name)
    print(name, compute_hash(subjects.SUBJECTS[name].build(ObservedReader(root), "ohlc-test", None)))
```

```text
s1-short-futures f240c191e0f50d86c94c98a577d730980f58000e515410082dbb5f9a3f2f6da5
s1-short-recent e67b089a0d0fc3b62a54dcc17fe831a0ae33a13e08ce4ed8a1999857c34b94c7
```

- **The fences and figures are code that ran** on a scratch implementation, at `e920c7d5a` or `9522e117b`; a name the prose defines is that implementation's. A task departs from one only for a reason its report states. The tasks run in order: 2 calls Task 1's functions, and 3 edits Task 2's files.
- Commits: Conventional Commits; the message says what changed and the result line of the test command it names, pasted; one state-changing git command per Bash call; never an amend, `--no-verify` or `git stash`; every commit ends with the two trailer lines the dispatch names; `uv run pre-commit run -a` clean before each. No operator-read string — a README row, `no_verdict`, an error message — names an iteration, a spec number or a decision number.
- Tests: `mkdir -p .tmp/implementer .local/iter219` before the first run, since pytest errors every case when the base directory's parent is absent; every pytest run carries `-q -p no:cacheprovider --basetemp=.tmp/implementer/pt`, written `…` below; a commit's direct readers, once `README.md` is among its files, are split so that each part ends inside the 600 s a foreground command may take. A new case of 10 s or more joins `tests/slow-cases.txt` in its sort order, in the task that adds it.
- Probes: each guard a Probe step lists, through its own case, with `infra/scripts/mutate-probe.sh` on the committed tree, never through a case `tests/slow-cases.txt` lists; a pattern another function also carries is addressed to its own, `/^def <the function>(/,/^def /s/…/…/`; the verdict lines into `.local/iter219/probes-task-<N>.txt`, carried whole into the next commit's message.

## Review Focus

1. The instrument's trial-1 figure, each link from the build to the comparison, all Task 2's: what the build reads, and the books, the funding, the `start` and the count it hands the record — `test_the_held_build…`; the two indices the record hands the helper, the helper's path, trial 1's own and arm A's before the window, never the held one, and the figure the record keeps — `test_the_held_record…`; a figure one float away gives no verdict even over a record that would reject — `test_the_held_shorts_matrix…`. On the data Task 4 Step 2 shows the window's first index and the helper's figure, its program calling both itself, so the build's and the record's hand-offs rest on the first two cases, run again on the code of the run by Task 4 Step 3.
2. A hold open before the futures window (on the data, XRP's 2019 hold) enters it at its held depth, also where the state has lapsed at the window's first close — Task 2, `test_the_held_record…`'s late start — and counts at its whole length and by the year it opened in — `test_the_shape…` for the length, Task 4 Step 2's third line alone for the year.
3. An absent close: it reads as the last present one at the 120th close and after the opening, and closes before the asset's listing are no part of the 120-close high — Task 1, the `absent` ids and the listing in `test_a_stopped_asset…`.
4. The margin pricing is not computed, in either subject, rather than computed and dropped — Tasks 2 and 3, `_s1_margin` patched to fail.
5. The reading counts an exit by its covering close: one at the slice's first close is in, one a close earlier is out, whatever month the short opened — Task 3.

### Task 1: the compute — `cli/alpha/short_side.py` (spec D1)

**Files:** Modify `cli/alpha/short_side.py`, `tests/test_alpha_short_side.py`.

**Interfaces:**
- Consumes: `spells(flags) -> list[tuple[int, int]]` and `_check_lengths(sleeve) -> int`, as they are.
- Produces: `Hold(asset: str, opened: int, covered: int, exit: str)`, a `NamedTuple`; `bears(state: list[bool], *, quiet: int) -> list[tuple[int, int]]`; `held_short(sleeve, closes, spans, *, horizon: int) -> tuple[dict[str, list[float]], list[Hold]]`.

- [ ] **Step 1: The failing tests** — five, in `tests/test_alpha_short_side.py`, its pytest import becoming `from pytest import approx, mark, param, raises`:
  - `test_a_bear_ends_at_the_close_that_completes_thirty_without_the_state`: over `state = [False] * 2 + [True] * 3 + [False] * 29 + [True] + [False] * 30 + [True] * 2`, `bears(state, quiet=30) == [(2, 64), (65, 67)]` — 29 quiet closes do not end a bear, the 30th does, and the second is open at the series' end — and `bears(state, quiet=1) == spells(state) == [(2, 5), (34, 35), (65, 67)]`.
  - `test_the_hold_deepens_through_the_lapses_never_shrinks_and_is_flat_at_the_bears_end`: every asset's closes `[100.0 - 0.1 * k for k in range(43)]`, spans `[(2, 40)]`, `horizon=120`, sleeves `"BTC": [0.0] * 3 + [-0.1, -0.3, -0.2] + [0.0] * 36`, `"ETH": [0.0] * 10 + [-0.2] + [0.0] * 31`, `"SOL": [0.0] * 42`. Held: BTC `[0.0] * 3 + [-0.1] + [-0.3] * 36 + [0.0] * 2`, ETH `[0.0] * 10 + [-0.2] * 30 + [0.0] * 2`, SOL its zeros; holds `[("BTC", 3, 40, "bear"), ("ETH", 10, 40, "bear")]`.
  - `test_the_hard_stop_is_the_first_later_close_above_the_120_before_it`, parametrized `[101.0, None]`, ids `present` and `absent`, the value the close after the opening: closes `[100.0] * 125 + [101.0, value] + [90.0] * 119 + [90.5, 90.6] + [90.0] * 13`, sleeve `[0.0] * 125 + [-0.1] * 135`, spans `[(120, 255)]`. Holds `[("BTC", 125, 247, "hard")]`, held `[0.0] * 125 + [-0.1] * 122 + [0.0] * 13`: the opening close, itself above the 120 before it, is not read; a close level with the highest is no stop; 90.5 at 246 is held off by the 101.0 at 126, the oldest of its 120, and 90.6 at 247 stops.
  - `test_the_time_stop_is_read_once_and_last`, closes `[200.0] * 5 + [100.0] + [90.0] * 54 + [150.0] + [90.0] * 63 + [110.0, value, 120.0] + [90.0] * 34`, sleeve `[0.0] * 5 + [-0.1] * 155`, spans `[(0, end)]`, the opening at 5 and `value` at 125; holds `[("BTC", 5, covered, why)]` and held `[0.0] * 5 + [-0.1] * (covered - 5) + [0.0] * (160 - covered)` for `(value, end, covered, why)` in `(100.0, 150, 125, "time")` id `level-with-the-opening`, `(None, 150, 125, "time")` id `absent-there`, `(99.9, 150, 150, "bear")` id `ahead-there-and-never-read-again`, `(160.0, 150, 125, "hard")` id `the-hard-stop-before-the-time-stop`, `(160.0, 125, 125, "bear")` id `the-bears-end-before-both`.
  - `test_a_stopped_asset_stays_flat_until_the_next_bear_and_a_bear_may_outlast_the_series`: closes `[None] * 3 + [100.0, 99.0, 99.5, 101.0] + [98.0] * 24`, sleeve `[0.0] * 4 + [-0.2] * 11 + [0.0] * 5 + [-0.05] * 10`, spans `[(0, 15), (20, 30)]`. Holds `[("BTC", 4, 6, "hard"), ("BTC", 20, 30, "open")]`, held `[0.0] * 4 + [-0.2] * 2 + [0.0] * 14 + [-0.05] * 10`.
  - `uv run pytest tests/test_alpha_short_side.py …` → `10 failed, 7 passed`, each on `module 'cli.alpha.short_side' has no attribute`.
- [ ] **Step 2: The functions** — the fence below at the module's end, with `from itertools import accumulate` and `from typing import NamedTuple`; the module docstring's first sentence names `docs/specs/00179-short-side-hold-design.md` D1 and the held short beside trial 1's.

```python
class Hold(NamedTuple):
    """One asset's held short, from close `opened` to close `covered`, where it is flat again."""

    asset: str
    opened: int
    covered: int
    exit: str  # "bear", "hard" or "time"; "open" for a short still held at the series' end


def bears(state: list[bool], *, quiet: int) -> list[tuple[int, int]]:
    """Each bear as (first close, the close it ends at): the close completing `quiet` consecutive closes without the state,
    or the series' length for a bear still open there."""
    merged: list[list[int]] = []
    for start, lapse in spells(state):
        if merged and start - merged[-1][1] < quiet:
            merged[-1][1] = lapse
        else:
            merged.append([start, lapse])
    return [(start, min(len(state), lapse + quiet - 1)) for start, lapse in merged]


def held_short(
    sleeve: Mapping[str, list[float]], closes: Mapping[str, list[float | None]], spans: list[tuple[int, int]], *, horizon: int
) -> tuple[dict[str, list[float]], list[Hold]]:
    """`sleeve` held from its first negative close in each bear of `spans` at its deepest value since, until the bear ends,
    a close above the highest of the `horizon` closes before it, or a `horizon`-th close not below the opening close, read
    in that order; and the holds. An absent close reads as the last present one."""
    n = _check_lengths(sleeve)
    held = {a: [0.0] * n for a in sleeve}
    holds = []
    for a, depths in sleeve.items():
        seen = list(accumulate(closes[a], lambda last, c: last if c is None else c))
        for first, end in spans:
            opened = next((k for k in range(first, end) if depths[k] < 0), None)
            if opened is None:
                continue
            k, depth, why = opened, 0.0, None
            while why is None:
                if k == end:
                    why = "bear" if end < n else "open"
                elif k > opened and seen[k] > max(c for c in seen[max(0, k - horizon) : k] if c is not None):
                    why = "hard"
                elif k == opened + horizon and seen[k] >= seen[opened]:
                    why = "time"
                else:
                    depth = min(depth, depths[k])
                    held[a][k] = depth
                    k += 1
            holds.append(Hold(a, opened, k, why))
    return held, holds
```

- [ ] **Step 3: The run and the commit** — the same command → `17 passed`. Commit `feat(alpha): the short held through a bear, and its three exits`.
- [ ] **Step 4: The probes** — each line prints one verdict, every one a kill with its control proven:

```bash
p() { bash infra/scripts/mutate-probe.sh --file cli/alpha/short_side.py --control "s/^def $1(/def $1_gone(/" --mutation "$3" -- uv run pytest tests/test_alpha_short_side.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k "$2" 2>&1 | grep '^mutate-probe' | tail -1 | sed "s/^/$2: /" | tee -a .local/iter219/probes-task-1.txt; }
p bears test_a_bear_ends 's/merged\[-1\]\[1\] < quiet:/merged[-1][1] <= quiet:/'
p bears test_a_bear_ends 's/lapse + quiet - 1)/lapse + quiet)/'
p held_short test_the_hold_deepens 's/depth = min(depth, depths\[k\])/depth = depths[k]/'
p held_short test_the_hard_stop 's/elif k > opened and seen/elif seen/'
p held_short test_the_hard_stop 's/seen\[k\] > max(/seen[k] >= max(/'
p held_short test_the_hard_stop 's/max(0, k - horizon)/max(0, k - horizon + 1)/'
p held_short test_the_hard_stop 's/max(0, k - horizon)/max(0, k - horizon - 1)/'
p held_short absent 's/last if c is None else c/c/'
p held_short test_the_time_stop 's/elif k == opened + horizon and/elif k >= opened + horizon and/'
p held_short test_the_time_stop 's/seen\[k\] >= seen\[opened\]/seen[k] > seen[opened]/'
p held_short test_the_time_stop 's/elif k > opened and seen/elif k != opened + horizon and k > opened and seen/'
p held_short test_the_time_stop 's/if k == end:/if k == end and k != opened + horizon:/'
p held_short test_a_stopped_asset 's/"bear" if end < n else "open"/"bear"/'
```

### Task 2: the trial — `s1-hold-futures` in `cli/research/subjects_s1.py` (spec D2, D5, D6, D8)

**Files:** Modify `cli/research/subjects_s1.py`, `tests/test_research_s1_short.py`, `tests/test_research_subjects_contract.py`, `README.md`, `tests/slow-cases.txt`.

**Interfaces:**
- Consumes: Task 1's `Hold`, `bears`, `held_short`; `cli.alpha.b1.book_turnover(positions) -> float`, the summed absolute position change, each asset from flat; trial 1's functions as the Global Constraints list them.
- Produces, read by Task 3 and by Task 4's program: `_S1Held(books: _S1Books, sleeve: dict[str, list[float]], bears: list[tuple[int, int]], holds: list[Hold])`, a `NamedTuple`; `_s1_held(books: _S1Books) -> _S1Held`; `_s1_exits(holds: list[Hold], close: list[datetime], period: str) -> dict[str, dict[str, dict[str, int]]]`; `_s1_shape(books: _S1Books, held: _S1Held, *, start: int, first: int) -> dict`; `_s1_trial_1(books: _S1Books, funding, *, start: int, first: int) -> dict[str, float]`; `_HOLD_SPEC`. Inside the task: `_s1_turnover(futures: _S1Books, first: int) -> dict[str, float]`, `_s1_hold_metrics(books, funding, *, start: int, n_trials: int) -> dict`, `_s1_hold_verdict(m: dict) -> str | None`, `_build_s1_hold_futures(reader, dataset, window, as_of=None, accept_holes=False) -> dict`.

- [ ] **Step 1: The failing tests** — in `tests/test_research_s1_short.py`, with `HOLD = "s1-hold-futures"`; the two hand-built `_S1Books(...)` calls already there take a ninth argument, an empty or a flat sleeve:
  - `test_the_held_shorts_matrix_is_trial_1s_and_first_asks_for_trial_67`, over `[({}, "adopt"), *FAILED_ROWS]`: with `HOLD_ADOPTED = ADOPTED | {"trial_1_contribution_pct_nav_yr": -0.4145982042798396}` the subject's `verdict(HOLD_ADOPTED | moved) == verdict`, and the same metrics with that figure at `math.nextafter(-0.4145982042798396, 0)` give `None`, the rejecting rows included.
  - `test_the_trial_reads_the_full_history_alone` takes `@pytest.mark.parametrize("name", [SUBJECT, HOLD])`.
  - A helper `_hand_books(n, state, *, btc, short)`: `n` returns at 4h from 2020-12-01 00:00, every price 100.0, zero returns, `result=SimpleNamespace(sleeve_positions={"B": zeros, "A1": zeros, "A2": zeros})`, arm A BTC at 0.1 throughout and the rest 0, arm B `zeros | short`, the state, the sleeve `zeros | {"BTC": btc}`.
  - `test_the_held_path_takes_a_bears_thirty_quiet_closes_and_a_hundred_and_twenty_of_the_stops`: `state = [True] + [False] * 29 + [True] + [False] * 30 + [True] * 130`, its 191 closes the returns, the BTC sleeve −0.15 where it holds and 0 elsewhere; `book_positions` wrapped to record its `config.short_cap`, and `_RECORD44_CONFIG` patched to a `short_cap` of 0.01. `_s1_held(books)`: `bears == [(0, 60), (61, 191)]`, `holds == [("BTC", 0, 60, "bear"), ("BTC", 61, 181, "time")]`, `sleeve["BTC"] == [-0.15] * 60 + [0.0] + [-0.15] * 120 + [0.0] * 10`, the recorded caps `[0.10]`, `books.arm_b["BTC"]` a third of the sleeve to `approx`, and every field of `held.books` but `arm_b` the one passed in.
  - `test_the_shape_counts_what_reaches_the_window_and_reads_both_trials_turnover`: `_hand_books(400, [], btc=[], short={"BTC": [0.1] * 5 + [-0.05] * 5 + [0.1] * 10 + [-0.1] * 20 + [0.1] * 360})` is trial 1's; the held `arm_b` is arm A with BTC `[0.1] * 5 + [-0.05] * 5 + [0.1] * 10 + [-0.1] * 40 + [0.1] * 340` and ETH `[0.0] * 100 + [-0.02] * 100 + [0.0] * 200`, the held sleeve BTC `[0.0] * 20 + [-0.3] * 40 + [0.0] * 340`, the bears `[(0, 10), (20, 60), (100, 400)]`, the holds `("BTC", 2, 10, "bear")`, `("XRP", 4, 45, "bear")`, `("BTC", 20, 49, "hard")`, `("ETH", 22, 52, "time")`, `("BTC", 100, 219, "hard")`, `("ETH", 101, 221, "hard")`, `("SOL", 190, 400, "open")`. `_s1_shape(books, held, start=10, first=20)` equals, whole: `bears` 2, `bear_closes_median` 170, `holds_per_asset_year` `{"BTC": {"2020": 2}, "ETH": {"2020": 2}, "SOL": {"2021": 1}, "XRP": {"2020": 1}}`, `hold_closes_median` 80, `holds_reaching_30` 5, `holds_reaching_120` 2, `exits_per_kind_asset_year` `{"bear": {"XRP": {"2020": 1}}, "hard": {"BTC": {"2020": 1, "2021": 1}, "ETH": {"2021": 1}}, "open": {"SOL": {"2021": 1}}, "time": {"ETH": {"2020": 1}}}`, and to `approx` `held_sleeve_mean` `0.3 * 40 / 380`, `short_turnover` 0.24, `long_turnover_less_arm_a` 0.2, `trading_per_unit_short` `(0.2 * 0.006 + 0.24 * 0.0025) * 2190 / 6`, `trial_1_short_turnover` 0.2, `trial_1_long_turnover_less_arm_a` 0.2, `trial_1_trading_per_unit_short` `(0.2 * 0.006 + 0.2 * 0.0025) * 2190 / 2`. `_s1_turnover(books._replace(arm_b=books.arm_a), 20)` raises `ValidationError` matching `holds no net short from return index 20 on`.
  - `test_the_held_record_is_judged_on_its_own_path_and_set_against_trial_1s`, over the module's `trial` fixture, `a1_kill_bar` patched to record `(returns, n_trials)` and return `dict.fromkeys(("passes", "dsr", "dsr_pass", "spa_p_value", "spa_pass", "cost_stress_pass", "worst_slice_pass"), 1)`: `trial_1 = _s1_metrics(books, funding, start=358, n_trials=1, margin=False)`; then `_s1_margin` patched to `pytest.fail` and `m = _s1_hold_metrics(books, funding, start=358, n_trials=2)`. `set(m) == _S1_HOLD_KEYS == subjects.SUBJECTS[HOLD].metric_keys`; `validate_metrics(m, "metrics")`; both `first_engaged` 2082; `_s1_trial_1` and `_s1_shape`, wrapped to record the `start` and the `first` that `_s1_hold_metrics` hands them, were each given `(358, 2082)`; the bar was given `(the held book's governed net from _s1_nets(_s1_held(books).books, **_s1_futures(funding)), 2)`, then arm A's governed net at 2; `m["trial_1_contribution_pct_nav_yr"] == trial_1["contribution_pct_nav_yr"] != m["contribution_pct_nav_yr"]`; the four `less_trial_1_…` figures and the two governor shares equal, to `approx`, the same quantities summed from the two books' raw and governed nets; each `…trading_per_unit_short` equals `-trading_pct_nav_yr / (100 * short_gross_mean)` of its own record. `_s1_trial_1(books, funding, start=2090, first=2090)`, 2090 eight closes after trial 1's book leaves arm A's, equals `_s1_side` at 2090 over `books` with arm A's positions put in by hand before 2090, and not `_s1_side` over `books` uncut: contributions 6.7828140310676215 and 6.866475214800082. Then `_s1_hold_metrics(books, funding, start=2105, n_trials=2)`, 2105 inside the state's lapse from 2101 to 2119: the BTC sleeve there is 0 and the held one negative, `first_engaged == 2105`, the two wrapped functions each given `(2105, 2105)`, `holds_per_asset_year == {a: {"2020": 1} for a in CORE}`, and the governed net given to the bar equals arm A's before 2105 and not at it.
  - `test_the_held_build_hands_on_the_fixtures_books_and_funding_the_windows_start_and_its_count`, over the `trial` fixture: `_s1_books` and `_s1_funding` patched to record their arguments and answer the fixture's books and `(funding, {})`, `_s1_hold_metrics` to record its own and return one empty dict. `subjects.SUBJECTS[HOLD].build(reader, "ohlc-test", None, accept_holes=True)` is that dict; the two reads were asked for `(reader, "ohlc-test", None, True)` and `(reader, "derivatives-funding", PERP_SYMBOLS, books.h4_ts)`; the record was given those books and that funding, each compared with `is`, and `{"start": 358, "n_trials": 2}`. It prices nothing and the 10 s it takes alone are the fixture's, so it stays out of `tests/slow-cases.txt`.
  - `uv run pytest tests/test_research_s1_short.py … -k "held or shape or full_history"` → `13 failed, 1 passed, 40 deselected`.
- [ ] **Step 2: The subject** — the constants `_HOLD_SPEC = "docs/specs/00179-short-side-hold-design.md"`, `_S1_BEAR_QUIET = 30`, `_S1_HOLD_HORIZON = 120`, `_S1_HOLD_N_TRIALS = 2`, `_S1_TRIAL_67_CONTRIBUTION = -0.4145982042798396`, and:
  - `_s1_metrics(…, margin: bool = True)`: with `margin` False its loop over the two bands does not run.
  - `_s1_held`: `bears(books.state, quiet=_S1_BEAR_QUIET)`, `held_short(books.sleeve, books.h4_prices, spans, horizon=_S1_HOLD_HORIZON)`, and arm B `book_positions(books.result.sleeve_positions, sleeve, config=replace(_RECORD44_CONFIG, short_cap=_S1_SHORT_CAP))`.
  - `_s1_exits`: the holds counted by exit, asset and the covering close's `period`, a strftime form; one still open counts at the last close. A pair with none has no key.
  - `_s1_turnover`: over a book already given arm A before the window — `short_turnover` the turnover of its `short_part`; `long_turnover_less_arm_a` its whole turnover less arm A's and the short part's; `trading_per_unit_short` their cost at 0.006 and 0.0025, times 2190, over the sum of the short part from `first` — a charge positive, in NAV a year per unit of mean net short. A sum of 0 raises `ValidationError`.
  - `_s1_shape`: the bears ending after `start` and the holds covered after it, each at its whole length, openings and exits by the year of their close; `held_sleeve_mean` the mean over `[first, n)` of the core four's held sleeve, positive; `_s1_turnover` of both books through `_s1_futures_books(…, start)`. It reads positions alone, so Task 4 may run it before the hash.
  - `_s1_trial_1`: trial 1's own arm B, `_s1_side(_s1_futures_books(books, start), _s1_futures(funding), first)`, so Task 4 may run it before the hash. The books cut at `start`, each by `_s1_futures_books`, are four: `_s1_metrics`' own, this one, and the two whose turnover `_s1_shape` reads.
  - `_s1_hold_metrics`: `_s1_metrics(held.books, funding, start=start, n_trials=n_trials, margin=False)`, then `_s1_trial_1` and `_s1_shape`, both at `start` and at this record's own `first_engaged`, never `first_engaged_full`. With "ungoverned" the sum of the price, trading and financing parts: `trial_1_contribution_pct_nav_yr`; `less_trial_1_mean_outperf` and `less_trial_1_contribution_pct_nav_yr`, governed less governed; `less_trial_1_ungoverned_contribution_pct_nav_yr`, ungoverned less ungoverned, and `less_trial_1_ungoverned_mean_outperf`, that over 2190 · 100; `governor_share_pct_nav_yr` and `trial_1_governor_share_pct_nav_yr`, each contribution less its ungoverned sum.
  - `_S1_HOLD_KEYS`: trial 1's `_S1_METRIC_KEYS` without those opening `margin_`, with those seven and `_s1_shape`'s fourteen.
  - `_s1_hold_verdict`: `_s1_verdict(m)` where `m["trial_1_contribution_pct_nav_yr"] == _S1_TRIAL_67_CONTRIBUTION`, else `None`.
  - `_build_s1_hold_futures`: `_build_s1_short_futures` in every line but its name, its count and `_s1_hold_metrics`, its refusal of a window or an as-of included.
  - `Subject("s1-hold-futures", (1440, 240), _RECORD44_CONFIG.assets, _build_s1_hold_futures, spec=_HOLD_SPEC, metric_keys=_S1_HOLD_KEYS, seeds=(42,), verdict=_s1_hold_verdict, no_verdict=…, family="S1", n_trials=_S1_HOLD_N_TRIALS)` in `S1_SUBJECTS`, its `no_verdict` "instrument finding: arm A does not rebuild record 47's book, 27337 returns at Sharpe 1.5609, or fails the kill bar, or the first trial's short does not rebuild trial 67's contribution, -0.4145982042798396 % of NAV a year; no verdict, no trial spent".
- [ ] **Step 3: The registrations** — in `tests/test_research_subjects_contract.py`, `"s1-hold-futures"` joins `_RULED_FIXTURES` (`_s1_trial_dataset`), the declared counts (`"_S1_HOLD_N_TRIALS"`), the families (`("S1", 2)`) and `_CONTRACT_DATASETS` (`(_s1_trial_dataset(tmp_path), _S1_START)`), each after trial 1's. `README.md`'s `--subject` row gains, after `s1-short-recent`'s: "`s1-hold-futures` (`s1-short-futures`' book with its short held: opened on BTC, ETH, SOL or XRP at the first short signal of a BTC bear that ends only after 30 consecutive 4-hour closes outside the confirmed-bear state, kept at its largest since, and covered at the bear's end, at a close above the highest of the 120 before it, or at the 120th close after the opening when that close is not below the opening one; priced for Kraken futures and read against the bar, against record 47's book and beside `s1-short-futures`' own figures; `ohlc-full` and the `derivatives-funding` set's rows to its last close, no `--window` and no `--as-of`),". `tests/slow-cases.txt` gains `test_the_held_record_…` and the contract's `deflates`, `evaluates` and `defaults_move` cases for `s1-hold-futures`.
- [ ] **Step 4: The run** — `uv run pytest tests/test_research_s1_short.py …` → `54 passed`, about 75 s; `uv run pytest tests/test_research_subjects_contract.py … -k "s1-hold-futures or declare_their_families or names_every"` → `15 passed`, about 75 s; `uv run pytest tests/test_slow_cases.py tests/test_internal_terms_not_operator_visible.py …` passes.
- [ ] **Step 5: Trial 1 unmoved** — the Global Constraints' program prints its two lines.
- [ ] **Step 6: The commit and the probes** — commit `feat(research): the held short's trial, judged as Kraken futures`, its message carrying `.local/iter219/probes-task-1.txt` whole. Then, control `s/^def <the function>(/def <the function>_gone(/`, each a kill: through `test_the_held_path…`, `_S1_BEAR_QUIET = 30` → 29, `_S1_HOLD_HORIZON = 120` → 119, and `_s1_held`'s own `short_cap` dropped from its config; through `test_the_held_shorts_matrix`, `_s1_hold_verdict`'s comparison dropped; through `test_the_shape…`, the bears' and the holds' `> start` each widened to `>= start`, each book's turnover read without `_s1_futures_books`, and `_s1_turnover`'s refusal made `if False:`; through `full_history_alone and s1-hold-futures`, the build's refusal made `if False:`; through `test_the_held_build`, the build's `start` made 0, by `/_s1_hold_metrics(/s/start=_s1_window_start(books, funding)/start=0/`, since trial 1's build carries the same argument. What `test_the_held_record…` alone holds — the count the bar is given, the margin left out, trial 1's own path and its cut at `start`, the two indices handed to both helpers — is `probe skipped: slow case`.

### Task 3: the recent reading — `s1-hold-recent` (spec D7)

**Files:** Modify `cli/research/subjects_s1.py`, `tests/test_research_s1_short.py`, `tests/test_research_subjects_contract.py`, `README.md`, `tests/slow-cases.txt`.

**Interfaces:**
- Consumes: Task 2's `_s1_held`, `_s1_exits`, `_HOLD_SPEC`.
- Produces: `_s1_recent_metrics(books, proxy, proxy_hours, kraken, kraken_hours, *, margin: bool = True) -> dict`, the keyword this task's; `_build_s1_hold_recent(reader, dataset, window, as_of=None, accept_holes=False) -> dict`, `_S1_HOLD_RECENT_KEYS`, `s1-hold-recent` in `S1_SUBJECTS`.

- [ ] **Step 1: The failing test** — `test_the_held_reading_prices_no_margin_and_counts_the_exits_its_slice_holds`, `HOLD_RECENT = "s1-hold-recent"`, over `_recent_inputs()`, its books given `sleeve_positions` of zeros for B, A1 and A2, a state true throughout, and, `n` its 16 returns, the sleeve `[0.0] + [-0.15] * (n - 1)` on BTC, ETH and SOL, BTC's closes `[1.0] * 4 + [1.1] * (n - 3)` and ETH's `[1.0] * 5 + [1.1] * (n - 4)`: BTC is covered at the last close before the slice, ETH at its first, SOL held to the end. SOL's Kraken funding is 0.001 a return. `_s1_books` is patched to record its arguments and return those books, `_s1_funding` to answer by the dataset's name, `_s1_margin` to fail. `build(None, "ohlc-test", None, as_of="2026-12-09", accept_holes=True)`: the books were asked for `("ohlc-test", "2026-12-09", True)`; `set(m) == _S1_HOLD_RECENT_KEYS == subject.metric_keys`; `(m["in_sample_returns"], m["slice_returns"]) == (5, 11)`; `in_sample_sharpe` is `sharpe` of arm A's first 5 governed returns and `arm_a_net_whole` the `fsum` of the rest; `futures_net_whole == approx(11 * 0.05 * 0.001 - 0.05 * 0.0025)`, the held path's own receipts less ETH's cover; `short_closes_per_month == {"2026-04": 11}`; `exits_per_kind_asset_month == {"hard": {"ETH": {"2026-04": 1}}, "open": {"SOL": {"2026-04": 1}}}`. It fails with `KeyError: 's1-hold-recent'`.
- [ ] **Step 2: The subject** — `_s1_recent_metrics` with `margin` False neither prices nor reports the two margin series; `_S1_HOLD_RECENT_KEYS` is `_S1_RECENT_KEYS` without those opening `margin_`, with `exits_per_kind_asset_month`; the build is `_build_s1_short_recent` with `_s1_held(_s1_books(…))`'s books, `margin=False`, its own name in its refusals, and `_s1_exits(…, "%Y-%m")` of the holds covered at or after return index `in_sample_returns`, the slice's first; registered `Subject("s1-hold-recent", (1440, 240), _RECORD44_CONFIG.assets, _build_s1_hold_recent, spec=_HOLD_SPEC, metric_keys=_S1_HOLD_RECENT_KEYS, seeds=())` — no rule, so no family and no count.
- [ ] **Step 3: The registrations and the run** — `_CONTRACT_DATASETS` gains `"s1-hold-recent"` → `(_s1_recent_dataset(tmp_path), _S1_RECENT_FROM)`; the README row gains, after `s1-hold-futures`': "`s1-hold-recent` (that held book scored on the returns after 2026-03-31, by month, with Kraken's own futures funding and its exits by month; `ohlc-rolling` as of a day, no `--window`; it has no rule, so its run is kept with `--reading`),"; `tests/slow-cases.txt` the contract's `evaluates` and `defaults_move` cases for it. `uv run pytest tests/test_research_s1_short.py …` → `55 passed`; `uv run pytest tests/test_research_subjects_contract.py … -k "s1-hold-recent"` → `12 passed`, about 50 s; the Global Constraints' trial-1 program prints its two lines again; `uv run pytest tests/test_slow_cases.py tests/test_internal_terms_not_operator_visible.py …` passes.
- [ ] **Step 4: The commit and the probes** — commit `feat(research): the held short's recent-period reading`, its message carrying `.local/iter219/probes-task-2.txt` whole. Probes: through `test_the_held_reading…`, the slice's `>=` narrowed to `>`, and `margin=False` → `margin=True`; through the contract's `s1-hold-recent-1-bar-window`, the window refusal made `if False:`.

### Task 4 (the controller): the reads, the hash, the run and its record

- [ ] **Step 1: The reads** — `data/` still empty, the trio over `develop..HEAD` (`pre-review`, `review`, `re-review` over each fix range), the hash rule in every brief. The step goes on once it has closed with no open Critical or Important and `git diff --quiet <the tip the last read names> -- cli/ tests/ infra/ README.md docs/` exits 0.
  **The return**: a stop at Step 2, 3, 5 or 6, or at Task 5 Step 1 or 2, whose cause is code comes back here. Before a fix is dispatched every link under `data/` is unlinked (`unlink data/<set>`) and `ls -A data` prints `.gitignore` alone; the fix range takes `pre-review`, then `review`, and `re-review` only over the fixes that `review` asks for; once the reads have closed as above, Steps 2 and 3, and once trial 68 has landed its replay (Step 8), run again before Step 5's line, or before Task 5 Step 1, which runs again whole before its Step 2. A failed replay of an entry this plan has just landed (Step 8, Task 5 Step 4) is no return: nothing is changed, and it goes to the owner. After Step 4 the spec is fixed: a fix that would change it stops and goes to the owner.
- [ ] **Step 2: The positions check** — `mkdir -p .tmp/controller`, `ln -sT /home/zhaow/Projects/zcrypto-kraken/data/ohlc-full data/ohlc-full`, which refuses a name already linked, the same for `derivatives-funding`, then the program below, saved as `.tmp/controller/positions.py` and run from the worktree root as `uv run python .tmp/controller/positions.py`, about 80 s. It reads the held path's positions, counts, turnover and trading charge, and the contribution of trial 1's own arm, which the registry already holds; it computes no return of any arm holding the held short.

```python
import json
import statistics
from pathlib import Path

from cli.alpha.short_side import short_part, spells
from cli.derivatives.funding import PERP_SYMBOLS
from cli.registry.observed import ObservedReader
from cli.registry.record import compute_hash
from cli.research import subjects_s1 as s1

reader = ObservedReader(Path("data"))
books = s1._s1_books(reader, "ohlc-full", None, False)
funding, _ = s1._s1_funding(reader, "derivatives-funding", PERP_SYMBOLS, books.h4_ts)
start, n, held = s1._s1_window_start(books, funding), len(books.close), s1._s1_held(books)
arms = (books.arm_b, held.books.arm_b)
first_1, first = (next(k for k in range(start, n) if any(arm[a][k] != books.arm_a[a][k] for a in arm)) for arm in arms)
short = short_part(held.books.arm_b)
runs = [e - s for s, e in spells([any(short[a][k] > 0 for a in short) for k in range(start, n)])]
size = 100 * statistics.fmean(sum(short[a][k] for a in short) for k in range(start, n))
print(n, start, first_1, first, sum(runs), len(runs), statistics.median(runs), round(size, 4))
shape = s1._s1_shape(books, held, start=start, first=first)
print(json.dumps({key: round(value, 4) for key, value in shape.items() if not isinstance(value, dict)}, sort_keys=True))
print(json.dumps([shape["holds_per_asset_year"], shape["exits_per_kind_asset_year"]], sort_keys=True))
print(compute_hash(held.books.arm_b), compute_hash(reader.block()), json.dumps(reader.vouched_status(), sort_keys=True))
print(s1._s1_trial_1(books, funding, start=start, first=first)["contribution_pct_nav_yr"])
```

  Expected, exactly, five lines — the spec's measured basis: item 3's "the rule", its path hash the one the basis's own `hold(True, True, 30)` gives, then item 1's contribution of trial 1:

```text
27337 13678 13678 13678 3656 22 104.0 0.6144
{"bear_closes_median": 324, "bears": 19, "held_sleeve_mean": 0.0227, "hold_closes_median": 138.0, "holds_reaching_120": 39, "holds_reaching_30": 62, "long_turnover_less_arm_a": -0.5702, "short_turnover": 1.7865, "trading_per_unit_short": 0.0273, "trial_1_long_turnover_less_arm_a": 0.7419, "trial_1_short_turnover": 4.0083, "trial_1_trading_per_unit_short": 0.4679}
[{"BTC": {"2020": 1, "2021": 4, "2022": 3, "2023": 1, "2024": 3, "2025": 5}, "ETH": {"2020": 1, "2021": 4, "2022": 3, "2023": 1, "2024": 3, "2025": 5}, "SOL": {"2021": 3, "2022": 3, "2023": 1, "2024": 3, "2025": 5}, "XRP": {"2019": 1, "2020": 1, "2021": 4, "2022": 3, "2023": 1, "2024": 3, "2025": 6}}, {"bear": {"BTC": {"2021": 1, "2025": 3}, "ETH": {"2021": 2, "2024": 1, "2025": 3}, "SOL": {"2025": 3}, "XRP": {"2021": 2, "2024": 1, "2025": 2}}, "hard": {"BTC": {"2020": 1, "2021": 2, "2022": 4, "2023": 1, "2024": 3, "2025": 2}, "ETH": {"2020": 1, "2021": 1, "2022": 4, "2023": 1, "2024": 2, "2025": 2}, "SOL": {"2021": 2, "2022": 3, "2023": 2, "2024": 3, "2025": 1, "2026": 1}, "XRP": {"2020": 2, "2021": 1, "2022": 3, "2023": 1, "2024": 1, "2025": 3, "2026": 1}}, "time": {"XRP": {"2023": 1, "2024": 1}}}]
c96f8a61fa6a6a36cd1f0eb49e8365fad881cc839b453ad21063ff7f787fac1d 9803624e1e215869528cf0dcb60c7febec70f1ae8ac48c8dca6c7b15ad6edb3c {"derivatives-funding": "checked (10 vouched hashes)", "ohlc-full": "checked (36 vouched hashes)"}
-0.4145982042798396
```

  Any other line stops the task: the code is not the spec's rule or, on the last line, trial 1 moved; a fix goes by Step 1's return.
- [ ] **Step 3: Trial 67's replay, and the cases a commit leaves out** — three runs, one after another. The replay: `ZCRYPTO_RERUN_SLOW=1 uv run pytest tests/test_registry_replay.py -q -p no:cacheprovider --basetemp=.tmp/controller/pt -k "trial-67"` → `1 passed`, about 150 s. The two S1 files, on sets of their own: `ZCRYPTO_RERUN_SLOW=1 uv run pytest tests/test_research_s1_short.py -q -p no:cacheprovider --basetemp=.tmp/controller/pt` → `55 passed`, about 75 s, and the same over `tests/test_research_subjects_contract.py` with `-k "s1-hold"` → `25 passed`, about two minutes; a case a fix added raises its count, and nothing is skipped. A fix's commit runs `-m "not slow"`, which leaves out `test_the_held_record…` and the two subjects' five slow cases in the contract, and no other step between it and Step 5 runs them. A failure stops the task: trial 1 moved, or the build is not the one the cases hold; a fix goes by Step 1's return.
- [ ] **Step 4: The hash** — `git status --short` prints nothing; `sha256sum docs/specs/00179-short-side-hold-design.md`, pasted into the SDD ledger. From here the spec is immutable.
- [ ] **Step 5: The run, once** — the develop check first, each its own call: `git fetch origin develop`, then `git diff --quiet $(git merge-base HEAD origin/develop) origin/develop -- docs/reference/trial-registry.jsonl docs/reference/reading-ledger.jsonl; echo rc=$?` — `rc=0`, else STOP. Then, about three minutes by trial 67's replay:

```bash
spec_hash='<the sha256 Step 4 pasted into the SDD ledger>'
uv run zcrypto research eval --subject s1-hold-futures --dataset ohlc-full --register \
  --iteration iter-219 --family S1 --spec-hash "$spec_hash" --n-trials 2 \
  --variant S1-a2short-bear30-core4-hold120-futures-v1 \
  --notes 'Record 47 (P1-crossfreq-fixedthird-twelve-leg-basket-btczero) with the short of trial 67 held: on BTC, ETH, SOL and XRP a short opens at the first close of a BTC bear at which its three A2 arms own short direction is negative, keeps its most negative value since, and is covered at the close that completes 30 consecutive closes without the confirmed-bear state, at a close above the highest of the 120 closes before it, or at the 120th close after the opening when that close is not below the opening close; added to the A2 sleeve before the fixed-third combination, the caps and the whole-book limits; priced for Kraken futures at 0.0025 a side on the short part with Binance USDT-M realized funding as the proxy, arm B holding record 47 positions before return index 13678; kill bar over the full history of ohlc-full, head-to-head against record 47 from 13678; trial 67 arm B rebuilt beside it as the instrument check and the comparison.'
echo "rc=$?"
```

  expected: `rc=0`, `arm_a_returns` 27337, `arm_a_passes` 1, `trial_1_contribution_pct_nav_yr` -0.4145982042798396, `window_start` and `first_engaged` 13678, `primary_returns` 13659, `short_closes` 3656, `episodes` 22, the counts and turnover of Step 2; then one record appended, trial 68, or Step 6's line. A run that stops before it prints its report lands nothing and spends nothing: the same line runs again once its cause is gone, a fix to code by Step 1's return first. A run that prints its report and then stops short of `rc=0` is the trial's look: the same line runs again at the same commit with no change to code, its equal figures absorbing the first attempt, and anything else goes to the owner.
- [ ] **Step 6: The instrument finding, only if matrix row 1 fired** — the run prints `no verdict — instrument finding: … recorded reading 12; no trial spent`: one reading is on `docs/reference/reading-ledger.jsonl` with its attempt, and nothing is on the registry. The ledger line is committed with an `[iter-219]` entry whose header, before the first ". ", carries `(reading 12)` and says which of the three checks failed, at what figure; `LANDED_N_TRIALS` is not touched and Task 5 waits. The build is fixed as commits of their own by Step 1's return, and Step 5 runs again under Step 4's hash. The first run's reading no longer replays at the head, so `tests/test_registry_replay.py`'s `REPLAY_MOVED` takes `"reading-12": "<commit>: <the fix>"`, and with it `infra/scripts/replay-at-commit.py`, which that file's own test asks for and which does not exist yet: it checks out the entry's `invocation.commit` in a detached worktree and replays the entry there, with a test of its own, its design the fix range's. D7's reading is then the next id after it.
- [ ] **Step 7: The record's commit and its verdict entry** — through `iteration-closeout`, `docs/research/10.phase4-decisions.md` takes the verdict entry, its header, before the first ". ", the verdict in capitals then `(registry trial 68, family S1 n=2)`: the matrix row that fired; the bar's legs; the head-to-head's mean and p against 0.05; both arms' drawdown; the contribution and its price, trading and financing parts in % of NAV a year; this arm less trial 1's, governed and before the governor, and both governor shares; the bears, holds, exits and their medians, how many holds reach 30 and 120 closes, the mean held sleeve and the mean short; the trading per unit of short beside trial 1's with both turnovers; the two `no_borrow_` figures; the per-year maps, the share short, the episodes and the worst rally per asset; spec D4's contamination, with every later run over the data that the branch's reports name; and what spec D9 says the verdict changes — on a reject, also what it does not say. On an adopt, T0123's `## Suggested next steps` takes the venue, Kraken futures, the owner's to confirm by name before the promotion's spec begins, read beside the contribution and the two `no_borrow_` figures; the bear, the hold and the two stops to be built index-aware in the engine, with the worst rally per asset for the hard one, spec D3's rules still unimplemented, the terms spec 00177 D5 leaves to be read first (SOL's and XRP's margin class and lot sizes, EUR collateral and its interest, the EEA fee tier), and the promotion held for Task 5's reading. `"s1-hold-futures": 2` joins `LANDED_N_TRIALS` and the literal `test_each_landed_subjects_n_trials_is_frozen_at_its_literal` holds. `uv run pytest tests/test_decisions_log_ties.py tests/test_trial_registry_provenance.py -q -p no:cacheprovider --basetemp=.tmp/controller/pt` passes, then one commit, `docs(research): S1 trial 2 registered — <verdict>, registry trial 68`, the registry line with them, its message carrying that run's result line and, unless a fix commit of Step 1 already did, `.local/iter219/probes-task-3.txt` whole.
- [ ] **Step 8: The literal's probe and the replay** — `bash infra/scripts/mutate-probe.sh --file cli/research/subjects_s1.py --control 's/^def _build_s1_hold_futures(/def _build_s1_hold_futures_gone(/' --mutation 's/^_S1_HOLD_N_TRIALS = 2$/_S1_HOLD_N_TRIALS = 1/' -- uv run pytest tests/test_trial_registry_provenance.py::test_each_landed_subjects_n_trials_is_frozen_at_its_literal -q -p no:cacheprovider --basetemp=.tmp/controller/pt` is a kill. Step 3's replay command with `-k "trial-68" --durations=1` → `1 passed`; the case took 10 s or more, so `tests/test_registry_replay.py::test_every_record_past_47_replays_at_head[trial-68]` joins `tests/slow-cases.txt` in a commit of its own, the probe's verdict line in its message.

### Task 5 (the controller): the recent reading, once, and the push (spec D7)

- [ ] **Step 1: The sets and reading 11** — after Task 4 Step 7's record commit, never before: `ohlc-rolling`, `derivatives-funding-20261211` and `kraken-futures-funding-20261211` linked into the worktree's `data/` as Task 4 Step 2 links its two. `uv run zcrypto data rolling verify --as-of 2026-12-09` prints the index line reading 11 read, sha `302e2094fae0f4038ff4e9195e8d94fa9a340dbe968a9d090f806b5e8e49d907`; any other sha stops the task. Then Task 4 Step 3's replay command with `-k "reading-11"` → `1 passed`, about 90 s: reading 11's own recorded figures, rebuilt. A failure stops the task before the reading; a fix goes by Task 4 Step 1's return.
- [ ] **Step 2: The reading, once** — Task 4 Step 5's develop check first, `rc=0`, else STOP; then, with no plain eval before or after it, about 90 s by reading 11's replay:

```bash
spec_hash='<the sha256 Task 4 Step 4 pasted into the SDD ledger>'
uv run zcrypto research eval --subject s1-hold-recent --dataset ohlc-rolling --as-of 2026-12-09 --reading \
  --iteration iter-219 --spec-hash "$spec_hash" \
  --notes "Record 47 and the held short of S1 trial 2 scored on the returns after 2026-03-31 over ohlc-rolling as of 2026-12-09, the inputs of reading 11, under the futures pricing with Kraken's own hourly funding, an hour its copy lacks carrying none; read once, after the S1 trial 2 verdict was committed; not holdout evidence."
echo "rc=$?"
```

  expected: `rc=0`, `in_sample_returns` 27337 and `in_sample_sharpe` 1.560907676587497, reading 11's, arm A's alone; `slice_returns` 1518, `subtotal_returns` 1284, `kraken_missing_hours` `[2026050907, 2026103004]` for BTC and ETH and `[2026103004]` for SOL and XRP; one reading appended, 12. In-sample figures other than those make it an instrument finding: its entry says so and draws nothing from the slice, and whether it is read again is the owner's. A run that stops before it prints its report has read nothing: the same line runs again once its cause is gone, a fix to code by Task 4 Step 1's return first. A run that prints its report and then stops short of `rc=0` is the reading's look: the same line runs again at the same commit with no change to code, and anything else goes to the owner.
- [ ] **Step 3: The reading's entry** — through `iteration-closeout`, an `[iter-219]` entry whose header, before the first ". ", carries `(reading 12)`: for arm A and the futures series the net by month, over the whole period and over 2026-04-01 to 2026-10-31, and the drawdowns, beside reading 11's; the closes short and the exits by month; the worst rally per asset; `funding_kraken_less_proxy` over its overlap; the missing hours; and what spec D7 says it changes — after an adopt, this arm's net below arm A's over the whole period holds the promotion until the owner says go by name; after a reject or a park it is a finding for trial 3's pick and nothing more. After an adopt, T0123's line on the hold takes what the reading said, and the venue's line stays until the owner's word, which the controller asks for once this entry is committed. Never the words holdout or out-of-sample evidence. `docs/reference/data-catalog-full.md`'s Consumers lines of the two funding sets gain `s1-hold-recent` (spec `00179` D7). `uv run pytest tests/test_decisions_log_ties.py tests/test_cited_sets_reach_the_hub.py -q -p no:cacheprovider --basetemp=.tmp/controller/pt` passes, then one commit, `docs(research): the held short's recent-period reading, reading 12`, the ledger line with them.
- [ ] **Step 4: The reading's replay** — Task 4 Step 3's replay command with `-k "reading-12" --durations=1` → `1 passed`, about 90 s. `…[reading-12]` joins `tests/slow-cases.txt` in a commit of its own.
- [ ] **Step 5: The delta read, the unlink, the push** — the commits after the tip Task 4 Step 1 first closed at take a delta read (`pre-review`, then `review`); the five links under the worktree's `data/` are unlinked before the worktree goes and the main checkout's `data/` listed after; the pull request and the change-index row are `open-pr`'s.

Decisions log: the ruling, the three picks and the approval are on the branch (`docs/research/10.phase4-decisions.md`, the four `[iter-219]` entries); Task 4 Step 7 writes the verdict, Task 5 Step 3 the reading.
