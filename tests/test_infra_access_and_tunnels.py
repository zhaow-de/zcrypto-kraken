"""The access tunnels and the zcache mesh: the ssh relay's drift gate, the agentboard unit, the zaccess tunnel's port
and MTU, the early-boot unit ordering, and the cache_link role's peer list, its render, its MTU and its ports.

The files its tests read: `infra/ansible/roles/access/tasks/main.yml`, `infra/ansible/roles/access/defaults/main.yml`,
`infra/ansible/roles/access/templates/zaccess0.conf.j2`, `infra/ansible/roles/access_ops/tasks/main.yml`,
`infra/ansible/roles/access_ops/defaults/main.yml`, `infra/ansible/roles/access_ops/templates/zaccess0.conf.j2`,
`infra/ansible/roles/access_ops/templates/zaccess-agentboard.service.j2`,
`infra/ansible/roles/access_ops/templates/zaccess-agentboard-start.sh.j2`,
`infra/ansible/roles/cache_link/tasks/main.yml`, `infra/ansible/roles/cache_link/defaults/main.yml`,
`infra/ansible/roles/cache_link/templates/zcache0.conf.j2`, `infra/ansible/group_vars/access_host/vars.yml`,
`infra/ansible/group_vars/cache_host/vars.yml`, `infra/ansible/host_vars/zcrypto/vars.yml`,
`infra/ansible/host_vars/zcrypto-valkey1/vars.yml`, `infra/ansible/host_vars/zcrypto-valkey2/vars.yml` and
`infra/ansible/host_vars/zcrypto-valkey3/vars.yml`; each is named here so `infra/scripts/consumers.sh --direct`
maps it to this file."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml
from ansible.parsing.dataloader import DataLoader
from ansible.template import Templar

from tests.ansible_tasks import (
    ANSIBLE,
    CACHE_LINK,
    CACHE_LINK_TASKS,
    assert_that,
    find_task,
    load_tasks,
    task_index,
    truthy,
    when_conditions,
)

ACCESS_TASKS = ANSIBLE / "roles" / "access" / "tasks" / "main.yml"
_RELAY_GATE = "the ssh relay is running the target this play renders"
_RELAY_FLUSH = "apply pending handlers before the relay drift gate"


def _relay_vars(running: str | None, rendered: str | None, **extra) -> dict:
    # the guard reads .stdout off registered results; None models a task that never ran
    v = {
        "access_ssh_relay_running": {} if running is None else {"stdout": running},
        "access_ssh_relay_rendered": {} if rendered is None else {"stdout": rendered},
    }
    v.update(extra)
    return v


@pytest.mark.parametrize(
    "running,rendered,expected,why",
    [
        # NOT the production target on either side: a fixture set that only ever renders
        # 10.99.0.2:22 cannot tell the committed expression from one that hardcodes it, and the
        # rendered target IS hardcoded in the template -- so that mutation would be invisible.
        ("10.99.0.7:22", "10.99.0.7:22", True, "healthy: the running argv is the rendered target"),
        ("10.99.0.2:22", "10.99.0.3:22", False, "the template's target MOVED and the process kept the old one"),
        ("__not_running__", "10.99.0.7:22", True, "healthy: socket-activated and never triggered, so it cannot be drifted"),
        ("192.168.1.9:22", "10.99.0.2:22", False, "DRIFTED: the process kept a target the unit no longer renders"),
        ("/usr/lib/systemd/systemd-socket-proxyd", "10.99.0.2:22", False, "argv carried no target at all"),
        ("", "", False, "both empty -- equal, but proves nothing; must not read as healthy"),
        # a reader that did not run at all: the gate's `| default('')` fallbacks are what decide
        # these two rows, and an absent read must never count as a healthy one.
        (None, "10.99.0.7:22", False, "the running reader never ran; an absent read is not a healthy one"),
        ("10.99.0.7:22", None, False, "the rendered reader never ran; nothing to compare against"),
    ],
)
def test_the_ssh_relay_drift_gate_separates_drift_from_health(running, rendered, expected, why):
    """The gate must pass BOTH healthy shapes and fail every drifted one."""
    gate = find_task(load_tasks(ACCESS_TASKS), _RELAY_GATE)
    assert truthy(assert_that(gate), _relay_vars(running, rendered)) is expected, why


def test_the_ssh_relay_drift_gate_takes_no_override():
    """spec 00082 D1 reserves overrides for canary/pins/engine-window; this gate takes none."""
    gate = find_task(load_tasks(ACCESS_TASKS), _RELAY_GATE)
    rendered = " ".join(assert_that(gate)) + " " + str(gate["ansible.builtin.assert"].get("fail_msg", ""))
    assert "override" not in rendered.lower(), f"the relay gate must not grow an override (spec 00082 D1): {rendered}"
    # and a drifted host must fail no matter what stray variable is set
    drifted = _relay_vars("192.168.1.9:22", "10.99.0.2:22", access_ssh_relay_override="a stated reason, long enough")
    assert not truthy(assert_that(gate), drifted), "no variable may buy past this gate"


def test_the_ssh_relay_drift_gate_is_skipped_under_check_and_runs_last():
    """The gate skips under check mode and is the role's last task, so nothing it can fail sits below it.

    `converge.sh` aborts on a failed `--check --diff` preview, so a gate tripping there would block
    the whole converge, the client-cert revocation path included."""
    tasks = load_tasks(ACCESS_TASKS)
    gate = find_task(tasks, _RELAY_GATE)
    assert "not ansible_check_mode" in when_conditions(gate), "the gate must not evaluate under --check"
    assert task_index(tasks, _RELAY_GATE) == len(tasks) - 1, "the gate must be the role's last task"

    # Pinned by the task's ACTION, not by its name: force_handlers defaults False and is set nowhere,
    # so a flush that stopped being a flush would strand `reload caddy` -- the handler that makes a
    # pinned-leaf revocation take effect -- while a name-only assertion stayed green.
    flush = task_index(tasks, _RELAY_FLUSH)
    assert flush < task_index(tasks, _RELAY_GATE), "handlers must flush before the gate can fail the host"
    assert tasks[flush].get("ansible.builtin.meta") == "flush_handlers", (
        f"the pre-gate task must actually flush handlers, not merely be named so: {tasks[flush]}"
    )


def test_the_ssh_relay_readers_read_the_PROCESS_and_the_FILE_not_the_file_twice():
    """The running reader must read the PROCESS's argv and the rendered reader the unit FILE.

    Repointing the running reader at the unit file makes both sides read the same bytes: the gate
    then passes on every converge while the relay drifts unbounded."""
    tasks = load_tasks(ACCESS_TASKS)
    running = find_task(tasks, "read the ssh relay's running target")["ansible.builtin.shell"]["cmd"]
    rendered = find_task(tasks, "read the ssh relay's rendered target")["ansible.builtin.shell"]["cmd"]

    assert "/proc/" in running and "cmdline" in running, f"the running reader must read the process's argv: {running!r}"
    assert "/etc/systemd/system/" not in running, (
        f"the running reader must NOT read the unit file -- that makes both sides the same read: {running!r}"
    )
    assert "ExecStart" not in running, f"the running reader must not parse ExecStart: {running!r}"
    assert "/etc/systemd/system/zaccess-ssh-proxy.service" in rendered, f"the rendered reader must read the unit file: {rendered!r}"
    assert "ExecStart" in rendered, f"the rendered reader must take the target from ExecStart=: {rendered!r}"
    for name, cmd in (("running", running), ("rendered", rendered)):
        assert "zaccess-ssh-proxy" in cmd, f"the {name} reader must name the relay it is about: {cmd!r}"

    # the sentinel the assert special-cases must be the one the shell actually emits, or the
    # not-running case silently becomes a drift report on every socket-activated host
    gate = " ".join(assert_that(find_task(tasks, _RELAY_GATE)))
    sentinel = "__not_running__"
    assert sentinel in running and sentinel in gate, (
        f"the shell emits and the assert excuses the same sentinel; running={running!r} gate={gate!r}"
    )


@pytest.mark.parametrize(
    "stub_pid,expect_sentinel,why",
    [
        ("0", True, "MainPID 0 means socket-activated and never triggered -- the sentinel is correct"),
        (
            "SELF",
            False,
            "a RUNNING relay must never read as not-running: the assert excuses the sentinel, so emitting it while alive makes the gate pass on a drifted relay forever",
        ),
    ],
)
def test_the_ssh_relay_running_reader_emits_the_sentinel_only_when_not_running(tmp_path, stub_pid, expect_sentinel, why):
    """The reader emits `__not_running__` only when the unit is not running (MainPID 0)."""
    import os
    import subprocess

    cmd = find_task(load_tasks(ACCESS_TASKS), "read the ssh relay's running target")["ansible.builtin.shell"]["cmd"]
    pid = str(os.getpid()) if stub_pid == "SELF" else stub_pid
    stub = tmp_path / "systemctl"
    stub.write_text("#!/bin/bash\n" + f'echo "{pid}"\n')
    stub.chmod(0o755)

    out = subprocess.run(
        ["bash", "-c", cmd],
        capture_output=True,
        text=True,
        env={**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"},
    ).stdout.strip()

    assert (out == "__not_running__") is expect_sentinel, f"{why} -- reader emitted {out!r}"
    if not expect_sentinel:
        # ...and it must be THIS process's own LAST argv token: asserting only "not the sentinel"
        # lets `| tail -1` become `| head -1`. removesuffix, not rstrip: cmdline is `arg0\0...\0argN\0`
        # and ends `\0\0` when argN is EMPTY -- rstrip eats both, so argv[-1] becomes the PREVIOUS arg
        # while the reader correctly yields "", failing the test for something that is not the defect.
        argv = Path(f"/proc/{os.getpid()}/cmdline").read_bytes().removesuffix(b"\0").split(b"\0")
        assert out == argv[-1].decode(), f"expected the real last argv token {argv[-1].decode()!r}, got {out!r}"


def test_the_ssh_relay_gate_cannot_be_neutered_by_a_task_modifier():
    """This gate's only effect is failing the play, so `failed_when: false` reduces it to decoration."""
    gate = find_task(load_tasks(ACCESS_TASKS), _RELAY_GATE)
    assert "failed_when" not in gate, f"failed_when would make this gate a no-op: {gate.get('failed_when')!r}"
    assert not gate.get("ignore_errors"), "ignore_errors would make this gate a no-op"
    assert "override" not in str(gate.get("when", "")).lower(), "no override may hide in the when: either"
    # exactly one condition: `when: [not ansible_check_mode, false]` keeps the substring check true
    # while the gate never evaluates at all
    assert when_conditions(gate) == ["not ansible_check_mode"], (
        f"the gate's when: must be exactly the check-mode skip: {when_conditions(gate)}"
    )


