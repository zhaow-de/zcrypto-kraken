"""Synthetic cases of cli/research/tier6_batch2_control.py: the scope, gaps and grids, each record's configuration,
stored and tested keys and notes figures, the precision `missed` applies, the outcome, the parts, the control's two
refusals and its instrument checks, the ties at the two Tier 6 columns, the literal and its merge of the parts, the refusal
of a part from another tree or spec, the family figures, and one record of each group run end to end on a set written under
`tmp_path`. No case reads `data/`: the registry and its notes are tracked files.
"""

import hashlib
import json
import math
import random
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from cli.ohlc.dataset import read_parquet, to_frame, write_parquet
from cli.portfolio import a_family_books
from cli.portfolio.a_family_books import gated_b1_net
from cli.portfolio.record43_book import ASSETS, COST_PER_SIDE, btc_forward_filled
from cli.portfolio.record44_legs import REGISTRY_PATH
from cli.registry import TrialRegistry
from cli.research import tier6_batch2_control as control
from cli.research.tier6_batch2_control import (
    COLUMN_COSTS,
    GAPS,
    GROUP_OF,
    INTERVAL_OF,
    NOTES_FIGURES,
    RECORDS,
    NotesFigure,
    Outcome,
    at_stored_precision,
    grid,
    grid_part,
    instrument_checks,
    main,
    missed,
    outcome,
    record_config,
    record_gaps,
    stored_figures,
    stored_keys,
    weak_digest,
)
from cli.validation import sharpe
from tests.test_record44_legs import at_stored_precision as pins_at_stored_precision

REPO = Path(__file__).resolve().parents[1]
SPEC = REPO / "docs" / "specs" / "00183-tier6-second-batch-design.md"
REGISTERED = {r.trial_id: r for r in TrialRegistry(REGISTRY_PATH).records}
# The checkout's HEAD and spec sha256, which `literal` and `ties` require of every --from document.
HEAD, SPEC_SHA256 = control._provenance()
GRID_SIZES = {
    **dict.fromkeys(range(17, 25), 2),
    **dict.fromkeys(range(25, 33), 4),
    35: 20,
    36: 4,
    37: 8,
    38: 8,
    39: 8,
    **dict.fromkeys(range(40, 43), 4),
}
# Each record's configuration written by hand from its stored keys and its variant, and the count its DSR deflates at.
CONFIGS = {
    17: {"short_band": 0.0, "target_vol": 0.1, "n_trials": 24},
    18: {"short_band": 0.0, "target_vol": 0.12, "n_trials": 24},
    19: {"short_band": 0.03, "target_vol": 0.1, "n_trials": 24},
    20: {"short_band": 0.03, "target_vol": 0.12, "n_trials": 24},
    21: {"short_band": 0.05, "target_vol": 0.1, "n_trials": 24},
    22: {"short_band": 0.05, "target_vol": 0.12, "n_trials": 24},
    23: {"short_band": 0.1, "target_vol": 0.1, "n_trials": 24},
    24: {"short_band": 0.1, "target_vol": 0.12, "n_trials": 24},
    25: {"lookbacks": (10, 20, 40), "short_on": False, "target_vol": 0.1, "n_trials": 32},
    26: {"lookbacks": (10, 20, 40), "short_on": False, "target_vol": 0.12, "n_trials": 32},
    27: {"lookbacks": (10, 20, 40), "short_on": True, "target_vol": 0.1, "n_trials": 32},
    28: {"lookbacks": (10, 20, 40), "short_on": True, "target_vol": 0.12, "n_trials": 32},
    29: {"lookbacks": (20, 50, 100), "short_on": False, "target_vol": 0.1, "n_trials": 32},
    30: {"lookbacks": (20, 50, 100), "short_on": False, "target_vol": 0.12, "n_trials": 32},
    31: {"lookbacks": (20, 50, 100), "short_on": True, "target_vol": 0.1, "n_trials": 32},
    32: {"lookbacks": (20, 50, 100), "short_on": True, "target_vol": 0.12, "n_trials": 32},
    35: {"n_trials": 2},
    36: {"lookbacks": (20, 50, 100), "target_vol": 0.1, "n_trials": 34},
    37: {"lookbacks": (20, 50, 100), "target_vol": 0.12, "n_trials": 35},
    38: {"lookbacks": (60, 120, 240), "target_vol": 0.1, "n_trials": 36},
    39: {"lookbacks": (60, 120, 240), "target_vol": 0.12, "n_trials": 37},
    40: {"lookbacks": (10, 20, 40), "cadence": 7, "n_trials": 38},
    41: {"lookbacks": (20, 50, 100), "cadence": 7, "n_trials": 39},
    42: {"lookbacks": (20, 50, 100), "cadence": 14, "n_trials": 40},
}
# The stored keys beside a record's metrics: its benchmark's figures and its rule's legs that are no metric key.
BENCHMARK_AND_LEG_KEYS = {
    "A": {"gated_b1_net_sharpe", "leg_net_of_cost_ge_gated_b1"},
    "B": {"gated_b1_net_sharpe", "gated_b1_net_sharpe_postwarmup", "gated_b1_2014_pp_sharpe", "leg_net_of_cost_ge_gated_b1"},
    "C": {"benchmark_net_sharpe_full", "benchmark_net_sharpe_decisive"},
    "D": {"benchmark_net_sharpe_full", "benchmark_net_sharpe_decisive", "benchmark_max_drawdown"},
    "E": {"benchmark_net_sharpe_full", "benchmark_net_sharpe_decisive"},
}
SPA_LEG_KEYS = {"leg_spa_b102", "leg_spa_seed7", "leg_spa_seed1234"}
OCCUPANCY_KEYS = {"governor_occupancy_0_25": "0.25", "governor_occupancy_0_5": "0.5", "governor_occupancy_1_0": "1.0"}
# Each record's notes figures, counted from its tested line.
NOTES_COUNTS = {
    **dict.fromkeys(range(17, 25), 2),
    **{r: 3 if r in (27, 28, 31, 32) else 1 for r in range(25, 33)},
    35: 4,
    36: 5,
    37: 4,
    38: 6,
    39: 6,
    40: 9,
    41: 6,
    42: 7,
}
# The fractions a text writes as a percent; group B's carry is stored as a percent already.
PERCENT_KEYS = {"max_drawdown", "record33_max_drawdown", "benchmark_max_drawdown"}
INSTRUMENT_MATCHED = {
    "gated_b1_zero_fee_sharpe": [1.2441, 1.2441, True],
    "gated_b1_net_sharpe": [1.0471, 1.0471, True],
    "gated_b1_net_sharpe_postwarmup": [1.0708, 1.0708, True],
}
A_MISS = {"net_of_cost_sharpe": [0.5, 0.4003082075020854]}

