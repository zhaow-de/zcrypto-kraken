"""The third M2 try's subject, `cli/research/subjects_m2_band.py`."""

from __future__ import annotations

import re
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path

import polars as pl
import pytest

from cli.alpha import m2_band
from cli.alpha.perp_list import Panel, Refusal
from cli.derivatives import perp_panel
from cli.registry.errors import RegistryError
from cli.registry.observed import ObservedReader
from cli.research import subjects, subjects_m2_band
from cli.research.subject_core import SubjectError
from tests.m2_sign_fixtures import walks, write_six

pytestmark = pytest.mark.retired

HOURLY = "kraken-futures-hourly"
REFUSAL = ": it reads two frozen sets whole, never a window or an as-of: drop --window and --as-of"
NO_PANEL = f"ohlc-test's three files and {HOURLY}'s three do not lay out as a panel: "


def test_the_subject_is_a_try_of_its_family():
    assert set(subjects_m2_band.M2_BAND_SUBJECTS) == {"m2-band-56d"}
    subject = subjects_m2_band.M2_BAND_SUBJECTS["m2-band-56d"]

    assert subject.name == "m2-band-56d"
    assert subject.spec == "docs/specs/00189-m2-third-try-design.md"
    assert subject.intervals == (60,)
    assert subject.assets == ()
    assert subject.metric_keys == m2_band.KEYS
    assert subject.build is subjects_m2_band._build
    assert subject.verdict is m2_band.verdict
    assert subject.no_verdict is None
    assert subject.incumbent is None
    assert subject.seeds == ()
    assert subject.family == "M2"
    assert subject.n_trials == 3
    assert subjects.SUBJECTS.get("m2-band-56d") is subject

    first, second = subjects.SUBJECTS["m2-sign-60d"], subjects.SUBJECTS["m2-hedge-30d"]
    assert (first.n_trials, first.spec) == (1, "docs/specs/00187-m2-first-try-design.md")
    assert (second.n_trials, second.spec) == (2, "docs/specs/00188-m2-second-try-design.md")


def test_the_block_names_exactly_the_six_files(tmp_path, monkeypatch):
    write_six(tmp_path, walks(0, coins=11))
    # With the hourly set's files beside the panel set's own, a build that named the panel set for both would still load.
    for relpath in ("trade.parquet", "mark.parquet", "cost10.parquet"):
        shutil.copy(tmp_path / HOURLY / relpath, tmp_path / "ohlc-test" / relpath)
    simulate = m2_band.perp_book.simulate
    seen = []

    def spy(panel, rule, inputs, at, **named):
        seen.append((sorted(inputs), named.get("probes")))
        return simulate(panel, rule, inputs, at, **named)

    reader = ObservedReader(tmp_path)
    with monkeypatch.context() as patch:
        patch.setattr(m2_band.perp_book, "simulate", spy)
        out = subjects_m2_band._build(reader, "ohlc-test", None)

    assert seen == [(["close", "listed", "standing"], 126)]
    assert set(out) == m2_band.KEYS
    assert out == m2_band.read(perp_panel.load(ObservedReader(tmp_path), panel_set="ohlc-test"))
    assert {name: sorted(entry["files"]) for name, entry in reader.block().items()} == {
        HOURLY: ["cost10.parquet", "mark.parquet", "trade.parquet"],
        "ohlc-test": ["contracts.parquet", "costs.parquet", "funding.parquet"],
    }


@pytest.mark.parametrize(
    ("window", "as_of", "over"),
    [
        pytest.param(("2024-01-01", "2024-02-01"), None, "m2-band-56d over the window 2024-01-01 .. 2024-02-01", id="a-window"),
        pytest.param(None, "2026-04-01", "m2-band-56d over the full history", id="an-as-of"),
    ],
)
def test_a_window_and_an_as_of_are_refused(tmp_path, window, as_of, over):
    write_six(tmp_path, walks(0, coins=11))
    reader = ObservedReader(tmp_path)

    with pytest.raises(SubjectError, match=re.escape(REFUSAL)) as refusal:
        subjects_m2_band._build(reader, "ohlc-test", window, as_of=as_of)

    assert str(refusal.value) == over + REFUSAL
    with pytest.raises(RegistryError, match="accumulated nothing"):
        reader.block()


def test_a_panel_without_the_yardstick_is_refused(tmp_path):
    panel = walks(0, coins=11)
    renamed = tuple("PF_XBUUSD" if name == "PF_XBTUSD" else name for name in panel.contracts)
    assert renamed != panel.contracts
    write_six(tmp_path, panel._replace(contracts=renamed))

    with pytest.raises(Refusal, match="the panel holds no PF_XBTUSD"):
        subjects_m2_band._build(ObservedReader(tmp_path), "ohlc-test", None)


def _no_parquet(path: Path) -> None:
    path.write_bytes(b"not a parquet file")


def _first_ts_null(path: Path) -> None:
    frame = pl.read_parquet(path)
    first = pl.int_range(pl.len()) == 0
    frame.with_columns(ts=pl.when(first).then(None).otherwise(pl.col("ts"))).write_parquet(path)


def _ts_as_int(path: Path) -> None:
    pl.read_parquet(path).with_columns(ts=pl.col("ts").dt.epoch("us")).write_parquet(path)


