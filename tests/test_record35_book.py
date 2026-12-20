"""Synthetic cases of cli/portfolio/record35_book.py: record 35's two-sleeve book, each gap's candidates parting with every
site of the gap following each candidate, each cost site charged the cost its inputs were built at, the criteria read
against record 33's figures at that cost, and the registered dispersion.
"""

import inspect
import math
import random
import re
import statistics
from datetime import UTC, datetime, timedelta

import pytest

from cli.portfolio import CombinedSystemConfig, build_combined_system, record35_book
from cli.portfolio.a_family_books import bar_start_year_slices
from cli.portfolio.record35_book import record35_figures, record35_inputs, registered_var_trials
from cli.portfolio.record43_book import (
    ASSETS,
    COST_PER_SIDE,
    QA_BUILDER_TOLERANCE,
    a1_offset_books,
    a1_offset_mean_positions,
    asset_return_grid,
    btc_forward_filled,
    build_b_sleeve,
    net_of_cost,
)
from cli.portfolio.record44_legs import REGISTRY_PATH, calendar_year_slices
from cli.registry import TrialRegistry
from cli.risk import drawdown_governor
from cli.validation import deflated_sharpe_ratio, max_drawdown, sharpe, volatility

N_STAMPS = 400
# The set's last two stamps are 2015's first two, so 2015 holds one return by its bars' starts and two by their closes;
# its first stamps fall in 2013, a stub year, inside both sleeves' 200-bar warm-up.
END = datetime(2015, 1, 2, tzinfo=UTC)
BTC_ABSENT = 300
CRASH = range(330, 333)
MAKER_COST = 0.0031999999999999997
# A cost at which the ×1.5 and ×2 extras move the stressed books' governor off the ×1 book's.
STRESS_COST = 0.02
VAR_TRIALS = 2e-7
CANDIDATE_1 = {
    "c_grid": "forward_filled",
    "c_governed": "multiplier_times_net",
    "c_stress": "extra_on_book",
    "c_stress_final": "as_governed",
    "c_year": "start",
}
RUNG_KEYS = {1.5: "cost_stress_1_5x_sharpe_ann", 2.0: "cost_stress_2x_sharpe_ann"}
# Each key `record35_figures` copies from the ratified bar, and the bar output it reads.
BAR_SOURCES = {
    "dsr": "dsr",
    "spa_p_value_decisive": "spa_p_value",
    "spa_p_value_full": "spa_p_value_full",
    "cost_stress_pass": "cost_stress_pass",
    "dsr_pass": "dsr_pass",
    "spa_pass": "spa_pass",
    "worst_slice_relative_pass": "worst_slice_pass",
}


def _walk() -> dict[str, list[float | None]]:
    """A bull run with a three-day crash, BTC calmer than the rest so the combined BTC position passes its cap, and BTC
    absent at one bar where the A sleeve holds it."""
    rng = random.Random(35)
    prices: dict[str, list[float | None]] = {}
    for i, asset in enumerate(ASSETS):
        sigma = 0.012 if asset == "BTC" else 0.03
        price, series = 10.0 * (i + 1), []
        for k in range(N_STAMPS):
            series.append(price)
            price *= math.exp(rng.gauss(-0.06 if k in CRASH else 0.003, sigma))
        prices[asset] = series
    prices["BTC"][BTC_ABSENT] = None
    return prices


def _raw_grid(prices: dict[str, list[float | None]]) -> dict[str, list[float]]:
    return {
        a: [
            prices[a][k + 1] / prices[a][k] - 1 if prices[a][k] is not None and prices[a][k + 1] is not None else 0.0
            for k in range(N_STAMPS - 1)
        ]
        for a in ASSETS
    }


def _figures(inputs, **gaps) -> dict:
    """`record35_figures` at candidate 1 of every gap `gaps` does not name."""
    return record35_figures(inputs, **{**CANDIDATE_1, **gaps}, var_trials=VAR_TRIALS)


def _recorder(monkeypatch, name: str) -> list[tuple[tuple, dict, object]]:
    """`record35_book.<name>` stood in by a recorder of each call's arguments and result that calls through."""
    calls: list[tuple[tuple, dict, object]] = []
    real = getattr(record35_book, name)

    def record(*args, **kwargs):
        result = real(*args, **kwargs)
        calls.append((args, kwargs, result))
        return result

    monkeypatch.setattr(record35_book, name, record)
    return calls


