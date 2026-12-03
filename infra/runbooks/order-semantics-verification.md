# Order-semantics verification runbook

<a name="order-semantics-verification"></a>

Attended operator procedure for `infra/scripts/kraken-order-semantics-probe.py`, the six-probe protocol re-run demanded by the
**Version re-check rule** ("a fresh ~€0.20 zero-fill + round-trip pass must re-run the
order-semantics probes before the engine trades on the new version" —
`docs/reference/adapter-verification/1.230.0.md`). It is owed at **every** nautilus-trader bump and gates
**merging** it: the bump, this pass and its write-up (§7.4) land in one PR (§1.6).

**A pass binds to one exact version string and nothing else** — §1.6 says what that demands of the
pin, and it may need deciding days before anything else here.

**This places real orders on a live Kraken account.** Every step below runs in the attending session's main loop, by
hand, in order. Nothing here belongs in a subagent: the fleet's host commands are the coordinator's
(`docs/reference/multi-agent-protocol.md`), and the probe's `--apply` is the owner's.

The harness is committed because the obligation recurs and the probes are only comparable across versions if they are the *same* probes.

______________________________________________________________________

## Verifying order semantics on the live account — PROCEDURE

### 0. What the run costs and what it risks

|  |  |
| -- | -- |
| Money at risk, normal path | probe 5's round-trip only: ~EUR 10 notional, ~EUR 0.16 in fees + spread |
| Money at risk, worst case | one unexpected fill per probe-4 order, each bounded by the harness's per-order ceiling (`--max-notional`, default EUR 15; a value above 50 is refused with `REFUSING:`, never clamped) |

### 1. Pre-flight

Do all of these before the first credentialed run.

#### 1.1 Kraken maintenance window

On the workstation, from the repo root, both of Kraken's feeds read whole. `START` and `END` are the act's window in UTC — this run's, or the stop, start, restart or reboot another page sends you here for. `START` as written is the minute you run it, a planning-time read types a time in `END`'s form in its place, and `END` is the act's end, typed over the example:

```
START=$(date -u +%Y-%m-%dT%H:%MZ) END=2026-10-05T15:05Z python3 - <<'PY'
import importlib.util, json, os, re, urllib.request
from datetime import datetime, timezone
t = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00"))
start, end = t(os.environ["START"]), t(os.environ["END"])
assert start < end, "END is not later than START"
word = re.compile(r"\b(websocket|rest)\b", re.I)
spec = importlib.util.spec_from_file_location("audit", "infra/scripts/deploy-log-audit.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)
for feed in ("scheduled-maintenances", "scheduled-maintenances/upcoming"):
    d = json.load(urllib.request.urlopen(f"https://status.kraken.com/api/v2/{feed}.json", timeout=30))
    ms = d["scheduled_maintenances"]
    print(f"== {feed}: updated_at {d['page']['updated_at']}, {len(ms)} entries; act window {start:%m-%d %H:%M}-{end:%m-%d %H:%M}Z")
    for m in ms:
        names = [m["name"], *(c["name"] for c in m["components"])]
        updates = m.get("incident_updates")
        bodies = [u.get("body") or "" for u in updates if isinstance(u, dict)] if isinstance(updates, list) else []
        venue = any(word.search(t) for t in names + bodies)
        ruled = venue and audit.ruled_not_a_window(m)
        hit = venue and not ruled and (m["status"] in ("in_progress", "verifying") and start <= datetime.now(timezone.utc) or t(m["scheduled_for"]) < end and t(m["scheduled_until"]) > start)
        print("ruled" if ruled else "STOP " if hit else "venue" if venue else "-    ", m["status"], m["scheduled_for"], m["scheduled_until"], m["name"], names[1:])
PY
```

A `STOP` line stops the act, the test being the converge bullet's in `.claude/rules/fleet-deploys.md`, and, at a read whose `START` is not later than the clock — `START` as written — an entry `in_progress` or `verifying` stops it whatever its span, since the venue's word outlasts an overrun of the scheduled end and says nothing of a later act; `venue` marks an entry carrying the word outside the window, `ruled` one the owner ruled not a window, its `id` in `infra/scripts/deploy-log-audit.py`'s `NOT_A_WINDOW`, and an empty `components` array printed as `[]` is not an absent impact. A failed fetch, a traceback, `END is not later than START` or `0 entries` on the first feed, the 50 most recent entries, is never evidence the window is clear: fetch again, and check again immediately before the run (§5). `0 entries` on the second feed, the upcoming ones, beside a first feed that printed its entries, is nothing upcoming.

#### 1.2 The engine's 4-hour boundary

