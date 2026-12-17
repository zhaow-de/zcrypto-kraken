# A dated future against the perpetual on the same coin

The scripts behind the `[iter-224]` entries of `docs/research/10.phase4-decisions.md`. The question: **does a Kraken perpetual pay its holder's opposite side more in funding than the same coin's quarterly future costs in premium, or the reverse?** Long one and short the other, the coin's price falls out. No order is placed.

## Why ask

- A buyer who wants leverage pays funding on the perpetual or a premium on the dated future. The premium is the market's guess at the funding to come. If small accounts crowd into the perpetual and professionals set the premium, the guess would be beaten on average.
- Both legs are futures, at 0.05 % a taker's side, and need margin only, where the book leaves most of its cash unused. Holding a coin against its perpetual needs the coin paid in full and a spot fee; `[iter-222]` left that to the owner for its tax as well.
- What speaks against it: the gap is open to every large firm, and Kraken's dated futures trade little, a median of 0.3 to 14 BTC a day by contract.

## The rule and the lines, fixed before any gain was added up

Written and committed before `dated.py pull` first ran.

- **Contracts and time.** BTC and ETH, the quarterly future with the next expiry, from one quarter's expiry to the next, ten quarters from 2023-09-29 to 2026-03-27. SOL is out: its quarterly was quoted about 100 bp wide on 2026-12-17, where the next two of BTC and ETH were 16 to 19. Later quarters stay unread.
- **Three versions, no fourth.** Long the dated future and short as many coins of the perpetual, held throughout; the reverse; and one that switches, once a day at 08:00 UTC, to the first side when the last week's funding is more than 10 points a year above the premium still in the dated price, to the second when it is more than 10 below, and opens nothing in a quarter's last 14 days.
- **The gain.** By day, what the two marks and the funding made, over the perpetual's price at the roll. 21 bp to open or close both legs: half the dated future's quote taken as 10, half the perpetual's as 1, a 5 bp taker fee on each. 11 bp at expiry, where the dated leg settles: its fee is charged in full although none has been looked up.
- **The average** is the two coins' plain mean, and the standard error leaves out one quarter at a time.

A version goes to the owner as a candidate when all four hold:

1. 3 % of the notional a year or more after costs, and 2.4 standard errors or more above zero, which is what three versions ask for at the usual 5 %.
2. Above zero in seven quarters of the ten or more.
3. Above zero for each coin.
4. Above zero with costs half as high again, and without its best quarter.

A pass opens no family and places no order: a trial, its budget and its quarters are the owner's.

Known before the lines were written: which contracts have marks and on how many days they traded, the quotes of 2026-12-17, and that funding averaged 9.15 % a year over the ten coins of `futures-rail.md`. The funding file begins on 2023-09-30, so the first 16 hours count none and the switching version opens nothing in its first week.

## What it said

**No version passes.** In % of the notional a year after costs, over ten quarters:

| Version | net | standard errors | quarters above zero | BTC, ETH | costs half as high again | without its best quarter | deepest fall |
| -- | -- | -- | -- | -- | -- | -- | -- |
| long the dated, short the perpetual | 2.98 | 0.76 | 6 | 3.88, 2.08 | 2.34 | 0.54 | 7.14 |
| the reverse | -5.55 | -1.42 | 4 | -6.44, -4.65 | -6.19 | -6.66 | 14.77 |
| switching | 4.45 | 1.29 | 8 | 4.09, 4.81 | 3.81 | 2.01 | 6.15 |

- **The premium is a poor guess, in both directions.** At the roll of 2023-12-29 BTC's future cost 17.57 % a year and the funding paid 31.59; at the next it cost 26.27 and the funding paid 13.48. The quarters of one version run from -416 to 608 bp.
- **Not shown is not refuted.** With quarters that far apart, switching would have had to make about 8 % a year to stand 2.4 standard errors above zero.
- **The marks are not all prices.** They agree to some 10 bp until the last hour and then part by up to 102, and the mark of ETH's contracts of December 2025 and March 2026 stood still about 100 bp above the perpetual's (`ends.py`). With every contract settling at the perpetual's last mark, switching makes 3.76, 1.14 standard errors; without the last two quarters as well, 2.32 and 0.60 (`settle.py`).