AGENTBOARD_UNIT = ANSIBLE / "roles" / "access_ops" / "templates" / "zaccess-agentboard.service.j2"
AGENTBOARD_START = ANSIBLE / "roles" / "access_ops" / "templates" / "zaccess-agentboard-start.sh.j2"
ACCESS_OPS_TASKS = ANSIBLE / "roles" / "access_ops" / "tasks" / "main.yml"


def _directives(unit: str) -> dict[str, list[str]]:
    """Map systemd section -> its directive lines, comments and blank lines dropped."""
    section, out = None, {}
    for raw in unit.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line
            continue
        out.setdefault(section, []).append(line)
    return out


def _render_agentboard(path: Path) -> str:
    """The file as the templar produces it, not as it was typed.

    Reading the raw text lets a guarded line survive while `{% if false %}` deletes it at deploy time,
    and this file's premise (spec 00082) is that a guard reads the REAL rendered condition. Same
    placeholder shape as `_render_nas_env`: every bare `{{ name }}` gets a stand-in so an undefined
    is not a red that says nothing about the claim.
    """
    from ansible.template import trust_as_template

    text = path.read_text()
    variables = {name: f"<{name}>" for name in set(re.findall(r"{{\s*(\w+)\b(?!\s*\()", text))}
    return Templar(loader=DataLoader(), variables=variables).template(trust_as_template(text))


