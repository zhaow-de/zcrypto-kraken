from __future__ import annotations

import datetime
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

from tests.skip_gates import develop_resolves

REPO = pathlib.Path(__file__).resolve().parents[1]


def _tracked(pathspec: str) -> list[str]:
    """The index's paths, so an untracked scratch page under a judged directory never turns the suite red."""
    return subprocess.run(["git", "-C", str(REPO), "ls-files", pathspec], capture_output=True, text=True, check=True).stdout.split()


SCRIPT = REPO / "infra" / "scripts" / "count-list.sh"
FEED = REPO / "tests" / "fixtures" / "kraken_scheduled_maintenances.json"
CORPUS = (
    REPO / "CLAUDE.md",
    REPO / ".claude" / "rules" / "fleet-deploys.md",
    REPO / "docs" / "reference" / "fleet.md",
    REPO / "docs" / "reference" / "fleet-pins.md",
    REPO / ".claude" / "skills" / "zcrypto-grooming" / "references" / "memo-protocol.md",
    *sorted(REPO / p for p in _tracked("infra/runbooks/*.md") if "/" not in p[len("infra/runbooks/") :]),
)  # the always-loaded guidance, and the contracts the guard reads for universals -- every top-level runbook page among them since 2026-09-12

_ENTRY = re.compile(r'^\s*emit "([^"]+)"', re.MULTILINE)
_CORPUS_ENTRY = re.compile(r"count: `infra/scripts/count-list\.sh ([a-z0-9-]+)`")
# Read outside the corpus: the refine round's two, and the number docs/specs/00170-large-files-design.md watches.
NOT_NAMED = {"claude-commits-since-the-round-closed", "ambient-bytes", "python-files-over-one-read"}
_VALUE = re.compile(r"\d+(?: passed)?")


def _corpus_entries() -> set[str]:
    return {*_CORPUS_ENTRY.findall(path.read_text()) for path in CORPUS}


def test_this_checkout_carries_what_the_counts_measure_from():
    """The STATE the guards need, asked of the checkout rather than read off a workflow file.

    Reading `.github/workflows/test-suite.yml` can only see that a step is written: `|| true`, an
    `echo` prefix, a commented-out command in a block `run:` or a later shallow re-checkout all
    leave such a case green while the state never arrives. This asks the one question instead — and
    a `pull_request` checkout is detached at the merge ref with `origin/develop` alone, so both
    halves are things CI has to be told to provide.
    """
    shallow = subprocess.run(
        ["git", "-C", str(REPO), "rev-parse", "--is-shallow-repository"], capture_output=True, text=True, check=True
    ).stdout.strip()
    assert shallow == "false", "a shallow clone: `git fetch --unshallow`, or `fetch-depth: 0` in CI"
    assert develop_resolves(), (
        "no local `develop`: `git branch --force develop origin/develop`, which is what CI runs "
        "after its checkout — `count-list.sh` refuses without it and the ten gates below skip"
    )


def test_the_probe_verdict_predicate_is_the_scripts_own_wording():
    """The reason is at the function."""
    fn = re.search(r"c_probe_verdicts_without_the_script\(\) \{.*?\n\}", SCRIPT.read_text(), re.S)
    assert fn, "the entry's function is gone or renamed"
    # The arm parsed as a line, not searched as a substring: `tests/test_config_selectors_are_parsed.py` refuses
    # `in` over a hand-edited infra file, and the anchored shape is the stronger claim anyway.
    left = re.search(
        r"^\s*comm -23 <\(git log (?P<opts>[^|]*?)--format='%h %s' \| grep -vE ' docs\\\(\(plans\|specs\)\\\)' \| cut -d' ' -f1 \| sort\)",
        fn.group(0),
        re.M,
    )
    assert left, "the left arm is no longer the first `comm -23 <(git log ...)` line, with a docs(plans|specs) commit out"
    assert re.fullmatch(
        r'develop HEAD --since="\$since" --grep=\'control proven\' --grep=KILLED --grep=SURVIVED ', left.group("opts")
    ), left.group("opts")
    assert re.search(r'^\s*landed="\$\(git log develop HEAD --reverse ', fn.group(0), re.M), (
        "the anchor reads a different ref from the arms"
    )
    assert re.search(r'^\s*since="\$landed"$', fn.group(0), re.M), "the window no longer starts at the clause's landing"
    assert re.search(
        r'^\s*\[\[ "\$PROBE_VERDICT_RULE_SINCE" > "\$since" \]\] && since="\$PROBE_VERDICT_RULE_SINCE"$', fn.group(0), re.M
    ), "the amnesty no longer moves the window forward only, or no longer reads the named constant"
    right = r'^\s*<\(git log develop HEAD --since="\$since" --grep=mutate-probe --format=%h \| sort\) \| wc -l$'
    assert re.search(right, fn.group(0), re.M), "the right arm no longer excuses exactly a commit naming the script"


def test_the_prose_only_entry_reads_the_ref_predicate_and_exclusions_its_clause_states():
    """The clause is CLAUDE.md's; this pins both arms to it, exclusions included."""
    fn = re.search(r"c_prose_only_commits_without_the_prover\(\) \{.*?\n\}", SCRIPT.read_text(), re.S)
    assert fn, "the entry's function is gone or renamed"
    left = (
        r"^\s*comm -23 <\(git log develop HEAD --since=\"\$PROSE_ONLY_RULE_SINCE\" --no-merges --format='%h %s' "
        r"-i --grep=prose-only \| grep -v ' claude\(' \| cut -d' ' -f1 \| sort\) \\$"
    )
    right = (
        r"^\s*<\(git log develop HEAD --since=\"\$PROSE_ONLY_RULE_SINCE\" --no-merges -i --grep=prove-inert "
        r"--grep=prose-only-commits-without-the-prover --format=%h \| sort\) \| wc -l$"
    )
    assert re.search(left, fn.group(0), re.M), "the left arm no longer reads as the clause states"
    assert re.search(right, fn.group(0), re.M), "the right arm no longer reads as the clause states"


def _set_clause(entry: str) -> str:
    """The `(set: …; count: …)` clause of the CLAUDE.md bullet naming `entry`, parsed out of its line."""
    tail = re.compile(r"count-list\.sh " + re.escape(entry) + r"`\)")
    line = next(l for l in (REPO / "CLAUDE.md").read_text().splitlines() if tail.search(l))
    m = re.search(r"\(set: (?P<set>.*?); count: `infra/scripts/count-list\.sh " + re.escape(entry) + r"`\)", line)
    assert m, f"the bullet naming {entry} has no `(set: …; count: …)` clause"
    return m.group("set")


def test_the_three_clauses_state_the_ref_window_and_exclusions_their_counters_read():
    """The counters' arms and windows have their own tests; the clauses are the side that drifted, so they are pinned too."""
    probe = _set_clause("probe-verdicts-without-the-script")
    prose = _set_clause("prose-only-commits-without-the-prover")
    merged = _set_clause("merged-prs-without-a-floor-read-30d")
    assert re.match(r"commits on `develop`, and on the branch being read, since ", probe), probe
    assert re.match(r"non-merge commits on `develop`, and on the branch being read, since ", prose), prose
    assert re.search(
        r"carries `KILLED`, `SURVIVED` or `control proven` without naming `mutate-probe`, a `docs\(plans\)` or `docs\(specs\)` commit out, its fences naming the script$",
        probe,
    ), probe
    assert re.search(r" — a `claude\(` commit, or one naming this entry, discusses the rule and is out$", prose), prose
    assert re.match(r"PRs merged into `develop` in the last 30 days and since `READ_LINE_RULE_SINCE`", merged), merged


def test_the_merged_pr_floor_is_the_later_of_thirty_days_and_the_read_line_instant():
    fn = re.search(r"c_merged_prs_without_a_floor_read\(\) \{.*?\n\}", SCRIPT.read_text(), re.S)
    assert fn, "the entry's function is gone or renamed"
    floor = (
        r"""^\s*floor="\$\(printf '%s' "\$prs" \| jq -r --arg since "\$READ_LINE_RULE_SINCE" """
        r"""'\[\(now - 2592000 \| todate\), \$since\] \| max'\)" \|\| return 2$"""
    )
    assert re.search(floor, fn.group(0), re.M), (
        "the window no longer starts at the later of the 30 days and the instant the clause names"
    )


