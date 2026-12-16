"""The on-chain node's image and its ops wiring, read from the files themselves; no image is built here.

The writer's runner is read rendered and run by bash against a `docker` stub, never re-implemented here.
"""

import fcntl
import logging
import os
import re
import shlex
import shutil
import subprocess
from datetime import timedelta
from pathlib import Path

import jinja2
import pytest
import yaml
from typer.main import get_command

from cli.__main__ import app
from cli.capture.command import LOCKFILE_NAME
from cli.logging.formatters import PlainTextFormatter
from cli.onchain.brk import BITVIEW_URL
from cli.onchain.chain import chain_name
from cli.onchain.command import run_onchain_write
from cli.onchain.write import DEPTH
from tests.onchain_stub import BITCOIND_IMAGE, BITVIEW_IMAGE, COMMIT, day_end, fake_client, last_height
from tests.test_infra_archive_pull_template import _ops_parse_regex
from tests.test_onchain_write import _day, _fake

REPO = Path(__file__).resolve().parents[1]
NODE_DOCKERFILE = REPO / "infra/docker/bitcoind/Dockerfile"
OPS_ROLE = REPO / "infra/ansible/roles/ops"
OPS_DEFAULTS = yaml.safe_load((OPS_ROLE / "defaults/main.yml").read_text())

# Ansible's template module renders with trim_blocks on and lstrip_blocks off.
_ENV = jinja2.Environment(trim_blocks=True, lstrip_blocks=False, undefined=jinja2.StrictUndefined)

# The role's defaults, so each render reads the values a converge deploys, beside the facts and ids a run supplies:
# zcrypto-data's uid and gid apart, and the two local image ids apart, so a swap of either pair shows.
CONTEXT = {
    **OPS_DEFAULTS,
    "ops_uid": 997,
    "ops_gid": 995,
    "ops_bitcoind_image_id": "sha256:" + "b1" * 32,
    "ops_bitview_image_id": "sha256:" + "f7" * 32,
    "ops_image_digest": "sha256:" + "ab" * 32,
}

NODE_TARBALL = "bitcoin-32.1-x86_64-linux-gnu.tar.gz"
NODE_SHA256 = "61545c17c3120fb7412f896d248b11993af04ec8817aad3649c55b2afb044963"


def _instructions(path: Path) -> list[tuple[str, str]]:
    """(keyword, arguments) per instruction, comment lines dropped and continuation lines joined."""
    kept = "\n".join(line for line in path.read_text(encoding="utf-8").splitlines() if not line.lstrip().startswith("#"))
    out = []
    for line in re.sub(r"\\\n", " ", kept).splitlines():
        keyword, _, arguments = line.strip().partition(" ")
        if keyword:
            out.append((keyword.upper(), arguments.strip()))
    return out


def test_the_node_image_checks_its_pinned_sha256_before_it_extracts():
    instructions = _instructions(NODE_DOCKERFILE)
    assert [a for k, a in instructions if k == "FROM"] == ["debian:bookworm-slim"]
    args = dict(a.partition("=")[::2] for k, a in instructions if k == "ARG")
    assert {NODE_TARBALL, NODE_SHA256} <= set(args.values()), args
    runs = [a for k, a in instructions if k == "RUN"]
    assert len(runs) == 1, runs
    # `/bin/sh -c` runs without `-e`: a `;` anywhere in the chain carries the build past a failed check.
    assert ";" not in runs[0], runs[0]
    expanded = re.sub(r"\$\{(\w+)\}", lambda m: args.get(m.group(1), m.group(0)), runs[0])
    steps = [shlex.split(step) for step in expanded.split("&&")]
    check = ["echo", f"{NODE_SHA256}  {NODE_TARBALL}", "|", "sha256sum", "-c", "-"]
    assert check in steps, steps
    extracts = [i for i, step in enumerate(steps) if step[0] == "tar" and NODE_TARBALL in step]
    assert extracts, steps
    assert steps.index(check) < min(extracts), steps
    purges = [
        i
        for i, step in enumerate(steps)
        if step[:2] == ["apt-get", "purge"] and {"--auto-remove", "curl", "ca-certificates"} <= set(step)
    ]
    assert purges and min(purges) > max(extracts), steps
    # The exec form makes `bitcoind` PID 1, so the containers' stop grace reaches the node as SIGTERM.
    assert [a for k, a in instructions if k == "ENTRYPOINT"] == ['["bitcoind"]']


