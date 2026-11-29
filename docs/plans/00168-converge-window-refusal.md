# `converge.sh` refuses a venue-facing converge inside a Kraken maintenance window by itself Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `infra/ansible/scripts/converge.sh` reads Kraken's maintenance feed whole immediately before its typed confirm and refuses, with rc 5 and nothing executed, a run on a venue-facing host while a window is open or opens within the hour, or while the feed cannot be read whole, unless `-e '{"kraken_window_override": "<reason>"}'` rides it; every venue-facing pass books the read in its deploy-log row as `kraken_window`.

**Architecture:** A new standard-library script, `infra/scripts/kraken-window.py`, is the gate: it reuses `infra/scripts/deploy-log-audit.py`'s feed URL, `api_impacting` (with `NOT_A_WINDOW`) and `NO_VENUE_EXPOSURE`, reads the feed in one `read()`, judges each API-impacting entry's span against the read and the hour after it and its status, and prints its record on stdout and its line on stderr (spec D2–D6). `converge.sh` runs it with the system `python3` between the terminal check and the prompt, exits 5 on a refusal, admits `kraken_window_override` as an override, and hands the record to its row writer (D1, D5, D6). The tests read `file://` feeds through `ZCRYPTO_KRAKEN_FEED` (D7). `count-list.sh` retires `converges-inside-a-kraken-window` for `kraken-window-overrides`, the fleet rule's bullet names the refusal and the new count, and the order-path drills page drops the retired name (D8). No decisions-log entry (D9).

**Tech Stack:** bash, Python 3 standard library (the gate runs under the workstation's system `python3`, 3.13.5), pytest, `jq`, `infra/scripts/mutate-probe.sh`.

**Spec:** `docs/specs/00168-converge-window-refusal-design.md`

**Tier** — `uv run python infra/scripts/tier.py --paths infra/ansible/scripts/converge.sh infra/scripts/kraken-window.py infra/scripts/count-list.sh tests/test_converge_sh.py tests/test_kraken_window.py tests/test_count_list.py .claude/rules/fleet-deploys.md infra/runbooks/drills-order-path.md`, run at `8a086e785`:

```
tier: full
full infra/ansible/scripts/converge.sh — under infra/ansible/, read as a non-prose change
full .claude/rules/fleet-deploys.md — under .claude/, read as a non-prose change
```

**The decisions.** The owner's ruling of 2026-11-29 decides the unread feed (spec *The ruling*); every other decision is the spec's, D1–D9, none open for the owner. Every figure below was measured with this file's fences applied, by a script that reads them from it, to a detached scratch worktree at `8a086e785` (`.tmp/author/wt2` in the branch's worktree, never pushed and removed before this plan was committed), each left fence of a replacement matching once and each task committed there, the commands run with that tree's own `uv run`; its tip's tree is byte for byte the one the fences were drafted in (`git diff --stat` between the two printed nothing), and every probe arm ran in both; every figure is in the step that states it.

## Global Constraints

