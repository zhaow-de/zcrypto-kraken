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
- **Earlier years.** January 2020 to September 2023 with Binance's funding in place of Kraken's and a flat 0.0009 a side. It was taken to overstate the cost, since Binance's formula makes a holder pay about 11 % a year by default and Kraken's does not; *What it said* shows that it does not.

A rail passes when it saves at least 0.50 % of NAV a year, still saves something with the futures' trading costs and the funding it pays half as high again, and saves something in 2024 and in 2025, the two whole years. All on futures goes forward if it passes and lost no more than 1 % of NAV in any of the earlier calendar years. Otherwise the mixed rail goes forward if it passes. Otherwise neither does.

A pass buys a design for the owner to judge. It is no trade, no change to the engine and no new registry record.

Known before the lines were written: the plain mean of BTC's funding on Kraken over the year to December 2026, 3.6 % a year (over this page's window it was 11.55); that a daily-ranked long side paid 2.02 % of NAV a year in funding over the same window (registry record 69); and that funding on the four largest coins was near zero in the year to December 2026.

## What it said

**All on futures fails every line; the mixed rail passes every line and goes forward.** In % of NAV a year, against all on spot at 0.0042 a side; a year's column is that calendar year's sum, 2023 and 2026 one quarter each:

| October 2023 to March 2026 | trading | funding | gap | saved | 2023 | 2024 | 2025 | 2026 |
| -- | -- | -- | -- | -- | -- | -- | -- | -- |
| all on futures | 2.073 | -1.890 | -0.020 | **0.163** | -0.392 | -0.931 | 1.365 | 0.366 |
| the same, futures costs half as high again | 1.873 | -2.903 | -0.020 | -1.050 | -0.845 | -2.814 | 0.719 | 0.314 |
| mixed | 1.511 | -0.463 | -0.004 | **1.044** | 0.081 | 0.745 | 1.418 | 0.366 |
| the same, futures costs half as high again | 1.370 | -0.735 | -0.004 | 0.632 | 0.003 | 0.305 | 0.958 | 0.314 |

| January 2020 to September 2023, Binance's funding | trading | funding | saved | 2020 | 2021 | 2022 | 2023 |
| -- | -- | -- | -- | -- | -- | -- | -- |
| all on futures | 1.436 | -2.533 | -1.097 | -1.807 | -3.611 | 0.681 | 0.622 |
| mixed | 1.046 | -0.476 | 0.570 | 0.451 | 0.368 | 0.679 | 0.642 |
| the same, futures costs half as high again | 0.904 | -0.742 | 0.161 | -0.288 | 0.044 | 0.501 | 0.349 |

- **Why holding everything on futures does not pay.** The book holds coins when they rise, and that is when funding is dear: weighted by what the book held it was 17.44 % a year, against a plain mean of 9.15 % over the same ten coins and hours. What the cheaper trades save, the funding takes back.
- **Why the mixed rail does.** It had 0.4497 of the holding on futures, the part bought while funding was cheap. Of the 31 thirty-day stretches 28 were above zero and the worst was -0.040 % of NAV; all on futures had 21 above zero and a worst of -0.819 %.
- **The gap is small.** The mark price drifting from the index cost 0.020 % a year at most.
- **Coverage.** Nine hours a coin had no funding rate and count as nothing paid; no hour lacked a cost. Two returns span eight hours, where `ohlc-full` lacks a bar.
- At the registered 0.0060 a side the savings are 1.223 and 1.813 % a year; that comparison decides nothing.
- **Binance's funding flatters the earlier years.** Where both exist, October 2023 to March 2026, Kraken's cost this holding 17.45 % a year and Binance's 12.98. With Binance's rates raised by that ratio, 1.345, the mixed rail saves 0.456 % a year in the earlier years in place of 0.570, above zero in each, and all on futures loses 1.972.

### How far it bends

A second agent rebuilt both rails from the rule's text before opening `rail.py`; no figure of a whole period differed by more than 0.01 % of NAV a year. Its scripts are the last three below. Its further runs, on the mixed rail over October 2023 to March 2026, in % of NAV a year:

| Changed | Saved |
| -- | -- |
| the newest hour, 4 hours, 24 hours of funding withheld | 1.044, 1.029, 1.014 |
| the mean taken over 4, 24, 168, 720 hours in place of 72 | 1.039, 1.041, 0.925, 0.751 |
| the limit at 0.05, 0.10, 0.20, 0.40 a year in place of 0.1457 | 0.699, 0.961, 0.959, 0.651 |
| the futures' crossing cost times 5, times 10 | 0.770, 0.427 |
| without its best coin, without its best two | 0.839, 0.695 |

