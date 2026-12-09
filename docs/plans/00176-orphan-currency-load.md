# A start registers the currencies its stored records name and the store lost Implementation Plan
> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
**Goal:** `engine run` reads the cache store before it builds the node and registers each currency code a stored instrument or account record names that has no currency key and the wheel does not know, as the Kraken adapter mints it, logging each at WARNING, so the library's load no longer fails the whole start on it; a scan that cannot run lets the start go on. The restart harness proves it with the start's own call, a position open included; a read-only mode of the clear's script reads the production store; the runbooks, `T0233` and the decisions log say so.
**Architecture:** Task 1 is the scan, `cli/engine/orphans.py`, beside `cli/engine/node.py`'s backing configuration moved into one function both read. Task 2 is its call in `engine run`, Task 3 the harness's call and its loopback cases, Task 4 the host-side read. Tasks 5 to 7 are prose: the runbook corrections, the topic's close and the decisions log.
**Tech Stack:** Python 3.15, nautilus-trader `2.0.0rc11.dev20261201`, pytest, `tests/kraken_loopback.py` with a real `valkey-server`, `infra/scripts/mutate-probe.sh`.
**Spec:** `docs/specs/00176-orphan-currency-load-design.md`
**Tier** — `uv run python infra/scripts/tier.py --paths <the 17 paths the tasks name>`, `T0233`'s file at both its paths, run on a detached scratch tree at `cc64c8940` with this plan's Tasks 1 to 7 applied, since on the tree before Task 1 the paths the tasks create do not exist and `tests/test_cache_restart.py` imports `cli.config` only from Task 3:
```
tier: full
full cli/engine/node.py — under cli/engine/, read as a non-prose change
full cli/engine/orphans.py — under cli/engine/, read as a non-prose change
full tests/test_engine_orphans.py — a test importing cli.config, read as a non-prose change
full cli/engine/command.py — under cli/engine/, read as a non-prose change
full tests/test_engine_command.py — a test importing cli.config, read as a non-prose change
full tests/cache_restart_child.py — a test helper importing cli.config, read as a non-prose change
full tests/test_cache_restart.py — a test importing cli.config, read as a non-prose change
full tests/test_cache_prefix_clear.py — a test importing cli.config, read as a non-prose change
```
## Global Constraints
- The spec, `docs/specs/00176-orphan-currency-load-design.md`, is the authority, and a task that names one of its decisions reads it there; where it is silent this plan rules, in *Rulings where the spec is silent*.
- The worktree is `/home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/orphan-currency` (branch `feat/00176-orphan-currency`); each command runs with it as the working directory, and git takes `-C` that path. The main checkout is live.
- No task reaches a fleet host or Kraken: no `ssh`, no `infra/scripts/host-run.sh`, no converge, no `kraken` CLI, no `ZCRYPTO_LIVE_VENUE_TESTS`. None reads `/mnt/zhao-crypto/` or `data/`, none reads a vault-shaped path, and a search is `git grep` carrying the six pathspecs ':!*vault.yml' ':!*.vault' ':!*.sops.*' ':!*vault-password' ':!*vault-password.*' ':!infra/ansible/files/*_ed25519'. None runs `tests/test_grafana_push_sh.py` or the whole suite (no count command: these bind the implementer's session, which leaves no row in the tree).
- Before Task 1's first command, `mkdir -p .tmp/implementer`, its own call: each pytest run takes `--basetemp=.tmp/implementer/pt`.
- **A replacement** is applied as the step gives it. `Replace in <path>:` — the first fence is whole lines that match the file once, before the step, and is replaced whole by the fence after `with:`. `Create <path>:` — the fence is the file's whole content, the path not existing before. A step's replacements are applied in the order given.
- **A red step** runs its command on the tree as the steps before it left it, the task's implementation not yet written, and reads the failure the step names; a green step runs the same command after the implementation and reads the result it names. Neither is a commit's test command, and no file is swapped by hand to take either.
- **The order of a commit:** write the task's files; `git -C <the worktree> add <the paths the commit changes>`, its own call, since the gate reads a new file only once it is tracked; the gate, `uv run pre-commit run -a`, re-run until clean, and the same `add` again where it rewrote a file; the task's test command, its own call, exactly as the task gives it; `git -C <the worktree> commit -F <a message file>`, its own call. One kind a commit: no task here changes `CLAUDE.md` or `.claude/`.
- **A message** says what changed, then names the test command on one line, exactly as it was run, in a code span, followed in the same paragraph by the result line it printed, pasted: `` `<the command>` — <its result line> ``. The test command runs over the staged tree.
- A comment or docstring stays where a reader would act differently without it, and is correct; the ones this plan adds are in its fences, and a task adds no other. None names who calls, tests or restates its code from another file, a claim false at the commits before that file's task and at its next change, but the two spec D7 requires: the removal condition in `cli/engine/orphans.py`'s module docstring and the comment on the host script's table naming the parity test.
- **Probes** (the tier is `full`): each arm a task lists runs as its own call on that task's committed tree, the script refusing a dirty one, exactly as the fence gives it. An arm's `--control` is a mutation its test must fail under, which proves the probe bites; its `--mutation` is the fault the guard exists to catch; the `-k` names the test that must kill it. After each arm, its own call, `cat >> .tmp/implementer/probes-task-<N>.txt <<'EOF'` appends three lines, pasted: the arm's id, its command as the fence gives it, and `printed: ` with the script's last line. An arm whose last line is not `mutate-probe: KILLED (control proven, tree restored byte-identically)` stops the task, and no verdict is committed. The verdicts ride an empty commit, `git -C <the worktree> commit --allow-empty -F .tmp/implementer/task<N>-probes-msg.txt`, its own call.
- **Slow cases.** A per-commit test command runs under `-m "not slow"`. Task 3's three loopback cases are slow rows of `tests/slow-cases.txt`, beside the unreachable case's `silent` shape already there; no probe runs through one, and Task 3's message records `probe skipped: slow case` for them. Its arm runs through the unreachable case's `refused` shape, which is not slow. CI runs `tests/test_cache_restart.py` in its own step, `uv run pytest tests/test_cache_restart.py -n 4 -m "not retired" --durations=30` (`.github/workflows/test-suite.yml:67`), the rest of the suite running with `--ignore=tests/test_cache_restart.py` (`:69`). Task 3 runs that file whole once, with `ZCRYPTO_RERUN_SLOW=1` so the local slow ledger deselects nothing: from Task 3 on every harness start passes through the scan.
- **The owner's choices.** Two choices of the spec are the owner's (D6, D7), each answered on 2026-12-08 at 23:05:47.176Z with its option 1, the one written here (spec, *The owner's word* and *The owner's asks*). Task 7 writes D6's question, options and answer verbatim; D7's answer is quoted in the spec, a tooling choice the decisions log does not carry (spec D11). The carriers of each choice, listed here and nowhere else: **D6** (the registration's level) — the Goal above; in Task 1's `cli/engine/orphans.py` the `logger.warning` call that follows `registered.append(code)`, in `tests/test_engine_orphans.py` the `logging.WARNING` reads of its first case and of `test_a_store_past_one_scan_page_and_one_mget_batch_is_read_whole`, and the commit message's "at WARNING"; in Task 3 the `" WARNING "` filter of the first loopback case; in Task 5 the sentence of `#zcrypto-engine-cache-write-failed`'s *What it means* that names the level, step 4's sentence naming the `registered` WARNING, the rung-2 bullet that calls the line a reading, and the sentences of pre-probe step 8 and rung 3's item 3 that call it one; in Task 6 the `## Resolution`'s "logging each at WARNING"; Task 7's second entry. **D7** (the read-only surface) — Task 4 whole; the last sentence of `cli/engine/orphans.py`'s module docstring; in Task 5 step 4's clause naming the owner's `orphans` read; in Task 6 the `## Resolution`'s sentence naming the mode.
- **A skill that pins a model is read, not loaded.** `grep -n '^model:' .claude/skills/*/SKILL.md` prints one line, `.claude/skills/zcrypto-refine-rules/SKILL.md:4:model: fable`: Task 5 reads that file with the Read tool and never through the Skill tool, since the owner's ruling of 2026-12-08T21:02:19.773Z keeps every session of this branch on Opus (spec, *The owner's word*). `topic-ops` (Task 6) and `iteration-closeout` (Task 7) pin none and are loaded.
## Rulings where the spec is silent
- **The scan's test reads the library's own registry**, not a double: `tests/test_engine_stub_fidelity.py` classifies every double of an engine test module, and the registry is constructible offline. Each code a case registers is one no other test names (`ZQO…`), since a registration outlives the case in its process; each case first asserts its codes unknown.
- **The arm for the dropped registration runs through Task 1's fast case**, which asserts the registry resolves each code afterwards; the topic's proof names the loopback case, which is slow, and *Probes* sends no arm through a slow case. The loopback cases carry their own control start: the child's `orphan_scan` off.
- **The host script restates D2's table**, as `cli/engine/orphans.py`'s set, because the engine host runs it with no `cli` importable; Task 4's parity test reads one store with both readers.
- **The host mode is invoked as the clear's modes are**, `ssh zcrypto sudo python3 - orphans < infra/scripts/cache-prefix-clear.py`: `host-run.sh` carries a block to a shell with stdin closed, and its judge refuses the script (spec, *The measured basis*).
- **A runbook task's test command names two more files**, `tests/test_internal_terms_not_operator_visible.py` and `tests/test_guidance_guard.py`, the guards over the operator-read surfaces; Task 5 reads `zcrypto-refine-rules`' `SKILL.md` first, by the Read tool (*Global Constraints*), since its three pages are top-level runbook pages.
- **`docs/research/14.phase6-decisions.md` and the topic files are read by walkers alone**, and `infra/scripts/prove-inert.py` refuses a Markdown file, so Tasks 6 and 7 name their test command and paste its line, and do not call the diff prose-only. The decisions-log entries go at the file's end, after `[00175]`'s.
- **No task writes `README.md`'s `## Usage`**: no CLI option changes. The `docs/reference/change-index.md` row is `open-pr`'s Step 4, the coordinator's.
## File structure
- Task 1 creates `cli/engine/orphans.py` and `tests/test_engine_orphans.py`, and modifies `cli/engine/node.py`.
- Task 2 modifies `cli/engine/command.py` and `tests/test_engine_command.py`.
- Task 3 modifies `tests/cache_restart_child.py`, `tests/test_cache_restart.py` and `tests/slow-cases.txt`.
- Task 4 modifies `infra/scripts/cache-prefix-clear.py` and `tests/test_cache_prefix_clear.py`.
- Task 5 modifies `infra/runbooks/cache.md`, `infra/runbooks/engine-procedures.md` and `infra/runbooks/engine.md`.
- Task 6 moves `docs/open-topics/T0233-an-instrument-stored-without-its-currency-aborts-the-engine-start.md` to `docs/open-topics/archive/` and renders `docs/open-topics/README.md`.
- Task 7 modifies `docs/research/14.phase6-decisions.md`.
## Review Focus
1. The scan writes nothing, by enumeration (spec D7): every case of `tests/test_engine_orphans.py` and every `orphans` case of `tests/test_cache_prefix_clear.py` runs its reader as `engine` under the fleet's ACL line less `@write` (`_read_only`), so a write either reader sent is refused with `NOPERM` and lands in an arm the case asserts absent; arms `1-write` and `4-write` add a `SET` and are killed. `cli/engine/orphans.py` sends `AUTH`, `SCAN`, `MGET` and `LRANGE`, and the host mode `SCAN`, `MGET` and `LRANGE` past the clear's own `primary()` read.
2. A code with a key is never registered, and a code the wheel knows is never registered: the two filters of D5, each with an arm.
3. The scan's connection is the backing's: `_redis_cache_config`'s production callers are `_node_builder` and `register_orphan_currencies`, the tests calling it too, `cli/` builds `RedisCacheConfig` nowhere else, and `tests/test_engine_node.py`'s pins of the backing's arguments pass unchanged.
4. Every exception the scan can meet lands in one of D4's three arms: a refused, timed-out or cut connection and the replies `LOADING`, `MASTERDOWN` and `BUSY` are retried, an account's `LRANGE` included, and no other reply is (arm (a), else (c)); an account key's error reply, a value that does not decode and a currency field that is not a string are one record each (arm (b)); a code the registry refuses is named and every other code registered (D5); a missing password raises before the `try`, and a `BaseException` that is not an `Exception` leaves. Each has a case and an arm but two: the timed-out connection's case is Task 3's slow `silent` shape, which no arm runs through (*Probes*), and the cut connection, `_decode`'s `ConnectionError`, has neither, an `OSError` as the refused connection's is. The scan reads past one `SCAN` page and one `MGET` batch, a case with arms `1-page` and `1-batch`.
5. `register_orphan_currencies` has two callers, `cli/engine/command.py`'s `run()`, on the line before the build, and `tests/cache_restart_child.py`'s `main()`, before its own: `git grep -n 'register_orphan_currencies(' -- cli tests/cache_restart_child.py` with the six pathspecs prints its `def` and the two calls.
6. The first loopback case enumerates the variants a listing of both AssetPairs classes stores against `INSTRUMENT_CURRENCY_FIELDS` (D2) and reads each key the adapter wrote as the scan's mint (D5); the account case reads the account's `TYPE`, `LLEN` and row and the start without the scan failing on the account's own key (D3's premise); the position case reads every stored order and position row against its instrument's codes (D3).
7. Task 5 adds no list item to a top-level runbook page that says `every`, `never`, `always`, `only`, `any` or `cannot` without its count; `tests/test_guidance_guard.py` is in its test command.
8. Each owner's choice, D6 and D7, has its carriers listed once, under *Global Constraints*; Task 7 writes D6's answer beside the design's entry, which is the spec's.
### Task 1: The scan (spec D2 to D6)
**Files:** `cli/engine/node.py`, `cli/engine/orphans.py` (new), `tests/test_engine_orphans.py` (new).
`_node_builder`'s `RedisCacheConfig` moves into `_redis_cache_config(config)`, the password check with it, and `_node_builder` calls it where it built the object. `cli/engine/orphans.py` reads the store over that object, retries on its budget, and registers what D5 admits; `register_orphan_currencies` is what Tasks 2 and 3 call. The scan retries a refused, timed-out or cut connection and the three transient replies `LOADING`, `MASTERDOWN` and `BUSY`, and no other reply; an account key the cache answers with any other reply, a value that does not decode and a currency field that is not a string are each one record named (arm (b)), and a code the registry refuses is named while every other code is registered (spec D4, D5). The test file runs a real `valkey-server` as `tests/test_cache_restart.py`'s `_Valkey` starts it, with the fleet's `engine` ACL line less every write, so a write the scan sent is refused, not stored (spec D7).
- [ ] **Step 1: `tests/test_engine_orphans.py`.**
Create `tests/test_engine_orphans.py`:
```python
"""`cli/engine/orphans.py` against a real `valkey-server` this file starts, the `engine` user carrying the fleet's ACL
line less every write, and the library's own currency registry: each code a case registers is one no other test names,
since a registration outlives the case in its process."""

from __future__ import annotations

import json
import logging
import time

import pytest
from nautilus_trader.model import Currency

from cli.config import CacheSettings, EngineConfig
from cli.engine import node, orphans
from cli.engine.errors import EngineError
from tests.test_cache_restart import (
    ADMIN_PASSWORD,
    ADMIN_USER,
    ENGINE_PASSWORD,
    ENGINE_USER,
    _engine_acl_rules,
    _free_port,
    _resp,
    _Valkey,
)

P = orphans.PREFIX


def _instrument(variant: str, base: str, quote: str) -> str:
    return json.dumps({variant: {"id": f"{base}/{quote}.KRAKEN", "base_currency": base, "quote_currency": quote}})


def _account(*balances: str, margins: tuple[str, ...] = (), base: str | None = None) -> str:
    return json.dumps(
        {
            "account_id": "KRAKEN-001",
            "account_type": "MARGIN",
            "base_currency": base,
            "balances": [{"currency": c, "total": f"1.00 {c}", "locked": f"0.00 {c}", "free": f"1.00 {c}"} for c in balances],
            "margins": [
                {"initial": f"1.00 {c}", "maintenance": f"1.00 {c}", "currency": c, "instrument_id": None} for c in margins
            ],
        }
    )


def _mint(code: str) -> str:
    return f"Currency(code='{code}', precision=8, iso4217=0, name='{code}', currency_type=CRYPTO)"


def _unknown(*codes: str) -> None:
    for code in codes:
        with pytest.raises(ValueError, match=f"Unknown currency: {code}"):
            Currency.from_str(code, strict=True)


def _read_only(root) -> _Valkey:
    """A server whose `engine` user carries the fleet's line less every write: a write the reader sent is refused, not
    stored, and the refusal lands in an arm each case asserts -- the closed world of "the scan writes nothing"."""
    server = _Valkey(root)
    line = f"user {ENGINE_USER} on >{ENGINE_PASSWORD} {_engine_acl_rules()}\n"
    acl = server.acl.read_text()
    assert acl.count(line) == 1, acl
    server.acl.write_text(acl.replace(line, f"{line[:-1]} -@write\n"))
    return server


def _undecodable(port: int, key: str) -> None:
    """A value that is not UTF-8, which `_resp` cannot send: a script stores the byte 0xff."""
    _resp(port, ADMIN_USER, ADMIN_PASSWORD, "EVAL", "return redis.call('SET', KEYS[1], string.char(255))", "1", key)


@pytest.fixture
def valkey(tmp_path):
    server = _read_only(tmp_path / "valkey")
    server.start()
    try:
        yield server
    finally:
        server.stop()


def _plant(port: int, strings: dict[str, str], lists: dict[str, list[str]] | None = None) -> None:
    for key, value in strings.items():
        _resp(port, ADMIN_USER, ADMIN_PASSWORD, "SET", key, value)
    for key, rows in (lists or {}).items():
        _resp(port, ADMIN_USER, ADMIN_PASSWORD, "RPUSH", key, *rows)


def _config(monkeypatch, port: int, *, enabled: bool = True) -> EngineConfig:
    monkeypatch.setenv(node._CACHE_PASSWORD_VAR, ENGINE_PASSWORD)
    return EngineConfig(cache=CacheSettings(enabled=enabled, host="127.0.0.1", port=port, username=ENGINE_USER))


def _lines(caplog, level: int) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == "zcrypto.engine.orphans" and r.levelno == level]


def test_a_code_a_stored_record_names_with_no_key_and_no_registry_entry_is_registered_at_the_adapters_mint(
    valkey, monkeypatch, caplog
):
    _unknown("ZQOA", "ZQOTx", "ZQOK", "ZQOY", "ZQOM", "ZQOE")
    _plant(
        valkey.port,
        {
            f"{P}instruments:ZQOA/EUR.KRAKEN": _instrument("CurrencyPair", "ZQOA", "EUR"),
            f"{P}instruments:ZQOTx/USD.KRAKEN": _instrument("TokenizedAsset", "ZQOTx", "USD"),
            # A code with its key is the load's own, and one the wheel registers at import decodes without a key.
            f"{P}instruments:ZQOK/EUR.KRAKEN": _instrument("CurrencyPair", "ZQOK", "EUR"),
            f"{P}currencies:ZQOK": '{"code":"ZQOK","precision":8,"iso4217":0,"name":"ZQOK","currency_type":"CRYPTO"}',
            f"{P}instruments:BTC/EUR.KRAKEN": _instrument("CurrencyPair", "BTC", "EUR"),
        },
        # The older row names a code in each of its three fields and the newest only EUR: a read of the newest row
        # alone, or of fewer fields, misses one.
        {f"{P}accounts:KRAKEN-001": [_account("ZQOY", "EUR", margins=("ZQOM",), base="ZQOE"), _account("EUR")]},
    )
    with caplog.at_level(logging.INFO, logger="zcrypto.engine.orphans"):
        registered = orphans.register_orphan_currencies(_config(monkeypatch, valkey.port))

    assert registered == ["ZQOA", "ZQOE", "ZQOM", "ZQOTx", "ZQOY"]
    assert [repr(Currency.from_str(code, strict=True)) for code in registered] == [_mint(code) for code in registered]
    _unknown("ZQOK")
    assert _lines(caplog, logging.WARNING) == [
        "orphan currency ZQOA registered at precision 8: the store holds no key for it and 1 stored record(s) name it, "
        f"{P}instruments:ZQOA/EUR.KRAKEN",
        f"orphan currency ZQOE registered at precision 8: the store holds no key for it and 1 stored record(s) name it, {P}accounts:KRAKEN-001",
        f"orphan currency ZQOM registered at precision 8: the store holds no key for it and 1 stored record(s) name it, {P}accounts:KRAKEN-001",
        "orphan currency ZQOTx registered at precision 8: the store holds no key for it and 1 stored record(s) name it, "
        f"{P}instruments:ZQOTx/USD.KRAKEN",
        f"orphan currency ZQOY registered at precision 8: the store holds no key for it and 1 stored record(s) name it, {P}accounts:KRAKEN-001",
    ]
    [summary] = _lines(caplog, logging.INFO)
    assert summary.startswith("orphan currency scan: 4 instrument(s) and 1 account(s) read, 5 code(s) registered in ")
    assert _lines(caplog, logging.ERROR) == []


def test_a_store_past_one_scan_page_and_one_mget_batch_is_read_whole(valkey, monkeypatch, caplog):
    _unknown("ZQOS")
    # 1994 instruments of known codes sort ahead of the six naming ZQOS: a read that drops the last batch, or a key at a
    # batch's end, misses one of the six; one that drops a later SCAN page reads fewer than 2000.
    _resp(
        valkey.port,
        ADMIN_USER,
        ADMIN_PASSWORD,
        "EVAL",
        "for i = 1, 1994 do redis.call('SET', ARGV[1] .. string.format('%04d', i), ARGV[2]) end",
        "0",
        f"{P}instruments:F",
        _instrument("CurrencyPair", "BTC", "EUR"),
    )
    named = [f"{P}instruments:ZQOS-{n}" for n in range(1, 7)]
    _plant(valkey.port, dict.fromkeys(named, _instrument("CurrencyPair", "ZQOS", "EUR")))
    with caplog.at_level(logging.INFO, logger="zcrypto.engine.orphans"):
        registered = orphans.register_orphan_currencies(_config(monkeypatch, valkey.port))

    assert (registered, repr(Currency.from_str("ZQOS", strict=True))) == (["ZQOS"], _mint("ZQOS"))
    assert _lines(caplog, logging.WARNING) == [
        "orphan currency ZQOS registered at precision 8: the store holds no key for it and 6 stored record(s) name it, "
        f"{', '.join(named[:5])} and 1 more"
    ]
    [summary] = _lines(caplog, logging.INFO)
    assert summary.startswith("orphan currency scan: 2000 instrument(s) and 0 account(s) read, 1 code(s) registered in ")


def test_a_record_the_scan_cannot_read_is_named_at_error_and_every_other_record_is_read(valkey, monkeypatch, caplog):
    _unknown("ZQOR", "ZQOP")
    _plant(
        valkey.port,
        {
            f"{P}instruments:ZQOR/EUR.KRAKEN": _instrument("CurrencyPair", "ZQOR", "EUR"),
            f"{P}instruments:ZQOP/USD.KRAKEN": _instrument("CryptoPerpetual", "ZQOP", "USD"),
            f"{P}instruments:ZQON/EUR.KRAKEN": json.dumps({"CurrencyPair": {"base_currency": None, "quote_currency": "EUR"}}),
            # An account key holding a string: its LRANGE draws an error reply.
            f"{P}accounts:KRAKEN-002": "{}",
        },
        {f"{P}accounts:KRAKEN-001": ["{}"]},
    )
    _undecodable(valkey.port, f"{P}instruments:ZQOU/EUR.KRAKEN")
    with caplog.at_level(logging.INFO, logger="zcrypto.engine.orphans"):
        registered = orphans.register_orphan_currencies(_config(monkeypatch, valkey.port))

    assert registered == ["ZQOR"]
    _unknown("ZQOP")
    assert _lines(caplog, logging.ERROR) == [
        "orphan currency scan: 5 stored record(s) not read, their codes not registered -- a start their load fails names "
        f"the key: {P}accounts:KRAKEN-001 (KeyError: 'balances'), {P}accounts:KRAKEN-002 (the cache answered WRONGTYPE), "
        f"{P}instruments:ZQON/EUR.KRAKEN (ValueError: a currency field that is not a string: ['EUR', None]), "
        f"{P}instruments:ZQOP/USD.KRAKEN (ValueError: no row for the variant CryptoPerpetual), "
        f"{P}instruments:ZQOU/EUR.KRAKEN (UnicodeDecodeError: 'utf-8' codec can't decode byte 0xff in position 0: invalid "
        "start byte)"
    ]


def test_a_code_the_registry_refuses_is_named_at_error_and_every_other_code_is_registered(valkey, monkeypatch, caplog):
    _unknown("ZQOG")
    _plant(
        valkey.port,
        {
            f"{P}instruments:/EUR.KRAKEN": _instrument("CurrencyPair", "", "EUR"),
            f"{P}instruments:ZQOG/EUR.KRAKEN": _instrument("CurrencyPair", "ZQOG", "EUR"),
        },
    )
    with caplog.at_level(logging.INFO, logger="zcrypto.engine.orphans"):
        registered = orphans.register_orphan_currencies(_config(monkeypatch, valkey.port))

    assert (registered, repr(Currency.from_str("ZQOG", strict=True))) == (["ZQOG"], _mint("ZQOG"))
    assert _lines(caplog, logging.ERROR) == [
        "orphan currency '' not registered, ValueError: invalid string for 'code', was empty -- a start whose load fails "
        f"on it names the key: {P}instruments:/EUR.KRAKEN"
    ]


def test_a_cache_that_never_answers_is_retried_on_the_backings_own_budget_and_the_start_goes_on_unscanned(monkeypatch, caplog):
    config = _config(monkeypatch, _free_port())
    budget = node._redis_cache_config(config)
    backoff = sum(budget.factor * budget.exponent_base**n for n in range(budget.number_of_retries)) / 1000
    started = time.monotonic()
    with caplog.at_level(logging.INFO, logger="zcrypto.engine.orphans"):
        registered = orphans.register_orphan_currencies(config)
    elapsed = time.monotonic() - started

    assert registered == []
    [line] = _lines(caplog, logging.WARNING)
    assert line.startswith("orphan currency scan: the cache was not read in 11 attempt(s), the last ConnectionRefusedError")
    assert line.endswith(" -- the start goes on unscanned")
    assert backoff <= elapsed < backoff + 5, (backoff, elapsed)
    assert _lines(caplog, logging.ERROR) == []


@pytest.mark.parametrize(("reply", "code"), [("LOADING", "ZQOL"), ("MASTERDOWN", "ZQOD"), ("BUSY", "ZQOB")])
def test_a_transient_reply_is_retried_as_a_refused_connection_is(valkey, monkeypatch, caplog, reply, code):
    _unknown(code)
    _plant(valkey.port, {f"{P}instruments:{code}/EUR.KRAKEN": _instrument("CurrencyPair", code, "EUR")})
    calls: list = []
    scan = orphans._scan

    def once(store):
        calls.append(store)
        if len(calls) == 1:
            raise orphans._ErrorReply(reply)
        return scan(store)

    monkeypatch.setattr(orphans, "_scan", once)
    with caplog.at_level(logging.INFO, logger="zcrypto.engine.orphans"):
        registered = orphans.register_orphan_currencies(_config(monkeypatch, valkey.port))

    assert (registered, len(calls), _lines(caplog, logging.ERROR)) == ([code], 2, [])
    assert repr(Currency.from_str(code, strict=True)) == _mint(code)


def test_a_transient_reply_to_an_account_read_is_retried_and_its_codes_registered(valkey, monkeypatch, caplog):
    _unknown("ZQOW")
    _plant(valkey.port, {}, {f"{P}accounts:KRAKEN-001": [_account("ZQOW")]})
    reads: list = []
    call = orphans._Store.__call__

    def busy_once(store, *words):
        if words[0] == "LRANGE":
            reads.append(words)
            if len(reads) == 1:
                raise orphans._ErrorReply("BUSY")
        return call(store, *words)

    monkeypatch.setattr(orphans._Store, "__call__", busy_once)
    with caplog.at_level(logging.INFO, logger="zcrypto.engine.orphans"):
        registered = orphans.register_orphan_currencies(_config(monkeypatch, valkey.port))

    assert (registered, len(reads), _lines(caplog, logging.ERROR)) == (["ZQOW"], 2, [])
    assert repr(Currency.from_str("ZQOW", strict=True)) == _mint("ZQOW")


def test_any_other_reply_is_not_retried_and_the_start_goes_on_unscanned_at_error(valkey, monkeypatch, caplog):
    config = _config(monkeypatch, valkey.port)
    monkeypatch.setenv(node._CACHE_PASSWORD_VAR, "not-the-engines-password")
    with caplog.at_level(logging.INFO, logger="zcrypto.engine.orphans"):
        assert orphans.register_orphan_currencies(config) == []
    assert _lines(caplog, logging.WARNING) == []
    assert _lines(caplog, logging.ERROR) == ["orphan currency scan failed, _ErrorReply: WRONGPASS -- the start goes on unscanned"]


def test_a_defect_in_the_scan_is_logged_at_error_and_the_start_goes_on_unscanned(valkey, monkeypatch, caplog):
    def defect(store):
        raise RuntimeError("a defect")

    monkeypatch.setattr(orphans, "_scan", defect)
    with caplog.at_level(logging.INFO, logger="zcrypto.engine.orphans"):
        assert orphans.register_orphan_currencies(_config(monkeypatch, valkey.port)) == []
    assert _lines(caplog, logging.ERROR) == ["orphan currency scan failed, RuntimeError: a defect -- the start goes on unscanned"]


def test_a_stop_signal_inside_the_scan_is_not_swallowed(valkey, monkeypatch):
    def interrupted(store):
        raise KeyboardInterrupt

    monkeypatch.setattr(orphans, "_scan", interrupted)
    with pytest.raises(KeyboardInterrupt):
        orphans.register_orphan_currencies(_config(monkeypatch, valkey.port))


def _reads(monkeypatch) -> list:
    opened: list = []
    monkeypatch.setattr(orphans, "_read_store", lambda database: (opened.append(database), orphans._Scan())[1])
    return opened


def test_no_cache_backing_means_no_scan(monkeypatch):
    opened = _reads(monkeypatch)
    assert (orphans.register_orphan_currencies(_config(monkeypatch, _free_port(), enabled=False)), opened) == ([], [])


def test_a_missing_cache_password_refuses_as_the_build_does_before_any_connection(monkeypatch):
    opened = _reads(monkeypatch)
    config = _config(monkeypatch, _free_port())
    monkeypatch.delenv(node._CACHE_PASSWORD_VAR)
    with pytest.raises(EngineError, match="the cache is enabled but its password is missing"):
        orphans.register_orphan_currencies(config)
    assert opened == []
```
- [ ] **Step 2: Red.** Its own call:
```bash
uv run pytest tests/test_engine_orphans.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Expected: the collection fails, its error line `E   ImportError: cannot import name 'orphans' from 'cli.engine' (/home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/orphan-currency/cli/engine/__init__.py)`, and the result line `1 error in`.
- [ ] **Step 3: `cli/engine/node.py`** — 2 replacements, in this order.
Replace in `cli/engine/node.py`:
```python

