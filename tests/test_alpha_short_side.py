from datetime import UTC, datetime, timedelta

from pytest import approx, raises

from cli.alpha import AlphaError, short_side
from cli.portfolio.crossfreq_system import CrossfreqSystemConfig

CONFIG = CrossfreqSystemConfig()


def _book(**named: list[float]) -> dict[str, list[float]]:
    return {a: named.get(a, [0.0, 0.0]) for a in CONFIG.assets}


def test_the_sleeve_is_the_arms_mean_short_part_on_the_core_while_the_state_holds():
    arms = [
        {"BTC": [-0.2, -0.4, 0.3], "ADA": [-0.1, -0.1, -0.1]},
        {"BTC": [-0.4, 0.0, -0.1], "ADA": [0.0, 0.0, 0.0]},
    ]

    got = short_side.short_sleeve(arms, [True, False, True], core=("BTC",))

    assert got == {"BTC": [approx(-0.3), 0.0, -0.05], "ADA": [0.0, 0.0, 0.0]}


def test_the_book_adds_the_short_to_the_a2_sleeve_before_the_caps():
    sleeves = {s: _book(BTC=[0.3, 0.3], ETH=[0.9, 0.9]) for s in ("B", "A1", "A2")}

    got = short_side.book_positions(sleeves, _book(BTC=[-1.5, -0.6]), config=CONFIG)

    assert got == _book(BTC=[-CONFIG.short_cap, approx(0.1)], ETH=[CONFIG.long_cap, CONFIG.long_cap])

    every_asset = {a: [0.3, 0.3] for a in CONFIG.assets} | {"BTC": [3.0, 3.0]}
    limited = short_side.book_positions(dict.fromkeys(sleeves, every_asset), _book(), config=CONFIG)
    assert limited == {a: [approx(0.1), approx(0.1)] for a in CONFIG.assets}


def test_a_funding_print_belongs_to_the_return_index_it_settles_in():
    t0 = datetime(2026, 1, 1, tzinfo=UTC)
    h4_ts = [t0 + timedelta(hours=4 * k) for k in range(5)]
    prints_ts = [t0 + timedelta(hours=12, milliseconds=4), t0 + timedelta(hours=14), t0 + timedelta(hours=20)]

    assert short_side.funding_by_index(prints_ts, [0.001, 0.0005, 0.002], h4_ts) == [None, 0.001, approx(0.0005), 0.002]

    at_its_start = [t0 + timedelta(hours=4), t0 + timedelta(hours=8)]
    assert short_side.funding_by_index(at_its_start, [0.003, 0.001], h4_ts)[0] == 0.001


def test_funding_prints_not_strictly_increasing_by_the_hour_are_refused():
    t0 = datetime(2026, 1, 1, tzinfo=UTC)
    h4_ts = [t0, t0 + timedelta(hours=4)]
    one_hour = [t0 + timedelta(hours=8), t0 + timedelta(hours=8, minutes=30)]

    with raises(AlphaError, match="strictly increasing"):
        short_side.funding_by_index(one_hour, [0.001, 0.002], h4_ts)


def test_a_funding_series_with_no_print_is_refused():
    t0 = datetime(2026, 1, 1, tzinfo=UTC)

    with raises(AlphaError, match="at least one print"):
        short_side.funding_by_index([], [], [t0, t0 + timedelta(hours=4)])


def test_the_worst_rally_is_read_inside_a_spell_alone():
    assert short_side.spells([False, True, True, False, True]) == [(1, 3), (4, 5)]

    short = [0.0, 0.1, 0.1, 0.0]
    assert short_side.worst_rally([5.0, 8.0, 6.0, 12.0, 9.0], short) == approx(1.0)
    assert short_side.worst_rally([5.0, 8.0, 6.0, None, 9.0], short) == 0.0
    assert short_side.worst_rally([4.0, 4.0, 9.0, 9.0], [0.1, 0.0, 0.1]) == 0.0


def test_each_part_pays_its_own_cost_and_stress_multiplies_every_charge_and_no_receipt():
    positions = _book(BTC=[-0.1, -0.05], ETH=[0.2, 0.2])
    returns = _book(BTC=[-0.02, 0.01], ETH=[0.01, 0.0])

    def net(**pricing) -> list[float]:
        return short_side.book_net(positions, returns, [0, 0, 0], config=CONFIG, **pricing)[0]

    margin = {"short_cost": 0.006, "carry": {"BTC": 0.0002}, "funding": {}}
    assert net(**margin) == approx([0.004 - 0.3 * 0.006 - 0.2 * 0.0002, -0.0005 - 0.05 * 0.006 - 0.05 * 0.0002])
    assert net(**margin, stress=1.5) == approx(
        [0.004 - 1.5 * (0.3 * 0.006 + 0.2 * 0.0002), -0.0005 - 1.5 * (0.05 * 0.006 + 0.05 * 0.0002)]
    )

    futures = {"short_cost": 0.0025, "carry": {}, "funding": {"BTC": [0.001, -0.002]}}
    assert net(**futures) == approx([0.004 - 0.2 * 0.006 - 0.1 * 0.0025 + 0.1 * 0.001, -0.0005 - 0.05 * 0.0025 - 0.05 * 0.002])
    assert net(**futures, stress=1.5) == approx(
        [0.004 - 1.5 * (0.2 * 0.006 + 0.1 * 0.0025) + 0.1 * 0.001, -0.0005 - 1.5 * 0.05 * 0.0045]
    )
