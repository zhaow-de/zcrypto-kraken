"""The NAS role's archive pull: the hash-scope guard, the env it renders and the pull container's entrypoint blocks --
the hc backup, the hot outbox and the ops recorder's vintages, each over the pinned ssh.

The files its tests read: `infra/ansible/roles/nas/tasks/main.yml`, `infra/ansible/roles/nas/templates/env.j2`,
`infra/nas/compose.yaml` and `infra/nas/pull-entrypoint.sh`; each is named here so
`infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import ast
import json
import os
import re
import subprocess
from collections.abc import Mapping
from pathlib import Path

import pytest
import yaml
from ansible.parsing.dataloader import DataLoader
from ansible.template import Templar

from tests.ansible_tasks import ANSIBLE, NAS, REPO, assert_that, find_task, load_tasks, truthy


# "" is refused as AMBIGUOUS, not as CLI-rejected: env.j2 renders it as an empty assignment and both
# compose and the entrypoint substitute `full` for it -- a committed empty value must say what it means.
@pytest.mark.parametrize("value, expected", [("full", True), ("incremental", True), ("bogus", False), ("", False)])
def test_nas_hash_scope_guard_refuses_what_the_cli_would(value, expected):
    task = find_task(load_tasks(NAS), "refuse an archive-pull hash scope the CLI would reject")
    assert all(truthy(c, {"nas_archive_pull_hash_scope": value}) for c in assert_that(task)) is expected


# --- A5: an empty hash scope renders a bare assignment, which both consumers read as `full`.
NAS_ENV_TEMPLATE = ANSIBLE / "roles" / "nas" / "templates" / "env.j2"
NAS_COMPOSE = REPO / "infra" / "nas" / "compose.yaml"
NAS_PULL_ENTRYPOINT = REPO / "infra" / "nas" / "pull-entrypoint.sh"
HASH_SCOPE_ENV = "ARCHIVE_PULL_HASH_SCOPE"
_HASH_SCOPE_EXPANSION = re.compile(r"\$\{" + HASH_SCOPE_ENV + r"[^}]*\}")


def _render_nas_env(hash_scope: str) -> str:
    from ansible.template import trust_as_template

    text = NAS_ENV_TEMPLATE.read_text()
    # A placeholder for every name the template reads as a BARE variable, not just the `nas_*` ones: a
    # new line naming anything else would otherwise raise undefined, a red that says nothing about the
    # claim below. A name that is CALLED is Jinja's own (`lookup`, `now`, `q`) — shadowing it with a
    # string is its own false red, so the lookahead leaves it to the environment.
    variables = {name: f"<{name}>" for name in set(re.findall(r"{{\s*(\w+)\b(?!\s*\()", text))}
    variables["nas_archive_pull_hash_scope"] = hash_scope
    return Templar(loader=DataLoader(), variables=variables).template(trust_as_template(text))


@pytest.mark.parametrize(("scope", "expected"), [("", f"{HASH_SCOPE_ENV}="), ("incremental", f"{HASH_SCOPE_ENV}=incremental")])
def test_nas_env_renders_an_empty_hash_scope_as_a_bare_assignment(scope, expected):
    """An empty value must render `NAME=`, not `NAME=""` — a quoted empty defeats the consumers' `:-` default."""
    rendered = [line for line in _render_nas_env(scope).splitlines() if line.startswith(HASH_SCOPE_ENV)]
    assert rendered == [expected]


@pytest.mark.parametrize(("value", "expected"), [("", "full"), ("incremental", "incremental")])
@pytest.mark.parametrize("path", [NAS_COMPOSE, NAS_PULL_ENTRYPOINT], ids=lambda p: p.name)
def test_both_hash_scope_consumers_substitute_full_for_an_empty_assignment(path, value, expected):
    """Evaluated, not spelled: `:-` substitutes on empty as well as unset, and `-` would not — bash is a proxy for
    Compose's own interpolation in compose.yaml, sound because the two agree on `:-` against `-`."""
    import os
    import subprocess

    expansions = sorted(set(_HASH_SCOPE_EXPANSION.findall(path.read_text())))
    assert expansions, f"{path.name} no longer expands {HASH_SCOPE_ENV}"
    for expansion in expansions:
        out = subprocess.run(
            ["bash", "-c", f'echo "{expansion}"'],
            capture_output=True,
            text=True,
            env={HASH_SCOPE_ENV: value, "PATH": os.environ["PATH"]},
        ).stdout.strip()
        assert out == expected, f"{path.name}'s {expansion} yields {out!r} for {value!r}, not {expected!r}"


