"""CLI tests for the `zcrypto engine` sub-app (spec 00041 SS The CLI): CliRunner over the
subcommands against tmp dirs and stubbed seeder, cycle, builder and node -- no network, no dataset outside
tmp, no live node."""

import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import types
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import polars as pl
import pytest
import typer.main
from typer.testing import CliRunner

import cli.engine.command as command
from cli.__main__ import app
from cli.config import AppConfig, ConfigError, DataConfig, EngineConfig, FetchConfig
from cli.data.rolling import ROLLING_SET, read_rolling
from cli.engine import concordance
from cli.engine.cycle import CycleResult
from cli.engine.errors import EngineError
from cli.engine.execgate import GateLevel, GateVerdict
from cli.engine.execledger import append_plan_entry, write_exec_record
from cli.engine.journal import CycleRecord, SnapshotEntry, snapshot_content_hash, to_json, validate_record
from cli.engine.store import BASKET, GRID_INTERVALS, PAIR_KEYS, SeedEntry, SeedReport, _frame_differences, _store_path
from cli.engine.tracking import read_opening_holdings
from cli.engine.venue import VenueStatus
from cli.ohlc.dataset import FRAME_SCHEMA, read_parquet, write_parquet
from tests.rolling_fixtures import HOLE, line_bytes, write_chain

runner = CliRunner()

REPO = Path(__file__).resolve().parents[1]
UTC = timezone.utc
CYCLE_TS = datetime(2026, 7, 10, 8, 0, tzinfo=UTC)
PAIRS = ("BTC", "ETH")
TARGETS = {"BTC": 0.2, "ETH": 0.05}
_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def _output(result) -> str:
    # result.output carries stdout + stderr on this click version; strip rich's ANSI styling.
    return _ANSI_RE.sub("", result.output)


def _patch_config(monkeypatch, tmp_path: Path, *, data_dir: Path | None = None) -> EngineConfig:
    """Point load_config (as cli.engine.command sees it) at tmp-dir engine paths; `data_dir` stays unset unless a
    case reads it."""
    cfg = AppConfig(
        data_dir=data_dir,
        nfs_mount_dir=Path("/mnt/zhao-crypto"),
        fetch=FetchConfig(),
        engine=EngineConfig(store_dir=tmp_path / "store", journal_dir=tmp_path / "journal"),
        data=DataConfig(),
    )
    monkeypatch.setattr(command, "load_config", lambda: cfg)
    return cfg.engine


def _success_result(cycle_ts: datetime, journal_dir: Path) -> CycleResult:
    return CycleResult(
        status="success",
        cycle_ts=cycle_ts,
        record_path=journal_dir / f"{cycle_ts:%Y-%m-%d}" / f"cycle-{cycle_ts:%H}.json",
        sidecar_path=None,
        targets={"BTC": 0.2, "ETH": 0.0},
        orders=[{"asset": "BTC", "side": "buy", "quantity": 0.001, "notional_eur": 200.0, "price": 200000.0}],
        reason=None,
        offending_pairs=None,
        sleeve_gross={"B": 0.0, "A1": 0.0, "A2": 0.32},
    )


# --- journal fixtures (real, replayable records -- the shapes run_cycle writes) --------------------


def _series(cycle_ts: datetime, interval: int, base: float) -> tuple[list[datetime], list[float]]:
    if interval == 240:
        last, step, n = cycle_ts - timedelta(hours=4), timedelta(hours=4), 6
    else:
        last, step, n = cycle_ts.replace(hour=0) - timedelta(days=1), timedelta(days=1), 4
    ts = [last - (n - 1 - i) * step for i in range(n)]
    return ts, [base + i for i in range(n)]


def _snapshot_frame(ts: list[datetime], closes: list[float]) -> pl.DataFrame:
    return pl.DataFrame({"ts": ts, "close": closes}, schema={"ts": pl.Datetime("us", "UTC"), "close": pl.Float64})


def _write_success_record(journal_dir: Path, cycle_ts: datetime, targets: dict[str, float] = TARGETS) -> Path:
    rel_dir = Path(f"{cycle_ts:%Y-%m-%d}") / "snapshots" / f"cycle-{cycle_ts:%H}"
    entries = []
    for interval in (1440, 240):
        for i, pair in enumerate(PAIRS):
            ts, closes = _series(cycle_ts, interval, 100.0 * (i + 1))
            rel_path = rel_dir / f"{pair}-{interval}.parquet"
            write_parquet(_snapshot_frame(ts, closes), journal_dir / rel_path)
            entries.append(
                SnapshotEntry(
                    pair=pair,
                    grid=str(interval),
                    n_bars=len(ts),
                    first_ts=ts[0],
                    last_ts=ts[-1],
                    content_hash=snapshot_content_hash(ts, closes),
                    path=rel_path.as_posix(),
                )
            )
    record = CycleRecord(
        schema_version=1,
        cycle_ts=cycle_ts,
        snapshots=tuple(entries),
        final_targets=dict(targets),
        started_at=cycle_ts + timedelta(seconds=95),
        completed_at=cycle_ts + timedelta(minutes=3),
        code_version="test",
        builder_path="fast",
    )
    validate_record(record)
    path = journal_dir / f"{cycle_ts:%Y-%m-%d}" / f"cycle-{cycle_ts:%H}.json"
    path.write_text(to_json(record) + "\n")
    return path


def _write_sidecar(journal_dir: Path, cycle_ts: datetime, *, reason: str = "stale_pair", offending=("DOGE",)) -> Path:
    day_dir = journal_dir / f"{cycle_ts:%Y-%m-%d}"
    day_dir.mkdir(parents=True, exist_ok=True)
    path = day_dir / f"failed-cycle-{cycle_ts:%H}.json"
    payload = {
        "cycle_ts": cycle_ts.isoformat(),
        "attempted_at": (cycle_ts + timedelta(seconds=95)).isoformat(),
        "completed_at": (cycle_ts + timedelta(minutes=2)).isoformat(),
        "reason": reason,
        "offending_pairs": list(offending),
    }
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return path


def _refusing_verdict() -> GateVerdict:
    return GateVerdict(
        level=GateLevel.NONE,
        reasons=("arm_file_absent", "restart_hold"),
        inputs={"armed_in_config": False, "venue_status": "online"},
    )


def _fake_builder(targets: dict[str, float]):
    def builder(daily_prices, daily_ts, h4_prices, h4_ts, *, config=None):
        n_periods = len(h4_ts) - 1
        final = {a: [0.0] * n_periods + [targets[a]] for a in h4_prices}
        return types.SimpleNamespace(final_targets=final, n_periods=n_periods)

    return builder


# --- seed ------------------------------------------------------------------------------------------


_HEAD = date(2026, 10, 3)


def _rolling_data_dir(tmp_path: Path, **chain) -> Path:
    data_dir = tmp_path / "data"
    write_chain(data_dir / ROLLING_SET, pairs=BASKET, **chain)
    return data_dir


def _store_all_but(store_dir: Path, absent: set[tuple[str, int]]) -> None:
    for symbol in PAIR_KEYS:
        for interval in GRID_INTERVALS:
            if (symbol, interval) not in absent:
                path = _store_path(store_dir, symbol, interval)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()


def _record_seed_store(monkeypatch, report: SeedReport = SeedReport(entries=())) -> list:
    """`seed_store` stubbed to record the store dir, the canonical dir and every frame under the canonical dir, read
    during the call: the seed removes its scratch once the call returns."""
    handed = []

    def record(store_dir, canonical_dir, *, canonical_name):
        files = sorted(path for path in canonical_dir.rglob("*") if path.is_file())
        frames = {path.relative_to(canonical_dir).as_posix(): read_parquet(path) for path in files}
        handed.append((store_dir, canonical_dir, frames))
        return report

    monkeypatch.setattr(command, "seed_store", record)
    return handed


def _head_sha256(data_dir: Path) -> str:
    return hashlib.sha256((data_dir / ROLLING_SET / "index/2026/10/03.json").read_bytes()).hexdigest()


def test_seed_copies_absent_series_from_the_rolling_set_at_its_head(tmp_path, monkeypatch):
    data_dir = _rolling_data_dir(tmp_path)
    engine_cfg = _patch_config(monkeypatch, tmp_path, data_dir=data_dir)
    absent = {("ADA/EUR", 1440), ("SOL/BTC", 240)}
    _store_all_but(engine_cfg.store_dir, absent)
    handed = _record_seed_store(monkeypatch)

    result = runner.invoke(app, ["engine", "seed"])

    assert result.exit_code == 0, _output(result)
    [(store_dir, canonical_dir, frames)] = handed
    assert store_dir == engine_cfg.store_dir
    assert sorted(frames) == ["ADA/EUR/1440.parquet", "SOL/BTC/240.parquet"]
    for pair, interval in absent:
        frame = frames[f"{pair}/{interval}.parquet"]
        assert frame.equals(read_rolling(data_dir / ROLLING_SET, pair, interval, _HEAD).frame)
        assert frame.schema == FRAME_SCHEMA
        assert _frame_differences(frame, interval) == []
    assert not canonical_dir.exists()
    assert f"canonical ohlc-rolling as of 2026-10-03 ({_head_sha256(data_dir)[:12]}) + REST gap-fill" in _output(result)