## The scripts

They ran from the repository root, from `.local/iter-224/`, where they and the saved answers are kept.

### `exists.py`

sha256 `bfd4bb43a72d62a45713c00e3002d18420244ea2a08597bee31d75ad95cf30dd`.

```python
"""Which dated futures of BTC and ETH have hourly marks, from when, and how often they traded. Counts only: no price is compared with another."""
import json, time, urllib.request, urllib.error
from datetime import datetime, timedelta, UTC
def g(u):
    for wait in (2, 5, 15, 30, None):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "curl"}), timeout=20))
        except urllib.error.HTTPError as e: return {"http": e.code}
        except OSError:
            if wait is None: raise
            time.sleep(wait)
def last_friday(y, m):
    d = datetime(y + (m == 12), m % 12 + 1, 1, tzinfo=UTC) - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - 4) % 7)
for base in ("XBT", "ETH", "SOL"):
    for y in (2023, 2024, 2025, 2026):
        for m in (3, 6, 9, 12):
            e = last_friday(y, m); s = f"FF_{base}USD_{e:%y%m%d}"; a, b = int((e - timedelta(days=200)).timestamp()), int((e + timedelta(days=1)).timestamp())
            mk = g(f"https://futures.kraken.com/api/charts/v1/mark/{s}/1d?from={a}&to={b}"); tr = g(f"https://futures.kraken.com/api/charts/v1/trade/{s}/1d?from={a}&to={b}")
            M, T = mk.get("candles") or [], tr.get("candles") or []; day = lambda c: f"{datetime.fromtimestamp(c['time'] / 1000, UTC):%Y-%m-%d}"
            traded = [c for c in T if float(c["volume"]) > 0]
            print(s, "marks", len(M), (day(M[0]), day(M[-1])) if M else mk, "| days traded", len(traded), "median coins a traded day", sorted(float(c["volume"]) for c in traded)[len(traded) // 2] if traded else 0)
f = g("https://futures.kraken.com/derivatives/api/v3/historical-funding-rates?symbol=PF_XBTUSD"); R = f.get("rates") or []; print("funding rows", len(R), R[0] if R else f, R[-1]["timestamp"] if R else "")
```

### `dated.py`

sha256 `460b0048ee21a50c1caf3684572eb8d4dbb7f15b640af8b14b0d714a3f28b4ab`. Its 40 mark files have sha256 `08e0e84653b039accc18810a88a25e60ea785a851d345f810998eeb700f9b85a` concatenated in the order of their names, and the funding file, `data/kraken-futures-panel/funding.parquet`, `e31dc498368bfd399e23578f40fa627589260f732597334066774fb9ba9fe26a`.