# The real daily set's first stamp, so a group-B set's 2014 holds gated-B1 bars after its gate opens at bar 199.
START = datetime(2013, 9, 10, tzinfo=UTC)
START_4H = datetime(2019, 6, 1, tzinfo=UTC)


def _walk(n: int, *, seed: int, drift: float, sigma: float, bear_from: int | None = None) -> dict[str, list[float | None]]:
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


def _write_set(root: Path, interval: int, stamps: list[datetime], prices: dict[str, list[float | None]]) -> None:
    """Each asset's bars at `<root>/<asset>/EUR/<interval>.parquet`, a None close no bar."""
    for asset in ASSETS:
        rows = [
            [int(t.timestamp()), f"{p}", f"{p * 1.01}", f"{p * 0.99}", f"{p}", f"{p}", "10", 3]
            for t, p in zip(stamps, prices[asset], strict=True)
            if p is not None
        ]
        write_parquet(to_frame(rows), root / asset / "EUR" / f"{interval}.parquet")


def _legacy_digest(root: Path, interval: int) -> str:
    """tests/test_legacy_dataset_pins.py's `_legacy_manifest` over one interval, written again, and its sha256."""
    parts = []
    for asset in ("ADA", "AVAX", "BTC", "DOGE", "DOT", "ETH", "LINK", "LTC", "SOL", "XRP"):
        frame = read_parquet(root / asset / "EUR" / f"{interval}.parquet")
        parts.append(f"{asset}:{len(frame)}:{frame['ts'][0]}:{frame['ts'][-1]}:{frame['close'][0]}:{frame['close'][-1]}")
    return hashlib.sha256("|".join(sorted(parts)).encode()).hexdigest()


def _builds_fail(monkeypatch) -> None:
    """Every build the control makes after its refusals, stood in by a call that fails the case."""

    def fail(*args, **kwargs):
        raise AssertionError("a build ran before the refusal")

    for name in ("load_union", "record_inputs", "record_figures", "instrument_checks"):
        monkeypatch.setattr(control, name, fail)


def _control_doc(records: dict[int, dict[tuple, dict]], checks: dict | None = None) -> dict:
    doc = {
        "mode": "control",
        "head": HEAD,
        "spec": SPEC_SHA256,
        "records": {
            str(r): [{"combination": list(c), "misses": misses} for c, misses in runs.items()] for r, runs in records.items()
        },
    }
    if checks is not None:
        doc["instrument_checks"] = checks
    return doc


def _ties_doc(record_id: int, combinations: tuple, maker: dict, taker: dict) -> dict:
    return {
        "mode": "ties",
        "head": HEAD,
        "spec": SPEC_SHA256,
        "record": record_id,
        "combinations": [list(c) for c in combinations],
        "columns": {"maker": {"parted": maker}, "taker": {"parted": taker}},
    }


def _runs(record_id: int, matching: tuple) -> dict[tuple, dict]:
    """A record's grid, each combination missing one figure but those in `matching`."""
    return {c: {} if c in matching else {"passes": [0, 1]} for c in grid(record_id)}


def _write_json(path: Path, doc: dict) -> str:
    path.write_text(json.dumps(doc))
    return str(path)


def _literal(capsys, *paths: str) -> tuple[int, str, str]:
    rc = main(["literal", "--from", *paths])
    captured = capsys.readouterr()
    return rc, captured.out, captured.err


def _matched(out: str) -> dict:
    namespace: dict = {}
    exec(out, namespace)  # the literal's whole output parses as Python
    return namespace["MATCHED"]


def test_the_scope_is_d1s_24_in_five_groups_and_the_grids_total_108():
    assert RECORDS == (17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 35, 36, 37, 38, 39, 40, 41, 42)
    assert GROUP_OF == {
        **dict.fromkeys(range(17, 25), "A"),
        **dict.fromkeys(range(25, 33), "B"),
        35: "C",
        **dict.fromkeys(range(36, 40), "D"),
        **dict.fromkeys(range(40, 43), "E"),
    }
    assert INTERVAL_OF == {"A": 1440, "B": 1440, "C": 1440, "D": 240, "E": 1440}
    assert {group: tuple((gap.keyword, gap.candidates) for gap in gaps) for group, gaps in GAPS.items()} == {
        "A": (("a_gross", ("positions", "book_base")),),
        "B": (("b_maxdd", ("zero_fee", "net")), ("b_bench2014", ("zero_fee", "net"))),
        "C": (
            ("c_grid", ("forward_filled", "raw")),
            ("c_governed", ("multiplier_times_net", "governed_positions")),
            ("c_stress", ("extra_on_book", "rebuilt")),
            ("c_stress_final", ("as_governed", "multiplier_times_net")),
            ("c_year", ("start", "close")),
        ),
        "D": (("d_maxdd", ("net", "zero_fee")), ("d_year", ("start", "close")), ("d_seed_block", ("b30", "b102"))),
        "E": (("e_sharpe", ("series", "offset_mean")), ("e_year", ("start", "close"))),
    }
    assert [gap.keyword for gap in record_gaps(36)] == ["d_maxdd", "d_year"]
    assert all(record_gaps(r) == GAPS[GROUP_OF[r]] for r in RECORDS if r != 36)

    assert {r: len(grid(r)) for r in RECORDS} == GRID_SIZES
    assert sum(len(grid(r)) for r in RECORDS) == 108
    for r in RECORDS:
        combinations = grid(r)
        assert len(set(combinations)) == len(combinations), r
        assert all(len(c) == len(record_gaps(r)) and set(c) <= {1, 2} for c in combinations), r
        assert list(combinations) == sorted(combinations), r
    assert grid(17) == ((1,), (2,))
    assert grid(25) == ((1, 1), (1, 2), (2, 1), (2, 2))

    at = {gap.keyword: i for i, gap in enumerate(record_gaps(35))}
    final_2 = [c for c in grid(35) if c[at["c_stress_final"]] == 2]
    assert len(final_2) == 4
    assert all(c[at["c_governed"]] == 2 and c[at["c_stress"]] == 1 for c in final_2)
    # Every other combination of the five gaps is in the grid at c_stress_final's 1.
    assert sum(1 for c in grid(35) if c[at["c_stress_final"]] == 1) == 16