def test_every_rule_window_is_a_full_instant_and_not_a_bare_date():
    """The reason is at the constants; this refuses a window inlined with `=` or a space through any of git's date
    flags -- the five in `git log --help` plus `--max-age`/`--min-age` from `git rev-list --help`."""
    constant = re.compile(
        r"^\s*(?:(?:readonly|export|local|declare|typeset)(?:\s+-[A-Za-z]+)*\s+)?([A-Z_]*RULE_SINCE)=(\"[^\"]*\"|'[^']*'|\S+)",
        re.M,
    )

    def _unquote(raw: str) -> str:
        return raw[1:-1] if len(raw) > 1 and raw[:1] in "\"'" and raw[-1:] == raw[:1] else raw

    def seen(text: str) -> list[tuple[str, str]]:
        return [(m.group(1), _unquote(m.group(2))) for m in constant.finditer(text)]

    for spelling, value in (
        ('X_RULE_SINCE="2026-09-13"', "2026-09-13"),
        ("  X_RULE_SINCE='2026-09-13'", "2026-09-13"),
        ("export X_RULE_SINCE=2026-09-13", "2026-09-13"),
        ('    readonly X_RULE_SINCE="2026-09-13"', "2026-09-13"),
        ('X_RULE_SINCE="1 week ago"', "1 week ago"),
        ("  local -r X_RULE_SINCE='3 days ago'", "3 days ago"),
        ("typeset -r X_RULE_SINCE=yesterday", "yesterday"),
        ('declare -rx X_RULE_SINCE="2026-09-13"', "2026-09-13"),
        ("readonly\tX_RULE_SINCE=2026-09-13", "2026-09-13"),
    ):
        assert seen(spelling) == [("X_RULE_SINCE", value)], f"the guard no longer sees {spelling!r} as it is written"
    code = "\n".join(line for line in SCRIPT.read_text().splitlines() if not line.lstrip().startswith("#"))
    since = seen(code)
    assert since, "no RULE_SINCE constant found -- the windows moved somewhere this test cannot see"
    # A spelling the pattern cannot parse drops its window out of `since` unchecked, and the assert above catches
    # only the case where EVERY constant vanished. The counts have to agree, so an unreadable spelling fails
    # instead of hiding.
    assert len(re.findall(r"[A-Z_]*RULE_SINCE=", code)) == len(since), (
        f"a RULE_SINCE assignment is spelled in a way this test cannot read: {since}"
    )
    for name, value in since:
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", value), f"{name}={value!r} is not an instant"
    window = re.compile(r"--(?:since|after|until|before|since-as-filter|max-age|min-age)[= ](?!['\"]?\$)[^ ]+")
    for spelling in (
        "--since=2026-09-13",
        "--after=2027-01-01",
        "--until='2026-09-13'",
        "--since=yesterday",
        '--before="1 day ago"',
        "--since 2026-09-13",
        "--since-as-filter=2026-09-13",
        "--max-age=1757000000",
    ):
        assert window.search(spelling), f"the guard no longer sees {spelling!r}"
    inlined = window.findall(code)
    assert inlined == [], f"a window is inlined instead of naming its RULE_SINCE: {inlined}"


def test_the_corpus_names_every_entry_but_those_read_outside_it():
    """A corpus count names an entry that exists, and an entry the corpus does not name is one of `NOT_NAMED` -- a universal whose count is not run here is the finding."""
    names = _ENTRY.findall(SCRIPT.read_text())
    assert len(names) == len(set(names)), f"two entries answer to one name: {sorted(names)}"
    corpus = _corpus_entries()
    inline = sum(p.read_text().count("count: ") for p in CORPUS) - sum(len(_CORPUS_ENTRY.findall(p.read_text())) for p in CORPUS)
    assert inline == 0, f"{inline} corpus count(s) carry a command inline instead of naming an entry"
    assert corpus <= set(names), f"the corpus names entries the script lacks: {sorted(corpus - set(names))}"
    assert set(names) - corpus == NOT_NAMED, f"entries the corpus does not name: {sorted(set(names) - corpus)}"


@pytest.mark.skipif(not develop_resolves(), reason="main() refuses a checkout with no develop ref before any entry runs")
def test_the_read_count_finds_its_line_anywhere_in_the_body_and_only_at_the_floor(tmp_path):
    """A Fable line on the body's third line is a read; a Haiku line at the top is not; the journal PR is left out
    while it carries journal files ALONE; no line counts. Every row carries the `headRefOid` and `files` the gate
    reads, because the counter now calls `read_line_fails` rather than restating it: a row missing either is a
    violation there, which is the right answer for a real fetch and a fixture bug in a snapshot."""
    stamp = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    head = "22ac48df1111111111111111111111111111abcd"
    line = "Read before push by: Claude Fable 5.1 at 22ac48df"
    journal = [{"path": "docs/reference/ops-journal/2026-09.md"}]
    prs = [
        {
            "headRefName": "feat/a",
            "mergedAt": stamp,
            "headRefOid": head,
            "files": [],
            "body": f"## Summary\n\n{line}\n\n- [x] done",
        },
        {
            "headRefName": "feat/b",
            "mergedAt": stamp,
            "headRefOid": head,
            "files": [],
            "body": "Read before push by: Claude Haiku 4.5 at 22ac48df\n",
        },
        {"headRefName": "ops-journal", "mergedAt": stamp, "headRefOid": head, "files": journal, "body": "## 2026-09\n"},
        # The journal exemption is scoped, not by branch name: one non-journal file and the read line is owed.
        {
            "headRefName": "ops-journal",
            "mergedAt": stamp,
            "headRefOid": head,
            "files": journal + [{"path": "cli/x.py"}],
            "body": "## 2026-09\n",
        },
        {"headRefName": "feat/c", "mergedAt": stamp, "headRefOid": head, "files": [], "body": "## Summary\n"},
        # Older than the window on purpose: it is BELOW the floor, so it is not counted, and its presence is what
        # tells the counter the fetch reached past the window rather than stopping inside it.
        {"headRefName": "feat/old", "mergedAt": "2026-01-01T00:00:00Z", "headRefOid": head, "files": [], "body": "## Summary\n"},
    ]
    snapshot = tmp_path / "prs.json"
    snapshot.write_text(json.dumps(prs))
    done = subprocess.run(
        ["bash", str(SCRIPT), "merged-prs-without-a-floor-read-30d"],
        cwd=REPO,
        capture_output=True,
        text=True,
        env={**os.environ, "COUNT_LIST_PRS_SNAPSHOT": str(snapshot)},
        timeout=120,
    )
    assert done.returncode == 0 and done.stdout == "merged-prs-without-a-floor-read-30d\t3\n", done.stdout + done.stderr


@pytest.mark.skipif(not develop_resolves(), reason="main() refuses a checkout with no develop ref before any entry runs")
def test_the_count_reads_the_line_the_way_the_gate_does(tmp_path):
    """One rule, one implementation. Three jq attempts to restate `merge-gate.py`'s arm each diverged in a
    different direction — case, line anchoring, an invented floor divergence — so the counter calls
    `read_line_fails` now and these rows pin the shapes those attempts got wrong: a lowercase MODEL is a read
    (only FLOOR is `re.I`), a lowercase PREFIX is not, a tail after the sha is not (the gate's line ends there),
    and an Opus read on a Fable path is not without the substitution line."""
    stamp = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    head = "abcdef1234567aaaaaaaaaaaaaaaaaaaaaaaaaaa"
    prs = [
        {
            "headRefName": "feat/lower",
            "mergedAt": stamp,
            "headRefOid": head,
            "files": [],
            "body": "Read before push by: claude opus at abcdef1234567\n",
        },
        {
            "headRefName": "feat/spaced",
            "mergedAt": stamp,
            "headRefOid": head,
            "files": [],
            "body": "Read before push by:  Claude Fable 5.1  at  abcdef1234567\n",
        },
        {
            "headRefName": "feat/prefix",
            "mergedAt": stamp,
            "headRefOid": head,
            "files": [],
            "body": "read before push by: Claude Opus at abcdef1234567\n",
        },
        {
            "headRefName": "feat/tail",
            "mergedAt": stamp,
            "headRefOid": head,
            "files": [],
            "body": "Read before push by: Claude Opus at abcdef1234567 (tip)\n",
        },
        {
            "headRefName": "feat/fable-path",
            "mergedAt": stamp,
            "headRefOid": head,
            "files": [{"path": "cli/engine/soak.py"}],
            "body": "Read before push by: Claude Opus at abcdef1234567\n",
        },
        {
            "headRefName": "feat/substituted",
            "mergedAt": stamp,
            "headRefOid": head,
            "files": [{"path": "cli/engine/soak.py"}],
            "body": "Read before push by: Claude Opus at abcdef1234567\n\nFable floor substituted by Opus: the account's Fable quota is exhausted.\n",
        },
        {"headRefName": "feat/old", "mergedAt": "2026-01-01T00:00:00Z", "headRefOid": head, "files": [], "body": "## Summary\n"},
    ]
    snapshot = tmp_path / "prs.json"
    snapshot.write_text(json.dumps(prs))
    done = subprocess.run(
        ["bash", str(SCRIPT), "merged-prs-without-a-floor-read-30d"],
        cwd=REPO,
        capture_output=True,
        text=True,
        env={**os.environ, "COUNT_LIST_PRS_SNAPSHOT": str(snapshot)},
        timeout=120,
    )
    assert done.returncode == 0 and done.stdout.strip().endswith("\t3"), done.stdout + done.stderr


