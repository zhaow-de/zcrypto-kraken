"""Spec 00082: a converge guard's condition is evaluated through Ansible's own templar, fed constructed probe outcomes -- never a re-implementation of the logic.

The engine role's gates and the cache proxy's stay here. The files its tests read through `tests/ansible_tasks.py`:
`infra/ansible/roles/engine/tasks/main.yml` and `infra/ansible/roles/capture/tasks/main.yml`; each is named here
so `infra/scripts/consumers.sh --direct` maps it to this file."""

import json
import re
import shlex
from itertools import chain

import pytest
from ansible.parsing.dataloader import DataLoader
from ansible.template import Templar

from tests.ansible_tasks import (
    ANSIBLE,
    BOUNDARY,
    CAPTURE,
    ENGINE,
    REPO,
    _first_balanced_group,
    _render,
    assert_that,
    find_task,
    load_tasks,
    task_index,
    truthy,
    when_conditions,
)


def test_engine_digest_preflight():
    task = find_task(load_tasks(ENGINE), "preflight — refuse a digest the host has not pulled")
    assert not truthy(assert_that(task), {"engine_digest_probe": {"rc": 1}})
    assert truthy(assert_that(task), {"engine_digest_probe": {"rc": 0}})


# The empty-digest fail-fast must be reached FIRST in both roles: `*_image_digest` defaults to "",
# so a forgotten `-e` would otherwise be caught by the residency preflight, whose message names a
# `docker pull` of a ref ending in a bare `@` instead of pointing at the digest's source. Fail-closed
# either way; this pins WHICH message the operator gets, on both sides of the mirror.
def test_engine_empty_digest_failfast_precedes_residency_preflight():
    tasks = load_tasks(ENGINE)
    failfast = task_index(tasks, "fail fast if the pinned engine image digest was not supplied")
    assert failfast < task_index(tasks, "preflight — refuse a digest the host has not pulled")


def test_capture_empty_digest_failfast_precedes_residency_preflight():
    tasks = load_tasks(CAPTURE)
    failfast = task_index(tasks, "fail fast if the pinned image digest was not supplied")
    assert failfast < task_index(tasks, "preflight — refuse a digest the host has not pulled")


def test_engine_secrets_preflight():
    task = find_task(load_tasks(ENGINE), "preflight — refuse to restart the engine without its logship secrets")
    assert not truthy(assert_that(task), {"engine_logship_secrets_stat": {"stat": {"exists": False}}})
    assert truthy(assert_that(task), {"engine_logship_secrets_stat": {"stat": {"exists": True}}})


ENGINE_PINS = "pins recording — refuse to replace a digest fleet-pins.md does not record"
ENGINE_PINS_BASE = {
    "engine_running_digest_probe": {"rc": 0, "stdout": "ghcr.io/zhaow-de/zcrypto-capture@sha256:" + "e" * 64},
}
ENGINE_PINS_WITH = "| engine | zcrypto | `" + "e" * 12 + "` |"
ENGINE_PINS_WITHOUT = "| engine | zcrypto | `" + "f" * 12 + "` |"
ENGINE_PINS_REASON = "rollback in progress, pins recorded immediately after"


def test_engine_pins_recording_semantics():
    task = find_task(load_tasks(ENGINE), ENGINE_PINS)
    variables = {**ENGINE_PINS_BASE, "engine_fleet_pins_text": ENGINE_PINS_WITH, "pins_override": ""}
    assert truthy(assert_that(task), variables)
    variables["engine_fleet_pins_text"] = ENGINE_PINS_WITHOUT
    assert not truthy(assert_that(task), variables)


@pytest.mark.parametrize(
    ("override", "expected"),
    [("", False), ("short", False), ("true", False), (ENGINE_PINS_REASON, True)],
)
def test_engine_pins_override_semantics(override, expected):
    task = find_task(load_tasks(ENGINE), ENGINE_PINS)
    variables = {**ENGINE_PINS_BASE, "engine_fleet_pins_text": ENGINE_PINS_WITHOUT, "pins_override": override}
    assert truthy(assert_that(task), variables) is expected


