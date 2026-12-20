"""Synthetic cases of cli/portfolio/a_family_books.py: gated-B1, the bar-start year slices, the short carry, the
registered dispersions, and groups A's and B's figures, each gap's candidates parting and each net charged the cost
its inputs were built at.
"""

import math
import random
import re
import statistics
from datetime import UTC, datetime, timedelta

import pytest

from cli.portfolio import a_family_books
from cli.portfolio.a_family_books import (
    bar_start_year_slices,
    gated_b1_net,
    gated_b1_positions,
    group_a_figures,
    group_a_inputs,
    group_b_figures,
    group_b_inputs,
    registered_var_trials,
    short_carry,
)
from cli.portfolio.record43_book import ASSETS, COST_PER_SIDE, QA_BUILDER_TOLERANCE
from cli.portfolio.record44_legs import REGISTRY_PATH, a1_family_var_trials_4h
from cli.registry import TrialRegistry
from cli.validation import max_drawdown, sharpe

# The real daily set's first stamp, so a set's 2014 holds gated-B1 bars after its gate opens at bar 199.
START = datetime(2013, 9, 10, tzinfo=UTC)
N_STAMPS = 520
TURN = 300  # the mixed set's bull run ends here and its bear run begins
VAR_TRIALS = 1e-5
N_TRIALS_A, N_TRIALS_B = 24, 32
B_LOOKBACKS = (10, 20, 40)


def _walk(*, seed: int, bear_from: int | None) -> dict[str, list[float | None]]:
    rng = random.Random(seed)
    prices: dict[str, list[float | None]] = {}
    for i, asset in enumerate(ASSETS):
        price, series = 10.0 * (i + 1), []
        for k in range(N_STAMPS):
            series.append(price)
            drift = -0.006 if bear_from is not None and k >= bear_from else 0.004
            price *= math.exp(rng.gauss(drift, 0.03))
        prices[asset] = series
    return prices


def _recorder(monkeypatch, name: str) -> list[tuple[tuple, dict, object]]:
    """`a_family_books.<name>` stood in by a recorder of each call's arguments and result that calls through."""
    calls: list[tuple[tuple, dict, object]] = []
    real = getattr(a_family_books, name)

    def record(*args, **kwargs):
        result = real(*args, **kwargs)
        calls.append((args, kwargs, result))
        return result

    monkeypatch.setattr(a_family_books, name, record)
    return calls


def _same_series(a: list[float], b: list[float]) -> bool:
    return len(a) == len(b) and all(abs(x - y) <= QA_BUILDER_TOLERANCE for x, y in zip(a, b))


@pytest.fixture(scope="module")
def stamps() -> list[datetime]:
    return [START + timedelta(days=k) for k in range(N_STAMPS)]


@pytest.fixture(scope="module")
def a_inputs(stamps):
    """Group A on a bull run turning bear, so the book goes short and pays carry."""
    return group_a_inputs(stamps, _walk(seed=17, bear_from=TURN), short_band=0.0, target_vol=0.10)


@pytest.fixture(scope="module")
def b_inputs(stamps):
    return group_b_inputs(stamps, _walk(seed=17, bear_from=TURN), lookbacks=B_LOOKBACKS, short_on=True, target_vol=0.12)


@pytest.fixture(scope="module")
def free_inputs(stamps):
    """Groups A and B at no cost on a bull run, where A1's confirmed bear never fires and B is long/flat."""
    bull = _walk(seed=17, bear_from=None)
    return (
        group_a_inputs(stamps, bull, short_band=0.0, target_vol=0.10, cost_per_side=0.0),
        group_b_inputs(stamps, bull, lookbacks=B_LOOKBACKS, short_on=False, target_vol=0.12, cost_per_side=0.0),
    )


def test_a_bar_start_year_is_its_start_stamps_and_the_stubs_go_only_when_asked():
    ts = [
        datetime(2013, 12, 30, tzinfo=UTC),
        datetime(2013, 12, 31, tzinfo=UTC),
        datetime(2014, 1, 1, tzinfo=UTC),
        datetime(2025, 12, 31, tzinfo=UTC),
        datetime(2026, 1, 1, tzinfo=UTC),
        datetime(2026, 1, 2, tzinfo=UTC),
    ]
    returns = [0.1, 0.2, 0.3, 0.4, 0.5]

    assert bar_start_year_slices(returns, ts, drop_stubs=False) == {"2013": [0.1, 0.2], "2014": [0.3], "2025": [0.4], "2026": [0.5]}
    assert bar_start_year_slices(returns, ts, drop_stubs=True) == {"2014": [0.3], "2025": [0.4]}