@pytest.mark.skipif(not develop_resolves(), reason="main() refuses a checkout with no develop ref before any entry runs")
def test_the_row_commit_and_a_message_amend_are_the_heads_the_read_line_need_not_cover(tmp_path):
    """The gate admits past the tip a read line names the single-parent commit whose only file is the change
    index, which `open-pr` pushes after the read, and a head the clone judges the read's own commits, and refuses
    one the clone judges otherwise; the counter has to agree or it books every PR that used either arm and
    excuses a reworded one. `COUNT_LIST_HEADS_SNAPSHOT` stands in for the commit objects the row arm reads,
    `COUNT_LIST_KEPT_SNAPSHOT` for the clone's answers."""
    stamp = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    read, head, other = "abcdef1234567", "99887766554433221100ffeeddccbbaa99887766", "0011223344556677889900aabbccddeeff001122"
    body = f"Read before push by: Claude Opus at {read}\n"
    amended, reworded = "aa00bb11cc22dd33ee44ff5566778899aabbccdd", "bb11cc22dd33ee44ff5566778899aabbccddeeff"
    prs = [
        {"headRefName": "feat/index-row", "mergedAt": stamp, "headRefOid": head, "files": [], "body": body},
        {"headRefName": "feat/other-commit", "mergedAt": stamp, "headRefOid": other, "files": [], "body": body},
        {"headRefName": "feat/amended", "mergedAt": stamp, "headRefOid": amended, "files": [], "body": body},
        {"headRefName": "feat/reworded", "mergedAt": stamp, "headRefOid": reworded, "files": [], "body": body},
        {"headRefName": "feat/old", "mergedAt": "2026-01-01T00:00:00Z", "headRefOid": head, "files": [], "body": "## Summary\n"},
    ]
    heads = {
        # One parent, and the change index alone: the exception.
        head: {"parents": [{"sha": read + "0" * (40 - len(read))}], "files": [{"filename": "docs/reference/change-index.md"}]},
        # One parent, but a second file: not the exception, so the read line does not cover this head.
        other: {
            "parents": [{"sha": read + "0" * (40 - len(read))}],
            "files": [{"filename": "docs/reference/change-index.md"}, {"filename": "cli/x.py"}],
        },
        # Re-dated and reworded tips alike: another file in the diff against the parent, so the row arm passes
        # neither, and the clone's answer decides.
        amended: {"parents": [{"sha": read + "0" * (40 - len(read))}], "files": [{"filename": "cli/x.py"}]},
        reworded: {"parents": [{"sha": read + "0" * (40 - len(read))}], "files": [{"filename": "cli/x.py"}]},
    }
    answers = {amended: True, reworded: "the messages from the base to the head are not the read's, a commit reworded"}
    snapshot, head_snapshot, kept_snapshot = tmp_path / "prs.json", tmp_path / "heads.json", tmp_path / "kept.json"
    snapshot.write_text(json.dumps(prs))
    head_snapshot.write_text(json.dumps(heads))
    kept_snapshot.write_text(json.dumps(answers))
    done = subprocess.run(
        ["bash", str(SCRIPT), "merged-prs-without-a-floor-read-30d"],
        cwd=REPO,
        capture_output=True,
        text=True,
        env={
            **os.environ,
            "COUNT_LIST_PRS_SNAPSHOT": str(snapshot),
            "COUNT_LIST_HEADS_SNAPSHOT": str(head_snapshot),
            "COUNT_LIST_KEPT_SNAPSHOT": str(kept_snapshot),
        },
        timeout=120,
    )
    assert done.returncode == 0 and done.stdout.strip().endswith("\t2"), done.stdout + done.stderr


@pytest.mark.skipif(not develop_resolves(), reason="main() refuses a checkout with no develop ref before any entry runs")
def test_a_truncated_file_list_is_refetched_before_the_fable_arm_decides(tmp_path):
    """`gh pr list --json files` returns the first page only, so a PR whose Fable path falls outside it reads as
    touching none — the counter would book it compliant where the gate refuses it."""
    stamp = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    head = "abcdef1234567aaaaaaaaaaaaaaaaaaaaaaaaaaa"
    prs = [
        {
            "number": 4242,
            "headRefName": "feat/truncated",
            "mergedAt": stamp,
            "headRefOid": head,
            "files": [{"path": "docs/a.md"}, {"path": "docs/b.md"}],
            "body": "Read before push by: Claude Opus at abcdef1234567\n",
        },
        {
            "number": 4243,
            "headRefName": "feat/old",
            "mergedAt": "2026-01-01T00:00:00Z",
            "headRefOid": head,
            "files": [],
            "body": "## Summary\n",
        },
    ]
    snapshot, files_snapshot = tmp_path / "prs.json", tmp_path / "files.json"
    snapshot.write_text(json.dumps(prs))
    files_snapshot.write_text(json.dumps({"4242": ["docs/a.md", "docs/b.md", "cli/engine/soak.py"]}))
    done = subprocess.run(
        ["bash", str(SCRIPT), "merged-prs-without-a-floor-read-30d"],
        cwd=REPO,
        capture_output=True,
        text=True,
        env={
            **os.environ,
            "COUNT_LIST_PRS_SNAPSHOT": str(snapshot),
            "COUNT_LIST_FILES_SNAPSHOT": str(files_snapshot),
        },
        timeout=120,
    )
    assert done.returncode == 0 and done.stdout.strip().endswith("\t1"), done.stdout + done.stderr


_FAKE_GH = """#!/usr/bin/env bash
dir="$(dirname "$0")"
case "$1 $2" in
  "pr list") exec cat "$dir/prs.json" ;;
  "api --paginate") n="${3%/files}"; key="files-${n##*/}" ;;
  "pr view") key="commits-$3" ;;
  api\\ repos/*/commits/*) key="commit-${2##*/}" ;;
  *) echo "fake gh: $*" >&2; exit 64 ;;
esac
[ -e "$dir/hang-$key" ] && exec sleep 10
[ -f "$dir/$key.json" ] || { echo "HTTP 502: Bad Gateway" >&2; exit 1; }
[ "$4" = "--jq" ] && exec jq -r "$5" "$dir/$key.json"
exec cat "$dir/$key.json"
"""


def _live_count(
    tmp_path: pathlib.Path,
    rows: list[dict],
    entries: dict[int, list[dict]],
    hang: tuple[str, ...] = (),
    answers: dict[str, object] | None = None,
    **env: str,
) -> subprocess.CompletedProcess:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(parents=True)
    (bin_dir / "prs.json").write_text(json.dumps(rows))
    for number, listed in entries.items():
        (bin_dir / f"files-{number}.json").write_text(json.dumps(listed))
    for key, answer in (answers or {}).items():
        (bin_dir / f"{key}.json").write_text(json.dumps(answer))
    for key in hang:
        (bin_dir / f"hang-{key}").touch()
    (bin_dir / "gh").write_text(_FAKE_GH)
    fetched = f'[ "$1" = fetch ] && {{ echo "$*" >> "{bin_dir}/fetched"; [ -e "{bin_dir}/hang-git-fetch-$4" ] && exec sleep 10; exit 0; }}'
    (bin_dir / "git").write_text(f'#!/usr/bin/env bash\n{fetched}\nexec "{shutil.which("git")}" "$@"\n')
    for name in ("gh", "git"):
        (bin_dir / name).chmod(0o755)
    return subprocess.run(
        ["bash", str(SCRIPT), "merged-prs-without-a-floor-read-30d"],
        cwd=REPO,
        capture_output=True,
        text=True,
        env={**os.environ, **env, "PATH": f"{bin_dir}:{os.environ['PATH']}"},
        timeout=120,
    )


def _live_row(
    number: int, branch: str, files: list[str], body: str = "Read before push by: Claude Opus at abcdef1234567\n"
) -> dict:
    stamp = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    head = "abcdef1234567aaaaaaaaaaaaaaaaaaaaaaaaaaa"
    return {
        "number": number,
        "headRefName": branch,
        "mergedAt": stamp,
        "headRefOid": head,
        "files": [{"path": f} for f in files],
        "body": body,
    }


_OLD_ROW = {**_live_row(9, "feat/old", [], "## Summary\n"), "mergedAt": "2026-01-01T00:00:00Z"}


@pytest.mark.skipif(not develop_resolves(), reason="main() refuses a checkout with no develop ref before any entry runs")
def test_the_live_count_reads_a_renamed_file_s_old_path_through_the_gate_s_jq(tmp_path):
    rows = [_live_row(10, "feat/renamed", ["cli/costs/retired.py"]), _live_row(11, "feat/plain", ["docs/a.md"]), _OLD_ROW]
    entries = {
        10: [{"filename": "cli/costs/retired.py", "previous_filename": "cli/engine/retired.py", "status": "renamed"}],
        11: [{"filename": "docs/a.md", "status": "modified"}],
    }
    done = _live_count(tmp_path, rows, entries)
    assert done.returncode == 0 and done.stdout == "merged-prs-without-a-floor-read-30d\t1\n", done.stdout + done.stderr


