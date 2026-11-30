# `converge.sh` refuses a venue-facing converge inside a Kraken maintenance window by itself Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `infra/ansible/scripts/converge.sh` reads Kraken's maintenance feed and its upcoming list whole immediately before its typed confirm and refuses, with rc 5 and nothing executed, a run on a venue-facing host while a window is open or opens within the hour, or while either cannot be read whole, unless `-e '{"kraken_window_override": "<reason>"}'` rides it; every venue-facing pass books the read in its deploy-log row as `kraken_window`, a stand-in feed or gate booked as a bypass; the confirm waits at most 15 min, which `ZCRYPTO_CONFIRM_SECONDS` can only shorten.

**Architecture:** A new standard-library script, `infra/scripts/kraken-window.py`, is the gate: it reuses `infra/scripts/deploy-log-audit.py`'s feed URL, `api_impacting` (with `NOT_A_WINDOW`) and `NO_VENUE_EXPOSURE`, reads the feed and its upcoming list each in one `read()` and merges them by `id`, judges each API-impacting entry's span against the read and the hour after it and its status, and prints its record on stdout and its line on stderr (spec D2–D6). `converge.sh` runs it with the `python3` on the owner's PATH between the terminal check and the prompt, exits 5 on a refusal, admits `kraken_window_override` as an override, bounds the confirm's wait to 15 min, and hands the record to its row writer, which books a gate found through `ZCRYPTO_REPO` as a stand-in (D1, D5, D6). The tests read `file://` feeds through `ZCRYPTO_KRAKEN_FEED` (D7). `count-list.sh` adds `kraken-window-bypasses` beside `converges-inside-a-kraken-window`, which the refusal does not retire, the fleet rule's bullet names the refusal and both counts, the two drills pages read both lists through `order-semantics-verification.md` §1.1's command and their no-count reasons name the refusal, the reboot pages read them through it too, the daily pass's classifier admits `curl --retry` so its corpus floor holds, and §1.1's `STOP` takes the gate's under-way arm at a read whose `START` is not later than the clock (D8). No decisions-log entry (D9).

**Tech Stack:** bash, Python 3 standard library (the gate runs under the `python3` on the owner's PATH, uv's 3.14.6 at `~/.local/bin/python3` today, and stays 3.13-compatible for `/usr/bin/python3`, 3.13.5), pytest, `jq`, `infra/scripts/mutate-probe.sh`.

**Spec:** `docs/specs/00168-converge-window-refusal-design.md`

**Tier** — `uv run python infra/scripts/tier.py --paths infra/ansible/scripts/converge.sh infra/scripts/kraken-window.py infra/scripts/count-list.sh infra/scripts/ops_daily.py tests/test_converge_sh.py tests/test_kraken_window.py tests/test_count_list.py tests/test_ops_daily.py .claude/rules/fleet-deploys.md infra/runbooks/drills-order-path.md infra/runbooks/drills-telemetry.md infra/runbooks/order-semantics-verification.md infra/runbooks/hosts.md docs/reference/fleet.md`, run at `f88817c71`, whose tree outside `docs/` is `8a086e785`'s:

```
tier: full
full infra/ansible/scripts/converge.sh — under infra/ansible/, read as a non-prose change
full tests/test_ops_daily.py — a test importing cli.engine.command, read as a non-prose change
full .claude/rules/fleet-deploys.md — under .claude/, read as a non-prose change
```

**The decisions.** The owner's rulings of 2026-11-29 decide the unread feed, the upcoming list and a `completed` entry inside its span (spec *The ruling*); every other decision is the spec's, D1–D9, none open for the owner. Every figure below was measured with this file's fences applied, by a script that reads them from it, to a detached scratch worktree at `8a086e785` (`.tmp/author/wt2` in the branch's worktree, never pushed and removed before this plan was committed), each left fence of a replacement matching once and each task committed there, the commands run with that tree's own `uv run`; its tip's tree is byte for byte the one the fences were drafted in (`git diff --stat` between the two printed nothing), and every probe arm ran in both. The review round's fixes were measured the same way, in a second scratch worktree at `8a086e785` (`.tmp/fix/wt`, never pushed), the fences applied from this file reproducing the fixed files byte for byte and every arm re-run there, its second cycle's in a third (`.tmp/fix-c1/wt`, never pushed), every Task 2 and Task 3 arm re-run there, and its third cycle's in a fourth (`.tmp/fix-c2/wt`, never pushed), every Task 2 arm re-run there; the second review round's in a fifth (`.tmp/fix-r2/wt`, never pushed), every task's fences applied and committed task by task, arms 1n, 2g, 2m and 3a–3h run there; and its first cycle's in a sixth (`.tmp/fix-r2c1/wt`, never pushed and removed before this fix was committed), every task's fences applied and committed task by task, Task 3's and Task 4's runs and arms 3a–3i run there; and the third review round's in a seventh (`.tmp/fix-r3/wt`, never pushed and removed before this fix was committed), every task's fences applied uncommitted, each left fence matching once, Task 5's checks run there; and the floor read's fixes in an eighth (`.tmp/fix-floor-c1/wt`, never pushed and removed before this fix was committed), every task's fences applied and committed, Task 1's Step 3 and Step 4 test runs and arm 1o, and Task 5's Step 2 and Step 5 runs and arms 5a and 5b, run there; and the floor's second cycle's in a ninth (`.tmp/fix-floor-c2/wt`, never pushed and removed before this fix was committed), Tasks 1–3's fences applied and committed and Task 4's bullet applied, `tests/test_kraken_window.py`, `tests/test_converge_sh.py` and `tests/test_count_list.py` run, and arms 2f and 3a–3i, `ambient-bytes` and `guidance-guard.py --uncounted` run there; every figure is in the step that states it.

## Global Constraints

