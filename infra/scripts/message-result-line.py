"""The commit-msg guard over a message's pytest result lines. A `uv run pytest` command the message names (COMMAND, in a
code span or on a whole line, a fenced block's lines among them) is followed in its paragraph by its result line, and
that line is the summary the last logged run of that command printed from the checkout's top level over the tree being
committed (`git write-tree`); a result line no command precedes is one some run from the top level over that tree
printed, or a quotation in a code span outside a fence. The log is RUN_LOG under the common git dir, the name
`tests/conftest.py` writes. A PLACEHOLDER in the command stands for one or more of the run's arguments, which end at
ARGS_END; the words before `uv run` are not compared. A command inside a quoted word of PROBE's own command, the one
after its `--`, is the probe's, its line the verdict, and names no run. Below git's scissors line is the diff
`commit -v` appends."""

# retire when: a prepare-commit-msg hook in .pre-commit-config.yaml writes each named run's result line from RUN_LOG itself, no line reaching a message by paste

from __future__ import annotations

import json
import pathlib
import re
import shlex
import subprocess
import sys
from typing import NamedTuple

SCISSORS = "# ------------------------ >8 ------------------------"
FENCE = re.compile(r"\s*`{3,}[^`]*")
RUN_LOG = "zcrypto-pytest-runs.jsonl"
SPAN = re.compile(r"`([^`\n]*)`")
COMMAND = re.compile(
    r"(?:^(?:\$\s+)?|&&\s*|;\s*)(?:timeout \S+\s+)?"
    r"(?:env )?(?:[A-Z_][A-Z0-9_]*=\S*\s+)*uv run (?:-{1,2}[a-z][a-z-]*(?:[ =][^\s-]\S*)?\s+)*(?:python -m )?pytest(?=\s|$)"
)
# pytest's outcome words, `_pytest.terminal.KNOWN_TYPES` pluralized, which tests/test_message_result_line.py holds to it.
_OUTCOME = r"(?:failed|passed|skipped|deselected|xfailed|xpassed|warnings?|errors?|subtests (?:passed|failed|skipped))"
_COLLECTED = r"(?:\d+(?:/\d+)? tests?|no tests) collected(?: \(\d+ deselected\))?"
SUMMARY = re.compile(rf"(?:\d+ {_OUTCOME}(?:, \d+ {_OUTCOME})*|no tests ran|{_COLLECTED}) in \d+\.\d\ds(?: \(\d+:\d\d:\d\d\))?")
PLACEHOLDER = re.compile(r"<[^<>\n]*>|\$\{?[A-Za-z_][A-Za-z0-9_]*\}?|\$\([^()\n]*\)")
# Where a command's arguments end: a shell tail, or the mark a message puts before its result line; a quoted word is skipped.
ARGS_END = re.compile(r"""("(?:[^"\\]|\\.)*"|'[^']*')|(?:\|\|?|&&|;|[&\d]?>)|\)|\s(?:#|->|→|\()|\s[—–]|:\s|,\s""")
HOLE = "\0"
PROBE = "mutate-probe.sh"
CONTINUES = re.compile(r"\s*(?:-[-\w]|[\w.]*/)")


class Claim(NamedTuple):
    line: int
    command: str | None
    summary: str


def _in_the_probe(before: str) -> bool:
    """Whether `before` ends inside a quoted word of the command PROBE runs: the script's name, its unquoted `--`,
    then a quote still open."""
    quote, past = "", False
    at = before.find(PROBE)
    for i in range(at if at >= 0 else len(before), len(before)):
        char = before[i]
        if quote:
            quote = "" if char == quote and before[i - 1] != "\\" else quote
        elif char in "'\"":
            quote = char
        elif before.startswith("-- ", i) and before[i - 1].isspace():
            past = True
    return past and bool(quote)


def _launcher(text: str) -> re.Match[str] | None:
    found = COMMAND.search(text)
    return None if found and _in_the_probe(text[: found.start()]) else found