- **The spot fee decides, so the size of the book does.** At Kraken's 0.30 % maker tier the mixed rail saves 0.616, at 0.25 % 0.422, at 0.22 % 0.317, each with 0.0002 of spread and the limit set again by its formula. The book trades 0.48 of its NAV in thirty days on average, and the tier follows that volume: with the limit left as it was, a book of 5,000 USD saves 0.855, 10,000 saves 0.648, 20,000 saves 0.473 and 50,000 saves 0.249.
- **Its weak point is what stays on futures after funding rises:** 24 % of the futures holding, paying 0.262 of the 0.463 funding cost.
- **Buying above the mark costs next to nothing.** The recorded crossing cost is half the gap between a buy and a sell, so it would miss a futures price that stands above the mark just when the book buys. `fill.py` reads that from Kraken's trade candles: it would have cost the mixed rail 0.005 % of NAV a year at once and 0.020 % a quarter of an hour later, and all on futures 0.019 and 0.030 %.

## What it leaves out

- **Tax.** Master plan §11's scenarios put spot gains under one rule, at the personal rate, and futures gains under another, at 26.375 %, and a loss under one does not lower a gain under the other. The book's own gain is taxed differently on each rail, which may be worth more than the saving, in either direction.
- **The wallet.** Futures losses, fees and funding are settled in USD; from a euro balance Kraken converts at no fee (its support page "Collateral currencies", 2026-10-30), but an unrealised loss not covered by USD is charged 0.0025 % an hour (its page on multi-collateral fees, 2026-11-16). The cash has to be split between the two wallets or put into one.
- **The euro.** A coin bought on spot in EUR carries the dollar's moves against the euro; a future does not. That changes the result, not the cost.
- **The brake.** The positions are held fixed, but the live drawdown brake reads the book's own result, which another rail would change.
- **Small orders.** 16 % of what the book trades is in steps under 0.1 % of NAV, and no lot size is applied.
- **The engine.** It knows no futures position: its equity, its limits, its kill switch, its flattening, its daily reconciliation and its tax export all count spot alone.

## The scripts

They ran from the repository root, `rail.py` and `fill.py` with `PYTHONPATH=.`, from `.local/iter-222/`, where they and the saved answers are kept on the workstation.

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

### `fill.py`

Written after the rule's figures were read, to price what they leave out; it decides nothing. Its 940 answers, read on 2026-12-17 and concatenated in the order of their names, have sha256 `3227136c56a3b22410b31756b157ce5b14c39a29f38136594fbf3af0698d4445`. sha256 `27aeb2dabd469c0c76c20c1465d845455b9e5596b3ed6f7de2c19ebe2d7c9689`.

