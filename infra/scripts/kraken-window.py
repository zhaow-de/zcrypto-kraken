#!/usr/bin/env python3
"""converge.sh's Kraken window gate: may a converge of `--limit` run now, by Kraken's maintenance feeds read whole?

Exit 0 admits the run and exit 1 refuses it. A host in `deploy-log-audit.py`'s `NO_VENUE_EXPOSURE` is admitted
with nothing read and nothing printed, and every other host is venue-facing: the feed and its upcoming list are
read whole, a window open now or opening within `HORIZON_SECONDS` refuses the run, and so does a feed not read
whole, unless the run carries `kraken_window_override` with a reason. On a venue-facing host stdout is the record
of the read, and stderr the line the operator reads.

Which entries are API-impacting is `deploy-log-audit.py`'s `api_impacting`, `NOT_A_WINDOW` out. `ZCRYPTO_KRAKEN_FEED` names another URL to read in place of the feed, its upcoming list where `upcoming_url` puts it, and the record books any run that read one as `feed_substituted`.
"""

# retire when: infra/ansible/site.yml itself refuses a run inside a Kraken maintenance window, or every host in converge.sh's HOSTS is in deploy-log-audit.py's NO_VENUE_EXPOSURE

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
# A run whose operands name no override, told apart from one that names it null.
_ABSENT = object()


class Unread(Exception):
    """The feed was not read whole, or read as nothing a window can be ruled out by; `entry` is the one entry it
    names, which an id in `NOT_A_WINDOW` would take out of the window test."""

    def __init__(self, why: str, entry: dict | None = None):
        super().__init__(why)
        self.entry = entry


def upcoming_url(url: str) -> str:
    """The feed's upcoming list: `.../scheduled-maintenances.json` -> `.../scheduled-maintenances/upcoming.json`."""
    return url.removesuffix(".json") + "/upcoming.json"


def read_feed(url: str, *, may_be_empty: bool = False, bodies: list[bytes] | None = None) -> list[dict]:
    """The entries of a feed read whole; its body appended to `bodies` once it is."""
    request = urllib.request.Request(url, headers={"User-Agent": audit.USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=audit.FEED_TIMEOUT_SECONDS) as response:
            body = response.read()
            payload = json.loads(body)
    except Exception as exc:  # a timeout, an HTTP error, a short body or a reply that is not JSON alike
        raise Unread(f"{url}: {type(exc).__name__}: {exc}") from exc
    entries = payload.get("scheduled_maintenances") if isinstance(payload, dict) else None
    if not isinstance(entries, list) or not (entries or may_be_empty):
        raise Unread(f"{url} carries no scheduled_maintenances entries")
    if not all(isinstance(entry, dict) for entry in entries):
        raise Unread(f"{url} carries an entry that is not an object")
    if bodies is not None:
        bodies.append(body)
    return entries


def read_feeds(url: str, bodies: list[bytes] | None = None) -> list[dict]:
    """The feed's entries, then those of its upcoming list, which may be empty, whose `id` the feed does not carry."""
    entries = read_feed(url, bodies=bodies)
    ids = [entry.get("id") for entry in entries if entry.get("id") is not None]
    upcoming = read_feed(upcoming_url(url), may_be_empty=True, bodies=bodies)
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
            why = f"the entry {_named(entry)} has no readable span or status ({type(exc).__name__}: {exc})"
            raise Unread(why, entry) from exc
        if overlaps or under_way:
            found.append(entry)
    return found


def override_reason(operands: str) -> object:
    """The value of the run's `kraken_window_override`, or `_ABSENT` where no operand names it."""
    for operand in operands.split("\x1e"):
        if operand[:1] == "{":
            parsed = json.loads(operand)
            if OVERRIDE in parsed:
                return parsed[OVERRIDE]
    return _ABSENT


def is_a_reason(value: object) -> bool:
    """A reason: a string of more than eight characters once stripped."""
    return isinstance(value, str) and len(value.strip()) > 8


def _named(entry: dict) -> str:
    return f"{entry.get('name')!r} {entry.get('scheduled_for')} to {entry.get('scheduled_until')} ({entry.get('status')}, id {entry.get('id')})"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--limit", required=True)
    parser.add_argument("--operands", default="", help="converge.sh's -e operands, joined by RS")
    parser.add_argument(
        "--keep",
        type=pathlib.Path,
        help="the main checkout: a whole read of Kraken's own feed is kept in its data/, the verdict unchanged",
    )
    parser.add_argument(
        "--kept", type=pathlib.Path, help="the file the gate names a kept read in, for converge.sh's push as it ends"
    )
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
    unread_entry = None
    bodies: list[bytes] = []
    try:
        found = windows_over(read_feeds(url, bodies), now)
    except Unread as exc:
        record["verdict"] = "unreadable"
        unread_entry = exc.entry
        why = f"Kraken's maintenance feed was not read whole ({exc}), and an unread feed is no evidence the window is clear"
    else:
        if found:
            record["verdict"] = "window"
            record["windows"] = [entry.get("id") or entry.get("name") for entry in found]
            why = (
                f"{args.limit} speaks to the venue and a Kraken maintenance window is open or opens within "
                f"{HORIZON_SECONDS // 60} min: " + "; ".join(_named(entry) for entry in found)
            )
    if args.keep is not None and not record["feed_substituted"] and len(bodies) == 2:
        kept, line = audit.keep_whole_read(args.keep, now, *bodies)
        if kept is not None and args.kept is not None:
            try:
                args.kept.write_text(f"{kept.name}\n", encoding="utf-8")
                line += "; converge.sh pushes it once it ends"
            except OSError as exc:
                line += f", not named for converge.sh's push: {type(exc).__name__}: {exc}"
        print(f"converge.sh: {line}", file=sys.stderr)
    if record["verdict"] == "clear":
        print(f"converge.sh: Kraken's maintenance feed read whole at {record['read_at']}: no window over this run", file=sys.stderr)
        print(json.dumps(record, sort_keys=True))
        return 0

    reason = override_reason(args.operands)
    if is_a_reason(reason):
        record["override"] = True
        print(f"converge.sh: {OVERRIDE} accepted: {reason} -- over: {why}", file=sys.stderr)
        print(json.dumps(record, sort_keys=True))
        return 0
    print(f"converge.sh: REFUSED -- {why}.", file=sys.stderr)
    if reason is not _ABSENT:
        print(f"converge.sh: {OVERRIDE} is a reason of more than 8 characters, not {reason!r}", file=sys.stderr)
    print(
        f'converge.sh: wait it out and run the line again, or, on the owner\'s word, pass -e \'{{"{OVERRIDE}": "<why this cannot wait>"}}\'',
        file=sys.stderr,
    )
    if record["verdict"] == "window" or unread_entry is not None:
        print(
            "converge.sh: or, if the owner rules an entry no window, add its id to infra/scripts/deploy-log-audit.py's NOT_A_WINDOW",
            file=sys.stderr,
        )
    print(json.dumps(record, sort_keys=True))
    return 1


if __name__ == "__main__":
    sys.exit(main())
