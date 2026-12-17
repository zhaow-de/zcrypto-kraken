# The coin-ranking trial's checks

The scripts and figures behind `docs/specs/00180-coin-ranking-trial-design.md`: which Kraken perpetuals could have been ranked and when, what they cost to trade and hold, and how often the design finds a pattern planted in made-up prices. Read on 2026-12-16 from public endpoints and the project's archive of Kraken's daily files. No signal was formed on real prices and no return of any rule on them was computed.

## The list, its costs and its prices

The table by quarter is in the spec's *The measured basis*. Beside it, from the same runs:

- Alive in the window: 463 crypto perpetuals, 162 of them removed before 2026-04-01. 118 have no USD spot file: 70 of the 162 and 48 of the 301 others.
- Listed coin-days from 2023-10-01 to 2026-03-31: 98,304, of which 28,204 (28.7 %) belong to contracts Kraken has since removed.
- Cost a side of the listed coins, mean of the ten quarters from 2023Q4: 12.3 bp over the 90 days before the quarter, 24.4 inside it, 25.0 at 01:00 UTC inside it, 14.1 when no hour counts above 200. On the coins and days the trial would trade, the no-trade rule brings the 01:00 cost from 20.7 to 11.6 bp, and to 8.6 to 13.8 by quarter.
- Mark prices: 122 of the 98,304 listed coin-days repeat the day before's daily mark exactly, 115 of them `PF_FETUSD` during its merger.
- The 01:00 UTC mark price is missing on 66 listed coin-days, all `PF_FETUSD`, 2024-07-27 to 2024-09-30. `hourly_mark.py` printed 92, because the service answers a request that ends inside a gap with nothing at all; asking for every missing hour again in pieces of a day gained none.
- The close of day `d` against the 01:00 UTC mark prices of `d`, `d + 1` and `d + 2`, 23 hours, one hour and 25 hours away (`clock_quarters.py`): over all ten quarters together every one of the 195 coins stands, by its middle day, nearest the price one hour later. By quarter one coin of 86 to 122 read does not, `PF_FETUSD` in 2024Q3, on the 24 days before its price went missing, when it stood still at costs that forbid a trade. With one quarter's closes taken a day early or a day late, every coin read in that quarter stands off, and over all ten together 0 to 15 of 195 do; with all of 2024 or of 2025, 57 to 75. So the spec asks the question of each quarter.
- Spot bars: 490 listed coin-days have none, in eight coin-quarters, because the archive lacks the last quarter of a dropped pair. `counts.py` adds up only coin-quarters that lack ten bars or more; six others lack 11 between them (`PF_AGLDUSD` seven, and `PF_XBTUSD`, `PF_UNFIUSD`, `PF_YGGUSD` and `PF_COOKIEUSD` one each), so the whole count is 501. Bitcoin's is 2024-03-31, missing from both archive files that cover it.
- Four archive names end in `USD` without being priced in it: `ETHPY`, `XBTPY` (against PYUSD), `XRPRL` (against RLUSD) and `XBTA` (against AUSD), by Kraken's pair list of 2026-12-17. None meets the learning list's rule in any quarter from 2021Q1 to 2026Q1, so no length below counts one.
- The learning list's length by quarter, 2021Q1 to 2026Q1: 26, 46, 51, 60, 76, 61, 60, 47, 41, 60, 50, 40, 70, 96, 72, 61, 105, 93, 100, 114, 117.
- Funding against the gap between contract and index, 130 contracts where both exist: middle daily slope 0.0425, against 1/24 = 0.0417. Kraken's help page describes an eighth; an eighth does not fit. Single contracts can be far off.
- Kraken's funding export, fetched at 2026-12-16T23:04Z on the owner's word, 109,980,750 bytes: 480 contracts to 2026-02-01 00:00 UTC, all 195 ever listed and all 80 since removed among them, 93.46 % of the 2,359,296 listed coin-hours, and 97.36 % of those of contracts since removed. With the public service's answers, which begin on 2025-12-10, 99.83 %. On 180,776 hours both hold, every number is the same.

## How often the design finds a planted pattern, and how often it finds one that is not there

Each made-up history has made-up coins on lists within four coins of the real lengths, each coin borrowing one real coin's spread, daily cost, untradable days and holding cost for the quarter. A hidden pattern, three of the 24 inputs with random signs, moves the next day's returns. Its strength is the rank correlation with the next five days' return that it adds over the same draws without it. The design then runs whole: yearly fits, seven sleeves, the hour's delay, all costs, the closing trades, and both of the spec's conditions. "Trend" is how much the average coin rises or falls a year, through the learning years and the test alike. Seeds 7000 to 7329, ten histories a seed.

| Planted pattern | Histories | Both conditions | First alone | First, without costs | First, dearer costs |
| --- | ---: | ---: | ---: | ---: | ---: |
| none | 600 | 0.000 | 0.003 | 0.038 | 0.000 |
| none; trend -50 % | 300 | 0.000 | 0.070 | 0.223 | 0.017 |
| none; trend +50 % | 300 | 0.000 | 0.053 | 0.147 | 0.020 |
| none; trend -100 % | 200 | 0.010 | 0.335 | 0.540 | 0.190 |
| none; trend +100 % | 200 | 0.005 | 0.410 | 0.615 | 0.215 |
| 0.03, steady | 300 | 0.057 | 0.063 | 0.383 | 0.017 |
| 0.05, steady | 600 | 0.570 | 0.593 | 0.873 | 0.268 |
| 0.05, steady; trend -50 % | 200 | 0.490 | 0.575 | 0.845 | 0.315 |
| 0.05, steady; trend +50 % | 200 | 0.565 | 0.645 | 0.930 | 0.290 |
| 0.05, one of three parts replaced in January 2025 | 300 | 0.367 | 0.387 | 0.757 | 0.127 |
| 0.05, one of three parts replaced every January | 300 | 0.103 | 0.130 | 0.447 | 0.037 |

The error of the rate at 0.05 without a trend is 0.020. "Dearer costs" is trading cost half as high again, and the book's net holding cost of the day half as high again when paid and nothing when received; counted coin by coin it is far harder (below). The middle history, % a year of one side's money, and its largest fall from a peak in % of NAV at the spec's size:

| Planted pattern | Price return | Fee and crossing cost | Holding cost | Net | Net without the market's part | Largest fall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| none | -0.3 | 20.5 | 0.1 | -20.8 | -20.3 | 31.7 |
| none; trend -50 % | 15.8 | 18.3 | 1.8 | -3.9 | -20.3 | 27.1 |
| none; trend +50 % | 10.3 | 19.0 | -1.6 | -7.1 | -18.1 | 27.1 |
| none; trend -100 % | 48.3 | 15.0 | 2.3 | 30.4 | -18.0 | 22.4 |
| none; trend +100 % | 56.6 | 15.6 | -2.8 | 43.4 | -13.2 | 21.0 |
| 0.03, steady | 19.2 | 20.6 | 0.3 | -0.9 | 0.2 | 19.2 |
| 0.05, steady | 48.7 | 20.5 | 0.1 | 27.3 | 26.9 | 10.3 |
| 0.05, steady; trend -50 % | 53.6 | 19.4 | 1.1 | 32.1 | 23.5 | 12.4 |
| 0.05, steady; trend +50 % | 56.0 | 20.1 | -1.0 | 35.4 | 27.6 | 11.8 |
| 0.05, one of three parts replaced in January 2025 | 38.8 | 20.3 | 0.1 | 18.1 | 18.7 | 11.7 |
| 0.05, one of three parts replaced every January | 21.5 | 20.3 | 0.1 | -0.4 | 2.6 | 17.6 |