def test_gated_b1_is_btcs_gated_vol_target_and_its_net_charges_its_own_turnover():
    close = [100.0]
    for k in range(259):
        close.append(close[k] * (1 + 0.01 + 0.02 * math.sin(1.3 * k)))
    returns = [close[k + 1] / close[k] - 1 for k in range(259)]
    target = 0.10 / math.sqrt(365)
    vol = {k: target / statistics.stdev(returns[k - 30 : k]) for k in range(195, 259)}
    # The set's premises: the 200-bar gate cannot open before bar 199 and is open from it on, and the vol target moves
    # every bar below its cap of 1.
    assert all(close[k] > statistics.mean(close[k - 199 : k + 1]) for k in range(199, 259))
    assert all(vol[k] < 1.0 for k in vol)
    assert all(vol[k] != vol[k - 1] for k in range(196, 259))
    expected = {k: vol[k] if k >= 199 else 0.0 for k in range(195, 259)}
    cost = 0.0045000000000000005

    positions = gated_b1_positions({"BTC": close})
    net = gated_b1_net({"BTC": close}, cost_per_side=cost)

    assert len(positions) == 259
    assert positions[195:] == pytest.approx([expected[k] for k in range(195, 259)], abs=QA_BUILDER_TOLERANCE)
    hand = [expected[k] * returns[k] - abs(expected[k] - expected[k - 1]) * cost for k in range(199, 259)]
    assert net[199:] == pytest.approx(hand, abs=QA_BUILDER_TOLERANCE)


def test_the_carry_charges_only_short_positions_at_each_assets_high_band_rate_for_24_hours():
    positions = {asset: [0.0, 0.0, 0.0] for asset in ASSETS}
    positions["BTC"] = [-0.5, 0.0, -0.25]
    positions["ETH"] = [-0.2, -0.4, 0.0]
    positions["SOL"] = [0.3, 0.3, 0.3]

    carry = short_carry(positions, 3)

    # An opening charge and six 4-hourly rollovers: BTC's high band 0.0002, ETH's 0.0004; SOL's long pays nothing.
    want = [0.5 * 0.0002 * 7 + 0.2 * 0.0004 * 7, 0.4 * 0.0004 * 7, 0.25 * 0.0002 * 7]
    assert carry == pytest.approx(want, abs=QA_BUILDER_TOLERANCE)


def _a_gross_parts(request, monkeypatch):
    inputs = request.getfixturevalue("a_inputs")
    assert any(inputs.carry), "the set's book never goes short, so the carry is not seen"
    bar_calls = _recorder(monkeypatch, "literal_kill_bar")
    sharpe_calls = _recorder(monkeypatch, "sharpe")
    by_candidate = {}
    for candidate, gross in (("positions", inputs.zero_fee_book), ("book_base", inputs.book_base_returns)):
        bar_calls.clear()
        sharpe_calls.clear()
        expected = [g - t * inputs.cost_per_side - c for g, t, c in zip(gross, inputs.turnover, inputs.carry)]

        figures = group_a_figures(inputs, a_gross=candidate, n_trials=N_TRIALS_A, var_trials=VAR_TRIALS)

        # The net `net_of_cost_sharpe` reads is this candidate's.
        assert sharpe_calls, f"{candidate}: sharpe was not called"
        reads = [result for args, _, result in sharpe_calls if _same_series(args[0], expected)]
        assert reads, f"{candidate}: no Sharpe was read from this candidate's net"
        assert reads[-1] * math.sqrt(365) == pytest.approx(figures["net_of_cost_sharpe"], abs=QA_BUILDER_TOLERANCE)
        # The cost series the bar receives is the same net.
        assert bar_calls, f"{candidate}: literal_kill_bar was not called"
        stressed = bar_calls[-1][1]["cost_stressed_returns"]
        assert _same_series(stressed, expected)
        assert sharpe(stressed) * math.sqrt(365) == pytest.approx(figures["net_of_cost_sharpe"], abs=QA_BUILDER_TOLERANCE)
        by_candidate[candidate] = figures["net_of_cost_sharpe"]
    assert abs(by_candidate["positions"] - by_candidate["book_base"]) > 1e3 * QA_BUILDER_TOLERANCE


