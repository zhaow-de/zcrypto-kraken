"""Synthetic cases of cli/portfolio/a_family_books.py: gated-B1, the bar-start year slices, the short carry, the
registered dispersions, and groups A's, B's, D's and E's figures, each gap's candidates parting and each cost site
charged the cost its inputs were built at.
"""

import inspect
import math
import random
import re
import statistics
from datetime import UTC, datetime, timedelta

import pytest

from cli.alpha import A2Config, a2_book_returns
from cli.portfolio import a_family_books
from cli.portfolio.a_family_books import (
    bar_start_year_slices,
    gated_b1_net,
    gated_b1_positions,
    group_a_figures,
    group_a_inputs,
    group_b_figures,
    group_b_inputs,
    group_d_figures,
    group_d_inputs,
    group_e_figures,
    group_e_inputs,
    registered_var_trials,
    short_carry,
)
from cli.portfolio.record43_book import ASSETS, COST_PER_SIDE, QA_BUILDER_TOLERANCE, a2_arm_book, btc_forward_filled
from cli.portfolio.record44_legs import REGISTRY_PATH, a1_family_var_trials_4h, calendar_year_slices
from cli.registry import TrialRegistry
from cli.validation import max_drawdown, sharpe

# The real daily set's first stamp, so a set's 2014 holds gated-B1 bars after its gate opens at bar 199.
START = datetime(2013, 9, 10, tzinfo=UTC)
N_STAMPS = 520
TURN = 300  # the mixed set's bull run ends here and its bear run begins
VAR_TRIALS = 1e-5
N_TRIALS_A, N_TRIALS_B, N_TRIALS_D, N_TRIALS_E = 24, 32, 35, 38
B_LOOKBACKS = (10, 20, 40)
# Group D's 4h set crosses one year boundary, neither year a stub; the short set is for a case that builds no figure.
START_4H = datetime(2019, 6, 1, tzinfo=UTC)
N_4H, N_4H_SHORT = 1700, 600
D_LOOKBACKS, D_TARGET_VOL = (20, 50, 100), 0.10
E_LOOKBACKS = (10, 20, 40)
MAKER_COST = 0.0031999999999999997


def _walk(
    *, seed: int, bear_from: int | None, n: int = N_STAMPS, drift: float = 0.004, sigma: float = 0.03
) -> dict[str, list[float | None]]:
    rng = random.Random(seed)
    prices: dict[str, list[float | None]] = {}
    for i, asset in enumerate(ASSETS):
        price, series = 10.0 * (i + 1), []
        for k in range(n):
            series.append(price)
            step = -0.006 if bear_from is not None and k >= bear_from else drift
            price *= math.exp(rng.gauss(step, sigma))
        prices[asset] = series
    return prices


def _walk_4h(n: int) -> tuple[list[datetime], dict[str, list[float | None]]]:
    return [START_4H + timedelta(hours=4 * k) for k in range(n)], _walk(seed=36, bear_from=None, n=n, drift=0.0004, sigma=0.012)


def _bench_4h_stand_in(costs: list[float]):
    """A stand-in for the 4h benchmark, whose real build costs seconds a set and whose values no case reads: in its
    signature, it records each call's cost and returns a fifth of the equal-weight basket less a cost-sized drag."""

    def stand_in(h4_prices, *, cost_per_side):
        costs.append(cost_per_side)
        return [
            0.2 * statistics.mean(h4_prices[a][k + 1] / h4_prices[a][k] - 1 for a in ASSETS) - 0.01 * cost_per_side
            for k in range(len(h4_prices["BTC"]) - 1)
        ]

    return stand_in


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


def _cost_recorder(monkeypatch, name: str, cost_of) -> list[float]:
    """`a_family_books.<name>` stood in by a recorder of each call's cost, `cost_of` its bound arguments, defaults
    applied, that calls through."""
    costs: list[float] = []
    real = getattr(a_family_books, name)
    signature = inspect.signature(real)

    def record(*args, **kwargs):
        bound = signature.bind(*args, **kwargs)
        bound.apply_defaults()
        costs.append(cost_of(bound.arguments))
        return real(*args, **kwargs)

    monkeypatch.setattr(a_family_books, name, record)
    return costs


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


