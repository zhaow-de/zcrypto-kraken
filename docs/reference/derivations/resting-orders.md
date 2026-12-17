# What a resting order earns on Kraken's smaller perpetuals

The scripts behind the `[iter-223]` entries of `docs/research/10.phase4-decisions.md`. The question: **when a small account leaves orders resting inside the wide quotes of Kraken's smaller perpetuals, is there anything left of the width once the price has moved on?** No forecast is involved and no order is placed.

## Why ask

- A trade that rests pays 0.02 % on Kraken's perpetuals against 0.40 % on spot, so the width of a quote can be worth more than the fee. On 2026-12-17 at 20:24 UTC 103 of 154 crypto contracts were quoted 5 bp a side or wider and had traded 30 million USD in 24 hours (`perp_pie.py`).
- A large firm has no use for a few dollars a day on a small contract. An account of a few thousand euros has.
- What speaks against it: whoever crosses a wide quote may know where the price goes next, and then the width is the price of being wrong. That is measurable. Kraken publishes every execution of its perpetuals, with the mark price of that moment and when the resting order was last placed or changed.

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

Going on buys the next measurement, what an order of ours would have been filled on in books rebuilt from Kraken's public order events. It is no trade, no account, no change to the engine and no registry record; a trial would be a new family and the owner's to open.

Known before the lines were written: the widths and volumes `perp_pie.py` prints, two single executions read for their format, and how many rows six requests returned.

## What it said

**The idea fails three of its four lines.** 761,084 executions worth 260.6 million USD on 35 contracts; orders that had rested 10 seconds or more took 22.3 % of the capped volume. In bp, after the fee:

| Orders that had rested | over the mark at the fill | after 1 minute | after 5 minutes | after 30 minutes |
| -- | -- | -- | -- | -- |
| under 1 second | 9.03 | -1.39 | -1.50 | -1.13 |
| 1 to 10 seconds | 11.74 | 1.17 | 1.08 | 1.10 |
| **10 seconds or more** | **12.87** | 0.24 | **-0.26** | 1.15 |

- **The width is the price of being wrong.** A taker paid the resting side 12.87 bp over the mark, and within five minutes the mark had moved by as much. Two standard errors up the gain is 1.15 bp, against a line of 3.
- 19 of the 35 contracts were above zero, 54 % against a line of 60, and a tenth of the gain is a loss of 7.36 USD a day.
- The verdict does not hang on one contract or on the weighting: -0.42 with every fill alike, -0.19 without the worst contract, -0.29 without the best. With no cap on a fill it is 2.01, still under the line.

## A second question, its rule and lines fixed before its days were fetched

Some contracts may pay a resting order and others not. Split into halves, the fourteen days say so faintly: the contracts at 3 bp or more in one half made 2.70, 3.13 and 4.77 bp in the other, on three ways of splitting, and the contracts' ranks agreed at 0.18 to 0.27 (`bend.py`). That was seen after the first answer, so it is a question and not a result.

- **Contracts.** The twelve whose fills of orders 10 seconds old or older gained 3 bp or more over the fourteen days: MOVR, NIGHT, ETC, EIGEN, RAY, ATOM, SYRUP, KAS, MUBARAK, MON, JASMY, XPL.
- **Days.** The 5th, 10th, 20th and 25th of each month from 2026-05-20 to 2026-12-10, 28 days, none of them among the fourteen.
- **The gain and the four lines** are the first question's, word for word.

This is the last question of its kind: whatever it says, no third choice of contracts, days, ages or minutes follows it.

## What the second question said

**The twelve contracts pass all four lines.** 255,448 executions worth 68.0 million USD on the 28 days; orders that had rested 10 seconds or more took 27.2 % of the capped volume and 18.84 bp over the mark. After the fee they kept 2.72 bp after one minute, **3.83 after five** (5.60 standard errors) and 5.96 after thirty. Nine of the twelve contracts were above zero, EIGEN, ETC and NIGHT not, and a tenth of the gain was 14.71 USD a day. Orders under a second old lost 1.01 bp after five minutes.

It says that such orders earned something on these contracts. It does not say that ours would: those orders were placed by others, at a moment and a place in the queue that they chose.

## What an order of ours would have got, its rule and lines fixed before the first hour was fetched