def read(raw: str) -> tuple[list[Claim], list[tuple[int, str]]]:
    """Each named command with the result line after it in its paragraph, a result line no command precedes there
    (`command` None) unless it sits in a code span, and a refusal for a command with no result line. A paragraph is
    read as one line, so a wrapped code span holds."""
    claims: list[Claim] = []
    refusals: list[tuple[int, str]] = []
    paragraphs: list[list[tuple[int, str, bool]]] = [[]]
    fenced = False
    for number, line in enumerate(raw.split("\n"), 1):
        if line.startswith(SCISSORS):
            break
        if FENCE.fullmatch(line):
            fenced = not fenced
        elif line.strip():
            paragraphs[-1].append((number, line.replace("`", " ") if fenced else line, fenced))
        elif paragraphs[-1]:
            paragraphs.append([])
    for paragraph in filter(None, paragraphs):
        starts, text = [], ""
        for number, line, _ in paragraph:
            starts.append((len(text), number, len(line)))
            text += line + " "
        quoted = SPAN.sub(lambda m: " " * len(m.group()), text)
        events = [(m.start(), "command", m.group(1).strip()) for m in SPAN.finditer(text) if _launcher(m.group(1).strip())]
        launchers = []
        for (start, _, length), (_, _, in_fence) in zip(starts, paragraph):
            whole = quoted[start : start + length]
            if launcher := _launcher(whole.strip()):
                lead = start + len(whole) - len(whole.lstrip())
                launchers.append((lead, lead + launcher.start(), lead + launcher.end(), start + length if in_fence else None))
        # A whole line's command reads on to its result line over the lines CONTINUES takes as its wrapped arguments;
        # inside a fence, its own line ends it.
        bounds = [at for _, at, _, _ in launchers] + [at for at, _, _ in events] + [len(text)]
        bounds += [start for (start, _, _), (_, line, in_fence) in zip(starts, paragraph) if in_fence or not CONTINUES.match(line)]
        for lead, at, end, own in launchers:
            stop = own or min(b for b in bounds if b > at)
            cut = SUMMARY.search(text, end, stop)
            events.append((at, "command", quoted[lead : cut.start() if cut else stop].rstrip(" :—–-")))
        spans = [m.span() for m in SPAN.finditer(text)]
        for m in SUMMARY.finditer(text):
            inside = any(a < m.start() and m.end() < b for a, b in spans)
            events.append((m.start(), "quoted" if inside else "summary", m.group()))
        pending: tuple[int, str] | None = None
        for offset, kind, found in sorted(events):
            number = max(n for s, n, _ in starts if s <= offset)
            if kind == "command":
                if pending:
                    refusals.append(_unanswered(*pending))
                pending = (number, found)
            elif pending:
                claims.append(Claim(pending[0], pending[1], found))
                pending = None
            elif kind == "summary":
                claims.append(Claim(number, None, found))
        if pending:
            refusals.append(_unanswered(*pending))
    return claims, refusals


def _unanswered(line: int, command: str) -> tuple[int, str]:
    return line, f"`{command}` names a run, and no result line follows it in its paragraph"


def _pattern(command: str) -> list[str]:
    args = command[COMMAND.search(command).end() :]
    words = PLACEHOLDER.sub(HOLE, args)
    end = next((m.start() for m in ARGS_END.finditer(words) if not m.group(1)), len(words))
    return shlex.split(words[:end])


def _fits(pattern: list[str], args: list[str]) -> bool:
    if not pattern:
        return not args
    head, rest = pattern[0], pattern[1:]
    if head == HOLE:
        return any(_fits(rest, args[n:]) for n in range(1, len(args) + 1))
    word = re.compile(".+".join(map(re.escape, head.split(HOLE))))
    return bool(args) and word.fullmatch(args[0]) is not None and _fits(rest, args[1:])


