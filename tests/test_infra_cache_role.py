"""The cache role's converge guards: its digest and pins gates, the password refusal, the daemon configs' render and
drift report, the secret renders, the probes, memory overcommit, the restart handler and the cache Alloy's guards.

The files its tests read: `infra/ansible/roles/cache/tasks/main.yml`, `infra/ansible/roles/cache/defaults/main.yml`,
`infra/ansible/roles/cache/handlers/main.yml`, `infra/ansible/roles/cache/templates/valkey.conf.j2`,
`infra/ansible/roles/cache/templates/sentinel.conf.j2`, `infra/ansible/roles/cache/templates/users.acl.j2` and
`infra/ansible/roles/cache_link/tasks/main.yml`; each is named here so `infra/scripts/consumers.sh --direct` maps it
to this file."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml
from ansible.parsing.dataloader import DataLoader
from ansible.template import Templar

from tests.ansible_tasks import (
    ANSIBLE,
    CACHE,
    CACHE_LINK_TASKS,
    assert_that,
    find_task,
    iter_tasks,
    load_tasks,
    task_index,
    truthy,
    when_conditions,
)

CACHE_HANDLERS = ANSIBLE / "roles" / "cache" / "handlers" / "main.yml"
CACHE_DEFAULTS = ANSIBLE / "roles" / "cache" / "defaults" / "main.yml"
CACHE_BLOCK = "install Valkey and Sentinel (needs the pinned image digest)"
CACHE_FAILFAST = "fail fast if the pinned cache image digest was not supplied"
CACHE_PREFLIGHT = "preflight — refuse a digest the host has not pulled"
CACHE_PINS = "pins recording — refuse to replace a digest fleet-pins.md does not record"
CACHE_PINS_ECHO = "pins override accepted — the reason, on the record"
CACHE_PASSWORDS = "refuse a cache password shorter than five characters or outside letters and digits"
CACHE_RENDER = "render the daemon-owned configs when absent, or under cache_config_reset"
CACHE_DRIFT = "drift — report a daemon-owned config whose template no longer renders what this node was given"
CACHE_CLI_ENV = "render the root-only valkey-cli credential files"
CACHE_RESET_NEEDS_DIGEST = "refuse a config reset without the pinned image digest"
CACHE_PASSWORD_NAMES = (
    "cache_engine_password",
    "cache_replica_password",
    "cache_sentinel_password",
    "cache_sentinel_requirepass",
    "cache_exporter_password",
)
CACHE_GOOD_PASSWORDS = {name: "a1B2c3D4e5" for name in CACHE_PASSWORD_NAMES}


def _template(expr: str, variables: dict):
    from ansible.template import trust_as_template

    return Templar(loader=DataLoader(), variables=variables).template(trust_as_template(expr))


def test_cache_digest_failfast_refuses_an_empty_digest():
    task = find_task(load_tasks(CACHE), CACHE_FAILFAST)
    assert not truthy(assert_that(task), {"cache_image_digest": ""})
    assert truthy(assert_that(task), {"cache_image_digest": "sha256:" + "d" * 64})


def test_the_valkey_and_sentinel_tasks_run_only_on_a_converge_carrying_the_digest():
    tasks = load_tasks(CACHE)
    block = find_task(tasks, CACHE_BLOCK)
    assert when_conditions(block) == ["cache_image_digest is defined"]
    assert "cache_image_digest" not in yaml.safe_load(CACHE_DEFAULTS.read_text())
    assert block["block"][0]["name"] == CACHE_FAILFAST
    exempt = (CACHE_BLOCK, CACHE_RESET_NEEDS_DIGEST)
    outside = [t.get("name") for t in tasks if t.get("name") not in exempt and "cache_image_digest" in yaml.safe_dump(t)]
    assert outside == [], f"tasks outside the gated block read the digest: {outside}"


@pytest.mark.parametrize(
    ("variables", "expected"),
    [
        ({"cache_config_reset": "true"}, False),
        ({"cache_config_reset": "true", "cache_image_digest": "sha256:" + "d" * 64}, True),
        ({"cache_config_reset": False}, True),
    ],
    ids=["reset-without-digest", "reset-with-digest", "no-reset"],
)
def test_cache_config_reset_without_the_digest_is_refused_before_the_gate(variables, expected):
    tasks = load_tasks(CACHE)
    assert task_index(tasks, CACHE_RESET_NEEDS_DIGEST) < task_index(tasks, CACHE_BLOCK)
    assert truthy(assert_that(find_task(tasks, CACHE_RESET_NEEDS_DIGEST)), variables) is expected


def test_cache_empty_digest_failfast_precedes_residency_preflight():
    tasks = find_task(load_tasks(CACHE), CACHE_BLOCK)["block"]
    assert task_index(tasks, CACHE_FAILFAST) < task_index(tasks, CACHE_PREFLIGHT)


def test_cache_digest_preflight_refuses_an_unpulled_digest():
    task = find_task(load_tasks(CACHE), CACHE_PREFLIGHT)
    assert not truthy(assert_that(task), {"cache_digest_probe": {"rc": 1}})
    assert truthy(assert_that(task), {"cache_digest_probe": {"rc": 0}})


CACHE_PINS_BASE = {"cache_running_digest_probe": {"rc": 0, "stdout": "valkey/valkey@sha256:" + "d" * 64}}
CACHE_PINS_WITH = "| valkey + sentinel | zcrypto-valkey1 | `" + "d" * 12 + "` |"
CACHE_PINS_WITHOUT = "| valkey + sentinel | zcrypto-valkey1 | `" + "e" * 12 + "` |"
CACHE_PINS_REASON = "first pin recorded right after this converge"


@pytest.mark.parametrize(
    ("pins_text", "override", "expected"),
    [
        (CACHE_PINS_WITH, "", True),
        (CACHE_PINS_WITHOUT, "", False),
        (CACHE_PINS_WITHOUT, "true", False),
        (CACHE_PINS_WITHOUT, "short", False),
        (CACHE_PINS_WITHOUT, CACHE_PINS_REASON, True),
    ],
)
def test_cache_pins_recording_semantics(pins_text, override, expected):
    task = find_task(load_tasks(CACHE), CACHE_PINS)
    variables = {**CACHE_PINS_BASE, "cache_fleet_pins_text": pins_text, "pins_override": override}
    assert truthy(assert_that(task), variables) is expected


@pytest.mark.parametrize(
    ("pins_text", "override", "expected"),
    [
        (CACHE_PINS_WITHOUT, CACHE_PINS_REASON, True),
        (CACHE_PINS_WITHOUT, "", False),
        (CACHE_PINS_WITHOUT, "short", False),
        (CACHE_PINS_WITH, CACHE_PINS_REASON, False),
    ],
)
def test_cache_pins_override_echo_fires_only_on_an_accepted_override(pins_text, override, expected):
    task = find_task(load_tasks(CACHE), CACHE_PINS_ECHO)
    variables = {**CACHE_PINS_BASE, "cache_fleet_pins_text": pins_text, "pins_override": override}
    assert truthy(when_conditions(task), variables) is expected


@pytest.mark.parametrize("name", CACHE_PASSWORD_NAMES)
@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("abcd", False),
        ("abcde", True),
        ("", False),
        ("abc de", False),
        ("abc'de", False),
        ("abcde\n", False),
        ("a1B2c3D4e5", True),
        # a valid run after a refused character: only the refusal's start anchor turns it away
        ("abc de12345", False),
    ],
)
def test_cache_password_refusal(name, value, expected):
    task = find_task(load_tasks(CACHE), CACHE_PASSWORDS)
    assert truthy(assert_that(task), {**CACHE_GOOD_PASSWORDS, name: value}) is expected


def test_cache_password_refusal_names_the_key_and_never_the_value():
    task = find_task(load_tasks(CACHE), CACHE_PASSWORDS)
    variables = {**CACHE_GOOD_PASSWORDS, "cache_sentinel_requirepass": "ab c", "cache_exporter_password": "xyz"}
    message = _template(task["ansible.builtin.assert"]["fail_msg"], variables)
    assert message.startswith("cache_sentinel_requirepass, cache_exporter_password in group_vars/cache_host/vault.yml"), message
    assert "ab c" not in message and "xyz" not in message


@pytest.mark.parametrize(("reset", "expected"), [(False, False), ("false", False), (True, True), ("true", True)])
def test_cache_configs_render_only_when_absent_unless_reset(reset, expected):
    """`-e cache_config_reset=true` arrives as the string "true", so the string arms are the ones a converge passes."""
    task = find_task(load_tasks(CACHE), CACHE_RENDER)
    assert _template(task["ansible.builtin.template"]["force"], {"cache_config_reset": reset}) is expected


def test_cache_render_covers_the_daemon_files_and_each_has_a_template():
    task = find_task(load_tasks(CACHE), CACHE_RENDER)
    files = yaml.safe_load(CACHE_DEFAULTS.read_text())["cache_daemon_files"]
    assert task["loop"] == "{{ cache_daemon_files }}"
    assert files == ["valkey.conf", "sentinel.conf", "users.acl"], files
    assert all((CACHE.parents[1] / "templates" / f"{f}.j2").is_file() for f in files)


RENDERED = {"results": [{"item": "valkey.conf", "changed": True}, {"item": "sentinel.conf", "changed": False}]}


@pytest.mark.parametrize(
    ("recorded", "expected"),
    [({"sentinel.conf": "b" * 64}, True), ({"sentinel.conf": "a" * 64}, False), ({}, True)],
    ids=["recorded-and-matching", "recorded-and-drifted", "never-recorded"],
)
def test_cache_drift_reports_a_config_whose_template_moved(recorded, expected):
    task = find_task(load_tasks(CACHE), CACHE_DRIFT)
    variables = {"item": "sentinel.conf", "cache_recorded_sha": recorded, "cache_template_sha": {"sentinel.conf": "b" * 64}}
    assert truthy(assert_that(task), variables) is expected


def test_cache_drift_is_reported_never_fatal_and_skips_a_config_this_run_rendered():
    task = find_task(load_tasks(CACHE), CACHE_DRIFT)
    assert task.get("ignore_errors") is True, "a drift report that fails the play blocks every converge of the node until a reset"
    assert task.get("register"), "ansible-lint's ignore-errors rule admits an ignored failure only when its result is registered"
    assert not truthy(when_conditions(task), {"item": "valkey.conf", "cache_conf_render": RENDERED})
    assert truthy(when_conditions(task), {"item": "sentinel.conf", "cache_conf_render": RENDERED})


CACHE_ALLOY_SECRETS = "render the alloy secrets env file"
CACHE_LINK_CONF = "zcache mesh conf (this host's end and a peer per other member)"


@pytest.mark.parametrize(
    ("tasks", "name"),
    [(CACHE, CACHE_RENDER), (CACHE, CACHE_CLI_ENV), (CACHE, CACHE_ALLOY_SECRETS), (CACHE_LINK_TASKS, CACHE_LINK_CONF)],
    ids=["daemon-configs", "cli-env", "alloy-secrets", "wireguard-conf"],
)
def test_every_cache_secret_render_is_never_logged_or_diffed(tasks, name):
    task = find_task(load_tasks(tasks), name)
    assert task.get("no_log") is True and task.get("diff") is False, name
    assert task["ansible.builtin.template"]["mode"] == "0600", name


def test_every_cache_probe_never_fails_changes_or_skips_under_check():
    probes = [t for t, _ in iter_tasks(load_tasks(CACHE)) if re.search(r"\bprobe\b", str(t.get("name", "")))]
    assert len(probes) >= 4, [t["name"] for t in probes]
    for probe in probes:
        modes = (probe.get("failed_when"), probe.get("changed_when"), probe.get("check_mode"))
        assert modes == (False, False, False), f"{probe['name']!r}: failed_when, changed_when, check_mode = {modes}"


CACHE_SYSCTL = "enable memory overcommit for Valkey's forks (AOF rewrite, RDB save, replica sync)"


def test_the_cache_role_sets_memory_overcommit_on_every_converge_and_persists_it():
    tasks = load_tasks(CACHE)
    sysctl = find_task(tasks, CACHE_SYSCTL)["ansible.posix.sysctl"]
    assert (sysctl["name"], str(sysctl["value"]), sysctl["sysctl_set"], sysctl["state"]) == (
        "vm.overcommit_memory",
        "1",
        True,
        "present",
    )
    assert Path(sysctl["sysctl_file"]).parent == Path("/etc/sysctl.d") and sysctl["sysctl_file"].endswith(".conf")
    gates = next(g for t, g in iter_tasks(tasks) if t.get("name") == CACHE_SYSCTL)
    assert gates == (), f"the overcommit task is gated: {gates}"
    assert task_index(tasks, CACHE_SYSCTL) < task_index(tasks, CACHE_BLOCK)


CACHE_START = "enable + start the cache service (boot resume)"


@pytest.mark.parametrize(
    ("check_mode", "unit_changed", "start_changed", "active_before", "expected"),
    [
        (True, True, False, None, False),
        (True, False, False, "active", True),
        (True, False, True, "inactive", False),
        (False, True, True, "inactive", False),
        (False, True, False, "active", True),
        (False, False, True, "inactive", False),
        (False, False, False, "active", True),
        (False, False, True, "active", True),
    ],
    ids=[
        "first-install-preview",
        "preview-of-a-unit-edit",
        "preview-of-a-stopped-node",
        "first-install",
        "unit-edit-on-a-running-node",
        "a-stopped-node-this-run-started",
        "config-change-on-a-running-node",
        "an-enable-flip-on-a-running-node",
    ],
)
def test_the_cache_restart_handler_stands_down_on_a_first_install_preview_and_after_a_start_this_converge_made(
    check_mode, unit_changed, start_changed, active_before, expected
):
    handler = find_task(load_tasks(CACHE_HANDLERS), "restart cache service")
    # The start task's result: skipped on a first-install preview; otherwise `status` is the unit as
    # systemctl showed it before the task acted, and `changed` reports an enable flip as well as a start.
    if active_before is None:
        start = {"changed": False, "skipped": True}
    else:
        start = {"changed": start_changed, "status": {"ActiveState": active_before}}
    variables = {"ansible_check_mode": check_mode, "cache_unit_install": {"changed": unit_changed}, "cache_service_start": start}
    assert truthy(when_conditions(handler), variables) is expected


def test_the_cache_start_task_registers_what_its_restart_handler_reads():
    start = find_task(load_tasks(CACHE), CACHE_START)
    handler = find_task(load_tasks(CACHE_HANDLERS), "restart cache service")
    read = re.findall(r"\b(\w+)\.status\.ActiveState\b", " ".join(when_conditions(handler)))
    assert read == [start.get("register")], (read, start.get("register"))


# --- the cache nodes' Alloy: the digest shape, the pins refusal, and the drift assert ---------------
CACHE_ALLOY_DIGEST_SHAPE = "refuse an Alloy digest that is not a full sha256"
CACHE_ALLOY_PINS = "alloy pins recording — refuse to replace an Alloy digest fleet-pins.md does not record"
CACHE_ALLOY_PINS_ECHO = "alloy pins recording — the accepted override's reason, on the record"
CACHE_ALLOY_DRIFT = "assert the deployed alloy config matches the repo"
CACHE_ALLOY_RUNNING = {"cache_alloy_running_digest_probe": {"rc": 0, "stdout": "grafana/alloy@sha256:" + "a" * 64}}
CACHE_ALLOY_PINS_WITH = "| alloy | zcrypto-valkey1 | `" + "a" * 12 + "` — v1.19.2 | 2026-09-25 10:00:00 | prior |"
CACHE_ALLOY_PINS_WITHOUT = "| alloy | zcrypto-valkey1 | `" + "b" * 12 + "` — v1.19.2 | 2026-09-25 10:00:00 | prior |"


@pytest.mark.parametrize(
    ("digest", "expected"),
    [("sha256:" + "c" * 64, True), ("", False), ("sha256:" + "c" * 12, False), ("c" * 64, False)],
)
def test_cache_alloy_digest_must_be_a_full_sha256(digest, expected):
    task = find_task(load_tasks(CACHE), CACHE_ALLOY_DIGEST_SHAPE)
    assert truthy(assert_that(task), {"cache_alloy_digest": digest}) is expected


@pytest.mark.parametrize(
    ("pins_text", "override", "expected"),
    [
        (CACHE_ALLOY_PINS_WITH, "", True),
        (CACHE_ALLOY_PINS_WITHOUT, "", False),
        (CACHE_ALLOY_PINS_WITHOUT, "true", False),
        (CACHE_ALLOY_PINS_WITHOUT, "short", False),
        (CACHE_ALLOY_PINS_WITHOUT, "recorded in pins right after the emergency roll", True),
    ],
)
def test_cache_alloy_pins_recording_semantics(pins_text, override, expected):
    task = find_task(load_tasks(CACHE), CACHE_ALLOY_PINS)
    variables = {**CACHE_ALLOY_RUNNING, "cache_alloy_fleet_pins_text": pins_text, "pins_override": override}
    assert truthy(assert_that(task), variables) is expected


def test_cache_alloy_pins_refusal_stands_down_when_no_alloy_runs():
    task = find_task(load_tasks(CACHE), CACHE_ALLOY_PINS)
    assert not truthy(when_conditions(task), {"cache_alloy_running_digest_probe": {"rc": 1, "stdout": ""}})


@pytest.mark.parametrize(
    ("pins_text", "override", "expected"),
    [
        (CACHE_ALLOY_PINS_WITH, "a reason long enough", False),
        (CACHE_ALLOY_PINS_WITHOUT, "a reason long enough", True),
        (CACHE_ALLOY_PINS_WITHOUT, "short", False),
    ],
)
def test_cache_alloy_pins_echo_fires_only_on_an_accepted_override(pins_text, override, expected):
    task = find_task(load_tasks(CACHE), CACHE_ALLOY_PINS_ECHO)
    variables = {**CACHE_ALLOY_RUNNING, "cache_alloy_fleet_pins_text": pins_text, "pins_override": override}
    assert truthy(when_conditions(task), variables) is expected


def test_the_cache_alloy_guards_run_only_on_a_converge_carrying_the_digest():
    block = next(t for t in load_tasks(CACHE) if t.get("name", "").startswith("install the cache telemetry stack"))
    assert block["when"] == "cache_alloy_digest is defined"
    names = [t["name"] for t in block["block"]]
    assert names.index(CACHE_ALLOY_DIGEST_SHAPE) == 0
    assert names.index(CACHE_ALLOY_PINS) < names.index("install the alloy pipeline config")


@pytest.mark.parametrize(
    ("variables", "expected"),
    [
        ({"cache_deployed_alloy_config": {"stat": {"exists": True}}}, True),
        ({"cache_deployed_alloy_config": {"stat": {"exists": False}}}, False),
        ({"cache_deployed_alloy_config": {"stat": {"exists": True}}, "cache_alloy_digest": "sha256:" + "c" * 64}, False),
    ],
)
def test_cache_alloy_drift_assert_runs_only_where_it_cannot_be_repaired(variables, expected):
    task = find_task(load_tasks(CACHE), CACHE_ALLOY_DRIFT)
    assert truthy(when_conditions(task), variables) is expected
    assert assert_that(task) == ["cache_deployed_alloy_config.stat.checksum == cache_repo_alloy_config.stat.checksum"]