def _net_of_cost_recorder(monkeypatch) -> list[tuple[dict, dict, float]]:
    """`record35_book.net_of_cost` stood in by a recorder of each call's positions, returns and cost, its defaults
    applied, that calls through."""
    calls: list[tuple[dict, dict, float]] = []
    real = record35_book.net_of_cost
    signature = inspect.signature(real)

    def record(*args, **kwargs):
        bound = signature.bind(*args, **kwargs)
        bound.apply_defaults()
        calls.append((bound.arguments["positions"], bound.arguments["returns"], bound.arguments["cost_per_side"]))
        return real(*args, **kwargs)

    monkeypatch.setattr(record35_book, "net_of_cost", record)
    return calls


def _capped_by_cost(net_calls, cap_calls) -> dict[float, dict[str, list[float]]]:
    """Each capped book `apply_position_caps` returned, keyed by the cost of the `net_of_cost` call that charged it."""
    return {cost: positions for positions, _, cost in net_calls if any(positions is capped for _, _, capped in cap_calls)}


def _governed(capped, grid, n, cost, net) -> dict[str, list[float]]:
    """Both `c_governed` candidates' books from `net`'s governor: its multipliers × `net`, and its multipliers × the
    capped positions charged their own turnover at `cost`."""
    mult = drawdown_governor(net).multipliers
    return {
        "multiplier_times_net": [mult[k] * net[k] for k in range(n)],
        "governed_positions": net_of_cost(
            {a: [mult[k] * capped[a][k] for k in range(n)] for a in capped}, grid, n, cost_per_side=cost
        )[0],
    }


def _same_series(a: list[float], b: list[float]) -> bool:
    return len(a) == len(b) and all(abs(x - y) <= QA_BUILDER_TOLERANCE for x, y in zip(a, b))


def _annual(series: list[float]) -> float:
    return sharpe(series, periods_per_year=365)


@pytest.fixture(scope="module")
def stamps() -> list[datetime]:
    return [END - timedelta(days=N_STAMPS - 1 - k) for k in range(N_STAMPS)]


@pytest.fixture(scope="module")
def prices() -> dict[str, list[float | None]]:
    return _walk()


@pytest.fixture(scope="module")
def inputs(stamps, prices):
    """Record 35's inputs at the maker column's cost."""
    return record35_inputs(stamps, prices, cost_per_side=MAKER_COST)


@pytest.fixture(scope="module")
def stressed_inputs(stamps, prices):
    return record35_inputs(stamps, prices, cost_per_side=STRESS_COST)


def _c_grid_parts(request, monkeypatch):
    inputs = request.getfixturevalue("inputs")
    net_calls = _net_of_cost_recorder(monkeypatch)
    cap_calls = _recorder(monkeypatch, "apply_position_caps")
    grids = {"forward_filled": inputs.grid_filled, "raw": inputs.grid_raw}
    costs = {MAKER_COST, 1.5 * MAKER_COST, 2 * MAKER_COST}
    for c_stress in ("extra_on_book", "rebuilt"):
        seen = {}
        for candidate, grid in grids.items():
            net_calls.clear()
            cap_calls.clear()

            figures = _figures(inputs, c_grid=candidate, c_governed="governed_positions", c_stress=c_stress)

            assert net_calls, f"{c_stress}, {candidate}: net_of_cost was not called"
            assert cap_calls, f"{c_stress}, {candidate}: apply_position_caps was not called"
            assert all(returns is grid for _, returns, _ in net_calls), (c_stress, candidate)
            assert {cost for _, _, cost in net_calls} <= costs, (c_stress, candidate)
            # The capped book's net is charged at each rung the stress rebuilds, the final positions' at every rung.
            on_capped = _capped_by_cost(net_calls, cap_calls)
            on_final = {cost for positions, _, cost in net_calls if all(positions is not book for _, _, book in cap_calls)}
            assert set(on_capped) == ({MAKER_COST} if c_stress == "extra_on_book" else costs), (c_stress, candidate)
            assert on_final == costs, (c_stress, candidate)
            seen[candidate] = figures
        for key in ("sharpe_full", *RUNG_KEYS.values()):
            assert abs(seen["forward_filled"][key] - seen["raw"][key]) > QA_BUILDER_TOLERANCE, (c_stress, key)


