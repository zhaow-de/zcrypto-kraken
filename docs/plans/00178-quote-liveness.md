# The quote-silence revoke measures the pair's feed, not its touch Implementation Plan
> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
**Goal:** While an intent is in flight the executor subscribes its pair's book at depth 100 beside its quotes and releases both together; every book message and every stored quote stamps a feed clock, `_ActiveIntent.feed_at`, and the quote-silence revoke reads that clock where it read `last_quote_at`, so a still touch over a live book no longer revokes the resting order and a feed gone silent still revokes it `quote_silence` on the first tick past 30 s. The strategy hands the executor the book, the restart harness's data peer answers a book subscribe with an empty snapshot, the drill runbook says what the revoke now waits on and the WARN an operator reads after one, the decisions log carries the owner's ruling, and each end of an intent the executor journals, but a fill or a carry, is one line in the engine's log, at INFO for a rest-mode pass and at WARNING otherwise.
**Architecture:** Task 1 is the restart harness's data peer, ahead of anything that subscribes a book. Task 2 is the executor: the feed clock, the book's subscription and its release, and the revoke reading the clock. Task 3 is `ShadowStrategy`'s forwarder, and the restart harness run whole. Tasks 4 and 5 are prose: the drill runbook's three sentences and the decisions log. Task 6 is the executor's line for an intent's end.
**Tech Stack:** Python 3.15, nautilus-trader `2.0.0rc11.dev20261201`, pytest, `tests/kraken_loopback.py`, `infra/scripts/mutate-probe.sh`.
**Spec:** `docs/specs/00178-quote-liveness-design.md`
**Tier** — `uv run python infra/scripts/tier.py --paths <the 16 paths the tasks name>`, run on a detached scratch tree whose `cli/` and `tests/` are `bb1d2b458`'s, with this plan's Tasks 1 to 6 applied:
```
tier: full
full cli/engine/executor.py — under cli/engine/, read as a non-prose change
full cli/engine/execledger.py — under cli/engine/, read as a non-prose change
full cli/engine/node.py — under cli/engine/, read as a non-prose change
full tests/engine_executor_builders.py — a test helper importing cli.config, read as a non-prose change
full tests/test_engine_executor.py — a test importing cli.engine.execgate, read as a non-prose change
full tests/test_engine_executor_ladder.py — a test importing cli.engine.execgate, read as a non-prose change
full tests/test_engine_executor_submit.py — a test importing cli.engine.command, read as a non-prose change
full tests/test_engine_node.py — a test importing cli.config, read as a non-prose change
full tests/test_engine_executor_plan_walls.py — a test importing cli.engine.execgate, read as a non-prose change
full tests/test_engine_executor_cache_restore.py — a test importing cli.engine.execgate, read as a non-prose change
full tests/test_engine_executor_external.py — a test importing cli.engine.execgate, read as a non-prose change
```
## Global Constraints
- The spec, `docs/specs/00178-quote-liveness-design.md`, is the authority, and a task that names one of its decisions reads it there; where it is silent this plan rules, in *Rulings where the spec is silent*.
- The worktree is `/home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/quote-liveness` (branch `feat/00178-quote-liveness`); each command runs with it as the working directory, and git takes `-C` that path. The main checkout is live.
- No task reaches a fleet host or Kraken: no `ssh`, no `infra/scripts/host-run.sh`, no converge, no `kraken` CLI, no `ZCRYPTO_LIVE_VENUE_TESTS`. None reads `/mnt/zhao-crypto/` or `data/`, none reads a vault-shaped path, and a search is `git grep` carrying the six pathspecs ':!*vault.yml' ':!*.vault' ':!*.sops.*' ':!*vault-password' ':!*vault-password.*' ':!infra/ansible/files/*_ed25519'. None runs `tests/test_grafana_push_sh.py` or the whole suite (no count command: these bind the implementer's session, which leaves no row in the tree).
- Before Task 1's first command, `mkdir -p .tmp/implementer`, its own call: each pytest run takes `--basetemp=.tmp/implementer/pt`.
- **A replacement** is applied as the step gives it. `Replace in <path>:` — the first fence is whole lines that match the file once, at the moment it is applied, and is replaced whole by the fence after `with:`. A step's replacements are applied in the order given; a later one may match only because an earlier one changed its twin.
- **A red step** runs its command on the tree as the steps before it left it, the task's implementation not yet written, and reads the failure the step names; a green step runs the same command after the implementation and reads the result it names. Neither is a commit's test command, and no file is swapped by hand to take either.
- **The order of a commit:** write the task's files; `git -C <the worktree> add <the paths the commit changes>`, its own call; the gate, `uv run pre-commit run -a`, re-run until clean, and the same `add` again where it rewrote a file; the task's test command, its own call, exactly as the task gives it; `git -C <the worktree> commit -F <a message file>`, its own call. One kind a commit: no task here changes `CLAUDE.md` or `.claude/`.
- **A message** says what changed, then names the test command on one line, exactly as it was run, in a code span, followed in the same paragraph by the result line it printed, pasted: `` `<the command>` — <its result line> ``. The test command runs over the staged tree.
- A comment or docstring stays where a reader would act differently without it, and is correct; the ones this plan adds or rewrites are in its fences, and a task adds no other. Each says what its own file does, or why; one that says what another file of this tree does, which goes false at that file's next change, stays only where the spec requires it (`_Clock`'s, spec D7) or where its text predates this plan (`WsPeer`'s "since the harness hands the executor its quotes itself", `ShadowStrategy`'s "which the executor's re-read pass keys on").
- **Probes** (the tier is `full`): each arm a task lists runs as its own call on that task's committed tree, the script refusing a dirty one, exactly as the fence gives it. An arm's `--control` is a mutation its test must fail under, which proves the probe bites; its `--mutation` is the fault the guard exists to catch; the `-k` names the test that must kill it. After each arm, its own call, `cat >> .tmp/implementer/probes-task-<N>.txt <<'EOF'` appends three lines, pasted: the arm's id, its command as the fence gives it, and `printed: ` with the script's last line. An arm whose last line is not `mutate-probe: KILLED (control proven, tree restored byte-identically)` stops the task, and no verdict is committed. The verdicts ride an empty commit, `git -C <the worktree> commit --allow-empty -F .tmp/implementer/task<N>-probes-msg.txt`, its own call.
- **Slow cases.** A per-commit test command runs under `-m "not slow"`. No case this plan adds is slow, and no arm runs through a slow case. CI runs `tests/test_cache_restart.py` in its own step, `uv run pytest tests/test_cache_restart.py -n 4 -m "not retired" --durations=30` (`.github/workflows/test-suite.yml:67`), the rest of the suite with `--ignore=tests/test_cache_restart.py` (`:69`). Task 3 runs that file whole once, with `ZCRYPTO_RERUN_SLOW=1` so the local slow ledger deselects nothing: from Task 2 on every harness intent subscribes its pair's book through the real adapter, and from Task 3 on the strategy hands its messages to the executor, so a red phase there is read against Task 2's commit as well as Task 3's. Task 6 runs it whole again, the same way: from it on each end of a harness intent, a restored row's and the startup pass's among them, writes a line into the log the harness reads, and the startup pass reads each pending intent's pair from its journalled intent.
- **The owner's choice.** One, the ruling of 2026-12-13, option 1, which is the branch's subject (spec, *The owner's word*); no other is open (spec, *The owner's asks*). Task 5 writes its options and its answer verbatim.
- **A skill that pins a model is read, not loaded.** `grep -n '^model:' .claude/skills/*/SKILL.md` prints one line, `.claude/skills/zcrypto-refine-rules/SKILL.md:4:model: fable`: Task 4 reads that file with the Read tool and never through the Skill tool, whose load would switch the session to the model its front matter pins. `iteration-closeout` (Task 5) pins none and is loaded.
## Rulings where the spec is silent
- **The new cases live in the files that already hold their subject**: the feed's cases in `tests/test_engine_executor_ladder.py` beside the quote-silence cases, the subscription's in `tests/test_engine_executor_submit.py` beside `test_no_quote_inside_the_wait_refuses_the_intent`, the bind case in `tests/test_engine_executor.py` beside the limit call's, the forwarder's in `tests/test_engine_node.py`, the peer's in `tests/test_kraken_loopback.py`, Task 6's revoke case in the ladder file beside `test_quote_silence_past_the_window_cancels_and_halts_the_plan`, whose two-intent plan it shares, its pass case after it, beside the rest-mode cases, its restored-row case in `tests/test_engine_executor_cache_restore.py` beside `test_a_terminal_on_a_restored_kept_reducer_writes_the_venues_state_and_its_intent`, whose kept reducer it reuses, and its startup-pass case in `tests/test_engine_executor_external.py` after `test_the_startup_pass_settles_the_intent_of_the_opener_it_cancels_and_the_ones_that_never_ran`, whose restart it reuses. So `tests/conftest.py`'s `EXECUTOR_TESTS` and `tests/test_engine_stub_fidelity.py`'s table take no new row.
- **`_advance_with_book` stays in the ladder file**, the one file that reads it; `_book_deltas`, a real `OrderBookDeltas`, goes to `tests/engine_executor_builders.py` beside `_quote`.
- **No existing case is rewritten but for one expected line.** The five cases that assert `quote_silence` (spec D7) feed quotes alone, which stamp `feed_at` as they stamped `last_quote_at`, and pass unchanged; `test_quote_and_order_event_forwarders_pass_the_object_through` and `test_bare_construction_wires_no_executor_and_the_forwarders_no_op` stay as they are, the book forwarder getting its own case. Outside the new cases the existing test files change only to serve them — `StubClient`'s two calls, the offers guard's plumbing list re-wrapped to hold their two names, `RecordingExecutor`'s book record, `BookType`'s pin row, the pair `_pending_plan_entry`'s intents now carry for `pending_plan_intents` to read — in one rewritten docstring, `_Clock`'s, which names the clock the revoke reads, and in Task 6's one expected line of `test_a_free_margin_read_that_fails_refuses_the_margin_opens_naming_the_read_and_runs_a_close_or_a_spot_open`, where the outcome line takes the place of `_refuse_intent`'s (spec D10).
- **Each arm's control is a fault its own case fails under**, chosen so the control and the mutation differ: `_TIME_BOX` at 20 minutes for the case whose order must rest to its 15-minute box, `_QUOTE_SILENCE` at 60 s for those that need the revoke to come at 35 s, the book type for the subscription's case, a dropped book release for the independence case, a fourth positional argument for the bind case, another pinned row for the pin's, the outcome line's verb for Task 6's refusal, pass, restored-row and startup-pass cases.
- **A runbook task's test command names two more files**, `tests/test_internal_terms_not_operator_visible.py` and `tests/test_guidance_guard.py`, the guards over the operator-read surfaces; Task 4 reads `zcrypto-refine-rules`' `SKILL.md` first, by the Read tool (*Global Constraints*), since `infra/runbooks/drills-order-path.md` is a top-level runbook page. Its three sentences sit in paragraphs, which the universal test does not read.
- **`docs/research/14.phase6-decisions.md` is read by walkers alone**, and `infra/scripts/prove-inert.py` refuses a Markdown file, so Tasks 4 and 5 name their test command and paste its line, and do not call the diff prose-only. The decisions-log entry goes at the file's end, after `[00176]`'s.
- **No task writes `README.md`'s `## Usage`**: no CLI option changes. The `docs/reference/change-index.md` row is `open-pr`'s Step 4, the coordinator's.
## File structure
- Task 1 modifies `tests/kraken_loopback.py` and `tests/test_kraken_loopback.py`.
- Task 2 modifies `cli/engine/executor.py`, `tests/engine_executor_builders.py`, `tests/test_engine_executor.py`, `tests/test_engine_executor_ladder.py`, `tests/test_engine_executor_submit.py` and `tests/test_nautilus_interface_pin.py`.
- Task 3 modifies `cli/engine/node.py` and `tests/test_engine_node.py`.
- Task 4 modifies `infra/runbooks/drills-order-path.md`.
- Task 5 modifies `docs/research/14.phase6-decisions.md`.
- Task 6 modifies `cli/engine/executor.py`, `cli/engine/execledger.py`, `tests/engine_executor_builders.py`, `tests/test_engine_executor_ladder.py`, `tests/test_engine_executor_plan_walls.py`, `tests/test_engine_executor_cache_restore.py` and `tests/test_engine_executor_external.py`.
## Review Focus
1. Both revoke checks read `feed_at` (spec D1): `git grep -n 'last_quote_at' -- cli` prints the field, its comment's mention and `on_quote`'s stamp, and no check; arms `2-resting` and `2-waiting` put each check back on `last_quote_at` and are killed.
2. A book message proves only its own pair alive and never sets the touch (D1, D3): `on_book_deltas` stamps `feed_at` and nothing else, under the instrument check arm `2-pair` removes; `bid` and `ask` are set in `on_quote` alone.
3. The book is subscribed and released exactly where the quotes are (D5): `git grep -n 'subscribe_quotes\|subscribe_book_deltas' -- cli` prints, beside `ProbeExecutor`'s docstring, one subscribe of each, adjacent, and one release of each, in `_unsubscribe_feed`, which the three former release sites call; arms `2-subscribe`, `2-release` and `2-apart`.
4. The depth is one Kraken takes and the call binds against the wheel (D2): the subscription's case asserts `(…, BookType.L2_MBP, 100)`, arm `2-depth`; the bind case reads production's two calls against the real `Strategy`, arm `2-bind`; `BookType` is pinned where the executor imports it from, arm `2-pin`.
5. A dead feed still revokes on the first tick past 30 s, from a resting order and from a waiting reprice (D1): the resting order by the second ladder case, arm `2-disarm`; the waiting reprice by the third case's last assertion and the existing `test_quote_silence_while_a_reprice_waits_revokes_on_the_tick_with_no_cancel`, which no arm's mutation reaches, since `2-waiting`'s is killed by the third case's live-book half (item 1).
6. The harness peer's empty snapshot (D8) is sent after the acknowledgement; arm `1-snapshot`.
7. Task 4 adds no list item to a top-level runbook page; `tests/test_guidance_guard.py` is in its test command.
8. Task 5's entry carries the options as sent and the ruling verbatim, from `.local/gonogo/spec00178/s178-asks.md` in the main checkout.
9. Each end of an intent the executor journals but `filled` and `carried` writes one line, at INFO for the three rest-mode passes and at WARNING for every other outcome, from `_log_intent_end` alone, which `_journal_intent`, `_settle_restored_intent` and `_settle_pending_intents` call (D10): `git grep -n 'of plan %s refused' -- cli` prints nothing once `_refuse_intent`'s line is gone; arms `6-revoke` and `6-refuse` each take the line off one outcome, `6-pass` moves the passes to WARNING, and `6-restored` and `6-startup` take the line off the restored and the startup writer, and each is killed; the line's format string is a literal `tests/test_internal_terms_not_operator_visible.py` scans, in Task 6's test command.
### Task 1: The restart harness's data peer answers a book subscribe with an empty snapshot (spec D8)
**Files:** `tests/kraken_loopback.py`, `tests/test_kraken_loopback.py`.
`WsPeer` sends, after a `book` subscribe's acknowledgement, one empty snapshot per symbol, logged as the peer logs every frame it sends; the case opens a real WebSocket client to the peer and reads both frames.
- [ ] **Step 1: `tests/test_kraken_loopback.py`** — three replacements, in this order.
Replace in `tests/test_kraken_loopback.py`:
```python

import socket
```
with:
```python

import json
import socket
```
Replace in `tests/test_kraken_loopback.py`:
```python
import time

```
with:
```python
import time

from websockets.sync.client import connect

```
Replace in `tests/test_kraken_loopback.py`:
```python
    assert left == []

```
with:
```python
    assert left == []


def test_the_data_peer_answers_a_book_subscribe_with_its_ack_then_an_empty_snapshot_per_symbol():
    """The adapter waits 10 s after a `book` subscribe for the pair's snapshot and re-subscribes each 10 s until one
    comes; an empty snapshot ends that loop, and an acknowledgement alone would leave it re-subscribing for as long as the
    book stays subscribed."""
    peer = lb.WsPeer("data")
    try:
        with connect(peer.url) as ws:
            subscribe = {"method": "subscribe", "params": {"channel": "book", "symbol": ["SOL/EUR"], "depth": 100}, "req_id": 1}
            ws.send(json.dumps(subscribe))
            ack, snapshot = json.loads(ws.recv(timeout=5)), json.loads(ws.recv(timeout=5))
    finally:
        peer.close()

    assert (ack["method"], ack["success"], ack["result"]["channel"]) == ("subscribe", True, "book")
    assert (snapshot["channel"], snapshot["type"]) == ("book", "snapshot")
    assert [(book["symbol"], book["bids"], book["asks"]) for book in snapshot["data"]] == [("SOL/EUR", [], [])]

```
- [ ] **Step 2: Red.** Its own call:
```bash
uv run pytest tests/test_kraken_loopback.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_the_data_peer_answers_a_book_subscribe_with_its_ack_then_an_empty_snapshot_per_symbol
```
Expected: `1 failed, 3 deselected, 30 warnings` and a time, the case failing on the peer's silence after the acknowledgement.
- [ ] **Step 3: `tests/kraken_loopback.py`** — two replacements, in this order.
Replace in `tests/kraken_loopback.py`:
```python
    socket it sends nothing, since the harness hands the executor its quotes itself."""
```
with:
```python
    socket it sends an empty snapshot for each `book` subscribe and nothing else, since the harness
    hands the executor its quotes itself and the adapter re-subscribes a book every 10 s until its
    snapshot comes."""
```
Replace in `tests/kraken_loopback.py`:
```python
                    self.log.append(f"{time.time():.3f} {label} -> {json.dumps(answer)}")
                    if channel == "executions":
```
with:
```python
                    self.log.append(f"{time.time():.3f} {label} -> {json.dumps(answer)}")
                    if channel == "book":
                        for symbol in (message.get("params") or {}).get("symbol") or []:
                            book = {"symbol": symbol, "bids": [], "asks": [], "timestamp": stamp}
                            snapshot = json.dumps({"channel": "book", "type": "snapshot", "data": [book]})
                            await conn.send(snapshot)
                            self.log.append(f"{time.time():.3f} {label} -> {snapshot}")
                    if channel == "executions":
```
- [ ] **Step 4: Green.** Step 2's command again, its own call. Expected: `1 passed, 3 deselected, 30 warnings` and a time.
- [ ] **Step 5: Stage, then the gate.** Its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/quote-liveness add tests/kraken_loopback.py tests/test_kraken_loopback.py
```
Then `uv run pre-commit run -a` until clean, and this `add` again where it rewrote a file.
- [ ] **Step 6: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests tests/kraken_loopback.py tests/test_kraken_loopback.py 2>.tmp/implementer/consumers1.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task1-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 7: Commit.** The message, written to `.tmp/implementer/task1-msg.txt`: a subject `test(engine): the loopback data peer answers a book subscribe with an empty snapshot`; a body saying that `WsPeer` sends one empty `book` snapshot per symbol after a book subscribe's acknowledgement, logged as its other frames are, so the adapter's 10 s snapshot wait ends at the subscribe instead of re-subscribing for as long as an intent holds the book, and that its proof by `infra/scripts/mutate-probe.sh` is the next commit; then the Step 6 command with its file list from `.tmp/implementer/task1-tests.txt`, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
- [ ] **Step 8: The arm, on the committed tree** (*Probes*). First, its own call, the lines the control and the mutation change:
```bash
n() { sed "$2" "$1" | diff "$1" - | grep -c '^<'; }
n tests/kraken_loopback.py 's/"type": "snapshot", "data": \[book\]/"type": "update", "data": [book]/'
n tests/kraken_loopback.py '/^                            await conn.send(snapshot)$/d'
```
Expected: two lines, `1` and `1`, the control's then the mutation's. Then `: > .tmp/implementer/probes-task-1.txt`, its own call, and the arm, its own call:
Arm `1-snapshot`:
```bash
infra/scripts/mutate-probe.sh --file tests/kraken_loopback.py --control 's/"type": "snapshot", "data": \[book\]/"type": "update", "data": [book]/' --mutation '/^                            await conn.send(snapshot)$/d' -- uv run pytest tests/test_kraken_loopback.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_the_data_peer_answers_a_book_subscribe_with_its_ack_then_an_empty_snapshot_per_symbol'
```
Expected: `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 9: Commit the verdict**, by *Probes*: the message, written to `.tmp/implementer/task1-probes-msg.txt`, a subject `test(engine): Task 1's 1 arm(s) proven by infra/scripts/mutate-probe.sh`, a body of `.tmp/implementer/probes-task-1.txt` whole, then the two trailers the session gives; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/quote-liveness commit --allow-empty -F .tmp/implementer/task1-probes-msg.txt
```
### Task 2: The executor's feed clock, the book's subscription, and the revoke reading the clock (spec D1 to D7)
**Files:** `cli/engine/executor.py`, `tests/engine_executor_builders.py`, `tests/test_engine_executor.py`, `tests/test_engine_executor_ladder.py`, `tests/test_engine_executor_submit.py`, `tests/test_nautilus_interface_pin.py`.
`_start_intent` subscribes the pair's book at `_BOOK_DEPTH`, 100, after its quotes; `on_book_deltas` stamps `feed_at` for the active pair; `on_quote` stamps `last_quote_at` and `feed_at` from one clock read; both revoke checks read `feed_at`; `_unsubscribe_feed` releases the quotes and then the book, each in its own `try`, at the three sites that released the quotes. `StubClient` gains the two book calls, recording into `book_subscribed` and `book_unsubscribed`, both on the offers guard's plumbing list. Seven cases: four ladder cases on a live book, a dead one, a waiting reprice and another pair's book; the subscription's arguments and release; a raising quote release leaving the book's standing; the two calls bound against the real `Strategy`. `BookType`, a name the executor now imports from `nautilus_trader.model`, joins `PINNED_SYMBOLS`, which `test_the_pin_covers_every_nautilus_name_cli_imports` holds to every such import.
- [ ] **Step 1: The tests** — three replacements in `tests/engine_executor_builders.py`, five replacements in `tests/test_engine_executor.py`, two replacements in `tests/test_engine_executor_ladder.py`, two replacements in `tests/test_engine_executor_submit.py` and one replacement in `tests/test_nautilus_interface_pin.py`, in this order.
Replace in `tests/engine_executor_builders.py`:
```python
    AccountId,
    ClientId,
