---
status: resolved
---

# Python 3.15

## Context — what

The project runs on Python 3.14 (`.python-version`).

## Why this matters

Nothing forces the move today, and a runtime change just before rung 3 adds risk with no benefit to name.

## Findings so far

The locked set on Python 3.15.2 in a scratch venv, 2026-11-05:

- The pins not named below have a Linux wheel or are pure Python.
- `ansible-core` 2.21.5 fails on 3.15, `dataclasses._is_type` being gone. 2.22.0 works, but `ansible` 14 pins `~=2.21.x`, and 15.x was in beta, `15.0.0b1`.
- `nautilus-trader`'s pin then, `2.0.0rc9.dev20261101`, had `cp313` and `cp314` wheels alone; nightlies from `dev20261102` carry `cp315`.
- `pyyaml` 6.0.3 has no `cp315` wheel and builds from source without the libyaml speedups: it works, slower.
- With the first nightly carrying a `cp315` wheel in nautilus's place, the set installed and every `cli` module imported; the sampled tests' only failures were that `ansible-core` error, gone on 2.22.0. No full suite, no data-gated test, no live engine and no order path ran on 3.15.
- `ansible` 15.0.0 with `ansible-core` 2.22.1 is locked; the trigger moved off it to the next `nautilus-trader` bump on the owner's word of 2026-11-30: "ignore T0225 for now. we do it together with the next nautilus bump".

## Resolution

Resolved on `feat/engine-arm-2.0.0rc11.dev20261201`, PR #923, on the owner's request of 2026-12-01 (16:22:43Z), verbatim, "let's resolve T0225. As Ansible has been bumpped to 15.0, the following actitivites remain: - upgrade Python version to 3.15 - review our codebase and apply the new features/helpers/built-in-functions/libraries intrdocuded by 3.15 - bump nautilus to the newest nightly".

- **Python 3.15**: `.python-version`, `requires-python`, the lock (no package's version moved), the image's `python:3.15-slim` and CI's `python-version` (`9c4811220`); `CLAUDE.md`'s line (`94673ce0f`). Step 3's guards on 3.15, the cache restart harness among them, `639 passed, 4 skipped`; PyYAML 6.0.4 installs its `cp315` wheel with the C loader.
- **The newest nightly**: `nautilus-trader` `2.0.0rc11.dev20261201` (`60a6bdc2c`), carrying upstream #5727 and #5704, the fixes of #5698 and #5699; its renames absorbed and `submission_recovery_policy` stated `RESOLVE_LOCALLY` (`83dac1a87`), the adoption of `RETAIN_UNRESOLVED` registered as `T0232`; the attended pass PASS on all six probes on 2026-12-01 and the version in `cli/engine/order-semantics-verified.json` (`6112d1a0c`, its record `docs/reference/adapter-verification/2.0.0rc11.dev20261201.md`).
- **3.15's features**: spec and plan 00172, through `zcrypto-plan-review` and the task loop: `debug-statements` on python3.15 (`d5afd16a9`, `df6d7001e`), unpacking in comprehensions at 82 sites under `cli/` and `tests/` (`0b8f31a43`), `sentinel` at three sites and `bytearray.take_bytes` at one (`6a27af187`), and, on the owner's fold-in, the `/usr/bin/python3` load test for `host_run_sh.py` and `cache-prefix-clear.py` (`3e3e801ab`, `cfe1f45c9`); the features not adopted and why are the spec's D4. `infra/` keeps no 3.15-only form: a bare `python3` older than 3.15 runs its scripts.
- The rollout of the image built from the merge is the fleet's, through `zcrypto-rollout-image`.
