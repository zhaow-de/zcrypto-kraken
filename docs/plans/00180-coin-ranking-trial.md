# The coin ranking's one trial — Kraken's perpetual coins ranked daily by 24 spot inputs, long the top fifth and short the bottom — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The code of the one trial of family `R1`, read and proven on made-up prices; its two datasets frozen; and every check of spec D8 that needs no return passed on the real inputs. There the plan stops. The owner approved the build on 2026-12-16 and not the run; *After the owner's word*, the last section, holds the run's steps.

**Architecture:** `cli/alpha/coin_ranking.py` is the whole rule as pure functions over numpy arrays, used alike by the trial and by the check against the made-up-price script. `cli/derivatives/ranking_sets.py` freezes the two sets from files already saved. `cli/research/subjects_r1.py` reads the sets into those arrays and holds two subjects, `r1-coin-ranking-checks` without a rule or a return and `r1-coin-ranking` with both, merged into the frozen registry module as `S1_SUBJECTS` is. Nothing under `cli/engine`, `cli/capture` or `infra/` changes.

**Tech Stack:** Python 3.15, numpy, polars, `cli.registry.observed.ObservedReader`, `cli.data.manifest`, pytest, `infra/scripts/mutate-probe.sh`.

**Spec:** `docs/specs/00180-coin-ranking-trial-design.md`, by decision number; its figures and scripts are on the page the Global Constraints name.

## Global Constraints

- **The page** is `docs/reference/derivations/coin-ranking-checks.md`.
- **The hash rule (spec D9):** nobody computes a return of this rule, or of any part of it, on real prices: not the book, a side, a sleeve, a year, a rank correlation or the list's average. Tasks 1 to 5 prove everything on hand-worked series and the made-up sets of `tests/ranking_fixtures.py`. `ls -A data` in the worktree prints `.gitignore` alone until Task 6 Step 5; no dispatch links a set, reads the main checkout's `data/` or `.local/`, reaches a network or runs `zcrypto research eval`. `r1-coin-ranking` is never run on the real sets before the owner's word, not even to see whether it starts.
- **The dates' licence (spec D2):** no opening or closing date of a real contract enters a tracked file, a commit message or a PR body. Fixtures use made-up contracts, and the two sets stay under `data/`, the private hub and, while a replaced pair waits for its deletion, the main checkout's `.local/iter221-replaced-<stamp>/` (Task 6 Step 1).
- **The calendar:** row 0 of every daily array is 2020-10-01, and row `24 × day + hour` of every hourly one is that hour's start. The 01:00 trade of day `t` is row `t`; it reads the bar of `t − 1`, the list of `t`, the cost of the hour 00:00 on `t` for permission, the cost of the hour 01:00 on `t` as its charge, and the price at 01:00 on `t`. Contracts stand in the order of their names and pairs in the order of theirs, which is what "ties by name" rests on.
- **The fences and figures are code that ran** on a scratch implementation at `aae418293`; a name the prose defines is that implementation's. A task departs from one only for a reason its report states. The tasks run in order.
- Commits: Conventional Commits; the message says what changed and carries the result line of the test command it names, pasted; one state-changing git command per Bash call; never an amend, `--no-verify` or `git stash`; every commit ends with the two trailer lines the dispatch names; `uv run pre-commit run -a` clean before each. No operator-read string — a README row, an error, `no_verdict` — names an iteration, a spec number or a decision number.
- Tests: `mkdir -p .tmp/implementer .local/iter221` before the first run; every pytest run carries `-q -p no:cacheprovider --basetemp=.tmp/implementer/pt`, written `…` below. `cli/research/subjects.py` and `README.md` have many direct readers: their runs are split so that each part ends inside the 180 s a command keeps the foreground. Two direct readers hold a case that opens the hub's mount, which no dispatch does: `test_path_order_re_anchors_the_hub_reach_continuous_digest_and_the_move_is_deliberate` in `tests/test_data_manifest.py` and `test_the_hubs_hot_still_holds_every_byte_a_record_cites` in `tests/test_registry_conformance.py`, each left out by `--deselect`. A new case of 10 s or more joins `tests/slow-cases.txt` in its sort order, in the task that adds it; in the scratch tree the longest, Task 5's registering case, took 8.7 s, and 10.2 s beside another suite.
- Probes: each change a Probe step lists is made by `infra/scripts/mutate-probe.sh` on the committed tree, through the case beside it, or where none is named the one that holds the change, with a `--control` that renames the function under test, or the constant in a file without one; the verdict lines go into `.local/iter221/probes-task-<N>.txt`, carried whole into the next commit's message. Every change listed made its case fail in the scratch tree, from a passing start.

## Review Focus

1. **A day too early.** The bar of day `d` is first used by the trade of `d + 1`; the cost that permits a trade is an hour older than the one it pays; a day's funding is the 24 stamps from 01:00 the day before. A build one bar early passed on 40 of 40 empty histories (spec D8). Pinned in Task 1 by `test_a_day_is_forecast…` and `test_a_days_funding…`, in Task 5 by `test_a_trade_pays_the_cost…`.
2. **A check that cannot fail.** Every comparison a check joins has a case that fails it alone: the futures list and the learning list; the newest row of either set; and of the clock, the later data changed, which sees a bar used early once the panel is built, the distances to the price before and to the price after, which see a bar or a price that already stands on a wrong day in it, and, in each quarter by itself, the half of its list that must stand nearest. Task 4's clock cases assert the printed check itself.
3. **A return that leaks.** The checks subject prints no return, and of the price's moves only the clock's count and shares, which do not say which way a price went; and a trial stopped by a check prints and stores its name alone. Task 4 patches every return function to fail; Task 5 reads the whole output and the attempt's log line.
4. **Blocked, closed and absent are three things.** A blocked coin keeps its rank and place and its sleeve stays as it drifted; a closed contract leaves the ranks on its closing day and is closed at 40 bp; a coin without a bar is not ranked and runs off. Task 1 has one hand-worked series for each.
5. **Exactness against the script.** Agreement to 1e-9 needs its small constants, its stable sorts and the fit's sums one column at a time. The script keeps its forecasts in 32-bit numbers, so a near-tie could pick another coin; on the 30 histories of Task 6 Step 2 none did. The coin picked is held seven days and then sold, so a near-tie shows as one stretch of seven or eight days in one history, longer where a trade was blocked; anything wider is a bug. The program prints how many days are off, and the first and the last.

### Task 1: the compute — `cli/alpha/coin_ranking.py` (spec D1 to D4, D7)

**Files:** Create `cli/alpha/coin_ranking.py`, `tests/test_alpha_coin_ranking.py`.

**Interfaces:**
- Consumes: numpy alone; no file access and no date.
- Produces, for Tasks 4 to 6, the constants and types, where `NOT_COINS` is the `frozenset` of the page's name list ("the names left out of the learning list"), all 61 of them:

```python
# D1
SLEEVES = 7
SIDE = 0.4
# D2, a cost in bp a side
LIST_DAYS, LIST_TRADED, LIST_HOURS, LIST_COST = 90, 81, 720, 20.0
LEARNING_USD = 100_000.0
# D3
WINDOW = 61
HORIZON = 5
CUT = 8.0
PENALTY = 0.1
# D4, the two costs in bp a side
FEE = 5e-4
TRADE_COST = 40.0
UNRECORDED_COST = 40.0
# D7
CARRY_OVER = 10

_SPREAD = 12  # the column of `s` among the inputs


class Bars(NamedTuple):
    """Per day and pair: the log close, carried over a missing day; the log of one plus the traded USD, 0 on one; the two wicks;
    whether the day has a bar."""

    close: np.ndarray
    volume: np.ndarray
    upper: np.ndarray
    lower: np.ndarray
    traded: np.ndarray


class Panel(NamedTuple):
    bars: Bars
    usd: np.ndarray  # per day and pair, NaN without a bar
    teaches: np.ndarray  # per pair, whether its name may stand on the learning list
    pair: np.ndarray  # per contract, the column of its USD pair
    opened: np.ndarray  # per contract, a day
    closed: np.ndarray  # per contract, the first day it is gone
    mark: np.ndarray  # per day and contract, the price at 01:00, NaN without one
    cost: np.ndarray  # per hour and contract, bp a side, NaN unrecorded
    funding: np.ndarray  # per hour it starts and contract, a share of the position, NaN unknown


class Plan(NamedTuple):
    """Per day, what the 01:00 trade knows: the lists, the forecasts, the weights wanted of one sleeve and who may be traded."""

    learning: np.ndarray
    futures: np.ndarray
    forecast: np.ndarray
    target: np.ndarray
    allowed: np.ndarray


class Book(NamedTuple):
    """Per day, side (long, short) and coin, shares of NAV; funding is positive when paid."""

    price: np.ndarray
    funding: np.ndarray
    traded: np.ndarray
    crossing: np.ndarray
```

- and these functions, arrays in and arrays out:

```python
carried(x) -> ndarray                                  # each column's last finite value, NaN before its first
bars_of(open_, high, low, close, usd) -> Bars          # logs; a missing day carries the close, its volume 0 and traded False;
                                                       # upper is ln(high / max(open, close)), lower ln(min(open, close) / low)
futures_list(start, panel) -> ndarray                  # per contract, at the quarter that starts on day `start`: opened < start < closed,
                                                       # and over the LIST_DAYS days before it bars of its pair on at least LIST_TRADED,
                                                       # at least LIST_HOURS recorded costs, and their median at most LIST_COST
learning_list(start, panel) -> ndarray                 # per pair, over the same days: teaches, bars on at least LIST_TRADED, and the
                                                       # median of `usd` over the days with a bar at least LEARNING_USD
lists(panel, quarters, first) -> (learning, futures)   # per day; futures from `first` on, a contract out from its closing day
rankable(bars) -> ndarray                              # a bar that day, and the pair's first at least 60 days earlier
model_inputs(bars, columns, end) -> ndarray            # (end, pairs, 24), NaN where the day cannot rank the pair
moves_ahead(bars) -> ndarray                           # the plain return over the next HORIZON days, NaN without a bar at either end
target_weights(forecast, eligible) -> ndarray          # per day at 1.0 a side: n = max(1, round(ranked / 5)), each ±1/n
may_trade(mark, cost_before, gone) -> ndarray          # cost_before <= TRADE_COST, a price, not the day before's price, not gone
plan(panel, *, quarters, learn_from, fits, first, last) -> Plan   # rows 0 to `last`; every fit's lessons start on the day
                                                       # `learn_from`; cost_before is panel.cost's hour 00:00
with_stand_in(funding, quarters) -> ndarray            # an unknown hour at the contract's mean over that quarter, else 0; one
                                                       # before the first quarter stays unknown
daily_funding(funding, first, last) -> ndarray         # funding[24 * (first - 1) + 1 : 24 * last + 1], summed by 24
moves(mark) -> ndarray                                 # a missing price keeps the last; the whole move on its return
crossing_cost(cost, gone) -> ndarray                   # shares; UNRECORDED_COST where gone or unrecorded
t_value(daily) -> float                                # mean / (sqrt(v) / n), v the double sum over the n days, at most
                                                       # CARRY_OVER apart, of (1 − gap / 11) times both deviations from the mean;
                                                       # no name starting `test`, which pytest would collect
list_average(move, listed, priced) -> ndarray          # over the coins listed on the row before and priced on both; row 0 is 0
largest_fall(daily), tax(daily, years, rate) -> float  # a fall counts from the start at 0; a year's loss is carried forward only
rank_correlation(forecast, bars, pair, first) -> float # forecast of day t against moves_ahead of the bar of t − 1, the mean over the
                                                       # days from `first` on whose HORIZON days are over
```

