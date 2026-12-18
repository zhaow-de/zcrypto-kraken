# Shorting on Kraken's spot margin where no perpetual was open

The scripts behind the `[iter-231]` entries of `docs/research/10.phase4-decisions.md`. The question: **does Kraken's spot margin, the project's other way to short, reach the coins of Binance's events that had no Kraken perpetual?** These checks read Kraken's public lists of today and which days Kraken's USD pairs traded, and no price.

## Why ask

- The checks of `[iter-227]`, `[iter-229]` and `[iter-230]` stopped at limit 1, at 13, 19 and 7 cases against 30: most coins they named had no Kraken perpetual open at the release.
- A margin account on Kraken can also sell a spot pair it does not hold. A coin Kraken lets be sold on margin, and lists no perpetual for, would add cases.

## The limits, written before anything was fetched

The read is Kraken's public lists of today: the spot pairs that can be sold on margin, those whose `leverage_sell` in the AssetPairs answer is not empty, and the perpetuals open today, `PF_<COIN>USD` in the futures instruments list. Today's lists are not those at any release, so the check decides only this:

1. If every base asset that can be sold on margin today also has a perpetual open today, spot margin adds no coin today, and the three stops stand for it as they stand for the perpetuals.
2. Otherwise, the coins it adds are matched against each check's coins with no perpetual at the release. A check whose added coins could cover its shortfall to 30 cases, 17, 11 and 23, is reopened for a count at the release; one they cannot cover stays stopped.

An addendum, written after the first two scripts ran and before `kraken-usd-daily` was read for these coins: a pair can be sold on margin only if it trades, so the coins with a Kraken USD pair trading at the release bound what Kraken's margin list then could have added. A coin counts toward the bound if its pair's first bar is on or before the release day and its last bar no more than 120 days before it, since the archive lacks a dropped pair's last quarter. A check whose bound is below its shortfall cannot be reopened by spot margin at any list; one whose bound covers it stays stopped by the rule above, with its bound reported.

## What was counted

- Kraken lists 1,440 spot pairs today. 249 of them can be sold on margin, over 120 base assets, and 195 perpetuals are open. 17 of the 120 have no perpetual: AKT, BLUR, CC, DAI, FLR, KAVA, KNC, KSM, LRC, MINA, NANO, OMG, SC, TON, VVV, XCN and ZRX. So the first limit does not hold, and the second decides.

| Check | Cases | No perpetual at the release | Of them sold on margin today | With a Kraken USD pair at the release | Shortfall to 30 |
| -- | -- | -- | -- | -- | -- |
| Spot delistings, `[iter-227]` | 13 | 71 | 0 | 8 | 17 |
| The Monitoring Tag, `[iter-229]` | 19 | 79 | 0 | 13 | 11 |
| Perpetual delistings, `[iter-230]` | 7 | 31 | 0 | 4 | 23 |

- **No check gains a coin on today's list, and all three stay stopped.** The match can find one: OMG, a case of `[iter-227]`'s and `[iter-230]`'s, and LRC, one of `[iter-229]`'s, are among the 17.
- Spot delistings and perpetual delistings cannot be reopened by spot margin at any list: 8 and 4 of their coins had a Kraken USD pair at the release, against shortfalls of 17 and 23.
- The Monitoring Tag's 13 cover its 11. It stays stopped by the rule written first: reopening it would take 11 of the 13 to have been on margin at their releases, and the earliest of the project's AssetPairs snapshots, `data/snapshots/`, is from 2026-07-07, after the last release. Even then it would meet limit 4 with no cost to read: the trading costs on hand are the perpetuals' and those of the project's own capture, whose ten coins are none of the 13.
- `[iter-227]`'s count printed GHST as a coin whose contract "closed before the exit". GHST's contract had closed before the release, so it had no perpetual then: 71 coins had none, not 70, and none closed before the exit. Its 13 cases do not change, and its page now says so.

## The scripts

`.local/iter-231/margin/` keeps them, the limits with their two stamps, the two answers fetched at 2026-12-18T00:02Z and their output. `match.py` and `bound.py` read the three checks' coins from `.local/iter-227/fetch/`, `.local/iter-229/` and `.local/iter-230/futures-delist/`. The contracts' dates come from a licensed list and stay out of the tree.

### `count.py`

sha256 `dd1eb0a45f685fc28ed17f3ef4409b480915b92b915f2ce726d08871319d4be4`.

