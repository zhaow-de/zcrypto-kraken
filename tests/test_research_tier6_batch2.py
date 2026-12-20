"""The `tier6-<id>` subjects of `cli/research/subjects_tier6_batch2.py`, each built as `_subject(r, (grid(r)[0],))` on a
synthetic set, from the control's grid and never from `MATCHED`, so record 35, which has no entry there, is built too:
their columns' costs, the keys they return, the price files, window and as-of they refuse, the one combination a tied
entry builds, their metrics' leaves, their two columns, and their builds under the cost poison."""

from __future__ import annotations

import math
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path

import polars as pl
import pytest

from cli.ohlc.dataset import to_frame, write_parquet
from cli.portfolio import a_family_books
from cli.portfolio.crossfreq_system import CrossfreqSystemConfig
from cli.portfolio.record44_legs import REGISTRY_PATH
from cli.registry import TrialRegistry
from cli.registry.observed import ObservedReader
from cli.registry.record import validate_metrics
from cli.research import subjects_tier6_batch2
from cli.research import tier6_batch2_control as control
from cli.research.subject_core import SubjectError
from cli.research.subjects_tier6 import Column
from cli.research.subjects_tier6_batch2 import _SPEC, _subject, columns
from tests.test_research_cost_keywords import _poison
from tests.test_research_subjects_contract import _MovedCrossfreqDefaults

REGISTERED = {r.trial_id: r for r in TrialRegistry(REGISTRY_PATH).records}
_TEN = ("ADA", "AVAX", "BTC", "DOGE", "DOT", "ETH", "LINK", "LTC", "SOL", "XRP")
# The spec's two column costs, written here as literals so a module that computed them another way fails.
_MAKER, _TAKER = 0.0031999999999999997, 0.0045000000000000005
# One record of each group, in group order.
_ONE_OF_EACH_GROUP = (17, 25, 35, 36, 40)

# The real daily set's first stamp, so group B's 2014 slice holds gated-B1 bars after its 200-bar gate opens at bar 199.
_DAILY_START = datetime(2013, 9, 10, tzinfo=UTC)
_H4_START = datetime(2019, 6, 1, tzinfo=UTC)
_BARS = {1440: 600, 240: 1700}


def _ids(record_id: int) -> str:
    return f"tier6-{record_id}"


def _interval(record_id: int) -> int:
    return control.INTERVAL_OF[control.GROUP_OF[record_id]]


def _write(root: Path, interval: int) -> None:
    """A seeded walk of each asset's closes at `interval`, a bear run over bars 300 to 379: noisy enough that groups A's
    and B's DSR stays short of 1, so a DSR that read the net would part the two columns, and with shorts for the carry."""
    rng = random.Random(2 + interval)
    start, scale = (_DAILY_START if interval == 1440 else _H4_START), interval / 1440
    for i, asset in enumerate(_TEN):
        price, rows = 10.0 * (i + 1), []
        for k in range(_BARS[interval]):
            stamp = int((start + timedelta(minutes=interval * k)).timestamp())
            rows.append([stamp, f"{price}", f"{price * 1.01}", f"{price * 0.99}", f"{price}", f"{price}", "10", 3])
            drift = -0.0045 if 300 <= k < 380 else 0.0015
            price *= math.exp(rng.gauss(drift * scale, 0.04 * math.sqrt(scale)))
        write_parquet(to_frame(rows), root / "ohlc-test" / asset / "EUR" / f"{interval}.parquet")


@pytest.fixture(scope="module")
def sets(tmp_path_factory) -> Path:
    """Both intervals' sets, written once for the cases that only read them."""
    root = tmp_path_factory.mktemp("tier6-batch2") / "data"
    for interval in _BARS:
        _write(root, interval)
    return root


def _bench_4h_stand_in(h4_prices: dict[str, list[float | None]], *, cost_per_side: float) -> list[float]:
    """Group D's 4h benchmark, whose real build is most of a 4h record's seconds, stood in by a fifth of the equal-weight
    basket less a drag that moves with the cost."""
    return [
        0.2 * sum(h4_prices[a][k + 1] / h4_prices[a][k] - 1 for a in _TEN) / len(_TEN) - 0.01 * cost_per_side
        for k in range(len(h4_prices["BTC"]) - 1)
    ]


def _built(root: Path, record_id: int, monkeypatch=None) -> dict:
    """The record's subject at its grid's first combination, built on `root`; with `monkeypatch`, group D's 4h benchmark
    stood in."""
    if monkeypatch is not None:
        monkeypatch.setattr(a_family_books, "benchmark_4h_net_of_cost", _bench_4h_stand_in)
    return _subject(record_id, (control.grid(record_id)[0],)).build(ObservedReader(root), "ohlc-test", None)


