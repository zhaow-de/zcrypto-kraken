# Shorting a coin after Binance announces the delisting of its perpetual

The scripts behind the `[iter-230]` entries of `docs/research/10.phase4-decisions.md`. The question: **could Kraken's perpetuals carry a short from the day after Binance Futures announces it will delist a coin's USDⓈ-M perpetual to seven days after it?** These checks read announcement dates, funding and trading cost, and no price. Fees are Tier 6's (`[iter-226]`).

## Why ask

- Binance's spot delistings (`[iter-227]`) and its Monitoring Tag (`[iter-229]`) stopped for want of coins with a Kraken perpetual. Binance Futures announces the delisting of perpetuals in the same catalog, apart from spot. No study of prices after a perpetual's delisting was read.

## The limits, written before any futures title was parsed

The idea stops at the first limit it misses. A case is a coin whose USDⓈ-M perpetual an announcement in Binance's delisting catalog says Binance Futures will delist, close or settle, released 2023-10-01 to 2026-03-15, the coin read from the title alone, whose Kraken perpetual was open at the release and stayed open to the exit, by date; short from the first whole hour 24 hours after the release to 168 hours after it, against as much of BTC long. A postponement, a COIN-M perpetual and a notice that only changes leverage or margin are no case. The catalog's pages are the ones fetched for `[iter-227]`; before the limits were written, only a count of its window titles naming futures, 32, had been read.

1. 30 cases or more.
2. 12 months or more with a case, and no month with more than 20 % of them.
3. Funding paid by the short over its hold, net: 1 % of the position or less on average, 5 % or less at the worst twentieth.
4. Trading cost of 40 bp a side or less at the median on the hour of entry and of exit, the 2.75 bp fee included.
5. On made-up prices, a true fall of 10 % against BTC found in half the histories or more, by a test that passes 5 % of them without one.

## What was counted

| Limit | Asked | Read | |
| -- | -- | -- | -- |
| 1 cases | 30 or more | 7 | **misses** |
| 2 months with a case | 12 or more | 4 | misses |
| 2 largest month | 20 % or less | 42.9 % | misses |
| 3 funding, average | 1 % or less | -2.64 %: the short was paid | |
| 3 funding, worst twentieth | 5 % or less | 0.72 % | |
| 4 cost a side, entry and exit | 40 bp or less | 26.4 and 42.5 bp | misses at the exit |

- **It stops at limit 1.** 19 announcements named 38 coins' USDⓈ-M perpetuals in the window; 31 had no Kraken perpetual open at the release. The 7 cases are ALPHA, OMG, BOND, GLMR, AUDIO, CVX and ANT; four come from notices titled as delisting the contracts they name and changing their leverage, which do not say which of them go. Limits 2 to 4 decide nothing. Limit 5 was not run.
- Eight notices name their contracts only in their text, which was not read, so 7 is the least the count can be. It does not move the stop: those eight fall in four months, 2025-11 to 2026-03, and the cases in four others, so even if every contract they name were a case, limit 2 would read at most 8 months against 12.
- The other futures titles of the window are two postponements of OMG's delisting, four COIN-M notices and Binance's delisting of BUSD across margin and futures, which names no USDⓈ-M perpetual.

## The script

`.local/iter-230/futures-delist/` keeps it, the limits with their stamp and its output; the catalog's pages are `.local/iter-227/fetch/`. The contracts' dates come from a licensed list and stay out of the tree.

### `count.py`

`uv run python -I .local/iter-230/futures-delist/count.py .` — limits 1 to 4, the bound on limit 2, and the futures titles it takes no coin from. sha256 `cb67add58d0bcd28519c4f76c61a3d18fa0651b36c7921173d3870595229ce58`.