```
with:
```python
    AccountId,
    BookAction,
    BookOrder,
    ClientId,
```
Replace in `tests/engine_executor_builders.py`:
```python
    OrderAccepted,
    OrderCancelDenied,
```
with:
```python
    OrderAccepted,
    OrderBookDelta,
    OrderBookDeltas,
    OrderCancelDenied,
```
Replace in `tests/engine_executor_builders.py`:
```python
        InstrumentId.from_str(instrument_id), Price(bid, precision), Price(ask, precision), _QUOTE_SIZE, _QUOTE_SIZE, 0, 0
    )


```
with:
```python
        InstrumentId.from_str(instrument_id), Price(bid, precision), Price(ask, precision), _QUOTE_SIZE, _QUOTE_SIZE, 0, 0
    )


def _book_deltas(instrument_id="BTC/EUR.KRAKEN"):
    """A REAL `OrderBookDeltas`, as the strategy's book topic delivers one frame of the pair's book: a single level's
    update."""
    instrument = InstrumentId.from_str(instrument_id)
    level = BookOrder(OrderSide.BUY, Price(29990.0, 1), _QUOTE_SIZE, 0)
    return OrderBookDeltas(instrument, [OrderBookDelta(instrument, BookAction.UPDATE, level, 0, 0, 0, 0)])


