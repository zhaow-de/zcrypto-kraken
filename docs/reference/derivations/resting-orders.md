# What a resting order earns on Kraken's smaller perpetuals

The scripts behind the `[iter-223]` entries of `docs/research/10.phase4-decisions.md`. The question: **when a small account leaves orders resting inside the wide quotes of Kraken's smaller perpetuals, is there anything left of the width once the price has moved on?** No forecast is involved and no order is placed.

## Why ask

- A resting trade pays 0.02 % on Kraken's perpetuals against 0.40 % on spot, so the width of a quote can outweigh the fee. On 2026-12-17 at 20:24 UTC 103 of 154 crypto contracts were quoted 5 bp a side or wider (`perp_pie.py`); the 35 chosen below traded 33 million USD in 24 hours.
- What speaks against it: whoever crosses a wide quote may know where the price goes next, and then the width is the price of being wrong. That is measurable. Kraken publishes every execution of its perpetuals, with the mark price and when the resting order was last placed, changed or partly filled.

## The rule and the lines, fixed before any gain was added up

Written and committed before `resting.py pull` first ran.

- **Contracts.** Every crypto perpetual quoted 5 bp a side or wider that traded 100,000 USD or more in the 24 hours before the list was drawn. Single shares, indices, metals and currencies are out.
- **Days.** The 1st and the 15th of each month from 2026-05-15 to 2026-12-01, 14 days, whole.
- **The gain.** For every execution, the resting side's: the taker's side times the fill price less the mark price at the first whole minute five minutes or more later, over the mark at the fill, in bp, less the 2 bp maker fee. One minute and thirty minutes are printed beside it.
- **Orders like ours.** The fills of orders that had rested 10 seconds or more since they were last placed or changed. A fast firm's order is seconds old or less; ours would not be. Each fill counts at no more than 500 USD, the most one order of ours would hold.
- **The average** is each day's, weighted by the capped size, and then the plain mean of the 14 days; the standard error is the days'.

The idea goes on when all four hold for those fills:

1. The gain after five minutes is 3 bp or more, and 2 standard errors or more above zero.
2. It is still above zero after thirty minutes.
3. It is above zero in 60 % or more of the contracts with 200 such fills or more.
4. A tenth of it is worth 2 USD a day or more.

Known before the lines were written: the widths and volumes `perp_pie.py` prints, two single executions read for their format, and how many rows six requests returned.

## What it said

**The idea fails three of its four lines.** 761,084 executions worth 260.6 million USD on 35 contracts; orders that had rested 10 seconds or more took 22.3 % of the capped volume. In bp, after the fee:

| Orders that had rested | over the mark at the fill | after 1 minute | after 5 minutes | after 30 minutes |
| -- | -- | -- | -- | -- |
| under 1 second | 9.03 | -1.39 | -1.50 | -1.13 |
| 1 to 10 seconds | 11.74 | 1.17 | 1.08 | 1.10 |
| **10 seconds or more** | **12.87** | 0.24 | **-0.26** | 1.15 |

- **The width is the price of being wrong.** A taker paid 12.87 bp over the mark; in five minutes the mark moved 11.13 of it and the fee took 2. Two standard errors up the gain is 1.15 bp, against a line of 3.
- 19 of 35 contracts were above zero (21, the line's 60 %, averaged by day); a tenth of the gain is -7.36 USD a day.
- The verdict does not hang on one contract or on the weighting: -0.42 with every fill alike, -0.19 without the worst contract, -0.29 without the best. With no cap on a fill it is 2.01, still under the line.

## A second question, its rule and lines fixed before its days were fetched

Some contracts may pay a resting order and others not. Split into halves, the fourteen days say so faintly: the contracts at 3 bp or more in one half made 2.70, 3.13 and 4.77 bp in the other, on three ways of splitting, and the contracts' ranks agreed at 0.18 to 0.27 (`bend.py`). That was seen after the first answer, so it is a question and not a result.

- **Contracts.** The twelve whose fills of orders 10 seconds old or older gained 3 bp or more over the fourteen days: MOVR, NIGHT, ETC, EIGEN, RAY, ATOM, SYRUP, KAS, MUBARAK, MON, JASMY, XPL.
- **Days.** The 5th, 10th, 20th and 25th of each month from 2026-05-20 to 2026-12-10, 28 days, none of them among the fourteen.
- **The gain and the four lines** are the first question's, word for word.

## What the second question said

**The twelve contracts pass all four lines.** 255,448 executions of 68.0 million USD on the 28 days; orders that had rested 10 seconds or more took 27.2 % of the capped volume and 18.84 bp over the mark. After the fee they kept 2.72 bp after one minute, **3.83 after five** (5.60 standard errors) and 5.96 after thirty. Nine of the twelve were above zero, and a tenth of the gain was 14.71 USD a day. Line 1 hangs on Kraken's clock, which a partial fill restarts: 1.58 bp from the first part.

**The pass is not for an order inside the quote.** With each taker's sweep taken apart (`sweep.py`, which prints the second agent's figures), the fills at its best price, 66 % of the volume, lost 1.98 bp after five minutes and fail all four lines; those at the deeper prices made 15.12. An order inside the quote is the best price, so the measurement of our own place in the queue, its rule at 8a8029d28, was dropped before an hour of it was fetched.

## A third question: orders that wait far away, its rule and lines fixed before its days were fetched

A large market order on a thin book overshoots, and the price comes back. An order waiting far from the price is reached by little else. `wait.py` tries that on the 42 days already used: in a contract without a position, one bid and one ask of 500 USD a minute, K times the standard deviation of the last 60 one-minute moves of the mark away from it and 50 bp at least; arriving a second late and resting 60 seconds; filled by what takers took at a strictly worse price, or whole when the other side traded at or past it; closed after a holding time at the price the next taker on our side got. Net of 2 bp in and 5 bp out, after 30 minutes, in bp:

| Distance, K | 5 | 8 | 12 | 16 |
| -- | -- | -- | -- | -- |
| first 14 days, the twelve contracts | -3.55 | 24.24 | 67.72 | 42.93 |
| first 14 days, the other 23 | -8.67 | 17.04 | 34.84 | 42.64 |
| 28 days, the twelve | -16.34 | 13.24 | 61.77 | 99.16 |

Eleven distances and three holding times were tried on these days, all after the fact, so this too is a question. The page had said, before the second question's days were fetched, that no third choice would follow; this one does, because the check moved the gain away from the quote. One rule goes to days not read:

- **The rule.** K of 12, 30 minutes, on all 35 contracts of the first question.
- **Days.** The 3rd, 8th, 13th, 18th, 23rd and 28th of each month from 2025-12-18 to 2026-12-13, 72 days, none used above. Some of them, and of the days of both questions before, lie in the spent holdout's window, 2026-04-01 to 2026-07-09: what they say is a search's and no out-of-sample evidence (`[iter-176]`).
- **The way out.** Where no taker came within ten minutes, the mark less the day's median distance of a trade from the mark.

It goes to the owner as a candidate when all five hold:

1. 20 bp a trade or more, net of both fees, weighted by the USD filled, and 2 standard errors or more above zero, leaving out one day at a time.
2. Above zero in the first 36 days and in the last 36.
3. Above zero in 60 % or more of the contracts with 10 trades or more.
4. Above zero without its best day, and among the trades whose way out was a real price.
5. 5 USD a day or more.

Other distances and holding times are printed beside and decide nothing. A pass opens no family and places no order: a trial, its budget and its days are the owner's.

## What the third question said

**The rule fails four of its five lines, and the idea ends here.** 1,117 trades on 72 days, mean 353 USD, median 118 bp away:

| Line | Asked | Read |
| -- | -- | -- |
| 1. net a trade | 20 bp and 2 standard errors | 5.15 bp, 0.45 standard errors |
| 2. each half of the days above zero | both | -4.98 bp, then 13.07 |
| 3. contracts above zero | 60 % | 21 of 33, 64 % |
| 4. without the best day; way out at a real price | both above zero | 2.50 bp; -3.92 bp |
| 5. USD a day | 5 | 2.82 |

- **Where the gain goes.** Against the mark the trades made 32.43 bp after the maker fee; the way out, its 5 bp fee among it, took 27 of them.
- **What it risks.** The worst day lost 259.89 USD on 11 trades with no more than two open at once, the second worst 170.29 with 18. The fullest half hour, 31 positions when all 35 contracts fell on 2026-11-08, by 4 % in the middle, made 81.38 (`crowd.py`). The running total fell by 424.44 at its deepest to end at 202.93.
- At a distance of 16 the trades made 32.59 bp, 1.54 standard errors, 8.24 USD a day with a worst day of -226.42. It was not the rule, and it would fail the first line.

## What was looked at first and fell away

Kraken's stock and fund tokens, where a resting order pays nothing. An EEA client cannot use their order book, in Kraken Pro or through the API, only convert at a fee of 1 % (Kraken's support pages "xstocks-availability" and "xstocks-faq", both updated 2026-11-11). The same closes a slow trend on fund tokens, which would have paid no funding.

## The scripts

They ran from the repository root, from `.local/iter-223/`, where they and the saved answers are kept.

### `perp_pie.py`

sha256 `c44d61275fdd472ab791ff69d093723a2b056a2fefb70b6ae2ebb67c67d90461`.

```python
"""The most every resting order on Kraken's perpetuals together could have earned in the last 24 hours: each contract's dollar volume times half
its quoted width now, less the 2 bp maker fee. Same line as pie.py's, written before the first run: under 20 USD a day over the contracts quoted
5 bp a side or wider, the idea stops."""
import json, urllib.request
g = lambda u: json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "curl"}), timeout=60))
t = g("https://futures.kraken.com/derivatives/api/v3/tickers")["tickers"]; ins = {x["symbol"]: x for x in g("https://futures.kraken.com/derivatives/api/v3/instruments")["instruments"]}
rows = []
for x in t:
    s = x["symbol"]
    if not s.startswith("PF_") or x.get("suspended") or not x.get("bid") or not x.get("ask"): continue
    b, a, v = float(x["bid"]), float(x["ask"]), float(x.get("volumeQuote") or 0)
    if a > b: h = (a - b) / (a + b) * 1e4; rows.append((v * (h - 2) / 1e4, h, v, s, ins.get(s, {}).get("category"), bool(ins.get(s, {}).get("tradfi")) or ins.get(s, {}).get("category") in ("Equities", "Commodities", "xStocks", "Indices", "Forex", "ETFs", "Pre-IPO")))
rows.sort(reverse=True); wide = [x for x in rows if x[1] >= 5]
for lab, f in (("crypto", lambda x: not x[5]), ("other", lambda x: x[5])):
    q = [x for x in rows if f(x)]; w = [x for x in wide if f(x)]
    print(lab, len(q), "contracts,", len(w), "at 5 bp a side or wider; volume of the wide ones USD", round(sum(x[2] for x in w)), "bound USD a day", round(sum(x[0] for x in w), 2), "| half width, quartiles", [round(sorted(x[1] for x in q)[int(len(q) * p)], 1) for p in (.25, .5, .75)])
for x in rows[:16]: print(f"{x[3]:16} bound {x[0]:8.2f} USD, half width {x[1]:6.1f} bp, volume {x[2]:11.0f} USD {x[4]}")
```

### `resting.py`