@pytest.mark.skipif(not develop_resolves(), reason="main() refuses a checkout with no develop ref before any entry runs")
def test_an_empty_answer_from_the_files_endpoint_keeps_the_bulk_list(tmp_path):
    done = _live_count(tmp_path, [_live_row(12, "feat/engine", ["cli/engine/x.py"]), _OLD_ROW], {12: []})
    assert done.returncode == 0 and done.stdout == "merged-prs-without-a-floor-read-30d\t1\n", done.stdout + done.stderr


@pytest.mark.skipif(not develop_resolves(), reason="main() refuses a checkout with no develop ref before any entry runs")
def test_a_failed_files_fetch_is_an_error_naming_the_pr_rather_than_a_count(tmp_path):
    rows = [_live_row(10, "feat/plain", ["docs/a.md"]), _live_row(13, "feat/unfetched", ["docs/b.md"]), _OLD_ROW]
    done = _live_count(tmp_path, rows, {10: [{"filename": "docs/a.md", "status": "modified"}]})
    assert done.returncode == 2 and done.stdout == "merged-prs-without-a-floor-read-30d\tERROR\n", done.stdout + done.stderr
    assert "PR #13's file list could not be fetched -- the Fable-path arm cannot be decided: exit 1: HTTP 502" in done.stderr


@pytest.mark.skipif(not develop_resolves(), reason="main() refuses a checkout with no develop ref before any entry runs")
def test_a_hung_files_fetch_is_the_same_error_and_no_traceback(tmp_path):
    rows = [_live_row(14, "feat/hung", ["docs/a.md"]), _OLD_ROW]
    done = _live_count(tmp_path, rows, {}, hang=("files-14",), COUNT_LIST_GH_TIMEOUT="0.5")
    assert done.returncode == 2 and done.stdout == "merged-prs-without-a-floor-read-30d\tERROR\n", done.stdout + done.stderr
    assert "PR #14's file list could not be fetched -- the Fable-path arm cannot be decided: no answer in 0.5s" in done.stderr
    assert "Traceback" not in done.stderr, done.stderr


@pytest.mark.skipif(not develop_resolves(), reason="main() refuses a checkout with no develop ref before any entry runs")
def test_a_hung_commits_fetch_for_a_dependabot_row_is_the_same_error_and_no_traceback(tmp_path):
    rows = [_live_row(15, "dependabot/uv/develop/polars-1.44.2", ["uv.lock"], "Bumps polars.\n"), _OLD_ROW]
    done = _live_count(tmp_path, rows, {}, hang=("commits-15",), COUNT_LIST_GH_TIMEOUT="0.5")
    assert done.returncode == 2 and done.stdout == "merged-prs-without-a-floor-read-30d\tERROR\n", done.stdout + done.stderr
    assert (
        "PR #15 is a dependabot branch whose commits could not be fetched, so the no-fix-commit exemption cannot be "
        "decided: no answer in 0.5s"
    ) in done.stderr
    assert "Traceback" not in done.stderr, done.stderr


@pytest.mark.skipif(not develop_resolves(), reason="main() refuses a checkout with no develop ref before any entry runs")
def test_a_hung_head_commit_fetch_is_the_same_error_and_no_traceback(tmp_path):
    head = "99887766554433221100ffeeddccbbaa99887766"
    rows = [{**_live_row(16, "feat/past-the-read", ["docs/a.md"]), "headRefOid": head}, _OLD_ROW]
    entries = {16: [{"filename": "docs/a.md", "status": "modified"}]}
    done = _live_count(tmp_path, rows, entries, hang=(f"commit-{head}",), COUNT_LIST_GH_TIMEOUT="0.5")
    assert done.returncode == 2 and done.stdout == "merged-prs-without-a-floor-read-30d\tERROR\n", done.stdout + done.stderr
    assert (
        f"PR #16's commit {head} could not be fetched -- whether the read covers the head cannot be decided: no answer in 0.5s"
    ) in done.stderr
    assert "Traceback" not in done.stderr, done.stderr


@pytest.mark.skipif(not develop_resolves(), reason="main() refuses a checkout with no develop ref before any entry runs")
def test_a_failed_head_commit_fetch_is_an_error_naming_the_pr(tmp_path):
    head = "99887766554433221100ffeeddccbbaa99887766"
    rows = [{**_live_row(16, "feat/past-the-read", ["docs/a.md"]), "headRefOid": head}, _OLD_ROW]
    done = _live_count(tmp_path, rows, {16: [{"filename": "docs/a.md", "status": "modified"}]})
    assert done.returncode == 2 and done.stdout == "merged-prs-without-a-floor-read-30d\tERROR\n", done.stdout + done.stderr
    assert (
        f"PR #16's commit {head} could not be fetched -- whether the read covers the head cannot be decided: exit 1: HTTP 502"
    ) in done.stderr


@pytest.mark.skipif(not develop_resolves(), reason="main() refuses a checkout with no develop ref before any entry runs")
def test_a_read_tip_github_never_saw_is_asked_of_the_clone_and_no_error(tmp_path):
    head = "99887766554433221100ffeeddccbbaa99887766"
    row = {**_live_row(18, "feat/unpushed-read", ["docs/a.md"]), "headRefOid": head, "mergeCommit": {"oid": "1" * 40}}
    answers = {f"commit-{head}": {"sha": head, "parents": [{"sha": "0" * 40}], "files": [{"filename": "docs/a.md"}]}}
    done = _live_count(tmp_path, [row, _OLD_ROW], {18: [{"filename": "docs/a.md", "status": "modified"}]}, answers=answers)
    assert done.returncode == 0 and done.stdout == "merged-prs-without-a-floor-read-30d\t1\n", done.stdout + done.stderr


@pytest.mark.skipif(not develop_resolves(), reason="main() refuses a checkout with no develop ref before any entry runs")
def test_a_failed_commits_fetch_for_a_dependabot_row_is_an_error_naming_the_pr_and_no_traceback(tmp_path):
    rows = [_live_row(19, "dependabot/uv/develop/polars-1.44.2", ["uv.lock"], "Bumps polars.\n"), _OLD_ROW]
    done = _live_count(tmp_path, rows, {})
    assert done.returncode == 2 and done.stdout == "merged-prs-without-a-floor-read-30d\tERROR\n", done.stdout + done.stderr
    assert (
        "PR #19 is a dependabot branch whose commits could not be fetched, so the no-fix-commit exemption cannot be "
        "decided: exit 1: HTTP 502"
    ) in done.stderr
    assert "Traceback" not in done.stderr, done.stderr


@pytest.mark.skipif(not develop_resolves(), reason="main() refuses a checkout with no develop ref before any entry runs")
def test_a_row_with_no_file_list_is_counted_rather_than_read_as_touching_nothing(tmp_path):
    """`read_line_fails` has two refusals that fire only when `files` is None — the ops-journal exemption cannot
    be scoped, and the Fable paths cannot be checked. Mapping an ABSENT list to `[]` reports "touched nothing"
    and makes both unreachable, which books an Opus read on a Fable path compliant. The row below carries an
    Opus read and no `files` key at all, so it must count."""
    stamp = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    head = "abcdef1234567aaaaaaaaaaaaaaaaaaaaaaaaaaa"
    prs = [
        {
            "headRefName": "feat/no-files",
            "mergedAt": stamp,
            "headRefOid": head,
            "body": "Read before push by: Claude Opus at abcdef1234567\n",
        },
        {"headRefName": "feat/old", "mergedAt": "2026-01-01T00:00:00Z", "headRefOid": head, "files": [], "body": "## Summary\n"},
    ]
    snapshot = tmp_path / "prs.json"
    snapshot.write_text(json.dumps(prs))
    done = subprocess.run(
        ["bash", str(SCRIPT), "merged-prs-without-a-floor-read-30d"],
        cwd=REPO,
        capture_output=True,
        text=True,
        env={**os.environ, "COUNT_LIST_PRS_SNAPSHOT": str(snapshot)},
        timeout=120,
    )
    assert done.returncode == 0 and done.stdout.strip().endswith("\t1"), done.stdout + done.stderr


@pytest.mark.skipif(not develop_resolves(), reason="main() refuses a checkout with no develop ref before any entry runs")
def test_an_empty_pr_fetch_is_an_error_rather_than_perfect_compliance(tmp_path):
    """An empty fetch used to print 0, which reads as every merged PR carrying its read line."""
    snapshot = tmp_path / "prs.json"
    snapshot.write_text("[]")
    done = subprocess.run(
        ["bash", str(SCRIPT), "merged-prs-without-a-floor-read-30d"],
        cwd=REPO,
        capture_output=True,
        text=True,
        env={**os.environ, "COUNT_LIST_PRS_SNAPSHOT": str(snapshot)},
        timeout=120,
    )
    assert done.returncode == 2, f"an empty fetch must be an error, got rc {done.returncode}: {done.stdout}"
    assert "no rows at all" in done.stderr, done.stderr