```python
"""limits.md's check: base assets Kraken lets you sell on margin today, against perpetuals open today. Reads no price.
Run from the repository root: uv run python -I .local/iter-231/margin/count.py .local/iter-231/margin/fetch .local/iter-231/margin/added.json"""
import json, sys
from pathlib import Path

ALIAS = {'XBT': 'BTC', 'XDG': 'DOGE'}
fetch = Path(sys.argv[1])
pairs = json.loads((fetch / 'assetpairs.json').read_text())
assert not pairs.get('error'), pairs.get('error')
inst = json.loads((fetch / 'instruments.json').read_text())
assert inst.get('result') == 'success', inst.get('result')


def norm(code):
    code = code.upper()
    return ALIAS.get(code, code)


margin, quotes, statuses = {}, {}, {}
for name, p in pairs['result'].items():
    base = norm(p['wsname'].split('/')[0])
    statuses[p.get('status', '?')] = statuses.get(p.get('status', '?'), 0) + 1
    if p.get('leverage_sell'):
        margin.setdefault(base, []).append(p['wsname'])
perp = {norm(i['symbol'][3:-3]) for i in inst['instruments']
        if i['symbol'].startswith('PF_') and i['symbol'].endswith('USD') and i.get('tradeable')}
print(f'spot pairs {len(pairs["result"])}, by status {dict(sorted(statuses.items()))}')
print(f'pairs that can be sold on margin {sum(len(v) for v in margin.values())}, over {len(margin)} base assets')
print(f'perpetuals open today (PF_<COIN>USD, tradeable) {len(perp)}')
added = sorted(set(margin) - perp)
print(f'base assets sold on margin with no perpetual today {len(added)}: {added}')
for b in added:
    print(' ', b, margin[b])
Path(sys.argv[2]).write_text(json.dumps(added))
```

### `match.py`

sha256 `6876861a7e2254249f8b71f845c8f9c75e65ec3258622224c185d8dc9031c5d5`.

```python
"""limits.md's second branch: each check's coins with no Kraken perpetual open at the release, against the base assets
count.py found sold on margin today with no perpetual today, and, as a description that decides nothing, those listed on
Kraken spot today at all. Reads no price.
Run from the repository root: uv run python -I .local/iter-231/margin/match.py ."""
import glob, importlib.util, json, re, sys
from datetime import UTC, datetime
from pathlib import Path

import polars as pl

ROOT = Path(sys.argv[1]); HERE = ROOT / '.local/iter-231/margin'
LO, HI = datetime(2023, 10, 1, tzinfo=UTC), datetime(2026, 3, 16, tzinfo=UTC)
added = set(json.loads((HERE / 'added.json').read_text()))
pairs = json.loads((HERE / 'fetch/assetpairs.json').read_text())['result']
spot = {{'XBT': 'BTC', 'XDG': 'DOGE'}.get(b, b) for b in (p['wsname'].split('/')[0].upper() for p in pairs.values())}
by = {}
for c, o, cl in pl.read_parquet(ROOT / 'data/kraken-futures-panel/contracts.parquet').select('contract', 'opened', 'closed').iter_rows():
    if c.startswith('PF_') and c.endswith('USD'):
        by.setdefault(c[3:-3], []).append((o, cl))


def none_at_release(named):
    """The (coin, release) pairs with no Kraken perpetual open at the release, by date."""
    return [(c, r) for c, r in named if not [x for x in by.get(c, []) if x[0] <= r.date() and (x[1] is None or x[1] > r.date())]]


# iter-227: spot delistings, its own title rule
T227 = re.compile(r'^Binance (?:Announced .* and )?Will Delist ([A-Z0-9, and]+) on (\d{4}-\d{2}-\d{2})$')
n227 = []
for f in sorted(glob.glob(str(ROOT / '.local/iter-227/fetch/p*.json'))):
    for a in json.load(open(f))['data']['catalogs'][0]['articles']:
        m = T227.match(a['title']); r = datetime.fromtimestamp(a['releaseDate'] / 1000, UTC)
        if m and LO <= r < HI:
            n227 += [(c.strip(), r) for c in re.split(r', | and |,', m.group(1))]
# iter-229: the Monitoring Tag, its saved list of coins with no perpetual at the release
n229 = [(c, None) for c in json.loads((ROOT / '.local/iter-229/no-contract.json').read_text())]
# iter-230: perpetual delistings, through its own parser
spec = importlib.util.spec_from_file_location('c230', ROOT / '.local/iter-230/futures-delist/count.py')
c230 = importlib.util.module_from_spec(spec); sys.argv = [sys.argv[0], str(ROOT)]; spec.loader.exec_module(c230)
n230 = [(c, r) for r, t in c230.articles() if LO <= r < HI and c230.FUT.search(t) for c in c230.perpetuals(t)]

for name, cases, rows in (('iter-227 spot delistings', 13, none_at_release(n227)),
                          ('iter-229 Monitoring Tag', 19, n229),
                          ('iter-230 perpetual delistings', 7, none_at_release(n230))):
    hit = [c for c, _ in rows if c in added]
    listed = sorted({c for c, _ in rows if c in spot})
    short = 30 - cases
    print(f'{name}: no perpetual at the release {len(rows)}; of them sold on margin today {len(hit)} {sorted(set(hit))}; '
          f'shortfall {short}; covered {"yes" if len(hit) >= short else "no"}; listed on Kraken spot today {len(listed)} {listed}')
```

