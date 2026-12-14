"""The merge-pr gate: every reason a pull request is not ready to merge, or GATE PASSED."""

# retire when:
#  1. state and draft — GitHub's merge button is the only path to a merge, which a closed or draft PR has none of
#  2. mergeable — GitHub refuses CONFLICTING and UNKNOWN on every merge path, the API's included
#  3. mergeStateStatus — .github/settings.yml's branch protection is the one gate the repo trusts, this evaluator no longer defense in depth
#  4. reviewDecision — reviews are required in .github/settings.yml, so a CHANGES_REQUESTED is BLOCKED under arm 3
#  5. CI — GitHub's required `Full test suite` check is the only CI gate the repo trusts, a pending run refused by it alone
#  6. checklist — the PR template carries no task list, or GitHub refuses a merge over an unchecked box
#  7. read line — a reader's row lives in the PR's checks instead of its body
#  8. records exemption — arm 7 goes, or RECORDS has no directory left whose README declares its PRs outside the pre-push read
#  9. ambient growth — the commit-msg hook running infra/scripts/guidance-guard.py sees every rewrite, or the `Ambient grows by` line leaves the message
# 10. change-index row — docs/reference/change-index.md is rendered from the merges and owes no hand-written row, or open-pr writes the row as a check

from __future__ import annotations

import fnmatch
import html
import json
import pathlib
import re
import subprocess
import sys
import unicodedata

REPO = "zhaow-de/zcrypto-kraken"
GUARD = pathlib.Path(__file__).with_name("guidance-guard.py")
INDEX = "docs/reference/change-index.md"
# The rendered files a rebase onto a moved base resolves by hand: the change index and the topics index.
RENDERED = (INDEX, "docs/open-topics/README.md")
JOURNAL = "docs/reference/ops-journal/"
# The records family: directories whose README declares an append-only record; a PR carrying only their records
# has nothing for a reviewer to re-true, and the README that declares them is not a record.
RECORDS = (JOURNAL, "docs/reference/rung2-box/", "docs/reference/rung3/")
# The fleet's two deploy records: a PR whose every file is one of them takes no read, whatever its branch is named.
DEPLOY_RECORDS = ("docs/reference/fleet-pins.md", "docs/reference/deploy-log.jsonl")
DEPENDABOT = "dependabot[bot]"
# `commits` is here because `read_line_fails`'s dependabot arm reads it: a field an arm reads and this
# fetch omits is not a missing exemption, it is a refusal on every PR of that shape.
FIELDS = "number,headRefName,baseRefName,state,mergeable,mergeStateStatus,reviewDecision,isDraft,statusCheckRollup,body,headRefOid,commits"
READ_LINE = re.compile(r"^Read before push by: *(.+?) +at +([0-9a-f]{7,40}) *$", re.M)
# The key grammar of `_keys` in tests/test_change_index.py, which decides whether a merge owes a row: only
# its topic alternative case-folds, so a global re.I here would make `ITER-7` a key to the gate alone.
BRANCH_KEY = re.compile(r"\biter-\d{1,3}\b|\b\d{5}\b|\b[Tt]\d{4}\b")
FLOOR = re.compile(r"Claude (Opus|Fable)\b", re.I)
FABLE_PATHS = (
    "CLAUDE.md",
    ".claude/",
    "cli/engine/",
    "cli/capture/",
    "infra/ansible/roles/capture/",
    "infra/ansible/roles/engine/",
)
# The PR files endpoint lists a renamed file under its new path in `filename` and its old one in `previous_filename`.
# Both are paths the PR changed: a file moved out of a Fable path into a plain one touches the Fable path.
PR_FILES_JQ = ".[] | .filename, (.previous_filename // empty)"
# .github/workflows/capture-image.yml's on.push.paths, the pushes that build the engine image.
IMAGE_PATHS = ("cli/**", "pyproject.toml", "uv.lock", "infra/docker/**")
# The Fable floor is substitutable, and only by a line that says so in the body. An Opus read on a Fable path
# passes when this line carries a reason -- written where the merge decision is read, so the substitution is
# visible to whoever opens the PR later, instead of being a gate nobody can see was bypassed.
SUBSTITUTE = re.compile(r"^Fable floor substituted by Opus: *(\S.*?) *$", re.M)
# A reason has to be one somebody wrote. These are the strings that arrive when nobody did: the placeholder this
# repo prints in its own instructions (the sibling READ_LINE arm below refuses `<...>` for the same reason), and
# the tokens a filler reaches for. The content bar is distinct alphanumerics rather than length, so a short honest
# reason in any script passes -- `no Fable` and `Fable配額已用盡` are reasons; `aaaaaaaaaaaa` and `............`
# are not.
_PLACEHOLDER = re.compile(r"^(?:todo|tbd|n/?a|none|x|reason|why|fill in|placeholder)\b", re.I)
_MIN_REASON_CHARS = 6
_MIN_DISTINCT = 3
# Zero-width and other format characters pad a reason to any length while rendering as nothing, so they go before
# anything is measured; HTML entities are unescaped first, because `&lt;reason&gt;` renders as the placeholder the
# `<` check exists to refuse; and NFKC folds the fullwidth forms of the filler tokens onto the tokens themselves.
_INVISIBLE = re.compile(r"[\u00ad\u200b-\u200f\u2028-\u202e\u2060-\u2064\ufeff]")


