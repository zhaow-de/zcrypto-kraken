"""TDD for `infra/scripts/ops_daily.py` — the daily pass's instrument — and for its CLI entry point
`infra/scripts/ops-daily.py`, which `tests/test_scripts_have_tests.py` maps to this file as well.

A canned source reply here — an API body, an ssh answer, a file under `fixtures/` — is shaped to what the
live source returns, never to what the parser expects."""

from __future__ import annotations

import contextlib
import dataclasses
import http.client
import importlib.util
import json
import re
import subprocess
import sys
import urllib.error
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from tests.ops_daily_fixtures import (
    _EMPTY_HISTORY,
    _RUNBOOKS,
    _SCRIPT,
    DAY,
    NOW,
    _a_quiet_pass,
    _canned,
    _raises,
    _recording,
    _report,
    _rules,
    ops_daily,
)


def test_the_deploy_window_holds_only_lines_inside_it(tmp_path):
    log = tmp_path / "deploy-log.jsonl"
    log.write_text(
        '{"ts": "2026-08-29T11:00:00Z", "playbook": "site.yml", "limit": "ops"}\n'
        '{"ts": "2026-08-20T11:00:00Z", "playbook": "site.yml", "limit": "nas"}\n'
        "\n"
        "not json\n"
    )
    lines = ops_daily.read_deploys(DAY, now=NOW, path=log)
    assert [d["limit"] for d in lines] == ["ops"]


def test_the_deploy_log_is_the_main_checkouts_where_a_worktree_runs_the_pass(tmp_path, monkeypatch):
    main, worktree, plain = tmp_path / "main", tmp_path / "wt", tmp_path / "plain"
    main.mkdir()
    plain.mkdir()

    def git(*args):
        subprocess.run(["git", *args], cwd=main, check=True, capture_output=True, text=True)

    git("init", "-q", "-b", "develop")
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "root")
    git("worktree", "add", "-q", "--detach", str(worktree))
    scripts = worktree / "infra/scripts"
    scripts.mkdir(parents=True)
    for name in ("ops_daily.py", "grafana_auth.py", "memo_due.py"):
        (scripts / name).write_bytes((ops_daily.REPO_ROOT / "infra/scripts" / name).read_bytes())
    monkeypatch.setitem(sys.modules, "grafana_auth", sys.modules["grafana_auth"])
    monkeypatch.setitem(sys.modules, "memo_due", sys.modules["memo_due"])
    spec = importlib.util.spec_from_file_location("ops_daily_in_a_worktree", scripts / "ops_daily.py")
    in_worktree = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "ops_daily_in_a_worktree", in_worktree)
    spec.loader.exec_module(in_worktree)

    assert ops_daily.main_checkout(worktree) == main.resolve()
    assert ops_daily.main_checkout(main) == main.resolve()
    assert ops_daily.main_checkout(plain) == plain
    assert in_worktree.DEPLOY_LOG == main.resolve() / "docs/reference/deploy-log.jsonl"
    assert in_worktree.MEMO == main.resolve() / ".local/memo.md"

    separate, store = tmp_path / "separate", main / "store"
    store.mkdir()
    subprocess.run(
        ["git", "init", "-q", "--separate-git-dir", str(store / "repo.git"), str(separate)], check=True, capture_output=True
    )
    assert ops_daily.main_checkout(separate) == separate


def test_an_all_clear_report_exits_zero():
    r = _report()
    assert r.exit_code == 0 and r.verdict_word == "all-clear"


def test_a_failed_fleet_check_exits_one():
    failed = [ops_daily.Check("capture primary up", "up{...}", ok=False, value="(no series)")]
    assert _report(verdict=failed).exit_code == 1


def test_the_journal_paragraph_carries_every_labelled_clause():
    para = _report().journal_paragraph()
    for clause in ("window", "alerts", "checks", "logs", "dead-men", "deploys", "reminders", "actions", "follow-ups"):
        assert clause in para, f"missing clause: {clause}"


def test_the_journal_paragraph_carries_each_failing_checks_value_or_its_read_error():
    verdict = [
        ops_daily.Check("capture primary up", "up{...}", ok=True, value="1"),
        ops_daily.Check("engine cycle age", "time() - ...", ok=False, value="17012.4"),
        ops_daily.Check(
            ops_daily.UPGRADE_CHECK,
            "infra/scripts/host-run.sh ...",
            ok=False,
            value="unreadable: time data '' does not match format",
        ),
    ]
    para = _report(verdict=verdict).journal_paragraph()
    assert (
        f"· checks engine cycle age (17012.4), {ops_daily.UPGRADE_CHECK} (unreadable: time data '' does not match format) ·" in para
    ), para


def test_a_failing_soak_row_is_named_once_in_the_checks_clause_and_carried_whole_in_its_own():
    soak = ops_daily.Check(ops_daily.SOAK_CHECK, ops_daily.SOAK_EXPR, ok=False, value="void: cap-breach inconsistent")
    para = _report(verdict=[soak]).journal_paragraph()
    assert f"· checks {ops_daily.SOAK_CHECK} · soak void: cap-breach inconsistent ·" in para, para


def test_the_cli_refuses_an_unknown_subcommand():
    assert ops_daily.main([]) == 2
    assert ops_daily.main(["frobnicate"]) == 2


def test_the_cli_names_both_subcommands_when_misused(capsys):
    assert ops_daily.main(["frobnicate"]) == 2
    assert "classify" in capsys.readouterr().out


@pytest.mark.parametrize(
    "exc",
    [
        TimeoutError("timed out"),
        ConnectionResetError("reset by peer"),
        http.client.RemoteDisconnected("closed without response"),
        http.client.IncompleteRead(b"half"),
        urllib.error.URLError("dns"),
        urllib.error.HTTPError("u", 502, "bad gateway", {}, None),
    ],
)
def test_a_transport_failure_is_an_unreadable_source_not_a_crash(exc):
    """urllib wraps `OSError` only around the REQUEST, so a transport failure below it escapes a
    `URLError`-only catch and, uncaught, exits 1 -- ATTENTION -- for a source the pass could not
    read, inverting the module's contract."""
    for read, kwargs in (
        (ops_daily.read_logs, {"window": DAY}),
        (ops_daily.read_alerts, {"now": NOW, "window": DAY}),
        (ops_daily.read_deadmen, {}),
    ):
        result = read("tok", opener=_raises(exc), **kwargs)
        assert result.unreadable, f"{read.__name__} let {type(exc).__name__} escape"


