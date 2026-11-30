"""TDD for `infra/scripts/ops_daily.py`'s host reads, each through `infra/scripts/host_run_sh.py`'s judge, and for the
rolling canonical's head on the hub, the pass they reach reading `infra/scripts/grafana_auth.py`; each is named here
so `infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import hashlib
import inspect
import json
import os
import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from tests.ops_daily_fixtures import (
    _GIB,
    _a_current_soak_payload,
    _assert_the_wrapper_route,
    _host_answering,
    _report,
    _soak_answering,
    _wrapper_runs,
    host_run_sh,
    ops_daily,
)
from tests.rolling_fixtures import SEAM, line_bytes, write_chain

_UPGRADE_NOW = datetime(2026, 9, 6, 12, 0, tzinfo=timezone.utc)


def _upgrade(runner):
    return ops_daily.read_unattended_upgrades(now=_UPGRADE_NOW, runner=runner)


def test_the_measured_host_reading_passes_and_costs_exactly_one_host_read():
    """The true positive: the reading main took off `zcrypto` passes, names when the upgrade ran, and
    reaches the host once -- the four upgrade values and the reboot read travel in the same block."""
    runner = _host_answering()
    check = _upgrade(runner)
    assert check.ok is True, check.value
    assert _report(verdict=[check]).exit_code == 0
    assert "last run 2026-09-06T06:38:58Z" in check.value, check.value
    assert "reboot" not in check.value, check.value
    assert runner.calls == [ops_daily.UPGRADE_READ], runner.calls


def test_the_judge_admits_every_block_ops_daily_hands_the_wrapper(monkeypatch):
    """The route cases fake `subprocess.run`, so they pass whether or not the judge would refuse a block."""
    aliases = host_run_sh.fleet_ssh_aliases((ops_daily.REPO_ROOT / "docs/reference/fleet.md").read_text())
    names = set(aliases) | set(aliases.values()) | {ops_daily.host_label(h) for h in aliases}
    handed = {ops_daily.ssh_alias(name) for name in names}
    assert handed == set(aliases.values()), handed
    roots = ops_daily._READ_SAFE_DIRS + ops_daily._READ_SAFE_FILES
    calls = _wrapper_runs(monkeypatch, "/var/log/syslog\n")
    for alias in sorted(handed):
        for root in roots:
            ops_daily.host_resolve(alias, [root])
    assert len(calls) == len(handed) * len(roots), calls
    sent = [(read.alias, read.block) for read in (ops_daily.AGENTBOARD_READ, ops_daily.UPGRADE_READ)]
    sent += [(argv[-1], kwargs["input"]) for argv, kwargs in calls]
    refused = [(alias, block, host_run_sh.judge_block(block, alias, aliases)) for alias, block in sent]
    assert [r for r in refused if r[2] is not None] == [], refused


def test_a_refusal_the_wrapper_names_on_stderr_reaches_the_rows_value(monkeypatch):
    """A refusal's rule and a record failure travel on the wrapper's stderr; dropped, the row reads an exit
    number a reader cannot act on."""
    line = "host-run: REFUSED (secrets) — cat would read a credential file; the owner's line\n"
    _wrapper_runs(monkeypatch, "", rc=65, stderr=line)
    check = ops_daily.read_unattended_upgrades(now=_UPGRADE_NOW, runner=ops_daily.host_read)
    assert check.value.startswith("unreadable: "), check.value
    assert "exit status 65" in check.value and line.strip() in check.value, check.value
    assert _report(verdict=[check]).exit_code == 2


@pytest.mark.parametrize(
    ("reader", "alias", "read"),
    [
        (lambda runner: ops_daily.read_unattended_upgrades(now=_UPGRADE_NOW, runner=runner), "zcrypto", "UPGRADE_READ"),
        (lambda runner: ops_daily.read_agentboard_cgroup(runner=runner), "hp", "AGENTBOARD_READ"),
    ],
    ids=["upgrade", "agentboard"],
)
def test_each_host_check_reads_through_the_wrapper_with_its_block_on_stdin(monkeypatch, reader, alias, read):
    """The live runner hands the wrapper the alias and the block, and the row names that route."""
    block = getattr(ops_daily, read).block
    calls = _wrapper_runs(monkeypatch, _host_answering()(getattr(ops_daily, read)))
    check = reader(ops_daily.host_read)
    assert not check.value.startswith("unreadable"), check.value
    (call,) = calls
    _assert_the_wrapper_route(call, alias, block)
    assert check.expr.startswith(f"infra/scripts/host-run.sh --timeout {call[0][2]} {alias} <<< "), check.expr


@pytest.mark.parametrize("result", ["exit-code", "timeout", "signal"])
def test_a_result_other_than_success_is_attention(result):
    """`Result` is read as a value, not as a presence: any non-`success` word systemd records fails."""
    check = _upgrade(_host_answering(Result=result))
    assert check.ok is False, check.value
    assert _report(verdict=[check]).exit_code == 1


def test_a_non_zero_exec_status_fails_even_beside_a_result_that_reads_success():
    """Both fields are read, never one: a check resting on `Result` alone passes a run whose recorded
    exit status is non-zero."""
    check = _upgrade(_host_answering(ExecMainStatus="1"))
    assert check.ok is False, check.value
    assert "Result=success" in check.value, check.value
    assert _report(verdict=[check]).exit_code == 1


def test_a_stamp_older_than_the_bound_fails_where_the_unit_fields_still_read_healthy():
    """A timer that stopped firing leaves `Result` and `ExecMainStatus` frozen at their last healthy
    values, so the stamp's age is the only reading that catches it -- and it is the one that reads."""
    stale = _UPGRADE_NOW - (ops_daily.UPGRADE_STALE_AFTER + timedelta(hours=1))
    check = _upgrade(_host_answering(StampEpoch=str(int(stale.timestamp()))))
    assert check.ok is False, check.value
    assert "Result=success, ExecMainStatus=0" in check.value, check.value
    assert _report(verdict=[check]).exit_code == 1


