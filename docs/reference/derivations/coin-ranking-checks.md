# The coin-ranking trial's checks

The scripts and figures behind `docs/specs/00180-coin-ranking-trial-design.md`: which Kraken perpetuals could have been ranked and when, what they cost to trade and hold, and how often the design finds a pattern planted in made-up prices. Read on 2026-12-16 from public endpoints and the project's archive of Kraken's daily files. No signal was formed on real prices and no return of any rule on them was computed.

## The list, its costs and its prices

The table by quarter is in the spec's *The measured basis*. Beside it, from the same runs:

- Alive in the window: 463 crypto perpetuals, 162 of them removed before 2026-04-01; 345 have a USD spot file, 92 of those removed before that day.
- Cost a side of the listed coins, mean of the ten quarters from 2023Q4: 12.3 bp over the 90 days before the quarter, 24.4 inside it, 25.0 at 01:00 UTC inside it, 14.1 when no hour counts above 200. The no-trade rule brings the cost charged to 8.6 to 13.8 bp by quarter.
- Mark prices: 691 of 98,873 listed coin-days repeat the day before's price exactly, nearly all in contracts frozen while a coin was renamed or merged.
- Funding against the gap between contract and index, 130 contracts where both exist: middle daily slope 0.0425, against 1/24 = 0.0417. Kraken's help page describes an eighth; an eighth does not fit. Single contracts can be far off.

## How often the design finds a planted pattern

Each made-up history has made-up coins on lists of the real lengths, each coin borrowing one real coin's spread, daily cost, blocked days and holding cost for the quarter. A hidden pattern, three of the 24 inputs with random signs, moves the next day's returns. Its strength is the rank correlation with the next five days' return that it adds over the same draws without it. The design then runs whole: yearly fits, seven sleeves, all costs, and the spec's own test. Seeds 6000 to 6059 for steady patterns at 0.05 and 0, 6100 to 6129 for the rest, ten histories a seed.

| Planted pattern | Histories | Found after costs | Found without costs | Found with dearer costs |
| --- | ---: | ---: | ---: | ---: |
| none | 600 | 0.008 | 0.043 | 0.000 |
| 0.03, steady | 300 | 0.097 | 0.437 | 0.033 |
| 0.05, steady | 600 | **0.570** | 0.880 | 0.228 |
| 0.05, one of three parts replaced in January 2025 | 300 | 0.400 | 0.797 | 0.117 |
| 0.05, one of three parts replaced every January | 300 | 0.117 | 0.493 | 0.027 |

The error of the deciding rate is 0.020. "Dearer costs" is trading and holding cost paid half as high again and no holding cost received. The middle history, % a year of one side's money:

| Planted pattern | Price return | Fee and crossing cost | Holding cost | Net | Net from 2025 on |
| --- | ---: | ---: | ---: | ---: | ---: |
| none | -0.8 | 20.0 | 0.0 | -21.3 | -21.7 |
| 0.03, steady | 22.4 | 20.2 | 0.4 | 1.7 | 0.6 |
| 0.05, steady | 47.8 | 20.1 | 0.1 | 27.8 | 24.9 |
| 0.05, one part replaced in January 2025 | 40.2 | 20.2 | 0.2 | 19.3 | 11.0 |
| 0.05, one part replaced every January | 25.5 | 20.1 | 0.2 | 5.0 | -1.4 |

- The line, fixed before any rate was read: found in half the histories or more at 0.05, and in at most one in twenty at 0. Both hold. The second is easy to meet with costs on, so the rate without costs is the one that says the test is sound: 0.043, near the 0.05 it should be.
- An independent reader rebuilt the book coin by coin, changed later prices to show that earlier forecasts do not move, and found 35 of its own 60 histories at 0.05. It also found a stablecoin and a currency on the list. They were dropped and the list's figures rebuilt; the test ran before that, with the two on it in six of the ten quarters, one coin among about a hundred, and the reader measured the same count with and without them.
- The pattern is made of the model's own inputs, so 0.05 here is a pattern the model can see whole.
- The test trades at the close, not an hour later, and lets a removed contract drift to its sleeve's next turn. The reader put the two at 0.25 and 0.06 % a year.

## Inputs, and how far this reproduces

The fetched answers, the scripts and their outputs are kept on the workstation under `.local/three-ideas/design2/`, the made-up-data run and the shape file it read (`shells_paid.json`, from before two names left the list) under `.local/three-ideas/design/`, the older shape file (`panel_stats.json`) under `.local/three-ideas/checks/`, which have no custody copy. `pull_all.py`, `hourly_mark.py` and `minsize.py` fetch afresh, and the last reads the day it runs on; the others print their figures again from the kept files.

## The scripts

### `universe.py`

Every Kraken crypto perpetual alive in the window, from Tardis's instrument list, and whether the project's archive holds its USD spot pair. sha256 `30624d3c2ac7f26ae9a9c81b32bd92d96c9a394a54cded3ef1cb6774e22242b5`.