- The line was written down before any rate of this form was read: both conditions met in half the histories or more at strength 0.05 without a trend, and in at most one in twenty with nothing planted, in every market tried.
- Both hold: 0.570 at 0.05, and 0.000 to 0.010 with nothing planted, 3 of 1,600 histories in all. In a market falling 50 % a year the rate at 0.05 is 0.490, under a half; that row was fixed beforehand as one that decides nothing.
- **What the design quotes from the same run.** Net at the spec's size, the middle history at 0.05: 10.9 % of NAV a year over all 600, 15.2 over the 342 that pass. Their largest fall from a peak goes past 7.5, 11 and 15 % in 70, 45 and 25 % of all, and in 52, 23 and 7 % of those that pass. The smaller of the two test values has a median of 1.82 over 2.5 years, so an even chance takes 2.0 years.
- **The chance of a pass**, from one reader's odds (0.05 in 7 of 100 worlds, 0.03 in 18, none in 75): 0.07 × 0.570 + 0.18 × 0.057 + 0.75 × 0.002 = 0.052, 1 in 19; with the rates of a pattern a third of which is replaced every January (0.103, and 0.03 scaled alike), 0.011, 1 in 95.
- **Why there are two conditions.** The form before this one had the first alone, and a made-up market with no trend. An independent reader gave the market a trend and found that empty histories then pass far more often than one in twenty: the model learns that wild coins do worse, shorts them, and a falling market pays. The second condition takes the market's part out.
- **Where the second condition can fail.** It takes out one lean a year. The last reader built 30 other kinds of empty market, 2,800 histories, and none passed above 1.3 %; then markets whose trend turns while coins follow the market by very different amounts. Passing with nothing planted: 2 of 480 at 200 % a year, turning every three to eight months; 16 of 400 at 300 %, every four to five months; 18 of 240 at 300 % after 500 % in the learning years, 67 of 240 at 400 %. Letting the slope also change with the market's last 20 and 60 days cuts the last two to under 1 %. That slope was tried after the failure was seen, so the spec shows it and does not test it.
- **What the second condition costs.** Of the histories at 0.05 that hold the first condition it turns away 14 of 356 without a trend and, by the table, 15 and 12 in 100 at a 50 % fall and rise; in a market falling 100 % a year it was 26 of 63, 41 %, in a run of the last reader's own that the table does not hold.
- **What the model finds of a planted pattern.** 0.05 is what the pattern adds to the rank correlation; the model has to learn the pattern first. The rank correlation of its own forecasts over the 600 histories at 0.05 without a trend has a median of 0.044, half of them between 0.032 and 0.055, and runs from -0.023 to 0.092; over the 600 with nothing planted the median is 0.000. A trend moves it too: 0.061 at a 50 % fall, 0.032 at a 50 % rise, and 0.066 in a 100 % fall with nothing planted.
- **Funding and costs, coin by coin** (`planted_side.py`, 0.05, seeds 7000 to 7015, 160 histories, each with the same test value as the kept run). The first condition holds in 101; with no coin's receipts counted, in 20; with trading cost and every coin's payment half as high again and no receipts, in 2. At the spec's size the middle history pays 9.2 % of NAV a year and receives 9.1.
- **Funding tied to the picks.** In the first futures form that stood (1,000 histories, 0.05), funding dearer by 5 % a year for each standard step of the previous day's forecast, shorts paying too, took the found rate from 0.537 to 0.325.
- **The last reader wrote the book and the test again**, coin by coin, from the spec: on six histories the largest daily difference is 9e-16 and both test values agree. Its scripts and report are kept under `design2/last-read/`.
- **The forms tried.** On spot the idea failed its line (found 0.458). As futures, the first form that stood gave 0.537 for this book and 0.483, a fail, for buying alone. The form before this one, one condition and the same costs, gave 0.570. It rests on the no-trade rule, which was added when the true costs were seen and before its rate was read; the second reader measured, on that form, 0.28 without it and 0.58 with it on 120 histories.
- Two readers rebuilt parts of it independently: the book coin by coin; later prices changed to show that earlier forecasts do not move; and a bar used one day too early, which passes on 40 of 40 histories with nothing in them.
- The pattern is made of the model's own inputs, so 0.05 here is a pattern the model can see whole.
- The test says whether a pattern could be seen. It says nothing about whether one exists.

## Where the outside statements come from

Read on 2026-12-16 and 2026-12-17.

- **Kraken's futures for European clients, 2025-05-20**: Kraken's own release, businesswire.com/news/home/20250520169459, and its post, blog.kraken.com/news/euro-reg-futures.
- **The contract dates' licence**: Tardis's terms of service, docs.tardis.dev/legal/terms-of-service. Clause 9.2 bars passing the data on, in whole or in part; clause 9.3 allows statistics and research reports made from it, which is what the counts here are.
- **The early project's tests**: the public repository `zhaow-de/zcrypto` at `1b40702b752c`: `docs/iterations-history.md`, entry iter-22 ("the first-class L/S strategy should not be built"), and the phase-one summary's Table 5.2 for the four yearly Sharpe figures.
- **Rank correlations in public tests, 0.06 to 0.11**: github.com/derinteke/crypto-cross-sectional-forecasting (30 Binance coins; a ridge 0.111 one day ahead, 0.087 on the fifth day by itself; return to risk 1.10 a year before costs and -0.06 after 15 bp a side); Cakici and others, 2022 working paper, Table 3 (574 coins, a week ahead, a plain linear model 0.072); CrowdCent's tutorial and leaderboard (about 170 perpetuals, ten days ahead, 0.063 to 0.115).
- **The closest public book's short side, about -30 % a year**: github.com/ayushk2s/crypto-momentum-survivorship-audit-CRYPTO_XSMOM-, `docs/PAPER.md`: plain momentum on the top 30 Binance perpetuals, removed ones kept, seven daily sleeves, 2021-01 to 2026-03: -29.6 %.

## Inputs, and how far this reproduces

The fetched answers, the scripts and their outputs are kept on the workstation under `.local/three-ideas/`: `design2/` for these scripts and the made-up-data run, `futures/` for the contract list, the instrument list and the first cost and funding pulls, `raw/` for the files the freeze reads, with their hashes in `inputs.sha256`, `checks/` for the shape file (`panel_stats.json`). They have no custody copy. `tardis_pf.json` is the `PF_` part of the answer of `api.tardis.dev/v1/exchanges/cryptofacilities`, whose terms bar passing the data on, so counts alone stand here. `pull.py`, `pull_all.py`, `pull_removed.py`, `pull_mark.py`, `fill_mark.py`, `hourly_mark.py` and `minsize.py` fetch afresh, and the last reads the day it runs on; the others print their figures again from the kept files.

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

### `paid_final.py`

Adds, day by day, whether the coin may be traded, the cost at the hour of the trade, and whether its contract is gone. sha256 `683c8e656ed61ba7843214ea4bfb36c79de0911c97d28a485f2ae76c167eb8db`.