def test_agentboard_killmode_and_mainpid_stay_coupled():
    """`KillMode=process` is only safe because the unit ExecStarts the SERVER, not the node shim, and
    nothing else couples the two files: dropping it restores the control-group SIGKILL that takes the
    operator's tmux sessions, and reverting to the shim leaves the server holding `:4040` so the next
    start cannot bind."""
    unit = _render_agentboard(AGENTBOARD_UNIT)
    start = _render_agentboard(AGENTBOARD_START)

    # Section-aware and LAST-WINS, because three regressions all leave a bare `KillMode=process`
    # somewhere in the file: commenting it out; appending a second `KillMode=control-group` (a scalar
    # setting takes its last assignment); and moving it into [Unit], where it is an unknown key that
    # systemd warns about and ignores, falling back to control-group.
    section, per_section = None, {}
    for raw in unit.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line
            continue
        if re.match(r"KillMode\s*=", line):
            per_section.setdefault(section, []).append(line.split("=", 1)[1].strip())
    assert set(per_section) <= {"[Service]"}, f"KillMode outside [Service] is silently ignored: {per_section}"
    assert per_section.get("[Service]"), "the unit must carry an active KillMode in [Service]"
    assert per_section["[Service]"][-1] == "process", f"the LAST KillMode in [Service] decides: {per_section['[Service]']}"

    # The role comment explaining WHY KillMode matters rests entirely on this line -- and on it being
    # in [Unit]. Relocated into [Service] systemd reports "Unknown key 'Requires' in section
    # [Service], ignoring", so the propagation path would be gone while a section-blind check stayed
    # green. Same walk as above.
    requires = [sec for sec, keys in _directives(unit).items() for k in keys if k == "Requires=wg-quick@zaccess0.service"]
    assert requires == ["[Unit]"], f"Requires=wg-quick must live in [Unit] or systemd ignores it: {requires or 'absent'}"

    # The memory cap is coupled to KillMode too, and in the direction that costs: because a forked
    # child inherits this cgroup for life, the cap bounds the operator's whole tmux workspace, and an
    # UNCAPPED one let a runaway reach 58.4 GiB and take a global oom-kill on 2026-09-15. The same
    # three regressions apply -- commented out, re-asserted as `infinity` later in the file, or moved
    # to [Unit] where systemd ignores it -- so the walk is section-aware and last-wins like KillMode's.
    for key in ("MemoryMax", "MemoryHigh"):
        seen: dict[str | None, list[str]] = {}
        sect = None
        for raw in unit.splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("[") and line.endswith("]"):
                sect = line
                continue
            if re.match(rf"{key}\s*=", line):
                seen.setdefault(sect, []).append(line.split("=", 1)[1].strip())
        assert set(seen) <= {"[Service]"}, f"{key} outside [Service] is silently ignored: {seen}"
        assert seen.get("[Service]"), f"the unit must carry an active {key} in [Service]"
        last = seen["[Service]"][-1]
        # Two spellings mean "no limit", and the EMPTY one is what a regression reaches for: a bare
        # `MemoryMax=` RESETS the directive, exactly as a bare `ExecStart=` resets that one -- the
        # reset this same test already refuses a few lines below. `infinity` is the explicit form.
        assert last.lower() not in ("", "infinity"), (
            f"the LAST {key} in [Service] is {last!r} -- an empty value RESETS the directive and "
            f"`infinity` states no limit; either way the cgroup is uncapped: {seen['[Service]']}"
        )

    # ExecStart: strip before matching, because systemd does. An INDENTED `  ExecStart=` empty-value
    # reset followed by a shim ExecStart loads clean with the last one in effect, so an unstripped
    # startswith() would see one good line and miss the override entirely.
    execstart = [l.strip().split("=", 1)[1].strip() for l in unit.splitlines() if re.match(r"\s*ExecStart\s*=", l)]
    assert len(execstart) == 1, f"expected exactly one ExecStart (an empty-value reset counts): {execstart}"
    assert execstart[0], "an empty ExecStart= resets the list and lets a later one take over"
    assert not execstart[0].startswith("/bin/bash -c"), (
        f"ExecStart must run the rendered script, not an inline shell that execs the PATH shim: {execstart[0]}"
    )

    # ...rendered by a task whose SRC is the script this test actually reads, and executable. Checking
    # the dest against the role's dests alone lets the task's src be swapped for another template.
    renderers = [
        t["ansible.builtin.template"]
        for t in load_tasks(ACCESS_OPS_TASKS)
        if "ansible.builtin.template" in t and t["ansible.builtin.template"].get("dest") == execstart[0]
    ]
    assert len(renderers) == 1, f"ExecStart={execstart[0]} is rendered by {len(renderers)} tasks in this role"
    assert renderers[0]["src"] == AGENTBOARD_START.name, (
        f"the ExecStart'd file must be rendered from {AGENTBOARD_START.name}, not {renderers[0]['src']}"
    )
    assert str(renderers[0].get("mode")) == "0755", f"the ExecStart'd script must be executable: {renderers[0].get('mode')}"

    # and that script must exec the resolved binary, never the shim
    # code lines only: the script's own header explains why it does NOT `exec agentboard`, and a
    # naive substring check over the whole file flags that explanation as the defect it warns about.
    code = [l.strip() for l in start.splitlines() if l.strip() and not l.strip().startswith("#")]
    execs = [l for l in code if l.startswith("exec ")]
    assert execs == ['exec "$bin"'], f"the start script must exec the resolved server binary: {execs}"
    assert not any("exec agentboard" in l for l in code), "exec'ing the PATH shim makes MainPID the wrapper again"

    # ...and what is resolved INTO $bin: `bin="$(command -v agentboard)"` keeps `exec "$bin"` intact
    # while restoring the wrapper as MainPID. EVERY assignment feeding the exec, not just the first
    # -- the fallback at `[ -x "$bin" ] || bin=…` does not start with `bin=`, and `root=` is upstream
    # of both.
    assigns = [l for l in code if re.search(r"\b(?:bin|root)=", l)]  # \b excludes pkg_root=
    assert len(assigns) >= 3, f"expected root= plus both bin= assignments, found: {assigns}"
    for a in assigns:
        assert not any(t in a for t in ("command -v", "which ", "$(type")), f"resolution must not go via PATH: {a}"
    bins = [a for a in assigns if re.search(r"\bbin=", a)]
    assert bins, f"the script must resolve the platform binary into $bin: {assigns}"
    for b in bins:
        assert "agentboard-linux-x64/bin/agentboard" in b, f"$bin must resolve to the platform binary: {b}"
    roots = [a for a in assigns if re.search(r"\broot=", a)]
    assert roots and all("npm root -g" in r for r in roots), f"the root must come from npm's global prefix: {roots}"


