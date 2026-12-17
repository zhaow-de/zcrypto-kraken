# Ranking Kraken's perpetual coins with a 24-input linear model, long the top fifth and short the bottom fifth — one trial, judged against zero

**Status.** A design for the owner to approve; nothing of it has run on real prices. Iteration `iter-221`, branch `feat/iter-221-coin-ranking`, a new family `R1` in a new bucket `R` with a budget of one (D9). The owner's word on 2026-12-16, before the check of the idea on made-up prices was read: "if it survives the check, write the one-trial design, override any budget limit". It survived, so this is that design; the word lifts the budget and does not approve the run. The same day the owner said yes to the funding download and to building the code "without running it". The question: **does a daily ranking of Kraken's liquid perpetual contracts by price and volume alone earn more than it costs to trade and to hold, beyond what the market itself gives?** The rule, the data and the pass mark are fixed by this spec's sha256 before any return of the rule on real prices is computed. A no closes the family because one trial was bought, not because the idea is disproved.

## What only the owner can grant

The first yes cost no trial and is given:

1. **One download and the build.** Kraken's own file of funding rates since inception, a public zip of 109,980,750 bytes that needs no login. It was opened and counted before anything was built, and it covers the trial (D5).

The second yes spends the trial, and is asked when the code is built, read and checked:

2. **The run**, under these rulings, for this one backtest and nothing live:
   - **The short rules.** `[iter-218]` in `10.phase4-decisions.md` already lets a backtest hold a short and price a Kraken future. It does not lift master plan §4 (standing market-neutral books are "economically dead at this venue/size"), §5 (B3 never shorts a single alt; market-neutral books with margined legs are out of scope) or §10 (shorts in the core tier alone, entered only in a confirmed bear, with a hard stop and a time stop, "never a mirror-image book"). This book breaks each of them.
   - **The loss limits.** §10's drawdown ladder, daily-loss rule and volatility target are not applied either, and they would bite (*What the test can and cannot find*).
   - **The whole kill bar.** It compares a book with a benchmark, and a book long and short in equal money has none but zero, which the code refuses. D7's two conditions replace all of it: the deflated Sharpe leg, the 1.5 times cost leg, the worst-year leg and the cross-validation.
   - **The idea itself.** The plan holds it to be settled (D6). The last `[iter-220]` entry also stopped the search of crypto price history "for a bear-market strategy … unless the owner reopens it"; this is not one, but it searches the same history.
   - **The family** and its budget of one.

## The measured basis

Read on 2026-12-16 from public endpoints and the project's archive of Kraken's daily files. Every script is on `docs/reference/derivations/coin-ranking-checks.md`. Counts, dates, trading costs, holding costs, spreads and co-movement only: no signal was formed on real prices and no return of any rule was computed.

**The list.** 463 crypto perpetuals were alive at some time between 2022-10-01 and 2026-03-31. The 118 without a USD spot file in the archive cannot be ranked and are left out: 70 of the 162 that were removed before the end, and 48 of the 301 others. By D2's rule 195 contracts are ever listed from 2023-10-01 on. Kraken has since removed 80 of those, 29 of them before the window's end; a list drawn from today's contracts would hold none of the 80.

| Quarter | Listed | Average cost over the 90 days before, bp | Average cost when traded under D4, bp | Coin-days not traded, % |
| --- | ---: | ---: | ---: | ---: |
| 2023Q4 | 86 | 11.8 | 12.9 | 1.3 |
| 2024Q1 | 88 | 13.1 | 10.4 | 0.7 |
| 2024Q2 | 103 | 11.4 | 9.6 | 1.4 |
| 2024Q3 | 121 | 10.9 | 11.6 | 7.1 |
| 2024Q4 | 109 | 11.2 | 10.5 | 2.3 |
| 2025Q1 | 121 | 11.3 | 13.8 | 4.1 |
| 2025Q2 | 116 | 12.9 | 12.4 | 7.3 |
| 2025Q3 | 108 | 10.8 | 8.6 | 1.1 |
| 2025Q4 | 124 | 12.2 | 13.0 | 8.1 |
| 2026Q1 | 107 | 17.2 | 13.1 | 10.2 |

