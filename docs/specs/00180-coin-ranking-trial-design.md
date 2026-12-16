# Ranking Kraken's perpetual coins with a 24-input linear model, long the top fifth and short the bottom fifth — one trial, judged against zero

**Status.** A design for the owner to approve; nothing of it has run on real prices. Iteration `iter-221`, branch `feat/iter-221-coin-ranking`, a new family `R1` in a new bucket `R` with a budget of one (D9). The owner's word on 2026-12-16, after the made-up-data check passed: "if it survives the check, write the one-trial design, override any budget limit". That word asks for this text and lifts the budget; the run needs its own yes, and so do the rulings listed under *What only the owner can grant*. The question: **does a daily ranking of Kraken's liquid perpetual contracts by price and volume alone earn more than it costs to trade and to hold?** The rule, the data and the pass mark are fixed by this spec's sha256 before any return of the rule on real prices is computed. A no is a full answer, and the family closes with it.

## What only the owner can grant

1. **The short rules, waived by name for this one trial.** Master plan §4 calls standing market-neutral books dead at this venue; §5's B3 never shorts a single alt and takes no machine-ranked coins, and the same section puts standing market-neutral books with margined legs out of scope; §10 allows shorts in the core tier alone, "never a mirror-image book", entered only in a confirmed bear, with a hard stop and a time stop. This book breaks each of them. The waivers of `[iter-218]` and `[iter-220]` in `10.phase4-decisions.md` covered other trials. This one covers a backtest only: live trading keeps every rule.
2. **Zero as the rival.** The house kill bar compares a book with a benchmark and refuses a benchmark of zero (`cli/alpha/killbar.py`). A book that is long and short in equal money has no natural benchmark but zero, so D7's test replaces the bar for this trial.
3. **The search of crypto price history, reopened for this trial.** The last `[iter-220]` entry stopped it "unless the owner reopens it".
4. **The family and its budget of one** (D9).
5. **One download**: Kraken's own file of funding rates since inception, a public zip of 109,980,750 bytes that needs no login (D5).
6. **The run itself**, which spends the trial.

## The measured basis

Read on 2026-12-16 from public endpoints and the project's archive of Kraken's daily files. Every script and what it prints is named in `docs/reference/derivations/coin-ranking-checks.md`. Counts, dates, trading costs, holding costs, spreads and co-movement only: no signal was formed on real prices and no return of any rule was computed.

**The list.** 463 crypto perpetuals were alive at some time between 2022-10-01 and 2026-03-31, 345 of them with a USD spot file in the archive; the 118 without one cannot be ranked and are left out. By D2's rule 195 of them are ever listed from 2023-10-01 on. Kraken has since removed 80 of those, 29 of them before the window's end; a list drawn from today's contracts would hold none of the 80.

| Quarter | Listed | Average cost over the 90 days before, bp | Average cost charged under D4, bp | Coin-days not traded, % |
| --- | ---: | ---: | ---: | ---: |
| 2023Q4 | 86 | 11.8 | 12.9 | 1.3 |
| 2024Q1 | 88 | 13.1 | 10.4 | 0.7 |
| 2024Q2 | 103 | 11.4 | 9.6 | 1.4 |
| 2024Q3 | 121 | 10.9 | 11.5 | 7.1 |
| 2024Q4 | 109 | 11.2 | 10.5 | 2.3 |
| 2025Q1 | 121 | 11.3 | 13.8 | 4.1 |
| 2025Q2 | 116 | 12.9 | 12.4 | 7.3 |
| 2025Q3 | 108 | 10.8 | 8.6 | 1.1 |
| 2025Q4 | 124 | 12.2 | 13.0 | 8.2 |
| 2026Q1 | 107 | 17.2 | 13.1 | 10.2 |

Costs are a side, for a 1,000 USD market order, before the fee; the last two columns leave out the few contracts whose mark price stood still. Without D4's rule the same coins would have cost 25.0 bp on average at the hour of the trade, because in some hours an order book is nearly empty.

**The prices.** Kraken's public chart service still answers for removed contracts: the 01:00 UTC mark price exists for 98,212 of the 98,304 coin-days wanted, the 92 missing ones all `PF_FETUSD` during its token merger in 2024Q3.

**The orders.** On 2026-12-16 the smallest order on the 94 coins of the newest list that still trade was worth at most 6.3 USD. One sleeve's order is 6.8 USD a coin for an account of 2,500 and 27 for one of 10,000, so the book can be placed at either size.