The boundary schedule and the gap's edges are [`engine.md#zcrypto-engine-cycle-stale`](engine.md#zcrypto-engine-cycle-stale) step 4.

- Run the probes inside the inter-cycle gap: no earlier than 5 min past the `completed_at` in the boundary's `cycle-<HH>.json`, and finishing well before the next boundary. A full `--probes all --apply` run takes roughly 3–5 minutes.
- Confirm the last boundary journaled (from the workstation):
  ```
  ssh zcrypto 'sudo ls -l /var/lib/zcrypto-engine/journal/$(date -u +%F)/'
  ```
  You want a `cycle-<HH>.json` for the boundary just past. A `failed-cycle-<HH>.json`, or a missing artifact, means the engine has a problem of its own: stop and deal with that first. Probing the same account while the engine is misbehaving makes both readings unreadable.
- Confirm no reboot is pending, which would restart the engine mid-run:
  ```
  uv run python infra/scripts/grafana-query.py 'node_reboot_required{host="zcrypto"}'
  ```
  Non-zero means a reboot is due: do not run the probes now.

#### 1.3 The key's IP allowlist

This is the step that otherwise fails every run. The workstation IP is a verification-window-only exception on the key's allowlist<!-- spec 00039 decision 3 -->, closed again at §7.3 after every pass, so it is absent when you start:

1. Kraken → Settings → API → `zcrypto-engine` → edit IP restrictions → add the workstation's current public IP (`curl -s https://api.ipify.org`).
2. Note the time. This exception is temporary and closing it is §7.3.

Do not instead run the harness on `zcrypto`: it has no interpreter at the version under test, and a probe process beside the live engine is not worth the convenience.

#### 1.4 The account is funded

The probes need enough EUR for probe 5's ~EUR 10 buy and for the venue to accept the resting margin orders. Check at Kraken → Balances, or read probe 1's account object; what it reports under `spot_account_type=MARGIN` is the adapter's choice on each build, so treat it as a shape to check for on the build in front of you, not one to expect. Wallet truth is the Kraken UI or the raw `Balance` endpoint; record which of the two probe 1 gave you. If the balance is short, fund it before the run, not between probes.

#### 1.5 Open-topics / memo sweep