sha256 `8273baa174116ad1c55f020d67cbdf0df39f9e3765db37c39d55189e25cdd293`. Its 490 execution files, reduced to the fields named in the program and read on 2026-12-17, have sha256 `5da48e971f3b06e49c0559ee8e8dcd40f9ea4fe61065eabbb67bd32513097d80` concatenated in the order of their names, and the 490 mark files `377ba8352b431e6a02e29b8b4d47e5e57d51e93614531b7368d983ea6236d819`.

```python
"""What a resting order on Kraken's smaller perpetuals earns once the price has moved on: every public execution of fourteen days, the maker's
side of it against the mark price five minutes later, less the 2 bp maker fee.

resting.py contracts OUT | pull | selftest | read"""
import json, sys, time, urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent; FILLS, MARKS, LIST = HERE / "fills", HERE / "marks", HERE / "contracts.json"
DAYS = [datetime(2026, m, d, tzinfo=UTC) for m in range(5, 13) for d in (1, 15) if (5, 15) <= (m, d) <= (12, 1)]
FEE, OURS, AGE, AHEAD = 2.0, 500.0, 10_000, (1, 5, 30)  # bp; USD, the most one order of ours holds; ms a fill's order had rested; minutes
OUT_OF_CRYPTO = ("Equities", "Commodities", "xStocks", "Indices", "Forex", "ETFs", "Pre-IPO")
FIELDS = ("at", "taker", "price", "mark", "usd", "age", "market")


def get(url):
    for wait in (2, 10, 30, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "curl"}), timeout=60) as r: return json.load(r)
        except Exception as e:
            if wait is None: raise
            print("again in", wait, repr(e)[:120], flush=True); time.sleep(wait)


def contracts(out):
    """Crypto perpetuals quoted 5 bp a side or wider now that traded 100,000 USD or more in the last 24 hours."""
    ins = {x["symbol"]: x for x in get("https://futures.kraken.com/derivatives/api/v3/instruments")["instruments"]}; keep = {}
    for x in get("https://futures.kraken.com/derivatives/api/v3/tickers")["tickers"]:
        s = x["symbol"]
        if not s.startswith("PF_") or x.get("suspended") or not x.get("bid") or not x.get("ask") or ins.get(s, {}).get("tradfi") or ins.get(s, {}).get("category") in OUT_OF_CRYPTO: continue
        b, a, v = float(x["bid"]), float(x["ask"]), float(x.get("volumeQuote") or 0); h = (a - b) / (a + b) * 1e4
        if h >= 5 and v >= 1e5: keep[s] = [round(h, 1), round(v)]
    Path(out).write_text(json.dumps({"at": datetime.now(UTC).isoformat(timespec="seconds"), "contracts": keep}, indent=0)); print(len(keep), "contracts, 24-hour volume USD", sum(v for _, v in keep.values()))


def row(x):
    e = x["event"]["Execution"]["execution"]; m, t = e["makerOrder"], e["takerOrder"]
    return [e["timestamp"], 1 if t["direction"] == "Buy" else -1, float(e["price"]), float(e["markPrice"]), float(e["usdValue"]), e["timestamp"] - m["lastUpdateTimestamp"], int(t["orderType"] == "Market")]


def pull():
    for s in json.loads(LIST.read_text())["contracts"]:
        for d in DAYS:
            a = int(d.timestamp() * 1000); f, m = FILLS / f"{s}-{d:%Y%m%d}.json", MARKS / f"{s}-{d:%Y%m%d}.json"
            if not f.exists():
                rows, token = [], None
                while True:
                    r = get(f"https://futures.kraken.com/api/history/v3/market/{s}/executions?sort=asc&count=1000&since={a}&before={a + 86400000}" + (f"&continuationToken={token}" if token else ""))
                    rows += [row(x) for x in r["elements"]]; token = r.get("continuationToken"); time.sleep(0.2)
                    if not token or not r["elements"]: break
                f.write_text(json.dumps(rows))
            if not m.exists():
                r = get(f"https://futures.kraken.com/api/charts/v1/mark/{s}/1m?from={a // 1000}&to={a // 1000 + 86400 + 1900}")
                m.write_text(json.dumps([[c["time"], float(c["open"])] for c in r["candles"]])); time.sleep(0.2)
        print(s, sum(len(json.loads((FILLS / f"{s}-{d:%Y%m%d}.json").read_text())) for d in DAYS), flush=True)
    print("done", flush=True)


def gains(fills, marks, minutes):
    """The maker's gain of each fill in bp: the taker's side times the fill price less the mark at the first whole minute `minutes` after it."""
    then = (np.ceil(fills[:, 0] / 60000) + minutes) * 60000; at = {int(t): p for t, p in marks}
    later = np.array([at.get(int(t), np.nan) for t in then])
    return fills[:, 1] * (fills[:, 2] - later) / fills[:, 3] * 1e4 - FEE


def table():
    out = []
    for i, s in enumerate(json.loads(LIST.read_text())["contracts"]):
        for j, d in enumerate(DAYS):
            f = np.array(json.loads((FILLS / f"{s}-{d:%Y%m%d}.json").read_text()), dtype=float).reshape(-1, len(FIELDS))
            if len(f): m = json.loads((MARKS / f"{s}-{d:%Y%m%d}.json").read_text()); out.append(np.column_stack([np.full(len(f), i), np.full(len(f), j), f[:, 5], np.minimum(f[:, 4], OURS), f[:, 4], f[:, 1] * (f[:, 2] - f[:, 3]) / f[:, 3] * 1e4, *(gains(f, m, h) for h in AHEAD)]))
    return np.vstack(out)


def day_means(t, col, pick):
    ok = pick & ~np.isnan(t[:, col]); return np.array([np.average(t[ok & (t[:, 1] == j), col], weights=t[ok & (t[:, 1] == j), 3]) if (ok & (t[:, 1] == j)).any() else np.nan for j in np.unique(t[:, 1])])


def read():
    t = table(); names = list(json.loads(LIST.read_text())["contracts"]); old = t[:, 2] >= AGE; days = len(np.unique(t[:, 1])); five = 6 + AHEAD.index(5)
    print(f"{len(t)} executions, {days} days, {len(names)} contracts, USD {t[:, 4].sum():.0f}; {100 * old.mean():.1f} % of the fills and {100 * t[old, 4].sum() / t[:, 4].sum():.1f} % of the volume from orders 10 s old or older; without a later mark {int(np.isnan(t[:, five]).sum())}")
    for lab, p in (("all", old | ~old), ("under 1 s", t[:, 2] < 1000), ("1 to 10 s", (t[:, 2] >= 1000) & ~old), ("10 to 60 s", old & (t[:, 2] < 60000)), ("60 s and older", t[:, 2] >= 60000), ("10 s and older", old)):
        m = [day_means(t, 6 + k, p) for k in range(len(AHEAD))]; q = day_means(t, 5, p)
        print(f"{lab:15} share of capped volume {100 * t[p, 3].sum() / t[:, 3].sum():5.1f} % | over the mark at the fill {np.nanmean(q):6.2f} bp | after the fee, bp: " + ", ".join(f"{h} min {np.nanmean(x):6.2f} (t {np.nanmean(x) / np.nanstd(x, ddof=1) * np.sqrt(np.isfinite(x).sum()):5.2f})" for h, x in zip(AHEAD, m)))
    g = day_means(t, five, old); print("by day, 10 s and older, 5 min:", np.round(g, 2).tolist())
    c = {n: np.average(t[k, five], weights=t[k, 3]) for i, n in enumerate(names) if (k := old & (t[:, 0] == i) & ~np.isnan(t[:, five])).sum() >= 200}
    ok = old & ~np.isnan(t[:, five]); money = (t[ok, 3] * t[ok, five]).sum() / 1e4 / days
    print(f"contracts with 200 such fills {len(c)}, above zero {sum(v > 0 for v in c.values())}; capped gain of them all, USD a day {money:.2f}, a tenth of it {money / 10:.2f}")
    print("best", {k: round(float(v), 1) for k, v in sorted(c.items(), key=lambda z: -z[1])[:8]}, "worst", {k: round(float(v), 1) for k, v in sorted(c.items(), key=lambda z: z[1])[:8]})


def selftest():
    n = 4000; rng = np.random.default_rng(1); at = np.sort(rng.integers(0, 86400000, n)); side = rng.choice([-1, 1], n); marks = [[60000 * k, 100.0] for k in range(1475)]
    f = np.column_stack([at, side, 100 * (1 + side * 10e-4), np.full(n, 100.0), np.full(n, 50.0), np.full(n, 20000), np.zeros(n)]).astype(float)
    assert np.allclose(gains(f, marks, 5), 10 - FEE)  # bought 10 bp over a still mark: the width less the fee
    jump = [[t, 100.0 + (0.2 if t >= 43200000 else 0)] for t, _ in marks]; g = gains(f, jump, 5); near = (at < 43200000) & (at > 43200000 - 4 * 60000)
    assert np.allclose(g[near & (side == 1)], 10 - 20 - FEE) and np.allclose(g[near & (side == -1)], 10 + 20 - FEE) and np.allclose(g[at < 43200000 - 7 * 60000], 10 - FEE)
    walk = 100 * np.exp(np.cumsum(rng.normal(0, 5e-4, 1475))); m = [[60000 * k, p] for k, p in enumerate(walk)]; now = walk[(at // 60000).astype(int)]
    blind = np.column_stack([at, side, now, now, np.full(n, 50.0), np.full(n, 20000), np.zeros(n)]).astype(float); assert abs(gains(blind, m, 5).mean() + FEE) < 1.0  # no width and no knowledge: the fee
    knows = blind.copy(); up = np.array([walk[int(t // 60000) + 6] for t in at]) > now; knows[:, 1] = np.where(up, 1, -1); assert gains(knows, m, 5).mean() < -FEE - 5  # takers who know the next minutes
    assert np.isnan(gains(f, marks[:10], 5)[-1]) and len(DAYS) == 14; print("selftest ok")


if __name__ == "__main__":
    {"contracts": contracts, "pull": pull, "selftest": selftest, "read": read}[sys.argv[1]](*sys.argv[2:])
```