def test_a_verdict_read_that_could_not_be_read_exits_2_not_1():
    """`read_verdict` reports through its checks, so a read it could not make must still reach
    `Report.unreadable` and exit 2 -- an isolated timeout on the verdict query alone otherwise says
    the FLEET is wrong."""
    checks = ops_daily.read_verdict("tok", opener=_raises(TimeoutError("timed out")))
    assert checks and all(c.value.startswith("unreadable:") for c in checks), checks
    report = ops_daily.build_report(
        alerts=ops_daily.AlertsRead(),
        logs=ops_daily.LogsRead(),
        deadmen=ops_daily.DeadmenRead(),
        verdict=checks,
        deploys=[],
        reminders=ops_daily.RemindersRead(),
        now=NOW,
    )
    assert report.unreadable, "a verdict the pass could not read is an unreadable SOURCE"
    assert report.exit_code == 2, report.exit_code


def test_a_shape_changed_payload_is_an_unreadable_source_not_a_crash():
    """A 200 whose body changed shape is an unreadable source, not a `KeyError` past the guard."""
    bad = {"data": {"result": [{"metric": {}, "vaIue": [0, "1"]}]}}
    assert ops_daily.read_logs("tok", window=DAY, opener=_canned(bad)).unreadable
    checks = ops_daily.read_verdict("tok", opener=_canned(bad))
    assert checks and all(c.value.startswith("unreadable:") for c in checks), checks


def test_a_vault_that_cannot_be_read_exits_2(monkeypatch, capsys):
    """The vault is a source too: a locked GPG agent raises `CalledProcessError`, which `_UNREACHABLE`
    does not cover, so the pass exits 2 and names it rather than exiting 1, the traceback kept on stderr."""

    def boom(*a, **k):
        raise subprocess.CalledProcessError(2, ["vault-pass.sh"])

    monkeypatch.setattr(ops_daily.grafana_auth, "vault_var", boom)
    assert ops_daily.main(["report"]) == 2
    assert "the vault could not be read" in capsys.readouterr().out


def test_a_bad_since_suffix_is_a_usage_error_not_a_traceback():
    assert ops_daily.main(["report", "--since", "24w"]) == 2
    assert ops_daily.main(["report", "--since", "abc"]) == 2


def test_the_pass_reads_the_node_with_its_token(monkeypatch, capsys):
    seen = _a_quiet_pass(monkeypatch)
    assert ops_daily.main(["report", "--since", "24h"]) == 0
    mon = ops_daily.grafana_auth.STACKS["mon"]
    assert seen["vault"] == [(mon.token_var, mon.vault_file)]
    assert set(seen["urls"]) == {"https://zcrypto-mon.zhaow.me"} and len(seen["urls"]) == 5


def test_a_truncated_sample_array_is_an_unreadable_source_too():
    """A sample array too short to index is an unreadable source, not an `IndexError` past the parse."""
    truncated = {"data": {"result": [{"metric": {}, "value": [0]}]}}
    assert ops_daily.read_logs("tok", window=DAY, opener=_canned(truncated)).unreadable
    assert ops_daily.read_deadmen("tok", opener=_canned(truncated)).unreadable
    checks = ops_daily.read_verdict("tok", opener=_canned(truncated))
    assert checks and all(c.value.startswith("unreadable:") for c in checks), checks


def test_every_endpoint_the_instrument_builds_is_pinned(monkeypatch):
    """Every endpoint the module builds is pinned by path and datasource uid -- here, or in
    `test_the_log_read_uses_lokis_query_path_not_prometheuss` and
    `test_the_prometheus_reads_keep_the_prometheus_query_path`. A reader added without a pin is
    caught by nothing but this sentence."""
    monkeypatch.setenv("GRAFANA_LOKI_DS_UID", ops_daily.LOKI_DS_UID_DEFAULT)
    monkeypatch.setattr(ops_daily, "_readonly_key", lambda: "k")

    alerts = _recording(_rules(), _EMPTY_HISTORY)
    ops_daily.read_alerts("tok", now=NOW, window=DAY, opener=alerts)
    assert any(u.endswith("/api/prometheus/grafana/api/v1/rules") for u in alerts.urls), alerts.urls
    history = [u for u in alerts.urls if "/rules/history" in u]
    assert history, alerts.urls
    assert all("from=" in u and "to=" in u and "limit=" in u for u in history), history

    deadmen = _recording({"data": {"result": []}}, {"checks": []})
    ops_daily.read_deadmen("tok", opener=deadmen)
    assert any("/uid/%s/api/v1/query" % ops_daily.PROM_DS_UID in u for u in deadmen.urls), deadmen.urls
    assert any(u == "https://zcrypto-hc.zhaow.me/api/v3/checks/" for u in deadmen.urls), deadmen.urls
    assert not any("/loki/" in u for u in deadmen.urls), deadmen.urls


def test_the_journal_paragraph_carries_warnings_when_there_are_any():
    """The journal paragraph counts WARNING beside ERROR/CRITICAL and keeps the two figures apart --
    a healthy fleet talks in warnings."""
    logs = ops_daily.LogsRead(
        counts=[
            ops_daily.LogCount(host="zcrypto", container="capture", level="WARNING", count=1201),
            ops_daily.LogCount(host="zcrypto-red", container="capture", level="WARNING", count=601),
            # An ERROR beside them, or the LEVEL FILTER is unpinned: summing every count rather than
            # just the warnings survives a WARNING-only fixture.
            ops_daily.LogCount(host="ops", container="liquidations", level="ERROR", count=2),
        ]
    )
    para = ops_daily.build_report(
        alerts=ops_daily.AlertsRead(),
        logs=logs,
        deadmen=ops_daily.DeadmenRead(),
        verdict=[],
        deploys=[],
        reminders=ops_daily.RemindersRead(),
        now=NOW,
    ).journal_paragraph()
    assert "1802 WARNING" in para, para
    assert "2 ERROR/CRITICAL" in para, para


def test_the_journal_paragraph_stays_quiet_when_nothing_warned():
    """The true positive: a genuinely silent day must not grow a clause saying so."""
    para = ops_daily.build_report(
        alerts=ops_daily.AlertsRead(),
        logs=ops_daily.LogsRead(),
        deadmen=ops_daily.DeadmenRead(),
        verdict=[],
        deploys=[],
        reminders=ops_daily.RemindersRead(),
        now=NOW,
    ).journal_paragraph()
    assert "WARNING" not in para, para


