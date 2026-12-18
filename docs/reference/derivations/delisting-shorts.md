# Shorting a coin after Binance announces its delisting

The scripts behind the `[iter-227]` entries of `docs/research/10.phase4-decisions.md`. The question: **could Kraken's perpetuals carry a short from the day after Binance announces a coin's delisting to seven days after it?** These checks read announcement dates, funding and trading cost, and no price. Fees are Tier 6's (`[iter-226]`).

## Why ask

- A study of 101 Binance delistings is reported to find a median fall of 26.3 % in the 24 hours after the announcement and 36.9 % after seven days, which would leave a drift after the first day for a short to take (`https://pro.edgex.exchange/news/article/crypto-delisting-explained-price-impact`). The study itself was not read.
- Binance's announcement page lists every delisting with its time of release.

## The limits, written before anything was fetched

The idea stops at the first limit it misses. A case is a coin whose spot trading an announcement on Binance's delisting page ends, released 2023-10-01 to 2026-03-15, whose Kraken perpetual was open at the release and stayed open to the exit; short from the first whole hour 24 hours after the release to 168 hours after it, against as much of BTC long.

1. 30 cases or more.
2. 12 months or more with a case, and no month with more than 20 % of them.
3. Funding paid by the short over its hold, net: 1 % of the position or less on average, 5 % or less at the worst twentieth.
4. Trading cost of 40 bp a side or less at the median on the hour of entry and of exit, the 2.75 bp fee included.
5. On made-up prices, a true fall of 10 % against BTC found in half the histories or more, by a test that passes 5 % of them without one.

## What was counted

| Limit | Asked | Read | |
| -- | -- | -- | -- |
| 1 cases | 30 or more | 13 | **misses** |
| 2 months with a case | 12 or more | 9 | |
| 2 largest month | 20 % or less | 15.4 % | |
| 3 funding, average | 1 % or less | -0.31 %: the short was paid | |
| 3 funding, worst twentieth | 5 % or less | 3.71 % | |
| 4 cost a side, entry and exit | 40 bp or less | 29.8 and 34.1 bp | |

- **It stops at limit 1.** 18 announcements named 84 coins in the window; 71 had no Kraken perpetual open at the release. `count.py` prints the 71st, GHST, as closed before the exit, because its rule takes a contract closed before the release for one closed before the exit; GHST's had closed before the release (`[iter-231]`). The coins Binance drops are mostly ones Kraken never listed a perpetual for.
- Limits 2 to 4 were printed by the same run and decide nothing. Limit 5 was not run.
- `names.py` looks for each of the 70 coins with no contract in Kraken's list at all in every contract name: its two near matches are other coins, ASTER and ASTR beside AST, COOKIE beside OOKI.
- `titles.py` counts the window's other announcements, pair removals aside, by the product their title names: 47, of which 44 name futures, margin, Alpha listings, loans, a leveraged token or an earn product. Of the three that name none, one updates the delisting date of GFT, already among the 84, and two announce "Upcoming Changes" to RON and to CZK spot trading; no Kraken contract name holds RON or CZK, so neither adds a case.

## The scripts

`.local/iter-227/` keeps them, the limits with their stamp, Binance's ten answer pages and the scripts' outputs. The contracts' dates come from a licensed list and stay out of the tree.

### `count.py`

`uv run python .local/iter-227/count.py .` — limits 1 to 4. sha256 `8ff7026d20c1d66251f0f409ed39b65515284ee7a78975e2f41a17d432fec085`.