### `bend.py`

sha256 `4469dcd9a75f8901f2496a86f1eb3155fd4ea99bb1dae3e2f57369f60e585432`.

```python
"""How far the result of resting.py bends, and whether a contract's gain in one half of the days says anything about the other half."""
import json, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent)); import resting as r

t = r.table(); names = list(json.loads(r.LIST.read_text())["contracts"]); five = 6 + r.AHEAD.index(5); old = t[:, 2] >= r.AGE; days = np.unique(t[:, 1])
def show(lab, p, w=3, col=five):
    q = t.copy(); q[:, 3] = 1.0 if w is None else t[:, w]; m = r.day_means(q, col, p); m = m[np.isfinite(m)]; se = m.std(ddof=1) / np.sqrt(len(m))
    print(f"{lab:44} {m.mean():6.2f} bp, two standard errors up {m.mean() + 2 * se:6.2f}")
show("the rule", old); show("no cap on a fill", old, 4); show("every fill alike", old, None); show("market orders' and others' fills, 60 s and older", t[:, 2] >= 60000)
per = {i: np.average(t[k, five], weights=t[k, 3]) for i in range(len(names)) if (k := old & (t[:, 0] == i)).any()}
worst, best = min(per, key=per.get), max(per, key=per.get); show(f"without the worst contract, {names[worst]}", old & (t[:, 0] != worst)); show(f"without the best, {names[best]}", old & (t[:, 0] != best))
size = {i: t[old & (t[:, 0] == i), 3].sum() for i in per}; big = max(size, key=size.get); show(f"without the one traded most, {names[big]}", old & (t[:, 0] != big))
def half(which): return np.array([np.average(t[k, five], weights=t[k, 3]) if (k := old & (t[:, 0] == i) & np.isin(t[:, 1], which)).sum() >= 100 else np.nan for i in range(len(names))])
def halves(a, b):
    x, y = half(a), half(b); ok = np.isfinite(x) & np.isfinite(y); rank = lambda v: np.argsort(np.argsort(v)); good = ok & (x >= 3)
    money = lambda d: sum((t[k, 3] * t[k, five]).sum() for i in np.flatnonzero(good) if (k := old & (t[:, 0] == i) & np.isin(t[:, 1], d)).any()) / 1e4 / len(d) / 10
    return ok.sum(), np.corrcoef(rank(x[ok]), rank(y[ok]))[0, 1], good.sum(), np.mean(y[good]), money(a), money(b)
for lab, a, b in (("first seven days, then the last seven", days[:7], days[7:]), ("odd days, then even", days[::2], days[1::2]), ("the last seven, then the first", days[7:], days[:7])):
    n, c, g, y, ma, mb = halves(a, b); print(f"{lab:40} {n} contracts, rank correlation {c:5.2f}; {g} at 3 bp or more in the first part made {y:5.2f} bp in the second; a tenth of their gain USD a day {ma:.2f}, then {mb:.2f}")
one = sum((t[k, 3] * t[k, five]).sum() for i, v in per.items() if v >= 3 and (k := old & (t[:, 0] == i)).any()) / 1e4 / len(days) / 10
print(f"chosen with hindsight, every contract at 3 bp or more ({sum(v >= 3 for v in per.values())}): a tenth of their gain is USD a day {one:.2f}")
```