# --- the zaccess tunnel's port is declared three times and reconciled nowhere: the server's
# ListenPort, the client's Endpoint port, and the UDP port the bridgehead's firewall opens. A drift
# among them reaches no page — a peer that never handshakes leaves `wg show latest-handshakes` at 0,
# zaccess-probe.sh.j2's `[ "$hs" -gt 0 ]` then writes no gauge, and zaccess-tunnel-stale is noDataState: OK.
ACCESS_DEFAULTS = ANSIBLE / "roles" / "access" / "defaults" / "main.yml"
ACCESS_OPS_DEFAULTS = ANSIBLE / "roles" / "access_ops" / "defaults" / "main.yml"
ACCESS_HOST_VARS = ANSIBLE / "group_vars" / "access_host" / "vars.yml"
ACCESS_WG_CONF = ANSIBLE / "roles" / "access" / "templates" / "zaccess0.conf.j2"
ACCESS_OPS_WG_CONF = ANSIBLE / "roles" / "access_ops" / "templates" / "zaccess0.conf.j2"
WG_UDP_PORTS = "firewall_extra_udp_ports"


def _declared(path: Path, key: str):
    data = yaml.safe_load(path.read_text())
    assert isinstance(data, dict) and key in data, f"{path.relative_to(ANSIBLE)} no longer declares {key}"
    return data[key]


