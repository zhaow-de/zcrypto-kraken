import itertools
import math
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import polars as pl
import pytest
from pytest import approx

from cli.alpha.b2 import close_grid
from cli.alpha.short_side import book_net, book_positions, short_part, worst_rally
from cli.derivatives.funding import PERP_SYMBOLS
from cli.portfolio.record44_legs import benchmark_4h_net_of_cost, calendar_year_slices
from cli.registry.errors import RegistryError
from cli.registry.observed import ObservedReader
from cli.registry.record import validate_metrics
from cli.research import subjects, subjects_s1
from cli.research.subject_core import SubjectError
from cli.validation import ValidationError, max_drawdown, sharpe
from tests.research_family_fixtures import _s1_funding_set, _s1_recent_dataset, _s1_trial_dataset

SUBJECT = "s1-short-futures"
RECENT = "s1-short-recent"
CORE = ("BTC", "ETH", "SOL", "XRP")


@pytest.fixture(scope="module")
def trial(tmp_path_factory):
    reader = ObservedReader(_s1_trial_dataset(tmp_path_factory.mktemp("s1")))
    books = subjects_s1._s1_books(reader, "ohlc-test", None, False)
    return reader, books, subjects_s1._s1_funding(reader, "derivatives-funding", PERP_SYMBOLS, books.h4_ts)[0]


def test_a_zero_short_side_is_the_builders_book_to_the_bit(trial):
    _, books, _ = trial
    result, config = books.result, subjects_s1._RECORD44_CONFIG

    for a in config.assets:
        governed = [result.multipliers[k] * books.arm_a[a][k] for k in range(result.n_periods)]
        assert governed == result.final_targets[a][: result.n_periods]
    futures = subjects_s1._s1_futures({})
    net = book_net(books.arm_a, books.returns, result.day_index, config=config, **futures)
    assert net == (result.ungoverned_net, result.governed_net)

    assert min(min(series) for series in books.arm_a.values()) >= 0 > min(books.arm_b["BTC"])
    assert {a for a in config.assets if books.arm_b[a] != books.arm_a[a]} == set(CORE)


