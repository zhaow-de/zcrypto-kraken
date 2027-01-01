import contextlib
import fcntl
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import pytest

# This process's temporary files, and a child's that inherits TMPDIR, go under the checkout's gitignored `.tmp/`,
# not the inode-bounded tmpfs; set before the first `tmp_path`. The ceiling keeps them outside any repository for git.
TMP_ROOT = Path(__file__).resolve().parents[1] / ".tmp"
TMP_ROOT.mkdir(exist_ok=True)
tempfile.tempdir = str(TMP_ROOT)
os.environ["TMPDIR"] = str(TMP_ROOT)
os.environ["GIT_CEILING_DIRECTORIES"] = str(TMP_ROOT)

import cli.engine.cycle as cycle
from cli.logging.config import _TARGET_LOGGERS
from cli.registry import attempts
from cli.sealed import open_sealed_directories
from tests.retired_subjects import names_a_retired_subject
from tests.shards import parse_shard, shard_of
from tests.zcrypto_logger import zcrypto_logger_restored

_REAL_LOG_PATH, _REAL_ALLOWED_LOG_IDS = attempts.log_path, attempts.allowed_log_ids
SLOW_CASES = Path(__file__).resolve().parent / "slow-cases.txt"
CONSUMERS = TMP_ROOT.parent / "infra" / "scripts" / "consumers.sh"
_SLOW_DESELECTED = pytest.StashKey[int]()


def _git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(TMP_ROOT.parent), *args], capture_output=True, text=True)


def _slow_ledger() -> Path | None:
    """Where this branch's passed slow cases are recorded; None where every slow case runs and none is recorded."""
    if "CI" in os.environ or "GITHUB_ACTIONS" in os.environ or os.environ.get("ZCRYPTO_RERUN_SLOW") == "1":
        return None
    branch = _git("branch", "--show-current").stdout.strip()
    if branch in ("develop", "main"):
        return None
    if not branch:
        sha = _git("rev-parse", "--short", "HEAD").stdout.strip()
        return TMP_ROOT / "slow-passed" / f"detached-{sha}.txt" if sha else None
    return TMP_ROOT / "slow-passed" / f"{branch}.txt"


def _tree_is_head() -> bool:
    status = _git("status", "--porcelain")
    return status.returncode == 0 and not status.stdout


def _recorded(ledger: Path) -> dict[str, str | None]:
    records: dict[str, str | None] = {}
    for line in filter(None, (line.strip() for line in ledger.read_text().splitlines())):
        node, _, sha = line.rpartition(" ")
        if node and re.fullmatch(r"[0-9a-f]{40}([0-9a-f]{24})?", sha):
            records[node] = sha
        else:
            records[line] = None
    return records


def _direct_readers(paths: list[str]) -> dict[str, set[str]] | None:
    """Each path's `consumers.sh --direct` test readers, one call per path since its stdout is that path's readers alone;
    None when the script is absent or a call fails, so every case with a changed file runs."""
    if not CONSUMERS.is_file():
        return None
    readers: dict[str, set[str]] = {}
    for path in paths:
        run = subprocess.run(["bash", str(CONSUMERS), "--direct", path], cwd=TMP_ROOT.parent, capture_output=True, text=True)
        if run.returncode != 0:
            return None
        readers[path] = {line for line in run.stdout.splitlines() if line}
    return readers


def _still_passed(slow: list[pytest.Item], records: dict[str, str | None]) -> set[str]:
    changed: dict[str, set[str] | None] = {}
    for sha in {records[item.nodeid] for item in slow if records.get(item.nodeid)}:
        diff = _git("diff", "--name-only", "--no-renames", "-z", sha, "--")
        changed[sha] = set(diff.stdout.split("\0")) - {""} if diff.returncode == 0 else None
    paths = sorted(set().union(*(files for files in changed.values() if files)))
    readers = _direct_readers(paths) if paths else {}
    fresh = set()
    for item in slow:
        files = changed.get(records.get(item.nodeid) or "")
        if files is None or (files and readers is None):
            continue
        try:
            test_file = item.path.resolve().relative_to(TMP_ROOT.parent).as_posix()
        except ValueError:
            continue
        if test_file not in files and not any(test_file in readers.get(path, ()) for path in files):
            fresh.add(item.nodeid)
    return fresh