```python
# Each quarter's real coins, day by day: may it be traded (cost an hour before known and 40 bp or less, price there and not standing still), what the trade's own hour costs (40 bp if unrecorded), is the contract gone. Costs and dates only.
import json, datetime as dt, numpy as np
Q = json.load(open('lists.json')); U = json.load(open('universe.json')); C = json.load(open('cost_all.json')); J = json.load(open('shells.json')); P = {s: {int(k): v for k, v in x.items()} for s, x in json.load(open('mark.json')).items()}; D = dt.date; day = 86400; LINE = 40.0
ts = lambda d: int(dt.datetime(d.year, d.month, d.day, tzinfo=dt.UTC).timestamp()); print('quarter | coins | coin-days not traded % | average bp charged when traded | the same coins and days without the rule')
for q, f in J.items():
    s0 = D(int(q[:4]), 3 * int(q[5]) - 2, 1); e = (s0 + dt.timedelta(95)).replace(day=1); z, z1 = ts(s0), ts(e); rows = []
    for s in Q[q]:
        last = ts(D.fromisoformat(U[s]['close'])) // day if U[s]['close'] else 10**9; dd = range(z // day, z1 // day); p = np.array([P[s].get(d, np.nan) if d < last else np.nan for d in range(z // day - 1, z1 // day)]); r = p[1:] / p[:-1] - 1
        if np.isfinite(r).sum() < 45 or (r == 0).sum() > .25 * np.isfinite(r).sum(): continue
        c = C[s]; a = [c.get(str(d * day)) for d in dd]; b = [c.get(str(d * day + 3600)) for d in dd]; gone = [d >= last for d in dd]; still = [d not in P[s] or P[s][d] == P[s].get(d - 1) for d in dd]
        rows.append((float(np.nanstd(r)), [x is not None and x <= LINE and not g and not h for x, g, h in zip(a, gone, still)], [y if y is not None else LINE for y in b], gone, [y is not None and not g for y, g in zip(b, gone)]))
    rows.sort(key=lambda x: x[0]); assert np.allclose([x[0] for x in rows], f['sd']); ok, c, gone, known = (np.array([x[i] for x in rows]) for i in (1, 2, 3, 4)); f |= {'ok': ok.tolist(), 'paid': c.tolist(), 'gone': gone.tolist()}
    print(q, '|', len(rows), '|', round(100 * float((~ok).mean()), 1), '|', round(float(c[ok].mean()), 1), '|', round(float(c[known].mean()), 1))
json.dump(J, open('shells_final.json', 'w'))
```

### `counts.py`

Coin-days, those of contracts since removed, marks that stand still, spot bars missing, contracts left out. sha256 `142425577000ab8f8070f50984b6597c65dd727d36b4954a96579ff69e80f387`.

```python
# Counts over the list by quarter: coin-days, those of contracts since removed, marks that stand still, spot bars missing, and contracts left out for want of a spot file. Dates and counts only.
import json, datetime as dt
Q = json.load(open('lists.json')); U = json.load(open('universe.json')); P = {s: {int(k): v for k, v in x.items()} for s, x in json.load(open('mark.json')).items()}; X = {k: set(v) for k, v in json.load(open('spot_days.json')).items()}; D = dt.date; e0 = D(1970, 1, 1)
tot = gone = 0; still = {}; miss = {}; lead = {}
for q in Q:
    if q < '2023Q4': continue
    a = D(int(q[:4]), 3 * int(q[5]) - 2, 1); e = (a + dt.timedelta(95)).replace(day=1); n = r = 0
    for s in Q[q]:
        z = min(e, D.fromisoformat(U[s]['close'])) if U[s]['close'] else e; days = range((a - e0).days, (z - e0).days); n += len(days); r += len(days) * bool(U[s]['close'])
        k = sum(d in P[s] and d - 1 in P[s] and P[s][d] == P[s][d - 1] for d in days); m = sum(d not in X[s] for d in days)
        if k: still[s] = still.get(s, 0) + k
        if m >= 10: miss[f'{s} {q}'] = m
    tot += n; gone += r; lead[q] = round(100 * r / n)
print('listed coin-days', tot, '| of contracts since removed', gone, f'{100 * gone / tot:.1f} %', lead); print('unchanged daily marks', sum(still.values()), still); print('spot bars missing while listed', sum(miss.values()), miss)
R = [u for u in U.values() if u['close'] and u['close'] < '2026-04-01']; print('universe', len(U), 'removed before 2026-04-01', len(R), 'without a spot file', sum(not u['spot_first'] for u in R), '| others', len(U) - len(R), 'without', sum(not u['spot_first'] for u in U.values()) - sum(not u['spot_first'] for u in R))
```

### `funding_cover.py`

How much of the listed coin-hours Kraken's funding export covers. sha256 `549d5740d4176b1841a1d03fa19b3a143deb1747fecfd8fceb00b1f6e79868eb`.

```python
# How much of the listed coin-hours Kraken's own funding export covers. Dates and counts only; no rate is averaged and no return is formed. usage: python3 -I funding_cover.py <zip>
import csv, datetime as dt, io, json, sys, zipfile
Q = json.load(open('lists.json')); U = json.load(open('universe.json')); D = dt.date; H = {}; dup = bad = 0
with zipfile.ZipFile(sys.argv[1]) as z:
    for n in z.namelist():
        if not n.endswith('.csv') or '__MACOSX' in n: continue
        s = set()
        for r in csv.DictReader(io.TextIOWrapper(z.open(n), encoding='utf-8')):
            t = dt.datetime.fromisoformat(r['timestamp']); h = int(t.replace(tzinfo=dt.UTC).timestamp()) // 3600
            dup += h in s; bad += t.minute != 0 or t.second != 0 or r['relative_rate'] in ('', 'null', 'NaN'); s.add(h)
        H[n.split('/')[-1][:-4]] = s
ever = set().union(*(v for q, v in Q.items() if q >= '2023Q4')); closed = {s for s in ever if U[s]['close']}
print('contracts in the file', len(H), '| repeated hours', dup, '| rows off the hour or empty', bad); print('ever listed from 2023Q4', len(ever), 'missing from the file', sorted(ever - set(H)), '| since removed', len(closed), 'missing', len(closed - set(H)))
hr = lambda d: int(dt.datetime(d.year, d.month, d.day, tzinfo=dt.UTC).timestamp()) // 3600; T = C = Tr = Cr = 0; low = {}
for q in Q:
    if q < '2023Q4': continue
    a = D(int(q[:4]), 3 * int(q[5]) - 2, 1); e = (a + dt.timedelta(95)).replace(day=1); t = c = tr = cr = 0
    for s in Q[q]:
        z1 = min(e, D.fromisoformat(U[s]['close'])) if U[s]['close'] else e; w = range(hr(a), hr(z1)); k = sum(h in H.get(s, ()) for h in w); t += len(w); c += k
        if s in closed: tr += len(w); cr += k
        if k < .99 * len(w): low[f'{s} {q}'] = f'{k}/{len(w)}'
    print(q, 'listed coin-hours', t, 'covered', round(100 * c / t, 2), '% | of contracts since removed', round(100 * cr / tr, 2), '%'); T += t; C += c; Tr += tr; Cr += cr
print('ALL', T, C, round(100 * C / T, 2), '% | since removed', Tr, Cr, round(100 * Cr / Tr, 2), '% | the line is 80 %'); print('coin-quarters under 99 %', len(low), low)
last = {s: max(H[s]) for s in ever if s in H}; print('last hour in the file', dt.datetime.fromtimestamp(max(last.values()) * 3600, dt.UTC))
```

### `funding_match.py`

Whether the export and the public service agree, and what both cover. sha256 `f5f1d61ff9d267d7bd68bebb59ce98fd38dff89175d5e3dda1ccd9fbae6fd8a4`.

