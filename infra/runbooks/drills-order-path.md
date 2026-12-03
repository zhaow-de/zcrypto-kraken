# Order-path drills — induce the fault where money is at stake

Nothing fires these; you open this page deliberately, inside an attended live-order probe window or rung 3's first attended week, to break the order path on purpose and prove that what the engine does next is what an operator can account for. Real money is exposed on every one of them. The telemetry-tier drills, where no money moves, live in [`drills-telemetry.md`](drills-telemetry.md); the window these are fitted around is [`engine-procedures.md#engine-probe-window`](engine-procedures.md#engine-probe-window), and the week is [`engine-procedures.md#engine-rung-3`](engine-procedures.md#engine-rung-3)'s.

**Say the letters with the page name attached, because two pages use the same ones.** The probe window carries its own **Drill A** (the rest-cancel drill) and its own **Drill B** (the disarmed refusal), both run there as part of arming, before any funded plan. They are not this page's A1, A2 or B. The anchors differ, so no link collides, but the letters an operator says out loud do: "drill B is done" means opposite things on the two pages.

Every drill below has the same seven parts: *What this proves* · *Preconditions* · *Induce* · *Must fire* · *Operator action* · *Record* · *Retire when*. Read all seven before touching anything: on this page the *Preconditions* are what stand between a drill and a live position nobody planned. E, G, F2, D and B add an eighth before *Retire when*, *Rung-3 form*: what changes when the drill runs on rung 3's armed loop. F2's carries its re-run too: the eighth part holds the re-run's hold and readings, so read it with the seven.

### Standing rules — these bind every drill below

