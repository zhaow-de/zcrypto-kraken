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
_EXACT = "a subject of ninety characters, the longest one that is kept whole: " + "x" * 22
_MEMO = f"""\
# a journal

## NEW IDEAS

- an idea — Due: 2026-08-01 — outside the queue

{memo_due.QUEUE}\x20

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
- ⬜ **an item whose line opens with a span**
  ```span``` Due: 2026-09-28 — beside it
- ⬜ **two on a line** — Due: 2026-09-25 — the first; Due: 2026-09-24 — the second
- ⬜ **days in a dependency**
  - DependsOn: the date 2026-8-28
  - DependsOn: date 2026/08/28 (its `ripe_when`)
  - DependsOn: 2026-09-23
  - DependsOn: #12 (merged 2026-08-02)
  - DependsOn: the date it merged
  - DependsOn: 28/08/2026
#12 merged, a line that is no heading
  - Due: 2026-09-27 — below a line that opens with a hash
- ✅ **a done item before a heading**

##### a deeper heading

  - Due: 2026-09-26 — under a heading that follows a done item

#### another package — Due: 2026-08-26 — on its heading line

- ✅ **a done item above seven marks**
####### seven marks open no heading
  - Due: 2026-08-04 — nobody owes this

#### a package of fields

- Who: me
  - Due: 2026-09-10 — below the package's Who
- Why: a reason
  - Due: 2026-09-11 — below its Why
- Size: M
  - Due: 2026-09-12 — below its Size
- DependsOn: #12
  - Due: 2026-09-13 — below its DependsOn
- ⬜ **an item with a day no calendar holds**
  - Due: 2026-13-40 — typed wrong
###### six marks open a heading
  - Due: 2026-09-14 — below six marks
- ⬜ **the first bold** and **a second**
  - Due: 2026-09-15 –\t- , every mark around it
  - PastDue: 2026-08-06 — a word that ends in the field's name
  - Due: 2026-08-281 — a day with a digit too many
  - Due: 2026-09-17 — a hash # in the text
  ~~ two tildes open no fence
  `` two ticks and no more
- ⬜ **{_EXACT}**
  - Due: 2026-09-18
- ✅ **a done item above a rule**
--- Due: 2026-08-08 — a rule, no item
#### a heading with a trailing space\x20
  - Due: 2026-09-19 — below it
####
  - Due: 2026-09-20 — below a bare heading
  - Due: 2026-09-21 — chase the PastDue: invoice

# A LEVEL-ONE SECTION

- **not the queue's** — Due: 2026-08-05

## ABANDONED ITEMS

- **dropped** — Due: 2026-08-03
  ```
  a fence outside the queue
"""


def _memo(tmp_path, text=_MEMO):
    path = tmp_path / "memo.md"
    path.write_text(text, encoding="utf-8")
    return path