Costs are a side, for a 1,000 USD market order, before the fee. The last two columns were measured on daily closes of the mark price, so the checks' figures will be near them and not equal. They leave out eight of the 1,083 coin-quarters: `PF_FETUSD` twice, its mark price standing still, and six contracts that closed within 45 days of the quarter's start. Without D4's rule the same coins on the same days would have cost 20.7 bp on average at the hour of the trade, against 11.6 with it, because in some hours an order book is nearly empty.

**The prices.** Kraken's public chart service still answers for removed contracts: the hourly mark candle of 01:00 UTC exists for 98,238 of the 98,304 listed coin-days, the 66 missing ones all `PF_FETUSD` during its token merger, from 2024-07-27 to 2024-09-30.

## What the test can and cannot find

The whole design was run on 3,500 made-up histories: lists within four coins of the real lengths, each made-up coin borrowing one real coin's spread, daily cost, untradable days and holding cost, with a hidden pattern of known strength, or none, and with the average coin rising or falling throughout, or not. The pattern is built from three of the model's own 24 inputs, so the model can see all of it; a real pattern of the same strength in another shape would be found less often. Strength is the rank correlation with the next five days' return that the pattern adds. A trial passes when both conditions of D7 hold.

| Hidden pattern | Passes |
| --- | ---: |
| none, in five kinds of market from a 100 % fall to a 100 % rise a year | 0 to 1 % |
| 0.03, steady | 6 % |
| 0.05, steady | **57 %** |
| the same, the average coin falling 50 % a year | 49 % |
| the same, rising 50 % a year | 56 % |
| 0.05, a third of it replaced once, in January 2025 | 37 % |
| 0.05, a third of it replaced every January | 10 % |

Falls and rises are the sum of a year's daily moves of the average coin. Compounded, a typical coin loses about a third a year in the market without a trend, about three quarters in the one called a 100 % fall, and gains 70 to 100 % in the one called a 100 % rise.

The line, written down before any of these rates was read, was half or more at 0.05 without a trend and at most one in twenty with nothing planted in every market. Both hold.

- **A pass would be hard to get by luck**: 3 of 1,600 empty histories passed. Without the second condition 34 to 41 in 100 pass where the average coin moves 100 % a year, and 5 to 7 at 50 %, which is why it is there. It takes out one lean a year, so it can miss a lean that turns with the market: where the trend turned every four to five months at 300 % a year and coins followed the market by very different amounts, 4 to 8 in 100 empty histories passed, and 28 at 400 %; at 200 %, fewer than 1.
- **The second condition has a price.** Of the real patterns at 0.05 that hold the first it turns away 4 in 100 in a market without a trend, about 14 at 50 % a year, and about 40 in a 100 % fall.
- **A miss will not prove there is nothing there.** It rules out a strong and steady pattern. Nine in ten are missed when a third of the pattern changes every year, and more than nine in ten at strength 0.03.
- **The chance of a pass is small**: about 1 in 20 if a real pattern would be steady, about 1 in 95 if a third of it changed every year. These rest on one reader's judgement of how likely a real pattern is (0.05 in 7 of 100 worlds, 0.03 in 18, none in 75) and on the rates above. That reader thought three passes in ten would ever change the live book: about 1 in 65, or 1 in 320 if a third changed every year. An outside reading of the public studies calls 0.03 the safer figure to plan on, and there the design finds 6 in 100.
- **The line was cleared by this form, not by every one tried.** On spot the idea failed at 46 %; on futures, buying alone failed at 48 %, this book gave 54 % in its first form that stood and 57 % in the one before this. It rests on D4's no-trade rule, added when the true costs were seen and before its rate was read: in the form before this one, with the first condition alone, a reader measured 28 % without it and 58 % with it on the same 120 histories.
- **It depends heavily on costs, and on being paid funding.** Counted coin by coin, the book pays about 9 % of NAV a year in funding on some coins and receives about as much on others. On 160 of the same histories at 0.05, of which 63 % hold the first condition, 12 % hold it when no coin's receipts are counted, and 1 % when every cost and payment is half as high again as well. Funding in the made-up prices has no link to the pattern; on real prices it may well cost more on the coins the model likes. In the first futures form, 5 % a year more for each standard step of the forecast took the found rate from 54 to 33 %.
- **What it would earn.** At 0.05 and D1's size the middle history makes 10.9 % of NAV a year before tax, and its largest fall from a peak is 10.3 %. Seven in ten go past the 7.5 % at which master plan §10 would halve the size. Fees and crossing costs take about 8 % of NAV a year, so with no pattern the book loses about that.