def _c_governed_parts(request, monkeypatch):
    inputs = request.getfixturevalue("inputs")
    grid, c = inputs.grid_filled, MAKER_COST
    n = N_STAMPS - 1
    net_calls = _net_of_cost_recorder(monkeypatch)
    cap_calls = _recorder(monkeypatch, "apply_position_caps")
    read = {}
    for c_stress in ("extra_on_book", "rebuilt"):
        for candidate in ("multiplier_times_net", "governed_positions"):
            net_calls.clear()
            cap_calls.clear()

            figures = _figures(inputs, c_governed=candidate, c_stress=c_stress)

            assert net_calls, f"{c_stress}, {candidate}: net_of_cost was not called"
            assert cap_calls, f"{c_stress}, {candidate}: apply_position_caps was not called"
            capped = _capped_by_cost(net_calls, cap_calls)
            x1_net, x1_turnover = net_of_cost(capped[c], grid, n, cost_per_side=c)
            want = {"sharpe_full": _governed(capped[c], grid, n, c, x1_net)[candidate]}
            for m, key in RUNG_KEYS.items():
                if c_stress == "rebuilt":
                    # The rung rebuilt at its cost, its final book by the candidate.
                    rung_net = net_of_cost(capped[m * c], grid, n, cost_per_side=m * c)[0]
                    want[key] = _governed(capped[m * c], grid, n, m * c, rung_net)[candidate]
                else:
                    # The "as_governed" rung: the candidate's form on the stressed net's multipliers.
                    stressed = [x1_net[k] - x1_turnover[k] * (m - 1) * c for k in range(n)]
                    want[key] = _governed(capped[c], grid, n, m * c, stressed)[candidate]
            for key, book in want.items():
                assert figures[key] == pytest.approx(_annual(book), abs=QA_BUILDER_TOLERANCE), (c_stress, candidate, key)
            read[(c_stress, candidate)] = figures
    for c_stress in ("extra_on_book", "rebuilt"):
        for key in ("sharpe_full", *RUNG_KEYS.values()):
            parted = read[(c_stress, "multiplier_times_net")][key] - read[(c_stress, "governed_positions")][key]
            assert abs(parted) > QA_BUILDER_TOLERANCE, (c_stress, key)


def _c_stress_parts(request, monkeypatch):
    inputs, stamps, prices = (request.getfixturevalue(name) for name in ("inputs", "stamps", "prices"))
    rebuilt_at = {m: record35_inputs(stamps, prices, cost_per_side=m * MAKER_COST) for m in RUNG_KEYS}
    weights_calls = _recorder(monkeypatch, "sleeve_weights")
    rebuilt, on_book, sleeves = {}, {}, {}
    for c_governed in ("multiplier_times_net", "governed_positions"):
        weights_calls.clear()
        rebuilt[c_governed] = _figures(inputs, c_governed=c_governed, c_stress="rebuilt")
        assert weights_calls, f"{c_governed}: sleeve_weights was not called"
        sleeves[c_governed] = [args[0] for args, _, _ in weights_calls]
        on_book[c_governed] = _figures(inputs, c_governed=c_governed, c_stress="extra_on_book")
    for key in RUNG_KEYS.values():
        assert abs(rebuilt["multiplier_times_net"][key] - rebuilt["governed_positions"][key]) > QA_BUILDER_TOLERANCE, key
    for c_governed in ("multiplier_times_net", "governed_positions"):
        for m, key in RUNG_KEYS.items():
            built = rebuilt_at[m]
            # The rung's weights read the A sleeve's net and the B sleeve's, the benchmark, at the rung's cost.
            assert any(
                _same_series(a_net, built.a_net_filled[1.0]) and _same_series(b_net, built.bench[1.0])
                for a_net, b_net in sleeves[c_governed]
            ), (c_governed, m)
            want = _figures(built, c_governed=c_governed, c_stress="rebuilt")["sharpe_full"]
            assert rebuilt[c_governed][key] == pytest.approx(want, abs=QA_BUILDER_TOLERANCE), (c_governed, key)
            assert abs(rebuilt[c_governed][key] - on_book[c_governed][key]) > QA_BUILDER_TOLERANCE, (c_governed, key)


def _c_stress_final_parts(request, monkeypatch):
    inputs = request.getfixturevalue("inputs")
    figures = {
        candidate: _figures(inputs, c_governed="governed_positions", c_stress="extra_on_book", c_stress_final=candidate)
        for candidate in ("as_governed", "multiplier_times_net")
    }
    for key in RUNG_KEYS.values():
        assert abs(figures["as_governed"][key] - figures["multiplier_times_net"][key]) > QA_BUILDER_TOLERANCE, key


