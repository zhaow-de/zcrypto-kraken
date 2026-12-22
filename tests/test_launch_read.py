from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "infra" / "scripts"
SCRIPT = SCRIPTS / "launch-read.py"
LEDGER = SCRIPTS / "review-ledger.py"
REFERENCES = SCRIPTS.parents[1] / ".claude" / "skills" / "zcrypto-plan-review" / "references"


def _module():
    spec = importlib.util.spec_from_file_location("launch_read", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _standing() -> dict:
    text = (REFERENCES / "standing-lines.md").read_text(encoding="utf-8").strip()
    return {"text": text, "units": len(text.encode("utf-16-le")) // 2}


def _run(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, cwd=cwd)


def _git(repo: Path, *args: str) -> str:
    when = "2026-09-01T00:00:00Z"
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_AUTHOR_DATE": when}
    env |= {"GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid", "GIT_COMMITTER_DATE": when}
    done = subprocess.run(
        ["git", "-C", str(repo), "-c", "commit.gpgsign=false", *args], env=env, capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    for n in range(4):
        (root / "a.txt").write_text(f"{n}\n")
        _git(root, "add", "a.txt")
        _git(root, "commit", "-q", "-m", f"c{n}")
    _git(root, "branch", "develop")
    return root


@pytest.fixture
def shas(repo: Path) -> list[str]:
    return [_git(repo, "rev-parse", f"HEAD~{n}") for n in (3, 2, 1, 0)]


def _args(
    kind: str, repo: Path, *extra: str, base: str = "HEAD~3", tip: str = "HEAD", cwd: Path | None = None
) -> subprocess.CompletedProcess:
    report_dir = repo.parent / "reads"
    return _run("args", kind, "--repo", str(repo), "--base", base, "--tip", tip, "--report-dir", str(report_dir), *extra, cwd=cwd)


def _ok(done: subprocess.CompletedProcess) -> dict:
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _refused(done: subprocess.CompletedProcess, *names: str) -> None:
    assert done.returncode == 2, (done.returncode, done.stdout, done.stderr)
    assert done.stdout == ""
    for name in names:
        assert name in done.stderr, done.stderr


def _prior(repo: Path, *severities: str) -> str:
    path = repo.parent / "prior.json"
    rows = [{"id": n, "severity": s, "path": "a.txt", "line": 1, "claim": "one line"} for n, s in enumerate(severities, 1)]
    path.write_text(json.dumps(rows))
    return str(path)


def test_args_resolves_every_rev_to_its_full_sha(repo: Path, shas: list[str]):
    out = _ok(_args("pre-review", repo, base="HEAD~3", tip=shas[3][:7]))
    assert out == {
        "repo": str(repo.resolve()),
        "range": f"{shas[0]}..{shas[3]}",
        "tip": shas[3],
        "reportDir": str((repo.parent / "reads").resolve()),
        "model": "opus",
        "standing": _standing(),
    }


@pytest.mark.parametrize("end", ["base", "tip"])
def test_a_hand_extended_sha_is_refused_by_name(repo: Path, shas: list[str], end: str):
    full = shas[3] if end == "tip" else shas[0]
    extended = full[:7] + ("0" if full[7] != "0" else "1")
    _refused(_args("review", repo, **{end: extended}), repr(extended), "names no commit")


def test_review_takes_the_ledger_review_ledger_reads(repo: Path, shas: list[str]):
    reads = repo.parent / "reads"
    reads.mkdir()
    rows = [{"kind": "pre-review", "range": "a..b", "tip": shas[3][:7]}, {"kind": "pre-review", "range": "a..b", "tip": shas[2]}]
    (reads / "ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    expected = subprocess.run(
        [sys.executable, str(LEDGER), "read", str(reads), "--tip", shas[3], "--repo", str(repo)],
        capture_output=True,
        text=True,
        check=True,
    )
    ledger = json.loads(expected.stdout)
    assert [e["against"] for e in ledger] == [shas[3], shas[3]]
    out = _ok(_args("review", repo, tip="HEAD"))
    assert out["ledger"] == ledger
    assert list(out) == ["repo", "range", "tip", "reportDir", "ledger", "model", "standing"]


def test_re_review_carries_its_priors_and_the_ledger(repo: Path):
    out = _ok(
        _args("re-review", repo, "--prior", _prior(repo, "Critical", "Important"), "--reported", "#3 left", "--model", "fable")
    )
    assert [p["severity"] for p in out["prior"]] == ["Critical", "Important"]
    assert out["ledger"] == [] and out["reported"] == "#3 left" and out["model"] == "fable"


def test_re_review_carries_the_priors_it_leaves(repo: Path):
    out = _ok(_args("re-review", repo, "--prior", _prior(repo, "Important"), "--left", "#1 the owner's ruling keeps it"))
    assert out["left"] == "#1 the owner's ruling keeps it"


def test_pre_review_carries_its_worktree_resolved_absolute(repo: Path):
    out = _ok(_args("pre-review", repo, "--worktree", "wt", cwd=repo.parent))
    assert out["worktree"] == str((repo.parent / "wt").resolve())


def test_review_carries_the_lenses_its_file_holds(repo: Path):
    path = repo.parent / "lenses.json"
    lenses = [{"name": "docs", "brief": "Every runbook line the range changes, typed as written."}]
    path.write_text(json.dumps(lenses))
    assert _ok(_args("review", repo, "--lenses", str(path)))["lenses"] == lenses
    path.write_text(json.dumps(lenses[0]))
    _refused(_args("review", repo, "--lenses", str(path)), "not a JSON array of lens objects")
    path.write_text("[]")
    _refused(_args("review", repo, "--lenses", str(path)), "an empty array")


@pytest.mark.parametrize("kind", ["review", "re-review"])
def test_a_drive_over_400_characters_is_refused(repo: Path, kind: str):
    prior = ("--prior", _prior(repo, "Important")) if kind == "re-review" else ()
    assert _ok(_args(kind, repo, *prior, "--drive", "d" * 400))["drive"] == "d" * 400
    _refused(_args(kind, repo, *prior, "--drive", "d" * 401), "401 characters", "at most 400")


def test_the_drive_is_measured_in_utf16_units_as_the_workflow_counts_it(repo: Path):
    _refused(_args("review", repo, "--drive", "d" * 399 + "\U0001f600"), "401 characters")


@pytest.mark.parametrize("severity", ["Minor", "minor", None])
def test_a_prior_that_is_not_critical_or_important_is_refused(repo: Path, severity: str | None):
    _refused(_args("re-review", repo, "--prior", _prior(repo, "Critical", severity)), f"prior #2 is {severity}", "--reported")


@pytest.mark.parametrize(
    ("text", "says"),
    [(None, "not readable JSON"), ("[{", "not readable JSON"), ('{"id": 1}', "not a JSON array"), ("[1]", "not a JSON array")],
    ids=["missing", "not-json", "object", "array-of-numbers"],
)
def test_a_prior_file_that_is_not_an_array_of_findings_is_refused(repo: Path, text: str | None, says: str):
    path = repo.parent / "prior.json"
    if text is not None:
        path.write_text(text)
    _refused(_args("re-review", repo, "--prior", str(path)), says)


def test_a_ledger_line_that_is_not_json_is_refused(repo: Path):
    reads = repo.parent / "reads"
    reads.mkdir()
    (reads / "ledger.jsonl").write_text("nope\n")
    _refused(_args("review", repo), "ledger.jsonl:1 is not JSON")


def test_chained_ranges_pass_with_full_shas(repo: Path, shas: list[str]):
    out = _ok(_args("pre-review", repo, "--ranges", "one=HEAD~3..HEAD~2", f"two={shas[1][:9]}..HEAD", "--rulings", "r.md"))
    assert out["ranges"] == [{"label": "one", "range": f"{shas[0]}..{shas[1]}"}, {"label": "two", "range": f"{shas[1]}..{shas[3]}"}]
    assert out["rulings"] == "r.md"


@pytest.mark.parametrize(
    ("ranges", "says"),
    [
        (["one=HEAD~2..HEAD~1", "two=HEAD~1..HEAD"], "one opens at"),
        (["one=HEAD~3..HEAD~2", "two=HEAD~1..HEAD"], "two opens at"),
        (["one=HEAD~3..HEAD~1", "two=HEAD~2..HEAD"], "two opens at"),
        (["one=HEAD~3..HEAD~3", "two=HEAD~3..HEAD"], "one is empty"),
        (["one=HEAD~3..HEAD~2", "two=HEAD~2..HEAD~1"], "the last slice closes at"),
    ],
    ids=["opens-late", "gap", "overlap", "empty", "closes-short"],
)
def test_ranges_that_do_not_chain_from_base_to_tip_are_refused(repo: Path, ranges: list[str], says: str):
    _refused(_args("pre-review", repo, "--ranges", *ranges), "chain from --base to --tip", says)


@pytest.mark.parametrize(
    ("extra", "says"),
    [
        (["--ranges", "HEAD~3..HEAD"], "is not <label>=<base>..<tip>"),
        (["--ranges", "one=HEAD~3...HEAD"], "is not <label>=<base>..<tip>"),
        (["--ranges", "One=HEAD~3..HEAD"], "label 'One'"),
        (["--ranges=-one=HEAD~3..HEAD"], "label '-one'"),
        (["--ranges", "a" * 33 + "=HEAD~3..HEAD"], "is not 1 to 32"),
        (["--ranges", "one=HEAD~3..HEAD~1", "one=HEAD~1..HEAD"], "not unique"),
    ],
    ids=["no-label", "three-dots", "uppercase", "dash-first", "too-long", "repeated"],
)
def test_a_malformed_or_repeated_range_label_is_refused(repo: Path, extra: list[str], says: str):
    _refused(_args("pre-review", repo, *extra), says)


@pytest.mark.parametrize(
    ("kind", "extra", "says"),
    [
        ("pre-review", ("--drive", "x"), "pre-review takes no --drive"),
        ("pre-review", ("--reported", "x"), "pre-review takes no --reported"),
        ("review", ("--rulings", "x"), "review takes no --rulings"),
        ("review", ("--ranges", "one=HEAD~3..HEAD"), "review takes no --ranges"),
        ("review", ("--prior", "p.json"), "review takes no --prior"),
        ("re-review", ("--prior", "p.json", "--rulings", "x"), "re-review takes no --rulings"),
        ("pre-review", ("--left", "#1 x"), "pre-review takes no --left"),
        ("review", ("--left", "#1 x"), "review takes no --left"),
        ("review", ("--worktree", "wt"), "review takes no --worktree"),
        ("re-review", ("--prior", "p.json", "--worktree", "wt"), "re-review takes no --worktree"),
        ("pre-review", ("--lenses", "l.json"), "pre-review takes no --lenses"),
        ("re-review", ("--prior", "p.json", "--lenses", "l.json"), "re-review takes no --lenses"),
    ],
)
def test_a_flag_the_workflow_does_not_take_is_refused(repo: Path, kind: str, extra: tuple[str, ...], says: str):
    _refused(_args(kind, repo, *extra), says)


def test_pre_review_runs_on_opus_alone(repo: Path):
    assert _ok(_args("review", repo, "--model", "fable"))["model"] == "fable"
    _refused(_args("pre-review", repo, "--model", "fable"), "pre-review runs on opus, never fable")


def test_re_review_without_priors_is_refused(repo: Path):
    _refused(_args("re-review", repo), "re-review takes --prior")


@pytest.mark.parametrize("kind", ["pre-review", "review", "re-review"])
def test_args_carries_the_standing_lines_file_whole(repo: Path, kind: str):
    prior = ("--prior", _prior(repo, "Important")) if kind == "re-review" else ()
    standing = _ok(_args(kind, repo, *prior))["standing"]
    assert standing == _standing()
    assert standing["text"].startswith("## Standing lines\n") and standing["text"].count("\n- ") >= 2


def test_the_lines_are_measured_in_utf16_units_as_the_workflow_counts_them(repo: Path, tmp_path: Path, monkeypatch, capsys):
    module = _module()
    lines = tmp_path / "lines.md"
    lines.write_text("\n## Standing lines\n\n- One \U0001f600.\n\n", encoding="utf-8")
    monkeypatch.setattr(module, "STANDING_LINES", lines)
    argv = ["args", "pre-review", "--repo", str(repo), "--base", "HEAD~3", "--tip", "HEAD", "--report-dir", str(tmp_path / "reads")]
    assert module.run(argv) == 0
    text = "## Standing lines\n\n- One \U0001f600."
    assert json.loads(capsys.readouterr().out)["standing"] == {"text": text, "units": len(text) + 1}


@pytest.mark.parametrize("which", ["missing", "empty"])
def test_args_refuses_a_launch_with_no_standing_lines_to_carry(repo: Path, tmp_path: Path, monkeypatch, capsys, which: str):
    module = _module()
    lines = tmp_path / "lines.md"
    if which == "empty":
        lines.write_text(" \n")
    monkeypatch.setattr(module, "STANDING_LINES", lines)
    argv = ["args", "review", "--repo", str(repo), "--base", "HEAD~3", "--tip", "HEAD", "--report-dir", str(tmp_path / "reads")]
    assert module.run(argv) == 2
    said = capsys.readouterr()
    assert said.out == "" and f"the standing-lines file {lines} is " in said.err
    assert ("is empty" if which == "empty" else "is not readable") in said.err


def test_brief_appends_the_standing_lines_once(tmp_path: Path):
    brief, lines = tmp_path / "brief.md", tmp_path / "lines.md"
    brief.write_text("# Brief\n\nBuild the thing.")
    lines.write_text("## Standing lines\n\n- One.\n- Two.\n")
    for _ in range(2):
        done = _run("brief", str(brief), "--lines", str(lines))
        assert done.returncode == 0, done.stderr
        assert done.stdout == f"{brief.resolve()}\n"
        assert brief.read_text() == "# Brief\n\nBuild the thing.\n## Standing lines\n\n- One.\n- Two.\n"


@pytest.mark.parametrize("which", ["missing", "empty"])
def test_brief_refuses_a_lines_file_with_nothing_to_append(tmp_path: Path, which: str):
    brief, lines = tmp_path / "brief.md", tmp_path / "lines.md"
    brief.write_text("# Brief\n")
    if which == "empty":
        lines.write_text("\n")
    _refused(_run("brief", str(brief), "--lines", str(lines)), str(lines))
    assert brief.read_text() == "# Brief\n"


def test_brief_refuses_a_brief_it_cannot_read(tmp_path: Path):
    brief, lines = tmp_path / "brief.md", tmp_path / "lines.md"
    lines.write_text("- One.\n")
    _refused(_run("brief", str(brief), "--lines", str(lines)), f"the brief {brief} is not readable")
    assert not brief.exists()


def test_an_implementers_brief_takes_the_contract_then_the_lines_each_once(tmp_path: Path, monkeypatch, capsys):
    module = _module()
    brief, lines, contract = tmp_path / "brief.md", tmp_path / "lines.md", tmp_path / "contract.md"
    lines.write_text("## Standing lines\n\n- One.\n")
    contract.write_text("# Implementer contract\n\n- Commit.\n")
    monkeypatch.setattr(module, "CONTRACT", contract)
    both = "# Implementer contract\n\n- Commit.\n\n## Standing lines\n\n- One.\n"
    pasted = "# Brief\n\n# Implementer contract\n\n- Commit.\n"
    for start, end in (("# Brief\n", "# Brief\n" + both), (pasted, pasted + "## Standing lines\n\n- One.\n")):
        brief.write_text(start)
        for _ in range(2):
            assert module.run(["brief", str(brief), "--contract", "--lines", str(lines)]) == 0
            assert capsys.readouterr().out == f"{brief.resolve()}\n"
            assert brief.read_text() == end
    brief.write_text("# Brief\n")
    assert module.run(["brief", str(brief), "--lines", str(lines)]) == 0
    assert brief.read_text() == "# Brief\n## Standing lines\n\n- One.\n", "the contract rides only under --contract"


def test_an_implementers_brief_is_refused_without_a_contract_to_carry(tmp_path: Path, monkeypatch, capsys):
    module = _module()
    brief, lines, contract = tmp_path / "brief.md", tmp_path / "lines.md", tmp_path / "contract.md"
    brief.write_text("# Brief\n")
    lines.write_text("- One.\n")
    monkeypatch.setattr(module, "CONTRACT", contract)
    assert module.run(["brief", str(brief), "--contract", "--lines", str(lines)]) == 2
    assert f"the implementer-contract file {contract} is not readable" in capsys.readouterr().err
    assert brief.read_text() == "# Brief\n"


def test_the_contract_and_the_lines_a_brief_takes_are_the_skills_own_files():
    module = _module()
    assert (module.CONTRACT, module.STANDING_LINES) == (REFERENCES / "implementer-contract.md", REFERENCES / "standing-lines.md")
    assert module.CONTRACT.is_file() and module.STANDING_LINES.is_file()


def _branch_changing(repo: Path, *paths: str) -> str:
    _git(repo, "checkout", "-q", "-b", "work")
    for path in paths:
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text("x\n")
        _git(repo, "add", path)
    _git(repo, "commit", "-q", "-m", "work")
    return _git(repo, "rev-parse", "HEAD")


@pytest.mark.parametrize(
    ("paths", "branch", "owed"),
    [
        (("docs/reference/fleet-pins.md", "docs/reference/deploy-log.jsonl"), "docs/x-pins", "none"),
        (("docs/reference/fleet-pins.md", "docs/reference/fleet.md"), "docs/x-pins", "pre-review"),
        (("docs/research/notes.md",), "docs/notes", "pre-review"),
        (("docs/reference/trial-registry.jsonl",), "feat/trial", "pre-review review"),
        (("docs/research/notes.md", "docs/reference/trial-attempt-logs.txt"), "docs/notes", "pre-review review"),
        (("docs/research/notes.md", "infra/runbooks/engine.md"), "docs/notes", "pre-review review"),
        (("docs/research/notes.md", ".claude/skills/open-pr/SKILL.md"), "docs/notes", "pre-review review"),
        (("cli/x.py",), "feat/x", "pre-review review"),
        (("docs/reference/rung3/days.md",), "records/rung3-week-9", "none"),
        (("docs/reference/rung3/days.md",), "", "pre-review"),
        (("docs/reference/rung3/README.md",), "records/rung3-week-9", "pre-review"),
    ],
)
def test_the_reads_a_range_owes_follow_the_files_it_changes(repo, paths, branch, owed):
    tip = _branch_changing(repo, *paths)
    done = _run("reads", "--repo", str(repo), "--base", "main", "--tip", tip, "--branch", branch)
    assert (done.returncode, done.stdout.strip()) == (0, owed), done.stderr


def test_a_file_renamed_into_docs_is_judged_by_both_names(repo):
    _branch_changing(repo, "notes.md")
    (repo / "docs/research").mkdir(parents=True)
    _git(repo, "mv", "notes.md", "docs/research/notes.md")
    _git(repo, "commit", "-q", "-m", "moved")
    base = _git(repo, "rev-parse", "HEAD~1")
    done = _run("reads", "--repo", str(repo), "--base", base, "--tip", "HEAD")
    assert (done.returncode, done.stdout.strip()) == (0, "pre-review review"), done.stderr


def test_a_range_that_changes_no_file_is_refused(repo):
    done = _run("reads", "--repo", str(repo), "--base", "HEAD", "--tip", "HEAD")
    assert done.returncode == 2 and "changes no file" in done.stderr


FABLE = ".claude/rules/fleet-deploys.md"
REASON = "the Fable quota is spent until Monday"
FLOOR = "the floor there is Claude Fable"


def _read(kind: str, repo: Path, *extra: str, base: str = "develop") -> subprocess.CompletedProcess:
    prior = ("--prior", _prior(repo, "Important")) if kind == "re-review" else ()
    return _args(kind, repo, *prior, *extra, base=base)


def _commit(repo: Path, path: str) -> None:
    (repo / path).parent.mkdir(parents=True, exist_ok=True)
    (repo / path).write_text("y\n")
    _git(repo, "add", path)
    _git(repo, "commit", "-q", "-m", path)


@pytest.mark.parametrize("kind", ["review", "re-review"])
def test_an_opus_read_of_a_branch_touching_a_fable_path_is_refused_with_both_remedies(repo: Path, kind: str):
    _branch_changing(repo, "docs/notes.md", "CLAUDE.md", FABLE)
    assert _ok(_args("pre-review", repo, base="develop"))["model"] == "opus"
    _refused(
        _read(kind, repo),
        f"{kind} on opus, and the branch touches {FABLE} and 1 more: {FLOOR}",
        "--model fable, or",
        "--substituted \"<reason>\", the reason the pull request body's 'Fable floor substituted by Opus: <reason>' line",
    )


@pytest.mark.parametrize("kind", ["review", "re-review"])
def test_either_remedy_launches_the_read_of_a_fable_path_branch(repo: Path, kind: str):
    _branch_changing(repo, FABLE)
    assert _ok(_read(kind, repo, "--model", "fable"))["model"] == "fable"
    out = _ok(_read(kind, repo, "--substituted", REASON))
    assert out["model"] == "opus" and "substituted" not in out


def test_the_fable_path_is_read_from_the_whole_branch_since_its_fork_from_develop(repo: Path):
    _branch_changing(repo, FABLE)
    _commit(repo, "b.txt")
    _git(repo, "checkout", "-q", "develop")
    _commit(repo, "CLAUDE.md")
    _git(repo, "checkout", "-q", "work")
    _refused(_read("re-review", repo, base="HEAD~1"), f"the branch touches {FABLE}: {FLOOR}")


def test_a_develop_behind_the_branchs_fork_adds_none_of_its_own_files_to_the_branch(repo: Path):
    cut_from = [_git(repo, "rev-parse", "develop")]
    _git(repo, "checkout", "-q", "develop")
    _commit(repo, "CLAUDE.md")
    cut_from.append(_git(repo, "rev-parse", "develop"))
    _branch_changing(repo, "cli/x.py")
    for local, remote in (cut_from[::-1], cut_from):
        _git(repo, "update-ref", "refs/heads/develop", local)
        _git(repo, "update-ref", "refs/remotes/origin/develop", remote)
        assert _ok(_read("review", repo))["model"] == "opus", "the fork is the later merge base, whichever ref lags"
    _commit(repo, FABLE)
    _refused(_read("review", repo), f"the branch touches {FABLE}: {FLOOR}")


def test_a_file_moved_out_of_a_fable_path_still_touches_it(repo: Path):
    _git(repo, "checkout", "-q", "develop")
    _commit(repo, FABLE)
    _git(repo, "checkout", "-q", "-b", "work")
    (repo / "docs").mkdir()
    _git(repo, "mv", FABLE, "docs/x.md")
    _git(repo, "commit", "-q", "-m", "moved")
    _refused(_read("review", repo), f"the branch touches {FABLE}: {FLOOR}")


@pytest.mark.parametrize("reason", ["<reason>", "tbd", "no", "aaaaaaaaaaaa", "", "\nits reason on the line below"], ids=repr)
def test_a_reason_the_merge_gate_would_refuse_in_the_body_line_is_refused(repo: Path, reason: str):
    _branch_changing(repo, FABLE)
    _refused(
        _read("review", repo, "--substituted", reason),
        f"--substituted {reason!r} is the placeholder, a filler token, or too little to be a reason",
        "the merge gate refuses it",
    )


@pytest.mark.parametrize(
    ("kind", "model", "paths", "says"),
    [
        ("review", "fable", (FABLE,), "review on fable owes none"),
        ("re-review", "fable", (FABLE,), "re-review on fable owes none"),
        ("pre-review", "opus", (FABLE,), "pre-review on opus owes none"),
        ("review", "opus", ("cli/x.py",), "the branch touches no Fable path between develop and"),
        ("re-review", "opus", ("cli/x.py",), "the branch touches no Fable path between develop and"),
    ],
    ids=["review-on-fable", "re-review-on-fable", "pre-review", "review-no-fable-path", "re-review-no-fable-path"],
)
def test_a_reason_nothing_needs_is_refused(repo: Path, kind: str, model: str, paths: tuple[str, ...], says: str):
    _branch_changing(repo, *paths)
    assert _ok(_read(kind, repo, "--model", model))["model"] == model
    _refused(_read(kind, repo, "--model", model, "--substituted", REASON), "--substituted", says)


@pytest.mark.parametrize("broken", ["no-develop", "no-shared-history", "unreadable-tree"])
def test_a_branch_git_cannot_read_is_refused_in_gits_own_words(repo: Path, broken: str):
    def said(*args: str) -> str:
        done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
        assert done.returncode
        return done.stderr.strip()

    tip = _branch_changing(repo, FABLE)
    if broken == "no-develop":
        _git(repo, "branch", "-D", "develop")
        names = ("compute the merge base of develop", said("merge-base", "develop", tip))
    elif broken == "no-shared-history":
        _git(repo, "checkout", "-q", "--orphan", "alone")
        _git(repo, "commit", "-q", "-m", "alone")
        tip = _git(repo, "rev-parse", "HEAD")
        assert said("merge-base", "develop", tip) == ""
        names = ("compute the merge base of develop", "exit 1, nothing said")
    else:
        tree = _git(repo, "rev-parse", f"{tip}^{{tree}}")
        (repo / ".git" / "objects" / tree[:2] / tree[2:]).unlink()
        names = ("list the files", said("diff", "--name-only", "--no-renames", "develop", tip))
    assert all(names)
    _refused(_args("review", repo, base="main", tip=tip), "git could not", *names)