@pytest.mark.parametrize(
    ("pins_text", "override", "expected"),
    [
        (ENGINE_PINS_WITHOUT, ENGINE_PINS_REASON, True),  # override accepted over an unrecorded pin -> echo the why
        (ENGINE_PINS_WITHOUT, "", False),  # no override -> the assert refused; there is no why to echo
        (ENGINE_PINS_WITH, ENGINE_PINS_REASON, False),  # the pin IS recorded -> nothing was overridden
    ],
)
def test_engine_pins_override_echo_fires_only_on_an_accepted_override(pins_text, override, expected):
    task = find_task(load_tasks(ENGINE), "pins override accepted — the reason, on the record")
    variables = {**ENGINE_PINS_BASE, "engine_fleet_pins_text": pins_text, "pins_override": override}
    assert truthy(when_conditions(task), variables) is expected


# --- engine preflight and provenance (spec 00124)
PREFLIGHT_BLOCK = "engine preflight — run the candidate image's own preflight on this host"
PREFLIGHT_RENDER = "engine preflight — render the candidate configuration beside the live one"
PREFLIGHT_RUN = "engine preflight — run the candidate image's preflight, offline and read-only"
PREFLIGHT_ASSERT = "engine preflight — refuse an engine re-pin the candidate image has not passed on this host"
PREFLIGHT_ECHO = "engine preflight override — print the reason where it bypassed a refusal"
PREFLIGHT_REMOVE = "engine preflight — remove the candidate configuration"
PREFLIGHT_RECORD = "engine preflight — this run's preflight, for the deploy-log row"
PROVENANCE_LABEL = "engine provenance — read the candidate image's revision label"
PROVENANCE_MERGES = "engine provenance — list the first-parent merges of the controller's develop and main"
PROVENANCE_ASSERT = "engine provenance — refuse an image whose revision is not a merge on develop or main"
PREFLIGHT_CANDIDATE = "/opt/zcrypto-engine/zcrypto.toml.candidate"

PREFLIGHT_DIGEST = "sha256:" + "ab" * 32
PREFLIGHT_VARS = {
    "engine_image": "ghcr.io/x/y",
    "engine_image_digest": PREFLIGHT_DIGEST,
    "engine_uid": 999,
    "engine_gid": 998,
    "engine_state_dir": "/var/lib/zcrypto-engine",
}
D3_COMMAND = (
    "docker run --rm --network none --user {{ engine_uid }}:{{ engine_gid }} --memory 512m"
    " -v {{ engine_state_dir }}:{{ engine_state_dir }}:ro -v /opt/zcrypto-engine/zcrypto.toml.candidate:/app/zcrypto.toml:ro"
    " --entrypoint zcrypto {{ engine_image }}@{{ engine_image_digest }} engine preflight --state-dir {{ engine_state_dir }}"
)
MERGES = ["a1" * 20, "b2" * 20]
MEMBER, NON_MEMBER = MERGES[1], "c3" * 20
MERGES_READ = {"rc": 0, "stdout": "\n".join(MERGES), "stdout_lines": MERGES, "stderr": ""}
PREFLIGHT_REASON = "hotfix!!!"  # nine characters, one past the grammar's bound
BYPASS = """-e '{"engine_preflight_override": """
NO_PREFLIGHT = "carries no preflight"
NOT_RUN = "could not be run"


def _flat_text(text: str) -> str:
    return " ".join(text.split())


def _argv(task: dict) -> list[str]:
    module = task["ansible.builtin.command"]
    return shlex.split(_render(module["cmd"] if isinstance(module, dict) else module, PREFLIGHT_VARS))


def _preflight_run(rc: int, stdout: str = "", stderr: str = "") -> dict:
    return {"rc": rc, "stdout": stdout, "stdout_lines": stdout.splitlines(), "stderr": stderr}


def _disjunct(task: dict) -> str:
    return _flat_text(_first_balanced_group(" ".join(assert_that(task))))


def _every_task(tasks: list[dict]):
    for task in tasks:
        yield task
        for key in ("block", "rescue", "always"):
            yield from _every_task(task.get(key, []))


def test_engine_preflight_runs_the_candidate_image_isolated():
    run = find_task(load_tasks(ENGINE), PREFLIGHT_RUN)
    assert _argv(run) == shlex.split(_render(D3_COMMAND, PREFLIGHT_VARS))
    assert (run["check_mode"], run["failed_when"], run["changed_when"]) == (False, False, False), run
    assert run["register"] == "engine_preflight_run"


def test_engine_preflight_runs_on_every_converge():
    block = find_task(load_tasks(ENGINE), PREFLIGHT_BLOCK)
    assert "block" in block and "when" not in block, block


