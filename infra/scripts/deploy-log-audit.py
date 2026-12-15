#!/usr/bin/env python3
"""Count the deploy-log rows that landed inside a published Kraken API-impacting maintenance window (`maintenance`) or outside the engine's 4-hourly inter-cycle gap (`engine-window`).

Both arms are counts and neither is a gate: they exit 0 whatever they find, and the reader judges.
The one non-zero exit is an unreachable feed, which is an absent measurement rather than a clean one.

An engine row's `window` is the record site.yml's engine play writes after its window assert and converge.sh copies
into the row: a row carrying it is judged on it, and a row without it by inference, counted as `inferred`, as is a row
whose `window` is not the four-key record the play writes, which the audit also names on stderr.

It is also the feed's shared module: converge.sh's window gate and the procedures page's planning read file a whole
read of the feed through `file_feed_read`.
"""

from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys
import urllib.request

FEED_URL = "https://status.kraken.com/api/v2/scheduled-maintenances.json"
FEED_TIMEOUT_SECONDS = 20
USER_AGENT = "zcrypto-deploy-log-audit"

_REPO = pathlib.Path(__file__).resolve().parents[2]
DEPLOY_LOG = _REPO / "docs" / "reference" / "deploy-log.jsonl"

# The engine's window: a row must sit at least `_AFTER_BOUNDARY_SECONDS` past a 4-hourly boundary and
# leave at least `_BEFORE_BOUNDARY_SECONDS` before the next one.
_CYCLE_SECONDS = 4 * 60 * 60
_AFTER_BOUNDARY_SECONDS = 1800
_BEFORE_BOUNDARY_SECONDS = 600
# `site.yml` opens the gap this long after the boundary cycle's journalled completion, and keeps the fixed floor
# above only when it cannot read one (spec 00083 D6). For a row without a well-formed record this audit cannot read the journal; a
# cycle cannot complete before its boundary, so this is the earliest the playbook can have admitted such a row.
_AFTER_COMPLETION_SECONDS = 300

EXIT_OK = 0
EXIT_FEED_UNREACHABLE = 2


def at(stamp: str) -> dt.datetime:
    """The log's and the feed's `...Z` stamps, which `fromisoformat` does not take as written."""
    return dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))


def instant(value: str) -> dt.datetime:
    try:
        moment = at(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"not an ISO 8601 instant: {value!r}") from exc
    if moment.tzinfo is None:
        raise argparse.ArgumentTypeError(f"{value!r} carries no offset or Z, so it names no instant")
    return moment