# --- spec 00107 D3: the reminders are read from the source that actually knows ------------------------------


def _register(tmp_path, *rows, decoy=True, preamble=False):
    """A register whose log holds `rows` (first-cell, fetched-at), plus by default a dated 2099 table
    after the NEXT heading, which a parser blind to section boundaries reads. Two more placements: the
    un-numbered row sits inside the log and LAST, where only `_LOG_ROW`'s `#\\d+` rejects it, and
    `preamble=True`'s row sits above the FIRST heading -- pass it with no rows, or they outvote it."""
    text = [
        "# Kraken reference-data snapshot register",
        "",
        *(["| #8 (above every heading) | 2098-01-01T00:00:00+00:00 | x |", ""] if preamble else []),
        "## Provenance",
        "",
        "| Sweep | Fetched at (UTC) |",
        "| -- | -- |",
        "",
        "## Re-confirmation log",
        "",
        "Prose before the table, with a date in it: 2031-01-01.",
        "",
        "| Sweep | Fetched at (UTC) | Full response |",
        "| -- | -- | -- |",
        *[f"| {first} | {fetched} | 1429 pairs / 824 assets |" for first, fetched in rows],
        "| not a sweep row | 2000-01-01T00:00:00+00:00 | x |",
        "",
    ]
    if decoy:
        text += ["## Deferred: account-gated facts", "", "| #9 (decoy) | 2099-01-01T00:00:00+00:00 | x |", ""]
    path = tmp_path / "register.md"
    path.write_text("\n".join(text))
    return path


def test_the_last_sweep_date_is_read_from_the_real_register_not_a_fixture_shaped_to_the_parser():
    """`last_sweep_date` returns the committed register's LAST log row -- the bound is `>=` the second
    row's date so it does not rot as sweeps append, and the assertion beside it re-derives the answer
    by slicing the section out by heading, honouring the same boundary by a different mechanism."""
    found = ops_daily.last_sweep_date(ops_daily.REGISTER)
    assert found is not None and found >= date(2026, 8, 4), found
    log = ops_daily.REGISTER.read_text().split("\n## Re-confirmation log\n", 1)[1].split("\n## ", 1)[0]
    rows = [line for line in log.splitlines() if line.startswith("| #")]
    assert found.isoformat() in rows[-1], (found, rows[-1])


def test_the_real_registers_newest_log_row_is_the_one_its_header_names():
    """The `**Fetched at:**` header is rewritten in the same sweep step that appends the row, so a newest
    row `_LOG_ROW` skips -- `|  #3`, `| Sweep 3` -- makes the previous row answer and the two disagree."""
    text = ops_daily.REGISTER.read_text()
    header = re.search(r"^\*\*Fetched at:\*\* (\d{4}-\d{2}-\d{2})T", text, re.MULTILINE)
    assert header is not None, "the register's `**Fetched at:**` header is gone"
    assert ops_daily.last_sweep_date(ops_daily.REGISTER) == date.fromisoformat(header.group(1))


def test_the_last_row_of_the_log_wins_and_tables_outside_it_are_ignored(tmp_path):
    register = _register(
        tmp_path, ("#0 (Phase 0, iter-002)", "2026-07-07T03:29:00+00:00"), ("#1 (monthly, 2026-08-04)", "2026-08-04T10:40:09+00:00")
    )
    assert ops_daily.last_sweep_date(register) == date(2026, 8, 4)


def test_a_log_with_no_dated_row_reads_as_none_never_as_a_date_from_elsewhere(tmp_path):
    assert ops_daily.last_sweep_date(_register(tmp_path)) is None
    assert ops_daily.last_sweep_date(_register(tmp_path, decoy=False)) is None
    # Above the FIRST heading, where only the gate's own initializer can reject the row -- the two
    # cases above are decided by a `## ` line reassigning `in_log`, so they pass unchanged if the
    # gate starts open.
    assert ops_daily.last_sweep_date(_register(tmp_path, preamble=True)) is None


@pytest.mark.parametrize(
    "last,expected",
    [
        (date(2026, 8, 4), date(2026, 9, 4)),
        (date(2026, 12, 4), date(2027, 1, 4)),
        (date(2026, 1, 31), date(2026, 2, 28)),
    ],
)
def test_the_monthly_cadence_is_a_calendar_month_with_the_day_clamped(last, expected):
    """The sweep reminders were armed a calendar month apart (2026-08-04 -> 2026-09-04), not 30 days."""
    assert ops_daily._a_month_after(last) == expected


_TWO_SWEEPS = (("#0 (Phase 0, iter-002)", "2026-07-07T03:29:00+00:00"), ("#1 (monthly, 2026-08-04)", "2026-08-04T10:40:09+00:00"))


def _reminder(read, name):
    (found,) = [r for r in read.reminders if r.name == name]
    return found


@pytest.mark.parametrize(
    "now,status,owed",
    [
        (datetime(2026, 8, 30, 3, 0, tzinfo=timezone.utc), "due in 5 days", False),
        (datetime(2026, 9, 4, 3, 0, tzinfo=timezone.utc), "due in 0 days", True),
        (datetime(2026, 9, 10, 3, 0, tzinfo=timezone.utc), "OVERDUE by 6 days", True),
    ],
)
def test_the_refdata_reminder_is_computed_from_the_register_and_the_monthly_cadence(tmp_path, now, status, owed):
    """A lost Slack message costs nothing: due-ness is derived from repo state every day."""
    read = ops_daily.read_reminders(now=now, register=_register(tmp_path, *_TWO_SWEEPS))
    refdata = _reminder(read, "refdata sweep")
    assert refdata.status.startswith(status), refdata.status
    assert "2026-08-04" in refdata.status, refdata.status
    assert refdata.owed is owed
    assert refdata.runbook == "infra/runbooks/reference-data.md#refdata-sweep-due"
    assert read.unreadable is None


def test_a_register_with_no_dated_row_is_an_unreadable_source_never_not_due(tmp_path):
    read = ops_daily.read_reminders(now=NOW, register=_register(tmp_path))
    assert read.unreadable and "Re-confirmation log" in read.unreadable, read.unreadable
    assert not [r for r in read.reminders if r.name == "refdata sweep"]


