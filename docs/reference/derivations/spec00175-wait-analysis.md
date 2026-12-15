# Spec 00175's wait analysis

The scripts behind the measured basis of `docs/specs/00175-rung3-nav-2500-design.md` and the owner's asks of 2026-12-07 in the `[00175]` entries of `docs/research/14.phase6-decisions.md`: a replay of the registered book over the rolling canonical, placeability at hypothetical NAVs against Kraken's order floors, wait counts over analog starts and a P&L proxy; they ran on 2026-12-07 from `.tmp/gng-wait/` in the main checkout.

## What they back

- `docs/specs/00175-rung3-nav-2500-design.md:16`: the cycles since 11-18 whose largest leg clears its buy floor at the NAVs `stats/a2only.py` sweeps, from it, and the buy floors at the 12-07 closes, from `stats/floors.py`.
- `:18`: the book's state on the engine's 12-07 12Z inputs, from `hist/state.py`.
- `:21`: the analog starts' placed legs and EUR in weeks 1–2, from `stats/analogs.py` over `stats/sim.py`'s placements.
- `:31` and `:69`: the replay's rolling-24h and 28-day losses and its side cost, from `risk/risk_pnl.py`.
- `:32`: the replay's maximum gross and its EUR, from `stats/dist.py` and `risk/risk_pnl.py`.
- `:10`, `:56` and `docs/research/14.phase6-decisions.md:2063`: the delay a three-placing-boundary week costs over the similar starts, from `risk/evcount.py`, whose start lists are copied from `stats/analogs.py`'s output.
- `docs/research/14.phase6-decisions.md:2077`: the similar spells whose three counted weeks closed within four weeks, from `risk/evcount.py` over `stats/dist.py`'s weeks.
- `:49` and `docs/research/14.phase6-decisions.md:2043` restate `:16`'s counts, and `docs/plans/00175-rung3-nav-2500.md:1413-1449` pastes the asks.
- `hist/build_store.py`, `hist/replay.py`, `hist/gates.py` and `stats/common.py` are the stages every figure above runs through: the store of the rolling canonical's head, the per-cycle targets, their gate columns and the shared loaders.

Left out: `critic/navsweep.py` sweeps the account's own NAV among its values and `stats/validate_live.py` holds the account's live holding, so `:16`'s counts at the NAVs only `critic/navsweep.py` sweeps, and decisions-log `:2050`, have no derivation here; `hist/coverage.py`, `hist/gapcheck.py`, `hist/validate.py`, `hist/make_snapshots.py` and `stats/context.py` back no tracked figure; and no kept script prints `:32`'s largest per-cycle turnover, which the spec takes from the critic's correction.

## Inputs and provenance

- The scripts ran from the main checkout's root as `uv run python .tmp/gng-wait/<dir>/<script>.py`, importing `cli/` from the tree as it then stood, at a commit the run did not record. Their paths name `.tmp/gng-wait/`; the as-run tree, inputs and outputs included, is now `.local/kept-from-tmp/gng-wait/`, and `.local/gonogo/wait-analysis/`, which the spec cites, holds a byte-identical copy of every script.
- `hist/build_store.py` copied `data/ohlc-rolling`'s head as it stood on 2026-12-07, a head day the run did not keep; `hist/state.py` read the engine journal's 12-07 12Z cycle snapshot under `/mnt/zhao-crypto/engine-journal/`.
- `hist/replay.py` was last saved after its targets were first read, and `hist/gates.py` rewrote them after that: that the downstream figures come from the kept `replay.py` is consistent with the kept outputs, not proven by them.
- The same day a re-run of `stats/floors.py`, `stats/a2only.py`, `stats/analogs.py`, `stats/context.py`, `risk/risk_pnl.py` and `risk/evcount.py` on the kept targets, kept under `critic/`, printed each kept output byte for byte.

## The scripts

### `hist/build_store.py`

sha256 `2343359dfc5000a45c1cfb2f3e3b60eb9dfbe879ec3f04a3e3fb98f11157861d`, run as `.tmp/gng-wait/hist/build_store.py`.

```python
"""Materialise ohlc-rolling at its head into a store-shaped dir, exactly as `zcrypto engine seed` copies an absent
series (cli/engine/command.py:426-428): rolling.read_rolling(root, symbol, interval, head.day) -> write_parquet."""

import sys
from pathlib import Path

from cli.data import rolling
from cli.engine.store import GRID_INTERVALS, PAIR_KEYS, _store_path
from cli.ohlc.dataset import write_parquet

ROOT = Path("data/ohlc-rolling")
OUT = Path(".tmp/gng-wait/hist/store")

line = rolling.head(ROOT)
print(f"head line day={line.day} sha256={line.sha256[:12]}")
accept = "--accept-holes" in sys.argv
for symbol in PAIR_KEYS:
    for interval in GRID_INTERVALS:
        read = rolling.read_rolling(ROOT, symbol, interval, line.day, accept_holes=accept)
        f = read.frame
        write_parquet(f, _store_path(OUT, symbol, interval))
        print(
            f"{symbol:9s} {interval:5d} rows={f.height:6d} first={f['ts'].min()} last={f['ts'].max()} "
            f"null_close={f['close'].null_count()} holes={list(read.holes)}"
        )
```

### `hist/replay.py`

sha256 `81518801ec26ca49287d3b5f96fa73f108921eaa41489b39f27190c7f3f7bac4`, run as `.tmp/gng-wait/hist/replay.py`.

```python
"""One-pass whole-history replay of the registered combined system on the store-shaped copy of ohlc-rolling.

Inputs are read the way the engine reads its store (cli/engine/cycle.py:623, read_store_series) and contracted the way
the cycle contracts them (cycle.py:636-637, select_model_inputs over the ten /EUR legs); the build is the engine's own
call (cycle.py:677, build_crossfreq_system_fast, default config) and the per-row book is expanded onto the twelve-pair
basket with the cycle's own _expand_to_basket (cycle.py:678). The soak's build_null (cli/engine/soak.py:447-475) uses the
same one-pass shape. Row k of the result is the book set at h4_ts[k] + 4h (row n_periods is the forming row).

A one-pass row k reads whether each leg has a bar at k+1 (inverse-vol qualification and the Donchian map both test the
next stamp's presence), which a per-cycle build cannot see; such rows are recomputed with the per-cycle build
(`truncated_build`) and flagged `patched_per_cycle`. Rows whose own 4h bar lacks a listed leg are flagged
`engine_would_refuse` (run_cycle refuses a stale pair / a missing forming close there).
"""

from datetime import timedelta
from pathlib import Path

import polars as pl

from cli.engine.cycle import _expand_to_basket, select_model_inputs
from cli.engine.store import BASKET, GRID_INTERVALS, PAIR_KEYS, read_store_series
from cli.portfolio import build_crossfreq_system_fast

STORE = Path(".tmp/gng-wait/hist/store")
OUT = Path(".tmp/gng-wait/hist/targets.parquet")


def load_raw(store=STORE):
    return {(s, iv): read_store_series(store, s, iv) for s in PAIR_KEYS for iv in GRID_INTERVALS}


def model_inputs(raw):
    d_ts, d = select_model_inputs({s: raw[(s, 1440)] for s in PAIR_KEYS})
    h_ts, h = select_model_inputs({s: raw[(s, 240)] for s in PAIR_KEYS})
    return d, d_ts, h, h_ts


def truncated_build(raw, cycle_ts):
    """The engine's computation at `cycle_ts` on the canonical's bars: the store as it stands at that boundary (4h tail
    cycle_ts - 4h, daily tail midnight - 1d, cycle.py:205-207), then run_cycle step 4 and its forming row."""
    tail = {240: cycle_ts - timedelta(hours=4), 1440: cycle_ts.replace(hour=0) - timedelta(days=1)}
    cut = {}
    for (s, iv), (t, c) in raw.items():
        n = sum(1 for x in t if x <= tail[iv])
        cut[(s, iv)] = (t[:n], c[:n])
    d_ts, d = select_model_inputs({s: cut[(s, 1440)] for s in PAIR_KEYS})
    h_ts, h = select_model_inputs({s: cut[(s, 240)] for s in PAIR_KEYS})
    result = build_crossfreq_system_fast(d, d_ts, h, h_ts)
    n = result.n_periods
    targets = _expand_to_basket({a: s[n] for a, s in result.final_targets.items()})
    sleeves = {name: sum(abs(book[a][n]) for a in book) for name, book in result.sleeve_positions.items()}
    return targets, sleeves, len(d_ts), len(h_ts), result.multipliers[n]


def _row(cycle_ts, w, sleeves, mult):
    nz = {p: v for p, v in w.items() if v != 0.0}
    row = {"cycle_ts": cycle_ts}
    row.update({f"w_{p.replace('/', '_')}": w[p] for p in BASKET})
    row.update(
        gross=sum(abs(v) for v in w.values()),
        n_legs=len(nz),
        max_leg=max(nz, key=lambda p: abs(nz[p])) if nz else None,
        net=sum(w.values()),
        sleeve_gross_B=sleeves["B"],
        sleeve_gross_A1=sleeves["A1"],
        sleeve_gross_A2=sleeves["A2"],
        governor_mult=mult,
    )
    return row


def main():
    raw = load_raw()
    d, d_ts, h, h_ts = model_inputs(raw)
    print(f"model daily grid: {len(d_ts)} stamps {d_ts[0]} .. {d_ts[-1]}")
    print(f"model 4h grid:    {len(h_ts)} stamps {h_ts[0]} .. {h_ts[-1]}")
    result = build_crossfreq_system_fast(d, d_ts, h, h_ts)
    n = result.n_periods
    print(f"n_periods={n} cap_breach_bars={result.cap_breach_bars} governor_engaged_bars={result.governor_engaged_bars}")

    first = {a: next(k for k, v in enumerate(s) if v is not None) for a, s in h.items()}
    complete = next(k for k in range(len(h_ts)) if all(h[a][k] is not None for a in h))
    rows = []
    for k in range(n + 1):
        cycle_ts = h_ts[k] + timedelta(hours=4)
        own_gap = any(h[a][k] is None for a in h if k >= first[a])
        next_gap = k < n and any(h[a][k + 1] is None for a in h if k + 1 >= first[a])
        patched = k >= complete and next_gap and not own_gap
        if patched:
            w, sleeves, _, _, mult = truncated_build(raw, cycle_ts)
            print(f"patched {cycle_ts} with the per-cycle build")
        else:
            w = _expand_to_basket({a: s[k] for a, s in result.final_targets.items()})
            sleeves = {name: sum(abs(book[a][k]) for a in book) for name, book in result.sleeve_positions.items()}
            mult = result.multipliers[k]
        row = _row(cycle_ts, w, sleeves, mult)
        row.update(
            basket_complete=k >= complete,
            patched_per_cycle=patched,
            engine_would_refuse=own_gap,
            forming=(k == n),
        )
        rows.append(row)
    df = pl.DataFrame(rows, infer_schema_length=None)
    wcols = [f"w_{p.replace('/', '_')}" for p in BASKET]
    df = df.with_columns(
        turnover=pl.sum_horizontal([(pl.col(c) - pl.col(c).shift(1)).abs() for c in wcols]),
    ).with_columns(pl.when(pl.int_range(pl.len()) == 0).then(None).otherwise(pl.col("turnover")).alias("turnover"))
    df.write_parquet(OUT)
    df.write_csv(OUT.with_suffix(".csv"))
    print(f"wrote {OUT} (+ .csv) rows={df.height} first={df['cycle_ts'][0]} last={df['cycle_ts'][-1]}")
    print(f"basket complete from cycle {df.filter(pl.col('basket_complete'))['cycle_ts'][0]}; "
          f"rows from there: {df.filter(pl.col('basket_complete')).height}")
    print("engine_would_refuse rows since basket complete:",
          [str(t) for t in df.filter(pl.col("basket_complete") & pl.col("engine_would_refuse"))["cycle_ts"]])


if __name__ == "__main__":
    main()
```

