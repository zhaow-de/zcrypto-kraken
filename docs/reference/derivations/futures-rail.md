# The live book on Kraken's perpetuals: what it would save

The scripts behind the `[iter-222]` entries of `docs/research/10.phase4-decisions.md`. The question: **what would the live book's own positions have cost if the same coins had been held through Kraken's perpetual futures instead of on spot?** No signal is tested and no position changes; only the instrument does. The book's own return is neither computed nor printed, here or in the scripts.

## Why ask

- The book (registry record 47) holds little and trades it often: 0.0989 of NAV on average over its history, trading 4.5875 times NAV a year, so a bought unit is held about two weeks and pays a trade on both sides.
- Kraken's lowest spot tier charges 0.40 % a side to a resting order and 0.80 % to a crossing one. A $1,000 trade on the ten coins' perpetuals cost 5.3 to 9.2 bp a side over 31045 hours, fee included (`down-market-first-steps.md`).
- Against that, a holder of a perpetual pays or receives funding every hour, and its price can drift from the coin's.

## The rule and the lines, fixed before any funding was added up

Written and committed before `rail.py read` or `rail.py earlier` first ran; `rail.py positions` had run, which reads the positions alone.

- **Positions.** `final_targets` of record 47's build over `ohlc-full`, the weights after every limit and the drawdown brake, held fixed. Returns from the close of 2023-10-01 00:00 UTC to that of 2026-04-01 00:00 UTC.
- **All on spot.** Every change of a weight pays 0.0042 a side: the 0.004124 rung 2 paid in fees and next to no spread, the cheapest spot case on record. The registered 0.0060 is printed beside it and decides nothing.
- **All on futures.** Every change pays the 0.0005 taker fee and that coin's recorded crossing cost in that hour; an hour without one takes the coin's mean. Every hour's funding is paid or received on the weight held. The gap is the weight times the mark price's return less the index's.
- **Mixed.** A buy goes to futures unless the coin's mean hourly funding over the last 72 hours, as a yearly rate, is above a limit; then it goes to spot. A sale takes the futures part first. Nothing is moved from one to the other. The limit is what the trading saved is worth over the time a unit is held, from the positions before October 2023 alone: 0.1457 a year.
- **Earlier years.** January 2020 to September 2023 with Binance's funding in place of Kraken's and a flat 0.0009 a side. Binance's formula makes a holder pay about 11 % a year by default and Kraken's does not, so this overstates the cost.

A rail passes when it saves at least 0.50 % of NAV a year, still saves something with the futures' trading costs and the funding it pays half as high again, and saves something in 2024 and in 2025, the two whole years. All on futures goes forward if it passes and lost no more than 1 % of NAV in any of the earlier calendar years. Otherwise the mixed rail goes forward if it passes. Otherwise neither does.

A pass buys a design for the owner to judge. It is no trade, no change to the engine and no new registry record.

Known before the lines were written: the plain mean of BTC's funding on Kraken, 3.6 % a year; that a daily-ranked long side paid 2.02 % of NAV a year in funding over the same window (registry record 69); and that funding on the four largest coins was near zero in the year to December 2026.

## The scripts

Both ran from the repository root, `rail.py` with `PYTHONPATH=.`, from `.local/iter-222/`, where they and the saved answers are kept on the workstation.

### `pull.py`

Reads the index and mark candles. sha256 `b01b842abd241341aa95b9cc7b05ef8249ce9239de4852cd16256dd044d6b153`.

```python
"""Kraken's public chart service: the four-hourly index and mark candles of ten perpetuals, as answered, one file a request."""
import json, pathlib, time, urllib.request
OUT = pathlib.Path(__file__).parent / "candles"
COINS = ("XBT", "ETH", "SOL", "XRP", "ADA", "LINK", "DOGE", "LTC", "DOT", "AVAX")
START, END, STEP = 1696118400, 1775001600, 4 * 3600 * 1500
for coin in COINS:
    for kind in ("spot", "mark"):
        for lo in range(START, END + 1, STEP):
            path = OUT / f"{coin}-{kind}-{lo}.json"
            if path.exists():
                continue
            hi = min(lo + STEP - 4 * 3600, END)
            url = f"https://futures.kraken.com/api/charts/v1/{kind}/PF_{coin}USD/4h?from={lo}&to={hi}"
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "curl"}), timeout=60) as r:
                body = r.read()
            n = len(json.loads(body)["candles"])
            path.write_bytes(body)
            print(coin, kind, lo, hi, n, flush=True)
            time.sleep(0.4)
```

Its 80 answers, read on 2026-12-17 and concatenated in the order of their names, have sha256 `da789273d4b93d5e0d003891d0bcbb6a0c940de3d1cbb0817e83221bb3481acb`.

