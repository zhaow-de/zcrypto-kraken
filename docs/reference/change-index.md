# Change index

One row per merged pull request whose BRANCH NAME spells a key, and one per pull request that delivered one; a row is written when the pull request is created, so the file also holds rows for keyed pull requests still open. The cells carry only what the pull request delivered — for a row written before the pull request completes, what it delivers so far, re-derived by `open-pr` when its title or keys change — so a pull request whose branch spells a topic it merely registered keeps its row with every cell an em dash — `test_change_index.py::test_every_keyed_merge_on_develop_has_a_row` reads the branch name, not the cells; a registration spelled only in the title takes no row at all. A key is an `iter-NNN` iteration serial, a 5-digit spec serial, or a `T<NNNN>` topic id, an iteration serial read from the pull request's own title and branch name, a spec serial or topic id from those and its `## Spec / Plan` section — never from a sentence citing an earlier iteration as a precedent, and never a topic the pull request only registers — both are cross-references, not deliveries, and a registration is what the topic index records — a topic key case-insensitively, since a branch spells it `t0189`, and written with an upper-case T; a cell with no key of that kind is an em dash. The backfilled rows also drew on two sources a pull request does not hold — the iterations-history entry git keeps for the row's iteration, and the trial registry's `spec_hash` resolved through the digest of the spec file it pins — so a cell can name a spec or topic the title does not spell. No file path appears in this file (`test_change_index` asserts it), so a rename sweep has nothing to edit here — a path-shaped title has its `/` written as `-`, a bare `long/flat` keeps it, and titles are truncated to 72 characters. `date` is the date the pull request was created, UTC. Rows are sorted by pull-request number ascending. The row is written by the `open-pr` skill when the pull request is created, which is also where an iteration's serial comes from: this file's highest `iter` plus one. `test_change_index` guards its shape and its completeness against git.

**What this file does not record, decided rather than left open.** Because the row is parsed at create time from the branch name, the title and the `## Spec / Plan` section, a pull request that resolves or archives a topic without naming it in one of those three records no key for it: the index captures what a pull request was called, not everything it did. The rule binds from here and the history stands: the alternatives were a mechanical completion behind a test reading git rather than the parse, or a topic, and neither buys back a record of what was already delivered. A reader wanting every topic a pull request touched reads `git log`, and the topic index is what records a registration.