### `bound.py`

sha256 `78f421a1c88fe651d32a8313080359bd57d24189e8e70ab2a64e21a8156fa29e`.

```python
"""limits.md's addendum: per check, its coins with no Kraken perpetual open at the release that had a Kraken USD pair
trading then, the most Kraken's margin list at the release could have added. Reads the bars' days only, no price.
Run from the repository root: uv run python -I .local/iter-231/margin/bound.py ."""
import glob, importlib.util, json, re, sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import polars as pl

ROOT = Path(sys.argv[1])
LO, HI, SLACK = datetime(2023, 10, 1, tzinfo=UTC), datetime(2026, 3, 16, tzinfo=UTC), timedelta(days=120)
by = {}
for c, o, cl in pl.read_parquet(ROOT / 'data/kraken-futures-panel/contracts.parquet').select('contract', 'opened', 'closed').iter_rows():
    if c.startswith('PF_') and c.endswith('USD'):
        by.setdefault(c[3:-3], []).append((o, cl))
days = (pl.read_parquet(ROOT / 'data/kraken-usd-daily/bars.parquet', columns=['ts', 'pair'])
        .group_by('pair').agg(pl.col('ts').min().alias('first'), pl.col('ts').max().alias('last')))
span = {p: (f.date(), l.date()) for p, f, l in days.iter_rows()}


def module(path):
    spec = importlib.util.spec_from_file_location(path.stem + path.parent.name.replace('-', '_'), path)
    m = importlib.util.module_from_spec(spec); sys.argv = [sys.argv[0], str(ROOT)]; spec.loader.exec_module(m)
    return m


def none_at_release(named):
    return [(c, r) for c, r in named if not [x for x in by.get(c, []) if x[0] <= r.date() and (x[1] is None or x[1] > r.date())]]


def traded(coin, r):
    f, l = span.get(coin, (None, None))
    return f is not None and f <= r.date() and l >= r.date() - SLACK


T227 = re.compile(r'^Binance (?:Announced .* and )?Will Delist ([A-Z0-9, and]+) on (\d{4}-\d{2}-\d{2})$')
n227 = []
for f in sorted(glob.glob(str(ROOT / '.local/iter-227/fetch/p*.json'))):
    for a in json.load(open(f))['data']['catalogs'][0]['articles']:
        m = T227.match(a['title']); r = datetime.fromtimestamp(a['releaseDate'] / 1000, UTC)
        if m and LO <= r < HI:
            n227 += [(c.strip(), r) for c in re.split(r', | and |,', m.group(1))]
c229 = module(ROOT / '.local/iter-229/count.py')
n229 = [(c, r) for r, t in c229.articles() if LO <= r < HI for c in c229.tagged(t)]
c230 = module(ROOT / '.local/iter-230/futures-delist/count.py')
n230 = [(c, r) for r, t in c230.articles() if LO <= r < HI and c230.FUT.search(t) for c in c230.perpetuals(t)]
assert sorted({c for c, _ in none_at_release(n229)}) == json.loads((ROOT / '.local/iter-229/no-contract.json').read_text())

for name, cases, rows in (('iter-227 spot delistings', 13, none_at_release(n227)),
                          ('iter-229 Monitoring Tag', 19, none_at_release(n229)),
                          ('iter-230 perpetual delistings', 7, none_at_release(n230))):
    hit = sorted(c for c, r in rows if traded(c, r))
    short = 30 - cases
    print(f'{name}: no perpetual at the release {len(rows)}; with a Kraken USD pair trading then {len(hit)} {hit}; '
          f'shortfall {short}; {"can be reopened by no margin list" if len(hit) < short else "bound covers the shortfall"}')
```