```python
# Every Kraken perpetual alive inside 2022-10-01..2026-03-31 (Tardis dates), removed ones included, and whether the USD spot archive covers it. Dates and counts only.
import json, re, zipfile, io, csv, datetime as dt, collections
from pathlib import Path
S = json.load(open('tardis_pf.json')); live = {c['base'] for c in json.load(open('../futures/contracts.json')).values()}; I = {i['symbol']: i for i in json.load(open('../futures/instruments.json'))}
W0, W1 = '2022-10-01', '2026-04-01'; alt = {'DOGE': 'XDG', 'BTC': 'XBT'}; BY_NAME = set('AUD EUR GBP CHF CAD JPY USDT USDC USDG USDD USDS USDE DAI PYUSD RLUSD TUSD UST USTC EURT EURC EURQ EURR GUSD BUSD FRAX FDUSD USD1 USAT MIM LUSD PAXG XAUT'.split()); NOT = {'xStocks', 'Equities', 'Commodities', 'Forex', 'Pre-IPO', 'Indices', 'Stablecoin'}
U = {}
for s in S:
    b, a, z = s['id'][3:-3], s['availableSince'][:10], s.get('availableTo', '9999')[:10]
    if a >= W1 or z <= W0 or I.get(s['id'], {}).get('category') in NOT or I.get(s['id'], {}).get('tradfi'): continue
    if b in BY_NAME: continue  # a removed contract has no category to be dropped by
    U[s['id']] = {'base': {'XBT': 'BTC'}.get(b, b), 'open': a, 'close': None if z == '9999' else z}
R = Path('/mnt/zhao-crypto/kraken-ohlcvt-updates'); files = [R / 'Kraken_OHLCVT.zip'] + sorted(p for p in R.glob('Kraken_OHLCVT_Q*.zip') if not re.search('Q[23]_2026', p.name)); print('archive files', [p.name for p in files])
want = {alt.get(u['base'], u['base']): k for k, u in U.items()}; D = collections.defaultdict(set)
for p in files:
    with zipfile.ZipFile(p) as f:
        for n in f.namelist():
            m = re.match(r'(?:.*/)?([A-Z0-9]+?)USD_1440\.csv$', n)
            if m and '__MACOSX' not in n and m.group(1) in want: D[want[m.group(1)]] |= {dt.datetime.fromtimestamp(int(float(r[0])), dt.UTC).date().isoformat() for r in csv.reader(io.TextIOWrapper(f.open(n)))}
for k, u in U.items():
    d = D[k]; hi = min(u['close'] or W1, W1); lo = max(u['open'], W0); span = (dt.date.fromisoformat(hi) - dt.date.fromisoformat(lo)).days
    u |= {'spot_first': min(d) if d else None, 'spot_last': max(d) if d else None, 'spot_days_alive': sum(lo <= x < hi for x in d), 'alive_days': span}
json.dump(U, open('universe.json', 'w'), indent=0)
E = {k: u for k, u in U.items() if u['close'] and u['close'] < W1}; print('perpetuals alive in the window', len(U), '| removed before its end', len(E)); n = lambda X, q: sum(u['alive_days'] > 0 and u['spot_days_alive'] >= q * u['alive_days'] for u in X.values())
print('with a USD spot file', sum(bool(u['spot_first']) for u in U.values()), 'of them removed', sum(bool(u['spot_first']) for u in E.values()), '| spot on 90 % of the days alive: all', n(U, .9), 'removed', n(E, .9))
print('removed, no USD spot file', sorted(u['base'] for u in E.values() if not u['spot_first']))
for y in range(2022, 2027):
    for m in (1, 4, 7, 10):
        q = f'{y}-{m:02d}-01'
        if W0 <= q < W1: X = [u for u in U.values() if u['open'] < q and (not u['close'] or u['close'] > q)]; print(q, 'alive', len(X), 'with spot', sum(bool(u['spot_first']) for u in X), 'of them later removed', sum(bool(u['spot_first'] and u['close']) for u in X), end=' ; ')
```

### `pull_all.py`

Fetches the hourly recorded cost and the hourly gap between contract and index. sha256 `d8dfe0d1250b9cf21de75df0e2e0859f3c705d7a4bd4ef24ee1f9ab8f44363de`.

```python
# Public data, for every perpetual with a USD spot file: hourly cost beyond mid at 1,000 USD and hourly gap to the index, over each contract's own life. No price kept.
import json, time, datetime as dt, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
U = {k: u for k, u in json.load(open('universe.json')).items() if u['spot_first']}; T0, T1 = 1664582400, 1775001600; old = json.load(open('../futures/cost.json'))
ts = lambda d: int(dt.datetime.fromisoformat(d + 'T00:00:00+00:00').timestamp())
def g(u):
    for k in range(6):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=45))
        except Exception as e: err = e; time.sleep(4 * (k + 1))
    return {'failed': str(err)[:80]}
def series(s, kind, a, z, read):
    rows, t, bad = {}, a, 0
    while t < z:
        e = min(t + 60 * 86400, z); r = g(f'https://futures.kraken.com/api/charts/v1/analytics/{s}/{kind}?since={t}&to={e}&interval=3600').get('result')
        if r is None: bad += 1; t = e; continue
        for i, k in enumerate(r['timestamp']):
            try: rows[k] = read(r['data'], i)
            except (TypeError, ValueError, KeyError, IndexError): rows[k] = None
        t = max(r['timestamp']) + 3600 if r.get('more') and r['timestamp'] and max(r['timestamp']) + 3600 > t else e
        time.sleep(0.05)
    return rows, bad
def slip(x, i):
    b, a = float(x['bid']['slippage_1k'][i]), float(x['ask']['slippage_1k'][i]); return round((a - b) / (a + b) * 1e4, 4) if a >= b > 0 else None
def one(k):
    u = U[k]; a, z = max(T0, ts(u['open'])), min(T1, ts(u['close']) if u['close'] else T1)
    c, b1 = ({h: v for h, v in old[k].items() if int(h) < T1}, 0) if k in old else series(k, 'slippage', max(a, 1685491200), z, slip)
    b, b2 = series(k, 'future-basis', a, z, lambda x, i: float(x['basis'][i])); print(k, 'cost hours', len(c), 'gap hours', len(b), 'failed spans', b1 + b2, flush=True); return k, c, b
with ThreadPoolExecutor(4) as ex: R = list(ex.map(one, U))
json.dump({k: c for k, c, _ in R}, open('cost_all.json', 'w')); json.dump({k: b for k, _, b in R}, open('gap_all.json', 'w')); print('done', time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
```

### `basis.py`

The list by quarter, its costs, and a first reading of the gap as funding (the gap over 8, which does not fit). sha256 `df47ac1bf2ba808bd60e88004c855d1460352d0fb6b62589b1103e66c6051d3b`.

