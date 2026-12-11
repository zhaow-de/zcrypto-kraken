# The short side's first trial — record 47's book with the 4h arms' own shorts inside a confirmed BTC bear, judged as priced for Kraken futures, its spot-margin pricing reported beside it

**Ruling.** Iteration `iter-218`, branch `feat/iter-218-short-side`, a new family `S1` (D9). On 2026-12-11 the owner asked "how can we get there? the recent (several months) market volatility reveals quite some opportunities that we cannot capture without shorting.", then ruled, verbatim: "Lift both the long-only and no-derivatives rules for the researches and tests", and added, verbatim: "Moreover, to test the performance for the very recent period, conduct the catch-up computation for those non-live data sets if applicable". Asked the same day by the coordinator "Shall I update the spec so futures decides, with a budget of three trials, and start the review?", the owner answered, verbatim: "yes, please" — one deciding record under the futures pricing, margin priced and shown and deciding nothing, three trials in the family (`10.phase4-decisions.md` `[iter-218]`, the three entries). The reading this spec is written under: backtests, readings and tests may hold a short and may price a derivative; live trading keeps its rules — rung 3 stays long-only on spot (`14.phase6-decisions.md` `[iter-174]`), and nothing in this spec or its plan changes the engine, places an order, arms anything or reaches a venue. The question: **does a short side added to the live book pay, net of real costs, when priced for Kraken spot margin and when priced for Kraken futures?** The rule and its pass mark are fixed by this spec's sha256 before any return of an arm holding a short is read; the futures pricing decides, the margin pricing is answered by reported figures, and a no is a full answer.

## The measured basis

Measured 2026-12-11 on `feat/iter-218-short-side`, its code `fa0baf624`'s and the trial's absent, by the program below, saved as `.tmp/author/basis.py` and run from the worktree root with `uv run python .tmp/author/basis.py` over the linked `data/ohlc-full` and `data/derivatives-funding`. It prints states, positions, counts, turnover and charges at registered rates; it computes no return, Sharpe or head-to-head of an arm holding a short, and none was read (D7). `a2_book_returns` returns its book's returns beside the positions the program takes; they stay unread.

