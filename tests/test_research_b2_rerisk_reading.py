"""`zcrypto research eval` over B2's re-risk reading, `b2-rerisk-reading`, a closed trial's subjects, retired whole.

Its tests reach `cli/data/__init__.py`, `cli/derivatives/funding.py`, `cli/ohlc/dataset.py`, `cli/registry/__init__.py`,
`cli/research/command.py` and `tests/rolling_fixtures.py` through the research fixtures modules; each is named here so
`infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import math

import polars as pl
import pytest

from cli.__main__ import app
from cli.alpha import A2Config, a2_book_returns
from cli.alpha.a1 import _inverse_vol_weights
from cli.portfolio.crossfreq_system import _ffill_btc
from cli.research import subjects, subjects_b2
from tests.research_b2_fixtures import (
    _B2_ASSETS,
    _B2_READING_2_SIGNAL_KEYS,
    _B2_RERISK_SIGNAL_KEYS,
    _B2_RERISK_SPEC_KEYS,
    _B2_SPOILT,
    _b2_reentry_dataset,
    _not_parquet,
    _patching,
    _recording,
)
from tests.research_fixtures import _anchor, _rolling_set, runner

pytestmark = pytest.mark.retired


@pytest.mark.retired
def test_the_rerisk_readings_inputs_are_the_overlays_union_and_arm_a_its_full_long_size_and_each_signal_by_its_reader(monkeypatch):
    calls = []
    overlay = subjects_b2._B2OverlayInputs(["ts"], {"BTC": [1.0]}, ["close"], {"BTC": [0.0]}, {"BTC": [-3.0]}, {"BTC": [0.5]}, 2.0)
    _patching(monkeypatch, "_b2_overlay_inputs", lambda *arguments: calls.append(arguments) or overlay)
    _patching(monkeypatch, "_b2_full_long", lambda h4_prices: calls.append(("_b2_full_long", h4_prices)) or "full long")
    ratios = {key: f"ratio {key}" for key in _B2_READING_2_SIGNAL_KEYS[2:6]}
    sides = {key: f"side {key}" for key in _B2_READING_2_SIGNAL_KEYS[6:]}
    singles = ("_b2_oi_signal", "_b2_ratio_signal", "_b2_liq_signal", "_b2_oi_log_delta_signal", "_b2_oi_momentum_signal")
    readers = {name: name for name in singles} | {"_b2_ratio_signals": ratios, "_b2_liq_side_signals": sides}
    for name, out in readers.items():
        _patching(monkeypatch, name, lambda reader, h4_ts, name=name, out=out: calls.append((name, reader, h4_ts)) or out)
    reader, window = object(), ("2024-01-01", "2024-06-30")

    inputs = subjects_b2._b2_rerisk_inputs("b2-rerisk-reading", reader, "ohlc-test", window, True)

    assert calls == [
        ("b2-rerisk-reading", subjects_b2._b2_funding_signal, 2.0, reader, "ohlc-test", window, True),
        ("_b2_full_long", overlay.h4_prices),
        *((name, reader, ["ts"]) for name in readers),
    ]
    signals = dict(zip(_B2_RERISK_SIGNAL_KEYS[:6], (overlay.signal, *singles))) | ratios | sides
    assert inputs == subjects_b2._B2ReriskInputs(
        overlay.h4_ts, overlay.h4_prices, overlay.close, overlay.arm_a, "full long", signals
    )
    assert list(inputs.signals) == list(_B2_RERISK_SIGNAL_KEYS)


@pytest.mark.retired
def test_the_rerisk_readings_full_long_size_is_the_reentries_own_over_rebuilt_books(monkeypatch):
    # BTC's missing close exercises the arms' BTC fill, and SOL's late open an asset absent at the start.
    prices = {
        a: [100.0 * (1 + 0.1 * i) * math.exp(0.002 * k + 0.08 * math.sin(k / (9 + 4 * i))) for k in range(420)]
        for i, a in enumerate(("BTC", "ETH", "SOL"))
    }
    prices["BTC"][200] = None
    prices["SOL"][:60] = [None] * 60
    sizes = _recording(monkeypatch, "full_long_sizes", lambda arguments, result: result)

    full_long = subjects_b2._b2_full_long(prices)

    fed = _ffill_btc(prices)
    levels = [
        a2_book_returns(
            fed,
            config=A2Config(
                lookbacks=lookbacks,
                short="off",
                target_vol=target_vol,
                vol_lookback=180,
                basket_lookback=180,
                periods_per_year=2190,
            ),
        )["vol_target_positions"]
        for lookbacks, target_vol in (((20, 50, 100), 0.12), ((60, 120, 240), 0.10), ((60, 120, 240), 0.12))
    ]
    ((arguments, result),) = sizes
    assert arguments == {"weights": _inverse_vol_weights(fed, lookback=180), "levels": levels, "assets": _B2_ASSETS}
    assert full_long == result and all(any(v > 0 for v in full_long[a]) for a in prices)


# Index 3 sits at the full-long size, 4 within the tolerance below it, 9 just past it and 5 flat; 2 and 7 sit on ±2, not past it.
_RERISK_FULL_LONG = [0.4] * 10
_RERISK_ARM_A = [0.3, 0.2, 0.1, 0.4, 0.4 - 1e-13, 0.0, 0.3, 0.25, 0.35, 0.4 - 1e-11]
_RERISK_SIGNAL = [2.5, -2.5, 2.0, 3.0, -3.0, 2.5, None, -2.0, None, 2.5]


@pytest.mark.retired
@pytest.mark.parametrize(
    ("tail", "expected"),
    [
        pytest.param("above", [True, False, False, None, None, None, None, False, None, True], id="above"),
        pytest.param("below", [False, True, False, None, None, None, None, False, None, False], id="below"),
    ],
)
def test_a_rerisk_flag_is_an_event_past_its_tail_below_full_long_another_read_close_below_it_and_none_elsewhere(tail, expected):
    flags = subjects_b2._b2_rerisk_flags({"BTC": _RERISK_SIGNAL}, {"BTC": _RERISK_ARM_A}, {"BTC": _RERISK_FULL_LONG}, tail)

    assert flags == {"BTC": expected}


@pytest.mark.retired
def test_the_rerisk_reading_counts_each_assets_events_and_others_below_full_long_per_signal_and_tail():
    # ETH's full-long size 0.26 leaves it below that size at 1, 2 and 7 alone.
    arm_a, full_long = {"BTC": _RERISK_ARM_A, "ETH": _RERISK_ARM_A}, {"BTC": _RERISK_FULL_LONG, "ETH": [0.26] * 10}
    signal = {"BTC": _RERISK_SIGNAL, "ETH": [2.5, 2.5, 3.0, 0.0, 0.0, 0.0, 0.0, -2.5, 0.0, 0.0]}
    inputs = subjects_b2._B2ReriskInputs([], {}, [], arm_a, full_long, {"binperp_oi_z30d": signal})

    counts = subjects_b2._b2_rerisk_counts(inputs)

    assert counts == {
        "events_per_asset": {
            "binperp_oi_z30d": {"above": {"below_full": {"BTC": 2, "ETH": 2}}, "below": {"below_full": {"BTC": 1, "ETH": 1}}}
        },
        "others_per_asset": {
            "binperp_oi_z30d": {"above": {"below_full": {"BTC": 3, "ETH": 1}}, "below": {"below_full": {"BTC": 4, "ETH": 2}}}
        },
    }


_B2_RERISK_SPEC = "docs/specs/00142-b2-rerisk-reading-design.md"


@pytest.mark.retired
def test_the_rerisk_reading_declares_the_4h_grid_its_keys_and_no_rule():
    reading = subjects.SUBJECTS["b2-rerisk-reading"]
    assert (reading.name, reading.intervals, reading.assets, reading.spec, reading.seeds) == (
        "b2-rerisk-reading",
        (240,),
        _B2_ASSETS,
        _B2_RERISK_SPEC,
        (42,),
    )
    assert reading.build is subjects_b2._build_b2_rerisk_reading and reading.metric_keys == _B2_RERISK_SPEC_KEYS
    assert (reading.verdict, reading.no_verdict, reading.incumbent, reading.family, reading.n_trials) == (None,) * 5


@pytest.mark.retired
def test_the_rerisk_reading_hands_every_cell_one_shared_draw_and_keys_its_rows(monkeypatch):
    prices = {a: [100.0 * (1 + 0.01 * i) * 1.003**k for k in range(30)] for i, a in enumerate(_B2_ASSETS)}
    full_long = {a: [0.2] * 29 for a in _B2_ASSETS}
    arm_a = {a: [0.0 if k % 4 == 0 else 0.2 if k % 3 == 0 else 0.1 for k in range(29)] for a in _B2_ASSETS}
    signals = {
        key: {a: [None if k < j else 3.0 * math.sin(k + i + j) for k in range(29)] for i, a in enumerate(_B2_ASSETS)}
        for j, key in enumerate(_B2_RERISK_SIGNAL_KEYS)
    }
    inputs = subjects_b2._B2ReriskInputs([], prices, ["close"] * 29, arm_a, full_long, signals)
    draws, calls = [], []
    _patching(monkeypatch, "stationary_bootstrap_blocks", lambda n_obs, **kwargs: draws.append((n_obs, kwargs)) or "draw")

    def contrast(flags, forwards, blocks, **kwargs):
        calls.append((flags, forwards, blocks, kwargs))
        return {series: {"pooled": [len(calls), index]} for index, series in enumerate(forwards)}

    _patching(monkeypatch, "event_contrast_blocks", contrast)

    metrics = subjects_b2._b2_rerisk_metrics(inputs)

    assert draws == [(29, {"mean_block": 102, "n_resamples": 40_000, "seed": 42})]
    forwards = subjects_b2._b2_reading_forwards(inputs.h4_prices)
    cells = [(key, tail) for key in _B2_RERISK_SIGNAL_KEYS for tail in ("above", "below")]
    far = (2.5 / 72, 100 - 2.5 / 72)
    assert calls == [
        (subjects_b2._b2_rerisk_flags(inputs.signals[key], arm_a, full_long, tail), forwards, "draw", {"far": far})
        for key, tail in cells
    ]
    for call, (key, tail) in enumerate(cells, start=1):
        for index, series in enumerate(f"fwd_{kind}_{hours}h" for kind in ("logret", "sumret") for hours in (4, 24, 96)):
            assert metrics[f"{key}_{series}"][tail] == {"below_full": {"pooled": [call, index]}}
    assert set(metrics) == _B2_RERISK_SPEC_KEYS
    assert (metrics["threshold"], metrics["full_long_tolerance"], metrics["mean_block"], metrics["n_resamples"]) == (
        2.0,
        1e-12,
        102,
        40_000,
    )
    assert metrics["far_percentiles"] == list(far)
    counts = subjects_b2._b2_rerisk_counts(inputs)
    assert (metrics["events_per_asset"], metrics["others_per_asset"]) == (counts["events_per_asset"], counts["others_per_asset"])


@pytest.mark.retired
def test_the_rerisk_reading_refuses_as_of_before_any_read(tmp_path, monkeypatch):
    _anchor(monkeypatch, _rolling_set(tmp_path))

    def read(*args, **kwargs):
        raise AssertionError("the reading read a series before refusing --as-of")

    _patching(monkeypatch, "_capturing_union", read)
    args = ["research", "eval", "--subject", "b2-rerisk-reading", "--dataset", "ohlc-rolling", "--as-of", "2026-10-03"]

    result = runner.invoke(app, args)

    assert result.exit_code == 1 and isinstance(result.exception, SystemExit), result.output
    assert (
        "b2-rerisk-reading evaluates a frozen set's 4h series, never the rolling dataset as of a day: drop --as-of and pass a "
        "frozen --dataset"
    ) in result.output


@pytest.mark.retired
@pytest.mark.parametrize(
    ("relpath", "spoil", "cause"),
    [
        pytest.param(f"derivatives-funding/{_B2_SPOILT}/funding.parquet", _not_parquet, "File out of specification", id="funding"),
        pytest.param(f"derivatives-oi/{_B2_SPOILT}/oi.parquet", _not_parquet, "File out of specification", id="oi"),
        pytest.param(
            "liquidations-daily/SOL/daily.parquet",
            lambda path: pl.read_parquet(path).drop("short_usd").write_parquet(path),
            '"short_usd" not found',
            id="liquidation-short",
        ),
    ],
)
def test_the_rerisk_reading_refuses_a_file_of_a_signals_set_it_cannot_read_naming_it(tmp_path, monkeypatch, relpath, spoil, cause):
    root = _b2_reentry_dataset(tmp_path)
    spoil(root / relpath)
    _anchor(monkeypatch, root)

    result = runner.invoke(app, ["research", "eval", "--subject", "b2-rerisk-reading", "--dataset", "ohlc-test"])

    assert result.exit_code == 1 and isinstance(result.exception, SystemExit), result.output
    assert f"{relpath}: " in result.output and cause in result.output
