from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import polars as pl
import pytest
from polars.testing import assert_frame_equal

from cli.alpha import perp_list
from cli.derivatives import hourly_set as hs
from cli.derivatives import perp_panel
from cli.derivatives.errors import DerivativesError
from tests.perp_fixtures import (
    COST_WINDOWS,
    FIRST_CURSOR,
    NAMES,
    candle,
    cost_answer,
    flat_panel,
    hour_costs,
    panel_hours,
    raw_pages,
    save_answer,
    saved_answer,
    write_panel_set,
)

_A, _B, _C = NAMES
_HOURS = panel_hours()
_TS = pl.Datetime("us", "UTC")
_SINCE = COST_WINDOWS[-1][0]  # of the window that holds the panel's four days, which begins as the one before ends
_WRITTEN = "2026-12-26T00:00:00+00:00"
_PRICES = ("open", "high", "low", "close")


def _out(root: Path) -> Path:
    return root / "data" / hs.SET


def _freeze(root: Path, raw: Path) -> dict:
    """Freeze `raw` beside the made-up panel set under `root`."""
    return hs.freeze_futures_hourly(
        raw=raw, panel_dir=write_panel_set(root / "data"), out_root=_out(root), written_at=_WRITTEN, source="made-up pages"
    )


def _table(root: Path, name: str) -> pl.DataFrame:
    return pl.read_parquet(_out(root) / f"{name}.parquet")


def _stamp(at: datetime) -> int:
    return int(at.timestamp())


def _page(raw: Path, tick: str, number: int = 1, contract: str = _B) -> Path:
    (path,) = (raw / tick / contract).glob(f"{number:04d}-*.json.gz")
    return path


def _recandle(raw: Path, tick: str, change: Callable[[list], object]) -> None:
    """Rewrite the candles of `_B`'s one `tick` page through `change`."""
    path = _page(raw, tick)
    answer = saved_answer(path)
    change(answer["candles"])
    save_answer(path, answer)


def _window(raw: Path, since: int, contract: str = _B) -> Path:
    return raw / "cost" / contract / f"{since}.json.gz"


def _recost(raw: Path, change: Callable[[dict], object], since: int = _SINCE) -> None:
    """Rewrite the `result` of one of `_B`'s cost windows through `change`."""
    answer = saved_answer(_window(raw, since))
    change(answer["result"])
    save_answer(_window(raw, since), answer)


def _quote(raw: Path, at: datetime, size: str, ask: object, bid: object, since: int = _SINCE) -> None:
    """Write `_B`'s ask and bid of `size` at the hour `at` as they are given, in the answer of the window from `since`."""

    def change(result: dict) -> None:
        row = result["timestamp"].index(_stamp(at))
        result["data"]["ask"][size][row], result["data"]["bid"][size][row] = ask, bid

    _recost(raw, change, since)


def test_the_names_of_the_set() -> None:
    assert hs.SET == "kraken-futures-hourly"
    assert hs.MISSING_SHARE == 0.05


def test_the_set_is_three_tables_by_hour_then_contract_and_a_manifest(tmp_path: Path) -> None:
    told = _freeze(tmp_path, raw_pages(tmp_path))

    counts = {"zero_volume_dropped": 0, "without_10k": 0, "panel_only": 0}
    assert told == {"trade": 288, "mark": 288, "cost10": 288, "missing": (0, 0)} | counts
    hour = {"ts": _TS, "contract": pl.String}
    rows = [(index, at, name) for index, at in enumerate(_HOURS) for name in NAMES]
    trade = [(at, name, 100.0 + index, 102.0 + index, 99.0 + index, 101.0 + index, 3.0) for index, at, name in rows]
    mark = [(at, name, 100.5 + index, 102.5 + index, 99.5 + index, 101.5 + index) for index, at, name in rows]
    prices = dict.fromkeys(_PRICES, pl.Float64)
    assert_frame_equal(_table(tmp_path, "trade"), pl.DataFrame(trade, schema=hour | prices | {"volume": pl.Float64}, orient="row"))
    assert_frame_equal(_table(tmp_path, "mark"), pl.DataFrame(mark, schema=hour | prices, orient="row"))
    cost10 = [(at, name, 10.0) for _, at, name in rows]
    assert_frame_equal(
        _table(tmp_path, "cost10"), pl.DataFrame(cost10, schema=hour | {"cost10_bp": pl.Float64}, orient="row"), abs_tol=1e-9
    )

    assert sorted(path.name for path in _out(tmp_path).iterdir()) == [
        "cost10.parquet",
        "manifest.json",
        "mark.parquet",
        "trade.parquet",
    ]
    manifest = json.loads((_out(tmp_path) / "manifest.json").read_text())
    assert manifest["written_at"] == _WRITTEN
    assert {name: entry["rows"] for name, entry in manifest["series"].items()} == dict.fromkeys(
        ("cost10.parquet", "mark.parquet", "trade.parquet"), 288
    )
    # Three contracts' one trade page, one mark page and 16 cost windows.
    assert manifest["provenance"] == {"source": "made-up pages", "raw_files": 54, "missing": {"n": 0, "m": 0}} | counts


