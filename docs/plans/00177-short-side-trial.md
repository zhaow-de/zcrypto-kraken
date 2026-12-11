# The short side's first trial — record 47's book with a short side, judged as Kraken futures Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One S1 trial record on `docs/reference/trial-registry.jsonl` — record 47's book with the 4h arms' own short direction inside a confirmed BTC bear, priced for Kraken futures and judged by spec 00177 D8's matrix on data to 2026-03-31, its Kraken spot-margin pricing reported in the same record and deciding nothing — and one reading of the same books over 2026-04-01 to `ohlc-rolling`'s as-of with Kraken's own futures funding, the rule fixed by the spec's sha256 before any return of an arm holding a short is computed over real data.

**Architecture:** The compute is one new module, `cli/alpha/short_side.py`: the sleeve, the book through record 47's own caps and limits, funding per return index, and one net-of-cost function every pricing calls. Two subjects live in `cli/research/subjects_s1.py` beside the frozen `cli/research/subjects.py`, which merges them; arm A is `_crossfreq_book`'s build, never rebuilt. `cli/derivatives/kraken_funding.py` freezes the coordinator's raw copy of Kraken's funding into a set `ObservedReader` attests. The family's budget is one literal in `cli/registry/budget.py`. Nothing under `cli/engine`, `cli/capture` or `infra/` changes.

**Tech Stack:** Python 3.15, polars, `cli.alpha.a2.a2_book_returns`, `cli.alpha.b3_overlay.btc_short_state`, `cli.alpha.b4.shortfall_carry`, `cli.alpha.killbar`, `cli.portfolio.crossfreq_system`, `cli.registry.observed.ObservedReader`, pytest, `infra/scripts/mutate-probe.sh`.

**Spec:** `docs/specs/00177-short-side-trial-design.md`

## Global Constraints

- **The hash rule (spec D11):** until the controller takes the spec's sha256 in Task 6, nobody computes a return of an arm holding a short over real data. Tasks 1–5 prove everything on the synthetic sets their fixtures write under `tmp_path`; no dispatch runs `zcrypto research eval` for an `s1-…` subject over `data/`, calls `book_net` with a short over `data/`, links or reads `data/ohlc-rolling`, `data/derivatives-funding-20261211` or `data/kraken-futures-funding-20261211`, or opens the main checkout's `.local/shorts/`. The worktree's links `data/ohlc-full` and `data/derivatives-funding` stay, for the data-gated tests the suite already has.
- **No endpoint:** no task calls Kraken, Binance or any network; `freeze_kraken_funding` reads files.
- **The fences are code that ran:** every fence below is cut from the author's scratch implementation of this plan, which passed the cases the tasks describe on a detached tree at `86d18e530` and printed Task 6 Step 2's two lines over `ohlc-full`; the names a fence reads and the prose defines are that implementation's. A task changes a fence only for a reason its report states.
- Commits: Conventional Commits; the message says what changed and the result line of the test command it names, pasted; one state-changing git command per Bash call; never an amend, `--no-verify` or `git stash`; every commit ends with the two trailer lines the dispatch names; `uv run pre-commit run -a` clean before each.
- A comment or docstring stays only where a reader would do something differently without it; no operator-read string — the README row, `no_verdict`, an error message — names an iteration, a spec number or a decision number.
- Probes: each guard a task's Probe step lists, through its own case, with `infra/scripts/mutate-probe.sh` on the committed tree, never through a case `tests/slow-cases.txt` lists; the verdict lines into `.local/iter218/probes-task-<N>.txt` (`mkdir -p .local/iter218` once), carried whole into the next commit's message.
- The worktree is `.claude/worktrees/short-side`; the main checkout's `data/` is written once, by the controller, in Task 7 Step 1. `mkdir -p .tmp/implementer` before the first write under it or the first pytest run; every pytest run below carries `-q -p no:cacheprovider --basetemp=.tmp/implementer/pt`, written `…` after its first use. A new case of 10 s or more joins `tests/slow-cases.txt` in its sort order, in the task that adds it.

## Review Focus

1. Arm A is untouched: with a sleeve of zeros `book_positions` and `book_net` return the builder's limited book, ungoverned net and governed net to the bit, on the synthetic set (Task 3) and on `ohlc-full` (Task 6 Step 2's first line).
2. One position path and one judge: `_s1_metrics` passes the futures pricing alone to `a1_kill_bar` and `net_of_cost_verdict`; the margin figures come from `_s1_side`, which calls neither, and `_s1_verdict` reads no `margin_…` key. The build refuses `--window` and `--as-of` and reads funding through a window ending one second before the price set's last close.
3. `_s1_verdict` is spec D8's table row for row: `<= 0` rejects, `>= 0.05` parks, the drawdown bound is `<=`.
4. Stress multiplies every charge, funding paid included, and no receipt; the waived receipts decide nothing.
5. The freeze holds: the frozen module gains one import and one merged entry; `subjects_s1.py` never imports it.
6. Kraken's holes: `freeze_kraken_funding` keeps a single missing hour and names it, and refuses two in a row; the reading takes Kraken's funding from the first return after the 2026-03-31 20:00 bar, names the hours it lacks, and refuses a copy that ends before the last close's hour.

---

### Task 1: the compute — `cli/alpha/short_side.py` (spec D3–D5)

**Files:**
- Create: `cli/alpha/short_side.py`, `tests/test_alpha_short_side.py`

- [ ] **Step 1: The failing tests** — `tests/test_alpha_short_side.py`, five cases, `CONFIG = CrossfreqSystemConfig()` and every book a dict over `CONFIG.assets` of two-element lists, zeros where unnamed:
  - `test_the_sleeve_is_the_arms_mean_short_part_on_the_core_while_the_state_holds`: arms `[{"BTC": [-0.2, -0.4, 0.3], "ADA": [-0.1, -0.1, -0.1]}, {"BTC": [-0.4, 0.0, -0.1], "ADA": [0.0, 0.0, 0.0]}]`, state `[True, False, True]`, core `("BTC",)` → `{"BTC": [approx(-0.3), 0.0, -0.05], "ADA": [0.0, 0.0, 0.0]}`; core `("SOL",)` raises `AlphaError` matching `not in the arms' book`.
  - `test_the_book_adds_the_short_to_the_a2_sleeve_before_the_caps`: sleeves `B`, `A1`, `A2` each BTC `[0.3, 0.3]` and ETH `[0.9, 0.9]`, short BTC `[-1.5, -0.6]` → BTC `[-CONFIG.short_cap, approx(0.1)]`, ETH `[CONFIG.long_cap, CONFIG.long_cap]`.
  - `test_a_funding_print_belongs_to_the_return_index_it_settles_in`: five 4h stamps from `t0`; prints at `t0` + 12 h 0.004 s, + 14 h, + 20 h with rates 0.001, 0.0005, 0.002 → `[None, 0.001, approx(0.0005), 0.002]`.
  - `test_the_worst_rally_is_read_inside_a_spell_alone`: `spells([False, True, True, False, True]) == [(1, 3), (4, 5)]`; `worst_rally([10.0, 8.0, 12.0, 6.0, 9.0], [0.0, 0.1, 0.1, 0.0]) == approx(0.5)`; with the 12.0 a `None`, 0.0.
  - `test_each_part_pays_its_own_cost_and_stress_multiplies_every_charge_and_no_receipt`: positions BTC `[-0.1, -0.05]`, ETH `[0.2, 0.2]`; returns BTC `[-0.02, 0.01]`, ETH `[0.01, 0.0]`; `day_index` `[0, 0, 0]`; the ungoverned net is, to `approx`: under `short_cost=0.006, carry={"BTC": 0.0002}, funding={}` `[0.004 - 0.3 * 0.006 - 0.2 * 0.0002, -0.0005 - 0.05 * 0.006 - 0.05 * 0.0002]`; under `short_cost=0.0025, carry={}, funding={"BTC": [0.001, -0.002]}` `[0.004 - 0.2 * 0.006 - 0.1 * 0.0025 + 0.1 * 0.001, -0.0005 - 0.05 * 0.0025 - 0.05 * 0.002]`; the same at `stress=1.5` `[0.004 - 1.5 * (0.2 * 0.006 + 0.1 * 0.0025) + 0.1 * 0.001, -0.0005 - 1.5 * 0.05 * 0.0045]`.