```python
# The true list by quarter, its costs and its holding cost read off the futures-to-index gap, checked against Kraken's own funding. No signal, no return of any rule, no forward price.
import json, re, zipfile, io, csv, datetime as dt, collections
import numpy as np
U = {k: u for k, u in json.load(open('universe.json')).items() if u['spot_first']}; cost = json.load(open('cost_all.json')); gap = json.load(open('gap_all.json')); fund = json.load(open('../futures/funding.json'))
ts = lambda d: int(dt.datetime.fromisoformat(d + 'T00:00:00+00:00').timestamp()); D = dt.date; day = 86400
arr = lambda x: (np.array([int(k) for k, v in x.items() if v is not None]), np.array([v for v in x.values() if v is not None], float)); K, G = ({s: arr(x[s]) for s in U} for x in (cost, gap))
spot = json.load(open('spot_days.json')) if __import__('os').path.exists('spot_days.json') else None
if spot is None:
    from pathlib import Path
    alt = {'DOGE': 'XDG', 'BTC': 'XBT'}; want = {alt.get(u['base'], u['base']): k for k, u in U.items()}; X = collections.defaultdict(set); R = Path('/mnt/zhao-crypto/kraken-ohlcvt-updates')
    for p in [R / 'Kraken_OHLCVT.zip'] + sorted(p for p in R.glob('Kraken_OHLCVT_Q*.zip') if not re.search('Q[23]_2026', p.name)):
        with zipfile.ZipFile(p) as f:
            for n in f.namelist():
                m = re.match(r'(?:.*/)?([A-Z0-9]+?)USD_1440\.csv$', n)
                if m and '__MACOSX' not in n and m.group(1) in want: X[want[m.group(1)]] |= {int(float(r[0])) // day for r in csv.reader(io.TextIOWrapper(f.open(n)))}
    spot = {k: sorted(v) for k, v in X.items()}; json.dump(spot, open('spot_days.json', 'w'))
spot = {k: np.array(v) for k, v in spot.items() if k in U}; print('first recorded cost hour', dt.datetime.fromtimestamp(min(k[0].min() for k in K.values() if len(k[0])), dt.UTC), '| first gap hour', dt.datetime.fromtimestamp(min(g[0].min() for g in G.values() if len(g[0])), dt.UTC))
print('quarter | alive with spot, traded 81 of 90 days, cost known, kept at 20 bp (of them later removed; closing inside the quarter) | average cost 25/50/75 % | mean average cost | holding cost % a year off the gap: mean, 10/50/90 % of coins')
Q = {}
for y in range(2022, 2027):
    for m in (1, 4, 7, 10):
        s0 = D(y, m, 1)
        if not D(2022, 10, 1) <= s0 < D(2026, 4, 1): continue
        e = (s0 + dt.timedelta(95)).replace(day=1); a, z, z1 = ts((s0 - dt.timedelta(90)).isoformat()), ts(s0.isoformat()), ts(e.isoformat())
        al = [k for k, u in U.items() if u['open'] < s0.isoformat() and (not u['close'] or u['close'] > s0.isoformat())]; tr = [k for k in al if ((spot[k] >= a // day) & (spot[k] < z // day)).sum() >= 81]; L, C, kn = [], [], 0
        for k in tr:
            t, v = K[k]; w = (t >= a) & (t < z)
            if w.sum() < 720: w = np.arange(len(t)) < 2160 if s0 < D(2023, 10, 1) and len(t) >= 720 else None
            if w is None: continue
            kn += 1
            if np.median(v[w]) <= 20: L.append(k); C.append(v[w].mean())
        h = [G[k][1][(G[k][0] >= z) & (G[k][0] < z1)].clip(-.04, .04).mean() / 8 * 24 * 36500 for k in L if ((G[k][0] >= z) & (G[k][0] < z1)).sum() >= 240]
        rm = [k for k in L if U[k]['close']]; Q[f'{y}Q{(m - 1) // 3 + 1}'] = L; print(s0, '|', len(al), len(tr), kn, len(L), f"({len(rm)}; {sum(U[k]['close'] < e.isoformat() for k in rm)})", '|', np.round(np.quantile(C, (.25, .5, .75)), 1), '|', round(float(np.mean(C)), 1), '|', len(h), round(float(np.mean(h)), 1), np.round(np.quantile(h, (.1, .5, .9)), 1))
json.dump(Q, open('lists.json', 'w')); print('coins ever on the list', len(set().union(*Q.values())), 'of them since removed', sum(bool(U[k]['close']) for k in set().union(*Q.values())))
A, B, cm, per = [], [], [], []
for k in set(fund) & set(U):
    f = {int(dt.datetime.fromisoformat(t.replace('Z', '+00:00')).timestamp()): r for t, r in fund[k].items()}; t, v = G[k]; g = dict(zip(t.tolist(), v.clip(-.04, .04) / 8)); d = collections.defaultdict(list)
    for h, r in f.items():
        if h - 3600 in g and h < 1775001600: d[h // day].append((r, g[h - 3600]))
    x = np.array([np.sum(v, 0) for v in d.values() if len(v) >= 20])
    if len(x) < 60: continue
    A += x[:, 0].tolist(); B += x[:, 1].tolist(); per.append(np.corrcoef(x.T)[0, 1]); cm.append(x.mean(0) * 36500)
A, B, cm = np.array(A), np.array(B), np.array(cm); print('gap/8 against Kraken funding, 2025-12-10 to 2026-03-31:', len(cm), 'contracts', len(A), 'contract-days | daily correlation', round(float(np.corrcoef(A, B)[0, 1]), 3), 'median by contract', round(float(np.median(per)), 3), '| slope of funding on the gap', round(float(np.cov(A, B)[0, 1] / B.var()), 3), '| average % a year: funding', round(float(cm[:, 0].mean()), 1), 'gap', round(float(cm[:, 1].mean()), 1), '| by contract: correlation', round(float(np.corrcoef(cm.T)[0, 1]), 3), 'miss, median and 90 %, % a year', np.round(np.quantile(np.abs(cm[:, 0] - cm[:, 1]), (.5, .9)), 1))
```

### `gapfit.py`

How the gap relates to Kraken's own hourly funding where both exist: the slope that gives 1/24. sha256 `b3f77ce677b076a19a009cf686e9774bae6ffe740aa9dccf020b8937b3981d43`.

