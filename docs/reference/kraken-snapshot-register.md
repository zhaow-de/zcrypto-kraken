# Kraken Reference-Data Snapshot Register

**Scope:** ground-truth Kraken **public** reference data for the
candidate basket (master-plan §3) — per-pair margin/leverage/order-minimum facts and the Kraken internal symbol-alias
ledger, fetched live from Kraken's public `AssetPairs`/`Assets` endpoints (no API key) and rendered by `cli/snapshot/`
(see `docs/specs/00001-snapshot-register-design.md`). This reconfirms the master-plan §14 ⏱ facts that are derivable
without a live account; the account-gated facts are under *Deferred* below.

**Fetched from:** `GET https://api.kraken.com/0/public/AssetPairs`, `GET https://api.kraken.com/0/public/Assets`
(1437 pairs / 865 assets in the full response at fetch time).

**Fetched at:** 2026-12-07T13:26:21+00:00 (UTC)
**Raw snapshot sha256:** `53898ae9ea341edeba64520fe51fd1485d6effbd5236142dabc93036ef59a6c9`

> **This header always carries the LATEST sweep.** The re-confirmation log at the foot of this file
> records every sweep with its own counts and hash.

## Candidate-basket margin & leverage ground truth

| Symbol | Kraken pair | wsname | Margin | Leverage buy | Leverage sell | Ordermin | Costmin | Status |
| -- | -- | -- | -- | -- | -- | -- | -- | -- |
| BTC/EUR | XXBTZEUR | XBT/EUR | yes | 2,3,4,5,6,7,8,9,10 | 2,3,4,5,6,7,8,9,10 | 0.00006 | 0.45 | online |
| ETH/EUR | XETHZEUR | ETH/EUR | yes | 2,3,4,5,6,7,8,9,10 | 2,3,4,5,6,7,8,9,10 | 0.002 | 0.45 | online |
| SOL/EUR | SOLEUR | SOL/EUR | yes | 2,3,4,5,6,7,8,9,10 | 2,3,4,5,6,7,8,9,10 | 0.05 | 0.45 | online |
| XRP/EUR | XXRPZEUR | XRP/EUR | yes | 2,3,4,5,6,7,8,9,10 | 2,3,4,5,6,7,8,9,10 | 4 | 0.45 | online |
| ADA/EUR | ADAEUR | ADA/EUR | yes | 2,3,4,5,6,7,8,9,10 | 2,3,4,5,6,7,8,9,10 | 20 | 0.45 | online |
| LINK/EUR | LINKEUR | LINK/EUR | yes | 2,3,4,5,6,7,8,9,10 | 2,3,4,5,6,7,8,9,10 | 0.35 | 0.45 | online |
| DOGE/EUR | XDGEUR | XDG/EUR | yes | 2,3,4,5,6,7,8,9,10 | 2,3,4,5,6,7,8,9,10 | 50 | 0.45 | online |
| LTC/EUR | XLTCZEUR | LTC/EUR | yes | 2,3,4,5,6,7,8,9,10 | 2,3,4,5,6,7,8,9,10 | 0.08 | 0.45 | online |
| DOT/EUR | DOTEUR | DOT/EUR | yes | 2,3,4,5 | 2,3,4,5 | 3.9 | 0.45 | online |
| AVAX/EUR | AVAXEUR | AVAX/EUR | yes | 2,3,4,5,6,7,8,9,10 | 2,3,4,5,6,7,8,9,10 | 0.5 | 0.45 | online |
| ETH/BTC | XETHXXBT | ETH/XBT | yes | 2,3,4,5 | 2,3,4,5 | 0.002 | 0.00002 | online |
| SOL/BTC | SOLXBT | SOL/XBT | yes | 2,3,4 | 2,3,4 | 0.05 | 0.00002 | online |