### `hist/gates.py`

sha256 `1224872dc610c58526666f6895d9cc17f0aa28586d469cb96d8b39025c9fdeb8`, run as `.tmp/gng-wait/hist/gates.py`.

```python
"""Daily gate states over the whole history, joined onto targets.parquet by the cycles each daily row feeds, plus a
summary of the book's gross by year and the regime stretches.

A1 regime: BTC/EUR (BTC-ffilled) daily close > SMA(200) incl. that close -- _a1_asset_positions_fast's `gate`.
B gate:   the inverse-vol basket's equity > SMA(200) of it -- _b_daily_positions_fast's `gate`.
Daily row k (bar dated D) feeds the cycles 00Z..20Z of D+1 (expand_daily_positions with close-shifted boundaries).
"""

import sys
from datetime import timedelta
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).parent))
from replay import OUT, load_raw, model_inputs  # noqa: E402

from cli.alpha.a1 import _asset_returns  # noqa: E402
from cli.portfolio import CrossfreqSystemConfig  # noqa: E402
from cli.portfolio.crossfreq_system import (  # noqa: E402
    _B_BASKET_LOOKBACK,
    _B_GATE_WINDOW,
    _dummy_close,
    _ffill_btc,
    _inverse_vol_weight_arrays,
    _rolling_sma,
)

c = CrossfreqSystemConfig()
d, d_ts, h, h_ts = model_inputs(load_raw())
d_ext = {a: list(d[a]) + [_dummy_close(d[a])] for a in c.assets}
d_pf = _ffill_btc(d_ext)
btc = d_pf["BTC"]
n = len(btc) - 1
sma = np.array(_rolling_sma(btc, 200))
a1_on = np.array(btc[:n]) > sma

rets = {a: _asset_returns(d_ext[a]) for a in c.assets}
w, ret_np, _ = _inverse_vol_weight_arrays(rets, _B_BASKET_LOOKBACK)
basket = np.zeros(n)
for a in c.assets:
    basket += np.where(w[a] > 0.0, w[a] * ret_np[a], 0.0)
eq = [1.0]
for r in basket.tolist():
    eq.append(eq[-1] * (1 + r))
bsma = np.array(_rolling_sma(eq, _B_GATE_WINDOW))
b_on = np.array(eq[:n]) > bsma

gates = pl.DataFrame(
    {
        "bar_date": [t.date() for t in d_ts],
        "feeds_cycles_on": [(t + timedelta(days=1)).date() for t in d_ts],
        "btc_close": btc[:n],
        "btc_sma200": sma.tolist(),
        "a1_regime_on": a1_on.tolist(),
        "b_equity_over_sma200": (np.array(eq[:n]) / bsma).tolist(),
        "b_gate_on": b_on.tolist(),
    }
)
gates.write_parquet(OUT.parent / "gates.parquet")

df = pl.read_parquet(OUT).drop(["a1_regime_on", "b_gate_on"], strict=False)
df = df.with_columns(pl.col("cycle_ts").dt.date().alias("_d")).join(
    gates.select(pl.col("feeds_cycles_on").alias("_d"), "a1_regime_on", "b_gate_on"), on="_d", how="left"
).drop("_d")
df.write_parquet(OUT)
df.write_csv(OUT.with_suffix(".csv"))
print(f"joined gates onto {OUT}: rows={df.height}")

live = df.filter(pl.col("basket_complete"))
pl.Config.set_tbl_rows(40)
pl.Config.set_tbl_width_chars(220)
pl.Config.set_tbl_cols(20)
print("\n== since the basket completed (all ten legs priced): per calendar year ==")
print(
    live.group_by(pl.col("cycle_ts").dt.year().alias("year"))
    .agg(
        cycles=pl.len(),
        mean_gross=pl.col("gross").mean(),
        median_gross=pl.col("gross").median(),
        p90_gross=pl.col("gross").quantile(0.9),
        pct_zero=(pl.col("gross") == 0).mean() * 100,
        pct_lt_0p01=(pl.col("gross") < 0.01).mean() * 100,
        pct_a1_regime_on=pl.col("a1_regime_on").mean() * 100,
        pct_b_gate_on=pl.col("b_gate_on").mean() * 100,
        pct_A2_active=(pl.col("sleeve_gross_A2") > 0).mean() * 100,
        mean_turnover=pl.col("turnover").mean(),
    )
    .sort("year")
)

# stretches of the A1 regime (daily) over the whole history
g = gates.filter(pl.col("btc_sma200").is_not_nan())
runs = []
start = g["bar_date"][0]
state = g["a1_regime_on"][0]
for dte, on in zip(g["bar_date"], g["a1_regime_on"]):
    if on != state:
        runs.append((state, start, prev))
        start, state = dte, on
    prev = dte
runs.append((state, start, prev))
off = [(s, e, (e - s).days + 1) for st, s, e in runs if not st]
print(f"\n== A1 regime OFF stretches (BTC/EUR <= SMA200), whole history: {len(off)} stretches ==")
for s, e, days in sorted(off, key=lambda x: -x[2])[:12]:
    print(f"  {s} .. {e}  {days} days")
print(f"  current stretch: {runs[-1][1]} .. {runs[-1][2]} ({'ON' if runs[-1][0] else 'OFF'}, {(runs[-1][2] - runs[-1][1]).days + 1} days)")

# zero-gross streaks since the basket completed
z = live.select("cycle_ts", (pl.col("gross") == 0).alias("z"))
streaks, cur = [], None
for t, isz in zip(z["cycle_ts"], z["z"]):
    if isz and cur is None:
        cur = t
    if not isz and cur is not None:
        streaks.append((cur, prev_t))
        cur = None
    prev_t = t
if cur is not None:
    streaks.append((cur, prev_t))
print(f"\n== zero-gross stretches since the basket completed: {len(streaks)}; longest 10 ==")
for s, e in sorted(streaks, key=lambda x: -(x[1] - x[0]))[:10]:
    print(f"  {s:%Y-%m-%dT%HZ} .. {e:%Y-%m-%dT%HZ}  {(e - s) / timedelta(days=1) + 1 / 6:.1f} days")
gm = df.filter(pl.col("governor_mult") == 1.0)
print(f"\ngovernor multiplier: last cycle at 1.0 = {gm['cycle_ts'][-1] if gm.height else None}; at the last row = {df['governor_mult'][-1]}")
```

### `hist/state.py`

sha256 `15c8f8df8ad1190d2be2032fc701389b578ead0cba8d0d7abdb221f5282ed3f8`, run as `.tmp/gng-wait/hist/state.py`.