# --- The dead-man node's backups.
HC_BACKUP_BLOCK = re.compile(r"^\tif [^\n]*\bHC_BACKUP_SOURCE\b[^\n]*; then\n.*?^\tfi\n", re.M | re.S)
HC_BACKUP_SOURCE = "zcrypto-data@zcrypto-hc.invalid:"
RSYNC_STUB = """#!/usr/bin/env python3
import json, os, sys

with open(os.environ["RSYNC_STUB_LOG"], "a") as log:
    print(json.dumps(sys.argv[1:]), file=log)
sys.exit(int(os.environ["RSYNC_STUB_RC"]))
"""


def _entrypoint_block(
    tmp_path: Path,
    block_re: re.Pattern[str],
    env: dict[str, str],
    rc: int = 0,
    *,
    extra_stubs: Mapping[str, str] | None = None,
) -> tuple[subprocess.CompletedProcess[str], list]:
    text = NAS_PULL_ENTRYPOINT.read_text()
    (block,) = block_re.findall(text)
    log_fn = text[text.index("log() {") : text.index("\n}", text.index("log() {")) + 2]
    stub = tmp_path / "bin" / "rsync"
    stub.parent.mkdir()
    for name, body in {"rsync": RSYNC_STUB, **(extra_stubs or {})}.items():
        (stub.parent / name).write_text(body)
        (stub.parent / name).chmod(0o755)
    calls = tmp_path / "rsync.log"
    env = {
        "PATH": f"{stub.parent}{os.pathsep}{os.environ['PATH']}",
        "RSYNC_STUB_LOG": str(calls),
        "RSYNC_STUB_RC": str(rc),
        "ARCHIVE_SSH_KNOWN_HOSTS": "/keys/known_hosts",
    } | env
    run = subprocess.run(["sh", "-c", f"set -eu\n{log_fn}\n{block}"], env=env, capture_output=True, text=True, check=False)
    return run, [json.loads(line) for line in calls.read_text().splitlines()] if calls.exists() else []


def _hc_backup_pull(tmp_path: Path, *, source: str | None, rc: int = 0) -> tuple[subprocess.CompletedProcess[str], list]:
    env = {"HC_BACKUP_DEST": "/hc-backups", "HC_BACKUP_SSH_KEY": "/keys/sync_hc_backup", "ARCHIVE_SSH_PORT": "10022"}
    return _entrypoint_block(tmp_path, HC_BACKUP_BLOCK, env | ({"HC_BACKUP_SOURCE": source} if source is not None else {}), rc)


def test_the_hc_backup_pull_copies_the_nodes_directory_over_the_pinned_ssh_and_deletes_nothing(tmp_path):
    run, calls = _hc_backup_pull(tmp_path, source=HC_BACKUP_SOURCE)
    assert (run.returncode, run.stderr) == (0, "")
    ((*options, transport, source, dest),) = calls
    assert (source, dest) == (HC_BACKUP_SOURCE, "/hc-backups")
    assert options == ["--archive", "--chmod=D0700,F0600", "-e"], options
    assert transport == (
        "ssh -i /keys/sync_hc_backup -p 10022 -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -o CheckHostIP=no"
        " -o AddressFamily=inet -o UserKnownHostsFile=/keys/known_hosts"
    )
    assert not [arg for arg in calls[0] if arg.startswith(("--delete", "--remove-source-files"))]


def test_a_failed_hc_backup_pull_logs_an_error_naming_its_source_and_the_loop_goes_on(tmp_path):
    run, calls = _hc_backup_pull(tmp_path, source=HC_BACKUP_SOURCE, rc=23)
    assert run.returncode == 0 and len(calls) == 1, run.stderr
    (line,) = run.stderr.splitlines()
    assert re.fullmatch(
        r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3} ERROR zcrypto\.pull-entrypoint \[pull-entrypoint\.sh\] - "
        + re.escape(f"hc backup pull failed (source={HC_BACKUP_SOURCE} dest=/hc-backups), continuing"),
        line,
    ), line


@pytest.mark.parametrize("source", [None, ""], ids=["unset", "empty, as compose passes it"])
def test_an_unset_hc_backup_source_skips_the_pull(tmp_path, source):
    run, calls = _hc_backup_pull(tmp_path, source=source)
    assert (run.returncode, run.stderr, calls) == (0, "", [])


def test_the_hc_backup_source_the_env_renders_reaches_the_pull_through_compose(tmp_path):
    rendered = [line for line in _render_nas_env("incremental").splitlines() if line.startswith("HC_BACKUP_SOURCE=")]
    assert rendered == ["HC_BACKUP_SOURCE=<nas_hc_backup_source>"], rendered
    value = rendered[0].partition("=")[2]
    passed = yaml.safe_load(NAS_COMPOSE.read_text())["services"]["archive-pull"]["environment"].get("HC_BACKUP_SOURCE", "")
    seen = subprocess.run(
        ["bash", "-c", f'echo "{passed}"'],
        capture_output=True,
        text=True,
        env={"HC_BACKUP_SOURCE": value, "PATH": os.environ["PATH"]},
    ).stdout.strip()
    assert seen == value, f"compose passes {passed!r}, which the container reads as {seen!r}"
    run, calls = _hc_backup_pull(tmp_path, source=seen)
    assert [call[-2] for call in calls] == [value], run.stderr


