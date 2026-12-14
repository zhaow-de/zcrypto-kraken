"""guidance-guard.py: a commit that grows the always-loaded guidance says so by the exact byte count, a branch's commits are each one kind, and `bullets()` reads a page's list items."""

from __future__ import annotations

import importlib.util
import pathlib
import re
import subprocess
import sys

_ROOT = pathlib.Path(__file__).resolve().parents[1]
_SCRIPT = _ROOT / "infra" / "scripts" / "guidance-guard.py"


def _load(path: pathlib.Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


guard = _load(_SCRIPT, "guidance_guard")

RULE = ".claude/rules/fleet-deploys.md"
SKILL = ".claude/skills/open-pr/SKILL.md"
LINE = "- Never wrap `converge.sh` in `timeout` — the confirm reads the tty.\n"
OTHER = "- A schema-widening deploy converges every reader before the writer.\n"


def _skill(description: str, body: str = "\n# open-pr\n\nSteps.\n", extra: str = "disable-model-invocation: false") -> str:
    return f"---\nname: open-pr\ndescription: {description}\n{extra}\n---\n{body}"


def _growth(n: int, reason: str = "a test") -> str:
    return f"x\n\nAmbient grows by {n} bytes: {reason}\n"


# --- the growth arm ---------------------------------------------------------------------------


def test_growth_stated_by_its_exact_count_passes():
    n = len(OTHER.encode())
    assert guard.evaluate({RULE: LINE}, {RULE: LINE + OTHER}, _growth(n, "the owner kept it by name")) == []


def test_growth_without_the_line_is_refused_and_names_the_skill():
    fails = guard.evaluate({RULE: LINE}, {RULE: LINE + OTHER}, "claude(rules): one line\n")
    assert len(fails) == 1 and f"grows by {len(OTHER.encode())} bytes" in fails[0] and fails[0].endswith(guard.SKILL)


def test_growth_stated_by_the_wrong_count_is_refused():
    fails = guard.evaluate({RULE: LINE}, {RULE: LINE + OTHER}, _growth(1, "a guess"))
    assert len(fails) == 1 and "says the ambient grows by 1 bytes" in fails[0] and fails[0].endswith(guard.SKILL)


def test_a_shrink_needs_no_line_and_a_line_on_a_shrink_is_refused():
    assert guard.evaluate({RULE: LINE + OTHER}, {RULE: LINE}, "claude(rules): one fewer\n") == []
    fails = guard.evaluate({RULE: LINE + OTHER}, {RULE: LINE}, _growth(5, "stale"))
    assert len(fails) == 1 and "change it by -" in fails[0] and fails[0].endswith(guard.SKILL)


def test_two_growth_lines_are_refused():
    n = len(OTHER.encode())
    fails = guard.evaluate({RULE: LINE}, {RULE: LINE + OTHER}, _growth(n) + f"Ambient grows by {n} bytes: again\n")
    assert len(fails) == 1 and fails[0].startswith("two `Ambient grows by` lines")


def test_an_amend_basis_is_named_in_the_refusal():
    fails = guard.evaluate({RULE: LINE}, {RULE: LINE + OTHER}, "x\n", against=" against HEAD~1, the amended commit's parent")
    assert len(fails) == 1 and "against HEAD~1, the amended commit's parent" in fails[0]


def test_a_moved_line_is_a_trade_not_a_growth():
    before = {"CLAUDE.md": LINE + OTHER, RULE: ""}
    after = {"CLAUDE.md": LINE, RULE: OTHER}
    assert guard.evaluate(before, after, "claude(rules): the line moves\n") == []


def test_a_skill_description_is_ambient_and_its_body_and_other_keys_are_not():
    short, longer = _skill("Use when opening a PR."), _skill("Use when opening a PR, or editing a PR title or body.")
    fails = guard.evaluate({SKILL: short}, {SKILL: longer}, "claude(skills): wider trigger\n")
    grown = len(longer.encode()) - len(short.encode())
    assert len(fails) == 1 and f"grows by {grown} bytes" in fails[0]
    grown_body = _skill("Use when opening a PR.", body="\n# open-pr\n\nSteps, and many more steps than before.\n")
    assert guard.evaluate({SKILL: short}, {SKILL: grown_body}, "claude(skills): a longer body\n") == []
    other_key = _skill("Use when opening a PR.", extra="disable-model-invocation: false\nmodel: claude-opus-5")
    assert guard.evaluate({SKILL: short}, {SKILL: other_key}, "claude(skills): another frontmatter key\n") == []


def test_a_skill_the_harness_lists_to_no_session_is_not_ambient():
    listed = _skill("Use when opening a PR.")
    unlisted = _skill("Use when opening a PR.", extra="disable-model-invocation: true")
    spaced = _skill("Use when opening a PR.", extra="disable-model-invocation:   true  ")
    in_body = _skill("Use when opening a PR.", body="\ndisable-model-invocation: true\n")
    in_description = _skill("Use when opening a PR.\n  disable-model-invocation: true")
    assert guard.ambient_bytes(SKILL, listed) == len("name: open-pr\ndescription: Use when opening a PR.\n".encode())
    assert guard.ambient_bytes(SKILL, unlisted) == guard.ambient_bytes(SKILL, spaced) == 0
    assert guard.ambient_bytes(SKILL, in_body) == guard.ambient_bytes(SKILL, listed)
    assert guard.ambient_bytes(SKILL, in_description) > guard.ambient_bytes(SKILL, listed)
    longer = _skill("Use when opening a PR, or editing a PR title or body.", extra="disable-model-invocation: true")
    assert guard.evaluate({SKILL: unlisted}, {SKILL: longer}, "claude(skills): an unlisted skill's wider trigger\n") == []
    fails = guard.evaluate({SKILL: unlisted}, {SKILL: listed}, "claude(skills): the skill is listed\n")
    assert len(fails) == 1 and f"grows by {guard.ambient_bytes(SKILL, listed)} bytes" in fails[0]


def test_a_blank_line_inside_a_folded_description_does_not_end_the_count():
    one = "---\nname: s\ndescription: >\n  First paragraph.\n---\n"
    two = "---\nname: s\ndescription: >\n  First paragraph.\n\n  Second paragraph, loaded with the first.\n---\n"
    assert guard.ambient_bytes(SKILL, two) - guard.ambient_bytes(SKILL, one) == len(
        "\n  Second paragraph, loaded with the first.\n".encode()
    )


def test_a_folded_description_is_counted_whole():
    """A `description: >` block is what the harness loads; the header line alone would register the change as a shrink."""
    flat = _skill("Use when opening a PR, or editing a PR title or body, or aggregating trailers.")
    folded = (
        "---\nname: open-pr\ndescription: >\n  Use when opening a PR, or editing a PR title or body,\n"
        "  or aggregating trailers, and much more than the flat line said.\ndisable-model-invocation: false\n---\n\n# open-pr\n"
    )
    assert guard.ambient_bytes(SKILL, folded) > guard.ambient_bytes(SKILL, flat)
    fails = guard.evaluate({SKILL: flat}, {SKILL: folded}, "claude(skills): folded\n")
    assert len(fails) == 1 and "grows by" in fails[0]


WORKFLOW = ".claude/workflows/review.js"


def _workflow(description: str, when: str = "Before a push.", body: str = "\nphase('Read')\nreturn 1\n") -> str:
    return f"export const meta = {{\n  name: 'review',\n  description: '{description}',\n  whenToUse: '{when}',\n  phases: [{{ title: 'Read' }}],\n}}\n{body}"


def test_a_workflow_s_listed_text_is_ambient_and_its_body_is_not():
    """The harness lists a saved workflow by name, description and whenToUse, the way it lists a skill's description."""
    short, longer = _workflow("Review a range."), _workflow("Review a range with two lenses and two skeptics.")
    grown = len(longer.encode()) - len(short.encode())
    fails = guard.evaluate({WORKFLOW: short}, {WORKFLOW: longer}, "claude(workflows): wider\n")
    assert len(fails) == 1 and f"grows by {grown} bytes" in fails[0]
    grown_body = _workflow("Review a range.", body="\nphase('Read')\nconst x = 1\nreturn x\n")
    assert guard.evaluate({WORKFLOW: short}, {WORKFLOW: grown_body}, "claude(workflows): a longer body\n") == []
    assert guard.ambient_bytes(WORKFLOW, short) == sum(len(v.encode()) + 1 for v in ("review", "Review a range.", "Before a push."))
    escapes = "export const meta = {\n  name: 'x',\n  description: 'caf\\u00e9 \\x41 it\\'s\\n',\n}\n"
    assert guard.ambient_bytes(WORKFLOW, escapes) == len("x".encode()) + 1 + len("café A it's\n".encode()) + 1


def test_a_meta_the_guard_cannot_read_is_refused_not_guessed_at():
    """One shape is read, the authoring reference's own; a workflow written another way is refused at commit and by --ambient-bytes."""
    refusals = {
        "one line": "export const meta = { name: 'x', description: 'd', whenToUse: 'w' }\nreturn 1\n",
        "double quotes": 'export const meta = {\n  name: "x",\n  description: "d",\n}\nreturn 1\n',
        "whenToUse in back quotes": "export const meta = {\n  name: 'x',\n  description: 'd',\n  whenToUse: `w`,\n}\nreturn 1\n",
        "no description": "export const meta = {\n  name: 'x',\n}\nreturn 1\n",
        "a brace escape": "export const meta = {\n  name: 'x',\n  description: 'caf\\u{e9}',\n}\nreturn 1\n",
        "meta not first": "// a comment\nexport const meta = {\n  name: 'x',\n  description: 'd',\n}\nreturn 1\n",
    }
    for shape, text in refusals.items():
        fails = guard.evaluate({}, {WORKFLOW: text}, "claude(workflows): x\n")
        assert len(fails) == 1 and fails[0].startswith(WORKFLOW + ": ") and fails[0].endswith(guard.SKILL), (shape, fails)


def test_deleting_or_reshaping_a_workflow_is_a_change_the_guard_measures_not_refuses():
    """The fourth re-review's Critical: the deletion side read as an empty file and was refused; a basis in another shape counts as nothing."""
    canonical = _workflow("Review a range.")
    assert guard.evaluate({WORKFLOW: canonical}, {}, "claude(workflows): drop it\n") == []
    old_shape = "export const meta = { name: 'review', description: 'Review a range.', whenToUse: 'Before a push.' }\nreturn 1\n"
    assert guard.evaluate({WORKFLOW: old_shape}, {}, "claude(workflows): drop the odd one\n") == []
    n = guard.ambient_bytes(WORKFLOW, canonical)
    assert (
        guard.evaluate(
            {WORKFLOW: old_shape},
            {WORKFLOW: canonical},
            f"claude(workflows): reshape\n\nAmbient grows by {n} bytes: the whole listed text, the basis unreadable\n",
        )
        == []
    )


def test_the_brace_must_be_alone_and_a_trailing_comment_is_allowed_on_a_field():
    commented = (
        "export const meta = {\n  name: 'x',\n  description: 'd',   // one-line, shown in the permission dialog\n}\nreturn 1\n"
    )
    assert guard.ambient_bytes(WORKFLOW, commented) == len("x".encode()) + 1 + len("d".encode()) + 1
    trailing = "export const meta = {\n  name: 'x',\n  description: 'd',\n} // not alone\nreturn 1\n"
    fails = guard.evaluate({}, {WORKFLOW: trailing}, "claude(workflows): x\n")
    assert len(fails) == 1 and "not alone on its own line" in fails[0], fails
    deeper = "export const meta = {\n  name: 'x',\n  description: 'd',\n} // not alone\nconst OPTS = {\n  whenToUse: 'from the body',\n}\nreturn 1\n"
    fails = guard.evaluate({}, {WORKFLOW: deeper}, "claude(workflows): x\n")
    assert len(fails) == 1 and "not alone on its own line" in fails[0], fails
    literal_backslash = "export const meta = {\n  name: 'x',\n  description: 'a \\\\u{b',\n}\nreturn 1\n"
    assert guard.ambient_bytes(WORKFLOW, literal_backslash) == len("x".encode()) + 1 + len("a \\u{b".encode()) + 1


def test_a_description_below_the_meta_literal_is_not_counted():
    """The third re-review's finding: a schema's description after the literal must not be charged as ambient."""
    text = "export const meta = {\n  name: 'x',\n  description: 'd',\n}\nconst FINDING = {\n  type: 'object',\n  description: 'the finding in one sentence',\n}\nreturn 1\n"
    assert guard.ambient_bytes(WORKFLOW, text) == len("x".encode()) + 1 + len("d".encode()) + 1


def test_a_new_corpus_file_counts_whole_and_a_deleted_one_counts_as_a_shrink():
    fails = guard.evaluate({}, {".claude/rules/new.md": LINE}, "claude(rules): a new file\n")
    assert len(fails) == 1 and f"grows by {len(LINE.encode())} bytes" in fails[0]
    assert guard.evaluate({".claude/rules/old.md": LINE}, {}, "claude(rules): a file goes\n") == []


# --- the list-item reader --------------------------------------------------------------------


def test_a_nested_bullet_is_read_and_a_wrapped_bullet_is_one_block():
    assert guard.bullets(LINE + "  - a sub-bullet under it.\n") == [(1, LINE.rstrip("\n")), (2, "  - a sub-bullet under it.")]
    wrapped = "- A wrapped item whose first line ends here\n  and whose second line is indented.\n"
    assert guard.bullets(wrapped) == [(1, "- A wrapped item whose first line ends here and whose second line is indented.")]


def test_plus_and_numbered_items_are_read_and_a_fenced_block_is_not():
    assert guard.bullets("+ a plus.\n1. a number.\n2) a paren.\n") == [(1, "+ a plus."), (2, "1. a number."), (3, "2) a paren.")]
    fenced = "- An item above two fences.\n\n```bash\n- uv sync --only-group dev\n```\n\n~~~\n- in a tilde fence\n~~~\n"
    assert guard.bullets(fenced) == [(1, "- An item above two fences.")]


def test_a_fence_marker_inside_a_comment_hides_no_bullet_and_a_comment_is_not_the_bullet_s_text():
    """A stale command block commented out leaves an odd marker; deciding the fence state before
    blanking comments opens a block there, and every bullet below it goes unread. The second half is
    the same blanking seen from the bullet's own text: what an operator cannot see is not read."""
    page = "<!--\n```\nconverge.sh --tags nas\n-->\n\n" + LINE
    assert guard.bullets(page) == [(6, LINE.rstrip("\n"))]
    hidden = "- Never wrap `converge.sh` in `timeout`.<!-- hidden from the page -->\n"
    assert guard.bullets(hidden) == [(1, "- Never wrap `converge.sh` in `timeout`.")]


def test_a_steps_prose_under_its_own_command_block_is_still_the_step():
    """An indented fence belongs to the list item it sits in -- the shape every runbook step with a command has -- so the prose under the block is read; a fence at the margin ends the item."""
    page = (
        "1. A step with a block:\n   ```bash\n   grep -c only /dev/null\n   ```\n   An empty result is never a zero.\n"
        "2. A second step:\n   ```bash\n   true\n   ```\n   Its prose under the block.\n\n"
        "- A bullet, then a fence at the margin:\n```bash\nalways\n```\nA paragraph that only looks like a continuation.\n"
    )
    assert guard.bullets(page) == [
        (1, "1. A step with a block: An empty result is never a zero."),
        (6, "2. A second step: Its prose under the block."),
        (12, "- A bullet, then a fence at the margin:"),
    ]


# --- what a commit is judged on ----------------------------------------------------------------


def test_a_page_outside_the_ambient_set_is_not_judged_and_a_bullet_s_wording_refuses_nothing():
    page = "infra/runbooks/nas.md"
    paths = [RULE, SKILL, "docs/reference/fleet-pins.md", "docs/reference/fleet.md", page, "infra/runbooks/README.md", "cli/x.py"]
    assert guard._judged(paths) == [RULE, SKILL]
    assert guard.ambient_bytes(page, LINE) == 0
    assert guard.evaluate({}, {page: LINE}, "x\n") == []
    assert guard.evaluate({RULE: LINE}, {RULE: LINE}, "x\n") == []


# --- the script, in a repository of its own ---------------------------------------------------


def _git(repo: pathlib.Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True)


def _repo(tmp_path: pathlib.Path) -> pathlib.Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "develop")
    _git(repo, "config", "user.email", "guard@test")
    _git(repo, "config", "user.name", "guard")
    _git(repo, "config", "commit.gpgsign", "false")
    (repo / "CLAUDE.md").write_text("# CLAUDE.md\n\n" + OTHER)
    (repo / ".claude" / "rules").mkdir(parents=True)
    (repo / ".claude" / "rules" / "fleet-deploys.md").write_text("# Fleet\n\n" + LINE)
    (repo / ".claude" / "skills" / "open-pr").mkdir(parents=True)
    (repo / SKILL).write_text(_skill("Use when opening a PR."))
    (repo / "README.md").write_text("# readme\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "init")
    return repo


def _run(repo: pathlib.Path, message: str, *args: str) -> subprocess.CompletedProcess[str]:
    (repo / "MSG").write_text(message)
    return subprocess.run([sys.executable, str(_SCRIPT), *(args or ("MSG",))], cwd=repo, capture_output=True, text=True)


def _grow_claude_md(repo: pathlib.Path, line: str = LINE) -> int:
    path = repo / "CLAUDE.md"
    path.write_text(path.read_text() + line)
    _git(repo, "add", "CLAUDE.md")
    return len(line.encode())


def test_the_script_refuses_growth_and_passes_with_the_line(tmp_path):
    repo = _repo(tmp_path)
    n = _grow_claude_md(repo)
    refused = _run(repo, "claude(rules): grow\n")
    assert refused.returncode == 1 and f"grows by {n} bytes" in refused.stdout, refused.stdout + refused.stderr
    passed = _run(repo, f"claude(rules): grow\n\nAmbient grows by {n} bytes: a test\n")
    assert passed.returncode == 0, passed.stdout + passed.stderr


def test_the_script_skips_a_merge_in_progress_from_the_checkout_and_from_a_worktree(tmp_path):
    repo = _repo(tmp_path)
    _git(repo, "checkout", "-q", "-b", "other")
    n = _grow_claude_md(repo)
    _git(repo, "commit", "-q", "-m", f"claude(rules): grow\n\nAmbient grows by {n} bytes: on other\n")
    _git(repo, "checkout", "-q", "develop")
    _git(repo, "merge", "--no-commit", "--no-ff", "-q", "other")
    assert _run(repo, "Merge branch 'other'\n").returncode == 0
    _git(repo, "merge", "--abort")
    wt = tmp_path / "wt"
    _git(repo, "worktree", "add", "-q", "-b", "in-wt", str(wt), "develop")
    assert (wt / ".git").is_file()
    _git(wt, "merge", "--no-commit", "--no-ff", "-q", "other")
    done = _run(wt, "Merge branch 'other'\n")
    assert done.returncode == 0, done.stdout + done.stderr
    _git(wt, "merge", "--abort")


def test_the_script_measures_an_amend_against_the_parent(tmp_path):
    """An amend keeps its subject; the resulting commit's growth is the whole of it, not the increment staged on top."""
    repo = _repo(tmp_path)
    n1 = _grow_claude_md(repo)
    message = f"claude(rules): grow\n\nAmbient grows by {n1} bytes: first\n"
    _git(repo, "commit", "-q", "-m", message)
    n2 = _grow_claude_md(repo, OTHER)
    refused = _run(repo, message)
    assert refused.returncode == 1 and f"grow it by {n1 + n2} against HEAD~1" in refused.stdout, refused.stdout + refused.stderr
    passed = _run(repo, f"claude(rules): grow\n\nAmbient grows by {n1 + n2} bytes: first and second\n")
    assert passed.returncode == 0, passed.stdout + passed.stderr
    renamed = _run(repo, f"claude(rules): a new subject\n\nAmbient grows by {n2} bytes: measured against HEAD\n")
    assert renamed.returncode == 0, renamed.stdout + renamed.stderr


def test_an_amend_sees_every_file_the_whole_commit_changes(tmp_path):
    """The second file was changed by the original commit, not by the amend; against the parent it still counts."""
    repo = _repo(tmp_path)
    n1 = _grow_claude_md(repo)
    message = f"claude(rules): grow\n\nAmbient grows by {n1} bytes: first\n"
    _git(repo, "commit", "-q", "-m", message)
    rule = repo / ".claude" / "rules" / "fleet-deploys.md"
    rule.write_text(rule.read_text() + OTHER)
    _git(repo, "add", str(rule))
    n2 = len(OTHER.encode())
    refused = _run(repo, message)
    assert refused.returncode == 1 and f"grow it by {n1 + n2} against HEAD~1" in refused.stdout, refused.stdout + refused.stderr
    assert _run(repo, f"claude(rules): grow\n\nAmbient grows by {n1 + n2} bytes: both\n").returncode == 0


def test_a_message_only_amend_is_judged_against_the_parent(tmp_path):
    repo = _repo(tmp_path)
    n1 = _grow_claude_md(repo)
    message = f"claude(rules): grow\n\nAmbient grows by {n1} bytes: first\n"
    _git(repo, "commit", "-q", "-m", message)
    assert _run(repo, message).returncode == 0
    dropped = _run(repo, "claude(rules): grow\n\nthe line, dropped in the amend\n")
    assert dropped.returncode == 1 and "does not say so" in dropped.stdout, dropped.stdout + dropped.stderr


def test_a_wrapped_subject_is_read_the_way_git_renders_it(tmp_path):
    repo = _repo(tmp_path)
    n1 = _grow_claude_md(repo)
    message = f"claude(rules): grow a line that\nwraps onto a second\n\nAmbient grows by {n1} bytes: first\n"
    (repo / "M").write_text(message)
    _git(repo, "commit", "-q", "-F", str(repo / "M"))
    n2 = _grow_claude_md(repo, OTHER)
    refused = _run(repo, message)
    assert refused.returncode == 1 and f"grow it by {n1 + n2} against HEAD~1" in refused.stdout, refused.stdout + refused.stderr


def test_the_script_reads_nothing_below_the_scissors_or_in_comments(tmp_path):
    repo = _repo(tmp_path)
    n = _grow_claude_md(repo)
    below = f"claude(rules): grow\n# Ambient grows by {n} bytes: a comment\n{guard.SCISSORS}\nAmbient grows by {n} bytes: below the scissors\n"
    refused = _run(repo, below)
    assert refused.returncode == 1 and "does not say so" in refused.stdout, refused.stdout + refused.stderr


def test_the_script_judges_only_a_commit_that_stages_an_ambient_file(tmp_path):
    repo = _repo(tmp_path)
    (repo / "README.md").write_text("# readme, longer\n")
    _git(repo, "add", "README.md")
    assert _run(repo, "docs: readme\n\nAmbient grows by 99 bytes: a line the guard never reads\n").returncode == 0


def test_a_repository_s_first_commit_is_judged_against_the_empty_tree(tmp_path):
    repo = tmp_path / "fresh"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "develop")
    (repo / "CLAUDE.md").write_text("# CLAUDE.md\n\n" + OTHER)
    _git(repo, "add", "CLAUDE.md")
    n = len(("# CLAUDE.md\n\n" + OTHER).encode())
    refused = _run(repo, "claude(rules): the first\n")
    assert refused.returncode == 1 and f"grows by {n} bytes" in refused.stdout, refused.stdout + refused.stderr
    assert _run(repo, f"claude(rules): the first\n\nAmbient grows by {n} bytes: born\n").returncode == 0