def test_seed_refuses_a_hole_and_copies_across_it_with_accept_holes(tmp_path, monkeypatch):
    data_dir = _rolling_data_dir(tmp_path, holes={date(2026, 10, 2): {"ADA/EUR"}})
    engine_cfg = _patch_config(monkeypatch, tmp_path, data_dir=data_dir)
    _store_all_but(engine_cfg.store_dir, {("ADA/EUR", 1440), ("ADA/EUR", 240)})
    handed = _record_seed_store(monkeypatch)

    refused = runner.invoke(app, ["engine", "seed"])

    assert refused.exit_code == 1
    assert isinstance(refused.exception, SystemExit)
    out = _output(refused)
    assert "engine seed: no canonical dataset to seed 2 absent series (ADA/EUR@1440, ADA/EUR@240) from -- ohlc-rolling: " in out
    assert (
        f"ADA/EUR has a hole on 2026-10-02 ({HOLE}) inside the window read (--accept-holes copies the series without that "
        "day, which the REST gap-fill then fills when it lies inside the REST window; a day older than the window stays "
        "missing from the store)"
    ) in out
    assert handed == []

    accepted = runner.invoke(app, ["engine", "seed", "--accept-holes"])

    assert accepted.exit_code == 0, _output(accepted)
    [(_, _, frames)] = handed
    days = frames["ADA/EUR/1440.parquet"]["ts"].dt.date().to_list()
    assert days == [date(2026, 9, 30), date(2026, 10, 1), date(2026, 10, 3)]
    assert date(2026, 10, 2) not in frames["ADA/EUR/240.parquet"]["ts"].dt.date().to_list()
    assert [line for line in _output(accepted).splitlines() if line.startswith("hole: ")] == ["hole: ADA/EUR 2026-10-02"]


def test_seed_names_an_accepted_hole_when_a_later_pair_aborts_it_after_the_copy_landed(tmp_path, monkeypatch):
    data_dir = _rolling_data_dir(tmp_path, holes={date(2026, 10, 2): {"ADA/EUR"}})
    engine_cfg = _patch_config(monkeypatch, tmp_path, data_dir=data_dir)
    _store_all_but(engine_cfg.store_dir, {("ADA/EUR", 1440), ("SOL/BTC", 240)})

    def copy_one_then_refuse(store_dir, canonical_dir, *, canonical_name):
        copied = _store_path(store_dir, "ADA/EUR", 1440)
        copied.write_bytes(_store_path(canonical_dir, "ADA/EUR", 1440).read_bytes())
        raise EngineError("seed_store: SOL/BTC@240 refused")

    monkeypatch.setattr(command, "seed_store", copy_one_then_refuse)

    result = runner.invoke(app, ["engine", "seed", "--accept-holes"])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    out = _output(result)
    assert "seed_store: SOL/BTC@240 refused" in out
    assert [line for line in out.splitlines() if line.startswith("hole: ")] == ["hole: ADA/EUR 2026-10-02"]


def test_seed_prints_per_pair_overlap_summary(tmp_path, monkeypatch):
    data_dir = _rolling_data_dir(tmp_path)
    engine_cfg = _patch_config(monkeypatch, tmp_path, data_dir=data_dir)
    report = SeedReport(
        entries=(
            SeedEntry(pair="BTC", interval=1440, overlap_bars=98, appended=12, replaced_tail_rows=0),
            SeedEntry(pair="BTC", interval=240, overlap_bars=621, appended=77, replaced_tail_rows=3),
        )
    )
    handed = _record_seed_store(monkeypatch, report)

    result = runner.invoke(app, ["engine", "seed"])

    assert result.exit_code == 0, _output(result)
    [(store_dir, _, frames)] = handed
    assert store_dir == engine_cfg.store_dir
    assert len(frames) == len(PAIR_KEYS) * len(GRID_INTERVALS)  # the store dir does not exist, so every file is absent
    assert command.CANONICAL_DIR == Path("data/ohlc-full")
    # Whole lines: the summary's date and hex carry digits a bare substring check would match.
    lines = _output(result).splitlines()
    assert (
        f"seeded {engine_cfg.store_dir}: canonical ohlc-rolling as of 2026-10-03 ({_head_sha256(data_dir)[:12]}) + REST "
        "gap-fill; seam QA per pair x grid:"
    ) in lines
    assert "pair    grid overlap_bars  appended  replaced" in lines
    assert "BTC     1440           98        12         0" in lines  # per-pair x grid overlap_bars -- the seam-QA evidence
    assert "BTC      240          621        77         3" in lines
    assert "2 series passed seam QA; appended 89 bar(s), replaced 3 divergent tail row(s)" in lines


def test_seed_engine_error_is_a_clean_exit_1(tmp_path, monkeypatch):
    _patch_config(monkeypatch, tmp_path, data_dir=_rolling_data_dir(tmp_path))

    def boom(store_dir, canonical_dir, *, canonical_name):
        raise EngineError("window shortfall for BTC/EUR@240 -- run `zcrypto data fetch`")

    monkeypatch.setattr(command, "seed_store", boom)

    result = runner.invoke(app, ["engine", "seed"])

    assert result.exit_code == 1
    assert "window shortfall for BTC/EUR@240 -- run `zcrypto data fetch`" in _output(result)
    assert isinstance(result.exception, SystemExit)  # clean typer.Exit, not an EngineError traceback


@pytest.mark.parametrize("broken", ["absent", "a broken link"])
def test_seed_refuses_naming_the_rolling_set_when_it_cannot_be_read(tmp_path, monkeypatch, broken):
    """With a store file absent, a rolling set that is absent or does not chain aborts the command before any store
    file is touched, the set named after the seed's own words: an absent set with its directory and the fetch that
    brings it, a broken one with the reader's message."""
    data_dir = tmp_path / "data"
    if broken == "absent":
        expected = f", which is absent: no directory {data_dir / ROLLING_SET}; zcrypto data fetch mirrors the hub's datasets"
    else:
        edited = data_dir / ROLLING_SET / write_chain(data_dir / ROLLING_SET, pairs=BASKET)[2]
        line = json.loads(edited.read_bytes())
        line["files"][min(line["files"])] = "0" * 64
        edited.write_bytes(line_bytes(line))
        expected = ": index/2026/10/03.json: its prev is not the sha256 of index/2026/10/02.json"
    _patch_config(monkeypatch, tmp_path, data_dir=data_dir)
    handed = _record_seed_store(monkeypatch)

    result = runner.invoke(app, ["engine", "seed"])

    assert result.exit_code == 1
    out = _output(result)
    assert (
        "engine seed: no canonical dataset to seed 24 absent series (ADA/EUR@1440, ADA/EUR@240, AVAX/EUR@1440, ...) from "
        f"-- ohlc-rolling{expected}"
    ) in out
    assert isinstance(result.exception, SystemExit)
    assert handed == []


def test_seed_names_the_rolling_set_when_the_store_refuses_its_frame(tmp_path, monkeypatch):
    data_dir = _rolling_data_dir(tmp_path, bar=lambda pair, day: {"close": -1.0})
    _patch_config(monkeypatch, tmp_path, data_dir=data_dir)
    real = command.seed_store
    monkeypatch.setattr(command, "seed_store", lambda *args, **kwargs: real(*args, **kwargs, fetch_fn=lambda key, grid: []))

    result = runner.invoke(app, ["engine", "seed"])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    out = _output(result)
    assert (
        f"seed_store: ohlc-rolling as of 2026-10-03 ({_head_sha256(data_dir)[:12]}) is not the frame the store readers "
        "join for ADA/EUR@1440 -- close[0] at "
    ) in out
    assert "engine-seed-" not in out


def test_seed_refuses_without_a_configured_data_dir(tmp_path, monkeypatch):
    """No `data_dir` in the config is the same refusal: the seed cannot find the rolling set without a data root."""
    _patch_config(monkeypatch, tmp_path)
    handed = _record_seed_store(monkeypatch)

    result = runner.invoke(app, ["engine", "seed"])

    assert result.exit_code == 1
    out = _output(result)
    assert "engine seed: no canonical dataset to seed 24 absent series (ADA/EUR@1440, ADA/EUR@240, AVAX/EUR@1440, ...) from" in out
    assert "no data_dir configured" in out
    assert "--data-dir" not in out
    assert handed == []


@pytest.mark.skipif(os.geteuid() == 0, reason="root bypasses directory permissions")
def test_seed_refuses_a_rolling_index_it_cannot_list_in_one_line(tmp_path, monkeypatch):
    data_dir = _rolling_data_dir(tmp_path)
    _patch_config(monkeypatch, tmp_path, data_dir=data_dir)
    handed = _record_seed_store(monkeypatch)
    month = data_dir / ROLLING_SET / "index/2026/10"
    os.chmod(month, 0o000)
    try:
        result = runner.invoke(app, ["engine", "seed"])
    finally:
        os.chmod(month, 0o755)

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert f"from -- ohlc-rolling: [Errno 13] Permission denied: '{month}'" in _output(result)
    assert handed == []


def test_seed_reads_no_canonical_when_every_store_file_is_present(tmp_path, monkeypatch):
    """`seed_store` opens the canonical for an absent file alone, so the seed reads the rolling set for an absent file
    alone: a set that cannot be read blocks no repair over a complete store, and the summary says none was read."""
    engine_cfg = _patch_config(monkeypatch, tmp_path)
    _store_all_but(engine_cfg.store_dir, set())
    handed = _record_seed_store(monkeypatch)

    def refuse(*args, **kwargs):
        raise AssertionError("the rolling set must not be read when no store file is absent")

    monkeypatch.setattr("cli.data.rolling.head", refuse)
    monkeypatch.setattr("cli.data.rolling.read_rolling", refuse)

    result = runner.invoke(app, ["engine", "seed"])

    assert result.exit_code == 0, _output(result)
    [(store_dir, _, frames)] = handed
    assert store_dir == engine_cfg.store_dir
    assert frames == {}
    assert "no store file absent, canonical not read" in _output(result)