@pytest.mark.parametrize(("past_bound", "ok"), [(-timedelta(minutes=1), True), (timedelta(minutes=1), False)])
def test_the_staleness_bound_is_two_days_on_both_of_its_sides(past_bound, ok):
    """A minute inside two days passes and a minute outside fails. Two days is the decided value, not
    a value read back out of the code: the stamps under `/var/lib/apt/periodic/` were measured about
    a day apart, so a bound narrowed to one would report that normal spread as a stopped timer."""
    stamp = _UPGRADE_NOW - (timedelta(days=2) + past_bound)
    check = _upgrade(_host_answering(StampEpoch=str(int(stamp.timestamp()))))
    assert check.ok is ok, check.value


# Spelt out rather than read from `UPGRADE_STAMP`, which a swap would carry with it -- the same
# reason the bound above is the literal `timedelta(days=2)`.
_UPGRADE_STAMP = "/var/lib/apt/periodic/unattended-upgrades-stamp"


def test_the_staleness_arm_reads_the_stamp_the_upgrade_itself_writes():
    """`update-stamp` in the same directory is touched by the download half on days no upgrade ran, so
    an arm pointed there would read fresh on exactly the stopped-timer host it exists to catch."""
    assert ops_daily.UPGRADE_STAMP == _UPGRADE_STAMP, ops_daily.UPGRADE_STAMP
    assert f"stat -c %Y {_UPGRADE_STAMP} " in ops_daily.UPGRADE_READ.block, ops_daily.UPGRADE_READ


def test_no_field_the_upgrade_reader_reads_is_dropped_from_the_block():
    """`RebootRequired` and `RebootPkgs` are read with `fields.get(...)`, so dropping either costs
    narration and no verdict: the row still reads PASS. The four read with `fields[...]` raise
    KeyError, which `_UNREACHABLE` turns into an `unreadable` row.
    """
    body = ops_daily.UPGRADE_READ.block
    assert " -p Result -p ExecMainStatus -p ExecMainExitTimestamp;" in body, body
    for echoed in ("StampEpoch", "RebootRequired", "RebootPkgs"):
        assert f'echo "{echoed}=' in body, (echoed, body)


def test_an_empty_exit_timestamp_after_a_reboot_is_a_reading_and_the_stamp_decides():
    check = _upgrade(_host_answering(ExecMainExitTimestamp=""))
    assert not check.value.startswith("unreadable"), check.value
    assert "no exit recorded" in check.value, check.value
    assert check.ok is True, check.value
    assert _report(verdict=[check]).exit_code == 0


def test_an_empty_exit_timestamp_beside_a_stale_stamp_is_attention():
    stale = _UPGRADE_NOW - (ops_daily.UPGRADE_STALE_AFTER + timedelta(hours=1))
    check = _upgrade(_host_answering(ExecMainExitTimestamp="", StampEpoch=str(int(stale.timestamp()))))
    assert "no exit recorded" in check.value, check.value
    assert check.ok is False, check.value
    assert _report(verdict=[check]).exit_code == 1


@pytest.mark.parametrize("result", ["exit-code", "resources", "start-limit-hit"])
def test_an_empty_exit_timestamp_beside_a_failed_result_is_attention(result):
    check = _upgrade(_host_answering(ExecMainExitTimestamp="", Result=result))
    assert "no exit recorded" in check.value, check.value
    assert check.ok is False, check.value
    assert _report(verdict=[check]).exit_code == 1


def test_a_unit_that_never_ran_is_unreadable_rather_than_the_pass_its_two_fields_alone_would_give():
    """`Result=success` and `ExecMainStatus=0` are what systemd reports for a unit that has NEVER run,
    with `ExecMainExitTimestamp` empty and no stamp written -- so those two fields alone cannot pass a
    host whose upgrade has never happened."""
    check = _upgrade(_host_answering(ExecMainExitTimestamp="", StampEpoch=""))
    assert check.value.startswith("unreadable: "), check.value
    assert _report(verdict=[check]).exit_code == 2


