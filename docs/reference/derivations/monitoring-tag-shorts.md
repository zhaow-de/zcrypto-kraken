# Shorting a coin after Binance adds it to its Monitoring Tag

The scripts behind the `[iter-229]` entries of `docs/research/10.phase4-decisions.md`. The question: **could Kraken's perpetuals carry a short from the day after Binance adds a coin to its Monitoring Tag to seven days after it?** These checks read announcement dates, funding and trading cost, and no price. Fees are Tier 6's (`[iter-226]`).

## Why ask

- The delistings of `[iter-227]` stopped at 13 cases. Binance's Monitoring Tag names more coins, 98 in the window against the delistings' 84. Binance's own description of the tag was not read, and no study of prices after it was.

## The limits, written before anything was fetched

The idea stops at the first limit it misses. A case is a coin that an announcement in Binance's news catalog adds to the Monitoring Tag or extends it to, released 2023-10-01 to 2026-03-15, whose Kraken perpetual was open at the release and stayed open to the exit, by date; short from the first whole hour 24 hours after the release to 168 hours after it, against as much of BTC long. A notice that removes the tag is no case.

1. 30 cases or more.
2. 12 months or more with a case, and no month with more than 20 % of them.
3. Funding paid by the short over its hold, net: 1 % of the position or less on average, 5 % or less at the worst twentieth.
4. Trading cost of 40 bp a side or less at the median on the hour of entry and of exit, the 2.75 bp fee included.
5. On made-up prices, a true fall of 10 % against BTC found in half the histories or more, by a test that passes 5 % of them without one.

## What was counted

| Limit | Asked | Read | |
| -- | -- | -- | -- |
| 1 cases | 30 or more | 19 | **misses** |
| 2 months with a case | 12 or more | 10 | misses |
| 2 largest month | 20 % or less | 21.1 % | misses |
| 3 funding, average | 1 % or less | 0.44 % | |
| 3 funding, worst twentieth | 5 % or less | 5.49 % | misses |
| 4 cost a side, entry and exit | 40 bp or less | 20.7 and 46.0 bp | misses at the exit |

- **It stops at limit 1.** 17 announcements named 98 coins in the window; 79 had no Kraken perpetual open at the release. Limits 2 to 4 were printed by the same run and decide nothing, though each misses too. Limit 5 was not run.
- Funding is read for 16 of the 19: for GTC, LRC and OXT the panel's funding stops before the entry, though their contracts' listed dates run past the exit. One entry hour has no cost, so the entry median is of 18.
- `names.py` looks for each of the 79 coins among the contract names. Six have a contract of their own name that was not open at their release: BOND, SUN and UNFI opened after it, GHST, IDEX and NTRN closed before it; the near matches, ASTER and ASTR beside AST and SUNDOG beside SUN, are other coins.
- Of the window's other 1,163 news titles, one names the Monitoring Tag: the 2025-07-09 notice that removes it from ZEC, which adds no coin. The delisting catalog fetched for `[iter-227]` holds one Monitoring Tag notice the news catalog lacks, released 2026-06-18, after the window.

## The scripts

`.local/iter-229/` keeps them, the limits with their stamp, Binance's 32 answer pages and the scripts' outputs. The contracts' dates come from a licensed list and stay out of the tree.

### `count.py`

`uv run python -I .local/iter-229/count.py .` — limits 1 to 4, and the titles it takes no coin from. sha256 `c32697e1fec712a170a03469f2824d172d1317edb2c57d370063c360bb343373`.

