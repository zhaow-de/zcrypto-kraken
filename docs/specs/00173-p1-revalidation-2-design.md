# The deployable's second revalidation — record 47's book scored through 2026-11-29 against its own in-sample band

Iteration `iter-217`, family P1 (master plan §12, "Ongoing — Operate, Monitor, Revalidate"), topic [T0122](../open-topics/T0122-ongoing-register-kill-criteria.md). The second monthly run of spec `00152`'s revalidation: record 47's book rebuilt over `ohlc-rolling` as of 2026-11-29 and scored on every return after the spent holdout window through that day, against the band of returns of the same length it earned in-sample. Everything 00152 designs holds here unchanged except what this spec states; the rule is pre-registered by this spec's sha256 before any return after 2026-03-31 is computed over the real set.

## The measured basis

Measured 2026-12-01 on `zcrypto-ops`, the workstation, in the branch's worktree over a symlink to the main checkout's `data/ohlc-rolling`, read-only.
- **The rolling set as of 2026-11-29**, the hub's head, brought to the main checkout on the owner's word (D1) by `uv run zcrypto data fetch` there: `data fetch: new=429 skipped=4662`, rc 0. `uv run zcrypto data rolling verify --as-of 2026-11-29 --root data/ohlc-rolling` → `2026-11-29 4dd0c93ea470fff8b0bc7a901b07e6c8d68f89f7ffb67cd48b53384b6b578b03 files=732`, rc 0 — the 336 files of 2026-10-27 and twelve for each of the 33 days after it.
- **The known answer**: `uv run zcrypto research eval --subject record44-crossfreq --dataset ohlc-rolling --as-of 2026-11-29 --window '2010-01-01 00:00:00+00:00' '2026-03-31 23:59:59+00:00'` → `ann_sharpe_noc` 1.560907676587497, `n_periods` 27337, `cap_breach_bars` 1318, `governor_engaged_bars` 7302 — 00152's known answer to the last digit, so the set as of 2026-11-29 still rebuilds record 47's in-sample book.
- **The slice's bars**, read through the subject's loader `_capturing_union` over `ohlc-rolling` as of 2026-11-29 with the window 2026-07-10 00:00 → 2026-11-29 23:59:59, no return computed: 858 four-hour bars, stamped 2026-07-10 00:00 → 2026-11-29 20:00, so 857 returns, and 143 daily bars, 2026-07-10 → 2026-11-29, for each of the ten assets, no null close in either grid.
- **The in-sample band at the slice's length**, from the known answer's build alone (no return after 2026-03-31 computed) by `cli/portfolio/revalidation.py`'s `band` over the reference 00152 D4 defines, 25957 returns: at 659 it reproduces 00152's figures (4217 windows, 5th-percentile Sharpe −2.8851, median 0.8707, 40.08 % below zero, max-drawdown median 0.0402 and 95th percentile 0.0736); at 857, 4184 windows, 5th-percentile Sharpe −2.4811, median 0.9715, 37.55 % below zero, max-drawdown median 0.0488 and 95th percentile 0.0884.
- **P1's true count**: `docs/reference/trial-registry.jsonl` holds seven P1 records — 33, 35, 43, 44, 47, then 63 (iter-198, 00152's first run, `n_trials_in_family` 6) and 64 (iter-200, the re-price, 7). 00152 D10's "one higher" counted from its own 6 before record 64 landed; the true count with this record is 8.
- **The frozen module**: `cli/research/subjects.py` is frozen (spec 00170 D9; `tests/test_research_subjects_frozen.py`) — it registers no new subject and binds no new top-level name. `p1-revalidation`'s builder reads `_crossfreq_book`, which reads `_crossfreq_inputs` and `_RECORD44_CONFIG`, and `_crossfreq_inputs` reads `_refuse_unfed_grids`, which reads `_series`: all five top-level in the frozen module; `_capturing_union` and `_b2_over` already live in `cli/research/subject_core.py`, and `revalidation_metrics` in `cli/portfolio/revalidation.py` takes the count as `n_trials`.

## Operating model

00152's, unchanged: one machine and one session, the controller's run on `zcrypto-ops` in the branch's worktree over a read-only symlink to `data/ohlc-rolling`, unlinked before the worktree goes; `zcrypto research eval --register` the one writer of the registry record in the branch and of the two lines in the main checkout's `.local/trial-attempts.jsonl`. No daemon, timer, host or live engine is touched.

## The question and its rule

00152's question at the second month: does record 47's book, scored on the 857 returns after the spent holdout window through 2026-11-29, stay inside the band its own in-sample history draws for a run of that length? The slice holds 00152's 659 returns and the 198 after them.

## D1 — the pick: the owner's word