def _c_year_parts(request, monkeypatch):
    """Both slices the bar receives follow each candidate's rule, the stub years dropped."""
    inputs = request.getfixturevalue("inputs")
    bar_calls = _recorder(monkeypatch, "a1_kill_bar")
    rules = {
        "start": lambda series: bar_start_year_slices(series, inputs.ts, drop_stubs=True),
        "close": lambda series: calendar_year_slices(series, inputs.ts),
    }
    compared = {}
    for candidate, rule in rules.items():
        bar_calls.clear()

        figures = _figures(inputs, c_year=candidate)

        assert bar_calls, f"{candidate}: a1_kill_bar was not called"
        args, kwargs, _ = bar_calls[-1]
        assert args[1] is inputs.bench[1.0]
        assert kwargs["regime_slices"] == rule(args[0]), candidate
        assert kwargs["benchmark_slices"] == rule(inputs.bench[1.0]), candidate
        compared[candidate] = figures["n_slices_compared"]
    assert compared["start"] != compared["close"]


_PARTS = {
    "c_grid": _c_grid_parts,
    "c_governed": _c_governed_parts,
    "c_stress": _c_stress_parts,
    "c_stress_final": _c_stress_final_parts,
    "c_year": _c_year_parts,
}


@pytest.mark.parametrize("gap", list(_PARTS))
def test_the_candidates_part(gap, request, monkeypatch):
    _PARTS[gap](request, monkeypatch)


@pytest.mark.parametrize("c_grid", ["forward_filled", "raw"])
def test_the_a_net_the_weights_read_is_the_sleeves_on_the_named_grid_at_each_rung(c_grid, prices, inputs, monkeypatch):
    assert inputs.cost_per_side == MAKER_COST
    n = N_STAMPS - 1
    grids = {"forward_filled": asset_return_grid(btc_forward_filled(prices)), "raw": _raw_grid(prices)}
    positions = a1_offset_mean_positions(a1_offset_books(btc_forward_filled(prices)), n)

    def sleeve_net(grid, cost):
        return net_of_cost(positions, grid, n, cost_per_side=cost)[0]

    # The set's premise: BTC is absent at a bar where the A sleeve holds BTC, so the sleeve's net parts on the two grids.
    assert prices["BTC"][BTC_ABSENT] is None
    assert positions["BTC"][BTC_ABSENT] > 0.0
    assert not _same_series(sleeve_net(grids["forward_filled"], MAKER_COST), sleeve_net(grids["raw"], MAKER_COST))
    want = [sleeve_net(grids[c_grid], m * MAKER_COST) for m in (1.0, 1.5, 2.0)]
    assert not any(_same_series(want[i], want[j]) for i, j in ((0, 1), (0, 2), (1, 2)))
    weights_calls = _recorder(monkeypatch, "sleeve_weights")

    _figures(inputs, c_grid=c_grid, c_stress="rebuilt")

    assert weights_calls, "sleeve_weights was not called"
    # Each A net the weights read is the sleeve's at one of the three costs, and each of the three is read.
    matched = [[i for i, net in enumerate(want) if _same_series(args[0][0], net)] for args, _, _ in weights_calls]
    assert all(len(hits) == 1 for hits in matched), matched
    assert {hits[0] for hits in matched} == {0, 1, 2}


