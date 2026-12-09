---
status: resolved
---

# An instrument stored without its currency aborts the engine start

## Context — what

One stored instrument that names a currency with no `trader-SHADOW-001:currencies:<code>` key aborts every engine start with `RuntimeError: Failed to load persistent cache: failed to load Redis cache data: failed to restore Redis cache key 'trader-SHADOW-001:instruments:VERONA/USD.KRAKEN': Failed to convert value to target type: Unknown currency: VERONA`, until the store is cleared by [the prefix-wide form](../../../infra/runbooks/engine-procedures.md#engine-clear-stored-account-prefix-wide). This topic is the durable fix: a store holding such a record must not stop a start.

## Why this matters

On `2.0.0rc11.dev20261201` one record the load cannot decode fails the whole load — the rc9 build logged and skipped it — and the engine restarts into the same store (compose `restart: unless-stopped`, the unit's `Restart=always`), so the failure is a crash loop until the store is cleared. The only admitted remedy, the prefix-wide clear, needs a flat book: with a position open the engine stays down until the owner rules. And the store reaches this shape with no operator act — one write dropped on a connection cut is enough — so any start can meet it, an unplanned one included.

## Findings so far

A read-only trace reproduced the abort offline on this wheel with the repo's restart harness, a local Valkey and the Kraken loopback, no venue reached; its reports are in the main checkout's `.local/gonogo/spec00175/verona-brief/`, the design in `verona-design.md` and its adversarial review in `verona-verify_mechanism.md`. Upstream citations are at the pinned source, `0bc0c210c0`.

- **The mechanism.** The cache stores an instrument's currencies before the instrument, but the currency write is fire-and-forget and the instrument write synchronous (`crates/infrastructure/src/redis/cache.rs:2282-2285`, `:1789-1825`); a write lost to a broken connection is logged as `broken pipe` and discarded, never retried (`cache.rs:997-1003`, `:1413-1429`). A cut between the two leaves an instrument whose currency was never stored, and the in-memory map already holds the code, so nothing writes it again in that process (`crates/common/src/cache/mod.rs:3272-3284`). That such a cut was the production trigger is UNVERIFIED.
- **The engine writes between orders.** The Kraken data client re-reads the listing every 60 s and caches each new or changed instrument of every Kraken pair, not the basket alone (`crates/adapters/kraken/src/data/mod.rs:53-58`).
- **Only a code new to the wheel aborts the load.** Every currency of `cli/engine/store.py`'s `BASKET` is registered when the wheel is imported, and VERONA is not.
- **Upstream has no fix** at its develop tip of 2026-12-08; `3e28a4d97b53` (2026-12-07) adds key-to-record checks on the load and nothing that ties an instrument to a stored currency.
- **Weighed and ranked below (c1):** a start guard that deletes or refuses orphan keys — an irreversible write on every start, and deleting an instrument a stored position names fails the start the other way (`redis/queries.rs:1769-1775`); a basket-only data client — no config lever, so an upstream feature under (d); `load_cache=False` and `flush_on_start=True` — each gives up the restore of orders and positions.

## Resolution

Resolved by (c1), the topic's recommended fix, through spec `docs/specs/00176-orphan-currency-load-design.md` and plan `docs/plans/00176-orphan-currency-load.md`, the commits of `feat/00176-orphan-currency` after `e37e07c7b`: `engine run` and the restart harness's child call `cli/engine/orphans.py`'s `register_orphan_currencies` before the node is built, which reads the store's instrument and account records and registers each code a record names that has no currency key and the wheel does not know, as the adapter mints it, logging each at WARNING; it opens the backing's own configuration, retries on its budget and fails open (spec D1 to D6). Three loopback cases in `tests/test_cache_restart.py` lose the currency keys of a pair, a tokenized asset and the account, of the account alone, and of a pair with a position open on it: the start without the scan fails with the library's `Unknown currency: <code>`, on the account's own key where the account alone lost its key, and the start with it loads, restores the position and writes each key back as the adapter first wrote it. `infra/scripts/cache-prefix-clear.py orphans` reads the production store, writing nothing (spec D7), and `infra/runbooks/cache.md` and `infra/runbooks/engine-procedures.md` carry (g), the topic's runbook corrections. The image's rollout is the fleet's concern, and so is (e), the read before a planned restart until the engine runs the image, which lasts only until that converge. R5, the scan's removal once the library writes a record's currencies in the record's own write and the production read prints `orphans 0, not read 0`, is `docs/open-topics/T0234-remove-the-orphan-currency-scan-once-the-library-writes-currencies-with-the-instrument.md`, whose first suggested step is (d), the upstream issue, the owner's to file.

What the spec's readings of 2026-12-08 and 2026-12-09 on the installed wheel corrected in the topic's suggested next steps, which this close removes:

- R3, "accounts are covered, or named out of scope with a fallback that refuses and names the key": they are covered, not out of scope. An account row naming a code the store lost fails the whole load, `failed to restore Redis cache key 'trader-SHADOW-001:accounts:KRAKEN-001'`, which a case asserts, and the scan reads every row of the list.
- A stored order or position names no currency its instrument does not, so neither is read; a case asserts it.
- The proof's "with a position open the fix is read from the code only" no longer holds: a case restores an `EXTERNAL` position over a scanned start.
- `#rung-2-after-a-restart` item 3's `Unknown currency: XDG` line is retired: this wheel carries DOGE as `DOGE` across restarts, and an account that cannot decode stops the start.
