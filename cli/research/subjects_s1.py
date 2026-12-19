"""S1's subjects beside the frozen `cli/research/subjects.py`, which merges `S1_SUBJECTS` into its registry: record 47's
book with a short side, judged as Kraken futures."""

from __future__ import annotations

import math
import statistics
from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import NamedTuple

import polars as pl

from cli.alpha import A2Config, a2_book_returns
from cli.alpha.a1 import _asset_returns
from cli.alpha.b1 import book_turnover
from cli.alpha.b2 import close_grid, per_year_max_drawdown
from cli.alpha.b3_overlay import btc_short_state
from cli.alpha.b4 import per_year_counts, per_year_sums
from cli.alpha.errors import AlphaError
from cli.alpha.killbar import a1_kill_bar, net_of_cost_verdict
from cli.alpha.short_side import (
    Hold,
    bears,
    book_net,
    book_positions,
    funding_by_index,
    held_short,
    short_part,
    short_sleeve,
    spells,
    worst_rally,
)
from cli.derivatives.funding import PERP_SYMBOLS
from cli.portfolio.crossfreq_system import _A2_LOOKBACK, _PPY_4H, CrossfreqSystemConfig, CrossfreqSystemResult, _ffill_btc
from cli.portfolio.record44_legs import DECISIVE_START, benchmark_4h_net_of_cost, calendar_year_slices
from cli.portfolio.revalidation import RECORD_47_RETURNS, RECORD_47_SHARPE, REFERENCE_LAST_BAR, SHARPE_TOLERANCE, prefix_end
from cli.registry.observed import ObservedReader
from cli.research.subject_core import (
    _N_RESAMPLES,
    _RECORD44_CONFIG,
    EVALUATION_ERRORS,
    Subject,
    SubjectError,
    _b2_over,
    _crossfreq_book,
)
from cli.validation import ValidationError, max_drawdown, sharpe

_SPEC = "docs/specs/00177-short-side-trial-design.md"
_HOLD_SPEC = "docs/specs/00179-short-side-hold-design.md"
# Each a value of the trial the spec's hash fixes; another value is a new subject under a new spec.
_S1_CORE = ("BTC", "ETH", "SOL", "XRP")
_S1_STATE = {"window": 1200, "band": 0.0, "lookbacks": (120, 360, 720)}
_S1_FUTURES_COST = 0.0025
_S1_SHORT_CAP = 0.10
# Literals, never `cli/costs/margin.py`'s table: that one follows Kraken, and the record's replay may not move with it.
_S1_MARGIN_RATES = {
    "high": {"BTC": 0.0002, "ETH": 0.0004, "SOL": 0.0004, "XRP": 0.0004},
    "low": {"BTC": 0.0001, "ETH": 0.0002, "SOL": 0.0002, "XRP": 0.0002},
}
_S1_SPA_BELOW = 0.05
_S1_DRAWDOWN_BOUND = 1.2
_S1_N_TRIALS = 1
_S1_BEAR_QUIET = 30
_S1_HOLD_HORIZON = 120
_S1_HOLD_N_TRIALS = 2
_S1_TRIAL_67_CONTRIBUTION = -0.4145982042798396
_S1_SUBTOTAL_END = datetime(2026, 11, 1, tzinfo=UTC)
_S1_PROXY = "derivatives-funding"
_S1_PROXY_RECENT = "derivatives-funding-20261211"
_S1_KRAKEN = "kraken-futures-funding-20261211"
_S1_KRAKEN_SYMBOLS = {"BTC": "PF_XBTUSD", "ETH": "PF_ETHUSD", "SOL": "PF_SOLUSD", "XRP": "PF_XRPUSD"}


class _S1Books(NamedTuple):
    h4_ts: list[datetime]
    h4_prices: dict[str, list[float | None]]
    close: list[datetime]
    returns: dict[str, list[float]]
    result: CrossfreqSystemResult
    arm_a: dict[str, list[float]]
    arm_b: dict[str, list[float]]
    state: list[bool]
    sleeve: dict[str, list[float]]