```
Replace in `tests/test_engine_executor.py`:
```python
        self.unsubscribed = []
        self._submit_raises = submit_raises
```
with:
```python
        self.unsubscribed = []
        self.book_subscribed = []
        self.book_unsubscribed = []
        self._submit_raises = submit_raises
```
Replace in `tests/test_engine_executor.py`:
```python
        self.unsubscribed.append(str(instrument_id))

```
with:
```python
        self.unsubscribed.append(str(instrument_id))

    def subscribe_book_deltas(self, instrument_id, book_type, depth=None):
        self.book_subscribed.append((str(instrument_id), book_type, depth))

    def unsubscribe_book_deltas(self, instrument_id):
        self.book_unsubscribed.append(str(instrument_id))

```
Replace in `tests/test_engine_executor.py`:
```python
    """A movable clock. The executor timestamps `last_quote_at` off its own clock, so a fixed
    `lambda: NOW` would make every advanced tick look like 30 s of quote silence and revoke the
    order long before the 15-minute time-box could ever elapse."""
```
with:
```python
    """A movable clock. The executor timestamps `feed_at`, the clock its quote-silence revoke reads,
    off its own clock, so a fixed `lambda: NOW` would make every advanced tick look like 30 s of quote
    silence and revoke the order long before the 15-minute time-box could ever elapse."""
```
Replace in `tests/test_engine_executor.py`:
```python

def test_a_real_money_answers_both_accessors_the_fill_row_reads():
```
with:
```python

def test_the_book_calls_the_executor_makes_bind_against_the_real_strategy():
    """`StubClient`'s two book methods restate the library's signatures, so binding production's own calls against the
    REAL ones is what checks them: a parameter a wheel renames or drops is red here."""
    import inspect

    from nautilus_trader.trading import Strategy

    tree = ast.parse(Path(executor_module.__file__).read_text())
    bound = []
    for call in ast.walk(tree):
        if (
            isinstance(call, ast.Call)
            and isinstance(call.func, ast.Attribute)
            and call.func.attr in ("subscribe_book_deltas", "unsubscribe_book_deltas")
            and isinstance(call.func.value, ast.Attribute)
            and call.func.value.attr == "_client"
        ):
            keywords = dict.fromkeys(kw.arg for kw in call.keywords)
            # A placeholder per argument: `bind` checks arity and keyword names, never the values.
            inspect.signature(getattr(Strategy, call.func.attr)).bind(None, *[None] * len(call.args), **keywords)
            bound.append(call.func.attr)
    assert sorted(bound) == ["subscribe_book_deltas", "unsubscribe_book_deltas"], bound


def test_a_real_money_answers_both_accessors_the_fill_row_reads():
```
Replace in `tests/test_engine_executor.py`:
```python
            frozenset({"submitted", "canceled", "subscribed", "unsubscribed", "_submit_raises", "last_order_id"}),
```
with:
```python
            frozenset(
                {
                    "submitted",
                    "canceled",
                    "subscribed",
                    "unsubscribed",
                    "book_subscribed",
                    "book_unsubscribed",
                    "_submit_raises",
                    "last_order_id",
                }
            ),
```
Replace in `tests/test_engine_executor_ladder.py`:
```python
    _advance_with_quotes,
    _canceled,
```
with:
```python
    _advance_with_quotes,
    _book_deltas,
    _canceled,
```
Replace in `tests/test_engine_executor_ladder.py`:
```python

def test_the_resting_order_age_is_published_under_its_own_mode_and_returns_to_zero(tmp_path):
```
with:
```python

# --- the feed's pulse: the pair's book keeps a still touch alive ----------------------------------


def _advance_with_book(ex, client, clock, *, seconds, instrument_id="BTC/EUR.KRAKEN"):
    """Ticks every 5 s, each after one message of a pair's book and none after a quote: a live feed whose touch stands
    still. Stops the moment a cancel goes out, so each test delivers the venue's answer itself."""
    end = clock.now + timedelta(seconds=seconds)
    while clock.now < end:
        clock.now += timedelta(seconds=5)
        ex.on_book_deltas(_book_deltas(instrument_id))
        ex.on_timer(clock.now)
        if client.canceled:
            return


def test_a_book_still_speaking_keeps_the_order_resting_past_the_bound_to_its_time_box(tmp_path):
    """The quotes tick only when the touch moves, so a still touch over a live book revokes nothing: the order rests to
    its box, which cancels and crosses as it does on live quotes."""
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))
    resting_order = client.submitted[0][0]

    _advance_with_book(ex, client, clock, seconds=16 * 60)

    assert client.canceled == [resting_order.client_order_id]
    assert clock.now == NOW + _TIME_BOX + timedelta(seconds=5), "the cancel came before the box: the bound fired"
    ex.on_order_event(_canceled(client.last_order_id))
    ioc, _ = client.submitted[1]
    assert (ioc.price, ioc.time_in_force, ioc.post_only) == (30001.0, TimeInForce.IOC, False)


def test_the_book_falling_silent_too_revokes_the_resting_order_on_the_first_tick_past_the_bound(tmp_path):
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))
    _advance_with_book(ex, client, clock, seconds=60)
    last_message = clock.now

    clock.now = last_message + timedelta(seconds=30)
    ex.on_timer(clock.now)
    assert client.canceled == []
    clock.now = last_message + timedelta(seconds=35)
    ex.on_timer(clock.now)

    assert client.canceled == [client.submitted[0][0].client_order_id]
    ex.on_order_event(_canceled(client.last_order_id))
    intent = _intent_entry(tmp_path, 0)
    assert (intent["outcome"], intent["reasons"]) == ("revoked", ["quote_silence"])


def test_a_book_still_speaking_keeps_a_waiting_reprice_and_its_falling_silent_revokes_it(tmp_path):
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))
    ex.on_order_event(_canceled(client.last_order_id))
    assert ex._active.phase == "awaiting_reprice"

    _advance_with_book(ex, client, clock, seconds=60)
    assert ex._active is not None and ex._active.phase == "awaiting_reprice"
    clock.now += timedelta(seconds=35)
    ex.on_timer(clock.now)

    assert client.canceled == [] and len(client.submitted) == 1
    intent = _intent_entry(tmp_path, 0)
    assert (intent["outcome"], intent["reasons"]) == ("revoked", ["quote_silence"])


def test_another_pairs_book_proves_nothing_of_this_pairs_feed(tmp_path):
    ex, client, clock = _resting_executor(tmp_path)
    ex.on_order_event(_accepted(client.last_order_id))

    _advance_with_book(ex, client, clock, seconds=60, instrument_id="ETH/EUR.KRAKEN")

    assert client.canceled == [client.submitted[0][0].client_order_id]
    assert clock.now == NOW + timedelta(seconds=35)


def test_the_resting_order_age_is_published_under_its_own_mode_and_returns_to_zero(tmp_path):
```
Replace in `tests/test_engine_executor_submit.py`:
```python
from nautilus_trader.model import OrderAccepted, OrderSide, OrderStatus, Price, Quantity, TimeInForce
```
with:
```python
from nautilus_trader.model import BookType, OrderAccepted, OrderSide, OrderStatus, Price, Quantity, TimeInForce
```
Replace in `tests/test_engine_executor_submit.py`:
```python

# --- the telemetry hooks -------------------------------------------------------------------------
```
with:
```python

def test_an_intent_subscribes_its_pairs_book_at_depth_100_beside_its_quotes_and_releases_both(tmp_path):
    """Depth 100 is one Kraken's `book` channel takes; at a depth it does not, the adapter logs one WARN and subscribes
    nothing."""
    client = StubClient()
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)
    assert (client.subscribed, client.book_subscribed) == (["BTC/EUR.KRAKEN"], [("BTC/EUR.KRAKEN", BookType.L2_MBP, 100)])
    ex.on_timer(NOW + timedelta(seconds=31))

    assert (client.unsubscribed, client.book_unsubscribed) == (["BTC/EUR.KRAKEN"], ["BTC/EUR.KRAKEN"])


def test_a_quote_release_that_raises_leaves_the_books_release_standing(tmp_path, monkeypatch):
    client = StubClient()

    def refuse(instrument_id):
        raise RuntimeError("the data engine refused the unsubscribe")

    monkeypatch.setattr(client, "unsubscribe_quotes", refuse)
    ex = _executor(tmp_path, client=client)
    _drop_plan(tmp_path, _plan_dict())

    ex.on_timer(NOW)
    ex.on_timer(NOW + timedelta(seconds=31))

    assert client.book_unsubscribed == ["BTC/EUR.KRAKEN"]
    assert _intent_outcome(tmp_path) == "refused"


# --- the telemetry hooks -------------------------------------------------------------------------
```
Replace in `tests/test_nautilus_interface_pin.py`:
```python
    ("nautilus_trader.model", "AccountType"),
    ("nautilus_trader.model", "ClientOrderId"),
```
with:
```python
    ("nautilus_trader.model", "AccountType"),
    ("nautilus_trader.model", "BookType"),
    ("nautilus_trader.model", "ClientOrderId"),
```
- [ ] **Step 2: Red.** Its own call:
```bash
uv run pytest tests/test_engine_executor.py tests/test_engine_executor_ladder.py tests/test_engine_executor_submit.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'book_still or book_falling or another_pairs_book or pairs_book_at_depth or books_release or book_calls'
```
Expected: `7 failed, 128 deselected, 30 warnings` and a time: the bind case finds no book call in the executor, the four ladder cases fail on `'ProbeExecutor' object has no attribute 'on_book_deltas'`, the two subscription cases find no book subscribed or released.
- [ ] **Step 3: `cli/engine/executor.py`** — thirteen replacements, in this order.
Replace in `cli/engine/executor.py`:
```python
    AccountType,
    ClientOrderId,
```
with:
```python
    AccountType,
    BookType,
    ClientOrderId,