### `rail.py`

sha256 `252440b4ac611e4101c5bab221a2fa8d1b68827a0154717934318bb5149c9cdd`.

```python
"""What record 47's positions cost to hold on Kraken's perpetuals instead of on spot. Positions, trading costs, funding and
the gap between a perpetual and its index only: the book's own return is neither computed nor printed.

rail.py selftest | positions DATA | read DATA CANDLES | earlier DATA"""
import glob, json, math, sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np

COINS = {"BTC": "XBT", "ETH": "ETH", "SOL": "SOL", "XRP": "XRP", "ADA": "ADA", "LINK": "LINK", "DOGE": "DOGE", "LTC": "LTC", "DOT": "DOT", "AVAX": "AVAX"}
PPY, HOUR, BAR = 2190, timedelta(hours=1), timedelta(hours=4)
START, END = datetime(2023, 10, 1, tzinfo=UTC), datetime(2026, 4, 1, tzinfo=UTC)
SPOT_LOW, SPOT_REGISTERED, FEE, STRESS = 0.0042, 0.0060, 0.0005, 1.5
LOOK = 72  # hours of past funding the mixed rail reads
FUTURES_BEFORE = 0.0009  # a futures side, fee and crossing, as the mixed rail's limit assumes it


def limit(held, traded):
    """The funding rate a year above which a bought unit is cheaper on spot: the trading it saves, both sides, over the years
    a unit is held, twice the mean size over the size traded a year."""
    return 2 * (SPOT_LOW - FUTURES_BEFORE) / (2 * held / traded)


def rails(weights, past_rate, top):
    """Per coin and return, the part of `weights` the mixed rail holds on futures: a buy goes to futures unless the mean
    hourly funding of the last `LOOK` hours, a year, is above `top`; a sale takes the futures part first."""
    fut = np.zeros_like(weights)
    for a in range(weights.shape[1]):
        f = s = 0.0
        for k, w in enumerate(weights[:, a]):
            step = w - (f + s)
            if step > 0:
                if past_rate[k, a] * 8760 > top: s += step
                else: f += step
            elif step < 0:
                cut = min(f, -step); f -= cut; s = max(0.0, s - (-step - cut))
            if w == 0: f = s = 0.0
            fut[k, a] = f
    return fut


def saving(weights, fut, before, cost, paid, gap, *, spot_cost, stress=1.0):
    """Per return, what the mix saves against all on spot: (trading, funding, gap). `weights` and `fut` have a row a return,
    `before` the weights held just before the first; the futures part starts from nothing it was not bought into."""
    w0 = np.vstack([before, weights[:-1]]); f0 = np.vstack([before * 0 + fut[0] * 0, fut[:-1]])
    f0[0] = np.minimum(before, fut[0])
    all_spot = np.abs(weights - w0) * spot_cost
    s, sp = weights - fut, w0 - f0
    mixed = np.abs(s - sp) * spot_cost + np.abs(fut - f0) * cost * stress
    owed = fut * paid
    return (all_spot - mixed).sum(1), -np.where(owed > 0, owed * stress, owed).sum(1), (fut * gap).sum(1)


def book(data):
    from cli.portfolio.crossfreq_system import CrossfreqSystemConfig, build_crossfreq_system_fast
    from cli.portfolio.record44_legs import load_union
    root = Path(data) / "ohlc-full"
    d_ts, d_px = load_union(1440, root=root); h_ts, h_px = load_union(240, root=root)
    r = build_crossfreq_system_fast(d_px, d_ts, h_px, h_ts, config=CrossfreqSystemConfig(fee_per_side=0.0040, spread_per_side=0.0020))
    n = r.n_periods
    w = np.array([r.final_targets[a][:n] for a in COINS]).T
    if n != 27337 or (w < 0).any(): raise SystemExit(f"not record 47's long-only book: {n} returns, lowest weight {w.min()}")
    return [t + BAR for t in h_ts[: n + 1]], w


def shape(close, w, lo, hi):
    ks = [k for k in range(1, len(w)) if lo <= close[k] < hi]
    years = len(ks) / PPY
    traded = sum(float(np.abs(w[k] - w[k - 1]).sum()) for k in ks) / years
    return float(w[ks].sum(1).mean()), traded, years


def positions(data):
    close, w = book(data)
    held, traded, years = shape(close, w, datetime(2013, 1, 1, tzinfo=UTC), END)
    print(f"whole history: held {held:.4f}, traded a year {traded:.4f}")
    held, traded, years = shape(close, w, datetime(2013, 1, 1, tzinfo=UTC), START)
    print(f"before {START:%Y-%m-%d}: held {held:.4f}, traded a year {traded:.4f}, a unit is held {2 * held / traded * 365:.1f} days, limit {limit(held, traded):.4f} a year")
    for y, (lo, hi) in slices().items():
        held, traded, years = shape(close, w, lo, hi); print(y, f"held {held:.4f} traded a year {traded:.4f} returns {round(years * PPY)}")


def slices():
    edge = [START] + [datetime(y, 1, 1, tzinfo=UTC) for y in (2024, 2025, 2026)] + [END]
    return {str(a.year): (a, b) for a, b in zip(edge, edge[1:])}


def hourly(data, name, value):
    """`value` by hour from `LOOK` hours before START to END and by coin, NaN where the set holds none."""
    import polars as pl
    first = START - timedelta(hours=24); rows = int((END - first) / HOUR)
    out = np.full((rows, 10), np.nan)
    f = pl.read_parquet(Path(data) / "kraken-futures-panel" / f"{name}.parquet")
    for i, c in enumerate(COINS.values()):
        g = f.filter(pl.col("contract") == f"PF_{c}USD")
        at = ((g["ts"] - first).dt.total_seconds() / 3600).to_numpy(); v = g[value].to_numpy(); ok = (at >= 0) & (at < rows)
        out[at[ok].astype(int), i] = v[ok]
    return first, out


def opens(folder, coin, kind):
    out = {}
    for p in sorted(glob.glob(f"{folder}/{coin}-{kind}-*.json")):
        for c in json.loads(Path(p).read_text())["candles"]: out[datetime.fromtimestamp(c["time"] / 1000, UTC)] = float(c["open"])
    return out


def read(data, candles):
    close, w = book(data)
    held, traded, _ = shape(close, w, datetime(2013, 1, 1, tzinfo=UTC), START); top = limit(held, traded)
    ks = [k for k in range(len(w)) if START <= close[k] < END]
    if len(ks) != 5476 or close[ks[0]] != START or close[ks[-1] + 1] != END: raise SystemExit(f"{len(ks)} returns, {close[ks[0]]} to {close[ks[-1] + 1]}")
    weights, before = w[ks], w[ks[0] - 1]
    first, rate = hourly(data, "funding", "funding_rate"); _, bp = hourly(data, "costs", "cost_bp")
    print("hours without a rate", np.isnan(rate[24:]).sum(0).tolist(), "without a cost", np.isnan(bp[24:]).sum(0).tolist())
    at = [int((close[k] - first) / HOUR) for k in ks]
    known = np.nan_to_num(rate); span = [int((close[k + 1] - close[k]) / HOUR) for k in ks]; paid = np.array([known[i : i + h].sum(0) for i, h in zip(at, span)])
    print("returns longer than four hours", {str(close[k]): h for k, h in zip(ks, span) if h != 4})
    with np.errstate(invalid="ignore"):
        import warnings; warnings.simplefilter("ignore", RuntimeWarning)
        past = np.nan_to_num(np.array([np.nanmean(rate[max(0, i - LOOK) : i], axis=0) if i else np.zeros(10) for i in at]))
    mean_bp = np.nanmean(bp, axis=0); cost = FEE + np.array([np.where(np.isnan(bp[i]), mean_bp, bp[i]) for i in at]) / 1e4
    mark = np.array([[m[close[k]] for k in [*ks, ks[-1] + 1]] for m in (opens(candles, c, "mark") for c in COINS.values())]).T
    index = np.array([[m[close[k]] for k in [*ks, ks[-1] + 1]] for m in (opens(candles, c, "spot") for c in COINS.values())]).T
    gap = mark[1:] / mark[:-1] - index[1:] / index[:-1]
    print(f"limit {top:.4f} a year | mean cost a side weighted by what is traded {(np.abs(np.diff(np.vstack([before, weights]), axis=0)) * cost).sum() / np.abs(np.diff(np.vstack([before, weights]), axis=0)).sum():.6f}")
    print(f"funding a year, % : plain mean of the ten {rate[24:][~np.isnan(rate[24:])].mean() * 876000:.2f}, weighted by what is held {(weights * paid).sum() / (weights.sum(1) * span).sum() * 876000:.2f}")
    year = np.array([close[k].year for k in ks]); arms = {"futures": weights, "mixed": rails(weights, past, top)}
    print("mixed: share of the holding on futures", round(arms["mixed"].sum() / weights.sum(), 4))
    report(arms, weights, before, cost, paid, gap, year)


def report(arms, weights, before, cost, paid, gap, year):
    for name, fut in arms.items():
        for label, spot, stress in (("low spot cost", SPOT_LOW, 1.0), ("low spot cost, futures costs x1.5", SPOT_LOW, STRESS), ("registered spot cost", SPOT_REGISTERED, 1.0)):
            t, f, g = saving(weights, fut, before, cost, paid, gap, spot_cost=spot, stress=stress); net = t + f + g; pa = 100 * PPY / len(weights)
            print(f"{name} | {label} | % of NAV a year: trading {t.sum() * pa:.3f} funding {f.sum() * pa:.3f} gap {g.sum() * pa:.3f} saving {net.sum() * pa:.3f} | by year, % of NAV", {str(y): round(100 * net[year == y].sum(), 3) for y in sorted(set(year))})
            if stress == 1 and spot == SPOT_LOW:
                q = [net[i : i + 180].sum() * 100 for i in range(0, len(net), 180)]; print(f"   thirty-day stretches {len(q)}, above zero {sum(x > 0 for x in q)}, worst {min(q):.3f}, best {max(q):.3f} % of NAV")


def earlier(data):
    """2020 to September 2023 with Binance's funding in place of Kraken's, a futures side at `FUTURES_BEFORE`, no gap read."""
    import polars as pl
    from cli.alpha.short_side import funding_by_index
    from cli.derivatives.funding import PERP_SYMBOLS
    close, w = book(data); held, traded, _ = shape(close, w, datetime(2013, 1, 1, tzinfo=UTC), START); top = limit(held, traded)
    cols = []
    for c in COINS:
        f = pl.read_parquet(Path(data) / "derivatives-funding" / PERP_SYMBOLS[c] / "funding.parquet").sort("ts")
        cols.append([np.nan if x is None else x for x in funding_by_index(f["ts"].to_list(), f["funding_rate"].to_list(), [t - BAR for t in close])])
    rate = np.array(cols).T; ks = [k for k in range(len(w)) if datetime(2020, 1, 1, tzinfo=UTC) <= close[k] < START]
    weights, before, paid = w[ks], w[ks[0] - 1], rate[ks]
    print("share of the holding before a coin's first print", round(weights[np.isnan(paid)].sum() / weights.sum(), 4)); paid = np.nan_to_num(paid)
    past = np.array([np.nan_to_num(rate[max(0, k - LOOK // 4) : k]).sum(0) / LOOK for k in ks])
    print(f"funding a year, %, weighted by what is held {(weights * paid).sum() / weights.sum() / 4 * 876000:.2f}")
    arms = {"futures": weights, "mixed": rails(weights, past, top)}; print("mixed: share of the holding on futures", round(arms["mixed"].sum() / weights.sum(), 4))
    report(arms, weights, before, np.full_like(weights, FUTURES_BEFORE), paid, np.zeros_like(weights), np.array([close[k].year for k in ks]))


def selftest():
    flat = np.zeros(1); n = 200
    w = np.full((n, 1), 0.2); paid = np.full((n, 1), 4e-5); gap = np.zeros((n, 1)); cost = np.full((n, 1), 0.0007)
    t, f, g = saving(w, w, flat, cost, paid, gap, spot_cost=0.0042)
    assert math.isclose(t.sum(), 0.2 * (0.0042 - 0.0007)) and math.isclose(f.sum(), -0.2 * 4e-5 * n) and g.sum() == 0
    t, f, g = saving(w, w * 0, flat, cost, paid, gap, spot_cost=0.0042); assert t.sum() == f.sum() == 0
    t, f, g = saving(w, w, flat, cost, -paid, gap, spot_cost=0.0042, stress=1.5); assert math.isclose(f.sum(), 0.2 * 4e-5 * n)
    t, f, g = saving(w, w, flat, cost, paid, gap, spot_cost=0.0042, stress=1.5); assert math.isclose(f.sum(), -0.3 * 4e-5 * n)
    up = np.array([[0.0], [0.1], [0.3], [0.15], [0.0], [0.1]]); rate = np.array([[0], [0], [1e-3], [1e-3], [1e-3], [0]])
    assert np.allclose(rails(up, rate, 0.15)[:, 0], [0, 0.1, 0.1, 0, 0, 0.1])
    rng = np.random.default_rng(1); w = np.abs(rng.normal(0, 0.05, (500, 10))) * (rng.random((500, 10)) < 0.7); past = rng.normal(0, 4e-5, (500, 10))
    m = rails(w, past, 0.15); assert (m >= 0).all() and (m <= w + 1e-12).all()
    later = past.copy(); later[300:] = rng.normal(0, 1, later[300:].shape); assert (rails(w, later, 0.15)[:300] == m[:300]).all()
    assert (rails(w, past * 0, 0.15) == 0).sum() == (w == 0).sum() and np.allclose(rails(w, past * 0, 0.15), w)
    print("selftest ok")


if __name__ == "__main__":
    {"selftest": selftest, "positions": positions, "read": read, "earlier": earlier}[sys.argv[1]](*sys.argv[2:])
```