```python
"""Print the registered combined system's book for the last cycle a snapshot directory allows, per sleeve, with what
gates each sleeve and how far each gate is from turning on.

Usage: uv run python .tmp/gng-wait/hist/state.py <dir>
  <dir> holds engine-shaped cycle snapshots, `<BASE>-<QUOTE>-<grid>.parquet` (columns ts, close; grid 1440 and 240),
  e.g. <journal>/2026-12-07/snapshots/cycle-12/. The ten /EUR legs are required; /BTC legs are read and ignored.

The book is the engine's own computation (cli/engine/cycle.py:636-678): select_model_inputs per grid ->
build_crossfreq_system_fast -> the forming row -> _expand_to_basket. The gate read-outs recompute the indicators the
builder uses (cli/portfolio/crossfreq_system.py) on the same contracted grids:
  B  (daily): basket equity > its 200-day SMA (_B_GATE_WINDOW, sma_gate), then 10%/yr vol target on 30 days.
  A1 (daily): BTC/EUR close > its 200-day SMA (A1Config.gate_window=200, regime "ensemble") AND per asset
              trend_agreement = mean(sign(20/60/120-day momentum)) > 0; then 12%/yr vol target on 30 days of the A1
              book, then the 7-offset weekly mean (a 7-day trailing mean of the daily A1 positions).
  A2 (4h):    per asset, Donchian held signal per window (band 1.0: +1 once a close is the window's high, -1 once it is
              the window's low, held between); direction = max(mean over the arm's windows, 0); arms (20,50,100)@12%,
              (60,120,240)@10%, (60,120,240)@12%, vol target on 180 4h bars.
Combined = 1/3 each -> caps 20%/10% -> whole-book limits -> x governor multiplier.
"""

import math
import statistics
import sys
from datetime import timedelta
from pathlib import Path

import numpy as np
import polars as pl

from cli.alpha.a1 import _asset_returns
from cli.engine.cycle import _expand_to_basket, select_model_inputs
from cli.portfolio import CrossfreqSystemConfig, build_crossfreq_system_fast
from cli.portfolio.crossfreq_system import (
    _B_BASKET_LOOKBACK,
    _B_GATE_WINDOW,
    _B_MAX_LEVERAGE,
    _B_TARGET_VOL_ANNUAL,
    _B_VOL_LOOKBACK,
    _PPY_DAILY,
    _a1_asset_positions_fast,
    _dummy_close,
    _ffill_btc,
    _inverse_vol_weight_arrays,
    _rolling_sma,
    _trailing_stdevs,
    _vol_target_positions,
)


def read_dir(d: Path):
    grids = {"1440": {}, "240": {}}
    for f in sorted(d.glob("*.parquet")):
        stem = f.stem
        pair_dash, grid = stem.rsplit("-", 1)
        if grid not in grids:
            continue
        base, quote = pair_dash.split("-")
        frame = pl.read_parquet(f)
        grids[grid][f"{base}/{quote}"] = (frame["ts"].to_list(), frame["close"].to_list())
    return grids


def pct(x):
    return f"{100 * x:+.2f}%"


def main(d: Path):
    grids = read_dir(d)
    d_ts, dp = select_model_inputs(grids["1440"])
    h_ts, hp = select_model_inputs(grids["240"])
    cycle_ts = h_ts[-1] + timedelta(hours=4)
    print(f"inputs: {d}")
    print(f"  daily grid {len(d_ts)} stamps {d_ts[0]:%Y-%m-%d} .. {d_ts[-1]:%Y-%m-%d}; 4h grid {len(h_ts)} stamps .. {h_ts[-1]:%Y-%m-%dT%H}")
    want_daily = cycle_ts.replace(hour=0) - timedelta(days=1)
    print(f"  cycle these inputs allow: {cycle_ts:%Y-%m-%dT%HZ} (daily tail {'ok' if d_ts[-1] == want_daily else f'IS {d_ts[-1]}, engine expects {want_daily}'})")

    c = CrossfreqSystemConfig()
    res = build_crossfreq_system_fast(dp, d_ts, hp, h_ts)
    n = res.n_periods
    final = _expand_to_basket({a: s[n] for a, s in res.final_targets.items()})
    gross = sum(abs(v) for v in final.values())
    print(f"\nfinal targets (fraction of NAV): gross={gross:.6f} net={sum(final.values()):+.6f} governor multiplier={res.multipliers[n]}")
    for p, v in final.items():
        if v:
            print(f"  {p:9s} {v:+.6f}")
    if not gross:
        print("  (every leg 0.0)")

    print("\nsleeves at the forming row (each sleeve's own book; the combined book takes 1/3 of each, then caps, limits, governor):")
    for name in ("B", "A1", "A2"):
        book = res.sleeve_positions[name]
        g = sum(abs(book[a][n]) for a in book)
        legs = {a: book[a][n] for a in c.assets if book[a][n]}
        print(f"  {name:2s} gross={g:.6f} -> x1/3 = {g / 3:.6f}  legs={ {a: round(v, 6) for a, v in legs.items()} }")

    # ---- shared extended grids, exactly as the builder forms them ----
    d_ext = {a: list(dp[a]) + [_dummy_close(dp[a])] for a in c.assets}
    h_ext = {a: list(hp[a]) + [_dummy_close(hp[a])] for a in c.assets}
    d_pf = _ffill_btc(d_ext)
    h_pf = _ffill_btc(h_ext)
    last_d = len(d_ts) - 1  # the forming daily row: decided at the close of the last daily bar

    # ---- A1: the regime gate and the per-asset trend vote ----
    btc = [p for p in d_pf["BTC"][: last_d + 1]]
    sma = statistics.mean(btc[last_d - 199 : last_d + 1])
    gate_on = btc[last_d] > sma
    nxt = statistics.mean(btc[last_d - 198 : last_d + 1])  # tomorrow: X > (X + these 199) / 200  <=>  X > mean(these 199)
    print("\nA1 gate 1 -- regime: BTC/EUR daily close > SMA(200) of BTC/EUR daily closes (A1Config.gate_window=200, sma_gate)")
    print(f"  last daily close {d_ts[last_d]:%Y-%m-%d}: BTC {btc[last_d]:.2f} vs SMA200 {sma:.2f} -> {'ON' if gate_on else 'OFF'} "
          f"(close is {pct(btc[last_d] / sma - 1)} vs the SMA)")
    print(f"  next daily close turns it on iff BTC/EUR > {nxt:.2f} (mean of the last 199 closes) = {pct(nxt / btc[last_d] - 1)} from the last close")
    print("A1 gate 2 -- per asset trend_agreement = mean(sign(close/close[-lb] - 1) for lb in 20,60,120 days) > 0, own calendar")
    ap_a1 = _a1_asset_positions_fast(d_pf, c.assets)
    for a in c.assets:
        own = [p for p in d_pf[a][: last_d + 1] if p is not None]
        moms = {lb: own[-1] / own[-1 - lb] - 1 for lb in (20, 60, 120)}
        votes = sum((m > 0) - (m < 0) for m in moms.values())
        need = {lb: own[len(own) - lb] / own[-1] - 1 for lb in (20, 60, 120)}  # tomorrow's reference close per lookback
        print(
            f"  {a:5s} votes={votes:+d} ({'up' if votes > 0 else 'not up'}) "
            + " ".join(f"m{lb}={pct(m)}" for lb, m in moms.items())
            + " | next-bar up-vote needs "
            + " ".join(f"{lb}:{pct(x)}" for lb, x in need.items())
            + f" | A1 daily pos last7={[round(ap_a1[a][k], 4) for k in range(last_d - 6, last_d + 1)]}"
        )
    print("  (A1 position = inverse-vol weight x direction x vol-target leverage; after a flat 30 days the leverage is 0 on the first"
          " on-day and the weekly mean then ramps in over 7 days)")

    # ---- B: the basket's own SMA gate ----
    rets = {a: _asset_returns(d_ext[a]) for a in c.assets}
    w, ret_np, _ = _inverse_vol_weight_arrays(rets, _B_BASKET_LOOKBACK)
    nb = len(rets[c.assets[0]])
    basket = np.zeros(nb)
    for a in c.assets:
        basket += np.where(w[a] > 0.0, w[a] * ret_np[a], 0.0)
    eq = [1.0]
    for r in basket.tolist():
        eq.append(eq[-1] * (1 + r))
    bsma = _rolling_sma(eq, _B_GATE_WINDOW)
    rv = _trailing_stdevs(basket.tolist(), _B_VOL_LOOKBACK)
    vt = _vol_target_positions(np.array(rv), _B_TARGET_VOL_ANNUAL / math.sqrt(_PPY_DAILY), _B_MAX_LEVERAGE)
    k = last_d
    print("\nB gate: inverse-vol basket (30d) equity > SMA(200) of that equity (sma_gate on the basket's own equity curve)")
    print(f"  equity/SMA200 - 1 = {pct(eq[k] / bsma[k] - 1)} -> {'ON' if eq[k] > bsma[k] else 'OFF'}; vol-target leverage {vt[k]:.4f}")
    nxt_b = statistics.mean(eq[k - 198 : k + 1])
    print(f"  next day turns it on iff the basket's next daily return > {pct(nxt_b / eq[k] - 1)}")

    # ---- A2: Donchian held state per asset per window ----
    print("\nA2: Donchian held signal per 4h window (+1 after a close at the window high, -1 after a close at the window low)")
    print("  direction per arm = max(mean of its windows' held signals, 0); next-bar 'high' = max of the previous w-1 closes")
    for a in c.assets:
        own = np.array([p for p in h_pf[a][: n + 1] if p is not None], dtype=float)
        parts, held_by_w = [], {}
        for wdw in (20, 50, 60, 100, 120, 240):
            held = 0.0
            # the held state at the last bar: the last trigger within the series
            lo_hi = [(own[i - wdw + 1 : i + 1].min(), own[i - wdw + 1 : i + 1].max()) for i in range(len(own) - 1, wdw - 2, -1)]
            for back, (lo, hi) in enumerate(lo_hi):
                p_i = own[len(own) - 1 - back]
                cp = 2 * (p_i - lo) / (hi - lo) - 1 if hi > lo else 0.0
                if cp >= 1.0:
                    held = 1.0
                    break
                if cp <= -1.0:
                    held = -1.0
                    break
            held_by_w[wdw] = held
            brk = own[-(wdw - 1) :].max()
            parts.append(f"w{wdw}:{held:+.0f}@hi{pct(brk / own[-1] - 1)}")
        arm1 = max(sum(held_by_w[x] for x in (20, 50, 100)) / 3, 0.0)
        arm2 = max(sum(held_by_w[x] for x in (60, 120, 240)) / 3, 0.0)
        print(f"  {a:5s} dir(20/50/100)={arm1:.2f} dir(60/120/240)={arm2:.2f}  " + "  ".join(parts))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]))
```

