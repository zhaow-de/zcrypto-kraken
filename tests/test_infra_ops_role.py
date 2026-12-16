"""The ops role's converge guards: its digest and pins gates, the liquidations re-pin guards, the panel timers, the
timers' check-mode guard, its directories and keys, the on-chain block, the chain root's one writer and the role's assets.

The files its tests read: `infra/ansible/roles/ops/tasks/main.yml`, `infra/ansible/roles/ops/defaults/main.yml`,
`infra/ansible/roles/ops/templates/compose.yaml.j2` and `infra/ansible/host_vars/zcrypto-ops/vars.yml`; and
`infra/ansible/host_vars/zcrypto/vars.yml`, which no test here reads, named because `infra/scripts/move-prover.py`
reads `zcrypto-ops` as the word `zcrypto`; each is named here so `infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
from fnmatch import fnmatch
from pathlib import Path

import pytest
import yaml
from ansible.parsing.dataloader import DataLoader
from ansible.template import Templar

from tests.ansible_tasks import (
    ANSIBLE,
    OPS,
    REPO,
    _first_balanced_group,
    _render,
    assert_that,
    find_task,
    iter_tasks,
    load_tasks,
    set_facts,
    task_index,
    truthy,
    when_conditions,
)

OPS_DIGEST_PREFLIGHT = "preflight — refuse a digest the host has not pulled"


def test_ops_digest_preflight():
    task = find_task(load_tasks(OPS), OPS_DIGEST_PREFLIGHT)
    assert not truthy(assert_that(task), {"ops_digest_probe": {"rc": 1}})
    assert truthy(assert_that(task), {"ops_digest_probe": {"rc": 0}})


def test_ops_digest_preflight_skips_a_digestless_converge():
    # Without this, an alloy-only converge (no `-e ops_image_digest`) would hit `ops_digest_probe.rc`
    # from a probe that was itself skipped, and refuse the run this role explicitly supports.
    task = find_task(load_tasks(OPS), OPS_DIGEST_PREFLIGHT)
    assert truthy(when_conditions(task), {"ops_image_digest": "sha256:" + "e" * 64})
    assert not truthy(when_conditions(task), {})


LIQUIDATIONS = "liquidations — require an explicit roll-after/defer decision on a repin"


@pytest.mark.parametrize(
    ("decision", "pin_differs", "expected"),
    [
        ("", True, False),  # a repin with no decision -> refuse
        ("yes", True, False),  # a boolean-ish answer is not one of the two decisions
        ("roll-after", True, True),
        ("defer", True, True),
        ("", False, True),  # the file already pins this digest -> not a repin, nothing to decide
    ],
)
def test_liquidations_repin_decision(decision, pin_differs, expected):
    task = find_task(load_tasks(OPS), LIQUIDATIONS)
    deployed = "sha256:" + ("d" * 64 if pin_differs else "e" * 64)
    variables = {
        "ops_image_digest": "sha256:" + "e" * 64,
        "ops_liquidations_pin_probe": {"stdout": '    image: "ghcr.io/zhaow-de/zcrypto-capture@' + deployed + '"'},
        "liquidations_decision": decision,
    }
    assert truthy(assert_that(task), variables) is expected


def test_liquidations_guard_skips_a_digestless_converge():
    task = find_task(load_tasks(OPS), LIQUIDATIONS)
    probed = {
        "ops_liquidations_pin_probe": {"rc": 0},
        "ops_liquidations_compose_stat": {"stat": {"exists": True, "readable": True}},
    }
    assert truthy(when_conditions(task), {**probed, "ops_image_digest": "sha256:" + "e" * 64})
    assert not truthy(when_conditions(task), probed)


# --- liquidations rc split (spec 00083 D9): absent file stands down, unreadable file refuses -----


def _liq_readable_guard():
    tasks = load_tasks(OPS)
    return find_task(tasks, "liquidations — an unreadable compose file is a fault, never a first-provision skip")


def _liq_decision_guard():
    tasks = load_tasks(OPS)
    return find_task(tasks, LIQUIDATIONS)


def test_unreadable_compose_refuses():
    v = {
        "ops_image_digest": "sha256:" + "ab" * 32,
        "ops_liquidations_compose_stat": {"stat": {"exists": True, "readable": False}},
    }
    assert not truthy(assert_that(_liq_readable_guard()), v)


# The stat MODULE's own failure is a fourth shape, distinct from the three the rc split names: an
# EACCES on the path (an unreadable PARENT dir stats EACCES, not ENOENT) registers no `stat` key at
# all, and `stat.exists | default(false)` cannot tell that shape from "absent".
def test_a_failed_stat_probe_reaches_the_refusal():
    v = {
        "ops_image_digest": "sha256:" + "ab" * 32,
        "ops_liquidations_compose_stat": {"failed": False, "msg": "Permission denied"},
    }
    conds = " and ".join("(%s)" % c for c in when_conditions(_liq_readable_guard()))
    assert truthy(conds, v), "a failed probe must REACH the assert, never skip it"
    assert not truthy(assert_that(_liq_readable_guard()), v)


def test_readable_compose_passes_the_readability_guard():
    v = {
        "ops_image_digest": "sha256:" + "ab" * 32,
        "ops_liquidations_compose_stat": {"stat": {"exists": True, "readable": True}},
    }
    assert truthy(assert_that(_liq_readable_guard()), v)


def test_absent_file_skips_both_guards():
    v = {
        "ops_image_digest": "sha256:" + "ab" * 32,
        "ops_liquidations_compose_stat": {"stat": {"exists": False}},
    }
    for guard in (_liq_readable_guard(), _liq_decision_guard()):
        conds = " and ".join("(%s)" % c for c in when_conditions(guard))
        assert not truthy(conds, v)


def test_decision_guard_engages_when_file_exists():
    v = {
        "ops_image_digest": "sha256:" + "ab" * 32,
        "ops_liquidations_compose_stat": {"stat": {"exists": True, "readable": True}},
        "ops_liquidations_pin_probe": {"rc": 1, "stdout": ""},
        "liquidations_decision": "",
    }
    conds = " and ".join("(%s)" % c for c in when_conditions(_liq_decision_guard()))
    assert truthy(conds, v)
    assert not truthy(assert_that(_liq_decision_guard()), v)  # empty stdout + no decision -> refuse


def test_stat_probe_resolves_symlinks():
    # Textual pin, not a Templar fixture: `follow: true` is what makes a dangling compose.yaml
    # symlink read as absent -- spec 00083 D9's `test -e`/`test -r` semantics -- instead of tripping
    # the readability guard's chmod/chown fail_msg on a target that was never a permission fault.
    task = find_task(load_tasks(OPS), "probe — the deployed liquidations compose file (existence vs readability)")
    assert task["ansible.builtin.stat"]["follow"] is True
    # Spec 00083 D9 also specifies `failed_when: false`: a stat MODULE failure would otherwise abort
    # the play — dropping the host from every later play — instead of letting the two guards below
    # decide from what the probe registered.
    assert task["failed_when"] is False


def test_liquidations_refuses_a_compose_file_without_a_digest_line():
    task = find_task(load_tasks(OPS), LIQUIDATIONS)
    variables = {
        "ops_image_digest": "sha256:" + "e" * 64,
        "ops_liquidations_pin_probe": {"rc": 1, "stdout": ""},
        "liquidations_decision": "",
    }
    assert not truthy(assert_that(task), variables)


def test_panel_timer_hold_excludes_only_the_panel_timer():
    from ansible.template import trust_as_template

    task = find_task(load_tasks(OPS), "enable + start the replay + panel + tape-bars timers")
    loop_expr = task["loop"]
    held = Templar(loader=DataLoader(), variables={"ops_panel_timer_hold": True}).template(trust_as_template(loop_expr))
    live = Templar(loader=DataLoader(), variables={"ops_panel_timer_hold": False}).template(trust_as_template(loop_expr))
    # the hold is OPT-IN: an ordinary converge (variable unset) must still arm the panel timer.
    unset = Templar(loader=DataLoader(), variables={}).template(trust_as_template(loop_expr))
    # ONLY the panel timer is held: the hold exists for the panel-regeneration window, and tape-bars
    # writes a different tree that the rebuild never touches.
    assert "panel-materialize" not in held and "verify-replay" in held and "verified-replay" in held
    assert "tape-bars" in held and "tape-bars" in live and "tape-bars" in unset
    assert "panel-materialize" in live
    assert "panel-materialize" in unset


def test_panel_regenerate_is_installed_by_the_ops_role():
    tasks = load_tasks(OPS)
    name = "install the panel regenerate flow (delete-and-rebuild with its refusals)"
    task = find_task(tasks, name)
    assert task["ansible.builtin.template"]["dest"] == "/usr/local/sbin/zcrypto-panel-regenerate"
    assert task["ansible.builtin.template"]["mode"] == "0755"
    # TOP-LEVEL and ungated is the load-bearing half, and find_task recurses into `block:` -- so the
    # assertions above stay green with this task moved back inside the digest gate, which is exactly
    # the regression that stops the script landing on a digestless converge. Scan the top level.
    assert name in [t.get("name") for t in tasks]
    assert "when" not in task


OPS_PINS = "pins recording — refuse to replace a digest fleet-pins.md does not record"
# The probe behind this inspects the liquidations-poll CONTAINER, never the compose file: the file
# can pin one digest while the container runs another.
OPS_PINS_BASE = {
    "ops_image_digest": "sha256:" + "c" * 64,
    "ops_running_digest_probe": {"rc": 0, "stdout": "ghcr.io/zhaow-de/zcrypto-capture@sha256:" + "a" * 64},
}
OPS_PINS_WITH = "| ops | zcrypto-ops | `" + "a" * 12 + "` |"
OPS_PINS_WITHOUT = "| ops | zcrypto-ops | `" + "b" * 12 + "` |"
OPS_PINS_REASON = "recorded in pins after emergency roll"


def test_ops_pins_recording_passes_a_recorded_pin():
    task = find_task(load_tasks(OPS), OPS_PINS)
    variables = {**OPS_PINS_BASE, "ops_fleet_pins_text": OPS_PINS_WITH, "pins_override": ""}
    assert truthy(assert_that(task), variables)


@pytest.mark.parametrize(
    ("override", "expected"),
    [("", False), ("short", False), (OPS_PINS_REASON, True)],
)
def test_ops_pins_override_semantics(override, expected):
    task = find_task(load_tasks(OPS), OPS_PINS)
    variables = {**OPS_PINS_BASE, "ops_fleet_pins_text": OPS_PINS_WITHOUT, "pins_override": override}
    assert truthy(assert_that(task), variables) is expected


def test_ops_pins_guard_skips_a_digestless_converge():
    task = find_task(load_tasks(OPS), OPS_PINS)
    live = {**OPS_PINS_BASE, "ops_fleet_pins_text": OPS_PINS_WITH}
    assert truthy(when_conditions(task), live)
    assert not truthy(when_conditions(task), {k: v for k, v in live.items() if k != "ops_image_digest"})


@pytest.mark.parametrize(
    ("pins_text", "override", "expected"),
    [
        (OPS_PINS_WITHOUT, OPS_PINS_REASON, True),  # override accepted over an unrecorded pin -> echo the why
        (OPS_PINS_WITHOUT, "", False),  # no override -> the assert refused; there is no why to echo
        (OPS_PINS_WITH, OPS_PINS_REASON, False),  # the pin IS recorded -> nothing was overridden
    ],
)
def test_ops_pins_override_echo_fires_only_on_an_accepted_override(pins_text, override, expected):
    task = find_task(load_tasks(OPS), "pins override accepted — the reason, on the record")
    variables = {**OPS_PINS_BASE, "ops_fleet_pins_text": pins_text, "pins_override": override}
    assert truthy(when_conditions(task), variables) is expected


# --- the ops role's new-timer check-mode guard ------------------------------------------------
# Without it ANY newly added timer is unconvergeable through the sanctioned path: under --check the
# unit file is never really written, so enable+start cannot find it, the preview fails, and
# converge.sh refuses the real pass while the preview is red.
OPS_TIMER_ENABLE = "enable + start the replay + panel + tape-bars timers"


@pytest.mark.parametrize(
    ("check_mode", "units_changed", "expected", "why"),
    [
        (True, True, False, "first install under --check: the unit was never written, so skip"),
        (True, False, True, "check mode but units unchanged: they exist, so preview the enable"),
        (False, True, True, "REAL run: the render already wrote them — never skip"),
        (False, False, True, "real run, nothing new: enable is idempotent and still runs"),
    ],
)
def test_the_new_timer_guard_never_skips_a_real_run(check_mode, units_changed, expected, why):
    task = find_task(load_tasks(OPS), OPS_TIMER_ENABLE)
    variables = {
        "ansible_check_mode": check_mode,
        "ops_unit_install": {"changed": units_changed},
    }
    assert truthy(when_conditions(task), variables) is expected, why


# --- The probe must name a container that EXISTS ------------------------------------------------
# A pins probe naming a literal the compose template does not render makes `docker inspect` return
# rc=1 forever, so the guard's `when: ... rc == 0` gate skips the assert on every ops converge --
# fail-OPEN. Both sites read `ops_liquidations_container` so they cannot disagree.
OPS_TASKS = ANSIBLE / "roles" / "ops" / "tasks" / "main.yml"
OPS_DEFAULTS = ANSIBLE / "roles" / "ops" / "defaults" / "main.yml"
OPS_COMPOSE_TEMPLATE = ANSIBLE / "roles" / "ops" / "templates" / "compose.yaml.j2"


def test_ops_pins_probe_inspects_the_container_the_compose_template_names():
    probe = find_task(load_tasks(OPS_TASKS), "probe — the currently-running digest this converge would replace (pins recording)")
    command = probe["ansible.builtin.command"]
    rendered = yaml.safe_load(OPS_DEFAULTS.read_text())["ops_liquidations_container"]

    # the probe inspects the variable, never a literal -- a literal is how the two drifted before
    assert "{{ ops_liquidations_container }}" in command, (
        f"the pins probe must inspect ops_liquidations_container, not a literal: {command!r}"
    )
    # and the template names the same variable, so they cannot disagree
    template = OPS_COMPOSE_TEMPLATE.read_text()
    assert "container_name: {{ ops_liquidations_container }}" in template, (
        "the liquidations compose template must render container_name from ops_liquidations_container"
    )
    # the value is a container name, not a CLI subcommand: the entrypoint runs `zcrypto
    # liquidations-poll`, and naming THAT is the exact defect this test exists to prevent
    assert rendered != "liquidations-poll", "ops_liquidations_container is the entrypoint command, not a container name"
    # and EVERY entrypoint the template can render still ends in that subcommand. Asserted over
    # both branches, not one: the ops host defines `mon_ingest_logship_password`, so production renders
    # ["zcrypto", "--ship-logs", "liquidations-poll"] and a check for the bare
    # '"zcrypto", "liquidations-poll"' fragment would pin only the branch production never takes.
    entrypoints = [l.strip() for l in template.splitlines() if l.strip().startswith("entrypoint:")]
    assert len(entrypoints) == 2, f"expected both logship branches to render an entrypoint: {entrypoints}"
    for line in entrypoints:
        assert line.endswith('"liquidations-poll"]'), (
            f"every rendered entrypoint must invoke the liquidations-poll subcommand: {line}"
        )


OPS_OUTBOX_TASK = "ensure the ops hot-out outbox directory exists"
OPS_ROLLING_STAGING_TASK = "ensure the rolling canonical's staging directory exists"


def test_the_rolling_staging_dir_is_the_outboxs_sibling_with_its_owner_group_and_mode():
    tasks = load_tasks(OPS_TASKS)
    staging = find_task(tasks, OPS_ROLLING_STAGING_TASK)
    assert staging["ansible.builtin.file"] == {
        "path": "{{ ops_data_dir }}/{{ ops_rolling_staging_subdir }}",
        "state": "directory",
        "owner": "{{ ops_data_user }}",
        "group": "{{ ops_hot_group }}",
        "mode": "2775",
    }
    assert "when" not in staging, "ungated like the outbox: a converge without a digest still leaves the staging in place"
    assert task_index(tasks, OPS_ROLLING_STAGING_TASK) > task_index(tasks, OPS_OUTBOX_TASK)
    defaults = yaml.safe_load(OPS_DEFAULTS.read_text())
    staging_subdir = defaults["ops_rolling_staging_subdir"]
    assert "/" not in staging_subdir and staging_subdir != defaults["ops_hot_out_subdir"]


OPS_VINTAGE_DIRS_TASK = "ensure the vintage record, staging and versions-table directories exist"
OPS_VINTAGES_PULL_KEY_TASK = "install the vintages pull key (rrsync -ro) on zcrypto-data"
OPS_HOST_VARS = ANSIBLE / "host_vars" / "zcrypto-ops" / "vars.yml"


def test_the_vintage_directories():
    from cli.vintage.record import RECORD_SUBDIR, STAGING_SUBDIR

    tasks = load_tasks(OPS_TASKS)
    task = tasks[task_index(tasks, OPS_VINTAGE_DIRS_TASK)]
    assert "when" not in task, "ungated: a converge without a digest still leaves the record's directories in place"
    assert task["ansible.builtin.file"] == {
        "path": "{{ item.path }}",
        "state": "directory",
        "owner": "{{ ops_data_user }}",
        "group": "{{ ops_data_user }}",
        "mode": "{{ item.mode }}",
    }
    root = "{{ ops_data_dir }}/{{ ops_vintages_subdir }}"
    versions = "{{ ops_data_dir }}/{{ ops_vintage_versions_subdir }}"
    assert task["loop"] == [
        {"path": root, "mode": "0755"},
        {"path": f"{root}/{RECORD_SUBDIR}", "mode": "0755"},
        {"path": f"{root}/{STAGING_SUBDIR}", "mode": "0750"},
        {"path": versions, "mode": "0755"},
    ]
    defaults = yaml.safe_load(OPS_DEFAULTS.read_text())
    vintages, record, staging, table = (Path(_render(item["path"], defaults)) for item in task["loop"])
    assert record.parent == staging.parent == vintages and record != staging
    assert not table.is_relative_to(vintages)


def test_the_vintages_pull_key_serves_record_alone():
    from cli.vintage.record import RECORD_SUBDIR

    tasks = load_tasks(OPS_TASKS)
    index = task_index(tasks, OPS_VINTAGES_PULL_KEY_TASK)
    task = tasks[index]
    assert "when" not in task
    pull_keys = [i for i, t in enumerate(tasks) if "ansible.posix.authorized_key" in t]
    assert len(pull_keys) == 5 and pull_keys == list(range(pull_keys[0], pull_keys[0] + 5)) and index in pull_keys
    assert task["ansible.posix.authorized_key"] == {
        "user": "{{ ops_data_user }}",
        "exclusive": False,
        "key": "{{ ops_sync_vintages_authorized_key }}",
        "key_options": 'command="/usr/bin/rrsync -ro {{ ops_data_dir }}/{{ ops_vintages_subdir }}/record",restrict',
    }
    defaults = yaml.safe_load(OPS_DEFAULTS.read_text())
    options = _render(task["ansible.posix.authorized_key"]["key_options"], defaults)
    served = Path(re.fullmatch(r'command="/usr/bin/rrsync -ro (\S+)",restrict', options)[1])
    assert served.name == RECORD_SUBDIR
    assert served.parent == Path(defaults["ops_data_dir"]) / defaults["ops_vintages_subdir"]
    host_vars = yaml.safe_load(OPS_HOST_VARS.read_text())
    assert host_vars["ops_sync_vintages_authorized_key"] == (
        "{{ lookup('file', playbook_dir ~ '/files/sync_vintages_ed25519.pub') }}"
    )


def test_the_outbox_groups_gid_is_derived_beside_the_data_users():
    tasks = load_tasks(OPS_TASKS)
    (lookup,) = [i for i, t in enumerate(tasks) if t.get("ansible.builtin.getent", {}).get("key") == "{{ ops_hot_group }}"]
    (derive,) = [i for i, t in enumerate(tasks) if "ops_hot_gid" in t.get("ansible.builtin.set_fact", {})]
    first_gated_block = next(i for i, t in enumerate(tasks) if "block" in t and "digest is defined" in str(t.get("when", "")))
    assert tasks[lookup]["ansible.builtin.getent"]["database"] == "group"
    assert lookup < derive < first_gated_block, "the tape-bars runner reading the gid renders inside a digest-gated block"
    variables = {
        "ansible_facts": {"getent_group": {"zcrypto-hot": ["x", "1002", "zcrypto-data,zhaow"]}},
        "ops_hot_group": "zcrypto-hot",
    }
    assert set_facts(tasks[derive], variables)["ops_hot_gid"] == "1002"


OPS_ONCHAIN_DIRS_TASK = "ensure the on-chain node, index and chain directories exist"
OPS_ONCHAIN_BLOCK = "install the on-chain node and index project (needs both pinned image ids)"
OPS_ONCHAIN_COMPOSE_DIR_TASK = "ensure the on-chain compose project directory exists"


def test_the_onchain_roots_lie_outside_the_ops_data_root_but_the_chain():
    tasks = load_tasks(OPS_TASKS)
    index = task_index(tasks, OPS_ONCHAIN_DIRS_TASK)
    task = tasks[index]
    assert "when" not in task, "ungated: a converge without either image id still leaves the roots in place"
    assert index > task_index(tasks, OPS_VINTAGE_DIRS_TASK)
    assert task["ansible.builtin.file"] == {
        "path": "{{ item.path }}",
        "state": "directory",
        "owner": "{{ ops_data_user }}",
        "group": "{{ ops_data_user }}",
        "mode": "{{ item.mode }}",
    }
    assert task["loop"] == [
        {"path": "{{ ops_onchain_root }}", "mode": "0755"},
        {"path": "{{ ops_onchain_root }}/bitcoin", "mode": "0750"},
        {"path": "{{ ops_onchain_root }}/bitview", "mode": "0750"},
        {"path": "{{ ops_data_dir }}/{{ ops_onchain_subdir }}", "mode": "0755"},
    ]
    defaults = yaml.safe_load(OPS_DEFAULTS.read_text())
    root, node, index_root, chain = (Path(_render(item["path"], defaults)) for item in task["loop"])
    data = Path(defaults["ops_data_dir"])
    assert node.parent == index_root.parent == root and node != index_root
    assert not root.is_relative_to(data) and not data.is_relative_to(root)
    assert chain.parent == data


def test_the_onchain_block_renders_only_under_both_image_ids_and_starts_nothing():
    tasks = load_tasks(OPS_TASKS)
    index = task_index(tasks, OPS_ONCHAIN_BLOCK)
    block = tasks[index]
    ids = {"ops_bitcoind_image_id": "sha256:" + "b1" * 32, "ops_bitview_image_id": "sha256:" + "f7" * 32}
    when = when_conditions(block)
    assert truthy(when, ids)
    for absent in ({}, *({k: v} for k, v in ids.items())):
        assert not truthy(when, absent), absent
    uid = next(i for i, t in enumerate(tasks) if "ops_uid" in t.get("ansible.builtin.set_fact", {}))
    assert index > uid, "the compose file renders `user:` from ops_uid and ops_gid"
    assert index > task_index(tasks, OPS_ONCHAIN_DIRS_TASK), "the node's configuration renders into a root the preamble makes"

    inner = block["block"]
    names = [t["name"] for t in inner]
    assert names[0] == OPS_ONCHAIN_COMPOSE_DIR_TASK
    assert inner[0]["ansible.builtin.file"] == {
        "path": "{{ ops_onchain_compose_dir }}",
        "state": "directory",
        "owner": "root",
        "group": "root",
        "mode": "0755",
    }
    renders = {
        t["ansible.builtin.template"]["src"]: (i, t["ansible.builtin.template"])
        for i, t in enumerate(inner)
        if "ansible.builtin.template" in t
    }
    compose_at, compose = renders["onchain-compose.yaml.j2"]
    assert compose_at > 0
    assert compose == {
        "src": "onchain-compose.yaml.j2",
        "dest": "{{ ops_onchain_compose_dir }}/compose.yaml",
        "owner": "root",
        "group": "root",
        "mode": "0644",
    }
    assert renders["bitcoin.conf.j2"][1] == {
        "src": "bitcoin.conf.j2",
        "dest": "{{ ops_onchain_root }}/bitcoin/bitcoin.conf",
        "owner": "root",
        "group": "{{ ops_data_user }}",
        "mode": "0640",
    }

    # Module keys and their arguments alone: a refusal's message elsewhere in the role names `docker compose up`.
    # Each leaf is its name and its module and nothing beside them, so no `notify:` can hand a render to a handler.
    leaves = [t for t, _ in iter_tasks(inner)]
    modules = [(key, args) for t in leaves for key, args in t.items() if "." in key]
    assert [key for key, _ in modules] == ["ansible.builtin.file", "ansible.builtin.template", "ansible.builtin.template"]
    assert [set(t) for t in leaves] == [{"name", key} for key, _ in modules]
    arguments = yaml.safe_dump([args for _, args in modules])
    assert "docker_compose" not in arguments and not re.search(r"\bcompose\b.*\bup\b", arguments)


OPS_GUARD_RETIREMENT_BLOCK = "retire the on-chain guard"
OPS_WRITER_RUNNER_TASK = "install the on-chain writer runner script (needs the pinned image digest)"
OPS_WRITER_UNITS_BLOCK = "install the on-chain writer's unit and hourly timer (needs the pinned image digest and both image ids)"
_OPS_IMAGES = {
    "ops_image_digest": "sha256:" + "ab" * 32,
    "ops_bitcoind_image_id": "sha256:" + "b1" * 32,
    "ops_bitview_image_id": "sha256:" + "f7" * 32,
}


def test_the_guards_retirement_stops_its_timer_and_removes_its_files_on_every_converge():
    block = find_task(load_tasks(OPS_TASKS), OPS_GUARD_RETIREMENT_BLOCK)
    assert "when" not in block, "a routine ops roll hands no on-chain image id and retires the guard all the same"
    probe, stop, remove, reload = block["block"]
    timer = "/etc/systemd/system/zcrypto-onchain-guard.timer"
    assert probe["ansible.builtin.stat"]["path"] == timer
    assert stop["ansible.builtin.systemd_service"] == {
        "name": "zcrypto-onchain-guard.timer",
        "enabled": False,
        "state": "stopped",
    }
    # systemd refuses to stop a unit it cannot find, which is the host from the second converge on.
    for task in (stop, reload):
        for exists in (True, False):
            assert truthy(when_conditions(task), {probe["register"]: {"stat": {"exists": exists}}}) is exists, task["name"]
    assert "when" not in remove
    assert remove["ansible.builtin.file"] == {"path": "{{ item }}", "state": "absent"}
    assert remove["loop"] == [timer, timer.replace(".timer", ".service"), "/usr/local/sbin/zcrypto-onchain-guard"]
    assert reload["ansible.builtin.systemd_service"] == {"daemon_reload": True}


def test_the_writers_runner_needs_the_digest_and_its_units_all_three_images():
    tasks = load_tasks(OPS_TASKS)
    uid = next(i for i, t in enumerate(tasks) if "ops_uid" in t.get("ansible.builtin.set_fact", {}))

    index = task_index(tasks, OPS_WRITER_RUNNER_TASK)
    writer = tasks[index]
    assert writer["ansible.builtin.template"] == {
        "src": "onchain-write.sh.j2",
        "dest": "/usr/local/sbin/zcrypto-onchain-write",
        "owner": "root",
        "group": "root",
        "mode": "0700",
    }
    assert not {"no_log", "diff"} & set(writer), "no secret: it renders with its diff"
    digest = {"ops_image_digest": _OPS_IMAGES["ops_image_digest"]}
    assert truthy(when_conditions(writer), digest), "a routine roll hands the digest and no image id"
    assert not truthy(when_conditions(writer), {k: v for k, v in _OPS_IMAGES.items() if k not in digest})

    block_index = task_index(tasks, OPS_WRITER_UNITS_BLOCK)
    block = tasks[block_index]
    assert truthy(when_conditions(block), _OPS_IMAGES)
    for left_out in _OPS_IMAGES:
        assert not truthy(when_conditions(block), {k: v for k, v in _OPS_IMAGES.items() if k != left_out}), left_out
    inner = {t["name"]: t for t in block["block"]}
    (render,) = [t for t in inner.values() if "ansible.builtin.template" in t]
    assert render["ansible.builtin.template"]["src"] == "onchain-write.{{ item }}.j2"
    assert render["ansible.builtin.template"]["dest"] == "/etc/systemd/system/zcrypto-onchain-write.{{ item }}"
    assert render["loop"] == ["service", "timer"]
    (timer,) = [t for t in inner.values() if "ansible.builtin.systemd_service" in t]
    assert timer["ansible.builtin.systemd_service"]["name"] == "zcrypto-onchain-write.timer"
    assert timer["when"] == f"not (ansible_check_mode and {render['register']} is changed)"

    assert index > uid and block_index > uid, "the runner renders --user from ops_uid and ops_gid"
    assert block_index > index


# spec 00164's census, its pathspecs verbatim: each positive, and none reaching a vaulted file.
_CENSUS_PATHSPECS = (
    "cli/",
    "infra/README.md",
    "infra/docker/",
    "infra/grafana/",
    "infra/nas/",
    "infra/ops/",
    "infra/runbooks/",
    "infra/scripts/",
    "infra/systemd/",
    "infra/ansible/roles/",
    "infra/ansible/scripts/",
    "infra/ansible/inventory",
    "infra/ansible/site.yml",
    "infra/ansible/bootstrap.yml",
    "infra/ansible/group_vars/*/vars.yml",
    "infra/ansible/host_vars/*/vars.yml",
)
# The vaulted shapes, a superset of infra/scripts/consumers.sh's VAULT_EXCLUDES.
_VAULTED = ("*vault.yml", "*.vault", "*.sops.*", "*vault-password*", "infra/ansible/files/*_ed25519")


def test_the_chain_root_has_one_writer():
    assert [p for p in _CENSUS_PATHSPECS if p.startswith(":")] == []
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--", *_CENSUS_PATHSPECS], cwd=REPO, capture_output=True, text=True, check=True
    ).stdout.split("\0")
    assert not any(fnmatch(name, shape) for name in listed for shape in _VAULTED)
    census = subprocess.run(
        ["git", "grep", "-l", "ops_onchain_subdir", "--", *_CENSUS_PATHSPECS], cwd=REPO, capture_output=True, text=True, check=True
    ).stdout.splitlines()
    assert "infra/ansible/roles/ops/defaults/main.yml" in census, census
    templates = [path for path in census if path.startswith("infra/ansible/roles/ops/templates/")]
    assert templates == ["infra/ansible/roles/ops/templates/onchain-write.sh.j2"], census


# --- A1: the check-mode timer guard reads only `ops_unit_install`'s AGGREGATE changed flag, so it
# cannot separate a first install from an edit to a unit that already exists. The role's comment
# says so; these fixtures are the assertion of it.
def _unit_install(changed: list[bool]) -> dict:
    # The 8-item loop register the template module produces: the aggregate the guard reads, beside the
    # per-item `results` a narrowed guard would read.
    return {"changed": any(changed), "results": [{"changed": c} for c in changed], "skipped": False}


FIRST_INSTALL = _unit_install([True] * 8)
ONE_EDITED = _unit_install([True] + [False] * 7)
NOTHING_CHANGED = _unit_install([False] * 8)


@pytest.mark.parametrize(
    ("check_mode", "register", "expected", "why"),
    [
        (True, FIRST_INSTALL, False, "first install under --check: no unit was written, so skip"),
        (True, ONE_EDITED, False, "one PRE-EXISTING unit edited: the guard skips every preview anyway"),
        (True, NOTHING_CHANGED, True, "nothing changed under --check: every unit exists, so preview the enable"),
        (False, ONE_EDITED, True, "REAL run: the render already wrote the units — never skip"),
    ],
    ids=["check-first-install", "check-one-edited", "check-nothing-changed", "real-run-one-edited"],
)
def test_the_timer_guard_suppresses_the_preview_for_a_changed_unit_that_already_existed(check_mode, register, expected, why):
    task = find_task(load_tasks(OPS), OPS_TIMER_ENABLE)
    variables = {"ansible_check_mode": check_mode, "ops_unit_install": register}
    assert truthy(when_conditions(task), variables) is expected, why


def test_the_timer_guard_cannot_tell_a_first_install_from_an_edit_to_an_existing_unit():
    """Pins the blind spot the role's comment documents — the guard reads the aggregate `changed` alone — so a
    deliberate narrowing updates this test and that comment together instead of one drifting off the other."""
    when = when_conditions(find_task(load_tasks(OPS), OPS_TIMER_ENABLE))
    fresh = truthy(when, {"ansible_check_mode": True, "ops_unit_install": FIRST_INSTALL})
    edited = truthy(when, {"ansible_check_mode": True, "ops_unit_install": ONE_EDITED})
    assert fresh == edited, (
        f"the guard now separates the shapes (first-install={fresh}, edited={edited}): if that narrowing is "
        "deliberate, retire this pin and the role's comment in the same change"
    )
    assert edited is not truthy(when, {"ansible_check_mode": True, "ops_unit_install": NOTHING_CHANGED}), (
        "the guard must still evaluate differently when nothing changed, or it gates nothing"
    )


# --- A2: a probe without `failed_when: false` aborts the play on a non-zero rc, so the guard that
# reads its rc never evaluates at all.
def test_every_ops_probe_never_fails_the_play():
    probes = [t for t, _ in iter_tasks(load_tasks(OPS)) if str(t.get("name", "")).startswith("probe")]
    assert probes, "no probe selected in the ops role — the name convention the selection reads has moved"
    print(f"ops-role probes selected: {len(probes)} — {[t['name'] for t in probes]}")
    for probe in probes:
        assert probe.get("failed_when") is False, (
            f"{probe['name']!r} carries failed_when={probe.get('failed_when')!r}: a non-zero rc aborts the play "
            "before the guard that reads it can run"
        )


# --- A4: the role states the digest gate as its own convention. A task consumes an image reference
# when one appears in its own body OR in a file it renders — where the role's own comment locates it
# ("this script consumes no image reference"), the script being the RENDERED template.
OPS_DIGEST_GATE = "ops_image_digest is defined"
OPS_ROLE = ANSIBLE / "roles" / "ops"
# the two directories `_asset_candidates` searches by name; ansible's own search list is wider, which is
# why the walk that refuses a broken link spans the role rather than these two
OPS_ASSET_DIRS = ("files", "templates")


def _expand_src(src: str, task: dict) -> list[str]:
    # The names one `src:` stands for. `loop:` is the only repetition expanded here, so a task that
    # repeats through a `with_*` key is refused, by name, rather than read at its unexpanded spelling.
    # The templar is given `playbook_dir` and nothing else; a name it leaves carrying Jinja, or leaves
    # as something other than a string, is refused the same way.
    from ansible.errors import AnsibleError
    from ansible.template import trust_as_template

    def render(text: str, **extra):
        try:
            variables = {"playbook_dir": str(ANSIBLE)} | extra
            return Templar(loader=DataLoader(), variables=variables).template(trust_as_template(text))
        except AnsibleError:
            return text

    repeats = sorted(k for k in task if k.startswith("with_"))
    assert not repeats, (
        f"{task['name']!r} repeats {src!r} over {repeats}, which this selection does not expand: the assets "
        "that repetition names go unread"
    )
    loop = task.get("loop")
    if loop is None:
        names = [render(src)]
    else:
        items = loop if isinstance(loop, list) else render(loop) if isinstance(loop, str) else None
        assert isinstance(items, list) and items, (
            f"{task['name']!r} renders {src!r} over a `loop:` this selection cannot expand ({loop!r}): the "
            "assets it expands to go unread"
        )
        names = [render(src, item=item) for item in items]
    for name in names:
        assert isinstance(name, str), (
            f"{task['name']!r} expands {src!r} to {name!r}, which is not a name this selection can resolve: "
            "the asset it stands for goes unread"
        )
        assert "{{" not in name and "{%" not in name, (
            f"{task['name']!r} expands {src!r} to {name!r}, which the templar left unrendered: the asset it stands for goes unread"
        )
    return names


def _shape(path: Path) -> str:
    if path.is_symlink():
        return f"symlink -> {path.readlink()}"
    return "directory" if path.is_dir() else "file" if path.is_file() else "neither a file nor a directory"


def _asset_candidates(name: str) -> list[Path]:
    # Ansible's own resolver decides what the name reaches under each asset directory. This selection
    # adds the two conditions it needs, both on the NORMALIZED result: it exists, and it lies inside
    # the role. So two spellings that reach one file are one candidate, and a name that reaches
    # anywhere else — an absolute path, one climbing out through `../` — reaches nothing here.
    found: list[Path] = []
    for subdir in OPS_ASSET_DIRS:
        path = Path(os.path.normpath(DataLoader().path_dwim_relative(str(OPS_ROLE), subdir, name)))
        if path.is_relative_to(OPS_ROLE) and os.path.lexists(path) and path not in found:
            found.append(path)
    return found


def _role_asset(name: str) -> Path | None:
    # Two candidates pass only as one file's content under both asset directories, one passes only as
    # a regular file inside the role, and anything else a candidate can be — a directory, a link
    # leaving the role — is refused by name and by what it is. Absence stays silent here because a
    # dangling link anywhere in the role reds the presence walk below, whatever this makes of a name.
    found = _asset_candidates(name)
    if not found:
        return None
    usable = [p for p in found if p.is_file() and OPS_ROLE.resolve() in p.resolve().parents]
    shapes = ", ".join(f"{p} ({_shape(p)})" for p in found)
    if len(found) > 1:
        assert len(usable) == len(found) and len({hashlib.sha256(p.read_bytes()).hexdigest() for p in usable}) == 1, (
            f"{name!r} names something under both of {OPS_ROLE.name}/'s asset directories other than one "
            f"file's content — {shapes}: which one a task renders is the module's to decide, so this "
            "selection cannot read what that task consumes"
        )
    else:
        assert usable, (
            f"{name!r} names something under {OPS_ROLE.name}/ that is not a regular file inside the role "
            f"— {shapes}: this selection cannot read what that task consumes"
        )
    return usable[0]


def _body_text(task: dict) -> str:
    # WITHOUT the `when:`, which is what keeps the selection from reading the gate back to itself.
    return yaml.safe_dump({k: v for k, v in task.items() if k != "when"}, allow_unicode=True)


def _consumed_text(task: dict) -> str:
    # The task's body plus the text of every file its `src:` names. Nothing here reads how a `src:` is
    # written: each is expanded to names, each name resolved, and a file the resolution places inside
    # the role is read — the NFS export and the controller-side copy resolve elsewhere and add nothing.
    text = _body_text(task)
    for value in task.values():
        if not isinstance(value, dict) or "src" not in value:
            continue
        src = value["src"]
        assert isinstance(src, str), (
            f"{task['name']!r} names a `src:` that is not a string ({src!r}): this selection cannot resolve it"
        )
        for name in _expand_src(src, task):
            resolved = _role_asset(name)
            if resolved is not None:
                text += resolved.read_text()
    return text


def test_every_image_consuming_ops_task_is_gated_on_the_digest():
    selected, rest = [], []
    for task, gates in iter_tasks(load_tasks(OPS)):
        (selected if "ops_image" in _consumed_text(task) else rest).append((task, gates))
    assert selected, "no image-consuming ops task selected — the selection rule stopped matching"
    print(f"image-consuming ops tasks: {len(selected)} of {len(selected) + len(rest)} — {[t['name'] for t, _ in selected]}")

    def self_gated(task: dict) -> bool:
        return any(OPS_DIGEST_GATE in str(c) for c in when_conditions(task))

    # Two degeneracies the loop below would survive, each excluded by the shape it would take: were
    # the `when:` dumped too, every self-gated task would select itself and none would be left here,
    assert [t["name"] for t, _ in rest if self_gated(t)], (
        "every task naming the digest gate in its own `when:` is selected — the selection is reading the gate back to itself"
    )
    # and were the body read alone, no task consuming the image only through a template would appear.
    # The operand is that template-derived set itself: a body-consuming task added inside a digest-gated
    # block would hold a "selected and block-gated only" operand non-empty while templates went unread.
    assert [t["name"] for t, _ in selected if "ops_image" not in _body_text(t)], (
        "no selected task consumes the image only through a rendered template — template text is no longer reaching the selection"
    )
    for task, gates in selected:
        assert any(OPS_DIGEST_GATE in g for g in gates), f"{task['name']!r} consumes an image reference ungated: {list(gates)}"


# --- A6: the echo's negated clause and the assert's first disjunct must stay the same expression;
# both are extracted from the committed YAML, because retyping either here would only move the drift.
OPS_PINS_ECHO = "pins override accepted — the reason, on the record"


def test_the_pins_echo_negates_the_asserts_own_first_disjunct():
    tasks = load_tasks(OPS)
    disjunct = _first_balanced_group(" ".join(assert_that(find_task(tasks, OPS_PINS))))
    echo = " ".join(when_conditions(find_task(tasks, OPS_PINS_ECHO)))
    marker = "and not "
    assert echo.count(marker) == 1, f"the echo's negation is no longer unambiguous: {echo!r}"
    negated = _first_balanced_group(echo, echo.index(marker) + len(marker))

    # a vacuous "" == "" pass is the failure mode of extraction, so pin what the disjunct must contain
    assert "regex_search" in disjunct and "ops_fleet_pins_text" in disjunct, (
        f"extraction missed the recorded-digest test: {disjunct!r}"
    )
    assert " ".join(negated.split()) == " ".join(disjunct.split()), (
        f"the echo records an override on other cases:\n echo:   {negated}\n assert: {disjunct}"
    )


# --- A7: the resolver above reads a `src:` naming a broken link as an ABSENT asset, and that stands —
# ansible resolves it to nothing either, so such a task fails at deploy time on ansible's authority. Here
# a broken link is refused by PRESENCE, needing no rule for how a `src:` is spelled; the walk spans the
# whole role because ansible searches `tasks/` and the role root too, and refuses what it cannot descend.
def test_no_ops_role_asset_is_a_broken_link():
    """Every entry under the ops role that exists as a name resolves to an existing target."""
    walked = sorted(OPS_ROLE.rglob("*"))
    under = {sub: [p for p in walked if (OPS_ROLE / sub) in p.parents] for sub in OPS_ASSET_DIRS}
    print(f"ops role entries walked: {len(walked)} — " + ", ".join(f"{sub}/: {len(e)}" for sub, e in under.items()))
    assert walked, f"{OPS_ROLE.name}/ walked empty, so this selection read no entry of the role"
    for sub, entries in under.items():
        assert entries, f"{OPS_ROLE.name}/{sub}/ walked empty, so this selection read no asset of it"
    # `rglob` does not descend a symlinked directory, and turning that on walks the kernel's 40 symlink
    # hops into whatever the link reaches — unbounded once that is outside the role; so the shape is
    # refused rather than traversed, and the claim above stays true.
    undescended = [f"{p.relative_to(OPS_ROLE)} -> {p.readlink()}" for p in walked if p.is_symlink() and p.is_dir()]
    assert not undescended, (
        f"{OPS_ROLE.name}/ carries a linked directory this walk does not descend, so a broken asset "
        f"behind it would be unseen: {undescended}"
    )
    broken = [f"{p.relative_to(OPS_ROLE)} -> {p.readlink()}" for p in walked if os.path.lexists(p) and not os.path.exists(p)]
    assert not broken, f"{OPS_ROLE.name}/ carries a name whose target does not exist: {broken}"


def _ops_role_copy(tmp_path: Path) -> Path:
    # the walk above reads OPS_ROLE at call time, so a copy plus a rebound global runs its real assertions
    role = tmp_path / OPS_ROLE.name
    shutil.copytree(OPS_ROLE, role, symlinks=True)
    return role


def _plant_dangling_twin(role: Path) -> None:
    (role / "files" / "zz_twin.j2").write_text("real\n")
    (role / "templates" / "zz_twin.j2").symlink_to("nowhere")


def _plant_dangling_alone(role: Path) -> None:
    (role / "templates" / "zz_absent.j2").symlink_to("nowhere")


def _plant_dangling_behind_a_linked_dir(role: Path) -> None:
    outside = role.parent / "zz_outside"
    outside.mkdir(exist_ok=True)
    (outside / "zz_behind.j2").symlink_to("nowhere")
    (role / "templates" / "zz_link").symlink_to(outside)


# --- A7b: `_role_asset` sees only what ansible RESOLVES, so a dangling link reaches it as the real
# twin alone or as nothing at all, and it refuses neither. The refusal is the walk above, by presence.
# That division of labour is what lets absence stay silent up there, so it is constructed here rather
# than argued: each shape the resolver cannot refuse must red the walk, on the walk's own assertion.
@pytest.mark.parametrize(
    ("what", "plant", "name", "resolver_reads"),
    [
        ("a dangling twin beside a real asset", _plant_dangling_twin, "zz_twin.j2", "files/zz_twin.j2"),
        ("a dangling link alone", _plant_dangling_alone, "zz_absent.j2", None),
    ],
)
def test_the_presence_walk_refuses_what_the_resolver_cannot(tmp_path, monkeypatch, what, plant, name, resolver_reads):
    """Each shape reds the broken-link assertion of the walk above, with the resolver's own reading of
    the same name pinned beside it — the real twin, or nothing — since the division is the claim."""
    role = _ops_role_copy(tmp_path)
    plant(role)
    monkeypatch.setitem(globals(), "OPS_ROLE", role)
    read = _role_asset(name)
    assert (str(read.relative_to(role)) if read else None) == resolver_reads, (
        f"{name!r} reads as {read!r}: the resolver's reading is what leaves this case to the walk"
    )
    with pytest.raises(AssertionError, match=r"carries a name whose target does not exist"):
        test_no_ops_role_asset_is_a_broken_link()


def test_the_presence_walk_refuses_a_directory_it_cannot_descend(tmp_path, monkeypatch):
    """A dangling asset behind a symlinked directory is invisible to the walk, so the link is refused."""
    role = _ops_role_copy(tmp_path)
    _plant_dangling_behind_a_linked_dir(role)
    monkeypatch.setitem(globals(), "OPS_ROLE", role)
    with pytest.raises(AssertionError, match=r"carries a linked directory this walk does not descend"):
        test_no_ops_role_asset_is_a_broken_link()


def test_the_copied_role_alone_reds_nothing(tmp_path, monkeypatch):
    """The true positive beside the two above: the copy passes until one of them plants something."""
    monkeypatch.setitem(globals(), "OPS_ROLE", _ops_role_copy(tmp_path))
    test_no_ops_role_asset_is_a_broken_link()
