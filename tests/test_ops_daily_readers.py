"""TDD for the Grafana- and Loki-side readers of `infra/scripts/ops_daily.py`: the alert states, the fleet verdict,
the dead-men and the log plane, each reading through `infra/scripts/grafana_auth.py`; each is named here so
`infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import contextlib
import io
import json
import re
import urllib.error
import urllib.parse
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml

from tests.ops_daily_fixtures import _EMPTY_HISTORY, DAY, NOW, _canned, _raises, _recording, _report, _rules, ops_daily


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


def test_an_alert_s_runbook_is_the_page_its_summary_cites_not_the_first_page_it_mentions():
    def summary(own):
        return f"Stop the on-chain node first (infra/runbooks/ops-node.md#onchain-node). Runbook: {own}"

    payload = _rules(
        {
            "name": "Node · reboot pending",
            "uid": "zcrypto-capture-reboot-pending",
            "state": "firing",
            "labels": {},
            "annotations": {"summary": summary("infra/runbooks/hosts.md#zcrypto-capture-reboot-pending")},
            "alerts": [{"state": "Alerting", "labels": {"host": "ops"}}],
        },
        {
            "name": "Ops · disk low",
            "uid": "zcrypto-ops-disk-low",
            "state": "inactive",
            "labels": {},
            "annotations": {"summary": summary("infra/runbooks/ops-node.md#zcrypto-ops-disk-low")},
            "alerts": [],
        },
        {
            "name": "Ops · cites no page",
            "uid": "zcrypto-ops-uncited",
            "state": "firing",
            "labels": {},
            "annotations": {"summary": "read infra/runbooks/ops-node.md#onchain-node"},
            "alerts": [{"state": "Alerting", "labels": {"host": "ops"}}],
        },
        {
            "name": "Node · cites then names",
            "uid": "zcrypto-node-cites-first",
            "state": "firing",
            "labels": {},
            "annotations": {
                "summary": "Runbook: infra/runbooks/hosts.md#zcrypto-node-cites-first, then infra/runbooks/fleet.md#reboots"
            },
            "alerts": [{"state": "Alerting", "labels": {"host": "ops"}}],
        },
    )
    history = _history({"previous": "Pending", "current": "Alerting", "ruleUID": "zcrypto-ops-disk-low", "ruleTitle": "t"})
    read = ops_daily.read_alerts("tok", now=NOW, window=DAY, opener=_canned(payload, history))
    assert {a.uid: a.runbook for a in read.firing_now} == {
        "zcrypto-capture-reboot-pending": "infra/runbooks/hosts.md#zcrypto-capture-reboot-pending",
        "zcrypto-ops-uncited": None,
        "zcrypto-node-cites-first": "infra/runbooks/hosts.md#zcrypto-node-cites-first",
    }
    assert {a.uid: a.runbook for a in read.fired_in_window} == {
        "zcrypto-capture-reboot-pending": "infra/runbooks/hosts.md#zcrypto-capture-reboot-pending",
        "zcrypto-ops-disk-low": "infra/runbooks/ops-node.md#zcrypto-ops-disk-low",
        "zcrypto-ops-uncited": None,
        "zcrypto-node-cites-first": "infra/runbooks/hosts.md#zcrypto-node-cites-first",
    }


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
        matchers = [*re.findall(r'\bhost\s*(=~|!=|!~|=)\s*"([^"]*)"', expr) for expr in exprs]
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


def test_anything_fired_exits_one():
    firing = ops_daily.AlertsRead(firing_now=[ops_daily.Alert("u", "t", "firing", None, None, ("ops",))])
    assert _report(alerts=firing).exit_code == 1


def test_a_source_the_instrument_could_not_read_exits_two_and_names_it():
    """A source it cannot reach is a finding ABOUT that source, never a silent gap."""
    r = _report(alerts=ops_daily.AlertsRead(unreadable="rules API 502"))
    assert r.exit_code == 2 and "rules API 502" in r.markdown()


def test_unreadable_outranks_fired_so_a_partial_read_is_never_reported_as_attention_only():
    firing = ops_daily.AlertsRead(
        firing_now=[ops_daily.Alert("u", "t", "firing", None, None, ("ops",))], unreadable="history truncated"
    )
    assert _report(alerts=firing).exit_code == 2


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


def test_a_windowed_verdict_check_keeps_the_instant_reads_presence():
    windowed = [(n, e) for n, e, _ in ops_daily.VERDICT_CHECKS if re.search(r"\[\d+[smhdwy][\dsmhdwy:]*\]", e)]
    assert [n for n, _ in windowed] == ["reconcile source lag", "logship drops"], windowed
    for name, expr in windowed:
        (metric,) = set(_METRIC.findall(expr))
        assert expr.endswith(f" and max({metric})"), f"{name}: {expr}"


def test_the_source_lag_check_waits_as_long_as_its_rule():
    (rule,) = [r for r in yaml.safe_load(_ALERTS.read_text())["rules"] if r["uid"] == "zcrypto-reconcile-source-lag"]
    (expr,) = [e for n, e, _ in ops_daily.VERDICT_CHECKS if n == "reconcile source lag"]
    window = f"max(min_over_time(zcrypto_reconcile_source_lag_seconds[{rule['for']}]))"
    assert expr == f"{window} and max(zcrypto_reconcile_source_lag_seconds)", expr


def test_the_healthchecks_fixture_carries_no_key_the_read_only_fetch_never_returns():
    fixture = Path(__file__).resolve().parent / "fixtures" / "healthchecks_descriptions.json"
    definitions = {"name", "tags", "desc", "grace", "manual_resume", "timeout", "schedule", "tz"}
    extra = sorted({*check for check in json.loads(fixture.read_text())} - definitions)
    assert not extra, f"the fixture grew {extra}, which the read-only fetch does not return"