# --- The NAS pull's ssh transports connect over IPv4 only.
HOT_BLOCK = re.compile(r"^\tif [^\n]*\bHOT_SOURCE\b[^\n]*; then\n.*?^\tfi\n", re.M | re.S)
HOT_SOURCE = "zcrypto-data@zcrypto-ops.invalid:"
_IPV4_ONLY = re.compile(r"(?<!\S)-o AddressFamily=inet(?!\S)")
_SSH_COMMAND_WORD = re.compile(r"(?<![\w./-])ssh(?![\w-])")


def test_the_hot_pull_copies_the_outbox_over_the_pinned_ssh_and_overwrites_nothing(tmp_path):
    env = {"HOT_SOURCE": HOT_SOURCE, "HOT_DEST": "/archive/hot", "HOT_SSH_KEY": "/keys/sync_hot", "HOT_SSH_PORT": "22"}
    run, calls = _entrypoint_block(tmp_path, HOT_BLOCK, env)
    assert (run.returncode, run.stderr) == (0, "")
    ((*options, transport, source, dest),) = calls
    assert (source, dest) == (HOT_SOURCE, "/archive/hot")
    assert options == ["--archive", "--ignore-existing", "--chmod=D2775,F0664", "-e"], options
    assert transport == (
        "ssh -i /keys/sync_hot -p 22 -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -o CheckHostIP=no"
        " -o AddressFamily=inet -o UserKnownHostsFile=/keys/known_hosts"
    )


def _ssh_command_strings_under_cli() -> list[str]:
    sites = []
    for path in sorted((REPO / "cli").rglob("*.py")):
        tree = ast.parse(path.read_text())
        parents = {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and re.match(r"ssh(\s|$)", node.value):
                scope = node
                while scope in parents and not isinstance(scope, ast.FunctionDef | ast.AsyncFunctionDef):
                    scope = parents[scope]
                sites.append(f"{path.relative_to(REPO)}::{getattr(scope, 'name', '<module>')}")
    return sites


def test_every_ssh_transport_the_nas_pull_container_builds_connects_over_ipv4_only(monkeypatch, tmp_path):
    from cli.archive import command

    # A new ssh command string under cli/ is a transport the image can build: it fails here until this walk exercises it.
    assert _ssh_command_strings_under_cli() == ["cli/archive/command.py::_run_rsync"]
    monkeypatch.setenv("ARCHIVE_SSH_KEY", "/keys/k")
    seen = []
    monkeypatch.setattr(command.subprocess, "run", lambda argv, **_: seen.append(argv) or subprocess.CompletedProcess(argv, 0, ""))
    command._run_rsync("h:/src/", tmp_path)
    ((*_, flag, wrapper, _source, _dest),) = seen
    entrypoint = [
        line.strip()
        for line in NAS_PULL_ENTRYPOINT.read_text().splitlines()
        if _SSH_COMMAND_WORD.search(line) and not line.lstrip().startswith("#")
    ]
    keys = ("$HOT_SSH_KEY", "$HC_BACKUP_SSH_KEY", "$VINTAGES_SSH_KEY")
    # config-selector-ok: each key is searched for on the transport lines, which the comprehension above selected
    walked = [key for key in keys if any(key in line for line in entrypoint)]
    assert (flag, walked) == ("-e", ["$HOT_SSH_KEY", "$HC_BACKUP_SSH_KEY", "$VINTAGES_SSH_KEY"]), entrypoint
    assert [transport for transport in (wrapper, *entrypoint) if not _IPV4_ONLY.search(transport)] == []


# --- The ops recorder's vintages, pulled into custody and verified there.
VINTAGES_BLOCK = re.compile(r"^\tif [^\n]*\bVINTAGES_SOURCE\b[^\n]*; then\n.*?^\tfi\n", re.M | re.S)
VINTAGES_SOURCE = "zcrypto-data@zcrypto-ops.invalid:"
ZCRYPTO_STUB = """#!/usr/bin/env python3
import json, os, sys

with open(os.environ["ZCRYPTO_STUB_LOG"], "a") as log:
    print(json.dumps(sys.argv[1:]), file=log)
sys.exit(int(os.environ["ZCRYPTO_STUB_RC"]))
"""
VINTAGES_VERIFY = [
    "vintage",
    "verify",
    "--root",
    "/archive/vintages",
    "--custody",
    "--newest",
    "4",
    "--slice",
    "7",
    "--slices",
    "24",
]


def _vintages_pull(
    tmp_path: Path, *, source: str | None, rc: int = 0, verify_rc: int = 0
) -> tuple[subprocess.CompletedProcess[str], list]:
    env = {
        "VINTAGES_DEST": "/archive/vintages",
        "VINTAGES_SSH_KEY": "/keys/sync_vintages",
        "VINTAGES_SSH_PORT": "22",
        "slice": "7",
        # `_entrypoint_block`'s own rsync log: one file for both stubs records the order they ran in.
        "ZCRYPTO_STUB_LOG": str(tmp_path / "rsync.log"),
        "ZCRYPTO_STUB_RC": str(verify_rc),
    } | ({"VINTAGES_SOURCE": source} if source is not None else {})
    return _entrypoint_block(tmp_path, VINTAGES_BLOCK, env, rc, extra_stubs={"zcrypto": ZCRYPTO_STUB})


def _entrypoint_error(message: str) -> re.Pattern[str]:
    return re.compile(
        r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3} ERROR zcrypto\.pull-entrypoint \[pull-entrypoint\.sh\] - " + re.escape(message)
    )


