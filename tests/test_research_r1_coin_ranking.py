from __future__ import annotations

import math
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from cli.__main__ import app
from cli.alpha import coin_ranking as cr
from cli.registry.observed import ObservedReader
from cli.research import subjects, subjects_r1
from tests.ranking_fixtures import ranking_dataset
from tests.research_fixtures import _anchor, _as_trial, _block_and_metrics, _kept, _log_lines, runner

CHECKS, TRIAL = "r1-coin-ranking-checks", "r1-coin-ranking"
_DOCS = Path(__file__).parents[1] / "docs"
_LAST_STAMP = datetime(2026, 3, 31, 23, tzinfo=UTC)


def _row(day: str) -> int:
    return (date.fromisoformat(day) - date(2020, 10, 1)).days


# Each quarter of the trial, its first day and the day after its last.
_STARTS = [_row(f"{year}-{month:02d}-01") for year in range(2023, 2027) for month in (1, 4, 7, 10)][3:14]
_SPANS = dict(zip(["2023Q4", *(f"{year}Q{q}" for year in (2024, 2025) for q in (1, 2, 3, 4)), "2026Q1"], zip(_STARTS, _STARTS[1:])))
_FIRST, _DAYS = _STARTS[0], 913
# The rows of each calendar year among the trial's days.
_YEARS = {"2023": slice(0, 92), "2024": slice(92, 458), "2025": slice(458, 823), "2026": slice(823, 913)}


def _same(a, b, atol=1e-12):
    np.testing.assert_allclose(a, b, rtol=0, atol=atol)


@pytest.fixture(scope="module")
def root(tmp_path_factory) -> Path:
    return ranking_dataset(tmp_path_factory.mktemp("ranking"))


@pytest.fixture(scope="module")
def read(root) -> tuple[cr.Panel, list[str], cr.Plan]:
    panel, names, newest = subjects_r1._r1_panel(ObservedReader(root), "ohlc-test")
    assert newest == _LAST_STAMP
    return panel, names, subjects_r1._r1_plan(panel)


@pytest.fixture(scope="module")
def trial(read) -> tuple[cr.Book, dict]:
    panel, names, plan = read
    return subjects_r1._r1_book(panel, plan)[0], subjects_r1._r1_results(panel, names, plan)


def _counts(panel: cr.Panel, names: list[str], plan: cr.Plan) -> dict:
    return subjects_r1._r1_counts(panel, names, plan, _LAST_STAMP)


def _a_day_early(bars: cr.Bars) -> cr.Bars:
    return cr.Bars(*(np.roll(x, -1, axis=0) for x in bars))


def _shares(panel: cr.Panel, names: list[str], plan: cr.Plan, quarter: str) -> dict[str, float]:
    """Of each coin with a listed day in `quarter` that has a bar and the 01:00 prices of the day and the two after it, the share of
    those days whose close is nearest the second price."""
    (start, end), out = _SPANS[quarter], {}
    for coin, column in enumerate(panel.pair):
        nearest = []
        for day in start + np.flatnonzero(plan.futures[start:end, coin]):
            prices = panel.mark[day : day + 3, coin]
            if len(prices) < 3 or np.isnan(prices).any() or not panel.bars.traded[day, column]:
                continue
            same, following, last = (abs(panel.bars.close[day, column] - math.log(price)) for price in prices)
            nearest.append(following < same and following < last)
        if nearest:
            out[names[coin]] = sum(nearest) / len(nearest)
    return out


def test_the_calendar_is_the_specs(monkeypatch):
    years = subjects_r1._YEARS
    assert len(years) == subjects_r1._DAYS - subjects_r1._FIRST == 913
    assert [int((years == year).sum()) for year in (2023, 2024, 2025, 2026)] == [92, 366, 365, 90]
    assert subjects_r1._CLOCK_DAYS == tuple(_row(day) for day in ("2023-11-10", "2025-01-01", "2025-08-14"))
    monkeypatch.setattr(cr, "plan", lambda panel, **given: (panel, given))
    quarters = [_row(f"{year}-{month:02d}-01") for year in range(2021, 2027) for month in (1, 4, 7, 10)][:21]
    assert subjects_r1._r1_plan("the panel") == (
        "the panel",
        {
            "quarters": quarters,
            "learn_from": _row("2021-01-01"),
            "fits": [_row(day) for day in ("2023-10-01", "2024-01-01", "2025-01-01", "2026-01-01")],
            "first": _row("2023-10-01"),
            "last": _row("2026-03-31"),
        },
    )


def test_the_panel_stands_in_the_order_of_the_names_whatever_the_files_order(root, read):
    panel, names, _ = read
    for path, column in (("kraken-futures-panel/contracts.parquet", "contract"), ("ohlc-test/bars.parquet", "pair")):
        order = pl.read_parquet(root / path)[column].unique(maintain_order=True)
        assert order.to_list() != order.sort().to_list()
    assert names == [f"PF_C{j:03d}USD" for j in range(126)]
    assert panel.pair.tolist() == list(range(1, 127))
    assert panel.teaches.tolist() == [False] + [True] * 126


