---
status: open
ripe_when: 'a milestone: rung 3''s go/no-go decided, `engine-rung-3` step 9; check: `grep -c -i -E "rung 3.s go/no-go.*\(Decision:" docs/research/14.phase6-decisions.md` prints at least 1'
---

# Retain unresolved submission recovery

## Context — what

nautilus `2.0.0rc10` moved the exec engine's `submission_recovery_policy` default from `RESOLVE_LOCALLY` to `RETAIN_UNRESOLVED`, and with it how a timed-out order is ended. The engine states `RESOLVE_LOCALLY` explicitly in `cli/engine/node.py`'s `_exec_engine_config` and the attended harness, on the owner's ruling of 2026-12-01 (16:52:44Z), verbatim, "RESOLVE_LOCALLY now, RETAIN later (Recommended)", which revisited the ruling of 16:38:18Z, verbatim, "Adopt RETAIN_UNRESOLVED", once the executor read below measured its cost. This topic is the adoption: the executor reworked to the retained shapes, then the policy flipped.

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
- The `nautilus` session's trace at `0bc0c210c0` (2026-12-01) confirms the three readings above and adds: on Kraken spot REST only the WebSocket `new` frame links an order to the strategy — the AddOrder success and its txid are discarded (`crates/adapters/kraken/src/execution/spot.rs:443`) and REST order and fill reports carry no client order ID (`common/parse.rs:883`, `:1024`) — so an order whose frame is lost and which rests at Kraken returns at the next start as a separate `EXTERNAL` order while the strategy's stays SUBMITTED; that holds under `RESOLVE_LOCALLY` too, whose timeout emits `OrderRejected(INFLIGHT_TIMEOUT)` for an order resting at Kraken (`manager.rs:2128-2132`). A REST cancel's success is likewise discarded (`execution/spot.rs:1827-1833`) and Kraken's CancelOrder is sent once (`http/spot/client.rs:1060-1063`), so under retention a lost canceled frame restores ACCEPTED on an order Kraken has closed. The exhaustion's `SubmissionRecoveryExhausted` diagnostic has no Python binding the session found, and after a restart the in-memory submission map is empty, so a retained order goes silent.

## Suggested next steps

- A spec and plan through `zcrypto-plan-review`, from these findings re-read at the then pin: the executor reads a flagged `OrderCancelRejected` / `OrderModifyRejected` as its own timeout (row `ambiguous`, flag recorded, re-read armed) in `_on_order_event`, `_venue_terminal_state` and `_on_detached_event`; `_minted_terminal` and `_cached_order` admit an open order carrying one; an acknowledgement deadline in `resting` while no venue order id has arrived; `_nothing_in_flight` disregards a retained order older than the exhaustion bound; `command.py`'s comment and a decision on the shutdown raise; the stubbed tests re-pinned to the retained shapes, each new guard proven by `infra/scripts/mutate-probe.sh`.
- The flip: `node.py` and `infra/scripts/kraken-order-semantics-probe.py` state `RETAIN_UNRESOLVED`, and `tests/test_engine_node.py`'s stand-in row follows.
- The live read, inside an inter-cycle gap in a clear Kraken window: hand-place a far-from-market limit on a basket pair in Kraken Pro, restart the engine, and read at about 31 s after the startup pass's cancel that the engine logs a WARNING (no CRITICAL), the ledger row goes `ambiguous` then settles by the re-read pass, and Kraken Pro → Orders → Open shows nothing open.