```python
# Whether Kraken's export and its public service give the same funding, hour by hour, and what both cover together. Rates are compared, never summed over a position. usage: python3 -I funding_match.py <zip>
import csv, datetime as dt, io, json, sys, zipfile
Q = json.load(open('lists.json')); U = json.load(open('universe.json')); P = json.load(open('../futures/funding.json')) | {s: v for s, v in json.load(open('../funding-export/removed.json')).items() if s != 'PF_XBTUSD'}; D = dt.date; E = {}
with zipfile.ZipFile(sys.argv[1]) as z:
    for n in z.namelist():
        if n.endswith('.csv') and '__MACOSX' not in n:
            E[n.split('/')[-1][:-4]] = {int(dt.datetime.fromisoformat(r['timestamp']).replace(tzinfo=dt.UTC).timestamp()) // 3600: (float(r['relative_rate']), float(r['absolute_rate'])) for r in csv.DictReader(io.TextIOWrapper(z.open(n), encoding='utf-8'))}
S = {s: {int(dt.datetime.fromisoformat(k.replace('Z', '+00:00')).timestamp()) // 3600: x for k, x in v.items()} for s, v in P.items()}
for lag in (-1, 0, 1):
    n = same = 0; worst = 0.0; off = {}
    for s in S:
        for h, x in S[s].items():
            y = E.get(s, {}).get(h + lag)
            if y is None or x is None: continue
            n += 1; d = abs(x - y[0]); ok = d <= 1e-12 + 1e-6 * abs(x); same += ok; worst = max(worst, d)
            if not ok: off[s] = off.get(s, 0) + 1
    print('export hour = service hour', f'{lag:+d}', '| hours both hold', n, 'equal', same, f'{100 * same / max(n, 1):.3f} %', '| largest gap', f'{worst:.2e}', '| contracts with a gap', len(off), sorted(off.items(), key=lambda t: -t[1])[:5])
hr = lambda d: int(dt.datetime(d.year, d.month, d.day, tzinfo=dt.UTC).timestamp()) // 3600; T = C = 0; left = {}
for q in Q:
    if q < '2023Q4': continue
    a = D(int(q[:4]), 3 * int(q[5]) - 2, 1); e = (a + dt.timedelta(95)).replace(day=1)
    for s in Q[q]:
        w = range(hr(a), hr(min(e, D.fromisoformat(U[s]['close'])) if U[s]['close'] else e)); k = sum(h not in E.get(s, ()) and h not in S.get(s, ()) for h in w); T += len(w); C += len(w) - k
        if k: left[f'{s} {q}'] = (k, len(w))
print('both together', C, 'of', T, round(100 * C / T, 2), '% | not covered', sum(v[0] for v in left.values()), dict(sorted(left.items(), key=lambda t: -t[1][0])[:30]))
```

### `panel_stats.py`

The learning list's length, spread and co-movement by year. The names it leaves out stand below the scripts. sha256 `d94a630f7095f5d7211fd2f348db86510987911a2366c32c1f9f19a124abcefa`.

```python
# What the made-up data must look like: the wide USD list's shape to 2026-03-31. Spread and co-movement only; no signal, no forward return, no rule.
import zipfile, io, csv, re, json, statistics as st, datetime as dt, collections, math, runpy
from pathlib import Path
import numpy as np
src = Path('../wide_count.py').read_text(); SKIP = set(re.search(r"SKIP = set\('''(.*?)'''", src, re.S).group(1).split())
R = Path('/mnt/zhao-crypto/kraken-ohlcvt-updates'); A, END = dt.date(2020, 6, 1), dt.date(2026, 3, 31)
px = collections.defaultdict(dict); val = collections.defaultdict(dict)
for z in [R / 'Kraken_OHLCVT.zip'] + sorted(p for p in R.glob('Kraken_OHLCVT_Q*.zip') if not re.search('Q[23]_2026', p.name)):
    with zipfile.ZipFile(z) as f:
        for n in f.namelist():
            m = re.match(r'(?:.*/)?([A-Z0-9]+?)USD_1440\.csv$', n)
            if not m or '__MACOSX' in n or m.group(1) in SKIP: continue
            for r in csv.reader(io.TextIOWrapper(f.open(n))):
                d = dt.datetime.fromtimestamp(int(float(r[0])), dt.UTC).date()
                if A <= d <= END: px[m.group(1)][d] = float(r[4]); val[m.group(1)][d] = float(r[4]) * float(r[-2])
out = {}; days = [A + dt.timedelta(i) for i in range((END - A).days + 1)]
for y in range(2021, 2027):
    # membership as it could have been known: each quarter's list from the 90 days before it
    qs = []
    for mth in (1, 4, 7, 10):
        s = dt.date(y, mth, 1)
        if s > END: continue
        w = [s - dt.timedelta(i) for i in range(1, 91)]; e = min(END, (s + dt.timedelta(95)).replace(day=1) - dt.timedelta(1))
        L = [c for c in val if sum(d in val[c] for d in w) >= 81 and st.median([val[c][d] for d in w if d in val[c]]) >= 1e5]; qs.append((s, e, L))
    sd, xs, rho, kurt, acv, dead = [], [], [], [], [], 0
    for s, e, L in qs:
        ds = [d for d in days if s <= d <= e]
        M = np.array([[math.log(px[c][d] / px[c][d - dt.timedelta(1)]) if d in px[c] and d - dt.timedelta(1) in px[c] else np.nan for d in ds] for c in L])
        dead += sum(np.isnan(r[-10:]).all() for r in M); ok = M[~np.isnan(M).any(axis=1)]
        sd += list(np.nanstd(M, axis=1)); xs.append(np.nanmedian(np.nanstd(M, axis=0))); C = np.corrcoef(ok); rho.append((C.sum() - len(C)) / (len(C) * (len(C) - 1)))
        Z = (ok - ok.mean(1, keepdims=True)) / ok.std(1, keepdims=True); kurt.append(float(np.median((Z ** 4).mean(1)))); a = np.abs(Z); acv.append(float(np.median([np.corrcoef(r[:-1], r[1:])[0, 1] for r in a])))
    out[y] = {'coins_by_quarter': [len(L) for *_, L in qs], 'daily_sd_quartiles': [round(float(x), 4) for x in np.nanquantile(sd, (.1, .25, .5, .75, .9))], 'across_coin_sd': round(float(np.mean(xs)), 4), 'mean_correlation': round(float(np.mean(rho)), 3), 'kurtosis': round(float(np.mean(kurt)), 1), 'abs_return_lag1': round(float(np.mean(acv)), 3), 'went_silent': int(dead)}
    print(y, out[y], flush=True)
json.dump(out, open('panel_stats.json', 'w'), indent=1)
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

### `pull.py`

Fetched the first cost hours and, for the contracts Kraken lists today, the public service's hourly funding. sha256 `501de336d3d73fbadceca626edcc06f3307c808c311c420507a90be3bc99aefd`.

```python
# Public data only: hourly cost beyond mid (1,000 USD) since 2023-05-31 and the last year's hourly funding, per contract. Prices are not kept.
import json, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
C = json.load(open('contracts.json')); END = int(time.time()) // 3600 * 3600
def g(u):
    for k in range(6):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=45))
        except Exception as e: err = e; time.sleep(4 * (k + 1))
    return {'failed': str(err)[:80]}
def one(s):
    rows, t, bad = {}, 1685491200, 0
    while t < END:
        r = g(f'https://futures.kraken.com/api/charts/v1/analytics/{s}/slippage?since={t}&to={min(t + 60 * 86400, END)}&interval=3600').get('result')
        if r is None: bad += 1; t += 60 * 86400; continue
        ts, x = r['timestamp'], r['data']
        for i, k in enumerate(ts):
            try:
                b, a = float(x['bid']['slippage_1k'][i]), float(x['ask']['slippage_1k'][i]); rows[k] = (a - b) / (a + b) * 1e4 if a >= b > 0 else None
            except (TypeError, ValueError): rows[k] = None
        t = max(ts) + 3600 if r.get('more') and ts and max(ts) + 3600 > t else t + 60 * 86400
        time.sleep(0.1)
    f = g(f'https://futures.kraken.com/derivatives/api/v3/historical-funding-rates?symbol={s}').get('rates') or []
    print(s, 'hours', len(rows), 'failed spans', bad, 'funding rows', len(f), flush=True)
    return s, rows, {x['timestamp']: x['relativeFundingRate'] for x in f if x.get('relativeFundingRate') is not None}