def runs(log: pathlib.Path) -> list[dict]:
    """The log's entries in the order they were written; a line that does not parse is skipped."""
    found = []
    for line in log.read_text(errors="replace").splitlines() if log.is_file() else []:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and isinstance(entry.get("args"), list) and all(isinstance(a, str) for a in entry["args"]):
            found.append(entry)
    return found


def check(claims: list[Claim], logged: list[dict], tree: str) -> list[tuple[int, str]]:
    refusals: list[tuple[int, str]] = []
    for claim in claims:
        if claim.command is None:
            if not any(run.get("tree") == tree and run.get("dir") == "." and run.get("summary") == claim.summary for run in logged):
                refusals.append((claim.line, f"no run over this tree printed '{claim.summary}'"))
            continue
        try:
            pattern = _pattern(claim.command)
        except ValueError:
            refusals.append((claim.line, f"`{claim.command}` does not read as a command: an unclosed quote"))
            continue
        own = [run for run in logged if _fits(pattern, run["args"])]
        here = [run for run in own if run.get("tree") == tree and run.get("dir") == "."]
        if here and here[-1].get("summary") == claim.summary:
            continue
        if here:
            last = here[-1]
            said = f"'{last.get('summary')}' at {last.get('ts')}"
            refusals.append(
                (claim.line, f"'{claim.summary}' is not what the last run of `{claim.command}` over this tree printed: {said}")
            )
        elif any(run.get("tree") == tree for run in own):
            away = sorted({str(run.get("dir")) for run in own if run.get("tree") == tree})
            refusals.append((claim.line, f"`{claim.command}` ran over this tree only from {', '.join(away)}, not the top level"))
        elif own:
            refusals.append(
                (
                    claim.line,
                    f"no run of `{claim.command}` over this tree is logged; its last, at {own[-1].get('ts')}, ran over another",
                )
            )
        else:
            refusals.append((claim.line, f"no run of `{claim.command}` is logged"))
    return refusals


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout.strip()


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: message-result-line.py <commit-message-file>", file=sys.stderr)
        return 2
    try:
        raw = pathlib.Path(argv[1]).read_bytes().decode("utf-8", errors="replace")
    except OSError as exc:
        print(f"message-result-line: cannot read {argv[1]}: {exc.strerror or exc}", file=sys.stderr)
        return 2
    claims, refusals = read(raw)
    if claims:
        try:
            tree = _git("write-tree")
            log = pathlib.Path(_git("rev-parse", "--path-format=absolute", "--git-common-dir")) / RUN_LOG
        except (OSError, subprocess.CalledProcessError) as exc:
            said = str(getattr(exc, "stderr", None) or exc).strip()
            print(f"message-result-line: cannot read the tree being committed: {said}", file=sys.stderr)
            return 2
        try:
            logged = runs(log)
        except OSError as exc:
            print(f"message-result-line: cannot read the run log {log}: {exc.strerror or exc}", file=sys.stderr)
            return 2
        refusals += check(claims, logged, tree)
    if not refusals:
        return 0
    print("message-result-line: refused")
    for number, reason in sorted(refusals):
        print(f"  - line {number}: {reason}")
    print(
        "  a result line is pasted from the run of the command beside it, made from the checkout's top level after the"
        " last change the commit stages (a detached worktree at the same tree counts), the command on one line and its"
        " line after it; a run is over the working tree, untracked files included, so a change or an untracked file the"
        " commit leaves out puts every run here over another tree; a run under `CI` or `GITHUB_ACTIONS` or whose files"
        f" changed while it ran logs nothing, and so, silently, does one whose writer fails (its log `{RUN_LOG}` in the"
        " common git dir or the lock beside it not writable, or git failing) and the first run after a writer crashed"
        " mid-line; a command named and not run is written without its `uv run` launcher, and a result line quoted from"
        " a record, not this commit's run, goes in a code span outside a fenced block and not as the first result line"
        " after a named command in its paragraph; a run's output pasted under a whole-line command goes in a fenced"
        " block, since an unfenced line under it that opens with a flag or a path reads as its wrapped arguments"
    )
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
