from __future__ import annotations

import inspect
from datetime import UTC, date, datetime, timedelta, timezone

import numpy as np
import polars as pl
import pytest

from cli.alpha import perp_list
from cli.derivatives import hourly_set
from cli.derivatives import perp_panel as pp
from cli.registry.observed import ObservedReader
from tests.perp_fixtures import NAMES, panel_frames, panel_hours, raw_pages, write_panel_set

_START = datetime(2024, 1, 1, tzinfo=UTC)
_END = datetime(2024, 1, 5, tzinfo=UTC)
_HOURS = 96
_TS = pl.Datetime("us", "UTC")
_A, _B, _C = "PF_AAAUSD", "PF_BBBUSD", "PF_CCCUSD"
_HOURLY = ("trade_open", "trade_close", "usd", "mark_open", "mark_close", "cost", "cost10", "funding")
_TABLES = ("costs", "cost10", "funding", "trade", "mark")


def _frame(columns: tuple[str, ...], rows: list[tuple]) -> pl.DataFrame:
    """A table of the two sets: each row its hour from `_START`, its contract and a value per column."""
    return pl.DataFrame(
        [(_START + timedelta(hours=hour), contract, *values) for hour, contract, *values in rows],
        schema={"ts": _TS, "contract": pl.String} | dict.fromkeys(columns, pl.Float64),
        orient="row",
    )


def _frames() -> dict[str, pl.DataFrame]:
    """Three contracts over four days. The contracts stand out of name order; no two cells of a table hold one value, and
    a candle's four prices differ, so that a row in another hour or column, or a column read for another, shows."""
    stamp = _END - timedelta(hours=1)
    return {
        "contracts": pl.DataFrame(
            [
                (stamp, _C, "CCC/USD", date(2024, 1, 1), date(2024, 1, 10)),
                (stamp, _A, "AAA/USD", date(2023, 12, 30), None),
                (stamp, _B, "BBB/USD", date(2024, 1, 2), date(2024, 1, 4)),
            ],
            schema={"ts": _TS, "contract": pl.String, "pair": pl.String, "opened": pl.Date, "closed": pl.Date},
            orient="row",
        ),
        "costs": _frame(("cost_bp",), [(5, _A, 5.0), (6, _A, 6.5), (30, _C, 3.0)]),
        "cost10": _frame(("cost10_bp",), [(5, _A, 10.0), (7, _A, 12.5), (30, _C, 4.0)]),
        "funding": _frame(("funding_rate",), [(-1, _B, 9e-5), (0, _A, 1e-5), (29, _B, 3e-5), (95, _C, -2e-5), (96, _B, 8e-5)]),
        "trade": _frame(
            ("open", "high", "low", "close", "volume"),
            [(5, _A, 100.0, 110.0, 90.0, 105.0, 2.0), (30, _C, 7.0, 9.0, 6.0, 8.0, 3.0)],
        ),
        "mark": _frame(("open", "high", "low", "close"), [(5, _B, 50.5, 52.5, 49.5, 51.5), (29, _C, 7.25, 9.25, 6.25, 8.25)]),
    }


def _built(**changed: object) -> perp_list.Panel:
    return pp.build(**{"start": _START, "end": _END} | _frames() | changed)


def _holds(array: np.ndarray, cells: dict[tuple[int, int], float], *, hours: int = _HOURS, empty: float = np.nan) -> None:
    """`array` is `empty` everywhere but at `cells`, each (row, column) its value."""
    expected = np.full((hours, 3), empty)
    for cell, value in cells.items():
        expected[cell] = value
    np.testing.assert_array_equal(array, expected)


def test_the_design_window_is_the_default():
    assert pp.START == datetime(2023, 9, 30, tzinfo=UTC)
    assert pp.END == datetime(2026, 4, 1, tzinfo=UTC)
    defaults = inspect.signature(pp.build).parameters
    assert defaults["start"].default is pp.START
    assert defaults["end"].default is pp.END


def test_the_contracts_stand_in_name_order_and_hour0_is_the_starts_hours_since_the_epoch():
    panel = _built()
    assert panel.contracts == (_A, _B, _C)
    assert panel.hour0 == 473_352
    for name in _HOURLY:
        assert getattr(panel, name).shape == (_HOURS, 3), name
        assert getattr(panel, name).dtype == np.float64, name


def test_a_row_lands_at_its_hours_from_start_in_its_contracts_column():
    _holds(_built().funding, {(0, 0): 1e-5, (29, 1): 3e-5, (95, 2): -2e-5})


def test_a_trade_row_gives_its_open_its_close_and_its_usd():
    panel = _built()
    _holds(panel.trade_open, {(5, 0): 100.0, (30, 2): 7.0})
    _holds(panel.trade_close, {(5, 0): 105.0, (30, 2): 8.0})
    _holds(panel.usd, {(5, 0): 210.0, (30, 2): 24.0}, empty=0.0)


def test_a_mark_row_gives_its_open_and_its_close():
    panel = _built()
    _holds(panel.mark_open, {(5, 1): 50.5, (29, 2): 7.25})
    _holds(panel.mark_close, {(5, 1): 51.5, (29, 2): 8.25})


def test_each_cost_reads_its_own_frame():
    panel = _built()
    _holds(panel.cost, {(5, 0): 5.0, (6, 0): 6.5, (30, 2): 3.0})
    _holds(panel.cost10, {(5, 0): 10.0, (7, 0): 12.5, (30, 2): 4.0})