def test_zero_volume_candles_are_dropped_from_trade(tmp_path: Path) -> None:
    first, quiet, last = _HOURS[5:8]
    flat = candle(quiet, volume="0") | dict.fromkeys(("high", "low", "close"), "100.0")
    raw = raw_pages(tmp_path, trade={_B: [[candle(first), flat, candle(last, volume="2.5")]]})

    told = _freeze(tmp_path, raw)

    assert told["zero_volume_dropped"] == 1
    assert json.loads((_out(tmp_path) / "manifest.json").read_text())["provenance"]["zero_volume_dropped"] == 1
    trade = _table(tmp_path, "trade")
    assert told["trade"] == trade.height == 2 * 96 + 2
    assert (trade["volume"] > 0).all()
    ours = trade.filter(pl.col("contract") == _B)
    assert ours["ts"].to_list() == [first, last]
    assert ours["volume"].to_list() == [3.0, 2.5]
    assert _table(tmp_path, "mark").filter(pl.col("contract") == _B, pl.col("ts") == quiet).height == 1


def test_a_candle_met_twice_and_told_alike_is_kept_once(tmp_path: Path) -> None:
    again = candle(_HOURS[6], 106.0)
    trade = [[candle(_HOURS[5]), again, again, candle(_HOURS[7])]]
    mark = [[candle(_HOURS[5]), again], [again, candle(_HOURS[7])]]

    told = _freeze(tmp_path, raw_pages(tmp_path, trade={_B: trade}, mark={_B: mark}))

    assert (told["trade"], told["mark"]) == (2 * 96 + 3, 2 * 96 + 3)
    for table in ("trade", "mark"):
        assert _table(tmp_path, table).filter(pl.col("contract") == _B)["ts"].to_list() == _HOURS[5:8]


def test_a_candle_met_twice_and_told_differently_is_refused(tmp_path: Path) -> None:
    trade = [[candle(_HOURS[5]), candle(_HOURS[6], 106.0)], [candle(_HOURS[6], 106.5), candle(_HOURS[7])]]
    raw = raw_pages(tmp_path, trade={_B: trade})

    reason = rf"the trade candles: an hour told twice and differently: 2 of \d+, the first 2026-03-28 06:00:00\+00:00 {_B}"
    with pytest.raises(DerivativesError, match=reason):
        _freeze(tmp_path, raw)

    assert not _out(tmp_path).exists()


def test_a_set_that_stands_is_not_written_again(tmp_path: Path) -> None:
    _out(tmp_path).mkdir(parents=True)

    with pytest.raises(DerivativesError, match="exists; a frozen set is written once"):
        _freeze(tmp_path, raw_pages(tmp_path))

    assert list(_out(tmp_path).iterdir()) == []


def _price(column: str, text: str) -> Callable[[Path], object]:
    return lambda raw: _recandle(raw, "trade", lambda candles: candles[5].__setitem__(column, text))


def _mistimed(candles: list) -> None:
    candles[5]["time"] += 1_800_000