All twelve §3 candidate symbols resolve to an **online, margin-enabled** Kraken pair as of the fetch above — none are
missing and none have lost margin eligibility since the master plan was drafted. Leverage caps split into two bands:
2–10× on nine of the ten EUR-quoted majors, and a lower 2–4×/2–5× band on the two BTC-quoted relative-value legs
(ETH/BTC, SOL/BTC) plus DOT/EUR, the one EUR major that caps at 2–5× — consistent with §3's "leverage caps per pair
to be pulled from `AssetPairs` as ground truth" note.

## Endpoint-reported fee ladder, borrow rate & margin bands

> **The fee columns here are NOT the fee source of truth — `kraken-fee-schedule.md` is.**
> Since sweep #3 Kraken's public `AssetPairs` serves **no fee ladder on any pair**, so the fee columns read `-` and
> detect nothing. The schedule in force since 2026-07-09 is **0.40 % maker / 0.80 % taker** at tier 1, with breaks at
> \$2.5k/\$10k/\$25k, recorded in `kraken-fee-schedule.md`; the account read — authenticated `kraken volume`, step 6
> of the sweep — is the machine read of the level and the tier.

| Symbol | Taker % (base) | Maker % (base) | Fee tiers | Borrow: base (shorts) | Borrow: quote (longs) | Collateral value | Margin call | Margin stop | Long limit | Short limit |
|---|---|---|---|---|---|---|---|---|---|---|
| BTC/EUR | - | - | - | 0.01 | 0.02 | 0.99 | 80 | 40 | 130 | 100 |
| ETH/EUR | - | - | - | 0.02 | 0.02 | 0.99 | 80 | 40 | 2300 | 2300 |
| SOL/EUR | - | - | - | 0.02 | 0.02 | 0.925 | 80 | 40 | 16000 | 16000 |
| XRP/EUR | - | - | - | 0.02 | 0.02 | 0.95 | 80 | 40 | 1400000 | 1400000 |
| ADA/EUR | - | - | - | 0.02 | 0.02 | 0.925 | 80 | 40 | 6300000 | 4200000 |
| LINK/EUR | - | - | - | 0.02 | 0.02 | 0.9 | 80 | 40 | 85000 | 37000 |
| DOGE/EUR | - | - | - | 0.02 | 0.02 | 0.925 | 80 | 40 | 13000000 | 11000000 |
| LTC/EUR | - | - | - | 0.02 | 0.02 | 0.925 | 80 | 40 | 17000 | 11000 |
| DOT/EUR | - | - | - | 0.02 | 0.02 | 0.925 | 80 | 40 | 200000 | 120000 |
| AVAX/EUR | - | - | - | 0.02 | 0.02 | 0.9 | 80 | 40 | 110000 | 98000 |
| ETH/BTC | - | - | - | 0.02 | 0.01 | 0.99 | 80 | 40 | 1000 | 800 |
| SOL/BTC | - | - | - | 0.02 | 0.01 | 0.925 | 80 | 40 | 3400 | 2600 |

Borrow and margin columns carry no such caveat and **agree** with the account-confirmed figures:
`margin_rate` is the per-4h rollover rate on the **extended** currency, and the endpoint's per-asset
point values sit inside `kraken-fee-schedule.md`'s ranges (BTC 0.01 vs its 0.01–0.02 %; alts
0.02 vs its 0.02–0.04 %) — EUR excepted: that file's borrow table is keyed on the extended **base** currency (BTC
plus nine alts) and its only fiat figure is a worked example for a **USD** leg (~0.025 %), so the ten EUR rows' 0.02
long-leg rate is rendered here with no band in the schedule to sit inside, while the two /BTC rows' 0.01 quote does
sit inside BTC's band. **Both sides are rendered because they price opposite trades**: a
SHORT sells the borrowed base, so the base column prices it; a **LONG on margin buys with borrowed
quote currency**, so the quote column prices the book's long leg. That agreement is worth keeping,
because the borrow rate is the term that makes alt shorts ~2× BTC shorts and drives the
short-BTC-only thesis.

`margin_rate` lives on the *asset*, not the pair.