## Operating model

One machine, one session at a time. Dispatched tasks work in the branch's worktree on made-up series alone. The controller's runs on `zcrypto-ops` read two new frozen datasets (D5) through read-only symlinks to the main checkout's copies, unlinked before the worktree goes. `zcrypto research eval --register` is the one writer of the registry record and of its line in the main checkout's `.local/trial-attempts.jsonl`. The freezer is the one writer of the two datasets, each written once, and frozen again only where a fault is found before the push, and pushed once to the NAS hub with `zcrypto data push`. No timer, engine, account or order is touched.

## Hypothesis

Over the next five days, the coins a linear model ranks highest on their own past prices and volumes beat the coins it ranks lowest by more than the fee, the crossing cost and the funding of holding both, and not merely because one side moves more with the market than the other. The case against it is strong and is written down first (D6).

## D1 — the rule

A bar stamped day `d` is complete at 00:00 UTC on `d + 1`. From it every listed coin is ranked by one model's forecast (D3), and at 01:00 UTC on `d + 1` one of seven equal sleeves is renewed: long the top fifth, short the bottom fifth, each coin an equal share of its side. So each sleeve is held seven days and a seventh of the book comes up for renewal daily. The list and the fit are those of the day of the trade.

- **Size**: 0.4 of NAV long and 0.4 of NAV short when every sleeve is full, so 0.4 / 7 a side in each. NAV is held fixed, so returns add and no sleeve divides by what is left of it. The test does not depend on this number.
- **A fifth** is `max(1, round(n / 5))` coins of the `n` that can be ranked that day; equal forecasts go by contract name.
- **Between renewals** a position drifts with its price and is not touched.
- **Start and end**: the sleeves start empty and fill one a day from 2023-10-01. On 2026-03-31 no sleeve is renewed and everything open is closed. Every trade is paid for, the first and the last included.

## D2 — the list, as it could have been known

Fixed at each quarter's start from the 90 days before it. A coin is on it when Kraken's perpetual was open at that moment, its USD spot pair traded on at least 81 of those 90 days, and the median of Kraken's recorded hourly cost at 1,000 USD over them, at least 720 hours of it, is at most 20 bp a side. Stablecoins, currencies, metals, shares and indices are out, the first two by name, because a removed contract no longer carries the category that would drop it. Removed contracts are in until the day they closed. Opening and closing dates come from Tardis's public instrument list, whose terms bar passing it on, so no part of it enters this public repository. A coin whose ticker changed is two coins, the second entering once it has its own 81 days.

**Why the test starts on 2023-10-01**: Kraken's cost record begins on 2023-05-31, so this is the first quarter whose list needs no later knowledge.

## D3 — the model

One ridge regression over all coins together, the one the made-up-price checks ran, with nothing left to tune.