def _beyond(raw: Path) -> None:
    """An answer of a middle window, of `_B`, stamped an hour after the window's `to`."""
    since, to = COST_WINDOWS[3]
    save_answer(_window(raw, since), cost_answer({to + 3600: (5.0, 10.0)}))


_NO_PRICE = rf"the trade candles: a price that is no number above 0: 1 of 288, the first 2026-03-28 05:00:00\+00:00 {_B}"
_COST = rf"the recorded cost of {_B} from {_SINCE}"
_REFUSED: dict[str, tuple[Callable[[Path], object], str]] = {
    "no_done_under_trade": (lambda raw: (raw / "trade" / _B / "done.json").unlink(), rf"the trade candles of {_B}: no done\.json"),
    "no_done_under_mark": (lambda raw: (raw / "mark" / _B / "done.json").unlink(), rf"the mark candles of {_B}: no done\.json"),
    "no_candles_list": (
        lambda raw: save_answer(_page(raw, "mark"), {"result": "error", "error": "x"}),
        rf"the mark candles of {_B}: page 1 holds no list of candles",
    ),
    "a_page_cut_short": (
        lambda raw: _page(raw, "trade").write_bytes(_page(raw, "trade").read_bytes()[:20]),
        rf"trade/{_B}/0001-{FIRST_CURSOR}\.json\.gz cannot be read as a saved answer",
    ),
    "a_candle_off_the_hour": (
        lambda raw: _recandle(raw, "trade", _mistimed),
        rf"the trade candles: a stamp off the hour: 1 of 288, the first 2026-03-28 05:30:00\+00:00 {_B}",
    ),
    "a_candle_after_the_last_hour": (
        lambda raw: _recandle(raw, "mark", lambda candles: candles.append(candle(datetime(2026, 4, 1, tzinfo=UTC)))),
        rf"the mark candles: a candle after 2026-03-31T23:00Z: 1 of 289, the first 2026-04-01 00:00:00\+00:00 {_B}",
    ),
    "an_open_of_zero": (_price("open", "0"), _NO_PRICE),
    "a_high_below_zero": (_price("high", "-1"), _NO_PRICE),
    "a_low_that_is_nan": (_price("low", "nan"), _NO_PRICE),
    "a_close_that_is_infinite": (_price("close", "inf"), _NO_PRICE),
    "an_open_that_is_no_number": (_price("open", "x"), _NO_PRICE),
    "a_negative_volume": (
        _price("volume", "-1"),
        rf"the trade candles: a volume that is no number from 0 up: 1 of 288, the first 2026-03-28 05:00:00\+00:00 {_B}",
    ),
    "no_done_under_cost": (lambda raw: (raw / "cost" / _B / "done.json").unlink(), rf"the recorded cost of {_B}: no done\.json"),
    "a_cost_window_removed": (
        lambda raw: _window(raw, COST_WINDOWS[3][0]).unlink(),
        rf"the recorded cost of {_B}: its files are not those of its 16 windows: {COST_WINDOWS[3][0]}\.json\.gz is missing",
    ),
    "a_cost_window_that_is_empty": (
        lambda raw: _window(raw, _SINCE).write_bytes(b""),
        rf"cost/{_B}/{_SINCE}\.json\.gz cannot be read as a saved answer",
    ),
    "fewer_asks_than_stamps": (
        lambda raw: _recost(raw, lambda result: result["data"]["ask"]["slippage_10k"].pop()),
        rf"{_COST}: 95 asks of slippage_10k for 96 stamps",
    ),
    "a_cost_stamp_off_the_hour": (
        lambda raw: _recost(raw, lambda result: result["timestamp"].__setitem__(5, result["timestamp"][5] + 1800)),
        rf"{_COST}: a stamp off the hour: {_stamp(_HOURS[5]) + 1800}",
    ),
    "a_cost_stamp_outside_its_window": (
        _beyond,
        rf"the recorded cost of {_B} from {COST_WINDOWS[3][0]}: a stamp outside its window: {COST_WINDOWS[3][1] + 3600}",
    ),
    "an_ask_that_is_a_json_number": (
        lambda raw: _quote(raw, _HOURS[5], "slippage_10k", 101, "99"),
        rf"{_COST}: an ask of slippage_10k that is neither a string that reads as a number nor null: 101$",
    ),
    "a_bid_that_reads_as_no_number": (
        lambda raw: _quote(raw, _HOURS[5], "slippage_1k", "100.05", "NaN"),
        rf"{_COST}: a bid of slippage_1k that is neither a string that reads as a number nor null: 'NaN'$",
    ),
}