@pytest.fixture(scope="module")
def h4_set():
    return _walk_4h(N_4H)


@pytest.fixture(scope="module")
def d_inputs(h4_set):
    """Record 36's arm at `COST_PER_SIDE`, the 4h benchmark stood in."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(a_family_books, "benchmark_4h_net_of_cost", _bench_4h_stand_in([]))
        return group_d_inputs(*h4_set, lookbacks=D_LOOKBACKS, target_vol=D_TARGET_VOL)


@pytest.fixture(scope="module")
def e_inputs(stamps):
    """Record 40's arm at `COST_PER_SIDE` on the bull run, held weekly."""
    return group_e_inputs(stamps, _walk(seed=17, bear_from=None), lookbacks=E_LOOKBACKS, cadence=7)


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


def _d_maxdd_parts(request, monkeypatch):
    inputs = request.getfixturevalue("d_inputs")
    expected = {"net": max_drawdown(inputs.net), "zero_fee": max_drawdown(inputs.gross)}
    assert abs(expected["net"] - expected["zero_fee"]) > 1e3 * QA_BUILDER_TOLERANCE
    for candidate, value in expected.items():
        figures = group_d_figures(
            inputs, d_maxdd=candidate, d_year="start", d_seed_block=None, n_trials=N_TRIALS_D, var_trials=VAR_TRIALS
        )
        assert figures["max_drawdown"] == value, candidate


def _year_parts(monkeypatch, inputs, book, figures_at):
    """Both slices the bar receives follow each `*_year` candidate's rule, the stub years dropped."""
    bar_calls = _recorder(monkeypatch, "a1_kill_bar")
    rules = {
        "start": lambda series: bar_start_year_slices(series, inputs.ts, drop_stubs=True),
        "close": lambda series: calendar_year_slices(series, inputs.ts),
    }
    seen = {}
    for candidate, rule in rules.items():
        bar_calls.clear()
        figures_at(candidate)
        assert bar_calls, f"{candidate}: a1_kill_bar was not called"
        received = bar_calls[-1][1]
        assert received["regime_slices"] == rule(book), candidate
        assert received["benchmark_slices"] == rule(inputs.bench), candidate
        seen[candidate] = received["regime_slices"]
    assert seen["start"] != seen["close"]


def _d_year_parts(request, monkeypatch):
    inputs = request.getfixturevalue("d_inputs")
    assert {t.year for t in inputs.ts} == {2019, 2020}
    _year_parts(
        monkeypatch,
        inputs,
        inputs.net,
        lambda candidate: group_d_figures(
            inputs, d_maxdd="net", d_year=candidate, d_seed_block=None, n_trials=N_TRIALS_D, var_trials=VAR_TRIALS
        ),
    )


def _d_seed_block_parts(request, monkeypatch):
    inputs = request.getfixturevalue("d_inputs")
    spa_calls = _recorder(monkeypatch, "reality_check_pvalue")
    seen = {}
    for candidate, block in (("b30", 30), ("b102", 102)):
        spa_calls.clear()
        figures = group_d_figures(
            inputs, d_maxdd="net", d_year="start", d_seed_block=candidate, n_trials=N_TRIALS_D, var_trials=VAR_TRIALS
        )
        assert spa_calls, f"{candidate}: reality_check_pvalue was not called"
        for seed, key in ((7, "spa_p_seed7"), (1234, "spa_p_seed1234")):
            reads = [(kwargs["mean_block"], result["p_value"]) for _, kwargs, result in spa_calls if kwargs["seed"] == seed]
            assert reads, f"{candidate}: no call at seed {seed}"
            assert reads[-1] == (block, figures[key]), (candidate, seed)
        seen[candidate] = (figures["spa_p_seed7"], figures["spa_p_seed1234"])
    assert all(b30 != b102 for b30, b102 in zip(seen["b30"], seen["b102"]))