@pytest.fixture(autouse=True)
def _reset_metrics_sink():
    """A `command.run()` test that installs a sink and never clears it leaves a live closure -- an
    `ExecutionGate` on a deleted `tmp_path` -- firing in every later test of the same process, and
    `_update_metrics` logs what it raises instead of propagating, so the leak is silent: live HTTPS
    calls to api.kraken.com out of the unit suite. Clear it after every test, whatever the test did."""
    yield
    cycle.set_metrics_sink(None)


@pytest.fixture(autouse=True)
def _reset_executor_hooks():
    """The same hazard one module over: `command.run()` also installs `cli.engine.executor`'s
    module-level hooks, so a `run()` test leaves a live `_ExecutionMetrics` and an `_ExecGauges.update`
    bound to a dead registry firing inside every later test. Reached through `sys.modules` rather than
    an import so a run that never touches the executor does not pay nautilus-trader's import."""
    yield
    module = sys.modules.get("cli.engine.executor")
    if module is not None:
        module.set_executor_hooks()


@pytest.fixture(autouse=True)
def _no_closed_stream_zcrypto_handler():
    dead = [
        (name, handler)
        for name in _TARGET_LOGGERS
        for handler in logging.getLogger(name).handlers
        if getattr(getattr(handler, "stream", None), "closed", False)
    ]
    # Removed before the failure, so the leak fails the one test that inherits it, not every test after; a
    # `FileHandler`'s close flushes its closed stream, which raises.
    for name, handler in dead:
        logging.getLogger(name).removeHandler(handler)
        with contextlib.suppress(ValueError):
            handler.close()
    # `configure` set the level and `propagate` with the handler; both go back to a fresh `logging.Logger`'s.
    for logger in {logging.getLogger(name) for name, _ in dead}:
        logger.setLevel(logging.NOTSET)
        logger.propagate = True
    if dead:
        named = "; ".join(f"logger {name!r} carries {handler!r}" for name, handler in dead)
        pytest.fail(
            f"this test inherited a handler whose stream is closed -- {named}: a fixture wider than function scope "
            f"invoked the app, or called cli.logging.config.configure, outside the per-test restore, and the next record "
            f"on that logger writes '--- Logging error ---' to stderr. Wrap that call in tests/zcrypto_logger.py's "
            f"zcrypto_logger_restored().",
            pytrace=False,
        )


# After the guard, so the snapshot this restores never holds a handler the guard removed.
@pytest.fixture(autouse=True)
def _restore_zcrypto_logger(_no_closed_stream_zcrypto_handler):
    with zcrypto_logger_restored():
        yield


def _allowlisted(path: Path) -> frozenset[str]:
    return frozenset(attempts.parse_allowlist(path.read_text())) if path.is_file() else frozenset()


@pytest.fixture(autouse=True)
def _attempts_log_in_tmp_path(tmp_path):
    # A patcher of its own, so a test's `monkeypatch.undo()` never reaches these patches. The allowlist is read on
    # every call: a test writes or rewrites it after this fixture has run.
    patch = pytest.MonkeyPatch()
    patch.setattr(attempts, "log_path", lambda code_root: tmp_path / ".local" / "trial-attempts.jsonl")
    patch.setattr(attempts, "allowed_log_ids", lambda code_root: _allowlisted(tmp_path / "trial-attempt-logs.txt"))
    yield
    patch.undo()


@pytest.fixture(autouse=True)
def _attempts_log_kept_in_tmp_path(_attempts_log_in_tmp_path, monkeypatch, tmp_path):
    # Torn down before `monkeypatch` is undone, so it reads what the test patched through it.
    yield
    assert attempts.log_path is not _REAL_LOG_PATH, (
        "this test left cli.registry.attempts.log_path on the real resolution, which names the main checkout's trial-attempts log"
    )
    assert attempts.allowed_log_ids is not _REAL_ALLOWED_LOG_IDS, (
        "this test left cli.registry.attempts.allowed_log_ids on the real allowlist"
    )
    assert attempts.log_path(TMP_ROOT.parent).is_relative_to(tmp_path), (
        "this test left cli.registry.attempts.log_path resolving outside its tmp_path"
    )


