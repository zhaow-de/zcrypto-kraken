"""R1's subjects beside the frozen `cli/research/subjects.py`, which merges `R1_SUBJECTS` into its registry: Kraken's perpetual
coins ranked once a day (docs/specs/00180-coin-ranking-trial-design.md).

Row 0 of every daily array is 2020-10-01, and row `24 * day + hour` of every hourly one is that hour's start."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta
from itertools import pairwise

import numpy as np
import polars as pl

from cli.alpha import coin_ranking as cr
from cli.registry.observed import ObservedReader
from cli.research.subject_core import PPY_DAILY, Subject, SubjectError, _b2_over

_SPEC = "docs/specs/00180-coin-ranking-trial-design.md"
_R1_PANEL = "kraken-futures-panel"
_START, _END = datetime(2020, 10, 1, tzinfo=UTC), datetime(2026, 4, 1, tzinfo=UTC)


def _row(year: int, month: int, day: int) -> int:
    return (date(year, month, day) - _START.date()).days


_FIRST, _LAST, _DAYS = _row(2023, 10, 1), _row(2026, 3, 31), _row(2026, 4, 1)
_YEARS = np.array([(_START + timedelta(days=row)).year for row in range(_FIRST, _DAYS)])
_QUARTERS = {f"{y}Q{q}": _row(y, 3 * q - 2, 1) for y in range(2021, 2027) for q in range(1, 5) if (y, q) <= (2026, 1)}
_TRIAL_QUARTERS = {quarter: start for quarter, start in _QUARTERS.items() if start >= _FIRST}
_TRIAL_DAYS = dict(zip(_TRIAL_QUARTERS, (slice(*days) for days in pairwise([*_TRIAL_QUARTERS.values(), _DAYS])), strict=True))
_FITS = (_FIRST, _row(2024, 1, 1), _row(2025, 1, 1), _row(2026, 1, 1))
_CLOCK_DAYS = (_row(2023, 11, 10), _row(2025, 1, 1), _row(2025, 8, 14))
_STANDS = 1_000_000  # the closing day of a contract that never closes

# The two lists' lengths as the spec and its derivations page count them; neither is edited to fit the data.
_R1_LISTED = dict(zip(_TRIAL_QUARTERS, (86, 88, 103, 121, 109, 121, 116, 108, 124, 107), strict=True))
_R1_LEARNING = dict(
    zip(
        _QUARTERS,
        (26, 46, 51, 60, 76, 61, 60, 47, 41, 60, 50, 40, 70, 96, 72, 61, 105, 93, 100, 114, 117),
        strict=True,
    )
)
_R1_FUNDING_FLOOR = 0.99
_R1_N_TRIALS = 1
_R1_LINE = 1.645  # one-sided 5 %
_R1_TAX = {"flat": 0.26375, "top": 0.47475}


def _r1_rows(reader: ObservedReader, dataset: str, relpath: str, columns: Sequence[str]) -> pl.DataFrame:
    try:
        return reader.read_series(dataset, relpath).select(columns)
    except pl.exceptions.PolarsError as exc:
        raise SubjectError(f"{dataset}/{relpath}: {exc}") from exc


def _r1_refuse_unknown(names: pl.Series, known: list[str], where: str, holder: str) -> None:
    if unknown := sorted(set(names.unique()) - set(known)):
        raise SubjectError(f"{where}: the {names.name} {unknown[0]} is not in {holder}")


def _r1_grid(frame: pl.DataFrame, key: str, order: list[str], value: str, *, hours: int) -> np.ndarray:
    """`value` by row of the calendar, each of `hours`, and by the place of `key` in `order`, NaN where `frame` has none; what is
    stamped off the calendar is left out."""
    out = np.full((24 * _DAYS // hours, len(order)), np.nan)
    row = ((frame["ts"] - _START).dt.total_hours() // hours).to_numpy()
    column = frame[key].replace_strict(order, range(len(order)), return_dtype=pl.Int64).to_numpy()
    there = (row >= 0) & (row < len(out))
    out[row[there], column[there]] = frame[value].to_numpy()[there]
    return out


def _r1_panel(reader: ObservedReader, dataset: str) -> tuple[cr.Panel, list[str], datetime]:
    """The two sets as the rule reads them, the contracts' names, and the newest stamp of the five files."""
    bars = _r1_rows(reader, dataset, "bars.parquet", ("ts", "pair", "open", "high", "low", "close", "volume"))
    contracts = _r1_rows(reader, _R1_PANEL, "contracts.parquet", ("ts", "contract", "pair", "opened", "closed")).sort("contract")
    marks = _r1_rows(reader, _R1_PANEL, "marks.parquet", ("ts", "contract", "mark"))
    costs = _r1_rows(reader, _R1_PANEL, "costs.parquet", ("ts", "contract", "cost_bp"))
    funding = _r1_rows(reader, _R1_PANEL, "funding.parquet", ("ts", "contract", "funding_rate"))
    newest = max(frame["ts"].max() for frame in (bars, contracts, marks, costs, funding))

    pairs, names = bars["pair"].unique().sort().to_list(), contracts["contract"].to_list()
    _r1_refuse_unknown(contracts["pair"], pairs, f"{_R1_PANEL}/contracts.parquet", f"{dataset}/bars.parquet")
    for name, frame in (("marks", marks), ("costs", costs), ("funding", funding)):
        _r1_refuse_unknown(frame["contract"], names, f"{_R1_PANEL}/{name}.parquet", f"{_R1_PANEL}/contracts.parquet")
    other_hour = marks["ts"].filter(marks["ts"].dt.time() != time(1))
    if len(other_hour):
        raise SubjectError(f"{_R1_PANEL}/marks.parquet: a price stamped {other_hour[0]}, not at 01:00 UTC")
    open_, high, low, close, volume = (
        _r1_grid(bars, "pair", pairs, value, hours=24) for value in ("open", "high", "low", "close", "volume")
    )
    usd = close * volume
    opened, closed = ((contracts[column] - _START.date()).dt.total_days() for column in ("opened", "closed"))
    panel = cr.Panel(
        bars=cr.bars_of(open_, high, low, close, usd),
        usd=usd,
        teaches=np.array([pair not in cr.NOT_COINS for pair in pairs]),
        pair=contracts["pair"].replace_strict(pairs, range(len(pairs)), return_dtype=pl.Int64).to_numpy(),
        opened=opened.to_numpy(),
        closed=closed.fill_null(_STANDS).to_numpy(),
        mark=_r1_grid(marks, "contract", names, "mark", hours=24),
        cost=_r1_grid(costs, "contract", names, "cost_bp", hours=1),
        funding=_r1_grid(funding, "contract", names, "funding_rate", hours=1),
    )
    return panel, names, newest