| PR | date | title | iter | spec | topic |
|---|---|---|---|---|---|
| #3 | 2026-07-07 | feat(registry): iter-1 — trial registry (Phase 0 P0-1) | iter-001 | 00000 | — |
| #4 | 2026-07-07 | feat(snapshot): iter-2 — Kraken reference-data snapshot register (Phase | iter-002 | 00001 | T0000 |
| #5 | 2026-07-07 | docs(research): iter-3 — NautilusTrader Kraken adapter smoke-test memo ( | iter-003 | — | T0000 |
| #6 | 2026-07-07 | feat(ohlc): iter-4 — OHLC ingestion → canonical Parquet (Phase 1 v0) | iter-004 | 00002 | — |
| #7 | 2026-07-07 | feat(universe): iter-5 — rule-driven universe finalization (Phase 1) | iter-005 | 00003 | — |
| #8 | 2026-07-07 | feat(ohlc): iter-6 — OHLC dataset QA report (Phase 1) | iter-006 | 00004 | — |
| #9 | 2026-07-07 | chore: resolve open topics T0000–T0002 (T0002 done; T0000/T0001 partial) | — | — | T0000, T0001, T0002 |
| #12 | 2026-07-07 | feat(backfill): iter-8 — full-history OHLCVT backfill from Kraken 1-minu | iter-008 | 00005 | T0001 |
| #13 | 2026-07-07 | docs: iter-9 — full-history dataset QA report + gap characterization | iter-009 | — | — |
| #14 | 2026-07-07 | feat(ohlc): iter-10 — corporate-action ledger + price-discontinuity audi | iter-010 | — | — |
| #15 | 2026-07-07 | feat(ohlc): iter-11 — empty-interval reconstruction (fill_gaps) | iter-011 | — | — |
| #16 | 2026-07-07 | feat(xcheck): iter-12 — Binance cross-venue cross-check | iter-012 | — | — |
| #18 | 2026-07-07 | feat(validation): iter-13 — CPCV splitter (purge + embargo) | iter-013 | 00006 | — |
| #19 | 2026-07-07 | feat(validation): iter-14 — deflated & probabilistic Sharpe ratio | iter-014 | 00007 | — |
| #20 | 2026-07-07 | feat(validation): iter-15 — PBO (probability of backtest overfitting) | iter-015 | 00008 | — |
| #21 | 2026-07-08 | feat(validation): iter-16 — stationary block bootstrap CIs | iter-016 | 00009 | — |
| #22 | 2026-07-08 | feat(costs): iter-17 — Kraken cost model (fees + margin) | iter-017 | 00010 | — |
| #23 | 2026-07-08 | feat(validation): iter-18 — performance statistics | iter-018 | 00011 | — |
| #24 | 2026-07-08 | feat(registry): iter-19 — trial-registry hash chain | iter-019 | 00012 | — |
| #25 | 2026-07-08 | feat(validation): iter-20 — acceptance suite (recovery + null) | iter-020 | 00013 | — |
| #26 | 2026-07-08 | fix(validation): iter-21 — numeric-param type guards (T0006) | iter-021 | — | T0006 |
| #27 | 2026-07-08 | feat(validation): iter-22 — injected-leak acceptance test | iter-022 | 00014 | — |
| #28 | 2026-07-08 | feat(validation): iter-23 — SPA / White reality check | iter-023 | 00015 | T0003 |
| #30 | 2026-07-08 | feat(backtest): iter-24 — explicit-cost backtester engine | iter-024 | 00016 | — |
| #31 | 2026-07-08 | feat(benchmark): iter-25 — B0 buy-and-hold + B1 vol-target | iter-025 | 00017 | — |
| #32 | 2026-07-08 | feat(benchmark): iter-26 — B0/B1 bar-to-beat report on real BTC | iter-026 | 00018 | — |
| #33 | 2026-07-08 | feat(benchmark): iter-27 — 200-day regime gate (prior survivor) | iter-027 | 00019 | — |
| #34 | 2026-07-08 | docs(benchmark): iter-28 — gated BTC benchmark panel | iter-028 | 00020 | — |
| #35 | 2026-07-08 | feat(benchmark): iter-29 — §9.6 cost-stress panel on the BTC benchmarks | iter-029 | 00021 | — |
| #36 | 2026-07-08 | feat(benchmark): iter-30 — inverse-vol majors basket generator (B2) | iter-030 | 00022 | — |
| #37 | 2026-07-08 | feat(benchmark): iter-31 — B2 inverse-vol basket bar-to-beat (basket vs | iter-031 | 00023 | T0007 |
| #38 | 2026-07-08 | feat(benchmark): iter-32 — complete the basket family (B3 gate + B4 shor | iter-032 | 00024 | T0010 |
| #39 | 2026-07-08 | feat(benchmark): iter-33 — bootstrap-CI significance sections (Phase-3 e | iter-033 | 00025 | T0007 |
| #40 | 2026-07-08 | feat(benchmark): iter-34 — calendar-year regime slices (Phase-3 exit bar | iter-034 | 00026 | — |
| #43 | 2026-07-08 | docs(open-topics): elevate T0007 — full-history basket is A1's opening A | — | — | T0007 |
| #46 | 2026-07-08 | feat(infra): iter-38 — T0003 D2 capture pipeline live (partial) | iter-038 | 00027 | T0003 |
| #47 | 2026-07-08 | feat(tick): iter-39 — tick-derived bar reconciliation + true VWAP | iter-039 | 00028 | T0004 |
| #48 | 2026-07-08 | fix(capture): heal book desync via unsubscribe-then-resubscribe | — | — | T0003 |
| #49 | 2026-07-08 | feat(features): iter-40 — A1 causal feature primitives | iter-040 | 00029 | — |
| #50 | 2026-07-08 | feat(features): iter-41 — complete A1 feature substrate (trend_agreement | iter-041 | 00030 | — |
| #51 | 2026-07-08 | feat(tick): iter-42 — complete-dataset reader + full-history BTC/EUR rec | iter-042 | 00028 | T0004 |
| #52 | 2026-07-08 | docs(tick): iter-43 — full-universe full-history tick reconciliation | iter-043 | — | T0004 |
| #53 | 2026-07-08 | docs(alpha): iter-44 — spec the A1 vol-targeted long/flat/short trend bo | iter-044 | — | T0004, T0007, T0010 |
| #54 | 2026-07-08 | docs(capture): T0003 incident resolved + host re-aligned to CI GHCR imag | — | — | T0003 |
| #61 | 2026-07-08 | docs(open-topics): resolve T0004 (reconciliation exit-bar confirmed) | — | — | T0004 |
| #62 | 2026-07-09 | feat(benchmark): iter-44 — full-history dynamic-composition basket + fin | iter-044 | 00032 | T0004, T0007, T0010 |
| #63 | 2026-07-09 | feat(alpha): iter-45 — A1 book assembler + kill-bar harness | iter-045 | 00031 | T0009 |
| #64 | 2026-07-09 | feat(alpha): iter-46 — A1 kill-bar verdict (first validated Bucket-A sur | iter-046 | 00031 | T0009 |
| #65 | 2026-07-09 | docs(research): iter-47 — A1 net-of-cost reality (gated-B1 stays deploya | iter-047 | 00031 | T0009 |
| #66 | 2026-07-09 | docs(research): iter-48 — cost-optimized A1 (the short's carry is the ki | iter-048 | — | — |
| #67 | 2026-07-09 | docs(research): iter-49 — A1 long/flat capstone (net-of-cost superior, 2 | iter-049 | — | T0009 |
| #68 | 2026-07-09 | feat(alpha): iter-50 — net-of-cost head-to-head verdict helper | iter-050 | — | T0009 |
| #69 | 2026-07-09 | docs(research): iter-51 — A2 orientation informed by A1's cost arc | iter-051 | — | — |
| #70 | 2026-07-09 | feat(alpha): iter-52 — A2 Donchian TSMOM ensemble book | iter-052 | 00033 | — |
| #71 | 2026-07-09 | docs(research): iter-53 — A2 kill-bar verdict + two instrument findings | iter-053 | 00033 | T0009, T0011 |
| #72 | 2026-07-09 | feat(alpha): iter-54 — benchmark-relative worst-slice diagnostic | iter-054 | — | T0009 |
| #74 | 2026-07-09 | docs(research): iter-55 — dynamic B3/B4 catch-up; the benchmark family r | iter-055 | — | T0010 |
| #75 | 2026-07-09 | feat(registry): iter-56 — schema v3, first-class variant field (T0013) | iter-056 | — | T0013 |
| #76 | 2026-07-09 | docs(research): iter-57 — phase-4 close-out, decisions drain, T0016 | iter-057 | — | — |
| #77 | 2026-07-09 | feat(risk): iter-58 — §10 drawdown governor + threshold backtest on the | iter-058 | 00034 | — |
| #78 | 2026-07-09 | feat(risk): iter-59 — combination trial P1 adopted (cap + governor on th | iter-059 | 00035 | T0016 |
| #79 | 2026-07-09 | docs(research): iter-60 — phase-5 stress suite on the adopted combined s | iter-060 | — | T0010, T0016 |
| #80 | 2026-07-09 | docs(research): iter-61 — final system spec, runbook draft & pre-registe | iter-061 | — | — |
| #81 | 2026-07-09 | feat(registry): iter-62 — exact key-set validation (T0015) | iter-062 | — | T0013, T0015 |
| #82 | 2026-07-09 | feat(portfolio): iter-63 — combined-system builder (record 33's pipeline | iter-063 | 00036 | — |
| #83 | 2026-07-09 | docs(research): iter-64 — holdout-procedure dry-run; paired-index CI con | iter-064 | — | — |
| #84 | 2026-07-09 | docs(research): iter-65 — 2026 partial-year-stub probe (feeds T0009) | iter-065 | — | T0009, T0011 |
| #85 | 2026-07-09 | docs(research): iter-66 — T0009 consequence tables + A2 scaling-bug corr | iter-066 | — | T0009 |
| #87 | 2026-07-09 | docs(research): iter-68 — PBO selection-inflation read on the benchmark | iter-068 | — | — |
| #88 | 2026-07-09 | docs(research): iter-69 — A1-long/flat start-date sensitivity (feeds T00 | iter-069 | — | T0009 |
| #89 | 2026-07-09 | docs(research): iter-70 — A1-long/flat cost-stress read (completes the T | iter-070 | — | T0009 |
| #90 | 2026-07-09 | docs(research): iter-71 — night-audit fixes across iters 057-070 | iter-071 | — | T0016 |
| #91 | 2026-07-09 | feat(alpha): iter-72 — ratified kill bar, trials 34/35, holdout look pre | iter-072 | 00037 | T0009, T0017 |
| #92 | 2026-07-09 | docs(research): iter-73 — holdout look (EQUALS), GO to paper, phase-5 cl | iter-073 | — | T0017, T0018 |
| #95 | 2026-07-10 | docs(research): iter-74 — A2 native-4h arms: three adopts, first family- | iter-074 | 00033 | T0009, T0011 |
| #96 | 2026-07-10 | docs(research): iter-75 — cadence sweep closes the A family at 40/40 | iter-075 | 00033 | — |
| #97 | 2026-07-10 | docs(research): iter-76 — cross-frequency combination design (T0011 unbl | iter-076 | 00038 | T0011 |
| #98 | 2026-07-10 | feat(portfolio): iter-77 — cross-frequency helpers (daily→intraday expan | iter-077 | 00038 | — |
| #99 | 2026-07-10 | docs(research): iter-78 — night-audit fixes (T0011 index sync) | iter-078 | — | T0011 |
| #101 | 2026-07-10 | feat(config): iter-079 — phase-6 kickoff: adapter verification, key cere | iter-079 | 00039 | T0005, T0014 |
| #102 | 2026-07-10 | feat(portfolio): iter-080 — cross-frequency combination adopted (trial 4 | iter-080 | 00037, 00038 | T0009, T0011, T0017, T0018 |
| #103 | 2026-07-10 | feat(portfolio): iter-081 — fixed-weight combination adopted (trial 44) | iter-081 | 00038 | T0018, T0019 |
| #104 | 2026-07-10 | feat(portfolio): iter-082 — record-44 builder + concordance core | iter-082 | 00040 | — |
| #105 | 2026-07-10 | feat(engine): iter-083 — the shadow node (store, cycle, node, CLI) + wor | iter-083 | 00041 | T0018 |
| #106 | 2026-07-11 | feat(engine): iter-084 — the engine on the VPS (role, watchdog, gate ops | iter-084 | 00042, 00043 | T0018 |
| #107 | 2026-07-11 | feat(backfill): iter-085 — the 15m bar substrate for Bucket B (T0012) | iter-085 | 00044 | T0012, T0022 |
| #108 | 2026-07-11 | feat(alpha): iter-086 — B1 family opening (conditioning overlay; trial 4 | iter-086 | 00045 | T0016 |
| #109 | 2026-07-11 | feat(alpha): iter-087 — B1 trial 46 (window-only, reject); both overlay | iter-087 | 00045 | T0022 |
| #110 | 2026-07-11 | feat(risk): iter-088 — §10 portfolio limits (gross, net band, margin flo | iter-088 | 00046 | T0016 |
| #111 | 2026-07-11 | docs(open-topics): iter-089 — T0023 B2 derivatives-positioning data sour | iter-089 | — | — |
| #112 | 2026-07-11 | feat(derivatives): iter-090 — B2 funding substrate (Binance Vision backf | iter-090 | 00047 | T0023 |
| #116 | 2026-07-12 | feat(config): iter-093 — three-tier topology Role A (always-on NAS pull/ | iter-093 | 00048 | T0003, T0029 |
| #117 | 2026-07-12 | feat(config): iter-094 — Role B (NAS gate-verify + telemetry) | iter-094 | 00049 | T0003, T0020, T0029, T0030 |
| #120 | 2026-07-13 | fix(capture): stop the dead-man reporting green while the disk is full ( | — | — | T0032 |
| #121 | 2026-07-13 | fix(capture): keep the book congruent with Kraken's depth window (T0008) | — | — | T0008 |
| #122 | 2026-07-14 | fix(capture): make the capture writer restart-safe — T0036/T0037 + T0032 | — | — | T0032, T0035, T0036, T0037 |
| #123 | 2026-07-14 | docs(infra): spec 00050 v2 — redundant capture rewrite + T0036 resolutio | — | 00050 | T0036 |
| #127 | 2026-07-14 | feat(infra): iter-096 — Role C redundant capture (spec 00050) (1 of 2) | iter-096 | 00050, 00051 | T0033 |
| #129 | 2026-07-15 | feat(infra): iter-097 — ops-node compute tier OPS-1…3 (spec 00051) | iter-097 | 00051 | T0047 |
| #130 | 2026-07-15 | feat(infra): Grafana alerts to Slack alongside email (T0047, phase one) | — | — | T0047 |
| #131 | 2026-07-15 | feat(capture): wall-clock hour finalization for sparse segment trees (T0 | — | — | T0046 |
| #132 | 2026-07-15 | feat(infra): iter-098 — the 1-second L2 primitive panel (spec 00052, OPS | iter-098 | 00052 | T0014 |
| #133 | 2026-07-15 | docs(open-topics): T0048 — Alloy tailer dies on container recreation | — | — | — |
| #137 | 2026-07-16 | docs(config): iter-099 — capture exit bar verified, T0003 closed | iter-099 | — | T0003 |
| #138 | 2026-07-16 | feat(trades): iter-100 — REST trade-backfill, a provably complete trade | iter-100 | 00053 | T0052, T0053, T0054 |
| #139 | 2026-07-16 | refactor(trades): derive the Kraken altname instead of hardcoding it (re | — | 00053 | T0055 |
| #141 | 2026-07-17 | feat(config): iter-101 — OPS-5 offload + T0058 NFS pivot: the overlay wr | iter-101 | 00054 | T0044, T0056, T0057, T0058, T0059, T0061, T0062 |
| #143 | 2026-07-17 | fix(liquidations): iter-102 — the poller stops re-submitting at source ( | iter-102 | 00055 | T0060 |
| #144 | 2026-07-17 | docs(config): resolve T0060 — poller fix deployed to ops and verified | — | 00055 | T0060 |
| #145 | 2026-07-17 | feat(infra): iter-096 — Role C redundant capture (spec 00050) (2 of 2) | iter-096 | 00050 | T0039 |
| #147 | 2026-07-18 | feat(data): iter-103 — OPS-6 Loop: dataset topology + zcrypto data excha | iter-103 | 00056, 00057 | T0067, T0068 |
| #148 | 2026-07-18 | feat(infra): fleet users/groups migration — ops + capture/engine (spec 0 | — | 00057 | — |
| #149 | 2026-07-19 | docs(open-topics): pre-6a topic-state sync — T0063 resolved, gate-export | — | — | T0063 |
| #152 | 2026-07-19 | fix(panel): settle-watermark so an un-healed hour is never permanently c | iter-106 | 00052 | T0014, T0024, T0065, T0066 |
| #153 | 2026-07-19 | chore(open-topics): resolve T0070 (host-cruft cleaned) + record T0066 op | — | — | T0066, T0070 |
| #154 | 2026-07-19 | feat(engine): iter-107 — zcrypto engine soak-check (realized-OOS-vs-back | iter-107 | 00058 | T0064 |
| #155 | 2026-07-20 | feat(engine): iter-108 — soak-check gates the realized governor/cap fing | iter-108 | 00059 | T0072, T0073 |
| #156 | 2026-07-20 | docs(open-topics): iter-109 — gate-export profiled, super-linear hypothe | iter-109 | — | T0069 |
| #157 | 2026-07-20 | feat(engine): iter-110 — gate-export incremental scoring (T0069 structur | iter-110 | 00060 | T0069 |
| #158 | 2026-07-20 | fix(engine): fold the execution environment into the gate-cache fingerpr | — | 00060 | T0074 |
| #159 | 2026-07-20 | feat(cli): iter-111 — soak-check's secondary null and instrument-fragili | iter-111 | 00058, 00061 | T0073 |
| #161 | 2026-07-20 | docs(open-topics): register the gate-guarantee mutation audits (T0075, T | — | — | — |
| #162 | 2026-07-20 | test(cli): pin the gate streak threshold and the dead-engine reset (T007 | — | — | T0076 |
| #163 | 2026-07-20 | docs(open-topics): T0076 → partial after PR #162 | — | — | T0076 |
| #165 | 2026-07-20 | feat(cli): iter-112 — rotating re-verification so the gate cache never t | iter-112 | 00062 | T0069, T0077 |
| #167 | 2026-07-20 | test(cli): iter-113 — pin the concordance gate's arithmetic guarantees ( | iter-113 | 00063 | T0075, T0076 |
| #168 | 2026-07-20 | test(cli): iter-112 — pin the gate-evidence guarantees and make fingerpr | iter-112 | 00060, 00062, 00064, 00065 | T0069, T0075, T0077 |
| #172 | 2026-07-21 | claude(config): grooming + auto-exec skills, memo guard, PR-open gate, a | — | 00062 | — |
| #173 | 2026-07-21 | fix(trades): total fetch-failed ids in the backfill summary (T0078) | — | — | T0078 |
| #175 | 2026-07-21 | docs(reference): T0071 — capture-era data-hygiene map (full-window verdi | — | — | T0071 |
| #176 | 2026-07-21 | feat(infra): T0086 — workspace-transport script (workstation↔ops continu | — | — | T0086 |
| #177 | 2026-07-21 | docs(open-topics): T0082 — parked-items review closes; T0088 registers t | — | — | T0082 |
| #178 | 2026-07-21 | feat(infra): T0079 — per-host Alloy-dark dead-man rules, pushed + live-v | — | — | T0079 |
| #179 | 2026-07-21 | feat(infra): T0083 — healthchecks retag + the Grafana-hc.io mutual watch | — | — | T0083 |
| #180 | 2026-07-21 | docs(open-topics): correct T0089 — the log wedge is a marginal race, not | — | — | T0089 |
| #181 | 2026-07-21 | fix(infra): drop the copytruncate logrotate policy wedging docker's log | — | 00043 | T0089 |
| #182 | 2026-07-21 | docs(open-topics): retract T0089's byte-offset model, falsified by measu | — | — | T0089 |
| #183 | 2026-07-21 | fix(infra): repair workspace-transport after its first real run + 13 rev | — | — | T0086 |
| #184 | 2026-07-22 | feat(costs): calibrate the missing spread term from our own L2 capture ( | iter-114 | 00066 | T0014 |
| #185 | 2026-07-22 | feat(universe): iter-115 — retire the spread_cap placeholder with a cali | iter-115 | 00067 | T0014, T0024 |
| #186 | 2026-07-22 | fix(data): fail closed when the universe rebuild's OHLC set is stale (T0 | — | — | T0093 |
| #187 | 2026-07-22 | fix(data): make the universe artifact name the OHLC set it was built fro | — | — | T0093 |
| #190 | 2026-07-22 | feat(logging): iter-116 — direct-ship the app's logs, retire docker.sock | iter-116 | 00068 | — |
| #191 | 2026-07-22 | feat(obs): iter-117 — app /metrics endpoints, process self-metrics, no c | iter-117 | 00069 | T0020, T0042, T0048, T0089 |
| #192 | 2026-07-23 | docs(open_topics): 2026-07-22/23 grooming — three rulings, a split, a re | — | — | T0088 |
| #193 | 2026-07-23 | docs(open-topics): verify the primary's first real prune deletion pass ( | — | 00050 | T0032 |
| #194 | 2026-07-23 | claude(skills): /zcrypto-bump-alloy — the codified fleet Alloy bump (T00 | — | 00068, 00069 | T0081 |
| #195 | 2026-07-23 | feat(costs): restamp the spread calibration on a 14.68-day window (T0091 | — | — | T0091 |
| #196 | 2026-07-23 | fix(data): fail closed when the universe rebuild's OHLC set has no usabl | — | — | T0093, T0094 |
| #197 | 2026-07-23 | feat(data): carry the canonical OHLC basket forward from the REST window | — | — | T0065 |
| #198 | 2026-07-23 | docs(research): assemble the 6b session brief and re-point four unsatisf | — | — | T0018 |
| #201 | 2026-07-24 | feat(derivatives): open-interest substrate backfill from Binance Vision | — | 00047 | T0023 |
| #202 | 2026-07-24 | claude(rules): topic updates ride the completing PR; done sub-items move | — | — | T0023 |
| #204 | 2026-07-26 | feat(capture): capture the two BTC-quoted universe legs (T0092) | — | — | T0092 |
| #206 | 2026-07-26 | fix(obs): derive the gate journal-pull lag threshold; drop the T0069 rel | — | — | T0069 |
| #207 | 2026-07-26 | feat(engine): bound the VPS engine journal at a 60-day tail (T0021, spec | — | 00070 | T0021 |
| #208 | 2026-07-26 | feat(capture): attended reboots on the capture VPSes, and a metrics tran | — | 00071 | T0027, T0100 |
| #209 | 2026-07-26 | feat(obs): watch the eight capture fault signals, six of which nothing d | — | — | T0008 |
| #210 | 2026-07-27 | feat(obs): keep internal traceability vocabulary off operator-visible su | — | — | T0096 |
| #211 | 2026-07-27 | feat(obs): bump Alloy to v1.18.0 across the fleet (T0081, the skill's fi | — | — | T0081 |
| #212 | 2026-07-27 | feat(capture): prove the reconnect path runs, then make desync recovery | — | 00072 | T0008 |
| #213 | 2026-07-27 | feat(capture): see a stream that is connected, subscribed, and silent | — | 00070, 00072, 00073 | T0101 |
| #214 | 2026-07-27 | claude(skills): the captures-rollout skill, and the event-coverage bake | — | — | T0084 |
| #219 | 2026-07-28 | docs(ops): resolve T0095 by redistribution, and make T0018's next steps | — | — | T0018, T0095 |
| #220 | 2026-07-28 | fix(infra): continuity.py prints the threshold it derived, and survives | — | — | T0097 |
| #221 | 2026-07-28 | docs(ops): the 2026-07-28 capture re-pin — record, and T0084's validatio | — | — | T0084 |
| #223 | 2026-07-28 | feat(archive): T0101's remediation — the instruments that measured the b | — | 00072, 00073 | T0101 |
| #224 | 2026-07-28 | fix(panel): the generation guard checks the tree, not just its manifest | — | 00052 | T0104 |
| #226 | 2026-07-29 | fix(config): mount the alloy config directory, so a config change reache | — | 00071 | T0109 |
| #227 | 2026-07-29 | fix(config): the alloy config that never reached the process — and the s | — | 00073 | T0101, T0109 |
| #230 | 2026-07-30 | docs(reference): correct the 00075 closeout entry — G2 live in-iteration | — | 00075 | — |
| #232 | 2026-07-30 | fix(infra): iter closeout — the archive verification instruments, re-fit | — | 00076 | T0097 |
| #233 | 2026-07-30 | docs(ops): resolve T0032 and close Stage 6a — exit bar derived, residual | — | — | T0032 |
| #235 | 2026-07-31 | fix(infra): verify-replay pages on NEW breakage, not on exit code (spec | — | 00077 | — |
| #236 | 2026-08-01 | docs(reference): spec 00077 deploy record — converged, pruned, and an Al | — | 00077 | — |
| #237 | 2026-08-01 | feat(archive): verify-replay goes incremental — checkpoint raw facts, re | — | 00078 | T0114 |
| #239 | 2026-08-01 | docs(reference): spec 00078 deploy record + T0115 — converged, verificat | — | 00078 | — |
| #240 | 2026-08-02 | fix(infra): continuity.py refuses a contaminated tail instead of trustin | — | 00079 | T0112 |
| #241 | 2026-08-02 | docs(topics): resolve T0043 — loss attribution ruled on measured evidenc | — | — | T0043 |
| #242 | 2026-08-02 | fix(ohlc): close T0098's three reach-review residuals (spec 00080) | — | 00080 | T0098 |
| #244 | 2026-08-02 | feat(engine): the two Stage-6b feeder measurements, answered (spec 00081 | — | 00081 | — |
| #246 | 2026-08-02 | feat(engine): rule T0124 and publish the sleeve-occupancy gauges it requ | — | 00081 | T0124 |
| #247 | 2026-08-02 | docs(research): ratify the §12 Stage-6b amendment — the three-rung ladde | — | 00081 | T0116, T0124 |
| #248 | 2026-08-02 | feat(cli): iter-119 — wire the §10 whole-book limits, ZEUR spot reportin | iter-119 | — | T0120, T0121, T0122, T0124 |
| #250 | 2026-08-03 | refactor(portfolio): iter-120 — rule the deployable's cost basis, split | iter-120 | — | T0090 |
| #251 | 2026-08-03 | docs(reference): iter-119 converge record — the sleeve gauge is live and | iter-119 | — | T0120, T0121, T0124 |
| #252 | 2026-08-03 | docs(research): amend §12 — the go/no-go band carries two uncertainties, | — | — | T0116 |
| #253 | 2026-08-03 | feat(registry): require run_ref to name provenance that exists (T0125 pa | — | — | T0125 |
| #254 | 2026-08-03 | docs(research): T0064 — accept the missing out-of-time evidence, narrow | — | — | T0064 |
| #255 | 2026-08-03 | docs(specs): T0073 — drop soak-check's regime-context section on a measu | — | — | T0073 |
| #256 | 2026-08-03 | feat(portfolio): T0125 — re-ground the go/no-go on a basis that can be r | — | — | T0125 |
| #258 | 2026-08-03 | feat(config): iter-124 — converge discipline becomes refusable: wave-1 g | iter-124 | 00082 | T0111 |
| #259 | 2026-08-03 | docs(reference): record the iter-119 T+24h RSS re-read — flat on both ho | iter-119 | — | T0120, T0121, T0124 |
| #260 | 2026-08-04 | feat(config): iter-125 — the converge path becomes refusable: wave-2 scr | iter-125 | 00083 | T0111 |
| #264 | 2026-08-04 | docs(topics): T0126 accepted into T0085's pre-go-live carrier — rotation | — | — | T0085, T0126 |
| #265 | 2026-08-04 | docs(reference): iter-126 — the reference-data sweep gets a home, a trig | iter-126 | — | T0113 |
| #267 | 2026-08-05 | docs(infra): iter-125 closeout — both converge paths drilled live, and t | iter-125 | 00082, 00083 | T0111 |
| #268 | 2026-08-05 | feat(grafana): iter-127 — every family that can page you is visible, and | iter-127 | 00043, 00084 | T0020, T0129, T0130 |
| #269 | 2026-08-06 | feat(infra): iter-128 — make the panel regeneration's closing checklist | iter-128 | — | T0111 |
| #272 | 2026-08-06 | feat(grafana): iter-127 — the rollout: boards, rules and all four conver | iter-127 | 00043, 00084 | T0020, T0128 |
| #273 | 2026-08-06 | feat(capture): iter-129 — resolve the venue pre-drain decision from its | iter-129 | — | T0018, T0105 |
| #276 | 2026-08-08 | feat(cli): iter-131 — the quote-aware notional ladder and the /BTC sprea | iter-131 | 00085 | T0092 |
| #278 | 2026-08-08 | feat(grafana): iter-132 — a dead canary for the engine's log plane | iter-132 | — | T0128 |
| #279 | 2026-08-09 | docs(reference): discharge the capture bake's RSS residual — no leak | — | — | T0131 |
| #280 | 2026-08-09 | docs(open-topics): T0018's Stage-6a gate is met — 28 clean days, measure | — | — | T0018 |
| #281 | 2026-08-09 | fix(engine): the dispose race reaches production — correct T0115's safet | — | — | T0115 |
| #282 | 2026-08-10 | feat(registry): iter-133 — dataset provenance is the bytes the run read, | iter-133 | 00086 | T0065 |
| #283 | 2026-08-10 | docs(open_topics): T0085 owns the nautilus bump, its real-money probe an | — | — | T0085 |
| #285 | 2026-08-10 | feat(tick): iter-134 — tape-bars, 15m bars from the captured trade tape | iter-134 | 00087 | T0065 |
| #288 | 2026-08-11 | feat(engine): iter-135 — the execution safety envelope | iter-135 | 00088 | T0018 |
| #289 | 2026-08-12 | docs(reference): pin the fleet to 6c5151d9f3af — spec 00088's execution | — | 00088 | — |
| #290 | 2026-08-12 | feat(data): iter-136 — the universe refresh's volume source reaches the | iter-136 | 00093 | T0093 |
| #291 | 2026-08-13 | feat(grafana): alert on a repeat venue degradation the latch cannot repo | — | — | T0135 |
| #293 | 2026-08-13 | feat(universe): iter-137 — the attended refresh, and the legacy fallback | iter-137 | 00093 | T0024, T0065, T0093 |
| #294 | 2026-08-14 | feat(engine): iter-138 — venue truth: the instrument map, constraint siz | iter-138 | 00089 | T0018, T0130, T0134 |
| #295 | 2026-08-14 | docs(open-topics): resolve T0136 — the capture bake's RSS residual conve | — | — | T0136 |
| #297 | 2026-08-15 | feat(engine): iter-139 — the /BTC widening: a twelve-leg symbol-keyed pi | iter-139 | 00094, 00095 | T0018, T0137 |
| #299 | 2026-08-17 | docs(reference): record the twelve-leg deploy, and resolve T0139 on the | — | 00094 | T0139 |
| #301 | 2026-08-18 | feat(engine): iter-140 — the rung-1 order path, the engine's first real | iter-140 | 00090 | T0018, T0120 |
| #302 | 2026-08-18 | refactor(runbooks): split the runbook by subsystem, and make the README | — | — | T0141 |
| #305 | 2026-08-20 | docs(reference): the 00090 deploy record, and fleet-pins becomes a state | — | 00090 | — |
| #306 | 2026-08-20 | feat(archive): iter-141 — a venue-silence discriminator for the residual | iter-141 | 00096 | T0143 |
| #308 | 2026-08-21 | docs(archive): Kraken published every venue outage days ahead — correct | — | 00096 | T0144 |
| #312 | 2026-08-21 | docs(reference): the spread calibration discloses both frozen intervals, | — | — | T0146 |
| #313 | 2026-08-21 | docs(reference): schedule the fleet around Kraken's published maintenanc | — | — | T0145 |
| #314 | 2026-08-21 | feat(archive): the reconcile cycle stops scaling with market volume (spe | — | 00097 | T0147 |
| #315 | 2026-08-21 | docs(reference): the 00097 rollout, measured — T0147 resolved at 90.9× i | — | 00097 | T0147 |
| #316 | 2026-08-22 | feat(portfolio): trial 43 recovered and absorbed — the 43-vs-44 ordering | — | — | T0148 |
| #317 | 2026-08-22 | feat(engine): iter-143 — adopted orders' fills become observable, withou | iter-143 | 00098 | T0142 |
| #318 | 2026-08-22 | docs(engine): the one-sleeve era ended — every number derived under it r | iter-144 | — | T0149 |
| #320 | 2026-08-23 | feat(engine): iter-145 — the weekly tracking-error report, the ledger re | iter-145 | 00091 | T0090 |
| #321 | 2026-08-23 | feat(engine): 1.231.0 fixes the abort, and its attended order-semantics | — | 00039 | T0115 |
| #324 | 2026-08-23 | docs(open_topics): T0103 resolves by re-homing its routine — and the dro | — | — | T0103, T0113 |
| #326 | 2026-08-24 | feat(engine): the cycle record journals the NAV it priced against, and t | — | — | T0150 |
| #329 | 2026-08-24 | feat(data): the frozen holdout gets verified — attestations, fail-closed | — | — | T0133 |
| #330 | 2026-08-24 | feat(data): one manifest contract — the zoo is removed rather than read | — | 00099 | T0132 |
| #332 | 2026-08-24 | docs(open_topics): T0151 resolved — the capture RSS step is attributed, | — | — | T0151 |
| #340 | 2026-08-27 | feat(engine): iter-147 — the external-order delivery leg is proven, and | iter-147 | — | T0018, T0085, T0152 |
| #341 | 2026-08-28 | fix(archive): iter-148 — the reconcile ledger scan is measured, cheaper, | iter-148 | — | T0044 |
| #342 | 2026-08-28 | fix(capture): iter-149 — the capture silence bars survive their re-deriv | iter-149 | 00084 | T0129 |
| #343 | 2026-08-28 | feat(infra): iter-150 — the rollout gate closes at gate-close, memory be | iter-150 | — | — |
| #345 | 2026-08-28 | feat(snapshot): iter-151 — the refdata sweep refuses on a corporate acti | iter-151 | — | T0025 |
| #346 | 2026-08-29 | feat(archive): iter-152 — bound the NAS pull's verify cost, and measure | iter-152 | 00102 | T0028 |
| #347 | 2026-08-29 | feat(capture): iter-153 — make T0037's accepted residuals observable | iter-153 | 00103 | T0037 |
| #348 | 2026-08-29 | feat(engine): iter-154 — decompose keeps the whole-book limits' share | iter-154 | — | T0120, T0121, T0124 |
| #349 | 2026-08-29 | docs(research): iter-155 — the sleeve-promotion path, ruled and then re- | iter-155 | — | T0123 |
| #350 | 2026-08-29 | docs(open-topics): split T0049 — the drill program (spec 00105) and day- | — | 00104, 00105 | T0049 |
| #351 | 2026-08-29 | docs(specs): 00106 — zcrypto engine flatten, the red button; T0158/T0159 | — | 00104, 00105, 00106 | — |
| #352 | 2026-08-30 | feat(obs): iter-156 — every alert has a runbook, and a daily pass reads | iter-156 | 00104 | T0157 |
| #356 | 2026-08-30 | fix(ops_daily): what day one showed, folded back — and T0157 resolved | — | 00104 | T0157 |
| #357 | 2026-08-30 | feat(ops_daily): iter-157 — the signals that were silently absent | iter-157 | 00107 | T0037 |
| #361 | 2026-08-31 | docs(plans): point 00040 and 00084 at committed artifacts, not vanished | — | 00040, 00084 | — |
| #363 | 2026-08-31 | feat(drill_program): iter-158 — the go-live drill program, built and run | iter-158 | 00105 | — |
| #364 | 2026-09-01 | feat(engine): iter-159 — the red button, one command that flattens the w | iter-159 | 00106 | T0159 |
| #368 | 2026-09-01 | feat(engine): iter-160 — the rest-hold plan mode, an order that stays | iter-160 | 00108 | T0158 |
| #373 | 2026-09-02 | feat(plan_review): iter-162 — the spec+plan review as a skill, battle-te | iter-162 | — | — |
| #374 | 2026-09-02 | fix(capture): iter-163 — the past-dated detector counts only a never-cap | iter-163 | 00103, 00109 | T0037 |
| #377 | 2026-09-02 | docs(open_topics): T0065's trigger names its source, and separates NAS c | — | — | T0065 |
| #378 | 2026-09-03 | fix(ops_daily): iter-164 — the daily pass reports what it measured | iter-164 | 00104 | — |
| #379 | 2026-09-03 | fix(runbooks): iter-165 — the venue-halt prose the fourth Kraken mainten | iter-165 | — | — |
| #380 | 2026-09-03 | feat(features): iter-091 — the B2 derivatives-positioning feature harnes | iter-091 | 00110 | T0023 |
| #381 | 2026-09-03 | fix(observability): iter-166 — four Grafana surfaces the venue halt disp | iter-166 | — | — |
| #382 | 2026-09-03 | docs(reference): iter-167 — the fourth venue outage gets its provenance | iter-167 | — | — |
| #386 | 2026-09-04 | fix(engine): iter-168 — the flatten verdict and the trip's sweep say wha | iter-168 | 00111 | T0160, T0162 |
| #387 | 2026-09-04 | [WIP] feat(engine): 00111 — the adapter's blind reads; parked pending na | — | 00111 | — |
| #388 | 2026-09-04 | docs(open_topics): the unpark condition for a parked pair is registered, | — | 00111 | — |
| #392 | 2026-09-04 | docs(runbooks): the read-only dry run that proves the five reads gets it | — | — | T0159, T0160 |
| #396 | 2026-09-04 | docs: the fleet doc names both vaulted-key wrappers, and spec 00106's co | — | 00106 | — |
| #399 | 2026-09-05 | docs(open-topics): T0162 — the Loki dead-men announce their clears; dril | — | — | T0162 |
| #400 | 2026-09-05 | test(engine): T0164 — the first tests and infra batch under prose.md, fo | — | — | T0164 |
| #401 | 2026-09-05 | claude(skills): cron fields are UTC on the ops host, and T0164's worklis | — | — | T0164 |
| #403 | 2026-09-05 | feat(obs): T0165–T0167 — the claims asserted only in prose become tests, | — | — | T0165, T0167 |
| #404 | 2026-09-05 | test(config): T0164 — the second tests and infra batch under prose.md, e | — | — | T0164 |
| #407 | 2026-09-05 | docs(iterations-history): T0164 — the docs batch under prose.md, seven c | — | — | T0164 |
| #408 | 2026-09-05 | docs(open-topics): T0037 — stage 1 of spec 00109 D7 is discharged, both | — | 00109 | T0037 |
| #409 | 2026-09-05 | refactor(cli): T0164 — the cli batch under prose.md, 77 files prose-only | — | — | T0164 |
| #410 | 2026-09-06 | chore(infra): T0164 — the infra code-and-config batch under prose.md, 59 | — | — | T0164 |
| #411 | 2026-09-06 | docs(infra): T0164 — the fifteen infra docs and runbook pages under pros | — | — | T0164 |
| #412 | 2026-09-06 | feat(ops): T0170 — the Kraken CLI's reads in the harness allowlist, the | — | — | T0170 |
| #413 | 2026-09-06 | test(prose): T0164 — the tests- group brought to prose.md's code bar, pr | — | — | T0164 |
| #414 | 2026-09-06 | test(infra): T0168 wave 1 — the second cleanup batch's claims carry asse | — | — | T0168 |
| #415 | 2026-09-06 | test(prose): T0164 — the tests- remainder: the nine held files and the t | — | — | T0164 |
| #416 | 2026-09-06 | fix(tests): T0169 — the cleanup's residue outside a prose commit: a sile | — | — | T0169 |
| #417 | 2026-09-06 | feat(ops): T0172 — the daily pass resolves a content read's file operand | — | — | T0168, T0172 |
| #418 | 2026-09-06 | docs(reference): T0164 — README and the docs-reference pages brought to | — | — | T0164 |
| #420 | 2026-09-06 | test(infra): T0168 wave 2 — the remaining prose-only claims asserted, th | — | — | T0168 |
| #422 | 2026-09-06 | docs(runbooks): T0173 — the ten operator procedures moved to their runbo | — | — | T0164, T0173 |
| #423 | 2026-09-06 | fix(cli): T0171 — the date-directory parsers catch the year a C int cann | — | — | T0171 |
| #424 | 2026-09-06 | feat(tooling): T0164 — the prose tripwire becomes a pre-commit ratchet, | — | — | T0164 |
| #425 | 2026-09-06 | test(infra): T0174 — the nine tests-remainder claims the prune never saw | — | — | T0168, T0174 |
| #426 | 2026-09-06 | fix(engine): T0169 — the cleanup residue closed in full: the host side m | — | — | T0169 |
| #431 | 2026-09-07 | docs(open_topics): T0176 resolved by measurement — no instrument separat | — | — | T0176 |
| #432 | 2026-09-07 | fix(capture): T0175 — a finalize failure is reported and withholds the l | — | — | T0175 |
| #435 | 2026-09-07 | fix(capture): the quarantined-rows count survives the process that spill | — | — | T0161 |
| #440 | 2026-09-07 | docs(reference): C7 — the capture pair on 06998998e876, and T0037 resolv | — | — | T0037, T0161 |
| #442 | 2026-09-07 | fix(archive): refuse an hour at a non-zero UTC offset at both boundaries | — | — | T0177 |
| #458 | 2026-09-08 | docs(open_topics): install T0180's pre-push stage and discharge the defe | — | — | T0180 |
| #461 | 2026-09-08 | fix(capture): T0185 — a daemon with nothing to capture is refused, at th | — | — | T0185 |
| #462 | 2026-09-09 | feat(engine): iter-169 — the soak's null is judged over the complete-bas | iter-169 | 00112 | T0184 |
| #463 | 2026-09-09 | fix(engine): a reconciliation that compared nothing reports no number in | — | — | T0183 |
| #469 | 2026-09-09 | test(infra): T0187's replay gains a never-observed history, and the topi | — | — | T0187 |
| #473 | 2026-09-09 | test(engine): T0192 — the week-boundary fixture reaches the arm it is na | — | — | T0192 |
| #474 | 2026-09-09 | docs(open_topics): T0197 closes as a measured non-issue — the OI null gu | — | — | T0197 |
| #475 | 2026-09-09 | fix(tests): T0196 — the kill-bar can_fail_alone fixtures prove isolation | — | — | T0196 |
| #476 | 2026-09-09 | fix(prose_tripwire): T0195 — a scoped --write-baseline refuses instead o | — | — | T0195 |
| #477 | 2026-09-09 | fix(engine): 00113 — the soak identity check refuses a NaN comparison in | — | 00113 | T0188 |
| #478 | 2026-09-09 | docs(engine): T0191 — the zero-price refusal's comment says what a carri | — | — | T0191 |
| #479 | 2026-09-09 | docs(open_topics): T0191 closes — the update #478 should have carried | — | — | T0191 |
| #481 | 2026-09-09 | fix(prose_tripwire): a shrink stops lowering the ceiling | — | — | T0189 |
| #496 | 2026-09-11 | fix(tests): T0190 — one venue opt-in flag, and the guard that holds it | — | — | T0190 |
| #500 | 2026-09-11 | fix(engine): T0198 — the re-verification slice is the run counter | — | — | T0198 |
| #508 | 2026-09-13 | fix(capture): the Alloy drift refusal says what the re-run does | — | — | T0179 |
| #510 | 2026-09-13 | fix(soak): T0186 — the rebuild caps at the configured level | — | — | T0186 |
| #511 | 2026-09-13 | fix(engine): T0194 — every journal reader validates per caller | — | — | T0194 |
| #512 | 2026-09-13 | chore(counts): the five non-zero counts, resolved or narrowed | — | — | T0178, T0183 |
| #514 | 2026-09-13 | fix(engine): T0193 — the five exits of one broken-input class | — | — | T0193 |
| #542 | 2026-09-16 | fix(engine): nautilus-trader 2.0.0rc6.dev20260915, armed and verified | — | — | T0160 |
| #544 | 2026-09-16 | chore(fleet): capture pair on 7ccd97eb7e3c, the engine rolled back | — | 00083 | — |
| #561 | 2026-09-17 | docs(topics): row #301 reads its spec; T0119 names the reserved serial | — | — | T0119 |
| #562 | 2026-09-17 | docs(topics): T0190 catches up to the guard it describes | — | — | T0190 |
| #563 | 2026-09-18 | test(venue): every skip gate matches a form; T0190 resolved | — | 00114 | T0190 |
| #564 | 2026-09-18 | claude(refine): round 13 — the trio owns the branch read; T0208 resolved | — | — | T0208 |
| #565 | 2026-09-18 | chore(deps): nautilus-trader dev20260918 — our TradeVolume fallback | — | — | T0160 |
| #566 | 2026-09-18 | docs(topics): T0210 soak verdict readership, T0199 and T0200 one door | — | — | T0199, T0200 |
| #567 | 2026-09-19 | feat(fleet): E8 lands on dev20260918, ops re-pinned, blindness measured | — | — | T0085, T0160 |
| #568 | 2026-09-19 | fix(ohlc): T0202 reach refuses a canonical frame it cannot join | — | — | T0199, T0202 |
| #569 | 2026-09-19 | test(venue): T0207 a second walk holds gate discovery | — | — | T0207 |
| #571 | 2026-09-19 | docs(topics): T0199 widened to the store door's type and key gaps | — | — | T0199 |
| #572 | 2026-09-19 | feat(ops): the daily pass reads soak-check verdicts; read shapes per sub | — | 00115 | T0210 |
| #573 | 2026-09-19 | claude(workflows): T0209 the branch pre-review fans out per task range | — | — | T0209 |
| #576 | 2026-09-20 | fix(ops-daily): the soak-verdict residues of PR #572 | — | 00115 | — |
| #577 | 2026-09-20 | fix(engine): soak-check scores the newest run that meets the floor | — | 00115 | — |
| #578 | 2026-09-20 | feat(data): T0065 the Q2 2026 OHLCVT ingest, reach over the new sibling | — | — | T0065 |
| #579 | 2026-09-21 | fix(engine): T0184 the concentration aggregate leaves no-book bars out | — | — | T0184 |
| #580 | 2026-09-21 | fix(engine): T0200 — the snapshot write refuses an unusable close | — | 00116 | T0200 |
| #583 | 2026-09-21 | test(skip-gates): T0206 the registry arguments are judged at the gate | — | 00114 | T0206 |
| #584 | 2026-09-21 | fix(engine): T0199 T0201 absent close and off-grid store refused | — | 00117 | T0199, T0201 |
| #585 | 2026-09-21 | docs(open-topics): T0027 archived, its last requirement carried by T0158 | — | — | T0027, T0158 |
| #587 | 2026-09-21 | fix(engine): the store's shortfall hint routes by the fetch's reach | — | 00117 | — |
| #594 | 2026-09-22 | feat(config): iter-170 — repair the release skill before its first cut | iter-170 | — | T0203 |
| #599 | 2026-09-23 | fix(engine): nautilus-trader dev20260921 pin, row keying, window fixes | — | — | T0159, T0160, T0163 |
| #606 | 2026-09-24 | fix(access): the relay sockets survive boot and the tunnel MTU fits | — | 00075 | — |
| #607 | 2026-09-24 | feat(cache): 00118 the engine's cache, the infrastructure half | — | 00118 | — |
| #608 | 2026-09-24 | fix(engine): the gap closes 15 min early; the window ran to flat | — | — | T0159, T0160 |
| #613 | 2026-09-25 | feat(portfolio): iter-171 — the cost basis measured at rung 1 | iter-171 | — | T0090 |
| #616 | 2026-09-26 | docs(engine): iter-172 — Rung 1's disarm records and the T2 tax verdict | iter-172 | — | T0005 |
| #617 | 2026-09-26 | chore(records): the 2026-09-26 drill day — tier run and reboot round | — | — | T0018, T0085, T0158 |
| #619 | 2026-09-26 | fix(ansible): fresh-node previews, and cache Alloy at a real 384m cap | — | 00118 | — |
| #620 | 2026-09-27 | fix(cache): R8 findings, the fleet time sources and log gaps | — | 00118 | — |
| #621 | 2026-09-27 | chore(fleet): the engine cache records — first pins, pruner, dark rules | — | 00118 | — |
| #627 | 2026-09-28 | feat(engine): 00119 — Rung 1 execution findings on the live trade path | — | 00119 | — |
| #630 | 2026-09-30 | feat(engine): 00120 — the engine-side half of the engine's cache | — | 00118, 00120 | T0213 |
| #631 | 2026-09-30 | fix(ops): the daily-pass hand-offs of 09-28/29 and T0212's strict form | — | — | T0212 |
| #644 | 2026-10-01 | feat(infra): a capture host's reconnect rate pages above 30 a day | — | — | T0205 |
| #645 | 2026-10-01 | docs(engine): the cache's live proof; T0187 and T0183 resolve on it | — | 00120 | T0183, T0187 |
| #648 | 2026-10-01 | feat(engine): iter-173 — rung 2's entry: ruling, plan helper, procedure | iter-173 | — | — |
| #652 | 2026-10-03 | feat(infra): 00121 — the observability node zcrypto-mon, shadow push | — | 00121 | T0217 |
| #653 | 2026-10-03 | fix(mon): a lax session cookie, so a Slack alert link opens its target | — | 00121 | — |
| #654 | 2026-10-03 | fix(mon): the edge answers a pre-resolving HEAD; Slack links open | — | 00121 | — |
| #655 | 2026-10-03 | chore(fleet): the observability node rolled out; T0217 partial | — | 00121 | T0217 |
| #656 | 2026-10-04 | feat(infra): 00121 — bridgehead dual-ships, comparison script, drills | — | 00121 | T0217 |
| #657 | 2026-10-04 | feat(infra): 00121 — ops dual-ships, the node pings its own dead-man | — | 00121 | T0217 |
| #658 | 2026-10-04 | feat(infra): 00121 — the cache nodes dual-ship to the node | — | 00121 | T0217 |
| #659 | 2026-10-04 | fix(infra): the node lets unattended upgrades restart Prometheus | — | 00121 | T0217 |
| #663 | 2026-10-06 | feat(infra): 00122 — the dead-man spec and plan, the shared node code | — | 00122 | T0218 |
| #666 | 2026-10-06 | feat(engine): iter-174 — rung-3 accumulation: submit target − held armed | iter-174 | 00092 | T0018, T0119, T0120, T0216 |
| #667 | 2026-10-06 | feat(infra): 00122 — the dead-man node, its hc role and its self-check | — | 00122 | T0218 |
| #670 | 2026-10-07 | feat(infra): 00123 — one Alloy version across the fleet under one tag | — | 00123 | T0219 |
| #671 | 2026-10-07 | docs(data): T0065 — the Q3 2026 OHLCVT ingest closes the reach round | — | — | T0065 |
| #673 | 2026-10-07 | doc(topics): cherry pick T0018 from 8b5fce5cf | — | — | T0018 |
| #675 | 2026-10-08 | feat(infra): 00122 — the dead-man node: checks, readers, rules, backups | — | 00122 | T0218 |
| #677 | 2026-10-08 | feat(engine): 00124 — the engine re-pin gate is the candidate preflight | — | 00124 | — |
| #681 | 2026-10-09 | docs(research): T0018 — rung 2's entry record, the box W41 to W44 | — | — | T0018 |
| #682 | 2026-10-09 | docs(records): T0217 phase 2 and T0218 sittings, the edge route | — | 00121, 00122, 00123 | T0085, T0217, T0218 |
| #683 | 2026-10-09 | feat(ops): 00123 R12 — the two-stack comparison runs from 2026-10-10 | — | 00121, 00123 | — |
| #684 | 2026-10-10 | feat(cli): T0215 — the Blockpit fallback transform of Kraken exports | — | 00126 | T0215 |
| #686 | 2026-10-11 | feat(data): 00125 — the rolling OHLC canonical, extended from the tape | — | 00125 | — |
| #688 | 2026-10-11 | docs(reference): 00125 rollout records — ops pin, rows 112–114, slots | — | 00125 | — |
| #690 | 2026-10-12 | feat(infra): 00127 — the bridgehead mirrors Caddy's apt repository | — | 00127 | — |
| #695 | 2026-10-12 | feat(data): universe refreshed from the rolling set, August sets retired | — | — | T0220 |
| #702 | 2026-10-13 | feat(alpha): iter-175 — B2 opening, the funding-extreme de-risk overlay | iter-175 | 00128 | T0016, T0023 |
| #703 | 2026-10-13 | docs(research): T0016 reads A spent and T0009, T0014 resolved | — | — | T0016 |
| #704 | 2026-10-13 | docs(reference): 00127 rollout records — deploy-log rows of R3, R5, R6 | — | 00127 | — |
| #708 | 2026-10-14 | feat(research): 00129 — every trial re-derivable from tree and hub | — | 00129 | — |
| #715 | 2026-10-14 | feat(research): 00130 — records 45 and 46 re-derived as B1 subjects | — | 00130 | T0223 |
| #717 | 2026-10-15 | feat(alpha): 00131 — B2's funding and OI features on the 4h close grid | — | 00131 | T0023 |
| #718 | 2026-10-15 | docs(research): iter-176 — holdout, DSR and fee contradictions resolved | iter-176 | — | — |
| #724 | 2026-10-16 | feat(research): iter-177 — B1 trial 3: hourly realized-vol weights on A2 | iter-177 | 00132 | T0022 |
| #725 | 2026-10-16 | feat(observability): 00121 — the paging cutover: gate, rider, R3 ready | — | 00121, 00122, 00124 | T0217 |
| #726 | 2026-10-16 | docs(topics): T0217 — the node pages main; a silence goes on each stack | — | 00121 | T0217 |
| #730 | 2026-10-18 | feat(registry): every trial run counted, an abandoned branch included | — | 00133 | T0222 |
| #731 | 2026-10-18 | feat(research): iter-178 — B1 trial 4: volume-confirmed entries, REJECT | iter-178 | 00134 | T0022 |
| #735 | 2026-10-19 | feat(research): iter-179 — B1 trial 5: hourly channel exits on A2 | iter-179 | 00135 | T0022 |
| #736 | 2026-10-19 | docs(research): iter-180 — B1 closed as attributed out; T0022 resolved | iter-180 | — | T0022 |
| #739 | 2026-10-19 | feat(alpha): 00136 — B2's ratio columns and liquidations leg, 4h grid | — | 00136 | T0023 |
| #742 | 2026-10-20 | feat(research): iter-181 — B2 trial 2: funding de-risk on ohlc-full | iter-181 | 00137 | T0023 |
| #748 | 2026-10-21 | feat(research): iter-182 — B2 trials 3–5: OI, ratio, liquidation de-risk | iter-182 | 00138 | T0023 |
| #750 | 2026-10-22 | feat(research): iter-183 — B2 trials 6–7: liquidation, funding re-entry | iter-183 | 00139 | T0023 |
| #751 | 2026-10-22 | feat(research): iter-184 — B2 signal reading: crowding forward returns | iter-184 | 00140 | T0023 |
| #752 | 2026-10-23 | feat(research): iter-185 — B2 second signal reading: untested signals | iter-185 | 00141 | T0023 |
| #755 | 2026-10-23 | feat(research): iter-186 — B2 re-risk reading: below full-long size | iter-186 | 00142 | T0023 |
| #757 | 2026-10-23 | feat(research): iter-187 — B2 trial 8: liquidation de-risk at 3.0 | iter-187 | 00143 | T0023 |
| #758 | 2026-10-23 | docs(research): iter-188 — B2 closed; T0023 resolved, B4-legs next | iter-188 | — | T0023 |
| #759 | 2026-10-24 | feat(research): iter-189 — B4 trial 1: the ratio legs on A2 | iter-189 | 00144 | T0016 |
| #760 | 2026-10-24 | feat(research): iter-190 — B4 leg reading: each leg alone and by cost | iter-190 | 00145 | T0016 |
| #761 | 2026-10-25 | feat(research): iter-191 — B4 trial 2: SOL/BTC no-borrow on rolling | iter-191 | 00146 | T0016 |
| #762 | 2026-10-25 | feat(research): iter-192 — B3 trial 1: the rank tilt on the A2 ensemble | iter-192 | 00147 | T0016 |
| #764 | 2026-10-25 | feat(research): iter-193 — B3 trial 2: the rank tilt on a 90-day score | iter-193 | 00148 | T0016 |
| #767 | 2026-10-26 | feat(research): iter-194 — B3 trial 3: the BTC overlay, B3 closed | iter-194 | 00149 | T0016 |
| #778 | 2026-10-27 | feat(engine): the tracking trip and report score the journaled book | — | — | T0150 |
| #779 | 2026-10-28 | feat(research): iter-195 — C2 lead-lag surface on ohlc-15m (reading 7) | iter-195 | 00150 | T0016 |
| #782 | 2026-10-29 | feat(research): iter-196 — C1 maker-fill realism on L2 (reading 8) | iter-196 | 00151 | T0016 |
| #783 | 2026-10-29 | docs(research): iter-197 — C1 and C2 closed after the maker-fill reading | iter-197 | — | T0016 |
| #785 | 2026-10-29 | feat(research): iter-198 — record 47 revalidated on data it never saw | iter-198 | 00152 | T0122 |
| #787 | 2026-10-30 | feat(research): iter-199 — the engine's execution cost from its ladder | iter-199 | 00153 | T0214 |
| #791 | 2026-10-30 | feat(infra): 00121 — app logs push to the node; the stream hand-over | — | 00121 | T0217 |
| #798 | 2026-11-02 | feat(research): iter-200 — the deployable re-priced at the box's rate | iter-200 | 00154 | T0214 |
| #800 | 2026-11-02 | docs(tax): T0215 — the first window passes, the connector deleted | — | 00126 | T0215 |
| #810 | 2026-11-04 | fix(observability): every shipped log line carries a level | — | 00155 | — |
| #812 | 2026-11-04 | fix(observability): no-fault lines dropped, the Logs board lightened | — | 00155 | — |
| #813 | 2026-11-04 | fix(observability): rule charts to Fleet health, cancel lines dropped | — | 00155 | — |
| #816 | 2026-11-05 | fix(engine): dust under ordermin on a flat leg logs no venue-holds line | — | 00155 | — |
| #818 | 2026-11-05 | docs(research): rung 2's exit report, spec 00092's slots read | — | 00092 | T0120 |
| #820 | 2026-11-06 | feat(engine): 00156, the engine holds Kraken's current ordermin | — | 00156 | T0224 |
| #824 | 2026-11-06 | docs(runbooks): 00122, the dead-man service's drills and surfaces' sweep | — | 00122 | T0218 |
| #826 | 2026-11-06 | refactor(infra): T0217, the fleet ships to the node, Grafana Cloud goes | — | 00121 | T0217 |
| #828 | 2026-11-06 | chore(fleet): T0217, Cloud's values leave the vault, the topic resolves | — | — | T0217 |
| #829 | 2026-11-06 | feat(engine): page a position the library's reconciliation booked | — | 00157 | — |
| #833 | 2026-11-07 | feat(engine): rung 3's arm lines, the band, the gate's live read | — | 00092 | — |
| #834 | 2026-11-08 | feat(grafana): rung 3's disarmed-boundary rule replaces armed-too-long | — | 00092 | — |
| #837 | 2026-11-08 | chore(fleet): T0218 resolved, healthchecks.io retired, X1 to X3 recorded | — | 00122 | T0218 |
| #838 | 2026-11-08 | docs(reference): rung 3's live spot-lot restore and the arming baselines | — | 00092 | — |
| #840 | 2026-11-08 | docs(topics): T0226 carries the #5315 capture's triggered fill | — | — | T0226 |
| #841 | 2026-11-08 | docs(topics): T0227, the gate level published before the holds fold | — | — | — |
| #850 | 2026-11-11 | docs(topics): T0016's C3 data-source findings, and T0228 registered | — | — | T0016 |
| #854 | 2026-11-12 | fix(engine): one Sentinel blip no longer cuts the cache proxy sessions | — | 00159 | — |
| #855 | 2026-11-12 | docs: the cache proxy quorum route rollout records | — | 00159 | — |
| #856 | 2026-11-12 | docs(open-topics): T0230, the margin floor's free margin read at connect | — | — | T0230 |
| #857 | 2026-11-12 | feat(vintage): the C3 forward recorder, its custody and versions table | — | 00158 | — |
| #862 | 2026-11-16 | docs(reference): rung 3's rollout records — pins, drills and rulings | — | 00092 | — |
| #863 | 2026-11-16 | feat(engine): a refused cancel settles an order Kraken closed short | — | 00160 | T0229 |
| #865 | 2026-11-17 | fix(engine): the startup pass cancels a restored remainder by its txid | — | 00161 | T0226 |
| #866 | 2026-11-17 | fix(engine): the boundary sink leaves the gate level to the executor | — | — | T0227 |
| #867 | 2026-11-18 | fix(engine): the margin floor reads Kraken's free margin at the pickup | — | 00162 | T0230 |
| #868 | 2026-11-18 | fix(archive): a proven venue halt books as a halt, never as L2 loss | — | 00163 | — |
| #870 | 2026-11-18 | docs: T0226 resolved by its attended session and its triggered fill | — | — | T0226 |
| #871 | 2026-11-19 | fix(scripts): iter-201 — a feed announcement ruled not a Kraken window | iter-201 | — | — |
| #875 | 2026-11-21 | fix(ops): iter-202 — DSM updates on a schedule, ops' scrape off the NFS | iter-202 | — | — |
| #879 | 2026-11-21 | docs(runbooks): iter-203 — the no-session page waits on the next order | iter-203 | — | — |
| #881 | 2026-11-21 | docs(runbooks): T0158 — A2 re-cut for a spot fill, restart rule re-trued | — | — | T0158 |
| #882 | 2026-11-22 | feat(onchain): iter-204 — BTC's on-chain series and its A1-gate reading | iter-204 | 00164 | T0228 |
| #883 | 2026-11-23 | fix(scripts): iter-205 — Kraken's re-posted notice ruled not a window | iter-205 | — | — |
| #885 | 2026-11-23 | fix(engine): iter-206 — the weekly tracking report scores no flat cycle | iter-206 | — | — |
| #886 | 2026-11-23 | fix(scripts): iter-207 — mutate-probe refuses an unparseable mutation | iter-207 | — | — |
| #889 | 2026-11-23 | docs(reference): T0158 — the drill day, F2's re-run and A2 pass | — | — | T0158 |
| #890 | 2026-11-24 | fix(ops): iter-208 — the on-chain node's memory 16g and dbcache 8192 MiB | iter-208 | 00164 | — |
| #894 | 2026-11-24 | feat(research): iter-209 — C3 BTC on-chain regime read (reading 10) | iter-209 | 00164 | T0228 |
| #895 | 2026-11-25 | feat(research): iter-210 — C3 trial 1: aSOPR's low tail as a re-entry | iter-210 | 00165 | T0228 |
| #896 | 2026-11-25 | docs(research): iter-211 — C3 trial 2 not run, C3 held to 2027-12-13 | iter-211 | 00166 | T0228 |
| #898 | 2026-11-25 | ci: T0085 — the capture image builds linux/arm64 again | — | — | T0085 |
| #899 | 2026-11-26 | fix(scripts): iter-212 — Kraken's count-change notice ruled not a window | iter-212 | — | — |
| #904 | 2026-11-27 | ci(test-suite): T0231 — the cache restart harness in its own CI step | — | — | T0231 |
| #905 | 2026-11-27 | fix(engine): iter-213 — the cover WARNING names Kraken's order report | iter-213 | — | — |
| #906 | 2026-11-27 | feat(archive): iter-214 — a fleet-dark hour waits for a late trades file | iter-214 | 00167 | — |
| #909 | 2026-11-29 | docs(infra): the 2026-07-28 ledger backup's record, both copies removed | — | — | — |
| #914 | 2026-11-30 | feat(scripts): iter-216 — a commit message's result line matches its run | iter-216 | 00169 | — |
| #915 | 2026-11-30 | feat(infra): iter-215 — converge refuses a run inside a Kraken window | iter-215 | 00168 | — |
| #917 | 2026-11-30 | refactor(tests): 00170 — large files to one read, splits proven moves | — | 00170 | — |
| #918 | 2026-11-30 | fix(engine): 00171 — the tracking measure scores Kraken's book | — | 00171 | — |
| #923 | 2026-12-01 | feat(engine): 00172, T0225 — nautilus 2.0.0rc11 and Python 3.15 | — | 00172 | T0225 |
| #926 | 2026-12-02 | feat(research): iter-217 — record 47 revalidated again, trial 66 adopts | iter-217 | 00173 | T0122 |
| #929 | 2026-12-03 | feat(engine): 00174, T0232 — the engine adopts RETAIN_UNRESOLVED | — | 00174 | T0232 |
| #931 | 2026-12-03 | docs(reference): 00174 — drill F2 passes, the retained shapes discharged | — | 00174 | — |
| #937 | 2026-12-05 | docs(reference): 00174's closure — its decisions, F2's records and pages | — | 00174 | — |
| #938 | 2026-12-06 | docs(runbooks): the flat restart after a cache outage, spot carved out | — | 00092 | — |
| #944 | 2026-12-08 | feat(engine): 00175 — rung 3 at NAV 2,500, a week decided on 3 placings | — | 00175 | — |
| #952 | 2026-12-08 | docs(reference): 00175's switch records — converge, clear, restore read | — | 00175 | — |
| #954 | 2026-12-09 | feat(engine): 00176, T0233 — the start registers orphan currencies | — | 00176 | T0233 |
| #966 | 2026-12-11 | feat(research): iter-218 — the short side's first trial | iter-218 | 00177 | — |
| #971 | 2026-12-13 | fix(engine): 00178 — the quote-silence revoke measures the pair's feed | — | 00178 | — |
| #973 | 2026-12-13 | docs(specs): 00092 D2 — the EUR.HOLD reading lands, the narrowing stays | — | 00092 | — |
| #990 | 2026-12-15 | feat(research): iter-219 — S1 trial 2, the held short: reject | iter-219 | 00179 | — |
| #991 | 2026-12-16 | docs(research): iter-220 — the down-market search stops untried | iter-220 | — | — |
| #993 | 2026-12-16 | fix(ops): 00164 — the on-chain guard goes, its timer retired by the role | — | 00164 | — |
| #995 | 2026-12-17 | feat(research): iter-221 — a daily ranking of coins, trial 69, rejected | iter-221 | 00180 | — |
| #997 | 2026-12-17 | docs(research): iter-222 — the live book on perpetuals, a mixed rail | iter-222 | — | — |
| #998 | 2026-12-17 | docs(research): iter-223 — small resting orders on perpetuals, closed | iter-223 | — | — |
| #999 | 2026-12-17 | docs(research): iter-224 — dated futures against perpetuals, no edge | iter-224 | — | — |
| #1000 | 2026-12-17 | docs(research): iter-225 — shorting new coins, stopped before any price | iter-225 | — | — |
| #1001 | 2026-12-17 | docs(research): iter-226 — the run at Tier 6 fees, only the rail moves | iter-226 | — | — |
| #1002 | 2026-12-17 | docs(research): iter-227 — shorts after Binance delistings, few cases | iter-227 | — | — |
| #1003 | 2026-12-17 | docs(research): iter-228 — C2 held against Tier 6, Upbit not measured | iter-228 | — | — |
| #1004 | 2026-12-17 | docs(research): iter-229 — shorts after Binance's Monitoring Tag stop | iter-229 | — | — |
| #1005 | 2026-12-18 | docs(research): iter-230 — shorts after a Binance perpetual's delisting | iter-230 | — | — |
| #1006 | 2026-12-18 | docs(research): iter-231 — Kraken spot margin reopens no event short | iter-231 | — | — |
| #1013 | 2026-12-19 | feat(tax): 00182 — a spot-derivatives wallet move maps to Blockpit | — | 00182 | — |
| #1014 | 2026-12-19 | feat(research): iter-232 — 26 registered trials read again at Tier 6 | iter-232 | 00181 | — |
| #1015 | 2026-12-20 | feat(research): iter-233 — 23 records of the second batch read at Tier 6 | iter-233 | 00183 | T0235 |
| #1016 | 2026-12-20 | docs(open-topics): T0237 dropped — record 36 takes no fresh trial | — | — | T0237 |
| #1017 | 2026-12-21 | feat(research): iter-234 — record 35 read at Tier 6 as reading 62 | iter-234 | 00184 | T0238 |
| #1035 | 2026-12-23 | fix(engine): iter-235 — a failed Kraken status read is asked once more | iter-235 | — | — |
| #1039 | 2026-12-25 | fix(engine): iter-236 — an order is priced at the quote's own tick | iter-236 | — | — |
| #1041 | 2026-12-26 | feat(research): 00185 — the perpetuals programme's substrate | — | 00185 | — |
| #1042 | 2026-12-27 | feat(research): iter-237 — the funding read that gates family M1 | iter-237 | 00186 | — |
| #1045 | 2026-12-29 | feat(registry): 00185 — M1's cap at 0, the list's line of 15 ruled | — | 00185 | — |
| #1046 | 2026-12-29 | fix(engine): iter-238 — only Kraken's own answer answers a cancel | iter-238 | — | — |
| #1048 | 2026-12-29 | feat(research): iter-239 — the first try of family M2, run once | iter-239 | 00187, 00188 | T0239 |
| #1051 | 2026-12-30 | feat(research): iter-240 — the second try of family M2, run once | iter-240 | 00188 | — |
| #1052 | 2026-12-30 | docs(research): 00182 — the perpetuals tax probe's result, PASS | — | 00182 | T0236 |
| #1053 | 2026-12-31 | feat(research): iter-241 — the third try of family M2, run once | iter-241 | 00189 | — |
| #1054 | 2026-12-31 | feat(research): iter-242 — record 47's third revalidation, to 2026-12-29 | iter-242 | 00190 | T0122 |
| #1066 | 2027-01-02 | fix(tax): a one-leg fill joins its order's other fill in the import | — | 00126 | — |
| #1067 | 2027-01-02 | docs(research): 00182 — the perpetuals tax probe's pass is whole | — | 00182 | T0236 |