**Account-gated, but not human-gated:** the account's realised fee **tier** depends on 30-day volume and needs the
live account — served by authenticated `kraken volume`, so the sweep reads it **automatically** and records it in the log below,
which holds the standing value; `kraken-fee-schedule.md` owns the ladder that value selects from (⏱ account-confirmed 2026-07-07). MiCA status, tax rules and market-data pricing have no endpoint at all and are human
re-reads at the go/no-go.

## Symbol-alias ledger

| Kraken code | Common symbol |
| -- | -- |
| XBT | BTC |
| XDG | DOGE |

Resolved from the live `Assets` result (`XXBT.altname == "XBT"`, `XXDG.altname == "XDG"`), confirming the master-plan
§3 alias ledger (XBT=BTC, XDG=DOGE) against ground truth rather than a transcribed doc. Every other candidate-basket
asset's Kraken altname matches its common ticker directly (no alias).

## Provenance

- **Raw snapshot file:** `data/snapshots/kraken-refdata-20261207T132621Z.json` (gitignored; not committed — `uv run zcrypto snapshot sweep` archives each sweep's).
- **Raw snapshot sha256** (the header's): a sha256 over the canonical JSON of the raw `AssetPairs`/`Assets` results
  only (not `fetched_at`), so it is reproducible from the raw responses alone.
- **Derivation code:** `cli/snapshot/` (`fetch.py`, `assetpairs.py`, `register.py`), unit-tested against a trimmed,
  real (fetched-once-live) fixture under `tests/fixtures/` — see `docs/specs/00001-snapshot-register-design.md`.

## Re-confirmation log

The master plan marks these facts as externally owned and requires re-confirmation at Phase 0 and again at go-live;
\[[T0113]\] carries it as a **monthly** routine rather than a single pre-live step, because every entry here is a
third-party fact that can move in any month and a stale one is silent. **Each sweep bumps the header even when nothing
changed** — otherwise the next reader cannot tell a re-confirmed register from an abandoned one.

| Sweep | Fetched at (UTC) | Full response | Raw sha256 | Candidate-basket verdict | Account fee tier |
| -- | -- | -- | -- | -- | --- |
| #0 (Phase 0, iter-002) | 2026-07-07T03:29:00+00:00 | 1509 pairs / 809 assets | `e1510e98…3226e3` | 12/12 online + margin-enabled; the reference all later sweeps compare against | **Tier 1, \$0 30-day volume** — read from the logged-in Fee tab the same day (T0000), which is what makes `kraken-fee-schedule.md` authoritative |
| #1 (monthly, 2026-08-04) | 2026-08-04T10:40:09+00:00 | 1429 pairs / 824 assets | `89e15dba…922f24` | **UNCHANGED** — all 12 still online and margin-enabled, identical leverage bands, `ordermin`, `costmin` and aliases (re-rendered and diffed against the committed table: no cell moved) | **not re-read** — recorded blank rather than inherited; at \$0 volume the tier cannot have moved, but *cannot have* is not *was checked* |
| #2 (monthly, 2026-09-04) | 2026-09-04T08:11:18+00:00 | 1446 pairs / 840 assets | `bb84ee1a…8c9fbc` | **UNCHANGED (basket)** — all 12 still online and margin-enabled; leverage bands, `ordermin`, `costmin` and the alias ledger identical cell-by-cell. **The endpoint's borrow and limit columns moved**: `margin_rate` for shorts fell to 0.02 on ADA (was 0.04), AVAX (0.03) and DOT (0.024), so all nine alts now sit at the FLOOR of `kraken-fee-schedule.md`'s 0.02–0.04 % band — inside it, so no downstream figure is re-priced and `cli/costs/margin.py`'s bands still bound it; position limits moved on 7 legs (nothing outside this table reads them). Fee columns unchanged, so the drift detector is quiet. Venue churn: 4 pairs / 2 assets gone (CGN, ICX), 21 / 18 added — no candidate among them | **Tier 1, \$46.71 30-day spot volume** (futures \$0.00; AoP \$115.25) — read from the logged-in Fee tab 2026-09-04. Tier unchanged since #0, so nothing re-prices: \$46.71 selects the same tier-1 rates as \$0.00 (`cli/costs/fees.py`, run rather than assumed). AoP \$115.25 sits below the \$20,000 rung, the lowest the AoP ladder has, so it grants no tier; futures volume is \$0.00, below any threshold. Qualification takes the most favourable of the three, and none clears |
| #3 (pre-entry, rung 2, 2026-10-01) | 2026-10-01T10:11:46+00:00 | 1455 pairs / 852 assets | `0d642fc5…632860` | **UNCHANGED (basket)** — all 12 still online and margin-enabled; leverage bands, `ordermin`, `costmin` and the alias ledger identical cell-by-cell, and `tests/test_costmin_drift.py` green on this snapshot. **The endpoint's fee ladder is gone**: `fees` and `fees_maker` are empty on all 1455 pairs, where all 1446 carried one at #2, so the fee columns read `-` and the drift detector they were has nothing left to detect; the fee level now comes from the account read alone. **Borrow and limits moved**: AVAX's `margin_rate` for shorts rose to 0.034 (was 0.02), inside `kraken-fee-schedule.md`'s 0.02–0.04 % band and below `cli/costs/margin.py`'s high bound, and the model has never held a short, so nothing re-prices; position limits moved on 7 legs (nothing outside this table reads them). Venue churn: 1 pair gone (MONAUSD), 10 added; no asset gone, 12 added — no candidate among them | **Tier 1, \$1,832.80 30-day spot volume** (futures \$0.00; AoP \$1,629.98) — read by authenticated `kraken volume` on 2026-10-01: maker 0.40 %, taker 0.80 %, the next tier at \$2,500 (maker 0.30 %, taker 0.60 %). Tier unchanged since #0, so nothing re-prices. The volume sits \$667 below tier 2, so trading inside rung 2's box could cross it and move the maker rate the box's fills are priced at. AoP \$1,629.98 sits below the \$20,000 rung, so it grants no tier. The attended remainder — the ladder's shape and the AoP ladder — not re-read |
| #4 (monthly, 2026-10-31, after rung 2's exit) | 2026-10-31T14:55:40+00:00 | 1464 pairs / 859 assets | `64c45e02…1e8c13` | **`ordermin` MOVED on 8 of 12 legs** — all 12 still online and margin-enabled; leverage bands, `costmin` and the alias ledger identical cell-by-cell, and `tests/test_costmin_drift.py` green on this snapshot. **Raised**: BTC/EUR 0.00005 → 0.00006, ETH/EUR 0.001 → 0.002, XRP/EUR 1.65 → 4, ETH/BTC 0.001 → 0.002. **Lowered**: SOL/EUR 0.06 → 0.05, LINK/EUR 0.55 → 0.35, LTC/EUR 0.1 → 0.08, SOL/BTC 0.06 → 0.05. **What it moves**: the engine's `ordermin` — the Cache instrument's `min_quantity`, loaded when the adapter connects — still read the floors before this move on 2026-10-31. The fix is T0224's; no code moves in this sweep. **Borrow moved**: AVAX's `margin_rate` for shorts fell to 0.02 (was 0.034), back to the floor of `kraken-fee-schedule.md`'s 0.02–0.04 % band, so nothing re-prices. Position limits moved on 7 legs (nothing outside this table reads them). Venue churn: no pair or asset gone; 9 pairs / 7 assets added — no candidate among them | **Tier 1, \$365.50 30-day spot volume** (futures \$0.00; AoP \$1,594.99) — read by authenticated `kraken volume` on 2026-10-31: maker 0.40 %, taker 0.80 %, the next tier at \$2,500 (maker 0.30 %, taker 0.60 %). Tier unchanged since #0, so nothing re-prices; the volume sits \$2,134.50 below tier 2. AoP \$1,594.99 sits below the \$20,000 rung, so it grants no tier. The attended remainder — the ladder's shape and the AoP ladder — not re-read |
| #5 (entry week, rung 3, 2026-11-07) | 2026-11-07T20:05:43+00:00 | 1468 pairs / 860 assets | `f8f0d92d…8e9722` | **UNCHANGED (basket)** — all 12 still online and margin-enabled; leverage bands, `ordermin`, `costmin` and the alias ledger identical cell-by-cell, and `tests/test_costmin_drift.py` green on this snapshot. `margin_rate` and collateral unchanged, so nothing re-prices; no announced delisting. Position limits moved on 5 legs (nothing outside the margin-bands table reads them). Venue churn: 6 pairs / 2 assets added (`EURCV`, `KOR`), 2 pairs / 1 asset gone (`VELODROME`) — no candidate among them | **Tier 1, \$159.61 30-day spot volume** (futures \$0.00; AoP \$1,587.50) — read by authenticated `kraken volume` on 2026-11-07: maker 0.40 %, taker 0.80 %, the next tier at \$2,500 (maker 0.30 %, taker 0.60 %). Tier unchanged since #0, so nothing re-prices; the volume sits \$2,340.39 below tier 2. AoP \$1,587.50 sits below the \$20,000 rung, so it grants no tier. The attended remainder — the ladder's shape and the AoP ladder — not re-read |
| #6 (monthly, 2026-12-07) | 2026-12-07T13:26:21+00:00 | 1437 pairs / 865 assets | `53898ae9…59a6c9` | **UNCHANGED (basket)** — all 12 still online and margin-enabled; leverage bands, `ordermin`, `costmin` and the alias ledger identical cell-by-cell, and `tests/test_costmin_drift.py` green on this snapshot. `margin_rate` and collateral unchanged, so nothing re-prices; no announced delisting. Position limits moved on 7 legs, ADA, LINK, DOGE, LTC, DOT, AVAX and SOL/BTC (nothing outside the margin-bands table reads them). Venue churn: 6 pairs / 5 assets added (`BFI`, `INFI`, `PEARL`, `XLA`, `XTEN`), 37 pairs / 0 assets gone — no candidate among them | **Tier 1, \$207.17 30-day spot volume** (futures \$0.00; AoP \$1,539.73) — read by authenticated `kraken volume` on 2026-12-07: maker 0.40 %, taker 0.80 %, the next tier at \$2,500 (maker 0.30 %, taker 0.60 %). Tier unchanged since #0, so nothing re-prices; the volume rose \$47.56 from #5 and sits \$2,292.83 below tier 2. AoP \$1,539.73 sits below the \$20,000 rung, so it grants no tier. The attended remainder — the ladder's shape and the AoP ladder — not re-read |

The last column exists because the account's own tier is the one fact here the **public** endpoints cannot supply — authenticated `kraken volume` serves it, and `cli/costs/fees.py` encodes the ladder it selects from. A sweep that silently carried the previous row's tier forward would manufacture exactly the false confirmation this log was built to make impossible, so an unperformed read is recorded as *not re-read*, never as unchanged.

**The verdict is read from the rendered candidate table, never from the raw hash.** Kraken's universe churns between
sweeps while the twelve §3 candidates hold, so the hash differs on a sweep in which no candidate fact moved —
**a changed hash is not a changed fact**, and treating it as one would manufacture an alarm every month.

**What stays parked: the observed margin/rollover bands.** No endpoint reports them and reading them takes a live
margin position, which no sweep does. The fee tier and AoP are read every sweep and recorded in the log above.

## Deferred: account-gated facts

Kraken's public endpoints do not carry the live maker/taker fee tier, the July-9-2026 Assets-on-Platform (AoP)
qualification rule, or the observed margin opening/rollover bands on majors — those require the live Kraken account.
**They are no longer "pending".** `T0000` collected them on 2026-07-07 and is **resolved and archived**
(`docs/open-topics/archive/T0000-phase0-account-actions.md`); the values live in
`docs/reference/kraken-fee-schedule.md`, and `cli/costs/fees.py` encodes that ladder verbatim. What
remains is keeping them current: the tier, the 30-day spot and futures volumes and the AoP held value are
the **automated** part of the monthly sweep (`/zcrypto-refdata-sweep` step 6, via `kraken volume`), and the
ladder's shape plus the AoP qualification ladder stay attended — the re-read that lost its trigger when T0000 was
archived, and now has one again.