def _node_builder(config: EngineConfig) -> LiveNodeBuilder:
```
with:
```python

def _redis_cache_config(config: EngineConfig) -> RedisCacheConfig:
    """The cache backing's connection and its retry budget. The password is read on `_credentials`' terms, and its
    absence REFUSES."""
    password = _cache_password()
    if password is None:
        raise EngineError(
            f"the cache is enabled but its password is missing: {_CACHE_PASSWORD_VAR} must be set and non-empty; "
            "refusing to build the node"
        )
    # The backing is created at `run()`, before any venue client connects; ten retries is spec 00120
    # D5's start-order budget, long enough for the proxy to mark its backends and short enough to fail
    # inside the inter-cycle gap.
    return RedisCacheConfig(
        host=config.cache.host,
        port=config.cache.port,
        username=config.cache.username,
        password=password,
        ssl=False,
        connection_timeout=5,
        response_timeout=5,
        number_of_retries=10,
    )


def _node_builder(config: EngineConfig) -> LiveNodeBuilder:
```
Replace in `cli/engine/node.py`:
```python
    if config.cache.enabled:
        password = _cache_password()
        if password is None:
            raise EngineError(
                f"the cache is enabled but its password is missing: {_CACHE_PASSWORD_VAR} must be set and non-empty; "
                "refusing to build the node"
            )
        # The backing is created at `run()`, before any venue client connects; ten retries is spec 00120
        # D5's start-order budget, long enough for the proxy to mark its backends and short enough to fail
        # inside the inter-cycle gap.
        builder = builder.with_cache_config(_cache_config()).with_cache_database_factory(
            RedisCacheConfig(
                host=config.cache.host,
                port=config.cache.port,
                username=config.cache.username,
                password=password,
                ssl=False,
                connection_timeout=5,
                response_timeout=5,
                number_of_retries=10,
            )
        )
    if config.exec_enabled:
```
with:
```python
    if config.cache.enabled:
        database = _redis_cache_config(config)
        builder = builder.with_cache_config(_cache_config()).with_cache_database_factory(database)
    if config.exec_enabled:
```
- [ ] **Step 4: `cli/engine/orphans.py`.**
Create `cli/engine/orphans.py`:
```python
"""The currency codes a stored record names that the store holds no key for and this wheel does not know, registered
before the node is built (spec 00176).

The library writes an instrument's or an account's currencies without waiting on the write, and the record itself
after them, so a write lost to a cut of the cache link can leave a record whose currency key was never stored; on
`2.0.0rc11.dev20261201` one such record fails the whole load at `node.run()`, at every start after it. A code registered
here as the Kraken adapter mints one it does not know lets the load decode the record, and the start's own write of a
record naming the code stores the key again: the listing's re-publish for a pair Kraken still lists, the account's for a
coin Kraken still reports. A code no such write names, a pair Kraken no longer lists, is registered at every start until
the store is cleared: the scan comes out only once the library writes a record's currencies, an instrument's and an
account's, in the record's own write and `infra/scripts/cache-prefix-clear.py orphans` reads none in the production
store.
"""

from __future__ import annotations

import json
import socket
import time
from dataclasses import dataclass, field

from nautilus_trader.model import Currency, CurrencyType

from cli.config import EngineConfig
from cli.engine.node import _TRADER_ID, _redis_cache_config
from cli.logging import get_logger

logger = get_logger("engine.orphans")

PREFIX = f"trader-{_TRADER_ID}:"
CURRENCIES = f"{PREFIX}currencies:"
INSTRUMENTS = f"{PREFIX}instruments:"
ACCOUNTS = f"{PREFIX}accounts:"
# The instrument variants the Kraken spot listing stores and each one's currency fields: the closed set a record is
# read against.
INSTRUMENT_CURRENCY_FIELDS = {
    "CurrencyPair": ("base_currency", "quote_currency"),
    "TokenizedAsset": ("base_currency", "quote_currency"),
}
# `Currency::get_or_create_crypto`'s mint, which the Kraken adapter's parse calls for a code it does not know.
PRECISION = 8
_MGET_BATCH = 500
# How many keys a line names before it only counts the rest.
_SHOWN = 5
# The error replies of a node still loading its data, cut from its primary or running a script: the cache not yet
# readable, retried as a refused connection is. Any other reply is the store's own answer, and is not retried.
_TRANSIENT = ("LOADING", "MASTERDOWN", "BUSY")


class _ErrorReply(Exception):
    """The server's error answer to one command, its first word."""


class _Unanswered(Exception):
    """No attempt inside the backing's own budget read the store."""


@dataclass
class _Scan:
    orphans: dict[str, set[str]] = field(default_factory=dict)
    instruments: int = 0
    accounts: int = 0
    unread: list[str] = field(default_factory=list)


def instrument_codes(record: str) -> set[str]:
    [(variant, body)] = json.loads(record).items()
    fields = INSTRUMENT_CURRENCY_FIELDS.get(variant)
    if fields is None:
        raise ValueError(f"no row for the variant {variant}")
    return {body[name] for name in fields}


def account_codes(row: str) -> set[str]:
    state = json.loads(row)
    codes = {balance["currency"] for balance in state["balances"]} | {margin["currency"] for margin in state["margins"]}
    if state["base_currency"] is not None:
        codes.add(state["base_currency"])
    return codes


def _encode(*words: str) -> bytes:
    return b"*%d\r\n" % len(words) + b"".join(b"$%d\r\n%s\r\n" % (len(w.encode()), w.encode()) for w in words)


def _decode(reader):
    line = reader.readline()
    if not line.endswith(b"\r\n"):
        raise ConnectionError("the cache closed the connection mid-reply")
    kind, body = line[:1], line[1:-2]
    if kind == b"+":
        return body.decode()
    if kind == b"-":
        raise _ErrorReply(body.decode("ascii", "replace").split(" ")[0])
    if kind == b":":
        return int(body)
    if kind == b"$":
        n = int(body)
        return None if n < 0 else reader.read(n + 2)[:-2]
    if kind == b"*":
        n = int(body)
        return None if n < 0 else [_decode(reader) for _ in range(n)]
    raise ConnectionError("the cache answered in a shape this does not read")


class _Store:
    """One authenticated connection, each connect and each reply bounded as the backing bounds its own."""

    def __init__(self, database):
        self._sock = socket.create_connection((database.host, database.port), timeout=database.connection_timeout)
        self._sock.settimeout(database.response_timeout)
        self._reader = self._sock.makefile("rb")
        try:
            self("AUTH", database.username, database.password)
        except BaseException:
            self.close()
            raise

    def __call__(self, *words: str):
        self._sock.sendall(_encode(*words))
        return _decode(self._reader)

    def keys(self, pattern: str) -> set[str]:
        # A set: `SCAN` can return a key twice while the table rehashes.
        cursor, keys = "0", set()
        while True:
            cursor, batch = self("SCAN", cursor, "MATCH", pattern, "COUNT", "1000")
            cursor = cursor.decode()
            keys.update(key.decode() for key in batch)
            if cursor == "0":
                return keys

    def close(self) -> None:
        self._reader.close()
        self._sock.close()


def _scan(store: _Store) -> _Scan:
    keys = store.keys(f"{PREFIX}*")
    held = {key.removeprefix(CURRENCIES) for key in keys if key.startswith(CURRENCIES)}
    instruments = sorted(key for key in keys if key.startswith(INSTRUMENTS))
    accounts = sorted(key for key in keys if key.startswith(ACCOUNTS))
    scan = _Scan(instruments=len(instruments), accounts=len(accounts))

    def take(key: str, read, value: bytes) -> None:
        # Each value is decoded and read here, so one the scan cannot read is one record named, not the scan stopped.
        try:
            codes = read(value.decode())
            if not all(isinstance(code, str) for code in codes):
                raise ValueError(f"a currency field that is not a string: {sorted(codes, key=repr)}")
        except Exception as exc:
            scan.unread.append(f"{key} ({type(exc).__name__}: {exc})")
            return
        for code in codes - held:
            scan.orphans.setdefault(code, set()).add(key)

    for start in range(0, len(instruments), _MGET_BATCH):
        batch = instruments[start : start + _MGET_BATCH]
        for key, value in zip(batch, store("MGET", *batch), strict=True):
            if value is not None:
                take(key, instrument_codes, value)
    for key in accounts:
        try:
            rows = store("LRANGE", key, "0", "-1")
        except _ErrorReply as exc:
            if str(exc) in _TRANSIENT:
                raise
            scan.unread.append(f"{key} (the cache answered {exc})")
            continue
        for row in rows:
            take(key, account_codes, row)
    return scan