def test_the_read_takes_the_live_queues_dated_fields_and_nothing_else(tmp_path):
    assert len(_EXACT) == memo_due._SUBJECT_CUT
    read = memo_due.read_memo(_memo(tmp_path))
    assert read.unreadable is None
    assert [(f.subject, f.day, f.what, f.line) for f in read.fields] == [
        ("the weekly read", date(2026, 8, 29), "the week's report", 13),
        ("T0001 — a topic's item", date(2026, 8, 20), "the read that slipped", 16),
        ("T0001 — a topic's item", date(2026, 9, 5), "the one after", 17),
        ("a plain bullet with no bold subject", None, "next Monday — a day nobody typed", 21),
        (_LONG[:89] + "…", date(2026, 10, 1), "", 24),
        ("the next milestone", date(2026, 8, 2), "under a heading, in no item", 28),
        ("a package", date(2026, 8, 25), "the package's own step", 33),
        ("an item of the package", date(2026, 9, 20), "its step", 35),
        ("an item whose line opens with a span", date(2026, 9, 28), "beside it", 40),
        ("two on a line", date(2026, 9, 25), "the first", 41),
        ("two on a line", date(2026, 9, 24), "the second", 41),
        ("days in a dependency", date(2026, 9, 27), "below a line that opens with a hash", 50),
        ("a deeper heading", date(2026, 9, 26), "under a heading that follows a done item", 55),
        ("another package — Due: 2026-08-26 — on its heading line", date(2026, 8, 26), "on its heading line", 57),
        ("a package of fields", date(2026, 9, 10), "below the package's Who", 66),
        ("a package of fields", date(2026, 9, 11), "below its Why", 68),
        ("a package of fields", date(2026, 9, 12), "below its Size", 70),
        ("a package of fields", date(2026, 9, 13), "below its DependsOn", 72),
        ("an item with a day no calendar holds", None, "2026-13-40 — typed wrong", 74),
        ("six marks open a heading", date(2026, 9, 14), "below six marks", 76),
        ("the first bold", date(2026, 9, 15), "every mark around it", 78),
        ("the first bold", None, "2026-08-281 — a day with a digit too many", 80),
        ("the first bold", date(2026, 9, 17), "a hash # in the text", 81),
        (_EXACT, date(2026, 9, 18), "", 85),
        ("a heading with a trailing space", date(2026, 9, 19), "below it", 89),
        ("", date(2026, 9, 20), "below a bare heading", 91),
        ("", date(2026, 9, 21), "chase the PastDue: invoice", 92),
    ]


def test_due_is_a_day_that_has_come_oldest_first(tmp_path):
    read = memo_due.read_memo(_memo(tmp_path))
    assert [(f.day, f.line) for f in read.due(TODAY)] == [
        (date(2026, 8, 2), 28),
        (date(2026, 8, 20), 16),
        (date(2026, 8, 25), 33),
        (date(2026, 8, 26), 57),
        (date(2026, 8, 29), 13),
    ]
    assert [f.line for f in read.undated] == [21, 74, 80]
    assert read.next_day(TODAY) == date(2026, 9, 5)
    assert read.next_day(date(2026, 10, 1)) is None


@pytest.mark.parametrize(
    ("text", "names"),
    [
        (None, "could not be read"),
        ("## NEW IDEAS\n\n- **an item** — Due: 2026-08-01\n", "has no `## WORK-ITEMS QUEUE` section"),
        (
            "## WORK-ITEMS QUEUE\n\n- **an item**\n  ```\n  - Due: 2026-08-01\n  ```\n",
            "holds a fenced block in its queue, at line 4",
        ),
        ("## WORK-ITEMS QUEUE\n\n- **an item**\n\n~~~\n", "holds a fenced block in its queue, at line 5"),
        ("## WORK-ITEMS QUEUE\n\n- **an item**\n\n~~~ a `tick` in its info\n", "holds a fenced block in its queue, at line 5"),
        *(
            (
                f"## WORK-ITEMS QUEUE\n\n- **an item**\n  {mark} {run}\n    Due: 2026-08-01\n    {run}\n",
                "holds a fenced block in its queue, at line 4",
            )
            for mark, run in [("-", "```"), ("*", "```"), ("+", "~~~"), ("1.", "~~~"), ("2)", "```"), (">", "```")]
        ),
    ],
)
def test_a_memo_the_reader_cannot_take_whole_is_unreadable(tmp_path, text, names):
    path = tmp_path / "memo.md" if text is None else _memo(tmp_path, text)
    read = memo_due.read_memo(path)
    assert read.fields == [] and names in read.unreadable, read


def test_a_memo_that_is_not_utf8_is_unreadable(tmp_path):
    path = tmp_path / "memo.md"
    path.write_bytes(b"## WORK-ITEMS QUEUE\n\n- **an item** \xff Due: 2026-08-01\n")
    read = memo_due.read_memo(path)
    assert read.fields == [] and "could not be read" in read.unreadable, read