def _wg_value(path: Path, key: str) -> str:
    # parsed as wg parses a line, or a `listenport = …` beside the real line would set the port unseen
    lines = [re.sub(r"\s", "", l.split("#", 1)[0]) for l in path.read_text().splitlines()]
    values = [l.split("=", 1)[1] for l in lines if l.lower().startswith(f"{key.lower()}=")]
    assert len(values) == 1, f"{path.relative_to(ANSIBLE)} carries {len(values)} {key} lines, not one"
    return values[0]


def test_the_zaccess_tunnel_port_is_one_value_in_every_declaration():
    assert re.fullmatch(r"\{\{\s*access_wg_listen_port\s*\}\}", _wg_value(ACCESS_WG_CONF, "ListenPort"))
    assert re.search(r":\{\{\s*access_ops_wg_listen_port\s*\}\}$", _wg_value(ACCESS_OPS_WG_CONF, "Endpoint"))
    ports = {
        "roles/access/defaults:access_wg_listen_port": _declared(ACCESS_DEFAULTS, "access_wg_listen_port"),
        "roles/access_ops/defaults:access_ops_wg_listen_port": _declared(ACCESS_OPS_DEFAULTS, "access_ops_wg_listen_port"),
    }
    # the opened list is read as a whole: were it a second port long, which member the tunnel needs
    # would be this selection's guess, so the shape is refused instead of picked from.
    opened = _declared(ACCESS_HOST_VARS, WG_UDP_PORTS)
    assert isinstance(opened, list) and len(opened) == 1, (
        f"group_vars/access_host:{WG_UDP_PORTS} is {opened!r}, not the single tunnel port this selection can read"
    )
    ports[f"group_vars/access_host:{WG_UDP_PORTS}"] = opened[0]
    assert len(set(ports.values())) == 1, (
        f"the zaccess tunnel's port declarations disagree, and a tunnel that never handshakes publishes no gauge: {ports}"
    )


