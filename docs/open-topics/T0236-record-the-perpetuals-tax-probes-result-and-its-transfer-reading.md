---
status: partial
ripe_when: 'a milestone: the December bookkeeping window''s import into Blockpit (`kraken-monthly-bookkeeping`, from 2027-01-01) — check: `echo ''ls /volume1/ZhaoCrypto/kraken-statements'' | infra/scripts/host-run.sh nas` lists `2026-12-01_2027-01-01`, archived one step before the import'
---
# Record the perpetuals tax probe's result and its transfer reading
## Context — what
Spec 00182's probe holds two hand-placed Kraken perpetual legs of about USD 50 each for at least 240 hourly settlements and reads them through Blockpit's own Kraken Futures integration against criteria C1 to C7. Two records follow the merge of `feat/00182-perp-tax-probe`, both Task 3 of `docs/plans/00182-perp-tax-probe.md`: the `[00182]` result entry, from the owner's step-10 report once the sitting has closed, and C7's second part, read at the December bookkeeping window's import in January 2027 as a `[00182]` reading of its own.
## Why this matters
C7's second part is the reading the `[00182]` result entry names pending: until it passes the probe's pass is not whole, and master plan §11's treatment of record for perpetuals does not move (spec 00182, D7).
## Findings so far
C1 and C3 to C6 pass and C7's first part is recorded: the Kraken Futures integration labels the USDC that arrived in the derivatives wallet `Fehlendes Label (Ein)`. C7's second part is unread.
## Done so far
The `[00182]` result entry is in `docs/research/14.phase6-decisions.md`, logged 2026-12-30 on `records/00182-perp-tax-result` (PR #1052). Task 3's Steps 1 to 5 of `docs/plans/00182-perp-tax-probe.md` are done.
## Suggested next steps
- After the December window's import in January 2027, the owner reads C7's second part in Blockpit: whether the manual integration's USDC `Withdrawal` and the derivatives side's arrival of the same USDC are merged into one Transfer — automatically, by hand on Account Health, or not at all — and whether the derivatives side's USDC lot then carries the spot lot's acquisition date (spec 00182, C7). Task 3's Step 6 records it on `records/00182-perp-tax-c7`, and the topic is then archived with both PRs named in its `## Resolution`.