# The nets keyed on the test files each covers, named one by one and never by a prefix: a file renamed out of its set
# loses the net silently, which tests/test_conftest_nets.py refuses for a file that imports the net's subject. Each net's
# body returns at once for a test outside its set.
OPS_DAILY_TESTS = (
    "test_ops_daily.py",
    "test_ops_daily_classify.py",
    "test_ops_daily_classify_hosts.py",
    "test_ops_daily_hosts.py",
    "test_ops_daily_readers.py",
    "test_ops_daily_soak.py",
)


@pytest.fixture(autouse=True)
def statements_off_the_mount(request, monkeypatch, tmp_path):
    """Under a parent that lists one entry, which the mount check reads as mounted."""
    if request.path.name not in OPS_DAILY_TESTS:
        return None
    root = tmp_path / "mnt" / "kraken-statements"
    (root.parent / "kraken-trades").mkdir(parents=True)
    monkeypatch.setattr(request.module.ops_daily, "STATEMENTS", root)
    return root


@pytest.fixture(autouse=True)
def memo_off_the_main_checkout(request, monkeypatch, tmp_path):
    """A queue with no dated field, so a case driving `main(["report"])` keeps its exit code where no memo exists."""
    if request.path.name not in OPS_DAILY_TESTS:
        return None
    memo = tmp_path / "memo.md"
    memo.write_text("## WORK-ITEMS QUEUE\n\n- ⬜ **an item that waits on no day**\n")
    monkeypatch.setattr(request.module.ops_daily, "MEMO", memo)
    return memo


@pytest.fixture(autouse=True)
def live_soak_run(request, monkeypatch):
    """Every test of `OPS_DAILY_TESTS` gets a refusing `soak_run`: a test that drives `main(["report"])` and forgets to
    stub it then fails loudly here instead of starting a real `soak-check` against the production journal mount from
    inside the suite. The cases that drive the runner itself take this fixture's value, which is the real one --
    `monkeypatch` has already replaced the module attribute by the time they run."""
    if request.path.name not in OPS_DAILY_TESTS:
        return None
    ops_daily = request.module.ops_daily
    real = ops_daily.soak_run

    def refuse(journal_dir):
        raise AssertionError(f"soak_run reached the live runner with {journal_dir} -- this test must stub it")

    monkeypatch.setattr(ops_daily, "soak_run", refuse)
    return real


@pytest.fixture(autouse=True)
def passing_rolling_head(request, monkeypatch):
    """Every test of `OPS_DAILY_TESTS` reads an ok rolling head, so a case driving `main(["report"])` keeps its exit code
    with no hub mounted. The reader's own cases take this fixture's value, which is the real reader."""
    if request.path.name not in OPS_DAILY_TESTS:
        return None
    ops_daily = request.module.ops_daily
    real = ops_daily.read_rolling_head

    def passing(*, now, root, tape_root):
        return ops_daily.Check(ops_daily.ROLLING_CHECK, str(root), ok=True, value="head stubbed by the suite")

    monkeypatch.setattr(ops_daily, "read_rolling_head", passing)
    return real


# The research command's tests and those that borrow their helpers: no case reaches the committed registry, ledger or
# trial-attempts log, or reads the checkout's own HEAD.
RESEARCH_TESTS = (
    "test_registry_replay.py",
    "test_research_c3_asopr_reentry.py",
    "test_research_command.py",
    "test_research_b1_conditioning.py",
    "test_research_b1_hourly_exit.py",
    "test_research_b1_hourly_rv.py",
    "test_research_b1_volume.py",
    "test_research_b2.py",
    "test_research_b2_fixtures.py",
    "test_research_b2_full.py",
    "test_research_b2_liq_derisk_threshold.py",
    "test_research_b2_liq_tape_reading.py",
    "test_research_b2_overlays.py",
    "test_research_b2_reentries.py",
    "test_research_b2_rerisk_reading.py",
    "test_research_b2_second_signal_reading.py",
    "test_research_b2_signal_reading.py",
    "test_research_b3_btc_overlay.py",
    "test_research_b3_rank_tilt.py",
    "test_research_b3_tilt_slow.py",
    "test_research_b4_leg_reading.py",
    "test_research_b4_ratio_legs.py",
    "test_research_b4_sol_noborrow_rolling.py",
    "test_research_command_attempts.py",
    "test_research_cost_keywords.py",
    "test_research_subjects_contract.py",
    "test_research_p1_reprice.py",
    "test_research_p1_revalidation.py",
    "test_research_p1_revalidation_2.py",
    "test_research_p1_revalidation_3.py",
    "test_research_r1_coin_ranking.py",
    "test_research_s1_short.py",
    "test_research_tier6.py",
)
# The research command's own tests alone: the replays read the real liquidations blocks.
LIQUIDATIONS_TESTS = (
    "test_research_b1_conditioning.py",
    "test_research_b1_hourly_exit.py",
    "test_research_b1_hourly_rv.py",
    "test_research_b1_volume.py",
    "test_research_b2.py",
    "test_research_b2_fixtures.py",
    "test_research_b2_full.py",
    "test_research_b2_liq_derisk_threshold.py",
    "test_research_b2_liq_tape_reading.py",
    "test_research_b2_overlays.py",
    "test_research_b2_reentries.py",
    "test_research_b2_rerisk_reading.py",
    "test_research_b2_second_signal_reading.py",
    "test_research_b2_signal_reading.py",
    "test_research_b3_btc_overlay.py",
    "test_research_b3_rank_tilt.py",
    "test_research_b3_tilt_slow.py",
    "test_research_b4_leg_reading.py",
    "test_research_b4_ratio_legs.py",
    "test_research_b4_sol_noborrow_rolling.py",
    "test_research_command.py",
    "test_research_command_attempts.py",
    "test_research_cost_keywords.py",
    "test_research_subjects_contract.py",
    "test_research_tier6.py",
)