def _read_store(database) -> _Scan:
    """The backing's own budget: one attempt and `number_of_retries` more, `factor` ms times `exponent_base` to the
    retry's power apart, bounded by `max_delay` s. A refused, timed-out or cut connection and a transient reply are
    retried; any other reply is raised."""
    last: Exception | None = None
    for attempt in range(database.number_of_retries + 1):
        if attempt:
            time.sleep(min(database.factor * database.exponent_base ** (attempt - 1) / 1000, database.max_delay))
        store = None
        try:
            store = _Store(database)
            return _scan(store)
        except OSError as exc:
            last = exc
        except _ErrorReply as exc:
            if str(exc) not in _TRANSIENT:
                raise
            last = exc
        finally:
            if store is not None:
                store.close()
    raise _Unanswered(f"{database.number_of_retries + 1} attempt(s), the last {type(last).__name__}: {last}")


def _known(code: str) -> bool:
    try:
        Currency.from_str(code, strict=True)
    except ValueError:
        return False
    return True


def _named(keys) -> str:
    keys = sorted(keys)
    more = f" and {len(keys) - _SHOWN} more" if len(keys) > _SHOWN else ""
    return ", ".join(keys[:_SHOWN]) + more


def register_orphan_currencies(config: EngineConfig) -> list[str]:
    """Run before `build_shadow_node`, never inside it, which reaches no network. A missing password refuses as the
    build would; past that it fails open: whatever stops the scan is logged and the start goes on as it would without
    it, and a code registered before the stop stays registered."""
    if not config.cache.enabled:
        return []
    database = _redis_cache_config(config)
    started = time.monotonic()
    registered: list[str] = []
    try:
        scan = _read_store(database)
        if scan.unread:
            logger.error(
                "orphan currency scan: %d stored record(s) not read, their codes not registered -- a start their load "
                "fails names the key: %s",
                len(scan.unread),
                _named(scan.unread),
            )
        for code in sorted(scan.orphans):
            # One code the registry refuses is named, and every other code is still registered.
            try:
                if _known(code):
                    continue
                Currency.register(Currency(code, PRECISION, 0, code, CurrencyType.CRYPTO))
            except Exception as exc:
                logger.error(
                    "orphan currency %r not registered, %s: %s -- a start whose load fails on it names the key: %s",
                    code,
                    type(exc).__name__,
                    exc,
                    _named(scan.orphans[code]),
                )
                continue
            registered.append(code)
            logger.warning(
                "orphan currency %s registered at precision %d: the store holds no key for it and %d stored record(s) name it, %s",
                code,
                PRECISION,
                len(scan.orphans[code]),
                _named(scan.orphans[code]),
            )
        logger.info(
            "orphan currency scan: %d instrument(s) and %d account(s) read, %d code(s) registered in %.1f s",
            scan.instruments,
            scan.accounts,
            len(registered),
            time.monotonic() - started,
        )
    except _Unanswered as exc:
        logger.warning("orphan currency scan: the cache was not read in %s -- the start goes on unscanned", exc)
    except Exception as exc:
        logger.error("orphan currency scan failed, %s: %s -- the start goes on unscanned", type(exc).__name__, exc)
    return registered
```
- [ ] **Step 5: Green.** Step 2's command again, its own call. Expected: `14 passed`.
- [ ] **Step 6: Stage, then the gate.** Its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/orphan-currency add cli/engine/node.py cli/engine/orphans.py tests/test_engine_orphans.py
```
Then `uv run pre-commit run -a` until clean, and this `add` again where it rewrote a file.
- [ ] **Step 7: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests cli/engine/node.py cli/engine/orphans.py tests/test_engine_orphans.py 2>.tmp/implementer/consumers1.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task1-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 8: Commit.** The message, written to `.tmp/implementer/task1-msg.txt`: a subject `feat(engine): a scan registers the currencies stored records name and the store lost`; a body saying that `cli/engine/orphans.py` reads the store's instrument and account records over the backing's own configuration, now `_redis_cache_config` in `cli/engine/node.py`, registers each code with no key the wheel does not know as the adapter mints it, at WARNING, each registration guarded so a code the registry refuses is named at ERROR, retries a refused connection and a transient reply and no other, names a record it cannot read, an account key answered with an error reply included, and fails open, that its cases run under the engine's ACL line less every write, and that its proof by `infra/scripts/mutate-probe.sh` is the next commit; then the Step 7 command with its file list from `.tmp/implementer/task1-tests.txt`, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
- [ ] **Step 9: The arms, on the committed tree** (*Probes*). First, its own call, the lines each control and each mutation changes:
```bash
n() { sed "$2" "$1" | diff "$1" - | grep -c '^<'; }
n cli/engine/orphans.py 's/^PRECISION = 8$/PRECISION = 2/'
n cli/engine/orphans.py 's/^                Currency.register(Currency(code, PRECISION, 0, code, CurrencyType.CRYPTO))$/                pass/'
n cli/engine/orphans.py 's/^        for code in codes - held:$/        for code in codes:/'
n cli/engine/orphans.py 's/^                if _known(code):$/                if False:/'
n cli/engine/orphans.py 's/^                take(key, instrument_codes, value)$/                take(key, instrument_codes, value) or store("SET", key, value.decode())/'
n cli/engine/orphans.py 's/^_SHOWN = 5$/_SHOWN = 1/'
n cli/engine/orphans.py 's/^        except Exception as exc:$/        except KeyError as exc:/'
n cli/engine/orphans.py 's/^            if str(exc) in _TRANSIENT:$/            if True:/'
n cli/engine/orphans.py 's/^                take(key, instrument_codes, value)$/                take(key, instrument_codes, value.decode().encode())/'
n cli/engine/orphans.py 's/^            if not all(isinstance(code, str) for code in codes):$/            if False:/'
n cli/engine/orphans.py 's/^            except Exception as exc:$/            except KeyError as exc:/'
n cli/engine/orphans.py 's/the cache was not read in %s/the cache went unread in %s/'
n cli/engine/orphans.py 's/^    for attempt in range(database.number_of_retries + 1):$/    for attempt in range(1):/'
n cli/engine/orphans.py 's/^_TRANSIENT = ("LOADING", "MASTERDOWN", "BUSY")$/_TRANSIENT = ()/'
n cli/engine/orphans.py 's/orphan currency scan failed, %s/orphan currency scan broke, %s/'
n cli/engine/orphans.py 's/^            if str(exc) not in _TRANSIENT:$/            if False:/'
n cli/engine/orphans.py 's/^    except Exception as exc:$/    except _Unanswered as exc:/'
n cli/engine/orphans.py 's/^    if not config.cache.enabled:$/    if True:/'
n cli/engine/orphans.py 's/^    except Exception as exc:$/    except BaseException as exc:/'
n cli/engine/orphans.py 's/^        return \[\]$/        return [None]/'
n cli/engine/orphans.py 's/^    if not config.cache.enabled:$/    if False:/'
n cli/engine/orphans.py '/^    database = _redis_cache_config(config)$/d; s/^        scan = _read_store(database)$/        scan = _read_store(_redis_cache_config(config))/'
n cli/engine/orphans.py 's/^        batch = instruments\[start : start + _MGET_BATCH\]$/        batch = instruments[start : start + _MGET_BATCH - 1]/'
n cli/engine/orphans.py 's/^            if cursor == "0":$/            if True:/'
n cli/engine/orphans.py 's/^            if str(exc) in _TRANSIENT:$/            if False:/'
```
Expected: `1`, `1`, `1`, `1`, `1`, `1`, `1`, `1`, `1`, `1`, `1`, `1`, `1`, `1`, `1`, `1`, `1`, `1`, `1`, `1`, `1`, `2`, `1`, `1`, `1`, one line each, in that order. Then `: > .tmp/implementer/probes-task-1.txt`, its own call, and the 19 arm(s), each its own call:
Arm `1-register`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/orphans.py --control 's/^PRECISION = 8$/PRECISION = 2/' --mutation 's/^                Currency.register(Currency(code, PRECISION, 0, code, CurrencyType.CRYPTO))$/                pass/' -- uv run pytest tests/test_engine_orphans.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_code_a_stored_record_names_with_no_key_and_no_registry_entry_is_registered_at_the_adapters_mint'
```
Arm `1-held`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/orphans.py --control 's/^PRECISION = 8$/PRECISION = 2/' --mutation 's/^        for code in codes - held:$/        for code in codes:/' -- uv run pytest tests/test_engine_orphans.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_code_a_stored_record_names_with_no_key_and_no_registry_entry_is_registered_at_the_adapters_mint'
```
Arm `1-strict`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/orphans.py --control 's/^PRECISION = 8$/PRECISION = 2/' --mutation 's/^                if _known(code):$/                if False:/' -- uv run pytest tests/test_engine_orphans.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_code_a_stored_record_names_with_no_key_and_no_registry_entry_is_registered_at_the_adapters_mint'
```
Arm `1-write`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/orphans.py --control 's/^PRECISION = 8$/PRECISION = 2/' --mutation 's/^                take(key, instrument_codes, value)$/                take(key, instrument_codes, value) or store("SET", key, value.decode())/' -- uv run pytest tests/test_engine_orphans.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_code_a_stored_record_names_with_no_key_and_no_registry_entry_is_registered_at_the_adapters_mint'
```
Arm `1-unread`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/orphans.py --control 's/^_SHOWN = 5$/_SHOWN = 1/' --mutation 's/^        except Exception as exc:$/        except KeyError as exc:/' -- uv run pytest tests/test_engine_orphans.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_record_the_scan_cannot_read_is_named_at_error_and_every_other_record_is_read'
```
Arm `1-lrange`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/orphans.py --control 's/^_SHOWN = 5$/_SHOWN = 1/' --mutation 's/^            if str(exc) in _TRANSIENT:$/            if True:/' -- uv run pytest tests/test_engine_orphans.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_record_the_scan_cannot_read_is_named_at_error_and_every_other_record_is_read'
```
Arm `1-decode`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/orphans.py --control 's/^_SHOWN = 5$/_SHOWN = 1/' --mutation 's/^                take(key, instrument_codes, value)$/                take(key, instrument_codes, value.decode().encode())/' -- uv run pytest tests/test_engine_orphans.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_record_the_scan_cannot_read_is_named_at_error_and_every_other_record_is_read'
```
Arm `1-str`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/orphans.py --control 's/^_SHOWN = 5$/_SHOWN = 1/' --mutation 's/^            if not all(isinstance(code, str) for code in codes):$/            if False:/' -- uv run pytest tests/test_engine_orphans.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_record_the_scan_cannot_read_is_named_at_error_and_every_other_record_is_read'
```
Arm `1-code`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/orphans.py --control 's/^PRECISION = 8$/PRECISION = 2/' --mutation 's/^            except Exception as exc:$/            except KeyError as exc:/' -- uv run pytest tests/test_engine_orphans.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_code_the_registry_refuses_is_named_at_error_and_every_other_code_is_registered'
```
Arm `1-budget`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/orphans.py --control 's/the cache was not read in %s/the cache went unread in %s/' --mutation 's/^    for attempt in range(database.number_of_retries + 1):$/    for attempt in range(1):/' -- uv run pytest tests/test_engine_orphans.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_cache_that_never_answers_is_retried_on_the_backings_own_budget_and_the_start_goes_on_unscanned'
```
Arm `1-transient`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/orphans.py --control 's/^PRECISION = 8$/PRECISION = 2/' --mutation 's/^_TRANSIENT = ("LOADING", "MASTERDOWN", "BUSY")$/_TRANSIENT = ()/' -- uv run pytest tests/test_engine_orphans.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_transient_reply_is_retried_as_a_refused_connection_is'
```
Arm `1-reply`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/orphans.py --control 's/orphan currency scan failed, %s/orphan currency scan broke, %s/' --mutation 's/^            if str(exc) not in _TRANSIENT:$/            if False:/' -- uv run pytest tests/test_engine_orphans.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_any_other_reply_is_not_retried_and_the_start_goes_on_unscanned_at_error'
```
Arm `1-fail-open`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/orphans.py --control 's/orphan currency scan failed, %s/orphan currency scan broke, %s/' --mutation 's/^    except Exception as exc:$/    except _Unanswered as exc:/' -- uv run pytest tests/test_engine_orphans.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_defect_in_the_scan_is_logged_at_error_and_the_start_goes_on_unscanned'
```
Arm `1-stop-signal`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/orphans.py --control 's/^    if not config.cache.enabled:$/    if True:/' --mutation 's/^    except Exception as exc:$/    except BaseException as exc:/' -- uv run pytest tests/test_engine_orphans.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_stop_signal_inside_the_scan_is_not_swallowed'
```
Arm `1-disabled`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/orphans.py --control 's/^        return \[\]$/        return [None]/' --mutation 's/^    if not config.cache.enabled:$/    if False:/' -- uv run pytest tests/test_engine_orphans.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_no_cache_backing_means_no_scan'
```
Arm `1-password`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/orphans.py --control 's/^    if not config.cache.enabled:$/    if True:/' --mutation '/^    database = _redis_cache_config(config)$/d; s/^        scan = _read_store(database)$/        scan = _read_store(_redis_cache_config(config))/' -- uv run pytest tests/test_engine_orphans.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_missing_cache_password_refuses_as_the_build_does_before_any_connection'
```
Arm `1-batch`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/orphans.py --control 's/^PRECISION = 8$/PRECISION = 2/' --mutation 's/^        batch = instruments\[start : start + _MGET_BATCH\]$/        batch = instruments[start : start + _MGET_BATCH - 1]/' -- uv run pytest tests/test_engine_orphans.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_store_past_one_scan_page_and_one_mget_batch_is_read_whole'
```
Arm `1-page`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/orphans.py --control 's/^PRECISION = 8$/PRECISION = 2/' --mutation 's/^            if cursor == "0":$/            if True:/' -- uv run pytest tests/test_engine_orphans.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_store_past_one_scan_page_and_one_mget_batch_is_read_whole'
```
Arm `1-lrange-transient`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/orphans.py --control 's/^PRECISION = 8$/PRECISION = 2/' --mutation 's/^            if str(exc) in _TRANSIENT:$/            if False:/' -- uv run pytest tests/test_engine_orphans.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_transient_reply_to_an_account_read_is_retried_and_its_codes_registered'
```
Expected of each: `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 10: Commit the verdicts**, by *Probes*: the message, written to `.tmp/implementer/task1-probes-msg.txt`, a subject `test(engine): Task 1's 19 arm(s) proven by infra/scripts/mutate-probe.sh`, a body of `.tmp/implementer/probes-task-1.txt` whole, then the two trailers the session gives; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/orphan-currency commit --allow-empty -F .tmp/implementer/task1-probes-msg.txt
```
### Task 2: `engine run` calls the scan before the build (spec D1)
**Files:** `cli/engine/command.py`, `tests/test_engine_command.py`.
The call sits beside the build's lazy import, never inside `build_shadow_node`. The case records the scan's and the build's arguments and asserts the order and that both got the one config.
- [ ] **Step 1: `tests/test_engine_command.py`** — one replacement.
Replace in `tests/test_engine_command.py`:
```python

def test_the_faulthandler_re_arm_targets_fd_2_because_the_default_would_disarm_it(tmp_path):
```
with:
```python

def test_run_registers_the_stored_records_orphan_currencies_before_the_node_is_built(tmp_path, monkeypatch):
    """The node's load runs inside `node.run()` and decodes every stored record through the currency registry, so the
    scan that registers a code the store lost the key for runs before the build, with the config the build is given."""
    _run_env(monkeypatch, tmp_path)
    calls: list[object] = []
    monkeypatch.setattr("cli.engine.orphans.register_orphan_currencies", lambda config: calls.append(("scan", config)))
    monkeypatch.setattr("cli.engine.node.build_shadow_node", lambda config: (calls.append(("build", config)), _fake_node())[1])

    result = runner.invoke(app, ["engine", "run"])

    assert result.exit_code == 0, _output(result)
    [(first, scanned), (second, built)] = calls
    assert (first, second, scanned is built) == ("scan", "build", True)


def test_the_faulthandler_re_arm_targets_fd_2_because_the_default_would_disarm_it(tmp_path):
```
- [ ] **Step 2: Red.** Its own call:
```bash
uv run pytest tests/test_engine_command.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_run_registers_the_stored_records_orphan_currencies_before_the_node_is_built
```
Expected: the case fails on `ValueError: not enough values to unpack (expected 2, got 1)`, and the result line `1 failed, 76 deselected`.
- [ ] **Step 3: `cli/engine/command.py`** — one replacement.
Replace in `cli/engine/command.py`:
```python
    from cli.engine.node import build_shadow_node

    node = build_shadow_node(config)
```
with:
```python
    from cli.engine.node import build_shadow_node
    from cli.engine.orphans import register_orphan_currencies

    # Ahead of the build and outside it: `node.run()`'s load fails the whole start on one stored record naming a
    # currency the registry lacks.
    register_orphan_currencies(config)
    node = build_shadow_node(config)
```
- [ ] **Step 4: Green.** Step 2's command again, its own call. Expected: `1 passed, 76 deselected`.
- [ ] **Step 5: Stage, then the gate.** Its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/orphan-currency add cli/engine/command.py tests/test_engine_command.py
```
Then `uv run pre-commit run -a` until clean, and this `add` again where it rewrote a file.
- [ ] **Step 6: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests cli/engine/command.py tests/test_engine_command.py 2>.tmp/implementer/consumers2.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task2-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 7: Commit.** The message, written to `.tmp/implementer/task2-msg.txt`: a subject `feat(engine): engine run registers the store's orphan currencies before it builds the node`; a body saying that `run()` calls `register_orphan_currencies` with the config the build is given, on the line before the build, and that its proof by `infra/scripts/mutate-probe.sh` is the next commit; then the Step 6 command with its file list from `.tmp/implementer/task2-tests.txt`, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
- [ ] **Step 8: The arms, on the committed tree** (*Probes*). First, its own call, the lines each control and each mutation changes:
```bash
n() { sed "$2" "$1" | diff "$1" - | grep -c '^<'; }
n cli/engine/command.py 's/^    register_orphan_currencies(config)$/    register_orphan_currencies(None)/'
n cli/engine/command.py '/^    register_orphan_currencies(config)$/d'
```
Expected: `1`, `1`, one line each, in that order. Then `: > .tmp/implementer/probes-task-2.txt`, its own call, and the 1 arm(s), each its own call:
Arm `2-call`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/command.py --control 's/^    register_orphan_currencies(config)$/    register_orphan_currencies(None)/' --mutation '/^    register_orphan_currencies(config)$/d' -- uv run pytest tests/test_engine_command.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_run_registers_the_stored_records_orphan_currencies_before_the_node_is_built'
```
Expected of each: `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 9: Commit the verdicts**, by *Probes*: the message, written to `.tmp/implementer/task2-probes-msg.txt`, a subject `test(engine): Task 2's 1 arm(s) proven by infra/scripts/mutate-probe.sh`, a body of `.tmp/implementer/probes-task-2.txt` whole, then the two trailers the session gives; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/orphan-currency commit --allow-empty -F .tmp/implementer/task2-probes-msg.txt
```
### Task 3: The restart harness's start calls the scan, and three loopback cases read the heal and its premise (spec D1 to D4, the topic's proof)
**Files:** `tests/cache_restart_child.py`, `tests/test_cache_restart.py`, `tests/slow-cases.txt`.
The child calls the function `engine run` calls, before its own build, and records what it returned; `_Node.run` takes `orphan_scan` and the child's `timeout`. The listing of each loopback case is the basket, a pair `QQQZ/EUR` and the tokenized `AAOIxUSD` of `tests/fixtures/kraken_assetpairs_two_keys.json`, with Kraken's balance `QQQY`. The first case loses three keys after its first start, starts once without the scan and once with it, and reads each key the adapter wrote as its mint; the account case loses `QQQY`'s alone and reads the account's `TYPE`, `LLEN` and row and the start without the scan failing on the account key (spec D3's premise); the position case holds an `EXTERNAL` margin position of 0.5 on `QQQZ/EUR`. The unreachable case reads the scan's own budget running out before the node's, its child given `CHILD_TIMEOUT` and the scan's budget.
- [ ] **Step 1: `tests/test_cache_restart.py`** — 8 replacements, in this order.
Replace in `tests/test_cache_restart.py`:
```python
import pytest