The sweep of `docs/open-topics/README.md` and `.local/memo.md` for anything that blocks touching the live account is pre-probe step 1 of [`engine-procedures.md#engine-probe-window`](engine-procedures.md#engine-probe-window). Do it, and present the result with the go/no-go.

#### 1.6 Freeze the pin

Decide this first; it can predate everything above. A pass binds to one exact version string (§2.1), so the freeze runs from the pass to the bump's merge.

- Freeze before the pass. Cut the bump branch from develop, land the pin and the lock on it, and run the probes from its worktree (§2). Do not re-pin or re-lock that branch after the pass: the record would then name a build the branch no longer installs.
- The bump's PR stays red until its write-up (§7.4) lands on the same branch: `tests/test_nautilus_pin_verified.py` fails the required `Full test suite` check on a tree whose installed nautilus-trader the record lacks. Past `2.0.0rc9.dev20261103` `tests/test_nautilus_adapter.py` fails it too, until the two-start case lands in `tests/test_cache_restart.py`. Adding the version to the record ahead of the pass is the move §7.4 (1) forbids.
- A bump in the repo does not touch a running container, so an engine armed on the old version keeps trading on it until an image built from the merged tree is deployed; the converge assert and the runtime gate still check that image before it arms.
- A bump after a pass owes its own pass, at the full attended cost, or the pin stays. There is no third option: a bump can move fill, cancel, post-only or reconciliation behaviour without moving anything the suite can see (no count command: the adapter's venue behaviour is upstream; the attended probes are what read it).

The same rule, read from the arming side, is pre-probe step 3 of [`engine-procedures.md#engine-probe-window`](engine-procedures.md#engine-probe-window).

#### 1.7 No margin position is open

On the workstation, `kraken positions -o json` must print no position. Check again immediately before §5.1.

From 2.0.0rc6.dev20260921 a node refuses to start while the account holds a Kraken margin position its startup reconciliation cannot rebuild, and the adapter's margin position report carries no entry price, so an ordinary open position can be enough: the start fails with `Unresolved positions during startup reconciliation ... missing avg_px_open for position recovery`. The harness records that as `FAIL` on probe 2 or 6, naming the instrument and quantity (§6). It is not the harness's position to close: find its owner, and run the pass once it is closed. The harness runs its own node, which keeps no cache, so the engine's restart rule's test lifts nothing here.

#### 1.8 The engine is disarmed

The harness signs on the engine's own trade key. A probe's fill that lands while the engine's gate reads armed makes the engine re-read Kraken's holdings on that key, racing the harness's nonce, and so does a socket's return then, the execution socket's about hourly; an armed loop also drafts and places its own plans beside the probes. So the pass runs under the engine's own gate reading disarmed: on the workstation, `uv run python infra/scripts/grafana-query.py 'zcrypto_exec_armed{host="zcrypto"}'` reads `0`. That is the engine's reading, which takes the arm file's removal at its next gate evaluation, within a minute; the file's absence alone does not show it. Before rung 3 the engine reads 0 already. Under rung 3's continuous arming it is a pause, taken with no plan running and resumed after the run (§7.2), as [`engine-procedures.md#rung-3-pause`](engine-procedures.md#rung-3-pause) takes and resumes it. Read it again immediately before §5.1.

### 2. Environment: the interpreter under test

Run from a tree whose lockfile already carries the version under test, the bump branch itself, so the harness binds the exact interpreter the engine will run:

```
cd <the bump branch's worktree>
uv sync
PY=./.venv/bin/python
PROBE=infra/scripts/kraken-order-semantics-probe.py
EVID="$HOME/probe-evidence"          # OUTSIDE the repo tree, so no JSON can land in git
mkdir -p "$EVID"
$PY -c 'import nautilus_trader; print(nautilus_trader.__version__)'   # must equal the version under test
```

Run from the worktree root (both paths above are relative to it) and pass `--evidence-dir "$EVID"` on every invocation: the evidence default is the cwd, which inside the repo would drop JSONs into git.

The harness reads the version it demands from `pyproject.toml` at every invocation, so it and the check above cannot disagree, and it refuses to start against an interpreter that does not match. That refusal is the point of the run: clear it with `uv sync`, never with `--expect-nautilus` or `--allow-version-mismatch`.

The credential wrapper (§4) runs both interpreters with `-I`, which isolates Python's own environment and nothing else: `BASH_ENV`, `LD_PRELOAD` and `PATH` stay the operator's own. The wrapper's header comment says what the flag guards.

`$PY $PROBE --help` lists every knob and its default. Three things it does not say are noted where they bind: the `--max-notional` ceiling at §0, `--probe3-basket` at §3, `--order-timeout` at §8.

#### 2.1 What the record records

Settled before the pass, not discovered at it. `cli/engine/order-semantics-verified.json` lists exact, complete version strings, matched exactly: no family match, no prefix. The probes measure one build, and a prefix would make the record vouch for builds no attended run touched. The cost of that exactness is §1.6's freeze.

The string to record is the one the interpreter reports, not the one you read off the pin:

```
$PY -c 'import nautilus_trader; print(nautilus_trader.__version__)'
```

Paste that verbatim. The two guards read different operands: the converge assert compares the pin in the `pyproject.toml` of the tree you converge from, and the runtime gate compares the running interpreter's `nautilus_trader.__version__` inside the container. One entry satisfies both only while those two strings coincide, and they are not automatically the same: the image bakes its version from the pyproject it was built from, so a controller tree ahead of the deployed image makes the converge assert refuse a version the running engine does not have. Pre-probe step 2 of [`engine-procedures.md#engine-probe-window`](engine-procedures.md#engine-probe-window) is the check that the running digest and your working tree agree; reconcile the tree rather than reaching for `-e '{"arming_override": "<why>"}'`. Pre-probe step 3 there describes the two guards. `tests/test_nautilus_adapter.py::test_pinned_version` keeps the pin and the installed version coincident; its `_NAUTILUS_PIN` comment carries why the pin uses `===` rather than `==`.

### 3. Step 0: prove the harness before pointing it at money

Two checks, both free, both without credentials.

```
$PY $PROBE --selftest
```

Expect every line `ok`, then `SELFTEST PASSED (<n> checks)`, exit 0. Each check names the rail it exercises. A `FAIL` line means stop: the rails that bound the money are broken.

```
$PY $PROBE --probes 3 --no-exec --evidence-dir "$EVID"
```

Expect the node to start with a data client only, quotes for all 10 EUR pairs within seconds, probe 3 `PASS`, a clean shutdown, exit 0. This is a public-market-data connection: no credentials, no orders, and it proves the node assembly, the WS path, the callback sequence and the teardown before the trade key is anywhere near the process. Leave `--probe3-basket` off: it adds `ETH/BTC` and `SOL/BTC`, and the probe-3 row is only comparable with the recorded passes on the 10 EUR pairs.

A failure here is a harness problem, not an adapter finding. Fix it before §4.

### 4. Credentials

Do not export the key into your shell. Run the harness through the wrapper instead:

```
RUN=infra/scripts/probe-with-vaulted-key.sh
```

`$RUN` decrypts `kraken_trade_api_key` and `kraken_trade_api_secret` from `infra/ansible/group_vars/engine_host/vault.yml` through `infra/ansible/scripts/vault-pass.sh`, the sops+GPG path `infra/README.md` documents, and `execve`s the harness with the two values in the child's environment: never echoed, never written, never on a command line. The program it runs is hardcoded and arguments select nothing, which is what lets the operation be permitted narrowly rather than as a general secrets-reading capability.

From here on, every invocation that needs the key runs as `$RUN <args>` in place of `$PY $PROBE <args>`, the same arguments and nothing else changed. §3's two checks need no credentials and keep using `$PY $PROBE`. So §5.1's dry run is:

```
$RUN --probes all --evidence-dir "$EVID"
```

Rules:

- Never write either value into a file, a history-recorded command, or a subagent prompt (no count command: a history line or a prompt sits outside the tree, and no hook scans for secrets).
- Never run `ansible-inventory --host` / `--list` / `--graph --vars` (set: the non-comment lines of the non-Markdown files under `infra/`, `.claude/`, `cli/` — the roles, templates, units, hooks and scripts a command runs from — with `infra/ansible/scripts/vault-pass.sh`, whose text is the refusal, excluded beside the counter; count: `infra/scripts/count-list.sh ansible-inventory-secret-forms-invoked`): `CLAUDE.md`'s Secrets rule, and `infra/ansible/scripts/vault-pass.sh` refuses those ancestries.
- The harness reads both values, not merely their presence (`exec_client_config()` passes `KRAKEN_SPOT_API_KEY` / `KRAKEN_SPOT_API_SECRET` into `KrakenExecutionClientConfig`), and never stores, logs, prints or writes them; its refusals name the two variables, never their contents (no count command: a property of the harness's own code, which no test asserts).
- Close the shell when the run is done. Nothing sensitive should be in it, and that is the check.

Nonce: the adapter mints finer-than-millisecond nonces (`docs/reference/adapter-verification/1.230.0.md`), so after a harness run a millisecond-nonce REST script on the same key gets `EAPI:Invalid nonce`. Give any sidecar tooling you reach for afterwards `time_ns()` nonces.

### 5. The run

Re-check the maintenance feed (§1.1) and the inter-cycle gap (§1.2) now, then proceed.

#### 5.1 Dry run

Mandatory, and read the output.

```
$RUN --probes all --evidence-dir "$EVID"
```

Probes 1–3 and 6 execute for real (all read-only). Probes 4 and 5 print the exact submission they would make and stop there.

Read every `PLAN` line before continuing. For each one confirm:

- the instrument is `BTC/EUR.KRAKEN` (or whatever you passed to `--pair`),
- `notional=EUR ~10`, comfortably under the printed per-order ceiling,
- 4a/4c: a BUY price ~30 % below the printed mid; 4d: a SELL price ~30 % above it,
- 4b: a BUY price just above the printed ask (it must cross),
- 4c/4d carry `leverage=2`; 4a/4b carry `leverage=None`,
- `client_order_id` carries the harness's `901`/`P6V` tags (`O-<stamp>-901-P6V-<n>`), never the engine's `-001-000-` (no count command: `tests/test_order_semantics_probe.py::test_selftest_passes_with_no_credentials_and_no_network` runs the `--selftest` that proves the shape).

Also read probe 2's row: it lists the pre-existing open orders and positions startup reconciliation found. The harness's start reads the engine's 720-minute window, so an order or fill older than that is not imported and probe 2 lists only what the venue holds open. Anything there must be explained before you place a probe order; a `REVIEW` verdict on probe 2 is a stop sign, not a footnote. On a build carrying upstream #5034 (2.0.0rc6.dev20260921 and later) that read is unscoped and resolves both spellings of a pair such as BTC/EUR (`XXBTZEUR` and `XBTEUR`), and an open order the listing cannot resolve stops the node's start with `Failed to get mass status from KRAKEN` rather than dropping out of the row, so a node that started lists the whole account. Read Kraken → Trade → Open Orders by eye before §5.2 places anything all the same: the UI is the tie-breaker (§7.1).

An order you placed yourself and mean to leave resting through the pass is named by its Kraken txid (Kraken → Trade → Open Orders, or `kraken open-orders -o json` on the workstation) with `--known-order <txid>`, repeated per order, on this and every later `$RUN` line of the pass. Probes 2 and 6 list each open order with its bucket (`ours`, `known`, `unclaimed`, `other`, defined in §5.4); a named order reads `known` and leaves both verdicts at `PASS`. Unnamed, it makes both `REVIEW`, and if it rests on `--pair` probe 6 reads `FAIL` and the run exits 3. A named txid the read does not find open makes both `REVIEW`: it filled, was cancelled, or is mistyped.

Verdicts you should see: 1 `PASS`, 2 `PASS`, 3 `PASS`, 4a–4d `DRY-RUN`, 5 `GATED`, 6 `PASS`. Probe 5 reads `GATED` rather than `DRY-RUN` because its money gate `--probe5` was not given; it still prints the money order it would place, so read that line here rather than meeting it for the first time in the live run.

#### 5.2 Probes 1–4 for real: the zero-fill sweep

Get the human's explicit go (the kickoff design's rule<!-- spec 00039 D4 -->: *every order-placing probe executes attended, on the
human's explicit go immediately before the probe script runs*), then:

```
$RUN --probes 1,2,3,4 --apply --evidence-dir "$EVID"
```

Between the printed probes, watch for:

| Sub-probe | Healthy | What failure looks like |
| -- | -- | -- |
| 4a | `accepted (<venue id>), rested, cancel confirmed; filled_qty=0.0` | any `filled_qty` > 0 — a fill 30 % from market is reportable; `cancel NOT confirmed` — an order is still working, see §8 |
| 4b | `filled_qty=0.0` and a terminal `OrderCanceled` or post-only `OrderRejected` — either passes | `filled_qty` > 0 ⇒ post-only did not hold ⇒ the kickoff design's pre-approved fallback<!-- spec 00039 D1 -->; any *other* `OrderRejected` is FAIL, protection never exercised |
| 4b, alternative | `REVIEW`, "order RESTED instead of being protected" | the quote moved before submission and nothing crossed — protocol artifact, not adapter failure; re-run `--probes 4 --apply` |
| 4c | `accepted … cancel confirmed` with leverage 2 accepted by the venue | a rejection naming leverage ⇒ margin semantics failure ⇒ fallback path |
| 4d | same, for the leveraged **sell** (the short) | as 4c |

A `REFUSED` row submitted nothing for that sub-probe. Read the reason (a stale quote, a size under the venue minimum, a distance that quantized under 25 %), fix the input (`--notional`, `--max-quote-age`) and re-run that probe with `--probes <n>`, which re-runs all of its lettered sub-probes; there is no sub-probe selector, and the extra ones are bounded and zero-fill. A refusal is never an adapter result. To hear the adapter's own narration on a re-run, add `--log-level INFO`:

```
$RUN --probes 4 --apply --log-level INFO --evidence-dir "$EVID"
```

#### 5.3 Probe 5: the only step that spends money

Get a second explicit go. Then:

```
$RUN --probes 5 --apply --probe5 --evidence-dir "$EVID"
```

`--probe5` is required on top of `--apply`; without it the row reads `GATED` and nothing is submitted.

Watch for, in order: `BUY filled <qty> @ <px>` → the `post-buy:` print of the node's own Cache → the closing `SELL` plan → `market sell @ <px> filled` → verdict `PASS`.

- If the buy fills and the sell does not, the harness prints `POSITION LEFT OPEN` and a note telling you to flatten by hand. Do that immediately at Kraken → Trade, before anything else.
- A note that the closing quantity was "floored … dust will remain" means a sliver of BTC stays in the wallet: the closing leg was rounded down to the pair's lot step (`size_increment`), so the remainder is smaller than one lot step and no order can carry it. That is terminal dust, not a position; record it, do not chase it.
- The `post-buy:` line is the probe node's own Cache, as the note printed under it says, and probe 5 buys and sells back to back, which leaves no moment to read Kraken between the two. Record the line as printed in that version's `docs/reference/adapter-verification/` record; probe 5 is judged on the fill and the flat close.

Record the fee from the fill and compare it with `cli/costs/fees.py`'s tier-1 taker rate, 0.80 %/side. A materially different number is a cost-model input, not an adapter failure.

#### 5.4 Probe 6: post-run reconciliation, as a fresh process

```
$RUN --probes 6 --evidence-dir "$EVID"
```

Add the `--pair` and the `--known-order <txid>` arguments the pass's earlier invocations carried (§5.1), so that your named orders read `known` and an unnamed order on the pass's pair reads `unclaimed` (below).

Running it as its own invocation is deliberate: the new node's startup reconciliation reads venue truth rather than the previous process's cache. Probe 6 also runs in-process at the end of every run, but a run that submitted anything cannot force a fresh venue read and marks its own row `REVIEW`; the separate invocation is the one to quote.

Expect `open orders 0 (ours 0, known 0, unclaimed 0, other 0), open positions 0`, `PASS`, exit 0. With orders named by `--known-order` (§5.1) resting, expect them under `known` and the same `PASS`.

The counts are totals for the account, for the reason §5.1 gives: the fresh node's startup read resolves both spellings of a pair, and an order it cannot resolve stops the start instead of going uncounted. §7.1's by-eye read at Kraken still closes the pass.

The buckets go by the venue order id (the txid), because that is the id that comes back. The adapter sends a probe id over Kraken's 18 characters as `O` plus its last 17, so the `-901-P6V-` infix does reach the venue, but the adapter's order read carries no client order id back, and the fresh node's reconciliation names each order it adopts by its txid. An earlier run's order is therefore recognised by the txid its `evidence-<stamp>.json` in `--evidence-dir` records, and a run whose evidence file was never written (a `kill -9`, or another `--evidence-dir`) leaves an order that nothing names.

- `ours` non-zero ⇒ verdict FAIL: an order this invocation submitted, or one whose txid an evidence file in `--evidence-dir` records, is still open. Go to §8 now, and expect exit 3 with the cancel-by-hand banner. FAIL and the banner read the same cache at different moments, so an id can move between them while the node still holds its clients open after the stop.
- `unclaimed` non-zero ⇒ verdict FAIL and exit 3: an open order on `--pair` that neither an evidence file nor `--known-order` names. A probe leftover with no evidence file reads exactly like this. Cancel it at Kraken, or, if you placed it on purpose and mean it to rest, re-run naming it with `--known-order <txid>`.
- `other` non-zero ⇒ `REVIEW`: an open order that nothing names, on a pair other than this invocation's `--pair`. It is a probe leftover when an earlier run on another `--pair` left no evidence file, which is why §5.4 and §8 run with the `--pair` of §5.2–5.3. Adjudicate before signing off, or name it with `--known-order`.
- `known` counts the orders you named; a named txid that is not open is listed after the counts and makes the row `REVIEW`.

### 6. Exit codes

| Code | Meaning | Action |
| -- | -- | -- |
| 0 | every executed probe passed | proceed to §7 |
| 1 | a probe FAILED or errored, **or** a preflight rail refused the run (message begins `REFUSING:`) | a probe 2/4–6 failure triggers the kickoff design's pre-approved fallback<!-- spec 00039 D1 -->, except the start refused over an open position (below); escalate anything else |
| 2 | a probe was refused, **or** the run stopped before its sequence finished | the two need opposite actions; read the paragraph below the table before deciding which |
| 3 | **something was left resting**, or an open order on `--pair` that nothing claims (§5.4) | §8, immediately |

Exit 2 is two different events. A refusal (`!! REFUSED before the node was built:`, or a probe row whose verdict is `REFUSED`) submitted nothing for that probe: fix the input and re-run it. A run that stopped (an interrupt, an exec client that died, an abnormal exit from the node other than the two start failures below) may have left a real open position that no order read can see: probe 5's buy filled, its closing sell never ran, and the buy is CLOSED. The harness says so, in the `!!` banner `a fill with no closing leg is an OPEN POSITION` and under *notes requiring a human decision*. Flatten by hand per §8 before re-running anything.

Two node-start failures read differently. Both happen inside startup reconciliation, before any probe runs, so nothing was submitted and §8's flatten-by-hand does not apply:

`Unresolved positions during startup reconciliation … missing avg_px_open for position recovery` is exit 1, with probe 2 and/or 6 `FAIL` naming each instrument and quantity. The account holds a margin position the node cannot adopt (§1.7). That is a precondition of the pass, not an adapter result, so the pre-approved fallback does not apply: find the position's owner, have it closed, and re-run. The harness's node keeps no cache, so the engine's restart rule's test lifts nothing here.

`Failed to get mass status from KRAKEN` is exit 2, and the harness prints the candidate causes, because the binding drops the adapter's own. In order of likelihood: the key lacks a query permission (Query Open Orders & Trades, Query Closed Orders & Trades); a WARN line earlier in the same run (`Failed to fetch tokenized asset pairs`, `Failed to parse instrument`) left a pair out of the listing; an open order or position sits on a pair outside the listing, which Kraken → Open Orders and Positions show.

The key's permissions, as Kraken names them at Settings → API → `zcrypto-engine`, include one more that the start needs: *Query Funds* (`Funds permissions - Query`), which Kraken's `BalanceEx` read needs and the execution client makes when it requests account state. The pinned build's instrument listing makes no private call, so a key missing that permission passes the listing and fails at that read: a start that fails after the listing has loaded is a reason to read that permission first.

### 7. Post-run reconciliation

#### 7.1 At the venue

Kraken → Trade → Open Orders, and Balances. Both must agree with probe 6's printout. The UI is the
tie-breaker, not the harness.

#### 7.2 Against the live engine

Read the three counters by value from the workstation:

```
uv run python infra/scripts/grafana-query.py \
  'zcrypto_exec_external_events_total{host="zcrypto"}' \
  'zcrypto_exec_kill_tripped{host="zcrypto"}' \
  'zcrypto_exec_position{host="zcrypto"}'
```

- `zcrypto_exec_external_events_total{disposition="unmatched"}` should have risen by roughly the number of order events the probes generated. `(no series)` is a FAIL of the telemetry path, never a zero (no count command: how an operator reads a query's output leaves no record in the tree).
- `zcrypto_exec_kill_tripped` must still be 0. A trip need not be a diverged order — the kill also latches on a weekly tracking-band breach, on a drawdown of 15 % of the NAV from the equity series' high-water mark, and on a position that could not be read after an intent — but the divergence path is the one the probes could be suspected of, and they structurally cannot reach it: an external event no ledger row vouches for reaches no row, cancel or trip (no count command: `tests/test_engine_executor_external.py::test_an_external_event_the_ledger_does_not_vouch_for_reaches_no_trip_row_or_cancel`), and with the engine's gate reading disarmed (§1.8) a probe's fill does not make it read Kraken's holdings either (no count command: `tests/test_engine_executor_venue_reads.py::test_an_unmatched_external_fill_arms_nothing_while_the_engine_is_disarmed`), so investigate any trip as a real event.
- `zcrypto_exec_position` must be unchanged: flat on an account the engine holds nothing on, and under rung 3 the book it held before the pass.

Then re-arm what §1.8 paused, on the owner's word: the resume of [`engine-procedures.md#rung-3-pause`](engine-procedures.md#rung-3-pause), the arm file re-placed and the gate read `level=full`. A pass that found the engine disarmed before rung 3 re-arms nothing. Under rung 3 a pass that ended with the book where it was — probe 5's round trip sold back to under a lot step (§5.3), and nothing else filled — owes no re-birth, its rows the weekly reconciliation's explained ones; one that left a coin bought or sold beyond that is an attended act on the book, and [`engine-procedures.md#rung-3-re-birth`](engine-procedures.md#rung-3-re-birth) follows the resume.

Then confirm the engine's next boundary cycle journals normally:

```
ssh zcrypto 'sudo ls -l /var/lib/zcrypto-engine/journal/$(date -u +%F)/'
```

A `cycle-<HH>.json` with `completed_at` inside `[B, B+30 min]` for the first boundary after the run is the outcome that says the probes cost the engine nothing.

That boundary is normally hours away when you finish, so this check is almost always deferred. Carry it in the record, never in prose: give the version's record an `## Owed checks not discharged by this pass` section naming the exact boundary (`HH:00 UTC` on the run's date) and what would satisfy it, then come back at that boundary, take the reading, and rewrite that bullet as its outcome. The arming step in [`engine-procedures.md#engine-probe-window`](engine-procedures.md#engine-probe-window) refuses to arm on a version while an item there that names no image is open; an open item that names the image it binds governs that image alone, on the terms the item states, and refuses a start of it those terms do not clear. Any other reading this section asks for that the run could not take belongs in the same section; an `unmatched` delta with no before-reading is an absolute number, not the rise this section wants.

#### 7.3 Close the IP exception

Mandatory. Kraken → Settings → API → `zcrypto-engine` → edit IP restrictions → remove the workstation IP,
restoring the engine host as the key's only allowlisted host (the key ceremony's closure step<!-- spec 00039 decision 3 -->).
Do this in the same session as the run. Then close the credential-bearing shell.

#### 7.4 Write it up

The harness prints the table under `PROBE RESULTS -- paste these rows into docs/reference/adapter-verification/<version>.md` and writes `evidence-<stamp>.json` into `--evidence-dir`, beside `probe-<stamp>.log`, the run's log at `--file-log-level`, DEBUG by default. The evidence's `tradevolume_fallback` is read from that log: `fell_back` is `true` when the credentialed instrument listing took Kraken's public fee schedule because the account's TradeVolume call failed (the adapter's `falling back to public rates` WARN, quoted under `warnings`), `false` when the listing finished without one, and `null` when the log cannot say: no exec client, or a log the harness could not read (its `why` says which), or a listing that never finished. The pinned build's listing makes no TradeVolume call, so a run whose listing finished reads `fell_back: false` with `tradevolume_calls` 0, which the harness prints as `finished without a TradeVolume call`. Record it for each credentialed invocation. Then sweep the homes of "<version> is unverified" in the same change, or the next reader meets a contradiction:

1. Add the version to `cli/engine/order-semantics-verified.json`, exactly as the interpreter spells it (§2.1). This is the act that says the re-run happened, and the one that clears both arming guards and the bump's red `Full test suite` check (§1.6). Add a version only when its `docs/reference/adapter-verification/<version>.md` record carries a PASS (set: every entry of `verified_nautilus_versions` in `cli/engine/order-semantics-verified.json`, against its `docs/reference/adapter-verification/<version>.md`; count: `infra/scripts/count-list.sh verified-versions-without-a-pass-record`).
2. `tests/test_engine_execgate.py` pins the record's exact contents and fails deliberately the moment you do (1); its assertion message points back at this list. Update it to the new set by hand, not by pasting whatever the diff shows.
3. The arming step in [`engine-procedures.md#engine-probe-window`](engine-procedures.md#engine-probe-window): pre-probe step 4, whose unmatched-external baseline and live-orders-boot caveat both name the version they were taken on.
4. The previous version's `docs/reference/adapter-verification/` record, cross-linked so the series reads as one and neither file claims to be current.

`tests/test_nautilus_adapter.py` and `tests/test_nautilus_pin_verified.py` are deliberately not on this list: the first compares the installed version with the pin, and its one version string is §1.6's two-start limit, which a bump does not move; the second reads the record.

Paste the table; leave the evidence JSON where `--evidence-dir` put it (`$EVID`, outside the repo tree) and never commit it.

The memo must state the exact version the verification now binds to, and every observation this run recorded rather than matched: probe 4b's terminal event, probe 1's balance shape, anything that differs from the last recorded version. The next run has no expected answer for those except what this one writes down.

### 8. If something is left resting

The harness exits 3 and prints, between two 78-character `!` rules, every client order id / venue order id it believes is still working, and under a second heading each open order on `--pair` that nothing claims (§5.4's `unclaimed`). An unclaimed order is cancelled by hand like the rest, unless you placed it on purpose and mean it to rest: then re-run naming it with `--known-order <txid>`.

1. Kraken → Trade → Open Orders. Cancel each listed order by hand. Do not leave the terminal until they are gone.
2. If a probe-5 buy filled and its sell did not, flatten the position by hand in the same place.
3. After both, re-run probe 6 as §5.4 does, `$RUN --probes 6 --evidence-dir "$EVID"` with the pass's `--pair` and `--known-order <txid>` arguments, and confirm `ours 0` and `unclaimed 0` with verdict `PASS` (orders you named read `known`), then confirm it a second time on Kraken's own Open Orders page, the tie-breaker (§7.1).

Why it matters even though the engine is disarmed: at its next restart the engine's adopt pass reads the resting orders reconciliation put in its cache, finds no ledgered row for a probe order, and cancels it, a silent interaction between two systems in the logs of only one of them. A margin position left open does more: on a build without upstream #5065 its next restart either fails to start or books that position at an entry price of 0 unless its cache restores it, and on the pinned build, which carries #5065, the restart is unproven until the restart rule's live read, which is why no converge or restart is made while one is open that the restart rule's test does not admit ([`engine-procedures.md#engine-restart-margin-position`](engine-procedures.md#engine-restart-margin-position)); a position the mint opened is one the engine's cache never saw, and the test refuses it. Either way: leave nothing for it to find.

Ctrl-C behaviour: one Ctrl-C is safe. It stops the node, which runs the harness's cancel-everything sweep while the exec client is still connected; the node holds its clients open for `max(10, --order-timeout)` seconds after the stop so those cancels can reach the venue, so raising `--order-timeout` widens that window and the time an interrupt takes to exit. Every later interrupt is swallowed, deliberately, so the sweep always completes. An interrupted run still prints its table and its leftover banner, and exits 2, or 3 if anything survived the sweep. If you must abandon it, `kill -9` the process from another terminal and work this section by hand.

What an interrupt does not do is finish the run. Every probe the sequence had not yet reached is abandoned (the terminal says how many) and their rows never appear, so an interrupted run is never a partial pass to read verdicts out of. Re-run the probes you still owe, as their own invocation.

If the interrupt landed after a fill, you may be holding a position. An interrupted run refuses to submit anything further, so an abort cannot open new exposure on the way out, but it means a filled probe-5 buy has no closing sell. The harness prints every submitted order with a non-zero fill under a flatten-by-hand banner: go to Kraken → Trade and flatten before doing anything else, then step 3 above.