def test_engine_preflight_sits_after_the_account_the_store_and_the_project_dir():
    tasks = load_tasks(ENGINE)
    block, record = task_index(tasks, PREFLIGHT_BLOCK), task_index(tasks, PREFLIGHT_RECORD)
    assert record == block + 1, (block, record)
    for before in (
        "derive the zcrypto-engine uid/gid for the container's user mapping",
        "assert the delivered store is readable and non-empty",
        "ensure the compose project directory exists",
    ):
        assert task_index(tasks, before) < block, before
    assert record < task_index(
        tasks, "render the cache proxy config beside its live copy (0600 root-only; never logged, never diffed)"
    )
    assert [t["name"] for t in tasks[block]["block"]] == [
        PREFLIGHT_RENDER,
        PREFLIGHT_RUN,
        PROVENANCE_LABEL,
        PROVENANCE_MERGES,
        PREFLIGHT_ASSERT,
        PROVENANCE_ASSERT,
        PREFLIGHT_ECHO,
    ]


def test_engine_preflight_renders_the_candidate_without_a_handler():
    render = find_task(load_tasks(ENGINE), PREFLIGHT_RENDER)
    assert render["ansible.builtin.template"] == {
        "src": "zcrypto.toml.j2",
        "dest": PREFLIGHT_CANDIDATE,
        "owner": "root",
        "group": "root",
        "mode": "0644",
    }
    assert render.get("diff") is False and render.get("check_mode") is False and "notify" not in render, render


def test_engine_preflight_candidate_is_removed_on_every_path():
    block = find_task(load_tasks(ENGINE), PREFLIGHT_BLOCK)
    assert block.get("always") == [
        {
            "name": PREFLIGHT_REMOVE,
            "ansible.builtin.file": {"path": PREFLIGHT_CANDIDATE, "state": "absent"},
            "check_mode": False,
            "changed_when": False,
        }
    ], block.get("always")
    assert not {"rescue", "ignore_errors", "no_log"} & block.keys(), sorted(block)


def _bare(task: dict, module: str) -> None:
    assert not {"ignore_errors", "failed_when", "when", "no_log"} & task.keys(), sorted(task)
    assert not {"success_msg", "quiet"} & task[module].keys(), sorted(task[module])


@pytest.mark.parametrize(
    ("run", "override", "passes"),
    [
        (_preflight_run(0, '{"ok": true}'), None, True),
        (_preflight_run(1, '{"ok": false}'), None, False),
        (_preflight_run(2, "", "Error: No such command 'preflight'."), None, False),
        (_preflight_run(125, "", "docker: Error response from daemon"), None, False),
        ({}, None, False),
        ({"skipped": True}, None, False),
        (_preflight_run(1, '{"ok": false}'), PREFLIGHT_REASON, True),
        (_preflight_run(1, '{"ok": false}'), "hotfix!!", False),
        (_preflight_run(1, '{"ok": false}'), "true", False),
    ],
)
def test_engine_preflight_refuses_every_rc_but_0_and_admits_a_reason(run, override, passes):
    task = find_task(load_tasks(ENGINE), PREFLIGHT_ASSERT)
    _bare(task, "ansible.builtin.assert")
    variables = {"engine_preflight_run": run, **({} if override is None else {"engine_preflight_override": override})}
    assert truthy(assert_that(task), variables) is passes


CRASH_LOG = (
    "2026-10-08T07:00:01Z ERROR main unhandled exception -- aborting\n"
    "Traceback (most recent call last):\n"
    '  File "/app/cli/engine/preflight.py", line 90, in run_preflight\n'
    "RuntimeError: boom"
)
IMPORT_TRACEBACK = (
    "Traceback (most recent call last):\n"
    '  File "/app/.venv/bin/zcrypto", line 4, in <module>\n'
    "ModuleNotFoundError: No module named 'cli'"
)