@pytest.mark.skipif(not develop_resolves(), reason="main() refuses a checkout with no develop ref before any entry runs")
def test_a_saturated_pr_fetch_is_an_error_rather_than_an_under_count(tmp_path):
    """Every row inside the window means the fetch stopped there: rows below it were never seen, so the count
    would under-report by however many it missed. 204 PRs against a --limit 200 is how this read 184 and called
    it a measurement."""
    stamp = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    prs = [{"headRefName": f"feat/{i}", "mergedAt": stamp, "body": "## Summary\n"} for i in range(3)]
    snapshot = tmp_path / "prs.json"
    snapshot.write_text(json.dumps(prs))
    done = subprocess.run(
        ["bash", str(SCRIPT), "merged-prs-without-a-floor-read-30d"],
        cwd=REPO,
        capture_output=True,
        text=True,
        env={**os.environ, "COUNT_LIST_PRS_SNAPSHOT": str(snapshot)},
        timeout=120,
    )
    assert done.returncode == 2, f"a saturated fetch must be an error, got rc {done.returncode}: {done.stdout}"
    assert "saturated" in done.stderr, done.stderr


@pytest.mark.skipif(not develop_resolves(), reason="main() refuses a checkout with no develop ref before any entry runs")
def test_a_named_entry_runs_alone_and_an_unknown_name_is_refused():
    one = subprocess.run(
        ["bash", str(SCRIPT), "markdown-directly-under-docs"], cwd=REPO, capture_output=True, text=True, timeout=120
    )
    assert one.returncode == 0 and one.stdout.splitlines() == [
        f"markdown-directly-under-docs\t{one.stdout.split(chr(9))[1].strip()}"
    ], one.stdout + one.stderr
    none = subprocess.run(["bash", str(SCRIPT), "no-such-entry"], cwd=REPO, capture_output=True, text=True, timeout=120)
    assert none.returncode == 2 and "no entry named no-such-entry" in none.stderr, none.stdout + none.stderr


