"""The funding read's subject, `cli/research/subjects_m1.py`."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from cli.alpha import funding_read
from cli.alpha.perp_list import NEVER
from cli.derivatives import perp_panel
from cli.registry.errors import RegistryError
from cli.registry.observed import ObservedReader
from cli.research import subjects_m1
from cli.research.subject_core import SubjectError
from tests.funding_read_fixtures import REAL_HOUR0, REAL_HOURS, planted, price_free, scattered, write_sets

pytestmark = pytest.mark.retired

REPO = Path(__file__).resolve().parents[1]
PANEL, HOURLY = "kraken-futures-panel", "kraken-futures-hourly"
PANEL_FILES = ("contracts.parquet", "costs.parquet", "funding.parquet")
FOUR = (*((PANEL, relpath) for relpath in PANEL_FILES), (HOURLY, "cost10.parquet"))
REFUSAL = ": it reads two frozen sets whole, never a window or an as-of: drop --window and --as-of"


def test_the_subject_is_ruleless_under_its_spec():
    assert set(subjects_m1.M1_SUBJECTS) == {"m1-funding-read"}
    subject = subjects_m1.M1_SUBJECTS["m1-funding-read"]

    assert subject.name == "m1-funding-read"
    assert subject.spec == "docs/specs/00186-funding-read-design.md"
    assert subject.intervals == (60,)
    assert subject.assets == ()
    assert subject.metric_keys == funding_read.KEYS
    assert subject.build is subjects_m1._build
    assert subject.verdict is None and subject.no_verdict is None
    assert subject.family is None and subject.n_trials is None


def test_the_block_names_exactly_the_four_files(tmp_path):
    write_sets(tmp_path, planted("lasting"))
    for stray in ("ohlc-test/marks.parquet", f"{HOURLY}/trade.parquet", f"{HOURLY}/mark.parquet"):
        (tmp_path / stray).write_bytes(b"not a parquet file")
    reader = ObservedReader(tmp_path)

    assert subjects_m1._build(reader, "ohlc-test", None) == funding_read.read(planted("lasting"))
    assert {name: sorted(entry["files"]) for name, entry in reader.block().items()} == {
        HOURLY: ["cost10.parquet"],
        "ohlc-test": sorted(PANEL_FILES),
    }


def test_the_calendar_is_the_subjects_own_when_the_panels_defaults_move(tmp_path, monkeypatch):
    write_sets(tmp_path, planted("lasting"))
    monkeypatch.setitem(perp_panel.build.__kwdefaults__, "start", datetime(2023, 10, 30, tzinfo=UTC))
    monkeypatch.setitem(perp_panel.build.__kwdefaults__, "end", datetime(2026, 3, 1, tzinfo=UTC))

    assert subjects_m1._build(ObservedReader(tmp_path), "ohlc-test", None) == funding_read.read(planted("lasting"))


def test_a_closing_date_and_an_absent_cell_come_back_through_the_four_files(tmp_path, monkeypatch):
    panel = scattered(0)
    assert (panel.closed != NEVER).any() and all(np.isnan(cells).any() for cells in (panel.funding, panel.cost, panel.cost10))
    # The panel is the calendar's first 3,600 hours, so the subject's calendar is made to end where it does.
    end = datetime(1970, 1, 1, tzinfo=UTC) + timedelta(hours=panel.hour0 + len(panel.funding))
    monkeypatch.setattr(subjects_m1, "_END", end)
    write_sets(tmp_path, panel, panel_set="made-up")

    out = subjects_m1._build(ObservedReader(tmp_path), "made-up", None)

    assert out == funding_read.read(panel)
    assert out["line_not_measured"] == 0


def _named(message: str) -> list[tuple[str, str]]:
    """The files of the four that `message` names."""
    return [key for key in FOUR if "/".join(key) in message]


def test_a_set_under_the_panels_name_is_refused_for_its_bytes(tmp_path, monkeypatch):
    write_sets(tmp_path, planted("lasting"), panel_set=PANEL)
    real = {key: hashlib.sha256((tmp_path / key[0] / key[1]).read_bytes()).hexdigest() for key in FOUR}
    assert set(subjects_m1._PINNED) == set(FOUR)

    def unreached(panel):
        pytest.fail("the read was reached past a set the subject refuses")

    with monkeypatch.context() as patch:
        patch.setattr(subjects_m1.funding_read, "read", unreached)
        with pytest.raises(SubjectError, match="is read by the pinned sha256 of its four files") as refusal:
            subjects_m1._build(ObservedReader(tmp_path), PANEL, None)
        assert all(f"{'/'.join(key)} is not of the pinned bytes" in str(refusal.value) for key in FOUR)

        patch.setattr(subjects_m1, "_PINNED", real | {FOUR[3]: "0" * 64})
        with pytest.raises(SubjectError, match=rf"{HOURLY}/cost10\.parquet is not of the pinned bytes") as refusal:
            subjects_m1._build(ObservedReader(tmp_path), PANEL, None)
        assert _named(str(refusal.value)) == [FOUR[3]]

    monkeypatch.setattr(subjects_m1, "_PINNED", real)
    assert subjects_m1._build(ObservedReader(tmp_path), PANEL, None) == funding_read.read(planted("lasting"))

    marks = pl.DataFrame(
        {"ts": [datetime(2026, 3, 31, tzinfo=UTC)], "contract": ["PF_AAAUSD"], "mark": [100.0]},
        schema={"ts": pl.Datetime("us", "UTC"), "contract": pl.String, "mark": pl.Float64},
    )
    marks.write_parquet(tmp_path / PANEL / "marks.parquet")
    reader = ObservedReader(tmp_path)
    reader.read_series(PANEL, "marks.parquet")
    monkeypatch.setattr(subjects_m1.funding_read, "read", unreached)
    with pytest.raises(SubjectError, match=rf"{PANEL}/marks\.parquet was read and is none of the four") as refusal:
        subjects_m1._build(reader, PANEL, None)
    assert _named(str(refusal.value)) == []


@pytest.mark.parametrize(
    ("spelling", "bare"),
    [(f"{PANEL}/", PANEL), (f"./{PANEL}", PANEL), (f"sub/{PANEL}", PANEL), ("", None), (".", None), ("..", None)],
)
def test_a_set_named_by_a_paths_spelling_is_refused(tmp_path, spelling, bare):
    root = tmp_path / "data"
    write_sets(root, planted("lasting"), panel_set=spelling or ".")
    reader = ObservedReader(root)
    reason = f"--dataset {spelling!r} is not the bare name of a set's directory under the data root"

    with pytest.raises(SubjectError, match=re.escape(reason)) as refusal:
        subjects_m1._build(reader, spelling, None)

    assert str(refusal.value).endswith(f": pass {bare}" if bare else ": pass the directory's name alone")
    with pytest.raises(RegistryError, match="accumulated nothing"):
        reader.block()


@pytest.mark.parametrize(
    ("name", "relpath", "absent"),
    [
        *(pytest.param("ohlc-test", relpath, False, id=f"{relpath}-no-parquet") for relpath in PANEL_FILES),
        pytest.param(HOURLY, "cost10.parquet", False, id="cost10.parquet-no-parquet"),
        pytest.param(HOURLY, "cost10.parquet", True, id="cost10.parquet-absent"),
    ],
)
def test_a_file_it_cannot_read_is_refused_by_its_name(tmp_path, name, relpath, absent):
    write_sets(tmp_path, planted("lasting"))
    if absent:
        (tmp_path / name / relpath).unlink()
    else:
        (tmp_path / name / relpath).write_bytes(b"not a parquet file")

    with pytest.raises(SubjectError, match=rf"^{name}/{re.escape(relpath)}: "):
        subjects_m1._build(ObservedReader(tmp_path), "ohlc-test", None)


def test_a_set_whose_file_lacks_a_column_is_refused_by_its_name(tmp_path):
    write_sets(tmp_path, planted("lasting"))
    path = tmp_path / "ohlc-test" / "funding.parquet"
    pl.read_parquet(path).rename({"funding_rate": "rate"}).write_parquet(path)
    reason = rf"^ohlc-test's three files and {HOURLY}/cost10\.parquet do not lay out as a panel: .*funding_rate"

    with pytest.raises(SubjectError, match=reason) as refusal:
        subjects_m1._build(ObservedReader(tmp_path), "ohlc-test", None)

    assert "\n" not in str(refusal.value)


def test_the_pinned_bytes_are_the_records():
    spec = (REPO / "docs/specs/00186-funding-read-design.md").read_text()
    lines = (REPO / "docs/reference/trial-registry.jsonl").read_text().splitlines()
    (record,) = [record for record in map(json.loads, lines) if record["trial_id"] == 69]
    files = record["datasets"][PANEL]["files"]

    assert sorted(subjects_m1._PINNED) == sorted(FOUR)
    for key, digest in subjects_m1._PINNED.items():
        assert re.fullmatch("[0-9a-f]{64}", digest) and digest in spec, key
    assert {relpath: subjects_m1._PINNED[PANEL, relpath] for relpath in PANEL_FILES} == {
        relpath: files[relpath] for relpath in PANEL_FILES
    }
    assert sorted(set(files) - set(PANEL_FILES)) == ["marks.parquet"]
    assert files["marks.parquet"] not in subjects_m1._PINNED.values()
    (own,) = re.findall(rf"`sha256sum` of `data/{HOURLY}/cost10\.parquet` printed `([0-9a-f]{{64}})`", spec)
    assert subjects_m1._PINNED[HOURLY, "cost10.parquet"] == own


def test_a_window_and_an_as_of_are_refused(tmp_path):
    write_sets(tmp_path, planted("lasting"))
    window = ("2024-01-01 00:00:00+00:00", "2024-02-01 00:00:00+00:00")
    rows = (
        (window, None, f"m1-funding-read over the window {window[0]} .. {window[1]}"),
        (None, "2026-04-01", "m1-funding-read over the full history"),
        (window, "2026-04-01", f"m1-funding-read over the window {window[0]} .. {window[1]}"),
    )
    for bounds, as_of, over in rows:
        reader = ObservedReader(tmp_path)

        with pytest.raises(SubjectError, match=re.escape(REFUSAL)) as refusal:
            subjects_m1._build(reader, "ohlc-test", bounds, as_of=as_of)

        assert str(refusal.value) == over + REFUSAL
        with pytest.raises(RegistryError, match="accumulated nothing"):
            reader.block()


def test_the_build_holds_the_real_panels_width(tmp_path):
    shape = (REAL_HOURS, 345)
    funding = np.random.default_rng(0).normal(0.0, 1e-5, shape)
    write_sets(tmp_path, price_free(funding, np.full(shape, 4.0), np.full(shape, 8.0), hour0=REAL_HOUR0))
    months = ["2023-11", "2023-12", *(f"{year}-{month:02d}" for year in (2024, 2025) for month in range(1, 13))]
    months += ["2026-01", "2026-02", "2026-03"]

    out = subjects_m1._build(ObservedReader(tmp_path), "ohlc-test", None)

    assert set(out) == funding_read.KEYS
    assert out["counts"]["lists"] == dict.fromkeys(months, 345)
    assert out["counts"]["cut"] == dict.fromkeys(months, 25)