```python
"""Does a futures price stand above the mark just when the book buys, or below it when it sells? Kraken's public 15-minute trade and
mark candles: at every bar's close, the last trade over the mark fifteen minutes later, and the first of each at once. Added to the
cost of every futures trade of both rails; no return of the book is computed.

fill.py pull | selftest | read DATA CANDLES"""
import json, sys, time, urllib.request
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).parent; OUT = HERE / "quarter"; sys.path.insert(0, str(HERE))
COINS = ("XBT", "ETH", "SOL", "XRP", "ADA", "LINK", "DOGE", "LTC", "DOT", "AVAX")
START, END, Q, N = 1696118400, 1775001600, 900, 1900


def pull():
    for coin in COINS:
        for kind in ("trade", "mark"):
            for lo in range(START, END + 1, Q * N):
                path = OUT / f"{coin}-{kind}-{lo}.json"
                if path.exists(): continue
                hi = min(lo + Q * (N - 1), END); url = f"https://futures.kraken.com/api/charts/v1/{kind}/PF_{coin}USD/15m?from={lo}&to={hi}"
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "curl"}), timeout=60) as r: body = r.read()
                d = json.loads(body); n = len(d["candles"])
                if d.get("more_candles") or n != (hi - lo) // Q + 1: print(coin, kind, lo, "got", n, "of", (hi - lo) // Q + 1, d.get("more_candles"), flush=True)
                path.write_bytes(body); time.sleep(0.25)
    print("done", flush=True)


def ratios():
    """{coin: {bar close: (first trade over first mark, last trade over last mark of the quarter hour that starts there)}}"""
    out = {}
    for coin in COINS:
        side = {}
        for kind in ("trade", "mark"):
            side[kind] = {}
            for p in sorted(OUT.glob(f"{coin}-{kind}-*.json")):
                for c in json.loads(p.read_text())["candles"]:
                    if c["time"] % 14400000 == 0: side[kind][c["time"] // 1000] = (float(c["open"]), float(c["close"]), float(c["volume"]))
        out[coin] = {datetime.fromtimestamp(t, UTC): (v[0] / side["mark"][t][0] - 1, v[1] / side["mark"][t][1] - 1, v[2]) for t, v in side["trade"].items() if t in side["mark"]}
    return out


def drag(fut, before, over):
    """What buying above the mark and selling below it costs, per return: the signed change of the futures part times the ratio."""
    import numpy as np
    return (np.diff(np.vstack([np.minimum(before, fut[0]), fut]), axis=0) * over).sum(1)


def selftest():
    import numpy as np
    f = np.array([[0.1], [0.3], [0.0]]); over = np.array([[0.01], [0.02], [-0.01]])
    assert np.allclose(drag(f, np.zeros(1), over), [0.0, 0.004, 0.003]) or np.allclose(drag(f, np.zeros(1), over), [0.001, 0.004, 0.003])
    assert np.allclose(drag(f, np.zeros(1), -over), -drag(f, np.zeros(1), over)); print("selftest ok")


def read(data, candles):
    import numpy as np
    import rail
    close, w = rail.book(data); held, traded, _ = rail.shape(close, w, datetime(2013, 1, 1, tzinfo=UTC), rail.START); top = rail.limit(held, traded)
    ks = [k for k in range(len(w)) if rail.START <= close[k] < rail.END]; weights, before = w[ks], w[ks[0] - 1]
    first, rate = rail.hourly(data, "funding", "funding_rate"); at = [int((close[k] - first) / rail.HOUR) for k in ks]
    import warnings; warnings.simplefilter("ignore", RuntimeWarning)
    past = np.nan_to_num(np.array([np.nanmean(rate[max(0, i - rail.LOOK) : i], axis=0) if i else np.zeros(10) for i in at]))
    r = ratios(); year = np.array([close[k].year for k in ks]); pa = 100 * rail.PPY / len(ks)
    missing = [sum(close[k] not in r[c] for k in ks) for c in COINS]; quiet = [sum(r[c].get(close[k], (0, 0, 0))[2] == 0 for k in ks) for c in COINS]
    print("bars without a candle", missing, "| with no trade in the quarter hour", quiet)
    for label, j in (("at once", 0), ("a quarter hour later", 1)):
        over = np.array([[r[c].get(close[k], (0, 0, 0))[j] for c in COINS] for k in ks])
        print(label, "| mean over the mark, bp, by coin", np.round(over.mean(0) * 1e4, 2).tolist(), "largest either way", round(float(np.abs(over).max()) * 1e4, 1))
        for name, fut in (("futures", weights), ("mixed", rail.rails(weights, past, top))):
            step = np.diff(np.vstack([np.minimum(before, fut[0]), fut]), axis=0); d = drag(fut, before, over); b, s = step > 0, step < 0
            print(f"  {name}: costs {d.sum() * pa:.3f} % of NAV a year; bought {1e4 * (step * over)[b].sum() / step[b].sum():.2f} bp over the mark, sold {1e4 * (step * over)[s].sum() / step[s].sum():.2f} bp over it; by year", {str(y): round(100 * d[year == y].sum(), 3) for y in sorted(set(year))})


if __name__ == "__main__":
    {"pull": pull, "selftest": selftest, "read": read}[sys.argv[1]](*sys.argv[2:])
```

### `check/mine.py`

The second agent's rebuild of both rails, written before it opened `rail.py`; the three scripts of the check ran with `PYTHONPATH=.` from `.tmp/iter-222/check/` and are kept in `.local/iter-222/check/`. sha256 `ac253d1891f5e28e73daece8bafd8cd3eaf1415bac8332b8bbc4cbde5a7c3d8a`.

