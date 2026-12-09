"""The memo's dated fields for the daily pass, in the shape the memo protocol's "Item shape and sequencing" fixes (`.claude/skills/zcrypto-grooming/references/memo-protocol.md`)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

QUEUE = "## WORK-ITEMS QUEUE"
DONE = "✅"
_ITEM = re.compile(r"^- (?P<text>.*)")
_FIELD = re.compile(r"(?:Who|Why|Size|Due|DependsOn):")
_FENCE = re.compile(r"\s*(?P<run>`{3,}|~{3,})(?P<info>.*)")
_BOLD = re.compile(r"\*\*(.+?)\*\*")
_DUE = re.compile(r"\bDue:\s*(?P<rest>.*)")
_DEPENDS = re.compile(r"\bDependsOn:.*?\bthe date (?P<day>\d{4}-\d{2}-\d{2})\b")
_DAY = re.compile(r"(?P<day>\d{4}-\d{2}-\d{2})\b(?P<what>.*)")
_SUBJECT_CUT = 90


@dataclass(frozen=True)
class DatedField:
    subject: str
    day: date | None
    what: str
    line: int


@dataclass
class MemoRead:
    fields: list[DatedField] = field(default_factory=list)
    unreadable: str | None = None

    def due(self, today: date) -> list[DatedField]:
        return sorted((f for f in self.fields if f.day is not None and f.day <= today), key=lambda f: (f.day, f.line))

    @property
    def undated(self) -> list[DatedField]:
        """A field no day could be read from: reported, since a mistyped day would otherwise never come due."""
        return [f for f in self.fields if f.day is None]

    def next_day(self, today: date) -> date | None:
        return min((f.day for f in self.fields if f.day is not None and f.day > today), default=None)


def _day(text: str) -> date | None:
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _subject(text: str) -> str:
    bold = _BOLD.search(text)
    subject = bold.group(1) if bold else text
    return subject if len(subject) <= _SUBJECT_CUT else subject[: _SUBJECT_CUT - 1] + "…"


def read_memo(memo: Path) -> MemoRead:
    read = MemoRead()
    try:
        lines = memo.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        read.unreadable = f"the memo could not be read: {exc}"
        return read
    in_queue = saw_queue = done = False
    fence: tuple[str, int, bool] | None = None  # the open fence's run of marks, its line, whether the queue held it
    heading = subject = ""
    for number, line in enumerate(lines, 1):
        mark = _FENCE.match(line)
        if fence:
            # CommonMark's close: the opener's character, at least its length, nothing after.
            if mark and mark["run"][0] == fence[0][0] and len(mark["run"]) >= len(fence[0]) and not mark["info"].strip():
                fence = None
            continue
        if mark and not (mark["run"][0] == "`" and "`" in mark["info"]):
            fence = (mark["run"], number, in_queue)
            continue
        if line.startswith("#"):
            if line.startswith("## "):
                in_queue = line.strip() == QUEUE
                saw_queue = saw_queue or in_queue
            heading = subject = _subject(line.lstrip("#").strip())
            done = False
        if not in_queue:
            continue
        if item := _ITEM.match(line):
            package_field = _FIELD.match(item["text"])
            done = False if package_field else item["text"].startswith(DONE)
            subject = heading if package_field else _subject(item["text"])
        if done:
            continue
        if due := _DUE.search(line):
            dated = _DAY.match(due["rest"])
            day = _day(dated["day"]) if dated else None
            what = dated["what"].strip(" \t—–-:;,.") if dated and day else due["rest"].strip()
            read.fields.append(DatedField(subject, day, what, number))
        if depends := _DEPENDS.search(line):
            day = _day(depends["day"])
            what = "its `DependsOn:` date" if day else f"`DependsOn: the date {depends['day']}`"
            read.fields.append(DatedField(subject, day, what, number))
    if fence and (fence[2] or not saw_queue):
        read.unreadable = f"the memo {memo} opens a fenced block at line {fence[1]} and never closes it"
    elif not saw_queue:
        read.unreadable = f"the memo {memo} has no `{QUEUE}` section"
    return read