```
Replace in `cli/engine/executor.py`:
```python
_QUOTE_SILENCE = timedelta(seconds=30)
_TIME_BOX = timedelta(minutes=15)
```
with:
```python
_QUOTE_SILENCE = timedelta(seconds=30)
# What keeps `_QUOTE_SILENCE` from revoking over a still touch: the pair's book, subscribed beside its quotes at this
# depth, stamps the feed clock it reads (`_ActiveIntent.feed_at`). One of the depths Kraken's `book` channel takes -- at
# any other the adapter logs one WARN and subscribes nothing -- and the shallowest whose book a thin pair changes inside
# the bound (spec 00178 D2).
_BOOK_DEPTH = 100
_TIME_BOX = timedelta(minutes=15)
```
Replace in `cli/engine/executor.py`:
```python
    last_quote_at: datetime | None = None
    bid: float | None = None
```
with:
```python
    last_quote_at: datetime | None = None
    # When the pair's feed last spoke: a stored quote or a message of its book. The quote-silence revoke reads this and
    # not `last_quote_at`, since the quotes tick only when the touch moves and a still touch over a live book is no dead
    # feed (spec 00178 D1).
    feed_at: datetime | None = None
    bid: float | None = None
```
Replace in `cli/engine/executor.py`:
```python
    `.subscribe_quotes(id)`, `.unsubscribe_quotes(id)`.
```
with:
```python
    `.subscribe_quotes(id)`, `.unsubscribe_quotes(id)`, `.subscribe_book_deltas(id, book_type, depth=...)`,
    `.unsubscribe_book_deltas(id)`.
```
Replace in `cli/engine/executor.py`:
```python
            elif active.last_quote_at is not None and now - active.last_quote_at > _QUOTE_SILENCE:
```
with:
```python
            elif active.feed_at is not None and now - active.feed_at > _QUOTE_SILENCE:
```
Replace in `cli/engine/executor.py`:
```python
        if active.last_quote_at is not None and now - active.last_quote_at > _QUOTE_SILENCE:
            # Repricing against a stale touch is worse than not repricing at all.
```
with:
```python
        if active.feed_at is not None and now - active.feed_at > _QUOTE_SILENCE:
            # Neither a quote nor a book message inside the bound: the feed is dead, and the order rests at a touch
            # nobody is updating.
```
Replace in `cli/engine/executor.py`:
```python
        self._client.subscribe_quotes(instrument_id)
        self._active = _ActiveIntent(
```
with:
```python
        self._client.subscribe_quotes(instrument_id)
        self._client.subscribe_book_deltas(instrument_id, BookType.L2_MBP, depth=_BOOK_DEPTH)
        self._active = _ActiveIntent(
```
Replace in `cli/engine/executor.py`:
```python
                active.last_quote_at = self._now()
```
with:
```python
                active.last_quote_at = active.feed_at = self._now()
```
Replace in `cli/engine/executor.py`:
```python
                self._finish_active("refused", ("quote handling failed",), self._active.filled)

```
with:
```python
                self._finish_active("refused", ("quote handling failed",), self._active.filled)

    def on_book_deltas(self, deltas) -> None:
        """A message of the active pair's book proves its feed alive, and does nothing else: the touch is the quote's,
        both sides or neither (`on_quote`), so a delta never prices an order."""
        active = self._active
        if active is not None and str(getattr(deltas, "instrument_id", "")) == str(active.instrument_id):
            active.feed_at = self._now()

```
Replace in `cli/engine/executor.py`:
```python
            try:
                self._client.unsubscribe_quotes(active.instrument_id)
            except Exception:
                logger.warning("unsubscribe failed for %s -- continuing", active.instrument_id, exc_info=True)
```
with:
```python
            self._unsubscribe_feed(active.instrument_id)
```
Replace in `cli/engine/executor.py`:
```python
        active = self._active
        try:
            self._client.unsubscribe_quotes(active.instrument_id)
        except Exception:
            logger.warning("unsubscribe failed for %s -- continuing", active.instrument_id, exc_info=True)
        if outcome is not None:
```
with:
```python
        active = self._active
        self._unsubscribe_feed(active.instrument_id)
        if outcome is not None:
```
Replace in `cli/engine/executor.py`:
```python
        self._reconcile_terminal(active)

```
with:
```python
        self._reconcile_terminal(active)

    def _unsubscribe_feed(self, instrument_id) -> None:
        """The intent's two subscriptions, each released on its own: one that raises leaves the other's release
        standing."""
        try:
            self._client.unsubscribe_quotes(instrument_id)
        except Exception:
            logger.warning("unsubscribe failed for %s -- continuing", instrument_id, exc_info=True)
        try:
            self._client.unsubscribe_book_deltas(instrument_id)
        except Exception:
            logger.warning("book unsubscribe failed for %s -- continuing", instrument_id, exc_info=True)

```
Replace in `cli/engine/executor.py`:
```python
        try:
            self._client.unsubscribe_quotes(active.instrument_id)
        except Exception:
            logger.warning("unsubscribe failed for %s -- continuing", active.instrument_id, exc_info=True)
```
with:
```python
        self._unsubscribe_feed(active.instrument_id)
```
- [ ] **Step 4: Green.** Step 2's command again, its own call. Expected: `7 passed, 128 deselected, 30 warnings` and a time.
- [ ] **Step 5: Stage, then the gate.** Its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/quote-liveness add cli/engine/executor.py tests/engine_executor_builders.py tests/test_engine_executor.py tests/test_engine_executor_ladder.py tests/test_engine_executor_submit.py tests/test_nautilus_interface_pin.py
```
Then `uv run pre-commit run -a` until clean, and this `add` again where it rewrote a file.
- [ ] **Step 6: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests cli/engine/executor.py tests/engine_executor_builders.py tests/test_engine_executor.py tests/test_engine_executor_ladder.py tests/test_engine_executor_submit.py tests/test_nautilus_interface_pin.py 2>.tmp/implementer/consumers2.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task2-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 7: Commit.** The message, written to `.tmp/implementer/task2-msg.txt`: a subject `fix(engine): the quote-silence revoke reads the pair's feed, its book subscribed beside its quotes`; a body saying that an intent subscribes its pair's book at depth 100 after its quotes and releases both through `_unsubscribe_feed`, each release guarded on its own, that every book message of the active pair and every stored quote stamp `feed_at`, which both revoke checks read in place of `last_quote_at`, that the touch stays the quote's, that `StubClient` gains the two book calls and the interface pin `BookType`, and that its proof by `infra/scripts/mutate-probe.sh` is the next commit; then the Step 6 command with its file list from `.tmp/implementer/task2-tests.txt`, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
- [ ] **Step 8: The arms, on the committed tree** (*Probes*). First, its own call, the lines each control and each mutation changes:
```bash
n() { sed "$2" "$1" | diff "$1" - | grep -c '^<'; }
n cli/engine/executor.py 's/^_TIME_BOX = timedelta(minutes=15)$/_TIME_BOX = timedelta(minutes=20)/'
n cli/engine/executor.py 's/^            active.feed_at = self._now()$/            pass/'
n cli/engine/executor.py 's/^_TIME_BOX = timedelta(minutes=15)$/_TIME_BOX = timedelta(minutes=20)/'
n cli/engine/executor.py 's/^        if active.feed_at is not None and now - active.feed_at > _QUOTE_SILENCE:$/        if active.last_quote_at is not None and now - active.last_quote_at > _QUOTE_SILENCE:/'
n cli/engine/executor.py 's/^_QUOTE_SILENCE = timedelta(seconds=30)$/_QUOTE_SILENCE = timedelta(seconds=60)/'
n cli/engine/executor.py 's/^            elif active.feed_at is not None and now - active.feed_at > _QUOTE_SILENCE:$/            elif active.last_quote_at is not None and now - active.last_quote_at > _QUOTE_SILENCE:/'
n cli/engine/executor.py 's/^_QUOTE_SILENCE = timedelta(seconds=30)$/_QUOTE_SILENCE = timedelta(seconds=60)/'
n cli/engine/executor.py 's/^            active.feed_at = self._now()$/            active.feed_at = None/'
n cli/engine/executor.py 's/^_QUOTE_SILENCE = timedelta(seconds=30)$/_QUOTE_SILENCE = timedelta(seconds=60)/'
n cli/engine/executor.py 's/^        if active is not None and str(getattr(deltas, "instrument_id", "")) == str(active.instrument_id):$/        if active is not None:/'
n cli/engine/executor.py 's/BookType.L2_MBP, depth=_BOOK_DEPTH)$/BookType.L1_MBP, depth=_BOOK_DEPTH)/'
n cli/engine/executor.py 's/^_BOOK_DEPTH = 100$/_BOOK_DEPTH = 25/'
n cli/engine/executor.py 's/BookType.L2_MBP, depth=_BOOK_DEPTH)$/BookType.L1_MBP, depth=_BOOK_DEPTH)/'
n cli/engine/executor.py '/^        self._client.subscribe_book_deltas(instrument_id, BookType.L2_MBP, depth=_BOOK_DEPTH)$/d'
n cli/engine/executor.py 's/BookType.L2_MBP, depth=_BOOK_DEPTH)$/BookType.L1_MBP, depth=_BOOK_DEPTH)/'
n cli/engine/executor.py 's/^            self._client.unsubscribe_book_deltas(instrument_id)$/            pass/'
n cli/engine/executor.py 's/^            self._client.unsubscribe_book_deltas(instrument_id)$/            pass/'
n cli/engine/executor.py 's/^            self._client.unsubscribe_book_deltas(instrument_id)$/            pass/; s/^            self._client.unsubscribe_quotes(instrument_id)$/            self._client.unsubscribe_quotes(instrument_id); self._client.unsubscribe_book_deltas(instrument_id)/'
n cli/engine/executor.py 's/^            self._client.unsubscribe_book_deltas(instrument_id)$/            self._client.unsubscribe_book_deltas(instrument_id, None, None, None)/'
n cli/engine/executor.py 's/depth=_BOOK_DEPTH)$/levels=_BOOK_DEPTH)/'
n tests/test_nautilus_interface_pin.py '/^    ("nautilus_trader.model", "InstrumentId"),$/d'
n tests/test_nautilus_interface_pin.py '/^    ("nautilus_trader.model", "BookType"),$/d'
```
Expected: twenty-two lines, each arm's control then its mutation in the arms' order, each `1` but the eighteenth, `2-apart`'s mutation, `2`. Then `: > .tmp/implementer/probes-task-2.txt`, its own call, and the 11 arms, each its own call:
Arm `2-stamp`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^_TIME_BOX = timedelta(minutes=15)$/_TIME_BOX = timedelta(minutes=20)/' --mutation 's/^            active.feed_at = self._now()$/            pass/' -- uv run pytest tests/test_engine_executor_ladder.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_book_still_speaking_keeps_the_order_resting_past_the_bound_to_its_time_box'
```
Arm `2-resting`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^_TIME_BOX = timedelta(minutes=15)$/_TIME_BOX = timedelta(minutes=20)/' --mutation 's/^        if active.feed_at is not None and now - active.feed_at > _QUOTE_SILENCE:$/        if active.last_quote_at is not None and now - active.last_quote_at > _QUOTE_SILENCE:/' -- uv run pytest tests/test_engine_executor_ladder.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_book_still_speaking_keeps_the_order_resting_past_the_bound_to_its_time_box'
```
Arm `2-waiting`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^_QUOTE_SILENCE = timedelta(seconds=30)$/_QUOTE_SILENCE = timedelta(seconds=60)/' --mutation 's/^            elif active.feed_at is not None and now - active.feed_at > _QUOTE_SILENCE:$/            elif active.last_quote_at is not None and now - active.last_quote_at > _QUOTE_SILENCE:/' -- uv run pytest tests/test_engine_executor_ladder.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_book_still_speaking_keeps_a_waiting_reprice_and_its_falling_silent_revokes_it'
```
Arm `2-disarm`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^_QUOTE_SILENCE = timedelta(seconds=30)$/_QUOTE_SILENCE = timedelta(seconds=60)/' --mutation 's/^            active.feed_at = self._now()$/            active.feed_at = None/' -- uv run pytest tests/test_engine_executor_ladder.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_the_book_falling_silent_too_revokes_the_resting_order_on_the_first_tick_past_the_bound'
```
Arm `2-pair`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^_QUOTE_SILENCE = timedelta(seconds=30)$/_QUOTE_SILENCE = timedelta(seconds=60)/' --mutation 's/^        if active is not None and str(getattr(deltas, "instrument_id", "")) == str(active.instrument_id):$/        if active is not None:/' -- uv run pytest tests/test_engine_executor_ladder.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_another_pairs_book_proves_nothing_of_this_pairs_feed'
```
Arm `2-depth`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/BookType.L2_MBP, depth=_BOOK_DEPTH)$/BookType.L1_MBP, depth=_BOOK_DEPTH)/' --mutation 's/^_BOOK_DEPTH = 100$/_BOOK_DEPTH = 25/' -- uv run pytest tests/test_engine_executor_submit.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_an_intent_subscribes_its_pairs_book_at_depth_100_beside_its_quotes_and_releases_both'
```
Arm `2-subscribe`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/BookType.L2_MBP, depth=_BOOK_DEPTH)$/BookType.L1_MBP, depth=_BOOK_DEPTH)/' --mutation '/^        self._client.subscribe_book_deltas(instrument_id, BookType.L2_MBP, depth=_BOOK_DEPTH)$/d' -- uv run pytest tests/test_engine_executor_submit.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_an_intent_subscribes_its_pairs_book_at_depth_100_beside_its_quotes_and_releases_both'
```
Arm `2-release`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/BookType.L2_MBP, depth=_BOOK_DEPTH)$/BookType.L1_MBP, depth=_BOOK_DEPTH)/' --mutation 's/^            self._client.unsubscribe_book_deltas(instrument_id)$/            pass/' -- uv run pytest tests/test_engine_executor_submit.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_an_intent_subscribes_its_pairs_book_at_depth_100_beside_its_quotes_and_releases_both'
```
Arm `2-apart`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            self._client.unsubscribe_book_deltas(instrument_id)$/            pass/' --mutation 's/^            self._client.unsubscribe_book_deltas(instrument_id)$/            pass/; s/^            self._client.unsubscribe_quotes(instrument_id)$/            self._client.unsubscribe_quotes(instrument_id); self._client.unsubscribe_book_deltas(instrument_id)/' -- uv run pytest tests/test_engine_executor_submit.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_quote_release_that_raises_leaves_the_books_release_standing'
```
Arm `2-bind`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            self._client.unsubscribe_book_deltas(instrument_id)$/            self._client.unsubscribe_book_deltas(instrument_id, None, None, None)/' --mutation 's/depth=_BOOK_DEPTH)$/levels=_BOOK_DEPTH)/' -- uv run pytest tests/test_engine_executor.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_the_book_calls_the_executor_makes_bind_against_the_real_strategy'
```
Arm `2-pin`:
```bash
infra/scripts/mutate-probe.sh --file tests/test_nautilus_interface_pin.py --control '/^    ("nautilus_trader.model", "InstrumentId"),$/d' --mutation '/^    ("nautilus_trader.model", "BookType"),$/d' -- uv run pytest tests/test_nautilus_interface_pin.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_the_pin_covers_every_nautilus_name_cli_imports'
```
Expected of each: `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 9: Commit the verdicts**, by *Probes*: the message, written to `.tmp/implementer/task2-probes-msg.txt`, a subject `test(engine): Task 2's 11 arm(s) proven by infra/scripts/mutate-probe.sh`, a body of `.tmp/implementer/probes-task-2.txt` whole, then the two trailers the session gives; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/quote-liveness commit --allow-empty -F .tmp/implementer/task2-probes-msg.txt
```
### Task 3: The strategy hands the executor its pair's book (spec D5), and the restart harness runs whole
**Files:** `cli/engine/node.py`, `tests/test_engine_node.py`.
`ShadowStrategy.on_book_deltas` forwards to the executor and is inert with none wired, the sixth of its executor inputs; its docstring and the section comment say so. `RecordingExecutor` records what the new forwarder hands it.
- [ ] **Step 1: `tests/test_engine_node.py`** — three replacements, in this order.
Replace in `tests/test_engine_node.py`:
```python
        self.quotes: list[object] = []
        self.events: list[object] = []