### `again.py`

sha256 `95c33cee6600decd84cae505ba31f0f36fde5213b927810e17ce00c8ed4f8d1b`. Its 336 execution files have sha256 `b98dccb24d7d518f469ad84aa3a92ca58cf0d7cb8a6ff3afb02592f2507652a8` concatenated in the order of their names, and the 336 mark files `f714d3f21f1dbc9994b8da42a6104ac87c25a2f36510d059f6ca5247171d4ae0`.

```python
"""The contracts whose older resting orders gained 3 bp or more over resting.py's fourteen days, measured by the same rule on 28 other days.

again.py contracts | pull | read"""
import json, sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent)); import resting as r

HERE = Path(__file__).parent / "again"
DAYS = [datetime(2026, m, d, tzinfo=UTC) for m in range(5, 13) for d in (5, 10, 20, 25) if (5, 20) <= (m, d) <= (12, 10)]


def contracts():
    t = r.table(); names = json.loads(r.LIST.read_text())["contracts"]; five = 6 + r.AHEAD.index(5); old = t[:, 2] >= r.AGE; keep = {}
    for i, n in enumerate(names):
        k = old & (t[:, 0] == i)
        if (gain := np.average(t[k, five], weights=t[k, 3])) >= 3: keep[n] = round(float(gain), 2)
    (HERE / "contracts.json").write_text(json.dumps({"contracts": keep}, indent=0)); print(len(keep), keep)


if __name__ == "__main__":
    for d in ("fills", "marks"): (HERE / d).mkdir(parents=True, exist_ok=True)
    if sys.argv[1] == "contracts": contracts()
    else:
        assert len(DAYS) == 28 and not set(DAYS) & set(r.DAYS)
        r.DAYS, r.LIST, r.FILLS, r.MARKS = DAYS, HERE / "contracts.json", HERE / "fills", HERE / "marks"; {"pull": r.pull, "read": r.read}[sys.argv[1]]()
```

### `sweep.py`

sha256 `3d31dfa64403074c00c266221d1bb46f68dd54b0f8f5b6d6b1540dbf29960971`.

