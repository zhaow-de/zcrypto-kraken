---
status: partial
ripe_when: 'a milestone: the December bookkeeping window''s import into Blockpit (`kraken-monthly-bookkeeping`, from 2027-01-01), at which the owner reads C7''s second part — check: `ls data/kraken-statements` on the workstation lists the window `2026-12-01_2027-01-01`'
---
# Record the perpetuals tax probe's result and its transfer reading
## Context — what
Spec 00182's probe holds two hand-placed Kraken perpetual legs of about USD 50 each for at least 240 hourly settlements and reads them through Blockpit's own Kraken Futures integration against criteria C1 to C7. Two records follow the merge of `feat/00182-perp-tax-probe`, both Task 3 of `docs/plans/00182-perp-tax-probe.md`: the `[00182]` result entry, from the owner's step-10 report once the sitting has closed, and C7's second part, read at the December bookkeeping window's import in January 2027 as a `[00182]` reading of its own.
## Why this matters
Once the branch merges, only an unchecked step in a merged plan carries these two records. The result is what master plan §11's treatment of record for perpetuals moves on (spec 00182, its *What the probe can and cannot change*). It also goes to the owner as the tax finding for `[iter-222]`'s question whether the book costs less held through Kraken's perpetuals (`docs/research/10.phase4-decisions.md:1330`), and for the tax item of the mixed-rail row of `docs/open-topics/T0018-phase6-build-sequence.md` (:88). C7's second part is the reading the result entry names pending.
## Findings so far
The probe's own criteria read PASS on 2026-12-30, with C7's first part recorded: the Kraken Futures integration labels the USDC that arrived in the derivatives wallet `Fehlendes Label (Ein)`, one inflow with no label. Its second part is unread: nothing yet says whether that inflow and the manual integration's USDC `Withdrawal` merge into one Transfer, or what acquisition date the derivatives side's lot then carries.
## Done so far
The `[00182]` result entry is in `docs/research/14.phase6-decisions.md`, logged 2026-12-30 on `records/00182-perp-tax-result` (PR #1052): the sitting's contracts, fills and 268 hour-ends, each of C1 to C6 and C7's first part with its labels, sections and counts, and the owner's PASS. Task 3's Steps 1 to 5 of `docs/plans/00182-perp-tax-probe.md` are done.
## Suggested next steps
- After the December window's import in January 2027, the owner reads C7's second part in Blockpit: whether the manual integration's USDC `Withdrawal` and the derivatives side's arrival of the same USDC are merged into one Transfer — automatically, by hand on Account Health, or not at all — and whether the derivatives side's USDC lot then carries the spot lot's acquisition date (spec 00182, C7). Task 3's Step 6 records it on `records/00182-perp-tax-c7`, and the topic is then archived with both PRs named in its `## Resolution`.