```
with:
```python
        self.quotes: list[object] = []
        self.book_deltas: list[object] = []
        self.events: list[object] = []
```
Replace in `tests/test_engine_node.py`:
```python
        self.quotes.append(tick)

```
with:
```python
        self.quotes.append(tick)

    def on_book_deltas(self, deltas):
        self.book_deltas.append(deltas)

```
Replace in `tests/test_engine_node.py`:
```python
    assert executor.events == [event]

```
with:
```python
    assert executor.events == [event]


def test_the_book_forwarder_passes_the_object_through_and_is_inert_unwired(tmp_path):
    strategy = ShadowStrategy(_config(tmp_path))
    strategy.on_book_deltas(object())

    executor = RecordingExecutor()
    strategy._executor = executor
    deltas = object()
    strategy.on_book_deltas(deltas)
    assert executor.book_deltas == [deltas]

```
- [ ] **Step 2: Red.** Its own call:
```bash
uv run pytest tests/test_engine_node.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_the_book_forwarder_passes_the_object_through_and_is_inert_unwired
```
Expected: `1 failed, 121 deselected, 30 warnings` and a time, on `TypeError: 'object' object is not an instance of 'OrderBookDeltas'`: with no forwarder the library's own `Strategy.on_book_deltas` takes the case's sentinel.
- [ ] **Step 3: `cli/engine/node.py`** — three replacements, in this order.
Replace in `cli/engine/node.py`:
```python
    The five executor forwarders below are the ONLY inputs the order path has, and each carries
    exactly what nautilus routes to this strategy. `on_socket_state` is the client's socket-state
    stream, opt-in through `subscribe_socket_state` in `on_start`, which the executor's re-read
    pass keys on. `on_order_event` in particular is the
```
with:
```python
    The six executor forwarders below are the ONLY inputs the order path has, and each carries
    exactly what nautilus routes to this strategy. `on_book_deltas` forwards the strategy's book
    messages to the executor. `on_socket_state` is the client's socket-state stream, opt-in
    through `subscribe_socket_state` in `on_start`, which the executor's re-read pass keys on.
    `on_order_event` in particular is the
```
Replace in `cli/engine/node.py`:
```python
    # --- the probe executor's four inputs ------------------------------------------------------
```
with:
```python
    # --- the probe executor's inputs -----------------------------------------------------------
```
Replace in `cli/engine/node.py`:
```python
            self._executor.on_quote(tick)

```
with:
```python
            self._executor.on_quote(tick)

    def on_book_deltas(self, deltas) -> None:
        if self._executor is not None:
            self._executor.on_book_deltas(deltas)