@pytest.fixture(autouse=True)
def _registry_default_off_the_committed_ledger(request, tmp_path, monkeypatch):
    """`TrialRegistry(registry or _REGISTRY).append` writes wherever `_REGISTRY` points, so no test of `RESEARCH_TESTS`
    may start or end with it on the committed ledger."""
    if request.path.name not in RESEARCH_TESTS:
        yield
        return
    from cli.research import command as research_command

    monkeypatch.setattr("cli.research.command._REGISTRY", tmp_path / "unanchored-registry.jsonl")
    yield
    assert research_command._REGISTRY != TMP_ROOT.parent / "docs" / "reference" / "trial-registry.jsonl", (
        "this test left cli.research.command._REGISTRY on the committed trial registry"
    )


@pytest.fixture(autouse=True)
def _ledger_default_off_the_committed_file(request, tmp_path, monkeypatch):
    """`ReadingLedger(ledger or _LEDGER).append` writes wherever `_LEDGER` points, so no test of `RESEARCH_TESTS` may
    start or end with it on the committed readings ledger."""
    if request.path.name not in RESEARCH_TESTS:
        yield
        return
    from cli.research import command as research_command
    from tests.test_trial_registry_provenance import LEDGER

    monkeypatch.setattr("cli.research.command._LEDGER", tmp_path / "unanchored-ledger.jsonl")
    yield
    assert research_command._LEDGER != LEDGER, "this test left cli.research.command._LEDGER on the committed readings ledger"


@pytest.fixture(autouse=True)
def _clean_tree(request, monkeypatch):
    """The register path reads the code root's HEAD and status: no verdict of `RESEARCH_TESTS` may depend on the checkout
    it runs in."""
    if request.path.name not in RESEARCH_TESTS:
        return
    from cli.research import command as research_command

    monkeypatch.setattr(research_command, "_tree_state", lambda root: ("a" * 40, ""))


@pytest.fixture(autouse=True)
def _attempts_log(request, tmp_path, monkeypatch, _attempts_log_in_tmp_path) -> Path | None:
    if request.path.name not in RESEARCH_TESTS:
        return None
    from cli.registry import budget

    path = attempts.log_path(TMP_ROOT.parent)
    path.parent.mkdir(parents=True)
    log_id = attempts.init_log(path, host="zcrypto-test")
    (tmp_path / "trial-attempt-logs.txt").write_text(f"{log_id} zcrypto-test\n")
    monkeypatch.setattr(attempts, "landed", lambda code_root, registry, ledger: attempts.files_landed(registry, ledger))
    monkeypatch.setitem(budget.BUCKET_OF, "STUB", None)
    return path


@pytest.fixture(autouse=True)
def _liquidations_blocks_unattested(request, monkeypatch):
    """Keeps the read guard inert over a fixture's synthetic `liquidations-daily` and `liquidations-frozen`."""
    if request.path.name not in LIQUIDATIONS_TESTS:
        return
    from cli.data import sync

    attested = sync._sidecar_by_dataset()
    blocks = ("liquidations-daily", "liquidations-frozen")
    monkeypatch.setattr(sync, "_sidecar_by_dataset", lambda: {name: s for name, s in attested.items() if name not in blocks})