- [ ] **Step 2: Run them** — `uv run pytest tests/test_alpha_short_side.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt`; expected: a collection error, `cannot import name 'short_side'`.
- [ ] **Step 3: The module** — `cli/alpha/short_side.py`, whole:

```python
"""The short side's first trial's compute (docs/specs/00177-short-side-trial-design.md D3-D5): the adopted A2 arms' own short
direction on the core tier while A1's confirmed-bear state holds on BTC, record 47's book carrying it, and its pricings.

A position is a fraction of NAV in EUR notional held over return index k, from close k to close k + 1."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta

from cli.alpha.b4 import _check_lengths, shortfall_carry
from cli.alpha.errors import AlphaError
from cli.portfolio.crossfreq import daily_cadence_governor
from cli.portfolio.crossfreq_system import CrossfreqSystemConfig, apply_whole_book_limits
from cli.risk import apply_position_caps

_BAR = timedelta(hours=4)


def short_sleeve(arms: Sequence[Mapping[str, list[float]]], state: list[bool], *, core: tuple[str, ...]) -> dict[str, list[float]]:
    """Per asset, the mean over `arms` of each arm's short part at the return indices `state` holds, for the `core` assets
    alone; 0.0 everywhere else."""
    if not arms:
        raise AlphaError("no arm to take a short part from")
    n = _check_lengths(arms[0])
    if any(_check_lengths(arm) != n or set(arm) != set(arms[0]) for arm in arms) or len(state) != n:
        raise AlphaError(f"every arm and the state must cover the same assets and {n} return indices")
    if missing := [a for a in core if a not in arms[0]]:
        raise AlphaError(f"core assets {missing} are not in the arms' book")
    return {
        a: [math.fsum(min(0.0, arm[a][k]) for arm in arms) / len(arms) if state[k] and a in core else 0.0 for k in range(n)]
        for a in arms[0]
    }


def book_positions(
    sleeves: Mapping[str, Mapping[str, list[float]]], short: Mapping[str, list[float]], *, config: CrossfreqSystemConfig
) -> dict[str, list[float]]:
    """Record 47's fixed-third combination with `short` added to its A2 sleeve, then the builder's per-asset caps and
    whole-book limits: with a `short` of zeros, the builder's limited book to the bit."""
    n = _check_lengths(short)
    third = 1 / 3
    combined = {
        a: [
            third * sleeves["B"][a][k] + third * sleeves["A1"][a][k] + third * (sleeves["A2"][a][k] + short[a][k]) for k in range(n)
        ]
        for a in config.assets
    }
    return apply_whole_book_limits(apply_position_caps(combined, long_cap=config.long_cap, short_cap=config.short_cap))


def short_part(positions: Mapping[str, list[float]]) -> dict[str, list[float]]:
    return {a: [max(0.0, -p) for p in series] for a, series in positions.items()}


def funding_by_index(prints_ts: list[datetime], prints_rate: list[float], h4_ts: list[datetime]) -> list[float | None]:
    """Per return index k, the sum of the funding rates settled after close k and at or before close k + 1, a print's
    stamp truncated to its hour; None at an index whose close k + 1 lies before the series' first print."""
    if len(prints_ts) != len(prints_rate) or not prints_ts:
        raise AlphaError(f"{len(prints_ts)} print stamps for {len(prints_rate)} rates, and a series needs one print")
    hours = [t.replace(minute=0, second=0, microsecond=0) for t in prints_ts]
    if any(b <= a for a, b in zip(hours, hours[1:])):
        raise AlphaError("funding prints must be strictly increasing by the hour")
    out: list[float | None] = []
    j = 0
    for k in range(len(h4_ts) - 1):
        lo, hi = h4_ts[k] + _BAR, h4_ts[k + 1] + _BAR
        while j < len(hours) and hours[j] <= lo:
            j += 1
        i = j
        while i < len(hours) and hours[i] <= hi:
            i += 1
        out.append(None if hi < hours[0] else math.fsum(prints_rate[j:i]))
        j = i
    return out


def book_net(
    positions: Mapping[str, list[float]],
    returns: Mapping[str, list[float]],
    day_index: list[int],
    *,
    config: CrossfreqSystemConfig,
    short_cost: float,
    carry: Mapping[str, float],
    funding: Mapping[str, list[float | None]],
    stress: float = 1.0,
) -> tuple[list[float], list[float]]:
    """The book's ungoverned and governed net returns. Each asset's long part pays `config.cost_per_side` on its turnover
    from flat and its short part `short_cost`; a short part pays `carry[asset]` per bar and on each increase
    (`shortfall_carry`) and receives `funding[asset]` on its size, an index with no funding reading 0.0. `stress` multiplies
    every charge and no receipt. With no short part and `stress` 1.0 the two series are the builder's to the bit;
    `day_index` is the builder's, one row longer than the returns."""
    n = _check_lengths(positions)
    shorts = short_part(positions)
    borrow = {a: shortfall_carry(shorts[a], rate=stress * rate) for a, rate in carry.items()}
    long_cost = stress * config.cost_per_side
    net: list[float] = []
    prev_long = dict.fromkeys(config.assets, 0.0)
    prev_short = dict.fromkeys(config.assets, 0.0)
    for k in range(n):
        gross, long_turnover, short_turnover, charges = 0.0, 0.0, 0.0, 0.0
        for a in config.assets:
            p = positions[a][k]
            long, short = max(0.0, p), shorts[a][k]
            gross += p * returns[a][k]
            long_turnover += abs(long - prev_long[a])
            short_turnover += abs(short - prev_short[a])
            prev_long[a], prev_short[a] = long, short
            if short:
                received = short * (funding[a][k] or 0.0) if a in funding else 0.0
                charges += (borrow[a][k] if a in borrow else 0.0) - (received if received >= 0 else stress * received)
        net.append(gross - long_turnover * long_cost - short_turnover * (stress * short_cost) - charges)
    multipliers = daily_cadence_governor([*net, 0.0], day_index, config=config.governor)
    return net, [multipliers[k] * net[k] for k in range(n)]


def spells(flags: list[bool]) -> list[tuple[int, int]]:
    """The maximal runs of True, each as (first index, one past its last)."""
    out, start = [], None
    for k, flag in enumerate([*flags, False]):
        if flag and start is None:
            start = k
        elif not flag and start is not None:
            out.append((start, k))
            start = None
    return out


def worst_rally(closes: list[float | None], short: list[float]) -> float:
    """Over the spells an asset is held short, the largest rise of its close from a close inside the spell to a later
    close the spell still holds into; 0.0 when none rises. `closes` is one longer than `short`."""
    worst = 0.0
    for start, end in spells([s > 0 for s in short]):
        low = None
        for c in closes[start : end + 1]:
            if c is not None:
                worst = max(worst, c / low - 1) if low is not None else worst
                low = c if low is None else min(low, c)
    return worst
```