def test_the_panel_reads_the_bars_the_01_00_price_the_hours_and_the_dates(root, read):
    panel = read[0]
    bars = pl.read_parquet(root / "ohlc-test/bars.parquet").filter(pl.col("pair") == "C042").tail(20)
    assert bars["ts"][-1] == datetime(2026, 3, 31, tzinfo=UTC)
    for day, (open_, high, low, close, volume) in zip(
        range(_row("2026-03-12"), _row("2026-04-01")),
        bars.select("open", "high", "low", "close", "volume").iter_rows(),
        strict=True,
    ):
        got = [x[day, 43] for x in (panel.bars.upper, panel.bars.lower, panel.bars.close, panel.bars.volume, panel.usd)]
        usd = close * volume
        _same(got[:4], [math.log(high / max(open_, close)), math.log(min(open_, close) / low), math.log(close), math.log1p(usd)])
        assert got[4] == pytest.approx(usd, rel=1e-12) and panel.bars.traded[day, 43]

    start = datetime(2020, 10, 1, tzinfo=UTC)
    for name, value, held in (("costs", "cost_bp", panel.cost), ("funding", "funding_rate", panel.funding)):
        told = pl.read_parquet(root / f"kraken-futures-panel/{name}.parquet").filter(pl.col("contract") == "PF_C042USD").tail(20)
        for ts, number in told.select("ts", value).iter_rows():
            assert held[(ts - start) // timedelta(hours=1), 42] == number
    told = pl.read_parquet(root / "kraken-futures-panel/marks.parquet").filter(pl.col("contract") == "PF_C042USD").tail(20)
    for ts, price in told.select("ts", "mark").iter_rows():
        assert ts.hour == 1 and panel.mark[(ts - start) // timedelta(days=1), 42] == price
    assert np.isnan(panel.cost[-1]).all() and np.isfinite(panel.funding[-1, 42])

    assert panel.opened[[0, 100]].tolist() == [_row("2022-07-04"), _row("2023-12-05")]
    assert panel.closed[3] == _row("2024-08-20") and (np.delete(panel.closed, 3) >= _row("2026-04-01")).all()


def test_a_panel_file_without_a_column_it_needs_is_refused_by_the_files_name(tmp_path):
    root = ranking_dataset(tmp_path)
    path = root / "kraken-futures-panel" / "marks.parquet"
    pl.read_parquet(path).drop("mark").write_parquet(path)
    with pytest.raises(subjects_r1.SubjectError, match=r"^kraken-futures-panel/marks\.parquet: "):
        subjects_r1._r1_panel(ObservedReader(root), "ohlc-test")


def _moved(frame: pl.DataFrame, hours: int) -> pl.DataFrame:
    return pl.concat([frame, frame[-1:].with_columns(pl.col("ts") + timedelta(hours=hours))])


def _another_contract(frame: pl.DataFrame) -> pl.DataFrame:
    return pl.concat([frame, frame[-1:].with_columns(contract=pl.lit("PF_C126USD"))])


@pytest.mark.parametrize(
    ("spoilt", "spoil", "message"),
    [
        (
            "kraken-futures-panel/marks.parquet",
            lambda frame: _moved(frame, 1),
            "kraken-futures-panel/marks.parquet: a price stamped 2026-03-31 02:00:00+00:00, not at 01:00 UTC",
        ),
        (
            "kraken-futures-panel/marks.parquet",
            lambda frame: _moved(frame, -1),
            "kraken-futures-panel/marks.parquet: a price stamped 2026-03-31 00:00:00+00:00, not at 01:00 UTC",
        ),
        (
            "ohlc-test/bars.parquet",
            lambda frame: frame.filter(pl.col("pair") != "C042"),
            "kraken-futures-panel/contracts.parquet: the pair C042 is not in ohlc-test/bars.parquet",
        ),
        *(
            (
                f"kraken-futures-panel/{name}.parquet",
                _another_contract,
                f"kraken-futures-panel/{name}.parquet: the contract PF_C126USD is not in kraken-futures-panel/contracts.parquet",
            )
            for name in ("marks", "costs", "funding")
        ),
    ],
    ids=["mark-at-02", "mark-at-00", "pair-without-a-bar", "unknown-in-marks", "unknown-in-costs", "unknown-in-funding"],
)
def test_a_mark_of_another_hour_and_a_name_no_file_knows_are_refused_by_the_files_name(tmp_path, spoilt, spoil, message):
    root = ranking_dataset(tmp_path)
    spoil(pl.read_parquet(root / spoilt)).write_parquet(root / spoilt)
    with pytest.raises(subjects_r1.SubjectError) as refused:
        subjects_r1._r1_panel(ObservedReader(root), "ohlc-test")
    assert str(refused.value) == message


def test_a_row_off_the_calendar_moves_the_newest_stamp_and_nothing_else(tmp_path, read):
    root = ranking_dataset(tmp_path)
    # Neither has a row on 2026-03-31, where one stamped the day before the first would land if it counted from the end.
    for path, name, hour in (("ohlc-test/bars.parquet", "C007", 0), ("kraken-futures-panel/marks.parquet", "PF_C003USD", 1)):
        frame = pl.read_parquet(root / path)
        one = frame.filter(pl.nth(1) == name)[:1]
        early, late = (one.with_columns(ts=pl.lit(datetime(*day, hour, tzinfo=UTC))) for day in ((2020, 9, 30), (2026, 4, 1)))
        pl.concat([early, frame, late]).write_parquet(root / path)
    panel, names, newest = subjects_r1._r1_panel(ObservedReader(root), "ohlc-test")
    assert newest == datetime(2026, 4, 1, 1, tzinfo=UTC) and names == read[1]
    for got, want in zip((*panel.bars, *panel[1:]), (*read[0].bars, *read[0][1:]), strict=True):
        assert np.array_equal(got, want, equal_nan=got.dtype.kind == "f")


@pytest.mark.parametrize(
    ("window", "as_of", "opens"),
    [
        (("2024-01-01", "2024-02-01"), None, f"{CHECKS} over the window 2024-01-01 .. 2024-02-01: "),
        (None, "2026-03-31", f"{CHECKS} over the full history: "),
    ],
    ids=["window", "as-of"],
)
def test_a_window_and_an_as_of_day_are_refused_before_any_read(window, as_of, opens):
    with pytest.raises(subjects_r1.SubjectError) as refused:
        subjects.SUBJECTS[CHECKS].build(None, "ohlc-test", window, as_of=as_of)
    assert str(refused.value).startswith(opens) and str(refused.value).endswith("drop --window and --as-of")


def test_no_one_trades_or_ranks_a_coin_that_is_gone_frozen_or_without_a_bar(read):
    _, _, plan = read
    ranked = np.isfinite(plan.forecast)
    closes = _row("2024-08-20")
    assert plan.futures[closes - 1, 3] and ranked[closes - 1, 3]
    for x in (plan.futures, ranked, plan.target != 0, plan.allowed):
        assert not x[closes:, 3].any()
    # It stands at one price from 2024-11-04 to 2024-12-03 and has none on the ten days after.
    still = slice(_row("2024-11-05"), _row("2024-12-14"))
    assert ranked[still, 5].all() and not plan.allowed[still, 5].any()
    silent = _row("2026-01-01")
    assert ranked[silent, 7] and not ranked[silent + 1 :, 7].any() and plan.futures[silent:, 7].all()


def test_the_checks_print_counts_and_costs_and_never_reach_a_return(root, read, monkeypatch):
    for name in ("book", "moves", "net_by_coin", "t_value", "list_average", "rank_correlation", "daily_funding"):
        monkeypatch.setattr(cr, name, lambda *args, name=name, **kwargs: pytest.fail(f"the checks reach {name}"))
    out = subjects.SUBJECTS[CHECKS].build(ObservedReader(root), "ohlc-test", None)
    assert set(out) == subjects.SUBJECTS[CHECKS].metric_keys
    assert {key: value for key, value in out.items() if key.startswith("check_")} == dict.fromkeys(
        ("check_the_list", "check_the_clock", "check_the_funding", "check_the_dates"), 1
    )

    spec = (_DOCS / "specs/00180-coin-ranking-trial-design.md").read_text(encoding="utf-8")
    assert out["listed_per_quarter"] == {q: int(n) for q, n in re.findall(r"^\| (\d{4}Q\d) \| (\d+) \|", spec, re.M)}
    page = (_DOCS / "reference/derivations/coin-ranking-checks.md").read_text(encoding="utf-8")
    lengths = re.search(r"learning list's length by quarter, 2021Q1 to 2026Q1: ([\d, ]+)\.", page)[1]
    assert list(out["learning_per_quarter"].values()) == [int(n) for n in lengths.split(", ")]
    assert (len(out["listed_per_quarter"]), len(out["learning_per_quarter"])) == (10, 21)

    assert out["contracts_listed"] == 125
    assert (out["contracts_listed_removed_since"], out["contracts_listed_removed_inside"]) == (1, 1)
    assert (out["listed_coin_days"], out["listed_hours"], out["listed_hours_own_funding"]) == (98831, 2371944, 2371464)
    assert out["listed_days_without_mark"] == 10 and out["listed_days_without_bar"] == {"PF_C007USD": 90}

    panel, names, plan = read
    assert out["clock_coins_per_quarter"] == {quarter: len(_shares(panel, names, plan, quarter)) for quarter in _SPANS}
    assert out["clock_coins_not_nearest_the_next_price"] == {}
    refused_in_all = days_in_all = 0
    for quarter, (start, end) in _SPANS.items():
        means = []
        for coin in np.flatnonzero(plan.futures[start]):
            hours = [cost for cost in panel.cost[24 * (start - 90) : 24 * start, coin].tolist() if not math.isnan(cost)]
            means.append(math.fsum(hours) / len(hours))
        charged, refused = [], 0
        for day, coin in zip(*np.nonzero(plan.futures[start:end])):
            if plan.allowed[start + day, coin]:
                cost = float(panel.cost[24 * (start + day) + 1, coin])
                charged.append(40.0 if math.isnan(cost) else cost)
            else:
                refused += 1
        assert out["cost_before_bp_per_quarter"][quarter] == pytest.approx(math.fsum(means) / len(means), rel=1e-12)
        assert out["cost_when_traded_bp_per_quarter"][quarter] == pytest.approx(math.fsum(charged) / len(charged), rel=1e-12)
        assert out["not_traded_share_per_quarter"][quarter] == pytest.approx(refused / (refused + len(charged)), rel=1e-12)
        refused_in_all, days_in_all = refused_in_all + refused, days_in_all + refused + len(charged)
    assert days_in_all == 98831 and out["not_traded_share"] == pytest.approx(refused_in_all / days_in_all, rel=1e-12)


def test_a_contract_that_closes_after_the_trial_counts_as_removed_since_and_not_inside_it(read, monkeypatch):
    panel, names, plan = read
    closed = panel.closed.copy()
    closed[10] = _row("2026-04-01")
    monkeypatch.setattr(subjects_r1, "_r1_sees_no_later_day", lambda *args: True)
    out = _counts(panel._replace(closed=closed), names, plan)
    assert (out["contracts_listed_removed_since"], out["contracts_listed_removed_inside"]) == (2, 1)


def test_the_clock_sees_a_bar_used_one_day_early(read, monkeypatch):
    panel, names, _ = read
    forecasts = cr.forecasts
    monkeypatch.setattr(cr, "forecasts", lambda bars, *args, **kwargs: forecasts(_a_day_early(bars), *args, **kwargs))
    out = _counts(panel, names, subjects_r1._r1_plan(panel))
    assert out["clock_coins_not_nearest_the_next_price"] == {} and out["check_the_clock"] == 0


def test_the_clocks_change_takes_all_that_follows_a_day_and_nothing_before_it(read):
    panel, day = read[0], _row("2025-01-01")
    changed = subjects_r1._r1_changed_from(panel, day)
    hour = 24 * day + 1
    starts = {"usd": day, "mark": day + 1, "cost": hour, "funding": hour}
    parts = [(getattr(panel, name), getattr(changed, name), start) for name, start in starts.items()]
    parts += [(was, now, day) for was, now in zip(panel.bars, changed.bars, strict=True)]
    for was, now, start in parts:
        np.testing.assert_array_equal(now[:start], was[:start])
        told = np.isfinite(was[start:]) & (was[start:] != 0)
        moved = now[start:] != was[start:]
        assert moved[0][told[0]].any() and moved[told].mean() > (0.05 if was.dtype == bool else 0.9)
    later = panel.closed > day
    assert later.any() and (changed.closed[later] == day + 1).all() and (changed.closed == panel.closed)[~later].all()


@pytest.mark.parametrize("reads", ["cost", "price"])
@pytest.mark.parametrize("day", ["2023-11-10", "2025-01-01", "2025-08-14"])
def test_the_clock_sees_one_day_whose_permits_read_the_day_after(read, monkeypatch, day, reads):
    panel, day, made = read[0], _row(day), cr.plan

    def ahead(panel: cr.Panel, **given) -> cr.Plan:
        out = made(panel, **given)
        if day >= len(out.allowed):
            return out
        allowed, (price, after) = out.allowed.copy(), panel.mark[day : day + 2]
        allowed[day] &= panel.cost[24 * (day + 1)] <= 40 if reads == "cost" else np.isfinite(after) & (after != price)
        return out._replace(allowed=allowed)

    monkeypatch.setattr(cr, "plan", ahead)
    assert not subjects_r1._r1_sees_no_later_day(panel, subjects_r1._r1_plan(panel))


def test_the_clock_sees_bars_that_stand_a_day_early_in_the_panel(read):
    panel, names, _ = read
    early = panel._replace(bars=_a_day_early(panel.bars), usd=np.roll(panel.usd, -1, axis=0))
    plan = subjects_r1._r1_plan(early)
    assert subjects_r1._r1_sees_no_later_day(early, plan)
    out = _counts(early, names, plan)
    shares = {quarter: _shares(early, names, plan, quarter) for quarter in _SPANS}
    assert out["clock_coins_per_quarter"] == {quarter: len(coins) for quarter, coins in shares.items()}
    assert out["clock_coins_not_nearest_the_next_price"] == {quarter: pytest.approx(coins) for quarter, coins in shares.items()}
    assert min(out["clock_coins_per_quarter"].values()) > 80 and out["check_the_clock"] == 0


def test_the_clock_sees_one_quarter_of_bars_that_stand_a_day_early(read):
    panel, names, _ = read
    days = slice(*_SPANS["2024Q2"])
    bars, usd = cr.Bars(*(x.copy() for x in panel.bars)), panel.usd.copy()
    for x, early in zip((*bars, usd), (*_a_day_early(panel.bars), np.roll(panel.usd, -1, axis=0)), strict=True):
        x[days] = early[days]
    stretch = panel._replace(bars=bars, usd=usd)
    plan = subjects_r1._r1_plan(stretch)
    assert subjects_r1._r1_sees_no_later_day(stretch, plan)
    out = _counts(stretch, names, plan)
    assert out["clock_coins_not_nearest_the_next_price"] == {"2024Q2": pytest.approx(_shares(stretch, names, plan, "2024Q2"))}
    assert out["clock_coins_per_quarter"]["2024Q2"] == 103 and out["check_the_clock"] == 0


@pytest.mark.parametrize(("late", "holds"), [(42, 1), (43, 0)])
def test_the_clock_fails_in_a_quarter_that_names_half_its_coins(read, late, holds):
    panel, names, plan = read
    start, end = _SPANS["2023Q4"]
    coins = np.flatnonzero(plan.futures[start])[:late]
    mark = panel.mark.copy()
    mark[start:end, coins] = panel.mark[start - 1 : end - 1, coins]
    late_prices = panel._replace(mark=mark)
    out = _counts(late_prices, names, subjects_r1._r1_plan(late_prices))
    assert out["clock_coins_per_quarter"]["2023Q4"] == 86
    named = out["clock_coins_not_nearest_the_next_price"]
    assert list(named) == ["2023Q4"] and sorted(named["2023Q4"]) == [names[coin] for coin in coins]
    assert out["check_the_clock"] == holds


def test_the_clock_goes_by_the_middle_day_and_not_by_one_wild_price(read):
    panel, names, _ = read
    mark = panel.mark.copy()
    # The day after the quarter's last, which the closes of the last two days are held against and no day's own price is.
    mark[_SPANS["2024Q2"][1]] *= math.exp(50)
    wild = panel._replace(mark=mark)
    out = _counts(wild, names, subjects_r1._r1_plan(wild))
    assert out["clock_coins_not_nearest_the_next_price"] == {} and out["check_the_clock"] == 1


@pytest.mark.parametrize(("left", "holds"), [(55, 1), (54, 0)])
def test_the_clock_fails_in_a_quarter_that_reads_no_more_than_half_its_list(read, left, holds):
    panel, names, plan = read
    start, end = _SPANS["2025Q3"]
    mark = panel.mark.copy()
    mark[start:end, np.flatnonzero(plan.futures[start])[left:]] = math.nan
    gaps = panel._replace(mark=mark)
    out = _counts(gaps, names, subjects_r1._r1_plan(gaps))
    assert (out["listed_per_quarter"]["2025Q3"], out["clock_coins_per_quarter"]["2025Q3"]) == (108, left)
    assert out["clock_coins_not_nearest_the_next_price"] == {} and out["check_the_clock"] == holds


def test_a_trade_pays_the_cost_of_its_own_hour_and_a_position_the_move_and_funding_of_the_day_before_it(read, trial):
    (panel, _, plan), book = read, trial[0]
    move = lambda day, coin: panel.mark[day, coin] / panel.mark[day - 1, coin] - 1
    for row in (1, 300, 912):
        day = _FIRST + row
        traded, held = np.argwhere(book.traded[row] > 0), np.argwhere(book.price[row] != 0)
        assert len(traded) and len(held)
        for side, coin in traded:
            cost = panel.cost[24 * day + 1, coin]
            paid = book.traded[row, side, coin] * (40.0 if math.isnan(cost) else cost) / 1e4
            assert book.crossing[row, side, coin] == pytest.approx(paid, rel=1e-12)
        for side, coin in held:
            hours = math.fsum(panel.funding[24 * (day - 1) + 1 : 24 * day + 1, coin])
            ratio = book.funding[row, side, coin] / book.price[row, side, coin]
            assert ratio == pytest.approx(hours / move(day, coin), rel=1e-9)

    start, end = _SPANS["2024Q1"]
    known = [rate for rate in panel.funding[24 * start : 24 * end, 60].tolist() if not math.isnan(rate)]
    assert len(known) == 24 * (91 - 20)
    for day in range(_row("2024-03-02"), _row("2024-03-21")):
        assert np.isnan(panel.funding[24 * (day - 1) + 1 : 24 * day + 1, 60]).all()
        price, paid = (x[day - _FIRST, :, 60].sum() for x in (book.price, book.funding))
        assert price != 0 and paid / price == pytest.approx(24 * math.fsum(known) / len(known) / move(day, 60), rel=1e-9)

    closes = _row("2024-08-20")
    row, moved = closes - _FIRST, move(closes, 3)
    held = np.abs(book.price[row, :, 3] / moved)
    assert held.any()
    _same(book.traded[row, :, 3], held * (1 + moved))
    _same(book.crossing[row, :, 3], book.traded[row, :, 3] * 0.0040)
    assert not book.traded[row + 1 :, :, 3].any() and not book.price[row + 1 :, :, 3].any()

    # Over the first seven days each trade fills an empty sleeve, so it is the plan's order of that very day where it may be made.
    week = slice(_FIRST, _FIRST + 7)
    wanted = np.stack([np.maximum(plan.target[week], 0), np.maximum(-plan.target[week], 0)], axis=1)
    _same(book.traded[:7], wanted * plan.allowed[week][:, None] * 0.4 / 7)
    days = np.arange(_FIRST, _FIRST + _DAYS - 1)
    refused = ~plan.allowed[days] & (days[:, None] < panel.closed)
    assert refused.any() and not book.traded[:-1].sum(1)[refused].any()


def _leaves(x) -> list:
    return [leaf for value in x.values() for leaf in _leaves(value)] if isinstance(x, dict) else [x]


def _pct_yr(daily) -> float:
    return math.fsum(daily) / _DAYS * 365 * 100


def test_the_record_is_the_books_own_sums(read, trial):
    panel, names, plan = read
    book, out = trial
    assert all(type(number) in (int, float) and math.isfinite(number) for number in _leaves(out))
    coins = cr.net_by_coin(book)
    net, best = coins.sum(1), int(np.argmax([math.fsum(coin) for coin in coins.T]))
    runs = {
        "net": net,
        "dearer": cr.net_by_coin(book, stress=1.5).sum(1),
        "without_receipts": cr.net_by_coin(book, receipts=False).sum(1),
        "without_best_coin": np.delete(coins, best, axis=1).sum(1),
    }
    for name, daily in runs.items():
        assert out[f"t_{name}"] == pytest.approx(cr.t_value(daily), rel=1e-9)
        assert out[f"{name}_pct_nav_yr"] == pytest.approx(_pct_yr(daily), rel=1e-9)
    assert out["best_coin_pct_nav_yr"] == {names[best]: pytest.approx(_pct_yr(coins[:, best]), rel=1e-9)}

    parts = {"price": book.price, "fee": -5e-4 * book.traded, "crossing": -book.crossing, "funding": -book.funding}
    for side, name in enumerate(("long", "short")):
        want = {part: _pct_yr(x[:, side].sum(1)) for part, x in parts.items()}
        assert out[f"{name}_pct_nav_yr"] == pytest.approx(want | {"net": math.fsum(want.values())}, rel=1e-9)
    sides = out["long_pct_nav_yr"]["net"] + out["short_pct_nav_yr"]["net"]
    assert sides == pytest.approx(out["net_pct_nav_yr"], rel=1e-9)

    assert out["days"] == _DAYS
    per_year = {year: 100 * math.fsum(net[rows]) for year, rows in _YEARS.items()}
    assert out["net_pct_nav_per_year"] == pytest.approx(per_year, rel=1e-9)
    squares = [(day - math.fsum(net) / _DAYS) ** 2 for day in net]
    assert out["sd_pct_nav_yr"] == pytest.approx(100 * math.sqrt(math.fsum(squares) / _DAYS * 365), rel=1e-9)
    assert out["worst_day_pct_nav"] == pytest.approx(100 * min(net.tolist()), rel=1e-9)
    assert out["worst_coin_day_pct_nav"] == pytest.approx(100 * min(coins.ravel().tolist()), rel=1e-9)
    total = peak = fall = 0.0
    for day in net:
        total += day
        peak = max(peak, total)
        fall = max(fall, peak - total)
    assert out["largest_fall_pct_nav"] == pytest.approx(100 * fall, rel=1e-9)
    assert out["traded_nav_yr"] == pytest.approx(math.fsum(book.traded.ravel()) / _DAYS * 365, rel=1e-9)

    # The forecast of day `d` against the move from the close of the day before to the one five days on.
    close, there = panel.bars.close[:, panel.pair], panel.bars.traded[:, panel.pair]
    daily = []
    for day in range(_FIRST, _FIRST + _DAYS - 4):
        coin = np.flatnonzero(np.isfinite(plan.forecast[day]) & there[day - 1] & there[day + 4])
        ranks = [np.argsort(np.argsort(x[coin])) for x in (plan.forecast[day], close[day + 4] - close[day - 1])]
        daily.append(np.corrcoef(*ranks)[0, 1])
    assert out["rank_correlation"] == pytest.approx(math.fsum(daily) / len(daily), rel=1e-9)

    assert not book.price[0].any() and not book.funding[0].any()
    assert net[0] == pytest.approx(-(5e-4 * book.traded[0] + book.crossing[0]).sum(), rel=1e-12)
    assert book.traded[0].sum() == pytest.approx(0.8 / 7, rel=0.02) and book.traded[-1].sum() == pytest.approx(0.8, rel=0.02)


def test_the_second_value_is_what_a_slope_a_year_on_the_average_of_the_day_befores_list_leaves(read, trial):
    panel, _, plan = read
    book, out = trial
    net = cr.net_by_coin(book).sum(1)
    market = [0.0]
    for day in range(_FIRST + 1, _FIRST + _DAYS):
        prices = [panel.mark[day - 1 : day + 1, coin].tolist() for coin in np.flatnonzero(plan.futures[day - 1])]
        moved = [after / before - 1 for before, after in prices if not math.isnan(before + after)]
        market.append(math.fsum(moved) / len(moved))
    columns = [np.ones(_DAYS)]
    for rows in _YEARS.values():
        column = np.zeros(_DAYS)
        column[rows] = market[rows]
        columns.append(column)
    past = [[math.fsum(market[max(0, day - span) : day]) for day in range(_DAYS)] for span in (20, 60)]

    def left(columns: list) -> tuple[np.ndarray, np.ndarray]:
        x = np.column_stack(columns)
        fit = np.linalg.lstsq(x, net)[0]
        return net - x[:, 1:] @ fit[1:], fit[1:5]

    rest, slopes = left(columns)
    assert out["t_rest"] == pytest.approx(cr.t_value(rest), rel=1e-7)
    assert out["rest_pct_nav_yr"] == pytest.approx(_pct_yr(rest), rel=1e-7)
    assert out["market_pct_yr"] == pytest.approx(_pct_yr(market), rel=1e-9)
    assert out["slope_per_year"] == pytest.approx(dict(zip(_YEARS, slopes, strict=True)), rel=1e-7)
    turning = cr.t_value(left([*columns, *(np.multiply(market, sums) for sums in past)])[0])
    assert out["t_rest_turning_slopes"] == pytest.approx(turning, rel=1e-7)
    assert turning < 1.645 and out["may_be_market_timing"] == 1


def test_a_years_gain_is_taxed_less_the_losses_before_it_and_a_steady_gain_is_no_market_timing(read, monkeypatch):
    panel, names, plan = read
    daily = np.concatenate([np.full(n, gain / 100 / n) for n, gain in ((92, -5), (366, 30), (365, 10), (45, 3), (45, -6))])
    coins = np.tile(daily[:, None] / len(names), len(names))
    monkeypatch.setattr(cr, "net_by_coin", lambda book, **kwargs: coins)
    out = subjects_r1._r1_results(panel, names, plan)
    # The loss of 5 is set against the 30, so 25 and 10 are taxed; the 3 is gone by the end of its year.
    assert out["after_tax_pct_nav_yr"] == {
        name: pytest.approx((32 - 35 * rate) * 365 / 913, rel=1e-9) for name, rate in (("flat", 0.26375), ("top", 0.47475))
    }
    assert out["t_rest_turning_slopes"] > 1.645 and out["may_be_market_timing"] == 0


def test_a_second_value_just_under_the_line_may_be_market_timing_and_one_just_above_it_not(read, monkeypatch):
    panel, names, plan = read
    net_by_coin = cr.net_by_coin
    # A gain that is the same on every day moves the value and leaves the slopes and the error as they are.
    for gain, least, most, mark in ((3.6e-4, 1.5, 1.645, 1), (3.7e-4, 1.645, 1.8, 0)):
        monkeypatch.setattr(cr, "net_by_coin", lambda book, gain=gain, **run: net_by_coin(book, **run) + gain / len(names))
        out = subjects_r1._r1_results(panel, names, plan)
        assert least < out["t_rest_turning_slopes"] < most and out["may_be_market_timing"] == mark


@pytest.mark.parametrize(
    ("t_net", "t_rest", "verdict"),
    [(1.646, 1.646, "park"), (1.645, 1.646, "reject"), (1.646, 1.645, "reject"), (-2.0, 3.0, "reject")],
)
def test_the_verdict_takes_both_conditions_above_the_line(t_net, t_rest, verdict):
    assert subjects.SUBJECTS[TRIAL].verdict({"t_net": t_net, "t_rest": t_rest}) == verdict


def _eval_trial(tmp_path: Path):
    args = ["research", "eval", "--subject", TRIAL, "--dataset", "ohlc-test", *_as_trial(TRIAL, tmp_path)]
    return runner.invoke(app, args)


def _of_one(column: str, name: str, value: str, factor: float):
    """`value` of the rows of `name` times `factor`."""
    theirs = pl.when(pl.col(column) == name).then(factor).otherwise(1.0)
    return lambda frame: frame.with_columns(pl.col(value) * theirs)


def _a_row_on_the_day_after_the_last(frame: pl.DataFrame) -> pl.DataFrame:
    return pl.concat([frame, frame[-1:].with_columns(ts=pl.lit(datetime(2026, 4, 1, tzinfo=UTC)))])


def _the_last_row_on_the_day_after(frame: pl.DataFrame) -> pl.DataFrame:
    return _a_row_on_the_day_after_the_last(frame).filter(pl.int_range(pl.len()) != len(frame) - 1)


def _every_price_moved(days: int):
    """The prices stamped `days` later, none on a day after the last."""
    moved = pl.col("ts") + timedelta(days=days)
    return lambda frame: frame.with_columns(ts=moved).filter(pl.col("ts") < datetime(2026, 4, 1, tzinfo=UTC))


_PANEL = "kraken-futures-panel"
_SPOILS = {
    "dear-hours": (f"{_PANEL}/costs.parquet", _of_one("contract", "PF_C042USD", "cost_bp", 10.0), "the list"),
    "quiet-pair": ("ohlc-test/bars.parquet", _of_one("pair", "C000", "volume", 1e-3), "the list"),
    "holes": (f"{_PANEL}/funding.parquet", lambda frame: frame.filter(pl.int_range(pl.len()) % 50 != 0), "the funding"),
    "late-bar": ("ohlc-test/bars.parquet", _a_row_on_the_day_after_the_last, "the dates"),
    "late-funding": (f"{_PANEL}/funding.parquet", _a_row_on_the_day_after_the_last, "the dates"),
    "late-cost": (f"{_PANEL}/costs.parquet", _a_row_on_the_day_after_the_last, "the dates"),
    "late-contract": (f"{_PANEL}/contracts.parquet", _the_last_row_on_the_day_after, "the dates"),
    "prices-a-day-early": (f"{_PANEL}/marks.parquet", _every_price_moved(-1), "the clock"),
    "prices-a-day-late": (f"{_PANEL}/marks.parquet", _every_price_moved(1), "the clock"),
}


@pytest.mark.parametrize("spoilt", _SPOILS)
def test_a_failed_check_ends_the_attempt_naming_itself_alone_and_spends_no_trial(tmp_path, monkeypatch, _attempts_log, spoilt):
    path, spoil, check = _SPOILS[spoilt]
    root = ranking_dataset(tmp_path)
    spoil(pl.read_parquet(root / path)).write_parquet(root / path)
    _anchor(monkeypatch, root)
    seen, counts = [], subjects_r1._r1_counts
    monkeypatch.setattr(subjects_r1, "_r1_counts", lambda *args: seen.append(counts(*args)) or seen[-1])

    result = _eval_trial(tmp_path)

    failed = [key for out in seen for key, value in out.items() if key.startswith("check_") and not value]
    assert failed == [f"check_{check.replace(' ', '_')}"]
    assert (result.exit_code, result.output) == (1, f"a check of the inputs fails: {check}\n")
    *_, begin, end = _log_lines(_attempts_log)
    assert (begin["kind"], end["kind"], end["attempt"]) == ("begin", "end", begin["attempt"])
    assert end["failed"] == f"SubjectError: a check of the inputs fails: {check}"
    assert end["metrics"] is None and end["verdict"] is None
    assert not (tmp_path / "registry.jsonl").exists() and not (tmp_path / "ledger.jsonl").exists()


@pytest.mark.filterwarnings("ignore:Mean of empty slice", "ignore:invalid value encountered")
def test_bars_that_leave_a_fit_nothing_to_learn_from_end_the_attempt_by_their_files_name(tmp_path, monkeypatch, _attempts_log):
    root = ranking_dataset(tmp_path)
    path = root / "ohlc-test/bars.parquet"
    pl.read_parquet(path).filter(pl.col("ts") >= datetime(2023, 7, 1, tzinfo=UTC)).write_parquet(path)
    _anchor(monkeypatch, root)

    result = _eval_trial(tmp_path)

    message = "ohlc-test/bars.parquet: a fit has no day to learn from"
    assert (result.exit_code, result.output.splitlines()[-1]) == (1, message)
    end = _log_lines(_attempts_log)[-1]
    assert (end["kind"], end["failed"]) == ("end", f"SubjectError: {message}")
    assert not (tmp_path / "registry.jsonl").exists()


def test_a_trial_registers_after_a_failed_check_and_a_second_is_refused(tmp_path, monkeypatch, _attempts_log, trial):
    path, spoil, _ = _SPOILS["late-funding"]
    root = ranking_dataset(tmp_path)
    good = pl.read_parquet(root / path)
    spoil(good).write_parquet(root / path)
    _anchor(monkeypatch, root)
    assert _eval_trial(tmp_path).exit_code == 1
    good.write_parquet(root / path)

    result = _eval_trial(tmp_path)

    assert result.exit_code == 0, result.output
    (record,) = _kept(tmp_path / "registry.jsonl")
    assert (record["trial_id"], record["family"], record["n_trials_in_family"]) == (1, "R1", 1)
    assert set(record["datasets"]) == {"ohlc-test", "kraken-futures-panel"}
    assert record["verdict"] == "reject" and record["metrics"] == _block_and_metrics(result.output)["metrics"]
    assert record["metrics"] | trial[1] == record["metrics"]
    assert not (tmp_path / "ledger.jsonl").exists()

    lines = _log_lines(_attempts_log)
    refused = _eval_trial(tmp_path)
    assert refused.exit_code == 1
    assert "declares n_trials 1, and family R1 needs at least 2" in refused.output
    assert len(_kept(tmp_path / "registry.jsonl")) == 1 and _log_lines(_attempts_log) == lines