```python
import statistics
from datetime import UTC, datetime, timedelta
from pathlib import Path

from cli.alpha import A2Config, a2_book_returns
from cli.alpha.b1 import book_turnover
from cli.alpha.b2 import close_grid
from cli.alpha.b3_overlay import btc_short_state
from cli.alpha.b4 import per_year_counts, shortfall_carry
from cli.costs.margin import margin_rate
from cli.derivatives.funding import PERP_SYMBOLS
from cli.portfolio.crossfreq_system import _ffill_btc, apply_whole_book_limits
from cli.registry.observed import ObservedReader
from cli.registry.record import compute_hash
from cli.research.subject_core import _RECORD44_CONFIG as C
from cli.research.subject_core import _crossfreq_book
from cli.risk import apply_position_caps
from cli.validation import max_drawdown, sharpe

print("start", datetime.now(UTC).isoformat(timespec="seconds"))
reader, CORE, named = ObservedReader(Path("data")), ("BTC", "ETH", "SOL", "XRP"), ("2014", "2018", "2022", "2025", "2026")
_, _, ts, prices, res = _crossfreq_book(reader, "ohlc-full", None)
n, close, fed, S = res.n_periods, close_grid(ts), _ffill_btc(prices), res.sleeve_positions
print("ohlc-full block", compute_hash(reader.block()), reader.vouched_status(), "| 4h stamps", len(ts), ts[0], "->", ts[-1])
print("arm A:", n, repr(sharpe(res.governed_net, periods_per_year=2190)), repr(max_drawdown(res.governed_net)), "lowest target", min(map(min, res.final_targets.values())))
print("first 4h close:", {a: str(ts[next(k for k, p in enumerate(prices[a]) if p is not None)]) for a in CORE})
state = btc_short_state(fed["BTC"], window=1200, band=0.0, lookbacks=(120, 360, 720))
arms = [a2_book_returns(fed, config=A2Config(lookbacks=lb, short="on", target_vol=tv, vol_lookback=180, basket_lookback=180, periods_per_year=2190))["asset_positions"] for lb, tv in C.a2_arms]
book = lambda extra: {a: [1 / 3 * S["B"][a][k] + 1 / 3 * S["A1"][a][k] + 1 / 3 * (S["A2"][a][k] + extra[a][k]) for k in range(n)] for a in C.assets}
limit = lambda combined: apply_whole_book_limits(apply_position_caps(combined, long_cap=C.long_cap, short_cap=C.short_cap))
arm_a = limit(book({a: [0.0] * n for a in C.assets}))
pick = lambda flags: (sum(flags), {y: c for y, c in per_year_counts(flags, close).items() if y in named})


def variant(used, core):
    short = {a: [sum(min(0.0, arm[a][k]) for arm in used) / len(used) if state[k] and a in core else 0.0 for k in range(n)] for a in C.assets}
    raw = book(short)
    arm_b = limit(raw)
    sp = {a: [max(0.0, -p) for p in arm_b[a]] for a in C.assets}
    held = [any(sp[a][k] > 0 for a in C.assets) for k in range(n)]
    gross = [sum(sp[a][k] for a in C.assets) for k in range(n)]
    first = next(k for k in range(n) if any(arm_b[a][k] != arm_a[a][k] for a in C.assets))
    yr, added = 2190 * 100 / (n - first), book_turnover(arm_b) - book_turnover(arm_a)
    carry = {band: sum(sum(shortfall_carry(sp[a], rate=margin_rate(a, band=band))) for a in core) * yr for band in ("high", "low")}
    runs = [len(r) for r in "".join("x" if h else " " for h in held).split()]
    mean, short_turn = statistics.fmean(gross[first:]) * 100, book_turnover(sp)
    futures = ((added - short_turn) * 0.006 + short_turn * 0.0025) * yr
    print(len(used), "arms", core, "| short closes", sum(held), "episodes", len(runs), "| mean short % of NAV", round(mean, 4), "| added trading %/yr at 0.006:", round(added * 0.006 * yr, 4),
          "as D5 prices it:", round(futures, 4), "| carry %/yr", {b: round(c, 4) for b, c in carry.items()}, "| cost per unit short a year: margin", round((added * 0.006 * yr + carry["high"]) / mean, 3), "futures trading", round(futures / mean, 3))
    return short, raw, arm_b, sp, held, gross, first, runs


short, raw_b, arm_b, sp, held, gross, first, runs = variant(arms, CORE)
variant(arms[:1], CORE), variant(arms[1:], CORE), variant(arms, ("BTC",))
print("state closes", pick(state), "| sleeve short at", sum(any(short[a][k] < 0 for a in C.assets) for k in range(n)), "| net short closes", pick(held), "| first", first, close[first], "primary", n - first)
print("per asset closes, mean, max:", {a: (sum(v > 0 for v in sp[a]), round(statistics.fmean(v for v in sp[a] if v > 0), 5), round(max(sp[a]), 5)) for a in CORE})
print("short gross: mean where held", round(statistics.fmean(g for g in gross if g > 0), 5), "max", round(max(gross), 5), "| episodes of 6 closes or fewer", sum(r <= 6 for r in runs), "median", statistics.median(runs), "longest", max(runs))
capped = apply_position_caps(raw_b, long_cap=C.long_cap, short_cap=C.short_cap)
print("cap 0.10 binds at", sum(any(raw_b[a][k] < -C.short_cap for a in C.assets) for k in range(n)), "| whole-book limits move a bar of arm B at", sum(any(capped[a][k] != arm_b[a][k] for a in C.assets) for k in range(n)),
      "| book net below 0 at", sum(sum(arm_b[a][k] for a in C.assets) < 0 for k in range(n)), "lowest", round(min(sum(arm_b[a][k] for a in C.assets) for k in range(n)), 5),
      "| arm A flat at", sum(1 for k in range(n) if state[k] and not any(arm_a[a][k] for a in C.assets)), "state closes | turnover", book_turnover(arm_a), book_turnover(arm_b))
window, start = (ts[0].isoformat(sep=" "), (ts[-1] + timedelta(hours=4, seconds=-1)).isoformat(sep=" ")), 0
for a in CORE:
    f = reader.read_series("derivatives-funding", f"{PERP_SYMBOLS[a]}/funding.parquet", window=window)
    funded = next(k for k in range(n) if ts[k + 1] + timedelta(hours=4) >= f["ts"][0].replace(minute=0, second=0, microsecond=0))
    start = max(start, funded) if next(k for k, p in enumerate(prices[a]) if p is not None) < funded else start
    print(a, PERP_SYMBOLS[a], f.height, "prints", f["ts"][0], "->", f["ts"][-1], "hours apart", sorted(set(f["interval_hours"])), "first funded index", funded)
print("futures window from", start, close[start], "| returns", n - start, "| state closes", sum(state[start:]), "| short closes", sum(held[start:]), "episodes", len("".join("x" if h else " " for h in held[start:]).split()), "| first short", next(k for k in range(start, n) if held[k]))
added = book_turnover({a: arm_a[a][:start] + arm_b[a][start:] for a in C.assets}) - book_turnover(arm_a)
short_turn = book_turnover({a: [0.0] * start + sp[a][start:] for a in C.assets})
trading, mean = ((added - short_turn) * 0.006 + short_turn * 0.0025) * 2190 * 100 / (n - start), statistics.fmean(gross[start:]) * 100
print("the window: mean short % of NAV", round(mean, 4), "| futures trading %/yr", round(trading, 4), "per unit short", round(trading / mean, 3))
print("funding block", compute_hash(reader.block()), reader.vouched_status(), "end", datetime.now(UTC).isoformat(timespec="seconds"))
```