```python
# Why the gap misses the level of Kraken's funding. Funding and gaps only.
import json, datetime as dt, collections, numpy as np
gap = json.load(open('gap_all.json')); fund = json.load(open('../futures/funding.json')); r = {}
for k in set(fund) & set(gap):
    f = {int(dt.datetime.fromisoformat(t.replace('Z', '+00:00')).timestamp()): x for t, x in fund[k].items()}; g = {int(h): v for h, v in gap[k].items() if v is not None}
    out = []
    for lag in (0, 3600, 7200):
        p = np.array([(g[h - lag], f[h]) for h in f if h - lag in g and h < 1775001600])
        if len(p) < 1500: break
        out.append(np.corrcoef(p.T)[0, 1])
    else:
        p = np.array([(g[h - 3600], f[h]) for h in f if h - 3600 in g and h < 1775001600]); d = p[:len(p) // 24 * 24].reshape(-1, 24, 2).mean(1); b = np.polyfit(d[:, 0], d[:, 1], 1)
        r[k] = [*out, b[0], b[1] * 24 * 36500, np.median(p[:, 0]) * 1e4, np.median(p[:, 1]) * 8e4, p[:, 1].mean() * 24 * 36500, (abs(p[:, 0]) > .02).mean()]
x = np.array(list(r.values())); print('contracts', len(x)); lab = ['hourly corr lag 0h', 'lag 1h', 'lag 2h', 'daily slope (0.125 expected)', 'intercept % a year', 'median gap bp', 'median funding x8 bp', 'funding % a year', 'share of hours past 2 %']
for i, l in enumerate(lab): print(f'{l:32}', np.round(np.quantile(x[:, i], (.05, .25, .5, .75, .95)), 4))
for k in ('PF_XBTUSD', 'PF_ETHUSD', 'PF_SOLUSD', 'PF_ADAUSD', 'PF_PEPEUSD'): print(k, np.round(r.get(k, []), 4))
print('worst', sorted(((round(v[8], 3), k) for k, v in r.items()), reverse=True)[:6])
```

### `cost_paid.py`

What the listed coins cost inside the quarter against the 90 days before it. sha256 `8423f67fceef2fa0b60f26fca2d965dedf24d9a3121287e2883305bdd0c32ab4`.

```python
# Is the cost the made-up test charges (average over the 90 days before the quarter) what the same coins cost inside the quarter, over all hours and at 01:00 UTC? Costs only.
import json, datetime as dt, numpy as np, time
Q = json.load(open('lists.json')); U = json.load(open('universe.json')); C = json.load(open('cost_all.json')); D = dt.date
ts = lambda d: int(dt.datetime(d.year, d.month, d.day, tzinfo=dt.UTC).timestamp())
K = {s: (np.array([int(k) for k, v in C[s].items() if v is not None]), np.array([v for v in C[s].values() if v is not None], float)) for s in set().union(*Q.values())}
print('quarter | coins | average bp: 90 days before, in the quarter all hours, at 01:00, at 01:00 each hour capped at 200 bp | median by coin of in-quarter over before | coins above 20, above 40 bp at 01:00'); A = []
for q, L in Q.items():
    s0 = D(int(q[:4]), 3 * int(q[5]) - 2, 1)
    if s0 < D(2023, 10, 1): continue
    z, a, e = ts(s0), ts(s0 - dt.timedelta(90)), ts((s0 + dt.timedelta(95)).replace(day=1)); R = []
    for s in L:
        t, v = K[s]; b, i = (t >= a) & (t < z), (t >= z) & (t < e); o = i & (t % 86400 == 3600)
        if o.sum() >= 20: R.append((v[b].mean(), v[i].mean(), v[o].mean(), v[o].clip(0, 200).mean()))
    R = np.array(R); A.append(R.mean(0)); print(q, '|', len(R), '|', np.round(R.mean(0), 1), '|', round(float(np.median(R[:, 1] / R[:, 0])), 2), '|', int((R[:, 2] > 20).sum()), int((R[:, 2] > 40).sum()))
print('mean of quarters', np.round(np.mean(A, 0), 1)); print(time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
```

### `shells.py`

Each quarter's real coins as a made-up coin can borrow them: spread, cost, holding cost, co-movement. sha256 `45f5d2c04e4aa53bce08518a37824c4e9b3ba922f95cb33fd38590405afa5e8f`.

```python
# Per quarter, the real coins a made-up coin can borrow from: spread, average cost, daily holding cost (gap/24), sorted by spread. Inputs only: no signal, no forward return, no rule.
import json, time, datetime as dt, urllib.request, numpy as np, os
from concurrent.futures import ThreadPoolExecutor
Q = json.load(open('lists.json')); U = json.load(open('universe.json')); cost = json.load(open('cost_all.json')); gap = json.load(open('gap_all.json')); coins = sorted(set().union(*Q.values())); D = dt.date; day = 86400
ts = lambda d: int(dt.datetime(d.year, d.month, d.day, tzinfo=dt.UTC).timestamp())
def mark(s):
    for k in range(6):
        try: return s, {c['time'] // 86400000: float(c['close']) for c in json.load(urllib.request.urlopen(urllib.request.Request(f'https://futures.kraken.com/api/charts/v1/mark/{s}/1d?from=1664582400&to=1774915200', headers={'User-Agent': 'Mozilla/5.0'}), timeout=45))['candles']}
        except Exception: time.sleep(3 * (k + 1))
    return s, {}
if not os.path.exists('mark.json'):
    with ThreadPoolExecutor(4) as ex: json.dump(dict(ex.map(mark, coins)), open('mark.json', 'w'))
P = {s: {int(k): v for k, v in x.items()} for s, x in json.load(open('mark.json')).items()}; print('coins', len(coins), 'without mark prices', [s for s in coins if not P[s]])
out, pool = {}, []
for q, L in Q.items():
    s0 = D(int(q[:4]), 3 * int(q[5]) - 2, 1)
    if s0 < D(2023, 10, 1): continue
    e = (s0 + dt.timedelta(95)).replace(day=1); a, z, z1 = ts(s0 - dt.timedelta(90)), ts(s0), ts(e); dd = range(z // day, z1 // day); rows, M = [], []
    for s in L:
        last = ts(D.fromisoformat(U[s]['close'])) // day if U[s]['close'] else 10**9; p = np.array([P[s].get(d, np.nan) if d < last else np.nan for d in range(z // day - 1, z1 // day)]); r = p[1:] / p[:-1] - 1
        if np.isfinite(r).sum() < 45: continue
        if (r == 0).sum() > .25 * np.isfinite(r).sum(): print('  stale mark price, left out:', q, s); continue
        c = np.array([v for h, v in cost[s].items() if v is not None and a <= int(h) < z]); g = {int(h): v for h, v in gap[s].items() if v is not None and z <= int(h) < z1}
        f = np.array([np.mean(x) if len(x := [g[h] for h in range(d * day, (d + 1) * day, 3600) if h in g]) >= 12 else np.nan for d in dd]); f = np.where(np.isfinite(f), f, np.nanmean(f)) if np.isfinite(f).any() else np.zeros(len(dd))
        rows.append((float(np.nanstd(r)), float(c.mean()), f.clip(-.12, .12).tolist())); M.append(r)
    M = np.array(M).T; full = np.isfinite(M).all(0); K = np.corrcoef(M[:, full].T); n = int(full.sum()); rows.sort(key=lambda x: x[0]); sd = np.array([x[0] for x in rows]); h = np.array([np.mean(x[2]) for x in rows]) * 36500
    res = M[:, full] - M[:, full].mean(1, keepdims=True); pool.append((res / res.std(0)).ravel()); out[q] = {'coins': len(rows), 'corr': float((K.sum() - n) / (n * (n - 1))), 'sd': sd.tolist(), 'cost': [x[1] for x in rows], 'hold': [x[2] for x in rows]}
    w = len(rows) // 5; print(q, 'coins', len(rows), 'co-movement', round(out[q]['corr'], 2), 'spread 10/50/90 %', np.round(np.quantile(sd, (.1, .5, .9)), 3), 'average cost', round(float(np.mean(out[q]['cost'])), 1), 'bp, calm fifth', round(float(np.mean(out[q]['cost'][:w])), 1), 'wild fifth', round(float(np.mean(out[q]['cost'][-w:])), 1), '| holding % a year: all', round(float(h.mean()), 1), 'calm fifth', round(float(h[:w].mean()), 1), 'wild fifth', round(float(h[-w:].mean()), 1))
pool = np.concatenate(pool); pool = (pool - pool.mean()) / pool.std(); np.save('resid.npy', np.random.default_rng(7).permutation(pool)); json.dump(out, open('shells.json', 'w')); print('own moves', len(pool), 'kurtosis', round(float((pool ** 4).mean()), 1), 'skew', round(float((pool ** 3).mean()), 2), 'largest', round(float(pool.max()), 1))
```

