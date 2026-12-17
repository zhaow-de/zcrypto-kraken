# Shorting a coin soon after it first trades

The scripts behind the `[iter-225]` entries of `docs/research/10.phase4-decisions.md`. The question: **could Kraken's own contracts show whether new coins fall against BTC in their first weeks, and would a small account's costs leave anything of it?** These checks read dates, funding and trading cost, and no price.

## Why ask

- Event studies and exchange reports describe new coins that rise into a listing and fall for weeks after it: early holders sell, and few can short a coin before its perpetual opens.
- The trade would be short the new coin's perpetual and long as much of BTC's, held about six weeks. Both legs are futures.
- Against it: a short's loss has no ceiling and new coins can double in a day, and funding can run against the short for weeks.

## The limits, written before anything was counted

The idea stops at the first limit it misses. A case is a contract opened 2023-10-01 to 2026-01-31, within 60 days of its ticker's first trade on Kraken, Binance or Bybit, held short from day 3 to day 45.

1. 60 cases or more.
2. 18 months or more with a case, and no month with more than 15 % of them.
3. Funding paid by the short, net of what it received: 5 % of the position or less on average, 25 % or less at the worst twentieth.
4. Trading cost of 30 bp a side or less, at the median, on the day of entry and of exit.
5. On made-up prices, a true fall of 10 % against BTC is found in half the histories or more, by a test that passes 5 % of the histories without one.

## What was counted

| Limit | Asked | Read | |
| -- | -- | -- | -- |
| 1 cases | 60 or more | 110 of 229 contracts | holds |
| 2 months with a case | 18 or more | 23 | holds |
| 2 largest month | 15 % or less | 16.4 %, 18 cases | **misses** |
| 3 funding, average | 5 % or less | -3.0 %: the short was paid | holds |
| 3 funding, worst twentieth | 25 % or less | 18.7 % | holds |
| 4 cost a side, entry and exit | 30 bp or less | 24.3 and 21.3 bp | holds |
| 5 a fall of 10 % is found | in half or more | in 66 % | holds |

- **It stops at limit 2**, by two cases. Limit 5 was run after that, for whoever weighs the limit, and changes nothing here.
- **What the cases could show.** With each coin's own moves twice as large, nearer to what a new coin does, a fall of 10 % is found in 55 % of the histories and one of 5 % in 24 %. The 23 months of entry, not the 108 cases, set the error.
- **The funding is uneven.** Half the shorts paid and half were paid; the worst paid 51 % of the position.
- **What is missing.** Two cases have no funding in the holding time and 24 of the other 108 lack a recorded cost on one of the two days. Contracts of coins Kraken never traded against USD are not in the set.

## The scripts

Run from the repository root; `.local/iter-225/` keeps them, the limits with their stamps and every answer. The contracts' dates come from a licensed list and stay out of the tree.

### `first_trade.py`

`uv run python .local/iter-225/first_trade.py . .local/iter-225/first-trade.json` — the first day each coin traded, from public endpoints; its answer has the sha256 `f90fda83ef42272c2a8f40b97fb16e2d9e73b035f3e4723d9927481d5a1d741b`. sha256 `b3ee99b66f800a5f8ac59c36e6c4bcee4a7f9ceb419788a216d1514389716155`.

