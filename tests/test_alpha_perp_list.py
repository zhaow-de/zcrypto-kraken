from __future__ import annotations

import numpy as np
import pytest

from cli.alpha import perp_list as pl
from cli.alpha.errors import AlphaError
from tests.perp_fixtures import flat_panel

_ROW = 744  # 2024-02-01T00:00Z on `flat_panel()`
_LINES = ("open", "volume", "cost", "funding")
_HOURLY = ("trade_open", "trade_close", "usd", "mark_open", "mark_close", "cost", "cost10", "funding")


def _days_of_usd(panel: pl.Panel, first_row: int, totals: list[int], contract: int = 0) -> None:
    """Whole days of `contract` from `first_row`, each summing to its total exactly: integers, the remainder in the last hour."""
    for day, total in enumerate(totals):
        hours = np.full(24, float(total // 24))
        hours[-1] += total - 24 * (total // 24)
        panel.usd[first_row + 24 * day : first_row + 24 * (day + 1), contract] = hours


def _unknown_first(hourly: np.ndarray, known: int, contract: int = 0) -> None:
    """Leaves `known` finite hours of the 720 before `_ROW`: the unknown ones are the window's first, so that a window an hour
    late drops one of them."""
    hourly[_ROW - pl.WINDOW_HOURS : _ROW - known, contract] = np.nan


def _a_is(panel: pl.Panel, line: str, holds: bool) -> None:
    """Contract A stands or falls by `line` alone, and the list with it."""
    lines = pl.conditions(panel, _ROW)
    assert tuple(lines) == _LINES
    for name in _LINES:
        assert lines[name].tolist() == [holds if name == line else True, True, True], name
    assert pl.month_list(panel, _ROW).tolist() == [holds, True, True]


def _cut(panel: pl.Panel, row: int) -> pl.Panel:
    """`panel` with nothing at or after `row`: no candle, no cost, no funding, no closing."""
    hourly = {name: getattr(panel, name).copy() for name in _HOURLY}
    for name, values in hourly.items():
        values[row:] = 0.0 if name == "usd" else np.nan
    return panel._replace(closed=np.where(panel.closed > row, pl.NEVER, panel.closed), **hourly)


def test_month_rows_are_the_month_starts_with_720_hours_behind_them():
    assert pl.month_rows(flat_panel()) == [744, 1440, 2184]


def test_a_panel_from_2023_09_30_first_lists_2023_11():
    panel = flat_panel(days=150, hour0=471_120)
    assert pl.month_rows(panel) == [768, 1488, 2232, 2976]
    assert (np.datetime64(471_120 // 24, "D") + np.arange(150).astype("timedelta64[D]"))[768 // 24] == np.datetime64("2023-11-01")
    assert pl.listed(panel, np.array([24, 764, 768])).tolist() == [[False] * 3, [False] * 3, [True] * 3]


def test_an_unchanged_panel_lists_all_three():
    _a_is(flat_panel(), "open", True)


def test_a_contract_is_listed_from_its_2160th_hour():
    panel = flat_panel()
    panel.opened[0] = _ROW - 2160
    assert panel.opened[0] == -1416
    _a_is(panel, "open", True)
    panel.opened[0] = -1415
    _a_is(panel, "open", False)


def test_a_contract_closed_at_the_month_start_is_off():
    panel = flat_panel()
    panel.closed[0] = 744
    _a_is(panel, "open", False)
    panel.closed[0] = 768
    _a_is(panel, "open", True)


def test_the_volume_line_is_a_median_day_of_a_million():
    panel = flat_panel()
    _days_of_usd(panel, _ROW - 720, [900_000] * 15 + [1_100_000] * 15)
    _a_is(panel, "volume", True)
    _days_of_usd(panel, _ROW - 720, [900_000] * 16 + [1_100_000] * 14)
    _a_is(panel, "volume", False)


def test_the_cost_line_needs_360_recorded_hours():
    panel = flat_panel()
    _unknown_first(panel.cost, 360)
    assert np.isfinite(panel.cost[_ROW - 720 : _ROW, 0]).sum() == 360
    _a_is(panel, "cost", True)
    _unknown_first(panel.cost, 359)
    _a_is(panel, "cost", False)


def test_the_cost_line_is_a_median_of_10_bp():
    panel = flat_panel()
    panel.cost[:, 0] = 10.0
    _a_is(panel, "cost", True)
    panel.cost[:, 0] = 10.01
    _a_is(panel, "cost", False)


def test_the_funding_line_needs_648_known_hours():
    panel = flat_panel()
    _unknown_first(panel.funding, 648)
    assert np.isfinite(panel.funding[_ROW - 720 : _ROW, 0]).sum() == 648
    _a_is(panel, "funding", True)
    _unknown_first(panel.funding, 647)
    _a_is(panel, "funding", False)


@pytest.mark.parametrize("pegged", ["PF_USDCUSD", "PF_USDTUSD", "PF_PAXGUSD", "PF_XAUTUSD"])
def test_a_pegged_contract_is_never_listed(pegged):
    panel = flat_panel(names=("PF_AAAUSD", "PF_BBBUSD", "PF_CCCUSD", pegged))
    assert all(lines.all() for lines in pl.conditions(panel, _ROW).values())
    assert pl.month_list(panel, _ROW).tolist() == [True, True, True, False]


def _cost_late() -> pl.Panel:
    panel = flat_panel()
    _unknown_first(panel.cost, 359)
    return panel


def _funding_late() -> pl.Panel:
    panel = flat_panel()
    _unknown_first(panel.funding, 647)
    return panel


def _volume_late() -> pl.Panel:
    panel = flat_panel()
    _days_of_usd(panel, _ROW - 720, [900_000] * 16 + [1_100_000] * 14 + [1_100_000] * ((len(panel.usd) - _ROW) // 24))
    return panel


@pytest.mark.parametrize("build", [_cost_late, _funding_late, _volume_late], ids=["cost", "funding", "volume"])
def test_the_list_reads_nothing_at_or_after_its_month(build):
    # A fails on what lies before the month and would pass on what lies after it.
    panel = build()
    after = {name: getattr(panel, name)[_ROW:] for name in _HOURLY}
    late = panel._replace(hour0=panel.hour0 + _ROW, opened=panel.opened - _ROW, **after)
    assert pl.month_list(late, 720).tolist() == [True, True, True]
    before = pl.month_list(panel, _ROW)
    assert before.tolist() == [False, True, True]
    assert pl.month_list(_cut(panel, _ROW), _ROW).tolist() == before.tolist()


def test_the_cut_leaves_nothing_at_or_after_its_row():
    panel = flat_panel()
    panel.closed[:] = [744, 745, pl.NEVER]
    cut = _cut(panel, _ROW)
    assert cut.closed.tolist() == [744, pl.NEVER, pl.NEVER]
    assert not cut.usd[_ROW:].any() and (cut.usd[:_ROW] == 50_000.0).all()
    for name in set(_HOURLY) - {"usd"}:
        assert np.isnan(getattr(cut, name)[_ROW:]).all() and np.isfinite(getattr(cut, name)[:_ROW]).all(), name
    assert set(_HOURLY) == {name for name in pl.Panel._fields if np.ndim(getattr(panel, name)) == 2}


def test_a_month_start_without_its_720_hours_is_refused():
    panel = flat_panel()
    for read in (pl.conditions, pl.month_list):
        with pytest.raises(pl.Refusal, match="720 hours"):
            read(panel, 696)
        with pytest.raises(pl.Refusal, match="day"):
            read(panel, 745)
    assert issubclass(pl.Refusal, AlphaError) and issubclass(pl.Refusal, ValueError)
    assert pl.Refusal.__mro__.index(AlphaError) < pl.Refusal.__mro__.index(ValueError)


def _caps(panel: pl.Panel, row: int) -> list[float]:
    caps = pl.position_caps(panel, np.array([row]))
    assert caps.shape == (1, len(panel.contracts))
    return caps[0].tolist()


def test_a_cap_is_one_percent_of_the_median_day_over_the_book():
    np.testing.assert_allclose(_caps(flat_panel(), 748), [0.12, 0.12, 0.12], rtol=0, atol=1e-12)


def test_a_cap_is_a_median_and_not_a_mean():
    panel = flat_panel()
    _days_of_usd(panel, 24, [900_000] * 16 + [1_500_000] * 14)
    np.testing.assert_allclose(_caps(panel, 748), [0.09, 0.12, 0.12], rtol=0, atol=1e-12)


def test_a_cap_reads_nothing_of_the_decisions_own_day():
    panel = flat_panel()
    _days_of_usd(panel, 24, [900_000] * 15 + [1_100_000] * 15 + [3_000_000])
    assert panel.usd[744:768, 0].sum() == 3_000_000.0
    np.testing.assert_allclose(_caps(panel, 748), [0.10, 0.12, 0.12], rtol=0, atol=1e-12)


def test_a_cap_is_zero_without_30_whole_days_behind_the_decisions_day():
    caps = pl.position_caps(flat_panel(), np.array([700, 719, 720]))
    np.testing.assert_allclose(caps, [[0.0] * 3, [0.0] * 3, [0.12] * 3], rtol=0, atol=1e-12)


def test_listed_gives_a_decision_the_list_of_its_month():
    panel = flat_panel()
    panel.closed[1] = 1008
    panel.opened[2] = -720
    assert pl.month_list(panel, 744).tolist() == [True, True, False]
    assert pl.month_list(panel, 1440).tolist() == [True, False, True]
    assert pl.listed(panel, np.array([700, 748, 1436, 1440, 1444])).tolist() == [
        [False, False, False],
        [True, True, False],
        [True, True, False],
        [True, False, True],
        [True, False, True],
    ]