def test_the_columns_cost_what_item_11_prints(monkeypatch):
    expected = (Column("maker", {"cost_per_side": _MAKER}), Column("taker", {"cost_per_side": _TAKER}))

    assert {record_id: columns(record_id) for record_id in control.RECORDS} == dict.fromkeys(control.RECORDS, expected)

    # The class's own defaults, moved as the contract moves them: a cost computed from a fresh config would follow them.
    monkeypatch.setattr(CrossfreqSystemConfig.__init__, "__defaults__", _MovedCrossfreqDefaults.__init__.__defaults__)

    assert {record_id: columns(record_id) for record_id in control.RECORDS} == dict.fromkeys(control.RECORDS, expected)


def _declared_keys(record_id: int, combinations: tuple[tuple[int, ...], ...]) -> set[str]:
    stored = {f"{name}_{key}" for name in ("maker", "taker") for key in control.stored_keys(record_id)}
    gaps = control.record_gaps(record_id)
    return stored | {f"combination_{j}_{gap.keyword}" for j in range(1, len(combinations) + 1) for gap in gaps}


@pytest.mark.parametrize("record_id", control.RECORDS, ids=_ids)
def test_each_subject_evaluates_and_returns_its_declared_keys(sets, monkeypatch, record_id):
    first = control.grid(record_id)[0]
    subject = _subject(record_id, (first,))

    metrics = _built(sets, record_id, monkeypatch)

    assert set(metrics) == subject.metric_keys == _declared_keys(record_id, (first,))
    gaps = control.record_gaps(record_id)
    assert {key: value for key, value in metrics.items() if key.startswith("combination_")} == {
        f"combination_1_{gap.keyword}": candidate for gap, candidate in zip(gaps, first, strict=True)
    }
    assert (subject.name, subject.intervals, subject.assets) == (f"tier6-{record_id}", (_interval(record_id),), _TEN)
    assert subject.spec == _SPEC == "docs/specs/00183-tier6-second-batch-design.md"
    assert subject.seeds == tuple(REGISTERED[record_id].seeds) == ((42, 7, 1234) if 36 <= record_id <= 39 else (42,))
    assert (subject.verdict, subject.no_verdict, subject.incumbent, subject.family, subject.n_trials) == (None,) * 5


class _UnionRead(Exception):
    pass


@pytest.mark.parametrize(
    ("stamp", "outcome"),
    [
        pytest.param("2026-04-01 00:00:00+00:00", "refused", id="refused"),
        pytest.param("2026-03-31 23:59:59+00:00", "read", id="read"),
    ],
)
@pytest.mark.parametrize("record_id", _ONE_OF_EACH_GROUP, ids=_ids)
def test_a_price_bar_from_the_first_of_april_is_refused_naming_its_file(tmp_path, monkeypatch, record_id, stamp, outcome):
    interval = _interval(record_id)
    root = tmp_path / "data"
    _write(root, interval)
    relpath = f"XRP/EUR/{interval}.parquet"
    frame = pl.read_parquet(root / "ohlc-test" / relpath)
    stamps = frame["ts"].to_list()
    stamps[-1] = datetime.fromisoformat(stamp)
    frame.with_columns(ts=pl.Series(stamps, dtype=frame.schema["ts"])).write_parquet(root / "ohlc-test" / relpath)

    def union_read(*args):
        raise _UnionRead

    # The union read is the build's next step after the check: reaching it is the bar let through.
    monkeypatch.setattr(subjects_tier6_batch2, "_capturing_union", union_read)
    subject = _subject(record_id, (control.grid(record_id)[0],))

    if outcome == "read":
        with pytest.raises(_UnionRead):
            subject.build(ObservedReader(root), "ohlc-test", None)
        return
    with pytest.raises(SubjectError) as refused:
        subject.build(ObservedReader(root), "ohlc-test", None)
    assert str(refused.value) == (
        f"tier6-{record_id} over the full history: ohlc-test/{relpath} holds a bar at 2026-04-01 00:00:00+00:00, on or after "
        "2026-04-01 00:00 UTC, past every registered record's returns"
    )