@pytest.mark.parametrize(
    ("run", "says", "quotes", "never"),
    [
        (_preflight_run(1, 'INFO engine preflight starting\n{"ok": false}'), [], ['{"ok": false}'], ["engine preflight starting"]),
        (_preflight_run(1, "", IMPORT_TRACEBACK), ["(no output)"], [IMPORT_TRACEBACK], []),
        (_preflight_run(1, CRASH_LOG, ""), [], ["RuntimeError: boom"], ["unhandled exception"]),
        (_preflight_run(2, "", "Error: No such command 'preflight'."), [NO_PREFLIGHT], [], [NOT_RUN]),
        (_preflight_run(2, "", "Error: No such option: --state-dir"), [NOT_RUN], ["No such option: --state-dir"], [NO_PREFLIGHT]),
        (
            _preflight_run(125, "", "docker: invalid reference format."),
            [NOT_RUN],
            ["docker: invalid reference format."],
            [NO_PREFLIGHT],
        ),
    ],
)
def test_engine_preflight_fail_msg_names_what_the_run_said(run, says, quotes, never):
    task = find_task(load_tasks(ENGINE), PREFLIGHT_ASSERT)
    text = _flat_text(_render(task["ansible.builtin.assert"]["fail_msg"], {**PREFLIGHT_VARS, "engine_preflight_run": run}))
    for phrase in [*says, *quotes, BYPASS]:
        assert _flat_text(phrase) in text, (phrase, text)
    for phrase in never:
        assert phrase not in text, (phrase, text)


def test_engine_provenance_reads_one_label_field_and_lists_the_merges_on_the_controller():
    tasks = load_tasks(ENGINE)
    label = find_task(tasks, PROVENANCE_LABEL)
    assert """'{{ "{{" }}index .Config.Labels "org.opencontainers.image.revision"{{ "}}" }}'""" in label["ansible.builtin.command"]
    assert _argv(label) == [
        "docker",
        "image",
        "inspect",
        "--format",
        '{{index .Config.Labels "org.opencontainers.image.revision"}}',
        f"ghcr.io/x/y@{PREFLIGHT_DIGEST}",
    ]
    assert (label["register"], label["check_mode"], label["failed_when"], label["changed_when"]) == (
        "engine_preflight_label",
        False,
        False,
        False,
    )
    merges = find_task(tasks, PROVENANCE_MERGES)
    assert _argv(merges) == ["git", "rev-list", "--first-parent", "origin/develop", "origin/main"]
    assert merges["ansible.builtin.command"]["chdir"] == "{{ playbook_dir }}"
    assert (merges["delegate_to"], merges["become"], merges["run_once"]) == ("localhost", False, True), merges
    assert (merges["check_mode"], merges["failed_when"], merges["changed_when"]) == (False, False, False), merges
    assert merges["register"] == "engine_preflight_merges"


@pytest.mark.parametrize(
    ("label", "merges", "override", "passes"),
    [
        ({"rc": 0, "stdout": MEMBER}, MERGES_READ, None, True),
        ({"rc": 0, "stdout": MEMBER + "\n"}, MERGES_READ, None, True),
        ({"rc": 0, "stdout": ""}, MERGES_READ, None, False),
        ({"rc": 1, "stderr": "Error: No such image"}, MERGES_READ, None, False),
        ({"rc": 0, "stdout": "origin/develop"}, MERGES_READ, None, False),
        ({"rc": 0, "stdout": NON_MEMBER}, MERGES_READ, None, False),
        ({"rc": 0, "stdout": MEMBER}, {"rc": 128, "stderr": "fatal: not a git repository"}, None, False),
        ({"rc": 0, "stdout": NON_MEMBER}, MERGES_READ, PREFLIGHT_REASON, True),
        ({"rc": 0, "stdout": NON_MEMBER}, MERGES_READ, "hotfix!!", False),
        ({"rc": 0, "stdout": NON_MEMBER}, MERGES_READ, "true", False),
    ],
)
def test_engine_provenance_admits_only_a_first_parent_merge(label, merges, override, passes):
    task = find_task(load_tasks(ENGINE), PROVENANCE_ASSERT)
    _bare(task, "ansible.builtin.assert")
    variables = {
        "engine_preflight_label": label,
        "engine_preflight_merges": merges,
        **({} if override is None else {"engine_preflight_override": override}),
    }
    assert truthy(assert_that(task), variables) is passes


@pytest.mark.parametrize(
    ("label", "merges", "quotes"),
    [
        (NON_MEMBER, MERGES_READ, [NON_MEMBER, "git fetch origin"]),
        (
            MEMBER,
            {"rc": 128, "stdout": "", "stdout_lines": [], "stderr": "fatal: bad revision 'origin/main'"},
            ["128", "fatal: bad revision 'origin/main'", "git fetch origin"],
        ),
    ],
)
def test_engine_provenance_fail_msg_names_the_label_and_the_fetch(label, merges, quotes):
    task = find_task(load_tasks(ENGINE), PROVENANCE_ASSERT)
    variables = {**PREFLIGHT_VARS, "engine_preflight_label": {"rc": 0, "stdout": label}, "engine_preflight_merges": merges}
    text = _flat_text(_render(task["ansible.builtin.assert"]["fail_msg"], variables))
    for phrase in [*quotes, BYPASS]:
        assert phrase in text, (phrase, text)


