"""The three review workflows carry one grading and one reader's rule, copied because a workflow script
cannot import another, and take the standing lines as an argument because it cannot read a file."""

from __future__ import annotations

import importlib.util
import json
import pathlib
import re
import shlex
import shutil
import subprocess
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[1]
_FLOWS = _ROOT / ".claude" / "workflows"
_spec = importlib.util.spec_from_file_location("launch_read", _ROOT / "infra" / "scripts" / "launch-read.py")
launch_read = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(launch_read)


def _constant(name: str, text: str) -> str:
    m = re.search(rf"^const {name} = `(.*?)`$", text, re.M | re.S)
    assert m, f"{name} is not a top-level template constant"
    return m.group(1)


def test_the_three_workflows_share_their_grading_scope_and_checkout_contract():
    texts = {f: (_FLOWS / f"{f}.js").read_text() for f in ("pre-review", "review", "re-review")}
    for name in ("GRADING", "RULES"):
        values = {f: _constant(name, t) for f, t in texts.items()}
        assert len(set(values.values())) == 1, f"{name} differs between {sorted(values)}"
    scopes = {f: _constant("SCOPE", t) for f, t in texts.items()}
    assert scopes["review"] == scopes["re-review"], "the two reads share their scope"
    assert scopes["pre-review"].startswith("Run no pytest and no mutate-probe"), "the pre-review reads and runs nothing"


@pytest.mark.parametrize("flow", ["pre-review", "re-review", "review"])
def test_the_readers_rule_defers_to_the_standing_lines_and_restates_none_of_them(flow):
    rules = _constant("RULES", (_FLOWS / f"{flow}.js").read_text())
    assert rules.startswith("The standing lines below this paragraph bind you")
    restated = [w for w in ("ssh", "docker", "ansible-inventory", "host-run", "rafana", "background", "subagent") if w in rules]
    assert restated == [], "a clause every dispatch works under is written in standing-lines.md alone"


def test_the_grading_grades_prose_by_consequence():
    text = _constant("GRADING", (_FLOWS / "review.js").read_text())
    assert "prose that, acted on as written, breaks something no test stops" in text


def test_no_read_keeps_a_retired_phase_and_the_first_read_reads_no_ledger():
    for name in ("pre-review", "review", "re-review"):
        text = (_FLOWS / f"{name}.js").read_text()
        assert "Bookkeeping" not in text and "phase('Record')" not in text and "phase('Ledger')" not in text, name
    before_the_grader = (_FLOWS / "pre-review.js").read_text().split("phase('Pre-review')")[0]
    after_meta = re.split(r"^}\n", before_the_grader, maxsplit=1, flags=re.M)[1]
    assert not re.search(r"\bledger\b", after_meta.replace("ledger.md", ""))
    assert before_the_grader.count("throw") == 1, (
        "pre-review is the first read: it reads no ledger and refuses nothing but its arguments"
    )