def _normalised(reason: str) -> str:
    reason = unicodedata.normalize("NFKC", html.unescape(reason))
    return " ".join(_INVISIBLE.sub("", reason).split())


def _is_a_stated_reason(reason: str) -> bool:
    """Whether a reason says something. A determined author can always write a plausible falsehood; what this
    refuses is the reason nobody wrote -- the placeholder, a filler token, a run of one character."""
    reason = _normalised(reason)
    if reason.startswith("<") or _PLACEHOLDER.match(reason):
        return False
    if len(reason) < _MIN_REASON_CHARS:
        return False
    return len({c.casefold() for c in reason if c.isalnum()}) >= _MIN_DISTINCT


# A body is read as a reader sees it, which a pair of regexes cannot do: an unterminated `<!--` hides everything
# after it in the rendered page, a fence closes only on a run of its own character at least as long as its opener
# (so a ``` inside a ```` block is content, not a close), and an unterminated fence renders the rest as code. Each
# of those hid a line from the reader while a regex pass still saw it, and the mirror failure is as bad: a stray
# line-initial fence, or a `-->` in the author's own prose under the template's comment opener, swallowed a real
# read line and the gate then refused a legitimate PR for the wrong reason. So the body is walked once, in order,
# with the state a renderer keeps. `<details>` goes with them: collapsed by default is not visible either.
# A fence opener, CommonMark's shape: at most three spaces of indent, a run of three or more backticks or
# tildes, and for a backtick fence an info string with no backtick in it (`” ```gh pr view``` ”` is a paragraph,
# not an opener). The bound matters in both directions -- four spaces is an indented code block, which RENDERS
# its backticks, and treating it as an opener hid the rest of a body that a reader can see in full.
# A tilde fence's info string may carry backticks; a backtick fence's may not (`” ```gh pr view``` ”` is a
# paragraph, not an opener). The bound therefore belongs to the backtick branch alone -- applied to both, it
# declined a tilde opener that a renderer honours, and everything below it counted as body.
_FENCE_OPEN = re.compile(r"^ {0,3}(?:(?P<run>`{3,})[^`]*|(?P<trun>~{3,}).*)$")
_FENCE_CLOSE = re.compile(r"^ {0,3}(?P<run>`{3,}|~{3,}) *$")
# A checkbox is a list item whose text opens with `[ ]`; the marker inside a code span or mid-sentence renders as text.
# `(?:> *)*` admits a box behind a quote marker the walk left in place -- one the marker regex declines: indented four
# or more columns, which is a list item's nested content or indented code, or set off by a character that is content
# rather than indent, which is a paragraph. The walk tracks no list, so such a marker hides nothing and its box still
# counts: loud wherever the page draws no box there, never silent where it draws one.
_UNCHECKED_BOX = re.compile(r"^\s*(?:> *)*(?:[-*+]|\d+[.)]) +\[ \]", re.M)
# A marker may be indented at most three spaces, and only spaces -- the first from column 0, a nested one from the end
# of the marker containing it, as the page measures each: this walk tracks no list item, so a marker further in opens
# nothing (see `_UNCHECKED_BOX` for what it still counts).
_QUOTE_MARKERS = re.compile(r"^(?: {0,3}> ?)+")


def _quote_depth(raw: str) -> int:
    """How many blockquotes a line sits in, by its leading markers."""
    m = _QUOTE_MARKERS.match(raw)
    return m.group(0).count(">") if m else 0


def _at_depth(raw: str, depth: int) -> str:
    """The line as the blockquote `depth` levels deep sees it: that many markers, and the indent before them, off."""
    return re.sub(rf"^(?: {{0,3}}> ?){{{depth}}}", "", raw)


# What CommonMark's condition 6 admits after the tag name; `\b` would open a block on `<details-x> text`, a paragraph.
_TAG_END = r"(?=[ \t>]|/>|$)"
_HTML_BLOCK_TAG = re.compile(r"</?(?:details|summary)" + _TAG_END)
_OPENERS = ("<!--", "<details", "</details", "<summary", "</summary")
# An inline code span renders its content as text, so a `<!--` or a `</details>` inside one is neither an opener
# nor a closer. Masking keeps the line's length, so an index found in the masked line slices the real one.
_CODE_SPAN = re.compile(r"(?P<ticks>`+)(?:(?!(?P=ticks)).)*(?P=ticks)", re.S)
# `--!>` closes a comment in every browser, so a body using it renders in full and the gate must agree.
_COMMENT_CLOSE = re.compile(r"--!?>")