def load_rows(path: pathlib.Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


# Same word-boundary shape as `cli/snapshot/delistings.py`'s `_mentions`, for the same reason.
_NAMES_AN_API = re.compile(r"(?<![A-Za-z0-9])(?:websocket|rest)(?![A-Za-z0-9])", re.IGNORECASE)


def _update_bodies(entry: dict) -> list[str]:
    updates = entry.get("incident_updates")
    return [str(u.get("body") or "") for u in updates if isinstance(u, dict)] if isinstance(updates, list) else []


# The feed's entries the owner ruled not a window, by the entry's own `id`: an announcement filed as a
# scheduled maintenance, its span no outage.
# `maintenance_conflicts` in `cli/engine/draftplan.py`, rung 2's planner, does not carry this set.
NOT_A_WINDOW = {
    "3zrrdvpscrx8": "Unified WebSocket API now available for Derivatives, 2026-11-19T11:00Z to 2027-03-01T23:59Z",
    "5v1dygshcn34": "Unified WebSocket API now available for Derivatives, re-posted, 2026-11-23T09:30Z to 2027-03-01T23:59Z",
    "71qyw00snp22": "Upcoming change to count on ClosedOrders, TradesHistory and Ledgers REST API endpoints",
}


def ruled_not_a_window(entry: dict) -> bool:
    """An entry whose `id` the owner ruled not a window."""
    return entry.get("id") in NOT_A_WINDOW


def api_impacting(maintenances: list[dict]) -> list[dict]:
    """The entries naming WebSocket or REST in a component, in their own name or in an update's body, less those
    in `NOT_A_WINDOW` -- an empty `components` under a plain name is not an absent impact: the venue has named
    WebSocket API clients in an entry's `incident_updates[].body` alone. The pair of this reader is
    `maintenance_conflicts` in `cli/engine/draftplan.py`.

    Case-folded because the venue spells the same component `WebSocket` and `Websocket` across
    entries, and word-bounded because `REST` is an API: a substring test reads `restart`,
    `Restricted` and `Interest` as API-impacting and books a converge against a window that
    constrains nothing.
    """
    out = []
    for entry in maintenances:
        if ruled_not_a_window(entry):
            continue
        texts = [c.get("name", "") for c in entry.get("components", [])] + [entry.get("name", "")] + _update_bodies(entry)
        if any(_NAMES_AN_API.search(text) for text in texts):
            out.append(entry)
    return out


def inside_window(stamp: str, window: dict) -> bool:
    """A row is inside a window when its stamp falls between that window's own bounds."""
    return at(window["scheduled_for"]) <= at(stamp) <= at(window["scheduled_until"])


def _since_boundary(stamp: str) -> int:
    moment = at(stamp)
    return (moment.hour * 3600 + moment.minute * 60 + moment.second) % _CYCLE_SECONDS


def inside_gap(stamp: str) -> bool:
    """A row is inside the engine's gap when it clears the boundary behind it and the one ahead."""
    since = _since_boundary(stamp)
    return since >= _AFTER_BOUNDARY_SECONDS and _CYCLE_SECONDS - since >= _BEFORE_BOUNDARY_SECONDS


def carried_the_override(row: dict) -> bool:
    """A JSON-null `engine_window_override` is no override: the play reads it as none."""
    return (row.get("extra_vars") or {}).get("engine_window_override") is not None


def on_the_completion_floor(row: dict) -> bool:
    """For a row without a well-formed record: one short of the fixed floor that the playbook can have admitted on a completed
    cycle's floor instead. Success is sufficient evidence of that, since the window assert precedes it, and not necessary: a
    run admitted and failed later counts as outside. A row that carried the bypass is left to the fixed gap, since its
    reason may be what admitted it: a value the play refused as a reason reads outside although a floor admitted it."""
    since = _since_boundary(row["ts"])
    admitted = row["rc"] == 0 and not carried_the_override(row)
    return admitted and _AFTER_COMPLETION_SECONDS <= since < _AFTER_BOUNDARY_SECONDS


def carries_the_record(row: dict) -> bool:
    window = row.get("window")
    if (
        isinstance(window, dict)
        and set(window) == {"at", "floor", "arm", "override"}
        and type(window["at"]) is int
        and type(window["floor"]) is int
        and window["arm"] in ("journal", "fixed")
        and type(window["override"]) is bool
    ):
        return True
    if "window" in row:
        print(f"engine row {row['ts']}: `window` is not the play's record, judged by inference: {window!r}", file=sys.stderr)
    return False


def outside_on_its_record(row: dict) -> bool:
    """The close is measured from the boundary after the recorded clock, not the row's stamp: a play admitted late that
    ran across the next boundary is outside."""
    window = row["window"]
    if window["override"]:
        return False
    closes = (window["at"] // _CYCLE_SECONDS + 1) * _CYCLE_SECONDS - _BEFORE_BOUNDARY_SECONDS
    return window["at"] < window["floor"] or at(row["ts"]).timestamp() > closes


def fetch_maintenances(url: str = FEED_URL, timeout: int = FEED_TIMEOUT_SECONDS) -> list[dict]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)["scheduled_maintenances"]


def read_snapshot(path: str) -> list[dict]:
    return json.loads(pathlib.Path(path).read_text())["scheduled_maintenances"]


def write_snapshot(path: str, maintenances: list[dict]) -> None:
    """The feed's own shape, so a snapshot reads back through the same filter the network path uses."""
    payload = {"scheduled_maintenances": maintenances}
    pathlib.Path(path).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


FEED_SET = "kraken-maintenance-feed"
# The push runs before converge.sh's confirm, whose wait and the pass fit inside the gate's horizon with this beside them.
PUSH_TIMEOUT_SECONDS = 120


def main_checkout(start: pathlib.Path) -> pathlib.Path | None:
    """The clone's main checkout, from it or any of its worktrees; None where `start` is in no clone."""
    found = subprocess.run(
        ["git", "-C", str(start), "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True
    )
    return pathlib.Path(found.stdout.strip()).parent if found.returncode == 0 else None


def keep_feed_read(checkout: pathlib.Path, read_at: dt.datetime, feed: bytes, upcoming: bytes) -> tuple[pathlib.Path, pathlib.Path]:
    """The feed and its upcoming list as read whole, under the checkout's `data/kraken-maintenance-feed/` by their read
    time in UTC, `YYYYMMDDTHHMMSSZ`, which is also each file's mtime; a read time already kept is refused, not rewritten."""
    keep = checkout / "data" / FEED_SET
    keep.mkdir(exist_ok=True)
    stamp = read_at.astimezone(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    paths = (keep / f"{stamp}.json", keep / f"{stamp}-upcoming.json")
    for path, body in zip(paths, (feed, upcoming)):
        with path.open("xb") as fh:
            fh.write(body)
        os.utime(path, (read_at.timestamp(), read_at.timestamp()))
    return paths


def push_feed_set(checkout: pathlib.Path) -> int:
    """`zcrypto data push --set kraken-maintenance-feed` from the checkout, its output on stderr; its rc, -1 where it
    could not run. The gate's stdout is its record, so the push writes nothing there."""
    argv = ["uv", "run", "--no-sync", "zcrypto", "data", "push", "--set", FEED_SET]
    try:
        return subprocess.run(argv, cwd=checkout, stdout=sys.stderr, timeout=PUSH_TIMEOUT_SECONDS).returncode
    except (OSError, subprocess.TimeoutExpired) as exc:
        print(f"{' '.join(argv)}: {type(exc).__name__}: {exc}", file=sys.stderr)
        return -1


def file_feed_read(checkout: pathlib.Path | None, read_at: dt.datetime, feed: bytes, upcoming: bytes) -> str:
    """A whole read kept, then pushed to the NAS; the line the operator reads. Neither failing raises: a read not
    filed changes no verdict."""
    if checkout is None:
        return "Kraken's feed read is not kept: no clone holds this directory"
    try:
        kept, _ = keep_feed_read(checkout, read_at, feed, upcoming)
    except OSError as exc:
        return f"Kraken's feed read is not kept under {checkout / 'data' / FEED_SET}: {type(exc).__name__}: {exc}"
    if push_feed_set(checkout) == 0:
        return f"Kraken's feed read kept as {kept.name} and its upcoming list, and pushed to the NAS"
    return (
        f"Kraken's feed read kept as {kept} and its upcoming list, not on the NAS: "
        f"`uv run zcrypto data push --set {FEED_SET}` from {checkout} sends it"
    )


# Hosts whose converge touches nothing that speaks to the venue; re-judged by
# `tests/test_deploy_log_audit.py::test_the_venue_facing_derivation_still_holds`.
NO_VENUE_EXPOSURE = frozenset(
    {"nas", "zaccess", "zcrypto-valkey1", "zcrypto-valkey2", "zcrypto-valkey3", "zcrypto-mon", "zcrypto-hc"}
)


def run_maintenance(rows: list[dict], windows: list[dict], *, venue_facing_only: bool = False) -> int:
    considered = [row for row in rows if not (venue_facing_only and row.get("limit", "") in NO_VENUE_EXPOSURE)]
    hits = [
        (row["ts"], row.get("limit", ""), window["name"])
        for row in considered
        for window in windows
        if inside_window(row["ts"], window)
    ]
    scope = " venue-facing" if venue_facing_only else ""
    print(f"rows inside an API-impacting window {len(hits)} of {len(considered)}{scope}")
    for stamp, limit, name in hits:
        print(f"  {stamp} {limit} {name}")
    return EXIT_OK


def _inventory_groups() -> dict[str, set[str]]:
    spec = importlib.util.spec_from_file_location("pins_converged", pathlib.Path(__file__).with_name("pins-converged.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.inventory_groups(_REPO)


def gated_by_the_engine_window(row: dict, groups: dict[str, set[str]]) -> bool:
    """Mirrors site.yml: its window guard carries `cache-link` too, and a skipped `engine` holds the cache_link role off."""
    tags = row["tags"].split(",")
    if "engine" in tags:
        return True
    if "engine" in (row.get("skip_tags") or "").split(","):
        return False
    reached = {h for part in (row.get("limit") or "all").split(",") for h in (groups.get(part.strip()) or {part.strip()})}
    return "cache-link" in tags and bool(reached & groups.get("engine_host", set()))


def run_engine_window(rows: list[dict]) -> int:
    groups = _inventory_groups()
    engine = [row for row in rows if gated_by_the_engine_window(row, groups)]
    recorded, inferred = [], []
    for row in engine:
        (recorded if carries_the_record(row) else inferred).append(row)
    floor = [row for row in inferred if on_the_completion_floor(row)]
    outside = [row for row in recorded if outside_on_its_record(row)]
    outside += [row for row in inferred if not inside_gap(row["ts"]) and row not in floor]
    failed = [row for row in engine if row["rc"] != 0]
    overridden = [row for row in engine if carried_the_override(row) or (row in recorded and row["window"]["override"])]
    print(
        f"engine rows {len(engine)} outside window {len(outside)} failed {len(failed)} overridden {len(overridden)}"
        f" inferred {len(inferred)} of which on the completion floor {len(floor)}"
    )
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("arm", choices=["maintenance", "engine-window"])
    parser.add_argument("--log", default=str(DEPLOY_LOG), help="the deploy log to read (default: the tracked one)")
    parser.add_argument("--snapshot", help="write the fetched windows here, so a later count keeps this run's coverage")
    parser.add_argument("--from-snapshot", dest="from_snapshot", help="read the windows from this file instead of the network")
    parser.add_argument(
        "--venue-facing",
        dest="venue_facing",
        action="store_true",
        help=f"count only rows whose host has venue exposure (excludes {', '.join(sorted(NO_VENUE_EXPOSURE))})",
    )
    parser.add_argument("--since", type=instant, help="count only the rows stamped at or after this instant")
    args = parser.parse_args(argv)

    rows = load_rows(pathlib.Path(args.log))
    if args.since:
        rows = [row for row in rows if at(row["ts"]) >= args.since]
    if args.arm == "engine-window":
        if args.snapshot or args.from_snapshot or args.venue_facing:
            parser.error("--snapshot, --from-snapshot and --venue-facing belong to the maintenance arm")
        return run_engine_window(rows)

    if args.snapshot and args.from_snapshot:
        parser.error("--snapshot records what the network returned; --from-snapshot reads instead of the network")
    if args.from_snapshot:
        maintenances = read_snapshot(args.from_snapshot)
    else:
        try:
            maintenances = fetch_maintenances()
        except (OSError, TimeoutError, ValueError, KeyError) as exc:
            print(f"feed unreachable: {exc}", file=sys.stderr)
            return EXIT_FEED_UNREACHABLE
        if args.snapshot:
            write_snapshot(args.snapshot, maintenances)
    return run_maintenance(rows, api_impacting(maintenances), venue_facing_only=args.venue_facing)


if __name__ == "__main__":
    sys.exit(main())