def _s1_books(
    reader: ObservedReader, dataset: str, as_of: str | None, accept_holes: bool, *, config: CrossfreqSystemConfig = _RECORD44_CONFIG
) -> _S1Books:
    """Both arms' limited positions and arm A's own build, and no return of arm B."""
    _, _, h4_ts, h4_prices, result = _crossfreq_book(reader, dataset, None, as_of, accept_holes, config=config)
    config = replace(config, short_cap=_S1_SHORT_CAP)
    fed = _ffill_btc(h4_prices)
    state = btc_short_state(fed["BTC"], **_S1_STATE)
    arms = [
        a2_book_returns(
            fed,
            config=A2Config(
                lookbacks=lookbacks,
                short="on",
                short_exposure=0.5,
                target_vol=target_vol,
                band=1.0,
                max_leverage=1.0,
                vol_lookback=_A2_LOOKBACK,
                basket_lookback=_A2_LOOKBACK,
                periods_per_year=_PPY_4H,
            ),
        )["asset_positions"]
        for lookbacks, target_vol in config.a2_arms
    ]
    n = result.n_periods
    returns = {a: [r if r is not None else 0.0 for r in _asset_returns(fed[a])] for a in config.assets}
    arm_a = book_positions(result.sleeve_positions, {a: [0.0] * n for a in config.assets}, config=config)
    sleeve = short_sleeve(arms, state, core=_S1_CORE)
    arm_b = book_positions(result.sleeve_positions, sleeve, config=config)
    return _S1Books(h4_ts, h4_prices, close_grid(h4_ts), returns, result, arm_a, arm_b, state, sleeve)


def _s1_funding(
    reader: ObservedReader, dataset: str, symbols: Mapping[str, str], h4_ts: list[datetime]
) -> tuple[dict[str, list[float | None]], dict[str, list[datetime]]]:
    """Per core asset, its funding by return index and the hours of its prints, no print read from the last close on."""
    window = (h4_ts[0].isoformat(sep=" "), (h4_ts[-1] + timedelta(hours=4, seconds=-1)).isoformat(sep=" "))
    funding, hours = {}, {}
    for asset in _S1_CORE:
        relpath = f"{symbols[asset]}/funding.parquet"
        try:
            prints = reader.read_series(dataset, relpath, window=window)
            ts = prints["ts"].to_list()
            funding[asset] = funding_by_index(ts, prints["funding_rate"].to_list(), h4_ts)
        except (pl.exceptions.PolarsError, AlphaError) as exc:  # a `RegistryError` names the file itself
            raise SubjectError(f"{dataset}/{relpath}: {exc}") from exc
        hours[asset] = [t.replace(minute=0, second=0, microsecond=0) for t in ts]
    return funding, hours


def _s1_margin(band: str, *, config: CrossfreqSystemConfig = _RECORD44_CONFIG) -> dict:
    return {"short_cost": config.cost_per_side, "carry": _S1_MARGIN_RATES[band], "funding": {}}


def _s1_futures(funding: dict[str, list[float | None]], *, receipts: bool = True, futures_cost: float = _S1_FUTURES_COST) -> dict:
    """With `receipts` False the short still pays every negative rate."""
    if not receipts:
        funding = {a: [None if f is None else min(f, 0.0) for f in rates] for a, rates in funding.items()}
    return {"short_cost": futures_cost, "carry": {}, "funding": funding}


def _s1_nets(books: _S1Books, *, config: CrossfreqSystemConfig = _RECORD44_CONFIG, **priced) -> tuple[list[float], list[float]]:
    """Arm B's ungoverned and governed net under a pricing."""
    return book_net(books.arm_b, books.returns, books.result.day_index, config=config, **priced)


def _s1_window_start(books: _S1Books, funding: dict[str, list[float | None]]) -> int:
    """The first return index from which every core asset the book prices before its first print is funded."""
    start = 0
    for a in _S1_CORE:
        priced = next(k for k, p in enumerate(books.h4_prices[a]) if p is not None)
        funded = next(k for k, f in enumerate(funding[a]) if f is not None)
        if priced < funded:
            start = max(start, funded)
    return start