def _e_sharpe_parts(request, monkeypatch):
    inputs = request.getfixturevalue("e_inputs")
    assert len(inputs.offset_nets) == 7

    def annual(series):
        return sharpe(series, periods_per_year=365)

    expected = {
        "series": (annual(inputs.book), annual(inputs.book[230:])),
        "offset_mean": (
            statistics.mean(annual(net) for net in inputs.offset_nets),
            statistics.mean(annual(net[230:]) for net in inputs.offset_nets),
        ),
    }
    for i, key in enumerate(("ann_sharpe_noc", "ann_sharpe_noc_decisive")):
        assert abs(expected["series"][i] - expected["offset_mean"][i]) > 1e3 * QA_BUILDER_TOLERANCE, key
    read_from = {"series": [inputs.book], "offset_mean": inputs.offset_nets}
    sharpe_calls = _recorder(monkeypatch, "sharpe")
    for candidate, (full, decisive) in expected.items():
        sharpe_calls.clear()

        figures = group_e_figures(inputs, e_sharpe=candidate, e_year="start", n_trials=N_TRIALS_E, var_trials=VAR_TRIALS)

        assert figures["ann_sharpe_noc"] == pytest.approx(full, abs=QA_BUILDER_TOLERANCE), candidate
        assert figures["ann_sharpe_noc_decisive"] == pytest.approx(decisive, abs=QA_BUILDER_TOLERANCE), candidate
        # Each of the two figures is read through the module's own Sharpe of this candidate's series.
        assert sharpe_calls, f"{candidate}: sharpe was not called"
        for start, key in ((0, "ann_sharpe_noc"), (230, "ann_sharpe_noc_decisive")):
            reads = []
            for series in read_from[candidate]:
                hits = [
                    result
                    for args, kwargs, result in sharpe_calls
                    if kwargs.get("periods_per_year") == 365 and _same_series(args[0], series[start:])
                ]
                assert hits, f"{candidate}: no Sharpe of a series {key} reads"
                reads.append(hits[-1])
            assert statistics.mean(reads) == pytest.approx(figures[key], abs=QA_BUILDER_TOLERANCE), (candidate, key)


def _e_year_parts(request, monkeypatch):
    inputs = request.getfixturevalue("e_inputs")
    _year_parts(
        monkeypatch,
        inputs,
        inputs.book,
        lambda candidate: group_e_figures(inputs, e_sharpe="series", e_year=candidate, n_trials=N_TRIALS_E, var_trials=VAR_TRIALS),
    )


