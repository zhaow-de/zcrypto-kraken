# Fleet pins

The current pin and rollback operand of every service — a state file: a row is re-trued in the change that converges it — the digest from that converge's line in `deploy-log.jsonl`, `since` from `.State.StartedAt` unless the row's procedure names another — and the converge's evidence goes in the commit message, so `git log --follow` on this file is the deploy chronicle. `since` is the start of the last change the repo made (a converge or a procedure's restart); an unattended restart is read from the container, not the row.

Every image pin but the NAS's and Alloy's is a converge-time extra-var, so its row is the only record.

Reading rules:

- `infra/ansible/scripts/converge.sh` appends a line to `deploy-log.jsonl` for each real pass, whatever its `rc` (`tests/test_converge_sh.py`): re-true a row from a line whose `rc` is 0.
- A running pin is read from the container, `docker inspect <name> --format '{{.Config.Image}}'` — never `.Image`, which is host-dependent under classic storage, and never the compose file, which has pinned one image while the container ran another (set: the non-comment lines of the non-Markdown files under `infra/`, `cli/` and `.claude/` whose `docker inspect` format reads `.Image`, the counter excluded; count: `infra/scripts/count-list.sh inspect-reads-of-dot-image`).
- Capture, engine, ops and the NAS archive-pull share the image repo `ghcr.io/zhaow-de/zcrypto-capture` with independent digests: a row is matched by its service cell, not by the repo.
- A pin row records a digest a converge was handed: for each (pin, host) pair a row names, a deploy-log row that SUCCEEDED on that host — its `limit` expanded through the inventory groups — carries the digest as an extra var, or in `committed_pins` on a run that applied the rendered stack (`-e nas_apply_compose=true`, the `nas` role or `all` in its tags, or un-tagged; under `--tags alloy`, its Alloy pin alone); what shows a roll is the container read above (set: the (pin, host) pairs of the rows carrying a 12-hex digest, version pins excluded; count: `infra/scripts/count-list.sh pins-not-yet-converged`).

## Current pins

| service | host | digest (sha256, first 12) | since (UTC) | rollback operand (resident on the host at the re-pin) |
| --- | --- | --- | --- | --- |
| capture | zcrypto | `d34de5d5804b` — revision `14eaa7ef` | 2026-12-10 22:15:32 | `1931596fd60b` |
| capture | zcrypto-red | `6574bb928f70` — revision `52c1792d` | 2026-12-11 22:41:49 | `d34de5d5804b` |
| engine | zcrypto | `a9829c1df087` — revision `2c5014e8` | 2026-12-10 22:15:36 | `0d90468db4c8` |
| cache-proxy | zcrypto | `76928c0d6b39` — HAProxy 3.4.5, upstream `haproxy` | 2026-12-10 22:15:36 | first pin |
| alloy | zcrypto | `9acc2529bc1e` — v1.22.0 | 2026-12-10 22:15:30 | `89a5a3201683` — v1.21.2 |
| alloy | zcrypto-red | `9acc2529bc1e` — v1.22.0 | 2026-12-10 17:07:14 | `89a5a3201683` — v1.21.2 |
| alloy | zcrypto-ops | `9acc2529bc1e` — v1.22.0 | 2026-12-11 02:26:36 | `89a5a3201683` — v1.21.2 |
| alloy | nas | `9acc2529bc1e` — v1.22.0, upstream `grafana/alloy`, no `-compat` variant | 2026-12-01 22:54:07 | `89a5a3201683` — v1.21.2 |
| valkey + sentinel | zcrypto-valkey1 | `418652cfb58e` — Valkey 9.1.2, upstream `valkey/valkey` | 2026-09-26 21:20:54 | first pin |
| alloy | zcrypto-valkey1 | `9acc2529bc1e` — v1.22.0 | 2026-11-26 18:46:45 | `89a5a3201683` — v1.21.2 |
| valkey + sentinel | zcrypto-valkey2 | `418652cfb58e` — Valkey 9.1.2, upstream `valkey/valkey` | 2026-09-26 21:24:03 | first pin |
| alloy | zcrypto-valkey2 | `9acc2529bc1e` — v1.22.0 | 2026-11-26 19:48:16 | `89a5a3201683` — v1.21.2 |
| valkey + sentinel | zcrypto-valkey3 | `418652cfb58e` — Valkey 9.1.2, upstream `valkey/valkey` | 2026-09-26 21:28:18 | first pin |
| alloy | zcrypto-valkey3 | `9acc2529bc1e` — v1.22.0 | 2026-11-26 19:53:49 | `89a5a3201683` — v1.21.2 |
| ops (timers + liquidations) | zcrypto-ops | `d34de5d5804b` — revision `14eaa7ef` | 2026-12-11 02:26:36 | `6c760995ea6c` |
| bitcoind | zcrypto-ops | `987f63d5e223` — Bitcoin Core v32.1, the local build of `infra/docker/bitcoind/Dockerfile` | 2026-12-11 12:18:50 | first pin |
| bitview | zcrypto-ops | `2dbc2962c54c` — BRK at `1a19c5e96976`, the local build of its `docker/Dockerfile` | 2026-12-11 12:18:57 | first pin |
| archive-pull | nas | `a0423e992063` — revision `14eaa7ef`, the `-compat` build | 2026-12-01 22:54:05 | `a423a9b3a9b5` |