def test_the_record_scores_futures_and_reports_margin_beside_it(trial, monkeypatch):
    reader, books, funding = trial
    assert subjects_s1._s1_window_start(books, funding) == 358
    assert reader.block()["derivatives-funding"]["span"][1] == "2021-03-01 16:00:00+00:00"

    m = subjects_s1._s1_metrics(books, funding, start=358, n_trials=1)

    assert set(m) == subjects_s1._S1_METRIC_KEYS == subjects.SUBJECTS[SUBJECT].metric_keys
    assert m["window_start"] == 358
    assert m["first_engaged_full"] == m["first_engaged"] > 358
    assert m["short_closes"] > 0
    assert m["contribution_pct_nav_yr"] == approx(m["head_to_head_mean_outperf_primary"] * 2190 * 100)
    assert m["financing_pct_nav_yr"] > 0 > m["trading_pct_nav_yr"]
    assert m["sensitivity_mean_outperf_primary"] < m["head_to_head_mean_outperf_primary"]
    assert m["margin_high_window_price_pct_nav_yr"] == approx(m["price_pct_nav_yr"])
    assert m["margin_high_window_trading_pct_nav_yr"] < m["trading_pct_nav_yr"]
    assert m["margin_high_window_mean_outperf"] < m["margin_low_window_mean_outperf"] < m["head_to_head_mean_outperf_primary"]
    assert m["margin_high_window_financing_pct_nav_yr"] == approx(2 * m["margin_low_window_financing_pct_nav_yr"])
    assert m["margin_low_window_financing_pct_nav_yr"] < 0
    for key in ("mean_outperf", "contribution_pct_nav_yr"):
        assert 0 < m[f"no_borrow_{key}"] < m[f"margin_high_window_{key}"]
    assert subjects_s1._s1_verdict(m) is None

    calls, heads = [], []

    def bar(returns, benchmark, **kwargs):
        calls.append((returns, kwargs | {"benchmark": benchmark}))
        flags = ("passes", "dsr", "dsr_pass", "spa_p_value", "spa_pass", "cost_stress_pass", "worst_slice_pass")
        return dict.fromkeys(flags, int(len(calls) == 1))

    def head_to_head(book, benchmark, **kwargs):
        heads.append((book, benchmark, kwargs))
        return {"mean_outperformance": 0.25, "spa_p_value": 0.75}

    monkeypatch.setattr(subjects_s1, "a1_kill_bar", bar)
    monkeypatch.setattr(subjects_s1, "net_of_cost_verdict", head_to_head)
    start = m["first_engaged"] + 10

    late = subjects_s1._s1_metrics(books, funding, start=start, n_trials=1)

    assert late["first_engaged_full"] == m["first_engaged"] < late["first_engaged"]
    assert late["margin_high_full_price_pct_nav_yr"] == approx(m["margin_high_full_price_pct_nav_yr"])
    assert late["margin_high_full_price_pct_nav_yr"] != approx(late["margin_high_window_price_pct_nav_yr"])
    assert (late["passes"], late["arm_a_passes"]) == (1, 0)
    (gov_b, bar_b), (gov_a, bar_a) = calls
    assert gov_a == books.result.governed_net
    assert len(gov_b) == len(gov_a) == books.result.n_periods
    assert gov_b[:start] == gov_a[:start] and gov_b[start:] != gov_a[start:]
    held = {a: books.arm_a[a][:start] + books.arm_b[a][start:] for a in books.arm_a}
    bench = benchmark_4h_net_of_cost(books.h4_prices, cost_per_side=0.006)
    for arm, governed, bar_of in ((held, gov_b, bar_b), (books.arm_a, gov_a, bar_a)):
        stressed = subjects_s1._s1_nets(books._replace(arm_b=arm), **subjects_s1._s1_futures(funding), stress=1.5)
        assert bar_of == {
            "benchmark": bench,
            "n_trials": 1,
            "var_trials": 0.0,
            "mean_block": 30,
            "seed": 42,
            "cost_stressed_returns": stressed[1],
            "regime_slices": calendar_year_slices(governed, books.h4_ts),
            "benchmark_slices": calendar_year_slices(bench, books.h4_ts),
            "decisive_start": 1380,
            "n_resamples": 2000,
        }
    from_first = slice(late["first_engaged"], None)
    assert heads == [(gov_b[from_first], gov_a[from_first], {"mean_block": 30, "seed": 42, "n_resamples": 2000})]
    assert (late["head_to_head_mean_outperf_primary"], late["head_to_head_spa_p_primary"]) == (0.25, 0.75)
    assert math.fsum(late["net_per_year"].values()) == approx(math.fsum(gov_b[start:]))
    shorts = short_part(books.arm_b)
    assert late["worst_rally_per_asset"] == {a: worst_rally(books.h4_prices[a][start:], shorts[a][start:]) for a in CORE}
    assert late["max_drawdown_primary"] == max_drawdown(gov_b[late["first_engaged"] :])
    assert late["arm_a_max_drawdown_primary"] == max_drawdown(gov_a[late["first_engaged"] :])
    # `late` engages at its window's first return, so only `m` tells the two spans apart.
    assert m["arm_a_max_drawdown_primary"] == max_drawdown(gov_a[m["first_engaged"] :])