@pytest.mark.parametrize("c_stress_final", ["as_governed", "multiplier_times_net"])
def test_the_stressed_final_book_is_the_named_composition(c_stress_final, prices, stressed_inputs, monkeypatch):
    c, n = STRESS_COST, N_STAMPS - 1
    cap_calls = _recorder(monkeypatch, "apply_position_caps")
    governor_calls = _recorder(monkeypatch, "drawdown_governor")

    figures = _figures(stressed_inputs, c_governed="governed_positions", c_stress_final=c_stress_final)

    assert cap_calls, "apply_position_caps was not called"
    assert governor_calls, "drawdown_governor was not called"
    capped = cap_calls[-1][2]
    grid = asset_return_grid(btc_forward_filled(prices))
    net, turnover = net_of_cost(capped, grid, n, cost_per_side=c)
    m1 = drawdown_governor(net).multipliers
    f1 = {a: [m1[k] * capped[a][k] for k in range(n)] for a in capped}
    books = {}
    for m in RUNG_KEYS:
        stressed = [net[k] - turnover[k] * (m - 1) * c for k in range(n)]
        mult = drawdown_governor(stressed).multipliers
        # The rung's governor is the stressed net's.
        assert any(_same_series(args[0], stressed) and result.multipliers == mult for args, _, result in governor_calls), m
        nf = net_of_cost(f1, grid, n, cost_per_side=m * c)[0]
        mb = drawdown_governor(nf).multipliers
        forms = {
            "as_governed": net_of_cost(
                {a: [mult[k] * capped[a][k] for k in range(n)] for a in capped}, grid, n, cost_per_side=m * c
            )[0],
            "multiplier_times_net": [mult[k] * stressed[k] for k in range(n)],
            # D5's excluded form, the ×1 final book's own net at the rung's cost governed again, in each of its two forms.
            "excluded_positions": net_of_cost({a: [mb[k] * f1[a][k] for k in range(n)] for a in f1}, grid, n, cost_per_side=m * c)[
                0
            ],
            "excluded_net": [mb[k] * nf[k] for k in range(n)],
        }
        assert any(mult[k] != m1[k] and any(capped[a][k] for a in capped) for k in range(n)), m
        annual = {name: _annual(book) for name, book in forms.items()}
        pairs = [("as_governed", "multiplier_times_net")] + [
            (excluded, candidate)
            for excluded in ("excluded_positions", "excluded_net")
            for candidate in ("as_governed", "multiplier_times_net")
        ]
        for first, second in pairs:
            assert abs(annual[first] - annual[second]) > QA_BUILDER_TOLERANCE, (m, first, second)
        books[m] = forms[c_stress_final]
    for m, key in RUNG_KEYS.items():
        assert figures[key] == pytest.approx(_annual(books[m]), abs=QA_BUILDER_TOLERANCE), key
    if c_stress_final == "multiplier_times_net":
        # At c_governed's first candidate the two candidates are one formula.
        one_formula = _figures(stressed_inputs, c_governed="multiplier_times_net", c_stress_final="as_governed")
        for key in RUNG_KEYS.values():
            assert one_formula[key] == pytest.approx(figures[key], abs=QA_BUILDER_TOLERANCE), key


def test_the_weights_are_equal_through_bar_29_and_on_a_flat_window(inputs, monkeypatch):
    n = N_STAMPS - 1
    rng = random.Random(30)
    # Each sleeve's net varies from bar 0 but for one flat stretch, B's over bars 100–159 and A's over 250–299.
    net_a = [0.0004 if 250 <= k < 300 else rng.gauss(0.001, 0.01) for k in range(n)]
    net_b = [0.0005 if 100 <= k < 160 else rng.gauss(0.001, 0.02) for k in range(n)]
    designed = inputs._replace(a_net_filled={**inputs.a_net_filled, 1.0: net_a}, bench={**inputs.bench, 1.0: net_b})
    weights_calls = _recorder(monkeypatch, "sleeve_weights")

    figures = _figures(designed)

    assert weights_calls, "sleeve_weights was not called"
    read = [result[0] for args, _, result in weights_calls if args[0][0] is net_a and args[0][1] is net_b]
    assert read, "no weights were read from the designed nets"
    weights = read[-1]
    flat = set(range(130, 161)) | set(range(280, 301))
    want = []
    for k in range(n):
        if k < 30 or k in flat:
            want.append((0.5, 0.5))
            continue
        inverse = [1 / statistics.pstdev(net[k - 30 : k]) for net in (net_a, net_b)]
        want.append((inverse[0] / sum(inverse), inverse[1] / sum(inverse)))
    assert all(w != (0.5, 0.5) for k, w in enumerate(want) if k >= 30 and k not in flat)
    for k in range(n):
        assert weights[k] == pytest.approx(want[k], abs=QA_BUILDER_TOLERANCE), k
    assert figures["mean_w_A"] == pytest.approx(statistics.mean(w for w, _ in want), abs=QA_BUILDER_TOLERANCE)