```
- [ ] **Step 4: Green.** Step 2's command again, its own call. Expected: `1 passed, 121 deselected, 30 warnings` and a time.
- [ ] **Step 5: Stage, then the gate.** Its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/quote-liveness add cli/engine/node.py tests/test_engine_node.py
```
Then `uv run pre-commit run -a` until clean, and this `add` again where it rewrote a file.
- [ ] **Step 6: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests cli/engine/node.py tests/test_engine_node.py 2>.tmp/implementer/consumers3.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task3-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 7: The restart harness whole** (*Slow cases*), over the same staged tree. Its own call:
```bash
ZCRYPTO_RERUN_SLOW=1 uv run pytest tests/test_cache_restart.py -n 4 -m "not retired" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Expected: `34 passed` and no `failed` or `error`, in a time inside one 600 s call; the spec's *The measured basis* reads one such run's output.
- [ ] **Step 8: Commit.** The message, written to `.tmp/implementer/task3-msg.txt`: a subject `feat(engine): the strategy forwards its pair's book to the executor`; a body saying that `ShadowStrategy.on_book_deltas` hands each book message to the executor, inert with none wired, that its docstring counts six forwarders, and that its proof by `infra/scripts/mutate-probe.sh` is the next commit; then the Step 6 command with its file list from `.tmp/implementer/task3-tests.txt`, in a code span, and its result line, and the Step 7 command in a code span and its result line, each its own paragraph; then the two trailers the session gives. Commit, its own call.
- [ ] **Step 9: The arm, on the committed tree** (*Probes*). First, its own call, the lines the control and the mutation change:
```bash
n() { sed "$2" "$1" | diff "$1" - | grep -c '^<'; }
n cli/engine/node.py 's/^    def on_book_deltas(self, deltas) -> None:$/    def on_book_deltas_unwired(self, deltas) -> None:/'
n cli/engine/node.py 's/^            self._executor.on_book_deltas(deltas)$/            pass/'
```
Expected: two lines, `1` and `1`, the control's then the mutation's. Then `: > .tmp/implementer/probes-task-3.txt`, its own call, and the arm, its own call:
Arm `3-forward`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/node.py --control 's/^    def on_book_deltas(self, deltas) -> None:$/    def on_book_deltas_unwired(self, deltas) -> None:/' --mutation 's/^            self._executor.on_book_deltas(deltas)$/            pass/' -- uv run pytest tests/test_engine_node.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_the_book_forwarder_passes_the_object_through_and_is_inert_unwired'
```
Expected: `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 10: Commit the verdict**, by *Probes*: the message, written to `.tmp/implementer/task3-probes-msg.txt`, a subject `test(engine): Task 3's 1 arm(s) proven by infra/scripts/mutate-probe.sh`, a body of `.tmp/implementer/probes-task-3.txt` whole, then the two trailers the session gives; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/quote-liveness commit --allow-empty -F .tmp/implementer/task3-probes-msg.txt
```
### Task 4: The drill runbook says what the revoke waits on (spec D7) and what an operator reads after one (spec D1)
**Files:** `infra/runbooks/drills-order-path.md`.
Three sentences in two paragraphs: the expected sequence's trigger and, after it, the adapter's checksum WARN an operator reads after a `quote_silence` revoke outside a drill, and F2's re-run's third path. The retire clause (`:385`) names `_QUOTE_SILENCE`, which stays. No guard changes and no probe is owed.
- [ ] **Step 1: Read `.claude/skills/zcrypto-refine-rules/SKILL.md` with the Read tool**, its *Before you write guidance* and its universal test, for what it asks of an edit to a top-level runbook page; never through the Skill tool (*Global Constraints*). `tests/test_guidance_guard.py` in Step 4's command is the mechanical check.
- [ ] **Step 2: `infra/runbooks/drills-order-path.md`** — two replacements, in this order.
Replace in `infra/runbooks/drills-order-path.md`:
```text
The expected sequence, from `cli/engine/executor.py`: the first tick on which one of the resting intent's revokers crosses revokes it — normally the gate's failed venue re-read (`venue_not_online`), else 30 s of quote silence (`quote_silence`) or, on a build with the stale-socket watchdog, its freeze (`socket_down`), in the order the rung-3 form below sets out — and the cancel is attempted exactly once, no retry and no fallback; it cannot reach the venue, so within a further 30 s the intent is journaled `ambiguous` with a CRITICAL line and the plan's remainder is dropped. About a minute end to end, and at the end of it the venue's state is unknown to the engine by construction.
```
with:
```text
The expected sequence, from `cli/engine/executor.py`: the first tick on which one of the resting intent's revokers crosses revokes it — normally the gate's failed venue re-read (`venue_not_online`), else 30 s with neither a quote nor a book message for the pair (`quote_silence`) or, on a build with the stale-socket watchdog, its freeze (`socket_down`), in the order the rung-3 form below sets out — and the cancel is attempted exactly once, no retry and no fallback; it cannot reach the venue, so within a further 30 s the intent is journaled `ambiguous` with a CRITICAL line and the plan's remainder is dropped. About a minute end to end, and at the end of it the venue's state is unknown to the engine by construction. A `quote_silence` revoke outside a drill's cut is read against the engine's log: `Invalid Kraken Spot L2 book for <pair>.KRAKEN: Checksum mismatch …` WARN lines for that pair before it say the adapter was discarding the pair's book frames, not that its feed died.
```
Replace in `infra/runbooks/drills-order-path.md`:
```text
F2's re-run after rung 3's first week rests its order the probe-window way, on the owner's own `rest-hold` plan in an attended probe window, on the owner's ruling of 2026-11-21, recorded in `docs/research/14.phase6-decisions.md`. Everything in this paragraph after the resting order holds for the re-run unchanged: the three revokers, the freeze, the hold, and the readings the entry records. Operator action step 1's `ambiguous` comes about 60 s into the cut and does not end the hold, which runs to the freeze CRITICAL. In week 1, on rung 3's armed loop, the resting order was a boundary's own cycle intent, its maker order at the touch, and no `rest-hold` plan was placed: cut the container while the plan's first intent rests, the induction above unchanged. Three paths can revoke the resting intent, taken in each tick's order. The account-wide stale-socket watchdog runs first: 30 s after the `socket <endpoint> is down` line, the client's report of the drop, it freezes the loop — its CRITICAL `the execution watchdog froze the loop -- socket <endpoint> down past the 30s grace …` naming the endpoint and the grace — revokes the intent with `socket_down` if it still rests, and sends a cancel for each order the Cache holds open. Then the resting intent is polled against the tick's gate verdict, its level checked ahead of its quotes: the gate re-reads Kraken's REST `SystemStatus` once its cached reading is 30 s old, the re-read fails in the cut, and the intent is revoked with `venue_not_online` — normally the first of the three, within about half a minute of the cut and the failed read's own time. Last comes the quote silence, 30 s after the last quote before the cut, revoking with `quote_silence`. The freeze CRITICAL's text names `socket_down` whichever path revoked the intent. The row ends `ambiguous` — on the cancel the library undoes, the CRITICAL `intent <n> of plan <id>: OrderCancelRejected was reconciled, not received -- the venue never answered -- the plan stops here`, or at the ack wait, `intent <n> of plan <id>: no venue answer within 30s of the cancelling -- the plan stops here` — the cut's own terminal; `revoked` is a partial cut's, the data socket alone down and the cancel's ack still reaching the engine. The freeze refuses each new intent from its CRITICAL to `the execution watchdog's freeze lifted -- the sockets are back and the re-read pass has settled`, the span `zcrypto_exec_watchdog_frozen` reads 1; the scrape is cut with the container, so it shows the 1 only where a scrape fell between the reconnect and the lift. Hold the cut until the freeze CRITICAL has logged on the host, 30 s after the drop's report; with no `socket <endpoint> is down` line, or no freeze CRITICAL, by two minutes into the cut, reconnect, and the entry records the absence as the watchdog's finding — the revoke was then `venue_not_online` or `quote_silence`. After the reconnect the re-read pass re-cancels the order by its txid, operator action step 3's line, and the freeze lifts. The entry records the reason the revoke named, read rather than predicted: an intent ending `revoked` journals it among its `reasons`, and one ending `ambiguous` journals the ambiguity's reason alone. There the row's first `OrderPendingCancel` event, written as the cancel was sent, times the revoke against the freeze CRITICAL: on the freeze's tick it was `socket_down`; on an earlier tick it was `venue_not_online` or `quote_silence`, which neither the journal nor the log tells apart, and the entry records it as that, with its time from the cut. Beside it go the cut's time, the `socket <endpoint> is down` line's time, the freeze's span, and the string on the execution socket's `socket <endpoint> is down` line against the one on its `socket <endpoint> is back` line: a return under another string is the stale entry that holds the freeze ([`engine.md#zcrypto-engine-exec-watchdog-frozen`](engine.md#zcrypto-engine-exec-watchdog-frozen)). A fill during the cut is the book's, and the re-read pass's holdings read takes it in.
```
with:
```text
F2's re-run after rung 3's first week rests its order the probe-window way, on the owner's own `rest-hold` plan in an attended probe window, on the owner's ruling of 2026-11-21, recorded in `docs/research/14.phase6-decisions.md`. Everything in this paragraph after the resting order holds for the re-run unchanged: the three revokers, the freeze, the hold, and the readings the entry records. Operator action step 1's `ambiguous` comes about 60 s into the cut and does not end the hold, which runs to the freeze CRITICAL. In week 1, on rung 3's armed loop, the resting order was a boundary's own cycle intent, its maker order at the touch, and no `rest-hold` plan was placed: cut the container while the plan's first intent rests, the induction above unchanged. Three paths can revoke the resting intent, taken in each tick's order. The account-wide stale-socket watchdog runs first: 30 s after the `socket <endpoint> is down` line, the client's report of the drop, it freezes the loop — its CRITICAL `the execution watchdog froze the loop -- socket <endpoint> down past the 30s grace …` naming the endpoint and the grace — revokes the intent with `socket_down` if it still rests, and sends a cancel for each order the Cache holds open. Then the resting intent is polled against the tick's gate verdict, its level checked ahead of its quotes: the gate re-reads Kraken's REST `SystemStatus` once its cached reading is 30 s old, the re-read fails in the cut, and the intent is revoked with `venue_not_online` — normally the first of the three, within about half a minute of the cut and the failed read's own time. Last comes the quote silence, 30 s after the last quote or book message before the cut, revoking with `quote_silence`. The freeze CRITICAL's text names `socket_down` whichever path revoked the intent. The row ends `ambiguous` — on the cancel the library undoes, the CRITICAL `intent <n> of plan <id>: OrderCancelRejected was reconciled, not received -- the venue never answered -- the plan stops here`, or at the ack wait, `intent <n> of plan <id>: no venue answer within 30s of the cancelling -- the plan stops here` — the cut's own terminal; `revoked` is a partial cut's, the data socket alone down and the cancel's ack still reaching the engine. The freeze refuses each new intent from its CRITICAL to `the execution watchdog's freeze lifted -- the sockets are back and the re-read pass has settled`, the span `zcrypto_exec_watchdog_frozen` reads 1; the scrape is cut with the container, so it shows the 1 only where a scrape fell between the reconnect and the lift. Hold the cut until the freeze CRITICAL has logged on the host, 30 s after the drop's report; with no `socket <endpoint> is down` line, or no freeze CRITICAL, by two minutes into the cut, reconnect, and the entry records the absence as the watchdog's finding — the revoke was then `venue_not_online` or `quote_silence`. After the reconnect the re-read pass re-cancels the order by its txid, operator action step 3's line, and the freeze lifts. The entry records the reason the revoke named, read rather than predicted: an intent ending `revoked` journals it among its `reasons`, and one ending `ambiguous` journals the ambiguity's reason alone. There the row's first `OrderPendingCancel` event, written as the cancel was sent, times the revoke against the freeze CRITICAL: on the freeze's tick it was `socket_down`; on an earlier tick it was `venue_not_online` or `quote_silence`, which neither the journal nor the log tells apart, and the entry records it as that, with its time from the cut. Beside it go the cut's time, the `socket <endpoint> is down` line's time, the freeze's span, and the string on the execution socket's `socket <endpoint> is down` line against the one on its `socket <endpoint> is back` line: a return under another string is the stale entry that holds the freeze ([`engine.md#zcrypto-engine-exec-watchdog-frozen`](engine.md#zcrypto-engine-exec-watchdog-frozen)). A fill during the cut is the book's, and the re-read pass's holdings read takes it in.
```
- [ ] **Step 3: Stage, then the gate.** Its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/quote-liveness add infra/runbooks/drills-order-path.md
```
Then `uv run pre-commit run -a` until clean, and this `add` again where it rewrote a file.
- [ ] **Step 4: The test command over the staged tree.** Its own call:
```bash
T="$( (infra/scripts/consumers.sh --tests infra/runbooks/drills-order-path.md 2>.tmp/implementer/consumers4.err; echo tests/test_internal_terms_not_operator_visible.py; echo tests/test_guidance_guard.py) | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task4-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 5: Commit.** The message, written to `.tmp/implementer/task4-msg.txt`: a subject `docs(runbooks): the drill's quote silence waits on the pair's book as well as its quotes`; a body saying that the expected sequence and F2's re-run now say the revoke comes 30 s after the last quote or book message for the pair, that the expected sequence names the adapter's checksum WARN an operator reads after a `quote_silence` revoke outside a drill, and that the retire clause, which names the constant, stands; then the Step 4 command with its file list from `.tmp/implementer/task4-tests.txt`, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
### Task 5: The `[00178]` entry in the decisions log (spec D9)
**Files:** `docs/research/14.phase6-decisions.md`.
One entry: the owner's question as the options were sent and the ruling, verbatim, with `(Decision: 1)`.
- [ ] **Step 1: Load `iteration-closeout`**, whose form the entry below follows.
- [ ] **Step 2: The slot.** `{{LOGGED}}` is the day `date -u +%F` prints when the entry is written; it is the replacement's one slot, and no entry is committed with it unfilled. The options and the ruling are written verbatim in the replacement, as the main checkout's `.local/gonogo/spec00178/s178-asks.md` holds them (spec, *The owner's word*).
- [ ] **Step 3: The entry** — one replacement. The slot is filled from Step 2 as the replacement is applied.
Replace in `docs/research/14.phase6-decisions.md`:
```text
  2. **"ERROR"** — "Pages at every start that registers a code. A delisted pair's orphan never heals, so it pages at every start until a store clear."
  Logged 2026-12-09 on feat/00176-orphan-currency.
```
with:
```text
  2. **"ERROR"** — "Pages at every start that registers a code. A delisted pair's orphan never heals, so it pages at every start until a store clear."
  Logged 2026-12-09 on feat/00176-orphan-currency.