## What the test can and cannot find

The whole design was run on 2,100 made-up price histories first. Each has lists of the real lengths, and each made-up coin borrows one real coin's spread, daily trading cost, untradable days and holding cost. A pattern of known strength is hidden in the prices, and the design's own test says whether it was found. Strength is the rank correlation with the next five days' return that the pattern adds.

| Hidden pattern | Found | Net return of the middle history, % of NAV a year at 0.4 a side |
| --- | ---: | ---: |
| none | 0.8 % of the time | −8.5 |
| 0.03, the same throughout | 10 % | 0.7 |
| 0.05, the same throughout | **57 %** | 11.1 |
| 0.05, one of its three parts replaced in January 2025 | 40 % | 7.7 |
| 0.05, one of its three parts replaced every January | 12 % | 2.0 |

- **The line was 50 % at strength 0.05 and at most 5 % at none, fixed before any rate was read.** Both hold, the first with an error of 2 points. Without costs the empty case reads 4.3 %, near the 5 % a sound test should give.
- **A miss will not prove there is nothing there.** Two real patterns in five would be missed even at full strength and perfectly steady, and most would be missed if they change from year to year, as patterns in prices usually do.
- **A pass would be hard to get by luck**: fewer than one empty history in a hundred passes, because costs take 8 % of NAV a year from a book with nothing in it.
- **The result leans on the cost level.** With trading and holding costs half as high again and no funding received, 57 % falls to 23 %.
- **0.05 is the generous reading of "strength".** The hidden pattern is built from the model's own inputs, so the model can see all of it, and it moves the average return as much as the ranking. A real pattern can rank coins well and still lose the money on a few large jumps.

## Operating model

One machine, one session at a time. Dispatched tasks work in the branch's worktree on made-up series alone. The controller's runs on `zcrypto-ops` read two new frozen datasets (D5) through read-only symlinks to the main checkout's copies, unlinked before the worktree goes. `zcrypto research eval --register` is the one writer of the registry record and of its line in the main checkout's `.local/trial-attempts.jsonl`. The freezer is the one writer of the two datasets, each written once and never rewritten, and pushed once to the NAS hub with `zcrypto data push`. No timer, engine, account or order is touched.

## Hypothesis

Over the next five days, the coins a linear model ranks highest on their own past prices and volumes beat the coins it ranks lowest by more than the fee, the crossing cost and the funding of holding both. The case against it is strong and is written down first (D6).

## D1 — the rule

Each day at 00:00 UTC every listed coin is ranked by one model's forecast (D3). At 01:00 UTC one of seven equal sleeves is renewed: it goes long the top fifth and short the bottom fifth, each coin an equal share of its side. So each sleeve is held seven days and a seventh of the book turns over daily.

- **Size**: 0.4 of NAV long and 0.4 of NAV short when every sleeve is full, so 0.4 / 7 a side in each. NAV is held fixed, so no sleeve divides by what is left of it and returns add. The test does not depend on this number. At 0.4 a side the house limits leave the targets unchanged: the largest is 0.4 / 17, 2.4 % of NAV, against a cap of 10 %. Drift can take a side past its target, to 0.52 of NAV at the peak of a middling made-up history and 0.61 in the worst of 60, so gross stays under the 1.5 limit.
- **A fifth** is `max(1, round(n / 5))` coins of the `n` that can be ranked that day; ties go by contract name.
- **Between renewals** a position drifts with its price and is not touched.
- **The start**: the sleeves start empty and fill one a day from 2023-10-01, every opening trade paid for.

## D2 — the list, as it could have been known

Fixed at each quarter's start from the 90 days before it. A coin is on it when Kraken's perpetual was open at that moment, its USD spot pair traded on at least 81 of those 90 days, and the median of Kraken's recorded hourly cost at 1,000 USD over them is at most 20 bp a side. Stablecoins, currencies, metals, shares and indices are out, the first two by name, because a removed contract no longer carries the category that would drop it. Removed contracts are in until the day they closed. Opening and closing dates come from Tardis's public instrument list. A coin whose ticker changed is two coins, the second entering once it has its own 81 days.

**Why the test starts on 2023-10-01**: Kraken's cost record begins on 2023-05-31, so this is the first quarter whose list needs no later knowledge.

