from __future__ import annotations

import numpy as np
import pytest

from cli.alpha import perp_lines as pn
from cli.alpha import perp_list as pl
from cli.validation import deflated_sharpe_ratio

_HOUR0 = 473_352  # 2024-01-01T00:00Z
_FIVE = ("t", "stressed", "worst_year", "without_best", "without_market")


def _eq(got: object, want: object, tolerance: float = 1e-12) -> None:
    assert np.shape(got) == np.shape(want)
    np.testing.assert_allclose(got, want, rtol=0.0, atol=tolerance)


def _span(first: str, last: str) -> np.ndarray:
    return np.arange(np.datetime64(first, "D"), np.datetime64(last, "D") + np.timedelta64(1, "D"))


def _waves(days: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Three contracts' daily results, a fixed wave each around a gain of 0.0002, 0.00015 and 0.0001 a day, and a market of
    no drift."""
    i = np.arange(len(days))
    waves = 0.002 * np.stack([np.sin(0.7 * i), np.sin(1.9 * i + 1.0), np.sin(2.6 * i + 2.0)], axis=1)
    return waves + [0.0002, 0.00015, 0.0001], 0.02 * np.sin(1.3 * i)


_DAYS = _span("2024-01-01", "2025-12-31")
_IN_2025 = _DAYS >= np.datetime64("2025-01-01")
_NET, _MARKET = _waves(_DAYS)


def _read(net: np.ndarray, stressed: np.ndarray | None = None, market: np.ndarray = _MARKET) -> pn.Lines:
    return pn.read(net, 0.5 * net if stressed is None else stressed, _DAYS, market)


def _passed(lines: pn.Lines) -> dict[str, bool]:
    return {name: getattr(lines, name) >= 2.0 if name == "t" else getattr(lines, name) > 0.0 for name in _FIVE}


def _fails_alone(lines: pn.Lines, failed: str) -> None:
    assert _passed(lines) == {name: name != failed for name in _FIVE}
    assert lines.ahead is False


@pytest.mark.parametrize(
    ("z", "plain", "allowed"),
    [
        ([0.01, 0.02, 0.03, 0.02, 0.01, 0.00, -0.01, -0.02, -0.01, 0.00, 0.01, 0.02], 1.5421992019121198, 1.1221147420988693),
        ([0.01, -0.02, 0.03, 0.01, -0.01, 0.02, 0.00, 0.04, -0.03, 0.02, 0.01, -0.01], 0.9784534866702989, 1.9569069733405977),
        ([1.1, -0.9] * 6, 0.33166247903554014, 0.6633249580710803),
    ],
    ids=["carried-over", "the-floor-binds", "alternating"],
)
def test_t_stats_as_written_before_any_result(z, plain, allowed):
    _eq(pn.t_stats(np.array(z)), (plain, allowed))


def test_t_stats_refuses_a_series_too_short_or_of_no_variance():
    seven = np.array([0.01, 0.02, 0.03, 0.02, 0.01, 0.0, -0.01])
    assert np.all(np.isfinite(pn.t_stats(seven)))
    with pytest.raises(pl.Refusal, match="a t over 5 lags needs 7 results, and the series has 6"):
        pn.t_stats(seven[:6])
    with pytest.raises(pl.Refusal, match="a t over 2 lags needs 4 results, and the series has 3"):
        pn.t_stats(seven[:3], lags=2)
    with pytest.raises(pl.Refusal, match="a t needs a series that varies"):
        pn.t_stats(np.full(12, 0.01))


def test_the_base_table_passes_all_five():
    lines = _read(_NET)
    total = _NET.sum(axis=1)
    assert _passed(lines) == dict.fromkeys(_FIVE, True)
    assert lines.ahead is True
    assert lines.t == pn.t_stats(total)[1]
    _eq(lines.net, total.sum())
    _eq(lines.stressed, 0.5 * total.sum())
    _eq(lines.worst_year, min(total[~_IN_2025].sum(), total[_IN_2025].sum()))
    _eq(lines.without_best, _NET[:, 1:].sum())
    _eq(lines.slope, np.polyfit(_MARKET, total, 1)[0])
    _eq(lines.without_market, total.sum() - lines.slope * _MARKET.sum())


@pytest.mark.parametrize("stressed", [np.zeros_like(_NET), -_NET], ids=["at-zero", "below-zero"])
def test_a_stressed_net_at_or_below_zero_fails_alone(stressed):
    lines = _read(_NET, stressed)
    assert lines.stressed <= 0.0
    _fails_alone(lines, "stressed")


def test_a_whole_year_below_zero_fails_alone():
    net = _NET.copy()
    net[_IN_2025] -= 0.00017
    lines = _read(net)
    _eq(lines.worst_year, net[_IN_2025].sum())
    assert lines.worst_year < 0.0 < lines.net
    _fails_alone(lines, "worst_year")


def test_one_contract_carrying_more_than_the_total_fails_alone():
    net = _NET + [0.0006, -0.0003, -0.0003]
    lines = _read(net)
    assert net[:, 0].sum() > lines.net > 0.0
    _eq(lines.without_best, net[:, 1:].sum())
    _fails_alone(lines, "without_best")


def test_a_result_that_is_half_the_market_less_a_fixed_loss_fails_alone():
    market = 0.004 + 0.01 * np.sin(1.3 * np.arange(len(_DAYS)))
    net = np.outer(0.5 * market - 0.0005, [0.5, 0.3, 0.2])
    lines = _read(net, market=market)
    _eq(lines.slope, 0.5)
    _eq(lines.without_market, -len(_DAYS) * 0.0005, 1e-9)
    _fails_alone(lines, "without_market")


@pytest.mark.parametrize("aimed", [1.99, 2.01], ids=["below", "above"])
def test_t_either_side_of_the_mark(aimed):
    """The base table's waves around means scaled to the t aimed at: the allowance reads the waves alone, so the t moves in
    proportion to the mean."""
    mean = _NET.mean(axis=0)
    net = _NET - mean + mean * (aimed / pn.t_stats(_NET.sum(axis=1))[1])
    t = pn.t_stats(net.sum(axis=1))[1]
    lines = _read(net)
    assert lines.t == t
    if aimed < 2.0:
        assert 1.98 < t < 2.0
        _fails_alone(lines, "t")
    else:
        assert 2.0 < t < 2.02
        assert _passed(lines) == dict.fromkeys(_FIVE, True)
        assert lines.ahead is True


def test_deflated_is_the_deflated_sharpe_at_ten_tries():
    total = _NET.sum(axis=1)
    lines = _read(_NET)
    _eq(lines.deflated, deflated_sharpe_ratio(float(total.mean() / total.std(ddof=1)), 731, 10, 1 / 731))
    assert 0.9 < lines.deflated < 0.99999
    _eq(deflated_sharpe_ratio(0.07, 882, 10, 1 / 882), 0.6926561419555115)


@pytest.mark.parametrize(("first", "last"), [("2023-11-01", "2023-12-31"), ("2026-01-01", "2026-03-31")], ids=["2023", "2026"])
def test_partial_years_do_not_count(first, last):
    days = _span("2023-11-01", "2026-03-31")
    net, market = _waves(days)
    part = (days >= np.datetime64(first)) & (days <= np.datetime64(last))
    net[part] -= 0.001
    assert net[part].sum() < 0.0
    year = days.astype("datetime64[Y]")
    whole = [net[year == np.datetime64(name, "Y")].sum() for name in ("2024", "2025")]
    lines = pn.read(net, net, days, market)
    _eq(lines.worst_year, min(whole))
    assert lines.worst_year > 0.0


@pytest.mark.parametrize("short", ["net", "stressed", "days", "market"])
def test_inputs_of_unequal_lengths_are_refused(short):
    given = {"net": _NET, "stressed": 0.5 * _NET, "days": _DAYS, "market": _MARKET}
    given[short] = given[short][:-1]
    lengths = {name: 730 if name == short else 731 for name in given}
    with pytest.raises(pl.Refusal) as refused:
        pn.read(**given)
    assert str(refused.value) == (
        f"net, stressed, days and market hold a row a day, each as long as the others, and these are not: {lengths}"
    )


def test_a_window_without_a_whole_year_is_refused():
    days = _span("2024-03-01", "2024-11-30")
    net, market = _waves(days)
    with pytest.raises(pl.Refusal, match="2024-03-01 to 2024-11-30 holds no whole calendar year"):
        pn.read(net, net, days, market)


def test_the_three_tax_readings_by_hand():
    """Two contracts' yearly totals, each of a gain and a loss on two days: A +0.10 and B -0.04 in 2024, A -0.02 and B +0.06
    in 2025."""
    net = np.zeros((len(_DAYS), 2))
    net[[10, 200], 0] = 0.13, -0.03
    net[[50, 300], 1] = -0.05, 0.01
    net[[400, 700], 0] = -0.03, 0.01
    net[[500, 600], 1] = 0.08, -0.02
    lines = _read(net)
    _eq(lines.net, 0.10)
    _eq(lines.after_flat_tax, 0.073625)
    _eq(lines.after_top_tax, 0.052525)
    _eq(lines.after_tax_without_offset, 0.0578)
    alone = _read(net[:, :1])  # 2025's loss comes after 2024's gain, and is set against nothing
    _eq(alone.after_flat_tax, 0.08 - 0.26375 * 0.10)
    _eq(alone.after_top_tax, 0.08 - 0.47475 * 0.10)


@pytest.mark.parametrize(
    ("rows", "jump", "want"),
    [(72, 30, [0.0, 0.10, 0.0]), (48, 1, [0.10, 0.0]), (49, 24, [0.0, 0.10, 0.0])],
    ids=["mid-day", "row-1", "midnight-and-a-trailing-hour"],
)
def test_market_days_books_a_move_at_its_own_row(rows, jump, want):
    price = np.full(rows, 100.0)
    price[jump:] = 110.0
    _eq(pn.market_days(price, _HOUR0), want)