### `paid.py`

Adds the cost at the hour of the trade and the days on which the no-trade rule blocks a coin. sha256 `32cb1588b216677c43ee26cadfd1f9aaa495b72c8310f5dc43449ce99b59ff00`.

```python
# Adds to each quarter's real coins, day by day, the cost at the hour of the trade and whether the hour before it allowed a trade. Costs only. Same coins and order as shells.py.
import json, datetime as dt, numpy as np, re
src = open('shells.py').read(); Q = json.load(open('lists.json')); U = json.load(open('universe.json')); C = json.load(open('cost_all.json')); J = json.load(open('shells.json')); P = {s: {int(k): v for k, v in x.items()} for s, x in json.load(open('mark.json')).items()}; D = dt.date; day = 86400; LINE = 40.0
ts = lambda d: int(dt.datetime(d.year, d.month, d.day, tzinfo=dt.UTC).timestamp()); print('quarter | coins | days blocked % | average bp charged on allowed days | all days | by coin: calm fifth, wild fifth | dearest coin')
for q, f in J.items():
    s0 = D(int(q[:4]), 3 * int(q[5]) - 2, 1); e = (s0 + dt.timedelta(95)).replace(day=1); z, z1 = ts(s0), ts(e); rows = []
    for s in Q[q]:
        last = ts(D.fromisoformat(U[s]['close'])) // day if U[s]['close'] else 10**9; p = np.array([P[s].get(d, np.nan) if d < last else np.nan for d in range(z // day - 1, z1 // day)]); r = p[1:] / p[:-1] - 1
        if np.isfinite(r).sum() < 45 or (r == 0).sum() > .25 * np.isfinite(r).sum(): continue
        c = C[s]; a = [c.get(str(d)) for d in range(z, z1, day)]; b = [c.get(str(d + 3600)) for d in range(z, z1, day)]; ok = [x is not None and x <= LINE and y is not None for x, y in zip(a, b)]
        rows.append((float(np.nanstd(r)), ok, [y if y is not None else 0.0 for y in b]))
    rows.sort(key=lambda x: x[0]); assert np.allclose([x[0] for x in rows], f['sd']); ok = np.array([x[1] for x in rows]); c = np.array([x[2] for x in rows]); f['ok'] = ok.tolist(); f['paid'] = c.tolist()
    by = np.array([c[i][ok[i]].mean() if ok[i].any() else np.nan for i in range(len(rows))]); w = len(rows) // 5; print(q, '|', len(rows), '|', round(100 * float((~ok).mean()), 1), '|', round(float(c[ok].mean()), 1), '|', round(float(c.mean()), 1), '|', round(float(np.nanmean(by[:w])), 1), round(float(np.nanmean(by[-w:])), 1), '|', round(float(np.nanmax(by)), 1))
json.dump(J, open('shells_paid.json', 'w'))
```

### `hourly_mark.py`

Whether the 01:00 UTC mark price exists for every listed coin and day. sha256 `0c8989d0f6fb64c6cf4667265e0f962a46108c30ba7b02c5d936bf5749a871a7`.

```python
# Can every listed coin be priced at 01:00 UTC? Coverage of Kraken's public hourly mark candles for listed contracts, removed ones first. Counts and dates only.
import json, time, datetime as dt, urllib.request
from concurrent.futures import ThreadPoolExecutor
Q = json.load(open('lists.json')); U = json.load(open('universe.json')); H = 3600; D = dt.date
ts = lambda d: int(dt.datetime(d.year, d.month, d.day, tzinfo=dt.UTC).timestamp())
qs = [q for q in Q if q >= '2023Q4']; need = {}
for q in qs:
    a = D(int(q[:4]), 3 * int(q[5]) - 2, 1); z = (a + dt.timedelta(95)).replace(day=1)
    for s in Q[q]: need.setdefault(s, []).append((ts(a), ts(z)))
def get(s, a, z):
    for k in range(6):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(f'https://futures.kraken.com/api/charts/v1/mark/{s}/1h?from={a}&to={z}', headers={'User-Agent': 'Mozilla/5.0'}), timeout=45))['candles']
        except Exception as e: err = e; time.sleep(3 * (k + 1))
    return []
def one(s):
    end = ts(D.fromisoformat(U[s]['close'])) if U[s]['close'] else 10**11; have = set(); want = set()
    for a, z in need[s]:
        z = min(z, end); t = a
        while t < z:
            e = min(t + 60 * 86400, z); have |= {c['time'] // 1000 for c in get(s, t, e)}; t = e; time.sleep(0.05)
        want |= {d + H for d in range(a, z, 86400)}
    miss = sorted(want - have); return s, U[s]['close'], len(want), len(miss), [time.strftime('%Y-%m-%d', time.gmtime(m)) for m in miss[:3] + miss[-2:]]
gone = [s for s in need if U[s]['close'] and U[s]['close'] < '2026-04-01']
with ThreadPoolExecutor(4) as ex: R = list(ex.map(one, sorted(need, key=lambda s: s not in gone)))
print('contracts', len(R), 'removed before 2026-04-01', len(gone), '| days wanted', sum(r[2] for r in R), 'missing 01:00 candle', sum(r[3] for r in R))
for r in R:
    if r[3]: print(r)
json.dump(R, open('hourly_mark.json', 'w')); print(time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
```