## D3 — the model

One ridge regression over all coins together, the one the made-up-data check ran, with nothing left to tune.

- **Inputs**, 24 for each coin and day, from the USD spot pair's daily bars. With `p` the log close, `d` its daily change, `v` the log of one plus the day's traded USD, `s` the standard deviation of the last 20 `d`:
  - the change in `p` over 1, 3, 5, 10, 20 and 60 days, over `s` times the square root of the days (6);
  - where `p` stands between the lowest and highest close of the last 10, 20 and 60 days (3);
  - `p` less its 10- and 60-day means, over `s` (2);
  - the last 5 days' standard deviation over the last 60 days' (1), and `s` itself (1);
  - how straight the last 20 closes lie, as the R² of `p` on time (1); the share of rising days in the last 20 (1);
  - the sum of the last 20 changes in `v` over the sum of their sizes (1); the 5-day mean of `v` less its 61-day mean (1); the standard deviation of the last 20 `v` (1);
  - over 20 days, the correlation of `d` with the change in `v` (1) and of `p` with `v` (1);
  - over 20 days, the standard deviation of `|d|` times traded value, over its mean (1); how recent the highest close is (1);
  - the day's upper and lower wick, in logs, over `s` (2).
- **Scaling**: each input is replaced by its rank across that day's list, set to mean 0 and standard deviation 1. A missing day inside the window carries the last close with no volume; a coin without 61 days of history is not ranked.
- **Target**: the coin's plain return over the next five days less the list's mean, over `s`, cut at ±8.
- **Learning list**: not the futures list but every coin whose USD spot pair traded on 81 of the 90 days before the quarter at a median of 100,000 USD a day or more, from 2021-01-01. It is wider, it goes further back, and a coin needs no futures contract to teach the model.
- **Fits**: on 2023-10-01, then each 1 January, each on everything before it less the last five days, so that no target reaches into the year it forecasts. Four fits in all.
- **Penalty**: 0.1 times the number of rows, on inputs of variance one. It was set before any check and is not searched.
- **Exact replay**: the sums are formed one column at a time on one thread, since a plain matrix product gave different last digits at different thread counts.

## D4 — what is charged

- **Fee**: 5 bp a side, Kraken's futures taker fee at its lowest tier. No discount, rebate or maker fill is assumed.
- **Crossing cost**: Kraken's own recorded cost for that coin in the hour of the trade, half the gap between the two sides' fill prices for 1,000 USD, whatever it is.
- **No trade into an empty book**: a coin is traded on a day only if its recorded cost one hour earlier was 40 bp or less, twice the list's own line. If not, the sleeve leaves it as it is, opening and closing nothing, until that sleeve's next turn. The same holds when that hour has no recorded cost, and when the coin's mark price is missing or exactly what it was a day earlier, as it is when a contract is frozen. If the hour of the trade itself has no recorded cost, 40 bp is charged.
- **Funding**: Kraken's hourly funding on the position's value, paid by longs and received by shorts when positive, the reverse when negative.
- **A contract removed while held** is closed at its last mark price and pays the fee plus 40 bp. Whatever is open on the last day is closed and the closing paid for.
- **Not charged**: slippage above 1,000 USD an order, forced liquidation, the gap between a USD contract and a EUR account. The first does not bind at this size; the other two are limits of the result.

## D5 — the data

Two frozen sets, each with a manifest of file hashes, neither holding a row after 2026-03-31.

- `kraken-usd-daily`: daily open, high, low, close and volume of every USD pair in Kraken's archive, from the base file and each quarterly file, so pairs dropped from later files stay in.
- `kraken-futures-panel`: for each contract of D2, its opening and closing dates, the 01:00 UTC mark price of each day, the hourly recorded cost and the hourly funding.

**Funding comes from Kraken's own export.** The public service answers for one year only; the help page offers all history as a file. Whether removed contracts are in it is not stated. Where a contract or an hour is missing, the stand-in is the hourly gap between the contract and its index divided by 24, the level that matched Kraken's funding over the months where both exist (a daily slope of 0.0425, against 1/24 = 0.0417). The record gives the share of coin-hours priced by the stand-in. If that share is above one fifth, it is an instrument finding (D8, row 1).

## D6 — what is already known, and the case against