def test_the_real_register_yields_a_refdata_reminder():
    """The committed `REGISTER` default is what this exercises: it omits `register=` deliberately, so
    giving it a `tmp_path` fixture would move it off the path `main` takes."""
    read = ops_daily.read_reminders(now=NOW)
    assert read.unreadable is None, read.unreadable
    # The deploy log decides which nodes' patch passes and release reads join them.
    assert {r.name for r in read.reminders} - set(_PATCH_PASS_NAMES.values()) - {name for name, *_ in ops_daily.RELEASE_READS} == {
        "refdata sweep",
        "kraken bookkeeping",
    }


def _statements(root, *windows, provenance=True):
    root.mkdir()
    for name in windows:
        (root / name).mkdir()
        if provenance:
            (root / name / f"blockpit-{name}.csv.provenance.json").write_text("{}")
    return root


@pytest.mark.parametrize(
    "windows,now,status,owed",
    [
        ((), datetime(2026, 10, 30, 3, 0, tzinfo=timezone.utc), "due in 3 days (no window archived yet)", False),
        ((), datetime(2026, 11, 2, 3, 0, tzinfo=timezone.utc), "due in 0 days (no window archived yet)", True),
        (
            ("2026-07-01_2026-11-01",),
            datetime(2026, 11, 20, 3, 0, tzinfo=timezone.utc),
            "due in 12 days (newest window ends 2026-11-01)",
            False,
        ),
        (
            ("2026-07-01_2026-11-01", "2026-11-01_2026-12-01"),
            datetime(2027, 1, 5, 3, 0, tzinfo=timezone.utc),
            "OVERDUE by 3 days (newest window ends 2026-12-01)",
            True,
        ),
    ],
    ids=["first_window_ahead", "first_window_due", "next_window_ahead", "next_window_overdue"],
)
def test_the_bookkeeping_reminder_is_due_from_the_newest_archived_window(
    tmp_path, statements_off_the_mount, windows, now, status, owed
):
    _statements(statements_off_the_mount, *windows)
    read = ops_daily.read_reminders(now=now, register=_register(tmp_path, *_TWO_SWEEPS))
    bookkeeping = _reminder(read, "kraken bookkeeping")
    assert (bookkeeping.status, bookkeeping.owed) == (status, owed)
    assert bookkeeping.runbook == "infra/runbooks/bookkeeping.md#kraken-bookkeeping-due"
    assert read.unreadable is None


def test_a_window_without_a_provenance_file_is_passed_over(tmp_path, statements_off_the_mount):
    _statements(statements_off_the_mount, "2026-07-01_2026-11-01")
    (statements_off_the_mount / "2026-11-01_2026-12-01").mkdir()
    now = datetime(2026, 12, 3, 3, 0, tzinfo=timezone.utc)
    read = ops_daily.read_reminders(now=now, register=_register(tmp_path, *_TWO_SWEEPS))
    assert _reminder(read, "kraken bookkeeping").status == "OVERDUE by 1 days (newest window ends 2026-11-01)"


def _unreadable_statements(tmp_path, statements):
    read = ops_daily.read_reminders(
        now=NOW,
        register=_register(tmp_path, *_TWO_SWEEPS),
        statements=statements,
    )
    assert read.unreadable and "the statements tree could not be read" in read.unreadable, read.unreadable
    assert not [r for r in read.reminders if r.name == "kraken bookkeeping"]
    assert _reminder(read, "refdata sweep")


def test_an_empty_mountpoint_is_an_unreadable_source(tmp_path):
    (tmp_path / "automount").mkdir()
    _unreadable_statements(tmp_path, tmp_path / "automount" / "kraken-statements")


@pytest.mark.parametrize("where", ["mount", "tree", "window"])
def test_a_listing_that_fails_is_an_unreadable_source(tmp_path, monkeypatch, statements_off_the_mount, where):
    if where != "mount":
        _statements(statements_off_the_mount, "2026-07-01_2026-11-01")
    target = {
        "mount": statements_off_the_mount.parent,
        "tree": statements_off_the_mount,
        "window": statements_off_the_mount / "2026-07-01_2026-11-01",
    }[where]
    listing = Path.iterdir

    def failing(path):
        if path == target:
            raise OSError("Input/output error")
        return listing(path)

    monkeypatch.setattr(Path, "iterdir", failing)
    _unreadable_statements(tmp_path, statements_off_the_mount)


_PATCH_PASS_HOSTS = [host for host, _ in ops_daily.PATCH_PASSES]
_PATCH_PASS_NAMES = {host: f"{ops_daily.ssh_alias(host)} patch pass" for host in _PATCH_PASS_HOSTS}


def test_both_nodes_owe_a_monthly_patch_pass():
    assert ops_daily.PATCH_PASSES == (
        ("zcrypto-mon", "infra/runbooks/mon.md#mon-patch-pass"),
        ("zcrypto-hc", "infra/runbooks/hc.md#hc-patch-pass"),
    )


def _converge(ts: str, *, limit, tags="", skip_tags="", rc=0, playbook="site.yml", extra_vars=None) -> dict:
    return {
        "ts": ts,
        "limit": limit,
        "tags": tags,
        "skip_tags": skip_tags,
        "rc": rc,
        "playbook": playbook,
        "extra_vars": extra_vars or {},
    }


def _deploy_log(tmp_path, *rows):
    log = tmp_path / "deploy-log.jsonl"
    log.write_text("".join(json.dumps(row) + "\n" for row in rows))
    return log


def _node_log(host: str) -> tuple[dict, ...]:
    return (
        _converge("2026-10-06T09:00:00Z", limit=host),  # the node's first converge
        _converge("2026-11-03T10:00:00Z", limit=host),  # a patch pass's re-converge
        _converge("2026-11-20T10:00:00Z", limit=host, tags="mon"),  # a token re-mint or a replaced secret, which is no pass
        _converge("2026-11-21T10:00:00Z", limit=host, rc=2),  # a full converge that failed
        _converge("2026-11-22T10:00:00Z", limit="zcrypto-ops"),
        _converge("2026-11-23T10:00:00Z", limit=host, playbook="bootstrap.yml"),
        _converge("2026-11-24T10:00:00Z", limit=host, skip_tags="engine"),  # a converge that skipped a tag, which is no full one
    )