@pytest.mark.parametrize("flow", sorted(p.stem for p in _FLOWS.glob("*.js")))
def test_every_workflow_parses_as_the_harness_runs_it(flow, tmp_path):
    """The harness runs the body inside an async function, where a top-level `return` is legal and a second
    `const` of one name is not; nothing else parses a script before its first dispatch."""
    assert shutil.which("node") is not None, "no node on PATH, so the script cannot be parsed"
    body = (_FLOWS / f"{flow}.js").read_text().replace("export const meta", "const meta", 1)
    program = tmp_path / f"{flow}.cjs"
    program.write_text(f"async function wrap(args, agent, phase, parallel, pipeline, log, budget, workflow) {{\n{body}\n}}\n")
    done = subprocess.run(["node", "--check", str(program)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


def test_the_two_reads_refuse_in_order_by_what_the_ledger_holds():
    """Driven, not read: a condition inverted under the right string passes every text assert above; what each row
    must do is the admission comment above `sameTip` in the flow it drives."""
    assert shutil.which("node") is not None, "no node on PATH, so the refusal cannot be driven"
    ancestor = {"kind": "pre-review", "tip": "0ancestor", "sameTreeAndMessages": True}
    folded_ancestor = {**ancestor, "kind": "fold-check"}
    # As review-ledger.py read prints them: the fold-check row's range by the ids fold-check.py resolved, and the
    # pre-review row at that range's base compared against the read's tip.
    fold = {"kind": "fold-check", "range": "0ba5e01234..abcdef012", "tip": "abcdef012"}
    at_base = {"kind": "pre-review", "tip": "0ba5e01234", "sameTreeAndMessages": False, "against": "abcdef012"}
    unranged = {k: v for k, v in fold.items() if k != "range"}
    named = {**fold, "range": "HEAD~1..HEAD"}
    cases = {
        "review": [
            (None, "is not the array"),
            ({"entries": []}, "is not the array"),
            ([None], "is not the array"),
            ([], "records no pre-review"),
            ([{"kind": "pre-review", "tip": "0ancestor"}], "records no pre-review"),
            ([{"kind": "review", "tip": "abcdef012"}], "records no pre-review"),
            ([{"kind": "pre-review", "tip": "abcdef012"}], None),
            ([{"kind": "pre-review", "tip": "abcdef0123456789"}], None),
            ([{"kind": "pre-review", "tip": "abcdef0"}], None),
            ([{"kind": "pre-review", "tip": "abcde"}], "records no pre-review"),
            ([{"kind": "pre-review"}], "records no pre-review"),
            ([ancestor], None),
            ([{**ancestor, "against": "abcdef012"}], None),
            ([{**ancestor, "against": "abcdef0"}], None),
            ([{**ancestor, "against": "fedcba987"}], "was read against another tip"),
            ([{"kind": "pre-review", "tip": "abcdef012"}, {**ancestor, "against": "fedcba987"}], "was read against another tip"),
            ([{"kind": "pre-review", "tip": "0ancestor", "sameTreeAndMessages": False}], "records no pre-review"),
            ([{"kind": "review", "tip": "0ancestor", "sameTreeAndMessages": True}], "records no pre-review"),
            ([fold], "records no pre-review"),
            ([at_base, fold], None),
            ([{**at_base, "tip": "0ba5e01"}, fold], None),
            ([at_base, {**fold, "range": "0ba5e01..abcdef012"}], None),
            ([{**at_base, "tip": "0ba5e"}, fold], "records no pre-review"),
            ([{**at_base, "tip": "fedcba987"}, fold], "records no pre-review"),
            ([{**at_base, "kind": "review"}, fold], "records no pre-review"),
            ([at_base, unranged], "records no pre-review"),
            ([at_base, named], "records no pre-review"),
            ([at_base, {**fold, "tip": "abcdef0"}], None),
            ([at_base, {**fold, "tip": "abcdef0123456789"}], None),
            ([at_base, {**fold, "tip": "abcde"}], "records no pre-review"),
            ([at_base, {**fold, "tip": "fedcba987"}], "records no pre-review"),
            ([at_base, folded_ancestor], "records no pre-review"),
            ([at_base, {**folded_ancestor, "against": "abcdef012"}], "records no pre-review"),
            ([{**folded_ancestor, "against": "fedcba987"}], "was read against another tip"),
        ],
        "re-review": [
            (None, "is not the array"),
            ({"entries": []}, "is not the array"),
            ([None], "is not the array"),
            ([], "records no review"),
            ([{"kind": "pre-review", "tip": "abcdef012"}], "records no review"),
            ([{"kind": "review", "tip": "abcdef012"}, {"kind": "pre-review", "tip": "0ancestor"}], "records no pre-review"),
            ([{"kind": "review", "tip": "0ancestor"}, {"kind": "pre-review", "tip": "abcdef012"}], None),
            ([{"kind": "review", "tip": "0ancestor"}, {"kind": "pre-review", "tip": "abcdef0"}], None),
            ([{"kind": "review", "tip": "0ancestor"}, {"kind": "pre-review", "tip": "abcde"}], "records no pre-review"),
            ([{"kind": "review", "tip": "0ancestor"}, {"kind": "pre-review"}], "records no pre-review"),
            ([{"kind": "review", "tip": "0ancestor"}, ancestor], None),
            ([{"kind": "review", "tip": "0ancestor"}, {**ancestor, "against": "abcdef012"}], None),
            ([{"kind": "review", "tip": "0ancestor"}, {**ancestor, "against": "fedcba987"}], "was read against another tip"),
            ([{**ancestor, "against": "fedcba987"}], "was read against another tip"),
            (
                [{"kind": "review", "tip": "0ancestor"}, {"kind": "pre-review", "tip": "0ancestor", "sameTreeAndMessages": False}],
                "records no pre-review",
            ),
            ([{"kind": "review", "tip": "0ancestor", "sameTreeAndMessages": True}], "records no pre-review"),
            ([at_base, fold], "records no review"),
            ([{"kind": "review", "tip": "0ancestor"}, fold], "records no pre-review"),
            ([{"kind": "review", "tip": "0ba5e01234"}, fold], "records no pre-review"),
            ([{"kind": "review", "tip": "0ancestor"}, at_base, fold], None),
            ([{"kind": "review", "tip": "0ancestor"}, at_base, {**fold, "tip": "abcdef0"}], None),
            ([{"kind": "review", "tip": "0ancestor"}, {**at_base, "tip": "fedcba987"}, fold], "records no pre-review"),
            ([{"kind": "review", "tip": "0ancestor"}, at_base, unranged], "records no pre-review"),
            ([{"kind": "review", "tip": "0ancestor"}, at_base, named], "records no pre-review"),
            ([{"kind": "review", "tip": "0ancestor"}, at_base, {**fold, "tip": "fedcba987"}], "records no pre-review"),
            (
                [{"kind": "review", "tip": "0ancestor"}, at_base, {**folded_ancestor, "against": "abcdef012"}],
                "records no pre-review",
            ),
        ],
    }
    for flow, table in cases.items():
        text = (_FLOWS / f"{flow}.js").read_text()
        refuses = rf"^if \([^\n]*\) throw new Error\(`{flow} refuses \$\{{tip\}}: "
        block = re.search(
            refuses + r"\\`ledger\\` is not the array[^\n]*$.*?" + refuses + r"\$\{ledgerPath\} records no pre-review[^\n]*$",
            text,
            re.M | re.S,
        )
        assert block, (
            f"{flow}: the refusals are the block from the ledger-shape throw to the pre-review refusal, anchored on their words"
        )
        program = "\n".join(
            (
                "const tip = 'abcdef012', ledgerPath = 'LEDGER', reportDir = 'RD'",
                f"const CASES = {json.dumps([entries for entries, _ in table])}",
                "const OUT = CASES.map((ledger) => { try {",
                block.group(0),
                "return null } catch (e) { return e.message } })",
                "console.log(JSON.stringify(OUT))",
            )
        )
        done = subprocess.run(["node", "-e", program], capture_output=True, text=True, check=True)
        for (entries, expect), got in zip(table, json.loads(done.stdout), strict=True):
            if expect is None:
                assert got is None, f"{flow} refused {entries}: {got}"
            else:
                assert got and expect in got, f"{flow} over {entries}: a refusal saying {expect!r}, got {got}"
                assert f"{flow} refuses abcdef012" in got and ("LEDGER records" in got or not expect.startswith("records")), (
                    f"{flow}: a refusal names the tip it refuses and the ledger it read: {got}"
                )
                assert "`append` command it return" in got or not expect.startswith("records"), (
                    f"{flow}: a refusal over a missing row names the command that appends it: {got}"
                )


def _drive(flow: str, args: dict, answers: tuple[str, ...]) -> dict:
    """The whole script run as the harness runs it, its agents stubbed: each answers from its label, so what the
    script did with the answers is read off the return value rather than off the script's text."""
    assert shutil.which("node") is not None, "no node on PATH, so the workflow cannot be driven"
    body = (_FLOWS / f"{flow}.js").read_text().replace("export const meta", "const meta", 1)
    program = "\n".join(
        (
            "const CALLS = [], LOGS = []",
            *answers,
            "const parallel = (thunks) => Promise.all(thunks.map((t) => t()))",
            "async function wrap(args, agent, phase, parallel, pipeline, log, budget, workflow) {",
            body,
            "}",
            f"wrap({json.dumps(args)}, agent, () => {{}}, parallel, null, (l) => LOGS.push(l), null, null)",
            "  .then((out) => console.log(JSON.stringify({ out, calls: CALLS, logs: LOGS })))",
            "  .catch((e) => console.log(JSON.stringify({ error: e.message, calls: CALLS })))",
        )
    )
    done = subprocess.run(["node", "-e", program], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


_GRADERS = (
    "const part = (label) => ({ ready: label !== 'tail', verdict: `v-${label}`, graded: label === 'head' ? 3 : 4,",
    "  kept: label === 'head' ? 2 : 6, reproduced: label === 'head' ? 1 : 4,",
    "  prose: [...(label === 'head' ? [] : [{ site: 'a.py:1', survives: 'trim', correct: true, duplicateOf: '', ship: `ship-${label}` }]),",
    "          { site: 'b.py:2', survives: label === 'head' ? 'trim' : 'cut', correct: true, duplicateOf: '', ship: label === 'head' ? 'ship-b' : '' },",
    "          { site: 'c.py:3', survives: 'cut', correct: true, duplicateOf: '', ship: '' }],",
    "  claims: [{ commit: label, claim: 'c', disposition: 'does-not-reproduce', by: 'b' }], probes: [], classWalk: [], reportPath: `r-${label}.md` })",
    "const twice = (r) => ({ ...r, prose: [...r.prose, { site: 'a.py:1', survives: 'cut', correct: true, duplicateOf: '', ship: '' }] })",
    "const agent = async (prompt, opts) => { CALLS.push({ label: opts.label, prompt, model: opts.model })",
    "  return opts.label === 'pre-review' ? twice(part('pre-review')) : part(opts.label.replace('pre-review:', '')) }",
)
_READERS = (
    "const finding = { severity: 'Important', path: 'a.py', line: 1, claim: 'c', evidence: 'e', consequence: 'q' }",
    "const agent = async (prompt, opts) => { CALLS.push({ label: opts.label, prompt, model: opts.model })",
    "  if (opts.label.startsWith('refute:')) return { refuted: true, reason: 'r | why' }",
    "  const prior = opts.label === 're-read' ? { prior: [{ id: 1, status: 'closed', by: 'b' }] } : {}",
    "  return { verdict: 'v', ...prior, findings: [finding], executed: [], reportPath: 'x' } }",
)


def _drive_pre_review(args: dict) -> dict:
    return _drive("pre-review", args, _GRADERS)


# `standing` as `launch-read.py args` builds it for every launch.
_BRANCH = {
    "repo": "/r",
    "range": "develop..tip9abcde",
    "tip": "tip9abcde",
    "reportDir": "/r/.tmp/reads/x",
    "standing": launch_read.standing(),
}


def test_the_graders_run_on_opus_unless_a_caller_names_another_which_is_refused():
    for args in (_BRANCH, {**_BRANCH, "model": "opus"}):
        ran = _drive_pre_review(args)
        assert [(c["label"], c["model"]) for c in ran["calls"]] == [("pre-review", "opus")]
    for below_or_above in ("sonnet", "fable"):
        ran = _drive_pre_review({**_BRANCH, "model": below_or_above})
        assert "floor and cap" in ran.get("error", ""), (below_or_above, ran)


_HANDED = (
    *_GRADERS[:-2],
    "const agent = async (prompt, opts) => {",
    "  CALLS.push({ label: opts.label, prompt, schema: opts.schema })",
    "  return part(opts.label) }",
)


def test_the_grader_counts_what_stands_and_lists_a_prose_row_only_for_a_change():
    [call] = _drive("pre-review", _BRANCH, _HANDED)["calls"]
    report = call["schema"]
    assert report["properties"]["prose"]["items"]["properties"]["survives"]["enum"] == ["trim", "cut", "fix"]
    for count in ("kept", "reproduced"):
        assert report["properties"][count]["type"] == "integer" and count in report["required"], count
    arm = call["prompt"].split("\n1. PROSE. ")[1].split("\n\n2. CLAIMS. ")[0]
    assert "The first question is asked of every PARAGRAPH of every site the range touches, whatever its length" in arm
    assert "a paragraph that stands is counted and never listed, and only one that was read and asked is counted" in arm
    assert "that stands as written is a keep and no row: it is counted in `kept`" in arm
    assert "the count is of what was read, never an estimate of what was not" in arm
    written = call["prompt"].split("\nWrite a Markdown report to ")[1]
    assert "under a line saying how many were graded and a line `kept: <n>`" in written
    assert "under a line `reproduced: <n>`" in written


def test_the_grader_lists_a_claim_only_where_it_does_not_reproduce():
    [call] = _drive("pre-review", _BRANCH, _HANDED)["calls"]
    assert call["schema"]["properties"]["claims"]["items"]["properties"]["disposition"]["enum"] == ["does-not-reproduce"]
    arm = call["prompt"].split("\n2. CLAIMS. ")[1].split("\n\n3. PROBES. ")[0]
    assert "one that reproduces is no row and is counted in `reproduced`" in arm
    assert "one that does not, or that could not be run, is a row, disposition does-not-reproduce" in arm
    assert (
        "Every such claim in the range is re-run: `reproduced` counts the re-runs that matched, never a claim taken on trust" in arm
    )
    assert "A pytest result line is not listed: the `message-result-line` commit-msg hook checks it" in arm
    assert "a claim beyond them is not listed and not re-derived" in arm
    assert "re-derived with the grep or read the message quotes (or the obvious one when it quotes none)" in arm


_SLICES = [{"label": "head", "range": "develop..aaa1111"}, {"label": "tail", "range": "aaa1111..tip9abcde"}]


def test_a_fanned_pre_review_runs_one_grader_per_slice_and_returns_one_row_at_the_branch_tip():
    """The tip rule reads ONE pre-review row at the branch tip, so a fan-out that returned a row per slice, or
    a row at a slice's own end, would either pass a review over a tip nobody read whole or refuse one that was."""
    ran = _drive_pre_review({**_BRANCH, "ranges": _SLICES, "rulings": "/r/.tmp/sdd/progress.md", "worktree": "/r/.tmp/wt"})
    assert "error" not in ran, ran
    assert [c["label"] for c in ran["calls"]] == ["pre-review:head", "pre-review:tail"]
    first, last = (c["prompt"] for c in ran["calls"])
    for prompt, slice_ in ((first, _SLICES[0]), (last, _SLICES[1])):
        assert (
            f"`git log {slice_['range']}`" in prompt
            and f"the slice `{slice_['label']}` of the branch range `develop..tip9abcde`" in prompt
        )
        assert f"/r/.tmp/reads/x/pre-review-tip9abcde-{slice_['label']}.md" in prompt
        assert f"/r/.tmp/reads/x/wt-pre-{slice_['label']} tip9abcde" in prompt
        assert "you are its only user" not in prompt, "a fanned grader was told the shared worktree is its own"
    assert "/r/.tmp/sdd/progress.md" in last and "/r/.tmp/sdd/progress.md" not in first, "the rulings go to the last slice alone"
    out = ran["out"]
    assert out["row"] == {"kind": "pre-review", "range": "develop..tip9abcde", "tip": "tip9abcde"} and "recorded" not in out
    assert out["append"].endswith(" --kind pre-review --range develop..tip9abcde --tip tip9abcde"), out["append"]
    assert out["graded"] == 7 and out["ready"] is False
    assert (out.get("kept"), out.get("reproduced")) == (8, 5), "each count is the sum over the slices, as the census is"
    counts = [line for line in ran["logs"] if line.startswith(("kept: ", "reproduced: "))]
    assert [line.split(" ")[:2] for line in counts] == [["kept:", "8"], ["reproduced:", "5"]], ran["logs"]
    assert all("summed over slices" in line for line in counts), "a summed count has to say it is one"
    assert out["verdict"] == "[head] v-head [tail] v-tail"
    rows = sorted((row["site"], row["survives"], row["ship"]) for row in out["prose"])
    assert [r for r in rows if r[0] == "a.py:1"] == [("a.py:1", "trim", "ship-tail")], (
        "a site one slice changes is that slice's row"
    )
    assert [r for r in rows if r[0] == "b.py:2"] == [("b.py:2", "cut", ""), ("b.py:2", "trim", "ship-b")], (
        "two slices asking one site for different changes are both returned: dropping either loses a ship silently"
    )
    assert [r for r in rows if r[0] == "c.py:3"] == [("c.py:3", "cut", "")], "two slices asking one change of a site ask it once"
    assert sorted({r[0] for r in rows}) == ["a.py:1", "b.py:2", "c.py:3"]
    contested = [line for line in ran["logs"] if line.startswith("CONTESTED: ")]
    assert len(contested) == 1 and contested[0].startswith("CONTESTED: 1 site(s)") and contested[0].endswith("— b.py:2"), ran[
        "logs"
    ]
    assert any("graded (summed over slices" in line for line in ran["logs"]), "the census is a sum, and the log has to say so"
    assert [c["commit"] for c in out["claims"]] == ["head", "tail"]


@pytest.mark.parametrize("absent", [{}, {"ranges": None}], ids=["left out", "null"])
def test_a_pre_review_given_no_slices_is_the_one_grader_it_was(absent):
    ran = _drive_pre_review({**_BRANCH, "worktree": "/r/.tmp/wt", "rulings": "/r/.tmp/sdd/progress.md", **absent})
    assert [c["label"] for c in ran["calls"]] == ["pre-review"]
    prompt = ran["calls"][0]["prompt"]
    assert "/r/.tmp/reads/x/pre-review-tip9abcde.md" in prompt and "the slice" not in prompt
    assert "you are its only user" in prompt and "/r/.tmp/sdd/progress.md" in prompt
    assert "graded once in the range whose commits landed that task's code" in prompt, (
        "a completed task's plan fences are graded in their own range"
    )
    assert ran["out"]["graded"] == 4 and len(ran["out"]["prose"]) == 4, "the one grader's report is returned as it came"
    assert (ran["out"].get("kept"), ran["out"].get("reproduced")) == (6, 4), "and its two counts with it"
    counts = [line for line in ran["logs"] if line.startswith(("kept: ", "reproduced: "))]
    assert [line.split(" ")[:2] for line in counts] == [["kept:", "6"], ["reproduced:", "4"]], ran["logs"]
    # The lone grader's stub grades `a.py:1` twice with two different asks, which between slices is a contest.
    assert [row["survives"] for row in ran["out"]["prose"] if row["site"] == "a.py:1"] == ["trim", "cut"]
    assert not any("summed over slices" in line or line.startswith("CONTESTED") for line in ran["logs"]), ran["logs"]


def test_a_graders_own_append_or_row_never_replaces_the_workflows():
    stray = (
        *_GRADERS[:-2],
        "const agent = async (prompt, opts) => { CALLS.push({ label: opts.label, prompt, model: opts.model })",
        "  return { ...part('pre-review'), append: 'the-graders', row: { kind: 'review', range: 'x..y', tip: 'y' } } }",
    )
    out = _drive("pre-review", _BRANCH, stray)["out"]
    assert out.get("row") == {"kind": "pre-review", "range": "develop..tip9abcde", "tip": "tip9abcde"}, out.get("row")
    assert str(out.get("append")).endswith(" --kind pre-review --range develop..tip9abcde --tip tip9abcde"), out.get("append")
    assert list(out)[:2] == ["append", "row"], "the line the orchestrator runs is the first thing the return shows"


def _whole(label):
    return [{"label": label, "range": "develop..tip9abcde"}]


@pytest.mark.parametrize(
    "ranges",
    [
        [],
        "develop..tip9abcde",
        [{"label": "head"}],
        _whole("Head Slice"),
        _whole("-task"),
        _whole("t" * 33),
        [{"label": "t", "range": "develop..aaa1111"}, {"label": "t", "range": "aaa1111..tip9abcde"}],
        # Each of the next three leaves commits of the branch range to no grader while the one row says it was read.
        [{"label": "head", "range": "develop..aaa1111"}, {"label": "tail", "range": "bbb2222..tip9abcde"}],
        [{"label": "head", "range": "develop..aaa1111"}],
        [{"label": "head", "range": "aaa1111..tip9abcde"}],
        [{"label": "empty", "range": "develop..develop"}, {"label": "tail", "range": "develop..tip9abcde"}],
    ],
)
def test_a_malformed_fan_out_is_refused_with_the_args_rule(ranges):
    ran = _drive_pre_review({**_BRANCH, "ranges": ranges})
    assert ran.get("error", "").startswith("args: "), ran


def test_the_longest_label_and_a_one_slice_cover_are_admitted():
    ran = _drive_pre_review({**_BRANCH, "ranges": _whole("t" * 32)})
    assert [c["label"] for c in ran.get("calls", [])] == ["pre-review:" + "t" * 32], ran


_PRE_REVIEWED = {"kind": "pre-review", "range": "develop..tip9abcde", "tip": "tip9abcde", "ts": "t"}
_READS = {
    "review": (
        {**_BRANCH, "ledger": [_PRE_REVIEWED]},
        ["read:behaviour", "read:guards", "refute:1"],
        ["behaviour", "guards"],
    ),
    "re-review": (
        {
            **_BRANCH,
            "prior": [{"id": 1, "severity": "Important", "path": "a.py", "line": 1, "claim": "c"}],
            "ledger": [{**_PRE_REVIEWED, "kind": "review"}, _PRE_REVIEWED],
        },
        ["re-read", "refute:1"],
        ["re-review"],
    ),
}


@pytest.mark.parametrize("flow", sorted(_READS))
def test_a_read_returns_its_row_and_its_refutation_after_its_readers_and_skeptics(flow):
    args, labels, _ = _READS[flow]
    ran = _drive(flow, args, _READERS)
    assert "error" not in ran, ran
    assert [c["label"] for c in ran["calls"]] == labels, "every agent is a reader or a skeptic"
    assert not any("ledger" in c["prompt"] for c in ran["calls"]), "no reader is told of the ledger"
    out = ran["out"]
    assert out["row"] == {"kind": flow, "range": "develop..tip9abcde", "tip": "tip9abcde"} and "recorded" not in out
    assert out["refutation"].startswith("## Refutation\n") and "| REFUTED — r \\| why |" in out["refutation"]


def _driven(flow: str, branch: dict) -> dict:
    if flow == "pre-review":
        return _drive_pre_review(branch)
    ledger = [{**entry, "tip": branch["tip"]} for entry in _READS[flow][0]["ledger"]]
    return _drive(flow, {**_READS[flow][0], **branch, "ledger": ledger}, _READERS)


@pytest.mark.parametrize("flow", ["pre-review", *sorted(_READS)])
def test_no_read_dispatches_an_agent_that_appends_its_row(flow):
    ran = _driven(flow, _BRANCH)
    assert "error" not in ran and ran["calls"], ran
    assert not [c["label"] for c in ran["calls"] if "review-ledger.py append" in c["prompt"]], "the controller runs it"
    assert len([line for line in ran["logs"] if line.startswith("ROW: not appended by this read")]) == 1, ran["logs"]


@pytest.mark.parametrize("flow", ["pre-review", *sorted(_READS)])
def test_a_reader_sent_to_a_messages_probe_verdicts_is_sent_to_its_report_directorys_probes_file_too(flow):
    given = "/elsewhere/reads/y"
    ran = _driven(flow, {**_BRANCH, "reportDir": given})
    assert "error" not in ran, ran
    readers = [c for c in ran["calls"] if not c["label"].startswith("refute:")]
    assert readers, ran["calls"]
    beside = rf"(?: in the (?:fix )?range records, and every one| or) {re.escape(given)}/probes\.md records "
    for call in readers:
        _, *sent = call["prompt"].split("verdict a message")
        assert sent, f"{call['label']} is sent to no message's probe verdicts"
        assert all(re.match(beside, after) for after in sent), f"{call['label']}: {[after[:120] for after in sent]}"
        assert "(an absent file is no verdict, and no finding)" in call["prompt"], call["label"]


@pytest.mark.parametrize("flow", ["pre-review", *sorted(_READS)])
def test_the_append_command_a_read_returns_is_taken_by_review_ledger_as_pasted(flow, tmp_path):
    """Run as returned, `uv run python` standing for this interpreter, after the one write the controller makes."""
    tip = "abcdef0123"
    out = _driven(flow, {**_BRANCH, "range": f"develop..{tip}", "tip": tip, "reportDir": str(tmp_path)})["out"]
    command = shlex.split(out["append"])
    assert command[:4] == ["uv", "run", "python", "infra/scripts/review-ledger.py"], out["append"]
    reports = [] if flow == "pre-review" else [tmp_path / f"{name}-{tip}.md" for name in _READS[flow][2]]
    if flow == "pre-review":
        assert "refutationPath" not in out and "refutation" not in out
    else:
        assert out["refutationPath"] == str(tmp_path / f"refutation-{tip}.md")
        pathlib.Path(out["refutationPath"]).write_text(out["refutation"])
    for report in reports:
        report.write_text("## Verdict\n")
    done = subprocess.run([sys.executable, *command[3:]], cwd=_ROOT, capture_output=True, text=True)
    assert (done.returncode, done.stdout, done.stderr) == (0, "", ""), done
    [row] = [json.loads(line) for line in (tmp_path / "ledger.jsonl").read_text().splitlines()]
    assert {k: row[k] for k in ("kind", "range", "tip")} == out["row"], "the row appended is the row the read returns"
    for report in reports:
        assert report.read_text() == "## Verdict\n\n" + out["refutation"] + "\n", report


@pytest.mark.parametrize("flow", sorted(_READS))
def test_a_read_runs_on_opus_unless_a_caller_names_fable_and_any_other_is_refused(flow):
    args, labels, _ = _READS[flow]
    for given, ran_on in (({}, "opus"), ({"model": "opus"}, "opus"), ({"model": "fable"}, "fable")):
        ran = _drive(flow, {**args, **given}, _READERS)
        assert [(c["label"], c["model"]) for c in ran.get("calls", [])] == [(label, ran_on) for label in labels], ran
    ran = _drive(flow, {**args, "model": "sonnet"}, _READERS)
    assert "model?: opus or fable" in ran.get("error", "") and ran["calls"] == [], ran


_LINES = (_ROOT / ".claude" / "skills" / "zcrypto-plan-review" / "references" / "standing-lines.md").read_text().strip()
_CUT = _LINES.rsplit("\n- ", 1)[0]


def _launched(flow: str) -> dict:
    return _BRANCH if flow == "pre-review" else _READS[flow][0]


@pytest.mark.parametrize("flow", ["pre-review", *sorted(_READS)])
def test_every_agent_of_a_read_is_handed_the_standing_lines_whole(flow):
    assert _BRANCH["standing"] == {"text": _LINES, "units": len(_LINES.encode("utf-16-le")) // 2}
    fanned = {"ranges": _SLICES} if flow == "pre-review" else {}
    ran = _drive(flow, {**_launched(flow), **fanned}, _GRADERS if flow == "pre-review" else _READERS)
    labels = ["pre-review:head", "pre-review:tail"] if flow == "pre-review" else _READS[flow][1]
    assert "error" not in ran and [c["label"] for c in ran["calls"]] == labels, ran
    for call in ran["calls"]:
        assert call["prompt"].count(f"\n\n{_LINES}\n\n") == 1, f"{call['label']} was not handed the lines whole, once"
        assert 0 < call["prompt"].find("The standing lines below this paragraph bind you") < call["prompt"].find(_LINES)


@pytest.mark.parametrize("flow", ["pre-review", *sorted(_READS)])
@pytest.mark.parametrize(
    "standing",
    [
        {},
        {"standing": None},
        {"standing": ".claude/skills/zcrypto-plan-review/references/standing-lines.md"},
        {"standing": _LINES},
        {"standing": {"text": _LINES}},
        {"standing": {"text": _CUT, "units": _BRANCH["standing"]["units"]}},
        {"standing": {"text": "Read the standing lines first.", "units": 30}},
    ],
    ids=["left out", "null", "the file's path", "the text alone", "no length", "a bullet cut", "a pointer"],
)
def test_a_read_launched_without_the_standing_lines_whole_is_refused_before_any_agent(flow, standing):
    assert _CUT != _LINES and _LINES.startswith(_CUT) and len("Read the standing lines first.") == 30
    args = {k: v for k, v in _launched(flow).items() if k != "standing"} | standing
    ran = _drive(flow, args, _GRADERS if flow == "pre-review" else _READERS)
    assert ran.get("error", "").startswith("refused before any agent: `standing` is not the standing lines whole"), ran
    assert "`uv run python infra/scripts/launch-read.py args` prints" in ran["error"] and ran["calls"] == []


@pytest.mark.parametrize("flow", sorted(_READS))
@pytest.mark.parametrize(
    "ledger", [{}, {"ledger": None}, {"ledger": {"entries": []}}], ids=["left out", "null", "the agent's shape"]
)
def test_a_read_given_no_ledger_array_refuses_before_any_agent(flow, ledger):
    args = {k: v for k, v in _READS[flow][0].items() if k != "ledger"} | ledger
    ran = _drive(flow, args, _READERS)
    assert ran.get("error", "").startswith(f"{flow} refuses tip9abcde: `ledger` is not the array"), ran
    assert "review-ledger.py read /r/.tmp/reads/x --tip tip9abcde" in ran["error"] and ran["calls"] == []