_PARTS = {
    "a_gross": _a_gross_parts,
    "b_maxdd": _b_maxdd_parts,
    "b_bench2014": _b_bench2014_parts,
    "d_maxdd": _d_maxdd_parts,
    "d_year": _d_year_parts,
    "d_seed_block": _d_seed_block_parts,
    "e_sharpe": _e_sharpe_parts,
    "e_year": _e_year_parts,
}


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
            lambda f: group_a_figures(f("a_inputs"), a_gross="gross", n_trials=N_TRIALS_A, var_trials=VAR_TRIALS),
            "a_gross must be 'positions' or 'book_base', got 'gross'",
        ),
        (
            lambda f: group_b_figures(
                f("b_inputs"), b_maxdd="gross", b_bench2014="zero_fee", n_trials=N_TRIALS_B, var_trials=VAR_TRIALS
            ),
            "b_maxdd must be 'zero_fee' or 'net', got 'gross'",
        ),
        (
            lambda f: group_b_figures(
                f("b_inputs"), b_maxdd="zero_fee", b_bench2014="gross", n_trials=N_TRIALS_B, var_trials=VAR_TRIALS
            ),
            "b_bench2014 must be 'zero_fee' or 'net', got 'gross'",
        ),
        (
            lambda f: group_d_figures(
                f("d_inputs"), d_maxdd="gross", d_year="start", d_seed_block="b30", n_trials=N_TRIALS_D, var_trials=VAR_TRIALS
            ),
            "d_maxdd must be 'net' or 'zero_fee', got 'gross'",
        ),
        (
            lambda f: group_d_figures(
                f("d_inputs"), d_maxdd="net", d_year="end", d_seed_block="b30", n_trials=N_TRIALS_D, var_trials=VAR_TRIALS
            ),
            "d_year must be 'start' or 'close', got 'end'",
        ),
        (
            lambda f: group_d_figures(
                f("d_inputs"), d_maxdd="net", d_year="start", d_seed_block="b17", n_trials=N_TRIALS_D, var_trials=VAR_TRIALS
            ),
            "d_seed_block must be 'b30', 'b102' or None, got 'b17'",
        ),
        (
            lambda f: group_e_figures(f("e_inputs"), e_sharpe="mean", e_year="start", n_trials=N_TRIALS_E, var_trials=VAR_TRIALS),
            "e_sharpe must be 'series' or 'offset_mean', got 'mean'",
        ),
        (
            lambda f: group_e_figures(f("e_inputs"), e_sharpe="series", e_year="end", n_trials=N_TRIALS_E, var_trials=VAR_TRIALS),
            "e_year must be 'start' or 'close', got 'end'",
        ),
        (lambda f: registered_var_trials("C"), "group must be 'A', 'B', 'D' or 'E', got 'C'"),
    ],
    ids=["a_gross", "b_maxdd", "b_bench2014", "d_maxdd", "d_year", "d_seed_block", "e_sharpe", "e_year", "group"],
)
def test_a_name_no_candidate_or_group_holds_is_refused_by_name(call, message, request):
    with pytest.raises(ValueError, match=re.escape(message)):
        call(request.getfixturevalue)


def test_group_d_net_is_its_arms_and_its_stress_is_one_and_a_half_times_the_cost(d_inputs, monkeypatch):
    ts, prices = _walk_4h(N_4H_SHORT)
    monkeypatch.setattr(a_family_books, "benchmark_4h_net_of_cost", _bench_4h_stand_in([]))
    arm_costs = _cost_recorder(monkeypatch, "a2_arm_book", lambda arguments: arguments["cost_per_side"])

    inputs = group_d_inputs(ts, prices, lookbacks=D_LOOKBACKS, target_vol=D_TARGET_VOL, cost_per_side=MAKER_COST)

    assert arm_costs, "a2_arm_book was not called while group D's inputs were built"
    assert set(arm_costs) == {MAKER_COST}
    filled = btc_forward_filled(prices)
    at_cost = a2_arm_book(filled, lookbacks=D_LOOKBACKS, target_vol=D_TARGET_VOL, cost_per_side=MAKER_COST)
    at_stress = a2_arm_book(filled, lookbacks=D_LOOKBACKS, target_vol=D_TARGET_VOL, cost_per_side=1.5 * MAKER_COST)
    # The arm trades, so a stress at the cost alone, or either series charged COST_PER_SIDE, parts from these.
    assert max(abs(a - b) for a, b in zip(at_cost.net, at_stress.net)) > 1e3 * QA_BUILDER_TOLERANCE
    assert _same_series(inputs.net, at_cost.net)
    assert _same_series(inputs.cost_stressed, at_stress.net)
    # The short set ends before the decisive start, so the bar's series are read on the full set's inputs.
    bar_calls = _recorder(monkeypatch, "a1_kill_bar")

    group_d_figures(d_inputs, d_maxdd="net", d_year="start", d_seed_block=None, n_trials=N_TRIALS_D, var_trials=VAR_TRIALS)

    assert bar_calls, "a1_kill_bar was not called"
    args, kwargs, _ = bar_calls[-1]
    assert args[:2] == (d_inputs.net, d_inputs.bench)
    assert kwargs["cost_stressed_returns"] is d_inputs.cost_stressed