```python
"""My own derivation, written before rail.py was opened. `test` runs made-up cases; `run` the real figures."""
import sys, json, glob, pickle, os
from datetime import datetime, timedelta, timezone
import numpy as np

UTC = timezone.utc
HERE = os.path.dirname(os.path.abspath(__file__))
COINS = ("ADA", "AVAX", "BTC", "DOGE", "DOT", "ETH", "LINK", "LTC", "SOL", "XRP")
TAG = {"BTC": "XBT"}
FEE = 0.0005
HPY = 8766.0


def simulate(W, W0, spot, fcost, pay, recv, gap, sig=None, limit=None, start_fut=0.0, cmul=1.0, pmul=1.0):
    """W[k,a] weight held over interval k, changed at its start; W0 the weights before it.
    fcost[k,a] futures cost a side at the start of k; pay/recv[k,a] the positive / negative funding summed over k's
    hours (recv <= 0); gap[k,a] mark return less index return over k. sig/limit None = all on futures.
    Returns per-interval arrays: saved trading, funding (signed as a gain), gap, futures weight, weight, futures turnover."""
    n, m = W.shape
    f = W0.copy() if sig is None else W0 * start_fut
    s = W0 - f
    out = {k: np.zeros((n, m)) for k in ("saved", "fund", "gap", "fw", "fturn", "turn")}
    for k in range(n):
        d = W[k] - (f + s)
        buy, sell = np.maximum(d, 0), np.maximum(-d, 0)
        tofut = np.ones(m, bool) if sig is None else ~(sig[k] > limit)
        bf = np.where(tofut, buy, 0.0)
        sf = np.minimum(sell, f)
        f = f + bf - sf
        s = s + (buy - bf) - (sell - sf)
        tf = bf + sf
        out["turn"][k], out["fturn"][k] = buy + sell, tf
        out["saved"][k] = tf * (spot - fcost[k] * cmul)
        out["fund"][k] = -f * (pay[k] * pmul + recv[k])
        out["gap"][k] = f * gap[k]
        out["fw"][k] = f
    return out


def test():
    # Case 1: one coin, 0.2 bought at k0 from flat, held 2 intervals, sold to 0.1 at k2; all on futures.
    W = np.array([[0.2], [0.2], [0.1]]); W0 = np.zeros(1)
    fc = np.full((3, 1), 0.001); pay = np.array([[0.01], [0.0], [0.02]]); recv = np.array([[0.0], [-0.005], [0.0]])
    gap = np.array([[0.001], [-0.002], [0.0]])
    o = simulate(W, W0, 0.004, fc, pay, recv, gap)
    assert np.isclose(o["saved"].sum(), 0.3 * 0.003)
    assert np.isclose(o["fund"].sum(), -(0.2 * 0.01 - 0.2 * 0.005 + 0.1 * 0.02))
    assert np.isclose(o["gap"].sum(), 0.2 * 0.001 - 0.2 * 0.002)
    o = simulate(W, W0, 0.004, fc, pay, recv, gap, cmul=1.5, pmul=1.5)
    assert np.isclose(o["saved"].sum(), 0.3 * 0.0025) and np.isclose(o["fund"].sum(), -(0.003 - 0.001 + 0.003))
    # Case 2: mixed. 0.1 to spot (signal high), 0.1 to futures (low), then a sale of 0.15: futures 0.1 first, spot 0.05.
    W = np.array([[0.1], [0.2], [0.05]]); sig = np.array([[0.5], [0.1], [0.9]])
    o = simulate(W, W0, 0.004, fc, pay, recv, gap, sig, 0.1457)
    assert np.allclose(o["fw"][:, 0], [0, 0.1, 0]) and np.allclose(o["fturn"][:, 0], [0, 0.1, 0.1])
    assert np.isclose(o["saved"].sum(), 0.2 * 0.003) and np.isclose(o["fund"].sum(), 0.1 * 0.005)
    # Case 3: hourly sums and the 72-hour signal: hour stamps are starts; a print at the trade hour is not yet in it.
    h0 = datetime(2024, 1, 1, tzinfo=UTC); rate = {h0 + timedelta(hours=i): (1.0 if i < 72 else 5.0) for i in range(80)}
    S, P, R = hourly_tables([h0 + timedelta(hours=72), h0 + timedelta(hours=76)], rate, 72)
    assert np.isclose(S[0], 1.0 * HPY) and np.isclose(P[0], 20.0) and R[0] == 0
    print("made-up cases pass")


def hourly_tables(bounds, rate, look, lag=0):
    """signal at each interval start (mean of the `look` hours whose start is before it, less `lag` hours), and the sums
    of the positive and negative rates over the interval's hours."""
    S, P, R = [], [], []
    H = timedelta(hours=1)
    for a, b in zip(bounds[:-1], bounds[1:]):
        w = [rate[a - H * (i + lag)] for i in range(1, look + 1) if a - H * (i + lag) in rate]
        S.append(sum(w) / len(w) * HPY if w else float("nan"))
        hs = []
        t = a
        while t < b:
            hs.append(rate.get(t, 0.0)); t += H
        P.append(sum(x for x in hs if x > 0)); R.append(sum(x for x in hs if x < 0))
    return np.array(S), np.array(P), np.array(R)


def positions():
    c = os.path.join(HERE, "pos.pkl")
    if os.path.exists(c):
        return pickle.load(open(c, "rb"))
    from cli.portfolio.crossfreq_system import CrossfreqSystemConfig, build_crossfreq_system_fast
    from cli.portfolio.record44_legs import load_union
    dts, dp = load_union(1440); hts, hp = load_union(240)
    r = build_crossfreq_system_fast(dp, dts, hp, hts, config=CrossfreqSystemConfig(fee_per_side=0.0040, spread_per_side=0.0020))
    W = np.array([r.final_targets[a] for a in COINS]).T
    close = [t + timedelta(hours=4) for t in hts]
    x = (close, W, r.n_periods)
    pickle.dump(x, open(c, "wb"))
    return x


def kraken_inputs(bounds, look=72, lag=0):
    import polars as pl
    n = len(bounds) - 1
    fu = pl.read_parquet("data/kraken-futures-panel/funding.parquet"); co = pl.read_parquet("data/kraken-futures-panel/costs.parquet")
    S, P, R, C, G = (np.zeros((n, 10)) for _ in range(5)); miss = [0, 0, 0]
    for j, a in enumerate(COINS):
        k = TAG.get(a, a); name = f"PF_{k}USD"
        q = fu.filter(pl.col.contract == name); rate = dict(zip(q["ts"].to_list(), q["funding_rate"].to_list()))
        S[:, j], P[:, j], R[:, j] = hourly_tables(bounds, rate, look, lag)
        h = bounds[0]
        while h < bounds[-1]:
            miss[0] += h not in rate; h += timedelta(hours=1)
        q = co.filter(pl.col.contract == name); cost = dict(zip(q["ts"].to_list(), q["cost_bp"].to_list())); mean = q["cost_bp"].mean()
        miss[1] += sum(t not in cost for t in bounds[:-1])
        C[:, j] = [FEE + cost.get(t, mean) / 1e4 for t in bounds[:-1]]
        px = {}
        for kind in ("spot", "mark"):
            d = {}
            for p in sorted(glob.glob(f".local/iter-222/candles/{k}-{kind}-*.json")):
                for c in json.load(open(p))["candles"]:
                    d[datetime.fromtimestamp(c["time"] / 1000, UTC)] = float(c["open"])
            miss[2] += sum(t not in d for t in bounds); last = None; v = []
            for t in bounds:
                last = d.get(t, last); v.append(last)
            px[kind] = np.array(v)
        G[:, j] = px["mark"][1:] / px["mark"][:-1] - px["spot"][1:] / px["spot"][:-1]
    return S, P, R, C, G, miss


def binance_inputs(bounds, look=72, spread=False):
    """Binance's funding: the settlement at t is paid on the weight held into t (interval ending at t)."""
    import polars as pl
    n = len(bounds) - 1; S, P, R, N = (np.zeros((n, 10)) for _ in range(4)); H = timedelta(hours=1)
    for j, a in enumerate(COINS):
        q = pl.read_parquet(f"data/derivatives-funding/{a}USDT/funding.parquet")
        rate = {}
        for t, r, i in zip(q["ts"].to_list(), q["funding_rate"].to_list(), q["interval_hours"].to_list()):
            t = (t + timedelta(minutes=30)).replace(minute=0, second=0, microsecond=0)
            for x in range(1, i + 1):
                rate[t - H * x] = r / i if spread else (r if x == 1 else 0.0)
        sp = {}
        for t, r, i in zip(q["ts"].to_list(), q["funding_rate"].to_list(), q["interval_hours"].to_list()):
            t = (t + timedelta(minutes=30)).replace(minute=0, second=0, microsecond=0)
            for x in range(1, i + 1): sp[t - H * x] = r / i
        _, P[:, j], R[:, j] = hourly_tables(bounds, rate, 1)
        # only whole prints settled by t enter the signal: hours of a print not yet settled are dropped
        for k, t in enumerate(bounds[:-1]):
            last = t - timedelta(hours=t.hour % 8) if True else t
            w = [sp[last - H * x] for x in range(1, look + 1) if last - H * x in sp]
            S[k, j] = np.mean(w) * HPY if w else np.nan
            N[k, j] = (t in sp)
    return S, P, R, N


def table(o, o6, oS, oN, bounds, label):
    yrs = np.array([t.year for t in bounds[:-1]]); span = (bounds[-1] - bounds[0]).total_seconds() / 3600 / HPY
    print(f"\n== {label}; {span:.4f} years; % of NAV, years as sums, 'a year' as sum/span")
    print(f"{'':8}{'saved':>8}{'fund':>8}{'gap':>8}{'TOTAL':>8}{'x1.5':>8}{'x1.5net':>8}{'@.0060':>8}{'fut%':>7}{'turn':>7}")
    tot = lambda q, m: 100 * sum(q[x][m].sum() for x in ("saved", "fund", "gap"))
    for y in [None, *sorted(set(yrs))]:
        m = np.ones(len(yrs), bool) if y is None else yrs == y; d = span if y is None else 1.0
        v = [100 * o[x][m].sum() / d for x in ("saved", "fund", "gap")]
        share = 100 * o["fw"][m].sum() / W_[m].sum()
        print(f"{'a year' if y is None else y:<8}" + "".join(f"{x:8.3f}" for x in v) + f"{sum(v):8.3f}{tot(oS, m)/d:8.3f}{tot(oN, m)/d:8.3f}{tot(o6, m)/d:8.3f}{share:7.1f}{o['turn'][m].sum()/d:7.2f}")


def run():
    global W_
    close, W, n = positions()
    print("returns", n, "rows", W.shape, "min weight", W.min())
    years = (close[-1] - close[0]).total_seconds() / 3600 / HPY
    T = np.abs(np.diff(np.vstack([np.zeros(10), W[:n]]), axis=0)).sum()
    print("turnover a year, whole history", T / years, "or per 2190 bars", T / (n / 2190))
    def rng(a, b):
        ks = [k for k in range(n) if close[k] >= a and close[k + 1] <= b]
        return ks[0], ks[-1] + 1
    for nm, a, b in (("main", datetime(2023, 10, 1, tzinfo=UTC), datetime(2026, 4, 1, tzinfo=UTC)), ("earlier", datetime(2020, 1, 1, tzinfo=UTC), datetime(2023, 10, 1, tzinfo=UTC))):
        i, j = rng(a, b); bounds = close[i : j + 1]; W_ = W[i:j]; W0 = W[i - 1]
        gaps = [(x, y) for x, y in zip(bounds, bounds[1:]) if y - x != timedelta(hours=4)]
        print("\n", nm, i, j, bounds[0], bounds[-1], "uneven steps", len(gaps), gaps[:3], "start weight", W0.sum(), "mean weight", W_.mean(0).sum())
        if nm == "main":
            S, P, R, C, G, miss = kraken_inputs(bounds); print("missing funding hours, cost hours, candles:", miss)
        else:
            S, P, R, N = binance_inputs(bounds); C = np.full_like(S, 0.0009); G = np.zeros_like(S)
            yr = np.array([t.year for t in bounds[:-1]])
            print("share of weight in coins Binance had no funding for:", {y: round(float((W_ * (1 - N))[yr == y].sum() / W_[yr == y].sum()), 4) for y in sorted(set(yr))})
        for lab, kw in (("all on futures", {}), ("mixed, first weights on spot", dict(sig=S, limit=0.1457)), ("mixed, first weights on futures", dict(sig=S, limit=0.1457, start_fut=1.0))):
            o = simulate(W_, W0, 0.0042, C, P, R, G, **kw)
            oS = simulate(W_, W0, 0.0042, C, P, R, G, cmul=1.5, pmul=1.5, **kw)
            R2 = R * 1.5
            oN = simulate(W_, W0, 0.0042, C, P, R2, G, cmul=1.5, pmul=1.5, **kw)
            o6 = simulate(W_, W0, 0.0060, C, P, R, G, **kw)
            table(o, o6, oS, oN, bounds, f"{nm}: {lab}")
        # the limit from before October 2023
        if nm == "earlier":
            for s0, lab in ((0, "from the first row"), (i, "from 2020")):
                w = W[s0:j]; d = np.abs(np.diff(np.vstack([W[s0 - 1] if s0 else np.zeros(10), w]), axis=0)).sum(); yy = (close[j] - close[s0]).total_seconds() / 3600 / HPY
                for c in (0.0042 - 0.0009,):
                    print("limit", lab, "turnover", d / yy, "mean gross", w.sum(1).mean(), "->", c * d / yy / w.sum(1).mean())


if __name__ == "__main__":
    test()
    if sys.argv[1:] == ["run"]:
        run()
```