def test_opened_and_closed_are_the_rows_of_their_days():
    panel = _built()
    assert panel.opened.dtype == panel.closed.dtype == np.int64
    assert panel.opened.tolist() == [-48, 24, 0]
    assert panel.closed.tolist() == [perp_list.NEVER, 72, 216]


def test_rows_outside_the_window_are_left_out():
    """The second day alone: hours 24 to 47 of the frames land at rows 0 to 23, and every other row of them nowhere."""
    panel = _built(start=_START + timedelta(days=1), end=_START + timedelta(days=2))
    assert panel.hour0 == 473_376
    assert panel.opened.tolist() == [-72, 0, -24]
    assert panel.closed.tolist() == [perp_list.NEVER, 48, 192]
    _holds(panel.funding, {(5, 1): 3e-5}, hours=24)
    _holds(panel.trade_open, {(6, 2): 7.0}, hours=24)
    _holds(panel.trade_close, {(6, 2): 8.0}, hours=24)
    _holds(panel.usd, {(6, 2): 24.0}, hours=24, empty=0.0)
    _holds(panel.mark_open, {(5, 2): 7.25}, hours=24)
    _holds(panel.mark_close, {(5, 2): 8.25}, hours=24)
    _holds(panel.cost, {(6, 2): 3.0}, hours=24)
    _holds(panel.cost10, {(6, 2): 4.0}, hours=24)


def test_build_reads_three_columns_of_the_contracts():
    whole, three = _built(), _built(contracts=_frames()["contracts"].select("closed", "contract", "opened"))
    assert three.contracts == whole.contracts
    assert three.opened.tolist() == whole.opened.tolist()
    assert three.closed.tolist() == whole.closed.tolist()


@pytest.mark.parametrize("table", _TABLES)
def test_a_row_of_a_contract_the_contracts_lack_is_refused(table):
    frame = _frames()[table]
    stray = frame.head(1).with_columns(contract=pl.lit("PF_ZZZUSD"))
    with pytest.raises(perp_list.Refusal, match=rf"{table} .*PF_ZZZUSD"):
        _built(**{table: pl.concat([frame, stray])})


@pytest.mark.parametrize(
    "start",
    [
        datetime(2024, 1, 1, 1, tzinfo=UTC),
        datetime(2024, 1, 1, 0, 30, tzinfo=UTC),
        datetime(2024, 1, 1, tzinfo=timezone(timedelta(hours=1))),
        datetime(2024, 1, 1),
    ],
    ids=["an hour late", "half an hour late", "midnight of another zone", "midnight of no zone"],
)
def test_a_start_off_midnight_utc_is_refused(start):
    with pytest.raises(perp_list.Refusal, match="00:00 UTC"):
        _built(start=start)


def test_load_reads_the_two_sets_through_the_reader_and_builds(tmp_path):
    root = tmp_path / "data"
    frames = panel_frames()
    hourly_set.freeze_futures_hourly(
        raw=raw_pages(tmp_path),
        panel_dir=write_panel_set(root, frames),
        out_root=root / "kraken-futures-hourly",
        written_at="2026-12-26T00:00:00+00:00",
        source="made-up pages",
    )
    first = panel_hours()[0]
    reader = ObservedReader(root)

    loaded = pp.load(reader, start=first)

    own = {name: pl.read_parquet(root / "kraken-futures-hourly" / f"{name}.parquet") for name in ("trade", "mark", "cost10")}
    built = pp.build(**frames, **own, start=first)
    assert loaded.hour0 == built.hour0
    assert loaded.contracts == built.contracts == NAMES
    for name in ("opened", "closed", *_HOURLY):
        np.testing.assert_array_equal(getattr(loaded, name), getattr(built, name), err_msg=name)
    assert loaded.cost.shape == (_HOURS, 3)
    np.testing.assert_array_equal(loaded.cost, 5.0)
    np.testing.assert_allclose(loaded.cost10, 10.0, rtol=0, atol=1e-9)
    assert {name: sorted(told["files"]) for name, told in reader.block().items()} == {
        "kraken-futures-hourly": ["cost10.parquet", "mark.parquet", "trade.parquet"],
        "kraken-futures-panel": ["contracts.parquet", "costs.parquet", "funding.parquet"],
    }


def test_load_takes_the_window_and_the_two_sets_names(tmp_path):
    defaults = inspect.signature(pp.load).parameters
    assert defaults["start"].default is pp.START
    assert defaults["end"].default is pp.END
    assert (defaults["panel_set"].default, defaults["hourly_set"].default) == ("kraken-futures-panel", hourly_set.SET)

    root = tmp_path / "data"
    panel_dir = write_panel_set(root)
    hourly_set.freeze_futures_hourly(
        raw=raw_pages(tmp_path), panel_dir=panel_dir, out_root=root / "hourly-b", written_at="2026-12-26T00:00:00+00:00", source="x"
    )
    panel_dir.rename(root / "panel-b")
    first = panel_hours()[0]

    day = pp.load(ObservedReader(root), start=first, end=first + timedelta(days=1), panel_set="panel-b", hourly_set="hourly-b")

    assert day.cost.shape == (24, 3)
    np.testing.assert_array_equal(day.trade_open[:, 0], [100.0 + hour for hour in range(24)])