- **Every drill here runs inside an attended probe window or rung 3's first attended week**, never beside either (no count command: the arm file and the plan file live on the engine host, outside the tree). A window's pre-probe checklist, its two arming keys and its own two drills come first, in [`engine-procedures.md#engine-probe-window`](engine-procedures.md#engine-probe-window). On the armed loop of [`engine-procedures.md#engine-rung-3`](engine-procedures.md#engine-rung-3) a drill's order is a boundary's own cycle intent and no plan file is placed: E, G, F2, D and H inside that week, one at a time, and B last, on its Sunday, each an entry in `docs/reference/drill-log.md` whose *host* clause opens `` `zcrypto`, the engine ``. Only the account owner authors and places a plan, and no funded plan is dropped inside the final 60 minutes before a 4-hourly boundary (00/04/08/12/16/20 UTC). Run `date -u` immediately before.
- **Never induce inside a published Kraken maintenance window.** Read both of Kraken's maintenance feeds whole with [`order-semantics-verification.md`](order-semantics-verification.md) §1.1's command, its `END` the induction's and, at planning time, its `START` too, at planning time and again immediately before each induction; an empty first feed is never evidence the window is clear (no count command: an induction writes no deploy-log row, and `converge.sh`'s refusal does not see it). Which entries count is the same standing rule in [`drills-telemetry.md`](drills-telemetry.md) and the converge bullet of `.claude/rules/fleet-deploys.md`.
- **A drill whose instrument is not on the host is `blocked`, never `fail`** (no count command: `tests/test_drill_log.py` reads a heading's status, not the body under it). Both instruments are in the tree: the `rest-hold` plan mode (`cli/engine/probeplan.py`'s `MODES`), an order priced `offset_pct` passive of the touch, deliberately not cancelled on the venue's acknowledgement and resting for its declared `hold_minutes`, which `rest-cancel` cannot give; and Drill B's flatten command (`cli/engine/flatten.py`), whose procedure is [`engine-procedures.md#engine-flatten`](engine-procedures.md#engine-flatten). Whether the engine host is running them is the engine row of `docs/reference/fleet-pins.md`, read at drill time. Each affected drill states its own gap in its *Preconditions*. Never run with a substitute plan mode: an order cancelled a second after it was placed exercises none of what these drills measure. The first live rest-hold order will be a drill's: `docs/open-topics/T0018-phase6-build-sequence.md` records that none has been placed.
- **No drill starts, restarts or converges the engine with a Kraken margin position open that the restart rule's test does not admit** ([`engine-procedures.md#engine-restart-margin-position`](engine-procedures.md#engine-restart-margin-position)). A2's fill is a spot buy, its probe intent carrying no `leverage`, so it opens a spot lot, which Kraken's margin positions do not list and the test neither admits nor refuses (no count command: the intent is in the owner's plan file on the engine host, outside the tree). D's restore, and a restart after another drill's leveraged order filled, wait until the position is closed, by B or by hand on Kraken, unless the test admits it.
- **One induction at a time. Revert it and verify the revert by value before the next one starts.** An instrument is never widened (no count command: it lands in a drill-log body, which `tests/test_drill_log.py` does not read): each *Induce* names exactly what to do, and anything heavier is a different act with a different blast radius (the same rule in `drills-telemetry.md`).
- **A start or a reboot moves the `.State.StartedAt` of every container it touches, which is what a `since` cell of [`fleet-pins.md`](../../docs/reference/fleet-pins.md) records — re-true every row it moved, with the revert** (no count command: a drill entry's *operator action* clause is prose). One `docker inspect <name> --format '{{.State.StartedAt}}'` per row is the whole cost; skipped, the cell keeps a value the container no longer has and no later reader can tell it from a converge-clock value.
- **The engine's own money guards are not suspended for a drill.** A kill trip during one of these is real: resting orders cancelled, every further intent refused (no count command: the kill-switch tests in `tests/test_engine_execgate.py` and the `tests/test_engine_executor*.py` files hold it), and nothing continues until a human reads and removes the file. Work [`engine.md#zcrypto-engine-exec-kill-tripped`](engine.md#zcrypto-engine-exec-kill-tripped) when that happens; do not treat it as drill noise.
- **A drill held for hours, D above all, is held inside a window a warning page reaches** (`metrics`). Until rung 3's entry that page is `zcrypto-engine-exec-armed-too-long`, a window that stays armed past six hours; rung 3's entry replaces it with `zcrypto-engine-exec-disarmed-boundary`, an engine whose gate reads below `full` across a whole 4-hourly boundary while no kill file stands. Either page is the rule working, not a fault, and the rule's section in [`engine.md`](engine.md) is its runbook.
- **The four statuses are fixed at `pass`, `fail`, `partial`, `blocked`**, and every run gets an entry in `docs/reference/drill-log.md` (no count command: a run with no entry leaves nothing in the tree to count); that file's own preamble is the entry contract. On this page the *time-to-alert* clause's device timestamp is usually this drill's to carry, D above all; where another drill measures the same route, name that drill and carry none.

### How every bound on this page was derived

A bound is derived or it is not written. Nothing below is an estimate. The derivation rules shared with the telemetry tier are in [`drills-telemetry.md`](drills-telemetry.md); these are the ones this page's bounds turn on.

- **A Grafana rule's bound is its own `for`, quoted from `infra/grafana/alerts.yaml`, plus its own group's evaluation interval.** This page names rules from four groups, and the group is a field on each rule in that file: the engine rules are `zcrypto-gate`; `zcrypto-fleet-daemon-restarted`, `zcrypto-alloy-dark-capture-primary`, `zcrypto-fleet-memory-headroom` and `zcrypto-hcio-watchdog` are `zcrypto-fleet`; `zcrypto-capture-all-streams-silent` and `zcrypto-capture-stream-silent` are `zcrypto-capture`; `zcrypto-cache-proxy-no-backend` is `zcrypto-cache`.
- **Every rule group evaluates at 60 s** (no count command: a stack setting no test pins; `tests/test_infra_alert_rules.py` copies `zcrypto-gate`'s). The number is a setting in the stack, not in this repo; how to read it from Grafana's provisioning endpoint is `drills-telemetry.md`'s rule. Re-read the interval of the group the rule you are re-deriving belongs to: the four above can move independently.
- **The engine's exporter and the cache proxy are each scraped every 60 s**, `scrape_interval` on the `engine_app` and `cache_proxy` jobs in `infra/ansible/roles/capture/files/config.alloy` (no count command: those settings are the numbers, and no test pins them), so a gauge whose value changes on the host is at most one scrape old on the observability node.
- **Add ~5 minutes of Prometheus staleness only where the series vanishes without a failed scrape** — the Alloy route of `zcrypto-engine-dark-with-exposure`, Alloy itself gone. A scrape that fails against a stopped engine marks its series stale at once, so a rule here that pages by `noDataState: Alerting` reaches Pending at its first evaluation after the failed scrape and the bound is one 60 s scrape + `for` + 60 s, no staleness term. That sum is the latest the page lands and `for` alone the earliest, since the failed scrape and the evaluation after it can both fall within seconds of the stop; so a hold stays unpaged when the engine is back inside `for` less one 60 s scrape (no count command: each rule's `noDataState` in `infra/grafana/alerts.yaml` defines the set).
- **The gate's own gauges publish only when the gate is evaluated, and that cadence is not constant** (no count command: `cli/engine/command.py`'s three `_ExecGauges.update` calls each take a fresh `gate.evaluate`). While a plan is running the executor evaluates on every 5-second tick and publishes each verdict; with no plan running it evaluates at engine start, at each 4-hourly boundary, and once a minute on its idle tick. Every kill-switch bound below assumes a plan is resting: a kill file placed on an idle engine reaches Grafana within a minute plus a scrape, a phase the bounds below do not carry.
- **A dead-man's bound is that check's own `timeout` + `grace`.** Only D reaches one (no count command: the set is this page's eight *Must fire* lists, and no entry reads them), and the numbers for `zcrypto-engine-shadow` are quoted in [`drills-telemetry.md#drill-j-prime`](drills-telemetry.md#drill-j-prime).

<a name="drill-a1"></a>

## Drill A1 — the primary reboots with an order resting, no fill — PROCEDURE

### What this proves

That an attended reboot of the capture primary, the host that also runs the engine, leaves the order path in a state an operator can account for: the capture gap healed from the secondary, the reduce-only hold latched, and the resting opener cancelled by the startup adopt pass.

It does not prove what the venue did with the order across the stop. That is G's question, whose stop is engine-only and therefore readable while the engine is down; here the host goes with it.

### Preconditions

- The window open per [`engine-procedures.md#engine-probe-window`](engine-procedures.md#engine-probe-window), the engine armed, and no intent in flight.
- **A far-from-touch order resting**: the `rest-hold` gate in the standing rules. Not runnable without it; record `blocked`.
- **The secondary read whole by value immediately before**, because it is what heals the gap this reboot opens:
  ```
  uv run python infra/scripts/grafana-query.py 'up{job="capture_app",host="zcrypto-red"}' 'min(zcrypto_capture_seconds_since_last_book_message{host="zcrypto-red"})'
  ```
  `up` reads 1 and the silence gauge reads under 120 s, the threshold `zcrypto-capture-all-streams-silent` itself carries. Anything else and the reboot is postponed: both hosts dark at once is L2 that nothing recovers.
- **The secondary-first ordering in `docs/reference/fleet.md` § Reboots does not apply and must not be followed here.** That ordering is for a fleet-wide reboot round, where a bricked kernel must land on the expendable host first. This drill reboots the primary alone and the secondary is deliberately left running; rebooting it too would remove the healer.
- Everything else in that § Reboots bullet list holds in full: ≥ 1 h from any 4h bar boundary, off the hour, in the primary's measured book-traffic trough, and right after a completed engine cycle (no count command: a reboot leaves no row in the tree; the deploy log records converges).

### Induce

The attended reboot of the primary, exactly as `docs/reference/fleet.md` § Reboots writes it. Nothing heavier, and no substitute instrument.

### Must fire

- [`zcrypto-fleet-daemon-restarted`](fleet.md#zcrypto-fleet-daemon-restarted) (warning, `metrics`): `changes(process_start_time_seconds{…}[15m]) > 0` with `for: 2m`, and three of that rule's targets live on this host: `capture_app`, `engine_app` and Alloy's own `integrations/self`. Expected, named in the entry, never chased (no count command: it lands in a drill-log body, which `tests/test_drill_log.py` does not read).
- **Nothing else, on an ~83 s reboot**, each silence derived: [`zcrypto-engine-cycle-stale`](engine.md#zcrypto-engine-cycle-stale) needs ~5 min staleness + `for: 5m` + 60 s ≈ 11 min; [`zcrypto-engine-dark-with-exposure`](engine.md#zcrypto-engine-dark-with-exposure) needs ≈12 min and on A1 has nothing to page about anyway, since no fill landed and its position node reads 0; [`zcrypto-alloy-dark-capture-primary`](observability.md#zcrypto-alloy-dark-capture-primary) needs `for: 10m` plus the same staleness; and both capture-silence rules carry `noDataState: OK`, so a host whose series have gone away leaves them Normal rather than firing.
- **Nothing for the pass's cancel of the opener going unacknowledged.** On this wheel an adopt-pass cancel ends that way: the venue cancels the order at the second asked and answers nothing the engine applies, nautilus queries the order four times and undoes the cancel about 31 s after it was sent, a flagged `OrderCancelRejected` that leaves the Cache's copy open, and the executor's `was reconciled, not received` line is a WARNING that pages nothing; the row reads `ambiguous` until the venue's own report settles it, and step 3 says what does (no count command: the timeout is the library's, and the line is `_venue_terminal_state`'s in `cli/engine/executor.py`).
- **A reboot long enough to page any of those is a finding about the reboot**, recorded as such, and not a result of this drill (no count command: it lands in a drill-log body, which `tests/test_drill_log.py` does not read).

### Operator action

The reboot's own verify-by-outcome list in `docs/reference/fleet.md` § Reboots is owed first and in full. Then the four order-path readings, in this order:

1. **The gate, by value**; the hold must be latched:
   ```
   sudo docker exec zcrypto-engine zcrypto engine exec-status
   ```
   Expect `level=reduce_only` with `restart_hold` among the reasons. The engine writes that hold unconditionally at every start and nothing clears it but a human (no count command: `write_restart_hold` at `cli/engine/execgate.py:220`, called from `command.py:752`; no line under `cli/` removes the file).
2. **The adopt pass ran and cancelled the opener**:
   ```
   sudo docker logs --since 30m zcrypto-engine | grep -E 'restored order|adopted resting order|rests at Kraken'
   ```
   A `canceling restored order <id>, <open|partial|filled> -- …` line names the order: the cache restored it under this engine's own id, the shape on the cache-enabled engine, its middle word how far it had filled. `canceling adopted resting order …` is the same cancel for an order under another id. A `… is a ledgered reducer -- left resting and re-attached` line means the row was classified a reducer and kept, which on an opener is a finding. `restored order <id> is <state> at the venue -- its stale open copy stays in the Cache and no cancel is sent` means Kraken had already closed the order while the engine was down: read the row and Kraken's closed orders for how. A CRITICAL `ledgered order <id> (Kraken <txid>) rests at Kraken (<status>) but this process's Cache does not hold it, so neither the startup pass nor a kill trip can cancel it -- cancel it by hand on Kraken's open-orders page` means the node's startup reconciliation dropped the opener and the pass's own venue read found it still resting: cancel it on Kraken's page, and record it as a finding. No line at all is a finding (no count command: the adopt pass's four lines in `cli/engine/executor.py::_adopt_resting_orders`, and the CRITICAL in `_log_resting_outside_the_cache` beside it).
3. **The ledger**, with the probe window's ledger read: the order's row carries `canceled` — on the venue's own acknowledgement, or settled from the venue's report by the executor's re-read pass on its next tick with nothing in flight after the library undid the cancel, the row's `OrderCancelRejected` event carrying `reconciliation: true` — `filled_qty 0.0`, and no `fill` lines at all; a row still `ambiguous` a minute after the timeout is the finding, with the pass's CRITICAL line or none of its lines saying why, and step 4's read then decides it: an order still resting there is cancelled by hand on that page, and one that is gone was cancelled or filled, which Kraken's closed orders and the row's `filled_qty` tell apart (drill G's record says how that reads); the intent reads `revoked`, written by the startup pass before the venue answered, unless the pass could not cancel or match the order, its ledger or venue read failed, or it latched the kill switch, when it stays `pending` — which of those a later startup settles, inside what window, and what the entry records past it, the `revoked` outcome's paragraph under [`engine-procedures.md#engine-probe-window`](engine-procedures.md#engine-probe-window) says.
4. **Kraken's own open-orders view**, by hand. The engine's belief and the venue's are two readings; compare them.

Clear the hold only if the window continues, per the probe window's own step.

### Record

Entry `A1`. Beyond the standard clauses: the measured reboot gap in seconds, the venue's state for the order when the host came back, and whether the reconciler booked the window's capture gap and then healed it from the secondary. Write the entry once, after the reconciler has had its chance: it books hour H only at the first `:12`/`:42` tick after H+2 h, and no status means "verdict pending".

### Retire when

`_adopt_resting_orders` is absent from `cli/engine/executor.py`, at which point a restart no longer classifies resting orders and there is nothing here to exercise, or the engine no longer shares a host with capture, at which point a primary reboot is not an engine event at all.

<a name="drill-a2"></a>

## Drill A2 — the primary reboots and a fill lands while it is down — PROCEDURE

### What this proves

That a fill the engine was not present to hear is reconciled into its ledger at startup, and that the operator is left holding a real position they can account for. This is the scenario the account owner named; its exposure is probe-sized money, not a drill artefact.

The startup pass compares each preserved row against the quantity the venue reports, and only a venue figure that is higher writes anything: a `reconciled` event carrying the delta and the venue's total, plus a WARNING naming both figures. A repair is not counted as a fill: `zcrypto_exec_fills_total` and the fee counter do not move for it, because there is no per-fill detail and no fee behind the venue's aggregate.

### Preconditions

- **A spot fill, not a leveraged one**: the probe plan's intent is a buy carrying no `leverage` (`cli/engine/probeplan.py` reads its absence as spot), so the fill opens a spot lot and the host's return is an engine start with no Kraken margin position open, which the restart rule in the standing rules leaves to its own reads. Before the reboot `kraken positions -o json` on the workstation prints `{}`; a margin position there is the restart rule's case, and A2 waits until it is closed. The rule itself stands for a leveraged probe until a live read on this pin lifts it (the version record's *When the operating rule lifts*).
- A1's preconditions in full, with one difference: the plan's one intent is a spot `rest-hold` buy — a `symbol` from the basket quoted in EUR (`size_probe_order` refuses a `/BTC` pair at placement), `side` `buy`, `action` `open`, `mode` `rest-hold`, a `notional_eur` at probe size, `hold_minutes` up to 60, and no `leverage` key — at an `offset_pct` under 100 × the pair's tick ÷ its bid, which prices it one tick under the bid (`size_order` floors the price to the tick; a larger `offset_pct` rests further down). The reboot is induced as soon as it rests. A probe plan prices a `rest-hold` passive, its `offset_pct` positive (`cli/engine/probeplan.py`), so a fill while the host is down is likely on a liquid pair but not certain: a run where nothing fills is recorded `partial` and re-run. That is real money at probe size, and a fill leaves a real lot open.
- **Know before you start that `matched` will read 0 here, and that this is not a finding.** The node's startup reconciliation applies the fill before the executor is built (`on_start` in `cli/engine/node.py`), so neither the external counter nor the fill counters see it; on this pin it applies it to the order's state alone and opens no position (upstream #5209, step 1). What `zcrypto_exec_external_events_total{disposition="matched"}` reads across a restart is G's Record.

### Induce

The same attended reboot as A1, with the `rest-hold` buy resting one tick under the bid when the host goes down.

A reboot pasted by hand after a resting read comes too late: an order one tick under the bid can fill within seconds. The reboot is fired on the host by `infra/scripts/drill-a2-reboot-on-rest.sh`, started as root by the coordinator — the one reboot of the primary a session starts — once the plan is staged and before it is placed, with the plan id, a deadline in seconds and `live`; it reboots the moment the plan's order rests at Kraken unfilled, and any other line it logs means no reboot. Its copy to the host is an `infra/scripts/host-run.sh zcrypto` run of its own before the start, the script's text inside the block as a quoted here-document written to `/tmp/drill-a2-reboot-on-rest.sh`, and the copy's sha256 compared with the tree's before the start. It is started detached, its output to a log; after the boot the log's `REST` line gives the reboot's start and the order, and the script and its log are removed from the host.

### Must fire

A1's set, unchanged: `zcrypto-fleet-daemon-restarted` and nothing else on an ~83 s reboot.

[`zcrypto-engine-dark-with-exposure`](engine.md#zcrypto-engine-dark-with-exposure) does not fire on a healthy reboot, even though a position is now open: its scrape node needs 10 unbroken minutes below 1 and a reboot never reaches that. D is the drill where it fires.

### Operator action

1. **Read the repair, by value.** In the ledger, the row carries a `reconciled` event with the delta and the venue's total; in the log, `sudo docker logs --since 30m zcrypto-engine | grep -E 'reconciled against the venue'` names both figures. No event and no line is a finding (no count command: the ledger and the log live on the engine host, outside the tree), and two readings in the probe window's step 4 explain one before anything else does ([`engine-procedures.md#adopt-pass-by-txid`](engine-procedures.md#adopt-pass-by-txid)): the row marked `ambiguous` in the ledger read, because it recorded no Kraken txid for the pass to match, or the engine's CRITICAL line `the venue's orders could not be read at startup`, which leaves the row unread and refuses plans until a restart. Read Kraken's own trades page for the fill either way. Then the lot, in the same log: `sudo docker logs --since 30m zcrypto-engine | grep -E 'bounded fill|the venue holds'`. On this pin a spot buy filled while the engine was down reaches the order's state and no position, upstream #5209 still open (the version record's *For the next pin*): expect the node's WARN `Applied <n> bounded fill(s) for <symbol>.KRAKEN on <account> to order state only, with no resolvable position (…): exposure and PnL may need manual reconciliation`, `<n>` the trades the fill took, and the executor's `the venue holds <quantity> <symbol> where the Cache reads <figure> -- the position gauge takes the venue's figure at <moment>` for the drill's coin, its Cache figure short of Kraken's by the lot, 0 when the book held none of it, with `zcrypto_exec_position` carrying Kraken's figure. Both are recorded, and neither is a finding; a line naming another coin is that coin's own difference, not the drill's. Neither line, the Cache reading the lot, is #5209 moved live, and is recorded as that.
2. **Confirm the repair moved no fill counters**: from the workstation, `uv run python infra/scripts/grafana-query.py 'zcrypto_exec_fills_total{host="zcrypto"}' 'zcrypto_exec_fees_eur_total{host="zcrypto"}'` against their pre-reboot values. A number, never `(no series)` (no count command: the reading is a live Grafana query taken at drill time).
3. **Read venue truth** with the probe window's venue-truth read, and `kraken extended-balance -o json` beside it: the lot is in the coin's balance, and `kraken positions -o json` still prints `{}`. The lot is real; decide deliberately whether it is held or sold now, by hand on Kraken. D's input is a margin position, which a spot lot is not.
4. **A venue figure lower than the ledger's is the dangerous direction.** It latches the kill switch unless Kraken's trade history is read and covers the ledger: a shortfall there trips it, and so do a row with no Kraken txid and a history read that failed, the CRITICAL `the venue's trade history could not be read for the withdrawal check -- the order's figure decides` (`_trades_cover` and `_reconcile_adopted_row` in `cli/engine/executor.py`). Nothing is repaired, and `sudo cat /var/lib/zcrypto-engine/exec/kill` names the order and both quantities. That is [`engine.md#zcrypto-engine-exec-kill-tripped`](engine.md#zcrypto-engine-exec-kill-tripped)'s withdrawn-fill path, not a drill outcome to clear and move past. When the history covers the ledger there is no trip, and a WARNING `adopted order <id> reads <quantity> filled on its order figure against the <quantity> recorded here, and the venue's trade history covers the ledger -- the figure is …` names the short figure and what it means; `the library's copy without its fills applied` is a cold start's copy of the order, and on `Kraken's order report as this engine read it` read the order with `kraken query-orders <txid> --trades -o json` and its trades with `kraken query-trades <trade txids> -o json` on the workstation, and record the difference in the entry.

### Record

Entry `A2`: the venue's figure, the ledgered figure, the delta, that the fill counters did not move, the `the venue holds` line or its absence, and the lot left open in base units. The `matched` reading is recorded as *0, by design*, with a pointer to G. The entry retires A2's `blocked` row of 2026-09-26 in `docs/reference/drill-log.md`, whose *retire when* names this re-cut for a spot-only fill.

### Retire when

`_reconcile_adopted_rows` is absent from `cli/engine/executor.py`, or the engine no longer shares a host with capture.

<a name="drill-b"></a>

## Drill B — the red button — PROCEDURE

### What this proves

**Decision-to-flat**: how long it takes, in wall-clock minutes, from an operator deciding to close everything to the account actually being flat. That is the number an operator needs before promising anything about a bad afternoon, and nothing in this system has produced it.

**What stops the clock is venue truth.** The command's exit 0 is its own final read, taken the moment its writes finish, so a clock stopped on it measures decision-to-*verdict*, not decision-to-flat. Stop it on Kraken's own pages.

### Preconditions

- **B's instrument is the host wrapper, not the command.** `zcrypto engine flatten` is in the tree, and `infra/ansible/roles/engine/templates/zcrypto-flatten.sh.j2` renders it to `/usr/local/sbin/zcrypto-flatten` on an engine converge; the procedure is [`engine-procedures.md#engine-flatten`](engine-procedures.md#engine-flatten). Whether the host has it is the engine row of `docs/reference/fleet-pins.md`, read at drill time. Absent, a run booked against B is `blocked` with that reason, "wrapper not deployed", never "not built" and never `fail` (no count command: `tests/test_drill_log.py` reads a heading's status, not the body under it).
- The subject is a real position and a real balance: D's end state, or a margin position a funded leveraged plan opened for B in this window, plus a small spot balance. Flattening an already-flat account measures nothing.
- The window open and attended, with the owner present. This is the one drill whose whole point is a human deciding.

### Induce

The flatten command, per [`engine-procedures.md#engine-flatten`](engine-procedures.md#engine-flatten): `sudo zcrypto-flatten` reads the plan, `sudo zcrypto-flatten --execute` presses it (the wrapper is what an operator types; `zcrypto engine flatten` is the in-container form). That section is the authority on how to run it; this section owns only the drill around it.

### Must fire

**Not [`zcrypto-engine-exec-kill-tripped`](engine.md#zcrypto-engine-exec-kill-tripped), and its absence is not a finding.** The wrapper's order is kill file first, then `systemctl stop` on the unit, then a proof it is `inactive` (`zcrypto-flatten.sh.j2`). The exporter is therefore gone within a scrape or two of the kill file being written, so that rule never accumulates its `for:`, whether the engine was running a plan, idle, or already dark as D's response. Read the kill file on the host instead of waiting for it. What does arrive: pressed against a running or idle engine, the stop leaves the unit down, so [`zcrypto-engine-cycle-stale`](engine.md#zcrypto-engine-cycle-stale) pages between 5 and ≈7 min and, while a position was open, [`zcrypto-engine-dark-with-exposure`](engine.md#zcrypto-engine-dark-with-exposure) between 10 and ≈12 min, on the clocks Drill D's Must fire derives; both are expected, and the entry records their arrival. Beside them, on the same derivations, [`zcrypto-cache-proxy-no-backend`](cache.md#zcrypto-cache-proxy-no-backend) pages between 2 and ≈4 min, the cache proxy stopping with the unit, and [`zcrypto-engine-exec-not-evaluated`](engine.md#zcrypto-engine-exec-not-evaluated) between 10 and ≈12 min; the entry records them too. Against a dark engine, B run as D's response, nothing new pages.

Two exceptions:

- **The stop-failure true positive.** If the unit is still active after `STOP_WAIT_SECONDS` the wrapper exits 1 with the kill already latched and the engine still running, and a page arriving from that state is the rule's designed true positive. Work it; do not read it as drill noise.
- **`zcrypto-engine-dark-with-exposure`, already firing when B is run as D's response, does not clear when the position closes.** Its position node reads the largest exposure over a 24 h lookback of a gauge the dark engine is not publishing, so a hand-flattened account leaves that node where it was. It clears when the engine is back and publishing zeros, or when the last reading ages out of the lookback, and the second is not an all-clear.

### Operator action

The measurement is the operator action: note the decision time, run the procedure, and stop the clock on venue truth reading flat: no order resting, positions empty and balances EUR-only, read with the probe window's venue-truth read rather than from anything the engine reports about itself. The open-orders half is read on Kraken's own Open Orders page, since the venue-truth read carries no orders.

The kill file the flatten placed stays until a human clears it. Read it (`sudo cat /var/lib/zcrypto-engine/exec/kill`) before removing it, exactly as after any other trip.

### Record

Entry `B`: decision-to-flat in minutes, what was open when the clock started, what each leg cost to close, anything the procedure could not close on its own, and the four pages the Must fire names — their arrival times and channels, or, when B was run against a dark engine, that nothing new arrived.

### Rung-3 form

On rung 3's armed loop B is the first attended week's last drill, on its Sunday, its subject the rung's whole book, the EUR 1,000 sleeve. Press it inside the 16Z gap once the 16Z boundary's plan has ended, [`engine-procedures.md#rung-3-re-birth`](engine-procedures.md#rung-3-re-birth) item 1's plan read: `sudo zcrypto-flatten --execute` latches the kill file and stops the unit, and the flatten's sells do not enter the exec ledger. Once `zcrypto-engine-cycle-stale` and `zcrypto-engine-dark-with-exposure` have landed, restart the engine inside the same gap by [`engine-procedures.md#rung-3-after-a-restart`](engine-procedures.md#rung-3-after-a-restart) — its boot read against Kraken's balance export, which the flatten left EUR and dust — and clear the restart hold, the gate then reading `level=none`, `reasons=kill_switch`; read the kill file and remove it, the gate reading `level=full`, `reasons=-`. Only then [`engine-procedures.md#rung-3-re-birth`](engine-procedures.md#rung-3-re-birth), all before 20Z, the 20Z boundary the birth: `exec/series-start` rewritten to 20Z, so the engine's tracking trip refuses the flatten's week, the one holding the new start, whose 16Z cycle would otherwise be scored against the flattened book 20Z journals; the Monday after opens the first scored week, once the 20Z boundary runs at `full` and journals a fill — `exec-20.json` reading `level: "full"` with a fill filed under it. The entry carries the re-birth's readings beside the drill's: the opening holdings' EUR sum, `exec/series-start` before and after, the new birth, and that `exec-20.json` reading.

### Retire when

`flatten` is absent from `cli/engine/command.py` again, i.e. the red button was replaced rather than never built.

<a name="drill-d"></a>

## Drill D — the engine goes dark with a position open — PROCEDURE

### What this proves

That the one alert nothing else covers actually pages a phone (a position above the rule's dust floor at last sight with the engine's scrape gone), and how long an operator stays unaware of an unwatched position. Every other drill on this page is about an engine that is still answering.

### Preconditions

- **A real margin position open, opened for this drill by a funded leveraged `execute` plan the owner places in the window while the engine runs**, read by value from the ledger and from venue truth immediately before. A2's end state was this input until its re-cut for a spot fill, whose lot is not. Not the probe window's own open-plan positions: their later steps close them through the engine, and D's restore waits for the position to close, or for the restart rule's test to admit it. A flat account cannot trip this rule (no count command: its node C in `infra/grafana/alerts.yaml` holds the floor) and the run would be `blocked`.
- The window attended and the phone in hand; the page arriving is the deliverable, not the rule's internal state.
- **The telemetry plane read green by value immediately before**, because this rule fires on two routes and only one of them is this drill's (no count command: the rule's `B` node in `infra/grafana/alerts.yaml` carries both; D's *Induce* takes one):
  ```
  uv run python infra/scripts/grafana-query.py 'count(up{host="zcrypto"}) or on() vector(0)' 'up{job="engine_app",host="zcrypto"}'
  ```
  The count reads above 0, one per scrape target on the primary, and the engine's `up` reads 1. A primary whose Alloy is already dark makes the page unattributable, and the run would book a telemetry incident's `activeAt` as its own measurement. An empty result is never a zero.
- **Never induce this drill by stopping the primary's Alloy.** That is the rule's other route, and the primary's Alloy is not an instrument any drill on either page may touch (no count command: the induction lands in a drill-log body, which `tests/test_drill_log.py` does not read).

### Induce

On the engine host (`ssh zcrypto`), stop the engine and hold. Engine only: never a reboot, never the Alloy beside it.

```
sudo systemctl stop zcrypto-engine
```

**Hold past ≈12 min so the drill's own page lands.** Do not hold to six hours to see the log-dead rule: that is six hours of a real open position with nothing watching it.

### Must fire

**Four pages inside a twelve-minute hold, on four clocks, and only the third is D's own**, plus two more that arrive only if the hold runs for hours.

- [`zcrypto-cache-proxy-no-backend`](cache.md#zcrypto-cache-proxy-no-backend) (critical, `metrics`) first, between 2 and ≈4 min: the cache proxy stops with the engine unit, its static target then carries no series, and the rule's `or on() vector(0)` reads that as 0, under its threshold of 2, at the first evaluation after the first failed scrape, inside one 60 s scrape + 60 s of the stop; + `for: 2m`. It is the stop's own consequence, not a fault of the cache: the engine's start brings the proxy back with it.
- [`zcrypto-engine-cycle-stale`](engine.md#zcrypto-engine-cycle-stale) (critical, `metrics`) next, between 5 and ≈7 min. It is an instant read of a gauge the stopped container no longer publishes, so it goes Pending by NoData at the first evaluation after the first failed scrape, inside one 60 s scrape + 60 s of the stop, and pages `for: 5m` after that.
- [`zcrypto-engine-dark-with-exposure`](engine.md#zcrypto-engine-dark-with-exposure) (critical, `metrics`) between 10 and ≈12 min, on the exporter route, the only one this drill induces (no count command: D's *Induce* stops the engine alone, never the Alloy beside it). Its scrape node reads the scrape's value on a static target, so the `up` series stays present reading 0 within one 60 s scrape of the container going away; + `for: 10m` + 60 s, and no staleness term. On the other route, the primary's Alloy going dark, the same rule takes ≈16 min, derived in that section; the difference between the two is how long the exposure has actually been unwatched. Quote whichever route the run induced.
- [`zcrypto-engine-exec-not-evaluated`](engine.md#zcrypto-engine-exec-not-evaluated) (warning, `metrics`) between 10 and ≈12 min: the gate's last-evaluation stamp goes stale with the container and that rule also pages by NoData from the first failed scrape, one scrape + `for: 10m` + 60 s.
- [`zcrypto-engine-log-dead`](engine.md#zcrypto-engine-log-dead) (critical, `metrics`) only past 6 h: its `[6h]` count window, `for: 0s`, + 60 s (no count command: that rule's own entry in `infra/grafana/alerts.yaml` holds both). A shorter hold leaves it quiet, and that silence is not a clean bill.
- The engine's own dead-man `zcrypto-engine-shadow` goes down at its `timeout` + `grace` = 4 h 35 m (quoted in [`drills-telemetry.md#drill-j-prime`](drills-telemetry.md#drill-j-prime)), bringing `zcrypto-hcio-watchdog` ≈7 min behind it.
- **Two rules stay quiet and prove nothing by it**: `zcrypto-venue-snapshot-stale` and `zcrypto-fleet-memory-headroom` both carry `noDataState: OK`, so a series that has gone away leaves them Normal.

### Operator action

**The drill is what the responder does with the page, so work it from the page and not from here.** Open [`engine.md#zcrypto-engine-dark-with-exposure`](engine.md#zcrypto-engine-dark-with-exposure) from the notification, on the phone, and follow it from the top: ruling out the plane first, then reading the engine directly, and only then reaching for B. Whether the responder stops at the discriminator or reaches B is the finding; prompting them from this page destroys it.

Then restore, once the position is closed — by B, or by hand on Kraken — or once the restart rule's test admits it (the standing rules):

```
sudo systemctl start zcrypto-engine
```

and confirm by value: `up{job="engine_app",host="zcrypto"}` back at 1, the position gauge publishing again, and `sudo docker exec zcrypto-engine zcrypto engine exec-status` showing the restart hold re-latched.

**No [`zcrypto-fleet-daemon-restarted`](fleet.md#zcrypto-fleet-daemon-restarted) on the restore**: `changes(…[15m]) > 0` must hold through `for: 2m` with a pre-stop sample still in the window, so a return ≈13 min or more after the last scrape stays unpaged, and D's hold is past ≈12 min. Name it in the entry either way; never chase it.

### Record

Entry `D`, with the three timestamps on the Slack path: the rule's `activeAt`, the Slack message, and the phone. Beyond those: which pages arrived and in what order, the measured time-to-page against the ≈12 min bound and which route it was, which page the responder acted on first, and whether they stopped at the discriminator or went on to flatten.

### Rung-3 form

On rung 3's armed loop the exposure is the rung's own book, held round the clock, and no margin plan is placed: stop the engine inside a gap once the boundary's plan has ended, [`engine-procedures.md#rung-3-re-birth`](engine-procedures.md#rung-3-re-birth) item 1's plan read, the position gauge reading the held legs above the rule's floor. *Must fire* is this section's, on the exporter route. The restore is [`engine-procedures.md#rung-3-after-a-restart`](engine-procedures.md#rung-3-after-a-restart) from its boot read: the restore lines at Kraken's quantity with no `(EXTERNAL)` line, and the hold cleared after its reads. A responder who reaches B from the page presses it on the whole book: that is B's rung-3 form taken there, its restart, kill-file clear and re-birth owed as that form orders them.

### Retire when

`zcrypto-engine-dark-with-exposure` is absent from `infra/grafana/alerts.yaml`.

<a name="drill-e"></a>

## Drill E — the kill switch, and E′ the phone-reachable halt — PROCEDURE

### What this proves

Three things, and the third is the one nothing establishes.

1. That a hand-placed kill file revokes a resting order within the executor's 5-second tick and drops the gate to `level=none`.
2. That the alert half reaches Slack inside its bound, so a switch left engaged is noticed rather than forgotten, which is the failure mode that rule exists for.
3. **As E′: that the halt is reachable at all from outside the workstation.** The master plan asks for a halt an operator can reach from anywhere; whether the fleet's access path delivers one from a phone is untried.

### Preconditions

- The window open, the engine armed, and **a plan resting**, the `rest-hold` gate in the standing rules. Without a resting order the kill file revokes nothing and only the alert half is exercised (no count command: `cli/engine/executor.py`'s `_poll`, the revoke path, is unreachable with no active intent).
- **`zcrypto_exec_kill_tripped` reads 0 by value immediately before**:
  ```
  uv run python infra/scripts/grafana-query.py 'zcrypto_exec_kill_tripped{host="zcrypto"}'
  ```
  A kill file already present means the alert is already firing, and the `activeAt` this run reads belongs to an earlier trip. Not 0 ⇒ clear the existing file first (reading it, per [`engine.md#zcrypto-engine-exec-kill-tripped`](engine.md#zcrypto-engine-exec-kill-tripped)), or record `blocked`.
- **The ≈7 min bound assumes the plan is resting when the file lands, and an idle engine's page comes within a minute of it**: the gate publishes only when it is evaluated (the derivation rules above), so a kill file placed on an idle engine waits for the idle refresh, up to a minute, and the measured page time carries the refresh's phase rather than the tick's (no count command: `cli/engine/command.py`'s three `_ExecGauges.update` calls each take a fresh `gate.evaluate`).
- **For E′ only**: the phone in hand with an ssh client installed on it. A device with no client is `blocked`; the induction never landed (no count command: `tests/test_drill_log.py` reads a heading's status, not the body under it). A device with a client that the access path refuses is E′'s finding, recorded `fail`; that is the question E′ was run to answer.

### Induce

On the engine host, place the file. Presence is the whole protocol; contents are informational.

```
sudo touch /var/lib/zcrypto-engine/exec/kill
```

**A hand-placed file is empty, and an engine-written one is not**: the engine records the reason that tripped it. That difference is what step 3 of the operator action reads, and it is the only thing distinguishing this drill's file from a real trip found later.

<a name="drill-e-prime"></a>

#### E′ — the phone-reachable halt

The same placement, made from the phone: an ssh client on the device, the fleet's own access path, and the one-line command above unchanged. Nothing about the engine changes; what is being timed is the human half, from the moment of decision to the gate reading `level=none`, with every step taken on the device and none on the workstation. E′'s own precondition above, the last *Preconditions* bullet, is what decides `blocked` from `fail`. Record the device and the client by name: the answer is a property of that pair, and a later reader cannot infer it.

### Must fire

- [`zcrypto-engine-exec-kill-tripped`](engine.md#zcrypto-engine-exec-kill-tripped) (warning, `metrics`) at ≈7 min. Derived: the executor evaluates the gate on its 5-second tick while a plan is running and publishes the verdict from every evaluation (no count command: `cli/engine/executor.py`'s `_evaluate` publishes each verdict it reads), so the gauge reads 1 within one tick; + one 60 s scrape + `for: 5m` + the 60 s group interval. A value read on a series that is present throughout, so no staleness term applies.
- **Nothing else.** `zcrypto-engine-cycle-stale` and `zcrypto-engine-dark-with-exposure` both need the exporter to be gone, and the engine is running and answering throughout this drill.
- Not a page, but the reading that says the revocation happened: the intent journals `revoked` and its order row reaches a terminal `state`.

### Operator action

1. **Within about five seconds the gate reads `level=none`.** This read is E′'s stop-clock:
   ```
   sudo docker exec zcrypto-engine zcrypto engine exec-status
   ```
   `reasons` lists `kill_switch` alongside whatever else the gate is refusing on.
2. **The resting order is revoked**, not merely refused: read the ledger with the probe window's ledger read and confirm the intent's `revoked` outcome and the row's terminal state. A row still open means the cancel is outstanding at the venue; read Kraken's open orders before concluding anything.
3. **Reset is a hand act, and it starts with reading the file, not removing it**:
   ```
   sudo cat /var/lib/zcrypto-engine/exec/kill
   ```
   Empty ⇒ this drill's own file. Carrying a reason ⇒ the engine tripped itself while you were here, and [`engine.md#zcrypto-engine-exec-kill-tripped`](engine.md#zcrypto-engine-exec-kill-tripped) is the section to work; a withdrawn fill in particular needs the ledger reconciled against venue truth before the file goes. Then `sudo rm /var/lib/zcrypto-engine/exec/kill` and confirm `exec-status` is back to `level=full`.
4. **The page clears within three minutes of the reset at most — the idle refresh, a scrape and the rule's evaluation, a minute each — and the lag is the gauge's cadence rather than a stuck alert.** With the plan already gone the next publish is the executor's idle refresh, and `exec-status` runs in its own process and publishes nothing. Read the reset from `exec-status`; do not wait on the alert to confirm it, and do not re-place the file because the page is still up.

### Record

Two entries, `E` and `E′`.

`E` carries the measured file-to-`level=none` interval, the measured file-to-Slack interval against the ≈7 min bound, and the ledger row's terminal state. `E′` carries the device and client by name, the decision-to-`level=none` time, and whether the access path worked at all; a refusal there is E′'s result, recorded `fail`.

### Rung-3 form

On rung 3's armed loop the resting order is a boundary's own cycle intent, its maker order resting under the 15-minute box, and no `rest-hold` plan is placed. Place the kill file while the plan's first intent rests — the ledger read shows its row `accepted` and the intent `pending` — and the intent is revoked within a tick, the plan's later intents refused with `not run -- intent <n> was revoked mid-flight`, `<n>` the revoked intent's index; an order the market reached first has filled in part, and the fill is the book's. Leave the file through the next boundary, whose reads are this form's: its plan entry in `exec-<HH>.json` reads `accepted` with every intent `refused` under `kill_switch` — a kill file placed by hand trips nothing in the process, and the walls that accept a plan read the process's own trip, not the gate's level — and its `accum-<HH>.json` reads `status: ok` with the plan's id and its legs `placed`, `zcrypto_exec_gap_eur` holding each leg's whole delta: drill H's shape. A draft record reading `refused` is not this drill's: it is a refusal of the draft's own — an in-process trip of any cause, a drawdown trip among them, an unread startup reconciliation, a plan a wall refuses, a draft that could not complete — and its plan entry's reasons or the engine's log name which. Then operator action step 3's reset; the disarmed rule reads no boundary while a kill file stands, and `zcrypto-engine-exec-kill-tripped` keeps paging until the reset.

### Retire when

`KILL_FILE` is absent from `cli/engine/execgate.py`, at which point the file is no longer the halt, or `zcrypto-engine-exec-kill-tripped` is absent from `infra/grafana/alerts.yaml`, which retires the alert half alone and leaves the rest of this section standing.

<a name="drill-f2"></a>

## Drill F2 — the engine loses its socket with an order resting — PROCEDURE

### What this proves

What the executor does when the venue becomes unreachable from the engine's side with an order resting, and above all that the order may still be resting at Kraken afterwards with nothing in this process able to reach it.

The expected sequence, from `cli/engine/executor.py`: the first tick on which one of the resting intent's revokers crosses revokes it — normally the gate's failed venue re-read (`venue_not_online`), else 30 s of quote silence (`quote_silence`) or, on a build with the stale-socket watchdog, its freeze (`socket_down`), in the order the rung-3 form below sets out — and the cancel is attempted exactly once, no retry and no fallback; it cannot reach the venue, so within a further 30 s the intent is journaled `ambiguous` with a CRITICAL line and the plan's remainder is dropped. About a minute end to end, and at the end of it the venue's state is unknown to the engine by construction.

### Preconditions

- The window open, the engine armed, and a resting plan: the `rest-hold` gate.
- **The order is priced far from the touch.** It may survive the whole drill at the venue; a marketable one can fill while the engine is blind to it, which is A2's scenario arriving on a path with no reboot to explain it.
- **Read the engine container's network by value before disconnecting it.** The compose project is `/opt/zcrypto-engine` and its template declares no `networks:` key, so the network is that project's default; confirm the name on the host rather than typing it from this page:
  ```
  sudo docker network ls --filter name=zcrypto-engine
  ```
- **Write the reconnect command down before running the disconnect.** A revert that exists only in your head is one interruption away from a live engine with no venue (no count command: what an operator wrote down before a drill leaves no record the tree reads).

### Induce

On the engine host, the coordinator disconnects the engine container from that network:

```
sudo docker network disconnect <the network> zcrypto-engine
```

The container is bridge-networked with `127.0.0.1:9102:9102` published (`infra/ansible/roles/engine/templates/compose.yaml.j2`), so `disconnect` applies to it, unlike the fleet's host-networked Alloy containers, which Docker refuses to disconnect from any network.

### Must fire

- **Nothing during a hold under 4 minutes, then [`zcrypto-engine-error-logs`](engine.md#zcrypto-engine-error-logs) (critical, `logs`) after the reconnect**, on the lines the ring held (below). The silence during the hold is a coverage finding, not a quiet fleet: every rule that would notice keys on the exporter or on the log stream, and all of them are slower than the entire behaviour this drill measures (no count command: `infra/grafana/alerts.yaml`'s rules on the engine's series are the set, and no entry reads it).
- **The executor's own re-cancel, on its first tick after the reconnect with nothing in flight**: `re-cancelled <id> (Kraken <txid>) -- it rested at Kraken (<status>) after a cancel this engine could not get answered; its row reads canceled` at WARNING, which pages nothing. Its three CRITICAL lines page [`zcrypto-engine-error-logs`](engine.md#zcrypto-engine-error-logs) after the reconnect as the strand's line does: `the re-read pass could not read the ledger or the venue on 3 ticks`, `the re-read pass's cancel of <id> raised or was refused` and `the re-cancel of <id> could not be journaled`; [`engine.md#zcrypto-engine-error-logs`](engine.md#zcrypto-engine-error-logs) step 2 says what each asks for (no count command: the lines are `_reread_pass`'s and `_recancel`'s in `cli/engine/executor.py`, and whether Kraken's REST edge answers after the socket's return is the venue's act).
- Between 5 and ≈7 min into the hold, [`zcrypto-engine-cycle-stale`](engine.md#zcrypto-engine-cycle-stale) (critical, `metrics`): the disconnect removes the published-port endpoint, so the scrape fails and the cycle gauge is stale from that scrape, Pending by NoData at the next evaluation and paging `for: 5m` after it.
- [`zcrypto-engine-dark-with-exposure`](engine.md#zcrypto-engine-dark-with-exposure) stays quiet while the account is flat: its position node reads the largest exposure at last sight, which is 0 on a flat account. If the order filled before the socket went — or a position left open by an earlier drill or plan is still standing, which these *Preconditions* do not forbid — this run has become D on a shorter clock and that page lands between 10 and ≈12 min.
- **The engine's CRITICAL line does not reach Loki while the socket is down**, so [`zcrypto-engine-error-logs`](engine.md#zcrypto-engine-error-logs) cannot fire during the hold (no count command: `cli/logging/ship.py`'s `LokiShipHandler` is the engine's one route to Loki). The engine ships its own logs in-process to the Loki `ZCRYPTO_LOKI_URL` names, so with no network the line sits in a bounded in-memory ring until the reconnect and pages after it; a long enough cut may evict it. Read it from the host, never from Loki alone.

### Operator action

1. **During the hold, watch the intent reach `ambiguous`.** `docker exec` needs no network, so both reads still work:
   ```
   sudo docker logs --since 30m zcrypto-engine | grep -E 'ambiguous|no venue answer'
   ```
   and `sudo docker exec zcrypto-engine zcrypto engine exec-status`.
2. **The coordinator reconnects**: `sudo docker network connect <the network> zcrypto-engine`, then `up{job="engine_app",host="zcrypto"}` back at 1 by value.
3. **Read the engine log for the re-cancel, then Kraken's open orders by hand.** On its first tick after `Reconnect succeeded` with nothing in flight, the executor's re-read pass reads the venue for the row the unanswered cancel left open and cancels the order by its txid on the bare client, logging `re-cancelled <id> (Kraken <txid>) -- it rested at Kraken (<status>) after a cancel this engine could not get answered`; Kraken's open orders then no longer carry it. The row reads `canceled` with a `recancelled` event, and the intent stays `ambiguous`: it was terminal at the strand, and the row is the re-cancel's record. Read a `recancelled` row against Kraken's closed orders and the positions page: the cancel's answer is not read, so a fill landing between the pass's read and its cancel closes the row `canceled` all the same, and reaches the row — a `fill` line after the `recancelled` event, credited with what the Cache holds beyond the row, which is less than the fill where the cut's own fills did not reach the stream — when the stream delivers it, and is on Kraken's page alone when it does not. A hand-placed kill file still sweeps nothing on this path.
4. **Clear it deliberately when the pass did not.** A CRITICAL `the re-read pass could not read the ledger or the venue on 3 ticks` or `the re-read pass's cancel of <id> raised or was refused` line means the order may still rest, and so does the pass's own line missing three ticks after the later of `Reconnect succeeded` and the library's `OrderCancelRejected(…, reason='INFLIGHT_TIMEOUT', …)` line that ends the last cancel of the order, the freeze's or the revoke's: where the intent stranded before the freeze, the freeze cancels the order the first timeout re-opened, the pass waits on that cancel in flight, and its timeout comes about 31 s after the freeze CRITICAL. A direct cancel in the Kraken web UI always works (no count command: the venue's behaviour). A restart inside the inter-cycle gap works too: its adopt pass finds the order's row by the Kraken txid the row recorded and cancels the opener, logging `canceling adopted resting order <txid>`. If the boot logs the CRITICAL `ledgered order <id> (Kraken <txid>) rests at Kraken (<status>) …` line instead, the node's startup reconciliation dropped the order and the restart did not cancel it: cancel it on Kraken's page. Read Kraken's positions page before taking that route: if the order filled, a margin position is open and the restart waits for it to close unless the restart rule's test admits it (the standing rules). Note the wall-clock time it rested, from the disconnect to the cancel.

"The order dies with the socket" is re-cancel-on-reconnect, delivered by the executor's re-read pass<!-- T0018 -->: this drill measures it — the time from `Reconnect succeeded` to the pass's line, and to the order leaving Kraken's open orders — and records a pass whose line did not come as the finding it is.

### Record

Entry `F2`: how long the order rested at the venue, whether the intent journaled `ambiguous` inside the derived ~60 s, the endpoint on each `socket <endpoint> is down` and `socket <endpoint> is back` line — the execution socket's name, and whether its return arrives under the string its drop carried, are unmeasured offline, and the rollout's first hour in Loki reads them first, that socket dropping about hourly — the re-read pass's line and its time after `Reconnect succeeded` — or the CRITICAL line that says it could not read or cancel — the WARNING `the re-read pass could not read the ledger or the venue while socket … is down` before the return, where a read into the cut closed a return's arm, and how many ticks read into the cut; and, where Kraken's closed orders show the order gone before the pass's line, which of the two the pass logged, `re-cancelled …` or `… raised or was refused` with the venue's text under it: Kraken's answer to a cancel of a txid already closed, unmeasured, to be recorded in `docs/reference/adapter-verification/`; where the order filled in whole or in part while the execution socket was down, whether that fill reached the stream after the socket resubscribed — a `fill` line on the row after the pass's `reconciled` line, its `trade_id` the venue's, or no `fill` line at all — unmeasured, the fill credit's premise, recorded there too; which page fired if any, and how the order was finally cleared. A hold too short for any rule to fire is recorded as exactly that: `pass` on the executor's behaviour, with the coverage gap named.

### Rung-3 form

F2's re-run after rung 3's first week rests its order the probe-window way, on the owner's own `rest-hold` plan in an attended probe window, on the owner's ruling of 2026-11-21, recorded in `docs/research/14.phase6-decisions.md`. Everything in this paragraph after the resting order holds for the re-run unchanged: the three revokers, the freeze, the hold, and the readings the entry records. Operator action step 1's `ambiguous` comes about 60 s into the cut and does not end the hold, which runs to the freeze CRITICAL. In week 1, on rung 3's armed loop, the resting order was a boundary's own cycle intent, its maker order at the touch, and no `rest-hold` plan was placed: cut the container while the plan's first intent rests, the induction above unchanged. Three paths can revoke the resting intent, taken in each tick's order. The account-wide stale-socket watchdog runs first: 30 s after the `socket <endpoint> is down` line, the client's report of the drop, it freezes the loop — its CRITICAL `the execution watchdog froze the loop -- socket <endpoint> down past the 30s grace …` naming the endpoint and the grace — revokes the intent with `socket_down` if it still rests, and sends a cancel for each order the Cache holds open. Then the resting intent is polled against the tick's gate verdict, its level checked ahead of its quotes: the gate re-reads Kraken's REST `SystemStatus` once its cached reading is 30 s old, the re-read fails in the cut, and the intent is revoked with `venue_not_online` — normally the first of the three, within about half a minute of the cut and the failed read's own time. Last comes the quote silence, 30 s after the last quote before the cut, revoking with `quote_silence`. The freeze CRITICAL's text names `socket_down` whichever path revoked the intent. The row ends `ambiguous` — on the cancel the library undoes, the CRITICAL `intent <n> of plan <id>: OrderCancelRejected was reconciled, not received -- the venue never answered -- the plan stops here`, or at the ack wait, `intent <n> of plan <id>: no venue answer within 30s of the cancelling -- the plan stops here` — the cut's own terminal; `revoked` is a partial cut's, the data socket alone down and the cancel's ack still reaching the engine. The freeze refuses each new intent from its CRITICAL to `the execution watchdog's freeze lifted -- the sockets are back and the re-read pass has settled`, the span `zcrypto_exec_watchdog_frozen` reads 1; the scrape is cut with the container, so it shows the 1 only where a scrape fell between the reconnect and the lift. Hold the cut until the freeze CRITICAL has logged on the host, 30 s after the drop's report; with no `socket <endpoint> is down` line, or no freeze CRITICAL, by two minutes into the cut, reconnect, and the entry records the absence as the watchdog's finding — the revoke was then `venue_not_online` or `quote_silence`. After the reconnect the re-read pass re-cancels the order by its txid, operator action step 3's line, and the freeze lifts. The entry records the reason the revoke named, read rather than predicted: an intent ending `revoked` journals it among its `reasons`, and one ending `ambiguous` journals the ambiguity's reason alone. There the row's first `OrderPendingCancel` event, written as the cancel was sent, times the revoke against the freeze CRITICAL: on the freeze's tick it was `socket_down`; on an earlier tick it was `venue_not_online` or `quote_silence`, which neither the journal nor the log tells apart, and the entry records it as that, with its time from the cut. Beside it go the cut's time, the `socket <endpoint> is down` line's time, the freeze's span, and the string on the execution socket's `socket <endpoint> is down` line against the one on its `socket <endpoint> is back` line: a return under another string is the stale entry that holds the freeze ([`engine.md#zcrypto-engine-exec-watchdog-frozen`](engine.md#zcrypto-engine-exec-watchdog-frozen)). A fill during the cut is the book's, and the re-read pass's holdings read takes it in.

**The first engine image that states `RETAIN_UNRESOLVED` takes this form as its venue read, inside the gap of its own converge**, the open item under *Owed checks not discharged by this pass* in `docs/reference/adapter-verification/2.0.0rc11.dev20261201.md`. One gap carries, in order: [`engine-procedures.md#rung-3-after-a-restart`](engine-procedures.md#rung-3-after-a-restart) item 1's reads and the converge of the new digest; the boot's reads and the hold cleared for the drill's window; the cut, held to the freeze CRITICAL, and the reconnect; the restart the cut owes, under the same step; and, on a pass, the hold cleared again, the drill's passing readings being what that step's item 5 takes for the record's item at this one restart, where the item still reads OPEN and its rewrite follows in a pull request of its own, opened that day; the whole sequence is done before the gap closes 15 minutes ahead of the next boundary. It starts where two hours of the gap remain and no cache slot falls inside them, clear of Kraken's windows by the feeds read whole at planning and again immediately before. The readings that pass, in order: no line `REJECTED by the venue (INFLIGHT_TIMEOUT)` and no `OrderCanceled was reconciled` for the plan's order; the intent stranded at CRITICAL by `OrderCancelRejected was reconciled, not received -- the venue never answered` about 31 s after the row's `OrderPendingCancel`, or by the ack deadline's `no venue answer within 30s of the cancelling`; the row `ambiguous`, its events carrying the flagged `OrderCancelRejected` where the first sentence fired; after `Reconnect succeeded`, `re-cancelled <id> (Kraken <txid>) -- it rested at Kraken (ACCEPTED) after a cancel this engine could not get answered; its row reads canceled`; the row's next event an unflagged `OrderCanceled`; Kraken's closed orders showing the order `canceled` with `vol_exec` 0, and its open orders empty; `the execution watchdog's freeze lifted`; then, at the restart the cut owes, a stop that logs neither `Submission recovery incomplete` nor `unhandled exception`, and a boot whose `cache restore: N order(s)` counts no order of the drill's, with no `stale open copy` line naming it. A reading that fails: one of those lines absent or its opposite present; the order open at Kraken, or the freeze standing, three ticks after the later of `Reconnect succeeded` and the library's `OrderCancelRejected(…, reason='INFLIGHT_TIMEOUT', …)` line that ends the freeze's own cancel of the order, about 31 s after the freeze CRITICAL where the intent stranded before it; or the plan's order filled. On a fail, or with the gap running out before the second clear, the rollback to the previous digest in the same gap is the first route of [`engine-procedures.md#engine-rollback-across-the-recovery-policy`](engine-procedures.md#engine-rollback-across-the-recovery-policy), on its three reads, and its second where one does not hold. It is taken while the gap still holds its three reads, the restart step's item 1 reads, the converge of the previous digest, that image's boot reads and its clear; a hold or a pause across the boundary instead, which is what is left past that point, costs the week and is the owner's to choose. A pass is this drill's entry in `docs/reference/drill-log.md` and the owed item rewritten DISCHARGED with the entry's date, the two in one pull request opened the day of the pass and apart from the week's records, and both restarts in `docs/reference/rung3/days.md`. What this read does not show stays in the record's *For the next pin*.

### Retire when

`_ACK_WAIT` or `_QUOTE_SILENCE` is absent from `cli/engine/executor.py`, or the engine container stops being bridge-networked in `infra/ansible/roles/engine/templates/compose.yaml.j2`, at which point `docker network disconnect` is no longer the instrument and the induction has to be re-derived before the drill is re-run.

<a name="drill-g"></a>

## Drill G — restart with an order resting, and the reduce-only hold — PROCEDURE

### What this proves

Three things, in the order they can be observed, and the first is unverified in this repo.

1. **What the venue does with a resting GTC order across an engine stop.** `ExecStop` is a compose down and nothing cancels resting openers before the process exits, so the answer is Kraken's, not the engine's, and it is readable only while the engine is down (no count command: `cli/engine/executor.py`'s `_adopt_resting_orders` acts on the first tick after a start).
2. That the restart latches the reduce-only hold (no count command: `tests/test_engine_command.py::test_engine_startup_latches_the_restart_hold` holds it).
3. That the adopt pass attaches every matched row before it cancels that row's opener (no count command: `cli/engine/executor.py`'s `_adopt_resting_orders` attaches a row before its own cancel call). That ordering is what puts a fill landing during the stop into its own row rather than into nothing; the pass finds that row by the Kraken txid it recorded when the order was accepted, since after a restart the order is named by its txid.

**G is the measurement cancel-on-stop is waiting on.** That enhancement is ruled only once G says what the venue actually does, so do not "fix" the behaviour first and then run the drill against the fix.

### Preconditions

- The window open, the engine armed, a resting plan: the `rest-hold` gate in the standing rules.
- **The stop lands inside the 4-hourly inter-cycle gap** (boundaries 00/04/08/12/16/20 UTC). Run `date -u` first: a stop that kills a running cycle costs that boundary's record and confuses everything this drill measures.
- No intent in flight beyond the resting one.

### Induce

On the engine host, the coordinator stops the unit. Engine only, no reboot and no converge:

```
sudo systemctl stop zcrypto-engine
```

**Read Kraken's open orders in the web UI while the engine is down.** That reading is deliverable 1 and it is unrepeatable: once the engine is back, the adopt pass has already acted on whatever was there. Read Kraken's positions page too: the `rest-hold` plan shape carries leverage, so if the order filled while the engine was down a margin position is open, and the start waits for that position to close unless the restart rule's test admits it (the standing rules). Then the coordinator starts it again:

```
sudo systemctl start zcrypto-engine
```

### Must fire

- **Nothing, if the engine is back inside 1 minute.** The fastest of the four rules D lists is `zcrypto-cache-proxy-no-backend`, the cache proxy stopping with the engine unit: it pages `for: 2m` after a Pending that can follow the stop within seconds, and the returning proxy is next scraped up to 60 s later. A stop held past that can page it, and nothing else inside 4 minutes, the next fastest paging `for: 5m`; name the proxy's page in the entry when it lands.
- **Nothing for the pass's cancel going unacknowledged.** On this wheel an adopt-pass cancel ends that way: the venue cancels the order at the second asked and answers nothing the engine applies, nautilus queries the order four times and undoes the cancel about 31 s after it was sent, a flagged `OrderCancelRejected` that leaves the Cache's copy open, and the executor's `was reconciled, not received` line is a WARNING that pages nothing; the row reads `ambiguous` until the venue's own report settles it, and step 4 says what does (no count command: the timeout is the library's, and the line is `_venue_terminal_state`'s in `cli/engine/executor.py`).
- **On the restart, [`zcrypto-fleet-daemon-restarted`](fleet.md#zcrypto-fleet-daemon-restarted)** (warning, `metrics`): `changes(process_start_time_seconds{…}[15m]) > 0` with `for: 2m`, and the engine is one of that rule's targets. Waiting it out is not an option here: the restart is the drill. Name it in the entry.

### Operator action

1. **While down**: Kraken's open orders, by hand. Record whether the order is present and in what state; that is deliverable 1, and no later reading recovers it.
2. **After the start**: `sudo docker exec zcrypto-engine zcrypto engine exec-status` reads `level=reduce_only` with `restart_hold` among the reasons.
3. **The adopt pass's own line**, by value:
   ```
   sudo docker logs --since 30m zcrypto-engine | grep -c -E 'canceling (restored|adopted resting) order'
   ```
   On the cache-enabled engine the drill's order is one the cache restored under this engine's own id, so the line is `canceling restored order <id>, <open|partial|filled> -- …`; `canceling adopted resting order …` is the cache-less shape and an order under another id.
   And the line the pass logs instead when the order rests at Kraken outside the Cache:
   ```
   sudo docker logs --since 30m zcrypto-engine | grep 'rests at Kraken'
   ```
   A CRITICAL `ledgered order <id> (Kraken <txid>) rests at Kraken (<status>) but this process's Cache does not hold it, so neither the startup pass nor a kill trip can cancel it -- cancel it by hand on Kraken's open-orders page` names the drill's order as one the node's startup reconciliation dropped: nothing in the engine cancels it, so cancel it on Kraken's page and record it in the entry.
4. **The ledger**, with the probe window's ledger read: the row's `events` for the cancel, and, if a fill raced it, a `fill` line beside it in the same row; the row `canceled` — on the venue's own acknowledgement, or settled from the venue's report by the executor's re-read pass on its next tick with nothing in flight after the library undid the cancel, the row's `OrderCancelRejected` event carrying `reconciliation: true` (the Record says how that reads; a row still `ambiguous` a minute after the timeout is the finding, and an order still resting on Kraken's open-orders page is cancelled by hand there); the intent `revoked` with `the engine restarted while the intent was in flight`, written by the pass before the venue answered, so a fill that raced the cancel is on the row and not in the intent's `filled_qty`, and the plan's later intents `refused` as not run — an intent still `pending` after the pass is one whose order it could not cancel or match, or the whole window's when its ledger or venue read failed or it latched the kill switch, and which of those a later startup settles, inside what window, and what the entry records past it, the `revoked` outcome's paragraph under [`engine-procedures.md#engine-probe-window`](engine-procedures.md#engine-probe-window) says.

### Record

Entry `G`, and one reading beyond the log's clauses, discharged into `docs/reference/adapter-verification/<the running version>.md` beside that version's probe table. In rung 3's first attended week the form below also takes slot S8 into that record: the boot's `unmatched` baseline, `engine-probe-window`'s pre-probe step 4 read before and after this restart, unselected. The reading:

```
uv run python infra/scripts/grafana-query.py 'zcrypto_exec_external_events_total{host="zcrypto", disposition="matched"}'
```

**The `disposition="matched"` selector is the whole reading.** Both label children are registered at engine startup, so an unselected query returns two series, and the `unmatched` one carries every account event the engine could not match to a row since it started, a hand act on Kraken among them.

- **0 is the expected value on the cache-enabled engine**: the drill's order is one the cache restored under this engine's own id (`_read_restored` in `cli/engine/executor.py`), so the pass's cancel puts its `OrderPendingCancel` and `OrderCanceled` on the strategy's own order topic, which `on_order_event` takes and the external counter does not count, a fill racing the cancel with them. The re-attach is read there instead: step 3's `canceling restored order` line and step 4's row, the cancel's events on it.
- **2 is the cache-less shape**, one more per fill racing the cancel: the cancel's events then reach the external stream, and each keys back through the row the pass attached — by the Kraken txid the row recorded at acceptance, since Kraken's order reads carry no client order id back and a restart names the order by its txid. Either reading proves a restart re-attaches a ledgered order by its txid.
- **The row after the pass's cancel** reads `canceled` on the venue's own acknowledgement — E's shape, the ack inside about 43 ms — and `ambiguous` on one the library undid after its in-flight budget, then `canceled` once the executor's re-read pass has settled it from the venue's own report on its next tick with nothing in flight, the `re-read pass reads 1 row(s) this engine minted terminal against the venue` line: G's and A1's shape, where the cancel executed at Kraken at the second asked and its acknowledgement was not applied, and on this wheel the shape of an adopt-pass cancel. The Cache's copy stays open there, the pass's `order <txid> is canceled at the venue -- its stale open copy stays in the Cache and no cancel is sent` at WARNING, until a start inside the 720-minute lookback closes it. A report still open there is re-cancelled by the pass on the bare client, `re-cancelled …` at WARNING, the cancel having not reached the venue; a row still `ambiguous` a minute after the timeout, with the pass's CRITICAL line or none of its lines, is the finding, and Kraken's open orders decide it by hand: an order still resting there is cancelled on that page, one that is gone was cancelled or filled, which Kraken's closed orders and the row's `filled_qty` tell apart, and a startup inside the re-attach window settles the row, which the `revoked` outcome's paragraph under [`engine-procedures.md#engine-probe-window`](engine-procedures.md#engine-probe-window) names with what the entry records past it. The intent reads `revoked` in each case, written by the pass itself before the venue answered, so a fill after that is on the row alone — unless the pass's ledger or venue read failed, when it stays `pending` for a startup inside that window, or the pass latched the kill switch, when no startup writes it while the latch's cause stands.
- **On the cache-less engine, 0 is recorded as "0, cause undetermined" until two artefacts have been read**: the `canceling adopted resting order` line above and the row's own `events` and state in the ledger read. A row marked `ambiguous` recorded no single txid, so the pass cancelled the order as one it could not match and both events counted `unmatched`. A line with no matching cancel event on a row that did record its txid says the cancel was issued and its acknowledgement did not reach the row (no count command: both artefacts live on the engine host, outside the tree): read Kraken's open orders — an order still resting there is the venue's answer, and one that is gone leaves an engine-side defect on the live trade path rather than a fact about the venue. No line at all says nothing was cancelled: read Kraken's open orders and the row's state before reading a bare "no line" as anything about the venue or the adapter.
- `(no series)` is a FAIL of the telemetry path and never a zero (no count command: `tests/test_engine_metrics.py::test_external_events_counter_preregisters_both_dispositions` holds it): both dispositions are registered at engine startup, so the family is present on a healthy engine whatever the counts.

### Rung-3 form

On rung 3's armed loop the restart is [`engine-procedures.md#rung-3-after-a-restart`](engine-procedures.md#rung-3-after-a-restart)'s, inside a gap once the boundary's plan has ended, the book held and the arm file left in place; no order rests, so deliverable 1 and the adopt pass's lines are not this form's. Its reads: the boot's `cache restore: position <instrument> <quantity> @ <entry price> (ShadowStrategy-000)` line per held leg at Kraken's quantity, against `kraken extended-balance -o json` on the workstation, with no `(EXTERNAL)` line — the restore the build's spot-lot fix gives; the gate at `level=reduce_only`, `reasons=restart_hold`; the hold left standing through the next boundary, whose plan places its sells and journals each buy `refused` with `restart_hold`, the buys' legs carried; then the hold cleared, the gate at `level=full`, once that plan has ended and inside about four and a half hours of the restart, before the disarmed rule, which reads `reduce_only` as below `full`, pages about 4h40m on as drill H's *Must fire* derives it. Slot S8's baseline is read as the record above says. `zcrypto-fleet-daemon-restarted` pages on the restart as above.

### Retire when

`_adopt_resting_orders` is absent from `cli/engine/executor.py`, at which point a restart no longer classifies or cancels resting orders, and every one of this drill's three deliverables is about a path that no longer exists.

<a name="drill-h"></a>

## Drill H — the disarmed boundary — PROCEDURE

### What this proves

That a boundary the engine reaches disarmed carries its legs and pages: its plan is drafted and accepted, each intent refused where it would start, each leg's gap left standing for the next boundary to draft again armed, and `zcrypto-engine-exec-disarmed-boundary` pages on the hours the loop could not trade. An engine disarmed unnoticed, carrying each cycle while the targets move, is continuous arming's own failure.

### Preconditions

- Rung 3 armed, in its first attended week ([`engine-procedures.md#engine-rung-3`](engine-procedures.md#engine-rung-3)): the gate reads `level=full`, `reasons=-`.
- **No plan running**, the previous boundary's plan ended: [`engine-procedures.md#rung-3-re-birth`](engine-procedures.md#rung-3-re-birth) item 1's plan read.
- **The disarmed rule quiet by value**, from the workstation, and no silence standing on it — a pause's left in place swallows the page this drill measures:
  ```
  uv run python infra/scripts/grafana-query.py 'max_over_time(zcrypto_exec_gate_level{host="zcrypto"}[4h30m])' 'zcrypto_exec_kill_tripped{host="zcrypto"}'
  ```
  The first reads 2, over the rule's 1.5, and the second 0: the rule reads no boundary while a kill file stands.

### Induce

Between one and three hours before a boundary, on the engine host:

```
sudo rm /var/lib/zcrypto-engine/exec/armed
```

The gate reads `level=none`, `reasons=arm_file_absent`.

### Must fire

- **At the boundary reached disarmed**, its plan entry in `exec-<HH>.json` reads `accepted` with each intent `refused` under `arm_file_absent` — the walls that accept a plan judge no level, and each intent is refused where it would start — and its `accum-<HH>.json` reads `status: ok` with the plan's id and its legs `placed`, `zcrypto_exec_gap_eur` holding each leg's whole delta.
- [`zcrypto-engine-exec-disarmed-boundary`](engine.md) (warning, `metrics`) at about 4h40m after the file's removal: about 1h40m to 3h40m after the boundary, before the next one. Derived: the gate publishes the removal at its next evaluation, within a minute, and a scrape later the window's last `full` sample is in; the window holds none 4h30m on, its `[4h30m]`, + `for: 10m` + the group's 60 s.
- **Nothing else.** `zcrypto-engine-exec-boundary-not-drafted` reads the boundary's `ok` record and stays quiet, and `zcrypto-engine-exec-kill-tripped` has no kill file to read.

### Operator action

1. **Read the disarmed boundary's records by value** on the host, `sudo cat` of its `accum-<HH>.json` and its `exec-<HH>.json` under `/var/lib/zcrypto-engine/journal/<YYYY-MM-DD>/`, as *Must fire* reads them.
2. **After the page and before the next boundary, re-place the file**: `sudo touch /var/lib/zcrypto-engine/exec/armed`. The gate reads `level=full`, `reasons=-` by the time that boundary drafts, and the page clears once the window holds a `full` sample again, within about three minutes — the gate's next evaluation, a scrape and the rule's evaluation, a minute each.
3. **The next boundary drafts the legs again as its own `target − held`**: its `accum-<HH>.json` reads `status: ok`, the legs the disarmed boundary carried `placed` again at its own targets, and its plan's intents run at `full`.

### Record

Entry `H`: the removal's time, the boundary reached disarmed with its records' readings, the page's `activeAt` and the Slack message's time against the ≈4h40m bound, the re-placement's time before the next boundary, and that boundary's draft.

### Retire when

The disarmed rule leaves `infra/grafana/alerts.yaml` again after rung 3's entry has added it: `git log --oneline -S 'zcrypto-engine-exec-disarmed-boundary' -- infra/grafana/alerts.yaml` lists the commit that removed it, and `grep -c 'zcrypto-engine-exec-disarmed-boundary' infra/grafana/alerts.yaml` reads 0.