def test_the_caps_clip_at_twenty_long_and_count_their_breaches(inputs, monkeypatch):
    n = N_STAMPS - 1
    weights_calls = _recorder(monkeypatch, "sleeve_weights")
    cap_calls = _recorder(monkeypatch, "apply_position_caps")

    figures = _figures(inputs)

    assert weights_calls, "sleeve_weights was not called"
    assert cap_calls, "apply_position_caps was not called"
    weights = weights_calls[-1][2][0]
    args, _, capped = cap_calls[-1]
    combined = args[0]
    # The caps receive the weights × the sleeves' positions.
    assert all(
        _same_series(
            combined[a], [weights[k][0] * inputs.a_positions[a][k] + weights[k][1] * inputs.b_positions[a][k] for k in range(n)]
        )
        for a in ASSETS
    )
    # Both sleeves are long-only, so the short cap binds no position; some combined position passes the long cap.
    assert all(p >= 0.0 for a in ASSETS for p in combined[a])
    assert any(p > 0.20 for a in ASSETS for p in combined[a])
    assert capped == {a: [min(p, 0.20) for p in combined[a]] for a in ASSETS}
    breaches = sum(1 for k in range(n) if any(combined[a][k] > 0.20 for a in ASSETS))
    assert breaches > 0
    assert figures["cap_breach_bars"] == breaches


def test_the_b_sleeve_charged_on_either_grid_is_the_benchmark_net(prices, inputs):
    n = N_STAMPS - 1
    # Where BTC is absent the raw prices' sleeve holds none, and a sleeve of the filled prices holds some, so positions off
    # the raw prices' would show where the grids part.
    assert inputs.grid_filled["BTC"][BTC_ABSENT] != inputs.grid_raw["BTC"][BTC_ABSENT]
    assert inputs.b_positions["BTC"][BTC_ABSENT] == 0.0
    assert build_b_sleeve(btc_forward_filled(prices), cost_per_side=MAKER_COST)[0]["BTC"][BTC_ABSENT] > 0.0
    for rung, bench in inputs.bench.items():
        for grid in (inputs.grid_filled, inputs.grid_raw):
            assert _same_series(net_of_cost(inputs.b_positions, grid, n, cost_per_side=rung * MAKER_COST)[0], bench), rung


def test_the_bar_and_the_book_figures_read_the_final_book_and_the_x1_5_rung(inputs, monkeypatch):
    bar_calls = _recorder(monkeypatch, "a1_kill_bar")
    governor_calls = _recorder(monkeypatch, "drawdown_governor")

    figures = _figures(inputs)

    assert bar_calls, "a1_kill_bar was not called"
    assert governor_calls, "drawdown_governor was not called"
    args, kwargs, bar = bar_calls[-1]
    book, bench = args
    assert bench is inputs.bench[1.0]
    fixed = ("n_trials", "var_trials", "mean_block", "seed", "decisive_start", "n_resamples")
    assert tuple(kwargs[name] for name in fixed) == (2, VAR_TRIALS, 17, 42, 230, 2000)
    # The bar's cost leg is the ×1.5 rung, which the ×2 rung's Sharpe would not give.
    assert abs(figures["cost_stress_1_5x_sharpe_ann"] - figures["cost_stress_2x_sharpe_ann"]) > QA_BUILDER_TOLERANCE
    assert _annual(kwargs["cost_stressed_returns"]) == figures["cost_stress_1_5x_sharpe_ann"]
    # The book figures are the bar's book's, and the occupancy the ×1 governor's, whose governed net that book is.
    x1 = [result for _, _, result in governor_calls if result.governed_returns == book]
    assert x1, "the bar's book is no governor's governed net"
    assert figures["sharpe_full"] == _annual(book)
    assert figures["sharpe_post_warmup"] == _annual(book[230:])
    assert figures["ann_vol"] == volatility(book, periods_per_year=365)
    assert figures["max_drawdown"] == max_drawdown(book)
    multipliers = x1[-1].multipliers
    assert {0.5, 1.0} <= set(multipliers)
    assert figures["governor_occupancy"] == {
        key: multipliers.count(level) for key, level in (("0.25", 0.25), ("0.5", 0.5), ("1.0", 1.0))
    }
    assert figures["n_slices_compared"] == bar["worst_slice_relative"]["n_compared"]
    assert figures["benchmark_net_sharpe_decisive"] == _annual(bench[230:])
    # Each key copied from the bar is the bar's output under its source name.
    for key, source in BAR_SOURCES.items():
        assert figures[key] == bar[source], (key, source)
    # Two flags that read alike on a set hide a swap, so the bar is stood in once more with its seven outputs distinct.
    markers = {
        "dsr": 0.101,
        "spa_p_value": 0.202,
        "spa_p_value_full": 0.303,
        "cost_stress_pass": 2,
        "dsr_pass": 3,
        "spa_pass": 4,
        "worst_slice_pass": 5,
    }
    assert set(markers) == set(BAR_SOURCES.values()) and len(set(markers.values())) == len(markers)
    marked_calls = []
    recorded_bar = record35_book.a1_kill_bar

    def marked_bar(*args, **kwargs):
        out = {**recorded_bar(*args, **kwargs), **markers}
        marked_calls.append(out)
        return out

    monkeypatch.setattr(record35_book, "a1_kill_bar", marked_bar)

    marked = _figures(inputs)

    assert marked_calls, "the marked a1_kill_bar was not called"
    for key, source in BAR_SOURCES.items():
        assert marked[key] == marked_calls[-1][source] == markers[source], (key, source)