def _outside_code_spans(line: str) -> str:
    """The line with each inline code span blanked to spaces -- same length, so offsets still line up."""
    return _CODE_SPAN.sub(lambda m: " " * len(m.group(0)), line)


def _as_a_reader_sees_it(body: str, *, keep_collapsed: bool = False) -> str:
    """The body with everything a rendered PR hides removed: comments (terminated or not, `--!>` included), fenced
    blocks (nested or not), `<details>` blocks, and quoted lines.

    `keep_collapsed` keeps the two a renderer still shows: `<details>` content and quoted lines. The read line must
    be plainly visible, so it is judged without them; a checklist item inside either is an item GitHub renders and
    counts, so gate 6 is judged with them -- as the page renders them. A `<details>` or `<summary>` line, opening or
    closing, opens an HTML block that runs to the next blank line (CommonMark block condition 6) -- blank at the
    quote depth the block opened under, so a `>`-only line is content to an unquoted block -- and inside it nothing
    is markdown, so a box written there is literal text and not counted.

    Two rules keep this close to a renderer without becoming one. A fence is decided before any inline markup is
    masked, because a renderer settles fences first -- and, under `keep_collapsed`, on the line with its quote
    markers off, since a fence inside a blockquote is still a fence. And a comment or `<details>` HIDES what
    follows it only when it opens the line and closes on a later one -- an HTML block; treating an unterminated
    `<!--` in the middle of a sentence as an opener threw away the rest of a body a reader can see in full.
    """
    visible: list[str] = []
    fence: str | None = None  # the opening run, when inside a fenced block
    in_comment = False
    in_details = False
    html_block = False  # keep_collapsed only: inside a details/summary HTML block, up to its blank line
    open_depth = 0  # keep_collapsed only: the quote depth the open fence or comment began at; 0 when not quoted
    html_depth = 0  # keep_collapsed only: the same for the open HTML block
    for raw in body.splitlines():
        # A fence, comment or HTML block opened inside a blockquote takes no lazy continuation, so the first line
        # at a lesser quote depth ends the blockquote and closes it; a fence opened outside a quote treats a quoted
        # line as literal content.
        # Under keep_collapsed every derivation that measures a column works on the line with tabs expanded from
        # its own start, which is the column the page counts from, so a tab after a quote marker measures as the
        # page measures it; inside an unquoted fence the line is literal content and is read raw.
        src = raw.expandtabs(4) if keep_collapsed else raw
        depth = _quote_depth(src) if keep_collapsed else 0
        if open_depth and depth < open_depth:
            fence, in_comment, open_depth = None, False, 0
        # Every closer is read at the depth its construct opened under: a quoted fence sees a deeper-quoted line as
        # literal content, and nothing open sees every depth, so an opener is found wherever it sits.
        if not keep_collapsed or (fence is not None and not open_depth):
            line = raw
        elif open_depth:
            line = _at_depth(src, open_depth)
        else:
            line = _QUOTE_MARKERS.sub("", src)
        if html_block:
            if html_depth and depth < html_depth:
                html_block, html_depth = False, 0  # the blockquote ended: this line is read
            elif not _at_depth(src, html_depth).strip():
                html_block, html_depth = False, 0
                continue
            else:
                continue
        if fence is not None:
            run = _FENCE_CLOSE.match(line)
            if run and run.group("run")[0] == fence[0] and len(run.group("run")) >= len(fence):
                fence, open_depth = None, 0
            continue
        if in_comment or in_details:
            # Inside a comment BLOCK a renderer parses no markdown, so a `-->` written in backticks still
            # closes it; inside a `<details>` element markdown resumes after the blank line, so a span there
            # is content.
            masked = line if in_comment else _outside_code_spans(line)
            if in_comment:
                m = _COMMENT_CLOSE.search(masked)
                if not m:
                    continue
                if keep_collapsed:
                    # The closing line is the HTML block's last line: what follows `-->` on it is raw text a reader can
                    # see, never a list item, so gate 6 does not read it while the read line's walk still does.
                    in_comment, open_depth = False, 0
                    continue
                line, in_comment, open_depth = line[m.end() :], False, 0
            else:
                at = masked.find("</details>")
                if at < 0:
                    continue
                line, in_details = line[at + len("</details>") :], False
        opener = _FENCE_OPEN.match(line)
        if opener:
            fence = opener.group("run") or opener.group("trun")
            open_depth = depth
            continue
        # An inline comment or details element, opened and closed on this line, takes its own span and nothing
        # more. Code spans are masked so a `<!--` written as prose about this gate is not read as markup.
        while True:
            masked = _outside_code_spans(line)
            pairs = []
            at = masked.find("<!--")
            if at >= 0:
                closer = _COMMENT_CLOSE.search(masked, at)
                if closer:
                    pairs.append((at, closer.end()))
            at = masked.find("<details")
            if at >= 0:
                close_at = masked.find("</details>", at)
                if close_at >= 0:
                    pairs.append((at, close_at + len("</details>")))
            if not pairs:
                break
            a, b = min(pairs)
            line = line[:a] + line[b:]
        # A block-level opener -- first non-space text on the line -- hides every line until its closer, or to the
        # end of the document when it has none; opened on a quoted line, it ends with the blockquote instead.
        stripped = line.lstrip()
        # An HTML block or comment admits at most three columns of indent (CommonMark, the bound `_FENCE_OPEN` spells
        # as `{0,3}`); four is an indented code block on the page, literal, hiding nothing and drawing no box. `line`
        # already has its tabs expanded and its markers off; only spaces are stripped here, since `lstrip()` would
        # take a non-breaking space, which is content.
        if keep_collapsed and stripped.startswith(_OPENERS):
            bare = line.lstrip(" ")
            if not bare.startswith(_OPENERS) or len(line) - len(bare) > 3:
                continue
        if stripped.startswith("<!--"):
            in_comment = True
            open_depth = depth
            continue
        if keep_collapsed and _HTML_BLOCK_TAG.match(stripped):
            html_block, html_depth = True, depth
            continue
        if stripped.startswith("<details") and not keep_collapsed:
            # Gate 6's mode is excluded: the arm above took every `<details`-prefixed spelling condition 6 opens a
            # block on, so what falls here -- `<detailsx>` alone on its line, `<details-x> text` -- is a block that
            # ends at the next blank line or a paragraph, never something a closer ends, and a box below it is one
            # gate 6 must count.
            in_details = True
            continue
        if stripped.startswith(">") and not keep_collapsed:
            continue
        visible.append(line)
    return "\n".join(visible)


