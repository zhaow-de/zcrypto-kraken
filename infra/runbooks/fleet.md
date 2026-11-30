# Fleet runbooks — every long-lived daemon's memory and restarts

You are here because **an alert fired in Slack**. Find the section whose anchor matches the alert `uid`. Each section is written to be actioned without opening any other document.

These four rules are one routine — memory watched continuously across the fleet, regardless of converges. They cover both capture daemons, the engine, the ops liquidations poller, and Alloy on the containerised hosts; the bridgehead's Alloy runs as an apt package with no memory cap, and none of the four rules names its host, so it is outside all four.

`README.md` beside this file states what belongs in a runbook at all; an alert or a guard names a section by file and anchor, and a procedure is found by its file and heading.

______________________________________________________________________

<a name="zcrypto-fleet-memory-headroom"></a>

## zcrypto-fleet-memory-headroom — ALERT

### What you are seeing

A warning-severity Grafana alert, one instance per `(host, job)`: that daemon's resident memory has been above **70 % of its container limit** for five minutes. The limits: `2g` for capture on `zcrypto`, `1g` for capture on `zcrypto-red`, and `1g` for the engine — the ansible vars that render each compose file. **Not covered by this rule**: Alloy, which has its own rule and its own bar (see the `zcrypto-fleet-alloy-memory-headroom` section below); the ops liquidations poller, whose compose sets no memory limit, so there is no ceiling to measure against — the leak and restart rules below do cover it; and the NAS `archive-pull` container, which is not scraped as a process — its only series are textfile ones — and carries no memory cap.

### What it means

This is the slow-leak alarm, and it is the only one that matters: a leak's one real harm is the OOM-kill, and this says so before it happens, on any image, at any process age. The capture daemons sit near 7 % of their limit on a healthy day, so being here means a long climb. **Memory is watched as a fleet-wide routine, not as part of a rollout** — no bake owes a memory read.

### What to do