def _tunnel_mtus() -> dict[str, int]:
    return {str(conf.relative_to(ANSIBLE)): int(_wg_value(conf, "MTU")) for conf in (ACCESS_WG_CONF, ACCESS_OPS_WG_CONF)}


def test_each_zaccess_tunnel_end_fits_its_ipv4_path():
    mtus = _tunnel_mtus()
    assert all(m <= 1400 for m in mtus.values()), f"above 1400 the tunnel's packets outgrow its 1460-byte IPv4 path: {mtus}"


def test_the_zaccess_tunnel_ends_declare_one_mtu():
    mtus = _tunnel_mtus()
    assert len(set(mtus.values())) == 1, f"the two tunnel ends declare different MTUs: {mtus}"


# --- a socket or path unit on default dependencies precedes basic.target: ordered after a later unit it is a boot
# cycle, and bound to one it is stopped with it and not started again. It reads the dependency directives a unit
# states; the mount a filesystem listener, a watched path or an exec-context path implies is outside its reach.
EARLY_BOOT_UNITS = sorted(
    p
    for pattern in (
        "roles/*/templates/*.socket.j2",
        "roles/*/templates/*.path.j2",
        "roles/*/files/*.socket",
        "roles/*/files/*.path",
    )
    for p in ANSIBLE.glob(pattern)
)
BEFORE_SYSINIT = {"sysinit.target", "local-fs.target", "local-fs-pre.target", "swap.target"}
ORDERING = {"After", "WantsMountsFor"}
BINDING = {"Requires", "Requisite", "BindsTo", "PartOf", "RequiresMountsFor", "StopPropagatedFrom", "BindToDevice"}


def _unit_lines(path: Path) -> list[str]:
    # a continued directive is refused below, not parsed
    return [l.strip() for l in path.read_text().splitlines() if not l.strip().startswith(("#", ";"))]


def test_no_early_boot_unit_waits_on_or_binds_to_a_later_unit():
    assert {p.name for p in EARLY_BOOT_UNITS} >= {"zaccess-ssh-proxy.socket.j2", "zaccess-nas-proxy.socket.j2"}, EARLY_BOOT_UNITS
    offenders = []
    for path in EARLY_BOOT_UNITS:
        lines = _unit_lines(path)
        offenders += [
            f"{path.relative_to(ANSIBLE)}: {l} (ends in a backslash, which this guard does not read)"
            for l in lines
            if l.endswith("\\")
        ]
        settings = [(k.strip(), v.strip()) for k, _, v in (l.partition("=") for l in lines if "=" in l)]
        # DefaultDependencies=no lifts the ordering before basic.target, not the stop propagation a binding carries
        unordered = any(k == "DefaultDependencies" and v.lower() in ("0", "no", "n", "false", "f", "off") for k, v in settings)
        for k, v in settings:
            if (k in BINDING or (k in ORDERING and not unordered)) and any(u not in BEFORE_SYSINIT for u in v.split()):
                offenders.append(f"{path.relative_to(ANSIBLE)}: {k}={v}")
    assert not offenders, (
        f"an early-boot unit waits on or binds to a unit it cannot rely on at boot; the service it activates must carry the dependency: {offenders}"
    )


CACHE_LINK_DEFAULTS = CACHE_LINK / "defaults" / "main.yml"
CACHE_LINK_WG_CONF = CACHE_LINK / "templates" / "zcache0.conf.j2"
CACHE_HOST_VARS = ANSIBLE / "group_vars" / "cache_host" / "vars.yml"
ENGINE_HOST_VARS = ANSIBLE / "host_vars" / "zcrypto" / "vars.yml"
MESH_GUARD = "refuse a mesh whose peers are not one host address each, or that lists this host as its own peer"
MESH_MEMBERS = ("zcrypto", "zcrypto-valkey1", "zcrypto-valkey2", "zcrypto-valkey3")
# The shape of a WireGuard key, and distinct per member, so no fixture key collides with another.
FAKE_KEY = {name: f"{i}" * 43 + "=" for i, name in enumerate(MESH_MEMBERS, 1)}