def _before_anything_that_can_hide(body: str) -> str:
    """The body up to the first line that OPENS a comment, a `<details>` element or a fence, terminated or not.

    Depth for the arm that LIFTS a floor, and the only guard here whose correctness does not rest on
    out-parsing a renderer. Three review rounds found seven ways for the walk above to disagree with the page,
    and every unsafe one put the substitution line below a delimiter line -- so the line counts in the plain
    prefix and nowhere else. An earlier version cut at UNTERMINATED constructs alone and would have caught none
    of them, including neither of the two its own docstring cited, which is why the qualifier is gone.

    The cost is named rather than hidden: a terminated fence or `<details>` block between the read line and the
    substitution starts refusing, and the refusal says where the line goes. `open-pr` already puts it directly
    under the read line. The read line itself is judged by the walk alone -- refusing a real read because prose
    below it quotes a command costs more than it buys.
    """
    out: list[str] = []
    for raw in body.splitlines():
        stripped = raw.lstrip()
        # A comment that OPENS AND CLOSES on its own line hides nothing below it under any parse, and this
        # repo's own pull-request template ships one above both lines (`## Summary`'s instruction), so breaking
        # on it refused a body built from the template -- with advice the author could not act on, since the
        # obstruction sat above the line it told them to move. `<details>` and fences break unconditionally: a
        # one-line `<details>` can comment out its own closer and leave the element open, which is measured.
        if stripped.startswith("<!--") and _COMMENT_CLOSE.search(stripped):
            out.append(raw)
            continue
        if _FENCE_OPEN.match(raw) or stripped.startswith("<!--") or stripped.startswith("<details"):
            break
        out.append(raw)
    return "\n".join(out)


def _hidden_hint(body: str, pattern: re.Pattern[str]) -> str:
    """A clause for the refusal when the line IS in the body and is hidden from the rendered page. Without it the
    gate reports the line as missing, and an author looking straight at it has no way to tell what happened."""
    if pattern.search(body) and not pattern.search(_as_a_reader_sees_it(body)):
        return (
            " — the line is in the body but hidden from the rendered page: an HTML comment (terminated or not), a "
            "fenced block, a `<details>` block, or a quoted line"
        )
    return ""


def _prefix_hint(body: str, pattern: re.Pattern[str]) -> str:
    """A clause for the refusal when the line is visible but sits below a fence or a multi-line comment. Without
    it the gate says the line is missing while the author is looking straight at it."""
    visible = _as_a_reader_sees_it(body)
    if pattern.search(visible) and not pattern.search(_as_a_reader_sees_it(_before_anything_that_can_hide(body))):
        return (
            " — the line is below a fenced block, a `<details>` block or a multi-line comment; it counts in the "
            "body's plain prefix, above any of those"
        )
    return ""


def _substitution_hint(body: str) -> str:
    """A clause naming which of the two remaining refusals this is: the line sits below something that could have
    hidden it, or the line is where it should be and its reason is not one."""
    visible = _as_a_reader_sees_it(body)
    if not SUBSTITUTE.search(visible):
        return ""
    if not SUBSTITUTE.search(_as_a_reader_sees_it(_before_anything_that_can_hide(body))):
        return (
            " — the line sits below a comment, a `<details>` block or a fenced block; it counts only in the body's "
            "plain prefix, which is where `open-pr` puts it, directly under the read line"
        )
    return " — the body carries the line, and its reason is the placeholder, a filler token, or too little to be a reason"