def test_the_range_mode_judges_every_commit_against_its_parent_and_skips_merges(tmp_path):
    """A rewrite that lost a line lands unrefused by the hook; the range mode is where it is caught."""
    repo = _repo(tmp_path)
    base = _git(repo, "rev-parse", "HEAD").stdout.strip()
    n1 = _grow_claude_md(repo)
    _git(repo, "commit", "-q", "-m", f"claude(rules): first\n\nAmbient grows by {n1} bytes: stated\n")
    rule = repo / ".claude" / "rules" / "fleet-deploys.md"
    rule.write_text(rule.read_text() + OTHER)
    _git(repo, "add", str(rule))
    _git(repo, "commit", "-q", "-m", "claude(rules): second, its line lost in a rebase\n")
    lost = _git(repo, "rev-parse", "--short=8", "HEAD").stdout.strip()
    refused = _run(repo, "", "--range", f"{base}..HEAD")
    assert refused.returncode == 1 and refused.stdout.count("\n  - ") == 1 and f"{lost} claude(rules): second" in refused.stdout, (
        refused.stdout + refused.stderr
    )
    _git(
        repo,
        "commit",
        "-q",
        "--amend",
        "-m",
        f"claude(rules): second, its line restored\n\nAmbient grows by {len(OTHER.encode())} bytes: restored\n",
    )
    passed = _run(repo, "", "--range", f"{base}..HEAD")
    assert passed.returncode == 0 and "every commit" in passed.stdout, passed.stdout + passed.stderr
    _git(repo, "checkout", "-q", "-b", "side", base)
    (repo / "README.md").write_text("# readme, on side\n")
    _git(repo, "commit", "-q", "-am", "docs: side")
    _git(repo, "checkout", "-q", "develop")
    _git(repo, "merge", "-q", "--no-ff", "--no-edit", "side")
    assert _run(repo, "", "--range", f"{base}..HEAD").returncode == 0
    verbatim = f"claude(rules): stored verbatim\n\n{guard.SCISSORS}\nAmbient grows by 5 bytes: below the scissors, stored\n"
    (repo / "M").write_text(verbatim)
    (repo / "CLAUDE.md").write_text((repo / "CLAUDE.md").read_text() + "- five\n")
    _git(repo, "add", "CLAUDE.md")
    _git(repo, "commit", "-q", "--cleanup=verbatim", "-F", str(repo / "M"))
    stored = _run(repo, "", "--range", f"{base}..HEAD")
    assert stored.returncode == 1 and "does not say so" in stored.stdout, stored.stdout + stored.stderr
    three_dot = _run(repo, "", "--range", f"{base}...HEAD")
    assert three_dot.returncode == 2 and "usage" in three_dot.stderr, three_dot.stdout + three_dot.stderr
    retired = _run(repo, "", "--uncounted")
    assert retired.returncode == 2 and "usage" in retired.stderr, retired.stdout + retired.stderr