```python
"""Long the front quarterly future and short the perpetual of the same coin, or the reverse: what is left when both legs move with the coin and only
the dated future's premium, the perpetual's funding and the cost of trading remain.

dated.py selftest | pull | read DATA"""
import json, sys, time, urllib.error, urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent; COINS = ("XBT", "ETH"); HOUR = 3_600_000
ROLLS = [datetime(y, m, d, 8, tzinfo=UTC) for y, m, d in ((2023, 9, 29), (2023, 12, 29), (2024, 3, 29), (2024, 6, 28), (2024, 9, 27), (2024, 12, 27), (2025, 3, 28), (2025, 6, 27), (2025, 9, 26), (2025, 12, 26), (2026, 3, 27))]
IN, OUT = 10 + 5 + 1 + 5, 5 + 1 + 5  # bp: half the dated quote, a taker fee, half the perpetual's quote, a taker fee; at expiry the dated leg pays a fee and crosses nothing
GAP, WEEK, QUIET = 10.0, 168, 14  # the switching version: points a year between funding and premium that turn it, hours of funding it reads, last days it opens nothing in


def get(u):
    for wait in (2, 5, 15, 30, 60, None):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "curl"}), timeout=20))
        except urllib.error.HTTPError as e:
            if e.code < 500 or wait is None: raise
        except OSError:
            if wait is None: raise
        time.sleep(wait)


def pull():
    (HERE / "marks").mkdir(exist_ok=True)
    for c in COINS:
        for a, b in zip(ROLLS, ROLLS[1:]):
            for s in (f"FF_{c}USD_{b:%y%m%d}", f"PF_{c}USD"):
                out = {}; t = a - timedelta(days=8)
                while t < b + timedelta(hours=2):
                    u = min(t + timedelta(days=40), b + timedelta(hours=2)); r = get(f"https://futures.kraken.com/api/charts/v1/mark/{s}/1h?from={int(t.timestamp())}&to={int(u.timestamp())}")
                    if r.get("more_candles"): raise SystemExit(f"{s} {t}: more candles than one answer holds")
                    out |= {x["time"]: [float(x["open"]), float(x["close"])] for x in r["candles"]}; t = u
                (HERE / "marks" / f"{s}-{b:%y%m%d}.json").write_text(json.dumps(sorted([k, *v] for k, v in out.items()))); print(s, f"{b:%Y-%m-%d}", len(out), flush=True)


def quarter(dated, perp, rate, a, b):
    """Day by day from roll to expiry: what a long of the dated future and a short of the perpetual made gross, as a share of the perpetual's price at the roll, and
    what each morning knew, the premium and the last week's funding, both in % a year. `dated` and `perp` are {hour: [open, close]}, `rate` {hour: funding over that hour}."""
    hours = range(a, b, HOUR); miss = sum(h not in dated or h not in perp for h in hours); lost = sum(h not in rate for h in hours); p0 = perp[a][0]; gain, know = [], []
    for d in range(a, b, 24 * HOUR):
        e = min(d + 24 * HOUR, b); at = lambda m: m[e][0] if e < b else m[e - HOUR][1]
        gain.append(((at(dated) - dated[d][0]) - (at(perp) - perp[d][0]) + sum(rate.get(h, 0.0) * perp[h][0] for h in range(d, e, HOUR) if h in perp)) / p0)
        know.append([(dated[d][0] / perp[d][0] - 1) * 365 * 24 * HOUR / (b - d) * 100, np.mean([rate.get(h, np.nan) for h in range(d - WEEK * HOUR, d, HOUR)]) * 876_000])  # a week with a missing hour opens nothing
    return np.array(gain), np.array(know), miss, lost


def turns(know):
    """The switching version's side each day: 1 long the dated future and short the perpetual, -1 the reverse, 0 nothing yet."""
    side, out = 0, []
    for k, (premium, funding) in enumerate(know):
        if len(know) - k > QUIET and abs(funding - premium) > GAP: side = 1 if funding > premium else -1
        out.append(side)
    return np.array(out, dtype=float)


def net(gain, side, stress=1.0):
    """bp of the notional by day: the side's gain less 21 bp for each unit of both legs opened or closed on the way and 11 for what expires."""
    s = np.append(0.0, side); cost = np.abs(np.diff(s)) * IN; cost[-1] += abs(side[-1]) * OUT
    return gain * side * 1e4 - stress * cost


def report(q):
    """`q` is {coin: [(gain, know), ...] by quarter}. Every version's five lines."""
    n = len(next(iter(q.values()))); years = sum(len(g) for g, _ in next(iter(q.values()))) / 365
    for name, f in (("long dated, short perpetual", lambda k: np.ones(len(k))), ("short dated, long perpetual", lambda k: -np.ones(len(k))), ("switching", turns)):
        t = {s: np.array([[net(g, f(k), x).sum() for g, k in q[c]] for c in q]) for s, x in (("plain", 1.0), ("dear", 1.5))}; by = t["plain"].mean(0); year = by.sum() / years
        less = np.array([np.delete(by, i).sum() / (years * (n - 1) / n) for i in range(n)]); se = np.sqrt((n - 1) / n * ((less - less.mean()) ** 2).sum()); coins = t["plain"].sum(1) / years
        run = np.cumsum(np.concatenate([np.mean([net(q[c][i][0], f(q[c][i][1])) for c in q], axis=0) for i in range(n)])); fall = (np.maximum.accumulate(np.append(0, run)) - np.append(0, run)).max()
        lines = [year >= 300 and year >= 2.4 * se, (by > 0).sum() >= 0.7 * n, (coins > 0).all(), t["dear"].mean(0).sum() > 0 and by.sum() - by.max() > 0]
        print(f"{name:28} net {year / 100:6.2f} % a year (t {year / se if se else 0:5.2f}), quarters above zero {(by > 0).sum()} of {n}, by coin {dict(zip(q, (coins / 100).round(2).tolist()))}, costs half as high again {t['dear'].mean(0).sum() / years / 100:.2f}, without the best quarter {(by.sum() - by.max()) / years / 100:.2f}, deepest fall {fall / 100:.2f} %, days held {np.mean([np.abs(f(k)).mean() for c in q for _, k in q[c]]) * 100:.0f} % | lines {lines}")
        print("   by quarter, bp:", by.round(0).astype(int).tolist())


def read(data):
    import polars as pl
    f = pl.read_parquet(Path(data) / "kraken-futures-panel" / "funding.parquet"); q = {}
    for c in COINS:
        g = f.filter(pl.col("contract") == f"PF_{c}USD"); rate = dict(zip([int(t.timestamp() * 1000) for t in g["ts"].to_list()], g["funding_rate"].to_list())); q[c] = []
        for a, b in zip(ROLLS, ROLLS[1:]):
            m = [{int(t): v for t, *v in json.loads((HERE / "marks" / f"{s}-{b:%y%m%d}.json").read_text())} for s in (f"FF_{c}USD_{b:%y%m%d}", f"PF_{c}USD")]
            gain, know, miss, lost = quarter(*m, rate, int(a.timestamp() * 1000), int(b.timestamp() * 1000)); q[c].append((gain, know))
            print(c, f"{a:%Y-%m-%d} to {b:%Y-%m-%d} | hours without a mark {miss}, without a funding rate {lost} | premium at the roll {know[0][0]:6.2f} % a year, funding paid {np.sum([rate.get(h, 0) for h in range(int(a.timestamp() * 1000), int(b.timestamp() * 1000), HOUR)]) * 365 / len(gain) * 100:6.2f} % a year, left at the end {(m[0][int(b.timestamp() * 1000) - HOUR][1] / m[1][int(b.timestamp() * 1000) - HOUR][1] - 1) * 1e4:.1f} bp")
    report(q)


def selftest():
    rng = np.random.default_rng(1); a, b = 0, 91 * 24 * HOUR; hs = list(range(-8 * 24 * HOUR, b + HOUR, HOUR)); p = 100 * np.exp(np.cumsum(rng.normal(0, 0.005, len(hs)))); perp = {h: [x, x] for h, x in zip(hs, p)}
    prem = lambda h, y: 1 + y * max(b - h, 0) / (365 * 24 * HOUR); dated = lambda y: {h: [x * prem(h, y), x * prem(h + HOUR, y)] for h, x in zip(hs, p)}; pay = lambda y: {h: y / 8760 for h in hs}
    g, k, miss, lost = quarter(dated(0.10), perp, pay(0.10), a, b); assert (miss, lost, len(g)) == (0, 0, 91) and abs(g.sum()) < 0.01 and np.isclose(k[0], [10, 10], atol=0.01).all() and (turns(k) == 0).all()  # a fair premium: nothing to earn
    g, k, *_ = quarter(dated(0.0), perp, pay(0.40), a, b); want = 0.40 * 91 / 365 * np.mean(p[8 * 24 :]) / p[8 * 24]; assert np.isclose(g.sum(), want, rtol=0.01) and (turns(k) == 1).all() and np.isclose(net(g, turns(k)).sum(), g.sum() * 1e4 - 32)  # planted: the funding, whole, less 32 bp
    g, k, *_ = quarter(dated(0.40), perp, pay(0.0), a, b); assert (turns(k) == -1).all() and net(g, turns(k)).sum() > 0.8 * 0.4 * 91 / 365 * 1e4
    short = {h: v for h, v in pay(0.40).items() if h >= 0}; g, k, _, lost = quarter(dated(0.0), perp, short, a, b); assert lost == 0 and (turns(k)[:7] == 0).all() and (turns(k)[7:] == 1).all()
    late = np.array([[0.0, 0.0]] * 80 + [[0.0, 50.0]] * 11); assert (turns(late) == 0).all() and np.isclose(net(np.zeros(3), np.array([1.0, -1.0, -1.0])).sum(), -(21 + 42 + 11))
    print("selftest ok")


if __name__ == "__main__": {"selftest": selftest, "pull": pull, "read": lambda: read(sys.argv[2])}[sys.argv[1]]()
```