def test_record_config_is_the_registrys_24():
    assert {r: record_config(r) for r in RECORDS} == CONFIGS


def test_every_records_tested_keys_are_its_registry_keys():
    for r in RECORDS:
        metrics = REGISTERED[r].metrics
        figures = control.tested(r)
        assert {k for k, v in figures.items() if not isinstance(v, NotesFigure)} == set(metrics), r
        assert all(figures[k] == v for k, v in metrics.items()), r

        keys = stored_keys(r)
        assert len(keys) == len(set(keys)), r
        beside = BENCHMARK_AND_LEG_KEYS[GROUP_OF[r]] | (SPA_LEG_KEYS if r in (37, 38, 39) else set())
        assert beside <= set(keys), r
        metric_part = set(keys) - beside
        joined = {"governor_occupancy" if k in OCCUPANCY_KEYS else k for k in metric_part}
        assert joined == set(metrics), r
        if r == 35:
            assert set(OCCUPANCY_KEYS) <= metric_part
        assert "dsr_var33_undivided" not in keys and "worst_book_slice" not in keys, r

    figures = {key: float(i) for i, key in enumerate(stored_keys(35)) if key not in OCCUPANCY_KEYS}
    figures["governor_occupancy"] = {"0.25": 113, "0.5": 1510, "1.0": 2958}
    stored = stored_figures(figures | {"unstored": 1.0}, 35)
    assert list(stored) == list(stored_keys(35))
    assert {k: stored[k] for k in OCCUPANCY_KEYS} == {
        "governor_occupancy_0_25": 113,
        "governor_occupancy_0_5": 1510,
        "governor_occupancy_1_0": 2958,
    }


def test_each_notes_text_is_written_in_its_records_notes(monkeypatch):
    entries_by_record = dict(NOTES_FIGURES)
    assert tuple(entries_by_record) == RECORDS
    assert {r: len(entries) for r, entries in entries_by_record.items()} == NOTES_COUNTS
    checked = 0
    for r, entries in entries_by_record.items():
        metrics = REGISTERED[r].metrics
        for entry in entries:
            assert entry.text in REGISTERED[r].notes, (r, entry.text)
            assert entry.kind in ("value", "range", "exact"), entry.text
            assert len(entry.values) == (2 if entry.kind == "range" else len(entry.keys)), entry.text
            for value in entry.values:
                written = f"{value:.{entry.decimals}f}" if isinstance(value, float) else str(value)
                assert written in entry.text, (entry.text, written)
            percent = PERCENT_KEYS | ({"spot_drag_pct_yr"} if r == 38 else set())
            assert entry.scales == tuple(100 if key in percent else 1 for key in entry.keys), entry.text
            if set(entry.keys) <= set(metrics):
                monkeypatch.setitem(NOTES_FIGURES, r, (entry,))
                assert missed(dict(metrics), r) == {}, (r, entry.text)
                checked += 1
    # Those of 17–24's net, 27/28/31/32's carry and net, 35's four, 36's pair, 38's range and drag, 39's pair and range,
    # 40's two decisive figures and 42's full Sharpe.
    assert checked == 8 + 8 + 4 + 1 + 2 + 2 + 2 + 1

    carry = next(e for e in entries_by_record[27] if e.keys == ("margin_drag_pct_yr",))
    monkeypatch.setitem(NOTES_FIGURES, 27, (carry._replace(scales=(100,)),))
    assert set(missed(dict(REGISTERED[27].metrics), 27)) == {carry.text}
    drag = next(e for e in entries_by_record[38] if e.keys == ("spot_drag_pct_yr",))
    monkeypatch.setitem(NOTES_FIGURES, 38, (drag._replace(scales=(1,)),))
    assert set(missed(dict(REGISTERED[38].metrics), 38)) == {drag.text}


_PERCENT = NotesFigure("maxDD 12.47%", ("max_drawdown",), (12.47,), 2, (100,), "value")
_RANGE = NotesFigure("0.91-0.95", ("dsr_var33_undivided",), (0.91, 0.95), 2, (1,), "range")
_P_KEYS = ("spa_p_decisive_b30", "spa_p_decisive_b102", "spa_p_seed7", "spa_p_seed1234")
_P_RANGE = NotesFigure("p 0.0065-0.0110", _P_KEYS, (0.0065, 0.0110), 4, (1, 1, 1, 1), "range")
_FLAG = NotesFigure("beats_benchmark_worst=True", ("beats_benchmark_worst",), (True,), 0, (1,), "exact")
_SLICE = NotesFigure("book worst 2018=-0.0738", ("worst_book_slice", "worst_book_sharpe"), ("2018", -0.0738), 4, (1, 1), "value")
_COUNTS = NotesFigure("book smaller DD 1/11", ("n_slices_book_smaller_drawdown", "n_compared"), (1, 11), 0, (1, 1), "exact")
_OCCUPANCY = {"0.25": 113, "0.5": 1510, "1.0": 2958}


def _notes(entry: NotesFigure, *values) -> tuple:
    return (entry.text, entry), dict(zip(entry.keys, values, strict=True))