def _substitution_reason(body: str) -> str | None:
    """The stated reason for substituting Opus for the Fable floor, or None when the body states none a reader
    would accept. Every occurrence is considered, not the first: a leftover placeholder line above a filled one is
    the natural accident once the line is instructed as a template, and it must not refuse the filled one."""
    for m in SUBSTITUTE.finditer(_as_a_reader_sees_it(_before_anything_that_can_hide(body))):
        if _is_a_stated_reason(m.group(1)):
            return _normalised(m.group(1))
    return None


_DONE = ("SUCCESS", "NEUTRAL", "SKIPPED")
_BAD = ("FAILURE", "ERROR", "CANCELLED", "TIMED_OUT", "STARTUP_FAILURE")


def _state(check: dict) -> str:
    return (check.get("conclusion") or check.get("state") or "").upper()


def _fable_paths_touched(files: list[str]) -> list[str]:
    return sorted(p for p in files if any(p == g or (g.endswith("/") and p.startswith(g)) for g in FABLE_PATHS))


def read_line_fails(pr: dict, head_commit: dict | None, files: list[str] | None, kept: bool | str | None = None) -> list[str]:
    """The read is at the floor and names the head, unless one of the arms below exempts the PR; `kept` is
    `head_is_the_read`'s answer for the read's tip against the head, None when it was not asked."""
    if files and all(f in DEPLOY_RECORDS for f in files):
        return []
    if (pr.get("headRefName") or "").startswith("dependabot/"):
        commits = pr.get("commits")
        if commits is None:
            return ["the PR's commit list was not fetched, so the dependabot exemption cannot be scoped to a PR with no fix commit"]

        def _bot_only(commit: dict) -> bool:
            """Per commit, not over a flattened list: a commit contributing no author entries vanishes from
            the flattened one and the exemption survives a commit nothing is known about."""
            authors = [a.get("login") for a in (commit.get("authors") or [])]
            return bool(authors) and all(a == DEPENDABOT for a in authors)

        if commits and all(_bot_only(c) for c in commits):
            return []  # .claude/skills/dependabot: a PR with no fix commit needs no read, and its squash bypasses this gate
    head_ref = pr.get("headRefName") or ""
    if head_ref == "ops-journal" or head_ref.startswith("records/"):
        if files is None:
            return ["the PR's file list was not fetched, so the records exemption cannot be scoped to the record files"]
        if files and all(f.startswith(RECORDS) and not f.endswith("/README.md") for f in files):
            return []  # a records directory's README is the record's contract, not a record
    body = pr.get("body") or ""
    head = pr.get("headRefOid") or ""
    # The read line is judged in the same plain prefix as the substitution. It costs nothing on a PR that uses
    # the substitution -- the read line sits above a marker that must be in the prefix anyway -- and it closes
    # the shape where a `<details>` commenting out its own closer leaves a read claimed on a page that renders it
    # collapsed. A body opening a fence or a multi-line comment ABOVE its read line is refused, and told which.
    m = READ_LINE.search(_as_a_reader_sees_it(_before_anything_that_can_hide(body)))
    if not m or m.group(1).strip().startswith("<"):
        return [
            "no 'Read before push by: <model> at <sha>' line in the body: the whole-branch read is unrecorded"
            + (_hidden_hint(body, READ_LINE) or _prefix_hint(body, READ_LINE))
        ]
    model, sha = m.group(1).strip(), m.group(2)
    family = FLOOR.match(model)
    if not family:
        return [
            f"the read named in the body was by {model!r}; the floor is Claude Opus, and Claude Fable where the PR touches {', '.join(FABLE_PATHS)}"
        ]
    # One reader. The template's placeholder names both floors; strip its markers and `Claude Opus or Claude
    # Fable` still matches the prefix, so a body that was never filled in would pass naming nobody.
    if len(FLOOR.findall(model)) > 1 or re.search(r"\bor\b", model):
        return [f"the read line names more than one reader ({model!r}): it records who read the branch, one model"]
    if family.group(1).lower() == "opus":
        if files is None:
            return ["the PR's file list was not fetched, so the paths that need a Fable read cannot be checked"]
        touched = _fable_paths_touched(files)
        if touched and _substitution_reason(body) is None:
            more = f" and {len(touched) - 1} more" if len(touched) > 1 else ""
            return [
                f"the read named in the body was by {model!r}, and the PR touches {touched[0]}{more}: the floor there is "
                f"Claude Fable, or a body line 'Fable floor substituted by Opus: <reason>' saying why it is not available"
                + (_hidden_hint(body, SUBSTITUTE) or _substitution_hint(body))
            ]
    if head.startswith(sha):
        return []
    if head_commit is not None:
        parents = [p.get("sha") or "" for p in head_commit.get("parents") or []]
        files = [f.get("filename") for f in head_commit.get("files") or []]
        if len(parents) == 1 and parents[0].startswith(sha) and files == [INDEX]:
            return []
    if kept is True:
        return []  # the read's own commits and nothing more: no delta to read
    why = f": {kept}" if isinstance(kept, str) else ""
    return [
        f"the read named in the body covers {sha[:8]}, not the head {head[:8]}{why}; read the delta or re-read, then update the line"
    ]