```python
"""The two answers of resting.py and again.py taken apart: the fills at the best price of each taker's sweep, the deeper ones, orders aged from their
first part instead of their last fill, and the contracts above zero when each is averaged by day."""
import json, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent)); import resting as r


def load(folder):
    """[contract, day, gain after 5 min in bp, after 30, capped USD, rested 10 s, rested 10 s from the first part, at the sweep's best price] by fill."""
    out = []
    for f in sorted((folder / "fills").glob("*.json")):
        a = np.array(json.loads(f.read_text()), dtype=float).reshape(-1, 7); c, day = f.stem.rsplit("-", 1)
        if not len(a): continue
        a = a[np.argsort(a[:, 0], kind="stable")]; at, side, price, mark, usd, age, _ = a.T; m = {int(t): p for t, p in json.loads((folder / "marks" / f.name).read_text())}
        gain = [side * (price - np.array([m.get(int(np.ceil((t + k * 60_000) / 60_000) * 60_000), np.nan) for t in at])) / mark * 1e4 - r.FEE for k in (5, 30)]
        placed, first = at - age, {}; root = placed.copy()  # a part fill restarts Kraken's clock: an order last changed at the moment of a fill at its price and side is that fill's order
        for i in range(len(a)): root[i] = first.get((side[i], price[i], placed[i]), placed[i]) if age[i] >= 0 else placed[i]; k = (side[i], price[i], at[i]); first[k] = min(first.get(k, root[i]), root[i])
        _, sweep = np.unique(np.column_stack([at, side]), axis=0, return_inverse=True); sweep = sweep.ravel(); best = np.full(sweep.max() + 1, np.inf); np.minimum.at(best, sweep, side * price)
        out.append(np.column_stack([np.full(len(a), number(c)), np.full(len(a), int(day)), *gain, np.minimum(usd, 500.0), age >= 10_000, at - root >= 10_000, side * price <= best[sweep] + 1e-12]))
    return np.vstack(out)


NAMES = []


def number(c):
    if c not in NAMES: NAMES.append(c)
    return NAMES.index(c)


def line(lab, x, days):
    mean = lambda k: np.array([np.average(y[:, k], weights=y[:, 4]) for d in days if len(y := x[(x[:, 1] == d) & np.isfinite(x[:, k])])])
    five, half = mean(2), mean(3); per = [y for c in np.unique(x[:, 0]) if len(y := x[x[:, 0] == c]) >= 200]; up = sum(np.average(y[:, 2], weights=y[:, 4]) > 0 for y in per)
    byday = sum(np.mean([np.average(z[:, 2], weights=z[:, 4]) for d in days if len(z := y[y[:, 1] == d])]) > 0 for y in per)
    print(f"  {lab:34} {len(x):6} fills, after 5 min {five.mean():6.2f} bp ({five.mean() / (five.std(ddof=1) / len(five) ** 0.5):5.2f} standard errors), after 30 {half.mean():6.2f}, contracts above zero {up} of {len(per)}, averaged by day {byday}, a tenth {(x[:, 2] * x[:, 4]).sum() / 1e5 / len(days):6.2f} USD a day")


if __name__ == "__main__":
    here = Path(__file__).parent
    for lab, folder in (("first question", here), ("second question", here / "again")):
        x = load(folder); x = x[np.isfinite(x[:, 2])]; days = np.unique(x[:, 1]); old = x[:, 5] == 1; top = x[:, 7] == 1; print(lab)
        line("the rule", x[old], days); line("at the sweep's best price", x[old & top], days); line("at its deeper prices", x[old & ~top], days); line("aged from the order's first part", x[x[:, 6] == 1], days)
        print(f"  share of the rule's capped volume at the best price {100 * x[old & top, 4].sum() / x[old, 4].sum():.1f} %")
```

### `wait.py`

sha256 `8f9daac96bad77021581f68d9d27ba458feb40a6340c12fb5c7d94fd5988f479`.