```python
"""Limits 1 to 4 of limits.md: cases, their spread in time, funding and trading cost; then every news title the parser
takes no coin from, counted by kind, with the ones that mention monitoring printed whole. Reads no price.
Run from the repository root: uv run python .local/iter-229/count.py ."""
import collections, glob, json, re, sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import polars as pl

ROOT = Path(sys.argv[1]); HERE = ROOT / '.local/iter-229'; P = ROOT / 'data/kraken-futures-panel'
FEE, LO, HI = 2.75, datetime(2023, 10, 1, tzinfo=UTC), datetime(2026, 3, 16, tzinfo=UTC)
ADD = re.compile(r'Extend the Monitoring Tag to (?:Include )?(.+?)(?:,? and Remove |, Remove | on \d{4}-\d{2}-\d{2}$)')


def tagged(title):
    m = ADD.search(title)
    return [c for c in re.split(r',\s*|\s+&\s+|\s+and\s+', m.group(1).strip()) if c] if m else []


def articles():
    out = {}
    for f in sorted(glob.glob(str(HERE / 'fetch/p*.json'))):
        for a in json.load(open(f))['data']['catalogs'][0]['articles']:
            out[a['code']] = (datetime.fromtimestamp(a['releaseDate'] / 1000, UTC), a['title'])
    return list(out.values())


def hour_up(t):
    return t.replace(minute=0, second=0, microsecond=0) + (timedelta(hours=1) if (t.minute, t.second, t.microsecond) != (0, 0, 0) else timedelta(0))


if __name__ == '__main__':
    arts = articles(); win = [(r, t) for r, t in arts if LO <= r < HI]
    print(f'news articles fetched {len(arts)}, from {min(r for r, _ in arts):%Y-%m-%d}; in the window {len(win)}')
    ann = [(c, r) for r, t in win for c in tagged(t)]
    con = pl.read_parquet(P / 'contracts.parquet'); by = {}
    for c, o, cl in con.select('contract', 'opened', 'closed').iter_rows():
        if c.startswith('PF_') and c.endswith('USD'):
            by.setdefault(c[3:-3], []).append((c, o, cl))
    cases, none, early = [], [], 0
    for coin, r in ann:
        a, b = hour_up(r + timedelta(hours=24)), hour_up(r + timedelta(hours=168))
        live = [x for x in by.get(coin, []) if x[1] <= r.date() and (x[2] is None or x[2] > r.date())]  # by date
        if not live:
            none.append(coin); continue
        live = [x for x in live if x[2] is None or x[2] > b.date()]
        if not live:
            early += 1; continue
        cases.append((coin, live[0][0], r, a, b))
    print(f'coins tagged in the window {len(ann)} in {len({r for _, r in ann})} announcements; no Kraken perpetual open at the release {len(none)}; closed before the exit {early}')
    mon = collections.Counter(f'{r:%Y-%m}' for _, _, r, _, _ in cases)
    print(f'1 cases {len(cases)} (30 or more)')
    if cases:
        print(f'2 months {len(mon)} (12 or more), largest share {max(mon.values()) / len(cases):.3f} (0.20 or less)')
    fund = pl.read_parquet(P / 'funding.parquet').filter(pl.col('contract').is_in([c[1] for c in cases]))
    cost = pl.read_parquet(P / 'costs.parquet').filter(pl.col('contract').is_in([c[1] for c in cases]))
    paid, entry, exit_, miss, rows = [], [], [], 0, []
    for coin, c, r, a, b in cases:
        f = fund.filter((pl.col('contract') == c) & (pl.col('ts') >= a) & (pl.col('ts') < b)); k = cost.filter(pl.col('contract') == c)
        e = k.filter(pl.col('ts') == a)['cost_bp'].to_list(); x = k.filter(pl.col('ts') == b)['cost_bp'].to_list()
        miss += (not e) + (not x); entry += [e[0] + FEE] if e else []; exit_ += [x[0] + FEE] if x else []
        if f.height:
            paid.append(-float(f['funding_rate'].sum()))
        rows.append({'coin': coin, 'contract': c, 'release': r.isoformat(), 'entry': a.isoformat(), 'exit': b.isoformat(), 'hours_funded': f.height})
    if paid:
        paid = np.array(paid)
        print(f'3 cases with funding {len(paid)}; paid by the short, net: mean {paid.mean():.4f} (0.01 or less), worst twentieth {np.quantile(paid, .95):.4f} (0.05 or less), median {np.median(paid):.4f}, worst {paid.max():.4f}')
    if entry and exit_:
        print(f'4 cost a side with the fee: entry median {np.median(entry):.1f} of {len(entry)}, exit median {np.median(exit_):.1f} of {len(exit_)} (40 or less); hours without a cost {miss}')
    (HERE / 'cases.json').write_text(json.dumps(rows, indent=0)); (HERE / 'no-contract.json').write_text(json.dumps(sorted(set(none))))
    rest = [(r, t) for r, t in win if not tagged(t)]
    KINDS = ('Monitoring', 'Seed Tag', 'Delist', 'Will List', 'Futures', 'Margin', 'Launchpool', 'HODLer', 'Alpha', 'Earn', 'Convert')
    kind = collections.Counter(next((k for k in KINDS if k.lower() in t.lower()), 'other') for _, t in rest)
    print(f'window titles the parser takes no coin from {len(rest)}:', ', '.join(f'{k} {v}' for k, v in kind.most_common()))
    for r, t in rest:
        if 'monitoring' in t.lower():
            print(f'  {r:%Y-%m-%d} {t}')
```

### `names.py`

`uv run python -I .local/iter-229/names.py .` — the coins without an open contract, by name, and the other catalog. sha256 `a35da6ab539f9ae7f8af59c3131d71c1710ec30e9885b653c666a4ec254bdc15`.

```python
"""Whether the coins count.py found no open perpetual for are on Kraken's futures under another name or at another time,
and whether the delisting catalog iter-227 fetched holds a Monitoring Tag notice the news catalog lacks. Reads no price.
Run from the repository root: uv run python -I .local/iter-229/names.py ."""
import glob, json, sys
from pathlib import Path

import polars as pl

ROOT = Path(sys.argv[1]); HERE = ROOT / '.local/iter-229'
sys.argv = ['count.py', str(ROOT)]
exec((HERE / 'count.py').read_text().split("if __name__ == '__main__':")[0])
miss = set(json.loads((HERE / 'no-contract.json').read_text()))
con = pl.read_parquet(P / 'contracts.parquet').select('contract', 'opened', 'closed').rows()
print(len({c for c, _, _ in con}), 'contracts;', len(miss), 'coins without an open one')
for r, t in articles():
    for coin in (tagged(t) if LO <= r < HI else []):
        if coin not in miss:
            continue
        for c, o, cl in con:
            if c == f'PF_{coin}USD':
                print('SAME NAME', coin, c, 'opened after the release' if o > r.date() else 'closed before the release')
            elif len(coin) > 1 and coin in c[3:-3]:  # the base only: every name ends in USD
                print('NEAR', coin, c)
news = set()
for f in glob.glob(str(HERE / 'fetch/p*.json')):
    news |= {a['code'] for a in json.load(open(f))['data']['catalogs'][0]['articles']}
other = {}
for f in glob.glob(str(ROOT / '.local/iter-227/fetch/p*.json')):
    for a in json.load(open(f))['data']['catalogs'][0]['articles']:
        if 'monitoring' in a['title'].lower():
            other[a['code']] = a['title']
print('Monitoring titles in the delisting catalog', len(other), '; of them not in the news catalog', len(set(other) - news))
for c in sorted(set(other) - news):
    print('  ONLY THERE', other[c])
```
