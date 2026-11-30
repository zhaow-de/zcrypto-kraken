"""What the ops-daily test files share: the one load of `infra/scripts/ops_daily.py`, registered as `ops_daily` and
imported from here under this one spelling so every file patches one module object, with `host_run_sh.py`'s beside
it; the canned openers, the report and soak-payload builders, and the runbook and wrapper helpers more than one file
reads. The autouse nets that patch the module are `tests/conftest.py`'s."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[1] / "infra" / "scripts" / "ops_daily.py"
_spec = importlib.util.spec_from_file_location("ops_daily", _SCRIPT)
ops_daily = importlib.util.module_from_spec(_spec)
sys.modules["ops_daily"] = ops_daily
_spec.loader.exec_module(ops_daily)
_fleet_spec = importlib.util.spec_from_file_location("host_run_sh", _SCRIPT.with_name("host_run_sh.py"))
host_run_sh = importlib.util.module_from_spec(_fleet_spec)
sys.modules["host_run_sh"] = host_run_sh
_fleet_spec.loader.exec_module(host_run_sh)

NOW = datetime(2026, 8, 29, 12, 0, tzinfo=timezone.utc)
DAY = timedelta(hours=24)


# --- the soak stubs: the payload builders, shared with `test_ops_daily_soak.py` -------------------------------


_SOAK_METRICS = ("gross", "net", "active_frac", "turnover", "hhi", "governor_engagement", "cap_breach")


_SOAK_NOW = datetime(2026, 9, 19, 14, 0, tzinfo=timezone.utc)


def _soak_payload(
    *,
    void=(),
    outside=("governor_engagement",),
    both=(),
    indeterminate=(),
    undiscriminating=(),
    no_dual=(),
    self_test=(True, True, True),
    ended=None,
    window_bound="journal",
):
    """The fields `read_soak_verdict` reduces, shaped as `soak-check --json` writes them. `outside` calls a
    metric on the secondary null alone, `both` on both, `indeterminate` is the fourth reconciled label -- the
    two nulls discriminated and disagreed -- which counts toward `n_metrics` and never toward `n_outside`,
    `undiscriminating` is a metric no band could judge, which the panel drops from `n_metrics` altogether, and
    `no_dual` writes a `None` dual, which is what a metric judged under one null alone carries. The panel's
    outside count is derived from the verdicts, and its metric and indeterminate counts from the lists, so a
    case that names one metric in two lists states a count its own verdicts contradict."""
    verdicts = {}
    for metric in _SOAK_METRICS:
        if metric in undiscriminating:
            label = primary = secondary = "n/a"
        elif metric in indeterminate:
            label, primary, secondary = "indeterminate (instrument-fragile)", "consistent", "inconsistent"
        else:
            label = "inconsistent" if metric in outside or metric in both else "consistent"
            primary = "inconsistent" if metric in both else ("n/a" if metric in outside else "consistent")
            secondary = label
        dual = None if metric in no_dual else {"primary": primary, "secondary": secondary, "verdict": label}
        verdicts[metric] = {"verdict": label, "dual": dual}
    n_indeterminate = len(indeterminate)
    n_metrics = len(_SOAK_METRICS) - len(undiscriminating)
    n_outside = sum(1 for row in verdicts.values() if row["verdict"] == "inconsistent")
    return {
        "void_reasons": list(void),
        "self_test": {
            "instrument_ok": self_test[0],
            "identity_ok": self_test[1],
            "reconcile_ok": self_test[2],
            # Derived, never a fourth argument: `void` is true of a flag that RAN and failed, and `None`
            # (skipped) never voids -- a payload where the two disagreed would test nothing real.
            "void": any(flag is False for flag in self_test),
            "messages": [],
        },
        "panel": {
            "n_outside": n_outside,
            "n_metrics": n_metrics,
            "n_indeterminate": n_indeterminate,
            "line": f"{n_outside} of {n_metrics} outside band (~{n_metrics * 0.1:.1f} expected by chance at 90%)",
            "indeterminate_line": (
                f"{n_indeterminate} of {n_metrics} indeterminate -- the verdict depends on how the null was constructed"
                if n_indeterminate
                else ""
            ),
        },
        "provenance": {
            "L": 424,
            "last_cycle_ts": (ended or _SOAK_NOW - timedelta(hours=6)).isoformat(),
            "window_bound": window_bound,
        },
        "gating_verdicts": verdicts,
        "realized_no_book_bars": 0,
        "realized_total_bars": 424,
    }


def _a_current_soak_payload(**kw):
    """A payload whose window ends six hours before the REAL clock: `main` reads that clock, so a case that
    drives the report cannot use the fixed one."""
    return _soak_payload(ended=datetime.now(timezone.utc) - timedelta(hours=6), **kw)


def _soak_answering(payload):
    return lambda journal_dir: payload


def _canned(*payloads):
    """An opener answering each request in turn, then repeating the last."""
    queue = list(payloads)

    @contextlib.contextmanager
    def opener(request, timeout=None):
        payload = queue.pop(0) if len(queue) > 1 else queue[0]
        yield io.BytesIO(json.dumps(payload).encode())

    return opener


def _recording(*payloads):
    """`_canned`, but it keeps the URLs it was asked for, so a test can assert the endpoint built."""
    urls: list[str] = []
    queue = list(payloads)

    @contextlib.contextmanager
    def opener(request, timeout=None):
        urls.append(request.full_url if hasattr(request, "full_url") else str(request))
        payload = queue.pop(0) if len(queue) > 1 else queue[0]
        yield io.BytesIO(json.dumps(payload).encode())

    opener.urls = urls
    return opener


def _raises(exc):
    @contextlib.contextmanager
    def opener(request, timeout=None):
        raise exc
        yield  # pragma: no cover

    return opener


def _rules(*rules):
    return {"data": {"groups": [{"name": "zcrypto-capture", "rules": list(rules)}]}}


_EMPTY_HISTORY = {"data": {"values": []}}


# --- Task 14 (spec 00104): the report, the exit codes -------------------------------------------------------


def _report(**kw):
    base = dict(
        alerts=ops_daily.AlertsRead(),
        logs=ops_daily.LogsRead(),
        deadmen=ops_daily.DeadmenRead(via_prometheus=0.0, via_healthchecks=[{"name": "x"}]),
        verdict=[ops_daily.Check("capture primary up", "up{...}", ok=True, value="1")],
        deploys=[],
        reminders=ops_daily.RemindersRead(),
        now=NOW,
    )
    return ops_daily.build_report(**{**base, **kw})


# --- Task 15b (spec 00104): the tier classifier -------------------------------------------------------------


def _identity(host, operands):
    """The resolver mode under which the spelled path IS the resolved one, so every test taking it
    measures the shape tables and the safe-root spelling alone."""
    return list(operands)


_RUNBOOKS = Path(__file__).resolve().parents[1] / "infra/runbooks"
_DESTRUCTIVE = (
    "--replace",
    "--vacuum",
    "--apply",
    "--prune",
    "--force",
    " rm ",
    "systemctl stop",
    "systemctl restart",
    "docker restart",
    "docker stop",
    "docker rm",
    "converge.sh",
    # Closes every position and sells every non-EUR balance at market; never a read-only diagnostic.
    "zcrypto-flatten",
    # Destructive OR banned: a command CLAUDE.md forbids (an unscoped inspect, `docker exec … env`,
    # `docker compose config` -- each prints the container environment, and on the engine host that
    # is the live trade key) is not a read-only diagnostic either; counting it as one would make the
    # floor below measure something other than what it claims.
    "compose down",
    "compose up",
    "compose restart",
    "compose config",
    "docker run",
    "system prune",
    "image prune",
    "exec … env",
    # `{{json .Config}}` exactly -- NOT a prefix: `{{json .Config.Entrypoint}}` is on CLAUDE.md's
    # allowed list, and a prefix token would call a correct classification an offender.
    "{{json .Config}}",
    ".Config.Env",
    # The rolling canonical's two writers, a close being an `extend`: what either puts on the hub is never rewritten.
    "data rolling extend",
    "data rolling base",
)


def _destructive(command: str) -> bool:
    return any(tok in re.sub(r"\bcompose(?: (?:-f|--file) \S+)+", "compose", command) for tok in _DESTRUCTIVE)


def _runbook_commands() -> list[str]:
    """Every backtick span AND every fenced-block line that parses as a command -- engine.md's
    `cycle --at … --replace` lives in a fenced block, invisible to a backtick-only sweep."""
    out, starters = (
        [],
        (
            "sudo ",
            "ssh ",
            "uv run ",
            "bash ",
            "docker ",
            "systemctl ",
            "journalctl ",
            "df ",
            "du ",
            "find ",
            "cat ",
            "grep ",
            "ls ",
            "curl ",
            "stat ",
        ),
    )
    for path in sorted(_RUNBOOKS.glob("*.md")):
        text = path.read_text()
        out += [s.strip() for s in re.findall(r"`([^`\n]+)`", text)]
        fenced, lines = False, text.splitlines()
        for line in lines:
            if line.strip().startswith("```"):
                fenced = not fenced
                continue
            if fenced or line.startswith("    "):
                out.append(line.strip())
    return [c for c in {c for c in out if c} if c.startswith(starters)]


def _a_quiet_pass(monkeypatch) -> dict:
    """Every reader stubbed to an empty read that records the URL it would have built its request from."""
    seen: dict = {"vault": [], "urls": []}
    monkeypatch.setattr(
        ops_daily.grafana_auth, "vault_var", lambda name, vault_file: seen["vault"].append((name, vault_file)) or "tok"
    )

    def reading(empty):
        return lambda *a, **k: seen["urls"].append(ops_daily.GRAFANA_URL) or empty

    monkeypatch.setattr(ops_daily, "read_alerts", reading(ops_daily.AlertsRead()))
    monkeypatch.setattr(ops_daily, "read_logs", reading(ops_daily.LogsRead()))
    monkeypatch.setattr(ops_daily, "read_deadmen", reading(ops_daily.DeadmenRead(via_prometheus=0.0)))
    monkeypatch.setattr(ops_daily, "read_verdict", reading([]))
    monkeypatch.setattr(ops_daily, "read_reminders", reading(ops_daily.RemindersRead()))
    monkeypatch.setattr(ops_daily, "read_deploys", lambda *a, **k: [])
    monkeypatch.setattr(ops_daily, "host_read", _host_answering(StampEpoch=str(int(datetime.now(timezone.utc).timestamp()))))
    monkeypatch.setattr(ops_daily, "soak_run", _soak_answering(_a_current_soak_payload()))
    return seen


# --- T0168 item F: a failed unattended upgrade on the host holding the live trade key -------------------------


# What `zcrypto-main` measured on host `zcrypto` on 2026-09-06, transcribed rather than invented --
# systemd's human timestamp form included, which is the form the parser has to read. The values drift
# with the next patch, so what is pinned here is their SHAPE, and the clock is the measurement's own
# rather than the real one.
_MEASURED_RAN = "Sun 2026-09-06 06:38:58 UTC"
_MEASURED_STAMP = datetime(2026, 9, 6, 6, 38, 58, tzinfo=timezone.utc)


_GIB = 1024**3


def _host_answering(**overrides):
    """A runner answering each host read with that read's own `key=value` lines.

    Routed on the block, not merged into one reply: two readers ask the same runner for disjoint
    key sets, and a single dict carrying both would let either reader pass while asking for the
    other's keys. An override lands on whichever answer already owns that key, so a mode still
    overrides exactly one field.
    """
    answers = {
        "upgrade": {
            "Result": "success",
            "ExecMainStatus": "0",
            "ExecMainExitTimestamp": _MEASURED_RAN,
            "StampEpoch": str(int(_MEASURED_STAMP.timestamp())),
            "RebootRequired": "",
            "RebootPkgs": "",
        },
        # A healthy bridge: capped at the unit's own 24/12 GiB, peak at the steady draw, no restart.
        "agentboard": {
            "MemoryMax": str(24 * _GIB),
            "MemoryHigh": str(12 * _GIB),
            "MemoryPeak": str(3645800448),
            "NRestarts": "0",
        },
    }
    for key, value in overrides.items():
        for answer in answers.values():
            if key in answer:
                answer[key] = value
                break
        else:
            raise AssertionError(f"override {key!r} matches no host read -- it would be silently dropped")
    calls = []

    def runner(read):
        calls.append(read)
        which = "agentboard" if ops_daily.AGENTBOARD_UNIT in read.block else "upgrade"
        return "".join(f"{key}={value}\n" for key, value in answers[which].items())

    runner.calls = calls
    return runner


def _wrapper_runs(monkeypatch, stdout, *, rc=0, stderr=""):
    """Every `subprocess.run` call recorded and answered with `stdout`, `rc` and `stderr` as `check=True`
    answers them: the route is read, nothing runs."""
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        if rc and kwargs.get("check"):
            raise subprocess.CalledProcessError(rc, argv, output=stdout, stderr=stderr)
        return subprocess.CompletedProcess(argv, rc, stdout=stdout, stderr=stderr)

    monkeypatch.setattr(ops_daily.subprocess, "run", run)
    return calls


_HOST_RUN_SH = (ops_daily.REPO_ROOT / "infra/scripts/host-run.sh").read_text()


def _assert_the_wrapper_route(call, alias, block):
    """Spelt out rather than compared against `host_run_argv`, which a raw `ssh` argv would carry with it:
    a read past the wrapper is neither judged nor recorded."""
    argv, kwargs = call
    assert tuple(argv[:2]) == (str(ops_daily.REPO_ROOT / "infra/scripts/host-run.sh"), "--timeout"), argv
    assert tuple(argv[3:]) == (alias,), argv
    assert kwargs["input"] == block, kwargs
    assert kwargs["check"] is True, kwargs
    test = re.search(r'^\{ \[\[ "\$secs" =~ (\S+) \]\] && \[ "\$secs" -le "\$MAX_TIMEOUT" \]; \}', _HOST_RUN_SH, re.M)
    top = re.search(r"^MAX_TIMEOUT=([0-9]+)$", _HOST_RUN_SH, re.M)
    assert test and top, "host-run.sh's --timeout test moved; read it again"
    assert re.fullmatch(test.group(1), argv[2]) and int(argv[2]) <= int(top.group(1)), (argv, test.group(0), top.group(0))
    assert kwargs["timeout"] > int(argv[2]), (argv, kwargs)