@pytest.mark.parametrize(
    ("record_id", "stored", "figures", "holds"),
    [
        pytest.param(17, ("dsr", 0.9999955003213208), {"dsr": 0.9999955003213208 + 0.5e-12}, True, id="16-decimals-0.5e-12-off"),
        pytest.param(17, ("dsr", 0.9999955003213208), {"dsr": 0.9999955003213208 + 1.5e-12}, False, id="16-decimals-1.5e-12-off"),
        pytest.param(17, ("spa_p_value", 0.03296703296703297), {"spa_p_value": 33 / 1001}, True, id="a-p-value-on-its-lattice"),
        pytest.param(17, ("spa_p_value", 0.03296703296703297), {"spa_p_value": 33 / 1001 + 1e-15}, False, id="a-p-value-1e-15-off"),
        pytest.param(
            32,
            ("net_of_cost_spa_p", 0.496751624187906),
            {"net_of_cost_spa_p": 0.496751624187906 - 1e-15},
            False,
            id="a-head-to-head-p-value-1e-15-off",
        ),
        pytest.param(35, ("sharpe_full", 1.3135), {"sharpe_full": 1.31349}, True, id="four-decimals-rounding-to-it"),
        pytest.param(35, ("sharpe_full", 1.3135), {"sharpe_full": 1.31356}, False, id="four-decimals-rounding-off-it"),
        pytest.param(35, ("dsr", 0.9999982), {"dsr": 0.99999824}, True, id="seven-decimals-rounding-to-it"),
        pytest.param(35, ("dsr", 0.9999982), {"dsr": 0.99999826}, False, id="seven-decimals-rounding-off-it"),
        pytest.param(35, ("spa_p_value_full", 0.2779), {"spa_p_value_full": 556 / 2001}, True, id="a-35-p-value-at-four-decimals"),
        pytest.param(35, ("cap_breach_bars", 156), {"cap_breach_bars": 156}, True, id="an-int-equal"),
        pytest.param(35, ("cap_breach_bars", 156), {"cap_breach_bars": 156.0000001}, False, id="an-int-off-by-a-fraction"),
        pytest.param(35, ("passes", 0), {"passes": 0}, True, id="a-flag-equal"),
        pytest.param(35, ("passes", 0), {"passes": 1}, False, id="a-flag-flipped"),
        pytest.param(40, ("worst_book_slice", "2018"), {"worst_book_slice": "2018"}, True, id="a-string-equal"),
        pytest.param(40, ("worst_book_slice", "2018"), {"worst_book_slice": "2022"}, False, id="a-string-other"),
        pytest.param(35, ("governor_occupancy", _OCCUPANCY), {"governor_occupancy": dict(_OCCUPANCY)}, True, id="a-dict-equal"),
        pytest.param(
            35,
            ("governor_occupancy", _OCCUPANCY),
            {"governor_occupancy": _OCCUPANCY | {"0.5": 1511}},
            False,
            id="a-dict-one-count-off",
        ),
        pytest.param(35, *_notes(_PERCENT, 0.12474), True, id="a-percent-rounding-to-it"),
        pytest.param(35, *_notes(_PERCENT, 0.12476), False, id="a-percent-rounding-off-it"),
        pytest.param(37, *_notes(_RANGE, 0.9149), True, id="a-range-its-low-end"),
        pytest.param(37, *_notes(_RANGE, 0.9549), True, id="a-range-its-high-end"),
        pytest.param(37, *_notes(_RANGE, 0.9551), False, id="a-range-above"),
        pytest.param(37, *_notes(_RANGE, 0.9049), False, id="a-range-below"),
        pytest.param(39, *_notes(_P_RANGE, 0.0065, 0.011, 0.0095, 0.01), True, id="a-range-over-four-figures"),
        pytest.param(39, *_notes(_P_RANGE, 0.0065, 0.0112, 0.0095, 0.01), False, id="a-range-one-of-four-out"),
        pytest.param(40, *_notes(_FLAG, 1), True, id="a-written-flag-equal-by-value"),
        pytest.param(40, *_notes(_FLAG, 0), False, id="a-written-flag-other"),
        pytest.param(40, *_notes(_SLICE, "2018", -0.07384), True, id="a-written-slice-and-sharpe"),
        pytest.param(40, *_notes(_SLICE, "2022", -0.0738), False, id="a-written-slice-other"),
        pytest.param(40, *_notes(_COUNTS, 1, 11), True, id="written-counts-equal"),
        pytest.param(40, *_notes(_COUNTS, 2, 11), False, id="written-counts-other"),
    ],
)
def test_d2s_precision(record_id, stored, figures, holds, monkeypatch):
    key, value = stored
    monkeypatch.setattr(control, "tested", lambda r: {key: value})

    misses = missed(figures, record_id)

    assert (misses == {}) is holds
    if not holds:
        assert set(misses) == {key}


@pytest.mark.parametrize(
    ("value", "stored"),
    [
        (1.31349, 1.3135),
        (1.31356, 1.3135),
        (1.3135, 1.3135),
        (0.99999824, 0.9999982),
        (0.99999826, 0.9999982),
        (0.12345, 0.1235),
        (0.04449, 0.0445),
        (0.1, 0.1),
        (0.06199, 0.062),
        (0.0620049, 0.062),
        (0.0624, 0.062),
        (0.4003082075020854, 0.4003082075020854),
        (156, 156),
        (156, 157),
        (1, 1.0),
    ],
)
def test_at_stored_precision_is_the_pins_own(value, stored):
    assert at_stored_precision(value, stored) == pins_at_stored_precision(value, stored)


def test_the_outcome_is_unique_tied_or_none():
    miss = {"passes": (0, 1)}

    assert outcome({(2,): miss, (1,): {}}) == Outcome("unique", ((1,),))
    assert outcome({(2, 1): {}, (1, 1): {}, (1, 2): miss, (2, 2): miss}) == Outcome("tie", ((1, 1), (2, 1)))
    assert outcome({(1, 1): {}, (1, 2): {}, (2, 1): {}, (2, 2): {}}) == Outcome("tie", ((1, 1), (1, 2), (2, 1), (2, 2)))
    assert outcome({(1,): miss, (2,): {"dsr": (0.5, 0.9)}}) == Outcome("none", ())