### `stats/common.py`

sha256 `359425de82c8876f66f45f5e213c7b49457dd44c6d33b01718c8d24099e7d194`, run as `.tmp/gng-wait/stats/common.py`.

```python
"""Shared loaders for the gng-wait stats: the replay series, the ten EUR legs' cycle closes, the venue floors."""

from __future__ import annotations

import json
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[3]
HIST = ROOT / ".tmp/gng-wait/hist"
STATS = ROOT / ".tmp/gng-wait/stats"
REFDATA = ROOT / "data/snapshots/kraken-refdata-20261207T132621Z.json"
BASKET_COMPLETE = "2021-12-21T16:00:00Z"
NAVS = (1000.0, 2500.0, 5000.0, 10000.0)
# The ten legs `_draft_table` drafts (cli/engine/executor.py); ETH/BTC and SOL/BTC are never drafted.
EUR_LEGS = ("ADA/EUR", "AVAX/EUR", "BTC/EUR", "DOGE/EUR", "DOT/EUR", "ETH/EUR", "LINK/EUR", "LTC/EUR", "SOL/EUR", "XRP/EUR")


def col(symbol: str) -> str:
    return "w_" + symbol.replace("/", "_")


def load_floors() -> dict[str, dict]:
    doc = json.loads(REFDATA.read_text())
    out = {}
    for entry in doc["universe"]:
        out[entry["symbol"]] = {
            "ordermin": float(entry["ordermin"]),
            "costmin": float(entry["costmin"]),
            "pair_key": entry["pair_key"],
            "status": entry["status"],
        }
    raw = doc["raw"]["assetpairs"]
    for symbol, f in out.items():
        lot_decimals = raw[f["pair_key"]]["lot_decimals"]
        f["lot_step"] = 10.0 ** -lot_decimals
    return out, doc["fetched_at"], doc["raw_sha256"]


def load_replay(all_rows: bool = False) -> pl.DataFrame:
    df = pl.read_parquet(HIST / "targets.parquet")
    if not all_rows:
        df = df.filter(pl.col("basket_complete"))
    return df.sort("cycle_ts")


def load_closes(df: pl.DataFrame) -> pl.DataFrame:
    """Each EUR leg's close at the cycle: the 4h bar opening at cycle_ts - 4h (the forming row's close, `cycle.py`'s
    `model_closes`), asof-backward on that leg's own calendar."""
    keys = df.select("cycle_ts").with_columns((pl.col("cycle_ts") - pl.duration(hours=4)).alias("bar_ts")).sort("bar_ts")
    for symbol in EUR_LEGS:
        base, quote = symbol.split("/")
        bars = (
            pl.read_parquet(HIST / "store" / base / quote / "240.parquet")
            .select(pl.col("ts").alias("bar_ts"), pl.col("close").alias("c_" + base))
            .sort("bar_ts")
        )
        keys = keys.join_asof(bars, on="bar_ts", strategy="backward")
    return keys.drop("bar_ts")


def iso_week_key(ts_col: str = "cycle_ts") -> list[pl.Expr]:
    return [pl.col(ts_col).dt.iso_year().alias("iso_year"), pl.col(ts_col).dt.week().alias("iso_week")]
```

### `stats/sim.py`

sha256 `a8681e6acbbf253a9e05589b7356804549a34c57c42c006cb63057cf3286109f`, run as `.tmp/gng-wait/stats/sim.py`.

```python
"""Placeability per cycle over the replay, at each NAV, under two order models and two floor models.

Models
  delta  -- the task's literal one: the held book equals the previous cycle's target, a leg places iff
            its target change clears the floor (buy: max(1.05 x ordermin x price, 0.50 EUR); sell: max(ordermin x price, costmin)).
  accum  -- the engine's live rung-3 rule: `cli.engine.draftplan.decide_leg` (delta = NAV x max(w, 0) - held x price),
            called as `_draft_table` calls it, held in base units moving only on a placed leg (fills at the cycle close).
Floors
  eur    -- today's floors held fixed in EUR (today's ordermin x the replay's last close), so ordermin in base units
            moves inversely with price, as Kraken re-bases it (snapshots: 2026-10 re-based BTC/ETH/LINK/LTC/SOL/XRP).
  base   -- today's ordermin held fixed in base units, priced at each cycle's close (the literal reading).
"""

from __future__ import annotations

import sys
from decimal import Decimal
import math

import polars as pl

from cli.engine.draftplan import BUY_ORDERMIN_HEADROOM, MIN_BUY_EUR, Constraints, decide_leg
from common import EUR_LEGS, NAVS, STATS, col, load_closes, load_floors, load_replay

ALL_ROWS = "--all-rows" in sys.argv
floors, _, _ = load_floors()
df = load_replay(all_rows=ALL_ROWS)
closes = load_closes(df)
df = df.join(closes, on="cycle_ts", how="left")
ref = df.filter(pl.col("cycle_ts") == df["cycle_ts"].max())
ref_price = {s: float(ref["c_" + s.split("/")[0]][0]) for s in EUR_LEGS}

ts = df["cycle_ts"].to_list()
refuse = df["engine_would_refuse"].to_list()
W = {s: [max(x, 0.0) for x in df[col(s)].fill_null(0.0).to_list()] for s in EUR_LEGS}
P = {s: df["c_" + s.split("/")[0]].to_list() for s in EUR_LEGS}


def floor_step(value: float, step: float) -> float:
    return float(math.floor(Decimal(str(value)) / Decimal(str(step))) * Decimal(str(step)))


def ordermin_at(symbol: str, price: float, floor_model: str) -> float:
    om = floors[symbol]["ordermin"]
    return om if floor_model == "base" else om * ref_price[symbol] / price


out = []
for floor_model in ("eur", "base"):
    for nav in NAVS:
        held = dict.fromkeys(EUR_LEGS, 0.0)
        for i, t in enumerate(ts):
            n_buy_d = n_sell_d = 0
            eur_d = 0.0
            n_buy_a = n_sell_a = 0
            eur_a = 0.0
            for s in EUR_LEGS:
                price = P[s][i]
                if price is None:
                    continue
                om = ordermin_at(s, price, floor_model)
                costmin = floors[s]["costmin"]
                # delta model
                if i > 0:
                    dw = W[s][i] - W[s][i - 1]
                    d_eur = dw * nav
                    if dw > 0 and d_eur >= max(BUY_ORDERMIN_HEADROOM * om * price, MIN_BUY_EUR):
                        n_buy_d += 1
                        eur_d += d_eur
                    elif dw < 0 and -d_eur / price >= om and -d_eur >= costmin:
                        n_sell_d += 1
                        eur_d += -d_eur
                # accum model: the engine drafts nothing at a refused cycle
                if refuse[i]:
                    continue
                leg = decide_leg(
                    s,
                    weight=W[s][i],
                    price=price,
                    constraints=Constraints(ordermin=om, lot_step=floors[s]["lot_step"]),
                    kraken_held=held[s],
                    engine_held=None,
                    venue_b=0.0,
                    eur_per_weight=nav,
                )
                if leg.outcome != "placed":
                    continue
                if leg.side == "buy":
                    qty = floor_step(leg.notional_eur / price, floors[s]["lot_step"])
                    # size_order's post-floor checks at the close
                    if qty < om or qty * price < costmin:
                        continue
                    held[s] += qty
                    n_buy_a += 1
                    eur_a += leg.notional_eur
                else:
                    if leg.qty * price < costmin:
                        continue
                    held[s] -= leg.qty
                    n_sell_a += 1
                    eur_a += leg.qty * price
            out.append(
                {
                    "cycle_ts": t,
                    "floor": floor_model,
                    "nav": nav,
                    "delta_buys": n_buy_d,
                    "delta_sells": n_sell_d,
                    "delta_eur": eur_d,
                    "accum_buys": n_buy_a,
                    "accum_sells": n_sell_a,
                    "accum_eur": eur_a,
                    "accum_held_eur": sum(held[s] * P[s][i] for s in EUR_LEGS if P[s][i] is not None),
                }
            )
        print(f"done floor={floor_model} nav={nav:g}", flush=True)

res = pl.DataFrame(out)
name = "placements-all.parquet" if ALL_ROWS else "placements.parquet"
res.write_parquet(STATS / name)
print(f"wrote {STATS / name}: {res.height} rows")
print(
    res.group_by("floor", "nav")
    .agg(
        pl.len().alias("cycles"),
        (pl.col("delta_buys") + pl.col("delta_sells") > 0).sum().alias("delta_cycles_placing"),
        (pl.col("accum_buys") + pl.col("accum_sells") > 0).sum().alias("accum_cycles_placing"),
    )
    .sort("floor", "nav")
)
```

