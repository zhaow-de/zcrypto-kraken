---
status: open
ripe_when: 'the iter-233 pull request, spec 00183''s Tier 6 readings of the second batch, is merged into develop; check: `git fetch origin develop && git log origin/develop --first-parent --merges --grep=''feat/iter-233-tier6-second-batch'' --format=%h | head -1` prints a hash'
---
# The formula behind record 35's stored mean weight, so it can be read at Tier 6
## Context — what
Record 35 (family P1, `iter-072`, the two-sleeve book, rejected) is the one record of spec 00183's second batch with no Tier 6 reading. At the registered 0.006 a side, none of its 20 combinations of declared candidates reproduces every stored figure. Its two closest, `(1, 1, 1, 1, 1)` and `(1, 1, 1, 1, 2)`, miss only `mean_w_A`, and spec 00183 fixes its candidates by its hash, so a formula found after the hash is a new spec. This topic is that spec: find the formula that reproduces the stored `mean_w_A`, then read record 35 at Tier 6.
## Why this matters
The owner asked for it, verbatim: "Register a topic" (2026-12-20). Without it, record 35 keeps only its registered verdict, the one record of the owner's 1–47 request that is never read at Tier 6.
## Findings so far
- Both closest combinations compute `mean_w_A` as 0.4653796046484584 against a stored 0.465 (spec 00183's control at `6475db843`; the second `[iter-233]` entry of `docs/research/10.phase4-decisions.md` lists each combination's missed figures).
- The comparison is `tests/test_record44_legs.py:34`'s `at_stored_precision`: four places, because a `repr` drops trailing zeros. So the stored value reads as 0.4650, and the computed 0.4654 is a miss of 0.0004 at the registry's precision, not a rounding artifact.
- The code follows spec 00183's text. `cli/portfolio/record35_book.py:132` orders the weights `[A, B]`, so `w[0]` is the A sleeve, and `:239` takes the mean over every bar, as spec 00183 line 714 writes, citing `cli/portfolio/record43_book.py:804`.
- Not verified: which averaging window or weight definition the uncommitted driver `trial35_two_sleeve.py` (the record's `run_ref`, a scratchpad no ref holds) used. Candidates to try include the mean after warm-up, over the decisive window, over rebalance bars only, and of the target rather than the held weight.
## Suggested next steps
- Before any hash, compute each candidate formula of `mean_w_A` on record 35's rebuild at the registered 0.006 and compare each with 0.465 by `at_stored_precision`. Keep only the candidates that match, and do not read any other figure at Tier 6 until the spec's hash is taken.
- Write the spec under the next serial in `docs/specs/`: the candidate formulas declared, unique-match or ties as spec 00183's owner rulings set them, the control, and the reading at the two Tier 6 columns. Then its plan and `zcrypto-plan-review`.
- If no candidate reproduces 0.465, record record 35 as unreadable, with the candidates tried, and close the topic as consciously dropped.