_S1_SIDE_KEYS = (
    "mean_outperf",
    "contribution_pct_nav_yr",
    "price_pct_nav_yr",
    "trading_pct_nav_yr",
    "financing_pct_nav_yr",
    "max_drawdown",
)
_S1_METRIC_KEYS = frozenset(
    {
        "arm_a_returns",
        "arm_a_ann_sharpe_noc",
        "window_start",
        "first_engaged",
        "first_engaged_full",
        "primary_returns",
        "passes",
        "arm_a_passes",
        "dsr",
        "dsr_pass",
        "spa_p_decisive",
        "spa_pass",
        "cost_stress_pass",
        "worst_slice_relative_pass",
        "head_to_head_mean_outperf_primary",
        "head_to_head_spa_p_primary",
        "sensitivity_mean_outperf_primary",
        "max_drawdown_primary",
        "arm_a_max_drawdown_primary",
        "arm_a_max_drawdown_full",
        "ann_sharpe_noc_window",
        "arm_a_ann_sharpe_noc_window",
        "contribution_pct_nav_yr",
        "price_pct_nav_yr",
        "trading_pct_nav_yr",
        "financing_pct_nav_yr",
        "no_borrow_mean_outperf",
        "no_borrow_contribution_pct_nav_yr",
        "net_per_year",
        "arm_a_net_per_year",
        "max_drawdown_per_year",
        "arm_a_max_drawdown_per_year",
        "short_closes_per_year",
        "short_closes",
        "short_share",
        "short_gross_mean",
        "episodes",
        "worst_rally_per_asset",
    }
) | {f"margin_{band}_{span}_{key}" for band in ("high", "low") for span in ("window", "full") for key in _S1_SIDE_KEYS}


def _s1_futures_books(books: _S1Books, start: int) -> _S1Books:
    """Arm B as the futures pricing holds it: arm A's positions before return index `start`."""
    return books._replace(arm_b={a: books.arm_a[a][:start] + series[start:] for a, series in books.arm_b.items()})


def _s1_side(books: _S1Books, pricing: dict, first: int, *, config: CrossfreqSystemConfig = _RECORD44_CONFIG) -> dict[str, float]:
    """From return index `first` under `pricing`: arm B's governed net against arm A's, and the ungoverned difference split
    into the positions' price effect, the financing the pricing charges or pays, and the trading that remains."""
    n, assets = len(books.close), config.assets
    raw_b, gov_b = _s1_nets(books, config=config, **pricing)
    unfinanced = _s1_nets(books, config=config, short_cost=pricing["short_cost"], carry={}, funding={})[0]
    gov_a = books.result.governed_net
    price = math.fsum((books.arm_b[a][k] - books.arm_a[a][k]) * books.returns[a][k] for a in assets for k in range(first, n))
    financing = math.fsum(raw_b[first:]) - math.fsum(unfinanced[first:])
    whole = math.fsum(raw_b[first:]) - math.fsum(books.result.ungoverned_net[first:])
    a_year = _PPY_4H * 100 / (n - first)
    return {
        "mean_outperf": statistics.fmean(b - a for b, a in zip(gov_b[first:], gov_a[first:], strict=True)),
        "contribution_pct_nav_yr": (math.fsum(gov_b[first:]) - math.fsum(gov_a[first:])) * a_year,
        "price_pct_nav_yr": price * a_year,
        "trading_pct_nav_yr": (whole - price - financing) * a_year,
        "financing_pct_nav_yr": financing * a_year,
        "max_drawdown": max_drawdown(gov_b[first:]),
    }


