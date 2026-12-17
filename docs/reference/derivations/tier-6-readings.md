# The run of 2026-12-17 at Tier 6

The scripts behind the `[iter-226]` entries of `docs/research/10.phase4-decisions.md`. The owner asked, during the unattended run of 2026-12-17, that the run assume Kraken's Tier 6 fees. Tier 6 is 0.12 % maker and 0.25 % taker on spot, 0.0075 % and 0.0275 % on futures (`docs/reference/kraken-fee-schedule.md`). The run's three readings with a fee in them are taken again at those fees, with nothing else changed, and four earlier stops are held against them; no trial is re-run.

## What changes

Only the rail's verdict moves, and it moves from a pass to a miss.

| Reading | At Tier 1 | At Tier 6 | Lines missed at Tier 6 |
| -- | -- | -- | -- |
| The mixed rail, `futures-rail.md`: % of NAV a year saved | 1.044 | 0.116 | the 0.50; at Tier 1 none |
| — with futures costs and funding half as high again | 0.627 | 0.022 | |
| — in 2024 and in 2025 | 0.744, 1.417 | 0.039, 0.202 | |
| All on futures, the same page | 0.163 | -1.353 | all three |
| Resting orders, `resting-orders.md`: the rule's fills, bp after five minutes, standard errors | -0.26, -0.37 | 0.99, 1.41 | the first of four; at Tier 1 three |
| — the twelve contracts of the second question | 3.83, 5.60 | 5.08, 7.43 | none, as at Tier 1 |
| — their fills at the sweep's best price, where an order inside the quote fills | -1.98, -3.21 | -0.73, -1.18 | the first, third and fourth; at Tier 1 all four |
| — orders far away: bp a trade, net of both fees, standard errors | 5.15, 0.45 | 8.65, 0.76 | four of five, as at Tier 1 |
| Dated futures, `dated-futures.md`: switching, % of the notional a year, standard errors | 4.45, 1.29 | 4.79, 1.38 | the first, as at Tier 1 |
| — long the dated future, short the perpetual | 2.98, 0.76 | 3.34, 0.85 | the first and second, as at Tier 1 |

- **The rail needs a dear spot fee.** At Tier 6 spot costs 0.0014 a side, its maker rate and 0.0002 of spread as `futures-rail.md` priced the other tiers. The rail's own formula then moves the funding limit from 14.57 % a year to 3.20 %, and it holds 13.7 % of the book on futures, not 44.9 %. With the futures fee kept at 0.05 % it saves 0.073.
- **The resting orders move by the fee alone.** The fee is taken off each fill, so every figure moves by the 1.25 bp the maker fee falls, and the far orders' by 3.5 bp, both fees together. The standard errors stay as they were.
- **The dated futures move by 4.5 bp a roll** and 4.5 at expiry, the taker fee on each leg.
- **The short on new coins (`new-listing-shorts.md`) stops on a count**, which no fee moves.

## Earlier stops at Tier 6

- **The slow trend outside crypto (`down-market-first-steps.md`) stays stopped.** Its gold, oil and index perpetuals are priced on their own ladder, by futures volume alone, which the one tier does not set; and were Tier 6's futures rate theirs, the line's six times the cost a side would fall by 0.135, from a stop that read 27.0 % of NAV a year against 2.
- **Weekly buying pressure stays stopped** on a correlation, 0.139 against 0.30, which no fee moves.
- **The coin ranking, registry trial 69, stays below zero** — arithmetic on its record, no run. It traded 54.12 times NAV a year at a 5 bp fee a side; at Tier 6's 2.75 bp the fee costs 1.218 % of NAV a year less, and its net of -3.170 % becomes -1.952. Its crossing cost and its funding stay as recorded.
- **The short-term reversal family stays closed.** Reading 8's cells grossed within 0.00064 a trade of zero (`[iter-197]`), a quarter of the 0.0024 a resting round trip costs on spot at Tier 6.

## The scripts

Run from the repository root. `.local/iter-226/` keeps them and their answers; `t6/` holds copies of the resting-order scripts beside links to their data.

### `rail6.py`

`uv run python .local/iter-226/rail6.py` — built on `check/mine.py` of `futures-rail.md`, as that page's `check/fees.py` is; its first two rows give the page's 1.044 again. sha256 `852b7b9e17dfa5c0079916911126e1a5ea6c29e14e8effc529edd2cb0ba6bd5c`.

