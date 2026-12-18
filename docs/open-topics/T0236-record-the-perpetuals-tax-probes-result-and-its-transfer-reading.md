---
status: open
ripe_when: 'a date: 2026-12-31, by which every row of spec 00182''s probe has landed (its D6, by 2026-12-31T12:00Z) and the owner''s step-10 report on the derivatives log is due — check: date -u +%F reads 2026-12-31 or later'
---
# Record the perpetuals tax probe's result and its transfer reading
## Context — what
Spec 00182's probe holds two hand-placed Kraken perpetual legs of about USD 50 each for at least 240 hourly settlements, opened on 2026-12-19 or 2026-12-20, and reads them through Blockpit's own Kraken Futures integration against criteria C1 to C7. Two records come after its branch `feat/00182-perp-tax-probe` merges, both Task 3 of `docs/plans/00182-perp-tax-probe.md`. The first is the `[00182]` result entry, written from the owner's step-10 report once the sitting has closed, on a records branch `records/00182-perp-tax-result` cut from `develop`. The second is C7's second part, read at the December bookkeeping window's import in January 2027, recorded as a `[00182]` reading of its own on `records/00182-perp-tax-c7`.
## Why this matters
Once the branch merges, only an unchecked step in a merged plan carries these two records. The result is what master plan §11's treatment of record for perpetuals moves on (spec 00182, its *What the probe can and cannot change*). It also goes to the owner as the tax finding for `[iter-222]`'s question whether the book costs less held through Kraken's perpetuals (`docs/research/10.phase4-decisions.md:1330`), and for the tax item of the mixed-rail row of `docs/open-topics/T0018-phase6-build-sequence.md` (:88). C7's second part is the reading the result entry names pending. The owner registered this topic on 2026-12-18: "yes, register the above mentioned topic".
## Findings so far
_(none)_ — the sitting opens on 2026-12-19 or 2026-12-20.
## Suggested next steps
- Once the branch has merged, the sitting has closed and the owner's step-10 report is in hand, run Task 3's Steps 1 to 5 of `docs/plans/00182-perp-tax-probe.md` on `records/00182-perp-tax-result`. Flip this topic to `partial` with the result's PR named, and rewrite `ripe_when:` to the December window's import.
- After the December window's import in January 2027, the owner reads C7's second part in Blockpit: whether the manual integration's USDC `Withdrawal` and the derivatives side's arrival of the same USDC are merged into one Transfer — automatically, by hand on Account Health, or not at all — and whether the derivatives side's USDC lot then carries the spot lot's acquisition date (spec 00182, C7). Task 3's Step 6 records it on `records/00182-perp-tax-c7`, and the topic is then archived with both PRs named in its `## Resolution`.