@pytest.mark.parametrize("record_id", _ONE_OF_EACH_GROUP, ids=_ids)
def test_a_zero_close_and_a_window_are_refused_before_a_division(tmp_path, record_id):
    interval = _interval(record_id)
    root = tmp_path / "data"
    _write(root, interval)
    subject = _subject(record_id, (control.grid(record_id)[0],))
    path = root / "ohlc-test" / f"ETH/EUR/{interval}.parquet"
    stamps = pl.read_parquet(path)["ts"].to_list()
    # The set's last 500 daily or 1500 4h bars, long enough to evaluate: the refusal is the build's own, not a short set's.
    window = (str(stamps[-500 if interval == 1440 else -1500]), str(stamps[-1]))

    with pytest.raises(SubjectError) as refused:
        subject.build(ObservedReader(root), "ohlc-test", window)
    assert str(refused.value) == (
        f"tier6-{record_id} over the window {window[0]} .. {window[1]}: it reads each record's full history; drop --window"
    )

    with pytest.raises(SubjectError) as refused:
        subject.build(ObservedReader(root), "ohlc-test", None, as_of="2026-03-31")
    assert str(refused.value) == f"tier6-{record_id} over the full history: it reads each record's full history; drop --as-of"

    frame = pl.read_parquet(path)
    closes = frame["close"].to_list()
    closes[len(closes) // 2] = 0.0
    frame.with_columns(close=pl.Series(closes, dtype=frame.schema["close"])).write_parquet(path)

    with pytest.raises(SubjectError) as refused:
        subject.build(ObservedReader(root), "ohlc-test", None)
    assert str(refused.value) == (
        f"tier6-{record_id} over the full history: ohlc-test/ETH/EUR/{interval}.parquet: a close that is not a finite "
        f"positive number at {stamps[len(stamps) // 2]}"
    )


def test_a_tied_entry_builds_its_first_combination_and_names_every_one(sets, monkeypatch):
    first, second = control.grid(37)[:2]
    inputs_at, built = [], []

    def inputs(record_id, ts, prices, *, cost_per_side):
        inputs_at.append((record_id, cost_per_side))
        return cost_per_side

    def figures(record_id, inputs, combination):
        built.append((record_id, inputs, combination))
        return dict.fromkeys(control.stored_keys(record_id), inputs)

    monkeypatch.setattr(subjects_tier6_batch2, "record_inputs", inputs)
    monkeypatch.setattr(subjects_tier6_batch2, "record_figures", figures)
    subject = _subject(37, (first, second))

    metrics = subject.build(ObservedReader(sets), "ohlc-test", None)

    assert built, "the record_figures stand-in recorded no call"
    assert inputs_at == [(37, _MAKER), (37, _TAKER)]
    assert built == [(37, _MAKER, first), (37, _TAKER, first)]
    assert set(metrics) == subject.metric_keys == _declared_keys(37, (first, second))
    gaps = control.record_gaps(37)
    assert {key: value for key, value in metrics.items() if key.startswith("combination_")} == {
        f"combination_{j}_{gap.keyword}": candidate
        for j, combination in ((1, first), (2, second))
        for gap, candidate in zip(gaps, combination, strict=True)
    }
    # Each column's figures are its own inputs' and sit under its own prefix.
    assert {key: metrics[key] for key in subject.metric_keys if not key.startswith("combination_")} == {
        f"{name}_{key}": cost for name, cost in (("maker", _MAKER), ("taker", _TAKER)) for key in control.stored_keys(37)
    }


@pytest.mark.parametrize("record_id", control.RECORDS, ids=_ids)
def test_each_subjects_metrics_pass_the_registrys_leaf_check(sets, monkeypatch, record_id):
    metrics = _built(sets, record_id, monkeypatch)

    validate_metrics(metrics, f"tier6-{record_id}")
    assert all(type(value) in (int, float) for value in metrics.values())


@pytest.mark.parametrize("record_id", control.RECORDS, ids=_ids)
def test_the_maker_and_taker_columns_differ_and_the_dsr_of_17_to_32_does_not(sets, monkeypatch, record_id):
    metrics = _built(sets, record_id, monkeypatch)

    maker, taker = ({k.removeprefix(c): v for k, v in metrics.items() if k.startswith(c)} for c in ("maker_", "taker_"))
    assert set(maker) == set(taker) == set(control.stored_keys(record_id))
    assert maker != taker
    if record_id <= 32:
        # Records 17-32's DSR reads the zero-fee book; short of 1 here, so a DSR that read the net would differ.
        assert 0 < maker["dsr"] < 1
        assert maker["dsr"] == taker["dsr"]


def _every_candidate(record_id: int) -> list[tuple[int, ...]]:
    """The grid's first combination, then for each gap whose candidate 2 no pick holds yet the grid's last combination
    that holds it: an input only one candidate reads, as group E's offsets' nets are read under `offset_mean` alone, is
    built by one of them."""
    combinations = control.grid(record_id)
    picks = [combinations[0]]
    for i in range(len(control.record_gaps(record_id))):
        if not any(pick[i] == 2 for pick in picks):
            picks.append(next(c for c in reversed(combinations) if c[i] == 2))
    return picks


@pytest.mark.parametrize("record_id", control.RECORDS, ids=_ids)
def test_each_subject_holds_under_the_cost_poison(sets, monkeypatch, record_id):
    subjects = [_subject(record_id, (combination,)) for combination in _every_candidate(record_id)]
    first = [subject.build(ObservedReader(sets), "ohlc-test", None) for subject in subjects]
    # Its columns, fixed to what they were, as the cost-keyword file's poison case fixes a registered subject's.
    fixed = subjects_tier6_batch2.columns(record_id)
    monkeypatch.setattr(subjects_tier6_batch2, "columns", lambda record_id: fixed)

    _poison(monkeypatch)

    assert [subject.build(ObservedReader(sets), "ohlc-test", None) for subject in subjects] == first
