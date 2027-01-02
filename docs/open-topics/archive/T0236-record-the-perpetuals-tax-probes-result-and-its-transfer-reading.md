---
status: resolved
---
# Record the perpetuals tax probe's result and its transfer reading
## Context — what
Spec 00182's probe holds two hand-placed Kraken perpetual legs of about USD 50 each for at least 240 hourly settlements and reads them through Blockpit's own Kraken Futures integration against criteria C1 to C7. Two records follow the merge of `feat/00182-perp-tax-probe`, both Task 3 of `docs/plans/00182-perp-tax-probe.md`: the `[00182]` result entry, from the owner's step-10 report once the sitting has closed, and C7's second part, read at the December bookkeeping window's import in January 2027 as a `[00182]` reading of its own.
## Why this matters
C7's second part is the reading the `[00182]` result entry names pending: the probe's pass is whole, and master plan §11's treatment of record for perpetuals moves, only once it passes (spec 00182, D7).
## Findings so far
C1 and C3 to C6 pass and C7's first part is recorded: the Kraken Futures integration labels the USDC that arrived in the derivatives wallet `Fehlendes Label (Ein)`. C7's second part passes: Blockpit merged the manual integration's USDC `Withdrawal` and that arrival into one Transfer by itself, and the lot on the derivatives side kept the acquisition date it had before Kraken, read by the owner on 2027-01-02.
## Resolution
Both records are in `docs/research/14.phase6-decisions.md` as `[00182]` entries, and the probe's pass is whole. The result entry, logged 2026-12-30 on `records/00182-perp-tax-result` (PR #1052), passes C1 and C3 to C6 and records C7's first part. C7's second part, logged 2027-01-02 on `records/00182-perp-tax-c7` (PR #1067), passes on the owner's read after the December window's import; the same pull request writes the treatment of record for Kraken's perpetuals into master plan §11.