**Non-image pins.** `zaccess`'s `caddy` is an apt package the access role installs unversioned, clearing a `dpkg` hold, so it has no row and no rollback operand here; read its installed version off the host: `dpkg-query -W caddy`. Alloy on the hosts that run it as a package is installed at `alloy_deb_version` in `infra/ansible/group_vars/observed/alloy.yml`, held and pinned, and takes an `alloy` row in the table below: its version the host's `dpkg-query -W alloy` read after the converge that installs it, its notes `dpkg hold; pinned at 1001`; the word `held` in the notes, its reason after it, marks a host a wave left behind.

Every host's Alloy runs the fleet's version outside a wave (set: the hosts of the inventory's `observed` group, each by its `alloy` row in either table here, a host with no row counted as off; count: `infra/scripts/count-list.sh hosts-off-the-fleets-alloy-version`).

| package | host | version | since (UTC) | notes |
| --- | --- | --- | --- | --- |
| agentboard | zcrypto-ops | `0.5.3` (`@gbasin/agentboard`, npm global as `zhaow`) | 2026-09-17 | restarted by a tunnel-conf converge (`Requires=wg-quick@zaccess0`), not by a role task; re-pins attended, no bake; read-back and upgrade: `infra/runbooks/ops-node.md`'s `agentboard-node-upgrade` |
| alloy | zaccess | `1.22.0-1` | 2026-11-26 | dpkg hold; pinned at 1001 |
| alloy | zcrypto-mon | `1.22.0-1` | 2026-11-26 | dpkg hold; pinned at 1001 |
| alloy | zcrypto-hc | `1.22.0-1` | 2026-11-26 | dpkg hold; pinned at 1001 |
| hc (the healthchecks clone, `ghcr.io/zhaow-de/healthchecks`, by tag) | zcrypto-hc | `v7.0.1` | 2026-12-10 17:10:09 | rollback `v6.3.1`, resident on the node; `v7.0.1` applied no migration, so it takes no restore: `infra/runbooks/hc.md` `hc-patch-pass` step 6 |

## Standing constraints

A constraint lives where it is enforced or executed: the NAS `-compat` rule, the capture canary gate and the engine's preflight gate in `.claude/rules/fleet-deploys.md`; `--pull never` on the ops runners, the liquidations roll after an ops re-pin and the NAS gate-export replay on a container recreate in `.claude/skills/zcrypto-rollout-image/SKILL.md`. These hold here because no other page states them:

- A NAS converge that recreates the archive-pull container replays the whole gate export, and its window is sized from the live figures, not a remembered rate: cycles = `zcrypto_gate_cache_hits + zcrypto_gate_cache_replayed`; seconds per cycle = the last cold export's `zcrypto_gate_export_duration_seconds` over its `zcrypto_gate_cache_replayed` (a cold export is one whose replayed count equals the cycle count); `infra/scripts/grafana-query.py` reads the series. The rate drifts as the journal grows.
- The engine's TradeVolume re-pin bar is LIFTED. From `2.0.0rc6.dev20260915` a credentialed load resolved fees through an authenticated `POST /0/private/TradeVolume`, which the venue denies INTERMITTENTLY (`EGeneral:Permission denied`), and one denial aborted the whole listing. `nautechsystems/nautilus_trader#5005` falls back to public fees on that denial from `2.0.0rc6.dev20260918` on, and each wheel's page under `docs/reference/adapter-verification/` says whether it still carries the fallback. **The bar returns for a digest whose wheel makes that call without the fallback.**
- Never restart both capture hosts close together. A single-host re-pin costs ~zero data while the other host is healthy — its gap is healed by splicing the other host, and a healed hour books what the splice leaves unfilled — while a pair restarted together books `both_streams_silent` outright; the splice is why an exit bar reads the full hours after a restart, never the restart hour (set: the capture restarts `deploy-log.jsonl` records since the last refine round closed — a successful row limited to a capture host or to the `capture_host` group, tagged capture or un-tagged — paired across hosts within an hour; count: `infra/scripts/count-list.sh capture-hosts-converged-within-an-hour`).
- No image built before `1dac40132` carries `zcrypto vintage`. Rolling ops back to one renders the recorder's runner on an image without the command, so its ticks fail, and a UTC day without a tick is a permanent hole in the record (`zcrypto-ops-vintage-not-recorded` at 25 h, the `zcrypto-vintage-record` dead-man); rolling the NAS back to one leaves the custody copy unverified (`host_vars/nas/vars.yml`'s comment on its pin). Such a roll back is weighed against those days, the owner's call.