def _r1_plan(panel: cr.Panel, last: int = _LAST) -> cr.Plan:
    return cr.plan(
        panel, quarters=list(_QUARTERS.values()), learn_from=_QUARTERS["2021Q1"], fits=list(_FITS), first=_FIRST, last=last
    )


def _r1_changed_from(panel: cr.Panel, day: int) -> cr.Panel:
    """`panel` with everything first known after 01:00 UTC on `day` made up: the bars from `day`'s own, the prices from the next
    day's, the costs and the funding from the hour that starts then, and the closings."""
    draw = np.random.default_rng(day)
    noise = lambda x: np.exp(draw.normal(0.0, 0.5, x.shape))
    close, volume, upper, lower, traded = (x.copy() for x in panel.bars)
    usd, mark, cost, funding = (x.copy() for x in (panel.usd, panel.mark, panel.cost, panel.funding))
    hour = 24 * day + 1
    for x, start in ((usd, day), (mark, day + 1), (cost, hour), (upper, day), (lower, day)):
        x[start:] *= noise(x[start:])
    close[day:] += draw.normal(0.0, 0.5, close[day:].shape)
    volume[day:] += draw.normal(0.0, 2.0, volume[day:].shape)
    traded[day:] &= draw.random(traded[day:].shape) < 0.9
    funding[hour:] = draw.normal(0.0, 1e-3, funding[hour:].shape)
    closed = np.where(panel.closed > day, day + 1, panel.closed)
    bars = cr.Bars(close, volume, upper, lower, traded)
    return panel._replace(bars=bars, usd=usd, mark=mark, cost=cost, funding=funding, closed=closed)