- **The window is not fresh.** Every reader of this design has lived through it, the registry holds 68 records on overlapping history, and public studies of the same idea cover the same months. A pass is a reason to test forward, never proof.
- **The project's earlier phase tried a close relative** (the public `zhaow-de/zcrypto` repository, iterations 21, 22 and 27). On 19 Binance coins with a five-day target and Qlib's 158 inputs, a tree model held long five and short five had a yearly Sharpe of −0.65 in 2022, +0.45 in 2023, −0.68 in 2024 and +0.47 in 2025, mean −0.10. It charged about 8 bp a side and neither funding nor tax, so it is weak evidence of the level; its sign still counts against this trial. The same ranking with a ridge was run long-only and did no better than trees.
- **The project's own momentum tilts** (records 60 to 62) were rejected on ten coins at 60 bp a side.
- **Elsewhere**, careful public tests report rank correlations of 0.06 to 0.11 over one to ten days, and little of it left after costs; in the closest one the short side lost about 30 % a year.
- **What is different here**: three to six times as many coins, the removed ones kept, each coin's own recorded cost, Kraken's own funding, longs and shorts together from the start, and a test whose power was measured before the trial.
- **No input was chosen from a study that covers the window.**

## D7 — the one test

The daily net return is the book's price return less fee, crossing cost and funding. **The trial passes if its mean over 2023-10-01 to 2026-03-31 is above zero with a one-sided p below 0.05**, from a t-statistic whose standard error allows for ten days of carry-over (Newey and West, Bartlett weights, normal tail: t above 1.645). It is the same test the made-up data was judged by. One test, one number, one reading.

| # | The record reads | Verdict |
| --- | --- | --- |
| 1 | an instrument check of D8 fails | instrument finding: fix and repeat, no trial spent |
| 2 | mean at or below zero | reject |
| 3 | mean above zero, p at or above 0.05 | reject: one trial was bought and it did not pass |
| 4 | mean above zero, p below 0.05 | pass: D10's next step opens |

**Beside it, deciding nothing**: the long side and the short side apart; each calendar year; price, fee, crossing cost and funding apart; the result with every cost half as high again; the part left after removing the book's exposure to the list's average return; the model's daily rank correlation; the worst day, the worst coin-day and the largest fall from a peak; turnover; the share of coin-days not traded; the probabilistic Sharpe ratio; and the two figures after tax.

**After tax.** Two figures, as master plan §11 asks: at 26.375 %, the flat rate, and at 47.475 %, the top income rate with the solidarity surcharge. Each calendar year's net gain is taxed, a year's loss is carried to later years, and costs and funding are taken as deductible. A flat tax on net gains makes a profit smaller and does not turn a loss into one, so it does not enter the test; it decides whether a pass is worth anything (D10). How the book would really be taxed is the Steuerberater's to say.

## D8 — checks before the verdict counts

1. The list's count in each quarter equals the basis table's.
2. On three made-up histories of the derivations page, the trial's own code gives the check script's daily net returns to within 1e-9, so that what is tested is what was measured.
3. At least four fifths of the coin-hours held carry Kraken's own funding (D5).
4. No row dated after 2026-03-31 is read, and no fit reads a target that ends after its cut.

A ruleless subject prints the counts, the costs and these checks first, with no return in its output.

## D9 — the family and its budget

Family key `R1` in a new bucket `R`, coin ranking, budget **one**. `cli/registry/budget.py`, the test that pins it and master plan §12's two budget sentences change together. No second variant is held in reserve: another model, horizon, size or list is a new design and a new word from the owner.

**The hash rule**: until this spec's sha256 is taken, nobody computes a return of this rule, or of any part of it, on real prices. The spec is hashed after the code's reviews close and before the run.

## D10 — what the verdict changes

- **Pass**: nothing goes live. If both after-tax figures are above zero, the next step is a forward reading under its own spec: the frozen rule scored on prices from after this spec's hash, the only fresh evidence there is, since 2026-04-01 to 2026-12-09 is spent. If either is not, the trial has passed and the idea is still not worth pursuing at this size.
- **Reject**: ranking these coins by price and volume alone is closed, with the family. The split between price, cost and funding says what killed it.

## Out of scope

Any live order, engine change or host; a buy-only book, which failed its own check; a second model, more inputs, another horizon, a sweep of any constant; `ohlc-rolling` and `data/ohlc-holdout-*`; stops and time stops, whose absence the worst-day figures show; fee tiers above the lowest.