def _compose() -> dict:
    return yaml.safe_load(_ENV.from_string((OPS_ROLE / "templates/onchain-compose.yaml.j2").read_text()).render(**CONTEXT))


def _services() -> dict[str, dict]:
    return _compose()["services"]


def test_the_compose_project_has_two_capped_services_and_no_port_or_secret():
    compose = _compose()
    assert compose["name"] == "zcrypto-onchain"
    services = compose["services"]
    assert {name: s["container_name"] for name, s in services.items()} == {
        "bitcoind": "zcrypto-onchain-bitcoind",
        "bitview": "zcrypto-onchain-bitview",
    }
    limits = {"bitcoind": {"cpus": "4", "memory": "16g"}, "bitview": {"cpus": "8", "memory": "16g"}}
    for name, service in services.items():
        assert service["user"] == f"{CONTEXT['ops_uid']}:{CONTEXT['ops_gid']}", name
        assert service["restart"] == "unless-stopped", name
        assert service["cpu_shares"] == 256, name
        assert service["deploy"]["resources"]["limits"] == limits[name], name
        assert service["blkio_config"] == {
            "device_read_bps": [{"path": CONTEXT["ops_onchain_io_device"], "rate": "400mb"}],
            "device_write_bps": [{"path": CONTEXT["ops_onchain_io_device"], "rate": "200mb"}],
        }, name
        assert service["logging"] == {"driver": "json-file", "options": {"max-size": "10m", "max-file": "3"}}, name
        assert not {"ports", "environment", "env_file"} & set(service), name
    assert CONTEXT["ops_onchain_io_device"] == "/dev/nvme0n1"


def test_both_services_join_the_network_named_zcrypto_onchain():
    compose = _compose()
    (key,) = [k for k, network in compose["networks"].items() if network["name"] == "zcrypto-onchain"]
    for name, service in compose["services"].items():
        assert list(service["networks"]) == [key], name
    command = compose["services"]["bitview"]["command"]
    assert command[command.index("--rpcconnect") + 1] == compose["services"]["bitcoind"]["container_name"]


def test_the_node_mount_is_read_only_into_bitview():
    services = _services()
    root = CONTEXT["ops_onchain_root"]
    assert services["bitcoind"]["volumes"] == [f"{root}/bitcoin:/bitcoin"]
    assert services["bitcoind"]["command"] == ["-datadir=/bitcoin", "-conf=/bitcoin/bitcoin.conf"]
    assert services["bitview"]["volumes"] == [f"{root}/bitcoin:/bitcoin:ro", f"{root}/bitview:/bitview"]


def test_bitview_keeps_its_data_and_working_directory_at_bitview():
    bitview = _services()["bitview"]
    assert bitview["working_dir"] == "/bitview"
    command = bitview["command"]
    assert command[command.index("--bitviewdir") + 1] == "/bitview"
    targets = {volume.split(":")[1]: volume for volume in bitview["volumes"]}
    assert targets["/bitview"] == f"{CONTEXT['ops_onchain_root']}/bitview:/bitview"


def test_bitview_runs_brks_arguments_under_the_images_entrypoint():
    services = _services()
    assert services["bitview"]["command"] == [
        "--bitcoindir",
        "/bitcoin",
        "--blocksdir",
        "/bitcoin/blocks",
        "--bitviewdir",
        "/bitview",
        "--rpcconnect",
        "zcrypto-onchain-bitcoind",
    ]
    assert [name for name, service in services.items() if "entrypoint" in service] == []


def test_both_services_stop_with_a_600s_grace():
    assert CONTEXT["ops_onchain_stop_grace"] == 600
    assert {name: s.get("stop_grace_period") for name, s in _services().items()} == {"bitcoind": "600s", "bitview": "600s"}