Kraken also publishes every order placed, changed and cancelled, so the book of any past hour can be rebuilt with each order's place in the queue (`ours.py`).

- **Hours.** The same twelve contracts; four hours, six apart, on the 3rd, 8th, 13th, 18th, 23rd and 28th of each month from 2026-05-18 to 2026-12-13: 168 hours on 42 days, none of them a day used above, each hour of the day seven times.
- **Our orders.** At every whole minute of an hour but the last, one bid and one ask of 500 USD at the best price of the rebuilt book. The order arrives one second after that look, behind everything already there, is refused if it would cross by then, and rests for 60 seconds. No forecast, no limit on what is held, no skipping.
- **Its fills.** It is filled by what a taker really took from orders behind it: at a worse price, or at its own price from an order that joined the queue later. It is also filled whole, at its own price, when the rebuilt best price of the other side reaches it without a trade. Nobody traded then, and counting it is the cautious choice.
- **The gain** is the first question's, weighted by the USD filled; the standard error leaves out one day at a time.
- **The lines** are the first question's four, with our own orders in place of a tenth of everyone's: 3 bp or more after five minutes and 2 standard errors or more above zero; above zero after thirty; above zero in 60 % or more of the contracts with 20 fills or more; 2 USD a day or more.
- **The reading counts** only if the venue's own executions were at the rebuilt best price in 95 % or more of the first fills of a sweep, and a bid stood below an ask 99 % of the time.
- The same orders a tick inside the best price are printed beside and decide nothing: others would answer them, which a rebuilt book cannot show.

A pass is the end of what can be measured without an order. What would follow is a design for the owner, a new family and its budget among it.

## What was looked at first and fell away

Kraken's stock and fund tokens, where a resting order pays nothing and 316 of 354 listings were quoted 5 bp a side or wider. An EEA client cannot use their order book, in Kraken Pro or through the API, only convert at a fee of 1 % (Kraken's support pages "xstocks-availability" and "xstocks-faq", both updated 2026-11-11). The same closes a slow trend on fund tokens, which would have paid no funding.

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

### `ours.py`

sha256 `535dbc9fb4af3b4142f9e48ab57b3efde0e4d8b77e8c390f8b67066aa86497d7`.

