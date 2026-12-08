"""The `zcrypto engine` Typer sub-app (spec 00041). Config errors and EngineErrors surface as clean one-line exits, never
tracebacks; nautilus-trader (~1 s of import time) is imported lazily inside the bodies that need it (`venueledger` carries it too),
so `zcrypto --help` never pays it."""

from __future__ import annotations

import asyncio
import faulthandler
import json
import math
import os
import shutil
import tempfile
import time
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import typer
from prometheus_client import Counter, Gauge

from cli.config import AppConfig, ConfigError, EngineConfig, load_config, resolve_data_dir
from cli.engine.accumledger import venue_books
from cli.engine.concordance import CycleOutcome, GateStatus, HashMismatchError, compare_targets, evaluate_gate, replay_cycle
from cli.engine.cycle import CycleResult, run_cycle, set_metrics_sink
from cli.engine.draftplan import (
    DraftPlanError,
    draft,
    fetch_maintenance_feed,
    fetch_ticker,
    parse_balance_export,
    parse_decision_log,
)
from cli.engine.errors import EngineError, EngineJournalError
from cli.engine.execgate import LEVEL_CODE, ExecutionGate, GateVerdict, write_restart_hold
from cli.engine.execledger import ledgered_plan_ids, read_exec_record, validate_exec_record, write_exec_record
from cli.engine.feeders import (
    CycleStages,
    accumulation_payload,
    accumulation_report,
    decompose_report,
    load_minimums,
    replay_stages,
)
from cli.engine.gate_cache import (
    GateCache,
    due_for_reverification,
    evidence_fingerprint,
    load_cache,
    oldest_verification_age,
    replay_fingerprint,
    save_cache,
)
from cli.engine.instruments import INSTRUMENT_IDS, _floor_to_step
from cli.engine.journal import CycleRecord, SnapshotEntry, from_json, validate_record
from cli.engine.preflight import run_preflight
from cli.engine.probeplan import ProbePlanError, margin_floor_refusals, parse_plan, plan_refusals
from cli.engine.soak import soak_report
from cli.engine.store import _HOST_REDELIVERY, BASKET, GRID_INTERVALS, PAIR_KEYS, _store_path, seed_store
from cli.engine.tracking import (
    _OPENING_BASES,
    _OPENING_SCHEMA_VERSION,
    Fill,
    OpeningHoldings,
    cost_blend,
    extract_fills,
    parse_opening_holdings,
    paused_boundaries,
    placing_boundaries,
    read_ledger_export,
    read_opening_holdings,
    reconcile_ledger,
    weekly_tracking,
)
from cli.engine.venue import read_system_status
from cli.logging import get_logger
from cli.logging.redact import ping_failure
from cli.obs.metrics import build_registry, metrics_port_from_env, start_metrics_server
from cli.ohlc.dataset import read_parquet, write_parquet
from cli.portfolio.crossfreq_system import CrossfreqSystemConfig
from cli.portfolio.errors import PortfolioError

# --- the shared plumbing --------------------------------------------------------------------------

logger = get_logger("engine.command")
_RECOVERY_INCOMPLETE = "Submission recovery incomplete at shutdown:"

# `soak-check`'s null reference: the frozen unstamped set, whose span is an instrument of the null. The seed does not
# read this name; it copies `ohlc-rolling` (`seed`).
CANONICAL_DIR = Path("data/ohlc-full")
DEFAULT_NAVS = (500.0, 1000.0, 2500.0, 5000.0, 10000.0)
# The two variables carrying the trade credentials (`engine.env.j2` renders both), named here so a refusal can say WHICH is
# missing without ever touching a value. Duplicated from `cli/engine/node.py` rather than imported: importing them would
# pull nautilus in and defeat this module's lazy import.
_API_KEY_VAR = "KRAKEN_SPOT_API_KEY"
_API_SECRET_VAR = "KRAKEN_SPOT_API_SECRET"
_REFDATA_GLOB = "kraken-refdata-*.json"
_urlopen = urllib.request.urlopen  # module-level so tests can stub the gate-export ping and draft-plan's two reads