@pytest.mark.parametrize("n", [2, 3])
@pytest.mark.parametrize("record_id", [35, 37])
def test_the_parts_cover_each_grid_once(record_id, n):
    parts = [grid_part(record_id, i, n) for i in range(1, n + 1)]

    assert all(parts)
    assert tuple(c for part in parts for c in part) == grid(record_id)


def test_a_digest_mismatch_is_refused_before_any_build(tmp_path, monkeypatch, capsys):
    root = tmp_path / "ohlc-full"
    _write_set(root, 1440, [START + timedelta(days=k) for k in range(40)], _walk(40, seed=1, drift=0.001, sigma=0.02))
    monkeypatch.setattr(control, "DATA_ROOT", root)
    _builds_fail(monkeypatch)
    out = tmp_path / "control" / "17.json"

    rc = main(["control", "--records", "17", "--out", str(out)])

    captured = capsys.readouterr()
    digest, registered = weak_digest(root, 1440), REGISTERED[17].dataset_hash
    assert rc == 2
    assert digest != registered
    assert "record 17" in captured.err and digest in captured.err and registered in captured.err
    assert captured.out == ""
    assert not out.parent.exists()


def test_a_bar_from_the_first_of_april_is_refused_before_any_build(tmp_path, monkeypatch, capsys):
    root = tmp_path / "ohlc-full"
    stamps = [datetime(2026, 3, 2, tzinfo=UTC) + timedelta(days=k) for k in range(31)]
    prices = _walk(31, seed=2, drift=0.001, sigma=0.02)
    # Only BTC holds the last stamp, 2026-04-01 00:00.
    assert stamps[-1] == datetime(2026, 4, 1, tzinfo=UTC)
    for asset in ASSETS:
        if asset != "BTC":
            prices[asset][-1] = None
    _write_set(root, 1440, stamps, prices)
    monkeypatch.setattr(control, "DATA_ROOT", root)
    monkeypatch.setattr(control, "weak_digest", lambda root, interval: REGISTERED[40].dataset_hash)
    _builds_fail(monkeypatch)
    out = tmp_path / "control" / "40.json"

    rc = main(["control", "--records", "40", "--out", str(out)])

    captured = capsys.readouterr()
    assert rc == 2
    assert str(root / "BTC" / "EUR" / "1440.parquet") in captured.err and "2026-04-01" in captured.err
    assert not any(str(root / asset) in captured.err for asset in ASSETS if asset != "BTC")
    assert captured.out == ""
    assert not out.parent.exists()


# Each mode besides control that builds from the set: its arguments, the records it reads and their interval.
SET_READERS = {
    "ties": (("ties", "--record", "25"), (25,), 1440),
    "family-B": (("family", "--group", "B", "--cost", "maker"), tuple(range(25, 33)), 1440),
    "family-D": (("family", "--group", "D", "--cost", "maker"), tuple(range(36, 40)), 240),
}


def _reader_argv(mode: str, tmp_path: Path) -> tuple[list[str], Path | None]:
    """The mode's arguments and the file it writes; `ties` reads a control file of record 25 tied at (1, 1) and (2, 1)."""
    argv, _, _ = SET_READERS[mode]
    if argv[0] != "ties":
        return list(argv), None
    source = _write_json(tmp_path / "control.json", _control_doc({25: _runs(25, ((1, 1), (2, 1)))}))
    out = tmp_path / "ties" / "25.json"
    return [*argv, "--from", source, "--out", str(out)], out


@pytest.mark.parametrize("mode", SET_READERS)
def test_a_set_reading_mode_refuses_a_digest_mismatch_before_any_build(mode, tmp_path, monkeypatch, capsys):
    _, records, interval = SET_READERS[mode]
    step = timedelta(minutes=interval)
    root = tmp_path / "ohlc-full"
    _write_set(root, interval, [START_4H + step * k for k in range(40)], _walk(40, seed=1, drift=0.001, sigma=0.02))
    monkeypatch.setattr(control, "DATA_ROOT", root)
    _builds_fail(monkeypatch)
    argv, out = _reader_argv(mode, tmp_path)

    rc = main(argv)

    captured = capsys.readouterr()
    digest = weak_digest(root, interval)
    assert rc == 2
    assert len(captured.err.splitlines()) == len(records)
    for r in records:
        assert digest != REGISTERED[r].dataset_hash
        assert f"record {r}:" in captured.err and digest in captured.err and REGISTERED[r].dataset_hash in captured.err, r
    assert captured.out == ""
    assert out is None or not out.parent.exists()


@pytest.mark.parametrize("mode", SET_READERS)
def test_a_set_reading_mode_refuses_a_bar_from_the_first_of_april_before_any_build(mode, tmp_path, monkeypatch, capsys):
    _, records, interval = SET_READERS[mode]
    step = timedelta(minutes=interval)
    stamps = [datetime(2026, 4, 1, tzinfo=UTC) - step * (30 - k) for k in range(31)]
    prices = _walk(31, seed=2, drift=0.001, sigma=0.02)
    # Only BTC holds the last stamp, 2026-04-01 00:00.
    assert stamps[-1] == datetime(2026, 4, 1, tzinfo=UTC)
    for asset in ASSETS:
        if asset != "BTC":
            prices[asset][-1] = None
    root = tmp_path / "ohlc-full"
    _write_set(root, interval, stamps, prices)
    (registered,) = {REGISTERED[r].dataset_hash for r in records}
    monkeypatch.setattr(control, "DATA_ROOT", root)
    monkeypatch.setattr(control, "weak_digest", lambda root, interval: registered)
    _builds_fail(monkeypatch)
    argv, out = _reader_argv(mode, tmp_path)

    rc = main(argv)

    captured = capsys.readouterr()
    assert rc == 2
    assert str(root / "BTC" / "EUR" / f"{interval}.parquet") in captured.err and "2026-04-01" in captured.err
    assert not any(str(root / asset) in captured.err for asset in ASSETS if asset != "BTC")
    assert captured.out == ""
    assert out is None or not out.parent.exists()