# The engine executor's tests and the one file that borrows their doubles. `cli.engine.executor` is imported inside each
# net's gated branch alone, so a run that never touches the executor pays no nautilus import.
EXECUTOR_TESTS = (
    "test_engine_executor.py",
    "test_engine_executor_boundary.py",
    "test_engine_executor_cache_restore.py",
    "test_engine_executor_equity.py",
    "test_engine_executor_events.py",
    "test_engine_executor_external.py",
    "test_engine_executor_kill.py",
    "test_engine_executor_ladder.py",
    "test_engine_executor_ladder_cancels.py",
    "test_engine_executor_one_door.py",
    "test_engine_executor_plan_walls.py",
    "test_engine_executor_reread.py",
    "test_engine_executor_restart.py",
    "test_engine_executor_restored_intents.py",
    "test_engine_executor_submit.py",
    "test_engine_executor_venue_reads.py",
    "test_engine_executor_watchdog.py",
    "test_engine_executor_withdrawal.py",
    "test_engine_metrics.py",
)
_VERIFIED_VERSION = "1.230.0"  # in cli/engine/order-semantics-verified.json


# The running-nautilus gate input is held VERIFIED so it contributes no reason to any verdict of `EXECUTOR_TESTS`: left
# to the real interpreter those files would assert against whatever version happens to be installed, and would flip
# wholesale on the next bump.
@pytest.fixture(autouse=True)
def _nautilus_verified(request, monkeypatch):
    if request.path.name not in EXECUTOR_TESTS:
        return
    monkeypatch.setattr("cli.engine.execgate._installed_nautilus_version", lambda: _VERIFIED_VERSION)


@pytest.fixture(autouse=True)
def _no_production_venue_read(request, monkeypatch):
    """The executor's default venue read, venue cancel and holdings read are a real client on the
    trade credentials, and a developer's shell may hold them. A test of `EXECUTOR_TESTS` that needs the venue's orders
    hands the executor its own reader, one that needs the re-cancel its own canceller, and `_executor`
    hands every case an empty holdings answer and every leg `TRADING`; reaching a default fails the
    test through every `except Exception` on the way, because `pytest.fail` raises a BaseException. The
    cancel's wrap, the two holdings reads' -- `read_venue_book`, the seam's default, and
    `read_venue_holdings`, which answers through it -- the status read's and the free-margin read's let a call with a
    `base_url` through, the loopback cases' own, since those reach the real client on purpose."""
    if request.path.name not in EXECUTOR_TESTS:
        return
    import cli.engine.executor as executor_module

    def _refuse(since, **kwargs):
        pytest.fail(f"a test reached the production venue read (since {since.isoformat()}) -- pass venue_orders")

    cancel = executor_module.cancel_venue_order

    def _refuse_cancel(venue_order_id, instrument_id, *, base_url=None):
        if base_url is None:
            pytest.fail(f"a test reached the production venue cancel ({venue_order_id}) -- pass venue_cancel")
        return cancel(venue_order_id, instrument_id, base_url=base_url)

    holdings = executor_module.read_venue_holdings

    def _refuse_holdings(*, base_url=None):
        if base_url is None:
            pytest.fail("a test reached the production venue holdings read -- pass venue_holdings")
        return holdings(base_url=base_url)

    book = executor_module.read_venue_book

    def _refuse_book(*, base_url=None):
        if base_url is None:
            pytest.fail("a test reached the production venue book read -- pass venue_holdings")
        return book(base_url=base_url)

    statuses = executor_module.read_instrument_statuses

    def _refuse_statuses(*, base_url=None):
        if base_url is None:
            pytest.fail("a test reached the production instrument status read -- pass instrument_statuses")
        return statuses(base_url=base_url)

    def _refuse_fills(since, **kwargs):
        pytest.fail(f"a test reached the production venue fills read (since {since.isoformat()}) -- pass venue_fills")

    def _refuse_positions(**kwargs):
        pytest.fail("a test reached the production venue positions read -- pass venue_positions")

    free_margin = executor_module.read_free_margin

    def _refuse_free_margin(*, base_url=None):
        if base_url is None:
            pytest.fail("a test reached the production free-margin read -- pass venue_free_margin")
        return free_margin(base_url=base_url)

    monkeypatch.setattr(executor_module, "read_venue_orders", _refuse)
    monkeypatch.setattr(executor_module, "cancel_venue_order", _refuse_cancel)
    monkeypatch.setattr(executor_module, "read_venue_holdings", _refuse_holdings)
    monkeypatch.setattr(executor_module, "read_venue_book", _refuse_book)
    monkeypatch.setattr(executor_module, "read_instrument_statuses", _refuse_statuses)
    # `raising=False`: the two reads land with their source fence, and the cases fail on their own terms before it.
    monkeypatch.setattr(executor_module, "read_venue_fills", _refuse_fills, raising=False)
    monkeypatch.setattr(executor_module, "read_venue_positions", _refuse_positions, raising=False)
    monkeypatch.setattr(executor_module, "read_free_margin", _refuse_free_margin)