```python
"""The futures rail of iter-222 at Tier 6, both legs: spot at the 0.12 % maker rate and 0.0002 of spread, futures at the
0.0275 % taker fee in place of 0.05 %. Built on the checker's mine.py, as check/fees.py is; run from the repository root."""
import os, sys
sys.path.insert(0, os.path.abspath('.local/iter-222/check'))
from mine import *  # noqa: F403

close, W, n = positions(); U = lambda *a: datetime(*a, tzinfo=UTC); i = close.index(U(2023, 10, 1)); M = W[i:n]; mb = close[i : n + 1]
S, P, R, C, G, _ = kraken_inputs(mb); ym = np.array([t.year for t in mb[:-1]]); sm = 2.4997
K = 4.2616 / 0.0965
assert C.min() >= FEE  # every futures cost carries the 0.05 % fee, which C6 swaps for 0.0275 %
C6 = C - FEE + 0.000275


def tot(o, spot, c, cm=1.0):
    return (o['fturn'] * (np.reshape(spot, (-1, 1)) - c * cm)) + o['fund'] + o['gap']


def show(lab, c, spot, lim=None):
    kw = {} if lim is None else dict(sig=S, limit=lim, start_fut=1.0)
    o = simulate(M, W[i - 1], spot, c, P, R, G, **kw); x = simulate(M, W[i - 1], spot, c, P, R, G, pmul=1.5, **kw)
    t, q = tot(o, np.full(len(M), spot), c), tot(x, np.full(len(M), spot), c, 1.5)
    share = o['fw'].sum() / M.sum()
    print(f"{lab:44} limit {'-' if lim is None else f'{lim:.4f}'} total {100*t.sum()/sm:6.3f} x1.5 {100*q.sum()/sm:6.3f} 2024 {100*t[ym==2024].sum():6.3f} 2025 {100*t[ym==2025].sum():6.3f} | on futures {share:.3f}")


print('saving in % of NAV a year against all on spot; x1.5: futures costs half as high again')
show('tier 1, the page case (check)', C, 0.0042, 0.1457)
show('tier 1 maker 0.40 + 0.0002 (check)', C, 0.0042, (0.0042 - 0.0009) * K)
for lab, spot, fee in (('tier 6, spot 0.12 + 0.0002, futures fee 0.0275', 0.0014, 0.000275),):
    lim = (spot - (0.0009 - FEE + fee)) * K
    show(lab + ', mixed', C6, spot, lim)
    show(lab + ', all on futures', C6, spot)
    show(lab + ', mixed, futures fee kept at 0.05', C, spot, (spot - 0.0009) * K)
```

### `dated6.py`

`uv run python .local/iter-226/dated6.py read data`, beside a link `marks` to `.local/iter-224/marks` — `dated.py` of `dated-futures.md` with one line changed. sha256 `922b5e7e51cb939aab4715f569bf320cc6850581c3f9e4f12dca77e530af4015`.

```diff
-IN, OUT = 10 + 5 + 1 + 5, 5 + 1 + 5  # bp: half the dated quote, a taker fee, half the perpetual's quote, a taker fee; at expiry the dated leg pays a fee and crosses nothing
+IN, OUT = 10 + 2.75 + 1 + 2.75, 2.75 + 1 + 2.75  # Tier 6 taker fee 2.75 bp in place of 5; bp: half the dated quote, a taker fee, half the perpetual's quote, a taker fee; at expiry the dated leg pays a fee and crosses nothing
```

### `t6/resting.py` and `t6/wait.py`

`uv run python .local/iter-226/t6/resting.py read`, then `again.py read`, `year.py read` and `sweep.py` from the same directory — copies of the scripts of `resting-orders.md`, `again.py`, `year.py` and `sweep.py` unchanged, with one line changed in each of these two. sha256 `3d4b3a2c10a7ada1cba8d0427d273918fed37fa4130d5f8c6fc672f989999412` and `27344e59603b40d84db159a60427967f47068075842de4f2985348e9a57a4cce`.

```diff
-FEE, OURS, AGE, AHEAD = 2.0, 500.0, 10_000, (1, 5, 30)  # bp; USD, the most one order of ours holds; ms a fill's order had rested; minutes
+FEE, OURS, AGE, AHEAD = 0.75, 500.0, 10_000, (1, 5, 30)  # bp; USD, the most one order of ours holds; ms a fill's order had rested; minutes
-SIZE, LATE, MAKER, TAKER, FLOOR, WARM, LAST = 500.0, 1000, 2.0, 5.0, 50.0, 60, 1440 - 45
+SIZE, LATE, MAKER, TAKER, FLOOR, WARM, LAST = 500.0, 1000, 0.75, 2.75, 50.0, 60, 1440 - 45
```
