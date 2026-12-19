"""`zcrypto research eval` over B4's leg reading, `b4-leg-reading`, a closed trial's subjects, retired whole.

Its tests reach `cli/alpha/__init__.py`, `cli/alpha/a1.py`, `cli/data/__init__.py`, `cli/ohlc/dataset.py`,
`cli/portfolio/crossfreq_system.py`, `cli/portfolio/record44_legs.py`, `cli/registry/__init__.py`,
`cli/research/command.py` and `tests/rolling_fixtures.py` through the research fixtures modules; each is named here so
`infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import math
import statistics

import pytest

from cli.__main__ import app
from cli.alpha.b1 import book_turnover
from cli.alpha.b2 import net_of_cost, per_year_positions_differ
from cli.alpha.b4 import per_year_counts, per_year_means, per_year_sums
from cli.research import subject_core, subjects, subjects_b4
from cli.validation import ValidationError, max_drawdown, sharpe
from tests.research_b2_fixtures import _B2_ASSETS, _fake_benchmark, _fake_head_to_head, _fake_kill_bar, _patching, _recording
from tests.research_family_fixtures import _B4_LEG_SPEC_KEYS, _B4_LEGS, _b4_built_inputs, _b4_leg_short_reads, _b4_own_leg_books
from tests.research_fixtures import _anchor, _rolling_set, runner

pytestmark = pytest.mark.retired


_B4_LEG_SPEC = "docs/specs/00145-b4-leg-reading-design.md"
_B4_FUNDINGS = ("carried", "no_borrow")


@pytest.mark.parametrize("name", ["b4-leg-reading"])
def test_the_b4_leg_reading_declares_the_4h_grid_its_keys_and_no_rule(name):
    reading = subjects.SUBJECTS[name]
    assert len(_B4_LEG_SPEC_KEYS) == 31
    assert (reading.name, reading.intervals, reading.assets, reading.spec, reading.seeds) == (
        name,
        (240,),
        _B2_ASSETS,
        _B4_LEG_SPEC,
        (42,),
    )
    assert reading.build is subjects_b4._build_b4_leg_reading and reading.metric_keys == _B4_LEG_SPEC_KEYS
    assert (reading.verdict, reading.no_verdict, reading.incumbent, reading.family, reading.n_trials) == (None,) * 5


@pytest.mark.parametrize("name", ["b4-leg-reading"])
def test_the_b4_leg_inputs_hold_trial_58s_books_and_each_legs_two_beside_them(monkeypatch, name):
    reads = _b4_leg_short_reads()
    own = _b4_own_leg_books(*reads)
    # The short union moves each leg's two books: the leg held, its carried book short of BTC at some stamps, so the
    # borrow-free book differs from it.
    assert all(any(p != 0 for p in own[leg]["carried"][0][leg]) for leg in _B4_LEGS)
    assert all(own[leg]["no_borrow"][0] != own[leg]["carried"][0] for leg in _B4_LEGS)
    trial = subjects_b4._b4_inputs(subjects_b4._B4Reads(*reads))
    limited = _recording(monkeypatch, "_b4_limited", lambda arguments, result: result)

    inputs = subjects_b4._b4_leg_inputs(subjects_b4._B4Reads(*reads))

    assert inputs.trial == trial
    assert inputs.first_weight == {leg: own[leg]["first"] for leg in _B4_LEGS}
    assert inputs.books == {leg: {funding: own[leg][funding][0] for funding in _B4_FUNDINGS} for leg in _B4_LEGS}
    assert inputs.engaged == {leg: {funding: own[leg][funding][1] for funding in _B4_FUNDINGS} for leg in _B4_LEGS}
    # After trial 58's three books, each book and its engaged bars are its own pass through the limits, in the legs' order.
    cells = [(leg, funding) for leg in _B4_LEGS for funding in _B4_FUNDINGS]
    assert len(limited) == 3 + len(cells)
    for (leg, funding), (_, (book, engaged)) in zip(cells, limited[3:]):
        assert inputs.books[leg][funding] is book and inputs.engaged[leg][funding] is engaged


@pytest.mark.parametrize("name", ["b4-leg-reading"])
def test_the_b4_leg_books_are_arm_as_before_their_legs_first_weight_and_eth_btcs_are_trial_58s_before_sol_btcs(name):
    inputs = subjects_b4._b4_leg_inputs(subjects_b4._B4Reads(*_b4_leg_short_reads()))
    trial, n = inputs.trial, len(inputs.trial.close)
    sol = inputs.first_weight["SOL/BTC"]

    def first_differ(book: dict, other: dict) -> int:
        return next((k for k in range(n) if any(book[i][k] != other.get(i, [0.0] * n)[k] for i in book)), n)

    assert 0 < inputs.first_weight["ETH/BTC"] < sol < n
    for leg, first in inputs.first_weight.items():
        for book in inputs.books[leg].values():
            assert first <= first_differ(book, trial.arm_a) < n
    for funding, trial_book in (("carried", trial.arm_b), ("no_borrow", trial.no_borrow)):
        assert sol <= first_differ(inputs.books["ETH/BTC"][funding], trial_book) < n
        assert not any(trial_book["SOL/BTC"][:sol])


def _b4_leg_built_inputs(n: int = 1_400) -> subjects_b4._B4LegInputs:
    """`_b4_built_inputs`' trial and each leg's two books made by hand, for the metrics alone."""
    trial = _b4_built_inputs(n)
    books, engaged = {}, {}
    for j, leg in enumerate(_B4_LEGS):
        btc = [b if p == 0 else a for a, b, p in zip(trial.arm_a["BTC"], trial.arm_b["BTC"], trial.arm_b[leg])]
        carried = trial.arm_a | {"BTC": btc, leg: trial.arm_b[leg]}
        halved = [0.0 if k % 4 == 0 else 0.5 * p for k, p in enumerate(carried[leg])]
        books[leg] = {"carried": carried, "no_borrow": carried | {leg: halved}}
        engaged[leg] = {
            funding: {limit: [k < 1 + 3 * (2 * j + f) + m for k in range(n)] for m, limit in enumerate(("gross", "net", "margin"))}
            for f, funding in enumerate(_B4_FUNDINGS)
        }
    # Each leg's first weight past trial 58's, so a read from the one where the other belongs moves its slice.
    return subjects_b4._B4LegInputs(trial, {"ETH/BTC": 210, "SOL/BTC": 650}, books, engaged)


def _b4_own_leg_net(trial: subject_core._B4Inputs, book: dict) -> list[float]:
    """Net of each instrument's turnover at 0.006 a side and of the carry on the BTC the book's legs outweigh."""
    net = net_of_cost(book, {i: trial.returns[i] for i in book}, cost_per_side=0.006)
    btc = list(book["BTC"])
    for leg in (leg for leg in _B4_LEGS if leg in book):
        btc = [x - p for x, p in zip(btc, book[leg])]
    short = [max(0.0, -x) for x in btc]
    carry = [0.0002 * (s + max(0.0, s - p)) for s, p in zip(short, [0.0, *short[:-1]])]
    return [x - c for x, c in zip(net, carry)]


def _b4_own_leg_engagement(inputs: subjects_b4._B4LegInputs) -> dict:
    trial, close, n = inputs.trial, inputs.trial.close, len(inputs.trial.close)
    keys = ("held_per_year", "positions_differ_per_year", "turnover", "shortfall_stamps_per_year", "shortfall_mean_per_year")
    out = {key: {leg: {} for leg in _B4_LEGS} for key in (*keys, "carry_per_year", "limit_engaged")}
    for leg in _B4_LEGS:
        for funding, book in inputs.books[leg].items():
            short = [max(0.0, -(b - p)) for b, p in zip(book["BTC"], book[leg])]
            carry = [0.0002 * (s + max(0.0, s - p)) for s, p in zip(short, [0.0, *short[:-1]])]
            out["held_per_year"][leg][funding] = per_year_counts([p != 0 for p in book[leg]], close)
            out["positions_differ_per_year"][leg][funding] = per_year_positions_differ(trial.arm_a | {leg: [0.0] * n}, book, close)
            out["turnover"][leg][funding] = book_turnover(book)
            out["shortfall_stamps_per_year"][leg][funding] = per_year_counts([s > 0 for s in short], close)
            out["shortfall_mean_per_year"][leg][funding] = per_year_means(short, close)
            out["carry_per_year"][leg][funding] = per_year_sums(carry, close)
            out["limit_engaged"][leg][funding] = {limit: sum(flags) for limit, flags in inputs.engaged[leg][funding].items()}
    arm_b = trial.arm_b
    short_b = [max(0.0, -(arm_b["BTC"][k] - arm_b["ETH/BTC"][k] - arm_b["SOL/BTC"][k])) for k in range(n)]
    carry_b = [0.0002 * (s + max(0.0, s - p)) for s, p in zip(short_b, [0.0, *short_b[:-1]])]
    legs_held = [arm_b["ETH/BTC"][k] + arm_b["SOL/BTC"][k] for k in range(n)]
    return {
        "first_weight": inputs.first_weight,
        "primary_returns": {leg: n - first for leg, first in inputs.first_weight.items()},
        **out,
        "turnover_a": book_turnover(trial.arm_a),
        "turnover_b": book_turnover(arm_b),
        "context_carry_by_leg": {
            leg: math.fsum(c * arm_b[leg][k] / legs_held[k] if legs_held[k] else 0.0 for k, c in enumerate(carry_b))
            for leg in _B4_LEGS
        },
        "context_turnover_by_leg": {leg: book_turnover({leg: arm_b[leg]}) for leg in _B4_LEGS}
        | {"EUR": book_turnover({a: arm_b[a] for a in trial.arm_a})},
    }


@pytest.mark.parametrize("name", ["b4-leg-reading"])
def test_the_b4_leg_engagement_counts_each_books_holding_shortfall_carry_and_limits_and_trial_58s_by_leg(name):
    inputs = _b4_leg_built_inputs()
    own = _b4_own_leg_engagement(inputs)
    # Each funding's turnover and counts part from the other's, and each count from the other key's: a misread fails.
    assert all(sum(own["carry_per_year"][leg]["carried"].values()) > 0 for leg in _B4_LEGS)
    assert all(own["turnover"][leg]["carried"] != own["turnover"][leg]["no_borrow"] for leg in _B4_LEGS)
    for key in ("held_per_year", "positions_differ_per_year"):
        assert all(own[key][leg]["carried"] != own[key][leg]["no_borrow"] for leg in _B4_LEGS)
    assert all(own["held_per_year"][leg][f] != own["positions_differ_per_year"][leg][f] for leg in _B4_LEGS for f in _B4_FUNDINGS)
    assert all(v > 0 for v in own["context_carry_by_leg"].values())

    assert subjects_b4._b4_leg_engagement(inputs) == own


@pytest.mark.parametrize("name", ["b4-leg-reading"])
def test_the_b4_leg_reading_reads_each_cell_and_each_cost_layer_from_its_own_call(monkeypatch, name):
    inputs = _b4_leg_built_inputs()
    trial, close = inputs.trial, inputs.trial.close
    start = min(trial.first_weight.values())
    net_a = _b4_own_leg_net(trial, trial.arm_a)
    nets = {leg: {funding: _b4_own_leg_net(trial, book) for funding, book in inputs.books[leg].items()} for leg in _B4_LEGS}
    returns_b, returns_a = ({i: trial.returns[i] for i in book} for book in (trial.arm_b, trial.arm_a))
    layers = {
        "gross": (net_of_cost(trial.arm_b, returns_b, cost_per_side=0.0), net_of_cost(trial.arm_a, returns_a, cost_per_side=0.0)),
        "net_of_trading": (
            net_of_cost(trial.arm_b, returns_b, cost_per_side=0.006),
            net_of_cost(trial.arm_a, returns_a, cost_per_side=0.006),
        ),
        "net": (_b4_own_leg_net(trial, trial.arm_b), net_a),
    }
    assert layers["gross"][0] != layers["net_of_trading"][0] != layers["net"][0]
    for leg in _B4_LEGS:
        carried = inputs.books[leg]["carried"]
        assert nets[leg]["carried"] != net_of_cost(carried, {i: trial.returns[i] for i in carried}, cost_per_side=0.006)
    _patching(monkeypatch, "net_of_cost_verdict", _fake_head_to_head)
    heads = _recording(monkeypatch, "net_of_cost_verdict", lambda arguments, result: result)

    metrics = subjects_b4._b4_leg_metrics(inputs)

    reads = {"mean_block": 30, "seed": 42, "n_resamples": 2000}
    calls = []
    for leg in _B4_LEGS:
        first = inputs.first_weight[leg]
        for funding in _B4_FUNDINGS:
            net = nets[leg][funding]
            calls += [
                reads | {"book_net_of_cost": net[first:], "benchmark_net_of_cost": net_a[first:]},
                reads | {"book_net_of_cost": net, "benchmark_net_of_cost": net_a},
            ]
    calls += [reads | {"book_net_of_cost": b[start:], "benchmark_net_of_cost": a[start:]} for b, a in layers.values()]
    assert [arguments for arguments, _ in heads] == calls
    results = iter(result for _, result in heads)
    cells = {}
    for leg in _B4_LEGS:
        first = inputs.first_weight[leg]
        for funding in _B4_FUNDINGS:
            net, primary, full = nets[leg][funding], next(results), next(results)
            cell = {
                "head_to_head_mean_outperf_primary": primary["mean_outperformance"],
                "head_to_head_spa_p_primary": primary["spa_p_value"],
                "head_to_head_mean_outperf_full": full["mean_outperformance"],
                "head_to_head_spa_p_full": full["spa_p_value"],
                "mean_outperf_per_year": per_year_means([x - a for x, a in zip(net, net_a)], close),
                "ann_sharpe_noc_primary": sharpe(net[first:], periods_per_year=2190),
                "ann_sharpe_noc_full": sharpe(net, periods_per_year=2190),
                "max_drawdown_primary": max_drawdown(net[first:]),
                "max_drawdown_full": max_drawdown(net),
            }
            for key, value in cell.items():
                cells.setdefault(key, {}).setdefault(leg, {})[funding] = value
    context = {layer: next(results) for layer in layers}
    assert metrics == {
        **cells,
        "arm_a_ann_sharpe_noc_primary": {
            leg: sharpe(net_a[first:], periods_per_year=2190) for leg, first in inputs.first_weight.items()
        },
        "arm_a_ann_sharpe_noc_full": sharpe(net_a, periods_per_year=2190),
        "arm_a_max_drawdown_primary": {leg: max_drawdown(net_a[first:]) for leg, first in inputs.first_weight.items()},
        "arm_a_max_drawdown_full": max_drawdown(net_a),
        "context_head_to_head_mean_outperf": {layer: result["mean_outperformance"] for layer, result in context.items()},
        "context_head_to_head_spa_p": {layer: result["spa_p_value"] for layer, result in context.items()},
        **_b4_own_leg_engagement(inputs),
        "mean_block": 30,
        "seed": 42,
        "n_resamples": 2000,
    }


@pytest.mark.parametrize("name", ["b4-leg-reading"])
def test_the_b4_leg_readings_cost_layers_take_trial_58s_head_to_head_apart_into_its_gross_trades_and_carry(monkeypatch, name):
    inputs = _b4_leg_built_inputs()
    trial, n = inputs.trial, len(inputs.trial.close)
    start = min(trial.first_weight.values())
    _patching(monkeypatch, "a1_kill_bar", _fake_kill_bar)
    _patching(monkeypatch, "benchmark_4h_net_of_cost", _fake_benchmark)
    trial_58 = subjects_b4._b4_metrics(trial, n_trials=1)

    metrics = subjects_b4._b4_leg_metrics(inputs)

    def traded(book: dict) -> list[float]:
        return [0.006 * sum(abs(v[k] - (v[k - 1] if k else 0.0)) for v in book.values()) for k in range(n)]

    arm_b = trial.arm_b
    short = [max(0.0, -(arm_b["BTC"][k] - arm_b["ETH/BTC"][k] - arm_b["SOL/BTC"][k])) for k in range(n)]
    carry = [0.0002 * (s + max(0.0, s - p)) for s, p in zip(short, [0.0, *short[:-1]])]
    trades = [b - a for b, a in zip(traded(arm_b), traded(trial.arm_a))]
    mean, spa = metrics["context_head_to_head_mean_outperf"], metrics["context_head_to_head_spa_p"]
    assert (mean["net"], spa["net"]) == (trial_58["head_to_head_mean_outperf_primary"], trial_58["head_to_head_spa_p_primary"])
    assert statistics.fmean(trades[start:]) != 0 and statistics.fmean(carry[start:]) > 0
    assert math.isclose(mean["gross"] - mean["net_of_trading"], statistics.fmean(trades[start:]), rel_tol=1e-9)
    assert math.isclose(mean["net_of_trading"] - mean["net"], statistics.fmean(carry[start:]), rel_tol=1e-9)


@pytest.mark.parametrize("name", ["b4-leg-reading"])
def test_the_b4_leg_reading_refuses_fewer_than_2_returns_from_a_legs_first_weight_before_any_head_to_head(monkeypatch, name):
    built = _b4_leg_built_inputs()
    n = len(built.trial.close)
    inputs = built._replace(first_weight={"ETH/BTC": 200, "SOL/BTC": n - 1})
    heads = _recording(monkeypatch, "net_of_cost_verdict", lambda arguments, result: result)

    with pytest.raises(ValidationError) as refused:
        subjects_b4._b4_leg_metrics(inputs)

    assert str(refused.value) == "1 of its return indices follow SOL/BTC's first weight, and the head-to-head from it needs 2"
    assert heads == []
    _patching(monkeypatch, "net_of_cost_verdict", _fake_head_to_head)
    admitted = subjects_b4._b4_leg_metrics(built._replace(first_weight={"ETH/BTC": 200, "SOL/BTC": n - 2}))
    assert admitted["primary_returns"]["SOL/BTC"] == 2


@pytest.mark.parametrize("name", ["b4-leg-reading"])
def test_the_b4_leg_reading_refuses_as_of_before_any_read(tmp_path, monkeypatch, name):
    _anchor(monkeypatch, _rolling_set(tmp_path))

    def read(*args, **kwargs):
        raise AssertionError("the reading read a series before refusing --as-of")

    _patching(monkeypatch, "_capturing_union", read)
    args = ["research", "eval", "--subject", name, "--dataset", "ohlc-rolling", "--as-of", "2026-10-03"]

    result = runner.invoke(app, args)

    assert result.exit_code == 1 and isinstance(result.exception, SystemExit), result.output
    assert (
        f"{name} evaluates a frozen set's 4h series, never the rolling dataset as of a day: drop --as-of and pass a frozen "
        "--dataset"
    ) in result.output