- **Inputs**, 24 for each coin and day, from the USD spot pair's daily bars. With `p` the log close, `d` its daily change, `v` the log of one plus the day's traded USD (close times the file's volume), and `s` the standard deviation of the last 20 `d`:
  - the change in `p` over 1, 3, 5, 10, 20 and 60 days, over `s` times the square root of the days (6);
  - where `p` stands between the lowest and highest close of the last 10, 20 and 60 days (3);
  - `p` less its 10- and 60-day means, over `s` (2);
  - the last 5 days' standard deviation over the last 60 days' (1), and `s` itself (1);
  - how straight the last 20 closes lie, as the R² of `p` on time (1); the share of rising days in the last 20 (1);
  - the sum of the last 20 changes in `v` over the sum of their sizes (1); the 5-day mean of `v` less its 61-day mean (1); the standard deviation of the last 20 `v` (1);
  - over 20 days, the correlation of `d` with the change in `v` (1) and of `p` with `v` (1);
  - over 20 days, the standard deviation of `|d|` times one plus the day's traded USD, over its mean (1); how recent the highest close is, the oldest day 0 and today 19, the first of equal highs counting (1);
  - the day's upper wick, `ln(high / max(open, close))`, and lower wick, `ln(min(open, close) / low)`, over `s` (2).
- **Two lists.** The model learns on the **learning list**: every coin whose USD spot pair traded on 81 of the 90 days before the quarter at a median of 100,000 USD a day or more, from 2021-01-01, with stablecoins, currencies, gold tokens and wrapped or staked copies left out by the name list on the derivations page. It holds 40 to 117 coins in the test's quarters, goes further back than the futures list, and needs no futures contract. The model forecasts the **futures list** of D2.
- **Scaling**: each input is replaced by its rank, set to mean 0 and standard deviation 1: across that day's learning list to teach, across that day's futures list to forecast. Equal values are ranked in name order by a stable sort, the USD pair's name on the learning list and the contract's on the futures list. A day's ranks run over the coins of its list that can be ranked that day.
- **Target**: the coin's plain return over the next five days less the mean of the learning list's coins that have the fifth day's bar too, over `s`, cut at ±8.
- **Gaps**: a missing day inside the 61-day window carries the last close with no volume. A teaching row needs a bar on its own day and on the fifth day after it, and is left out without either. A coin with fewer than 61 days of history, counted in calendar days from its first bar, or with no bar for the day just closed, is not ranked, and its sleeves run off at their turns.
- **Fits**: on 2023-10-01, then each 1 January, each on everything before it less the last five days, so that no target reaches into the period it forecasts. Four fits in all.
- **Penalty**: 0.1 times the number of rows. The target is centred over the teaching rows and there is no intercept. The penalty was set before any check and is not searched.
- **Conventions**: standard deviations divide by n; the small constants that keep a divisor from zero are the check script's.
- **Exact replay**: the sums are formed one column at a time on one thread, since a plain matrix product gave different last digits at different thread counts.

## D4 — what is charged

- **Fee**: 5 bp a side, Kraken's futures taker fee at its lowest tier. No discount, rebate or maker fill is assumed.
- **Crossing cost**: Kraken's own recorded cost for that coin in the hour of the trade, half the gap between the two sides' fill prices for 1,000 USD, whatever it is; 40 bp if that hour has none.
- **No trade into an empty book**: a coin is traded on a day only if its recorded cost one hour earlier was 40 bp or less, twice the list's own line. The same holds when that earlier hour has no recorded cost, and when the coin's mark price is missing or exactly what it was a day earlier, as it is when a contract is frozen. The sleeve then leaves the coin as it is, opening and closing nothing, until its next turn. A coin so blocked keeps its rank and its place; the next one does not take it. The rule does not hold back the closing of everything on the last day.
- **A coin that leaves the list** is closed at its sleeves' next turns on which it may be traded.
- **Funding**: Kraken's hourly funding on the position's value at the start of the day, paid by longs and received by shorts when positive, the reverse when negative.
- **A contract removed while held** is closed that day at its last mark price, the 01:00 one of the closing day if there is one and else the last before it, and pays the fee plus 40 bp. A position whose price is missing keeps its last value and books the whole move when the price returns.
- **Not charged**: slippage above 1,000 USD an order, forced liquidation, the gap between a USD contract and a EUR account.

## D5 — the data

Two frozen sets, each with a manifest of file hashes, neither holding a row after 2026-03-31.

- `kraken-usd-daily`: daily open, high, low, close and volume of every USD pair in Kraken's archive, from the base file and each quarterly file, so most pairs dropped from later files stay in. Four archive names that end in `USD` without being priced in it are left out: `ETHPY` and `XBTPY` (against PYUSD), `XRPRL` (against RLUSD) and `XBTA` (against AUSD). The archive lacks the last quarter of a dropped pair, which touches eight listed coin-quarters (`LSK`, `WAVES`, `ANT`, `RNDR`, `MKR`, `AI16Z`, `MOVE`, `OM`; 490 of 98,304 coin-days). Six more lack one to five days each, 11 in all, one of them Bitcoin's 2024-03-31, which the archive does not hold. D3's rule for a missing bar keeps that gap from telling the model anything; the record names them.
- `kraken-futures-panel`: for each contract of D2, its opening and closing dates, the open of the hourly mark candle stamped 01:00 UTC for each day, the hourly recorded cost, and the hourly funding as a share of the position's value.

**Funding is Kraken's own, for 99.8 % of the listed coin-hours.** Counted on 2026-12-16, before anything was built:

- **The export** (`funding.zip`, sha256 `65ba6712a6ab657389d2795d3ed77bedb4270841dfe711147ae9df16e366edab`) holds 480 contracts, among them all 195 ever listed here and all 80 of those since removed. It ends on 2026-02-01 at 00:00 UTC and covers 93.5 % of the 2,359,296 listed coin-hours.
- **The public service** still answers for removed contracts and reaches back to 2025-12-10, so it fills the rest. On the 180,776 hours both hold, the two give the same number every time, at the same stamp.
- **The stand-in** is needed for 4,107 coin-hours, 2,772 of them `PF_FETUSD` around its merger: the contract's mean funding over that quarter, and 0 if it has none.

## D6 — what is already known, and the case against

**This project has written the idea off twice.** Master plan §1, under "established — not re-litigated here": "Cross-sectional ML ranking inverted OOS in the 2025–26 bear (PBO ≈ 0.9+)". §5, at B3: "The prior phases refuted ML cross-sectional selection *and* the L/S quantile spread OOS." The early log (the public `zhaow-de/zcrypto` repository, iteration 22) says the long-and-short strategy "should not be built". This trial is a last fair test of a refuted idea, not a first look.

- **What the early tests were.** 19 Binance coins, a five-day target, Qlib's 158 inputs and a tree model. Held long five and short five, the yearly Sharpe was −0.65 in 2022, +0.45 in 2023, −0.68 in 2024 and +0.47 in 2025, mean −0.10. It was the buy-only book that lost in 2025. They charged about 8 bp on each coin that came in, nothing on the one that left, and neither funding nor tax, so their level is weak evidence; their sign is not. A ridge on the same inputs was tried buy-only and did no better than the trees.
- **The project's own momentum tilts** (records 60 to 62) were rejected on ten coins at 60 bp a side.
- **Elsewhere** (the sources are on the derivations page), careful public tests report rank correlations of 0.06 to 0.11 over one to ten days, and little of it left after costs; in the closest one the short side lost about 30 % a year.
- **The window is not fresh.** The registry holds 68 records on overlapping history, and public studies of the idea cover the same months. A pass is a reason to test forward, never proof.
- **Two thirds of it is a what-if.** Kraken opened futures to European clients on 2025-05-20; the owner could not have placed one trade of this book on the 597 days before, of 913.
- **What is different here**: four and a half to six and a half times as many coins, most of the removed ones kept, each coin's own recorded cost, Kraken's own funding, and a test whose power was measured before the trial.

## D7 — the test

**Day `t`** runs from 01:00 UTC on `t − 1` to 01:00 on `t`. Its net return is the book's price return over it, less that day's funding, less the fee and crossing cost of the trades at its end. The days are 2023-10-01, which holds only the first trades' cost, to 2026-03-31: 913.

**The trial passes when both hold**, each read as a mean over its standard error, the error allowing for ten days of carry-over (Newey and West, Bartlett weights), and each above 1.645, the one-sided 5 % line:

1. the mean daily net return;
2. the mean of what is left of it after taking out the book's slope on the average return over the same day of the coins on the list when the day began, those without both prices left out; one slope for each calendar year of day `t`, which are the four fits' years, fitted with one common mean. On 2023-10-01, which no list precedes, the average is taken as zero.

The second is there because equal money is not equal risk: a book long calm coins and short wild ones earns in any falling market without ranking anything.

| # | The record reads | Verdict |
| --- | --- | --- |
| 1 | a check of D8 fails | instrument finding: the command prints and stores the failed check alone, no return or any part of one; fix and repeat, no trial spent |
| 2 | condition 1 fails | reject |
| 3 | condition 1 holds, condition 2 fails | reject: market exposure, not ranking |
| 4 | both hold | pass, stored as `park`: D10's next step opens, nothing is adopted |
| 5 | a mistake in the data or the code is found after any return was seen | the trial is spent and its record stands; only the owner can order a corrected run, shown beside it and never in its place |

**Beside it, deciding nothing**: the long side and the short side apart; each calendar year; price, fee, crossing cost and funding apart; the result with every cost and every coin's payment half as high again, a payment being what all its sleeves pay together and receipts staying as they are; the result without any coin's funding receipts, which fails about seven in eight made-up histories that hold a real pattern of 0.05; the four slopes; the second value with each year's slope also allowed to change with the list's average return over the 20 and the 60 days before, summed day by day, by two numbers common to all years (in the first 60 days over the days there are), and where that is not above 1.645 the record says that a pass may be market timing; the result without its best coin; the model's daily rank correlation; the worst day, the worst coin-day and the largest fall from a peak; turnover; the share of coin-days not traded; and two figures after tax.

**After tax.** At 26.375 %, the flat rate, and at 47.475 %, the top income rate with the solidarity surcharge, as master plan §11 asks for both. Each calendar year's net gain is taxed, a year's loss is carried to later years, and costs and funding are taken as deductible. How the book would really be taxed is the Steuerberater's to say. A tax on net gains makes a profit smaller, and can turn a small one into a loss when the good year comes first; it did so in none of 98 made-up passes, so it is shown and not tested.

## D8 — checks before any return is printed

1. **The list**: its count in each quarter equals the basis table's, and the learning list's in each quarter from 2021Q1 the derivations page's.
2. **The book**: on thirty made-up histories of the derivations page, ten each of its seeds 7000, 7001 and 7002, the trial's own code, at 1.0 a side and with a closed contract keeping its place in the ranks and in the list's average as the script has it, gives the check script's daily net returns, and both of its test values, to within 1e-9. The rules a made-up history does not reach (a closed contract out of the ranks, a missing price, a coin that leaves the list while blocked, a missing bar) are each tested on a short series worked out by hand.
3. **The clock**: on the real inputs, for three dates, changing every bar, price, cost and funding from that moment on, and every later closing date, leaves every earlier rank and order the same; and in each quarter from 2023Q4, for more than half the coins on its list, the close of bar `d` is, by the quarter's middle day, nearer the 01:00 mark price of `d + 1`, one hour away, than that of `d`, 23 hours away, and than that of `d + 2`, 25 hours away, every other coin read being named and a coin with no day to read counting against the half. The second half is there because a bar that already stands a day early in the data, or a price a day late, moves nothing in the first: its close is then nearest the price of `d + 2`. It is asked of each quarter because the bars come from several files, and a fault in one is a fault over a stretch: one quarter's bars a day early put every coin read in that quarter off, but at most 13 of 195 over all ten quarters together, and a whole year's 57 or 73. A build that uses each bar one day early passed on 40 of 40 histories with nothing in them, so this check matters most.
4. **The funding**: Kraken's own covers at least 99 % of the listed coin-hours, and the export and the public service give the same number on every contract and hour both hold, to within 1e-12 plus one millionth of the rate. The freezer refuses to write the set otherwise.
5. **The dates**: no row after 2026-03-31 is read.

A ruleless subject prints the counts, the costs and these checks first, with no return in its output.

## D9 — the family and its budget

Family key `R1` in a new bucket `R`, coin ranking, budget **one**. `cli/registry/budget.py`, the test that pins it and master plan §12's two budget sentences change together. No second variant is held in reserve: another model, horizon, size or list is a new design and a new word from the owner.

**The hash rule**: until this spec's sha256 is taken, nobody computes a return of this rule, or of any part of it, on real prices. The spec is hashed after the code's reviews close and before the run.

## D10 — what the verdict changes

- **Pass**: nothing goes live. The figure will be too high: in the made-up histories that passed, the middle one made 15.2 % of NAV a year, against 10.9 over all of them. Half of those that passed fell more than 7.5 % from a peak, where the plan's loss limits, not applied here, would have cut the size. New prices need about two years to give the same test an even chance at 0.05. The next step is a forward reading of the frozen rule on prices from after this spec's hash, under its own spec and the owner's word, since 2026-04-01 to 2026-12-09 is spent.
- **Reject**: the family closes. What is ruled out is a strong and steady pattern, not a weak or changing one. The split between price, cost, funding and market exposure says what killed it.

## Out of scope

Any live order, engine change or host; a buy-only book, which failed its own check; a second model, more inputs, another horizon, a sweep of any constant; `ohlc-rolling` and `data/ohlc-holdout-*`; stops and loss limits, whose absence the worst-day figures show; fee tiers above the lowest.