@pytest.fixture(autouse=True)
def _the_tick_backstop_never_fires(request):
    """`on_timer`'s catch-all is a backstop for the unforeseen, not a mechanism any test may lean on:
    every refusal below has its own named path, so a test that goes green WHILE the backstop fires
    fails instead.

    Deliberately NOT `caplog`, blind here twice over: its handler sits on the ROOT logger and
    `cli.logging.config.configure` sets `zcrypto.propagate = False`, and `caplog.records` is
    PHASE-scoped, so a teardown-time read returns a list emptied moments earlier. An own handler on
    the executor's own logger, with the logger's level forced for the duration, dodges both."""
    if request.path.name not in EXECUTOR_TESTS:
        yield
        return
    records: list[logging.LogRecord] = []

    class _Collect(logging.Handler):
        def emit(self, record):
            records.append(record)

    log = logging.getLogger("zcrypto.engine.executor")
    handler = _Collect(level=logging.ERROR)
    previous_level = log.level
    log.setLevel(logging.DEBUG)  # a logger's own level wins over any ancestor a CLI test configured
    log.addHandler(handler)
    try:
        yield
    finally:
        log.removeHandler(handler)
        log.setLevel(previous_level)
    assert [r.getMessage() for r in records if "dropping the running plan" in r.getMessage()] == []


@pytest.fixture
def kill_trip_expected():
    """Requested by the tests that CONSTRUCT a kill trip. Requesting it is also what disarms the
    guard below, so a test that trips the switch without saying so fails."""
    return None


@pytest.fixture(autouse=True)
def _no_unannounced_kill_trip(request):
    """A trip creates a latching file no code may clear and stops this engine for good, so every
    OTHER test of `EXECUTOR_TESTS` is a healthy neighbour that must not cause one. Runs both ways: an
    announcing test that does NOT trip fails too. Watches the executor's own logger for the reasons
    `_the_tick_backstop_never_fires` gives."""
    if request.path.name not in EXECUTOR_TESTS:
        yield
        return
    records: list[logging.LogRecord] = []

    class _Collect(logging.Handler):
        def emit(self, record):
            records.append(record)

    log = logging.getLogger("zcrypto.engine.executor")
    handler = _Collect(level=logging.CRITICAL)
    previous_level = log.level
    log.setLevel(logging.DEBUG)
    log.addHandler(handler)
    try:
        yield
    finally:
        log.removeHandler(handler)
        log.setLevel(previous_level)
    tripped = [r.getMessage() for r in records if "kill switch tripped" in r.getMessage()]
    if "kill_trip_expected" in request.fixturenames:
        assert tripped, "this construction was supposed to trip the kill switch and did not"
    else:
        assert tripped == []


def pytest_addoption(parser):
    parser.addoption("--shard", type=parse_shard, metavar="K/N", help="run only the K-th of the suite's N parts (tests/shards.py)")