class _VaultKeptLoader(yaml.SafeLoader):
    """A host_vars file may carry an inline `!vault` value; its ciphertext is kept, never decrypted."""


_VaultKeptLoader.add_constructor("!vault", lambda loader, node: node.value)


def _mesh_vars(host: str) -> dict:
    """The committed mesh as `host` sees it at converge time, its keys replaced by fixtures."""
    defaults = yaml.safe_load(CACHE_LINK_DEFAULTS.read_text())
    host_vars = yaml.load((ANSIBLE / "host_vars" / host / "vars.yml").read_text(), Loader=_VaultKeptLoader)
    return {
        "inventory_hostname": host,
        "cache_link_peers": [{**p, "public_key": FAKE_KEY[p["name"]]} for p in defaults["cache_link_peers"]],
        "cache_link_network": defaults["cache_link_network"],
        "cache_link_listen_port": defaults["cache_link_listen_port"],
        "cache_link_address": host_vars["cache_link_address"],
        "cache_link_private_key": "P" * 43 + "=",
    }


@pytest.mark.parametrize("host", MESH_MEMBERS)
def test_the_committed_mesh_passes_its_guard_on_each_member(host):
    assert truthy(assert_that(find_task(load_tasks(CACHE_LINK_TASKS), MESH_GUARD)), _mesh_vars(host))


def _peer(v: dict, name: str) -> dict:
    return next(p for p in v["cache_link_peers"] if p["name"] == name)


def _prefixed(v):
    _peer(v, "zcrypto-valkey2")["address"] = "10.98.0.12/24"


def _outside(v):
    _peer(v, "zcrypto-valkey2")["address"] = "10.99.0.12"


def _self_absent(v):
    v["cache_link_peers"] = [p for p in v["cache_link_peers"] if p["name"] != "zcrypto-valkey1"]


def _other_twice(v):
    v["cache_link_peers"].append({**_peer(v, "zcrypto-valkey2"), "address": "10.98.0.14", "public_key": "9" * 43 + "="})


def _own_address_elsewhere(v):
    _peer(v, "zcrypto-valkey2")["address"] = _peer(v, "zcrypto-valkey1")["address"]


def _own_key_elsewhere(v):
    _peer(v, "zcrypto-valkey2")["public_key"] = _peer(v, "zcrypto-valkey1")["public_key"]


def _peer_key_short(v):
    _peer(v, "zcrypto-valkey2")["public_key"] = "3" * 43


def _address_disagrees(v):
    v["cache_link_address"] = "10.98.0.14"


def _address_unset(v):
    del v["cache_link_address"]


def _key_unset(v):
    del v["cache_link_private_key"]


def _key_short(v):
    v["cache_link_private_key"] = "P" * 43


@pytest.mark.parametrize(
    "spoil",
    [
        _prefixed,
        _outside,
        _self_absent,
        _other_twice,
        _own_address_elsewhere,
        _own_key_elsewhere,
        _peer_key_short,
        _address_disagrees,
        _address_unset,
        _key_unset,
        _key_short,
    ],
    ids=lambda f: f.__name__.lstrip("_"),
)
def test_the_mesh_guard_refuses_a_peer_list_that_would_render_wrong(spoil):
    variables = _mesh_vars("zcrypto-valkey1")
    spoil(variables)
    assert not truthy(assert_that(find_task(load_tasks(CACHE_LINK_TASKS), MESH_GUARD)), variables)


def _render_conf(host: str) -> dict[str, list[dict[str, str]]]:
    """The rendered conf as wg reads it: section name -> one {key: value} per section occurrence."""
    from ansible.template import trust_as_template

    rendered = Templar(loader=DataLoader(), variables=_mesh_vars(host)).template(trust_as_template(CACHE_LINK_WG_CONF.read_text()))
    sections: dict[str, list[dict[str, str]]] = {}
    for raw in rendered.splitlines():
        line = raw.split("#", 1)[0].strip()
        if line.startswith("[") and line.endswith("]"):
            sections.setdefault(line, []).append({})
        elif "=" in line:
            key, _, value = line.partition("=")
            current = list(sections.values())[-1][-1] if sections else None
            assert current is not None, f"{line!r} precedes every section"
            assert key.strip() not in current, f"{key.strip()} repeats inside one section"
            current[key.strip()] = value.strip()
    return sections