- [ ] **Step 4: Run them** — the same command; expected `5 passed`.
- [ ] **Step 5: Probe and commit** — probes, each through its named case: `book_net`'s receipt left unstressed (`received if received >= 0 else stress * received` → `stress * received`); `funding_by_index`'s half-open interval (`hours[j] <= lo` → `hours[j] < lo`); `short_sleeve`'s gate (`if state[k] and a in core` → `if a in core`). Commit `feat(alpha): the short side's sleeve, book and pricing`.

### Task 2: the family's budget (spec D9)

**Files:**
- Modify: `cli/registry/budget.py`, `tests/test_trial_registry_provenance.py` (`test_the_budgets_and_buckets_are_the_master_plans_literals`), `docs/research/00.master-plan.md` (§12's "Converted to autonomous-with-defaults" paragraph)

- [ ] **Step 1: The failing test** — the literal test's two asserts become `budget.BUDGET == {"A": 40, "B": 25, "C": 10, "S": 3}` and `budget.BUCKET_OF == {…, "P1": None, "S1": "S"}`; `uv run pytest tests/test_trial_registry_provenance.py … -k budgets_and_buckets` fails on the first.
- [ ] **Step 2: The literals** — `BUCKET_OF` gains `"S1": "S"` and `BUDGET` gains `"S": 3`, the comment above them naming the bucket as the short side's, sized by the owner on 2026-12-11; in the master plan, `trial budgets (A=40 per family, B=25, C=10;` becomes `trial budgets (A=40 per family, B=25, C=10, S=3 for the short side's family S1 — [iter-218] in 10.phase4-decisions.md;`, the two names in backticks. The same command: `1 passed`.
- [ ] **Step 3: Probe and commit** — probe: `"S": 3` → `"S": 4` in `budget.py`, through the literal test. Commit `feat(registry): the short side's trial budget`, its message quoting the question the owner was asked on 2026-12-11, "Shall I update the spec so futures decides, with a budget of three trials, and start the review?", and the answer, "yes, please".

### Task 3: the trial — `s1-short-futures` in `cli/research/subjects_s1.py` (spec D2, D4, D5, D8, D11)

**Files:**
- Create: `cli/research/subjects_s1.py`, `tests/test_research_s1_short.py`
- Modify: `cli/research/subjects.py` (one import, one merged entry), `tests/research_family_fixtures.py`, `tests/test_research_subjects_contract.py`, `tests/conftest.py`, `tests/test_conftest_nets.py`, `tests/test_registry_replay.py` (docstring), `README.md` (the `--subject` row), `tests/slow-cases.txt`

- [ ] **Step 1: The fixtures**, in `tests/research_family_fixtures.py`: `_S1_START = datetime(2020, 1, 1, tzinfo=UTC)` and three functions. `_s1_series(root, *, start, end, peak)` writes, for each of `subjects._ASSETS` (index `i`) at 1440 and 240 minutes, one bar per interval opening from `start` through `end`, in `_rows`' column order, with close `100 · exp(0.0001 · min(h, top) − 0.00025 · max(0, h − top)) · (1 + 0.05 · sin(h / 28 + 0.7 · i))`, `h` the hours from `start` to the bar's close and `top` the hours from `start` to `peak` — a rise then a fall, so the state holds and the arms turn short. `_s1_funding_set(root, dataset, symbols, *, first, step, prints, rate)` writes one `<symbol>/funding.parquet` per core asset in `_b2_dataset`'s funding schema, `prints` prints `step` hours apart from `first`, each `rate`. `_s1_trial_dataset(tmp_path)` writes the series 2020-01-01 → 2021-03-01 20:00 with peak 2020-11-16 and `derivatives-funding` by `PERP_SYMBOLS` — first print 2020-03-01 00:00, step 8, 1300 prints, rate 0.0001 — and returns `tmp_path / "data"`.
- [ ] **Step 2: The failing tests** — `tests/test_research_s1_short.py`, five functions, 11 cases, failing at the import of `subjects_s1` until Step 3; a module-scoped fixture `trial` returns `(root, books, funding)` from `_s1_trial_dataset`, `subjects_s1._s1_books(reader, "ohlc-test", None, False)` and `subjects_s1._s1_funding(reader, "derivatives-funding", PERP_SYMBOLS, books.h4_ts)[0]`.
  - `test_a_zero_short_side_is_the_builders_book_to_the_bit`: `book_positions(result.sleeve_positions, zeros)` equals `books.arm_a`, and `book_net` of it under `_s1_futures({})` equals `(result.ungoverned_net, result.governed_net)` with `==`; arm A holds no negative position, arm B's BTC does, and the arms differ on core assets alone.
  - `test_the_record_scores_futures_and_reports_margin_beside_it`: `_s1_window_start(books, funding) == 358`; `m = _s1_metrics(books, funding, start=358, n_trials=1)` has the key set `_S1_METRIC_KEYS`, the registered subject's; `window_start` 358 and `first_engaged_full == first_engaged > 358`; `short_closes` positive; `financing_pct_nav_yr > 0 > trading_pct_nav_yr`; the sensitivity mean below the head-to-head mean; `margin_high_window_price_pct_nav_yr` equal to `price_pct_nav_yr` to `approx`; `margin_high_window_trading_pct_nav_yr < trading_pct_nav_yr`; `margin_high_window_mean_outperf < margin_low_window_mean_outperf <` the head-to-head mean; the high band's window financing twice the low band's to `approx` and both negative; `_s1_verdict(m) is None`. Then, `a1_kill_bar` patched to a dict of ones over its seven keys the build reads, `late = _s1_metrics(…, start=m["first_engaged"] + 10, …)`: `late["first_engaged_full"] == m["first_engaged"] < late["first_engaged"]`, `margin_high_full_price_pct_nav_yr` unchanged to `approx`, and different from `late`'s `margin_high_window_price_pct_nav_yr`.
  - `test_the_futures_window_opens_where_every_core_asset_priced_before_its_first_print_is_funded`: a hand-built `_S1Books` of six stamps, SOL priced from index 3; ETH's and SOL's funding `None` at indices 0–1 gives 2; SOL's `None` at 0–3 gives 4.
  - `test_the_matrix`, 7 rows over `{"arm_a_returns": 27337, "arm_a_ann_sharpe_noc": 1.5609, "passes": 1, "head_to_head_mean_outperf_primary": 1e-6, "head_to_head_spa_p_primary": 0.0499, "max_drawdown_primary": 0.12, "arm_a_max_drawdown_primary": 0.1}`: unchanged → `adopt`; `arm_a_returns` 27336 → `None`; `arm_a_ann_sharpe_noc` 1.56095 → `None`; `passes` 0 → `reject`; mean 0.0 → `reject`; p 0.05 → `park`; `max_drawdown_primary` 0.1201 → `park`.
  - `test_the_trial_reads_the_full_history_alone`: the registered build with an `as_of`, and with a window, raises `SubjectError` matching `drop --window and --as-of`.
- [ ] **Step 3: The module.** Its constants, its books and its scoring are the two fences below, in file order; around them, by contract:
  - `_s1_funding(reader, dataset, symbols, h4_ts)` → `(funding, hours)`: per core asset, `reader.read_series(dataset, f"{symbols[asset]}/funding.parquet", window=(h4_ts[0], h4_ts[-1] + 4 h − 1 s))`, the bounds as `isoformat(sep=" ")`, mapped through `funding_by_index`; `hours` each asset's print stamps truncated to the hour; a `PolarsError` or `RegistryError` re-raised as a `SubjectError` naming `dataset/relpath`.
  - `_s1_margin(band)` → `{"short_cost": _RECORD44_CONFIG.cost_per_side, "carry": {a: margin_rate(a, band=band) for a in _S1_CORE}, "funding": {}}`; `_s1_futures(funding, *, receipts=True)` → `{"short_cost": _S1_FUTURES_COST, "carry": {}, "funding": funding}`, with `receipts=False` every rate `f` replaced by `min(f, 0.0)` and a `None` kept; `_s1_nets(books, **priced)` → `book_net(books.arm_b, books.returns, books.result.day_index, config=_RECORD44_CONFIG, **priced)`.
  - `_s1_window_start(books, funding)` → the largest, over the core assets whose first priced index precedes their first funded index, of that funded index; 0 when none does.
  - `_S1_SIDE_KEYS`: the six keys of `_s1_side`'s dict, in its order; `_S1_METRIC_KEYS`: the frozenset of the 35 keys `_s1_metrics` names and the 24 names `margin_<band>_<span>_<key>` its closing loop writes.
  - `_build_s1_short_futures(reader, dataset, window, as_of=None, accept_holes=False)`: a window or an as-of is refused with `SubjectError(f"{_b2_over('s1-short-futures', window)}: it reads a frozen set's full history, never a window or the rolling dataset as of a day: drop --window and --as-of")`; else `_s1_metrics(books, funding, start=_s1_window_start(books, funding), n_trials=_S1_N_TRIALS)` over `_S1_PROXY` by `PERP_SYMBOLS`, the count read from the module at call time; `EVALUATION_ERRORS` re-raised as `SubjectError(f"{_b2_over('s1-short-futures', None)} of {dataset}: {exc}")`.
  - `S1_SUBJECTS`: `Subject("s1-short-futures", (1440, 240), _RECORD44_CONFIG.assets, _build_s1_short_futures, spec=_SPEC, metric_keys=_S1_METRIC_KEYS, seeds=(42,), verdict=_s1_verdict, no_verdict="instrument finding: arm A does not rebuild record 47's book, 27337 returns at Sharpe 1.5609; no verdict, no trial spent", family="S1", n_trials=_S1_N_TRIALS)`.

```python
_SPEC = "docs/specs/00177-short-side-trial-design.md"
# Each a value of the trial the spec's hash fixes; another value is a new subject under a new spec.
_S1_CORE = ("BTC", "ETH", "SOL", "XRP")
_S1_STATE = {"window": 1200, "band": 0.0, "lookbacks": (120, 360, 720)}
_S1_FUTURES_COST = 0.0025
_S1_SPA_BELOW = 0.05
_S1_DRAWDOWN_BOUND = 1.2
_S1_N_TRIALS = 1
_S1_SUBTOTAL_END = datetime(2026, 11, 1, tzinfo=UTC)
_S1_PROXY = "derivatives-funding"
_S1_PROXY_RECENT = "derivatives-funding-20261211"
_S1_KRAKEN = "kraken-futures-funding-20261211"
_S1_KRAKEN_SYMBOLS = {"BTC": "PF_XBTUSD", "ETH": "PF_ETHUSD", "SOL": "PF_SOLUSD", "XRP": "PF_XRPUSD"}


class _S1Books(NamedTuple):
    h4_ts: list[datetime]
    h4_prices: dict[str, list[float | None]]
    close: list[datetime]
    returns: dict[str, list[float]]
    result: CrossfreqSystemResult
    arm_a: dict[str, list[float]]
    arm_b: dict[str, list[float]]
    state: list[bool]


def _s1_books(reader: ObservedReader, dataset: str, as_of: str | None, accept_holes: bool) -> _S1Books:
    """Both arms' limited positions and arm A's own build, and no return of arm B."""
    _, _, h4_ts, h4_prices, result = _crossfreq_book(reader, dataset, None, as_of, accept_holes)
    config = _RECORD44_CONFIG
    fed = _ffill_btc(h4_prices)
    state = btc_short_state(fed["BTC"], **_S1_STATE)
    arms = [
        a2_book_returns(
            fed,
            config=A2Config(
                lookbacks=lookbacks,
                short="on",
                target_vol=target_vol,
                vol_lookback=_A2_LOOKBACK,
                basket_lookback=_A2_LOOKBACK,
                periods_per_year=_PPY_4H,
            ),
        )["asset_positions"]
        for lookbacks, target_vol in config.a2_arms
    ]
    n = result.n_periods
    returns = {a: [r if r is not None else 0.0 for r in _asset_returns(fed[a])] for a in config.assets}
    arm_a = book_positions(result.sleeve_positions, {a: [0.0] * n for a in config.assets}, config=config)
    arm_b = book_positions(result.sleeve_positions, short_sleeve(arms, state, core=_S1_CORE), config=config)
    return _S1Books(h4_ts, h4_prices, close_grid(h4_ts), returns, result, arm_a, arm_b, state)
```

```python
def _s1_side(books: _S1Books, pricing: dict, first: int) -> dict[str, float]:
    """From return index `first` under `pricing`: arm B's governed net against arm A's, and the ungoverned difference split
    into the positions' price effect, the financing the pricing charges or pays, and the trading that remains."""
    n, assets = len(books.close), _RECORD44_CONFIG.assets
    raw_b, gov_b = _s1_nets(books, **pricing)
    unfinanced = _s1_nets(books, short_cost=pricing["short_cost"], carry={}, funding={})[0]
    gov_a = books.result.governed_net
    price = math.fsum((books.arm_b[a][k] - books.arm_a[a][k]) * books.returns[a][k] for a in assets for k in range(first, n))
    financing = math.fsum(raw_b[first:]) - math.fsum(unfinanced[first:])
    whole = math.fsum(raw_b[first:]) - math.fsum(books.result.ungoverned_net[first:])
    a_year = _PPY_4H * 100 / (n - first)
    return {
        "mean_outperf": statistics.fmean(b - a for b, a in zip(gov_b[first:], gov_a[first:], strict=True)),
        "contribution_pct_nav_yr": (math.fsum(gov_b[first:]) - math.fsum(gov_a[first:])) * a_year,
        "price_pct_nav_yr": price * a_year,
        "trading_pct_nav_yr": (whole - price - financing) * a_year,
        "financing_pct_nav_yr": financing * a_year,
        "max_drawdown": max_drawdown(gov_b[first:]),
    }


def _s1_metrics(books: _S1Books, funding: dict[str, list[float | None]], *, start: int, n_trials: int) -> dict:
    """The futures pricing judged over the returns from `start`: the kill bar from it, the head-to-head and the short side's
    size from the first return index at or after it where the arms differ. The margin pricing is reported beside it at both
    bands, over that span and from the arms' first difference in the full history. The governor's state at `start` is the
    full path's."""
    config, n, close = _RECORD44_CONFIG, len(books.close), books.close
    differ = [k for k in range(n) if any(books.arm_b[a][k] != books.arm_a[a][k] for a in config.assets)]
    first = next((k for k in differ if k >= start), n)
    if n - first < 2:
        raise ValidationError(f"{n - first} return indices follow the short side's first engagement, and the head-to-head needs 2")
    pricing, gov_a = _s1_futures(funding), books.result.governed_net
    gov_b, gov_x15 = _s1_nets(books, **pricing)[1], _s1_nets(books, **pricing, stress=1.5)[1]
    bench = benchmark_4h_net_of_cost(books.h4_prices, cost_per_side=config.cost_per_side)
    bar = a1_kill_bar(
        gov_b[start:],
        bench[start:],
        n_trials=n_trials,
        var_trials=0.0,
        mean_block=30,
        seed=42,
        cost_stressed_returns=gov_x15[start:],
        regime_slices=calendar_year_slices(gov_b[start:], books.h4_ts[start:]),
        benchmark_slices=calendar_year_slices(bench[start:], books.h4_ts[start:]),
        decisive_start=max(DECISIVE_START - start, 0),
        n_resamples=_N_RESAMPLES,
    )
    head = net_of_cost_verdict(gov_b[first:], gov_a[first:], mean_block=30, seed=42, n_resamples=_N_RESAMPLES)
    side = _s1_side(books, pricing, first)
    shorts = short_part(books.arm_b)
    held = [any(shorts[a][k] > 0 for a in config.assets) for k in range(n)]
    out = {
        "arm_a_returns": len(gov_a),
        "arm_a_ann_sharpe_noc": sharpe(gov_a, periods_per_year=_PPY_4H),
        "window_start": start,
        "first_engaged": first,
        "first_engaged_full": differ[0],
        "primary_returns": n - first,
        "passes": int(bar["passes"]),
        "dsr": bar["dsr"],
        "dsr_pass": int(bar["dsr_pass"]),
        "spa_p_decisive": bar["spa_p_value"],
        "spa_pass": int(bar["spa_pass"]),
        "cost_stress_pass": int(bar["cost_stress_pass"]),
        "worst_slice_relative_pass": int(bar["worst_slice_pass"]),
        "head_to_head_mean_outperf_primary": head["mean_outperformance"],
        "head_to_head_spa_p_primary": head["spa_p_value"],
        "sensitivity_mean_outperf_primary": _s1_side(books, _s1_futures(funding, receipts=False), first)["mean_outperf"],
        "max_drawdown_primary": side["max_drawdown"],
        "arm_a_max_drawdown_primary": max_drawdown(gov_a[first:]),
        "arm_a_max_drawdown_full": max_drawdown(gov_a[differ[0] :]),
        "ann_sharpe_noc": sharpe(gov_b[start:], periods_per_year=_PPY_4H),
        "arm_a_ann_sharpe_noc_window": sharpe(gov_a[start:], periods_per_year=_PPY_4H),
        **{key: side[key] for key in _S1_SIDE_KEYS[1:5]},
        "net_per_year": per_year_sums(gov_b[start:], close[start:]),
        "arm_a_net_per_year": per_year_sums(gov_a[start:], close[start:]),
        "max_drawdown_per_year": per_year_max_drawdown(gov_b[start:], close[start:]),
        "arm_a_max_drawdown_per_year": per_year_max_drawdown(gov_a[start:], close[start:]),
        "short_closes_per_year": per_year_counts(held[start:], close[start:]),
        "short_closes": sum(held[start:]),
        "short_share": sum(held[start:]) / (n - start),
        "short_gross_mean": statistics.fmean(math.fsum(shorts[a][k] for a in config.assets) for k in range(first, n)),
        "episodes": len(spells(held[start:])),
        "worst_rally_per_asset": {a: worst_rally(books.h4_prices[a][start:], shorts[a][start:]) for a in _S1_CORE},
    }
    for band in ("high", "low"):
        for span, at in (("window", first), ("full", differ[0])):
            out |= {f"margin_{band}_{span}_{key}": value for key, value in _s1_side(books, _s1_margin(band), at).items()}
    return out


# The spec's matrix: a change to it is a new spec and a new trial, never an edit here.
def _s1_verdict(m: dict) -> str | None:
    if m["arm_a_returns"] != RECORD_47_RETURNS or abs(m["arm_a_ann_sharpe_noc"] - RECORD_47_SHARPE) >= SHARPE_TOLERANCE:
        return None
    if not m["passes"] or m["head_to_head_mean_outperf_primary"] <= 0:
        return "reject"
    if m["head_to_head_spa_p_primary"] >= _S1_SPA_BELOW:
        return "park"
    return "adopt" if m["max_drawdown_primary"] <= _S1_DRAWDOWN_BOUND * m["arm_a_max_drawdown_primary"] else "park"
```

- [ ] **Step 4: The registrations** — `cli/research/subjects.py`: `from cli.research.subjects_s1 import S1_SUBJECTS` after the `subjects_p1` import and `**S1_SUBJECTS,` after `**C3_SUBJECTS,`. `tests/test_research_subjects_contract.py`: `subjects_s1` imported and appended to `SUBJECT_MODULES`; `_RULED_FIXTURES` gains `"s1-short-futures"` → `_s1_trial_dataset`; `_DECLARED_COUNT` gains `"s1-short-futures": "_S1_N_TRIALS"`; the families dict gains `("S1", 1)`; `_CONTRACT_DATASETS` gains the name → `(_s1_trial_dataset(tmp_path), _S1_START)`. `tests/conftest.py`'s research tuple and `tests/test_conftest_nets.py`'s map (`{"research"}`) and liquidations exclusion list each gain `"test_research_s1_short.py"`. `tests/test_registry_replay.py`'s docstring names `cli/research/subjects_s1.py`. `README.md`'s `--subject` row gains, before `p1-reprice`: `s1-short-futures` — record 47's book with a short side, the 4h arms' own short direction on BTC, ETH, SOL and XRP while BTC is in a confirmed bear, priced for Kraken futures and read against the bar and against record 47's book, its Kraken spot-margin pricing reported beside it; `ohlc-full` and the `derivatives-funding` set's rows to its last close, no `--window` and no `--as-of`.
- [ ] **Step 5: Run** — each its own call: `uv run pytest tests/test_research_s1_short.py …` → `11 passed`; `uv run pytest tests/test_research_subjects_contract.py … -k "s1-short-futures or declare_their_families or names_every"` → `15 passed`; `uv run pytest tests/test_research_subjects_frozen.py tests/test_conftest_nets.py tests/test_internal_terms_not_operator_visible.py …` → every case passes. The author's run put four of these at 10 s or more — the contract's `defaults_move`, `…-evaluates` and `deflates` rows and `test_the_record_scores_futures_and_reports_margin_beside_it` — and the first case to use `trial`, which pays the fixture's build, on the line: 9.99 s and 10.84 s over two runs.
- [ ] **Step 6: Probe and commit** — probes through `test_the_matrix`'s rows and the window case, none slow: `>= _S1_SPA_BELOW` → `> _S1_SPA_BELOW` (the `park` row at 0.05); `<= 0` → `< 0` (the `reject` row at 0.0); `_S1_DRAWDOWN_BOUND = 1.2` → `1.3` (the `park` row at 0.1201); `_s1_window_start`'s `priced < funded` → `True`. The slow cases' guards — the zero-short identity, the pricing signs and the margin spans — are recorded `probe skipped: slow case`. Commit `feat(research): the short side's trial, judged as futures`.

### Task 4: the recent-period reading — `s1-short-recent` (spec D10)

**Files:**
- Modify: `cli/research/subjects_s1.py`, `tests/test_research_s1_short.py`, `tests/research_family_fixtures.py`, `tests/test_research_subjects_contract.py`, `README.md`, `tests/slow-cases.txt`

- [ ] **Step 1: The fixture and the failing test** — `_S1_RECENT_FROM = datetime(2025, 1, 1, tzinfo=UTC)` and `_s1_recent_dataset(tmp_path, *, kraken_prints=8055)`: the series 2025-01-01 → 2026-11-10 20:00, peak 2026-08-20; `derivatives-funding-20261211` by `PERP_SYMBOLS`, first print 2025-01-01, step 8, 1998 prints, rate 0.0001; `kraken-futures-funding-20261211` by `subjects_s1._S1_KRAKEN_SYMBOLS`, first 2025-12-10 09:00, step 1, `kraken_prints` prints, rate 0.00002. `test_the_recent_reading_scores_the_returns_after_the_history`: `_s1_books` built once over it and patched in; the registered build returns `_S1_RECENT_KEYS`; `(in_sample_returns, slice_returns, subtotal_returns) == (2729, 1344, 1284)`; the months are `2026-04` … `2026-11`; no short in April and some after; per series the months sum to `…_net_whole` and the first seven to `…_net_apr_oct`; `margin_low_net_whole > margin_net_whole`; `proxy_overlap_returns == 1264` — the proxy's last print is 2026-10-28 16:00 — and `funding_kraken_less_proxy > 0`; `kraken_missing_hours` an empty list per core asset. With the 2026-10-30 03:00 row filtered out of `PF_XBTUSD/funding.parquet`, the build's `kraken_missing_hours` is `["2026-10-30T03Z"]` for BTC and empty for the others, `futures_net_whole` lower than before and `margin_net_whole` the same. Over `_s1_recent_dataset(tmp_path, kraken_prints=8054)` the build raises `SubjectError` matching `Kraken's own funding over every one of them`. It fails on the missing subject.
- [ ] **Step 2: The subject** — the fence below; `_S1_RECENT_KEYS`, the frozenset of the nine keys its `out` opens with and, per series, `<name>_net_per_month`, `<name>_net_whole`, `<name>_net_apr_oct` and `<name>_max_drawdown`; then `_build_s1_short_recent(reader, dataset, window, as_of=None, accept_holes=False)`: a window is refused (`… it scores a slice of the full build and reads no window: drop --window`); `_s1_books(reader, dataset, as_of, accept_holes)`, then `_s1_recent_metrics(books, *proxy, *kraken)`, `proxy` `_s1_funding`'s pair over `_S1_PROXY_RECENT` by `PERP_SYMBOLS` and `kraken` its pair over `_S1_KRAKEN` by `_S1_KRAKEN_SYMBOLS`; errors as the trial's. Registered as `Subject("s1-short-recent", (1440, 240), _RECORD44_CONFIG.assets, _build_s1_short_recent, spec=_SPEC, metric_keys=_S1_RECENT_KEYS, seeds=())` — no rule, so no family and no count.

```python
_S1_RECENT_SERIES = ("arm_a", "margin", "margin_low", "futures")


def _s1_recent_metrics(books: _S1Books, proxy: dict, proxy_hours: dict, kraken: dict, kraken_hours: dict) -> dict:
    config, close, day_index = _RECORD44_CONFIG, books.close, books.result.day_index
    lo, hi = prefix_end(books.h4_ts, REFERENCE_LAST_BAR), len(close)
    proxy_end, kraken_end = (min(hours[a][-1] for a in _S1_CORE) for hours in (proxy_hours, kraken_hours))
    if hi - lo < 2 or kraken_end < books.h4_ts[-1] + timedelta(hours=3) or any(kraken[a][lo] is None for a in _S1_CORE):
        raise ValidationError(
            f"{hi - lo} returns follow the close at 2026-04-01 00:00, Kraken's funding ending {kraken_end}: the reading needs 2 "
            "returns and Kraken's own funding over every one of them"
        )
    # Kraken's own funding from the first return after the history, the proxy's before it, as the futures record priced those returns.
    spliced = {a: [kraken[a][k] if k >= lo else proxy[a][k] for k in range(hi)] for a in _S1_CORE}
    shorts = short_part(books.arm_b)
    nets = (
        books.result.governed_net,
        _s1_nets(books, **_s1_margin("high"))[1],
        _s1_nets(books, **_s1_margin("low"))[1],
        _s1_nets(books, **_s1_futures(spliced))[1],
    )
    months = [f"{t:%Y-%m}" for t in close[lo:hi]]
    subtotal = sum(1 for t in close[lo:hi] if t < _S1_SUBTOTAL_END)
    both = [k for k in range(lo, hi) if close[k] < proxy_end]
    held = [any(shorts[a][k] > 0 for a in config.assets) for k in range(lo, hi)]
    due = {close[lo] + timedelta(hours=j) for j in range(1, 4 * (hi - lo))}
    out: dict = {
        "in_sample_returns": lo,
        "in_sample_sharpe": sharpe(nets[0][:lo], periods_per_year=_PPY_4H),
        "slice_returns": hi - lo,
        "subtotal_returns": subtotal,
        "short_closes_per_month": {m: sum(h for h, x in zip(held, months, strict=True) if x == m) for m in dict.fromkeys(months)},
        "worst_rally_per_asset": {a: worst_rally(books.h4_prices[a][lo:], shorts[a][lo:hi]) for a in _S1_CORE},
        # An hour Kraken's copy lacks carries no funding; every hour after the slice's first close but the last close's is due.
        "kraken_missing_hours": {a: [f"{t:%Y-%m-%dT%HZ}" for t in sorted(due - set(kraken_hours[a]))] for a in _S1_CORE},
        "proxy_overlap_returns": len(both),
        "funding_kraken_less_proxy": math.fsum(
            shorts[a][k] * (kraken[a][k] - (proxy[a][k] or 0.0)) for a in _S1_CORE for k in both
        ),
    }
    for name, values in zip(_S1_RECENT_SERIES, nets, strict=True):
        out[f"{name}_net_per_month"] = {
            m: math.fsum(v for v, x in zip(values[lo:hi], months, strict=True) if x == m) for m in dict.fromkeys(months)
        }
        out[f"{name}_net_whole"] = math.fsum(values[lo:hi])
        out[f"{name}_net_apr_oct"] = math.fsum(values[lo : lo + subtotal])
        out[f"{name}_max_drawdown"] = max_drawdown(values[lo:hi])
    return out
```

- [ ] **Step 3: The registrations and the run** — `_CONTRACT_DATASETS` gains `"s1-short-recent"` → `(_s1_recent_dataset(tmp_path), _S1_RECENT_FROM)`; the README row gains `s1-short-recent` — the same books scored on the returns after 2026-03-31, by month, with Kraken's own futures funding; `ohlc-rolling` as of a day, no rule, kept with `--reading`. `uv run pytest tests/test_research_s1_short.py …` → `12 passed`; `uv run pytest tests/test_research_subjects_contract.py … -k "s1-short-recent"` → `12 passed`, its `defaults_move` and `evaluates` rows and the new case slow.
- [ ] **Step 4: Commit** — every guard this task adds sits behind a slow case: `probe skipped: slow case`. Commit `feat(research): the short side's recent-period reading`.

### Task 5: Kraken's funding, frozen — `cli/derivatives/kraken_funding.py` (spec D10)

**Files:**
- Create: `cli/derivatives/kraken_funding.py`, `tests/test_derivatives_kraken_funding.py`

- [ ] **Step 1: The failing test** — one case: a 48-hour answer `{"rates": [{"timestamp": "2025-12-10T09:00:00Z", "fundingRate": …, "relativeFundingRate": 1e-5 · (j − 3)}, …]}` with hour 5 left out, saved as `funding-PF_XBTUSD.json`, freezes into `tmp_path / "data" / "kraken-test"`; `ObservedReader.read_series` over 10:00–15:59:59 returns `[-2e-5, -1e-5, 0.0, 1e-5, 3e-5]` at `interval_hours` 1 and `vouched_status()` reads `checked (1 vouched hashes)`; the manifest's `provenance` carries `missing_hours == {"PF_XBTUSD": ["2025-12-10T14:00:00+00:00"]}`, `raw_sha256` keyed by the file's name, and the `source` passed; a second freeze into the same root raises `DerivativesError` matching `written once`; with the rate after the hole deleted too, a freeze into a new root raises `neither one hour nor two after 2025-12-10 13:00` and leaves no directory.
- [ ] **Step 2: The module** — `freeze_kraken_funding(raw: Mapping[str, Path], out_root: Path, *, written_at: str, source: str) -> dict`: refuses an `out_root` that exists; per symbol parses the file's `rates`, `ts` from `timestamp` (an offset required), `funding_rate` from `relativeFundingRate`, `interval_hours` 1, in `build_funding_substrate`'s schema; refuses, before anything is written, a series with no rate, a non-finite rate or a stamp followed by one neither one hour nor two after it, each as a `DerivativesError` naming the file; a stamp followed two hours later is one missing hour, kept as a hole and listed, as an ISO stamp, under `missing_hours[symbol]`; writes `<symbol>/funding.parquet` with `write_parquet` and `manifest.json` from `build_manifest({relpath: series_entry(frame, relpath)}, written_at=written_at, provenance={"source": source, "raw_sha256": {<file name>: <sha256 of its bytes>}, "missing_hours": missing_hours})`, and returns the manifest. `uv run pytest tests/test_derivatives_kraken_funding.py …` → `1 passed`.
- [ ] **Step 3: Probe and commit** — probes through the case: the gap check widened to admit three hours (`(_HOUR, 2 * _HOUR)` → `(_HOUR, 2 * _HOUR, 3 * _HOUR)`), and the field read as `fundingRate`. Commit `feat(derivatives): freeze a saved copy of Kraken's futures funding`.

### Task 6 (the controller): the reads, the hash, the run and its record

- [ ] **Step 1: The reads** — the trio over `develop..HEAD` (`pre-review`, `review`, `re-review` over each fix range), the hash rule in every brief. The step goes on once it has closed with no open Critical or Important and `git diff --quiet <the tip the last read names> -- cli/ tests/ README.md docs/` exits 0.
- [ ] **Step 2: The positions check, then the hash** — the program below, saved under `.tmp/controller/` and run from the worktree root; it reads positions and arm A's own returns, and no return of arm B. Expected, exactly: `True 0.0`, then `27337 8953 6963 160 1199 13678 3671 77` — the returns, the state's closes, the closes short, the episodes, the first index the arms differ at, the futures window's start, and the closes short and episodes inside it (the spec's measured basis). Any other line stops the task: the code is not the spec's rule. Then `sha256sum docs/specs/00177-short-side-trial-design.md`, pasted into the SDD ledger.

```python
from pathlib import Path

from cli.alpha.short_side import book_net, short_part, spells
from cli.derivatives.funding import PERP_SYMBOLS
from cli.registry.observed import ObservedReader
from cli.research import subjects_s1 as s1
from cli.research.subject_core import _RECORD44_CONFIG

reader = ObservedReader(Path("data"))
books = s1._s1_books(reader, "ohlc-full", None, False)
funding, _ = s1._s1_funding(reader, "derivatives-funding", PERP_SYMBOLS, books.h4_ts)
start, n, shorts = s1._s1_window_start(books, funding), len(books.close), short_part(books.arm_b)
held = [any(shorts[a][k] > 0 for a in shorts) for k in range(n)]
first = next(k for k in range(n) if any(books.arm_b[a][k] != books.arm_a[a][k] for a in shorts))
arm_a = book_net(books.arm_a, books.returns, books.result.day_index, config=_RECORD44_CONFIG, **s1._s1_margin("high"))
print(arm_a == (books.result.ungoverned_net, books.result.governed_net), min(map(min, books.arm_a.values())))
print(n, sum(books.state), sum(held), len(spells(held)), first, start, sum(held[start:]), len(spells(held[start:])))
```

- [ ] **Step 3: The run** — the develop check first, each its own call: `git fetch origin develop`, then `git diff --quiet $(git merge-base HEAD origin/develop) origin/develop -- docs/reference/trial-registry.jsonl docs/reference/reading-ledger.jsonl; echo rc=$?` — `rc=0`, else STOP. Then:

```bash
spec_hash='<the sha256 Step 2 pasted into the SDD ledger>'
uv run zcrypto research eval --subject s1-short-futures --dataset ohlc-full --register \
  --iteration iter-218 --family S1 --spec-hash "$spec_hash" --n-trials 1 \
  --variant S1-a2short-bear-core4-futures-v1 \
  --notes 'Record 47 (P1-crossfreq-fixedthird-twelve-leg-basket-btczero) with a short side: its three A2 arms own short direction on BTC, ETH, SOL and XRP while BTC is in a confirmed bear, added to the A2 sleeve before the fixed-third combination, the caps and the whole-book limits; priced for Kraken futures at 0.0025 a side on the short part with Binance USDT-M realized funding as the proxy; kill bar and head-to-head against record 47 from return index 13678 over ohlc-full; the Kraken spot-margin pricing of the same path reported in the margin_ keys and deciding nothing.'
echo "rc=$?"
```

  expected: `rc=0`, `arm_a_returns` 27337, `window_start` 13678, `first_engaged` 13678, `first_engaged_full` 1199, `primary_returns` 13659, `short_closes` 3671, `episodes` 77; one record appended, trial 67, or on the instrument finding one reading and no trial.
- [ ] **Step 4: The record's commit, its verdict entry, the replay** — through `iteration-closeout`, `docs/research/10.phase4-decisions.md` takes the verdict entry for S1 trial 1: the matrix row that fired, the bar's legs, the head-to-head's mean and p against 0.05, the waived-receipts sensitivity, both arms' drawdown, the contribution and its price, trading and financing parts in % of NAV a year, the margin pricing's six figures at each band over the futures window and over the full history, the per-year maps, the share short, the episodes, the worst rally per asset, spec D7's contamination, and what D12 says the verdict changes. On a record, `"s1-short-futures": 1` joins `LANDED_N_TRIALS` and the literal `test_each_landed_subjects_n_trials_is_frozen_at_its_literal` holds. One commit, the registry line with them, its message carrying the run's printed metrics and that test's result line. Then `uv run pytest tests/test_registry_replay.py -q -p no:cacheprovider --basetemp=.tmp/controller/pt -k "trial-67"`; expected `1 passed`.

### Task 7 (the controller): Kraken's set and the recent-period reading (spec D10)

- [ ] **Step 1: The freeze, once** — after Task 6's record commit. From the worktree root, `RAW` the main checkout's `.local/shorts/kraken-futures-funding-20261211`, which holds `funding-PF_XBTUSD.json`, `funding-PF_ETHUSD.json`, `funding-PF_SOLUSD.json` and `funding-PF_XRPUSD.json`, `OUT` the main checkout's `data/kraken-futures-funding-20261211`, `SOURCE` the endpoint as the copy's fetch recorded it:

```bash
uv run python -c "
import sys
from datetime import UTC, datetime
from pathlib import Path
from cli.derivatives.kraken_funding import freeze_kraken_funding
raw, out = Path(sys.argv[1]), Path(sys.argv[2])
files = {s: raw / f'funding-{s}.json' for s in ('PF_XBTUSD', 'PF_ETHUSD', 'PF_SOLUSD', 'PF_XRPUSD')}
manifest = freeze_kraken_funding(files, out, written_at=datetime.now(UTC).isoformat(timespec='seconds'), source=sys.argv[3])
print({k: (v['rows'], v['first_ts'], v['last_ts']) for k, v in manifest['series'].items()})
print(manifest['provenance']['missing_hours'])
" "$RAW" "$OUT" "$SOURCE"
```

  expected: four series, each from `2025-12-10T09:00:00+00:00` to an hour of 2026-12-11, then the missing hours — by the coordinator's read of 2026-12-11, 2026-05-09T06 for BTC and ETH, 2026-10-30T03 for all four, and two more per symbol before 2026-04-01. A refusal — two hours or more missing in a row — stops the task and goes to the owner; nothing is patched. `docs/reference/data-catalog-full.md` takes the set's entry in the form of `btc-onchain-20261124T162656Z`'s — producer, layout, schema, consumption convention, the caveats that Kraken's public history serves one rolling year, that a missing hour carries no funding and is listed in the manifest, and that the stamp is read as the settlement hour, which can move each return's funding by at most one hour; consumer `s1-short-recent` — committed. The set joins no `authored_sets`: it stays on this workstation.
- [ ] **Step 2: The as-of and the instrument** — `ohlc-rolling`, `derivatives-funding-20261211` and `kraken-futures-funding-20261211` linked into the worktree's `data/` from the main checkout's. `<AS_OF>` is `ohlc-rolling`'s head on the run day and at most 2026-12-10; `uv run zcrypto data rolling verify --as-of <AS_OF>` prints its line (for 2026-12-09: `302e2094fae0f4038ff4e9195e8d94fa9a340dbe968a9d090f806b5e8e49d907 files=852`). A head past 2026-12-10 needs a later copy of Kraken's funding, read from its endpoint by the owner's hand and frozen under a new name; this plan does not call it. Then the program below, saved as `.tmp/controller/prefix.py` and run as `uv run python .tmp/controller/prefix.py ohlc-rolling <AS_OF>` — arm A alone; expected `27337`, a Sharpe rounding to `1.5609`, the count of returns after the history (1518 for 2026-12-09) and the last bar's stamp; anything else is an instrument finding and the reading does not run.

```python
import sys
from pathlib import Path

from cli.portfolio.revalidation import REFERENCE_LAST_BAR, prefix_end
from cli.registry.observed import ObservedReader
from cli.research.subject_core import _crossfreq_book
from cli.validation import sharpe

_, _, h4_ts, _, result = _crossfreq_book(ObservedReader(Path("data")), sys.argv[1], None, sys.argv[2] if len(sys.argv) > 2 else None)
prefix = prefix_end(h4_ts, REFERENCE_LAST_BAR)
print(prefix, sharpe(result.governed_net[:prefix], periods_per_year=2190), len(result.governed_net) - prefix, h4_ts[-1])
```

- [ ] **Step 3: The reading, once** — no plain eval before or after it:

```bash
uv run zcrypto research eval --subject s1-short-recent --dataset ohlc-rolling --as-of "$AS_OF" --reading \
  --iteration iter-218 --spec-hash "$spec_hash" \
  --notes "Record 47 and the short side of S1 trial 1 scored on the returns after 2026-03-31 over ohlc-rolling as of $AS_OF: margin at the high and the low band, futures with Kraken's own hourly funding, an hour its copy lacks carrying none; read once, after the S1 verdict was committed; not holdout evidence."
echo "rc=$?"
```

  expected: `rc=0`, `in_sample_returns` 27337, `slice_returns` Step 2's count, `subtotal_returns` 1284, `kraken_missing_hours` the hours Step 1 printed that fall after 2026-04-01 00:00 and before the last close, one reading appended.
- [ ] **Step 4: The reading's entry** — through `iteration-closeout`, an `[iter-218]` entry: per series the net by month, over the whole period and over 2026-04-01 to 2026-10-31, the drawdowns, the closes short by month, the worst rally per asset, `funding_kraken_less_proxy` over its overlap, the hours Kraken's copy lacks, and what spec D10 says the reading changes in the direction it fell — never the words holdout or out-of-sample evidence. Committed with the ledger line; its replay case, `-k "reading-<id>"`, passes.
- [ ] **Step 5: The delta read, the unlink, the push** — the commits after Task 6 Step 1's tip take a delta read (`pre-review`, then `review`); every link under the worktree's `data/` is unlinked before the worktree goes and the main checkout's `data/` listed after; the pull request is `open-pr`'s.

Decisions log: the ruling, the variant pick and the deciding pricing with the budget are on the branch (`docs/research/10.phase4-decisions.md`, `[iter-218]`); Task 6 Step 4 writes the verdict, Task 7 Step 4 the reading.
