# Rung 3's tracking measure scores each cycle against Kraken's book, as the next boundary's draft record journals it Implementation Plan
> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
**Goal:** The engine's weekly tracking-error trip and `zcrypto engine tracking-report` score each cycle against Kraken's book at the next boundary, each leg's `held_qty` in that boundary's draft record, through one reader, and no stage carries the Cache's `held` into a score.
**Architecture:** `cli/engine/accumledger.py` gains `venue_books`, the one reader of Kraken's book from the draft records (spec D1, D2); `tracking.realized_drift` scores the books it is handed and `CycleStages` loses its `held` (D2); `_score_closed_week` reads the books of the 42 boundaries after the week's first and refuses a week one of them lacks (D3); `tracking-report` reads the book after each of its window's records the same way and drops `_journaled_books` (D2, D3); the cycle record's `held` keeps its field and its comment names the Cache (D4). The procedures page says what the measure reads (Task 2); the decisions log takes four `[00171]` entries and T0018's spec table a `00171` row owing what follows the merge (Task 3); the W47 and W48 re-read and the engine converge follow the merge (Task 4, spec D5, D6).
**Tech Stack:** Python 3.14, pytest, `infra/scripts/mutate-probe.sh`.
**Spec:** `docs/specs/00171-tracking-venue-book-design.md`
**Tier** — `uv run python infra/scripts/tier.py --paths cli/engine/accumledger.py cli/engine/command.py cli/engine/cycle.py cli/engine/executor.py cli/engine/feeders.py cli/engine/journal.py cli/engine/tracking.py tests/engine_executor_builders.py tests/test_engine_accumledger.py tests/test_engine_cycle.py tests/test_engine_executor_boundary.py tests/test_engine_executor_kill.py tests/test_engine_feeders.py tests/test_engine_journal_readers.py tests/test_engine_tracking.py infra/runbooks/engine-procedures.md docs/research/14.phase6-decisions.md docs/open-topics/T0018-phase6-build-sequence.md`, run at `e03c557c0`:
```
tier: full
full cli/engine/accumledger.py — under cli/engine/, read as a non-prose change
full cli/engine/command.py — under cli/engine/, read as a non-prose change
full cli/engine/cycle.py — under cli/engine/, read as a non-prose change
full cli/engine/executor.py — under cli/engine/, read as a non-prose change
full cli/engine/feeders.py — under cli/engine/, read as a non-prose change
full cli/engine/journal.py — under cli/engine/, read as a non-prose change
full cli/engine/tracking.py — under cli/engine/, read as a non-prose change
full tests/engine_executor_builders.py — a test helper importing cli.config, read as a non-prose change
full tests/test_engine_accumledger.py — a test importing cli.engine.accumledger, read as a non-prose change
full tests/test_engine_cycle.py — a test importing cli.config, read as a non-prose change
full tests/test_engine_executor_boundary.py — a test importing cli.engine.accumledger, read as a non-prose change
full tests/test_engine_executor_kill.py — a test importing cli.engine.accumledger, read as a non-prose change
full tests/test_engine_feeders.py — a test importing cli.config, read as a non-prose change
full tests/test_engine_tracking.py — a test importing cli.config, read as a non-prose change
```
**Where the figures were measured.** The figures below are the plan's scratch runs, not verdicts it guarantees: Task 1's implementer runs Step 3 and every arm on its own tree, and an arm that prints anything but `KILLED` stops the task (Step 5). Every figure was measured with this file's fences applied, by a script that reads them from it, to a detached scratch worktree at `e03c557c0` — the branch after `develop`'s merge, which brought PR #917's split of `tests/test_engine_executor.py` into behaviour files over `tests/engine_executor_builders.py` — under the branch worktree's `.tmp/` (never pushed, removed before this plan's commit), each left fence of a replacement matching once where its step places it, each task's command run with that tree's own `uv run` and each task committed there through the commit-msg hooks by the message form below: Task 1's run read `3917 passed, 15 skipped, 4 warnings in 77.95s (0:01:17)`, Task 2's `2586 passed in 25.99s` and Task 3's `1216 passed in 2.24s`, and `message-result-line` admitted the three commits and Task 1's verdicts; every `grep -c` row printed `1` on Task 1's committed tree; each of the twelve arms printed `mutate-probe: KILLED (control proven, tree restored byte-identically)`; and the three tasks left the tree `9bf6351b801d44d57b58796b6f66c7bb4807ef07`. In the same worktree, `e03c557c0`'s `cli/` checked out over the three tasks' commits, Task 1's `tests/test_engine_executor_kill.py`, `tests/test_engine_executor_boundary.py` and `tests/test_engine_tracking.py`, with its `tests/engine_executor_builders.py`, over that revision's code read `8 failed, 213 passed, 3 skipped, 5 errors in 10.04s` under `-n 4`, every failure and error one of the cases Task 1 changes or adds; there the trip's fixture week with the drills' two lots in the Cache read 392.5 bps and tripped, where Task 1's code reads 46.4. A run's duration is the implementer's own; the counts are what each Expected line holds.
## Global Constraints
- The spec, `docs/specs/00171-tracking-venue-book-design.md`, is the authority, and a task that names one of its decisions reads it there; where it is silent this plan rules, in *Rulings where the spec is silent*.
- The worktree is `/home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/tracking-venue-book` (branch `feat/tracking-venue-book`); every command runs with it as the working directory, and git takes `-C` that path. The main checkout is live.
- No implementer task (Tasks 1–3) converges, builds an image, pushes, pulls or calls an endpoint, and none reads `/mnt/zhao-crypto/`, the engine host or a Kraken account export: the spec's *The measured basis* is the real-data reading, the cases below the proof. No task runs `infra/scripts/grafana-push.sh`, `infra/scripts/grafana-query.py`, `infra/scripts/host-run.sh`, `infra/ansible/scripts/converge.sh` or `tests/test_grafana_push_sh.py`. No task touches `.claude/`. Task 4 is the coordinator's and the owner's, after the merge, and no implementer runs it.
- Before Task 1's first command, `mkdir -p .tmp/implementer .local/tracking-venue-book`, its own call: every pytest run takes `--basetemp=.tmp/implementer/pt`.
- **A replacement** is applied as the step gives it: the first fence after `Replace in <path>:` matches the file once, before the step, and is replaced whole by the fence after `with:`; the fences of one file apply in the order the plan gives them. `Append to the end of <path>` adds its fence after the file's last line.
- **The order of a commit:** write the task's files; the gate, `uv run pre-commit run -a`, re-run until clean, its rewrites staged; the task's test command, its own call, exactly as the task gives it, from the worktree's top level; `git -C <the worktree> add <every path the commit changes>`, its own call; then the commit, its own call, through `git -C <the worktree> commit -F - <<'EOF'`. Nothing in the worktree changes between the test run and the commit: `message-result-line` refuses a result line no run over the committed tree printed.
- **A message** says what changed, then names the test command on one line, exactly as it was run, in a code span, followed in the same paragraph by the result line it printed, pasted: `` `<the command>` — <its result line> ``. A command named but not run in that commit is written without its `uv run` launcher. Every message ends with `Co-Authored-By: Claude <actual executing model> <noreply@anthropic.com>`, the implementer's own model in place of the placeholder, and `Claude-Session: https://claude.ai/code/session_018eFiE9ZzjweN7A4N9yBCTV`. One state-changing git command per Bash call; never an amend, `--no-verify` or `git stash`.
- **Probes** (the tier is `full`): each arm Task 1 lists runs as its own call on Task 1's committed tree, through `infra/scripts/mutate-probe.sh`, exactly as the fence gives it. Before each arm, its own call, the pattern's count reads `1`: the `grep -c` line the arm's row gives. `: > .local/tracking-venue-book/probes-task-1.txt` before the arms; after each arm, its own call, `cat >> .local/tracking-venue-book/probes-task-1.txt <<'EOF'` appends three lines, pasted: the arm's id, its command as the fence gives it, and `printed: ` with the script's last line. The verdicts ride an empty commit through `git -C <the worktree> commit --allow-empty -F - <<'EOF'`, the subject Task 1 names, its body the probes file pasted whole, then the trailers; it names its probe commands inside `infra/scripts/mutate-probe.sh` lines, which `message-result-line` does not read as a named command, the verdicts being its result.
- A comment or docstring stays only where a reader would act differently without it, and is correct. The runbook page and every string literal under `cli/` carry no `spec <NNNNN>`, `D<N>`, `T<NNNN>`, `iter-<N>`, `Phase <N>` or `WP<N>` token (`tests/test_internal_terms_not_operator_visible.py`); the fences below carry none.
## Rulings where the spec is silent
- **`venue_books` gives no entry, never `None`, for a boundary without a book**, and its callers test membership; `realized_drift` already reads a missing key and `None` alike.
- **`CycleStages.held` is removed**, with `_stage`'s and `replay_stages`' copies of it and the feeders case that pinned the copy; the cycle record's `held`, its validation and its writer stay.
- **The trip reads cycle records through the week's last boundary, not the one after it**: the book after the week is the draft record's, so a cycle record missing there refuses nothing, and the refusal that named it goes.
- **`venue_books` raises `EngineJournalError` for a draft record that will not open**, converting every `OSError` but `FileNotFoundError`, the absent record that gives no entry, as `read_accum_record` converts a parse failure — no `exists()` precheck, which reads a record whose stat fails as absent — so every record it reads that will not open, read or validate is one WARNING in the trip and one abort in the report. The trip's `_undrafted`, left as `e03c557c0` has it, reads the week's own draft records first, 41 of them among `venue_books`' 42: an in-week record that exists and will not open raises its `OSError` past `_evaluate_tracking`'s `EngineError` catch, and `on_boundary` logs the evaluation's ERROR with its traceback, the tile `NOT SCORED`, as at `e03c557c0`; one whose stat fails reads as absent there and is refused by `venue_books`, one WARNING.
- **The report's abort for a draft record that will not open, read or validate** names the record, as `venue_books` words it, and adds the remedy, as `_journaled_books`' did.
- **The trip's fixture writes a draft record at every boundary**, `ok`, its legs from the book the fills leave; `cache_lots` and `venue_lots` add lots to the Cache's or to Kraken's side, and the override `book`, `None`, writes none. `_DRILL_LOTS` are the entry's two lots at 11-26 04Z.
- **The procedures page changes five sentences and adds one** — it changes the disarm step's restore note, rung 3's tracking-series bullet, the weekly read's step 2, the band's *What it means* and its retention bullet, and adds the Monday 04Z first scoring to the band's *What it means* — and adds no list item.
- **What a task writes is in the task, verbatim.** Nothing is written from a description.
## File structure
- Modify `cli/engine/accumledger.py`: `venue_books` and its import. Modify `cli/engine/tracking.py`: `realized_drift`'s book. Modify `cli/engine/feeders.py`: `CycleStages.held` and `replay_stages`' copy out. Modify `cli/engine/executor.py`: the import, `_stage`, `_score_closed_week`. Modify `cli/engine/command.py`: the import, `_journaled_books` out, the report's book. Modify `cli/engine/cycle.py`: `_narrow_held`'s docstring and the `held` comment. Modify `cli/engine/journal.py`: the validation comment on `held`.
- Modify `tests/test_engine_accumledger.py`, `tests/test_engine_tracking.py`, `tests/test_engine_feeders.py`, `tests/engine_executor_builders.py` (the trip's week fixture), `tests/test_engine_executor_kill.py` (the trip's cases), `tests/test_engine_executor_boundary.py` (the undrafted-boundary case), `tests/test_engine_journal_readers.py`, and a comment in `tests/test_engine_cycle.py`.
- Modify `infra/runbooks/engine-procedures.md` (Task 2), `docs/research/14.phase6-decisions.md` and `docs/open-topics/T0018-phase6-build-sequence.md` (Task 3).
## Review Focus
1. The Cache cannot reach a score: `CycleStages` has no `held`, `realized_drift` reads `books` alone, and `test_a_week_is_scored_against_krakens_book_and_never_the_caches` holds the incident's two lots in every cycle record's `held` to the healthy week's 46.4 bps; arm P6 hands the trip the cycle records' `held` back and the case fails.
2. The book is `held_qty` and nothing else: `test_the_venue_book_is_each_legs_held_qty_base_keyed_never_its_cache_net` and `test_the_same_lots_in_krakens_book_trip_the_week`; arm P1 reads `cache_net`.
3. A missing book refuses and never falls back: the trip's two parametrized arms, the `no-cycle` case that scores at the boundary after, and the report's `unscored_from`; arms P2, P7 and P10.
4. One reader for both callers: the trip and the report each call `venue_books`, and the report's cases move with it (P8, P9).
---
### Task 1: Both scorers read Kraken's book through one reader (spec D1–D4)
**Files:**
- Modify: `cli/engine/accumledger.py`, `cli/engine/tracking.py`, `cli/engine/feeders.py`, `cli/engine/executor.py`, `cli/engine/command.py`, `cli/engine/cycle.py`, `cli/engine/journal.py`
- Test: `tests/test_engine_accumledger.py`, `tests/test_engine_tracking.py`, `tests/test_engine_feeders.py`, `tests/engine_executor_builders.py`, `tests/test_engine_executor_kill.py`, `tests/test_engine_executor_boundary.py`, `tests/test_engine_journal_readers.py`, `tests/test_engine_cycle.py`
**Interfaces:**
- Produces: `cli.engine.accumledger.venue_books(journal_dir: Path, boundaries: Iterable[datetime]) -> dict[datetime, dict[str, float]]`, the base-keyed `held_qty` of each boundary whose draft record carries legs.
- Consumes: the draft record as `write_accum_record` writes it, unchanged.
- [ ] **Step 1: The cases.**
Replace in `tests/test_engine_accumledger.py`:
```python
import json
from datetime import datetime, timedelta, timezone

import pytest

from cli.engine.accumledger import (
    accum_record_path,
    accum_records_since,
    read_accum_record,
    validate_accum_record,
    write_accum_record,
```
with:
```python
import json
import re
from datetime import datetime, timedelta, timezone

import pytest

from cli.engine.accumledger import (
    accum_record_path,
    accum_records_since,
    read_accum_record,
    validate_accum_record,
    venue_books,
    write_accum_record,
```
Replace in `tests/test_engine_accumledger.py`:
```python
    assert with_records.output == without.output and with_records.exit_code == without.exit_code
```
with:
```python
    assert with_records.output == without.output and with_records.exit_code == without.exit_code


def test_the_venue_book_is_each_legs_held_qty_base_keyed_never_its_cache_net(tmp_path):
    doc = _ok_doc(CYCLE_TS)
    doc["legs"][0]["cache_net"] = -0.00035576
    write_accum_record(tmp_path, CYCLE_TS, doc)
    assert venue_books(tmp_path, [CYCLE_TS]) == {CYCLE_TS: {"BTC": 0.001, "ETH": 0.032, "SOL": 0.18, "XRP": 10.0}}


@pytest.mark.parametrize("status", ["no-cycle", "book-unread", "window-closed", "refused"])
def test_a_boundary_whose_draft_read_no_book_or_wrote_no_record_has_none(tmp_path, status):
    write_accum_record(tmp_path, CYCLE_TS, _no_cycle_doc(CYCLE_TS) | {"status": status})
    assert venue_books(tmp_path, [CYCLE_TS, CYCLE_TS + timedelta(hours=4)]) == {}


def test_a_refused_draft_that_drafted_its_table_carries_its_book(tmp_path):
    write_accum_record(tmp_path, CYCLE_TS, _ok_doc(CYCLE_TS) | {"status": "refused", "plan_id": None})
    assert venue_books(tmp_path, [CYCLE_TS])[CYCLE_TS]["BTC"] == 0.001


def test_a_draft_record_that_will_not_read_or_validate_raises_naming_its_path(tmp_path):
    path = accum_record_path(tmp_path, CYCLE_TS)
    path.parent.mkdir(parents=True)
    path.write_text("{not json")
    with pytest.raises(EngineJournalError, match=re.escape(f"accum record unreadable: {path}")):
        venue_books(tmp_path, [CYCLE_TS])
    path.write_text(json.dumps(_ok_doc(CYCLE_TS) | {"status": "pending"}))
    with pytest.raises(EngineJournalError, match=re.escape(f"accum record invalid: {path}: accum record 'status'")):
        venue_books(tmp_path, [CYCLE_TS])


def test_a_draft_record_that_cannot_be_opened_raises_naming_its_path(tmp_path):
    # A directory at the record's path exists and will not open: IsADirectoryError, an OSError.
    path = accum_record_path(tmp_path, CYCLE_TS)
    path.mkdir(parents=True)
    with pytest.raises(EngineJournalError, match=re.escape(f"accum record unreadable: {path}: ")):
        venue_books(tmp_path, [CYCLE_TS])


def test_a_draft_record_naming_another_boundary_than_its_path_raises(tmp_path):
    path = accum_record_path(tmp_path, CYCLE_TS)
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(_ok_doc(CYCLE_TS + timedelta(hours=4))))
    with pytest.raises(
        EngineJournalError, match=re.escape("names the boundary 2026-11-09T16:00:00+00:00, not 2026-11-09T12:00:00+00:00")
    ):
        venue_books(tmp_path, [CYCLE_TS])
```
Replace in `tests/test_engine_tracking.py`:
```python
from cli.config import load_config
from cli.engine.command import _tracking_note, _tracking_row
```
with:
```python
from cli.config import load_config
from cli.engine.accumledger import ACCUM_SCHEMA_VERSION, accum_record_path, write_accum_record
from cli.engine.command import _tracking_note, _tracking_row
```
Replace in `tests/test_engine_tracking.py`:
```python

def _stage(ts, *, weight=1.0, close=50000.0, held=None):
    # `held` is the BTC the boundary's book holds; A1 alone carries the book, so `weight=0.0` is a cycle with no
    # active sleeve.
    return CycleStages(
        cycle_ts=datetime.fromisoformat(ts),
        sleeve_positions={"B": {"BTC": 0.0}, "A1": {"BTC": weight}, "A2": {"BTC": 0.0}},
        combined={},
        capped={},
        limited={},
        final={"BTC": weight},
        multiplier=1.0,
        closes={"BTC": close},
        cap_bound=False,
        held=None if held is None else {"BTC": held},
    )
```
with:
```python

def _stage(ts, *, weight=1.0, close=50000.0):
    # A1 alone carries the book, so `weight=0.0` is a cycle with no active sleeve.
    return CycleStages(
        cycle_ts=datetime.fromisoformat(ts),
        sleeve_positions={"B": {"BTC": 0.0}, "A1": {"BTC": weight}, "A2": {"BTC": 0.0}},
        combined={},
        capped={},
        limited={},
        final={"BTC": weight},
        multiplier=1.0,
        closes={"BTC": close},
        cap_bound=False,
    )
```
Replace in `tests/test_engine_tracking.py`:
```python
    reads 0 bps against 04Z's book, where its own would read the whole NAV, 10000."""
    stages = [_stage("2026-08-31T00:00:00+00:00", held=0.0), _stage("2026-08-31T04:00:00+00:00", held=0.02)]
    out = realized_drift(stages, 1000.0, books={datetime.fromisoformat("2026-08-31T08:00:00+00:00"): {"BTC": 0.02}})
    assert [r["drift_bps"] for r in out["cycles"]] == [pytest.approx(0.0), pytest.approx(0.0)]


def test_a_cycle_whose_next_boundary_journaled_no_book_is_unscored_not_read_as_flat():
    """04Z's record journals no book -- its venue read failed -- so 00Z is not scored, where a flat read would put the
    whole NAV, 10000 bps, on it; 04Z, with no next boundary at all, is not scored either."""
    stages = [_stage("2026-08-31T00:00:00+00:00", held=0.0), _stage("2026-08-31T04:00:00+00:00")]
    out = realized_drift(stages, 1000.0)
    assert out["cycles"] == []
```
with:
```python
    reads 0 bps against 04Z's book, where its own would read the whole NAV, 10000."""
    stages = [_stage("2026-08-31T00:00:00+00:00"), _stage("2026-08-31T04:00:00+00:00")]
    books = {stages[0].cycle_ts: {"BTC": 0.0}, **_after(stages, 0.02)}
    out = realized_drift(stages, 1000.0, books=books)
    assert [r["drift_bps"] for r in out["cycles"]] == [pytest.approx(0.0), pytest.approx(0.0)]


def test_a_cycle_whose_next_boundary_journaled_no_book_is_unscored_not_read_as_flat():
    """04Z's draft journals no book -- its venue read failed -- so 00Z is not scored, where a flat read would put the
    whole NAV, 10000 bps, on it; 04Z, with no next boundary at all, is not scored either."""
    stages = [_stage("2026-08-31T00:00:00+00:00"), _stage("2026-08-31T04:00:00+00:00")]
    out = realized_drift(stages, 1000.0, books={stages[0].cycle_ts: {"BTC": 0.0}})
    assert out["cycles"] == []
```
Replace in `tests/test_engine_tracking.py`:
```python

def test_tracking_report_scores_each_cycle_against_the_book_the_next_record_journaled(tmp_path):
    # Four synthetic cycles, Friday 16Z to Saturday 04Z, the window ending on Friday, a fill at 16Z starting the series.
    # 16Z is scored against the book 20Z's record journals and 20Z against Saturday 00Z's, read past the window. Each book
    # is the target of the cycle before it, so the week reads 0 bps, where 16Z's own book, flat, reads the whole of its
    # target. Without Saturday 00Z's record 20Z is not scored, and the week carries no realized mean and names it.
    start = _SERIES_BIRTH - timedelta(hours=4)
    sliced = _synth_slice(tmp_path / "books", (2, 2, 2, 2), start=start)
    fill = _fill(at=(start + timedelta(minutes=1)).isoformat(), trade_id="T-16")
    (sliced.journal / f"{start:%Y-%m-%d}" / f"exec-{start:%H}.json").write_text(
        json.dumps(_rec([fill], cycle_ts=start.isoformat()))
    )
    argv = _tracking_argv(sliced, "--until", start.date().isoformat(), "--json")
    targets = [cycle["target_qty"] for cycle in json.loads(_invoke(sliced, argv).stdout)["floor"]["cycles"]]
    assert len(targets) == 2
    for offset, book in enumerate((dict.fromkeys(targets[0], 0.0), targets[0], targets[1])):
        at = start + timedelta(hours=4 * offset)
        path = sliced.journal / f"{at:%Y-%m-%d}" / f"cycle-{at:%H}.json"
        path.write_text(json.dumps(json.loads(path.read_text()) | {"held": book}))

    run = _invoke(sliced, argv)
    assert run.exit_code == 0, run.stdout
    (week,) = json.loads(run.stdout)["tracking"]["weeks"]
    assert (week["realized_mean_bps"], week["unscored_from"]) == (pytest.approx(0.0, abs=1e-6), None)

    after = start + timedelta(hours=8)
    (sliced.journal / f"{after:%Y-%m-%d}" / f"cycle-{after:%H}.json").unlink()
    (week,) = json.loads(_invoke(sliced, argv).stdout)["tracking"]["weeks"]
    assert (week["realized_mean_bps"], week["unscored_from"]) == (None, _SERIES_BIRTH.isoformat())


def test_tracking_report_aborts_on_an_unreadable_record_past_the_window_naming_it(tmp_path):
    # Two synthetic cycles, Friday 16Z and 20Z, the window ending on Friday, and Saturday 00Z's record past it corrupt.
    start = _SERIES_BIRTH - timedelta(hours=4)
    sliced = _synth_slice(tmp_path / "corrupt", (2, 2), start=start)
    after = start + timedelta(hours=8)
    path = sliced.journal / f"{after:%Y-%m-%d}" / f"cycle-{after:%H}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("not json")

    run = _invoke(sliced, _tracking_argv(sliced, "--until", start.date().isoformat()))

    assert run.exit_code == 1
    assert f"unreadable cycle record {path}: invalid journal JSON" in run.stdout
    assert "it journals the book the window's last cycle traded to" in run.stdout


def test_tracking_report_notes_a_week_whose_record_past_it_journals_no_book(tmp_path):
    # Next Monday's record, the 43rd and past the window, keeps the fixture's `held=None` and the week's 42 a flat book, so
    # the week's last cycle is the first it cannot score.
    sliced = _synth_slice(tmp_path / "week", (2,) * 43, start=_SYNTH_WEEK_START)
    last = _SYNTH_WEEK_START + timedelta(days=7) - timedelta(hours=4)
    for offset in range(42):
        at = _SYNTH_WEEK_START + timedelta(hours=4 * offset)
        record = sliced.journal / f"{at:%Y-%m-%d}" / f"cycle-{at:%H}.json"
        record.write_text(json.dumps(json.loads(record.read_text()) | {"held": dict.fromkeys(_MODEL_BASES, 0.0)}))
    fill = _fill(at=(_SYNTH_WEEK_START + timedelta(minutes=1)).isoformat(), trade_id="T-00")
```
with:
```python

def _draft_book(journal: Path, at: datetime, book: dict[str, float]) -> Path:
    """`at`'s draft record as the boundary's draft writes it, each leg's `held_qty` Kraken's figure in `book` and its
    `cache_net` the Cache's, a lot of 0.001 BTC Kraken does not hold."""
    legs = [
        {
            "symbol": f"{base}/EUR",
            "weight": 0.0,
            "target_eur": 0.0,
            "close": 1.0,
            "held_qty": qty,
            "cache_net": qty + (0.001 if base == "BTC" else 0.0),
            "delta_eur": 0.0,
            "outcome": "on-target",
            "side": None,
            "qty": None,
            "notional_eur": None,
            "reason": "",
        }
        for base, qty in sorted(book.items())
    ]
    figures = dict.fromkeys(("nav", "eur_total", "eur_free", "equity_eur", "hwm_eur", "drawdown_bps", "day_loss_bps"))
    doc = figures | {
        "schema_version": ACCUM_SCHEMA_VERSION,
        "cycle_ts": at.isoformat(),
        "drafted_at": at.isoformat(),
        "status": "ok",
        "day_loss_hold": False,
        "plan_id": None,
        "legs": legs,
    }
    return write_accum_record(journal, at, doc)


def test_tracking_report_scores_each_cycle_against_krakens_book_the_next_draft_record_journaled(tmp_path):
    # Four synthetic cycles, Friday 16Z to Saturday 04Z, the window ending on Friday, a fill at 16Z starting the series.
    # 16Z is scored against the book 20Z's draft record journals and 20Z against Saturday 00Z's, read past the window.
    # Each book is the target of the cycle before it, so the week reads 0 bps; each cycle record's `held` and each draft
    # record's `cache_net`, the Cache's, carry a lot of 0.001 BTC Kraken does not hold, which scored reads 3.3 bps.
    # Without Saturday 00Z's draft record 20Z is not scored, and the week carries no realized mean and names it.
    start = _SERIES_BIRTH - timedelta(hours=4)
    sliced = _synth_slice(tmp_path / "books", (2, 2, 2, 2), start=start)
    fill = _fill(at=(start + timedelta(minutes=1)).isoformat(), trade_id="T-16")
    (sliced.journal / f"{start:%Y-%m-%d}" / f"exec-{start:%H}.json").write_text(
        json.dumps(_rec([fill], cycle_ts=start.isoformat()))
    )
    argv = _tracking_argv(sliced, "--until", start.date().isoformat(), "--json")
    targets = [cycle["target_qty"] for cycle in json.loads(_invoke(sliced, argv).stdout)["floor"]["cycles"]]
    assert len(targets) == 2
    for offset, book in enumerate((dict.fromkeys(targets[0], 0.0), targets[0], targets[1])):
        at = start + timedelta(hours=4 * offset)
        _draft_book(sliced.journal, at, book)
        path = sliced.journal / f"{at:%Y-%m-%d}" / f"cycle-{at:%H}.json"
        path.write_text(json.dumps(json.loads(path.read_text()) | {"held": book | {"BTC": book["BTC"] + 0.001}}))

    run = _invoke(sliced, argv)
    assert run.exit_code == 0, run.stdout
    (week,) = json.loads(run.stdout)["tracking"]["weeks"]
    assert (week["realized_mean_bps"], week["unscored_from"]) == (pytest.approx(0.0, abs=1e-6), None)

    accum_record_path(sliced.journal, start + timedelta(hours=8)).unlink()
    (week,) = json.loads(_invoke(sliced, argv).stdout)["tracking"]["weeks"]
    assert (week["realized_mean_bps"], week["unscored_from"]) == (None, _SERIES_BIRTH.isoformat())


def test_tracking_report_aborts_on_an_unreadable_draft_record_past_the_window_naming_it(tmp_path):
    # Two synthetic cycles, Friday 16Z and 20Z, the window ending on Friday, and Saturday 00Z's draft record past it corrupt.
    start = _SERIES_BIRTH - timedelta(hours=4)
    sliced = _synth_slice(tmp_path / "corrupt", (2, 2), start=start)
    path = accum_record_path(sliced.journal, start + timedelta(hours=8))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("not json")

    run = _invoke(sliced, _tracking_argv(sliced, "--until", start.date().isoformat()))

    assert run.exit_code == 1
    assert f"accum record unreadable: {path}:" in run.stdout
    assert "it journals Kraken's book a cycle of the window is scored against" in run.stdout


def test_tracking_report_notes_a_week_whose_record_past_it_journals_no_book(tmp_path):
    # Next Monday's draft record, past the window, is absent and the week's other 41 boundaries journal a flat book, so
    # the week's last cycle is the first it cannot score.
    sliced = _synth_slice(tmp_path / "week", (2,) * 43, start=_SYNTH_WEEK_START)
    last = _SYNTH_WEEK_START + timedelta(days=7) - timedelta(hours=4)
    for offset in range(1, 42):
        _draft_book(sliced.journal, _SYNTH_WEEK_START + timedelta(hours=4 * offset), dict.fromkeys(_MODEL_BASES, 0.0))
    fill = _fill(at=(_SYNTH_WEEK_START + timedelta(minutes=1)).isoformat(), trade_id="T-00")
```
Replace in `tests/test_engine_feeders.py`:
```python

def test_replay_stages_carries_the_records_journaled_held():
    """The report scores a cycle against the book the next record journaled, as the engine's trip does (`executor._stage`
    carries it): a record that journaled none hands none through."""
    from dataclasses import replace

    record, reader, _ = _v2_record_and_reader()
    assert replay_stages(replace(record, held={"BTC": 0.25, "ETH": -1.5}), reader).held == {"BTC": 0.25, "ETH": -1.5}
    assert replay_stages(replace(record, held=None), reader).held is None


def test_decompose_and_accum_replay_survive_a_schema_2_record():
```
with:
```python

def test_decompose_and_accum_replay_survive_a_schema_2_record():
```
Replace in `tests/engine_executor_builders.py`:
```python

def _journal_week(tmp_path, *, fills, start=_TRACK_MONDAY, n_cycles=42, lead=0, level="full", overrides=None):
    """`lead` boundaries before `start` plus `n_cycles` from it, each with the cycle record AND the
    exec record the engine writes at that boundary, and the cycle record of the boundary after them.
    `fills` maps a boundary to (symbol, side, qty) tuples; `overrides` maps a boundary to any of
    `level`/`weights`/`closes`/`held`. Each cycle record journals the book the venue read holds then,
    as the writer does: every fill on disk filed under an earlier boundary, the ten bases at 0.0 else."""
    journal = tmp_path / "journal"
```
with:
```python

def _track_legs(book, cache):
    """A draft record's ten EUR legs: each `held_qty` Kraken's figure in `book`, each `cache_net` the Cache's in `cache`."""
    return [
        {
            "symbol": f"{base}/EUR",
            "weight": _TRACK_WEIGHTS[f"{base}/EUR"],
            "target_eur": _TRACK_WEIGHTS[f"{base}/EUR"] * _TRACK_NAV,
            "close": _TRACK_CLOSES[base],
            "held_qty": book[base],
            "cache_net": cache[base],
            "delta_eur": _TRACK_WEIGHTS[f"{base}/EUR"] * _TRACK_NAV - book[base] * _TRACK_CLOSES[base],
            "outcome": "on-target",
            "side": None,
            "qty": None,
            "notional_eur": None,
            "reason": "",
        }
        for base in _TRACK_BASES
    ]


def _journal_week(
    tmp_path, *, fills, start=_TRACK_MONDAY, n_cycles=42, lead=0, level="full", overrides=None, cache_lots=None, venue_lots=None
):
    """`lead` boundaries before `start` plus `n_cycles` from it, each with the cycle record, the draft
    record AND the exec record the engine writes at that boundary, and the cycle and draft records of
    the boundary after them. `fills` maps a boundary to (symbol, side, qty) tuples; `overrides` maps a
    boundary to any of `level`/`weights`/`closes`/`held`/`book`. The book every fill on disk filed
    under an earlier boundary leaves, the ten bases at 0.0 else, is Kraken's: each draft record's
    `held_qty`, `venue_lots` added, or `book`, None writing no draft record. Each cycle record's `held`
    and each draft record's `cache_net` are the Cache's: that book with `cache_lots` added, or `held`."""
    journal = tmp_path / "journal"
```
Replace in `tests/engine_executor_builders.py`:
```python
                book[fill.base] += fill.credited if fill.side == "buy" else -fill.credited
        record = CycleRecord(
            schema_version=2,
            cycle_ts=boundary,
            snapshots=_track_snapshots(boundary),
            final_targets=dict(weights),
            started_at=boundary + timedelta(seconds=90),
            completed_at=boundary + timedelta(minutes=2),
            code_version="1.0.0",
            builder_path="fast",
            closes=None if closes is None else dict(closes),
            held=override["held"] if "held" in override else book,
        )
        day = journal / f"{boundary:%Y-%m-%d}"
        day.mkdir(parents=True, exist_ok=True)
        (day / f"cycle-{boundary:%H}.json").write_text(to_json(record))
    return journal
```
with:
```python
                book[fill.base] += fill.credited if fill.side == "buy" else -fill.credited
        cache = override["held"] if "held" in override else {b: q + (cache_lots or {}).get(b, 0.0) for b, q in book.items()}
        venue = override["book"] if "book" in override else {b: q + (venue_lots or {}).get(b, 0.0) for b, q in book.items()}
        record = CycleRecord(
            schema_version=2,
            cycle_ts=boundary,
            snapshots=_track_snapshots(boundary),
            final_targets=dict(weights),
            started_at=boundary + timedelta(seconds=90),
            completed_at=boundary + timedelta(minutes=2),
            code_version="1.0.0",
            builder_path="fast",
            closes=None if closes is None else dict(closes),
            held=cache,
        )
        day = journal / f"{boundary:%Y-%m-%d}"
        day.mkdir(parents=True, exist_ok=True)
        (day / f"cycle-{boundary:%H}.json").write_text(to_json(record))
        if venue is not None:
            legs = _track_legs(venue, book if cache is None else cache)
            write_accum_record(journal, boundary, _accum_doc(boundary, "ok", legs=legs))
    return journal
```
Replace in `tests/test_engine_executor_kill.py`:
```python
from cli.engine.accumledger import write_accum_record
```
with:
```python
from cli.engine.accumledger import accum_record_path, read_accum_record, write_accum_record
```
Replace in `tests/test_engine_executor_kill.py`:
```python
def test_a_week_whose_cycle_scores_against_a_boundary_that_journaled_no_book_is_refused_naming_it(tmp_path, unbooked):
    """A later boundary of the week or the boundary after it, each the book one of the week's cycles is scored against."""
    _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6, overrides={unbooked: {"held": None}})

    with _executor_errors(logging.WARNING) as records:
        tripped, states = _tracking_states(tmp_path)

    assert not tripped and states == [executor_module._TRACKING_UNSCORED]
    refused = [m for m in (r.getMessage() for r in records) if "is not scored" in m]
    assert f"the cycle record at {unbooked.isoformat()} journals none" in refused[-1], refused


def test_a_week_whose_first_boundary_journaled_no_book_is_scored(tmp_path, kill_trip_expected):
    """That book is the one the week before scores its last cycle against; each of this week's cycles has its own."""
    _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6, overrides={_TRACK_MONDAY: {"held": None}})

    tripped, states = _tracking_states(tmp_path)

    assert tripped and states == [executor_module._TRACKING_BREACHED]
    assert "2026-W37 tracked 317.4 bps" in _kill_file(tmp_path).read_text()


def test_a_week_whose_following_boundary_has_no_cycle_record_is_refused(tmp_path):
    journal = _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6)
    (journal / f"{_TRACK_EVAL:%Y-%m-%d}" / f"cycle-{_TRACK_EVAL:%H}.json").unlink()

    with _executor_errors(logging.WARNING) as records:
        tripped, states = _tracking_states(tmp_path)

    assert not tripped and states == [executor_module._TRACKING_UNSCORED]
    refused = [m for m in (r.getMessage() for r in records) if "is not scored" in m]
    assert f"the book journaled at {_TRACK_EVAL.isoformat()}, which no cycle record holds" in refused[-1], refused

```
with:
```python
def test_a_week_whose_cycle_scores_against_a_boundary_that_journaled_no_book_is_refused_naming_it(tmp_path, unbooked):
    """A later boundary of the week or the boundary after it, each the book one of the week's cycles is scored against,
    with no draft record."""
    _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6, overrides={unbooked: {"book": None}})

    with _executor_errors(logging.WARNING) as records:
        tripped, states = _tracking_states(tmp_path)

    assert not tripped and states == [executor_module._TRACKING_UNSCORED]
    refused = [m for m in (r.getMessage() for r in records) if "is not scored" in m]
    assert f"the draft record at {unbooked.isoformat()} journals none" in refused[-1], refused


def test_a_week_whose_first_boundary_journaled_no_book_is_scored(tmp_path, kill_trip_expected):
    """That book is the one the week before scores its last cycle against; each of this week's cycles has its own."""
    _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6, overrides={_TRACK_MONDAY: {"book": None}})

    tripped, states = _tracking_states(tmp_path)

    assert tripped and states == [executor_module._TRACKING_BREACHED]
    assert "2026-W37 tracked 317.4 bps" in _kill_file(tmp_path).read_text()


def test_a_week_whose_following_boundary_drafted_no_book_is_refused_and_scored_at_the_boundary_after(tmp_path, kill_trip_expected):
    """The boundary after the week failed its cycle, so its draft record reads `no-cycle` and carries no legs: the week is
    refused there, naming it; with that boundary's book drafted, the next boundary's alert scores it."""
    journal = _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6)
    drafted = read_accum_record(accum_record_path(journal, _TRACK_EVAL))
    (journal / f"{_TRACK_EVAL:%Y-%m-%d}" / f"cycle-{_TRACK_EVAL:%H}.json").unlink()
    write_accum_record(journal, _TRACK_EVAL, _accum_doc(_TRACK_EVAL, "no-cycle"))

    with _executor_errors(logging.WARNING) as records:
        tripped, states = _tracking_states(tmp_path)

    assert not tripped and states == [executor_module._TRACKING_UNSCORED]
    refused = [m for m in (r.getMessage() for r in records) if "is not scored" in m]
    assert f"the draft record at {_TRACK_EVAL.isoformat()} journals none" in refused[-1], refused

    write_accum_record(journal, _TRACK_EVAL, drafted)
    tripped, states = _tracking_states(tmp_path, boundary=_TRACK_EVAL + timedelta(hours=4))
    assert tripped and states == [executor_module._TRACKING_BREACHED]
    assert "2026-W37 tracked 317.4 bps" in _kill_file(tmp_path).read_text()


# The two lots the drills left in the Cache and Kraken did not hold, 2026-11-26 04Z's `held` less its `held_qty`.
_DRILL_LOTS = {"BTC": -0.00035577, "AVAX": 0.60312937}


def test_a_week_is_scored_against_krakens_book_and_never_the_caches(tmp_path):
    """The healthy week with the drills' two lots in the Cache alone, every cycle record's `held` and draft record's
    `cache_net`: it reads the healthy week's 46.4 bps, within the band, where the Cache's book reads 392.5."""
    _journal_week(tmp_path, fills=_HEALTHY_FILLS, lead=6, cache_lots=_DRILL_LOTS)

    with _executor_errors(logging.INFO) as records:
        tripped, states = _tracking_states(tmp_path)

    assert not tripped and states == [executor_module._TRACKING_WITHIN_BAND]
    assert "2026-W37 tracked 46.4 bps of NAV across 42 cycles, against a 120.0 bps band" in [r.getMessage() for r in records]


def test_the_same_lots_in_krakens_book_trip_the_week(tmp_path, kill_trip_expected):
    """The true positive beside it: the two lots in Kraken's book, every draft record's `held_qty`, read 392.5 bps."""
    _journal_week(tmp_path, fills=_HEALTHY_FILLS, lead=6, venue_lots=_DRILL_LOTS)

    tripped, states = _tracking_states(tmp_path)

    assert tripped and states == [executor_module._TRACKING_BREACHED]
    assert "2026-W37 tracked 392.5 bps" in _kill_file(tmp_path).read_text()

```
Replace in `tests/test_engine_executor_boundary.py`:
```python
    boundary; with the record `ok` it scores."""
    _journal_week(tmp_path, fills=_HEALTHY_FILLS, lead=6)
    undrafted = _IN_WEEK
    write_accum_record(tmp_path / "journal", undrafted, _accum_doc(undrafted, "book-unread"))
    with _executor_errors(level=logging.WARNING) as records:
        tripped, states = _tracking_states(tmp_path)
    assert not tripped and states == [executor_module._TRACKING_UNSCORED]
    assert any(f"below the full level or undrafted (first at {undrafted.isoformat()})" in r.getMessage() for r in records)

    write_accum_record(tmp_path / "journal", undrafted, _accum_doc(undrafted, "ok"))
    tripped, states = _tracking_states(tmp_path)
```
with:
```python
    boundary; with the record `ok` it scores."""
    journal = _journal_week(tmp_path, fills=_HEALTHY_FILLS, lead=6)
    undrafted = _IN_WEEK
    drafted = read_accum_record(accum_record_path(journal, undrafted))
    write_accum_record(journal, undrafted, _accum_doc(undrafted, "book-unread"))
    with _executor_errors(level=logging.WARNING) as records:
        tripped, states = _tracking_states(tmp_path)
    assert not tripped and states == [executor_module._TRACKING_UNSCORED]
    assert any(f"below the full level or undrafted (first at {undrafted.isoformat()})" in r.getMessage() for r in records)

    write_accum_record(journal, undrafted, drafted)
    tripped, states = _tracking_states(tmp_path)
```
Replace in `tests/test_engine_executor_kill.py`:
```python
    _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6)
    # The boundary the ticks fall in has drafted, so the first tick re-arms no draft (`_rearm_cycle_draft`).
    write_accum_record(tmp_path / "journal", _TRACK_EVAL, _accum_doc(_TRACK_EVAL, "ok", plan_id="r3-20260914-00"))
```
with:
```python
    journal = _journal_week(tmp_path, fills=_BREACH_FILLS, lead=6)
    _write_series_start(tmp_path, _TRACK_LEAD)
    # The boundary the ticks fall in has drafted, so the first tick re-arms no draft (`_rearm_cycle_draft`). Its legs
    # stay the fixture's and the series start is written, so a tick that scored the breached week would latch the kill
    # file; without either the week is refused and the assert below could not fail.
    drafted = read_accum_record(accum_record_path(journal, _TRACK_EVAL))
    write_accum_record(journal, _TRACK_EVAL, drafted | {"plan_id": "r3-20260914-00"})
```
Replace in `tests/test_engine_journal_readers.py`:
```python
    ("cli/engine/command.py", "_window_records"): "validates",
    ("cli/engine/command.py", "_journaled_books"): "validates",
    ("cli/engine/cycle.py", "_previous_success"): "validates",
```
with:
```python
    ("cli/engine/command.py", "_window_records"): "validates",
    ("cli/engine/cycle.py", "_previous_success"): "validates",
```
- [ ] **Step 2: The reader and the two scorers.**
Replace in `cli/engine/accumledger.py`:
```python
import os
from datetime import datetime
```
with:
```python
import os
from collections.abc import Iterable
from datetime import datetime
```
Replace in `cli/engine/accumledger.py`:
```python

def _day_dirs(journal_dir: Path, since: datetime) -> list[Path]:
```
with:
```python

def venue_books(journal_dir: Path, boundaries: Iterable[datetime]) -> dict[datetime, dict[str, float]]:
    """Kraken's book at each of `boundaries` as that boundary's draft record journals it, base-keyed: each leg's
    `held_qty`, never its `cache_net`, which is the Cache's. A boundary whose record is absent, or carries no legs -- its
    draft wrote none -- has no entry. A record that will not open, read or validate, or that names another boundary than
    its path's, raises EngineJournalError naming its path."""
    books: dict[datetime, dict[str, float]] = {}
    for boundary in boundaries:
        path = accum_record_path(journal_dir, boundary)
        try:
            doc = read_accum_record(path)
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise EngineJournalError(f"accum record unreadable: {path}: {exc}") from exc
        try:
            validate_accum_record(doc)
        except EngineJournalError as exc:
            raise EngineJournalError(f"accum record invalid: {path}: {exc}") from exc
        if datetime.fromisoformat(doc["cycle_ts"]) != boundary:
            raise EngineJournalError(f"accum record {path} names the boundary {doc['cycle_ts']}, not {boundary.isoformat()}")
        if doc["legs"]:
            books[boundary] = {leg["symbol"].partition("/")[0]: leg["held_qty"] for leg in doc["legs"]}
    return books


def _day_dirs(journal_dir: Path, since: datetime) -> list[Path]:
```
Replace in `cli/engine/tracking.py`:
```python
def realized_drift(stages: list[CycleStages], nav: float, *, books: dict[datetime, dict[str, float] | None] | None = None) -> dict:
    """Per-cycle drift against the `held` journaled at the next boundary, `books`' over the stage's; a cycle with none is
    unscored."""
    if not math.isfinite(nav) or nav <= 0:
        raise EngineError(f"NAV must be finite and positive, got {nav!r} -- a negative one signs every drift_bps")
    ordered = sorted(stages, key=lambda s: s.cycle_ts)
    held_at = {**{s.cycle_ts: s.held for s in ordered}, **(books or {})}
    rows: list[dict] = []
```
with:
```python
def realized_drift(stages: list[CycleStages], nav: float, *, books: dict[datetime, dict[str, float] | None] | None = None) -> dict:
    """Per-cycle drift against `books`' book at each stage's next boundary; a cycle with none is unscored."""
    if not math.isfinite(nav) or nav <= 0:
        raise EngineError(f"NAV must be finite and positive, got {nav!r} -- a negative one signs every drift_bps")
    ordered = sorted(stages, key=lambda s: s.cycle_ts)
    held_at = books or {}
    rows: list[dict] = []
```
Replace in `cli/engine/feeders.py`:
```python
    nav: float | None = None
    # The venue's book the record journaled at this boundary, base-keyed (T0150); None where the read failed
    # or the record predates the key. `realized_drift` scores the PREVIOUS boundary's cycle against it.
    held: dict[str, float] | None = None

```
with:
```python
    nav: float | None = None

```
Replace in `cli/engine/feeders.py`:
```python
        cap_bound=any(abs(capped[a] - combined[a]) > 1e-15 for a in c.assets),
        # The number a human bands and the number the engine trips on must come from the same NAV and
        # book (`executor._stage` carries both for that reason); omitting either bands the report off another.
        nav=record.nav,
        held=None if record.held is None else dict(record.held),
    )
```
with:
```python
        cap_bound=any(abs(capped[a] - combined[a]) > 1e-15 for a in c.assets),
        # The number a human bands and the number the engine trips on must come from the same NAV
        # (`executor._stage` carries it for that reason); omitting it bands the report off another.
        nav=record.nav,
    )
```
Replace in `cli/engine/executor.py`:
```python
    validate_accum_record,
    write_accum_record,
```
with:
```python
    validate_accum_record,
    venue_books,
    write_accum_record,
```
Replace in `cli/engine/executor.py`:
```python

    Only `cycle_ts`, `final`, `closes`, `nav` and `held` are read there; the remaining fields are structural and
    carry no meaning for this caller -- the alternative, a private per-cycle drift loop here, is the
```
with:
```python

    Only `cycle_ts`, `final`, `closes` and `nav` are read there; the remaining fields are structural and
    carry no meaning for this caller -- the alternative, a private per-cycle drift loop here, is the
```
Replace in `cli/engine/executor.py`:
```python
        nav=record.nav,
        held=None if record.held is None else dict(record.held),
    )
```
with:
```python
        nav=record.nav,
    )
```
Replace in `cli/engine/executor.py`:
```python
        exec_docs = exec_records_through(self._journal_dir, last)
        # Through the boundary after the week: its record journals the book the week's last cycle traded to.
        cycles = _cycle_records_through(self._journal_dir, week_end)
        week = [b for b in expected if b in exec_docs and b in cycles]
```
with:
```python
        exec_docs = exec_records_through(self._journal_dir, last)
        cycles = _cycle_records_through(self._journal_dir, last)
        week = [b for b in expected if b in exec_docs and b in cycles]
```
Replace in `cli/engine/executor.py`:
```python
            return
        # Each cycle is scored against the NEXT boundary's book, which its plan has ended before (`_SUBMISSION_WINDOW`).
        if week_end not in cycles:
            self._refuse_tracking(
                f"{label}'s last cycle is scored against the book journaled at {week_end.isoformat()}, which no cycle record holds"
            )
            return
        unbooked = [b for b in (*expected[1:], week_end) if cycles[b].held is None]
        if unbooked:
            self._refuse_tracking(
                f"{label} is scored against the next boundary's book, and the cycle record at "
                f"{unbooked[0].isoformat()} journals none -- the venue read failed there"
            )
```
with:
```python
            return
        # Each cycle is scored against Kraken's book at the NEXT boundary, which its plan has ended before
        # (`_SUBMISSION_WINDOW`), as that boundary's draft record journals it: the week's closing boundary drafts after
        # this scoring, so a week is first scored at the boundary after it.
        after = [*expected[1:], week_end]
        books = venue_books(self._journal_dir, after)
        unbooked = [b for b in after if b not in books]
        if unbooked:
            self._refuse_tracking(
                f"{label} is scored against Kraken's book at the next boundary, and the draft record at "
                f"{unbooked[0].isoformat()} journals none -- not drafted yet, absent, or its draft wrote no legs"
            )
```
Replace in `cli/engine/executor.py`:
```python
        stages = [_stage(cycles[b]) for b in expected]
        rows = realized_drift(stages, self._config.shadow_nav_eur, books={week_end: cycles[week_end].held})["cycles"]
        values = [row["drift_bps"] for row in rows]
```
with:
```python
        stages = [_stage(cycles[b]) for b in expected]
        rows = realized_drift(stages, self._config.shadow_nav_eur, books=books)["cycles"]
        values = [row["drift_bps"] for row in rows]
```
Replace in `cli/engine/command.py`:
```python
from cli.config import AppConfig, ConfigError, EngineConfig, load_config, resolve_data_dir
from cli.engine.concordance import CycleOutcome, GateStatus, HashMismatchError, compare_targets, evaluate_gate, replay_cycle
```
with:
```python
from cli.config import AppConfig, ConfigError, EngineConfig, load_config, resolve_data_dir
from cli.engine.accumledger import venue_books
from cli.engine.concordance import CycleOutcome, GateStatus, HashMismatchError, compare_targets, evaluate_gate, replay_cycle
```
Replace in `cli/engine/command.py`:
```python

def _journaled_books(journal_root: Path, records: list[CycleRecord]) -> dict[datetime, dict[str, float] | None]:
    """The book the boundary after the window's last record journaled -- the one the window's last cycle traded to; the
    window's own books are its stages'."""
    after = max(record.cycle_ts for record in records) + timedelta(hours=4)
    path = journal_root / f"{after:%Y-%m-%d}" / f"cycle-{after:%H}.json"
    if not path.exists():
        return {}
    try:
        record = from_json(path.read_text())
        validate_record(record)
    except (OSError, EngineJournalError) as exc:
        raise _abort(
            f"unreadable cycle record {path}: {exc} -- it journals the book the window's last cycle traded to; repair the "
            "record or end the window a day earlier with --until"
        ) from exc
    return {record.cycle_ts: record.held}


def _parse_gate_from(raw: str | None) -> str | None:
```
with:
```python

def _parse_gate_from(raw: str | None) -> str | None:
```
Replace in `cli/engine/command.py`:
```python
            )
            books = _journaled_books(journal_root, records)
        tracking = weekly_tracking(
```
with:
```python
            )
            try:
                books = venue_books(journal_root, [record.cycle_ts + timedelta(hours=4) for record in records])
            except EngineJournalError as exc:
                raise _abort(
                    f"{exc} -- it journals Kraken's book a cycle of the window is scored against; repair the record, or "
                    "end the window before that cycle with --until"
                ) from exc
        tracking = weekly_tracking(
```
Replace in `cli/engine/cycle.py`:
```python
def _narrow_held(venue_state: VenueState | None) -> dict[str, float] | None:
    """The venue's book narrowed to the model's BASE key space over the /EUR legs.

    None whenever the venue cannot supply a usable book -- a failed read, or a non-finite quantity.
    Absence is the honest answer there; a zeroed book would read as FLAT, which is a real position.
    A non-finite quantity must not become a journaled value: `validate_record` runs AFTER
    `_append_orders`, so refusing it there would leave an orders block with no cycle record behind
    it -- and venue truth never blocks the cycle.
    """
```
with:
```python
def _narrow_held(venue_state: VenueState | None) -> dict[str, float] | None:
    """The Cache's book of the venue narrowed to the model's BASE key space over the /EUR legs.

    None whenever the snapshot cannot supply a usable book -- a failed snapshot, or a non-finite quantity.
    Absence is the honest answer there; a zeroed book would read as FLAT, which is a real position.
    A non-finite quantity must not become a journaled value: `validate_record` runs AFTER
    `_append_orders`, so refusing it there would leave an orders block with no cycle record behind
    it -- and the snapshot never blocks the cycle.
    """
```
Replace in `cli/engine/cycle.py`:
```python
        closes=model_closes,
        # T0150: the other two terms a drift measurement needs. NAV is journaled because it sets
        # BOTH halves -- a target is `weight * nav / close` and the drift divides by nav -- so a
        # week scored after a `shadow_nav_eur` change would otherwise be re-scored against a
        # denominator nobody traded under. `held` is the venue's real book, narrowed to the model's
        # BASE key space over the /EUR legs (VenueState is symbol-keyed, and folding a /BTC leg in
        # would double-count that base). None when the venue read failed: absence is the honest
        # answer, where a zeroed book would read as FLAT, which is a real position.
        nav=config.shadow_nav_eur,
```
with:
```python
        closes=model_closes,
        # T0150: NAV is journaled because it sets BOTH halves of a drift measurement -- a target is
        # `weight * nav / close` and the drift divides by nav -- so a week scored after a
        # `shadow_nav_eur` change would otherwise be re-scored against a denominator nobody traded
        # under. `held` is the engine's Cache, `venue_state_from_cache`'s positions, never Kraken's
        # book, so nothing scores drift against it: the tracking measure reads Kraken's from the
        # next boundary's draft record (`accumledger.venue_books`). Narrowed to the model's BASE key
        # space over the /EUR legs (VenueState is symbol-keyed, and folding a /BTC leg in would
        # double-count that base); None when the snapshot failed.
        nav=config.shadow_nav_eur,
```
Replace in `cli/engine/journal.py`:
```python
    # closes, nav and held are the terms a drift measurement needs beyond final_targets (T0150), and all three are
    # optional: absent (None) on every record written before the keys existed, and those records must keep validating.
```
with:
```python
    # closes and nav are the terms a drift measurement needs beyond final_targets (T0150); held is the Cache's book, which
    # nothing scores. All three are optional: absent (None) on every record written before the keys existed, and those
    # records must keep validating.
```
Replace in `tests/test_engine_cycle.py`:
```python
    # `held` is the ONE venue-derived field the cycle record carries, so a raw byte compare would
```
with:
```python
    # `held` is the ONE field the cycle record derives from `venue_state`, so a raw byte compare would
```
- [ ] **Step 3: The gate**, then the run, its own call — the direct readers `infra/scripts/consumers.sh --tests --direct` lists for the fifteen files, and `tests/test_host_run_sh.py`, which it lists for Task 2's page; none of them is `tests/test_grafana_push_sh.py`:
```bash
uv run pytest tests/test_cache_restart.py tests/test_conftest_nets.py tests/test_costmin_drift.py tests/test_data_gated_run.py tests/test_engine_accumledger.py tests/test_engine_command.py tests/test_engine_concordance.py tests/test_engine_cycle.py tests/test_engine_draftplan.py tests/test_engine_execledger.py tests/test_engine_executor_boundary.py tests/test_engine_executor_cache_restore.py tests/test_engine_executor_equity.py tests/test_engine_executor_events.py tests/test_engine_executor_external.py tests/test_engine_executor_kill.py tests/test_engine_executor_ladder_cancels.py tests/test_engine_executor_ladder.py tests/test_engine_executor_one_door.py tests/test_engine_executor_plan_walls.py tests/test_engine_executor.py tests/test_engine_executor_reread.py tests/test_engine_executor_restart.py tests/test_engine_executor_restored_intents.py tests/test_engine_executor_submit.py tests/test_engine_executor_venue_reads.py tests/test_engine_executor_watchdog.py tests/test_engine_executor_withdrawal.py tests/test_engine_feeders.py tests/test_engine_flatten.py tests/test_engine_gate_cache.py tests/test_engine_gate_export_cache.py tests/test_engine_gate_export.py tests/test_engine_journal_prune.py tests/test_engine_journal.py tests/test_engine_journal_readers.py tests/test_engine_metrics.py tests/test_engine_node.py tests/test_engine_preflight.py tests/test_engine_soak_command.py tests/test_engine_soak_data.py tests/test_engine_soak.py tests/test_engine_stub_fidelity.py tests/test_engine_tracking.py tests/test_error_paths_are_logged.py tests/test_host_run_sh.py tests/test_infra_alloy_stages.py tests/test_kraken_window_reads.py tests/test_merge_gate.py tests/test_nautilus_interface_pin.py tests/test_ops_daily_classify_hosts.py tests/test_ops_daily_soak.py tests/test_prove_inert.py tests/test_record47_identity.py tests/test_tier.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 4
```
Expected: `3917 passed, 15 skipped`.
- [ ] **Step 4: Commit** `fix(engine): the tracking trip and tracking-report score Kraken's book, each leg's held_qty in the next draft record`, its body what changed and Step 3's command and result line by the message form above.
- [ ] **Step 5: Probe** each arm on the committed tree, its count first. The control deletes the file under probe, which every selected case imports.
| Arm | Count, its own call | Case |
|---|---|---|
| P1 | `grep -c -F -- 'leg["held_qty"] for leg in doc["legs"]' cli/engine/accumledger.py` | `held_qty_base_keyed` |
| P2 | `grep -c -x -F -- '        if doc["legs"]:' cli/engine/accumledger.py` | `has_none` |
| P3 | `grep -c -F -- 'if datetime.fromisoformat(doc["cycle_ts"]) != boundary:' cli/engine/accumledger.py` | `draft_record_naming_another_boundary` |
| P4 | `grep -c -x -F -- '            validate_accum_record(doc)' <(sed -n '/^def venue_books/,/^    return books$/p' cli/engine/accumledger.py)` | `will_not_read_or_validate` |
| P5 | `grep -c -x -F -- '    held_at = books or {}' cli/engine/tracking.py` | `against_the_next_boundarys_book_not_its_own` |
| P6 | `grep -c -x -F -- '        books = venue_books(self._journal_dir, after)' cli/engine/executor.py` | `krakens_book_and_never_the_caches` |
| P7 | `grep -c -x -F -- '        if unbooked:' cli/engine/executor.py` | `boundary_that_journaled_no_book and mid-week` |
| P8 | `grep -c -F -- 'books = venue_books(journal_root, [record.cycle_ts + timedelta(hours=4) for record in records])' cli/engine/command.py` | `krakens_book_the_next_draft_record` |
| P9 | `grep -c -F -- 'except EngineJournalError as exc:' <(sed -n '/books = venue_books(journal_root/,/) from exc$/p' cli/engine/command.py)` | `unreadable_draft_record` |
| P10 | `grep -c -x -F -- '        after = [*expected[1:], week_end]' cli/engine/executor.py` | `the-boundary-after` |
| P11 | `grep -c -x -F -- '        except OSError as exc:' <(sed -n '/^def venue_books/,/^    return books$/p' cli/engine/accumledger.py)` | `cannot_be_opened` |
| P12 | `grep -c -x -F -- '            now = _aware_utc(now)' cli/engine/executor.py` | `idle_tick_never_evaluates_tracking` |
```bash
infra/scripts/mutate-probe.sh --file cli/engine/accumledger.py --control '1,$d' --mutation 's/leg\["held_qty"\] for leg in doc\["legs"\]/leg["cache_net"] for leg in doc["legs"]/' -- uv run pytest tests/test_engine_accumledger.py -k 'held_qty_base_keyed' -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file cli/engine/accumledger.py --control '1,$d' --mutation 's/^        if doc\["legs"\]:$/        if True:/' -- uv run pytest tests/test_engine_accumledger.py -k 'has_none' -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file cli/engine/accumledger.py --control '1,$d' --mutation 's/if datetime.fromisoformat(doc\["cycle_ts"\]) != boundary:/if False:/' -- uv run pytest tests/test_engine_accumledger.py -k 'draft_record_naming_another_boundary' -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file cli/engine/accumledger.py --control '1,$d' --mutation '/^def venue_books/,/^    return books$/s/^            validate_accum_record(doc)$/            pass/' -- uv run pytest tests/test_engine_accumledger.py -k 'will_not_read_or_validate' -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file cli/engine/tracking.py --control '1,$d' --mutation 's/^    held_at = books or {}$/    held_at = {}/' -- uv run pytest tests/test_engine_tracking.py -k 'against_the_next_boundarys_book_not_its_own' -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control '1,$d' --mutation 's/^        books = venue_books(self._journal_dir, after)$/        books = {b: r.held for b, r in _cycle_records_through(self._journal_dir, week_end).items() if r.held is not None}/' -- uv run pytest tests/test_engine_executor_kill.py -k 'krakens_book_and_never_the_caches' -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control '1,$d' --mutation 's/^        if unbooked:$/        if False:/' -- uv run pytest tests/test_engine_executor_kill.py -k 'boundary_that_journaled_no_book and mid-week' -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file cli/engine/command.py --control '1,$d' --mutation 's/books = venue_books(journal_root, \[record.cycle_ts + timedelta(hours=4) for record in records\])/books = {}/' -- uv run pytest tests/test_engine_tracking.py -k 'krakens_book_the_next_draft_record' -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file cli/engine/command.py --control '1,$d' --mutation '/books = venue_books(journal_root/,/) from exc$/s/except EngineJournalError as exc:/except OSError as exc:/' -- uv run pytest tests/test_engine_tracking.py -k 'unreadable_draft_record' -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control '1,$d' --mutation 's/^        after = \[\*expected\[1:\], week_end\]$/        after = expected[1:]/' -- uv run pytest tests/test_engine_executor_kill.py -k 'the-boundary-after' -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file cli/engine/accumledger.py --control '1,$d' --mutation '/^def venue_books/,/^    return books$/s/^        except OSError as exc:$/        except ValueError as exc:/' -- uv run pytest tests/test_engine_accumledger.py -k 'cannot_be_opened' -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
infra/scripts/mutate-probe.sh --file cli/engine/executor.py --control '1,$d' --mutation 's/^            now = _aware_utc(now)$/            now = _aware_utc(now); self._evaluate_tracking(now)/' -- uv run pytest tests/test_engine_executor_kill.py -k 'idle_tick_never_evaluates_tracking' -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Expected: each arm's last line `mutate-probe: KILLED (control proven, tree restored byte-identically)`. An arm that prints anything else stops the task before Step 6: the implementer's report is not DONE, names the arm and pastes its last lines, and no verdict is committed.
- [ ] **Step 6: Commit the verdicts** `test(engine): the venue book's twelve probe arms, through infra/scripts/mutate-probe.sh`, by the Probes constraint.
### Task 2: The procedures page says the measure reads Kraken's book (spec D1, D3)
Load `zcrypto-refine-rules` before this edit: the page is a top-level page under `infra/runbooks/`, its list items read for universals by the guard; the five changed sentences and the one added below add none and no list item.
**Files:**
- Modify: `infra/runbooks/engine-procedures.md`
- [ ] **Step 1: The five sentences and the one added.**
Replace in `infra/runbooks/engine-procedures.md`:
```markdown
   - **`restart-hold` — leave it.** The engine writes one unconditionally at every start anyway (no count command: `write_restart_hold` runs at each engine start, and nothing under `cli/` removes the hold), and holding at reduce-only until a human clears it is the correct resting state.
   - **`first-fill` and `opening-holdings.json` — leave them or delete them; the engine reads neither.** (no count command: no line under `cli/` names either file) The weekly tracking-error trip scores each cycle against the book the next boundary's cycle record journals ([`engine-tracking-band`](#engine-tracking-band)), so neither file decides anything, restored or not; the opening holdings the weekly read takes are the workstation's, under `data/rung3/` ([`engine-rung-3`](#engine-rung-3)).
   - **`series-start` — keep it when it names the newest birth in `docs/reference/rung3/days.md`, and rewrite it to that birth with [`engine-rung-3`](#engine-rung-3)'s entry item 6's series-start write when it names another.** (no count command: a rewrite is an operator act) The engine's tracking trip refuses the week holding the instant it names and each week before, so a restored start older than the newest birth lets the trip score the week of an act on the book.
```
with:
```markdown
   - **`restart-hold` — leave it.** The engine writes one unconditionally at every start anyway (no count command: `write_restart_hold` runs at each engine start, and nothing under `cli/` removes the hold), and holding at reduce-only until a human clears it is the correct resting state.
   - **`first-fill` and `opening-holdings.json` — leave them or delete them; the engine reads neither.** (no count command: no line under `cli/` names either file) The weekly tracking-error trip scores each cycle against Kraken's book as the next boundary's draft record journals it ([`engine-tracking-band`](#engine-tracking-band)), so neither file decides anything, restored or not; the opening holdings the weekly read takes are the workstation's, under `data/rung3/` ([`engine-rung-3`](#engine-rung-3)).
   - **`series-start` — keep it when it names the newest birth in `docs/reference/rung3/days.md`, and rewrite it to that birth with [`engine-rung-3`](#engine-rung-3)'s entry item 6's series-start write when it names another.** (no count command: a rewrite is an operator act) The engine's tracking trip refuses the week holding the instant it names and each week before, so a restored start older than the newest birth lets the trip score the week of an act on the book.
```
Replace in `infra/runbooks/engine-procedures.md`:
```markdown
- **The two drawdown trips.** Each boundary marks equity at the cycle record's closes — Kraken's spot EUR row and `EUR.M` at their total, and each basket coin, spot and earn-coded — into its `accum-<HH>.json`, against the series begun at `exec/equity-series-start`. A fall of 1,500 bps of the record's NAV from the series' high-water mark latches the kill file with the figures ([step 8](#rung-3-drawdown-reset)); a UTC day's loss of 300 bps of the NAV holds the day's opens, `daily_loss_hold` at `reduce_only`, for the rest of that date, its sells still running. A deposit or a withdrawal moves equity without a trade, so it is taken paused, with the series re-minted ([step 6](#rung-3-hand-act)).
- **The tracking series.** The engine's weekly trip scores each closed week against the book each boundary's cycle record journals, from the series' first boundary, `exec/series-start`, on, refusing the week that holds it ([`engine-tracking-band`](#engine-tracking-band)); the weekly `tracking-report` ([step 5](#rung-3-the-weekly-read)) reads beside it from the same birth, its opening holdings recorded on the workstation. The entry writes both, and a re-birth writes both again after an attended act that changes the book outside the engine's fills ([step 7](#rung-3-re-birth)).
- **What pages.** `zcrypto-engine-exec-disarmed-boundary`, from the entry on, when the gate reads below `full` across a whole boundary's span while no kill file stands; `zcrypto-engine-exec-boundary-not-drafted`, two consecutive boundaries that drafted nothing; `zcrypto-engine-exec-watchdog-frozen`; `zcrypto-engine-exec-venue-diverged`; `zcrypto-engine-exec-kill-tripped`; `zcrypto-engine-reconciliation-position`, a position holding an order nautilus's reconciliation minted; and `zcrypto-engine-dark-with-exposure`, armed while the book is held. Each rule's section in [`engine.md`](engine.md) is its runbook.
```
with:
```markdown
- **The two drawdown trips.** Each boundary marks equity at the cycle record's closes — Kraken's spot EUR row and `EUR.M` at their total, and each basket coin, spot and earn-coded — into its `accum-<HH>.json`, against the series begun at `exec/equity-series-start`. A fall of 1,500 bps of the record's NAV from the series' high-water mark latches the kill file with the figures ([step 8](#rung-3-drawdown-reset)); a UTC day's loss of 300 bps of the NAV holds the day's opens, `daily_loss_hold` at `reduce_only`, for the rest of that date, its sells still running. A deposit or a withdrawal moves equity without a trade, so it is taken paused, with the series re-minted ([step 6](#rung-3-hand-act)).
- **The tracking series.** The engine's weekly trip scores each closed week against Kraken's book as each boundary's draft record journals it, from the series' first boundary, `exec/series-start`, on, refusing the week that holds it ([`engine-tracking-band`](#engine-tracking-band)); the weekly `tracking-report` ([step 5](#rung-3-the-weekly-read)) reads beside it from the same birth, its opening holdings recorded on the workstation. The entry writes both, and a re-birth writes both again after an attended act that changes the book outside the engine's fills ([step 7](#rung-3-re-birth)).
- **What pages.** `zcrypto-engine-exec-disarmed-boundary`, from the entry on, when the gate reads below `full` across a whole boundary's span while no kill file stands; `zcrypto-engine-exec-boundary-not-drafted`, two consecutive boundaries that drafted nothing; `zcrypto-engine-exec-watchdog-frozen`; `zcrypto-engine-exec-venue-diverged`; `zcrypto-engine-exec-kill-tripped`; `zcrypto-engine-reconciliation-position`, a position holding an order nautilus's reconciliation minted; and `zcrypto-engine-dark-with-exposure`, armed while the book is held. Each rule's section in [`engine.md`](engine.md) is its runbook.
```
Replace in `infra/runbooks/engine-procedures.md`:
````markdown
   ```
   The first week, the drills', is reported and not decided, by the owner's ruling: its drills are each a boundary below `full` or an induced fault, and the engine's own trip refuses the same week, the one `exec/series-start` holds. The report reads beside that trip, both scoring a cycle against the book the next boundary's cycle record journals, the report a week's cycles with an active sleeve, the trip all of them. Its `Gate boundary:` echo, its placed weeks and its verdict line are read as [the probe-window procedure](#engine-probe-window)'s verify item 8 reads them.
3. **Read the ledger reconciliation**: each unmatched id explained — a repair, or an act on the account you took ([step 6](#rung-3-hand-act)). A trade nobody can account for is a stop: pause ([step 4](#rung-3-pause)) and take it to the owner. The `rows with no fill behind them by construction:` line carries the week's reward credits as `earn <n>`.
````
with:
````markdown
   ```
   The first week, the drills', is reported and not decided, by the owner's ruling: its drills are each a boundary below `full` or an induced fault, and the engine's own trip refuses the same week, the one `exec/series-start` holds. The report reads beside that trip, both scoring a cycle against Kraken's book as the next boundary's draft record, `accum-<HH>.json`, journals it — each leg's `held_qty`, not its `cache_net` — the report a week's cycles with an active sleeve, the trip all of them. Its `Gate boundary:` echo, its placed weeks and its verdict line are read as [the probe-window procedure](#engine-probe-window)'s verify item 8 reads them.
