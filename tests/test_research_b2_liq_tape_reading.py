"""`zcrypto research eval` over B2's liquidations tape reading, `b2-liq-tape-reading`, a closed trial's subjects, retired
whole.

Its tests reach `cli/alpha/__init__.py`, `cli/data/__init__.py`, `cli/features/__init__.py`,
`cli/portfolio/crossfreq_system.py`, `cli/registry/__init__.py`, `cli/research/command.py` and
`docs/specs/00138-b2-three-overlays-design.md` through the research fixtures modules; each is named here so
`infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import math
from datetime import timedelta

import polars as pl
import pytest

from cli.__main__ import app
from cli.alpha.b2 import liquidation_hourly_totals
from cli.features.derivatives import funding_zscore
from cli.ohlc.dataset import write_parquet
from cli.registry.observed import ObservedReader
from cli.research import subject_core, subjects, subjects_b2
from tests.research_b2_fixtures import (
    _B2_ASSETS,
    _B2_NEVER_SPIKES,
    _B2_OVERLAY_SPEC,
    _B2_TAPE_HOURS,
    _B2_TAPE_SPEC_KEYS,
    _B2_TAPE_START,
    _b2_tape_dataset,
    _not_parquet,
    _recording,
)
from tests.research_fixtures import _anchor, runner

pytestmark = pytest.mark.retired


@pytest.mark.retired
def test_the_tape_reading_declares_the_hourly_and_quarter_hour_grids_its_keys_and_no_rule():
    reading = subjects.SUBJECTS["b2-liq-tape-reading"]
    assert (reading.intervals, reading.assets, reading.spec, reading.seeds) == ((60, 15), _B2_ASSETS, _B2_OVERLAY_SPEC, (42,))
    assert reading.build is subjects_b2._build_b2_liq_tape_reading and reading.metric_keys == _B2_TAPE_SPEC_KEYS
    assert (reading.verdict, reading.no_verdict, reading.incumbent, reading.family, reading.n_trials) == (None,) * 5


@pytest.mark.retired
def test_the_tape_forwards_read_from_the_close_its_hour_ends_on_and_merge_a_missing_quarter():
    hours = [_B2_TAPE_START + timedelta(hours=h) for h in range(30)]
    quarters = [_B2_TAPE_START + timedelta(minutes=15 * q) for q in range(120)]
    fine = [100.0 + q + (q % 3) for q in range(120)]
    # The quarter opening at 2h 30min is missing; the one opening at 10h 45min, hour 10's anchor, too.
    fine[10] = fine[43] = None
    hourly = [fine[4 * h + 3] for h in range(30)]
    out = subjects_b2._b2_tape_forwards(hours, dict.fromkeys(_B2_ASSETS, hourly), quarters, dict.fromkeys(_B2_ASSETS, fine))

    assert set(out) == {f"fwd_{kind}_{h}h" for kind in ("logret", "rv") for h in (1, 4, 24)}
    btc = {series: values["BTC"] for series, values in out.items()}
    # Hour 0 ends at 1h, the close of the quarter opening at 45 min: its 1-hour return runs to the close at 2h.
    assert btc["fwd_logret_1h"][0] == pytest.approx(math.log(fine[7] / fine[3]))
    assert btc["fwd_logret_4h"][0] == pytest.approx(math.log(fine[19] / fine[3]))
    assert btc["fwd_rv_1h"][0] == pytest.approx(math.sqrt(sum(math.log(fine[q + 1] / fine[q]) ** 2 for q in range(3, 7))))
    # Hour 1's path runs 2h .. 3h: the missing 2h 30min quarter merges its neighbours' returns into one.
    path = [fine[7], fine[8], fine[9], fine[11]]
    assert btc["fwd_rv_1h"][1] == pytest.approx(math.sqrt(sum(math.log(b / a) ** 2 for a, b in zip(path, path[1:]))))
    # Hour 10's anchor quarter is missing, and the last hours lack the closes their horizons end on.
    assert (btc["fwd_rv_1h"][10], btc["fwd_logret_1h"][29], btc["fwd_logret_24h"][6], btc["fwd_rv_24h"][6]) == (
        None,
        None,
        None,
        None,
    )
    assert btc["fwd_logret_24h"][5] == pytest.approx(math.log(fine[119] / fine[23]))


@pytest.mark.retired
def test_the_tape_reading_flags_an_hour_whose_z_score_exceeds_2_and_hands_its_forwards_to_the_contrast(tmp_path, monkeypatch):
    # Hours 850-859 are not asserted: each asset's 720-hour z-score is read at hours 719-849 alone, where the gap read as
    # covered would add hours 850-899.
    root = _b2_tape_dataset(tmp_path, gap=range(850, 860))
    contrasts = _recording(monkeypatch, "event_contrast", lambda arguments, result: result)

    metrics = subjects.SUBJECTS["b2-liq-tape-reading"].build(ObservedReader(root), "ohlc-test", None)

    reader = ObservedReader(root)
    hours, hourly = subject_core._capturing_union(reader, "ohlc-test", 60, None, None, False)
    quarters, quarterly = subject_core._capturing_union(reader, "ohlc-test", 15, None, None, False)
    covered = pl.read_parquet(root / "liquidations-frozen" / "covered-hours.parquet")["ts"].to_list()
    flags = {}
    for asset in _B2_ASSETS:
        rows = pl.read_parquet(root / "liquidations-frozen" / asset / "buckets.parquet")
        totals = liquidation_hourly_totals(
            rows["ts"].to_list(), rows["long_usd"].to_list(), rows["short_usd"].to_list(), hours, covered
        )
        flags[asset] = [None if z is None else z > 2.0 for z in funding_zscore(totals, window=720)]
    ((arguments, result),) = contrasts
    assert arguments == {
        "flags": flags,
        "forwards": subjects_b2._b2_tape_forwards(hours, hourly, quarters, quarterly),
        "mean_block": 24,
        "n_resamples": 2000,
        "seed": 42,
    }
    assert set(metrics) == _B2_TAPE_SPEC_KEYS and {key: metrics[key] for key in result} == result
    assert metrics["events_per_asset"] == {a: sum(flag is True for flag in flags[a]) for a in _B2_ASSETS}
    assert metrics["events_per_asset"][_B2_NEVER_SPIKES] == 0 < metrics["events_per_asset"]["BTC"]
    assert metrics["zscore_hours_per_asset"] == dict.fromkeys(_B2_ASSETS, 849 - 718)
    assert (metrics["threshold"], metrics["zscore_hours"], metrics["mean_block"], metrics["n_resamples"]) == (2.0, 720, 24, 2000)


@pytest.mark.retired
def test_the_tape_reading_refuses_a_bucket_file_it_cannot_read_naming_it(tmp_path, monkeypatch):
    root = _b2_tape_dataset(tmp_path)
    _not_parquet(root / "liquidations-frozen" / "SOL" / "buckets.parquet")
    _anchor(monkeypatch, root)

    result = runner.invoke(app, ["research", "eval", "--subject", "b2-liq-tape-reading", "--dataset", "ohlc-test"])

    assert result.exit_code == 1 and isinstance(result.exception, SystemExit), result.output
    assert "liquidations-frozen/SOL/buckets.parquet: " in result.output and "File out of specification" in result.output


@pytest.mark.retired
def test_the_tape_reading_refuses_a_dataset_its_tapes_asserted_hours_miss(tmp_path):
    root = _b2_tape_dataset(tmp_path)
    covered = root / "liquidations-frozen" / "covered-hours.parquet"
    moved = [t + timedelta(days=400) for t in pl.read_parquet(covered)["ts"].to_list()]
    write_parquet(pl.DataFrame({"ts": moved}, schema={"ts": pl.Datetime("us", "UTC")}), covered)

    with pytest.raises(subjects.SubjectError) as refused:
        subjects.SUBJECTS["b2-liq-tape-reading"].build(ObservedReader(root), "ohlc-test", None)

    assert str(refused.value) == (
        "b2-liq-tape-reading over the full history: no coin holds an hour with both the 720-hour z-score and the 24-hour "
        f"forward log return; the tape asserts the hours {moved[0]} .. {moved[-1]}"
    )


@pytest.mark.retired
def test_the_tape_reading_refuses_z_scored_hours_none_of_which_holds_a_24_hour_forward(tmp_path):
    # Hours 0-156 are not asserted: the first z-scored hour is 876, one past 875, the last whose 24-hour forward bar the
    # 900-hour union holds.
    root = _b2_tape_dataset(tmp_path, gap=range(157))

    with pytest.raises(subjects.SubjectError) as refused:
        subjects.SUBJECTS["b2-liq-tape-reading"].build(ObservedReader(root), "ohlc-test", None)

    first, last = _B2_TAPE_START + timedelta(hours=157), _B2_TAPE_START + timedelta(hours=_B2_TAPE_HOURS - 1)
    assert str(refused.value) == (
        "b2-liq-tape-reading over the full history: no coin holds an hour with both the 720-hour z-score and the 24-hour "
        f"forward log return; the tape asserts the hours {first} .. {last}"
    )


@pytest.mark.retired
def test_the_tape_reading_refuses_744_hourly_bars_and_reads_745_with_no_event(tmp_path):
    reading = subjects.SUBJECTS["b2-liq-tape-reading"]
    with pytest.raises(subjects.SubjectError) as refused:
        reading.build(ObservedReader(_b2_tape_dataset(tmp_path / "744", hours=744)), "ohlc-test", None)
    assert str(refused.value) == (
        "b2-liq-tape-reading over the full history: it holds 744 hourly bars, and the 720-hour z-score and the 24-hour "
        "forward read need 745"
    )

    # Hours 719 and 720 hold a z-score and a 24-hour forward; the fixture's spikes start at hour 760.
    metrics = reading.build(ObservedReader(_b2_tape_dataset(tmp_path / "745", hours=745)), "ohlc-test", None)
    assert metrics["zscore_hours_per_asset"] == dict.fromkeys(_B2_ASSETS, 745 - 719)
    assert metrics["events_per_asset"] == dict.fromkeys(_B2_ASSETS, 0)
