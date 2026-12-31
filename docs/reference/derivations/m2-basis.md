# Family M2's three tries — the counts on the frozen sets and each rule on made-up series
The five as-run scripts behind the figures `docs/specs/00187-m2-first-try-design.md`, `docs/specs/00188-m2-second-try-design.md` and `docs/specs/00189-m2-third-try-design.md` quote in their measured bases, each with what it printed. None of the five outputs holds a value of the account, a price or a return of a real series: the first script counts on the two frozen design-window sets for the first two specs and the second takes one further count on them for the second spec, and the third spec reads both outputs from this page; the third script, the first try's, the fourth, the second try's, and the fifth, the third try's, open no data set and draw every price they use. So the five outputs stand on the page, as `perp-list-counts.md`'s does.
## The counts on the frozen sets
`counts.py`, sha256 `d007b46bfd0fc35dd1bf75a307d2b99a9fe1912f6e0ac2cebd769a006ad87f41`, run by the coordinator over `kraken-futures-panel` and `kraken-futures-hourly`, the data root its one argument, on the owner's word of 2026-12-29 (specs 00187's and 00188's "The owner's ruling"). It was run from the root of the main checkout, which holds the two sets, at code `695918a10e67fb27fe90a128113f52b2f0346b81` and a clean tree, as `uv run python .tmp/m2-counts/counts.py data`; that directory is disposable and this page is the kept copy. It reads listing dates, volume times close, recorded cost, funding presence and whether a close is present; it computes no return and prints no price. It counts for the family's first two rules: `# A` is the first try's block, `# B` the second's.
The text below hashes to the sha256 above. The coordinator ran it twice on 2026-12-29, once before either spec was written and again at 2026-12-29T02:58:24Z: both runs exited 0 and printed one output, sha256 `5aa28c5cc82e8966d298acea4674819808aa39bcf3ea1fb052c372119115b28b`, and stderr held one numpy DeprecationWarning and nothing else.
Its output, whole:
```
hours 21936 contracts 345 PF_XBTUSD in panel True month starts 29

# by month: list length; BTC listed; BTC's cap at the month start; listed contracts closed inside the month
2023-11 8 True 9.56 0
2023-12 10 True 13.12 0
2024-01 11 True 14.16 0
2024-02 12 True 19.43 0
2024-03 16 True 22.93 0
2024-04 31 True 57.20 0
2024-05 26 True 74.26 0
2024-06 27 True 84.17 0
2024-07 25 True 35.25 1
2024-08 23 True 38.48 0
2024-09 22 True 37.13 1
2024-10 19 True 28.12 0
2024-11 24 True 34.44 0
2024-12 33 True 66.45 0
2025-01 34 True 68.40 1
2025-02 31 True 52.97 0
2025-03 24 True 29.98 0
2025-04 26 True 46.98 0
2025-05 23 True 38.65 0
2025-06 31 True 43.52 0
2025-07 29 True 37.23 0
2025-08 40 True 42.66 0
2025-09 36 True 36.31 0
2025-10 31 True 31.31 0
2025-11 37 True 42.68 0
2025-12 33 True 37.77 0
2026-01 26 True 33.17 0
2026-02 27 True 28.41 0
2026-03 23 True 36.63 0
listed contracts closed inside their month, all months: 3

# A, days 1, 8, 15, 22 at 00:00 UTC, 61 daily closes: decisions 116, first 2023-11-01, last 2026-03-22; decisions in a month of 10 or more: 112
listed contract-decisions: 2952 | may not trade: 10 | cost unrecorded: 9 | cost above 40 bp: 1
recorded 10,000 USD cost at the decision hour, listed, bp a side: median 6.96 mean 7.41 p75 9.93 p90 12.68 p99 21.24
the same for PF_XBTUSD: median 0.25 p90 0.76 unrecorded 0 of 116
listed coin-decisions: 2836 | cap under 0.05: 16 | under 0.10: 184 | least cap 0.000 | BTC's cap least 9.56
listed coins with every close the signal reads, at held decisions: least 9 median 25 most 39 | listed coins without one: 0
held decisions by count of such coins: {9: 4, 10: 4, 11: 4, 15: 4, 18: 4, 21: 4, 22: 12, 23: 8, 24: 4, 25: 12, 26: 8, 28: 4, 30: 16, 32: 8, 33: 4, 35: 4, 36: 4, 39: 4}
listed contract-decisions at or after the contract's closing row: 5

# B, every 168 hours from the first month start, closes 720 hours apart: decisions 126, first 2023-11-01, last 2026-03-25; decisions in a month of 10 or more: 121
listed contract-decisions: 3194 | may not trade: 12 | cost unrecorded: 11 | cost above 40 bp: 2
recorded 10,000 USD cost at the decision hour, listed, bp a side: median 6.90 mean 7.44 p75 9.92 p90 12.67 p99 21.44
the same for PF_XBTUSD: median 0.28 p90 0.86 unrecorded 0 of 126
listed coin-decisions: 3068 | cap under 0.05: 23 | under 0.10: 257 | least cap 0.000 | BTC's cap least 9.56
listed coins with every close the signal reads, at held decisions: least 9 median 25 most 39 | listed coins without one: 0
held decisions by count of such coins: {9: 4, 10: 5, 11: 4, 15: 4, 18: 5, 21: 4, 22: 12, 23: 8, 24: 5, 25: 14, 26: 8, 28: 5, 30: 17, 32: 9, 33: 5, 35: 4, 36: 4, 39: 4}
listed contract-decisions at or after the contract's closing row: 7
```
A's label reads "61 daily closes" and the first try's rule reads two, the newest and the oldest of the 61. The script counts a close as present once a contract has had one at or before the row, so a contract with a close at the oldest row has one at each later row, and A's count of listed coins with every close is the count for the two.
Each block's `may not trade` holds every cell of its last line: `perp_book.may_trade` refuses a contract at or past its closing row (`cli/alpha/perp_book.py:67`, its last term `panel.closed > at`), so the 5 are among A's 10 and the 7 among B's 12, and the live contracts refused are 5 on each grid. That follows from the code and the two printed counts; the script did not print the split, nor how many of the `cost unrecorded` cells or of those under a cap are contracts at or past their closing row. At how many decisions `PF_XBTUSD` itself may not trade is "The further count on the frozen sets", below.
The script:
```python
"""Counts alone for family M2's two specs: BTC's place on the list, listed contracts removed inside a month, position caps,
the recorded 10,000 USD cost and the no-trade rule at each rule's decision hours, and how many listed coins have every
close a signal needs. Reads listing dates, volume x close, recorded cost and funding presence of the two frozen
design-window sets, and whether a close is present; it computes no return and prints no price."""
import sys
from pathlib import Path

import numpy as np

from cli.alpha import perp_book as pb
from cli.alpha import perp_list as pl
from cli.derivatives import hourly_set, perp_panel
from cli.derivatives.command import _PANEL_SET, _reading
from cli.registry.observed import ObservedReader

root = Path(sys.argv[1])
with _reading(root, _PANEL_SET, hourly_set.SET):
    panel = perp_panel.load(ObservedReader(root))
hours, names = len(panel.usd), list(panel.contracts)
day0 = np.datetime64(panel.hour0 // 24, "D")
months = pl.month_rows(panel)
B = names.index("PF_XBTUSD") if "PF_XBTUSD" in names else None
print("hours", hours, "contracts", len(names), "PF_XBTUSD in panel", B is not None, "month starts", len(months))

print("\n# by month: list length; BTC listed; BTC's cap at the month start; listed contracts closed inside the month")
removed_total = 0
for i, row in enumerate(months):
    end = months[i + 1] if i + 1 < len(months) else hours
    on = pl.month_list(panel, row)
    cap = pl.position_caps(panel, np.array([row]))[0]
    gone = on & (panel.closed < end)
    removed_total += int(gone.sum())
    print(str((day0 + row // 24).astype("datetime64[M]")), int(on.sum()), bool(on[B]), f"{cap[B]:.2f}", int(gone.sum()))
print("listed contracts closed inside their month, all months:", removed_total)

close_there = np.isfinite(panel.trade_close) | np.isfinite(panel.mark_close)
ever = np.maximum.accumulate(close_there, axis=0)  # a carried close exists at or before the row


def grid_a():
    days = day0 + np.arange(hours // 24)
    dom = (days - days.astype("datetime64[M]")).astype(int) + 1
    rows = np.arange(hours // 24)[np.isin(dom, (1, 8, 15, 22))] * 24
    return rows[(rows >= months[0]) & (rows <= hours - 2)]


def grid_b():
    return np.arange(months[0], hours - 1, 168)


def report(label, at, back_rows):
    on = pl.listed(panel, at)
    caps = pl.position_caps(panel, at)
    may = pb.may_trade(panel, at)
    cost = panel.cost10[at]
    coins = on.copy()
    coins[:, B] = False
    n_list = on.sum(axis=1)
    held = n_list >= 10
    scored = coins & np.all([ever[np.maximum(at - 1 - b, 0)] & (at - 1 - b >= 0)[:, None] for b in back_rows], axis=0) & (ever[np.maximum(at - 1 - max(back_rows), 0), B] & (at - 1 - max(back_rows) >= 0))[:, None]
    c = cost[on]
    print(f"\n# {label}: decisions {len(at)}, first {day0 + at[0] // 24}, last {day0 + at[-1] // 24}; decisions in a month of 10 or more: {int(held.sum())}")
    print("listed contract-decisions:", int(on.sum()), "| may not trade:", int((on & ~may).sum()), "| cost unrecorded:", int(np.isnan(c).sum()),
          "| cost above 40 bp:", int((c > pb.NO_TRADE_BP).sum()))
    print("recorded 10,000 USD cost at the decision hour, listed, bp a side: median %.2f mean %.2f p75 %.2f p90 %.2f p99 %.2f" % (
        np.nanmedian(c), np.nanmean(c), *np.nanpercentile(c, [75, 90, 99])))
    cb = cost[:, B][on[:, B]]
    print("the same for PF_XBTUSD: median %.2f p90 %.2f unrecorded %d of %d" % (np.nanmedian(cb), np.nanpercentile(cb, 90), int(np.isnan(cb).sum()), len(cb)))
    k = caps[coins]
    print("listed coin-decisions:", int(coins.sum()), "| cap under 0.05:", int((k < 0.05).sum()), "| under 0.10:", int((k < 0.10).sum()),
          "| least cap %.3f" % k.min(), "| BTC's cap least %.2f" % caps[:, B][on[:, B]].min())
    n = scored.sum(axis=1)[held]
    print("listed coins with every close the signal reads, at held decisions: least", int(n.min()), "median", int(np.median(n)), "most", int(n.max()),
          "| listed coins without one:", int((coins & ~scored)[held].sum()))
    print("held decisions by count of such coins:", dict(zip(*[x.tolist() for x in np.unique(n, return_counts=True)])))
    mid = on & (panel.closed[None, :] <= at[:, None])
    print("listed contract-decisions at or after the contract's closing row:", int(mid.sum()))


report("A, days 1, 8, 15, 22 at 00:00 UTC, 61 daily closes", grid_a(), [24 * k for k in range(61)])
report("B, every 168 hours from the first month start, closes 720 hours apart", grid_b(), [0, 720])
```
## The further count on the frozen sets
`btc-count.py`, sha256 `e221082f2cf57c288cd4546620cdb4c8f4de845bc15cc2bd2ef017bd39b5a4d9`, run by the coordinator over the same two sets on the owner's word of 2026-12-29 for this one count (spec 00188's "The owner's ruling"), from the root of the main checkout at code `695918a10e67fb27fe90a128113f52b2f0346b81` and a clean tree, as `uv run python .tmp/m2-counts/btc-count.py data`, once; its output file's time is 2026-12-29T13:12:41Z, it exited 0 and stderr was empty. It reads what `counts.py` reads, on `# B`'s grid, and prints at how many of the second try's decisions `perp_book.may_trade` refuses `PF_XBTUSD`; it computes no return and prints no price. The text of the script below hashes to the sha256 above.
Its output, sha256 `629b1ef54f8fac656c23f39f45503c5726a65d892072bce1e8b891b66c2fd2c7`, whole:
```
B, every 168 hours from the first month start: decisions 126 | in a month of 10 or more: 121 | PF_XBTUSD listed at: 126
PF_XBTUSD may not trade: at 0 of all decisions | 0 of those in a month of 10 or more | its cost unrecorded at: 0 | its cost above 40 bp at: 0 | at or past its closing row at: 0
```
The script:
```python
"""One count for family M2's second spec: at how many of its weekly decisions `perp_book.may_trade` refuses PF_XBTUSD itself.
Reads what `counts.py` beside it reads, on the same grid; it computes no return and prints no price."""
import sys
from pathlib import Path

import numpy as np

from cli.alpha import perp_book as pb
from cli.alpha import perp_list as pl
from cli.derivatives import hourly_set, perp_panel
from cli.derivatives.command import _PANEL_SET, _reading
from cli.registry.observed import ObservedReader

root = Path(sys.argv[1])
with _reading(root, _PANEL_SET, hourly_set.SET):
    panel = perp_panel.load(ObservedReader(root))
hours, names = len(panel.usd), list(panel.contracts)
months = pl.month_rows(panel)
B = names.index("PF_XBTUSD")
at = np.arange(months[0], hours - 1, 168)
on = pl.listed(panel, at)
held = on.sum(axis=1) >= 10
may = pb.may_trade(panel, at)[:, B]
cost = panel.cost10[at, B]
print("B, every 168 hours from the first month start: decisions", len(at), "| in a month of 10 or more:", int(held.sum()),
      "| PF_XBTUSD listed at:", int(on[:, B].sum()))
print("PF_XBTUSD may not trade: at", int((~may).sum()), "of all decisions |", int((~may & held).sum()), "of those in a month of 10 or more",
      "| its cost unrecorded at:", int(np.isnan(cost).sum()), "| its cost above 40 bp at:", int((cost > pb.NO_TRADE_BP).sum()),
      "| at or past its closing row at:", int((panel.closed[B] <= at).sum()))
```
## The rule on made-up series
`m2_basis.py`, sha256 `b57382ef2dad519d598132d2d39597203290ff1ee03d97d2012bb4377e7a0774`, run on 2026-12-29 at code `695918a10e67fb27fe90a128113f52b2f0346b81` as `uv run python .tmp/m2/author-a/m2_basis.py` from the branch's worktree, which is where it stood; that directory is disposable and this page is the kept copy. It was run twice and printed the output below byte for byte both times, sha256 `b644958e286821b8c64a2e5876a7d0f662db4344063a40df3a5bedd60868d60f`.
It opens no data set. It builds a made-up panel on the real calendar's hours, runs the first try's rule on it through `perp_book.simulate` with every decision probed, and reads the result through `perp_lines.read` by plan 00185's recipe. Imported, not typed again: the simulator, its fee `perp_book.FEE`, the lines and their mark, the list and the calendar's two ends. Typed, each named in the script: the rule's four settings; the stress of 1.5; 25 coins and a cost of 6.96 bp for a 10,000 USD order in every hour, both medians of the counts above; and the ASSUMED yearly volatilities, 0.50 for BTC, 0.30 for a move every coin shares against BTC, and 0.36 to 1.20 for a coin's own.
Its output, whole:
```
hours 21936 | decisions 116 first 2023-11-01 last 2026-03-22 | each a multiple of 24: True
days between decisions: least 7 most 10
decisions with no close 1,440 hours behind: 4 in ['2023-11']
days of the window 882 | days from the first decision with both closes 852
Sharpe at which t is 2.0: over the window 1.2866, over the days from that decision 1.3091
largest gross a row can ask: 1.90 with 39 coins, 1.20 with 25
a side costs 11.96 bp, 17.94 under the stress
made-up world: 25 coins and PF_XBTUSD on every list; 400 draws a cell; seed 20261229
ASSUMED volatility a year: BTC 0.50, the move coins share against BTC 0.30, a coin's own 0.36 to 1.20

per cell: the drift a year, the days a direction lasts, whose direction, the log move of one such run;
the share of draws passing each line and all five; then means over draws
drift days who  a run | line1 line2 line3 line4 line5   all |      t | net %/yr vol %/yr | traded x/yr | cost %/yr stressed | gross | days on a side | abs slope
 0.00   90 each 0.000 | 0.020 0.352 0.195 0.220 0.398 0.020 |  -0.21 |    -2.09    15.76 |       23.10 |      2.76     4.14 | 0.881 |           46.9 |     0.009
 0.60   90 each 0.148 | 0.075 0.713 0.415 0.540 0.752 0.070 |   0.67 |     6.91    15.91 |       22.62 |      2.71     4.06 | 0.894 |           48.8 |     0.009
 0.90   90 each 0.222 | 0.388 0.925 0.720 0.863 0.945 0.378 |   1.67 |    17.41    16.08 |       22.06 |      2.64     3.96 | 0.909 |           51.2 |     0.009
 1.00   90 each 0.247 | 0.540 0.963 0.795 0.920 0.973 0.530 |   2.08 |    21.75    16.14 |       21.85 |      2.61     3.92 | 0.914 |           52.1 |     0.009
 1.20   90 each 0.296 | 0.830 0.993 0.925 0.993 0.995 0.810 |   2.99 |    31.55    16.26 |       21.38 |      2.56     3.84 | 0.926 |           54.2 |     0.010
 1.50   90 each 0.370 | 0.990 1.000 0.995 1.000 1.000 0.988 |   4.52 |    48.71    16.47 |       20.58 |      2.46     3.69 | 0.945 |           58.1 |     0.011
 1.20   45 each 0.148 | 0.290 0.897 0.688 0.797 0.907 0.282 |   1.44 |    15.11    16.15 |       22.04 |      2.64     3.95 | 0.914 |           51.5 |     0.009
 1.20  180 each 0.592 | 0.938 1.000 0.975 1.000 1.000 0.932 |   3.88 |    41.23    16.31 |       20.99 |      2.51     3.77 | 0.932 |           56.1 |     0.010
 1.20   90 all  0.296 | 0.018 0.325 0.172 0.215 0.383 0.015 |  -0.26 |    -2.22    13.61 |       18.84 |      2.25     3.38 | 0.681 |           50.8 |     0.007

standard error of a share over 400 draws: at most 0.025
```
The first seven lines hold for the real panel as for the made-up one: the calendar, the Sharpe the lines' mark asks, the largest gross the rule can ask, and the cost of a side at the stated level. Each row of the table is one cell of 400 draws: the drift planted in every coin against BTC, in log return a year; the days its direction lasts before it is drawn afresh; whether each coin has a direction of its own or all coins share one; the log move of one such run; the share of draws in which each of spec 00185 D7's five lines held, and all five; then means over the draws of the t of line 1, the net result and the book's volatility in % of the book a year, what was traded in times the book a year, the fee and crossing cost in % of the book a year and the same under the stress, the gross the rule asked, the days a coin stayed on one side, and the absolute slope of line 5. A draw's walks are the same in every cell, so two cells differ by their planted drift alone.
What the made-up world leaves out: funding is nought; the same 26 contracts are on every month's list, where the real list runs from 8 to 40; no position cap cuts a weight; the cost is one level in every hour; no contract is removed. The shares rank sizes and shapes of a planted pattern against each other under the assumed volatilities and say nothing of the real window.
The script:
```python
"""Family M2's first rule on made-up series alone: how much it trades, what the simulator charges it, and how often the five
lines read AHEAD on walks with no pattern and on walks with a planted one. It opens no data set: every price is drawn here
from a fixed seed, on the real calendar's hours. The simulator, its fee and the lines are imported; the volatilities, the
planted pattern, the count of coins and the one cost level are this script's, each named where it is set."""

import sys
from multiprocessing import Pool

import numpy as np

from cli.alpha import perp_book as pb
from cli.alpha import perp_lines, perp_list
from cli.alpha.coin_ranking import carried
from cli.derivatives import perp_panel

SEED, DRAWS = 20261229, 400
LOOKBACK, WEIGHT, FEWEST, DAYS_OF_MONTH = 1440, 0.05, 10, (1, 8, 15, 22)  # the rule's settings
COINS = 25  # the median count of listed coins at the rule's held decisions, from the counts on the frozen sets
COST10_BP = 6.96  # the median recorded cost of a 10,000 USD order at the rule's decision hours, from the same counts
BTC_VOL, COMMON_VOL, OWN_VOL = 0.50, 0.30, 0.60  # ASSUMED, a year: BTC; the move every coin shares against BTC; a coin's own
OWN_SPREAD = (0.6, 2.0)  # ASSUMED: a coin's own volatility is OWN_VOL times a factor spaced evenly over this range
STRESS = 1.5  # spec 00185 D4, as plan 00185's recipe for the lines passes it
# A cell: the planted drift against BTC in log return a year; the days it keeps its direction; whether every coin has its
# own direction ("each") or all coins share one ("all").
CELLS = (
    (0.0, 90, "each"),
    (0.6, 90, "each"),
    (0.9, 90, "each"),
    (1.0, 90, "each"),
    (1.2, 90, "each"),
    (1.5, 90, "each"),
    (1.2, 45, "each"),
    (1.2, 180, "each"),
    (1.2, 90, "all"),
)
YEAR_HOURS = 8760
NAMES = (*(f"PF_C{k:02d}USD" for k in range(COINS)), "PF_XBTUSD")  # in name order, BTC the last column
HOUR0 = int(perp_panel.START.timestamp()) // 3600
HOURS = int((perp_panel.END - perp_panel.START).total_seconds()) // 3600


def decisions(panel):
    """The rows of 00:00 UTC on days 1, 8, 15 and 22 of each calendar month, from the first month start on."""
    days = np.datetime64(panel.hour0 // 24, "D") + np.arange(len(panel.usd) // 24)
    day_of_month = (days - days.astype("datetime64[M]")).astype(int) + 1
    rows = np.arange(len(days))[np.isin(day_of_month, DAYS_OF_MONTH)] * 24
    return rows[(rows >= perp_list.month_rows(panel)[0]) & (rows < len(panel.usd) - 1)]


def inputs_of(panel):
    """The three hourly arrays the rule reads, the list and the closing rows laid one row early."""
    rows = np.arange(len(panel.usd))
    return {
        "close": carried(np.where(np.isfinite(panel.trade_close), panel.trade_close, panel.mark_close)),
        "listed": perp_list.listed(panel, np.minimum(rows + 1, len(rows) - 1)),
        "standing": panel.closed[None, :] > (rows + 1)[:, None],
    }


def rule_of(btc):
    def rule(inputs, at):
        new, old = at - 1, at - 1 - LOOKBACK
        now, then = inputs["close"][new], inputs["close"][np.maximum(old, 0)]
        known = (old >= 0)[:, None] & np.isfinite(now) & np.isfinite(then) & (now > 0.0) & (then > 0.0)
        known &= known[:, [btc]]
        with np.errstate(all="ignore"):
            move = np.log(now / then)
        against = move - move[:, [btc]]
        listed = inputs["listed"][new]
        held = listed & inputs["standing"][new] & known & (listed.sum(axis=1) >= FEWEST)[:, None]
        held[:, btc] = False
        side = np.sign(np.where(held, against, 0.0))
        longs, shorts = (side > 0).sum(axis=1)[:, None], (side < 0).sum(axis=1)[:, None]
        smaller = np.minimum(longs, shorts)
        up = WEIGHT * smaller / np.maximum(longs, 1)
        down = -WEIGHT * smaller / np.maximum(shorts, 1)
        return np.where((side > 0) & (smaller > 0), up, 0.0) + np.where((side < 0) & (smaller > 0), down, 0.0)

    return rule


def world(draw, drift, run_days, who):
    """A made-up panel on the real calendar: BTC a walk, every coin BTC's move plus a move all coins share, its own, and a
    drift of `drift` a year whose direction is drawn afresh every `run_days` days, for each coin apart or for all at once.
    No funding, every contract on every month's list, no cap near a weight, every hour's cost of a 10,000 USD order
    `COST10_BP`. The walks of a draw are the same in every cell."""
    noise, plant = (np.random.default_rng(seed) for seed in np.random.SeedSequence([SEED, draw]).spawn(2))
    step = 1.0 / np.sqrt(YEAR_HOURS)
    btc = noise.normal(0.0, BTC_VOL * step, HOURS)
    common = noise.normal(0.0, COMMON_VOL * step, HOURS)
    own = noise.normal(0.0, step, (HOURS, COINS)) * OWN_VOL * np.linspace(*OWN_SPREAD, COINS)
    width = COINS if who == "each" else 1
    run = (np.arange(HOURS)[:, None] + plant.integers(0, run_days * 24, width)) // (run_days * 24)
    direction = plant.choice((-1.0, 1.0), (int(run.max()) + 1, width))
    planted = drift / YEAR_HOURS * np.take_along_axis(direction, run, axis=0)
    moves = np.column_stack([btc[:, None] + common[:, None] + own + planted, btc])
    level = np.vstack([np.zeros((1, COINS + 1)), np.cumsum(moves, axis=0)])
    opens, closes = 100.0 * np.exp(level[:-1]), 100.0 * np.exp(level[1:])
    shape = (HOURS, COINS + 1)
    return perp_list.Panel(
        hour0=HOUR0,
        contracts=NAMES,
        opened=np.full(COINS + 1, -2400, dtype=np.int64),
        closed=np.full(COINS + 1, perp_list.NEVER, dtype=np.int64),
        trade_open=opens,
        trade_close=closes,
        usd=np.full(shape, 5_000_000.0),
        mark_open=opens,
        mark_close=closes,
        cost=np.full(shape, 5.0),
        cost10=np.full(shape, COST10_BP),
        funding=np.zeros(shape),
    )


def one(job):
    """One draw of one cell, through `perp_book.simulate` with every decision probed and plan 00185's recipe for the lines."""
    cell, draw = job
    panel = world(draw, *CELLS[cell])
    btc = panel.contracts.index("PF_XBTUSD")
    at, inputs, rule = decisions(panel), inputs_of(panel), rule_of(btc)
    result = pb.simulate(panel, rule, inputs, at, probes=len(at))
    net = pb.daily(pb.net(result, fee=pb.FEE), panel.hour0)
    stressed = pb.daily(pb.net(result, fee=pb.FEE, stress=STRESS), panel.hour0)
    days = np.datetime64(panel.hour0 // 24, "D") + np.arange(len(net))
    market = perp_lines.market_days(pb.fills(panel)[:, btc], panel.hour0)
    first = perp_list.month_rows(panel)[0] // 24
    lines = perp_lines.read(net[first:], stressed[first:], days[first:], market[first:])
    total = net[first:].sum(axis=1)
    years = len(total) / 365.0
    weights = rule(inputs, at)[at - 1 - LOOKBACK >= 0]
    sides = np.sign(weights[:, :COINS])
    kept = COINS * (at[-1] - at[-len(sides)]) / 24 / max(int((sides[1:] != sides[:-1]).sum()), 1)
    return (
        lines.t >= perp_lines.T_MARK,
        lines.stressed > 0.0,
        lines.worst_year > 0.0,
        lines.without_best > 0.0,
        lines.without_market > 0.0,
        lines.ahead,
        lines.t,
        100 * lines.net / years,
        100 * total.std(ddof=1) * np.sqrt(365.0),
        result.traded.sum() / years,
        100 * (pb.FEE * result.traded + result.crossing).sum() / years,
        np.abs(weights).sum(axis=1).mean(),
        kept,
        abs(lines.slope),
    )


def main():
    draws = int(sys.argv[1]) if len(sys.argv) > 1 else DRAWS
    panel = world(0, *CELLS[0])
    at = decisions(panel)
    day0 = np.datetime64(HOUR0 // 24, "D")
    short = at[at - 1 - LOOKBACK < 0]
    window_days = (HOURS - perp_list.month_rows(panel)[0]) // 24
    held_days = (HOURS - at[at - 1 - LOOKBACK >= 0][0]) // 24
    side_bp = 1e4 * pb.FEE + COST10_BP
    print("hours", HOURS, "| decisions", len(at), "first", day0 + at[0] // 24, "last", day0 + at[-1] // 24, "| each a multiple of 24:", bool((at % 24 == 0).all()))
    print("days between decisions: least", int(np.diff(at).min() // 24), "most", int(np.diff(at).max() // 24))
    print("decisions with no close 1,440 hours behind:", len(short), "in", sorted({str((day0 + row // 24).astype("datetime64[M]")) for row in short}))
    print("days of the window", window_days, "| days from the first decision with both closes", held_days)
    print("Sharpe at which t is %.1f: over the window %.4f, over the days from that decision %.4f" % (
        perp_lines.T_MARK, perp_lines.T_MARK / np.sqrt(window_days / 365.0), perp_lines.T_MARK / np.sqrt(held_days / 365.0)))
    print("largest gross a row can ask: %.2f with 39 coins, %.2f with %d" % (2 * WEIGHT * (39 // 2), 2 * WEIGHT * (COINS // 2), COINS))
    print("a side costs %.2f bp, %.2f under the stress" % (side_bp, STRESS * side_bp))
    print("made-up world:", COINS, "coins and PF_XBTUSD on every list;", draws, "draws a cell; seed", SEED)
    print("ASSUMED volatility a year: BTC %.2f, the move coins share against BTC %.2f, a coin's own %.2f to %.2f" % (
        BTC_VOL, COMMON_VOL, OWN_VOL * OWN_SPREAD[0], OWN_VOL * OWN_SPREAD[1]))
    jobs = [(cell, draw) for cell in range(len(CELLS)) for draw in range(draws)]
    with Pool() as pool:
        rows = np.array(pool.map(one, jobs, chunksize=4), dtype=float).reshape(len(CELLS), draws, -1)
    print("\nper cell: the drift a year, the days a direction lasts, whose direction, the log move of one such run;")
    print("the share of draws passing each line and all five; then means over draws")
    print("drift days who  a run | line1 line2 line3 line4 line5   all |      t | net %/yr vol %/yr | traded x/yr | cost %/yr stressed | gross | days on a side | abs slope")
    for (drift, run_days, who), cell in zip(CELLS, rows, strict=True):
        mean = cell.mean(axis=0)
        print("%5.2f %4d %-4s %5.3f | %5.3f %5.3f %5.3f %5.3f %5.3f %5.3f | %6.2f | %8.2f %8.2f | %11.2f | %9.2f %8.2f | %5.3f | %14.1f | %9.3f" % (
            drift, run_days, who, drift * run_days / 365.0, *mean[:6], mean[6], mean[7], mean[8], mean[9], mean[10], STRESS * mean[10], mean[11], mean[12], mean[13]))
    print("\nstandard error of a share over %d draws: at most %.3f" % (draws, 0.5 / np.sqrt(draws)))


if __name__ == "__main__":
    main()
```
## The second try's rule on made-up series
`m2_basis_b.py`, sha256 `931fd175073e464997aa15fa03de0eefe9f53f58749f2958095a9f5215567b8f`, behind items 2 and 3 of the measured basis of `docs/specs/00188-m2-second-try-design.md`, whose item 1 is the `# B` block of the counts above. It was run on 2026-12-29 at code `8b4bfe4303bbbf1ce65c9de23a851a2b844b90ce` as `uv run python .tmp/m2/author-b/m2_basis_b.py` from the branch's worktree, which is where it stood; that directory is disposable and this page is the kept copy. It was run twice and printed the output below byte for byte both times, sha256 `cb6d81aa2ec0df7c0e07c9801f4dbab6b60868721b22d5ba51b90bba201837cb`.
It opens no data set. It builds a made-up panel on the real calendar's hours, runs the second try's rule on it through `perp_book.simulate` with every decision probed, and reads the result through `perp_lines.read` by plan 00185's recipe. Imported, not typed again: the simulator, its fee `perp_book.FEE` and its gross limit, the lines and their mark, the list and the calendar's two ends. Copied from the first try's script above, since a script imports nothing from a page: `inputs_of` unchanged; `world`, with BTC's own drift, the multiple of BTC's move a coin carries, a direction held down throughout and `PF_XBTUSD`'s own cost level added to it; and the frame of `one` and of `main`. Typed, each named in the script: the rule's three settings; the stress of 1.5; 25 coins, and a cost of 6.90 bp for a 10,000 USD order in every hour for a coin and 0.28 for `PF_XBTUSD`, three medians of the counts' `# B` block; the ASSUMED yearly volatilities, 0.50 for BTC, 0.30 for a move every coin shares against BTC and 0.36 to 1.20 for a coin's own; and, in the cells that have them, the ASSUMED drift of BTC itself, 0.8 a year either way, and the ASSUMED multiple of 1.5.
With no drift of BTC's own and a multiple of 1, `world` draws the first try's script's prices: the seed and the order of its draws are that script's. The two were compared on four draws, one each of four cells, by a scratch check that was not kept, and their trade opens and closes were equal to the last bit; the cost of a 10,000 USD order differs, as said above.
Its output, whole:
```
hours 21936 | weekly decisions 126 first 2023-11-01 last 2026-03-25 | each a multiple of 24: True | weekdays: [2] (Monday 0)
decisions on this made-up panel, where no list is short: 126 | the same rows as the weekly ones: True
month starts 29 | on the weekly grid: 4 in ['2023-11', '2024-05', '2025-01', '2025-10']
hours from a month start to the first weekly decision at or after it: least 0 most 144 | from 2023-11's: 0 | from 2023-12's: 120
decisions with no close 720 hours behind: 0 | the oldest row the first decision reads: 47
days of the window 882 | days from the first weekly decision of 2023-12, 2023-12-06 : 847
Sharpe at which t is 2.0: over the window 1.2866, over the days from that decision 1.3129
largest gross a row can ask: 2.00, 1.00 in coins and 1.00 in PF_XBTUSD | of the 31 rows with 9 to 39 coins all long, np.abs(row).sum() is above 2.0 in 0
a coin's weight with 9, 25 and 39 coins: 0.1111 0.0400 0.0256
a side costs 11.90 bp in a coin and 5.28 in PF_XBTUSD, 17.85 and 7.92 under the stress
made-up world: 25 coins and PF_XBTUSD on every list; 400 draws a cell; seed 20261229
ASSUMED volatility a year: BTC 0.50, the move coins share against BTC 0.30, a coin's own 0.36 to 1.20

per cell: a coin's drift against BTC a year, the days a direction lasts, whose direction, BTC's own drift a year, the multiple of BTC's move a coin carries

the lines: the share of draws passing each line and all five; then means over draws
drift days who  BTC's beta | line1 line2 line3 line4 line5   all |      t | net %/yr vol %/yr | BTC best | line 4 of line 1 |  slope | BTC's part %/yr | PF_XBTUSD's net %/yr coins'
 0.00   90 each  0.00  1.0 | 0.010 0.318 0.152 0.188 0.375 0.010 |  -0.35 |    -4.27    19.95 |    0.318 |         4 of   4 |  0.000 |           -0.03 |                -0.16  -4.12
 0.60   90 each  0.00  1.0 | 0.040 0.570 0.328 0.390 0.613 0.040 |   0.34 |     4.41    19.83 |    0.325 |        16 of  16 |  0.001 |           -0.02 |                -0.40   4.81
 1.00   90 each  0.00  1.0 | 0.320 0.920 0.660 0.800 0.935 0.305 |   1.49 |    19.02    19.66 |    0.295 |       128 of 128 |  0.002 |            0.00 |                -0.49  19.51
 1.20   90 each  0.00  1.0 | 0.583 0.980 0.833 0.920 0.990 0.560 |   2.28 |    28.92    19.54 |    0.278 |       233 of 233 |  0.003 |            0.02 |                -0.52  29.44
 1.50   90 each  0.00  1.0 | 0.940 1.000 0.958 0.998 1.000 0.917 |   3.64 |    46.01    19.40 |    0.237 |       376 of 376 |  0.005 |            0.05 |                -0.66  46.67
 1.00   90 all   0.00  1.0 | 0.318 0.875 0.625 0.760 0.900 0.282 |   1.43 |    20.43    21.40 |    0.328 |       127 of 127 |  0.003 |            0.01 |                -0.51  20.94
 1.20   90 all   0.00  1.0 | 0.550 0.950 0.770 0.880 0.963 0.495 |   2.08 |    30.55    21.95 |    0.325 |       218 of 220 |  0.004 |            0.03 |                -0.55  31.10
 1.50   90 all   0.00  1.0 | 0.838 0.995 0.917 0.963 0.995 0.800 |   3.11 |    48.11    22.90 |    0.305 |       332 of 335 |  0.006 |            0.06 |                -0.56  48.66
 1.20   45 all   0.00  1.0 | 0.335 0.870 0.630 0.748 0.905 0.302 |   1.43 |    20.85    21.63 |    0.292 |       131 of 134 |  0.003 |            0.02 |                -0.97  21.82
 1.20  180 all   0.00  1.0 | 0.600 0.968 0.770 0.900 0.970 0.562 |   2.33 |    34.37    22.00 |    0.318 |       238 of 240 |  0.004 |            0.04 |                -0.74  35.12
 1.20   90 all   0.00  1.5 | 0.378 0.897 0.652 0.807 0.915 0.350 |   1.61 |    28.56    26.02 |    0.305 |       151 of 151 |  0.005 |            0.78 |                -0.69  29.25
 1.20   90 down  0.80  1.0 | 0.458 0.932 0.698 0.365 0.948 0.235 |   1.86 |    26.76    21.92 |    0.940 |       101 of 183 |  0.004 |            0.34 |                32.23  -5.47
 1.20   90 down -0.80  1.0 | 0.448 0.932 0.698 0.900 0.940 0.407 |   1.85 |    25.88    21.53 |    0.028 |       179 of 179 |  0.004 |           -0.27 |               -22.83  48.71
 0.00   90 each  0.80  1.5 | 0.085 0.552 0.343 0.455 0.463 0.077 |   0.31 |     5.62    24.31 |    0.168 |        34 of  34 |  0.057 |            6.06 |               -10.90  16.52

the book: means over draws
drift days who  BTC's beta | traded x/yr PF_XBTUSD's | cost %/yr stressed PF_XBTUSD's | gross | PF_XBTUSD's weight: mean size, largest, share short | days on a side
 0.00   90 each  0.00  1.0 |       39.92       11.76 |      3.97     5.96        0.62 | 1.297 |                          0.297    1.000        0.496 |           31.6
 0.60   90 each  0.00  1.0 |       39.24       11.54 |      3.91     5.86        0.61 | 1.291 |                          0.291    1.000        0.496 |           32.3
 1.00   90 each  0.00  1.0 |       38.10       11.17 |      3.79     5.69        0.59 | 1.281 |                          0.281    1.000        0.494 |           33.6
 1.20   90 each  0.00  1.0 |       37.25       10.85 |      3.72     5.57        0.57 | 1.274 |                          0.274    1.000        0.495 |           34.5
 1.50   90 each  0.00  1.0 |       35.85       10.36 |      3.58     5.37        0.55 | 1.264 |                          0.264    1.000        0.494 |           36.2
 1.00   90 all   0.00  1.0 |       38.21       11.40 |      3.79     5.69        0.60 | 1.371 |                          0.371    1.000        0.499 |           33.8
 1.20   90 all   0.00  1.0 |       37.49       11.21 |      3.72     5.58        0.59 | 1.398 |                          0.398    1.000        0.500 |           34.8
 1.50   90 all   0.00  1.0 |       36.32       10.94 |      3.60     5.40        0.58 | 1.444 |                          0.444    1.000        0.501 |           36.5
 1.20   45 all   0.00  1.0 |       38.39       11.64 |      3.80     5.70        0.61 | 1.381 |                          0.381    1.000        0.504 |           33.9
 1.20  180 all   0.00  1.0 |       37.17       11.05 |      3.69     5.54        0.58 | 1.402 |                          0.402    1.000        0.501 |           35.1
 1.20   90 all   0.00  1.5 |       39.92       12.65 |      3.91     5.87        0.67 | 1.426 |                          0.426    1.000        0.503 |           34.3
 1.20   90 down  0.80  1.0 |       36.88       10.99 |      3.66     5.49        0.58 | 1.407 |                          0.407    1.000        0.158 |           35.3
 1.20   90 down -0.80  1.0 |       36.45       10.82 |      3.62     5.43        0.57 | 1.407 |                          0.407    1.000        0.158 |           35.3
 0.00   90 each  0.80  1.5 |       42.28       13.20 |      4.16     6.24        0.70 | 1.360 |                          0.360    1.000        0.606 |           31.9

standard error of a share over 400 draws: at most 0.025
```
The first ten lines hold for the real panel as for the made-up one, the second excepted, which says that no list of the made-up panel is short: the weekly grid and its weekday, the month starts that lie on it, the hours from a month start to the first weekly decision at or after it, the oldest row a decision reads, the Sharpe the lines' mark asks, the largest gross the rule can ask, a coin's weight, and the cost of a side at the stated levels. The sixth takes from the counts above that 2023-11 is the one month whose list is short. The eighth's three figures of the gross are typed in its print line and not computed, and its count is of rows laid N + 1 cells wide: a row of the panel's width of 345 contracts was not summed here, and can pass the limit by rounding alone (spec 00188 D3).
Each row of the two tables is one cell of 400 draws: the drift planted in every coin against BTC, in log return a year; the days its direction lasts before it is drawn afresh; whether each coin has a direction of its own, all coins share one, or the direction is down for all coins over the whole window, where the days say nothing; BTC's own drift a year; and how many times BTC's hourly move a coin carries. The first table: the share of draws in which each of spec 00185 D7's five lines held, and all five; means over the draws of the t of line 1, the net result and the book's volatility in % of the book a year; the share of draws in which `PF_XBTUSD`'s own summed net was the largest of all contracts', the sum line 4 takes out; of the draws that passed line 1, how many passed line 4; the mean slope of line 5 and what line 5 takes out, the total less `without_market`, in % of the book a year; and the means of `PF_XBTUSD`'s own net and of the coins' together. The second table: what was traded in times the book a year and `PF_XBTUSD`'s part of it; the fee and crossing cost in % of the book a year, the same under the stress, and `PF_XBTUSD`'s part of the first; the gross the rule asked; `PF_XBTUSD`'s weight, its mean size, its largest size over every decision of every draw, and the share of decisions at which it is below 0, the book then long coins; and the days a coin stayed on one side. A draw's walks are the same in every cell, so two cells differ by what is planted alone.
What the made-up world leaves out: funding is nought; the same 26 contracts are on every month's list, where the real list runs from 8 to 40; no position cap cuts a weight; the cost is one level for a coin and one for `PF_XBTUSD` in every hour; no contract is removed and no list is short, so the rule's path for either is not run here. The shares rank sizes and shapes of a planted pattern against each other under the assumed volatilities, drift and multiple, and say nothing of the real window.
The script:
```python
"""Family M2's second rule on made-up series alone: how much it trades with its BTC leg, what the simulator charges it, how
often BTC is the contract line 4 takes out, what line 5 takes out, and how often the five lines read AHEAD on walks with no
pattern and on walks with a planted one. It opens no data set: every price is drawn here from a fixed seed, on the real
calendar's hours. The simulator, its fee and the lines are imported; the volatilities, the planted patterns, the count of
coins and the two cost levels are this script's, each named where it is set. `inputs_of`, `world` and the frame of `one` and
`main` are copied from the first try's script on `docs/reference/derivations/m2-basis.md` and changed where marked."""

import sys
from multiprocessing import Pool

import numpy as np

from cli.alpha import perp_book as pb
from cli.alpha import perp_lines, perp_list
from cli.alpha.coin_ranking import carried
from cli.derivatives import perp_panel

SEED, DRAWS = 20261229, 400  # the first try's script's seed: a draw's walks are that script's
LOOKBACK, STEP, FEWEST = 720, 168, 10  # the rule's settings
COINS = 25  # the median count of listed coins with both closes at the rule's held decisions, from the counts on the frozen sets
COIN_COST10_BP, BTC_COST10_BP = 6.90, 0.28  # the medians of the recorded cost of a 10,000 USD order at the rule's decision hours, same counts
BTC_VOL, COMMON_VOL, OWN_VOL = 0.50, 0.30, 0.60  # ASSUMED, a year: BTC; the move every coin shares against BTC; a coin's own
OWN_SPREAD = (0.6, 2.0)  # ASSUMED: a coin's own volatility is OWN_VOL times a factor spaced evenly over this range
STRESS = 1.5  # spec 00185 D4, as plan 00185's recipe for the lines passes it
# A cell: the planted drift of a coin against BTC in log return a year; the days it keeps its direction; whose direction it is,
# every coin's own ("each"), one all coins share ("all"), or down for all coins over the whole window ("down"); BTC's own
# drift in log return a year, ASSUMED; and the multiple of BTC's hourly move every coin carries, ASSUMED.
CELLS = (
    (0.0, 90, "each", 0.0, 1.0),
    (0.6, 90, "each", 0.0, 1.0),
    (1.0, 90, "each", 0.0, 1.0),
    (1.2, 90, "each", 0.0, 1.0),
    (1.5, 90, "each", 0.0, 1.0),
    (1.0, 90, "all", 0.0, 1.0),
    (1.2, 90, "all", 0.0, 1.0),
    (1.5, 90, "all", 0.0, 1.0),
    (1.2, 45, "all", 0.0, 1.0),
    (1.2, 180, "all", 0.0, 1.0),
    (1.2, 90, "all", 0.0, 1.5),
    (1.2, 90, "down", 0.8, 1.0),
    (1.2, 90, "down", -0.8, 1.0),
    (0.0, 90, "each", 0.8, 1.5),
)
YEAR_HOURS = 8760
NAMES = (*(f"PF_C{k:02d}USD" for k in range(COINS)), "PF_XBTUSD")  # in name order, BTC the last column
HOUR0 = int(perp_panel.START.timestamp()) // 3600
HOURS = int((perp_panel.END - perp_panel.START).total_seconds()) // 3600


def decisions(panel):
    """Every `STEP` hours from the first month start, and the first hour of a month whose list is shorter than `FEWEST`."""
    months = perp_list.month_rows(panel)
    weekly = np.arange(months[0], len(panel.usd) - 1, STEP)
    short = np.array([row for row in months if perp_list.month_list(panel, row).sum() < FEWEST], dtype=np.int64)
    rows = np.union1d(weekly, short)
    return rows[rows < len(panel.usd) - 1]


def inputs_of(panel):
    """The three hourly arrays the rule reads, the list and the closing rows laid one row early. Copied unchanged."""
    rows = np.arange(len(panel.usd))
    return {
        "close": carried(np.where(np.isfinite(panel.trade_close), panel.trade_close, panel.mark_close)),
        "listed": perp_list.listed(panel, np.minimum(rows + 1, len(rows) - 1)),
        "standing": panel.closed[None, :] > (rows + 1)[:, None],
    }


def rule_of(btc):
    def rule(inputs, at):
        new, old = at - 1, at - 1 - LOOKBACK
        now, then = inputs["close"][new], inputs["close"][np.maximum(old, 0)]
        known = (old >= 0)[:, None] & np.isfinite(now) & np.isfinite(then) & (now > 0.0) & (then > 0.0)
        listed, standing = inputs["listed"][new], inputs["standing"][new]
        book = (listed.sum(axis=1) >= FEWEST) & listed[:, btc] & standing[:, btc] & known[:, btc]
        with np.errstate(all="ignore"):
            move = np.log(now / then)
        against = move - move[:, [btc]]
        sided = listed & standing & known & book[:, None]
        sided[:, btc] = False
        side = np.sign(np.where(sided, against, 0.0))
        count = np.maximum(sided.sum(axis=1), 1)
        weights = side / count[:, None]
        weights[:, btc] = ((side < 0).sum(axis=1) - (side > 0).sum(axis=1)) / count
        return weights

    return rule


def world(draw, drift, run_days, who, btc_drift, beta):
    """A made-up panel on the real calendar: BTC a walk with a drift of `btc_drift` a year, every coin `beta` times BTC's
    move plus a move all coins share, its own, and a drift of `drift` a year whose direction is drawn afresh every
    `run_days` days, for each coin apart or for all at once, or is down throughout. No funding, every contract on every
    month's list, no cap near a weight, every hour's cost of a 10,000 USD order `COIN_COST10_BP`, BTC's `BTC_COST10_BP`.
    The walks of a draw are the same in every cell, and with no BTC drift and a `beta` of 1 the prices are the first try's
    script's. Changed from it: BTC's drift, `beta`, the direction "down" and BTC's own cost."""
    noise, plant = (np.random.default_rng(seed) for seed in np.random.SeedSequence([SEED, draw]).spawn(2))
    step = 1.0 / np.sqrt(YEAR_HOURS)
    btc = noise.normal(0.0, BTC_VOL * step, HOURS)
    common = noise.normal(0.0, COMMON_VOL * step, HOURS)
    own = noise.normal(0.0, step, (HOURS, COINS)) * OWN_VOL * np.linspace(*OWN_SPREAD, COINS)
    width = COINS if who == "each" else 1
    run = (np.arange(HOURS)[:, None] + plant.integers(0, run_days * 24, width)) // (run_days * 24)
    direction = plant.choice((-1.0, 1.0), (int(run.max()) + 1, width))
    if who == "down":
        direction = -np.ones_like(direction)
    planted = drift / YEAR_HOURS * np.take_along_axis(direction, run, axis=0)
    btc = btc + btc_drift / YEAR_HOURS
    moves = np.column_stack([beta * btc[:, None] + common[:, None] + own + planted, btc])
    level = np.vstack([np.zeros((1, COINS + 1)), np.cumsum(moves, axis=0)])
    opens, closes = 100.0 * np.exp(level[:-1]), 100.0 * np.exp(level[1:])
    shape = (HOURS, COINS + 1)
    cost10 = np.full(shape, COIN_COST10_BP)
    cost10[:, COINS] = BTC_COST10_BP
    return perp_list.Panel(
        hour0=HOUR0,
        contracts=NAMES,
        opened=np.full(COINS + 1, -2400, dtype=np.int64),
        closed=np.full(COINS + 1, perp_list.NEVER, dtype=np.int64),
        trade_open=opens,
        trade_close=closes,
        usd=np.full(shape, 5_000_000.0),
        mark_open=opens,
        mark_close=closes,
        cost=np.full(shape, 5.0),
        cost10=cost10,
        funding=np.zeros(shape),
    )


def one(job):
    """One draw of one cell, through `perp_book.simulate` with every decision probed and plan 00185's recipe for the lines."""
    cell, draw = job
    panel = world(draw, *CELLS[cell])
    btc = panel.contracts.index("PF_XBTUSD")
    at, inputs, rule = decisions(panel), inputs_of(panel), rule_of(btc)
    result = pb.simulate(panel, rule, inputs, at, probes=len(at))
    net = pb.daily(pb.net(result, fee=pb.FEE), panel.hour0)
    stressed = pb.daily(pb.net(result, fee=pb.FEE, stress=STRESS), panel.hour0)
    days = np.datetime64(panel.hour0 // 24, "D") + np.arange(len(net))
    market = perp_lines.market_days(pb.fills(panel)[:, btc], panel.hour0)
    first = perp_list.month_rows(panel)[0] // 24
    lines = perp_lines.read(net[first:], stressed[first:], days[first:], market[first:])
    total = net[first:].sum(axis=1)
    each = net[first:].sum(axis=0)  # the sums line 4 takes its largest from
    years = len(total) / 365.0
    weights = rule(inputs, at)
    sides = np.sign(weights[:, :COINS])
    kept = COINS * (at[-1] - at[0]) / 24 / max(int((sides[1:] != sides[:-1]).sum()), 1)
    charged = pb.FEE * result.traded + result.crossing
    return (
        lines.t >= perp_lines.T_MARK,
        lines.stressed > 0.0,
        lines.worst_year > 0.0,
        lines.without_best > 0.0,
        lines.without_market > 0.0,
        lines.ahead,
        lines.t,
        100 * lines.net / years,
        100 * total.std(ddof=1) * np.sqrt(365.0),
        result.traded.sum() / years,
        result.traded[:, btc].sum() / years,
        100 * charged.sum() / years,
        100 * charged[:, btc].sum() / years,
        np.abs(weights).sum(axis=1).mean(),
        np.abs(weights[:, btc]).mean(),
        np.abs(weights[:, btc]).max(),
        (weights[:, btc] < 0.0).mean(),
        kept,
        each.argmax() == btc,
        100 * each[btc] / years,
        100 * each[:COINS].sum() / years,
        lines.slope,
        100 * (lines.net - lines.without_market) / years,
    )


def main():
    draws = int(sys.argv[1]) if len(sys.argv) > 1 else DRAWS
    panel = world(0, *CELLS[0])
    at = decisions(panel)
    months = np.array(perp_list.month_rows(panel))
    day0 = np.datetime64(HOUR0 // 24, "D")
    weekly = np.arange(months[0], HOURS - 1, STEP)
    wait = weekly[np.searchsorted(weekly, months)] - months  # hours from a month start to the first weekly decision at or after it
    second = weekly[np.searchsorted(weekly, months[1])]
    window_days, held_days = (HOURS - months[0]) // 24, (HOURS - second) // 24
    coin_bp, btc_bp = 1e4 * pb.FEE + COIN_COST10_BP, 1e4 * pb.FEE + BTC_COST10_BP
    above = sum(float(np.abs(np.r_[np.full(n, 1.0 / n), -1.0]).sum()) > pb.GROSS for n in range(9, 40))
    print("hours", HOURS, "| weekly decisions", len(weekly), "first", day0 + weekly[0] // 24, "last", day0 + weekly[-1] // 24,
          "| each a multiple of 24:", bool((weekly % 24 == 0).all()), "| weekdays:", sorted({int((HOUR0 // 24 + row // 24 + 3) % 7) for row in weekly}), "(Monday 0)")
    print("decisions on this made-up panel, where no list is short:", len(at), "| the same rows as the weekly ones:", bool(np.array_equal(at, weekly)))
    print("month starts", len(months), "| on the weekly grid:", int((wait == 0).sum()), "in", [str((day0 + row // 24).astype("datetime64[M]")) for row in months[wait == 0]])
    print("hours from a month start to the first weekly decision at or after it: least", int(wait.min()), "most", int(wait.max()),
          "| from 2023-11's:", int(wait[0]), "| from 2023-12's:", int(wait[1]))
    print("decisions with no close 720 hours behind:", int((weekly - 1 - LOOKBACK < 0).sum()), "| the oldest row the first decision reads:", int(weekly[0] - 1 - LOOKBACK))
    print("days of the window", window_days, "| days from the first weekly decision of 2023-12,", day0 + second // 24, ":", held_days)
    print("Sharpe at which t is %.1f: over the window %.4f, over the days from that decision %.4f" % (
        perp_lines.T_MARK, perp_lines.T_MARK / np.sqrt(window_days / 365.0), perp_lines.T_MARK / np.sqrt(held_days / 365.0)))
    print("largest gross a row can ask: 2.00, 1.00 in coins and 1.00 in PF_XBTUSD | of the 31 rows with 9 to 39 coins all long, np.abs(row).sum() is above %.1f in %d" % (pb.GROSS, above))
    print("a coin's weight with 9, 25 and 39 coins: %.4f %.4f %.4f" % (1 / 9, 1 / 25, 1 / 39))
    print("a side costs %.2f bp in a coin and %.2f in PF_XBTUSD, %.2f and %.2f under the stress" % (coin_bp, btc_bp, STRESS * coin_bp, STRESS * btc_bp))
    print("made-up world:", COINS, "coins and PF_XBTUSD on every list;", draws, "draws a cell; seed", SEED)
    print("ASSUMED volatility a year: BTC %.2f, the move coins share against BTC %.2f, a coin's own %.2f to %.2f" % (
        BTC_VOL, COMMON_VOL, OWN_VOL * OWN_SPREAD[0], OWN_VOL * OWN_SPREAD[1]))
    jobs = [(cell, draw) for cell in range(len(CELLS)) for draw in range(draws)]
    with Pool() as pool:
        rows = np.array(pool.map(one, jobs, chunksize=4), dtype=float).reshape(len(CELLS), draws, -1)
    head = "drift days who  BTC's beta"
    print("\nper cell: a coin's drift against BTC a year, the days a direction lasts, whose direction, BTC's own drift a year, the multiple of BTC's move a coin carries")
    print("\nthe lines: the share of draws passing each line and all five; then means over draws")
    print(head + " | line1 line2 line3 line4 line5   all |      t | net %/yr vol %/yr | BTC best | line 4 of line 1 |  slope | BTC's part %/yr | PF_XBTUSD's net %/yr coins'")
    for spec, cell in zip(CELLS, rows, strict=True):
        mean, passed = cell.mean(axis=0), cell[:, 0] > 0
        print("%5.2f %4d %-4s %5.2f %4.1f | %5.3f %5.3f %5.3f %5.3f %5.3f %5.3f | %6.2f | %8.2f %8.2f | %8.3f | %9d of %3d | %6.3f | %15.2f | %20.2f %6.2f" % (
            *spec, *mean[:6], mean[6], mean[7], mean[8], mean[18], int(cell[passed, 3].sum()), int(passed.sum()), mean[21], mean[22], mean[19], mean[20]))
    print("\nthe book: means over draws")
    print(head + " | traded x/yr PF_XBTUSD's | cost %/yr stressed PF_XBTUSD's | gross | PF_XBTUSD's weight: mean size, largest, share short | days on a side")
    for spec, cell in zip(CELLS, rows, strict=True):
        mean = cell.mean(axis=0)
        print("%5.2f %4d %-4s %5.2f %4.1f | %11.2f %11.2f | %9.2f %8.2f %11.2f | %5.3f | %30.3f %8.3f %12.3f | %14.1f" % (
            *spec, mean[9], mean[10], mean[11], STRESS * mean[11], mean[12], mean[13], mean[14], cell[:, 15].max(), mean[16], mean[17]))
    print("\nstandard error of a share over %d draws: at most %.3f" % (draws, 0.5 / np.sqrt(draws)))


if __name__ == "__main__":
    main()
```
## The third try's rule on made-up series
`m2_basis_c.py`, sha256 `bf423f427aa9ddeec5d7310c06547ab151f70a33abf58ee6ca81d3246cd60431`, behind items 2 to 4 of the measured basis of `docs/specs/00189-m2-third-try-design.md`, its D7 and its "What the try costs in odds"; item 1 of that basis is the `# B` block of the counts above, read as that spec says. It is this page's fifth script. It was run on 2026-12-31 at code `5ee1a1abe9cb5c8dff64b1311aa7d83d0989f3ee` from the branch's worktree, which is where it stood, as `uv run python .tmp/m2c/author/m2_basis_c.py run 1 2 3 4`, then `… run 5 6 7 8`, then `… run 9 10 11 12`, then `… report`, each plain and blocking, the first begun at 00:18:37Z and the twelfth cell's file written by 00:35:58Z, a cell taking 85 to 87 seconds; that directory is disposable and this page is the kept copy. Every pool is `Pool(4)`, one at a time. `run` writes one file of numbers a cell and prints the sha256 of the numbers, and `report` prints each again at the head of its output. `… run 4 tag=again`, begun at 00:36:05Z, wrote cell 4 a second time: the sha256 of its numbers is the one below, and the two files are equal byte for byte, sha256 `3fdc1bb4a8b1fd3dd86886f29ef062ec018dd09e6beb5feddc88e76dc1b3c84b`. `report` was run twice and printed the output below byte for byte both times, sha256 `d9fccbfe789c6f1af39e7aad5313b8bb796c5c8d3cb451944f74326ba3dcc9be`, with nothing on stderr.
It opens no data set. It builds the second try's script's made-up panel, `world` copied from that script unchanged with its seed, its 25 coins, its two cost levels and its ASSUMED volatilities, and on each draw runs four rules through `perp_book.simulate` with every decision probed, each read through `perp_lines.read` by plan 00185's recipe. `third` is spec 00189's rule, typed here. `first` is `m2_sign`'s rule on `m2_sign`'s decisions and inputs, and `second` is `m2_hedge`'s on its own, all imported. `control` is the second try's rule with its lookback at 1,440 hours and no band, typed here, and held on every draw to give `m2_hedge.rule`'s weights to the bit when its lookback is 720. Imported, not typed again: the simulator, its fee and its gross limit, the lines and their mark, the list, the calendar's two ends. Typed, each named in the script: the third rule's five settings; the control's lookback; the stress of 1.5; the twelve cells, cells 10 to 12 with the second try's script's ASSUMED drift of BTC of 0.8 a year either way and its ASSUMED multiple of 1.5; 200 draws a cell.
Draw d of every cell is `world(d, …)`, seeded from the draw alone as the second try's script seeds it, so a draw's walks are the same in every cell and are that script's. Cells 1, 2, 3, 4, 7, 8, 10, 11 and 12 have the five settings of a cell of the second try's script's tables and are that cell's prices; cells 5, 6 and 9 are not in those tables. The 200 draws are draws 0 to 199 of that script's 400, so `second`'s figures here are not that table's, which are over 400. `first` runs here at the second try's script's 6.90 bp for a coin where the first try's script charges 6.96, so its figures are not the first table's either.
The band's forms were measured on cells 1 to 9 before spec 00189 was written, by scripts kept in scratch outside the tree (that spec's "The measured basis", item 4). A scratch check that was not kept compared this script's stored rows with that measurement's, draw for draw over the 200 of each of the nine cells: `third` with its hedged, flat-at-zero form, which is this rule but for a fewest of 11 that never binds on 26 contracts; `first` and `second` with its two tried rules; `control` with its control at 1,440 hours. In the net, the stressed net, the t, the volatility, what was traded, the cost, the gross, the share of decisions that hold nothing, the mean days on a side, the count of runs, and lines 1, 4, 5 and all five — for the control in the net, the t, what was traded, the gross and all five — the largest absolute gap was 0. The figures of the days after a turn were not compared: that measurement counted the 852 days from 2023-12-01 and this script counts the 847 from 2023-12-06.
Its output, whole:
```
cell  1  drift 0.00  days  90  who each  BTC's  0.00  beta 1.0 | sha256 of its numbers 3434206893d571829b915554426e6931e7556ce8fff9d67e4604e29b03662c2d
cell  2  drift 1.00  days  90  who each  BTC's  0.00  beta 1.0 | sha256 of its numbers 15ce5846e1e76d5e0b857be89f9a8ee9ae6ce55a8c5b5a5d8e80912c90b6c48e
cell  3  drift 1.20  days  90  who each  BTC's  0.00  beta 1.0 | sha256 of its numbers 2bdf57050dc6c82dda25297566332247391d78aff7bae572378ed1f6f43b1052
cell  4  drift 1.20  days  90  who all   BTC's  0.00  beta 1.0 | sha256 of its numbers b974c1342ae0f454cf6ca7360261c309289bb2d6856532e2ccabdaef30f4a5ae
cell  5  drift 1.20  days  45  who each  BTC's  0.00  beta 1.0 | sha256 of its numbers 2de3a19584635dcbbf893ead331d884324a8a9a2df5be3f3c13e4de8d1562b02
cell  6  drift 1.20  days 180  who each  BTC's  0.00  beta 1.0 | sha256 of its numbers 2679d363bb46d6913854dc821eafcc25368a48ba1f35c7842de83c5ed1d4fff6
cell  7  drift 1.20  days  45  who all   BTC's  0.00  beta 1.0 | sha256 of its numbers 23d23180c789e7f5af260de3ded1518c02ac7ccf31cc588fc5500290d73a4c18
cell  8  drift 1.20  days 180  who all   BTC's  0.00  beta 1.0 | sha256 of its numbers 6afc0a8fe23ea0d749e34059b5c4076315b208555a4a5be046f06a2e5d13f221
cell  9  drift 1.20  days  90  who down  BTC's  0.00  beta 1.0 | sha256 of its numbers c1ce827a1bc0ee89764c1aeac5370bb8e2b41b32d23fa9f718ae5a77243adbcc
cell 10  drift 1.20  days  90  who down  BTC's  0.80  beta 1.0 | sha256 of its numbers 5040e91607082ce5874db4f58778f33d8dc0314c4d14a33100371d379735f422
cell 11  drift 1.20  days  90  who down  BTC's -0.80  beta 1.0 | sha256 of its numbers dd6f714de1f2e49a2eb850eadc4c3e731a723dd24d5991cd56832fbcb06d086b
cell 12  drift 0.00  days  90  who each  BTC's  0.80  beta 1.5 | sha256 of its numbers 5eb97435772d2c79c8fd59db4f5b93a57c4d7f6c91df0be9400ca7818d3ca417

hours 21936 | weekly rows 126 first 2023-11-01 last 2026-03-25 | each a multiple of 24: True
decisions on this made-up panel, where no list is short: 126 | the same rows as the weekly ones: True
weekly rows with no close 1344 hours behind the newest it reads: 4, the last on 2023-11-22 | the first with one: row 1440, 2023-11-29, which reads rows 95 to 1439
closes a measure reads: 57 of a coin and 57 of PF_XBTUSD, 24 hours apart | moves its deviation is taken over: 56
the first weekly row of 2023-12: 2023-12-06 | weekly rows with a measure at or before it: 2 | days of the window 882 | days from that row: 847
Sharpe at which t is 2.0: over the window 1.2866, over the days from that row 1.3129
largest gross a row can ask: 2.00, 1.00 in coins and 1.00 in PF_XBTUSD, every counted coin on one side | of the 31 rows with 9 to 39 coins all long, np.abs(row).sum() is above 2.0 in 0
a coin's weight with 9, 25 and 39 counted coins: 0.1111 0.0400 0.0256
a side costs 11.90 bp in a coin and 5.28 in PF_XBTUSD, 17.85 and 7.92 under the stress
made-up world: 25 coins and PF_XBTUSD on every list; 200 draws a cell, draws 0 to 199; seed 20261229
ASSUMED volatility a year: BTC 0.50, the move coins share against BTC 0.30, a coin's own 0.36 to 1.20
rules: third, this spec's; first, m2_sign's; second, m2_hedge's; control, the second's at a lookback of 1440 hours, no band
decisions a draw, every one probed (probes=len(at)): {'third': [126], 'first': [116], 'second': [126], 'control': [126]}

the lines: the share of draws passing each line and all five; then means over draws
cell rule    | line1 line2 line3 line4 line5   all |      t | net %/yr stressed vol %/yr | BTC best | line 4 of line 1 |  slope | BTC's part %/yr | PF_XBTUSD's net %/yr coins'
   1 third   | 0.025 0.395 0.205 0.230 0.455 0.025 |  -0.08 |    -0.57    -1.23    15.14 |    0.255 |         5 of   5 | -0.000 |           -0.04 |                -1.60   1.03
   1 first   | 0.025 0.365 0.210 0.225 0.405 0.025 |  -0.19 |    -1.84    -3.21    15.71 |    0.000 |         5 of   5 | -0.000 |           -0.01 |                 0.00  -1.84
   1 second  | 0.005 0.305 0.155 0.190 0.365 0.005 |  -0.34 |    -4.23    -6.22    19.98 |    0.295 |         1 of   1 |  0.000 |           -0.03 |                -1.08  -3.16
   1 control | 0.015 0.410 0.230 0.235 0.435 0.015 |  -0.12 |    -1.41    -2.87    19.53 |    0.280 |         3 of   3 |  0.000 |           -0.03 |                -1.60   0.19
   2 third   | 0.455 0.950 0.760 0.850 0.955 0.435 |   1.85 |    18.23    17.57    15.19 |    0.250 |        91 of  91 |  0.002 |            0.00 |                -1.26  19.48
   2 first   | 0.530 0.960 0.785 0.920 0.970 0.520 |   2.04 |    21.24    19.94    16.06 |    0.000 |       106 of 106 |  0.003 |            0.07 |                 0.00  21.24
   2 second  | 0.345 0.910 0.700 0.790 0.910 0.330 |   1.51 |    19.45    17.55    19.74 |    0.270 |        69 of  69 |  0.003 |            0.01 |                -1.29  20.73
   2 control | 0.410 0.945 0.730 0.855 0.955 0.395 |   1.74 |    21.44    20.08    19.08 |    0.205 |        82 of  82 |  0.003 |            0.04 |                -1.40  22.84
   3 third   | 0.750 0.995 0.910 0.975 0.995 0.725 |   2.67 |    26.42    25.76    15.23 |    0.230 |       150 of 150 |  0.003 |            0.02 |                -1.26  27.68
   3 first   | 0.815 0.990 0.920 0.990 0.995 0.790 |   2.95 |    31.04    29.77    16.18 |    0.000 |       163 of 163 |  0.004 |            0.07 |                 0.00  31.04
   3 second  | 0.590 0.970 0.860 0.910 0.985 0.580 |   2.28 |    29.15    27.29    19.60 |    0.265 |       118 of 118 |  0.005 |            0.02 |                -1.28  30.43
   3 control | 0.705 0.990 0.900 0.955 0.995 0.680 |   2.57 |    31.43    30.10    18.93 |    0.195 |       141 of 141 |  0.004 |            0.05 |                -1.25  32.68
   4 third   | 0.535 0.975 0.780 0.885 0.975 0.510 |   2.25 |    29.47    28.79    18.99 |    0.310 |       107 of 107 |  0.003 |            0.03 |                -2.05  31.51
   4 first   | 0.020 0.355 0.200 0.225 0.400 0.015 |  -0.23 |    -2.01    -3.14    13.60 |    0.000 |         4 of   4 | -0.000 |           -0.00 |                 0.00  -2.01
   4 second  | 0.520 0.950 0.790 0.890 0.965 0.490 |   2.07 |    30.64    28.77    21.98 |    0.310 |       104 of 104 |  0.004 |            0.06 |                -1.72  32.36
   4 control | 0.565 0.960 0.795 0.880 0.970 0.525 |   2.19 |    33.89    32.55    22.69 |    0.325 |       113 of 113 |  0.003 |            0.08 |                -1.98  35.87
   5 third   | 0.180 0.840 0.585 0.670 0.875 0.175 |   1.07 |    10.74    10.07    15.26 |    0.235 |        36 of  36 |  0.000 |           -0.02 |                -1.48  12.22
   5 first   | 0.320 0.900 0.715 0.785 0.910 0.310 |   1.47 |    15.35    14.04    16.10 |    0.000 |        64 of  64 |  0.001 |            0.01 |                 0.00  15.35
   5 second  | 0.350 0.925 0.745 0.805 0.940 0.325 |   1.59 |    20.35    18.46    19.69 |    0.265 |        69 of  70 |  0.004 |           -0.01 |                -1.23  21.58
   5 control | 0.200 0.885 0.625 0.745 0.910 0.190 |   1.25 |    15.67    14.30    19.14 |    0.210 |        40 of  40 |  0.001 |           -0.02 |                -1.63  17.30
   6 third   | 0.945 1.000 0.980 1.000 1.000 0.930 |   3.75 |    37.15    36.51    15.28 |    0.190 |       189 of 189 |  0.003 |            0.00 |                -0.79  37.95
   6 first   | 0.950 1.000 0.980 1.000 1.000 0.945 |   3.88 |    40.86    39.61    16.24 |    0.000 |       190 of 190 |  0.004 |            0.03 |                 0.00  40.86
   6 second  | 0.730 0.995 0.910 0.970 1.000 0.720 |   2.60 |    33.01    31.16    19.57 |    0.275 |       146 of 146 |  0.004 |            0.03 |                -1.05  34.06
   6 control | 0.900 0.995 0.955 0.990 0.995 0.885 |   3.36 |    41.24    39.94    18.96 |    0.180 |       180 of 180 |  0.005 |            0.03 |                -1.10  42.34
   7 third   | 0.210 0.770 0.425 0.570 0.785 0.185 |   0.91 |    11.70    11.00    17.85 |    0.310 |        42 of  42 |  0.002 |            0.00 |                -1.73  13.42
   7 first   | 0.010 0.345 0.180 0.220 0.415 0.010 |  -0.21 |    -1.91    -3.12    14.26 |    0.000 |         2 of   2 | -0.000 |           -0.03 |                 0.00  -1.91
   7 second  | 0.345 0.860 0.675 0.760 0.880 0.310 |   1.42 |    20.81    18.91    21.61 |    0.250 |        68 of  69 |  0.004 |            0.04 |                -2.24  23.05
   7 control | 0.210 0.775 0.490 0.615 0.815 0.190 |   1.00 |    15.23    13.84    21.73 |    0.280 |        42 of  42 |  0.002 |            0.00 |                -2.83  18.06
   8 third   | 0.805 0.990 0.870 0.960 0.995 0.745 |   3.10 |    40.97    40.32    19.49 |    0.325 |       160 of 161 |  0.005 |            0.06 |                -1.85  42.83
   8 first   | 0.025 0.345 0.165 0.210 0.400 0.025 |  -0.20 |    -1.70    -2.78    13.29 |    0.000 |         5 of   5 | -0.000 |           -0.01 |                 0.00  -1.70
   8 second  | 0.585 0.970 0.775 0.910 0.975 0.555 |   2.35 |    34.91    33.06    22.03 |    0.290 |       116 of 117 |  0.005 |            0.05 |                -1.56  36.47
   8 control | 0.755 0.985 0.855 0.955 0.985 0.700 |   2.92 |    45.20    43.90    22.95 |    0.320 |       151 of 151 |  0.005 |            0.09 |                -2.16  47.36
   9 third   | 0.745 0.990 0.880 0.910 0.990 0.710 |   2.74 |    35.12    34.49    19.47 |    0.465 |       148 of 149 |  0.003 |           -0.03 |                 4.63  30.49
   9 first   | 0.040 0.435 0.235 0.305 0.495 0.035 |   0.00 |     0.06    -0.95    12.83 |    0.000 |         8 of   8 | -0.000 |           -0.03 |                 0.00   0.06
   9 second  | 0.440 0.915 0.685 0.820 0.920 0.385 |   1.77 |    25.15    23.32    21.73 |    0.455 |        86 of  88 |  0.003 |            0.01 |                 4.14  21.01
   9 control | 0.640 0.960 0.760 0.890 0.970 0.585 |   2.38 |    35.62    34.35    22.78 |    0.475 |       126 of 128 |  0.003 |           -0.03 |                 4.92  30.70
  10 third   | 0.750 0.990 0.880 0.415 0.990 0.375 |   2.75 |    35.67    35.04    19.64 |    0.975 |        76 of 150 |  0.004 |            0.26 |                38.24  -2.57
  10 first   | 0.040 0.435 0.235 0.295 0.485 0.035 |   0.00 |     0.08    -0.94    12.96 |    0.000 |         8 of   8 | -0.000 |           -0.05 |                 0.00   0.08
  10 second  | 0.445 0.915 0.685 0.360 0.930 0.230 |   1.77 |    25.57    23.73    21.92 |    0.935 |        49 of  89 |  0.003 |            0.27 |                31.59  -6.02
  10 control | 0.640 0.960 0.760 0.405 0.965 0.335 |   2.39 |    36.20    34.91    22.98 |    0.980 |        72 of 128 |  0.003 |            0.25 |                40.67  -4.47
  11 third   | 0.745 0.990 0.880 0.955 0.990 0.710 |   2.73 |    34.56    33.93    19.30 |    0.020 |       149 of 149 |  0.003 |           -0.30 |               -28.48  63.04
  11 first   | 0.040 0.435 0.230 0.280 0.490 0.035 |   0.00 |     0.04    -0.96    12.71 |    0.000 |         8 of   8 | -0.000 |           -0.01 |                 0.00   0.04
  11 second  | 0.430 0.915 0.685 0.875 0.920 0.390 |   1.76 |    24.72    22.90    21.54 |    0.040 |        86 of  86 |  0.003 |           -0.23 |               -22.90  47.62
  11 control | 0.640 0.960 0.760 0.940 0.975 0.590 |   2.37 |    35.05    33.78    22.59 |    0.020 |       128 of 128 |  0.003 |           -0.29 |               -30.28  65.33
  12 third   | 0.170 0.760 0.450 0.625 0.615 0.155 |   0.91 |    12.77    12.07    19.47 |    0.090 |        34 of  34 |  0.076 |            8.15 |               -14.77  27.54
  12 first   | 0.020 0.380 0.220 0.165 0.420 0.020 |  -0.22 |    -2.06    -3.42    15.08 |    0.000 |         4 of   4 |  0.000 |            0.02 |                 0.00  -2.06
  12 second  | 0.085 0.575 0.380 0.460 0.485 0.075 |   0.34 |     6.17     4.09    24.38 |    0.140 |        17 of  17 |  0.060 |            6.40 |               -11.53  17.70
  12 control | 0.150 0.705 0.450 0.595 0.580 0.140 |   0.75 |    12.91    11.38    24.20 |    0.110 |        30 of  30 |  0.081 |            8.75 |               -15.95  28.86

the book: means over draws
cell rule    | traded x/yr PF_XBTUSD's | cost %/yr stressed | gross | PF_XBTUSD's weight: mean size, largest, share short | holds nothing | coins with a side
   1 third   |       13.29        4.14 |      1.31     1.96 | 0.786 |                          0.232    0.960        0.455 |         0.032 |            0.555
   1 first   |       22.98        0.00 |      2.73     4.10 | 0.846 |                          0.000    0.000        0.000 |         0.035 |            0.965
   1 second  |       40.00       11.80 |      3.98     5.97 | 1.300 |                          0.300    1.000        0.501 |         0.000 |            1.000
   1 control |       29.34        8.65 |      2.92     4.38 | 1.248 |                          0.288    1.000        0.480 |         0.040 |            0.960
   2 third   |       13.29        3.99 |      1.32     1.98 | 0.819 |                          0.219    0.920        0.456 |         0.032 |            0.599
   2 first   |       21.82        0.00 |      2.60     3.90 | 0.878 |                          0.000    0.000        0.000 |         0.035 |            0.965
   2 second  |       38.16       11.22 |      3.80     5.70 | 1.284 |                          0.284    1.000        0.500 |         0.000 |            1.000
   2 control |       27.30        7.91 |      2.73     4.09 | 1.224 |                          0.263    1.000        0.476 |         0.040 |            0.960
   3 third   |       13.26        3.93 |      1.32     1.98 | 0.830 |                          0.214    0.920        0.455 |         0.032 |            0.617
   3 first   |       21.37        0.00 |      2.54     3.81 | 0.889 |                          0.000    0.000        0.000 |         0.035 |            0.965
   3 second  |       37.32       10.90 |      3.72     5.58 | 1.278 |                          0.278    1.000        0.501 |         0.000 |            1.000
   3 control |       26.61        7.67 |      2.66     3.99 | 1.214 |                          0.254    1.000        0.476 |         0.040 |            0.960
   4 third   |       13.90        4.61 |      1.35     2.02 | 1.007 |                          0.389    1.000        0.482 |         0.032 |            0.618
   4 first   |       18.85        0.00 |      2.24     3.36 | 0.656 |                          0.000    0.000        0.000 |         0.044 |            0.956
   4 second  |       37.60       11.26 |      3.73     5.59 | 1.400 |                          0.400    1.000        0.510 |         0.000 |            1.000
   4 control |       27.12        8.24 |      2.68     4.02 | 1.399 |                          0.439    1.000        0.488 |         0.040 |            0.960
   5 third   |       13.61        4.06 |      1.35     2.03 | 0.817 |                          0.219    0.920        0.460 |         0.032 |            0.598
   5 first   |       21.97        0.00 |      2.61     3.92 | 0.878 |                          0.000    0.000        0.000 |         0.035 |            0.965
   5 second  |       37.84       11.03 |      3.77     5.66 | 1.280 |                          0.280    1.000        0.498 |         0.000 |            1.000
   5 control |       27.60        7.99 |      2.76     4.13 | 1.223 |                          0.262    1.000        0.478 |         0.040 |            0.960
   6 third   |       12.86        3.78 |      1.28     1.92 | 0.838 |                          0.213    0.960        0.453 |         0.032 |            0.625
   6 first   |       20.91        0.00 |      2.49     3.73 | 0.892 |                          0.000    0.000        0.000 |         0.035 |            0.965
   6 second  |       37.02       10.84 |      3.69     5.53 | 1.276 |                          0.276    1.000        0.501 |         0.000 |            1.000
   6 control |       25.97        7.46 |      2.60     3.89 | 1.210 |                          0.250    1.000        0.477 |         0.040 |            0.960
   7 third   |       14.39        4.84 |      1.39     2.09 | 0.938 |                          0.338    1.000        0.481 |         0.032 |            0.600
   7 first   |       20.40        0.00 |      2.43     3.64 | 0.715 |                          0.000    0.000        0.000 |         0.041 |            0.959
   7 second  |       38.44       11.68 |      3.80     5.70 | 1.381 |                          0.381    1.000        0.505 |         0.000 |            1.000
   7 control |       28.23        8.61 |      2.79     4.18 | 1.352 |                          0.391    1.000        0.489 |         0.040 |            0.960
   8 third   |       13.35        4.31 |      1.30     1.95 | 1.044 |                          0.415    1.000        0.484 |         0.032 |            0.629
   8 first   |       18.03        0.00 |      2.15     3.22 | 0.631 |                          0.000    0.000        0.000 |         0.045 |            0.955
   8 second  |       37.15       11.05 |      3.69     5.54 | 1.404 |                          0.404    1.000        0.508 |         0.000 |            1.000
   8 control |       26.27        7.84 |      2.61     3.91 | 1.418 |                          0.458    1.000        0.491 |         0.040 |            0.960
   9 third   |       12.85        4.05 |      1.26     1.89 | 1.067 |                          0.432    1.000        0.051 |         0.032 |            0.635
   9 first   |       16.88        0.00 |      2.01     3.01 | 0.613 |                          0.000    0.000        0.000 |         0.044 |            0.956
   9 second  |       36.81       10.97 |      3.65     5.48 | 1.407 |                          0.407    1.000        0.162 |         0.000 |            1.000
   9 control |       25.76        7.75 |      2.55     3.83 | 1.432 |                          0.472    1.000        0.079 |         0.040 |            0.960
  10 third   |       12.93        4.10 |      1.27     1.90 | 1.067 |                          0.432    1.000        0.051 |         0.032 |            0.635
  10 first   |       17.03        0.00 |      2.03     3.04 | 0.613 |                          0.000    0.000        0.000 |         0.044 |            0.956
  10 second  |       37.06       11.06 |      3.68     5.52 | 1.407 |                          0.407    1.000        0.162 |         0.000 |            1.000
  10 control |       25.94        7.82 |      2.57     3.85 | 1.432 |                          0.472    1.000        0.079 |         0.040 |            0.960
  11 third   |       12.84        4.04 |      1.26     1.89 | 1.067 |                          0.432    1.000        0.051 |         0.032 |            0.635
  11 first   |       16.74        0.00 |      1.99     2.99 | 0.613 |                          0.000    0.000        0.000 |         0.044 |            0.956
  11 second  |       36.63       10.90 |      3.64     5.46 | 1.407 |                          0.407    1.000        0.162 |         0.000 |            1.000
  11 control |       25.67        7.70 |      2.55     3.82 | 1.432 |                          0.472    1.000        0.079 |         0.040 |            0.960
  12 third   |       14.29        4.56 |      1.40     2.10 | 0.861 |                          0.295    1.000        0.630 |         0.032 |            0.566
  12 first   |       22.90        0.00 |      2.73     4.09 | 0.759 |                          0.000    0.000        0.000 |         0.039 |            0.961
  12 second  |       42.30       13.22 |      4.16     6.24 | 1.363 |                          0.363    1.000        0.610 |         0.000 |            1.000
  12 control |       30.94        9.46 |      3.06     4.58 | 1.317 |                          0.357    1.000        0.628 |         0.040 |            0.960

how long a coin keeps a side: per draw over its runs, then means over draws
cell rule    | days on a side: mean  median  longest | runs over 28 days  over 56 days  over 91 days | runs a draw | side changes a coin a year
   1 third   |                 63.9    54.4    266.9 |             0.775         0.408         0.184 |       191.7 |                       6.09
   1 first   |                 45.3    27.1    309.3 |             0.497         0.314         0.141 |       471.3 |                       7.92
   1 second  |                 30.7    23.8    195.2 |             0.378         0.129         0.034 |       719.5 |                      11.59
   1 control |                 43.6    24.5    303.3 |             0.441         0.283         0.124 |       486.7 |                       8.12
   2 third   |                 70.4    56.8    309.3 |             0.798         0.460         0.230 |       188.1 |                       5.95
   2 first   |                 49.7    29.2    351.3 |             0.515         0.340         0.169 |       429.8 |                       7.21
   2 second  |                 32.6    24.6    223.2 |             0.388         0.149         0.049 |       678.0 |                      10.90
   2 control |                 47.9    26.3    345.8 |             0.458         0.309         0.152 |       443.9 |                       7.41
   3 third   |                 73.3    57.9    328.9 |             0.807         0.480         0.249 |       185.9 |                       5.87
   3 first   |                 51.5    30.0    365.5 |             0.520         0.351         0.181 |       414.6 |                       6.96
   3 second  |                 33.4    24.8    232.2 |             0.394         0.158         0.054 |       660.9 |                      10.61
   3 control |                 49.6    27.0    359.3 |             0.465         0.320         0.162 |       428.8 |                       7.15
   4 third   |                 74.4    59.3    307.8 |             0.808         0.489         0.255 |       184.0 |                       5.81
   4 first   |                 49.7    29.7    325.3 |             0.519         0.338         0.168 |       426.8 |                       7.48
   4 second  |                 33.6    24.9    231.9 |             0.393         0.160         0.056 |       657.8 |                      10.56
   4 control |                 49.9    27.3    342.2 |             0.464         0.321         0.165 |       426.6 |                       7.12
   5 third   |                 67.5    56.1    291.8 |             0.793         0.440         0.206 |       195.8 |                       6.20
   5 first   |                 49.3    30.8    326.3 |             0.528         0.345         0.163 |       433.0 |                       7.26
   5 second  |                 32.8    26.2    210.9 |             0.401         0.151         0.045 |       673.6 |                      10.82
   5 control |                 47.2    27.9    326.8 |             0.469         0.311         0.143 |       450.3 |                       7.51
   6 third   |                 78.3    59.5    364.8 |             0.805         0.492         0.280 |       176.4 |                       5.56
   6 first   |                 53.2    28.9    403.5 |             0.512         0.343         0.185 |       401.3 |                       6.73
   6 second  |                 33.8    24.2    255.6 |             0.391         0.159         0.059 |       653.1 |                      10.48
   6 control |                 51.2    26.3    395.5 |             0.458         0.314         0.169 |       414.8 |                       6.92
   7 third   |                 67.8    56.3    288.7 |             0.795         0.441         0.209 |       195.7 |                       6.20
   7 first   |                 48.1    30.3    307.9 |             0.525         0.335         0.153 |       442.7 |                       7.62
   7 second  |                 32.9    25.8    210.0 |             0.402         0.152         0.046 |       671.4 |                      10.79
   7 control |                 47.3    27.6    314.8 |             0.469         0.311         0.144 |       450.3 |                       7.51
   8 third   |                 80.1    60.5    362.1 |             0.807         0.503         0.287 |       174.0 |                       5.48
   8 first   |                 51.3    28.8    367.6 |             0.510         0.333         0.175 |       413.7 |                       7.27
   8 second  |                 34.0    24.0    254.4 |             0.390         0.159         0.061 |       650.2 |                      10.43
   8 control |                 51.8    26.1    391.9 |             0.454         0.312         0.171 |       411.9 |                       6.87
   9 third   |                 84.6    60.2    444.3 |             0.800         0.496         0.298 |       166.5 |                       5.23
   9 first   |                 52.5    27.6    450.4 |             0.502         0.322         0.171 |       404.1 |                       7.10
   9 second  |                 34.0    23.4    278.6 |             0.382         0.159         0.062 |       649.5 |                      10.42
   9 control |                 52.6    24.6    485.5 |             0.440         0.299         0.165 |       405.2 |                       6.76
  10 third   |                 84.6    60.2    444.3 |             0.800         0.496         0.298 |       166.5 |                       5.23
  10 first   |                 52.5    27.6    450.4 |             0.502         0.322         0.171 |       404.1 |                       7.10
  10 second  |                 34.0    23.4    278.6 |             0.382         0.159         0.062 |       649.5 |                      10.42
  10 control |                 52.6    24.6    485.5 |             0.440         0.299         0.165 |       405.2 |                       6.76
  11 third   |                 84.6    60.2    444.3 |             0.800         0.496         0.298 |       166.5 |                       5.23
  11 first   |                 52.5    27.6    450.4 |             0.502         0.322         0.171 |       404.1 |                       7.10
  11 second  |                 34.0    23.4    278.6 |             0.382         0.159         0.062 |       649.5 |                      10.42
  11 control |                 52.6    24.6    485.5 |             0.440         0.299         0.165 |       405.2 |                       6.76
  12 third   |                 66.2    55.2    291.8 |             0.780         0.419         0.197 |       189.3 |                       6.02
  12 first   |                 45.3    26.6    324.1 |             0.493         0.308         0.139 |       470.4 |                       8.05
  12 second  |                 31.0    23.6    205.9 |             0.377         0.130         0.037 |       712.7 |                      11.47
  12 control |                 44.5    24.3    333.4 |             0.439         0.284         0.128 |       478.3 |                       7.98

how full the book is from a cold start: the share of the 25 coins with a side at a rule's 1st, 2nd, 5th and 9th decision with every close behind it; means over draws
cell rule    |   1st   2nd   5th   9th | all decisions
   1 third   | 0.312 0.404 0.530 0.583 |         0.555
   1 first   | 1.000 1.000 1.000 1.000 |         0.965
   1 second  | 1.000 1.000 1.000 1.000 |         1.000
   1 control | 1.000 1.000 1.000 1.000 |         0.960
   2 third   | 0.357 0.452 0.573 0.615 |         0.599
   2 first   | 1.000 1.000 1.000 1.000 |         0.965
   2 second  | 1.000 1.000 1.000 1.000 |         1.000
   2 control | 1.000 1.000 1.000 1.000 |         0.960
   3 third   | 0.379 0.472 0.596 0.633 |         0.617
   3 first   | 1.000 1.000 1.000 1.000 |         0.965
   3 second  | 1.000 1.000 1.000 1.000 |         1.000
   3 control | 1.000 1.000 1.000 1.000 |         0.960
   4 third   | 0.379 0.475 0.601 0.641 |         0.618
   4 first   | 0.990 1.000 1.000 0.995 |         0.956
   4 second  | 1.000 1.000 1.000 1.000 |         1.000
   4 control | 1.000 1.000 1.000 1.000 |         0.960
   5 third   | 0.356 0.452 0.578 0.614 |         0.598
   5 first   | 1.000 1.000 1.000 1.000 |         0.965
   5 second  | 1.000 1.000 1.000 1.000 |         1.000
   5 control | 1.000 1.000 1.000 1.000 |         0.960
   6 third   | 0.393 0.489 0.603 0.650 |         0.625
   6 first   | 1.000 1.000 1.000 1.000 |         0.965
   6 second  | 1.000 1.000 1.000 1.000 |         1.000
   6 control | 1.000 1.000 1.000 1.000 |         0.960
   7 third   | 0.363 0.465 0.590 0.627 |         0.600
   7 first   | 0.990 1.000 0.995 1.000 |         0.959
   7 second  | 1.000 1.000 1.000 1.000 |         1.000
   7 control | 1.000 1.000 1.000 1.000 |         0.960
   8 third   | 0.388 0.483 0.609 0.656 |         0.629
   8 first   | 0.985 1.000 0.995 0.995 |         0.955
   8 second  | 1.000 1.000 1.000 1.000 |         1.000
   8 control | 1.000 1.000 1.000 1.000 |         0.960
   9 third   | 0.398 0.496 0.615 0.654 |         0.635
   9 first   | 0.995 1.000 1.000 1.000 |         0.956
   9 second  | 1.000 1.000 1.000 1.000 |         1.000
   9 control | 1.000 1.000 1.000 1.000 |         0.960
  10 third   | 0.398 0.496 0.615 0.654 |         0.635
  10 first   | 0.995 1.000 1.000 1.000 |         0.956
  10 second  | 1.000 1.000 1.000 1.000 |         1.000
  10 control | 1.000 1.000 1.000 1.000 |         0.960
  11 third   | 0.398 0.496 0.615 0.654 |         0.635
  11 first   | 0.995 1.000 1.000 1.000 |         0.956
  11 second  | 1.000 1.000 1.000 1.000 |         1.000
  11 control | 1.000 1.000 1.000 1.000 |         0.960
  12 third   | 0.315 0.411 0.552 0.585 |         0.566
  12 first   | 0.995 0.995 1.000 0.995 |         0.961
  12 second  | 1.000 1.000 1.000 1.000 |         1.000
  12 control | 1.000 1.000 1.000 1.000 |         0.960

the window's net over a cell's draws: the third rule's correlation with each other rule's
cell |  first second control
   1 |  0.446  0.457  0.759
   2 |  0.531  0.467  0.787
   3 |  0.603  0.493  0.810
   4 |  0.268  0.651  0.902
   5 |  0.463  0.394  0.729
   6 |  0.611  0.440  0.848
   7 |  0.241  0.649  0.884
   8 |  0.143  0.774  0.934
   9 |  0.249  0.690  0.924
  10 |  0.249  0.690  0.924
  11 |  0.249  0.690  0.924
  12 |  0.207  0.658  0.885

paired by draw, one rule less another: mean difference (its standard error)
cell pair               |    all five share |        net %/yr |                t
   1 third   - first    | +0.000 (0.014) |   +1.27 ( 0.73) |  +0.11 (0.07)
   1 third   - second   | +0.020 (0.010) |   +3.66 ( 0.84) |  +0.27 (0.07)
   1 third   - control  | +0.010 (0.010) |   +0.84 ( 0.55) |  +0.05 (0.05)
   1 control - second   | +0.010 (0.010) |   +2.82 ( 0.84) |  +0.22 (0.07)
   2 third   - first    | -0.085 (0.037) |   -3.01 ( 0.76) |  -0.19 (0.07)
   2 third   - second   | +0.105 (0.043) |   -1.22 ( 0.88) |  +0.34 (0.08)
   2 third   - control  | +0.040 (0.037) |   -3.22 ( 0.56) |  +0.11 (0.05)
   2 control - second   | +0.065 (0.040) |   +2.00 ( 0.85) |  +0.23 (0.07)
   3 third   - first    | -0.065 (0.037) |   -4.62 ( 0.71) |  -0.28 (0.06)
   3 third   - second   | +0.145 (0.041) |   -2.73 ( 0.89) |  +0.39 (0.08)
   3 third   - control  | +0.045 (0.030) |   -5.02 ( 0.55) |  +0.10 (0.05)
   3 control - second   | +0.100 (0.038) |   +2.28 ( 0.85) |  +0.28 (0.07)
   4 third   - first    | +0.495 (0.035) |  +31.48 ( 1.17) |  +2.48 (0.09)
   4 third   - second   | +0.020 (0.038) |   -1.17 ( 1.02) |  +0.17 (0.07)
   4 third   - control  | -0.015 (0.032) |   -4.42 ( 0.59) |  +0.06 (0.04)
   4 control - second   | +0.035 (0.038) |   +3.25 ( 0.98) |  +0.12 (0.07)
   5 third   - first    | -0.135 (0.031) |   -4.61 ( 0.79) |  -0.40 (0.08)
   5 third   - second   | -0.150 (0.039) |   -9.61 ( 0.90) |  -0.52 (0.08)
   5 third   - control  | -0.015 (0.028) |   -4.93 ( 0.58) |  -0.18 (0.05)
   5 control - second   | -0.135 (0.038) |   -4.68 ( 0.85) |  -0.33 (0.07)
   6 third   - first    | -0.015 (0.021) |   -3.71 ( 0.70) |  -0.13 (0.07)
   6 third   - second   | +0.210 (0.034) |   +4.14 ( 0.93) |  +1.15 (0.09)
   6 third   - control  | +0.045 (0.019) |   -4.09 ( 0.50) |  +0.38 (0.05)
   6 control - second   | +0.165 (0.033) |   +8.23 ( 0.89) |  +0.77 (0.07)
   7 third   - first    | +0.175 (0.029) |  +13.61 ( 1.11) |  +1.12 (0.10)
   7 third   - second   | -0.125 (0.035) |   -9.12 ( 0.94) |  -0.51 (0.07)
   7 third   - control  | -0.005 (0.022) |   -3.53 ( 0.58) |  -0.09 (0.04)
   7 control - second   | -0.120 (0.032) |   -5.58 ( 0.90) |  -0.42 (0.06)
   8 third   - first    | +0.720 (0.033) |  +42.68 ( 1.41) |  +3.30 (0.11)
   8 third   - second   | +0.190 (0.035) |   +6.07 ( 0.91) |  +0.75 (0.07)
   8 third   - control  | +0.045 (0.027) |   -4.23 ( 0.55) |  +0.18 (0.04)
   8 control - second   | +0.145 (0.033) |  +10.29 ( 0.93) |  +0.57 (0.06)
   9 third   - first    | +0.675 (0.034) |  +35.06 ( 1.15) |  +2.74 (0.09)
   9 third   - second   | +0.325 (0.037) |   +9.97 ( 0.90) |  +0.98 (0.07)
   9 third   - control  | +0.125 (0.028) |   -0.50 ( 0.48) |  +0.36 (0.04)
   9 control - second   | +0.200 (0.038) |  +10.48 ( 0.90) |  +0.62 (0.06)
  10 third   - first    | +0.340 (0.035) |  +35.60 ( 1.17) |  +2.75 (0.09)
  10 third   - second   | +0.145 (0.035) |  +10.11 ( 0.91) |  +0.98 (0.07)
  10 third   - control  | +0.040 (0.023) |   -0.52 ( 0.49) |  +0.36 (0.04)
  10 control - second   | +0.105 (0.038) |  +10.63 ( 0.91) |  +0.62 (0.06)
  11 third   - first    | +0.675 (0.034) |  +34.52 ( 1.13) |  +2.73 (0.09)
  11 third   - second   | +0.320 (0.037) |   +9.84 ( 0.88) |  +0.98 (0.07)
  11 third   - control  | +0.120 (0.028) |   -0.49 ( 0.48) |  +0.36 (0.04)
  11 control - second   | +0.200 (0.038) |  +10.33 ( 0.89) |  +0.62 (0.06)
  12 third   - first    | +0.135 (0.025) |  +14.83 ( 1.23) |  +1.13 (0.10)
  12 third   - second   | +0.080 (0.029) |   +6.60 ( 1.07) |  +0.57 (0.07)
  12 third   - control  | +0.015 (0.021) |   -0.14 ( 0.63) |  +0.16 (0.04)
  12 control - second   | +0.065 (0.026) |   +6.74 ( 1.03) |  +0.41 (0.06)

the days after a turn, cells where one direction holds for all coins and turns: mean daily net, % of the book a day (standard error over draws)
cell rule               | days 1 to 30     | days 31 to 60    | days 1 to 60     | not in the 30    | not in the 60
cell 4: turns a draw: mean 5.07, least 1, most 10, draws with none 0 | counted days a draw 847, in the 30 after a turn: mean 139.4, in the 60: 279.3
   4 third              | -0.1083 (0.0063) | +0.0077 (0.0056) | -0.0502 (0.0040) | +0.1213 (0.0037) | +0.1493 (0.0044)
   4 first              | -0.0088 (0.0051) | -0.0105 (0.0047) | -0.0097 (0.0036) | -0.0053 (0.0019) | -0.0040 (0.0020)
   4 second             | -0.0408 (0.0064) | +0.1056 (0.0083) | +0.0325 (0.0053) | +0.1104 (0.0041) | +0.1115 (0.0045)
   4 control            | -0.1011 (0.0070) | +0.0413 (0.0073) | -0.0297 (0.0049) | +0.1356 (0.0044) | +0.1589 (0.0052)
   4 third   - first    | -0.0996 (0.0064) | +0.0182 (0.0055) | -0.0406 (0.0040) | +0.1266 (0.0038) | +0.1533 (0.0045)
   4 third   - second   | -0.0675 (0.0072) | -0.0979 (0.0074) | -0.0828 (0.0052) | +0.0110 (0.0029) | +0.0378 (0.0030)
   4 third   - control  | -0.0073 (0.0041) | -0.0336 (0.0042) | -0.0205 (0.0029) | -0.0143 (0.0018) | -0.0095 (0.0019)
   4 control - second   | -0.0603 (0.0065) | -0.0643 (0.0065) | -0.0623 (0.0048) | +0.0253 (0.0028) | +0.0474 (0.0031)
cell 7: turns a draw: mean 10.08, least 5, most 17, draws with none 0 | counted days a draw 847, in the 30 after a turn: mean 279.6, in the 60: 490.9
   7 third              | -0.0789 (0.0048) | +0.0116 (0.0051) | -0.0399 (0.0033) | +0.0882 (0.0042) | +0.1336 (0.0056)
   7 first              | -0.0050 (0.0033) | -0.0087 (0.0043) | -0.0066 (0.0027) | -0.0059 (0.0022) | -0.0043 (0.0026)
   7 second             | -0.0369 (0.0048) | +0.1034 (0.0063) | +0.0235 (0.0037) | +0.1045 (0.0044) | +0.1051 (0.0055)
   7 control            | -0.0857 (0.0053) | +0.0408 (0.0063) | -0.0312 (0.0039) | +0.1071 (0.0047) | +0.1464 (0.0064)
   7 third   - first    | -0.0739 (0.0047) | +0.0204 (0.0047) | -0.0333 (0.0033) | +0.0941 (0.0043) | +0.1379 (0.0058)
   7 third   - second   | -0.0419 (0.0052) | -0.0918 (0.0056) | -0.0634 (0.0039) | -0.0163 (0.0032) | +0.0285 (0.0037)
   7 third   - control  | +0.0068 (0.0029) | -0.0292 (0.0037) | -0.0087 (0.0023) | -0.0189 (0.0020) | -0.0128 (0.0024)
   7 control - second   | -0.0488 (0.0048) | -0.0626 (0.0054) | -0.0547 (0.0036) | +0.0026 (0.0030) | +0.0413 (0.0040)
cell 8: turns a draw: mean 2.48, least 0, most 5, draws with none 8 | counted days a draw 847, in the 30 after a turn: mean 68.5, in the 60: 137.9
   8 third              | -0.1003 (0.0083) | +0.0114 (0.0087) | -0.0441 (0.0059) | +0.1354 (0.0040) | +0.1475 (0.0044)
   8 first              | +0.0025 (0.0062) | -0.0018 (0.0066) | +0.0003 (0.0046) | -0.0056 (0.0018) | -0.0060 (0.0018)
   8 second             | -0.0398 (0.0091) | +0.1223 (0.0115) | +0.0418 (0.0075) | +0.1094 (0.0040) | +0.1081 (0.0043)
   8 control            | -0.0868 (0.0089) | +0.0592 (0.0104) | -0.0133 (0.0071) | +0.1479 (0.0046) | +0.1566 (0.0050)
   8 third   - first    | -0.1028 (0.0085) | +0.0132 (0.0083) | -0.0444 (0.0056) | +0.1410 (0.0042) | +0.1535 (0.0046)
   8 third   - second   | -0.0605 (0.0110) | -0.1109 (0.0103) | -0.0859 (0.0075) | +0.0260 (0.0025) | +0.0394 (0.0025)
   8 third   - control  | -0.0136 (0.0058) | -0.0478 (0.0054) | -0.0308 (0.0040) | -0.0125 (0.0016) | -0.0091 (0.0017)
   8 control - second   | -0.0470 (0.0099) | -0.0631 (0.0095) | -0.0551 (0.0066) | +0.0385 (0.0026) | +0.0485 (0.0027)

standard error of a share over 200 draws: at most 0.035
```
The twelve lines at its head name the cells: a coin's drift against BTC in log return a year; the days its direction lasts before it is drawn afresh; whether each coin has a direction of its own, all coins share one, or the direction is down for all coins over the whole window, where the days move no price; BTC's own drift a year; and how many times BTC's hourly move a coin carries. Of the nine lines after them, all but the second hold for the real panel as for the made-up one: the weekly rows; the four of them with no close 1,344 hours behind the newest a measure reads, and the first that has one; what a measure reads; the first weekly row of 2023-12, the weekly rows with a measure at or before it and the days from it; the Sharpe the lines' mark asks; the largest gross; a coin's weight; the cost of a side at the stated levels. The second says that no list of the made-up panel is short. The seventh's three figures of the gross are typed in its print line and not computed, and its count is of rows laid N + 1 cells wide, as the second try's script's.
The lines: per cell and rule, the share of draws in which each of spec 00185 D7's five lines held, and all five; means over the draws of the t of line 1, the net, the net under the stress and the book's volatility, in % of the book a year; the share of draws in which `PF_XBTUSD`'s own summed net was the largest of all contracts', the sum line 4 takes out; of the draws that passed line 1, how many passed line 4; the mean slope of line 5 and what line 5 takes out, the total less `without_market`; and the means of `PF_XBTUSD`'s own net and of the coins' together. `first` holds no `PF_XBTUSD`, whose column is then nought and the largest only where every coin's is below it.
The book: what was traded in times the book a year and `PF_XBTUSD`'s part of it; the fee and crossing cost in % of the book a year and the same under the stress; the mean over a rule's decisions of the gross it asked; `PF_XBTUSD`'s weight, its mean size over all decisions, its largest size over every decision of every draw, and the share of decisions at which it is below 0, the book then long coins; the share of a rule's decisions at which every weight it asked is 0.0, the decisions with too little history behind them among them, 4 of 126 for `third`, 4 of 116 for `first`, 5 of 126 for `control` and none for `second`; and the share of coin-decisions at which the coin's asked weight is not 0.0.
How long a coin keeps a side: a run is one side of a coin's asked weight, long or short, from the decision that takes it to the first later decision at which the coin's side differs, or to the panel's last row. Per draw, the mean, the median and the longest of its runs in days, the shares of its runs longer than 28, 56 and 91 days and their count; then the mean of each over draws. A side change is any difference of a coin's side between two decisions that follow each other, to or from no side included. The second script's "days on a side" is another figure, the coins times the days from the first decision to the last over the count of side changes, and the two are not compared.
How full the book is: the share of the 25 coins whose asked weight is not 0.0 at a rule's first, second, fifth and ninth decision with every close it reads behind it, which for `third` are 2023-11-29, 2023-12-06, 2023-12-27 and 2024-01-24. The correlations are over a cell's 200 draws, of `third`'s net over the window with each other rule's on the same draw. A paired figure is the mean over draws of one rule's figure less another's on the same draw, with the standard error of that mean.
The days after a turn, for cells 4, 7 and 8: a turn is a row at which the direction all coins share differs from the row before's, so a direction drawn afresh and drawn the same is no turn. Days 1 to 30 are the UTC day that holds the turn's row and the 29 after it, the stretches of a draw's turns joined; days 31 to 60 are the days in the 60 that are not in the 30. The days counted are the 847 from 2023-12-06, the day of the latest of the four rules' first decisions with every close behind it, the control's. A figure is all draws' net on the days of one kind over the count of such days, in % of the book a day; its standard error is the ratio's over draws, each draw's residual its net less the rate times its count of days; a difference of two rules is taken on the same days. A draw's turns all fall at one hour of the day, and the book books a row's move at the next row, so the first of the 30 days holds hours before the turn. In cell 7 a direction is drawn afresh every 45 days, so a stretch of 60 days runs past the next boundary and holds days after a second turn wherever the direction turned again.
What the made-up world leaves out: funding is nought; the same 26 contracts are on every month's list, where the real list runs from 8 to 40; no position cap cuts a weight; the cost is one level for a coin and one for `PF_XBTUSD` in every hour; no contract is removed, no list is short, `PF_XBTUSD` is on every list and no close is missing, so the rule's path for each is not run here and a measure is undefined at the four first weekly rows alone. The planted pattern is a drift of one size that reverses in one hour at the end of a run of fixed length. The rule's settings are one point: no second lookback, band or grid was computed. The rules do not ask the same gross, and every net and every daily figure is a share of the book and not of the gross. The shares rank sizes and shapes of a planted pattern, and four rules, against each other under the assumed volatilities, drift and multiple, and say nothing of the real window.
The script:
```python
"""Family M2's third rule on made-up series alone, beside the first try's rule, the second try's, and a control that is the
second try's rule at a lookback of 1,440 hours with no band, all four on the same draws: how often the five lines read AHEAD
on walks with no pattern and on walks with a planted one, what each book trades and is charged, the size of its BTC position,
how long a coin keeps a side, and what the days after a turn of the planted direction cost. It opens no data set: every
price is drawn here from a fixed seed, on the real calendar's hours. Nothing here is a trial.

The simulator, its fee, the lines, and the first and second tries' rules, decisions and inputs are imported. `world` is
copied unchanged from the second try's script on `docs/reference/derivations/m2-basis.md`, with that script's seed, assumed
volatilities, two cost levels and reading of the lines, so that a cell here whose five settings are a cell of that page's
tables is that cell's prices. The third rule and the control are typed here. Every pool is `Pool(4)`.

    uv run python m2_basis_c.py run <cell> [<cell> ...] [draws=<count>] [tag=<name>]
    uv run python m2_basis_c.py report [draws=<count>] [tag=<name>]

`run` writes one file a cell beside this script, `cell-<cell>.npy`, or `cell-<cell>-<tag>.npy` with a tag, and prints the
sha256 of its numbers; `report` prints the tables from the twelve cells' files. A count of draws other than `DRAWS` takes a
tag, and is a trial of the script and no figure."""

import hashlib
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from cli.alpha import m2_hedge, m2_sign, perp_lines, perp_list
from cli.alpha import perp_book as pb
from cli.derivatives import perp_panel

SEED, DRAWS = 20261229, 200  # the page's two scripts' seed: a draw's walks are theirs
STEP, DAY, SAMPLES, BAND, FEWEST = 168, 24, 57, 1.0, 10  # the third rule's settings
CONTROL_LOOKBACK = 1440  # the control's one setting that is not the second try's: the first try's lookback
COINS = 25  # the second script's count of coins
COIN_COST10_BP, BTC_COST10_BP = 6.90, 0.28  # the second script's two cost levels
BTC_VOL, COMMON_VOL, OWN_VOL = 0.50, 0.30, 0.60  # ASSUMED, a year: BTC; the move every coin shares against BTC; a coin's own
OWN_SPREAD = (0.6, 2.0)  # ASSUMED: a coin's own volatility is OWN_VOL times a factor spaced evenly over this range
STRESS = 1.5  # spec 00185 D4, as plan 00185's recipe for the lines passes it
# A cell: the planted drift of a coin against BTC in log return a year; the days it keeps its direction; whose direction it is,
# every coin's own ("each"), one all coins share ("all"), or down for all coins over the whole window ("down", where the
# days move no price); BTC's own drift in log return a year, ASSUMED; the multiple of BTC's hourly move a coin carries,
# ASSUMED. Cells 1 to 9 are the nine the band's forms were measured on before this spec; 10 to 12 are three of the page's
# second table, where BTC has a drift of its own.
CELLS = {
    1: (0.0, 90, "each", 0.0, 1.0),
    2: (1.0, 90, "each", 0.0, 1.0),
    3: (1.2, 90, "each", 0.0, 1.0),
    4: (1.2, 90, "all", 0.0, 1.0),
    5: (1.2, 45, "each", 0.0, 1.0),
    6: (1.2, 180, "each", 0.0, 1.0),
    7: (1.2, 45, "all", 0.0, 1.0),
    8: (1.2, 180, "all", 0.0, 1.0),
    9: (1.2, 90, "down", 0.0, 1.0),
    10: (1.2, 90, "down", 0.8, 1.0),
    11: (1.2, 90, "down", -0.8, 1.0),
    12: (0.0, 90, "each", 0.8, 1.5),
}
RULES = ("third", "first", "second", "control")
PAIRS = (("third", "first"), ("third", "second"), ("third", "control"), ("control", "second"))
FILLING = (1, 2, 5, 9)  # counted from a rule's first decision with every close behind it: where the report says how full the book is
FIELDS = (
    "line1", "line2", "line3", "line4", "line5", "all5", "t", "net", "stressed", "vol", "traded", "traded_btc", "cost",
    "gross", "btc_size", "btc_largest", "btc_short", "empty", "btc_best", "btc_net", "coins_net", "slope", "market_part",
    "side_share", "run_days", "run_median", "run_longest", "over28", "over56", "over91", "runs", "changes", "decisions", "turns",
    "sided_1", "sided_2", "sided_5", "sided_9",
    "in30_net", "in30_days", "in60_net", "in60_days", "out30_net", "out30_days", "out60_net", "out60_days",
)  # fmt: skip
F = {name: index for index, name in enumerate(FIELDS)}
YEAR_HOURS = 8760
NAMES = (*(f"PF_C{k:02d}USD" for k in range(COINS)), "PF_XBTUSD")  # in name order, BTC the last column
HOUR0 = int(perp_panel.START.timestamp()) // 3600
HOURS = int((perp_panel.END - perp_panel.START).total_seconds()) // 3600
HERE = Path(__file__).resolve().parent


def world(draw, drift, run_days, who, btc_drift, beta):
    """A made-up panel on the real calendar: BTC a walk with a drift of `btc_drift` a year, every coin `beta` times BTC's
    move plus a move all coins share, its own, and a drift of `drift` a year whose direction is drawn afresh every
    `run_days` days, for each coin apart or for all at once, or is down throughout. No funding, every contract on every
    month's list, no cap near a weight, every hour's cost of a 10,000 USD order `COIN_COST10_BP`, BTC's `BTC_COST10_BP`.
    The walks of a draw are the same in every cell, and with no BTC drift and a `beta` of 1 the prices are the first try's
    script's. Changed from it: BTC's drift, `beta`, the direction "down" and BTC's own cost."""
    noise, plant = (np.random.default_rng(seed) for seed in np.random.SeedSequence([SEED, draw]).spawn(2))
    step = 1.0 / np.sqrt(YEAR_HOURS)
    btc = noise.normal(0.0, BTC_VOL * step, HOURS)
    common = noise.normal(0.0, COMMON_VOL * step, HOURS)
    own = noise.normal(0.0, step, (HOURS, COINS)) * OWN_VOL * np.linspace(*OWN_SPREAD, COINS)
    width = COINS if who == "each" else 1
    run = (np.arange(HOURS)[:, None] + plant.integers(0, run_days * 24, width)) // (run_days * 24)
    direction = plant.choice((-1.0, 1.0), (int(run.max()) + 1, width))
    if who == "down":
        direction = -np.ones_like(direction)
    planted = drift / YEAR_HOURS * np.take_along_axis(direction, run, axis=0)
    btc = btc + btc_drift / YEAR_HOURS
    moves = np.column_stack([beta * btc[:, None] + common[:, None] + own + planted, btc])
    level = np.vstack([np.zeros((1, COINS + 1)), np.cumsum(moves, axis=0)])
    opens, closes = 100.0 * np.exp(level[:-1]), 100.0 * np.exp(level[1:])
    shape = (HOURS, COINS + 1)
    cost10 = np.full(shape, COIN_COST10_BP)
    cost10[:, COINS] = BTC_COST10_BP
    return perp_list.Panel(
        hour0=HOUR0,
        contracts=NAMES,
        opened=np.full(COINS + 1, -2400, dtype=np.int64),
        closed=np.full(COINS + 1, perp_list.NEVER, dtype=np.int64),
        trade_open=opens,
        trade_close=closes,
        usd=np.full(shape, 5_000_000.0),
        mark_open=opens,
        mark_close=closes,
        cost=np.full(shape, 5.0),
        cost10=cost10,
        funding=np.zeros(shape),
    )


def turn_rows(draw, run_days, who):
    """The rows at which the direction all coins share differs from the row before's, from the planting generator's two
    calls in `world`'s order on `world`'s seed; none where each coin has its own or the direction is down throughout. A
    direction drawn afresh and drawn the same is no turn."""
    if who != "all":
        return np.zeros(0, dtype=np.int64)
    _, plant = (np.random.default_rng(seed) for seed in np.random.SeedSequence([SEED, draw]).spawn(2))
    run = (np.arange(HOURS)[:, None] + plant.integers(0, run_days * 24, 1)) // (run_days * 24)
    direction = np.take_along_axis(plant.choice((-1.0, 1.0), (int(run.max()) + 1, 1)), run, axis=0)[:, 0]
    return np.flatnonzero(direction[1:] != direction[:-1]) + 1


def weekly_rows(first, hours):
    """The weekly rows: `first`, the first month start's row, and every `STEP` hours after it before the last row."""
    return np.arange(first, hours - 1, STEP, dtype=np.int64)


def measure(close, rows, btc):
    """Per weekly row `a` of `rows` and contract, z and whether it is defined: `q_k` the log close at row `a - 1 - 24 k` less
    BTC's, k = 0..56; `d_j = q_(j-1) - q_j`; `s` their sample standard deviation; `z = (q_0 - q_56) / (s sqrt(56))`."""
    read = (rows - 1)[:, None] - DAY * np.arange(SAMPLES)  # (weekly rows, 57): row a - 1 - 24 k
    px = close[np.maximum(read, 0)]  # (weekly rows, 57, contracts)
    with np.errstate(all="ignore"):
        there = (np.isfinite(px) & (px > 0.0)).all(axis=1)
        q = np.log(px) - np.log(px[:, :, [btc]])
        d = q[:, :-1] - q[:, 1:]
        s = d.std(axis=1, ddof=1)
        z = (q[:, 0] - q[:, -1]) / (s * np.sqrt(SAMPLES - 1))
        defined = (read[:, -1] >= 0)[:, None] & there & there[:, [btc]] & (s > 0.0)
    return z, defined


def states(z, defined):
    """Per weekly row and contract, S after the row: 0 before the first, the rows taken in order. z undefined: 0. z above
    the band: +1. Below minus the band: -1. Otherwise a long with z below 0 or a short with z above 0 goes to 0, and any
    other keeps what it had."""
    out = np.zeros(z.shape)
    state = np.zeros(z.shape[1])
    with np.errstate(invalid="ignore"):
        for index in range(len(z)):
            zi = z[index]
            flat = ((state > 0.0) & (zi < 0.0)) | ((state < 0.0) & (zi > 0.0))
            state = np.where(zi > BAND, 1.0, np.where(zi < -BAND, -1.0, np.where(flat, 0.0, state)))
            state = np.where(defined[index], state, 0.0)
            out[index] = state
    return out


def third(btc, first):
    """The third rule as a `perp_book.Rule`, BTC at column `btc`, the weekly rows from row `first`. The state is computed
    over the whole weekly grid from the closes inside every call, whatever rows `at` holds, and nothing is kept between
    calls; a decision takes the state after the last weekly row at or before its own."""

    def weights(given, at):
        close, listed, standing = given["close"], given["listed"], given["standing"]
        weekly = weekly_rows(first, len(close))
        state = states(*measure(close, weekly, btc))
        index = np.searchsorted(weekly, at, side="right") - 1
        s = np.where((index >= 0)[:, None], state[np.maximum(index, 0)], 0.0)
        last = at - 1
        on, up = listed[last], standing[last]
        counted = on & up
        counted[:, btc] = False
        n = counted.sum(axis=1)
        stands = (on.sum(axis=1) >= FEWEST) & on[:, btc] & up[:, btc] & (n > 0)
        side = np.where(counted & stands[:, None], s, 0.0)
        over = np.where(n > 0, n, 1)
        out = side / over[:, None]
        out[:, btc] = ((side < 0.0).sum(axis=1) - (side > 0.0).sum(axis=1)) / over  # minus the coins' sum, one quotient of counts
        return out

    return weights


def hedged_sign(btc, lookback):
    """The second try's rule with its lookback an argument: a coin's side is the sign of its move against BTC over
    `lookback` hours, its weight the side over the count of the coins that have one, BTC's the count of the short coins
    less the count of the long over the same count. At 720 hours it is `m2_hedge.rule`, which `one` holds it to."""

    def weights(given, at):
        close, listed, standing = given["close"], given["listed"], given["standing"]
        last = at - 1
        new, old = close[last], close[np.maximum(last - lookback, 0)]
        with np.errstate(all="ignore"):
            there = (last - lookback >= 0)[:, None] & np.isfinite(new) & (new > 0.0) & np.isfinite(old) & (old > 0.0)
            move = np.log(new / old)
            against = move - move[:, [btc]]
        on, up = listed[last], standing[last]
        stands = (on.sum(axis=1) >= FEWEST) & on[:, btc] & up[:, btc] & there[:, btc]
        sided = stands[:, None] & on & up & there
        sided[:, btc] = False
        side = np.where(sided & (against > 0.0), 1.0, 0.0) - np.where(sided & (against < 0.0), 1.0, 0.0)
        n = sided.sum(axis=1)
        over = np.where(n > 0, n, 1)
        out = side / over[:, None]
        out[:, btc] = ((side < 0.0).sum(axis=1) - (side > 0.0).sum(axis=1)) / over
        return out

    return weights


def side_runs(sides, at, end):
    """The days of every run of one side of a coin's asked weight, long or short, over all coins: a run starts at the
    decision that takes the side and ends at the first later decision at which the coin's side differs, or at row `end`,
    where the book is closed."""
    rows = np.r_[at, end]
    days = []
    for column in sides.T:
        change = np.flatnonzero(np.r_[True, column[1:] != column[:-1]])
        stop = np.r_[change[1:], len(column)]
        days.extend((rows[stop[k]] - rows[change[k]]) / 24.0 for k in range(len(change)) if column[change[k]] != 0.0)
    return np.array(days)


def one(job):
    """One draw of one cell: the four rules through `perp_book.simulate` with every decision probed and plan 00185's
    recipe for the lines, a row of `FIELDS` a rule."""
    cell, draw = job
    drift, run_days, who, btc_drift, beta = CELLS[cell]
    panel = world(draw, drift, run_days, who, btc_drift, beta)
    btc = panel.contracts.index("PF_XBTUSD")
    first_row = perp_list.month_rows(panel)[0]
    first = first_row // 24
    days = np.datetime64(panel.hour0 // 24, "D") + np.arange(HOURS // 24)
    market = perp_lines.market_days(pb.fills(panel)[:, btc], panel.hour0)
    given = {"first": m2_sign.inputs(panel), "second": m2_hedge.inputs(panel)}
    weekly = m2_hedge.decisions(panel)
    if not np.array_equal(weekly, weekly_rows(first_row, HOURS)):
        raise AssertionError(f"the second try's decisions are not the weekly rows on this panel: cell {cell} draw {draw}")
    if not np.array_equal(hedged_sign(btc, m2_hedge.LOOKBACK)(given["second"], weekly), m2_hedge.rule(btc)(given["second"], weekly)):
        raise AssertionError(f"at 720 hours the control is not m2_hedge.rule to the bit: cell {cell} draw {draw}")
    books = {
        "third": (weekly, given["second"], third(btc, first_row), DAY * (SAMPLES - 1)),
        "first": (m2_sign.decisions(panel), given["first"], m2_sign.rule(btc), m2_sign.LOOKBACK),
        "second": (weekly, given["second"], m2_hedge.rule(btc), m2_hedge.LOOKBACK),
        "control": (weekly, given["second"], hedged_sign(btc, CONTROL_LOOKBACK), CONTROL_LOOKBACK),
    }
    # The days the turn tables count: from the day of the latest of the four rules' first decisions with every close behind it.
    held0 = max(int(at[at - 1 - behind >= 0][0]) for at, _, _, behind in books.values()) // 24
    counted = np.arange(len(days)) >= held0
    turns = turn_rows(draw, run_days, who)
    within = {}
    for span in (30, 60):
        after = np.zeros(len(days), dtype=bool)
        for row in turns:
            after[row // 24 : row // 24 + span] = True  # the day that holds the turn's row and the span - 1 days after it
        within[span] = after
    out = np.zeros((len(RULES), len(FIELDS)))
    for index, name in enumerate(RULES):
        at, inputs, rule, behind = books[name]
        result = pb.simulate(panel, rule, inputs, at, probes=len(at))
        net = pb.daily(pb.net(result, fee=pb.FEE), panel.hour0)
        stressed = pb.daily(pb.net(result, fee=pb.FEE, stress=STRESS), panel.hour0)
        lines = perp_lines.read(net[first:], stressed[first:], days[first:], market[first:])
        total = net[first:].sum(axis=1)
        each = net[first:].sum(axis=0)  # the sums line 4 takes its largest from
        years = len(total) / 365.0
        weights = np.asarray(rule(inputs, at))
        sides = np.sign(weights[:, :COINS])
        runs = side_runs(sides, at, HOURS - 1)
        started = int(np.flatnonzero(at - 1 - behind >= 0)[0])  # the rule's first decision with every close behind it
        charged = pb.FEE * result.traded + result.crossing
        whole = net.sum(axis=1)
        row = {
            "line1": lines.t >= perp_lines.T_MARK,
            "line2": lines.stressed > 0.0,
            "line3": lines.worst_year > 0.0,
            "line4": lines.without_best > 0.0,
            "line5": lines.without_market > 0.0,
            "all5": lines.ahead,
            "t": lines.t,
            "net": 100 * lines.net / years,
            "stressed": 100 * lines.stressed / years,
            "vol": 100 * total.std(ddof=1) * np.sqrt(365.0),
            "traded": result.traded.sum() / years,
            "traded_btc": result.traded[:, btc].sum() / years,
            "cost": 100 * charged.sum() / years,
            "gross": np.abs(weights).sum(axis=1).mean(),
            "btc_size": np.abs(weights[:, btc]).mean(),
            "btc_largest": np.abs(weights[:, btc]).max(),
            "btc_short": (weights[:, btc] < 0.0).mean(),
            "empty": (~weights.any(axis=1)).mean(),
            "btc_best": each.argmax() == btc,
            "btc_net": 100 * each[btc] / years,
            "coins_net": 100 * each[:COINS].sum() / years,
            "slope": lines.slope,
            "market_part": 100 * (lines.net - lines.without_market) / years,
            "side_share": (sides != 0.0).mean(),
            "run_days": runs.mean(),
            "run_median": np.median(runs),
            "run_longest": runs.max(),
            "over28": (runs > 28.0).mean(),
            "over56": (runs > 56.0).mean(),
            "over91": (runs > 91.0).mean(),
            "runs": len(runs),
            "changes": (sides[1:] != sides[:-1]).sum() / COINS / ((at[-1] - at[0]) / YEAR_HOURS),
            "decisions": len(at),
            "turns": len(turns),
            **{f"sided_{k}": (sides[started + k - 1] != 0.0).mean() for k in FILLING},
            "in30_net": 100 * whole[within[30] & counted].sum(),
            "in30_days": (within[30] & counted).sum(),
            "in60_net": 100 * whole[within[60] & counted].sum(),
            "in60_days": (within[60] & counted).sum(),
            "out30_net": 100 * whole[~within[30] & counted].sum(),
            "out30_days": (~within[30] & counted).sum(),
            "out60_net": 100 * whole[~within[60] & counted].sum(),
            "out60_days": (~within[60] & counted).sum(),
        }
        out[index] = [float(row[field]) for field in FIELDS]
    return out


def run(args):
    options = dict(arg.split("=", 1) for arg in args if "=" in arg)
    cells = [int(arg) for arg in args if "=" not in arg]
    draws = int(options.get("draws", DRAWS))
    if set(options) - {"draws", "tag"} or not cells or set(cells) - set(CELLS) or (draws != DRAWS and "tag" not in options):
        raise SystemExit(__doc__)
    for cell in cells:
        began = time.monotonic()
        with Pool(4) as pool:
            rows = np.array(pool.map(one, [(cell, draw) for draw in range(draws)], chunksize=1))
        path = HERE / (f"cell-{cell}-{options['tag']}.npy" if "tag" in options else f"cell-{cell}.npy")
        np.save(path, rows)
        print("cell", cell, CELLS[cell], "| draws 0 to", draws - 1, "| sha256 of its numbers", hashlib.sha256(rows.tobytes()).hexdigest(),
              "| wrote", path.name, "| %.0f s" % (time.monotonic() - began))  # fmt: skip


def paired(a, b):
    """The mean of `a - b` over draws and its standard error."""
    d = a - b
    return d.mean(), d.std(ddof=1) / np.sqrt(len(d))


def daily_rate(net, count):
    """All draws' net on days of one kind over the count of such days, and its standard error over draws: the ratio's,
    each draw's residual `net - rate * count`."""
    rate = net.sum() / count.sum()
    n = len(net)
    return rate, np.sqrt(n / (n - 1) * ((net - rate * count) ** 2).sum()) / count.sum()


def head(draws):
    panel = world(0, *CELLS[1])
    months = np.array(perp_list.month_rows(panel))
    day0 = np.datetime64(HOUR0 // 24, "D")
    weekly = weekly_rows(months[0], HOURS)
    behind = DAY * (SAMPLES - 1)
    measured = weekly[weekly - 1 - behind >= 0]
    second = weekly[np.searchsorted(weekly, months[1])]
    window_days = (HOURS - months[0]) // 24
    coin_bp, btc_bp = 1e4 * pb.FEE + COIN_COST10_BP, 1e4 * pb.FEE + BTC_COST10_BP
    above = sum(float(np.abs(np.r_[np.full(n, 1.0 / n), -1.0]).sum()) > pb.GROSS for n in range(9, 40))
    print("hours", HOURS, "| weekly rows", len(weekly), "first", day0 + weekly[0] // 24, "last", day0 + weekly[-1] // 24,
          "| each a multiple of 24:", bool((weekly % 24 == 0).all()))  # fmt: skip
    print("decisions on this made-up panel, where no list is short:", len(m2_hedge.decisions(panel)),
          "| the same rows as the weekly ones:", bool(np.array_equal(m2_hedge.decisions(panel), weekly)))  # fmt: skip
    print("weekly rows with no close %d hours behind the newest it reads: %d, the last on %s | the first with one: row %d, %s, which reads rows %d to %d" % (
        behind, len(weekly) - len(measured), day0 + weekly[len(weekly) - len(measured) - 1] // 24, measured[0], day0 + measured[0] // 24,
        measured[0] - 1 - behind, measured[0] - 1))  # fmt: skip
    print("closes a measure reads: %d of a coin and %d of PF_XBTUSD, %d hours apart | moves its deviation is taken over: %d" % (
        SAMPLES, SAMPLES, DAY, SAMPLES - 1))  # fmt: skip
    print("the first weekly row of 2023-12:", day0 + second // 24, "| weekly rows with a measure at or before it:", int((measured <= second).sum()),
          "| days of the window", window_days, "| days from that row:", (HOURS - second) // 24)  # fmt: skip
    print("Sharpe at which t is %.1f: over the window %.4f, over the days from that row %.4f" % (
        perp_lines.T_MARK, perp_lines.T_MARK / np.sqrt(window_days / 365.0), perp_lines.T_MARK / np.sqrt((HOURS - second) // 24 / 365.0)))  # fmt: skip
    print("largest gross a row can ask: 2.00, 1.00 in coins and 1.00 in PF_XBTUSD, every counted coin on one side | of the 31 rows with 9 to 39 coins all long, np.abs(row).sum() is above %.1f in %d" % (pb.GROSS, above))
    print("a coin's weight with 9, 25 and 39 counted coins: %.4f %.4f %.4f" % (1 / 9, 1 / 25, 1 / 39))
    print("a side costs %.2f bp in a coin and %.2f in PF_XBTUSD, %.2f and %.2f under the stress" % (coin_bp, btc_bp, STRESS * coin_bp, STRESS * btc_bp))
    print("made-up world:", COINS, "coins and PF_XBTUSD on every list;", draws, "draws a cell, draws 0 to", str(draws - 1) + "; seed", SEED)
    print("ASSUMED volatility a year: BTC %.2f, the move coins share against BTC %.2f, a coin's own %.2f to %.2f" % (
        BTC_VOL, COMMON_VOL, OWN_VOL * OWN_SPREAD[0], OWN_VOL * OWN_SPREAD[1]))  # fmt: skip


def report(args):
    options = dict(arg.split("=", 1) for arg in args)
    draws = int(options.get("draws", DRAWS))
    if set(options) - {"draws", "tag"} or (draws != DRAWS and "tag" not in options):
        raise SystemExit(__doc__)
    data = {}
    for cell in CELLS:
        rows = np.load(HERE / (f"cell-{cell}-{options['tag']}.npy" if "tag" in options else f"cell-{cell}.npy"))
        if rows.shape != (draws, len(RULES), len(FIELDS)):
            raise SystemExit(f"cell {cell}'s file holds {rows.shape}, not {draws} draws of {len(RULES)} rules")
        data[cell] = {name: {field: rows[:, index, F[field]] for field in FIELDS} for index, name in enumerate(RULES)}
        print("cell %2d  drift %.2f  days %3d  who %-4s  BTC's %5.2f  beta %.1f | sha256 of its numbers %s" % (
            cell, *CELLS[cell], hashlib.sha256(rows.tobytes()).hexdigest()))  # fmt: skip
    print()
    head(draws)
    print("rules: third, this spec's; first, m2_sign's; second, m2_hedge's; control, the second's at a lookback of %d hours, no band" % CONTROL_LOOKBACK)
    print("decisions a draw, every one probed (probes=len(at)):", {name: sorted({int(x) for cell in CELLS for x in data[cell][name]["decisions"]}) for name in RULES})

    print("\nthe lines: the share of draws passing each line and all five; then means over draws")
    print("cell rule    | line1 line2 line3 line4 line5   all |      t | net %/yr stressed vol %/yr | BTC best | line 4 of line 1 |  slope | BTC's part %/yr | PF_XBTUSD's net %/yr coins'")
    for cell in CELLS:
        for name in RULES:
            x = data[cell][name]
            m = {field: x[field].mean() for field in FIELDS}
            passed = x["line1"] > 0
            print("%4d %-7s | %5.3f %5.3f %5.3f %5.3f %5.3f %5.3f | %6.2f | %8.2f %8.2f %8.2f | %8.3f | %9d of %3d | %6.3f | %15.2f | %20.2f %6.2f" % (
                cell, name, m["line1"], m["line2"], m["line3"], m["line4"], m["line5"], m["all5"], m["t"], m["net"], m["stressed"], m["vol"],
                m["btc_best"], int(x["line4"][passed].sum()), int(passed.sum()), m["slope"], m["market_part"], m["btc_net"], m["coins_net"]))  # fmt: skip

    print("\nthe book: means over draws")
    print("cell rule    | traded x/yr PF_XBTUSD's | cost %/yr stressed | gross | PF_XBTUSD's weight: mean size, largest, share short | holds nothing | coins with a side")
    for cell in CELLS:
        for name in RULES:
            x = data[cell][name]
            m = {field: x[field].mean() for field in FIELDS}
            print("%4d %-7s | %11.2f %11.2f | %9.2f %8.2f | %5.3f | %30.3f %8.3f %12.3f | %13.3f | %16.3f" % (
                cell, name, m["traded"], m["traded_btc"], m["cost"], STRESS * m["cost"], m["gross"], m["btc_size"], x["btc_largest"].max(),
                m["btc_short"], m["empty"], m["side_share"]))  # fmt: skip

    print("\nhow long a coin keeps a side: per draw over its runs, then means over draws")
    print("cell rule    | days on a side: mean  median  longest | runs over 28 days  over 56 days  over 91 days | runs a draw | side changes a coin a year")
    for cell in CELLS:
        for name in RULES:
            m = {field: data[cell][name][field].mean() for field in FIELDS}
            print("%4d %-7s | %20.1f %7.1f %8.1f | %17.3f %13.3f %13.3f | %11.1f | %26.2f" % (
                cell, name, m["run_days"], m["run_median"], m["run_longest"], m["over28"], m["over56"], m["over91"], m["runs"], m["changes"]))  # fmt: skip

    print("\nhow full the book is from a cold start: the share of the %d coins with a side at a rule's 1st, 2nd, 5th and 9th decision with every close behind it; means over draws" % COINS)
    print("cell rule    |   1st   2nd   5th   9th | all decisions")
    for cell in CELLS:
        for name in RULES:
            m = {field: data[cell][name][field].mean() for field in FIELDS}
            print("%4d %-7s | %5.3f %5.3f %5.3f %5.3f | %13.3f" % (cell, name, *(m[f"sided_{k}"] for k in FILLING), m["side_share"]))

    print("\nthe window's net over a cell's draws: the third rule's correlation with each other rule's")
    print("cell |  first second control")
    for cell in CELLS:
        print("%4d | " % cell + " ".join("%6.3f" % np.corrcoef(data[cell]["third"]["net"], data[cell][name]["net"])[0, 1] for name in RULES[1:]))

    print("\npaired by draw, one rule less another: mean difference (its standard error)")
    print("cell pair               |    all five share |        net %/yr |                t")
    for cell in CELLS:
        for a, b in PAIRS:
            print("%4d %-7s - %-8s | %+6.3f (%5.3f) | %+7.2f (%5.2f) | %+6.2f (%4.2f)" % (
                cell, a, b, *paired(data[cell][a]["all5"], data[cell][b]["all5"]), *paired(data[cell][a]["net"], data[cell][b]["net"]),
                *paired(data[cell][a]["t"], data[cell][b]["t"])))  # fmt: skip

    print("\nthe days after a turn, cells where one direction holds for all coins and turns: mean daily net, % of the book a day (standard error over draws)")
    print("cell rule               | days 1 to 30     | days 31 to 60    | days 1 to 60     | not in the 30    | not in the 60")
    for cell in CELLS:
        if CELLS[cell][2] != "all":
            continue
        x = data[cell]["third"]
        print("cell %d: turns a draw: mean %.2f, least %d, most %d, draws with none %d | counted days a draw %d, in the 30 after a turn: mean %.1f, in the 60: %.1f" % (
            cell, x["turns"].mean(), x["turns"].min(), x["turns"].max(), int((x["turns"] == 0).sum()), int((x["in30_days"] + x["out30_days"]).mean()),
            x["in30_days"].mean(), x["in60_days"].mean()))  # fmt: skip
        for name in RULES:
            x = data[cell][name]
            kinds = ((x["in30_net"], x["in30_days"]), (x["in60_net"] - x["in30_net"], x["in60_days"] - x["in30_days"]), (x["in60_net"], x["in60_days"]),
                     (x["out30_net"], x["out30_days"]), (x["out60_net"], x["out60_days"]))  # fmt: skip
            print("%4d %-18s | " % (cell, name) + " | ".join("%+7.4f (%6.4f)" % daily_rate(*kind) for kind in kinds))
        for a, b in PAIRS:
            xa, xb = data[cell][a], data[cell][b]
            kinds = ((xa["in30_net"] - xb["in30_net"], xa["in30_days"]),
                     (xa["in60_net"] - xa["in30_net"] - xb["in60_net"] + xb["in30_net"], xa["in60_days"] - xa["in30_days"]),
                     (xa["in60_net"] - xb["in60_net"], xa["in60_days"]), (xa["out30_net"] - xb["out30_net"], xa["out30_days"]),
                     (xa["out60_net"] - xb["out60_net"], xa["out60_days"]))  # fmt: skip
            print("%4d %-7s - %-8s | " % (cell, a, b) + " | ".join("%+7.4f (%6.4f)" % daily_rate(*kind) for kind in kinds))
    print("\nstandard error of a share over %d draws: at most %.3f" % (draws, 0.5 / np.sqrt(draws)))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "run":
        run(sys.argv[2:])
    elif len(sys.argv) > 1 and sys.argv[1] == "report":
        report(sys.argv[2:])
    else:
        raise SystemExit(__doc__)
```