## Full digests

The current pins and their operands; older digests are in this file's git log.

- `a9829c1df087` = `sha256:a9829c1df087fe1ac945e023ee70e2bc4ee40a9d4beec5970333bb3678d78c73` — revision `2c5014e8`, AVX; the engine
- `0d90468db4c8` = `sha256:0d90468db4c86dcd1c4ac031c2e46613cb442c0d0992fd831da18bf4c7b081c6` — revision `cdf0a51e`, AVX; the engine's operand
- `6574bb928f70` = `sha256:6574bb928f709e8270d0c63611f934e0becf061bda4eaa88365a9aed0b86cceb` — revision `52c1792d`, AVX; capture on the secondary
- `d34de5d5804b` = `sha256:d34de5d5804bfb24a981a05f2ebd24559866d4b54ce08f3f432658cbc7d4775e` — revision `14eaa7ef`, AVX; capture on the primary and ops; the secondary's operand
- `1931596fd60b` = `sha256:1931596fd60b12c9a208d9def21d4949464440b6a3880e93941cebf588bf10a7` — revision `9040ca59`, AVX; the primary capture's operand
- `6c760995ea6c` = `sha256:6c760995ea6cc062f20b405cdab877ea9101a9341595d19b6339fa6d04acb389` — revision `355c01b0`, AVX; the ops' operand
- `987f63d5e223` = `sha256:987f63d5e2239038dfc40218aa29966f27aee83b045e47863e01756406fad9b4` — Bitcoin Core v32.1, a local image id; the on-chain node
- `2dbc2962c54c` = `sha256:2dbc2962c54c6a7bbd9ce8e2d27fecd8469be1e6cf89245b939935edd1545d61` — BRK at `1a19c5e96976`, a local image id; the on-chain index
- `a0423e992063` = `sha256:a0423e99206383350c3227c2da2b1e4ed36e4f065e50d5ce479c2df27f2b050d` — revision `14eaa7ef`, the `-compat` build; the NAS archive-pull
- `a423a9b3a9b5` = `sha256:a423a9b3a9b5c28366f5fce1e7bc61931db1d6d28405a5645dfaf889e2533c83` — revision `0832a356`, the `-compat` build; the NAS archive-pull's operand
- `418652cfb58e` = `sha256:418652cfb58ef879d4978c33553735d7147016032d5aefaa14c828e611eb9dfd` — Valkey 9.1.2; the cache nodes
- `76928c0d6b39` = `sha256:76928c0d6b39bdd5f1c15d519cf48c47a6aa18c1dc552f7af1c146d2aa003c14` — HAProxy 3.4.5; the engine host's cache proxy
- `89a5a3201683` = `sha256:89a5a320168387336b9ac3c850609c3ba7757eadd4ae5f1d819deb35e9854b18` — Alloy v1.21.2; the container Alloy rows' operand
- `9acc2529bc1e` = `sha256:9acc2529bc1edb7f5b2bd801dd8334ebc80c158e3a9e5526ecd7c9a273d43189` — Alloy v1.22.0; Alloy's containers
