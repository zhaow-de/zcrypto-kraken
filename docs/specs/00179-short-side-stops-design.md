# The short side's second trial — trial 1's rule with master plan §10's hard stop and time-stop, read at the 4h close, judged as Kraken futures
**Ruling.** Iteration `iter-219`, branch `feat/iter-219-short-stops`, family `S1`, its trial 2 of 3. After S1 trial 1's reject (registry trial 67) the owner said on 2026-12-15, verbatim: "continue to work on the research strate, give more priority to the short side after the first rejected trial"; offered three shapes for trial 2 (`10.phase4-decisions.md` `[iter-219]`), the owner answered, verbatim: "go with shorts with stops, write the spec". D1's stops and their levels are the coordinator's, fixed at 2026-12-15T14:12:45Z before this spec's basis ran; the owner approves the levels in approving this spec. 00177's Ruling stands unchanged: research may short and price a derivative, live trading keeps its rules, and nothing here changes the engine, places an order, arms anything or reaches a venue. The question: **does trial 1's short side, with §10's hard stop and time-stop, beat record 47's book net of real costs when priced for Kraken futures?** The rule and its pass mark are fixed by this spec's sha256 before any return of an arm holding the stopped short is read; a no is a full answer.
## The measured basis
Measured 2026-12-15 on `feat/iter-219-short-stops` at `455e4cafd`, by the program below, saved as `.tmp/author/basis.py` and run from the worktree root with `uv run python .tmp/author/basis.py` over the linked `data/ohlc-full` and `data/derivatives-funding`, the funding through `_s1_funding`'s window, no row from 2026-04-01 on. Item 1 rebuilds the instrument; item 2 reads trial 1's own arms, already registered and the one exception to the hash rule (D9): their returns and governor multipliers; item 3 reads the stopped path as positions, counts and turnover alone. No return, Sharpe, head-to-head or governed series of an arm holding this trial's stopped short was computed.
```python
import math
import statistics
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from cli.alpha import A2Config, a2_book_returns
from cli.alpha.b1 import book_turnover
from cli.alpha.short_side import book_positions, short_part, short_sleeve, spells, worst_rally
from cli.derivatives.funding import PERP_SYMBOLS
from cli.portfolio.crossfreq import daily_cadence_governor
from cli.portfolio.crossfreq_system import _ffill_btc, apply_whole_book_limits
from cli.registry.observed import ObservedReader
from cli.registry.record import compute_hash
from cli.research import subjects_s1 as s1
from cli.risk import apply_position_caps
from cli.validation import sharpe
print("start", datetime.now(UTC).isoformat(timespec="seconds"))
reader, CORE, H = ObservedReader(Path("data")), s1._S1_CORE, 120
books = s1._s1_books(reader, "ohlc-full", None, False)
funding = s1._s1_funding(reader, s1._S1_PROXY, PERP_SYMBOLS, books.h4_ts)[0]
C, n, close, start, P = s1._RECORD44_CONFIG, len(books.close), books.close, s1._s1_window_start(books, funding), books.h4_prices
raw_a, gov_a, fed = books.result.ungoverned_net, books.result.governed_net, _ffill_btc(P)
fut, pricing = s1._s1_futures_books(books, start), s1._s1_futures(funding)
first = next(k for k in range(start, n) if any(books.arm_b[a][k] != books.arm_a[a][k] for a in C.assets))
print("block", compute_hash(reader.block()), reader.vouched_status())
print("1. arm A", len(gov_a), repr(sharpe(gov_a, periods_per_year=2190)), "| window", start, "first", first, "| trial 1 rebuilt:", {k: repr(v) for k, v in s1._s1_side(fut, pricing, first).items()})
raw_b, gov_b = s1._s1_nets(fut, **pricing)
m_a, m_b = (daily_cadence_governor([*net, 0.0], books.result.day_index, config=C.governor) for net in (raw_a, raw_b))
yr, K, r4 = 2190 * 100 / (n - first), range(first, n), lambda x: round(x, 4)
gap = lambda ks: r4(math.fsum(gov_b[k] - gov_a[k] for k in ks) * yr)
share = lambda ks: math.fsum(gov_b[k] - gov_a[k] - raw_b[k] + raw_a[k] for k in ks) * yr
same, differ = [k for k in K if m_a[k] == m_b[k]], [k for k in K if m_a[k] != m_b[k]]
print("2. arm A's multipliers the builder's:", m_a == books.result.multipliers, "| bars", len(K), "differing", len(differ), "| gap %/yr: whole", gap(K), "equal", gap(same), "differing", gap(differ), "| governor share: whole", r4(share(K)), "equal", r4(share(same)), "differing", r4(share(differ)))
print("   by year, (gap on equal, gap on differing, share on differing, differing bars):", {y: (gap([k for k in same if close[k].year == y]), gap([k for k in differ if close[k].year == y]), r4(share([k for k in differ if close[k].year == y])), sum(close[k].year == y for k in differ)) for y in sorted({close[k].year for k in K})})
print("   bars at each multiplier: arm A", dict(sorted(Counter(m_a[k] for k in K).items())), "trial 1's arm B", dict(sorted(Counter(m_b[k] for k in K).items())))
shorts, runs, split = short_part(fut.arm_b), {}, Counter()
for s, e in spells([k >= first and m_a[k] != m_b[k] for k in range(n)]):
    before = math.fsum(raw_b[k] - raw_a[k] for k in range(s - 180, s)) * 100
    rally = max((r4(worst_rally(P[a][s - 180 : s + 1], shorts[a][s - 180 : s])), a) for a in CORE)
    runs.setdefault(close[s].year, []).append((f"{close[s]:%m-%d}", e - s, f"A {m_a[s]} B {m_b[s]}", r4(share(range(s, e))), r4(before), rally))
    split[("B lower" if m_b[s] < m_a[s] else "B higher", "after a loss" if before < 0 else "after a gain" if before > 0 else "no short")] += share(range(s, e))
for y, rs in runs.items():
    print(f"   runs {y} (start, bars, multipliers, share %/yr, short P&L before the governor over the 180 closes before, % NAV, worst rally in them):", rs)
print("   share by run:", {k: r4(v) for k, v in sorted(split.items())})
arms = [a2_book_returns(fed, config=A2Config(lookbacks=lb, short="on", short_exposure=0.5, target_vol=tv, band=1.0, max_leverage=1.0, vol_lookback=180, basket_lookback=180, periods_per_year=2190))["asset_positions"] for lb, tv in C.a2_arms]
sleeve = short_sleeve(arms, books.state, core=CORE)
print("3. the sleeve is trial 1's:", book_positions(books.result.sleeve_positions, sleeve, config=C) == books.arm_b)
def stopped(hard, timed):
    out, fired, seen = {a: list(books.arm_b[a]) for a in C.assets}, [], Counter()
    for a in CORE:
        b, px, state = books.arm_b[a], fed[a], "flat"
        for k in range(n):
            if state == "covered" and sleeve[a][k] < 0:
                out[a][k] = max(0.0, b[k])
                continue
            if state == "short" and b[k] < 0:
                seen["absent closes"] += px[k] is None
                seen["near"] = max(seen["near"], px[k] / level)
                seen["reached 120"] += k == k0 + H
                kind = "hard" if hard and px[k] > level else "time" if timed and k == k0 + H and px[k] >= px[k0] else None
                if kind:
                    fired.append((kind, a, close[k].year, k >= start))
                    out[a][k], state = 0.0, "covered"
                continue
            state = "flat"
            if b[k] < 0:
                lookback = [c for c in px[k - H : k] if c is not None]
                k0, level, state = k, max(lookback), "short"
                seen[a] += 1
                seen["above at opening"] += px[k] > level
                seen["under 120 in lookback"] += len(lookback) < H
    return out, fired, seen
def counts(label, pos):
    sp = short_part(pos)
    held = [any(sp[a][k] > 0 for a in C.assets) for k in range(n)]
    lengths = [e - s for s, e in spells(held[start:])]
    mean = statistics.fmean(math.fsum(sp[a][k] for a in C.assets) for k in range(start, n)) * 100
    window = {a: books.arm_a[a][:start] + pos[a][start:] for a in C.assets}
    added, short_turn = book_turnover(window) - book_turnover(books.arm_a), book_turnover({a: [0.0] * start + sp[a][start:] for a in C.assets})
    trading = ((added - short_turn) * 0.006 + short_turn * 0.0025) * 2190 * 100 / (n - start)
    print(f"   {label}: net-short closes {sum(held[start:])}, episodes {len(lengths)} median {statistics.median(lengths)} | mean short % NAV {mean:.4f} | turnover {book_turnover(window):.4f}", f"futures trading %/yr {trading:.4f}, per unit short {trading / mean:.3f} | asset-closes a stop held flat {sum(pos[a][k] != books.arm_b[a][k] for a in CORE for k in range(start, n))}")
counts("trial 1", books.arm_b)
for hard, timed, label in ((True, True, "both stops"), (True, False, "the hard stop alone"), (False, True, "the time-stop alone")):
    pos, fired, seen = stopped(hard, timed)
    counts(label, pos)
    limited = apply_whole_book_limits(apply_position_caps(pos, long_cap=C.long_cap, short_cap=C.short_cap))
    print("     fired, (kind, asset, year, in the window):", dict(Counter(fired)), "| per-asset shorts", {k: r4(v) for k, v in seen.items()}, "| caps and limits move", sum(any(limited[a][k] != pos[a][k] for a in C.assets) for k in range(n)), "bars")
print("end", datetime.now(UTC).isoformat(timespec="seconds"))
```
```text
start 2026-12-15T14:43:06+00:00
block 9803624e1e215869528cf0dcb60c7febec70f1ae8ac48c8dca6c7b15ad6edb3c {'ohlc-full': 'checked (36 vouched hashes)', 'derivatives-funding': 'checked (10 vouched hashes)'}
1. arm A 27337 1.560907676587497 | window 13678 first 13678 | trial 1 rebuilt: {'mean_outperf': '-1.8931424852960742e-06', 'contribution_pct_nav_yr': '-0.4145982042798396', 'price_pct_nav_yr': '0.26832037905047323', 'trading_pct_nav_yr': '-0.2320332809089815', 'financing_pct_nav_yr': '-0.01879953211705591', 'max_drawdown': '0.13472525512777334'}
2. arm A's multipliers the builder's: True | bars 13659 differing 624 | gap %/yr: whole -0.4146 equal -0.0722 differing -0.3424 | governor share: whole -0.4321 equal -0.0976 differing -0.3344
   by year, (gap on equal, gap on differing, share on differing, differing bars): {2020: (0.013, -0.4312, -0.4233, 324), 2021: (-0.1092, 0.0, 0.0, 0), 2022: (0.149, -0.0366, -0.0366, 12), 2023: (-0.0504, 0.0826, 0.0826, 102), 2024: (-0.0435, 0.0429, 0.0429, 162), 2025: (-0.0764, 0.0, 0.0, 0), 2026: (0.0453, 0.0, 0.0, 24)}
   bars at each multiplier: arm A {0.25: 888, 0.5: 5255, 1.0: 7516} trial 1's arm B {0.25: 810, 0.5: 5495, 1.0: 7354}
   runs 2020 (start, bars, multipliers, share %/yr, short P&L before the governor over the 180 closes before, % NAV, worst rally in them): [('03-04', 24, 'A 1.0 B 0.5', 0.0142, -0.1437, (0.0, 'XRP')), ('04-10', 6, 'A 0.5 B 1.0', -0.0582, 0.3859, (0.5255, 'BTC')), ('04-27', 12, 'A 1.0 B 0.5', -0.023, -0.2095, (0.1874, 'BTC')), ('05-11', 6, 'A 1.0 B 0.5', 0.0277, -0.086, (0.0551, 'XRP')), ('05-13', 6, 'A 1.0 B 0.5', -0.0513, -0.086, (0.0551, 'XRP')), ('05-16', 12, 'A 1.0 B 0.5', -0.0343, -0.0784, (0.0551, 'XRP')), ('05-22', 42, 'A 1.0 B 0.5', -0.0721, -0.0247, (0.0417, 'BTC')), ('05-30', 6, 'A 1.0 B 0.5', -0.0868, 0.0, (0.0, 'XRP')), ('06-01', 6, 'A 1.0 B 0.5', -0.0783, 0.0, (0.0, 'XRP')), ('06-03', 204, 'A 1.0 B 0.5', -0.0614, 0.0, (0.0, 'XRP'))]
   runs 2022 (start, bars, multipliers, share %/yr, short P&L before the governor over the 180 closes before, % NAV, worst rally in them): [('04-04', 6, 'A 0.5 B 1.0', -0.006, -0.2511, (0.1353, 'SOL')), ('07-20', 6, 'A 0.5 B 1.0', -0.0306, -0.332, (0.1611, 'ETH'))]
   runs 2023 (start, bars, multipliers, share %/yr, short P&L before the governor over the 180 closes before, % NAV, worst rally in them): [('01-30', 6, 'A 0.5 B 1.0', -0.0967, -0.3547, (0.2316, 'SOL')), ('04-19', 6, 'A 1.0 B 0.5', 0.1894, 0.0, (0.0, 'XRP')), ('06-06', 6, 'A 0.25 B 0.5', 0.0328, 0.0, (0.0, 'XRP')), ('06-08', 42, 'A 0.25 B 0.5', -0.0835, 0.0, (0.0, 'XRP')), ('06-24', 6, 'A 0.25 B 0.5', -0.0111, 0.0, (0.0, 'XRP')), ('07-04', 6, 'A 0.25 B 0.5', -0.0108, 0.0, (0.0, 'XRP')), ('07-14', 6, 'A 0.25 B 0.5', -0.0494, 0.0, (0.0, 'XRP')), ('10-31', 12, 'A 0.25 B 0.5', 0.0618, 0.0, (0.0, 'XRP')), ('12-06', 12, 'A 0.5 B 1.0', 0.0501, 0.0, (0.0, 'XRP'))]
   runs 2024 (start, bars, multipliers, share %/yr, short P&L before the governor over the 180 closes before, % NAV, worst rally in them): [('01-08', 6, 'A 0.5 B 1.0', 0.0699, 0.0, (0.0, 'XRP')), ('01-10', 6, 'A 0.5 B 1.0', 0.0676, 0.0, (0.0, 'XRP')), ('01-13', 60, 'A 0.5 B 1.0', -0.113, 0.0, (0.0, 'XRP')), ('01-27', 84, 'A 0.5 B 1.0', 0.1712, 0.0, (0.0, 'XRP')), ('11-10', 6, 'A 1.0 B 0.5', -0.1528, -0.0502, (0.039, 'SOL'))]
   runs 2026 (start, bars, multipliers, share %/yr, short P&L before the governor over the 180 closes before, % NAV, worst rally in them): [('01-05', 6, 'A 1.0 B 0.5', -0.0484, -0.1341, (0.0949, 'ETH')), ('01-08', 6, 'A 1.0 B 0.5', 0.0138, -0.1128, (0.0949, 'ETH')), ('01-14', 12, 'A 1.0 B 0.5', 0.0346, -0.1425, (0.0949, 'ETH'))]
   share by run: {('B higher', 'after a gain'): -0.0582, ('B higher', 'after a loss'): -0.1333, ('B higher', 'no short'): 0.1856, ('B lower', 'after a loss'): -0.2915, ('B lower', 'no short'): -0.0371}
3. the sleeve is trial 1's: True
   trial 1: net-short closes 3671, episodes 77 median 6 | mean short % NAV 0.4960 | turnover 70.3413 futures trading %/yr 0.2320, per unit short 0.468 | asset-closes a stop held flat 0
   both stops: net-short closes 3671, episodes 77 median 6 | mean short % NAV 0.4938 | turnover 70.3117 futures trading %/yr 0.2308, per unit short 0.467 | asset-closes a stop held flat 36
     fired, (kind, asset, year, in the window): {('time', 'BTC', 2022, True): 1} | per-asset shorts {'BTC': 140, 'above at opening': 0, 'under 120 in lookback': 0, 'absent closes': 0, 'near': 0.9988, 'reached 120': 49, 'ETH': 97, 'SOL': 52, 'XRP': 100} | caps and limits move 0 bars
   the hard stop alone: net-short closes 3671, episodes 77 median 6 | mean short % NAV 0.4960 | turnover 70.3413 futures trading %/yr 0.2320, per unit short 0.468 | asset-closes a stop held flat 0
     fired, (kind, asset, year, in the window): {} | per-asset shorts {'BTC': 140, 'above at opening': 0, 'under 120 in lookback': 0, 'absent closes': 0, 'near': 0.9988, 'reached 120': 49, 'ETH': 97, 'SOL': 52, 'XRP': 100} | caps and limits move 0 bars
   the time-stop alone: net-short closes 3671, episodes 77 median 6 | mean short % NAV 0.4938 | turnover 70.3117 futures trading %/yr 0.2308, per unit short 0.467 | asset-closes a stop held flat 36
     fired, (kind, asset, year, in the window): {('time', 'BTC', 2022, True): 1} | per-asset shorts {'BTC': 140, 'above at opening': 0, 'under 120 in lookback': 0, 'absent closes': 0, 'near': 0.9988, 'reached 120': 49, 'ETH': 97, 'SOL': 52, 'XRP': 100} | caps and limits move 0 bars
end 2026-12-15T14:45:33+00:00
```
- **The instrument holds.** Arm A is record 47's book, 27337 returns at Sharpe 1.560907676587497, its multipliers the builder's; trial 1's arm B, rebuilt by the tree's own `_s1_side`, gives trial 67's futures figures to the last digit — mean −1.8931424852960742e-06 a bar, contribution −0.4145982042798396 % of NAV a year, before the governor price 0.26832037905047323, trading −0.2320332809089815, financing −0.01879953211705591.
- **The premise the owner picked on holds, on one episode.** The governor's share — the governed contribution less its three parts before the governor — is −0.4321 % of NAV a year: −0.3344 on the 624 of 13659 bars where trial 1's arm B and arm A run at different multipliers, −0.4233 on 2020's 324 of them, and −0.0976 on the bars where the multipliers agree. Split by the short side's P&L before the governor over the 180 closes before each differing run: after a loss, −0.2915 where arm B was the more cut and −0.1333 where it was the less; after no short, −0.0371 and 0.1856; after a gain, −0.0582. The mechanism the guess named is 2020's: from 04-27, after a −0.2095 % short loss over the 30 days before, arm B ran at ×0.5 and arm A at ×1.0 in runs through 06-03's 204 bars — the governor holding arm B's book at half while arm A's ran whole. BTC's 0.5255 rally against an open short sits in the 180 closes before 04-10's run, which followed a short gain of 0.3859 % across the crash, arm A the more cut.
- **At these levels the stops almost never fire.** Over the whole history BTC opened 140 shorts, ETH 97, SOL 52, XRP 100; none closed above its hard-stop level — the highest close any reached was 0.9988 of it — and 49 reached their 120th close, one of them not below its opening close there: one time-stop, BTC in 2022, inside the window, holding 36 asset-closes flat. The hard stop alone moves nothing; the time-stop alone is the whole effect. Net-short closes 3671 and episodes 77 (median 6) stay trial 1's; the mean short is 0.4938 % of NAV against 0.4960, turnover 70.3117 against 70.3413, futures trading 0.2308 % a year against 0.2320 — 0.467 per unit of short against 0.468. No opening close stood above its own level, every level read 120 present closes, no check met an absent close, and the caps and limits move no bar of the stopped book.
- **Why.** Trial 1's shorts end by themselves — the window's median episode is six closes, a day — when the sleeve stops asking or the book's longs outweigh it: none outlived a close above its level, and of the 49 that lived 120 closes one was not ahead there. A 20-day stop fits §4's short "held ~5–20 days"; trial 1's are the fast-signal shorts §4 keeps the short side from (`docs/research/00.master-plan.md:129`). The levels were fixed before this was measured and are not moved by it (D1): as written, this trial is trial 1 to within 36 BTC asset-closes in 2022, and its stops do not reach 2020, where the governor's share accrued.
## Operating model
00177's, without its freeze and its push. One machine and one session at a time: the plan's dispatched tasks run in the branch's worktree on synthetic series alone; the controller's runs on `zcrypto-ops` read `data/ohlc-full` and `data/derivatives-funding` and, for D8's reading alone, `data/ohlc-rolling`, `data/derivatives-funding-20261211` and `data/kraken-futures-funding-20261211`, each through a read-only symlink to the main checkout's set, unlinked before the worktree goes. Shared state, one writer each: `docs/reference/trial-registry.jsonl`, written by `zcrypto research eval --register` alone; `docs/reference/reading-ledger.jsonl`, by `--reading` alone; the main checkout's `.local/trial-attempts.jsonl`, appended by `--register` under its flock, its unit an attempt identified across copies by (log id, attempt id, the `line_hash` of its `begin` line), open from `begin` to `end` and alive while its recorded `pid` runs under its recorded `boot` (spec 00133 D1–D3). No set is written, frozen or pushed; no daemon, timer, venue endpoint or live engine is touched; the engine, its targets and rung 3 read nothing this spec adds.
## Hypothesis
With §10's hard stop and time-stop read at the close, trial 1's short side earns more than it costs as Kraken futures, so record 47's book carrying it beats record 47's book net of costs. The basis expects otherwise: the stops move 36 of the path's asset-closes and none in 2020, so the record should read near trial 67's — head-to-head mean −1.8931424852960742e-06 a bar, SPA p 0.7881059470264867 — a reject by row 3. The trial answers the owner's question as asked, whether §10's stops at levels registered values give change trial 1's verdict; D6's stops' own effect and governor shares say by how much.
## D1 — the rule
Trial 1's rule, unchanged (00177 D1–D3: the state, the sleeve from record 47's three A2 arms with `short="on"` on the core four, the book through record 47's caps and whole-book limits, the per-asset netting, the one position path), priced as 00177 D4 and D5, unchanged. To it, per core asset, over arm B's path from return index 0, at the 4h closes the book's returns read (BTC's forward-filled by `_ffill_btc`), the coordinator's rule, verbatim where quoted:
- **Opening**: "per asset, at the first 4h close at which the asset's book position is net negative after a close at which it was not. That close is the short's opening close."
- **The hard stop**: "its level is the highest 4h close of the asset over the 120 closes before the opening close; the short is covered at the first close above that level" — read from the close after the opening close, over the closes present.
- **The time-stop**: "at the 120th close after the opening close, the short is covered if that close is not below the opening close" — read once; a short below its opening close there runs on under the hard stop and its own signal.
- **Covered means flat, until a new signal**: from the covering close the asset's position is `max(0, arm B's)` — the short bought back, the sleeve's sale of the asset's longs kept — "until the asset's sleeve target is ≥ 0 at a close or the bear state lapses", the target 00177 D3's `short_sleeve` for the asset, never above 0 and 0 at every close the state does not hold; after that, a net-negative close opens a new short with a new level. A short whose position turns non-negative by itself ends with no stop, and the next net-negative close opens a new one.
- **Closes only**: a stop is read and filled at the close, priced as any other turnover in its pricing (futures: the short part at 0.0025 a side, the long part at 0.006); nothing inside a bar is read. The stopped book is not re-limited: a cover takes one asset from below zero to zero, so no size or gross grows, and the basis finds the caps and limits moving no bar of it.
- **Why 120 for both**: master plan §4's shorts are "held ~5–20 days" (`docs/research/00.master-plan.md:129`) and 120 closes is its 20 days; 120 is a registered lookback of record 47's two slow A2 arms (60, 120, 240) and of the bear state (120, 360, 720) (`cli/portfolio/crossfreq_system.py:94-98`, 00177 D3). No new value enters, and none moved after the basis.
- With both stops off the path is trial 1's arm B to the bit: the plan proves it on synthetic series, and D2 on the data.
## D2 — the instrument and the data line
00177 D2, unchanged, and beside it trial 1's arm B, which this trial's build carries for D6: its futures `contribution_pct_nav_yr` is trial 67's, −0.4145982042798396, to the bit, as the basis's rebuild prints it. Either check failing is an instrument finding: a reading, no verdict, no trial spent.
## D3 — master plan §10's short-side rules
00177 D6, with the hard stop and the time-stop now implemented as D1 has them: at the 4h close of the EUR spot pair, not index-aware or engine-managed as §10 asks (`docs/research/00.master-plan.md:280`), so a gap through a level fills at the close past it, and the record's worst rally per asset shows what that leaves. The rest of 00177 D6 is unchanged: the carry-hurdle test at entry, the squeeze guard and §4's weekend rule stay unimplemented for its reasons, and the borrow-unavailable twin is this path floored at flat. A promotion (D10) implements the stops in the engine.
## D4 — the contamination, whole
00177 D7 stands whole. Since it:
- Trial 67's record and reading 11 are known to the coordinator, the owner and the author, every figure in them — among them that the bear filter allowed no short in September or October 2026 (`short_closes_per_month` 2026-09 0, 2026-10 0, 2026-11 107). That period is spent (00177 D10): nothing about it is evidence, and this trial is designed by someone who has seen it.
- The three shapes went to the owner with trial 67's split and the coordinator's guess at its cause, "not yet measured". The owner picked on a message that misattributed the example level's source: it named "the fastest signal's 120-bar lookback", while record 47's fastest A2 arm has lookbacks (20, 50, 100) (`cli/portfolio/crossfreq_system.py:94-98`); 120 is a lookback of the two slow arms (60, 120, 240), of the bear state (120, 360, 720) and §4's 20 days (`docs/research/00.master-plan.md:129`). The coordinator corrected it in its next message.
- The levels were fixed at 2026-12-15T14:12:45Z, before the basis ran, and the basis moved none of them.
- The author computed trial 1's arms' returns and governor multipliers over the whole history (basis item 2) and the stopped path's positions, counts and turnover (item 3), and so knows before the hash that this path is trial 1's but for 36 BTC asset-closes in 2022: this record is expected near trial 67's. No return, Sharpe, head-to-head or governed series of an arm holding the stopped short was computed on any data.
## D5 — the bar, the head-to-head, the matrix
00177 D8, unchanged, at `n_trials` 2, S1's true count: one record under the futures pricing; the kill bar on arm B's governed net over the whole history, `decisive_start` 1380, `var_trials` 0.0 (`[iter-176]`), arm A's bar beside it; the head-to-head `net_of_cost_verdict(arm B, arm A)` from the first return index at or after 13678 at which the arms differ; SPA p < 0.05; the 1.2 bound. In 00177 the bound stood in for the stops; it stays, since a stop read at the close does not cap a gap, and so both trials are judged alike.
| # | The record reads | Verdict |
|---|---|---|
| 1 | arm A is not record 47's book or trial 1's arm B is not trial 67's (D2), or arm A fails the kill bar | instrument finding: a reading, no verdict, no trial spent |
| 2 | the kill bar fails | reject |
| 3 | the bar passes, head-to-head mean ≤ 0 | reject |
| 4 | the bar passes, mean > 0, SPA p ≥ 0.05 | park |
| 5 | the bar passes, mean > 0, p < 0.05, arm B's maximum drawdown over the head-to-head's returns above 1.2 × arm A's | park |
| 6 | the bar passes, mean > 0, p < 0.05, drawdown within 1.2 × | adopt |
## D6 — beside the matrix, deciding nothing
Each read by the owner's next pick, trial 3's variant or the family's close, over the head-to-head's returns unless named:
- the stops' own effect: this arm B's net less trial 1's arm B's under the futures pricing, governed and before the governor, as a mean a bar and in % of NAV a year;
- each trial's governor share: its governed contribution less the sum of its price, trading and financing parts;
- the bars at each governor multiplier for arm A, trial 1's arm B and this arm B;
- the stops fired by kind, asset and year over the whole history, and the asset-closes a stop held flat;
- 00177 D8's side figures for this arm B, unchanged: the margin figures (00177 D4), the borrow-unavailable twin, the per-year nets and drawdowns, the closes short, the episodes, the mean short, the worst rally per asset, the contribution and its split.
## D7 — the family and its budget
S1 trial 2 of 3; `cli/registry/budget.py` is unchanged. Trial 3 stays held for one variant the owner picks after this verdict, or the family closes.
## D8 — the recent period, once, after the record
00177 D10's reading, for this arm B, over reading 11's inputs: `ohlc-rolling` as of 2026-12-09, `derivatives-funding-20261211` and Kraken's frozen hourly funding, `kraken-futures-funding-20261211`. Its figures are reported beside reading 11's and decide nothing — the period is spent; its instrument check, and what it can and cannot change, are 00177 D10's.
## D9 — subjects, keys, the hash rule
Two subjects in `cli/research/subjects_s1.py`, trial 1's subjects and functions left as they are so the replays of trial 67 and reading 11 hold: `s1-stops-futures`, ruled, family `S1`, `n_trials` 2, variant `S1-a2short-bear-core4-stops120-futures-v1`, its keys trial 1's `_S1_METRIC_KEYS` and D2's and D6's figures; `s1-stops-recent`, ruleless, kept with `--reading`. **The hash rule**: until this spec's sha256 is taken nobody computes a return of an arm holding this trial's stopped short over real data; the plan's dispatched tasks prove everything on synthetic series; the spec is hashed after the code's reads close and before the run, and the record is committed before D8's reading.
## D10 — what each verdict changes
- **Adopt**: 00177 D12's adopt row; the promotion's spec implements the stops in the engine, index-aware, beside D3's missing rules.
- **Park**: nothing promotes; D6's figures and D8's reading go to the owner with trial 3.
- **Reject**: §10's stops, at levels registered values give and read at the close, do not rescue trial 1's rule on this history, and D6 says whether the stops, the governor or the costs decided. Trial 3 stays unspent until the owner picks a variant or closes the family; the long-only and no-derivatives rules for live trading stand.
- **Instrument finding**: the build is fixed under a fix range and the run repeated; no slot is spent.
## Out of scope
00177's, but for the hard stop and time-stop this spec implements, and: a stop level or horizon other than D1's, a sweep, a trailing or intra-bar stop; any change to trial 1's subjects, record or reading; a dataset written, frozen or pushed; `ohlc-rolling` before D8's reading and `data/ohlc-holdout-*` at any time; a change to the budget; a new topic.