def test_the_futures_window_opens_where_every_core_asset_priced_before_its_first_print_is_funded():
    h4_ts = [datetime(2026, 1, 1, tzinfo=UTC) + timedelta(hours=4 * k) for k in range(6)]
    prices = {a: [1.0] * 6 for a in CORE} | {"SOL": [None] * 3 + [1.0] * 3}
    books = subjects_s1._S1Books(h4_ts, prices, close_grid(h4_ts), {}, None, {}, {}, [])
    funding = {a: [0.0] * 5 for a in CORE} | {"ETH": [None] * 2 + [0.0] * 3, "SOL": [None] * 3 + [0.0] * 2}

    assert subjects_s1._s1_window_start(books, funding) == 2
    assert subjects_s1._s1_window_start(books, funding | {"SOL": [None] * 4 + [0.0]}) == 4


ADOPTED = {
    "arm_a_returns": 27337,
    "arm_a_ann_sharpe_noc": 1.5609,
    "arm_a_passes": 1,
    "passes": 1,
    "head_to_head_mean_outperf_primary": 1e-6,
    "head_to_head_spa_p_primary": 0.0499,
    "max_drawdown_primary": 0.12,
    "arm_a_max_drawdown_primary": 0.1,
}


@pytest.mark.parametrize(
    ("moved", "verdict"),
    [
        pytest.param({}, "adopt", id="adopt"),
        pytest.param({"arm_a_returns": 27336}, None, id="another-book-by-its-returns"),
        pytest.param({"arm_a_ann_sharpe_noc": 1.56095}, None, id="another-book-by-its-sharpe"),
        pytest.param({"arm_a_passes": 0}, None, id="arm-a-fails-the-bar"),
        pytest.param({"passes": 0}, "reject", id="the-bar-fails"),
        pytest.param({"head_to_head_mean_outperf_primary": 0.0}, "reject", id="no-outperformance"),
        pytest.param({"head_to_head_spa_p_primary": 0.05}, "park", id="p-at-the-bound"),
        pytest.param({"max_drawdown_primary": 0.1201}, "park", id="drawdown-past-the-bound"),
    ],
)
def test_the_matrix(moved, verdict):
    assert subjects.SUBJECTS[SUBJECT].verdict(ADOPTED | moved) == verdict


# Each condition of a failed row of the spec's matrix, in row order, with its verdict.
FAILED_ROWS = (
    ({"arm_a_returns": 27336}, None),
    ({"arm_a_ann_sharpe_noc": 1.56095}, None),
    ({"arm_a_passes": 0}, None),
    ({"passes": 0}, "reject"),
    ({"head_to_head_mean_outperf_primary": 0.0}, "reject"),
    ({"head_to_head_spa_p_primary": 0.05}, "park"),
    ({"max_drawdown_primary": 0.1201}, "park"),
)


@pytest.mark.parametrize(("first", "later"), list(itertools.combinations(FAILED_ROWS, 2)))
def test_the_earlier_of_two_failed_rows_decides(first, later):
    assert subjects.SUBJECTS[SUBJECT].verdict(ADOPTED | first[0] | later[0]) == first[1]


def test_the_books_cap_each_short_at_the_trials_own_tenth(trial, monkeypatch):
    _, books, _ = trial
    configs = []

    def capped(*args, config, **kwargs):
        configs.append(config)
        return book_positions(*args, config=config, **kwargs)

    monkeypatch.setattr(subjects_s1, "_crossfreq_book", lambda *_: (None, None, books.h4_ts, books.h4_prices, books.result))
    monkeypatch.setattr(subjects_s1, "_RECORD44_CONFIG", replace(subjects_s1._RECORD44_CONFIG, short_cap=0.05))
    monkeypatch.setattr(subjects_s1, "book_positions", capped)

    rebuilt = subjects_s1._s1_books(None, "ohlc-test", None, False)

    assert [config.short_cap for config in configs] == [0.10, 0.10]
    assert rebuilt.arm_b == books.arm_b


def test_the_waived_receipts_keep_what_the_short_pays():
    assert subjects_s1._s1_futures({"BTC": [0.1, -0.1, None]}, receipts=False)["funding"] == {"BTC": [0.0, -0.1, None]}