@pytest.mark.parametrize(
    ("relpath", "spoil"),
    [
        pytest.param(f"{HOURLY}/mark.parquet", _no_parquet, id="no-parquet"),
        pytest.param("ohlc-test/funding.parquet", _first_ts_null, id="a-null-ts"),
        # `mark.parquet` is read after `trade.parquet`, the earlier file of its set.
        pytest.param(f"{HOURLY}/mark.parquet", _ts_as_int, id="ts-of-another-type"),
    ],
)
def test_a_file_that_cannot_be_read_is_refused_by_its_name(tmp_path, relpath, spoil):
    write_six(tmp_path, walks(0, coins=11))
    spoil(tmp_path / relpath)

    with pytest.raises(SubjectError, match=rf"^{re.escape(relpath)}: "):
        subjects_m2_band._build(ObservedReader(tmp_path), "ohlc-test", None)


def _without_its_rate(path: Path) -> None:
    pl.read_parquet(path).drop("funding_rate").write_parquet(path)


def _cost_as_text(path: Path) -> None:
    pl.read_parquet(path).with_columns(cost10_bp=pl.lit("x")).write_parquet(path)


def _a_contract_null(path: Path) -> None:
    frame = pl.read_parquet(path)
    one = pl.int_range(pl.len()) == 1000
    frame.with_columns(contract=pl.when(one).then(None).otherwise(pl.col("contract"))).write_parquet(path)


@pytest.mark.parametrize(
    ("relpath", "spoil"),
    [
        pytest.param("ohlc-test/funding.parquet", _without_its_rate, id="no-funding-rate"),
        pytest.param(f"{HOURLY}/cost10.parquet", _cost_as_text, id="cost10-as-text"),
        pytest.param("ohlc-test/costs.parquet", _a_contract_null, id="a-null-contract"),
    ],
)
def test_a_frame_the_panel_cannot_be_built_from_is_refused(tmp_path, relpath, spoil):
    write_six(tmp_path, walks(0, coins=11))
    spoil(tmp_path / relpath)

    with pytest.raises(SubjectError, match=rf"^{re.escape(NO_PANEL)}") as refusal:
        subjects_m2_band._build(ObservedReader(tmp_path), "ohlc-test", None)

    assert "\n" not in str(refusal.value)


def test_a_refusal_of_the_substrate_is_not_wrapped(tmp_path):
    write_six(tmp_path, walks(0, coins=11))
    path = tmp_path / "ohlc-test" / "costs.parquet"
    costs = pl.read_parquet(path)
    pl.concat([costs, costs.tail(1).with_columns(contract=pl.lit("PF_QQQUSD"))]).write_parquet(path)

    with pytest.raises(Refusal, match="the costs rows name PF_QQQUSD, which the contracts lack"):
        subjects_m2_band._build(ObservedReader(tmp_path), "ohlc-test", None)


@pytest.mark.parametrize(
    "kind",
    [
        pytest.param(ValueError, id="a-value-error"),
        pytest.param(TypeError, id="a-type-error"),
        pytest.param(pl.exceptions.ComputeError, id="a-polars-error"),
    ],
)
def test_what_the_reading_raises_after_the_panel_is_not_wrapped(tmp_path, monkeypatch, kind):
    write_six(tmp_path, walks(0, coins=11))
    fault = kind("a fault of the reading")
    handed = []

    def read(panel):
        handed.append(panel)
        raise fault

    monkeypatch.setattr(subjects_m2_band.m2_band, "read", read)
    with pytest.raises((kind, SubjectError)) as raised:
        subjects_m2_band._build(ObservedReader(tmp_path), "ohlc-test", None)

    assert raised.value is fault
    assert not isinstance(raised.value, SubjectError)
    assert [type(panel) for panel in handed] == [Panel]


def test_the_calendar_is_the_subjects_own(tmp_path, monkeypatch):
    write_six(tmp_path, walks(0, coins=11))
    own = subjects_m2_band._build(ObservedReader(tmp_path), "ohlc-test", None)
    assert own["decisions"]["count"] == 126

    start, end = datetime(2023, 10, 31, tzinfo=UTC), datetime(2026, 3, 1, tzinfo=UTC)
    monkeypatch.setitem(perp_panel.load.__kwdefaults__, "start", start)
    monkeypatch.setitem(perp_panel.load.__kwdefaults__, "end", end)
    moved = perp_panel.load(ObservedReader(tmp_path), panel_set="ohlc-test")
    hour = timedelta(hours=1)
    assert len(moved.usd) == (end - start) // hour < (subjects_m2_band._END - subjects_m2_band._START) // hour

    assert subjects_m2_band._build(ObservedReader(tmp_path), "ohlc-test", None) == own


def test_the_build_holds_the_real_panels_width(tmp_path):
    try:
        write_six(tmp_path, walks(0, coins=344))
        out = subjects_m2_band._build(ObservedReader(tmp_path), "ohlc-test", None)
    finally:
        for name in ("ohlc-test", HOURLY):
            shutil.rmtree(tmp_path / name, ignore_errors=True)

    assert set(out) == m2_band.KEYS
    assert out["decisions"]["count"] == 126
    assert out["decisions"]["not_standing"] == 0