@pytest.hookimpl(wrapper=True)
def pytest_collection_modifyitems(config, items):
    """A `-k` that matches no test exits 5, "no tests ran", which reads green to anything judging a run by its code
    alone -- and a recorded probe whose selector selects nothing is a verdict nothing earned.

    A wrapper, because both numbers exist only here -- what collection found, and what survived the deselection,
    which a plain hookimpl in this file runs before and a `trylast` one after. The line blames none of the selectors
    it names, because the two numbers do not say what emptied the run. Deliberately silent: a run with no `-k`,
    which has no expression to name and where pytest's own line already stands alone; `--collect-only`, where an
    empty selection is the answer to the question asked; and a run that collected nothing at all, where there was
    nothing to select and the run's own answer -- an ERRORS block, or an empty path -- already stands."""
    # `slow` is a case's mark, named only in the list beside this file; set before the yield, so `-m` deselects on it.
    # A scratch tree that copies this file alone (tests/test_empty_k_guard.py) has no list, and nothing there is slow.
    lines = SLOW_CASES.read_text().splitlines() if SLOW_CASES.is_file() else []
    listed = {line.strip() for line in lines if line.strip() and not line.startswith("#")}
    slow = [item for item in items if item.nodeid in listed]
    for item in slow:
        item.add_marker(pytest.mark.slow)
    # `retired` the same way, from the parametrisation: a closed trial's subject case, which CI deselects.
    for item in items:
        if names_a_retired_subject(item):
            item.add_marker(pytest.mark.retired)
    collected = len(items)
    shard = config.getoption("shard", None)
    if shard is not None:
        part, count = shard
        config.hook.pytest_deselected(items=[item for item in items if shard_of(item.nodeid, count) != part])
        items[:] = [item for item in items if shard_of(item.nodeid, count) == part]
    result = yield
    # After the yield, so a run whose `-m` or `-k` left no slow case pays for no `git diff` and no consumers.sh call.
    kept = [item for item in items if item.nodeid in listed]
    ledger = _slow_ledger() if kept else None
    if ledger is not None and ledger.is_file():
        done = _still_passed(kept, _recorded(ledger))
        if done:
            config.hook.pytest_deselected(items=[item for item in items if item.nodeid in done])
            items[:] = [item for item in items if item.nodeid not in done]
        config.stash[_SLOW_DESELECTED] = len(done)
        if hasattr(config, "workeroutput"):
            config.workeroutput["slow_deselected"] = len(done)
    expression = config.option.keyword
    if expression and collected and not items and not config.option.collectonly:
        given = [f"-k '{expression}'"]
        if config.option.markexpr:
            given.append(f"-m '{config.option.markexpr}'")
        for prefix in config.option.deselect or []:
            given.append(f"--deselect '{prefix}'")
        if shard is not None:
            given.append(f"--shard {part}/{count}")
        print(
            f"conftest: NO TEST SELECTED -- the selection left 0 of {collected} collected, so nothing ran "
            f"and this run's exit code is not a pass. Selectors this hook reads: {', '.join(given)}.",
            file=sys.stderr,
        )
    return result


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    if report.when == "call" and report.passed and item.get_closest_marker("slow"):
        ledger = _slow_ledger()
        if ledger is not None and _tree_is_head() and (head := _git("rev-parse", "HEAD").stdout.strip()):
            ledger.parent.mkdir(parents=True, exist_ok=True)
            with ledger.open("a") as f:
                f.write(f"{item.nodeid} {head}\n")
    return report


@pytest.hookimpl(optionalhook=True)
def pytest_testnodedown(node, error):
    # Under xdist only the workers collect, and each deselects the same cases: one worker's count is the run's.
    count = getattr(node, "workeroutput", {}).get("slow_deselected", 0)
    node.config.stash[_SLOW_DESELECTED] = max(count, node.config.stash.get(_SLOW_DESELECTED, 0))


def pytest_sessionfinish(session):
    # A test may seal what it writes; left sealed under a checkout's `.tmp/`, it stops `git worktree remove` on every
    # reader's and the nightly's worktree.
    if (basetemp := getattr(getattr(session.config, "_tmp_path_factory", None), "_basetemp", None)) is not None:
        open_sealed_directories(basetemp)


# The run log under the common git dir, one line per run `_log_run` logs; `infra/scripts/message-result-line.py` reads it
# by this name.
RUN_LOG = "zcrypto-pytest-runs.jsonl"
RUN_LOG_CAP = 2 * 1024 * 1024
_ANSI = re.compile(r"\x1b\[[0-9;]*m")
_RUN_START = pytest.StashKey[tuple[str, str, str] | None]()