@pytest.mark.parametrize(
    ("rc", "last_line", "label", "override", "msg"),
    [
        (
            1,
            '{"ok": false}',
            MEMBER,
            PREFLIGHT_REASON,
            f'engine preflight override accepted: hotfix for the boundary — preflight rc 1: {{"ok": false}}; revision {MEMBER}, first-parent merge: True',
        ),
        (
            0,
            '{"ok": true}',
            NON_MEMBER,
            PREFLIGHT_REASON,
            f'engine preflight override accepted: hotfix for the boundary — preflight rc 0: {{"ok": true}}; revision {NON_MEMBER}, first-parent merge: False',
        ),
        (
            1,
            None,
            MEMBER,
            PREFLIGHT_REASON,
            f"engine preflight override accepted: hotfix for the boundary — preflight rc 1: (no output); revision {MEMBER}, first-parent merge: True",
        ),
        (0, '{"ok": true}', MEMBER, PREFLIGHT_REASON, None),
        (1, '{"ok": false}', MEMBER, "true", None),
        (1, '{"ok": false}', MEMBER, "hotfix!!", None),
    ],
)
def test_engine_preflight_override_echo_fires_only_on_an_accepted_override(rc, last_line, label, override, msg):
    tasks = load_tasks(ENGINE)
    echo = find_task(tasks, PREFLIGHT_ECHO)
    assert "verbosity" not in echo["ansible.builtin.debug"] and "no_log" not in echo, echo
    when = _flat_text(" ".join(when_conditions(echo)))
    for name in (PREFLIGHT_ASSERT, PROVENANCE_ASSERT):
        disjunct = _disjunct(find_task(tasks, name))
        assert f"not {disjunct}" in when, (name, disjunct, when)
    variables = {
        "engine_preflight_run": _preflight_run(rc, "" if last_line is None else f"INFO engine preflight\n{last_line}"),
        "engine_preflight_label": {"rc": 0, "stdout": label + "\n"},
        "engine_preflight_merges": MERGES_READ,
        "engine_preflight_override": override,
    }
    assert truthy(when_conditions(echo), variables) is (msg is not None)
    if msg is not None:
        rendered = _render(
            echo["ansible.builtin.debug"]["msg"], {**variables, "engine_preflight_override": "hotfix for the boundary"}
        )
        assert _flat_text(rendered) == msg