@pytest.mark.parametrize("case", _REFUSED)
def test_raw_answers_the_freeze_refuses_are_named_and_nothing_is_written(tmp_path: Path, case: str) -> None:
    spoil, reason = _REFUSED[case]
    raw = raw_pages(tmp_path)
    spoil(raw)

    with pytest.raises(DerivativesError, match=reason):
        _freeze(tmp_path, raw)

    assert not _out(tmp_path).exists()


def _three_pages() -> list[list[dict]]:
    return [[candle(at) for at in _HOURS[page : page + 2]] for page in (0, 2, 4)]


def _no_second(raw: Path) -> None:
    _page(raw, "trade", 2).unlink()


def _late_third(raw: Path) -> None:
    third = _page(raw, "trade", 3)
    third.rename(third.with_name(f"0003-{_stamp(_HOURS[3]) + 7200}.json.gz"))


def _more_to_come(raw: Path) -> None:
    last = _page(raw, "mark", 3)
    save_answer(last, saved_answer(last) | {"more_candles": True})


def _late_first(raw: Path) -> None:
    first = _page(raw, "mark", 1)
    first.rename(first.with_name(f"0001-{FIRST_CURSOR + 3600}.json.gz"))


_UNCHAINED: dict[str, tuple[Callable[[Path], object], str]] = {
    "missing_page": (_no_second, rf"the trade candles of {_B}: page 2 is missing"),
    "cursor": (
        _late_third,
        rf"the trade candles of {_B}: page 3 was asked from {_stamp(_HOURS[3]) + 7200}, where its chain asks from {_stamp(_HOURS[4])}",
    ),
    "says_more": (_more_to_come, rf"the mark candles of {_B}: page 3, the last, does not say more_candles false"),
    "first_cursor": (
        _late_first,
        rf"the mark candles of {_B}: page 1 was asked from {FIRST_CURSOR + 3600}, where its chain asks from {FIRST_CURSOR}",
    ),
    "done_count": (
        lambda raw: (raw / "mark" / _B / "done.json").write_text('{"pages": 4}'),
        rf"the mark candles of {_B}: done\.json counts 4 pages, and 3 are saved",
    ),
}


@pytest.mark.parametrize("case", _UNCHAINED)
def test_a_series_whose_pages_do_not_chain_is_refused(tmp_path: Path, case: str) -> None:
    spoil, reason = _UNCHAINED[case]
    raw = raw_pages(tmp_path, trade={_B: _three_pages()}, mark={_B: _three_pages()})
    spoil(raw)

    with pytest.raises(DerivativesError, match=reason):
        _freeze(tmp_path, raw)

    assert not _out(tmp_path).exists()


def test_a_series_may_end_early_and_skip_quiet_hours(tmp_path: Path) -> None:
    month_early = datetime(2026, 2, 28, 23, tzinfo=UTC)
    start = month_early - timedelta(days=20)
    hour = timedelta(hours=1)
    # The third page is asked from an hour after `start + 3 * hour` and its first candle comes ten days later.
    ours = [start, start + hour, start + 2 * hour, start + 3 * hour, start + 4 * hour + timedelta(days=10), month_early]
    trade = [[candle(at) for at in ours[page : page + 2]] for page in (0, 2, 4)]
    two_days_early = [[candle(at) for at in _HOURS[:48]]]
    raw = raw_pages(tmp_path, trade={_A: [[]], _B: trade}, mark={_C: two_days_early})

    told = _freeze(tmp_path, raw)

    table = _table(tmp_path, "trade")
    assert told["trade"] == table.height == 6 + 96
    assert table.filter(pl.col("contract") == _A).is_empty()
    assert table.filter(pl.col("contract") == _B)["ts"].to_list() == ours
    assert _table(tmp_path, "mark").filter(pl.col("contract") == _C)["ts"].to_list() == _HOURS[:48]


