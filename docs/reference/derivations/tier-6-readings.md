# The run of 2026-12-17 at Tier 6

The scripts behind the `[iter-226]` and `[iter-228]` entries of `docs/research/10.phase4-decisions.md`. Tier 6 is 0.12 % maker and 0.25 % taker on spot, 0.0075 % and 0.0275 % on futures (`docs/reference/kraken-fee-schedule.md`). The run's three readings with a fee in them are taken again at those fees, with nothing else changed, and five earlier stops are held against them; no trial is re-run.

Note of 2026-12-26: the futures legs of this run are priced on the one-tier reading of the fee, 0.0075 % and 0.0275 %; Kraken's EEA derivatives fee page says otherwise, and no fill has shown which holds (`docs/reference/kraken-fee-schedule.md`).

## What changes

Only the rail's verdict moves, and it moves from a pass to a miss.

| Reading | At Tier 1 | At Tier 6 | Lines missed at Tier 6 |
| -- | -- | -- | -- |
| The mixed rail, `futures-rail.md`: % of NAV a year saved | 1.044 | 0.116 | the 0.50; at Tier 1 none |
| — with futures costs and funding half as high again | 0.632 | 0.022 | |
| — in 2024 and in 2025 | 0.745, 1.418 | 0.039, 0.202 | |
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
- **BTC's lead on other coins at 15 minutes (C2) stays closed.** Reading 7's cells (`[iter-195]`) are costed at a round trip on each follower's perpetual, twice the 2.75 bp taker fee and the panel's median hourly cost a side from 2023-05-31 to 2026-03-31: 6.55 to 11.66 bp, where reading 7 charged 120. The two ratio followers' 32 cells, ETH/BTC's and SOL/BTC's, have no perpetual; of the other 140, none grosses more than its round trip in every year of its floor and over the span. The nearest, `AVAX/EUR|L1|th2|H1|up`, grosses 12.32 bp over the span against 11.11, and 7.62 in 2024; reading 7 entered it at the signal bar's close, which overstates it. The rule was written first.

## The scripts

Run from the repository root. `.local/iter-226/` keeps them and their answers; `t6/` holds copies of the resting-order scripts beside links to their data. `.local/iter-228/c2/` keeps C2's script, its rule and its answer.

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

`uv run python .local/iter-226/t6/resting.py read`, then `again.py read`, `year.py read` and `sweep.py` from the same directory — copies of `resting-orders.md`'s scripts, one line changed in each of these two and none in the others. sha256 `3d4b3a2c10a7ada1cba8d0427d273918fed37fa4130d5f8c6fc672f989999412` and `27344e59603b40d84db159a60427967f47068075842de4f2985348e9a57a4cce`.

```diff
-FEE, OURS, AGE, AHEAD = 2.0, 500.0, 10_000, (1, 5, 30)  # bp; USD, the most one order of ours holds; ms a fill's order had rested; minutes
+FEE, OURS, AGE, AHEAD = 0.75, 500.0, 10_000, (1, 5, 30)  # bp; USD, the most one order of ours holds; ms a fill's order had rested; minutes
-SIZE, LATE, MAKER, TAKER, FLOOR, WARM, LAST = 500.0, 1000, 2.0, 5.0, 50.0, 60, 1440 - 45
+SIZE, LATE, MAKER, TAKER, FLOOR, WARM, LAST = 500.0, 1000, 0.75, 2.75, 50.0, 60, 1440 - 45
```

### `c2/tier6.py`

`uv run python .local/iter-228/c2/tier6.py .` — reading 7's cells at a Tier 6 round trip on each follower's perpetual. sha256 `78a83655615ab6bbd730202453df2444eadcfe49a5954c034cb8decf377c38cb`.

```python
"""Reading 7's cells ([iter-195], the table pasted in docs/research/10.phase4-decisions.md) against a Tier 6 round trip on
the follower's perpetual, as criteria.md sets it. Arithmetic on recorded figures and the panel's costs; reads no price.
Run from the repository root: uv run python .local/iter-228/c2/tier6.py ."""
import ast, re, sys
from pathlib import Path

import polars as pl

ROOT = Path(sys.argv[1]); FEE = 2.75
LINE = re.compile(r'^  ([A-Z]+/(?:EUR|BTC))\|(L\d)\|(th\d)\|(H\d)\|(up|down) \| floor (\d{4}) to (\d{4}) \| \(n, mean gross\) per year (\{.*?\}) \| span mean gross (\S+) \|')
text = (ROOT / 'docs/research/10.phase4-decisions.md').read_text().split('\n')
start = next(i for i, l in enumerate(text) if l.startswith("[iter-195] BTC→alt lead-lag read on frozen ohlc-15m (reading 7)"))
cells = []
for l in text[start:start + 400]:
    m = LINE.match(l)
    if m:
        coin, lag, th, h, d, lo, hi, years, span = m.groups()
        cells.append((coin, f'{coin}|{lag}|{th}|{h}|{d}', int(lo), int(hi), ast.literal_eval(years), float(span)))
perp = lambda pair: pair[:-4] if pair.endswith('/EUR') else None  # a /BTC ratio is two legs, no one perpetual
cost = pl.read_parquet(ROOT / 'data/kraken-futures-panel/costs.parquet')
by = {c[3:-3]: v for c, v in cost.group_by('contract').agg(pl.col('cost_bp').median()).iter_rows() if c.startswith('PF_') and c.endswith('USD')}
med = {pair: by[perp(pair)] for pair in {c[0] for c in cells} if perp(pair) in by}
coins = sorted({c[0] for c in cells})
print(f'cells read {len(cells)} over {len(coins)} followers')
for k in coins:
    print(f'  {k}: ' + (f'median cost {med[k]:.2f} bp a side, Tier 6 round trip {2 * (FEE + med[k]):.2f} bp' if k in med else 'no perpetual in the panel'))
clear, span_only, best = [], [], []
for coin, key, lo, hi, years, span in cells:
    if coin not in med:
        continue
    rt = 2 * (FEE + med[coin]) / 1e4
    ys = [years[str(y)][1] for y in range(lo, hi + 1) if str(y) in years]
    best.append((span - rt, key, span, rt))
    if span > rt and all(y > rt for y in ys):
        clear.append(key)
    elif span > rt:
        span_only.append(key)
best.sort(reverse=True)
print(f'cells costed {len(best)}; clear both legs {len(clear)}; clear the span alone {len(span_only)}')
for g, key, span, rt in best[:5]:
    print(f'  {key}: span mean gross {span * 1e4:.2f} bp, round trip {rt * 1e4:.2f} bp, margin {g * 1e4:+.2f} bp')
print('both legs:', clear)
```