with ThreadPoolExecutor(3) as ex: R = list(ex.map(one, C))
json.dump({s: r for s, r, _ in R}, open('cost.json', 'w')); json.dump({s: f for s, _, f in R}, open('funding.json', 'w')); print('done', time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
```

### `pull_removed.py`

The same funding for contracts no longer on that list. sha256 `d0262d924beecebc81a842ad0fc7e65446ec9e03663e904cd73179428c878953`.

```python
# Saves the public service's hourly funding of the contracts listed in 2026Q1 that pull.py's contract list of today does not name; PF_XBTUSD beside them as a control. Rates only. usage: pull_removed.py <out.json>
import json, sys, time, urllib.request
Q = json.load(open('../design2/lists.json')); out = {}
for s in sorted(set(Q['2026Q1']) - set(json.load(open('../futures/funding.json')))) + ['PF_XBTUSD']:
    r = json.load(urllib.request.urlopen(urllib.request.Request(f'https://futures.kraken.com/derivatives/api/v4/historicalfundingrates?symbol={s}', headers={'User-Agent': 'curl'}), timeout=60))['rates']
    out[s] = {x['timestamp']: x['relativeFundingRate'] for x in r}; time.sleep(0.2)
json.dump(out, open(sys.argv[1], 'w')); print(len(out), 'contracts', sum(map(len, out.values())), 'hours', time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
```

### `pull_mark.py`

Saved the hourly mark candles the trial's prices are taken from, one file a contract. sha256 `6ade7c0e337b201e9c75eb1e8882ce441802062bcc10e1a9e42fb02c21f19d85`.

```python
# Saves Kraken's public hourly mark candles for every contract ever listed, as the service gives them. No price is compared with another; no return.
import json, os, time, datetime as dt, urllib.request
from concurrent.futures import ThreadPoolExecutor
B = '../design2/'; Q = json.load(open(B + 'lists.json')); U = json.load(open(B + 'universe.json')); D = dt.date
ts = lambda d: int(dt.datetime(d.year, d.month, d.day, tzinfo=dt.UTC).timestamp())
ever = sorted(set().union(*(v for q, v in Q.items() if q >= '2023Q4'))); A, Z = ts(D(2023, 9, 30)) + 3600, ts(D(2026, 3, 31)) + 3600
def get(s, a, z):
    for k in range(8):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(f'https://futures.kraken.com/api/charts/v1/mark/{s}/1h?from={a}&to={z}', headers={'User-Agent': 'curl'}), timeout=60))['candles']
        except Exception as e: err = e; time.sleep(3 * (k + 1))
    raise RuntimeError(f'{s} {a} {z}: {err}')
