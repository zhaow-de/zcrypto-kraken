---
status: resolved
---

# Retain unresolved submission recovery

## Context — what

nautilus `2.0.0rc10` moved the exec engine's `submission_recovery_policy` default from `RESOLVE_LOCALLY` to `RETAIN_UNRESOLVED`, and with it how a timed-out order is ended. The engine states `RESOLVE_LOCALLY` explicitly in `cli/engine/node.py`'s `_exec_engine_config` and the attended harness, by `[00172]`'s ruling in `docs/research/14.phase6-decisions.md`. This topic is the adoption: the executor reworked to the retained shapes, then the policy flipped.

## Why this matters

Upstream made retention the default because resolving locally can call an order gone while it still rests at the venue: a timed-out cancel minted `OrderCanceled` though Kraken may never have received the cancel. Staying on `RESOLVE_LOCALLY` keeps a policy upstream no longer defaults to, so each later bump re-reads it. Flipping it without the executor work raises false paging CRITICALs and stalls the boundary draft until a restart.

## Findings so far

Read 2026-12-01 at upstream `0bc0c210c0f5` (the `2.0.0rc11.dev20261201` build) against `cli/engine/` at `60a6bdc2c` on `feat/engine-arm-2.0.0rc11.dev20261201`; the two shapes marked *probe* were run on the installed wheel, the rest are by reading.

- Under retention a submission whose recovery is exhausted stays SUBMITTED with no order event and no further query (`crates/live/src/execution/manager.rs:2098-2104`, `:437-498`); a timed-out cancel or modify emits `OrderCancelRejected` / `OrderModifyRejected` with `reconciliation=true` and reason `INFLIGHT_TIMEOUT` and restores the pre-command status (`reconciliation.rs:1089-1133`) — *probe*: `PENDING_CANCEL -> ACCEPTED is_open True`. One in-flight checker covers both, and exhaustion lands about 31 s after dispatch, as drills G and A1 measured (`docs/reference/drill-log.md`). `node.run()` raises at a stop that leaves a tracked unacknowledged submission (`crates/live/src/node/mod.rs:2601-2605`).
- B1, `cli/engine/executor.py:4527-4557`: the active intent reads `OrderCancelRejected` as the venue's refusal — *probe*: a flagged timeout rejection with Kraken reporting the order CANCELED leaves the row `accepted` and logs a paging CRITICAL, "cancel of O-1 was REJECTED by the venue (INFLIGHT_TIMEOUT)".
- B2, `executor.py:178` `_RECONCILED_TERMINALS` and `:4453-4485`: the mint arm's trigger never fires under retention with open checks off.
- B3, `_enter` (`executor.py:3475`) sets no deadline for `resting`: an unacknowledged order is ended only by quote silence, a revoke or the 15-minute time box.
- B4, `_nothing_in_flight` (`executor.py:1970-1982`): a retained order stays in flight for the life of the process, so the boundary draft, the re-read pass, the watchdog freeze's lift and margin pickups wait until a restart.
- B5, `_minted_terminal` / `_minted_closed` / `_cached_order` (`executor.py:497-512`, `:2022`, `:2457-2466`) require a closed order, so an order restored to ACCEPTED leaves the re-read pass and may rest at Kraken unread (drill F2's shape).
- B6, `_venue_terminal_state` (`executor.py:4777-4803`): the startup pass's cancel of an adopted EXTERNAL order (drill G's shape) would log the CRITICAL "cancel it by hand" at each such start.
- B7, `_on_detached_event` (`executor.py:5190-5194`): a timeout rejection landing after `_ACK_WAIT` stranded the intent arms nothing.
- B8, the watchdog (`executor.py:1658-1690`, `:4204-4250`) inherits B4 and B5.
- B9, `cli/engine/command.py:1079-1086`'s comment on `node.run()` misses the new shutdown raise.
- About 35 tests feed the minted `OrderCanceled` shape and pass on stubs: 24 of 27 in `tests/test_engine_executor_reread.py`, 8 of 17 in `tests/test_engine_executor_watchdog.py` through `_frozen_executor`, and cases in `tests/test_engine_executor_ladder_cancels.py`, `tests/test_engine_executor_external.py`, `tests/test_engine_executor_cache_restore.py` and `tests/test_engine_executor_one_door.py`. `tests/test_cache_restart.py` never lets an order go unanswered for 31 s, so it reaches neither policy.
- Unsettled from source, each with its probe: whether the flagged rejection reaches the strategy and the EXTERNAL observer as the flagged cancel did (the G-shape restart below); whether rc11 still leaves a venue cancel ack unapplied for an EXTERNAL order; whether a persisted SUBMITTED or PENDING_CANCEL order stays in flight across a restart (a `tests/test_cache_restart.py` loopback whose first phase leaves a submission unanswered); whether a Python strategy can subscribe to `reconciliation.SubmissionRecoveryExhausted`, a cleaner trigger than an age bound.
- At `0bc0c210c0`, on Kraken spot REST only the WebSocket `new` frame links an order to the strategy — the AddOrder success and its txid are discarded (`crates/adapters/kraken/src/execution/spot.rs:443`) and REST order and fill reports carry no client order ID (`common/parse.rs:883`, `:1024`) — so an order whose frame is lost and which rests at Kraken returns at the next start as a separate `EXTERNAL` order while the strategy's stays SUBMITTED; that holds under `RESOLVE_LOCALLY` too, whose timeout emits `OrderRejected(INFLIGHT_TIMEOUT)` for an order resting at Kraken (`manager.rs:2128-2132`). A REST cancel's success is likewise discarded (`execution/spot.rs:1827-1833`) and Kraken's CancelOrder is sent once (`http/spot/client.rs:1060-1063`), so under retention a lost canceled frame restores ACCEPTED on an order Kraken has closed. The exhaustion's `SubmissionRecoveryExhausted` diagnostic has no Python binding the trace found, and after a restart the in-memory submission map is empty, so a retained order goes silent.