### `stats/dist.py`

sha256 `98b28e6765d3d0606f86c8a8c85faba8b02a901aaf8fe0c289ecb82aa842e10a`, run as `.tmp/gng-wait/stats/dist.py`.

```python
"""Section 2: gross distribution, flat / low-gross spell lengths, per-ISO-week placeable-cycle counts."""

from __future__ import annotations

from datetime import timedelta

import polars as pl

from common import NAVS, STATS, load_replay

pl.Config.set_tbl_rows(60)
pl.Config.set_tbl_cols(20)
pl.Config.set_tbl_width_chars(220)

df = load_replay()
print(f"rows {df.height}: {df['cycle_ts'].min()} .. {df['cycle_ts'].max()} (basket_complete only)")
g = df["gross"]
qs = [0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95, 0.99]
print("gross quantiles: " + "  ".join(f"p{int(q * 100)}={g.quantile(q, 'nearest'):.4f}" for q in qs) + f"  max={g.max():.4f}  mean={g.mean():.4f}")
n = df.height
for label, cond in [
    ("== 0", g == 0),
    ("< 1%", g < 0.01),
    ("< 1.5%", g < 0.015),
    ("< 5%", g < 0.05),
    ("< 10%", g < 0.10),
    ("< 25%", g < 0.25),
    (">= 50%", g >= 0.50),
]:
    print(f"  share of cycles with gross {label:7}: {cond.sum() / n * 100:5.1f}%  ({cond.sum()} of {n})")


def spells(mask: list[bool], ts: list) -> list[tuple]:
    out, start = [], None
    for i, m in enumerate(mask):
        if m and start is None:
            start = i
        if not m and start is not None:
            out.append((ts[start], ts[i], False))
            start = None
    if start is not None:
        out.append((ts[start], ts[-1] + timedelta(hours=4), True))
    return out


def summarize(name: str, sp: list[tuple]) -> None:
    days = pl.Series([(e - s).total_seconds() / 86400 for s, e, _ in sp])
    closed = pl.Series([(e - s).total_seconds() / 86400 for s, e, c in sp if not c])
    print(
        f"\nspells of gross {name}: {len(sp)} spells; days median {days.quantile(0.5, 'nearest'):.1f}  p75 {days.quantile(0.75, 'nearest'):.1f}  "
        f"p90 {days.quantile(0.90, 'nearest'):.1f}  max {days.max():.1f}  (closed only: n={len(closed)}, median {closed.quantile(0.5, 'nearest'):.1f}, "
        f"p90 {closed.quantile(0.9, 'nearest'):.1f}, max {closed.max():.1f})"
    )
    for k in (7, 14, 26, 42, 56):
        print(f"  spells >= {k:2} days: {int((days >= k).sum())}")
    top = sorted(sp, key=lambda x: x[1] - x[0], reverse=True)[:8]
    for s, e, c in top:
        print(f"  {s:%Y-%m-%dT%HZ} .. {e:%Y-%m-%dT%HZ}  {(e - s).total_seconds() / 86400:6.1f} d{'  (open at the replay end)' if c else ''}")


ts = df["cycle_ts"].to_list()
summarize("== 0", spells((g == 0).to_list(), ts))
summarize("< 1.5%", spells((g < 0.015).to_list(), ts))

# Per ISO week, complete weeks only: Monday 2021-12-27 .. Sunday 2026-11-29.
pc = pl.read_parquet(STATS / "placements.parquet")
pc = pc.join(df.select("cycle_ts", "gross"), on="cycle_ts")
pc = pc.with_columns(
    pl.col("cycle_ts").dt.truncate("1w").alias("week"),
    (pl.col("delta_buys") + pl.col("delta_sells") > 0).alias("delta_placed"),
    (pl.col("accum_buys") + pl.col("accum_sells") > 0).alias("accum_placed"),
)
first_week, last_week = pl.datetime(2021, 12, 27, time_zone="UTC"), pl.datetime(2026, 11, 23, time_zone="UTC")
pc = pc.filter((pl.col("week") >= first_week) & (pl.col("week") <= last_week))
wk = pc.group_by("floor", "nav", "week").agg(
    pl.len().alias("cycles"),
    pl.col("delta_placed").sum().alias("delta_n"),
    pl.col("accum_placed").sum().alias("accum_n"),
    (pl.col("gross") > 0).sum().alias("active_n"),
    pl.col("accum_eur").sum().alias("accum_eur"),
)
wk.write_parquet(STATS / "weeks.parquet")
print(f"\ncomplete ISO weeks: {wk.filter((pl.col('floor') == 'eur') & (pl.col('nav') == 1000))['week'].n_unique()} (2021-W52 .. 2026-W48); cycles per week min {wk['cycles'].min()} max {wk['cycles'].max()}")
active = wk.filter((pl.col("floor") == "eur") & (pl.col("nav") == 1000))
print(f"weeks with zero active cycles (gross > 0 nowhere in the week): {(active['active_n'] == 0).sum()} of {active.height} = {(active['active_n'] == 0).mean() * 100:.1f}%")


def wsummary(model: str) -> pl.DataFrame:
    c = f"{model}_n"
    return (
        wk.group_by("floor", "nav")
        .agg(
            pl.len().alias("weeks"),
            (pl.col(c) == 0).mean().mul(100).round(1).alias("pct_weeks_zero"),
            pl.col(c).quantile(0.25, "nearest").alias("p25"),
            pl.col(c).median().alias("median"),
            pl.col(c).quantile(0.75, "nearest").alias("p75"),
            pl.col(c).quantile(0.90, "nearest").alias("p90"),
            pl.col(c).mean().round(2).alias("mean"),
        )
        .sort("floor", "nav", descending=[True, False])
    )


print("\nper ISO week, cycles with >= 1 placeable leg -- model 'delta' (held = the previous target):")
print(wsummary("delta"))
print("\nper ISO week, cycles with >= 1 placed leg -- model 'accum' (the engine's decide_leg on a held book):")
print(wsummary("accum"))

print("\nshare of complete weeks with zero placeable cycles, by year (floor eur):")
by_year = (
    wk.filter(pl.col("floor") == "eur")
    .with_columns(pl.col("week").dt.year().alias("year"))
    .group_by("year", "nav")
    .agg(
        pl.len().alias("weeks"),
        (pl.col("delta_n") == 0).mean().mul(100).round(0).alias("delta_zero%"),
        (pl.col("accum_n") == 0).mean().mul(100).round(0).alias("accum_zero%"),
        (pl.col("active_n") == 0).mean().mul(100).round(0).alias("no_active%"),
    )
    .sort("year", "nav")
)
print(by_year)

print("\ncomplete weeks that hold >= 1 active cycle (a week the report can decide) yet no placeable cycle:")
print(
    wk.group_by("floor", "nav")
    .agg(
        pl.len().alias("weeks"),
        ((pl.col("active_n") > 0) & (pl.col("accum_n") == 0)).sum().alias("active_no_accum"),
        ((pl.col("active_n") > 0) & (pl.col("delta_n") == 0)).sum().alias("active_no_delta"),
    )
    .sort("floor", "nav", descending=[True, False])
)

# Now's flat spell is >= 4 days old (0 since 2026-12-03T08Z): the remaining length of the past flat spells that reached 4 days.
zs = [(s, e) for s, e, c in spells((g == 0).to_list(), ts) if not c]
rem = sorted((e - s).total_seconds() / 86400 - 4 for s, e in zs if (e - s).total_seconds() / 86400 >= 4)
print(f"\nflat (gross == 0) spells that reached 4 days: {len(rem)} of {len(zs)}; remaining days after day 4: "
      + ", ".join(f"{r:.1f}" for r in rem))
```

### `stats/floors.py`

sha256 `b532cf41642574f682f7552176fafd8ca70e6eef6682579fc2a14143dda10ead`, run as `.tmp/gng-wait/stats/floors.py`.