3. **Read the ledger reconciliation**: each unmatched id explained — a repair, or an act on the account you took ([step 6](#rung-3-hand-act)). A trade nobody can account for is a stop: pause ([step 4](#rung-3-pause)) and take it to the owner. The `rows with no fill behind them by construction:` line carries the week's reward credits as `earn <n>`.
````
Replace in `infra/runbooks/engine-procedures.md`:
```markdown

At every 4-hourly boundary — after the cycle has journaled — the engine scores the **most recently closed ISO week**: what its cycles targeted, each against the book its trading left — the one the next boundary's cycle record journals from Kraken's read — as a mean drift in bps of NAV. If that mean exceeds the configured band, the engine latches the kill file, cancels everything resting and refuses every further order until a human clears it.

It exists for the failure no other guard can see: an engine whose book has quietly **stopped following its targets**. With the loop switched on the boundary drafts its own plan, `zcrypto-engine-exec-boundary-not-drafted` pages a loop that drafts nothing, and from rung 3's entry `zcrypto-engine-exec-disarmed-boundary` pages a gate below `full`; a loop that drafts at `full` and has its plans accepted while their intents end `unfilled`, `refused` or carried reaches none of them — while the targets keep moving and the book keeps standing still.

Worth knowing before you touch anything:

- **It ships disarmed and stays that way until a band is set.** `tracking_band_bps` is absent from `[zcrypto.engine]`, and with no band nothing can be exceeded. The tile reads `DISARMED`; that is the correct resting state, not a fault.
- **It carries no scoring checkpoint.** The week is re-derived from the journal every four hours (no count command: `on_boundary` in `cli/engine/executor.py` calls `_evaluate_tracking` at each boundary).
- **It refuses far more often than it decides.** Every refusal is `NOT SCORED`, its reason one line in the engine log (no count command: the refusals are `_refuse_tracking`'s callers in `cli/engine/executor.py`). Each is a deliberate refusal: refusing costs a week of coverage, guessing halts live trading.
- **It has no alert rule of its own, deliberately.** The only value that is a fault — the band breached — latches the kill file, and `zcrypto-engine-exec-kill-tripped` already pages on exactly that (no count command: `tests/test_infra_alert_rules.py`'s `NOT_A_FAULT_SIGNAL` entry for `zcrypto_exec_tracking_state` holds it). A rule here would double-page one event and would page on nothing else.
- **The journal's retention bounds nothing it scores.** A week is scored from its own 42 cycle records and the next boundary's book, so the journal prune at `engine_journal_retention_days` (60) takes nothing a week still scored needs (no count command: `_score_closed_week` in `cli/engine/executor.py` reads no book outside those 43 records).

```
with:
```markdown

At every 4-hourly boundary — after the cycle has journaled — the engine scores the **most recently closed ISO week**: what its cycles targeted, each against the book its trading left — Kraken's, each leg's `held_qty` in the next boundary's draft record, `accum-<HH>.json`, never the Cache's `held` in its cycle record — as a mean drift in bps of NAV. The Monday 00Z boundary drafts after its alert has scored, so a closed week is first scored at Monday 04Z. If that mean exceeds the configured band, the engine latches the kill file, cancels everything resting and refuses every further order until a human clears it.

It exists for the failure no other guard can see: an engine whose book has quietly **stopped following its targets**. With the loop switched on the boundary drafts its own plan, `zcrypto-engine-exec-boundary-not-drafted` pages a loop that drafts nothing, and from rung 3's entry `zcrypto-engine-exec-disarmed-boundary` pages a gate below `full`; a loop that drafts at `full` and has its plans accepted while their intents end `unfilled`, `refused` or carried reaches none of them — while the targets keep moving and the book keeps standing still.

Worth knowing before you touch anything:

- **It ships disarmed and stays that way until a band is set.** `tracking_band_bps` is absent from `[zcrypto.engine]`, and with no band nothing can be exceeded. The tile reads `DISARMED`; that is the correct resting state, not a fault.
- **It carries no scoring checkpoint.** The week is re-derived from the journal every four hours (no count command: `on_boundary` in `cli/engine/executor.py` calls `_evaluate_tracking` at each boundary).
- **It refuses far more often than it decides.** Every refusal is `NOT SCORED`, its reason one line in the engine log (no count command: the refusals are `_refuse_tracking`'s callers in `cli/engine/executor.py`). Each is a deliberate refusal: refusing costs a week of coverage, guessing halts live trading.
- **It has no alert rule of its own, deliberately.** The only value that is a fault — the band breached — latches the kill file, and `zcrypto-engine-exec-kill-tripped` already pages on exactly that (no count command: `tests/test_infra_alert_rules.py`'s `NOT_A_FAULT_SIGNAL` entry for `zcrypto_exec_tracking_state` holds it). A rule here would double-page one event and would page on nothing else.
- **The journal's retention bounds nothing it scores.** A week is scored from its own 42 cycle records and the draft records of the 42 boundaries after its first, so the journal prune at `engine_journal_retention_days` (60) takes nothing a week still scored needs (no count command: `_score_closed_week` in `cli/engine/executor.py` reads no book outside the week and the boundary after it).

```
- [ ] **Step 2: The gate**, then the run, its own call — the page's direct readers and the three walkers over the runbook pages:
```bash
uv run pytest tests/test_engine_draftplan.py tests/test_host_run_sh.py tests/test_merge_gate.py tests/test_ops_daily_classify.py tests/test_guidance_refs_resolve.py tests/test_internal_terms_not_operator_visible.py tests/test_guidance_guard.py -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -n 4
```
Expected: `2586 passed`.
- [ ] **Step 3: Commit** `docs(runbooks): the tracking trip and the weekly read score Kraken's book from the next draft record`, its body what changed and Step 2's command and result line.
### Task 3: The decisions log's `[00171]` entries and T0018's row (spec D1, D3–D6)
Load `iteration-closeout` before this append: the entries below are decisions-log entries, which that skill governs.
**Files:**
- Modify: `docs/research/14.phase6-decisions.md` (append), `docs/open-topics/T0018-phase6-build-sequence.md`
- [ ] **Step 1: Append** to the end of `docs/research/14.phase6-decisions.md`, after its last line, the entries below, the first line blank. D2 and D6 take no entry: D2 is an engineering choice the spec makes for one implementation, and D6 states the engine converge as `zcrypto-rollout-image` already rules it (`iteration-closeout`).
Append to the end of `docs/research/14.phase6-decisions.md`:
```markdown

[00171] Which book does rung 3's tracking measure score a cycle against? (Decision: 1)
  The owner's word of 2026-11-30 (by 15:46:24Z), verbatim, "Both: clear now, fix after", given on the finding that each cycle record's `held` is the engine's Cache and each draft record's `held_qty` Kraken's book (`docs/reference/rung3/days.md` on `records/rung3-week-4`, commit `9ce4ff994`, its 2026-11-30 entry): the store cleared that day, and the trip and `tracking-report` then fixed in code to score Kraken's book.
  1. **Kraken's book in the next boundary's draft record, each leg's `held_qty`** — already journaled at every drafted boundary, read after the boundary's cycle and before its plan; the trip stays a reader of the journal, and the weeks already scored can be re-read. **Taken**.
  2. **A Kraken read written into the cycle record** — a venue call in the cycle's path and a schema change for every reader; the records already written keep the Cache.
  3. **The trip reads Kraken when it scores** — the book at scoring time, not the one each cycle traded to, and a venue dependency the trip has never had.
  Decided by the spec's author, on the owner's word.

[00171] What scores a cycle whose next boundary's draft record holds no book? (Decision: 1)
  1. **Nothing: the report leaves the cycle unscored and the trip refuses its week, naming the boundary** — the closing Monday 00Z boundary drafts after its alert scores, so a closed week is first scored at Monday 04Z and a breach latches four hours later; with the loop switched off no draft record is written and the trip scores nothing. **Taken**.
  2. **The cycle record's `held` where the draft record holds none** — the Cache back in the score wherever a draft is missing, silently.
  Decided by the spec's author.

[00171] Does anything beyond the daily read compare a leg's `cache_net` with its `held_qty`? (Decision: 1)
  1. **No: the daily read watches it and the go/no-go's item 2 counts each disagreement explained** — with the measure on Kraken's book a Cache disagreement no longer moves it, and a Cache that sizes a closer is the reconciliation's. **Taken**.
  2. **The report lists each leg that disagrees by more than a lot step** — the daily read's line again, in a report about drift.
  3. **The trip refuses a week in which they disagree** — a Cache fault would blind the guard the measure exists for.
  Decided by the spec's author.

[00171] What becomes of W47 and W48, decided `NO` against the Cache's book? (Decision: 1)
  1. **Re-read under the fix and recorded as a new entry, a reading the owner rules on at the go/no-go** — the report runs from the workstation, so the re-read needs no engine image; the W47 and W48 entries stay as written. **Taken**.
  2. **Rewrite the W47 and W48 entries** — erases what the measure read when it was read.
  3. **Leave both weeks `NO`** — holds a measurement of the Cache against the go/no-go.
  Decided by the spec's author; whether a re-read week counts is the owner's ruling at the go/no-go.
```
- [ ] **Step 2: T0018's row**, the carrier of what the merge owes (Task 4): the spec table of `docs/open-topics/T0018-phase6-build-sequence.md`, the topic whose `ripe_when` is rung 3's go/no-go, takes a row for `00171` after `00092`'s.
Replace in `docs/open-topics/T0018-phase6-build-sequence.md`:
```markdown
the engine on `81a8d6c7df63` since the 2026-11-12 converge | 3 |
```
with:
```markdown
the engine on `81a8d6c7df63` since the 2026-11-12 converge | 3 |
| `00171` | rung 3's tracking measure on Kraken's book — the weekly trip and `tracking-report` score each cycle against each leg's `held_qty` in the next boundary's draft record, never the Cache's `held` in its cycle record (`[00171]`) | built on `feat/tracking-venue-book`; owed after its merge into `develop`, by plan `00171`'s Task 4: the W47 and W48 re-read from `develop`, recorded as a new entry in `docs/reference/rung3/days.md`, and the engine converged onto an image built from `develop` at or after the merge, its trip scoring the Cache until then; and at the go/no-go, the owner's ruling on whether the re-read W47 and W48 count as decided for its item 1 | 3's gate |
```
- [ ] **Step 3: The gate**, then the run, its own call — `consumers.sh` lists no direct reader for the log or the topic, so the run is the log's two shape guards and the three walkers over the topic files:
```bash
uv run pytest tests/test_decisions_log_shape.py tests/test_decisions_log_ties.py tests/test_open_topics_frontmatter.py tests/test_topics_index.py tests/test_guidance_refs_resolve.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt
```
Expected: `1216 passed`.
- [ ] **Step 4: Commit** `docs(research): the [00171] entries, the tracking measure scored against Kraken's book, and T0018's row owing the re-read, the converge and the go/no-go's ruling`, its body what changed and Step 3's command and result line.
### Task 4: After the merge — the W47 and W48 re-read, and the engine converge (spec D5, D6)
No implementer runs it, and nothing here is committed on this branch. Its carrier in the tree is the `00171` row of `docs/open-topics/T0018-phase6-build-sequence.md`'s spec table (Task 3 Step 2): Step 1's record and Step 9's each rewrite that row's Status to name what it delivered and what is still owed, the go/no-go's ruling on the re-read weeks among it until the go/no-go records it. The row is the ledger; what puts the ruling before the go/no-go is Step 1's `days.md` entry, beside the W47 and W48 reads its item 1 reads, since T0018's trigger fires only once the go/no-go is decided. Every host read runs through `infra/scripts/host-run.sh zcrypto …`, one check per call, its output read whole; the converge line is the owner's to type.
- [ ] **Step 1: The re-read**, the coordinator's, on the workstation from `develop` at or after the merge commit: the weekly read's command over the window the 2026-11-30 read took — `uv run zcrypto engine tracking-report --journal-dir /mnt/zhao-crypto/engine-journal --since 2026-11-15 --until 2026-11-29 --opening-holdings data/rung3/2026-11-15T20Z/opening-holdings.json --gate-from 2026-W47`, its output written under `set -o noclobber` to `data/rung3/weekly/2026-W48/tracking-report-venue-book.out`, a new name beside the W48 read's own `tracking-report.out`, which the 2026-11-30 entry cites and the redirect then cannot overwrite — a refused redirect means an earlier run's file is there, which is read, then moved aside to a name stamped with its UTC time, never removed, before the run is repeated; the drift half alone moves, so the ledger export is not handed again. Its W47 and W48 rows are recorded in `docs/reference/rung3/days.md` as a new entry, `the weekly read's W47 and W48 re-read against Kraken's book`, citing `data/rung3/weekly/2026-W48/tracking-report-venue-book.out` and stating that whether either week counts as decided for the go/no-go's item 1 is the owner's ruling, owed at the go/no-go, on a `records/rung3-week-<N>` branch carrying `docs/reference/rung3/days.md` and T0018's `00171` row alone, the earlier entries unchanged; T0018 lies outside the records directories of `infra/scripts/merge-gate.py`'s `RECORDS`, so the PR takes every arm of `merge-pr`'s gate, the pre-push read line included.
- [ ] **Step 2: The image.** The engine image built from `develop` at or after the merge commit, its digest the CI build's, pulled on `zcrypto` (the engine role refuses a digest the host has not pulled), by `.claude/skills/zcrypto-rollout-image/SKILL.md`'s *Phase 0 — Preflight* and *Engine converges*.
- [ ] **Step 3: The reads before a restart**, `infra/runbooks/engine-procedures.md#rung-3-after-a-restart` item 1's, and the running digest by value, `sudo docker inspect --format '{{.Config.Image}}' zcrypto-engine`, against `docs/reference/fleet-pins.md`'s engine row.
- [ ] **Step 4: Kraken's maintenance feed**, `https://status.kraken.com/api/v2/scheduled-maintenances.json`, read whole by `.claude/rules/fleet-deploys.md`'s test, at planning; an entry that is a window over the planned time holds the converge.
- [ ] **Step 5: The preview**, the coordinator's, inside the inter-cycle gap `site.yml` computes: `infra/ansible/scripts/converge.sh site.yml --limit zcrypto --tags engine -e converge_primary=true -e engine_image_digest=sha256:<new> -e cache_proxy_image_digest=sha256:<the running one> --check`, the running proxy's digest read by `sudo docker inspect --format '{{.Config.Image}}' zcrypto-cache-proxy`, as the last engine row of `docs/reference/deploy-log.jsonl` carries both; the role runs the candidate's own `zcrypto engine preflight`, and any diff not intended stops it.
- [ ] **Step 6: The feed again, immediately before**, read whole.
- [ ] **Step 7: The converge**, the owner's one line: step 5's without `--check`, never under `timeout`.
- [ ] **Step 8: Verify by outcome**: the container's `.State.StartedAt` after the converge, `sudo docker inspect --format '{{.State.StartedAt}} {{.RestartCount}}' zcrypto-engine`; the next `cycle-<HH>.json` lands with `completed_at` inside `[B, B+30 min]`; the restart step's reads after a start. At the next boundary the trip's line is one of its own: `sudo docker logs --since 5h zcrypto-engine | grep 'not scored\|tracked'` reads a refusal or a mean, the lines non-empty before anything is read into them; a refusal at a Monday 00Z naming that boundary's draft record is the four-hour shift the spec states.
- [ ] **Step 9: Record it:** the converge's deploy-log line committed with the engine row re-trued from it, by `fleet-pins.md`'s rules, and T0018's `00171` row with it; then `uv run python infra/scripts/prune-host-images.py zcrypto` and its `--apply`, by the skill's rule.