- The spec, `docs/specs/00168-converge-window-refusal-design.md`, is the authority, and a task that names one of its decisions reads it there; where it is silent this plan rules, in *Rulings where the spec is silent*.
- No task converges, builds an image, pushes, pulls, calls an endpoint or reads a host. No task runs `infra/ansible/scripts/converge.sh` other than through its tests' harness, `ansible-playbook` in any form, `infra/scripts/host-run.sh`, `infra/scripts/grafana-push.sh`, `infra/scripts/grafana-query.py`, `infra/scripts/ops-daily.py report` or `tests/test_grafana_push_sh.py`; none reads `status.kraken.com` — every feed a step reads is a `file://` URL. No tracked file wraps `converge.sh` in `timeout`.
- The worktree is `/home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/iter-215` (branch `feat/iter-215-converge-window-refusal`); every command runs with it as the working directory, and git takes `-C` that path. The main checkout is live.
- Before Task 1's first command, `mkdir -p .tmp/implementer .local/converge-window-refusal`, its own call: every pytest run takes `--basetemp=.tmp/implementer/pt`.
- `infra/scripts/kraken-window.py` is run by `converge.sh` with the `python3` on the owner's PATH, uv's 3.14.6 at `~/.local/bin/python3` today, `/usr/bin/python3` 3.13.5 behind it: it imports the standard library alone and carries no syntax newer than 3.13 — no `except A, B:` without parentheses, no PEP 695 `type` statement. The case the owner's ruling folds into Task 1's build holds it, for the gate and for the audit module it executes, by running them under `/usr/bin/python3`, whose version bounds the syntax it admits (Task 1 Step 3).
- Tests per commit: `infra/scripts/consumers.sh --tests --direct <the commit's changed paths> 2>.tmp/implementer/cons.err >.tmp/implementer/cons.list`, its own call, exit 2 meaning no reader; `cat .tmp/implementer/cons.err`, its own call; then `T="$(grep -v '^#' .tmp/implementer/cons.list | grep -v '^tests/test_grafana_push_sh.py$' | sort -u | tr '\n' ' ') <the task's test files>"; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -rfE`. Never the full suite. A run of more than 120 s is given the Bash tool's `timeout` of 600000, never backgrounded. A case of `tests/test_host_run_sh.py` that errors in the combined run is re-run alone, `uv run pytest '<its node id>' -q -p no:cacheprovider --basetemp=.tmp/implementer/pt-alone`, and the message names it beside both result lines — the errors are pre-existing and outside this change's paths, so this plan carries the re-run and opens no topic for them, a topic being the owner's to register: at `8a086e785`, before any change, Task 2's combined set less `tests/test_kraken_window.py` printed `4520 passed, 1 skipped, 125 warnings, 2 errors`, two of that file's cases erroring; in the drafting tree Task 2's set once printed one error of that file and Task 3's two, each passing alone; in the fix round's scratch tree neither set errored.
- The gate is `uv run pre-commit run --files <the commit's paths>`, re-run until clean, its rewrites staged.
- A comment or docstring stays only where a reader would act differently without it, and is correct. The runbook page and every string literal under `infra/scripts/` the operator reads carry no `spec <NNNNN>`, `D<N>`, `T<NNNN>`, `iter-<N>`, `Phase <N>` or `WP<N>` token (`tests/test_internal_terms_not_operator_visible.py`); the fences below carry none.
- Commits: Conventional Commits, after a `git -C <the worktree> add <every path the commit changes>` of its own, through `git -C <the worktree> commit -F - <<'EOF'`; the message says what changed and pastes the result line of the test command it names, run over the commit's own tree; one state-changing git command per Bash call; never an amend, `--no-verify` or `git stash`; every message ends with `Co-Authored-By: <actual executing model> <noreply@anthropic.com>`, the implementer's own model in place of the placeholder, and `Claude-Session: https://claude.ai/code/session_018eFiE9ZzjweN7A4N9yBCTV`.
- Probes (this plan's tier is `full`): each arm a task lists runs as its own call on that task's committed tree, `infra/scripts/mutate-probe.sh --file <file> --control '1,$d' --mutation '<mutation>' -- uv run pytest <test file> -k '<selection>' -q -p no:cacheprovider --basetemp=.tmp/implementer/pt`. Before each arm, its own call, the arm's pattern counts `1`: `grep -c -F -- '<pattern>' <file>`, or, for an arm whose mutation opens with a line number, `sed -n '<line>p' <file> | grep -c -F -- '<pattern>'`. `: > .local/converge-window-refusal/probes-task-<N>.txt` before a task's arms; after each arm its id and the script's last line are appended, its own call. The verdicts ride an empty commit through `git -C <the worktree> commit --allow-empty -F - <<'EOF'`, the subject the task names, its body the probes file pasted whole and the line `Probes by infra/scripts/mutate-probe.sh, one at a time, the control '1,$d'.`, then the trailers; it names no test run, the verdicts being its result.

## Rulings where the spec is silent

- **The gate is its own script, not a third arm of `deploy-log-audit.py`**, whose docstring says both its arms are counts and neither a gate; it loads that module by path, as `infra/runbooks/order-semantics-verification.md` §1.1's command does, so the window's test keeps one copy.
- **The gate decides venue exposure, not `converge.sh`**, so the one constant stays in Python; a host in `NO_VENUE_EXPOSURE` costs one `python3` start and no read.
- **The record travels on stdout, the operator's line on stderr**, and `converge.sh` captures the record with `$(…)`, so no temporary file is added beside the engine window's and no `trap` changes; an empty capture — a host with no venue exposure — books no record of the gate's.
- **The remedy names the override in every refusal**, the reason's shape in the refusal of a reason that is none; the exit is 5 for a refusal and for a gate that could not run (`python3` missing, the script unreadable), which reads the same to the operator: refused before the confirm, nothing executed.
- **`run_recording` restores what it found** in place of popping its keys, since the autouse fixture now sets `ZCRYPTO_REPO`, which `THIS_TREE` also carries.
- **Placement:** the gate's call directly above the confirm's `printf`; the autouse fixture directly after `_no_deploy_log_above_tmp_path`; the new converge cases appended at the end of `tests/test_converge_sh.py` under their own section header; `c_kraken_window_bypasses` directly after `c_converges_inside_a_kraken_window`, and its `emit` directly after that entry's; the `WINDOWED` entry directly above `"capture-hosts-converged-within-an-hour"`, its case directly above `test_a_deploy_log_count_with_no_closed_round_is_an_error_and_all_still_counts`.
- **The daily pass's corpus floor, which Task 5's pages would take below seven in ten, is kept by a corpus-justified read head in its classifier**, as the floor's docstring prescribes, never by keeping a `curl` line the pages no longer need (Task 5).
- **What a task writes is in the task, verbatim.** Nothing is written from a description but the case the owner's ruling folds into Task 1's build, which that ruling describes (Task 1 Step 3).

## File structure

- Create `infra/scripts/kraken-window.py` (executable) and `tests/test_kraken_window.py`.
- Modify `infra/ansible/scripts/converge.sh`: the header's exit codes, `OVERRIDES`, the operand check's comment, the gate's call, the row writer's argument and its `kraken_window`.
- Modify `tests/test_converge_sh.py`: the `datetime` import, the autouse fixture, `run_recording`'s restore, one `OUTSIDE` row, one row of `test_the_record_file_is_removed_on_every_exit_path`, thirteen case functions of thirty-one cases.
- Modify `infra/scripts/count-list.sh` and `tests/test_count_list.py`; `.claude/rules/fleet-deploys.md`; `infra/scripts/ops_daily.py` and `tests/test_ops_daily.py`; `infra/runbooks/drills-order-path.md`, `infra/runbooks/drills-telemetry.md`, `infra/runbooks/order-semantics-verification.md`, `infra/runbooks/hosts.md` and `docs/reference/fleet.md`.

## Review Focus

1. The window test is the rule's, in one copy: `api_impacting` with `NOT_A_WINDOW`, then span against `[read, read + 3600 s]` or status `in_progress`/`verifying` — `test_a_window_is_an_api_impacting_entry_over_the_run_or_under_way`, eleven cases.
2. Every shape of a feed or upcoming list not read whole refuses, and nothing a failure can raise escapes as a traceback — `test_a_feed_not_read_whole_refuses_a_venue_facing_run`, `test_an_upcoming_list_not_read_whole_refuses_a_venue_facing_run`, `test_a_body_short_of_its_length_is_an_unread_feed`, `test_an_api_impacting_entry_without_a_readable_span_is_an_unread_feed`, `test_an_entry_the_window_test_cannot_read_is_an_unread_feed`, and through `converge.sh` the `unreadable` and `empty` arms of `test_a_venue_facing_run_is_refused_before_the_confirm_and_books_no_row`. The gate's every touch of a value the venue wrote, and the handler that holds it: the body's read and parse (`read_feed`'s `except Exception`); the reply's shape, an object, a list, its entries objects (`read_feed`'s checks); the merge by `id` (`read_feeds`, a list membership test that raises on no JSON value); `api_impacting`'s `id` lookup in `NOT_A_WINDOW`, its `components` walk and its regex over `name`, component names and update bodies (`windows_over`'s first `try`); the span's parse, its offsets and its comparison, and the `status` membership test (`windows_over`'s second `try`); `_named` and the record's `windows`, `.get` on an object and an f-string, which raise on no JSON value.
3. The read sits where nothing but a run reaching the confirm can trigger it — `test_a_check_or_a_run_with_no_terminal_reads_no_feed` — and refuses before the prompt with no row — the twelve refusal cases; the confirm waits at most 15 min, leaving the pass 45 min of the horizon, and its prompt names the wait — `test_a_confirm_not_typed_in_time_aborts_with_nothing_executed`, `test_the_confirm_waits_less_than_the_gates_horizon`, `test_the_confirm_s_wait_can_only_shorten`.
4. Every bypass is booked and counted — `test_the_override_admits_a_window_only_with_a_reason`, `test_an_override_over_a_clear_read_admitted_nothing`, `test_the_override_admits_a_feed_the_window_test_cannot_read`, `test_the_override_admits_the_run_and_the_row_books_that_it_did`, a stand-in feed's `feed_substituted` in `test_a_clear_feed_admits_the_run_and_records_the_read` and `test_only_kraken_s_own_feed_is_booked_as_no_substitute`, a stand-in gate's `gate_substituted` in `test_a_gate_found_through_zcrypto_repo_is_booked_as_a_stand_in` and its absence without the variable in `test_a_run_without_zcrypto_repo_books_no_stand_in_gate` (the writer's two ways to book it unconditionally, an argument always set and a condition always true, arms 2k and 2l), and the count's `test_kraken_window_bypasses_counts_an_overridden_stand_in_or_missing_read_and_nothing_else`, which also counts a venue-facing row carrying no `kraken_window` from the gate's merge into `develop` (`test_kraken_window_bypasses_counts_a_row_with_no_read_from_the_gate_s_merge_into_develop`), the pass of a `converge.sh` without the gate or a row appended by hand. The variables a test sets that `converge.sh` or its gate honours, each of which would move the verdict or what it judges unbooked: `ZCRYPTO_KRAKEN_FEED`, the feed read, booked as `feed_substituted`; `ZCRYPTO_REPO`, the gate itself, booked as `gate_substituted` by the row writer whatever the gate printed; `ZCRYPTO_CONFIRM_SECONDS`, the confirm's wait, which can only shorten it, so the pass still starts inside the horizon. `ZCRYPTO_ANSIBLE_DIR` and `ZCRYPTO_DEPLOY_LOG` move neither the gate nor its verdict.
5. No case reaches Kraken: the autouse fixture, and the census of spec D7.

---

### Task 1: The gate, `infra/scripts/kraken-window.py` (spec D2–D6)

**Files:**
- Create: `infra/scripts/kraken-window.py`
- Test: `tests/test_kraken_window.py`, `tests/test_scripts_have_tests.py` (reads every script under `infra/scripts/`)

**Interfaces:**
- Consumes: `deploy-log-audit.py`'s `FEED_URL`, `FEED_TIMEOUT_SECONDS`, `USER_AGENT`, `at`, `api_impacting`, `NO_VENUE_EXPOSURE`; `pins-converged.py`'s `inventory_groups` (the test alone).
- Produces: `kraken-window.py --limit <host> [--operands <RS-joined -e operands>]`, exit 0 admit and 1 refuse; stdout, on a venue-facing host, the record `{"feed", "feed_substituted", "override", "read_at", "verdict", "windows"}`; `ZCRYPTO_KRAKEN_FEED`; `kraken_window_override`; `HORIZON_SECONDS`. Task 2 calls it and holds its confirm under `HORIZON_SECONDS`, Task 3 counts its record's `override` and `feed_substituted`, the `gate_substituted` Task 2's row writer adds, and a venue-facing row with no record.

- [ ] **Step 1: Create `infra/scripts/kraken-window.py`**, then `chmod +x infra/scripts/kraken-window.py`, its own call:

```python
#!/usr/bin/env python3
"""converge.sh's Kraken window gate: may a converge of `--limit` run now, by Kraken's maintenance feeds read whole?

Exit 0 admits the run and exit 1 refuses it. A host in `deploy-log-audit.py`'s `NO_VENUE_EXPOSURE` is admitted
with nothing read and nothing printed, and every other host is venue-facing: the feed and its upcoming list are
read whole, a window open now or opening within `HORIZON_SECONDS` refuses the run, and so does a feed not read
whole, unless the run carries `kraken_window_override` with a reason. On a venue-facing host stdout is the record
of the read, and stderr the line the operator reads.

Which entries are API-impacting is `deploy-log-audit.py`'s `api_impacting`, `NOT_A_WINDOW` out. A window is an
entry whose scheduled span overlaps the read and the horizon after it, or whose status says it is under way.
`ZCRYPTO_KRAKEN_FEED` names another URL to read in place of the feed, its upcoming list where `upcoming_url` puts
it; a test hands it a `file://` one, and the record books any run that read one as `feed_substituted`.
"""

from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import os
import pathlib
import sys
import urllib.request

_SPEC = importlib.util.spec_from_file_location("deploy_log_audit", pathlib.Path(__file__).with_name("deploy-log-audit.py"))
audit = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(audit)

FEED_ENV = "ZCRYPTO_KRAKEN_FEED"
OVERRIDE = "kraken_window_override"
# How far past the read a window still refuses the run: the confirm's longest wait and the pass must fit inside it.
HORIZON_SECONDS = 3600
# The venue's word that a maintenance is under way, which holds past an overrun of its scheduled end.
UNDER_WAY = frozenset({"in_progress", "verifying"})


class Unread(Exception):
    """The feed was not read whole, or read as nothing a window can be ruled out by."""


def upcoming_url(url: str) -> str:
    """The feed's upcoming list: `.../scheduled-maintenances.json` -> `.../scheduled-maintenances/upcoming.json`."""
    return url.removesuffix(".json") + "/upcoming.json"


def read_feed(url: str, *, may_be_empty: bool = False) -> list[dict]:
    request = urllib.request.Request(url, headers={"User-Agent": audit.USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=audit.FEED_TIMEOUT_SECONDS) as response:
            payload = json.loads(response.read())
    except Exception as exc:  # a timeout, an HTTP error, a short body or a reply that is not JSON alike
        raise Unread(f"{url}: {type(exc).__name__}: {exc}") from exc
    entries = payload.get("scheduled_maintenances") if isinstance(payload, dict) else None
    if not isinstance(entries, list) or not (entries or may_be_empty):
        raise Unread(f"{url} carries no scheduled_maintenances entries")
    if not all(isinstance(entry, dict) for entry in entries):
        raise Unread(f"{url} carries an entry that is not an object")
    return entries


def read_feeds(url: str) -> list[dict]:
    """The feed's entries, then those of its upcoming list, which may be empty, whose `id` the feed does not carry."""
    entries = read_feed(url)
    ids = [entry.get("id") for entry in entries if entry.get("id") is not None]
    upcoming = read_feed(upcoming_url(url), may_be_empty=True)
    return entries + [entry for entry in upcoming if entry.get("id") is None or entry.get("id") not in ids]


def windows_over(entries: list[dict], now: dt.datetime) -> list[dict]:
    """The API-impacting entries that are a window for a run starting at `now`."""
    until = now + dt.timedelta(seconds=HORIZON_SECONDS)
    try:
        impacting = audit.api_impacting(entries)
    except (AttributeError, TypeError) as exc:
        raise Unread(f"the reply carries an entry the window test cannot read ({type(exc).__name__}: {exc})") from exc
    found = []
    for entry in impacting:
        try:
            begins, ends = audit.at(entry["scheduled_for"]), audit.at(entry["scheduled_until"])
            if begins.tzinfo is None or ends.tzinfo is None:
                raise ValueError("a stamp carries no offset")
            overlaps = begins <= until and ends >= now
            under_way = entry.get("status") in UNDER_WAY
        except (AttributeError, KeyError, TypeError, ValueError) as exc:
            raise Unread(f"the entry {entry.get('name')!r} has no readable span or status ({type(exc).__name__}: {exc})") from exc
        if overlaps or under_way:
            found.append(entry)
    return found


def override_reason(operands: str) -> object:
    """The value of the run's `kraken_window_override`, or None."""
    for operand in operands.split("\x1e"):
        if operand[:1] == "{":
            parsed = json.loads(operand)
            if OVERRIDE in parsed:
                return parsed[OVERRIDE]
    return None


def is_a_reason(value: object) -> bool:
    """A reason: a string of more than eight characters once stripped."""
    return isinstance(value, str) and len(value.strip()) > 8


def _named(entry: dict) -> str:
    return f"{entry.get('name')!r} {entry.get('scheduled_for')} to {entry.get('scheduled_until')} ({entry.get('status')}, id {entry.get('id')})"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--limit", required=True)
    parser.add_argument("--operands", default="", help="converge.sh's -e operands, joined by RS")
    args = parser.parse_args(argv)
    if args.limit in audit.NO_VENUE_EXPOSURE:
        return 0

    url = os.environ.get(FEED_ENV) or audit.FEED_URL
    now = dt.datetime.now(dt.timezone.utc)
    record = {
        "read_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "feed": url,
        "feed_substituted": url != audit.FEED_URL,
        "verdict": "clear",
        "windows": [],
        "override": False,
    }
    if record["feed_substituted"]:
        print(
            f"converge.sh: {FEED_ENV} stands in for Kraken's feed with {url}: the row books the read as a bypass", file=sys.stderr
        )
    try:
        found = windows_over(read_feeds(url), now)
    except Unread as exc:
        record["verdict"] = "unreadable"
        why = f"Kraken's maintenance feed was not read whole ({exc}), and an unread feed is no evidence the window is clear"
    else:
        if found:
            record["verdict"] = "window"
            record["windows"] = [entry.get("id") or entry.get("name") for entry in found]
            why = (
                f"{args.limit} speaks to the venue and a Kraken maintenance window is open or opens within "
                f"{HORIZON_SECONDS // 60} min: " + "; ".join(_named(entry) for entry in found)
            )
    if record["verdict"] == "clear":
        print(f"converge.sh: Kraken's maintenance feed read whole at {record['read_at']}: no window over this run", file=sys.stderr)
        print(json.dumps(record, sort_keys=True))
        return 0

    reason = override_reason(args.operands)
    if reason is not None and is_a_reason(reason):
        record["override"] = True
        print(f"converge.sh: {OVERRIDE} accepted: {reason} -- over: {why}", file=sys.stderr)
        print(json.dumps(record, sort_keys=True))
        return 0
    print(f"converge.sh: REFUSED -- {why}.", file=sys.stderr)
    if reason is not None:
        print(f"converge.sh: {OVERRIDE} is a reason of more than 8 characters, not {reason!r}", file=sys.stderr)
    print(
        f'converge.sh: wait it out and run the line again, or, on the owner\'s word, pass -e \'{{"{OVERRIDE}": "<why this cannot wait>"}}\'',
        file=sys.stderr,
    )
    if record["verdict"] == "window":
        print(
            "converge.sh: or, if the owner rules an entry no window, add its id to infra/scripts/deploy-log-audit.py's NOT_A_WINDOW",
            file=sys.stderr,
        )
    print(json.dumps(record, sort_keys=True))
    return 1


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 2: Create `tests/test_kraken_window.py`:**

```python
"""infra/scripts/kraken-window.py: the window converge.sh refuses a venue-facing run inside, judged against a feed read whole."""

from __future__ import annotations

import datetime as dt
import http.client
import importlib.util
import json
import pathlib
import re
import sys

import pytest
import yaml

REPO = pathlib.Path(__file__).resolve().parents[1]
NOW = dt.datetime(2026, 12, 1, 12, 0, tzinfo=dt.timezone.utc)


def _load(path: pathlib.Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


gate = _load(REPO / "infra" / "scripts" / "kraken-window.py", "kraken_window")
pins = _load(REPO / "infra" / "scripts" / "pins-converged.py", "pins_converged_for_the_gate")


def _stamp(moment: dt.datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _entry(begins_in_min: int, lasts_min: int, **fields) -> dict:
    begins = NOW + dt.timedelta(minutes=begins_in_min)
    return {
        "id": "w1ndow000000",
        "name": "Order Entry System Maintenance",
        "status": "scheduled",
        "components": [{"name": "WebSocket API"}],
        "scheduled_for": _stamp(begins),
        "scheduled_until": _stamp(begins + dt.timedelta(minutes=lasts_min)),
        **fields,
    }


def test_the_venue_facing_hosts_are_where_the_capture_engine_and_ops_roles_run():
    """The gate reads a host as venue-facing unless `NO_VENUE_EXPOSURE` names it; converge.sh's host set less that
    constant is held to the hosts the inventory places under the plays of `site.yml` that run those three roles."""
    groups = pins.inventory_groups(REPO)
    plays = yaml.safe_load((REPO / "infra" / "ansible" / "site.yml").read_text())
    speaking = {
        host
        for play in plays
        if {"capture", "engine", "ops"} & {r["role"] if isinstance(r, dict) else r for r in play.get("roles") or []}
        for host in groups[play["hosts"]]
    }
    script = (REPO / "infra" / "ansible" / "scripts" / "converge.sh").read_text()
    hosts = set(re.search(r'^HOSTS="([^"]*)"', script, re.MULTILINE).group(1).split())
    assert speaking == hosts - gate.audit.NO_VENUE_EXPOSURE == {"zcrypto", "zcrypto-red", "zcrypto-ops"}, speaking


@pytest.mark.parametrize(
    ("entry", "is_a_window"),
    [
        pytest.param(_entry(-30, 60), True, id="open-now"),
        pytest.param(_entry(59, 60), True, id="opens-inside-the-horizon"),
        pytest.param(_entry(61, 60), False, id="opens-past-the-horizon"),
        pytest.param(_entry(-120, 60, status="completed"), False, id="over"),
        pytest.param(_entry(-30, 60, status="completed"), True, id="completed-early-inside-its-span"),
        pytest.param(_entry(-120, 60, status="in_progress"), True, id="in-progress-past-its-span"),
        pytest.param(_entry(-120, 60, status="verifying"), True, id="verifying-past-its-span"),
        pytest.param(_entry(-30, 60, components=[], name="Spot REST API maintenance"), True, id="the-word-in-its-name"),
        pytest.param(
            _entry(-30, 60, components=[], name="Maintenance", incident_updates=[{"body": "WebSocket clients disconnect"}]),
            True,
            id="the-word-in-an-update",
        ),
        pytest.param(_entry(-30, 60, components=[{"name": "Website"}], name="Website restart"), False, id="no-api"),
        pytest.param(_entry(-30, 60, id="3zrrdvpscrx8"), False, id="ruled-not-a-window"),
    ],
)
def test_a_window_is_an_api_impacting_entry_over_the_run_or_under_way(entry, is_a_window):
    assert gate.windows_over([entry], NOW) == ([entry] if is_a_window else [])


@pytest.mark.parametrize(
    "entry",
    [
        pytest.param(_entry(-30, 60, scheduled_until=None), id="no-end"),
        pytest.param({k: v for k, v in _entry(-30, 60).items() if k != "scheduled_for"}, id="no-start-key"),
        pytest.param({k: v for k, v in _entry(-30, 60).items() if k != "scheduled_until"}, id="no-end-key"),
        pytest.param(_entry(-30, 60, scheduled_for="tomorrow"), id="not-an-instant"),
        pytest.param(_entry(-30, 60, scheduled_for="2026-12-01T11:30:00"), id="no-offset"),
        pytest.param(_entry(90, 60, scheduled_until="2026-12-01T14:30:00"), id="no-offset-on-the-end"),
        pytest.param(_entry(-120, 60, status=["in_progress"]), id="a-status-not-a-string"),
    ],
)
def test_an_api_impacting_entry_without_a_readable_span_is_an_unread_feed(entry):
    with pytest.raises(gate.Unread):
        gate.windows_over([entry], NOW)


@pytest.mark.parametrize(
    "entry",
    [
        pytest.param(_entry(-30, 60, components=None), id="components-null"),
        pytest.param(_entry(-30, 60, components=["WebSocket API"]), id="a-component-not-an-object"),
        pytest.param(_entry(-30, 60, components=[], name=None), id="name-null"),
        pytest.param(_entry(-30, 60, id=["w1ndow000000"]), id="an-id-not-a-string"),
    ],
)
def test_an_entry_the_window_test_cannot_read_is_an_unread_feed(entry):
    with pytest.raises(gate.Unread):
        gate.windows_over([entry], NOW)


class _ShortBody:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        raise http.client.IncompleteRead(b'{"scheduled_maintenances": [', 462)


def test_a_body_short_of_its_length_is_an_unread_feed(monkeypatch):
    monkeypatch.setattr(gate.urllib.request, "urlopen", lambda *args, **kwargs: _ShortBody())
    with pytest.raises(gate.Unread, match="IncompleteRead"):
        gate.read_feed(gate.audit.FEED_URL)


def test_the_upcoming_list_is_the_one_kraken_serves_beside_the_feed():
    assert gate.upcoming_url(gate.audit.FEED_URL) == "https://status.kraken.com/api/v2/scheduled-maintenances/upcoming.json"


EMPTY = '{"scheduled_maintenances": []}'


def _run(tmp_path, monkeypatch, capsys, body: str | None, *args: str, upcoming: str | None = EMPTY) -> tuple[int, dict | None, str]:
    path = tmp_path / "feed.json"
    if body is not None:
        path.write_text(body)
    if upcoming is not None:
        (tmp_path / "feed").mkdir(exist_ok=True)
        (tmp_path / "feed" / "upcoming.json").write_text(upcoming)
    monkeypatch.setenv(gate.FEED_ENV, path.as_uri())
    rc = gate.main(list(args))
    out, err = capsys.readouterr()
    return rc, (json.loads(out) if out else None), err


def _live(begins_in_min: int, lasts_min: int, **fields) -> str:
    begins = dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=begins_in_min)
    span = {"scheduled_for": _stamp(begins), "scheduled_until": _stamp(begins + dt.timedelta(minutes=lasts_min))}
    entry = {**_entry(0, 0), **span, **fields}
    return json.dumps({"scheduled_maintenances": [entry]})


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(None, id="absent"),
        pytest.param('{"scheduled_maintenances": [{"id": "a"', id="truncated"),
        pytest.param("<html>502 Bad Gateway</html>", id="not-json"),
        pytest.param('{"scheduled_maintenances": []}', id="empty"),
        pytest.param('{"page": {}}', id="no-entries"),
        pytest.param("[]", id="not-an-object"),
        pytest.param('{"scheduled_maintenances": ["Order Entry"]}', id="an-entry-not-an-object"),
        pytest.param(json.dumps({"scheduled_maintenances": [_entry(-30, 60, components=None)]}), id="components-null"),
        pytest.param(json.dumps({"scheduled_maintenances": [_entry(-30, 60, components=[], name=None)]}), id="name-null"),
    ],
)
def test_a_feed_not_read_whole_refuses_a_venue_facing_run(tmp_path, monkeypatch, capsys, body):
    rc, record, err = _run(tmp_path, monkeypatch, capsys, body, "--limit", "zcrypto-red")
    assert rc == 1, err
    assert (record["verdict"], record["override"]) == ("unreadable", False), record
    assert "REFUSED" in err and "no evidence the window is clear" in err, err


@pytest.mark.parametrize(
    "upcoming",
    [
        pytest.param(None, id="absent"),
        pytest.param("<html>502 Bad Gateway</html>", id="not-json"),
        pytest.param('{"page": {}}', id="no-entries"),
    ],
)
def test_an_upcoming_list_not_read_whole_refuses_a_venue_facing_run(tmp_path, monkeypatch, capsys, upcoming):
    rc, record, err = _run(tmp_path, monkeypatch, capsys, _live(-180, 60), "--limit", "zcrypto-red", upcoming=upcoming)
    assert (rc, record["verdict"]) == (1, "unreadable"), err
    assert "upcoming.json" in err, err


@pytest.mark.parametrize(
    "feed",
    [
        pytest.param(_live(-180, 60, id="0ver00000000"), id="a-window-only-the-upcoming-list-carries"),
        pytest.param(_live(-10, 60), id="a-window-both-carry"),
    ],
)
def test_the_upcoming_list_is_read_beside_the_feed_and_merged_by_id(tmp_path, monkeypatch, capsys, feed):
    rc, record, err = _run(tmp_path, monkeypatch, capsys, feed, "--limit", "zcrypto", upcoming=_live(-10, 60))
    assert (rc, record["verdict"], record["windows"]) == (1, "window", ["w1ndow000000"]), err


def test_a_host_with_no_venue_exposure_reads_nothing_and_prints_nothing(tmp_path, monkeypatch, capsys):
    assert _run(tmp_path, monkeypatch, capsys, None, "--limit", "zcrypto-mon") == (0, None, "")


def test_a_clear_feed_admits_the_run_and_records_the_read(tmp_path, monkeypatch, capsys):
    rc, record, err = _run(tmp_path, monkeypatch, capsys, _live(90, 60), "--limit", "zcrypto")
    assert rc == 0, err
    assert (record["verdict"], record["windows"], record["override"]) == ("clear", [], False), record
    assert (record["feed"], record["feed_substituted"]) == ((tmp_path / "feed.json").as_uri(), True), record
    assert "stands in for Kraken's feed" in err, err


def test_only_kraken_s_own_feed_is_booked_as_no_substitute(monkeypatch, capsys):
    monkeypatch.delenv(gate.FEED_ENV, raising=False)
    monkeypatch.setattr(gate, "read_feeds", lambda url: json.loads(_live(-180, 60))["scheduled_maintenances"])
    assert gate.main(["--limit", "zcrypto"]) == 0
    out, err = capsys.readouterr()
    assert (json.loads(out)["feed"], json.loads(out)["feed_substituted"]) == (gate.audit.FEED_URL, False), out
    assert "stands in" not in err, err


@pytest.mark.parametrize(
    ("reason", "admitted"),
    [
        pytest.param("the secondary's capture is down and cannot wait", True, id="a-reason"),
        pytest.param("urgent", False, id="too-short"),
        pytest.param("    x    ", False, id="padded"),
        pytest.param(True, False, id="a-boolean"),
    ],
)
def test_the_override_admits_a_window_only_with_a_reason(tmp_path, monkeypatch, capsys, reason, admitted):
    operands = "converge_primary=true\x1e" + json.dumps({gate.OVERRIDE: reason})
    rc, record, err = _run(tmp_path, monkeypatch, capsys, _live(-10, 60), "--limit", "zcrypto", "--operands", operands)
    assert (rc, record["verdict"], record["windows"], record["override"]) == (
        0 if admitted else 1,
        "window",
        ["w1ndow000000"],
        admitted,
    ), err
    assert ("accepted" in err) is admitted and ("REFUSED" in err) is not admitted, err


def test_an_override_over_a_clear_read_admitted_nothing(tmp_path, monkeypatch, capsys):
    operands = json.dumps({gate.OVERRIDE: "the secondary's capture is down and cannot wait"})
    rc, record, _err = _run(tmp_path, monkeypatch, capsys, _live(90, 60), "--limit", "zcrypto", "--operands", operands)
    assert (rc, record["verdict"], record["override"]) == (0, "clear", False), record


def test_the_override_admits_a_feed_the_window_test_cannot_read(tmp_path, monkeypatch, capsys):
    body = json.dumps({"scheduled_maintenances": [_entry(-30, 60, components=None)]})
    operands = json.dumps({gate.OVERRIDE: "the secondary's capture is down and cannot wait"})
    rc, record, err = _run(tmp_path, monkeypatch, capsys, body, "--limit", "zcrypto-red", "--operands", operands)
    assert (rc, record["verdict"], record["override"]) == (0, "unreadable", True), err
```

- [ ] **Step 3: Run it under both interpreters.** `uv run pytest tests/test_kraken_window.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt` prints `48 passed in 0.15s`. Then, its own call, `mkdir -p .tmp/implementer/feed && cp tests/fixtures/kraken_scheduled_maintenances.json .tmp/implementer/feed.json && echo '{"scheduled_maintenances": []}' > .tmp/implementer/feed/upcoming.json`; then, one call per interpreter, `ZCRYPTO_KRAKEN_FEED="file://$PWD/.tmp/implementer/feed.json" python3 infra/scripts/kraken-window.py --limit zcrypto-red; echo "rc=$?"` and the same with `/usr/bin/python3`, each printing, on stderr, `converge.sh: ZCRYPTO_KRAKEN_FEED stands in for Kraken's feed with <the URL>: the row books the read as a bypass` and `converge.sh: Kraken's maintenance feed read whole at <now>: no window over this run`, on stdout the record with `"feed_substituted": true` and `"verdict": "clear"`, and `rc=0`: the gate runs under the interpreter `converge.sh` finds and under `/usr/bin/python3`. These two runs are once; what holds the standard-library constraint after them is the case the owner's word of 2026-11-29 (by 23:12:07Z), verbatim, "Fold into the build (Recommended)", rules into the build: "the build's Task 1 adds a test that runs the gate's import of infra/scripts/deploy-log-audit.py under /usr/bin/python3, never the venv, proven by mutate-probe with a third-party import added; a binding ruling for the SDD loop's Task 1 implementer and reviewer, no plan round." Its implementer writes that case into `tests/test_kraken_window.py` before Step 4's commit and its arm into Step 5's verdicts; the figures in Steps 3 and 4 are read without it.

- [ ] **Step 4: Commit** `feat(scripts): kraken-window.py judges a converge against Kraken's maintenance feed read whole`, after the gate and the per-commit run, its task test files `tests/test_kraken_window.py tests/test_scripts_have_tests.py` (`53 passed in 0.18s` in the scratch run).

- [ ] **Step 5: Probes**, on Step 4's tree, the file `infra/scripts/kraken-window.py`, the test file `tests/test_kraken_window.py`:

| Arm | Pattern | Mutation | `-k` |
|---|---|---|---|
| 1a the horizon dropped | `until = now + dt.timedelta(seconds=HORIZON_SECONDS)` | `s/until = now + dt.timedelta(seconds=HORIZON_SECONDS)/until = now/` | `test_a_window_is_an_api_impacting_entry_over_the_run_or_under_way` |
| 1b the venue's under-way status dropped | `if overlaps or under_way:` | `s/if overlaps or under_way:/if overlaps:/` | `test_a_window_is_an_api_impacting_entry_over_the_run_or_under_way` |
| 1c an empty feed read as clear | `if not isinstance(entries, list) or not (entries or may_be_empty):` | `s/ or not (entries or may_be_empty):/:/` | `test_a_feed_not_read_whole_refuses_a_venue_facing_run` |
| 1d any override a reason | `return isinstance(value, str) and len(value.strip()) > 8` | `s/return isinstance(value, str) and len(value.strip()) > 8/return True/` | `test_the_override_admits_a_window_only_with_a_reason` |
| 1e venue exposure inverted | `if args.limit in audit.NO_VENUE_EXPOSURE:` | `s/if args.limit in audit.NO_VENUE_EXPOSURE:/if args.limit not in audit.NO_VENUE_EXPOSURE:/` | `no_venue_exposure or clear_feed` |
| 1f an unreadable span skipped | `raise Unread(f"the entry` | `s/raise Unread(f"the entry/continue  # f"the entry/` | `test_an_api_impacting_entry_without_a_readable_span_is_an_unread_feed` |
| 1g the override not booked | `record["override"] = True` | `s/record\["override"\] = True/record["override"] = False/` | `test_the_override_admits_a_window_only_with_a_reason` |
| 1h the read's catch narrowed to the audit's | `    except Exception as exc:  # a timeout` | `s/    except Exception as exc:  # a timeout/    except (OSError, ValueError) as exc:  # a timeout/` | `test_a_body_short_of_its_length_is_an_unread_feed` |
| 1i the end's offset unchecked | `if begins.tzinfo is None or ends.tzinfo is None:` | `s/if begins.tzinfo is None or ends.tzinfo is None:/if begins.tzinfo is None:/` | `test_an_api_impacting_entry_without_a_readable_span_is_an_unread_feed` |
| 1j a malformed entry escapes the window test | `    except (AttributeError, TypeError) as exc:` | `s/    except (AttributeError, TypeError) as exc:/    except KeyError as exc:/` | `window_test_cannot_read` |
| 1k the upcoming list not read | `    upcoming = read_feed(upcoming_url(url), may_be_empty=True)` | `s/    upcoming = read_feed(upcoming_url(url), may_be_empty=True)/    upcoming = []/` | `upcoming` |
| 1l the lists merged without the `id` test | ` if entry.get("id") is None or entry.get("id") not in ids]` | `s/ if entry.get("id") is None or entry.get("id") not in ids\]/]/` | `test_the_upcoming_list_is_read_beside_the_feed_and_merged_by_id` |
| 1m a stand-in feed not booked | `"feed_substituted": url != audit.FEED_URL,` | `s/"feed_substituted": url != audit.FEED_URL,/"feed_substituted": False,/` | `test_a_clear_feed_admits_the_run_and_records_the_read` |
| 1n a missing bound escapes the span's catch | `        except (AttributeError, KeyError, TypeError, ValueError) as exc:` | `s/except (AttributeError, KeyError, TypeError, ValueError) as exc:/except (AttributeError, TypeError, ValueError) as exc:/` | `test_an_api_impacting_entry_without_a_readable_span_is_an_unread_feed` |
| 1o a padded reason measured unstripped | `len(value.strip()) > 8` | `s/len(value.strip()) > 8/len(value) > 8/` | `test_the_override_admits_a_window_only_with_a_reason` |

Each printed `mutate-probe: KILLED (control proven, tree restored byte-identically)` in the scratch run. Commit the verdicts `test(scripts): the Kraken window gate's probe verdicts`.

### Task 2: `converge.sh` runs the gate before its confirm (spec D1, D5–D7)

**Files:**
- Modify: `infra/ansible/scripts/converge.sh`
- Test: `tests/test_converge_sh.py`

**Interfaces:**
- Consumes: Task 1's `kraken-window.py` and its record.
- Produces: rc 5; the confirm's wait, `CONFIRM_SECONDS`, which `ZCRYPTO_CONFIRM_SECONDS` can only shorten and the prompt names; `kraken_window_override` in `OVERRIDES`; the row's `kraken_window`, with `gate_substituted` when `ZCRYPTO_REPO` is set, which Task 3 counts.

- [ ] **Step 1: `infra/ansible/scripts/converge.sh`.** Each left fence below matches once and is replaced by the fence after it.

```bash
# | rc 3 confirm-abort / no tty | rc 4 preview failed | else the real pass's own exit.
```

```bash
# | rc 3 confirm-abort, a confirm not typed in time / no tty | rc 4 preview failed | rc 5 refused by Kraken's
# maintenance feed, before the confirm | after the confirm, the real pass's own exit, whatever its code.
```

```bash
OVERRIDES="canary_override pins_override engine_window_override arming_override alloy_override engine_preflight_override"
```

```bash
# `kraken_window_override` is for the Kraken gate below, which is handed every -e operand.
OVERRIDES="canary_override pins_override engine_window_override arming_override alloy_override engine_preflight_override kraken_window_override"
```

```bash
# The reason's length is the roles' gate; here it only has to parse and name an override.
```

```bash
# Here an override only has to parse and name itself; whatever reads it judges the reason.
```

```bash
printf 'Type the --limit value (%s) to converge, anything else aborts: ' "$LIMIT" > /dev/tty
```

```bash
# Kraken's maintenance feed, read whole by the gate immediately before the confirm: a venue-facing run inside a
# window, or on a feed not read whole, stops here with nothing executed. Its stdout is the row's `kraken_window`.
KWIN="$(python3 "$REPO/infra/scripts/kraken-window.py" --limit "$LIMIT" --operands "$EV")" || {
  echo "converge.sh: refused before the confirm — nothing executed" >&2
  exit 5
}
# The confirm waits at most CONFIRM_SECONDS, so the pass starts inside the gate's horizon. ZCRYPTO_CONFIRM_SECONDS
# can only shorten the wait: a value above it, or one `[` cannot compare as an integer, waits CONFIRM_SECONDS.
CONFIRM_SECONDS=900
WAIT="${ZCRYPTO_CONFIRM_SECONDS:-$CONFIRM_SECONDS}"
[ "$WAIT" -le "$CONFIRM_SECONDS" ] 2>/dev/null || WAIT="$CONFIRM_SECONDS"
printf 'Type the --limit value (%s) within %s s to converge, anything else aborts: ' "$LIMIT" "$WAIT" > /dev/tty
```

```bash
IFS= read -r reply < /dev/tty || reply=""
```

```bash
# `read -t 0` returns 0 with input waiting and assigns nothing, so the reply starts empty and aborts.
reply=""
IFS= read -r -t "$WAIT" reply < /dev/tty || {
  waited=$?
  reply=""
  [ "$waited" -le 128 ] || printf '\nconverge.sh: no confirm typed within %s s\n' "$WAIT" >&2
}
```

```bash
python3 - "$LOG" "$PLAYBOOK" "$LIMIT" "$TAGS" "$REV" "$DIRTY" "$rc" "$EV" "$ADIR" "$SKIP" "$WREC" -- "$PLAYBOOK" "$@" <<'PYREC' || echo "converge.sh: RECORD FAILED — append the line above to docs/reference/deploy-log.jsonl by hand" >&2
```

```bash
python3 - "$LOG" "$PLAYBOOK" "$LIMIT" "$TAGS" "$REV" "$DIRTY" "$rc" "$EV" "$ADIR" "$SKIP" "$WREC" "$KWIN" "${ZCRYPTO_REPO:-}" -- "$PLAYBOOK" "$@" <<'PYREC' || echo "converge.sh: RECORD FAILED — append the line above to docs/reference/deploy-log.jsonl by hand" >&2
```

```python
log, playbook, limit, tags, rev, dirty, rc, ev, adir, skip, wrec = sys.argv[1:12]
```

```python
log, playbook, limit, tags, rev, dirty, rc, ev, adir, skip, wrec, kwin, zcrypto_repo = sys.argv[1:14]
```

```python
if preflight is not None:
    rec["preflight"] = preflight
```

```python
if preflight is not None:
    rec["preflight"] = preflight
# The Kraken gate's stdout; empty, it books no record of the gate's.
if kwin:
    try:
        parsed = json.loads(kwin)
    except ValueError:
        parsed = None
    if isinstance(parsed, dict):
        rec["kraken_window"] = parsed
    else:
        print(f"converge.sh: KRAKEN WINDOW RECORD UNREADABLE — the row goes without the gate's record: {kwin!r}", file=sys.stderr)
# A gate found through ZCRYPTO_REPO is another tree's, not this one's: a bypass booked whatever it printed, on any host.
if zcrypto_repo:
    rec.setdefault("kraken_window", {})["gate_substituted"] = True
```

- [ ] **Step 2: `tests/test_converge_sh.py`.** Each left fence matches once and is replaced by the fence after it.

```python
import importlib.util
import os
```

```python
import datetime
import importlib.util
import os
```

```python
    assert not wrote, f"a real pass wrote {wrote}: pin ZCRYPTO_DEPLOY_LOG in tmp_path"
```

```python
    assert not wrote, f"a real pass wrote {wrote}: pin ZCRYPTO_DEPLOY_LOG in tmp_path"


@pytest.fixture(autouse=True)
def _the_feed_is_a_file_never_kraken(tmp_path, monkeypatch):
    """Every runner here hands the child pytest's `os.environ`, so a run past the preview reads this clear feed and no
    case reaches status.kraken.com; `ZCRYPTO_REPO` is this checkout, the harness's copy of the script sitting outside it."""
    monkeypatch.setenv("ZCRYPTO_KRAKEN_FEED", _feed(tmp_path / "clear-feed", _entry(-180, 60)))
    monkeypatch.setenv("ZCRYPTO_REPO", str(SCRIPT.parents[3]))
```

```python
    full_env = {"ZCRYPTO_DEPLOY_LOG": str(log), **(env or {})}
    for k, v in full_env.items():
        os.environ[k] = v
    try:
        rc, out = run_with_tty(script, args, reply)
    finally:
        for k in full_env:
            os.environ.pop(k, None)
```

```python
    full_env = {"ZCRYPTO_DEPLOY_LOG": str(log), **(env or {})}
    saved = {k: os.environ.get(k) for k in full_env}
    for k, v in full_env.items():
        os.environ[k] = v
    try:
        rc, out = run_with_tty(script, args, reply)
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
```

```python
    (["-e", "alloy_override=a reason"], "the Alloy override as k=v, which truncates at the space", "an override is a reason"),
```

```python
    (["-e", "alloy_override=a reason"], "the Alloy override as k=v, which truncates at the space", "an override is a reason"),
    (
        ["-e", "kraken_window_override=a reason"],
        "the Kraken override as k=v, which truncates at the space",
        "an override is a reason",
    ),
```

```python
        ([], "zcrypto", {"FAKE_RUN_RC_REAL": "7"}, 7),
```

```python
        ([], "zcrypto", {"FAKE_RUN_RC_REAL": "7"}, 7),
        ([], "zcrypto", {"ZCRYPTO_KRAKEN_FEED": "file:///nonexistent/feed.json"}, 5),
```

Then append to the end of the file, after two blank lines:

```python
# --- Kraken's maintenance feed: read whole before the confirm, a venue-facing run refused inside a window ----------


def _feed(directory, *entries) -> str:
    """The feed's `file://` URL, its upcoming list written empty beside it where the gate reads that list."""
    (directory / "feed").mkdir(parents=True, exist_ok=True)
    (directory / "feed" / "upcoming.json").write_text(json.dumps({"scheduled_maintenances": []}))
    path = directory / "feed.json"
    path.write_text(json.dumps({"scheduled_maintenances": list(entries)}))
    return path.as_uri()


def _entry(begins_in_min: int, lasts_min: int, *, status: str = "scheduled") -> dict:
    begins = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=begins_in_min)
    ends = begins + datetime.timedelta(minutes=lasts_min)
    return {
        "id": "w1ndow000000",
        "name": "Spot WebSocket API maintenance",
        "status": status,
        "components": [{"name": "WebSocket API"}],
        "scheduled_for": begins.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "scheduled_until": ends.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
    }


REASON = "the secondary's capture is down and its fix cannot wait for the window"


@pytest.mark.parametrize(
    "feed",
    [
        pytest.param(lambda tmp_path: _feed(tmp_path, _entry(-10, 60, status="in_progress")), id="open-now"),
        pytest.param(lambda tmp_path: _feed(tmp_path, _entry(30, 60)), id="opens-within-the-horizon"),
        pytest.param(lambda tmp_path: (tmp_path / "no-such-feed.json").as_uri(), id="unreadable"),
        pytest.param(lambda tmp_path: _feed(tmp_path), id="empty"),
    ],
)
@pytest.mark.parametrize("limit", ["zcrypto", "zcrypto-red", "zcrypto-ops"])
def test_a_venue_facing_run_is_refused_before_the_confirm_and_books_no_row(tmp_path, monkeypatch, feed, limit):
    monkeypatch.setenv("ZCRYPTO_KRAKEN_FEED", feed(tmp_path))
    rc, out, log = run_recording(tmp_path, ["site.yml", "--limit", limit], reply=limit)
    assert rc == 5, out
    assert "REFUSED" in out and "kraken_window_override" in out, out
    assert "Type the --limit value" not in out, out
    assert len(invocations(tmp_path)) == 1  # the preview alone
    assert not log.exists()


def test_a_window_beyond_the_horizon_admits_the_run_and_the_row_books_the_read(tmp_path, monkeypatch):
    feed = _feed(tmp_path, _entry(90, 60))
    monkeypatch.setenv("ZCRYPTO_KRAKEN_FEED", feed)
    rc, out, log = run_recording(tmp_path, ["site.yml", "--limit", "zcrypto-red"])
    assert rc == 0, out
    assert len(invocations(tmp_path)) == 2
    booked = json.loads(log.read_text().splitlines()[0])["kraken_window"]
    assert (booked["verdict"], booked["windows"], booked["override"], booked["feed"]) == ("clear", [], False, feed), booked


@pytest.mark.parametrize(
    ("feed", "verdict", "windows"),
    [
        pytest.param(lambda tmp_path: _feed(tmp_path, _entry(-10, 60)), "window", ["w1ndow000000"], id="window"),
        pytest.param(lambda tmp_path: (tmp_path / "no-such-feed.json").as_uri(), "unreadable", [], id="unreadable"),
    ],
)
def test_the_override_admits_the_run_and_the_row_books_that_it_did(tmp_path, monkeypatch, feed, verdict, windows):
    monkeypatch.setenv("ZCRYPTO_KRAKEN_FEED", feed(tmp_path))
    rc, out, log = run_recording(
        tmp_path, ["site.yml", "--limit", "zcrypto-red", "-e", json.dumps({"kraken_window_override": REASON})]
    )
    assert rc == 0, out
    assert f"kraken_window_override accepted: {REASON}" in out, out
    rec = json.loads(log.read_text().splitlines()[0])
    assert rec["extra_vars"] == {"kraken_window_override": REASON}, rec
    booked = rec["kraken_window"]
    assert (booked["verdict"], booked["windows"], booked["override"]) == (verdict, windows, True), booked


def test_an_override_that_is_no_reason_is_refused_inside_a_window(tmp_path, monkeypatch):
    monkeypatch.setenv("ZCRYPTO_KRAKEN_FEED", _feed(tmp_path, _entry(-10, 60)))
    rc, out, log = run_recording(
        tmp_path, ["site.yml", "--limit", "zcrypto-red", "-e", json.dumps({"kraken_window_override": "urgent"})]
    )
    assert rc == 5, out
    assert "is a reason of more than 8 characters" in out, out
    assert not log.exists()


def test_a_host_with_no_venue_exposure_reads_no_feed_and_books_no_read(tmp_path, monkeypatch):
    monkeypatch.setenv("ZCRYPTO_KRAKEN_FEED", (tmp_path / "no-such-feed.json").as_uri())
    rc, out, log = run_recording(tmp_path, ["site.yml", "--limit", "zcrypto-mon"], reply="zcrypto-mon")
    assert rc == 0, out
    # The autouse fixture's ZCRYPTO_REPO books the stand-in gate's mark; no read is booked beside it.
    assert json.loads(log.read_text().splitlines()[0])["kraken_window"] == {"gate_substituted": True}


@pytest.mark.parametrize(("args", "rc"), [(["--check"], 0), ([], 3)])
def test_a_check_or_a_run_with_no_terminal_reads_no_feed(tmp_path, monkeypatch, args, rc):
    monkeypatch.setenv("ZCRYPTO_KRAKEN_FEED", (tmp_path / "no-such-feed.json").as_uri())
    r = run_no_tty(make_harness(tmp_path), ["site.yml", "--limit", "zcrypto-red", *args])
    assert r.returncode == rc, r.stderr
    assert "Kraken" not in r.stderr, r.stderr


def _confirm_seconds() -> int:
    return int(re.search(r"^CONFIRM_SECONDS=([0-9]+)$", SCRIPT.read_text(), re.MULTILINE).group(1))


def test_the_confirm_waits_less_than_the_gates_horizon():
    spec = importlib.util.spec_from_file_location(
        "kraken_window_for_the_confirm", SCRIPT.parents[2] / "scripts" / "kraken-window.py"
    )
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)
    assert gate.HORIZON_SECONDS - _confirm_seconds() >= 45 * 60, (_confirm_seconds(), gate.HORIZON_SECONDS)


@pytest.mark.parametrize(("asked", "waits"), [("86400", None), ("not a number", None), ("30", 30)])
def test_the_confirm_s_wait_can_only_shorten(tmp_path, asked, waits):
    rc, out, _log = run_recording(tmp_path, ["site.yml", "--limit", "zcrypto-red"], env={"ZCRYPTO_CONFIRM_SECONDS": asked})
    assert rc == 0, out
    assert f"(zcrypto-red) within {waits or _confirm_seconds()} s to converge" in out, out


def test_a_confirm_not_typed_in_time_aborts_with_nothing_executed(tmp_path, monkeypatch):
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    monkeypatch.setenv("ZCRYPTO_CONFIRM_SECONDS", "1")
    script = make_harness(tmp_path)
    rc = run_with_ctty_but_piped_stdin(script, ["site.yml", "--limit", "zcrypto-red"], "zcrypto-red", deadline=10.0)
    assert rc == 3
    assert len(invocations(tmp_path)) == 1  # the preview alone


def _a_gate_printing(tmp_path, printed: str) -> dict:
    gate = tmp_path / "tree" / "infra" / "scripts" / "kraken-window.py"
    gate.parent.mkdir(parents=True)
    gate.write_text(f"print({printed!r})\n")
    return {"ZCRYPTO_REPO": str(tmp_path / "tree")}


@pytest.mark.parametrize("printed", ["not json", "[]"])
def test_a_gate_record_that_is_no_object_is_said_and_not_booked(tmp_path, printed):
    rc, out, log = run_recording(tmp_path, ["site.yml", "--limit", "zcrypto-red"], env=_a_gate_printing(tmp_path, printed))
    assert rc == 0, out
    assert "KRAKEN WINDOW RECORD UNREADABLE" in out, out
    assert json.loads(log.read_text().splitlines()[0])["kraken_window"] == {"gate_substituted": True}


@pytest.mark.parametrize("printed", ["", "{}", '{"gate_substituted": false, "verdict": "clear"}'])
def test_a_gate_found_through_zcrypto_repo_is_booked_as_a_stand_in(tmp_path, printed):
    rc, out, log = run_recording(tmp_path, ["site.yml", "--limit", "zcrypto-red"], env=_a_gate_printing(tmp_path, printed))
    assert rc == 0, out
    assert json.loads(log.read_text().splitlines()[0])["kraken_window"]["gate_substituted"] is True


def test_a_run_without_zcrypto_repo_books_no_stand_in_gate(tmp_path, monkeypatch):
    _clear_deploy_env(monkeypatch)
    monkeypatch.delenv("ZCRYPTO_REPO")
    log = tmp_path / "deploy-log.jsonl"
    monkeypatch.setenv("ZCRYPTO_DEPLOY_LOG", str(log))
    _a_gate_printing(tmp_path, '{"verdict": "clear"}')
    harness = tmp_path / "tree" / "a" / "b" / "c"
    harness.mkdir(parents=True)
    rc, out = run_with_tty(make_harness(harness), ["site.yml", "--limit", "zcrypto-red"], "zcrypto-red")
    assert rc == 0, out
    assert json.loads(log.read_text().splitlines()[0])["kraken_window"] == {"verdict": "clear"}


def test_a_gate_that_cannot_run_refuses_before_the_confirm(tmp_path):
    rc, out, log = run_recording(tmp_path, ["site.yml", "--limit", "zcrypto-red"], env={"ZCRYPTO_REPO": str(tmp_path / "no-tree")})
    assert rc == 5, out
    assert "refused before the confirm" in out and "Type the --limit value" not in out, out
    assert not log.exists()
```

- [ ] **Step 3: Run the file.** `uv run pytest tests/test_converge_sh.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt` prints `161 passed, 106 warnings in 18.80s` (at `8a086e785`: `128 passed, 77 warnings in 10.18s`).

- [ ] **Step 4: Commit** `feat(infra): converge.sh refuses a venue-facing run inside a Kraken window before its confirm`, after the gate and the per-commit run, its task test file `tests/test_converge_sh.py` (`4600 passed, 1 skipped, 154 warnings in 258.12s (0:04:18)` in the scratch run).

- [ ] **Step 5: Probes**, on Step 4's tree, the file `infra/ansible/scripts/converge.sh`, the test file `tests/test_converge_sh.py`:

| Arm | Pattern | Mutation | `-k` |
|---|---|---|---|
| 2a the gate not run | `KWIN="$(python3 "$REPO/infra/scripts/kraken-window.py" --limit "$LIMIT" --operands "$EV")" \|\| {` | `s/^KWIN="$(python3 "$REPO\/infra\/scripts\/kraken-window.py" --limit "$LIMIT" --operands "$EV")" \|\| {$/KWIN="" \|\| {/` | `test_a_venue_facing_run_is_refused_before_the_confirm_and_books_no_row` |
| 2b the operands not handed over | ` --operands "$EV"` | `s/ --operands "$EV"//` | `test_the_override_admits_the_run_and_the_row_books_that_it_did` |
| 2c the read not booked | `        rec["kraken_window"] = parsed` | `s/^        rec\["kraken_window"\] = parsed$/        pass/` | `test_a_window_beyond_the_horizon_admits_the_run_and_the_row_books_the_read` |
| 2d the read moved above the preview | `echo "== preview: --check --diff =="` | `s/^echo "== preview: --check --diff =="$/python3 "$REPO\/infra\/scripts\/kraken-window.py" --limit "$LIMIT" >\/dev\/null \|\| exit 5\necho "== preview: --check --diff =="/` | `test_a_check_or_a_run_with_no_terminal_reads_no_feed` |
| 2e a record that is no object booked | `    if isinstance(parsed, dict):` | `s/^    if isinstance(parsed, dict):$/    if parsed is not None:/` | `test_a_gate_record_that_is_no_object_is_said_and_not_booked` |
| 2f the confirm's wait unbounded | ` -t "$WAIT"` | `s/ -t "$WAIT"//` | `test_a_confirm_not_typed_in_time_aborts_with_nothing_executed` |
| 2g the wait past the horizon | `CONFIRM_SECONDS=900` | `s/^CONFIRM_SECONDS=900$/CONFIRM_SECONDS=3600/` | `test_the_confirm_waits_less_than_the_gates_horizon` |
| 2m the wait inside the horizon but short of its 45 min | `CONFIRM_SECONDS=900` | `s/^CONFIRM_SECONDS=900$/CONFIRM_SECONDS=1800/` | `test_the_confirm_waits_less_than_the_gates_horizon` |
| 2h the wait lengthened past its bound | `[ "$WAIT" -le "$CONFIRM_SECONDS" ] 2>/dev/null \|\| WAIT="$CONFIRM_SECONDS"` | `s/^\[ "$WAIT" -le "$CONFIRM_SECONDS" \] 2>\/dev\/null \|\| WAIT="$CONFIRM_SECONDS"$/:/` | `test_the_confirm_s_wait_can_only_shorten` |
| 2i a stand-in gate not booked | `    rec.setdefault("kraken_window", {})["gate_substituted"] = True` | `s/^    rec.setdefault("kraken_window", {})\["gate_substituted"\] = True$/    pass/` | `test_a_gate_found_through_zcrypto_repo_is_booked_as_a_stand_in` |
| 2j `ZCRYPTO_REPO` not handed to the writer | ` "$KWIN" "${ZCRYPTO_REPO:-}"` | `s/ "$KWIN" "${ZCRYPTO_REPO:-}"/ "$KWIN" ""/` | `test_a_gate_found_through_zcrypto_repo_is_booked_as_a_stand_in` |
| 2k the writer handed a tree that is always set | ` "$KWIN" "${ZCRYPTO_REPO:-}"` | `s/ "$KWIN" "${ZCRYPTO_REPO:-}"/ "$KWIN" "$REPO"/` | `test_a_run_without_zcrypto_repo_books_no_stand_in_gate` |
| 2l a stand-in gate booked unconditionally | `if zcrypto_repo:` | `s/^if zcrypto_repo:$/if True:/` | `test_a_run_without_zcrypto_repo_books_no_stand_in_gate` |

The table escapes each `|` as `\|`; the command takes it bare. Each printed `mutate-probe: KILLED (control proven, tree restored byte-identically)` in the scratch run. Commit the verdicts `test(infra): converge.sh's Kraken window probe verdicts`.

### Task 3: `kraken-window-bypasses` joins the count the refusal does not retire (spec D8)

**Files:**
- Modify: `infra/scripts/count-list.sh`
- Test: `tests/test_count_list.py`

**Interfaces:**
- Consumes: the row's `kraken_window`, its `override`, `feed_substituted` and `gate_substituted` (Task 2); `deploy-log-audit.py`'s `NO_VENUE_EXPOSURE`; the first-parent `develop` commit that adds `infra/scripts/kraken-window.py`, the gate's merge.
- Produces: the entry `kraken-window-bypasses`, which Task 4's bullet names.

- [ ] **Step 1: `infra/scripts/count-list.sh`.** Each left fence matches once and is replaced by the fence after it.

```bash
# COUNT_LIST_FEED_SNAPSHOT is the snapshot arm of the audit: set it and the count reads a recorded
# feed instead of the network, which is how a test runs this line and how a rolled feed keeps its
# coverage. Unset, the count is the live feed, as the corpus states it.
# retire when: infra/ansible/scripts/converge.sh reads the scheduled-maintenances feed whole and refuses a venue-facing run inside a window, the refusal replacing this count
c_converges_inside_a_kraken_window() {
  local feed=()
  if [ -n "${COUNT_LIST_FEED_SNAPSHOT:-}" ]; then feed=(--from-snapshot "$COUNT_LIST_FEED_SNAPSHOT"); fi
  # `--venue-facing` is the rule's own set; the audit's unnarrowed arm still reports every row.
  uv run python infra/scripts/deploy-log-audit.py maintenance --venue-facing "${feed[@]}" | sed -n 's/^rows inside an API-impacting window \([0-9][0-9]*\) of .*/\1/p'
}
```

```bash
# COUNT_LIST_FEED_SNAPSHOT is the snapshot arm of the audit: set it and the count reads a recorded
# feed instead of the network, which is how a test runs this line and how a rolled feed keeps its
# coverage. Unset, the count is the live feed, as the corpus states it.
# retire when: the fleet rule's Kraken window bullet is gone — kraken-window.py judges its read, never the row, so a window published after the read, or a pass outlasting the gate's horizon, still lands a row inside one
c_converges_inside_a_kraken_window() {
  local feed=()
  if [ -n "${COUNT_LIST_FEED_SNAPSHOT:-}" ]; then feed=(--from-snapshot "$COUNT_LIST_FEED_SNAPSHOT"); fi
  # `--venue-facing` is the rule's own set; the audit's unnarrowed arm still reports every row.
  uv run python infra/scripts/deploy-log-audit.py maintenance --venue-facing "${feed[@]}" | sed -n 's/^rows inside an API-impacting window \([0-9][0-9]*\) of .*/\1/p'
}

# The Kraken window's bypasses: the rows whose `kraken_window` books an admitting override or a stand-in feed or gate,
# and the rows on a host outside `NO_VENUE_EXPOSURE` that carry none, a bypass no override names, a row appended by
# hand among them -- these from the gate's merge, the commit date of the oldest first-parent `develop` commit adding
# kraken-window.py, and none before `develop` has one. The constant is read at run time: a change to it re-judges rows.
# retire when: infra/scripts/kraken-window.py is gone — no Kraken window gate left to bypass
c_kraken_window_bypasses() {
  local since quiet added landed=""
  since="$(round_closed_at)" || return 2
  quiet="$(uv run python -c 'import importlib.util, json; s = importlib.util.spec_from_file_location("audit", "infra/scripts/deploy-log-audit.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); print(json.dumps(sorted(m.NO_VENUE_EXPOSURE)))')" || return 2
  added="$(git log --first-parent --diff-filter=A --format=%cI develop -- infra/scripts/kraken-window.py | tail -n 1)" || return 2
  if [ -n "$added" ]; then landed="$(date -u -d "$added" +%Y-%m-%dT%H:%M:%SZ)" || return 2; fi
  jq -s --arg since "$since" --arg landed "$landed" --argjson quiet "$quiet" 'map(select(($since == "" or (.ts | fromdate) >= ($since | fromdate)) and (.kraken_window.override == true or .kraken_window.feed_substituted == true or .kraken_window.gate_substituted == true or ($landed != "" and (.ts | fromdate) >= ($landed | fromdate) and (has("kraken_window") | not) and (.limit | IN($quiet[]) | not))))) | length' "${COUNT_LIST_DEPLOY_LOG:-docs/reference/deploy-log.jsonl}"
}
```

```bash
  emit "converges-inside-a-kraken-window" c_converges_inside_a_kraken_window
```

```bash
  emit "converges-inside-a-kraken-window" c_converges_inside_a_kraken_window
  emit "kraken-window-bypasses" c_kraken_window_bypasses
```

- [ ] **Step 2: `tests/test_count_list.py`.** Each left fence matches once and is replaced by the fence after it.

```python
    "capture-hosts-converged-within-an-hour": [  # a pair wholly before the close, and a pair whose later row is at it
```

```python
    "kraken-window-bypasses": [
        {
            "ts": ts,
            "limit": "zcrypto-red",
            "tags": "capture",
            "rc": 0,
            "extra_vars": {"kraken_window_override": "an approved fix inside the window"},
            "kraken_window": {"verdict": "window", "windows": ["w1ndow000000"], "override": True, "feed_substituted": False},
        }
        for ts in (BEFORE, AT)
    ],
    "capture-hosts-converged-within-an-hour": [  # a pair wholly before the close, and a pair whose later row is at it
```

```python
@pytest.mark.parametrize("entry", sorted(WINDOWED))
def test_a_deploy_log_count_with_no_closed_round_is_an_error_and_all_still_counts(tmp_path, entry):
```

```python
GATE_COMMITTED, GATE_MERGED = "2026-09-24T15:01:00Z", "2026-09-24T18:01:00+02:00"  # the merge at AT, 16:01:00Z


def _gate_merges(git_dir: pathlib.Path) -> pathlib.Path:
    """The history's `develop` takes the gate by a merge an hour after the gate's own commit on its branch."""
    work = git_dir.parent
    git = ["git", "-C", str(work), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run([*git, "checkout", "-q", "-b", "gate"], check=True)
    (work / "infra" / "scripts").mkdir(parents=True)
    (work / "infra" / "scripts" / "kraken-window.py").write_text("")
    subprocess.run([*git, "add", "infra/scripts/kraken-window.py"], check=True)
    commit = [*git, "commit", "-q", "-m", "feat: the gate"]
    subprocess.run(commit, check=True, env={**os.environ, "GIT_COMMITTER_DATE": GATE_COMMITTED})
    subprocess.run([*git, "checkout", "-q", "develop"], check=True)
    merge = [*git, "merge", "-q", "--no-ff", "--no-edit", "-m", "Merge the gate", "gate"]
    subprocess.run(merge, check=True, env={**os.environ, "GIT_COMMITTER_DATE": GATE_MERGED})
    return git_dir


CLEAR_READ = {"verdict": "clear", "windows": [], "override": False, "feed_substituted": False}


@pytest.mark.parametrize(
    ("booked", "limit", "counted"),
    [
        pytest.param(
            {"verdict": "window", "windows": ["w1ndow000000"], "override": True, "feed_substituted": False},
            "zcrypto-red",
            1,
            id="admitted-by-the-override",
        ),
        pytest.param({**CLEAR_READ, "feed_substituted": True}, "zcrypto-red", 1, id="read-from-a-stand-in-feed"),
        pytest.param({"gate_substituted": True}, "zcrypto-mon", 1, id="judged-by-a-stand-in-gate"),
        pytest.param(None, "zcrypto-red", 1, id="no-read-on-a-venue-facing-host"),
        pytest.param(CLEAR_READ, "zcrypto-red", 0, id="a-clear-read"),
        pytest.param(
            {"verdict": "window", "windows": ["w1ndow000000"], "override": False, "feed_substituted": False},
            "zcrypto-red",
            0,
            id="not-admitted-by-it",
        ),
        pytest.param(None, "zcrypto-mon", 0, id="no-read-on-a-host-with-no-venue-exposure"),
    ],
)
def test_kraken_window_bypasses_counts_an_overridden_stand_in_or_missing_read_and_nothing_else(tmp_path, booked, limit, counted):
    git_dir = _gate_merges(_history(tmp_path, closes_a_round=True))
    entry = "kraken-window-bypasses"
    row = {**{key: value for key, value in WINDOWED[entry][1].items() if key != "kraken_window"}, "limit": limit}
    if booked is not None:
        row["kraken_window"] = booked
    assert _windowed(tmp_path, entry, git_dir, rows=[row]).stdout == f"{entry}\t{counted}\n"


def test_kraken_window_bypasses_counts_a_row_with_no_read_from_the_gate_s_merge_into_develop(tmp_path):
    entry = "kraken-window-bypasses"
    # Before the gate's commit, between it and its merge, and at the merge; no row carries a read.
    stamps = ("2026-09-24T14:30:00Z", "2026-09-24T15:30:00Z", AT)
    rows = [{"ts": ts, "limit": "zcrypto-red", "tags": "capture", "rc": 0} for ts in stamps]
    for merged, counted in ((False, 0), (True, 1)):
        git_dir = _history(tmp_path / str(counted), closes_a_round=True)
        if merged:
            _gate_merges(git_dir)
        assert _windowed(tmp_path, entry, git_dir, rows=rows, COUNT_LIST_ALL="1").stdout == f"{entry}\t{counted}\n", merged


@pytest.mark.parametrize("entry", sorted(WINDOWED))
def test_a_deploy_log_count_with_no_closed_round_is_an_error_and_all_still_counts(tmp_path, entry):
```

- [ ] **Step 3: Commit** `feat(scripts): kraken-window-bypasses counts converge.sh's Kraken window bypasses beside the rows inside a window`, after the gate and the per-commit run, its task test file `tests/test_count_list.py` (`1 failed, 1126 passed, 1 deselected, 106 warnings in 108.12s (0:01:48)` in the scratch run, the one failure the corpus case below). `tests/test_count_list.py::test_the_corpus_names_every_entry_but_the_two_the_script_carries_on_its_own` is red at this commit by construction — no corpus line names `kraken-window-bypasses` yet — until Task 4's bullet lands; the message says so.

- [ ] **Step 4: Probes**, on Step 3's tree, the file `infra/scripts/count-list.sh`, the test file `tests/test_count_list.py`, each arm's line `338` but 3i's, which names no line:

| Arm | Pattern | Mutation | `-k` |
|---|---|---|---|
| 3a the bypass conjunct dropped | ` and (.kraken_window.override == true or .kraken_window.feed_substituted == true or .kraken_window.gate_substituted == true or ($landed != "" and (.ts \| fromdate) >= ($landed \| fromdate) and (has("kraken_window") \| not) and (.limit \| IN($quiet[]) \| not)))` | `338s/ and (\.kraken_window\.override == true or \.kraken_window\.feed_substituted == true or \.kraken_window\.gate_substituted == true or (\$landed != "" and (\.ts \| fromdate) >= (\$landed \| fromdate) and (has("kraken_window") \| not) and (\.limit \| IN(\$quiet\[\]) \| not)))//` | `test_kraken_window_bypasses_counts_an_overridden_stand_in_or_missing_read_and_nothing_else` |
| 3b the round's window dropped | `select(($since == "" or (.ts \| fromdate) >= ($since \| fromdate)) and (.kraken_window` | `338s/select((\$since == "" or (\.ts \| fromdate) >= (\$since \| fromdate)) and /select(/` | `test_a_deploy_log_count_reads_the_rows_since_the_round_closed_and_every_row_under_all and kraken` |
| 3c a stand-in feed not counted | ` or .kraken_window.feed_substituted == true` | `338s/ or \.kraken_window\.feed_substituted == true//` | `test_kraken_window_bypasses_counts_an_overridden_stand_in_or_missing_read_and_nothing_else` |
| 3d the override not counted | `.kraken_window.override == true or ` | `338s/\.kraken_window\.override == true or //` | `test_kraken_window_bypasses_counts_an_overridden_stand_in_or_missing_read_and_nothing_else` |
| 3e a stand-in gate not counted | ` or .kraken_window.gate_substituted == true` | `338s/ or \.kraken_window\.gate_substituted == true//` | `test_kraken_window_bypasses_counts_an_overridden_stand_in_or_missing_read_and_nothing_else` |
| 3f a venue-facing row with no read not counted | ` or ($landed != "" and (.ts \| fromdate) >= ($landed \| fromdate) and (has("kraken_window") \| not) and (.limit \| IN($quiet[]) \| not))` | `338s/ or (\$landed != "" and (\.ts \| fromdate) >= (\$landed \| fromdate) and (has("kraken_window") \| not) and (\.limit \| IN(\$quiet\[\]) \| not))//` | `test_kraken_window_bypasses_counts_an_overridden_stand_in_or_missing_read_and_nothing_else` |
| 3g a row with no read counted on a host with no venue exposure | ` and (.limit \| IN($quiet[]) \| not)` | `338s/ and (\.limit \| IN(\$quiet\[\]) \| not)//` | `test_kraken_window_bypasses_counts_an_overridden_stand_in_or_missing_read_and_nothing_else` |
| 3h a row with no read counted before the gate's merge | `$landed != "" and (.ts \| fromdate) >= ($landed \| fromdate) and ` | `338s/\$landed != "" and (\.ts \| fromdate) >= (\$landed \| fromdate) and //` | `test_kraken_window_bypasses_counts_a_row_with_no_read_from_the_gate_s_merge_into_develop` |
| 3i the gate's own commit read as its merge | ` --first-parent --diff-filter=A` | `s/ --first-parent --diff-filter=A/ --diff-filter=A/` | `test_kraken_window_bypasses_counts_a_row_with_no_read_from_the_gate_s_merge_into_develop` |

The table escapes each `|` as `\|`; the command takes it bare. Each printed `mutate-probe: KILLED (control proven, tree restored byte-identically)` in the scratch run. Commit the verdicts `test(scripts): kraken-window-bypasses' probe verdicts`.

### Task 4: The fleet rule's Kraken bullet names the refusal and its bypass count (spec D8)

**Files:**
- Modify: `.claude/rules/fleet-deploys.md`

Load `.claude/skills/zcrypto-refine-rules/SKILL.md` first and read *Before you write guidance*: the bullet lands on ground 1 (the refusal enforces it, and the bullet names it) and ground 2 (the venue account); it rides its own `claude(rules)` commit; it grows the ambient set by 132 bytes, a growth the owner's word grants and no session's (*The trade*), so Task 4 waits on that word.

- [ ] **Step 1: Replace line 7 of `.claude/rules/fleet-deploys.md`**, the bullet opening `- Never converge or reboot a venue-facing fleet host`, matching once, whole, with:

```markdown
- Never converge or reboot a venue-facing fleet host — `zcrypto`, `zcrypto-red`, `zcrypto-ops` — inside a Kraken maintenance window, an entry of `https://status.kraken.com/api/v2/scheduled-maintenances.json` or its `upcoming` list that `infra/scripts/deploy-log-audit.py`'s `api_impacting` keeps; an empty or truncated feed is no evidence of a clear window. `converge.sh` reads both whole before its confirm and refuses a run inside a window or on an unread feed, `-e '{"kraken_window_override": "<reason>"}'` the bypass, with the user's explicit approval; a reboot or hand restart reads them whole at planning time and again immediately before (set: venue-facing deploy-log rows inside a window the feed still carries, and rows since the last refine round closed that book a bypass in `kraken_window`, or none on a venue-facing host once `develop` refuses; count: `infra/scripts/count-list.sh converges-inside-a-kraken-window`; count: `infra/scripts/count-list.sh kraken-window-bypasses`).
```

- [ ] **Step 2: Check it.** `infra/scripts/count-list.sh ambient-bytes` prints `ambient-bytes	19788` (`ambient-bytes	19656` at `8a086e785`), so the commit carries the line `Ambient grows by 132 bytes: the Kraken bullet keeps the count of rows inside a window beside its bypass count, the gate judging its read and never the row`; `uv run python infra/scripts/guidance-guard.py --uncounted .claude/rules/fleet-deploys.md` prints nothing and exits 0.

- [ ] **Step 3: Commit** `claude(rules): the Kraken window bullet names converge.sh's refusal, its bypass and both counts`, after the gate and the per-commit run, which reads `642 passed, 1 deselected, 106 warnings in 36.49s` in the scratch run; the message says `tests/test_count_list.py::test_the_corpus_names_every_entry_but_the_two_the_script_carries_on_its_own`, red at Task 3's commit, is green at this one, and carries Step 2's `Ambient grows by` line.

### Task 5: The drills pages and the reboots read both lists through §1.1, which stops on an entry under way, and the drills' no-count reasons name the refusal (spec D8)

**Files:**
- Modify: `infra/scripts/ops_daily.py`, `tests/test_ops_daily.py` (Steps 1–3); `infra/runbooks/drills-order-path.md`, `infra/runbooks/drills-telemetry.md`, `infra/runbooks/order-semantics-verification.md`, `infra/runbooks/hosts.md`, `docs/reference/fleet.md` (Steps 4–6)
- Test: `tests/test_ops_daily.py` (walks every page under `infra/runbooks/`, a read `--direct` does not see), `tests/test_infra_grafana_watchdog.py` (reads `drills-telemetry.md`), `tests/test_engine_execgate.py` (names `order-semantics-verification.md`)

Four top-level pages under `infra/runbooks/`: load `.claude/skills/zcrypto-refine-rules/SKILL.md`'s *Before you write guidance* first. Steps 1–3, and Step 4's edit of §1.1's command, are code and take the task reviewer; the rest of Steps 4–6 is prose and takes none.

`tests/test_ops_daily.py`'s two corpus floors, `test_most_read_only_diagnostics_are_autonomous_on_ops` and `test_the_runbook_corpus_reads_identically_under_the_identity_resolver`, hold seven in ten of the runbooks' read-only commands autonomous, and the corpus reads 420 of 600 at `f88817c71`; Step 4 removes its one `curl -fsS https://status.kraken.com/api/v2/scheduled-maintenances.json`, after which it reads 419 of 599 and both fail. The first's docstring closes such a red by widening the allowlist with a corpus-justified read head, never by narrowing the extraction, so Steps 1–3 come first: the classifier's `curl` shape takes `--retry` and `--retry-delay`, which the Grafana health read in `infra/runbooks/observability.md` carries, a GET re-sent and nothing written; the corpus then reads 421 of 600 at Step 2's tree and 420 of 599 at Step 6's. Measured by a `uv run python` read of the test's own `_runbook_commands`, `_destructive` and `classify_action(..., host="ops", resolve=_identity)` over the scratch tree.

An induction is no converge, so no gate repeats its read: each page's read becomes §1.1's, which reads the feed and its upcoming list, as the bullet's window has it. These two lines are every read before an act no `converge.sh` runs in `infra/runbooks/`, `.claude/skills/` and `docs/reference/` that names the feed's URL alone (`git grep -n scheduled-maintenances` over the three); `drills-telemetry.md`'s W4 precondition and its line 53 defer to its line 12. Outside the set: §1.1 itself, which reads both; `capture.md`'s triage step, which reads the feed for `completed` entries on purpose; `zcrypto-bump-alloy/SKILL.md`'s two reads, before a converge, the gate repeating the one immediately before and the planning read staying the skill's own (spec D1); `docs/reference/`'s hits, records.

§1.1's `STOP` is span-only, so an entry the venue still calls `in_progress` or `verifying` past its scheduled end prints `venue`, which its legend reads as outside the window, while the gate refuses it whatever its span (spec D2). Every hand read whose test is §1.1's `STOP` (`git grep -n '§1\.1'` over `infra/runbooks/`, `.claude/`, `docs/reference/` and `cli/`, and §1.1's own page): the two drills lines Step 4 rewrites, with `drills-telemetry.md`'s W4 precondition and line 53 through its line 12; the reboot reads Step 4 routes through §1.1, `docs/reference/fleet.md`'s § Reboots schedule line, with `hosts.md`'s capture-host step 1 through it, and `hosts.md`'s ops reboot step 4, with `ops-node.md`'s on-chain reboot steps through it, each of which deferred to the bullet before this change; `engine-procedures.md`'s hand restarts at `:540` and `:740` and its stop and start at `:1070`; §1.1's own run and §5's re-check (`order-semantics-verification.md:200`). The `hit` line below, with its import, gives §1.1 the gate's under-way arm at a read whose `START` is not later than the clock, and closes every member: the gate reads at the run's own instant, and every member's read immediately before takes `START` as written, the minute it runs — the drills and reboot lines below say so, the act's `START` theirs at planning time alone; `engine-procedures.md:540` and `:740` name "`START` the minute you run it", and `:1070`'s and §5's reads immediately before take §1.1's own (`order-semantics-verification.md:37`). A planning read's later `START` keeps the span test alone, since the venue's word now says nothing of a later act, and the read immediately before decides. The gate's hour horizon stays its own, each act's `END` bounding the span §1.1 reads. The hand reads listed above are the only ones §1.1's test reaches. A hand restart or start of the capture daemon or the engine on a page that names no read takes the bullet's read alone, whose window has no under-way arm, and this change routes none of them: `cache.md:377`, `capture-daemon.md:40`, `engine.md:342` and `:401`, `infra/runbooks/fleet.md:27` and `:28`, and `mon.md:119` and `:120` — every hit for `zcrypto-capture` or `zcrypto-engine` of ``git grep -n -E 'systemctl[^`]* (restart|start)|docker (restart|start)|docker compose[^`]* (up|restart)'`` over `infra/runbooks/*.md` and `.claude/skills/*/SKILL.md` that is a hand act, less the drills', whose induction reads, and `engine-procedures.md`'s, with `fleet.md:28`, which names the engine's restart without its command; `observability.md:204`'s recreate is a converge's.

- [ ] **Step 1: The classifier's `curl` shape.** In `infra/scripts/ops_daily.py` the line

```python
            "--connect-timeout": _INT,
```

matching once, whole, reads

```python
            "--connect-timeout": _INT,
            "--retry": _INT,
            "--retry-delay": _INT,
```

and in `tests/test_ops_daily.py` the line

```python
        ("curl -s http://127.0.0.1:12345/metrics", "ops"),
```

matching once, whole, reads

```python
        ("curl -s http://127.0.0.1:12345/metrics", "ops"),
        (
            "curl -fsS -m 20 --retry 2 --retry-delay 5 -o /dev/null -w '%{http_code}\\n' https://zcrypto-mon.zhaow.me/api/health",
            "ops",
        ),
```

- [ ] **Step 2: Commit** `fix(ops): the daily pass classifies curl's --retry and --retry-delay as the read they are`, after the gate and the per-commit run, its task test file `tests/test_ops_daily.py` (`1008 passed, 3 skipped in 59.87s` in the scratch run).

- [ ] **Step 3: Probes**, on Step 2's tree, the file `infra/scripts/ops_daily.py`, the test file `tests/test_ops_daily.py`:

| Arm | Pattern | Mutation | `-k` |
|---|---|---|---|
| 5a a retry refused | `"--retry": _INT,` | `/"--retry": _INT,/d` | `test_the_real_reads_survive_the_allowlists` |
| 5b a retry's delay refused | `"--retry-delay": _INT,` | `/"--retry-delay": _INT,/d` | `test_the_real_reads_survive_the_allowlists` |

Each printed `mutate-probe: KILLED (control proven, tree restored byte-identically)` in the scratch run. Commit the verdicts `test(ops): the classifier's curl retry probe verdicts`.

- [ ] **Step 4:** In `infra/runbooks/drills-order-path.md`, the text

```markdown
Read `curl -fsS https://status.kraken.com/api/v2/scheduled-maintenances.json` at planning time and again immediately before each induction; an empty feed is never evidence the window is clear (no count command: `converges-inside-a-kraken-window` reads deploy-log rows, and an induction is not one).
```

matching once, reads

```markdown
Read both of Kraken's maintenance feeds whole with [`order-semantics-verification.md`](order-semantics-verification.md) §1.1's command, its `END` the induction's and, at planning time, its `START` too, at planning time and again immediately before each induction; an empty first feed is never evidence the window is clear (no count command: an induction writes no deploy-log row, and `converge.sh`'s refusal does not see it).
```

and in `infra/runbooks/drills-telemetry.md` the text

```markdown
(no count command: a drill's feed read is entry prose; the converge count reads the deploy log) (`.claude/rules/fleet-deploys.md`). Read `curl -fsS https://status.kraken.com/api/v2/scheduled-maintenances.json` at planning time
```

matching once, reads

```markdown
(no count command: a drill's feed read is entry prose, and `converge.sh`'s refusal does not see an induction) (`.claude/rules/fleet-deploys.md`). Read both of Kraken's maintenance feeds whole with [`order-semantics-verification.md`](order-semantics-verification.md) §1.1's command, its `END` the induction's and, at planning time, its `START` too, at planning time
```

and in `infra/runbooks/order-semantics-verification.md` the line

```python
from datetime import datetime
```

matching once, whole, reads

```python
from datetime import datetime, timezone
```

and the line

```python
        hit = venue and not ruled and t(m["scheduled_for"]) < end and t(m["scheduled_until"]) > start
```

matching once, reads

```python
        hit = venue and not ruled and (m["status"] in ("in_progress", "verifying") and start <= datetime.now(timezone.utc) or t(m["scheduled_for"]) < end and t(m["scheduled_until"]) > start)
```

and the text

```markdown
A `STOP` line stops the act, the test being the converge bullet's in `.claude/rules/fleet-deploys.md`;
```

matching once, reads

```markdown
A `STOP` line stops the act, the test being the converge bullet's in `.claude/rules/fleet-deploys.md`, and, at a read whose `START` is not later than the clock — `START` as written — an entry `in_progress` or `verifying` stops it whatever its span, since the venue's word outlasts an overrun of the scheduled end and says nothing of a later act;
```

and the text

```markdown
this run's, or the stop, start or restart another page sends you here for.
```

matching once, reads

```markdown
this run's, or the stop, start, restart or reboot another page sends you here for.
```

and in `infra/runbooks/hosts.md` the text

```markdown
outside a published Kraken maintenance window (`.claude/rules/fleet-deploys.md` carries the feed):
```

matching once, reads

```markdown
outside a published Kraken maintenance window, both of Kraken's maintenance feeds read whole with [`order-semantics-verification.md`](order-semantics-verification.md) §1.1's command, its `END` the reboot's and, at planning time, its `START` too, at planning time and again immediately before (`.claude/rules/fleet-deploys.md` carries the rule):
```

and in `docs/reference/fleet.md` the text

```markdown
and never inside a published Kraken maintenance window, read again immediately before — `.claude/rules/fleet-deploys.md` carries the feed (no count command
```

matching once, reads

```markdown
and never inside a published Kraken maintenance window, both of Kraken's maintenance feeds read whole with [`order-semantics-verification.md`](../../infra/runbooks/order-semantics-verification.md) §1.1's command, its `END` the reboot's and, at planning time, its `START` too, at planning time and again immediately before — `.claude/rules/fleet-deploys.md` carries the rule (no count command
```

- [ ] **Step 5: Check it.** `uv run python infra/scripts/guidance-guard.py --uncounted <the page>` prints nothing and exits 0 for each page; `uv run pre-commit run --files infra/runbooks/drills-order-path.md infra/runbooks/drills-telemetry.md infra/runbooks/order-semantics-verification.md infra/runbooks/hosts.md docs/reference/fleet.md` passes with nothing rewritten; `awk '/^START=/{f=1;next} /^PY$/{f=0} f' infra/runbooks/order-semantics-verification.md | python3 -c 'import ast,sys; ast.parse(sys.stdin.read())'` exits 0; `infra/scripts/count-list.sh ambient-bytes` still prints Task 4's `ambient-bytes	19788`. `infra/scripts/consumers.sh --tests --direct` over the five pages lists no reader of `drills-order-path.md` or `hosts.md`, `tests/test_infra_grafana_watchdog.py` for `drills-telemetry.md`, `tests/test_engine_execgate.py` for `order-semantics-verification.md`, and for `docs/reference/fleet.md` `tests/test_bash_guard.py`, `tests/test_count_list.py`, `tests/test_fleet_contracts.py`, `tests/test_guidance_guard.py`, `tests/test_host_run_sh.py`, `tests/test_merge_gate.py` and `tests/test_ops_daily.py`; the per-commit run takes them and the task's test files (`3984 passed, 1 deselected in 229.72s (0:03:49)` in the scratch run, every task's fences applied), so it is given the Bash tool's `timeout` of 600000. `infra/scripts/prove-inert.py` refuses all five pages (`exit 4` in the scratch run, a fence it cannot parse), so the message does not call the diff prose-only.

- [ ] **Step 6: Commit** `docs(runbooks): the drills pages and the reboots read both of Kraken's maintenance lists through §1.1, which stops on an entry under way, and the drills' no-count reasons name the refusal`.

### Task 6: Decisions log

Decisions log: none — the change is tooling; no phase's subject, research or execution, is decided by it (spec D9).