```text
start 2026-12-11T16:30:38+00:00
ohlc-full block 1d46f76c53afeed42259bb79f687c6447a5cb7ab4322a4b63c19faabd683e243 {'ohlc-full': 'checked (36 vouched hashes)'} | 4h stamps 27338 2013-09-10 20:00:00+00:00 -> 2026-03-31 20:00:00+00:00
arm A: 27337 1.560907676587497 0.1356768814775332 lowest target 0.0
first 4h close: {'BTC': '2013-09-10 20:00:00+00:00', 'ETH': '2015-08-07 08:00:00+00:00', 'SOL': '2021-06-17 12:00:00+00:00', 'XRP': '2017-05-18 12:00:00+00:00'}
3 arms ('BTC', 'ETH', 'SOL', 'XRP') | short closes 6963 episodes 160 | mean short % of NAV 0.7634 | added trading %/yr at 0.006: 0.7054 as D5 prices it: 0.3315 | carry %/yr {'high': 0.4757, 'low': 0.2378} | cost per unit short a year: margin 1.547 futures trading 0.434
1 arms ('BTC', 'ETH', 'SOL', 'XRP') | short closes 6673 episodes 170 | mean short % of NAV 0.6807 | added trading %/yr at 0.006: 0.819 as D5 prices it: 0.415 | carry %/yr {'high': 0.4293, 'low': 0.2147} | cost per unit short a year: margin 1.834 futures trading 0.61
2 arms ('BTC', 'ETH', 'SOL', 'XRP') | short closes 7180 episodes 159 | mean short % of NAV 0.8188 | added trading %/yr at 0.006: 0.6491 as D5 prices it: 0.2924 | carry %/yr {'high': 0.5072, 'low': 0.2536} | cost per unit short a year: margin 1.412 futures trading 0.357
3 arms ('BTC',) | short closes 5807 episodes 140 | mean short % of NAV 0.474 | added trading %/yr at 0.006: 0.4426 as D5 prices it: 0.2024 | carry %/yr {'high': 0.2145, 'low': 0.1072} | cost per unit short a year: margin 1.386 futures trading 0.427
state closes (8953, {'2014': 1038, '2018': 1522, '2022': 1900, '2025': 660, '2026': 495}) | sleeve short at 8022 | net short closes (6963, {'2014': 759, '2018': 1137, '2022': 1602, '2025': 631, '2026': 318}) | first 1199 2014-04-26 00:00:00+00:00 primary 26138
per asset closes, mean, max: {'BTC': (5807, 0.02134, 0.1), 'ETH': (4475, 0.00761, 0.02571), 'SOL': (2430, 0.00494, 0.01435), 'XRP': (4325, 0.00684, 0.02639)}
short gross: mean where held 0.02866 max 0.1 | episodes of 6 closes or fewer 75 median 7.0 longest 366
cap 0.10 binds at 137 | whole-book limits move a bar of arm B at 0 | book net below 0 at 5207 lowest -0.1 | arm A flat at 2901 state closes | turnover 65.59119267408663 79.62197415865664
BTC BTCUSDT 6846 prints 2020-01-01 00:00:00+00:00 -> 2026-03-31 16:00:00+00:00 hours apart [8] first funded index 13646
ETH ETHUSDT 6846 prints 2020-01-01 00:00:00+00:00 -> 2026-03-31 16:00:00+00:00 hours apart [8] first funded index 13646
SOL SOLUSDT 6151 prints 2020-09-13 16:00:00.004000+00:00 -> 2026-03-31 16:00:00+00:00 hours apart [2, 4, 8] first funded index 15186
XRP XRPUSDT 6830 prints 2020-01-06 08:00:00+00:00 -> 2026-03-31 16:00:00+00:00 hours apart [8] first funded index 13678
futures window from 13678 2020-01-06 04:00:00+00:00 | returns 13659 | state closes 4460 | short closes 3671 episodes 77 | first short 13678
the window: mean short % of NAV 0.496 | futures trading %/yr 0.232 per unit short 0.468
funding block 9803624e1e215869528cf0dcb60c7febec70f1ae8ac48c8dca6c7b15ad6edb3c {'ohlc-full': 'checked (36 vouched hashes)', 'derivatives-funding': 'checked (10 vouched hashes)'} end 2026-12-11T16:31:56+00:00
```

