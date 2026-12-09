"""TDD for `infra/scripts/ops_daily.py`'s classifier on a host: a content read's operands resolved on the host through
`infra/scripts/host-run.sh`, the ssh and fleet tables of `infra/scripts/host_run_sh.py`, the telemetry hosts, the
engine read shapes and the rolling classify cases, held to `infra/runbooks/engine.md` and to
`infra/ansible/scripts/converge.sh`'s destructive token; each is named here so `infra/scripts/consumers.sh --direct`
maps it to this file."""

from __future__ import annotations

import inspect
import re
import subprocess
from pathlib import Path

import pytest
import yaml

from tests.ops_daily_fixtures import (
    _assert_the_wrapper_route,
    _destructive,
    _identity,
    _runbook_commands,
    _wrapper_runs,
    host_run_sh,
    ops_daily,
)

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
        return [*(mapping or {}).get(operand, [operand]) for operand in operands]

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
    "zcrypto engine tracking-report --gate-from 2026-W51 --nav 2500 --min-placing-boundaries 3 --json",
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


def test_the_rolling_verify_is_an_autonomous_read_on_ops():
    command = "uv run zcrypto data rolling verify --root /mnt/zhao-crypto/hot/ohlc-rolling --as-of 2026-10-07"
    assert ops_daily.classify_action(command, host="ops", resolve=_identity) is ops_daily.Tier.AUTONOMOUS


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