- The spec, `docs/specs/00168-converge-window-refusal-design.md`, is the authority, and a task that names one of its decisions reads it there; where it is silent this plan rules, in *Rulings where the spec is silent*.
- No task converges, builds an image, pushes, pulls, calls an endpoint or reads a host. No task runs `infra/ansible/scripts/converge.sh` other than through its tests' harness, `ansible-playbook` in any form, `infra/scripts/host-run.sh`, `infra/scripts/grafana-push.sh`, `infra/scripts/grafana-query.py`, `infra/scripts/ops-daily.py report` or `tests/test_grafana_push_sh.py`; none reads `status.kraken.com` — every feed a step reads is a `file://` URL. No tracked file wraps `converge.sh` in `timeout`.
- The worktree is `/home/zhaow/Projects/zcrypto-kraken/.claude/worktrees/iter-215` (branch `feat/iter-215-converge-window-refusal`); every command runs with it as the working directory, and git takes `-C` that path. The main checkout is live.
- Before Task 1's first command, `mkdir -p .tmp/implementer .local/converge-window-refusal`, its own call: every pytest run takes `--basetemp=.tmp/implementer/pt`.
- `infra/scripts/kraken-window.py` is run by `converge.sh` with the system `python3`, 3.13.5 on the workstation: it imports the standard library alone and carries no syntax newer than 3.13 — no `except A, B:` without parentheses, no PEP 695 `type` statement.
- Tests per commit: `infra/scripts/consumers.sh --tests --direct <the commit's changed paths> 2>.tmp/implementer/cons.err >.tmp/implementer/cons.list`, its own call, exit 2 meaning no reader; `cat .tmp/implementer/cons.err`, its own call; then `T="$(grep -v '^#' .tmp/implementer/cons.list | grep -v '^tests/test_grafana_push_sh.py$' | sort -u | tr '\n' ' ') <the task's test files>"; uv run pytest $T -m "not slow" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt -rfE`. Never the full suite. A run of more than 120 s is given the Bash tool's `timeout` of 600000, never backgrounded. A case of `tests/test_host_run_sh.py` that errors in the combined run is re-run alone, `uv run pytest '<its node id>' -q -p no:cacheprovider --basetemp=.tmp/implementer/pt-alone`, and the message names it beside both result lines: at `8a086e785`, before any change, Task 2's combined set less `tests/test_kraken_window.py` printed `4520 passed, 1 skipped, 125 warnings, 2 errors`, two of that file's cases erroring; in the drafting tree Task 2's set once printed `4568 passed, 1 skipped, 142 warnings, 1 error` and Task 3's two errors of that file, each of those two passing alone.
- The gate is `uv run pre-commit run --files <the commit's paths>`, re-run until clean, its rewrites staged.
- A comment or docstring stays only where a reader would act differently without it, and is correct. The runbook page and every string literal under `infra/scripts/` the operator reads carry no `spec <NNNNN>`, `D<N>`, `T<NNNN>`, `iter-<N>`, `Phase <N>` or `WP<N>` token (`tests/test_internal_terms_not_operator_visible.py`); the fences below carry none.
- Commits: Conventional Commits, after a `git -C <the worktree> add <every path the commit changes>` of its own, through `git -C <the worktree> commit -F - <<'EOF'`; the message says what changed and pastes the result line of the test command it names, run over the commit's own tree; one state-changing git command per Bash call; never an amend, `--no-verify` or `git stash`; every message ends with `Co-Authored-By: <actual executing model> <noreply@anthropic.com>`, the implementer's own model in place of the placeholder, and `Claude-Session: https://claude.ai/code/session_018eFiE9ZzjweN7A4N9yBCTV`.
- Probes (this plan's tier is `full`): each arm a task lists runs as its own call on that task's committed tree, `infra/scripts/mutate-probe.sh --file <file> --control '1,$d' --mutation '<mutation>' -- uv run pytest <test file> -k '<selection>' -q -p no:cacheprovider --basetemp=.tmp/implementer/pt`. Before each arm, its own call, the arm's pattern counts `1`: `grep -c -F -- '<pattern>' <file>`, or, for an arm whose mutation opens with a line number, `sed -n '<line>p' <file> | grep -c -F -- '<pattern>'`. `: > .local/converge-window-refusal/probes-task-<N>.txt` before a task's arms; after each arm its id and the script's last line are appended, its own call. The verdicts ride an empty commit through `git -C <the worktree> commit --allow-empty -F - <<'EOF'`, the subject the task names, its body the probes file pasted whole and the line `Probes by infra/scripts/mutate-probe.sh, one at a time, the control '1,$d'.`, then the trailers; it names no test run, the verdicts being its result.

## Rulings where the spec is silent

- **The gate is its own script, not a third arm of `deploy-log-audit.py`**, whose docstring says both its arms are counts and neither a gate; it loads that module by path, as `infra/runbooks/order-semantics-verification.md` §1.1's command does, so the window's test keeps one copy.
- **The gate decides venue exposure, not `converge.sh`**, so the one constant stays in Python; a host in `NO_VENUE_EXPOSURE` costs one `python3` start and no read.
- **The record travels on stdout, the operator's line on stderr**, and `converge.sh` captures the record with `$(…)`, so no temporary file is added beside the engine window's and no `trap` changes; an empty capture — a host with no venue exposure — books no key.
- **The remedy names the override in every refusal**, the reason's shape in the refusal of a reason that is none; the exit is 5 for a refusal and for a gate that could not run (`python3` missing, the script unreadable), which reads the same to the operator: refused before the confirm, nothing executed.
- **`run_recording` restores what it found** in place of popping its keys, since the autouse fixture now sets `ZCRYPTO_REPO`, which `THIS_TREE` also carries.
- **Placement:** the gate's call directly above the confirm's `printf`; the autouse fixture directly after `_no_deploy_log_above_tmp_path`; the new converge cases appended at the end of `tests/test_converge_sh.py` under their own section header; `c_kraken_window_overrides` where `c_converges_inside_a_kraken_window` stood, and its `emit` in that entry's place; the `WINDOWED` entry directly above `"capture-hosts-converged-within-an-hour"`, its case directly above `test_a_deploy_log_count_with_no_closed_round_is_an_error_and_all_still_counts`.
- **What a task writes is in the task, verbatim.** Nothing is written from a description.

## File structure

- Create `infra/scripts/kraken-window.py` (executable) and `tests/test_kraken_window.py`.
- Modify `infra/ansible/scripts/converge.sh`: the header's exit codes, `OVERRIDES`, the operand check's comment, the gate's call, the row writer's argument and its `kraken_window`.
- Modify `tests/test_converge_sh.py`: the `datetime` import, the autouse fixture, `run_recording`'s restore, one `OUTSIDE` row, six case functions of nineteen cases.
- Modify `infra/scripts/count-list.sh` and `tests/test_count_list.py`; `.claude/rules/fleet-deploys.md`; `infra/runbooks/drills-order-path.md`.

## Review Focus

1. The window test is the rule's, in one copy: `api_impacting` with `NOT_A_WINDOW`, then span against `[read, read + 3600 s]` or status `in_progress`/`verifying` — `test_a_window_is_an_api_impacting_entry_over_the_run_or_under_way`, eleven cases.
2. Every shape of a feed not read whole refuses, and nothing a failure can raise escapes as a traceback — `test_a_feed_not_read_whole_refuses_a_venue_facing_run`, `test_an_api_impacting_entry_without_a_readable_span_is_an_unread_feed`, and through `converge.sh` the `unreadable` and `empty` arms of `test_a_venue_facing_run_is_refused_before_the_confirm_and_books_no_row`.
3. The read sits where nothing but a run reaching the confirm can trigger it — `test_a_check_or_a_run_with_no_terminal_reads_no_feed` — and refuses before the prompt with no row — the twelve refusal cases.
4. The override admits only with a reason and is booked as having admitted — `test_the_override_admits_a_window_only_with_a_reason`, `test_an_override_over_a_clear_read_admitted_nothing`, `test_the_override_admits_the_run_and_the_row_books_that_it_did`, and the count's `test_kraken_window_overrides_counts_a_run_the_override_admitted_and_nothing_else`.
5. No case reaches Kraken: the autouse fixture, and the census of spec D7.

---

### Task 1: The gate, `infra/scripts/kraken-window.py` (spec D2–D6)

**Files:**
- Create: `infra/scripts/kraken-window.py`
- Test: `tests/test_kraken_window.py`, `tests/test_scripts_have_tests.py` (reads every script under `infra/scripts/`)

**Interfaces:**
- Consumes: `deploy-log-audit.py`'s `FEED_URL`, `FEED_TIMEOUT_SECONDS`, `USER_AGENT`, `at`, `api_impacting`, `NO_VENUE_EXPOSURE`; `pins-converged.py`'s `inventory_groups` (the test alone).
- Produces: `kraken-window.py --limit <host> [--operands <RS-joined -e operands>]`, exit 0 admit and 1 refuse; stdout, on a venue-facing host, the record `{"feed", "override", "read_at", "verdict", "windows"}`; `ZCRYPTO_KRAKEN_FEED`; `kraken_window_override`. Task 2 calls it, Task 3 counts its record's `override`.

- [ ] **Step 1: Create `infra/scripts/kraken-window.py`**, then `chmod +x infra/scripts/kraken-window.py`, its own call:

```python
#!/usr/bin/env python3
"""converge.sh's Kraken window gate: may a converge of `--limit` run now, by Kraken's maintenance feed read whole?

Exit 0 admits the run and exit 1 refuses it. A host in `deploy-log-audit.py`'s `NO_VENUE_EXPOSURE` is admitted
with nothing read and nothing printed, and every other host is venue-facing: its feed is read whole, a window
open now or opening within `HORIZON_SECONDS` refuses the run, and so does a feed not read whole, unless the run
carries `kraken_window_override` with a reason. On a venue-facing host stdout is the record converge.sh books in
the run's deploy-log row as `kraken_window`, and stderr the line the operator reads.

Which entries are API-impacting is `deploy-log-audit.py`'s `api_impacting`, `NOT_A_WINDOW` out. A window is an
entry whose scheduled span overlaps the read and the horizon after it, or whose status says it is under way.
`ZCRYPTO_KRAKEN_FEED` names another URL to read in place of the feed; a test hands it a `file://` one.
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
# The deploy log stamps a row at the pass's end, so a window opening after the read but before the pass returns
# lands the row inside it; the pass's length is not recorded, so the horizon is set wide of any measured run.
HORIZON_SECONDS = 3600
# The venue's word that a maintenance is under way, which holds past an overrun of its scheduled end.
UNDER_WAY = frozenset({"in_progress", "verifying"})


class Unread(Exception):
    """The feed was not read whole, or read as nothing a window can be ruled out by."""


def read_feed(url: str) -> list[dict]:
    request = urllib.request.Request(url, headers={"User-Agent": audit.USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=audit.FEED_TIMEOUT_SECONDS) as response:
            payload = json.loads(response.read())
    except Exception as exc:  # a timeout, an HTTP error, a short body or a reply that is not JSON alike
        raise Unread(f"{type(exc).__name__}: {exc}") from exc
    entries = payload.get("scheduled_maintenances") if isinstance(payload, dict) else None
    if not isinstance(entries, list) or not entries:
        raise Unread("the reply carries no scheduled_maintenances entries")
    if not all(isinstance(entry, dict) for entry in entries):
        raise Unread("the reply carries an entry that is not an object")
    return entries


def windows_over(entries: list[dict], now: dt.datetime) -> list[dict]:
    """The API-impacting entries that are a window for a run starting at `now`."""
    until = now + dt.timedelta(seconds=HORIZON_SECONDS)
    found = []
    for entry in audit.api_impacting(entries):
        try:
            begins, ends = audit.at(entry["scheduled_for"]), audit.at(entry["scheduled_until"])
            overlaps = begins <= until and ends >= now
        except (AttributeError, KeyError, TypeError, ValueError) as exc:
            raise Unread(f"the entry {entry.get('name')!r} carries no readable span ({type(exc).__name__}: {exc})") from exc
        if overlaps or entry.get("status") in UNDER_WAY:
            found.append(entry)
    return found


def override_reason(operands: str) -> object:
    """The value of the run's `kraken_window_override`, or None; converge.sh has already parsed every braced operand."""
    for operand in operands.split("\x1e"):
        if operand[:1] == "{":
            parsed = json.loads(operand)
            if OVERRIDE in parsed:
                return parsed[OVERRIDE]
    return None


def is_a_reason(value: object) -> bool:
    """The plays' test of an override: prose of more than eight characters, never a boolean."""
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
    record = {"read_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "feed": url, "verdict": "clear", "windows": [], "override": False}
    try:
        found = windows_over(read_feed(url), now)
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
        pytest.param(_entry(-30, 60, scheduled_for="tomorrow"), id="not-an-instant"),
        pytest.param(_entry(-30, 60, scheduled_for="2026-12-01T11:30:00"), id="no-offset"),
    ],
)
def test_an_api_impacting_entry_without_a_readable_span_is_an_unread_feed(entry):
    with pytest.raises(gate.Unread):
        gate.windows_over([entry], NOW)


def _run(tmp_path, monkeypatch, capsys, body: str | None, *args: str) -> tuple[int, dict | None, str]:
    path = tmp_path / "feed.json"
    if body is not None:
        path.write_text(body)
    monkeypatch.setenv(gate.FEED_ENV, path.as_uri())
    rc = gate.main(list(args))
    out, err = capsys.readouterr()
    return rc, (json.loads(out) if out else None), err


def _live(begins_in_min: int, lasts_min: int) -> str:
    begins = dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=begins_in_min)
    entry = {**_entry(0, 0), "scheduled_for": _stamp(begins), "scheduled_until": _stamp(begins + dt.timedelta(minutes=lasts_min))}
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
    ],
)
def test_a_feed_not_read_whole_refuses_a_venue_facing_run(tmp_path, monkeypatch, capsys, body):
    rc, record, err = _run(tmp_path, monkeypatch, capsys, body, "--limit", "zcrypto-red")
    assert rc == 1, err
    assert (record["verdict"], record["override"]) == ("unreadable", False), record
    assert "REFUSED" in err and "no evidence the window is clear" in err, err