```python
"""Limits 1 to 4 of limits.md for shorts after Binance delists a coin's USDⓈ-M perpetual: cases, their spread in time,
funding and trading cost; the futures titles it takes no coin from printed whole. Reads no price.
Run from the repository root: uv run python -I .local/iter-230/futures-delist/count.py ."""
import collections, glob, json, re, sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import polars as pl

ROOT = Path(sys.argv[1]); HERE = ROOT / '.local/iter-230/futures-delist'; P = ROOT / 'data/kraken-futures-panel'
FEE, LO, HI = 2.75, datetime(2023, 10, 1, tzinfo=UTC), datetime(2026, 3, 16, tzinfo=UTC)
FUT = re.compile(r'futures|perpetual|USDⓈ|contract', re.I)
SEG = re.compile(r'(?:USDⓈ-M (.+?) Perpetual|Delist ([A-Z0-9]+) USDⓈ-M Perpetual)')


def perpetuals(title):
    """The coins of the USDⓈ-M perpetuals a delisting title names; none for a postponement, a COIN-M or a coinless title."""
    if not title.startswith(('Binance Futures Will Delist', 'Binance Margin & Binance Futures Will Delist')):
        return []
    m = SEG.search(title)
    if not m:
        return []
    seg = (m.group(1) or m.group(2)).split(' and COIN-M ')[0]
    seg = re.sub(r'^Perpetual Contracts?$', '', seg)
    coins = [c for c in re.split(r',\s*(?:and\s+)?|\s+and\s+', seg) if c]
    return [re.sub(r'^1000(?=[A-Z])', '', re.sub(r'(USDT|USDC)$', '', c)) for c in coins if re.fullmatch(r'[A-Z0-9]+', c)]


def hour_up(t):
    return t.replace(minute=0, second=0, microsecond=0) + (timedelta(hours=1) if (t.minute, t.second, t.microsecond) != (0, 0, 0) else timedelta(0))


def articles():
    out = {}
    for f in sorted(glob.glob(str(ROOT / '.local/iter-227/fetch/p*.json'))):
        for a in json.load(open(f))['data']['catalogs'][0]['articles']:
            out[a['code']] = (datetime.fromtimestamp(a['releaseDate'] / 1000, UTC), a['title'])
    return list(out.values())


if __name__ == '__main__':
    win = [(r, t) for r, t in articles() if LO <= r < HI and FUT.search(t)]
    ann = [(c, r, t) for r, t in win for c in perpetuals(t)]
    print(f'futures titles in the window {len(win)}; coins named {len(ann)} in {len({r for _, r, _ in ann})} announcements')
    by = {}
    for c, o, cl in pl.read_parquet(P / 'contracts.parquet').select('contract', 'opened', 'closed').iter_rows():
        if c.startswith('PF_') and c.endswith('USD'):
            by.setdefault(c[3:-3], []).append((c, o, cl))
    cases, none, early = [], [], 0
    for coin, r, t in ann:
        a, b = hour_up(r + timedelta(hours=24)), hour_up(r + timedelta(hours=168))
        live = [x for x in by.get(coin, []) if x[1] <= r.date() and (x[2] is None or x[2] > r.date())]  # by date
        if not live:
            none.append(coin); continue
        live = [x for x in live if x[2] is None or x[2] > b.date()]
        if not live:
            early += 1; continue
        cases.append((coin, live[0][0], r, a, b, 'Update the Leverage' in t))
    print(f'no Kraken perpetual open at the release {len(none)}; closed before the exit {early}')
    print(f'1 cases {len(cases)} (30 or more); of them from a notice that also updates leverage {sum(c[5] for c in cases)}')
    if cases:
        mon = collections.Counter(f'{r:%Y-%m}' for _, _, r, _, _, _ in cases)
        print(f'2 months {len(mon)} (12 or more), largest share {max(mon.values()) / len(cases):.3f} (0.20 or less)')
        fund = pl.read_parquet(P / 'funding.parquet').filter(pl.col('contract').is_in([c[1] for c in cases]))
        cost = pl.read_parquet(P / 'costs.parquet').filter(pl.col('contract').is_in([c[1] for c in cases]))
        paid, entry, exit_ = [], [], []
        for coin, c, r, a, b, _ in cases:
            f = fund.filter((pl.col('contract') == c) & (pl.col('ts') >= a) & (pl.col('ts') < b)); k = cost.filter(pl.col('contract') == c)
            entry += [v + FEE for v in k.filter(pl.col('ts') == a)['cost_bp'].to_list()[:1]]
            exit_ += [v + FEE for v in k.filter(pl.col('ts') == b)['cost_bp'].to_list()[:1]]
            if f.height:
                paid.append(-float(f['funding_rate'].sum()))
        if paid:
            paid = np.array(paid)
            print(f'3 cases with funding {len(paid)}; paid by the short, net: mean {paid.mean():.4f} (0.01 or less), worst twentieth {np.quantile(paid, .95):.4f} (0.05 or less)')
        if entry and exit_:
            print(f'4 cost a side with the fee: entry median {np.median(entry):.1f} of {len(entry)}, exit median {np.median(exit_):.1f} of {len(exit_)} (40 or less)')
    print('the cases:', ', '.join(c[0] for c in cases))
    multi = {f'{r:%Y-%m}' for r, t in win if 'Multiple' in t}
    print(f'months with a case if every coin the Multiple notices name in their bodies were one: at most {len(mon.keys() | multi)} (12 asked)')
    print('futures titles it takes no coin from:')
    for r, t in win:
        if not perpetuals(t):
            print(f'  {r:%Y-%m-%d} {t}')
```