def test_the_margin_pricing_charges_the_trials_own_rates():
    assert subjects_s1._s1_margin("high")["carry"] == {"BTC": 0.0002, "ETH": 0.0004, "SOL": 0.0004, "XRP": 0.0004}
    assert subjects_s1._s1_margin("low")["carry"] == {"BTC": 0.0001, "ETH": 0.0002, "SOL": 0.0002, "XRP": 0.0002}


def test_a_refused_funding_file_is_named_once(tmp_path):
    h4_ts = [datetime(2026, 1, 1, tzinfo=UTC) + timedelta(hours=4 * k) for k in range(6)]

    def refusal(case: str, error: type[Exception], match: str, garbled: bool = False, **prints) -> str:
        _s1_funding_set(tmp_path / case, "derivatives-funding", PERP_SYMBOLS, prints=2, rate=0.0001, **prints)
        if garbled:
            (tmp_path / case / "derivatives-funding/BTCUSDT/funding.parquet").write_bytes(b"no parquet")
        with pytest.raises(error, match=match) as refused:
            subjects_s1._s1_funding(ObservedReader(tmp_path / case), "derivatives-funding", PERP_SYMBOLS, h4_ts)
        return str(refused.value)

    one_hour = refusal("one-hour", SubjectError, "strictly increasing by the hour", first=h4_ts[0], step=0)
    none_read = refusal("none-read", RegistryError, "zero rows", first=h4_ts[0] - timedelta(days=1), step=8)
    garbled = refusal("garbled", SubjectError, "parquet: ", garbled=True, first=h4_ts[0], step=8)
    for message in (one_hour, none_read, garbled):
        assert message.count("derivatives-funding/BTCUSDT/funding.parquet") == 1


def test_the_trial_reads_the_full_history_alone(tmp_path):
    build, reader = subjects.SUBJECTS[SUBJECT].build, ObservedReader(tmp_path)

    with pytest.raises(SubjectError, match="drop --window and --as-of"):
        build(reader, "ohlc-test", None, as_of="2026-10-03")
    with pytest.raises(SubjectError, match="drop --window and --as-of"):
        build(reader, "ohlc-test", ("2020-01-01 00:00:00+00:00", "2020-06-01 00:00:00+00:00"))


def test_the_recent_reading_scores_the_returns_after_the_history(tmp_path, monkeypatch):
    root = _s1_recent_dataset(tmp_path)
    books = subjects_s1._s1_books(ObservedReader(root), "ohlc-test", None, False)
    subject, asked = subjects.SUBJECTS[RECENT], []
    monkeypatch.setattr(subjects_s1, "_s1_books", lambda reader, *args: asked.append(args) or books)

    def reading() -> dict:
        return subject.build(ObservedReader(root), "ohlc-test", None, as_of="2026-11-10", accept_holes=True)

    m = reading()

    assert asked == [("ohlc-test", "2026-11-10", True)]
    assert set(m) == subjects_s1._S1_RECENT_KEYS == subject.metric_keys
    assert (m["in_sample_returns"], m["slice_returns"], m["subtotal_returns"]) == (2729, 1344, 1284)
    assert m["in_sample_sharpe"] == sharpe(books.result.governed_net[:2729], periods_per_year=2190)
    months = [f"2026-{month:02d}" for month in range(4, 12)]
    assert list(m["short_closes_per_month"]) == months
    assert m["short_closes_per_month"]["2026-04"] == 0 < sum(m["short_closes_per_month"].values())
    for name in ("arm_a", "margin", "margin_low", "futures"):
        net = m[f"{name}_net_per_month"]
        assert list(net) == months
        assert math.fsum(net.values()) == approx(m[f"{name}_net_whole"])
        assert math.fsum(net[month] for month in months[:7]) == approx(m[f"{name}_net_apr_oct"])
    assert m["arm_a_net_whole"] == math.fsum(books.result.governed_net[2729:])
    assert m["margin_low_net_whole"] > m["margin_net_whole"]
    # The proxy's last print is 2026-10-28 16:00.
    assert m["proxy_overlap_returns"] == 1264
    assert m["funding_kraken_less_proxy"] > 0
    assert m["kraken_missing_hours"] == {a: [] for a in CORE}

    def drop_print(symbol: str, ts: datetime) -> None:
        path = root / "kraken-futures-funding-20261211" / symbol / "funding.parquet"
        pl.read_parquet(path).filter(pl.col("ts") != ts).write_parquet(path)

    drop_print("PF_XBTUSD", datetime(2026, 10, 30, 3, tzinfo=UTC))

    holed = reading()

    validate_metrics(holed, "metrics")
    assert holed["kraken_missing_hours"] == {a: [2026103003] if a == "BTC" else [] for a in CORE}
    assert holed["futures_net_whole"] < m["futures_net_whole"]
    assert holed["margin_net_whole"] == m["margin_net_whole"]

    drop_print("PF_XRPUSD", datetime(2026, 11, 10, 23, tzinfo=UTC))
    with pytest.raises(SubjectError, match="running 2025-12-10 09:00 to 2026-11-10 22:00: .* funding over every one of them"):
        reading()