def index_row_fails(pr: dict) -> list[str]:
    """A key in the BRANCH NAME obliges a row, and this is the last moment anything can say so.
    Reads the index from the checkout, so the gate is run from the branch that carries the row."""
    branch = pr.get("headRefName") or ""
    if not BRANCH_KEY.search(branch):
        return []
    path = pathlib.Path(__file__).resolve().parents[2] / INDEX
    try:
        text = path.read_text()
    except OSError as exc:
        return [f"{INDEX} unreadable ({exc.strerror or exc}) -- the row a keyed branch owes cannot be checked"]
    if re.search(rf"^\| #{pr['number']} ", text, re.M):
        return []
    return [
        f"branch `{branch}` carries a key and {INDEX} has no `| #{pr['number']} ` row -- the completeness "
        "test reads the branch name and turns develop red after this merge; write the row (open-pr Step 4, "
        "every cell may be an em dash) and re-run the gate from the branch"
    ]


def evaluate(
    pr: dict,
    head_commit: dict | None = None,
    files: list[str] | None = None,
    branch_growth: list[str] | None = None,
    kept: bool | str | None = None,
    behind: bool | None = None,
    changed: list[str] | None = None,
) -> list[str]:
    """branch_growth is guidance-guard.py --range's refusals over the branch, [] when it refused nothing; None means it was not run.
    behind and changed are is_behind's and changed_paths' answers, None where git did not answer."""
    fails: list[str] = []
    base = pr.get("baseRefName")
    state = pr.get("state")
    mergeable = pr.get("mergeable")
    rollup = pr.get("statusCheckRollup") or []
    body = pr.get("body") or ""
    if base != "develop":
        fails.append(f"base branch is {base!r}, not develop (feature PRs never merge to main)")
    if state != "OPEN":
        fails.append(f"state is {state!r}, expected OPEN")
    if pr.get("isDraft"):
        fails.append("PR is a draft")
    if mergeable == "CONFLICTING":
        fails.append("mergeable=CONFLICTING (conflicts) — update the branch and resolve first")
    elif mergeable != "MERGEABLE":
        fails.append(f"mergeable={mergeable!r} — GitHub is still computing; re-run in a moment, never merge on UNKNOWN")
    if pr.get("mergeStateStatus") == "BLOCKED":
        fails.append("mergeStateStatus=BLOCKED (branch protection: a required review or required check is unsatisfied)")
    if pr.get("reviewDecision") == "CHANGES_REQUESTED":
        fails.append("reviewDecision=CHANGES_REQUESTED (a reviewer requested changes)")
    bad = [c for c in rollup if _state(c) in _BAD]
    if bad:
        fails.append(f"{len(bad)} CI check(s) failing")
    pending = [c for c in rollup if _state(c) not in _DONE + _BAD]
    if pending:
        fails.append(f"{len(pending)} CI check(s) still running — wait; nothing else blocks a merge on pending")
    if not rollup:
        fails.append("no CI checks reported yet — wait for test-suite.yml to register")
    if _UNCHECKED_BOX.search(_as_a_reader_sees_it(body, keep_collapsed=True)):
        fails.append(
            "PR description has unchecked checklist item(s): a `- [ ]`, `* [ ]` or `1. [ ]` box, inside `<details>` or a quote too"
        )
    fails.extend(read_line_fails(pr, head_commit, files, kept))
    fails.extend(index_row_fails(pr))
    if branch_growth is None:
        fails.append(
            "the branch's ambient growth was not checked commit by commit: `guidance-guard.py --range <base>..<head>` did not run"
        )
    fails.extend(branch_growth or [])
    if behind is None:
        fails.append(f"whether the head lacks origin/{base}'s tip was not read: git merge-base --is-ancestor did not answer")
    elif behind and changed is None:
        fails.append(
            f"the head lacks origin/{base}'s tip and git did not list the paths its diff changes, so whether it touches a path "
            "whose push builds the engine image cannot be checked"
        )
    elif behind:
        touched = [p for p in changed if any(fnmatch.fnmatchcase(p, g) for g in IMAGE_PATHS)]
        if touched:
            fails.append(
                f"the head lacks origin/{base}'s tip and the diff touches {touched[0]}, a path whose push builds the engine "
                "image — merge develop into the branch so the suite runs on the tree that merges (the merge is admitted past "
                "the read line)"
            )
    return fails


def _git(cwd: pathlib.Path | None, *args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True, timeout=120, cwd=cwd).stdout.strip()


_DIFF_HEADER = re.compile(r"^(\+\+\+ (b/|/dev/null)|--- (a/|/dev/null))")


def _patch_lines(cwd: pathlib.Path | None, base: str, tip: str, path: str) -> list[str]:
    """What a range adds to and removes from one file, order set aside: the lines a hand resolution of that
    file carries into the head, wherever the moved base put them."""
    diff = _git(cwd, "diff", "--src-prefix=a/", "--dst-prefix=b/", base, tip, "--", path)
    return sorted(line for line in diff.splitlines() if line[:1] in "+-" and not _DIFF_HEADER.match(line))