def test_an_exit_timestamp_present_but_unparseable_stays_unreadable():
    check = _upgrade(_host_answering(ExecMainExitTimestamp="n/a"))
    assert check.value.startswith("unreadable: "), check.value
    assert _report(verdict=[check]).exit_code == 2


def test_an_exit_timestamp_absent_from_the_answer_stays_unreadable():
    answer = _host_answering()(ops_daily.UPGRADE_READ)
    kept = "".join(f"{line}\n" for line in answer.splitlines() if not line.startswith("ExecMainExitTimestamp="))
    check = ops_daily.read_unattended_upgrades(now=_UPGRADE_NOW, runner=lambda read: kept)
    assert check.value.startswith("unreadable: "), check.value
    assert _report(verdict=[check]).exit_code == 2


@pytest.mark.parametrize(
    "failure",
    [
        subprocess.CalledProcessError(65, "host-run.sh"),
        subprocess.CalledProcessError(124, "host-run.sh"),
        subprocess.CalledProcessError(255, "host-run.sh"),
        subprocess.TimeoutExpired("host-run.sh", 60),
        OSError("host-run.sh: no such file"),
    ],
    ids=["refused", "wrapper timeout", "ssh failed", "timeout", "no wrapper"],
)
def test_a_host_the_pass_could_not_reach_is_unreadable_never_a_failed_patch(failure):
    """Every way the live runner can fail is exit 2, the code for a source that could not be read: a
    FAIL here would blame the host's patching for a dropped connection."""

    def runner(read):
        raise failure

    check = ops_daily.read_unattended_upgrades(now=_UPGRADE_NOW, runner=runner)
    assert check.value.startswith("unreadable: "), check.value
    assert _report(verdict=[check]).exit_code == 2


def test_a_pending_reboot_names_its_packages_and_moves_no_verdict():
    """`node_reboot_required` already carries the flag; this line carries the WHY an operator picking
    an attended window wants. A pending reboot is not a failed upgrade, so `ok` and the exit code are
    the ones a host with no flag gets -- conflated, the check would read attention every day between a
    kernel patch and its window and bury the failed patch it exists to surface."""
    check = _upgrade(_host_answering(RebootRequired="yes", RebootPkgs="linux-image-6.1.0-40-amd64 linux-base "))
    assert "reboot pending: linux-image-6.1.0-40-amd64 linux-base" in check.value, check.value
    # The exit code first, because it is the surface the conflation would move: a pass reading
    # attention is what an operator sees, and `ok` is only how it got there.
    assert _report(verdict=[check]).exit_code == 0, check.value
    assert check.ok is True, check.value


def test_a_flag_without_its_package_list_is_a_reported_state_never_an_error():
    """A missing `.pkgs` beside a set flag is reported as the state it is, not as an unreadable source
    and not as a failure."""
    check = _upgrade(_host_answering(RebootRequired="yes"))
    assert "reboot pending: flag set, packages unknown" in check.value, check.value
    assert not check.value.startswith("unreadable: "), check.value
    assert _report(verdict=[check]).exit_code == 0, check.value
    assert check.ok is True, check.value


def test_the_runner_is_keyword_only_and_carries_no_live_default():
    """No default a test can take silently: one that forgets its runner fails instead of reaching the
    live host."""
    runner = inspect.signature(ops_daily.read_unattended_upgrades).parameters["runner"]
    assert runner.kind is inspect.Parameter.KEYWORD_ONLY, runner.kind
    assert runner.default is inspect.Parameter.empty, runner.default
    with pytest.raises(TypeError):
        ops_daily.read_unattended_upgrades(now=_UPGRADE_NOW)


def test_the_upgrade_check_reaches_the_verdict_the_pass_prints(monkeypatch, capsys):
    """The reader is wired into the report `main` prints: a check nothing appends reports nothing."""
    monkeypatch.setattr(ops_daily.grafana_auth, "vault_var", lambda name, vault_file: "tok")
    monkeypatch.setattr(ops_daily, "read_alerts", lambda *a, **k: ops_daily.AlertsRead())
    monkeypatch.setattr(ops_daily, "read_logs", lambda *a, **k: ops_daily.LogsRead())
    monkeypatch.setattr(ops_daily, "read_deadmen", lambda *a, **k: ops_daily.DeadmenRead(via_prometheus=0.0))
    monkeypatch.setattr(ops_daily, "read_verdict", lambda *a, **k: [])
    monkeypatch.setattr(ops_daily, "read_deploys", lambda *a, **k: [])
    monkeypatch.setattr(ops_daily, "read_reminders", lambda *a, **k: ops_daily.RemindersRead())
    # `main` reads the real clock, so the stamp is answered against it: pinned to the measurement's
    # date this assertion would flip from PASS to FAIL two days after that date and stay there.
    fresh = _host_answering(StampEpoch=str(int(datetime.now(timezone.utc).timestamp())))
    monkeypatch.setattr(ops_daily, "host_read", fresh)
    monkeypatch.setattr(ops_daily, "soak_run", _soak_answering(_a_current_soak_payload()))
    assert ops_daily.main(["report"]) == 0
    assert f"- PASS {ops_daily.UPGRADE_CHECK}: Result=success" in capsys.readouterr().out