def _months() -> perp_list.Panel:
    """Eight contracts over the four month starts of 122 days from 2024-01-01, rows 744, 1440, 2184 and 2904: five pass
    every line of the list, and the three others, with no trade candle at all, are one too young, one without a cost and
    one without funding."""
    panel = flat_panel(days=122, names=tuple(f"PF_{letter * 3}USD" for letter in "ABCDEFGH"))
    panel.opened[5] = 2928
    panel.cost[:, 6] = np.nan
    panel.funding[:, 7] = np.nan
    panel.usd[:, 5:] = 0.0
    return panel


def test_missing_share_counts_the_contract_months_without_a_trade_candle() -> None:
    panel = _months()
    assert perp_list.month_rows(panel) == [744, 1440, 2184, 2904]
    assert hs.missing_share(panel) == (0, 20)

    panel.usd[1440 - 720 : 1440, 2] = 0.0
    assert hs.missing_share(panel) == (1, 20)

    panel.usd[2904 - 720 : 2904, 4] = 0.0
    assert hs.missing_share(panel) == (2, 20)

    # One traded hour in the 720 is a trade candle.
    panel.usd[2184 - 720 : 2184, 0] = 0.0
    panel.usd[2183, 0] = 1.0
    assert hs.missing_share(panel) == (2, 20)
    panel.usd[2183, 0] = 0.0
    assert hs.missing_share(panel) == (3, 20)