### `minsize.py`

Kraken's smallest orders against the orders the design would place. sha256 `38a13ffe8ac640312bcff837acc150630e5e68d35296969dedf794b2fc66a143`.

```python
# Smallest order on each coin of the newest list, against the orders the design would place. Kraken's public contract and ticker lists; no history, no rule.
import json, urllib.request, statistics as st, time
g = lambda p: json.load(urllib.request.urlopen(urllib.request.Request('https://futures.kraken.com/derivatives/api/v3/' + p, headers={'User-Agent': 'Mozilla/5.0'}), timeout=45))
I = {i['symbol']: i for i in g('instruments')['instruments']}; T = {t['symbol']: t for t in g('tickers')['tickers']}; L = json.load(open('lists.json'))['2026Q1']
R = {s: 10.0 ** -I[s]['contractValueTradePrecision'] * float(T[s]['markPrice']) for s in L if s in I and s in T and I[s].get('tradeable')}
print('listed 2026Q1', len(L), 'tradeable today', len(R), 'smallest order USD: median', round(st.median(R.values()), 2), 'largest', sorted(((round(v, 1), k) for k, v in R.items()), reverse=True)[:8])
for nav in (2500, 10000):
    per = 0.4 * nav / round(len(L) / 5); print('account', nav, '| whole position a coin', round(per), 'coins whose smallest order fits', sum(v <= per for v in R.values()), '| one sleeve', round(per / 7, 1), 'fits', sum(v <= per / 7 for v in R.values()))
m = I[L[0]].get('marginLevels') or I[L[0]].get('retailMarginLevels'); print(L[0], 'margin keys', [k for k in I[L[0]] if 'argin' in k], (m or [])[:1]); print(time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
```

### `planted_design2.py`

The made-up-data test of the exact design, run from `.local/three-ideas/design/`. Its arguments: strength, seed, histories, output file, then steady, once or yearly. sha256 `873c66c0da4d2be8edd832c2ffcf94f366080954e203db483532fadd7ea1b2b5`.

