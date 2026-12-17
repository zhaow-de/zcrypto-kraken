from __future__ import annotations

import math
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from cli.alpha import coin_ranking as cr
from cli.registry.observed import ObservedReader
from cli.research import subjects, subjects_r1
from tests.ranking_fixtures import ranking_dataset

CHECKS = "r1-coin-ranking-checks"
_DOCS = Path(__file__).parents[1] / "docs"
_LAST_STAMP = datetime(2026, 3, 31, 23, tzinfo=UTC)


def _row(day: str) -> int:
    return (date.fromisoformat(day) - date(2020, 10, 1)).days


# Each quarter of the trial, its first day and the day after its last.
_STARTS = [_row(f"{year}-{month:02d}-01") for year in range(2023, 2027) for month in (1, 4, 7, 10)][3:14]
_SPANS = dict(zip(["2023Q4", *(f"{year}Q{q}" for year in (2024, 2025) for q in (1, 2, 3, 4)), "2026Q1"], zip(_STARTS, _STARTS[1:])))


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