from cli.engine.execgate import ARM_FILE, exec_dir
from cli.engine.execledger import exec_record_path, read_exec_record, validate_exec_record
from cli.engine.executor import _GATE_REFRESH
from cli.engine.probeplan import PLAN_FILENAME
```
with:
```python
import pytest

from cli.config import CacheSettings, EngineConfig
from cli.engine.execgate import ARM_FILE, exec_dir
from cli.engine.execledger import exec_record_path, read_exec_record, validate_exec_record
from cli.engine.executor import _GATE_REFRESH
from cli.engine.node import _CACHE_PASSWORD_VAR, _redis_cache_config
from cli.engine.orphans import CURRENCIES, INSTRUMENT_CURRENCY_FIELDS
from cli.engine.probeplan import PLAN_FILENAME
```
Replace in `tests/test_cache_restart.py`:
```python
BASKET_FIXTURE = Path(__file__).parent / "fixtures" / "kraken_assetpairs_basket.json"
INSTALL = "sudo apt-get install -y valkey-server"
```
with:
```python
BASKET_FIXTURE = Path(__file__).parent / "fixtures" / "kraken_assetpairs_basket.json"
TWO_KEYS_FIXTURE = Path(__file__).parent / "fixtures" / "kraken_assetpairs_two_keys.json"
INSTALL = "sudo apt-get install -y valkey-server"
```
Replace in `tests/test_cache_restart.py`:
```python
        quote: tuple[str, str, str] = SOL_QUOTE,
    ) -> dict:
```
with:
```python
        quote: tuple[str, str, str] = SOL_QUOTE,
        orphan_scan: bool = True,
        timeout: float = CHILD_TIMEOUT,
    ) -> dict:
```
Replace in `tests/test_cache_restart.py`:
```python
            "max_plan_notional_eur": self.max_plan_notional_eur,
        }
```
with:
```python
            "max_plan_notional_eur": self.max_plan_notional_eur,
            "orphan_scan": orphan_scan,
        }
```
Replace in `tests/test_cache_restart.py`:
```python
            result = subprocess.run(argv, capture_output=True, text=True, timeout=CHILD_TIMEOUT, cwd=REPO, env=env)
```
with:
```python
            result = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, cwd=REPO, env=env)
```
Replace in `tests/test_cache_restart.py`:
```python

@pytest.mark.parametrize("shape", ["refused", "silent"])
def test_the_cache_unreachable_at_start_fails_inside_the_budget_without_touching_the_venue(tmp_path, shape):
    """No server runs in either shape, so no server version moves the budget these bounds hold."""
    port, stop = (1, None) if shape == "refused" else _silent_listener()
    node = _Node(tmp_path / "node", port)
    try:
        with lb.serve_with_sockets(_basket_pairs()) as (venue, data, exec_):
            record = node.run(1, venue, data, exec_, window=PHASE1_WINDOW, valkey_port=port)
```
with:
```python

_UNSCANNED = {"refused": "ConnectionRefusedError", "silent": "TimeoutError"}


def _scan_budget(monkeypatch) -> float:
    """The longest the start's orphan scan waits on a cache that never answers, ahead of the node's own budget: each
    attempt's connect and first reply under the backing's two timeouts, and the waits between attempts."""
    monkeypatch.setenv(_CACHE_PASSWORD_VAR, ENGINE_PASSWORD)
    db = _redis_cache_config(EngineConfig(cache=CacheSettings(enabled=True, username=ENGINE_USER)))
    waits = sum(min(db.factor * db.exponent_base**n / 1000, db.max_delay) for n in range(db.number_of_retries))
    return (db.number_of_retries + 1) * (db.connection_timeout + db.response_timeout) + waits


@pytest.mark.parametrize("shape", ["refused", "silent"])
def test_the_cache_unreachable_at_start_fails_inside_the_budget_without_touching_the_venue(tmp_path, monkeypatch, shape):
    """No server runs in either shape, so no server version moves the budget these bounds hold."""
    # The child's timeout carries the scan's budget, spent before the node's own.
    timeout = CHILD_TIMEOUT + _scan_budget(monkeypatch)
    port, stop = (1, None) if shape == "refused" else _silent_listener()
    node = _Node(tmp_path / "node", port)
    try:
        with lb.serve_with_sockets(_basket_pairs()) as (venue, data, exec_):
            record = node.run(1, venue, data, exec_, window=PHASE1_WINDOW, valkey_port=port, timeout=timeout)
```
Replace in `tests/test_cache_restart.py`:
```python
    assert "at_start" not in record  # no strategy started
    assert private_calls == [], private_calls
```
with:
```python
    assert "at_start" not in record  # no strategy started
    # The scan's own budget runs out first, and the start goes on to the node's.
    unscanned = f"orphan currency scan: the cache was not read in 11 attempt(s), the last {_UNSCANNED[shape]}"
    assert (record["registered"], len(_lines(record["log"], unscanned))) == ([], 1), record["log"][-3000:]
    assert private_calls == [], private_calls
```
Replace in `tests/test_cache_restart.py`:
```python
    assert f"order {wire['txid']} is canceled at the venue" in stale, stale
```
with:
```python
    assert f"order {wire['txid']} is canceled at the venue" in stale, stale


# A pair whose base the wheel does not register at import, a tokenized asset's, and a coin only the account holds.
_QQQZ = {"pair": "QQQZEUR", "symbol": "QQQZ/EUR", "instrument": "QQQZ/EUR.KRAKEN"}
_AAOIX = "AAOIxUSD"
_ACCOUNT = "trader-SHADOW-001:accounts:KRAKEN-001"
# A currency field's code, or a Money string's.
_CODES = re.compile(r'"\w*currency":"([^"]+)"|"-?[0-9.]+ ([A-Za-z]+)"')


def _orphan_listing() -> tuple[dict, dict]:
    basket = _basket_pairs()
    pairs = basket | {_QQQZ["pair"]: basket["ADAEUR"] | {"base": "QQQZ", "altname": "QQQZEUR", "wsname": _QQQZ["symbol"]}}
    tokenized = {_AAOIX: json.loads(TWO_KEYS_FIXTURE.read_text())["tokenized"][_AAOIX]}
    return pairs, tokenized


def _orphan_start(node: _Node, n: int, *, scan: bool = True, window: int = PHASE1_WINDOW, positions: dict | None = None) -> dict:
    pairs, tokenized = _orphan_listing()
    with _venue(pairs) as (venue, data, exec_):
        venue.tokenized_asset_pairs = tokenized
        venue.balances = {"ZEUR": lb.balance("1000.00000000"), "QQQY": lb.balance("5.00000000")}
        venue.positions.update(positions or {})
        return node.run(n, venue, data, exec_, window=window, orphan_scan=scan)


def _get(port: int, key: str) -> str | None:
    return _resp(port, ADMIN_USER, ADMIN_PASSWORD, "GET", key)


def _lost_load(key: str, code: str) -> str:
    return (
        "run raised RuntimeError: Failed to load persistent cache: failed to load Redis cache data: failed to restore "
        f"Redis cache key '{key}': Failed to convert value to target type: Unknown currency: {code}"
    )


def test_a_store_that_lost_the_currency_keys_of_a_pair_a_tokenized_asset_and_the_account_loads_and_the_start_writes_them(tmp_path):
    lost = {
        "AAOIx": "trader-SHADOW-001:instruments:AAOIx/USD.KRAKEN",
        "QQQY": _ACCOUNT,
        "QQQZ": f"trader-SHADOW-001:instruments:{_QQQZ['instrument']}",
    }
    valkey = _Valkey(tmp_path / "valkey")
    try:
        valkey.start()
        node = _Node(tmp_path / "node", valkey.port)
        first = _orphan_start(node, 1)
        written = {code: _get(valkey.port, f"{CURRENCIES}{code}") for code in lost}
        variants = {next(iter(json.loads(_get(valkey.port, key)))) for key in _keys(valkey.port) if ":instruments:" in key}
        deleted = [_resp(valkey.port, ADMIN_USER, ADMIN_PASSWORD, "DEL", f"{CURRENCIES}{code}") for code in lost]
        unscanned = _orphan_start(node, 2, scan=False)
        scanned = _orphan_start(node, 3)
        rewritten = {code: _get(valkey.port, f"{CURRENCIES}{code}") for code in lost}
        healed = _orphan_start(node, 4)
    finally:
        valkey.stop()

    assert (first["errors"], deleted) == ([], [1, 1, 1]), first["errors"]
    assert {code: json.loads(record) for code, record in written.items()} == {
        code: {"code": code, "precision": 8, "iso4217": 0, "name": code, "currency_type": "CRYPTO"} for code in lost
    }, f"{_BUMP}: the adapter no longer stores a code it does not know as the mint the scan registers: {written}"
    assert variants == set(INSTRUMENT_CURRENCY_FIELDS), (
        f"{_BUMP}: a listing of both AssetPairs classes no longer stores exactly the instrument variants the scan reads: "
        f"{sorted(variants)}"
    )
    assert unscanned["errors"] in [[_lost_load(key, code)] for code, key in lost.items()], unscanned["errors"]
    assert scanned["errors"] == [], f"{_BUMP}: a start that registers the lost codes no longer loads the store"
    assert (scanned["registered"], rewritten) == (sorted(lost), written), (
        f"{_BUMP}: the start no longer registers exactly the lost codes, or its connect no longer writes each key back "
        f"as the adapter first wrote it: {scanned['registered']}, {rewritten}"
    )
    registrations = [line.split(" - ", 1)[1] for line in _lines(scanned["log"], " WARNING ") if "orphan currency " in line]
    assert registrations == [
        f"orphan currency {code} registered at precision 8: the store holds no key for it and 1 stored record(s) name it, {key}"
        for code, key in sorted(lost.items())
    ]
    assert (healed["errors"], healed["registered"]) == ([], [])


def test_an_account_whose_currency_key_was_lost_fails_the_whole_load_on_the_account_without_the_scan(tmp_path):
    valkey = _Valkey(tmp_path / "valkey")
    try:
        valkey.start()
        node = _Node(tmp_path / "node", valkey.port)
        first = _orphan_start(node, 1)
        shape = [_resp(valkey.port, ADMIN_USER, ADMIN_PASSWORD, word, _ACCOUNT) for word in ("TYPE", "LLEN")]
        rows = _resp(valkey.port, ADMIN_USER, ADMIN_PASSWORD, "LRANGE", _ACCOUNT, "0", "-1")
        deleted = _resp(valkey.port, ADMIN_USER, ADMIN_PASSWORD, "DEL", f"{CURRENCIES}QQQY")
        unscanned = _orphan_start(node, 2, scan=False)
    finally:
        valkey.stop()

    assert (first["errors"], deleted) == ([], 1), first["errors"]
    named = [
        (row["base_currency"], sorted(b["currency"] for b in row["balances"]), row["margins"]) for row in map(json.loads, rows)
    ]
    assert (shape, named) == (["list", 1], [(None, ["EUR", "QQQY"], [])]), (
        f"{_BUMP}: the stored account is no longer one list row naming its codes in the fields the scan reads: {shape}, {named}"
    )
    assert unscanned["errors"] == [_lost_load(_ACCOUNT, "QQQY")], (
        f"{_BUMP}: an account row naming a code the store lost no longer fails the whole load on the account key: "
        f"{unscanned['errors']}"
    )


def test_a_position_open_on_the_instrument_whose_currency_key_was_lost_is_restored_by_the_scanned_start(tmp_path):
    row = dict(lb.margin_position(_QQQZ["pair"], volume="0.50000000", time=time.time()), ordertxid=HAND_TXID, cost="75.00000")
    held = [(f"{_QQQZ['instrument']}-EXTERNAL", "EXTERNAL", "0.5")]
    valkey = _Valkey(tmp_path / "valkey")
    try:
        valkey.start()
        node = _Node(tmp_path / "node", valkey.port)
        first = _orphan_start(node, 1, window=PHASE2_WINDOW, positions={"THANDP-AAAAA-BBBBBB": row})
        # The order and position records name no currency their instrument does not. The position's replay reads the
        # instrument record beside the instrument's own load, so the start without the scan fails on whichever of the
        # two reads fails first; `naming` also admits the order's key, which cannot fail: an order decodes without its
        # instrument.
        named: dict[str, set[str]] = {}
        naming = [f"trader-SHADOW-001:instruments:{_QQQZ['instrument']}"]
        for key in _keys(valkey.port):
            collection = key.split(":")[1]
            if collection in ("orders", "positions"):
                rows = "".join(_resp(valkey.port, ADMIN_USER, ADMIN_PASSWORD, "LRANGE", key, "0", "-1"))
                named.setdefault(collection, set()).update(code for pair in _CODES.findall(rows) for code in pair if code)
                naming += [key] if "QQQZ" in rows else []
        deleted = _resp(valkey.port, ADMIN_USER, ADMIN_PASSWORD, "DEL", f"{CURRENCIES}QQQZ")
        unscanned = _orphan_start(node, 2, scan=False, window=PHASE2_WINDOW, positions={"THANDP-AAAAA-BBBBBB": row})
        scanned = _orphan_start(node, 3, window=PHASE2_WINDOW, positions={"THANDP-AAAAA-BBBBBB": row})
        rewritten = _get(valkey.port, f"{CURRENCIES}QQQZ")
    finally:
        valkey.stop()

    def open_held(record: dict) -> list[tuple]:
        return [(p["id"], p["strategy_id"], p["signed_qty"]) for p in record["at_start"]["positions"] if p["is_open"]]

    assert (first["errors"], open_held(first), deleted) == ([], held, 1), first["errors"]
    codes = set().union(*named.values())
    assert (sorted(named), bool(codes), codes <= {"QQQZ", "EUR"}) == (["orders", "positions"], True, True), named
    assert unscanned["errors"] in [[_lost_load(key, "QQQZ")] for key in naming], unscanned["errors"]
    assert scanned["errors"] == [], (
        f"{_BUMP}: a start over a position open on the instrument whose currency key was lost no longer loads once the "
        "code is registered"
    )
    assert (scanned["registered"], open_held(scanned), rewritten is not None) == (["QQQZ"], held, True)
    assert _restore_lines(scanned["log"]) == [
        "0 order(s), 1 position(s) restored",
        f"position {_QQQZ['instrument']} 0.5 @ 150 (EXTERNAL)",
    ]
```
- [ ] **Step 2: `tests/slow-cases.txt`** — 3 replacements, in this order.
Replace in `tests/slow-cases.txt`:
```text
tests/test_cache_restart.py::test_a_part_fill_racing_the_startup_passs_cancel_by_txid_is_dropped_by_the_library_and_the_re_read_pass_books_it
tests/test_cache_restart.py::test_a_position_the_library_booked_is_counted_and_a_hand_orders_is_not
```
with:
```text
tests/test_cache_restart.py::test_a_part_fill_racing_the_startup_passs_cancel_by_txid_is_dropped_by_the_library_and_the_re_read_pass_books_it
tests/test_cache_restart.py::test_a_position_open_on_the_instrument_whose_currency_key_was_lost_is_restored_by_the_scanned_start
tests/test_cache_restart.py::test_a_position_the_library_booked_is_counted_and_a_hand_orders_is_not
```
Replace in `tests/slow-cases.txt`:
```text
tests/test_cache_restart.py::test_a_start_holds_the_venues_floor_over_the_stored_instrument
tests/test_cache_restart.py::test_a_submission_kraken_never_acknowledged_is_cancelled_by_its_client_id_and_ends_revoked
```
with:
```text
tests/test_cache_restart.py::test_a_start_holds_the_venues_floor_over_the_stored_instrument
tests/test_cache_restart.py::test_a_store_that_lost_the_currency_keys_of_a_pair_a_tokenized_asset_and_the_account_loads_and_the_start_writes_them
tests/test_cache_restart.py::test_a_submission_kraken_never_acknowledged_is_cancelled_by_its_client_id_and_ends_revoked
```
Replace in `tests/slow-cases.txt`:
```text
tests/test_cache_restart.py::test_a_trade_frame_on_a_restored_opener_racing_the_passs_cancel_is_booked_twice_and_the_row_settles_at_the_venues_figure[without-order_qty]
tests/test_cache_restart.py::test_an_adopted_orders_cancel_kraken_executed_in_silence_marks_its_row_ambiguous_at_warning_and_the_pass_settles_it
```
with:
```text
tests/test_cache_restart.py::test_a_trade_frame_on_a_restored_opener_racing_the_passs_cancel_is_booked_twice_and_the_row_settles_at_the_venues_figure[without-order_qty]
tests/test_cache_restart.py::test_an_account_whose_currency_key_was_lost_fails_the_whole_load_on_the_account_without_the_scan
tests/test_cache_restart.py::test_an_adopted_orders_cancel_kraken_executed_in_silence_marks_its_row_ambiguous_at_warning_and_the_pass_settles_it
```
- [ ] **Step 3: Red.** Its own call, under a minute:
```bash
uv run pytest tests/test_cache_restart.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 3 -k "lost_the_currency_keys or whose_currency_key_was_lost or (cache_unreachable and refused)"
```
Expected: `3 failed, 1 passed`. The pair-and-account case and the position case fail on their scanned start, whose error is still the library's, `… Unknown currency: <code>`, and the unreachable `refused` shape fails on `KeyError: 'registered'`. In the pair-and-account case and the position case the start without the scan, the case's own control, passes its assertion first, which admits the key of each stored record naming a lost code, the load reading them together: in the first the two instruments' and the account's, and in the second the instrument's, the position's, whose replay reads the instrument record, and the order's, which cannot fail, a stored order decoding without its instrument. The account case passes: it reads the library without the scan, the premise the scan's account read stands on (spec D3), and reads the same before the child's call and after it.
- [ ] **Step 4: `tests/cache_restart_child.py`** — 2 replacements, in this order.
Replace in `tests/cache_restart_child.py`:
```python
from cli.engine import node as node_module  # noqa: E402
from cli.engine.venue import VenueStatus  # noqa: E402
```
with:
```python
from cli.engine import node as node_module  # noqa: E402
from cli.engine import orphans as orphans_module  # noqa: E402
from cli.engine.venue import VenueStatus  # noqa: E402
```
Replace in `tests/cache_restart_child.py`:
```python
    executor_module.set_executor_hooks(metrics=METRICS)
    started = time.monotonic()
```
with:
```python
    executor_module.set_executor_hooks(metrics=METRICS)
    # Ahead of the build; `orphan_scan` false is the start without the scan, the case's control.
    RECORD["registered"] = orphans_module.register_orphan_currencies(config) if CONFIG["orphan_scan"] else None
    started = time.monotonic()