@pytest.mark.parametrize(("host", "runbook"), ops_daily.PATCH_PASSES, ids=_PATCH_PASS_HOSTS)
@pytest.mark.parametrize(
    "now,status,owed",
    [
        (datetime(2026, 11, 28, 3, 0, tzinfo=timezone.utc), "due in 5 days", False),
        (datetime(2026, 12, 3, 3, 0, tzinfo=timezone.utc), "due in 0 days", True),
        (datetime(2026, 12, 9, 3, 0, tzinfo=timezone.utc), "OVERDUE by 6 days", True),
    ],
)
def test_a_nodes_patch_pass_is_due_a_month_after_its_last_full_converge(tmp_path, host, runbook, now, status, owed):
    read = ops_daily.read_reminders(
        now=now,
        register=_register(tmp_path, *_TWO_SWEEPS),
        deploy_log=_deploy_log(tmp_path, *_node_log(host)),
    )
    patch = _reminder(read, _PATCH_PASS_NAMES[host])
    assert patch.status.startswith(status) and "2026-11-03" in patch.status, patch.status
    assert patch.owed is owed
    assert patch.runbook == runbook
    assert read.unreadable is None


@pytest.mark.parametrize("host", _PATCH_PASS_HOSTS)
@pytest.mark.parametrize("rows", ["an empty log", "no full converge of the node"])
def test_a_host_with_no_full_converge_on_record_owes_no_patch_pass(tmp_path, host, rows):
    others = [other for other in _PATCH_PASS_HOSTS if other != host]
    log = [_converge("2026-08-20T10:00:00Z", limit=other) for other in others]
    if rows == "no full converge of the node":
        log += _node_log(host)[2:]
    read = ops_daily.read_reminders(
        now=NOW,
        register=_register(tmp_path, *_TWO_SWEEPS),
        deploy_log=_deploy_log(tmp_path, *log),
    )
    assert read.unreadable is None, read.unreadable
    assert {r.name for r in read.reminders} == {"refdata sweep", "kraken bookkeeping"} | {_PATCH_PASS_NAMES[o] for o in others}


def test_a_hosts_malformed_row_leaves_the_next_hosts_patch_pass_read(tmp_path, monkeypatch):
    first = ops_daily.PATCH_PASSES[0][0]
    monkeypatch.setattr(ops_daily, "PATCH_PASSES", (*ops_daily.PATCH_PASSES, ("zcrypto-red", "infra/runbooks/capture.md")))
    read = ops_daily.read_reminders(
        now=NOW,
        register=_register(tmp_path, *_TWO_SWEEPS),
        deploy_log=_deploy_log(
            tmp_path, _converge("not-a-date", limit=first), _converge("2026-08-20T10:00:00Z", limit="zcrypto-red")
        ),
    )
    assert read.unreadable and read.unreadable.count("the deploy log could not be read") == 1, read.unreadable
    assert _reminder(read, "red patch pass").status.startswith("due in 22 days")
    assert f"{ops_daily.ssh_alias(first)} patch pass" not in {r.name for r in read.reminders}


def test_a_deploy_log_that_cannot_be_opened_is_noted_once_however_many_hosts_read_it(tmp_path, monkeypatch):
    monkeypatch.setattr(ops_daily, "PATCH_PASSES", (*ops_daily.PATCH_PASSES, ("zcrypto-red", "infra/runbooks/capture.md")))
    read = ops_daily.read_reminders(
        now=NOW,
        register=_register(tmp_path, *_TWO_SWEEPS),
        deploy_log=tmp_path,
    )
    assert read.unreadable and read.unreadable.count("the deploy log could not be read") == 1, read.unreadable
    assert not [r for r in read.reminders if r.name.endswith("patch pass")]


def test_the_onchain_node_owes_a_monthly_release_read():
    assert ops_daily.RELEASE_READS == (
        ("onchain-node release read", "zcrypto-ops", "ops_bitcoind_image_id", "infra/runbooks/ops-node.md#onchain-node-release"),
    )


_NODE_IMAGE = {"ops_bitcoind_image_id": "sha256:" + "ab" * 32}


def _release_log() -> tuple[dict, ...]:
    return (
        _converge("2026-10-06T09:00:00Z", limit="zcrypto-ops", extra_vars=_NODE_IMAGE),  # the node's first install
        _converge("2026-11-03T10:00:00Z", limit="zcrypto-ops", extra_vars=_NODE_IMAGE),  # a release read's converge
        # a routine ops roll, which hands no image id
        _converge("2026-11-20T10:00:00Z", limit="zcrypto-ops", tags="ops", extra_vars={"ops_image_digest": "sha256:" + "cd" * 32}),
        _converge("2026-11-21T10:00:00Z", limit="zcrypto-ops", rc=2, extra_vars=_NODE_IMAGE),  # a converge that failed
        _converge("2026-11-22T10:00:00Z", limit="zcrypto-mon", extra_vars=_NODE_IMAGE),  # another host's
        _converge("2026-11-23T10:00:00Z", limit="zcrypto-ops"),  # a full converge naming no image id
    )


@pytest.mark.parametrize(
    "now,status,owed",
    [
        (datetime(2026, 11, 28, 3, 0, tzinfo=timezone.utc), "due in 5 days", False),
        (datetime(2026, 12, 3, 3, 0, tzinfo=timezone.utc), "due in 0 days", True),
        (datetime(2026, 12, 9, 3, 0, tzinfo=timezone.utc), "OVERDUE by 6 days", True),
    ],
)
def test_the_release_read_is_due_a_month_after_the_last_converge_naming_the_nodes_image(tmp_path, now, status, owed):
    read = ops_daily.read_reminders(
        now=now,
        register=_register(tmp_path, *_TWO_SWEEPS),
        deploy_log=_deploy_log(tmp_path, *_release_log()),
    )
    ((name, _, naming, runbook),) = ops_daily.RELEASE_READS
    release = _reminder(read, name)
    assert release.status == f"{status} (last converge naming {naming} 2026-11-03)", release.status
    assert release.owed is owed
    assert release.runbook == runbook
    assert read.unreadable is None


_MONTHLY_RUNBOOKS = [(_PATCH_PASS_NAMES[host], runbook) for host, runbook in ops_daily.PATCH_PASSES] + [
    (name, runbook) for name, _, _, runbook in ops_daily.RELEASE_READS
]


@pytest.mark.parametrize(("name", "runbook"), _MONTHLY_RUNBOOKS, ids=[runbook.split("#")[1] for _, runbook in _MONTHLY_RUNBOOKS])
def test_each_monthly_reminder_is_named_as_its_runbook_section_reads(name, runbook):
    path, anchor = runbook.split("#")
    _, section = (Path(__file__).resolve().parents[1] / path).read_text().split(f'<a name="{anchor}"></a>')
    section = section.split('\n<a name="')[0]
    assert f"`OWED {name}`" in section, f"{runbook} does not read the reminder's name"