### `check/attack.py`

Its changes to the mixed rail's settings, by coin, by month and by venue. Two blanks at the ends of lines are gone from the text here; the sha256 is of the file as it ran. sha256 `df79568501c1b0696ba8e9f5a5acaf4a933664ea7ac78c780ca4b5265c726fab`.

```python
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mine import *
import numpy as np, polars as pl
close, W, n = positions(); U = lambda *a: datetime(*a, tzinfo=UTC)
i = close.index(U(2023, 10, 1)); e = close.index(U(2020, 1, 1)); M = W[i:n]; E = W[e:i]
mb, eb = close[i : n + 1], close[e : i + 1]; ym = np.array([t.year for t in mb[:-1]]); ye = np.array([t.year for t in eb[:-1]])
S, P, R, C, G, _ = kraken_inputs(mb); bS, bP, bR, _ = binance_inputs(eb); mS, mP, mR, _ = binance_inputs(mb)
sm, se = 2.4997, 3.7481
def go(main=True, sig=None, lim=0.1457, spot=0.0042, cm=1.0, pm=1.0, P_=None, R_=None, C_=None, cols=None):
    w, w0 = (M, W[i - 1]) if main else (E, W[e - 1])
    p = P_ if P_ is not None else (P if main else bP); r = R_ if R_ is not None else (R if main else bR)
    c = C_ if C_ is not None else (C if main else np.full_like(E, 0.0009)); g = G if main else np.zeros_like(E)
    kw = {} if sig is None else dict(sig=sig, limit=lim, start_fut=1.0)
    o = simulate(w, w0, spot, c, p, r, g, cmul=cm, pmul=pm, **kw); t = o["saved"] + o["fund"] + o["gap"]
    return o, t, 100 * t.sum() / (sm if main else se)
def line(lab, sig, lim=0.1457, main=True, **kw):
    o, t, a = go(main, sig, lim, **kw); _, _, x = go(main, sig, lim, cm=1.5, pm=1.5, **kw); y = ym if main else ye; w = M if main else E
    print(f"{lab:38} total {a:7.3f}  x1.5 {x:7.3f}  fut {100*o['fw'].sum()/w.sum():5.1f}%  " + " ".join(f"{q}:{100*t[y==q].sum():7.3f}" for q in sorted(set(y))))
print("-- when the rate is known: hours withheld");
for lag in (0, 1, 4, 24): line(f"mixed, newest {lag} h withheld", kraken_inputs(mb, 72, lag)[0])
print("-- look-back, main / earlier")
for lk in (4, 8, 24, 48, 72, 168, 336, 720):
    line(f"main look {lk}", kraken_inputs(mb, lk)[0])
for lk in (8, 24, 72, 168, 336, 720): line(f"earlier look {lk}", binance_inputs(eb, lk)[0], main=False)
print("-- limit")
for l in (-9, 0.0, 0.05, 0.0728, 0.10, 0.1457, 0.20, 0.25, 0.2914, 0.40, 9): line(f"main limit {l}", S, l)
for l in (0.05, 0.0728, 0.10, 0.1457, 0.20, 0.2914, 0.40): line(f"earlier limit {l}", bS, l, main=False)
print("-- spot cost a side")
for s in (0.0010, 0.0017, 0.0020, 0.0025, 0.0030, 0.0035, 0.0042): line(f"main spot {s}", S, spot=s)
print("-- futures crossing cost times");
for m in (2, 3, 5, 10): line(f"main crossing x{m}", S, C_=FEE + (C - FEE) * m)
print("-- by coin, % NAV a year, mixed and all on futures")
o, t, a = go(True, S); o2, t2, a2 = go(True)
oe, te, ae = go(False, bS)
for j, c in enumerate(COINS):
    print(f"{c:5} weight {M[:,j].mean():.4f} mixed {100*t[:,j].sum()/sm:7.3f}  all {100*t2[:,j].sum()/sm:7.3f}  cross bp traded {1e4*((o['turn'][:,j]*(C[:,j]-FEE)).sum()/o['turn'][:,j].sum()):5.2f}  earlier mixed {100*te[:,j].sum()/se:7.3f}  mixed by year", {int(y): round(100*t[ym==y,j].sum(),3) for y in sorted(set(ym))})
srt = np.sort(100 * t.sum(0) / sm)[::-1]; print("mixed less its best coin", a - srt[0], "less its best two", a - srt[:2].sum())
q = t.sum(1); idx = np.array([(x.year - 2023) * 12 + x.month for x in mb[:-1]]); mo = {int(v): 100 * q[idx == v].sum() for v in sorted(set(idx))}
print("months", len(mo), "above zero", sum(v > 0 for v in mo.values()), "worst", min(mo.values()), "best three", sorted(mo.values())[-3:], "total less best three a year", (sum(mo.values()) - sum(sorted(mo.values())[-3:])) / sm)
print("-- Binance's funding against Kraken's on 2023-10 to 2026-03, weighted by what is held, % a year")
hrs = np.array([(b - a).total_seconds() / 3600 for a, b in zip(mb, mb[1:])]); den = (M.sum(1) * hrs).sum() / HPY
k, b = (M * (P + R)).sum() / den * 100, (M * (mP + mR)).sum() / den * 100; print("kraken", k, "binance", b, "ratio", k / b)
for y in sorted(set(ym)):
    z = ym == y; d = (M[z].sum(1) * hrs[z]).sum() / HPY; print(int(y), 100 * (M[z] * (P + R)[z]).sum() / d, 100 * (M[z] * (mP + mR)[z]).sum() / d)
for j, c in enumerate(COINS): print(c, "plain mean a year kraken", 100 * (P + R)[:, j].sum() / sm, "binance", 100 * (mP + mR)[:, j].sum() / sm)
line("main, all, Binance's funding", None, P_=mP, R_=mR); line("main, mixed, Binance's funding", mS, P_=mP, R_=mR)
f = k / b
for f in (1.25, k / b, 1.75, 2.0):
    line(f"earlier mixed, funding x{f:.3f}", bS * f, main=False, P_=bP * f, R_=bR * f)
line(f"earlier all, funding x{k/b:.3f}", None, main=False, P_=bP * k / b, R_=bR * k / b)
print("-- which sale first / no signal"); line("main all futures", None)
g = pl.read_parquet("data/kraken-futures-funding-20261211/PF_XBTUSD/funding.parquet"); print("BTC Kraken 2025-12-10 to 2026-12-11, % a year", g["funding_rate"].mean() * 876600)
hold = o["fw"]; print("held past the rise: share of mixed futures weight in hours its own signal was above the limit", hold[S > 0.1457].sum() / hold.sum(), "funding there % NAV a year", 100 * o["fund"][S > 0.1457].sum() / sm, "of", 100 * o["fund"].sum() / sm)
print("largest whole-book weight", M.sum(1).max(), "largest futures part", hold.sum(1).max())
st = np.abs(np.diff(np.vstack([W[i - 1], M]), axis=0)); st = st[st > 0]; print("steps", len(st), "share of traded in steps under 0.001 of NAV", st[st < 0.001].sum() / st.sum(), "under 0.0001", st[st < 0.0001].sum() / st.sum())
```