1. **Read how long it has been climbing** — the fleet board's *Daemon RSS growth per day — fleet* panel (602). A steady positive rate over days is a leak; a single step that then plateaued is an allocation that converged and is not going to reach the limit on its own.
2. **Read what it has been running since** — `docs/reference/fleet-pins.md`'s row names the image and, in its `since` column, the date; `docs/reference/deploy-log.jsonl` has a machine line for every completed `converge.sh` pass since 2026-08-28 whose record was written (no count command: `infra/ansible/scripts/converge.sh` appends it after the pass, and where that write fails it prints the line instead — a pass nobody appended by hand has no row). The suspect is the image; the rollback operand is in the same row.
3. **A leaking capture daemon is restarted, not rolled back, first** — `sudo systemctl restart zcrypto-capture` on the affected host, one host at a time, never both in one window (set: the capture restarts `deploy-log.jsonl` records since the last refine round closed — a successful row limited to a capture host or to the `capture_host` group, tagged capture or un-tagged — paired across hosts within an hour; count: `infra/scripts/count-list.sh capture-hosts-converged-within-an-hour`). Before the restart, on the workstation, read both of Kraken's maintenance feeds whole with [`order-semantics-verification.md`](order-semantics-verification.md) §1.1's command, its `END` the restart's and, at planning time, its `START` too, at planning time and again immediately before: a `STOP` line holds the restart. The restart costs a resubscribe (seconds) and buys the full limit back; the peer host keeps capturing. Then decide on the image with the growth rate in hand.
4. **If it is the engine**, the restart must land inside the 4-hourly inter-cycle gap like any engine restart (set: deploy-log rows whose `tags` include `engine`, or `cache-link` with a `limit` reaching an `engine_host` member (an empty `limit` reaches every host), since the last refine round closed; count: `infra/scripts/count-list.sh engine-rows-outside-the-gap`) (the invariant is in `.claude/rules/fleet-deploys.md`; the gap's floor and the missed-boundary cutoff are in `.claude/skills/zcrypto-rollout-image/SKILL.md` → *Engine converges*). Before the restart, on the workstation, read both of Kraken's maintenance feeds whole with [`order-semantics-verification.md`](order-semantics-verification.md) §1.1's command, its `END` the restart's and, at planning time, its `START` too, at planning time and again immediately before: a `STOP` line holds the restart. **If it is Alloy** (`integrations/self`), `sudo docker restart grafana-alloy` — the container name is identical on all four hosts, and restarting the container alone touches no other service (a `compose restart` would: on the NAS, Alloy and `archive-pull` share one compose project). On the NAS the binary is `sudo /usr/local/bin/docker restart grafana-alloy`. **If it is the liquidations poller**, it will not be this rule (no limit) — see the leak rule.

### Retire when

`zcrypto-fleet-memory-headroom` is absent from `infra/grafana/alerts.yaml` — i.e. the rule was deliberately removed.

______________________________________________________________________

<a name="zcrypto-fleet-alloy-memory-headroom"></a>

## zcrypto-fleet-alloy-memory-headroom — ALERT

### What you are seeing

A **warning** Grafana alert, one instance per host: Grafana Alloy there has been above **90 % of its container limit** — 1 GiB on ops, 512 MiB on zcrypto, zcrypto-red and nas, 384 MiB on the three cache nodes zcrypto-valkey1 to zcrypto-valkey3 — for fifteen minutes. That 90 % bar is Alloy's Go soft limit (GOMEMLIMIT) on every host, so crossing it means the reading — RSS, or on a cache node the Go runtime's memory — has passed the Go soft limit and is heading for the cgroup limit.

### What it means

**Alloy runs closer to its ceiling than the app daemons do, by design** — it holds the remote-write WAL and the journald reader's buffers. Each host is read against **its own** cap — 1 GiB on ops, 384 MiB on the cache nodes, 512 MiB on the rest — and panel 601 plots raw RSS, so divide before judging: a larger cap is not more headroom, and raw MiB does not rank proximity to the bar. A cache node's reading is the Go runtime's memory — `go_memstats_sys_bytes` less `go_memstats_heap_released_bytes`, the quantity GOMEMLIMIT governs — and it ships no RSS, which also counts the binary's file-mapped pages. The app daemons sit far lower, which is why Alloy has its own bar and its own rule: a shared one pages ops on a perfectly healthy fleet.

If Alloy is OOM-killed, that host's telemetry goes dark and `Fleet · Alloy dark` reports it within ~10 min. **This is the warning before that**, not the detector for it.

### What to do

1. **Read which host, and against its own history** — the fleet board's *Daemon memory* panel (601), `job="integrations/self"`; a cache node is on the Cache board's *Alloy Go runtime memory against its 384 MiB cap* panel (107), already divided, since panel 601 selects no cache node. Steady state sits below the bar on every host (no count command: a live reading the tree does not record), and a host climbing toward 0.9 is the reading approaching the Go soft limit, heading for the cgroup limit.
2. **Restart Alloy if it is climbing** — `sudo docker restart grafana-alloy` (on the NAS: `sudo /usr/local/bin/docker restart grafana-alloy`). Telemetry-only, seconds (no count command: `docker restart grafana-alloy` touches that one container, which runs Alloy alone), and the `alloy-data` WAL and journal cursor survive it, so no backlog is re-shipped and no log tail is lost.
3. **Repeated firing on one host is a capacity finding, not an incident** — its Alloy needs a larger `memory:` in that host's Alloy compose: an ansible change and a converge, on the NAS the whole apply `--tags nas -e nas_apply_compose=true`, since the cap sits in the stack's `compose.yaml`, which the narrow `--tags alloy` form does not render (`tests/test_nas_alloy_tag.py`), elsewhere the host's `--tags alloy` converge with the fleet's digest — `-e capture_alloy_digest=`, `-e ops_alloy_digest=` or `-e cache_alloy_digest=` set to `alloy_image_digest` in `infra/ansible/group_vars/observed/alloy.yml`, or on a host held under `infra/ansible/host_vars/<host>/alloy.yml` to the digest that file names, with `-e converge_primary=true` beside it on the primary — whose role renders the compose file and recreates the container from it; without that converge the old cap runs under the new divisor.

### Retire when

`zcrypto-fleet-alloy-memory-headroom` is absent from `infra/grafana/alerts.yaml`, or a host's GOMEMLIMIT stops being 0.9 of its cap — the ratio this bar is, pinned by `test_gomemlimit_is_the_same_fraction_of_the_cap_on_every_alloy_host`.

______________________________________________________________________

<a name="zcrypto-fleet-memory-leak"></a>

## zcrypto-fleet-memory-leak — ALERT

### What you are seeing

A warning-severity Grafana alert, one instance per `(host, job)`: that daemon's **hourly memory floor** is at least 64 MiB above where it was 24 hours earlier, and has been for six hours.

### What it means

The early warning, a week or more ahead of the memory-limit page from a normal starting size. It reads floors so the hour-boundary sawtooth cannot cause it, compares a day apart so a ~4 h step and its trough are both inside the window, and is switched off for the first 30 hours after a restart — so a new image's larger working set never pages as a leak during a bake, and the day-one warm-up ramp is never compared against a converge-time cold floor.

The bar is provisional: no real leak has ever been measured on this fleet, and healthy drift sits well inside it.

### What to do

1. **Look at the shape on panel 602**, not the number. Two steps of decaying size with flat troughs between them is a converging allocation and will stop; equal or growing steps are a leak.
2. **Note the image and the date from `docs/reference/fleet-pins.md`**, and whether a converge happened in the last day (`docs/reference/deploy-log.jsonl`) — a new image is the first suspect, and the leak page a day after a converge is the one this rule exists for.
3. **Do nothing else yet.** This is notice, not a fault. The headroom rule owns the decision point; until it fires the only action is to keep the two numbers (rate, image) where the next reader finds them (no count command: an operator's restraint nothing in the tree records).

### Retire when

`zcrypto-fleet-memory-leak` is absent from `infra/grafana/alerts.yaml` — i.e. the rule was deliberately removed.

______________________________________________________________________

<a name="zcrypto-fleet-daemon-restarted"></a>

## zcrypto-fleet-daemon-restarted — ALERT

### What you are seeing

A warning-severity Grafana alert, one instance per `(host, job)`: that daemon's process start time moved in the last 15 minutes — it restarted.

### What it means

**If a converge, an Alloy bump or a restart by hand just ran on that host, this is that action.** `job` names the daemon — a capture or engine daemon, the ops poller, or Alloy itself (`integrations/self`). It pages ≈3–8 min after the restart, as its landings in `docs/reference/drill-log.md` were timed, and clears on its own ≈15 min after it, once `changes(…[15m])`'s window holds no sample from before the restart: one firing that clears is the action's own record and needs nothing. It is blind to a daemon that comes back about 13 minutes or more after its last pre-stop sample — `changes()` must stay above zero through `for: 2m` with that sample still inside the 15-minute window — and the stop itself pages through the staleness rules. A crash loop does not look like a second firing: `changes(…[15m])` stays above zero while the restarts continue, so the tell is a firing that does not clear after the window, or clears and returns with no action from you. **If no one restarted it, the daemon was OOM-killed or crashed and came back on its own** — and this is the only signal for that: the container is back in seconds, the dead-man keeps pinging, and the log-dead rules never see a gap that short.

### What to do

1. **Check the deploy log and the channel first** — `docs/reference/deploy-log.jsonl`'s last line for a converge in the last 15 minutes, and the channel for a restart someone took by hand, which leaves no row in the log: either explains the page completely. An engine restart inside rung 2's box owes more than the page: `job="engine_app"` between the dates [`engine-procedures.md#engine-rung-2-box`](engine-procedures.md#engine-rung-2-box) gives is the cue for [`engine-procedures.md#rung-2-after-a-restart`](engine-procedures.md#rung-2-after-a-restart), whoever or whatever restarted the engine.
2. **Otherwise read the container**: `sudo docker inspect --format '{{.RestartCount}} {{.State.OOMKilled}}' <name>` — `zcrypto-capture`, `zcrypto-engine`, `grafana-alloy`, or the ops poller `zcrypto-ops-liquidations` (`ssh hp`); on the NAS docker is `/usr/local/bin/docker`. `OOMKilled=true` names the cause; read the memory panels for how it got there and treat it as the headroom page that did not get a chance to fire.
3. **For a capture daemon, confirm capture recovered**: `sudo find /var/lib/zcrypto-capture -name '*.parquet' -mmin -3 | head` shows files advancing. A single-host restart costs seconds and the peer's copy heals it; the reconciler will book whatever was not.
4. **A firing that outlives the window, or clears and returns with no action from you, is a crash loop** — read `sudo docker logs --since 20m zcrypto-capture` before anything else.

### Retire when

`zcrypto-fleet-daemon-restarted` is absent from `infra/grafana/alerts.yaml`, or a container-restart metric reaches Grafana from these hosts and a rule reads it instead.
