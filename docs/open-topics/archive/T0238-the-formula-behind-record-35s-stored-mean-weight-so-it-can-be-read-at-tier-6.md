---
status: resolved
---
# The formula behind record 35's stored mean weight, so it can be read at Tier 6
## Context — what
Record 35 (family P1, `iter-072`, the two-sleeve book, rejected) is the one record of spec 00183's second batch with no Tier 6 reading. At the registered 0.006 a side, none of its 20 combinations of declared candidates reproduces every stored figure. Its two closest, `(1, 1, 1, 1, 1)` and `(1, 1, 1, 1, 2)`, miss only `mean_w_A`, and spec 00183 fixes its candidates by its hash, so a formula found after the hash is a new spec. This topic is that spec: find the formula that reproduces the stored `mean_w_A`, then read record 35 at Tier 6.
## Why this matters
Without it, record 35 keeps only its registered verdict, the one record of the owner's 1–47 request that is never read at Tier 6.
## Findings so far
- Both closest combinations compute `mean_w_A` as 0.4653796046484584 against a stored 0.465 (spec 00183's control at `6475db843`; the second `[iter-233]` entry of `docs/research/10.phase4-decisions.md` lists each combination's missed figures).
- The comparison is `tests/test_record44_legs.py:34`'s `at_stored_precision`, so the computed 0.4654 misses the stored 0.4650 by 0.0004, not a rounding artifact.
- The code follows spec 00183's text. `cli/portfolio/record35_book.py:132` orders the weights `[A, B]`, so `w[0]` is the A sleeve, and `:239` takes the mean over every bar, as spec 00183 line 714 writes.
- Not verified: which averaging window or weight definition the uncommitted driver `trial35_two_sleeve.py` (the record's `run_ref`, a scratchpad no ref holds) used. Candidates to try include the mean after warm-up, over the decisive window, over rebalance bars only, and of the target rather than the held weight.
## Resolution
Resolved by spec `docs/specs/00184-record35-tier6-design.md` and plan `docs/plans/00184-record35-tier6.md`, the commits of `feat/iter-234-record35-tier6` (`iter-234`; its row in `docs/reference/change-index.md` names the pull request). No formula reproducing 0.465 at four places was found (spec 00184 D1); under its D2, `mean_w_A` compared at its stored three places, record 35's control tied (1, 1, 1, 1, 1) and (1, 1, 1, 1, 2), the tie agreed at both Tier 6 columns, and record 35 is read as reading 62 on `docs/reference/reading-ledger.jsonl`. Its SPA leg fails at both columns, so it names no fresh-trial candidate and its registered reject stands; the figures and the owner's ruling are the `[iter-234]` entry of `docs/research/10.phase4-decisions.md`.