```python
"""Section 1: the smallest |delta weight| of a leg that places, per pair, at each NAV."""

from __future__ import annotations

import polars as pl

from cli.engine.draftplan import BUY_ORDERMIN_HEADROOM, MIN_BUY_EUR
from cli.engine.instruments import COSTMIN
from common import EUR_LEGS, NAVS, load_closes, load_floors, load_replay

floors, fetched_at, sha = load_floors()
print(f"refdata: fetched_at {fetched_at} raw_sha256 {sha[:16]}")
print(f"engine constants: BUY_ORDERMIN_HEADROOM={BUY_ORDERMIN_HEADROOM} MIN_BUY_EUR={MIN_BUY_EUR} (cli/engine/draftplan.py)")
print("engine COSTMIN (cli/engine/instruments.py) vs refdata costmin:")
for symbol, (value, quote) in COSTMIN.items():
    print(f"  {symbol:9} engine {value:g} {quote}  refdata {floors[symbol]['costmin']:g}  ordermin {floors[symbol]['ordermin']:g}  lot_step {floors[symbol]['lot_step']:g}  {floors[symbol]['status']}")

df = load_replay()
closes = load_closes(df)
last = closes.tail(1)
print(f"\nprice: the replay's last cycle close, cycle {last['cycle_ts'][0]} (bar 4h earlier)")
# The coordinator's read of the 2026-12-07 12Z cycle record's closes, for comparison only.
facts = {"BTC": 43806.5, "ETH": 1361.35, "SOL": 57.26, "ADA": 0.120436, "AVAX": 5.267, "DOGE": 0.0458986, "DOT": 0.4806,
         "LINK": 7.00157, "LTC": 32.42, "XRP": 0.73564}

hdr = f"{'pair':9} {'ordermin':>9} {'close':>11} {'sell EUR':>9} {'buy EUR':>8} | " + " | ".join(
    f"NAV {int(n):>6}: buy  sell" for n in NAVS)
print(hdr)
print("-" * len(hdr))
rows = []
for symbol in EUR_LEGS:
    base = symbol.split("/")[0]
    f = floors[symbol]
    price = float(last["c_" + base][0])
    sell_eur = max(f["ordermin"] * price, f["costmin"])
    buy_eur = max(BUY_ORDERMIN_HEADROOM * f["ordermin"] * price, MIN_BUY_EUR)
    cells = " | ".join(f"{'':>6}  {buy_eur / n * 100:5.3f}% {sell_eur / n * 100:5.3f}%" for n in NAVS)
    print(f"{symbol:9} {f['ordermin']:>9g} {price:>11.6g} {sell_eur:>9.3f} {buy_eur:>8.3f} | {cells}")
    rows.append((symbol, base, price, sell_eur, buy_eur))

print("\nsame, priced at the coordinator's 2026-12-07 12Z closes (buy floor EUR / weight at NAV 1,000):")
for symbol in EUR_LEGS:
    base = symbol.split("/")[0]
    f = floors[symbol]
    buy_eur = max(BUY_ORDERMIN_HEADROOM * f["ordermin"] * facts[base], MIN_BUY_EUR)
    sell_eur = max(f["ordermin"] * facts[base], f["costmin"])
    print(f"  {symbol:9} close {facts[base]:>10g}  buy {buy_eur:6.3f} EUR = {buy_eur / 10:5.3f}%  sell {sell_eur:6.3f} EUR = {sell_eur / 10:5.3f}%")

print("\nbuy floor as a weight at NAV 1,000 over the replay since 2021-12-21T16Z (today's ordermin x each cycle's close):")
for symbol in EUR_LEGS:
    base = symbol.split("/")[0]
    f = floors[symbol]
    s = closes.select((pl.max_horizontal(BUY_ORDERMIN_HEADROOM * f["ordermin"] * pl.col("c_" + base), pl.lit(MIN_BUY_EUR)) / 1000.0 * 100).alias("p"))["p"]
    print(f"  {symbol:9} min {s.min():5.3f}%  median {s.median():5.3f}%  max {s.max():5.3f}%")

print("\nETH/BTC and SOL/BTC: never drafted (`_draft_table` drafts the ten EUR legs) and 0 in every replay row.")
```

### `stats/a2only.py`

sha256 `14a270113747f9a8cb2fa7e7c1184c37e2edad4c9645e3e8bcb461903da095d1`, run as `.tmp/gng-wait/stats/a2only.py`.

```python
"""Can the book place at all in the composition it now runs? Cycles where A2 is the only active sleeve (A1 and B flat,
as at every rung-3 cycle since 2026-11-17): the largest leg against each leg's own buy floor, EUR-fixed at the replay's
last close, per NAV and governor level."""

from __future__ import annotations

import polars as pl

from cli.engine.draftplan import BUY_ORDERMIN_HEADROOM, MIN_BUY_EUR
from common import EUR_LEGS, NAVS, col, load_closes, load_floors, load_replay

floors, _, _ = load_floors()
df = load_replay()
closes = load_closes(df)
ref = closes.tail(1)
buy_eur = {s: max(BUY_ORDERMIN_HEADROOM * floors[s]["ordermin"] * float(ref["c_" + s.split("/")[0]][0]), MIN_BUY_EUR) for s in EUR_LEGS}
legs = [col(s) for s in EUR_LEGS]
df = df.with_columns(pl.max_horizontal(legs).alias("max_w"))
comp = (
    pl.when((pl.col("sleeve_gross_A1") > 0) | (pl.col("sleeve_gross_B") > 0))
    .then(pl.lit("A1 or B active"))
    .when(pl.col("sleeve_gross_A2") > 0)
    .then(pl.lit("A2 only"))
    .otherwise(pl.lit("flat"))
)
df = df.with_columns(comp.alias("comp"))
for nav in NAVS:
    df = df.with_columns(pl.any_horizontal([pl.col(col(s)) * nav >= buy_eur[s] for s in EUR_LEGS]).alias(f"leg_clears_{int(nav)}"))

print("composition share of cycles since 2021-12-21T16Z:")
print(df.group_by("comp").len().with_columns((pl.col("len") / df.height * 100).round(1).alias("pct")).sort("comp"))
a2 = df.filter(pl.col("comp") == "A2 only")
print(f"\nA2-only cycles: {a2.height}; largest leg quantiles: "
      + "  ".join(f"p{int(q * 100)}={a2['max_w'].quantile(q, 'nearest') * 100:.3f}%" for q in (0.1, 0.25, 0.5, 0.75, 0.9, 0.99)))
agg = [pl.len().alias("cycles"), (pl.col("max_w").median() * 100).round(3).alias("median_max_leg_%")]
agg += [(pl.col(f"leg_clears_{int(n)}").mean() * 100).round(1).alias(f"any_leg_clears_{int(n)}_%") for n in NAVS]
print("\nshare of cycles where at least one leg's whole target clears that leg's buy floor (an entry from a flat book can place):")
print(df.group_by("comp", "governor_mult").agg(agg).sort("comp", "governor_mult"))
print(df.group_by("comp").agg(agg).sort("comp"))

r3 = df.filter(pl.col("cycle_ts") >= pl.datetime(2026, 11, 18, time_zone="UTC"))
print(f"\nsince 2026-11-18T00Z in the replay ({r3.height} cycles, composition {sorted(set(r3['comp']))}): largest leg {r3['max_w'].max() * 100:.3f}%; "
      + "  ".join(f"cycles a leg clears at {int(n)}: {r3[f'leg_clears_{int(n)}'].sum()}" for n in NAVS))
print("buy floors used (EUR): " + "  ".join(f"{s.split('/')[0]} {v:.2f}" for s, v in buy_eur.items()))
```

### `stats/analogs.py`

sha256 `fa61080cc981a622f763781209b1da86aef633e7c1b6f3ae196b9e4bb3c2430a`, run as `.tmp/gng-wait/stats/analogs.py`.

