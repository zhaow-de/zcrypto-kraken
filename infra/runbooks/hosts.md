# Hosts — disk, load, reboots and the textfile transport

You are here because **an alert fired in Slack**. These are the two capture VPSes as *machines* — `zcrypto` (primary, also the trade engine) and `zcrypto-red` (secondary) — not the venue feed and not the archive. Every signal below is produced by Alloy's embedded node-exporter (`prometheus.exporter.unix` in `infra/ansible/roles/capture/files/config.alloy`): the `filesystem`, `loadavg`/`cpu` and `textfile` collectors, the last of them reading `.prom` files that small systemd oneshots write into `/var/lib/zcrypto-node-textfile`. One section, [`zcrypto-node-clock`](#zcrypto-node-clock-skew), is about the other machines — ops and the three cache nodes — whose own `config.alloy` reads a copy of the same clock exporter. The reboot and textfile-transport sections cover the ops node too, whose `host` label is `ops`.

`README.md` beside this file states what belongs in a runbook at all; an alert or a guard names a section by file and anchor, and a procedure is found by its file and heading.

**Standing constraints on everything below.** Reads on a host are fine at any hour; a **converge, an image re-pin or anything that stops the capture daemon is an attended action** — the operator's explicit word, never a 03:00 reflex, because L2 capture is unbackfillable. And **never print a container's whole environment or config on `zcrypto`** (`docker inspect … {{json .Config}}` / `.Config.Env`, `docker exec … env`, `docker compose config`): that host carries the live Kraken trade key and the Loki push password as container env. Scope every inspect to the field you need — `.State`, `.RestartCount`, `.Config.Image`, `.Mounts`.

______________________________________________________________________

<a name="zcrypto-capture-disk-low"></a>

## zcrypto-capture-disk-low — ALERT

### What you are seeing

A warning-severity Grafana alert (*Capture · spool disk low*), one instance per capture host: the **root** filesystem is below 10 % free and has been for 5 minutes. The value on the page is a **fraction, not a percent** — `0.08` means 8 % free. Dashboard: `zcrypto-fleet`, panel 301 *Filesystem free % by mountpoint*.

The rule reads `node_filesystem_avail_bytes / node_filesystem_size_bytes` at `mountpoint="/"`, because the unbackfillable L2 spool `/var/lib/zcrypto-capture` sits on the root filesystem.

### What it means

Nothing is lost yet. This is the **early** warning; the hard stop is much lower and much worse: below **1 GiB free** (`DEFAULT_MIN_FREE_BYTES` in `cli/capture/gap_monitor.py`) the daemon stops appending, every message is dropped, and `zcrypto-capture-watermark-breached` goes critical. L2 is unbackfillable and the venue serves no history, so seconds spent there are permanent.

The spool alone should not get you here: it is a bounded ring, pruned daily. Firing means either **the ring broke** or **something else is consuming the disk**. The consumers that actually exist on these hosts:

- the capture spool — `zcrypto-capture-prune` at 03:17 UTC (`Persistent=true`), deleting committed finals `<HH>.parquet` and their `.sha256` sidecars older than `capture_retention_days` (14 in `infra/ansible/roles/capture/defaults/main.yml`), and **nothing else**;
- the engine journal, **primary only** (set: the members of `infra/ansible/inventory/hosts.yml`'s `engine_host` group other than `zcrypto`; count: `infra/scripts/count-list.sh engine-hosts-besides-the-primary`) — `zcrypto-engine-journal-prune` at 01:23 UTC, day-dirs older than `engine_journal_retention_days` (60) with a keep-newest-`retention_days` floor;
- **docker image layers — the known one, and the one nothing prunes.** No role and no timer removes images, every re-pin to a new digest adds another multi-GB app image (set: the non-comment, non-Markdown lines under `infra/`, `cli/` and `.claude/` invoking `docker rmi`, `docker image rm|prune` or `docker system prune`, the script and counter excluded; count: `infra/scripts/count-list.sh image-removals-outside-the-pruner`; for the re-pins, no count command: the capture role's preflight refuses a digest the host has not pulled), and the removal path is a workstation script run at pins-update time (`docs/reference/fleet.md` § Storage topology).

### What to do

1. **Look at the filesystem.** `ssh zcrypto` (primary) or `ssh red` (secondary), then `df -h /`.
2. **Find the consumer — with `sudo`.** `sudo du -xsh /var/lib/zcrypto-capture /var/log /tmp "$(sudo docker info --format '{{.DockerRootDir}}')" 2>/dev/null | sort -h`. The `sudo` is load-bearing: the spool is `0750 zcrypto-data:zcrypto-data`, so an unprivileged `du`/`find` reads it as **empty** and you conclude the spool is innocent when it is not. Ask docker for its own root dir rather than assuming `/var/lib/docker`.
3. **Prove the prune ring is alive.** `systemctl list-timers 'zcrypto-*'`, then `journalctl -u zcrypto-capture-prune -n 3 --no-pager` and, on the primary, `journalctl -u zcrypto-engine-journal-prune -n 3 --no-pager`. `deleted=0` on a single day is normal; `deleted=0` day after day while the tree grows means the ring is broken. The capture prune publishes no metric, so there is nothing of it to read by value; the engine-journal prune also publishes `zcrypto_engine_journal_prune_deleted_days` and `zcrypto_engine_journal_prune_last_run_timestamp_seconds`, readable by value.
4. **Images dominating: use the script, never a blanket prune.** (set: the non-comment, non-Markdown lines under `infra/`, `cli/` and `.claude/` invoking `docker rmi`, `docker image rm|prune` or `docker system prune`, the script and counter excluded; count: `infra/scripts/count-list.sh image-removals-outside-the-pruner`) From the workstation, `uv run python infra/scripts/prune-host-images.py <host>`, then the same command with `--apply`; its `--help` states the keep-set and when to pass `--keep`. **Never `docker image prune -a`**: it takes the recorded rollback digests, which is how a bad re-pin becomes unrecoverable.
5. **Never hand-delete inside `/var/lib/zcrypto-capture`.** (no count command: a hand deletion on a host is an operator act nothing in the tree records) The prune script's name globs are the entire safety argument: `<HH>.part####.parquet` (the live hour), `<HH>.held####.parquet` (quarantined rows), `<HH>.parquet.merging` and `*.corrupt*` all end up looking deletable and none of them is. If the spool must shrink now, run the sanctioned deleter: `sudo systemctl start zcrypto-capture-prune.service`.
6. **Confirm by value, not by silence.** From the workstation: `uv run python infra/scripts/grafana-query.py 'node_filesystem_avail_bytes{host="<host>",mountpoint="/"} / node_filesystem_size_bytes{host="<host>",mountpoint="/"}'` and read a number above `0.1`. **`(no series)` is a FAIL, not a zero** — it means the filesystem collector or the host's telemetry is gone, and this rule is `noDataState: OK`, so it would sit green through exactly that.

### Retire when

`zcrypto-capture-disk-low` is absent from `infra/grafana/alerts.yaml`, or `df --output=target /var/lib/zcrypto-capture | tail -n 1` on a capture host prints anything but `/` — the rule's `mountpoint="/"` selector then no longer names the spool (`capture_data_dir`, `infra/ansible/group_vars/capture_host/vars.yml`) and the section describes the wrong disk.

______________________________________________________________________

<a name="zcrypto-capture-load-high"></a>

## zcrypto-capture-load-high — ALERT

### What you are seeing

A warning-severity Grafana alert (*Capture · node load high*), one instance per capture host: the 1-minute load average **per core** has been above 1.5 for 10 minutes. Dashboard: `zcrypto-fleet`, panel 201 *Node load — each host against its own bar*.

The value is already normalized — the rule divides `node_load1` by that host's core count (`count by (host) (node_cpu_seconds_total{mode="idle"})`), so one threshold means the same thing on two differently-sized boxes.

### What it means

Sustained saturation, not a spike. The hourly NAS archive pull (an `rrsync` forced-command session against the spool) is short enough that the rule's 10-minute hold outlasts it, so this is a runaway or a thrashing host; if the pull itself is the consumer, step 4 finds it.

**Do not take core counts, baselines or container CPU limits from any prose — read them.** The two hosts differ in core count, and their capture containers carry different `capture_cpu_limit`/`capture_memory_limit` values (a `host_vars/zcrypto-red` override of the role default); every one of those numbers rots without the file that states it changing. The series answer today's question:

- cores: `uv run python infra/scripts/grafana-query.py 'count by (host) (node_cpu_seconds_total{host="<host>", mode="idle"})'`
- applied container limits, on the host: `sudo docker inspect zcrypto-capture --format 'cpus={{.HostConfig.NanoCpus}} mem={{.HostConfig.Memory}}'` (scoped fields — never the whole `.Config`) (set: the non-comment lines of the non-Markdown files under `infra/`, `.claude/`, `cli/` — the roles, templates, units, hooks and scripts a command runs from — with the counter itself excluded; the Markdown runbooks and skills, where the form appears as the prohibition's own text, are outside it; count: `infra/scripts/count-list.sh engine-env-forms-invoked`).

### What to do

1. **See who is spending the CPU.** `ssh <host>`, then `uptime; top -b -n1 -o %CPU | head -20; sudo docker stats --no-stream`.
2. **Is it the capture daemon?** If `zcrypto-capture` is pinned at its own CPU limit, read its log for a storm rather than restarting it — Grafana Explore, Loki `{host="<host>", container="capture", level=~"WARNING|ERROR"}` over the last hour. **A restart is not a load remedy**: it drops every pair and re-snapshots (no count command: a restart ends the one process that holds every subscription), which costs a gap on an unbackfillable stream.
3. **Is it patching?** `ps -eo pid,etime,cmd | grep -E '[a]pt|[d]pkg|[u]nattended'`. Wait it out; then expect `zcrypto-capture-reboot-pending` to follow.
4. **Is it the hourly pull?** `ps -eo etime,cmd | grep '[r]sync'`. A session whose `etime` has outlived the rule's 10-minute hold is a stuck pull, and the finding belongs to the NAS side.
5. **Is it I/O rather than CPU?** `vmstat 1 5` — a high `wa` column with modest CPU means the disk, and the next thing to read is `zcrypto-capture-disk-low` above.
6. **Confirm capture never actually degraded**, which is the only question that matters here (no count command: a triage priority, and a live read of whichever pairs the daemon subscribes): `uv run python infra/scripts/grafana-query.py 'zcrypto_capture_seconds_since_last_book_message{host="<host>"}'` — every pair small and moving. `(no series)` is a FAIL.

### Retire when

`zcrypto-capture-load-high` is absent from `infra/grafana/alerts.yaml`.

______________________________________________________________________

<a name="zcrypto-capture-reboot-pending"></a>

## zcrypto-capture-reboot-pending — ALERT

### What you are seeing

A warning-severity Grafana alert (*Node · reboot pending, reboot by hand (capture, ops)*), one instance per host it selects — the two capture hosts and ops: `/run/reboot-required` has existed for 15 minutes. Dashboard: `zcrypto-fleet`, panel 503 *Reboot pending & probe presence*.

The gauge is published every 15 minutes by `zcrypto-reboot-check.timer` as an **explicit 0 or 1**, never as an absent series. It will keep firing until a human reboots the host. That persistence is the design, not a nuisance.

### What it means

A kernel or other critical patch installed. Nothing is broken and nothing is degrading. The capture VPSes run unattended-upgrades with `Automatic-Reboot "false"` (`base_unattended_upgrades_automatic_reboot: "false"` in `infra/ansible/group_vars/capture_host/vars.yml`), so patches install themselves and the reboot is a human act — precisely so that unbackfillable L2 capture, and on the primary the live trade engine, are never restarted unwatched. Ops runs the same flip, the owner's standing decision of 2026-09-29 (`base_unattended_upgrades_automatic_reboot: "false"` in `infra/ansible/host_vars/zcrypto-ops/vars.yml`). This rule is what makes both flips safe: it is the only thing that notices the flag.

**This is not an emergency and it is not a 03:00 job.** The cost of waiting is an unpatched kernel; the cost of a careless reboot is a capture gap in the wrong place and, on the primary, a killed engine cycle.

### What to do

**Rebooting is an attended action.** Schedule it; do not fire it off from the page.

**The host's full package upgrade comes first.** On the host: `sudo apt-get update`; then the download alone, `sudo DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=l apt-get -y -d -o Dpkg::Options::=--force-confold full-upgrade`, its package list read before a package is installed; then the same line without `-d`; then the reboot at once. `--force-confold` keeps the role's file where a package ships a changed config, and `NEEDRESTART_MODE=l` has `needrestart`, where it is installed, list the services it would restart and restart none of them. A list naming `containerd.io` or a `docker-ce` package is the runtime upgrade `docs/reference/fleet.md` § Reboots gives its own bullets. On a capture host capture is stopped by hand, `sudo docker stop -t 60 zcrypto-capture && sudo systemctl stop zcrypto-capture.service`, the container's stop given a minute to close and write its buffered rows and the unit's stop inside the 10 s after which the unit starts the container again: before the install when the list names the runtime, on the primary the engine's unit before it, `sudo systemctl stop zcrypto-engine.service`; before the reboot when it names none, since the reboot's own stop of the unit gives the daemon the compose file's grace and no more. The reboot starts them.

1. **On a capture host, the procedure is `docs/reference/fleet.md` § Reboots** — the venue's maintenance calendar, read at planning time and again immediately before; secondary first, then primary; the slot; and the verify-by-outcome list owed before the next host. It is the contract and is not restated here.
2. **On the primary, additionally read the engine's state before you go**: `uv run python infra/scripts/grafana-query.py 'zcrypto_exec_armed' 'zcrypto_exec_kill_tripped'`. A reboot landing mid-order-submission is an untested path, so with live order submission armed, wait for the gap after a completed cycle rather than reasoning about it. While rung 2's box holds spot lots — [`engine-procedures.md#engine-rung-2-box`](engine-procedures.md#engine-rung-2-box) carries its dates — the primary's reboot waits for the exit's flat read (no count command: a reboot leaves no row in the tree): a reboot is an engine restart over the lots, and [`engine-procedures.md#rung-2-what-not-to-do`](engine-procedures.md#rung-2-what-not-to-do) says what that costs, and that one the owner judges will not wait is the owner's decision. This page keeps firing until then, as it is built to.
3. **On a capture host, expect a ~83 s capture gap**, and the install's time more when the upgrade's list names the container runtime. Both containers come back on their own: `zcrypto-capture.service` runs compose attached with `Restart=always`, and the containers themselves are `restart: unless-stopped`.
4. **On ops, the home-LAN compute box, a reboot is no capture gap and takes no canary order.** Take it by hand in its 02:25 UTC slot (`base_unattended_upgrades_reboot_time` in its `host_vars`), outside a published Kraken maintenance window, both of Kraken's maintenance feeds read whole with [`order-semantics-verification.md`](order-semantics-verification.md) §1.1's command, its `END` the reboot's and, at planning time, its `START` too, at planning time and again immediately before (`.claude/rules/fleet-deploys.md` carries the rule): `ssh hp`; then the on-chain node's read and stops, as [`ops-node.md#onchain-node`](ops-node.md#onchain-node)'s reboot part spells them — `sudo docker ps --filter name='^zcrypto-onchain-(bitcoind|bitview)$' --format '{{.Names}}'`, its print kept off the host, each container it printed stopped, `sudo docker compose -f /etc/zcrypto-ops/onchain/compose.yaml stop bitview` before `sudo docker compose -f /etc/zcrypto-ops/onchain/compose.yaml stop bitcoind`, and the same read again printing nothing, another print holding the reboot for the owner's word, and stops taken with the reboot then not taken leaving those containers stopped for the owner's word; then the full package upgrade, the lines above, its download taken before the stops and its install ended before 02:25 UTC, since the nightly data-gated run starts on this host at 02:30 UTC and a reboot that slips past it ends that run; then `sudo systemctl reboot`. After the boot, start each container the first print named, and no other, `sudo docker compose -f /etc/zcrypto-ops/onchain/compose.yaml start bitcoind` before `sudo docker compose -f /etc/zcrypto-ops/onchain/compose.yaml start bitview`, and read the same read again: printing what the first printed, the on-chain node is back; another print holds for the owner's word. Then read `sudo docker ps` for `grafana-alloy` and `zcrypto-ops-liquidations` up; a container logging names that fail to resolve is restarted by [`observability.md#zcrypto-alloy-dark-ops`](observability.md#zcrypto-alloy-dark-ops)'s steps 4 and 5.
5. **The alert clears itself.** The timer's `OnBootSec=2min` republishes a `0` within about two minutes of boot. If it does not clear, the probe has stopped publishing rather than the flag persisting — go to the textfile-transport section below.

### Retire when

`zcrypto-capture-reboot-pending` is absent from `infra/grafana/alerts.yaml`, or neither `infra/ansible/group_vars/capture_host/vars.yml` nor `infra/ansible/host_vars/zcrypto-ops/vars.yml` sets `base_unattended_upgrades_automatic_reboot: "false"` — the hosts then reboot themselves and there is no human act to page for.

______________________________________________________________________

<a name="zcrypto-capture-textfile-missing"></a>
<a name="zcrypto-capture-textfile-unreadable"></a>
<a name="zcrypto-reboot-probe-stale"></a>
<a name="zcrypto-oneoff-textfile-stale"></a>

## capture-textfile-transport — ALERT

### What you are seeing

Four warning-severity rules over **one transport**. Which one fired names the failure mode.

| uid | condition | what fired means |
| -- | -- | -- |
| `zcrypto-capture-textfile-missing` | `count(node_reboot_required{host=~"zcrypto\|zcrypto-red\|ops"}) < 3`, held 20 m | **absent**, not stale; the value is how many of the three hosts still publish — `2` or `1` |
| `zcrypto-capture-textfile-unreadable` | `max by (host) (node_textfile_scrape_error) > 0`, held 15 m | the collector could not **open or parse** a `.prom` on the named host |
| `zcrypto-reboot-probe-stale` | `time() - max by (host) (node_textfile_mtime_seconds{file=~".*/reboot.prom"}) > 3600`, held 10 m | the probe has not rewritten in over an hour — four missed runs |
| `zcrypto-oneoff-textfile-stale` | the same shape for `.*/engine-journal-prune.prom`, `> 93600` (26 h), held 30 m | the daily engine-journal prune has not rewritten its file in over a day |

Dashboards: `zcrypto-fleet` panels 501 *Textfile age — did the timer run (capture, and the ops reboot probe)*, 502 *Textfile collector parse errors*, 503 *Reboot pending & probe presence*.

`zcrypto-oneoff-textfile-stale` can only ever be about the **primary**, whatever its selector says: `engine-journal-prune.prom` is written by the engine role's timer (01:23 UTC daily), and the engine runs only on `zcrypto`.

### What it means

The path, end to end:

- a systemd **oneshot** writes a `.prom` atomically (`mktemp` beside the target, then `mv`) into `/var/lib/zcrypto-node-textfile` — `0755 root:root`. Three publish there: `reboot.prom` (every 15 min), `clock-offset.prom` (every 5 min) and, on the primary only, `engine-journal-prune.prom` (daily) (no count command for the periods: the timers' `OnUnitActiveSec`/`OnCalendar` hold them; and for the host, set: the members of `infra/ansible/inventory/hosts.yml`'s `engine_host` group other than `zcrypto`; count: `infra/scripts/count-list.sh engine-hosts-besides-the-primary`). `clock-offset.prom` is watched by its own **critical** rule on its own page, [`capture.md#zcrypto-capture-clock-exporter-stale`](capture.md#zcrypto-capture-clock-exporter-stale), and while it is stale the leading-clock detector is blind;
- **Alloy's node-exporter textfile collector** reads that directory through the read-only `/:/host/root:ro` mount (no count command: `infra/ansible/roles/capture/templates/alloy-compose.yaml.j2` pins `:ro`), running as the non-root `zcrypto-alloy` user;
- **Alloy ships what it reads** to the observability node, unfiltered;
- on ops, `reboot.prom`, on a 15-min timer, lands in `/var/lib/zcrypto-ops/textfile` beside the ops timers' files, which the ops Alloy mounts read-only at `/textfile` (no count command: `infra/ansible/roles/ops/templates/alloy-compose.yaml.j2` pins `:ro`). The unreadable rule reads each `.prom` in that directory, the ops timers' and the access probe's included.

A **stale** file is not a scrape error — the collector re-serves the last values forever, so the gauge keeps looking healthy; that is why the mtime rules exist. An **unreadable** file raises the scrape error. An **absent** series cannot go stale at all, and a staleness rule cannot fire on a series that never exists, which is why the missing rule is shaped as a `count()`.

What is at stake: the **attended-reboot safety net** — `node_reboot_required`, the section above — is frozen or gone, so a pending kernel reboot would go unseen; and the journal prune's liveness read is frozen, so a prune that silently stopped looks identical to one with nothing to do.

**Blind spots this family does not close, so do not read its silence as coverage:**

- A **deleted** `.prom` makes its mtime series vanish rather than go stale. `max by (host)` simply drops that dimension and `noDataState: OK` swallows the empty result, so neither staleness rule fires. For `reboot.prom` the deletion is still caught, because `node_reboot_required` disappears with it and the `count()` rule sees that. For `engine-journal-prune.prom` the section below catches it: `zcrypto-engine-journal-prune-dead` reads the prune's own completion gauge under `noDataState: Alerting`.
- `zcrypto-capture-textfile-missing` has no `or vector(0)` fallback, so it catches **one or two** of the three hosts going silent. If all three stop publishing `node_reboot_required`, the query returns nothing and `noDataState: OK` keeps it green. If all three hosts' telemetry is dark, the alloy-dark canaries page instead; if the whole textfile collector failed, `zcrypto-node-collector-failed` does.

`zcrypto-capture-prune` publishes no `.prom` at all and is outside all four rules — it has **no metric-plane trace**. Its evidence is its journald line, in Loki (`{host="<host>", container="zcrypto-capture-prune"}`) or on the host (`journalctl -u zcrypto-capture-prune -n 3 --no-pager`), and the unit's own result: `systemctl show -p Result,ExecMainExitTimestamp zcrypto-capture-prune.service`.

### What to do

1. **Name the host and the file.** `unreadable` and both staleness rules carry `host`; `missing` gives you a count, so compare the three hosts. `oneoff-textfile-stale` is the primary.
2. **Ask whether the timer ran.** `ssh <host>`, then `systemctl list-timers 'zcrypto-*'` and `systemctl status zcrypto-reboot-check.timer zcrypto-reboot-check.service --no-pager`. For the daily one, on the primary: `systemctl status zcrypto-engine-journal-prune.timer --no-pager` and `journalctl -u zcrypto-engine-journal-prune -n 3 --no-pager`.
3. **Look at the files.** `ls -la /var/lib/zcrypto-node-textfile/` (on ops, `ls -la /var/lib/zcrypto-ops/textfile/`) — every `.prom` must be world-readable (`0644`) (no count command: `tests/test_reboot_check.py`, `tests/test_clock_offset.py` and `tests/test_engine_journal_prune.py` assert `0o644`). `mktemp` creates `0600` and `mv` preserves it, so a publisher missing an explicit `chmod` publishes root-only and the non-root collector gets EACCES: the metric vanishes while everything else looks fine.
   **Do not fix that with `chmod` on the host.** The next run of the timer recreates the file at whatever mode its script sets, so a host `chmod` buys you one interval and hides the defect. The fix is the **script in the repo** — `infra/ansible/roles/capture/files/zcrypto-reboot-check.sh` (ops' copy beside it, `infra/ansible/roles/ops/files/zcrypto-reboot-check.sh`), `infra/ansible/roles/capture/files/zcrypto-clock-offset.sh` or `infra/ansible/roles/engine/files/zcrypto-engine-journal-prune.sh`, all three of which `chmod 0644` their temp file today — followed by an attended converge.
4. **Read the content**: `cat /var/lib/zcrypto-node-textfile/*.prom` (on ops, `cat /var/lib/zcrypto-ops/textfile/reboot.prom`). Malformed text is the parse leg of the unreadable rule. Healthy is a value line under each `# HELP`: `node_reboot_required 0` or `1` from `reboot.prom`; `zcrypto_clock_offset_seconds` and `zcrypto_clock_synchronised` from `clock-offset.prom`, the file `zcrypto-capture-clock-exporter-stale` watches; on the primary, the four `zcrypto_engine_journal_prune_*` from `engine-journal-prune.prom`.
5. **Force a fresh publish of the reboot probe**: `sudo systemctl start zcrypto-reboot-check.service`. It is a `stat` plus a three-line atomic write under `ProtectSystem=strict` with only the textfile directory writable — safe at any hour (no count command: the unit's `ReadWritePaths=` holds the one path; `grafana-query.py` prints `(no series)` for an empty result). Then re-read the result from the workstation: `uv run python infra/scripts/grafana-query.py 'node_reboot_required{host="<host>"}' 'node_textfile_mtime_seconds{host="<host>", file=~".*/reboot.prom"}'`. **`(no series)` is a FAIL, never a zero.**
   **Do not casually start `zcrypto-engine-journal-prune.service` just to refresh its file** — that is a real delete of aged journal day-dirs on the engine host. It is idempotent and floored at the newest `engine_journal_retention_days`, but read its journal line first and know what you are running.
6. **File fresh and `0644`, series still absent → read the host's shipping on the node.** `uv run python infra/scripts/grafana-query.py 'count(up{host="<host>"})' 'node_textfile_scrape_error{host="<host>"}'`: `(no series)` on both is that host's Alloy not shipping, `zcrypto-alloy-dark-*`; the first above 0 and the second `(no series)` is its textfile collector or its config. Compare the deployed config with the repo: `sha256sum /etc/zcrypto-capture/alloy/conf/config.alloy` on the host against `sha256sum infra/ansible/roles/capture/files/config.alloy` in the checkout — on ops, `/etc/zcrypto-ops/alloy/conf/config.alloy` against `infra/ansible/roles/ops/files/config.alloy`, whose copy is gated on `ops_alloy_digest` the same way. A repo edit reaches the host only through an **attended converge** of that host (no count command: `infra/ansible/roles/capture/tasks/main.yml` holds the one copy task and gates its assert on the digest), and the capture role's Alloy block is gated on `capture_alloy_digest`, which has no default — a converge that omits it skips the config copy silently. (Only a converge that **omits** the digest asserts this checksum, refusing the host on a mismatch; one carrying the digest copies the file instead of checking, and a host that has never run Alloy asserts nothing — so the converge that clears the drift is the one carrying the digest; on a capture host `--tags alloy -e capture_alloy_digest=<the fleet's>` is that converge with nothing of the capture daemon in it, `-e converge_primary=true` beside it on the primary, and on ops `--tags alloy -e ops_alloy_digest=<the fleet's>`; the fleet's is `alloy_image_digest` in `infra/ansible/group_vars/observed/alloy.yml`, or on a host held under `infra/ansible/host_vars/<host>/alloy.yml` the digest that file names, and the role refuses another.)
7. **Read the collector's own complaint**: `sudo docker logs grafana-alloy --since 1h 2>&1 | grep -i textfile`. If the collector itself is failing rather than one file, `zcrypto-node-collector-failed` fires too, after its own 15-minute hold, and every publisher's metrics are gone at once (no count command: one `textfile` block in `infra/ansible/roles/capture/files/config.alloy` reads them all) — `reboot.prom`, `engine-journal-prune.prom` and `clock-offset.prom`. An absent clock pair reads as healthy to `zcrypto-capture-clock-skew` and as NoData → OK to `zcrypto-capture-clock-exporter-stale` (both critical), so the leading-clock detector is blind, silently, until the collector is back.
8. **Scope every inspect.** (set: the non-comment lines of the non-Markdown files under `infra/`, `.claude/`, `cli/` — the roles, templates, units, hooks and scripts a command runs from — with the counter itself excluded; the Markdown runbooks and skills, where the form appears as the prohibition's own text, are outside it; count: `infra/scripts/count-list.sh engine-env-forms-invoked`) `sudo docker inspect grafana-alloy --format '{{json .Mounts}}'`, `--format '{{.State.Status}} {{.RestartCount}}'`. Never the whole `.Config` and never `docker exec … env`: the primary holds the live trade key and the Loki push password in container env.

### Retire when

All four uids — `zcrypto-capture-textfile-missing`, `zcrypto-capture-textfile-unreadable`, `zcrypto-reboot-probe-stale`, `zcrypto-oneoff-textfile-stale` — are absent from `infra/grafana/alerts.yaml`, or the `textfile { directory = … }` block leaves `infra/ansible/roles/capture/files/config.alloy` (the one-off timers then publish through something else and every command above names the wrong path).

______________________________________________________________________

<a name="zcrypto-node-clock-skew"></a>
<a name="zcrypto-node-clock-exporter-stale"></a>

## zcrypto-node-clock — ALERT

### What you are seeing

One of two **warning** Grafana alerts on the clock of ops or a cache node — the hosts outside the capture pair that publish `clock-offset.prom` — and which one fired says which fault it is:

- **`Node · the host clock cannot be trusted (ops, cache)`** (uid `zcrypto-node-clock-skew`) — `abs(zcrypto_clock_offset_seconds) > 10`, or `zcrypto_clock_synchronised == 0`, held 10 m.
- **`Node · the clock reading has stopped refreshing (ops, cache)`** (uid `zcrypto-node-clock-exporter-stale`) — `time() - node_textfile_mtime_seconds{file=~".*/clock-offset.prom"} > 1800`, held 10 m: the exporter rewrites its file on a 5-min timer, so this is about six missed runs.

Both select `host=~"ops|zcrypto-valkey1|zcrypto-valkey2|zcrypto-valkey3"`. Dashboard: `zcrypto-fleet` panel 504. The capture pair's clock has its own critical rules, [`capture.md#zcrypto-capture-clock-skew`](capture.md#zcrypto-capture-clock-skew) and [`capture.md#zcrypto-capture-clock-exporter-stale`](capture.md#zcrypto-capture-clock-exporter-stale); this section is the same exporter — the ops and cache roles install a copy of the capture role's script, timer and unit — on the hosts where no archive hour is at stake.

### What it means

**Skew**: chrony on that host has lost its sources or is not disciplining the clock. chrony free-runs silently — `chronyc tracking` keeps reporting the last reference while the clock drifts at the crystal's rate — so without this rule a host runs for days with no source and nothing says so. Every host runs the same four NTS sources (`infra/ansible/roles/chrony/defaults/main.yml`), so one host skewed while the others are fine points at that host's network — on ops, the home uplink's IPv6, since chrony keeps the address it resolved for a source and does not fall back to the other address family — and all of them at once points at the source list.

What is at stake per host. On **ops**, the writer cycle's fail-closed gate compares the NAS's `.pull-status` stamp against this clock and skips the cycle when the stamp reads over 600 s in the future or over 4 h old (`archive-pull.sh.j2`), so a skewed ops clock stalls the overlay writer, which [`ops.md#zcrypto-reconcile-exporter-stale`](ops.md#zcrypto-reconcile-exporter-stale) then pages at 3 h. On a **cache node**, Valkey and Sentinel keep their timeouts on a monotonic clock and the WireGuard mesh carries no wall-clock check, so nothing breaks; the clock is watched because a free-running clock is a fault whether or not something reads it yet.

**Stale**: the offset and synchronised gauges are frozen at whatever they last held — the textfile collector re-serves the last file forever — so the skew rule is blind on that host until the exporter writes again.

**Direction**: `zcrypto_clock_offset_seconds` is positive when the clock is fast, ahead of the reference; confirm on the machine before acting on the sign.

### What to do

1. **Read the source table on the host**: `ssh <hp|db1|db2|db3>`, then `chronyc -N sources` and `chronyc tracking`. A selected source is `^*` in the MS column; `^?` on each line means no source is reachable or none passes NTS-KE, and `journalctl -u chrony --since -1h --no-pager` names which (`Can't synchronise: no selectable sources`, `TLS handshake with ... failed`, `Could not connect to ...`).
2. **The repair is the role, not a hand edit**: an attended `infra/ansible/scripts/converge.sh` of that host with `--tags chrony` re-asserts the config, restarts chrony and fails unless a source is selected within a minute (`infra/ansible/roles/chrony/tasks/main.yml`). Ops is venue-facing, so its converge waits for the Kraken maintenance read like the capture pair's.
3. **Sources fine, offset still large**: chrony is slewing a clock that stepped. `makestep 1.0 3` lets it step during the first three updates after a restart and slew after that, so a large offset on a long-running daemon shrinks at the slew rate; restarting chrony steps it.
4. **For the stale rule**: `systemctl list-timers zcrypto-clock-offset` and `systemctl status zcrypto-clock-offset.service --no-pager` on the host. The script writes one stderr line when `chronyc` fails and still publishes — an unknown offset (NaN) with synchronised 0 — so a stale file means the timer did not run, not that chrony failed. Then [`#capture-textfile-transport`](#capture-textfile-transport) steps 3 to 7, with ops's directory `/var/lib/zcrypto-ops/textfile` (mounted at `/textfile` in its Alloy) in place of the capture path, and the ops or cache role's `config.alloy` in place of the capture role's.
5. **Verify by value** from the workstation: `uv run python infra/scripts/grafana-query.py 'zcrypto_clock_offset_seconds{host="<host>"}' 'zcrypto_clock_synchronised{host="<host>"}' 'time() - node_textfile_mtime_seconds{host="<host>", file=~".*/clock-offset.prom"}'`. `(no series)` is a FAIL, never a zero (no count command: `grafana-query.py` prints `(no series)` for an empty result).

### Retire when

Both uids are absent from `infra/grafana/alerts.yaml`, or the ops and cache roles no longer install `zcrypto-clock-offset` (`infra/ansible/roles/ops/tasks/main.yml`, `infra/ansible/roles/cache/tasks/main.yml`) — at which point the series do not exist on those hosts and the rules can only read NoData.

______________________________________________________________________

<a name="zcrypto-engine-journal-prune-dead"></a>

## zcrypto-engine-journal-prune-dead — ALERT

### What you are seeing

A **warning** alert on the capture primary: `zcrypto_engine_journal_prune_last_run_timestamp_seconds` is either more than 26 hours behind the clock, or gone from Grafana entirely. The daily prune runs at 01:23 UTC, so 26 h is one missed run plus margin. Dashboard: `zcrypto-engine`, panel 41 *Journal prune freshness — script clock vs published file age*. The gauge is written only at the end of a completed run, which is why this rule reads it instead of the `.prom` file's mtime — a restore or an rsync refreshes an mtime over a prune that never ran.

### What it means

Aged `engine-journal` day-directories are no longer being deleted on the host that also holds the live trade engine and the unbackfillable capture spool, on one disk. Nothing else reports it at this stage: the retention gauges beside it (`kept_days`, `oldest_day_age_seconds`) are re-served forever at their last values by the textfile collector, so they read healthy while the journal grows. `zcrypto-capture-disk-low` is the next thing that fires, and by then the spool is the thing at risk.

**An empty result is a fire here, deliberately.** `noDataState: Alerting` is what makes a deleted `.prom` or a host that has never run the prune arrive as a page rather than as silence. A dark telemetry plane on the primary reaches this rule the same way, so read `Fleet · Alloy dark — Capture primary` first.

### What to do

1. **Rule out the telemetry plane.** If the alloy-dark canary for the capture primary is also firing, this is that incident — the prune is probably fine and unobservable.
2. **Ask whether the timer ran**: `ssh zcrypto`, then `systemctl list-timers zcrypto-engine-journal-prune.timer` and `journalctl -u zcrypto-engine-journal-prune -n 5 --no-pager`. Its log line names `deleted=`, `kept=` and the cutoff.
3. **Look for the file**: `ls -la /var/lib/zcrypto-node-textfile/engine-journal-prune.prom`. Absent or non-`0644` is the transport family above — follow `capture-textfile-transport` from there.
4. **Check the disk before deciding it is only a metric** (no count command: whether the prune or only its metric failed is one incident's read): `df -h /` and `sudo du -sh /var/lib/zcrypto-engine/journal`.
5. **Do not casually start the service to clear the alert** — it is a real delete of aged day-directories on the engine host. It is idempotent and floored at the newest `engine_journal_retention_days`, but read its journal first and know what you are running.

### Retire when

`zcrypto-engine-journal-prune-dead` is absent from `infra/grafana/alerts.yaml`, or the prune stops publishing `zcrypto_engine_journal_prune_last_run_timestamp_seconds` (`infra/ansible/roles/engine/files/zcrypto-engine-journal-prune.sh`) — the rule then evaluates over a series nothing writes and pages permanently.
