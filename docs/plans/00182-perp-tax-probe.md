# The perpetuals tax probe Implementation Plan
> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
**Goal:** The spot transform maps Kraken's two wallet-transfer rows, `transfer`/`spottofutures` to a `Withdrawal` and `transfer`/`spotfromfutures` to a `Deposit`, and sets aside the derivatives side's row of a move beside its spot twin where the export carries it; the two runbooks gain the lines for a move between the wallets; and the decisions log records the probe's design and, after the owner's attended sitting, its result.
**Architecture:** Task 1 is the design entry, which the spec puts ahead of every other task. Task 2 is runbook prose. Task 3 is `cli/tax/blockpit.py` and its tests, blocked until the owner reads the export's spelling (spec D8), and it takes one of two shapes by what that read shows. No task touches `cli/engine/`: spec D6 leaves the engine's ledger allowlist as it is. Task 4 is the result entry, written from the owner's report of the sitting, an attended step.
**Tech Stack:** Python 3.15, pytest, `infra/scripts/mutate-probe.sh`.
**Spec:** `docs/specs/00182-perp-tax-probe-design.md`
**Tier** — `uv run python infra/scripts/tier.py --paths cli/tax/blockpit.py tests/test_tax_blockpit.py tests/fixtures/tax_blockpit/window-1-blockpit.csv.provenance.json tests/fixtures/tax_blockpit/window-2-blockpit.csv.provenance.json infra/runbooks/engine-procedures.md infra/runbooks/bookkeeping.md docs/research/14.phase6-decisions.md`, run at `2c5410888`:
```
tier: light
light cli/tax/blockpit.py
light tests/test_tax_blockpit.py
light tests/fixtures/tax_blockpit/window-1-blockpit.csv.provenance.json
light tests/fixtures/tax_blockpit/window-2-blockpit.csv.provenance.json
```
## Global Constraints
- The spec is the authority; a step that names one of its decisions reads it there. Where it is silent this plan rules, in *Rulings where the spec is silent*.
- The worktree is the branch's, `feat/00182-perp-tax-probe`; each command runs from its root. No task reaches a fleet host or Kraken: no `ssh`, no `infra/scripts/host-run.sh`, no converge, no `kraken` CLI, no `ZCRYPTO_LIVE_VENUE_TESTS`. None reads `data/`, `/mnt/zhao-crypto/`, `.local/memo.md` or a vault-shaped path; a search is `git grep` with the six pathspecs ':!*vault.yml' ':!*.vault' ':!*.sops.*' ':!*vault-password' ':!*vault-password.*' ':!infra/ansible/files/*_ed25519'.
- **No account export is read by any agent.** The export's strings (Task 3 Step 1) and the sitting's results (Task 4) come from the owner through the coordinator, as labels, strings, signs, counts and pass or fail, never an amount (spec, *Operating model*). The tests use synthetic ids and amounts, never the owner's.
- No file under `cli/engine/` changes (spec D6); that path's Fable review floor is therefore not this branch's.
- `mkdir -p .tmp/implementer .local/00182` once, its own call, before the first command. Each pytest run carries `-q -p no:cacheprovider --basetemp=.tmp/implementer/pt`.
- The strings the spec fixes, exactly (D5): the labels `Withdrawal` and `Deposit`; the comments `kraken transfer/spottofutures` and `kraken transfer/spotfromfutures`; the refusal reason `a derivatives wallet's row with no spot transfer beside it`. An EUR `spotfromfutures` row is a `Deposit`, never `Non-Taxable In`.
- Operator surfaces carry no internal token: `infra/runbooks/` pages and `cli/` string literals hold no spec serial, decision number, `iter-`, `T<NNNN>` or phase number (`tests/test_internal_terms_not_operator_visible.py`). The decisions log is not such a surface and is never formatted.
- **A commit:** the task's files written; `git add <its paths>`, its own call; `uv run pre-commit run --files <its paths>`, re-run until clean, the `add` again where it rewrote a file; the task's test command, its own call; `git commit -F <a message file>`, its own call, the message ending with the session's two trailers. Conventional Commits; never an amend; one state-changing git command a call.
- **The merge** is before 2027-01-01 (spec D8), and only once the coordinator has read, from rung 3's daily-read session's types since the fills and then the next weekly export's on-screen read, that the spot ledger shows no `derivatives*` row but the move's; one that does goes to the owner first.
- **Probes** run on the committed tree, the script refusing a dirty one; on this `light` tier the floor is one probe a new guard file, and this plan probes every new or changed guard through its own `-k` case, as CLAUDE.md asks of a commit that adds a guard. An arm's sed reads the committed text, after `ruff format`; an arm the script refuses as a no-op sed is fixed to the committed line, never the code to the arm. An arm's `--control` is a fault its case must fail under; its `--mutation` is the fault the guard exists to catch. Each arm's printed verdict line is appended to `.local/00182/probes-task-3.txt`, its own call, and goes whole into the PR body; a commit message describes a probe without its verdict words.
## Rulings where the spec is silent
- **Task 1 runs first.** The spec writes the design entry "before the sitting and the plan's first task"; this plan makes it Task 1, so it precedes every other task, and the sitting waits on it alone (spec D8).
- **The new cases live in `tests/test_tax_blockpit.py`** beside the cases they extend; the move's ledgers are written per case under `tmp_path`, with LEDGER_1's header line and a trades file of TRADES_1's header line alone.
- **The provenance's `inputs.ledgers` keeps the file's own `rows`, `first_time` and `last_time`**, set-aside rows counted; every check and the mapping run over the rows the set-aside keeps.
- **The two sign refusals' reasons**, which D5 names only by shape: `a transfer to the derivatives wallet that debits nothing` for a `spottofutures` row whose amount is not below zero, under the kind `transfer/spottofutures`; `a transfer from the derivatives wallet that credits nothing` for a `spotfromfutures` row whose amount is not above zero, under the kind `transfer/spotfromfutures`. A row moving nothing never reaches either, `map_rows` counting it `no_movement` first.
- **A twinless row is refused and kept out of the mapping**, so it is refused once, by the set-aside, and not again as an unmapped type.
## Review Focus
- **The derivatives side's row before or after its twin in the export.** The API answers it first (spec B14); the set-aside test runs both orders (Task 3, branch A).
- **A twin a second apart, of another amount, absent, or shared by two derivatives rows.** Each is refused; the twinless test runs all four (Task 3, branch A).
- **A move back in EUR.** It is a `Deposit` for the merge, not `_deposit`'s `Non-Taxable In`; the mapping case's `spotfromfutures` row is in EUR (Task 3).
- **A `transfer` of any other subtype, or none, and a `derivativestransfer` row.** Still refused; three `REFUSALS` cases (Task 3).
- **The provenance of a window with a set-aside row.** Its `rows` counts the file's three and `set_aside` names the txid; the set-aside test asserts both (Task 3, branch A).
## File structure
- `cli/tax/blockpit.py`: `_to_futures` and `_from_futures` beside `_deposit`; `SINGLE` gains their two keys; in branch A, `SET_ASIDE` and `set_aside` beside `map_rows`, and `transform` calls `set_aside` first and writes `set_aside` into the provenance.
- `tests/test_tax_blockpit.py`: the closed-world case, five `REFUSALS` cases, the mapping case; in branch A, the set-aside and twinless cases. In branch A both golden provenance files gain `"set_aside": {}`.
- `infra/runbooks/engine-procedures.md` and `infra/runbooks/bookkeeping.md`: Task 2's lines; in branch B, bookkeeping step 3's sentence.
- `docs/research/14.phase6-decisions.md`: Tasks 1 and 4.
---
### Task 1: The `[00182]` design entry (spec, *The decisions-log entries* 1)
**Files:** `docs/research/14.phase6-decisions.md`. Waits on the owner's approval of the spec at `2c5410888`.
- [ ] **Step 1: Load `iteration-closeout`**, whose form the entry follows.
- [ ] **Step 2: Append the entry**, a blank line after the file's last line, `{{LOGGED}}` the day `date -u +%F` prints when it is written:
```text
[00182] How is Blockpit's treatment of Kraken's perpetuals measured while rung 3 runs untouched? (Decision: 1)
  The owner's words, verbatim and in order, as spec 00182's *The owner's word* records them: 2026-12-18, verbatim: "concerning the tax, please design the probe and let's run it without interferring the ongoing rung3."; 2026-12-18, on the wallet choice, verbatim: "Actually I have the choice to select the wallet theme, either Spot+Margin with separately Deriatives, or Unified wallet where all the three together. Moreover, at Blockpit side, Kraken and Kraken Futures are two types of integration, therefore we may need to enhance this cli to produce two types of files for the Blockpit import. Which wallet type I should choose. Concerning the 50 USDC, I don't see it an issue. […]"; 2026-12-18, by about 16:16Z, verbatim: "Yes, please." — the answer to the coordinator's proposal: separate wallets; Blockpit's own Kraken Futures integration first; about 50 USDC deposited into the spot wallet from a wallet outside Kraken that the owner holds, and transferred to the derivatives wallet; 2026-12-18, by about 16:49Z, verbatim: "Re the "two things": (1) Yes, I've chosen the theme of separate wallet. (2) Yes, USDC is in the list from Spot->Derivatives transfer, balance matched. I'm waiting for your signal to do the transfer, though."; 2026-12-18, by 16:52:01Z, after the coordinator's signal, verbatim: "Done. 54.763911 USDC transfered from Spot to Derivatives"; 2026-12-18, verbatim: "Re 00182, does it generate enought figures to cover the cases we would need with meaningful amount?" — the coordinator's answer: legs of USD 17 held six hours earn about USD 0.002 of funding a leg, which Blockpit's report reads 0,00, as T2's report read its "0,00" lines beside "Margin-Gewinn 0,14" (`docs/research/14.phase6-decisions.md:516`); the coordinator proposed legs of about USD 100 held about three days, funded by the USDC already in the derivatives wallet; 2026-12-18, by 17:01:11Z, verbatim: "Yes, please amend the spec and go ahead". The USDC came into the spot wallet from a wallet outside Kraken that the owner holds, credited at 16:44:12Z, and the owner moved the whole balance to the derivatives wallet at 16:51:12Z.
  1. **The probe as spec 00182's D1 to D4 design it: separate wallets, the USDC as the only collateral, two opposite `PF_*` legs of about USD 100 held across at least 72 hourly settlements, read through Blockpit's own Kraken Futures integration against Kraken's derivatives log.** **Taken** (owner, 2026-12-18: "Yes, please." and, for legs of about USD 100 held about three days, "Yes, please amend the spec and go ahead").
  2. **Unified Wallet.** Spot balances back the futures positions, so a futures loss, fee, funding payment or interest charge would take EUR or a basket coin out of rung 3's spot wallet without a trade, moving the equity mark; Kraken does not say what Unified does to the spot API's answers the engine reads (D1).
  3. **Funding in EUR or a basket coin.** The mark counts both, so it is taken paused with the series re-minted, and a pause spanning a boundary leaves its week measured and not decided, inside the go/no-go's run of weeks; a coin's move takes the re-birth too (D2).
  4. **A linked derivatives sub-account.** A second account with its own setup time, for a probe of two positions (D2).
  5. **A manual file built from the derivatives log first.** Master plan §11 has Blockpit's classification measured, not argued, and names Kraken Futures' own integration; the manual file is the fallback a failed criterion opens, as T3 followed T2 (D4).
  6. **Legs of USD 17 held three to six hours.** About USD 0.002 of funding a leg, which the report reads 0,00; over 72 settlements a receiving leg of USD 100 nets a median of USD +0.0167 to +0.0317 (B7).
  The spot transform maps `transfer`/`spottofutures` to a `Withdrawal` and `transfer`/`spotfromfutures` to a `Deposit`, and sets aside the derivatives side's row of a move beside its spot twin where the export carries it (D5). The engine's ledger allowlist stays as it is, the weekly read settling its `ignored` line in `days.md` (D6). A pass makes the classification the probe verifies the reporting treatment of record for Kraken's perpetuals; a fail opens a fallback import built from Kraken's derivatives log, as a topic (D7).
  Logged {{LOGGED}} on feat/00182-perp-tax-probe.
```
- [ ] **Step 3: No slot is left.** `grep -c '{{LOGGED}}' docs/research/14.phase6-decisions.md` prints `0`.
- [ ] **Step 4: Test and commit.** The test command: `uv run pytest tests/test_decisions_log_shape.py tests/test_decisions_log_ties.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt`, every case passing, 50 before the entry. Message `docs(research): the [00182] entry — the perpetuals tax probe's design, the owner's words verbatim`.
### Task 2: The runbook lines (spec D5, D6)
**Files:** `infra/runbooks/engine-procedures.md`, `infra/runbooks/bookkeeping.md`.
- [ ] **Step 1: `engine-procedures.md`, the loop's description.** The sentence
```text
A deposit or a withdrawal moves equity without a trade, so it is taken paused, with the series re-minted ([step 6](#rung-3-hand-act)).
```
becomes
```text
A deposit or a withdrawal of EUR or of a basket coin moves equity without a trade, so it is taken paused, with the series re-minted ([step 6](#rung-3-hand-act)).
```
- [ ] **Step 2: `engine-procedures.md`, the weekly read.** At the end of the item that opens `3. **Read the ledger reconciliation**: each unmatched id explained`, after one space:
```text
Each type on the `row types this reader places nowhere:` line is settled against the export in `docs/reference/rung3/days.md`, by the act that wrote it, and a type no act accounts for goes to the owner.
```
- [ ] **Step 3: `engine-procedures.md`, step 6's item 4**, a new line after item 3:
```text
4. **A deposit, a withdrawal, or a move between Kraken's spot and derivatives wallets, of an asset the mark does not count — neither EUR nor a basket coin — moves no equity and stops nothing.** It is taken armed, with no re-mint and no re-birth, and kept in spot no longer than the move takes, since a flatten sells any coin Kraken lists a pair for. Its spot rows are read on the weekly read's `rows with no fill behind them by construction:` line, and a move's derivatives-side row on `row types this reader places nowhere:`. The act is recorded in `docs/reference/rung3/days.md`. A trade of such an asset into EUR is item 3's deposit, and into a basket coin item 2's act as well.
```
- [ ] **Step 4: `bookkeeping.md`, step 6.** At the end of the item that opens `6. **Import into Blockpit**`, after one space:
```text
A USDC or other `Withdrawal` or `Deposit` whose comment names `transfer/spottofutures` or `transfer/spotfromfutures` is a move between Kraken's own wallets, merged by Blockpit with the Kraken Futures integration's row of the same asset, or linked by hand on Account Health where it is not.
```
- [ ] **Step 5: Test and commit.** The test command, the internal-terms scan and the three files that read the runbooks: `uv run pytest tests/test_internal_terms_not_operator_visible.py tests/test_engine_draftplan.py tests/test_ops_daily_classify.py tests/test_ops_daily.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -m "not slow"`, every case passing, 1670 before the task. Message `docs(runbooks): a move between Kraken's spot and derivatives wallets, of an asset the mark does not count, is taken armed`.
### Task 3: The transform maps a move between the wallets (spec D5)
**Files:** `cli/tax/blockpit.py`, `tests/test_tax_blockpit.py`; in branch A `tests/fixtures/tax_blockpit/window-1-blockpit.csv.provenance.json` and `tests/fixtures/tax_blockpit/window-2-blockpit.csv.provenance.json`; in branch B `infra/runbooks/bookkeeping.md`.
**Interfaces:** Produces `_to_futures(row: LedgerRow, trades: dict[str, TradeRow], mapped: Mapped) -> None` and `_from_futures(...)` of the same signature; in branch A `SET_ASIDE: frozenset[tuple[str, str, str]]` and `set_aside(ledger: list[LedgerRow]) -> tuple[list[LedgerRow], dict[str, list[str]], list[Refusal]]`.
- [ ] **Step 1: The gate — the export's spelling (spec D8).** The mapping cannot be written before the export's spelling is read, and nothing in this task is written before this step. It waits until the owner has read on screen, in the first Kraken ledger export over 2026-12-18 (the weekly read's of Monday 2026-12-21 at the latest), whether it carries the move's derivatives-side row, and the `type`, `subtype` and `wallet` cells of each of the move's rows, and the coordinator has handed the strings over. `deposit`, an empty subtype and `spot / main`, and `transfer`, `spottofutures` and `spot / main`, take this task as written. Then **branch A**: the export carries the third row, its three strings `<T>`, `<S>` and `<W>` below; **branch B**: it does not. Any other spelling, wallet or row stops the task and goes to the owner.
- [ ] **Step 2: The failing cases.**
  - `test_the_mapped_keys_are_the_closed_world`: `set(blockpit.SINGLE) | set(blockpit.GROUPED)` equals `{("deposit", ""), ("earn", "reward"), ("rollover", ""), ("margin", ""), ("transfer", "spottofutures"), ("transfer", "spotfromfutures"), ("trade", "tradespot"), ("settled", ""), ("collateralconversion", ""), ("spend", "dustsweeping"), ("receive", "dustsweeping")}`; branch A, `blockpit.SET_ASIDE == {(<T>, <S>, <W>)}`; branch B, `not hasattr(blockpit, "SET_ASIDE")`.
  - `REFUSALS` gains, over LEDGER_1: `transfer_other_subtype`, LFX027's `type` `transfer` and `subtype` `spottostaking`, "no mapping is written"; `transfer_empty_subtype`, LFX027's `type` `transfer` and `subtype` empty, "no mapping is written"; `derivatives_transfer`, LFX027's `type` `derivativestransfer` and `subtype` empty, "no mapping is written"; `to_futures_credits`, LFX027's `type` `transfer` and `subtype` `spottofutures`, "a transfer to the derivatives wallet that debits nothing"; `from_futures_debits`, LFX001's `type` `transfer`, `subtype` `spotfromfutures` and `amount` `-1250.0`, "a transfer from the derivatives wallet that credits nothing".
  - `test_a_move_out_and_back_maps_to_a_withdrawal_and_a_deposit`: a ledger of three `spot / main` rows — `LMV001-SYNTH-LEDGER`, 2031-03-03 09:00:00, `deposit`, USDC, amount 50.0, balance 50.0; `LMV002-SYNTH-LEDGER`, 09:05:00, `transfer`/`spottofutures`, USDC, −50.0, balance 0.0; `LMV003-SYNTH-LEDGER`, 2031-03-04 09:00:00, `transfer`/`spotfromfutures`, EUR, 20.0, balance 20.0; each fee 0.0 — run through `blockpit.transform` with the header-only trades file writes, as (Label, Outgoing Asset, Outgoing Amount, Incoming Asset, Incoming Amount, Comment, Trx. ID), `("Deposit", "", "", "USDC", "50.0", "kraken deposit", "LMV001-SYNTH-LEDGER")`, `("Withdrawal", "USDC", "50.0", "", "", "kraken transfer/spottofutures", "LMV002-SYNTH-LEDGER")` and `("Deposit", "", "", "EUR", "20.0", "kraken transfer/spotfromfutures", "LMV003-SYNTH-LEDGER")`, and `written.closing == {"EUR": "20", "USDC": "0"}`.
  - Branch A, `test_the_derivatives_side_of_a_move_is_set_aside_beside_its_spot_twin`, parametrized `cross_first` and `spot_first`: LMV001 and LMV002 above with `LMV012-SYNTH-LEDGER` beside LMV002 — 09:05:00, `<T>`/`<S>`, USDC, `<W>`, amount 50.0, balance 50.0 — before it or after it; the run writes `{"Deposit": 1, "Withdrawal": 1}` (`written.label_rows`), `written.closing == {"USDC": "0"}`, the provenance's `set_aside == {<T>: ["LMV012-SYNTH-LEDGER"]}` and its `inputs.ledgers.rows == 3`.
  - Branch A, `test_a_derivatives_side_row_without_its_spot_twin_is_refused`, parametrized `twin_absent` (LMV002 dropped), `twin_other_amount` (LMV002 at −49.0, balance 1.0), `twin_a_second_apart` (LMV002 at 09:05:01) and `twin_shared` (a second such row, `LMV013-SYNTH-LEDGER`, beside LMV012): the run raises `Refused` with a refusal whose reason is `a derivatives wallet's row with no spot transfer beside it`, and no output file exists.
- [ ] **Step 3: Red.** `uv run pytest tests/test_tax_blockpit.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k "closed_world or transfer or futures or move_out_and_back or set_aside or spot_twin"`: the closed-world, mapping and branch-A cases and `to_futures_credits` and `from_futures_debits` fail; `transfer_other_subtype`, `transfer_empty_subtype` and `derivatives_transfer` already pass, the closed world refusing them today (spec B4), and they guard the change against widening it.
- [ ] **Step 4: The mapping.** Beside `_deposit`, `_to_futures` and `_from_futures`: a row whose `amount` is not below, resp. above, zero is refused under the kind `transfer/spottofutures`, resp. `transfer/spotfromfutures`, with the reason of *Rulings where the spec is silent*; otherwise one `OutRow` as spec D5 gives it, `_unsigned(row.amount)` the outgoing amount, `*_fee(row)` its fee. Each guard is the function's own line `    if row.dec("amount") >= 0:`, resp. `    if row.dec("amount") <= 0:`. `SINGLE` becomes one entry a line, a trailing comma after the last, so `ruff format` keeps it so, `("transfer", "spottofutures"): _to_futures,` and `("transfer", "spotfromfutures"): _from_futures,` after `("margin", ""): _margin,`, the literal opening on its own line `SINGLE = {`.
- [ ] **Step 5: Branch A, the set-aside.** `SET_ASIDE = frozenset({(<T>, <S>, <W>)})` and `TWIN_SUBTYPES = ("spottofutures", "spotfromfutures")` beside `SINGLE`; `set_aside` beside `map_rows`; `transform` calls it on the ledger it reads, its refusals leading the list it refuses with, runs `map_rows` and every check over the rows it keeps, and writes `"set_aside": aside,` into the provenance record, one line, beside `"no_movement"`. The algorithm, which the signature leaves open:
```python
def set_aside(ledger: list[LedgerRow]) -> tuple[list[LedgerRow], dict[str, list[str]], list[Refusal]]:
    twins = [row for row in ledger if row.type == "transfer" and row.subtype in TWIN_SUBTYPES]
    used: set[str] = set()
    kept, aside, refusals = [], defaultdict(list), []
    for row in ledger:
        if (row.type, row.subtype, row.wallet) not in SET_ASIDE:
            kept.append(row)
            continue
        twin = next(
            (
                twin
                for twin in twins
                if twin.txid not in used
                and twin.time == row.time
                and twin.asset == row.asset
                and twin.dec("amount") == -row.dec("amount")
            ),
            None,
        )
        if twin is None:
            refusals.append(Refusal((row.txid,), row.type, "a derivatives wallet's row with no spot transfer beside it"))
        else:
            used.add(twin.txid)
            aside[row.type].append(row.txid)
    return kept, {kind: sorted(txids) for kind, txids in sorted(aside.items())}, refusals
```
  Both golden provenance files gain `"set_aside": {}`, each written back in the one-line form it holds, `json.dumps(record, sort_keys=True) + "\n"`; `test_a_run_writes_window_ones_golden_rows_and_provenance`, `test_each_input_is_read_once_and_its_rows_parse_the_bytes_it_hashed` and `test_window_two_after_window_one_maps_to_its_golden` read them.
- [ ] **Step 6: Branch B, bookkeeping step 3.** At the end of the item that opens `3. **Read the CSVs**`, after one space:
```text
The walk of `kraken ledgers` counts one row more than the CSV for each move between Kraken's spot and derivatives wallets in the window, the API carrying the derivatives side's row, and a difference of exactly that many does not refuse the zip.
```
- [ ] **Step 7: Green, and commit.** The test command: `uv run pytest tests/test_tax_blockpit.py tests/test_internal_terms_not_operator_visible.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt`, every case passing, `tests/test_tax_blockpit.py` 153 before this task. Message `feat(tax): a move between Kraken's spot and derivatives wallets maps to a Withdrawal or a Deposit` and, in branch A, `, the derivatives side's row set aside beside its spot twin`.
- [ ] **Step 8: The probes**, each line its own call on the committed tree:
```bash
infra/scripts/mutate-probe.sh --file cli/tax/blockpit.py --control 's/^SINGLE = {$/SINGLE_RENAMED = {/' --mutation '/("transfer", "spotfromfutures"): _from_futures,/d' -- uv run pytest tests/test_tax_blockpit.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k mapped_keys_are_the_closed_world
infra/scripts/mutate-probe.sh --file cli/tax/blockpit.py --control 's/^SINGLE = {$/SINGLE_RENAMED = {/' --mutation 's/^    ("transfer", "spotfromfutures"): _from_futures,$/&\n    ("transfer", "spottostaking"): _from_futures,/' -- uv run pytest tests/test_tax_blockpit.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k transfer_other_subtype
infra/scripts/mutate-probe.sh --file cli/tax/blockpit.py --control 's/^SINGLE = {$/SINGLE_RENAMED = {/' --mutation 's/^    ("transfer", "spotfromfutures"): _from_futures,$/&\n    ("transfer", ""): _from_futures,/' -- uv run pytest tests/test_tax_blockpit.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k transfer_empty_subtype
infra/scripts/mutate-probe.sh --file cli/tax/blockpit.py --control 's/^SINGLE = {$/SINGLE_RENAMED = {/' --mutation 's/^    ("transfer", "spotfromfutures"): _from_futures,$/&\n    ("derivativestransfer", ""): _from_futures,/' -- uv run pytest tests/test_tax_blockpit.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k derivatives_transfer
infra/scripts/mutate-probe.sh --file cli/tax/blockpit.py --control 's/^def _to_futures(/def _to_futures_gone(/' --mutation '/^def _to_futures/,/^def /s/    if row.dec("amount") >= 0:/    if False:/' -- uv run pytest tests/test_tax_blockpit.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k to_futures_credits
infra/scripts/mutate-probe.sh --file cli/tax/blockpit.py --control 's/^def _from_futures(/def _from_futures_gone(/' --mutation '/^def _from_futures/,/^def /s/    if row.dec("amount") <= 0:/    if False:/' -- uv run pytest tests/test_tax_blockpit.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k from_futures_debits
infra/scripts/mutate-probe.sh --file cli/tax/blockpit.py --control 's/"kraken transfer\/spottofutures"/"kraken transfer"/' --mutation '/^def _from_futures/,/^def /s/"Deposit"/"Non-Taxable In"/' -- uv run pytest tests/test_tax_blockpit.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k move_out_and_back
```
  Branch A adds:
```bash
infra/scripts/mutate-probe.sh --file cli/tax/blockpit.py --control 's/^def set_aside(/def set_aside_gone(/' --mutation 's/"set_aside": aside,/"set_aside": {},/' -- uv run pytest tests/test_tax_blockpit.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k set_aside_beside_its_spot_twin
infra/scripts/mutate-probe.sh --file cli/tax/blockpit.py --control "s/\"a derivatives wallet's row with no spot transfer beside it\"/\"refused\"/" --mutation '/and twin.time == row.time/d' -- uv run pytest tests/test_tax_blockpit.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k without_its_spot_twin
```
  Each prints the script's killed verdict; any other verdict stops the task, the fix a new commit.
### Task 4: The `[00182]` result entry (spec, *The decisions-log entries* 2) — attended
**Files:** `docs/research/14.phase6-decisions.md`. Runs only after the sitting's step 10, with the owner's report of it in hand: the contracts, sides, sizes and the tickers read's UTC stamp the coordinator gave at step 2; the fill times of steps 3 and 7; the hour-ends held, and an early close or a liquidation if one came; and for each of C1 to C6 and C7's first part, its labels, sections, signs, counts and pass or fail. No agent opens an export to fill a gap: a criterion the report leaves out is asked of the owner. The entry lands on this branch before its whole-branch review; should step 10 fall after the branch must merge (spec D8), which branch takes the entry is put to the owner while this PR is open.
- [ ] **Step 1: Load `iteration-closeout`.**
- [ ] **Step 2: Append the entry** in `[iter-172]`'s shape: `[00182] Does Blockpit's own Kraken Futures integration pass the probe's criteria, read on <the day of step 10> against Kraken's derivatives log, or is a fallback opened? (Decision: <1 or 2>)`; its context line with the report's facts above and no amount; each criterion's line as the owner read it; C7's second part named pending at the December window; `1. **PASS**` and `2. **FAIL**`, the one taken marked **Taken** with the owner's words; on a FAIL the topic's id, opened through `topic-ops`; `Logged <date -u +%F> on feat/00182-perp-tax-probe.`
- [ ] **Step 3: Test and commit.** Task 1's test command, every case passing. Message `docs(research): the [00182] result — <PASS or FAIL> on the owner's read of <the day>`.