- [ ] **Step 1: The failing tests** — `tests/test_alpha_coin_ranking.py`, 35 cases of 30 functions, on series small enough to work out by hand. `uv run pytest tests/test_alpha_coin_ranking.py …` fails on the import. The cases and what they hold:
  - `test_the_24_inputs_of_a_series_worked_out_by_hand`: 61 days, the log close rising 0.02 and falling 0.01 by turns from 0 (so 0.30 today), the log volume 1 for 57 days and 2 for four, wicks 0.03 and 0.006. In column order, at 1e-6: `−0.01/s, 0, 0.01/(s√5), 0.05/(s√10), 0.1/(s√20), 0.3/(s√60)`; `0.04/0.05, 0.09/0.10, 0.29/0.30`; `1, 0.14/s`; `√0.000216/s, s`; `3.25²/(665·0.017), 0.5`; `1, 1.8 − 65/61, 0.4`; `0.015/√(0.0045·0.95), 0.16/√(0.017·3.2)`; the deviation over the mean of `[0.02, 0.01]×8 + [0.02e, 0.01e]×2`; `18`; `0.03/s, 0.006/s`; with `s = 0.015`. Days before the 61st are NaN.
  - `test_a_place_in_the_range_is_among_the_closes_of_its_own_days_alone`: today at 0.5 among closes of 0 and 1; the close of the first of a range's 10, 20 or 60 days put to −1 or 2 moves its place to 0.75 or 0.25, that of the day before it does not.
  - `test_todays_change_is_one_of_the_five_and_of_the_sixty_whose_spreads_are_compared`: a close of 0 for 60 days and 1 today reads `0.4/(√59/60)`.
  - `test_a_coin_is_ranked_from_its_61st_day_on…`: of 70 days, a full column ranks on 60 to 69; one whose first bar is day 5 and which lacks day 66 ranks on 65, 67, 68, 69. `test_a_missing_bar_carries_the_close_with_no_volume_and_the_wicks…`: closes NaN, 2, NaN, 4 give closes –, 2, 2, 4 and USD 0, 20, 0, 40; the second day rises from 1 to 2 between 0.25 and 5, its wicks the logs of 2.5 above and 4 below, and the fourth falls from 8 to 4 between 0.8 and 12, the logs of 1.5 and 5.
  - `test_equal_values_rank_in_column_order…`: `[3, 1, NaN, 1]` with the third off the list gives `√1.5, −√1.5, 0, 0`; one member alone gives 0; and 64 values alternating 0 and 1 rank the even columns first, each half in column order, which an unstable sort gets wrong.
  - `test_a_lesson_is_the_five_day_return…`: five coins up 10, 12, 800, 50 and 400 % over five days, the fifth off the list and the third without a bar on the last day: targets `−0.14/s, −0.12/s, NaN, 8, NaN`, the mean 0.24 being that of the three that teach, while all four listed coins rank.
  - `test_a_day_is_forecast_from_the_bar_before_it…`: 140 days of 12 pairs with made-up closes, ten on the learning list, one without bars on days 70 to 79, seven contracts over the pairs `[11, 3, 7, 0, 10, 5, 1]`, the first six listed from day 100, fits on 100 and 120. The forecasts of 100, 119, 120 and 130 equal, to 1e-6, `inv(xᵀx + 0.1·rows·I)·xᵀ(y − mean)` over the lessons of 65 to 94, 94, 114 and 114, times the ranks of the inputs of 99, 118, 119 and 129; the seventh contract, never listed, is NaN.
  - `test_the_futures_list_holds…`: nine contracts at a quarter starting on day 100; the first stands on every line at once (81 days, 720 hours, a median of exactly 20 under a higher mean) and is listed; off are 80 days, 20.01 bp, 719 hours, opened on 100, closed on 100; on are closed on 101 and opened on 99. On days 9 and 100 the first has neither bar nor cost, so a window moved by a day drops it, and the 80 days and the 719 hours have all, so a wider one lists them. The learning list's case is built likewise on 81 days and 100,000 USD. `test_a_list_stands_for_its_quarter…`: a contract closing on day 130 of a quarter is listed to 129.
  - `test_a_fifth_is_the_rounded_count…`: 1, 2, 7, 8, 12 and 13 ranked coins pick 0 (one coin is both sides), 1, 1, 2, 2 and 3. `test_equal_forecasts_go_by_name…`: forecasts 5, 1, 5, 1, 3, 3 and 2 with two more coins unranked take the first 5 long and the first 1 short, one a side.
  - `test_a_coin_is_traded_only…`: 40 bp yes; 40.01, unrecorded, no price, the same price and a closed contract no; a price back after a gap yes.
  - The book at 0.7 a side, so 0.1 a sleeve. `test_a_sleeve_drifts…`: long and short moved by 10 and −20 % at a funding of 1 and 2 % earn 0.01 and 0.02 and pay 0.001 and −0.002; the last day closes 0.11 and 0.08, a blocked coin among them, and opens nothing. `test_a_coin_blocked_at_its_turn…`: bought on 0, doubled, blocked on 7, up by half, sold on 14 at 0.3 and on no other day. `test_a_blocked_coin_keeps_its_rank…`: the best of four blocked, only the short is traded. `test_a_contract_removed_while_held…`: 0.1 bought on 0 and on 1, the last price up by half on 2, gone on 3: 0.3 traded on 3 at 40 bp, though that hour shows 10, and a short beside it the same.
  - `test_a_missing_price…`: prices –, 2, –, –, 3, 1.5 move 0, 0, 0, 0, 0.5, −0.5. `test_an_hour_without_a_recorded_cost…`; `test_a_days_funding…`: hours 24, 25, 48, 49, 72, 73 holding 1, 10, 100, 1000, 10000, 100000 give days 2 and 3 the sums 110 and 11000. `test_an_unknown_hour…`: the mean is of the hours of that quarter alone, 0 for a contract without one, and an hour before the first quarter stays NaN.
  - `test_stress_raises…`: a coin paying 0.03 in one side and receiving 0.01 in the other pays 0.02 net, which is what the stress raises by half; another's receipt of 0.04 stays as it is, and is 0 without receipts.
  - `test_the_test_value…` against the double sum over all pairs of 40 days at most ten apart, weight `1 − gap/11`; `test_the_lists_average…`: of five coins the third has no price today, the fourth was not listed the day before and the fifth had no price then, so moves of 0.1 and 0.3 average 0.2; `test_what_is_left…`: slopes 2, −1 and 0 recovered and 0.5 left every day, and with `turning=(20, 60)` a slope that moves with the last 20 days' sum is taken out too; the largest fall of −0.1, 0.3, −0.05, −0.1, 0.4 is 0.15, and of −0.1, 0.3 it is 0.1; the tax at one half on 0.1, −0.2, 0.15, 0.2 by year is half of 0.1 + 0.15.
  - `test_the_rank_correlation…`: the first day's forecast orders five coins as the five days from the bar before it do, the reverse of those from its own bar, and is 1; the second day's counts three, a fourth having no bar at the end and the fifth no forecast, two of them the wrong way round, and is 0.5; the five days of the later forecasts are not over, so the mean is 0.75.
  - `test_a_fit_has_the_same_bits_at_every_thread_count`: a fit of 60,000 rows in two new processes, `OPENBLAS_NUM_THREADS` 1 and 8, prints one sha256.
- [ ] **Step 2: The inputs** — in this column order; `1e-9` and `1e-12` are the script's, and the twelfth column from 0 is `s`, `_SPREAD`:

```python
def _correlation(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    a, b = a - a.mean(-1, keepdims=True), b - b.mean(-1, keepdims=True)
    return (a * b).sum(-1) / (np.sqrt((a * a).sum(-1) * (b * b).sum(-1)) + 1e-12)


def _inputs(close: np.ndarray, volume: np.ndarray, upper: np.ndarray, lower: np.ndarray) -> np.ndarray:
    """(coins, 24) from each coin's window of `WINDOW` days, the last one today, and today's wicks."""
    d, dv = np.diff(close), np.diff(volume)
    last, d20, v20, dv20 = close[:, -20:], d[:, -20:], volume[:, -20:], dv[:, -20:]
    s = d20.std(-1) + 1e-9
    out = [(close[:, -1] - close[:, -1 - k]) / (s * np.sqrt(k)) for k in (1, 3, 5, 10, 20, 60)]
    for k in (10, 20, 60):
        low, high = close[:, -k:].min(-1), close[:, -k:].max(-1)
        out.append((close[:, -1] - low) / (high - low + 1e-9))
    out += [(close[:, -1] - close[:, -k:].mean(-1)) / s for k in (10, 60)]
    out += [d[:, -5:].std(-1) / (d.std(-1) + 1e-9), s]
    time, level = np.arange(20) - 9.5, last - last.mean(-1, keepdims=True)
    out.append((level * time).sum(-1) ** 2 / ((time * time).sum() * (level * level).sum(-1) + 1e-12))
    out.append((d20 > 0).mean(-1))
    out.append(dv20.sum(-1) / (np.abs(dv20).sum(-1) + 1e-9))
    out += [volume[:, -5:].mean(-1) - volume.mean(-1), v20.std(-1)]
    out += [_correlation(d20, dv20), _correlation(last, v20)]
    moved = np.abs(d20) * np.exp(v20 - v20[:, -1:])
    out.append(moved.std(-1) / (moved.mean(-1) + 1e-12))
    out += [last.argmax(-1).astype(float), upper / s, lower / s]
    return np.stack(out, -1)
```