## Resolution

Resolved by spec `docs/specs/00174-retain-unresolved-recovery-design.md` and plan `docs/plans/00174-retain-unresolved-recovery.md`, the commits of `feat/00174-retain-unresolved-recovery` after `d4ea2731b`: the executor reads the retained shapes, `engine run` ends cleanly on the library's raise at a stop beside an unresolved submission, `cli/engine/node.py` and `infra/scripts/kraken-order-semantics-probe.py` state `RETAIN_UNRESOLVED`, and six loopback cases in `tests/test_cache_restart.py` drive the wheel's own timeout. The converge of an image carrying the flip and its venue read are the fleet's: the open item under *Owed checks not discharged by this pass* in `docs/reference/adapter-verification/2.0.0rc11.dev20261201.md` gates that image, and the *Rung-3 form* of `infra/runbooks/drills-order-path.md#drill-f2` is the read.

What the spec's readings of 2026-12-02 on the installed wheel corrected in the findings above:

- B4's "until a restart" understated it: a retained submission is restored SUBMITTED and in flight by every later process, so no restart clears it, and a cancel by its client order id is what ends it.
- A Python strategy cannot receive `SubmissionRecoveryExhausted`: the subscription call returns, the handler is never called, and the library logs `received non-PyMessage type` at each exhaustion. The acknowledgement deadline is an age on the executor's clock.
- Whether the venue's cancel acknowledgement reaches an `EXTERNAL` order depends on the frame's fields: a `canceled` frame carrying `symbol`, `side`, `order_type`, `order_qty` and `limit_price` is applied as a flagged terminal, and one without them is not applied, the cancel timing out. Which frame Kraken sends is unread, an item of the record's *For the next pin*.
- The flagged rejection reaches the strategy and the `EXTERNAL` observer, 30.1 to 31.9 s after the cancel; an exhausted submission's lines land 30.6 to 30.8 s after `OrderSubmitted`.
- Not in the findings: Kraken's refusal of a cancel is not applied to an `EXTERNAL` order under either policy, and the order then stays in flight; an `AddOrder` refusal the adapter calls ambiguous is retained as a lost frame is; and a cancel sent from inside the acceptance's own dispatch draws flagged `OrderAccepted` events while it is out.
- The suggested live read could not pass as written: a hand-placed order has no ledger row, so no executor line or row marks its timeout under either policy. Drill F2's rung-3 form, the plan's own order through a cut, replaced it.
- `_minted_terminal` was left as it was: a separate predicate, `_cancel_unanswered`, admits the re-opened order to the re-read pass, and `_cached_order` withholds its copy inside the pass alone.