# --- the agentboard cgroup read: the source `zcrypto-fleet-daemon-restarted` lacks ------------------


def test_the_cgroup_check_reaches_the_verdict_the_pass_prints(monkeypatch, capsys):
    """The cgroup row reaches the report `main` prints -- nothing else in this file drives that wiring."""
    monkeypatch.setattr(ops_daily.grafana_auth, "vault_var", lambda name, vault_file: "tok")
    monkeypatch.setattr(ops_daily, "read_alerts", lambda *a, **k: ops_daily.AlertsRead())
    monkeypatch.setattr(ops_daily, "read_logs", lambda *a, **k: ops_daily.LogsRead())
    monkeypatch.setattr(ops_daily, "read_deadmen", lambda *a, **k: ops_daily.DeadmenRead(via_prometheus=0.0))
    monkeypatch.setattr(ops_daily, "read_verdict", lambda *a, **k: [])
    monkeypatch.setattr(ops_daily, "read_deploys", lambda *a, **k: [])
    monkeypatch.setattr(ops_daily, "read_reminders", lambda *a, **k: ops_daily.RemindersRead())
    fresh = _host_answering(StampEpoch=str(int(datetime.now(timezone.utc).timestamp())))
    monkeypatch.setattr(ops_daily, "host_read", fresh)
    monkeypatch.setattr(ops_daily, "soak_run", _soak_answering(_a_current_soak_payload()))
    assert ops_daily.main(["report"]) == 0
    assert f"- PASS {ops_daily.AGENTBOARD_CHECK}: MemoryMax=24.0 GiB" in capsys.readouterr().out


def test_an_uncapped_bridge_moves_the_pass_to_attention(monkeypatch, capsys):
    """The wiring proved in the direction that matters: an uncapped cgroup must reach `exit_code`,
    not merely be appended somewhere the verdict never reads."""
    monkeypatch.setattr(ops_daily.grafana_auth, "vault_var", lambda name, vault_file: "tok")
    monkeypatch.setattr(ops_daily, "read_alerts", lambda *a, **k: ops_daily.AlertsRead())
    monkeypatch.setattr(ops_daily, "read_logs", lambda *a, **k: ops_daily.LogsRead())
    monkeypatch.setattr(ops_daily, "read_deadmen", lambda *a, **k: ops_daily.DeadmenRead(via_prometheus=0.0))
    monkeypatch.setattr(ops_daily, "read_verdict", lambda *a, **k: [])
    monkeypatch.setattr(ops_daily, "read_deploys", lambda *a, **k: [])
    monkeypatch.setattr(ops_daily, "read_reminders", lambda *a, **k: ops_daily.RemindersRead())
    uncapped = _host_answering(StampEpoch=str(int(datetime.now(timezone.utc).timestamp())), MemoryMax="infinity")
    monkeypatch.setattr(ops_daily, "host_read", uncapped)
    monkeypatch.setattr(ops_daily, "soak_run", _soak_answering(_a_current_soak_payload()))
    assert ops_daily.main(["report"]) == 1
    assert "UNCAPPED" in capsys.readouterr().out


def test_a_capped_and_quiet_bridge_passes():
    check = ops_daily.read_agentboard_cgroup(runner=_host_answering())
    assert check.ok, check.value
    assert "MemoryMax=24.0 GiB" in check.value and "NRestarts=0" in check.value


def test_an_uncapped_cgroup_is_the_only_condition_that_sets_the_verdict():
    """`MemoryMax=infinity` is the 2026-09-15 state exactly: a runaway reached 58.4 GiB inside this
    cgroup and the kernel took a global oom-kill. It alone decides `ok` because it alone is
    actionable AND clears when acted on -- a merged cap that was never converged reads here."""
    check = ops_daily.read_agentboard_cgroup(runner=_host_answering(MemoryMax="infinity"))
    assert not check.ok
    assert "UNCAPPED" in check.value


def test_a_peak_that_reached_memoryhigh_is_narrated_but_does_not_fail_the_pass():
    """Throttling is the cap WORKING. It is also cumulative since the unit was last started, so
    faulting on it would hold the pass at attention every day until someone restarted the bridge by
    hand -- the trap `read_unattended_upgrades` already avoids with a pending reboot."""
    check = ops_daily.read_agentboard_cgroup(runner=_host_answering(MemoryPeak=str(13 * _GIB)))
    assert check.ok, check.value
    assert "throttled" in check.value and "13.0 GiB" in check.value