```
- [ ] **Step 5: Green.** Step 3's command again, its own call. Expected: `4 passed`.
- [ ] **Step 6: The harness whole.** Its own call, about seven minutes; a run that would pass the call's limit is split by `-k` into parts, each its own call:
```bash
ZCRYPTO_RERUN_SLOW=1 uv run pytest tests/test_cache_restart.py -n 4 -m "not retired" --durations=30 -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Expected: a result line with `passed` and no `failed` or `error`; the `silent` shape's duration goes into the message, the child's timeout for that case being `CHILD_TIMEOUT` and the scan's budget, `_scan_budget`.
- [ ] **Step 7: Stage, then the gate.** Its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/orphan-currency add tests/cache_restart_child.py tests/test_cache_restart.py tests/slow-cases.txt
```
Then `uv run pre-commit run -a` until clean, and this `add` again where it rewrote a file.
- [ ] **Step 8: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests tests/cache_restart_child.py tests/test_cache_restart.py tests/slow-cases.txt 2>.tmp/implementer/consumers3.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task3-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 9: Commit.** The message, written to `.tmp/implementer/task3-msg.txt`: a subject `test(engine): the restart harness's start registers lost currency keys, a position open included`; a body saying that the child calls `register_orphan_currencies` before its build as `engine run` does, `orphan_scan` off being a case's control start, that the three loopback cases lose the currency keys of a pair, a tokenized asset and the account, of the account alone, and of a pair with an `EXTERNAL` position open, and read the library's failure without the scan, on the account's own key where it alone lost its key, and the load, the restore and each key written back as the adapter's mint with it, that the unreachable case reads the scan's WARNING under a child timeout carrying the scan's budget, `probe skipped: slow case` for the three new cases, and that the arm through the `refused` shape is the next commit; then the Step 6 command and its result line with the `silent` shape's duration, and the Step 8 command with its file list from `.tmp/implementer/task3-tests.txt`, each in a code span with its result line; then the two trailers the session gives. Commit, its own call.
- [ ] **Step 10: The arms, on the committed tree** (*Probes*). First, its own call, the lines each control and each mutation changes:
```bash
n() { sed "$2" "$1" | diff "$1" - | grep -c '^<'; }
n tests/cache_restart_child.py 's/^    RECORD\["registered"\] = orphans_module.register_orphan_currencies(config) if CONFIG\["orphan_scan"\] else None$/    RECORD["registered"] = None/'
n tests/cache_restart_child.py 's/^    RECORD\["registered"\] = orphans_module.register_orphan_currencies(config) if CONFIG\["orphan_scan"\] else None$/    RECORD["registered"] = []/'
```
Expected: `1`, `1`, one line each, in that order. Then `: > .tmp/implementer/probes-task-3.txt`, its own call, and the 1 arm(s), each its own call:
Arm `3-child`:
```bash
infra/scripts/mutate-probe.sh --file tests/cache_restart_child.py --control 's/^    RECORD\["registered"\] = orphans_module.register_orphan_currencies(config) if CONFIG\["orphan_scan"\] else None$/    RECORD["registered"] = None/' --mutation 's/^    RECORD\["registered"\] = orphans_module.register_orphan_currencies(config) if CONFIG\["orphan_scan"\] else None$/    RECORD["registered"] = []/' -- uv run pytest tests/test_cache_restart.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_the_cache_unreachable_at_start_fails_inside_the_budget_without_touching_the_venue and refused'
```
Expected of each: `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 11: Commit the verdicts**, by *Probes*: the message, written to `.tmp/implementer/task3-probes-msg.txt`, a subject `test(engine): Task 3's 1 arm(s) proven by infra/scripts/mutate-probe.sh`, a body of `.tmp/implementer/probes-task-3.txt` whole, then the two trailers the session gives; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/orphan-currency commit --allow-empty -F .tmp/implementer/task3-probes-msg.txt
```
### Task 4: The read-only `orphans` mode of the clear's script (spec D7, *owner's*)
**Files:** `infra/scripts/cache-prefix-clear.py`, `tests/test_cache_prefix_clear.py`.
The mode reads through the proxy's namespace as the clear's modes do, with the clear's own `Cache` client, and prints the footprints: every code with no key, known to the wheel or not. It reads each record as the engine's scan does (spec D4): a value decoded inside the read of its key, a currency field that is not a string, and an account key the cache answers with an error reply are each one record named; it reads once where the engine's scan retries, so a transient reply to an account's `LRANGE` names the account `not read`, and to any other command refuses the read, exit 1 either way (spec D7). Its cases run under the engine's ACL line less every write, so a write the mode sent is refused, not stored (spec D7).
- [ ] **Step 1: `tests/test_cache_prefix_clear.py`** — one replacement.
Replace in `tests/test_cache_prefix_clear.py`:
```python
    assert log.read_text().splitlines() == ["inspect|--format|{{.State.Pid}}|zcrypto-cache-proxy|"]
```
with:
```python
    assert log.read_text().splitlines() == ["inspect|--format|{{.State.Pid}}|zcrypto-cache-proxy|"]


def _orphan_store(port: int) -> None:
    """A store for both readers: codes with no key on instruments of the two variants the listing stores, the
    tokenized asset's quote among them, and in each of an account's three fields on its older row, its newest naming
    EUR alone; a code with its key; a variant neither reads; a value that is not UTF-8; a currency field that is not a
    string; an account row that is no record; and an account key that is no list."""
    from tests.test_engine_orphans import _account, _instrument, _undecodable

    strings = {
        "trader-SHADOW-001:instruments:QQQZ/EUR.KRAKEN": _instrument("CurrencyPair", "QQQZ", "EUR"),
        "trader-SHADOW-001:instruments:AAOIx/USD.KRAKEN": _instrument("TokenizedAsset", "AAOIx", "USD"),
        "trader-SHADOW-001:instruments:QQQK/EUR.KRAKEN": _instrument("CurrencyPair", "QQQK", "EUR"),
        "trader-SHADOW-001:currencies:QQQK": "{}",
        "trader-SHADOW-001:currencies:EUR": "{}",
        "trader-SHADOW-001:instruments:XBTUSD.KRAKEN": _instrument("CryptoPerpetual", "QQQP", "USD"),
        "trader-SHADOW-001:instruments:QQQN/EUR.KRAKEN": '{"CurrencyPair": {"base_currency": null, "quote_currency": "EUR"}}',
        "trader-SHADOW-001:accounts:KRAKEN-003": "{}",
    }
    for key, value in strings.items():
        _resp(port, ADMIN_USER, ADMIN_PASSWORD, "SET", key, value)
    _undecodable(port, "trader-SHADOW-001:instruments:QQQU/EUR.KRAKEN")
    _resp(
        port,
        ADMIN_USER,
        ADMIN_PASSWORD,
        "RPUSH",
        "trader-SHADOW-001:accounts:KRAKEN-001",
        _account("QQQY", "EUR", margins=("QQQM",), base="QQQB"),
        _account("EUR"),
    )
    _resp(port, ADMIN_USER, ADMIN_PASSWORD, "RPUSH", "trader-SHADOW-001:accounts:KRAKEN-002", "{}")


def test_orphans_names_each_code_with_no_key_and_each_record_it_cannot_read_and_writes_nothing(tmp_path, capsys):
    from tests.test_engine_orphans import _read_only

    server = _read_only(tmp_path / "valkey")
    server.start()
    try:
        _orphan_store(server.port)
        before = _keys(server.port)
        rc, out = _run(capsys, _host(tmp_path, server), "orphans")
        after = _keys(server.port)
    finally:
        server.stop()

    assert rc == 1 and after == before, out
    assert out.splitlines()[1:] == [
        "instruments 6, accounts 3, currency keys 2",
        "orphan AAOIx: trader-SHADOW-001:instruments:AAOIx/USD.KRAKEN",
        "orphan QQQB: trader-SHADOW-001:accounts:KRAKEN-001",
        "orphan QQQM: trader-SHADOW-001:accounts:KRAKEN-001",
        "orphan QQQY: trader-SHADOW-001:accounts:KRAKEN-001",
        "orphan QQQZ: trader-SHADOW-001:instruments:QQQZ/EUR.KRAKEN",
        "orphan USD: trader-SHADOW-001:instruments:AAOIx/USD.KRAKEN",
        "not read: trader-SHADOW-001:accounts:KRAKEN-002 (KeyError: 'balances')",
        "not read: trader-SHADOW-001:accounts:KRAKEN-003 (the cache answered WRONGTYPE)",
        "not read: trader-SHADOW-001:instruments:QQQN/EUR.KRAKEN (ValueError: a currency field that is not a string: "
        "['EUR', None])",
        "not read: trader-SHADOW-001:instruments:QQQU/EUR.KRAKEN (UnicodeDecodeError: 'utf-8' codec can't decode byte "
        "0xff in position 0: invalid start byte)",
        "not read: trader-SHADOW-001:instruments:XBTUSD.KRAKEN (ValueError: no row for the variant CryptoPerpetual)",
        "orphans 6, not read 5",
    ]


def test_orphans_reads_a_store_with_no_orphan_as_a_pass(tmp_path, capsys):
    from tests.test_engine_orphans import _read_only

    server = _read_only(tmp_path / "valkey")
    server.start()
    try:
        _resp(
            server.port,
            ADMIN_USER,
            ADMIN_PASSWORD,
            "SET",
            "trader-SHADOW-001:instruments:BTC/EUR.KRAKEN",
            '{"CurrencyPair": {"base_currency": "BTC", "quote_currency": "EUR"}}',
        )
        for code in ("BTC", "EUR"):
            _resp(server.port, ADMIN_USER, ADMIN_PASSWORD, "SET", f"trader-SHADOW-001:currencies:{code}", "{}")
        rc, out = _run(capsys, _host(tmp_path, server), "orphans")
    finally:
        server.stop()

    assert (rc, out.splitlines()[-1]) == (0, "orphans 0, not read 0"), out


def test_orphans_and_the_engines_scan_read_one_store_alike(tmp_path, monkeypatch, capsys):
    """The host's reader has no registry: it names every code with no key, and the engine's scan, before its strict
    lookup, holds the same codes against the same keys and leaves the same records unread."""
    from cli.config import CacheSettings, EngineConfig
    from cli.engine import node, orphans
    from tests.test_engine_orphans import _read_only

    server = _read_only(tmp_path / "valkey")
    server.start()
    try:
        _orphan_store(server.port)
        _, out = _run(capsys, _host(tmp_path, server), "orphans")
        monkeypatch.setenv(node._CACHE_PASSWORD_VAR, ENGINE_PASSWORD)
        config = EngineConfig(cache=CacheSettings(enabled=True, host="127.0.0.1", port=server.port, username="engine"))
        store = orphans._Store(node._redis_cache_config(config))
        try:
            scan = orphans._scan(store)
        finally:
            store.close()
    finally:
        server.stop()

    host_orphans = {
        line.split(": ", 1)[0].removeprefix("orphan "): line.split(": ", 1)[1]
        for line in out.splitlines()
        if line.startswith("orphan ")
    }
    host_unread = sorted(line.removeprefix("not read: ") for line in out.splitlines() if line.startswith("not read: "))
    assert host_orphans == {code: ", ".join(sorted(keys)) for code, keys in scan.orphans.items()}
    assert host_unread == sorted(scan.unread)
```
- [ ] **Step 2: Red.** Its own call:
```bash
uv run pytest tests/test_cache_prefix_clear.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k orphans
```
Expected: `3 failed, 12 deselected`: the script refuses the mode it does not have, `REFUSED: usage: inventory | clear <list-file> | verify <dbsize-before> <deleted>`, so no case reads the lines it asserts.
- [ ] **Step 3: `infra/scripts/cache-prefix-clear.py`** — 8 replacements, in this order.
Replace in `infra/scripts/cache-prefix-clear.py`:
```python
    ssh zcrypto sudo python3 - verify <dbsize-before> <deleted> < infra/scripts/cache-prefix-clear.py

```
with:
```python
    ssh zcrypto sudo python3 - verify <dbsize-before> <deleted> < infra/scripts/cache-prefix-clear.py
and, on its own, read-only and the engine running or not:
    ssh zcrypto sudo python3 - orphans < infra/scripts/cache-prefix-clear.py

```
Replace in `infra/scripts/cache-prefix-clear.py`:
```python
  verify     no key left under the prefix, and DBSIZE the inventory's less the deleted count.

```
with:
```python
  verify     no key left under the prefix, and DBSIZE the inventory's less the deleted count.
  orphans    each currency code a stored instrument or account record names that has no currency key, with the keys
             naming it, and each record it cannot read; writes nothing.

```
Replace in `infra/scripts/cache-prefix-clear.py`:
```python