# The refine skill requires a pre-review of its closing commit's message before the undraft, so it is the one empty commit
# above the read whose message has a read owed.
REFINE_CLOSED = re.compile(r"^Refine-Round-Closed:", re.M)


def _extra_kind(cwd: pathlib.Path | None, sha: str) -> str | None:
    """A commit above the read that cannot move what it graded: `open-pr`'s Step 4 change-index row, or a refine round's closing commit."""
    if len(_git(cwd, "rev-list", "--parents", "-n", "1", sha).split()) != 2:
        return None
    touched = _git(cwd, "diff-tree", "--no-commit-id", "--name-only", "-r", sha).split()
    if touched == [INDEX]:
        return "row"
    if touched == [] and REFINE_CLOSED.search(_git(cwd, "log", "-1", "--format=%B", sha)):
        return "empty"
    return None


def head_is_the_read(read: str, head: str, base: str, cwd: pathlib.Path | None = None) -> bool | str:
    """True when `head` carries the read's own commits and nothing more, by the checks below — at most one commit of
    each kind `_extra_kind` names set aside — on the base they were read on, or on one that moved under them; otherwise
    a string naming the check that failed, or what the arm could not compare."""
    try:
        try:
            read = _git(cwd, "rev-parse", "--verify", "--quiet", f"{read}^{{commit}}")
        except subprocess.CalledProcessError:
            _git(cwd, "fetch", "-q", "origin", read)
            read = _git(cwd, "rev-parse", "--verify", "--quiet", f"{read}^{{commit}}")
        old_base = _git(cwd, "merge-base", base, read)
        new_base = _git(cwd, "merge-base", base, head)
        # A merge of the base carries no patch of its own; the tree check reads it.
        read_msgs = [
            m.strip() for m in _git(cwd, "log", "--no-merges", "--format=%B%x00", f"{old_base}..{read}").split("\x00") if m.strip()
        ]
        cells = _git(cwd, "log", "--no-merges", "--format=%H%x00%B%x00", f"{new_base}..{head}").split("\x00")
        head_msgs = [(cells[i].strip(), cells[i + 1].strip()) for i in range(0, len(cells) - 1, 2)]
        extra = [sha for sha, msg in head_msgs if msg not in read_msgs]
        kinds = [_extra_kind(cwd, sha) for sha in extra] if len(extra) <= 2 else [None]
        admitted = set(extra) if None not in kinds and len(set(kinds)) == len(kinds) else set()
        # The empty commit moves no tree, so only the row needs the tree checks below to look past it.
        row = next((sha for sha, kind in zip(extra, kinds) if kind == "row"), None) if admitted else None
        if [msg for sha, msg in head_msgs if sha not in admitted] != read_msgs:
            return (
                "the messages from the base to the head are not the read's, a commit reworded, added or dropped: a reword "
                "takes `pre-review` over the amended commits and `re-review` over `<read>..<head>`"
            )
        if old_base == new_base:
            # The row's own file is the one difference allowed: the tree under the row must be the read's, and the head's the row's.
            for a, b in ((read, f"{row}~1"), (row, head)) if row else ((read, head),):
                same = subprocess.run(["git", "diff", "--quiet", a, b], capture_output=True, text=True, timeout=120, cwd=cwd)
                if same.returncode == 1:
                    return "the head's tree is not the read's"
                if same.returncode != 0:
                    return f"`git diff` exited {same.returncode}: {same.stderr.strip() or 'no stderr'}"
            return True  # re-dated, re-signed or re-created on the same base: the tree and the messages the read graded
        merged = subprocess.run(
            ["git", "merge-tree", "--write-tree", f"--merge-base={old_base}", read, new_base],
            capture_output=True,
            text=True,
            timeout=120,
            cwd=cwd,
        )
        if merged.returncode not in (0, 1) or not merged.stdout.strip():
            return "`git merge-tree` could not merge the read onto the moved base"
        tree = merged.stdout.splitlines()[0].strip()  # exit 1 is a conflict: the tree still prints first, its markers inside
        for path in _git(cwd, "diff", "--name-only", tree, head).splitlines():
            if path not in RENDERED:
                return f"the head is not the read's patches on the moved base: {path} differs"
            lines = _patch_lines(cwd, new_base, head, path)
            if row and path == INDEX:
                for line in _patch_lines(cwd, f"{row}~1", row, path):
                    if line in lines:
                        lines.remove(line)
            if _patch_lines(cwd, old_base, read, path) != lines:
                return f"{path} carries a line the read's own patch did not, or lost one"
    except subprocess.TimeoutExpired as exc:
        return f"`git {exc.cmd[1]}` timed out"
    except subprocess.CalledProcessError as exc:
        return f"`git {exc.cmd[1]}` exited {exc.returncode}: {(exc.stderr or '').strip() or 'no stderr'}"
    return True