def test_the_ambient_bytes_subcommand_refuses_a_tree_with_an_unreadable_workflow(tmp_path):
    repo = _repo(tmp_path)
    (repo / ".claude" / "workflows").mkdir()
    (repo / ".claude" / "workflows" / "odd.js").write_text("export const meta = { name: 'x', description: 'd' }\nreturn 1\n")
    done = _run(repo, "", "--ambient-bytes")
    assert done.returncode == 2 and "cannot measure" in done.stderr and "odd.js" in done.stderr, done.stdout + done.stderr


def test_the_ambient_bytes_subcommand_is_the_function_over_the_tree(tmp_path):
    repo = _repo(tmp_path)
    done = _run(repo, "", "--ambient-bytes")
    expected = sum(guard.ambient_bytes(p, (repo / p).read_text()) for p in ("CLAUDE.md", ".claude/rules/fleet-deploys.md", SKILL))
    assert done.returncode == 0 and done.stdout.strip() == str(expected), done.stdout + done.stderr
    here = subprocess.run([sys.executable, str(_SCRIPT), "--ambient-bytes"], cwd=_ROOT, capture_output=True, text=True)
    assert here.returncode == 0 and here.stdout.strip() == str(guard.tree_ambient_bytes(_ROOT))


def test_the_range_mode_refuses_a_commit_that_mixes_kinds(tmp_path):
    """An amend stages one kind while the commit keeps the other; the staged-kind hook sees the index alone."""
    repo = _repo(tmp_path)
    base = _git(repo, "rev-parse", "HEAD").stdout.strip()
    (repo / ".claude" / "fixture.txt").write_text("x\n")
    _git(repo, "add", ".claude/fixture.txt")
    _git(repo, "commit", "-q", "-m", "claude(fixture): one kind")
    (repo / "README.md").write_text("# readme, amended in\n")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-q", "--amend", "--no-edit")
    mixed = _git(repo, "rev-parse", "--short=8", "HEAD").stdout.strip()
    refused = _run(repo, "", "--range", f"{base}..HEAD")
    assert refused.returncode == 1 and f"{mixed} claude(fixture): one kind: mixes claude-kind files" in refused.stdout, (
        refused.stdout + refused.stderr
    )
    (repo / ".claude" / "hooks").mkdir()
    (repo / ".claude" / "hooks" / "bash-guard.sh").write_text("x\n")
    (repo / "cli.py").write_text("x\n")
    _git(repo, "add", ".claude/hooks/bash-guard.sh", "cli.py")
    _git(repo, "commit", "-q", "-m", "fix(hooks): a hook with its code")
    assert _run(repo, "", "--range", "HEAD~1..HEAD").returncode == 0
    (repo / ".claude" / "hooks" / "bash-guard.sh").write_text("y\n")
    (repo / ".claude" / "fixture.txt").write_text("y\n")
    _git(repo, "commit", "-q", "-am", "claude(fixture): a hook beside guidance")
    assert _run(repo, "", "--range", "HEAD~1..HEAD").returncode == 1


def test_the_range_mode_reads_the_kind_set_the_hook_reads():
    hook = (pathlib.Path(__file__).resolve().parents[1] / "infra" / "scripts" / "staged-kind-check.sh").read_text()
    pattern = re.search(r"^claude=\$\(grep -E '([^']+)' <<<\"\$staged\" \| grep -cvE '([^']+)' ", hook, re.M)
    assert pattern, "the hook no longer classifies with one grep -E pattern less one grep -v pattern"
    assert (guard.KIND.pattern, guard.NOT_KIND.pattern) == pattern.groups()
