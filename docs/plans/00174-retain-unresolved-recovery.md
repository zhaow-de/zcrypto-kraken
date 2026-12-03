# The engine adopts `RETAIN_UNRESOLVED` Implementation Plan
> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
**Goal:** The executor reads the shapes nautilus-trader `2.0.0rc11.dev20261201` leaves under `RETAIN_UNRESOLVED` — a timed-out cancel undone by a flagged `OrderCancelRejected`, a submission retained in flight with no event, a stale open copy of an order Kraken closed — without a false page and without an order left resting unread; then `cli/engine/node.py` and the attended harness state that policy, six loopback cases driving the wheel's own timeout; then the pages, the version record, `T0232` and the decisions log say so.
**Architecture:** Tasks 1 to 7 are the rework of `cli/engine/executor.py`, one decision of the spec each, landed under `RESOLVE_LOCALLY`, where Task 1's and Task 2's new arms are unreachable and the rest are live and conservative (spec D11). Task 8 corrects the executor's docstrings, Task 9 is the catch at the stop (spec D8), and Task 10 is the flip, the last commit to change a file under `cli/`, `tests/` or `infra/scripts/`. Tasks 11 to 15 are prose: the runbook pages, the rollback's two routes, drill F2's rung-3 form with the record's owed item, the topic's close and the decisions log. Every guard a task adds or changes is proven by `infra/scripts/mutate-probe.sh` on that task's committed tree.
**Tech Stack:** Python 3.15, nautilus-trader `2.0.0rc11.dev20261201`, pytest, `tests/kraken_loopback.py` with a real `valkey-server`, `infra/scripts/mutate-probe.sh`.
**Spec:** `docs/specs/00174-retain-unresolved-recovery-design.md`
**Tier** — `uv run python infra/scripts/tier.py --paths <the 28 paths the tasks name>`, `T0232`'s file at both its paths:
```
tier: full
full cli/engine/command.py — under cli/engine/, read as a non-prose change
full cli/engine/executor.py — under cli/engine/, read as a non-prose change
full cli/engine/node.py — under cli/engine/, read as a non-prose change
full tests/engine_executor_builders.py — a test helper importing cli.config, read as a non-prose change
full tests/test_cache_restart.py — a test importing cli.engine.execgate, read as a non-prose change
full tests/test_engine_command.py — a test importing cli.config, read as a non-prose change
full tests/test_engine_executor_cache_restore.py — a test importing cli.engine.execgate, read as a non-prose change
full tests/test_engine_executor_events.py — a test importing cli.engine.execgate, read as a non-prose change
full tests/test_engine_executor_external.py — a test importing cli.engine.execgate, read as a non-prose change
full tests/test_engine_executor_ladder_cancels.py — a test importing cli.engine.errors, read as a non-prose change
full tests/test_engine_executor_ladder.py — a test importing cli.engine.execgate, read as a non-prose change
full tests/test_engine_executor_one_door.py — a test importing cli.engine.execgate, read as a non-prose change
full tests/test_engine_executor_reread.py — a test importing cli.engine.execgate, read as a non-prose change
full tests/test_engine_executor_restart.py — a test importing cli.engine.execgate, read as a non-prose change
full tests/test_engine_executor_watchdog.py — a test importing cli.engine.execgate, read as a non-prose change
full tests/test_engine_node.py — a test importing cli.config, read as a non-prose change
```
**The author's own measurement, which no task's record takes from here.** On 2026-12-02 every fence below was applied, in the plan's order, to a detached scratch worktree at `6947511ce`, each task committed there through the commit hooks before its arms ran; the run's log and its result lines are `.tmp/00174/plan/verify.log` and `.tmp/00174/plan/measured.json` in the authoring worktree, gitignored and no part of the branch. Tasks 4 to 15 were applied and run again on that run's Task 3 commit, and Tasks 11 to 15 once more on the second run's Task 10 commit, each after their fences last changed; the figures here for Tasks 4 to 10 are the second run's and those for Tasks 11 to 14 the third's. Each figure is run again by its task: a task pastes the result line its own run prints, an arm that does not print `mutate-probe: KILLED (control proven, tree restored byte-identically)` stops its task, and Task 10's whole-file run gates the flip's commit; no commit message takes a verdict or a result line from this paragraph. In that run the test commands read: Task 1 `1735 passed, 5 skipped, 240 warnings in 19.20s`, Task 2 `1748 passed, 5 skipped, 240 warnings in 19.05s`, Task 3 `1751 passed, 5 skipped, 240 warnings in 19.07s`, Task 4 `1761 passed, 5 skipped, 240 warnings in 19.43s`, Task 5 `1766 passed, 5 skipped, 240 warnings in 19.69s`, Task 6 `2046 passed, 5 skipped, 240 warnings in 24.99s`, Task 7 `1772 passed, 5 skipped, 240 warnings in 23.51s`, Task 8 `1772 passed, 5 skipped, 240 warnings in 19.95s`, Task 9 `1937 passed, 11 skipped, 244 warnings in 27.27s`, Task 10 `2131 passed, 6 skipped, 244 warnings in 37.50s`, Task 11 `2969 passed, 240 warnings in 18.26s`, Task 12 `3671 passed, 240 warnings in 30.61s`, Task 13 `1195 passed in 4.46s`, Task 14 `1373 passed in 3.47s`. Task 7's run of `tests/test_cache_restart.py` whole read `25 passed, 180 warnings in 218.84s (0:03:38)`; Task 10's six new cases read `6 passed, 180 warnings in 83.82s (0:01:23)` and its whole file `31 passed, 180 warnings in 263.68s (0:04:23)`. Each of the 63 arms printed the line above, and each count line printed `1`. Task 15's entries were appended there with stand-ins in their slots, no answer of the owner's being written anywhere, and its slot check printed `0` over them. The line numbers this plan cites are the final tree's.
## Global Constraints
- The spec, `docs/specs/00174-retain-unresolved-recovery-design.md`, is the authority, and a task that names one of its decisions reads it there; where it is silent this plan rules, in *Rulings where the spec is silent*.
- The worktree is `/home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/retain-unresolved` (branch `feat/00174-retain-unresolved-recovery`); each command runs with it as the working directory, and git takes `-C` that path. The main checkout is live.
- No task reaches a fleet host or Kraken: no `ssh`, no `infra/scripts/host-run.sh`, no converge, no `kraken` CLI, no `ZCRYPTO_LIVE_VENUE_TESTS`. None reads `/mnt/zhao-crypto/` or `data/`, none reads a vault-shaped path, and a search is `git grep` carrying the six pathspecs ':!*vault.yml' ':!*.vault' ':!*.sops.*' ':!*vault-password' ':!*vault-password.*' ':!infra/ansible/files/*_ed25519'. None runs `tests/test_grafana_push_sh.py` or the whole suite (no count command: these bind the implementer's session, which leaves no row in the tree).
- Before Task 1's first command, `mkdir -p .tmp/implementer`, its own call: each pytest run takes `--basetemp=.tmp/implementer/pt`.
- **A replacement** is applied as the step gives it. `Replace in <path>:` — the first fence is whole lines that match the file once, before the step, and is replaced whole by the fence after `with:`. `Replace the text in <path>:` — the fence, without the newline that ends it, is a run of characters that matches the file once, inside one line or across lines, and is replaced by the fence after `with:`, read the same way; `Replace every occurrence of the text in <path> (N):` matches N times, and each is replaced. A step's replacements are applied in the order given.
- **The order of a commit:** write the task's files; the gate, `uv run pre-commit run -a`, re-run until clean; `git -C <the worktree> add <the paths the commit changes>`, its own call, the gate's rewrites among them; the task's test command, its own call, exactly as the task gives it; `git -C <the worktree> commit -F <a message file>`, its own call. One kind a commit: no task here changes `CLAUDE.md` or `.claude/`.
- **A message** says what changed, then names the test command on one line, exactly as it was run, in a code span, followed in the same paragraph by the result line it printed, pasted: `` `<the command>` — <its result line> ``. The test command runs over the staged tree.
- A comment or docstring stays where a reader would act differently without it, and is correct; the ones this plan adds are in its fences, and a task adds no other.
- **Probes** (the tier is `full`): each arm a task lists runs as its own call on that task's committed tree, the script refusing a dirty one, exactly as the fence gives it. An arm's `--control` is a mutation its test must fail under, which proves the probe bites; its `--mutation` is the fault the guard exists to catch; the `-k` names the test that must kill it. `: > .tmp/implementer/probes-task-<N>.txt` before a task's arms; after each arm, its own call, `cat >> .tmp/implementer/probes-task-<N>.txt <<'EOF'` appends three lines, pasted: the arm's id, its command as the fence gives it, and `printed: ` with the script's last line. An arm whose last line is not `mutate-probe: KILLED (control proven, tree restored byte-identically)` stops the task, and no verdict is committed. The verdicts ride an empty commit, `git -C <the worktree> commit --allow-empty -F .tmp/implementer/task<N>-probes-msg.txt`, its own call: the subject the task names, the probes file pasted whole as the body, then the trailers; it names no test run, the verdicts being its result.
- **Slow cases.** A per-commit test command runs under `-m "not slow"`. Task 10's six loopback cases are each a slow row of `tests/slow-cases.txt`, between 61 s and 83 s measured; no probe runs through one, and Task 10's message records `probe skipped: slow case`. CI runs them in its own step, `uv run pytest tests/test_cache_restart.py -n 4 -m "not retired" --durations=30` (`.github/workflows/test-suite.yml:67`), the rest of the suite running with `--ignore=tests/test_cache_restart.py` (`:69`). Tasks 7 and 10 each run that file whole once, with `ZCRYPTO_RERUN_SLOW=1` so the local slow ledger deselects nothing.
- **The owner's choices.** Five choices of the spec are the owner's (D8, D12, D13 and two of D14), each written here with its recommendation taken, and Task 15 writes each answer. A different ruling amends each carrier of that choice, listed here and nowhere else, beside its entry in Task 15. **D8** — Task 9 whole, and in Task 14's `## Resolution` the clause on `engine run` ending cleanly at a stop beside an unresolved submission; Task 10's loopback case of a refused cancel reads the raise off the node and stands under either ruling, and so does Task 13's reading of the stop, which is beside no unresolved submission. **D12** — Task 12 whole, in Task 13's first replacement the sentence that opens `On a fail, or with the gap running out before the second clear` and the one after it, which send the same-gap rollback to Task 12's anchor and say until when, and in Task 15's D14 entry the clause on the same-gap rollback, beside D12's own entry. **D13** — Task 13's first replacement, the pointer at the *Rung-3 form* in its second, the three unread shapes in its third and its commit's subject, the timing of the two timed failing readings where the drill's operator step 4 carries it, a replacement of Task 11, in Task 12's first replacement and in Task 15's D12 entry the words naming drill F2 as the read whose failure opens the same-gap route, and in Task 14 the `## Resolution`'s clause naming the *Rung-3 form* as the read, its finding that opens `The suggested live read could not pass as written`, and Step 7's body. **D14, the place and the gate** — Task 13's first replacement (the gap's sequence and its two clears), its second (the open item) and its commit's subject, the same-gap route where Task 12 writes it (its first replacement, its pins bullet and its commit's body) and in Task 15's D12 entry, which stands on that gap's sequence, the gate's three statements, each saying only that an open item that names the image it binds governs that image alone, on the terms the item states, and refuses a start of it those terms do not clear, and that an open item that names none refuses the version — pre-probe step 3 of `infra/runbooks/engine-procedures.md` with its bold lead and `infra/runbooks/order-semantics-verification.md`'s sentence on the arming step, two replacements of Task 11, and the record's section lead, Task 13's fourth; none of the three says what the item clears, which the item's own sentence, Task 13's second replacement, carries once — and in Task 14 the `## Resolution`'s clause on the open item gating the image and Step 7's body. Task 11's commit carries the two runbook statements and Task 13's the record's lead with the item itself, in that order: before Task 13 no item of the record names an image, and from it on the three read alike, so at no commit of the branch does a page refuse the running image over an item that reads OPEN. The statements of the gate and of the item's clears were read on the tree Task 15 leaves, by `git grep -n -i -E 'open item|not cleared to arm|refuses to arm|refuses the version|image it binds|owed checks.*discharged first'` and `git grep -n -E "hold cleared for the drill|cleared on the owner's word|bound image|cleared for drill F2"` over `cli infra tests .claude docs` less `docs/specs` and `docs/plans`, each with the vault excludes. The gate is stated at `infra/runbooks/engine-procedures.md:123`, `infra/runbooks/order-semantics-verification.md:342` and `docs/reference/adapter-verification/2.0.0rc11.dev20261201.md:55`, the three above. Four other places stand as they are: the leads of the six earlier records (`2.0.0rc4.dev20260825.md:57`, `2.0.0rc6.dev20260915.md:75`, `2.0.0rc6.dev20260918.md:49`, `2.0.0rc6.dev20260921.md:105`, `2.0.0rc9.dev20261101.md:98` and `2.0.0rc9.dev20261106.md:145` in that directory), each of its own superseded version and none with an item that names an image; `.claude/skills/zcrypto-bump-nautilus/SKILL.md:59`, which has a bump arm with its new version's record discharged first, a `.claude/` file outside this plan's commits; `infra/runbooks/engine-procedures.md:557` and `:755` and `infra/runbooks/order-semantics-verification.md:109`, which point at step 3 and state no refusal; and `tests/test_nautilus_pin_verified.py:9`, the gate on a version with no recorded pass, another gate. The item's clears are stated as terms once, in the item, and as the sequence they come from in the *Rung-3 form*'s paragraph (Task 13's first replacement) and in Task 15's D14 entry; the archived topic's `## Resolution` says the item gates the image and names no clear. **D14, the six-probe pass** — the last sentence of Task 13's second replacement. The enumeration is this plan's lines matching, per choice, `Submission recovery incomplete|unhandled exception|_RECOVERY_INCOMPLETE|ends cleanly`, `rollback|roll back|engine-rollback-across`, `Rung-3 form|drill-f2|venue read|three ticks after` and `Owed checks|DISCHARGED|bound image|gates that image|six-probe|same[ -]gap|own converge|converge's own gap|image it binds`, each hit read, and Task 14's `## Resolution` read whole, one finding of it matching none: outside the carriers above the hits are Task 11's lead, Task 15's lead-in and entries, this plan's header, Task 13's title and header line, this bullet and *Review Focus*, which follow their tasks, and Task 4's `venue read`, there the startup classification's read of Kraken's orders.
## Rulings where the spec is silent
- **`_minted_closed` is renamed `_never_answered`** (D2), and `tests/test_engine_executor_one_door.py`'s census row follows the name. Three log lines of the executor keep the words `mints` and `minted`, their text unchanged, where the pass now also reads the rows of an unanswered cancel: the socket-down INFO `socket %s is down -- an order whose terminal this engine mints meanwhile is re-read at the venue once a socket is back`, the pass's WARNING `the re-read pass reads %d row(s) this engine minted terminal against the venue`, and in the pass's CRITICAL the words `an order this engine minted terminal may still rest at Kraken`. `tests/test_engine_executor_reread.py` asserts the first two whole, the drill page quotes the second and `infra/runbooks/engine.md` the third's words, the hand cancel the CRITICAL prescribes is the same under either policy, and D9 lists no change to them. Task 11's census is of the three pages it rewrites for the mint and no wider, for the reason D15's failure mode gives.
- **A copy the re-read pass re-cancelled is not added to `_stale_copies`** (D2's failure mode; plan-review round 2's finding on Task 2, dropped on two grounds, one for each copy, and carried in the pull request's body). `_recancel` records nothing in the set, so where Kraken's frame for the pass's cancel by txid does not close the Cache's copy, a later freeze's or trip's sweep cancels that copy again. *The plan's own-id copy*: drill F2 fails on that reading and the image does not stay. D13's readings that pass include `the row's next event an unflagged `OrderCanceled`` and, at the restart the cut owes, a boot whose `cache restore: N order(s)` `counts no order of the drill's, with no `stale open copy` line naming it`; `any of those lines absent` is a reading that fails, and D12 routes a failed read. *An `EXTERNAL` copy the pass re-cancelled by txid*: the cost is bounded and pages nobody — one refused cancel at a later sweep and up to `_INFLIGHT_SETTLED` more on a freeze's lift, no order resting at Kraken, which took the pass's cancel. The library does not apply a refusal to an `EXTERNAL` order: in the spec's measured basis (*The stale open copy, and what a later start does with it*) the copy stays `PENDING_CANCEL` and in flight, on the loopback's refusal. The executor's one line for it is then `_waited_on`'s WARNING, once per process, `order <id> has read PENDING_CANCEL and in flight since <time> with no answer -- nothing waits on it`; the library's own `[ERROR]` line ships under `container="engine-nautilus"` (`infra/ansible/roles/capture/files/config.alloy:283-285`), which `zcrypto-engine-error-logs` does not select (`infra/grafana/alerts.yaml:616`, `container="engine"`). `_venue_terminal_state` keeps its CRITICAL for an unflagged `OrderCancelRejected` that does reach the `EXTERNAL` path, so a wheel that delivers one pages there. The frame's shape and Kraken's answer to a cancel by txid of an order already closed are two of the three unread shapes Task 13 writes into the record's *For the next pin*, where a reading that the frame goes unapplied reopens this.
- **The stub executor lists what the stub Cache holds open** (D4): with the classification read, a stub test that passes no `venue_orders` would reach the production reader, which `tests/conftest.py` refuses; `_ListsOpenWhatTheCacheHolds` is the builders' default. It answers the first read made of it and fails the case on a later one, and does not tell whose read the first is: a start that reads nothing, an empty stub Cache with no row needing the read as `_resting_executor` builds it, leaves the one answer to the first re-read pass, which is then not refused. Task 4 carries the case and the arm that hold the second read's refusal.
- **The time-box test loses its unfilled `rest-cancel` case** (D5). Under the acknowledgement deadline the unfilled `rest-cancel` case of `test_the_time_box_elapsing_while_a_rest_cancel_reprice_waits_ends_it_rest_cancel_ok_or_partial_with_no_cancel` cannot arise, an order with neither an acceptance nor a fill being revoked `_ACK_WAIT` after its submission, before the time box; the case is removed and the test's docstring says why.
- **`OrderModifyRejected` is driven from the stub builders alone**: the node refuses `modify_order` (`cli/engine/node.py:442-446`), so no loopback case can send one, and Task 1's two parametrised cases feed the event.
- **A runbook task's test command names one more file**, `tests/test_internal_terms_not_operator_visible.py`, the guard over the operator-read surfaces, which no path-based reader lists. Task 13's two files have no direct reader at all, so its command is that guard and `tests/test_guidance_guard.py`, the two that walk a runbook page.
- **`docs/research/14.phase6-decisions.md` has no direct reader**, and `infra/scripts/prove-inert.py` refuses a Markdown file, so Task 15's message names the reader listing and pastes its line, and does not call the diff prose-only. Its entries go at the file's end, after `[iter-217]`'s.
- **No task writes `README.md`'s `## Usage`**: no CLI option changes. The `docs/reference/change-index.md` row is `open-pr`'s Step 4, the coordinator's.
- **`T0232`'s findings are corrected in its `## Resolution`**, where `topic-ops` has a closing topic record how it was disposed of; the findings above it stay as they were read on 2026-12-01.
## File structure
- Tasks 1 to 7 modify `cli/engine/executor.py` and its stub tests: `tests/engine_executor_builders.py` (1, 4), `tests/test_engine_executor_ladder_cancels.py` (1, 3, 5, 6), `tests/test_engine_executor_external.py` (1, 4), `tests/test_engine_executor_reread.py` (2, 3, 4, 6), `tests/test_engine_executor_one_door.py` (2, 4), `tests/test_engine_executor_restart.py` (4), `tests/test_engine_executor_cache_restore.py` (4), `tests/test_engine_executor_ladder.py` (5), `tests/test_engine_executor_events.py` (5), `tests/test_engine_executor_watchdog.py` (5, 7) and `tests/test_engine_node.py` (6).
- Task 8 modifies `cli/engine/executor.py`, docstrings alone.
- Task 9 modifies `cli/engine/command.py` and `tests/test_engine_command.py`.
- Task 10 modifies `cli/engine/node.py`, `infra/scripts/kraken-order-semantics-probe.py`, `tests/test_engine_node.py`, `tests/test_cache_restart.py` and `tests/slow-cases.txt`.
- Task 11 modifies `infra/runbooks/engine-procedures.md`, `infra/runbooks/engine.md`, `infra/runbooks/drills-order-path.md` and `infra/runbooks/order-semantics-verification.md`.
- Task 12 modifies `infra/runbooks/engine-procedures.md` and `docs/reference/fleet-pins.md`.
- Task 13 modifies `infra/runbooks/drills-order-path.md` and `docs/reference/adapter-verification/2.0.0rc11.dev20261201.md`.
- Task 14 moves `docs/open-topics/T0232-retain-unresolved-submission-recovery.md` to `docs/open-topics/archive/` and renders `docs/open-topics/README.md`.
- Task 15 modifies `docs/research/14.phase6-decisions.md`.
## Review Focus
1. The flag's readers are closed: `git grep -n -e '_UNANSWERED' -- cli tests` with the six pathspecs lists `cli/engine/executor.py:189` (the set), `:4583` (`_on_order_event`), `:4919` (`_venue_terminal_state`), `:5035` (`_on_external_event`) and `:5332` (`_on_detached_event`), and nothing under `tests/`. An unflagged refusal reaches none of them and pages as before, on both paths.
2. `_cancel_unanswered` is false for an order in flight, a closed order, an order with no history, and one whose last pending command is followed by an unflagged event; `_cached_order` withholds on it inside the pass alone, so the startup pass still finds the copy.
3. `_startup_listing` is read by the classification alone: the name is at `cli/engine/executor.py:1361` (its `None`), `:1913` (the classification's read of it) and `:2486` to `:2523` (`_read_venue_orders`, which sets it), and no row sweep takes it. A classification read that fails refuses no plan; a read a row needed that fails still refuses each plan.
4. `_stale_copies` is written at `cli/engine/executor.py:1920` (startup) and `:2326` (the pass) and read at `:4375` (`_cancel_resting`) alone; `:1358` is its empty set.
5. `_waited_on` (`cli/engine/executor.py:2032`) has two callers, `_nothing_in_flight` (`:2027`) and `_settle_refused_cancel` (`:4722`); `:1273` and `:2020` are prose. `_INFLIGHT_SETTLED` is 60 s against a ladder of 42 000 ms at the stated knobs, which `tests/test_engine_node.py` computes from `_exec_engine_config()`.
6. Task 9's catch admits the library's message from its first word and nothing else: `_RECOVERY_INCOMPLETE` is at `cli/engine/command.py:87`, `:1085` (a comment) and `:1090` (the test), and under no other path of `cli`, `tests` or `infra`.
7. The policy's two source sites move in Task 10 and nowhere else: `cli/engine/node.py:517` and `infra/scripts/kraken-order-semantics-probe.py:1838`. The other mentions `git grep -n -e 'RESOLVE_LOCALLY' -e 'RETAIN_UNRESOLVED' -- cli tests infra/scripts` lists are prose or pins: `cli/engine/command.py:1085`, `cli/engine/executor.py:129`, `:185`, `:2071`, `:3195`, `:4882`, `cli/engine/node.py:495`, `:500`, `cli/engine/order-semantics-verified.json:26`, `tests/test_engine_command.py:1578`, `tests/test_engine_executor_external.py:817`, `tests/test_engine_executor_ladder_cancels.py:863`, `:900`, `tests/test_engine_node.py:1328` (the stand-in's row) and `tests/test_nautilus_interface_pin.py:287` (the library's default).
8. Each loopback case asserts events, rows and log lines inside a 60 s window and no count of seconds; none reaches past 127.0.0.1.
9. Tasks 11 to 13 add no list item to a top-level runbook page that says `every`, `never`, `always`, `only`, `any` or `cannot` without its count; `tests/test_guidance_guard.py` is among each task's readers.
10. Each owner's choice has its carriers listed once, under *Global Constraints*; Task 15 writes the five answers, and a task outside that list does not change with a different ruling.
### Task 1: A flagged refusal is this engine's own unanswered command at the three event sites (spec D1)
**Files:** `cli/engine/executor.py`, `tests/engine_executor_builders.py`, `tests/test_engine_executor_external.py`, `tests/test_engine_executor_ladder_cancels.py`.
The set `_UNANSWERED` joins `_RECONCILED_TERMINALS` with the two refusals the library builds at an in-flight timeout under retention, and the four tests of the flag read it: the active intent's arm in `_on_order_event` (flag on the row's event, row `ambiguous`, pass armed, intent stranded with the sentence the minted terminal used), `_venue_terminal_state` and `_on_external_event` for an adopted order (WARNING, row `ambiguous`, nobody paged), and `_on_detached_event`. An unflagged refusal is the venue's and pages as before. `_EVENT_DEFAULTS` gains `OrderModifyRejected`. Under `RESOLVE_LOCALLY` the library builds no flagged refusal, so the new arms are unreachable until Task 10.
- [ ] **Step 1: `cli/engine/executor.py`** — 5 replacements, in this order.
Replace in `cli/engine/executor.py`:
```python
_RECONCILED_TERMINALS = frozenset({"OrderRejected", "OrderCanceled", "OrderExpired"})
# What an ADOPTED order's row writes as its state, on BOTH paths that write one -- the startup
```
with:
```python
_RECONCILED_TERMINALS = frozenset({"OrderRejected", "OrderCanceled", "OrderExpired"})
# What the execution engine publishes instead under `RETAIN_UNRESOLVED` when a cancel or a modify times out: the
# rejection of its own command, flagged, the order restored to the status it had. The venue refused nothing. Read by
# name and flag, never by the reason text, which is upstream's.
_RECONCILED_REFUSALS = frozenset({"OrderCancelRejected", "OrderModifyRejected"})
_UNANSWERED = _RECONCILED_TERMINALS | _RECONCILED_REFUSALS
# What an ADOPTED order's row writes as its state, on BOTH paths that write one -- the startup
```
Replace in `cli/engine/executor.py`:
```python
            payload["reason"] = str(reason)

        if name in _RECONCILED_TERMINALS and getattr(event, "reconciliation", False):
            # This terminal was MINTED by the execution engine, not sent by the venue: past its
```
with:
```python
            payload["reason"] = str(reason)

        if name in _UNANSWERED and getattr(event, "reconciliation", False):
            # A flagged cancel or modify rejection (`_RECONCILED_REFUSALS`) takes this arm too, the order restored open
            # rather than closed, and never the refused-cancel arm below, which reads Kraken's record for a refusal.
            #
            # This terminal was MINTED by the execution engine, not sent by the venue: past its
```
Replace in `cli/engine/executor.py`:
```python
        """
        if type(event).__name__ in _RECONCILED_TERMINALS and getattr(event, "reconciliation", False):
            logger.warning(
```
with:
```python
        """
        if type(event).__name__ in _UNANSWERED and getattr(event, "reconciliation", False):
            logger.warning(
```
Replace in `cli/engine/executor.py`:
```python
        boundary, row = attached
        if name in _RECONCILED_TERMINALS and getattr(event, "reconciliation", False):
            payload["reconciliation"] = True  # the flag a minted terminal carries: the ledger's own evidence of the mint
```
with:
```python
        boundary, row = attached
        if name in _UNANSWERED and getattr(event, "reconciliation", False):
            payload["reconciliation"] = True  # the flag a minted terminal carries: the ledger's own evidence of the mint
```
Replace in `cli/engine/executor.py`:
```python
        payload = self._fill_payload(event, qty) if is_fill else {"type": type(event).__name__, "at": self._now().isoformat()}
        if not is_fill and type(event).__name__ in _RECONCILED_TERMINALS and getattr(event, "reconciliation", False):
            # The third mint site: the engine minted a terminal for an order no intent holds -- the ack
```
with:
```python
        payload = self._fill_payload(event, qty) if is_fill else {"type": type(event).__name__, "at": self._now().isoformat()}
        if not is_fill and type(event).__name__ in _UNANSWERED and getattr(event, "reconciliation", False):
            # The third mint site: the engine minted a terminal for an order no intent holds -- the ack
```
- [ ] **Step 2: `tests/engine_executor_builders.py`** — 2 replacements, in this order.
Replace in `tests/engine_executor_builders.py`:
```python
    OrderFilled,
    OrderPendingCancel,
```
with:
```python
    OrderFilled,
    OrderModifyRejected,
    OrderPendingCancel,
```
Replace in `tests/engine_executor_builders.py`:
```python
    OrderCancelRejected: {"reason": "the venue said no", "reconciliation": False},
    OrderCancelDenied: {"reason": "NoExecutionClient"},
```
with:
```python
    OrderCancelRejected: {"reason": "the venue said no", "reconciliation": False},
    OrderModifyRejected: {"reason": "the venue said no", "reconciliation": False},
    OrderCancelDenied: {"reason": "NoExecutionClient"},
```
- [ ] **Step 3: `tests/test_engine_executor_external.py`** — 2 replacements, in this order.
Replace in `tests/test_engine_executor_external.py`:
```python
    OrderExpired,
    OrderPendingCancel,
```
with:
```python
    OrderExpired,
    OrderModifyRejected,
    OrderPendingCancel,
```
Replace in `tests/test_engine_executor_external.py`:
```python
    assert (source.count("self._client.cache"), source.count("self._client.strategy_id")) == (0, 0)
```
with:
```python
    assert (source.count("self._client.cache"), source.count("self._client.strategy_id")) == (0, 0)


@pytest.mark.parametrize("kind", [OrderCancelRejected, OrderModifyRejected])
def test_a_refusal_the_engine_minted_on_an_adopted_order_marks_its_row_ambiguous_and_pages_nobody(tmp_path, kind):
    """The pass cancelled the opener and no answer came: under `RETAIN_UNRESOLVED` the engine publishes the rejection
    of its own command, flagged, and the order reads ACCEPTED again. The row takes `ambiguous` with the flag, the one
    line is the mint's WARNING, and the hand-cancel CRITICAL of a refusal the venue sent is not logged.
    `test_a_cancel_the_venue_refused_on_an_adopted_order_logs_the_hand_cancel_and_leaves_the_row_accepted` is the
    unflagged arm."""
    earlier = NOW - timedelta(hours=4)
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY))
    ex.on_timer(NOW)
    assert [str(cid) for cid in client.canceled] == [_TXID]

    with _executor_errors(level=logging.WARNING) as records:
        _deliver_external_event(ex, client, _event(kind, client_order_id=_TXID, reason="EOrder:Unknown order", reconciliation=True))

    assert [(r.levelno, r.getMessage()) for r in records] == [
        (
            logging.WARNING,
            f"{kind.__name__} for {_TXID} was reconciled, not received -- no venue answer reached this engine; its row "
            "reads ambiguous until the re-read pass settles it from the venue's own report",
        )
    ]
    row = _record(tmp_path, earlier)["submitted"][0]
    assert row["state"] == "ambiguous"
    assert row["events"][-1] == {
        "type": kind.__name__,
        "at": NOW.isoformat(),
        "reason": "EOrder:Unknown order",
        "reconciliation": True,
    }
    assert client.cache.order(ClientOrderId(_TXID)).status == OrderStatus.ACCEPTED


def test_a_refusal_the_engine_minted_landing_detached_records_the_flag_and_arms_the_re_read(tmp_path):
    """The ack deadline strands the intent first, then the engine's own flagged `OrderCancelRejected` lands on a
    row no intent holds: its event carries the flag, and the re-read pass is armed for the order that may rest."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)])
    order = _resting_limit_order("O-1", venue_order_id=_TXID)
    client.cache._open_orders.append(order)
    ex.on_order_event(_event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID)))
    clock.now = NOW + timedelta(seconds=31)
    ex.on_timer(clock.now)
    assert [str(cid) for cid in client.canceled] == ["O-1"]
    for _ in range(7):
        clock.now += timedelta(seconds=5)
        ex.on_timer(clock.now)
    assert (_intent_outcome(tmp_path), ex._active) == ("ambiguous", None)
    ex._reread_tries = 0

    ex.on_order_event(_event(OrderCancelRejected, client_order_id="O-1", reason="EOrder:Unknown order", reconciliation=True))

    row = _record(tmp_path)["submitted"][0]
    assert row["events"][-1] == {"type": "OrderCancelRejected", "at": clock.now.isoformat(), "reconciliation": True}
    assert ex._reread_tries == executor_module._REREAD_ATTEMPTS
```
- [ ] **Step 4: `tests/test_engine_executor_ladder_cancels.py`** — 2 replacements, in this order.
Replace in `tests/test_engine_executor_ladder_cancels.py`:
```python
import logging
from datetime import timedelta

import pytest
from nautilus_trader.model import (
    OrderCancelDenied,
    OrderCanceled,
    OrderCancelRejected,
    OrderPendingCancel,
    OrderRejected,
    OrderStatus,
    TimeInForce,
)
from test_engine_executor import NOW, RecordingMetrics, StubClient, _Clock, _resting_limit_order, _VenueOrders

import cli.engine.executor as executor_module
```
with:
```python
import logging
from datetime import timedelta

import pytest
from nautilus_trader.model import (
    OrderCancelDenied,
    OrderCanceled,
    OrderCancelRejected,
    OrderModifyRejected,
    OrderPendingCancel,
    OrderRejected,
    OrderStatus,
    TimeInForce,
)
from test_engine_executor import NOW, RecordingMetrics, StubClient, _Clock, _resting_limit_order, _VenueOrders

import cli.engine.executor as executor_module
```
Replace in `tests/test_engine_executor_ladder_cancels.py`:
```python
    _deliver_fill(ex, client, client.last_order_id, 0.002, side="sell")

    ex.on_timer(NOW + timedelta(seconds=5))
    ex.on_quote(_quote(instrument_id="ETH/EUR.KRAKEN"))

    assert len(client.submitted) == 1
    intent = _intent_entry(tmp_path, 1)
    assert intent["outcome"] == "refused"
    assert any("exceeds the cap" in r for r in intent["reasons"])
```
with:
```python
    _deliver_fill(ex, client, client.last_order_id, 0.002, side="sell")

    ex.on_timer(NOW + timedelta(seconds=5))
    ex.on_quote(_quote(instrument_id="ETH/EUR.KRAKEN"))

    assert len(client.submitted) == 1
    intent = _intent_entry(tmp_path, 1)
    assert intent["outcome"] == "refused"
    assert any("exceeds the cap" in r for r in intent["reasons"])


@pytest.mark.parametrize("kind", [OrderCancelRejected, OrderModifyRejected])
def test_a_refusal_the_engine_minted_strands_the_intent_and_reads_no_kraken_record(tmp_path, kind):
    """Under `RETAIN_UNRESOLVED` a cancel or modify that times out is answered by the engine's own rejection of the
    command, flagged, the order back open. The venue refused nothing: the row reads `ambiguous` with the flag, the
    intent's reason is the mint's, and the refused-cancel arm -- its read of Kraken's record, its line -- is not
    reached. `test_a_cancel_rejection_parks_the_intent_ambiguous_and_halts_the_plan` is the unflagged arm."""
    venue = _VenueOrders()
    ex, client, clock = _resting_executor(
        tmp_path, intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)], venue_orders=venue
    )
    ex.on_order_event(_accepted(client.last_order_id))
    (exec_dir(tmp_path) / KILL_FILE).touch()
    clock.now = NOW + timedelta(seconds=5)
    ex.on_quote(_quote())
    ex.on_timer(clock.now)
    assert client.canceled

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_order_event(_event(kind, client_order_id=client.last_order_id, reason="EOrder:Unknown order", reconciliation=True))

    row = _record(tmp_path)["submitted"][0]
    assert (row["state"], row["events"][-1]["type"], row["events"][-1]["reconciliation"]) == ("ambiguous", kind.__name__, True)
    assert _intent_entry(tmp_path, 0)["reasons"] == [f"{kind.__name__} was reconciled, not received -- the venue never answered"]
    assert venue.calls == []
    assert not [r for r in records if "REJECTED by the venue" in r.getMessage()]
```
- [ ] **Step 5: The gate, then stage.** `uv run pre-commit run -a` until clean; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/retain-unresolved add cli/engine/executor.py tests/engine_executor_builders.py tests/test_engine_executor_external.py tests/test_engine_executor_ladder_cancels.py
```
- [ ] **Step 6: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests --direct cli/engine/executor.py tests/engine_executor_builders.py tests/test_engine_executor_external.py tests/test_engine_executor_ladder_cancels.py 2>.tmp/implementer/consumers1.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task1-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 7: Commit.** The message, written to `.tmp/implementer/task1-msg.txt`: a subject `feat(engine): a flagged OrderCancelRejected or OrderModifyRejected is the engine's own unanswered command at the three event sites`; a body saying that a refusal carrying `reconciliation` is read as the engine's own unanswered command at the active, adopted and detached sites, and that its proof by `infra/scripts/mutate-probe.sh` is the next commit; then the Step 6 command with its file list from `.tmp/implementer/task1-tests.txt`, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
- [ ] **Step 8: The arms, on the committed tree** (*Probes*). First, its own call, the lines each control and each mutation changes:
```bash
n() { sed "$2" "$1" | diff "$1" - | grep -c '^<'; }
n cli/engine/executor.py 's/^_UNANSWERED = _RECONCILED_TERMINALS | _RECONCILED_REFUSALS$/_UNANSWERED = _RECONCILED_TERMINALS/'
n cli/engine/executor.py '/    def _on_order_event/,/    def _settle_refused_cancel/s/if name in _UNANSWERED and/if name in _RECONCILED_TERMINALS and/'
n cli/engine/executor.py 's/if type(event).__name__ in _UNANSWERED and getattr(event, "reconciliation", False):$/if type(event).__name__ in _RECONCILED_TERMINALS and getattr(event, "reconciliation", False):/'
n cli/engine/executor.py '/    def _on_external_event/,/    def _on_detached_event/s/if name in _UNANSWERED and/if name in _RECONCILED_TERMINALS and/'
n cli/engine/executor.py 's/if not is_fill and type(event).__name__ in _UNANSWERED and/if not is_fill and type(event).__name__ in _RECONCILED_TERMINALS and/'
```
Expected: 5 lines, each `1`. Then the 4 arms, each its own call:
Arm `1-active`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^_UNANSWERED = _RECONCILED_TERMINALS | _RECONCILED_REFUSALS$/_UNANSWERED = _RECONCILED_TERMINALS/' --mutation '/    def _on_order_event/,/    def _settle_refused_cancel/s/if name in _UNANSWERED and/if name in _RECONCILED_TERMINALS and/' -- uv run pytest tests/test_engine_executor_ladder_cancels.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_refusal_the_engine_minted_strands_the_intent_and_reads_no_kraken_record
```
Arm `1-adopted-state`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^_UNANSWERED = _RECONCILED_TERMINALS | _RECONCILED_REFUSALS$/_UNANSWERED = _RECONCILED_TERMINALS/' --mutation 's/if type(event).__name__ in _UNANSWERED and getattr(event, "reconciliation", False):$/if type(event).__name__ in _RECONCILED_TERMINALS and getattr(event, "reconciliation", False):/' -- uv run pytest tests/test_engine_executor_external.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_refusal_the_engine_minted_on_an_adopted_order_marks_its_row_ambiguous_and_pages_nobody
```
Arm `1-adopted-flag`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^_UNANSWERED = _RECONCILED_TERMINALS | _RECONCILED_REFUSALS$/_UNANSWERED = _RECONCILED_TERMINALS/' --mutation '/    def _on_external_event/,/    def _on_detached_event/s/if name in _UNANSWERED and/if name in _RECONCILED_TERMINALS and/' -- uv run pytest tests/test_engine_executor_external.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_refusal_the_engine_minted_on_an_adopted_order_marks_its_row_ambiguous_and_pages_nobody
```
Arm `1-detached`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^_UNANSWERED = _RECONCILED_TERMINALS | _RECONCILED_REFUSALS$/_UNANSWERED = _RECONCILED_TERMINALS/' --mutation 's/if not is_fill and type(event).__name__ in _UNANSWERED and/if not is_fill and type(event).__name__ in _RECONCILED_TERMINALS and/' -- uv run pytest tests/test_engine_executor_external.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_refusal_the_engine_minted_landing_detached_records_the_flag_and_arms_the_re_read
```
Expected of each: `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 9: Commit the verdicts**, subject `test(engine): Task 1's 4 arms proven by infra/scripts/mutate-probe.sh`, by *Probes*.
### Task 2: The re-read pass reads an order whose cancel the library undid (spec D2)
**Files:** `cli/engine/executor.py`, `tests/test_engine_executor_one_door.py`, `tests/test_engine_executor_reread.py`.
`_cancel_unanswered(order)` is true for an open order out of flight whose history's last `OrderPendingCancel` or `OrderPendingUpdate` is followed at once by a flagged event. `_minted_closed` becomes `_never_answered`, the pass's population test: a minted terminal or an unanswered cancel. Inside the pass `_cached_order` withholds the copy (`in_pass`), so the venue's report alone decides; at startup the copy answers. A report still open is re-cancelled, the line naming `a cancel this engine could not get answered`; a closed report settles the row and the id joins `_stale_copies`, the copy left open at WARNING with no cancel sent. `_minted_after_a_cut` builds the retained fixture, its `terminal=True` form keeping the minted shape for the arm D1 leaves live.
- [ ] **Step 1: `cli/engine/executor.py`** — 13 replacements, in this order.
Replace in `cli/engine/executor.py`:
```python
    )


def _unread_what(venue_order_id: str) -> str:
```
with:
```python
    )


_PENDING_COMMANDS = frozenset({"OrderPendingCancel", "OrderPendingUpdate"})


def _cancel_unanswered(order) -> bool:
    """Whether `order` rests on a cancel or a modify nobody answered: it is open, not in flight, and the event after
    its last `OrderPendingCancel` or `OrderPendingUpdate` carries the `reconciliation` flag -- the timeout's own
    rejection or the library's re-read acceptance, either of which undoes the pending status with no word from the
    venue. An order whose cancel is out again reads in flight, and one the venue has since closed is not open. The
    history is read because a restart restores it. A stand-in without those attributes reads as answered."""
    if order is None or not bool(getattr(order, "is_open", False)) or bool(getattr(order, "is_inflight", False)):
        return False
    events = getattr(order, "events", None)
    history = list(events()) if callable(events) else []
    for at in range(len(history) - 1, -1, -1):
        if type(history[at]).__name__ in _PENDING_COMMANDS:
            return at + 1 < len(history) and bool(getattr(history[at + 1], "reconciliation", False))
    return False


def _unread_what(venue_order_id: str) -> str:
```
Replace in `cli/engine/executor.py`:
```python
        self._restored_fills: set[str] = set()
        # The realized PnL the Cache held per instrument at construction, what a restored position
```
with:
```python
        self._restored_fills: set[str] = set()
        # The Cache's open orders Kraken has reported closed or does not list, kept for the life of the process. A
        # cancel of one is refused, which is why a reader of this set sends it none.
        self._stale_copies: set[str] = set()
        # The realized PnL the Cache held per instrument at construction, what a restored position
```
Replace in `cli/engine/executor.py`:
```python
                for boundary, row in open_submitted_rows(self._journal_dir, now, since=self._frozen_at)
                if (self._minted_closed(row) or row["client_order_id"] in self._restored_fills) and not self._marked_here(row)
            }
```
with:
```python
                for boundary, row in open_submitted_rows(self._journal_dir, now, since=self._frozen_at)
                if (self._never_answered(row) or row["client_order_id"] in self._restored_fills) and not self._marked_here(row)
            }
```
Replace in `cli/engine/executor.py`:
```python
        self._venue_fills_floor = min((boundary for boundary, _ in entries), default=None)

    def _minted_closed(self, row: dict) -> bool:
        """Whether the Cache's order for `row` was closed by a terminal this engine minted, read off its
        history (`_minted_terminal`). A Cache that cannot be read answers no."""
        try:
```
with:
```python
        self._venue_fills_floor = min((boundary for boundary, _ in entries), default=None)

    def _never_answered(self, row: dict) -> bool:
        """Whether the Cache's order for `row` was closed by a terminal this engine minted (`_minted_terminal`) or
        rests on a cancel nobody answered (`_cancel_unanswered`), read off its history. A Cache that cannot be read
        answers no."""
        try:
```
Replace in `cli/engine/executor.py`:
```python
            return False
        return _minted_terminal(order)

    # --- the startup reconciliation of the adopted rows ----------------------------------------
```
with:
```python
            return False
        return _minted_terminal(order) or _cancel_unanswered(order)

    # --- the startup reconciliation of the adopted rows ----------------------------------------
```
Replace in `cli/engine/executor.py`:
```python
                    venue_order_id = self._read_id(row)
                    order = self._cached_order(row, venue_order_id)
                    report = None if venue_orders is None or venue_order_id is None else venue_orders.get(venue_order_id)
```
with:
```python
                    venue_order_id = self._read_id(row)
                    order = self._cached_order(row, venue_order_id, in_pass=recancel)
                    report = None if venue_orders is None or venue_order_id is None else venue_orders.get(venue_order_id)
```
Replace in `cli/engine/executor.py`:
```python
                    order_id = None if order is None else str(order.client_order_id)
                    if recancel:
```
with:
```python
                    order_id = None if order is None else str(order.client_order_id)
                    unanswered = recancel and _cancel_unanswered(order)
                    if recancel:
```
Replace in `cli/engine/executor.py`:
```python
                    if recancel and report.order_status not in _ADOPTED_TERMINAL_STATES:
                        answered = self._recancel(boundary, row, venue_order_id, report, order_id=order_id)
                        if self._restored_row(row):
```
with:
```python
                    if recancel and report.order_status not in _ADOPTED_TERMINAL_STATES:
                        answered = self._recancel(boundary, row, venue_order_id, report, order_id=order_id, unanswered=unanswered)
                        if self._restored_row(row):
```
Replace in `cli/engine/executor.py`:
```python
                    )
                    if self._restored_row(row):
```
with:
```python
                    )
                    if unanswered:
                        # The row is settled from Kraken's closed report and nothing closes the Cache's copy in this process.
                        self._stale_copies.add(order_id)
                        logger.warning(
                            "order %s is %s at the venue -- its stale open copy stays in the Cache and no cancel is sent",
                            order_id,
                            _ADOPTED_TERMINAL_STATES[report.order_status],
                        )
                    if self._restored_row(row):
```
Replace in `cli/engine/executor.py`:
```python
        cache_status: str | None = None,
    ) -> bool:
```
with:
```python
        cache_status: str | None = None,
        unanswered: bool = False,
    ) -> bool:
```
Replace in `cli/engine/executor.py`:
```python
            logger.warning(
                "re-cancelled %s -- it rested at Kraken (%s) after a terminal this engine minted; its row reads canceled",
                label,
                report.order_status.name,
            )
```
with:
```python
            logger.warning(
                "re-cancelled %s -- it rested at Kraken (%s) after %s; its row reads canceled",
                label,
                report.order_status.name,
                "a cancel this engine could not get answered" if unanswered else "a terminal this engine minted",
            )
```
Replace in `cli/engine/executor.py`:
```python
        return self._venue_fills_read.get(venue_order_id, 0.0) >= ledgered - _OVERFILL_TOLERANCE

    def _cached_order(self, row: dict, venue_order_id: str | None):
        """The Cache's answer for `row`: its order (`_cache_lookup`), unless that order was closed by
        a terminal this engine minted (`_minted_terminal`), when the Cache holds this engine's own
        guess and answers nothing, so the venue is asked. Without the cache no order is closed that
        way at startup -- reconciliation adopts open orders, and the void it can mint is not one of
```
with:
```python
        return self._venue_fills_read.get(venue_order_id, 0.0) >= ledgered - _OVERFILL_TOLERANCE

    def _cached_order(self, row: dict, venue_order_id: str | None, *, in_pass: bool = False):
        """The Cache's answer for `row`: its order (`_cache_lookup`), unless that order was closed by
        a terminal this engine minted (`_minted_terminal`), when the Cache holds this engine's own
        guess and answers nothing, so the venue is asked. Inside the re-read pass (`in_pass`) an open order
        resting on a cancel nobody answered (`_cancel_unanswered`) is withheld the same way; at startup it is
        the classification's (`_adopt_resting_orders`). Without the cache no order is closed that
        way at startup -- reconciliation adopts open orders, and the void it can mint is not one of
```
Replace in `cli/engine/executor.py`:
```python
        order = self._cache_lookup(row, venue_order_id)
        return None if _minted_terminal(order) else order

    def _cache_lookup(self, row: dict, venue_order_id: str | None):
```
with:
```python
        order = self._cache_lookup(row, venue_order_id)
        return None if _minted_terminal(order) or (in_pass and _cancel_unanswered(order)) else order

    def _cache_lookup(self, row: dict, venue_order_id: str | None):
```
- [ ] **Step 2: `tests/test_engine_executor_one_door.py`** — one replacement.
Replace in `tests/test_engine_executor_one_door.py`:
```python
    ("_cache_lookup", "_cache.client_order_id"): "the lookup itself, by txid through the Cache's own index",
    ("_minted_closed", "_cache_lookup"): "whether the copy was minted closed, the re-read pass's population",
    ("_read_venue_orders", "_cached_order"): "whether a row the venue is not asked over needs the read all the same",
```
with:
```python
    ("_cache_lookup", "_cache.client_order_id"): "the lookup itself, by txid through the Cache's own index",
    (
        "_never_answered",
        "_cache_lookup",
    ): "whether the copy was minted closed or rests on an unanswered cancel, the re-read pass's population",
    ("_read_venue_orders", "_cached_order"): "whether a row the venue is not asked over needs the read all the same",
```
- [ ] **Step 3: `tests/test_engine_executor_reread.py`** — 9 replacements, in this order.
Replace in `tests/test_engine_executor_reread.py`:
```python
from nautilus_trader.common import SocketState
from nautilus_trader.model import ClientOrderId, OrderAccepted, OrderCanceled, OrderPendingCancel, OrderStatus, VenueOrderId
from test_engine_executor import (
```
with:
```python
from nautilus_trader.common import SocketState
from nautilus_trader.model import (
    ClientOrderId,
    OrderAccepted,
    OrderCanceled,
    OrderCancelRejected,
    OrderPendingCancel,
    OrderStatus,
    VenueOrderId,
)
from test_engine_executor import (
```
Replace in `tests/test_engine_executor_reread.py`:
```python
)


def _minted_after_a_cut(tmp_path, *, venue_orders=None, venue_cancel=None):
    """Drill F2's shape on the plan's own order: a rest-hold order accepted under `_TXID`, the quote
    feed silent through the cut so the executor sends its one cancel, the venue never answering it,
    and the engine minting `OrderCanceled` for itself -- the Cache's order closed by the flagged
    terminal, the row `ambiguous`, the intent `ambiguous`, the plan dropped."""
    ex, client, clock = _resting_executor(
```
with:
```python
)


def _minted_after_a_cut(tmp_path, *, venue_orders=None, venue_cancel=None, terminal=False):
    """Drill F2's shape on the plan's own order: a rest-hold order accepted under `_TXID`, the quote
    feed silent through the cut so the executor sends its one cancel, the venue never answering it,
    and the engine publishing the rejection of its own cancel, flagged -- the Cache's order ACCEPTED
    again and out of flight, the row `ambiguous`, the intent `ambiguous`, the plan dropped. With
    `terminal` the engine mints `OrderCanceled` instead and the Cache's order is closed: the shape a
    flagged terminal still leaves."""
    ex, client, clock = _resting_executor(
```
Replace in `tests/test_engine_executor_reread.py`:
```python
    assert [str(cid) for cid in client.canceled] == ["O-1"]
    minted = _event(OrderCanceled, client_order_id="O-1", reconciliation=True)
    order.apply(minted)
    ex.on_order_event(minted)
    assert (_record(tmp_path)["submitted"][0]["state"], _intent_outcome(tmp_path)) == ("ambiguous", "ambiguous")
```
with:
```python
    assert [str(cid) for cid in client.canceled] == ["O-1"]
    order.apply(_event(OrderPendingCancel, client_order_id="O-1"))
    if terminal:
        undone = _event(OrderCanceled, client_order_id="O-1", reconciliation=True)
    else:
        undone = _event(OrderCancelRejected, client_order_id="O-1", reason="INFLIGHT_TIMEOUT", reconciliation=True)
    order.apply(undone)
    ex.on_order_event(undone)
    assert (order.status, order.is_inflight) == (OrderStatus.CANCELED if terminal else OrderStatus.ACCEPTED, False)
    assert (_record(tmp_path)["submitted"][0]["state"], _intent_outcome(tmp_path)) == ("ambiguous", "ambiguous")
```
Replace in `tests/test_engine_executor_reread.py`:
```python
    assert [r.getMessage() for r in records if r.getMessage().startswith("re-cancelled")] == [
        f"re-cancelled O-1 (Kraken {_TXID}) -- it rested at Kraken (ACCEPTED) after a terminal this engine minted; "
        "its row reads canceled"
    ]
```
with:
```python
    assert [r.getMessage() for r in records if r.getMessage().startswith("re-cancelled")] == [
        f"re-cancelled O-1 (Kraken {_TXID}) -- it rested at Kraken (ACCEPTED) after a cancel this engine could not get "
        "answered; its row reads canceled"
    ]
```
Replace in `tests/test_engine_executor_reread.py`:
```python
    assert len(venue.calls) == 1  # the arm is consumed: a later tick reads nothing


def test_a_reconnect_after_a_minted_cancel_of_an_adopted_opener_re_cancels_it_and_leaves_the_intent_the_sweep_wrote(
```
with:
```python
    assert len(venue.calls) == 1  # the arm is consumed: a later tick reads nothing


def test_a_reconnect_after_a_minted_terminal_re_cancels_the_order_still_resting_and_names_the_mint(tmp_path):
    """The flagged-terminal shape the pass still reads: the Cache's order closed by a minted `OrderCanceled`, the
    report open, the cancel by txid, and the line naming the terminal."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex, client, clock = _minted_after_a_cut(tmp_path, venue_orders=venue, venue_cancel=cancel, terminal=True)

    _reconnect(ex)
    clock.now += timedelta(seconds=5)
    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(clock.now)

    assert cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")]
    assert _record(tmp_path)["submitted"][0]["state"] == "canceled"
    assert [r.getMessage() for r in records if r.getMessage().startswith("re-cancelled")] == [
        f"re-cancelled O-1 (Kraken {_TXID}) -- it rested at Kraken (ACCEPTED) after a terminal this engine minted; "
        "its row reads canceled"
    ]
    assert ex._stale_copies == set()


def _order_after(*kinds, in_flight=False):
    """A real order driven from ACCEPTED through `kinds`, each `(event class, flagged)`."""
    order = _resting_limit_order("O-1", venue_order_id=_TXID)
    for kind, flagged in kinds:
        extra = {"venue_order_id": VenueOrderId(_TXID)} if kind is OrderAccepted else {}
        order.apply(_event(kind, client_order_id="O-1", reconciliation=flagged, **extra))
    assert order.is_inflight is in_flight
    return order


@pytest.mark.parametrize(
    "kinds, in_flight, expected",
    [
        ([(OrderPendingCancel, False), (OrderCancelRejected, True)], False, True),  # the timeout's own rejection
        ([(OrderPendingCancel, False), (OrderAccepted, True)], False, True),  # the library's re-read acceptance
        ([(OrderPendingCancel, False), (OrderCancelRejected, False)], False, False),  # the venue refused: an answer
        ([(OrderPendingCancel, False), (OrderAccepted, False)], False, False),
        ([(OrderPendingCancel, False), (OrderCancelRejected, True), (OrderPendingCancel, False)], True, False),  # out again
        ([(OrderPendingCancel, False)], True, False),  # still waiting
        ([(OrderPendingCancel, False), (OrderCanceled, True)], False, False),  # closed: `_minted_terminal`'s
        ([], False, False),  # no cancel was ever sent
    ],
)
def test_an_order_rests_on_an_unanswered_cancel_only_when_the_event_after_its_last_pending_is_flagged(kinds, in_flight, expected):
    assert executor_module._cancel_unanswered(_order_after(*kinds, in_flight=in_flight)) is expected


def test_an_order_with_no_history_to_read_is_not_resting_on_an_unanswered_cancel():
    assert executor_module._cancel_unanswered(None) is False
    assert executor_module._cancel_unanswered(object()) is False


def test_an_order_reading_in_flight_is_not_resting_on_an_unanswered_cancel_whatever_its_history_says():
    """The library's own word that a command is out outranks the history: a stand-in carrying the retained
    history and reading in flight is left to the answer it waits for."""
    retained = _order_after((OrderPendingCancel, False), (OrderCancelRejected, True))

    class _InFlight:
        is_open = True
        is_inflight = True
        events = retained.events

    assert executor_module._cancel_unanswered(retained) is True
    assert executor_module._cancel_unanswered(_InFlight()) is False


def test_a_cancel_the_venue_refused_puts_no_row_in_the_re_read_pass(tmp_path):
    """The negative of the retained shape: the same order, the same pending cancel, the rejection unflagged. The
    venue answered, so a socket's return reads nothing for the row and no cancel goes out by txid."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex, client, clock = _resting_executor(
        tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)], venue_orders=venue, venue_cancel=cancel
    )
    order = _resting_limit_order("O-1", venue_order_id=_TXID)
    _hold_in_cache(client, order)
    ex.on_order_event(_event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID)))
    clock.now = NOW + timedelta(seconds=31)
    ex.on_timer(clock.now)
    order.apply(_event(OrderPendingCancel, client_order_id="O-1"))
    refused = _event(OrderCancelRejected, client_order_id="O-1", reason="EOrder:Unknown order")
    order.apply(refused)
    ex.on_order_event(refused)
    reads = len(venue.calls)

    _reconnect(ex)
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)

    assert len(venue.calls) == reads and cancel.calls == []
    assert _record(tmp_path)["submitted"][0]["state"] == "accepted"


def test_the_cache_answers_at_startup_for_an_order_whose_cancel_went_unanswered_and_is_withheld_inside_the_pass(tmp_path):
    """`_cached_order` withholds the open copy from the re-read pass alone: at startup the copy is the
    classification's, and withholding it there would name an order the Cache holds as one it does not."""
    ex, client, clock = _minted_after_a_cut(tmp_path, venue_orders=_VenueOrders(), venue_cancel=_VenueCancel())
    row = _record(tmp_path)["submitted"][0]

    assert ex._cached_order(row, _TXID) is client.cache.order(ClientOrderId("O-1"))
    assert ex._cached_order(row, _TXID, in_pass=True) is None


def test_a_reconnect_after_a_minted_cancel_of_an_adopted_opener_re_cancels_it_and_leaves_the_intent_the_sweep_wrote(
```
Replace in `tests/test_engine_executor_reread.py`:
```python
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)

    assert cancel.calls == []
```
with:
```python
    clock.now += timedelta(seconds=5)
    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(clock.now)

    assert cancel.calls == []
```
Replace in `tests/test_engine_executor_reread.py`:
```python
    assert row["state"] == "canceled"
    assert [e.get("event") or e["type"] for e in row["events"]] == ["OrderAccepted", "OrderCanceled"]


def test_a_venue_report_filled_at_the_reconnect_settles_the_minted_row_filled_and_counts_it_as_a_startup_would(tmp_path):
```
with:
```python
    assert row["state"] == "canceled"
    assert [e.get("event") or e["type"] for e in row["events"]] == ["OrderAccepted", "OrderCancelRejected"]
    # Nothing closes the Cache's copy in this process: it is named once and nothing is sent to it again.
    assert client.cache.order(ClientOrderId("O-1")).status == OrderStatus.ACCEPTED and ex._stale_copies == {"O-1"}
    assert [r.getMessage() for r in records if "stale open copy" in r.getMessage()] == [
        "order O-1 is canceled at the venue -- its stale open copy stays in the Cache and no cancel is sent"
    ]


def test_a_venue_report_filled_at_the_reconnect_settles_the_minted_row_filled_and_counts_it_as_a_startup_would(tmp_path):
```
Replace in `tests/test_engine_executor_reread.py`:
```python
    """The order F2 exists for: a maker at the touch part-fills during the cut, and the private stream
    delivers the fill after the reconnect. The state machine applies it to the order held
    minted-CANCELED -- its last event is then the fill -- so the mint is read off the order's
    history, the venue is asked, and the remainder still resting is re-cancelled with the fill on
```
with:
```python
    """The order F2 exists for: a maker at the touch part-fills during the cut, and the private stream
    delivers the fill after the reconnect. The state machine applies it to the order the timeout left
    ACCEPTED -- its last event is then the fill -- so the unanswered cancel is read off the order's
    history, the venue is asked, and the remainder still resting is re-cancelled with the fill on
```
Replace in `tests/test_engine_executor_reread.py`:
```python
    ex.on_order_event(fill)
    assert (order.status, type(order.last_event).__name__) == (OrderStatus.CANCELED, "OrderFilled")

    _reconnect(ex)
```
with:
```python
    ex.on_order_event(fill)
    assert (order.status, type(order.last_event).__name__) == (OrderStatus.PARTIALLY_FILLED, "OrderFilled")

    _reconnect(ex)
```
- [ ] **Step 4: The gate, then stage.** `uv run pre-commit run -a` until clean; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/retain-unresolved add cli/engine/executor.py tests/test_engine_executor_one_door.py tests/test_engine_executor_reread.py
```
- [ ] **Step 5: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests --direct cli/engine/executor.py tests/test_engine_executor_one_door.py tests/test_engine_executor_reread.py 2>.tmp/implementer/consumers2.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task2-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 6: Commit.** The message, written to `.tmp/implementer/task2-msg.txt`: a subject `feat(engine): the re-read pass reads an order whose cancel the library undid, and leaves a closed order's stale copy alone`; a body saying that the pass's population is the orders that never got their answer under either policy, and that its proof is the next commit; then the Step 5 command with its file list from `.tmp/implementer/task2-tests.txt`, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
- [ ] **Step 7: The arms, on the committed tree** (*Probes*). First, its own call, the lines each control and each mutation changes:
```bash
n() { sed "$2" "$1" | diff "$1" - | grep -c '^<'; }
n cli/engine/executor.py 's/^            return at + 1 < len(history) and bool(getattr(history\[at + 1\], "reconciliation", False))$/            return False/'
n cli/engine/executor.py 's/^        return _minted_terminal(order) or _cancel_unanswered(order)$/        return _minted_terminal(order)/'
n cli/engine/executor.py 's/^        return _minted_terminal(order) or _cancel_unanswered(order)$/        return False/'
n cli/engine/executor.py 's/"a cancel this engine could not get answered" if unanswered else "a terminal this engine minted",$/"a terminal this engine minted",/'
n cli/engine/executor.py 's/"a cancel this engine could not get answered" if unanswered else "a terminal this engine minted",$/"a cancel this engine could not get answered",/'
n cli/engine/executor.py 's/^    if order is None or not bool(getattr(order, "is_open", False)) or bool(getattr(order, "is_inflight", False)):$/    if True:/'
n cli/engine/executor.py 's/^            return at + 1 < len(history) and bool(getattr(history\[at + 1\], "reconciliation", False))$/            return at + 1 < len(history)/'
n cli/engine/executor.py 's/^    if order is None or not bool(getattr(order, "is_open", False)) or bool(getattr(order, "is_inflight", False)):$/    if order is None or bool(getattr(order, "is_inflight", False)):/'
n cli/engine/executor.py 's/^    if order is None or not bool(getattr(order, "is_open", False)) or bool(getattr(order, "is_inflight", False)):$/    if order is None or not bool(getattr(order, "is_open", False)):/'
n cli/engine/executor.py 's/^        return _minted_terminal(order) or _cancel_unanswered(order)$/        return True/'
n cli/engine/executor.py 's/ or (in_pass and _cancel_unanswered(order)) else order$/ else order/'
n cli/engine/executor.py 's/ or (in_pass and _cancel_unanswered(order)) else order$/ or _cancel_unanswered(order) else order/'
n cli/engine/executor.py 's/^                        self._stale_copies.add(order_id)$/                        pass/'
n cli/engine/executor.py 's/^            order = self._cache_lookup(row, self._read_id(row))$/            order = self._cache.order(self._read_id(row))/'
n cli/engine/executor.py 's/^    def _never_answered(self, row: dict) -> bool:$/    def _never_answered_(self, row: dict) -> bool:/'
```
Expected: 15 lines, each `1`. Then the 11 arms, each its own call:
Arm `2-population`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            return at + 1 < len(history) and bool(getattr(history\[at + 1\], "reconciliation", False))$/            return False/' --mutation 's/^        return _minted_terminal(order) or _cancel_unanswered(order)$/        return _minted_terminal(order)/' -- uv run pytest tests/test_engine_executor_reread.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_reconnect_after_a_minted_cancel_re_cancels_the_order_still_resting_and_settles_its_row
```
Arm `2-line-unanswered`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^        return _minted_terminal(order) or _cancel_unanswered(order)$/        return False/' --mutation 's/"a cancel this engine could not get answered" if unanswered else "a terminal this engine minted",$/"a terminal this engine minted",/' -- uv run pytest tests/test_engine_executor_reread.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_reconnect_after_a_minted_cancel_re_cancels_the_order_still_resting_and_settles_its_row
```
Arm `2-line-minted`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^        return _minted_terminal(order) or _cancel_unanswered(order)$/        return False/' --mutation 's/"a cancel this engine could not get answered" if unanswered else "a terminal this engine minted",$/"a cancel this engine could not get answered",/' -- uv run pytest tests/test_engine_executor_reread.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_reconnect_after_a_minted_terminal_re_cancels_the_order_still_resting_and_names_the_mint
```
Arm `2-flag`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^    if order is None or not bool(getattr(order, "is_open", False)) or bool(getattr(order, "is_inflight", False)):$/    if True:/' --mutation 's/^            return at + 1 < len(history) and bool(getattr(history\[at + 1\], "reconciliation", False))$/            return at + 1 < len(history)/' -- uv run pytest tests/test_engine_executor_reread.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_an_order_rests_on_an_unanswered_cancel_only_when_the_event_after_its_last_pending_is_flagged
```
Arm `2-open`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            return at + 1 < len(history) and bool(getattr(history\[at + 1\], "reconciliation", False))$/            return False/' --mutation 's/^    if order is None or not bool(getattr(order, "is_open", False)) or bool(getattr(order, "is_inflight", False)):$/    if order is None or bool(getattr(order, "is_inflight", False)):/' -- uv run pytest tests/test_engine_executor_reread.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_an_order_rests_on_an_unanswered_cancel_only_when_the_event_after_its_last_pending_is_flagged
```
Arm `2-in-flight`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            return at + 1 < len(history) and bool(getattr(history\[at + 1\], "reconciliation", False))$/            return False/' --mutation 's/^    if order is None or not bool(getattr(order, "is_open", False)) or bool(getattr(order, "is_inflight", False)):$/    if order is None or not bool(getattr(order, "is_open", False)):/' -- uv run pytest tests/test_engine_executor_reread.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_an_order_reading_in_flight_is_not_resting_on_an_unanswered_cancel_whatever_its_history_says
```
Arm `2-refused-stays-out`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^        return _minted_terminal(order) or _cancel_unanswered(order)$/        return True/' --mutation 's/^            return at + 1 < len(history) and bool(getattr(history\[at + 1\], "reconciliation", False))$/            return at + 1 < len(history)/' -- uv run pytest tests/test_engine_executor_reread.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_cancel_the_venue_refused_puts_no_row_in_the_re_read_pass
```
Arm `2-startup-keeps-the-copy`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/ or (in_pass and _cancel_unanswered(order)) else order$/ else order/' --mutation 's/ or (in_pass and _cancel_unanswered(order)) else order$/ or _cancel_unanswered(order) else order/' -- uv run pytest tests/test_engine_executor_reread.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_the_cache_answers_at_startup_for_an_order_whose_cancel_went_unanswered_and_is_withheld_inside_the_pass
```
Arm `2-stale-copy`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^        return _minted_terminal(order) or _cancel_unanswered(order)$/        return False/' --mutation 's/^                        self._stale_copies.add(order_id)$/                        pass/' -- uv run pytest tests/test_engine_executor_reread.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_venue_report_closed_at_the_reconnect_settles_the_minted_row_without_a_cancel
```
Arm `2-part-fill`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            return at + 1 < len(history) and bool(getattr(history\[at + 1\], "reconciliation", False))$/            return False/' --mutation 's/^        return _minted_terminal(order) or _cancel_unanswered(order)$/        return _minted_terminal(order)/' -- uv run pytest tests/test_engine_executor_reread.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_partial_fill_applied_after_the_mint_keeps_the_row_in_the_reread_pass_which_re_cancels_the_remainder
```
Arm `2-census`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            order = self._cache_lookup(row, self._read_id(row))$/            order = self._cache.order(self._read_id(row))/' --mutation 's/^    def _never_answered(self, row: dict) -> bool:$/    def _never_answered_(self, row: dict) -> bool:/' -- uv run pytest tests/test_engine_executor_one_door.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_every_read_of_a_rows_txid_or_its_cache_copy_goes_through_the_one_door_and_every_intent_writer_is_listed
```
Expected of each: `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 8: Commit the verdicts**, subject `test(engine): Task 2's 11 arms proven by infra/scripts/mutate-probe.sh`, by *Probes*.
### Task 3: A flagged acceptance while the cancel is out is evidence, and the ack deadline's strand arms the pass (spec D3)
**Files:** `cli/engine/executor.py`, `tests/test_engine_executor_ladder_cancels.py`, `tests/test_engine_executor_reread.py`.
In `_on_order_event`'s acceptance arm, an `OrderAccepted` carrying the flag on an intent whose cancel is requested is written to the row with the flag and its venue order id, and nothing else happens: no second `accepted` is counted and no cancel is re-sent. In `_poll`, the ack deadline's strand of an intent in `cancelling` arms the re-read pass first, so an order the deadline strands before the library's timeout lands is read at Kraken.
- [ ] **Step 1: `cli/engine/executor.py`** — 2 replacements, in this order.
Replace in `cli/engine/executor.py`:
```python
            if active.phase_deadline is not None and now > active.phase_deadline:
                self._strand_ambiguous(active, f"no venue answer within {int(_ACK_WAIT.total_seconds())}s of the {active.phase}")
```
with:
```python
            if active.phase_deadline is not None and now > active.phase_deadline:
                if active.phase == "cancelling":
                    # The order may rest with no timeout event left to arm the pass: after the library's flagged
                    # re-acceptance it reads ACCEPTED and out of flight, and with no txid no timeout is published.
                    self._arm_reread_after_mint()
                self._strand_ambiguous(active, f"no venue answer within {int(_ACK_WAIT.total_seconds())}s of the {active.phase}")
```
Replace in `cli/engine/executor.py`:
```python
            # the order by its Kraken txid and this engine's own id no longer resolves it.
            active.venue_order_id = str(event.venue_order_id)
```
with:
```python
            # the order by its Kraken txid and this engine's own id no longer resolves it.
            if active.cancel_requested and getattr(event, "reconciliation", False):
                # The library's re-read of Kraken's open list while this intent's cancel is out, not a venue event:
                # evidence on the row with its txid, and no state, no count, no second cancel; the phase's deadline stands.
                payload["reconciliation"] = True
                payload["venue_order_id"] = str(event.venue_order_id)
                self._update_row(active, event=payload)
                return
            active.venue_order_id = str(event.venue_order_id)
```
- [ ] **Step 2: `tests/test_engine_executor_ladder_cancels.py`** — 2 replacements, in this order.
Replace in `tests/test_engine_executor_ladder_cancels.py`:
```python
    assert _intent_outcome(tmp_path) == "ambiguous"

    _drop_plan(tmp_path, _plan_dict(plan_id="p-2", created_at=clock.now - timedelta(minutes=1)))
```
with:
```python
    assert _intent_outcome(tmp_path) == "ambiguous"
    assert ex._reread_tries == executor_module._REREAD_ATTEMPTS  # the order may rest: the strand sends the pass to Kraken

    _drop_plan(tmp_path, _plan_dict(plan_id="p-2", created_at=clock.now - timedelta(minutes=1)))
```
Replace in `tests/test_engine_executor_ladder_cancels.py`:
```python
    assert _intent_outcome(tmp_path) == "ambiguous"


def test_a_kill_file_landing_during_the_time_box_cancel_refuses_the_fallback_ioc(tmp_path):
```
with:
```python
    assert _intent_outcome(tmp_path) == "ambiguous"
    assert ex._reread_tries == 0  # an IOC never rests: only a `cancelling` strand arms the pass


def test_a_kill_file_landing_during_the_time_box_cancel_refuses_the_fallback_ioc(tmp_path):
```
- [ ] **Step 3: `tests/test_engine_executor_reread.py`** — 2 replacements, in this order.
Replace in `tests/test_engine_executor_reread.py`:
```python
    for _ in range(7):  # 35 s on, past `_ACK_WAIT`: the deadline strands the intent first
        clock.now += timedelta(seconds=5)
        ex.on_timer(clock.now)
    assert (_intent_outcome(tmp_path), ex._active, ex._reread_tries) == ("ambiguous", None, 0)
    minted = _event(OrderCanceled, client_order_id="O-1", reconciliation=True)
    order.apply(minted)
    ex.on_order_event(minted)
```
with:
```python
    for _ in range(7):  # 35 s on, past `_ACK_WAIT`: the deadline strands the intent first
        clock.now += timedelta(seconds=5)
        ex.on_timer(clock.now)
    assert (_intent_outcome(tmp_path), ex._active) == ("ambiguous", None)
    clock.now += timedelta(seconds=5)
    ex.on_timer(clock.now)  # the strand's own arm: the order reads answered so far, and the pass reads nothing for it
    assert (ex._reread_tries, venue.calls) == (0, [])
    minted = _event(OrderCanceled, client_order_id="O-1", reconciliation=True)
    order.apply(minted)
    ex.on_order_event(minted)
```
Replace in `tests/test_engine_executor_reread.py`:
```python
    assert records[0].exc_info is not None  # logger.exception, so the traceback is in the record
    assert metrics.external == ["matched"]
    assert not _kill_file(tmp_path).exists()
```
with:
```python
    assert records[0].exc_info is not None  # logger.exception, so the traceback is in the record
    assert metrics.external == ["matched"]
    assert not _kill_file(tmp_path).exists()


def _rest_cancel_re_read_while_its_cancel_is_out(tmp_path, *, venue_orders=None, venue_cancel=None):
    """A `rest-cancel` order accepted under `_TXID`, its one cancel out, and the library's flagged re-read
    acceptance applied to the Cache's order: ACCEPTED again, out of flight, the acceptance not yet delivered."""
    ex, client, clock = _resting_executor(
        tmp_path, intents=[_intent(mode="rest-cancel")], venue_orders=venue_orders, venue_cancel=venue_cancel
    )
    order = _resting_limit_order("O-1", venue_order_id=_TXID)
    _hold_in_cache(client, order)
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)
    ex.on_order_event(_event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID)))
    assert [str(cid) for cid in client.canceled] == ["O-1"] and metrics.orders == ["accepted"]
    order.apply(_event(OrderPendingCancel, client_order_id="O-1"))
    re_read = _event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID), reconciliation=True)
    order.apply(re_read)
    return ex, client, clock, metrics, re_read


def test_a_flagged_acceptance_while_the_cancel_is_out_is_recorded_and_moves_nothing(tmp_path):
    """The library's read of Kraken's open list, not a venue event: one more event on the row with the flag and
    the txid, and no state write, no second `accepted` count, no second cancel from `rest-cancel`, the phase and
    its deadline standing."""
    ex, client, clock, metrics, re_read = _rest_cancel_re_read_while_its_cancel_is_out(tmp_path)
    deadline = ex._active.phase_deadline

    ex.on_order_event(re_read)

    assert [str(cid) for cid in client.canceled] == ["O-1"] and metrics.orders == ["accepted"]
    row = _record(tmp_path)["submitted"][0]
    assert row["state"] == "accepted"
    assert row["events"][-1] == {
        "type": "OrderAccepted",
        "at": clock.now.isoformat(),
        "reconciliation": True,
        "venue_order_id": _TXID,
    }
    assert (ex._active.phase, ex._active.phase_deadline) == ("cancelling", deadline)


def test_a_flagged_acceptance_with_no_cancel_out_takes_the_acceptance_arm(tmp_path):
    """The negative: the same flagged event on an order nobody asked to cancel is its acceptance, as today."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)])
    metrics = RecordingMetrics()
    set_executor_hooks(metrics=metrics)

    ex.on_order_event(_event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID), reconciliation=True))

    row = _record(tmp_path)["submitted"][0]
    assert (row["state"], metrics.orders, ex._active.venue_order_id) == ("accepted", ["accepted"], _TXID)
    assert row["events"][-1] == {"type": "OrderAccepted", "at": clock.now.isoformat(), "venue_order_id": _TXID}


def test_the_ack_deadline_after_a_flagged_acceptance_sends_the_pass_to_the_order_which_it_re_cancels(tmp_path):
    """After the re-read acceptance the order reads ACCEPTED and out of flight, so no timeout event follows: the
    `cancelling` deadline's strand is what arms the pass, and the pass reads the open copy as an unanswered cancel."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex, client, clock, metrics, re_read = _rest_cancel_re_read_while_its_cancel_is_out(
        tmp_path, venue_orders=venue, venue_cancel=cancel
    )
    ex.on_order_event(re_read)
    for _ in range(7):  # 35 s, past `_ACK_WAIT`
        clock.now += timedelta(seconds=5)
        ex.on_timer(clock.now)
    assert (_intent_outcome(tmp_path), ex._active, cancel.calls) == ("ambiguous", None, [])

    clock.now += timedelta(seconds=5)
    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(clock.now)

    assert cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")] and [str(cid) for cid in client.canceled] == ["O-1"]
    assert _record(tmp_path)["submitted"][0]["state"] == "canceled"
    assert [r.getMessage() for r in records if r.getMessage().startswith("re-cancelled")] == [
        f"re-cancelled O-1 (Kraken {_TXID}) -- it rested at Kraken (ACCEPTED) after a cancel this engine could not get "
        "answered; its row reads canceled"
    ]
```
- [ ] **Step 4: The gate, then stage.** `uv run pre-commit run -a` until clean; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/retain-unresolved add cli/engine/executor.py tests/test_engine_executor_ladder_cancels.py tests/test_engine_executor_reread.py
```
- [ ] **Step 5: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests --direct cli/engine/executor.py tests/test_engine_executor_ladder_cancels.py tests/test_engine_executor_reread.py 2>.tmp/implementer/consumers3.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task3-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 6: Commit.** The message, written to `.tmp/implementer/task3-msg.txt`: a subject `feat(engine): a flagged acceptance while the cancel is out moves nothing, and the ack deadline's strand of a cancelling intent arms the re-read pass`; a body saying the two arms, and that their proof is the next commit; then the Step 5 command with its file list from `.tmp/implementer/task3-tests.txt`, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
- [ ] **Step 7: The arms, on the committed tree** (*Probes*). First, its own call, the lines each control and each mutation changes:
```bash
n() { sed "$2" "$1" | diff "$1" - | grep -c '^<'; }
n cli/engine/executor.py 's/^                    self._arm_reread_after_mint()$/                    pass/'
n cli/engine/executor.py 's/^                if active.phase == "cancelling":$/                if False:/'
n cli/engine/executor.py 's/^                if active.phase == "cancelling":$/                if active.phase == "ioc":/'
n cli/engine/executor.py 's/^                if active.phase == "cancelling":$/                if True:/'
n cli/engine/executor.py 's/^                payload\["reconciliation"\] = True$/                pass/'
n cli/engine/executor.py 's/^            if active.cancel_requested and getattr(event, "reconciliation", False):$/            if False:/'
n cli/engine/executor.py 's/^            if active.cancel_requested and getattr(event, "reconciliation", False):$/            if True:/'
n cli/engine/executor.py 's/^            if active.cancel_requested and getattr(event, "reconciliation", False):$/            if getattr(event, "reconciliation", False):/'
n cli/engine/executor.py 's/^        if not self._sockets_down:$/        if False:/'
n cli/engine/executor.py 's/^            self._arm_reread_after_mint()  # the detached site: .*$/            pass/'
```
Expected: 10 lines, each `1`. Then the 6 arms, each its own call:
Arm `3-strand-arms`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^                    self._arm_reread_after_mint()$/                    pass/' --mutation 's/^                if active.phase == "cancelling":$/                if False:/' -- uv run pytest tests/test_engine_executor_ladder_cancels.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_cancel_the_venue_never_answers_ends_ambiguous_and_frees_the_engine
```
Arm `3-ioc-does-not-arm`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^                if active.phase == "cancelling":$/                if active.phase == "ioc":/' --mutation 's/^                if active.phase == "cancelling":$/                if True:/' -- uv run pytest tests/test_engine_executor_ladder_cancels.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_an_ioc_the_venue_never_answers_ends_ambiguous_rather_than_parking_the_plan
```
Arm `3-evidence`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^                payload\["reconciliation"\] = True$/                pass/' --mutation 's/^            if active.cancel_requested and getattr(event, "reconciliation", False):$/            if False:/' -- uv run pytest tests/test_engine_executor_reread.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_flagged_acceptance_while_the_cancel_is_out_is_recorded_and_moves_nothing
```
Arm `3-no-cancel-out`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            if active.cancel_requested and getattr(event, "reconciliation", False):$/            if True:/' --mutation 's/^            if active.cancel_requested and getattr(event, "reconciliation", False):$/            if getattr(event, "reconciliation", False):/' -- uv run pytest tests/test_engine_executor_reread.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_flagged_acceptance_with_no_cancel_out_takes_the_acceptance_arm
```
Arm `3-strand-to-pass`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^                    self._arm_reread_after_mint()$/                    pass/' --mutation 's/^                if active.phase == "cancelling":$/                if False:/' -- uv run pytest tests/test_engine_executor_reread.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_the_ack_deadline_after_a_flagged_acceptance_sends_the_pass_to_the_order_which_it_re_cancels
```
Arm `3-detached-after-the-strand`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^        if not self._sockets_down:$/        if False:/' --mutation 's/^            self._arm_reread_after_mint()  # the detached site: .*$/            pass/' -- uv run pytest tests/test_engine_executor_reread.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_mint_landing_detached_after_the_ack_deadline_stranded_the_intent_arms_the_pass_which_re_cancels_the_order
```
Expected of each: `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 8: Commit the verdicts**, subject `test(engine): Task 3's 6 arms proven by infra/scripts/mutate-probe.sh`, by *Probes*.
### Task 4: The startup pass cancels a Cache-open order only when Kraken lists it open (spec D4)
**Files:** `cli/engine/executor.py`, `tests/engine_executor_builders.py`, `tests/test_engine_executor_cache_restore.py`, `tests/test_engine_executor_external.py`, `tests/test_engine_executor_one_door.py`, `tests/test_engine_executor_reread.py`, `tests/test_engine_executor_restart.py`.
`_read_venue_orders` takes the Cache's resting orders: when no ledgered row needs the venue read and something rests, it reads Kraken's orders once for the classification alone, kept in `_startup_listing` and never handed to the row sweeps; a failure there is a WARNING and refuses no plan, the classification then cancelling what the Cache holds open, as before. A copy Kraken does not list open is named at WARNING, joins `_stale_copies` and is sent no cancel. A ledgered reducer Kraken lists open is kept only when no cancel of it went unanswered. The stub executor's default venue reader, `_ListsOpenWhatTheCacheHolds`, lists what the stub Cache holds open and answers the first read made of it, failing the case on a later one; `_after_the_start` swaps the reports for the later reads.
- [ ] **Step 1: `cli/engine/executor.py`** — 8 replacements, in this order.
Replace in `cli/engine/executor.py`:
```python
        self._stale_copies: set[str] = set()
        # The realized PnL the Cache held per instrument at construction, what a restored position
```
with:
```python
        self._stale_copies: set[str] = set()
        # The venue's orders by txid as the startup pass's one read returned them, for the classification of the
        # Cache's open orders; None while no read has returned, when no copy is called stale (`_read_venue_orders`).
        self._startup_listing: dict | None = None
        # The realized PnL the Cache held per instrument at construction, what a restored position
```
Replace in `cli/engine/executor.py`:
```python
        self._reset_fills_read([*rows.values(), *finished.values()])
        venue_orders = self._read_venue_orders(rows, finished)
        self._settle_positions_from_venue("the startup pass")
```
with:
```python
        self._reset_fills_read([*rows.values(), *finished.values()])
        venue_orders = self._read_venue_orders(rows, finished, resting=resting, now=now)
        self._settle_positions_from_venue("the startup pass")
```
Replace in `cli/engine/executor.py`:
```python
            own = self._cache_enabled and str(getattr(order, "strategy_id", "")) == str(self._strategy_id)
            report = None if not venue_orders or venue_order_id is None else venue_orders.get(venue_order_id)
            if client_order_id in self._restored and report is not None and report.order_status in _ADOPTED_TERMINAL_STATES:
                # The venue's report alone decides: a row a mint closed can stand for an order still resting.
                logger.warning(
                    "restored order %s is %s at the venue -- its stale open copy stays in the Cache and no cancel is sent",
                    client_order_id,
                    _ADOPTED_TERMINAL_STATES[report.order_status],
                )
```
with:
```python
            own = self._cache_enabled and str(getattr(order, "strategy_id", "")) == str(self._strategy_id)
            listing = self._startup_listing
            report = None if listing is None or venue_order_id is None else listing.get(venue_order_id)
            listed_open = report is not None and report.order_status not in _ADOPTED_TERMINAL_STATES
            if listing is not None and venue_order_id is not None and not listed_open:
                # The venue's read alone decides: a row a mint closed can stand for an order still resting, and a
                # cancel of an order Kraken has closed is refused -- the refusal unapplied on an EXTERNAL copy, which
                # then reads in flight for the life of the process, and paged twice on a copy under this engine's id.
                self._stale_copies.add(client_order_id)
                logger.warning(
                    "%s order %s is %s at the venue -- its stale open copy stays in the Cache and no cancel is sent",
                    "restored" if client_order_id in self._restored else "adopted",
                    client_order_id,
                    "not listed" if report is None else _ADOPTED_TERMINAL_STATES[report.order_status],
                )
```
Replace in `cli/engine/executor.py`:
```python
            payload = attached[1].get("order") if attached is not None else None
            if isinstance(payload, dict) and payload.get("reduce_only") is True and not cancel_all:
                logger.warning("adopted resting order %s is a ledgered reducer -- left resting and re-attached", client_order_id)
```
with:
```python
            payload = attached[1].get("order") if attached is not None else None
            # A reducer rests on its row's word; a cancel this engine sent it that nobody answered is its later word.
            owed = listed_open and _cancel_unanswered(order)
            if isinstance(payload, dict) and payload.get("reduce_only") is True and not cancel_all and not owed:
                logger.warning("adopted resting order %s is a ledgered reducer -- left resting and re-attached", client_order_id)
```
Replace in `cli/engine/executor.py`:
```python
                if cancel_all
                else "the ledger does not carry it as a resting reducer"
```
with:
```python
                if cancel_all
                else "a cancel this engine sent it went unanswered"
                if owed
                else "the ledger does not carry it as a resting reducer"
```
Replace in `cli/engine/executor.py`:
```python
            row["state"] = "ambiguous"

    def _read_venue_orders(self, rows: dict, finished: dict) -> dict | None:
        """The venue's own orders by txid, for the rows the Cache cannot answer for: `{}` when no row
        needs them, which is every startup with nothing ledgered to compare, and so no order read; the
        holdings read the pass makes next (`_settle_positions_from_venue`) builds a client of its own at
        every startup.

        A read that fails leaves those rows unread and returns None, and that is a refusal, not a
```
with:
```python
            row["state"] = "ambiguous"

    def _read_venue_orders(self, rows: dict, finished: dict, *, resting=(), now: datetime | None = None) -> dict | None:
        """The venue's own orders by txid, for the rows the Cache cannot answer for: `{}` when no row
        needs them, which is every startup with nothing ledgered to compare; the
        holdings read the pass makes next (`_settle_positions_from_venue`) builds a client of its own at
        every startup. The one read is made all the same, from the pass's own `now`, when the Cache holds an
        open order (`resting`): what it returns is kept in `_startup_listing` for the classification alone,
        the rows' answer staying `{}`, and a failure there refuses no plan -- the listing stays None at
        WARNING and the classification cancels what it does not keep, as it does with no read.

        A read that fails leaves those rows unread and returns None, and that is a refusal, not a
```
Replace in `cli/engine/executor.py`:
```python
        if not needed:
            return {}
```
with:
```python
        if not needed:
            if resting:
                try:
                    reports = (self._venue_orders or read_venue_orders)(now - _VENUE_READ_MARGIN)
                    self._startup_listing = {str(report.venue_order_id): report for report in reports}
                except Exception:
                    logger.warning(
                        "the venue's orders could not be read for the startup classification -- no ledgered row needed "
                        "the read, and every open order the Cache holds is classified without it",
                        exc_info=True,
                    )
            return {}
```
Replace in `cli/engine/executor.py`:
```python
            reports = (self._venue_orders or read_venue_orders)(min(needed) - _VENUE_READ_MARGIN)
            return {str(report.venue_order_id): report for report in reports}
        except Exception:
```
with:
```python
            reports = (self._venue_orders or read_venue_orders)(min(needed) - _VENUE_READ_MARGIN)
            self._startup_listing = {str(report.venue_order_id): report for report in reports}
            return self._startup_listing
        except Exception:
```
- [ ] **Step 2: `tests/engine_executor_builders.py`** — 2 replacements, in this order.
Replace in `tests/engine_executor_builders.py`:
```python
        clock=clock if clock is not None else (lambda: NOW),
        venue_orders=venue_orders,
        venue_cancel=venue_cancel,
```
with:
```python
        clock=clock if clock is not None else (lambda: NOW),
        # Kraken listing open what the Cache holds open unless a case hands in its own reader: the startup
        # pass reads the venue's orders whenever the Cache holds an open one, and a case with no row for the
        # read then classifies its orders as a start that adopted them from Kraken's open list does.
        venue_orders=venue_orders if venue_orders is not None else _ListsOpenWhatTheCacheHolds(client),
        venue_cancel=venue_cancel,
```
Replace in `tests/engine_executor_builders.py`:
```python
    )


def _all_trading() -> dict[str, str]:
```
with:
```python
    )


class _ListsOpenWhatTheCacheHolds:
    """The `venue_orders` reader of a start whose Cache took its open orders from Kraken's open list: each
    order the stub Cache holds open under a txid is reported with its own status and figures, and nothing else. It
    answers the first read made of it, whoever makes it, and fails the case on a later one."""

    def __init__(self, client):
        self._client = client
        self._asked = False

    def __call__(self, since):
        if self._asked:
            pytest.fail("a later venue read reached the builders' default -- pass venue_orders")
        self._asked = True
        cache = getattr(self._client, "cache", None)
        return [
            _report(
                str(order.venue_order_id),
                order.status,
                filled_qty=str(order.filled_qty),
                quantity=str(order.quantity),
            )
            for order in getattr(cache, "_open_orders", [])
            if getattr(order, "venue_order_id", None) is not None
        ]


def _after_the_start(venue, *reports):
    """The venue's answers from here on, the startup pass's own read dropped from `calls`: at the start Kraken
    listed open what the Cache held open, and what a case reads is a later read's answer."""
    venue.reports[:] = list(reports)
    venue.calls.clear()


def _all_trading() -> dict[str, str]:
```
- [ ] **Step 3: `tests/test_engine_executor_cache_restore.py`** — 3 replacements, in this order.
Replace in `tests/test_engine_executor_cache_restore.py`:
```python
    the venue says 0.0006. With the cache enabled the venue is read and its figure repairs the row;
    without it the Cache's copy answers as before and no venue read is made."""
    earlier = NOW - timedelta(hours=4)
```
with:
```python
    the venue says 0.0006. With the cache enabled the venue is read and its figure repairs the row;
    without it the Cache's copy answers as before and the one read is the classification's, from the
    pass's own `now`, for the open order the Cache holds."""
    earlier = NOW - timedelta(hours=4)
```
Replace in `tests/test_engine_executor_cache_restore.py`:
```python
    assert (row["filled_qty"], [e.get("type") or e.get("event") for e in row["events"]]) == (filled_qty, events)
    assert venue.calls == ([_boundary(earlier) - timedelta(hours=1)] if enabled else [])
    assert client.canceled == []  # a ledgered reducer, kept on both settings
```
with:
```python
    assert (row["filled_qty"], [e.get("type") or e.get("event") for e in row["events"]]) == (filled_qty, events)
    assert venue.calls == [(_boundary(earlier) if enabled else NOW) - timedelta(hours=1)]
    assert client.canceled == []  # a ledgered reducer, kept on both settings
```
Replace in `tests/test_engine_executor_cache_restore.py`:
```python
    marks = [e["what"] for e in row["events"] if e.get("type") == "ambiguous"]
    assert (row["state"], row["filled_qty"], marks, venue.calls) == ("ambiguous", 0.0, [_NO_TXID], [])
    line = f"ledgered order O-reducer matches no venue order -- {_NO_TXID}; its row is marked ambiguous"
```
with:
```python
    marks = [e["what"] for e in row["events"] if e.get("type") == "ambiguous"]
    # The one read is the classification's: no row carries a txid to ask the venue over.
    assert (row["state"], row["filled_qty"], marks, venue.calls) == ("ambiguous", 0.0, [_NO_TXID], [NOW - timedelta(hours=1)])
    line = f"ledgered order O-reducer matches no venue order -- {_NO_TXID}; its row is marked ambiguous"
```
- [ ] **Step 4: `tests/test_engine_executor_external.py`** — one replacement.
Replace in `tests/test_engine_executor_external.py`:
```python
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    venue = _VenueOrders(_report("OOUTSD-AAAAA-BBBBBB", OrderStatus.ACCEPTED))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)
```
with:
```python
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    venue = _VenueOrders(_report("OOUTSD-AAAAA-BBBBBB", OrderStatus.ACCEPTED), _report(_TXID, OrderStatus.ACCEPTED))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)
```
- [ ] **Step 5: `tests/test_engine_executor_one_door.py`** — one replacement.
Replace in `tests/test_engine_executor_one_door.py`:
```python
    since = _boundary(NOW if txid == "none" else earlier) - timedelta(hours=1)
    assert venue.calls == {"re-read": [since, since], "reconnect": [since, since], "ledger-fails": []}.get(pass_, [since])

    if outcome == "marked" and pass_ == "re-read":
```
with:
```python
    since = _boundary(NOW if txid == "none" else earlier) - timedelta(hours=1)
    # With the ledger unread no row asks for the read: the one made is the classification's, from the pass's own `now`.
    unledgered = [NOW - timedelta(hours=1)]
    assert venue.calls == {"re-read": [since, since], "reconnect": [since, since], "ledger-fails": unledgered}.get(pass_, [since])

    if outcome == "marked" and pass_ == "re-read":
```
- [ ] **Step 6: `tests/test_engine_executor_reread.py`** — 7 replacements, in this order.
Replace in `tests/test_engine_executor_reread.py`:
```python
    _accepted,
    _adopted_executor,
    _boundary,
    _canceled,
```
with:
```python
    _accepted,
    _adopted_executor,
    _after_the_start,
    _boundary,
    _canceled,
```
Replace in `tests/test_engine_executor_reread.py`:
```python
    ex.on_timer(NOW)
    assert [str(cid) for cid in client.canceled] == [_TXID] and _intent_outcome(tmp_path, 0, earlier) == "revoked"
    assert venue.calls == []  # the Cache answered the startup pass, so the venue was not read
    _deliver_external_event(ex, client, _event(OrderCanceled, client_order_id=_TXID, reconciliation=True))
    assert _record(tmp_path, earlier)["submitted"][0]["state"] == "ambiguous"
```
with:
```python
    ex.on_timer(NOW)
    assert [str(cid) for cid in client.canceled] == [_TXID] and _intent_outcome(tmp_path, 0, earlier) == "revoked"
    assert venue.calls == [NOW - timedelta(hours=1)]  # the classification's read alone: the Cache answered for the row
    venue.calls.clear()
    _deliver_external_event(ex, client, _event(OrderCanceled, client_order_id=_TXID, reconciliation=True))
    assert _record(tmp_path, earlier)["submitted"][0]["state"] == "ambiguous"
```
Replace in `tests/test_engine_executor_reread.py`:
```python
    ex.on_timer(NOW + timedelta(seconds=5))

    assert venue.calls == [] and client.canceled == []


def test_each_socket_reported_down_arms_the_pass_on_its_own_return_and_the_connect_itself_arms_nothing(tmp_path):
```
with:
```python
    ex.on_timer(NOW + timedelta(seconds=5))

    assert venue.calls == [NOW - timedelta(hours=1)] and client.canceled == []  # the startup's one read, and no other


def test_each_socket_reported_down_arms_the_pass_on_its_own_return_and_the_connect_itself_arms_nothing(tmp_path):
```
Replace in `tests/test_engine_executor_reread.py`:
```python
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.CANCELED))
    clock = _Clock()
    ex = _executor(tmp_path, client=client, clock=clock, venue_orders=venue, venue_cancel=_VenueCancel())
    ex.on_timer(clock.now)
    _drop_plan(tmp_path, _plan_dict())
    clock.now += timedelta(seconds=5)
```
with:
```python
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    clock = _Clock()
    ex = _executor(tmp_path, client=client, clock=clock, venue_orders=venue, venue_cancel=_VenueCancel())
    ex.on_timer(clock.now)
    _after_the_start(venue, _report(_TXID, OrderStatus.CANCELED))
    _drop_plan(tmp_path, _plan_dict())
    clock.now += timedelta(seconds=5)
```
Replace in `tests/test_engine_executor_reread.py`:
```python
    orders = [_resting_limit_order(minted, venue_order_id=minted), _resting_limit_order(pending, venue_order_id=pending)]
    client = StubClient(StubCache(open_orders=orders))
    venue = _VenueOrders(_report(minted, OrderStatus.ACCEPTED))
    ex = _executor(
        tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, venue_cancel=_VenueCancel()
    )
    ex.on_timer(NOW)
    assert [str(cid) for cid in client.canceled] == [minted, pending]
    for order in orders:  # the handle's own `OrderPendingCancel`, which the library applies on the cancel
```
with:
```python
    orders = [_resting_limit_order(minted, venue_order_id=minted), _resting_limit_order(pending, venue_order_id=pending)]
    client = StubClient(StubCache(open_orders=orders))
    venue = _VenueOrders(_report(minted, OrderStatus.ACCEPTED), _report(pending, OrderStatus.ACCEPTED))
    ex = _executor(
        tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, venue_cancel=_VenueCancel()
    )
    ex.on_timer(NOW)
    _after_the_start(venue, _report(minted, OrderStatus.ACCEPTED))
    assert [str(cid) for cid in client.canceled] == [minted, pending]
    for order in orders:  # the handle's own `OrderPendingCancel`, which the library applies on the cancel
```
Replace in `tests/test_engine_executor_reread.py`:
```python
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.CANCELED))
    cancel = _VenueCancel()
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, venue_cancel=cancel)
    ex.on_timer(NOW)
    assert [str(cid) for cid in client.canceled] == [_TXID] and _intent_outcome(tmp_path, 0, earlier) == "revoked"
    metrics = RecordingMetrics()
```
with:
```python
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, venue_cancel=cancel)
    ex.on_timer(NOW)
    _after_the_start(venue, _report(_TXID, OrderStatus.CANCELED))
    assert [str(cid) for cid in client.canceled] == [_TXID] and _intent_outcome(tmp_path, 0, earlier) == "revoked"
    metrics = RecordingMetrics()
```
Replace in `tests/test_engine_executor_reread.py`:
```python
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.CANCELED))
    ex = _executor(
        tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, venue_cancel=_VenueCancel()
    )
    ex.on_timer(NOW)
    ex.on_socket_state(_socket(SocketState.DISCONNECTED))

    _deliver_external_event(ex, client, _event(OrderCanceled, client_order_id=_TXID, reconciliation=True))
```
with:
```python
    _submitted_row(tmp_path, "O-opener", reduce_only=False, when=earlier, venue_order_id=_TXID)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    ex = _executor(
        tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue, venue_cancel=_VenueCancel()
    )
    ex.on_timer(NOW)
    _after_the_start(venue, _report(_TXID, OrderStatus.CANCELED))
    ex.on_socket_state(_socket(SocketState.DISCONNECTED))

    _deliver_external_event(ex, client, _event(OrderCanceled, client_order_id=_TXID, reconciliation=True))
```
- [ ] **Step 7: `tests/test_engine_executor_restart.py`** — 8 replacements, in this order.
Replace in `tests/test_engine_executor_restart.py`:
```python
from datetime import timedelta

import pytest
from nautilus_trader.model import OrderStatus, Quantity, VenueOrderId
from test_engine_executor import (
    NOW,
```
with:
```python
from datetime import timedelta

import pytest
from nautilus_trader.model import OrderCancelRejected, OrderPendingCancel, OrderStatus, Quantity, VenueOrderId
from test_engine_executor import (
    NOW,
```
Replace in `tests/test_engine_executor_restart.py`:
```python
    _deliver_fill,
    _drop_plan,
    _executor,
    _executor_errors,
```
with:
```python
    _deliver_fill,
    _drop_plan,
    _event,
    _executor,
    _executor_errors,
```
Replace in `tests/test_engine_executor_restart.py`:
```python
    _resting_executor,
    _submitted_row,
    _venue_reader,
)
```
with:
```python
    _resting_executor,
    _submitted_row,
    _unaccepted_order,
    _venue_reader,
)
```
Replace in `tests/test_engine_executor_restart.py`:
```python
def test_the_venue_is_read_once_from_the_earliest_row_that_needs_it_and_only_when_one_does(tmp_path):
    """No row needing it -- nothing ledgered, a row the Cache answers, a finished row with no fill --
    means no read and no second client. Rows that need it are answered by ONE read."""
    early, late = NOW - timedelta(hours=8), NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-cached", reduce_only=True, when=late, venue_order_id="OCACHE-D0000-000001")
```
with:
```python
def test_the_venue_is_read_once_from_the_earliest_row_that_needs_it_and_only_when_one_does(tmp_path):
    """No row needing it -- nothing ledgered, a row the Cache answers, a finished row with no fill --
    means no read for a row: the one read is then the classification's, from the pass's own `now`, for
    the open order the Cache holds. Rows that need it are answered by ONE read, which is the
    classification's too."""
    early, late = NOW - timedelta(hours=8), NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-cached", reduce_only=True, when=late, venue_order_id="OCACHE-D0000-000001")
```
Replace in `tests/test_engine_executor_restart.py`:
```python
    update_submitted_row(tmp_path / "journal", _boundary(early), "O-unfilled", state="canceled")
    cache = StubCache(open_orders=[_open_order("OCACHE-D0000-000001", venue_order_id="OCACHE-D0000-000001")])
    idle = _VenueOrders()
    _executor(tmp_path, client=StubClient(cache), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=idle).on_timer(NOW)
    assert idle.calls == []

    _submitted_row(tmp_path, "O-closed", reduce_only=True, when=late, index=2, venue_order_id=_TXID)
```
with:
```python
    update_submitted_row(tmp_path / "journal", _boundary(early), "O-unfilled", state="canceled")
    cache = StubCache(open_orders=[_open_order("OCACHE-D0000-000001", venue_order_id="OCACHE-D0000-000001")])
    idle = _VenueOrders(_report("OCACHE-D0000-000001", OrderStatus.ACCEPTED))
    _executor(tmp_path, client=StubClient(cache), gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=idle).on_timer(NOW)
    assert idle.calls == [NOW - timedelta(hours=1)]

    _submitted_row(tmp_path, "O-closed", reduce_only=True, when=late, index=2, venue_order_id=_TXID)
```
Replace in `tests/test_engine_executor_restart.py`:
```python
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-conflict", event=fill, add_filled_qty=0.0004)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    venue = _VenueOrders()

    for _ in range(2):
```
with:
```python
    update_submitted_row(tmp_path / "journal", _boundary(earlier), "O-conflict", event=fill, add_filled_qty=0.0004)
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))

    for _ in range(2):
```
Replace in `tests/test_engine_executor_restart.py`:
```python
    ]
    assert [str(cid) for cid in client.canceled] == [_TXID, _TXID]  # canceled as unledgered, by each process
    assert venue.calls == []


@pytest.mark.parametrize("finished", [False, True])
```
with:
```python
    ]
    assert [str(cid) for cid in client.canceled] == [_TXID, _TXID]  # canceled as unledgered, by each process
    assert venue.calls == [NOW - timedelta(hours=1)] * 2  # each process's classification read; none for the row


@pytest.mark.parametrize("finished", [False, True])
```
Replace in `tests/test_engine_executor_restart.py`:
```python
    )
    assert not _kill_file(tmp_path).exists()
```
with:
```python
    )
    assert not _kill_file(tmp_path).exists()


# --- the classification reads Kraken's own list ----------------------------------------------------


@pytest.mark.parametrize(
    "reports, stale, said",
    [
        ([], True, "not listed"),  # Kraken lists nothing under the txid: closed before the read's hour, or never open
        ([(OrderStatus.CANCELED,)], True, "canceled"),
        ([(OrderStatus.FILLED,)], True, "filled"),
        ([(OrderStatus.ACCEPTED,)], False, None),  # the order rests: cancelled as an order with no row
    ],
)
def test_the_startup_pass_cancels_a_cache_open_order_only_when_kraken_lists_it_open(tmp_path, reports, stale, said):
    """A cancel of an order Kraken has closed is refused, and on an `EXTERNAL` copy the refusal is never applied:
    the copy then reads in flight for the life of the process. So an open copy Kraken does not list open is
    named, remembered and sent nothing; one it lists open is cancelled as before. No row needs the read: it is
    the classification's own, from the pass's `now`."""
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    venue = _VenueOrders(*[_report(_TXID, *status) for status in reports])
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW)

    assert venue.calls == [NOW - timedelta(hours=1)]
    assert [str(cid) for cid in client.canceled] == ([] if stale else [_TXID])
    assert ex._stale_copies == ({_TXID} if stale else set())
    assert [r.getMessage() for r in records if "stale open copy" in r.getMessage()] == (
        [f"adopted order {_TXID} is {said} at the venue -- its stale open copy stays in the Cache and no cancel is sent"]
        if stale
        else []
    )
    assert ex._reconciliation_refusal is None


def test_the_builders_default_venue_reader_answers_one_read_and_fails_a_later_one(tmp_path):
    """A case that hands `_executor` no `venue_orders` has the first read of the default answered from the stub Cache,
    whoever makes it, and a second one fails the case."""
    reader = _executor(tmp_path, client=StubClient())._venue_orders
    assert reader(NOW) == []
    with pytest.raises(pytest.fail.Exception, match="pass venue_orders"):
        reader(NOW)


def test_an_open_copy_with_no_kraken_id_is_cancelled_whatever_the_listing_holds(tmp_path):
    """An open copy that carries no Kraken id -- a submission nobody acknowledged, its cancel out -- is cancelled by
    its client order id whatever the listing holds, and is never called stale."""
    order = _unaccepted_order("O-unacked")
    order.apply(_event(OrderPendingCancel, client_order_id="O-unacked"))
    assert order.venue_order_id is None and order.is_open
    client = StubClient(StubCache(open_orders=[order]))
    venue = _VenueOrders()
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW)

    assert venue.calls == [NOW - timedelta(hours=1)]  # the listing was read, and holds no order
    assert [str(cid) for cid in client.canceled] == ["O-unacked"] and ex._stale_copies == set()
    assert [r.getMessage() for r in records if "stale open copy" in r.getMessage()] == []


def test_a_classification_read_that_fails_refuses_no_plan_and_cancels_what_the_cache_holds_open(tmp_path):
    """The read no row needed is the classification's alone: failing, it costs the stale-copy reading and nothing
    else -- one WARNING, every open order cancelled as with no read, and no plan refused."""
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    venue = _VenueOrders(raises=RuntimeError("timed out"))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW)

    assert [str(cid) for cid in client.canceled] == [_TXID] and ex._stale_copies == set()
    assert ex._reconciliation_refusal is None
    assert [(r.levelno, r.getMessage()) for r in records if "could not be read" in r.getMessage()] == [
        (
            logging.WARNING,
            "the venue's orders could not be read for the startup classification -- no ledgered row needed the read, "
            "and every open order the Cache holds is classified without it",
        )
    ]


def test_a_read_a_row_needed_that_fails_leaves_the_classification_cancelling_and_still_refuses_every_plan(tmp_path):
    """The other failed read: a row needed it, so the refusal stands as before, and with no listing no copy is
    called stale -- the open order with no row is cancelled."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-closed", reduce_only=True, when=earlier, venue_order_id="OCLOSE-D0000-000001")
    client = StubClient(StubCache(open_orders=[_resting_limit_order(_TXID, venue_order_id=_TXID)]))
    venue = _VenueOrders(raises=RuntimeError("timed out"))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)

    ex.on_timer(NOW)

    assert [str(cid) for cid in client.canceled] == [_TXID] and ex._stale_copies == set()
    assert ex._reconciliation_refusal is not None


@pytest.mark.parametrize("unanswered, kept", [(False, True), (True, False)])
def test_a_ledgered_reducer_whose_cancel_went_unanswered_is_cancelled_where_one_nobody_cancelled_is_kept(
    tmp_path, unanswered, kept
):
    """A reducer rests on its row's word that it should. A cancel this engine sent it that nobody answered --
    the open copy's history ending on the flagged rejection -- is the engine's later word that it should not, so
    the pass cancels it while Kraken lists it open, whatever its row's `reduce_only`."""
    earlier = NOW - timedelta(hours=4)
    _submitted_row(tmp_path, "O-reducer", reduce_only=True, when=earlier, venue_order_id=_TXID)
    order = _resting_limit_order(_TXID, venue_order_id=_TXID)
    if unanswered:
        order.apply(_event(OrderPendingCancel, client_order_id=_TXID))
        order.apply(_event(OrderCancelRejected, client_order_id=_TXID, reason="INFLIGHT_TIMEOUT", reconciliation=True))
    client = StubClient(StubCache(open_orders=[order]))
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    ex = _executor(tmp_path, client=client, gate=_gate(tmp_path, GateLevel.REDUCE_ONLY), venue_orders=venue)

    with _executor_errors(level=logging.WARNING) as records:
        ex.on_timer(NOW)

    assert [str(cid) for cid in client.canceled] == ([] if kept else [_TXID])
    assert [r.getMessage() for r in records if _TXID in r.getMessage()] == [
        f"adopted resting order {_TXID} is a ledgered reducer -- left resting and re-attached"
        if kept
        else f"canceling adopted resting order {_TXID} -- a cancel this engine sent it went unanswered"
    ]
```
- [ ] **Step 8: The gate, then stage.** `uv run pre-commit run -a` until clean; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/retain-unresolved add cli/engine/executor.py tests/engine_executor_builders.py tests/test_engine_executor_cache_restore.py tests/test_engine_executor_external.py tests/test_engine_executor_one_door.py tests/test_engine_executor_reread.py tests/test_engine_executor_restart.py
```
- [ ] **Step 9: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests --direct cli/engine/executor.py tests/engine_executor_builders.py tests/test_engine_executor_cache_restore.py tests/test_engine_executor_external.py tests/test_engine_executor_one_door.py tests/test_engine_executor_reread.py tests/test_engine_executor_restart.py 2>.tmp/implementer/consumers4.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task4-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 10: Commit.** The message, written to `.tmp/implementer/task4-msg.txt`: a subject `feat(engine): the startup pass cancels a Cache-open order only when Kraken lists it open, and never keeps one whose cancel is owed`; a body saying the classification read, the stale copy's line and the owed cancel's override, and that their proof is the next commit; then the Step 9 command with its file list from `.tmp/implementer/task4-tests.txt`, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
- [ ] **Step 11: The arms, on the committed tree** (*Probes*). First, its own call, the lines each control and each mutation changes:
```bash
n() { sed "$2" "$1" | diff "$1" - | grep -c '^<'; }
n cli/engine/executor.py 's/^                self._stale_copies.add(client_order_id)$/                pass/'
n cli/engine/executor.py 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if False:/'
n cli/engine/executor.py 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if listing is not None and venue_order_id is not None:/'
n cli/engine/executor.py 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if True:/'
n cli/engine/executor.py 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if listing is not None and not listed_open:/'
n cli/engine/executor.py 's/could not be read for the startup classification/was not read for the startup classification/'
n cli/engine/executor.py 's/^            if resting:$/            if False:/'
n cli/engine/executor.py 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if venue_order_id is not None and not listed_open:/'
n cli/engine/executor.py 's/^            owed = listed_open and _cancel_unanswered(order)$/            owed = True/'
n cli/engine/executor.py 's/^            owed = listed_open and _cancel_unanswered(order)$/            owed = False/'
n cli/engine/executor.py 's/(now - _VENUE_READ_MARGIN)$/(now - 2 * _VENUE_READ_MARGIN)/'
n cli/engine/executor.py 's/^            reports = (self._venue_orders or read_venue_orders)(min(needed) - _VENUE_READ_MARGIN)$/            reports = []/'
n tests/engine_executor_builders.py 's/^        if self._asked:$/        if False:/'
n tests/engine_executor_builders.py 's/^        self._asked = True$/        self._asked = False/'
```
Expected: 14 lines, each `1`. Then the 19 arms, each its own call:
Arm `4-stale`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^                self._stale_copies.add(client_order_id)$/                pass/' --mutation 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if False:/' -- uv run pytest tests/test_engine_executor_restart.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_the_startup_pass_cancels_a_cache_open_order_only_when_kraken_lists_it_open
```
Arm `4-listed-open`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if False:/' --mutation 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if listing is not None and venue_order_id is not None:/' -- uv run pytest tests/test_engine_executor_restart.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_the_startup_pass_cancels_a_cache_open_order_only_when_kraken_lists_it_open
```
Arm `4-no-kraken-id`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if True:/' --mutation 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if listing is not None and not listed_open:/' -- uv run pytest tests/test_engine_executor_restart.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_an_open_copy_with_no_kraken_id_is_cancelled_whatever_the_listing_holds
```
Arm `4-classification-read-fails`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/could not be read for the startup classification/was not read for the startup classification/' --mutation 's/^            if resting:$/            if False:/' -- uv run pytest tests/test_engine_executor_restart.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_classification_read_that_fails_refuses_no_plan_and_cancels_what_the_cache_holds_open
```
Arm `4-no-listing-no-stale`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if True:/' --mutation 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if venue_order_id is not None and not listed_open:/' -- uv run pytest tests/test_engine_executor_restart.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_read_a_row_needed_that_fails_leaves_the_classification_cancelling_and_still_refuses_every_plan
```
Arm `4-owed`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            owed = listed_open and _cancel_unanswered(order)$/            owed = True/' --mutation 's/^            owed = listed_open and _cancel_unanswered(order)$/            owed = False/' -- uv run pytest tests/test_engine_executor_restart.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_ledgered_reducer_whose_cancel_went_unanswered_is_cancelled_where_one_nobody_cancelled_is_kept
```
Arm `4-read-once`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if listing is not None and venue_order_id is not None:/' --mutation 's/^            if resting:$/            if False:/' -- uv run pytest tests/test_engine_executor_restart.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_the_venue_is_read_once_from_the_earliest_row_that_needs_it_and_only_when_one_does
```
Arm `4-two-txids`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if listing is not None and venue_order_id is not None:/' --mutation 's/^            if resting:$/            if False:/' -- uv run pytest tests/test_engine_executor_restart.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_row_whose_events_record_two_txids_vouches_for_neither_order
```
Arm `4-cache-off-read`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if listing is not None and venue_order_id is not None:/' --mutation 's/^            if resting:$/            if False:/' -- uv run pytest tests/test_engine_executor_cache_restore.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_the_startup_pass_asks_the_venue_over_a_restored_orders_cache_copy_and_the_report_wins
```
Arm `4-no-txid-read`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/(now - _VENUE_READ_MARGIN)$/(now - 2 * _VENUE_READ_MARGIN)/' --mutation 's/^            if resting:$/            if False:/' -- uv run pytest tests/test_engine_executor_cache_restore.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_restored_row_with_no_txid_anywhere_is_marked_ambiguous_at_warning
```
Arm `4-ledger-unread`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if listing is not None and venue_order_id is not None:/' --mutation 's/^            if resting:$/            if False:/' -- uv run pytest tests/test_engine_executor_one_door.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_restored_row_is_read_by_its_read_id_and_the_venues_report_alone_decides_it
```
Arm `4-adopted-recancel-read`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if listing is not None and venue_order_id is not None:/' --mutation 's/^            if resting:$/            if False:/' -- uv run pytest tests/test_engine_executor_reread.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_reconnect_after_a_minted_cancel_of_an_adopted_opener_re_cancels_it_and_leaves_the_intent_the_sweep_wrote
```
Arm `4-kept-reducer-read`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if listing is not None and venue_order_id is not None:/' --mutation 's/^            if resting:$/            if False:/' -- uv run pytest tests/test_engine_executor_reread.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_reconnect_reads_the_venue_for_no_row_the_engine_did_not_mint_terminal
```
Arm `4-in-flight-wait`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if True:/' --mutation 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if listing is not None and venue_order_id is not None:/' -- uv run pytest tests/test_engine_executor_reread.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_the_pass_waits_for_a_tick_with_nothing_of_this_process_in_flight
```
Arm `4-startup-cancel-wait`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if True:/' --mutation 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if listing is not None and venue_order_id is not None:/' -- uv run pytest tests/test_engine_executor_reread.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_the_reread_pass_waits_while_a_startup_cancel_of_an_adopted_order_is_still_unanswered
```
Arm `4-sockets-up-mint`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if True:/' --mutation 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if listing is not None and venue_order_id is not None:/' -- uv run pytest tests/test_engine_executor_reread.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_minted_cancel_of_an_adopted_opener_with_the_sockets_up_is_settled_from_the_venue_on_the_next_tick
```
Arm `4-socket-held-mint`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if True:/' --mutation 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if listing is not None and venue_order_id is not None:/' -- uv run pytest tests/test_engine_executor_reread.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_mint_while_a_socket_is_held_down_arms_nothing_and_the_sockets_return_does
```
Arm `4-outside-the-cache`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            reports = (self._venue_orders or read_venue_orders)(min(needed) - _VENUE_READ_MARGIN)$/            reports = []/' --mutation 's/^            if listing is not None and venue_order_id is not None and not listed_open:$/            if listing is not None and venue_order_id is not None:/' -- uv run pytest tests/test_engine_executor_external.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_cancelled_row_beside_an_order_resting_outside_the_cache_leaves_its_intent_pending
```
Arm `4-default-reader-once`:
```bash
infra/scripts/mutate-probe.sh --file tests/engine_executor_builders.py --control 's/^        if self._asked:$/        if False:/' --mutation 's/^        self._asked = True$/        self._asked = False/' -- uv run pytest tests/test_engine_executor_restart.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_the_builders_default_venue_reader_answers_one_read_and_fails_a_later_one
```
Expected of each: `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 12: Commit the verdicts**, subject `test(engine): Task 4's 19 arms proven by infra/scripts/mutate-probe.sh`, by *Probes*.
### Task 5: An order unacknowledged past the ack wait is cancelled by its client order id (spec D5)
**Files:** `cli/engine/executor.py`, `tests/test_engine_executor_events.py`, `tests/test_engine_executor_ladder.py`, `tests/test_engine_executor_ladder_cancels.py`, `tests/test_engine_executor_watchdog.py`.
In `_poll`'s `resting` branch, ahead of the level check: an intent with no venue order id, nothing filled and `placed_at` older than `_ACK_WAIT` is revoked with `no_venue_acknowledgement` at WARNING, the cancel going out by the client order id. No field is added: `placed_at` is stamped by `_enter(…, "resting")` at each submission, so a replacement order is aged from its own. The existing cases whose orders rested unacknowledged past `_ACK_WAIT` are re-pinned in the same commit, an acceptance added or the supersession moved inside the wait, and the unfilled `rest-cancel` case of `test_the_time_box_elapsing_while_a_rest_cancel_reprice_waits_ends_it_rest_cancel_ok_or_partial_with_no_cancel` goes, unreachable now, its docstring saying why.
- [ ] **Step 1: `cli/engine/executor.py`** — one replacement.
Replace in `cli/engine/executor.py`:
```python
            return

        # The kill file, a disarm, the restart hold latching, and the venue leaving online all reach
```
with:
```python
            return

        if (
            active.venue_order_id is None
            and active.order_filled == 0.0
            and active.placed_at is not None
            and now - active.placed_at > _ACK_WAIT
        ):
            # No acceptance and no fill since the submission: under `RETAIN_UNRESOLVED` the library keeps such an
            # order SUBMITTED and in flight for good and publishes nothing a strategy receives, and `orders_open`
            # -- the trip's sweep, the startup classification -- never lists it. The cancel by client order id is
            # the one that reaches it; its answer, or the `cancelling` deadline, ends the intent.
            logger.warning(
                "order %s has no venue acknowledgement %ds after its submission -- cancelling it by its client order id",
                active.client_order_id,
                int((now - active.placed_at).total_seconds()),
            )
            self._revoke(active, ("no_venue_acknowledgement",))
            return
        # The kill file, a disarm, the restart hold latching, and the venue leaving online all reach
```
- [ ] **Step 2: `tests/test_engine_executor_events.py`** — one replacement.
Replace in `tests/test_engine_executor_events.py`:
```python
    ex, client, clock = _resting_executor(tmp_path, bid=30.0, ask=30.05)
    _advance_with_quotes(ex, client, clock, minutes=16, bid=30.0, ask=30.05)
    ex.on_order_event(_canceled("O-1"))
    assert client.last_order_id == "O-2"  # O-1 is superseded by the fallback IOC

    ex.on_order_event(_event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID)))
```
with:
```python
    ex, client, clock = _resting_executor(tmp_path, bid=30.0, ask=30.05)
    _advance_with_quotes(ex, client, clock, minutes=0.25, bid=30.0, ask=30.05)  # ticks since O-1 was priced, inside `_ACK_WAIT`
    ex.on_order_event(_canceled("O-1"))  # the venue's own cancel, ahead of the acceptance: repriced at once
    assert client.last_order_id == "O-2"  # O-1 is superseded by its replacement

    ex.on_order_event(_event(OrderAccepted, client_order_id="O-1", venue_order_id=VenueOrderId(_TXID)))
```
- [ ] **Step 3: `tests/test_engine_executor_ladder.py`** — 4 replacements, in this order.
Replace in `tests/test_engine_executor_ladder.py`:
```python
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=10)])
    _advance_with_quotes(ex, client, clock, minutes=9.75)
```
with:
```python
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=10)])
    ex.on_order_event(_accepted(client.last_order_id))
    _advance_with_quotes(ex, client, clock, minutes=9.75)
```
Replace in `tests/test_engine_executor_ladder.py`:
```python
    assert intent["outcome"] == "unfilled" and intent["reasons"] == ["reprice budget exhausted"]


@pytest.mark.parametrize("filled_before, outcome", [(0.0, "rest_cancel_ok"), (0.2, "partial")])
def test_the_time_box_elapsing_while_a_rest_cancel_reprice_waits_ends_it_rest_cancel_ok_or_partial_with_no_cancel(
```
with:
```python
    assert intent["outcome"] == "unfilled" and intent["reasons"] == ["reprice budget exhausted"]


@pytest.mark.parametrize("filled_before, outcome", [(0.2, "partial")])
def test_the_time_box_elapsing_while_a_rest_cancel_reprice_waits_ends_it_rest_cancel_ok_or_partial_with_no_cancel(
```
Replace in `tests/test_engine_executor_ladder.py`:
```python
    """A mode built never to fill takes no IOC when its box elapses inside the wait; a fill that
    landed ahead of the acceptance makes the end `partial`, since the name alone says nothing filled."""
    ex, client, clock = _resting_executor(tmp_path, bid=30.0, ask=30.05, intents=[_intent(mode="rest-cancel")])
```
with:
```python
    """A mode built never to fill takes no IOC when its box elapses inside the wait; a fill that
    landed ahead of the acceptance makes the end `partial`, since the name alone says nothing filled.
    The unfilled twin is not a case: a `rest-cancel` order is cancelled at its acceptance, and one with
    neither an acceptance nor a fill is revoked `_ACK_WAIT` after its submission, so none rests to the box."""
    ex, client, clock = _resting_executor(tmp_path, bid=30.0, ask=30.05, intents=[_intent(mode="rest-cancel")])
```
Replace in `tests/test_engine_executor_ladder.py`:
```python
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=1)])
    _advance_with_quotes(ex, client, clock, minutes=3)
```
with:
```python
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=1)])
    ex.on_order_event(_accepted(client.last_order_id))
    _advance_with_quotes(ex, client, clock, minutes=3)
```
- [ ] **Step 4: `tests/test_engine_executor_ladder_cancels.py`** — one replacement.
Replace in `tests/test_engine_executor_ladder_cancels.py`:
```python
    assert not [r for r in records if "REJECTED by the venue" in r.getMessage()]
```
with:
```python
    assert not [r for r in records if "REJECTED by the venue" in r.getMessage()]


# --- an order the venue never acknowledged ---------------------------------------------------------


def _unacknowledged_for(ex, clock, seconds):
    """Ticks every 5 s with a live quote on each, so nothing but the order's own age can revoke it."""
    for _ in range(seconds // 5):
        clock.now += timedelta(seconds=5)
        ex.on_quote(_quote())
        ex.on_timer(clock.now)


def test_an_order_with_no_acknowledgement_past_the_ack_wait_is_cancelled_by_its_client_id_and_ends_revoked(tmp_path):
    """Under `RETAIN_UNRESOLVED` a submission nobody answers stays SUBMITTED and in flight for good and no event
    reaches a strategy, so the executor's own clock is the bound: past `_ACK_WAIT` the order is cancelled by its
    client order id at WARNING, and Kraken's acknowledgement of the cancel ends the intent `revoked`."""
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(), _intent(symbol="ETH/EUR", notional_eur=20.0)])
    cid = client.last_order_id
    _unacknowledged_for(ex, clock, 30)
    assert client.canceled == [] and ex._active.phase == "resting"  # 30 s is the bound itself: not past it

    with _executor_errors(level=logging.WARNING) as records:
        _unacknowledged_for(ex, clock, 5)

    assert [str(c) for c in client.canceled] == [cid] and ex._active.phase == "cancelling"
    assert [(r.levelno, r.getMessage()) for r in records] == [
        (
            logging.WARNING,
            f"order {cid} has no venue acknowledgement 35s after its submission -- cancelling it by its client order id",
        )
    ]
    ex.on_order_event(_accepted(cid))
    ex.on_order_event(_canceled(cid))
    entry = _intent_entry(tmp_path, 0)
    assert (entry["outcome"], entry["reasons"]) == ("revoked", ["no_venue_acknowledgement"])
    assert _record(tmp_path)["submitted"][0]["state"] == "canceled" and len(client.submitted) == 1


def test_the_cancel_of_an_unacknowledged_order_that_kraken_refuses_pages_and_ends_ambiguous(tmp_path):
    """`EOrder:Unknown order` is what Kraken says of an order it never took, and nothing says it of one that filled
    and closed first: the unflagged refusal keeps the refused arm, CRITICAL and `ambiguous`."""
    ex, client, clock = _resting_executor(tmp_path)
    cid = client.last_order_id
    _unacknowledged_for(ex, clock, 35)
    assert [str(c) for c in client.canceled] == [cid]

    with _executor_errors() as records:
        ex.on_order_event(_event(OrderCancelRejected, client_order_id=cid, reason="EOrder:Unknown order"))

    assert _intent_outcome(tmp_path) == "ambiguous"
    assert [r.getMessage() for r in records if r.levelno == logging.CRITICAL][0] == (
        f"cancel of {cid} was REJECTED by the venue (EOrder:Unknown order), and no Kraken order id reached this engine "
        "for it, so its record was not read -- its intent ends ambiguous and the plan stops here"
    )


def test_the_cancel_of_an_unacknowledged_order_nobody_answers_is_stranded_by_the_deadline_which_arms_the_pass(tmp_path):
    ex, client, clock = _resting_executor(tmp_path)
    _unacknowledged_for(ex, clock, 35)
    assert ex._reread_tries == 0

    with _executor_errors() as records:
        _unacknowledged_for(ex, clock, 35)

    assert _intent_outcome(tmp_path) == "ambiguous" and len(client.canceled) == 1
    assert [r.getMessage() for r in records if r.levelno == logging.CRITICAL][0].endswith(
        "no venue answer within 30s of the cancelling -- the plan stops here"
    )
    assert ex._reread_tries == executor_module._REREAD_ATTEMPTS


@pytest.mark.parametrize("answer", ["acceptance", "fill"])
def test_an_order_the_venue_acknowledged_or_filled_is_not_revoked_by_its_age(tmp_path, answer):
    """The negatives: an acceptance, or a fill landing ahead of one, is the venue's word that it holds the order."""
    ex, client, clock = _resting_executor(tmp_path)
    cid = client.last_order_id
    if answer == "acceptance":
        ex.on_order_event(_accepted(cid))
    else:
        _deliver_fill(ex, client, cid, 0.0001)

    _unacknowledged_for(ex, clock, 60)

    assert client.canceled == [] and ex._active.phase == "resting"


def test_a_replacement_order_is_aged_from_its_own_submission(tmp_path):
    """A post-only rejection's reprice replaces the order 25 s in, and the replacement's 30 s start there."""
    ex, client, clock = _resting_executor(tmp_path)
    _unacknowledged_for(ex, clock, 25)
    ex.on_order_event(_rejected(client.last_order_id, "POST_ONLY_REJECTED: would cross", due_post_only=True))
    ex.on_quote(_quote())
    assert len(client.submitted) == 2

    _unacknowledged_for(ex, clock, 30)
    assert client.canceled == []
    _unacknowledged_for(ex, clock, 5)
    assert [str(c) for c in client.canceled] == [client.last_order_id]
```
- [ ] **Step 5: `tests/test_engine_executor_watchdog.py`** — one replacement.
Replace in `tests/test_engine_executor_watchdog.py`:
```python
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)])
    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-user-streams"))
```
with:
```python
    ex, client, clock = _resting_executor(tmp_path, intents=[_intent(mode="rest-hold", offset_pct=5.0, hold_minutes=45)])
    ex.on_order_event(_event(OrderAccepted, client_order_id=client.last_order_id, venue_order_id=VenueOrderId(_TXID)))
    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-user-streams"))
```
- [ ] **Step 6: The gate, then stage.** `uv run pre-commit run -a` until clean; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/retain-unresolved add cli/engine/executor.py tests/test_engine_executor_events.py tests/test_engine_executor_ladder.py tests/test_engine_executor_ladder_cancels.py tests/test_engine_executor_watchdog.py
```
- [ ] **Step 7: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests --direct cli/engine/executor.py tests/test_engine_executor_events.py tests/test_engine_executor_ladder.py tests/test_engine_executor_ladder_cancels.py tests/test_engine_executor_watchdog.py 2>.tmp/implementer/consumers5.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task5-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 8: Commit.** The message, written to `.tmp/implementer/task5-msg.txt`: a subject `feat(engine): an order with no venue acknowledgement past the ack wait is cancelled by its client order id`; a body saying the acknowledgement deadline and the cases it re-pins, and that its proof is the next commit; then the Step 7 command with its file list from `.tmp/implementer/task5-tests.txt`, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
- [ ] **Step 9: The arms, on the committed tree** (*Probes*). First, its own call, the lines each control and each mutation changes:
```bash
n() { sed "$2" "$1" | diff "$1" - | grep -c '^<'; }
n cli/engine/executor.py 's/^            and now - active.placed_at > _ACK_WAIT$/            and False/'
n cli/engine/executor.py 's/^            and now - active.placed_at > _ACK_WAIT$/            and now - active.placed_at >= _ACK_WAIT/'
n cli/engine/executor.py 's/^            self._revoke(active, ("no_venue_acknowledgement",))$/            self._revoke(active, ("quote_silence",))/'
n cli/engine/executor.py 's/^            and now - active.placed_at > _ACK_WAIT$/            and now - active.placed_at > 2 * _ACK_WAIT/'
n cli/engine/executor.py 's/^                if active.phase == "cancelling":$/                if False:/'
n cli/engine/executor.py 's/^            active.venue_order_id is None$/            active.venue_order_id is not None/'
n cli/engine/executor.py 's/^            and active.order_filled == 0.0$/            and True/'
n cli/engine/executor.py 's/^            and now - active.placed_at > _ACK_WAIT$/            and now - active.started_at > _ACK_WAIT/'
n cli/engine/executor.py 's/^            active.venue_order_id is None$/            True/'
n cli/engine/executor.py 's/^            and active.order_filled == 0.0$/            and active.order_filled != 0.0/'
n cli/engine/executor.py 's/^            and now - active.placed_at > _ACK_WAIT$/            and now - active.placed_at > 0 * _ACK_WAIT/'
n cli/engine/executor.py 's/^            and now - active.placed_at > _ACK_WAIT$/            and now - active.placed_at > _ACK_WAIT \/ 4/'
```
Expected: 12 lines, each `1`. Then the 11 arms, each its own call:
Arm `5-bound`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            and now - active.placed_at > _ACK_WAIT$/            and False/' --mutation 's/^            and now - active.placed_at > _ACK_WAIT$/            and now - active.placed_at >= _ACK_WAIT/' -- uv run pytest tests/test_engine_executor_ladder_cancels.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_an_order_with_no_acknowledgement_past_the_ack_wait_is_cancelled_by_its_client_id_and_ends_revoked
```
Arm `5-reason`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            and now - active.placed_at > _ACK_WAIT$/            and False/' --mutation 's/^            self._revoke(active, ("no_venue_acknowledgement",))$/            self._revoke(active, ("quote_silence",))/' -- uv run pytest tests/test_engine_executor_ladder_cancels.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_an_order_with_no_acknowledgement_past_the_ack_wait_is_cancelled_by_its_client_id_and_ends_revoked
```
Arm `5-refused`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            and now - active.placed_at > _ACK_WAIT$/            and False/' --mutation 's/^            and now - active.placed_at > _ACK_WAIT$/            and now - active.placed_at > 2 * _ACK_WAIT/' -- uv run pytest tests/test_engine_executor_ladder_cancels.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_the_cancel_of_an_unacknowledged_order_that_kraken_refuses_pages_and_ends_ambiguous
```
Arm `5-silence`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            and now - active.placed_at > _ACK_WAIT$/            and False/' --mutation 's/^                if active.phase == "cancelling":$/                if False:/' -- uv run pytest tests/test_engine_executor_ladder_cancels.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_the_cancel_of_an_unacknowledged_order_nobody_answers_is_stranded_by_the_deadline_which_arms_the_pass
```
Arm `5-answered`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            active.venue_order_id is None$/            active.venue_order_id is not None/' --mutation 's/^            and active.order_filled == 0.0$/            and True/' -- uv run pytest tests/test_engine_executor_ladder_cancels.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_an_order_the_venue_acknowledged_or_filled_is_not_revoked_by_its_age
```
Arm `5-replacement`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            and now - active.placed_at > _ACK_WAIT$/            and False/' --mutation 's/^            and now - active.placed_at > _ACK_WAIT$/            and now - active.started_at > _ACK_WAIT/' -- uv run pytest tests/test_engine_executor_ladder_cancels.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_replacement_order_is_aged_from_its_own_submission
```
Arm `5-hold-never-crosses`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            active.venue_order_id is None$/            active.venue_order_id is not None/' --mutation 's/^            active.venue_order_id is None$/            True/' -- uv run pytest tests/test_engine_executor_ladder.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_rest_hold_order_never_crosses_the_spread_when_its_hold_elapses
```
Arm `5-hold-reprice-waits`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            active.venue_order_id is None$/            active.venue_order_id is not None/' --mutation 's/^            active.venue_order_id is None$/            True/' -- uv run pytest tests/test_engine_executor_ladder.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_the_hold_elapsing_while_a_rest_hold_reprice_waits_ends_it_expired_with_no_cancel
```
Arm `5-blip`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            active.venue_order_id is None$/            active.venue_order_id is not None/' --mutation 's/^            active.venue_order_id is None$/            True/' -- uv run pytest tests/test_engine_executor_watchdog.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_three_second_blip_revokes_nothing_and_a_partial_cut_past_the_grace_revokes_the_resting_intent_on_its_ack
```
Arm `5-rest-cancel-box`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            and active.order_filled == 0.0$/            and active.order_filled != 0.0/' --mutation 's/^            and active.order_filled == 0.0$/            and True/' -- uv run pytest tests/test_engine_executor_ladder.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_the_time_box_elapsing_while_a_rest_cancel_reprice_waits_ends_it_rest_cancel_ok_or_partial_with_no_cancel
```
Arm `5-late-acceptance`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            and now - active.placed_at > _ACK_WAIT$/            and now - active.placed_at > 0 * _ACK_WAIT/' --mutation 's/^            and now - active.placed_at > _ACK_WAIT$/            and now - active.placed_at > _ACK_WAIT \/ 4/' -- uv run pytest tests/test_engine_executor_events.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_superseded_orders_late_acceptance_records_its_venue_order_id_too
```
Expected of each: `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 10: Commit the verdicts**, subject `test(engine): Task 5's 11 arms proven by infra/scripts/mutate-probe.sh`, by *Probes*.
### Task 6: Nothing waits on an order the library has stopped asking about (spec D6)
**Files:** `cli/engine/executor.py`, `tests/test_engine_executor_ladder_cancels.py`, `tests/test_engine_executor_reread.py`, `tests/test_engine_node.py`.
`_INFLIGHT_SETTLED`, 60 s, outlasts the library's ladder at the stated knobs, which `tests/test_engine_node.py` computes and holds below it. `_waited_on()` returns the Cache's in-flight orders whose last event is younger than the bound; an older one is named once at WARNING and disregarded, and one whose stamp cannot be read, or reads zero, counts as in flight. `_nothing_in_flight` and `_settle_refused_cancel` read it.
- [ ] **Step 1: `cli/engine/executor.py`** — 6 replacements, in this order.
Replace in `cli/engine/executor.py`:
```python
_ACK_WAIT = timedelta(seconds=30)
_MAX_REPRICES = 5
```
with:
```python
_ACK_WAIT = timedelta(seconds=30)
# How long after its last event an order reading in flight still holds the bare client's signed requests off. The
# library's in-flight check asks the venue about such an order `inflight_check_retries` times and then stops for good
# -- under `RETAIN_UNRESOLVED` leaving it in flight, across every restart -- so past its whole ladder nothing of the
# execution client's can race a bare read for the key's nonce. `tests/test_engine_node.py` holds this above the ladder
# `_exec_engine_config` states.
_INFLIGHT_SETTLED = timedelta(seconds=60)
_MAX_REPRICES = 5
```
Replace in `cli/engine/executor.py`:
```python
        self._rows_the_pass_repaired: set[str] = set()
        self._reconciliation_positions_logged: set[str] = set()
```
with:
```python
        self._rows_the_pass_repaired: set[str] = set()
        self._inflight_disregarded: set[str] = set()  # the orders `_waited_on` has named, each once per process
        self._reconciliation_positions_logged: set[str] = set()
```
Replace in `cli/engine/executor.py`:
```python
        """No intent of this process live, and no order of it in flight in the Cache's own terms --
        `orders_inflight`, the set the library's in-flight check queries -- so the pass's signed
        requests race nothing of the execution client's: `_active` None alone leaves the startup
```
with:
```python
        """No intent of this process live, and no order of it in flight in the Cache's own terms --
        `orders_inflight`, the set the library's in-flight check queries, less the ones it has stopped
        asking about (`_waited_on`) -- so the pass's signed
        requests race nothing of the execution client's: `_active` None alone leaves the startup
```
Replace in `cli/engine/executor.py`:
```python
        try:
            return self._active is None and not list(self._cache.orders_inflight(venue=_VENUE))
        except Exception:
```
with:
```python
        try:
            return self._active is None and not self._waited_on()
        except Exception:
```
Replace in `cli/engine/executor.py`:
```python
            return False

    def _reread_pass(self, now: datetime) -> None:
```
with:
```python
            return False

    def _waited_on(self) -> list:
        """The Cache's in-flight orders whose last event is younger than `_INFLIGHT_SETTLED` by `ts_last` against this
        engine's clock: the ones the library may still be asking the venue about. An older one is named once per process
        at WARNING and waited on by nothing -- the boundary's draft, a pickup that reads the venue, the re-read pass and
        the refused-cancel read all gate on this list. An order whose stamp cannot be read, or reads zero, counts as in
        flight. Raises when the Cache cannot be read; each caller has its own answer to that."""
        now = self._now()
        waited = []
        for order in self._cache.orders_inflight(venue=_VENUE):
            try:
                stamp = int(order.ts_last)
                if stamp <= 0:
                    raise ValueError(stamp)
                since = datetime.fromtimestamp(stamp / 1e9, tz=timezone.utc)
            except Exception:
                waited.append(order)
                continue
            if now - since < _INFLIGHT_SETTLED:
                waited.append(order)
                continue
            client_order_id = str(order.client_order_id)
            if client_order_id not in self._inflight_disregarded:
                self._inflight_disregarded.add(client_order_id)
                logger.warning(
                    "order %s has read %s and in flight since %s with no answer -- nothing waits on it",
                    client_order_id,
                    order.status.name,
                    since.isoformat(),
                )
        return waited

    def _reread_pass(self, now: datetime) -> None:
```
Replace in `cli/engine/executor.py`:
```python
        try:
            in_flight = [str(order.client_order_id) for order in self._cache.orders_inflight(venue=_VENUE)]
        except Exception:
```
with:
```python
        try:
            in_flight = [str(order.client_order_id) for order in self._waited_on()]
        except Exception:
```
- [ ] **Step 2: `tests/test_engine_executor_ladder_cancels.py`** — one replacement.
Replace in `tests/test_engine_executor_ladder_cancels.py`:
```python
    assert [str(c) for c in client.canceled] == [client.last_order_id]
```
with:
```python
    assert [str(c) for c in client.canceled] == [client.last_order_id]


# --- an order the library has stopped asking about --------------------------------------------------


def _left_in_flight_since(when):
    """A real order the Cache reads in flight since `when`: PENDING_CANCEL, its last event stamped then."""
    order = _resting_limit_order("O-left-by-the-last-process", venue_order_id="OLEFT-AAAAA-BBBBBB")
    stamp = int(when.timestamp()) * 1_000_000_000
    order.apply(_event(OrderPendingCancel, client_order_id="O-left-by-the-last-process", ts_event=stamp, ts_init=stamp))
    assert order.is_inflight and order.ts_last == stamp
    return order


@pytest.mark.parametrize("age, read", [(timedelta(seconds=59), False), (timedelta(seconds=60), True)])
def test_a_refused_cancel_reads_krakens_record_past_an_order_the_library_has_stopped_asking_about(tmp_path, age, read):
    """The in-flight gate exists so the bare client's signed read does not race the library's query; past the
    library's whole ladder it sends none, so an order in flight for 60 s holds nothing off and is named once.
    One second younger, it holds the read as before."""
    ex, client, clock, venue, cid = _refused_after_a_short_fill(tmp_path)
    venue.reports = [_closed_short(cid)]
    client.cache._open_orders.append(_left_in_flight_since(clock.now - age))

    with _executor_errors(logging.WARNING) as records:
        _refuse(ex, cid)

    assert (venue.calls != []) is read
    assert [r.getMessage() for r in records if "nothing waits on it" in r.getMessage()] == (
        [
            f"order O-left-by-the-last-process has read PENDING_CANCEL and in flight since {(clock.now - age).isoformat()} "
            "with no answer -- nothing waits on it"
        ]
        if read
        else []
    )
```
- [ ] **Step 3: `tests/test_engine_executor_reread.py`** — one replacement.
Replace in `tests/test_engine_executor_reread.py`:
```python
    assert _record(tmp_path)["submitted"][0]["state"] == "canceled"
    assert [r.getMessage() for r in records if r.getMessage().startswith("re-cancelled")] == [
        f"re-cancelled O-1 (Kraken {_TXID}) -- it rested at Kraken (ACCEPTED) after a cancel this engine could not get "
        "answered; its row reads canceled"
    ]
```
with:
```python
    assert _record(tmp_path)["submitted"][0]["state"] == "canceled"
    assert [r.getMessage() for r in records if r.getMessage().startswith("re-cancelled")] == [
        f"re-cancelled O-1 (Kraken {_TXID}) -- it rested at Kraken (ACCEPTED) after a cancel this engine could not get "
        "answered; its row reads canceled"
    ]


def _stuck_in_flight(client, *, stamped_at=None):
    """A real order held PENDING_CANCEL in the Cache, its last event stamped `stamped_at`, or unstamped."""
    order = _resting_limit_order("O-stuck", venue_order_id="OSTUCK-AAAAA-BBBBBB")
    stamp = 0 if stamped_at is None else int(stamped_at.timestamp()) * 1_000_000_000
    order.apply(_event(OrderPendingCancel, client_order_id="O-stuck", ts_event=stamp, ts_init=stamp))
    assert order.is_inflight and order.ts_last == stamp
    _hold_in_cache(client, order)


def test_the_pass_stops_waiting_on_an_order_the_library_has_stopped_asking_about_and_names_it_once(tmp_path):
    """A cancel by client id nobody answered, or a submission the library retained, reads in flight for good. The
    pass waits on it for `_INFLIGHT_SETTLED` from its last event -- the library's whole ladder and more -- and then
    runs, the order named at WARNING once however many ticks follow."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    cancel = _VenueCancel()
    ex, client, clock = _minted_after_a_cut(tmp_path, venue_orders=venue, venue_cancel=cancel)
    since = clock.now
    _stuck_in_flight(client, stamped_at=since)
    _reconnect(ex)

    with _executor_errors(level=logging.WARNING) as records:
        for _ in range(11):  # 55 s: the library may still be asking
            clock.now += timedelta(seconds=5)
            ex.on_timer(clock.now)
        assert venue.calls == [] and cancel.calls == []
        for _ in range(3):  # 60 s and on
            clock.now += timedelta(seconds=5)
            ex.on_timer(clock.now)
        _reconnect(ex)  # a second arm reads the in-flight orders again, past the same order
        clock.now += timedelta(seconds=5)
        ex.on_timer(clock.now)
        assert ex._reread_tries == 0

    assert len(venue.calls) == 1 and cancel.calls == [(_TXID, "BTC/EUR.KRAKEN")]
    assert [r.getMessage() for r in records if "nothing waits on it" in r.getMessage()] == [
        f"order O-stuck has read PENDING_CANCEL and in flight since {since.isoformat()} with no answer -- nothing waits on it"
    ]


def test_an_in_flight_order_whose_stamp_cannot_be_read_holds_the_pass_however_long_it_has_stood(tmp_path):
    """The negative: with no stamp to age it by, the order counts as in flight and the pass waits, as before."""
    venue = _VenueOrders(_report(_TXID, OrderStatus.ACCEPTED))
    ex, client, clock = _minted_after_a_cut(tmp_path, venue_orders=venue, venue_cancel=_VenueCancel())
    _stuck_in_flight(client)
    _reconnect(ex)

    with _executor_errors(level=logging.WARNING) as records:
        for _ in range(24):  # two minutes
            clock.now += timedelta(seconds=5)
            ex.on_timer(clock.now)

    assert venue.calls == [] and ex._reread_tries == executor_module._REREAD_ATTEMPTS
    assert [r.getMessage() for r in records if "nothing waits on it" in r.getMessage()] == []
```
- [ ] **Step 4: `tests/test_engine_node.py`** — 2 replacements, in this order.
Replace in `tests/test_engine_node.py`:
```python
from cli.engine import ShadowStrategy, most_recent_boundary, next_boundary, node, startup_action
from cli.engine.cycle import run_cycle
```
with:
```python
from cli.engine import ShadowStrategy, most_recent_boundary, next_boundary, node, startup_action
from cli.engine import executor as executor_module
from cli.engine.cycle import run_cycle
```
Replace in `tests/test_engine_node.py`:
```python
    assert config.stdout_level == LogLevel.INFO
```
with:
```python
    assert config.stdout_level == LogLevel.INFO


def test_the_executors_in_flight_bound_outlasts_the_librarys_whole_in_flight_ladder():
    """`_INFLIGHT_SETTLED` is how long after its last event the executor still waits on an order reading in flight;
    it has to cover every query the library sends for one, `inflight_check_retries` of them and the first, each a
    threshold and an interval apart, or a bare-client read could race one for the key's nonce."""
    config = node._exec_engine_config()
    ladder_ms = (config.inflight_check_retries + 1) * (config.inflight_check_threshold_ms + config.inflight_check_interval_ms)
    assert ladder_ms == 42_000
    assert executor_module._INFLIGHT_SETTLED > timedelta(milliseconds=ladder_ms)
```
- [ ] **Step 5: The gate, then stage.** `uv run pre-commit run -a` until clean; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/retain-unresolved add cli/engine/executor.py tests/test_engine_executor_ladder_cancels.py tests/test_engine_executor_reread.py tests/test_engine_node.py
```
- [ ] **Step 6: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests --direct cli/engine/executor.py tests/test_engine_executor_ladder_cancels.py tests/test_engine_executor_reread.py tests/test_engine_node.py 2>.tmp/implementer/consumers6.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task6-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 7: Commit.** The message, written to `.tmp/implementer/task6-msg.txt`: a subject `feat(engine): nothing waits on an in-flight order older than the library's whole in-flight ladder`; a body saying the bound, the helper and its two readers, and that their proof is the next commit; then the Step 6 command with its file list from `.tmp/implementer/task6-tests.txt`, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
- [ ] **Step 8: The arms, on the committed tree** (*Probes*). First, its own call, the lines each control and each mutation changes:
```bash
n() { sed "$2" "$1" | diff "$1" - | grep -c '^<'; }
n cli/engine/executor.py 's/^            if now - since < _INFLIGHT_SETTLED:$/            if True:/'
n cli/engine/executor.py 's/^            if now - since < _INFLIGHT_SETTLED:$/            if now - since <= _INFLIGHT_SETTLED:/'
n cli/engine/executor.py 's/^            if client_order_id not in self._inflight_disregarded:$/            if True:/'
n cli/engine/executor.py 's/^                if stamp <= 0:$/                if stamp < 0:/'
n cli/engine/executor.py 's/^                if stamp <= 0:$/                if False:/'
n cli/engine/executor.py 's/^_INFLIGHT_SETTLED = timedelta(seconds=60)$/_INFLIGHT_SETTLED = timedelta(seconds=30)/'
n cli/engine/executor.py 's/^_INFLIGHT_SETTLED = timedelta(seconds=60)$/_INFLIGHT_SETTLED = timedelta(seconds=42)/'
n cli/engine/node.py s/inflight_check_retries=5,/inflight_check_retries=0,/
n cli/engine/node.py s/inflight_check_threshold_ms=5000,/inflight_check_threshold_ms=5001,/
```
Expected: 9 lines, each `1`. Then the 5 arms, each its own call:
Arm `6-bound`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            if now - since < _INFLIGHT_SETTLED:$/            if True:/' --mutation 's/^            if now - since < _INFLIGHT_SETTLED:$/            if now - since <= _INFLIGHT_SETTLED:/' -- uv run pytest tests/test_engine_executor_ladder_cancels.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_refused_cancel_reads_krakens_record_past_an_order_the_library_has_stopped_asking_about
```
Arm `6-named-once`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            if now - since < _INFLIGHT_SETTLED:$/            if True:/' --mutation 's/^            if client_order_id not in self._inflight_disregarded:$/            if True:/' -- uv run pytest tests/test_engine_executor_reread.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_the_pass_stops_waiting_on_an_order_the_library_has_stopped_asking_about_and_names_it_once
```
Arm `6-unreadable-stamp`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^                if stamp <= 0:$/                if stamp < 0:/' --mutation 's/^                if stamp <= 0:$/                if False:/' -- uv run pytest tests/test_engine_executor_reread.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_an_in_flight_order_whose_stamp_cannot_be_read_holds_the_pass_however_long_it_has_stood
```
Arm `6-ladder-bound`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^_INFLIGHT_SETTLED = timedelta(seconds=60)$/_INFLIGHT_SETTLED = timedelta(seconds=30)/' --mutation 's/^_INFLIGHT_SETTLED = timedelta(seconds=60)$/_INFLIGHT_SETTLED = timedelta(seconds=42)/' -- uv run pytest tests/test_engine_node.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_the_executors_in_flight_bound_outlasts_the_librarys_whole_in_flight_ladder
```
Arm `6-ladder-figure`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/node.py --control s/inflight_check_retries=5,/inflight_check_retries=0,/ --mutation s/inflight_check_threshold_ms=5000,/inflight_check_threshold_ms=5001,/ -- uv run pytest tests/test_engine_node.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_the_executors_in_flight_bound_outlasts_the_librarys_whole_in_flight_ladder
```
Expected of each: `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 9: Commit the verdicts**, subject `test(engine): Task 6's 5 arms proven by infra/scripts/mutate-probe.sh`, by *Probes*.
### Task 7: The sweep leaves a stale copy alone, and the watchdog's fixture is the retained one (spec D7, D10)
**Files:** `cli/engine/executor.py`, `tests/test_engine_executor_watchdog.py`.
`_cancel_resting` skips an id in `_stale_copies`. `_frozen_executor` builds the retained fixture: the freeze's cancel out, then the library's flagged `OrderCancelRejected`, the order open again. The freeze's lift needs no change, waiting on a completed pass (Task 2) and on nothing in flight (Task 6).
- [ ] **Step 1: `cli/engine/executor.py`** — one replacement.
Replace in `cli/engine/executor.py`:
```python
            client_order_id = str(getattr(order, "client_order_id", ""))
            if client_order_id in requested:
                continue
            try:
```
with:
```python
            client_order_id = str(getattr(order, "client_order_id", ""))
            if client_order_id in requested or client_order_id in self._stale_copies:
                continue  # a copy Kraken has reported closed cannot rest, and its cancel is refused
            try:
```
- [ ] **Step 2: `tests/test_engine_executor_watchdog.py`** — 5 replacements, in this order.
Replace in `tests/test_engine_executor_watchdog.py`:
```python
from datetime import datetime, timedelta, timezone

from nautilus_trader.common import SocketState
from nautilus_trader.model import OrderAccepted, OrderCanceled, OrderStatus, VenueOrderId
from test_engine_executor import (
    NOW,
```
with:
```python
from datetime import datetime, timedelta, timezone

from nautilus_trader.common import SocketState
from nautilus_trader.model import (
    ClientOrderId,
    OrderAccepted,
    OrderCanceled,
    OrderCancelRejected,
    OrderPendingCancel,
    OrderStatus,
    VenueOrderId,
)
from test_engine_executor import (
    NOW,
```
Replace in `tests/test_engine_executor_watchdog.py`:
```python
# --- the stale-socket watchdog: the grace, the freeze, the lift ----------------------------------------


def _frozen_executor(tmp_path, *, venue_orders=None, venue_cancel=None, venue_holdings=None):
    """The cut carried to the mint: a rest-hold order accepted under `_TXID` and held in the Cache, both
    endpoints reported down, ticks with quotes past the grace so the freeze's cancel is the one, then
    the terminal the engine mints for itself, which gives the re-read pass a row to read. The minted
    order moves to the Cache's closed list, as the real Cache lists a canceled order where the stub's
    lists are static, so a later sweep finds nothing open."""
    ex, client, clock = _resting_executor(
        tmp_path,
```
with:
```python
# --- the stale-socket watchdog: the grace, the freeze, the lift ----------------------------------------


def _frozen_executor(tmp_path, *, venue_orders=None, venue_cancel=None, venue_holdings=None):
    """The cut carried to the timeout: a rest-hold order accepted under `_TXID` and held in the Cache, both
    endpoints reported down, ticks with quotes past the grace so the freeze's cancel is the one, then
    the engine's own flagged rejection of that cancel, which gives the re-read pass a row to read. The
    order stays in the Cache's open list, ACCEPTED again and out of flight."""
    ex, client, clock = _resting_executor(
        tmp_path,
```
Replace in `tests/test_engine_executor_watchdog.py`:
```python
    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-user-streams"))
    _advance_with_quotes(ex, client, clock, minutes=1)
    minted = _event(OrderCanceled, client_order_id="O-1", reconciliation=True)
    order.apply(minted)
    client.cache._open_orders.remove(order)
    client.cache._closed_orders.append(order)
    ex.on_order_event(minted)
    assert _record(tmp_path)["submitted"][0]["state"] == "ambiguous"  # the mint landed: the pass has a row to read
    return ex, client, clock


def test_a_three_second_blip_revokes_nothing_and_a_partial_cut_past_the_grace_revokes_the_resting_intent_on_its_ack(tmp_path):
```
with:
```python
    ex.on_socket_state(_socket(SocketState.DISCONNECTED, "kraken-spot-user-streams"))
    _advance_with_quotes(ex, client, clock, minutes=1)
    order.apply(_event(OrderPendingCancel, client_order_id="O-1"))
    undone = _event(OrderCancelRejected, client_order_id="O-1", reason="INFLIGHT_TIMEOUT", reconciliation=True)
    order.apply(undone)
    ex.on_order_event(undone)
    assert (order.status, order.is_inflight) == (OrderStatus.ACCEPTED, False)
    assert _record(tmp_path)["submitted"][0]["state"] == "ambiguous"  # the timeout landed: the pass has a row to read
    return ex, client, clock


def test_a_three_second_blip_revokes_nothing_and_a_partial_cut_past_the_grace_revokes_the_resting_intent_on_its_ack(tmp_path):
```
Replace in `tests/test_engine_executor_watchdog.py`:
```python
    assert _intent_outcome(tmp_path) == "revoked" and "socket_down" in _intent_entry(tmp_path, 0)["reasons"]


def test_a_cut_of_both_endpoints_past_the_grace_sends_the_cancel_and_the_row_ends_ambiguous_on_the_minted_terminal(tmp_path):
    ex, client, clock = _frozen_executor(tmp_path)  # both endpoints down, the freeze's one cancel out, the terminal minted
    assert ex._frozen and [str(cid) for cid in client.canceled] == ["O-1"]
    assert _intent_outcome(tmp_path) == "ambiguous" and ex._plan is None
```
with:
```python
    assert _intent_outcome(tmp_path) == "revoked" and "socket_down" in _intent_entry(tmp_path, 0)["reasons"]


def test_a_cut_of_both_endpoints_past_the_grace_sends_the_cancel_and_the_row_ends_ambiguous_on_the_minted_terminal(tmp_path):
    ex, client, clock = _frozen_executor(tmp_path)  # both endpoints down, the freeze's one cancel out and timed out
    assert ex._frozen and [str(cid) for cid in client.canceled] == ["O-1"]
    assert _intent_outcome(tmp_path) == "ambiguous" and ex._plan is None
```
Replace in `tests/test_engine_executor_watchdog.py`:
```python
    ex.on_timer(clock.now)  # 31 s after the first drop, 11 s after the second
    assert ex._frozen
```
with:
```python
    ex.on_timer(clock.now)  # 31 s after the first drop, 11 s after the second
    assert ex._frozen


def test_the_freeze_lifts_over_an_order_whose_cancel_timed_out_and_a_later_sweep_sends_its_stale_copy_nothing(tmp_path):
    """The cut's own order rests on a cancel nobody answered: the return's pass reads it, Kraken reports it closed,
    the row settles and the freeze lifts, the Cache's copy left open and stale. A sweep after that cancels every
    other open order and sends the stale copy nothing, since Kraken refuses a cancel of an order it has closed."""
    ex, client, clock = _frozen_executor(tmp_path)  # Kraken reports the order CANCELED
    ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-data-streams"))
    ex.on_socket_state(_socket(SocketState.CONNECTED, "kraken-spot-user-streams"))
    ex.on_timer(clock.now)
    assert not ex._frozen and _record(tmp_path)["submitted"][0]["state"] == "canceled"
    assert ex._stale_copies == {"O-1"} and client.cache.order(ClientOrderId("O-1")).is_open
    _hold_in_cache(client, _resting_limit_order("O-other"))

    ex._cancel_resting(None)

    assert [str(cid) for cid in client.canceled] == ["O-1", "O-other"]  # the freeze's one cancel of O-1, and no second
```
- [ ] **Step 3: The gate, then stage.** `uv run pre-commit run -a` until clean; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/retain-unresolved add cli/engine/executor.py tests/test_engine_executor_watchdog.py
```
- [ ] **Step 4: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests --direct cli/engine/executor.py tests/test_engine_executor_watchdog.py 2>.tmp/implementer/consumers7.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task7-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 5: The loopback file whole, once, before the flip.** Its own call:
```bash
ZCRYPTO_RERUN_SLOW=1 uv run pytest tests/test_cache_restart.py -n 6 -m "not retired" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Expected: `25 passed`: the rework changes the startup pass and the tick that `tests/test_cache_restart.py`'s cases drive, 19 of them slow rows of `tests/slow-cases.txt` and so outside Step 4's run.
- [ ] **Step 6: Commit.** The message, written to `.tmp/implementer/task7-msg.txt`: a subject `feat(engine): the kill sweep sends a stale copy no cancel, and the watchdog cases run on the retained fixture`; a body saying the skip and the fixture, and that their proof is the next commit; then the Step 4 command with its file list from `.tmp/implementer/task7-tests.txt`, in a code span, and its result line, and the loopback file's command and result line beside it; then the two trailers the session gives. Commit, its own call.
- [ ] **Step 7: The arms, on the committed tree** (*Probes*). First, its own call, the lines each control and each mutation changes:
```bash
n() { sed "$2" "$1" | diff "$1" - | grep -c '^<'; }
n cli/engine/executor.py 's/^            if client_order_id in requested or client_order_id in self._stale_copies:$/            if True:/'
n cli/engine/executor.py 's/^            if client_order_id in requested or client_order_id in self._stale_copies:$/            if client_order_id in requested:/'
n cli/engine/executor.py 's/^_UNANSWERED = _RECONCILED_TERMINALS | _RECONCILED_REFUSALS$/_UNANSWERED = _RECONCILED_TERMINALS/'
n cli/engine/executor.py '/    def _on_order_event/,/    def _settle_refused_cancel/s/if name in _UNANSWERED and/if name in _RECONCILED_TERMINALS and/'
n cli/engine/executor.py 's/^        return _minted_terminal(order) or _cancel_unanswered(order)$/        return False/'
n cli/engine/executor.py 's/^        return _minted_terminal(order) or _cancel_unanswered(order)$/        return _minted_terminal(order)/'
```
Expected: 6 lines, each `1`. Then the 3 arms, each its own call:
Arm `7-sweep-skips`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^            if client_order_id in requested or client_order_id in self._stale_copies:$/            if True:/' --mutation 's/^            if client_order_id in requested or client_order_id in self._stale_copies:$/            if client_order_id in requested:/' -- uv run pytest tests/test_engine_executor_watchdog.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_the_freeze_lifts_over_an_order_whose_cancel_timed_out_and_a_later_sweep_sends_its_stale_copy_nothing
```
Arm `7-cut-strands`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^_UNANSWERED = _RECONCILED_TERMINALS | _RECONCILED_REFUSALS$/_UNANSWERED = _RECONCILED_TERMINALS/' --mutation '/    def _on_order_event/,/    def _settle_refused_cancel/s/if name in _UNANSWERED and/if name in _RECONCILED_TERMINALS and/' -- uv run pytest tests/test_engine_executor_watchdog.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_cut_of_both_endpoints_past_the_grace_sends_the_cancel_and_the_row_ends_ambiguous_on_the_minted_terminal
```
Arm `7-armed-pass-recancels`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control 's/^        return _minted_terminal(order) or _cancel_unanswered(order)$/        return False/' --mutation 's/^        return _minted_terminal(order) or _cancel_unanswered(order)$/        return _minted_terminal(order)/' -- uv run pytest tests/test_engine_executor_watchdog.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_a_disarmed_return_over_a_row_the_cut_stranded_leaves_the_freeze_standing_with_no_read_until_the_first_armed_pass_re_cancels_it
```
Expected of each: `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 8: Commit the verdicts**, subject `test(engine): Task 7's 3 arms proven by infra/scripts/mutate-probe.sh`, by *Probes*.
### Task 8: The executor's docstrings at the sites the rework changed (spec D15)
**Files:** `cli/engine/executor.py`.
Five docstring passages that state the minted terminal as the one shape of an unanswered cancel are rewritten to hold under either policy. `infra/scripts/prove-inert.py` refuses `cli/engine/executor.py` (`replay_fingerprint` digests the file), so the message does not call the diff prose-only; the commit adds no guard and runs no probe.
- [ ] **Step 1: `cli/engine/executor.py`** — 5 replacements, in this order.
Replace in `cli/engine/executor.py`:
```python
    def _reread_pass(self, now: datetime) -> None:
        """The startup sweep at one more moment -- after the sockets come back, or after a terminal this
        engine minted with no socket held down -- over every open row of the window whose Cache order
        was closed by a terminal this engine minted: the cancel the venue never acknowledged, on the
        plan's own order (drill F2's shape: the REST cancel fails in the cut and the engine mints
        `OrderCanceled` while the order rests at Kraken) or on one the startup pass adopted (drills G's
        and A1's: the venue cancels at the second asked and answers nothing this engine applies, the
        mint landing about 31 s on with the sockets up). The venue's report settles each: a closed
        report as at startup, an open one by a cancel, since the Cache's own order is the guess the
        venue must answer. The rows are read from the ledger and the Cache when the pass runs, not
        collected at the mint: a mint can land before the socket's own deadline reports the cut, F2's
        order, and a mint the ack deadline had already stranded lands detached. No intent is written
        but a restored row's, once the pass's report has answered it (`_settle_restored_intent`): each
        other is terminal at its mint or by the startup sweep, and a plan may be running beside the pass.
        A read that fails spends one try and the tick asks again; past the budget the rows keep their
```
with:
```python
    def _reread_pass(self, now: datetime) -> None:
        """The startup sweep at one more moment -- after the sockets come back, or after a cancel nobody
        answered with no socket held down -- over every open row of the window whose Cache order never
        got its answer (`_never_answered`): the cancel the venue never acknowledged, on the plan's own
        order (drill F2's shape: the REST cancel fails in the cut and the library undoes it with a
        flagged `OrderCancelRejected` while the order rests at Kraken) or on one the startup pass
        adopted (drills G's and A1's: the venue cancels at the second asked and answers nothing this
        engine applies, the timeout landing about 31 s on with the sockets up); under
        `RESOLVE_LOCALLY` the same order is closed by a minted terminal, and is read here the same. The
        venue's report settles each: a closed report as at startup, its stale open copy left in the
        Cache, an open one by a cancel, since the Cache's own order is the guess the venue must answer.
        The rows are read from the ledger and the Cache when the pass runs, not collected at the
        timeout: one can land before the socket's own deadline reports the cut, F2's order, and one the
        ack deadline had already stranded lands detached. No intent is written
        but a restored row's, once the pass's report has answered it (`_settle_restored_intent`): each
        other is terminal at its strand or by the startup sweep, and a plan may be running beside the pass.
        A read that fails spends one try and the tick asks again; past the budget the rows keep their
```
Replace in `cli/engine/executor.py`:
```python
        rejection, a cancel the venue rejected or the client denied, a cancel or IOC it never answered, and a terminal
        this engine minted for itself rather than received): each of those
        means an order may still be live and may still legitimately fill, so `filled` is not an
```
with:
```python
        rejection, a cancel the venue rejected or the client denied, a cancel or IOC it never answered, and a terminal
        or a refusal this engine's library flagged rather than received): each of those
        means an order may still be live and may still legitimately fill, so `filled` is not an
```
Replace in `cli/engine/executor.py`:
```python
    def _venue_terminal_state(self, event) -> str | None:
        """The row state a non-fill event writes: `ambiguous` for a terminal the engine minted, else
        read off the VENUE's own order, and none for a refused cancel, which logs CRITICAL.

        An event the execution engine MINTED for itself writes `ambiguous`, and that is decided
```
with:
```python
    def _venue_terminal_state(self, event) -> str | None:
        """The row state a non-fill event writes: `ambiguous` for a terminal the engine minted or a
        cancel its library timed out, else read off the VENUE's own order, and none for a cancel the
        venue refused, which logs CRITICAL.

        An event the execution engine MINTED for itself writes `ambiguous`, and that is decided
```
Replace in `cli/engine/executor.py`:
```python
        WARNING and pages nothing: on the pinned wheel the venue's answer to a cancel of an order
        reconciled as external is not one this engine applies, so the mint is the expected end of an
        adopt-pass cancel and not a fault. Keyed on the flag and the terminal's name, as the
        own-order path is, and never on the mechanism that set the flag: a synthesis route nothing
```
with:
```python
        WARNING and pages nothing: on the pinned wheel the venue's answer to a cancel of an order
        reconciled as external is not one this engine applies, so the library's flagged event -- its
        `OrderCancelRejected` under `RETAIN_UNRESOLVED`, a minted terminal under `RESOLVE_LOCALLY` -- is
        the expected end of an adopt-pass cancel and not a fault. Keyed on the flag and the terminal's name, as the
        own-order path is, and never on the mechanism that set the flag: a synthesis route nothing
```
Replace in `cli/engine/executor.py`:
```python
        submit, an unclassifiable rejection, a cancel the venue rejected or the client denied, a cancel or IOC it never
        answered, and a terminal this engine minted for itself rather than received. Each has
        already journaled its own intent by the time it gets here, and each leaves the row in one of
```
with:
```python
        submit, an unclassifiable rejection, a cancel the venue rejected or the client denied, a cancel or IOC it never
        answered, and a terminal or a refusal the library flagged rather than received. Each has
        already journaled its own intent by the time it gets here, and each leaves the row in one of
```
- [ ] **Step 2: The gate, then stage.** `uv run pre-commit run -a` until clean; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/retain-unresolved add cli/engine/executor.py
```
- [ ] **Step 3: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests --direct cli/engine/executor.py 2>.tmp/implementer/consumers8.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task8-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 4: Commit.** The message, written to `.tmp/implementer/task8-msg.txt`: a subject `docs(engine): the executor's docstrings say what a timed-out cancel is under either policy`; a body saying which passages changed and that no statement changed; then the Step 3 command with its file list from `.tmp/implementer/task8-tests.txt`, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
### Task 9: A stop beside an unresolved submission is a clean stop (spec D8, owner's)
**Files:** `cli/engine/command.py`, `tests/test_engine_command.py`.
*Owner's choice (D8), the recommendation taken; its carriers are listed in Global Constraints, under the owner's choices, and no other task reads `_RECOVERY_INCOMPLETE`.* `cli/engine/command.py` catches, around `node.run()`, the one `RuntimeError` whose message opens with the library's `Submission recovery incomplete at shutdown:`, logs it with its ids at WARNING and returns as a clean stop does; every other raise leaves as before, the `finally` disposing the node either way.
- [ ] **Step 1: `cli/engine/command.py`** — 2 replacements, in this order.
Replace in `cli/engine/command.py`:
```python
logger = get_logger("engine.command")

# `soak-check`'s null reference: the frozen unstamped set, whose span is an instrument of the null. The seed does not
```
with:
```python
logger = get_logger("engine.command")
# How the library's message opens when a stop finds a submission it retained unresolved; the ids follow it.
_RECOVERY_INCOMPLETE = "Submission recovery incomplete at shutdown:"

# `soak-check`'s null reference: the frozen unstamped set, whose span is an instrument of the null. The seed does not
```
Replace in `cli/engine/command.py`:
```python
    # time it escapes, `cli/__main__.py` logs it at ERROR and compose's restart policy is the recovery, and a swallowed
    # start failure is a live-looking node that will never trade.
    try:
        node.run()
    finally:
```
with:
```python
    # time it escapes, `cli/__main__.py` logs it at ERROR and compose's restart policy is the recovery, and a swallowed
    # start failure is a live-looking node that will never trade. The one raise caught is no failed start: under
    # `RETAIN_UNRESOLVED` the library raises `_RECOVERY_INCOMPLETE` out of a stop that completed beside a submission the
    # venue never answered. That stop completed, so it is a clean one, logged at WARNING with the library's own message.
    try:
        node.run()
    except RuntimeError as exc:
        if not str(exc).startswith(_RECOVERY_INCOMPLETE):
            raise
        logger.warning("the node stopped beside a submission the venue never answered -- %s", exc)
    finally:
```
- [ ] **Step 2: `tests/test_engine_command.py`** — one replacement.
Replace in `tests/test_engine_command.py`:
```python
        assert result.exit_code != 0 and f"{held} held against a resting order" in _output(result), (name, _output(result))
        assert not out.parent.exists(), name
```
with:
```python
        assert result.exit_code != 0 and f"{held} held against a resting order" in _output(result), (name, _output(result))
        assert not out.parent.exists(), name


def test_run_ends_cleanly_when_the_node_stops_beside_a_submission_the_venue_never_answered(tmp_path, monkeypatch):
    """Under `RETAIN_UNRESOLVED` the library raises out of a stop that completed, naming the client order ids it
    still holds unresolved. The node ran, stopped and wrote its store, so `engine run` ends as a clean stop does,
    the ids on one WARNING line, the node disposed."""
    disposed: list[str] = []
    _run_env(monkeypatch, tmp_path)
    raised = 'Submission recovery incomplete at shutdown: unresolved client order IDs ["O-20261202-172218-001-000-1"]'
    node = _fake_node(RuntimeError(raised))
    node.dispose = lambda: disposed.append("disposed")
    monkeypatch.setattr("cli.engine.node.build_shadow_node", lambda config: node)
    warnings: list[str] = []
    monkeypatch.setattr(command.logger, "warning", lambda msg, *args: warnings.append(msg % args))

    result = runner.invoke(app, ["engine", "run"])

    assert result.exit_code == 0 and result.exception is None, _output(result)
    assert warnings == [f"the node stopped beside a submission the venue never answered -- {raised}"]
    assert disposed == ["disposed"]


def test_run_lets_a_raise_that_only_mentions_the_unresolved_submission_escape(tmp_path, monkeypatch):
    """The catch is the library's message from its first word: a start that failed and quotes the same text
    further in is still a failed start, and leaves as one."""
    _run_env(monkeypatch, tmp_path)
    raised = "Startup reconciliation timeout reached after Submission recovery incomplete at shutdown: unresolved"
    monkeypatch.setattr("cli.engine.node.build_shadow_node", lambda config: _fake_node(RuntimeError(raised)))

    result = runner.invoke(app, ["engine", "run"])

    assert result.exit_code != 0 and isinstance(result.exception, RuntimeError)
    assert str(result.exception) == raised
```
- [ ] **Step 3: The gate, then stage.** `uv run pre-commit run -a` until clean; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/retain-unresolved add cli/engine/command.py tests/test_engine_command.py
```
- [ ] **Step 4: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests --direct cli/engine/command.py tests/test_engine_command.py 2>.tmp/implementer/consumers9.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task9-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 5: Commit.** The message, written to `.tmp/implementer/task9-msg.txt`: a subject `feat(engine): engine run ends cleanly on the library's raise at a stop beside an unresolved submission`; a body saying the catch, its one admitted message and that every other raise leaves, and that its proof is the next commit; then the Step 4 command with its file list from `.tmp/implementer/task9-tests.txt`, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
- [ ] **Step 6: The arms, on the committed tree** (*Probes*). First, its own call, the lines each control and each mutation changes:
```bash
n() { sed "$2" "$1" | diff "$1" - | grep -c '^<'; }
n cli/engine/command.py 's/^_RECOVERY_INCOMPLETE = "Submission recovery incomplete at shutdown:"$/_RECOVERY_INCOMPLETE = "Submission recovery incomplete at stop:"/'
n cli/engine/command.py 's/^        if not str(exc).startswith(_RECOVERY_INCOMPLETE):$/        if True:/'
n cli/engine/command.py 's/^        if not str(exc).startswith(_RECOVERY_INCOMPLETE):$/        if False:/'
n cli/engine/command.py 's/^        if not str(exc).startswith(_RECOVERY_INCOMPLETE):$/        if _RECOVERY_INCOMPLETE not in str(exc):/'
n cli/engine/command.py 's/^        if not str(exc).startswith(_RECOVERY_INCOMPLETE):$/        if str(exc).startswith(_RECOVERY_INCOMPLETE):/'
```
Expected: 5 lines, each `1`. Then the 3 arms, each its own call:
Arm `9-clean-stop`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/command.py --control 's/^_RECOVERY_INCOMPLETE = "Submission recovery incomplete at shutdown:"$/_RECOVERY_INCOMPLETE = "Submission recovery incomplete at stop:"/' --mutation 's/^        if not str(exc).startswith(_RECOVERY_INCOMPLETE):$/        if True:/' -- uv run pytest tests/test_engine_command.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_run_ends_cleanly_when_the_node_stops_beside_a_submission_the_venue_never_answered
```
Arm `9-from-its-first-word`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/command.py --control 's/^        if not str(exc).startswith(_RECOVERY_INCOMPLETE):$/        if False:/' --mutation 's/^        if not str(exc).startswith(_RECOVERY_INCOMPLETE):$/        if _RECOVERY_INCOMPLETE not in str(exc):/' -- uv run pytest tests/test_engine_command.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_run_lets_a_raise_that_only_mentions_the_unresolved_submission_escape
```
Arm `9-a-failed-start-leaves`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/command.py --control 's/^        if not str(exc).startswith(_RECOVERY_INCOMPLETE):$/        if False:/' --mutation 's/^        if not str(exc).startswith(_RECOVERY_INCOMPLETE):$/        if str(exc).startswith(_RECOVERY_INCOMPLETE):/' -- uv run pytest tests/test_engine_command.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k test_run_lets_a_start_the_node_could_not_complete_escape
```
Expected of each: `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 7: Commit the verdicts**, subject `test(engine): Task 9's 3 arms proven by infra/scripts/mutate-probe.sh`, by *Probes*.
### Task 10: The flip: the engine and the harness state `RETAIN_UNRESOLVED` (spec D11, D10)
**Files:** `cli/engine/node.py`, `infra/scripts/kraken-order-semantics-probe.py`, `tests/test_engine_node.py`, `tests/test_cache_restart.py`, `tests/slow-cases.txt`.
The last code commit. `cli/engine/node.py` and `infra/scripts/kraken-order-semantics-probe.py` move in one commit, `tests/test_order_semantics_probe.py` refusing either alone; `tests/test_engine_node.py`'s stand-in row exchanges its two values; `_exec_engine_config`'s docstring states the policy. `tests/test_cache_restart.py` gains six cases on the engine's own node at the stated policy, each letting an order go unanswered past the library's ladder, and `tests/slow-cases.txt` gains their six rows, each inserted beside its neighbours.
- [ ] **Step 1: `cli/engine/node.py`** — 4 replacements, in this order.
Replace in `cli/engine/node.py`:
```python
    once set it stays set, since unsetting it imports that history again.

    The three in-flight knobs together set how long the engine waits on an unanswered order before
    it mints that order's terminal event itself -- roughly the retries times the threshold plus one
    check interval. That terminal reaches the executor's ambiguous exit, which halts the plan, so the
    three of them decide how often an attended probe window stops on a slow venue rather than on a
```
with:
```python
    once set it stays set, since unsetting it imports that history again.

    The three in-flight knobs together set how long the library asks the venue about an unanswered
    order before it gives up -- at most the retries plus one, times the threshold plus one check
    interval, the figure `_INFLIGHT_SETTLED` in the executor must outlast. What it does then is the
    policy's, below; either end reaches the executor's ambiguous exit, which halts the plan, so the
    three of them decide how often an attended probe window stops on a slow venue rather than on a
```
Replace in `cli/engine/node.py`:
```python
    buys is that an upstream default flip cannot move the live trade path silently.

    `submission_recovery_policy` is stated `RESOLVE_LOCALLY`, the one policy the mint above exists
    under, the library defaulting to `RETAIN_UNRESOLVED`. Under retention a timed-out submission
    stays in flight with no event, and a timed-out cancel restores the order open with a flagged
    `OrderCancelRejected`, which `_on_order_event` reads as the venue's refusal.

    The library's two venue polls stay off. Its reconciler's events reach the executor flagged
```
with:
```python
    buys is that an upstream default flip cannot move the live trade path silently.

    `submission_recovery_policy` is stated `RETAIN_UNRESOLVED`, the library's default, so an upstream
    default flip cannot move it: the library closes no order on its own word. A timed-out submission
    stays in flight with no event, which the executor cancels by its client order id once its
    acknowledgement wait has passed; a timed-out cancel restores the order open with a flagged
    `OrderCancelRejected`, which the executor reads as its own unanswered command and its re-read
    pass settles against Kraken's record. `RESOLVE_LOCALLY` mints the terminal instead, a guess the
    executor would have to page on.

    The library's two venue polls stay off. Its reconciler's events reach the executor flagged
```
Replace in `cli/engine/node.py`:
```python
    `reconciliation=True`, and `_on_order_event` and `_venue_terminal_state` read a flagged terminal
    as one this engine minted, stranding the intent `ambiguous`; and its own
    `request_order_status_reports` on the execution client would race the executor's bare-client
```
with:
```python
    `reconciliation=True`, and `_on_order_event` and `_venue_terminal_state` read a flagged terminal
    or refusal as one the venue never sent, stranding the intent `ambiguous`; and its own
    `request_order_status_reports` on the execution client would race the executor's bare-client
```
Replace in `cli/engine/node.py`:
```python
        inflight_check_retries=5,
        submission_recovery_policy=SubmissionRecoveryPolicy.RESOLVE_LOCALLY,
        open_check_interval_secs=None,
```
with:
```python
        inflight_check_retries=5,
        submission_recovery_policy=SubmissionRecoveryPolicy.RETAIN_UNRESOLVED,
        open_check_interval_secs=None,
```
- [ ] **Step 2: `infra/scripts/kraken-order-semantics-probe.py`** — one replacement.
Replace in `infra/scripts/kraken-order-semantics-probe.py`:
```python
                reconciliation_lookback_mins=RECONCILIATION_LOOKBACK_MINS,
                submission_recovery_policy=SubmissionRecoveryPolicy.RESOLVE_LOCALLY,
            )
```
with:
```python
                reconciliation_lookback_mins=RECONCILIATION_LOOKBACK_MINS,
                submission_recovery_policy=SubmissionRecoveryPolicy.RETAIN_UNRESOLVED,
            )
```
- [ ] **Step 3: `tests/test_engine_node.py`** — one replacement.
Replace in `tests/test_engine_node.py`:
```python
        ("inflight_check_retries", 5, 7),
        ("submission_recovery_policy", SubmissionRecoveryPolicy.RESOLVE_LOCALLY, SubmissionRecoveryPolicy.RETAIN_UNRESOLVED),
        ("load_cache", True, False),
```
with:
```python
        ("inflight_check_retries", 5, 7),
        ("submission_recovery_policy", SubmissionRecoveryPolicy.RETAIN_UNRESOLVED, SubmissionRecoveryPolicy.RESOLVE_LOCALLY),
        ("load_cache", True, False),
```
- [ ] **Step 4: `tests/test_cache_restart.py`** — one replacement.
Replace in `tests/test_cache_restart.py`:
```python
        f"-- read it, and whether the page's runbook can now name this route: {said}"
    )
```
with:
```python
        f"-- read it, and whether the page's runbook can now name this route: {said}"
    )


# --- orders the venue never answers, at the engine's stated recovery policy ------------------------

# Past the library's whole in-flight ladder on a cancel sent at the first tick, and the pass after it.
UNANSWERED_WINDOW = 60
_TIMED_OUT = {"type": "OrderCancelRejected", "reconciliation": True, "reason": "INFLIGHT_TIMEOUT"}


def _script_unanswered(venue: lb.KrakenLoopback, exec_: lb.WsPeer, wire: dict, *, new: bool, cancel: str) -> None:
    """AddOrder rests the order at the venue under its `cl_ord_id`, `new` sending its acknowledgement frame.
    `cancel` is what the venue does with a cancel: `silent` executes it and sends no frame, `answered` executes
    it and sends the `canceled` frame, and `lost-once` drops the first and treats the next as `answered`."""

    def on_add_order(form: dict, txid: str) -> None:
        wire.update(txid=txid, cl_ord_id=form.get("cl_ord_id"), price=form["price"], volume=form["volume"], opened_at=time.time())
        venue.open_orders[txid] = dict(
            lb.open_order(PAIR, price=form["price"], volume=form["volume"], cl_ord_id=wire["cl_ord_id"], opentm=wire["opened_at"]),
            oflags="fciq",
        )

        def frame() -> None:
            time.sleep(0.3)
            if exec_.subscribed.wait(30):
                exec_.send_execution(
                    lb.exec_new(txid, wire["cl_ord_id"], symbol=SYMBOL, qty=float(form["volume"]), price=float(form["price"]))
                )

        if new:
            _script(exec_, frame)

    venue.on_add_order = on_add_order
    _script_unanswered_cancel(venue, exec_, wire, cancel)


def _script_unanswered_cancel(venue: lb.KrakenLoopback, exec_: lb.WsPeer, wire: dict, cancel: str) -> None:
    seen: list[dict] = []

    def on_cancel_order(form: dict) -> None:
        seen.append(form)
        if cancel == "lost-once" and len(seen) == 1:
            return
        row = venue.open_orders.pop(wire["txid"], None)
        if row is None:
            return
        venue.closed_orders[wire["txid"]] = dict(
            lb.closed_order(
                PAIR,
                price=wire["price"],
                volume=wire["volume"],
                status="canceled",
                cl_ord_id=wire["cl_ord_id"],
                opentm=wire["opened_at"],
                closetm=time.time(),
            ),
            oflags="fciq",
        )

        def frame() -> None:
            time.sleep(0.3)
            exec_.send_execution(
                lb.exec_canceled(
                    wire["txid"],
                    wire["cl_ord_id"],
                    symbol=SYMBOL,
                    qty=float(wire["volume"]),
                    price=float(wire["price"]),
                    cum_qty=0.0,
                )
            )

        if cancel != "silent":
            _script(exec_, frame)

    venue.on_cancel_order = on_cancel_order


def _one_plan(node: _Node, plan_id: str, mode: str) -> None:
    node._drop(plan_id, {"symbol": SYMBOL, "side": "buy", "action": "open", "mode": mode, "notional_eur": PRICE * QTY})


def _own(record: dict, *keys: str) -> list:
    """The strategy's own order events as their type, or as a dict of `keys` where given."""
    return [{key: event[key] for key in ("type", *keys) if key in event} if keys else event["type"] for event in record["own"]]


def _executor_lines(log: str, level: str) -> list[str]:
    return [line.split(" - ", 1)[1] for line in log.splitlines() if f" {level} zcrypto.engine.executor " in line]


def _cancel_kraken_executed_in_silence(tmp_path: Path, valkey: _Valkey) -> tuple[_Node, dict, dict]:
    """A node whose `rest-cancel` order Kraken accepted and whose cancel Kraken executed without a frame: the
    library times the cancel out and re-opens its copy, the pass reads the order closed at Kraken, and the
    node stops with the row settled and the copy still open in the store."""
    valkey.start()
    node = _Node(tmp_path / "node", valkey.port)
    _one_plan(node, "p-silent", "rest-cancel")
    wire: dict = {}
    with _venue() as (venue, data, exec_):
        venue.balances = {"ZEUR": lb.balance("1000.00000000")}
        _script_unanswered(venue, exec_, wire, new=True, cancel="silent")
        record = node.run(1, venue, data, exec_, window=UNANSWERED_WINDOW)
        wire["closed"] = dict(venue.closed_orders)
        assert venue.open_orders == {} and len(venue.cancel_forms) == 1, venue.cancel_forms
    assert record["errors"] == [], record["errors"]
    assert _own(record, "reconciliation", "reason")[-2:] == [{"type": "OrderPendingCancel", "reconciliation": False}, _TIMED_OUT], (
        record["own"]
    )
    [row] = node.rows()
    [copy] = record["at_end"]["orders"]
    assert (row["state"], copy["status"], copy["is_open"]) == ("canceled", "ACCEPTED", True), (row, copy)
    wire["client_order_id"] = row["client_order_id"]
    [stale] = _lines(record["log"], "its stale open copy stays in the Cache and no cancel is sent")
    assert f"order {row['client_order_id']} is canceled at the venue" in stale, stale
    return node, wire, record


def test_a_cancel_kraken_never_got_times_out_strands_the_intent_and_is_re_cancelled_by_the_pass(tmp_path):
    """The plan's own order rests and its cancel is lost. The ack deadline strands the intent and arms the pass,
    the library's ladder re-opens the copy, on its flagged rejection or a flagged acceptance, and the pass, finding
    the order still open at Kraken, cancels it by its Kraken id: Kraken's frame closes the copy and the row."""
    valkey = _Valkey(tmp_path / "valkey")
    try:
        valkey.start()
        node = _Node(tmp_path / "node", valkey.port)
        _one_plan(node, "p-lost", "rest-cancel")
        wire: dict = {}
        with _venue() as (venue, data, exec_):
            venue.balances = {"ZEUR": lb.balance("1000.00000000")}
            _script_unanswered(venue, exec_, wire, new=True, cancel="lost-once")
            record = node.run(1, venue, data, exec_, window=UNANSWERED_WINDOW)
            cancels = list(venue.cancel_forms)
            assert venue.open_orders == {} and list(venue.closed_orders) == [wire["txid"]]
    finally:
        valkey.stop()
    assert record["errors"] == [], record["errors"]
    # A flagged OrderAccepted is the library's re-read of the order while the cancel is out, and how many arrive is not
    # this case's to count: they are left out here, and the two cancels below pin that none of them drew a cancel. A
    # run that draws one has the order read ACCEPTED and out of flight from there, so the timeout's flagged rejection
    # belongs to the runs that drew none.
    flagged_acceptance = {"type": "OrderAccepted", "reconciliation": True}
    own = _own(record, "reconciliation")
    undone = [] if flagged_acceptance in own else [{"type": "OrderCancelRejected", "reconciliation": True}]
    assert [event for event in own if event != flagged_acceptance][2:] == [
        {"type": "OrderAccepted", "reconciliation": False},
        {"type": "OrderPendingCancel", "reconciliation": False},
        *undone,
        {"type": "OrderCanceled", "reconciliation": False},
    ], record["own"]
    assert [form.get("txid") for form in cancels] == [wire["txid"], wire["txid"]], cancels  # the lost one, then the pass's
    [row] = node.rows()
    [intent] = node.intents()
    assert (row["state"], intent["outcome"]) == ("canceled", "ambiguous"), (row, intent)
    [line] = _lines(record["log"], "re-cancelled")
    assert (
        f"re-cancelled {row['client_order_id']} (Kraken {wire['txid']}) -- it rested at Kraken (ACCEPTED) after a cancel " in line
    )
    assert "this engine could not get answered; its row reads canceled" in line, line
    [copy] = record["at_end"]["orders"]
    assert (copy["status"], copy["is_open"]) == ("CANCELED", False), copy
    assert not _lines(record["log"], "was REJECTED by the venue"), record["log"][-3000:]


def test_a_cancel_kraken_executed_in_silence_settles_the_row_and_the_next_start_closes_the_stale_copy(tmp_path):
    """The store a stop leaves behind an unacknowledged cancel holds the order open; a start inside the
    reconciliation lookback reads Kraken's closed row and closes the copy, and the executor sends nothing."""
    valkey = _Valkey(tmp_path / "valkey")
    try:
        node, wire, _first = _cancel_kraken_executed_in_silence(tmp_path, valkey)
        with _venue() as (venue, data, exec_):
            venue.balances = {"ZEUR": lb.balance("1000.00000000")}
            venue.closed_orders.update(wire["closed"])
            record = node.run(2, venue, data, exec_, window=PHASE2_WINDOW)
            assert venue.cancel_forms == []
    finally:
        valkey.stop()
    assert record["errors"] == [], record["errors"]
    [copy] = record["at_start"]["orders"]
    assert (copy["client_order_id"], copy["status"], copy["is_open"]) == (wire["client_order_id"], "CANCELED", False), copy
    [row] = node.rows()
    assert row["state"] == "canceled", row
    assert _executor_lines(record["log"], "CRITICAL") == [], record["log"][-3000:]


def test_a_stale_copy_at_a_start_past_the_lookback_is_named_and_sent_no_cancel(tmp_path):
    """Past the lookback the library's start no longer reads Kraken's closed row, so the copy comes back open
    and Kraken lists no such order: the startup pass names the copy and cancels nothing, where a cancel would
    be refused `Unknown order` and page."""
    valkey = _Valkey(tmp_path / "valkey")
    try:
        node, wire, _first = _cancel_kraken_executed_in_silence(tmp_path, valkey)
        with _venue() as (venue, data, exec_):
            venue.balances = {"ZEUR": lb.balance("1000.00000000")}
            venue.errors["CancelOrder"] = "EOrder:Unknown order"
            record = node.run(2, venue, data, exec_, window=PHASE2_WINDOW)
            assert venue.cancel_forms == []
    finally:
        valkey.stop()
    assert record["errors"] == [], record["errors"]
    [copy] = record["at_end"]["orders"]
    assert (copy["client_order_id"], copy["status"], copy["is_open"]) == (wire["client_order_id"], "ACCEPTED", True), copy
    [stale] = _lines(record["log"], "its stale open copy stays in the Cache and no cancel is sent")
    assert f"restored order {wire['client_order_id']} is not listed at the venue" in stale, stale
    [row] = node.rows()
    assert row["state"] == "canceled", row
    assert _executor_lines(record["log"], "CRITICAL") == [], record["log"][-3000:]


def _unacknowledged_submission(tmp_path: Path, plan_id: str, *, refused: bool) -> tuple[_Node, dict, dict, list]:
    """A node whose order Kraken took over REST and never acknowledged on the stream, past the executor's
    acknowledgement wait. Returns the node, the venue's stamps, the run's record and the cancels it sent."""
    valkey = _Valkey(tmp_path / "valkey")
    try:
        valkey.start()
        node = _Node(tmp_path / "node", valkey.port)
        _one_plan(node, plan_id, "execute")
        wire: dict = {}
        with _venue() as (venue, data, exec_):
            venue.balances = {"ZEUR": lb.balance("1000.00000000")}
            _script_unanswered(venue, exec_, wire, new=False, cancel="answered")
            if refused:
                venue.errors["CancelOrder"] = "EOrder:Unknown order"
            record = node.run(1, venue, data, exec_, window=UNANSWERED_WINDOW)
            cancels = list(venue.cancel_forms)
            wire["cancel_calls"] = venue.private_calls.count("CancelOrder")
            wire["open_at_the_stop"] = sorted(venue.open_orders)
    finally:
        valkey.stop()
    return node, wire, record, cancels


def test_a_submission_kraken_never_acknowledged_is_cancelled_by_its_client_id_and_ends_revoked(tmp_path):
    node, wire, record, cancels = _unacknowledged_submission(tmp_path, "p-unacked", refused=False)

    assert record["errors"] == [], record["errors"]
    assert [form.get("cl_ord_id") for form in cancels] == [wire["cl_ord_id"]] and wire["open_at_the_stop"] == [], (cancels, wire)
    assert _own(record) == ["OrderInitialized", "OrderSubmitted", "OrderPendingCancel", "OrderAccepted", "OrderCanceled"], record[
        "own"
    ]
    [row] = node.rows()
    [intent] = node.intents()
    assert (row["state"], intent["outcome"], intent["reasons"]) == ("canceled", "revoked", ["no_venue_acknowledgement"]), (
        row,
        intent,
    )
    [line] = _lines(record["log"], "has no venue acknowledgement")
    assert (
        f"order {row['client_order_id']} has no venue acknowledgement " in line and "cancelling it by its client order id" in line
    )
    assert _executor_lines(record["log"], "CRITICAL") == [], record["log"][-3000:]


def test_a_refused_cancel_of_an_unacknowledged_submission_pages_and_the_stop_raises_only_the_librarys_unresolved_ids(tmp_path):
    """Kraken refuses the cancel by client id, so the intent ends ambiguous at CRITICAL and the library still holds
    the submission unresolved at the stop: `node.run()` raises its one message, naming the order."""
    node, wire, record, cancels = _unacknowledged_submission(tmp_path, "p-refused", refused=True)

    [row] = node.rows()
    [intent] = node.intents()
    assert (wire["cancel_calls"], cancels) == (1, []), (wire, cancels)  # one cancel asked, and the venue took none
    assert (row["state"], intent["outcome"]) == ("submitting", "ambiguous"), (row, intent)
    assert intent["reasons"] == ["cancel rejected: EOrder:Unknown order"], intent
    critical = _executor_lines(record["log"], "CRITICAL")
    assert critical and f"cancel of {row['client_order_id']} was REJECTED by the venue (EOrder:Unknown order)" in critical[0], (
        critical
    )
    [raised] = record["errors"]
    unresolved = f'unresolved client order IDs ["{row["client_order_id"]}"]'
    assert raised == f"run raised RuntimeError: Submission recovery incomplete at shutdown: {unresolved}", raised


def test_an_adopted_orders_cancel_kraken_executed_in_silence_marks_its_row_ambiguous_at_warning_and_the_pass_settles_it(tmp_path):
    """A cold start adopts the previous process's resting order as an EXTERNAL copy matched to its ledger row,
    and the startup pass's cancel of it is executed without a frame: the timeout pages nobody, the row reads
    ambiguous until the pass reads the order closed at Kraken, and the copy stays open and stale."""
    valkey = _Valkey(tmp_path / "valkey")
    try:
        valkey.start()
        node = _Node(tmp_path / "node", valkey.port)
        _one_plan(node, "p-adopted", "execute")
        wire: dict = {}
        with _venue() as (venue, data, exec_):
            venue.balances = {"ZEUR": lb.balance("1000.00000000")}
            _script_unanswered(venue, exec_, wire, new=True, cancel="silent")
            record = node.run(1, venue, data, exec_, window=PHASE1_WINDOW)
            held = dict(venue.open_orders)
        assert record["errors"] == [] and list(held) == [wire["txid"]], (record["errors"], held)
        [row] = node.rows()
        assert row["state"] == "accepted", row
        valkey.kill()
        valkey.start()
        assert _keys(valkey.port) == []
        with _venue() as (venue, data, exec_):
            venue.balances = {"ZEUR": lb.balance("1000.00000000")}
            venue.open_orders.update(held)
            _script_unanswered_cancel(venue, exec_, wire, "silent")
            record = node.run(2, venue, data, exec_, window=UNANSWERED_WINDOW)
            assert venue.open_orders == {} and len(venue.cancel_forms) == 1, venue.cancel_forms
    finally:
        valkey.stop()
    assert record["errors"] == [], record["errors"]
    external = [{key: event[key] for key in ("type", "reconciliation")} for event in record["external"]]
    assert external[-2:] == [
        {"type": "OrderPendingCancel", "reconciliation": False},
        {"type": "OrderCancelRejected", "reconciliation": True},
    ], record["external"]
    [row] = node.rows()
    kinds = [(event["type"], event.get("reconciliation")) for event in row["events"]]
    assert ("OrderCancelRejected", True) in kinds and row["state"] == "canceled", row
    [copy] = record["at_end"]["orders"]
    assert (copy["strategy_id"], copy["status"], copy["is_open"]) == ("EXTERNAL", "ACCEPTED", True), copy
    assert _executor_lines(record["log"], "CRITICAL") == [], record["log"][-3000:]
    [stale] = _lines(record["log"], "its stale open copy stays in the Cache and no cancel is sent")
    assert f"order {wire['txid']} is canceled at the venue" in stale, stale
```
- [ ] **Step 5: `tests/slow-cases.txt`** — 3 replacements, in this order.
Replace in `tests/slow-cases.txt`:
```text
tests/test_b1_records_reproduce.py::test_the_b1_subject_reproduces_its_record[record-46]
tests/test_cache_restart.py::test_a_close_the_first_start_missed_across_two_starts
```
with:
```text
tests/test_b1_records_reproduce.py::test_the_b1_subject_reproduces_its_record[record-46]
tests/test_cache_restart.py::test_a_cancel_kraken_executed_in_silence_settles_the_row_and_the_next_start_closes_the_stale_copy
tests/test_cache_restart.py::test_a_cancel_kraken_never_got_times_out_strands_the_intent_and_is_re_cancelled_by_the_pass
tests/test_cache_restart.py::test_a_close_the_first_start_missed_across_two_starts
```
Replace in `tests/slow-cases.txt`:
```text
tests/test_cache_restart.py::test_a_position_the_library_booked_is_counted_and_a_hand_orders_is_not
tests/test_cache_restart.py::test_a_resting_order_and_a_margin_position_are_restored_across_a_restart
tests/test_cache_restart.py::test_a_restored_spot_lot_comes_back_at_the_lot_with_no_external_short_and_the_account_keeps_its_coin
tests/test_cache_restart.py::test_a_start_holds_the_venues_floor_over_the_stored_instrument
tests/test_cache_restart.py::test_a_trade_frame_on_a_restored_open_order_is_booked_twice_by_the_library[with-order_qty]
```
with:
```text
tests/test_cache_restart.py::test_a_position_the_library_booked_is_counted_and_a_hand_orders_is_not
tests/test_cache_restart.py::test_a_refused_cancel_of_an_unacknowledged_submission_pages_and_the_stop_raises_only_the_librarys_unresolved_ids
tests/test_cache_restart.py::test_a_resting_order_and_a_margin_position_are_restored_across_a_restart
tests/test_cache_restart.py::test_a_restored_spot_lot_comes_back_at_the_lot_with_no_external_short_and_the_account_keeps_its_coin
tests/test_cache_restart.py::test_a_stale_copy_at_a_start_past_the_lookback_is_named_and_sent_no_cancel
tests/test_cache_restart.py::test_a_start_holds_the_venues_floor_over_the_stored_instrument
tests/test_cache_restart.py::test_a_submission_kraken_never_acknowledged_is_cancelled_by_its_client_id_and_ends_revoked
tests/test_cache_restart.py::test_a_trade_frame_on_a_restored_open_order_is_booked_twice_by_the_library[with-order_qty]
```
Replace in `tests/slow-cases.txt`:
```text
tests/test_cache_restart.py::test_a_trade_frame_on_a_restored_opener_racing_the_passs_cancel_is_booked_twice_and_the_row_settles_at_the_venues_figure[without-order_qty]
tests/test_cache_restart.py::test_an_empty_cache_beside_open_ledger_rows_is_a_cold_start_the_pass_reconciles_as_today
```
with:
```text
tests/test_cache_restart.py::test_a_trade_frame_on_a_restored_opener_racing_the_passs_cancel_is_booked_twice_and_the_row_settles_at_the_venues_figure[without-order_qty]
tests/test_cache_restart.py::test_an_adopted_orders_cancel_kraken_executed_in_silence_marks_its_row_ambiguous_at_warning_and_the_pass_settles_it
tests/test_cache_restart.py::test_an_empty_cache_beside_open_ledger_rows_is_a_cold_start_the_pass_reconciles_as_today
```
- [ ] **Step 6: The gate, then stage.** `uv run pre-commit run -a` until clean; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/retain-unresolved add cli/engine/node.py infra/scripts/kraken-order-semantics-probe.py tests/test_engine_node.py tests/test_cache_restart.py tests/slow-cases.txt
```
- [ ] **Step 7: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests --direct cli/engine/node.py infra/scripts/kraken-order-semantics-probe.py tests/test_engine_node.py tests/test_cache_restart.py tests/slow-cases.txt 2>.tmp/implementer/consumers10.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task10-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 8: The six new cases.** Its own call:
```bash
ZCRYPTO_RERUN_SLOW=1 uv run pytest tests/test_cache_restart.py -n 6 -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k "test_a_cancel_kraken_never_got or test_a_cancel_kraken_executed_in_silence or test_a_stale_copy_at_a_start_past_the_lookback or test_a_submission_kraken_never_acknowledged or test_a_refused_cancel_of_an_unacknowledged_submission or test_an_adopted_orders_cancel_kraken_executed_in_silence"
```
Expected: `6 passed`.
- [ ] **Step 9: The loopback file whole.** Its own call:
```bash
ZCRYPTO_RERUN_SLOW=1 uv run pytest tests/test_cache_restart.py -n 6 -m "not retired" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Expected: `31 passed`.
- [ ] **Step 10: Commit.** The message, written to `.tmp/implementer/task10-msg.txt`: a subject `feat(engine): the engine and the attended harness state RETAIN_UNRESOLVED, the wheel's own timeout driven in six loopback cases`; a body saying the two source sites, the row, the docstring and the six cases, that each of the six is a slow row whose probe is skipped (`probe skipped: slow case`), and that the row's proof is the next commit; then the Step 7 command with its file list from `.tmp/implementer/task10-tests.txt`, in a code span, and its result line, then the two loopback commands and their result lines, and the line `probe skipped: slow case` for the six new cases; then the two trailers the session gives. Commit, its own call.
- [ ] **Step 11: The arms, on the committed tree** (*Probes*). First, its own call, the lines each control and each mutation changes:
```bash
n() { sed "$2" "$1" | diff "$1" - | grep -c '^<'; }
n cli/engine/node.py 's/^        submission_recovery_policy=SubmissionRecoveryPolicy.RETAIN_UNRESOLVED,$/        submission_recovery_policy=SubmissionRecoveryPolicy.RESOLVE_LOCALLY,/'
n cli/engine/node.py '/^        submission_recovery_policy=SubmissionRecoveryPolicy.RETAIN_UNRESOLVED,$/d'
```
Expected: 2 lines, each `1`. Then the 1 arm, its own call:
Arm `10-stated`:
```bash
infra/scripts/mutate-probe.sh --file cli/engine/node.py --control 's/^        submission_recovery_policy=SubmissionRecoveryPolicy.RETAIN_UNRESOLVED,$/        submission_recovery_policy=SubmissionRecoveryPolicy.RESOLVE_LOCALLY,/' --mutation '/^        submission_recovery_policy=SubmissionRecoveryPolicy.RETAIN_UNRESOLVED,$/d' -- uv run pytest tests/test_engine_node.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -k 'test_the_engine_config_states_each_exec_knob_rather_than_inheriting_it and submission_recovery_policy'
```
Expected: `mutate-probe: KILLED (control proven, tree restored byte-identically)`.
- [ ] **Step 12: Commit the verdicts**, subject `test(engine): Task 10's 1 arm proven by infra/scripts/mutate-probe.sh`, by *Probes*.
### Task 11: The pages that described the minted terminal (spec D15)
**Files:** `infra/runbooks/engine-procedures.md`, `infra/runbooks/engine.md`, `infra/runbooks/drills-order-path.md`, `infra/runbooks/order-semantics-verification.md`.
The pre-probe step that counts the engine's own terminals, the `zcrypto-engine-error-logs` steps, and drills A1, G and F2 each say what the engine now does with an unanswered cancel or submission. Three replacements are not the mint's. Pre-probe step 3, with its bold lead, and `infra/runbooks/order-semantics-verification.md`'s sentence on the arming step are two of the gate's three statements, each rewritten to send an item that names the image it binds to that item's own terms (spec D14; Global Constraints, under the owner's choices, lists the three and says why these two land here, ahead of Task 13). The F2 drill's operator step 4 times the pass's missing line from the later of the reconnect and the timeout of the order's last cancel, the freeze's or the revoke's (spec D13's failing readings; the figure is the measured basis's reading (a), 30.1 to 31.9 s, about 31 s in D7's failure mode). No list item gains a universal.
- [ ] **Step 1: Load `zcrypto-refine-rules`.** The four files are top-level pages under `infra/runbooks/`, whose list items the guidance guard reads; the replacements below are the whole edit.
- [ ] **Step 2: `infra/runbooks/engine-procedures.md`** — 7 replacements, in this order.
Replace the text in `infra/runbooks/engine-procedures.md`:
```text
read how often the engine mints an order's terminal event for itself.** Past its in-flight retry budget the execution engine stops waiting on an unanswered order and publishes that order's `OrderCanceled`, or an `INFLIGHT_TIMEOUT` `OrderRejected`, on its own authority. The executor treats every one of those as an unknown venue outcome: the intent ends `ambiguous`, nothing is resubmitted, and the plan halts;
```
with:
```text
read how often an order's cancel or submission goes unanswered past the library's in-flight budget.** The engine states `RETAIN_UNRESOLVED`, so past that budget the execution engine closes no order on its own word. A cancel nobody answered is undone about 31 s after it was sent — a flagged `OrderCancelRejected`, reason `INFLIGHT_TIMEOUT`, the order's copy open again — and a submission nobody acknowledged stays in flight with no event, which the executor cancels by its client order id once its 30 s acknowledgement wait has passed, `order <id> has no venue acknowledgement …` at WARNING, the intent ending `revoked` when Kraken's frame closes the order. The executor treats the undone cancel as an unknown venue outcome: the intent ends `ambiguous`, nothing is resubmitted, and the plan halts;
```
Replace the text in `infra/runbooks/engine-procedures.md`:
```text
the pass runs after the mint with the sockets up, or after the sockets' return where the mint fell inside a cut, and cancels what still rests
```
with:
```text
the pass runs after the timeout with the sockets up, or after the sockets' return where the timeout fell inside a cut, and cancels what still rests
```
Replace the text in `infra/runbooks/engine-procedures.md`:
```text
`outcome="ambiguous"` is where a minted terminal on the plan's own order lands
```
with:
```text
`outcome="ambiguous"` is where an unanswered cancel on the plan's own order lands
```
Replace the text in `infra/runbooks/engine-procedures.md`:
```text
so those lines count the mints on both paths
```
with:
```text
so those lines count the unanswered cancels on both paths
```
Replace the text in `infra/runbooks/engine-procedures.md`:
```text
the re-read pass settles the row of a terminal the engine minted for itself
```
with:
```text
the re-read pass settles the row of an order whose cancel went unanswered
```
Replace the text in `infra/runbooks/engine-procedures.md`:
```text
zero is the expected reading where the window had no adopted cancel.
```
with:
```text
zero is the expected reading where the window had no adopted cancel. Both of those log counts are of cancels: a submission nobody acknowledged has no event and is in neither, and `sudo docker logs --since 24h zcrypto-engine | grep -c 'has no venue acknowledgement'` counts those from the executor's own WARNING, zero where each submission of the window was acknowledged inside the 30 s wait.
```
Replace the text in `infra/runbooks/engine-procedures.md`:
```text
and its `## Owed checks not discharged by this pass` section and discharge every open item before arming.** A pass records what the run could measure; anything it could not lands there, and a version whose record still carries an open item is not cleared to arm however green the verdict above it reads.
```
with:
```text
and its `## Owed checks not discharged by this pass` section before arming: an open item that names no image refuses the version until it is discharged, and an open item that names the image it binds governs that image alone, on the terms the item states, and refuses a start of it those terms do not clear.** A pass records what the run could measure; anything it could not lands there, and no verdict above it, however green, stands in for an open item.
```
- [ ] **Step 3: `infra/runbooks/engine.md`** — 6 replacements, in this order.
Replace the text in `infra/runbooks/engine.md`:
```text
after a socket's return or a terminal it minted with the sockets up, the executor's re-read pass
```
with:
```text
after a socket's return or a cancel nobody answered with the sockets up, the executor's re-read pass
```
Replace the text in `infra/runbooks/engine.md`:
```text
or after a terminal it minted with no socket held down — re-reads at the venue each row it minted terminal and cancels what still rests
```
with:
```text
or after a cancel nobody answered with no socket held down — re-reads at the venue each row whose order's cancel went unanswered and cancels what still rests
```
Replace the text in `infra/runbooks/engine.md`:
```text
`ambiguous`, or `accepted` where the mint landed after the ack deadline stranded the intent
```
with:
```text
`ambiguous`, or `accepted` where the library's timeout landed after the ack deadline stranded the intent
```
Replace the text in `infra/runbooks/engine.md`:
```text
absent from Kraken's open orders, the venue had already ended it. The DENIED line differs
```
with:
```text
absent from Kraken's open orders, the venue had already ended it. A cancel the library timed out is not this line: its `OrderCancelRejected` carries `reconciliation: true`, the row reads `ambiguous` under a WARNING `… was reconciled, not received`, and the re-read pass settles it. The DENIED line differs
```
Replace the text in `infra/runbooks/engine.md`:
```text
the venue refused a cancel the engine sent for the order of the intent it was running, and the engine read Kraken's record of that order at once.
```
with:
```text
the venue refused a cancel the engine sent for the order of the intent it was running, and the engine read Kraken's record of that order at once. A cancel the library timed out is not this line and reads no record: the intent is stranded at CRITICAL, `intent <n> of plan <id>: OrderCancelRejected was reconciled, not received -- the venue never answered -- the plan stops here`, and the re-read pass reads the order at Kraken and re-cancels one that still rests.
```
Replace the text in `infra/runbooks/engine.md`:
```text
it re-reads at the venue each order whose terminal it minted during the drop and cancels what still rests, logging `re-cancelled … after a terminal this engine minted`
```
with:
```text
it re-reads at the venue each order whose cancel went unanswered during the drop and cancels what still rests, logging `re-cancelled … after a cancel this engine could not get answered`
```
- [ ] **Step 4: `infra/runbooks/drills-order-path.md`** — 11 replacements, in this order.
Replace every occurrence of the text in `infra/runbooks/drills-order-path.md` (2):
```text
nautilus queries the order four times and mints the cancel's terminal for itself about 31 s after the cancel
```
with:
```text
nautilus queries the order four times and undoes the cancel about 31 s after it was sent, a flagged `OrderCancelRejected` that leaves the Cache's copy open
```
Replace every occurrence of the text in `infra/runbooks/drills-order-path.md` (2):
```text
(no count command: the mint is the library's, and the line is `_venue_terminal_state`'s in `cli/engine/executor.py`)
```
with:
```text
(no count command: the timeout is the library's, and the line is `_venue_terminal_state`'s in `cli/engine/executor.py`)
```
Replace the text in `infra/runbooks/drills-order-path.md`:
```text
after the engine minted the cancel's terminal, the mint's `OrderCanceled` event carrying `reconciliation: true` — `filled_qty 0.0`, and no `fill` lines at all; a row still `ambiguous` a minute after the mint is the finding
```
with:
```text
after the library undid the cancel, the row's `OrderCancelRejected` event carrying `reconciliation: true` — `filled_qty 0.0`, and no `fill` lines at all; a row still `ambiguous` a minute after the timeout is the finding
```
Replace the text in `infra/runbooks/drills-order-path.md`:
```text
after the engine minted the cancel's terminal, the mint's event carrying `reconciliation: true` (the Record says how that reads; a row still `ambiguous` a minute after the mint is the finding
```
with:
```text
after the library undid the cancel, the row's `OrderCancelRejected` event carrying `reconciliation: true` (the Record says how that reads; a row still `ambiguous` a minute after the timeout is the finding
```
Replace the text in `infra/runbooks/drills-order-path.md`:
```text
and `ambiguous` on one the engine minted for itself after its in-flight budget, then `canceled`
```
with:
```text
and `ambiguous` on one the library undid after its in-flight budget, then `canceled`
```
Replace the text in `infra/runbooks/drills-order-path.md`:
```text
and on this wheel the shape of an adopt-pass cancel. A report still open there
```
with:
```text
and on this wheel the shape of an adopt-pass cancel. The Cache's copy stays open there, the pass's `order <txid> is canceled at the venue -- its stale open copy stays in the Cache and no cancel is sent` at WARNING, until a start inside the 720-minute lookback closes it. A report still open there
```
Replace the text in `infra/runbooks/drills-order-path.md`:
```text
a row still `ambiguous` a minute after the mint, with the pass's CRITICAL line or none of its lines, is the finding
```
with:
```text
a row still `ambiguous` a minute after the timeout, with the pass's CRITICAL line or none of its lines, is the finding
```
Replace the text in `infra/runbooks/drills-order-path.md`:
```text
after a terminal this engine minted; its row reads canceled` at WARNING, which pages nothing. Its three CRITICAL lines page [`zcrypto-engine-error-logs`](engine.md#zcrypto-engine-error-logs) after the reconnect as the mint's lines do:
```
with:
```text
after a cancel this engine could not get answered; its row reads canceled` at WARNING, which pages nothing. Its three CRITICAL lines page [`zcrypto-engine-error-logs`](engine.md#zcrypto-engine-error-logs) after the reconnect as the strand's line does:
```
Replace the text in `infra/runbooks/drills-order-path.md`:
```text
reads the venue for the row the mint closed and cancels the order by its txid on the bare client, logging `re-cancelled <id> (Kraken <txid>) -- it rested at Kraken (<status>) after a terminal this engine minted`; Kraken's open orders then no longer carry it. The row reads `canceled` with a `recancelled` event, and the intent stays `ambiguous`: it was terminal at the mint, and the row is the re-cancel's record.
```
with:
```text
reads the venue for the row the unanswered cancel left open and cancels the order by its txid on the bare client, logging `re-cancelled <id> (Kraken <txid>) -- it rested at Kraken (<status>) after a cancel this engine could not get answered`; Kraken's open orders then no longer carry it. The row reads `canceled` with a `recancelled` event, and the intent stays `ambiguous`: it was terminal at the strand, and the row is the re-cancel's record.
```
Replace the text in `infra/runbooks/drills-order-path.md`:
```text
on the terminal the library mints, the CRITICAL `intent <n> of plan <id>: OrderCanceled was reconciled, not received -- the venue never answered -- the plan stops here`
```
with:
```text
on the cancel the library undoes, the CRITICAL `intent <n> of plan <id>: OrderCancelRejected was reconciled, not received -- the venue never answered -- the plan stops here`
```
Replace the text in `infra/runbooks/drills-order-path.md`:
```text
means the order may still rest, and so does the pass's own line missing three ticks after `Reconnect succeeded`.
```
with:
```text
means the order may still rest, and so does the pass's own line missing three ticks after the later of `Reconnect succeeded` and the library's `OrderCancelRejected(…, reason='INFLIGHT_TIMEOUT', …)` line that ends the last cancel of the order, the freeze's or the revoke's: where the intent stranded before the freeze, the freeze cancels the order the first timeout re-opened, the pass waits on that cancel in flight, and its timeout comes about 31 s after the freeze CRITICAL.
```
- [ ] **Step 5: `infra/runbooks/order-semantics-verification.md`** — one replacement.
Replace the text in `infra/runbooks/order-semantics-verification.md`:
```text
refuses to arm while any item there is open.
```
with:
```text
refuses to arm on a version while an item there that names no image is open; an open item that names the image it binds governs that image alone, on the terms the item states, and refuses a start of it those terms do not clear.
```
- [ ] **Step 6: The census.** Its own call:
```bash
git grep -c -e 'the mint' -e 'minted' -- infra/runbooks/engine-procedures.md infra/runbooks/engine.md infra/runbooks/drills-order-path.md ':!*vault.yml' ':!*.vault' ':!*.sops.*' ':!*vault-password' ':!*vault-password.*' ':!infra/ansible/files/*_ed25519'
```
Expected, three lines counting the eight mentions that stay: `infra/runbooks/drills-order-path.md:1` (the pass's WARNING line, quoted as the executor prints it), `infra/runbooks/engine-procedures.md:5` (the ledger read's label, the equity series, the reconciliation-position rule, and the fixture minter twice) and `infra/runbooks/engine.md:2` (the reconciliation-position rule, and the pass's CRITICAL line's own words). The census is these three pages' alone; the spec's D15 says why the wider one is dropped.
- [ ] **Step 7: The gate, then stage.** `uv run pre-commit run -a` until clean; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/retain-unresolved add infra/runbooks/engine-procedures.md infra/runbooks/engine.md infra/runbooks/drills-order-path.md infra/runbooks/order-semantics-verification.md
```
- [ ] **Step 8: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests --direct infra/runbooks/engine-procedures.md infra/runbooks/engine.md infra/runbooks/drills-order-path.md infra/runbooks/order-semantics-verification.md 2>.tmp/implementer/consumers11.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task11-tests.txt; uv run pytest $T tests/test_internal_terms_not_operator_visible.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 9: Commit.** The message, written to `.tmp/implementer/task11-msg.txt`: a subject `docs(runbooks): the pages that described the minted terminal describe the undone cancel and the retained submission`; a body saying which four pages changed, that the census's eight remaining mentions are other things, and the three replacements that are not the mint's, the gate's two statements and the drill's step 4; then the Step 8 command with its file list from `.tmp/implementer/task11-tests.txt`, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
### Task 12: A rollback across the recovery policy goes by one of two routes (spec D12, owner's)
**Files:** `infra/runbooks/engine-procedures.md`, `docs/reference/fleet-pins.md`.
*Owner's choice (D12), the recommendation taken; its carriers are listed in Global Constraints, under the owner's choices.* The two routes sit beside the restart step they run under, and the pins page points at them. The page adds no command: the first route's three reads are of the deploy log, of the page's own ledger read and of Kraken's open and closed orders on the workstation, two commands the page already names, and the second route is the prefix-wide procedure as it stands.
- [ ] **Step 1: Load `zcrypto-refine-rules`.** `infra/runbooks/engine-procedures.md` is a top-level runbook page and `docs/reference/fleet-pins.md` is read whole by the guidance guard.
- [ ] **Step 2: `infra/runbooks/engine-procedures.md`** — one replacement.
Replace the text in `infra/runbooks/engine-procedures.md`:
```text
<a name="rung-3-pause"></a>
```
with:
```text
<a name="engine-rollback-across-the-recovery-policy"></a>

**A rollback from an image that states `RETAIN_UNRESOLVED` to one that states `RESOLVE_LOCALLY` goes by one of two routes, each on reads of state and neither on the log.** The newer image can leave in the store what the older executor reads wrongly: a submission the library retained unresolved, or an open copy of an order Kraken closed more than 720 minutes before the start, on which the older image pages falsely or drafts nothing; an open copy closed inside the 720 minutes the older image's own start heals. The tree has no read an operator can run of the store's in-flight orders or of its `EXTERNAL` copies; the boot line names the engine's own open orders at each start. So a line of the engine's about such a shape, found in Loki, the unit's journal or the container's log, is shown to the owner as evidence of it, and a line not found is evidence of nothing and admits no rollback.

**In the gap of the newer image's own converge, after [drill F2](drills-order-path.md#drill-f2)'s rung-3 form has failed or with that gap running out before the second clear**, the rollback goes where three reads hold. No boundary has passed since this converge's start, the `at` of the `window` in its row of `docs/reference/deploy-log.jsonl`, in epoch seconds, by the clock. This page's ledger read, its `HOURS` reaching back past this converge's start until it reads a record, prints no `order` line whose id, `O-<date>-<time>-…`, carries a time later than that start, or the drill's order's alone, its `kraken` field a txid and not `-`. On the workstation `kraken open-orders -o json` lists nothing and `kraken closed-orders -o json` shows no order closed since this converge's start, or that txid alone, `canceled` with `vol_exec` 0. Then the newer image has placed no order, or the drill's alone, taken at Kraken and closed there unfilled; nothing rests at Kraken; and a copy of the drill's order the store still holds open is one the older image's start heals. The rollback is the rollout skill's engine converge on the digest `docs/reference/fleet-pins.md` held before the roll, inside the gap, under this step's reads; [the drill's rung-3 form](drills-order-path.md#drill-f2) says what the gap must still hold for it. A read that does not hold — a second such `order` line, a `-` in the drill's, an order open at Kraken, the drill's order filled, another order closed since this converge's start — takes the rollback to the second route.

**Outside that gap, or with one of the three reads not holding, a rollback across the policy takes the owner's word and a cleared store**: [the prefix-wide form](#engine-clear-stored-account-prefix-wide), which its step 1 admits on Kraken flat. With the account not flat there is no rollback: the newer image stays and is fixed forward.

<a name="rung-3-pause"></a>
```
- [ ] **Step 3: `docs/reference/fleet-pins.md`** — one replacement.
Replace the text in `docs/reference/fleet-pins.md`:
```text
Such a roll back is weighed against those days, the owner's call.
```
with:
```text
Such a roll back is weighed against those days, the owner's call.
- An engine image that states `RETAIN_UNRESOLVED` can leave in the store a submission retained unresolved, or an open copy of an order Kraken closed more than 720 minutes before a start, on which an image stating `RESOLVE_LOCALLY` pages falsely or drafts nothing. A rollback across that line goes by one of the two routes at [`engine-procedures.md#engine-rollback-across-the-recovery-policy`](../../infra/runbooks/engine-procedures.md#engine-rollback-across-the-recovery-policy): in the newer image's own converge gap on three reads of state, and otherwise on the owner's word onto a cleared store.
```
- [ ] **Step 4: The gate, then stage.** `uv run pre-commit run -a` until clean; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/retain-unresolved add infra/runbooks/engine-procedures.md docs/reference/fleet-pins.md
```
- [ ] **Step 5: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests --direct infra/runbooks/engine-procedures.md docs/reference/fleet-pins.md 2>.tmp/implementer/consumers12.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task12-tests.txt; uv run pytest $T tests/test_internal_terms_not_operator_visible.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 6: Commit.** The message, written to `.tmp/implementer/task12-msg.txt`: a subject `docs(runbooks): a rollback across the recovery policy goes by one of two routes`; a body saying where the routes live, the three reads that admit the same-gap one, and that the other takes the owner's word and a cleared store or does not go; then the Step 5 command with its file list from `.tmp/implementer/task12-tests.txt`, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
### Task 13: Drill F2's rung-3 form is the venue read, and the record's item gates the image (spec D13, D14, owner's)
**Files:** `infra/runbooks/drills-order-path.md`, `docs/reference/adapter-verification/2.0.0rc11.dev20261201.md`.
*Owner's choices, each recommendation taken: the read's instrument (D13), its place in the converge's own gap and what it gates, and no re-run of the six-probe pass (D14). Which replacement a different ruling amends is listed in Global Constraints, under the owner's choices, the drill paragraph's same-gap rollback, which is D12's, among them.* The item opens here and is discharged by the fleet's read, never by this branch; the record's section lead gains the gate's sentence in the same commit, the one Task 11 gave pre-probe step 3, and the record's line on the policy under *What the bump changed under the engine* goes to the past tense, the flip made and `T0232` resolved (spec D15).
- [ ] **Step 1: Load `zcrypto-refine-rules`.** `infra/runbooks/drills-order-path.md` is a top-level runbook page.
- [ ] **Step 2: `infra/runbooks/drills-order-path.md`** — one replacement.
Replace the text in `infra/runbooks/drills-order-path.md`:
```text
A fill during the cut is the book's, and the re-read pass's holdings read takes it in.
```
with:
```text
A fill during the cut is the book's, and the re-read pass's holdings read takes it in.

**The first engine image that states `RETAIN_UNRESOLVED` takes this form as its venue read, inside the gap of its own converge**, the open item under *Owed checks not discharged by this pass* in `docs/reference/adapter-verification/2.0.0rc11.dev20261201.md`. One gap carries, in order: [`engine-procedures.md#rung-3-after-a-restart`](engine-procedures.md#rung-3-after-a-restart) item 1's reads and the converge of the new digest; the boot's reads and the hold cleared for the drill's window; the cut, held to the freeze CRITICAL, and the reconnect; the restart the cut owes, under the same step; and, on a pass, the hold cleared again, the drill's passing readings being what that step's item 5 takes for the record's item at this one restart, where the item still reads OPEN and its rewrite follows in a pull request of its own, opened that day; the whole sequence is done before the gap closes 15 minutes ahead of the next boundary. It starts where two hours of the gap remain and no cache slot falls inside them, clear of Kraken's windows by the feeds read whole at planning and again immediately before. The readings that pass, in order: no line `REJECTED by the venue (INFLIGHT_TIMEOUT)` and no `OrderCanceled was reconciled` for the plan's order; the intent stranded at CRITICAL by `OrderCancelRejected was reconciled, not received -- the venue never answered` about 31 s after the row's `OrderPendingCancel`, or by the ack deadline's `no venue answer within 30s of the cancelling`; the row `ambiguous`, its events carrying the flagged `OrderCancelRejected` where the first sentence fired; after `Reconnect succeeded`, `re-cancelled <id> (Kraken <txid>) -- it rested at Kraken (ACCEPTED) after a cancel this engine could not get answered; its row reads canceled`; the row's next event an unflagged `OrderCanceled`; Kraken's closed orders showing the order `canceled` with `vol_exec` 0, and its open orders empty; `the execution watchdog's freeze lifted`; then, at the restart the cut owes, a stop that logs neither `Submission recovery incomplete` nor `unhandled exception`, and a boot whose `cache restore: N order(s)` counts no order of the drill's, with no `stale open copy` line naming it. A reading that fails: one of those lines absent or its opposite present; the order open at Kraken, or the freeze standing, three ticks after the later of `Reconnect succeeded` and the library's `OrderCancelRejected(…, reason='INFLIGHT_TIMEOUT', …)` line that ends the freeze's own cancel of the order, about 31 s after the freeze CRITICAL where the intent stranded before it; or the plan's order filled. On a fail, or with the gap running out before the second clear, the rollback to the previous digest in the same gap is the first route of [`engine-procedures.md#engine-rollback-across-the-recovery-policy`](engine-procedures.md#engine-rollback-across-the-recovery-policy), on its three reads, and its second where one does not hold. It is taken while the gap still holds its three reads, the restart step's item 1 reads, the converge of the previous digest, that image's boot reads and its clear; a hold or a pause across the boundary instead, which is what is left past that point, costs the week and is the owner's to choose. A pass is this drill's entry in `docs/reference/drill-log.md` and the owed item rewritten DISCHARGED with the entry's date, the two in one pull request opened the day of the pass and apart from the week's records, and both restarts in `docs/reference/rung3/days.md`. What this read does not show stays in the record's *For the next pin*.
```
- [ ] **Step 3: `docs/reference/adapter-verification/2.0.0rc11.dev20261201.md`** — 4 replacements, in this order.
Replace the text in `docs/reference/adapter-verification/2.0.0rc11.dev20261201.md`:
```text
on a flat account with no fill in the 720-minute lookback.
```
with:
```text
on a flat account with no fill in the 720-minute lookback.
- **OPEN — the retained shapes read on the venue.** It binds an engine image that states `RETAIN_UNRESOLVED` in `cli/engine/node.py`'s `_exec_engine_config`; the image on `d34de5d5804b` states `RESOLVE_LOCALLY` on this same wheel, is not bound, and arms as it did. On a bound image the hold is cleared for drill F2's attended window and, on that drill's pass, once more after the restart the cut owes, in the same gap. This item's rewrite to DISCHARGED lands with the drill's entry in a pull request of their own, opened the day of the pass; a start of a bound image between the pass and that merge is cleared on the owner's word against the pass's readings in that open pull request, and no other start of a bound image is cleared while this item reads OPEN. The *Rung-3 form* of `infra/runbooks/drills-order-path.md#drill-f2` names the sequence inside the converge's own gap and the readings that pass. The attended six-probe pass is not re-run for the harness's policy, which this record's probes read no timeout under.
```
Replace the text in `docs/reference/adapter-verification/2.0.0rc11.dev20261201.md`:
```text
- **The submission recovery policy.** This wheel's default is `RETAIN_UNRESOLVED`; the engine states `RESOLVE_LOCALLY`. Adopting it is `T0232`, its findings the executor's read at `0bc0c210c0`.
```
with:
```text
- **The submission recovery policy — moved.** The engine states `RETAIN_UNRESOLVED`, this wheel's default, from the image the open item above binds; the image on `d34de5d5804b` states `RESOLVE_LOCALLY`. Three shapes the venue read of that item does not show, each unread on this wheel: the shape of Kraken's `canceled` frame for an `EXTERNAL` order, which the next start that adopts a resting order reads at its WARNING; Kraken's answer to a cancel by txid of an order already closed; and Kraken's answer to a cancel by `cl_ord_id` of an order it never took.
```
Replace the text in `docs/reference/adapter-verification/2.0.0rc11.dev20261201.md`:
```text
pre-probe step 3 refuses to arm on a version whose record still carries an open item here. Discharge an item
```
with:
```text
pre-probe step 3 refuses to arm on a version whose record still carries an open item here that names no image; an open item that names the image it binds governs that image alone, on the terms the item states, and refuses a start of it those terms do not clear. Discharge an item
```
Replace the text in `docs/reference/adapter-verification/2.0.0rc11.dev20261201.md`:
```text
the engine and the harness state `RESOLVE_LOCALLY`, on the owner's ruling of 2026-12-01 (16:52:44Z), verbatim "RESOLVE_LOCALLY now, RETAIN later (Recommended)" — `T0232` carries the adoption.
```
with:
```text
the engine and the harness stated `RESOLVE_LOCALLY`, on the owner's ruling of 2026-12-01 (16:52:44Z), verbatim "RESOLVE_LOCALLY now, RETAIN later (Recommended)", until the flip that the engine image the open item below binds carries — `T0232`, resolved, carried the adoption.
```
- [ ] **Step 4: The gate, then stage.** `uv run pre-commit run -a` until clean; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/retain-unresolved add infra/runbooks/drills-order-path.md docs/reference/adapter-verification/2.0.0rc11.dev20261201.md
```
- [ ] **Step 5: The test command over the staged tree.** Neither file has a direct reader, `infra/scripts/consumers.sh --tests --direct` listing none for either, so the command names the two guards that walk a runbook page. Its own call:
```bash
uv run pytest tests/test_guidance_guard.py tests/test_internal_terms_not_operator_visible.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 6: Commit.** The message, written to `.tmp/implementer/task13-msg.txt`: a subject `docs(runbooks): drill F2's rung-3 form is the retained shapes' venue read, an open item in the rc11 record gating the image`; a body saying the form's sequence and readings, the item's binding to an image stating RETAIN_UNRESOLVED, the next-pin item's three unread shapes, and the record's line on the policy in the past tense; then the Step 5 command, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
### Task 14: `T0232` resolved and archived (spec D14, D15)
**Files:** `docs/open-topics/T0232-retain-unresolved-submission-recovery.md` moved to `docs/open-topics/archive/T0232-retain-unresolved-submission-recovery.md`, `docs/open-topics/README.md`.
The topic's three next steps are this branch's Tasks 1 to 13, the converge and its read being the fleet's (spec D14), so it closes here. Its `## Resolution` names what disposed of it and what the spec's readings corrected in its findings.
- [ ] **Step 1: Load `topic-ops`**, and read its *Closing a topic* and *Index sync*.
- [ ] **Step 2: The move.** Its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/retain-unresolved mv docs/open-topics/T0232-retain-unresolved-submission-recovery.md docs/open-topics/archive/
```
- [ ] **Step 3: `docs/open-topics/archive/T0232-retain-unresolved-submission-recovery.md`** — two replacements, in this order: the front matter loses its trigger, and the next steps give way to the resolution.
Replace in `docs/open-topics/archive/T0232-retain-unresolved-submission-recovery.md`:
```text
status: open
ripe_when: 'a milestone: rung 3''s go/no-go decided, `engine-rung-3` step 9; check: `grep -c -i -E "rung 3.s go/no-go.*\(Decision:" docs/research/14.phase6-decisions.md` prints at least 1'
```
with:
```text
status: resolved
```
Replace in `docs/open-topics/archive/T0232-retain-unresolved-submission-recovery.md`:
```text
## Suggested next steps

- A spec and plan through `zcrypto-plan-review`, from these findings re-read at the then pin: the executor reads a flagged `OrderCancelRejected` / `OrderModifyRejected` as its own timeout (row `ambiguous`, flag recorded, re-read armed) in `_on_order_event`, `_venue_terminal_state` and `_on_detached_event`; `_minted_terminal` and `_cached_order` admit an open order carrying one; an acknowledgement deadline in `resting` while no venue order id has arrived; `_nothing_in_flight` disregards a retained order older than the exhaustion bound; `command.py`'s comment and a decision on the shutdown raise; the stubbed tests re-pinned to the retained shapes, each new guard proven by `infra/scripts/mutate-probe.sh`.
- The flip: `node.py` and `infra/scripts/kraken-order-semantics-probe.py` state `RETAIN_UNRESOLVED`, and `tests/test_engine_node.py`'s stand-in row follows.
- The live read, inside an inter-cycle gap in a clear Kraken window: hand-place a far-from-market limit on a basket pair in Kraken Pro, restart the engine, and read at about 31 s after the startup pass's cancel that the engine logs a WARNING (no CRITICAL), the ledger row goes `ambiguous` then settles by the re-read pass, and Kraken Pro → Orders → Open shows nothing open.
```
with:
```text
## Resolution

Resolved by spec `docs/specs/00174-retain-unresolved-recovery-design.md` and plan `docs/plans/00174-retain-unresolved-recovery.md`, the commits of `feat/00174-retain-unresolved-recovery` after `d4ea2731b`: the executor reads the retained shapes, `engine run` ends cleanly on the library's raise at a stop beside an unresolved submission, `cli/engine/node.py` and `infra/scripts/kraken-order-semantics-probe.py` state `RETAIN_UNRESOLVED`, and six loopback cases in `tests/test_cache_restart.py` drive the wheel's own timeout. The converge of an image carrying the flip and its venue read are the fleet's: the open item under *Owed checks not discharged by this pass* in `docs/reference/adapter-verification/2.0.0rc11.dev20261201.md` gates that image, and the *Rung-3 form* of `infra/runbooks/drills-order-path.md#drill-f2` is the read.

What the spec's readings of 2026-12-02 on the installed wheel corrected in the findings above:

- B4's "until a restart" understated it: a retained submission is restored SUBMITTED and in flight by every later process, so no restart clears it, and a cancel by its client order id is what ends it.
- A Python strategy cannot receive `SubmissionRecoveryExhausted`: the subscription call returns, the handler is never called, and the library logs `received non-PyMessage type` at each exhaustion. The acknowledgement deadline is an age on the executor's clock.
- Whether the venue's cancel acknowledgement reaches an `EXTERNAL` order depends on the frame's fields: a `canceled` frame carrying `symbol`, `side`, `order_type`, `order_qty` and `limit_price` is applied as a flagged terminal, and one without them is not applied, the cancel timing out. Which frame Kraken sends is unread, an item of the record's *For the next pin*.
- The flagged rejection reaches the strategy and the `EXTERNAL` observer, 30.1 to 31.9 s after the cancel; an exhausted submission's lines land 30.6 to 30.8 s after `OrderSubmitted`.
- Not in the findings: Kraken's refusal of a cancel is not applied to an `EXTERNAL` order under either policy, and the order then stays in flight; an `AddOrder` refusal the adapter calls ambiguous is retained as a lost frame is; and a cancel sent from inside the acceptance's own dispatch draws flagged `OrderAccepted` events while it is out.
- The suggested live read could not pass as written: a hand-placed order has no ledger row, so no executor line or row marks its timeout under either policy. Drill F2's rung-3 form, the plan's own order through a cut, replaced it.
- `_minted_terminal` was left as it was: a separate predicate, `_cancel_unanswered`, admits the re-opened order to the re-read pass, and `_cached_order` withholds its copy inside the pass alone.
```
- [ ] **Step 4: The index.** Its own call:
```bash
uv run python infra/scripts/topics-index.py
```
Expected: no output; `docs/open-topics/README.md` then lists `T0232` under `## Resolved`, its link at the archived path.
- [ ] **Step 5: The gate, then stage.** `uv run pre-commit run -a` until clean; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/retain-unresolved add docs/open-topics/README.md docs/open-topics/archive/T0232-retain-unresolved-submission-recovery.md
```
- [ ] **Step 6: The test command over the staged tree.** Its own call:
```bash
T="$(infra/scripts/consumers.sh --tests --direct docs/open-topics/README.md docs/open-topics/archive/T0232-retain-unresolved-submission-recovery.md 2>.tmp/implementer/consumers14.err | grep -v '^#' | grep -v '^$' | grep -v test_grafana_push_sh | sort -u | tr '\n' ' ' | sed 's/ *$//')"; [ -n "$T" ] || exit 1; echo "$T" > .tmp/implementer/task14-tests.txt; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 8
```
Expected: a result line with `passed` and no `failed` or `error`.
- [ ] **Step 7: Commit.** The message, written to `.tmp/implementer/task14-msg.txt`: a subject `docs(open-topics): T0232 resolved — the engine adopts RETAIN_UNRESOLVED, archived`; a body saying that the topic closes with this branch, the converge and its venue read being the fleet's under the record's open item; then the Step 6 command with its file list from `.tmp/implementer/task14-tests.txt`, in a code span, and its result line; then the two trailers the session gives. Commit, its own call.
### Task 15: The `[00174]` entries in the decisions log
**Files:** `docs/research/14.phase6-decisions.md`.
Six entries: the timing ruling of 2026-12-02 with its three options as the coordinator put them to the owner that day, and one for each of the five choices the spec marks *owner's* — the stop (D8), the rollback (D12), the read's instrument (D13), its place and gate (D14), and the six-probe pass (D14). The first carries the owner's answer, read from the spec. Each of the other five carries two slots, `{{STAMP-…}}` and `{{ANSWER-…}}`, for the owner's stamp and verbatim answer, which the coordinator supplies; `{{LOGGED}}` is the day `date -u +%F` prints when the entry is written.
- [ ] **Step 1: Load `iteration-closeout`**, whose form the entries below follow.
- [ ] **Step 2: The answers.** For each of the five slotted entries, the stamp and the verbatim answer are pasted from the coordinator's message into its two slots. An entry whose pair has not been supplied stops the task there, reported to the coordinator: no entry is committed with a slot in it, and none is filled from the recommendation. An answer that takes another option moves `**Taken** (owner, …), verbatim "…"` to that option's line and the entry's `(Decision: N)` with it, and each carrier of the choice is the coordinator's to amend first, as Global Constraints lists them under the owner's choices.
- [ ] **Step 3: The entries.** Append to `docs/research/14.phase6-decisions.md`, after one blank line:
```text
[00174] When is `T0232`, the adoption of `RETAIN_UNRESOLVED`, done: after rung 3's go/no-go, as `[00172]` parked it, or inside rung 3? (Decision: 3)
  Asked on 2026-12-02 as three options, the engine live on Kraken, armed, in rung 3.
  1. **Keep it as is** — everything after rung 3's go/no-go, whose earliest read is 2026-12-21, paired with the nautilus 2.0.0 final bump, since the findings are re-read at whatever version is then pinned. The coordinator's recommendation.
  2. **Split it** — the executor rework built now and merged with `RESOLVE_LOCALLY` still stated, the flip and the live read after the go/no-go, the topic `partial`; most of the rework dormant under the current policy, the acknowledgement deadline (B3) the exception, live at the next engine converge.
  3. **All of it now, the flip and the live read included, inside rung 3** — it changes the scored engine's failure handling mid-evaluation and takes the owner's explicit word. **Taken** (owner, 2026-12-02 16:42:19Z), verbatim "Option 3, resolve the topic in full now. please use Fable for spec and plan authoring, all the other dispatches on Opus", against the coordinator's recommendation of 1; it lifts the topic's milestone (spec 00174, *The owner's word*).
  Logged {{LOGGED}} on feat/00174-retain-unresolved-recovery.

[00174] What does `engine run` do when the library raises `Submission recovery incomplete at shutdown` out of a stop that completed beside a submission the venue never answered? (Decision: 1)
  Asked: under `RETAIN_UNRESOLVED` the raise leaves `node.run()` after the node has stopped and written its store, and uncaught it reaches `cli/__main__.py`'s `unhandled exception -- aborting` at ERROR, a page on a stop that went as intended (spec 00174 D8).
  1. **Catch that one raise by its message's opening words, log it with its ids at WARNING, and end as a clean stop**, every other raise leaving as before. **Taken** (owner, {{STAMP-D8}}), verbatim "{{ANSWER-D8}}".
  2. **Let it escape** — one paging ERROR line and exit 1 at each such stop, the supervisor restarting as after a failure.
  Logged {{LOGGED}} on feat/00174-retain-unresolved-recovery.

[00174] How is the engine rolled back from an image that states `RETAIN_UNRESOLVED`, whose store may hold a retained shape? (Decision: 1)
  Asked: the previous image is the same wheel stating `RESOLVE_LOCALLY`; on a store holding a retained submission, or a stale open copy Kraken closed more than 720 minutes before the start, its executor drafts nothing or pages twice (spec 00174 D12).
  1. **By one of two routes, each on reads of state and neither on the log**: in the newer image's own converge gap after a failed drill F2 or with that gap running out, where no boundary has passed since this converge's start, the ledger read, reaching back past that start until it reads a record, shows no row later than it, or the drill's order's alone with its Kraken txid, and Kraken's open orders read empty with no order closed since then, or that order alone, cancelled unfilled; otherwise on the owner's word onto a store cleared by the prefix-wide procedure, which Kraken flat admits, and with the account not flat no rollback, the newer image held and fixed forward. **Taken** (owner, {{STAMP-D12}}), verbatim "{{ANSWER-D12}}".
  2. **The prefix-wide clear before each such rollback, the same-gap one included** — one route, at the cost of a flat book's procedure each time.
  3. **Hold the newer image and fix forward in each case** — no rollback route across the policy at all.
  Logged {{LOGGED}} on feat/00174-retain-unresolved-recovery.

[00174] Which live read shows the retained shapes on the venue? (Decision: 1)
  Asked: `T0232` suggested a hand-placed far limit, a restart, and a WARNING beside a row that goes `ambiguous` and settles; a hand-placed order has no ledger row, so neither executor logs a line or writes a row for its timeout (spec 00174 D13).
  1. **Drill F2's rung-3 form on the image carrying the flip**: the owner's `rest-hold` plan rests one far limit, the engine container's network is cut to the freeze and reconnected, the plan's own order going through a cancel Kraken cannot answer. **Taken** (owner, {{STAMP-D13}}), verbatim "{{ANSWER-D13}}".
  2. **The hand-placed read, as a rider or instead** — lighter, and unable to tell the reworked executor from the unreworked one.
  Logged {{LOGGED}} on feat/00174-retain-unresolved-recovery.

[00174] Where does that read sit in the rollout, and what does it gate? (Decision: 1)
  Asked: every start latches the hold, a boundary under it is below `full`, and the read needs a restart after it (spec 00174 D14).
  1. **Inside the converge's own gap, gating the image staying**: the converge, the boot's reads, the hold cleared for the drill's window, F2, the restart the cut owes and, on a pass, the hold cleared a second time before the gap closes, the item's rewrite to DISCHARGED and the drill's entry landing in a pull request of their own opened that day; on a fail, or with the gap running out, the rollback in the same gap on its three reads, taken while the gap still holds its three reads, the restart step's item 1 reads, the converge of the previous digest, that image's boot reads and its clear, and past that point a hold or a pause; an open item in `docs/reference/adapter-verification/2.0.0rc11.dev20261201.md` binds an image stating `RETAIN_UNRESOLVED`, the gate's three statements each sending an item that names the image it binds to that item's own terms: a start between the pass and that merge is cleared on the owner's word against the pass's readings, and no other start of such an image is cleared while it reads OPEN. The gap is chosen off Monday 2026-12-07, the weekly read's day, and off Kraken's window of 2026-12-08 10:00–12:00Z. **Taken** (owner, {{STAMP-D14-PLACE}}), verbatim "{{ANSWER-D14-PLACE}}".
  2. **A hold or a pause across the boundary on a fail**, in place of the same-gap rollback — it costs the week's score.
  3. **The read in a later gap than the converge's** — the image runs boundaries before its read, each restart finding the item open and the hold standing.
  Logged {{LOGGED}} on feat/00174-retain-unresolved-recovery.

[00174] Is the attended six-probe pass re-run for the harness's flip to `RETAIN_UNRESOLVED`? (Decision: 1)
  Asked: `infra/scripts/kraken-order-semantics-probe.py` states the engine's policy, held to it by `tests/test_order_semantics_probe.py`, so the harness flips with the engine (spec 00174 D14).
  1. **Not re-run**: the record binds to the wheel's version and names no timeout reading, so the policy changed nothing that pass read. **Taken** (owner, {{STAMP-D14-PROBES}}), verbatim "{{ANSWER-D14-PROBES}}".
  2. **Re-run the six probes on the flipped harness** — an attended venue pass for a policy none of its probes exercises.
  Logged {{LOGGED}} on feat/00174-retain-unresolved-recovery.
```
- [ ] **Step 4: No slot is left.** Its own call:
```bash
grep -c -E '\{\{(LOGGED|STAMP|ANSWER)' docs/research/14.phase6-decisions.md
```
Expected: `0`.
- [ ] **Step 5: The gate, then stage.** `uv run pre-commit run -a` until clean; then, its own call:
```bash
git -C /home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/retain-unresolved add docs/research/14.phase6-decisions.md
```
- [ ] **Step 6: The reader listing.** Its own call:
```bash
infra/scripts/consumers.sh --tests --direct docs/research/14.phase6-decisions.md 2>.tmp/implementer/consumers15.err; tail -n 1 .tmp/implementer/consumers15.err
```
Expected: `consumers: --tests found no test file for docs/research/14.phase6-decisions.md`.
- [ ] **Step 7: Commit.** The message, written to `.tmp/implementer/task15-msg.txt`: a subject `docs(research): the [00174] entries — the timing ruling and the owner's five choices on the order path`; a body naming the six entries and whose words each carries; then the Step 6 command, in a code span, and the line it printed; then the two trailers the session gives. Commit, its own call.