```python
"""First day each coin traded on a large exchange. Keeps dates only: every price in an answer is dropped unread."""
import json, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from pathlib import Path

import polars as pl

ALIAS = {'XBT': 'BTC', 'XDG': 'DOGE'}


def get(u):
    for n in range(4):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'curl'}), timeout=30))
        except urllib.error.HTTPError as e:
            if e.code in (429, 418, 503):
                time.sleep(5 * (n + 1))
                continue
            return {'http': e.code}
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            time.sleep(2 * (n + 1))
    return {'http': 'no answer'}


def day(ms):
    return datetime.fromtimestamp(int(ms) / 1000, UTC).date().isoformat()


def binance_spot(c):
    r = get(f'https://api.binance.com/api/v3/klines?symbol={c}USDT&interval=1d&startTime=0&limit=1')
    return day(r[0][0]) if isinstance(r, list) and r else None


def binance_perp(c):
    for s in (c, '1000' + c):
        r = get(f'https://fapi.binance.com/fapi/v1/klines?symbol={s}USDT&interval=1d&startTime=0&limit=1')
        if isinstance(r, list) and r:
            return day(r[0][0])
    return None


def bybit(c):
    out = []
    for cat in ('spot', 'linear'):
        r = get(f'https://api.bybit.com/v5/market/kline?category={cat}&symbol={c}USDT&interval=M&start=1500000000000&limit=1000')
        rows = (r.get('result') or {}).get('list') or []
        if rows:
            m = min(int(x[0]) for x in rows)
            r = get(f'https://api.bybit.com/v5/market/kline?category={cat}&symbol={c}USDT&interval=D&start={m}&end={m + 32 * 86400000}&limit=40')
            d = (r.get('result') or {}).get('list') or []
            if d:
                out.append(day(min(int(x[0]) for x in d)))
    return min(out) if out else None


def main():
    root = Path(sys.argv[1])
    c = pl.read_parquet(root / 'data/kraken-futures-panel/contracts.parquet').filter(
        pl.col('opened').is_between(date(2023, 10, 1), date(2026, 1, 31)))
    k = pl.read_parquet(root / 'data/kraken-usd-daily/bars.parquet', columns=['ts', 'pair']).group_by('pair').agg(pl.col('ts').min())
    kraken = {p: t.date().isoformat() for p, t in k.iter_rows()}
    pairs = c['pair'].to_list()

    def one(p):
        n = ALIAS.get(p, p)
        return p, {'kraken_spot': kraken.get(p), 'binance_spot': binance_spot(n), 'binance_perp': binance_perp(n), 'bybit': bybit(n)}

    with ThreadPoolExecutor(6) as ex:
        out = dict(ex.map(one, pairs))
    Path(sys.argv[2]).write_text(json.dumps(out, indent=0, sort_keys=True))
    for v in ('kraken_spot', 'binance_spot', 'binance_perp', 'bybit'):
        print(v, sum(x[v] is not None for x in out.values()), 'of', len(out))
    print('no date anywhere', sum(not any(x.values()) for x in out.values()))


main()
```

### `checks.py`

`uv run python .local/iter-225/checks.py .` — limits 1 to 4. sha256 `3093655965d7348f540d32067f6326f7678af1e31839855f0dfc3049bb711064`.

```python
"""Limits 1 to 4 of limits.md: cases, their spread in time, funding and trading cost. Reads no price."""
import collections, json, sys
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

import numpy as np
import polars as pl

ROOT = Path(sys.argv[1])
P = ROOT / 'data/kraken-futures-panel'
first = json.loads((ROOT / '.local/iter-225/first-trade.json').read_text())
con = pl.read_parquet(P / 'contracts.parquet').filter(pl.col('opened').is_between(date(2023, 10, 1), date(2026, 1, 31)))
cases, none = [], 0
for c, p, o, cl in con.select('contract', 'pair', 'opened', 'closed').iter_rows():
    ds = [date.fromisoformat(x) for x in first[p].values() if x]
    none += not ds
    f = min(ds + [o])
    if ds and (o - f).days <= 60:
        cases.append((c, p, o, cl))
mon = collections.Counter(f'{o:%Y-%m}' for _, _, o, _ in cases)
print(f'contracts opened in the window {con.height}, without any date {none}')
print(f'1 cases {len(cases)} (60 or more)')
if cases:
    print(f'2 months {len(mon)} (18 or more), largest share {max(mon.values()) / len(cases):.3f} (0.15 or less)', sorted(mon.items()))
fund = pl.read_parquet(P / 'funding.parquet').filter(pl.col('contract').is_in([c[0] for c in cases]))
cost = pl.read_parquet(P / 'costs.parquet').filter(pl.col('contract').is_in([c[0] for c in cases]))
at = lambda d: datetime.combine(d, time(), UTC)
paid, held, entry, exit_, rows, nocost = [], [], [], [], [], 0
for c, p, o, cl in cases:
    a, b = at(o + timedelta(3)), at(o + timedelta(45))
    f = fund.filter((pl.col('contract') == c) & (pl.col('ts') >= a) & (pl.col('ts') < b))
    if not f.height:
        continue
    s = float(f['funding_rate'].sum())
    last = f['ts'].max()
    k = cost.filter(pl.col('contract') == c)
    e = k.filter((pl.col('ts') >= a) & (pl.col('ts') < a + timedelta(1)))['cost_bp'].median()
    x = k.filter((pl.col('ts') > last - timedelta(1)) & (pl.col('ts') <= last + timedelta(hours=1)))['cost_bp'].median()
    nocost += e is None or x is None
    paid.append(-s); held.append(f.height / 24)
    entry += [e] if e is not None else []
    exit_ += [x] if x is not None else []
    rows.append({'contract': c, 'opened': o.isoformat(), 'days': round(f.height / 24, 2), 'paid': -s, 'entry_bp': e, 'exit_bp': x})
paid = np.array(paid)
print(f'cases with funding {len(paid)}, median days held {np.median(held):.1f}, shortest {min(held):.1f}')
print(f'3 paid by the short, net: mean {paid.mean():.4f} (0.05 or less), worst twentieth {np.quantile(paid, .95):.4f} (0.25 or less), median {np.median(paid):.4f}, share that paid {np.mean(paid > 0):.2f}, worst {paid.max():.3f}')
print(f'4 cost a side: entry median {np.median(entry):.1f} of {len(entry)}, exit median {np.median(exit_):.1f} of {len(exit_)} (30 or less); worst quarter {np.quantile(entry, .75):.1f} and {np.quantile(exit_, .75):.1f}; cases missing one {nocost}')
(ROOT / '.local/iter-225/cases.json').write_text(json.dumps(rows, indent=0))
```