def test_the_criteria_read_record_33s_figures_at_the_cost_given(inputs, prices):
    def record33_figures(build):
        return {
            "record33_sharpe_full": _annual(build.net_of_cost),
            "record33_max_drawdown": max_drawdown(build.net_of_cost),
            "benchmark_net_sharpe_full": _annual(build.benchmark_net_of_cost),
        }

    want = record33_figures(build_combined_system(prices, config=CombinedSystemConfig(spot_fee_per_side=MAKER_COST)))
    registered = record33_figures(build_combined_system(prices, config=CombinedSystemConfig(spot_fee_per_side=COST_PER_SIDE)))
    for key in want:
        assert abs(want[key] - registered[key]) > QA_BUILDER_TOLERANCE, key

    figures = _figures(inputs)

    for key, value in want.items():
        assert figures[key] == pytest.approx(value, abs=QA_BUILDER_TOLERANCE), key
    criterion_b = figures["max_drawdown"] <= 0.15
    criterion_c = figures["sharpe_full"] >= want["record33_sharpe_full"]
    assert figures["criterion_b_maxdd_le_15pct"] == int(criterion_b)
    assert figures["criterion_c_sharpe_ge_record33"] == int(criterion_c)
    assert figures["passes"] == int(criterion_b and criterion_c)


def test_record35_figures_carry_every_stored_key(inputs):
    stored = {r.trial_id: r.metrics for r in TrialRegistry(REGISTRY_PATH).records}[35]

    figures = _figures(inputs)

    assert set(figures) == set(stored) | {"benchmark_net_sharpe_full", "benchmark_net_sharpe_decisive"}
    # Each stored key's value has the stored value's type: a flag or a count an int, a figure a float, the occupancy a
    # dict of int counts under the stored keys.
    assert {key: type(figures[key]) for key in stored} == {key: type(value) for key, value in stored.items()}
    occupancy = figures["governor_occupancy"]
    assert {key: type(value) for key, value in occupancy.items()} == dict.fromkeys(stored["governor_occupancy"], int)
    assert (figures["decisive_start"], figures["n_resamples"]) == (stored["decisive_start"], stored["n_resamples"])


def test_the_registered_variance_is_record_33s_and_35s():
    assert round(deflated_sharpe_ratio(1.3135 / math.sqrt(365), 4581, 2, registered_var_trials()), 7) == 0.9999982


@pytest.mark.parametrize(
    "gap, name, message",
    [
        ("c_grid", "filled", "c_grid must be 'forward_filled' or 'raw', got 'filled'"),
        ("c_governed", "governed", "c_governed must be 'multiplier_times_net' or 'governed_positions', got 'governed'"),
        ("c_stress", "stressed", "c_stress must be 'extra_on_book' or 'rebuilt', got 'stressed'"),
        ("c_stress_final", "governed", "c_stress_final must be 'as_governed' or 'multiplier_times_net', got 'governed'"),
        ("c_year", "end", "c_year must be 'start' or 'close', got 'end'"),
    ],
    ids=["c_grid", "c_governed", "c_stress", "c_stress_final", "c_year"],
)
def test_a_name_no_candidate_holds_is_refused_by_name_before_any_build(gap, name, message, inputs, monkeypatch):
    weights_calls = _recorder(monkeypatch, "sleeve_weights")

    with pytest.raises(ValueError, match=re.escape(message)):
        _figures(inputs, **{gap: name})

    assert not weights_calls