def _gh(*args: str) -> str:
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True, timeout=60).stdout


def branch_growth(base_ref: str, head_ref: str, head: str) -> list[str]:
    """Fetch both branches, then judge every commit past the merge base through the guard's range mode; each refusal of a commit names it, and a branch that cannot be fetched, based or judged is one refusal, never a crash."""
    try:
        subprocess.run(
            ["git", "fetch", "-q", "origin", base_ref, head_ref], check=True, capture_output=True, text=True, timeout=120
        )
        merge_base = subprocess.run(
            ["git", "merge-base", f"origin/{base_ref}", head], check=True, capture_output=True, text=True
        ).stdout.strip()
        done = subprocess.run(
            [sys.executable, str(GUARD), "--range", f"{merge_base}..{head}"], capture_output=True, text=True, timeout=300
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        detail = ((getattr(exc, "stderr", None) or getattr(exc, "stdout", None) or "") or "").strip()
        if not detail and list(exc.cmd[:2]) == ["git", "merge-base"]:
            detail = f"no merge base between origin/{base_ref} and {head[:8]}"  # git says nothing and exits 1
        return [f"the branch could not be checked commit by commit: {detail or str(exc)}"]
    if done.returncode == 0:
        return []
    refusals = [line[4:] for line in done.stdout.splitlines() if line.startswith("  - ")]
    if refusals:
        return [f"a commit fails the guidance guard's range walk — {r}" for r in refusals]
    return [f"the branch could not be checked commit by commit: {(done.stdout + done.stderr).strip()}"]


def is_behind(base_ref: str, head: str) -> bool | None:
    """Whether the head lacks origin/<base>'s tip, read from the clone: under the non-strict required check GitHub's
    mergeStateStatus reports a behind pull request CLEAN."""
    try:
        done = subprocess.run(
            ["git", "merge-base", "--is-ancestor", f"origin/{base_ref}", head], capture_output=True, text=True, timeout=120
        )
    except subprocess.TimeoutExpired:
        return None
    return {0: False, 1: True}.get(done.returncode)


def changed_paths(base_ref: str, head: str, cwd: pathlib.Path | None = None) -> list[str] | None:
    """The paths the head changes since its merge base with origin/<base>, a rename's old path beside its new; None
    when git did not list them. Never GitHub's file list, whose `filename` is a rename's new path alone."""
    try:
        out = _git(cwd, "diff", "-z", "--name-only", "--no-renames", f"origin/{base_ref}...{head}")
    except subprocess.CalledProcessError, subprocess.TimeoutExpired, UnicodeDecodeError:
        return None
    return [p for p in out.split("\0") if p]


def main(argv: list[str]) -> int:
    if argv[1:] == ["--fable-paths"]:
        print("\n".join(FABLE_PATHS))  # the one copy of the list; CLAUDE.md names this command instead of repeating it
        return 0
    number = argv[1:2]
    pr = json.loads(_gh("pr", "view", *number, "--json", FIELDS))
    head_commit = files = None
    m = READ_LINE.search(_as_a_reader_sees_it(pr.get("body") or ""))
    head = pr.get("headRefOid") or ""
    # Fetched for every PR: the deploy-records exemption is decided by the file list alone, on any branch name.
    try:
        out = _gh("api", "--paginate", f"repos/{REPO}/pulls/{pr['number']}/files", "--jq", PR_FILES_JQ)
        files = [line for line in out.splitlines() if line.strip()]
    except subprocess.CalledProcessError, subprocess.TimeoutExpired:
        pass  # a failed or hung fetch leaves the list unfetched, which the arms that read it refuse
    growth = branch_growth(pr["baseRefName"], pr["headRefName"], head)
    behind = is_behind(pr["baseRefName"], head)
    changed = changed_paths(pr["baseRefName"], head)
    if files is not None and changed is not None:
        files += [p for p in changed if p not in files]  # an empty or short answer from GitHub hides nothing the clone names
    elif files == []:
        files = None
    kept = None
    if m and head and not head.startswith(m.group(2)):
        try:
            head_commit = json.loads(_gh("api", f"repos/{REPO}/commits/{head}"))
        except subprocess.CalledProcessError, subprocess.TimeoutExpired:
            pass  # an unread head commit admits nothing as the row commit; the clone's answer decides
        try:
            read = json.loads(_gh("api", f"repos/{REPO}/commits/{m.group(2)}")).get("sha") or m.group(2)
        except subprocess.CalledProcessError, subprocess.TimeoutExpired:
            read = m.group(2)  # a tip GitHub never saw, or a fetch that failed or timed out: the clone is asked by the prefix
        kept = head_is_the_read(read, head, f"origin/{pr['baseRefName']}")
    fails = evaluate(pr, head_commit, files, growth, kept, behind=behind, changed=changed)
    if fails:
        print("GATE FAILED:")
        for fail in fails:
            print("  - " + fail)
        return 1
    print("GATE PASSED — ready to merge")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
