---
status: open
ripe_when: 'the iter-233 pull request, spec 00183''s Tier 6 readings of the second batch, is merged into develop; check: `git fetch origin develop && git log origin/develop --first-parent --merges --grep=''feat/iter-233-tier6-second-batch'' --format=%h | head -1` prints a hash'
---
# A fresh trial of record 36, the candidate its Tier 6 reading names
## Context — what
Record 36 (family A1, `iter-074`) is A2 at its native 4h band against the frozen benchmark rebuilt at 4h, rejected at the registered 0.006 a side on the SPA leg alone, at 0.0620 and 0.0655 for blocks 30 and 102. Reading 55 (`iter-233`, spec 00183) reads it at Tier 6, the owner's assumption for that run, and every leg it reads passes at both columns. This topic is the fresh trial under its own spec, at family A's true count, that spec 00183's Task 12 Step 3 names for a parked or rejected record whose every leg passes at a column.
## Why this matters
A reading is a fresh trial's reason, never its evidence: record 36's verdict stands at reject, and only a registered trial can move the A family's book. The owner took record 36 as a candidate, verbatim: "36 only (Recommended)" (2026-12-20). Record 40 also passes every leg it reads, but its decisive Sharpe stays below its benchmark's at both columns, and the owner did not take it.
## Findings so far
- Reading 55's legs (`docs/reference/reading-ledger.jsonl`): `cost_stress_pass`, `dsr_pass`, `passes`, `spa_pass` and `worst_slice_relative_pass` are 1 at both columns. SPA p for blocks 30 and 102 is 0.0030 and 0.0045 as maker and 0.0235 and 0.0185 as taker. The decisive Sharpe is 1.621 against the benchmark's 1.402 as maker, and 1.436 against 1.329 as taker.
- Record 36's rebuild has two tied combinations, `(1, 1)` and `(1, 2)` (`cli/research/subjects_tier6_batch2.py`'s `MATCHED`). They agree in every stored figure at both Tier 6 columns, and reading 55 names both.
- Family A1 holds 40 records, and its last record's `n_trials_in_family` is 40 (`docs/reference/trial-registry.jsonl`). The A budget of 40 is spent (`docs/research/00.master-plan.md` §12), and its expansion escalates to the owner.
- Not verified: whether record 36 passes SPA at the registered 0.006 under a fresh run. Its registered p is above 0.05 at both blocks, so a trial judged at the registered cost would likely reject again.
## Suggested next steps
- Ask the owner, at the spec's brainstorm, whether family A's budget grows by one for this trial. Without that word no trial is registered.
- Ask the owner, at the same brainstorm, which cost model the trial is judged at, the registered 0.006 a side or a Tier 6 column, and which of the tied combinations it registers.
- Write the spec under the next serial in `docs/specs/`: record 36's build from `cli/research/subjects_tier6_batch2.py`'s `tier6-36`, the 4h frozen benchmark at the same cost, DSR at family A's true count, and the ratified bar. Then its plan, `zcrypto-plan-review`, and the registered trial and its verdict.