def _r1_sees_no_later_day(panel: cr.Panel, plan: cr.Plan) -> bool:
    """Whether everything the trades to each of `_CLOCK_DAYS` rest on stays as it is when all that follows is changed."""
    for day in _CLOCK_DAYS:
        changed = _r1_plan(_r1_changed_from(panel, day), last=day)
        if not all(np.array_equal(a[: day + 1], b, equal_nan=a.dtype.kind == "f") for a, b in zip(plan, changed, strict=True)):
            return False
    return True


def _r1_clock(panel: cr.Panel, names: list[str], listed: np.ndarray) -> tuple[dict[str, int], dict[str, dict[str, float]]]:
    """By quarter, how many coins have a listed day in it whose close can be held against the 01:00 prices of the day and of the two
    after it; and those whose close is not, by the quarter's middle day, nearest the price one hour after it, each with the share of
    its days on which it is, a quarter without any left out."""
    close, price = panel.bars.close[:, panel.pair], np.log(panel.mark)
    apart = np.stack([np.abs(close[:-2] - price[ahead : len(price) - 2 + ahead]) for ahead in range(3)])
    held = listed[:-2] & panel.bars.traded[:-2, panel.pair] & np.isfinite(apart).all(0)
    read, named = {}, {}
    for quarter, days in _TRIAL_DAYS.items():
        coins, off = np.flatnonzero(held[days].any(0)), {}
        for c in coins:
            before, hour_after, day_after = apart[:, days, c][:, held[days, c]]
            if not np.median(hour_after) < min(np.median(before), np.median(day_after)):
                off[names[c]] = float((hour_after < np.minimum(before, day_after)).mean())
        read[quarter] = len(coins)
        if off:
            named[quarter] = off
    return read, named


_R1_CHECK_KEYS = frozenset(
    {
        "listed_per_quarter",
        "learning_per_quarter",
        "contracts_listed",
        "contracts_listed_removed_since",
        "contracts_listed_removed_inside",
        "listed_coin_days",
        "listed_days_without_mark",
        "listed_days_without_bar",
        "listed_hours",
        "listed_hours_own_funding",
        "cost_before_bp_per_quarter",
        "cost_when_traded_bp_per_quarter",
        "not_traded_share_per_quarter",
        "not_traded_share",
        "clock_coins_per_quarter",
        "clock_coins_not_nearest_the_next_price",
        "check_the_list",
        "check_the_clock",
        "check_the_funding",
        "check_the_dates",
    }
)


def _r1_counts(panel: cr.Panel, names: list[str], plan: cr.Plan, newest: datetime) -> dict:
    """What stands on the lists, what its trades cost and how much of its funding is known, each check 1 where it holds. Of the
    prices' moves it tells the clock's counts and shares by quarter alone, and no return."""
    listed, ever = plan.futures, plan.futures.any(0)
    refused = listed & ~plan.allowed
    without_bar = (listed & ~panel.bars.traded[:, panel.pair]).sum(0)
    own_hours = int(np.isfinite(panel.funding).reshape(_DAYS, 24, -1).sum(1)[listed].sum())
    charged = np.where(np.isfinite(panel.cost[1::24]), panel.cost[1::24], cr.UNRECORDED_COST)
    cost_before, cost_when_traded, not_traded = {}, {}, {}
    for quarter, days in _TRIAL_DAYS.items():
        hours = panel.cost[24 * (days.start - cr.LIST_DAYS) : 24 * days.start, listed[days.start]]
        cost_before[quarter] = float(np.nanmean(hours, axis=0).mean())
        cost_when_traded[quarter] = float(charged[days][listed[days] & plan.allowed[days]].mean())
        not_traded[quarter] = float(refused[days].sum() / listed[days].sum())
    on_list = {quarter: int(listed[start].sum()) for quarter, start in _TRIAL_QUARTERS.items()}
    read, named = _r1_clock(panel, names, listed)
    nearest = all(on_list[quarter] < 2 * (coins - len(named.get(quarter, ()))) for quarter, coins in read.items())
    out = {
        "listed_per_quarter": on_list,
        "learning_per_quarter": {quarter: int(plan.learning[start].sum()) for quarter, start in _QUARTERS.items()},
        "contracts_listed": int(ever.sum()),
        "contracts_listed_removed_since": int((ever & (panel.closed < _STANDS)).sum()),
        "contracts_listed_removed_inside": int((ever & (panel.closed < _DAYS)).sum()),
        "listed_coin_days": int(listed.sum()),
        "listed_days_without_mark": int((listed & ~np.isfinite(panel.mark)).sum()),
        "listed_days_without_bar": {names[c]: int(without_bar[c]) for c in np.flatnonzero(without_bar)},
        "listed_hours": 24 * int(listed.sum()),
        "listed_hours_own_funding": own_hours,
        "cost_before_bp_per_quarter": cost_before,
        "cost_when_traded_bp_per_quarter": cost_when_traded,
        "not_traded_share_per_quarter": not_traded,
        "not_traded_share": float(refused.sum() / listed.sum()),
        "clock_coins_per_quarter": read,
        "clock_coins_not_nearest_the_next_price": named,
    }
    return out | {
        "check_the_list": int(out["listed_per_quarter"] == _R1_LISTED and out["learning_per_quarter"] == _R1_LEARNING),
        "check_the_clock": int(nearest and _r1_sees_no_later_day(panel, plan)),
        "check_the_funding": int(own_hours >= _R1_FUNDING_FLOOR * out["listed_hours"]),
        "check_the_dates": int(newest < _END),
    }


