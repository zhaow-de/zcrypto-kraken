![Version](https://img.shields.io/badge/version-v0.0.0-blue)
![GitHub License](https://img.shields.io/github/license/zhaow-de/zcrypto-kraken)
![Python Version from PEP 621 TOML](https://img.shields.io/python/required-version-toml?tomlFilePath=https://raw.githubusercontent.com/zhaow-de/zcrypto-kraken/develop/pyproject.toml)
![Coveralls](https://img.shields.io/coverallsCoverage/github/zhaow-de/zcrypto-kraken)

# zcrypto

Learning-for-Fun quant-trading research project for Kraken (spot + spot-margin).

<!-- mdformat-toc start --slug=github --maxlevel=4 --minlevel=2 -->

- [Requirements](#requirements)
- [Usage](#usage)
  - [`zcrypto capture`](#zcrypto-capture)
  - [`zcrypto liquidations`](#zcrypto-liquidations)
  - [`zcrypto liquidations-poll`](#zcrypto-liquidations-poll)
  - [`zcrypto liquidations-backfill`](#zcrypto-liquidations-backfill)
  - [`zcrypto engine`](#zcrypto-engine)
  - [`zcrypto archive`](#zcrypto-archive)
  - [`zcrypto panel`](#zcrypto-panel)
  - [`zcrypto data`](#zcrypto-data)
  - [`zcrypto derivatives`](#zcrypto-derivatives)
  - [`zcrypto research`](#zcrypto-research)
  - [`zcrypto tick`](#zcrypto-tick)
  - [`zcrypto snapshot`](#zcrypto-snapshot)
  - [`zcrypto tax`](#zcrypto-tax)
  - [`zcrypto vintage`](#zcrypto-vintage)
  - [`zcrypto onchain`](#zcrypto-onchain)
- [Configuration](#configuration)
  - [`[zcrypto]`: dataset paths](#zcrypto-dataset-paths)
  - [`[zcrypto.engine]`: shadow-engine settings](#zcryptoengine-shadow-engine-settings)

<!-- mdformat-toc end -->

## Requirements<a name="requirements"></a>

- **Python 3.15** (pinned in `.python-version`).
- **[uv](https://docs.astral.sh/uv/)** — run `uv sync` to install/refresh the locked environment.

## Usage<a name="usage"></a>

```bash
zcrypto [OPTIONS]          # or: uv run python -m cli [OPTIONS]
```

| Option | Description |
| -- | -- |
| `-v`, `--version` | Show the application version and exit. |
| `-l`, `--log <path>` | Append JSONL logs to this file. If unset, plain-text logs go to stdout. |
| `--log-level {DEBUG,INFO,WARNING,ERROR}` | Log threshold (default `INFO`). Applies to the `zcrypto.*` loggers. |
| `--ship-logs` | Also ship logs to the Loki `ZCRYPTO_LOKI_URL` names. Requires `ZCRYPTO_LOKI_URL`, `ZCRYPTO_LOKI_USERNAME`, `ZCRYPTO_LOKI_PASSWORD`, `ZCRYPTO_LOG_HOST`, `ZCRYPTO_LOG_SERVICE`; any one unset or empty exits with an error naming it. |
| `-h`, `--help` | Show help and exit. |

Running `zcrypto` with no options (or with `-h` / `--help`) prints the help.

Log shipping is additive — it never replaces the stdout/file handler — and never blocks the app: records are buffered in a bounded ring and shipped from a background thread, dropping the oldest lines rather than buffering unboundedly when Loki is unreachable.

Setting the `ZCRYPTO_METRICS_PORT` env var starts a Prometheus `/metrics` HTTP exporter on that port for `capture`, `engine run`, and `liquidations-poll` (process self-metrics plus each daemon's own application series). It is opt-in: unset means no exporter at all, and a non-integer value logs an error and runs without one — a metrics misconfiguration never stops a daemon.

### `zcrypto capture`<a name="zcrypto-capture"></a>

24/7 daemon that streams Kraken's **public** WS v2 feed (no API keys) — order book (depth 100) + trades — for the universe pairs, and writes hourly zstd-compressed Parquet segments (with a `.sha256` manifest per segment) for later backfill/analysis.

```bash
zcrypto capture [OPTIONS]
```

| Option | Description |
| -- | -- |
| `--pairs <PAIR>` | Pair to capture, e.g. `--pairs BTC/EUR`; repeat for multiple. Defaults to the `/EUR` symbols of the newest `data/universe-<stamp>/point-in-time-universe.json`, and refuses rather than capture a set nobody chose. |
| `--depth <INT>` | Order book depth: one of `10`, `25`, `100`, `500`, `1000` (default `100`). |
| `--data-dir <PATH>` | Segment output base directory. Defaults to `$ZCRYPTO_CAPTURE_DATA_DIR` if set, else `/var/lib/zcrypto-capture/segments`. |
| `--duration <SECS>` | Run for this many seconds then stop cleanly (for smoke-testing); omit to run until interrupted. |

Segments land at `<data-dir>/<pair>/{book,trades}/<YYYY>/<MM>/<DD>/<HH>.parquet`. Set `HEALTHCHECK_URL` to enable the dead-man's-switch liveness ping; it's optional and skipped when unset.

### `zcrypto liquidations`<a name="zcrypto-liquidations"></a>

**Shelved in place**: a daemon that streams Binance USD-M futures **liquidation** (`forceOrder`) events from the keyless combined stream `wss://fstream.binance.com/stream?streams=!forceOrder@arr` (no API keys) and writes hourly zstd-compressed Parquet segments (with a `.sha256` manifest per segment), one per symbol, reusing the capture `SegmentWriter`. It is **not deployed**: Binance geo-fences its futures WS from our network egresses, so the deployed feed is `liquidations-poll` below; the code stays tested and portable in case a served egress ever materializes.

```bash
zcrypto liquidations [OPTIONS]
```

| Option | Description |
| -- | -- |
| `--data-dir <PATH>` | Segment output base directory. Defaults to `$ZCRYPTO_LIQUIDATIONS_DATA_DIR` if set, else `/var/lib/zcrypto-ops/liquidations`. |
| `--duration <SECS>` | Run for this many seconds then stop cleanly (for smoke-testing); omit to run until interrupted. |

Segments land at `<data-dir>/<SYMBOL>/liquidations/<YYYY>/<MM>/<DD>/<HH>.parquet` (`<SYMBOL>` is the Binance ticker, e.g. `BTCUSDT`), with columns `ts, symbol, side, price, orig_qty, avg_price, order_status, event_id`. Redelivered events (Binance replays force-orders on reconnect) are de-duped on the synthesized `event_id`. Set `LIQUIDATIONS_HEALTHCHECK_URL` to enable the dead-man's-switch liveness ping; it's optional and skipped when unset.

### `zcrypto liquidations-poll`<a name="zcrypto-liquidations-poll"></a>

The deployed fallback for `zcrypto liquidations` above: Binance geo-fences its futures WS from every egress we own, so this polls Coinalyze's REST `/v1/liquidation-history` endpoint every `$COINALYZE_POLL_SECONDS` (default 300s) for the funding basket's 10 USDT perps (`<COIN>USDT_PERP.A`, one batched call per cycle) and writes closed 1-min liquidation buckets to hourly zstd-compressed Parquet segments (with a `.sha256` manifest per segment), one per coin, reusing the capture `SegmentWriter`. It shares the data dir with `zcrypto liquidations` (the single-instance lock keeps both from writing at once); liquidations are not backfillable, so the segment tree replicates to the NAS.

```bash
zcrypto liquidations-poll [OPTIONS]
```

| Option | Description |
| -- | -- |
| `--data-dir <PATH>` | Segment output base directory. Defaults to `$ZCRYPTO_LIQUIDATIONS_DATA_DIR` if set, else `/var/lib/zcrypto-ops/liquidations`. |
| `--duration <SECS>` | Run for this many seconds then stop cleanly (for smoke-testing; runs at least one poll cycle even with `0`); omit to run until interrupted. |

Requires `$COINALYZE_API_KEY` (exits with an error if unset). Segments land at `<data-dir>/<COIN>/liquidations-1m/<YYYY>/<MM>/<DD>/<HH>.parquet`, with columns `ts, symbol, long_usd, short_usd, event_id`. Only buckets Coinalyze has proven closed (`bucket_end <= now - 120s`) are ingested; each cycle re-polls the last 24h and relies on the synthesized `event_id` (`<symbol>-<bucket_start>`) for de-dup, since Coinalyze's own history only stretches back ~25-33h. Set `LIQUIDATIONS_HEALTHCHECK_URL` to enable the dead-man's-switch liveness ping (sent only after a fully successful cycle); it's optional and skipped when unset.

### `zcrypto liquidations-backfill`<a name="zcrypto-liquidations-backfill"></a>

A one-shot fetch of Coinalyze's **daily** liquidation history for the same 10 USDT perps, from 2018-01-01 to the last day proven closed (`day_end <= now - 120s`), in one batched call. Coinalyze returns about 1,500 points at every interval, so the first day is whatever its window holds on the fetch day. Nothing is written unless every coin is present once, each with day stamps on 00:00Z, strictly increasing, and both legs finite and non-negative.

```bash
zcrypto liquidations-backfill --out <PATH>
```

| Option | Description |
| -- | -- |
| `--out <PATH>` | The new set's directory; refused if it exists. |

Requires `$COINALYZE_API_KEY` (exits with an error if unset). Writes `<out>/<COIN>/daily.parquet` with columns `ts` (the day's 00:00Z), `long_usd` and `short_usd`, and prints each coin's day count.

### `zcrypto engine`<a name="zcrypto-engine"></a>

The shadow trading engine: a live price store seeded from the canonical dataset and kept warm by Kraken REST gap-fills, a Nautilus node that runs one shadow cycle per 4h UTC boundary (00/04/08/12/16/20), a per-day journal of cycle evidence (records, failed-cycle sidecars, input snapshots, `orders.jsonl`), and replay/report verification against the ratified concordance gate. Settings come from the [`[zcrypto.engine]`](#zcryptoengine-shadow-engine-settings) table.

```bash
zcrypto engine <subcommand> [OPTIONS]
```

| Subcommand | Description |
| -- | -- |
| `seed [--accept-holes]` | Seed/refresh the live price store (`store_dir`): a REST gap-fill over every series, and for an absent store file a copy of the rolling canonical, `ohlc-rolling` under the configured data root, at its local head, derived to the store's grids; a copy across a day the set records as a hole is refused unless `--accept-holes`, which copies the series without that day and prints it, the REST gap-fill then filling the day when it lies inside the REST window and a day older than the window staying missing from the store; workstation-only, the engine image carrying no canonical dataset; idempotent, prints the per-pair × grid seam-QA summary. Also the repair for a poisoned store tail. |
| `run` | Run the shadow node in the foreground — one journaled cycle per 4h boundary. Fails fast (exit 1) when the store is missing any basket series, or when `ZCRYPTO_REQUIRE_CONFIG` is set and no `zcrypto.toml` exists; a start the node cannot complete aborts and exits non-zero rather than resting as a live-looking node, and the supervisor's restart is the recovery. Set `HEALTHCHECK_URL` to enable the per-cycle dead-man's-switch ping: a success record pings the URL, a failed-cycle sidecar `<url>/fail`, and a propagating exception pings nothing and alerts by silence. |
| `cycle [--at ISO_TS] [--replace]` | Run one cycle manually, defaulting to the most recent elapsed boundary; `--at` must be an aware ISO-8601 timestamp exactly on the 4h UTC grid. An already-journaled boundary is refused unless `--replace`, which first deletes its record/sidecar and its snapshots. Exits non-zero when the cycle fails. |
| `replay [--date YYYY-MM-DD] [--path fast\|verified] [--journal-dir <PATH>]` | Replay journaled success cycles through the builder and compare recomputed targets against the journaled ones. Hash mismatches and validation failures are classified per cycle rather than crashing the sweep, sidecars are listed as failed cycles, and either exits non-zero. `--journal-dir` reads a journal other than the configured one. |
| `report [--journal-dir <PATH>]` | Rebuild every journaled cycle outcome by replay-on-demand (fast path) and evaluate the ratified ≥ 14-clean-day gate: streak length, gate status, most recent failure. An absent boundary scores missing, never fabricated. `--journal-dir` reads a journal other than the configured one. |
| `gate-export --textfile <PATH> [--journal-dir <PATH>] [--healthcheck-url <URL>] [--lag-fail-seconds <SECS>] [--cache <PATH> --slice <0-23>]` | Evaluate the gate (the same replay-on-demand pass as `report`) and atomically write it as a Prometheus node-exporter textfile, then ping an independent dead-man's-switch healthcheck. Emits `zcrypto_gate_status` (1/0), `zcrypto_gate_streak_days`, `zcrypto_gate_journal_pull_lag_seconds` (omitted when the journal is empty), `zcrypto_gate_mismatch_total` (every not-clean cycle: replay mismatches + validation failures + failed-cycle sidecars), `zcrypto_gate_cache_replayed`, `zcrypto_gate_cache_hits` (per-run gauges, no `_total` suffix), `zcrypto_gate_cache_invalidated` (1/0), `zcrypto_gate_cache_oldest_verification_age_seconds` (omitted when the cache is inactive or empty), `zcrypto_gate_export_duration_seconds` (wall time to evaluate the journal; excludes writing the textfile and the healthcheck ping), and `zcrypto_gate_export_timestamp_seconds`. `--healthcheck-url` pings clean (GET the URL) iff the gate is healthy — a streak above zero, or no failure recorded yet — **and** the journal-pull lag is within `--lag-fail-seconds` (default `21600`, 6h); otherwise pings `<url>/fail`. `mismatch_total` is **not** an input: the ping is a liveness signal, so a gate with no evaluable complete day yet pings clean, and an empty journal (no lag to measure) pings `/fail`. Omit `--healthcheck-url` to skip the ping. `--cache <PATH>` — with `--slice <0-23>`, which it requires and which is refused without it — reuses a prior run's replay outcome for any cycle whose journaled evidence is unchanged, so only new cycles are replayed (byte-identical outcome either way — the cache metrics still emit, zeroed); each run still force-replays the ~1/24 slice `--slice` names — the caller's run counter modulo 24 — so the whole journal's parquet bytes are re-verified within 24 runs with the cache warm (up to 47 across a counter reset that keeps the cache), and `infra/runbooks/gate.md` carries what that costs and the cache deletion a repaired journal needs. Exits 0 even when the gate has a mismatch or is stale (those are findings, surfaced via the metrics/ping); non-zero only on an operational failure (unreadable journal, unwritable textfile). |
| `soak-check [--journal-dir <PATH>] [--store-dir <PATH>] [--canonical-dir <PATH>] [--registry <PATH>] [--fee-per-side <RATE>] [--band <FLOAT>] [--floor <N>] [--null windows\|block-bootstrap\|both] [--path fast\|verified] [--json <PATH>]` | Compare the realized shadow-engine journal against a backtest null rebuilt from the frozen canonical dataset and judged over that dataset's complete-basket era, from the first bar at which every basket leg carries a price: it judges the structural metrics gross/net/active_frac/turnover/hhi/governor_engagement/cap_breach — the last two recovered by a one-time internals rebuild off the newest journaled cycle's snapshots — the governor-bias (governed-vs-live) gap, and non-gating P&L. `--canonical-dir` defaults to `data/ohlc-full`; when it is absent, or the null cannot be built over it, or the scored window — the newest boundary-contiguous run of journaled cycles long enough to score `--floor` (default `30`) bars, the longest run when none is — is shorter than `--floor`, or the null retains too few bars for any gating metric to discriminate, or a self-test fails, or the internals rebuild succeeded but its identity/cap-consistency proof failed, the report prints "NO VERDICT" and suppresses the per-metric table rather than a false conclusion — a self-test that ran and failed also exits non-zero, a short or void window still exits 0. An internals rebuild that could not run at all (missing/corrupt snapshots, a builder error) instead degrades governor_engagement/cap_breach to "n/a" without voiding the run. `window_bound`, in the realized-series block and in the JSON provenance, states **what bounded the scored window**: `journal` (it ran to the end of the journal's contiguous cycle segment — the benign case, since the last cycle never scores), `store` (the price store's last usable bar predates the journal and truncated the window), or `clock` (the trailing cycles' successors have not happened yet). A store-bound run still scores what it can, but prints a warning above the verdict table naming the store's last usable bar, the journal's last cycle and how many cycles the gap cost — its numbers read a stale window, so point `--store-dir` at a store that covers the journal to widen it. `--null` (default `both`) picks which backtest null construction(s) judge each metric: `windows` (the overlapping-window reference), `block-bootstrap` (an independently resampled reference), or `both`, which judges under each and reconciles — agreement keeps the shared label, a mild disagreement takes the milder one, and an outright `consistent`-vs-`inconsistent` split degrades to `indeterminate (instrument-fragile)`; the `verdict`/`primary`/`secondary` columns carry the reconciled label and each null's own raw one. `--path` (default `fast`) selects the builder for the null rebuild and the identity self-check: `fast`, or the much slower `verified` oracle rebuild for re-reading a suspicious result without editing code. `--registry` is the trial-registry JSON-lines file the instrument self-test reproduces the ratified record against. A `NULL REFERENCE SPAN` block states that span and the no-book bar counts for the null and the realized window; `--json` writes the full payload atomically, carrying the null's half of that block as `null_reference` and the realized counts at the top level, so two runs judged against different references are not silently compared. Read-only decision-support — never a validation exercise, never the concordance gate — and it consumes no holdout budget. |
| `decompose [--journal-dir <PATH>] [--since YYYY-MM-DD] [--until YYYY-MM-DD] [--json]` | Attribute each journaled cycle's gross across the pipeline stages — per-sleeve gross → combined → capped → governed final, plus the ratio between each consecutive pair, so a shrinking book has a named cause rather than an observed drop. Every intermediate stage is recomputed from public builder parts and then proven twice per cycle: against the in-process build (`multiplier × capped == final_targets`, exactly) and against the journaled `final_targets`, so a builder change or a rebuild that diverges from what the engine actually traded surfaces as a named failure. Each summary ratio is the median of the per-cycle ratios, never a ratio of medians. `--since`/`--until` bound the UTC day window (both inclusive). A cycle record that cannot be parsed aborts the run; one that parses but fails to replay is named, counted in the output and exits non-zero — a silently dropped cycle would bias every aggregate. `--json` emits the full payload on stdout instead of the table, with non-finite values (a flat cycle's 0/0 cancellation ratio) as `null`. Read-only. |
| `accum-replay [--journal-dir <PATH>] [--since YYYY-MM-DD] [--until YYYY-MM-DD] [--minimums <PATH>] [--nav <EUR>]… [--floor-shorts] [--json]` | Measure the position drift the venue's order minimums impose at each portfolio size: replays an accumulate-until-placeable policy over the journaled targets, carrying held state in base units priced at each cycle's journaled close, and placing only when the delta clears both `ordermin` (a quantity) and `costmin` (euros) — independent gates, never a max over mixed units. Drift is measured after the placement decision, in bps of NAV: per-cycle median and p95 over the whole window, plus a per-ISO-week mean carrying each week's cycle count and a partial-week flag. There is deliberately no weekly p95, and NAV is held constant across the window, so the number stays a pure placement floor rather than folding in P&L. `--nav` is repeatable and defaults to 500/1,000/2,500/5,000/10,000 EUR. `--minimums` defaults to the newest `kraken-refdata-*.json` under `<data_dir>/snapshots`; that snapshot's `fetched_at` stamp is printed beside the drift table — these floors move, so a band quoted from an older table is stale. **`--floor-shorts` reads every negative target as 0 before measuring** — the long-only book the engine realizes from rung 3 on — and the report's first line, the payload's `header`, says `targets floored at 0 for every shorting leg`; the p95 it quotes at a size is the band's edge for that book. Unparseable and unreplayable records behave exactly as in `decompose`. `--json` emits the payload with non-finite values as `null` and the per-NAV table keyed by each NAV's string form (every row also carries its numeric `nav`). Read-only. |
| `tracking-report [--journal-dir <PATH>] [--since YYYY-MM-DD] [--until YYYY-MM-DD] [--nav <EUR>] [--gate-from YYYY-Www] [--minimums <PATH>] [--simulated-fills] [--ledger-export <PATH>] [--opening-holdings <PATH>] [--min-placing-boundaries <N>] [--json]` | Compare each ISO week's **realized** drift — the position the journaled fills actually built — against the venue-minimum drift floor `accum-replay` measures over the same cycles, and reprice the traded cost from the same fills. Per ISO week: the floor's p95 and the realized mean over that week's cycles with an active sleeve, and whether the realized mean sits within the floor; a cycle at which no sleeve holds a position is **flat**, left out of both and counted in the week's `flat` column. A week is **decided** only when it is complete, sits on or after the gate boundary, does not straddle the first fill, holds a cycle with an active sleeve, and — **`--min-placing-boundaries N`, default 3** — holds at least N boundaries at which the cycle's own plan put an order on Kraken's book, an order the venue acknowledged or filled, a drill's, a probe's or another plan's not counted, counted per boundary from the execution records and printed in the week's `placing` column, and no boundary whose execution record journals the engine disarmed, its kill latched or its day hold set, a start's later re-stamp not read, a week holding one reading `paused at <n> of its boundaries` in its note (`0` decides a week on its drift alone, and the report says so; `--simulated-fills` reads no plan and applies none); the reason a week is not decided is named in its own column, and the overall verdict stays `insufficient-data` until at least 3 weeks are decided. **`--gate-from YYYY-Www` names the first ISO week that counts** — absent it, **no** week is decided whatever the numbers say, because a week nobody has declared in-scope must not be able to produce a pass; the report says so and names the flag, and every week's row prints either way. `--nav` is **single-valued** (unlike `accum-replay`'s repeatable sweep) and defaults to the configured `engine.shadow_nav_eur`, the size the engine trips at where the config is the engine host's; the compared NAV is printed on the `Verdict:` line. A `--nav` other than the one NAV the window's cycle records journal is refused, naming the NAV to pass, and a window across two journaled NAVs is read at the one passed. The cost block reports the notional-weighted maker/taker split of the **priceable** book (a fill the venue gave no liquidity side for is counted but has no side to split), the realized fee per side against the currently assumed one, and the per-fill min/median/max spread rather than a standard deviation. `--minimums` behaves exactly as in `accum-replay`, and its `fetched_at` stamp is printed above the table. `--simulated-fills` replaces the journaled fills with the drift floor's own modelled placements at each journaled close, so the comparison can be exercised before a single real fill exists; the report is labelled, and its fees come from the assumed maker rate, so that run's cost blend recalibrates nothing. **`--ledger-export <PATH>` reconciles the window against a Kraken ledger export** (History → Export → Ledgers), the hand-made artifact carrying the one cost no fill can: the venue charges a margin position's **rollover** against the POSITION. The reader is header-driven and **refuses an export whose header lacks a column it needs, naming the column**. A `trade` or `margin` row whose venue trade id matches no journaled fill **fails the reconciliation, not the run**: every unmatched id is named, the drift half still prints, and the exit code is non-zero. **An export with no `trade` or `margin` row reports `insufficient-data`, never `ok`** — nothing was compared, and a clean bill there would read exactly like an export whose every trade and margin row matched. **A failed reconciliation also withdraws `cost.proposed_fee_per_side`** — it reads `null` and `cost.basis` names the unmatched count, so a `--json` consumer cannot read a rate off a book the ledger could not reconcile; the measured blend stays. Rollover rows are summed as a euro cost only when the row's asset is a euro (both venue spellings) or EURC, which the venue charges a fee in after converting euro to it at par. `trade` and `margin` rows are matched by their trade id — a margin open or close writes a `margin` row under the fill's own trade id and no `trade` row beside it — and a matched row's `fee`, in euro or in EURC at par, joins the `fees on the matched rows` figure, the venue's own total over the journaled fills the export's rows matched — the window's total only when the export's `time` span covers the window, which the reader does not check — while a `margin` row's `amount`, the position's realized PnL, is summed nowhere. `settled`, `collateralconversion` and `staking` rows, and `earn` rows of subtype `reward`, have no fill behind them and are counted by type beside deposits, and so are the `spend` and `receive` rows of the venue's small-balance conversion, counted as `dustsweeping`; a row type the reader has not met, or an `earn` row of another subtype, is **counted by type and printed**, and the block reports how many rows were read at all. The `rollover fees` and matched-fee figures print at four decimals, the export's own precision for a euro fee. Combined with `--simulated-fills` the block is a guaranteed failure (a modelled fill carries no venue trade id) and says so; absent the flag the report omits it. **`--opening-holdings <PATH>` reads the series from its birth**: the record `opening-holdings` writes, whose balances the position starts from at the birth; the cycles and fills before the birth belong to an earlier series and are left out of every block — the weekly table, the whole-window floor line, the realized cost and the ledger reconciliation, which matches the export's rows from the birth against the series' fills alone; a cycle or execution record filed before the birth is never opened, so one that will not read there stops nothing — the report names the birth (`opening_birth` in `--json`), and a `--since` day after the birth is refused, since the window would miss the series' head. A record that will not read aborts, naming its path and the field it refuses. Unparseable and unreplayable records behave exactly as in `decompose`; an execution record that cannot be read aborts, because its fills move the position every later cycle is measured against. `--json` emits the payload with non-finite values as `null`. Read-only. |
| `opening-holdings --balance <PATH> --cycle <PATH> --birth <ISO_TS> --out <PATH>` | Record a tracking series' opening holdings on the workstation, the record the engine's tracking trip reads as `exec/opening-holdings.json` beside `exec/first-fill`: one row per basket coin — its spot balance in Kraken's extended balance export, under the export's code for that coin, that code, and the coin's close from the cycle record — stamped with the series' birth. It prints each coin's balance, codes and EUR at that close, and their sum. `--birth` must be the first 4-hourly boundary after the export's file time: one at or before the export can count again a fill the export already holds, and a later one can leave a fill filed between the two in neither. It refuses the export as `draft-plan`'s balance check refuses it, over all ten basket coins — among the refusals, rows that are not a non-empty object of entries carrying a finite non-negative `balance`, no EUR row, a coin listed under two spot codes, an order resting on a basket coin or on EUR (a non-zero `hold_trade`), a basket coin under an earn or staking code with a non-zero balance (move it to spot and export again) — and a basket coin the cycle record carries no close for. The record is checked as `tracking-report --opening-holdings` reads it, then written through a temporary sibling renamed over `--out`. Exits non-zero on any refusal, writing nothing; places nothing. |
| `exec-status [--state-dir <PATH>]` | Report whether the engine may submit orders right now, and every input that decided it: the arming keys (config flag + arm file), the kill switch, the restart hold, and the last venue reading — each printed separately, because the published `zcrypto_exec_gate_level`/`zcrypto_exec_armed` gauges carry only a number and conflate the two arming keys. Prints `level=<none\|reduce_only\|full>`, `reasons=<comma-separated, or "-">`, then every gate input on its own line. `--state-dir` reads the control files from a directory other than the configured `journal_dir`'s parent. Read-only. |
| `flatten --state-dir <PATH> [--execute]` | Close every open position and sell every non-EUR balance at **market**, account-wide — the emergency halt, run on the engine host through `sudo zcrypto-flatten` and never by hand. Without `--execute` it reads the account, prints every resting order with its pair, side, volume and venue txid, every leg with its side, quantity, pair and estimate at the taker rate, lists every balance below the venue minimum and every balance no EUR or BTC pair can carry, and **sends nothing**. With `--execute` it refuses unless the engine's kill file is already present, refuses without a controlling terminal, prints the same plan, and reads a typed `FLATTEN` from the terminal (never from stdin; there is deliberately no flag that skips it) before it cancels every resting order account-wide, closes each margin position with a reduce-only market order sized from a fresh post-cancel read, and sells each non-EUR balance at market in two passes so a BTC-quoted leg's proceeds are sold too. Dust — a balance below the venue's quantity or notional minimum — is listed and not sent, and does not make the account not-flat; a margin remainder is never dust and is sent regardless. A spot sale goes out one eight-decimal unit short of the balance (one lot step on a pair whose lot is coarser) whenever that still clears the venue minimums: the adapter rounds balances to eight decimals, and one it rounded up would otherwise be refused on every run. Every request and every venue answer is written to `<state-dir>/exec/flatten-<timestamp>.json`. Exit **0** the final read shows no resting order, no open position and nothing sellable left, though an open-order or balance row the adapter could not parse drops out of its read without failing it, so confirm on Kraken's own pages — the account-wide order and position reads resolve both of Kraken's spellings of a pair (the per-pair position reads that follow a failed one cover the basket only and match the AssetPairs key only), and an order or position a read cannot resolve never reads as flat: before the cancel the plan names the failed read and the cancel still goes out, and the run ends at 2; **1** refused with nothing sent, the reason printed; **2** something is still open, or the cancel failed, or a read after the cancel failed; **3** the venue could not be reached or read before anything was sent. Re-runnable: a second run finds less to do and does it. |
| `draft-plan --cycle <PATH> --venue <PATH> --balances <PATH> --positions <PATH> [--out <PATH>] [--decisions <PATH>] [--exit] [--discard <PLAN_ID>]` | Draft the next rung-2 probe plan on the workstation: each of the nine EUR legs' target (EUR 720 per unit of the boundary record's final target, a negative one read as 0) minus what Kraken's extended balance export says is held, priced at the public ticker's mid. A buy needs its delta to reach 1.05 × ordermin × price and EUR 0.50 and is then floored to the cent, a sell needs ordermin, a sell that would leave less than ordermin sells the whole leg, buys beyond free EUR − 5 are trimmed from the smallest; everything under a floor carries. A leg one of today's plans already carried is carried, never drafted again the same day — the helper cannot see whether that plan filled; `--discard <PLAN_ID>` records one of today's plans as never placed (refused at `--check`, or expired unplaced), so its legs may be drafted again. `--exit` sets every leg's target to 0: each held leg is sold whole, a leg under its ordermin stays as dust, and nothing is bought. Sells first, at most 3 intents and EUR 95 per plan, one plan per run, `plan_id` `r2-<YYYYMMDD>-<n>`. A plan's last drop is 15 minutes per intent before the window's 15:00Z end (19:00Z after the 16Z record); a run too late for a plan of its full size drafts the intents that still fit and queues the rest. Refuses a draft dated outside the box (Mon 2026-10-05 to Sun 2026-11-01), a draft without `--exit` on the box's last two days and one with it on an earlier day, a record older than the latest boundary, a draft past a one-intent plan's last drop, a balance or positions export over 30 minutes old or dated after now, an open margin position in Kraken's positions export, a published Kraken WebSocket/REST maintenance overlapping the drop window, a resting order in the balance export, a leg's coin held outside the spot wallet, and a single leg over EUR 95, which no plan can carry. A sell over the venue record's balance (0 < b < qty, which the engine refuses) is drafted at b floored to the lot step, and carries whole when that is under ordermin. Writes the plan, never over an existing file, then appends one row per leg to the decision log (`<data_dir>/rung2/decisions.jsonl` by default), where `placed` means drafted into this run's plan; places nothing. |
| `probe-plan <PATH> --check` | Validate an operator-authored probe plan offline before it is placed: plan shape, expiry, duplicate plan ids against the execution ledger, the plan-level notional cap and margin floor, each intent's floors against the newest journaled venue snapshot, and the current gate verdict. Advisory only — the engine re-validates every plan live before any order. A plan is placed by staging it under another name in the engine state directory and **renaming** it onto `exec/probe-plan.json`, never by writing that path in place: the executor reads it every five seconds, so a half-written file is refused and deleted. Only the account owner places a plan, following the `engine-probe-window` procedure in `infra/runbooks/engine-procedures.md`. Exits non-zero on any refusal. Read-only. |
| `preflight --state-dir <PATH>` | Check offline that this image can run the engine against `--state-dir`: `zcrypto.toml` exists in the working directory, loads, and places `store_dir` and `journal_dir`, as absolute paths, under `--state-dir`; the installed nautilus-trader version is listed in `cli/engine/order-semantics-verified.json`; every basket series' store file exists; and the newest cycle record under `journal_dir` loads and validates. Prints one JSON line — `config` (`ok` or the refusal), `verified`, `stores_missing` (the absent series), `journal` (`ok`, `none` when no cycle record exists under `journal_dir`, or the refusal), `version`, `nautilus`, `ok` — with `stores_missing` and `journal` null when the configuration is refused. Exits 0 when every check passes, 1 when any fails. Read-only. The engine role runs it from the candidate image on the engine host, offline and with the state directory mounted read-only, on every engine converge before it re-pins the engine. |

**Shadow soak service (systemd user unit)**

`infra/systemd/zcrypto-engine-shadow.service` is a systemd **user**-unit template that keeps `zcrypto engine run` alive on a workstation (`Restart=on-failure`, `RestartSec=30`, `WantedBy=default.target`). Its `<repo>`/`<uv>` placeholders are filled into a copy at install time — the tracked file is never edited; its render is a test — from the checkout root:

```bash
loginctl enable-linger $USER            # prerequisite: without lingering the user service dies on logout
loginctl show-user $USER -p Linger      # verify: prints Linger=yes
mkdir -p ~/.config/systemd/user
sed "s|<repo>|$PWD|; s|<uv>|$(command -v uv)|" infra/systemd/zcrypto-engine-shadow.service > ~/.config/systemd/user/zcrypto-engine-shadow.service
systemctl --user daemon-reload
systemctl --user enable --now zcrypto-engine-shadow.service
systemctl --user status zcrypto-engine-shadow.service    # confirm: active (running)
```

**Nightly data-gated tests (systemd user unit)**

`infra/systemd/zcrypto-data-gated-tests.service` and `.timer` are a systemd **user**-unit pair that runs the whole test suite nightly (02:30 UTC, `Persistent=true`) through `infra/scripts/data-gated-run.py`, in a detached worktree at the HEAD of the checkout whose `data/` holds the datasets, those linked in — the tests CI skips for want of local data, and the `retired` cases CI deselects (closed research trials' subjects, `tests/retired_subjects.py`), run for real — so a pull or merge into the checkout while the suite runs moves nothing under it. The result is written into the checkout's `.local/data-gated-runs/<UTC stamp>.json` and `latest.json`. This run is the project's one coverage report, the badge above; its upload reads the token from `~/.config/zcrypto/coveralls.env`, which a converge of `zcrypto-ops` with `--tags ops` writes from the vault's `coveralls_repo_token` into the home of the `ops` role's `ops_research_user`, the user these units must be installed under, and never moves the verdict: a token file the runner refuses records a `skipped` upload naming why, never the token. The daily operations pass reads `latest.json` and reports a missing, stale (older than 26 h) or failed result. Enable lingering, then, from the main checkout's root, render a copy of the service with its `<repo>`/`<uv>`/`<path>` placeholders filled into `~/.config/systemd/user/` — the tracked template keeps them, so the units test reads it as committed — and copy the timer, which has none:

```bash
loginctl enable-linger $USER            # prerequisite: without lingering the timer dies at logout
loginctl show-user $USER -p Linger      # verify: prints Linger=yes
mkdir -p ~/.config/systemd/user
sed "s|<repo>|$PWD|; s|<uv>|$(command -v uv)|; s|<path>|$PATH|" infra/systemd/zcrypto-data-gated-tests.service > ~/.config/systemd/user/zcrypto-data-gated-tests.service
cp infra/systemd/zcrypto-data-gated-tests.timer ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user show -p Environment zcrypto-data-gated-tests.service   # read it back: a PATH carrying & or | renders wrong through sed; confirm it is yours and node is on it
systemctl --user enable --now zcrypto-data-gated-tests.timer
systemctl --user list-timers zcrypto-data-gated-tests.timer   # confirm the next fire
systemctl --user start --no-block zcrypto-data-gated-tests.service   # a first run by hand, so tomorrow's read has a file; returns at once
journalctl --user -u zcrypto-data-gated-tests.service -f      # follow it; the last line names the files written
```

**Forward recorder (systemd user units)**

Two systemd **user**-unit pairs record the forward set `kraken-futures-forward` on the workstation. `infra/systemd/zcrypto-forward-record.service` and `.timer` run `zcrypto derivatives forward-record` hourly at minute 27 and then `zcrypto data push --set kraken-futures-forward`; `infra/systemd/zcrypto-forward-record-daily.service` and `.timer` run `zcrypto derivatives forward-record --daily` at 00:40 and 12:40 UTC, with no push of their own: the next hourly run's push sends the daily part's files. A push refused because an authored set is held ends the hourly unit failed with its tick published, and the next tick's push sends what waited. With lingering on as above, from the main checkout's root, render a copy of each service with its `<repo>`/`<uv>`/`<path>` placeholders filled into `~/.config/systemd/user/` and copy the two timers, which have none; each `systemctl --user` line carries `XDG_RUNTIME_DIR`, without which a shell that is no login session cannot reach the user manager:

```bash
mkdir -p ~/.config/systemd/user
sed "s|<repo>|$PWD|; s|<uv>|$(command -v uv)|; s|<path>|$PATH|" infra/systemd/zcrypto-forward-record.service > ~/.config/systemd/user/zcrypto-forward-record.service
sed "s|<repo>|$PWD|; s|<uv>|$(command -v uv)|; s|<path>|$PATH|" infra/systemd/zcrypto-forward-record-daily.service > ~/.config/systemd/user/zcrypto-forward-record-daily.service
cp infra/systemd/zcrypto-forward-record.timer ~/.config/systemd/user/
cp infra/systemd/zcrypto-forward-record-daily.timer ~/.config/systemd/user/
XDG_RUNTIME_DIR=/run/user/$(id -u) systemctl --user daemon-reload
XDG_RUNTIME_DIR=/run/user/$(id -u) systemctl --user show -p Environment zcrypto-forward-record.service zcrypto-forward-record-daily.service   # read it back: a PATH carrying & or | renders wrong through sed
XDG_RUNTIME_DIR=/run/user/$(id -u) systemctl --user enable --now zcrypto-forward-record.timer zcrypto-forward-record-daily.timer
XDG_RUNTIME_DIR=/run/user/$(id -u) systemctl --user list-timers zcrypto-forward-record.timer zcrypto-forward-record-daily.timer   # confirm the next fires
```

**VPS journal pull and daily gate ops — retired (moved to the NAS)**

**Retired.** The daily gate ops (journal pull → verified replay → report) ran on the workstation as a systemd `--user` timer; it lagged whenever the workstation was offline. It is superseded by the always-on NAS gate-verify tier — the `archive-pull` container pulls the journal and runs `zcrypto engine gate-export` (fast-path gate scoring, emitted to Grafana + a dead-man ping) on every cycle (spec `docs/specs/00049-role-b-nas-gate-verify-design.md`, `infra/nas/`). The `infra/systemd/zcrypto-engine-gateops.{service,timer}` templates are removed.

On a workstation that still has the old timer installed, disable it:

```bash
systemctl --user disable --now zcrypto-engine-gateops.timer
rm -f ~/.config/systemd/user/zcrypto-engine-gateops.service ~/.config/systemd/user/zcrypto-engine-gateops.timer ~/.ssh/zcrypto-sync_ed25519
systemctl --user daemon-reload
```

### `zcrypto archive`<a name="zcrypto-archive"></a>

The always-on NAS pull/archive tier: pull a source tree via rsync-over-ssh, then hash-verify every segment against its `.sha256` manifest sidecar.

```bash
zcrypto archive pull <source> <dest>
```

| Argument / Option | Description |
| -- | -- |
| `source` | rsync source spec, e.g. `deploy@host:/var/lib/zcrypto-capture/segments/`. |
| `dest` | Local destination directory to rsync into and verify. |
| `--hash-scope` | `full` (default): re-hash every segment under `dest`. `incremental`: hash only the segments rsync transferred this run plus the rotating 1/24 slice named by `--slice`, so every segment is still re-hashed every 24 cycles. |
| `--slice` | The rotation index for `--hash-scope incremental`, `0`–`23`: the caller's cycle counter modulo 24. Required with `incremental`. |
| `--textfile` | Write this run's verify cost as Prometheus textfile-collector gauges here. Needs `--channel`. |
| `--channel` | The `channel` label on the `--textfile` gauges, e.g. `capture`. |
| `--verify` / `--no-verify` | Hash-verify pulled segments against their `.sha256` sidecars (default `--verify`). `--no-verify` is for archive-only sources with no sidecars, e.g. the engine journal. |

`pull` exits **2** on an rsync transport failure (a partial pull is never verified as authoritative — this also covers a missing `ARCHIVE_SSH_KEY`) or a bad option combination (`--textfile` without `--channel`, or `--hash-scope incremental` without `--slice`), **1** if any pulled segment fails its manifest hash check, else **0**. The rsync-over-ssh transport reads `ARCHIVE_SSH_KEY` (the private key path, required), `ARCHIVE_SSH_PORT` (default `10022`), and `ARCHIVE_SSH_KNOWN_HOSTS` (a `UserKnownHostsFile` path). Host-key checking is strict (`StrictHostKeyChecking=yes`), so `ARCHIVE_SSH_KNOWN_HOSTS` must be pre-seeded with the remote host key — an unknown or changed key fails the pull closed rather than trusting it.

With `--textfile`, `pull` publishes this run's verify cost as three gauges labelled `{channel="<name>"}` — `zcrypto_archive_pull_verify_seconds`, `zcrypto_archive_pull_files_hashed`, and `zcrypto_archive_pull_files_walked` — written atomically (tmp + rename) before the exit-1 path, so a hash failure still publishes its cost. Omitting both options publishes nothing.

`reconcile` reads the two raw capture mirrors and mints healed hours into a separate overlay root, leaving both mirrors immutable and canonical-by-default.

```bash
zcrypto archive reconcile <primary_root> <secondary_root> <reconciled_root>
```

| Argument / Option | Description |
| -- | -- |
| `primary_root` | The primary mirror (raw, canonical-by-default). |
| `secondary_root` | The secondary mirror (raw). |
| `reconciled_root` | The overlay: only healed hours are minted here. |
| `--window-hours` | Trailing settled hours to re-scan each cycle (default `48`). |
| `--min-gap-seconds` | Primary book silence longer than this, with the secondary alive inside it, is a gap (default `30`). |
| `--textfile` | Prometheus textfile to publish (`reconcile.prom`). Omit to export nothing. |
| `--mint` / `--detect-only` | **Default `--detect-only`**: ledger what *would* be spliced and mint nothing. |

**`--detect-only` is the safe default; the deployed reconciler runs `--mint`.** Detect-only remains the default for ad-hoc runs: it ledgers every `would_mint` and writes no parquet. The `--min-gap-seconds` default is validated cross-host against the worst observed coalescing artifact and the smallest real outage on record — `zcrypto archive reconcile --help` carries both ratios.

An hour is considered once `now ≥ H + 2h` (its book finals plus one pull cycle have both had time to land), and a hour still missing from the primary past `H + 6h` is minted from the complete secondary alone. A fleet-dark hour in which a pair's trades final is absent from both mirrors, or does not read, waits for it until `H + 6h` before its `both_streams_silent` record is decided — a quiet pair's trades final closes only at its next print — and the hour's book heal waits with it. Before `H + 6h`, an hour any of whose book segments fails to read on a cycle mints no book heal for any of its pairs on that cycle, fleet-dark or not. Healing is **whole-window** for books (a secondary block is spliced in, never row-interleaved — L2 rows carry absolute quantities) and **row-level** for trades (`trade_id` is globally unique across hosts). Every decision is appended to `<reconciled_root>/reconcile-ledger.jsonl` (states `minted`, `would_mint`, `trade_deficit`, `both_streams_silent`, `total_loss`, `unwitnessed`, `failed`) — `unwitnessed` is primary silence no secondary *update* covers, so it cannot be healed; it is recorded for visibility and deliberately feeds no counter, since the fleet-wide record already books those seconds whenever the fleet was dark, and each minted final gets a `.sha256` sidecar plus an `<HH>.provenance.json`, so the overlay verifies with the same `verify_tree` as a raw mirror.

Two **correlated-loss** detectors run regardless of the flag and never mint: `both_streams_silent` (every pair silent on *both* hosts in the *same* window) and `total_loss` (an hour absent from both mirrors while real data brackets it on either side). When both streams are dark there is no witness to heal with, so the silence is ledgered, booked into `zcrypto_reconcile_residual_gap_seconds_total` as permanent loss, and paged — unless the two mirrors prove a `both_streams_silent` hour a venue halt that lost nothing: every book stream came back on both hosts without a reconnect, on at least one with no resync snapshot after the silence, no pair traded across it, and no pair printed for at least four minutes around it. That hour books to `zcrypto_reconcile_venue_halt_seconds_total` instead and pages nothing.

**The counters describe the minted output, not the window that admitted it.** A gap is admitted on a single secondary `update` row anywhere inside it — which admits a window without filling one — so `zcrypto_reconcile_healed_gap_seconds_total` is re-measured against the hour actually minted, and whatever the splice left unfilled joins `zcrypto_reconcile_residual_gap_seconds_total`, minus any second a `both_streams_silent` record already booked for the same stream (every second of loss is attributed exactly once). The ledger record keeps the admitting window as `claimed_seconds`, and that — not the measured heal — is what `zcrypto_reconcile_healable_gap_seconds_total`, the degrading-primary rate, stays denominated in.

`reconcile` exits **2** when a mirror is unreadable (transport), **1** on an integrity failure (an unreadable segment, a non-monotonic stream, a corrupt ledger — no textfile is published, so `last_success_timestamp` goes stale and pages), else **0**. Residual gaps are a *finding*, not a failure: they exit 0 and page through the metric.

`verify-replay` continuity-replays every canonical book hour — reconciled-first, primary otherwise — through the capture `OrderBook` and reports four per-hour checks: **anchored** (**chain-anchored**: the hour opens with a `type=snapshot` message, OR its exact predecessor hour for the same pair was present in the replayed set and was itself anchored and error-free; Kraken snapshots arrive on subscribe, not once per capture hour, so most real hours open with plain updates and rely on this chain), **ts-ordered** (rows non-decreasing in `ts`), **checksum-present** (every message carries its capture-time `checksum` attestation), and **replay-ok** (the rows regroup into WS-shaped messages and ingest without a structural throw). It never re-derives the CRC: the archive stores `price`/`qty` as Float64, so Kraken's checksum is not byte-exactly reproducible — the stored column is trusted as capture-time ground truth.

```bash
zcrypto archive verify-replay <primary_root> [reconciled_root]
```

| Argument / Option | Description |
| -- | -- |
| `primary_root` | The primary mirror (raw, canonical-by-default). |
| `reconciled_root` | Optional healed overlay; its hours replay reconciled-first. Omit to replay the primary alone. |
| `--pair` | Only this pair (e.g. `BTC/EUR`). Defaults to every pair. |
| `--since` | Only hours at/after this UTC date (`YYYY-MM-DD`). |
| `--depth` | Book depth the archive was captured at (default `100`, capture's default); the replayed book prunes to it. |
| `--state-dir` | Cache verified hours here and replay only the changed ones on later runs. Reports a census and only the currently-failing hours instead of a line per hour. Cannot be combined with `--pair`/`--since`. |
| `--reverify-all` | Replay every hour again and refresh the whole cache, ignoring what it already holds. Requires `--state-dir`. |
| `--drain-budget-seconds` | Wall-clock budget for re-verifying cached hours whose bytes changed (default `7200`). Whatever does not fit is reported as `pending` and picked up by the next run. Applies only with `--state-dir`. |
| `--audit-sample` | How many hours served from the cache to replay again and compare against it each run (default `25`). A disagreement fails the run. Applies only with `--state-dir`. |

One line per hour plus a summary; a bad hour is isolated into its own result (the sweep never aborts). Exits **1** if any hour errs or fails any of the four checks, else **0**.

`--state-dir` switches on the **incremental** path the nightly runner uses. Each hour's raw per-hour facts are checkpointed against the sha256 of the bytes replayed, so an unchanged hour is served from `<state_dir>/checkpoint.parquet` instead of re-replayed; the chain-anchoring fold is recomputed over cached and fresh verdicts alike on every run, so the report still describes the whole archive and a rewritten hour can still un-anchor its successors. Hours never seen before are always replayed; hours whose bytes changed drain oldest-first until `--drain-budget-seconds` is spent, and the remainder is announced as `pending`. Output becomes a census plus one line per **currently-failing** hour plus the same summary:

```
verify-replay census replayed=288 reused=5712 audited=25 mismatches=0 pending=0 evicted=0 duration_s=1381
<ts> INFO zcrypto.archive.command … - verify-replay census replayed=288 reused=5712 audited=25 mismatches=0 pending=0 evicted=0 duration_s=1381
replayed 6000 hour(s): 6000 ok, 0 failed
<ts> INFO zcrypto.archive.command … - verify-replay complete hours=6000 ok=6000 failed=0
```

Four lines, in that order. The logger's handler writes to stdout alongside `echo`, so the census appears twice — verbatim as plain output, then again through the logger — and the summary appears as a pair of differently-worded twins, `replayed N hour(s)` echoed and `verify-replay complete hours=…` logged. The logged forms are the machine-readable ones: the runner parses `hours=`/`failed=` out of `verify-replay complete`, and the census fields out of the logged census line.

Three conditions exit **2 with the summary withheld**, so the runner's `ops_verify_replay_run_ok` reads 0 and the run-broken rule pages rather than the run reading healthy: the checkpoint could not be written, the enumeration lost more than a tenth of the checkpointed hours (an unmounted mirror, not a real shrink — past a *deliberate* mass shrink, delete the state directory and accept the announced rebuild), or a sampled audit found an hour disagreeing with the verdict the cache served for it. The audit-mismatch case is the one that still prints its census, so `mismatches=` is what tells it apart from a crash — the runner publishes that count as `ops_verify_replay_audit_mismatches`, and it is the only census field it takes from a run whose summary was withheld. An empty enumeration likewise emits neither census nor summary — it takes the existing `no canonical book hours found` path, since `hours=0 ok=0 failed=0` would parse as a healthy sweep of an unmounted NAS.

`backfill-trades` heals the canonical trade stream to a contiguous, duplicate-free sequence of trade ids. It re-reads a pair's settled trade hours from the archive, detects any missing or duplicated ids, fetches the missing ones from Kraken's public REST, and mints the healed hours into the reconciled overlay — never fabricating a trade: an id the REST endpoint will not serve stays absent from the output.

```bash
zcrypto archive backfill-trades <primary_root> <reconciled_root>
```

| Argument / Option | Description |
| -- | -- |
| `primary_root` | The primary (raw) canonical trade archive. |
| `reconciled_root` | The overlay healed hours are minted into. |
| `--pair` | Only this pair (e.g. `BTC/EUR`). Defaults to every pair. |
| `--detect-only` | Report the loss; mint nothing. |

The summary line reports what the sweep **found** and, separately, what it **healed** — the two are different questions and both are printed, so a run can never read as clean by omitting one. Found: `pairs` swept, `gaps` found, `trades_missing` (how many trade ids are absent — the loss magnitude), and `duplicate_rows_found`. Healed, and every outcome bucket a fetched or existing row can land in: trades `recovered` (**only what was actually written**), trades `unrecoverable` (missing ids the REST would not serve — left absent, never invented), trades `deferred` (fetched, but their hour hasn't settled yet, so a later run lands them), trades `fetch_failed` (ids in gaps whose fetch itself raised — the failure is totalled here, and the per-gap warning carries the details), trades `mint_failed` (rows the REST served for an hour whose *mint* then raised — retryable, so the next run re-detects and re-fetches them; deliberately **not** subtracted from the post-mint accounting check, which must still trip loudly on the failure), `duplicates_collapsed` (repeated ids removed within one hour), `duplicates_cross_hour` (repeated ids split across two hour files, which a per-hour mint cannot collapse), `hours_minted`, `hours_repaired_after_loss` (settled hours this run successfully minted that had **no** trades final while a *book* final **spanning** the same hour did — the signature of a genuinely lost trades segment, which the sweep repairs; without it the repair is silent and a real loss event leaves no operator-visible trace, since an hour in which a quiet pair simply printed nothing writes no file either. The witness must span the hour, not merely exist: a capture restart mid-hour leaves a book final too, and the pair being quiet across the connected part is not a loss), and `errors`. With `--detect-only` the found-counters carry the whole report and every healed-counter is `0` — except `duplicates_cross_hour`, which is a *finding* the detector computes before any healing is attempted (it counts duplicate rows straddling an hour boundary, which a per-hour mint structurally cannot collapse) and is therefore reported under detect-only too. `backfill-trades` exits **2** when `primary_root` does not exist, **1** if the sweep recorded any error (a fetch failure, a mint failure, or a post-mint invariant violation), else **0**.

### `zcrypto panel`<a name="zcrypto-panel"></a>

The 1s L2 primitive panel: materializes the canonical book archive (reconciled-first) into a 1-second-grid, wide primitive panel — spread/mid/microprice/imbalance, effective-spread-at-size (`fill_bps_*`), and cumulative depth (`depth_qty_*`) — one row per second per pair. Each row also carries `stale_seconds`: seconds since the last message reached the book. The grid is dense, so an archive hole still emits rows — carrying a frozen, carried-forward book that `updates == 0` alone cannot distinguish from a quiet second. **Filter `stale_seconds > 30` to drop those; a null means the staleness is unknown, and is dropped by both `>` and `<=` comparisons.**

```bash
zcrypto panel materialize <primary_root> [reconciled_root] --panel-root <path>
```

| Argument / Option | Description |
| -- | -- |
| `primary_root` | The primary (raw) canonical book archive; must exist. |
| `reconciled_root` | Optional healed overlay; its hours materialize reconciled-first. Omit to use the primary alone. |
| `--panel-root` | The panel tree root to write into (required). |
| `--pair` | Only this pair (e.g. `BTC/EUR`); its quote must have a notional ladder (EUR, BTC). Defaults to every pair whose quote has one. |
| `--since` | Only hours at/after this UTC boundary: a `YYYY-MM-DD` date or an ISO-8601 hour (e.g. `2026-07-16T09`). |
| `--depth` | Book depth the archive was captured at (default `100`, capture's default). |
| `--allow-holes` | Proceed even if `--since` is newer than a pair's panel watermark, permanently skipping the hole in between. |
| `--settle-hours` | Defer hours newer than this (default `7`): the heal-settle margin so an hour is only materialized once the reconciler (H+6h max mint) has healed it. |

`materialize` writes `<panel_root>/panel-meta.json` (schema version, grid, notional ladder, K-levels) on a fresh panel root, and **refuses** if an existing one's generation differs from the running code's — a generation change must be an explicit regeneration of the whole panel tree, never a silent mix.

The panel covers every pair whose quote has a notional ladder — currently EUR and BTC, spanning the whole point-in-time universe including its `ETH/BTC` / `SOL/BTC` relative-value legs. The ladder walks `price × qty`, denominated in the pair's *quote* currency; the BTC rungs are pinned EUR-equivalent rather than reusing the EUR figures directly, so the resulting `fill_bps_*` columns stay comparable in cost terms across both quotes. A pair whose quote has no ladder entry is skipped by the sweep — logged once per pair — and an explicit `--pair` on such a quote is refused rather than silently doing nothing.

Each pair is watermarked at its newest existing panel hour; a sweep only materializes hours strictly newer than that — **and only once they have settled** (`--settle-hours`, default 7h): a canonical hour is *final* well before it is *heal-complete*, since the reconciler mints the healed book overlay at H+2h…H+6h; taking an hour before then would let the monotone watermark permanently capture the un-healed primary. A newer, not-yet-settled hour is counted `hours_unsettled` and left for a later sweep. **`--since` that would open a gap above a pair's watermark — or above a fresh pair's earliest canonical hour — refuses by default**: skipping straight to `--since` would permanently strand the hours in `[watermark+1h, since)` once later hours advance the watermark past them. Pass `--allow-holes` to proceed anyway (a warning still names the pair, the watermark, and the stranded range).

`OrderBook` state is threaded across hours per pair: Kraken snapshots arrive on subscribe, not once per capture hour, so an hour opening with a plain update continues from the previous hour's end-of-hour book (persisted as a `<HH>.state.json` sidecar next to its parquet, enabling O(1) resume) rather than being rebuilt from nothing. An hour that cannot anchor — an update-opening hour with no carried book, e.g. after a gap in the archive — is counted in `hours_unanchored`: an honest gap, not a failure, logged once per contiguous run of them. A per-hour failure of any other kind is isolated and logged (`panel hour failed pair=... hour=...: ...`); the sweep continues past it. Exits **1** iff any hour errored (`hours_unanchored` never affects the exit code), else **0**.

`fills` runs the queue-position fill model over one pair's canonical book and trades, both read reconciled-first, and writes its rows as a dataset: every 15 s a passive bid and ask join the back of the queue at the touch, at the first two rungs of the quote's notional ladder. An order fills once the prints at or through its price have met the queue ahead and its whole quantity — the queue ahead never more than the level's resting quantity a second before, no partial fill credited — and cancels once its side's best quote has stood a tick or more away for 5 s, or at 900 s. Each order is one row, written once the mid an hour after its post is read: the fill or the cancel, the time to it, and the mids 60 s and 900 s after the fill and 900 s and 3600 s after the post — null where the data ends first, an order still open there censored.

```bash
zcrypto panel fills <primary_root> <out_root> [--reconciled-root <path>] --panel-root <path> --pair <PAIR> --since <hour> --until <hour>
```

| Argument / Option | Description |
| -- | -- |
| `primary_root` | The primary (raw) canonical archive: its `book` and `trades` hours. |
| `out_root` | The dataset root to write into; created with its parents when absent. |
| `--reconciled-root` | Optional healed overlay; both kinds' hours are read reconciled-first. Omit to read the primary alone. |
| `--panel-root` | The panel tree whose `<HH>.state.json` sidecars seed the book at the run's first hour and after a gap (required). |
| `--pair` | The one pair this run produces (e.g. `BTC/EUR`); its quote must have a notional ladder (EUR, BTC). |
| `--since` | The first hour, inclusive: a `YYYY-MM-DD` date or an ISO-8601 hour. |
| `--until` | The end hour, exclusive, in the same form. |
| `--depth` | Book depth the archive was captured at (default `100`). |

A pair's rows land one UTC day per file, `<out_root>/<BASE>/<QUOTE>/<YYYY>/<MM>/<DD>.parquet`, beside a `.sha256` sidecar holding the frame's content hash (never the file bytes' sha256), and its run record `<out_root>/<BASE>/<QUOTE>/fills-run.json` holds the run's parameters, its code ref and each day's counts: the orders posted and skipped (no two-sided quote, a book stale past 30 s), the hours posted on, unanchored (an update-opening hour with no seed) and absent, the trades hours absent, and the hours each kind read from the overlay. A run resumes after the pair's newest day file; a run whose parameters or code differ from the record, or one into an out root already holding its `manifest.json`, refuses — a change is a new out root. Prints the run's counts as one JSON line. Exits **1** on a refusal — a root that cannot be read as a directory, a file present but unreadable or one it cannot write, a run that leaves the pair no day file — else **0**. A run marks the out root with a `.producing` file at its start and at each day it lands, which only `fills-manifest` lifts, once the manifest lands; the nightly data-gated run admits every change under a set so marked within the 6 hours before it starts, and holding no `manifest.json`.

`fills-manifest` writes `<out_root>/manifest.json` once every pair's run has exited. It refuses a day file, sidecar or run record it cannot read, a day file its sidecar or its record's counts disagree with, run records that disagree across pairs, and an hour a second listing of the archive holds from another root than the run recorded — absent at the run, or read from the primary where the overlay now holds it: the run's listing dropped it, and the frozen set would keep the hole; an hour of a day with no entry is a run that stopped before the day landed, which a re-run of the pair completes. Exits **1** on a refusal, else **0**.

```bash
zcrypto panel fills-manifest <primary_root> <out_root> [--reconciled-root <path>]
```

| Argument / Option | Description |
| -- | -- |
| `primary_root` | The primary (raw) canonical archive the runs read. |
| `out_root` | The dataset root the runs wrote. |
| `--reconciled-root` | The healed overlay the runs read, if any; omitted, every hour a run read from it that the primary also holds is refused. |

`ladder` replays the engine's maker-first ladder over one pair's canonical book and trades, both read reconciled-first, at each cycle boundary — 00, 04, 08, 12, 16 and 20Z — and writes its rows as a dataset. Each boundary's episode is seeded from the panel's `<HH>.state.json` of the hour before it, or opens on its hour's snapshot; an hour opening with an update and no seed is counted unanchored. Two minutes after the boundary a bid and an ask join the back of the queue at the touch, at the first two rungs of the quote's notional ladder, unless the book is stale past 30 s or one-sided; each rests at its first price — never cancelled when the touch moves away — until the prints at or through its price have met the queue ahead and its whole quantity, the same fill rule as `fills`, or until its 15-minute time box ends. Each order is one row: the fill and its time, the quantity the prints met, and at the box end the mid and the opposite touch's price and quantity — the fallback's price, null where the book is stale or one-sided there.

```bash
zcrypto panel ladder <primary_root> <out_root> [--reconciled-root <path>] --panel-root <path> --pair <PAIR> --since <hour> --until <hour>
```

| Argument / Option | Description |
| -- | -- |
| `primary_root` | The primary (raw) canonical archive: its `book` and `trades` hours. |
| `out_root` | The dataset root to write into; created with its parents when absent. |
| `--reconciled-root` | Optional healed overlay; both kinds' hours are read reconciled-first. Omit to read the primary alone. |
| `--panel-root` | The panel tree whose `<HH>.state.json` sidecars seed the book at each cycle boundary (required). |
| `--pair` | The one pair this run produces (e.g. `BTC/EUR`); its quote must have a notional ladder (EUR, BTC). |
| `--since` | The first hour, inclusive: a `YYYY-MM-DD` date or an ISO-8601 hour. |
| `--until` | The end hour, exclusive, in the same form. |
| `--depth` | Book depth the archive was captured at (default `100`). |

A pair's rows land one UTC day per file in the layout `fills` writes, beside the same `.sha256` sidecar, and its run record `<out_root>/<BASE>/<QUOTE>/ladder-run.json` holds the run's parameters, its code ref and each day's counts over its boundary hours: the episodes replayed, the orders posted and skipped, the boundary hours unanchored and absent (no book hour: the episode is skipped), the trades hours absent (the episode is replayed with no print), and the boundary hours each kind read from the overlay. A run resumes after the pair's newest day file, refuses a run whose parameters or code differ from the record or an out root already holding its `manifest.json`, and marks the out root with a `.producing` file at its start and at each day it lands, as `fills` does. Prints the run's counts as one JSON line. Exits **1** on a refusal — a root that cannot be read as a directory, a panel state it cannot read or that holds no book, a file present but unreadable or one it cannot write — else **0**.

`ladder-manifest` writes `<out_root>/manifest.json` once every pair's run has exited, with the refusals `fills-manifest` makes, its counts read as four orders an episode and its second listing of the archive held to the boundary hours alone; it lifts the `.producing` mark once the manifest lands. Exits **1** on a refusal, else **0**.

```bash
zcrypto panel ladder-manifest <primary_root> <out_root> [--reconciled-root <path>]
```

| Argument / Option | Description |
| -- | -- |
| `primary_root` | The primary (raw) canonical archive the runs read. |
| `out_root` | The dataset root the runs wrote. |
| `--reconciled-root` | The healed overlay the runs read, if any; omitted, every boundary hour a run read from it that the primary also holds is refused. |

### `zcrypto data`<a name="zcrypto-data"></a>

The hot-cluster dataset exchange: every research node — the workstation, the ops node — fetches the same small `hot/` working set from the NAS hub and pushes back only what it authored, save the rolling canonical, which the ops node writes into its outbox and the NAS pulls; a revision never overwrites a published file, it mints a sibling instead. Three clusters make up the full topology: **custody** (the unbackfillable capture archive + raw dumps, replicated once to the NAS, read in place), **hot** (the small working set every node fetches/pushes via this command), and **private** (per-node state — the engine store/journal — that never syncs). See `docs/reference/data-catalog-full.md` for the full inventory.

`fetch` additively mirrors the NAS `hot/` hub into the local data root, verifying newly fetched files by default — a set's parquet against its manifest, the rolling canonical's against its index lines, a day file no line names yet, or a line whose file has not arrived, left pending until the other arrives.

```bash
zcrypto data fetch
```

| Option | Description |
| -- | -- |
| `--no-verify` | Skip hash verification of newly fetched files against their manifest or index. |

`push` sends this node's authored sets (`[zcrypto.data].authored_sets`) to the configured `push_dest` — an ssh alias pinned by the NAS's forced rsync command, never the read-write NFS mount. A set is sent by its exact name, so a sibling `rebuild` minted is sent only once its own name is in that list.

```bash
zcrypto data push [--set <name>]...
```

| Option | Description |
| -- | -- |
| `--set` | Push this authored set alone; repeat for several. A name outside `authored_sets` is refused with nothing pushed. Without it, every authored set. |

`migrate-manifests` rewrites a legacy dataset manifest into the current contract, reading the parquets already on disk. It touches **no parquet byte** — it recomputes what a manifest says, never what the data is — and refuses a set whole if any series no longer hashes to what its legacy manifest attested. The external holdout freeze is skipped: it is not ours to rewrite, and its attestation content lives in `docs/reference/vouched-dataset-hashes.jsonl` instead. Defaults to a dry run.

```bash
zcrypto data migrate-manifests [--apply]
```

`rebuild` re-freezes or refreshes one or more sets from their sources (the OHLCVT dumps; the funding/snapshot/universe fetchers) and mints a new sibling directory — it never writes into the live set. By convention this runs on the workstation — the authoring node; the ops node authors one set, the rolling canonical, through its outbox, which the NAS pulls, and otherwise consumes frozen baskets via `fetch`. Its dump source (`nfs_mount_dir/kraken-ohlcvt-updates`) derives from the NAS mount root. A bare rebuild mints locally and publishes nothing; `--push` publishes the minted sibling(s) as well, and since the transport never deletes, a published sibling cannot be withdrawn.

```bash
zcrypto data rebuild <SET>... [--push]
```

| Argument / Option | Description |
| -- | -- |
| `SETS...` | Dataset names to rebuild: `ohlc-full`, `ohlc-15m`, `derivatives-funding`, `derivatives-oi`, `snapshots`, `universe`. |
| `--push` / `--no-push` | Also push the minted sibling(s) to `push_dest` (default `--no-push`). |

All three exit **1** on a configuration or sync error (a missing/unmountable hot source `nfs_mount_dir/hot`, an unlisted authored set, an unknown rebuild set, a mismatched manifest hash, a `universe` rebuild whose source, the rolling canonical at its local head, is staler than the 7-day budget, is missing any candidate leg, has an index chain that does not walk, holds a hole of a candidate pair in the 30 days its volume median reads (a pair the owner has closed is left out of the candidates), or records a mandatory pair, BTC/EUR or ETH/EUR, as closed — no artifact is then written), else **0**. The transport is always plain rsync `--archive --ignore-existing` — never `--delete` — so the append-only contract is enforced structurally: a content-changed file is simply untransmittable.

`derivatives-oi` backfills open-interest history from Binance Vision daily `metrics` dumps (5-minute `sum_open_interest` + the free long/short and taker ratios, back to each perp's listing) into `data/derivatives-oi/`, the sibling of `derivatives-funding` — the second free-backfillable B2 input. Both come from the public `data.binance.vision` CDN (checksum-verified per file); liquidations, the third B2 input, have no free dump; Coinalyze serves them (`liquidations-poll` and `liquidations-backfill` above).

`rolling` keeps the rolling canonical, `ohlc-rolling`: one 15-minute history of the twelve pairs — Kraken's quarterly dump frame through 2026-09-30, then the captured tape's daily bars from 2026-10-01 — extended day by day, each UTC day pinned by a write-once index line that carries the sha256 of the line before it, so a pin is an as-of day named by the sha256 of that day's line. Hourly, 4h and daily bars are derived on read.

```bash
zcrypto data rolling base --source <PATH> --out <PATH> --staging <PATH>
zcrypto data rolling extend --tape-root <PATH> --out <PATH> --staging <PATH> [--close-pair <PAIR>... --from <YYYY-MM-DD> --owner-word <TEXT> --owner-date <YYYY-MM-DD>]
zcrypto data rolling verify --as-of <YYYY-MM-DD> [--root <PATH>]
```

| Subcommand | Description |
| -- | -- |
| `base --source <PATH> --out <PATH> --staging <PATH>` | Stage the set's base once: copy the twelve 15-minute files of the frozen set at `--source`, its manifest beside its files, into `--out`, each checked first against the sha256 the code holds for that frame's file and against the frame hash its manifest attests, then write the base line. Refuses a source missing one of the twelve pairs or holding another, and a file already under `--out` with other bytes. Prints the base line's sha256 and its file count. |
| `extend --tape-root <PATH> --out <PATH> --staging <PATH> [--close-pair <PAIR>... --from <YYYY-MM-DD> --owner-word <TEXT> --owner-date <YYYY-MM-DD>]` | Extend the set from the day after its head with tape-bars' daily finals under `--tape-root`, read only. A day is written once each pair has a final for it, is closed by the owner, or has a final dated more than three days after it, past tape-bars' re-scan window, that pair's day then a permanent hole the day's line names; otherwise the run stops at that day. Each final is checked against its tape-bars sidecar before any file is written, and each day's files are renamed in before its line. `--close-pair` (once per pair), `--from`, `--owner-word` and `--owner-date` are given together or not at all: they close the named pairs from `--from` on the owner's word, each day from it a hole recorded with that word until a final of the pair's own reappears; a close is refused, nothing written, for a pair outside the set, for a pair with a final for `--from` itself, and when the run would write no line for `--from`. A line closing every pair ends the set, the run writing nothing more until a later final of one of its pairs reopens it. Prints the head, the days written and the holes, and `ended` when the set has ended. |
| `verify --as-of <YYYY-MM-DD> [--root <PATH>]` | Walk the set's index from the as-of day's line down to its base, checking that each line's sha256 is its successor's `prev` and re-hashing every file each line lists, then print the day, its line's sha256 — the pin to compare — and the count of files checked. `--root` defaults to `ohlc-rolling` under the configured data root. Read-only. |

`--staging` is a directory outside `--out` on the same filesystem, where each file is written before its rename into `--out`, so a pull of the outbox never copies a temporary file. Each `rolling` command exits **1** on a refusal, naming the path or argument at fault, else **0**.

### `zcrypto derivatives`<a name="zcrypto-derivatives"></a>

Kraken's perpetuals: the hourly candle set, fetched once and frozen; the count of the monthly tradable list over it; and the recorder of the forward set `kraken-futures-forward`, which the two timer pairs under [`zcrypto engine`](#zcrypto-engine) run.

```bash
zcrypto derivatives hourly-fetch --raw <DIR> [--pause <S>] [--data-root <DIR>]
zcrypto derivatives hourly-freeze --raw <DIR> [--data-root <DIR>]
zcrypto derivatives list-count [--data-root <DIR>]
zcrypto derivatives forward-record [--daily [--since <YYYY-MM-DD>]] [--staging <DIR>] [--data-root <DIR>]
```

| Command | What it does |
| -- | -- |
| `hourly-fetch` | Fetches, for each contract of the set `kraken-futures-panel` under the data root, its hourly trade and mark candles from 2022-01-01 and its recorded cost from 2023-09-30, both to 2026-03-31T23:00Z, from Kraken's futures chart service, each answer kept as it came under `--raw`, `--pause` seconds (default 0.3) between two requests; a later run resumes where the saved answers end. Ends with `hourly-fetch: contracts=<n> pages=<n> skipped=<n> cost windows=<n> cost skipped=<n>`. |
| `hourly-freeze` | Freezes the answers under `--raw` into the set `kraken-futures-hourly` under the data root, a directory the run makes: `trade.parquet`, the candles with a volume above zero, `mark.parquet`, `cost10.parquet`, the recorded cost of a 10,000 USD order, and the manifest. Ends with `hourly-freeze: trade=<rows> mark=<rows> cost10=<rows> zero-volume dropped=<n> without a trade candle=<n> of <m> without a 10,000 USD cost=<n> panel hours without an answered cost=<n>`. |
| `list-count` | Prints `YYYY-MM <n>`, the contracts on the tradable list, for each month start of the panel the two sets make, then `list-count: least <n> in <YYYY-MM>`. Exits **1** when a month from 2024-01 on lists fewer than 15 contracts. |
| `forward-record` | Records one tick of the forward set and publishes it by one rename under the data root: the hourly part, the instrument list and each perpetual's order-book cost, or with `--daily` the daily part, the instrument list, the spot pairs, the candle service's two market lists and each perpetual name's candles, recorded cost and funding, which takes a UTC day once; `--since` asks from that day on, on a day already taken too. A tick is assembled under `--staging`, on the data root's device (default `.local/forward-record` under the checkout). A run holds its part's lock file in the set's root, `.hourly.lock` or `.daily.lock`, and a second run of that part is refused while it records, whatever `--staging` it names. Ends with `forward-record: part=<hourly\|daily> tick=<stamp> answers=<n> failed=<n> refused=<n> left=<n>`, or `forward-record: part=daily already taken`; exits **0** once the tick is published, whatever it counts as failed or refused. |

`--data-root` is the directory the sets are under, the configured `data_dir` when omitted. Each command exits **1** on a refusal, logging its message.

### `zcrypto research`<a name="zcrypto-research"></a>

Evaluates a committed system over a frozen dataset, or over the rolling canonical at an as-of day, and, on request, appends the resulting trial to the registry or the resulting reading to the readings ledger. This is the only supported way to add a registry record or a reading: the fit reads every series through the capturing loader, and the file digests / row counts / time span that loader accumulated become the record's `datasets` block — so a record's dataset identity is what the run actually read, never a hash supplied alongside it.

```bash
zcrypto research eval --subject <NAME> --dataset <DIR> [OPTIONS]
zcrypto research attempts-init
```

| Option | Description |
| -- | -- |
| `--subject <NAME>` | System to evaluate: `record44-crossfreq` (the cross-frequency system; daily + 4h series), `record33-combined` (the combined system; daily series), `b2-funding-derisk` (the A2 4h ensemble against the same ensemble halved per asset while that asset's 30-day funding z-score exceeds 2; the 4h series of `--dataset`, and the `derivatives-funding` set's ten funding files read whole, never windowed), `b2-arm-a-bar` (arm A's headline bar alone, with no return of arm B, reading the `derivatives-funding` set whole as `b2-funding-derisk` does; it has no rule, so its run is kept with `--reading`), `b1-conditioning` (the A2 4h ensemble through the seasonality gates and the vol scaler, reproducing a past trial; the 4h series of `--dataset`, and the `ohlc-15m` set's ten 15-minute series read whole), `b1-window-only` (the same ensemble through the seasonality gates alone; the 4h series of `--dataset` only; neither it nor `b1-conditioning` has a rule, so neither registers), `b1-hourly-rv` (the A2 4h ensemble against the same ensemble with its per-asset weights estimated from hourly realized volatility over the same 30 days; the 4h and hourly series of `--dataset`, a frozen set only), `b1-hourly-rv-preflight` (that comparison's instrument check: the unconditioned ensemble's figures and bar, and the count of stamps whose weights differ, with no return of the hourly-weighted book; it has no rule, so its run is kept with `--reading`), `b1-volume-confirmation` (the A2 4h ensemble against the same ensemble with each breakout entry accepted only on a bar whose volume is at or above its hour-of-week norm, exits always taken; the 4h series and their volumes of `--dataset`, a frozen set only), `b1-volume-confirmation-preflight` (that comparison's instrument check: the unconditioned ensemble's figures and bar, the entry events and the stamps whose directions differ, with no return of the volume-confirmed book; it has no rule, so its run is kept with `--reading`), `b1-hourly-channel-exits` (the A2 4h ensemble against the same ensemble with each breakout's long state also ended at the first hourly close inside a 4h interval that breaches the level at which that interval's close would be a new channel low; the 4h and hourly series of `--dataset`, a frozen set only), `b1-hourly-channel-exits-preflight` (that comparison's instrument check: the unconditioned ensemble's figures and bar, the hourly exits and the hourly closes whose directions differ, with no return of the hourly-exit book; it has no rule, so its run is kept with `--reading`), `b2-funding-derisk-full` (the A2 4h ensemble against the same ensemble halved per asset while that asset's 30-day funding z-score exceeds 2; the 4h series of `--dataset`, a frozen set only, and the `derivatives-funding` set's ten funding files read whole), `b2-funding-derisk-full-preflight` (that comparison's instrument check: the unconditioned ensemble's figures and bar and the stamps the halving engages, with no return of the halved book; it has no rule, so its run is kept with `--reading`), `b2-oi-derisk` (the A2 4h ensemble against the same ensemble halved per asset while that asset's 30-day open-interest z-score exceeds 2.5; the 4h series of `--dataset`, a frozen set only, and the `derivatives-oi` set's ten files read whole), `b2-oi-derisk-preflight` (that comparison's instrument check: the unconditioned ensemble's figures and bar and the stamps the halving engages, with no return of the halved book; it has no rule, so its run is kept with `--reading`), `b2-ratio-derisk` (the same comparison with the largest of the asset's four 30-day long/short-ratio z-scores above 2.5, read only where all four are; the 4h series of `--dataset`, a frozen set only, and the `derivatives-oi` set's ten files read whole), `b2-ratio-derisk-preflight` (that comparison's instrument check: the unconditioned ensemble's figures and bar and the stamps the halving engages, with no return of the halved book; it has no rule, so its run is kept with `--reading`), `b2-liq-derisk` (the same comparison with the 30-day z-score of the asset's daily long-side liquidated notional, a day read once it has ended, above 2.0 or 2.5, whichever engages the book about as often as the funding comparison did; the 4h series of `--dataset`, a frozen set only, and the `liquidations-daily` set read whole), `b2-liq-derisk-preflight` (that comparison's instrument check: the unconditioned ensemble's figures and bar and the stamps the halving engages, with no return of the halved book; it has no rule, so its run is kept with `--reading`), `b2-liq-tape-reading` (an event study rather than a comparison: per asset and pooled, the forward 1-, 4- and 24-hour log returns and realized volatility after an hour whose 720-hour z-score of liquidated notional exceeds 2, against the other hours, with stationary-bootstrap bounds; the hourly and 15-minute series of `--dataset` — `ohlc-rolling` with `--as-of` and a `--window` inside the tape's asserted hours — and the `liquidations-frozen` set read whole; it has no rule, so its run is kept with `--reading`), `b2-liq-reentry` (the A2 4h ensemble against the same ensemble taking an asset it holds flat at the position it would hold were every arm long, for the day after a day whose 30-day z-score of long-side liquidated notional exceeds 2.5; the 4h series of `--dataset`, a frozen set only, and the `liquidations-daily` set read whole), `b2-liq-reentry-preflight` (that comparison's instrument check: the unconditioned ensemble's figures and bar and the flat stamps the re-entry takes, with no return of the re-entered book; it has no rule, so its run is kept with `--reading`), `b2-funding-reentry` (the same comparison re-entering for a day from the last 4h close at which the asset's 30-day funding z-score reads below -2; the 4h series of `--dataset`, a frozen set only, and the `derivatives-funding` set's ten funding files read whole), `b2-funding-reentry-preflight` (that comparison's instrument check, as `b2-liq-reentry-preflight`'s; it has no rule, so its run is kept with `--reading`), `b2-signal-reading` (a reading rather than a comparison: per asset and pooled, the forward 4-, 24- and 96-hour log returns and the 4h simple returns summed over the same spans after a 4h close at which one of the four crowding signals the B2 comparisons read — the funding, open-interest, long/short-ratio and daily long-side liquidation z-scores — lies above 2 or below -2, against the closes at which it does not, split by whether the A2 4h ensemble holds the asset or holds it flat, with stationary-bootstrap bounds; the 4h series of `--dataset`, a frozen set only, and the `derivatives-funding`, `derivatives-oi` and `liquidations-daily` sets read whole; it has no rule, so its run is kept with `--reading`), `b2-second-signal-reading` (the same reading over the eight crowding signals no B2 comparison read — the open-interest log-change and 30-day momentum z-scores, each of the four long/short-ratio z-scores singly, and the daily short-side and total liquidation z-scores — its far bounds at the Bonferroni percentiles over its 96 cells, from 40,000 resamples; the 4h series of `--dataset`, a frozen set only, and the `derivatives-oi` and `liquidations-daily` sets read whole; it has no rule, so its run is kept with `--reading`), `b2-rerisk-reading` (the same reading over all twelve of those crowding signals, at the closes where the A2 4h ensemble holds the asset below its full-long size — the position it takes where every arm is long — the one state in which raising its position to that size acts, its far bounds at the Bonferroni percentiles over its 72 cells, from 40,000 resamples; the 4h series of `--dataset`, a frozen set only, and the `derivatives-funding`, `derivatives-oi` and `liquidations-daily` sets read whole; it has no rule, so its run is kept with `--reading`), `b2-liq-z3-derisk` (the A2 4h ensemble against the same ensemble halved per asset while the 30-day z-score of that asset's daily long-side liquidated notional, a day read once it has ended, exceeds 3; the 4h series of `--dataset`, a frozen set only, and the `liquidations-daily` set read whole), `b2-liq-z3-derisk-preflight` (that comparison's instrument check: the unconditioned ensemble's figures and bar and the stamps the halving engages, with no return of the halved book; it has no rule, so its run is kept with `--reading`), `b4-ratio-legs` (the A2 4h ensemble against the same three arms run on twelve instruments, the ten EUR assets and the ETH/BTC and SOL/BTC ratio pairs, long-only, the BTC a ratio position sells netted against the book's own BTC and the rest borrowed at the BTC rollover; the 4h series of `--dataset`, a frozen set only, its two ratio pairs among them), `b4-ratio-legs-preflight` (that comparison's instrument check: the unconditioned ensemble's figures and bar and the ratio pairs' positions, the BTC they borrow and the limits they engage, with no return of the twelve-instrument book; it has no rule, so its run is kept with `--reading`), `b4-leg-reading` (a reading rather than a comparison: each of those two ratio pairs alone beside the ten EUR assets in the same three arms, once with the BTC it sells beyond the book's own borrowed as that comparison borrows it and once held to the book's own BTC, each against the A2 4h ensemble from the close its pair first takes basket weight; and that comparison's twelve-instrument book against the ensemble before any cost, net of its trades alone and net of its trades and its borrow; the 4h series of `--dataset`, a frozen set only, its two ratio pairs among them; it has no rule, so its run is kept with `--reading`), `b4-sol-noborrow-rolling` (the A2 4h ensemble against the same three arms run on eleven instruments, the ten EUR assets and the SOL/BTC ratio pair, long-only, the SOL/BTC position scaled at each 4h close to the book's own BTC so that the pair borrows none; the 4h series of `--dataset` — `ohlc-rolling` with `--as-of`, or a frozen set — the SOL/BTC pair among them, over a history that runs past 2026-03-31), `b4-sol-noborrow-rolling-preflight` (that comparison's instrument check: the unconditioned ensemble's figures and bar, the same figures over the closes to 2026-03-31, and the SOL/BTC pair's positions, the BTC it would borrow and the limits it engages, with no return of the eleven-instrument book; it has no rule, so its run is kept with `--reading`), `b3-rank-tilt` (the A2 4h ensemble against the same three arms with each arm's inverse-vol weights of the assets it holds long tilted at each 4h close by their rank, among every weighted asset, on the trailing 30-day return, the strongest up by half and the weakest down by half, their sum kept, at the closes where 8 assets or more rank; the 4h series of `--dataset`, a frozen set only), `b3-rank-tilt-preflight` (that comparison's instrument check: the unconditioned ensemble's figures and bar, and the ranked assets, tilted closes, positions and turnover of the tilt and the limits it engages, with no return of the tilted book; it has no rule, so its run is kept with `--reading`), `b3-tilt-slow` (`b3-rank-tilt`'s comparison with the rank taken on the trailing 90-day return in place of the 30-day one, among the weighted assets holding one, the tilt's strength and its 8-asset floor unchanged; the 4h series of `--dataset`, a frozen set only), `b3-tilt-slow-preflight` (that comparison's instrument check, the figures `b3-rank-tilt-preflight` reads; it has no rule, so its run is kept with `--reading`), `b3-btc-overlay` (`b3-rank-tilt`'s comparison with the tilted book also short BTC, at half its long gross, while BTC closes below its 200-day average and its 20-, 60- and 120-day trends mostly point down, the short netted against the book's own BTC and the rest borrowed at the margin rate; the 4h series of `--dataset`, a frozen set only), `b3-btc-overlay-preflight` (that comparison's instrument check, the figures `b3-rank-tilt-preflight` reads beside the short's; it has no rule, so its run is kept with `--reading`), `c2-lead-lag-reading` (C2's lead-lag reading, a reading rather than a comparison: after a 15-minute or one-hour move in BTC/EUR beyond one or two of its own trailing daily scales, each of eleven followers' — nine EUR assets, ETH/BTC and SOL/BTC — return over the next 15 minutes or hour taken in the move's direction, per calendar year and over the whole span, against a 0.012 round trip, over 176 cells; the frozen 15m set, whole — `--dataset ohlc-15m`, its twelve 15-minute series read whole, no `--window` and no `--as-of`; it has no rule, so its run is kept with `--reading`), `c1-maker-fill-reading` (C1's maker-fill reading, a reading rather than a comparison: over the passive orders a fill model posts every 15 seconds at the best bid and ask of twelve pairs — ten EUR assets, ETH/BTC and SOL/BTC — at the first two notional rungs, each joining the back of its level's queue and filled whole or cancelled by the captured book and trades, the share filled within 1, 5 and 15 minutes and the mid's move against each fill 1 and 15 minutes after it, per side, size and month and over the span; and, after a 15-minute move of a pair's mid beyond one or two of its own trailing daily scales, the order posted against the move taken where it filled within 15 minutes, its return from its fill price to the mid an hour after the post against a 0.0080 maker round trip, per month and over the span, over 96 cells; a frozen l2-fills set, whole — `--dataset l2-fills-<stamp>`, its day files named by its own manifest, no `--window` and no `--as-of`; it has no rule, so its run is kept with `--reading`), `p1-revalidation` (record 47's book scored after the spent holdout against its own in-sample band; `ohlc-rolling` as of a day), `p1-revalidation-2` (`p1-revalidation` at P1's count 8; `ohlc-rolling` as of a day), `p1-revalidation-3` (`p1-revalidation` at P1's count 9; `ohlc-rolling` as of a day), `s1-short-futures` (record 47's book with a short side, the 4h arms' own short direction on BTC, ETH, SOL and XRP while BTC is in a confirmed bear, priced for Kraken futures and read against the bar and against record 47's book, its Kraken spot-margin pricing reported beside it; `ohlc-full` and the `derivatives-funding` set's rows to its last close, no `--window` and no `--as-of`), `s1-short-recent` (the same books scored on the returns after 2026-03-31, by month, with Kraken's own futures funding; `ohlc-rolling` as of a day, no `--window`; it has no rule, so its run is kept with `--reading`), `s1-hold-futures` (`s1-short-futures`' book with its short held: opened on BTC, ETH, SOL or XRP at the first short signal of a BTC bear that ends only after 30 consecutive 4-hour closes outside the confirmed-bear state, kept at its largest since, and covered at the bear's end, at a close above the highest of the 120 before it, or at the 120th close after the opening when that close is not below the opening one; priced for Kraken futures and read against the bar, against record 47's book and beside `s1-short-futures`' own figures; `ohlc-full` and the `derivatives-funding` set's rows to its last close, no `--window` and no `--as-of`), `s1-hold-recent` (that held book scored on the returns after 2026-03-31, by month, with Kraken's own futures funding and its exits by month; `ohlc-rolling` as of a day, no `--window`; it has no rule, so its run is kept with `--reading`), `r1-coin-ranking-checks` (the inputs of a daily ranking of Kraken's perpetual coins, checked before any return is computed: the length of the list of contracts it trades and of the list of USD pairs its model learns from, by quarter, and the contracts since removed; the listed days without a price or without a bar; the recorded cost of a listed coin over the 90 days before each quarter and at the hour of the trade, and the share of coin-days on which no trade may be made; the listed hours that Kraken's own funding covers; and the clock: by quarter, how many coins can be read and which of them have a daily close that does not stand nearest the price an hour after it, where more than half of the quarter's list must stand nearest it, and whether a list, a forecast or an order moves when all later data is changed; no return of the book or of any part of it; `--dataset kraken-usd-daily`, and the `kraken-futures-panel` set read by name, both whole, no `--window` and no `--as-of`; it has no rule, so its run is kept with `--reading`), `r1-coin-ranking` (the trial of that ranking: each day a linear model over 24 price and volume inputs of the coins' USD pairs forecasts the listed contracts, and at 01:00 UTC a seventh of the book is renewed, long the fifth it ranks highest and short the fifth it ranks lowest, 0.4 of NAV a side, over 2023-10-01 to 2026-03-31, every trade charged the fee and its own hour's recorded cost and every position its funding; it parks only where two daily averages each stand more than 1.645 standard errors above zero, the book's net return and what is left of it once the part that moves with the average listed coin is taken out, one slope a calendar year, and it rejects otherwise; beside them it prints, deciding nothing, the long and the short side, the years, price, fee, crossing cost and funding apart, the result at dearer costs, without funding receipts and without the best coin, the rank correlation of the forecasts with the five days after them, the worst day and coin-day, the largest fall, the turnover, two figures after tax, and `may_be_market_timing`, 1 where the second average does not stand that far above zero once each year's slope may also turn with the average coin's last 20 and 60 days; the checks above run first, and where one fails it prints that check's name alone and spends no trial; the same two sets, both whole, no `--window` and no `--as-of`), `p1-reprice` (record 47's book re-priced at a picked fee and spread and read against the bar it passed; `ohlc-full`, no window), `engine-cost-reading` (the engine's execution cost, a reading rather than a comparison: over the orders its maker-first ladder places at each 4-hourly cycle boundary on twelve pairs — ten EUR assets, ETH/BTC and SOL/BTC — two minutes after the boundary, at the best bid and ask, at the first two notional rungs, each joining the back of its level's queue and resting unchased for 15 minutes, filled whole by the captured book and trades or else crossing at the opposite touch: the share filled as a maker, the median time to fill, and a side's mean cost against the mid at the post with its 95 % interval — a fill at its own price plus the 0.0040 maker fee, a fallback at the opposite touch 15 minutes after the post plus the 0.0080 taker fee, one whose touch is stale or one-sided counted unpriced — with the share of the priced fallbacks larger than their touch and the share the trades partly met, per pair, side, size and month and over the span, and the cost blended over the ten EUR legs, against the registered 0.006 a side; a frozen l2-ladder set, whole — `--dataset l2-ladder-<stamp>`, its day files named by its own manifest, no `--window` and no `--as-of`; it has no rule, so its run is kept with `--reading`), `c3-onchain-reading` (C3's on-chain reading, a reading rather than a comparison: after a day whose BTC on-chain valuation — MVRV, MVRV-Z, the adjusted SOPR or the short-term holders' share of the supply, each day's value first read at the close that ends the day after it — lies in the lowest or highest tenth of its own history to that day, once that history holds 365 values, each of the ten EUR assets' log return and summed simple returns over the next 7 and 30 daily closes, against the other days, split by whether the A1 sleeve holds the asset or holds it flat, per asset and pooled, with stationary-bootstrap bounds at the Bonferroni percentiles over its 32 cells, from 10,000 resamples; MVRV, MVRV-Z and the adjusted SOPR hold no value on a day whose price is not a number above 0; a frozen btc-onchain snapshot, whole — `--dataset btc-onchain-<stamp>` — and the `ohlc-full` set's ten daily series, read by name and whole, no `--window` and no `--as-of`; it has no rule, so its run is kept with `--reading`), `c3-asopr-reentry` (the cross-frequency system's weekly trend sleeve on daily closes against the same sleeve with a re-entry: each asset the sleeve holds flat at a daily close, after a day whose adjusted SOPR lies in the lowest tenth of its own history to that day, is bought at the size the sleeve's own weights and volatility target give a book long in every asset, and held 7 daily closes from the last such close unless the sleeve itself turns long; both books charged 0.006 a side on their own turnover; a frozen btc-onchain snapshot, whole — `--dataset btc-onchain-<stamp>` — and the `ohlc-full` set's ten daily series, read by name and whole, no `--window` and no `--as-of`), `c3-asopr-reentry-preflight` (that comparison's instrument check: the sleeve's own figures and kill bar and the re-entry's events and positions, no return of the book that re-enters; it has no rule, so its run is kept with `--reading`), `tier6-33` … `tier6-69` (26 subjects, one per registered record: the record's own build run twice, at Kraken's sixth-tier spot fee as a maker and as a taker, a record whose fee blends the two at its own blend as the maker, and a record whose one fee is a futures taker's once, as a taker; futures at its sixth-tier taker fee, the spread allowance and every other cost as registered, each incumbent and benchmark read at the same fee; it refuses a window, an as-of and a price set holding a bar from 2026-04-01 on; it has no rule, so its run is kept with `--reading`), `tier6-17` … `tier6-42` (23 subjects, the registered records 17–32 and 36–42 whose rebuild one combination of declared candidates reproduced at the registered cost, or several that also agree in every stored figure at both fees below, the first of them built: that rebuild run twice, at Kraken's sixth-tier spot fee as a maker and as a taker, the spread allowance and the short carry as registered, each benchmark and incumbent at the same fee; it refuses a window, an as-of and a price set holding a bar from 2026-04-01 on; it has no rule, so its run is kept with `--reading`), `tier6-35` (registered record 35 read at Tier 6 through the rebuild two combinations of declared candidates reproduce at the registered cost, its stored mean sleeve weight compared at three places, the two agreeing in every stored figure at both fees below, the first built: that rebuild run twice, at Kraken's sixth-tier spot fee as a maker and as a taker, the spread allowance as registered, its incumbent and benchmark at the same fee; it refuses a window, an as-of and a price set holding a bar from 2026-04-01 on; it has no rule, so its run is kept with `--reading`), `m1-funding-read` (what a book long the Kraken perpetuals with the lowest funding and short those with the highest, ranked on a month of funding and rebalanced weekly from 2023-11 to 2026-03, received in funding and paid to trade, from the frozen panel's contracts, recorded cost and funding and the hourly set's recorded cost of a 10,000 USD order, no price file opened; it reports which of four fixed lines the result stands on; it refuses a window, an as-of, a set named by a path's spelling, a file it cannot read and, under the panel's own name, a file whose bytes are not the pinned ones; it has no rule, so its run is kept with `--reading`), `m2-sign-60d` (the first try of the perpetuals' family of coins against BTC as a slow trend: at 00:00 UTC on days 1, 8, 15 and 22 of each month, long every listed Kraken perpetual whose close rose more than BTC's over the 60 days before and short every one whose close rose less, 5 % of the book a name, the larger side scaled down to equal dollars, BTC not held and nothing held in a month whose list is under 10, from the frozen panel's contracts, recorded cost and funding and the hourly set's trade candles, mark candles and recorded cost of a 10,000 USD order; it reports the five lines a try is read against, the same under stress, the parts of the result by year, what was traded and the decisions' counts; its rule parks a result ahead on all five lines and rejects any other; it refuses a window, an as-of and a set named by a path's spelling; every run of it is a trial, kept with `--register`) or `m2-hedge-30d` (the second try of the perpetuals' family of coins against BTC as a slow trend: every 168 hours from the first month start that has a list, and at the first hour of a month whose list is under 10, long every listed Kraken perpetual whose close rose more than BTC's over the 720 hours before and short every one whose close rose less, one Nth of the book a coin, N the listed coins still open that have both closes, with one BTC position equal and opposite to the coins' net, and nothing held where the month's list is under 10 or lacks BTC, from the frozen panel's contracts, recorded cost and funding and the hourly set's trade candles, mark candles and recorded cost of a 10,000 USD order; it reports the five lines a try is read against, the same under stress, the parts of the result by year for the coins and for BTC, BTC's own net beside the line that leaves out the best contract, what was traded and the decisions' counts; its rule parks a result ahead on all five lines and rejects any other; it refuses a window and an as-of; every run of it is a trial, kept with `--register`). |
| `--dataset <DIR>` | Dataset directory name under the repo's `data/` root: a frozen set, e.g. `ohlc-full`, or the rolling canonical `ohlc-rolling`, which requires `--as-of`; a path's spelling of the directory, such as `ohlc-full/` or `./ohlc-full`, is refused. |
| `--window START END` | Restrict every series to the inclusive ISO-8601 range. Default: full history. |
| `--as-of <YYYY-MM-DD>` | Read the rolling canonical as of this UTC day: required for `ohlc-rolling`, refused for a frozen dataset. Each series is read from the base and every day file the index lists for it up to that day, each file checked against its index line, and the record's `datasets` block carries that day's index line and its sha256. |
| `--accept-holes` | Read the rolling canonical across a day it records as a hole inside the window read, leaving that day out and printing it; without it such a read is refused, naming the pair and the day. Refused for a frozen dataset. |
| `--register` | Append the result to the trial registry as a trial whose verdict is the subject's rule, computed from the metrics, and whose seeds are the subject's declared ones; the report then carries that verdict. A run whose rule gives no verdict is kept as a reading in the ledger instead, its outcome the subject's stop, and spends no trial. The run's first line goes to the clone's trial-attempts log, `.local/trial-attempts.jsonl` in the main checkout, before the fit, and its last before the print, so a run whose branch never merges still counts. Omitted, the command only reports, for a subject with no rule: a plain eval of a subject with a rule is refused, since every run of it is a trial. Refused for a subject with no rule; from a tree with uncommitted changes, tracked or untracked: the tree is read before the fit and again after it, and the record names the code by that commit; and for an absent, unlisted or damaged log. |
| `--reading` | Append the result to the readings ledger as a reading — the run of a subject with no rule, kept without spending a trial — under the same checks as `--register`: the clean tree before and after the fit, the spec's sha256, the declared metric keys and the comparator. Refused with `--register`, for a subject with a rule, whose run is a trial or a stop `--register` keeps, and with `--verdict`, since a reading stores none. |
| `--iteration <S>` | Iteration label of the run. Required with `--register` and with `--reading`. |
| `--family <S>` | Trial family this run belongs to. Required with `--register`, and must equal the family the subject declares, which must be in a bucket of `cli/registry/budget.py`. |
| `--spec-hash <S>` | Optional with `--register` or `--reading`: the command records the sha256 of the spec the subject declares, read at the clean commit, and a hash given here must equal it. |
| `--verdict {adopt,reject,park}` | Optional with `--register`: the command records the verdict the subject's rule computes, and a verdict given here must equal it — on a run the rule gives no verdict on, it is refused and nothing is kept. Refused with `--reading`. |
| `--comparator-trial <N>` | The trial this run compares against, stored in the record. Required with `--register` or `--reading` for a subject that declares an incumbent, and refused for one that does not; N must be a trial whose recorded subject is that incumbent, or a legacy record the incumbent reproduces (`LEGACY_INCUMBENTS` in `cli/research/subjects.py`). |
| `--n-trials <N>` | Trials in this family **including** this one. Required with `--register`, and must equal the count the subject declares, which must cover the family's records, this run and its attempts that never landed; frozen once a record of the subject has landed, when a further trial declares a new subject. |
| `--variant <S>` | Variant label within the family. |
| `--notes <S>` | Free-text notes stored with the record. |
| `--registry <PATH>` | Registry file to append to. Defaults to the committed `docs/reference/trial-registry.jsonl`. A run with a rule writes its attempt to the clone's trial-attempts log whatever file this names, so a run whose record lands in another file counts against its family and bucket as an attempt that never landed until a later run into the committed registry, with the same subject, arguments and spec file, returns its numbers and verdict and absorbs it — at the count the first run declared, since a raise that moves the numbers leaves both counting — and where the first run took a bucket's last trial, that later run is refused before its fit. |
| `--ledger <PATH>` | Readings ledger to append to, by `--reading` or by a `--register` run whose rule gives no verdict. Defaults to the committed `docs/reference/reading-ledger.jsonl`. |

The report names the metrics, the observed dataset block, and whether the dataset's own freeze record vouched for the bytes read (a dataset with no `manifest.json` reports as inert — nothing cross-checked the bytes — save the rolling canonical, which reports `chained` with its as-of day and line, every file the run read checked against its index). Exits **1** on every refusal, naming its cause; a `--register` or `--reading` run is refused before a single read for everything that needs no data. A run whose rule gives no verdict is kept as a reading and exits **0**. The bucket budgets in `cli/registry/budget.py` refuse a trial past them, before its fit and again after its print, on a count that sees what another session began, ended or landed during the fit. Every append then prints the replay case to run before each push that carries the line.

`attempts-init` creates this clone's trial-attempts log, `.local/trial-attempts.jsonl` in the main checkout — one file for every worktree of the clone — once: it refuses a path that already exists, empty or not, and prints the row the new log's id takes, `<log id> <host>`, to add to `docs/reference/trial-attempt-logs.txt` by PR. Exits **1** on a refusal, else **0**.

### `zcrypto tick`<a name="zcrypto-tick"></a>

Derives bars from the captured trade tape — the only fine-cadence source whose reach does not expire — and publishes them as one Parquet final per pair per UTC day (with a `.sha256` sidecar, written before the publishing rename).

```bash
zcrypto tick materialize <PRIMARY_ROOT> <OUT_ROOT> --reconciled-root <PATH> [OPTIONS]
```

| Argument / Option | Description |
| -- | -- |
| `PRIMARY_ROOT` | The primary (raw) canonical trade archive, laid out `BASE/QUOTE/trades/YYYY/MM/DD/HH.parquet`. |
| `OUT_ROOT` | Dataset root the daily finals are published into, as `BASE/QUOTE/YYYY/MM/DD.parquet`. |
| `--reconciled-root <PATH>` | The healed overlay, read first. **Required** — an optional overlay is one forgotten flag away from publishing the un-healed stream. |
| `--settle-hours <N>` | Hours past a day's end before it may be published (default `26`). |
| `--rescan-days <N>` | Trailing settled days re-attempted, so a late-healed day is still picked up (default `3`). |

The sweep publishes each settled day whose tape is measurably heal-complete (per-pair `trade_id` contiguity — an absent hour means a quiet hour, not a hole), skips days that already have a final, and isolates a failing day into the error list rather than aborting the pair. One line reports `days_written`, `days_skipped`, `days_unsettled`, `days_unhealed`, `days_gap` (settled, unpublished days that have fallen outside the re-scan window — permanent gaps), `rows`, and `errors`; each failure is then named on stderr as `pair`, day and message. Exits **1** if any day failed, else **0**.

A run against a fresh archive reports `days_unsettled` for its newest day (or two) and publishes nothing for it — that is the settle gate working, not a failure. The live-edge day is likewise held back until a later segment exists to prove its tail is not truncated.

### `zcrypto snapshot`<a name="zcrypto-snapshot"></a>

The reference-data sweep's automated half: re-fetches Kraken's public `Assets` and `AssetPairs` endpoints, archives the raw snapshot, renders the register's tables from it, and refuses on an identity change in a selected pair.

```bash
zcrypto snapshot sweep [OPTIONS]
```

| Option | Description |
| -- | -- |
| `--snapshots-dir <PATH>` | Where the raw snapshot is archived, as `kraken-refdata-<UTC stamp>.json` (default `data/snapshots`). |

Every fetch precedes the write, so a transport failure leaves no snapshot behind. The run prints the snapshot it judged, then `REFUSALS:` — a selected pair gone, no longer `online`, or renamed — and `ANNOUNCED DELISTINGS:` with each one's dates, then the rendered tables for the diff against the committed register. An announced delisting is reported and does not fail the run; a refusal exits `1`, with the snapshot already archived as the evidence.

### `zcrypto tax`<a name="zcrypto-tax"></a>

Tax bookkeeping: one window of Kraken's ledger and trades CSV exports mapped onto Blockpit's manual-import rows, with a provenance file beside them.

```bash
zcrypto tax blockpit --ledgers <PATH> --trades <PATH> --out <PATH> [--after <PATH>]
```

| Option | Description |
| -- | -- |
| `--ledgers <PATH>` | Kraken's ledger CSV export for the window, read by header name. |
| `--trades <PATH>` | Kraken's trades CSV export for the same window: a one-leg trade's pair, the position a margin row belongs to, and the cross-check that both files describe the same activity. |
| `--out <PATH>` | The import file to write, in the template's columns; its provenance is written beside it as `<PATH>.provenance.json`. Neither file may exist beforehand. |
| `--after <PATH>` | The window before's provenance file: this window's opening balances must equal its closing ones, and this ledger must start after it. Absent, every opening balance must be zero — the first window. |

A row it cannot map, a balance that does not chain, a movement the output does not carry, or a window that does not follow the one before refuses the run: each refusal is printed, nothing is written, and the exit is `1`, as it is for an input it cannot read. Exit `0` prints the rows per label and the closing balances; a usage error, such as an option missing, exits `2`. The provenance carries the sha256 of both inputs and of the output, the per-label sums, the opening and closing balances, each margin position's ledger rows and the previous window's provenance hash. Read-only on its inputs, offline, and holding no key.

### `zcrypto vintage`<a name="zcrypto-vintage"></a>

The vintage record: every byte the free on-chain and sentiment sources serve (Coin Metrics Community, alternative.me's Fear & Greed, mempool.space and BGeometrics' SOPR family), recorded twice a day so each later restatement is a measured diff, and the versions table derived from it. On the ops node the `zcrypto-vintage-record` timer runs `record` at 07:37 and 19:37 UTC, and `derive` follows each run.

```bash
zcrypto vintage record --data-dir <PATH> --textfile <PATH> --clock-prom <PATH> [--bgeometrics-key-stdin] [--source <ID> ...]
zcrypto vintage verify --root <PATH> [--custody] [--newest <N> --slice <K> --slices <M>]
zcrypto vintage derive --record <PATH> --table <PATH> [--textfile <PATH>] [--through <STAMP>]
```

| Command | What it does |
| -- | -- |
| `record` | Fetches every source in the pinned fetch table (or only the `--source` ids named, the rest recorded as not selected), publishes the tick as one immutable directory under `<data-dir>/record/` by one rename, writes the gauges to `--textfile` and re-verifies the record. `--bgeometrics-key-stdin` reads the BGeometrics key from stdin; without it the keyed sources read `no credential`. Exits **0** when every source is ok, the gauges written and the re-verify clean, **1** when a tick was published with any of those not, **2** when nothing was published. |
| `verify` | Reads a copy of the record: its `prev` chain, each body against its tick's `tick.json`, and the files the ticks hold. `--newest`, `--slice` and `--slices`, given together, re-hash the bodies of the newest N ticks and of one slice of the rest; `--custody` reads the copy as the only custody of an acknowledged fork's tick off the chain, so such a tick missing from it is a `missing tick` break (a tick marked lost, a note), where a read without it passes over the tick; every read of the NAS copy takes it. Logs each break, then one `vintage verify complete …` line naming the head tick and its `tick.json` sha256. Read-only. Exits **0** clean, **1** on any break, **2** on a usage error, such as `--newest`, `--slice` and `--slices` not given together. |
| `derive` | Builds the versions table from a copy of the record, read-only: one part and one head per tick on its chain after the table's head, under the table's lock. `--through <STAMP>` rebuilds along the chain ending at that tick into a table root holding nothing but the lockfile. Exits **0** when the table reaches the record's head, **1** otherwise. |

### `zcrypto onchain`<a name="zcrypto-onchain"></a>

BTC's on-chain valuation series, computed by a pinned, unmodified BRK beside our own Bitcoin Core node and written once per UTC day into a vintage chain: a base through its first day, then one day file and one index line per day, each line the sha256 of the one before it, nothing rewritten. On the ops node the `zcrypto-onchain-write` timer runs `write` hourly at `:17`; `freeze` cuts a snapshot from the chain for a reading, and `crosscheck` compares that snapshot with Coin Metrics.

```bash
zcrypto onchain write --chain-root <PATH> --bitview <URL> --brk-commit <SHA> --bitview-image <ID> --bitcoind-image <ID>
zcrypto onchain verify --chain <PATH> [--as-of <YYYY-MM-DD>]
zcrypto onchain freeze --chain <PATH> --as-of <YYYY-MM-DD> --out <PATH>
zcrypto onchain crosscheck --snapshot <PATH> --versions <PATH> --generation <N> --head <SHA256>
```

| Command | What it does |
| -- | -- |
| `write` | Writes the base when the chain is empty and the index has reached the node's tip, else each UTC day closed by a later day's block and 12 blocks deep since the chain's head, under the chain's lock; each run first re-reads the newest 30 days' lines and files and the block hash each records, and a block that hashes otherwise stops it, a reorg past the depth. Ends with `onchain write complete …` or `onchain write stopped … reason=…`. Exits **0** complete, **1** stopped. |
| `verify` | Walks the chain from its base to the as-of line, re-hashes every file each line lists, and names that line, its sha256 and the days the chain holds through it. Read-only. Exits **0** verified, **1** refused. |
| `freeze` | Verifies the chain through the as-of line, then writes every day it holds through that line as one parquet, `BTC/onchain.parquet`, and, last, a manifest naming the line, its BRK commit and its image ids, into a directory it makes. Exits **0** written, **1** refused. |
| `crosscheck` | Compares the snapshot with Coin Metrics day by day, read from the vintage versions table through the given head: the snapshot's MVRV at Coin Metrics' price against `CapMVRVCur`, its price against `PriceUSD` and its supply against `SplyCur`. Logs each year's, all days' and the tolerance span's distributions. Exits **1** where the span holds no day the MVRV ratio compares, breaches the tolerance or holds a day the snapshot leaves out, each reason its own ERROR line, else **0**. |

| Option | Description |
| -- | -- |
| `--chain-root <PATH>` | `write`: an existing directory; a run makes the chain's own directory in it when absent. |
| `--bitview <URL>` | `write`: the pinned BRK's address on the on-chain project's network. |
| `--brk-commit <SHA>` | `write`: the pinned BRK commit, 40 lowercase hex; the chain's directory is named for its first 12 characters, `btc-brk<12 hex>-g<generation>`. |
| `--bitview-image <ID>`, `--bitcoind-image <ID>` | `write`: the local image ids of the running BRK container and Bitcoin Core node, recorded in each line written. |
| `--chain <PATH>` | `verify`, `freeze`: the chain's own directory under the chain root. |
| `--as-of <YYYY-MM-DD>` | `verify`: the day of the line to verify the chain through, its head's when omitted. `freeze`: the day of the line to freeze the chain at; a day after its head is refused. |
| `--out <PATH>` | `freeze`: the snapshot's directory, which the run makes; one that exists is refused. |
| `--snapshot <PATH>` | `crosscheck`: the frozen snapshot's directory, read as any frozen set. |
| `--versions <PATH>`, `--generation <N>` | `crosscheck`: the vintage versions table's root and its generation. |
| `--head <SHA256>` | `crosscheck`: the sha256 of the head the versions are read through, as of its latest row: 64 lowercase hex characters. |

## Configuration<a name="configuration"></a>

`zcrypto` reads configuration from **`zcrypto.toml`** in the current working directory (the repo root when running from the checkout). The file is committed with working defaults.

### `[zcrypto]`: dataset paths<a name="zcrypto-dataset-paths"></a>

```toml
[zcrypto]
data_dir = "data"                  # compiled dataset directory
nfs_mount_dir = "/mnt/zhao-crypto"  # NAS mount root: the hot/ fetch source and the custody sets (kraken-ohlcvt-updates, ...) derive from it
```

`data_dir` resolves via **config → error**: unset in `zcrypto.toml`, the resolver refuses with the remedy `set [zcrypto].data_dir in zcrypto.toml`. `nfs_mount_dir` instead has a built-in default (`/mnt/zhao-crypto`, aligned across the workstation and ops so one committed value serves both), so it always resolves; override it in `zcrypto.toml` only if a node mounts the NAS elsewhere.

### `[zcrypto.engine]`: shadow-engine settings<a name="zcryptoengine-shadow-engine-settings"></a>

Optional table tuning the `zcrypto engine` shadow node. Every key has a built-in default living **in code** — the committed `zcrypto.toml` does not set any of them; add a key only to override it. Unknown keys are rejected.

| Key | Default | Meaning |
| -- | -- | -- |
| `store_dir` | `data/engine-store` | The live price store: a per-pair × grid Parquet mirror of the canonical dataset, kept warm by REST gap-fills. |
| `journal_dir` | `data/engine-journal` | The cycle journal root: per-day success records, failed-cycle sidecars, input snapshots, and `orders.jsonl`. |
| `shadow_nav_eur` | `1000.0` | The shadow book's NAV; an intended order's notional is `Δtarget × shadow_nav_eur`. |
| `exec_enabled` | `false` | Attach the Kraken execution client to the node. Keep `false` off the VPS — the trade key is IP-bound, so local runs are keyless. |
| `exec_armed` | `false` | The config half of the two arming keys: the engine may submit only when this is true AND the arm file is present. `engine exec-status` names the missing one. |
| `exec_max_plan_notional_eur` | `100.0` | The total-notional cap a probe plan may carry — the blast-radius bound. |
| `settle_delay_secs` | `90` | Seconds after each 4h boundary before the cycle's first store refresh, letting the venue commit the boundary candle. |
| `tracking_band_bps` | *(unset)* | The band, in bps of NAV, the engine's own weekly tracking error may not exceed. At every 4h boundary the most recently closed ISO week is re-derived from the journal — what its cycles targeted against what its fills say it held — and a mean drift beyond the band latches the execution kill switch. **Unset ships it disarmed**: with no band nothing can be exceeded. |