- [ ] **Step 3: Ranks, fit and forecast** — a row is scaled over its members alone; `x.T @ y` would give other last digits at eight threads, which the fit's test shows:

```python
def _places(x: np.ndarray, member: np.ndarray) -> np.ndarray:
    """Along the last axis, each member's place from the lowest, equal values in column order."""
    return np.argsort(np.argsort(np.where(member, x, np.inf), axis=-1, kind="stable"), axis=-1)


def scaled_ranks(x: np.ndarray, member: np.ndarray) -> np.ndarray:
    """Along the last axis, the members' ranks at mean 0 and standard deviation 1; 0 for the rest."""
    n = member.sum(-1, keepdims=True)
    return np.where(member, (_places(x, member) - (n - 1) / 2) / np.sqrt(np.maximum(n * n - 1, 1) / 12), 0.0)


def ridge(x: np.ndarray, y: np.ndarray, penalty: float) -> np.ndarray:
    # Each sum over one column at a time: a matrix product's last digits change with the number of threads.
    gram = np.stack([(x * x[:, [j]]).sum(0) for j in range(x.shape[1])])
    return np.linalg.solve(gram + penalty * np.eye(len(gram)), (x * y[:, None]).sum(0))


def lessons(inputs: np.ndarray, bars: Bars, learning: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Per day and pair, the inputs ranked over the day's learning list and the target, NaN where the row teaches nothing."""
    end = len(inputs)
    member = learning[:end] & np.isfinite(inputs[..., 0])
    ranked = np.stack([scaled_ranks(inputs[..., j], member) for j in range(inputs.shape[-1])], -1)
    ahead = np.where(member, moves_ahead(bars)[:end], np.nan)
    there = np.isfinite(ahead)
    mean = np.where(there, ahead, 0.0).sum(-1, keepdims=True) / np.maximum(there.sum(-1, keepdims=True), 1)
    return ranked, np.clip((ahead - mean) / inputs[..., _SPREAD], -CUT, CUT)


def forecasts(
    bars: Bars, learning: np.ndarray, futures: np.ndarray, pair: np.ndarray, *, learn_from: int, fits: Sequence[int], last: int
) -> np.ndarray:
    """(days to `last`, contracts): what the trade of each day reads, from the bar of the day before ranked over the day's own
    list, by the fit of the latest of `fits` at or before the day; NaN off the list or where the bar cannot rank the coin."""
    columns = learning.any(0)
    columns[pair[futures.any(0)]] = True
    inputs = model_inputs(bars, columns, last)
    ranked, target = lessons(inputs, bars, learning)
    out = np.full((last + 1, len(pair)), np.nan)
    for start, end in zip(fits, [*fits[1:], last + 1]):
        if start > last:
            break
        rows = slice(learn_from, start - HORIZON)
        there = np.isfinite(target[rows])
        x, y = ranked[rows][there], target[rows][there]
        weights = ridge(x, y - y.mean(), PENALTY * len(x))
        for day in range(start, min(end, last + 1)):
            seen = inputs[day - 1, pair]
            member = futures[day] & np.isfinite(seen[:, 0])
            out[day] = np.where(member, (scaled_ranks(seen.T, member).T * weights).sum(-1), np.nan)
    return out
```

- [ ] **Step 4: The book and what is left** — the differences of D8's check 2 are the caller's `side` and `gone`, never a branch in here:

```python
def book(
    target: np.ndarray,
    allowed: np.ndarray,
    gone: np.ndarray,
    move: np.ndarray,
    funding: np.ndarray,
    crossing: np.ndarray,
    *,
    side: float = SIDE,
) -> Book:
    """The sleeves over the rows given, which start empty; nothing is renewed on the last, where everything held is closed."""
    price, paid, traded = (np.zeros((len(target), 2, target.shape[1])) for _ in range(3))
    held = np.zeros((SLEEVES, 2, target.shape[1]))
    for day in range(len(target)):
        whole = held.sum(0)
        price[day], paid[day] = whole * move[day], whole * funding[day]
        held = held * (1.0 + move[day])
        if day == len(target) - 1:
            traded[day] = np.abs(held).sum(0)
            break
        traded[day] = np.where(gone[day], np.abs(held).sum(0), 0.0)
        held = np.where(gone[day], 0.0, held)
        sleeve = day % SLEEVES
        wanted = np.stack([np.maximum(target[day], 0.0), np.minimum(target[day], 0.0)]) * side / SLEEVES
        renewed = np.where(allowed[day], wanted, held[sleeve])
        traded[day] += np.abs(renewed - held[sleeve])
        held[sleeve] = renewed
    return Book(price, paid, traded, traded * crossing[:, None])


def net_by_coin(b: Book, *, stress: float = 1.0, receipts: bool = True) -> np.ndarray:
    """Per day and coin. `stress` multiplies every cost and every coin's payment, never a receipt; a coin's funding is that of its
    sleeves together."""
    funding = b.funding.sum(1)
    charged = stress * np.maximum(funding, 0.0) + (np.minimum(funding, 0.0) if receipts else 0.0)
    return b.price.sum(1) - stress * (FEE * b.traded + b.crossing).sum(1) - charged


def without_market(
    daily: np.ndarray, market: np.ndarray, years: np.ndarray, *, turning: Sequence[int] = ()
) -> tuple[np.ndarray, np.ndarray]:
    """`daily` less its slope on `market`, and the slopes: one a calendar year, fitted with one common mean. Each span of `turning`
    lets every slope move with the sum of `market` over that many days before."""
    past = [np.array([market[max(0, day - span) : day].sum() for day in range(len(market))]) for span in turning]
    x = np.column_stack([np.ones(len(daily)), *(market * (years == y) for y in np.unique(years)), *(market * p for p in past)])
    b = ridge(x, daily, 0.0)
    return daily - (x[:, 1:] * b[1:]).sum(-1), b[1 : 1 + len(np.unique(years))]
```

- [ ] **Step 5: The rest, then** `uv run pytest tests/test_alpha_coin_ranking.py …` → `35 passed`, about a second. Commit `feat(alpha): the coin ranking's lists, model, book and test values`.
- [ ] **Step 6: Probes** — in `cli/alpha/coin_ranking.py`, each through the case named: `rankable` without `& bars.traded` (61st day); `np.maximum(open_, close)` to `close` in `bars_of` (missing bar); `>= LIST_TRADED` to `>` in `futures_list`, then `panel.closed > start` to `>=`, then the hours' end one later (futures list); `< panel.closed` to `<=` in `lists` (stands for its quarter); the stable sort to the default (equal values); `(x * y[:, None]).sum(0)` to `x.T @ y` (thread count); `inputs[day - 1, pair]` to `inputs[min(day, last - 1), pair]`, `start - HORIZON` to `start - HORIZON + 1`, `futures[day]` to `futures[day - 1]` (forecast); `~still &` removed (traded only); `np.where(allowed[day], wanted, held[sleeve])` to `wanted` (blocked at its turn); `gone |` removed from `crossing_cost` (removed while held); the funding slice an hour earlier (a days funding); `listed[:-1]` to `listed[1:]`, then `priced[:-1]` left out (list's average); both `ahead[day - 1]` to `ahead[day]` (rank correlation).

### Task 2: the freezer — `cli/derivatives/ranking_sets.py` (spec D5, D8 checks 4 and 5)

It lives beside `kraken_funding.py`, whose error class, manifest form and no-network rule it shares.

**Files:** Create `cli/derivatives/ranking_sets.py`, `tests/test_derivatives_ranking_sets.py`. Modify `tests/test_data_manifest.py`.

**Interfaces:**
- Consumes: `build_manifest`, `series_entry` (`cli/data/manifest.py`), `write_parquet` (`cli/ohlc/dataset.py`), `DerivativesError`.
- Produces: `freeze_usd_daily(archives: Sequence[Path], out_root: Path, *, written_at: str, source: str) -> dict` and `freeze_futures_panel(*, universe, lists, export, service, costs, marks: Path, out_root: Path, written_at: str, source: str) -> dict`, each returning the manifest it wrote; and five parquet files, every one sorted by `ts` then name, `ts` being `Datetime("us", "UTC")`:

| File | Columns | What a row is |
| --- | --- | --- |
| `kraken-usd-daily/bars.parquet` | `ts, pair, open, high, low, close, volume` | a day, `pair` the archive's name without `USD`; none of `_NOT_IN_USD` |
| `kraken-futures-panel/contracts.parquet` | `ts, contract, pair, opened, closed` | a contract, `closed` null while it stands; `ts` is 2026-03-31, the window's last day, in every row, because the span that a record and a pull request carry is that of `ts` |
| `kraken-futures-panel/marks.parquet` | `ts, contract, mark` | the open of the hourly candle stamped 01:00 |
| `kraken-futures-panel/costs.parquet` | `ts, contract, cost_bp` | an hour with a recorded cost, bp a side |
| `kraken-futures-panel/funding.parquet` | `ts, contract, funding_rate` | an hour by its **start**, Kraken's own stamp |

- The seven raw shapes, every stamp in UTC, each with a made-up row:

| Argument | What it is | A row |
| --- | --- | --- |
| `archives` | Kraken's zips, an entry `<pair>USD_1440.csv`, in a folder or not, without a header: the day in epoch seconds, open, high, low, close, volume, trades | `1767225600,1.0,2.0,0.5,1.5,10.0,7` |
| `export` | one zip, an entry `exports/<contract>.csv` with the header `timestamp,tradeable,absolute_rate,relative_rate`, beside entries of other kinds of contract (`PI_…`, `PV_…`) and `__MACOSX/` ones, all skipped | `2026-01-04 07:00:00,PF_CCCUSD,0.5,-2e-05` |
| `service` | a JSON object, contract to stamp to relative rate | `{"PF_CCCUSD": {"2026-01-04T07:00:00Z": -2e-05}}` |
| `costs` | a JSON object, contract to epoch seconds, as text, to bp a side or null | `{"PF_CCCUSD": {"1767225600": 1.25, "1767229200": null}}` |
| `marks` | a folder, one `<contract>.json` each, `time` in milliseconds and the prices as text | `{"candles": [{"time": 1767229200000, "open": "101", "high": "102", "low": "100", "close": "101.5", "volume": "0"}]}` |
| `universe` | a JSON object by contract, other keys beside these four not read; `close` is null while the contract stands, `spot_first` null without a USD pair in the archive | `{"PF_CCCUSD": {"base": "CCC", "open": "2022-03-01", "close": "2026-01-11", "spot_first": "2020-01-01"}}` |
| `lists` | a JSON object, quarter to its listed contracts | `{"2026Q1": ["PF_BTCUSD", "PF_CCCUSD"]}` |