```python
"""Limits 1 to 4 of limits.md: cases, their spread in time, funding and trading cost. Reads no price.
Run from the repository root: uv run python .local/iter-227/count.py ."""
import collections, glob, json, math, re, sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np
import polars as pl

ROOT = Path(sys.argv[1]); HERE = ROOT / '.local/iter-227'; P = ROOT / 'data/kraken-futures-panel'
FEE, LO, HI = 2.75, datetime(2023, 10, 1, tzinfo=UTC), datetime(2026, 3, 16, tzinfo=UTC)
TITLE = re.compile(r'^Binance (?:Announced .* and )?Will Delist ([A-Z0-9, and]+) on (\d{4}-\d{2}-\d{2})$')


def announcements():
    out = []
    for f in sorted(glob.glob(str(HERE / 'fetch/p*.json'))):
        for a in json.load(open(f))['data']['catalogs'][0]['articles']:
            m = TITLE.match(a['title']); r = datetime.fromtimestamp(a['releaseDate'] / 1000, UTC)
            if m and LO <= r < HI:
                for coin in re.split(r', | and |,', m.group(1)):
                    out.append((coin.strip(), r))
    return out


def hour_up(t):
    return t.replace(minute=0, second=0, microsecond=0) + (timedelta(hours=1) if (t.minute, t.second, t.microsecond) != (0, 0, 0) else timedelta(0))


ann = announcements()
con = pl.read_parquet(P / 'contracts.parquet')
by = {}
for c, p, o, cl in con.select('contract', 'pair', 'opened', 'closed').iter_rows():
    if c.startswith('PF_') and c.endswith('USD'):
        by.setdefault(c[3:-3], []).append((c, o, cl))
cases, no_contract, closed_early = [], 0, 0
for coin, r in ann:
    a, b = hour_up(r + timedelta(hours=24)), hour_up(r + timedelta(hours=168))
    live = [(c, o, cl) for c, o, cl in by.get(coin, []) if o <= r.date()]
    if not live:
        no_contract += 1; continue
    live = [(c, o, cl) for c, o, cl in live if cl is None or cl > b.date()]
    if not live:
        closed_early += 1; continue
    cases.append((coin, live[0][0], r, a, b))
print(f'coins named in the window {len(ann)} in {len({r for _, r in ann})} announcements; no Kraken perpetual open at the release {no_contract}; closed before the exit {closed_early}')
mon = collections.Counter(f'{r:%Y-%m}' for *_, r, a, b in cases)
print(f'1 cases {len(cases)} (30 or more)')
if cases:
    print(f'2 months {len(mon)} (12 or more), largest share {max(mon.values()) / len(cases):.3f} (0.20 or less)')
fund = pl.read_parquet(P / 'funding.parquet').filter(pl.col('contract').is_in([c[1] for c in cases]))
cost = pl.read_parquet(P / 'costs.parquet').filter(pl.col('contract').is_in([c[1] for c in cases]))
paid, entry, exit_, miss, rows = [], [], [], 0, []
for coin, c, r, a, b in cases:
    f = fund.filter((pl.col('contract') == c) & (pl.col('ts') >= a) & (pl.col('ts') < b))
    k = cost.filter(pl.col('contract') == c)
    e = k.filter(pl.col('ts') == a)['cost_bp'].to_list(); x = k.filter(pl.col('ts') == b)['cost_bp'].to_list()
    miss += (not e) + (not x)
    entry += [e[0] + FEE] if e else []; exit_ += [x[0] + FEE] if x else []
    if f.height:
        paid.append(-float(f['funding_rate'].sum()))
    rows.append({'coin': coin, 'contract': c, 'hours_funded': f.height})
if paid:
    paid = np.array(paid)
    print(f'3 cases with funding {len(paid)}; paid by the short, net: mean {paid.mean():.4f} (0.01 or less), worst twentieth {np.quantile(paid, .95):.4f} (0.05 or less), median {np.median(paid):.4f}, worst {paid.max():.4f}')
if entry and exit_:
    print(f'4 cost a side with the fee: entry median {np.median(entry):.1f} of {len(entry)}, exit median {np.median(exit_):.1f} of {len(exit_)} (40 or less); hours without a cost {miss}')
(HERE / 'cases.json').write_text(json.dumps(rows, indent=0))
```

### `names.py`

`uv run python .local/iter-227/names.py .` — the coins without a contract. sha256 `f897f8c01fef16b603dd7d6af7cc700896c489389add05bef6f2e317a486ebab`.

```python
"""Whether the coins without a contract in count.py are on Kraken's futures under another name. Reads no price."""
import sys
from pathlib import Path
sys.argv = ['count.py', sys.argv[1]]
src = (Path(sys.argv[1]) / '.local/iter-227/count.py').read_text().split('ann = announcements()')[0]
exec(src)
ann = announcements()
con = pl.read_parquet(P / 'contracts.parquet'); names = con['contract'].unique().to_list()
have = {c[3:-3] for c in names if c.startswith('PF_')}
miss = sorted({coin for coin, _ in ann if coin not in have})
print(len(names), 'contracts;', len(miss), 'coins without one:', miss)
for m in miss:
    near = [n for n in names if m in n]
    if near: print('NEAR', m, near[:6])
```

### `titles.py`

`uv run python .local/iter-227/titles.py .` — the announcements `count.py` does not take. sha256 `477a22df115aa00190a6de2783c6c017b4d17a4577e55ebac099c2eda12dd788`.

```python
"""The window's announcements that count.py's pattern does not take, pair removals aside, counted by the product their
title names; the titles that name none are printed whole. Reads no price. Run from the repository root: uv run python .local/iter-227/titles.py ."""
import json, sys
from datetime import UTC, datetime
from pathlib import Path

sys.argv = ['count.py', sys.argv[1]]
src = (Path(sys.argv[1]) / '.local/iter-227/count.py').read_text().split('def announcements')[0]
exec(src)
arts = []
for f in sorted((HERE / 'fetch').glob('p*.json')):
    arts += json.load(open(f))['data']['catalogs'][0]['articles']
rest = [(datetime.fromtimestamp(a['releaseDate'] / 1000, UTC), a['title']) for a in arts]
rest = sorted((r, t) for r, t in rest if LO <= r < HI and not TITLE.match(t) and not t.startswith('Notice of Removal of'))
KINDS = ('Futures', 'Perpetual Contract', 'Margin', 'Alpha', 'Loan', 'Leveraged Token', 'Earn')
kind = {}
for r, t in rest:
    k = next((k for k in KINDS if k in t), None)
    kind.setdefault(k, []).append((r, t))
print(f'{len(rest)} titles:', ', '.join(f'{k} {len(v)}' for k, v in kind.items() if k), f'| naming none of these {len(kind.get(None, []))}:')
for r, t in kind.get(None, []):
    print(f'  {r:%Y-%m-%d} {t}')
```