def _s1_metrics(
    books: _S1Books,
    funding: dict[str, list[float | None]],
    *,
    start: int,
    n_trials: int,
    margin: bool = True,
    config: CrossfreqSystemConfig = _RECORD44_CONFIG,
    futures_cost: float = _S1_FUTURES_COST,
) -> dict:
    """The futures pricing judged: the kill bar over the full history, arm A's own beside it; the head-to-head and the short
    side's size from the first return index at or after `start` where the arms differ."""
    n, close = len(books.close), books.close
    differ = [k for k in range(n) if any(books.arm_b[a][k] != books.arm_a[a][k] for a in config.assets)]
    first = next((k for k in differ if k >= start), n)
    if n - first < 2:
        raise ValidationError(f"{n - first} return indices follow the short side's first engagement, and the head-to-head needs 2")
    futures, pricing, gov_a = (
        _s1_futures_books(books, start),
        _s1_futures(funding, futures_cost=futures_cost),
        books.result.governed_net,
    )
    gov_b = _s1_nets(futures, config=config, **pricing)[1]
    bench = benchmark_4h_net_of_cost(books.h4_prices, cost_per_side=config.cost_per_side)

    def kill_bar(arm: _S1Books, governed: list[float]) -> dict:
        return a1_kill_bar(
            governed,
            bench,
            n_trials=n_trials,
            var_trials=0.0,
            mean_block=30,
            seed=42,
            cost_stressed_returns=_s1_nets(arm, config=config, **pricing, stress=1.5)[1],
            regime_slices=calendar_year_slices(governed, books.h4_ts),
            benchmark_slices=calendar_year_slices(bench, books.h4_ts),
            decisive_start=DECISIVE_START,
            n_resamples=_N_RESAMPLES,
        )

    bar, bar_a = kill_bar(futures, gov_b), kill_bar(books._replace(arm_b=books.arm_a), gov_a)
    head = net_of_cost_verdict(gov_b[first:], gov_a[first:], mean_block=30, seed=42, n_resamples=_N_RESAMPLES)
    side = _s1_side(futures, pricing, first, config=config)
    floored = futures._replace(arm_b={a: [max(0.0, p) for p in series] for a, series in futures.arm_b.items()})
    no_borrow = _s1_side(floored, _s1_futures({}, futures_cost=futures_cost), first, config=config)
    shorts = short_part(books.arm_b)
    held = [any(shorts[a][k] > 0 for a in config.assets) for k in range(n)]
    out = {
        "arm_a_returns": len(gov_a),
        "arm_a_ann_sharpe_noc": sharpe(gov_a, periods_per_year=_PPY_4H),
        "window_start": start,
        "first_engaged": first,
        "first_engaged_full": differ[0],
        "primary_returns": n - first,
        "passes": int(bar["passes"]),
        "arm_a_passes": int(bar_a["passes"]),
        "dsr": bar["dsr"],
        "dsr_pass": int(bar["dsr_pass"]),
        "spa_p_decisive": bar["spa_p_value"],
        "spa_pass": int(bar["spa_pass"]),
        "cost_stress_pass": int(bar["cost_stress_pass"]),
        "worst_slice_relative_pass": int(bar["worst_slice_pass"]),
        "head_to_head_mean_outperf_primary": head["mean_outperformance"],
        "head_to_head_spa_p_primary": head["spa_p_value"],
        "sensitivity_mean_outperf_primary": _s1_side(
            futures, _s1_futures(funding, receipts=False, futures_cost=futures_cost), first, config=config
        )["mean_outperf"],
        "max_drawdown_primary": side["max_drawdown"],
        "arm_a_max_drawdown_primary": max_drawdown(gov_a[first:]),
        "arm_a_max_drawdown_full": max_drawdown(gov_a[differ[0] :]),
        "ann_sharpe_noc_window": sharpe(gov_b[start:], periods_per_year=_PPY_4H),
        "arm_a_ann_sharpe_noc_window": sharpe(gov_a[start:], periods_per_year=_PPY_4H),
        **{key: side[key] for key in _S1_SIDE_KEYS[1:5]},
        **{f"no_borrow_{key}": no_borrow[key] for key in _S1_SIDE_KEYS[:2]},
        "net_per_year": per_year_sums(gov_b[start:], close[start:]),
        "arm_a_net_per_year": per_year_sums(gov_a[start:], close[start:]),
        "max_drawdown_per_year": per_year_max_drawdown(gov_b[start:], close[start:]),
        "arm_a_max_drawdown_per_year": per_year_max_drawdown(gov_a[start:], close[start:]),
        "short_closes_per_year": per_year_counts(held[start:], close[start:]),
        "short_closes": sum(held[start:]),
        "short_share": sum(held[start:]) / (n - start),
        "short_gross_mean": statistics.fmean(math.fsum(shorts[a][k] for a in config.assets) for k in range(first, n)),
        "episodes": len(spells(held[start:])),
        "worst_rally_per_asset": {a: worst_rally(books.h4_prices[a][start:], shorts[a][start:]) for a in _S1_CORE},
    }
    for band in ("high", "low") if margin else ():
        for span, at in (("window", first), ("full", differ[0])):
            out |= {
                f"margin_{band}_{span}_{key}": value
                for key, value in _s1_side(books, _s1_margin(band, config=config), at, config=config).items()
            }
    return out


# The spec's matrix: a change to it is a new spec and a new trial, never an edit here.
def _s1_verdict(m: dict) -> str | None:
    if m["arm_a_returns"] != RECORD_47_RETURNS or abs(m["arm_a_ann_sharpe_noc"] - RECORD_47_SHARPE) >= SHARPE_TOLERANCE:
        return None
    if not m["arm_a_passes"]:
        return None
    if not m["passes"] or m["head_to_head_mean_outperf_primary"] <= 0:
        return "reject"
    if m["head_to_head_spa_p_primary"] >= _S1_SPA_BELOW:
        return "park"
    return "adopt" if m["max_drawdown_primary"] <= _S1_DRAWDOWN_BOUND * m["arm_a_max_drawdown_primary"] else "park"