def test_every_runbook_citation_the_instrument_itself_prints_resolves():
    """Every `infra/runbooks/<file>#<anchor>` the instrument prints reaches a paged operator verbatim,
    and a rename of a cited section -- spec 00107 D6 rewrote both -- would leave this module's copy
    rotting silently, so the guard scans the module's source rather than pinning the constants."""
    cited = set(re.findall(r"infra/runbooks/([A-Za-z0-9._-]+\.md)#([A-Za-z0-9_-]+)", _SCRIPT.read_text()))
    assert cited, "no runbook citation found in the instrument -- this guard has gone vacuous, not clean"
    anchors = {f"{p.name}#{a}" for p in _RUNBOOKS.glob("*.md") for a in re.findall(r'<a name="([^"]+)"></a>', p.read_text())}
    assert {f"{f}#{a}" for f, a in cited} <= anchors, sorted({f"{f}#{a}" for f, a in cited} - anchors)


# --- spec 00107 D2: the reminders reach the report and the paragraph ----------------------------------------


def test_an_owed_reminder_reports_and_never_blocks():
    """Spec 00107 D2: the reminder is a finding in the report, not an exit code -- a calendar date
    passing is not a fleet defect. It reaches the markdown AND the journal paragraph, because the
    paragraph is what gets pasted."""
    owed = ops_daily.RemindersRead(
        reminders=[
            ops_daily.Reminder(
                "refdata sweep",
                "OVERDUE by 6 days (last sweep 2026-08-04)",
                owed=True,
                runbook="infra/runbooks/reference-data.md#refdata-sweep-due",
            ),
            ops_daily.Reminder(
                "kraken bookkeeping",
                "due in 12 days (newest window ends 2026-11-01)",
                owed=False,
                runbook="infra/runbooks/bookkeeping.md#kraken-bookkeeping-due",
            ),
        ]
    )
    r = _report(reminders=owed)
    assert r.exit_code == 0, r.exit_code
    md = r.markdown()
    assert "## Reminders" in md and "OWED refdata sweep: OVERDUE by 6 days" in md and "#refdata-sweep-due" in md, md
    assert "ok kraken bookkeeping: due in 12 days" in md, md
    para = r.journal_paragraph()
    assert "reminders OWED refdata sweep: OVERDUE by 6 days" in para, para
    assert "OWED kraken bookkeeping" not in para, para  # the marker discriminates; it is not decoration


def _memo_read(*fields):
    return ops_daily.memo_due.MemoRead(fields=[ops_daily.memo_due.DatedField(*f) for f in fields])


def test_a_due_memo_field_reports_and_never_blocks():
    memo = _memo_read(
        ("the weekly read", date(2026, 8, 29), "the week's report", 13),
        ("a topic's item", date(2026, 8, 20), "the read that slipped", 16),
        ("a topic's item", date(2026, 9, 5), "the one after", 17),
        ("a plain bullet", None, "next Monday", 21),
    )
    r = _report(memo=memo)
    assert r.exit_code == 0, r.exit_code
    section = r.markdown().split("## Memo\n")[1].split("\n\n")[0].splitlines()
    assert section == [
        "- DUE 2026-08-20 (OVERDUE by 9 days) a topic's item — the read that slipped (memo line 16)",
        "- DUE 2026-08-29 (today) the weekly read — the week's report (memo line 13)",
        "- UNDATED a plain bullet — no day read from: next Monday (memo line 21)",
        "- 4 dated field(s) read, the next 2026-09-05",
    ], section
    paragraph = r.journal_paragraph().casefold()
    assert "memo" not in paragraph and not [
        text for f in memo.fields for text in (f.subject, f.what) if text.casefold() in paragraph
    ]


def test_a_memo_with_no_field_due_says_what_it_read():
    assert _report().markdown().split("## Memo\n")[1].split("\n\n")[0].splitlines() == ["- none due", "- 0 dated field(s) read"]
    later = _report(memo=_memo_read(("an item", date(2026, 9, 5), "later", 3)))
    assert later.markdown().split("## Memo\n")[1].split("\n\n")[0].splitlines() == [
        "- none due",
        "- 1 dated field(s) read, the next 2026-09-05",
    ]


def test_an_unreadable_memo_exits_2_like_every_other_source():
    r = _report(memo=ops_daily.memo_due.MemoRead(unreadable="the memo could not be read: [Errno 2] No such file"))
    assert r.exit_code == 2 and "- the memo could not be read: [Errno 2]" in r.markdown() and "## Memo\n- not read" in r.markdown()


def test_the_pass_reads_the_memo_the_module_names(monkeypatch, capsys, memo_off_the_main_checkout):
    assert ops_daily.main_checkout(ops_daily.REPO_ROOT) / ".local/memo.md" != memo_off_the_main_checkout
    memo_off_the_main_checkout.write_text("## WORK-ITEMS QUEUE\n\n- ⬜ **a dated item**\n  - Due: 2020-01-01 — long owed\n")
    _a_quiet_pass(monkeypatch)
    assert ops_daily.main(["report"]) == 0
    assert "(OVERDUE by " in (out := capsys.readouterr().out) and "a dated item — long owed (memo line 4)" in out, out
    memo_off_the_main_checkout.unlink()
    assert ops_daily.main(["report"]) == 2
    assert "the memo could not be read" in capsys.readouterr().out


def test_an_unreadable_reminder_source_exits_2_like_every_other_source():
    r = _report(reminders=ops_daily.RemindersRead(unreadable="the statements tree could not be read: Input/output error"))
    assert r.exit_code == 2 and "statements tree could not be read" in r.markdown()


def test_the_report_refuses_to_be_built_without_a_reminders_read():
    """A default that reads as 'nothing due' is the silent gap this iteration closes, so `build_report`
    carries no default for `reminders`: omitting it raises rather than reporting an unread source as
    clean. `Report.reminders` gaining a default later would not be caught here -- this pins the call."""
    with pytest.raises(TypeError):
        ops_daily.build_report(
            alerts=ops_daily.AlertsRead(),
            logs=ops_daily.LogsRead(),
            deadmen=ops_daily.DeadmenRead(),
            verdict=[],
            deploys=[],
            now=NOW,
        )


# --- spec 00107 D5: the dead-man descriptions are checked, not generated ---------------------------------------