- **Arm A is record 47's book, and this build is it**: 27337 returns at Sharpe 1.560907676587497 and maximum drawdown 0.1356768814775332, its smallest target 0.0 — the book is long-only. The registry agrees (below): record 47 reads 1.5609, record 66's `in_sample_sharpe` the same build.
- **The state** — BTC's 4h close below its 200-day mean with the 20/60/120-day trend ensemble below 0 — holds at 8953 of 27337 closes: 1038 in 2014, 1522 in 2018, 1900 in 2022, 660 in 2025, 495 in the three months of 2026.
- **The short is small and nets against longs.** The sleeve asks for a short at 8022 closes; after the book nets per asset, a short position is held at 6963 (25.5 % of the read) in 160 episodes, median 7 closes, 75 of them 6 closes or fewer, the longest 366. Where held it averages 2.9 % of NAV gross; over the 26138 returns from its first engagement, 0.7634 % of NAV. BTC carries about three fifths of it. The 10 % cap binds at 137 closes, the whole-book limits never; the book is net short at 5207 closes, at most −10 % of NAV; arm A is already flat at 2901 of the state's closes.
- **The cost hurdle is the finding to read before anything else.** Arm B trades 79.62 of NAV against arm A's 65.59: the added trading costs 0.7054 % of NAV a year at the registered 0.006 a side, the borrow 0.4757 % at the registered high band — 1.18 % of NAV a year on a short averaging 0.76 % of NAV, so under margin the short must earn 1.55 times its own average size every year to break even. As D5 prices it, the short part at 0.0025 a side and the longs' own extra trading at 0.006, the added trading is 0.3315 %, 0.434 per unit of short before funding, and 0.468 over the window from index 13678. The three variants beside it (the fast arm alone, the two slow arms, BTC alone) read 1.39 to 1.83 under margin: the churn belongs to the 4h direction inside this gate, not to one arm or one asset. That arithmetic is why the margin pricing is reported and decides nothing (D4, D8).
- **Funding** in `derivatives-funding`, rows to 2026-03-31 alone: BTCUSDT and ETHUSDT from 2020-01-01, XRPUSDT from 2020-01-06, SOLUSDT from 2020-09-13 — before SOL/EUR's first 4h close (2021-06-17). Every core asset the book can hold is funded from return index 13678 (the close at 2020-01-06 04:00): 13659 returns, 4460 state closes, a short held at 3671 in 77 episodes.

The registry (`docs/reference/trial-registry.jsonl`, 66 records, read 2026-12-11: A1 40, P1 8, B2 7, B1 5, B3 3, B4 2, C3 1): zero-fee Sharpe long-only against with shorts reads 1.574 and 1.361 (records 14, 16), 1.649 and 1.656 (26, 28; net of cost 1.287 and 0.698), 1.549 and 1.504 (30, 32; net of cost 1.327 and 0.623) — every one a daily book; record 62, the BTC hedge on the tilted 4h book, lost 2.04e-05 a bar to its own arm A (`head_to_head_mean_outperf_full`). A net short on the 4h book the engine runs has not been tried.

## Operating model