def test_a_peak_above_memorymax_predates_the_cap_and_the_row_says_so():
    check = ops_daily.read_agentboard_cgroup(runner=_host_answering(MemoryPeak="64159506432"))
    assert check.ok, check.value
    assert "peak 59.8 GiB" in check.value and "under an earlier limit" in check.value, check.value
    assert "throttled" not in check.value, check.value


def test_a_peak_at_memorymax_is_throttling_and_one_byte_over_was_set_under_an_earlier_limit():
    at = ops_daily.read_agentboard_cgroup(runner=_host_answering(MemoryPeak=str(24 * _GIB)))
    assert "throttled" in at.value and "earlier limit" not in at.value, at.value
    over = ops_daily.read_agentboard_cgroup(runner=_host_answering(MemoryPeak=str(24 * _GIB + 1)))
    assert "earlier limit" in over.value and "throttled" not in over.value, over.value


def test_a_restart_is_narrated_because_no_prometheus_series_can_see_it():
    """`zcrypto-fleet-daemon-restarted` cannot watch this unit -- nothing scrapes it -- so this row
    is the only place a restart surfaces. Cumulative, so narrated rather than faulted."""
    check = ops_daily.read_agentboard_cgroup(runner=_host_answering(NRestarts="2"))
    assert check.ok, check.value
    assert "restarted on its own 2x" in check.value


def test_a_stopped_bridge_still_reports_its_cap_rather_than_reading_unreadable():
    """systemd prints `MemoryPeak=[not set]` for a loaded-but-stopped unit. Parsing it as an integer
    would raise, and the raise would be caught as `unreadable` -- hiding whether the cap is there at
    all, on exactly the occasion the bridge is down."""
    check = ops_daily.read_agentboard_cgroup(runner=_host_answering(MemoryPeak="[not set]"))
    assert check.ok, check.value
    assert "peak [not set]" in check.value
    assert not check.value.startswith("unreadable")


def test_a_stopped_AND_uncapped_bridge_still_reports_uncapped():
    runner = _host_answering(MemoryPeak="[not set]")
    runner_uncapped = _host_answering(MemoryPeak="[not set]", MemoryMax="infinity")
    assert ops_daily.read_agentboard_cgroup(runner=runner).ok
    check = ops_daily.read_agentboard_cgroup(runner=runner_uncapped)
    assert not check.ok and "UNCAPPED" in check.value


def test_an_unreachable_host_is_unreadable_and_never_a_verdict_on_the_cap():
    def refuse(read):
        raise OSError("ssh: connect to host hp port 22: Connection refused")

    check = ops_daily.read_agentboard_cgroup(runner=refuse)
    assert not check.ok
    assert check.value.startswith("unreadable:")
    assert "UNCAPPED" not in check.value


def test_the_agentboard_reader_takes_its_runner_and_never_defaults_one():
    runner = inspect.signature(ops_daily.read_agentboard_cgroup).parameters["runner"]
    assert runner.kind is inspect.Parameter.KEYWORD_ONLY and runner.default is inspect.Parameter.empty
    with pytest.raises(TypeError):
        ops_daily.read_agentboard_cgroup()


def test_the_agentboard_block_is_read_only_and_names_the_ops_host():
    """This instrument never acts on a host: `systemctl show` reads properties and nothing else.

    Asked as "one command, no chaining", NOT as "no acting verb appears anywhere" -- the property
    this read wants is `NRestarts`, which carries `restart` as a substring, so a substring ban trips
    on the very name it exists to fetch. A verb only acts when the shell can reach it as a command.
    """
    # The read targets the ops host; which destination that is belongs to the fleet-table pin.
    assert ops_daily.AGENTBOARD_READ.alias == ops_daily.ssh_alias("ops")
    body = ops_daily.AGENTBOARD_READ.block
    assert body.startswith("systemctl show "), body
    # Both LITERALS: the block is built by joining AGENTBOARD_PROPERTIES, so parsing the `-p` names back
    # out and comparing them to that tuple is a set equal to itself -- it passes under any change that
    # moves both, and `-pMemoryMax` parses to the same name as `-p MemoryMax`.
    assert ops_daily.AGENTBOARD_PROPERTIES == ("MemoryMax", "MemoryHigh", "MemoryPeak", "NRestarts"), (
        "read_agentboard_cgroup unpacks these positionally as hard, soft, peak, restarts -- move both"
    )
    spelled_out = "systemctl show zaccess-agentboard.service -p MemoryMax -p MemoryHigh -p MemoryPeak -p NRestarts"
    assert body == spelled_out, body
    assert not any(sep in body for sep in (";", "&&", "||", "|", "`", "$(", "\n")), f"the read is chained: {body}"
    assert all(
        tok == "systemctl" or tok == "show" or tok.startswith("-p") or tok == ops_daily.AGENTBOARD_UNIT or tok[0].isupper()
        for tok in body.split()
    ), body