_GOOD_LINK = "infra/runbooks/ops-node.md#zcrypto-ops-archive-pull-stalled"
_CLEAN_DESC = f"Pings on a clean overlay-writer cycle. Runbook: {_GOOD_LINK}"


def test_a_description_carrying_an_internal_token_is_a_finding_named_per_check():
    """These descriptions are read from a phone with nothing open and hand-written in a SaaS, so
    internal vocabulary stays out of them: every banned token in one description is its own
    finding, named per check, and a clean description yields none."""
    checks = [
        {
            "name": "zcrypto-engine-shadow",
            "desc": "Phase-6 shadow engine, spec 00050. Runbook: infra/runbooks/engine.md#zcrypto-engine-cycle-stale",
        },
        {
            "name": "zcrypto-gate-verify",
            "desc": "Gate export, see T0083 and iter-120. Runbook: infra/runbooks/gate.md#zcrypto-gate-exporter-stale",
        },
        {"name": "clean", "desc": _CLEAN_DESC},
    ]
    findings = ops_daily.check_descriptions(checks)
    engine = [f for f in findings if f.startswith("`zcrypto-engine-shadow`")]
    assert {t for f in engine for t in ("Phase-6", "spec 00050") if repr(t) in f} == {"Phase-6", "spec 00050"}, findings
    gate = [f for f in findings if f.startswith("`zcrypto-gate-verify`")]
    assert {t for f in gate for t in ("T0083", "iter-120") if repr(t) in f} == {"T0083", "iter-120"}, findings
    assert not [f for f in findings if f.startswith("`clean`")], findings
    assert len(findings) == 4, findings


def test_a_missing_or_dangling_runbook_link_is_a_finding():
    """A finding is raised unless a `Runbook: ` prefix introduces a link whose anchor lives in the
    file it names -- it is the prefixed link that is judged, so a resolving mention ahead of a dead
    one does not rescue it."""
    checks = [
        {"name": "dangling", "desc": "Runbook: infra/runbooks/ops.md#no-such-anchor"},
        {"name": "wrong-file", "desc": "Runbook: infra/runbooks/capture.md#zcrypto-ops-archive-pull-stalled"},
        {"name": "linkless", "desc": "Pings every minute."},
        {"name": "prefixless", "desc": "Context in infra/runbooks/ops-node.md#zcrypto-ops-archive-pull-stalled, no link."},
        {
            "name": "passing-mention-first",
            "desc": "Context in infra/runbooks/ops-node.md#zcrypto-ops-archive-pull-stalled. Runbook: infra/runbooks/ops.md#no-such-anchor",
        },
        {"name": "clean", "desc": _CLEAN_DESC},
    ]
    findings = ops_daily.check_descriptions(checks)
    expected = ["`dangling`", "`linkless`", "`passing-mention-first`", "`prefixless`", "`wrong-file`"]
    assert sorted(f.split(":")[0] for f in findings) == expected, findings


def test_a_check_with_no_description_at_all_is_a_finding_not_a_pass():
    assert ops_daily.check_descriptions([{"name": "bare"}]) == [
        "`bare`: no `Runbook: infra/runbooks/<file>#<anchor>` in its description"
    ]


def test_a_working_link_is_not_a_finding_for_how_its_prefix_was_typed():
    """The prefix marks a citation, not a format: it is the loose half of the match while the
    `infra/runbooks/` path stays exact, because this check detects and cannot repair -- a finding
    against a link that works costs a line in every daily report until a human edits it."""
    checks = [
        {"name": "exact", "desc": f"Runbook: {_GOOD_LINK}"},
        {"name": "lower", "desc": f"runbook: {_GOOD_LINK}"},
        {"name": "nospace", "desc": f"Runbook:{_GOOD_LINK}"},
        {"name": "twospace", "desc": f"Runbook:  {_GOOD_LINK}"},
        {"name": "newline", "desc": f"Runbook:\n{_GOOD_LINK}"},
    ]
    assert ops_daily.check_descriptions(checks) == []


def test_every_prefixed_link_is_judged_not_only_the_first():
    """One citation resolving says nothing about the next: a description whose SECOND link is dead
    still sends the operator to a fragment that scrolls nowhere, and the finding names that link."""
    checks = [{"name": "second-dead", "desc": f"Runbook: {_GOOD_LINK} and Runbook: infra/runbooks/ops.md#no-such-anchor"}]
    assert ops_daily.check_descriptions(checks) == [
        "`second-dead`: its runbook link infra/runbooks/ops.md#no-such-anchor resolves to no anchor"
    ]


def test_the_deadmen_read_checks_the_descriptions_it_fetched(monkeypatch):
    monkeypatch.setattr(ops_daily, "_readonly_key", lambda: "hcr_fake")
    prom = {"data": {"result": [{"metric": {}, "value": [1, "0"]}]}}
    direct = {
        "checks": [
            {
                "name": "zcrypto-engine-shadow",
                "desc": "T0083 retagged. Runbook: infra/runbooks/engine.md#zcrypto-engine-cycle-stale",
            },
            {"name": "zcrypto-gate-verify", "desc": _CLEAN_DESC},
        ]
    }
    read = ops_daily.read_deadmen("tok", opener=_canned(prom, direct))
    assert read.unreadable is None
    assert read.description_findings == ["`zcrypto-engine-shadow`: its description carries the internal token 'T0083'"], (
        read.description_findings
    )


def test_a_runbook_read_failure_during_the_descriptions_check_is_named_as_such_not_as_healthchecks(monkeypatch):
    """A runbook read that fails is a finding about the RUNBOOKS, the checks it fetched stay read, and
    `description_findings` stays `None` -- a check that never ran must not print as one that ran and
    found nothing."""
    monkeypatch.setattr(ops_daily, "_readonly_key", lambda: "hcr_fake")
    monkeypatch.setattr(ops_daily, "check_descriptions", lambda checks: (_ for _ in ()).throw(OSError("runbooks unreadable")))
    prom = {"data": {"result": [{"metric": {}, "value": [1, "0"]}]}}
    read = ops_daily.read_deadmen("tok", opener=_canned(prom, {"checks": [{"name": "x", "desc": _CLEAN_DESC}]}))
    assert len(read.via_healthchecks) == 1 and read.description_findings is None, read.description_findings
    assert read.unreadable and "runbooks" in read.unreadable and "healthchecks.io" not in read.unreadable, read.unreadable
    markdown = _report(deadmen=read).markdown()
    assert "descriptions: all" not in markdown, markdown