One machine and one session at a time: the plan's dispatched tasks run in the branch's worktree on synthetic series alone; the controller's runs on `zcrypto-ops` read `data/ohlc-full`, `data/derivatives-funding` and, for D10's reading alone, `data/ohlc-rolling`, `data/derivatives-funding-20261211` and `data/kraken-futures-funding-20261211`, each through a read-only symlink to the main checkout's set, unlinked before the worktree goes. `zcrypto research eval --register` is the one writer of the registry record and of its lines in the main checkout's `.local/trial-attempts.jsonl`; `--reading` the one writer of D10's ledger line; the controller's one call of `freeze_kraken_funding` the one writer of `data/kraken-futures-funding-20261211`, written once from the raw copy under the main checkout's `.local/shorts/kraken-futures-funding-20261211/` and never rewritten; the controller's one push of D10's two sets the one write outside this machine, new files on the NAS hub. No daemon, timer, venue endpoint or live engine is touched; the engine's book, its targets and rung 3 read nothing this spec adds.

## Hypothesis

Inside a confirmed BTC bear the adopted 4h arms' short direction on BTC, ETH, SOL and XRP, held as Kraken futures, earns more than it costs, so record 47's book with that short side beats record 47's book net of costs. The measured basis says what it must earn before funding: 0.434 times its own average size a year in trading, 0.468 over the deciding window. Held on spot margin the same short must earn 1.55 times its size a year; that pricing is reported, so the answer there is a number, and the split D11 reports — price, trading, financing — says which part decided each.

## D1 — the rule tried first

**The adopted 4h arms' own short direction, on the core four, while A1's confirmed-bear state holds on BTC**, added to record 47's book and sized by the configuration already registered. Chosen parameters: none — D3 names each value's source. It is the one shape the registry has not tried; the others were measured or are already answered: the two slow arms alone and BTC alone change the cost per unit of short by a tenth under margin, and by 18 % and 2 % as futures (basis), each at the price of a choice made after looking; A1's own weekly short lost Sharpe with its carry waived (`07.phase4-a1-cost-reality.md`: 1.295 long-only, 1.065 with the short) and the state-gated BTC hedge lost on price, trading and borrow alike (record 62). Master plan §4 attaches the short side to the slow regime layer for shorts held 5–20 days; this rule takes its gate from that layer and its direction from the 4h arms, and the basis shows what that costs — episodes of a median 28 hours.

## D2 — the instrument and the data line