```python
"""Orders that wait far from the price and are closed again: one bid and one ask of 500 USD a minute in a contract without a position, each D bp from the
mark's opening price, a second late, resting 60 seconds; a fill is held HOLD minutes and closed at the price the next taker on our side got, 5 bp fee.

D is a fixed number of bp, or K times the standard deviation of the last 60 one-minute moves of the mark, 50 bp at least.

wait.py selftest | explore"""
import json, sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent)); import again, resting as r

SIZE, LATE, MAKER, TAKER, FLOOR, WARM, LAST = 500.0, 1000, 2.0, 5.0, 50.0, 60, 1440 - 45
RULES = (("fixed", 100), ("fixed", 150), ("vol", 5), ("vol", 8), ("vol", 12), ("vol", 16)); HOLDS = (5, 30)


def trades(fills, marks, rule, hold):
    """[minute, side, USD, whole when the market passed us, distance in bp, gain in bp net of both fees, gain to the mark less the maker fee, 1 when no taker came to price the way out]."""
    day = int(marks[0][0]); m = np.full(1480, np.nan)
    for t, p in marks:
        if 0 <= (j := int((t - day) // 60_000)) < 1480: m[j] = p
    at, taker, price, usd = fills[:, 0] - day, fills[:, 1], fills[:, 2], fills[:, 4]; move = np.diff(np.log(m)); which = ((at - LATE) // 60_000).astype(int); out, free = [], 0
    first = np.searchsorted(which, np.arange(1441)); kind, k = rule; width = np.nanmedian(np.abs(price / m[np.clip((at // 60_000).astype(int), 0, 1479)] - 1)) * 1e4
    for j in np.unique(which[(which >= WARM) & (which < LAST)]):
        if j < free or not np.isfinite(m[j]): continue
        d = k if kind == "fixed" else max(FLOOR, k * float(np.nanstd(move[j - 60:j])) * 1e4); a, b = first[j], first[j + 1]; done = None
        for side in (1, -1):
            p = m[j] * (1 - side * d / 1e4); left, when, passed = SIZE, None, 0.0
            for i in range(a, b):
                if taker[i] == -side and side * (p - price[i]) > 0: got = min(left, usd[i])
                elif taker[i] == side and side * (p - price[i]) >= 0: got = passed = left
                else: continue
                when = at[i] if when is None else when; left -= got
                if left <= 0: break
            if when is None: continue
            out_at = (np.ceil(when / 60_000) + hold) * 60_000; i = np.flatnonzero((at >= out_at) & (taker == -side)); mark = m[int(out_at // 60_000)]
            leave = price[i[0]] if len(i) and at[i[0]] < out_at + 600_000 else mark * (1 - side * width / 1e4)
            out.append([j, side, SIZE - left, passed, d, side * (leave - p) / p * 1e4 - MAKER - TAKER, side * (mark - p) / p * 1e4 - MAKER, float(not (len(i) and at[i[0]] < out_at + 600_000))]); done = max(done or 0, int(out_at // 60_000) + 1)
        if done: free = done
    return out


def job(a):
    s, d, folder = a; f = np.array(json.loads((folder / "fills" / f"{s}-{d:%Y%m%d}.json").read_text()), dtype=float).reshape(-1, 7); m = json.loads((folder / "marks" / f"{s}-{d:%Y%m%d}.json").read_text())
    return s, d.toordinal(), {(w, h): np.array(trades(f, m, w, h), dtype=float).reshape(-1, 8) for w in RULES for h in HOLDS} if len(f) else {}


def line(lab, rows, days):
    t = np.vstack([np.column_stack([np.full(len(x), i), np.full(len(x), d), x]) for i, d, x in rows if len(x)] or [np.empty((0, 10))])
    if len(t) < 20: print(lab, len(t), "trades"); return
    w, g = t[:, 4], t[:, 7]; ok = np.isfinite(g); t, w, g = t[ok], w[ok], g[ok]; u = np.unique(t[:, 1]); less = np.array([np.average(g[t[:, 1] != d], weights=w[t[:, 1] != d]) for d in u]); m = np.average(g, weights=w); n = len(u); usd = w * g / 1e4
    per = {i: np.average(g[p], weights=w[p]) for i in np.unique(t[:, 0]) if (p := t[:, 0] == i).sum() >= 10}; by = np.array([usd[t[:, 1] == d].sum() for d in u]); by = np.append(by, np.zeros(days - n))
    print(f"{lab:22} {len(t):5} trades, {w.mean():4.0f} USD, {np.median(t[:, 6]):4.0f} bp away | net {m:7.2f} bp (t {m / np.sqrt((n - 1) / n * ((less - less.mean()) ** 2).sum()):5.2f}), to the mark {np.average(t[:, 8], weights=w):7.2f} | above zero {sum(v > 0 for v in per.values())} of {len(per)} | USD a day {by.mean():7.2f}, worst {by.min():8.2f}, best {by.max():7.2f}, days above zero {(by > 0).sum()} of {days} | no price out {100 * t[:, 9].mean():.1f} %")


def explore():
    here = Path(__file__).parent; twelve = list(json.loads((here / "again" / "contracts.json").read_text())["contracts"]); all35 = list(json.loads(r.LIST.read_text())["contracts"])
    sets = {"first 14 days, the twelve": (twelve, r.DAYS, here), "first 14 days, the other 23": ([s for s in all35 if s not in twelve], r.DAYS, here), "28 days, the twelve": (twelve, again.DAYS, here / "again")}
    with Pool(16) as pool:
        for lab, (names, days, folder) in sets.items():
            got = [x for x in pool.map(job, [(s, d, folder) for s in names for d in days], chunksize=4) if x[2]]; print(lab)
            for h in HOLDS:
                for w in RULES: line(f"  {w[0]} {w[1]}, {h} min", [(names.index(s), d, x[(w, h)]) for s, d, x in got], len(days))


def selftest():
    m = [[60000 * k, 100.0] for k in range(1475)]; f = lambda *x: np.array([[t, side, p, 100.0, usd, 0, 1] for t, side, p, usd in x], dtype=float); T = 100 * 60_000; go = lambda fl, mk=m, rule=("fixed", 100), h=5: trades(fl, mk, rule, h)
    hit, way = (T + 30_000, -1, 98.5, 300.0), (T + 400_000, -1, 99.8, 50.0); x = go(f(hit, way)); assert len(x) == 1 and x[0][:4] == [100, 1, 300.0, 0.0] and np.isclose(x[0][5], (99.8 - 99) / 99 * 1e4 - 7) and np.isclose(x[0][6], 1 / 99 * 1e4 - 2)
    assert len(go(f(hit, (T + 120_000, -1, 98.5, 300.0), way))) == 1 and go(f((T + 500, -1, 98.5, 300.0), way)) [0][0] == 99  # one at a time; the order of the minute before is the one hit
    assert go(f((T + 30_000, -1, 99.0, 900.0), way)) == [] and go(f((T + 30_000, 1, 99.0, 10.0), way))[0][2:4] == [500.0, 500.0]
    assert go(f(hit, way), rule=("vol", 8))[0][4] == FLOOR  # a still mark: the floor
    rng = np.random.default_rng(3); walk = 100 * np.exp(np.cumsum(rng.normal(0, 4e-4, (40, 1475)), axis=1)); g = []
    for w in walk:  # a random walk, traded at the mark every second: nothing to earn but the fees
        mk = [[60000 * k, p] for k, p in enumerate(w)]; t = np.arange(0, 86_400_000, 1000.0); inner = np.interp(t, [60000 * k for k in range(1475)], w) * np.exp(rng.normal(0, 1e-5, len(t))); s = rng.choice([-1, 1], len(t))
        g += [z[5] for z in trades(np.column_stack([t, s, inner, inner, np.full(len(t), 600.0), t * 0, t * 0]), mk, ("fixed", 6), 5)]
    print("random walk:", len(g), "trades, mean net", round(float(np.mean(g)), 2), "bp, two standard errors", round(2 * float(np.std(g)) / len(g) ** 0.5, 2)); print("selftest ok")


if __name__ == "__main__": {"explore": explore, "selftest": selftest}[sys.argv[1]]()
```

### `year.py`

sha256 `323141d02369c93c3d312b65f3fe8ef90230d16adb1845ff1016269c922dbcc7`. Its 2,520 execution files have sha256 `330db26584ad15b67153da6b11debe4d5395c2dfbf96299e3d15c5887ce449d5` concatenated in the order of their names, and the 2,520 mark files `8e8308cd6c6bf4fb3dfe176f28c54305be4de1a50f70b2c34374a7fc3778cbbc`.