def test_a_description_finding_reaches_the_report_and_the_paragraph_and_never_blocks():
    """Spec 00107 D5: a description finding is a report line and a journal clause, never the exit
    code -- a hand-written SaaS field no repo change touches would otherwise hold the pass at
    `attention` every day."""
    deadmen = ops_daily.DeadmenRead(
        via_prometheus=0.0,
        via_healthchecks=[{"name": "x"}],
        description_findings=["`x`: its description carries the internal token 'T0083'"],
    )
    r = _report(deadmen=deadmen)
    assert r.exit_code == 0, r.exit_code
    md = r.markdown()
    assert "- description: `x`: its description carries the internal token 'T0083'" in md, md
    assert "**Verdict: all-clear** (exit 0)" in md, md
    assert "- descriptions: all" not in md, md  # the finding line and the all-clear line are exclusive
    assert "1 description finding" in r.journal_paragraph(), r.journal_paragraph()


def test_clean_descriptions_say_so_in_the_report_and_stay_out_of_the_paragraph():
    """`description_findings=[]` is the CHECKED-and-clean state, and the only one that may print the
    all-clear line -- the default `None` means the check did not run."""
    r = _report(
        deadmen=ops_daily.DeadmenRead(via_prometheus=0.0, via_healthchecks=[{"name": "a"}, {"name": "b"}], description_findings=[])
    )
    assert r.exit_code == 0
    assert "- descriptions: all 2 carry a resolving runbook link and no internal token" in r.markdown(), r.markdown()
    assert "description finding" not in r.journal_paragraph()


def test_todays_real_descriptions_all_pass():
    """The true positive: a check that refuses everything is not a check."""
    checks = json.loads((Path(__file__).resolve().parent / "fixtures" / "healthchecks_descriptions.json").read_text())
    assert len(checks) == 13, len(checks)
    assert ops_daily.check_descriptions(checks) == []


# --- T0168: the claims the pass rests on that nothing asserted -------------------------------------------------


def _dies_mid_read():
    """An opener whose 200 fails while its BODY is read, rather than at open like every other fixture."""

    class _TruncatedBody:
        def read(self, *args):
            raise http.client.IncompleteRead(b"")

    @contextlib.contextmanager
    def opener(request, timeout=None):
        yield _TruncatedBody()

    return opener


@pytest.mark.parametrize(
    ("reader", "source"),
    [
        ("read_alerts", "the rules API"),
        ("read_logs", "the log plane"),
        ("read_deadmen", "the dead-man count"),
    ],
)
def test_a_body_that_dies_mid_read_is_an_unreadable_source_on_every_reader(reader, source, monkeypatch):
    """Each reader reports a truncated body as ITS OWN unreadable source instead of raising -- the read
    side of `_UNREACHABLE`, which every fixture that fails at open leaves unexercised."""
    monkeypatch.setattr(ops_daily, "_readonly_key", lambda: "k")
    extra = {
        "read_alerts": {"now": NOW, "window": DAY},
        "read_logs": {"window": DAY},
        "read_deadmen": {},
    }[reader]
    read = getattr(ops_daily, reader)("tok", opener=_dies_mid_read(), **extra)
    assert read.unreadable is not None, f"{reader} read a body that died mid-read as a clean source"
    assert source in read.unreadable, read.unreadable


def test_the_reminders_field_of_the_report_carries_no_default():
    """`Report.reminders` carries neither default, so no caller can build a Report whose reminders
    source was never read and which reports nothing due."""
    (reminders,) = [f for f in dataclasses.fields(ops_daily.Report) if f.name == "reminders"]
    assert reminders.default is dataclasses.MISSING, reminders.default
    assert reminders.default_factory is dataclasses.MISSING, reminders.default_factory


# Counted from the committed script as OCCURRENCES of the interpolation, never as lines carrying it:
# two endpoints on one line is an ordinary edit, and the binding on its own line carries no `{...}`.
_GRAFANA_URL_SITES = 3


def test_every_site_that_builds_a_grafana_url_is_pinned():
    """The instrument's source carries the literal `{GRAFANA_URL}` exactly `_GRAFANA_URL_SITES` times,
    so an endpoint added or dropped reds."""
    lines = [line.strip() for line in _SCRIPT.read_text().splitlines() if line.count("{GRAFANA_URL}")]
    sites = sum(line.count("{GRAFANA_URL}") for line in lines)
    assert sites == _GRAFANA_URL_SITES, (
        f"{sites} sites build a URL from GRAFANA_URL, pinned at {_GRAFANA_URL_SITES} -- pin the new one in "
        "`test_every_endpoint_the_instrument_builds_is_pinned` and raise `_GRAFANA_URL_SITES`:\n" + "\n".join(lines)
    )


_SHIM = Path(__file__).resolve().parents[1] / "infra" / "scripts" / "ops-daily.py"
_STUB_EXIT = 7
_STUB = f"""import json
import sys

# The shim registers the module under `ops_daily` BEFORE it execs it, so this body can already find
# itself there; without that registration the name resolves to nothing.
_SELF_REGISTERED = getattr(sys.modules.get("ops_daily"), "__dict__", None) is globals()


def main(argv):
    print(json.dumps(dict(argv=argv, registered=_SELF_REGISTERED)))
    return {_STUB_EXIT}
"""


def _run_shim(tmp_path: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """The shim run as the operator runs it, over a stub `ops_daily.py` that reports its argv and
    what the shim had registered, and returns a code no default path produces."""
    (tmp_path / "ops-daily.py").write_text(_SHIM.read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "ops_daily.py").write_text(_STUB, encoding="utf-8")
    return subprocess.run([sys.executable, str(tmp_path / "ops-daily.py"), *args], capture_output=True, text=True, cwd=tmp_path)


def test_the_shim_registers_the_module_it_loads_under_the_name_ops_daily(tmp_path):
    done = _run_shim(tmp_path)
    assert json.loads(done.stdout)["registered"] is True, (done.stdout, done.stderr)


def test_the_shim_forwards_its_arguments_verbatim(tmp_path):
    argv = ["--host", "ops", "--", "-x", "a b"]
    done = _run_shim(tmp_path, *argv)
    assert json.loads(done.stdout)["argv"] == argv, (done.stdout, done.stderr)


def test_the_shim_exits_with_what_main_returns(tmp_path):
    done = _run_shim(tmp_path)
    assert done.returncode == _STUB_EXIT, (done.returncode, done.stderr)