### `ends.py`

sha256 `f9b232fc2dc6c6da98b788090735847fc377dec245fba3f768f77a97bf4573a8`.

```python
"""The last hours before each expiry: the dated future's mark and its trades against the perpetual's mark, in bp. Says whether the two marks meet."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); import dated as d
for c in d.COINS:
    for b in d.ROLLS[1:]:
        e = int(b.timestamp() * 1000); s = f"FF_{c}USD_{b:%y%m%d}"; f, p = ({int(t): v for t, *v in json.loads((d.HERE / "marks" / f"{n}-{b:%y%m%d}.json").read_text())} for n in (s, f"PF_{c}USD"))
        tr = {int(x["time"]): (float(x["close"]), float(x["volume"])) for x in d.get(f"https://futures.kraken.com/api/charts/v1/trade/{s}/1h?from={e // 1000 - 30 * 3600}&to={e // 1000 + 3600}")["candles"]}
        row = [f"{(f[h][1] / p[h][1] - 1) * 1e4:6.1f}" if h in f and h in p else "   -  " for h in range(e - 8 * d.HOUR, e + d.HOUR, d.HOUR)]
        last = [(round((v - p[h][1]) / p[h][1] * 1e4, 1), q) for h, (v, q) in sorted(tr.items())[-4:] if h in p]
        move = (p[e - d.HOUR][1] / p[e - 2 * d.HOUR][1] - 1) * 1e4
        print(s, "mark to mark by hour, the last eight and the one after:", *row, "| perpetual's last hour", round(move, 1), "| last hours' trades (bp, coins)", last)
```

