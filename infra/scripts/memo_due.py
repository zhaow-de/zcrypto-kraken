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
_HEADING = re.compile(r"(?P<marks>#{1,6})(?:\s+(?P<text>.*))?$")
_FENCE = re.compile(r"\s*(?:(?:[-*+]|\d+[.)])\s+|>\s*)*(?P<run>`{3,}|~{3,})(?P<rest>.*)")
_BOLD = re.compile(r"\*\*(.+?)\*\*")
_DUE = re.compile(r"\bDue:\s*(?P<rest>.*?)(?=\bDue:|$)")
_DEPENDS = re.compile(r"\bDependsOn:(?:.*?\bthe date\s+|\s*(?:date\s+)?)(?P<day>\d+[-/][^\s,;)]*)")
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
    fenced = 0
    heading = subject = ""
    for number, line in enumerate(lines, 1):
        if head := _HEADING.match(line):
            if len(head["marks"]) <= 2:
                in_queue = line.strip() == QUEUE
                saw_queue = saw_queue or in_queue
            heading = subject = _subject((head["text"] or "").strip())
            done = False
        if not in_queue:
            continue
        # CommonMark: a backtick fence's info string holds no backtick.
        if (mark := _FENCE.match(line)) and not (mark["run"][0] == "`" and "`" in mark["rest"]):
            fenced = fenced or number
        if item := _ITEM.match(line):
            package_field = _FIELD.match(item["text"])
            done = False if package_field else item["text"].startswith(DONE)
            subject = heading if package_field else _subject(item["text"])
        if done:
            continue
        for due in _DUE.finditer(line):
            dated = _DAY.match(due["rest"])
            day = _day(dated["day"]) if dated else None
            what = dated["what"] if dated and day else due["rest"]
            read.fields.append(DatedField(subject, day, what.strip(" \t—–-:;,."), number))
        if depends := _DEPENDS.search(line):
            token = depends["day"].rstrip(".")
            day = _day(token)
            read.fields.append(DatedField(subject, day, "its `DependsOn:` date" if day else f"`DependsOn:` day `{token}`", number))
    if fenced:
        read.fields.clear()
        read.unreadable = f"the memo {memo} holds a fenced block in its queue, at line {fenced}: the reader takes none there"
    elif not saw_queue:
        read.unreadable = f"the memo {memo} has no `{QUEUE}` section"
    return read
