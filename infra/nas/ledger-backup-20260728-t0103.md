# Ledger backup record — the 2026-07-28 copy left inside the overlay (T0103)

The durable record of `reconcile-ledger.jsonl.bak-t0103`, a hand-placed copy of the reconcile ledger that sat inside the replicated `capture-reconciled/` overlay, on `zcrypto-ops` and in the NAS custody copy, from 2026-07-28 until its removal, against the backup rule in `README.md` beside this file. Iter-214's plan review found it on 2026-11-27.

## What it held

- 48 lines, 13719 bytes, sha256 `19625b08620c4ca2cc7710eb8b39982e5e93cfa5dab9f96ea2317ff8192e1833`, mtime 2026-07-28T16:15:23Z; the ops copy (`/var/lib/zcrypto-ops/capture-reconciled/`, `zcrypto-data` 0664) and the NAS copy (`/volume1/ZhaoCrypto/capture-reconciled/`) byte-identical, read 2026-11-29.
- A byte-for-byte prefix of the live ledger, read 2026-11-29 (602 lines, 236647 bytes, sha256 `ecb7c3c62005e4fced0b9c3bdc8e808dc3b52a02d424098eafdef28c034fe5b4`): its 48 lines are the ledger's lines 1 to 48, none differing.
- The ledger's line 49 is T0103's counter-neutral `correction` record, `at` 2026-07-29T00:00:00+00:00, `overstatement_s` 2228.581124, `measured_actually_healed_s` 82.955463, `of_claimed_s` 2311.536587. The file is the ledger as it stood before that append, and it holds no record the ledger does not.

## Why it went

Its 48 lines live on in the ledger, and inside the overlay every consumer replicated it. The pull into custody carries no `--delete`, so each copy went by hand. Asked 2026-11-29T13:12:24Z, the owner's answer by 13:13:32Z, verbatim: "Remove both, record it (Recommended)", the option reading "As the July backup went: commit a record under infra/nas/ first, then remove the ops copy with scan-cache.json in the same act (one slow cycle), and the NAS copy as your explicit exception to nas.md rule 3, re-verifying both trees match." Rule 3 of `infra/runbooks/nas.md` forbids a deletion under `/volume1/ZhaoCrypto`; this removal is the owner's exception to it, for this one file.

## Removal record

Before the removal, 2026-11-29: each overlay tree held 2301 files, its root `reconcile-ledger.jsonl`, `reconcile-ledger.jsonl.bak-t0103` and `scan-cache.json`.

- 13:19:10Z on `zcrypto-ops`, the archive-pull unit inactive and its next tick 13:42Z: the backup's sha256 read again as `19625b08…`, then the file removed together with `scan-cache.json`, the act the backup rule asks of a change to the overlay.
- 13:19:21Z on the NAS: its sha256 read again as the same, then the file removed.
- The 13:42Z cycle, 13:42:18Z to 13:43:07Z with exit 0, ran 47.776585 s with `zcrypto_reconcile_hours_skipped` 0.0 and rewrote `scan-cache.json`.
- Read at 13:52Z: each tree held 2300 files, and the sha256 of their sorted file lists matched, `86d944c6059661b1`.