### `power.py`

`uv run python .local/iter-225/power.py . 1000` — limit 5, with the spreads and correlations of `coin-ranking-checks.md`'s `panel_stats.py`; `power2.py` doubles `own`. sha256 `cc01828c7ff379373f4af942ce425739c249ebd6bbdfc4a274f673585f4093c9`.

```python
"""Limit 5 of limits.md: can the cases show a true fall of 10 %? Every price here is made up."""
import collections, json, sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(sys.argv[1]); N = int(sys.argv[2])
S = {int(k): v for k, v in json.loads((ROOT / '.local/three-ideas/checks/panel_stats.json').read_text()).items()}
rows = json.loads((ROOT / '.local/iter-225/cases.json').read_text())
rng = np.random.default_rng(225)
A = min(date.fromisoformat(r['opened']) for r in rows); D = (date(2026, 4, 1) - A).days
yr = np.array([(A + timedelta(i)).year for i in range(D)])
shared = np.array([S[y]['daily_sd_quartiles'][2] * S[y]['mean_correlation'] ** .5 for y in yr])
own = np.array([S[y]['across_coin_sd'] for y in yr])
start = np.array([(date.fromisoformat(r['opened']) - A).days + 3 for r in rows]); days = np.array([max(1, round(r['days'])) for r in rows])
med = np.median([r['entry_bp'] for r in rows if r['entry_bp'] is not None])
fee = 5e-4
cost = np.array([((r['entry_bp'] or med) + (r['exit_bp'] or med)) / 1e4 + 2 * fee for r in rows]) + 2 * (fee + 2e-4)
paid = np.array([r['paid'] for r in rows])
month = np.array([r['opened'][:7] for r in rows]); G = sorted(set(month)); M = np.array([[m == g for m in month] for g in G], float)
t5 = lambda *s: rng.standard_t(5, s) * (3 / 5) ** .5


def stat(x):  # mean over its standard error, cases of one month of entry counted as one draw
    u = x - x.mean(); g = M @ u
    return x.mean() / (np.sqrt((g ** 2).sum() * len(G) / (len(G) - 1)) / len(x))


def history(fall):
    f = t5(D) * shared; b = f / 2; out = np.empty(len(rows))
    for i, (s, n) in enumerate(zip(start, days)):
        e = t5(n) * own[s:s + n]; w = slice(s, s + n)
        up = np.exp(np.sum(f[w] + e) - .5 * np.sum(shared[w] ** 2 + own[w] ** 2)) * (1 - fall) - 1
        out[i] = -up + np.exp(np.sum(b[w]) - .125 * np.sum(shared[w] ** 2)) - 1
    return out


null = np.array([stat(history(0)) for _ in range(N)]); mark = np.quantile(null, .95)
print(f'cases {len(rows)}, months {len(G)}, mean paid and cost {paid.mean():.4f} {cost.mean():.4f} | pass mark {mark:.2f}; a plain 1.645 would pass {np.mean(null > 1.645):.3f} of the histories without a fall')
for fall in (.05, .10, .15, .20, .30):
    z = [history(fall) - paid - cost for _ in range(N)]
    print(f'true fall {fall:.2f}: found in {np.mean([stat(x) > mark for x in z]):.2f}, mean net {np.mean([x.mean() for x in z]):.4f}, spread of the mean {np.std([x.mean() for x in z]):.4f}')
```

### `power2.py`

`uv run python .local/iter-225/power2.py . 1000` — `power.py` with one line changed. sha256 `b705e63a8350a17203d89be8ea7c32209f7dad9e3b385d887927a0af8d5ac033`.

```diff
-own = np.array([S[y]['across_coin_sd'] for y in yr])
+own = 2 * np.array([S[y]["across_coin_sd"] for y in yr])
```