def _r1_read(
    subject: str, reader: ObservedReader, dataset: str, window: tuple[str, str] | None, as_of: str | None
) -> tuple[cr.Panel, list[str], cr.Plan, dict]:
    if window is not None or as_of is not None:
        raise SubjectError(
            f"{_b2_over(subject, window)}: it reads two frozen sets whole, never a window or the rolling dataset as of a day: "
            "drop --window and --as-of"
        )
    panel, names, newest = _r1_panel(reader, dataset)
    plan = _r1_plan(panel)
    return panel, names, plan, _r1_counts(panel, names, plan, newest)


def _build_r1_checks(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    return _r1_read("r1-coin-ranking-checks", reader, dataset, window, as_of)[-1]


def _r1_book(panel: cr.Panel, plan: cr.Plan) -> tuple[cr.Book, np.ndarray]:
    """The book over the trial's days and the prices' moves it is paid on."""
    rows = slice(_FIRST, _LAST + 1)
    gone = np.arange(_FIRST, _LAST + 1)[:, None] >= panel.closed
    move = cr.moves(panel.mark)[rows]
    funding = cr.daily_funding(cr.with_stand_in(panel.funding, list(_TRIAL_QUARTERS.values())), _FIRST, _LAST)
    funding[0] = 0.0  # nothing is held before the first trade, and the stand-in leaves an hour before the first quarter unknown
    crossing = cr.crossing_cost(panel.cost[1::24][rows], gone)
    return cr.book(plan.target[rows], plan.allowed[rows], gone, move, funding, crossing), move


_R1_KEYS = _R1_CHECK_KEYS | {
    "days",
    "t_net",
    "net_pct_nav_yr",
    "sd_pct_nav_yr",
    "t_rest",
    "rest_pct_nav_yr",
    "market_pct_yr",
    "slope_per_year",
    "t_rest_turning_slopes",
    "may_be_market_timing",
    "long_pct_nav_yr",
    "short_pct_nav_yr",
    "net_pct_nav_per_year",
    "t_dearer",
    "dearer_pct_nav_yr",
    "t_without_receipts",
    "without_receipts_pct_nav_yr",
    "best_coin_pct_nav_yr",
    "t_without_best_coin",
    "without_best_coin_pct_nav_yr",
    "rank_correlation",
    "worst_day_pct_nav",
    "worst_coin_day_pct_nav",
    "largest_fall_pct_nav",
    "traded_nav_yr",
    "after_tax_pct_nav_yr",
}


def _r1_pct_yr(daily: np.ndarray) -> float:
    return float(100 * PPY_DAILY * daily.mean())


def _r1_side(b: cr.Book, side: int) -> dict[str, float]:
    """In % of NAV a year, what is paid negative."""
    paid = {"fee": cr.FEE * b.traded, "crossing": b.crossing, "funding": b.funding}
    parts = {"price": b.price[:, side].sum(-1)} | {name: -x[:, side].sum(-1) for name, x in paid.items()}
    return {name: _r1_pct_yr(daily) for name, daily in (parts | {"net": sum(parts.values())}).items()}


def _r1_results(panel: cr.Panel, names: list[str], plan: cr.Plan) -> dict:
    rows = slice(_FIRST, _LAST + 1)
    b, move = _r1_book(panel, plan)
    coins = cr.net_by_coin(b)
    net = coins.sum(-1)
    market = cr.list_average(move, plan.futures[rows], np.isfinite(panel.mark[rows]))
    rest, slopes = cr.without_market(net, market, _YEARS)
    turning = cr.t_value(cr.without_market(net, market, _YEARS, turning=(20, 60))[0])
    dearer = cr.net_by_coin(b, stress=1.5).sum(-1)
    without_receipts = cr.net_by_coin(b, receipts=False).sum(-1)
    best = int(coins.sum(0).argmax())
    without_best = net - coins[:, best]
    years = {str(year): _YEARS == year for year in np.unique(_YEARS)}
    return {
        "days": len(net),
        "t_net": cr.t_value(net),
        "net_pct_nav_yr": _r1_pct_yr(net),
        "sd_pct_nav_yr": float(100 * net.std() * np.sqrt(PPY_DAILY)),
        "t_rest": cr.t_value(rest),
        "rest_pct_nav_yr": _r1_pct_yr(rest),
        "market_pct_yr": _r1_pct_yr(market),
        "slope_per_year": {year: float(slope) for year, slope in zip(years, slopes, strict=True)},
        "t_rest_turning_slopes": turning,
        "may_be_market_timing": int(turning <= _R1_LINE),
        "long_pct_nav_yr": _r1_side(b, 0),
        "short_pct_nav_yr": _r1_side(b, 1),
        "net_pct_nav_per_year": {year: float(100 * net[days].sum()) for year, days in years.items()},
        "t_dearer": cr.t_value(dearer),
        "dearer_pct_nav_yr": _r1_pct_yr(dearer),
        "t_without_receipts": cr.t_value(without_receipts),
        "without_receipts_pct_nav_yr": _r1_pct_yr(without_receipts),
        "best_coin_pct_nav_yr": {names[best]: _r1_pct_yr(coins[:, best])},
        "t_without_best_coin": cr.t_value(without_best),
        "without_best_coin_pct_nav_yr": _r1_pct_yr(without_best),
        "rank_correlation": cr.rank_correlation(plan.forecast, panel.bars, panel.pair, _FIRST),
        "worst_day_pct_nav": float(100 * net.min()),
        "worst_coin_day_pct_nav": float(100 * coins.min()),
        "largest_fall_pct_nav": 100 * cr.largest_fall(net),
        "traded_nav_yr": float(PPY_DAILY * b.traded.sum() / len(net)),
        "after_tax_pct_nav_yr": {
            name: float(100 * PPY_DAILY / len(net) * (net.sum() - cr.tax(net, _YEARS, rate))) for name, rate in _R1_TAX.items()
        },
    }


def _r1_verdict(m: dict) -> str:
    """Both conditions hold: `park`, since a pass opens a forward reading and adopts nothing."""
    return "park" if m["t_net"] > _R1_LINE and m["t_rest"] > _R1_LINE else "reject"


def _build_r1(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    panel, names, plan, counts = _r1_read("r1-coin-ranking", reader, dataset, window, as_of)
    for key in sorted(counts):
        if key.startswith("check_") and not counts[key]:
            raise SubjectError(f"a check of the inputs fails: {key.removeprefix('check_').replace('_', ' ')}")
    return counts | _r1_results(panel, names, plan)


R1_SUBJECTS: dict[str, Subject] = {
    # No assets: the two sets' files stand under names of their own, so `required_relpaths` asks for none.
    "r1-coin-ranking-checks": Subject(
        "r1-coin-ranking-checks",
        (1440,),
        (),
        _build_r1_checks,
        spec=_SPEC,
        metric_keys=_R1_CHECK_KEYS,
    ),
    "r1-coin-ranking": Subject(
        "r1-coin-ranking",
        (1440,),
        (),
        _build_r1,
        spec=_SPEC,
        metric_keys=_R1_KEYS,
        verdict=_r1_verdict,
        no_verdict="instrument finding: a check of the inputs fails; no verdict, no trial spent",
        family="R1",
        n_trials=_R1_N_TRIALS,
    ),
}