def _b_maxdd_parts(request, monkeypatch):
    inputs = request.getfixturevalue("b_inputs")
    expected = {"zero_fee": max_drawdown(inputs.zero_fee_book), "net": max_drawdown(inputs.net)}
    assert abs(expected["zero_fee"] - expected["net"]) > 1e3 * QA_BUILDER_TOLERANCE
    for candidate, value in expected.items():
        figures = group_b_figures(inputs, b_maxdd=candidate, b_bench2014="zero_fee", n_trials=N_TRIALS_B, var_trials=VAR_TRIALS)
        assert figures["max_drawdown"] == value, candidate


def _b_bench2014_parts(request, monkeypatch):
    inputs = request.getfixturevalue("b_inputs")
    in_2014 = [k for k in range(len(inputs.gated_b1_net)) if inputs.ts[k].year == 2014]
    expected = {
        "zero_fee": sharpe([inputs.gated_b1_zero_fee[k] for k in in_2014]),
        "net": sharpe([inputs.gated_b1_net[k] for k in in_2014]),
    }
    assert abs(expected["zero_fee"] - expected["net"]) > 1e3 * QA_BUILDER_TOLERANCE
    for candidate, value in expected.items():
        figures = group_b_figures(inputs, b_maxdd="zero_fee", b_bench2014=candidate, n_trials=N_TRIALS_B, var_trials=VAR_TRIALS)
        assert figures["gated_b1_2014_pp_sharpe"] == value, candidate


_PARTS = {"a_gross": _a_gross_parts, "b_maxdd": _b_maxdd_parts, "b_bench2014": _b_bench2014_parts}


@pytest.mark.parametrize("gap", list(_PARTS))
def test_the_candidates_part(gap, request, monkeypatch):
    _PARTS[gap](request, monkeypatch)


def test_group_a_and_b_figures_carry_every_stored_key(a_inputs, b_inputs):
    metrics = {r.trial_id: r.metrics for r in TrialRegistry(REGISTRY_PATH).records}
    figures = {
        17: group_a_figures(a_inputs, a_gross="positions", n_trials=N_TRIALS_A, var_trials=VAR_TRIALS),
        25: group_b_figures(b_inputs, b_maxdd="zero_fee", b_bench2014="zero_fee", n_trials=N_TRIALS_B, var_trials=VAR_TRIALS),
    }
    beside = {
        17: {"gated_b1_net_sharpe", "leg_net_of_cost_ge_gated_b1"},
        25: {"gated_b1_net_sharpe", "gated_b1_net_sharpe_postwarmup", "gated_b1_2014_pp_sharpe", "leg_net_of_cost_ge_gated_b1"},
    }
    for record_id, figure in figures.items():
        stored = metrics[record_id]
        assert set(figure) == set(stored) | beside[record_id], record_id
        # Each stored key's value has the stored value's type: a flag an int, a figure a float.
        assert {key: type(figure[key]) for key in stored} == {key: type(value) for key, value in stored.items()}, record_id


def test_the_net_of_cost_legs_hold_at_equality_and_need_both_windows(a_inputs, b_inputs):
    gated = a_inputs.gated_b1_net
    zeros = [0.0] * len(gated)
    level = a_inputs._replace(zero_fee_book=gated, turnover=zeros, carry=zeros)
    lowered = level._replace(zero_fee_book=[x - 1e-4 for x in gated])

    figures = group_a_figures(level, a_gross="positions", n_trials=N_TRIALS_A, var_trials=VAR_TRIALS)
    assert figures["net_of_cost_sharpe"] == figures["gated_b1_net_sharpe"]
    assert figures["leg_net_of_cost_ge_gated_b1"] == 1
    figures = group_a_figures(lowered, a_gross="positions", n_trials=N_TRIALS_A, var_trials=VAR_TRIALS)
    assert figures["net_of_cost_sharpe"] < figures["gated_b1_net_sharpe"]
    assert figures["leg_net_of_cost_ge_gated_b1"] == 0

    gated = b_inputs.gated_b1_net
    # A shift of 0.01 on each of the first 200 bars outweighs whatever gated-B1 earns after them, of either sign.
    variants = {
        "level": (gated, "==", "==", 1),
        "lowered before bar 200": ([x - 0.01 if k < 200 else x for k, x in enumerate(gated)], "<", "==", 0),
        "lowered from bar 200, raised before": ([x + 0.01 if k < 200 else x - 1e-5 for k, x in enumerate(gated)], ">=", "<", 0),
    }
    compare = {"==": lambda a, b: a == b, "<": lambda a, b: a < b, ">=": lambda a, b: a >= b}
    for name, (net, full, warm, leg) in variants.items():
        figures = group_b_figures(
            b_inputs._replace(net=net), b_maxdd="zero_fee", b_bench2014="zero_fee", n_trials=N_TRIALS_B, var_trials=VAR_TRIALS
        )
        assert compare[full](figures["net_of_cost_sharpe"], figures["gated_b1_net_sharpe"]), name
        assert compare[warm](figures["net_of_cost_sharpe_postwarmup"], figures["gated_b1_net_sharpe_postwarmup"]), name
        assert figures["leg_net_of_cost_ge_gated_b1"] == leg, name