- The export's `relative_rate` is the payment as a share of the position's value, and the rate that is read; `absolute_rate` is not.

- [ ] **Step 1: The failing tests** — `tests/test_derivatives_ranking_sets.py`, 28 cases over raw files in those shapes, written under `tmp_path` with made-up contracts; the first run fails on the import.
  - `test_the_daily_set_holds_every_usd_pair_and_the_later_archives_telling`: two zips; an entry in a subfolder is read, `_60`, `EUR`, `__MACOSX/` and empty entries and the four of `_NOT_IN_USD` are not; every column of the set is compared, over rows of four different prices; a day both tell comes from the later argument and the manifest's `days_told_differently` is `{"AAA": 1}`; read back through `ObservedReader`, which attests the hash.
  - `test_the_daily_set_refuses…`: a bar stamped 2026-04-01, one off midnight, a close of 0, an empty volume, a high or a low inside the open and the close, a letter for a price, a row without its seventh field, each naming `bad.zip/AAAUSD_1440.csv`; nothing is written. `test_archives_without_a_bar_of_a_usd_pair_are_refused`.
  - `test_the_panel_holds…`: two contracts listed in 2026Q1, one closing on 11 January, and a third without a spot pair, left out; the export dark on 5 January, which the service tells, both telling 4 January. `BTC` becomes the archive's `XBT`; the contracts stand by name, each stamped 2026-03-31, though the second opened first; 90 and 10 marks, each its candle's `open` and not its `close`; a null cost is no row; 2160 and 240 funding hours; `provenance["funding"]` is `{"listed_hours": 2400, "listed_hours_held": 2400, "hours_both_hold": 48}`.
  - `test_the_panel_refuses…`, each by its message: a funding, cost or mark row after the end; a service rate 1e-5 off in relative terms; 2352 of 2400 listed hours held, under 99 %; a cost off the hour or under 0; one mark hour told twice and differently; two 01:00 candles whose `open` is `"0"` and `"NaN"`; a listed contract with no mark file, with no cost, with no 01:00 price, and, listed for 24 of 4392 hours, with no funding; lists without a quarter from 2023Q4.
  - `test_a_difference_in_the_seventh_digit…`: 5e-8 in relative terms is the two sources' rounding, and the export's number is kept. `test_neither_writes_over_a_set_that_exists`, for both.
  - `test_no_opening_day_shows_in_the_panels_span_or_a_files_stamps`: frozen twice, one contract's opening a year earlier the second time, the set has the same span in `ObservedReader.block()`, 2026-01-01 00:00 to 2026-03-31 23:00, and each file the same first and last stamp in the manifest.
  - In `tests/test_data_manifest.py`, whose table `_PRODUCERS` names every module under `cli/` that builds a manifest: the entry `"cli/derivatives/ranking_sets.py"` and its driver, `freeze_usd_daily` over one zip of one made-up day.
- [ ] **Step 2: The module** — nothing is written before every check has passed. `_ARCHIVE_NAME = {"BTC": "XBT", "DOGE": "XDG"}`; `_NOT_IN_USD = ("ETHPY", "XBTPY", "XRPRL", "XBTA")`, archive names that end in `USD` without being priced in it, but in PYUSD, RLUSD or AUSD. In the panel: contracts are those of `universe` with a `spot_first`; marks and funding are kept from 2023-09-30 on, costs whole; `lists`, from 2023Q4, says only which hours the 99 % is counted over, from a quarter's start to its end or the contract's closing day, and which contracts must have a 01:00 price, a cost and an hour of funding. Two rates are the same within `1e-12 + 1e-6 × |service's|`, the tolerance the page measured 180,776 equal hours with. A price that is no number above 0 is refused and never left out as missing, in both places one is read: the archive's four and the 01:00 mark. The provenance is `source`, `raw_sha256` by file name, and the counts above. Polars throughout, no loop over rows: the real funding and cost hours run to about five million each. `28 passed`, under a second; and `uv run pytest tests/test_data_manifest.py … -k "driver_table or every_writer"` → `11 passed`.
- [ ] **Step 3: Commit and probes** — `feat(derivatives): the freezer of the coin ranking's two sets`. Probes: the `lexists` refusal off; `>= END` to `>` in either reader; the daily `keep="last"` that chooses between two tellings of a day to `"first"`; `high` and `low` swapped among the archive's columns; one name out of `_NOT_IN_USD`; the contracts' `ts` to the opening day; `_FUNDING_FLOOR` to 0.98; the tolerance to `1e-2`; `closed` out of the listed span; the service's extra hours dropped; the mark's hour 1 to 0, and its candle's `open` to `close`; the refusal of a mark not above 0 off, then its `is_finite` alone.

### Task 3: the family's budget (spec D9)