def test_soak_check_reads_the_unstamped_set_by_default():
    """The option's default is bound to the constant the seed no longer reads, and the constant is the unstamped
    set: the null's reference span moves with neither."""
    soak = typer.main.get_command(app).commands["engine"].commands["soak-check"]
    default = next(param.default for param in soak.params if param.name == "canonical_dir")
    assert default == command.CANONICAL_DIR == Path("data/ohlc-full")


def test_config_error_is_a_clean_exit_1(monkeypatch):
    def bad_config():
        raise ConfigError("zcrypto.toml is not valid TOML: boom")

    monkeypatch.setattr(command, "load_config", bad_config)

    result = runner.invoke(app, ["engine", "seed"])

    assert result.exit_code == 1
    assert "not valid TOML" in _output(result)
    assert isinstance(result.exception, SystemExit)


# --- cycle -----------------------------------------------------------------------------------------


def test_cycle_defaults_to_the_most_recent_boundary(tmp_path, monkeypatch):
    engine_cfg = _patch_config(monkeypatch, tmp_path)
    monkeypatch.setattr(command, "_utc_now", lambda: datetime(2026, 7, 10, 9, 23, 45, tzinfo=UTC))
    calls = []

    def fake_run_cycle(cycle_ts, *, config):
        calls.append((cycle_ts, config))
        return _success_result(cycle_ts, config.journal_dir)

    monkeypatch.setattr(command, "run_cycle", fake_run_cycle)

    result = runner.invoke(app, ["engine", "cycle"])

    assert result.exit_code == 0, _output(result)
    assert calls == [(datetime(2026, 7, 10, 8, 0, tzinfo=UTC), engine_cfg)]
    out = _output(result)
    assert "success" in out
    assert "cycle-08.json" in out


def test_cycle_at_runs_the_given_on_grid_boundary(tmp_path, monkeypatch):
    _patch_config(monkeypatch, tmp_path)
    calls = []

    def fake_run_cycle(cycle_ts, *, config):
        calls.append(cycle_ts)
        return _success_result(cycle_ts, config.journal_dir)

    monkeypatch.setattr(command, "run_cycle", fake_run_cycle)

    result = runner.invoke(app, ["engine", "cycle", "--at", "2026-07-09T16:00:00+00:00"])

    assert result.exit_code == 0, _output(result)
    assert calls == [datetime(2026, 7, 9, 16, 0, tzinfo=UTC)]


def test_cycle_at_normalizes_an_aware_non_utc_boundary(tmp_path, monkeypatch):
    _patch_config(monkeypatch, tmp_path)
    calls = []

    def fake_run_cycle(cycle_ts, *, config):
        calls.append(cycle_ts)
        return _success_result(cycle_ts, config.journal_dir)

    monkeypatch.setattr(command, "run_cycle", fake_run_cycle)

    # 10:00+02:00 == 08:00 UTC -- exactly on the grid once normalized.
    result = runner.invoke(app, ["engine", "cycle", "--at", "2026-07-10T10:00:00+02:00"])

    assert result.exit_code == 0, _output(result)
    assert calls == [datetime(2026, 7, 10, 8, 0, tzinfo=UTC)]


@pytest.mark.parametrize(
    ("raw", "needle"),
    [
        ("2026-07-10T09:00:00+00:00", "grid"),  # off the 00/04/08/12/16/20 hour grid
        ("2026-07-10T08:15:00+00:00", "grid"),  # non-zero minutes
        ("2026-07-10T08:00:00", "naive"),  # naive -- the repo convention is aware-UTC
        ("not-a-timestamp", "ISO-8601"),
    ],
)
def test_cycle_at_rejections_never_reach_run_cycle(tmp_path, monkeypatch, raw, needle):
    _patch_config(monkeypatch, tmp_path)
    calls = []
    monkeypatch.setattr(command, "run_cycle", lambda *a, **k: calls.append(1))

    result = runner.invoke(app, ["engine", "cycle", "--at", raw])

    assert result.exit_code == 1
    assert needle in _output(result)
    assert calls == []


@pytest.mark.parametrize("existing", ["cycle-08.json", "failed-cycle-08.json"])
def test_cycle_refuses_an_existing_boundary_artifact_without_replace(tmp_path, monkeypatch, existing):
    engine_cfg = _patch_config(monkeypatch, tmp_path)
    day_dir = engine_cfg.journal_dir / "2026-07-10"
    day_dir.mkdir(parents=True)
    (day_dir / existing).write_text("{}")
    calls = []
    monkeypatch.setattr(command, "run_cycle", lambda *a, **k: calls.append(1))

    result = runner.invoke(app, ["engine", "cycle", "--at", "2026-07-10T08:00:00+00:00"])

    assert result.exit_code == 1
    assert "--replace" in _output(result)
    assert calls == []
    assert (day_dir / existing).exists()  # refused, never clobbered


def test_cycle_replace_deletes_both_artifacts_and_snapshots_before_running(tmp_path, monkeypatch):
    engine_cfg = _patch_config(monkeypatch, tmp_path)
    day_dir = engine_cfg.journal_dir / "2026-07-10"
    snapshots_dir = day_dir / "snapshots" / "cycle-08"
    snapshots_dir.mkdir(parents=True)
    (snapshots_dir / "BTC-240.parquet").write_text("stale")
    (day_dir / "cycle-08.json").write_text("{}")
    (day_dir / "failed-cycle-08.json").write_text("{}")
    seen = {}

    def fake_run_cycle(cycle_ts, *, config):
        seen["record_gone"] = not (day_dir / "cycle-08.json").exists()
        seen["sidecar_gone"] = not (day_dir / "failed-cycle-08.json").exists()
        seen["snapshots_gone"] = not snapshots_dir.exists()
        return _success_result(cycle_ts, config.journal_dir)

    monkeypatch.setattr(command, "run_cycle", fake_run_cycle)

    result = runner.invoke(app, ["engine", "cycle", "--at", "2026-07-10T08:00:00+00:00", "--replace"])

    assert result.exit_code == 0, _output(result)
    assert seen == {"record_gone": True, "sidecar_gone": True, "snapshots_gone": True}


def test_cycle_failed_result_prints_the_sidecar_summary_and_exits_nonzero(tmp_path, monkeypatch):
    engine_cfg = _patch_config(monkeypatch, tmp_path)
    sidecar_path = engine_cfg.journal_dir / "2026-07-10" / "failed-cycle-08.json"

    def fake_run_cycle(cycle_ts, *, config):
        return CycleResult(
            status="failed",
            cycle_ts=cycle_ts,
            record_path=None,
            sidecar_path=sidecar_path,
            targets=None,
            orders=None,
            reason="stale_pair",
            offending_pairs=("DOGE",),
            sleeve_gross=None,
        )

    monkeypatch.setattr(command, "run_cycle", fake_run_cycle)

    result = runner.invoke(app, ["engine", "cycle", "--at", "2026-07-10T08:00:00+00:00"])

    assert result.exit_code == 1
    out = _output(result)
    assert "failed" in out
    assert "stale_pair" in out
    assert "DOGE" in out
    assert "failed-cycle-08.json" in out


# --- replay ----------------------------------------------------------------------------------------


def test_replay_classifies_ok_hash_mismatch_and_sidecar_without_crashing(tmp_path, monkeypatch):
    engine_cfg = _patch_config(monkeypatch, tmp_path)
    journal = engine_cfg.journal_dir
    clean_ts = datetime(2026, 7, 10, 0, 0, tzinfo=UTC)
    corrupt_ts = datetime(2026, 7, 10, 4, 0, tzinfo=UTC)
    sidecar_ts = datetime(2026, 7, 10, 8, 0, tzinfo=UTC)
    _write_success_record(journal, clean_ts)
    _write_success_record(journal, corrupt_ts)
    # Corrupt one journaled snapshot: same calendar/metadata, shifted closes -> a pure hash mismatch.
    ts, closes = _series(corrupt_ts, 240, 100.0)
    write_parquet(
        _snapshot_frame(ts, [c + 1.0 for c in closes]),
        journal / "2026-07-10" / "snapshots" / "cycle-04" / "BTC-240.parquet",
    )
    _write_sidecar(journal, sidecar_ts, reason="refresh_deadline", offending=("ETH",))
    monkeypatch.setattr(concordance, "build_crossfreq_system_fast", _fake_builder(TARGETS))

    result = runner.invoke(app, ["engine", "replay"])

    out = _output(result)
    assert result.exit_code == 1, out  # a mismatch is present
    assert result.exception is None or isinstance(result.exception, SystemExit)  # classified, not crashed
    lines = out.splitlines()
    assert any(clean_ts.isoformat() in line and "ok" in line for line in lines)
    assert any(corrupt_ts.isoformat() in line and "MISMATCH" in line for line in lines)
    assert any(sidecar_ts.isoformat() in line and "failed cycle" in line and "refresh_deadline" in line for line in lines)
    assert "1 ok" in out
    assert "1 mismatch(es)" in out
    assert "0 validation failure(s)" in out
    assert "1 failed cycle(s)" in out


def test_replay_classifies_a_validation_failure(tmp_path, monkeypatch):
    engine_cfg = _patch_config(monkeypatch, tmp_path)
    journal = engine_cfg.journal_dir
    record_path = _write_success_record(journal, CYCLE_TS)
    payload = json.loads(record_path.read_text())
    # from_json still parses; replay_cycle's validate_record rejects. 99 is unsupported at ANY
    # schema -- never 2, which 00094 made loadable, so the tamper would be a no-op once the
    # writer emits v2 and this test would stop exercising the rejection path at all.
    payload["schema_version"] = 99
    record_path.write_text(json.dumps(payload))
    monkeypatch.setattr(concordance, "build_crossfreq_system_fast", _fake_builder(TARGETS))

    result = runner.invoke(app, ["engine", "replay"])

    out = _output(result)
    assert result.exit_code == 1, out
    assert "VALIDATION-FAILED" in out
    assert "1 validation failure(s)" in out