def test_both_images_are_named_by_their_ids():
    services = _services()
    assert services["bitcoind"]["image"] == CONTEXT["ops_bitcoind_image_id"]
    assert services["bitview"]["image"] == CONTEXT["ops_bitview_image_id"]


def test_the_node_configuration_lines():
    rendered = _ENV.from_string((OPS_ROLE / "templates/bitcoin.conf.j2").read_text()).render(**CONTEXT)
    lines = [line for line in rendered.splitlines() if line.strip() and not line.lstrip().startswith("#")]
    assert lines == ["server=1", "listen=0", "dbcache=8192", "rpcbind=0.0.0.0", "rpcallowip=0.0.0.0/0"]


def test_the_bitview_url_default_is_the_clients():
    assert OPS_DEFAULTS["ops_bitview_url"] == BITVIEW_URL


# --- the writer's runner, run by bash ------------------------------------------------------------------------------------
TEMPLATES = OPS_ROLE / "templates"
WRITE_RUNNER = TEMPLATES / "onchain-write.sh.j2"
WRITE_UNIT = TEMPLATES / "onchain-write.service.j2"
WRITE_TIMER = TEMPLATES / "onchain-write.timer.j2"

WRITE_TAG = "zcrypto.onchain-write [onchain-write.sh] - "
COMPLETE = (
    "2026-11-22 10:17:41,512 INFO zcrypto.onchain.command [command.py:61] - onchain write complete "
    "chain=btc-brk1a19c5e96976-g1 head=2026-11-20 wrote=1 base=0"
)
STOPPED = (
    "2026-11-22 10:17:41,512 ERROR zcrypto.onchain.command [command.py:40] - onchain write stopped "
    "chain=btc-brk1a19c5e96976-g1 head=none reason=lock held"
)

DOCKER_STUB = """#!/usr/bin/env bash
printf '%s\\0' "$@" >> "$STUB_DIR/docker"
printf '\\n' >> "$STUB_DIR/docker"
case "$1" in
    network)
        if [ "${NETWORK_RC:-0}" -ne 0 ]; then printf '[]\\n'; fi
        printf '%s' "${NETWORK_ERR-}" >&2
        exit "${NETWORK_RC:-0}" ;;
    run) printf '%s' "${RUN_OUT-}"; exit "${RUN_RC:-0}" ;;
esac
exit 0
"""
_KNOBS = {
    "NETWORK_RC",
    "NETWORK_ERR",
    "RUN_OUT",
    "RUN_RC",
}
# What docker itself prints on stderr where its daemon is down.
DOCKER_DOWN = "Cannot connect to the Docker daemon at unix:///var/run/docker.sock. Is the docker daemon running?"
# docker's two not-found answers for the network, and a refusal that names it without saying it is absent.
NETWORK_ABSENT = {
    "daemon-text": "Error response from daemon: network zcrypto-onchain not found",
    "client-text": "Error: No such network: zcrypto-onchain",
}
NETWORK_AMBIGUOUS = "Error response from daemon: network zcrypto-onchain is ambiguous (2 matches found based on name)"
_NO_TMPDIR = None


class _Run:
    def __init__(self, proc: subprocess.CompletedProcess, stub: Path):
        self.rc = proc.returncode
        self.stdout = proc.stdout
        self.stderr_lines = proc.stderr.splitlines()
        calls = stub / "docker"
        self.docker = [call.split("\0") for call in calls.read_text().split("\0\n")[:-1]] if calls.exists() else []

    def logged(self, tag: str) -> list[tuple[str, str]]:
        """Each stderr line as its level and its message after `tag`; a line the ops stage does not parse, or one
        another tag carries, stays whole beside `unparsed`."""
        out = []
        for line in self.stderr_lines:
            m = _ops_parse_regex().match(line)
            if m and m.group("rest").startswith(tag):
                out.append((m.group("level"), m.group("rest").removeprefix(tag)))
            else:
                out.append(("unparsed", line))
        return out