```python
# The futures check: can the planned ranking model find a known pattern in made-up data, traded and held as futures? plan.md fixes the choices.
# The exact design (choices.md) on made-up prices, from the corrected check: true lists, each made-up coin borrowing one real coin's spread, cost and holding cost.
# usage: planted_design.py <strength> <seed> <histories> <outfile> [steady|once|yearly]
import datetime as dt
import json
import sys

import numpy as np

IC, SEED, H, OUT = float(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
DRIFT = sys.argv[5] if len(sys.argv) > 5 else 'steady'
S = {int(k): v for k, v in json.load(open('../checks/panel_stats.json')).items()}
J = json.load(open(sys.argv[6] if len(sys.argv) > 6 else 'shells_paid.json')); pool = np.load('resid.npy')
rng = np.random.default_rng([SEED, int(IC * 1000), 99])
D0, D1 = dt.date(2020, 9, 1), dt.date(2026, 3, 31)
days = [D0 + dt.timedelta(i) for i in range((D1 - D0).days + 1)]
T, M, W, F = len(days), 170, 61, 24
yr = np.array([d.year for d in days]); lab = [f'{d.year}Q{(d.month - 1) // 3 + 1}' for d in days]
first = days.index(dt.date(2023, 10, 1)); start = days.index(dt.date(2021, 1, 1))
qs = sorted(set(lab)); qi = np.array([qs.index(x) for x in lab])
spot_n = {f'{y}Q{i + 1}': n for y in range(2021, 2027) for i, n in enumerate(S[y]['coins_by_quarter'])}

# the two lists, quarter by quarter: the spot list the model learns on, the futures list it is tested on; both from one slowly drifting popularity
memS = np.zeros((H, len(qs), M), bool); memF = np.zeros((H, len(qs), M), bool); pop = rng.standard_normal((H, M))
for k, x in enumerate(qs):
    o = np.argsort(-pop, 1)
    np.put_along_axis(memS[:, k], o[:, :spot_n.get(x, spot_n['2021Q1'])], True, 1)
    np.put_along_axis(memF[:, k], o[:, :J[x if x in J else '2023Q4']['coins']], True, 1)
    pop = 0.9 * pop + np.sqrt(1 - 0.81) * rng.standard_normal((H, M))
QS, QF = memS[:, qi].transpose(1, 0, 2), memF[:, qi].transpose(1, 0, 2)
u = rng.random((H, M))  # a coin's place, from calm to wild, fixed through time: each quarter it borrows the real coin at that place


def wide(q):
    return [q[0] * 0.85, *q, q[-1] * 1.25]


sd_q, rho_q, cost_q = [], [], []
for x in qs:
    f = J.get(x); y = max(2021, int(x[:4])); at = (u * (f or J['2023Q4'])['coins']).astype(int)
    sd_q.append(np.array(f['sd'])[at] if f else np.interp(u, [0, .1, .25, .5, .75, .9, 1], wide(S[y]['daily_sd_quartiles'])))
    rho_q.append(f['corr'] if f else S[y]['mean_correlation']); cost_q.append(np.array((f or J['2023Q4'])['cost'])[at] / 1e4)


def rankz(x, m):  # rank across the day's members, scaled to mean 0, sd 1; 0 outside the list
    r = np.argsort(np.argsort(np.where(m, x, np.inf), -1), -1).astype(float)
    n = m.sum(-1, keepdims=True)
    return np.where(m, (r - (n - 1) / 2) / np.sqrt((n * n - 1) / 12), 0.0)


def features(L, V, A, X):  # L log price, V log volume, last axis the trailing 61 days; A wicks; X the day's returns over the window
    d = np.diff(L, axis=-1)
    dv = np.diff(V, axis=-1)
    s20 = d[..., -20:].std(-1) + 1e-9
    s60 = d.std(-1) + 1e-9
    f = [(L[..., -1] - L[..., -1 - k]) / (s20 * np.sqrt(k)) for k in (1, 3, 5, 10, 20, 60)]
    for k in (10, 20, 60):
        w = L[..., -k:]
        lo, hi = w.min(-1), w.max(-1)
        f.append((L[..., -1] - lo) / (hi - lo + 1e-9))
    f += [(L[..., -1] - L[..., -k:].mean(-1)) / s20 for k in (10, 60)]
    f += [d[..., -5:].std(-1) / s60, s20]
    x = np.arange(20) - 9.5
    w = L[..., -20:] - L[..., -20:].mean(-1, keepdims=True)
    f.append((w @ x) ** 2 / ((x @ x) * (w * w).sum(-1) + 1e-12))
    f.append((d[..., -20:] > 0).mean(-1))
    g = dv[..., -20:]
    f.append(g.sum(-1) / (np.abs(g).sum(-1) + 1e-9))
    f.append(V[..., -5:].mean(-1) - V.mean(-1))
    f.append(V[..., -20:].std(-1))
    def corr(a, b):
        a, b = a - a.mean(-1, keepdims=True), b - b.mean(-1, keepdims=True)
        return (a * b).sum(-1) / (np.sqrt((a * a).sum(-1) * (b * b).sum(-1)) + 1e-12)
    f += [corr(d[..., -20:], g), corr(L[..., -20:], V[..., -20:])]
    a = np.abs(d[..., -20:]) * np.exp(V[..., -20:] - V[..., -1:])
    f.append(a.std(-1) / (a.mean(-1) + 1e-12))
    f.append(L[..., -20:].argmax(-1).astype(float))
    f += [A[..., 0] / s20, A[..., 1] / s20]
    return f



def run(k_h, seed, full=True):
    """One pass; k_h the daily strength per history. Returns the inputs ranked over each list, plain returns, the hidden signal."""
    g = np.random.default_rng(seed)
    L = np.zeros((H, M, W)); V = np.zeros((H, M, W))
    XS, XF = (np.zeros((T, H, M, F), np.float32) for _ in range(2)) if full else (None, None)
    R = np.zeros((T, H, M)); Sg = np.zeros((T, H, M), np.float32)
    h = np.zeros((H, 1)); lv = np.zeros((H, M)); s = np.zeros((H, M))
    for t in range(-W, T):
        q = qi[max(t, 0)]; sd = sd_q[q]; rho = rho_q[q]
        h = 0.9 * h + 0.3 * np.sqrt(1 - 0.81) * g.standard_normal((H, 1)); vol = np.exp(h - 0.09)
        mk = g.standard_t(8, (H, 1)) / np.sqrt(8 / 6); own = pool[g.integers(0, len(pool), (H, M))]
        p = np.clip(sd * (np.sqrt(rho) * vol * mk + np.sqrt(1 - rho) * (vol * own + k_h[:, None] * s)), -0.9, 5.0)
        r = np.log1p(p)
        lv = 0.8 * lv + 0.35 * g.standard_normal((H, M)) + 0.15 * (np.abs(r) / sd - 0.8)
        L = np.concatenate([L[..., 1:], (L[..., -1] + r)[..., None]], -1)
        V = np.concatenate([V[..., 1:], lv[..., None]], -1)
        wick = g.exponential(1, (H, M, 2)) * sd[..., None] * 0.4
        if t < 0:
            continue
        f = features(L, V, wick, None); U = QS[t] | QF[t]
        if full:
            XS[t] = np.stack([rankz(x, QS[t]) for x in f], -1)
        if full and t >= first - 1:
            XF[t] = np.stack([rankz(x, QF[t]) for x in f], -1)
        y = yr[t] - 2020; fa = np.take_along_axis(np.stack(f, 1), pick[:, y][:, :, None], 1)
        raw = (rankz(fa, U[:, None, :]) * sign[:, y][:, :, None]).sum(1)
        n = U.sum(-1, keepdims=True); mu = raw.sum(-1, keepdims=True) / n
        s = np.where(U, (raw - mu) / (np.sqrt((np.where(U, raw - mu, 0) ** 2).sum(-1, keepdims=True) / n) + 1e-9), 0.0)
        R[t] = p; Sg[t] = s
    return XS, XF, R, Sg


def fwd5(R, Q):  # next five days' plain return relative to the list
    c = np.concatenate([np.zeros((1, *R.shape[1:])), np.cumsum(np.log1p(R), 0)])
    y = np.full(R.shape, np.nan); y[:-5] = np.exp(c[6:] - c[1:-5]) - 1
    return y - np.where(Q, y, 0).sum(-1, keepdims=True) / Q.sum(-1, keepdims=True)


def ic(P, R):  # mean daily rank correlation with the next five days, over the futures list and the test window
    y = fwd5(R, QF)
    return np.stack([(rankz(P[i], QF[i]) * rankz(y[i], QF[i])).sum(-1) / QF[i].sum(-1) for i in range(first, T - 6)]).mean(0)


pick = np.repeat(np.stack([rng.choice(F, 3, replace=False) for _ in range(H)])[:, None], 7, 1)  # the pattern's three parts and their signs, by year from 2020
sign = np.repeat(rng.choice([-1.0, 1.0], (H, 3))[:, None], 7, 1); noise = int(rng.integers(2**31))
for y in {'steady': [], 'once': [5], 'yearly': [2, 3, 4, 5, 6]}[DRIFT]:
    for hh in range(H):
        j = int(rng.integers(3)); new = int(rng.choice([z for z in range(F) if z not in pick[hh, y]]))
        pick[hh, y:, j] = new; sign[hh, y:, j] = rng.choice([-1.0, 1.0])


def pattern_ic(k, seed):
    _, _, R, Sg = run(k, seed, False)
    return ic(Sg, R)


k = np.zeros(H)
if IC > 0:  # the daily strength at which the pattern adds IC to the true 5-day rank correlation, over four other draws of the same world
    other = [noise + 1 + z for z in range(4)]; base = [pattern_ic(k, z) for z in other]; k = np.full(H, IC * 0.7)
    for _ in range(3):
        added = np.mean([pattern_ic(k, z) - b for z, b in zip(other, base)], 0); k = k * np.clip(IC / np.maximum(added, IC / 4), 0.4, 2.5)
XS, XF, R, Sg = run(k, noise); true = ic(Sg, R); own_base = pattern_ic(np.zeros(H), noise) if IC > 0 else true

Y = fwd5(R, QS); sd20 = np.full(R.shape, np.nan)
for t in range(20, T):
    sd20[t] = np.log1p(R[t - 19:t + 1]).std(0)
Yt = np.clip(Y / (sd20 + 1e-9), -8, 8); P = np.zeros(R.shape, np.float32)
cuts = [first, *[days.index(dt.date(y, 1, 1)) for y in (2024, 2025, 2026)], T]
for a, b in zip(cuts, cuts[1:]):
    for hh in range(H):
        m = QS[start:a - 5, hh]; x = XS[start:a - 5, hh][m].astype(float); z = Yt[start:a - 5, hh][m]
        w = np.linalg.solve(x.T @ x + 0.1 * len(x) * np.eye(F), x.T @ (z - z.mean()))
        lo = a - 1 if a == first else a; P[lo:b, hh] = XF[lo:b, hh] @ w

hold = np.zeros(R.shape); paid = np.zeros(R.shape); ok = np.ones(R.shape, bool)  # the borrowed coin's own holding cost, cost at the hour of the trade and whether it may be traded, day by day
for t in range(first, T):
    f = J[lab[t]]; hold[t] = np.array(f['hold'])[(u * f['coins']).astype(int), (days[t] - dt.date(days[t].year, 3 * ((days[t].month - 1) // 3) + 1, 1)).days]
    at = (u * f['coins']).astype(int); nxt = min((days[t] - dt.date(days[t].year, 3 * ((days[t].month - 1) // 3) + 1, 1)).days + 1, len(f['ok'][0]) - 1)  # traded one hour into the next day
    paid[t] = np.array(f['paid'])[at, nxt] / 1e4; ok[t] = np.array(f['ok'])[at, nxt]


def book(target):  # seven sleeves, one renewed at each close; per day and history: plain return, money traded, own crossing cost, holding cost
    w = np.zeros((7, H, M)); o = np.zeros((4, T - first, H))
    for i, t in enumerate(range(first, T)):
        o[0, i] = (w * R[t]).sum(-1).mean(0); o[3, i] = (w * hold[t]).sum(-1).mean(0)
        w = w * (1 + R[t]); n = np.where(ok[t], target(t), w[t % 7]); d = np.abs(n - w[t % 7]) / 7
        o[1, i] = d.sum(-1); o[2, i] = (d * paid[t]).sum(-1); w[t % 7] = n
    return o


def fifth(score, short):
    def f(t):
        m = QF[t]; n = np.maximum(1, np.round(m.sum(-1) / 5)).astype(int)[:, None]
        hi = np.argsort(np.argsort(-np.where(m, score[t], -np.inf), -1), -1) < n
        lo = np.argsort(np.argsort(np.where(m, score[t], np.inf), -1), -1) < n
        return (hi.astype(float) - lo if short else hi.astype(float)) / n
    return f


def tstat(d):  # mean over its error with 10 days of carry-over (Bartlett weights)
    e = d - d.mean(0); n = len(d); v = (e * e).sum(0)
    for j in range(1, 11):
        v = v + 2 * (1 - j / 11) * (e[j:] * e[:-j]).sum(0)
    return d.mean(0) / np.sqrt(v) * n


res = {'ic': IC, 'seed': SEED, 'drift': DRIFT, 'added_ic': (true - own_base).tolist(), 'model_ic': ic(P, R).tolist()}
o = book(fifth(P, True)); half = days.index(dt.date(2025, 1, 1)) - first; ones = np.ones(H, bool)
tr = 5e-4 * o[1] + o[2]; net = o[0] - tr - o[3]; worse = o[0] - 1.5 * tr - np.maximum(o[3], 0) * 1.5 - np.minimum(o[3], 0) * 0
res |= {k: v.tolist() for k, v in {'bare': tstat(o[0]), 't': tstat(net), 't_stress': tstat(worse), 'net_2025on': net[half:].mean(0) * 365, 'net': net.mean(0) * 365, 'gross': o[0].mean(0) * 365, 'trade': tr.mean(0) * 365, 'hold': o[3].mean(0) * 365, 'traded': o[1].mean(0) * 365, 'sd': net.std(0) * 365 ** .5}.items()}
eq = np.cumsum(net, 0) * 0.4; res['drawdown'] = (np.maximum.accumulate(eq, 0) - eq).max(0).tolist(); json.dump(res, open(OUT, 'w'))
```

