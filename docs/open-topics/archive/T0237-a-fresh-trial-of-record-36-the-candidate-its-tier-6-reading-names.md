---
status: resolved
---
# A fresh trial of record 36, the candidate its Tier 6 reading names
## Context — what
Record 36 (family A1, `iter-074`) is A2 at its native 4h band against the frozen benchmark rebuilt at 4h, rejected at the registered 0.006 a side on the SPA leg alone, at 0.0620 and 0.0655 for blocks 30 and 102. Reading 55 (`iter-233`, spec 00183) reads it at Tier 6, the owner's assumption for that run, and every leg it reads passes at both columns. This topic was the fresh trial under its own spec, at family A's true count, that plan 00183's Task 12 Step 3 names for a parked or rejected record whose every leg passes at a column.
## Why this matters
A reading is a fresh trial's reason, never its evidence: record 36's verdict stands at reject, and only a registered trial can move the A family's book. The owner took record 36 as a candidate, verbatim: "36 only (Recommended)". Record 40 also passes every leg it reads, but its decisive Sharpe stays below its benchmark's at both columns, and the owner did not take it.
## Findings so far
- Reading 55 (`docs/reference/reading-ledger.jsonl`): the decisive Sharpe is 1.621 against the benchmark's 1.402 as maker, and 1.436 against 1.329 as taker; SPA p at block 102 is 0.004497751124437781 as maker and 0.018490754622688656 as taker.
- A trial over the history replays reading 55's data with the same code and seeds, so its outcome is known before it runs: reject at the registered 0.006, every leg passing at either Tier 6 column.
- Record 37 (`docs/reference/trial-registry.jsonl`), `A2-donchian-4h-20-50-100-v012`, is the same 4h Donchian 20-50-100 arm at a 12 % vol target where record 36 holds 10 %, and it is adopted.
- A forward trial, read only on returns after its registration, has little power at any near horizon. Record 36's decisive column is 25957 4h bars, 11.8525 years at 2190 a year (`record_inputs(36, *load_union(240))` in `cli/research/tier6_batch2_control.py`, on `data/ohlc-full`). Its block-102 SPA p values are z 2.612 as maker and 2.086 as taker; at the same effect a window of T years carries z × √(T / 11.8525), which is 0.54 and 0.43 at six months and reaches 1.645, the bar's one-sided 0.05, only after 4.7 years as maker and 7.4 as taker.
- Family A1 holds 40 records, and its last record's `n_trials_in_family` is 40. The A budget of 40 is spent (`docs/research/00.master-plan.md` §12), and an expansion is the owner's.
## Resolution
Consciously dropped on the owner's word, by 2026-12-20 22:51:55Z. Asked how the topic closes, the owner picked "Forward trial"; shown the power figures above, they picked "Drop it after all (Recommended)". A same-history trial would register a known outcome, a forward one cannot adopt short of about five years, and record 37 already carries the signal. No trial is registered, and family A's budget stays at 40. The decision is the `[T0237]` entry of `docs/research/10.phase4-decisions.md`.