def _build_s1_short_futures(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
    *,
    config: CrossfreqSystemConfig = _RECORD44_CONFIG,
    futures_cost: float = _S1_FUTURES_COST,
) -> dict:
    if window is not None or as_of is not None:
        raise SubjectError(
            f"{_b2_over('s1-short-futures', window)}: it reads a frozen set's full history, never a window or the rolling "
            "dataset as of a day: drop --window and --as-of"
        )
    try:
        books = _s1_books(reader, dataset, as_of, accept_holes, config=config)
        funding, _ = _s1_funding(reader, _S1_PROXY, PERP_SYMBOLS, books.h4_ts)
        return _s1_metrics(
            books, funding, start=_s1_window_start(books, funding), n_trials=_S1_N_TRIALS, config=config, futures_cost=futures_cost
        )
    except EVALUATION_ERRORS as exc:
        raise SubjectError(f"{_b2_over('s1-short-futures', None)} of {dataset}: {exc}") from exc


_S1_RECENT_SERIES = ("arm_a", "margin", "margin_low", "futures")
_S1_RECENT_KEYS = frozenset(
    {
        "in_sample_returns",
        "in_sample_sharpe",
        "slice_returns",
        "subtotal_returns",
        "short_closes_per_month",
        "worst_rally_per_asset",
        "kraken_missing_hours",
        "proxy_overlap_returns",
        "funding_kraken_less_proxy",
    }
) | {f"{name}_{key}" for name in _S1_RECENT_SERIES for key in ("net_per_month", "net_whole", "net_apr_oct", "max_drawdown")}