### `read_design.py`

Reads that test's output files. sha256 `24d9bab703c0bfd4d072cce577dffae5c464b6726e94e3d1bb587ee6b436bc32`.

```python
# Reads simd/. Written before any pass rate of the design was read. The line that decides: found at 0.05, steady, 0.5 or more; false at 0, 0.05 or less. The rest is shown.
import collections, glob, json, math, statistics as st
G = collections.defaultdict(lambda: collections.defaultdict(list)); files = sorted(glob.glob('simd/*.json'))
for f in files:
    d = json.load(open(f)); g = G[(d['drift'], d['ic'])]
    for k, v in d.items():
        if isinstance(v, list): g[k] += v
print('files', len(files), 'histories', sum(len(g['t']) for g in G.values()))
rate = lambda v: sum(x > 1.645 for x in v) / len(v)
for key in sorted(G, key=str):
    g = G[key]; n = len(g['t']); p = rate(g['t'])
    print(key, 'n', n, '| FOUND', round(p, 3), '+-', round(math.sqrt(p * (1 - p) / n), 3), '| no costs', round(rate(g['bare']), 3), '| costs and holding half as dear again', round(rate(g['t_stress']), 3), '| finite', all(map(math.isfinite, g['t'])))
    m = {k: round(100 * st.median(g[k]), 1) for k in ('gross', 'trade', 'hold', 'net', 'net_2025on', 'sd', 'drawdown')}
    print('   median, % a year at 1.0 a side (drawdown: % of NAV at 0.4):', m, '| at 0.4 a side net', round(0.4 * m['net'], 1), 'after 26.375 % tax', round(0.4 * m['net'] * (1 - .26375 * (m['net'] > 0)), 1), '| money traded, times a year', round(st.median(g['traded']), 0), '| adds', round(st.mean(g['added_ic']), 4), 'model', round(st.mean(g['model_ic']), 4))
```