Arm A is record 47's book as `_crossfreq_book(reader, "ohlc-full", None)` builds it (`cli/research/subject_core.py`), the build records 63, 64 and 66 read. The deciding run reads `ohlc-full`, whose last 4h bar closes at 2026-04-01 00:00, and `derivatives-funding` through a window ending 2026-03-31 23:59:59 — the reader hashes each funding file whole against its manifest and returns the windowed rows; no row from 2026-04-01 on enters a figure. The instrument check: arm A's 27337 returns at Sharpe within 0.00005 of 1.5609 (`cli/portfolio/revalidation.py`'s constants); any other build is an instrument finding, no verdict, no trial spent.

## D3 — the short sleeve and the one position path

- **State**, per 4h close: `btc_short_state(BTC, window=1200, band=0.0, lookbacks=(120, 360, 720))` (`cli/alpha/b3_overlay.py`) — spec 00149 D3's registered form of A1's confirmed-bear state at six closes a day. It gates the hold, not the entry alone: the sleeve is flat at every close the state does not hold.
- **Direction and size**: each of record 47's three A2 arms rebuilt with `short="on"` and nothing else changed (`A2Config`, `short_exposure` 0.5 its default); the sleeve takes the negative part of each arm's per-asset position, `min(0, position)`, on BTC, ETH, SOL and XRP (master plan §10's core tier), averages the three arms as the A2 sleeve averages them, and is zero elsewhere. The long book is not rebuilt from the `short="on"` arms: its sleeves are arm A's to the bit.
- **The book**: the sleeve is added to the A2 sleeve before record 47's fixed-third combination, then `apply_position_caps(long_cap=0.20, short_cap=0.10)` and `apply_whole_book_limits` (gross 1.5/2.0, net −0.5…+1.0, margin floor 2.5), unchanged. A position is net per asset: a short target first reduces the asset's long, sold on spot at the registered cost, and only a net-negative remainder is a short position priced by D4 or D5. With a sleeve of zeros the path and both net series are the builder's to the bit (the plan proves it).
- **One path, two pricings**: positions are computed once, and the futures pricing takes them from its window's first return, holding arm A's before it (D5); each pricing has its own net series, and `daily_cadence_governor`, which scales returns and never positions, runs on each pricing's own.

## D4 — the margin pricing, reported beside the record

The same position path with every turnover at the registered 0.006 a side (`CrossfreqSystemConfig`: fee 0.0040, spread 0.0020) and each asset's short part paying `shortfall_carry(short, rate=margin_rate(asset, band=…))` (`cli/alpha/b4.py`, `cli/costs/margin.py`), its rates those of 2026-12-11 written into the trial's module, charged every bar it is held and once more on each increase: at the registered high band 0.02 % of the short per 4h on BTC and 0.04 % on the others, at the low band 0.01 % and 0.02 %, the rates Kraken published on 2026-12-11. The record carries, from its one build, for each band over the futures window (from return index 13678) and over the full history (from the arms' first difference, index 1199): arm B's governed mean outperformance of arm A a bar, the contribution in % of NAV a year, its price, trading and financing parts before the governor, and arm B's maximum drawdown — 24 figures named `margin_<band>_<span>_<figure>`. No test statistic is computed on them and no row of D8 reads them.

## D5 — the futures pricing, which decides

- The long part stays spot at 0.006 a side. The short part trades at **0.0025 a side**: Kraken futures' tier-1 taker fee 0.05 % as read from its public pages on 2026-12-11, plus the registered 0.0020 spread allowance — every futures fill priced as a taker crossing the spread the spot convention allows. No borrow.
- **Funding**: the short part receives `size × rate` for every funding print settling inside the return's interval — a print stamped t, truncated to its hour, belongs to return index k when close k < t ≤ close k+1 — positive meaning longs pay shorts. The rates are Binance's USDT-M perpetuals' realized funding (`derivatives-funding`), the proxy: Kraken's own public history serves one rolling year — from 2025-12-10 in the copy of 2026-12-11 — too short to judge on and mostly after the data line. The print stamped 2026-04-01 00:00 settles the last in-sample return and is outside the read; that return carries none.
- **The window**: the head-to-head, the drawdown bound and every contribution figure read the returns from index 13678 on, the first from which every core asset the book prices before its first print is funded. Before it not every short the rule holds can be priced as a future, so arm B under this pricing holds arm A's positions there; the kill bar reads the whole history (D8).
- **Stress** multiplies every charge, funding paid included, by 1.5 and no receipt. Recorded beside it and deciding nothing: the head-to-head mean with every funding receipt waived and every payment kept.
- **Stated limits**: Binance's funding stands for Kraken's; SOL's and XRP's perpetuals' margin class and lot sizes were not read; EUR collateral with losses settled in USD, the hourly interest on unrealised losses not covered by USD, and the basis between a USD perpetual and the EUR spot the book marks are unpriced; that an EEA account pays the tier-1 fees is inferred; the account's eligibility is the owner's word of 2026-12-11.

## D6 — master plan §10's short-side rules

Implemented: per-asset short ≤ 10 % of NAV and core tier only (D3), net ≥ −0.5 and the margin floor (the whole-book limits), the confirmed-bear state as the condition of holding, the governor; borrow unavailable is arm B's futures positions floored at flat — D3's sleeve still selling longs, no short held — T0016's standing rung, recorded beside the matrix (D8). Not implemented, each for its reason: **the carry-hurdle test at entry** — the trial has no expected-edge estimate to compare, and charges the carry in full instead; **the hard stop** — structure-based and engine-managed, with no counterpart at a 4h close, so the worst rally against an open short is reported and the adopt row bounds arm B's drawdown (D8); **the time-stop** — no design horizon is registered for these arms; the basis gives the episodes' lengths; **the squeeze guard** — its down-move and funding thresholds were never ratified, and choosing them here would be a fitted parameter; **§4's weekend rule** — the execution scheduler's, not a backtest's. A promotion (D12) implements each in the engine or takes the owner's word that it may go without.

## D7 — the contamination, whole

The owner saw the autumn's decline and asked for shorts because of it. On 2026-12-11 the coordinator read BTC's and ETH's month-end closes and 12 % swings over 2026-06-01 to 2026-12-10 — BTC +49.9 % from 06-30 to 10-04, −48.1 % from 10-04 to 12-05 — and the live book's gross by month. Records 63 and 66 read record 47's long-only book over `ohlc-rolling`, the later to 2026-11-29. On the same day the coordinator read the raw copy of Kraken's futures funding, which covers 2026-04-01 onward — its stamps, its missing hours and BTC's last rate pair, funding rates and no return of a rule. No short rule's return over 2026-04-01 onward has been computed by anyone. The author read `ohlc-full` and `derivatives-funding`'s rows to 2026-03-31, and from them the basis above: positions, counts, turnover and charges of the rule and of three variants beside it, and through them the knowledge that the short's cost is 1.4 to 1.8 times its size a year under margin — known, with the futures pricing's trading then read as 0.39 and since as 0.434, when the futures pricing was made the deciding one and the adopt row's p moved from 0.025 to 0.05 (Ruling), and when review moved the kill bar from the futures window to the whole history, arm A's bar on that window unread (D8). No return, Sharpe or head-to-head of any arm holding a short was read on any data: the scratch pricing function ran on real data with a sleeve of zeros alone, and on synthetic series otherwise. The rule was not changed after the basis was read; D1's alternatives were measured to say why not. The history itself is the one every A1, A2, B and P1 record was designed, adopted and re-read on, and the daily short variants' results on it (records 16, 28, 32, 62) were known before this rule was written.

## D8 — the bar, the head-to-head, the matrix

One record, under the futures pricing. The bar is the ratified kill bar, `a1_kill_bar` on arm B's governed net against `benchmark_4h_net_of_cost` at 0.006 over the whole history, `decisive_start` 1380 — the window record 47 is recorded passing the bar on (registry records 44 and 47: `passes` 1, SPA p 0.0045) — `var_trials` 0.0 — `[iter-176]`'s ruling for the B and C families, binding here by the coordinator's call of 2026-12-11 — cell (30, 42), 2000 resamples, D5's stressed series, calendar-year slices. Arm A takes the same bar beside it: a bar that arm A itself fails says nothing of the short. The head-to-head is `net_of_cost_verdict(arm B, arm A)` from the first return index of the window at which the arms differ, 13678, to the end. One pricing decides, so the adopt row asks the verdict's own **SPA p < 0.05**.

| # | The record reads | Verdict |
|---|---|---|
| 1 | arm A is not record 47's book (D2), or fails the kill bar | instrument finding: a reading, no verdict, no trial spent |
| 2 | the kill bar fails | reject |
| 3 | the bar passes, head-to-head mean ≤ 0 | reject |
| 4 | the bar passes, mean > 0, SPA p ≥ 0.05 | park |
| 5 | the bar passes, mean > 0, p < 0.05, arm B's maximum drawdown over the head-to-head's returns above 1.2 × arm A's | park |
| 6 | the bar passes, mean > 0, p < 0.05, drawdown within 1.2 × | adopt |

The 1.2 bound is spec 00139 D5's, carried by spec 00165; here it stands in for the stops D6 leaves out. Beside the matrix and deciding nothing: D4's margin figures; the borrow-unavailable twin (D6), its mean outperformance of arm A and its contribution in % of NAV a year over the head-to-head's returns; both arms' net and maximum drawdown by calendar year, 2022, 2025 and 2026 among them — 2014 and 2018 lie before the window and are read in the margin figures' full span alone; the share of closes short and the closes short by year; episodes; the mean short; the worst rally against an open short per asset; the short side's contribution in % of NAV a year, and its split into price, trading and financing before the governor.

## D9 — the family and its budget

Family key `S1` in a new bucket `S`, the short side's, budget **3** — the owner's answer of 2026-12-11 (Ruling). Trial 1 is this record; 2 and 3 are held for at most one variant the owner picks after reading it, under its own spec. `cli/registry/budget.py`'s literals, the test that pins them and master plan §12's two budget sentences change together.

## D10 — the recent period, read once, after the verdict

After the record is committed, whatever it says, one reading scores 2026-04-01 to `ohlc-rolling`'s as-of — the head on the run day, 2026-12-09 as this is written, at most 2026-12-10, the last day Kraken's copy covers — on the same position path: arm A, arm B under margin at the high and the low band, arm B under futures with **Kraken's own hourly funding** (`kraken-futures-funding-20261211`, frozen by the plan from the raw copy of 2025-12-10T09Z → 2026-12-11T13Z) from the first return after 2026-03-31 and the proxy before it. It reports each series' net by month, over the whole period, and over **2026-04-01 to 2026-10-31**, the span the owner named, with its maximum drawdown over the whole period, the closes short by month, the worst rally per asset, and — over the returns `derivatives-funding-20261211` also covers — the funding the shorts received at Kraken's rates less at the proxy's, which measures the proxy's error where both exist. Its instrument check is D2's on the in-sample prefix.

- **Kraken's copy as it is** (the coordinator's read of 2026-12-11): `funding_rate` is the answer's `relativeFundingRate`, a rate on position value — BTC's last `fundingRate` over it is 46722.19, BTC's price in USD. The copy lacks single hours: inside 2026-04-01T00Z to 2026-12-09T23Z, by the copy's own stamps, 2026-05-09T06Z for BTC and ETH and 2026-10-30T03Z for all four, and two single hours per asset before it. Kraken's historical-funding-rates page defines the stamp as "Start of the period to which the funding rate applies.", so the frozen set stores the settlement, the stamp plus one hour, which D5's rule maps to a return. A missing single hour carries no funding and is named by its settlement in the frozen set's manifest and, per asset, in the reading; two or more missing in a row refuse the freeze. The set and `derivatives-funding-20261211` join `zcrypto.toml`'s `authored_sets`, each with a data-catalog entry, and the controller pushes both to the hub before the reading's ledger line is committed: every set a committed reading cites has that channel (`tests/test_cited_sets_reach_the_hub.py`).
- **What it cannot change**: the registry verdict; a reject or a park into an adopt; the start of a promotion. It holds a handful of bear episodes the owner had already seen when asking, and it is never reported as holdout or out-of-sample evidence (`[iter-176]`).
- **What it can change**: after an adopt, an arm B net below arm A's over the whole period under the futures pricing holds D12's promotion until the owner says go by name; after a reject or a park, an arm B net above arm A's is a finding the owner may weigh when picking trial 2's variant, and nothing more.
- **Its cost**: once read, the period is spent for every later short rule — a variant under trials 2 and 3 is designed by someone who has seen it.

## D11 — subjects, keys, the hash rule

Two subjects in `cli/research/subjects_s1.py`, beside the frozen module. `s1-short-futures`, ruled, family `S1`, `n_trials` 1: the instrument's two keys, the window's four, the bar's seven and arm A's pass, the head-to-head's mean and p with the sensitivity's mean, both arms' drawdown and Sharpe, the contribution and its three parts, the borrow-unavailable twin's two, the four per-year maps, D8's engagement figures and D4's 24 margin figures. `s1-short-recent`, ruleless, kept with `--reading`. **The hash rule**: until this spec's sha256 is taken nobody computes a return of an arm holding a short over real data; the plan's dispatched tasks prove everything on synthetic series, and the run is the first such read. The spec is hashed after the code's reads close and before the run; the record is committed before D10's reading.

## D12 — what the verdict changes

- **Adopt**: Kraken futures is the venue proposed; the owner's choice reads the borrow-unavailable twin's two figures beside the contribution, since a gain the twin also earns needs no short. The owner confirms the venue, D10 is read, and master plan §12's staged sleeve promotion, whose home is T0123, begins under its own spec, which implements D6's missing rules in the engine and reads the terms D5 lists as unread. Rung 3 stays as it is until that promotion's own gates.
- **Park**: nothing promotes; the split, the margin figures and D10's reading go to the owner with trials 2 and 3.
- **Reject**: the short side as specified does not pay as futures on this history; the split says whether price or cost decided, and the margin figures what the same short would have cost there. Trials 2 and 3 stay unspent until the owner picks a variant or closes the family; the long-only and no-derivatives rules for live trading stand as they are.
- **Instrument finding**: the build is fixed under a fix range and the run repeated; no slot is spent.

## Out of scope

Any change to the engine, its targets, its config, a rung, an order path or a host; a futures account, key or endpoint, and any call to Kraken; a registered record or a test statistic for the margin pricing; `ohlc-rolling` before D10's reading, and `data/ohlc-holdout-*` at any time; a short rule other than D1's, a sweep, or a second cell; implementing §10's hard stop, time-stop, squeeze guard or carry hurdle; extending any dataset, or pushing one to the hub beyond D10's two — the coordinator's catch-up of `ohlc-rolling` and `derivatives-funding-20261211` and its raw copy of Kraken's funding are inputs here, not work; a new topic.