```python
"""Which fills a small order of ours would have got on twelve perpetuals, in books rebuilt from Kraken's public order events, one hour at a time.

ours.py pull 0 | pull 1 | selftest | read"""
import bisect, gzip, heapq, json, sys, time, urllib.request
from datetime import UTC, datetime
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent)); import resting as r

HERE = Path(__file__).parent / "ours"; HOUR = 3600_000; LIST = Path(__file__).parent / "again" / "contracts.json"
DAYS = [(m, d) for m in range(5, 13) for d in (3, 8, 13, 18, 23, 28) if (5, 18) <= (m, d) <= (12, 13)]
HOURS = [datetime(2026, m, d, (7 * i + 6 * k) % 24, tzinfo=UTC) for k in range(4) for i, (m, d) in enumerate(DAYS)]
LATE, LIFE, SIZE = 1000, 60_000, 500.0  # ms from the look to the order's arrival; ms it then rests; USD


def get(url):
    for wait in (2, 10, 30, 120, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "curl", "Accept-Encoding": "gzip"}), timeout=60) as x: b = x.read(); return json.loads(gzip.decompress(b) if x.headers.get("Content-Encoding") == "gzip" else b)
        except Exception as e:
            if wait is None: raise
            print("once more in", wait, repr(e)[:120], flush=True); time.sleep(wait)


def pages(url):
    token = None
    while True:
        x = get(url + (f"&continuationToken={token}" if token else "")); yield from x["elements"]; token = x.get("continuationToken"); time.sleep(0.15)
        if not token or not x["elements"]: return


def event(e):
    """[ms, kind, order, side, price, size, old price, old size], the new state of one resting order; None where nothing changed."""
    (k, v), = e["event"].items(); side = lambda o: 1 if o["direction"] == "Buy" else -1
    if k == "OrderPlaced": o = v["order"]; return [e["timestamp"], "P", o["uid"], side(o), float(o["limitPrice"]), float(o["quantity"]), None, None]
    if k == "OrderCancelled": o = v["order"]; return [e["timestamp"], "C", o["uid"], side(o), float(o["limitPrice"]), 0.0, float(o["limitPrice"]), float(o["quantity"])]
    if k == "OrderUpdated": n, o = v["newOrder"], v["oldOrder"]; return [e["timestamp"], "U", o["uid"], side(o), float(n["limitPrice"]), float(n["quantity"] or 0), float(o["limitPrice"]), float(o["quantity"])]


def pull(part):
    for at in HOURS[int(part)::2]:
        for s in json.loads(LIST.read_text())["contracts"]:
            a = int(at.timestamp() * 1000); f = HERE / f"{s}-{at:%Y%m%d%H}.json.gz"
            if f.exists(): continue
            span = f"sort=asc&count=1000&since={a}&before={a + HOUR}"; base = f"https://futures.kraken.com/api/history/v3/market/{s}"
            orders = [x for e in pages(f"{base}/orders?{span}") if (x := event(e))]
            fills = [[*r.row(e), e["event"]["Execution"]["execution"]["makerOrder"]["uid"]] for e in pages(f"{base}/executions?{span}")]
            marks = [[c["time"], float(c["open"])] for c in get(f"https://futures.kraken.com/api/charts/v1/mark/{s}/1m?from={a // 1000}&to={a // 1000 + 3600 + 2100}")["candles"]]
            f.write_bytes(gzip.compress(json.dumps([a, orders, fills, marks], separators=(",", ":")).encode(), mtime=0))
        print(at.isoformat(), datetime.now(UTC).isoformat(timespec="seconds"), flush=True)
    print("done", flush=True)


def rebuild(start, orders):
    """The best bid and ask after each millisecond with an event, and since when each order has held its place in the queue."""
    live, place, seen = {}, {}, set()
    for t, k, u, side, p, q, p0, q0 in orders:  # an order first met as changed or cancelled was resting when the hour began
        if u not in seen and k != "P" and q0: live[u] = (side, p0); place[u] = [(0, p0)]
        seen.add(u)
    count, heaps = {1: {}, -1: {}}, {1: [], -1: []}
    def add(side, p):
        c = count[side]; c[p] = c.get(p, 0) + 1
        if c[p] == 1: heapq.heappush(heaps[side], -side * p)
    def best(side):
        h, c = heaps[side], count[side]
        while h and not c.get(-side * h[0]): heapq.heappop(h)
        return -side * h[0] if h else np.nan
    for side, p in live.values(): add(side, p)
    size = {}; times, bids, asks = [start], [best(1)], [best(-1)]
    for t, k, u, side, p, q, p0, q0 in orders:
        was = live.pop(u, None)
        if was: count[was[0]][was[1]] -= 1
        if q > 0 and k != "C":
            live[u] = (side, p); add(side, p); had = size.get(u, q0)
            if not was or was[1] != p or (had is not None and q > had): place.setdefault(u, []).append((t, p))
            size[u] = q
        b, a = best(1), best(-1)
        if t == times[-1]: bids[-1], asks[-1] = b, a
        elif b != bids[-1] or a != asks[-1] or not (b == b and a == a): times.append(t); bids.append(b); asks.append(a)
    return np.array(times), np.array(bids), np.array(asks), place


def since(place, u, at, age):
    """When the maker of a fill took its place in the queue; the venue's own last change where the hour shows no placing."""
    h = [t for t, _ in place.get(u, []) if t <= at]; return h[-1] if h else at - age


def posts(hour, better, book=None):
    """One order a side a minute: placed at the best price of the whole minute, or a tick inside it, arriving LATE ms later and resting LIFE ms."""
    start, orders, fills, marks = hour; times, bids, asks, place = book or rebuild(start, orders); state = lambda t: bisect.bisect_right(times, t) - 1; out = []
    prices = np.unique([x[4] for x in orders]); tick = np.round(np.diff(prices), 10); tick = tick[tick > 0].min() if better else 0.0
    rows = [(f[0], -f[1], f[2], f[4], since(place, f[7], f[0], f[5])) for f in fills]  # ms, the maker's side, price, USD, in the queue since
    for minute in range(59):
        look = start + 60_000 * minute; i = state(look); arrive, end = look + LATE, look + LATE + LIFE
        if not bids[i] < asks[i]: continue
        for side, own, other in ((1, bids, asks), (-1, asks, bids)):
            p = round(own[i] + side * tick, 10)
            if side * (other[i] - p) <= 0: p = own[i]
            if side * (other[state(arrive)] - p) <= 0: out.append((side, p, None, 0.0, look, 0)); continue  # would cross: refused
            left = SIZE; crossed = next((times[j] for j in range(state(arrive) + 1, state(end) + 1) if side * (other[j] - p) <= 0), None)
            for at, maker, price, usd, queued in rows:
                if arrive < at <= (crossed or end) and maker == side and left > 0 and (side * (p - price) > 1e-12 or (abs(p - price) <= 1e-12 and queued > arrive)):
                    got = min(left, usd); left -= got; out.append((side, p, at, got, look, 1))
            if crossed and left > 0: out.append((side, p, crossed, left, look, 0))  # nobody traded: the other side's quotes moved past ours
            if left == SIZE and not crossed: out.append((side, p, None, 0.0, look, 0))
    return out


def scored(hour, better, book=None):
    """[1 for a fill off a real trade, filled USD, gain in bp after the maker fee at each of AHEAD minutes, over the mark at the fill's minute] of each fill; orders; filled."""
    marks = dict(map(tuple, hour[3])); out = []; o = posts(hour, better, book)
    for side, p, at, usd, look, real in o:
        if at is None: continue
        later = [marks.get(int(np.ceil(at / 60000) + h) * 60000, np.nan) for h in r.AHEAD]; now = marks.get(int(at // 60000) * 60000, np.nan)
        out.append([real, usd, *(side * (m - p) / p * 1e4 - r.FEE for m in later), side * (now - p) / p * 1e4])
    return np.array(out).reshape(-1, 3 + len(r.AHEAD)), len({(x[0], x[4]) for x in o}), len({(x[0], x[4]) for x in o if x[3] > 0})


def hours(): return [(s, at, f) for s in json.loads(LIST.read_text())["contracts"] for at in HOURS if (f := HERE / f"{s}-{at:%Y%m%d%H}.json.gz").exists()]
def load(f): return json.loads(gzip.decompress(f.read_bytes()))


def agrees(hour, book):
    """The rebuilt book against the venue's own executions: first fills of a sweep, those at the best price of their side just before, ms without a bid below an ask."""
    start, _, fills, _ = hour; times, bids, asks, _ = book; n = same = 0; last = None
    for at, taker, price, *_ in fills:
        if at == last: continue
        last = at; i = max(bisect.bisect_left(times, at) - 1, 0); n += 1; same += abs((asks if taker == 1 else bids)[i] - price) < 1e-12
    return n, same, int(np.diff(np.append(times, start + HOUR))[~(bids < asks)].sum())


def one(job):
    s, at, f = job; hour = load(f); book = rebuild(hour[0], hour[1]); return s, at, agrees(hour, book), scored(hour, False, book), scored(hour, True, book)


def read():
    with Pool(12) as pool: got = pool.map(one, hours(), chunksize=4)
    n, same, empty = np.array([x[2] for x in got]).sum(axis=0); span = len({x[1] for x in got})
    print(f"{len(got)} contract hours of {12 * len(HOURS)}, {span} hours on {len({x[1].date() for x in got})} days; first fills of a sweep {n}, at the rebuilt best price {100 * same / n:.2f} %; no bid below an ask {100 * empty / len(got) / HOUR:.3f} % of the time")
    for lab, at in (("joining the best price", 3), ("a tick inside it", 4)):
        rows = [(x[0], x[1].date().toordinal(), *v) for x in got for v in x[at][0]]; put, hit = sum(x[at][1] for x in got), sum(x[at][2] for x in got)
        names, day, real, w, g = np.array([v[0] for v in rows]), np.array([v[1] for v in rows]), np.array([v[2] for v in rows]), np.array([v[3] for v in rows]), np.array([v[4:] for v in rows]); out = []
        for k, h in enumerate(r.AHEAD):
            less = np.array([np.average(g[day != d, k], weights=w[day != d]) for d in np.unique(day)]); m = np.average(g[:, k], weights=w); c = len(less)
            out.append(f"{h} min {m:6.2f} (t {m / np.sqrt((c - 1) / c * ((less - less.mean()) ** 2).sum()):5.2f})")
        five = r.AHEAD.index(5); per = {s: round(float(np.average(g[p, five], weights=w[p])), 1) for s in np.unique(names) if (p := names == s).sum() >= 20}
        print(f"{lab}: {put} orders, {100 * hit / put:.1f} % filled at least in part, USD {w.sum():.0f}; over the mark at the fill {np.average(g[:, -1], weights=w):.2f} bp; after the fee, bp: " + ", ".join(out))
        print(f"  above zero in {sum(v > 0 for v in per.values())} of {len(per)} contracts with 20 fills; USD a day {(w * g[:, five]).sum() / 1e4 / span * 24:.2f}; {per}")
        for word, p in (("off a real trade", real == 1), ("passed by the market", real == 0)): print(f"  {word}: {100 * w[p].sum() / w.sum():.1f} % of the USD, gain after 5 minutes {np.average(g[p, five], weights=w[p]):.2f} bp")


def selftest():
    P = lambda t, u, side, p, q: [t, "P", u, side, p, q, None, None]; C = lambda t, u, side, p, q: [t, "C", u, side, p, 0.0, p, q]; m = [[60000 * k, 100.0] for k in range(96)]
    base = [C(3599000, "old", 1, 99.0, 5.0), C(3599001, "a", -1, 101.0, 5.0)]
    fill = lambda t, taker, p, usd, u: [t, taker, p, 100.0, usd, 0, 1, u]; line = lambda orders: sorted(orders, key=lambda x: x[0]); go = lambda orders, fills: [x[:5] for x in posts([0, line(orders), fills, m], False) if x[3] > 0 and x[4] == 60000]
    assert go(base, []) == [] and len(posts([0, base, [], m], False)) == 118  # the order resting before the hour began makes the bid
    assert go(base, [fill(70000, -1, 99.0, 300.0, "old")]) == []  # the one ahead of us is hit, we are not
    late = [P(65000, "new", 1, 99.0, 5.0), C(90000, "new", 1, 99.0, 5.0)]
    assert go(base + late, [fill(70000, -1, 99.0, 300.0, "new")]) == [(1, 99.0, 70000, 300.0, 60000)]  # the one behind us is hit, so we were
    assert go(base, [fill(70000, -1, 98.0, 900.0, "low")]) == [(1, 99.0, 70000, 500.0, 60000)]  # swept past us
    less = late + [[66000, "U", "old", 1, 99.0, 2.0, 99.0, 5.0]]; assert go(base + less, [fill(70000, -1, 99.0, 300.0, "old")]) == []  # a smaller size keeps the place
    more = [[66000, "U", "old", 1, 99.0, 9.0, 99.0, 5.0]]; assert go(base + more, [fill(70000, -1, 99.0, 300.0, "old")]) == [(1, 99.0, 70000, 300.0, 60000)]
    drop = [C(80000, "old", 1, 99.0, 5.0), P(81000, "low", -1, 98.5, 5.0)]; got = go([b for b in base if b[2] != "old"] + drop, []); assert got == [(1, 99.0, 81000, 500.0, 60000)]  # the market leaves us behind
    x, n, k = scored([0, line(base + late), [fill(70000, -1, 99.0, 300.0, "new")], m], False); assert np.allclose(x[0], [1, 300.0, *[100 / 99 * 100 - 2 + 0.0] * 3, 100 / 99 * 100]) and (n, k) == (118, 1)
    ins = [y for y in posts([0, line(base + [P(20, "t", 1, 98.5, 1.0)] + late), [], m], True) if y[4] == 60000]; assert {y[1] for y in ins} == {99.5, 100.5}  # a tick inside
    import again
    assert len(set(HOURS)) == 168 and len({h.date() for h in HOURS}) == 42 and not {h.date() for h in HOURS} & {d.date() for d in r.DAYS + again.DAYS} and len({h.hour for h in HOURS}) == 24; print("selftest ok")


if __name__ == "__main__":
    HERE.mkdir(exist_ok=True); {"pull": pull, "selftest": selftest, "read": read}[sys.argv[1]](*sys.argv[2:])
```