@pytest.mark.parametrize(
    ("window", "run", "label", "override", "preflight"),
    [
        (
            {"at": BOUNDARY + 1900, "floor": BOUNDARY + 1800, "arm": "fixed", "override": False},
            _preflight_run(0, 'INFO engine preflight\n{"ok": true}'),
            MEMBER + "\n",
            None,
            {
                "engaged": True,
                "digest": PREFLIGHT_DIGEST,
                "rc": 0,
                "revision": MEMBER,
                "first_parent": True,
                "line": '{"ok": true}',
            },
        ),
        (
            {"at": BOUNDARY + 500, "floor": BOUNDARY + 408, "arm": "journal", "override": False},
            {"rc": 2, "stdout": "", "stdout_lines": [], "stderr": "Error: No such command 'preflight'."},
            MEMBER + "\n",
            PREFLIGHT_REASON,
            {"engaged": True, "digest": PREFLIGHT_DIGEST, "rc": 2, "revision": MEMBER, "first_parent": True, "line": None},
        ),
        (
            None,
            _preflight_run(0, '{"ok": true}'),
            MEMBER + "\n",
            None,
            {
                "engaged": True,
                "digest": PREFLIGHT_DIGEST,
                "rc": 0,
                "revision": MEMBER,
                "first_parent": True,
                "line": '{"ok": true}',
            },
        ),
        (
            {"at": BOUNDARY + 1900, "floor": BOUNDARY + 1800, "arm": "fixed", "override": False},
            _preflight_run(0, '{"ok": true}'),
            "",
            PREFLIGHT_REASON,
            {"engaged": True, "digest": PREFLIGHT_DIGEST, "rc": 0, "revision": None, "first_parent": False, "line": '{"ok": true}'},
        ),
    ],
)
def test_engine_preflight_record_carries_the_six_keys(tmp_path, window, run, label, override, preflight):
    tasks = load_tasks(ENGINE)
    task = find_task(tasks, PREFLIGHT_RECORD)
    copy = task["ansible.builtin.copy"]
    assert (copy["dest"], copy["mode"]) == ("{{ zcrypto_window_record }}", "0600"), copy
    assert (task["delegate_to"], task["become"], task["run_once"]) == ("localhost", False, True), task
    for gate, writes in [
        ({"ansible_check_mode": False, "zcrypto_window_record": "/tmp/zcrypto-window.abc123"}, True),
        ({"ansible_check_mode": True, "zcrypto_window_record": "/tmp/zcrypto-window.abc123"}, False),
        ({"ansible_check_mode": False}, False),
        ({"ansible_check_mode": False, "zcrypto_window_record": ""}, False),
    ]:
        assert truthy(when_conditions(task), gate) is writes, gate
    assert f"'first_parent': {_disjunct(find_task(tasks, PROVENANCE_ASSERT))}" in _flat_text(copy["content"])

    record = tmp_path / "zcrypto-window.abc123"
    record.write_text("" if window is None else json.dumps(window))
    variables = {
        **PREFLIGHT_VARS,
        "zcrypto_window_record": str(record),
        "engine_preflight_run": run,
        "engine_preflight_label": {"rc": 0, "stdout": label},
        "engine_preflight_merges": MERGES_READ,
        **({} if override is None else {"engine_preflight_override": override}),
    }
    written = json.loads(_render(copy["content"], variables))
    assert written == {**(window or {}), "preflight": preflight}
    # `==` holds for 1 == True and 0 == False.
    assert written["preflight"]["engaged"] is True and written["preflight"]["first_parent"] is preflight["first_parent"]
    assert type(written["preflight"]["rc"]) is int


def test_engine_canary_parity_is_gone():
    names = [str(task.get("name", "")) for task in _every_task(load_tasks(ENGINE))]
    assert not [name for name in names if "canary parity" in name], names
    readers = [
        path.relative_to(REPO).as_posix()
        for path in sorted(chain(ANSIBLE.rglob("*.yml"), ANSIBLE.rglob("*.yaml")))
        if "vault" not in path.relative_to(REPO).as_posix()
        and re.search(r"engine_secondary_digest_probe|engine_running_parity_probe", path.read_text())
    ]
    assert readers == [], readers


# --- the cache proxy's guards.
PROXY_PINS_BASE = {"engine_cache_proxy_running_probe": {"stdout": "haproxy@sha256:" + "a" * 64}}
PROXY_PINS_WITH = "| cache-proxy | zcrypto | `" + "a" * 12 + "` | 2026-10-02 | first pin |"
PROXY_PINS_WITHOUT = "| cache-proxy | zcrypto | `" + "b" * 12 + "` | 2026-10-02 | first pin |"


def test_the_cache_proxy_digest_is_refused_empty_and_refused_unpulled():
    empty = find_task(load_tasks(ENGINE), "fail fast if the pinned cache proxy image digest was not supplied")
    assert not truthy(assert_that(empty), {"engine_cache_proxy_image_digest": ""})
    assert truthy(assert_that(empty), {"engine_cache_proxy_image_digest": "sha256:" + "c" * 64})
    unpulled = find_task(load_tasks(ENGINE), "preflight — refuse a cache proxy digest the host has not pulled")
    assert not truthy(assert_that(unpulled), {"engine_cache_proxy_digest_probe": {"rc": 1}})
    assert truthy(assert_that(unpulled), {"engine_cache_proxy_digest_probe": {"rc": 0}})


@pytest.mark.parametrize(
    ("pins_text", "override", "expected"),
    [
        (PROXY_PINS_WITH, "", True),
        (PROXY_PINS_WITHOUT, "", False),
        (PROXY_PINS_WITHOUT, "true", False),
        (PROXY_PINS_WITHOUT, "emergency: pins file unreachable, recorded after", True),
    ],
)
def test_cache_proxy_pins_recording_semantics(pins_text, override, expected):
    task = find_task(load_tasks(ENGINE), "cache proxy pins recording — refuse to replace a digest fleet-pins.md does not record")
    variables = {**PROXY_PINS_BASE, "engine_cache_proxy_pins_text": pins_text, "pins_override": override}
    assert truthy(assert_that(task), variables) is expected
    assert "engine_cache_proxy_running_probe.rc == 0" in task["when"]