class _Harness:
    """A rendered runner under bash with `docker` stubbed on PATH, the role's defaults rendered with the case's own data
    directory."""

    def __init__(self, root: Path, template: Path):
        self.bash = shutil.which("bash")
        assert self.bash, "bash is not on PATH"
        root.mkdir(parents=True, exist_ok=True)
        self.bin, self.stub, self.data, self.tmp = (root / d for d in ("bin", "stub", "data", "tmp"))
        for d in (self.bin, self.stub, self.data, self.tmp):
            d.mkdir()
        (self.bin / "docker").write_text(DOCKER_STUB)
        (self.bin / "docker").chmod(0o755)
        rendered = _ENV.from_string(template.read_text()).render(**(CONTEXT | {"ops_data_dir": str(self.data)}))
        # Un-substituted, a path is the live ops node's: this host is that node.
        assert "/var/lib/" not in rendered
        self.script = root / "runner.sh"
        self.script.write_text(rendered)

    @property
    def chain(self) -> Path:
        return self.data / CONTEXT["ops_onchain_subdir"] / chain_name(CONTEXT["ops_bitview_commit"])

    def run(self, *args: str, tmpdir: Path | None = None, **knobs) -> _Run:
        for f in self.stub.iterdir():
            f.unlink()
        env = {k: v for k, v in os.environ.items() if k not in _KNOBS}
        env |= {
            "PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}",
            "TMPDIR": str(tmpdir or self.tmp),
            "STUB_DIR": str(self.stub),
        }
        env |= {k: str(v) for k, v in knobs.items()}
        proc = subprocess.run(
            [self.bash, str(self.script), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=env
        )
        return _Run(proc, self.stub)


def _render(template: Path) -> str:
    return _ENV.from_string(template.read_text()).render(**CONTEXT)


def _unit_lines(template: Path) -> list[str]:
    return [line for line in _render(template).splitlines() if line.strip() and not line.startswith("#")]


def _exec_start() -> list[str]:
    (line,) = [line for line in _unit_lines(WRITE_UNIT) if line.startswith("ExecStart=")]
    return shlex.split(line.removeprefix("ExecStart="))


# --- the writer's runner ------------------------------------------------------------------------------------------------
def test_the_writer_runners_argv(tmp_path):
    h = _Harness(tmp_path, WRITE_RUNNER)
    result = h.run(*_exec_start()[1:], RUN_OUT=COMPLETE + "\n")
    assert (result.rc, result.stderr_lines) == (0, [])
    assert [call[0] for call in result.docker] == ["network", "run"]
    assert result.docker[0] == ["network", "inspect", "zcrypto-onchain"]
    argv = result.docker[1]
    assert argv == [
        "run", "--rm", "--pull", "never",
        "--name", "zcrypto-onchain-write",
        "--user", "997:995",
        "--network", "zcrypto-onchain",
        "-v", f"{h.data}/onchain:/data",
        "--entrypoint", "zcrypto",
        "ghcr.io/zhaow-de/zcrypto-capture@sha256:" + "ab" * 32,
        "onchain", "write",
        "--chain-root", "/data",
        "--bitview", "http://zcrypto-onchain-bitview:3110",
        "--brk-commit", "1a19c5e969761a0ce446483767da8c765e4aa895",
        "--bitview-image", "sha256:" + "f7" * 32,
        "--bitcoind-image", "sha256:" + "b1" * 32,
    ]  # fmt: skip
    assert not {"-i", "-e", "--env-file"} & set(argv)
    assert not [argv[i + 1] for i, t in enumerate(argv) if t == "-v" and argv[i + 1].startswith("/mnt/")]
    write = get_command(app).commands["onchain"].commands["write"]
    options = {*param.opts for param in write.params}
    cli_args = argv[argv.index("write") + 1 :]
    assert [t for t in cli_args if t.startswith("--") and t not in options] == []


def _lay_chain(h: _Harness, layout: str) -> None:
    if layout != "absent":
        (h.chain / "index").mkdir(parents=True)
    if layout == "a-line":
        line = h.chain / "index/2026/11/20.json"
        line.parent.mkdir(parents=True)
        line.write_text("{}\n")


@pytest.mark.parametrize("absent", NETWORK_ABSENT)
@pytest.mark.parametrize(
    ("layout", "level", "rc"),
    [("absent", "INFO", 0), ("empty-index", "INFO", 0), ("a-line", "ERROR", 1)],
    ids=["chain-absent", "chain-with-an-empty-index", "chain-holding-a-line"],
)
def test_the_writer_runner_before_and_after_the_base(tmp_path, layout, level, rc, absent):
    h = _Harness(tmp_path, WRITE_RUNNER)
    _lay_chain(h, layout)
    result = h.run(*_exec_start()[1:], NETWORK_RC=1, NETWORK_ERR=NETWORK_ABSENT[absent] + "\n")
    assert result.rc == rc
    assert [call[0] for call in result.docker] == ["network"]
    ((logged_level, message),) = result.logged(WRITE_TAG)
    assert logged_level == level
    assert message.startswith("the zcrypto-onchain compose project is absent"), message


@pytest.mark.parametrize(
    ("layout", "said"),
    [
        ("absent", DOCKER_DOWN + "\n"),
        ("a-line", DOCKER_DOWN + "\n"),
        ("a-line", NETWORK_AMBIGUOUS + "\n"),
        ("absent", f"{NETWORK_AMBIGUOUS}\n{DOCKER_DOWN}\n"),
        ("a-line", ""),
    ],
    ids=["daemon-down-before-the-base", "daemon-down-holding-a-line", "ambiguous", "two-lines", "nothing-said"],
)
def test_the_writer_runner_names_a_docker_fault_as_one(tmp_path, layout, said):
    h = _Harness(tmp_path, WRITE_RUNNER)
    _lay_chain(h, layout)
    result = h.run(*_exec_start()[1:], NETWORK_RC=1, NETWORK_ERR=said)
    assert result.rc == 1
    assert [call[0] for call in result.docker] == ["network"]
    joined = said.rstrip("\n").replace("\n", " ")
    assert result.logged(WRITE_TAG) == [
        (
            "ERROR",
            f"docker network inspect zcrypto-onchain exited 1{f' ({joined})' if joined else ''}, "
            "a fault in docker and not an absent project; nothing written",
        )
    ]
    assert result.stdout == ""


@pytest.mark.parametrize(
    ("rc", "out", "errors"),
    [
        (0, COMPLETE + "\n", 0),
        (1, STOPPED + "\n", 0),
        (0, "", 1),
        (125, "", 1),
        (137, COMPLETE + "\n", 1),
        (_NO_TMPDIR, COMPLETE + "\n", 1),
    ],
    ids=["0-complete", "1-stopped", "0-nothing", "125-nothing", "137-complete", "mktemp-fails"],
)
def test_the_writer_runner_names_an_odd_exit_or_a_missing_summary(tmp_path, rc, out, errors):
    h = _Harness(tmp_path, WRITE_RUNNER)
    if rc is _NO_TMPDIR:
        result = h.run(*_exec_start()[1:], RUN_OUT=out, tmpdir=tmp_path / "absent")
        assert [call[0] for call in result.docker] == ["network"]
        rc = 1
    else:
        result = h.run(*_exec_start()[1:], RUN_RC=rc, RUN_OUT=out)
        assert [call[0] for call in result.docker] == ["network", "run"]
        assert len(result.stderr_lines) == errors, result.stderr_lines
    assert result.rc == rc
    lines = [message for level, message in result.logged(WRITE_TAG) if level == "ERROR"]
    assert len(lines) == errors, result.stderr_lines
    if errors:
        assert f"exit {rc} " in lines[0]


def test_the_runner_names_the_writers_chain():
    chain = f"{CONTEXT['ops_data_dir']}/{CONTEXT['ops_onchain_subdir']}/{chain_name(CONTEXT['ops_bitview_commit'])}/"
    assert _render(WRITE_RUNNER).count(chain) == 1


def test_the_runners_summary_pattern_matches_the_lines_the_writer_logs(tmp_path, caplog):
    pattern = re.search(r"""^summary=\$\(grep -cE '([^']*)' "\$out"\)$""", _render(WRITE_RUNNER), re.M).group(1)
    fake = _fake(8)
    fake.indexed_height = fake.tip_height = last_height(fake, _day(3)) + DEPTH

    def printed(chain_root: Path) -> tuple[int, list[str]]:
        """The run's exit and every line it logs, as the CLI's console prints them."""
        caplog.clear()
        code = run_onchain_write(
            chain_root,
            fake_client(fake),
            brk_commit=COMMIT,
            bitview_image=BITVIEW_IMAGE,
            bitcoind_image=BITCOIND_IMAGE,
            now=day_end(_day(3)) + timedelta(hours=2),
        )
        return code, [PlainTextFormatter().format(r) for r in caplog.records if r.name.startswith("zcrypto.onchain")]

    caplog.set_level(logging.INFO)
    (tmp_path / "complete").mkdir()
    complete = printed(tmp_path / "complete")
    held_root = tmp_path / "held"
    (held_root / chain_name(COMMIT)).mkdir(parents=True)
    fd = os.open(held_root / chain_name(COMMIT) / LOCKFILE_NAME, os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        held = printed(held_root)
    finally:
        os.close(fd)

    for (code, lines), expected, summary in ((complete, 0, "onchain write complete "), (held, 1, "onchain write stopped ")):
        assert code == expected, lines
        proc = subprocess.run(["grep", "-E", pattern], input="\n".join(lines) + "\n", capture_output=True, text=True)
        (matched,) = proc.stdout.splitlines()
        assert f" - {summary}" in matched, lines
    assert held[1][-1].endswith("reason=lock held"), held


def test_every_line_the_writer_runner_prints_is_parse_shaped(tmp_path):
    writer = _Harness(tmp_path, WRITE_RUNNER)
    absent = NETWORK_ABSENT["daemon-text"] + "\n"
    before = writer.run(*_exec_start()[1:], NETWORK_RC=1, NETWORK_ERR=absent)
    (writer.chain / "index/2026/11").mkdir(parents=True)
    (writer.chain / "index/2026/11/20.json").write_text("{}\n")
    after = writer.run(*_exec_start()[1:], NETWORK_RC=1, NETWORK_ERR=absent)
    fault = writer.run(*_exec_start()[1:], NETWORK_RC=1, NETWORK_ERR=f"{NETWORK_AMBIGUOUS}\n{DOCKER_DOWN}\n")
    odd = writer.run(*_exec_start()[1:], RUN_RC=125, RUN_OUT="")
    for result, level in ((before, "INFO"), (after, "ERROR"), (fault, "ERROR"), (odd, "ERROR")):
        seen = []
        for line in result.stderr_lines:
            m = _ops_parse_regex().match(line)
            assert m, f"the runner's line does not parse through the ops stage: {line!r}"
            assert m.group("rest").startswith(WRITE_TAG), line
            seen.append(m.group("level"))
        assert seen == [level], result.stderr_lines


# --- the unit and the timer ---------------------------------------------------------------------------------------------
def test_the_writers_unit_and_timer():
    write = _unit_lines(WRITE_UNIT)
    for line in ("Type=oneshot", "Requires=docker.service", "After=docker.service"):
        assert line in write, line
    assert _exec_start() == [
        "/usr/local/sbin/zcrypto-onchain-write",
        "--bitview-image",
        CONTEXT["ops_bitview_image_id"],
        "--bitcoind-image",
        CONTEXT["ops_bitcoind_image_id"],
    ]
    write_timer = _unit_lines(WRITE_TIMER)
    assert [line for line in write_timer if line.startswith("OnCalendar=")] == ["OnCalendar=*-*-* *:17:00"]
    assert "Persistent=true" in write_timer
    assert "Unit=zcrypto-onchain-write.service" in write_timer
    assert write_timer[write_timer.index("[Install]") + 1 :] == ["WantedBy=timers.target"]