engine_app = typer.Typer(
    no_args_is_help=True,
    help="The shadow engine: store seeding, the node, manual cycles, journal replay, the gate report, and gate export.",
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _abort(message: str) -> typer.Exit:
    """A clean one-line error (logged, no traceback) + exit code 1; usage: `raise _abort(...)`.

    LOGS rather than `typer.echo`s: the line has to carry a level, or Alloy cannot label it at ingest
    (infra/nas/config.alloy) and the level-based alerting never sees it (T0041)."""
    logger.error(message)
    return typer.Exit(code=1)


def _load_app_config() -> AppConfig:
    try:
        return load_config()
    except ConfigError as exc:
        raise _abort(str(exc)) from exc


def _load_engine_config() -> EngineConfig:
    return _load_app_config().engine


def _parse_at(raw: str) -> datetime:
    try:
        at = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise _abort(f"--at {raw!r} is not an ISO-8601 timestamp") from exc
    if at.tzinfo is None:
        raise _abort(f"--at {raw!r} is naive -- pass an aware timestamp (e.g. 2026-07-10T08:00:00+00:00)")
    at = at.astimezone(timezone.utc)
    if at.hour % 4 or at.minute or at.second or at.microsecond:
        raise _abort(f"--at {raw!r} is off the 4h boundary grid -- cycles run at 00/04/08/12/16/20 UTC exactly")
    if at > _utc_now():
        raise _abort(f"--at {raw!r} has not elapsed yet -- a future cycle would journal a spurious failure")
    return at


def _journal_artifacts(journal_dir: Path, pattern: str, name_glob: str) -> list[tuple[datetime, Path]]:
    """Sorted (boundary, path) pairs; a file whose day-dir or hour name does not parse is skipped rather than
    raising, mirroring the cycle core's back-search."""
    out = []
    for path in journal_dir.glob(f"{pattern}/{name_glob}"):
        try:
            day = datetime.strptime(path.parent.name, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            boundary = day + timedelta(hours=int(path.stem.rsplit("-", 1)[-1]))
        except ValueError:
            continue
        out.append((boundary, path))
    return sorted(out)


def _snapshot_reader(journal_dir: Path):
    """replay_cycle's reader closure: SnapshotEntry.path is journal-relative, resolved here."""

    def reader(entry: SnapshotEntry) -> tuple[list[datetime], list[float | None]]:
        path = journal_dir / entry.path
        if not path.exists():
            raise EngineJournalError(f"journaled snapshot missing on disk: {path}")
        try:
            frame = read_parquet(path)
            return frame["ts"].to_list(), frame["close"].to_list()
        except Exception as exc:  # a corrupt/truncated parquet (e.g. a partial rsync) is bad evidence, not a crash
            raise EngineJournalError(f"journaled snapshot unreadable: {path}: {exc}") from exc

    return reader


def _sidecar_fields(boundary: datetime, path: Path) -> tuple[datetime, datetime, str]:
    """(cycle_ts, completed_at, reason) from a failed-cycle sidecar, falling back to the
    path-derived boundary when the JSON is unreadable -- the sweep classifies, never crashes."""
    try:
        payload = json.loads(path.read_text())
        cycle_ts = datetime.fromisoformat(payload["cycle_ts"])
        completed_at = datetime.fromisoformat(payload["completed_at"])
        reason = str(payload["reason"])
        offending = ", ".join(payload.get("offending_pairs", []))
        return cycle_ts, completed_at, f"{reason}: {offending}" if offending else reason
    except json.JSONDecodeError, KeyError, TypeError, ValueError, OSError:
        return boundary, boundary, "unreadable sidecar"


# --- the gate evaluation --------------------------------------------------------------------------


@dataclass(frozen=True)
class JournalCounts:
    """_evaluate_journal's per-outcome tallies, in the order `report` echoes them."""

    replayed_ok: int
    mismatches: int
    validation_failures: int
    sidecar_count: int


@dataclass(frozen=True)
class CacheStats:
    """_evaluate_journal's per-run scoring-cache tally (spec 00060 D8): with `cache_path` None, `replayed` counts the full replay
    and the rest read 0/False/None, so a degrading cache reads as degrading rather than as a working one. A forced re-verification
    (spec 00062 D4) counts in `replayed`, never `from_cache` -- its failure is a real gate failure, not a cache event -- and
    `oldest_verification_age` is seconds since the least-recently verified entry in the post-run cache, else None."""

    replayed: int
    from_cache: int
    invalidated: bool
    oldest_verification_age: float | None


_EVALUATE_JOURNAL_REPLAY_PATH = "fast"  # threaded into replay_fingerprint() below (spec 00060 D3)


def _replay_one(record: CycleRecord, reader) -> CycleOutcome:
    """Replay one journaled success record and classify the outcome -- factored out so a cache hit
    and a fresh replay produce the same CycleOutcome shape, from which `_evaluate_journal` derives
    its counters in one place, so neither path can silently undercount."""
    try:
        replayed = replay_cycle(record, reader, path=_EVALUATE_JOURNAL_REPLAY_PATH)
    except HashMismatchError:
        return CycleOutcome(cycle_ts=record.cycle_ts, completed_at=record.completed_at, mismatch=True)
    except EngineJournalError:
        return CycleOutcome(cycle_ts=record.cycle_ts, completed_at=record.completed_at, validation_failed=True)
    verdict = compare_targets(record.final_targets, replayed)
    return CycleOutcome(cycle_ts=record.cycle_ts, completed_at=record.completed_at, compare_passed=verdict.passed)


def _evaluate_journal(
    journal_root: Path, *, cache_path: Path | None = None, slice_index: int | None = None, now: datetime
) -> tuple[list[CycleOutcome], JournalCounts, datetime | None, CacheStats]:
    """Replay every journaled cycle and classify every sidecar; absent boundaries are never fabricated (`evaluate_gate` scores them
    missing). `cache_path` (spec 00060) is opt-in: with None neither `replay_fingerprint` nor `evidence_fingerprint` runs, so no bug
    in either reaches a no-cache caller; a caught raise degrades that run or record to a plain replay, anything else propagates.
    `due_for_reverification` (spec 00062 D2-D4) re-replays the run's slice on a hit: only a replay re-hashes parquet bytes.
    `slice_index` is that slice, the CALLER's cycle counter -- not the clock, which drifts against a `3600 s + work` loop and
    starved a fixed set of slices forever (T0198, on spec 00102 D3's ruling). It travels with `cache_path` and is required with
    it: without a cache every cycle is replayed anyway, so there is no slice to name and no re-verification to schedule."""
    if (cache_path is None) != (slice_index is None):
        raise ValueError("_evaluate_journal takes cache_path and slice_index together or neither")
    reader = _snapshot_reader(journal_root)

    cache_active = cache_path is not None
    cache = GateCache(replay_fp="", entries={})
    replay_fp = ""
    if cache_active:
        try:
            replay_fp = replay_fingerprint(path=_EVALUATE_JOURNAL_REPLAY_PATH)
        except OSError as exc:
            logger.warning(
                "gate-export cache: replay_fingerprint failed (%s); degrading this run to a full replay without a cache",
                exc,
            )
            cache_active = False
        else:
            cache = load_cache(cache_path, replay_fp)

    record_outcomes: list[CycleOutcome] = []
    updated_entries: dict[datetime, tuple[str, CycleOutcome, datetime]] = {}
    replayed_count = from_cache_count = 0
    for boundary, record_path in _journal_artifacts(journal_root, "*", "cycle-*.json"):
        try:
            record = from_json(record_path.read_text())
        except EngineJournalError:
            record_outcomes.append(CycleOutcome(cycle_ts=boundary, completed_at=boundary, validation_failed=True))
            continue

        fp = None
        if cache_active:
            try:
                fp = evidence_fingerprint(record)
            except (OSError, TypeError, AttributeError) as exc:
                logger.warning(
                    "gate-export cache: evidence_fingerprint failed for %s (%s); replaying this cycle uncached",
                    record.cycle_ts,
                    exc,
                )
        cached_entry = cache.entries.get(record.cycle_ts) if fp is not None else None
        # `slice_index` is not None wherever a cached_entry can exist -- the invariant above ties it to cache_path.
        if cached_entry is not None and cached_entry[0] == fp and not due_for_reverification(record.cycle_ts, slice_index):
            outcome, verified_at = cached_entry[1], cached_entry[2]  # carry verified_at forward
            from_cache_count += 1
        else:
            outcome, verified_at = _replay_one(record, reader), now  # stamp on real verification
            replayed_count += 1
        if fp is not None:
            updated_entries[record.cycle_ts] = (fp, outcome, verified_at)
        record_outcomes.append(outcome)

    # Derived from the outcome, never from the branch that produced it: a cache hit must count as its replay would.
    replayed_ok = sum(1 for o in record_outcomes if not o.validation_failed and not o.mismatch and o.compare_passed)
    mismatches = sum(1 for o in record_outcomes if not o.validation_failed and (o.mismatch or not o.compare_passed))
    validation_failures = sum(1 for o in record_outcomes if o.validation_failed)

    entries = list(record_outcomes)
    sidecar_count = 0
    for boundary, sidecar_path in _journal_artifacts(journal_root, "*", "failed-cycle-*.json"):
        cycle_ts, completed_at, _ = _sidecar_fields(boundary, sidecar_path)
        entries.append(CycleOutcome(cycle_ts=cycle_ts, completed_at=completed_at, validation_failed=True))
        sidecar_count += 1

    newest_ts = max((entry.cycle_ts for entry in entries), default=None)
    oldest_age = None
    if cache_active:
        final_cache = GateCache(replay_fp=replay_fp, entries=updated_entries)
        save_cache(cache_path, final_cache)
        oldest_age = oldest_verification_age(final_cache, now)
    cache_stats = CacheStats(
        replayed=replayed_count, from_cache=from_cache_count, invalidated=cache.rejected, oldest_verification_age=oldest_age
    )
    return entries, JournalCounts(replayed_ok, mismatches, validation_failures, sidecar_count), newest_ts, cache_stats


def _gate_ping(url: str, success: bool) -> None:
    """The gate-export dead-man's-switch ping (spec 00042): GET `url` on a clean gate, GET
    `url + "/fail"` otherwise -- one attempt, any exception swallowed, because the ping can never be
    allowed to fail the export."""
    ping_url = url if success else url + "/fail"
    try:
        with _urlopen(ping_url, timeout=10):
            pass
    except Exception as exc:
        logger.warning("gate-export %s", ping_failure(ping_url, exc))


def _write_prom_textfile(
    path: Path,
    *,
    status: GateStatus,
    lag_seconds: float | None,
    mismatch_total: int,
    cache_stats: CacheStats,
    now: datetime,
    duration_seconds: float,
) -> None:
    """Atomically write the gate-export metrics so a scrape never observes a partial file: hits and
    invalidated are always emitted, 0 when `--cache` was omitted, so a degrading cache is visible; an age
    with nothing to report is omitted rather than published as 0; and `_replayed`/`_hits` carry no `_total`
    because enabling the cache would read as a counter reset."""
    lines = [
        "# HELP zcrypto_gate_status 1 if the >=14-clean-day gate is MET else 0",
        f"zcrypto_gate_status {1 if status.gate_met else 0}",
        f"zcrypto_gate_streak_days {status.streak}",
    ]
    if lag_seconds is not None:
        lines.append(f"zcrypto_gate_journal_pull_lag_seconds {lag_seconds}")
    lines.append(
        "# HELP zcrypto_gate_mismatch_total journaled cycles that broke a clean day: "
        "replay mismatches + corrupt records + failed-cycle sidecars"
    )
    lines.append(f"zcrypto_gate_mismatch_total {mismatch_total}")
    lines.append(
        "# HELP zcrypto_gate_cache_replayed cycles actually replayed this run (cache miss, forced "
        "rotation re-verification, or no --cache)"
    )
    lines.append(f"zcrypto_gate_cache_replayed {cache_stats.replayed}")
    lines.append("# HELP zcrypto_gate_cache_hits cycles served from the incremental scoring cache this run")
    lines.append(f"zcrypto_gate_cache_hits {cache_stats.from_cache}")
    lines.append("# HELP zcrypto_gate_cache_invalidated 1 if the cache file was discarded wholesale this run, else 0")
    lines.append(f"zcrypto_gate_cache_invalidated {1 if cache_stats.invalidated else 0}")
    if cache_stats.oldest_verification_age is not None:
        lines.append(
            "# HELP zcrypto_gate_cache_oldest_verification_age_seconds seconds since the least-recently "
            "actually-replayed cached cycle was last verified"
        )
        lines.append(f"zcrypto_gate_cache_oldest_verification_age_seconds {cache_stats.oldest_verification_age}")
    lines.append(
        "# HELP zcrypto_gate_export_duration_seconds wall time to evaluate the journal "
        "(excludes writing this textfile and the healthcheck ping)"
    )
    lines.append(f"zcrypto_gate_export_duration_seconds {duration_seconds}")
    lines.append(f"zcrypto_gate_export_timestamp_seconds {now.timestamp()}")
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text("\n".join(lines) + "\n")
    os.replace(tmp_path, path)


# --- seed -----------------------------------------------------------------------------------------


@engine_app.command()
def seed(
    accept_holes: bool = typer.Option(
        False,
        "--accept-holes",
        help="Copy an absent series across a day the rolling canonical records as a hole, leaving that day out of the "
        "copy and printing it; the REST gap-fill then fills the day when it lies inside the REST window, and a day older "
        "than the window stays missing from the store. Without it such a copy is refused.",
    ),
) -> None:
    """Seed/refresh the live price store: a Kraken REST gap-fill over every series, and for a store file that is
    absent a copy of the rolling canonical, ohlc-rolling under the configured data root, at its local head
    (idempotent; also the documented repair for a poisoned store tail). A workstation command: the engine image
    carries no canonical dataset."""
    # Imported here: the rolling reader is the workstation's, which the engine's own startup has no use for.
    from cli.data import rolling

    app_config = _load_app_config()
    store_dir = app_config.engine.store_dir
    absent = [
        (symbol, interval)
        for symbol in PAIR_KEYS
        for interval in GRID_INTERVALS
        if not _store_path(store_dir, symbol, interval).exists()
    ]
    holes: set[str] = set()
    with tempfile.TemporaryDirectory(prefix="engine-seed-") as scratch:
        # `seed_store` opens the canonical for an absent store file alone, so the rolling set is read for those alone, each
        # written into this store-shaped scratch: a set that cannot be read blocks no repair that needs none.
        canonical_dir = Path(scratch)
        source = "no store file absent, canonical not read"
        canonical_name = None
        if absent:
            named = ", ".join(f"{symbol}@{interval}" for symbol, interval in absent[:3]) + (", ..." if len(absent) > 3 else "")
            prefix = f"engine seed: no canonical dataset to seed {len(absent)} absent series ({named}) from --"
            try:
                root = resolve_data_dir(app_config) / rolling.ROLLING_SET
                if not root.is_dir():
                    raise _abort(
                        f"{prefix} {rolling.ROLLING_SET}, which is absent: no directory {root}; "
                        "zcrypto data fetch mirrors the hub's datasets"
                    )
                line = rolling.head(root)
                for symbol, interval in absent:
                    read = rolling.read_rolling(root, symbol, interval, line.day, accept_holes=accept_holes)
                    write_parquet(read.frame, _store_path(canonical_dir, symbol, interval))
                    # Named here, before `seed_store`, which lands each absent file in the store ahead of its REST
                    # reconcile: a refusal after that copy would leave it in the store with its hole unnamed, and a re-run
                    # finds the file present and reads nothing.
                    for hole in (f"{symbol} {day}" for day in read.holes):
                        if hole not in holes:
                            holes.add(hole)
                            typer.echo(f"hole: {hole}")
            except rolling.HoleError as exc:
                raise _abort(
                    f"{prefix} {rolling.ROLLING_SET}: {exc} (--accept-holes copies the series without that day, which the "
                    "REST gap-fill then fills when it lies inside the REST window; a day older than the window stays "
                    "missing from the store)"
                ) from exc
            except (ConfigError, rolling.RollingError, OSError) as exc:
                raise _abort(f"{prefix} {rolling.ROLLING_SET}: {exc}") from exc
            canonical_name = f"{rolling.ROLLING_SET} as of {line.day} ({line.sha256[:12]})"
            source = f"canonical {canonical_name}"
        try:
            report = seed_store(store_dir, canonical_dir, canonical_name=canonical_name)
        except EngineError as exc:
            raise _abort(str(exc)) from exc
    typer.echo(f"seeded {store_dir}: {source} + REST gap-fill; seam QA per pair x grid:")
    typer.echo(f"{'pair':<6} {'grid':>5} {'overlap_bars':>12} {'appended':>9} {'replaced':>9}")
    for entry in report.entries:
        typer.echo(
            f"{entry.pair:<6} {entry.interval:>5} {entry.overlap_bars:>12} {entry.appended:>9} {entry.replaced_tail_rows:>9}"
        )
    appended = sum(entry.appended for entry in report.entries)
    replaced = sum(entry.replaced_tail_rows for entry in report.entries)
    typer.echo(
        f"{len(report.entries)} series passed seam QA; appended {appended} bar(s), replaced {replaced} divergent tail row(s)"
    )


# --- the run and its telemetry --------------------------------------------------------------------


class _CycleGauges:
    """The engine's cumulative gauge/counter state (spec 00069 D5): `run()` builds one on the SAME
    registry the exporter serves, then installs `.update` as `cycle.py`'s metrics sink, called after
    every cycle whether it succeeded or failed. `cycle_success`, `cycle_duration` and `active_sleeves`
    are registered lazily -- an absent series is honest where a published 0 would be a claim."""

    def __init__(self, registry) -> None:
        self._registry = registry
        self.target_weight = Gauge(
            "zcrypto_engine_target_weight", "Latest per-asset target portfolio weight.", ["asset"], registry=registry
        )
        self._last_weight_assets: set[str] = set()  # last cycle's label set, so a dropped asset can be `.remove()`d
        self.orders_total = Counter(
            "zcrypto_engine_orders_total", "Intended orders emitted, across every cycle.", registry=registry
        )
        # Intent-prefixed on purpose (T0121): the §10 whole-book limits bind on the INTENT book, the
        # one this cycle just built, not on anything the executor did with it.
        self.limit_bound = Counter(
            "zcrypto_engine_limit_bound_total", "Cycles where a book-level limit changed the intended book.", registry=registry
        )
        # A Gauge, not a Counter: the pinned name (spec 00069 D5) carries no `_total` suffix and
        # `Counter` would silently add one, while `Gauge` exposes exactly the name given and `.inc()`
        # still makes it cumulative. It carries only counter SEMANTICS, though -- `rate()`/`increase()`
        # are undefined over it, and a restart drops it to 0 with no reset marker.
        self.order_notional_eur = Gauge(
            "zcrypto_engine_order_notional_eur", "Intended order notional (EUR), summed across every cycle.", registry=registry
        )
        self.cycle_success: Gauge | None = None  # lazy -- see seed_cycle_success
        self.cycle_completed_at = Gauge(
            "zcrypto_engine_cycle_completed_at_seconds", "Unix timestamp the most recent cycle completed at.", registry=registry
        )
        # Lazy, and deliberately not seeded from the journal either, unlike `cycle_completed_at`: the
        # artifact does carry the endpoints, but a previous process's duration is not this process's,
        # so `update()` is the only place it is honestly known.
        self.cycle_duration: Gauge | None = None
        self.sleeve_gross = Gauge(
            "zcrypto_engine_sleeve_gross",
            "Latest per-sleeve gross exposure (sum of absolute target weights).",
            ["sleeve"],
            registry=registry,
        )
        # Lazy, unlike the LABELLED `sleeve_gross` above, which publishes nothing until `.labels()`
        # is first called: this one is unlabelled, so registering it eagerly would publish 0.0 from
        # process start -- "no sleeve is carrying exposure" is a claim, and it would be the baseline
        # the composition-changed alert reads the first real cycle against.
        self.active_sleeves: Gauge | None = None

    def seed_cycle_success(self, success: bool) -> None:
        """Register (if not already) and set `zcrypto_engine_cycle_success` (spec 00069 D5) -- called
        at startup from the newest journal artifact's outcome, and from `update()` after every cycle.
        Left UNREGISTERED until a value is actually known: a fresh `Gauge` reads 0.0, which would
        claim "the last cycle failed" for the up-to-4h until the next one."""
        if self.cycle_success is None:
            self.cycle_success = Gauge(
                "zcrypto_engine_cycle_success", "1 if the most recent cycle succeeded, else 0.", registry=self._registry
            )
        self.cycle_success.set(1.0 if success else 0.0)

    def update(self, result: CycleResult, completed_at: datetime, duration_seconds: float) -> None:
        self.seed_cycle_success(result.status == "success")
        self.cycle_completed_at.set(completed_at.timestamp())
        if self.cycle_duration is None:
            self.cycle_duration = Gauge(
                "zcrypto_engine_cycle_duration_seconds",
                "Wall time the most recent cycle took, in seconds.",
                registry=self._registry,
            )
        self.cycle_duration.set(duration_seconds)
        if result.targets is not None:
            for asset, weight in result.targets.items():
                self.target_weight.labels(asset=asset).set(weight)
            # Retire assets that left the target set -- a label left behind publishes its last value for the life of the process.
            # `remove()`, not `set(0)`: a zero weight and a not-in-the-book asset are different states and the executor must tell
            # them apart.
            for asset in self._last_weight_assets - set(result.targets):
                self.target_weight.remove(asset)
            self._last_weight_assets = set(result.targets)
        if result.orders is not None:
            self.orders_total.inc(len(result.orders))
            self.order_notional_eur.inc(sum(order["notional_eur"] for order in result.orders))
        # Truthiness, so `None` -- a failed cycle, which ran no build and therefore has no answer --
        # counts as no bind rather than as one.
        if result.limit_bound:
            self.limit_bound.inc()
        if result.sleeve_gross is not None:  # None on a failed cycle: no build ran, so leave both as they were
            for sleeve, gross in result.sleeve_gross.items():
                self.sleeve_gross.labels(sleeve=sleeve).set(gross)
            if self.active_sleeves is None:
                self.active_sleeves = Gauge(
                    "zcrypto_engine_active_sleeves",
                    "Number of sleeves with non-zero gross in the most recent cycle.",
                    registry=self._registry,
                )
            self.active_sleeves.set(sum(1 for gross in result.sleeve_gross.values() if gross > 0.0))


class _ExecGauges:
    """The execution envelope's published state, updated at every gate evaluation: the boundary sink's, the executor's on its
    tick while a plan runs, at `on_boundary`, and its idle refresh once a minute, so a control file moved by hand reaches the
    board within that minute; the heartbeat, `last_evaluation`, moves at all of those but the refresh and `on_boundary`, so it
    stays the boundary path's; `gate_level` moves at all of those but the sink's (`update`'s `level`), a boundary's level being
    `on_boundary`'s with the executor's holds folded in, and at `run()`'s startup evaluation, whose bare level the restart
    hold keeps at reduce-only or below until the executor's first evaluation.
    `gate_level` and the presence gauges
    are eager and seeded at 0 -- "nothing may be submitted" is true before anything is evaluated -- and `run()` evaluates once at
    startup so none sits at that default: a `kill_tripped` reading 0 beside an existing kill file is a false statement.
    `last_evaluation` is lazy: the staleness alert reads it, and a seeded 0 would claim the epoch and page every fresh process."""

    def __init__(self, registry) -> None:
        self._registry = registry
        self.gate_level = Gauge(
            "zcrypto_exec_gate_level",
            "What the engine may submit right now: 0 = nothing, 1 = reducing orders only, 2 = anything.",
            registry=registry,
        )
        self.armed = Gauge(
            "zcrypto_exec_armed",
            "Whether both arming keys are present (the config flag and the arm file on the host).",
            registry=registry,
        )
        self.kill_tripped = Gauge("zcrypto_exec_kill_tripped", "Whether the kill switch file is present.", registry=registry)
        self.restart_hold = Gauge(
            "zcrypto_exec_restart_hold",
            "Whether this process is still held at reducing-only after a restart.",
            registry=registry,
        )
        self.venue_ok = Gauge(
            "zcrypto_exec_venue_ok", "Whether the last venue reading said the exchange is online.", registry=registry
        )
        self.venue_read_failed = Gauge(
            "zcrypto_exec_venue_read_failed",
            "Whether the engine's last read of the venue's system status failed: 1 when the request failed or its"
            " answer could not be read, 0 when the exchange answered with a status of its own.",
            registry=registry,
        )
        # The envelope's heartbeat, the series that answers "is the boundary path still evaluating the gate": it moves at startup,
        # in the boundary sink, on a running plan's evaluations and on a kill trip's, and the idle refresh moves the six readings
        # and leaves it alone (`update`'s `heartbeat`). An age gauge was rejected: evaluations are a minute apart while idle and the
        # snapshot bound is 30 s, so every one re-reads and the age would publish ~0 forever -- a constant in measurement's clothes.
        self.last_evaluation: Gauge | None = None

    def update(self, verdict: GateVerdict, *, evaluated_at: datetime, heartbeat: bool = True, level: bool = True) -> None:
        """`heartbeat` False publishes the six readings and leaves `last_evaluation` where it was: the executor's idle
        refresh and its boundary re-journal, neither of them the sink's, so the staleness rule keeps watching the sink and
        the exec record it writes before it. `level` False leaves `gate_level` where it was: the boundary sink's call, whose
        verdict is the gate's bare one, the boundary's level being `on_boundary`'s, with the executor's own holds folded in
        (`_fold_holds`)."""
        i = verdict.inputs
        if level:
            self.gate_level.set(LEVEL_CODE[verdict.level])
        self.armed.set(1 if verdict.armed else 0)
        self.kill_tripped.set(1 if i["kill_file"] else 0)
        self.restart_hold.set(1 if i["restart_hold"] else 0)
        self.venue_ok.set(1 if i["venue_status"] == "online" else 0)
        # The two words `read_system_status` (cli/engine/venue.py) and the gate's own fallback mint for a failed read;
        # every other word is the venue's own answer, a maintenance among them.
        self.venue_read_failed.set(1 if i["venue_status"] in ("unreachable", "unreadable") else 0)
        if not heartbeat:
            return
        if self.last_evaluation is None:
            self.last_evaluation = Gauge(
                "zcrypto_exec_last_evaluation_timestamp_seconds",
                "Unix timestamp the execution gate was last evaluated at startup, in the boundary sink, on a running plan's"
                " evaluations or on a kill trip's; the idle refresh moves the other six gate gauges and leaves this one.",
                registry=self._registry,
            )
        self.last_evaluation.set(evaluated_at.timestamp())


# Every outcome `cli/engine/executor.py`'s `_inc_order` can emit, pinned against that module's own
# call sites by tests/test_engine_metrics.py. `ambiguous` must never be folded into `refused`:
# "refused" asserts that no order exists, and after a submission whose venue outcome was never
# established that claim is unavailable.
_EXEC_ORDER_OUTCOMES = (
    "submitted",
    "accepted",
    "rejected",
    "venue_canceled",
    "canceled",
    "filled",
    "refused",
    "ambiguous",
    "carried",
)
# Every name the venue's own `LiquiditySide` can produce, lower-cased -- pinned against the real enum
# by tests/test_engine_metrics.py rather than derived here, since importing nautilus-trader at module
# level would put ~1 s on `zcrypto --help`. `no_liquidity_side` is deliberate and pre-registered: a
# fill the venue did not attribute is still a fill, and counting it as taker would fake the split.
_EXEC_LIQUIDITY_SIDES = ("maker", "taker", "no_liquidity_side")
# Every disposition `cli/engine/executor.py`'s `_inc_external` can emit, pinned against that module's
# own call sites by tests/test_engine_metrics.py.
_EXEC_EXTERNAL_DISPOSITIONS = ("matched", "unmatched")
# The ten model EUR legs the gap is published for, restated from BASKET rather than imported from the executor, whose
# module import would put nautilus-trader on `zcrypto --help`; tests/test_engine_metrics.py pins it to the executor's
# `_SPOT_SYMBOL_BY_BASE`. A symbol outside it publishes nothing: the series budget counts these ten.
_EXEC_GAP_SYMBOLS = tuple(symbol for symbol in BASKET if symbol.endswith("/EUR"))


class _ExecutionMetrics:
    """What the executor did, not `_ExecGauges`' what it was ALLOWED to do; on telemetry hooks that cannot alter or stop a
    submission. Counter label children are eager: a Counter's zero is a MEASURED fact where a Gauge's would be an unmeasured claim,
    and a series born at the first rejection gives `rate()` no baseline. `realized_pnl` is a Gauge because realized PnL falls, eager
    at 0, never seeded from disk: a restart mid-probe reads 0 until the next fill, accepted because probe windows are attended."""

    def __init__(self, registry) -> None:
        self._registry = registry
        self.orders = Counter("zcrypto_exec_orders_total", "Executor orders by outcome.", ["outcome"], registry=registry)
        self.fills = Counter("zcrypto_exec_fills_total", "Order fills by liquidity side.", ["liquidity"], registry=registry)
        self.fees = Counter("zcrypto_exec_fees_eur_total", "Trading fees paid, in EUR.", registry=registry)
        self.position = Gauge(
            "zcrypto_exec_position", "Net position quantity by symbol, in base units.", ["symbol"], registry=registry
        )
        self.resting_order_age = Gauge(
            "zcrypto_exec_resting_order_age_seconds",
            "How long the engine's current resting order has been at the venue, in seconds, by plan "
            "mode; zero when none rests. This is the engine's own belief, not a venue read: if a "
            "cancel could not reach the venue the engine gives up on the order and this reads zero "
            "while it may still rest at Kraken. Nothing is published while the engine is down.",
            ["mode"],
            registry=registry,
        )
        self.realized_pnl = Gauge("zcrypto_exec_realized_pnl_eur", "Realized profit and loss, in EUR.", registry=registry)
        self.external_events = Counter(
            "zcrypto_exec_external_events_total",
            "Order events arriving on the external strategy topic, by disposition: matched means the "
            "event belonged to a restart-adopted order this engine's ledger vouches for; unmatched "
            "means it belonged to no such order -- the account owner's own hand settle, activity "
            "nobody sanctioned, or a fill on an order the startup pass could not see.",
            ["disposition"],
            registry=registry,
        )
        # Registered on first use: every value this gauge can take means something, so a series that
        # existed before the first boundary was scored could only publish 0 -- a code outside that
        # alphabet, read as a legitimate verdict rather than as "nothing has been scored yet".
        self.tracking_state: Gauge | None = None
        # Eager on the ten legs, unlike the position's lazy children: the help text names the 0 a leg reads before the
        # first draft.
        self.gap_eur = Gauge(
            "zcrypto_exec_gap_eur",
            "The EUR gap per model leg, target minus held: the draft's delta at each boundary, and for a leg the boundary's "
            "plan ran, that delta less the filled quantity valued at the cycle's close, from its intent's end. 0 until the "
            "first boundary drafts.",
            ["symbol"],
            registry=registry,
        )
        # Registered on first use, as `tracking_state` is: a seeded 0 equity reads as a total loss beside any
        # high-water mark, and a seeded 0 drawdown as a measured one.
        self.equity_eur: Gauge | None = None
        self.drawdown_bps: Gauge | None = None
        # Registered on first use, as `tracking_state` is: the series at 0 then says a read ran.
        self.reconciliation_positions: Gauge | None = None
        self.watchdog_frozen = Gauge(
            "zcrypto_exec_watchdog_frozen",
            "Whether the stale-socket watchdog holds the loop frozen: 1 = a venue socket stayed down past its grace, so no "
            "new intent starts until the sockets are back and the re-read pass has run; 0 = not frozen.",
            registry=registry,
        )
        # Eager at 0, so a restarted engine publishes 0 ahead of its first boundary's write: without those samples, a
        # series new to the not-drafted rule's `min_over_time` window would page ten minutes after one undrafted boundary.
        self.boundary_not_drafted = Gauge(
            "zcrypto_exec_boundary_not_drafted",
            "Whether the newest boundary drafted nothing: 1 from the write of an accumulation record whose status is not "
            "ok until the next ok record's; 0 otherwise, and at start.",
            registry=registry,
        )
        for outcome in _EXEC_ORDER_OUTCOMES:
            self.orders.labels(outcome=outcome)
        for liquidity in _EXEC_LIQUIDITY_SIDES:
            self.fills.labels(liquidity=liquidity)
        for disposition in _EXEC_EXTERNAL_DISPOSITIONS:
            self.external_events.labels(disposition=disposition)
        for symbol in _EXEC_GAP_SYMBOLS:
            self.gap_eur.labels(symbol=symbol)

    def inc_order(self, outcome: str) -> None:
        self.orders.labels(outcome=outcome).inc()

    def set_resting_age(self, mode: str, seconds: float) -> None:
        self.resting_order_age.labels(mode=mode).set(seconds)

    def inc_external(self, disposition: str) -> None:
        self.external_events.labels(disposition=disposition).inc()

    def inc_fill(self, liquidity: str, fee_eur: float | None) -> None:
        """`fee_eur is None` means the caller could not denominate the commission in EUR. The fill
        still counts -- it happened -- and the fee does not: this total is EUR by name, and adding a
        differently-denominated commission to it would produce a number with no unit."""
        self.fills.labels(liquidity=liquidity).inc()
        if fee_eur is not None:
            self.fees.inc(fee_eur)

    def set_position(self, symbol: str, qty: float) -> None:
        self.position.labels(symbol=symbol).set(qty)

    def set_reconciliation_positions(self, count: int) -> None:
        if self.reconciliation_positions is None:
            self.reconciliation_positions = Gauge(
                "zcrypto_exec_reconciliation_positions",
                "Open positions holding an order nautilus's reconciliation minted.",
                registry=self._registry,
            )
        self.reconciliation_positions.set(count)

    def set_realized(self, value: float) -> None:
        self.realized_pnl.set(value)

    def set_tracking_state(self, state: int) -> None:
        """What the last 4-hourly boundary decided about the most recently closed week. The help text
        carries the whole alphabet because this gauge is read on a board, where a bare number means nothing."""
        if self.tracking_state is None:
            self.tracking_state = Gauge(
                "zcrypto_exec_tracking_state",
                "The most recently closed week's tracking-error verdict: 1 = no band is configured, "
                "so nothing is measured against one; 2 = the week could not be scored; 3 = the week's "
                "mean drift is inside the band; 4 = it is outside the band and the kill switch latched.",
                registry=self._registry,
            )
        self.tracking_state.set(state)

    def set_gap(self, symbol: str, eur: float) -> None:
        if symbol in _EXEC_GAP_SYMBOLS:
            self.gap_eur.labels(symbol=symbol).set(eur)

    def set_equity(self, value: float) -> None:
        if self.equity_eur is None:
            self.equity_eur = Gauge(
                "zcrypto_exec_equity_eur",
                "The account's equity in EUR at each boundary: the spot EUR row and EUR.M, and the ten model coins "
                "it holds, spot and earn-coded, marked at the cycle's closes.",
                registry=self._registry,
            )
        self.equity_eur.set(value)

    def set_drawdown(self, bps: float) -> None:
        if self.drawdown_bps is None:
            self.drawdown_bps = Gauge(
                "zcrypto_exec_drawdown_bps",
                "The fall of equity from its high-water mark, in basis points of the cycle's NAV, at each boundary.",
                registry=self._registry,
            )
        self.drawdown_bps.set(bps)

    def set_watchdog_frozen(self, flag: bool) -> None:
        self.watchdog_frozen.set(1 if flag else 0)

    def set_boundary_not_drafted(self, flag: bool) -> None:
        self.boundary_not_drafted.set(1 if flag else 0)


class _VenueGauges:
    """The venue-truth family (spec 00089 D6), updated when `CycleResult.venue` is present, seeded at startup by
    `_seed_venue_state`: unseeded, a restart strands every gauge at its eager default until the NEXT boundary cycle, false-paging
    `zcrypto-venue-snapshot-stale`. The snapshot gauge is a TIMESTAMP: an age would freeze healthy-looking when its writer dies,
    while 0.0 reads as ancient, never a false "just now". `instruments_expected` derives from `INSTRUMENT_IDS`, never a literal."""

    def __init__(self, registry) -> None:
        self.snapshot_timestamp = Gauge(
            "zcrypto_venue_snapshot_timestamp_seconds",
            "Unix timestamp of the last successful venue-truth snapshot.",
            registry=registry,
        )
        self.instruments_loaded = Gauge(
            "zcrypto_venue_instruments_loaded",
            "Ratified instruments successfully loaded from the venue in the last snapshot.",
            registry=registry,
        )
        self.instruments_expected = Gauge(
            "zcrypto_venue_instruments_expected",
            "Ratified instruments the venue is expected to carry.",
            registry=registry,
        )
        self.instruments_expected.set(len(INSTRUMENT_IDS))
        self.concordance_failures = Gauge(
            "zcrypto_venue_concordance_failures",
            "Ratified instruments that failed runtime concordance in the last snapshot.",
            registry=registry,
        )

    def update(self, venue: dict | None) -> None:
        # None (00089 D7): no snapshot this cycle -- move NOTHING, not even the timestamp, so a dead
        # writer's last real reading keeps aging honestly instead of being masked by a fresh update.
        if venue is None:
            return
        self.snapshot_timestamp.set(datetime.fromisoformat(venue["snapshot_at"]).timestamp())
        self.instruments_loaded.set(venue["loaded"])
        self.instruments_expected.set(venue["expected"])
        self.concordance_failures.set(venue["failures"])


def _seed_cycle_state(journal_dir: Path) -> tuple[datetime, bool | None]:
    """The startup seed for `zcrypto_engine_cycle_completed_at_seconds` and `zcrypto_engine_cycle_success` (spec 00069 D5):
    the newest journal artifact's own `completed_at` and outcome, a failed-cycle sidecar scoring False, so a routine restart
    leaves neither series false-firing. Falls back to process start on a journal holding nothing yet, where the success half
    has no honest answer at all and comes back None -- the caller must then leave that gauge UNREGISTERED."""
    newest: tuple[datetime, bool] | None = None
    for _, path in _journal_artifacts(journal_dir, "*", "cycle-*.json"):
        try:
            record = from_json(path.read_text())
        except EngineJournalError:
            continue
        if newest is None or record.completed_at > newest[0]:
            newest = (record.completed_at, True)
    for boundary, path in _journal_artifacts(journal_dir, "*", "failed-cycle-*.json"):
        _, completed_at, _ = _sidecar_fields(boundary, path)
        if newest is None or completed_at > newest[0]:
            newest = (completed_at, False)
    return newest if newest is not None else (_utc_now(), None)


def _seed_completed_at(journal_dir: Path) -> datetime:
    return _seed_cycle_state(journal_dir)[0]


def _seed_venue_state(journal_dir: Path) -> dict | None:
    """The startup seed for `_VenueGauges` (spec 00089 D6): the newest `venue-<HH>.json` whose `status` is `"ok"`, in the shape
    `CycleResult.venue` carries, or None when the journal holds no readable `ok` record yet; an `"error"` record is skipped, never
    treated as newer, so the last REAL snapshot keeps aging honestly. No try/except of its own, and `validate_venue_record` runs
    BEFORE `status` is read (T0140 D9): a record that fails it propagates to the caller's guard, which owns telemetry isolation."""
    from cli.engine.venueledger import read_venue_record, validate_venue_record

    newest: tuple[datetime, dict] | None = None
    for _, path in _journal_artifacts(journal_dir, "*", "venue-*.json"):
        doc = read_venue_record(path)
        validate_venue_record(doc)
        if doc.get("status") != "ok":
            continue
        cycle_ts = datetime.fromisoformat(doc["cycle_ts"])
        if newest is None or cycle_ts > newest[0]:
            newest = (cycle_ts, doc)
    if newest is None:
        return None
    doc = newest[1]
    return {
        "loaded": len(doc["state"]["instruments"]),
        "expected": len(INSTRUMENT_IDS),
        "failures": len(doc["concordance"]["failures"]),
        "snapshot_at": doc["state"]["snapshot_at"],
    }


def _seed_exec_positions(journal_dir: Path) -> dict[str, float] | None:
    """The startup seed for the symbol-labelled positions gauge: the newest `venue-<HH>.json` that is
    both `"ok"` and `schema_version == 2`, carried forward through every `fill` line the `exec-*.json`
    rows stamp after its `state.snapshot_at`, the event's `qty` signed by the row's side under its
    symbol. The basis is the Cache's, the gauge's own: a `reconciled` line is a repair the Cache took at a
    restart ahead of a catch-up record's snapshot, or never, so folding it would count a catch-up
    restart's fill twice; and a fill credited below its quantity still moved the Cache by `qty`. A symbol
    within `FLAT_TOLERANCE` of zero reads 0.0, since the dark-with-exposure rule reads a float residue as
    exposure. The fold is the gauge's reading until the first tick settles it from the venue's holdings,
    and its fallback when that read fails. A base-keyed v1 record is skipped even when `"ok"`, never
    coerced, because it cannot honestly produce a symbol label. Same no-try/except and
    validate-before-`status` contract as `_seed_venue_state`, the exec records under it too."""
    from cli.engine.execledger import FLAT_TOLERANCE, read_exec_record, validate_exec_record
    from cli.engine.venueledger import read_venue_record, validate_venue_record

    newest: tuple[datetime, dict] | None = None
    for _, path in _journal_artifacts(journal_dir, "*", "venue-*.json"):
        doc = read_venue_record(path)
        validate_venue_record(doc)
        if doc.get("status") != "ok" or doc.get("schema_version") != 2:
            continue
        cycle_ts = datetime.fromisoformat(doc["cycle_ts"])
        if newest is None or cycle_ts > newest[0]:
            newest = (cycle_ts, doc)
    if newest is None:
        return None
    positions = dict(newest[1]["state"]["positions"])
    snapshot_at = datetime.fromisoformat(newest[1]["state"]["snapshot_at"])
    for _, path in _journal_artifacts(journal_dir, "*", "exec-*.json"):
        doc = read_exec_record(path)
        validate_exec_record(doc)
        for row in doc["submitted"]:
            for event in row["events"]:
                if event.get("event") != "fill" or datetime.fromisoformat(event["at"]) <= snapshot_at:
                    continue
                moved = float(event["qty"])
                symbol = row["intent"]["symbol"]
                positions[symbol] = positions.get(symbol, 0.0) + (moved if row["intent"]["side"] == "buy" else -moved)
    return {symbol: 0.0 if abs(qty) <= FLAT_TOLERANCE else qty for symbol, qty in positions.items()}


def _make_exec_sink(gate, journal_dir: Path, cycle_gauges, exec_gauges, venue_gauges):
    """`run()`'s per-cycle metrics sink, at module level rather than inline so a test can reach the closure and prove the ORDER
    inside it: a failing ledger write starves the heartbeat rather than being masked by a gauge that keeps ticking -- the
    executor's idle refresh included, which publishes with `heartbeat` False."""

    def _sink(result, completed_at, duration_seconds):
        # The ledger is a forensic artifact, not a metric: compute the verdict and write it before
        # either gauge group is touched, so a raising gauge update can never cost this cycle's record.
        verdict = gate.evaluate(completed_at)
        write_exec_record(journal_dir, result.cycle_ts, verdict, evaluated_at=completed_at)
        if cycle_gauges is not None:
            cycle_gauges.update(result, completed_at, duration_seconds)
        if exec_gauges is not None:
            exec_gauges.update(verdict, evaluated_at=completed_at, level=False)
        if venue_gauges is not None:
            venue_gauges.update(result.venue)

    return _sink


@engine_app.command()
def run() -> None:
    """Run the shadow node in the foreground (the soak's systemd user service runs this).
    Fails fast on a missing zcrypto.toml (when ZCRYPTO_REQUIRE_CONFIG is set) or a missing/empty
    store -- a node without them is always misconfigured, never a healthy default."""
    if os.environ.get("ZCRYPTO_REQUIRE_CONFIG") and not Path("zcrypto.toml").exists():
        raise _abort(
            "ZCRYPTO_REQUIRE_CONFIG is set but no zcrypto.toml exists in the working directory -- a default-config "
            "node (exec off, journal under the CWD) would run indistinguishably from a healthy one; fix the bind-mount"
        )
    config = _load_engine_config()
    # Every start latches reduce-only. Deliberately unconditional: an engine that has just come
    # up must not be able to widen its own permission.
    write_restart_hold(config.journal_dir.parent, _utc_now())
    # Membership, not a glob: `refresh_store` reads every BASKET leg on both grids at each boundary,
    # so a glob over one quote directory passes on a store missing exactly the legs a widening added.
    missing = [
        f"{symbol}@{interval}"
        for symbol in BASKET
        for interval in GRID_INTERVALS
        if not _store_path(config.store_dir, symbol, interval).exists()
    ]
    if missing:
        raise _abort(
            f"store_dir {config.store_dir} is missing {len(missing)} of the {len(BASKET) * len(GRID_INTERVALS)} "
            f"basket series a cycle reads: {', '.join(missing)} -- a node without a complete store is always "
            f"misconfigured; fix the bind-mount, or have the converge deliver the store, whose copy runs for an absent "
            f"store alone: {_HOST_REDELIVERY}"
        )
    logger.info(
        "engine run: exec_enabled=%s, store_dir=%s, journal_dir=%s", config.exec_enabled, config.store_dir, config.journal_dir
    )

    # Opt-in exporter (spec 00069 D5): unset ZCRYPTO_METRICS_PORT means no server, no gauges --
    # but the sink and the execution ledger are installed regardless (see below).
    port = metrics_port_from_env()
    registry = None
    cycle_gauges = None
    venue_gauges = None
    if port is not None:
        registry = build_registry()
        # Startup seeding reads arbitrary on-disk journal artifacts and can raise OUTSIDE
        # EngineJournalError (a PermissionError, a naive/aware comparison): telemetry may never kill
        # the engine daemon (spec 00069 D5), so serve process metrics regardless.
        try:
            cycle_gauges = _CycleGauges(registry)
            completed_at, success = _seed_cycle_state(config.journal_dir)
            cycle_gauges.cycle_completed_at.set(completed_at.timestamp())
            if success is not None:  # None => empty/unreadable journal -- leave cycle_success absent
                cycle_gauges.seed_cycle_success(success)
        except Exception:
            logger.exception("engine metrics setup failed -- continuing with process metrics only")
        # Its own guard, isolated from the cycle seed above (spec 00089 D6): an unreadable or absent
        # venue-<HH>.json must never prevent the engine from starting.
        try:
            venue_gauges = _VenueGauges(registry)
            seed = _seed_venue_state(config.journal_dir)
            if seed is not None:  # None => no readable "ok" record yet -- leave every gauge eager
                venue_gauges.update(seed)
        except Exception:
            logger.exception("venue metrics setup failed -- continuing with process metrics only")
        start_metrics_server(port, registry)

    # Built regardless of telemetry: the ledger is a forensic artifact, not a metric. `venue_reader`
    # is passed explicitly so a test can substitute this module's `read_system_status`.
    gate = ExecutionGate(armed_in_config=config.exec_armed, state_dir=config.journal_dir.parent, venue_reader=read_system_status)
    exec_gauges = _ExecGauges(registry) if registry is not None else None

    exec_metrics = None
    if registry is not None:
        # Its own isolation guard, the `_VenueGauges` pattern. The families are registered BEFORE the
        # seed, so a failed seed costs the starting values, never the series.
        try:
            exec_metrics = _ExecutionMetrics(registry)
            positions = _seed_exec_positions(config.journal_dir)
            if positions is not None:  # None => no readable v2 "ok" record yet -- publish no symbol
                for symbol, qty in positions.items():
                    exec_metrics.position.labels(symbol=symbol).set(qty)
        except Exception:
            logger.exception("execution metrics setup failed -- continuing without them")

    set_metrics_sink(_make_exec_sink(gate, config.journal_dir, cycle_gauges, exec_gauges, venue_gauges))

    # Lazy: cli.engine.executor imports nautilus-trader (~1 s); `zcrypto --help` must never pay it.
    from cli.engine import executor

    # Installed whether or not the exporter is on -- with both hooks None when it is off, which is
    # exactly what the executor's own None-safe wrappers expect.
    executor.set_executor_hooks(
        publish_verdict=(exec_gauges.update if exec_gauges is not None else None),
        metrics=exec_metrics,
    )

    # One evaluation at startup so no latch gauge sits at its seeded default, inside the sink's isolation.
    if exec_gauges is not None:
        try:
            now = _utc_now()
            exec_gauges.update(gate.evaluate(now), evaluated_at=now)
        except Exception:  # noqa: BLE001 -- telemetry must never prevent the engine from starting
            logger.exception("startup execution-gate evaluation failed")

    # Lazy: cli.engine.node imports nautilus-trader (~1 s); `zcrypto --help` must never pay it.
    from cli.engine.node import build_shadow_node

    node = build_shadow_node(config)
    # The only thing arming faulthandler (nothing else sets PYTHONFAULTHANDLER): without it a native abort (a Rust panic, the pyo3
    # unsendable assertion) kills the engine with exit 134 and NOTHING on stderr. `disable()` first: `enable()` installs the
    # fatal-signal handlers only while faulthandler considers itself disabled. `file=2` so the dump reaches fd 2; the default
    # `sys.stderr` form raises with no `fileno()`, which after `disable()` leaves the engine unarmed; an fd cannot fail that way.
    faulthandler.disable()
    faulthandler.enable(file=2)
    logger.info("shadow node starting (exec_enabled=%s, journal_dir=%s)", config.exec_enabled, config.journal_dir)
    # `node.run()` returns on a clean shutdown and RAISES on a start it cannot complete -- a client that never connects, a
    # startup reconciliation that never finishes. Nothing here may catch that raise: the node has already stopped by the
    # time it escapes, `cli/__main__.py` logs it at ERROR and compose's restart policy is the recovery, and a swallowed
    # start failure is a live-looking node that will never trade. The one raise caught is no failed start: under
    # `RETAIN_UNRESOLVED` the library raises `_RECOVERY_INCOMPLETE` out of a stop that completed beside a submission the
    # venue never answered, a clean stop.
    try:
        node.run()
    except RuntimeError as exc:
        if not str(exc).startswith(_RECOVERY_INCOMPLETE):
            raise
        logger.warning("the node stopped beside a submission the venue never answered -- %s", exc)
    finally:
        node.dispose()


# --- the cycle ------------------------------------------------------------------------------------


def _echo_cycle_result(result: CycleResult) -> None:
    typer.echo(f"cycle {result.cycle_ts.isoformat()}: {result.status}")
    if result.status == "success":
        typer.echo(f"  record: {result.record_path}")
        for asset in sorted(result.targets):
            typer.echo(f"  target {asset}: {result.targets[asset]:+.6f}")
        if result.orders:
            for order in result.orders:
                typer.echo(
                    f"  order: {order['side']} {order['quantity']:.8f} {order['asset']} "
                    f"(~{order['notional_eur']:.2f} EUR @ {order['price']})"
                )
        else:
            typer.echo("  orders: none (targets unchanged vs the previous journaled cycle)")
    else:
        typer.echo(f"  sidecar: {result.sidecar_path}")
        typer.echo(f"  reason: {result.reason} ({', '.join(result.offending_pairs)})")


@engine_app.command()
def cycle(
    at: Optional[str] = typer.Option(
        None,
        "--at",
        help="Run the cycle at this aware ISO-8601 timestamp, exactly on the 4h grid (00/04/08/12/16/20 UTC). "
        "Defaults to the most recent elapsed boundary.",
    ),
    replace: bool = typer.Option(
        False,
        "--replace",
        help="Delete the boundary's existing record/sidecar and snapshots, then re-run it. Without this flag an "
        "already-journaled boundary is refused.",
    ),
) -> None:
    """Run one shadow cycle manually; exits non-zero when the cycle fails (sidecar written)."""
    config = _load_engine_config()
    if at is None:
        # Lazy: cli.engine.node imports nautilus-trader (~1 s); `zcrypto --help` must never pay it.
        from cli.engine.node import most_recent_boundary

        boundary = most_recent_boundary(_utc_now())
    else:
        boundary = _parse_at(at)

    day_dir = config.journal_dir / f"{boundary:%Y-%m-%d}"
    existing = [
        path for path in (day_dir / f"cycle-{boundary:%H}.json", day_dir / f"failed-cycle-{boundary:%H}.json") if path.exists()
    ]
    if existing and not replace:
        raise _abort(
            f"{boundary.isoformat()} is already journaled ({', '.join(str(p) for p in existing)}) -- "
            "pass --replace to overwrite; journaled soak evidence is never silently clobbered"
        )
    if replace:
        for path in existing:
            path.unlink()
        snapshots_dir = day_dir / "snapshots" / f"cycle-{boundary:%H}"
        if snapshots_dir.exists():
            shutil.rmtree(snapshots_dir)
        if existing:
            logger.warning("cycle --replace: deleted %s's journaled artifact(s) before re-running", boundary.isoformat())

    try:
        result = run_cycle(boundary, config=config)
    except EngineError as exc:
        raise _abort(str(exc)) from exc
    _echo_cycle_result(result)
    if result.status != "success":
        raise typer.Exit(code=1)


# --- the reports ----------------------------------------------------------------------------------


@engine_app.command()
def replay(
    date: Optional[str] = typer.Option(
        None, "--date", help="Replay only this UTC day's journaled cycles (YYYY-MM-DD). Defaults to every journaled day."
    ),
    path: str = typer.Option("fast", "--path", help="Builder path: 'fast' (default) or 'verified' (the daily oracle spot replay)."),
    journal_dir: Optional[Path] = typer.Option(
        None, "--journal-dir", help="Journal root to read instead of the configured journal_dir (e.g. a pulled VPS journal)."
    ),
) -> None:
    """Replay journaled success cycles through the builder and compare targets against the record;
    mismatches and validation failures are classified (never crash the sweep) and exit non-zero."""
    if path not in ("fast", "verified"):
        raise _abort(f"--path must be 'fast' or 'verified', got {path!r}")
    if date is not None:
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError as exc:
            raise _abort(f"--date {date!r} is not a YYYY-MM-DD date") from exc
    config = _load_engine_config()
    journal_root = journal_dir if journal_dir is not None else config.journal_dir
    pattern = date if date is not None else "*"
    reader = _snapshot_reader(journal_root)

    records = _journal_artifacts(journal_root, pattern, "cycle-*.json")
    sidecars = _journal_artifacts(journal_root, pattern, "failed-cycle-*.json")
    if not records and not sidecars:
        typer.echo("no journaled cycles found")
        return

    ok = mismatches = validation_failures = 0
    for boundary, record_path in records:
        try:
            record = from_json(record_path.read_text())
            replayed = replay_cycle(record, reader, path=path)
        except HashMismatchError as exc:
            mismatches += 1
            typer.echo(f"{boundary.isoformat()}  MISMATCH (corrupt evidence): {exc}")
            continue
        except EngineJournalError as exc:
            validation_failures += 1
            typer.echo(f"{boundary.isoformat()}  VALIDATION-FAILED: {exc}")
            continue
        verdict = compare_targets(record.final_targets, replayed)
        if verdict.passed:
            ok += 1
            typer.echo(f"{boundary.isoformat()}  ok (worst |diff| {verdict.worst_abs_diff:.2e})")
        else:
            mismatches += 1
            detail = (
                "structural (asset sets differ)"
                if verdict.structural_mismatch
                else f"worst {verdict.worst_asset} |diff| {verdict.worst_abs_diff:.2e}"
            )
            typer.echo(f"{boundary.isoformat()}  MISMATCH: {detail}")
    for boundary, sidecar_path in sidecars:
        _, _, reason = _sidecar_fields(boundary, sidecar_path)
        typer.echo(f"{boundary.isoformat()}  failed cycle ({reason})")

    typer.echo(
        f"replayed {len(records)} success record(s) via the {path} path: {ok} ok, {mismatches} mismatch(es), "
        f"{validation_failures} validation failure(s); {len(sidecars)} failed cycle(s) (sidecars)"
    )
    if mismatches or validation_failures:
        raise typer.Exit(code=1)


@engine_app.command()
def report(
    journal_dir: Optional[Path] = typer.Option(
        None, "--journal-dir", help="Journal root to read instead of the configured journal_dir (e.g. a pulled VPS journal)."
    ),
) -> None:
    """Evaluate the ratified >= 14-clean-day gate over the whole journal (replay-on-demand, fast
    path): streak length, gate status, and the most recent failure."""
    config = _load_engine_config()
    journal_root = journal_dir if journal_dir is not None else config.journal_dir
    now = _utc_now()
    entries, counts, _, _ = _evaluate_journal(journal_root, cache_path=None, slice_index=None, now=now)

    try:
        status = evaluate_gate(entries, now=now)
    except EngineError as exc:
        raise _abort(str(exc)) from exc

    typer.echo(
        f"{len(entries)} journaled outcome(s): {counts.replayed_ok} replayed ok, {counts.mismatches} mismatch(es), "
        f"{counts.validation_failures} validation failure(s), {counts.sidecar_count} failed cycle(s) (sidecars)"
    )
    typer.echo(f"streak: {status.streak} consecutive clean day(s)")
    typer.echo(f"gate (>= 14 clean days): {'MET' if status.gate_met else 'not met'}")
    if status.last_failure is None:
        typer.echo("last failure: none")
    else:
        typer.echo(f"last failure: {status.last_failure.cycle_ts.isoformat()} -- {status.last_failure.reason}")


@engine_app.command(name="soak-check")
def soak_check(
    journal_dir: Optional[Path] = typer.Option(
        None, "--journal-dir", help="Journal root to read instead of the configured journal_dir (e.g. a pulled VPS journal)."
    ),
    store_dir: Optional[Path] = typer.Option(
        None, "--store-dir", help="Live price store to read instead of the configured store_dir."
    ),
    canonical_dir: Path = typer.Option(
        CANONICAL_DIR,
        "--canonical-dir",
        help=(
            "Frozen canonical dataset root used to rebuild the backtest null, which is then judged over that dataset's "
            "complete-basket era only; absent skips the null and any verdict."
        ),
    ),
    registry: Path = typer.Option(
        Path("docs/reference/trial-registry.jsonl"),
        "--registry",
        help="Trial-registry JSON-lines file the instrument self-test reproduces the ratified record against.",
    ),
    fee_per_side: float = typer.Option(
        0.006, "--fee-per-side", help="Per-side cost rate applied to both the realized series and the backtest null."
    ),
    band: float = typer.Option(
        0.90, "--band", help="Two-sided outer band width used to judge each structural metric against its null distribution."
    ),
    floor: int = typer.Option(
        30,
        "--floor",
        help="Minimum scored realized bars required before any metric verdict is attempted; the scored window is the "
        "newest boundary-contiguous run of journaled cycles long enough to score it, the longest run when none is.",
    ),
    null_mode: str = typer.Option(
        "both",
        "--null",
        help="Backtest null construction(s) to judge each metric against: 'windows' (overlapping-window "
        "reference), 'block-bootstrap' (an independently resampled reference), or 'both' (judge under each "
        "and reconcile the two verdicts, surfacing any disagreement between them).",
    ),
    path: str = typer.Option(
        "fast",
        "--path",
        help="Builder path used to rebuild the backtest null and its identity self-check: 'fast' (default) or "
        "'verified' (the much slower daily oracle spot replay, for re-reading a suspicious result without editing code).",
    ),
    json_out: Optional[Path] = typer.Option(
        None, "--json", help="Write the full report payload as JSON to this path (atomic write)."
    ),
) -> None:
    """Compare the realized shadow-engine journal against its backtest null and render a soak-check
    report -- read-only decision-support, never the concordance gate or a stand-alone validation
    exercise, and it consumes no holdout budget."""
    if null_mode not in ("windows", "block-bootstrap", "both"):
        raise _abort(f"--null must be 'windows', 'block-bootstrap', or 'both', got {null_mode!r}")
    if path not in ("fast", "verified"):
        raise _abort(f"--path must be 'fast' or 'verified', got {path!r}")

    config = _load_engine_config()
    journal_root = journal_dir if journal_dir is not None else config.journal_dir
    store_root = store_dir if store_dir is not None else config.store_dir

    try:
        text, payload = soak_report(
            journal_dir=journal_root,
            store_dir=store_root,
            canonical_dir=canonical_dir,
            registry_path=registry,
            fee=fee_per_side,
            band=band,
            floor=floor,
            null_mode=null_mode,
            path=path,
        )
    # PortfolioError too, and this is the last net for it: `build_null` and `instrument_self_check` enter the
    # portfolio builders unguarded, whose front door refuses a non-finite close with a `PortfolioError`, which
    # is not an `EngineError` and so walked past `soak_report`'s own `except SoakError` and past here. The
    # identity replay enters them too but is caught a frame earlier, in `self_tests` (T0193).
    except (EngineError, PortfolioError) as exc:
        raise _abort(str(exc)) from exc

    typer.echo(text)

    if json_out is not None:
        tmp_path = json_out.with_suffix(json_out.suffix + ".tmp")
        tmp_path.write_text(json.dumps(payload, indent=2, sort_keys=True))
        os.replace(tmp_path, json_out)

    self_test = payload.get("self_test")
    if self_test is not None and self_test.get("void"):
        # A ran-and-failed instrument/identity/reconcile check means the tool itself cannot be
        # trusted -- distinct from a "no verdict" refusal, which exits 0 like any successful emit.
        raise typer.Exit(code=1)


@engine_app.command(name="gate-export")
def gate_export(
    textfile: Path = typer.Option(
        ..., "--textfile", help="Prometheus node-exporter textfile-collector path to atomically write the gate metrics to."
    ),
    journal_dir: Optional[Path] = typer.Option(
        None, "--journal-dir", help="Journal root to read instead of the configured journal_dir (e.g. a pulled VPS journal)."
    ),
    healthcheck_url: Optional[str] = typer.Option(
        None,
        "--healthcheck-url",
        help="Dead-man's-switch base URL: GET on a clean gate, GET <url>/fail otherwise. Omit to skip the ping.",
    ),
    lag_fail_seconds: float = typer.Option(
        21600.0,
        "--lag-fail-seconds",
        help="Journal-pull staleness threshold in seconds beyond which the ping counts as unclean (default 21600, 6h).",
    ),
    cache: Optional[Path] = typer.Option(
        None,
        "--cache",
        help="Incremental scoring cache path: reuse prior replay outcomes for unchanged cycles instead of "
        "re-replaying the whole journal every run. Omit for today's full replay, unchanged.",
    ),
    slice_: Optional[int] = typer.Option(
        None,
        "--slice",
        min=0,
        max=23,
        help="The re-verification rotation index for --cache: the caller's cycle counter modulo 24, so every cached cycle is "
        "re-replayed within 24 runs whatever the loop's period. Required with --cache.",
    ),
) -> None:
    """Emit the >= 14-clean-day gate as machine-readable Prometheus metrics (atomic textfile write)
    and ping an independent dead-man's-switch healthcheck. Exits 0 on a successful emit even when the
    gate has a mismatch or the journal is stale -- those are findings, reported through the metrics
    and a /fail ping -- and non-zero only on an operational failure."""
    # Together or neither: a --slice with no --cache names a rotation nothing reads, and a --cache with no --slice
    # is the clock key this replaced -- it would have to invent one, and every invented key drifts (T0198).
    if (cache is None) != (slice_ is None):
        raise typer.BadParameter("--cache and --slice go together")
    export_started = time.monotonic()
    config = _load_engine_config()
    journal_root = journal_dir if journal_dir is not None else config.journal_dir
    now = _utc_now()
    entries, counts, newest_ts, cache_stats = _evaluate_journal(journal_root, cache_path=cache, slice_index=slice_, now=now)

    try:
        status = evaluate_gate(entries, now=now)
    except EngineError as exc:
        raise _abort(str(exc)) from exc

    lag = (now - newest_ts).total_seconds() if newest_ts is not None else None
    # Every not-clean outcome that breaks a gate day, failed-cycle sidecars included: they break the
    # streak but are tallied separately, so omitting them would let this metric read 0 and the
    # dead-man ping "clean" through a real gate failure.
    mismatch_total = counts.mismatches + counts.validation_failures + counts.sidecar_count

    duration_seconds = time.monotonic() - export_started
    try:
        _write_prom_textfile(
            textfile,
            status=status,
            lag_seconds=lag,
            mismatch_total=mismatch_total,
            cache_stats=cache_stats,
            now=now,
            duration_seconds=duration_seconds,
        )
    except OSError as exc:
        raise _abort(f"could not write gate textfile {textfile}: {exc}") from exc

    if healthcheck_url:
        # The dead-man reflects the gate's CURRENT health across every break reason, not just the counted mismatch_total:
        # streak>0 means the last complete day is clean, streak==0 with no last_failure means no complete day is evaluable
        # yet (liveness only, not a break), and streak==0 WITH one means the most recent complete day broke. A recovered
        # gate reads clean, matching Grafana's windowed increase().
        gate_healthy = status.streak > 0 or status.last_failure is None
        clean = gate_healthy and lag is not None and lag <= lag_fail_seconds
        _gate_ping(healthcheck_url, clean)


# --- the two sizing measurements (spec 00081): gross attribution + the venue-minimum drift floor --


def _parse_day(raw: str | None, flag: str) -> date | None:
    if raw is None:
        return None
    try:
        return datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError as exc:
        raise _abort(f"{flag} {raw!r} is not a YYYY-MM-DD date") from exc


def _window_records(journal_root: Path, since: str | None, until: str | None, birth: datetime | None = None) -> list[CycleRecord]:
    """Every journaled success record whose boundary falls in the inclusive [--since, --until] UTC day
    window. An unreadable record ABORTS rather than being skipped: both measurements aggregate across
    the whole window, so a quietly dropped cycle biases every number below it with nothing on the page
    to say so, and --since/--until are the escape hatch for a journal carrying a known-bad day. With a
    series' `birth`, a record whose path's boundary is before it is an earlier series' and is never
    opened, so one that will not read there stops nothing: `--since` cannot exclude the birth's own day."""
    since_day = _parse_day(since, "--since")
    until_day = _parse_day(until, "--until")
    records: list[CycleRecord] = []
    for boundary, path in _journal_artifacts(journal_root, "*", "cycle-*.json"):
        if (
            (since_day is not None and boundary.date() < since_day)
            or (until_day is not None and boundary.date() > until_day)
            or (birth is not None and boundary < birth)
        ):
            continue
        try:
            record = from_json(path.read_text())
            # `from_json` leaves keying, the no-peek invariant and finiteness to the caller (T0194); the abort
            # below is why this reader cannot take them on trust.
            validate_record(record)
            records.append(record)
        except EngineJournalError as exc:
            raise _abort(
                f"unreadable cycle record {path}: {exc} -- every number here aggregates the whole window, so "
                "skipping it would silently bias the result; repair the record or exclude its day with --since/--until"
            ) from exc
    if not records:
        raise _abort(f"no cycle records found under {journal_root} in the requested window")
    return records


def _resolve_minimums(flag_value: Path | None) -> Path:
    """`--minimums`, else the newest venue reference-data snapshot under the configured data dir --
    newest BY FILENAME, whose fixed-width UTC stamp orders lexicographically as it orders in time."""
    if flag_value is not None:
        return flag_value
    snapshots_dir = (_load_app_config().data_dir or Path("data")) / "snapshots"
    candidates = sorted(snapshots_dir.glob(_REFDATA_GLOB))
    if not candidates:
        raise _abort(
            f"no {_REFDATA_GLOB} found under {snapshots_dir} -- pass --minimums <path> to name the venue "
            "snapshot the order minimums are read from"
        )
    return candidates[-1]


def _payload_json(payload: dict) -> str:
    """The report payload as STRICTLY valid JSON: every non-finite float becomes `null`, every mapping key a string. `json.dumps`
    writes a NaN as the bare token `NaN`, which the JSON grammar has no room for, and emitting invalid JSON from a `--json` flag is
    worse than losing the NaN/None distinction, which only the rendered text keeps (`no data` vs `n/a`). The drift payload's float
    NAV keys are spelled here, not left to `json.dumps`' coercion; the numeric NAVs stay in `navs` and each row's `nav`."""

    def convert(value):
        if isinstance(value, dict):
            return {str(key): convert(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [convert(item) for item in value]
        if isinstance(value, float) and not math.isfinite(value):
            return None
        return value

    # allow_nan=False makes the conversion self-checking: a non-finite that escaped it raises here
    # rather than being emitted as an invalid token.
    return json.dumps(convert(payload), indent=2, sort_keys=True, allow_nan=False)


def _emit_report(text: str, payload: dict, *, as_json: bool) -> None:
    """Print the report, then exit non-zero if anything in it failed -- `n_failed` is the count. A
    failed replay means an identity guard fired, so the aggregates above it describe a smaller window
    than was asked for; a caller may count other failures of the same weight. Every one is named in
    the rendered text and in the payload, and the exit code is what a script notices."""
    typer.echo(_payload_json(payload) if as_json else text)
    if payload["n_failed"]:
        raise typer.Exit(code=1)


@engine_app.command(name="decompose")
def decompose(
    journal_dir: Optional[Path] = typer.Option(
        None, "--journal-dir", help="Journal root to read instead of the configured journal_dir (e.g. a pulled VPS journal)."
    ),
    since: Optional[str] = typer.Option(None, "--since", help="Only cycles on or after this UTC day (YYYY-MM-DD)."),
    until: Optional[str] = typer.Option(None, "--until", help="Only cycles on or before this UTC day (YYYY-MM-DD)."),
    json_out: bool = typer.Option(
        False,
        "--json",
        help="Emit the full payload as JSON on stdout instead of the table. A non-finite value (a flat cycle's "
        "0/0 cancellation ratio) is emitted as null.",
    ),
) -> None:
    """Attribute each journaled cycle's gross across the pipeline stages."""
    config = _load_engine_config()
    journal_root = journal_dir if journal_dir is not None else config.journal_dir
    records = _window_records(journal_root, since, until)
    try:
        text, payload = decompose_report(records, _snapshot_reader(journal_root))
    except EngineError as exc:
        raise _abort(str(exc)) from exc
    _emit_report(text, payload, as_json=json_out)


@engine_app.command(name="accum-replay")
def accum_replay(
    journal_dir: Optional[Path] = typer.Option(
        None, "--journal-dir", help="Journal root to read instead of the configured journal_dir (e.g. a pulled VPS journal)."
    ),
    since: Optional[str] = typer.Option(None, "--since", help="Only cycles on or after this UTC day (YYYY-MM-DD)."),
    until: Optional[str] = typer.Option(None, "--until", help="Only cycles on or before this UTC day (YYYY-MM-DD)."),
    minimums: Optional[Path] = typer.Option(
        None,
        "--minimums",
        help=f"Venue reference-data snapshot the per-asset order minimums are read from. Defaults to the newest "
        f"{_REFDATA_GLOB} under the configured data dir's snapshots/ directory.",
    ),
    nav: Optional[list[float]] = typer.Option(
        None,
        "--nav",
        help="Portfolio size in EUR to measure the drift at; repeatable, e.g. --nav 1000 --nav 5000. Defaults to "
        + ", ".join(f"{value:,.0f}" for value in DEFAULT_NAVS)
        + ".",
    ),
    json_out: bool = typer.Option(
        False,
        "--json",
        help="Emit the full payload as JSON on stdout instead of the tables. A non-finite value is emitted as "
        "null, and the per-size drift table's keys are strings.",
    ),
    floor_shorts: bool = typer.Option(
        False,
        "--floor-shorts",
        help="Clamp every negative target to 0 before measuring, the book rung 3 realizes long-only; the p95 it quotes is the "
        "band's edge for that book.",
    ),
) -> None:
    """Measure the position drift the venue's order minimums impose at each portfolio size."""
    config = _load_engine_config()
    journal_root = journal_dir if journal_dir is not None else config.journal_dir
    records = _window_records(journal_root, since, until)
    minimums_path = _resolve_minimums(minimums)
    try:
        floors, fetched_at = load_minimums(minimums_path)
    # TypeError belongs in here beside the others: a snapshot carrying `"ordermin": null` reaches
    # `float(None)` -- malformed evidence, answered with a clean one-line exit, never a traceback.
    except (OSError, KeyError, TypeError, ValueError, EngineError) as exc:
        raise _abort(f"could not read the venue order minimums from {minimums_path}: {exc}") from exc
    try:
        text, payload = accumulation_report(
            records,
            _snapshot_reader(journal_root),
            floors,
            list(nav) if nav else list(DEFAULT_NAVS),
            fetched_at=fetched_at,
            floor_shorts=floor_shorts,
        )
    except EngineError as exc:
        raise _abort(str(exc)) from exc
    _emit_report(text, payload, as_json=json_out)


# --- the weekly tracking comparison: what the book held against the floor, and what it cost -------


def _window_exec_records(journal_root: Path, since: str | None, until: str | None, birth: datetime | None = None) -> list[dict]:
    """Every journaled execution record in the same inclusive UTC day window `_window_records` uses,
    and past a series' `birth` as it reads it. An unreadable or schema-invalid record ABORTS rather
    than being skipped: the fills it carries are the cost blend's and the reconciliation's, so
    dropping one quietly prices and reconciles a book short of them."""
    since_day = _parse_day(since, "--since")
    until_day = _parse_day(until, "--until")
    out: list[dict] = []
    for boundary, path in _journal_artifacts(journal_root, "*", "exec-*.json"):
        if (
            (since_day is not None and boundary.date() < since_day)
            or (until_day is not None and boundary.date() > until_day)
            or (birth is not None and boundary < birth)
        ):
            continue
        try:
            doc = read_exec_record(path)
            validate_exec_record(doc)
        except (OSError, ValueError, EngineJournalError) as exc:
            raise _abort(
                f"unreadable execution record {path}: {exc} -- its fills are counted in the cost blend and the "
                "reconciliation, so skipping it would report both over a book short of them; "
                "repair the record or exclude its day with --since/--until"
            ) from exc
        out.append(doc)
    return out


def _parse_gate_from(raw: str | None) -> str | None:
    """Validate `--gate-from` as a fixed-width ISO week label, or abort naming the form. Fixed width
    is load-bearing: `rung_by_week` compares week labels as STRINGS, and a one-digit week would sort
    `2026-W9` after `2026-W10` and hand the wrong weeks a rung."""
    if raw is None:
        return None
    year, sep, week = raw.partition("-W")
    if not (len(year) == 4 and year.isdigit() and sep and len(week) == 2 and week.isdigit() and 1 <= int(week) <= 53):
        raise _abort(f"--gate-from {raw!r} is not an ISO week of the form YYYY-Www, e.g. 2026-W29")
    return raw


def _rung_by_week(stages: list[CycleStages], gate_from: str | None) -> dict[str, int]:
    """Every window week labelled rung 3 from `gate_from` onward, rung 2 before it. Absent the flag
    this is EMPTY and `weekly_tracking` decides nothing: the operator names the boundary, because the
    first week that counts is a decision about the deployment, not a property of the journal."""
    if gate_from is None:
        return {}
    labels = {f"{s.cycle_ts.isocalendar().year}-W{s.cycle_ts.isocalendar().week:02d}" for s in stages}
    return {label: (3 if label >= gate_from else 2) for label in labels}


def _simulated_fills(
    stages: list[CycleStages], floor_cycles: list[dict], minimums: dict[str, tuple[float, float]]
) -> tuple[list[Fill], dict[datetime, dict[str, float] | None]]:
    """The drift floor's own placements, dressed as fills at the journaled close, and the book they leave at each cycle's next
    boundary -- the true-positive for the whole realized half, since with no journaled book every week is unscored and the realized
    half is indistinguishable from one that always refuses. Fees are MODELLED at the builder's own maker rate, so the fee this
    yields is the current one by construction -- real-shaped, never a recalibration input."""
    cfg = CrossfreqSystemConfig()
    held: dict[str, float] = dict.fromkeys(minimums, 0.0)
    books: dict[datetime, dict[str, float] | None] = {}
    out: list[Fill] = []
    for stage, row in zip(sorted(stages, key=lambda s: s.cycle_ts), floor_cycles, strict=True):
        for asset, target in row["target_qty"].items():
            delta = target - held.get(asset, 0.0)
            ordermin_base, costmin = minimums[asset]
            close = stage.closes[asset]
            # The floor policy's own two independent gates, and its own assignment (`= target`,
            # never `+= delta`), so the simulated book tracks `accumulation_payload`'s held exactly.
            if abs(delta) < ordermin_base or abs(delta) * close < costmin:
                continue
            held[asset] = target
            out.append(
                Fill(
                    boundary=stage.cycle_ts,
                    at=stage.cycle_ts,
                    base=asset,
                    side="buy" if delta > 0 else "sell",
                    qty=abs(delta),
                    px=close,
                    fee=cfg.fee_per_side * abs(delta) * close,
                    liquidity="MAKER",  # the ladder places maker-first
                    # Unmistakable for a venue trade id, which matters because a ledger
                    # reconciliation matches on exactly this field.
                    trade_id=f"simulated:{asset}:{stage.cycle_ts.isoformat()}",
                )
            )
        books[stage.cycle_ts + timedelta(hours=4)] = dict(held)
    return out, books


def _cost_over(fills: list[Fill], reconciliation: dict | None) -> dict:
    """The realized blend, with the PROPOSAL withdrawn when the ledger did not reconcile. The measurement stays -- it is
    what an operator investigates with -- but `proposed_fee_per_side` is the one number a `--json` consumer reads straight
    out without ever looking at `n_failed`, and a rate computed over a book the reconciliation has just declared incomplete
    must not be there to read. `basis` carries the reason in the PAYLOAD, not only in the rendered text."""
    cost = cost_blend(fills)
    if reconciliation is None or reconciliation["status"] != "FAILED":
        return cost
    return {
        **cost,
        "proposed_fee_per_side": None,
        "basis": f"{len(reconciliation['unmatched'])} venue trade id(s) matched no journaled fill -- no rate "
        "proposed over a book the ledger could not reconcile",
    }


def _tracking_cell(value: float | None) -> str:
    """A drift cell: `no data` for a week with no realized mean, `n/a` for a NaN."""
    if value is None:
        return f"{'no data':>11}"
    return f"{'n/a':>11}" if math.isnan(value) else f"{value:11.1f}"


def _tracking_note(week: dict) -> str:
    """Why a week carries no verdict, spelled out. The branches are exhaustive because `gate_eligible`
    is exactly `complete and rung == 3 and not straddles` and each one below eliminates a conjunct, so
    what reaches the straddle branch can only be straddling -- and an operator should not have to
    infer that from three flags. A week past every other branch that still carries none holds a boundary under a pause,
    named first, or is short of the placing floor."""
    if not week["complete"]:
        return "partial week"
    if week["rung"] is None:
        return "no gate boundary -- pass --gate-from"
    if week["rung"] != 3:
        return "before the gate boundary"
    if not week["gate_eligible"]:
        return "straddles the first fill"
    if week["flat"] == week["cycles"]:
        return "no cycle with an active sleeve -- measured, not decided"
    if week["unscored_from"] is not None:
        return f"no journaled book after {week['unscored_from']}"
    if week["realized_mean_bps"] is None:
        return "no realized data yet"
    if week.get("paused_at"):
        paused = week["paused_at"]
        return (
            f"paused at {len(paused)} of its boundaries, the engine disarmed, its kill latched or its day hold set, the first "
            f"{paused[0]} -- measured, not decided"
        )
    placed = week.get("placing_boundaries") or 0
    floor_n = week.get("placing_floor") or 0
    if placed < floor_n:
        short = f"{placed} of the {floor_n} placing boundaries a decided week needs -- measured, not decided"
        if week["realized_mean_bps"] > week["floor_p95_bps"]:
            return f"{short}; its mean above its floor p95 brings a checkpoint for the owner's word"
        return short
    return ""


def _tracking_row(week: dict) -> str:
    within = "-" if week["within_band"] is None else ("yes" if week["within_band"] else "NO")
    placing = "-" if week.get("placing_boundaries") is None else str(week["placing_boundaries"])
    return (
        f"{week['iso_week']:<10} {week['cycles']:>7} {week['flat']:>5} {placing:>7} {_tracking_cell(week['floor_p95_bps'])} "
        f"{_tracking_cell(week['realized_mean_bps'])} {within:>7}  {_tracking_note(week)}"
    )


def _render_tracking(payload: dict) -> str:
    tracking, floor, cost = payload["tracking"], payload["floor"], payload["cost"]
    lines = [
        "Weekly tracking error: what the book actually held, against the drift floor the venue's minimums impose",
        f"Venue minimums read {payload['minimums_fetched_at']} -- these floors move, so a band quoted from an "
        "older table is stale, not conservative.",
        f"Portfolio size {payload['nav']:,.0f} EUR, held constant across the window.",
    ]
    if payload["opening_birth"] is not None:
        lines.append(
            f"The series was born at {payload['opening_birth']}: every figure below leaves out the cycles and fills before it."
        )
    if payload["simulated"]:
        lines += [
            "",
            "SIMULATED FILLS -- the realized half below is the floor policy's own placements at each journaled "
            "close, not trading that happened. Every number is real-shaped and none of it is real.",
        ]
    if len(payload["schema_versions"]) > 1:
        lines += [
            "",
            f"This window straddles a journal schema change (record schema {', '.join(str(v) for v in payload['schema_versions'])}): "
            "the older records key their targets by asset, the newer ones by traded symbol. Both replay, and the "
            "comparison below is in one key space -- but a week spanning the change mixes two recording regimes.",
        ]

    header = f"{'week':<10} {'cycles':>7} {'flat':>5} {'placing':>7} {'floor_p95':>11} {'real_mean':>11} {'within':>7}  note"
    lines += [
        "",
        "Per ISO week (bps of NAV): the floor's p95 against the realized mean, both over that week's cycles with an active "
        "sleeve; flat counts the cycles at which no sleeve held a position, left out of both; placing counts the boundaries "
        "at which the cycle's own plan put an order on Kraken's book, a drill's or a probe's not counted, and reads - where "
        "no execution record was read.",
        "",
        header,
        "-" * len(header),
    ]
    lines += [_tracking_row(week) for week in tracking["weeks"]]
    floor_n = tracking["min_placing_boundaries"]
    decided_tail = (
        f", has a journaled book after every such cycle, holds at least {floor_n} placing boundaries, and has no boundary under a pause."
        if floor_n
        else ", and has a journaled book after every such cycle."
    )
    lines += [
        "-" * len(header),
        f"Verdict: {tracking['verdict']} at {payload['nav']:,.0f} EUR -- "
        f"{tracking['complete_gate_eligible_weeks']} decided week(s); a verdict needs at least 3, and a week is "
        "decided only when it is complete, sits on or after the gate boundary, does not straddle the first fill, holds a "
        f"cycle with an active sleeve{decided_tail}",
    ]
    if payload["gate_from"] is None:
        lines.append(
            "No gate boundary was named, so NOTHING above is decided whatever the numbers say -- pass "
            "--gate-from <YYYY-Www> naming the first week that counts. Every week's floor p95 and realized "
            "mean above are measured and unaffected by this."
        )
    else:
        lines.append(f"Gate boundary: weeks from {payload['gate_from']} onward count; earlier weeks are measured only.")
    if not payload["simulated"] and not floor_n:
        lines.append(
            "No placing floor was applied (--min-placing-boundaries 0): a week decides on its drift whether or not its own "
            "cycle plan put an order on Kraken's book, and whether or not the engine was paused at a boundary of it."
        )
    lines += [
        "",
        f"Across the whole window, {payload['n_cycles']} cycles: floor median {_tracking_cell(floor['median_drift_bps']).strip()} bps, "
        f"floor p95 {_tracking_cell(floor['p95_drift_bps']).strip()} bps, placed on {floor['n_placed']} of them.",
    ]

    def rate(value: float | None) -> str:
        return "no data" if value is None else f"{10_000 * value:.1f} bps"

    lines += [
        "",
        "Realized cost, weighted by notional:",
        f"  fills {cost['n_fills']} ({cost['n_priced']} priced)",
        f"  maker {_share(cost['maker_share'])} / taker {_share(cost['taker_share'])} -- of the PRICEABLE book only; a "
        "fill the venue gave no side for is counted but has no side to split.",
        f"  fee per side: realized {rate(cost['realized_fee_per_side'])}, currently assumed "
        f"{rate(cost['current_fee_per_side'])} (plus {rate(cost['current_spread_per_side'])} of spread, priced separately)",
        f"  per fill: min {rate(cost['per_fill_min'])}, median {rate(cost['per_fill_median'])}, max {rate(cost['per_fill_max'])}",
        f"  basis: {cost['basis']}",
    ]
    if payload["simulated"]:
        lines.append("  the fees above are modelled at the assumed maker rate, so this blend cannot recalibrate anything.")

    reconciliation = payload["reconciliation"]
    if reconciliation is not None:
        lines += [
            "",
            f"Ledger export: {reconciliation['status']} -- {reconciliation['n_rows']} row(s) read, of which "
            f"{reconciliation['matched']} ledger trade or margin row(s) matched a journaled fill.",
        ]
        if payload["simulated"]:
            lines.append(
                "  SIMULATED FILLS were compared against a real export, so every ledger trade or margin row below is "
                "unmatched by construction -- a modelled fill carries no venue trade id. Nothing in this block is a finding."
            )
        # Four decimals: the export's own precision for a euro fee, so the figure can equal the hand read it is compared with.
        lines.append(
            f"  rollover fees {reconciliation['rollover_fees_eur']:,.4f} EUR -- charged against the POSITION rather "
            "than against a fill, so no execution record carries them and the blend above omits them."
        )
        if reconciliation["matched"]:
            lines.append(
                f"  fees on the matched rows {reconciliation['matched_fees_eur']:,.4f} EUR -- the venue's own figure "
                "over the journaled fills the export's rows matched, a fee charged in EURC counted at par; the journal's "
                "fills carry each fee cent-rounded, and a margin row's amount is its realized PnL, summed nowhere."
            )
        if reconciliation["known"]:
            lines.append(
                "  rows with no fill behind them by construction: "
                + ", ".join(f"{kind} {count}" for kind, count in sorted(reconciliation["known"].items()))
                + " -- counted, never matched."
            )
        if reconciliation["ignored"]:
            lines.append(
                "  row types this reader places nowhere: "
                + ", ".join(f"{kind} {count}" for kind, count in sorted(reconciliation["ignored"].items()))
                + " -- counted, never matched; a type this reader has not met, to settle against the export that carries it."
            )
        if reconciliation["unmatched"]:
            lines += [
                "  The account traded what this journal does not know about. Every id below is a venue trade with no "
                "journaled fill behind it, so the cost above is measured over an incomplete book:",
            ] + [f"    {refid}" for refid in reconciliation["unmatched"]]

    if payload["notes"]:
        lines += ["", "Notes that disabled part of the report:"] + [f"  {note}" for note in payload["notes"]]
    # Gated on `failures`, never on `n_failed`: the latter also carries a failed ledger
    # reconciliation, which is not a cycle and would be announced here as one.
    if payload["failures"]:
        lines += ["", f"Cycles failed to replay: {len(payload['failures'])} (excluded from every number above)"]
        lines += [f"  {f['cycle_ts']}  {f['error']}" for f in payload["failures"]]
    return "\n".join(lines)


def _share(value: float | None) -> str:
    return "no data" if value is None else f"{100 * value:.1f}%"


def _read_opening(path: Path | None, since: str | None) -> OpeningHoldings | None:
    if path is None:
        return None
    try:
        opening = read_opening_holdings(path)
    except (OSError, EngineError) as exc:
        raise _abort(f"could not read the opening holdings record {path}: {exc}") from exc
    since_day = _parse_day(since, "--since")
    if since_day is not None and since_day > opening.birth.date():
        raise _abort(
            f"--since {since} starts after the series' birth at {opening.birth.isoformat()}, so the window would miss the "
            f"series' head -- pass --since {opening.birth:%Y-%m-%d} or earlier"
        )
    return opening


@engine_app.command(name="tracking-report")
def tracking_report(
    journal_dir: Optional[Path] = typer.Option(
        None, "--journal-dir", help="Journal root to read instead of the configured journal_dir (e.g. a pulled VPS journal)."
    ),
    since: Optional[str] = typer.Option(None, "--since", help="Only cycles on or after this UTC day (YYYY-MM-DD)."),
    until: Optional[str] = typer.Option(None, "--until", help="Only cycles on or before this UTC day (YYYY-MM-DD)."),
    minimums: Optional[Path] = typer.Option(
        None,
        "--minimums",
        help=f"Venue reference-data snapshot the per-asset order minimums are read from. Defaults to the newest "
        f"{_REFDATA_GLOB} under the configured data dir's snapshots/ directory.",
    ),
    nav: Optional[float] = typer.Option(
        None,
        "--nav",
        help="Portfolio size in EUR to compare at. Single-valued, unlike accum-replay's sweep: this command issues "
        "one verdict, and the sibling's list starts at a size whose floor is far wider than the ratified basis, "
        "so a bare run there could only ever read too kindly. Defaults to the configured shadow portfolio size; a window "
        "whose cycle records journal one other NAV is refused, naming it.",
    ),
    gate_from: Optional[str] = typer.Option(
        None,
        "--gate-from",
        metavar="YYYY-Www",
        help="The first ISO week that counts toward the verdict (e.g. 2026-W29); earlier weeks are measured but "
        "never decided. Absent, NO week is decided -- eligibility fails closed, because a week nobody has "
        "declared in-scope must not be able to produce a pass.",
    ),
    simulated_fills: bool = typer.Option(
        False,
        "--simulated-fills",
        help="Replace the journaled fills with the drift floor's own modelled placements, so the whole comparison "
        "can be exercised before any real fill exists. Every figure it produces is labelled and none of it is real.",
    ),
    ledger_export: Optional[Path] = typer.Option(
        None,
        "--ledger-export",
        help="A Kraken ledger export (CSV, from History -> Export -> Ledgers) to reconcile the window's fills "
        "against -- with --opening-holdings, the series' fills against the export's rows from its birth. It is "
        "the only place a margin position's rollover fee appears -- the venue charges it against the POSITION, so "
        "no fill carries it and a cost basis built from fills alone omits it. Absent, the report "
        "simply omits the reconciliation: the export is a hand-made artifact and most runs will not have one.",
    ),
    json_out: bool = typer.Option(
        False,
        "--json",
        help="Emit the full payload as JSON on stdout instead of the tables. A non-finite value is emitted as null.",
    ),
    opening_holdings: Optional[Path] = typer.Option(
        None,
        "--opening-holdings",
        help="The series' opening holdings record: the report reads the series from the birth it is stamped for, and the "
        "cycles and fills before the birth belong to an earlier series and are left out.",
    ),
    min_placing_boundaries: int = typer.Option(
        3,
        "--min-placing-boundaries",
        min=0,
        help="A week decides only where at least this many of its boundaries placed an order of the cycle's own plan on "
        "Kraken's book, an order the venue acknowledged or filled, a drill's, a probe's or another plan's orders not "
        "counted, and none of its boundaries journals the engine disarmed, its kill latched or its day hold set, a "
        "start's later re-stamp not read. Read from the execution records. 0 decides a week on its drift alone; "
        "--simulated-fills reads no plan and applies none.",
    ),
) -> None:
    """Compare each ISO week's realized drift against the venue-minimum floor, and reprice the cost."""
    config = _load_engine_config()
    journal_root = journal_dir if journal_dir is not None else config.journal_dir
    opening = _read_opening(opening_holdings, since)
    # With a record the read is the series': every block below starts at its birth, and the cycles, fills and ledger
    # rows before it are an earlier series'.
    birth = None if opening is None else opening.birth
    records = [record for record in _window_records(journal_root, since, until, birth) if birth is None or record.cycle_ts >= birth]
    minimums_path = _resolve_minimums(minimums)
    try:
        floors, fetched_at = load_minimums(minimums_path)
    except (OSError, KeyError, TypeError, ValueError, EngineError) as exc:
        raise _abort(f"could not read the venue order minimums from {minimums_path}: {exc}") from exc
    # `shadow_nav_eur`, never DEFAULT_NAVS[0]: on the engine host it is the size component C trips at. The workstation's
    # config carries its default whatever the host runs, so the refusal below holds a read to its records' NAV.
    nav_value = nav if nav is not None else config.shadow_nav_eur
    gate_week = _parse_gate_from(gate_from)

    reader = _snapshot_reader(journal_root)
    stages: list[CycleStages] = []
    failures: list[dict] = []
    for record in sorted(records, key=lambda r: r.cycle_ts):
        try:
            stages.append(replay_stages(record, reader))
        except EngineError as exc:
            failures.append({"cycle_ts": record.cycle_ts.isoformat(), "error": str(exc)})

    # A read at a NAV the series' records do not journal quotes the floor at the wrong size, and a wider one passes execution
    # it should fail.
    journaled_navs = sorted({stage.nav for stage in stages if stage.nav is not None})
    if len(journaled_navs) == 1 and journaled_navs[0] != nav_value:
        raise _abort(
            f"the window's cycle records journal NAV {journaled_navs[0]:g} and this read compares at {nav_value:g} -- "
            f"pass --nav {journaled_navs[0]:g}"
        )

    notes: list[str] = []
    # Both halves inside one catch: a refusal from either -- a fill `extract_fills` will not attribute, a book
    # `realized_drift` finds a leg missing from -- must surface as a clean one-line exit.
    try:
        floor = accumulation_payload(stages, floors, [nav_value])["by_nav"][nav_value]
        placing = None
        paused = None
        if simulated_fills:
            fills, books = _simulated_fills(stages, floor["cycles"], floors)
        else:
            exec_docs = [
                doc
                for doc in _window_exec_records(journal_root, since, until, birth)
                if birth is None or datetime.fromisoformat(doc["cycle_ts"]) >= birth
            ]
            fills, notes = extract_fills(exec_docs)
            placing = placing_boundaries(exec_docs)
            paused = paused_boundaries(exec_docs, {record.cycle_ts: record.completed_at for record in records})
            try:
                books = venue_books(journal_root, [record.cycle_ts + timedelta(hours=4) for record in records])
            except EngineJournalError as exc:
                raise _abort(
                    f"{exc} -- it journals Kraken's book a cycle of the window is scored against; repair the record, or "
                    "end the window before that cycle with --until"
                ) from exc
        tracking = weekly_tracking(
            stages,
            fills,
            floors,
            nav_value,
            rung_by_week=_rung_by_week(stages, gate_week),
            opening=opening,
            books=books,
            placing=placing,
            min_placing=0 if simulated_fills else min_placing_boundaries,
            paused=paused,
        )
    except EngineError as exc:
        raise _abort(str(exc)) from exc

    # An export the reader refuses, at its header or at any row, aborts; an unmatched row is the reconciliation's to report.
    reconciliation = None
    if ledger_export is not None:
        try:
            rows = [row for row in read_ledger_export(ledger_export) if birth is None or row.at >= birth]
            reconciliation = reconcile_ledger(rows, fills)
        except (OSError, EngineError) as exc:
            raise _abort(f"could not read the ledger export {ledger_export}: {exc}") from exc

    payload = {
        "nav": nav_value,
        "gate_from": gate_week,
        "n_cycles": len(stages),
        "tracking": tracking,
        "floor": floor,
        "cost": _cost_over(fills, reconciliation),
        "reconciliation": reconciliation,
        "schema_versions": sorted({record.schema_version for record in records}),
        "simulated": simulated_fills,
        "opening_birth": None if opening is None else opening.birth.isoformat(),
        "minimums_fetched_at": fetched_at,
        "notes": notes,
        # A failed reconciliation joins the exit-code count -- the only thing a script reading this
        # notices -- but stays OUT of `failures`, which is the per-cycle replay list.
        "n_failed": len(failures) + (1 if reconciliation is not None and reconciliation["status"] == "FAILED" else 0),
        "failures": failures,
    }
    _emit_report(_render_tracking(payload), payload, as_json=json_out)


# --- the exec operations --------------------------------------------------------------------------


@engine_app.command(name="exec-status")
def exec_status(
    state_dir: Optional[Path] = typer.Option(
        None,
        "--state-dir",
        help="Engine state directory to read the control files from. Defaults to the configured journal_dir's parent.",
    ),
) -> None:
    """Report whether the engine may submit orders right now, and every input that decided it.

    Remote telemetry can only say THAT the engine is disarmed, never WHICH key is missing -- `zcrypto_exec_armed` conflates its two arming keys into one gauge. This command reads the same gate on the host and prints every reason and every input."""
    config = _load_engine_config()
    root = state_dir if state_dir is not None else config.journal_dir.parent
    gate = ExecutionGate(
        armed_in_config=config.exec_armed,
        state_dir=root,
        venue_reader=read_system_status,  # explicit so tests can substitute it (no --no-venue-check flag)
    )
    verdict = gate.evaluate(_utc_now())
    _echo_gate_verdict(verdict)


def _echo_gate_verdict(verdict: GateVerdict) -> None:
    typer.echo(f"level={verdict.level}")
    typer.echo(f"reasons={','.join(verdict.reasons) or '-'}")
    for key, value in sorted(verdict.inputs.items()):
        typer.echo(f"  {key}={value}")


@engine_app.command()
def flatten(
    state_dir: Path = typer.Option(
        ...,
        "--state-dir",
        help="Engine state directory holding the control files and receiving this run's record. Required: this command must not depend on a config file when the environment is what broke.",
    ),
    execute: bool = typer.Option(
        False,
        "--execute",
        help="Actually send. Without it the account is read, the plan is printed and nothing is sent.",
    ),
) -> None:
    """Close every open position and sell every non-EUR balance at market, account-wide.

    Without `--execute` it reads the account, prints the plan and stops. With `--execute` it needs the engine's kill file already in place, asks for a typed confirmation on the terminal, then cancels every resting order, closes every margin position reduce-only, and sells every non-EUR balance -- all at market, all journaled. Exit 0 the account reads flat, though an open-order or balance row the adapter could not parse drops out of its read without failing it, so confirm on Kraken's own pages; 1 refused with nothing sent; 2 something is still open; 3 the venue could not be read before anything was sent. The cancel is account-wide. An order or position a read cannot resolve does not stop the cancel, and the run then ends at 2, never 0."""
    # Lazy: `cli.engine.flatten` pulls nautilus (~1 s) and `zcrypto --help` must never pay it.
    from cli.engine.flatten import run_flatten

    key = os.environ.get(_API_KEY_VAR)
    secret = os.environ.get(_API_SECRET_VAR)
    missing = [name for name, value in ((_API_KEY_VAR, key), (_API_SECRET_VAR, secret)) if not value]
    if missing:
        # The refusal names the VARIABLES and never their contents.
        raise _abort(f"the trade credentials are not in this environment: {', '.join(missing)}")

    from nautilus_trader.adapters.kraken import KrakenSpotHttpClient

    client = KrakenSpotHttpClient(key, secret)
    # `raise typer.Exit(code=...)`, never `return`: a returned int is discarded and the process exits 0, which would turn every
    # refusal and every not-flat account into a clean-looking run. `asyncio.run` is the only place a loop is opened: the client's
    # methods raise `RuntimeError: no running event loop` outside one, so called synchronously this command would exit 3 on its very
    # first read, `--execute` included. `echo` is passed bare -- `run_flatten` owns the dead-stdout guard.
    raise typer.Exit(code=asyncio.run(run_flatten(client, state_dir=state_dir, execute=execute, echo=typer.echo)))


def _newest_venue_record(journal_dir: Path) -> dict | None:
    """The newest `ok`, schema-2 `venue-<HH>.json` document in full, or None when the journal holds
    none -- `_seed_exec_positions`' scan kept whole, because this caller needs the instrument
    constraints and the balances both. Same no-try/except contract: reading past a record that fails
    `validate_venue_record` would make every floor below fail open."""
    from cli.engine.venueledger import read_venue_record, validate_venue_record

    newest: tuple[datetime, dict] | None = None
    for _, path in _journal_artifacts(journal_dir, "*", "venue-*.json"):
        doc = read_venue_record(path)
        validate_venue_record(doc)
        if doc.get("status") != "ok" or doc.get("schema_version") != 2:
            continue
        cycle_ts = datetime.fromisoformat(doc["cycle_ts"])
        if newest is None or cycle_ts > newest[0]:
            newest = (cycle_ts, doc)
    return None if newest is None else newest[1]


def _intent_floor_check(index: int, intent, entry: dict) -> tuple[str, list[str]]:
    """One intent's checkable floors against one venue-snapshot instrument entry: the printable line, and every refusal it
    earned. A notional intent is compared against `costmin` ONLY when both are EUR -- a EUR notional against a `/BTC` leg's
    own floor passes everything silently, the fail-open direction `size_probe_order`'s guard refuses at sizing time. A qty
    intent carries no price here, so it meets `ordermin` and the lot step instead."""
    refusals: list[str] = []
    head = f"  [{index}] {intent.symbol} {intent.side} {intent.action} {intent.mode}"
    if intent.mode == "rest-hold":
        # The two fields that decide whether this order can FILL, on the only surface an operator
        # reads before placing it. `offset_pct` is a PERCENT: 0.05 is fifteen euro off a 30k euro bid.
        head += f" ({intent.offset_pct:g}% passive of the touch, holding {intent.hold_minutes} min)"
    if intent.notional_eur is not None:
        quote = entry["costmin_quote"]
        if quote != "EUR":
            return (
                f"{head}: notional {intent.notional_eur:.2f} EUR -- NOT COMPARED",
                [
                    f"intent {index}: {intent.symbol}'s costmin is denominated in {quote!r}, so it cannot be "
                    "compared against a EUR notional"
                ],
            )
        costmin = float(entry["costmin"])
        if intent.notional_eur < costmin:
            refusals.append(f"intent {index}: notional {intent.notional_eur:.2f} EUR is below costmin {costmin:.2f} EUR")
        return f"{head}: notional {intent.notional_eur:.2f} EUR, costmin {costmin:.2f} EUR", refusals

    ordermin = float(entry["ordermin"])
    lot_step = float(entry["lot_step"])
    if intent.qty < ordermin:
        refusals.append(f"intent {index}: qty {intent.qty:.10g} is below ordermin {ordermin:.10g}")
    if lot_step <= 0:
        refusals.append(f"intent {index}: the venue snapshot's lot step for {intent.symbol} is {lot_step!r}, not a positive step")
    elif _floor_to_step(intent.qty, lot_step) != intent.qty:
        refusals.append(f"intent {index}: qty {intent.qty:.10g} is not a multiple of the {lot_step:.10g} lot step")
    return f"{head}: qty {intent.qty:.10g}, ordermin {ordermin:.10g}, lot step {lot_step:.10g}", refusals


@engine_app.command(name="probe-plan")
def probe_plan(
    plan_path: Path = typer.Argument(..., help="Probe plan JSON file to validate."),
    check: bool = typer.Option(
        False,
        "--check",
        help="Validate the plan offline: shape, expiry, duplicate plan ids, the plan-level caps, and each intent "
        "against the newest venue snapshot's constraints. Advisory only -- the engine re-validates every plan live "
        "before any order.",
    ),
) -> None:
    """Validate an operator-authored probe plan against the newest journaled venue snapshot.

    Read-only and offline: it reads the plan file, the journal, and the control-file tree, and writes nothing anywhere. The gate verdict it prints is a REPORT, never a permission -- the engine evaluates the gate itself inside every submission, so a plan that validates cleanly while the gate is shut is still a valid plan."""
    if not check:
        raise _abort("only --check is implemented -- the engine consumes plans from its state directory, never from this command")

    config = _load_engine_config()
    try:
        text = plan_path.read_text()
    except OSError as exc:
        raise _abort(f"could not read the probe plan {plan_path}: {exc}") from exc
    try:
        plan = parse_plan(text)
    except ProbePlanError as exc:
        raise _abort(str(exc)) from exc

    try:
        record = _newest_venue_record(config.journal_dir)
    except (OSError, EngineJournalError, KeyError, TypeError, ValueError) as exc:
        raise _abort(f"the newest venue snapshot under {config.journal_dir} could not be read: {exc}") from exc
    if record is None:
        raise _abort(
            f"no usable venue snapshot under {config.journal_dir} -- the per-intent floors are read from one, "
            "and a plan checked without it would report floors it never measured"
        )
    instruments = record["state"]["instruments"]
    balances = record["state"]["balances"]

    gate = ExecutionGate(armed_in_config=config.exec_armed, state_dir=config.journal_dir.parent, venue_reader=read_system_status)
    now = _utc_now()
    _echo_gate_verdict(gate.evaluate(now))
    typer.echo(f"venue snapshot: {record['state']['snapshot_at']}")

    # The venue record's balances carry the engine's free margin as `EUR` (`VenueState`), so this resolves on its
    # SECOND arm; the `ZEUR` arm reads nothing on this wheel. Both absent read 0.0, which refuses any margin open.
    free_margin = balances.get("ZEUR", 0.0) or balances.get("EUR", 0.0)
    refusals = [
        *plan_refusals(
            plan,
            now=now,
            ledgered=ledgered_plan_ids(config.journal_dir, now),
            max_plan_notional_eur=config.exec_max_plan_notional_eur,
        ),
        *margin_floor_refusals(plan, free_margin_eur=float(free_margin)),
    ]
    for index, intent in enumerate(plan.intents):
        entry = instruments.get(intent.symbol)
        if entry is None:
            refusals.append(f"intent {index}: {intent.symbol} is absent from the venue snapshot")
            continue
        line, intent_refusals = _intent_floor_check(index, intent, entry)
        typer.echo(line)
        refusals.extend(intent_refusals)

    if refusals:
        raise _abort("plan refused: " + "; ".join(refusals))
    total = sum(i.notional_eur or 0.0 for i in plan.intents)
    typer.echo(f"plan ok: {len(plan.intents)} intent(s), total notional {total:.2f} EUR")


@engine_app.command(name="preflight")
def preflight(
    state_dir: Path = typer.Option(
        ...,
        "--state-dir",
        help="Engine state directory the configured store and journal must lie under.",
    ),
) -> None:
    """Check offline, writing nothing, that this image can run the engine against the state directory (its configuration, its library version's verification, its price store and its newest cycle record), print the verdict as one JSON line, and exit 1 when any check fails."""
    result = run_preflight(state_dir)
    typer.echo(result.to_json_line())
    raise typer.Exit(0 if result.ok else 1)


# --- the drafts -----------------------------------------------------------------------------------


def _read_draft_record(path: Path) -> CycleRecord:
    try:
        record = from_json(path.read_text())
        validate_record(record)
    except (OSError, EngineJournalError) as exc:
        raise _abort(f"could not read the cycle record {path}: {exc}") from exc
    return record


def _read_draft_export(path: Path, what: str) -> tuple[object, datetime]:
    try:
        return json.loads(path.read_text()), datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
    except (OSError, ValueError) as exc:
        raise _abort(f"could not read the {what} export {path}: {exc}") from exc


@engine_app.command(name="draft-plan")
def draft_plan(
    cycle_path: Path = typer.Option(
        ...,
        "--cycle",
        help="The newest cycle-<HH>.json; its final_targets set each leg's target. Refused when older than the latest boundary.",
    ),
    venue_path: Path = typer.Option(
        ...,
        "--venue",
        help="The venue-<HH>.json of the same boundary: each leg's ordermin and lot step, and the balance b the engine checks a sell against.",
    ),
    balances_path: Path = typer.Option(
        ...,
        "--balances",
        help="Kraken's extended balance (BalanceEx) as JSON, exported on this workstation right before the draft. Refused when over 30 "
        "minutes old or dated after now.",
    ),
    positions_path: Path = typer.Option(
        ...,
        "--positions",
        help="Kraken's open margin positions (OpenPositions) as JSON, exported beside the balance: an empty object when nothing is "
        "open. Refused when it lists a position, and when over 30 minutes old or dated after now.",
    ),
    out: Optional[Path] = typer.Option(
        None,
        "--out",
        help="Where the plan is written, never over an existing file. Default: <plan_id>.json beside the decision log.",
    ),
    decisions_path: Optional[Path] = typer.Option(
        None,
        "--decisions",
        help="The decision log (JSON lines): one row per leg is appended on every draft, and the plan_id sequence and the "
        "legs today's plans carried are read from it. Default: <data_dir>/rung2/decisions.jsonl, data_dir from zcrypto.toml.",
    ),
    exiting: bool = typer.Option(
        False,
        "--exit",
        help="Draft the box's exit: every leg's target is 0 and nothing is bought. Refused except on the box's two exit days, "
        "which refuse a draft without it.",
    ),
    discard: Optional[str] = typer.Option(
        None,
        "--discard",
        metavar="PLAN_ID",
        help="One of today's plans, never placed -- refused at --check, or expired before it was placed. Recorded in the "
        "decision log, and its legs may be drafted again today.",
    ),
) -> None:
    """Draft the next rung-2 probe plan: each leg's target minus what Kraken holds, sells first.

    Workstation-only and read-only towards the venue: it reads the two journal records, the balance and positions exports, the public ticker and Kraken's maintenance feed, writes one plan file and appends to the decision log, and places nothing. The owner copies the plan to the engine host, runs `probe-plan --check` there and places it. Exits non-zero on any refusal, writing nothing."""
    from cli.engine.venueledger import read_venue_record, validate_venue_record

    now = _utc_now()
    if decisions_path is None:
        try:
            decisions_path = resolve_data_dir(_load_app_config()) / "rung2" / "decisions.jsonl"
        except ConfigError as exc:
            raise _abort(f"{exc} Or pass --decisions.") from exc
    record = _read_draft_record(cycle_path)
    try:
        venue = read_venue_record(venue_path)
        validate_venue_record(venue)
    except (OSError, ValueError, EngineJournalError) as exc:
        raise _abort(f"could not read the venue record {venue_path}: {exc}") from exc
    balances, balances_written_at = _read_draft_export(balances_path, "balance")
    positions, positions_written_at = _read_draft_export(positions_path, "positions")
    try:
        log_text = decisions_path.read_text() if decisions_path.exists() else ""
    except OSError as exc:
        raise _abort(f"could not read the decision log {decisions_path}: {exc}") from exc

    try:
        result = draft(
            record=record,
            venue=venue,
            balances=balances,
            balances_written_at=balances_written_at,
            positions=positions,
            positions_written_at=positions_written_at,
            log_rows=parse_decision_log(log_text),
            now=now,
            read_ticker=lambda: fetch_ticker(opener=_urlopen),
            read_feed=lambda: fetch_maintenance_feed(opener=_urlopen),
            exiting=exiting,
            discard=discard,
        )
    except DraftPlanError as exc:
        raise _abort(f"draft refused: {exc}") from exc

    plan_path = None
    if result.plan_text is not None:
        plan_path = out if out is not None else decisions_path.parent / f"{result.plan_id}.json"
        if plan_path.exists():
            raise _abort(f"{plan_path} already exists -- a drafted plan is never overwritten")
    try:
        if plan_path is not None:
            plan_path.parent.mkdir(parents=True, exist_ok=True)
            with plan_path.open("x") as plan_file:
                plan_file.write(result.plan_text + "\n")
    except OSError as exc:
        raise _abort(f"could not write the plan: {exc}") from exc
    try:
        decisions_path.parent.mkdir(parents=True, exist_ok=True)
        with decisions_path.open("a") as log:
            log.writelines(json.dumps(row, sort_keys=True) + "\n" for row in result.rows)
    except OSError as exc:
        written = f" -- {plan_path} was written without its rows; delete it before drafting again" if plan_path else ""
        raise _abort(f"could not append the decision rows: {exc}{written}") from exc

    typer.echo(result.report)
    if plan_path is not None:
        typer.echo(
            f"plan written to {plan_path} -- copy it to the engine host, run `zcrypto engine probe-plan <path> --check` there"
        )
    typer.echo(f"{len(result.rows)} decision row(s) appended to {decisions_path}")


@engine_app.command(name="opening-holdings")
def record_opening_holdings(
    balance_path: Path = typer.Option(
        ...,
        "--balance",
        help="Kraken's extended balance (BalanceEx) as JSON, exported on this workstation for the series' birth; the file's "
        "modification time dates it. Refused when it lists an order resting on a basket coin or on EUR, or a basket coin "
        "under an earn or staking code with a non-zero balance.",
    ),
    cycle_path: Path = typer.Option(
        ...,
        "--cycle",
        help="The newest cycle-<HH>.json; each coin's close is read from it. Refused when it carries no close for a basket coin.",
    ),
    birth: str = typer.Option(
        ...,
        "--birth",
        metavar="ISO_TS",
        help="The series' birth, an aware ISO-8601 instant: the first 4-hourly boundary after the balance export was "
        "written, and refused as any other.",
    ),
    out: Path = typer.Option(
        ...,
        "--out",
        help="Where the record is written, through a temporary sibling renamed over it.",
    ),
) -> None:
    """Record a tracking series' opening holdings: each basket coin's spot balance at the series' birth.

    Workstation-only, read-only towards the venue: it reads the balance export and the cycle record and writes one
    record, one row per basket coin -- its spot balance, the export's codes for it, and the cycle record's close --
    printing each coin's EUR at that close and their sum. Exits non-zero on any refusal, writing nothing."""
    # Lazy: both import nautilus-trader; `zcrypto --help` must never pay it.
    from cli.engine.flatten import wallet_base
    from cli.engine.node import next_boundary

    record = _read_draft_record(cycle_path)
    doc, written_at = _read_draft_export(balance_path, "balance")
    try:
        born = datetime.fromisoformat(birth)
    except ValueError as exc:
        raise _abort(f"--birth {birth!r} is not an ISO-8601 instant") from exc
    if born.utcoffset() is None:
        raise _abort(f"--birth {birth!r} is naive -- pass an aware instant, e.g. 2026-11-09T00:00:00+00:00")
    born = born.astimezone(timezone.utc)
    first_boundary = next_boundary(written_at)
    if born != first_boundary:
        raise _abort(
            f"--birth {born.isoformat()} is not {first_boundary.isoformat()}, the first 4-hourly boundary after the balance "
            f"export {balance_path} was written ({written_at.isoformat()}) -- a birth at or before the export can count again "
            "a fill the export already holds, and a later one can leave a fill between the two in neither"
        )
    bases = frozenset(_OPENING_BASES)
    try:
        parse_balance_export(doc, bases=bases)
    except DraftPlanError as exc:
        raise _abort(
            f"the balance export {balance_path} cannot open a series, refused by draft-plan's balance check: {exc}"
        ) from exc
    closes = record.closes or {}
    missing = [base for base in _OPENING_BASES if base not in closes]
    if missing:
        raise _abort(f"the cycle record {cycle_path} carries no close for {', '.join(missing)}")

    rows = {base: {"base": base, "codes": [], "balance": 0.0, "close": closes[base]} for base in _OPENING_BASES}
    for code, entry in doc.items():
        resolved = wallet_base(code, bases)
        if resolved is None or resolved[1]:
            continue
        rows[resolved[0]]["codes"].append(code)
        rows[resolved[0]]["balance"] += float(entry["balance"])
    document = {"schema_version": _OPENING_SCHEMA_VERSION, "birth": born.isoformat(), "rows": list(rows.values())}
    try:
        parse_opening_holdings(document)
    except EngineError as exc:
        raise _abort(f"the opening holdings would not read back: {exc}") from exc

    tmp_path = out.with_name(out.name + ".tmp")
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp_path.write_text(json.dumps(document, indent=2) + "\n")
        os.replace(tmp_path, out)
    except OSError as exc:
        tmp_path.unlink(missing_ok=True)
        raise _abort(f"could not write the opening holdings record {out}: {exc}") from exc

    total = 0.0
    for row in document["rows"]:
        eur = row["balance"] * row["close"]
        total += eur
        codes = ", ".join(row["codes"]) or "-"
        typer.echo(f"{row['base']:<5} {row['balance']:>18.10g}  {codes:<12} {eur:>12.2f} EUR at {row['close']:g}")
    typer.echo(f"total {total:.2f} EUR at the closes of {record.cycle_ts.isoformat()}, the series born at {born.isoformat()}")
    typer.echo(f"opening holdings written to {out}")
