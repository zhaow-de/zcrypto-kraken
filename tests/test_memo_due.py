from __future__ import annotations

import importlib.util
import sys
from datetime import date
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parents[1] / "infra" / "scripts" / "memo_due.py"
_spec = importlib.util.spec_from_file_location("memo_due", _SCRIPT)
memo_due = importlib.util.module_from_spec(_spec)
sys.modules["memo_due"] = memo_due
_spec.loader.exec_module(memo_due)

TODAY = date(2026, 8, 29)
_LONG = "a subject that runs well past the cut the report gives a row, far enough that the row would wrap twice over"
_MEMO = f"""\
# a journal

## NEW IDEAS

- an idea — Due: 2026-08-01 — outside the queue

## WORK-ITEMS QUEUE

### a milestone

- ⬜ **the weekly read**
  - Who: me — Size: S
  - Due: 2026-08-29 — the week's report
- 🔄 **T0001 — a topic's item** — Who: me — DependsOn: the date 2026-08-28 (the topic's `ripe_when`).
  - MERGED 2026-08-01 as `abc1234`; DependsOn: #12 (merged 2026-08-02)
  - Due: 2026-08-20: the read that slipped.
  - Due: 2026-09-05 — the one after
- ✅ **a done item** — DONE 2026-08-27
  - Due: 2026-08-01 — nobody owes this
- a plain bullet with no bold subject
  - Due: next Monday — a day nobody typed
  - DependsOn: the date 2026-13-40
- 👁 **{_LONG}**
  - Due: 2026-10-01

### the next milestone

  - Due: 2026-08-02 — under a heading, in no item

#### a package

- Who: me — Size: M
- Due: 2026-08-25 — the package's own step
- ⬜ **an item of the package**
  - Due: 2026-09-20 — its step
- ✅ **a done item of the package**
  - Due: 2026-08-03 — nobody owes this either
- DependsOn: the date 2026-08-27
- ⬜ **an item with a fenced block**
  ```
# not a heading
  ```
  - Due: 2026-09-30 — below the fence

## ABANDONED ITEMS

- **dropped** — Due: 2026-08-03
"""


def _memo(tmp_path, text=_MEMO):
    path = tmp_path / "memo.md"
    path.write_text(text, encoding="utf-8")
    return path


def test_the_read_takes_the_live_queue_items_dated_fields_and_nothing_else(tmp_path):
    read = memo_due.read_memo(_memo(tmp_path))
    assert read.unreadable is None
    assert [(f.subject, f.day, f.what, f.line) for f in read.fields] == [
        ("the weekly read", date(2026, 8, 29), "the week's report", 13),
        ("T0001 — a topic's item", date(2026, 8, 28), "its `DependsOn:` date", 14),
        ("T0001 — a topic's item", date(2026, 8, 20), "the read that slipped", 16),
        ("T0001 — a topic's item", date(2026, 9, 5), "the one after", 17),
        ("a plain bullet with no bold subject", None, "next Monday — a day nobody typed", 21),
        ("a plain bullet with no bold subject", None, "`DependsOn: the date 2026-13-40`", 22),
        (_LONG[:89] + "…", date(2026, 10, 1), "", 24),
        ("the next milestone", date(2026, 8, 2), "under a heading, in no item", 28),
        ("a package", date(2026, 8, 25), "the package's own step", 33),
        ("an item of the package", date(2026, 9, 20), "its step", 35),
        ("a package", date(2026, 8, 27), "its `DependsOn:` date", 38),
        ("an item with a fenced block", date(2026, 9, 30), "below the fence", 43),
    ]


def test_due_is_a_day_that_has_come_oldest_first(tmp_path):
    read = memo_due.read_memo(_memo(tmp_path))
    assert [(f.day, f.line) for f in read.due(TODAY)] == [
        (date(2026, 8, 2), 28),
        (date(2026, 8, 20), 16),
        (date(2026, 8, 25), 33),
        (date(2026, 8, 27), 38),
        (date(2026, 8, 28), 14),
        (date(2026, 8, 29), 13),
    ]
    assert [f.line for f in read.undated] == [21, 22]
    assert read.next_day(TODAY) == date(2026, 9, 5)
    assert read.next_day(date(2026, 10, 1)) is None


@pytest.mark.parametrize(
    ("text", "names"),
    [
        (None, "could not be read"),
        ("## NEW IDEAS\n\n- **an item** — Due: 2026-08-01\n", "has no `## WORK-ITEMS QUEUE` section"),
    ],
)
def test_a_memo_that_is_absent_or_has_no_queue_is_unreadable(tmp_path, text, names):
    path = tmp_path / "memo.md" if text is None else _memo(tmp_path, text)
    read = memo_due.read_memo(path)
    assert read.fields == [] and names in read.unreadable, read