def one(s):
    if os.path.exists(f'mark/{s}.json'): return s, 'kept', 0
    a = max(A, ts(D.fromisoformat(U[s]['open']))); z = min(Z, ts(D.fromisoformat(U[s]['close'])) + 86400) if U[s]['close'] else Z; c = {}; t = a
    while t <= z:
        e = min(t + 60 * 86400, z); c |= {x['time']: x for x in get(s, t, e) if a <= x['time'] // 1000 <= z}; t = e + 3600; time.sleep(0.1)
    json.dump({'candles': [c[k] for k in sorted(c)]}, open(f'mark/{s}.tmp', 'w')); os.replace(f'mark/{s}.tmp', f'mark/{s}.json'); return s, len(c), (z - a) // 3600 + 1
with ThreadPoolExecutor(4) as ex: R = list(ex.map(one, ever))
got = [r for r in R if r[1] != 'kept']; print('contracts', len(R), 'candles', sum(r[1] for r in got), 'of hours', sum(r[2] for r in got)); print('short by 24 hours or more', [r for r in got if r[2] - r[1] >= 24]); print(time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
```

### `fill_mark.py`

Asked again for every hour that one did not get; it gained none. sha256 `ddb07f1f493dcb2553e5f8e1477debbe042e31faf843aaa7c423a06d0c9f98ba`.

```python
# Asks again for every hour pull_mark.py did not get, one day a call and then one hour a call where the day comes back empty: the service answers a window that ends inside a gap with nothing. Writes a file only when it gains candles.
import glob, json, os, time, datetime as dt
from concurrent.futures import ThreadPoolExecutor
src = open('pull_mark.py').read().split('def one(s):')[0]; exec(src)
def one(f):
    s = f[5:-5]; c = {x['time']: x for x in json.load(open(f))['candles']}; a = max(A, ts(D.fromisoformat(U[s]['open']))); z = min(Z, ts(D.fromisoformat(U[s]['close'])) + 86400) if U[s]['close'] else Z
    want = [h for h in range(a, z + 1, 3600) if h * 1000 not in c]; days = sorted({h // 86400 for h in want}); n0 = len(c); calls = 0
    for d in days:
        lo, hi = max(a, d * 86400), min(z, d * 86400 + 82800); got = get(s, lo, hi); calls += 1; time.sleep(0.03)
        if not got and len(days) < 200:
            for h in (d * 86400, d * 86400 + 3600, d * 86400 + 43200):
                if lo <= h <= hi: got = got + get(s, h, h); calls += 1; time.sleep(0.03)
        c |= {x['time']: x for x in got if a <= x['time'] // 1000 <= z}
    if len(c) > n0: json.dump({'candles': [c[k] for k in sorted(c)]}, open(f + '.tmp', 'w')); os.replace(f + '.tmp', f)
    return s, len(want), len(c) - n0, calls
with ThreadPoolExecutor(4) as ex: R = list(ex.map(one, sorted(glob.glob('mark/*.json'))))
print('hours asked again', sum(r[1] for r in R), 'gained', sum(r[2] for r in R), 'calls', sum(r[3] for r in R)); print('gained', [r for r in R if r[2]]); print('still short', sorted(((r[0], r[1] - r[2]) for r in R if r[1] - r[2] >= 12), key=lambda t: -t[1]))
```

### `gather.py`

Puts the freeze's raw files in one folder, the funding and cost answers cut at the window's end. sha256 `d246164c9ac1d1b1684969445040e9580b12f62444be9242097095a86a5bf19e`.

```python
# Gathers the freeze's raw inputs: the funding export as downloaded, the contract lists, the public service's funding merged as funding_match.py merges it, and the cost file, the last two cut at 2026-04-01 00:00 UTC.
import json, os, shutil
D='../design2/'; END={True:1775001600, False:'2026-04-01T00:00:00Z'}
cut=lambda x:{c:{t:v for t,v in h.items() if (int(t) if t.isdigit() else t)<END[t.isdigit()]} for c,h in x.items()}
for n in ('universe.json','lists.json'): shutil.copyfile(D+n,n)
if not os.path.exists('funding.zip'): os.link('../funding-export/funding.zip','funding.zip')
s=json.load(open('../futures/funding.json'))|{c:v for c,v in json.load(open('../funding-export/removed.json')).items() if c!='PF_XBTUSD'}; c=json.load(open(D+'cost_all.json'))
for n,x in (('service.json',s),('costs.json',c)):
    k=cut(x); json.dump(k,open(n,'w')); print(n,len(k),'contracts',sum(map(len,x.values())),'hours',sum(map(len,k.values())),'kept, last',max(max(v) for v in k.values() if v), 'nulls',sum(q is None for v in k.values() for q in v.values()))
```

### `clock_quarters.py`

Whether a bar's close stands nearest the mark price one hour after it, by quarter, and what one quarter taken a day early or late would look like. sha256 `ac926e20732b2677cf385ebec69dd71b32f2d25a030583886e42582f9e3c2b60`.

```python
# Whether a listed coin's close of day d stands nearest the 01:00 mark price of d + 1, one hour later: by its middle day over a quarter and over all of them, as the files stand and with one quarter's closes taken a day early or late. Distances and counts only. usage: clock_quarters.py <raw folder> <archive folder>
import csv, datetime as dt, io, json, math, pathlib, re, statistics, sys, zipfile
R, A = map(pathlib.Path, sys.argv[1:]); D = dt.date; LAST = D(2026, 3, 31).toordinal(); EPOCH = D(1970, 1, 1).toordinal()
U, Q = (json.load(open(R / f)) for f in ('universe.json', 'lists.json')); Q = {q: v for q, v in Q.items() if q >= '2023Q4'}
pair = lambda c: {'BTC': 'XBT', 'DOGE': 'XDG'}.get(U[c]['base'], U[c]['base'])
span = {q: (D(int(q[:4]), 3 * int(q[5]) - 2, 1).toordinal(), D(int(q[:4]) + int(q[5]) // 4, 3 * int(q[5]) % 12 + 1, 1).toordinal()) for q in Q}
later = {m[2] + m[1]: p for p in A.iterdir() if (m := re.fullmatch(r'Kraken_OHLCVT_Q(\d)_(\d{4})\.zip', p.name))}
close = {pair(c): {} for v in Q.values() for c in v}
for p in [A / 'Kraken_OHLCVT.zip', *(later[k] for k in sorted(later) if k <= '20261')]:
    with zipfile.ZipFile(p) as z:
        for n in z.namelist():
            m = re.fullmatch(r'(?:.*/)?([A-Z0-9]+?)USD_1440\.csv', n)
            if m and '__MACOSX' not in n and m[1] in close:
                for x in csv.reader(io.TextIOWrapper(z.open(n))): close[m[1]][int(float(x[0])) // 86400 + EPOCH] = math.log(float(x[4]))
price = {c: {x['time'] // 86400000 + EPOCH: math.log(float(x['open'])) for x in json.load(open(R / 'mark' / f'{c}.json'))['candles'] if x['time'] // 3600000 % 24 == 1} for c in {c for v in Q.values() for c in v}}
def apart(q, by):  # per coin, the distances on each day of the quarter, its closes those of `by` days later
    out = {}
    for c in Q[q]:
        a, e = span[q]; e = min(e, D.fromisoformat(U[c]['close']).toordinal() if U[c]['close'] else e); b, k = close[pair(c)], price[c]
        w = [[abs(b[d + by] - k[d + i]) for i in (0, 1, 2)] for d in range(a, e) if d + 2 <= LAST and d + by in b and all(d + i in k for i in (0, 1, 2))]
        if w: out[c] = w
    return out
off = lambda w: not statistics.median(x[1] for x in w) < min(statistics.median(x[0] for x in w), statistics.median(x[2] for x in w))
T = {(q, by): apart(q, by) for q in Q for by in (0, 1, -1)}
def whole(moved, by):  # coins read and coins off over every quarter together, the quarters `moved` taken `by` days later
    w = {}
    for q in Q:
        for c, x in T[q, by if q in moved else 0].items(): w.setdefault(c, []).extend(x)
    return f'{sum(map(off, w.values()))} of {len(w)}'
print('as the files stand: all quarters together', whole([], 0))
for q in Q:
    n = {by: f'{sum(map(off, T[q, by].values()))} of {len(T[q, by])}' for by in (0, 1, -1)}
    print(q, 'off', n[0], [(len(w), round(sum(x[1] < min(x[0], x[2]) for x in w) / len(w), 3)) for w in T[q, 0].values() if off(w)], '| its closes a day early: off', n[1], 'and all together', whole([q], 1), '| a day late:', n[-1], 'and', whole([q], -1))
for y in ('2024', '2025'): print(y, 'whole year a day early: all together', whole([q for q in Q if q[:4] == y], 1), '| a day late:', whole([q for q in Q if q[:4] == y], -1))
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

### `planted_final.py`

The made-up-data test of the design. Its arguments: strength, seed, histories, output file, then steady, once or yearly, then the average coin's trend a year. sha256 `a0457ac2a2870be8fbdad56eaeda7b342ccbdbd818a0fdeebcc05391d35d2e05`.

```python
# The design of spec 00180 on made-up prices: real list lengths, each made-up coin borrowing one real coin's spread, daily cost, untradable days and holding cost for the quarter.
# usage: planted_final.py <strength> <seed> <histories> <outfile> [steady|once|yearly] [yearly trend of the average coin, as a share of its price, e.g. -0.5]
import datetime as dt
import json
import sys

import numpy as np

IC, SEED, H, OUT = float(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
DRIFT = sys.argv[5] if len(sys.argv) > 5 else 'steady'; TREND = float(sys.argv[6]) / 365 if len(sys.argv) > 6 else 0.0
S = {int(k): v for k, v in json.load(open('../checks/panel_stats.json')).items()}
J = json.load(open('shells_final.json')); pool = np.load('resid.npy')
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


sd_q, rho_q = [], []
for x in qs:
    f = J.get(x); y = max(2021, int(x[:4])); at = (u * (f or J['2023Q4'])['coins']).astype(int)
    sd_q.append(np.array(f['sd'])[at] if f else np.interp(u, [0, .1, .25, .5, .75, .9, 1], wide(S[y]['daily_sd_quartiles'])))
    rho_q.append(f['corr'] if f else S[y]['mean_correlation'])


def rankz(x, m):  # rank across the day's members, scaled to mean 0, sd 1; 0 outside the list
    r = np.argsort(np.argsort(np.where(m, x, np.inf), -1, kind='stable'), -1).astype(float)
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
        mk = g.standard_t(8, (H, 1)) / np.sqrt(8 / 6) + TREND / (np.median(sd) * np.sqrt(rho)) / vol; own = pool[g.integers(0, len(pool), (H, M))]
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
            XF[t] = np.stack([rankz(x, QF[min(t + 1, T - 1)]) for x in f], -1)  # ranked over the list of the day it is traded on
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
for a, b in zip(cuts, cuts[1:]):  # P[D]: the forecast traded on day D, from the close before it
    for hh in range(H):
        m = QS[start:a - 5, hh]; x = XS[start:a - 5, hh][m].astype(float); z = Yt[start:a - 5, hh][m]
        w = np.linalg.solve(x.T @ x + 0.1 * len(x) * np.eye(F), x.T @ (z - z.mean())); P[a:b, hh] = XF[a - 1:b - 1, hh] @ w

hold, paid = np.zeros(R.shape), np.zeros(R.shape); ok, gone = np.ones(R.shape, bool), np.zeros(R.shape, bool)  # the borrowed coin's holding cost, cost at the hour of the trade, whether it may be traded, whether it is gone
for t in range(first, T):
    f = J[lab[t]]; at = (u * f['coins']).astype(int); j = (days[t] - dt.date(days[t].year, 3 * ((days[t].month - 1) // 3) + 1, 1)).days
    hold[t] = np.array(f['hold'])[at, j]; paid[t] = np.array(f['paid'])[at, j] / 1e4; ok[t] = np.array(f['ok'])[at, j]; gone[t] = np.array(f['gone'])[at, j]
lr = np.log1p(R); B = np.expm1(23 / 24 * lr + 1 / 24 * np.concatenate([lr[1:], np.zeros((1, H, M))]))  # from 01:00 on day D to 01:00 on D+1


def fifths(D):
    m = QF[D] & ~gone[D]; n = np.maximum(1, np.round(m.sum(-1) / 5)).astype(int)[:, None]
    hi = np.argsort(np.argsort(-np.where(m, P[D], -np.inf), -1, kind='stable'), -1) < n; lo = np.argsort(np.argsort(np.where(m, P[D], np.inf), -1, kind='stable'), -1) < n
    return (hi.astype(float) - lo) / n


def book():  # per day and history: price return, money traded, crossing cost, holding cost
    w = np.zeros((7, H, M)); o = np.zeros((4, T - first, H))
    for i, D in enumerate(range(first, T)):
        if i:
            o[0, i] = (w * B[D - 1]).sum(-1).mean(0); o[3, i] = (w * hold[D - 1]).sum(-1).mean(0); w = w * (1 + B[D - 1])
        if D == T - 1:
            g = np.abs(w).sum(0) / 7; o[1, i] = g.sum(-1); o[2, i] = (g * np.where(gone[D], 40e-4, paid[D])).sum(-1); break
        g = np.where(gone[D], np.abs(w).sum(0), 0) / 7; w = np.where(gone[D], 0.0, w)
        n = np.where(ok[D], fifths(D), w[D % 7]); d = np.abs(n - w[D % 7]) / 7
        o[1, i] = (d + g).sum(-1); o[2, i] = (d * paid[D] + g * 40e-4).sum(-1); w[D % 7] = n
    return o


def tstat(d):  # mean over its error with 10 days of carry-over (Bartlett weights)
    e = d - d.mean(0); n = len(d); v = (e * e).sum(0)
    for j in range(1, 11):
        v = v + 2 * (1 - j / 11) * (e[j:] * e[:-j]).sum(0)
    return d.mean(0) / np.sqrt(v) * n


o = book(); tr = 5e-4 * o[1] + o[2]; net = o[0] - tr - o[3]; y = yr[first:]
mkt = np.stack([np.zeros(H)] + [np.where(QF[D], B[D], 0).sum(-1) / QF[D].sum(-1) for D in range(first, T - 1)]); rest = np.zeros(net.shape); slope = []
for hh in range(H):  # what is left without the book's slope on the list's average return, one slope a fit
    x = np.column_stack([np.ones(len(y))] + [mkt[:, hh] * (y == a) for a in (2023, 2024, 2025, 2026)]); b = np.linalg.lstsq(x, net[:, hh], rcond=None)[0]; rest[:, hh] = net[:, hh] - x[:, 1:] @ b[1:]; slope.append(b[1:].tolist())
model = np.stack([(rankz(P[i + 1], QF[i + 1]) * rankz(np.nan_to_num(z5[i]), QF[i + 1])).sum(-1) / QF[i + 1].sum(-1) for z5 in [fwd5(R, QF)] for i in range(first - 1, T - 7)]).mean(0)
worse = o[0] - 1.5 * tr - np.where(o[3] > 0, 1.5 * o[3], 0); eq = np.cumsum(net, 0) * 0.4
res = {'ic': IC, 'seed': SEED, 'drift': DRIFT, 'trend': TREND * 365, 'added_ic': (true - own_base).tolist(), 'model_ic': model.tolist(), 'slope': slope}
res |= {k: v.tolist() for k, v in {'t': tstat(net), 't_rest': tstat(rest), 'bare': tstat(o[0]), 't_worse': tstat(worse), 'net': net.mean(0) * 365, 'rest': rest.mean(0) * 365, 'gross': o[0].mean(0) * 365, 'trade': tr.mean(0) * 365, 'hold': o[3].mean(0) * 365, 'traded': o[1].mean(0) * 365, 'sd': net.std(0) * 365 ** .5, 'market': mkt.mean(0) * 365, 'drawdown': (np.maximum.accumulate(np.maximum(eq, 0), 0) - eq).max(0)}.items()}
json.dump(res, open(OUT, 'w'))
```

### `read_final.py`

Reads that test's output files by the line fixed before it ran. sha256 `6c2cd7da4c332cb435a608eee9b6dc24975f2cafe32ea0a5fd461a3c31c79b4c`.

```python
# Reads simf/ by the line written in choices.md before any rate of this form was read: both conditions at 0.05 without a trend in half or more; with nothing planted at most one in twenty in every market.
import collections, glob, json, math, statistics as st
G = collections.defaultdict(lambda: collections.defaultdict(list)); files = sorted(glob.glob('simf/*.json'))
for f in files:
    d = json.load(open(f)); g = G[(d['ic'], d['drift'], round(d['trend'], 2))]
    for k, v in d.items():
        if isinstance(v, list): g[k] += v
print('files', len(files), 'histories', sum(len(g['t']) for g in G.values())); R = {}; med = lambda v: round(100 * st.median(v), 1)
for key in sorted(G, key=str):
    g = G[key]; n = len(g['t']); one = [x > 1.645 for x in g['t']]; both = [a and b > 1.645 for a, b in zip(one, g['t_rest'])]; R[key] = p = sum(both) / n; w = [x for x, b in zip(g['net'], both) if b]
    print(key, 'n', n, '| BOTH', round(p, 3), '+-', round(math.sqrt(p * (1 - p) / n), 3), '| first alone', round(sum(one) / n, 3), '| no costs', round(sum(x > 1.645 for x in g['bare']) / n, 3), '| dearer costs, first alone', round(sum(x > 1.645 for x in g['t_worse']) / n, 3), '| finite', all(map(math.isfinite, g['t'] + g['t_rest'])))
    print('   middle history, % a year at 1.0 a side:', {k: med(g[k]) for k in ('gross', 'trade', 'hold', 'net', 'rest', 'sd', 'market')}, '| fall from a peak, % of NAV at 0.4:', med(g['drawdown']), 'over 7.5 %', round(sum(x > .075 for x in g['drawdown']) / n, 2), '| net at 0.4', round(40 * st.median(g['net']), 1), 'among passes', round(40 * st.median(w), 1) if w else None, '| money traded', round(st.median(g['traded'])), '| adds', round(st.mean(g['added_ic']), 4), 'model', round(st.mean(g['model_ic']), 4))
print('FOUND', R[(0.05, 'steady', 0.0)] >= .5, '| FALSE', max(v for k, v in R.items() if k[0] == 0) <= .05)
```

### `planted_side.py`

The same test with each coin's funding payments and receipts kept apart. sha256 `d2259350758beda577485201402ff717a3c7f7ebdc8e4f1503b0f184d5370022`.

```python
# planted_final.py with one change: what each coin pays in funding and what each receives are kept apart, so that the two cost questions are asked coin by coin.
# The design of spec 00180 on made-up prices: real list lengths, each made-up coin borrowing one real coin's spread, daily cost, untradable days and holding cost for the quarter.
# usage: planted_final.py <strength> <seed> <histories> <outfile> [steady|once|yearly] [yearly trend of the average coin, as a share of its price, e.g. -0.5]
import datetime as dt
import json
import sys

import numpy as np

IC, SEED, H, OUT = float(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
DRIFT = sys.argv[5] if len(sys.argv) > 5 else 'steady'; TREND = float(sys.argv[6]) / 365 if len(sys.argv) > 6 else 0.0
S = {int(k): v for k, v in json.load(open('../checks/panel_stats.json')).items()}
J = json.load(open('shells_final.json')); pool = np.load('resid.npy')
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


sd_q, rho_q = [], []
for x in qs:
    f = J.get(x); y = max(2021, int(x[:4])); at = (u * (f or J['2023Q4'])['coins']).astype(int)
    sd_q.append(np.array(f['sd'])[at] if f else np.interp(u, [0, .1, .25, .5, .75, .9, 1], wide(S[y]['daily_sd_quartiles'])))
    rho_q.append(f['corr'] if f else S[y]['mean_correlation'])


def rankz(x, m):  # rank across the day's members, scaled to mean 0, sd 1; 0 outside the list
    r = np.argsort(np.argsort(np.where(m, x, np.inf), -1, kind='stable'), -1).astype(float)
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
        mk = g.standard_t(8, (H, 1)) / np.sqrt(8 / 6) + TREND / (np.median(sd) * np.sqrt(rho)) / vol; own = pool[g.integers(0, len(pool), (H, M))]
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
            XF[t] = np.stack([rankz(x, QF[min(t + 1, T - 1)]) for x in f], -1)  # ranked over the list of the day it is traded on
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
for a, b in zip(cuts, cuts[1:]):  # P[D]: the forecast traded on day D, from the close before it
    for hh in range(H):
        m = QS[start:a - 5, hh]; x = XS[start:a - 5, hh][m].astype(float); z = Yt[start:a - 5, hh][m]
        w = np.linalg.solve(x.T @ x + 0.1 * len(x) * np.eye(F), x.T @ (z - z.mean())); P[a:b, hh] = XF[a - 1:b - 1, hh] @ w

hold, paid = np.zeros(R.shape), np.zeros(R.shape); ok, gone = np.ones(R.shape, bool), np.zeros(R.shape, bool)  # the borrowed coin's holding cost, cost at the hour of the trade, whether it may be traded, whether it is gone
for t in range(first, T):
    f = J[lab[t]]; at = (u * f['coins']).astype(int); j = (days[t] - dt.date(days[t].year, 3 * ((days[t].month - 1) // 3) + 1, 1)).days
    hold[t] = np.array(f['hold'])[at, j]; paid[t] = np.array(f['paid'])[at, j] / 1e4; ok[t] = np.array(f['ok'])[at, j]; gone[t] = np.array(f['gone'])[at, j]
lr = np.log1p(R); B = np.expm1(23 / 24 * lr + 1 / 24 * np.concatenate([lr[1:], np.zeros((1, H, M))]))  # from 01:00 on day D to 01:00 on D+1


def fifths(D):
    m = QF[D] & ~gone[D]; n = np.maximum(1, np.round(m.sum(-1) / 5)).astype(int)[:, None]
    hi = np.argsort(np.argsort(-np.where(m, P[D], -np.inf), -1, kind='stable'), -1) < n; lo = np.argsort(np.argsort(np.where(m, P[D], np.inf), -1, kind='stable'), -1) < n
    return (hi.astype(float) - lo) / n


def book():  # per day and history: price return, money traded, crossing cost, holding cost
    w = np.zeros((7, H, M)); o = np.zeros((5, T - first, H))
    for i, D in enumerate(range(first, T)):
        if i:
            o[0, i] = (w * B[D - 1]).sum(-1).mean(0); o[3, i] = (w * hold[D - 1]).sum(-1).mean(0); o[4, i] = np.maximum(w.mean(0) * hold[D - 1], 0).sum(-1); w = w * (1 + B[D - 1])
        if D == T - 1:
            g = np.abs(w).sum(0) / 7; o[1, i] = g.sum(-1); o[2, i] = (g * np.where(gone[D], 40e-4, paid[D])).sum(-1); break
        g = np.where(gone[D], np.abs(w).sum(0), 0) / 7; w = np.where(gone[D], 0.0, w)
        n = np.where(ok[D], fifths(D), w[D % 7]); d = np.abs(n - w[D % 7]) / 7
        o[1, i] = (d + g).sum(-1); o[2, i] = (d * paid[D] + g * 40e-4).sum(-1); w[D % 7] = n
    return o


def tstat(d):  # mean over its error with 10 days of carry-over (Bartlett weights)
    e = d - d.mean(0); n = len(d); v = (e * e).sum(0)
    for j in range(1, 11):
        v = v + 2 * (1 - j / 11) * (e[j:] * e[:-j]).sum(0)
    return d.mean(0) / np.sqrt(v) * n


o = book(); tr = 5e-4 * o[1] + o[2]; net = o[0] - tr - o[3]; y = yr[first:]
mkt = np.stack([np.zeros(H)] + [np.where(QF[D], B[D], 0).sum(-1) / QF[D].sum(-1) for D in range(first, T - 1)]); rest = np.zeros(net.shape); slope = []
for hh in range(H):  # what is left without the book's slope on the list's average return, one slope a fit
    x = np.column_stack([np.ones(len(y))] + [mkt[:, hh] * (y == a) for a in (2023, 2024, 2025, 2026)]); b = np.linalg.lstsq(x, net[:, hh], rcond=None)[0]; rest[:, hh] = net[:, hh] - x[:, 1:] @ b[1:]; slope.append(b[1:].tolist())
model = np.stack([(rankz(P[i + 1], QF[i + 1]) * rankz(np.nan_to_num(z5[i]), QF[i + 1])).sum(-1) / QF[i + 1].sum(-1) for z5 in [fwd5(R, QF)] for i in range(first - 1, T - 7)]).mean(0)
worse = o[0] - 1.5 * tr - np.where(o[3] > 0, 1.5 * o[3], 0); eq = np.cumsum(net, 0) * 0.4
res = {'ic': IC, 'seed': SEED, 't': tstat(net).tolist(), 't_worse': tstat(worse).tolist(), 't_unreceived': tstat(o[0] - tr - o[4]).tolist(), 't_worse_by_coin': tstat(o[0] - 1.5 * tr - 1.5 * o[4]).tolist(), 'pays': (o[4].mean(0) * 365).tolist(), 'receives': ((o[4] - o[3]).mean(0) * 365).tolist()}
json.dump(res, open(OUT, 'w'))
```

### `tables.py`

Writes this page's two tables from them. sha256 `5444067f227a87936050c6e0a32809861745ce9ff37c51363335c32869ba8104`.

```python
# Fills the page's tables from simf/, so that no figure is typed.
import collections, glob, json, math, statistics as st
G = collections.defaultdict(lambda: collections.defaultdict(list))
for f in sorted(glob.glob('simf/*.json')):
    d = json.load(open(f)); g = G[(d['ic'], d['drift'], round(d['trend'], 2))]
    for k, v in d.items():
        if isinstance(v, list): g[k] += v
name = {'steady': 'steady', 'once': 'one of three parts replaced in January 2025', 'yearly': 'one of three parts replaced every January'}
rows = [(0.0, 'steady', t) for t in (0.0, -0.5, 0.5, -1.0, 1.0)] + [(0.03, 'steady', 0.0), (0.05, 'steady', 0.0), (0.05, 'steady', -0.5), (0.05, 'steady', 0.5), (0.05, 'once', 0.0), (0.05, 'yearly', 0.0)]
assert set(rows) == set(G), set(G) ^ set(rows)
lab = lambda k: (f'{k[0]}, {name[k[1]]}' if k[0] else 'none') + (f'; trend {k[2] * 100:+.0f} %' if k[2] else ''); hi = 1.645; sh = lambda v: sum(v) / len(v)
out = ['| Planted pattern | Histories | Both conditions | First alone | First, without costs | First, dearer costs |', '| --- | ---: | ---: | ---: | ---: | ---: |']
for k in rows:
    g = G[k]; out.append(f"| {lab(k)} | {len(g['t'])} | {sh([a > hi and b > hi for a, b in zip(g['t'], g['t_rest'])]):.3f} | {sh([a > hi for a in g['t']]):.3f} | {sh([a > hi for a in g['bare']]):.3f} | {sh([a > hi for a in g['t_worse']]):.3f} |")
k0 = (0.05, 'steady', 0.0); p = sh([a > hi and b > hi for a, b in zip(G[k0]['t'], G[k0]['t_rest'])]); n = len(G[k0]['t'])
out += ['', f'The error of the rate at 0.05 without a trend is {math.sqrt(p * (1 - p) / n):.3f}. "Dearer costs" is trading cost half as high again, and the book\'s net holding cost of the day half as high again when paid and nothing when received; counted coin by coin it is far harder (below). The middle history, % a year of one side\'s money, and its largest fall from a peak in % of NAV at the spec\'s size:', '', '| Planted pattern | Price return | Fee and crossing cost | Holding cost | Net | Net without the market\'s part | Largest fall |', '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
m = lambda v: f'{100 * st.median(v):.1f}'
for k in rows:
    g = G[k]; out.append(f"| {lab(k)} | {m(g['gross'])} | {m(g['trade'])} | {m(g['hold'])} | {m(g['net'])} | {m(g['rest'])} | {m(g['drawdown'])} |")
open('tables.md', 'w').write('\n'.join(out) + '\n'); print('\n'.join(out))
```

## The names left out of the learning list

`USD` `EUR` `GBP` `CHF` `CAD` `AUD` `JPY` `USDT` `USDC` `USDG` `USDD` `USDS` `USDE` `USDQ` `USDR` `DAI` `PYUSD` `RLUSD` `TUSD` `UST` `USTC` `EURT` `EURC` `EURQ` `EURR` `EUROP` `EURI` `EURS` `GUSD` `BUSD` `FRAX` `FDUSD` `USD1` `USAT` `MIM` `LUSD` `PAXG` `XAUT` `TBTC` `WBTC` `CBBTC` `KBTC` `LSETH` `METH` `CMETH` `STETH` `WSTETH` `CBETH` `RETH` `MSOL` `JITOSOL` `BSOL` `WETH` `WAXL` `ETH2` `LUNA2` `AUDT` `CADT` `GHO` `RAI` `SUSD`