@pytest.mark.skipif(not develop_resolves(), reason="five counts read the develop ref by name, and this checkout has none")
def test_the_script_prints_one_shaped_line_per_entry(tmp_path):
    """Run against recorded inputs, so the whole list reaches no venue and no API from a test.

    `Full test suite` is a required check, so a count that calls github.com here would hand the API
    a veto over every merge. The PR snapshot is the arm `count-list.sh` already carries for that; one row older than the window
    keeps the saturation check satisfied.
    """
    prs = tmp_path / "prs.json"
    prs.write_text(
        json.dumps(
            [
                {
                    "headRefName": "feat/old",
                    "mergedAt": "2026-01-01T00:00:00Z",
                    "headRefOid": "0" * 40,
                    "files": [],
                    "body": "## Summary\n",
                }
            ]
        )
    )
    done = subprocess.run(
        ["bash", str(SCRIPT)],
        cwd=REPO,
        capture_output=True,
        text=True,
        env={
            **os.environ,
            "COUNT_LIST_FEED_SNAPSHOT": str(FEED),
            "COUNT_LIST_PRS_SNAPSHOT": str(prs),
        },
        timeout=1800,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    lines = done.stdout.splitlines()
    assert len(lines) == len(_ENTRY.findall(SCRIPT.read_text())), done.stdout
    for line in lines:
        name, tab, value = line.partition("\t")
        assert tab == "\t" and name, f"no name and tab: {line!r}"
        for part in value.split("; "):
            assert _VALUE.fullmatch(part), f"{name} printed no count: {value!r}"


def _git(repo: pathlib.Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout


@pytest.fixture
def repo(tmp_path: pathlib.Path) -> pathlib.Path:
    subprocess.run(["git", "init", "-q", "-b", "develop", str(tmp_path)], check=True)
    _git(tmp_path, "config", "user.email", "test@example.invalid")
    _git(tmp_path, "config", "user.name", "test")
    _git(tmp_path, "config", "commit.gpgsign", "false")
    (tmp_path / "README.md").write_text("base\n")
    _git(tmp_path, "add", "README.md")
    _git(tmp_path, "commit", "-qm", "base")
    return tmp_path


def _readonly_key_in_a_role(repo: pathlib.Path, files: dict[str, str]) -> str:
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text)
        _git(repo, "add", rel)
    script = f'source "{SCRIPT}"; cd "{repo}"; c_hc_readonly_key_in_a_role'
    return subprocess.run(["bash", "-c", script], capture_output=True, text=True).stdout.strip()


def test_the_readonly_key_count_excludes_the_ops_alloy_secrets_template_and_no_other_file(repo):
    roles = "infra/ansible/roles"
    assert (
        _readonly_key_in_a_role(
            repo,
            {
                f"{roles}/ops/templates/alloy-secrets.env.j2": "HC_READONLY_KEY={{ hc_readonly_api_key }}\n",
                f"{roles}/ops/defaults/main.yml": "# hc_readonly_api_key is rendered by alloy-secrets.env.j2 alone\n",
            },
        )
        == "0"
    )
    assert _readonly_key_in_a_role(repo, {f"{roles}/cache/templates/alloy-secrets.env.j2": "K={{ hc_readonly_api_key }}\n"}) == "1"
    assert _readonly_key_in_a_role(repo, {f"{roles}/ops/templates/grafana-watchdog.sh.j2": "K={{ hc_readonly_api_key }}\n"}) == "2"


def test_the_readonly_key_count_sees_healthchecks_ios_spelling_as_well(repo):
    key = "K={{ healthchecks_readonly_api_key }}\n"
    assert _readonly_key_in_a_role(repo, {"infra/ansible/roles/capture/templates/compose.yaml.j2": key}) == "1"


def _over_one_read(repo: pathlib.Path, sizes: dict[str, int]) -> str:
    for rel, size in sizes.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text("x" * size)
        _git(repo, "add", rel)
    script = f'source "{SCRIPT}"; cd "{repo}"; c_python_files_over_one_read'
    return subprocess.run(["bash", "-c", script], capture_output=True, text=True).stdout.strip()


def test_the_read_count_holds_a_file_under_tests_to_45_kb_and_any_other_python_file_to_60_kb(repo):
    under = {"tests/test_under.py": 44_999, "tests/under_fixtures.py": 44_999, "cli/under.py": 59_999, "tests/test_page.md": 90_000}
    assert _over_one_read(repo, under) == "0"
    (repo / "cli" / "untracked.py").write_text("x" * 90_000)
    at = {"tests/test_at.py": 45_000, "tests/at_fixtures.py": 45_000, "cli/at.py": 60_000, "infra/scripts/below.py": 59_999}
    assert _over_one_read(repo, at) == "3"


def _nas_rows_without_compat(tmp_path: pathlib.Path, row: str) -> str:
    page = tmp_path / "docs" / "reference" / "fleet-pins.md"
    page.parent.mkdir(parents=True)
    head = "| service | host | digest (sha256, first 12) | since (UTC) | rollback operand |\n| --- | --- | --- | --- | --- |\n"
    page.write_text(f"{head}| {row} | 2026-12-01 22:54:05 | first pin |\n")
    script = f'source "{SCRIPT}"; cd "{tmp_path}"; c_nas_rows_without_compat'
    return subprocess.run(["bash", "-c", script], capture_output=True, text=True).stdout.strip()


@pytest.mark.parametrize(
    ("row", "counted"),
    [
        ("archive-pull | nas | `a0423e992063` — revision `14eaa7ef`, the `-compat` build", "0"),
        ("archive-pull | nas | `a0423e992063` — revision `14eaa7ef`, the AVX build", "1"),
        ("archive-pull | nas | `a0423e992063` — revision `14eaa7ef`, the AVX build, no `-compat` pull", "1"),
        ("alloy | nas | `9acc2529bc1e` — v1.22.0, upstream `grafana/alloy`, no `-compat` variant", "0"),
        ("alloy | nas | `9acc2529bc1e` — v1.22.0", "0"),
        ("capture | zcrypto | `d34de5d5804b` — revision `14eaa7ef`", "0"),
    ],
    ids=[
        "the-compat-build",
        "an-avx-build",
        "an-avx-build-mentioning-compat",
        "alloy-with-no-variant",
        "alloy-bare",
        "another-host",
    ],
)
def test_the_nas_compat_count_reads_the_build_of_an_app_image_row_and_leaves_alloy_out(tmp_path, row, counted):
    assert _nas_rows_without_compat(tmp_path, row) == counted


@pytest.mark.skipif(not develop_resolves(), reason="main() refuses a checkout with no develop ref before any entry runs")
def test_a_dependabot_bump_is_exempt_and_one_carrying_a_fix_commit_is_not(tmp_path):
    """The gate exempts a dependabot PR whose every commit is the bot's, so the counter has to fetch those commits
    or book every bump. The bulk list cannot carry them -- 400 rows times their authors exceeds GraphQL's node
    ceiling and the whole fetch errors -- so they come per PR, and `COUNT_LIST_COMMITS_SNAPSHOT` stands in for
    that fetch. Two rows, identical but for one commit of mine: only the second is counted."""
    stamp = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    head = "1234567890abcdef1234567890abcdef12345678"
    prs = [
        {
            "number": 900,
            "headRefName": "dependabot/uv/develop/polars-1.44.2",
            "mergedAt": stamp,
            "headRefOid": head,
            "files": [],
            "body": "Bumps polars.\n",
        },
        {
            "number": 901,
            "headRefName": "dependabot/uv/develop/ansible-14.4.0",
            "mergedAt": stamp,
            "headRefOid": head,
            "files": [],
            "body": "Bumps ansible.\n",
        },
        # Outside the window, so the fetch is not saturated and the count is measurable at all.
        {
            "number": 899,
            "headRefName": "feat/old",
            "mergedAt": "2026-01-01T00:00:00Z",
            "headRefOid": head,
            "files": [],
            "body": "## Summary\n",
        },
    ]
    commits = {
        "900": [{"authors": [{"login": "dependabot[bot]"}]}],
        "901": [{"authors": [{"login": "dependabot[bot]"}]}, {"authors": [{"login": "claude"}]}],
    }
    snapshot, commit_snapshot = tmp_path / "prs.json", tmp_path / "commits.json"
    snapshot.write_text(json.dumps(prs))
    commit_snapshot.write_text(json.dumps(commits))
    done = subprocess.run(
        ["bash", str(SCRIPT), "merged-prs-without-a-floor-read-30d"],
        cwd=REPO,
        capture_output=True,
        text=True,
        env={
            **os.environ,
            "COUNT_LIST_PRS_SNAPSHOT": str(snapshot),
            "COUNT_LIST_COMMITS_SNAPSHOT": str(commit_snapshot),
        },
        timeout=120,
    )
    assert done.returncode == 0 and done.stdout.strip().endswith("\t1"), done.stdout + done.stderr


_BOT_COMMIT = {"oid": "b" * 40, "messageHeadline": "build(deps): bump polars", "authors": [{"login": "dependabot[bot]"}]}
_BASE_MERGE = "Merge branch 'develop' into dependabot/uv/develop/polars-1.44.2"


def _bump_with_one_more_commit(number: int, oid: str, headline: str) -> tuple[dict, dict[str, object]]:
    """A dependabot row whose branch carries the bot's commit and one by a person, and `gh`'s answer for its commits."""
    row = _live_row(number, "dependabot/uv/develop/polars-1.44.2", ["uv.lock"], "Bumps polars.\n")
    mine = {"oid": oid, "messageHeadline": headline, "authors": [{"login": "a-maintainer"}]}
    return row, {f"commits-{number}": {"commits": [_BOT_COMMIT, mine]}}


def _fetched(tmp_path: pathlib.Path) -> set[str]:
    """The last word of each `git fetch` the count ran: the commit it asked for."""
    log = tmp_path / "bin" / "fetched"
    return {line.split()[-1] for line in log.read_text().splitlines()} if log.exists() else set()


def _merges_of_the_base(tmp_path: pathlib.Path) -> tuple[pathlib.Path, dict[str, dict]]:
    """Merges of `develop` into a bump's branch, in a scratch clone, as GitHub's commits endpoint answers for each."""
    clone = tmp_path / "clone"
    subprocess.run(["git", "init", "-q", "-b", "develop", str(clone)], check=True)
    for key, value in (("user.email", "test@example.invalid"), ("user.name", "test"), ("commit.gpgsign", "false")):
        _git(clone, "config", key, value)
    (clone / "uv.lock").write_text("polars 1\nansible 1\n")
    (clone / "other.lock").write_text("numpy 1\nscipy 1\n")
    _git(clone, "add", ".")
    _git(clone, "commit", "-qm", "base")
    base = _git(clone, "rev-parse", "HEAD").strip()
    (clone / "uv.lock").write_text("polars 1\nansible 2\n")
    _git(clone, "commit", "-qam", "develop moves")
    # (the bump's file and text, the merge's text where a person wrote it)
    shapes = {
        "clean": ("other.lock", "numpy 2\nscipy 1\n", None),
        "kept": ("uv.lock", "polars 2\nansible 1\n", "polars 2\nansible 2\n"),
        "resolved": ("uv.lock", "polars 2\nansible 1\n", "polars 3\nansible 2\n"),
        "added": ("other.lock", "numpy 2\nscipy 1\n", "numpy 2\nscipy 1\nmine\n"),
        "cut": ("other.lock", "numpy 2\nscipy 1\n", "numpy 2\n"),
        "empty": ("other.lock", "numpy 2\nscipy 1\n", None),
    }
    merges = {}
    for name, (path, bump, by_hand) in shapes.items():
        _git(clone, "checkout", "-q", "-b", name, base)
        (clone / path).write_text(bump)
        _git(clone, "commit", "-qam", "build(deps): bump")
        merge = ["git", "-C", str(clone), "merge", "-q", "--no-ff", "--no-commit", "develop"]
        assert subprocess.run(merge, capture_output=True, check=False).returncode == (path == "uv.lock")
        if by_hand:
            (clone / path).write_text(by_hand)
        if name == "empty":
            (clone / "a-new-file").touch()
        _git(clone, "add", ".")
        _git(clone, "commit", "-qm", _BASE_MERGE)
        oid, *parents = _git(clone, "rev-parse", "HEAD", "HEAD^1", "HEAD^2").split()
        merges[name] = {"sha": oid, "parents": [{"sha": parent} for parent in parents]}
    return clone, merges


@pytest.mark.skipif(not develop_resolves(), reason="main() refuses a checkout with no develop ref before any entry runs")
def test_a_merge_of_the_base_into_a_dependabot_branch_is_no_fix_commit(tmp_path):
    clone, merges = _merges_of_the_base(tmp_path)
    one_parent, other_subject = (
        {"sha": "2" * 40, "parents": [{"sha": "0" * 40}]},
        {"sha": "3" * 40, "parents": [{"sha": "0" * 40}] * 2},
    )
    shapes = {
        30: (merges["clean"], _BASE_MERGE),
        31: (one_parent, _BASE_MERGE),
        32: (other_subject, "fix(config): the lint fix"),
        33: (merges["kept"], _BASE_MERGE),
        34: (merges["resolved"], _BASE_MERGE),
        35: (merges["added"], _BASE_MERGE),
        37: (merges["cut"], _BASE_MERGE),
        38: (merges["empty"], _BASE_MERGE),
    }
    rows, answers = [_OLD_ROW], {}
    for number, (commit, headline) in shapes.items():
        row, commits = _bump_with_one_more_commit(number, commit["sha"], headline)
        rows.append(row)
        answers |= commits | {f"commit-{commit['sha']}": commit}
    listed = {n: [{"filename": "uv.lock", "status": "modified"}] for n in shapes}
    done = _live_count(tmp_path, rows, listed, answers=answers, COUNT_LIST_CLONE=str(clone))
    assert done.returncode == 0 and done.stdout == "merged-prs-without-a-floor-read-30d\t6\n", done.stdout + done.stderr
    assert not {merge["sha"] for merge in merges.values()} & _fetched(tmp_path)


@pytest.mark.skipif(not develop_resolves(), reason="main() refuses a checkout with no develop ref before any entry runs")
def test_a_base_merge_the_clone_does_not_hold_is_an_error_naming_the_pr(tmp_path):
    clone, _ = _merges_of_the_base(tmp_path)
    oid = "5" * 40
    row, answers = _bump_with_one_more_commit(36, oid, _BASE_MERGE)
    answers |= {f"commit-{oid}": {"sha": oid, "parents": [{"sha": "0" * 40}] * 2}}
    done = _live_count(tmp_path, [row, _OLD_ROW], {}, answers=answers, COUNT_LIST_CLONE=str(clone))
    assert done.returncode == 2 and done.stdout == "merged-prs-without-a-floor-read-30d\tERROR\n", done.stdout + done.stderr
    assert (
        "PR #36's merge of the base could not be read in the clone -- whether it carries content of its own cannot be decided"
        in done.stderr
    )
    assert {oid} <= _fetched(tmp_path)
    done = _live_count(
        tmp_path / "hung",
        [row, _OLD_ROW],
        {},
        hang=(f"git-fetch-{oid}",),
        answers=answers,
        COUNT_LIST_CLONE=str(clone),
        COUNT_LIST_GH_TIMEOUT="0.5",
    )
    assert done.returncode == 2 and done.stdout == "merged-prs-without-a-floor-read-30d\tERROR\n", done.stdout + done.stderr
    assert (
        "PR #36's merge of the base: `git fetch` did not finish in the clone" in done.stderr and "no answer in 0.5s" in done.stderr
    )


@pytest.mark.skipif(not develop_resolves(), reason="main() refuses a checkout with no develop ref before any entry runs")
def test_a_failed_fetch_of_a_dependabot_branch_s_merge_commit_is_an_error_naming_the_pr(tmp_path):
    oid = "4" * 40
    row, answers = _bump_with_one_more_commit(33, oid, _BASE_MERGE)
    done = _live_count(tmp_path, [row, _OLD_ROW], {}, answers=answers)
    assert done.returncode == 2 and done.stdout == "merged-prs-without-a-floor-read-30d\tERROR\n", done.stdout + done.stderr
    assert (
        f"PR #33's commit {oid} could not be fetched -- whether it is a merge of the base cannot be decided: exit 1: HTTP 502"
    ) in done.stderr


@pytest.mark.skipif(not develop_resolves(), reason="main() refuses a checkout with no develop ref before any entry runs")
def test_drills_on_the_primary_reads_the_subject_the_host_clause_names(tmp_path):
    log = tmp_path / "drill-log.md"
    log.write_text(
        "# Drill log\n\n"
        "## 2026-09-04 — P — pass\n\n*host* `zcrypto-red`, the capture **secondary**; nothing on the primary was touched. *induction* x.\n\n"
        "## 2026-09-26 — G — pass\n\n*host* `zcrypto`, the engine, armed; the venue flat. *induction* y.\n\n"
        "## 2026-09-26 — A1 — pass\n\n*host* `zcrypto`, the engine host rebooted with an order resting. *induction* z.\n\n"
        "## 2026-09-27 — K — fail\n\n*host* `zcrypto`, the capture **primary** and its Alloy. *induction* w.\n\n"
        "## 2026-09-27 — C — pass\n\n*host* `zcrypto`, the capture **primary** and its Alloy, the engine left armed. *induction* v.\n\n"
        "## 2026-09-28 — K — fail\n\n*host* `zcrypto`, the engineering line of the capture **primary** stopped. *induction* u.\n"
    )
    done = subprocess.run(
        ["bash", str(SCRIPT), "drills-on-the-primary"],
        cwd=REPO,
        capture_output=True,
        text=True,
        env={**os.environ, "COUNT_LIST_DRILL_LOG": str(log)},
        timeout=120,
    )
    assert done.stdout.strip() == "drills-on-the-primary\t3", done.stdout


@pytest.mark.skipif(not develop_resolves(), reason="main() refuses a checkout with no develop ref before any entry runs")
def test_drills_on_the_primary_reports_a_log_it_cannot_read_as_an_error(tmp_path):
    done = subprocess.run(
        ["bash", str(SCRIPT), "drills-on-the-primary"],
        cwd=REPO,
        capture_output=True,
        text=True,
        env={**os.environ, "COUNT_LIST_DRILL_LOG": str(tmp_path)},
        timeout=120,
    )
    assert "ERROR" in done.stdout and not done.stdout.strip().endswith("\t0"), done.stdout + done.stderr


@pytest.mark.skipif(not develop_resolves(), reason="main() refuses a checkout with no develop ref before any entry runs")
def test_the_alloy_version_count_runs_the_scripts_off_fleet():
    script = subprocess.run(
        [sys.executable, "infra/scripts/alloy-version.py", "off-fleet"], cwd=REPO, capture_output=True, text=True, timeout=120
    )
    assert script.returncode == 0 and re.fullmatch(r"\d+\n", script.stdout), script.stdout + script.stderr
    done = subprocess.run(
        ["bash", str(SCRIPT), "hosts-off-the-fleets-alloy-version"], cwd=REPO, capture_output=True, text=True, timeout=120
    )
    assert (done.returncode, done.stdout) == (0, f"hosts-off-the-fleets-alloy-version\t{script.stdout}"), done.stdout + done.stderr


ROUND_CLOSED = "2026-09-24T18:01:00+02:00"  # 16:01:00Z, 61 s past a 4-hourly boundary
BEFORE, AT = "2026-09-24T16:00:59Z", "2026-09-24T16:01:00Z"
# A clock short of the fixed floor, so the override is what admitted the run.
OVERRIDDEN = {"at": 1790265660, "floor": 1790265600 + 1800, "arm": "fixed", "override": True}
DIGEST = "sha256:" + "ab" * 32
PASSED = {"engaged": True, "digest": DIGEST, "rc": 0, "revision": "7ab4fc1a" * 5, "first_parent": True, "line": '{"ok": true}'}
REPIN = {"ts": "2026-09-24T16:30:00Z", "limit": "zcrypto", "tags": "engine", "rc": 0, "extra_vars": {"engine_image_digest": DIGEST}}
# The log's first row carrying a `preflight` opens the override count's window; a case without it counts nothing.
GATED = {**REPIN, "ts": "2026-09-24T12:00:00Z", "preflight": PASSED}
BYPASSED = {**REPIN, "extra_vars": {"engine_image_digest": DIGEST, "engine_preflight_override": "an approved hotfix"}}
WINDOWED = {
    "engine-preflight-overrides": [GATED, *({**BYPASSED, "ts": ts} for ts in (BEFORE, AT))],
    "canary-bypasses-on-the-primary": [
        {"ts": ts, "limit": "zcrypto", "tags": "capture", "rc": 0, "extra_vars": {"canary_override": "an approved rollback"}}
        for ts in (BEFORE, AT)
    ],
    "engine-rows-outside-the-gap": [
        {"ts": ts, "limit": "zcrypto", "tags": "engine", "rc": 0, "extra_vars": {}} for ts in (BEFORE, AT)
    ],
    "engine-window-overrides": [
        {
            "ts": ts,
            "limit": "zcrypto",
            "tags": "engine",
            "rc": 0,
            "extra_vars": {"engine_window_override": "an approved restart"},
            "window": OVERRIDDEN,
        }
        for ts in (BEFORE, AT)
    ],
    "kraken-window-bypasses": [
        {
            "ts": ts,
            "limit": "zcrypto-red",
            "tags": "capture",
            "rc": 0,
            "extra_vars": {"kraken_window_override": "an approved fix inside the window"},
            "kraken_window": {"verdict": "window", "windows": ["w1ndow000000"], "override": True, "feed_substituted": False},
        }
        for ts in (BEFORE, AT)
    ],
    "capture-hosts-converged-within-an-hour": [  # a pair wholly before the close, and a pair whose later row is at it
        {"ts": "2026-09-24T14:00:00Z", "limit": "zcrypto", "tags": "capture", "rc": 0},
        {"ts": "2026-09-24T14:30:00Z", "limit": "zcrypto-red", "tags": "capture", "rc": 0},
        {"ts": BEFORE, "limit": "zcrypto", "tags": "capture", "rc": 0},
        {"ts": AT, "limit": "zcrypto-red", "tags": "capture", "rc": 0},
    ],
}


def _history(tmp_path: pathlib.Path, closes_a_round: bool) -> pathlib.Path:
    # The author date and the trailer's value both sit earlier than the commit date, so only the commit date anchors.
    git_dir = tmp_path / "history"
    subprocess.run(["git", "init", "-q", "-b", "develop", str(git_dir)], check=True)
    message = ["-m", "claude(refine): round closes", "-m", "Refine-Round-Closed: 2026-09-01T00:00:00Z"]
    subprocess.run(
        ["git", "-C", str(git_dir), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty"]
        + (message if closes_a_round else ["-m", "chore: no round has closed"]),
        check=True,
        env={**os.environ, "GIT_AUTHOR_DATE": "2026-09-23T18:01:00+02:00", "GIT_COMMITTER_DATE": ROUND_CLOSED},
    )
    return git_dir / ".git"


def _windowed(
    tmp_path: pathlib.Path, entry: str, git_dir: pathlib.Path, rows: list[dict] | None = None, **env: str
) -> subprocess.CompletedProcess:
    log = tmp_path / "deploy-log.jsonl"
    log.write_text("".join(json.dumps(row) + "\n" for row in (WINDOWED[entry] if rows is None else rows)))
    return subprocess.run(
        ["bash", str(SCRIPT), entry],
        cwd=REPO,
        capture_output=True,
        text=True,
        # GIT_DIR points the anchor's `git log` at the scratch history; the entries still run from this checkout.
        env={**os.environ, "GIT_DIR": str(git_dir), "COUNT_LIST_DEPLOY_LOG": str(log), **env},
        timeout=120,
    )


@pytest.mark.parametrize("entry", sorted(WINDOWED))
def test_a_deploy_log_count_reads_the_rows_since_the_round_closed_and_every_row_under_all(tmp_path, entry):
    git_dir = _history(tmp_path, closes_a_round=True)
    assert _windowed(tmp_path, entry, git_dir).stdout == f"{entry}\t1\n"
    assert _windowed(tmp_path, entry, git_dir, COUNT_LIST_ALL="1").stdout == f"{entry}\t2\n"


def test_a_capture_pair_straddling_the_round_close_is_counted_once_in_the_round_its_later_row_falls_in(tmp_path):
    git_dir = _history(tmp_path, closes_a_round=True)
    entry = "capture-hosts-converged-within-an-hour"
    first = {"ts": "2026-09-24T15:51:00Z", "limit": "zcrypto", "tags": "capture", "rc": 0}
    second = {"ts": "2026-09-24T16:11:00Z", "limit": "zcrypto-red", "tags": "capture", "rc": 0}
    assert _windowed(tmp_path, entry, git_dir, rows=[first], COUNT_LIST_ALL="1").stdout == f"{entry}\t0\n"
    assert _windowed(tmp_path, entry, git_dir, rows=[first, second]).stdout == f"{entry}\t1\n"
    assert _windowed(tmp_path, entry, git_dir, rows=[first, second], COUNT_LIST_ALL="1").stdout == f"{entry}\t1\n"


@pytest.mark.parametrize(
    ("primary", "secondary", "pairs"),
    [
        ("alloy", "alloy", 0),
        ("alloy,engine", "capture", 0),
        ("capture,engine", "capture", 1),
        ("", "capture", 1),
    ],
)
def test_the_capture_pair_count_books_no_restart_for_an_alloy_converge_on_a_capture_host(tmp_path, primary, secondary, pairs):
    git_dir = _history(tmp_path, closes_a_round=True)
    entry = "capture-hosts-converged-within-an-hour"
    rows = [
        {"ts": "2026-09-24T16:10:00Z", "limit": "zcrypto-red", "tags": secondary, "rc": 0},
        {"ts": "2026-09-24T16:40:00Z", "limit": "zcrypto", "tags": primary, "rc": 0},
    ]
    assert _windowed(tmp_path, entry, git_dir, rows=rows).stdout == f"{entry}\t{pairs}\n"


def test_a_recorded_override_row_is_counted_as_a_bypass_and_not_as_outside_the_gap(tmp_path):
    git_dir = _history(tmp_path, closes_a_round=True)
    rows = WINDOWED["engine-window-overrides"][1:]
    for entry, count in (("engine-window-overrides", 1), ("engine-rows-outside-the-gap", 0)):
        assert _windowed(tmp_path, entry, git_dir, rows=rows).stdout == f"{entry}\t{count}\n"


def test_an_override_row_without_a_record_inside_the_fixed_gap_is_counted_as_a_bypass(tmp_path):
    git_dir = _history(tmp_path, closes_a_round=True)
    row = {key: value for key, value in WINDOWED["engine-window-overrides"][1].items() if key != "window"}
    row["ts"] = "2026-09-24T17:00:00Z"
    for entry, count in (("engine-window-overrides", 1), ("engine-rows-outside-the-gap", 0)):
        assert _windowed(tmp_path, entry, git_dir, rows=[row]).stdout == f"{entry}\t{count}\n"


GATE_COMMITTED, GATE_MERGED = "2026-09-24T15:01:00Z", "2026-09-24T18:01:00+02:00"  # the merge at AT, 16:01:00Z


def _gate_merges(git_dir: pathlib.Path) -> pathlib.Path:
    """The history's `develop` takes the gate by a merge an hour after the gate's own commit on its branch."""
    work = git_dir.parent
    git = ["git", "-C", str(work), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run([*git, "checkout", "-q", "-b", "gate"], check=True)
    (work / "infra" / "scripts").mkdir(parents=True)
    (work / "infra" / "scripts" / "kraken-window.py").write_text("")
    subprocess.run([*git, "add", "infra/scripts/kraken-window.py"], check=True)
    commit = [*git, "commit", "-q", "-m", "feat: the gate"]
    subprocess.run(commit, check=True, env={**os.environ, "GIT_COMMITTER_DATE": GATE_COMMITTED})
    subprocess.run([*git, "checkout", "-q", "develop"], check=True)
    merge = [*git, "merge", "-q", "--no-ff", "--no-edit", "-m", "Merge the gate", "gate"]
    subprocess.run(merge, check=True, env={**os.environ, "GIT_COMMITTER_DATE": GATE_MERGED})
    return git_dir


CLEAR_READ = {"verdict": "clear", "windows": [], "override": False, "feed_substituted": False}


@pytest.mark.parametrize(
    ("booked", "limit", "counted"),
    [
        pytest.param(
            {"verdict": "window", "windows": ["w1ndow000000"], "override": True, "feed_substituted": False},
            "zcrypto-red",
            1,
            id="admitted-by-the-override",
        ),
        pytest.param({**CLEAR_READ, "feed_substituted": True}, "zcrypto-red", 1, id="read-from-a-stand-in-feed"),
        pytest.param({"gate_substituted": True}, "zcrypto-mon", 1, id="judged-by-a-stand-in-gate"),
        pytest.param(None, "zcrypto-red", 1, id="no-read-on-a-venue-facing-host"),
        pytest.param(CLEAR_READ, "zcrypto-red", 0, id="a-clear-read"),
        pytest.param(
            {"verdict": "window", "windows": ["w1ndow000000"], "override": False, "feed_substituted": False},
            "zcrypto-red",
            0,
            id="not-admitted-by-it",
        ),
        pytest.param(None, "zcrypto-mon", 0, id="no-read-on-a-host-with-no-venue-exposure"),
    ],
)
def test_kraken_window_bypasses_counts_an_overridden_stand_in_or_missing_read_and_nothing_else(tmp_path, booked, limit, counted):
    git_dir = _gate_merges(_history(tmp_path, closes_a_round=True))
    entry = "kraken-window-bypasses"
    row = {**{key: value for key, value in WINDOWED[entry][1].items() if key != "kraken_window"}, "limit": limit}
    if booked is not None:
        row["kraken_window"] = booked
    assert _windowed(tmp_path, entry, git_dir, rows=[row]).stdout == f"{entry}\t{counted}\n"


def test_kraken_window_bypasses_counts_a_row_with_no_read_from_the_gate_s_merge_into_develop(tmp_path):
    entry = "kraken-window-bypasses"
    # Before the gate's commit, between it and its merge, and at the merge; no row carries a read.
    stamps = ("2026-09-24T14:30:00Z", "2026-09-24T15:30:00Z", AT)
    rows = [{"ts": ts, "limit": "zcrypto-red", "tags": "capture", "rc": 0} for ts in stamps]
    for merged, counted in ((False, 0), (True, 1)):
        git_dir = _history(tmp_path / str(counted), closes_a_round=True)
        if merged:
            _gate_merges(git_dir)
        assert _windowed(tmp_path, entry, git_dir, rows=rows, COUNT_LIST_ALL="1").stdout == f"{entry}\t{counted}\n", merged


def test_kraken_window_bypasses_judges_every_host_by_the_audit_s_constant_and_owes_its_change_a_reading(tmp_path):
    """A row with no read on each host `NO_VENUE_EXPOSURE` names counts nothing and one on a venue-facing host counts,
    the constant read from the audit as this test reads it; the count's comment owes a change to it the count's reading
    before and after, since the change re-judges every such row."""
    spec = importlib.util.spec_from_file_location("deploy_log_audit_quiet", REPO / "infra" / "scripts" / "deploy-log-audit.py")
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    entry = "kraken-window-bypasses"
    git_dir = _gate_merges(_history(tmp_path, closes_a_round=True))
    rows = [{"ts": AT, "limit": host, "tags": "", "rc": 0} for host in sorted(audit.NO_VENUE_EXPOSURE | {"zcrypto-red"})]
    assert _windowed(tmp_path, entry, git_dir, rows=rows).stdout == f"{entry}\t1\n"
    comment = re.search(r"((?:^#.*\n)+)c_kraken_window_bypasses\(\)", SCRIPT.read_text(), re.MULTILINE)
    assert comment and "a change to it re-judges rows, so the change that makes it reads this count before and after" in comment[1]


@pytest.mark.parametrize("entry", sorted(WINDOWED))
def test_a_deploy_log_count_with_no_closed_round_is_an_error_and_all_still_counts(tmp_path, entry):
    git_dir = _history(tmp_path, closes_a_round=False)
    done = _windowed(tmp_path, entry, git_dir)
    assert (done.returncode, done.stdout) == (2, f"{entry}\tERROR\n"), done.stderr
    assert "Refine-Round-Closed" in done.stderr
    assert _windowed(tmp_path, entry, git_dir, COUNT_LIST_ALL="1").stdout == f"{entry}\t2\n"


@pytest.mark.parametrize(
    ("rows", "count"),
    [
        pytest.param([GATED, BYPASSED], 1, id="override"),
        pytest.param([GATED, REPIN], 0, id="no-override"),
        pytest.param([GATED, {**BYPASSED, "tags": "capture"}], 0, id="capture"),
        pytest.param([GATED, {**BYPASSED, "extra_vars": {"engine_preflight_override": "an approved hotfix"}}], 0, id="no-digest"),
        pytest.param([GATED, {**BYPASSED, "tags": "", "skip_tags": "engine"}], 0, id="skip-tags-engine"),
        pytest.param([GATED, {**BYPASSED, "limit": "zcrypto-red", "tags": "capture,engine"}], 0, id="secondary"),
        pytest.param([BYPASSED], 0, id="no-row-carries-a-preflight"),
        pytest.param([{**BYPASSED, "ts": "2026-09-24T08:00:00Z"}, GATED], 0, id="before-the-first-preflight"),
    ],
)
def test_engine_preflight_overrides_counts_the_bypass_and_nothing_else(tmp_path, rows, count):
    git_dir = _history(tmp_path, closes_a_round=True)
    entry = "engine-preflight-overrides"
    assert _windowed(tmp_path, entry, git_dir, rows=rows, COUNT_LIST_ALL="1").stdout == f"{entry}\t{count}\n"