def test_the_freeze_writes_at_1_of_20_and_refuses_2_of_20(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seen = []

    def one_of_twenty(panel: perp_list.Panel) -> tuple[int, int]:
        seen.append(panel)
        return 1, 20

    monkeypatch.setattr(hs, "missing_share", one_of_twenty)
    told = _freeze(tmp_path / "at", raw_pages(tmp_path / "at"))

    assert told["missing"] == (1, 20)
    assert json.loads((_out(tmp_path / "at") / "manifest.json").read_text())["provenance"]["missing"] == {"n": 1, "m": 20}
    # The panel it is asked of is the default window's, 914 days, built from the frames just read.
    (panel,) = seen
    assert panel.hour0 == int(perp_panel.START.timestamp()) // 3600
    assert panel.usd.shape == (914 * 24, 3)
    np.testing.assert_array_equal(panel.usd[-96:, 1], [3.0 * (101.0 + index) for index in range(96)])
    assert not panel.usd[:-96].any()
    np.testing.assert_allclose(panel.cost10[-96:], 10.0, rtol=0, atol=1e-9)
    assert np.isnan(panel.cost10[:-96]).all()
    np.testing.assert_array_equal(panel.cost[-96:], 5.0)
    np.testing.assert_array_equal(panel.mark_open[-96:, 2], [100.5 + index for index in range(96)])

    monkeypatch.setattr(hs, "missing_share", lambda panel: (2, 20))
    with pytest.raises(DerivativesError, match="2 of 20"):
        _freeze(tmp_path / "above", raw_pages(tmp_path / "above"))

    assert not _out(tmp_path / "above").exists()


def test_the_cost_is_built_as_the_panels_was(tmp_path: Path) -> None:
    ours = pl.col("contract") == _B

    case = tmp_path / "default"
    told = _freeze(case, raw_pages(case))
    cost10 = _table(case, "cost10")
    assert cost10.columns == ["ts", "contract", "cost10_bp"]
    assert list(zip(cost10["ts"], cost10["contract"], strict=True)) == [(at, name) for at in _HOURS for name in NAMES]
    np.testing.assert_allclose(cost10["cost10_bp"], 10.0, rtol=0, atol=1e-9)
    assert (told["without_10k"], told["panel_only"]) == (0, 0)

    case = tmp_path / "sizes"
    raw = raw_pages(case)
    wide, crossed, no_bid, no_ask = _HOURS[10], _HOURS[20], _HOURS[30], _HOURS[40]
    _quote(raw, wide, "slippage_10k", "101", "99")
    _quote(raw, crossed, "slippage_10k", "99", "101")
    _quote(raw, no_bid, "slippage_10k", "101", "0")
    _quote(raw, no_ask, "slippage_10k", None, "99")
    told = _freeze(case, raw)
    cost10 = _table(case, "cost10").filter(ours)
    assert cost10.filter(pl.col("ts") == wide)["cost10_bp"].item() == pytest.approx(100.0, rel=0, abs=1e-9)
    assert [at for at in _HOURS if at not in cost10["ts"]] == [crossed, no_bid, no_ask]
    without = hs.recorded_costs(raw, NAMES).filter(ours, pl.col("ts").is_in([crossed, no_bid, no_ask]))
    assert without["cost10_bp"].to_list() == [None, None, None]
    assert without["cost1k_bp"].to_list() == pytest.approx([5.0, 5.0, 5.0], rel=0, abs=1e-9)
    assert (told["cost10"], told["without_10k"], told["panel_only"]) == (285, 3, 0)

    # An hour of the day before the panel's four: counted on the panel's hours, `without_10k` would be 0.
    case = tmp_path / "before"
    before = _stamp(_HOURS[0]) - 5 * 3600
    told = _freeze(case, raw_pages(case, costs={_B: hour_costs() | {before: (5.0, None)}}))
    assert (told["cost10"], told["without_10k"], told["panel_only"]) == (288, 1, 0)

    # `_SINCE` is the hour the window before ends on, so both tell it.
    both = {_B: hour_costs() | {_SINCE: (5.0, 10.0)}}
    case = tmp_path / "alike"
    raw = raw_pages(case, costs=both)
    assert [saved_answer(_window(raw, since))["result"]["timestamp"].count(_SINCE) for since, _ in COST_WINDOWS[-2:]] == [1, 1]
    told = _freeze(case, raw)
    assert told["cost10"] == 289
    assert _table(case, "cost10").filter(ours, pl.col("ts") == datetime(2026, 3, 18, tzinfo=UTC)).height == 1

    case = tmp_path / "apart"
    raw = raw_pages(case, costs=both)
    _quote(raw, datetime(2026, 3, 18, tzinfo=UTC), "slippage_10k", "100.2", "99.9")
    with pytest.raises(DerivativesError, match=rf"the recorded cost of {_B}: two windows tell 2026-03-18T00:00Z differently"):
        _freeze(case, raw)
    assert not _out(case).exists()


def test_the_fetched_costs_give_the_panels_back(tmp_path: Path) -> None:
    at = _stamp(_HOURS[31])

    case = tmp_path / "near"
    told = _freeze(case, raw_pages(case, costs={_B: hour_costs() | {at: (5.00005, 10.0)}}))
    assert told["cost10"] == 288

    case = tmp_path / "apart"
    raw = raw_pages(case, costs={_B: hour_costs() | {at: (5.001, 10.0)}})
    with pytest.raises(DerivativesError, match=rf"1 of 288 hours both hold differ, the first {_B} at 2026-03-29T07:00Z"):
        _freeze(case, raw)
    assert not _out(case).exists()

    case = tmp_path / "elsewhere"
    march_2025 = {_stamp(hour - timedelta(days=365)): (5.0, 10.0) for hour in _HOURS}
    raw = raw_pages(case, costs=dict.fromkeys(NAMES, march_2025))
    with pytest.raises(DerivativesError, match="no hour"):
        _freeze(case, raw)
    assert not _out(case).exists()


def test_a_panel_hour_without_an_answered_cost_is_refused(tmp_path: Path) -> None:
    case = tmp_path / "unstamped"
    raw = raw_pages(case)
    save_answer(_window(raw, _SINCE), cost_answer({}))
    with pytest.raises(DerivativesError, match=rf"panel hours without an answered cost: 96, the first {_B} at 2026-03-28T00:00Z"):
        _freeze(case, raw)
    assert not _out(case).exists()

    case = tmp_path / "null"
    raw = raw_pages(case, costs={_B: hour_costs() | {_stamp(_HOURS[31]): (None, 10.0)}})
    with pytest.raises(DerivativesError, match=rf"panel hours without an answered cost: 1, the first {_B} at 2026-03-29T07:00Z"):
        _freeze(case, raw)
    assert not _out(case).exists()