# --- the rolling canonical's head on the hub: its newest line, its chain, its files, and the day it is held at ---------


_TWO = ("BTC/EUR", "ETH/BTC")
HEAD = SEAM + timedelta(days=2)
HELD = HEAD + timedelta(days=1)


def _hub(where: Path, **kw) -> Path:
    """A rolling set written by hand under `where`, its newest line HEAD unless `days` says otherwise."""
    root = where / "ohlc-rolling"
    write_chain(root, **kw)
    return root


def _final_at(tape: Path, pair: str, day: date) -> Path:
    return tape / pair / f"{day:%Y}" / f"{day:%m}" / f"{day:%d}.parquet"


def _final(tape: Path, pair: str, day: date) -> Path:
    """A tape-bars final in its own layout; the row reads where finals are, never their bytes."""
    final = _final_at(tape, pair, day)
    final.parent.mkdir(parents=True, exist_ok=True)
    final.write_bytes(b"final")
    return final


def _tape(where: Path, pairs: tuple[str, ...], first: date, last: date) -> Path:
    tape = where / "tape-bars"
    tape.mkdir(parents=True, exist_ok=True)
    for pair in pairs:
        for n in range((last - first).days + 1):
            _final(tape, pair, first + timedelta(days=n))
    return tape


def _at(day: date, hour: int = 12) -> datetime:
    return datetime(day.year, day.month, day.day, hour, tzinfo=timezone.utc)


def _sha12(root: Path, day: date) -> str:
    return hashlib.sha256((root / f"index/{day:%Y}/{day:%m}/{day:%d}.json").read_bytes()).hexdigest()[:12]


def test_the_rolling_head_is_ok_three_days_back(passing_rolling_head, tmp_path):
    root = _hub(tmp_path)
    tape = _tape(tmp_path, _TWO, SEAM, HEAD)

    check = passing_rolling_head(now=_at(HEAD + timedelta(days=3), 23), root=root, tape_root=tape)

    assert check.name == "rolling canonical head"
    assert check.ok, check.value
    assert check.value == f"head {HEAD}, 3 days old, line {_sha12(root, HEAD)}"


def test_a_rolling_head_four_days_back_fails(passing_rolling_head, tmp_path):
    root = _hub(tmp_path)
    tape = _tape(tmp_path, _TWO, SEAM, HEAD)

    check = passing_rolling_head(now=_at(HEAD + timedelta(days=4), 0), root=root, tape_root=tape)

    assert not check.ok
    assert check.value == (
        f"held at {HEAD}, 4 days old, line {_sha12(root, HEAD)}: BTC/EUR, ETH/BTC have no tape-bars final for {HELD} under {tape}"
    )


def test_a_rolling_head_whose_prev_disagrees_fails(passing_rolling_head, tmp_path):
    root = _hub(tmp_path)
    tape = _tape(tmp_path, _TWO, SEAM, HEAD)
    newest = root / "index/2026/10/03.json"
    line = json.loads(newest.read_bytes())
    line["prev"] = ("1" if line["prev"][0] == "0" else "0") + line["prev"][1:]
    newest.write_bytes(line_bytes(line))

    check = passing_rolling_head(now=_at(HEAD + timedelta(days=1)), root=root, tape_root=tape)

    assert not check.ok
    assert not check.value.startswith("unreadable:"), check.value
    assert check.value == "index/2026/10/03.json: its prev is not the sha256 of index/2026/10/02.json"


def test_a_rolling_head_naming_an_absent_file_fails(passing_rolling_head, tmp_path):
    root = _hub(tmp_path)
    tape = _tape(tmp_path, _TWO, SEAM, HEAD)
    (root / "days/BTC/EUR/2026/10/03.parquet").unlink()

    check = passing_rolling_head(now=_at(HEAD + timedelta(days=1)), root=root, tape_root=tape)

    assert not check.ok
    assert not check.value.startswith("unreadable:"), check.value
    assert check.value == f"index/2026/10/03.json: days/BTC/EUR/2026/10/03.parquet is listed and absent from {root}"