def test_the_instrument_checks_fill_btc_and_read_the_post_warmup_window():
    stamps = [START + timedelta(days=k) for k in range(400)]
    prices = _walk(400, seed=3, drift=0.002, sigma=0.02)
    prices["BTC"][250] = None
    filled = btc_forward_filled(prices)
    zero, net = gated_b1_net(filled, cost_per_side=0.0), gated_b1_net(filled, cost_per_side=0.006)
    # The set's premise: bar 200 moves the post-warm-up Sharpe, so the window's first bar is read.
    assert sharpe(net[200:]) != sharpe(net[201:])

    checks = instrument_checks(stamps, prices)

    assert checks == {
        "gated_b1_zero_fee_sharpe": (sharpe(zero) * math.sqrt(365), 1.2441, False),
        "gated_b1_net_sharpe": (sharpe(net) * math.sqrt(365), 1.0471, False),
        "gated_b1_net_sharpe_postwarmup": (sharpe(net[200:]) * math.sqrt(365), 1.0708, False),
    }


def test_ties_builds_each_tied_combination_at_both_columns_and_parts_on_any_unequal_stored_figure(tmp_path, monkeypatch, capsys):
    tied = ((1, 1), (2, 1))
    source = _write_json(tmp_path / "control.json", _control_doc({36: _runs(36, tied)}))
    out = tmp_path / "ties" / "36.json"
    costs: list[float] = []
    built: list[tuple] = []
    monkeypatch.setattr(control, "_set_refusals", lambda record_ids: [])
    monkeypatch.setattr(control, "load_union", lambda interval, *, root: ([], {}))
    monkeypatch.setattr(control, "record_inputs", lambda r, ts, prices, *, cost_per_side: costs.append(cost_per_side) or r)
    base = {key: 1.0 for key in stored_keys(36)} | {"passes": 1, "ann_sharpe_noc": 1.3135, "unstored": 2.0}

    def run(by_combination: dict) -> tuple[str, dict]:
        costs.clear()
        built.clear()
        monkeypatch.setattr(control, "record_figures", lambda r, inputs, c: built.append(c) or by_combination[c])
        rc = main(["ties", "--from", source, "--record", "36", "--out", str(out)])
        assert rc == 0
        assert costs == [COLUMN_COSTS["maker"], COLUMN_COSTS["taker"]]
        assert built == [*tied, *tied]
        return capsys.readouterr().out, json.loads(out.read_text())

    printed, doc = run({tied[0]: base, tied[1]: base | {"unstored": 3.0}})
    assert "36 maker agree" in printed and "36 taker agree" in printed
    assert doc["mode"] == "ties" and doc["record"] == 36 and doc["combinations"] == [list(c) for c in tied]
    assert doc["columns"] == {"maker": {"parted": {}}, "taker": {"parted": {}}}

    printed, doc = run({tied[0]: base, tied[1]: base | {"passes": 0}})
    assert "36 maker parted passes (1, 1) 1 (2, 1) 0" in printed and "36 taker parted passes" in printed
    assert doc["columns"]["maker"] == doc["columns"]["taker"] == {"parted": {"passes": [1, 0]}}

    printed, doc = run({tied[0]: base, tied[1]: base | {"ann_sharpe_noc": math.nextafter(1.3135, 2)}})
    assert "36 maker parted ann_sharpe_noc" in printed
    assert doc["columns"]["maker"] == {"parted": {"ann_sharpe_noc": [1.3135, math.nextafter(1.3135, 2)]}}