def test_replay_all_clean_exits_zero(tmp_path, monkeypatch):
    engine_cfg = _patch_config(monkeypatch, tmp_path)
    _write_success_record(engine_cfg.journal_dir, CYCLE_TS)
    monkeypatch.setattr(concordance, "build_crossfreq_system_fast", _fake_builder(TARGETS))

    result = runner.invoke(app, ["engine", "replay"])

    out = _output(result)
    assert result.exit_code == 0, out
    assert "1 ok" in out
    assert "0 mismatch(es)" in out


def test_replay_date_filter_restricts_the_sweep(tmp_path, monkeypatch):
    engine_cfg = _patch_config(monkeypatch, tmp_path)
    day1_ts = datetime(2026, 7, 9, 12, 0, tzinfo=UTC)
    day2_ts = datetime(2026, 7, 10, 8, 0, tzinfo=UTC)
    _write_success_record(engine_cfg.journal_dir, day1_ts)
    _write_success_record(engine_cfg.journal_dir, day2_ts)
    monkeypatch.setattr(concordance, "build_crossfreq_system_fast", _fake_builder(TARGETS))

    result = runner.invoke(app, ["engine", "replay", "--date", "2026-07-09"])

    out = _output(result)
    assert result.exit_code == 0, out
    assert day1_ts.isoformat() in out
    assert day2_ts.isoformat() not in out
    assert "replayed 1 success record(s)" in out


def test_replay_verified_path_uses_the_verified_builder(tmp_path, monkeypatch):
    engine_cfg = _patch_config(monkeypatch, tmp_path)
    _write_success_record(engine_cfg.journal_dir, CYCLE_TS)
    fast_calls, verified_calls = [], []

    def _spy(calls, targets):
        inner = _fake_builder(targets)

        def builder(*args, **kwargs):
            calls.append(1)
            return inner(*args, **kwargs)

        return builder

    monkeypatch.setattr(concordance, "build_crossfreq_system_fast", _spy(fast_calls, TARGETS))
    monkeypatch.setattr(concordance, "build_crossfreq_system", _spy(verified_calls, TARGETS))

    result = runner.invoke(app, ["engine", "replay", "--path", "verified"])

    assert result.exit_code == 0, _output(result)
    assert verified_calls == [1]
    assert fast_calls == []


def test_replay_rejects_an_unknown_path(tmp_path, monkeypatch):
    _patch_config(monkeypatch, tmp_path)

    result = runner.invoke(app, ["engine", "replay", "--path", "sloppy"])

    assert result.exit_code == 1
    assert "fast" in _output(result) and "verified" in _output(result)


def test_replay_rejects_a_malformed_date(tmp_path, monkeypatch):
    _patch_config(monkeypatch, tmp_path)

    result = runner.invoke(app, ["engine", "replay", "--date", "last-tuesday"])

    assert result.exit_code == 1
    assert "YYYY-MM-DD" in _output(result)


def test_replay_empty_journal_reports_nothing_found(tmp_path, monkeypatch):
    _patch_config(monkeypatch, tmp_path)

    result = runner.invoke(app, ["engine", "replay"])

    assert result.exit_code == 0
    assert "no journaled cycles" in _output(result)


# --- report ----------------------------------------------------------------------------------------


def test_report_end_to_end_over_a_mixed_journal(tmp_path, monkeypatch):
    engine_cfg = _patch_config(monkeypatch, tmp_path)
    journal = engine_cfg.journal_dir
    day1 = datetime(2026, 7, 7, tzinfo=UTC)
    for hour in (0, 4, 8, 12, 16, 20):
        _write_success_record(journal, day1 + timedelta(hours=hour))
    day2 = datetime(2026, 7, 8, tzinfo=UTC)
    for hour in (0, 12, 16, 20):
        _write_success_record(journal, day2 + timedelta(hours=hour))
    _write_sidecar(journal, day2 + timedelta(hours=4), reason="stale_pair", offending=("DOGE",))
    # day2 08:00 is absent entirely -- NOT fabricated; evaluate_gate scores it missing.
    monkeypatch.setattr(concordance, "build_crossfreq_system_fast", _fake_builder(TARGETS))
    monkeypatch.setattr(command, "_utc_now", lambda: datetime(2026, 7, 8, 21, 0, tzinfo=UTC))  # aware-UTC now

    result = runner.invoke(app, ["engine", "report"])

    out = _output(result)
    assert result.exit_code == 0, out
    assert "11 journaled outcome(s)" in out  # 10 success records + 1 sidecar; the absence adds nothing
    assert "10 replayed ok" in out
    assert "streak: 0" in out  # day1 clean (streak 1), day2's sidecar resets it
    assert "not met" in out
    # The most recent reset: day2's 04:00 sidecar (validation_failed) fires before the 08:00 absence.
    assert "2026-07-08T04:00:00+00:00" in out
    assert "validation failed" in out


def test_report_clean_days_build_the_streak(tmp_path, monkeypatch):
    engine_cfg = _patch_config(monkeypatch, tmp_path)
    day1 = datetime(2026, 7, 7, tzinfo=UTC)
    for hour in (0, 4, 8, 12, 16, 20):
        _write_success_record(engine_cfg.journal_dir, day1 + timedelta(hours=hour))
    monkeypatch.setattr(concordance, "build_crossfreq_system_fast", _fake_builder(TARGETS))
    monkeypatch.setattr(command, "_utc_now", lambda: datetime(2026, 7, 7, 21, 0, tzinfo=UTC))

    result = runner.invoke(app, ["engine", "report"])

    out = _output(result)
    assert result.exit_code == 0, out
    assert "streak: 1" in out
    assert "not met" in out  # 1 < 14
    assert "last failure: none" in out


def test_report_empty_journal_is_a_zero_streak_not_an_error(tmp_path, monkeypatch):
    _patch_config(monkeypatch, tmp_path)
    monkeypatch.setattr(command, "_utc_now", lambda: datetime(2026, 7, 8, 21, 0, tzinfo=UTC))

    result = runner.invoke(app, ["engine", "report"])

    out = _output(result)
    assert result.exit_code == 0, out
    assert "0 journaled outcome(s)" in out
    assert "streak: 0" in out


def test_execution_records_do_not_change_the_gate_report(tmp_path, monkeypatch):
    """Execution records must not change the gate report. Pinned at the real call sites rather than
    against `evaluate_gate` directly, which never globs: if a call site widens its glob to something
    that also sweeps up `exec-*.json`, the streak silently resets on a deliberate refusal to trade."""
    engine_cfg = _patch_config(monkeypatch, tmp_path)
    journal = engine_cfg.journal_dir
    day1 = datetime(2026, 7, 7, tzinfo=UTC)
    day2 = datetime(2026, 7, 8, tzinfo=UTC)
    for day in (day1, day2):
        for hour in (0, 4, 8, 12, 16, 20):
            _write_success_record(journal, day + timedelta(hours=hour))
    monkeypatch.setattr(concordance, "build_crossfreq_system_fast", _fake_builder(TARGETS))
    monkeypatch.setattr(command, "_utc_now", lambda: datetime(2026, 7, 8, 21, 0, tzinfo=UTC))

    before = runner.invoke(app, ["engine", "report"])
    assert before.exit_code == 0, _output(before)

    for day_dir in sorted(journal.glob("20*-*-*")):
        day = datetime.strptime(day_dir.name, "%Y-%m-%d").replace(tzinfo=UTC)
        for hour in (0, 4, 8, 12, 16, 20):
            cycle_ts = day + timedelta(hours=hour)
            write_exec_record(journal, cycle_ts, _refusing_verdict(), evaluated_at=cycle_ts)
    assert list(journal.glob("*/exec-*.json")), "fixture wrote no exec records -- the test is vacuous"

    after = runner.invoke(app, ["engine", "report"])
    assert after.exit_code == 0, _output(after)
    assert _output(after) == _output(before), "a refusal to trade changed the concordance report -- the streak is no longer immune"


# --- the sub-app itself ----------------------------------------------------------------------------


def _help_subcommands() -> set[str]:
    """The names rich lays out in the Commands panel: a name sits one space after the frame, while a
    wrapped description line is indented to the description column."""
    result = runner.invoke(app, ["engine", "--help"])
    assert result.exit_code == 0
    return set(re.findall(r"^│ ([a-z][a-z0-9-]*) ", _output(result), re.M))


def _readme_engine_subcommands() -> set[str]:
    """The first code span of each row in README's engine table, up to the first space -- the row's
    subcommand, before the options its cell goes on to spell out."""
    section = (REPO / "README.md").read_text().split("### `zcrypto engine`", 1)[1]
    names, seen_table = set(), False
    for line in section.splitlines():
        if not line.startswith("|"):
            if seen_table:
                break
            continue
        seen_table = True
        m = re.match(r"^\|\s*`([a-z][a-z0-9-]*)[\s`]", line)
        if m:
            names.add(m.group(1))
    return names


def test_the_engine_subcommand_set_is_the_same_in_the_code_the_help_and_the_readme():
    """Updating the README by hand is a human remembering; this is the check. Every registered subcommand must
    reach `--help` and README's table, and neither may name one the sub-app does not register."""
    registered = set(typer.main.get_command(command.engine_app).commands)
    assert registered, "no subcommands registered -- the introspection, not the sub-app, is broken"
    assert _help_subcommands() == registered
    assert _readme_engine_subcommands() == registered