```python
"""Sections 3-5: what waiting bought after past moments like now, against every week start, and W47-W49's rank.

Analog moment: a Monday 00Z cycle m at which the book's gross has been <= 1.5% at every cycle for >= THRESH days
(the run's first cycle to m), as now: 2026-12-07 is a Monday and gross has been <= 1.4% since 2026-11-11T00Z.
Week 1 is the ISO week starting at m (now: 2026-W50), week k the k-th from m. Waits:
  (a) days from m to the first cycle with gross > 5%, 10%, 25%;
  (b) the first week holding >= 1 placeable cycle, at NAV 1,000 and 2,500;
  (c) the first run of 3 consecutive weeks each holding >= 1 active cycle (gross > 0 == some sleeve gross > 0,
      tracking.py's not-flat), reported as the week index of the run's third week (the read is possible at its end);
  (d) as (c) with >= 1 placeable cycle at NAV 1,000 in each week.
Placeable: model accum (the engine's decide_leg on a held book) on the EUR-fixed floors is primary; model delta
(held = previous target) and the base-unit floors are shown beside it.
"""

from __future__ import annotations

import math
import sys
from datetime import timedelta

import polars as pl

from common import STATS, load_replay

FULL = "--all-rows" in sys.argv
LOW = 0.015

df = load_replay(all_rows=FULL)
pc = pl.read_parquet(STATS / ("placements-all.parquet" if FULL else "placements.parquet"))
pc = pc.with_columns(
    (pl.col("delta_buys") + pl.col("delta_sells") > 0).alias("delta"),
    (pl.col("accum_buys") + pl.col("accum_sells") > 0).alias("accum"),
)
ts = df["cycle_ts"].to_list()
gross = df["gross"].to_list()
data_end = ts[-1]  # the forming row of data through 2026-11-29
placeable: dict[tuple[str, str, float], set] = {}
for (fl, nav), part in pc.group_by("floor", "nav"):
    for model in ("accum", "delta"):
        placeable[(model, fl, nav)] = set(part.filter(pl.col(model))["cycle_ts"].to_list())

# Weekly table: Monday -> active cycle count, placeable cycle count per (model, floor, nav).
weeks: dict = {}
for t, g in zip(ts, gross):
    m = (t - timedelta(days=t.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    w = weeks.setdefault(m, {"active": 0, "cycles": 0})
    w["cycles"] += 1
    w["active"] += g > 0
for key, cyc in placeable.items():
    for t in cyc:
        m = (t - timedelta(days=t.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
        weeks[m][key] = weeks[m].get(key, 0) + 1
for nav in (1000.0, 2500.0):
    part = pc.filter((pl.col("floor") == "eur") & (pl.col("nav") == nav))
    for t, nlegs, eur in zip(part["cycle_ts"].to_list(), (part["accum_buys"] + part["accum_sells"]).to_list(), part["accum_eur"].to_list()):
        m = (t - timedelta(days=t.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
        weeks[m][("legs", nav)] = weeks[m].get(("legs", nav), 0) + nlegs
        weeks[m][("eur", nav)] = weeks[m].get(("eur", nav), 0.0) + eur
mondays = sorted(weeks)
last_complete = max(m for m in mondays if m + timedelta(days=7) <= data_end)
complete = [m for m in mondays if m <= last_complete and m >= mondays[1]]
idx = {t: i for i, t in enumerate(ts)}

# The run of gross <= LOW (and of gross == 0) ending at each cycle: its first cycle.
run_start, zero_start = [], []
start = zstart = None
for t, g in zip(ts, gross):
    start = (t if start is None else start) if g <= LOW else None
    zstart = (t if zstart is None else zstart) if g == 0 else None
    run_start.append(start)
    zero_start.append(zstart)


def week_flags(m0, pred) -> list[bool]:
    return [pred(weeks[m]) for m in complete if m >= m0]


def first_week(flags: list[bool]):
    for k, f in enumerate(flags, start=1):
        if f:
            return k
    return None


def first_run3(flags: list[bool], consecutive: bool = True):
    seen = 0
    for k, f in enumerate(flags, start=1):
        if consecutive:
            seen = seen + 1 if f else 0
        else:
            seen += f
        if seen >= 3:
            return k
    return None


def measures(m0) -> dict:
    i0 = idx[m0]
    out = {"m": m0, "follow_weeks": len([m for m in complete if m >= m0])}
    for x in (0.05, 0.10, 0.25):
        hit = next((t for t, g in zip(ts[i0:], gross[i0:]) if g > x), None)
        out[f"a_{x}"] = None if hit is None else (hit - m0).total_seconds() / 86400
        out[f"a_{x}_follow"] = (data_end - m0).total_seconds() / 86400
    for model, fl in (("accum", "eur"), ("delta", "eur"), ("accum", "base")):
        for nav in (1000.0, 2500.0):
            key = (model, fl, nav)
            flags = week_flags(m0, lambda w, key=key: w.get(key, 0) > 0)
            out[f"b_{model}_{fl}_{int(nav)}"] = first_week(flags)
            hit = min((t for t in placeable[key] if t >= m0), default=None)
            out[f"bdays_{model}_{fl}_{int(nav)}"] = None if hit is None else (hit - m0).total_seconds() / 86400
            out[f"d_{model}_{fl}_{int(nav)}"] = first_run3(flags)
    for nav in (1000.0, 2500.0):
        for span_w in (1, 2, 4):
            ws = [m for m in complete if m >= m0][:span_w]
            full = len(ws) == span_w
            out[f"legs{span_w}_{int(nav)}"] = sum(weeks[m].get(("legs", nav), 0) for m in ws) if full else None
            out[f"eur{span_w}_{int(nav)}"] = sum(weeks[m].get(("eur", nav), 0.0) for m in ws) if full else None
    out["active_no_place_1000"] = [weeks[m]["active"] > 0 and weeks[m].get(("accum", "eur", 1000.0), 0) == 0 for m in complete if m >= m0][:4]
    act = week_flags(m0, lambda w: w["active"] > 0)
    out["c"] = first_run3(act)
    out["c_any3"] = first_run3(act, consecutive=False)
    out["w1_active"] = act[0] if act else None
    out["w12_active"] = (act[0] and act[1]) if len(act) >= 2 else None
    return out


def q(values: list[float], p: float) -> float:
    s = sorted(values)
    return s[math.ceil(p * len(s)) - 1]


def dist(rows: list[dict], key: str, follow_key: str | None = None, unit: str = "wk") -> str:
    obs = [r[key] for r in rows if r[key] is not None]
    cens = [r for r in rows if r[key] is None]
    if not obs:
        return f"n={len(rows)} observed 0, censored {len(cens)}"
    s = f"n={len(rows)} obs={len(obs)} median {q(obs, 0.5):.1f} p75 {q(obs, 0.75):.1f} p90 {q(obs, 0.9):.1f} max {max(obs):.1f} {unit}"
    if cens:
        fk = follow_key or "follow_weeks"
        s += f"; censored {len(cens)} (follow-up {', '.join(f'{r[fk]:.0f}' for r in cens)} {unit})"
    return s


def p_within(rows: list[dict], key: str, ks=(1, 2, 4, 8)) -> str:
    parts = []
    for k in ks:
        known = [r for r in rows if (r[key] is not None and r[key] <= k) or r["follow_weeks"] >= k]
        hit = [r for r in known if r[key] is not None and r[key] <= k]
        parts.append(f"<= {k} wk: {len(hit)}/{len(known)}" + (f" = {len(hit) / len(known) * 100:.0f}%" if known else ""))
    return "  ".join(parts)


def report(rows: list[dict], label: str, verbose: bool) -> None:
    print(f"\n=== {label}: {len(rows)} start(s) ===")
    if not rows:
        return
    if verbose:
        for r in rows:
            i0 = idx[r["m"]]
            rs = run_start[i0]
            run = f"low run since {rs:%Y-%m-%dT%HZ} ({(r['m'] - rs).total_seconds() / 86400:.1f} d)" if rs else ""
            a1 = df["a1_regime_on"][i0]
            b = df["b_gate_on"][i0]
            print(
                f"  {r['m']:%Y-%m-%d} {run} A1 regime {'on' if a1 else 'off'} B gate {'on' if b else 'off'} governor {df['governor_mult'][i0]} | "
                f"gross>5% {r['a_0.05']} d, >10% {r['a_0.1']} d, >25% {r['a_0.25']} d | "
                f"b accum/eur 1k wk {r['b_accum_eur_1000']} ({r['bdays_accum_eur_1000']} d) 2.5k wk {r['b_accum_eur_2500']} | "
                f"b delta/eur 1k wk {r['b_delta_eur_1000']} 2.5k wk {r['b_delta_eur_2500']} | c wk {r['c']} (any-3 {r['c_any3']}) | "
                f"d accum/eur 1k wk {r['d_accum_eur_1000']} delta/eur 1k wk {r['d_delta_eur_1000']} | w1 active {r['w1_active']} w1+w2 active {r['w12_active']}"
            )
    for x in (0.05, 0.10, 0.25):
        print(f"  (a) days to gross > {x:.0%}: {dist(rows, f'a_{x}', f'a_{x}_follow', 'd')}")
    for model, fl in (("accum", "eur"), ("delta", "eur"), ("accum", "base")):
        for nav in (1000, 2500):
            k = f"b_{model}_{fl}_{nav}"
            print(f"  (b) [{model}/{fl}] NAV {nav:>5}: first week with a placeable cycle: {dist(rows, k)}")
            print(f"        P(within): {p_within(rows, k)}")
            print(f"        days to the first placeable cycle: {dist(rows, f'bdays_{model}_{fl}_{nav}', 'follow_weeks', 'd')}")
    print(f"  (c) third week of the first 3-consecutive-active-week run: {dist(rows, 'c')}")
    print(f"      P(within): {p_within(rows, 'c', (3, 4, 6, 8, 12))}")
    print(f"  (c') third active week, not necessarily consecutive: {dist(rows, 'c_any3')}")
    w1 = [r["w1_active"] for r in rows if r["w1_active"] is not None]
    w12 = [r["w12_active"] for r in rows if r["w12_active"] is not None]
    print(f"      week 1 holds an active cycle: {sum(w1)}/{len(w1)}; weeks 1 and 2 both do: {sum(w12)}/{len(w12)}")
    for nav in (1000, 2500):
        for span_w in (1, 2, 4):
            legs = [r[f"legs{span_w}_{nav}"] for r in rows if r[f"legs{span_w}_{nav}"] is not None]
            eur = [r[f"eur{span_w}_{nav}"] for r in rows if r[f"eur{span_w}_{nav}"] is not None]
            if legs:
                print(f"  yield [accum/eur] NAV {nav:>5}, weeks 1..{span_w}: placed legs median {q(legs, 0.5)} (min {min(legs)}, max {max(legs)}, zero in {sum(1 for x in legs if x == 0)}/{len(legs)}); "
                      f"EUR placed median {q(eur, 0.5):.1f} (min {min(eur):.1f}, max {max(eur):.1f})")
    anp = [x for r in rows for x in r["active_no_place_1000"]]
    print(f"  weeks 1..4 that are active (a decided-week candidate) yet place nothing at NAV 1,000: {sum(anp)}/{len(anp)}")
    for model, fl in (("accum", "eur"), ("delta", "eur"), ("accum", "base")):
        k = f"d_{model}_{fl}_1000"
        print(f"  (d) [{model}/{fl}] NAV 1000: third week of the first 3-consecutive-placeable-week run: {dist(rows, k)}")
        print(f"        P(within): {p_within(rows, k, (3, 4, 6, 8, 12))}")


def analog_mondays(thresh_days: float, first_per_spell: bool, zero_days: float = 0.0) -> list:
    out, seen = [], set()
    for m in mondays:
        if m not in idx or m > last_complete:
            continue
        i = idx[m]
        rs = run_start[i]
        if rs is None or (m - rs).total_seconds() / 86400 < thresh_days:
            continue
        if zero_days and (zero_start[i] is None or (m - zero_start[i]).total_seconds() / 86400 < zero_days):
            continue
        if first_per_spell and rs in seen:
            continue
        seen.add(rs)
        out.append(m)
    return out


span = f"{ts[0]:%Y-%m-%d} .. {data_end:%Y-%m-%dT%HZ}"
print(f"sample: {'ALL replay rows (pre-2021-12-21 rows are NOT engine-reproducible)' if FULL else 'basket_complete rows'} {span}; "
      f"complete weeks {len(complete)} ({complete[0]:%Y-%m-%d} .. {complete[-1]:%Y-%m-%d})")

for thresh, first, label in (
    (26, True, "ANALOGS: gross <= 1.5% for >= 26 days at a Monday, first Monday per spell"),
    (26, False, "ANALOGS: gross <= 1.5% for >= 26 days, every qualifying Monday (overlapping)"),
    (14, True, "RELAXED: gross <= 1.5% for >= 14 days, first Monday per spell"),
):
    starts = analog_mondays(thresh, first)
    report([measures(m) for m in starts], label, verbose=True)

# Now's sharper state: gross exactly 0 for >= 4 days at the Monday (0 since 2026-12-03T08Z), with and without the 26-day run.
for thresh, label in (
    (26, "STRICT: gross <= 1.5% for >= 26 days AND gross == 0 for >= 4 days at a Monday, first Monday per spell"),
    (0, "ZERO4: gross == 0 for >= 4 days at a Monday, first Monday per spell"),
):
    starts = analog_mondays(thresh, True, zero_days=4)
    report([measures(m) for m in starts], label, verbose=True)

# Regime-matched: the run as above at 14 days, with A1's regime and B's gate both off at m (now's state).
starts = [m for m in analog_mondays(14, True) if not df["a1_regime_on"][idx[m]] and not df["b_gate_on"][idx[m]]]
report([measures(m) for m in starts], "RELAXED + REGIME: >= 14 days <= 1.5%, A1 regime off and B gate off at m", verbose=False)

base = [m for m in complete if m in idx]
report([measures(m) for m in base], "BASELINE: every complete-week Monday", verbose=False)
```

