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

## What was looked at first and fell away

Kraken's stock and fund tokens, where a resting order pays nothing and 316 of 354 listings were quoted 5 bp a side or wider. An EEA client cannot use their order book, in Kraken Pro or through the API, only convert at a fee of 1 % (Kraken's support pages "xstocks-availability" and "xstocks-faq", both updated 2026-11-11). The same closes a slow trend on fund tokens, which would have paid no funding.

## The scripts

Both ran from the repository root, from `.local/iter-223/`, where they and the saved answers are kept on the workstation.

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

sha256 `8273baa174116ad1c55f020d67cbdf0df39f9e3765db37c39d55189e25cdd293`.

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