@pytest.mark.parametrize(
    ("engine_password", "requirepass", "expected"),
    [
        ("Engine12345", "Sentinel12345", True),
        ("Eng1", "Sentinel12345", False),  # under the floor
        ("Engine12345", "Sentinel 12345", False),  # a space splits the AUTH command
        ("Engine12345", 'Sentinel"12345', False),  # a quote ends the check line
    ],
)
def test_the_engine_host_refuses_a_cache_password_below_the_floor_or_outside_letters_and_digits(
    engine_password, requirepass, expected
):
    task = find_task(
        load_tasks(ENGINE), "refuse a cache password shorter than five characters or outside letters and digits (the engine's two)"
    )
    variables = {"cache_engine_password": engine_password, "cache_sentinel_requirepass": requirepass}
    assert truthy(assert_that(task), variables) is expected


PROXY_PINS_ECHO = "cache proxy pins override accepted — the reason, on the record"
PROXY_PINS_ASSERT = "cache proxy pins recording — refuse to replace a digest fleet-pins.md does not record"


@pytest.mark.parametrize(
    ("pins_text", "override", "expected"),
    [
        (PROXY_PINS_WITHOUT, ENGINE_PINS_REASON, True),
        (PROXY_PINS_WITHOUT, "", False),
        (PROXY_PINS_WITHOUT, "true", False),
        (PROXY_PINS_WITH, ENGINE_PINS_REASON, False),
    ],
)
def test_cache_proxy_pins_override_echo_fires_only_on_an_accepted_override(pins_text, override, expected):
    task = find_task(load_tasks(ENGINE), PROXY_PINS_ECHO)
    probe = {**PROXY_PINS_BASE["engine_cache_proxy_running_probe"], "rc": 0}
    variables = {"engine_cache_proxy_running_probe": probe, "engine_cache_proxy_pins_text": pins_text, "pins_override": override}
    assert truthy(when_conditions(task), variables) is expected


def test_the_cache_proxy_pins_echo_negates_the_asserts_own_first_disjunct():
    tasks = load_tasks(ENGINE)
    disjunct = _first_balanced_group(" ".join(assert_that(find_task(tasks, PROXY_PINS_ASSERT))))
    echo = " ".join(when_conditions(find_task(tasks, PROXY_PINS_ECHO)))
    marker = "and not "
    assert echo.count(marker) == 1, f"the echo's negation is no longer unambiguous: {echo!r}"
    negated = _first_balanced_group(echo, echo.index(marker) + len(marker))
    assert "regex_search" in disjunct and "engine_cache_proxy_pins_text" in disjunct, disjunct
    assert " ".join(negated.split()) == " ".join(disjunct.split()), (negated, disjunct)
    assert task_index(tasks, PROXY_PINS_ASSERT) + 1 == task_index(tasks, PROXY_PINS_ECHO)


def test_the_cache_proxy_config_is_validated_before_it_is_installed_and_never_logged():
    tasks = load_tasks(ENGINE)
    names = [
        "render the cache proxy config beside its live copy (0600 root-only; never logged, never diffed)",
        "validate the rendered cache proxy config, or remove it and stop",
        "install the validated cache proxy config (changed only where it differs from the live copy)",
        "remove the validated candidate",
    ]
    indexes = [task_index(tasks, name) for name in names]
    assert indexes == sorted(indexes) and indexes[-1] - indexes[0] == 3, indexes
    assert task_index(tasks, "ensure the compose project directory exists") < indexes[0]
    assert indexes[-1] < task_index(tasks, "render the engine secrets env file (0600 root-only; never logged, never diffed)")
    render, _, install, remove = (find_task(tasks, name) for name in names)
    validate = find_task(tasks, "validate the rendered cache proxy config with the pinned image's own haproxy -c")
    assert find_task(tasks, names[1])["block"] == [validate]
    assert render["ansible.builtin.template"]["dest"] == "/opt/zcrypto-engine/haproxy.cfg.next"
    assert render["ansible.builtin.template"]["mode"] == "0600" and render["no_log"] is True and render["diff"] is False
    assert "notify" not in render and render["check_mode"] is False
    command = " ".join(validate["ansible.builtin.command"].split())
    assert "haproxy.cfg.next:/usr/local/etc/haproxy/haproxy.cfg:ro" in command
    assert command.endswith("haproxy -c -f /usr/local/etc/haproxy/haproxy.cfg") and validate["no_log"] is True
    assert "{{ engine_cache_proxy_image }}@{{ engine_cache_proxy_image_digest }}" in command
    assert validate["check_mode"] is False and "when" not in validate and remove["check_mode"] is False
    copy = install["ansible.builtin.copy"]
    assert (copy["src"], copy["dest"], copy["remote_src"], copy["mode"]) == (
        "/opt/zcrypto-engine/haproxy.cfg.next",
        "/opt/zcrypto-engine/haproxy.cfg",
        True,
        "0600",
    )
    assert install["notify"] == "restart engine service" and install["no_log"] is True and install["diff"] is False
    assert "when" not in install and "check_mode" not in install
    assert remove["ansible.builtin.file"] == {"path": "/opt/zcrypto-engine/haproxy.cfg.next", "state": "absent"}