def _s1_recent_metrics(
    books: _S1Books, proxy: dict, proxy_hours: dict, kraken: dict, kraken_hours: dict, *, margin: bool = True
) -> dict:
    config, close = _RECORD44_CONFIG, books.close
    lo, hi = prefix_end(books.h4_ts, REFERENCE_LAST_BAR), len(close)
    proxy_end, kraken_end = (min(hours[a][-1] for a in _S1_CORE) for hours in (proxy_hours, kraken_hours))
    kraken_start = max(kraken_hours[a][0] for a in _S1_CORE)
    if hi - lo < 2 or kraken_end < books.h4_ts[-1] + timedelta(hours=3) or any(kraken[a][lo] is None for a in _S1_CORE):
        raise ValidationError(
            f"{hi - lo} returns follow the close at 2026-04-01 00:00, Kraken's funding running {kraken_start:%Y-%m-%d %H:%M} to "
            f"{kraken_end:%Y-%m-%d %H:%M}: the reading needs 2 returns and Kraken's own funding over every one of them"
        )
    spliced = {a: [kraken[a][k] if k >= lo else proxy[a][k] for k in range(hi)] for a in _S1_CORE}
    shorts = short_part(books.arm_b)
    nets = {"arm_a": books.result.governed_net}
    if margin:
        nets |= {"margin": _s1_nets(books, **_s1_margin("high"))[1], "margin_low": _s1_nets(books, **_s1_margin("low"))[1]}
    nets["futures"] = _s1_nets(_s1_futures_books(books, _s1_window_start(books, proxy)), **_s1_futures(spliced))[1]
    months = [f"{t:%Y-%m}" for t in close[lo:hi]]
    subtotal = sum(1 for t in close[lo:hi] if t < _S1_SUBTOTAL_END)
    both = [k for k in range(lo, hi) if close[k] < proxy_end]
    held = [any(shorts[a][k] > 0 for a in config.assets) for k in range(lo, hi)]
    due = {
        close[lo] + timedelta(hours=j) for j in range(1, (books.h4_ts[-1] + timedelta(hours=4) - close[lo]) // timedelta(hours=1))
    }
    out: dict = {
        "in_sample_returns": lo,
        "in_sample_sharpe": sharpe(nets["arm_a"][:lo], periods_per_year=_PPY_4H),
        "slice_returns": hi - lo,
        "subtotal_returns": subtotal,
        "short_closes_per_month": {m: sum(h for h, x in zip(held, months, strict=True) if x == m) for m in dict.fromkeys(months)},
        "worst_rally_per_asset": {a: worst_rally(books.h4_prices[a][lo:], shorts[a][lo:hi]) for a in _S1_CORE},
        # An hour Kraken's copy lacks carries no funding; every hour after the slice's first close but the last close's is due.
        # As ints, YYYYMMDDHH: the registry refuses a string leaf.
        "kraken_missing_hours": {a: [int(f"{t:%Y%m%d%H}") for t in sorted(due - set(kraken_hours[a]))] for a in _S1_CORE},
        "proxy_overlap_returns": len(both),
        "funding_kraken_less_proxy": math.fsum(
            shorts[a][k] * (kraken[a][k] - (proxy[a][k] or 0.0)) for a in _S1_CORE for k in both
        ),
    }
    for name, values in nets.items():
        out[f"{name}_net_per_month"] = {
            m: math.fsum(v for v, x in zip(values[lo:hi], months, strict=True) if x == m) for m in dict.fromkeys(months)
        }
        out[f"{name}_net_whole"] = math.fsum(values[lo:hi])
        out[f"{name}_net_apr_oct"] = math.fsum(values[lo : lo + subtotal])
        out[f"{name}_max_drawdown"] = max_drawdown(values[lo:hi])
    return out


def _build_s1_short_recent(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    if window is not None:
        raise SubjectError(
            f"{_b2_over('s1-short-recent', window)}: it scores a slice of the full build and reads no window: drop --window"
        )
    try:
        books = _s1_books(reader, dataset, as_of, accept_holes)
        proxy = _s1_funding(reader, _S1_PROXY_RECENT, PERP_SYMBOLS, books.h4_ts)
        kraken = _s1_funding(reader, _S1_KRAKEN, _S1_KRAKEN_SYMBOLS, books.h4_ts)
        return _s1_recent_metrics(books, *proxy, *kraken)
    except EVALUATION_ERRORS as exc:
        raise SubjectError(f"{_b2_over('s1-short-recent', None)} of {dataset}: {exc}") from exc


class _S1Held(NamedTuple):
    """`books` with arm B carrying the held short, and the short itself before the book's combination."""

    books: _S1Books
    sleeve: dict[str, list[float]]
    bears: list[tuple[int, int]]
    holds: list[Hold]


def _s1_held(books: _S1Books, *, config: CrossfreqSystemConfig = _RECORD44_CONFIG) -> _S1Held:
    spans = bears(books.state, quiet=_S1_BEAR_QUIET)
    sleeve, holds = held_short(books.sleeve, books.h4_prices, spans, horizon=_S1_HOLD_HORIZON)
    config = replace(config, short_cap=_S1_SHORT_CAP)
    arm_b = book_positions(books.result.sleeve_positions, sleeve, config=config)
    return _S1Held(books._replace(arm_b=arm_b), sleeve, spans, holds)


def _s1_exits(holds: list[Hold], close: list[datetime], period: str) -> dict[str, dict[str, dict[str, int]]]:
    """The holds counted by exit, asset and the covering close's `period`, a strftime form; a short still held counts at the
    last close."""
    out: dict[str, dict[str, dict[str, int]]] = {}
    for hold in holds:
        at = close[min(hold.covered, len(close) - 1)].strftime(period)
        counts = out.setdefault(hold.exit, {}).setdefault(hold.asset, {})
        counts[at] = counts.get(at, 0) + 1
    return out


def _s1_turnover(
    futures: _S1Books, first: int, *, config: CrossfreqSystemConfig = _RECORD44_CONFIG, futures_cost: float = _S1_FUTURES_COST
) -> dict[str, float]:
    """Of a book holding arm A's positions before the window, as `_s1_futures_books` gives it: the short part's turnover, the
    long part's less arm A's, and what the two cost, in NAV a year per unit of mean net short from return index `first`."""
    shorts = short_part(futures.arm_b)
    size = math.fsum(p for series in shorts.values() for p in series[first:])
    if not size:
        raise ValidationError(f"the book holds no net short from return index {first} on, and its trading is read per unit of it")
    short = book_turnover(shorts)
    long = book_turnover(futures.arm_b) - book_turnover(futures.arm_a) - short
    return {
        "short_turnover": short,
        "long_turnover_less_arm_a": long,
        "trading_per_unit_short": (long * config.cost_per_side + short * futures_cost) * _PPY_4H / size,
    }


def _s1_shape(
    books: _S1Books,
    held: _S1Held,
    *,
    start: int,
    first: int,
    config: CrossfreqSystemConfig = _RECORD44_CONFIG,
    futures_cost: float = _S1_FUTURES_COST,
) -> dict:
    """The bears and the holds that reach past return index `start`, each at its whole length, and from `first` the held
    sleeve's size and both trials' trading. It reads positions alone."""
    close = books.close
    lengths = [end - opened for opened, end in held.bears if end > start]
    holds = [hold for hold in held.holds if hold.covered > start]
    held_closes = [hold.covered - hold.opened for hold in holds]
    return {
        "bears": len(lengths),
        "bear_closes_median": statistics.median(lengths),
        "holds_per_asset_year": {
            a: dict(Counter(close[hold.opened].strftime("%Y") for hold in holds if hold.asset == a))
            for a in sorted({hold.asset for hold in holds})
        },
        "hold_closes_median": statistics.median(held_closes),
        "holds_reaching_30": sum(closes >= 30 for closes in held_closes),
        "holds_reaching_120": sum(closes >= 120 for closes in held_closes),
        "exits_per_kind_asset_year": _s1_exits(holds, close, "%Y"),
        "held_sleeve_mean": statistics.fmean(-math.fsum(held.sleeve[a][k] for a in _S1_CORE) for k in range(first, len(close))),
        **_s1_turnover(_s1_futures_books(held.books, start), first, config=config, futures_cost=futures_cost),
        **{
            f"trial_1_{key}": value
            for key, value in _s1_turnover(_s1_futures_books(books, start), first, config=config, futures_cost=futures_cost).items()
        },
    }


def _s1_trial_1(
    books: _S1Books,
    funding: dict[str, list[float | None]],
    *,
    start: int,
    first: int,
    config: CrossfreqSystemConfig = _RECORD44_CONFIG,
    futures_cost: float = _S1_FUTURES_COST,
) -> dict[str, float]:
    """`_s1_side` of the first trial's own arm B, priced as futures from return index `start` and read from `first`."""
    return _s1_side(_s1_futures_books(books, start), _s1_futures(funding, futures_cost=futures_cost), first, config=config)


_S1_HOLD_KEYS = frozenset(key for key in _S1_METRIC_KEYS if not key.startswith("margin_")) | {
    "trial_1_contribution_pct_nav_yr",
    "less_trial_1_mean_outperf",
    "less_trial_1_contribution_pct_nav_yr",
    "less_trial_1_ungoverned_mean_outperf",
    "less_trial_1_ungoverned_contribution_pct_nav_yr",
    "governor_share_pct_nav_yr",
    "trial_1_governor_share_pct_nav_yr",
    "bears",
    "bear_closes_median",
    "holds_per_asset_year",
    "hold_closes_median",
    "holds_reaching_30",
    "holds_reaching_120",
    "exits_per_kind_asset_year",
    "held_sleeve_mean",
    "short_turnover",
    "long_turnover_less_arm_a",
    "trading_per_unit_short",
    "trial_1_short_turnover",
    "trial_1_long_turnover_less_arm_a",
    "trial_1_trading_per_unit_short",
}


def _s1_hold_metrics(
    books: _S1Books,
    funding: dict[str, list[float | None]],
    *,
    start: int,
    n_trials: int,
    config: CrossfreqSystemConfig = _RECORD44_CONFIG,
    futures_cost: float = _S1_FUTURES_COST,
) -> dict:
    """`_s1_metrics` of the held short without its margin pricing, the first trial's arm B beside it from the held book's own
    first engagement, and the held short's shape."""
    held = _s1_held(books, config=config)
    out = _s1_metrics(held.books, funding, start=start, n_trials=n_trials, margin=False, config=config, futures_cost=futures_cost)
    first = out["first_engaged"]
    trial_1 = _s1_trial_1(books, funding, start=start, first=first, config=config, futures_cost=futures_cost)
    # Before the governor: the price, trading and financing parts.
    ungoverned, ungoverned_1 = (math.fsum(side[key] for key in _S1_SIDE_KEYS[2:5]) for side in (out, trial_1))
    return out | {
        "trial_1_contribution_pct_nav_yr": trial_1["contribution_pct_nav_yr"],
        "less_trial_1_mean_outperf": out["head_to_head_mean_outperf_primary"] - trial_1["mean_outperf"],
        "less_trial_1_contribution_pct_nav_yr": out["contribution_pct_nav_yr"] - trial_1["contribution_pct_nav_yr"],
        "less_trial_1_ungoverned_mean_outperf": (ungoverned - ungoverned_1) / (_PPY_4H * 100),
        "less_trial_1_ungoverned_contribution_pct_nav_yr": ungoverned - ungoverned_1,
        "governor_share_pct_nav_yr": out["contribution_pct_nav_yr"] - ungoverned,
        "trial_1_governor_share_pct_nav_yr": trial_1["contribution_pct_nav_yr"] - ungoverned_1,
        **_s1_shape(books, held, start=start, first=first, config=config, futures_cost=futures_cost),
    }


def _s1_hold_verdict(m: dict) -> str | None:
    return _s1_verdict(m) if m["trial_1_contribution_pct_nav_yr"] == _S1_TRIAL_67_CONTRIBUTION else None


def _build_s1_hold_futures(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
    *,
    config: CrossfreqSystemConfig = _RECORD44_CONFIG,
    futures_cost: float = _S1_FUTURES_COST,
) -> dict:
    if window is not None or as_of is not None:
        raise SubjectError(
            f"{_b2_over('s1-hold-futures', window)}: it reads a frozen set's full history, never a window or the rolling "
            "dataset as of a day: drop --window and --as-of"
        )
    try:
        books = _s1_books(reader, dataset, as_of, accept_holes, config=config)
        funding, _ = _s1_funding(reader, _S1_PROXY, PERP_SYMBOLS, books.h4_ts)
        return _s1_hold_metrics(
            books,
            funding,
            start=_s1_window_start(books, funding),
            n_trials=_S1_HOLD_N_TRIALS,
            config=config,
            futures_cost=futures_cost,
        )
    except EVALUATION_ERRORS as exc:
        raise SubjectError(f"{_b2_over('s1-hold-futures', None)} of {dataset}: {exc}") from exc


_S1_HOLD_RECENT_KEYS = frozenset(key for key in _S1_RECENT_KEYS if not key.startswith("margin_")) | {"exits_per_kind_asset_month"}


def _build_s1_hold_recent(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    if window is not None:
        raise SubjectError(
            f"{_b2_over('s1-hold-recent', window)}: it scores a slice of the full build and reads no window: drop --window"
        )
    try:
        held = _s1_held(_s1_books(reader, dataset, as_of, accept_holes))
        proxy = _s1_funding(reader, _S1_PROXY_RECENT, PERP_SYMBOLS, held.books.h4_ts)
        kraken = _s1_funding(reader, _S1_KRAKEN, _S1_KRAKEN_SYMBOLS, held.books.h4_ts)
        out = _s1_recent_metrics(held.books, *proxy, *kraken, margin=False)
        covered = [hold for hold in held.holds if hold.covered >= out["in_sample_returns"]]
        return out | {"exits_per_kind_asset_month": _s1_exits(covered, held.books.close, "%Y-%m")}
    except EVALUATION_ERRORS as exc:
        raise SubjectError(f"{_b2_over('s1-hold-recent', None)} of {dataset}: {exc}") from exc


S1_SUBJECTS: dict[str, Subject] = {
    "s1-short-futures": Subject(
        "s1-short-futures",
        (1440, 240),
        _RECORD44_CONFIG.assets,
        _build_s1_short_futures,
        spec=_SPEC,
        metric_keys=_S1_METRIC_KEYS,
        seeds=(42,),
        verdict=_s1_verdict,
        no_verdict=(
            "instrument finding: arm A does not rebuild record 47's book, 27337 returns at Sharpe 1.5609, or fails the kill "
            "bar; no verdict, no trial spent"
        ),
        family="S1",
        n_trials=_S1_N_TRIALS,
    ),
    "s1-short-recent": Subject(
        "s1-short-recent",
        (1440, 240),
        _RECORD44_CONFIG.assets,
        _build_s1_short_recent,
        spec=_SPEC,
        metric_keys=_S1_RECENT_KEYS,
        seeds=(),
    ),
    "s1-hold-futures": Subject(
        "s1-hold-futures",
        (1440, 240),
        _RECORD44_CONFIG.assets,
        _build_s1_hold_futures,
        spec=_HOLD_SPEC,
        metric_keys=_S1_HOLD_KEYS,
        seeds=(42,),
        verdict=_s1_hold_verdict,
        no_verdict=(
            "instrument finding: arm A does not rebuild record 47's book, 27337 returns at Sharpe 1.5609, or fails the kill "
            "bar, or the first trial's short does not rebuild trial 67's contribution, -0.4145982042798396 % of NAV a year; "
            "no verdict, no trial spent"
        ),
        family="S1",
        n_trials=_S1_HOLD_N_TRIALS,
    ),
    "s1-hold-recent": Subject(
        "s1-hold-recent",
        (1440, 240),
        _RECORD44_CONFIG.assets,
        _build_s1_hold_recent,
        spec=_HOLD_SPEC,
        metric_keys=_S1_HOLD_RECENT_KEYS,
        seeds=(),
    ),
}
