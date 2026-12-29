# Family M2's first two tries — the counts on the frozen sets and each rule on made-up series
The four as-run scripts behind the figures `docs/specs/00187-m2-first-try-design.md` and `docs/specs/00188-m2-second-try-design.md` quote in their measured bases, each with what it printed. None of the four outputs holds a value of the account, a price or a return of a real series: the first script counts on the two frozen design-window sets for both specs and the second takes one further count on them for the second spec, the third, the first try's, and the fourth, the second try's, open no data set and draw every price they use. So the four outputs stand on the page, as `perp-list-counts.md`'s does.
## The counts on the frozen sets
`counts.py`, sha256 `d007b46bfd0fc35dd1bf75a307d2b99a9fe1912f6e0ac2cebd769a006ad87f41`, run by the coordinator over `kraken-futures-panel` and `kraken-futures-hourly`, the data root its one argument, on the owner's word of 2026-12-29 (each spec's "The owner's ruling"). It was run from the root of the main checkout, which holds the two sets, at code `695918a10e67fb27fe90a128113f52b2f0346b81` and a clean tree, as `uv run python .tmp/m2-counts/counts.py data`; that directory is disposable and this page is the kept copy. It reads listing dates, volume times close, recorded cost, funding presence and whether a close is present; it computes no return and prints no price. It counts for the family's first two rules: `# A` is the first try's block, `# B` the second's.
This page's author was handed the script and its output on 2026-12-29 in the branch worktree's `.tmp/m2/`, which is disposable, and did not run the script, which opens the real sets. The text below hashes to the sha256 above. The coordinator ran it twice on 2026-12-29, once before either spec was written and again at 2026-12-29T02:58:24Z: both runs exited 0 and printed one output, sha256 `5aa28c5cc82e8966d298acea4674819808aa39bcf3ea1fb052c372119115b28b`, pasted whole below as handed, and stderr held one numpy DeprecationWarning and nothing else.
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