def _working_tree(top: str, index: str) -> str:
    """The tree `git add -A` would stage, built in a copy of the index so the real one is untouched."""
    with tempfile.TemporaryDirectory(dir=TMP_ROOT) as scratch:
        copy = Path(scratch) / "index"
        if Path(index).is_file():
            shutil.copy2(index, copy)
        env = {**os.environ, "GIT_INDEX_FILE": str(copy)}
        subprocess.run(["git", "-C", top, "add", "-A"], env=env, check=True, capture_output=True)
        return subprocess.run(["git", "-C", top, "write-tree"], env=env, check=True, capture_output=True, text=True).stdout.strip()


def _run_tree() -> tuple[str, str, str] | None:
    """The working tree's tree id, the top level and the common git dir, or None; the top-level check refuses a copy of
    this file in a scratch tree that is no repository, which finds the enclosing one."""
    if "CI" in os.environ or "GITHUB_ACTIONS" in os.environ:
        return None
    paths = _git("rev-parse", "--path-format=absolute", "--show-toplevel", "--git-common-dir", "--git-path", "index")
    if paths.returncode != 0:
        return None
    top, common, index = paths.stdout.splitlines()[:3]
    if Path(top).resolve() != TMP_ROOT.parent.resolve():
        return None
    return _working_tree(top, index), top, common


def pytest_configure(config):
    # A `--basetemp` outside this checkout's `.tmp/` takes a ceiling of its own: under another checkout's `.tmp/`, git
    # finds that checkout from a `tmp_path`.
    if given := getattr(config.option, "basetemp", None):
        os.environ["GIT_CEILING_DIRECTORIES"] += os.pathsep + str(Path(os.path.abspath(given)).resolve())
    # A run is logged only over the tree it started over, so a file changed while it runs is in no entry; an xdist
    # worker's summary is printed nowhere, so a worker takes no start and logs nothing.
    with contextlib.suppress(Exception):
        config.stash[_RUN_START] = None if hasattr(config, "workerinput") else _run_tree()


def _log_run(config: pytest.Config, summary: str) -> None:
    start = config.stash.get(_RUN_START, None)
    if not summary or start is None or _run_tree() != start:
        return
    tree, top, common = start
    entry = {
        "ts": datetime.now(UTC).isoformat(timespec="seconds"),
        "tree": tree,
        "head": _git("rev-parse", "--verify", "-q", "HEAD").stdout.strip(),
        "dir": os.path.relpath(Path(config.invocation_params.dir).resolve(), Path(top).resolve()),
        "args": list(config.invocation_params.args),
        "summary": summary,
    }
    log = Path(common) / RUN_LOG
    with (Path(common) / "zcrypto-pytest-runs.flock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with log.open("a") as f:
            f.write(json.dumps(entry) + "\n")
        if log.stat().st_size > RUN_LOG_CAP:
            kept = log.read_bytes()[-(RUN_LOG_CAP // 2) :]
            fresh = log.with_name(RUN_LOG + ".new")
            fresh.write_bytes(kept[kept.index(b"\n") + 1 :])
            os.replace(fresh, log)


def _tee_summary(reporter: pytest.TerminalReporter, config: pytest.Config) -> None:
    """The summary line the reporter prints next also goes to `_log_run`, whose failure the run never sees."""
    summary_stats, write_sep, write_line = reporter.summary_stats, reporter.write_sep, reporter.write_line
    printed: list[str] = []

    def tee_sep(sep, title=None, *args, **kwargs):
        printed.append(title or "")
        return write_sep(sep, title, *args, **kwargs)

    def tee_line(line, *args, **kwargs):
        printed.append(str(line))
        return write_line(line, *args, **kwargs)

    def tee() -> None:
        reporter.write_sep, reporter.write_line = tee_sep, tee_line
        try:
            summary_stats()
        finally:
            reporter.write_sep, reporter.write_line = write_sep, write_line
        with contextlib.suppress(Exception):
            if printed:
                _log_run(config, _ANSI.sub("", printed[-1]).strip())

    reporter.summary_stats = tee


def pytest_terminal_summary(terminalreporter, config):
    with contextlib.suppress(Exception):
        _tee_summary(terminalreporter, config)
    if count := config.stash.get(_SLOW_DESELECTED, 0):
        terminalreporter.write_line(
            f"conftest: {count} slow case(s) deselected -- each passed at a commit since which no file its test file "
            f"names (consumers.sh --direct) has changed, per {_slow_ledger()}; ZCRYPTO_RERUN_SLOW=1 runs them again"
        )