def test_group_d_leaves_the_seed_keys_out_without_a_seed_block(d_inputs):
    seed_keys = {"spa_p_seed7", "spa_p_seed1234", "leg_spa_b102", "leg_spa_seed7", "leg_spa_seed1234"}

    without = group_d_figures(
        d_inputs, d_maxdd="net", d_year="start", d_seed_block=None, n_trials=N_TRIALS_D, var_trials=VAR_TRIALS
    )
    with_block = group_d_figures(
        d_inputs, d_maxdd="net", d_year="start", d_seed_block="b30", n_trials=N_TRIALS_D, var_trials=VAR_TRIALS
    )

    assert not seed_keys & set(without)
    assert set(with_block) - set(without) == seed_keys


@pytest.mark.parametrize("d_seed_block, block", [("b30", 30), ("b102", 102)])
def test_group_d_spa_legs_each_read_their_own_p_value(d_seed_block, block, d_inputs, monkeypatch):
    sites = {
        (102, 42): ("spa_p_decisive_b102", "leg_spa_b102"),
        (block, 7): ("spa_p_seed7", "leg_spa_seed7"),
        (block, 1234): ("spa_p_seed1234", "leg_spa_seed1234"),
    }
    for high in sites:
        p_values = {pair: 0.06 if pair == high else 0.01 for pair in sites}
        calls = []

        def stand_in(matrix, *, mean_block, n_resamples, seed, p_values=p_values, calls=calls):
            if (mean_block, seed) not in p_values:
                pytest.fail(f"reality_check_pvalue called at block {mean_block}, seed {seed}")
            calls.append(((mean_block, seed), matrix, n_resamples))
            return {"p_value": p_values[(mean_block, seed)]}

        monkeypatch.setattr(a_family_books, "reality_check_pvalue", stand_in)

        figures = group_d_figures(
            d_inputs, d_maxdd="net", d_year="start", d_seed_block=d_seed_block, n_trials=N_TRIALS_D, var_trials=VAR_TRIALS
        )

        for pair, (p_key, leg_key) in sites.items():
            seen = [(matrix, n_resamples) for called, matrix, n_resamples in calls if called == pair]
            assert seen, f"no reality_check_pvalue call at block {pair[0]}, seed {pair[1]}"
            assert all(matrix == d_inputs.decisive and n_resamples == 2000 for matrix, n_resamples in seen), pair
            assert figures[p_key] == p_values[pair], (high, p_key)
            assert figures[leg_key] == (0 if pair == high else 1), (high, leg_key)