### `settle.py`

sha256 `7e5d02a9706dd871fe830073128b6ab5b4a3a759a83995930ec7ddc925da7be7`.

```python
"""dated.py's three versions again with every dated future settling at the perpetual's last mark, with and without the two ETH contracts whose mark stood
still 1 % above the perpetual's. Beside the verdict, deciding nothing.

settle.py DATA"""
import contextlib, io, json, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent)); import dated as d

kept = {}


def book(data, meet):
    """dated.read's quarters, the dated future's last close put on the perpetual's when `meet`."""
    true = d.quarter

    def quarter(f, p, rate, a, b):
        if meet: f = {**f, b - d.HOUR: [f[b - d.HOUR][0], p[b - d.HOUR][1]]}
        return true(f, p, rate, a, b)

    d.quarter, report, d.report = quarter, d.report, kept.update
    try:
        with contextlib.redirect_stdout(io.StringIO()): d.read(data)
    finally: d.quarter, d.report = true, report
    return dict(kept)


if __name__ == "__main__":
    print("as dated.py reads them"); d.report(book(sys.argv[1], False)); print("every dated future settling at the perpetual's last mark"); q = book(sys.argv[1], True); d.report(q)
    print("the same over the eight quarters to 2025-09-26"); d.report({c: v[:8] for c, v in q.items()})
```