def _recent_inputs() -> tuple:
    """A flat book's arguments to `_s1_recent_metrics`, over 2026-03-31 to 2026-04-02: no pair's bar opens at 2026-04-01
    16:00, and Kraken's prints hold every hour the reading is due."""
    assets = subjects_s1._RECORD44_CONFIG.assets
    h4_ts = [datetime(2026, 3, 31, tzinfo=UTC) + timedelta(hours=4 * k) for k in range(18) if k != 10]
    n = len(h4_ts) - 1
    flat = {a: [0.0] * n for a in assets}
    result = SimpleNamespace(governed_net=[0.01 * (k % 2) for k in range(n)], day_index=[(t - h4_ts[0]).days for t in h4_ts])
    prices = {a: [1.0] * (n + 1) for a in assets}
    books = subjects_s1._S1Books(h4_ts, prices, close_grid(h4_ts), flat, result, flat, flat, [])
    due = [datetime(2026, 4, 1, 1, tzinfo=UTC) + timedelta(hours=j) for j in range(47)]
    proxy, kraken = ({a: [0.0] * n for a in CORE} for _ in range(2))
    return books, proxy, {a: h4_ts for a in CORE}, kraken, {a: list(due) for a in CORE}


def test_the_recent_reading_names_an_hour_kraken_lacks_after_a_bar_no_pair_holds():
    *inputs, kraken_hours = _recent_inputs()
    kraken_hours["BTC"].remove(datetime(2026, 4, 2, 21, tzinfo=UTC))

    m = subjects_s1._s1_recent_metrics(*inputs, kraken_hours)

    assert m["slice_returns"] == 11
    assert m["kraken_missing_hours"] == {a: [2026040221] if a == "BTC" else [] for a in CORE}


def test_the_recent_reading_refuses_a_kraken_copy_that_starts_after_its_first_return():
    *inputs, kraken, kraken_hours = _recent_inputs()
    kraken["ETH"][5] = None
    kraken_hours["ETH"] = kraken_hours["ETH"][4:]

    with pytest.raises(ValidationError, match="running 2026-04-01 05:00 to 2026-04-02 23:00: .* funding over every one of them"):
        subjects_s1._s1_recent_metrics(*inputs, kraken, kraken_hours)


def test_the_recent_reading_refuses_a_history_one_return_past_the_slices_start():
    books, *funding = _recent_inputs()
    short = books._replace(h4_ts=books.h4_ts[:7], close=books.close[:6])

    with pytest.raises(ValidationError, match="^1 returns follow the close at 2026-04-01 00:00"):
        subjects_s1._s1_recent_metrics(short, *funding)