### `check/fees.py`

Its spot fee tiers and book sizes. sha256 `ddf899b2d54abc07362388c39e70b5b14c987b225531f4c7a14f1eb5e457866c`.

```python
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mine import *
import polars as pl
close, W, n = positions(); U = lambda *a: datetime(*a, tzinfo=UTC); i = close.index(U(2023, 10, 1)); M = W[i:n]; mb = close[i : n + 1]
S, P, R, C, G, _ = kraken_inputs(mb); ym = np.array([t.year for t in mb[:-1]]); sm = 2.4997
K = 4.2616 / 0.0965
def tot(o, spot, cm=1.0):
    return (o["fturn"] * (np.reshape(spot, (-1, 1)) - C * cm)) + o["fund"] + o["gap"]
def show(lab, lim, spot):
    o = simulate(M, W[i - 1], 0.0042, C, P, R, G, sig=S, limit=lim, start_fut=1.0); x = simulate(M, W[i - 1], 0.0042, C, P, R, G, sig=S, limit=lim, start_fut=1.0, pmul=1.5)
    t, q = tot(o, spot), tot(x, spot, 1.5)
    print(f"{lab:52} limit {lim:.4f} total {100*t.sum()/sm:6.3f} x1.5 {100*q.sum()/sm:6.3f} 2024 {100*t[ym==2024].sum():6.3f} 2025 {100*t[ym==2025].sum():6.3f}")
    return o
print("spot cost = the maker rate of the ladder's tier + 0.0002; the limit re-set to that cost by the author's own formula")
for lab, m in (("tier 1 maker 0.40", .0040), ("tier 2 maker 0.30", .0030), ("ladder before 2026-07-09, base maker 0.25", .0025), ("tier 3 maker 0.22", .0022), ("tier 4 maker 0.20", .0020)):
    show(lab, (m + .0002 - .0009) * K, np.full(len(M), m + .0002))
o = show("the author's case", 0.1457, np.full(len(M), .0042))
ft = o["fturn"].sum() / sm; a = 100 * tot(o, .0042).sum() / sm
print("mixed futures turnover a year", ft, "extra futures cost a side, bp, that brings the saving to 0.50", (a - .5) / ft * 100, "to zero", a / ft * 100)
turn = np.abs(np.diff(np.vstack([W[i - 181 : i + 0], M]), axis=0)).sum(1); cs = np.concatenate([[0], np.cumsum(turn)]); v = np.array([cs[k + 180] - cs[k] for k in range(len(M))])
print("traded in the 30 days before a trade, in NAV: mean", v.mean(), "median", np.median(v), "max", v.max())
for usd in (1000, 2000, 5000, 10000, 20000, 50000):
    ladder = np.select([v * usd >= 5e4, v * usd >= 2.5e4, v * usd >= 1e4, v * usd >= 2500], [.0015, .0020, .0022, .0030], .0040) + .0002
    d = o["turn"].sum(1); print(f"book of {usd} USD, tier by its own 30-day spot volume: mean cost on what is traded {(ladder*d).sum()/d.sum():.5f}", end=" | "); show("", 0.1457, ladder)
w0 = W[i - 1]; print("start weight", w0.sum(), "once-off cost of moving it, % NAV", 100 * (w0 * (.0042 + C[0])).sum())
usd = pl.read_parquet("data/kraken-usd-daily/bars.parquet").filter(pl.col.pair == "XBT").select("ts", pl.col.close.alias("u")); eur = pl.read_parquet("data/ohlc-full/BTC/EUR/1440.parquet").select("ts", pl.col.close.alias("e"))
usd = usd.with_columns(pl.col.ts.dt.date()); eur = eur.with_columns(pl.col.ts.dt.date()); j = usd.join(eur, on="ts").with_columns((pl.col.u / pl.col.e).alias("eurusd")).sort("ts")
for d in ("2023-09-30", "2023-12-31", "2024-12-31", "2025-12-31", "2026-03-31"): print("EUR/USD implied by BTC's two closes", d, j.filter(pl.col.ts.cast(pl.String) == d)["eurusd"].to_list())
# the share of the book's holding in which Kraken's signal was above the limit, by year
for y in sorted(set(ym)): z = ym == y; print(int(y), "share of the weight held while the signal was above the limit", round(float((M[z] * (S[z] > .1457)).sum() / M[z].sum()), 3))
```