@pytest.mark.parametrize("cadence", [7, 14])
def test_group_e_holds_every_offset_and_charges_each_from_flat(cadence, stamps):
    prices = _walk(seed=17, bear_from=None)
    n = len(stamps) - 1

    inputs = group_e_inputs(stamps, prices, lookbacks=E_LOOKBACKS, cadence=cadence, cost_per_side=MAKER_COST)

    want = a2_book_returns(btc_forward_filled(prices), config=A2Config(lookbacks=E_LOOKBACKS, short="off", target_vol=0.12))
    assert inputs.positions == want["asset_positions"]
    assert len(inputs.offset_nets) == len(inputs.offset_turnovers) == cadence
    returns = {a: [prices[a][k + 1] / prices[a][k] - 1 for k in range(n)] for a in ASSETS}
    nets = []
    for offset in range(cadence):
        # Offset o rebalances at o, o + cadence, ...; a bar before o holds bar 0's position.
        held = {
            a: [inputs.positions[a][0 if k < offset else offset + cadence * ((k - offset) // cadence)] for k in range(n)]
            for a in ASSETS
        }
        turnover = [sum(abs(held[a][k] - (held[a][k - 1] if k else 0.0)) for a in ASSETS) for k in range(n)]
        net = [sum(held[a][k] * returns[a][k] for a in ASSETS) - turnover[k] * MAKER_COST for k in range(n)]
        assert _same_series(inputs.offset_turnovers[offset], turnover), offset
        assert _same_series(inputs.offset_nets[offset], net), offset
        nets.append(net)
    assert _same_series(inputs.book, [statistics.mean(net[k] for net in nets) for k in range(n)])


def _cost_of(arguments):
    return arguments["cost_per_side"]


def _a_cost_sites(request, monkeypatch):
    stamps = request.getfixturevalue("stamps")
    costs = _cost_recorder(monkeypatch, "gated_b1_net", _cost_of)

    group_a_inputs(stamps, _walk(seed=17, bear_from=TURN), short_band=0.0, target_vol=0.10, cost_per_side=MAKER_COST)

    assert costs, "gated_b1_net was not called while group A's inputs were built"
    assert set(costs) == {0.0, MAKER_COST}


def _assert_drag_scales(at_maker: dict, at_registered: dict):
    """D8's drag at the column, recomputed from the same turnover: the registered drag times the cost's ratio."""
    want = MAKER_COST / COST_PER_SIDE * at_registered["spot_drag_pct_yr"]
    assert abs(at_registered["spot_drag_pct_yr"] - want) > 1e3 * QA_BUILDER_TOLERANCE
    assert at_maker["spot_drag_pct_yr"] == pytest.approx(want, abs=QA_BUILDER_TOLERANCE)


def _b_cost_sites(request, monkeypatch):
    stamps, registered = request.getfixturevalue("stamps"), request.getfixturevalue("b_inputs")
    costs = _cost_recorder(monkeypatch, "gated_b1_net", _cost_of)

    inputs = group_b_inputs(
        stamps, _walk(seed=17, bear_from=TURN), lookbacks=B_LOOKBACKS, short_on=True, target_vol=0.12, cost_per_side=MAKER_COST
    )

    assert costs, "gated_b1_net was not called while group B's inputs were built"
    assert set(costs) == {0.0, MAKER_COST}
    assert inputs.turnover == registered.turnover
    _assert_drag_scales(
        *(
            group_b_figures(built, b_maxdd="zero_fee", b_bench2014="zero_fee", n_trials=N_TRIALS_B, var_trials=VAR_TRIALS)
            for built in (inputs, registered)
        )
    )


def _d_cost_sites(request, monkeypatch):
    h4_set, registered = request.getfixturevalue("h4_set"), request.getfixturevalue("d_inputs")
    costs: list[float] = []
    monkeypatch.setattr(a_family_books, "benchmark_4h_net_of_cost", _bench_4h_stand_in(costs))

    inputs = group_d_inputs(*h4_set, lookbacks=D_LOOKBACKS, target_vol=D_TARGET_VOL, cost_per_side=MAKER_COST)

    assert costs, "benchmark_4h_net_of_cost was not called while group D's inputs were built"
    assert set(costs) == {MAKER_COST}
    assert inputs.turnover == registered.turnover
    _assert_drag_scales(
        *(
            group_d_figures(built, d_maxdd="net", d_year="start", d_seed_block=None, n_trials=N_TRIALS_D, var_trials=VAR_TRIALS)
            for built in (inputs, registered)
        )
    )


def _e_cost_sites(request, monkeypatch):
    stamps, registered = request.getfixturevalue("stamps"), request.getfixturevalue("e_inputs")
    recorded = {
        "net_of_cost": _cost_recorder(monkeypatch, "net_of_cost", _cost_of),
        "a1_offset_mean_book": _cost_recorder(monkeypatch, "a1_offset_mean_book", _cost_of),
        "build_combined_system": _cost_recorder(
            monkeypatch, "build_combined_system", lambda arguments: arguments["config"].spot_fee_per_side
        ),
    }

    inputs = group_e_inputs(stamps, _walk(seed=17, bear_from=None), lookbacks=E_LOOKBACKS, cadence=7, cost_per_side=MAKER_COST)

    for name, costs in recorded.items():
        assert costs, f"{name} was not called while group E's inputs were built"
        assert set(costs) == {MAKER_COST}, name
    n = len(inputs.book)
    mean_turnover = [statistics.mean(turnover[k] for turnover in inputs.offset_turnovers) for k in range(n)]
    # The book is no single offset's net, and an extra of half COST_PER_SIDE parts from half the cost.
    assert not _same_series(inputs.offset_nets[0], inputs.book)
    assert max(mean_turnover) * 0.5 * (COST_PER_SIDE - MAKER_COST) > 1e3 * QA_BUILDER_TOLERANCE
    bar_calls = _recorder(monkeypatch, "a1_kill_bar")

    at_maker = group_e_figures(inputs, e_sharpe="series", e_year="start", n_trials=N_TRIALS_E, var_trials=VAR_TRIALS)

    assert bar_calls, "a1_kill_bar was not called"
    args, kwargs, _ = bar_calls[-1]
    assert _same_series(args[0], inputs.book)
    stressed = [inputs.book[k] - mean_turnover[k] * (0.5 * MAKER_COST) for k in range(n)]
    assert _same_series(kwargs["cost_stressed_returns"], stressed)
    assert inputs.offset_turnovers == registered.offset_turnovers
    at_registered = group_e_figures(registered, e_sharpe="series", e_year="start", n_trials=N_TRIALS_E, var_trials=VAR_TRIALS)
    _assert_drag_scales(at_maker, at_registered)


_COST_SITES = {"group_a": _a_cost_sites, "group_b": _b_cost_sites, "group_d": _d_cost_sites, "group_e": _e_cost_sites}


@pytest.mark.parametrize("group", list(_COST_SITES))
def test_every_cost_site_is_charged_the_cost_given(group, request, monkeypatch):
    _COST_SITES[group](request, monkeypatch)


def test_group_d_and_e_figures_carry_every_stored_key(d_inputs, e_inputs):
    metrics = {r.trial_id: r.metrics for r in TrialRegistry(REGISTRY_PATH).records}
    figures = {
        36: group_d_figures(d_inputs, d_maxdd="net", d_year="start", d_seed_block=None, n_trials=N_TRIALS_D, var_trials=VAR_TRIALS),
        37: group_d_figures(
            d_inputs, d_maxdd="net", d_year="start", d_seed_block="b30", n_trials=N_TRIALS_D, var_trials=VAR_TRIALS
        ),
        40: group_e_figures(e_inputs, e_sharpe="series", e_year="start", n_trials=N_TRIALS_E, var_trials=VAR_TRIALS),
    }
    d_beside = {"benchmark_net_sharpe_full", "benchmark_net_sharpe_decisive", "benchmark_max_drawdown", "dsr_var33_undivided"}
    beside = {
        36: d_beside,
        37: d_beside | {"leg_spa_b102", "leg_spa_seed7", "leg_spa_seed1234"},
        40: {
            "benchmark_net_sharpe_full",
            "benchmark_net_sharpe_decisive",
            "worst_book_slice",
            "worst_book_sharpe",
            "worst_benchmark_slice",
            "worst_benchmark_sharpe",
            "worst_slice_sharpe_delta",
            "beats_benchmark_worst",
            "n_slices_book_smaller_drawdown",
            "n_compared",
        },
    }
    for record_id, figure in figures.items():
        stored = metrics[record_id]
        assert set(figure) == set(stored) | beside[record_id], record_id
        # Each stored key's value has the stored value's type: a flag or a count an int, a figure a float.
        assert {key: type(figure[key]) for key in stored} == {key: type(value) for key, value in stored.items()}, record_id
        assert (figure["decisive_start"], figure["n_resamples"]) == (stored["decisive_start"], stored["n_resamples"]), record_id
