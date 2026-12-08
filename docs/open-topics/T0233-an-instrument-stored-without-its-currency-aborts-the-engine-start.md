---
status: open
ripe_when: 'a date: 2026-12-08, ripe on registration; check: `date -u +%F` reads 2026-12-08 or later'
---

# An instrument stored without its currency aborts the engine start

## Context — what

One stored instrument that names a currency with no `trader-SHADOW-001:currencies:<code>` key aborts every engine start with `RuntimeError: Failed to load persistent cache: failed to load Redis cache data: failed to restore Redis cache key 'trader-SHADOW-001:instruments:VERONA/USD.KRAKEN': Failed to convert value to target type: Unknown currency: VERONA`, until the store is cleared by [the prefix-wide form](../../infra/runbooks/engine-procedures.md#engine-clear-stored-account-prefix-wide). This topic is the durable fix: a store holding such a record must not stop a start.

## Why this matters

On `2.0.0rc11.dev20261201` one record the load cannot decode fails the whole load — the rc9 build logged and skipped it — and the engine restarts into the same store (compose `restart: unless-stopped`, the unit's `Restart=always`), so the failure is a crash loop until the store is cleared. The only admitted remedy, the prefix-wide clear, needs a flat book: with a position open the engine stays down until the owner rules. And the store reaches this shape with no operator act — one write dropped on a connection cut is enough — so any start can meet it, an unplanned one included.

## Findings so far

A read-only trace reproduced the abort offline on this wheel with the repo's restart harness, a local Valkey and the Kraken loopback, no venue reached; its reports are in the main checkout's `.local/gonogo/spec00175/verona-brief/`, the design in `verona-design.md` and its adversarial review in `verona-verify_mechanism.md`. Upstream citations are at the pinned source, `0bc0c210c0`.

- **The mechanism.** The cache stores an instrument's currencies before the instrument, but the currency write is fire-and-forget and the instrument write synchronous (`crates/infrastructure/src/redis/cache.rs:2282-2285`, `:1789-1825`); a write lost to a broken connection is logged as `broken pipe` and discarded, never retried (`cache.rs:997-1003`, `:1413-1429`). A cut between the two leaves an instrument whose currency was never stored, and the in-memory map already holds the code, so nothing writes it again in that process (`crates/common/src/cache/mod.rs:3272-3284`). That such a cut was the production trigger is UNVERIFIED.
- **The engine writes between orders.** The Kraken data client re-reads the listing every 60 s and caches each new or changed instrument of every Kraken pair, not the basket alone (`crates/adapters/kraken/src/data/mod.rs:53-58`).
- **Only a code new to the wheel aborts the load.** Every currency of `cli/engine/store.py`'s `BASKET` is registered when the wheel is imported, and VERONA is not.
- **Upstream has no fix** at its develop tip of 2026-12-08; `3e28a4d97b53` (2026-12-07) adds key-to-record checks on the load and nothing that ties an instrument to a stored currency.
- **Weighed and ranked below (c1):** a start guard that deletes or refuses orphan keys — an irreversible write on every start, and deleting an instrument a stored position names fails the start the other way (`redis/queries.rs:1769-1775`); a basket-only data client — no config lever, so an upstream feature under (d); `load_cache=False` and `flush_on_start=True` — each gives up the restore of orders and positions.

## Suggested next steps

- **(c1), the recommended fix — spec 00176, its plan and `zcrypto-plan-review`.** Before the build, the engine reads the store for every currency code a stored record names that has no currency key and fails a strict registry lookup (`Currency.from_str(code, strict=True)`: the non-strict call reports an unknown code as known), and registers each as the adapter mints it, `Currency(code, 8, 0, code, CurrencyType.CRYPTO)`. The load then decodes the record, and the connect re-publishes the instrument and stores the missing currency itself: measured offline, the store heals on that first start. It writes and deletes nothing, so order and position restore is untouched. The adversarial review's amendments, each settled in the spec:
  - R1: the hook goes in a function both `cli/engine/command.py`'s `run` and `tests/cache_restart_child.py` call — the harness calls `build_shadow_node` and `node.run()` directly (`tests/cache_restart_child.py:356`, `:361`), so a hook in `run` alone survives `infra/scripts/mutate-probe.sh`; not inside `build_shadow_node`, which promises no network.
  - R2: the codes are read from every instrument variant — the Kraken listing also caches xStocks as `TokenizedAsset`, which carries the same `base_currency` and `quote_currency`.
  - R3: accounts are covered, or named out of scope with a fallback that refuses and names the key — an account's currencies go through the same fire-and-forget write, an account that cannot decode fails the load the same way, and an account key is a LIST, which a GET-based scan does not read.
  - R4: the scan carries the node's own retry budget, ten retries under five-second timeouts, for the cold start that races the proxy, and fails open on any exception, so a defect in it never blocks a healthy store's start.
  - R5: the fix is removed only after a scan of the production store reads zero orphans — a delisted pair is never re-published, so its orphan never heals by itself.
  - Each code it registers is logged at WARNING or above: an orphan is a lost write's footprint, and a silent heal hides it.
  - Proof: the offline sequence as a committed case in `tests/test_cache_restart.py` — without the fix the second start fails with the exact string, with it the errors read `[]` and the currency key is back — and `mutate-probe.sh` reporting KILLED with the register call dropped. With a position open the fix is read from the code only; the case should carry one.
  - An alternative the review raised, UNTESTED: a start that fails on `Unknown currency: <code>` records the code in the state directory and re-raises, and every start registers the recorded codes first — every record type covered and no store read, at one failed start per new code, coupled to the library's error text.
- **(e) The interim rule until (c1) ships — `zcrypto-marco`'s.** Before every planned engine restart or converge, its host's reboots included, a read-only scan of the store for orphan records; an orphan found holds the restart until the prefix-wide clear, on a flat book. It misses an unplanned restart, and with a position open there is no admitted remedy: a single-key orphan delete, copy-aside first and refused while a stored order or position names the instrument, would close that gap. Neither the scan nor that delete is written.
- **(d) The upstream issue — the owner's to file.** Ask that the Redis backing store an instrument's currencies in the same atomic write as the instrument, as it already does for DeFi token currencies (`write_token_instrument`, `cache.rs:1795-1824`), and that a pipeline lost to a broken connection be replayed after the reconnect. The reproduction needs only the library, a local Valkey, `CLIENT KILL` and a listing change, so no repo content goes into it. No patched wheel is carried: each would take its own build and adapter-verification record, re-applied at every bump.
- **(g) The runbook corrections, on the spec's branch:**
  - `infra/runbooks/cache.md`'s `zcrypto-cache-proxy-no-engine-session` *What it means*: "The engine writes to the cache only around an order" is false on this wheel, since the listing refresh writes whenever a listing changes, and the paragraph's conclusion that the page stands until the next order goes with it.
  - `infra/runbooks/cache.md#zcrypto-engine-cache-write-failed`: what a lost write leads to once (c1) ships — an orphaned record the next start heals, (c1)'s WARNING line naming the code — and, where the spec leaves a start that can still abort (R3's accounts, R4's fail-open scan), that case with its remedy as the spec settles it.
  - `infra/runbooks/engine-procedures.md#rung-2-after-a-restart` item 3 calls an `Unknown currency: XDG` account line known and harmless; on this wheel the adapter reports XDG as DOGE (`tests/test_cache_restart.py`'s `_DOGE` fixture) and an account that cannot decode stops the start. Whether that item still applies is unread.
  - The boot greps in `infra/runbooks/engine-procedures.md` add `Failed to load persistent cache`, so a start that aborted on the load is named.