@pytest.mark.parametrize("live", [True, False], ids=["a-live-copy", "the-first-converge"])
def test_a_refused_cache_proxy_config_removes_its_candidate_and_stops_with_the_report_masked(live):
    from ansible.template import trust_as_template

    block = find_task(load_tasks(ENGINE), "validate the rendered cache proxy config, or remove it and stop")
    remove, stat, refuse = block["rescue"]
    assert remove["ansible.builtin.file"] == {"path": "/opt/zcrypto-engine/haproxy.cfg.next", "state": "absent"}
    assert remove["check_mode"] is False
    assert stat["ansible.builtin.stat"] == {"path": "/opt/zcrypto-engine/haproxy.cfg", "get_checksum": False}
    assert stat["register"] == "engine_cache_proxy_live_config" and stat["check_mode"] is False
    assert "no_log" not in refuse
    variables = {
        "cache_sentinel_requirepass": "Sentinel12345",
        "ansible_failed_result": {
            "stdout": "",
            "stderr": '[ALERT] config : parsing [haproxy.cfg:30] : tcp-check send "AUTH Sentinel12345\\r\\n" bad',
        },
        "engine_cache_proxy_live_config": {"stat": {"exists": live}},
        "inventory_hostname": "zcrypto",
        "engine_cache_proxy_image": "haproxy",
        "engine_cache_proxy_image_digest": "sha256:" + "c" * 64,
    }
    msg = str(Templar(loader=DataLoader(), variables=variables).template(trust_as_template(refuse["ansible.builtin.fail"]["msg"])))
    assert "Sentinel12345" not in msg and "AUTH <requirepass>" in msg and "haproxy.cfg:30" in msg, msg
    assert "validation failed" in msg and "refused the rendered" not in msg, msg
    assert "converge.sh's preview" in msg and "--check" in msg, msg
    assert "-v /opt/zcrypto-engine/haproxy.cfg:" not in msg, msg
    hand = (
        "sudo docker run --rm --user 0:0 --mount type=bind,src=/opt/zcrypto-engine/haproxy.cfg,"
        "dst=/usr/local/etc/haproxy/haproxy.cfg,readonly haproxy@sha256:"
        + "c" * 64
        + " haproxy -c -f /usr/local/etc/haproxy/haproxy.cfg"
    )
    assert (hand in msg) is live, msg
    assert ("the unit still reads the live /opt/zcrypto-engine/haproxy.cfg" in msg) is live, msg
    assert ("no live /opt/zcrypto-engine/haproxy.cfg exists yet" in msg) is not live, msg


_SECRET_FILE = re.compile(r"(secrets\.env|engine\.env|haproxy\.cfg)$")


def _stats(tasks: list[dict]):
    for task in tasks:
        for key in ("block", "rescue", "always"):
            yield from _stats(task.get(key, []))
        if "ansible.builtin.stat" in task:
            yield task["ansible.builtin.stat"]


def test_no_stat_over_a_file_that_carries_a_secret_registers_its_checksum():
    stats = [stat for path in sorted(ANSIBLE.glob("roles/*/tasks/*.yml")) for stat in _stats(load_tasks(path))]
    secret = [stat for stat in stats if _SECRET_FILE.search(str(stat["path"]))]
    assert {str(stat["path"]) for stat in secret} >= {
        "/opt/zcrypto-capture/logship-secrets.env",
        "/opt/zcrypto-engine/haproxy.cfg",
    }, secret
    assert [stat["path"] for stat in secret if stat.get("get_checksum", True) is not False] == []