@pytest.mark.parametrize("host", MESH_MEMBERS)
def test_the_zcache_conf_names_each_other_member_once_as_one_host(host):
    v = _mesh_vars(host)
    conf = _render_conf(host)
    assert set(conf) == {"[Interface]", "[Peer]"}, conf
    (interface,) = conf["[Interface]"]
    assert interface["Address"] == f"{v['cache_link_address']}/24"
    assert interface["ListenPort"] == str(v["cache_link_listen_port"])
    others = [p for p in v["cache_link_peers"] if p["name"] != host]
    assert sorted(p["AllowedIPs"] for p in conf["[Peer]"]) == sorted(f"{p['address']}/32" for p in others)
    assert sorted(p["PublicKey"] for p in conf["[Peer]"]) == sorted(p["public_key"] for p in others)
    assert {p["Endpoint"] for p in conf["[Peer]"]} == {f"{p['endpoint']}:{v['cache_link_listen_port']}" for p in others}
    assert {p["PersistentKeepalive"] for p in conf["[Peer]"]} == {"25"}


def test_each_zcache_peer_key_is_one_variable_every_member_renders():
    """A rotated key is one edit: each member's public half is read from its own `cache_wg_<member>_public_key`, set in
    group_vars/all/vars.yml and in no member's host_vars, and every other member's conf renders it, so no host holds a
    copy that can fall behind."""
    defaults = yaml.safe_load(CACHE_LINK_DEFAULTS.read_text())
    wired = {p["name"]: p["public_key"] for p in defaults["cache_link_peers"]}
    assert wired == {name: "{{ cache_wg_" + name.replace("-", "_") + "_public_key }}" for name in MESH_MEMBERS}, wired
    assert _wg_value(CACHE_LINK_WG_CONF, "PublicKey") == "{{peer.public_key}}"
    for host in MESH_MEMBERS:
        host_vars = yaml.load((ANSIBLE / "host_vars" / host / "vars.yml").read_text(), Loader=_VaultKeptLoader)
        assert not [key for key in host_vars if key.startswith("cache_wg_")], f"{host}'s host_vars set a mesh key"


def test_the_zcache_mesh_runs_the_fleets_one_tunnel_mtu():
    mtus = {**_tunnel_mtus(), str(CACHE_LINK_WG_CONF.relative_to(ANSIBLE)): int(_wg_value(CACHE_LINK_WG_CONF, "MTU"))}
    assert len(set(mtus.values())) == 1, f"the fleet's tunnels declare different MTUs: {mtus}"


def test_the_zcache_ports_are_one_value_in_every_declaration():
    """The listen port is also every peer's Endpoint port and the one port each member's firewall opens
    for the mesh; a drift among them is a tunnel that never handshakes."""
    assert re.fullmatch(r"\{\{\s*cache_link_listen_port\s*\}\}", _wg_value(CACHE_LINK_WG_CONF, "ListenPort"))
    assert re.search(r":\{\{\s*cache_link_listen_port\s*\}\}$", _wg_value(CACHE_LINK_WG_CONF, "Endpoint"))
    defaults = yaml.safe_load(CACHE_LINK_DEFAULTS.read_text())
    assert all(":" not in p["endpoint"] for p in defaults["cache_link_peers"]), "an endpoint carries its own port"
    ports = {"roles/cache_link/defaults:cache_link_listen_port": defaults["cache_link_listen_port"]}
    for path in (CACHE_HOST_VARS, ENGINE_HOST_VARS):
        opened = _declared(path, WG_UDP_PORTS)
        assert isinstance(opened, list) and len(opened) == 1, (
            f"{path.relative_to(ANSIBLE)}:{WG_UDP_PORTS} is {opened!r}, not the single tunnel port this selection can read"
        )
        ports[f"{path.relative_to(ANSIBLE)}:{WG_UDP_PORTS}"] = opened[0]
    assert len(set(ports.values())) == 1, f"the zcache mesh's port declarations disagree: {ports}"
    scoped = _declared(CACHE_HOST_VARS, "firewall_interface_tcp_ports")
    assert [rule["iface"] for rule in scoped] == [defaults["cache_link_interface"]], scoped