def test_the_vintages_pull_copies_record_over_the_pinned_ssh_and_overwrites_nothing(tmp_path):
    run, calls = _vintages_pull(tmp_path, source=VINTAGES_SOURCE)
    assert (run.returncode, run.stderr) == (0, "")
    ((*options, transport, source, dest), _verify) = calls
    assert (source, dest) == (VINTAGES_SOURCE, "/archive/vintages")
    assert options == ["--archive", "--ignore-existing", "--chmod=D0775,F0664", "-e"], options
    assert transport == (
        "ssh -i /keys/sync_vintages -p 22 -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -o CheckHostIP=no"
        " -o AddressFamily=inet -o UserKnownHostsFile=/keys/known_hosts"
    )
    assert not [arg for arg in calls[0] if arg.startswith(("--delete", "--remove-source-files"))]


@pytest.mark.parametrize("rc", [0, 23], ids=["after a pull", "after a failed pull"])
def test_the_vintages_verify_runs_after_the_pull_on_the_loops_slice(tmp_path, rc):
    run, calls = _vintages_pull(tmp_path, source=VINTAGES_SOURCE, rc=rc)
    assert run.returncode == 0, run.stderr
    assert [call[-2:] for call in calls[:1]] == [[VINTAGES_SOURCE, "/archive/vintages"]], calls
    assert calls[1:] == [VINTAGES_VERIFY], calls


def test_a_failed_vintages_pull_logs_an_error_and_the_loop_goes_on(tmp_path):
    run, calls = _vintages_pull(tmp_path, source=VINTAGES_SOURCE, rc=23)
    assert run.returncode == 0 and len(calls) == 2, run.stderr
    (line,) = run.stderr.splitlines()
    message = f"vintages pull failed (source={VINTAGES_SOURCE} dest=/archive/vintages), continuing"
    assert _entrypoint_error(message).fullmatch(line), line


def test_a_vintages_verify_finding_logs_an_error(tmp_path):
    run, calls = _vintages_pull(tmp_path, source=VINTAGES_SOURCE, verify_rc=1)
    assert run.returncode == 0 and calls[1:] == [VINTAGES_VERIFY], run.stderr
    (line,) = run.stderr.splitlines()
    assert _entrypoint_error("vintages verify failed (dest=/archive/vintages), continuing").fullmatch(line), line


@pytest.mark.parametrize("source", [None, ""], ids=["unset", "empty, as compose passes it"])
def test_an_unset_vintages_source_logs_an_error(tmp_path, source):
    run, calls = _vintages_pull(tmp_path, source=source)
    assert (run.returncode, calls) == (0, [])
    (line,) = run.stderr.splitlines()
    message = "vintages channel unwired (VINTAGES_SOURCE unset): custody is not acquiring the recorder's ticks"
    assert _entrypoint_error(message).fullmatch(line), line


def test_the_vintages_source_the_env_renders_reaches_the_pull_through_compose(tmp_path):
    rendered = [line for line in _render_nas_env("incremental").splitlines() if line.startswith("VINTAGES_SOURCE=")]
    assert rendered == ["VINTAGES_SOURCE=<nas_vintages_source>"], rendered
    value = rendered[0].partition("=")[2]
    passed = yaml.safe_load(NAS_COMPOSE.read_text())["services"]["archive-pull"]["environment"].get("VINTAGES_SOURCE", "")
    seen = subprocess.run(
        ["bash", "-c", f'echo "{passed}"'],
        capture_output=True,
        text=True,
        env={"VINTAGES_SOURCE": value, "PATH": os.environ["PATH"]},
    ).stdout.strip()
    assert seen == value, f"compose passes {passed!r}, which the container reads as {seen!r}"
    run, calls = _vintages_pull(tmp_path, source=seen)
    assert [call[-2] for call in calls[:1]] == [value], run.stderr