**Files:** Modify `cli/registry/budget.py`, `tests/test_trial_registry_provenance.py` (`test_the_budgets_and_buckets_are_the_master_plans_literals`), `docs/research/00.master-plan.md` (§12's "Converted to autonomous-with-defaults" paragraph and its Phase 2 kickoff line).

- [ ] **Step 1: The failing test** — the two asserts become `budget.BUDGET == {"A": 40, "B": 25, "C": 10, "S": 3, "R": 1}` and `budget.BUCKET_OF == dict(A1="A", B1="B", B2="B", B3="B", B4="B", C3="C", P1=None, S1="S", R1="R")`; `uv run pytest tests/test_trial_registry_provenance.py … -k budgets_and_buckets` fails on the first.
- [ ] **Step 2: The literals** — `BUCKET_OF` gains `"R1": "R"`, `BUDGET` gains `"R": 1`, the comment `R the coin ranking's (docs/specs/00180 D9)`. In the master plan ``S=3 for the short side's family S1 — `[iter-218]` in `10.phase4-decisions.md`;`` becomes ``S=3 for the short side's family S1 — `[iter-218]`, R=1 for the coin ranking's family R1 — `[iter-221]`, both in `10.phase4-decisions.md`;`` and `A=40/B=25/C=10/S=3;` becomes `A=40/B=25/C=10/S=3/R=1;`. The same command: `1 passed`.
- [ ] **Step 3: Commit and probe** — `feat(registry): the coin ranking's trial budget`, the message quoting the owner's two words of 2026-12-16 as the decisions log has them: "if it survives the check, write the one-trial design, override any budget limit" and, to the question whether to build the trial's code without running it, "yes, please". Probe: `"R": 1` to `"R": 2`.

### Task 4: the checks — `r1-coin-ranking-checks` in `cli/research/subjects_r1.py` (spec D8)

**Files:**
- Create: `cli/research/subjects_r1.py`, `tests/ranking_fixtures.py`, `tests/test_research_r1_coin_ranking.py`.
- Modify: `cli/research/subjects.py` (one import, and `**R1_SUBJECTS,` after `**S1_SUBJECTS,`), `README.md` (the `--subject` row), `tests/test_research_subjects_contract.py` (`SUBJECT_MODULES`, `_CONTRACT_DATASETS`), `tests/test_registry_replay.py` (its docstring names the module), `tests/conftest.py` (`RESEARCH_TESTS`) and `tests/test_conftest_nets.py` (both tables).

**Interfaces:**
- Consumes: Task 1's module as `cr`; `ObservedReader.read_series`; `Subject`, `SubjectError`, `_b2_over` from `subject_core`.
- Produces, for Tasks 5 and 6: `_r1_panel(reader, dataset) -> (cr.Panel, names, newest stamp)`; `_r1_plan(panel, last=_LAST) -> cr.Plan`; `_r1_counts(panel, names, plan, newest) -> dict`; `_r1_read(subject, reader, dataset, window, as_of) -> (panel, names, plan, counts)`; `_FIRST`, `_LAST` and `_DAYS`, the rows of 2023-10-01, 2026-03-31 and the day after it; `_YEARS`, the calendar year of each of the 913 rows; `_QUARTERS` and `_TRIAL_QUARTERS`, each a dict from a quarter's label to its first row, from `2021Q1` and from `2023Q4` to `2026Q1`; `R1_SUBJECTS`; and `ranking_dataset(tmp_path) -> Path`.

- [ ] **Step 1: The made-up sets** — `tests/ranking_fixtures.py`, `ranking_dataset` writing `ohlc-test/bars.parquet` and the four files of `kraken-futures-panel`, the frames built once a process by `functools.cache`. 126 contracts `PF_C000USD` … over pairs `C000` …, with a common move and their own. They open one a day in the reverse order of their names, from 2022-03-01 to 2022-07-04, `contracts.parquet` standing in the order of the openings and not by name as the frozen one does, and the pairs' first bars run against the names too, over the first ten days, so that no file's order is that of the names. One more pair, `AUD`, trades as much as the learning list asks and is kept off it by its name. The list lengths are the spec's, because the check holds them: for each quarter, the 90 days before it give the first `_R1_LEARNING[q]` pairs 2,000,000 USD a day and the rest 20,000, and the first `_R1_LISTED[q]` living contracts about 8 bp an hour and the rest about 30, with 3 % of the 00:00 costs at 90 bp and 1 % of the 01:00 costs absent, so that both of D4's cost rules are reached. Five contracts are exceptions: 3 closes on 2024-08-20, with no cost or funding from that day and a last price on it; 5 stands at one price for 30 days from 2024-11-04 and then has none for ten; 7's bars stop when 2026Q1 starts; 60, held at the time, lacks 20 days of funding; 100 opens on 2023-12-05, after the first trade, with no price, cost or funding before that day. Two traps: costs fill **nine** hours a day, since eight give exactly 720 in 90 days and one missing hour drops the contract; and 7 may stop only at the last quarter's start, or two lists come out one short. A mark is the close of the day before moved by one twenty-fourth of the day's own log change, which is what the clock check looks for.
- [ ] **Step 2: The failing tests** — in `tests/test_research_r1_coin_ranking.py`, with a module-scoped fixture `read` giving `(panel, names, plan)`:
  - `test_the_calendar_is_the_specs`: 913 days, 92, 366, 365 and 90 by year; and, `cr.plan` patched to return what `_r1_plan` hands it, all five: the first days of the 21 quarters, `learn_from` 2021-01-01, the fits on 2023-10-01 and each 1 January to 2026, `first` 2023-10-01 and `last` 2026-03-31.
  - `test_the_panel_stands_in_the_order_of_the_names_whatever_the_files_order`: the names are `PF_C000USD` to `PF_C125USD`, `panel.pair` is 1 to 126 and `teaches` false for the pair 0, `AUD`, alone.
  - `test_the_panel_reads_the_bars_the_01_00_price_the_hours_and_the_dates`: over the last 20 days of one pair, both wicks, the close and the traded USD are those of the file's five numbers; the last 20 costs and funding rates of one contract stand in their own hours; contracts 0 and 100 opened, and 3 closed, on their own days.
  - `test_a_panel_file_without_a_column_it_needs_is_refused_by_the_files_name`: `marks.parquet` without `mark` is a `SubjectError` that opens with `kraken-futures-panel/marks.parquet: `.
  - `test_no_one_trades_or_ranks_a_coin_that_is_gone_frozen_or_without_a_bar`: contract 3 is ranked on the day before its closing day and neither listed, ranked, wanted nor tradable from it on; 5 is ranked and not tradable while it stands still; 7 is ranked on 2026-01-01, from the bar of the day before, and on no later day though it stays listed.
  - `test_the_checks_print_counts_and_costs_and_never_reach_a_return`: `cr.book`, `moves`, `net_by_coin`, `t_value`, `list_average`, `rank_correlation` and `daily_funding` patched to fail; the keys are exactly the declared set; the four checks read 1; 125 contracts listed, 1 removed since and inside; 98831 listed coin-days, 2371944 listed hours of which 2371464 with their own funding; 10 days without a mark; `{"PF_C007USD": 90}` without a bar; the clock's coins by quarter as many as a loop over `read` finds with a day to read, and none named; and the three costs and shares by quarter, and the share over all, equal what a loop over the listed coin-days of `read` gives.
  - `test_the_clock_sees_a_bar_used_one_day_early`: with `cr.forecasts` handed every bar a day early, the clock still names no coin and `check_the_clock` is 0.
  - `test_the_clock_sees_bars_that_stand_a_day_early_in_the_panel`: with the panel's own bars rolled a day early, changing later data still moves nothing, every coin read is named in every quarter, each with the share a loop over its days of that quarter gives, and `check_the_clock` is 0.
  - `test_the_clock_sees_one_quarter_of_bars_that_stand_a_day_early`: with the bars of 2024Q2 alone a day early, that quarter names every coin it reads and no other quarter names one, and the check is 0.
  - `test_the_clock_fails_in_a_quarter_that_names_half_its_coins`: 2023Q4 reads 86 coins; the prices of 42 of them a day late in that quarter, and the plan made from them, name those 42 and the check is 1; of 43, it is 0.
  - `test_the_clock_fails_in_a_quarter_that_reads_no_more_than_half_its_list`: 2025Q3 lists 108 coins; with prices left for 55 of them the check is 1, none of the 55 named; for 54, it is 0.
  - `test_a_mark_of_another_hour_and_a_name_no_file_knows_are_refused_by_the_files_name`: a row of `marks.parquet` stamped 02:00, and one stamped 00:00; a contract whose pair has no bar; a row of `costs.parquet` for a contract that `contracts.parquet` lacks: each a `SubjectError` that opens with the name of the file that holds it.
- [ ] **Step 3: The module** — `_r1_panel` reads of each of the five files the columns that `cli/derivatives/ranking_sets.py` writes (bars: `ts, pair, open, high, low, close, volume`; contracts: `ts, contract, pair, opened, closed`; marks: `ts, contract, mark`; costs: `ts, contract, cost_bp`; funding: `ts, contract, funding_rate`), through the reader, and turns a polars error there, a mark stamped at another hour than 01:00 and a pair or a contract the other file does not know into a `SubjectError` naming the file; `_r1_plan` hands `cr.plan` the quarters from `2021Q1`, `learn_from` the first day of `2021Q1`, 2021-01-01, the four fits, `first=_FIRST` and its own `last`; `usd` is close times volume; `teaches` is true where the pair's name is not in `cr.NOT_COINS`; a standing contract closes on day 1,000,000. The subject's `intervals` are `(1440,)`, of which the contract's windows take the largest, and its `assets` `()`. The spec's table gives `_R1_LISTED` (86, 88, 103, 121, 109, 121, 116, 108, 124, 107), and the page's scripts the learning list's lengths from 2021Q1, `_R1_LEARNING` (26, 46, 51, 60, 76, 61, 60, 47, 41, 60, 50, 40, 70, 96, 72, 61, 105, 93, 100, 114, 117). `_r1_read` refuses `--window` and `--as-of` by a `SubjectError` opening with `_b2_over(subject, window)`. The metric keys are `listed_per_quarter`, `learning_per_quarter`, `contracts_listed`, `contracts_listed_removed_since`, `contracts_listed_removed_inside`, `listed_coin_days`, `listed_days_without_mark`, `listed_days_without_bar` by contract, `listed_hours`, `listed_hours_own_funding`, `cost_before_bp_per_quarter`, `cost_when_traded_bp_per_quarter`, `not_traded_share_per_quarter`, `not_traded_share`, `clock_coins_per_quarter`, `clock_coins_not_nearest_the_next_price`, and the checks. `cost_before` is the mean over the coins listed at the quarter's start of each one's mean hour in the 90 days before; `not_traded` the listed coin-days that `allowed` refuses; `cost_when_traded` the mean 01:00 cost, 40 where unrecorded, over the listed coin-days it admits, so no figure depends on what the book picked. A check is 1 where it holds:
    - `check_the_list`: both lists' lengths equal the two tables;
    - `check_the_clock`: `clock_coins_per_quarter` counts, from 2023Q4, the coins with a listed day `d` in the quarter that has a bar and the 01:00 prices of `d`, `d + 1` and `d + 2`; in every quarter, for more than half of the coins on its list, one without such a day counting as one where it is not, the close's distance in logs, its median over those days, is smaller to the price of `d + 1` than to that of `d` and to that of `d + 2`, and the rest of those read stand in `clock_coins_not_nearest_the_next_price`, by quarter, one without any left out, and by name, with the share of days on which the distance itself is; and the plan to each of three days, `_CLOCK_DAYS`, 2023-11-10, 2025-01-01 (a quarter and a fit) and 2025-08-14, is bit for bit the same after everything later is changed, as the fence has it;
    - `check_the_funding`: own funding on 99 % of the listed hours; `check_the_dates`: the newest row of all five files is before 2026-04-01.

```python
def _r1_changed_from(panel: cr.Panel, day: int) -> cr.Panel:
    """`panel` with everything first known after 01:00 UTC on `day` made up: the bars from `day`'s own, the prices from the next
    day's, the costs and the funding from the hour that starts then, and the closings."""
    draw = np.random.default_rng(day)
    noise = lambda x: np.exp(draw.normal(0.0, 0.5, x.shape))
    close, volume, upper, lower, traded = (x.copy() for x in panel.bars)
    usd, mark, cost, funding = (x.copy() for x in (panel.usd, panel.mark, panel.cost, panel.funding))
    hour = 24 * day + 1
    for x, start in ((usd, day), (mark, day + 1), (cost, hour), (upper, day), (lower, day)):
        x[start:] *= noise(x[start:])
    close[day:] += draw.normal(0.0, 0.5, close[day:].shape)
    volume[day:] += draw.normal(0.0, 2.0, volume[day:].shape)
    traded[day:] &= draw.random(traded[day:].shape) < 0.9
    funding[hour:] = draw.normal(0.0, 1e-3, funding[hour:].shape)
    closed = np.where(panel.closed > day, day + 1, panel.closed)
    bars = cr.Bars(close, volume, upper, lower, traded)
    return panel._replace(bars=bars, usd=usd, mark=mark, cost=cost, funding=funding, closed=closed)


def _r1_sees_no_later_day(panel: cr.Panel, plan: cr.Plan) -> bool:
    """Whether everything the trades to each of `_CLOCK_DAYS` rest on stays as it is when all that follows is changed."""
    for day in _CLOCK_DAYS:
        changed = _r1_plan(_r1_changed_from(panel, day), last=day)
        if not all(np.array_equal(a[: day + 1], b, equal_nan=a.dtype.kind == "f") for a, b in zip(plan, changed, strict=True)):
            return False
    return True
```

- [ ] **Step 4: The surfaces** — the README's `--subject` row gains, before `` `p1-reprice` ``, a subject that reads the trial's inputs: the two lists' lengths, the trading costs, the funding's coverage and the clock, with no return of the book or any part of it, over `--dataset kraken-usd-daily` and the `kraken-futures-panel` set read whole, no `--window` and no `--as-of`; without a rule, so its run is kept with `--reading`. The contract's entry is `(ranking_dataset(tmp_path), datetime(2020, 10, 1, tzinfo=UTC))`. `uv run pytest tests/test_research_r1_coin_ranking.py …` and the contract with `-k "r1-coin or ruled_subjects_declare or every_subject_module"` pass; the frozen module's test prints `6 passed`, the nets' `3 passed`, and the internal-terms test fails nothing.
- [ ] **Step 5: Commit and probes** — `feat(research): the coin ranking's input checks`. Probes: `and _r1_sees_no_later_day(panel, plan)` removed from `check_the_clock`, (one day early); in `cr.plan` the cost of 01:00 for that of 00:00 (never reach); the price of `d + 2` out of the clock's comparison (stand a day early); the half's `<` to `<=`, then the check at 1 only while no coin is named (half its coins); the half of the coins read and not of the list (half its list); the clock read over all quarters together, and the check at 1 while any quarter holds (one quarter of bars); the hour of a mark left unread, then only a later one refused (another hour); a file read whole, not by its columns (without a column); `high` and `low` swapped in `_r1_panel`'s call of `bars_of` (panel reads); the contracts' sort by name removed, and the pairs in the file's order (order of the names); the checks subject's result joined with a `cr.t_value` (never reach); a fit moved by one day, then `learn_from` the first day of `2022Q1` (calendar).

### Task 5: the trial — `r1-coin-ranking` (spec D7, D9)

**Files:** Modify `cli/research/subjects_r1.py`, `tests/test_research_r1_coin_ranking.py`, `tests/test_research_subjects_contract.py`, `README.md`.

**Interfaces:**
- Consumes: Task 4's `_r1_read` and the book functions of Task 1.
- Produces: `_r1_book(panel, plan) -> (cr.Book, move)` over the 913 days; `_r1_results(panel, names, plan) -> dict`; `_r1_verdict(m) -> str`; the `Subject` with family `R1`, `n_trials=_R1_N_TRIALS`, 1, no seeds and no incumbent, its `intervals` and `assets` those of the checks' subject, and a `no_verdict`, which the contract asks of every subject with a rule and this rule never uses: `instrument finding: a check of the inputs fails; no verdict, no trial spent`; and `_R1_LINE`, 1.645.

- [ ] **Step 1: The failing tests**
  - `test_a_trade_pays_the_cost_of_its_own_hour_and_a_position_the_move_and_funding_of_the_day_before_it`: on rows 1, 300 and 912, each traded coin's crossing cost is its trade times `panel.cost[24·day + 1]` in bp, and each held coin's funding over its price return is the sum of `panel.funding[24·(day − 1) + 1 : 24·day + 1]` over `mark[day]/mark[day − 1] − 1`; contract 60, held through days without funding of its own, pays 24 times the mean of its known hours of that quarter on each; contract 3, held when it closes, pays 40 bp that day and trades no more; over the first seven days the trades are the plan's orders of the same day, by side, where that day permits them, and on no day but the last is a refused contract that still stands traded.
  - `test_the_record_is_the_books_own_sums`: every number of the record is finite, and each one Step 3 names but those of the next two cases equals its value rebuilt in the test from `_r1_book` and `cr.net_by_coin`: both figures of the net, the dearer run, the run without receipts and the one without its best coin; each side's five parts; the years; the standard deviation, the worst day and coin-day, the largest fall, the sum traded and the rank correlation. The two sides add up to the whole; the first day is its cost alone; about 0.8/7 is traded on it and about 0.8 on the last.
  - `test_the_second_value_is_what_a_slope_a_year_on_the_average_of_the_day_befores_list_leaves`: the list's average rebuilt coin by coin from `panel.mark` and `plan.futures` of the day before, and the fit by `np.linalg.lstsq`, give `t_rest`, `rest_pct_nav_yr`, `market_pct_yr`, the four slopes and, with the sums of the last 20 and 60 days, `t_rest_turning_slopes`, which is under the line here, so `may_be_market_timing` is 1.
  - `test_a_years_gain_is_taxed_less_the_losses_before_it_and_a_steady_gain_is_no_market_timing`: the made-up book owes no tax, so `cr.net_by_coin` is patched to earn −5, 30, 10 and −3 % of NAV in the four years, the last by 3 and then −6: after tax it is `(32 − 35 × rate) × 365/913`, and `may_be_market_timing` is 0.
  - `test_a_second_value_just_under_the_line_may_be_market_timing_and_one_just_above_it_not`: one gain added to every day of the made-up book takes `t_rest_turning_slopes` to between 1.5 and 1.645, where the mark is 1, and a larger one to between 1.645 and 1.8, where it is 0.
  - `test_the_clock_sees_one_day_whose_permits_read_the_day_after`: `cr.plan` wrapped so that on one of the three clock days alone the permits read the cost of 00:00 of the day after, or its 01:00 price: `_r1_sees_no_later_day` is false for each of the six.
  - `test_the_clocks_change_takes_all_that_follows_a_day_and_nothing_before_it`: every array of the panel, up to its moment and from it on, and the closings.
  - `test_the_clock_goes_by_the_middle_day_and_not_by_one_wild_price`: the prices of the day after 2024Q2 e^50 off name no coin.
  - `test_bars_that_leave_a_fit_nothing_to_learn_from_end_the_attempt_by_their_files_name`: with the bars from 2023-07-01 on alone the trial ends with `ohlc-test/bars.parquet: a fit has no day to learn from`, the attempt closed.
  - `test_the_verdict_takes_both_conditions_above_the_line`: (1.646, 1.646) parks; (1.645, 1.646), (1.646, 1.645) and (−2, 3) reject.
  - `test_a_failed_check_ends_the_attempt_naming_itself_alone_and_spends_no_trial`, through the command with `--register`, nine spoiled sets, the probes' names for them first: dear hours, a contract made dear, and quiet pair, the pair `C000` at a thousandth of its volume, which shortens the learning list alone (`the list`); holes, a fiftieth of the funding removed (`the funding`); late bar, late cost, late funding and late contract, a row stamped 2026-04-01 (`the dates`); prices a day early and prices a day late, every mark (`the clock`). Each exits 1 with the whole output `a check of the inputs fails: <that name>`, the attempt's end line carrying that text as `failed` with `metrics` and `verdict` null, and no registry or ledger file.
  - `test_a_trial_registers_after_a_failed_check_and_a_second_is_refused`: after a stopped attempt the same command lands trial 1 of `R1` with both sets in its record, and a third run is refused, `declares n_trials 1, and family R1 needs at least 2`; the budget's own 1 is Task 3's literal.
- [ ] **Step 2: The book on the trial's days, the stop and the verdict**:

```python
def _r1_book(panel: cr.Panel, plan: cr.Plan) -> tuple[cr.Book, np.ndarray]:
    """The book over the trial's days and the prices' moves it is paid on."""
    rows = slice(_FIRST, _LAST + 1)
    gone = np.arange(_FIRST, _LAST + 1)[:, None] >= panel.closed
    move = cr.moves(panel.mark)[rows]
    funding = cr.daily_funding(cr.with_stand_in(panel.funding, list(_TRIAL_QUARTERS.values())), _FIRST, _LAST)
    funding[0] = 0.0  # nothing is held before the first trade, and the stand-in leaves an hour before the first quarter unknown
    crossing = cr.crossing_cost(panel.cost[1::24][rows], gone)
    return cr.book(plan.target[rows], plan.allowed[rows], gone, move, funding, crossing), move


def _r1_verdict(m: dict) -> str:
    """Both conditions hold: `park`, since a pass opens a forward reading and adopts nothing."""
    return "park" if m["t_net"] > _R1_LINE and m["t_rest"] > _R1_LINE else "reject"


def _build_r1(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    panel, names, plan, counts = _r1_read("r1-coin-ranking", reader, dataset, window, as_of)
    for key in sorted(counts):
        if key.startswith("check_") and not counts[key]:
            raise SubjectError(f"a check of the inputs fails: {key.removeprefix('check_').replace('_', ' ')}")
    return counts | _r1_results(panel, names, plan)
```

- [ ] **Step 3: The record** — `_r1_results` opens with both conditions' daily series. The market's part is the average move of the coins on the list of **the day before** (`list_average` takes the days' own rows and shifts them), a coin without both its marks left out: `priced` comes from the marks, since `move` is 0 where one is missing. One slope a calendar year is taken out, not one for the span:

```python
def _r1_results(panel: cr.Panel, names: list[str], plan: cr.Plan) -> dict:
    rows = slice(_FIRST, _LAST + 1)
    b, move = _r1_book(panel, plan)
    coins = cr.net_by_coin(b)
    net = coins.sum(-1)
    market = cr.list_average(move, plan.futures[rows], np.isfinite(panel.mark[rows]))
    rest, slopes = cr.without_market(net, market, _YEARS)
    turning = cr.t_value(cr.without_market(net, market, _YEARS, turning=(20, 60))[0])
```

  The keys are the checks' and these, a `_pct_nav_yr` or `_pct_yr` being the mean day times 365, in %:
    - `days`; `t_net` and `t_rest`, `cr.t_value` of `net` and of `rest`; `net_pct_nav_yr`, `rest_pct_nav_yr`, `market_pct_yr`; `sd_pct_nav_yr`, the net's standard deviation times √365;
    - `long_pct_nav_yr` and `short_pct_nav_yr`, each `{price, fee, crossing, funding, net}`, what is paid negative; `net_pct_nav_per_year`, a year's sum, and `slope_per_year`, by year;
    - `t_rest_turning_slopes`, which is `turning`, and `may_be_market_timing`, 1 where that is not above 1.645;
    - `t_dearer` and `dearer_pct_nav_yr` (`stress=1.5`); `t_without_receipts` and `without_receipts_pct_nav_yr`; `best_coin_pct_nav_yr`, that coin's name to its figure, `t_without_best_coin` and `without_best_coin_pct_nav_yr`;
    - `rank_correlation`, from `_FIRST`; `worst_day_pct_nav`, `worst_coin_day_pct_nav`, `largest_fall_pct_nav`; `traded_nav_yr`, the sum traded in NAV a year; `after_tax_pct_nav_yr` at `{"flat": 0.26375, "top": 0.47475}`.

  Leaves are plain `int` and `float`, which the registry's validation asks for.
- [ ] **Step 4: The surfaces** — the README's row gains the trial beside its checks, in the same terms, with both conditions in plain words. In the contract, `_CONTRACT_DATASETS` gains `r1-coin-ranking` with the checks' entry, `test_the_ruled_subjects_declare…`'s literal gains `"r1-coin-ranking": ("R1", 1)`, and since no kill bar judges it the last line becomes `set(_RULED_FIXTURES) == set(_DECLARED_COUNT) == set(declared) - _WITHOUT_A_KILL_BAR`, that set holding this subject alone. `uv run pytest tests/test_research_r1_coin_ranking.py …` → `51 passed`, about a minute and a half; the contract with `-k "r1-coin or ruled_subjects_declare or every_subject_module"` → `14 passed`, about 30 s; whole it took eleven minutes on eight workers beside another suite, `562 passed`, so it runs in parts.
- [ ] **Step 5: Commit and probes** — `feat(research): the coin ranking's trial`. Probes: the `and` between the verdict's two comparisons to `or`, and its first `>` to `>=` (verdict); the clock's distances removed from `check_the_clock`, and the price of `d` out of their comparison (both prices a day early), then that of `d + 2` (prices a day late); `newest < _END` to `<=` (late bar), and `newest` from the bars alone (late funding); the floor to 0.9 (holes); the list's comparison without `_R1_LISTED`, and the raise to a return (both dear hours), then without `_R1_LEARNING` (quiet pair); `panel.cost[1::24]` to `[0::24]` in `_r1_book`, its moves a day earlier, and `np.nan_to_num(panel.funding)` for the call of `cr.with_stand_in` (its own hour); `funding[0] = 0.0` left out, the run without the best coin taken from `net` whole, and `stress=1.5` to 1.1 (own sums); `t_rest` from `net`, `plan.futures[rows]` a row on by `np.roll`, and `rest` fitted on `_YEARS * 0`, one slope for the span, the slopes kept (second value); the tax added and not taken off (is taxed).

### Task 6 (the controller): the reads, the script, the freeze and the checks on the real inputs

- [ ] **Step 1: The reads** — `data/` still empty, the trio over `develop..HEAD` (`pre-review`, `review`, `re-review` over each fix range), the hash rule in every brief. It closes with no open Critical or Important and `git diff --quiet <the tip the last read names> -- cli/ tests/ README.md docs/` at 0. **The return**: any later step whose stop is a fault in code or in a raw file comes back here; the links under `data/` are unlinked first, the fix range takes its reads, and the steps from 2 on run again. Where the two sets are frozen already, what becomes of them turns on where the fault lies:
    - in the rule's code alone, they stand: Step 4 is left out, and Step 6 too once it has pushed, and before Step 5 each manifest's `set_sha256` is held to the one Step 4 printed, the reader holding the files to their manifest;
    - in the freezer or a raw file before Step 6's push has begun, both sets are moved by name out of the main checkout's `data/` into a folder of their own, made first, its `.local/iter221-replaced-<stamp>/`, `<stamp>` being their manifests' `written_at`; Step 4 freezes them again, and the folder is deleted once Step 5 has passed on the new sets;
    - in the freezer or a raw file once that push has begun, stop for the owner: the hub keeps a path's first copy, so the remedy to put to them is new names for both sets, in the code, the spec, the catalogue and `authored_sets`.
- [ ] **Step 2: D8's check 2, once** — `mkdir -p .tmp/controller`, then the program below as `.tmp/controller/made_up.py`, run from the main checkout's `.local/three-ideas/design2/`, which holds `planted_final.py`, `shells_final.json` and `resid.npy` beside `../checks/panel_stats.json`, for three of the page's own seeds at its ten histories a seed, at the strength 0.05, one seed a command and about two and a half minutes each: `OMP_NUM_THREADS=1 PYTHONPATH=<worktree> uv run --project <worktree> python <worktree>/.tmp/controller/made_up.py 0.05 10 7000`, then `7001`, then `7002`.

```python
# usage, from the folder that holds planted_final.py and its inputs: made_up.py <strength> <histories> <seed>...
import hashlib
import sys

import numpy as np

from cli.alpha import coin_ranking as cr

source = open("planted_final.py").read()
assert hashlib.sha256(source.encode()).hexdigest() == "a0457ac2a2870be8fbdad56eaeda7b342ccbdbd818a0fdeebcc05391d35d2e05"
# Two patches: every day's bars kept as the last pass draws them, and no output file.
for old, new in (
    (
        "        if t < 0:\n",
        "        if full: TAPE.append((L[..., -1].copy(), V[..., -1].copy(), wick.copy()))\n        if t < 0:\n",
    ),
    ("json.dump(res, open(OUT, 'w'))", ""),
):
    assert source.count(old) == 1
    source = source.replace(old, new)

worst = 0.0
for seed in sys.argv[3:]:
    g = {"TAPE": [], "__name__": "planted"}
    argv, sys.argv = sys.argv, ["planted_final.py", sys.argv[1], seed, sys.argv[2], "unused"]
    exec(compile(source, "planted_final.py", "exec"), g)
    sys.argv = argv
    close, volume, wick = (np.stack(x) for x in zip(*g["TAPE"]))
    before, first, end = g["W"], g["first"], g["T"]
    rows = slice(first, end)
    for h in range(g["H"]):
        bars = cr.Bars(close[:, h], volume[:, h], wick[:, h, :, 0], wick[:, h, :, 1], np.ones(close[:, h].shape, bool))
        learning, futures = (np.concatenate([np.zeros((before, g["M"]), bool), q[:, h]]) for q in (g["QS"], g["QF"]))
        forecast = cr.forecasts(
            bars,
            learning,
            futures,
            np.arange(g["M"]),
            learn_from=before + g["start"],
            fits=[before + a for a in g["cuts"][:-1]],
            last=before + end - 1,
        )[before + first :]
        gone, listed = g["gone"][rows, h], g["QF"][rows, h]
        # A day's price return and funding run from the trade of the day before.
        move, funding = (np.concatenate([np.zeros((1, g["M"])), x[first : end - 1, h]]) for x in (g["B"], g["hold"]))
        crossing = np.where(gone, cr.UNRECORDED_COST / 1e4, g["paid"][rows, h])
        target = cr.target_weights(forecast, listed & ~gone)
        b = cr.book(target, g["ok"][rows, h], gone, move, funding, crossing, side=1.0)
        net = cr.net_by_coin(b).sum(-1)
        rest, _ = cr.without_market(net, cr.list_average(move, listed, np.ones(listed.shape, bool)), g["y"])
        off = (
            np.abs(net - g["net"][:, h]).max(),
            abs(cr.t_value(net) - g["res"]["t"][h]),
            abs(cr.t_value(rest) - g["res"]["t_rest"][h]),
        )
        worst = max(worst, *(x if np.isfinite(x) else np.inf for x in off))
        print(seed, h, "t", round(cr.t_value(net), 6), round(cr.t_value(rest), 6), "off by", *(f"{x:.1e}" for x in off), flush=True)
        if (days := np.flatnonzero(np.abs(net - g["net"][:, h]) >= 1e-9)).size:
            print("  days off:", days.size, "from day", days[0], "to", days[-1], flush=True)
print("largest difference", f"{worst:.1e}", "agrees" if worst < 1e-9 else "DOES NOT AGREE")
```

  expected: ten lines and `largest difference … agrees` each, the first lines `7000 0 t 1.97852 5.1566`, `7001 0 t 0.891077 3.274422` and `7002 0 t 2.152789 2.37097`; over the 30 histories the scratch implementation was off by at most 8.0e-15. The ten pairs of a seed are also those the page's kept result of that seed holds under `t` and `t_rest`, which shows the histories are the page's own. The three outputs go to `.local/iter221/made-up-<seed>.txt`. `DOES NOT AGREE` is code until shown otherwise: Review Focus 5 says how a near-tie looks.
- [ ] **Step 3: The raw files** — `<raw>` is the main checkout's `.local/three-ideas/raw/`, gathered already by the page's `pull_removed.py`, `pull_mark.py` and `gather.py`: `funding.zip`, `universe.json`, `lists.json`, `service.json` and `costs.json`, the last two cut at the window's end, and `mark/`, one file a contract. `sha256sum -c inputs.sha256` there, and `sha256sum -c ../mark.sha256` in `mark/`, end at 0 with every line `OK`, and the sum of `funding.zip` is the spec's, `65ba6712a6ab657389d2795d3ed77bedb4270841dfe711147ae9df16e366edab`; anything else stops the step.
- [ ] **Step 4: The freeze** — `.tmp/controller/freeze.py`, `<archive folder>` the one the page's scripts read, `/mnt/zhao-crypto/kraken-ohlcvt-updates`, and `<data root>` the main checkout's `data/`, its output kept in `.local/iter221/freeze.txt`:

```python
# usage, from the worktree root: uv run python .tmp/controller/freeze.py <archive folder> <raw folder> <data root>
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

from cli.derivatives.ranking_sets import freeze_futures_panel, freeze_usd_daily

archive, raw, data = (Path(a) for a in sys.argv[1:])
# The quarterly files in order of time, not of name: where two tell one day, the later argument's row is kept.
quarters = {m[2] + m[1]: p for p in archive.iterdir() if (m := re.fullmatch(r"Kraken_OHLCVT_Q(\d)_(\d{4})\.zip", p.name))}
archives = [archive / "Kraken_OHLCVT.zip", *(quarters[q] for q in sorted(quarters) if q <= "20261")]
now = datetime.now(UTC).isoformat(timespec="seconds")
bars = freeze_usd_daily(
    archives,
    data / "kraken-usd-daily",
    written_at=now,
    source="Kraken's OHLCVT archive, the base file and each quarter's to Q1 2026",
)
panel = freeze_futures_panel(
    **{name: raw / f"{name}.json" for name in ("universe", "lists", "service", "costs")},
    export=raw / "funding.zip",
    marks=raw / "mark",
    out_root=data / "kraken-futures-panel",
    written_at=now,
    source="Kraken futures: funding export and historical-funding-rates, hourly mark candles and recorded cost; dates from Tardis's instrument list",
)
for manifest in (bars, panel):
    print(manifest["set_sha256"], {k: (v["rows"], v["first_ts"], v["last_ts"]) for k, v in manifest["series"].items()})
print([path.name for path in archives], bars["provenance"]["days_told_differently"], panel["provenance"]["funding"])
```

  expected: two set hashes with each file's rows and first and last stamp, none past 2026-03-31; the archives in order of time; and for the funding `{'listed_hours': 2359296, 'listed_hours_held': 2355189, 'hours_both_hold': 180776}`, the spec's own counts. Days two archives tell differently are printed by pair and go into the catalogue. Other counts, or a refusal, stop the step: the raw files or the freezer are not what the spec measured, and the cause is found before anything else runs. The daily set is written first, so after the panel's refusal it is removed by its name before the program runs again; once Step 5 has read the sets, Step 1's return alone says when they are touched.
- [ ] **Step 5: The checks on the real inputs** — `ln -sT <data root>/kraken-usd-daily data/kraken-usd-daily`, `<data root>` by its absolute path, the same for `kraken-futures-panel`; then the lists, member by member, which the trial itself never compares:

```python
# usage: lists_agree.py <data root> <lists.json>; the trial's own lists against the design's, member by member. No return, no price.
import json
import sys
from pathlib import Path

import numpy as np

from cli.alpha import coin_ranking as cr
from cli.registry.observed import ObservedReader
from cli.research import subjects_r1 as r1

panel, names, _ = r1._r1_panel(ObservedReader(Path(sys.argv[1])), "kraken-usd-daily")
design = json.load(open(sys.argv[2]))
for quarter, start in r1._TRIAL_QUARTERS.items():
    mine = {names[c] for c in np.flatnonzero(cr.futures_list(start, panel))}
    print(
        quarter, len(mine), "ours alone", sorted(mine - set(design[quarter])), "theirs alone", sorted(set(design[quarter]) - mine)
    )
```

  expected of `uv run python .tmp/controller/lists_agree.py data <raw>/lists.json`: ten lines, the spec's ten counts, nothing alone on either side. Then the subject, plain, without `--reading`, its whole output kept:

```bash
uv run zcrypto research eval --subject r1-coin-ranking-checks --dataset kraken-usd-daily > .local/iter221/checks.txt; echo "rc=$?"
```

  expected: `rc=0`, in well under a minute; all four `check_` keys 1; `clock_coins_per_quarter` 86, 88, 101, 119, 109, 121, 116, 107, 122 and 106, and `clock_coins_not_nearest_the_next_price` `{'2024Q3': {'PF_FETUSD': 0.0}}`, whose price stood still there and which no rule lets the book trade on those days (the page); `listed_per_quarter` the spec's table and `learning_per_quarter` the page's 21 lengths; `contracts_listed` 195, `contracts_listed_removed_since` 80, `contracts_listed_removed_inside` 29; `listed_coin_days` 98304; `listed_days_without_mark` 66; `listed_days_without_bar` holding the contracts of `LSK`, `WAVES`, `ANT`, `RNDR`, `MKR`, `AI16Z`, `MOVE` and `OM`, 490 days together, and 11 more: `AGLD` 7 and `XBT`, `UNFI`, `YGG` and `COOKIE` 1 each, 501 in all; `listed_hours` 2359296 and `listed_hours_own_funding` 2355189; `cost_before_bp_per_quarter` the spec's column *Average cost over the 90 days before*, to a rounding. The last two columns of that table come out near and not equal: they were measured on daily closes of the mark and leave out eight coin-quarters. A figure that differs is explained in writing before Step 6; any other coin the clock names is not settled by an explanation where its bars or its prices are the cause, and returns to Step 1. **Neither list table in the code is ever edited to fit the data, and no check is loosened**: a difference is a fault in the freezer, the raw files or the rule's code, and returns to Step 1, or it is the spec's and goes to the owner.
- [ ] **Step 6: The catalogue, the sets' names and the push** — `docs/reference/data-catalog-full.md` gains the two entries in the form of `kraken-futures-funding-20261211`'s: producer, with the code's commit and the manifest's stamp; layout, with rows and `set_sha256`; schema, Task 2's table; consumption, through `ObservedReader`, frozen and never rewritten, in `authored_sets`; caveats — the last quarter of a dropped pair is missing from the archive, eight listed coin-quarters of it, and so is `XBTUSD`'s 2024-03-31; the four names of `_NOT_IN_USD` are left out; `ts` of the contracts is one stamp for all, their dates standing in `opened` and `closed`; `ts` of the funding is the hour's **start**, where the sibling set's is the settlement; 4,107 listed hours have no funding of Kraken's own; the contracts' dates come from Tardis's list and may not be passed on — and consumers, the two subjects. `zcrypto.toml`'s `authored_sets` gains both names. One commit, `docs(reference): the two sets of the coin ranking's trial`. Then the push of those two alone:

```bash
uv run zcrypto data push --set kraken-usd-daily --set kraken-futures-panel; echo "rc=$?"
```

  expected, from the worktree while Step 5's links stand: `data push: new=7 skipped=0`, the two sets' 2 and 5 files, and `rc=0`; what reached the hub stays, so any other print stops the task.
- [ ] **Step 7: Stop** — the two links unlinked and `ls -A data` back to `.gitignore` alone; the files of `.local/iter221/` copied into the main checkout's `.local/iter221/`, made if absent, since it goes with this worktree and the run compares with it; the delta read over Step 6's commit; a last line in the branch's ledger, `Decisions log: the branch's entry is written; the verdict's is the run's Step 4`. The branch is pushed and its pull request opened through `open-pr` only on the owner's word, the body carrying the three `largest difference` lines, the checks' output and the sentence that the trial has not run. The owner is asked for the run in one plain question, which carries what the spec's second yes grants, for this one backtest and nothing live — the short rules, the loss limits, the whole kill bar and the idea the plan holds to be settled, each set aside, and the new family `R1` with its budget of one — and its chances: about 1 in 20 if a real pattern would be steady, about 1 in 95 if a third of it changed every year. Nothing below is begun.

## After the owner's word

**No step in this section is taken before the owner's word for this run, given by name after Task 6 has closed.** The approval of the build is not that word, nor is silence, a merged pull request or a check that passed. A yes that leaves one of the spec's five rulings open is asked about before Step 1.

- [ ] **Step 1: The word and the ground** — the owner's words, verbatim with their date, go into the branch's ledger for the verdict's entry. If this branch has merged by then, the run takes a branch of its own from `develop`, under the next iteration's serial, and that serial stands wherever `iter-221` does below. `git status --short` prints nothing. On this branch `git diff --quiet <the last read's tip> -- cli/ tests/ docs/specs/` is 0, or Task 6 Step 1's return applies. On a branch of its own, where others' merges stand too, the same diff is held to what the trial runs and to its spec, `-- cli/alpha/coin_ranking.py cli/derivatives/ranking_sets.py cli/research/subjects_r1.py cli/research/subjects.py cli/research/subject_core.py cli/research/command.py cli/registry/ cli/data/ cli/ohlc/ uv.lock docs/specs/00180-coin-ranking-trial-design.md`; a difference there takes a read, and one of numpy's or polars' version Task 6 Step 2's three commands again, after which the run goes on from here, the owner's word standing. Then `mkdir -p .tmp/controller`; three links are made, the two sets' as in Task 6 Step 5 and `ohlc-full`'s likewise, without which Step 5's replay skips; and the checks' command, its output to `checks-again.txt` in the main checkout's `.local/iter221/`, prints what `checks.txt` there holds, by `diff`.
- [ ] **Step 2: The develop check and the hash** — `git fetch origin develop`, then `git diff --quiet $(git merge-base HEAD origin/develop) origin/develop -- docs/reference/trial-registry.jsonl docs/reference/reading-ledger.jsonl; echo rc=$?` — `rc=0`, else STOP. `sha256sum docs/specs/00180-coin-ranking-trial-design.md`, pasted into the ledger: from here the spec is immutable, so every sentence it still needs is in before this.
- [ ] **Step 3: The run, once** — seconds rather than minutes on one thread:

```bash
spec_hash='<the sha256 Step 2 pasted>'
uv run zcrypto research eval --subject r1-coin-ranking --dataset kraken-usd-daily --register \
  --iteration iter-221 --family R1 --spec-hash "$spec_hash" --n-trials 1 \
  --variant R1-ridge24-fifths-sleeves7-hold7-v1 \
  --notes "Kraken's perpetual coins ranked once a day by a ridge regression on 24 numbers from each coin's USD spot price and volume, fitted on 2023-10-01 and each 1 January on every listed spot coin before it; the top fifth held long and the bottom fifth short at 0.4 of NAV a side in seven daily sleeves, 2023-10-01 to 2026-03-31, 913 days; charged the 5 bp taker fee, the recorded crossing cost and Kraken's own hourly funding; no loss limit, short gate or kill bar applied, set aside for this one backtest by the owner; passes when the mean daily net return and what is left of it after one slope a calendar year on the list's average each stand above 1.645 standard errors."
echo "rc=$?"
```

  expected: `rc=0`; the checks' keys as Step 1 printed them; `days` 913; then one verdict, `reject` or `park`, and the record's line. Three other ends: `a check of the inputs fails: …` is D7's row 1, an attempt ended with no return shown and no trial spent, and goes back to Task 6 Step 1; a stop before any figure is printed has shown nothing, and the same line runs again once its cause is gone; a run that printed its figures and then failed to record **is the look**: the finished attempt has spent the budget of one, so the same line is refused, and this end goes to the owner with the attempt's end line, which holds the metrics and the verdict. A mistake found after any figure was seen leaves the record standing (D7 row 5).
- [ ] **Step 4: The record and its verdict entry** — one commit for the registry line, with `LANDED_N_TRIALS` and the literal beside it in `tests/test_trial_registry_provenance.py` gaining `"r1-coin-ranking": 1`. Through `iteration-closeout`, `docs/research/10.phase4-decisions.md` takes the verdict's entry, its header, before the first ". ", the verdict in capitals then `(registry trial <id>, family R1 n=1)`: the owner's word; the matrix row; both values against 1.645; the net and what is left in % of NAV a year; both sides with price, fee, crossing and funding; the four years and the four slopes; the value under turning slopes, and where `may_be_market_timing` is 1 the sentence that the result may be market timing; the dearer run, the one without receipts and the one without its best coin, named; the rank correlation beside the model's own in the page's made-up runs at 0.05 without a trend, a median of 0.044 with half of them between 0.032 and 0.055, and never beside the 0.05 itself, which is what the pattern adds and not what the model finds of it; the worst day, worst coin-day and largest fall; turnover and the share not traded; both figures after tax. A `park` adds that nothing is adopted, that the figure is too high by the spec's own count, and that the next step is a forward reading under its own spec and the owner's word; a topic for that reading, its trigger the prices from after the spec's hash, is put to the owner, on whose word `topic-ops` registers it. A `reject` adds that the family is closed and which part of the split killed it.
- [ ] **Step 5: The replay and the probe** — `ZCRYPTO_RERUN_SLOW=1 uv run pytest tests/test_registry_replay.py -q -p no:cacheprovider --basetemp=.tmp/controller/pt -k "trial-<id>" --durations=1` → `1 passed`; at 10 s or more the case joins `tests/slow-cases.txt`. `bash infra/scripts/mutate-probe.sh --file cli/research/subjects_r1.py --control 's/^def _build_r1(/def _build_r1_gone(/' --mutation 's/^_R1_N_TRIALS = 1$/_R1_N_TRIALS = 2/' -- uv run pytest tests/test_trial_registry_provenance.py::test_each_landed_subjects_n_trials_is_frozen_at_its_literal -q -p no:cacheprovider --basetemp=.tmp/controller/pt` is a kill.
- [ ] **Step 6: The close** — the delta read; the three links unlinked and the main checkout's `data/` listed after; the pull request and the change-index row through `open-pr`; `merge-pr`.