[00178] What does the executor's quote-silence revoke measure while an order rests? (Decision: 1)
  Put to the owner 2026-12-13, after rung 3's 08Z AVAX/EUR buy was revoked `quote_silence` over a live book whose touch stood still 34.6 s; the options as sent, verbatim, as the main checkout's `.local/gonogo/spec00178/s178-asks.md` records them. Answered 2026-12-13, verbatim: "Take Option 1 for the fix", the coordinator's first clock read after it 10:46:09Z. Spec 00178 delivers it: the pair's book at depth 100, subscribed beside its quotes, stamps the feed clock the revoke reads (D1, D2).
  1. **"Measure the feed, not the top of the book (my pick)."** — "Count any book message for that pair as proof the quote is fresh, and keep 30 s for a feed that has actually died. This keeps the guard's purpose and fits the 15-minute time box." **Taken** (owner, 2026-12-13).
  2. **"Raise the 30 s limit."** — "It's one constant, but any value is a guess: the longest still stretch in those 110 minutes was 58 s. It also leaves an order resting longer on a feed that really has died."
  3. **"Leave it."** — "It's safe, but the book keeps lagging its targets."
  Logged {{LOGGED}} on feat/00178-quote-liveness.
```
- [ ] **Step 4: No slot is left.** Its own call:
```bash
grep -c -E '\{\{(LOGGED|STAMP|ANSWER)' docs/research/14.phase6-decisions.md
```
Expected: `0`, with grep's exit status 1, its answer for no match.
- [ ] **Step 5: Stage, then the gate.** Its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/quote-liveness add docs/research/14.phase6-decisions.md
```
Then `uv run pre-commit run -a` until clean, and this `add` again where it rewrote a file.
- [ ] **Step 6: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests docs/research/14.phase6-decisions.md 2>.tmp/implementer/consumers5.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task5-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 7: Commit.** The message, written to `.tmp/implementer/task5-msg.txt`: a subject `docs(research): the [00178] entry — the owner's ruling that the quote-silence revoke measures the feed`; a body naming the entry and that its options and answer are the owner's record, verbatim; then the Step 6 command with its file list from `.tmp/implementer/task5-tests.txt`, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
### Task 6: Each end of an intent but a fill or a carry is a line in the engine's log (spec D10)
**Files:** `cli/engine/executor.py`, `cli/engine/execledger.py`, `tests/engine_executor_builders.py`, `tests/test_engine_executor_ladder.py`, `tests/test_engine_executor_plan_walls.py`, `tests/test_engine_executor_cache_restore.py`, `tests/test_engine_executor_external.py`.
`_log_intent_end`, a module function, writes one line for each outcome but the two `_UNLOGGED_ENDS` names, `filled` and `carried`: `intent <index> of plan <plan id> (<pair>) ended <outcome> <reasons>`, at INFO for the three `_PASSED_ENDS` names, `rest_cancel_ok`, `rest_hold_expired` and `rest_hold_venue_canceled`, and at WARNING for every other outcome. `_journal_intent`, `_settle_restored_intent` and `_settle_pending_intents` call it ahead of their journal writes, the startup writer with the pair `pending_plan_intents` now yields beside each pending intent, read from the intent its plan entry journalled, which `_pending_plan_entry`'s intents carry; `_refuse_intent`'s own WARNING, which said as much less the pair, goes. Four new cases: a quote-silence revoke on a two-intent plan writes the revoke's line and the halted intent's, and no other WARNING; each rest-mode pass writes its line at INFO, and no other line at INFO or above; a restored row's revoke on the event path writes its line at WARNING, and no other WARNING; the startup pass that cancels a restarted plan's opener writes its intent's `revoked` line and the unrun intent's `refused` line after the cancel's own, and no other WARNING. The plan-walls case that read `_refuse_intent`'s line reads the outcome line in its place.
- [ ] **Step 1: The tests** — two replacements in `tests/test_engine_executor_ladder.py`, one in `tests/test_engine_executor_plan_walls.py`, one in `tests/test_engine_executor_cache_restore.py`, one in `tests/engine_executor_builders.py` and one in `tests/test_engine_executor_external.py`, in this order.
Replace in `tests/test_engine_executor_ladder.py`:
```python
from __future__ import annotations

from datetime import timedelta
```
with:
```python
from __future__ import annotations

import logging
from datetime import timedelta
```
Replace in `tests/test_engine_executor_ladder.py`:
```python

def test_rest_cancel_mode_rests_five_percent_passive_and_never_executes(tmp_path):
```
with:
```python

def test_a_quote_silence_revoke_and_the_intent_it_halts_each_write_one_warning_line(tmp_path):
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)])
    ex.on_order_event(_accepted(client.last_order_id))

    with _executor_errors(logging.WARNING) as records:
        clock.now = NOW + timedelta(seconds=35)
        ex.on_timer(clock.now)
        ex.on_order_event(_canceled(client.last_order_id))

    assert [(r.levelname, r.getMessage()) for r in records] == [
        ("WARNING", "intent 0 of plan p-1 (BTC/EUR) ended revoked ['quote_silence']"),
        ("WARNING", "intent 1 of plan p-1 (ETH/EUR) ended refused ['not run -- intent 0 was revoked mid-flight']"),
    ]


@pytest.mark.parametrize(
    ("intent", "minutes", "outcome"),
    [
        ({"mode": "rest-cancel"}, 0, "rest_cancel_ok"),
        ({"mode": "rest-hold", "offset_pct": 5.0, "hold_minutes": 1}, 3, "rest_hold_expired"),
        ({"mode": "rest-hold", "offset_pct": 5.0, "hold_minutes": 45}, 0, "rest_hold_venue_canceled"),
    ],
    ids=["drill-pass", "hold-expired", "venue-canceled"],
)
def test_a_rest_mode_pass_writes_its_line_at_info_and_nothing_at_warning(tmp_path, intent, minutes, outcome):
    """An operator reading the log at WARNING for what went wrong reads no drill pass among the faults."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(**intent)])

    with _executor_errors(logging.INFO) as records:
        ex.on_order_event(_accepted(client.last_order_id))
        _advance_with_quotes(ex, client, clock, minutes=minutes)
        ex.on_order_event(_canceled(client.last_order_id))

    assert _intent_outcome(tmp_path) == outcome
    assert [(r.levelname, r.getMessage()) for r in records] == [("INFO", f"intent 0 of plan p-1 (BTC/EUR) ended {outcome} []")]


def test_rest_cancel_mode_rests_five_percent_passive_and_never_executes(tmp_path):
```
Replace in `tests/test_engine_executor_plan_walls.py`:
```python
        ("WARNING", f"intent 0 of plan p-1 refused: {reason}"),
```
with:
```python
        ("WARNING", f"intent 0 of plan p-1 (ETH/EUR) ended refused {[reason]}"),
```
Replace in `tests/test_engine_executor_cache_restore.py`:
```python
    entry = _intent_entry(tmp_path, 0, earlier)
    assert (entry["outcome"], entry["reasons"]) == (outcome, reasons)


@pytest.mark.parametrize("minted", [False, True], ids=["venue-ack", "minted-terminal"])
```
with:
```python
    entry = _intent_entry(tmp_path, 0, earlier)
    assert (entry["outcome"], entry["reasons"]) == (outcome, reasons)


def test_a_restored_rows_intent_writes_its_end_to_the_log_as_a_running_plans_intent_does(tmp_path):
    ex, client, earlier = _kept_reducer(tmp_path, _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED)))
    canceled = _event(OrderCanceled, client_order_id="O-reducer", reconciliation=False)
    client.cache.order(ClientOrderId("O-reducer")).apply(canceled)

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_order_event(canceled)

    assert _intent_entry(tmp_path, 0, earlier)["outcome"] == "revoked"
    assert [(r.levelname, r.getMessage()) for r in records] == [
        ("WARNING", "intent 0 of plan p-before-the-restart (BTC/EUR) ended revoked ['the kept reducer ended without filling']")
    ]


@pytest.mark.parametrize("minted", [False, True], ids=["venue-ack", "minted-terminal"])
```
Replace in `tests/engine_executor_builders.py`:
```python
    intents = [{"index": i, "intent": {}, "outcome": "pending", "reasons": [], "filled_qty": 0.0} for i in range(n_intents)]
```
with:
```python
    intents = [
        {"index": i, "intent": {"symbol": "BTC/EUR"}, "outcome": "pending", "reasons": [], "filled_qty": 0.0}
        for i in range(n_intents)
    ]
```
Replace in `tests/test_engine_executor_external.py`:
```python
    assert _record(tmp_path, earlier)["submitted"][0]["state"] == "accepted"  # the row still waits on the venue's answer


def test_the_startup_pass_leaves_the_intent_of_a_reducer_it_keeps_pending(tmp_path):
```
with:
```python
    assert _record(tmp_path, earlier)["submitted"][0]["state"] == "accepted"  # the row still waits on the venue's answer


def test_the_startup_pass_writes_each_intent_it_settles_to_the_log_as_a_running_plans_intent_does(tmp_path):
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW)

    assert [(r.levelname, r.getMessage()) for r in records] == [
        ("WARNING", f"canceling adopted resting order {_TXID} -- the ledger does not carry it as a resting reducer"),
        (
            "WARNING",
            "intent 0 of plan p-before-the-restart (BTC/EUR) ended revoked ['the engine restarted while the intent was in flight']",
        ),
        (
            "WARNING",
            "intent 1 of plan p-before-the-restart (BTC/EUR) ended refused ['not run -- the engine restarted before it ran']",
        ),
    ]


def test_the_startup_pass_leaves_the_intent_of_a_reducer_it_keeps_pending(tmp_path):
```
- [ ] **Step 2: Red.** Its own call:
```bash
uv run pytest tests/test_engine_executor_ladder.py tests/test_engine_executor_plan_walls.py tests/test_engine_executor_cache_restore.py tests/test_engine_executor_external.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'quote_silence_revoke_and_the_intent_it_halts or rest_mode_pass or restored_rows_intent_writes_its_end or startup_pass_writes_each_intent or test_a_free_margin_read_that_fails_refuses_the_margin_opens_naming_the_read_and_runs_a_close_or_a_spot_open'
```
Expected: `10 failed, 190 deselected, 30 warnings` and a time: the revoke case, the pass case's three parameters, the restored-row case and the startup-pass case find no outcome line, and the plan-walls case's four parameters find `_refuse_intent`'s line where the outcome line goes.
- [ ] **Step 3: `cli/engine/executor.py` and `cli/engine/execledger.py`** — four replacements in `cli/engine/executor.py`, one in `cli/engine/execledger.py` and two more in `cli/engine/executor.py`, in this order.
Replace in `cli/engine/executor.py`:
```python
    return own if venue_order_id is None else f"{own} (Kraken {venue_order_id})"


# --- the venue reads ------------------------------------------------------------------------------
```
with:
```python
    return own if venue_order_id is None else f"{own} (Kraken {venue_order_id})"


# The ends `_log_intent_end` writes at INFO, each a completed intent and no fault: a rest-cancel drill's pass, a hold
# that ran its course, a hold the venue or the operator ended. `filled`, whose fills the library's own order events
# log, and `carried`, whose own INFO line in `_start_intent` names it, take no line; every other end is WARNING (spec
# 00178 D10).
_PASSED_ENDS = frozenset({"rest_cancel_ok", "rest_hold_expired", "rest_hold_venue_canceled"})
_UNLOGGED_ENDS = frozenset({"filled", "carried"})


def _log_intent_end(index: int, plan_id: str, pair: str, outcome: str, reasons) -> None:
    """An intent's end as its journal entry holds it, one line in the engine's log, written ahead of the entry."""
    if outcome in _UNLOGGED_ENDS:
        return
    log = logger.info if outcome in _PASSED_ENDS else logger.warning
    log("intent %d of plan %s (%s) ended %s %s", index, plan_id, pair, outcome, list(reasons))


# --- the venue reads ------------------------------------------------------------------------------
```
Replace in `cli/engine/executor.py`:
```python
            outcome, reasons = "revoked", (f"the {kind} ended {how}",)
        try:
```
with:
```python
            outcome, reasons = "revoked", (f"the {kind} ended {how}",)
        _log_intent_end(key[1], key[0], row["intent"]["symbol"], outcome, reasons)
        try:
```
Replace in `cli/engine/executor.py`:
```python
        `_finish_active` there is nothing to unsubscribe."""
        logger.warning("intent %d of plan %s refused: %s", index, self._plan.plan_id, "; ".join(reasons))
        self._journal_intent(index, "refused", reasons)
```
with:
```python
        `_finish_active` there is nothing to unsubscribe."""
        self._journal_intent(index, "refused", reasons)
```
Replace in `cli/engine/executor.py`:
```python
        """Every terminal of an intent of the running plan passes through here, so it is where a cycle-plan intent
        re-sets its gap."""
        self._set_cycle_gap(index, filled_qty)
```
with:
```python
        """Every terminal of an intent of the running plan passes through here, so it is where a cycle-plan intent
        re-sets its gap."""
        _log_intent_end(index, self._plan.plan_id, self._plan.intents[index].symbol, outcome, reasons)
        self._set_cycle_gap(index, filled_qty)
```
Replace in `cli/engine/execledger.py`:
```python
def pending_plan_intents(journal_dir: Path, now: datetime, since: datetime | None = None) -> list[tuple[datetime, str, int]]:
    """Every (boundary, plan_id, index) whose intent still reads `pending`."""
    out: list[tuple[datetime, str, int]] = []
    for doc in _exec_records_in_window(journal_dir, now, since):
        boundary = datetime.fromisoformat(doc["cycle_ts"])
        for entry in doc.get("plans", []):
            out.extend((boundary, entry["plan_id"], i["index"]) for i in entry["intents"] if i["outcome"] == "pending")
    return out
```
with:
```python
def pending_plan_intents(journal_dir: Path, now: datetime, since: datetime | None = None) -> list[tuple[datetime, str, int, str]]:
    """Every (boundary, plan_id, index, symbol) whose intent still reads `pending`, the symbol the pair its journalled
    intent names."""
    out: list[tuple[datetime, str, int, str]] = []
    for doc in _exec_records_in_window(journal_dir, now, since):
        boundary = datetime.fromisoformat(doc["cycle_ts"])
        for entry in doc.get("plans", []):
            pending = (i for i in entry["intents"] if i["outcome"] == "pending")
            out.extend((boundary, entry["plan_id"], i["index"], i["intent"]["symbol"]) for i in pending)
    return out
```
Replace in `cli/engine/executor.py`:
```python
        for boundary, plan_id, index in pending:
            key = (plan_id, index)
            if key in left:
                continue
            if key not in filled:
                outcome, reasons = "refused", ("not run -- the engine restarted before it ran",)
            elif ordered[key] > 0.0 and filled[key] >= ordered[key] - _OVERFILL_TOLERANCE:
                outcome, reasons = "filled", ()
            else:
                outcome, reasons = "revoked", ("the engine restarted while the intent was in flight",)
            try:
```
with:
```python
        for boundary, plan_id, index, symbol in pending:
            key = (plan_id, index)
            if key in left:
                continue
            if key not in filled:
                outcome, reasons = "refused", ("not run -- the engine restarted before it ran",)
            elif ordered[key] > 0.0 and filled[key] >= ordered[key] - _OVERFILL_TOLERANCE:
                outcome, reasons = "filled", ()
            else:
                outcome, reasons = "revoked", ("the engine restarted while the intent was in flight",)
            _log_intent_end(index, plan_id, symbol, outcome, reasons)
            try:
```
Replace in `cli/engine/executor.py`:
```python
                for _, plan_id, index in pending_plan_intents(self._journal_dir, self._now(), since=self._frozen_at)
```
with:
```python
                for _, plan_id, index, _ in pending_plan_intents(self._journal_dir, self._now(), since=self._frozen_at)
```
- [ ] **Step 4: Green.** Step 2's command again, its own call. Expected: `10 passed, 190 deselected, 30 warnings` and a time.
- [ ] **Step 5: Stage, then the gate.** Its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/quote-liveness add cli/engine/executor.py cli/engine/execledger.py tests/engine_executor_builders.py tests/test_engine_executor_ladder.py tests/test_engine_executor_plan_walls.py tests/test_engine_executor_cache_restore.py tests/test_engine_executor_external.py
```
Then `uv run pre-commit run -a` until clean, and this `add` again where it rewrote a file.
- [ ] **Step 6: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests cli/engine/executor.py cli/engine/execledger.py tests/engine_executor_builders.py tests/test_engine_executor_ladder.py tests/test_engine_executor_plan_walls.py tests/test_engine_executor_cache_restore.py tests/test_engine_executor_external.py 2>.tmp/implementer/consumers6.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task6-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 7: The restart harness whole** (*Slow cases*), over the same staged tree. Its own call:
```bash
ZCRYPTO_RERUN_SLOW=1 uv run pytest tests/test_cache_restart.py -n 4 -m "not retired" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Expected: `34 passed` and no `failed` or `error`, in a time inside one 600 s call.
- [ ] **Step 8: Commit.** The message, written to `.tmp/implementer/task6-msg.txt`: a subject `feat(engine): each end of an intent but a fill or a carry is a line in the engine's log`; a body saying that `_log_intent_end` writes one line for each outcome but `filled` and `carried`, naming the intent, its plan, its pair, the outcome and the reasons as the journal stores them, at INFO for the three rest-mode passes and at WARNING for every other outcome, that `_journal_intent`, `_settle_restored_intent` and `_settle_pending_intents` call it ahead of their journal writes, that `pending_plan_intents` yields each pending intent's pair for the startup writer's line and `_pending_plan_entry`'s intents carry one, that `_refuse_intent`'s own line, which said as much less the pair, is gone and the plan-walls case reads the outcome line in its place, and that its proof by `infra/scripts/mutate-probe.sh` is the next commit; then the Step 6 command with its file list from `.tmp/implementer/task6-tests.txt`, in a code span, and its result line, and the Step 7 command in a code span and its result line, each its own paragraph; then the two trailers the session gives. Commit, its own call.
- [ ] **Step 9: The arms, on the committed tree** (*Probes*). First, its own call, the lines each control and each mutation changes:
```bash
n() { sed "$2" "$1" | diff "$1" - | grep -c '^<'; }
n cli/engine/executor.py 's/^_QUOTE_SILENCE = timedelta(seconds=30)$/_QUOTE_SILENCE = timedelta(seconds=60)/'
n cli/engine/executor.py 's/^_UNLOGGED_ENDS = frozenset({"filled", "carried"})$/_UNLOGGED_ENDS = frozenset({"filled", "carried", "revoked"})/'
n cli/engine/executor.py 's/(%s) ended %s %s"/(%s) ends %s %s"/'
n cli/engine/executor.py 's/^_UNLOGGED_ENDS = frozenset({"filled", "carried"})$/_UNLOGGED_ENDS = frozenset({"filled", "carried", "refused"})/'
n cli/engine/executor.py 's/(%s) ended %s %s"/(%s) ends %s %s"/'
n cli/engine/executor.py 's/^_PASSED_ENDS = frozenset({"rest_cancel_ok", "rest_hold_expired", "rest_hold_venue_canceled"})$/_PASSED_ENDS = frozenset()/'
n cli/engine/executor.py 's/(%s) ended %s %s"/(%s) ends %s %s"/'
n cli/engine/executor.py '/^        _log_intent_end(key\[1\], key\[0\], row\["intent"\]\["symbol"\], outcome, reasons)$/d'
n cli/engine/executor.py 's/(%s) ended %s %s"/(%s) ends %s %s"/'
n cli/engine/executor.py '/^            _log_intent_end(index, plan_id, symbol, outcome, reasons)$/d'
```
Expected: ten lines, each `1`, each arm's control then its mutation in the arms' order. Then `: > .tmp/implementer/probes-task-6.txt`, its own call, and the 5 arms, each its own call:
Arm `6-revoke`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^_QUOTE_SILENCE = timedelta(seconds=30)$/_QUOTE_SILENCE = timedelta(seconds=60)/' --mutation 's/^_UNLOGGED_ENDS = frozenset({"filled", "carried"})$/_UNLOGGED_ENDS = frozenset({"filled", "carried", "revoked"})/' -- uv run pytest tests/test_engine_executor_ladder.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_quote_silence_revoke_and_the_intent_it_halts_each_write_one_warning_line'
```
Arm `6-refuse`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/(%s) ended %s %s"/(%s) ends %s %s"/' --mutation 's/^_UNLOGGED_ENDS = frozenset({"filled", "carried"})$/_UNLOGGED_ENDS = frozenset({"filled", "carried", "refused"})/' -- uv run pytest tests/test_engine_executor_plan_walls.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_free_margin_read_that_fails_refuses_the_margin_opens_naming_the_read_and_runs_a_close_or_a_spot_open'
```
Arm `6-pass`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/(%s) ended %s %s"/(%s) ends %s %s"/' --mutation 's/^_PASSED_ENDS = frozenset({"rest_cancel_ok", "rest_hold_expired", "rest_hold_venue_canceled"})$/_PASSED_ENDS = frozenset()/' -- uv run pytest tests/test_engine_executor_ladder.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_rest_mode_pass_writes_its_line_at_info_and_nothing_at_warning'
```
Arm `6-restored`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/(%s) ended %s %s"/(%s) ends %s %s"/' --mutation '/^        _log_intent_end(key\[1\], key\[0\], row\["intent"\]\["symbol"\], outcome, reasons)$/d' -- uv run pytest tests/test_engine_executor_cache_restore.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_a_restored_rows_intent_writes_its_end_to_the_log_as_a_running_plans_intent_does'
```
Arm `6-startup`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/(%s) ended %s %s"/(%s) ends %s %s"/' --mutation '/^            _log_intent_end(index, plan_id, symbol, outcome, reasons)$/d' -- uv run pytest tests/test_engine_executor_external.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_the_startup_pass_writes_each_intent_it_settles_to_the_log_as_a_running_plans_intent_does'
```
Expected of each: `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 10: Commit the verdicts**, by *Probes*: the message, written to `.tmp/implementer/task6-probes-msg.txt`, a subject `test(engine): Task 6's 5 arm(s) proven by infra/scripts/mutate-probe.sh`, a body of `.tmp/implementer/probes-task-6.txt` whole, then the two trailers the session gives; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/quote-liveness commit --allow-empty -F .tmp/implementer/task6-probes-msg.txt
```
