"""The five lines a try of the perpetuals' book is read against, and its three tax readings
(docs/specs/00185-perps-programme-design.md D7, D4), over daily arrays alone.

A result is a share of the book for a UTC day; a day's is the sum of its hours', as `perp_book.daily` sums them."""

from __future__ import annotations

from typing import NamedTuple

import numpy as np

from cli.alpha import perp_book
from cli.alpha.coin_ranking import tax
from cli.alpha.perp_list import Refusal
from cli.validation import deflated_sharpe_ratio

T_MARK, LAGS, TRIES, FLAT_TAX, TOP_TAX = 2.0, 5, 10, 0.26375, 0.47475


class Lines(NamedTuple):
    """Each but `t`, `slope`, `deflated` and `ahead` a sum over the window, a share of the book. `deflated` and the three
    after tax decide nothing."""

    t: float
    net: float
    stressed: float
    worst_year: float
    without_best: float
    without_market: float
    slope: float
    deflated: float
    after_flat_tax: float
    after_top_tax: float
    after_tax_without_offset: float
    ahead: bool


def t_stats(z: np.ndarray, lags: int = LAGS) -> tuple[float, float]:
    """The t of `z`'s mean, plain and with the allowance for carry-over over `lags` lags: lag `k`'s covariance weighs
    `1 - k / (lags + 1)`, and the variance so allowed is no less than a quarter of the plain one."""
    z = np.asarray(z, dtype=float)
    n = len(z)
    if n < lags + 2:
        raise Refusal(f"a t over {lags} lags needs {lags + 2} results, and the series has {n}")
    if not np.ptp(z) > 0.0:
        raise Refusal(f"a t needs a series that varies, and the range of this one is {np.ptp(z)}")
    d = z - z.mean()
    g0 = d @ d / (n - 1)
    lrv = g0 + 2.0 * sum((1.0 - k / (lags + 1)) * (d[k:] @ d[:-k]) / (n - 1) for k in range(1, lags + 1))
    lrv = max(lrv, 0.25 * g0)
    return float(z.mean() / np.sqrt(g0 / n)), float(z.mean() / np.sqrt(lrv / n))


def market_days(price: np.ndarray, hour0: int) -> np.ndarray:
    """One contract's return per UTC day from its hourly `price`: the move from row `h - 1` to row `h` is booked at row `h`,
    as the book books a holding's, and row 0 holds none; a part-day at either end is a day of its own."""
    move = np.zeros(len(price))
    move[1:] = price[1:] / price[:-1] - 1.0
    return perp_book.daily(move, hour0)


def read(net: np.ndarray, stressed: np.ndarray, days: np.ndarray, market: np.ndarray) -> Lines:
    """A try's lines. `net` and `stressed` are per day and contract, `perp_book.daily` of `perp_book.net` at a stress of 1 and
    of 1.5; `days` is each row's `datetime64[D]`, consecutive; `market` is `market_days` of the price the book itself earns
    on. The caller cuts all four to the day of the first month start, `perp_list.month_rows(panel)[0] // 24`: before it no
    list stands and the book holds nothing.

    A year counts toward `worst_year` only if every day of it is in the window. `slope` is fitted once, with an intercept.
    The flat and the top rate tax each calendar year's net gain, a year's loss carried on; the third reading taxes, at the
    flat rate, every contract's gain of a calendar year and sets its losses against nothing."""
    lengths = {"net": len(net), "stressed": len(stressed), "days": len(days), "market": len(market)}
    if len(set(lengths.values())) > 1:
        raise Refusal(f"net, stressed, days and market hold a row a day, each as long as the others, and these are not: {lengths}")
    total = net.sum(axis=1)
    t = t_stats(total)[1]
    years = days.astype("datetime64[Y]")
    each, count = np.unique(years, return_counts=True)
    whole = count == ((each + np.timedelta64(1, "Y")).astype("datetime64[D]") - each.astype("datetime64[D]")).astype(int)
    if not whole.any():
        raise Refusal(f"the worst year is read over whole years alone, and {days[0]} to {days[-1]} holds no whole calendar year")
    yearly = np.array([net[years == year].sum(axis=0) for year in each])
    summed, stress, n = float(total.sum()), float(stressed.sum()), len(total)
    centred = market - market.mean()
    slope = float(centred @ total / (centred @ centred))
    worst_year = float(yearly[whole].sum(axis=1).min())
    without_best = summed - float(net.sum(axis=0).max())
    without_market = float((total - slope * market).sum())
    return Lines(
        t=t,
        net=summed,
        stressed=stress,
        worst_year=worst_year,
        without_best=without_best,
        without_market=without_market,
        slope=slope,
        deflated=deflated_sharpe_ratio(float(total.mean() / total.std(ddof=1)), n, TRIES, 1.0 / n),
        after_flat_tax=summed - tax(total, years, FLAT_TAX),
        after_top_tax=summed - tax(total, years, TOP_TAX),
        after_tax_without_offset=summed - FLAT_TAX * float(yearly.clip(min=0.0).sum()),
        ahead=bool(t >= T_MARK and stress > 0.0 and worst_year > 0.0 and without_best > 0.0 and without_market > 0.0),
    )