- The owner's picks of 2026-12-01 (23:32:01Z), asked what to start beside the rollout's 08Z leg, verbatim: "T0122 revalidation, T0016 link fix, EUR.HOLD read".
- The owner's word of 2026-12-01 (23:42:26Z), told that the local rolling set ended at 2026-10-27 and that its extension was 00152's D1, verbatim: "Fetch now, start it (Recommended)" — the read is as of 2026-11-29, the hub's head at that fetch, past 2026-11-27, the first as-of a month after 2026-10-27 (00152 D10). Both words stand in the phase-6 decisions log's `[iter-217]` pick entry, written before this spec's hash (D5).

## D2 — the instrument, the slice, the band and the rule

00152's D2 to D6 at this as-of: record 47's book built by `_crossfreq_book` over `ohlc-rolling` as of 2026-11-29 at `_RECORD44_CONFIG`, no `--accept-holes`; the slice the 857 returns between the closes of consecutive bars both stamped at or after 2026-07-10 00:00Z, through 2026-11-29 20:00, the spent holdout window read as history and never scored; the band the 5th-percentile Sharpe and 95th-percentile drawdown over every run of 857 reference returns at offsets 0, 6, 12, …; the instrument check, the two legs and the verdicts `adopt` or `park` as 00152 D5 states them, never `reject`; the reported reads as 00152 D6 lists them, the deflated Sharpe ratio at P1's true count with this record, 8.

## D3 — the family, the count and the record

- **Family P1**, unbudgeted: no bucket slot is spent. `n_trials_in_family` 8, P1's seven records and this one. No seeds.
- **The record** names record 47 in its variant and notes, with the as-of day, the line's sha256 and the slice's span.

## D4 — the subject, beside the frozen module

- **A new ruled subject**, `p1-revalidation-2`, in a new `cli/research/subjects_p1.py`, which never imports `cli.research.subjects`: 00152 D8's subject at `n_trials=8` and `spec` this file, with its three refusals — a `--window`, its own; a slice of fewer than 180 returns and a reference shorter than the slice, each `cli/portfolio/revalidation.py`'s `RevalidationError`, which the build re-raises as a `SubjectError`.
- **The move**: the five statements of the chain the measured basis traces — `_crossfreq_book`, `_crossfreq_inputs`, `_RECORD44_CONFIG`, `_refuse_unfed_grids` and `_series` — leave the frozen module for `cli/research/subject_core.py`, which never imports the frozen module, and the frozen module imports all five back, so `record44-crossfreq`, `p1-revalidation` and `p1-reprice` bind the same objects. The move is proven by each name's bytecode and global-binding identity across the move, and lowers `tests/test_research_subjects_frozen.py`'s statement ceiling by the five statements in the same commit; the subject contract's module tuple names `subjects_p1`.
- **The routing**: `infra/scripts/consumers.sh --direct` maps a changed file only to a test that names it, and CI skips the data-gated tests, so a data-gated test that reaches `cli/research/subject_core.py` through the `cli.research` package — the moved builder, `_capturing_union`, `Subject` — is routed to a change there only by naming it. Each names it in its module docstring, and a case of `tests/test_research_subjects_frozen.py` is the census that holds it: every `tests/test_*.py` whose module mark is `data` (`tests/test_data_gated_marker.py`'s reading) and which imports a `cli.research` module is a reader `consumers.sh --tests --direct cli/research/subject_core.py` lists.
- **Proven before it reads the real set**: 00152 D8's subject cases run against `p1-revalidation-2` — the in-sample prefix off record 47 gives no verdict, fewer than 180 returns are refused — and its metrics carry `n_trials` 8 where `p1-revalidation`'s carry 6; D8's band, leg and holdout cases stay `cli/portfolio/revalidation.py`'s, which both subjects call unchanged.

## D5 — the hash rule and the order of work

00152 D9's: before this spec's hash nobody computes a return after 2026-03-31 over the real data; the measured basis reads through 2026-03-31 alone and the slice's bars without a return. After the hash: the run with `--register` as of 2026-11-29, the record, the `[iter-217]` verdict entry, T0122's next steps, the replay case for the record.

## D6 — what a verdict changes

00152 D10's: nothing on the live path; `adopt` adds the second out-of-time reading beside record 47, `park` is a finding to the owner read by value, the production kill criteria unchanged. T0122's monthly bullet names the next run: a new subject and spec over 00152's design at `n_trials` one above the registry's last P1 count, on the rolling set's first as-of a month or more after 2026-11-29, once an operator has extended the set.

## Out of scope

Extending `ohlc-rolling` past 2026-11-29; any change to record 47, to `p1-revalidation` or `p1-reprice` beyond the move, the deployable, the engine or a rung; a subject that re-runs monthly without a new spec, which would end 00152's pre-registration by hash; any read of `data/ohlc-holdout-2026-07-10`; T0122's other next steps.