```python
"""The waiting orders of wait.py, one rule, on 72 days of a year that were not read before.

year.py pull 0 | pull 1 | read"""
import json, sys
from datetime import UTC, datetime
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent)); import again, resting as r, wait

HERE = Path(__file__).parent / "year"; RULE, HOLD = ("vol", 12), 30
DAYS = [datetime(y, m, d, tzinfo=UTC) for y in (2025, 2026) for m in range(1, 13) for d in (3, 8, 13, 18, 23, 28) if (2025, 12, 18) <= (y, m, d) <= (2026, 12, 13)]


def read():
    names = list(json.loads(r.LIST.read_text())["contracts"]); n = len(DAYS)
    with Pool(16) as pool: got = [x for x in pool.map(wait.job, [(s, d, HERE) for s in names for d in DAYS], chunksize=4) if x[2]]
    pick = lambda w, h, keep=lambda x: np.full(len(x), True): [(names.index(s), d, x[(w, h)][keep(x[(w, h)])]) for s, d, x in got]
    print(f"{len(got)} contract days with trades of {len(names) * n}"); rows = pick(RULE, HOLD); wait.line("THE RULE", rows, n)
    t = np.vstack([np.column_stack([np.full(len(x), i), np.full(len(x), d), x]) for i, d, x in rows if len(x)]); usd = t[:, 4] * t[:, 7] / 1e4; by = {d: usd[t[:, 1] == d].sum() for d in np.unique(t[:, 1])}; best = max(by, key=by.get); half = DAYS[n // 2].toordinal()
    one = {i: usd[t[:, 0] == i].sum() for i in np.unique(t[:, 0])}; top = max(one, key=one.get); start = t[:, 1] * 1440 + t[:, 2]; busy = max(((start <= s) & (s < start + HOLD + 2)).sum() for s in start); run = np.cumsum([by.get(d.toordinal(), 0) for d in DAYS]); fall = (np.maximum.accumulate(np.append(0, run)) - np.append(0, run)).max()
    for lab, keep in (("first 36 days", t[:, 1] < half), ("last 36 days", t[:, 1] >= half), ("without the best day", t[:, 1] != best), (f"without {names[int(top)]}", t[:, 0] != top), ("way out at a real price", t[:, 9] == 0), ("filled by a real trade", t[:, 5] == 0), ("bought", t[:, 3] == 1), ("sold", t[:, 3] == -1)):
        p = t[keep]; print(f"  {lab:26} {len(p):5} trades, net {np.average(p[:, 7], weights=p[:, 4]):7.2f} bp")
    print(f"  most positions at once {busy}; deepest fall of the running total USD {fall:.2f}; the five best trades earned USD {np.sort(usd)[-5:].sum():.2f} of {usd.sum():.2f}, the five worst {np.sort(usd)[:5].sum():.2f}"); print("beside it, deciding nothing:")
    for w, h in ((("vol", 8), 30), (("vol", 16), 30), (("vol", 12), 5), (("vol", 16), 5), (("fixed", 150), 30)): wait.line(f"  {w[0]} {w[1]}, {h} min", pick(w, h), n)


if __name__ == "__main__":
    assert len(DAYS) == 72 and not set(DAYS) & set(r.DAYS + again.DAYS)
    for d in ("fills", "marks"): (HERE / d).mkdir(parents=True, exist_ok=True)
    if sys.argv[1] == "pull": r.DAYS, r.FILLS, r.MARKS = DAYS[int(sys.argv[2])::2], HERE / "fills", HERE / "marks"; r.pull()
    else: read()
```

### `crowd.py`

sha256 `12f453ccd06e0a365afcad3a24aede47ea90e5440d565205ddc3667d0afea41a`.

```python
"""The fullest half hour and the worst days of year.py's rule: when, which side, and what the 35 contracts' marks did."""
import json, sys
from datetime import UTC, datetime
from multiprocessing import Pool
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent)); import resting as r, wait, year
if __name__ == "__main__":
    names = list(json.loads(r.LIST.read_text())["contracts"])
    with Pool(16) as pool: got = [x for x in pool.map(wait.job, [(s, d, year.HERE) for s in names for d in year.DAYS], chunksize=4) if x[2]]
    t = np.vstack([np.column_stack([np.full(len(v), names.index(s)), np.full(len(v), d), v]) for s, d, x in got if len(v := x[(year.RULE, year.HOLD)])]); usd = t[:, 4] * t[:, 7] / 1e4; start = t[:, 1] * 1440 + t[:, 2]
    n = np.array([((start <= s) & (s < start + 32)).sum() for s in start]); s = start[n.argmax()]; k = (start <= s) & (s < start + 32); day = datetime.fromordinal(int(s // 1440))
    print("fullest", n.max(), day.date(), "minute", int(s % 1440), "bought", int((t[k, 3] == 1).sum()), "sold", int((t[k, 3] == -1).sum()), "they made USD", round(usd[k].sum(), 2))
    days = {d: usd[t[:, 1] == d].sum() for d in np.unique(t[:, 1])}
    for d in sorted(days, key=days.get)[:4]: q = t[:, 1] == d; print("worst", datetime.fromordinal(int(d)).date(), round(days[d], 2), "trades", int(q.sum()), "bought", int((t[q, 3] == 1).sum()), "USD bought", round(usd[q & (t[:, 3] == 1)].sum(), 2), "most at once", int(n[q].max()))
    # how far the 35 contracts' marks moved together in the hour around the fullest minute
    at = int(day.replace(tzinfo=UTC).timestamp() * 1000) + int(s % 1440) * 60_000; moves = []
    for c in names:
        m = {int(a): p for a, p in json.loads((year.HERE / "marks" / f"{c}-{day:%Y%m%d}.json").read_text())}
        if at - 1_800_000 in m and at + 60_000 in m: moves.append(m[at + 60_000] / m[at - 1_800_000] - 1)
    print("marks over the half hour before: contracts", len(moves), "median %", round(100 * float(np.median(moves)), 2), "fell", sum(x < 0 for x in moves))
```