def test_help_does_not_import_nautilus():
    # Subprocess check (robust to other tests having already imported nautilus in this process):
    # both the root help and the engine group help must never pay the ~1 s nautilus import.
    code = (
        "import sys\n"
        "from typer.testing import CliRunner\n"
        "from cli.__main__ import app\n"
        "runner = CliRunner()\n"
        "assert runner.invoke(app, ['--help']).exit_code == 0\n"
        "assert runner.invoke(app, ['engine', '--help']).exit_code == 0\n"
        "assert 'nautilus_trader' not in sys.modules, 'nautilus imported at --help time'\n"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr


def test_report_classifies_a_corrupt_snapshot_without_crashing(tmp_path, monkeypatch):
    # A truncated snapshot parquet (the partial-rsync case) is bad evidence -> validation-failed
    # CycleOutcome, streak reset, no traceback.
    engine_cfg = _patch_config(monkeypatch, tmp_path)
    journal = engine_cfg.journal_dir
    day = datetime(2026, 7, 7, tzinfo=UTC)
    for hour in (0, 4, 8, 12, 16, 20):
        _write_success_record(journal, day + timedelta(hours=hour))
    # truncate one journaled snapshot mid-file
    victim = next((journal / "2026-07-07" / "snapshots" / "cycle-08").glob("*.parquet"))
    victim.write_bytes(victim.read_bytes()[: victim.stat().st_size // 2])
    monkeypatch.setattr(concordance, "build_crossfreq_system_fast", _fake_builder(TARGETS))
    monkeypatch.setattr(command, "_utc_now", lambda: datetime(2026, 7, 7, 21, 0, tzinfo=UTC))

    result = runner.invoke(app, ["engine", "report"])

    out = _output(result)
    assert result.exit_code == 0, out  # report itself succeeds; the gate verdict carries the failure
    assert "validation failed" in out
    assert "2026-07-07T08:00:00+00:00" in out
    assert "streak: 0" in out
    assert "Traceback" not in out


def test_cycle_rejects_a_future_boundary(tmp_path, monkeypatch):
    _patch_config(monkeypatch, tmp_path)
    monkeypatch.setattr(command, "_utc_now", lambda: datetime(2026, 7, 10, 9, 0, tzinfo=UTC))
    called = []
    monkeypatch.setattr(command, "run_cycle", lambda *a, **k: called.append(1))

    result = runner.invoke(app, ["engine", "cycle", "--at", "2026-07-10T12:00:00+00:00"])

    assert result.exit_code == 1
    assert "has not elapsed" in _output(result)
    assert called == []


# --- run: fail-fast, and what a start it cannot complete does -------------------------------------


class _FakeNode:
    """`LiveNode` as `engine run` uses it: `run` and `dispose`, both on the thread that built it.
    `run` raises whatever it is handed, standing in for a start the node aborted on its own or for a
    stop's raise beside a submission the venue never answered."""

    def __init__(self, raises=None):
        self._raises = raises

    def run(self):
        if self._raises is not None:
            raise self._raises

    def dispose(self):
        pass


def _fake_node(raises=None):
    return _FakeNode(raises)


def _write_basket_store(store_dir: Path, symbols=BASKET) -> None:
    """Placeholder store files for `symbols` on both grids -- never read (the node is stubbed), they
    exist only to satisfy `run()`'s store-presence guard."""
    for symbol in symbols:
        for interval in GRID_INTERVALS:
            path = _store_path(store_dir, symbol, interval)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"")


def _run_env(monkeypatch, tmp_path, *, symbols=BASKET) -> None:
    """A passable `engine run` environment: valid store and a stub node builder whose node starts
    and stops cleanly. A test wanting a different node re-points the builder itself."""
    engine_cfg = _patch_config(monkeypatch, tmp_path)
    _write_basket_store(engine_cfg.store_dir, symbols)
    monkeypatch.delenv("ZCRYPTO_REQUIRE_CONFIG", raising=False)
    monkeypatch.setattr("cli.engine.node.build_shadow_node", lambda config: _fake_node())
    # Stubbed for EVERY `run` test: the real re-arm re-points this pytest process's own faulthandler
    # at fd 2, away from the capture pytest's plugin aimed it at, removing native-crash dumps from
    # every later test in the process.
    monkeypatch.setattr(command, "faulthandler", types.SimpleNamespace(disable=lambda: None, enable=lambda **_: None))


def test_run_require_config_aborts_without_zcrypto_toml(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # no zcrypto.toml in the CWD
    monkeypatch.setenv("ZCRYPTO_REQUIRE_CONFIG", "1")

    result = runner.invoke(app, ["engine", "run"])

    assert result.exit_code == 1
    assert "zcrypto.toml" in _output(result)
    assert isinstance(result.exception, SystemExit)


@pytest.mark.parametrize("store_state", ["missing", "empty"])
def test_run_aborts_on_a_missing_or_empty_store(tmp_path, monkeypatch, store_state):
    engine_cfg = _patch_config(monkeypatch, tmp_path)
    if store_state == "empty":
        (engine_cfg.store_dir / "BTC" / "EUR").mkdir(parents=True)  # dirs but no series file in them
    monkeypatch.delenv("ZCRYPTO_REQUIRE_CONFIG", raising=False)

    result = runner.invoke(app, ["engine", "run"])

    assert result.exit_code == 1
    assert str(engine_cfg.store_dir) in _output(result)


def test_run_aborts_when_the_store_holds_every_eur_leg_but_neither_btc_leg(tmp_path, monkeypatch):
    """The converge's real failure shape: the ten `/EUR` series are already on the host from the
    pre-widening build and the two `/BTC` parquets were never staged. A `*/EUR/*.parquet` glob
    passes on exactly this store, so the node starts and looks healthy; the first boundary's
    `refresh_store` then dies on a missing `ETH/BTC/240.parquet`, and the failed-cycle sidecar makes
    that boundary unretryable at any time (fleet-deploys.md), costing the ratified gate streak."""
    _run_env(monkeypatch, tmp_path, symbols=[s for s in BASKET if s.endswith("/EUR")])

    result = runner.invoke(app, ["engine", "run"])

    out = _output(result)
    assert result.exit_code == 1, out
    assert "ETH/BTC@240" in out and "ETH/BTC@1440" in out
    assert "SOL/BTC@240" in out and "SOL/BTC@1440" in out
    assert "ADA/EUR" not in out  # only the absent legs are named -- the present ones are not noise
    assert str(tmp_path / "store") in out
    # `run` is the node's own entry point, so its recovery is the host's, never the workstation's command.
    assert "on the engine host the store is re-delivered, not seeded" in out and "zcrypto-engine-cycle-stale" in out
    assert "`zcrypto engine seed` is the workstation's command" in out


def test_run_starts_on_a_complete_twelve_leg_store(tmp_path, monkeypatch):
    """The guard's healthy path: every basket leg present on both grids and `run()` proceeds -- a
    guard that also trips here would abort every correct deploy."""
    _run_env(monkeypatch, tmp_path)

    result = runner.invoke(app, ["engine", "run"])

    out = _output(result)
    assert result.exit_code == 0, out
    assert "basket series" not in out


def test_run_logs_the_effective_config_line(tmp_path, monkeypatch):
    _run_env(monkeypatch, tmp_path)

    result = runner.invoke(app, ["engine", "run"])

    out = _output(result)
    assert result.exit_code == 0, out
    assert f"engine run: exec_enabled=False, store_dir={tmp_path / 'store'}, journal_dir={tmp_path / 'journal'}" in out


def test_run_re_arms_faulthandler_immediately_after_the_node_is_built(tmp_path, monkeypatch):
    """Nothing else in the engine arms faulthandler, so without this call a native abort kills the
    process with exit 134 and an empty stderr. `disable()` precedes `enable()` because `enable()`
    installs the fatal-signal handlers only while faulthandler considers itself disabled, so the
    pair is what makes this call install its own whatever the process's prior state.
    `tests/test_engine_node.py` measures the underlying library behaviour this rests on."""
    _run_env(monkeypatch, tmp_path)
    calls: list[object] = []
    monkeypatch.setattr(
        "cli.engine.node.build_shadow_node",
        lambda config: (calls.append("build"), _fake_node())[1],
    )
    monkeypatch.setattr(
        command,
        "faulthandler",
        types.SimpleNamespace(
            disable=lambda: calls.append("disable"),
            enable=lambda **kw: calls.append(("enable", kw)),
        ),
    )

    result = runner.invoke(app, ["engine", "run"])

    assert result.exit_code == 0, _output(result)
    assert calls == ["build", "disable", ("enable", {"file": 2})]


def test_run_registers_the_stored_records_orphan_currencies_before_the_node_is_built(tmp_path, monkeypatch):
    """The node's load runs inside `node.run()` and decodes every stored record through the currency registry, so the
    scan that registers a code the store lost the key for runs before the build, with the config the build is given."""
    _run_env(monkeypatch, tmp_path)
    calls: list[object] = []
    monkeypatch.setattr("cli.engine.orphans.register_orphan_currencies", lambda config: calls.append(("scan", config)))
    monkeypatch.setattr("cli.engine.node.build_shadow_node", lambda config: (calls.append(("build", config)), _fake_node())[1])

    result = runner.invoke(app, ["engine", "run"])

    assert result.exit_code == 0, _output(result)
    [(first, scanned), (second, built)] = calls
    assert (first, second, scanned is built) == ("scan", "build", True)


def test_the_faulthandler_re_arm_targets_fd_2_because_the_default_would_disarm_it(tmp_path):
    """Why `engine run` passes `file=2` rather than taking the default `sys.stderr`.

    The default form raises when `sys.stderr` has no `fileno()` -- which is any harness that
    substitutes a buffer for it. Because `disable()` has already run by then, swallowing that raise
    would leave the process with faulthandler switched OFF: strictly worse than never re-arming,
    and precisely the blindness the re-arm exists to remove. An fd needs no `fileno()`, so the
    `file=2` form both survives and stays armed. Measured in a child so this process's own
    faulthandler state is untouched."""
    probe = r"""
import faulthandler, io, sys

faulthandler.enable()
sys.stderr = io.TextIOWrapper(io.BytesIO())          # a harness's fileno-less stderr

faulthandler.disable()
try:
    faulthandler.enable()
except Exception as exc:
    default = f"{type(exc).__name__} -> armed={faulthandler.is_enabled()}"
else:
    default = f"no raise -> armed={faulthandler.is_enabled()}"

faulthandler.disable()
faulthandler.enable(file=2)
sys.__stdout__.write(f"default: {default}\nfd2: armed={faulthandler.is_enabled()}\n")
"""
    result = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, timeout=120)

    assert result.returncode == 0, result.stderr
    assert "default: UnsupportedOperation -> armed=False" in result.stdout, result.stdout
    assert "fd2: armed=True" in result.stdout, result.stdout


def test_run_lets_a_start_the_node_could_not_complete_escape(tmp_path, monkeypatch):
    """A node that cannot finish starting -- a client that never connects, a startup reconciliation
    that never completes -- disconnects, stops, and raises out of `node.run()`. That raise must
    escape `engine run` intact: `cli/__main__.py` logs it at ERROR and exits 1, compose restarts the
    container, and the failure is visible. Caught or converted here it becomes the silent zombie
    instead -- a container reported healthy by every supervisor, trading nothing, burning ratified
    gate days. The `finally` still runs, so the node is disposed on the way out."""
    disposed: list[str] = []
    _run_env(monkeypatch, tmp_path)
    node = _fake_node(RuntimeError("Startup reconciliation timeout reached"))
    node.dispose = lambda: disposed.append("disposed")
    monkeypatch.setattr("cli.engine.node.build_shadow_node", lambda config: node)

    result = runner.invoke(app, ["engine", "run"])

    out = _output(result)
    assert result.exit_code != 0, out
    assert isinstance(result.exception, RuntimeError), f"{result.exception!r}\n{out}"
    assert "Startup reconciliation timeout reached" in str(result.exception)
    assert disposed == ["disposed"], "the node was left undisposed on the way out"


def test_run_ends_cleanly_when_the_node_stops_beside_a_submission_the_venue_never_answered(tmp_path, monkeypatch):
    """Under `RETAIN_UNRESOLVED` the library raises out of a stop that completed, naming the client order ids it
    still holds unresolved. The node ran, stopped and wrote its store, so `engine run` ends as a clean stop does,
    the ids on one WARNING line, the node disposed."""
    disposed: list[str] = []
    _run_env(monkeypatch, tmp_path)
    raised = 'Submission recovery incomplete at shutdown: unresolved client order IDs ["O-20261202-172218-001-000-1"]'
    node = _fake_node(RuntimeError(raised))
    node.dispose = lambda: disposed.append("disposed")
    monkeypatch.setattr("cli.engine.node.build_shadow_node", lambda config: node)
    warnings: list[str] = []
    monkeypatch.setattr(command.logger, "warning", lambda msg, *args, **kwargs: warnings.append(msg % args))

    result = runner.invoke(app, ["engine", "run"])

    assert result.exit_code == 0 and result.exception is None, _output(result)
    assert warnings == [f"the node stopped beside a submission the venue never answered -- {raised}"]
    assert disposed == ["disposed"]


def test_run_lets_a_raise_that_only_mentions_the_unresolved_submission_escape(tmp_path, monkeypatch):
    """The catch is the library's message from its first word: a start that failed and quotes the same text
    further in is still a failed start, and leaves as one."""
    _run_env(monkeypatch, tmp_path)
    raised = "Startup reconciliation timeout reached after Submission recovery incomplete at shutdown: unresolved"
    monkeypatch.setattr("cli.engine.node.build_shadow_node", lambda config: _fake_node(RuntimeError(raised)))

    result = runner.invoke(app, ["engine", "run"])

    assert result.exit_code != 0 and isinstance(result.exception, RuntimeError)
    assert str(result.exception) == raised


def test_run_lets_a_raise_of_another_kind_carrying_the_unresolved_submission_message_escape(tmp_path, monkeypatch):
    """The catch is the library's `RuntimeError`: another kind of raise opening on the same words is not the stop it
    names, and leaves as a failed start does."""
    _run_env(monkeypatch, tmp_path)
    raised = 'Submission recovery incomplete at shutdown: unresolved client order IDs ["O-20261202-172218-001-000-1"]'
    monkeypatch.setattr("cli.engine.node.build_shadow_node", lambda config: _fake_node(ValueError(raised)))

    result = runner.invoke(app, ["engine", "run"])

    assert result.exit_code != 0 and isinstance(result.exception, ValueError)
    assert str(result.exception) == raised


def test_engine_startup_latches_the_restart_hold(tmp_path, monkeypatch):
    # The hold must land beside the journal (journal_dir.parent), not inside it -- a hold at
    # journal_dir/exec/restart-hold is where the gate never looks (see execgate.exec_dir), so
    # the latch would be silently invisible and every other test would still pass.
    _run_env(monkeypatch, tmp_path)

    result = runner.invoke(app, ["engine", "run"])

    assert result.exit_code == 0, _output(result)
    assert (tmp_path / "exec" / "restart-hold").exists(), (
        "the hold must land beside the journal, not inside it -- a hold the gate cannot see is no hold"
    )


# --- exec-status -------------------------------------------------------------------------------------


def test_exec_status_prints_the_level_and_every_reason(tmp_path, monkeypatch):
    from cli.engine.execgate import exec_dir

    exec_dir(tmp_path).mkdir(parents=True)
    (exec_dir(tmp_path) / "restart-hold").touch()
    # Patch the symbol as imported INTO command.py, not at its source. "stubbed-by-test" is a
    # sentinel no real reader can produce, so -- unlike "unreachable" -- it cannot pass by accident
    # if the `venue_reader=read_system_status` seam were ever dropped from exec_status and this test
    # started making a real network call.
    monkeypatch.setattr(
        "cli.engine.command.read_system_status",
        lambda *, now, opener=None: VenueStatus(status="stubbed-by-test", ok=False, observed_at=now),
    )
    result = runner.invoke(app, ["engine", "exec-status", "--state-dir", str(tmp_path)])
    assert result.exit_code == 0
    assert "level=none" in result.stdout
    assert "arm_file_absent" in result.stdout
    assert "restart_hold" in result.stdout
    assert "venue_status=stubbed-by-test" in result.stdout


# --- probe-plan --check ------------------------------------------------------------------------------

PLAN_AT = datetime(2026, 7, 10, 8, 30, tzinfo=UTC)


def _instrument(symbol: str, *, ordermin=0.0001, costmin=0.45, costmin_quote="EUR", lot_step=1e-08, tick_size=0.1) -> dict:
    return {
        "symbol": symbol,
        "instrument_id": f"{symbol}.KRAKEN",
        "ordermin": ordermin,
        "costmin": costmin,
        "costmin_quote": costmin_quote,
        "lot_step": lot_step,
        "tick_size": tick_size,
        "costmin_source": "snapshot-constant",
    }


def _write_venue_record(journal_dir: Path, cycle_ts: datetime, *, instruments: dict, balances: dict) -> Path:
    """A schema-2 `ok` venue record built as literal JSON -- the shape `write_venue_record` emits,
    without importing nautilus into this module (`validate_venue_record` checks it either way)."""
    doc = {
        "schema_version": 2,
        "cycle_ts": cycle_ts.isoformat(),
        "code_version": "test",
        "status": "ok",
        "state": {
            "snapshot_at": cycle_ts.isoformat(),
            "instruments": instruments,
            "positions": {},
            "balances": balances,
        },
        "concordance": {"ok": True, "failures": []},
    }
    path = journal_dir / f"{cycle_ts:%Y-%m-%d}" / f"venue-{cycle_ts:%H}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc))
    return path


def _write_plan(tmp_path: Path, intents: list[dict], *, created_at: datetime = PLAN_AT, plan_id: str = "probe-1") -> Path:
    path = tmp_path / "plan.json"
    path.write_text(json.dumps({"plan_id": plan_id, "created_at": created_at.isoformat(), "intents": intents}))
    return path


def _intent(symbol="BTC/EUR", **overrides) -> dict:
    return {"symbol": symbol, "side": "buy", "action": "open", "mode": "execute", "notional_eur": 20.0} | overrides


def _probe_plan_env(tmp_path, monkeypatch, *, instruments=None, balances=None) -> EngineConfig:
    """The configured journal + a stubbed venue read + a frozen clock inside the plan's TTL."""
    engine_cfg = _patch_config(monkeypatch, tmp_path)
    if instruments is not None:
        _write_venue_record(engine_cfg.journal_dir, CYCLE_TS, instruments=instruments, balances=balances or {"ZEUR": 500.0})
    monkeypatch.setattr(command, "_utc_now", lambda: PLAN_AT + timedelta(minutes=5))
    # The same sentinel-status stub exec-status uses: no test may reach the network, and a dropped
    # `venue_reader=read_system_status` seam would surface rather than pass silently.
    monkeypatch.setattr(
        "cli.engine.command.read_system_status",
        lambda *, now, opener=None: VenueStatus(status="stubbed-by-test", ok=False, observed_at=now),
    )
    return engine_cfg


def test_probe_plan_without_check_submits_nothing_and_exits_1(tmp_path, monkeypatch):
    _probe_plan_env(tmp_path, monkeypatch, instruments={"BTC/EUR": _instrument("BTC/EUR")})
    plan = _write_plan(tmp_path, [_intent()])

    result = runner.invoke(app, ["engine", "probe-plan", str(plan)])

    assert result.exit_code == 1
    assert "--check" in _output(result)


def test_probe_plan_check_accepts_a_valid_plan(tmp_path, monkeypatch):
    _probe_plan_env(tmp_path, monkeypatch, instruments={"BTC/EUR": _instrument("BTC/EUR")})
    plan = _write_plan(tmp_path, [_intent()])

    result = runner.invoke(app, ["engine", "probe-plan", str(plan), "--check"])

    out = _output(result)
    assert result.exit_code == 0, out
    assert "plan ok: 1 intent(s), total notional 20.00 EUR" in out
    assert "BTC/EUR" in out
    # The gate is REPORTED, never held: a validator that exited 0 only when the gate was open would
    # read as permission, and the engine re-takes the gate inside every submission anyway.
    assert "level=none" in out
    assert "venue_status=stubbed-by-test" in out


def test_probe_plan_check_refuses_an_expired_plan(tmp_path, monkeypatch):
    _probe_plan_env(tmp_path, monkeypatch, instruments={"BTC/EUR": _instrument("BTC/EUR")})
    plan = _write_plan(tmp_path, [_intent()], created_at=PLAN_AT - timedelta(hours=3))

    result = runner.invoke(app, ["engine", "probe-plan", str(plan), "--check"])

    assert result.exit_code == 1
    assert "expired" in _output(result)


def test_probe_plan_check_refuses_without_a_venue_snapshot(tmp_path, monkeypatch):
    engine_cfg = _probe_plan_env(tmp_path, monkeypatch)  # no venue record written
    plan = _write_plan(tmp_path, [_intent()])

    result = runner.invoke(app, ["engine", "probe-plan", str(plan), "--check"])

    out = _output(result)
    assert result.exit_code == 1
    assert str(engine_cfg.journal_dir) in out


def test_probe_plan_check_refuses_a_plan_over_the_cap(tmp_path, monkeypatch):
    _probe_plan_env(tmp_path, monkeypatch, instruments={"BTC/EUR": _instrument("BTC/EUR")})
    plan = _write_plan(tmp_path, [_intent(notional_eur=90.0), _intent(notional_eur=90.0)])

    result = runner.invoke(app, ["engine", "probe-plan", str(plan), "--check"])

    assert result.exit_code == 1
    assert "exceeds the cap" in _output(result)


def test_probe_plan_check_refuses_a_plan_id_already_ledgered(tmp_path, monkeypatch):
    engine_cfg = _probe_plan_env(tmp_path, monkeypatch, instruments={"BTC/EUR": _instrument("BTC/EUR")})
    append_plan_entry(
        engine_cfg.journal_dir,
        CYCLE_TS,
        {
            "plan_id": "probe-1",
            "received_at": CYCLE_TS.isoformat(),
            "disposition": "accepted",
            "reasons": [],
            "plan": {},
            "intents": [],
        },
        verdict=_refusing_verdict(),
        evaluated_at=CYCLE_TS,
    )
    plan = _write_plan(tmp_path, [_intent()])

    result = runner.invoke(app, ["engine", "probe-plan", str(plan), "--check"])

    assert result.exit_code == 1
    assert "already ledgered" in _output(result)


def test_probe_plan_check_refuses_a_cross_denomination_notional(tmp_path, monkeypatch):
    # The T0138 guard's rule at the validator: a /BTC leg's BTC-denominated costmin must never be
    # compared against a EUR notional -- 2e-05 BTC would pass every EUR figure silently.
    _probe_plan_env(tmp_path, monkeypatch, instruments={"ETH/BTC": _instrument("ETH/BTC", costmin=2e-05, costmin_quote="BTC")})
    plan = _write_plan(tmp_path, [_intent("ETH/BTC")])

    result = runner.invoke(app, ["engine", "probe-plan", str(plan), "--check"])

    out = _output(result)
    assert result.exit_code == 1
    assert "'BTC'" in out


def test_probe_plan_check_refuses_a_notional_below_costmin(tmp_path, monkeypatch):
    _probe_plan_env(tmp_path, monkeypatch, instruments={"BTC/EUR": _instrument("BTC/EUR")})
    plan = _write_plan(tmp_path, [_intent(notional_eur=0.2)])

    result = runner.invoke(app, ["engine", "probe-plan", str(plan), "--check"])

    assert result.exit_code == 1
    assert "costmin" in _output(result)


def test_probe_plan_check_refuses_a_qty_below_ordermin(tmp_path, monkeypatch):
    _probe_plan_env(tmp_path, monkeypatch, instruments={"BTC/EUR": _instrument("BTC/EUR", ordermin=0.5, lot_step=0.1)})
    plan = _write_plan(tmp_path, [_intent(action="close", side="sell", notional_eur=None, qty=0.2)])

    result = runner.invoke(app, ["engine", "probe-plan", str(plan), "--check"])

    assert result.exit_code == 1
    assert "is below ordermin" in _output(result)


def test_probe_plan_check_refuses_a_qty_off_the_lot_step(tmp_path, monkeypatch):
    # Deliberately ABOVE ordermin, so only the alignment check can produce the refusal: with a qty
    # that fails both, the exit code and the printed "lot step <n>" floor line are identical whether
    # the alignment check runs or not.
    _probe_plan_env(tmp_path, monkeypatch, instruments={"BTC/EUR": _instrument("BTC/EUR", ordermin=0.5, lot_step=0.1)})
    plan = _write_plan(tmp_path, [_intent(action="close", side="sell", notional_eur=None, qty=0.65)])

    result = runner.invoke(app, ["engine", "probe-plan", str(plan), "--check"])

    out = _output(result)
    assert result.exit_code == 1
    assert "is not a multiple of the 0.1 lot step" in out
    assert "below ordermin" not in out


def test_probe_plan_check_accepts_a_lot_aligned_qty_disposal(tmp_path, monkeypatch):
    _probe_plan_env(tmp_path, monkeypatch, instruments={"BTC/EUR": _instrument("BTC/EUR", ordermin=0.5, lot_step=0.1)})
    plan = _write_plan(tmp_path, [_intent(action="close", side="sell", notional_eur=None, qty=0.6)])

    result = runner.invoke(app, ["engine", "probe-plan", str(plan), "--check"])

    out = _output(result)
    assert result.exit_code == 0, out
    # A qty intent carries no EUR notional at validation time -- the plan wall counts it as 0.00 and
    # the executor cumulates its real notional at sizing time instead.
    assert "plan ok: 1 intent(s), total notional 0.00 EUR" in out


def test_probe_plan_check_echoes_the_rest_hold_offset_and_hold(tmp_path, monkeypatch):
    """The quiet units slip is `offset_pct: 0.05` copied from `_REST_CANCEL_OFFSET`'s fractional
    shape: it parses, it prices fifteen euro off a thirty-thousand euro bid, and it fills on the
    one mode built never to. The check line is where an operator can still see it."""
    _probe_plan_env(tmp_path, monkeypatch, instruments={"BTC/EUR": _instrument("BTC/EUR")})
    plan = _write_plan(tmp_path, [_intent(mode="rest-hold", offset_pct=0.05, hold_minutes=45)])

    result = runner.invoke(app, ["engine", "probe-plan", str(plan), "--check"])

    out = _output(result)
    assert result.exit_code == 0, out
    assert "0.05% passive of the touch, holding 45 min" in out


def test_probe_plan_check_refuses_a_malformed_plan(tmp_path, monkeypatch):
    _probe_plan_env(tmp_path, monkeypatch, instruments={"BTC/EUR": _instrument("BTC/EUR")})
    path = tmp_path / "plan.json"
    path.write_text('{"plan_id": "probe-1", "created_at": "2026-07-10T08:30:00+00:00", "intents": []}')

    result = runner.invoke(app, ["engine", "probe-plan", str(path), "--check"])

    assert result.exit_code == 1
    assert "intents" in _output(result)


def test_probe_plan_check_refuses_an_unreadable_plan_file(tmp_path, monkeypatch):
    _probe_plan_env(tmp_path, monkeypatch, instruments={"BTC/EUR": _instrument("BTC/EUR")})

    result = runner.invoke(app, ["engine", "probe-plan", str(tmp_path / "nope.json"), "--check"])

    assert result.exit_code == 1
    assert "nope.json" in _output(result)


def test_probe_plan_check_refuses_a_margin_intent_over_the_free_balance(tmp_path, monkeypatch):
    _probe_plan_env(tmp_path, monkeypatch, instruments={"BTC/EUR": _instrument("BTC/EUR")}, balances={"EUR": 5.0})
    plan = _write_plan(tmp_path, [_intent(notional_eur=40.0, leverage=2)])

    result = runner.invoke(app, ["engine", "probe-plan", str(plan), "--check"])

    assert result.exit_code == 1
    assert "margin floor: 50.00 EUR required exceeds free margin 5.00 EUR" in _output(result)


def test_probe_plan_check_mutates_nothing(tmp_path, monkeypatch):
    engine_cfg = _probe_plan_env(tmp_path, monkeypatch, instruments={"BTC/EUR": _instrument("BTC/EUR")})
    plan = _write_plan(tmp_path, [_intent()])
    before = {p: p.read_bytes() for p in sorted(engine_cfg.journal_dir.rglob("*")) if p.is_file()}

    result = runner.invoke(app, ["engine", "probe-plan", str(plan), "--check"])

    assert result.exit_code == 0, _output(result)
    assert {p: p.read_bytes() for p in sorted(engine_cfg.journal_dir.rglob("*")) if p.is_file()} == before
    # And nothing was dropped where the engine would pick it up.
    assert not (tmp_path / "exec").exists()


# --- --journal-dir overrides on replay/report ------------------------------------------------------


def test_replay_journal_dir_overrides_the_configured_journal(tmp_path, monkeypatch):
    _patch_config(monkeypatch, tmp_path)  # the configured journal stays empty
    pulled = tmp_path / "pulled-vps-journal"
    _write_success_record(pulled, CYCLE_TS)
    monkeypatch.setattr(concordance, "build_crossfreq_system_fast", _fake_builder(TARGETS))

    result = runner.invoke(app, ["engine", "replay", "--journal-dir", str(pulled)])

    out = _output(result)
    assert result.exit_code == 0, out
    assert "replayed 1 success record(s)" in out
    assert "1 ok" in out


def test_report_journal_dir_overrides_the_configured_journal(tmp_path, monkeypatch):
    _patch_config(monkeypatch, tmp_path)  # the configured journal stays empty
    pulled = tmp_path / "pulled-vps-journal"
    day = datetime(2026, 7, 7, tzinfo=UTC)
    for hour in (0, 4, 8, 12, 16, 20):
        _write_success_record(pulled, day + timedelta(hours=hour))
    monkeypatch.setattr(concordance, "build_crossfreq_system_fast", _fake_builder(TARGETS))
    monkeypatch.setattr(command, "_utc_now", lambda: datetime(2026, 7, 7, 21, 0, tzinfo=UTC))

    result = runner.invoke(app, ["engine", "report", "--journal-dir", str(pulled)])

    out = _output(result)
    assert result.exit_code == 0, out
    assert "6 journaled outcome(s)" in out
    assert "streak: 1" in out


# --- the stub node is a restatement of LiveNode --------------------------------------------------
#
# tests/test_engine_stub_fidelity.py classifies every test double in the engine suite and names the
# guards below; the reasoning that makes them worth having lives there.


def _surface_run_reaches(local: str) -> set[str]:
    """Every name `cli/engine/command.py` reaches through its `node` local, read off production's
    own source. Derived rather than listed: a hand-written list is a second restatement of the same
    contract and goes stale the moment a new read appears."""
    tree = ast.parse(Path(command.__file__).read_text())
    return {
        n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == local
    }


def test_every_node_surface_engine_run_reaches_exists_on_the_real_type():
    """`run()` drives a real `LiveNode`; every test above drives `_FakeNode`. A name the library has
    dropped raises where it is read -- inside `engine run`, at start, on the live trade path -- while
    the stub keeps the whole file green. So production's read set is checked against the REAL class
    and never against the stub: a name planted in the stub cannot trip this, and a name planted in
    production cannot be rescued by the stub carrying it."""
    from nautilus_trader.live import LiveNode

    surface = _surface_run_reaches("node")
    assert surface, "the walk found no `node.` reads -- it is checking nothing"
    missing = sorted(name for name in surface if not hasattr(LiveNode, name))
    assert missing == [], f"run() reaches {missing} on its node, which the real LiveNode does not carry"


# What the stub carries for the harness's own sake, modelling nothing on the real type: the failure
# it raises from `run()`. Listed one by one on purpose -- a blanket "underscore-prefixed names are
# plumbing" rule would exempt exactly the shape that has already slipped through this file once.
_NODE_PLUMBING = frozenset({"_raises"})


def test_the_node_stub_offers_nothing_the_real_type_lacks():
    """The direction the test above cannot cover: a stub OFFERING something the real type lacks
    fails NOTHING -- every test simply believes the fabricated attribute, and production is the only
    place the read comes back wrong. This file has already paid for that asymmetry once, with a stub
    node carrying an attribute the library never had while the raise landed on the live trade
    path."""
    from nautilus_trader.live import LiveNode

    stub = _fake_node()
    offered = {name for name in dir(stub) if not name.startswith("__")} - _NODE_PLUMBING
    assert offered, "the stub node offers nothing outside its plumbing list -- the check is vacuous"
    stale = sorted(name for name in _NODE_PLUMBING if hasattr(LiveNode, name))
    assert stale == [], f"the plumbing list exempts {stale}, which LiveNode DOES carry -- check them instead"
    extra = sorted(name for name in offered if not hasattr(LiveNode, name))
    assert extra == [], f"the stub node offers {extra}, which the real LiveNode does not carry"


# --- the opening holdings' writer ----------------------------------------------------------------

_RUNG2 = REPO / "tests" / "fixtures" / "rung2"
_BIRTH = datetime(2026, 11, 9, tzinfo=UTC)
_EUR_ROW = {"balance": 1500.0, "hold_trade": 0.0}
_TEN_BASES = ["ADA", "AVAX", "BTC", "DOGE", "DOT", "ETH", "LINK", "LTC", "SOL", "XRP"]


def _write_opening(
    case_dir: Path, rows: dict, *, birth: datetime = _BIRTH, written_at: datetime | None = None, cycle: Path | None = None
):
    """The writer over `rows` as the balance export, whose file time is an hour before `birth` unless `written_at` says."""
    case_dir.mkdir(parents=True)
    export = case_dir / "balance.json"
    export.write_text(json.dumps(rows))
    stamp = (written_at if written_at is not None else birth - timedelta(hours=1)).timestamp()
    os.utime(export, (stamp, stamp))
    out = case_dir / "exec" / "opening-holdings.json"
    argv = ["engine", "opening-holdings", "--balance", str(export), "--cycle", str(cycle or _RUNG2 / "cycle-12.json")]
    return runner.invoke(app, [*argv, "--birth", birth.isoformat(), "--out", str(out)]), out


def test_the_opening_writer_reads_spot_rows_and_refuses_a_basket_coin_under_an_earn_code(tmp_path):
    for name, rows, base in (
        (
            "btc-earn",
            {"BTC": {"balance": 0.0001, "hold_trade": 0.0}, "XBT.M": {"balance": 0.0002, "hold_trade": 0.0}, "EUR": _EUR_ROW},
            "BTC",
        ),
        ("sol-earn", {"SOL.F": {"balance": 1.0, "hold_trade": 0.0}, "EUR": _EUR_ROW}, "SOL"),
    ):
        result, out = _write_opening(tmp_path / name, rows)
        assert result.exit_code != 0 and f"{base} outside the spot wallet" in _output(result), (name, _output(result))
        assert not out.parent.exists(), name

    spot = {
        "BTC": {"balance": 0.0001, "hold_trade": 0.0},
        "XDG": {"balance": 5.0, "hold_trade": 0.0},
        "XBT.M": {"balance": 0.0, "hold_trade": 0.0},
        "EUR": _EUR_ROW,
        "BNB": {"balance": 0.0, "hold_trade": 0.0},
        "EURC": {"balance": 0.0, "hold_trade": 0.0},
    }
    result, out = _write_opening(tmp_path / "spot", spot)
    assert result.exit_code == 0, _output(result)
    opening = read_opening_holdings(out)
    assert opening.birth == _BIRTH
    assert {base: held for base, held in opening.held.items() if held} == {"BTC": 0.0001, "DOGE": 5.0}
    written = {row["base"]: row for row in json.loads(out.read_text())["rows"]}
    assert sorted(written) == _TEN_BASES
    assert (written["BTC"]["codes"], written["DOGE"]["codes"]) == (["BTC"], ["XDG"])
    assert [path.name for path in out.parent.iterdir()] == [out.name]
    closes = json.loads((_RUNG2 / "cycle-12.json").read_text())["closes"]
    assert f"total {0.0001 * closes['BTC'] + 5.0 * closes['DOGE']:.2f} EUR" in _output(result)

    no_link = json.loads((_RUNG2 / "cycle-12.json").read_text())
    del no_link["closes"]["LINK"]
    cycle = tmp_path / "cycle-no-link.json"
    cycle.write_text(json.dumps(no_link))
    result, out = _write_opening(tmp_path / "no-close", spot, cycle=cycle)
    assert result.exit_code != 0 and "carries no close for LINK" in _output(result), _output(result)
    assert not out.parent.exists()

    for name, written_at, birth in (
        ("written-at-the-birth", _BIRTH, _BIRTH),
        ("written-a-minute-after", _BIRTH + timedelta(minutes=1), _BIRTH),
        ("a-boundary-later", _BIRTH - timedelta(hours=1), _BIRTH + timedelta(hours=4)),
    ):
        result, out = _write_opening(tmp_path / name, spot, birth=birth, written_at=written_at)
        assert result.exit_code != 0 and "the first 4-hourly boundary after the balance export" in _output(result), name
        assert not out.parent.exists(), name
    result, out = _write_opening(
        tmp_path / "off-the-grid", spot, birth=_BIRTH + timedelta(minutes=30), written_at=_BIRTH - timedelta(hours=1)
    )
    assert result.exit_code != 0 and not out.parent.exists()


def test_the_opening_writer_refuses_an_export_with_an_order_resting_on_a_basket_coin_or_on_eur(tmp_path):
    for name, rows, held in (
        ("btc-sell", {"BTC": {"balance": 0.0002, "hold_trade": 0.0001}, "EUR": _EUR_ROW}, "BTC has 0.0001"),
        ("eur-buy", {"BTC": {"balance": 0.0001, "hold_trade": 0.0}, "EUR": {"balance": 1500.0, "hold_trade": 50.0}}, "EUR has 50"),
        # LINK is a basket coin the rung-2 helper's nine legs leave out.
        ("link-sell", {"LINK": {"balance": 1.0, "hold_trade": 0.5}, "EUR": _EUR_ROW}, "LINK has 0.5"),
    ):
        result, out = _write_opening(tmp_path / name, rows)
        assert result.exit_code != 0 and f"{held} held against a resting order" in _output(result), (name, _output(result))
        assert not out.parent.exists(), name