### `risk/evcount.py`

sha256 `bd8dfadd91da9eae7ede7f2e293b49b127ee4495af6cd63498cdb583d7c678e5`, run as `.tmp/gng-wait/risk/evcount.py`.

```python
"""From the analog Mondays, weeks until each candidate criterion is met, at NAV 1,000 and 2,500 (accum/eur,
weeks.parquet): (i) 3 consecutive weeks each with >=1 placing cycle; (ii) 3 consecutive weeks each with >=3;
(iii) cumulative placing cycles >= 30 (rung 2's fill count). Censored at the data's end."""
import polars as pl
from datetime import datetime, timedelta, timezone
w = pl.read_parquet("/home/zhaow/Projects/zcrypto-kraken/.tmp/gng-wait/stats/weeks.parquet").filter(pl.col("floor") == "eur")
sets = {
    "26d": ["2022-05-09", "2023-09-18", "2026-02-16", "2026-06-15"],
    "STRICT": ["2022-05-16"],
    "ZERO4": ["2022-05-16", "2025-11-24", "2025-12-22", "2026-02-02", "2026-06-08"],
}
for nav in (1000.0, 2500.0, 5000.0):
    t = w.filter(pl.col("nav") == nav).sort("week")
    by = {r["week"].date(): r for r in t.iter_rows(named=True)}
    for name, mons in sets.items():
        out = []
        for m in mons:
            d0 = datetime.fromisoformat(m).date()
            res = {}
            for label, k in (("run3>=1", 1), ("run3>=3", 3)):
                run = 0; hit = None
                for i in range(60):
                    r = by.get(d0 + timedelta(weeks=i))
                    if r is None: break
                    run = run + 1 if r["accum_n"] >= k else 0
                    if run == 3: hit = i + 1; break
                res[label] = hit
            cum = 0; hit = None
            for i in range(60):
                r = by.get(d0 + timedelta(weeks=i))
                if r is None: break
                cum += r["accum_n"]
                if cum >= 30: hit = i + 1; break
            res["cum30"] = hit
            out.append(f"{m}: {res}")
        print(f"NAV {nav:.0f} {name}: " + " | ".join(out))
```

### `risk/risk_pnl.py`

sha256 `fe232300f220e6ec7046434023f6278fcf6a275df695c8aba15f72c57b5e172a`, run as `.tmp/gng-wait/risk/risk_pnl.py`.

```python
"""Frictionless and cost-loaded P&L of the replay book (targets.parquet) since the basket completed:
worst rolling windows in EUR at NAV 1,000 / 2,500, overall and from low-gross starts."""
import sys
sys.path.insert(0, "/home/zhaow/Projects/zcrypto-kraken/.tmp/gng-wait/stats")
import polars as pl
import numpy as np
from common import load_replay, load_closes, EUR_LEGS, col

COST = 0.004124 + 0.002  # registry trial 64's side cost (fee + spread)
df = load_replay()
closes = load_closes(df)
df = df.join(closes, on="cycle_ts", how="left").sort("cycle_ts")
n = df.height
W = np.column_stack([df[col(s)].fill_null(0.0).to_numpy() for s in EUR_LEGS])
C = np.column_stack([df["c_" + s.split("/")[0]].to_numpy() for s in EUR_LEGS])
R = np.zeros_like(C)
R[:-1] = C[1:] / C[:-1] - 1.0
R = np.nan_to_num(R, nan=0.0, posinf=0.0, neginf=0.0)
pnl = (W * R).sum(axis=1)  # book return over [cycle_ts, next cycle_ts)
turn = df["turnover"].fill_null(0.0).to_numpy()
cost = turn * COST
net = pnl - cost
gross = df["gross"].to_numpy()
ts = df["cycle_ts"].to_list()
print(f"rows {n} {ts[0]} .. {ts[-1]}; last row return is 0 (forming)")
eq = np.cumprod(1 + net)
hwm = np.maximum.accumulate(eq)
dd = 1 - eq / hwm
k = int(dd.argmax())
print(f"max drawdown (net of {COST:.6f}/side): {dd.max()*1e4:.1f} bps at {ts[k]}; EUR at NAV 1000 {dd.max()*1000:.2f}, at 2500 {dd.max()*2500:.2f}")
eqf = np.cumprod(1 + pnl); ddf = 1 - eqf / np.maximum.accumulate(eqf)
print(f"max drawdown frictionless: {ddf.max()*1e4:.1f} bps")
print(f"worst single 4h cycle (net): {net.min()*1e4:.1f} bps at {ts[int(net.argmin())]}")
for days in (1, 7, 14, 28):
    L = 6 * days
    cs = np.concatenate([[0.0], np.cumsum(np.log1p(net))])
    win = cs[L:] - cs[:-L]
    r = np.expm1(win)
    i = int(r.argmin())
    low = gross[: len(r)] <= 0.015
    rl = r[low]
    il = np.flatnonzero(low)[int(rl.argmin())]
    q = lambda a, p: np.quantile(a, p)
    print(f"{days:>2} d windows (n={len(r)}): worst {r.min()*1e4:.1f} bps from {ts[i]} (EUR 1000 {r.min()*1000:.2f}, 2500 {r.min()*2500:.2f}); p1 {q(r,0.01)*1e4:.1f} p5 {q(r,0.05)*1e4:.1f} median {q(r,0.5)*1e4:.1f} bps")
    print(f"     from a start with gross <= 1.5% (n={len(rl)}): worst {rl.min()*1e4:.1f} bps from {ts[il]} (EUR 2500 {rl.min()*2500:.2f}); p5 {q(rl,0.05)*1e4:.1f} median {q(rl,0.5)*1e4:.1f} bps")
# cost burden: turnover-driven cost per 14 d at each NAV
cs_cost = np.concatenate([[0.0], np.cumsum(cost)])
L = 84
c14 = cs_cost[L:] - cs_cost[:-L]
print(f"14 d modelled cost (turnover x side cost): median {np.median(c14)*1e4:.1f} bps p95 {np.quantile(c14,0.95)*1e4:.1f} max {c14.max()*1e4:.1f} bps; EUR at 2500: median {np.median(c14)*2500:.2f} max {c14.max()*2500:.2f}")
print(f"max gross {gross.max():.4f}; max coin exposure at NAV 2500 EUR {gross.max()*2500:.1f}")
# the 15% kill and 3% day hold: did the frictionless/net book ever reach them?
cs = np.concatenate([[0.0], np.cumsum(np.log1p(net))])
d1 = np.expm1(cs[6:] - cs[:-6])
print(f"worst rolling 24h (net): {d1.min()*1e4:.1f} bps; cycles where rolling 24h < -300 bps: {(d1 < -0.03).sum()}")
print(f"cycles in drawdown >= 1500 bps: {(dd >= 0.15).sum()}")
ann = np.sqrt(6 * 365)
for name, x in (("frictionless", pnl), ("net", net)):
    print(f"{name}: total {np.prod(1+x)-1:+.4f}, ann mean {x.mean()*6*365*1e4:.0f} bps, ann vol {x.std()*ann*1e4:.0f} bps, Sharpe {x.mean()/x.std()*ann:.2f}")
yrs = np.array([t.year for t in ts])
for y in sorted(set(yrs)):
    m = yrs == y
    print(f"  {y}: net {np.prod(1+net[m])-1:+.4f} frictionless {np.prod(1+pnl[m])-1:+.4f}")
```