def test_a_rolling_head_file_with_a_flipped_byte_fails(passing_rolling_head, tmp_path):
    root = _hub(tmp_path)
    tape = _tape(tmp_path, _TWO, SEAM, HEAD)
    path = root / "days/ETH/BTC/2026/10/03.parquet"
    data = bytearray(path.read_bytes())
    data[len(data) // 2] ^= 0xFF
    path.write_bytes(bytes(data))

    check = passing_rolling_head(now=_at(HEAD + timedelta(days=1)), root=root, tape_root=tape)

    assert not check.ok
    assert not check.value.startswith("unreadable:"), check.value
    assert check.value == "index/2026/10/03.json: days/ETH/BTC/2026/10/03.parquet does not hash to its listing"


@pytest.mark.skipif(os.geteuid() == 0, reason="root bypasses directory permissions")
def test_an_unreadable_rolling_hub_is_unreadable_not_ok(passing_rolling_head, tmp_path):
    tape = _tape(tmp_path, _TWO, SEAM, HEAD)
    unstaged = tmp_path / "unstaged"
    unstaged.mkdir()

    for root in (tmp_path / "absent", unstaged):
        check = passing_rolling_head(now=_at(HEAD), root=root, tape_root=tape)

        assert not check.ok, root
        assert check.value == f"unreadable: {root} holds no index/"

    root = _hub(tmp_path, days=2)
    newest = SEAM + timedelta(days=1)
    for unlistable in (root / "index", root / "index/2026/10"):
        os.chmod(unlistable, 0o000)
        try:
            check = passing_rolling_head(now=_at(newest), root=root, tape_root=tape)
        finally:
            os.chmod(unlistable, 0o755)

        assert not check.ok, unlistable
        assert check.value.startswith("unreadable:"), check.value
        assert str(unlistable) in check.value


def test_the_rolling_row_reaches_the_verdict_the_pass_prints(monkeypatch, capsys):
    monkeypatch.setattr(ops_daily.grafana_auth, "vault_var", lambda name, vault_file: "tok")
    monkeypatch.setattr(ops_daily, "read_alerts", lambda *a, **k: ops_daily.AlertsRead())
    monkeypatch.setattr(ops_daily, "read_logs", lambda *a, **k: ops_daily.LogsRead())
    monkeypatch.setattr(ops_daily, "read_deadmen", lambda *a, **k: ops_daily.DeadmenRead(via_prometheus=0.0))
    monkeypatch.setattr(ops_daily, "read_verdict", lambda *a, **k: [])
    monkeypatch.setattr(ops_daily, "read_deploys", lambda *a, **k: [])
    monkeypatch.setattr(ops_daily, "read_reminders", lambda *a, **k: ops_daily.RemindersRead())
    monkeypatch.setattr(ops_daily, "host_read", _host_answering(StampEpoch=str(int(datetime.now(timezone.utc).timestamp()))))
    monkeypatch.setattr(ops_daily, "soak_run", _soak_answering(_a_current_soak_payload()))

    def answering(ok: bool, value: str):
        def read(*, now, root, tape_root):
            assert (root, tape_root) == (ops_daily.ROLLING_HUB, ops_daily.ROLLING_TAPE)
            return ops_daily.Check(ops_daily.ROLLING_CHECK, str(root), ok=ok, value=value)

        return read

    monkeypatch.setattr(ops_daily, "read_rolling_head", answering(True, "head 2026-10-07, 2 days old, line 0123456789ab"))
    assert ops_daily.main(["report"]) == 0
    assert "- PASS rolling canonical head: head 2026-10-07, 2 days old" in capsys.readouterr().out

    held = "held at 2026-10-03, 6 days old, line 0123456789ab: BTC/EUR has no tape-bars final for 2026-10-04"
    monkeypatch.setattr(ops_daily, "read_rolling_head", answering(False, held))
    assert ops_daily.main(["report"]) == 1
    assert f"- FAIL rolling canonical head: {held}" in capsys.readouterr().out

    monkeypatch.setattr(ops_daily, "read_rolling_head", answering(False, f"unreadable: {ops_daily.ROLLING_HUB} holds no index/"))
    assert ops_daily.main(["report"]) == 2
    assert f"- rolling canonical head could not be read: {ops_daily.ROLLING_HUB} holds no index/" in capsys.readouterr().out


def _held_on_one_pair(where: Path) -> tuple[Path, Path]:
    """The set at HEAD, BTC/EUR's tape stopping there and ETH/BTC's running on past HELD."""
    root = _hub(where)
    _tape(where, ("BTC/EUR",), SEAM, HEAD)
    return root, _tape(where, ("ETH/BTC",), SEAM, HELD + timedelta(days=20))


def test_a_day_held_thirteen_days_past_its_publication_reads_as_held(passing_rolling_head, tmp_path):
    root, tape = _held_on_one_pair(tmp_path)

    check = passing_rolling_head(now=_at(HELD + timedelta(days=2 + 13)), root=root, tape_root=tape)

    assert not check.ok
    assert check.value == (
        f"held at {HEAD}, 16 days old, line {_sha12(root, HEAD)}: BTC/EUR has no tape-bars final for {HELD} under {tape}"
    )


def test_a_day_held_fourteen_days_past_its_publication_is_an_attention_line_naming_the_pair(passing_rolling_head, tmp_path):
    root, tape = _held_on_one_pair(tmp_path)

    check = passing_rolling_head(now=_at(HELD + timedelta(days=2 + 14)), root=root, tape_root=tape)

    assert not check.ok
    assert check.value == (
        f"the owner decides for {HELD}: BTC/EUR has no tape-bars final for it under {tape}, 14 days past its publication "
        f"on {HELD + timedelta(days=2)}; close it from {HELD}, or wait (head {HEAD}, line {_sha12(root, HEAD)})"
    )


def test_a_closed_pair_is_never_named_by_the_held_state_or_the_attention_line(passing_rolling_head, tmp_path):
    root = _hub(tmp_path, pairs=("BTC/EUR", "DOT/EUR", "ETH/BTC", "ETH/EUR"), closed={HEAD: {"DOT/EUR"}})
    _tape(tmp_path, ("DOT/EUR",), SEAM, HEAD - timedelta(days=1))
    tape = _tape(tmp_path, ("BTC/EUR", "ETH/BTC", "ETH/EUR"), SEAM, HELD)
    now = _at(HELD + timedelta(days=2 + 14))

    check = passing_rolling_head(now=now, root=root, tape_root=tape)

    assert not check.ok
    assert check.value == (
        f"held at {HEAD}, 17 days old, line {_sha12(root, HEAD)}: no pair lacks a tape-bars final for {HELD} under {tape}, "
        "so the extension or the hub's pull is behind"
    )

    for pair in ("BTC/EUR", "ETH/EUR"):
        _final_at(tape, pair, HELD).unlink()
    check = passing_rolling_head(now=now, root=root, tape_root=tape)

    assert not check.ok
    assert check.value.startswith(f"the owner decides for {HELD}: BTC/EUR, ETH/EUR have no tape-bars final for it"), check.value
    assert "DOT/EUR" not in check.value


def test_an_ended_set_reads_as_its_own_state(passing_rolling_head, tmp_path):
    root = _hub(tmp_path / "all-closed", closed={HEAD: set(_TWO)})
    tape = _tape(tmp_path / "all-closed", _TWO, SEAM, HEAD - timedelta(days=1))

    check = passing_rolling_head(now=_at(HEAD + timedelta(days=1)), root=root, tape_root=tape)

    assert not check.ok
    assert check.value == (
        f"ended at {HEAD}, line {_sha12(root, HEAD)}: the line closes every pair and no tape-bars final under {tape} "
        "is dated after it"
    )

    newest = SEAM + timedelta(days=4)
    every = {SEAM + timedelta(days=n): set(_TWO) for n in (1, 2, 3)}
    reopened = _hub(tmp_path / "reopened", days=5, closed=every | {newest: {"BTC/EUR"}})
    reopened_tape = _tape(tmp_path / "reopened", _TWO, SEAM, SEAM)
    _final(reopened_tape, "ETH/BTC", newest)

    check = passing_rolling_head(now=_at(newest + timedelta(days=1)), root=reopened, tape_root=reopened_tape)

    assert check.ok, check.value
    assert check.value == f"head {newest}, 1 day old, line {_sha12(reopened, newest)}"

    _final(tape, "ETH/BTC", HEAD + timedelta(days=3))

    check = passing_rolling_head(now=_at(HEAD + timedelta(days=5)), root=root, tape_root=tape)

    assert not check.ok
    assert check.value == (
        f"held at {HEAD}, 5 days old, line {_sha12(root, HEAD)}: no pair lacks a tape-bars final for {HELD} under {tape}, "
        "so the extension or the hub's pull is behind"
    )


@pytest.mark.skipif(os.geteuid() == 0, reason="root bypasses directory permissions")
def test_an_unlistable_tape_reads_as_unreadable(passing_rolling_head, tmp_path):
    root = _hub(tmp_path / "all-closed", closed={HEAD: set(_TWO)})
    tape = tmp_path / "all-closed" / "tape-bars"

    check = passing_rolling_head(now=_at(HEAD + timedelta(days=1)), root=root, tape_root=tape)

    assert not check.ok
    assert check.value.startswith("unreadable:"), check.value
    assert str(tape) in check.value

    _tape(tmp_path / "all-closed", _TWO, SEAM, HEAD - timedelta(days=1))
    month = _final(tape, "ETH/BTC", HEAD + timedelta(days=3)).parent
    os.chmod(month, 0o000)
    try:
        check = passing_rolling_head(now=_at(HEAD + timedelta(days=1)), root=root, tape_root=tape)
    finally:
        os.chmod(month, 0o755)

    assert not check.ok
    assert check.value.startswith("unreadable:"), check.value
    assert str(month) in check.value

    root = _hub(tmp_path / "held")
    tape = _tape(tmp_path / "held", _TWO, SEAM, HELD)
    month = _final_at(tape, "BTC/EUR", HELD).parent
    os.chmod(month, 0o000)
    try:
        check = passing_rolling_head(now=_at(HEAD + timedelta(days=5)), root=root, tape_root=tape)
    finally:
        os.chmod(month, 0o755)

    assert not check.ok
    assert check.value.startswith("unreadable:"), check.value
    assert str(month) in check.value and "no tape-bars final" not in check.value
