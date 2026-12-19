"""`zcrypto research eval` over B1's seasonality conditioning, `b1-conditioning` and `b1-window-only`, a closed trial's
subjects, retired whole.

Its tests reach `cli/alpha/__init__.py`, `cli/alpha/b1.py`, `cli/data/__init__.py`, `cli/ohlc/dataset.py`,
`cli/portfolio/crossfreq_system.py`, `cli/registry/__init__.py`, `cli/research/command.py` and
`cli/validation/__init__.py` through the research fixtures modules; each is named here so `infra/scripts/consumers.sh
--direct` maps it to this file."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import polars as pl
import pytest

from cli.__main__ import app
from cli.registry.observed import ObservedReader
from cli.research import subjects, subjects_b1
from tests.research_b2_fixtures import _B2_ASSETS, _b1_dataset, _recording
from tests.research_family_fixtures import _B1_UNREADABLE_HISTORIES
from tests.research_fixtures import _anchor, runner
from tests.test_trial_registry_provenance import _trials

pytestmark = pytest.mark.retired


# Records 45 and 46's metric keys (docs/specs/00130 D3), pinned against the committed records below.
_B1_REGISTERED_KEYS = frozenset(
    {
        "ann_sharpe_noc",
        "ann_sharpe_noc_decisive",
        "arm_a_ann_sharpe_noc",
        "arm_a_ann_sharpe_noc_decisive",
        "arm_a_max_drawdown",
        "arm_a_spot_drag_pct_yr",
        "benchmark_ann_sharpe_noc",
        "benchmark_ann_sharpe_noc_decisive",
        "cost_stress_pass",
        "decisive_start",
        "dsr_corrected",
        "dsr_pass",
        "gated_per_year",
        "head_to_head_mean_outperf_2016",
        "head_to_head_spa_p_2016",
        "head_to_head_spa_p_full",
        "max_drawdown",
        "n_resamples",
        "passes",
        "per_period_sharpe_4h",
        "scaled_per_year",
        "spa_p_decisive_b102",
        "spa_p_decisive_b30",
        "spa_p_full",
        "spa_p_seed1234",
        "spa_p_seed7",
        "spa_pass",
        "spot_drag_pct_yr",
        "stamps_held",
        "stamps_positions_differ",
        "stamps_scaled",
        "turnover_a",
        "turnover_b",
        "turnover_reduction_pct",
        "worst_slice_relative_pass",
    }
)


@pytest.mark.retired
def test_the_b1_subjects_literals_are_the_ones_records_45_and_46_ran_with():
    assert subjects_b1._B1_COST_PER_SIDE == 0.006
    assert subjects_b1._B1_A2_ARMS == (((20, 50, 100), 0.12), ((60, 120, 240), 0.10), ((60, 120, 240), 0.12))
    assert subjects_b1._B1_LOOKBACK == 180
    assert subjects_b1._B1_DECISIVE_START == 1380
    assert subjects_b1._B1_N_RESAMPLES == 2000
    assert subjects_b1._B1_FROM_2016 == datetime(2016, 1, 1, tzinfo=UTC)
    assert subjects_b1._B1_GRID == ((30, 7), (30, 1234), (102, 42))


@pytest.mark.parametrize(
    ("name", "trial_id", "build"),
    [("b1-conditioning", 45, "_build_b1_conditioning"), ("b1-window-only", 46, "_build_b1_window_only")],
)
def test_each_b1_subject_declares_its_records_keys_and_is_evaluate_only(name, trial_id, build):
    subject = subjects.SUBJECTS[name]
    assert subject.metric_keys == _B1_REGISTERED_KEYS == frozenset(_trials()[trial_id]["metrics"])
    assert subject.build is getattr(subjects_b1, build)
    assert (subject.intervals, subject.assets, subject.seeds) == ((240,), _B2_ASSETS, (42, 7, 1234))
    assert subject.spec == "docs/specs/00045-b1-seasonality-conditioning-design.md"
    assert subject.verdict is None and subject.no_verdict is None and subject.incumbent is None


@pytest.mark.parametrize(
    ("name", "datasets"),
    [
        pytest.param("b1-conditioning", {"ohlc-test", "ohlc-15m"}, id="b1-conditioning"),
        pytest.param("b1-window-only", {"ohlc-test"}, id="b1-window-only"),
    ],
)
def test_only_b1_conditioning_reads_the_15m_set(tmp_path, name, datasets):
    reader = ObservedReader(_b1_dataset(tmp_path))
    subjects.SUBJECTS[name].build(reader, "ohlc-test", None)
    assert set(reader.block()) == datasets


@pytest.mark.retired
@pytest.mark.parametrize(
    ("spoil", "cause"),
    [
        pytest.param(Path.unlink, "No such file or directory", id="missing"),
        pytest.param(lambda path: path.write_bytes(b"not a parquet file"), "File out of specification", id="not-parquet"),
    ],
)
def test_b1_conditioning_names_a_15m_file_it_cannot_read(tmp_path, monkeypatch, spoil, cause):
    root = _b1_dataset(tmp_path)
    spoil(root / "ohlc-15m" / "SOL/EUR/15.parquet")
    _anchor(monkeypatch, root)

    result = runner.invoke(app, ["research", "eval", "--subject", "b1-conditioning", "--dataset", "ohlc-test"])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "ohlc-15m/SOL/EUR/15.parquet" in result.output and cause in result.output


@pytest.mark.retired
def test_b1_conditioning_refuses_a_15m_set_short_of_the_last_decision_boundary_in_its_own_terms(tmp_path, monkeypatch):
    root = _b1_dataset(tmp_path)
    for path in (root / "ohlc-15m").rglob("15.parquet"):
        # Eight hours off each file: the last close falls four hours short of the last decision boundary.
        pl.read_parquet(path).head(-32).write_parquet(path)
    _anchor(monkeypatch, root)

    result = runner.invoke(app, ["research", "eval", "--subject", "b1-conditioning", "--dataset", "ohlc-test"])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "b1-conditioning over the full history: 15m substrate ends at" in result.output
    assert "pass a --window that ends by the frozen ohlc-15m set's last bar" in result.output
    assert "refresh the substrate" not in result.output


@pytest.mark.parametrize(("start", "bars", "message"), _B1_UNREADABLE_HISTORIES)
@pytest.mark.parametrize("name", ["b1-conditioning", "b1-window-only"])
def test_a_b1_history_the_bar_cannot_read_is_refused_before_the_arms(tmp_path, monkeypatch, name, start, bars, message):
    _anchor(monkeypatch, _b1_dataset(tmp_path, start=start, bars=bars, m15=False))
    calls = _recording(monkeypatch, "a2_book_returns", lambda arguments, result: result)

    result = runner.invoke(app, ["research", "eval", "--subject", name, "--dataset", "ohlc-test"])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert f"{name} over the full history: " in result.output and message in result.output
    assert calls == []