def test_the_literal_is_the_matched_combinations_in_record_order(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(control, "RECORDS", (17, 25, 36, 40, 41))
    runs = {
        17: _runs(17, ((2,),)),
        25: _runs(25, ((1, 1), (2, 1))),
        36: _runs(36, ((1, 2), (2, 2))),
        40: _runs(40, ((1, 2),)),
        41: _runs(41, ()),
    }
    ties_25 = _write_json(tmp_path / "ties-25.json", _ties_doc(25, ((1, 1), (2, 1)), {}, {}))
    ties_36 = _write_json(tmp_path / "ties-36.json", _ties_doc(36, ((1, 2), (2, 2)), {}, {"passes": [1, 0]}))
    held = _write_json(tmp_path / "held.json", _control_doc(runs, INSTRUMENT_MATCHED))

    rc, out, err = _literal(capsys, held, ties_25, ties_36)

    assert rc == 0 and err == ""
    lines = out.splitlines()
    assert lines[0].startswith("# HEAD ") and lines[1].startswith("# spec ")
    assert _matched(out) == {17: ((2,),), 25: ((1, 1), (2, 1)), 40: ((1, 2),)}
    assert [line for line in lines if line.strip().startswith(("17:", "25:", "40:"))] == [
        "    17: ((2,),),",
        "    25: ((1, 1), (2, 1)),",
        "    40: ((1, 2),),",
    ]
    assert lines[-2:] == ["# 36 ambiguous ((1, 2), (2, 2))", "# 41 instrument finding"]

    rc, out, _ = _literal(capsys, held, ties_36)
    assert rc == 0
    assert _matched(out) == {17: ((2,),), 40: ((1, 2),)}
    assert "# 25 tie ((1, 1), (2, 1)), its ties output missing" in out.splitlines()

    missed_check = INSTRUMENT_MATCHED | {"gated_b1_net_sharpe": [1.0472, 1.0471, False]}
    for doc in (_control_doc(runs, missed_check), _control_doc(runs)):
        rc, out, _ = _literal(capsys, _write_json(tmp_path / "checks.json", doc), ties_25, ties_36)
        assert rc == 0
        assert _matched(out) == {40: ((1, 2),)}
        lines = out.splitlines()
        assert "# 17 instrument finding (gated-B1 check)" in lines
        assert "# 25 instrument finding (gated-B1 check)" in lines


def test_the_literal_merges_the_parts_and_refuses_a_grid_missing_or_doubled(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(control, "RECORDS", (37,))
    combinations = grid(37)
    tied = (combinations[1], combinations[5])
    runs = _runs(37, tied)
    first = _write_json(tmp_path / "part-1.json", _control_doc({37: {c: runs[c] for c in combinations[:4]}}))
    second = _write_json(tmp_path / "part-2.json", _control_doc({37: {c: runs[c] for c in combinations[4:]}}))
    ties = _write_json(tmp_path / "ties-37.json", _ties_doc(37, tied, {}, {}))

    rc, out, err = _literal(capsys, first, second, ties)
    assert rc == 0 and err == ""
    assert _matched(out) == {37: tied}

    rc, out, err = _literal(capsys, first, ties)
    assert rc == 2 and out == ""
    assert "record 37" in err and all(str(c) in err for c in combinations[4:])
    assert "missing" in err

    rc, out, err = _literal(capsys, first, first, ties)
    assert rc == 2 and out == ""
    assert "record 37" in err and "doubled" in err
    doubled = err[err.index("doubled") :]
    assert all(str(c) in doubled for c in combinations[:4])

    stray = (1, 2, 3)
    assert stray not in combinations
    beside = _write_json(tmp_path / "part-stray.json", _control_doc({37: {stray: {}}}))
    rc, out, err = _literal(capsys, first, second, beside, ties)
    assert rc == 2 and out == ""
    assert "record 37" in err and "missing" not in err and "doubled" not in err
    assert str(stray) in err[err.index("not in its grid") :]

    ties_out = tmp_path / "ties-out" / "37.json"
    monkeypatch.setattr(control, "_set_refusals", lambda record_ids: [])
    monkeypatch.setattr(control, "record_inputs", lambda *args, **kwargs: pytest.fail("ties built a refused record"))
    rc = main(["ties", "--from", first, "--record", "37", "--out", str(ties_out)])
    captured = capsys.readouterr()
    assert rc == 2 and captured.out == ""
    assert "record 37" in captured.err and "missing" in captured.err and all(str(c) in captured.err for c in combinations[4:])
    assert not ties_out.parent.exists()


def test_the_literal_and_ties_refuse_a_part_from_another_tree_or_spec(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(control, "RECORDS", (37,))
    combinations = grid(37)
    tied = (combinations[1], combinations[5])
    runs = _runs(37, tied)
    docs = (
        _control_doc({37: {c: runs[c] for c in combinations[:4]}}),
        _control_doc({37: {c: runs[c] for c in combinations[4:]}}),
        _ties_doc(37, tied, {}, {}),
    )
    other_head, other_spec = "0" * 40, hashlib.sha256(b"another spec").hexdigest()
    assert other_head != HEAD and other_spec != SPEC_SHA256
    neither = {key: value for key, value in docs[0].items() if key not in ("head", "spec")}
    # Each stale document, the place it takes among the three, and each field it is refused on: its value and the checkout's.
    stale = {
        "head": (0, docs[0] | {"head": other_head}, (("head", other_head, HEAD),)),
        "spec": (1, docs[1] | {"spec": other_spec}, (("spec", other_spec, SPEC_SHA256),)),
        "neither": (0, neither, (("head", "missing", HEAD), ("spec", "missing", SPEC_SHA256))),
        "ties-head": (2, docs[2] | {"head": other_head}, (("head", other_head, HEAD),)),
    }
    for name, (at, doc, fields) in stale.items():
        sources = [_write_json(tmp_path / f"{name}-{i}.json", d) for i, d in enumerate(docs)]
        sources[at] = _write_json(tmp_path / f"{name}-stale.json", doc)

        rc, out, err = _literal(capsys, *sources)

        assert rc == 2 and out == "", name
        assert err.splitlines() == [
            f"{sources[at]}: its {field} is {value}, not the checkout's {checkout}" for field, value, checkout in fields
        ], name

        sources[at] = _write_json(tmp_path / f"{name}-current.json", doc | {"head": HEAD, "spec": SPEC_SHA256})
        rc, out, err = _literal(capsys, *sources)
        assert rc == 0 and err == "", name
        assert _matched(out) == {37: tied}, name

    ties_out = tmp_path / "ties-out" / "37.json"
    monkeypatch.setattr(control, "_set_refusals", lambda record_ids: [])
    monkeypatch.setattr(control, "load_union", lambda interval, *, root: ([], {}))
    monkeypatch.setattr(control, "record_inputs", lambda *args, **kwargs: pytest.fail("ties built a part from another tree"))
    first = _write_json(tmp_path / "ties-from-1.json", docs[0] | {"head": other_head})
    second = _write_json(tmp_path / "ties-from-2.json", docs[1])
    argv = ["ties", "--from", first, second, "--record", "37", "--out", str(ties_out)]

    rc = main(argv)

    captured = capsys.readouterr()
    assert rc == 2 and captured.out == ""
    assert captured.err.splitlines() == [f"{first}: its head is {other_head}, not the checkout's {HEAD}"]
    assert not ties_out.parent.exists()

    _write_json(tmp_path / "ties-from-1.json", docs[0])
    monkeypatch.setattr(control, "record_inputs", lambda r, ts, prices, *, cost_per_side: r)
    monkeypatch.setattr(control, "record_figures", lambda r, inputs, c: dict.fromkeys(stored_keys(37), 1.0))
    assert main(argv) == 0
    written = json.loads(ties_out.read_text())
    assert (written["head"], written["spec"], written["combinations"]) == (HEAD, SPEC_SHA256, [list(c) for c in tied])


def test_the_family_figures_read_the_method_named(monkeypatch, capsys):
    calls: list[tuple[list, dict]] = []
    costs: list[tuple[int, float]] = []
    monkeypatch.setattr(control, "_set_refusals", lambda record_ids: [])
    monkeypatch.setattr(control, "load_union", lambda interval, *, root: ([], {}))

    def spa(matrix, **kwargs):
        calls.append((matrix, kwargs))
        return {"p_value": 0.25}

    monkeypatch.setattr(control, "reality_check_pvalue", spa)

    n_b = 210
    b_inputs = {
        r: SimpleNamespace(net=[0.001 * r + 1e-5 * k for k in range(n_b)], gated_b1_net=[2e-5 * k for k in range(n_b)])
        for r in range(25, 33)
    }

    def b_record_inputs(r, ts, prices, *, cost_per_side):
        costs.append((r, cost_per_side))
        return b_inputs[r]

    monkeypatch.setattr(control, "record_inputs", b_record_inputs)
    assert main(["family", "--group", "B", "--cost", "maker"]) == 0
    assert costs == [(r, COLUMN_COSTS["maker"]) for r in range(25, 33)]
    full = [[b_inputs[r].net[k] - b_inputs[r].gated_b1_net[k] for r in range(25, 33)] for k in range(n_b)]
    assert [(matrix, kwargs) for matrix, kwargs in calls] == [
        (full, {"mean_block": 17, "n_resamples": 2000, "seed": 42}),
        (full[200:], {"mean_block": 17, "n_resamples": 2000, "seed": 42}),
    ]
    assert len(calls[1][0]) == n_b - 200 and len(calls[1][0][0]) == 8

    calls.clear()
    costs.clear()
    n_d = 1400
    d_inputs = {
        r: SimpleNamespace(net=[0.001 * r + 1e-6 * k for k in range(n_d)], bench=[3e-6 * k for k in range(n_d)])
        for r in range(36, 40)
    }

    def d_record_inputs(r, ts, prices, *, cost_per_side):
        costs.append((r, cost_per_side))
        return d_inputs[r]

    monkeypatch.setattr(control, "record_inputs", d_record_inputs)
    capsys.readouterr()
    assert main(["family", "--group", "D", "--cost", "registered"]) == 0
    assert costs == [(r, COST_PER_SIDE) for r in range(36, 40)]
    decisive = [[d_inputs[r].net[k] - d_inputs[r].bench[k] for r in range(36, 40)] for k in range(1380, n_d)]
    assert [(matrix, kwargs) for matrix, kwargs in calls] == [
        (decisive, {"mean_block": 30, "n_resamples": 2000, "seed": 42}),
        (decisive, {"mean_block": 102, "n_resamples": 2000, "seed": 42}),
    ]
    assert len(decisive) == 20 and len(decisive[0]) == 4
    printed = capsys.readouterr().out
    assert "stored 0.0145" in printed and "stored 0.0165" in printed and printed.count("miss") == 2


def _bench_4h_stand_in(h4_prices, *, cost_per_side):
    """A stand-in for the 4h benchmark, whose real build costs seconds a set: a fifth of the equal-weight basket less a
    cost-sized drag."""
    return [
        0.2 * sum(h4_prices[a][k + 1] / h4_prices[a][k] - 1 for a in ASSETS) / len(ASSETS) - 0.01 * cost_per_side
        for k in range(len(h4_prices["BTC"]) - 1)
    ]


def test_one_record_of_each_group_runs_end_to_end_on_a_synthetic_set(tmp_path, monkeypatch, capsys):
    root = tmp_path / "ohlc-full"
    _write_set(
        root, 1440, [START + timedelta(days=k) for k in range(400)], _walk(400, seed=17, drift=0.004, sigma=0.03, bear_from=300)
    )
    _write_set(root, 240, [START_4H + timedelta(hours=4 * k) for k in range(1700)], _walk(1700, seed=36, drift=0.0004, sigma=0.012))
    digests = {interval: _legacy_digest(root, interval) for interval in (1440, 240)}
    monkeypatch.setattr(control, "DATA_ROOT", root)
    monkeypatch.setattr(control, "registered_dataset_hash", lambda r: digests[INTERVAL_OF[GROUP_OF[r]]])
    monkeypatch.setattr(a_family_books, "benchmark_4h_net_of_cost", _bench_4h_stand_in)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True, check=True).stdout.strip()
    spec = hashlib.sha256(SPEC.read_bytes()).hexdigest()
    records = (17, 25, 35, 36, 40)
    files = []
    for r in records:
        out = tmp_path / "control" / "new" / f"{r}.json"
        rc = main(["control", "--records", str(r), "--part", f"1/{len(grid(r))}", "--out", str(out)])
        lines = capsys.readouterr().out.splitlines()

        assert rc == 0, r
        assert lines[:2] == [f"# HEAD {head}", f"# spec {spec}"]
        first = grid(r)[0]
        for key in control.tested(r):
            assert sum(1 for line in lines if line.startswith(f"{r} {first} {key} |")) == 1, (r, key)
        doc = json.loads(out.read_text())
        assert doc["mode"] == "control"
        assert [(entry["combination"], set(entry["misses"]) <= set(control.tested(r))) for entry in doc["records"][str(r)]] == [
            (list(first), True)
        ]
        assert set(doc["records"]) == {str(r)}
        assert set(doc.get("instrument_checks", {})) == (
            {"gated_b1_zero_fee_sharpe", "gated_b1_net_sharpe", "gated_b1_net_sharpe_postwarmup"} if GROUP_OF[r] in "AB" else set()
        )
        # A part of a grid of more than one prints no outcome; the walk misses gated-B1's written Sharpes, so an A or B record
        # is an instrument finding whatever its part.
        assert not any(" outcome " in line for line in lines), r
        assert (f"{r} instrument finding (gated-B1 check)" in lines) == (GROUP_OF[r] in "AB"), r
        files.append(str(out))

    rc = main(["control", "--records", "17", "--out", str(tmp_path / "control" / "whole" / "17.json")])

    assert rc == 0
    assert capsys.readouterr().out.splitlines()[-2:] == ["17 outcome none ()", "17 instrument finding (gated-B1 check)"]

    monkeypatch.setattr(control, "RECORDS", records)
    rc, out, err = _literal(capsys, *files)

    assert rc == 2 and out == ""
    for r in records:
        assert f"record {r}" in err
        assert all(str(c) in err for c in grid(r)[1:]), r