def test_a_host_with_no_venue_exposure_reads_nothing_and_prints_nothing(tmp_path, monkeypatch, capsys):
    assert _run(tmp_path, monkeypatch, capsys, None, "--limit", "zcrypto-mon") == (0, None, "")


def test_a_clear_feed_admits_the_run_and_records_the_read(tmp_path, monkeypatch, capsys):
    rc, record, err = _run(tmp_path, monkeypatch, capsys, _live(90, 60), "--limit", "zcrypto")
    assert rc == 0, err
    assert (record["verdict"], record["windows"], record["override"]) == ("clear", [], False), record
    assert record["feed"] == (tmp_path / "feed.json").as_uri()


@pytest.mark.parametrize(
    ("reason", "admitted"),
    [
        pytest.param("the secondary's capture is down and cannot wait", True, id="a-reason"),
        pytest.param("urgent", False, id="too-short"),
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
```

- [ ] **Step 3: Run it under both interpreters.** `uv run pytest tests/test_kraken_window.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt` prints `28 passed in 0.12s`. Then, its own call, `ZCRYPTO_KRAKEN_FEED="file://$PWD/tests/fixtures/kraken_scheduled_maintenances.json" /usr/bin/python3 infra/scripts/kraken-window.py --limit zcrypto-red; echo "rc=$?"` prints, on stderr, `converge.sh: Kraken's maintenance feed read whole at <now>: no window over this run`, on stdout the record with `"verdict": "clear"`, and `rc=0`: the system interpreter imports the gate.

- [ ] **Step 4: Commit** `feat(scripts): kraken-window.py judges a converge against Kraken's maintenance feed read whole`, after the gate and the per-commit run, its task test files `tests/test_kraken_window.py tests/test_scripts_have_tests.py` (`33 passed in 0.12s` in the scratch run).

- [ ] **Step 5: Probes**, on Step 4's tree, the file `infra/scripts/kraken-window.py`, the test file `tests/test_kraken_window.py`:

| Arm | Pattern | Mutation | `-k` |
|---|---|---|---|
| 1a the horizon dropped | `until = now + dt.timedelta(seconds=HORIZON_SECONDS)` | `s/until = now + dt.timedelta(seconds=HORIZON_SECONDS)/until = now/` | `test_a_window_is_an_api_impacting_entry_over_the_run_or_under_way` |
| 1b the venue's under-way status dropped | `if overlaps or entry.get("status") in UNDER_WAY:` | `s/if overlaps or entry.get("status") in UNDER_WAY:/if overlaps:/` | `test_a_window_is_an_api_impacting_entry_over_the_run_or_under_way` |
| 1c an empty feed read as clear | `if not isinstance(entries, list) or not entries:` | `s/if not isinstance(entries, list) or not entries:/if not isinstance(entries, list):/` | `test_a_feed_not_read_whole_refuses_a_venue_facing_run` |
| 1d any override a reason | `return isinstance(value, str) and len(value.strip()) > 8` | `s/return isinstance(value, str) and len(value.strip()) > 8/return True/` | `test_the_override_admits_a_window_only_with_a_reason` |
| 1e venue exposure inverted | `if args.limit in audit.NO_VENUE_EXPOSURE:` | `s/if args.limit in audit.NO_VENUE_EXPOSURE:/if args.limit not in audit.NO_VENUE_EXPOSURE:/` | `no_venue_exposure or clear_feed` |
| 1f an unreadable span skipped | `raise Unread(f"the entry` | `s/raise Unread(f"the entry/continue  # f"the entry/` | `test_an_api_impacting_entry_without_a_readable_span_is_an_unread_feed` |
| 1g the override not booked | `record["override"] = True` | `s/record\["override"\] = True/record["override"] = False/` | `test_the_override_admits_a_window_only_with_a_reason` |

Each printed `mutate-probe: KILLED (control proven, tree restored byte-identically)` in the scratch run. Commit the verdicts `test(scripts): the Kraken window gate's probe verdicts`.

### Task 2: `converge.sh` runs the gate before its confirm (spec D1, D5–D7)

**Files:**
- Modify: `infra/ansible/scripts/converge.sh`
- Test: `tests/test_converge_sh.py`

**Interfaces:**
- Consumes: Task 1's `kraken-window.py` and its record.
- Produces: rc 5; `kraken_window_override` in `OVERRIDES`; the row's `kraken_window`, which Task 3 counts.

- [ ] **Step 1: `infra/ansible/scripts/converge.sh`.** Each left fence below matches once and is replaced by the fence after it.

```bash
# | rc 3 confirm-abort / no tty | rc 4 preview failed | else the real pass's own exit.
```

```bash
# | rc 3 confirm-abort / no tty | rc 4 preview failed | rc 5 refused by Kraken's maintenance feed, before the confirm
# | else the real pass's own exit.
```

```bash
OVERRIDES="canary_override pins_override engine_window_override arming_override alloy_override engine_preflight_override"
```

```bash
# `kraken_window_override` is no role's: infra/scripts/kraken-window.py, which this script runs before the confirm, reads it.
OVERRIDES="canary_override pins_override engine_window_override arming_override alloy_override engine_preflight_override kraken_window_override"
```

```bash
# The reason's length is the roles' gate; here it only has to parse and name an override.
```

```bash
# The reason's length is the gate's that reads it, a role's or kraken-window.py's; here it only has to parse and name an override.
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
printf 'Type the --limit value (%s) to converge, anything else aborts: ' "$LIMIT" > /dev/tty
```

```bash
python3 - "$LOG" "$PLAYBOOK" "$LIMIT" "$TAGS" "$REV" "$DIRTY" "$rc" "$EV" "$ADIR" "$SKIP" "$WREC" -- "$PLAYBOOK" "$@" <<'PYREC' || echo "converge.sh: RECORD FAILED — append the line above to docs/reference/deploy-log.jsonl by hand" >&2
```

```bash
python3 - "$LOG" "$PLAYBOOK" "$LIMIT" "$TAGS" "$REV" "$DIRTY" "$rc" "$EV" "$ADIR" "$SKIP" "$WREC" "$KWIN" -- "$PLAYBOOK" "$@" <<'PYREC' || echo "converge.sh: RECORD FAILED — append the line above to docs/reference/deploy-log.jsonl by hand" >&2
```

```python
log, playbook, limit, tags, rev, dirty, rc, ev, adir, skip, wrec = sys.argv[1:12]
```

```python
log, playbook, limit, tags, rev, dirty, rc, ev, adir, skip, wrec, kwin = sys.argv[1:13]
```

```python
if preflight is not None:
    rec["preflight"] = preflight
```

```python
if preflight is not None:
    rec["preflight"] = preflight
# The gate's read of Kraken's feed, which a host with no venue exposure is never handed.
if kwin:
    try:
        rec["kraken_window"] = json.loads(kwin)
    except ValueError:
        print(f"converge.sh: KRAKEN WINDOW RECORD UNREADABLE — the row goes without `kraken_window`: {kwin!r}", file=sys.stderr)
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


# Every entry of the tracked fixture closed in 2026-09, so it reads clear for any run after.
CLEAR_FEED = SCRIPT.parents[3] / "tests" / "fixtures" / "kraken_scheduled_maintenances.json"


@pytest.fixture(autouse=True)
def _the_feed_is_a_file_never_kraken(monkeypatch):
    """Every runner here hands the child pytest's `os.environ`, so a run past the preview reads this file and no case
    reaches status.kraken.com; the gate is found through `ZCRYPTO_REPO`, the harness's copy sitting outside the tree."""
    monkeypatch.setenv("ZCRYPTO_KRAKEN_FEED", CLEAR_FEED.as_uri())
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

Then append to the end of the file, after two blank lines:

```python
# --- Kraken's maintenance feed: read whole before the confirm, a venue-facing run refused inside a window ----------


def _feed(tmp_path, *entries) -> str:
    path = tmp_path / "feed.json"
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
    assert "kraken_window" not in json.loads(log.read_text().splitlines()[0])


@pytest.mark.parametrize(("args", "rc"), [(["--check"], 0), ([], 3)])
def test_a_check_or_a_run_with_no_terminal_reads_no_feed(tmp_path, monkeypatch, args, rc):
    monkeypatch.setenv("ZCRYPTO_KRAKEN_FEED", (tmp_path / "no-such-feed.json").as_uri())
    r = run_no_tty(make_harness(tmp_path), ["site.yml", "--limit", "zcrypto-red", *args])
    assert r.returncode == rc, r.stderr
    assert "Kraken" not in r.stderr, r.stderr
```

- [ ] **Step 3: Run the file.** `uv run pytest tests/test_converge_sh.py -q -p no:cacheprovider --basetemp=.tmp/implementer/pt` prints `148 passed, 94 warnings in 16.30s` (at `8a086e785`: `128 passed, 77 warnings in 10.18s`).

- [ ] **Step 4: Commit** `feat(infra): converge.sh refuses a venue-facing run inside a Kraken window before its confirm`, after the gate and the per-commit run, its task test file `tests/test_converge_sh.py` (`4568 passed, 1 skipped, 142 warnings in 261.27s (0:04:21)` in the scratch run).

- [ ] **Step 5: Probes**, on Step 4's tree, the file `infra/ansible/scripts/converge.sh`, the test file `tests/test_converge_sh.py`:

| Arm | Pattern | Mutation | `-k` |
|---|---|---|---|
| 2a the gate not run | `KWIN="$(python3 "$REPO/infra/scripts/kraken-window.py" --limit "$LIMIT" --operands "$EV")" \|\| {` | `s/^KWIN="$(python3 "$REPO\/infra\/scripts\/kraken-window.py" --limit "$LIMIT" --operands "$EV")" \|\| {$/KWIN="" \|\| {/` | `test_a_venue_facing_run_is_refused_before_the_confirm_and_books_no_row` |
| 2b the operands not handed over | ` --operands "$EV"` | `s/ --operands "$EV"//` | `test_the_override_admits_the_run_and_the_row_books_that_it_did` |
| 2c the read not booked | `        rec["kraken_window"] = json.loads(kwin)` | `s/^        rec\["kraken_window"\] = json.loads(kwin)$/        pass/` | `test_a_window_beyond_the_horizon_admits_the_run_and_the_row_books_the_read` |
| 2d the read moved above the preview | `echo "== preview: --check --diff =="` | `s/^echo "== preview: --check --diff =="$/python3 "$REPO\/infra\/scripts\/kraken-window.py" --limit "$LIMIT" >\/dev\/null \|\| exit 5\necho "== preview: --check --diff =="/` | `test_a_check_or_a_run_with_no_terminal_reads_no_feed` |

The table escapes each `|` as `\|`; the command takes it bare. Each printed `mutate-probe: KILLED (control proven, tree restored byte-identically)` in the scratch run. Commit the verdicts `test(infra): converge.sh's Kraken window probe verdicts`.

### Task 3: `kraken-window-overrides` replaces the count the refusal retires (spec D8)

**Files:**
- Modify: `infra/scripts/count-list.sh`
- Test: `tests/test_count_list.py`

**Interfaces:**
- Consumes: the row's `kraken_window.override` (Task 2).
- Produces: the entry `kraken-window-overrides`, which Task 4's bullet names.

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
# The Kraken window's bypasses: the rows whose own read records that the override admitted the run, over a window or
# a feed not read whole. An override riding a clear read admitted nothing, and a host with no venue exposure reads none.
# retire when: kraken_window_override is gone from infra/scripts/kraken-window.py — no bypass left to count
c_kraken_window_overrides() {
  local since
  since="$(round_closed_at)" || return 2
  jq -c --arg since "$since" 'select(($since == "" or (.ts | fromdate) >= ($since | fromdate)) and .kraken_window.override == true)' "${COUNT_LIST_DEPLOY_LOG:-docs/reference/deploy-log.jsonl}" | wc -l
}
```

```bash
  emit "converges-inside-a-kraken-window" c_converges_inside_a_kraken_window
```

```bash
  emit "kraken-window-overrides" c_kraken_window_overrides
```

- [ ] **Step 2: `tests/test_count_list.py`.** Each left fence matches once and is replaced by the fence after it.

```python
SCRIPT = REPO / "infra" / "scripts" / "count-list.sh"
FEED = REPO / "tests" / "fixtures" / "kraken_scheduled_maintenances.json"
```

```python
SCRIPT = REPO / "infra" / "scripts" / "count-list.sh"
```

```python
            **os.environ,
            "COUNT_LIST_FEED_SNAPSHOT": str(FEED),
```

```python
            **os.environ,
```

```python
    "capture-hosts-converged-within-an-hour": [  # a pair wholly before the close, and a pair whose later row is at it
```

```python
    "kraken-window-overrides": [
        {
            "ts": ts,
            "limit": "zcrypto-red",
            "tags": "capture",
            "rc": 0,
            "extra_vars": {"kraken_window_override": "an approved fix inside the window"},
            "kraken_window": {"verdict": "window", "windows": ["w1ndow000000"], "override": True},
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
@pytest.mark.parametrize(
    "booked",
    [
        pytest.param({"verdict": "clear", "windows": [], "override": False}, id="a-clear-read"),
        pytest.param({"verdict": "window", "windows": ["w1ndow000000"], "override": False}, id="not-admitted-by-it"),
        pytest.param(None, id="no-read"),
    ],
)
def test_kraken_window_overrides_counts_a_run_the_override_admitted_and_nothing_else(tmp_path, booked):
    git_dir = _history(tmp_path, closes_a_round=True)
    entry = "kraken-window-overrides"
    row = {key: value for key, value in WINDOWED[entry][1].items() if key != "kraken_window"}
    if booked is not None:
        row["kraken_window"] = booked
    assert _windowed(tmp_path, entry, git_dir, rows=[row]).stdout == f"{entry}\t0\n"


@pytest.mark.parametrize("entry", sorted(WINDOWED))
def test_a_deploy_log_count_with_no_closed_round_is_an_error_and_all_still_counts(tmp_path, entry):
```

- [ ] **Step 3: Commit** `feat(scripts): kraken-window-overrides replaces the count converge.sh's refusal retires`, after the gate and the per-commit run, its task test file `tests/test_count_list.py` (`1 failed, 1108 passed, 1 deselected, 94 warnings in 123.88s (0:02:03)` in the scratch run, the one failure the corpus case below). `tests/test_count_list.py::test_the_corpus_names_every_entry_but_the_two_the_script_carries_on_its_own` is red at this commit by construction — the corpus still names `converges-inside-a-kraken-window` — until Task 4's bullet lands; the message says so.

- [ ] **Step 4: Probes**, on Step 3's tree, the file `infra/scripts/count-list.sh`, the test file `tests/test_count_list.py`, each arm's line `322`:

| Arm | Pattern | Mutation | `-k` |
|---|---|---|---|
| 3a the override conjunct dropped | ` and .kraken_window.override == true` | `322s/ and \.kraken_window\.override == true//` | `test_kraken_window_overrides_counts_a_run_the_override_admitted_and_nothing_else` |
| 3b the round's window dropped | `select(($since == "" or (.ts \| fromdate) >= ($since \| fromdate)) and .kraken_window` | `322s/select((\$since == "" or (\.ts \| fromdate) >= (\$since \| fromdate)) and /select(/` | `test_a_deploy_log_count_reads_the_rows_since_the_round_closed_and_every_row_under_all and kraken` |

The table escapes each `|` as `\|`; the command takes it bare. Each printed `mutate-probe: KILLED (control proven, tree restored byte-identically)` in the scratch run. Commit the verdicts `test(scripts): kraken-window-overrides' probe verdicts`.

### Task 4: The fleet rule's Kraken bullet names the refusal and its bypass count (spec D8)

**Files:**
- Modify: `.claude/rules/fleet-deploys.md`

Load `.claude/skills/zcrypto-refine-rules/SKILL.md` first and read *Before you write guidance*: the bullet lands on ground 1 (the refusal enforces it, and the bullet names it) and ground 2 (the venue account); it rides its own `claude(rules)` commit; it does not grow the ambient set.

- [ ] **Step 1: Replace line 7 of `.claude/rules/fleet-deploys.md`**, the bullet opening `- Never converge or reboot a venue-facing fleet host`, matching once, whole, with:

```markdown
- Never converge or reboot a venue-facing fleet host — `zcrypto`, `zcrypto-red`, `zcrypto-ops`, where the `capture`, `engine` and `ops` roles run — inside a Kraken maintenance window, an entry of `https://status.kraken.com/api/v2/scheduled-maintenances.json` that `infra/scripts/deploy-log-audit.py`'s `api_impacting` keeps; an empty or truncated feed is no evidence of a clear window. `converge.sh` reads the feed whole before its confirm and refuses a run inside a window or on a feed it cannot read, `-e '{"kraken_window_override": "<reason>"}'` the bypass, with the user's explicit approval; a reboot or hand restart reads it whole at planning time and again immediately before (set: deploy-log rows whose `kraken_window` says the override admitted them, since the last refine round closed; count: `infra/scripts/count-list.sh kraken-window-overrides`).
```

- [ ] **Step 2: Check it.** `infra/scripts/count-list.sh ambient-bytes` prints `ambient-bytes	19655` (`ambient-bytes	19656` at `8a086e785`), so the commit carries no `Ambient grows by` line; `uv run python infra/scripts/guidance-guard.py --uncounted .claude/rules/fleet-deploys.md` prints nothing and exits 0.

- [ ] **Step 3: Commit** `claude(rules): the Kraken window bullet names converge.sh's refusal, its bypass and its count`, after the gate and the per-commit run, which reads `624 passed, 1 deselected, 94 warnings in 31.81s` in the scratch run; the message says the corpus test Task 3 left red is green at this commit.

### Task 5: The order-path drills page names no retired count (spec D8)

**Files:**
- Modify: `infra/runbooks/drills-order-path.md`

A top-level page under `infra/runbooks/`: load `.claude/skills/zcrypto-refine-rules/SKILL.md`'s *Before you write guidance* first. Docs-only, no task reviewer.

- [ ] **Step 1:** In `infra/runbooks/drills-order-path.md`, the text

```markdown
(no count command: `converges-inside-a-kraken-window` reads deploy-log rows, and an induction is not one)
```

matching once, reads

```markdown
(no count command: an induction writes no deploy-log row, and `converge.sh`'s refusal does not see it)
```

- [ ] **Step 2: Check it.** `uv run python infra/scripts/guidance-guard.py --uncounted infra/runbooks/drills-order-path.md` prints nothing and exits 0; `uv run pre-commit run --files infra/runbooks/drills-order-path.md` passes with nothing rewritten. `infra/scripts/consumers.sh --tests --direct infra/runbooks/drills-order-path.md` exits 2, no reader, so the commit names the gate and no test run; `infra/scripts/prove-inert.py` refuses the page (`exit 4` in the scratch run, a fence it cannot parse), so the message does not call the diff prose-only.

- [ ] **Step 3: Commit** `docs(runbooks): the order-path drills' window line names no retired count`.

### Task 6: Decisions log

Decisions log: none — the change is tooling; no phase's subject, research or execution, is decided by it (spec D9).