@pytest.mark.parametrize("a_gross", ["positions", "book_base"])
def test_a_zero_cost_net_is_the_zero_fee_book_when_nothing_is_short(a_gross, free_inputs, monkeypatch):
    a_inputs, b_inputs = free_inputs
    for inputs in free_inputs:
        assert inputs.cost_per_side == 0.0
        assert all(p >= 0.0 for asset in ASSETS for p in inputs.asset_positions[asset])
        assert not any(inputs.carry)
        # The books trade, so a net charged COST_PER_SIDE in place of the inputs' cost would part from the gross.
        assert max(inputs.turnover) * COST_PER_SIDE > 1e3 * QA_BUILDER_TOLERANCE
    bar_calls = _recorder(monkeypatch, "literal_kill_bar")

    a = group_a_figures(a_inputs, a_gross=a_gross, n_trials=N_TRIALS_A, var_trials=VAR_TRIALS)

    gross = a_inputs.zero_fee_book if a_gross == "positions" else a_inputs.book_base_returns
    assert bar_calls, "group A: literal_kill_bar was not called"
    assert _same_series(bar_calls[-1][1]["cost_stressed_returns"], gross)
    want = a["ann_sharpe"] if a_gross == "positions" else sharpe(a_inputs.book_base_returns) * math.sqrt(365)
    assert a["net_of_cost_sharpe"] == pytest.approx(want, abs=QA_BUILDER_TOLERANCE)

    bar_calls.clear()
    verdict_calls = _recorder(monkeypatch, "net_of_cost_verdict")
    b = group_b_figures(b_inputs, b_maxdd="zero_fee", b_bench2014="zero_fee", n_trials=N_TRIALS_B, var_trials=VAR_TRIALS)

    assert bar_calls, "group B: literal_kill_bar was not called"
    assert _same_series(bar_calls[-1][1]["cost_stressed_returns"], b_inputs.zero_fee_book)
    assert verdict_calls, "group B: net_of_cost_verdict was not called"
    assert _same_series(verdict_calls[-1][0][0], b_inputs.zero_fee_book)
    assert b["net_of_cost_sharpe"] == pytest.approx(b["ann_sharpe"], abs=QA_BUILDER_TOLERANCE)


def test_the_registered_variances_are_item_7s():
    assert registered_var_trials("A") == 5.640189755121597e-06
    assert registered_var_trials("B") == 1.3766642466114997e-05
    assert registered_var_trials("E") == 7.834858015252115e-05
    assert registered_var_trials("D") == a1_family_var_trials_4h()


@pytest.mark.parametrize(
    "call, message",
    [
        (
            lambda a, b: group_a_figures(a, a_gross="gross", n_trials=N_TRIALS_A, var_trials=VAR_TRIALS),
            "a_gross must be 'positions' or 'book_base', got 'gross'",
        ),
        (
            lambda a, b: group_b_figures(b, b_maxdd="gross", b_bench2014="zero_fee", n_trials=N_TRIALS_B, var_trials=VAR_TRIALS),
            "b_maxdd must be 'zero_fee' or 'net', got 'gross'",
        ),
        (
            lambda a, b: group_b_figures(b, b_maxdd="zero_fee", b_bench2014="gross", n_trials=N_TRIALS_B, var_trials=VAR_TRIALS),
            "b_bench2014 must be 'zero_fee' or 'net', got 'gross'",
        ),
        (lambda a, b: registered_var_trials("C"), "group must be 'A', 'B', 'D' or 'E', got 'C'"),
    ],
    ids=["a_gross", "b_maxdd", "b_bench2014", "group"],
)
def test_a_name_no_candidate_or_group_holds_is_refused_by_name(call, message, a_inputs, b_inputs):
    with pytest.raises(ValueError, match=re.escape(message)):
        call(a_inputs, b_inputs)