Exit: 0 done, 1 refused or a check that did not pass, 2 failed (the exception's type is printed, nothing else).
"""
```
with:
```python

Exit: 0 done, 1 refused or a check that did not pass -- an orphan or a record not read among them -- 2 failed (the
exception's type is printed, nothing else).
"""
```
Replace in `infra/scripts/cache-prefix-clear.py`:
```python

import os
```
with:
```python

import json
import os
```
Replace in `infra/scripts/cache-prefix-clear.py`:
```python
PREFIX = "trader-SHADOW-001:"
POSITIONS_OPEN = f"{PREFIX}index:positions_open"
```
with:
```python
PREFIX = "trader-SHADOW-001:"
CURRENCIES = f"{PREFIX}currencies:"
INSTRUMENTS = f"{PREFIX}instruments:"
ACCOUNTS = f"{PREFIX}accounts:"
# `cli/engine/orphans.py`'s set, restated for a host that runs no `cli`: `tests/test_cache_prefix_clear.py` holds the
# two readers to one answer over one store.
INSTRUMENT_CURRENCY_FIELDS = {
    "CurrencyPair": ("base_currency", "quote_currency"),
    "TokenizedAsset": ("base_currency", "quote_currency"),
}
POSITIONS_OPEN = f"{PREFIX}index:positions_open"
```
Replace in `infra/scripts/cache-prefix-clear.py`:
```python
SHOWN = 20
USAGE = "usage: inventory | clear <list-file> | verify <dbsize-before> <deleted>"

```
with:
```python
SHOWN = 20
USAGE = "usage: inventory | clear <list-file> | verify <dbsize-before> <deleted> | orphans"

```
Replace in `infra/scripts/cache-prefix-clear.py`:
```python

def main(argv: list[str], host: Host = Host()) -> int:
```
with:
```python

def instrument_codes(record: str) -> set[str]:
    [(variant, body)] = json.loads(record).items()
    fields = INSTRUMENT_CURRENCY_FIELDS.get(variant)
    if fields is None:
        raise ValueError(f"no row for the variant {variant}")
    return {body[name] for name in fields}


def account_codes(row: str) -> set[str]:
    state = json.loads(row)
    codes = {balance["currency"] for balance in state["balances"]} | {margin["currency"] for margin in state["margins"]}
    if state["base_currency"] is not None:
        codes.add(state["base_currency"])
    return codes


def orphans(host: Host) -> int:
    cache = Cache(host)
    cache.primary()
    keys = cache.keys()
    held = {k[len(CURRENCIES) :] for k in keys if k.startswith(CURRENCIES)}
    instruments = sorted(k for k in keys if k.startswith(INSTRUMENTS))
    accounts = sorted(k for k in keys if k.startswith(ACCOUNTS))
    found: dict[str, set[str]] = {}
    unread: list[str] = []

    def take(key: str, read, record: bytes) -> None:
        try:
            codes = read(record.decode())
            if not all(isinstance(code, str) for code in codes):
                raise ValueError(f"a currency field that is not a string: {sorted(codes, key=repr)}")
        except Exception as exc:
            unread.append(f"{key} ({type(exc).__name__}: {exc})")
            return
        for code in codes - held:
            found.setdefault(code, set()).add(key)

    for start in range(0, len(instruments), 500):
        batch = instruments[start : start + 500]
        for key, record in zip(batch, cache("MGET", *batch)):
            if record is not None:
                take(key, instrument_codes, record)
    for key in accounts:
        try:
            rows = cache("LRANGE", key, 0, -1)
        except ErrorReply as exc:
            unread.append(f"{key} (the cache answered {exc.word()})")
            continue
        for row in rows:
            take(key, account_codes, row)
    print(f"instruments {len(instruments)}, accounts {len(accounts)}, currency keys {len(held)}")
    for code in sorted(found):
        print(f"orphan {code}: {', '.join(sorted(found[code]))}")
    for line in sorted(unread):
        print(f"not read: {line}")
    print(f"orphans {len(found)}, not read {len(unread)}")
    return 0 if not found and not unread else 1


def main(argv: list[str], host: Host = Host()) -> int:
```
Replace in `infra/scripts/cache-prefix-clear.py`:
```python
            return verify(host, int(args[0]), int(args[1]))
        raise Refused(USAGE)
```
with:
```python
            return verify(host, int(args[0]), int(args[1]))
        if mode == "orphans" and not args:
            return orphans(host)
        raise Refused(USAGE)
```
- [ ] **Step 4: Green.** Step 2's command again, its own call. Expected: `3 passed, 12 deselected`.
- [ ] **Step 5: Stage, then the gate.** Its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/orphan-currency add infra/scripts/cache-prefix-clear.py tests/test_cache_prefix_clear.py
```
Then `uv run pre-commit run -a` until clean, and this `add` again where it rewrote a file.
- [ ] **Step 6: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests infra/scripts/cache-prefix-clear.py tests/test_cache_prefix_clear.py 2>.tmp/implementer/consumers4.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task4-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 7: Commit.** The message, written to `.tmp/implementer/task4-msg.txt`: a subject `feat(infra): cache-prefix-clear.py orphans reads the store's orphan currencies, writing nothing`; a body saying that the mode names each code a stored instrument or account record names with no currency key, and each record it cannot read, a value that is not UTF-8, a field that is not a string and an account key that is no list included, exits 1 on either, that its cases run under the engine's ACL line less every write, and that one planted store read by the mode and by the engine's scan reads alike, and that its proof by `infra/scripts/mutate-probe.sh` is the next commit; then the Step 6 command with its file list from `.tmp/implementer/task4-tests.txt`, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
- [ ] **Step 8: The arms, on the committed tree** (*Probes*). First, its own call, the lines each control and each mutation changes:
```bash
n() { sed "$2" "$1" | diff "$1" - | grep -c '^<'; }
n infra/scripts/cache-prefix-clear.py 's/^            unread.append(f"{key} ({type(exc).__name__}: {exc})")$/            unread.append(key)/'
n infra/scripts/cache-prefix-clear.py 's/^        for code in codes - held:$/        for code in codes:/'
n infra/scripts/cache-prefix-clear.py 's/^    return 0 if not found and not unread else 1$/    return 0/'
n infra/scripts/cache-prefix-clear.py '/^INSTRUMENT_CURRENCY_FIELDS = {$/,/^}$/{/"TokenizedAsset"/d}'
n infra/scripts/cache-prefix-clear.py 's/^                take(key, instrument_codes, record)$/                take(key, instrument_codes, record) or cache("SET", key, record)/'
n infra/scripts/cache-prefix-clear.py 's/^            unread.append(f"{key} (the cache answered {exc.word()})")$/            raise/'
n infra/scripts/cache-prefix-clear.py 's/^                take(key, instrument_codes, record)$/                take(key, instrument_codes, record.decode().encode())/'
n infra/scripts/cache-prefix-clear.py 's/^            if not all(isinstance(code, str) for code in codes):$/            if False:/'
```
Expected: `1`, `1`, `1`, `1`, `1`, `1`, `1`, `1`, one line each, in that order. Then `: > .tmp/implementer/probes-task-4.txt`, its own call, and the 7 arm(s), each its own call:
Arm `4-held`:
```bash
infra/scripts/mutate-probe.sh --file infra/scripts/cache-prefix-clear.py --control 's/^            unread.append(f"{key} ({type(exc).__name__}: {exc})")$/            unread.append(key)/' --mutation 's/^        for code in codes - held:$/        for code in codes:/' -- uv run pytest tests/test_cache_prefix_clear.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_orphans_names_each_code_with_no_key_and_each_record_it_cannot_read_and_writes_nothing'
```
Arm `4-exit`:
```bash
infra/scripts/mutate-probe.sh --file infra/scripts/cache-prefix-clear.py --control 's/^            unread.append(f"{key} ({type(exc).__name__}: {exc})")$/            unread.append(key)/' --mutation 's/^    return 0 if not found and not unread else 1$/    return 0/' -- uv run pytest tests/test_cache_prefix_clear.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_orphans_names_each_code_with_no_key_and_each_record_it_cannot_read_and_writes_nothing'
```
Arm `4-parity`:
```bash
infra/scripts/mutate-probe.sh --file infra/scripts/cache-prefix-clear.py --control 's/^            unread.append(f"{key} ({type(exc).__name__}: {exc})")$/            unread.append(key)/' --mutation '/^INSTRUMENT_CURRENCY_FIELDS = {$/,/^}$/{/"TokenizedAsset"/d}' -- uv run pytest tests/test_cache_prefix_clear.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_orphans_and_the_engines_scan_read_one_store_alike'
```
Arm `4-write`:
```bash
infra/scripts/mutate-probe.sh --file infra/scripts/cache-prefix-clear.py --control 's/^            unread.append(f"{key} ({type(exc).__name__}: {exc})")$/            unread.append(key)/' --mutation 's/^                take(key, instrument_codes, record)$/                take(key, instrument_codes, record) or cache("SET", key, record)/' -- uv run pytest tests/test_cache_prefix_clear.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_orphans_names_each_code_with_no_key_and_each_record_it_cannot_read_and_writes_nothing'
```
Arm `4-lrange`:
```bash
infra/scripts/mutate-probe.sh --file infra/scripts/cache-prefix-clear.py --control 's/^            unread.append(f"{key} ({type(exc).__name__}: {exc})")$/            unread.append(key)/' --mutation 's/^            unread.append(f"{key} (the cache answered {exc.word()})")$/            raise/' -- uv run pytest tests/test_cache_prefix_clear.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_orphans_names_each_code_with_no_key_and_each_record_it_cannot_read_and_writes_nothing'
```
Arm `4-decode`:
```bash
infra/scripts/mutate-probe.sh --file infra/scripts/cache-prefix-clear.py --control 's/^            unread.append(f"{key} ({type(exc).__name__}: {exc})")$/            unread.append(key)/' --mutation 's/^                take(key, instrument_codes, record)$/                take(key, instrument_codes, record.decode().encode())/' -- uv run pytest tests/test_cache_prefix_clear.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_orphans_names_each_code_with_no_key_and_each_record_it_cannot_read_and_writes_nothing'
```
Arm `4-str`:
```bash
infra/scripts/mutate-probe.sh --file infra/scripts/cache-prefix-clear.py --control 's/^            unread.append(f"{key} ({type(exc).__name__}: {exc})")$/            unread.append(key)/' --mutation 's/^            if not all(isinstance(code, str) for code in codes):$/            if False:/' -- uv run pytest tests/test_cache_prefix_clear.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_orphans_names_each_code_with_no_key_and_each_record_it_cannot_read_and_writes_nothing'
```
Expected of each: `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 9: Commit the verdicts**, by *Probes*: the message, written to `.tmp/implementer/task4-probes-msg.txt`, a subject `test(infra): Task 4's 7 arm(s) proven by infra/scripts/mutate-probe.sh`, a body of `.tmp/implementer/probes-task-4.txt` whole, then the two trailers the session gives; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/orphan-currency commit --allow-empty -F .tmp/implementer/task4-probes-msg.txt
```
### Task 5: The runbooks say what the store now does (spec D9, the topic's (g))
**Files:** `infra/runbooks/cache.md`, `infra/runbooks/engine-procedures.md`, `infra/runbooks/engine.md`.
No guard changes and no probe is owed.
- [ ] **Step 1: Read `.claude/skills/zcrypto-refine-rules/SKILL.md` with the Read tool**, its *Before you write guidance* and its universal test, for what it asks of an edit to a top-level runbook page; never through the Skill tool, whose load would switch the session to the `fable` its front matter pins, against the owner's ruling of 2026-12-08T21:02:19.773Z (*Global Constraints*). `tests/test_guidance_guard.py` in Step 6's command is the mechanical check.
- [ ] **Step 2: `infra/runbooks/cache.md`** — 4 replacements, in this order.
Replace in `infra/runbooks/cache.md`:
```text

The engine's link to the cache was cut, or closed idle, and not yet re-made. The library holds two connections through the proxy from a start that was never cut — the load's, which idles once the store is read, and the writer's — and reconnects lazily: the next write after a cut fails and is dropped, the write after that opens a fresh connection for the writer, and the load's connection never comes back, so a healthy engine reads 2 sessions from a start never cut, until the load's idle close on its 24th day, and 1 after a cut. Both connections ride the one route the proxy holds for the primary's node, so every cut takes both: a failover, which the proxy cuts once two Sentinels name another node; the proxy losing every Sentinel's vote for that node; a proxy restart; the `zcache0` interface restarted by a `cache-link` converge; or a node reboot under the primary. The proxy also closes a connection idle for 24 days (`timeout client 24d`, a `cD` termination in its line): the load's 24 days after the start, 2 sessions to 1 with the route unmoved, and, by the same timeout, the writer's after 24 days with no order, which would read 0 sessions with no route change. One Sentinel's check going down — a replica node's reboot, a Sentinel restart, a mesh blip to one node — cuts nothing. **The engine writes to the cache only around an order** — its submit, its events and fills — and at its start and stop; a boundary that submits nothing writes nothing, whether disarmed or paused, the kill switch latched, `restart_hold` with no sell to place, or armed with nothing to place (`plan_id` null). So after a cut this page stands until the engine's next order or its next restart. The store is behind by the dropped write and by everything written while the link was down, nothing replays it, and the engine's next restart is taken flat where a margin position is open ([`#zcrypto-engine-cache-write-failed`](#zcrypto-engine-cache-write-failed)). The engine keeps trading. With the cache disabled on purpose — `engine_cache_enabled: false` on the engine host, the rollout's abort — the engine holds no session by design and this page is no incident: silence it until the cache is re-enabled.

```
with:
```text

The engine's link to the cache was cut, or closed idle, and not yet re-made. The library holds two connections through the proxy from a start that was never cut — the load's, which idles once the store is read, and the writer's — and reconnects lazily: the next write after a cut fails and is dropped, the write after that opens a fresh connection for the writer, and the load's connection never comes back, so a healthy engine reads 2 sessions from a start never cut, until the load's idle close on its 24th day, and 1 after a cut. Both connections ride the one route the proxy holds for the primary's node, so every cut takes both: a failover, which the proxy cuts once two Sentinels name another node; the proxy losing every Sentinel's vote for that node; a proxy restart; the `zcache0` interface restarted by a `cache-link` converge; or a node reboot under the primary. The proxy also closes a connection idle for 24 days (`timeout client 24d`, a `cD` termination in its line): the load's 24 days after the start, 2 sessions to 1 with the route unmoved, and, by the same timeout, the writer's after 24 days with no order, which would read 0 sessions with no route change. One Sentinel's check going down — a replica node's reboot, a Sentinel restart, a mesh blip to one node — cuts nothing. **The engine writes to the cache around an order** — its submit, its events and fills — at its start and stop, **and whenever Kraken's listing changes**: the data client re-reads the listing every 60 s and the cache stores each new or changed instrument of every Kraken pair, the basket's or not. So after a cut this page stands until the engine's next order, the next listing change or its next restart, whichever comes first; a boundary that submits nothing over a listing that does not change writes nothing. The store is behind by the dropped write and by everything written while the link was down, nothing replays it, and the engine's next restart is taken flat where a margin position is open ([`#zcrypto-engine-cache-write-failed`](#zcrypto-engine-cache-write-failed)). The engine keeps trading. With the cache disabled on purpose — `engine_cache_enabled: false` on the engine host, the rollout's abort — the engine holds no session by design and this page is no incident: silence it until the cache is re-enabled.

```
Replace in `infra/runbooks/cache.md`:
```text
1. **Read what cut it**: the Cache board's proxy row for a route change (`Route per node` moved), `zcrypto-cache-primary-count` or `cache-manual-failover` for a failover, the deploy log for a `cache-link` or engine converge, and on `zcrypto` `sudo journalctl -u zcrypto-engine --since -1h | grep zcrypto-cache-proxy` for the proxy's own lines, a `cD` termination there with no route change being the 24-day idle close. The page can stand for days, so for one older than the hour count the proxy's idle closes over the week instead: `uv run python infra/scripts/grafana-query.py --loki 'sum(count_over_time({host="zcrypto", container="cache-proxy"} |= " cD " [7d]))'`. It prints `(no series)`, not 0, when there was none, and also when the stream is not shipping, so run it once without the ` |= " cD "` filter: a count above 0 there makes `(no series)` none.
2. **Wait for the engine's next order, or its next restart**: the session returns at the write after the dropped one, and the alert clears itself. A boundary that submits nothing leaves the page standing for as long as no order is placed. A restart re-makes both sessions, under the restart rule step 3 links; nothing else on the host re-makes them.
3. **Treat the store as behind** from this cut until the engine's next restart, which is taken flat where a margin position is open: [the restart rule](engine-procedures.md#engine-restart-margin-position)'s test refuses a restart with a margin position open once a cache outage has fired since the boot; over rung 3's held spot book, which that test does not read, [rung 3's restart step](engine-procedures.md#rung-3-after-a-restart)'s boot read is the check.
```
with:
```text
1. **Read what cut it**: the Cache board's proxy row for a route change (`Route per node` moved), `zcrypto-cache-primary-count` or `cache-manual-failover` for a failover, the deploy log for a `cache-link` or engine converge, and on `zcrypto` `sudo journalctl -u zcrypto-engine --since -1h | grep zcrypto-cache-proxy` for the proxy's own lines, a `cD` termination there with no route change being the 24-day idle close. The page can stand for days, so for one older than the hour count the proxy's idle closes over the week instead: `uv run python infra/scripts/grafana-query.py --loki 'sum(count_over_time({host="zcrypto", container="cache-proxy"} |= " cD " [7d]))'`. It prints `(no series)`, not 0, when there was none, and also when the stream is not shipping, so run it once without the ` |= " cD "` filter: a count above 0 there makes `(no series)` none.
2. **Wait for the engine's next write — an order, a listing change or its next restart**: the session returns at the write after the dropped one, and the alert clears itself. A boundary that submits nothing over a listing that does not change leaves the page standing. A restart re-makes both sessions, under the restart rule step 3 links; nothing else on the host re-makes them.
3. **Treat the store as behind** from this cut until the engine's next restart, which is taken flat where a margin position is open: [the restart rule](engine-procedures.md#engine-restart-margin-position)'s test refuses a restart with a margin position open once a cache outage has fired since the boot; over rung 3's held spot book, which that test does not read, [rung 3's restart step](engine-procedures.md#rung-3-after-a-restart)'s boot read is the check.
```
Replace in `infra/runbooks/cache.md`:
```text

**The store is behind, and it stays behind.** After a cache outage — a proxy without a backend, a session cut by a failover or by the proxy losing every Sentinel's vote for the routed node, a dead link — the library reconnects lazily on the next write, which fails and is dropped, and the write after it opens a fresh connection; nothing written during the outage is replayed. An order whose creating write was lost never gets its key and logs the WARN on every later event; a lost position key is a silent no-op. So the store is behind by everything written while the link was down and by the dropped write, and the engine's next restart is taken flat where a margin position is open: [the restart rule](engine-procedures.md#engine-restart-margin-position)'s test refuses a restart with a margin position open once this, `zcrypto-cache-proxy-no-backend` or `zcrypto-cache-proxy-no-engine-session` has fired since the engine's last boot; over rung 3's held spot book, which that test does not read, [rung 3's restart step](engine-procedures.md#rung-3-after-a-restart)'s boot read is the check. Detection comes from writes alone: nothing is logged at the cut itself, and an engine that places no order logs nothing about an outage, which the no-session rule covers from the proxy's side. The engine itself keeps trading.

```
with:
```text

**The store is behind, and it stays behind.** After a cache outage — a proxy without a backend, a session cut by a failover or by the proxy losing every Sentinel's vote for the routed node, a dead link — the library reconnects lazily on the next write, which fails and is dropped, and the write after it opens a fresh connection; nothing written during the outage is replayed. An order whose creating write was lost never gets its key and logs the WARN on every later event; a lost position key is a silent no-op. The library writes a new instrument and its currencies as separate writes, so a lost write can leave a stored instrument naming a currency the store holds no key for — an orphan — and the library's own load fails the whole start on it, `Failed to load persistent cache: … Unknown currency: <code>`, the unit restarting into it whether a position is open or not. An engine image with the start's orphan scan, whose boot logs an `orphan currency scan` line, reads the store before the load and registers each such code, logging `orphan currency <code> registered at precision 8` at WARNING with the keys that name it, and the start's own write of a record naming the code stores the key again — the listing's for a pair Kraken still lists, the account's for a coin Kraken still reports — while a code no write of the start names, a delisted pair's, is registered, and its WARNING logged, at each start until the store is cleared; on an image without the scan, whose boot logs no such line, an orphan stops each start until the store is cleared. So the store is behind by everything written while the link was down and by the dropped write, and the engine's next restart is taken flat where a margin position is open: [the restart rule](engine-procedures.md#engine-restart-margin-position)'s test refuses a restart with a margin position open once this, `zcrypto-cache-proxy-no-backend` or `zcrypto-cache-proxy-no-engine-session` has fired since the engine's last boot; over rung 3's held spot book, which that test does not read, [rung 3's restart step](engine-procedures.md#rung-3-after-a-restart)'s boot read is the check. Detection comes from writes alone: nothing is logged at the cut itself, and an engine that writes nothing logs nothing about an outage, which the no-session rule covers from the proxy's side. The engine itself keeps trading.

```
Replace in `infra/runbooks/cache.md`:
```text
3. **Record the outage against the boot**: the engine's next restart is taken flat where a margin position is open, whatever the positions page reads, until a boot line after it counts the positions again.

```
with:
```text
3. **Record the outage against the boot**: the engine's next restart is taken flat where a margin position is open, whatever the positions page reads, until a boot line after it counts the positions again.
4. **Read the start's orphan scan at the next boot**: an image with the scan logs an `orphan currency scan` line at each start with the cache enabled and its password set — a start refused for a missing cache password logs the build's own refusal instead — and a boot with none runs an image without it, where an orphan stops the start with `Failed to load persistent cache: … Unknown currency: <code>`. With the scan, an `orphan currency <code> registered` WARNING names a code this outage, or an earlier one, lost, and that start loaded; the same code's WARNING at each boot is a code no write of the start names, a delisted pair's, which the store keeps until it is cleared. The scan's `orphan currency scan:` INFO count is a reading. An `orphan currency` line at ERROR names a stored record the scan could not read, a code it could not register, or a defect in the scan, the scan's `the cache was not read` WARNING a start that went on unscanned, and a `Failed to load persistent cache` line a start that did not load: take each of those lines to the owner, who reads the store with `ssh zcrypto sudo python3 - orphans < infra/scripts/cache-prefix-clear.py`, which writes nothing and prints `orphan <code>: <keys>` per code and `not read: <key> (<error>)` per record, and exits 0 on `orphans 0, not read 0`. A start that does not load is cleared by [the prefix-wide form](engine-procedures.md#engine-clear-stored-account-prefix-wide) on a flat book; with a position open the engine stays down until the owner rules.

```
- [ ] **Step 3: `infra/runbooks/engine-procedures.md`** — 6 replacements, in this order.
Replace in `infra/runbooks/engine-procedures.md`:
```text

8. **Read the account through the second producer, and compare before arming.** The engine reconciles the account through its own Nautilus client at every restart (no count command: `reconciliation=True` in `cli/engine/node.py`; reading the two counts against each other is an operator act nothing records). That client reads the account's orders and positions unscoped and resolves a pair under either of Kraken's spellings, and an open order on a pair its listing does not carry stops the start with `Failed to get mass status from KRAKEN` rather than dropping out of the count. The Kraken CLI reaches the same account by a separate implementation, so a disagreement between the two is the finding and never a tie-breaker. From the workstation only (`kraken-cli` never runs on a remote host (set: the non-Markdown files under `infra/` and `cli/` — roles, compose templates, units, scripts, and the Python that runs on the engine host — with the counter itself excluded; count: `infra/scripts/count-list.sh kraken-cli-on-infra-surfaces`) — CLAUDE.md `## Secrets`): `kraken open-orders -o json`, `kraken extended-balance -o json`, `kraken positions -o json`, `kraken trades-history` (its count below), read beside the boot's `Received <n> order(s), <m> fill(s), <k> position(s)` line and the `external`, `open` (`external_open` from `2.0.0rc11.dev20261201`) and `positions` fields of its `Reconciliation complete for KRAKEN` line: `sudo docker logs --since 30m zcrypto-engine 2>&1 | grep -E 'cache restore|Received [0-9]|Reconciliation complete|the venue holds|Unresolved positions|Failed to get mass status|could not be read|fill on restored order|instrument not in cache|order event ignored|Failed to load account|Error on cache insert|bounded fill|reconciliation lookback|CRITICAL'`, its duration reaching back past the engine's start, which `sudo docker inspect --format '{{.State.StartedAt}}' zcrypto-engine` prints — `30m` straight after a restart, `96h` for a boot four days old — and its output confirmed non-empty before anything is read into it. An `Error on cache insert` line is a refused instrument write: arm nothing, and take it to the owner. An `Applied N bounded fill(s)` WARN is benign on a flat account at the first start after a fill; over an own position open, it goes to the owner the same way. On `2.0.0rc6.dev20260921` under `spot_account_type=MARGIN` neither `<k>` nor the `positions` field counts Kraken's positions: `<k>` also counts one adapter report for each position the engine's cache holds open on a spot instrument, a held lot's long and an `EXTERNAL` offset alike, and `positions` counts the reports reconciliation acted on. Both are recorded beside Kraken's positions read and compared with nothing; the margin comparison is Kraken's own list. The trades Kraken lists inside the boot's reconciliation lookback compare with the `Received … fill(s)` figure plus the boot's `TradesHistory: instrument not in cache for pair …, skipping trade …` WARN lines, one per trade on a pair the listing no longer carries; the `fills` field of `Reconciliation complete` counts the fills applied to the orders it reconciled, not the history, so it is not the figure to compare. A walk by `--offset` counts those trades, `<StartedAt>` the start time above and `<L>` the minutes of the boot's `reconciliation lookback: <L> min` line: `e=$(date -u -d '<StartedAt>' +%s); s=$((e - <L> * 60)); o=0; while p=$(kraken trades-history --start "$s" --end "$e" --offset $o -o json) && n=$(jq -e '.trades | objects | length' <<<"$p"); do [ "$n" -lt 50 ] && { echo $((o + n)); break; }; o=$((o + 50)); done`. Kraken pages 50 trades at a time and a page's `count` is no total; a walk that prints nothing met a failed call or an error reply: run it again. An order the CLI lists that the boot line did not count is looked for in the same log, where the observer logs each external order event it cannot match to a ledgered row (`external order event ignored: …`); an order the log never names is outside the engine's view, and the engine's count alone never arms. `hold_trade` in `extended-balance` is the EUR the venue holds against resting orders. Record the four CLI counts and the held amount beside the boot line in the window's arming record.

```
with:
```text

8. **Read the account through the second producer, and compare before arming.** The engine reconciles the account through its own Nautilus client at every restart (no count command: `reconciliation=True` in `cli/engine/node.py`; reading the two counts against each other is an operator act nothing records). That client reads the account's orders and positions unscoped and resolves a pair under either of Kraken's spellings, and an open order on a pair its listing does not carry stops the start with `Failed to get mass status from KRAKEN` rather than dropping out of the count. The Kraken CLI reaches the same account by a separate implementation, so a disagreement between the two is the finding and never a tie-breaker. From the workstation only (`kraken-cli` never runs on a remote host (set: the non-Markdown files under `infra/` and `cli/` — roles, compose templates, units, scripts, and the Python that runs on the engine host — with the counter itself excluded; count: `infra/scripts/count-list.sh kraken-cli-on-infra-surfaces`) — CLAUDE.md `## Secrets`): `kraken open-orders -o json`, `kraken extended-balance -o json`, `kraken positions -o json`, `kraken trades-history` (its count below), read beside the boot's `Received <n> order(s), <m> fill(s), <k> position(s)` line and the `external`, `open` (`external_open` from `2.0.0rc11.dev20261201`) and `positions` fields of its `Reconciliation complete for KRAKEN` line: `sudo docker logs --since 30m zcrypto-engine 2>&1 | grep -E 'cache restore|Received [0-9]|Reconciliation complete|the venue holds|Unresolved positions|Failed to get mass status|could not be read|fill on restored order|instrument not in cache|order event ignored|Failed to load account|Failed to load persistent cache|orphan currency|Error on cache insert|bounded fill|reconciliation lookback|CRITICAL'`, its duration reaching back past the engine's start, which `sudo docker inspect --format '{{.State.StartedAt}}' zcrypto-engine` prints — `30m` straight after a restart, `96h` for a boot four days old — and its output confirmed non-empty before anything is read into it. An `Error on cache insert` line is a refused instrument write: arm nothing, and take it to the owner. An `orphan currency <code> registered` WARNING is a reading, a code the start registered before its load ([`cache.md#zcrypto-engine-cache-write-failed`](cache.md#zcrypto-engine-cache-write-failed) step 4 says what it means), and so is the scan's `orphan currency scan:` INFO count; an `orphan currency` line at ERROR or the scan's `the cache was not read` WARNING, a start whose scan could not say the store is safe, or a `Failed to load persistent cache` line, a start whose load failed: arm nothing, and take it to the owner. An `Applied N bounded fill(s)` WARN is benign on a flat account at the first start after a fill; over an own position open, it goes to the owner the same way. On `2.0.0rc6.dev20260921` under `spot_account_type=MARGIN` neither `<k>` nor the `positions` field counts Kraken's positions: `<k>` also counts one adapter report for each position the engine's cache holds open on a spot instrument, a held lot's long and an `EXTERNAL` offset alike, and `positions` counts the reports reconciliation acted on. Both are recorded beside Kraken's positions read and compared with nothing; the margin comparison is Kraken's own list. The trades Kraken lists inside the boot's reconciliation lookback compare with the `Received … fill(s)` figure plus the boot's `TradesHistory: instrument not in cache for pair …, skipping trade …` WARN lines, one per trade on a pair the listing no longer carries; the `fills` field of `Reconciliation complete` counts the fills applied to the orders it reconciled, not the history, so it is not the figure to compare. A walk by `--offset` counts those trades, `<StartedAt>` the start time above and `<L>` the minutes of the boot's `reconciliation lookback: <L> min` line: `e=$(date -u -d '<StartedAt>' +%s); s=$((e - <L> * 60)); o=0; while p=$(kraken trades-history --start "$s" --end "$e" --offset $o -o json) && n=$(jq -e '.trades | objects | length' <<<"$p"); do [ "$n" -lt 50 ] && { echo $((o + n)); break; }; o=$((o + 50)); done`. Kraken pages 50 trades at a time and a page's `count` is no total; a walk that prints nothing met a failed call or an error reply: run it again. An order the CLI lists that the boot line did not count is looked for in the same log, where the observer logs each external order event it cannot match to a ledgered row (`external order event ignored: …`); an order the log never names is outside the engine's view, and the engine's count alone never arms. `hold_trade` in `extended-balance` is the EUR the venue holds against resting orders. Record the four CLI counts and the held amount beside the boot line in the window's arming record.

```
Replace in `infra/runbooks/engine-procedures.md`:
```text
   The status reads `active (running)`. The second inspect can print `error: no such object` for the first seconds, while the unit pulls its image: run it again after ten seconds, until it prints a time later than the first. A restart that comes straight back is expected to page `Fleet · a daemon restarted` alone — the proxy and cycles pages need the engine down for minutes ([`engine-clear-stored-account`](#engine-clear-stored-account) step 4).
3. **Read the boot.** On the host, pre-probe step 8's read — `sudo docker logs --since 30m zcrypto-engine 2>&1 | grep -E 'cache restore|Received [0-9]|Reconciliation complete|the venue holds|Unresolved positions|Failed to get mass status|could not be read|fill on restored order|instrument not in cache|order event ignored|Failed to load account|Error on cache insert|bounded fill|CRITICAL'` — with a duration that reaches back past the start, `24h` where the restart was found a day later, and its output non-empty before anything is read into it. For each leg held through the restart it shows one `cache restore: position <instrument> <quantity> @ <entry price> (ShadowStrategy-000)` line at the engine's lot and one `(EXTERNAL)` line at minus it: the engine's own book nets 0 on a lot Kraken holds, which is this build's known behaviour ([the restart rule](#engine-restart-margin-position)'s paragraph on a spot lot) and no mismatch. The comparison with Kraken is the WARNING `the venue holds <q> <leg> where the Cache reads 0.0 -- the position gauge takes the venue's figure at the startup pass`, one per held leg: on the workstation, take a fresh `kraken extended-balance -o json`, where `<q>` is Kraken's balance of that coin to the leg's lot step, and `kraken open-orders -o json`, which lists no order. The same line for a leg that is not held, reading `where the Cache reads 0`, is a coin at or above its `ordermin` or a margin remainder, compared with Kraken's balance and positions. A line closing `at the re-read pass` is the same comparison taken again later in the process, with the Cache's figure as it then stands, and no new reading of the boot. No count of reconciliation lines and no `positions=` figure is expected: both depend on what traded since the previous start. A leg sold whole since an earlier restart shows no line, the boot closing the `EXTERNAL` short that sale left.
   - **Known line, no stop.** After a restart taken with DOGE held, each later start logs `Failed to load account KRAKEN-001: Failed to convert value to target type: Unknown currency: XDG` once at ERROR and completes; it pages nothing.
   - **A stop.** An `Error on cache insert` line is a refused instrument write. An `Unresolved positions` line is a start that failed, and a `could not be read` CRITICAL line refuses each plan until one more restart ([arm step 4](#adopt-pass-by-txid) says what each means): place nothing, and take the line to the owner.
4. **From this restart on the engine's held figures are not used: Kraken's exports are the book.** The venue record's `positions`, the cycle record's `held` and the helper's engine-held column read 0 on a leg held through the restart, and from there the trades since it alone: the quantity bought since on a leg bought, minus the quantity sold on a leg sold. The helper's `engine held is the engine Cache's net` line lists the held legs from here on. Compare nothing with those figures: [the account stop](#rung-2-account-stop)'s holdings comparison changes with this restart, and the exit owes a closing restart ([step 8](#rung-2-the-last-days) item 5).
5. **The venue record's balances are the engine's stored account, not Kraken's holdings.** The cache store holds the account, a start replays it, and that start's read of Kraken is merged into it coin by coin: a restart adds or raises a coin Kraken then holds and drops none, since Kraken's balance read leaves out a coin at zero, and no fill inside a process moves a figure. So from a restart on, the venue record's balances — the `venue b` column of the helper's table — carry each coin at what Kraken held when the engine last started with that coin above zero: the lot held at that restart with its reward credits, whatever was bought or sold since, and reward dust on a coin that was not held. The one start known not to replay the account is the `XDG` one of item 3, and what its record carries is unread: the `venue b` column prints the record as it is. The engine refuses a sell above a positive `b` (*What it means*), and does so through the box: a sell check that reads Kraken's balances itself is an engine change, which comes after the box, the image being frozen through it ([step 10](#rung-2-what-not-to-do)). What raises `b` is a restart taken with the lot held: the start's read puts Kraken's figure for that coin on the account, and the first boundary record written after it carries it — read live on 2026-10-01 for a coin the account did not carry, measured on the offline restart harness for a coin it carried at a lower figure. A restart taken with the coin at 0 at Kraken changes nothing, and neither does a small-balance conversion; what removes a coin Kraken no longer holds is [`engine-clear-stored-account`](#engine-clear-stored-account), on a flat account. Inside the box the restart that raises `b` is the owner's decision ([step 10](#rung-2-what-not-to-do)): it is this step again from item 1, and the leg is then drafted from the first boundary record written after it — the 16Z record in [the 16Z fallback](#rung-2-the-16z-fallback) after a restart in the 12Z gap, for a leg no plan placed that day, or else the next day's 12Z record; at the exit it is [step 8](#rung-2-the-last-days) item 2's. The helper drafts what the engine admits, and the leg's detail says which case it is:
   - `capped at the venue record's b <b>, under the sell qty <qty>; the remaining <left> carries to a later draft …` — the sell is drafted at `b` floored to the lot step, one such sell a day, and the rest waits for a later draft or for that restart;
```
with:
```text
   The status reads `active (running)`. The second inspect can print `error: no such object` for the first seconds, while the unit pulls its image: run it again after ten seconds, until it prints a time later than the first. A restart that comes straight back is expected to page `Fleet · a daemon restarted` alone — the proxy and cycles pages need the engine down for minutes ([`engine-clear-stored-account`](#engine-clear-stored-account) step 4).
3. **Read the boot.** On the host, pre-probe step 8's read — `sudo docker logs --since 30m zcrypto-engine 2>&1 | grep -E 'cache restore|Received [0-9]|Reconciliation complete|the venue holds|Unresolved positions|Failed to get mass status|could not be read|fill on restored order|instrument not in cache|order event ignored|Failed to load account|Failed to load persistent cache|orphan currency|Error on cache insert|bounded fill|CRITICAL'` — with a duration that reaches back past the start, `24h` where the restart was found a day later, and its output non-empty before anything is read into it. For each leg held through the restart it shows one `cache restore: position <instrument> <quantity> @ <entry price> (ShadowStrategy-000)` line at the engine's lot and one `(EXTERNAL)` line at minus it: the engine's own book nets 0 on a lot Kraken holds, which is this build's known behaviour ([the restart rule](#engine-restart-margin-position)'s paragraph on a spot lot) and no mismatch. The comparison with Kraken is the WARNING `the venue holds <q> <leg> where the Cache reads 0.0 -- the position gauge takes the venue's figure at the startup pass`, one per held leg: on the workstation, take a fresh `kraken extended-balance -o json`, where `<q>` is Kraken's balance of that coin to the leg's lot step, and `kraken open-orders -o json`, which lists no order. The same line for a leg that is not held, reading `where the Cache reads 0`, is a coin at or above its `ordermin` or a margin remainder, compared with Kraken's balance and positions. A line closing `at the re-read pass` is the same comparison taken again later in the process, with the Cache's figure as it then stands, and no new reading of the boot. No count of reconciliation lines and no `positions=` figure is expected: both depend on what traded since the previous start. A leg sold whole since an earlier restart shows no line, the boot closing the `EXTERNAL` short that sale left.
   - **A reading, no stop.** An `orphan currency <code> registered` WARNING is a stored record naming a currency the store lost the key for, which the start registered before its load; [`cache.md#zcrypto-engine-cache-write-failed`](cache.md#zcrypto-engine-cache-write-failed) step 4 says what it means. The scan's `orphan currency scan:` INFO count is a reading too.
   - **A stop.** A `Failed to load persistent cache` line is a start whose load failed and that the unit restarts into, and an `orphan currency` line at ERROR or the scan's `the cache was not read` WARNING a start whose scan could not say the store is safe; take either to the owner.
   - **A stop.** An `Error on cache insert` line is a refused instrument write. An `Unresolved positions` line is a start that failed, and a `could not be read` CRITICAL line refuses each plan until one more restart ([arm step 4](#adopt-pass-by-txid) says what each means): place nothing, and take the line to the owner.
4. **From this restart on the engine's held figures are not used: Kraken's exports are the book.** The venue record's `positions`, the cycle record's `held` and the helper's engine-held column read 0 on a leg held through the restart, and from there the trades since it alone: the quantity bought since on a leg bought, minus the quantity sold on a leg sold. The helper's `engine held is the engine Cache's net` line lists the held legs from here on. Compare nothing with those figures: [the account stop](#rung-2-account-stop)'s holdings comparison changes with this restart, and the exit owes a closing restart ([step 8](#rung-2-the-last-days) item 5).
5. **The venue record's balances are the engine's stored account, not Kraken's holdings.** The cache store holds the account, a start replays it, and that start's read of Kraken is merged into it coin by coin: a restart adds or raises a coin Kraken then holds and drops none, since Kraken's balance read leaves out a coin at zero, and no fill inside a process moves a figure. So from a restart on, the venue record's balances — the `venue b` column of the helper's table — carry each coin at what Kraken held when the engine last started with that coin above zero: the lot held at that restart with its reward credits, whatever was bought or sold since, and reward dust on a coin that was not held. The `venue b` column prints the record as it is. The engine refuses a sell above a positive `b` (*What it means*), and does so through the box: a sell check that reads Kraken's balances itself is an engine change, which comes after the box, the image being frozen through it ([step 10](#rung-2-what-not-to-do)). What raises `b` is a restart taken with the lot held: the start's read puts Kraken's figure for that coin on the account, and the first boundary record written after it carries it — read live on 2026-10-01 for a coin the account did not carry, measured on the offline restart harness for a coin it carried at a lower figure. A restart taken with the coin at 0 at Kraken changes nothing, and neither does a small-balance conversion; what removes a coin Kraken no longer holds is [`engine-clear-stored-account`](#engine-clear-stored-account), on a flat account. Inside the box the restart that raises `b` is the owner's decision ([step 10](#rung-2-what-not-to-do)): it is this step again from item 1, and the leg is then drafted from the first boundary record written after it — the 16Z record in [the 16Z fallback](#rung-2-the-16z-fallback) after a restart in the 12Z gap, for a leg no plan placed that day, or else the next day's 12Z record; at the exit it is [step 8](#rung-2-the-last-days) item 2's. The helper drafts what the engine admits, and the leg's detail says which case it is:
   - `capped at the venue record's b <b>, under the sell qty <qty>; the remaining <left> carries to a later draft …` — the sell is drafted at `b` floored to the lot step, one such sell a day, and the rest waits for a later draft or for that restart;
```
Replace in `infra/runbooks/engine-procedures.md`:
````text
   ```
   sudo docker logs --since 30m zcrypto-engine 2>&1 | grep -E 'cache restore|Received [0-9]|Reconciliation complete|the venue holds|Unresolved positions|Failed to get mass status|could not be read|fill on restored order|by its txid|instrument not in cache|order event ignored|Failed to load account|Error on cache insert|bounded fill|ledgered reducer|CRITICAL'
   ```
   Its duration reaches back past the start, and its output is non-empty before anything is read into it. For each held leg it shows one `cache restore: position <instrument> <quantity> @ <entry price> (ShadowStrategy-000)` line at Kraken's quantity — a fresh `kraken extended-balance -o json` on the workstation, to the leg's lot step — and no `(EXTERNAL)` line, the restore the entry's gate read on this build. An `(EXTERNAL)` line is that restore's defect back: leave the hold standing and take it to the owner. An `Error on cache insert` line is a refused instrument write: the same. An `Applied N bounded fill(s)` WARN over an own position open says that position may be stale: the same. A `the venue holds <q> <leg> where the Cache reads <c>` WARNING names a leg the Cache and Kraken disagree on, read against Kraken's balance: reward dust, or an act on the account. An `Unresolved positions` line is a start that failed, and a `could not be read` CRITICAL refuses each plan until one more restart ([arm step 4](#adopt-pass-by-txid) says what each means): take the line to the owner. An owner's conditional order cancelled within 12 hours before a start makes the start log `Failed to create order from report … BUY Limit-If-Touched must have trigger_price <= price` at ERROR, which upstream's model rejects; that one is harmless: the order is skipped, not imported. One with a fill starts on `2.0.0rc11.dev20261201`: its `stop limit` trade row books one `EXTERNAL` order `FILLED`, no position, with an `Applied 1 bounded fill(s)` WARN ([its record](../../docs/reference/adapter-verification/2.0.0rc11.dev20261201.md)'s stop-limit reading); the rollback operand, on `2.0.0rc9.dev20261106`, aborts each start until the fill is 720 minutes old. Place no conditional order on the account while the engine trades, as the owner's rung-3 ruling has it. While the engine runs, such a fill's own frames log nautilus `[ERROR]` lines under the `engine-nautilus` container (`trigger_price` is required for `StopLimitOrder`; `Cannot open NETTING position … from reduce-only fill`), which page nothing and book nothing. The Engine board's `Positions the library's reconciliation booked` tile, `zcrypto_exec_reconciliation_positions`, reads 0. Above 0, the WARNING ([`engine.md#zcrypto-engine-reconciliation-position`](engine.md#zcrypto-engine-reconciliation-position) step 1) names each position and the owner decides. `NOT READ YET` is a read that has not run or has raised: read it again a minute or two on, and past that take [`engine.md#zcrypto-engine-error-logs`](engine.md#zcrypto-engine-error-logs) step 2's raise line. An engine running without the cache stays at `NOT READ YET`, publishing no series, which says nothing of the store.
````
with:
````text
   ```
   sudo docker logs --since 30m zcrypto-engine 2>&1 | grep -E 'cache restore|Received [0-9]|Reconciliation complete|the venue holds|Unresolved positions|Failed to get mass status|could not be read|fill on restored order|by its txid|instrument not in cache|order event ignored|Failed to load account|Failed to load persistent cache|orphan currency|Error on cache insert|bounded fill|ledgered reducer|CRITICAL'
   ```
   Its duration reaches back past the start, and its output is non-empty before anything is read into it. For each held leg it shows one `cache restore: position <instrument> <quantity> @ <entry price> (ShadowStrategy-000)` line at Kraken's quantity — a fresh `kraken extended-balance -o json` on the workstation, to the leg's lot step — and no `(EXTERNAL)` line, the restore the entry's gate read on this build. An `(EXTERNAL)` line is that restore's defect back: leave the hold standing and take it to the owner. An `Error on cache insert` line is a refused instrument write: the same. An `Applied N bounded fill(s)` WARN over an own position open says that position may be stale: the same. A `the venue holds <q> <leg> where the Cache reads <c>` WARNING names a leg the Cache and Kraken disagree on, read against Kraken's balance: reward dust, or an act on the account. An `Unresolved positions` line is a start that failed, and a `could not be read` CRITICAL refuses each plan until one more restart ([arm step 4](#adopt-pass-by-txid) says what each means): take the line to the owner. An `orphan currency <code> registered` WARNING is a reading, a code the start registered before its load ([`cache.md#zcrypto-engine-cache-write-failed`](cache.md#zcrypto-engine-cache-write-failed) step 4 says what it means), and so is the scan's `orphan currency scan:` INFO count; an `orphan currency` line at ERROR or the scan's `the cache was not read` WARNING, a start whose scan could not say the store is safe, or a `Failed to load persistent cache` line, a start whose load failed: leave the hold standing and take it to the owner. An owner's conditional order cancelled within 12 hours before a start makes the start log `Failed to create order from report … BUY Limit-If-Touched must have trigger_price <= price` at ERROR, which upstream's model rejects; that one is harmless: the order is skipped, not imported. One with a fill starts on `2.0.0rc11.dev20261201`: its `stop limit` trade row books one `EXTERNAL` order `FILLED`, no position, with an `Applied 1 bounded fill(s)` WARN ([its record](../../docs/reference/adapter-verification/2.0.0rc11.dev20261201.md)'s stop-limit reading); the rollback operand, on `2.0.0rc9.dev20261106`, aborts each start until the fill is 720 minutes old. Place no conditional order on the account while the engine trades, as the owner's rung-3 ruling has it. While the engine runs, such a fill's own frames log nautilus `[ERROR]` lines under the `engine-nautilus` container (`trigger_price` is required for `StopLimitOrder`; `Cannot open NETTING position … from reduce-only fill`), which page nothing and book nothing. The Engine board's `Positions the library's reconciliation booked` tile, `zcrypto_exec_reconciliation_positions`, reads 0. Above 0, the WARNING ([`engine.md#zcrypto-engine-reconciliation-position`](engine.md#zcrypto-engine-reconciliation-position) step 1) names each position and the owner decides. `NOT READ YET` is a read that has not run or has raised: read it again a minute or two on, and past that take [`engine.md#zcrypto-engine-error-logs`](engine.md#zcrypto-engine-error-logs) step 2's raise line. An engine running without the cache stays at `NOT READ YET`, publishing no series, which says nothing of the store.
````
Replace in `infra/runbooks/engine-procedures.md`:
```text
   sudo docker logs --since 30m zcrypto-engine 2>&1 | grep -E 'Loaded cache in|Integrity check passed|Skipping currency|Reconciliation complete|Stored currency|Failed to load account|nautilus_infrastructure::redis::queries|Error on cache insert|bounded fill'
```
with:
```text
   sudo docker logs --since 30m zcrypto-engine 2>&1 | grep -E 'Loaded cache in|Integrity check passed|Skipping currency|Reconciliation complete|Stored currency|Failed to load account|Failed to load persistent cache|orphan currency|nautilus_infrastructure::redis::queries|Error on cache insert|bounded fill'
```
Replace in `infra/runbooks/engine-procedures.md`:
```text
   It shows `Loaded cache in <n>ms` and `Integrity check passed`, no `Skipping currency` line, no `Error on cache insert` line, and `Reconciliation complete for KRAKEN: …`, `external=` at most the orders Kraken closed in the 720 minutes before it, with an `Applied N bounded fill(s)` WARN per instrument where those orders filled, benign on this flat account. The WARN `Stored currency EUR differs from the registered definition` may print. Step 2's inventory, run again, prints `trader-SHADOW-001:index:positions_open absent`: an empty set is no key.
```
with:
```text
   It shows `Loaded cache in <n>ms` and `Integrity check passed`, no `Skipping currency` line, no `Error on cache insert` line, no `Failed to load persistent cache` line, and `Reconciliation complete for KRAKEN: …`, `external=` at most the orders Kraken closed in the 720 minutes before it, with an `Applied N bounded fill(s)` WARN per instrument where those orders filled, benign on this flat account. On an image with the start's orphan scan, the first start's `orphan currency scan: 0 instrument(s) and 0 account(s) read, 0 code(s) registered in <s> s` line, the cleared store holding no record, and no `orphan currency` line but a start's scan count — a converge's journal read also carrying the second start's, `orphan currency scan: … read, 0 code(s) registered in …`, which step 6 reads. The WARN `Stored currency EUR differs from the registered definition` may print. Step 2's inventory, run again, prints `trader-SHADOW-001:index:positions_open absent`: an empty set is no key.
```
Replace in `infra/runbooks/engine-procedures.md`:
```text
6. **The second start**, the next restart by whichever procedure takes it: step 5's read again, with no `[ERROR]` line from `nautilus_infrastructure::redis::queries`, no `Failed to load account`, no `Error on cache insert`, no `bounded fill` line, the EUR WARN allowed again, and, with no fill since the clear, step 5's inventory still printing `absent`. A start reading otherwise goes to the owner. Once it passes, each list the run's inventories wrote is removed, `ssh zcrypto sudo rm /var/lib/zcrypto-engine/cache-prefix-clear-<stamp>.keys` for each.
```
with:
```text
6. **The second start**, the next restart by whichever procedure takes it: step 5's read again, with no `[ERROR]` line from `nautilus_infrastructure::redis::queries`, no `Failed to load account`, no `Failed to load persistent cache`, no `orphan currency` line other than the scan's count, `orphan currency scan: … read, 0 code(s) registered in …`, no `Error on cache insert`, no `bounded fill` line, the EUR WARN allowed again, and, with no fill since the clear, step 5's inventory still printing `absent`. A start reading otherwise goes to the owner. Once it passes, each list the run's inventories wrote is removed, `ssh zcrypto sudo rm /var/lib/zcrypto-engine/cache-prefix-clear-<stamp>.keys` for each.
```
- [ ] **Step 4: `infra/runbooks/engine.md`** — 1 replacement. `#zcrypto-engine-error-logs` step 2, the runbook of the alert the scan's ERROR lines page, classifies them and the failed load's line.
Replace in `infra/runbooks/engine.md`:
```text
   - **`RuntimeError: failed to create cache database backing`** under `unhandled exception -- aborting`: the node's `run()` could not open its cache backing — the cache proxy routing no backend, or the set unreachable — and the unit restarts into the same failure ten seconds on, so no start succeeds until the route is back: [`cache.md#zcrypto-cache-proxy-no-backend`](cache.md#zcrypto-cache-proxy-no-backend) is the incident, and an engine that must run before then takes a re-converge with the running digests and `-e engine_cache_enabled=false`, a start without the cache (no count command: the raise is the library's, logged by `cli/__main__.py`'s catch-all).
```
with:
```text
   - **`RuntimeError: failed to create cache database backing`** under `unhandled exception -- aborting`: the node's `run()` could not open its cache backing — the cache proxy routing no backend, or the set unreachable — and the unit restarts into the same failure ten seconds on, so no start succeeds until the route is back: [`cache.md#zcrypto-cache-proxy-no-backend`](cache.md#zcrypto-cache-proxy-no-backend) is the incident, and an engine that must run before then takes a re-converge with the running digests and `-e engine_cache_enabled=false`, a start without the cache (no count command: the raise is the library's, logged by `cli/__main__.py`'s catch-all).
   - **`orphan currency scan: <n> stored record(s) not read …`**, **`orphan currency '<code>' not registered …`** or **`orphan currency scan failed …`**: the start's orphan scan, which reads the cache store before the node is built, could not read a record, could not register a code, or failed, so that start may still fail its load on a stored record naming a currency the store lost the key for: [`cache.md#zcrypto-engine-cache-write-failed`](cache.md#zcrypto-engine-cache-write-failed) step 4 says what each line means, and the line goes to the owner.
   - **`RuntimeError: Failed to load persistent cache`** under `unhandled exception -- aborting`: the start's load of the cache store failed, and the unit restarts into the same store; a `failed to restore Redis cache key '<key>'` in the line names the stored record whose restore failed — a position's when the instrument its replay reads is the one that fails — and `Unknown currency: <code>` a code an instrument or account record names that the store lost the key for: [`cache.md#zcrypto-engine-cache-write-failed`](cache.md#zcrypto-engine-cache-write-failed) step 4 says what the line means and how a start that does not load is cleared, and the line goes to the owner.
```
- [ ] **Step 5: Stage, then the gate.** Its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/orphan-currency add infra/runbooks/cache.md infra/runbooks/engine-procedures.md infra/runbooks/engine.md
```
Then `uv run pre-commit run -a` until clean, and this `add` again where it rewrote a file.
- [ ] **Step 6: The test command over the staged tree.** Its own call:
```bash
T="$({ infra/scripts/consumers.sh --tests infra/runbooks/cache.md infra/runbooks/engine-procedures.md infra/runbooks/engine.md 2>.tmp/implementer/consumers5.err; printf '%s\n' tests/test_internal_terms_not_operator_visible.py tests/test_guidance_guard.py; } | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task5-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 7: Commit.** The message, written to `.tmp/implementer/task5-msg.txt`: a subject `docs(runbooks): a lost write's orphan currency, the start's scan and the boot reads that name them`; a body saying that `cache.md` says the engine writes on a listing change and what an orphan does and how the next boot reads it, each passage qualified by the running image through the scan's own boot line, step 4 ending on the remedy, and that `engine-procedures.md`'s four boot reads grep the failed load and the registration, the prefix-wide form's second start lists both among the lines it must not show, and rung 2's `XDG` line is retired, and that `engine.md#zcrypto-engine-error-logs` step 2 classifies the scan's ERROR lines and the failed load's, each pointing at `cache.md`'s step 4; then the Step 6 command with its file list from `.tmp/implementer/task5-tests.txt`, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
### Task 6: `T0233` resolved and archived (spec D10)
**Files:** `docs/open-topics/T0233-an-instrument-stored-without-its-currency-aborts-the-engine-start.md` moved to `docs/open-topics/archive/T0233-an-instrument-stored-without-its-currency-aborts-the-engine-start.md`, `docs/open-topics/README.md`.
Its (c1), amendments, log line, proof and (g) are this branch's Tasks 1 to 5; the rollout is the fleet's concern, and so is (e), the read that lasts until it; (d) is `T0234`'s first suggested step; so the archived file carries no live item (spec D10, `topic-ops`' *Closing a topic*). Its `## Resolution` names what disposed of it and what the spec's readings corrected in its suggested next steps, which the close removes; its findings stay as they were read on 2026-12-08.
- [ ] **Step 1: Load `topic-ops`**, and read its *Closing a topic* and *Index sync*.
- [ ] **Step 2: The move.** Its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/orphan-currency mv docs/open-topics/T0233-an-instrument-stored-without-its-currency-aborts-the-engine-start.md docs/open-topics/archive/
```
- [ ] **Step 3: `docs/open-topics/archive/T0233-an-instrument-stored-without-its-currency-aborts-the-engine-start.md`** — 3 replacements, in this order. The front matter loses its trigger, the context's link to the prefix-wide form takes the archive's one directory more, and the next steps give way to the resolution.
Replace in `docs/open-topics/archive/T0233-an-instrument-stored-without-its-currency-aborts-the-engine-start.md`:
```text
---
status: open
ripe_when: 'a date: 2026-12-08, ripe on registration; check: `date -u +%F` reads 2026-12-08 or later'
---
```
with:
```text
---
status: resolved
---
```
Replace in `docs/open-topics/archive/T0233-an-instrument-stored-without-its-currency-aborts-the-engine-start.md`:
```text
One stored instrument that names a currency with no `trader-SHADOW-001:currencies:<code>` key aborts every engine start with `RuntimeError: Failed to load persistent cache: failed to load Redis cache data: failed to restore Redis cache key 'trader-SHADOW-001:instruments:VERONA/USD.KRAKEN': Failed to convert value to target type: Unknown currency: VERONA`, until the store is cleared by [the prefix-wide form](../../infra/runbooks/engine-procedures.md#engine-clear-stored-account-prefix-wide). This topic is the durable fix: a store holding such a record must not stop a start.
```
with:
```text
One stored instrument that names a currency with no `trader-SHADOW-001:currencies:<code>` key aborts every engine start with `RuntimeError: Failed to load persistent cache: failed to load Redis cache data: failed to restore Redis cache key 'trader-SHADOW-001:instruments:VERONA/USD.KRAKEN': Failed to convert value to target type: Unknown currency: VERONA`, until the store is cleared by [the prefix-wide form](../../../infra/runbooks/engine-procedures.md#engine-clear-stored-account-prefix-wide). This topic is the durable fix: a store holding such a record must not stop a start.
```
Replace in `docs/open-topics/archive/T0233-an-instrument-stored-without-its-currency-aborts-the-engine-start.md`:
```text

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
  - `infra/runbooks/cache.md#zcrypto-engine-cache-write-failed`: what a lost write leads to once (c1) ships — an orphaned record the next start loads, (c1)'s log line naming the code — and, where the spec leaves a start that can still abort (R3's accounts, R4's fail-open scan), that case with its remedy as the spec settles it.
  - `infra/runbooks/engine-procedures.md#rung-2-after-a-restart` item 3 calls an `Unknown currency: XDG` account line known and harmless; on this wheel the adapter reports XDG as DOGE (`tests/test_cache_restart.py`'s `_DOGE` fixture) and an account that cannot decode stops the start. Whether that item still applies is unread.
  - The boot greps in `infra/runbooks/engine-procedures.md` add `Failed to load persistent cache`, so a start that aborted on the load is named.
```
with:
```text

## Resolution

Resolved by (c1), the topic's recommended fix, through spec `docs/specs/00176-orphan-currency-load-design.md` and plan `docs/plans/00176-orphan-currency-load.md`, the commits of `feat/00176-orphan-currency` after `e37e07c7b`: `engine run` and the restart harness's child call `cli/engine/orphans.py`'s `register_orphan_currencies` before the node is built, which reads the store's instrument and account records and registers each code a record names that has no currency key and the wheel does not know, as the adapter mints it, logging each at WARNING; it opens the backing's own configuration, retries on its budget and fails open (spec D1 to D6). Three loopback cases in `tests/test_cache_restart.py` lose the currency keys of a pair, a tokenized asset and the account, of the account alone, and of a pair with a position open on it: the start without the scan fails with the library's `Unknown currency: <code>`, on the account's own key where the account alone lost its key, and the start with it loads, restores the position and writes each key back as the adapter first wrote it. `infra/scripts/cache-prefix-clear.py orphans` reads the production store, writing nothing (spec D7), and `infra/runbooks/cache.md` and `infra/runbooks/engine-procedures.md` carry (g), the topic's runbook corrections. The image's rollout is the fleet's concern, and so is (e), the read before a planned restart until the engine runs the image, which lasts only until that converge. R5, the scan's removal once the library writes a record's currencies in the record's own write and the production read prints `orphans 0, not read 0`, is `docs/open-topics/T0234-remove-the-orphan-currency-scan-once-the-library-writes-currencies-with-the-instrument.md`, whose first suggested step is (d), the upstream issue, the owner's to file.

What the spec's readings of 2026-12-08 and 2026-12-09 on the installed wheel corrected in the topic's suggested next steps, which this close removes:

- R3, "accounts are covered, or named out of scope with a fallback that refuses and names the key": they are covered, not out of scope. An account row naming a code the store lost fails the whole load, `failed to restore Redis cache key 'trader-SHADOW-001:accounts:KRAKEN-001'`, which a case asserts, and the scan reads every row of the list.
- A stored order or position names no currency its instrument does not, so neither is read; a case asserts it.
- The proof's "with a position open the fix is read from the code only" no longer holds: a case restores an `EXTERNAL` position over a scanned start.
- `#rung-2-after-a-restart` item 3's `Unknown currency: XDG` line is retired: this wheel carries DOGE as `DOGE` across restarts, and an account that cannot decode stops the start.
```
- [ ] **Step 4: The index.** Its own call:
```bash
uv run python infra/scripts/topics-index.py
```
Expected: no output; `docs/open-topics/README.md` then lists `T0233` under `## Resolved`, its link at the archived path.
- [ ] **Step 5: Stage, then the gate.** Its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/orphan-currency add docs/open-topics/README.md docs/open-topics/archive/T0233-an-instrument-stored-without-its-currency-aborts-the-engine-start.md
```
Then `uv run pre-commit run -a` until clean, and this `add` again where it rewrote a file.
- [ ] **Step 6: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests docs/open-topics/README.md docs/open-topics/archive/T0233-an-instrument-stored-without-its-currency-aborts-the-engine-start.md 2>.tmp/implementer/consumers6.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task6-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 7: Commit.** The message, written to `.tmp/implementer/task6-msg.txt`: a subject `docs(open-topics): T0233 resolved — a start registers a stored record's lost currency, archived`; a body saying that the topic closes with this branch, the image's rollout and (e) being the fleet's concern and (d) `T0234`'s first suggested step, so the archived file carries no live item; then the Step 6 command with its file list from `.tmp/implementer/task6-tests.txt`, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
### Task 7: The `[00176]` entries in the decisions log (spec D11)
**Files:** `docs/research/14.phase6-decisions.md`.
Two entries: the fix's design, which takes (c1), `T0233`'s recommended fix (D1, D4, D5), over the start guard `T0233` weighs and the record-and-reraise alternative its review raised (spec D8), and the registration's level (D6), the owner's, since it changes what pages. The carry, the read-only surface (D7) and the topic's disposition (D10) are process and tooling choices, which `iteration-closeout` does not log (spec D11).
- [ ] **Step 1: Load `iteration-closeout`**, whose form the entries below follow.
- [ ] **Step 2: The slot.** `{{LOGGED}}` is the day `date -u +%F` prints when the entry is written; it is the replacement's one slot, and no entry is committed with it unfilled. D6's question, options and answer are written verbatim in the replacement, as the owner's asks record holds them (spec, *The owner's word*).
- [ ] **Step 3: The entries** — one replacement. The slots are filled from Step 2 as the replacement is applied.
Replace in `docs/research/14.phase6-decisions.md`:
```text
  2. **"Change the text first"** — "Tell me what to change; the amendment is redrafted and put to you again."
  Logged 2026-12-08 on feat/00175-rung3-nav-2500.
```
with:
```text
  2. **"Change the text first"** — "Tell me what to change; the amendment is redrafted and put to you again."
  Logged 2026-12-08 on feat/00175-rung3-nav-2500.

[00176] How does an engine start meet a stored record whose currency key the store lost? (Decision: 1)
  Decided by spec 00176, which takes T0233's recommended fix (option 1) over the start guard T0233 weighs (option 3) and the record-and-reraise alternative its review raised (option 2, spec D8).
  1. **A scan before the build that registers each orphan code and fails open** — the start reads the store's instrument and account records and registers each code a record names that has no currency key and the wheel does not know, as the adapter mints it, writing nothing; the load then decodes the record, a position open included, and the start's own write of a pair Kraken still lists, or of a coin it still reports, puts the key back. It costs a store read at every start and a second reader of the record shapes, which a parity test holds to the host's read. **Taken** (spec `00176` D1, D4, D5): the one option that loads the store with a position open, writes nothing and costs no failed start, and a scan that cannot run lets the start go on as it would without it.
  2. **Record and re-raise** — a start that fails on `Unknown currency: <code>` records the code in the state directory and re-raises, and every start registers the recorded codes first: every record type covered without a store read, at a failed start, a restart and a page per lost code, keyed on the library's error text, with a state file that outlives a store clear (spec `00176` D8).
  3. **A start guard that deletes or refuses orphan keys** — an irreversible write at every start, and deleting an instrument a stored position names fails the start the other way (`T0233`'s findings, `redis/queries.rs:1769-1775`).
  Logged {{LOGGED}} on feat/00176-orphan-currency.

[00176] At what level is a registered orphan currency logged? (Decision: 1)
  Asked 2026-12-08T23:04:43.782Z, the stamp and the words as the main checkout's `.local/gonogo/spec00176/s176-asks.md` records them, verbatim: "Spec 00176: when the engine registers a missing currency code at start, which log level should the line use? Level decides paging: ERROR pages through `zcrypto-engine-error-logs`, WARNING pages nobody but shows in the boot reads.", one of two questions put together. Answered 2026-12-08T23:05:47.176Z, verbatim: "WARNING (Recommended)". The options as put follow; their terms are spec 00176's D6.
  1. **"WARNING (Recommended)"** — "Pages nobody. The lost write already paged `zcrypto-engine-cache-write-failed` when the connection dropped. The boot-read greps still show the line." **Taken** (owner, 2026-12-08T23:05:47.176Z).
  2. **"ERROR"** — "Pages at every start that registers a code. A delisted pair's orphan never heals, so it pages at every start until a store clear."
  Logged {{LOGGED}} on feat/00176-orphan-currency.
```
- [ ] **Step 4: No slot is left.** Its own call:
```bash
grep -c -E '\{\{(LOGGED|STAMP|ANSWER)' docs/research/14.phase6-decisions.md
```
Expected: `0`.
- [ ] **Step 5: Stage, then the gate.** Its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/orphan-currency add docs/research/14.phase6-decisions.md
```
Then `uv run pre-commit run -a` until clean, and this `add` again where it rewrote a file.
- [ ] **Step 6: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests docs/research/14.phase6-decisions.md 2>.tmp/implementer/consumers7.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task7-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 7: Commit.** The message, written to `.tmp/implementer/task7-msg.txt`: a subject `docs(research): the [00176] entries — the orphan scan's design and the owner's choice of its level`; a body naming the two entries and whose words each carries, the design the spec's and the level the owner's; then the Step 6 command with its file list from `.tmp/implementer/task7-tests.txt`, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
