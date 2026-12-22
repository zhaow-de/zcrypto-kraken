#!/usr/bin/env python3
"""The arguments a pre-review, review or re-review is launched with, the reads a range owes, and a dispatch brief's standing lines.

`args` prints the JSON object the workflow takes: each rev resolved by git to its full sha, `ledger` read by
`review-ledger.py read` against that same tip, `standing` the standing-lines file's text with its length, and some of
the workflow's refusals made before the launch, with one of the merge gate's: an Opus `review` or `re-review` of a
branch that touches a Fable path, unless `--substituted` gives the reason the pull request body will carry.
`reads` prints the reads a range owes before its push, by the files it changes: `none`, `pre-review` or `pre-review review`.
`brief` appends the standing-lines file to a brief, below the implementer contract under `--contract`, each unless the
brief already carries it, and prints the brief's path.
rc: 0 printed, 2 refused with the rule named on stderr.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import re
import subprocess
import sys

_HERE = pathlib.Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("review_ledger", _HERE / "review-ledger.py")
review_ledger = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(review_ledger)
_gate_spec = importlib.util.spec_from_file_location("merge_gate", _HERE / "merge-gate.py")
merge_gate = importlib.util.module_from_spec(_gate_spec)
_gate_spec.loader.exec_module(merge_gate)

_REFERENCES = _HERE.parents[1] / ".claude/skills/zcrypto-plan-review/references"
STANDING_LINES = _REFERENCES / "standing-lines.md"
CONTRACT = _REFERENCES / "implementer-contract.md"
DRIVE_CAP = 400
LABEL = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
SEVERITIES = ("Critical", "Important")
TRUNK = "develop"
SUBSTITUTION = "Fable floor substituted by Opus: "
MODELS = {"pre-review": ("opus",), "review": ("opus", "fable"), "re-review": ("opus", "fable")}
TAKES = {
    "pre-review": {"rulings", "ranges", "worktree"},
    "review": {"drive", "lenses"},
    "re-review": {"prior", "reported", "drive", "left"},
}


class Refused(Exception):
    pass


def resolve(repo: pathlib.Path, rev: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--verify", "--quiet", "--end-of-options", f"{rev}^{{commit}}"],
        capture_output=True,
        text=True,
    )
    if done.returncode:
        raise Refused(f"{rev!r} names no commit in {repo}: a rev is resolved by git, never extended or typed by hand")
    return done.stdout.strip()


def js_length(text: str) -> int:
    """`drive.length` as the workflow measures it: UTF-16 code units, so a character outside the BMP counts two."""
    return len(text.encode("utf-16-le")) // 2


def objects(flag: str, path: pathlib.Path, item: str) -> list[dict]:
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise Refused(f"--{flag} {path} is not readable JSON ({exc})") from exc
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise Refused(f"--{flag} {path} is not a JSON array of {item} objects")
    if flag == "lenses" and not rows:
        raise Refused(f"--lenses {path} is an empty array, which the workflow reads as its two default lenses")
    return rows


def priors(path: pathlib.Path) -> list[dict]:
    rows = objects("prior", path, "finding")
    for row in rows:
        if row.get("severity") not in SEVERITIES:
            raise Refused(
                f"prior #{row.get('id')} is {row.get('severity')}: a prior is Critical or Important — a Minor goes in "
                "--reported as context, fixed or left with its reason"
            )
    return rows


def slices(specs: list[str], base: str, tip: str, repo: pathlib.Path) -> list[dict]:
    out = []
    for spec in specs:
        label, sep, span = spec.partition("=")
        ends = span.split("..")
        if not sep or len(ends) != 2 or not all(ends) or "..." in span:
            raise Refused(f"--ranges {spec!r} is not <label>=<base>..<tip>")
        if not LABEL.match(label):
            raise Refused(f"--ranges label {label!r} is not 1 to 32 of lowercase, digits and dashes, opening with no dash")
        out.append({"label": label, "range": f"{resolve(repo, ends[0])}..{resolve(repo, ends[1])}"})
    labels = [s["label"] for s in out]
    if len(set(labels)) != len(labels):
        raise Refused(f"--ranges labels are not unique: {', '.join(labels)}")
    chain = "the slices chain from --base to --tip, each opening where the one before it closes, none empty"
    opening = base
    for s in out:
        start, end = s["range"].split("..")
        if start != opening:
            raise Refused(f"{chain}: {s['label']} opens at {start}, not at {opening}")
        if start == end:
            raise Refused(f"{chain}: {s['label']} is empty")
        opening = end
    if opening != tip:
        raise Refused(f"{chain}: the last slice closes at {opening}, not at --tip {tip}")
    return out


def block(path: pathlib.Path, what: str) -> str:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise Refused(f"the {what} file {path} is not readable ({exc.strerror})") from exc
    if not text.strip():
        raise Refused(f"the {what} file {path} is empty")
    return text.strip()


def standing() -> dict:
    """`units` is `text.length` as the workflow measures it, so a text that lost a line on its way is refused there."""
    text = block(STANDING_LINES, "standing-lines")
    return {"text": text, "units": js_length(text)}


def git(repo: pathlib.Path, could_not: str, *argv: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), *argv], capture_output=True, text=True)
    if done.returncode:
        raise Refused(f"git could not {could_not}: {done.stderr.strip() or f'exit {done.returncode}, nothing said'}")
    return done.stdout


def fable_floor(repo: pathlib.Path, tip: str, kind: str, reason: str | None) -> None:
    """Refuses an Opus read of a branch the merge gate holds to the Fable floor, unless `reason` is one the gate takes.

    The branch is read whole, from its fork: a re-review's fix range can miss the path that made the branch a Fable
    one. The fork is the later of its merge bases with `develop` and `origin/develop`, which git's merge base of the
    tip against the two is: a `develop` behind the commit the branch was cut from adds none of its own files to it."""
    remote = f"refs/remotes/origin/{TRUNK}"
    known = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--verify", "--quiet", f"{remote}^{{commit}}"], capture_output=True
    )
    trunks = (TRUNK, remote) if known.returncode == 0 else (TRUNK,)
    fork = git(repo, f"compute the merge base of {TRUNK} and {tip}", "merge-base", tip, *trunks).strip()
    files = git(repo, f"list the files {fork}..{tip} changes", "diff", "--name-only", "--no-renames", fork, tip)
    touched = merge_gate._fable_paths_touched(files.split("\n")[:-1])
    line = f"the pull request body's '{SUBSTITUTION}<reason>' line"
    if not touched:
        if reason is not None:
            raise Refused(
                f"--substituted is given and the branch touches no Fable path between {TRUNK} and {tip}: an Opus "
                f"{kind} owes no reason there"
            )
        return
    if reason is None:
        more = f" and {len(touched) - 1} more" if len(touched) > 1 else ""
        raise Refused(
            f"{kind} on opus, and the branch touches {touched[0]}{more}: the floor there is Claude Fable — pass "
            f'--model fable, or --substituted "<reason>", the reason {line} then carries'
        )
    if merge_gate._substitution_reason(SUBSTITUTION + reason) is None:
        raise Refused(
            f"--substituted {reason!r} is the placeholder, a filler token, or too little to be a reason: the merge "
            f"gate refuses it in {line}"
        )


def build(a: argparse.Namespace) -> dict:
    given = ("prior", "reported", "drive", "rulings", "ranges", "left", "worktree", "lenses")
    stray = [n for n in given if getattr(a, n) is not None and n not in TAKES[a.kind]]
    if stray:
        raise Refused(f"{a.kind} takes no {', '.join('--' + n for n in stray)}: the workflow would drop it unread")
    if a.model not in MODELS[a.kind]:
        raise Refused(f"{a.kind} runs on {' or '.join(MODELS[a.kind])}, never {a.model}")
    if a.substituted is not None and (a.kind == "pre-review" or a.model != "opus"):
        raise Refused(
            "--substituted is the reason an Opus review or re-review stands in for the Fable one its branch owes: "
            f"{a.kind} on {a.model} owes none"
        )
    if a.kind == "re-review" and a.prior is None:
        raise Refused("re-review takes --prior: the JSON array of the open Critical and Important findings it walks")
    if a.drive is not None and js_length(a.drive) > DRIVE_CAP:
        raise Refused(
            f"--drive is {js_length(a.drive)} characters, at most {DRIVE_CAP}: one sentence naming what the standing "
            "brief does not cover"
        )
    repo = a.repo.resolve()
    base, tip = resolve(repo, a.base), resolve(repo, a.tip)
    if a.kind != "pre-review" and a.model == "opus":
        fable_floor(repo, tip, a.kind, a.substituted)
    out: dict = {"repo": str(repo), "range": f"{base}..{tip}", "tip": tip}
    if a.prior is not None:
        out["prior"] = priors(a.prior)
    report_dir = a.report_dir.resolve()
    out["reportDir"] = str(report_dir)
    if a.worktree is not None:
        out["worktree"] = str(a.worktree.resolve())
    if a.kind != "pre-review":
        try:
            out["ledger"] = review_ledger.read(report_dir, tip, repo)
        except (review_ledger.LedgerError, OSError) as exc:
            raise Refused(str(exc)) from exc
    if a.lenses is not None:
        out["lenses"] = objects("lenses", a.lenses, "lens")
    for name in ("left", "reported", "drive", "rulings"):
        if getattr(a, name) is not None:
            out[name] = getattr(a, name)
    if a.ranges is not None:
        out["ranges"] = slices(a.ranges, base, tip, repo)
    out["model"] = a.model
    out["standing"] = standing()
    return out


def reads_owed(repo: pathlib.Path, base: str, tip: str, branch: str) -> str:
    span = f"{resolve(repo, base)}...{resolve(repo, tip)}"
    files = git(repo, f"list the files {base}...{tip} changes", "diff", "--name-only", "--no-renames", span).split("\n")[:-1]
    if not files:
        raise Refused(f"{base}...{tip} changes no file: nothing to read")
    # A body with no read line passes the gate's read-line arm only where the gate exempts the PR from it.
    if not merge_gate.read_line_fails({"headRefName": branch, "body": ""}, None, files):
        return "none"
    # A record under docs/ that is not Markdown may be a program's input, so it owes the review as code does.
    return "pre-review" if all(f.startswith("docs/") and f.endswith(".md") for f in files) else "pre-review review"


def append_blocks(brief: pathlib.Path, blocks: list[str]) -> pathlib.Path:
    try:
        text = brief.read_text(encoding="utf-8")
    except OSError as exc:
        raise Refused(f"the brief {brief} is not readable ({exc.strerror})") from exc
    owed = [b for b in blocks if b not in text]
    if owed:
        with brief.open("a", encoding="utf-8") as fh:
            fh.write(("" if not text or text.endswith("\n") else "\n") + "\n\n".join(owed) + "\n")
    return brief.resolve()


def run(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    read = sub.add_parser("args")
    read.add_argument("kind", choices=tuple(MODELS))
    read.add_argument("--repo", type=pathlib.Path, required=True)
    read.add_argument("--base", required=True)
    read.add_argument("--tip", required=True)
    read.add_argument("--report-dir", type=pathlib.Path, required=True)
    read.add_argument("--prior", type=pathlib.Path, help="a JSON file holding the array of open Critical and Important findings")
    read.add_argument("--reported")
    read.add_argument("--left", help="each prior consciously left, by id (#<id>) with its reason")
    read.add_argument("--drive")
    read.add_argument(
        "--lenses", type=pathlib.Path, help="a JSON file holding the array of {name, brief} lenses read in place of the default two"
    )
    read.add_argument("--rulings")
    read.add_argument("--ranges", nargs="+", action="extend", metavar="LABEL=BASE..TIP")
    read.add_argument("--worktree", type=pathlib.Path, help="a detached worktree at the tip, already synced, the graders run in")
    read.add_argument("--model", choices=("opus", "fable"), default="opus")
    read.add_argument(
        "--substituted",
        metavar="REASON",
        help="why Opus reads a branch that touches a Fable path: the reason of the pull request body's substitution line",
    )
    owed = sub.add_parser("reads")
    owed.add_argument("--repo", type=pathlib.Path, required=True)
    owed.add_argument("--base", required=True)
    owed.add_argument("--tip", required=True)
    owed.add_argument("--branch", default="", help="the head branch's name, which the gate's records exemption reads")
    brief = sub.add_parser("brief")
    brief.add_argument("brief", type=pathlib.Path)
    brief.add_argument("--lines", type=pathlib.Path, default=STANDING_LINES)
    brief.add_argument(
        "--contract", action="store_true", help="an implementer's brief: the implementer contract goes above the lines"
    )
    args = parser.parse_args(argv)
    try:
        if args.command == "args":
            print(json.dumps(build(args), ensure_ascii=False))
        elif args.command == "reads":
            print(reads_owed(args.repo, args.base, args.tip, args.branch))
        else:
            blocks = [block(CONTRACT, "implementer-contract")] if args.contract else []
            print(append_blocks(args.brief, [*blocks, block(args.lines, "standing-lines")]))
    except Refused as exc:
        print(f"launch-read: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
