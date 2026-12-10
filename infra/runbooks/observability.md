# Observability — the telemetry planes themselves

You are here because **an alert fired in Slack**, because **a guard in the code pointed you here**, because the Grafana that pages is dark and you opened [`#grafana-dark`](observability.md#grafana-dark) deliberately, or because the ops watchdog's message named [`#both-nodes-dark`](observability.md#both-nodes-dark). Find the section whose anchor matches the alert `uid` or the anchor in the comment that sent you. Each section is written to be actioned without opening any other document.

These sections cover the instruments, not the things they measure: the `grafana-alloy` containers that ship every metric and every journal line to the observability node, the node-exporter collectors inside them, and the direct-ship path (`cli/logging/ship.py`) by which the capture daemon, the engine and the liquidations poller push their own logs to the node's Loki without touching Alloy at all. A rule here firing means a *signal* is missing or dishonest — read every other rule's silence as meaningless until it clears. The dead-man service's checks are a separate, independent failure domain and are **not** part of this stack; the map of which check watches which daemon is in [`#zcrypto-hcio-watchdog`](observability.md#zcrypto-hcio-watchdog).

`README.md` beside this file states what belongs in a runbook at all; an alert or a guard names a section by file and anchor, and a procedure is found by its file and heading.

______________________________________________________________________

<a name="zcrypto-alloy-dark-nas"></a>
<a name="zcrypto-alloy-dark-ops"></a>
<a name="zcrypto-alloy-dark-capture-primary"></a>
<a name="zcrypto-alloy-dark-capture-secondary"></a>

## zcrypto-alloy-dark — ALERT

### What you are seeing

A **critical** Grafana alert, one of four — `Fleet · Alloy dark — NAS` / `— Ops` / `— Capture primary` / `— Capture secondary`. The named host's `up` series has been absent on the observability node for over 10 minutes: `count(up{host="<host>"}) or on() vector(0)` fell below 1.

Severity is identical on all four deliberately — the responder's first moves are the same on every host. `noDataState` and `execErrState` are both `Alerting`, so a Grafana-side failure to evaluate this rule also pages rather than reading green.

(The fifth sibling, `zcrypto-alloy-dark-zaccess`, covers the bridgehead, whose Alloy is a native apt install with a different procedure — it has its own section at `zaccess.md#zaccess-bridgehead-dark`. The three cache nodes' siblings, `zcrypto-alloy-dark-cache-1` to `-3`, have theirs at `cache.md#zcrypto-alloy-dark-cache-1`, since their set is watched from the other two nodes while one is dark. The observability node's own sibling, `zcrypto-alloy-dark-mon`, is evaluated on that node and nowhere else, and has its section at `mon.md#zcrypto-alloy-dark-mon`. The dead-man node's own sibling, `zcrypto-alloy-dark-hc`, is evaluated on the observability node alone, and has its section at `hc.md#zcrypto-alloy-dark-hc`.)

### What it means

**Telemetry-only.** No capture, no engine cycle and no archive work stops because of this. What stops is your ability to see any of it.

**Every other Grafana rule scoped to that host is blind while this fires** — read no green as reassurance until `up` is back.

What accumulates unseen differs by host:

| host | what goes dark with it |
| -- | -- |
| **capture primary** (`zcrypto`) | the unbackfillable L2 capture signals, on the host that also runs the engine and holds the live Kraken trade key |
| **capture secondary** (`zcrypto-red`) | the redundant L2 capture signals |
| **ops** | the panel/verify timer series, the liquidations poller signals, the reconcile/trade-backfill exporter families — their exporter-stale rules double-page — and the dead-man service's scrape |
| **NAS** | the gate metrics the soak verdict is read from, and the NAS archive-pull log stream |

**The direct-shipped daemon logs do NOT pass through Alloy.** The capture daemon, the engine and the liquidations poller push to Loki themselves (`--ship-logs`), so `zcrypto-capture-log-dead-*` and `zcrypto-ops-poller-log-dead` staying green while this fires is consistent, not contradictory. If they fire *too*, the host's egress or the host itself is down, not just Alloy.

**On ops the tighter clock is `zcrypto-hcio-watchdog`, not this rule**: once `hc_checks_down_total` goes stale, its `vector(999)` fallback fires after `for: 5m`, while this rule waits `for: 10m` on the same staleness.

**This family sees "not shipping" and nothing else.** The alive-but-wedged state — Alloy up, its `up` series flowing, a whole class of target silently unscraped — is read by nothing. So when a specific family is missing while this rule reads Normal, do not conclude the transport is fine: prove the family by value with `grafana-query.py`, because `(no series)` is a FAIL and never a zero.

### What to do

1. **Is the host up at all?** `ssh zcrypto` / `ssh red` / `ssh hp` / `ssh nas`. No answer ⇒ this is a host incident, not an Alloy one; the host's dead-man checks will speak in the other failure domain within their grace.
2. **Is the container running?** `sudo docker ps --filter name=grafana-alloy` — **on the NAS, `docker` is off the non-interactive ssh PATH, so always `sudo /usr/local/bin/docker …` for every docker command in this section.** (no count command: an operator's shell on the NAS leaves no record)
3. **Read the container's state with SCOPED fields only** — this container's environment holds the node's push credentials, so never `docker inspect … '{{json .Config}}'`, never `{{json .Config.Env}}`, never `docker exec … env`, never `docker compose config` (set: the non-comment lines of the non-Markdown files under `infra/`, `.claude/`, `cli/` — the roles, templates, units, hooks and scripts a command runs from — with the counter itself excluded; the Markdown runbooks and skills, where the form appears as the prohibition's own text, are outside it; count: `infra/scripts/count-list.sh engine-env-forms-invoked`):
   `sudo docker inspect grafana-alloy --format 'img={{.Config.Image}} restarts={{.RestartCount}} started={{.State.StartedAt}} oom={{.State.OOMKilled}}'`
   `oom=true` ⇒ it hit its container memory cap; `fleet.md#zcrypto-fleet-alloy-memory-headroom` is the warning that precedes it and carries the caps.
4. **Read its own logs:** `sudo docker logs grafana-alloy --since 1h 2>&1 | tail -100`. A config parse error names the offending line; a remote_write auth failure names the credential. On ops, when the log shows names failing to resolve after a boot and step 3's `started=` is earlier than `date -u -r /etc/resolv.conf +%FT%TZ` (both UTC), docker started its containers before the host had a nameserver, and each resolves nothing until it is restarted: restart Alloy by step 5 and the liquidations poller with `sudo docker restart zcrypto-ops-liquidations`.
5. **Restart it — safe, and the usual fix:** `sudo docker restart grafana-alloy`. It takes seconds, and the `alloy-data` volume preserves the remote_write WAL and the journal cursor across the replacement. The journal reader's `max_age = 48h` bounds the backfill: an outage longer than 48 hours permanently loses the older tail of the journal-carried logs. Note that in the incident record.
6. **A recreate is needed instead when the container is absent, or when its env / memory cap changed** — a config reload is an HTTP `POST /-/reload` that never re-reads container env (no count command: a property of the upstream binary; a container's env is fixed at create): on a capture host and on ops it is the host's `--tags alloy` converge, step 7's form, whose role brings the container up at the digest, recreating it when its compose file changed and forcing the recreate when its secrets file changed in that run. On the NAS the recreate is the NAS role's converge with `-e nas_apply_compose=true`: `--tags alloy` for an absent container or a changed env, recreating Alloy alone and leaving `archive-pull` running (`tests/test_nas_alloy_tag.py`); `--tags nas` for a changed memory cap, since the cap sits in the stack's `compose.yaml`, which the narrow form does not render; that apply restarts `archive-pull` too.
7. **A config fault is an attended converge, not a host edit.** Compare the deployed file to the repo (`sha256sum /etc/zcrypto-capture/alloy/conf/config.alloy` against `sha256sum infra/ansible/roles/capture/files/config.alloy`). Re-converging is an attended action with the user's word — load `.claude/skills/zcrypto-bump-alloy/SKILL.md` first; it carries the digest-drift assert (pass the fleet's Alloy digest, `alloy_image_digest` in `infra/ansible/group_vars/observed/alloy.yml` — on a host held under `infra/ansible/host_vars/<host>/alloy.yml`, the digest that file names, the role refusing the fleet's there — and never an empty `-e …_digest=`, which `converge.sh` refuses (no count command: the refusal is `converge.sh`'s `empty value`, held by `tests/test_converge_sh.py::test_every_spelling_outside_the_grammar_is_refused_before_anything_runs`)), and the host's `--tags alloy`, which runs the play's `always` tasks and the role's Alloy part and nothing else (`tests/test_alloy_tag.py`): `infra/ansible/scripts/converge.sh site.yml --limit <host> --tags alloy -e capture_alloy_digest=<the fleet's>` on a capture host, with the primary's mandatory `-e converge_primary=true`, `-e ops_alloy_digest=<the fleet's>` on ops, and the NAS's `-e nas_apply_compose=true`. On the NAS a `config.alloy` fault alone takes the narrow form, `--tags alloy -e nas_apply_compose=true`, which lands the config and recreates Alloy alone, leaving `archive-pull` running (`tests/test_nas_alloy_tag.py`).

**Verify by value before you call it fixed.** The recipe is the bump skill's per-host verification step, `.claude/skills/zcrypto-bump-alloy/SKILL.md`, which also names the pages a bump's recreate is expected to fire and what each proves. The canonical proof is `uv run python infra/scripts/grafana-query.py 'count(up{host="<host>"})'` ≥ 1 with the rule back to **Normal**; `(no series)` is a FAIL, never a zero. On a capture host, confirm the fix never touched the unbackfillable daemon: `sudo find /var/lib/zcrypto-capture -name '*.parquet' -mmin -3 | wc -l` > 0 and the capture container's `RestartCount` unchanged.

**`zcrypto-fleet-daemon-restarted` may or may not fire after the restart that ends a dark spell; a firing that clears within 15 minutes needs nothing.** A firing that does not clear after that window, or clears and returns with no action from you, is a crash loop — under a restart loop the rule's window never empties, so there is no second firing to wait for.

### Retire when

All four uids — `zcrypto-alloy-dark-nas`, `-ops`, `-capture-primary`, `-capture-secondary` — are absent from `infra/grafana/alerts.yaml`.

______________________________________________________________________

<a name="zcrypto-node-collector-failed"></a>

## zcrypto-node-collector-failed — ALERT

### What you are seeing

A **warning** Grafana alert (`Node · a node-exporter collector is failing`): `min by (host) (node_scrape_collector_success) < 0.5` for 15 minutes.

**The page names the host and not the collector** — `min by (host)` aggregates the `collector` label away. Finding which one is the first step below, and it is not optional.

The rule carries no host selector, so it covers every host that ships to the node: both capture hosts, ops, the NAS, the bridgehead, the three cache nodes, the node itself and the dead-man node. All ten run the same six collectors — `cpu`, `loadavg`, `meminfo`, `filesystem`, `netdev`, `textfile` (`set_collectors` in each `config.alloy`). Baseline is 1 everywhere.

### What it means

A `0` means that collector errored on its last scrape, so **its whole metric family goes quietly absent**. Rules keyed on those series then evaluate NoData: most of this fleet maps NoData to OK and goes quiet, but a minority carry `noDataState: Alerting` and page instead. The proportion is per host and inverts on the NAS, where most of the dependents page — read your host's row below rather than the fleet's habit. Treat this page as "N rules on this host are switched off right now" until you know which N, and expect the Alerting ones beside it rather than as a second fault.

From `infra/grafana/alerts.yaml`, the dependents per collector, and which of them page on NoData instead of going quiet:

| failed collector | rules keyed on its families | of those, the ones that page instead |
| -- | -- | -- |
| `filesystem` | `zcrypto-capture-disk-low`, `zcrypto-nas-disk-low`, `zaccess-disk-high`, `zcrypto-cache-disk-low` — the disk alarms | `zcrypto-nas-disk-low` |
| `loadavg` | `zcrypto-capture-load-high`, `zcrypto-ops-load-high`, `zcrypto-nas-load-high` | `zcrypto-nas-load-high` |
| `cpu` | `zcrypto-capture-load-high` again — `cpu` supplies its per-core denominator | none |
| `textfile`, on a capture host | `zcrypto-capture-textfile-unreadable`, `zcrypto-reboot-probe-stale`, `zcrypto-capture-clock-exporter-stale`, `zcrypto-oneoff-textfile-stale`, `zcrypto-capture-reboot-pending`, `zcrypto-capture-clock-skew`, and on the primary `zcrypto-engine-journal-prune-dead` and the engine host's rows of `zcrypto-cache-wg-handshake-stale` | `zcrypto-engine-journal-prune-dead` |
| `textfile`, on ops | the 21 rules reading `ops_*`, `zcrypto_reconcile_*`, `zcrypto_trade_backfill_*`, `zcrypto_tapebars_*` and `zcrypto_vintage_*` (the command below lists them), the ops-side rows of `zaccess-tunnel-stale` and `zaccess-cert-expiring`, the ops rows of `zcrypto-node-clock-skew` and `zcrypto-node-clock-exporter-stale`, and the ops rows of `zcrypto-capture-reboot-pending`, `zcrypto-reboot-probe-stale` and `zcrypto-capture-textfile-unreadable` | `zcrypto-reconcile-exporter-stale`, `zcrypto-trade-backfill-stale`, `zcrypto-ops-archive-pull-stalled`, `zcrypto-ops-verify-replay-stale`, `zcrypto-ops-verified-replay-stale`, `zcrypto-ops-vintage-not-recorded` |
| `textfile`, on the NAS | the whole `zcrypto_gate_*` family and its five gate rules: `zcrypto-gate-streak-reset`, `zcrypto-gate-mismatch`, `zcrypto-gate-pull-lag`, `zcrypto-gate-exporter-stale`, `zcrypto-gate-cache-reverify-stalled` | `zcrypto-gate-mismatch`, `zcrypto-gate-pull-lag`, `zcrypto-gate-exporter-stale` |
| `textfile`, on the bridgehead | `zaccess-tunnel-stale`, `zaccess-cert-expiring` | none |
| `textfile`, on a cache node | that node's rows of `zcrypto-cache-wg-handshake-stale`, `zcrypto-node-clock-skew` and `zcrypto-node-clock-exporter-stale` | none |
| `meminfo`, `netdev` | no alert rule reads them today; the panels go blank | none |

The ops row's 21 rules are the uids this prints: `awk '/^ +- uid: /{u=$3} /expr: .*(ops_(archive_pull|panel|verify_replay|verified_replay)|zcrypto_(reconcile|trade_backfill|tapebars|vintage))_/{print u}' infra/grafana/alerts.yaml | sort -u`.

`zcrypto-capture-textfile-missing` is the one exception that still bites: it is shaped as `count(node_reboot_required{…}) < 3` over the capture pair and ops, so one of the three losing its textfile collector drops the count to 2 and that rule fires on its own.

If the host's Alloy is dark, this rule is blind too; `zcrypto-alloy-dark-*` owns that.

### What to do

1. **Name the collector — do this first, everything else depends on it:**
   `uv run python infra/scripts/grafana-query.py 'node_scrape_collector_success == 0'`
   The `collector` label on each returned row is the answer, and the `host` label confirms which machine. `(no series)` here is a FAIL, not a clean bill: it means the query could not read the family at all, so check `count(up{host="<host>"})` next.
2. **Write down which rules are disarmed, and which will page instead,** from the table above, before you start fixing — that list is what you must re-verify at the end, and it is what you are flying without in the meantime.
3. **Read Alloy's own logs on the named host:** `sudo docker logs grafana-alloy --since 1h 2>&1 | grep -iE 'collector|error'` (NAS: `sudo /usr/local/bin/docker logs …`; the bridgehead runs Alloy as a native unit, so `sudo journalctl -u alloy -n 200 --no-pager` there).
4. **Go to the collector's own cause:**
   - `textfile` — a `.prom` file in the textfile directory is unreadable or malformed. On the capture hosts that is `/var/lib/zcrypto-node-textfile`. Check the modes: the collector runs as the non-root `zcrypto-alloy` user, and a producer script that leaves a file 0600 makes it unreadable — a `chmod` on the host is undone by the next run, so the fix is the script in the repo plus a converge.
   - `filesystem` — a mount the exporter cannot stat (no count command: the host's mount state, which nothing in the tree records). A hung NFS mount is the classic one on ops and the NAS; the tell is `df` itself hanging. `mount | grep nfs`, then `df -h` in a separate shell you are willing to lose.
   - `cpu` / `loadavg` / `meminfo` / `netdev` — the `/host/proc`, `/host/sys` or rootfs mounts are missing after a compose edit. Check them with a **scoped** inspect: `sudo docker inspect grafana-alloy --format '{{json .Mounts}}'` — never `.Config`, never `.Config.Env` (set: the non-comment lines of the non-Markdown files under `infra/`, `.claude/`, `cli/` — the roles, templates, units, hooks and scripts a command runs from — with the counter itself excluded; the Markdown runbooks and skills, where the form appears as the prohibition's own text, are outside it; count: `infra/scripts/count-list.sh engine-env-forms-invoked`).
5. **Fix the underlying mount or file.** Alloy needs no restart for a transient error — the next scrape recovers on its own. `sudo docker restart grafana-alloy` only if the exporter itself is wedged (no count command: a restart is an operator action nothing records); it is telemetry-only and the WAL survives.
6. **Verify by value, twice:** `uv run python infra/scripts/grafana-query.py 'min by (host) (node_scrape_collector_success{host="<host>"})'` reads 1, **and** the dependent family is actually back — e.g. `node_filesystem_avail_bytes{host="<host>"}` returns rows. `(no series)` on the second read means the collector reports success while shipping nothing, which is the failure this rule cannot see (no count command: its expr in `infra/grafana/alerts.yaml` reads `node_scrape_collector_success` alone).

### Retire when

`zcrypto-node-collector-failed` is absent from `infra/grafana/alerts.yaml`.

______________________________________________________________________

<a name="zcrypto-logship-lines-dropped"></a>
<a name="zcrypto-logship-worker-stalled"></a>

## zcrypto-logship — ALERT

### What you are seeing

One of two **warning** Grafana alerts on the direct-ship log path, and **which one fired tells you which fault it is**:

- **`Logs · lines dropped before reaching Loki`** (uid `zcrypto-logship-lines-dropped`) — `increase(zcrypto_logship_dropped_lines_total[6h]) > 0`, held 15 min. Log lines were **discarded**. Baseline is zero.
- **`Logs · the shipping worker has stopped cycling`** (uid `zcrypto-logship-worker-stalled`) — `time() - zcrypto_logship_last_cycle_timestamp_seconds > 300`, held 10 min (so ~15 min of real staleness). The shipper thread has not completed a cycle.

Neither rule carries a host selector, so both cover every direct-shipping daemon on the fleet. The `host` and `job` labels on the page name which: `capture_app` on `zcrypto` or `zcrypto-red`, `engine_app` on `zcrypto`, `liquidations_app` on `ops`.

### What it means

**This is the one fault that makes other alerts unreliable.** Every Loki-based rule for the affected daemon — `zcrypto-capture-error-logs`, `zcrypto-capture-log-dead-*`, `zcrypto-engine-error-logs`, `zcrypto-engine-log-dead`, `zcrypto-ops-error-logs`, `zcrypto-ops-poller-log-dead` — is now reasoning over an incomplete stream, so their silence no longer means healthy.

**The two rules are deliberately opposite, and each is blind to the other's fault. Read them together.**

*Dropped* means lines were rejected or evicted. `cli/logging/ship.py` increments `dropped_total` on exactly two paths: the in-memory ring overflowed (`RING_CAPACITY = 4096`, the deque evicts the oldest), or the push came back as a permanent rejection — any HTTP 4xx **other than 429**, which in practice is a revoked token, a wrong URL path, or entries aged past Loki's out-of-order window after a long outage.

*Stalled* means the worker is stuck. 5xx, 429 and network errors are retried with backoff from 1 s to 30 s, and `last_cycle_at` does **not** advance while a retry is in flight. The gauge deliberately advances on an idle cycle too, so a quiet daemon never looks stalled.

**A revoked credential leaves the stalled rule GREEN.** A rejected push still *completes* a cycle and still stamps `last_cycle_at` — that fault shows up only as dropped lines. Conversely, a stall drops nothing at first: it queues into the 4096-line ring and starts dropping only once the ring overflows, at which point both rules fire.

**These series do not exist at all for a daemon running without `--ship-logs`.** `(no series)` on `zcrypto_logship_last_cycle_timestamp_seconds` for a daemon that should be shipping is itself the finding — that container was started without the flag, which happens when its `logship-secrets.env` is missing at render time.

### What to do

1. **Identify the daemon** from the page's `host` and `job` labels: `capture_app` → `zcrypto-capture`, `engine_app` → `zcrypto-engine`, `liquidations_app` → `zcrypto-ops-liquidations`.
2. **Read that daemon's own stdout — it is unaffected by the shipping fault**, which is the whole point of the design: `ssh <host> 'sudo docker logs <container> --since 2h 2>&1 | grep -iE "loki|ship"'`. The handler logs `log shipping recovered; N lines dropped while unreachable` at WARNING on recovery, and a 4xx surfaces as the urllib error text.
3. **Never print the environment to find the credential** (CLAUDE.md § Secrets) (set: the non-comment lines of the non-Markdown files under `infra/`, `.claude/`, `cli/` — the roles, templates, units, hooks and scripts a command runs from — with the counter itself excluded; the Markdown runbooks and skills, where the form appears as the prohibition's own text, are outside it; count: `infra/scripts/count-list.sh engine-env-forms-invoked`). Its identity is knowable from the repo: the node's `logship` password, `mon_ingest_logship_password`, vaulted, rendered into `logship-secrets.env` — mode 0600, `root:root` at `/opt/zcrypto-capture/logship-secrets.env` on the capture hosts, `zcrypto-deploy:zcrypto-deploy` at `/etc/zcrypto-ops/logship-secrets.env` on ops.
4. **Stalled**: this is reachability, not credentials. Check whether the same host's Alloy is also dark (`zcrypto-alloy-dark-*`) — both dying together points at host egress rather than at the shipper. Check `sudo ls -la` on the env file path above to confirm it exists at all.
5. **Dropped, with the worker cycling normally**: this is rejection. Read the daemon's stdout for the HTTP code. A dropped-lines fault caused by a rotation of the node's `logship` password, `mon_ingest_logship_password`, is fixed by re-rendering the env file through a converge **and recreating the container** — `env_file` is read at container create, so a converge alone changes nothing. That recreate is an **attended** action with real cost: on a capture host it restarts the unbackfillable capture daemon, and on the primary it must not touch the engine outside its 4-hourly inter-cycle gap. Get the user's word, and load `.claude/rules/fleet-deploys.md` before scheduling it.
6. **Verify by value:** `uv run python infra/scripts/grafana-query.py 'increase(zcrypto_logship_shipped_lines_total{host="<host>"}[15m])'` > 0 — or, for a shipper that logged its lines before its first scrape, as the engine does at a start, the counter's own value above 0, since `increase` takes no series' first sample — and a fresh Loki line for that daemon, read with `--loki` — `{host="<host>", container="<capture|engine|liquidations>", level=~".+"}` inside the last 5 minutes. An empty Loki result is a FAIL, not a zero.

### Retire when

Both `zcrypto-logship-lines-dropped` and `zcrypto-logship-worker-stalled` are absent from `infra/grafana/alerts.yaml`, or `cli/logging/ship.py` no longer exists — i.e. the daemons' logs leave by some other route and `zcrypto_logship_*` is no longer produced.

______________________________________________________________________

<a name="zcrypto-capture-log-dead-primary"></a>
<a name="zcrypto-capture-log-dead-secondary"></a>

## zcrypto-capture-log-dead — ALERT

### What you are seeing

A **critical** Grafana alert, one rule per capture host — `Capture · log pipeline dead — Capture primary` (uid `zcrypto-capture-log-dead-primary`, host `zcrypto`) or `— Capture secondary` (uid `zcrypto-capture-log-dead-secondary`, host `zcrypto-red`).

Not one parsed capture-daemon log line, at any level, reached Loki from that host in 6 hours: `sum by (host) (count_over_time({host="<host>", container="capture", level=~".+"} [6h])) or on() vector(0)` is below 1.

There are two rules rather than one because Loki cannot synthesise a per-host zero — a single rule would go quiet for the wrong host. Each summary names its host in words; the `by (host)` grouping is inert at fire time, because the arm that actually crosses the threshold is the unlabelled `vector(0)` fallback.

`for: 0s`, and `noDataState` is `Alerting`: this is a fires-on-silence dead-man, so a Grafana-side failure to evaluate it pages rather than parking green.

### What it means

**`zcrypto-capture-error-logs` is blind on that host until this clears** — every ERROR and CRITICAL line the daemon emits is now invisible in Slack.

The capture daemon direct-ships its own logs (`--ship-logs`, labels exactly `{host, container="capture", level}` set at the source). **Alloy is not in this path**, so this rule firing while `zcrypto-alloy-dark-*` stays green is normal and expected, and the reverse is too.

Two causes, and they demand opposite responses:

- **The daemon is not running.** Then its dead-man is also down — that is the independent domain, and it is the check to read first.
- **The daemon is running and not shipping.** Its stdout is unaffected, so `docker logs` still shows everything. This is the `--ship-logs` flag lost at render, the Loki credentials dead, or a label-scheme regression.

**The `zcrypto-logship-*` rules discriminate between the two shipping sub-cases**, and the discriminator is cheap: a *stalled* worker means the metric side is alive and retrying; a climbing *dropped* counter means lines are being rejected.

### What to do

1. **Read the host's dead-man check first** (on the dead-man service, `https://zcrypto-hc.zhaow.me`, or `zcrypto-hcio-watchdog` / `hc_check_up` in Grafana). Down ⇒ the daemon, not the logs. Confirm on the host: `ssh <zcrypto|red> 'sudo docker ps --filter name=zcrypto-capture; systemctl status zcrypto-capture --no-pager'`.
2. **Daemon up ⇒ compare stdout against Loki.** `sudo docker logs zcrypto-capture --since 30m 2>&1 | tail -50`. Lines flowing here and nothing in Loki means the shipping path is the fault, and nothing about the capture data itself is wrong.
3. **Separate "never started shipping" from "shipping is failing":** (no count command: it names one daemon's state, which the query below reads)
   `uv run python infra/scripts/grafana-query.py 'zcrypto_logship_last_cycle_timestamp_seconds{host="<host>",job="capture_app"}'`
   `(no series)` ⇒ the daemon started **without** `--ship-logs`, which happens when its env file was absent at container-create time — confirm with `sudo ls -la /opt/zcrypto-capture/logship-secrets.env` (expect `-rw------- root root`). A fresh timestamp with `zcrypto_logship_dropped_lines_total` climbing ⇒ rejection; go to the logship section above.
4. **Never print the env to inspect the credential** (CLAUDE.md § Secrets) (set: the non-comment lines of the non-Markdown files under `infra/`, `.claude/`, `cli/` — the roles, templates, units, hooks and scripts a command runs from — with the counter itself excluded; the Markdown runbooks and skills, where the form appears as the prohibition's own text, are outside it; count: `infra/scripts/count-list.sh engine-env-forms-invoked`) — on the primary that host also carries the live trade key.
5. **Fixing it means recreating the capture container, which is an ATTENDED action.** Re-rendering `logship-secrets.env` takes a converge, and the new env only reaches the process on a container recreate — a restart of the unbackfillable capture daemon. Do not do it on your own initiative: get the user's word, read `.claude/rules/fleet-deploys.md`, and do the **secondary first**, the primary no earlier than an hour after the deploy-log row of the secondary's capture converge. Each host takes the Alloy read first, the host's deployed copy against the repo's: `sudo sha256sum /etc/zcrypto-capture/alloy/conf/config.alloy` on the host against `sha256sum infra/ansible/roles/capture/files/config.alloy` on the workstation; where the two differ, the `--tags alloy` form runs before the capture converge, with its reads (`.claude/skills/zcrypto-bump-alloy/SKILL.md`, *The capture secondary, then the primary*): `infra/ansible/scripts/converge.sh site.yml --limit zcrypto-red --tags alloy -e capture_alloy_digest=<alloy_image_digest>` on the secondary, `infra/ansible/scripts/converge.sh site.yml --limit zcrypto --tags alloy -e converge_primary=true -e capture_alloy_digest=<alloy_image_digest>` on the primary. The capture converge is `infra/ansible/scripts/converge.sh site.yml --limit zcrypto-red -e capture_image_digest=sha256:<running-capture> -e capture_alloy_digest=sha256:<running-alloy>` on the secondary and `infra/ansible/scripts/converge.sh site.yml --limit zcrypto --tags capture -e converge_primary=true -e capture_image_digest=sha256:<running-capture> -e capture_alloy_digest=sha256:<running-alloy>` on the primary, the digests `zcrypto-capture` and `grafana-alloy` run on the host, in place of `--skip-tags engine`; `--tags capture` keeps the engine role from running (no count command: Docker reads `env_file` at create, and `site.yml` tags the engine role `engine`). Its `restart capture service` handler is the recreate where the capture compose render reads `changed`; a render that reads `changed=false` takes `sudo systemctl restart zcrypto-capture` on the host by hand, in the same sitting.
6. **Verify by positive trace, never by the rule going quiet:** a Loki query `{host="<host>", container="capture", level=~".+"}` showing lines inside the last 5 minutes, read with `--loki` (no count command: a verification the operator performs, which nothing records). An empty result is a FAIL. The rule returns to Normal within one evaluation after real lines land.

### Retire when

Both `zcrypto-capture-log-dead-primary` and `zcrypto-capture-log-dead-secondary` are absent from `infra/grafana/alerts.yaml`, or `infra/ansible/roles/capture/templates/compose.yaml.j2` no longer renders `ZCRYPTO_LOG_SERVICE: capture` — i.e. the daemon's logs no longer arrive under `container="capture"` and this selector describes nothing.

______________________________________________________________________

<a name="zcrypto-ops-log-pipeline-dead"></a>
<a name="zcrypto-ops-poller-log-dead"></a>
<a name="zcrypto-ops-unit-parse-dead"></a>
<a name="zcrypto-ops-journal-transport-dead"></a>

## zcrypto-ops-log-plane — ALERT

### What you are seeing

One of four **critical** Grafana alerts on the ops node's log plane. All four are `for: 0s` with `noDataState: Alerting` — fires-on-silence dead-men, deliberately unable to park green. **Which one fired, and which others fired with it, is the whole diagnosis:**

| uid | title | query | window |
| -- | -- | -- | -- |
| `zcrypto-ops-log-pipeline-dead` | `Ops · log pipeline dead (no parsed lines)` | `{host="ops", container="alloy", level=~".+"}` | 6 h |
| `zcrypto-ops-poller-log-dead` | `Ops · poller log pipeline dead (no lines)` | `{host="ops", container="liquidations", level=~".+"}` | 6 h |
| `zcrypto-ops-unit-parse-dead` | `Ops · unit log parse dead (no leveled lines)` | `{host="ops", container=~"zcrypto-.*", level=~".+"}`, its lines in the parse stage's output shape `^\S+ \[\S+\] - ` | 26 h |
| `zcrypto-ops-journal-transport-dead` | `Ops · journal transport dead (no unit lines)` | `{host="ops", container="zcrypto-archive-pull"}` — **any** line, no level filter | 26 h |

Each is `count_over_time(...) or on() vector(0)` below 1. The `by (host)` / `by (host, container)` groupings are inert at fire time — the unlabelled fallback is what crosses the threshold — so each summary names its subject literally.

`zcrypto-ops-unit-parse-dead`'s scope is the journal keep-regex in `roles/ops/files/config.alloy`, which keeps `archive-pull`, `verify-replay`, `verified-replay`, `panel-materialize`, `tape-bars`, `vintage-record` and `vintage-derive`.

### What it means

The ops node carries **two independent log paths**, and these four rules exist because no single query can watch both:

- **Through Alloy**: the `zcrypto-*.service` units the keep-regex above names and Alloy's own container stream, both read by one `loki.source.journal "zcrypto_units"` component off `/var/log/journal`, then labelled and level-parsed by two separate `stage.match` blocks (`{container=~"zcrypto-.*"}` for the units' Python logging shape, `{container="alloy"}` for Alloy's logfmt), and the scripts' bare echoes levelled after both by blocks keyed on each echo's own shape.
- **Bypassing Alloy entirely**: the liquidations poller direct-ships (`--ship-logs`, `ZCRYPTO_LOG_SERVICE=liquidations`), stamping `level` at the source.

**Read the combination, not the single page:**

- **`journal-transport-dead` + `unit-parse-dead`** ⇒ the **journal transport**. The reader is seeing nothing at all; the parse rule is a downstream casualty. Go to the transport steps.
- **`unit-parse-dead` alone** ⇒ the **parse stage regressed**. The units' Python-shaped lines are arriving without a `level` label — the observability node's `zcrypto-mon-unlevelled-log-lines` pages them beside it — which means the `stage.regex` line-shape no longer matches what the CLI emits, or the container selector or label scheme changed. `zcrypto-ops-error-logs` now reads 0 = healthy forever for those units — that is the fault this rule exists to catch.
- **`log-pipeline-dead` too** ⇒ **Alloy itself** is dead or cannot reach Loki (no count command: a reading of the live host, which the tree does not hold). Check whether metrics still flow (`node_load1{host="ops"}` freshness); if they are gone as well, `zcrypto-alloy-dark-ops` owns it.
- **`poller-log-dead` alone** ⇒ the poller's own ship path. The Alloy-side rules say nothing about it and never could (no count command: the three Alloy-side exprs in `infra/grafana/alerts.yaml` select no `liquidations` stream).
- **All four** ⇒ the host or its egress, not any one component (no count command: a reading of the live host, which the tree does not hold).
- **The staleness rules firing alongside** (`zcrypto-ops-archive-pull-stalled`, `zcrypto-ops-verified-replay-stale`, …) ⇒ the units are genuinely not running, and the log plane is reporting that correctly.

**What goes blind while any of these fire.** `zcrypto-ops-error-logs` reads exactly these streams, so it is blind with them. For the liquidations poller it is the *only* failure signal of any kind: the poller flips no exit-code metric.

**The margin on `log-pipeline-dead` is thin by design.** Read a low count on that stream as a reason to look, not as headroom.

**`log-pipeline-dead` is structurally blind to a journal-transport-only death** (Alloy alive, its own stream flowing, the journal reader wedged) — that is exactly why `journal-transport-dead` exists beside it.

### What to do

**First, on any of the four:** `ssh hp`, then `sudo docker ps --filter name=grafana-alloy` and
`sudo docker inspect grafana-alloy --format '{{.State.Status}} {{.RestartCount}} {{.State.OOMKilled}}'`
— **scoped fields only**: this container's environment holds the Loki push credentials, so never `'{{json .Config}}'`, never `.Config.Env`, never `docker exec … env`, never `docker compose config`.

**For `log-pipeline-dead` (Alloy's own stream):**

1. `sudo docker logs grafana-alloy --since 6h 2>&1 | tail -50` — Alloy is quiet but never silent while alive (no count command: upstream Alloy's behaviour, measured in `zcrypto-ops-log-pipeline-dead`'s summary), so an **empty** tail is itself the finding.
2. `sudo journalctl CONTAINER_NAME=grafana-alloy --since -6h --no-pager | wc -l` — print the count. A non-zero count here with nothing in Loki isolates the fault to `loki.write`, not to the journal. **Run it with `sudo`**: unprivileged `journalctl` prints a you-cannot-see-system-messages hint on stderr and `-- No entries --` below it on stdout (no count command: the hint is the upstream `journalctl` binary's own output), and that empty result is a permissions artifact, not an idle unit.
3. `sudo docker logs grafana-alloy --since 1h 2>&1 | grep -i 'loki\|remote'` for the push error.

**For `journal-transport-dead` (the reader):**

1. **Read the journal, and prove you read something**: `sudo journalctl -u zcrypto-archive-pull.service --since -2h --no-pager | wc -l` first, then the same without `wc`. `-- No entries --` **with** the you-cannot-see-system-messages hint (no count command: the hint is the upstream `journalctl` binary's own output) means the `sudo` did not take — a permissions artifact, not an idle unit. `-- No entries --` **without** it is an empty window, and that has two causes: with the staleness rules firing alongside the unit is genuinely not running and they own it, not this one; without them the unit may be running under a name this command is not asking for, so continue to step 4 rather than stopping here. Do not add `-q` — it silences the hint and with it the discriminator. No output at all is the command itself failing: `journalctl` exits non-zero and says why on stderr, while `wc` still prints 0 and the pipeline's status is `wc`'s.
2. Is the journal persistent and inside the mount? `ls -ld /var/log/journal /var/log/journal/$(cat /etc/machine-id)` and `ls /run/log/journal`. A populated `/run/log/journal` with an empty `/var/log/journal` means journald flipped to **volatile** storage, which is outside the container's bind mount — Alloy then tails an empty directory forever, with no error. Check `grep -rE '^Storage=' /etc/systemd/journald.conf /etc/systemd/journald.conf.d/ 2>/dev/null`.
3. Is the gid still right? `getent group systemd-journal` against `grep -A3 group_add /etc/zcrypto-ops/alloy/compose.yaml`. Journal files are `root:systemd-journal` 0640 and the container runs as the non-root `zcrypto-alloy` user, so it needs the host's **numeric** systemd-journal gid, which the role derives at converge time — it drifts after an OS reinstall. A converge re-derives it.
4. Did a unit get renamed? `systemctl list-units 'zcrypto-*.service' --all` against the keep-regex in `infra/ansible/roles/ops/files/config.alloy`, read from the file itself (`grep -n 'zcrypto-(' infra/ansible/roles/ops/files/config.alloy`) — the glob matches more units than the regex keeps, so a unit missing from the regex is not by itself a rename. A rename must touch that regex in the same change or its lines stop being kept.
5. `sudo docker logs grafana-alloy --since 1h 2>&1 | grep -i journal` for the reader's own errors.

**For `unit-parse-dead` (the level label):**

1. Query Loki **without** the level filter: `{host="ops", container="zcrypto-archive-pull"}` over the last 2 h. Lines present but carrying no `level` ⇒ the parse stage. No lines at all ⇒ this is the transport, above.
2. Compare a raw line against the regex: `sudo journalctl -u zcrypto-panel-materialize.service -n 3 -o cat`, against the `stage.regex` under `loki.process "parse"` in `infra/ansible/roles/ops/files/config.alloy`. The shape must be `YYYY-MM-DD HH:MM:SS,mmm` then an upper-case level then the message.
3. Check what moved: `git log -5 -- cli/logging infra/ansible/roles/ops/files/config.alloy`. A logging-format change in `cli/` breaks this stage silently, which is precisely the regression this rule was added for.
4. Unparsed lines keep their journal capture time (`action_on_failure = "skip"`): a Python-shaped line the regex misses arrives with no `level`; the scripts' echoes are levelled or dropped by their own shape, outside this rule's count.

**For `poller-log-dead` (the direct-ship path):**

1. `sudo docker ps -a --filter name=zcrypto-ops-liquidations` and
   `sudo docker inspect zcrypto-ops-liquidations --format '{{.State.Status}} {{.RestartCount}} {{json .Config.Entrypoint}}'`
   — the entrypoint must include `--ship-logs`. It is omitted at render time when the node's `logship` password, `mon_ingest_logship_password`, is undefined, and the container then starts normally on stdout only. **Inspect the entrypoint, never `.Config.Env`.** (set: the non-comment lines of the non-Markdown files under `infra/`, `.claude/`, `cli/` — the roles, templates, units, hooks and scripts a command runs from — with the counter itself excluded; the Markdown runbooks and skills, where the form appears as the prohibition's own text, are outside it; count: `infra/scripts/count-list.sh engine-env-forms-invoked`; for the stdout-only shape, no count command: `infra/ansible/roles/ops/templates/compose.yaml.j2` renders `--ship-logs` only under the node's `logship` password, `mon_ingest_logship_password`)
2. Separate "poller dead" from "ship path dead" **before** touching anything: `uv run python infra/scripts/grafana-query.py 'zcrypto_liquidations_last_success_timestamp_seconds{host="ops"}'` — a fresh timestamp means the recorder is recording and only its logs are missing (no count command: a reading of the live gauge, which the tree does not hold).
3. `sudo docker logs zcrypto-ops-liquidations --since 1h 2>&1 | tail` — lines here and nothing in Loki, read with `--loki`, ⇒ ship path; read `zcrypto_logship_dropped_lines_total{host="ops"}` and the logship section above.
4. Restart: `cd /etc/zcrypto-ops && sudo docker compose up -d liquidations`. A rotation of the node's `logship` password, `mon_ingest_logship_password`, additionally needs the ops converge that re-renders `/etc/zcrypto-ops/logship-secrets.env` from it, [`mon.md#mon-secrets`](mon.md#mon-secrets) step 4's poller form, because `env_file` is read at container create.

**Restarting Alloy** — `sudo docker restart grafana-alloy`. A recreate, for an absent container or a changed env or cap, is the host's converge: `infra/ansible/scripts/converge.sh site.yml --limit zcrypto-ops --tags alloy -e ops_alloy_digest=<the fleet's>`, the fleet's being `alloy_image_digest` in `infra/ansible/group_vars/observed/alloy.yml`, or while ops is held the digest `infra/ansible/host_vars/zcrypto-ops/alloy.yml` names. **A `config.alloy` edit is an attended converge, not a host edit**: load `.claude/skills/zcrypto-bump-alloy/SKILL.md`, which carries the digest-drift assert and refuses an ordinary converge after a config change.

**Verify by positive trace.** Re-run the failing rule's own Loki query and require lines, not an absence of alerts: Alloy logs on start, so `{host="ops", container="alloy", level=~".+"}` should return within minutes of a restart; the unit streams return at the next `:12`/`:42` archive-pull tick or the next panel run. `bash infra/scripts/ops-postverify.sh` bundles the ops-side checks in one command. An empty filtered query is never a zero — validate the filter before trusting its emptiness. Note in the incident record that the journal reader's `max_age = 48h` bounds what backfills: anything older than 48 h is permanently gone.

### Retire when

All four uids — `zcrypto-ops-log-pipeline-dead`, `-poller-log-dead`, `-unit-parse-dead`, `-journal-transport-dead` — are absent from `infra/grafana/alerts.yaml`; or, per rule, `loki.source.journal "zcrypto_units"` leaves `infra/ansible/roles/ops/files/config.alloy` (transport), the `{container=~"zcrypto-.*"}` `stage.match` leaves it (parse), the `{container="alloy"}` `stage.match` leaves it (pipeline), and `infra/ansible/roles/ops/templates/compose.yaml.j2` no longer renders `ZCRYPTO_LOG_SERVICE: liquidations` (poller).

______________________________________________________________________

<a name="zcrypto-hcio-watchdog"></a>

## zcrypto-hcio-watchdog — ALERT

### What you are seeing

A **critical** Grafana alert, `Fleet · dead-man watchdog (check down, or the service dark)`: `max(hc_checks_down_total) or on() vector(999)` above 0, held 5 minutes.

**The value is the diagnosis, and there are only two readings:**

- **1 to N** — that many checks on the dead-man service are DOWN right now.
- **999** — Grafana has no reading from the dead-man service at all. The scrape returned nothing, so the fallback supplied 999. This is not "999 checks down"; it is "the watchdog's own eyes went dark".

Panel 103 on the `zcrypto-fleet` board shows the same number, and `hc_check_up` names which check.

`noDataState` and `execErrState` are both `Alerting`. The 5-minute hold rides out a scrape blip; the checks' own grace periods already buffer check lateness, so a `down` here is post-grace and real.

### What it means

**The dead-men are a separate failure domain from the Grafana that pages, deliberately** — they run on the dead-man service, `https://zcrypto-hc.zhaow.me`, on its own node `zcrypto-hc`, and merging them would let one outage take out alerting and dead-mans together. This rule is the Grafana half of a mutual watchdog. The other half is the ops `zcrypto-grafana-watchdog` timer, which probes the observability node's `https://zcrypto-mon.zhaow.me/api/health` every 5 minutes, pings its check only on success and pings `/fail` on probe failure, so a dead Grafana pages through the service instead. The same timer probes the service's status endpoint too, and with both dark it posts to Slack itself: [`#both-nodes-dark`](observability.md#both-nodes-dark).

**A `/fail` page inside an announced stop of the observability node is that stop's.** Each procedure that stops the node's Grafana, its edge or the node itself announces the page in the main channel beforehand ([`mon.md`](mon.md)'s header); the check comes back at the first probe after the stop ends.

**Value 1–N**: a dead-man fired in the other domain — a pinger stopped, or a job's own gate deliberately withheld its ping. The service should have paged Slack itself; **this Grafana page is redundant on purpose**, so that a broken service→Slack path cannot hide the event. Which check is down is the entire content of the page.

**Value 999**: the ops Alloy's scrape of the dead-man service failed — ops Alloy down (then `zcrypto-alloy-dark-ops` is firing too), the read-only key revoked or rotated, or the service unreachable from the ops node, the service or its node being down among the causes. No check is known to be down, and **none is known to be up either**: every dead-man is unobserved from Grafana's side until this clears. While the service itself is up its own notifications still work, so the domain is degraded, not gone; while it is down no check pages, and this page is the one that does.

**The dead-man map.** `tests/fixtures/healthchecks_descriptions.json` records each check by name and tags — a snapshot `infra/scripts/hc-provision.py fixture` fetches from the service's listing through the read-only key, so a rename does not reach it until it is re-fetched. Use the tags to identify a row, then the runbook column for the daemon that owns it; where a check's `description` on the service and its row disagree, the row holds.

| node tag | application tag | what pings it | ping is withheld when | section owning the daemon |
| -- | -- | -- | -- | -- |
| `capture` | `capture-daemon` | the capture daemon on `zcrypto` (`HEALTHCHECK_URL`, every 60 s) | the WS is disconnected, **any** pair has an open gap, the disk watermark is breached, or the disk probe is unmeasurable | `capture.md#zcrypto-capture-all-streams-silent` and `capture.md#zcrypto-capture-stream-silent` |
| `capture-redundant` | `capture-daemon` | the same daemon on `zcrypto-red` | as above | `capture.md#zcrypto-capture-all-streams-silent` and `capture.md#zcrypto-capture-stream-silent` |
| `engine` | `engine-shadow` (check `zcrypto-engine-shadow`) | the engine cycle on `zcrypto` — pings on a completed cycle, pings `/fail` on a failed one | a cycle raised before either ping, so the check goes stale with **no** preceding `/fail` — read that as "the node is up but a cycle raised" | `engine.md#zcrypto-engine-cycle-stale` |
| `nas` | `gate-verify` (check `zcrypto-gate-verify`) | `gate-export` on the NAS — GET on a clean gate, GET `<url>/fail` otherwise | the gate is unclean or the export did not run | `gate.md#zcrypto-gate-exporter-stale` |
| `ops` | `archive-pull` | the half-hourly overlay-writer unit, on rc 0 — **gate skips ping too**, so it reads this unit's liveness | the run failed | `ops-node.md#zcrypto-ops-archive-pull-stalled` |
| `ops` | `panel` | the panel-materialize unit | the run did not complete cleanly | `ops-node.md#zcrypto-ops-panel-exit-nonzero` |
| `ops` | `verify-replay` | the nightly canonical-archive sweep | the run produced no summary — **withheld independently of both Grafana rules for that timer** | `ops.md#zcrypto-ops-verify-replay-run-broken` |
| `ops` | `verified-replay` | the verified-replay unit | the run did not reach its clean-exit ping | `ops-node.md#zcrypto-ops-verified-replay-stale` |
| `ops` | `vintage-record` (check `zcrypto-vintage-record`) | the free-source vintage recorder's unit, ticking at 07:37 and 19:37 UTC; pings when a tick was published, whichever of its sources failed; 90000 s timeout / 21600 s grace | the recorder stopped, crashed before publishing, or could not start its container; it goes down about 31 h after the last published tick, after Grafana's 25 h rule, so it is the page that still comes when Grafana is dark | `ops-node.md#zcrypto-ops-vintage-not-recorded` |
| `ops` | `liquidations` | the poller (`LIQUIDATIONS_HEALTHCHECK_URL`) | not cycling, watermark breached, or a sweep left an hour unwritten | `observability.md#zcrypto-ops-poller-log-dead` |
| `ops` | `grafana-watchdog` | the ops timer probing both nodes every 5 min, the observability node's Grafana and the service's status endpoint; pings on the Grafana's success, `/fail` on its failure; 600 s timeout / 600 s grace | Grafana is unreachable from ops, **or** the pinger itself died (then it pages by staleness) | this section |
| `mon` | `selfcheck` (check `zcrypto-mon`) | the observability node's self-check timer, every 5 min; pings when the node's rules were evaluated within 60 s, a fleet host has a fresh sample on the node, and Loki is ready; 600 s timeout / 600 s grace | rule evaluation stale, no fleet sample fresh, Loki not ready — **or** the node is dead (then it pages by staleness) | `mon.md#mon-dark` |
| `hc` | `selfcheck` (check `zcrypto-hc`) | the dead-man node's self-check timer, every 5 min; pings when the service's status endpoint answers `OK`, and the service answers that ping only once it has stored it; 600 s timeout / 600 s grace | the service's web process or its database failing — **or** the node is dead, when this check cannot page and this rule's `999` does | `hc.md#hc-dark` |

**There is no dead-man check for the NAS archive-pull loop.** Nothing in the repo pings one — the NAS's only dead-man check is the gate one above. That pull loop's liveness is Grafana-only, through `nas.md#zcrypto-nas-archive-pull-stalled`, so a Grafana outage leaves it unwatched. Treat that as a known asymmetry, not as a check you have failed to find.

**A withheld ping is not always a broken daemon.** Several of the rows above withhold deliberately when the work was unsafe to certify — that is the design, and the daemon may be perfectly alive. Read the owning section before concluding anything died.

### What to do

1. **Name the check and read the value**:
   `uv run python infra/scripts/grafana-query.py 'hc_check_up' 'hc_checks_down_total'`
   Rows where `hc_check_up` is 0 are the down checks. `(no series)` here is the 999 case, not a clean bill; a read that fails to connect is the node's edge, which step 4's first read takes.
2. **Value 1–N** ⇒ open the dead-man service, `https://zcrypto-hc.zhaow.me`, and read that check's **last ping time and its last event**. A received `/fail` and a plain silence mean different things — the engine row above is the clearest example. Then go to the owning section in the map, and treat this Grafana page as the redundant copy it is.
3. **`zcrypto-grafana-watchdog` DOWN while you are reading this page in Grafana** means the ops pinger, its probe of the node's Grafana or its ping to the dead-man service failed, and the unit's journal read against step 2's last event says which: `ssh hp`, `systemctl status zcrypto-grafana-watchdog.timer --no-pager`, then `sudo journalctl -u zcrypto-grafana-watchdog.service --since '<YYYY-MM-DD HH:MM> UTC' --no-pager`. The service ends successful whether the probe passed or failed, so its exit status tells nothing; curl's own error line, one per attempt, is the read. The three curls — the node's probe, the service's status probe, then the ping — write to this journal, and a `(22)` or `(28)` line names no host, so the check's last event says whose it is:
   - **A received `/fail`** — the ping landed, so the service answers and that run's lines are the node's probe's:
     - `curl: (22) The requested URL returned error: 404`, or a 5xx (`502` from the edge), is the node's Caddy answering ops with Grafana not behind it — the dead-man service's page is true, and inside an announced stop it is that stop's; otherwise [`mon.md#mon-dark`](mon.md#mon-dark).
     - `curl: (28)` is a timeout — reachability, the route from ops to the node: step 1 of [`#grafana-dark`](observability.md#grafana-dark) runs the watchdog's probe from ops and from the workstation, which separates ops' egress from the node's edge.
   - **Silence, with `(22)` or `(28)` lines** — the ping to the dead-man service is not landing, and that, not Grafana, is why the check went down, the service's status probe failing beside it where the service is the fault; once it lands, the next run's event says whether the probe passes. A `404` is the ping URL naming no check the service knows: `ops_grafana_watchdog_healthcheck_url` in `infra/ansible/host_vars/zcrypto-ops/vars.yml` renders it from the project's ping key, `hc_ping_key` in `group_vars/observed/vault.yml`, and the slug `zcrypto-grafana-watchdog`, so a revoked or rotated key, or the check missing on the service; a 5xx or a `(28)` is the service or ops' route to it, which step 4's `curl -fsS -m 10 -o /dev/null -w '%{http_code}\n' https://zcrypto-hc.zhaow.me/api/v3/status/` from ops separates.
   - **`curl: (6) Could not resolve host: <name>`, on either route,** names its host and is ops' own resolver, not Grafana. Lines within minutes of the last boot (`uptime -s`, in the local time the journal prints) are the gap before dhcpcd's lease writes a nameserver into `/etc/resolv.conf` — the gap the docker drop-in `zcrypto-wait-for-resolver` holds the containers through; this service does not wait it out, and the lines stop by themselves. Lines away from a boot, while `grep '^nameserver' /etc/resolv.conf` prints nameservers, are ops' upstream DNS failing, not that gap.
4. **Value 999** ⇒ the first read is the one [`engine.md#zcrypto-engine-dark-with-exposure`](engine.md#zcrypto-engine-dark-with-exposure) step 1 opens with, since an edge or certificate fault on the observability node takes this rule to `999`; once the edge reads clear, `ssh hp`, then `sudo docker ps --format '{{.Names}} {{.Status}}' | grep alloy`, and the scrape's last error from Alloy's component page, `curl -s http://127.0.0.1:12345/api/v0/web/components/prometheus.scrape.healthchecks | grep -o '"last_error"[^}]*}'`: Alloy logs a failed scrape at debug, below the info level it runs at, so its log holds no line for it. The error carries the service's answer, `server returned HTTP status <code>`, one of four. **`401`** — no bearer token reached the service, and two reads say why. `sudo docker inspect grafana-alloy --format '{{.State.StartedAt}}'` reading earlier than `sudo date -u -r /etc/zcrypto-ops/alloy/alloy-secrets.env +%FT%TZ` is a container started before the file gained `HC_READONLY_KEY`, so the recreate below did not take; the key itself is fine and nothing is rotated: the role's own recreate, `cd /etc/zcrypto-ops/alloy && sudo docker compose -f compose.yaml up -d --force-recreate`, attended, applies the file. Reading later, it is the file that lacks the key, which `sudo grep -c '^HC_READONLY_KEY=.' /etc/zcrypto-ops/alloy/alloy-secrets.env` printing `0` confirms without printing the key: ops' `--tags alloy` converge below, with nothing re-vaulted, renders it and recreates Alloy on it. **`400`** — the key is not 32 characters, a malformed vault value. **`403`** — the key is not a read-only key the service holds: revoked or rotated. **`404`** — the key and the path's uuid, `hc_project_uuid` in `group_vars/observed/vars.yml`, are two projects': the project's settings page shows both, and the one that differs is corrected. The key is held once, `hc_readonly_api_key` in `group_vars/observed/vault.yml`. Re-vaulted there by `hc.md#hc-keys` on a `400` or a `403`, or corrected on a `404`, it reaches this host at ops' `--tags alloy` converge with the fleet's digest, `infra/ansible/scripts/converge.sh site.yml --limit zcrypto-ops --tags alloy -e ops_alloy_digest=<the fleet's>` — `alloy_image_digest` in `infra/ansible/group_vars/observed/alloy.yml`, or while ops is held the digest `infra/ansible/host_vars/zcrypto-ops/alloy.yml` names — which is attended, outside a Kraken maintenance window (`.claude/rules/fleet-deploys.md`): its role re-renders `alloy-secrets.env` and, the file having changed, recreates Alloy on it, since a reload keeps the environment the process started with, the recreate proven by that `StartedAt` moving. `infra/scripts/ops-daily.py` picks the key up on its next run. A timeout or DNS error is egress from ops: `curl -fsS -m 10 -o /dev/null -w '%{http_code}\n' https://zcrypto-hc.zhaow.me/api/v3/status/` from the ops node prints `200` while the service answers, which separates the service being down from ops being unable to reach it. Never print the container environment to find the key (CLAUDE.md § Secrets) (set: the non-comment lines of the non-Markdown files under `infra/`, `.claude/`, `cli/` — the roles, templates, units, hooks and scripts a command runs from — with the counter itself excluded; the Markdown runbooks and skills, where the form appears as the prohibition's own text, are outside it; count: `infra/scripts/count-list.sh engine-env-forms-invoked`; for the key's copies on a host, set: the non-comment lines of `infra/ansible/roles/` but `roles/ops/templates/alloy-secrets.env.j2`, the key's one render; count: `infra/scripts/count-list.sh hc-readonly-key-in-a-role`).
5. **Never silence this rule to stop the double-page.** (no count command: a Grafana silence leaves no trace in the tree) The double is the design: the dead-man service's own notification may be the broken half. Silence the check's own cause instead.
6. **Confirm by value:** `hc_checks_down_total` reads 0 **and** every `hc_check_up` reads 1 (no count command: a reading of the live gauges, which the tree does not hold). An empty result is a FAIL — it is the 999 state again, not a green fleet. **A check never pinged reads 1 as an up one does**, so the value does not show a pinger alive: `uv run python infra/scripts/hc-provision.py status` prints each check's status, ping count and last ping, and the check this page named reads `moved` there, its last ping after the fix.

### Retire when

`zcrypto-hcio-watchdog` is absent from `infra/grafana/alerts.yaml`, or `prometheus.scrape "healthchecks"` is absent from `infra/ansible/roles/ops/files/config.alloy` — at which point `hc_checks_down_total` is no longer collected and the rule can only read its own fallback.

______________________________________________________________________

<a name="grafana-dark"></a>

## grafana-dark — PROCEDURE: while the Grafana that pages is down

### What you are seeing

The observability node's Grafana is unreadable — the boards, the alert rules, and `infra/scripts/grafana-query.py` with them. **Every other section in this file ends in a verify-by-value through the stack that is gone**, and so does `infra/scripts/ops-postverify.sh`, whose every check is a `grafana-query.py` call. Nothing on this page asks you to read a dashboard.

**No Grafana alert can tell you this** — a rule cannot page about the system that evaluates it. What tells you is the dead-man service's half of the mutual watchdog, `zcrypto-grafana-watchdog`, beside the node's own check, `zcrypto-mon` ([`mon.md#mon-dark`](mon.md#mon-dark)), and **which of the watchdog's two routes you got is the first fact of the incident**:

- **A `/fail` on the check** ⇒ the ops timer ran and its probe of `https://zcrypto-mon.zhaow.me/api/health` (`ops_grafana_watchdog_probe_url`, `infra/ansible/roles/ops/defaults/main.yml`) failed. The dead-man service moves a check down on receipt of a `/fail`, so no `timeout` + `grace` term applies. The pinger is alive and Grafana is not reachable from ops — this page, unless an announced stop of the node explains it ([`#zcrypto-hcio-watchdog`](observability.md#zcrypto-hcio-watchdog)).
- **Silence** ⇒ nothing pinged at all, and the check went down on staleness at its own `timeout` 600 s + `grace` 600 s = 20 min from its last ping. The timer fires `OnCalendar=*:0/5:41`, so silence is the ops host or the timer, **not** Grafana: work [`observability.md#zcrypto-hcio-watchdog`](observability.md#zcrypto-hcio-watchdog) instead and leave this page.

**Re-read those two check settings from the dead-man service** — they are settings on its checks and this file does not change when one does.

**Time from the outage to the phone differs by route.** The readings live in [`docs/reference/drill-log.md`](../../docs/reference/drill-log.md)'s `C′` and `C′-fail` entries, and the procedure is [`drills-telemetry.md#drill-c-prime`](drills-telemetry.md#drill-c-prime). Staleness route (the prober dies): the `zcrypto-grafana-watchdog` check pages natively at its own `timeout 600 + grace 600`, measured from its LAST CLEAN PING and not from the outage — the two anchors differ, so quote the anchor with the number. That notice travels the dead-man service's own Slack integration, the domain that survives Grafana being dark; the Grafana rule `zcrypto-hcio-watchdog` follows separately and later. `/fail` route (Grafana unreachable from ops): a `/fail` is an immediate down transition, so no `timeout` + `grace` term applies and the number is notification latency alone, but the probe runs `OnCalendar=*:0/5:41`, so add up to one 5 min period from the outage itself. On that route `hc_check_up` moves only when the ops Alloy next scrapes the dead-man service (`prometheus.scrape "healthchecks"`, `scrape_interval = "60s"`), so a responder watching Grafana can still read green after the page has fired: time it from the device, never from the metric. Neither route bounds what a node outage LOSES — that is the dark-destination paragraph below.

### What it means

**The live trade path runs unwatched.** The engine keeps cycling and, if armed, keeps submitting. `zcrypto-engine-dark-with-exposure` — the one rule that pages on an open position while the engine is not reporting — is a Grafana rule and cannot fire; [`engine.md#zcrypto-engine-dark-with-exposure`](engine.md#zcrypto-engine-dark-with-exposure) is unreachable as a signal for the duration. Its cover is the engine's own dead-man check, `zcrypto-engine-shadow`, which pages a stopped cycle by itself, and your hand read until the node is back. **Its two halves come apart on the host and no single command replaces it**: `exec-status` answers the gate half, and whether money is exposed is read out of the engine's own journal — step 3 below.

**Nothing else stops either.** Capture keeps capturing, the ops timers keep running, the archive keeps filling. What is gone is every Grafana instrument at once — including both Grafana-side watchdogs: `zcrypto-hcio-watchdog` cannot report a dead-man being down, and `zcrypto-alloy-dark-*` cannot report a shipper going dark.

**There is no Grafana green to read.** Absence of pages is not an all-clear here, for the whole outage.

**The dead-man domain is what is left standing, and that is its entire reason to exist.** The checks reach the phone through the dead-man service's own Slack integration, which no Grafana notification template touches. They watch **liveness** and nothing else — no thresholds, no rates, no log content. Which check watches which daemon, and what each one withholds its ping for, is [`observability.md#zcrypto-hcio-watchdog`](observability.md#zcrypto-hcio-watchdog). With the dead-man node dark too, no check pages either: [`#both-nodes-dark`](observability.md#both-nodes-dark).

**Two holes in that cover, named so you do not assume it is total**: the NAS archive-pull loop has no check at all (that map records the asymmetry), and no check reads a position, a resting order or the execution gate — the engine's check pings on a completed *cycle*.

**What a node outage loses permanently, per plane** — a stopped shipper and a dark destination lose opposite planes, so this statement carries two halves, each with its drill.

**MEASURED — a stopped shipper** (drill C, both halves; entries in [`docs/reference/drill-log.md`](../../docs/reference/drill-log.md)). **The metrics plane is lost outright and nothing recovers it**: nothing was scraped, so there is no buffer to replay from. **A metrics dashboard read across an Alloy outage shows a hole, not a healthy flat line** — treat a flat trace over a known outage as absent, never as steady. **The logs plane replays from the journal positions file under `max_age`**, but only what was written to the shipped journal while the shipper was down, which is a property of the host's workload rather than of Alloy: on ops, whose timer units log through the hold, the replay was complete; on the capture secondary it recovered nothing, so do not generalise the ops result to a host that writes nothing to the journal. On return, split in-window lines by WHERE IN THE WINDOW they fall: a bulk count can exceed the pre-outage baseline and contain no replay at all, a shutdown burst at the stop second is not recovery, and direct-shipped lines were never lost. Alloy's own `msg="Done replaying WAL"` attests to the remote_write WAL replaying **scraped-but-unsent** samples, so a stopped shipper has none — that line speaks to the case below, never to this one.

**MEASURED — a dark destination** (drill W2, its figure in [`mon.md#mon-dark`](mon.md#mon-dark)). The planes swap. `prometheus.remote_write "grafana"` keeps a WAL, so metrics scraped while the node is unreachable are buffered, up to eight hours, and re-sent on recovery. `loki.write "mon"` declares **no `wal` block at all**: a batch is retried about ten times, some seven minutes, then dropped and counted, and nothing recovers it.

**The direct-shipped daemon logs are on neither of those planes.** The capture daemon, the engine and the liquidations poller push to the node's Loki themselves: what they lose in an outage is bounded by `ship.py`'s ring and counted by `zcrypto_logship_dropped_lines_total` — read that counter's level on return, not the shipper's Alloy.

### What to do

1. **Confirm the node is dark rather than unreachable from one place.** Run the watchdog's own probe twice — once on ops (`ssh hp`) and once from the workstation — with the watchdog's own flags: `curl -fsS -m 20 --retry 2 --retry-delay 5 -o /dev/null -w '%{http_code}\n' https://zcrypto-mon.zhaow.me/api/health`. **Do not shorten the timeout or drop the retries.** The check is pinged green on anything this command accepts (`grafana-watchdog.sh.j2`), so a less patient probe can fail against a Grafana the watchdog is still calling healthy, and you would read a degraded stack as a dark one. Failing from both is the outage, and [`mon.md#mon-dark`](mon.md#mon-dark) brings the node back while this page carries the reads. Failing from ops alone is ops egress with Grafana healthy — a fault in the watchdog's route, and this is the wrong page for it.

2. **Read the dead-man domain directly — a read that never passes through Grafana.** `uv run python infra/scripts/ops-daily.py report --since 24h`: its dead-man half fetches `https://zcrypto-hc.zhaow.me/api/v3/checks/` with the vaulted read-only key (`hc_readonly_api_key`, `group_vars/observed/vault.yml`) and is unaffected. **Expect exit 2 and a `## Sources that could not be read` block naming the Grafana ones** — that is the outage being reported, not a fleet finding, and every part of the report not read through Grafana still stands. **Its `## Dead-men` line prints how many checks were read, never which are down** (no count command: all three describe `infra/scripts/ops_daily.py`'s `read_deadmen` and `Report.markdown`): for the names, statuses and last ping times, open the dead-man service, `https://zcrypto-hc.zhaow.me`, itself.

3. **Then read each host by hand.** Every command here is host-local and needs no telemetry stack — except `exec-status`, whose gate re-reads Kraken's public status endpoint on every evaluate, so a `venue_not_online` reason carrying `venue_status=unreachable` is a transport failure on that path — this host's egress or Kraken's endpoint, not a state Kraken published (no count command: `cli/engine/venue.py`'s `read_system_status` is this step's one outbound call):

   - **Capture primary** — `ssh zcrypto`, then `sudo docker ps --format '{{.Names}} {{.Status}}'`, `sudo docker logs zcrypto-capture --since 1h`, and the read that proves it is really writing: `sudo find /var/lib/zcrypto-capture -name '*.parquet' -mmin -3 | wc -l` > 0.
   - **Capture secondary** — `ssh red`, the same three.
   - **Engine**, on the primary — **the gate**: `sudo docker exec zcrypto-engine zcrypto engine exec-status`, the only place, besides `probe-plan --check`, the gate's `reasons` and the two arming keys are visible separately, re-evaluated on the spot (no count command: `cli/engine/command.py`'s `_echo_gate_verdict` has those two callers). It prints `level`, `reasons` and the gate's inputs and **nothing else — no position, no resting order**, so it answers half of the dark position alert and must not be read as answering the other.
   - **Engine**, on the primary — **the exposure** as the engine last journaled it, which is on disk and not in any command's output. [`engine-procedures.md#engine-probe-window`](engine-procedures.md#engine-probe-window) carries both reads whole — use them rather than retyping one. Two things to carry into the read: the position it reads is the record `zcrypto_exec_position` is seeded from at startup, which the seed carries forward through the engine's fills the exec records stamp after it and the engine's first tick then settles from Kraken's own positions and balances, so the record plus those fills is the dark alert's own number until that read, and Kraken's positions and balances pages are the number after it — a hand settle's lot, or a position closed by hand, is on those pages and in no record — and `<HH>` is the 4-hourly cycle boundary (00/04/08/12/16/20 UTC), never the wall-clock hour (no count command: no entry scans the engine's echoes; `_boundary` in `cli/engine/executor.py` floors the hour each record is filed under). Then `sudo docker logs zcrypto-engine --since 1h` for the cycle.
   - **Ops** — `ssh hp`, then `sudo docker ps --format '{{.Names}} {{.Status}}'` and `sudo systemctl list-timers 'zcrypto-*' --all --no-pager` for each unit's last and next run. **Not `ops-postverify.sh`**: every check in it will read FAIL because the query behind it cannot run (no count command: `infra/scripts/ops-postverify.sh`'s `check()` sends each one through `$QUERY`), and a FAIL there would be read as a fleet fault.
   - **NAS** — `ssh nas`, then `sudo /usr/local/bin/docker logs zcrypto-archive-pull --since 1h`. `docker` is off the non-interactive ssh PATH on that host, so the absolute path is not optional.

4. **Change nothing you cannot verify.** (no count command: nothing in the tree records a Grafana outage's span) A converge, a re-pin, a restart or a prune each end in a verify-by-value that this outage has taken away, and `.claude/rules/fleet-deploys.md` requires that verification. Unless a read above found a real fault, the action is to wait — and to write what you read into the incident record, because none of it is recoverable from Grafana afterwards.

5. **On return, re-verify by VALUE what nothing evaluated.** No rule ran while the stack was dark, so a rule reading Normal now is reporting on the evaluation it has just done and on nothing that happened during the outage. **Do not read the metrics plane's replay as cover**: `prometheus.remote_write` does refill its WAL's worth of samples, so a window-reading rule can still see an event that fits inside both the WAL's retention and the rule's own window — but a longer outage overruns the first, `loki.write` has no WAL to replay at all, and a condition that both arose and cleared inside the gap was evaluated by nothing either way. The rules reading a *change* across a window are where such an event leaves no trace afterwards: `grep -nE 'delta\(|increase\(|resets\(' infra/grafana/alerts.yaml` names every rule of that shape except those built on `changes()` (no count command: the grep is the enumeration; no entry counts the `changes()` rules it misses). Read each subject's level rather than the rule's state, starting with the ones whose miss is permanent:

   - `zcrypto-reconcile-residual-gap` — permanent, unrecoverable L2 loss, the highest-severity rule in the system. Its authority is the ops ledger, which never went dark (no count command: the ledger is a file on the ops host, which a node outage does not reach): `ssh hp "sudo cat /var/lib/zcrypto-ops/capture-reconciled/reconcile-ledger.jsonl"`.
   - `zcrypto-gate-mismatch` and `zcrypto-gate-streak-reset` — the go-live gate's own evidence; a mismatch or a streak reset inside the gap shows in the counter's level and in no page.
   - `zcrypto-ops-verify-replay-new-breakage` and `zcrypto-ops-verify-replay-backlog-stuck` — read `ops_verify_replay_failed_hours` and `ops_verify_replay_pending_hours` as levels; a `delta()` over a window wider than a day says nothing about where inside it the step happened.
   - `zcrypto-nas-archive-pull-stalled`, `zcrypto-ops-unit-parse-dead` and `zcrypto-ops-journal-transport-dead` — they count log lines over 3 h and 26 h, and a line the outage dropped is in neither window, so a lost `pull complete` line can hold a page after the source has recovered. Read the source: `sudo /usr/local/bin/docker logs zcrypto-archive-pull --since 4h` on the NAS, `sudo journalctl -u zcrypto-archive-pull.service --since -26h --no-pager` on ops.

6. **A page arriving on the way back is not proof of an event during the gap.** A first-sample rule can fire spuriously on return; which ones do is what [`drills-telemetry.md#drill-c`](drills-telemetry.md#drill-c) measures on the shipper side. Read the subject by value before acting on any of them (no count command: an operator's read before acting leaves no record).

### Retire when

`infra/grafana/alerts.yaml` carries no rules, or `infra/ansible/roles/mon/tasks/main.yml` no longer exists — at which point no Grafana pages and there is no outage of it to work.

______________________________________________________________________

<a name="both-nodes-dark"></a>

## both-nodes-dark — PROCEDURE: while the observability node and the dead-man node are dark together

### What you are seeing

A message in the main channel, posted by the ops watchdog directly to the Slack webhook, from no Grafana rule and no dead-man check: `zcrypto-mon and zcrypto-hc are both dark from zcrypto-ops, N runs in a row: nothing else can page you`.

### What it means

The 5-minute watchdog on `zcrypto-ops` failed both of its probes, `https://zcrypto-mon.zhaow.me/api/health` and `https://zcrypto-hc.zhaow.me/api/v3/status/`, three runs in a row, so this is 10 to 15 min into the outage. Both nodes are Linodes behind the `zhaow.me` zone, so a Linode account problem or that zone is the likely shared cause. With both dark no rule evaluates and no check pages, so `zcrypto-engine-dark-with-exposure` is unevaluated.

**What it does not cover, plainly**: if `zcrypto-ops` or the home connection is down too, the watchdog stays silent, retries on each run, and posts when it can.

A second message says either answers again: the other, if still dark, then pages through the one that came back.

### What to do

1. **Confirm from another network**, the two URLs by hand: `curl -fsS -m 20 -o /dev/null -w '%{http_code}\n' https://zcrypto-mon.zhaow.me/api/health` and `curl -fsS -m 20 -o /dev/null -w '%{http_code}\n' https://zcrypto-hc.zhaow.me/api/v3/status/`.
2. **Read Linode's status page and the account, and the zone**: `https://status.linode.com`, each node's page in the Cloud Manager, and `dig +short zcrypto-mon.zhaow.me zcrypto-hc.zhaow.me`, which prints each node's address.
3. **Read the position and the engine by hand**, as [`#grafana-dark`](observability.md#grafana-dark) step 3 says, until a node is back.
4. **Bring back each node**: [`mon.md#mon-dark`](mon.md#mon-dark) and [`hc.md#hc-dark`](hc.md#hc-dark).

### Retire when

`BOTH_DARK_AFTER` is absent from `infra/ansible/roles/ops/templates/grafana-watchdog.sh.j2`.
