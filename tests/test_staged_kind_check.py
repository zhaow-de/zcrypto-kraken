"""`infra/scripts/staged-kind-check.sh` — the one-kind-per-commit hook."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[1] / "infra" / "scripts" / "staged-kind-check.sh"


def _repo(tmp_path: Path) -> Path:
    run = lambda *a: subprocess.run(["git", "-C", str(tmp_path), *a], check=True, capture_output=True)  # noqa: E731
    run("init", "-q")
    run("config", "user.email", "t@example.com")
    run("config", "user.name", "t")
    (tmp_path / "seed.txt").write_text("seed\n")
    run("add", "seed.txt")
    run("commit", "-qm", "seed")
    return tmp_path


def _stage(repo: Path, *names: str) -> None:
    """Fixture paths stay off `.claude/skills/*/SKILL.md` and friends: `tests/test_guidance_refs_resolve.py`
    reads those as citations and a fake one dangles."""
    for name in names:
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x\n")
        subprocess.run(["git", "-C", str(repo), "add", name], check=True, capture_output=True)


def _run(repo: Path) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", str(HOOK)], cwd=repo, capture_output=True, text=True)


@pytest.mark.parametrize(
    ("staged", "rc"),
    [
        ((".claude/fixture.txt", "cli/thing.py"), 1),  # the defect the hook is for
        (("CLAUDE.md", "tests/test_thing.py"), 1),  # CLAUDE.md is claude-kind by name, not by directory
        ((".claude/settings.json", "CLAUDE.md"), 0),  # both claude-kind
        ((".claude/hooks/bash-guard.sh", "tests/test_thing.py"), 0),  # a hook is program code and rides with its tests
        ((".claude/hooks/bash-guard.sh", "CLAUDE.md"), 1),  # and so does not share a commit with guidance
        ((".claude/hooks/bash-guard.sh",), 0),
        (("cli/thing.py", "tests/test_thing.py", "docs/x.md"), 0),  # a feat/fix commit legitimately mixes these
    ],
)
def test_the_hook_refuses_only_a_mixed_kind(tmp_path, staged, rc):
    repo = _repo(tmp_path)
    _stage(repo, *staged)
    done = _run(repo)
    assert done.returncode == rc, done.stdout + done.stderr
    if rc:
        assert "split the commit" in done.stdout


def _stopped_merge(repo: Path, heads: int = 1) -> None:
    """Both kinds arrive from THEIRS, so each is new against HEAD and a staged set of the two is really mixed.

    Committing one of them on our side instead is what made the first version of this vacuous: the file matched
    HEAD, so staging it staged nothing and the set was single-kind whatever the hook did."""
    run = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)  # noqa: E731
    shas = []
    for n in range(heads):
        run("checkout", "-q", "-b", f"theirs{n}")
        _stage(repo, f".claude/fixture{n}.txt", f"cli/thing{n}.py")
        run("commit", "-qm", "both kinds on their side")
        run("checkout", "-q", "-")
        shas.append(
            subprocess.run(
                ["git", "-C", str(repo), "rev-parse", f"theirs{n}"], check=True, capture_output=True, text=True
            ).stdout.strip()
        )
    (repo / ".git" / "MERGE_HEAD").write_text("".join(sha + "\n" for sha in shas))


def test_a_merge_exempts_its_own_files(tmp_path):
    """The mixed set a merge itself stages passes: the author chose neither side, and splitting is impossible.

    Asserted against the arm's absence too, because a single-kind staged set would pass either way."""
    repo = _repo(tmp_path)
    _stopped_merge(repo)
    _stage(repo, ".claude/fixture0.txt", "cli/thing0.py")
    assert _run(repo).returncode == 0

    (repo / ".git" / "MERGE_HEAD").unlink()
    assert _run(repo).returncode == 1, "the staged set must be one the hook refuses without the exemption"


def test_a_merge_does_not_exempt_a_pair_only_our_side_touched(tmp_path):
    """A mixed pair from our own history, staged by hand during a stopped merge, is the author's, not the merge's."""
    repo = _repo(tmp_path)
    run = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)  # noqa: E731
    base = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    run("checkout", "-q", "-b", "theirs", base)
    _stage(repo, "docs/other.md")
    run("commit", "-qm", "theirs touches one other file")
    run("checkout", "-q", "-")
    _stage(repo, ".claude/ours.txt", "cli/ours.py")
    run("commit", "-qm", "our side touched both kinds since the base")
    theirs = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "theirs"], check=True, capture_output=True, text=True
    ).stdout.strip()
    (repo / ".git" / "MERGE_HEAD").write_text(theirs + "\n")
    for path in (".claude/ours.txt", "cli/ours.py"):  # edited again and staged by hand, inside the stopped merge
        (repo / path).write_text("edited during the merge\n")
    run("add", ".claude/ours.txt", "cli/ours.py")
    assert _run(repo).returncode == 1


def test_an_octopus_merge_exempts_every_heads_files(tmp_path):
    """`MERGE_HEAD` carries one line per merged head; read as one, the arm is a git fatal and rc 128."""
    repo = _repo(tmp_path)
    _stopped_merge(repo, heads=2)
    _stage(repo, ".claude/fixture0.txt", "cli/thing0.py", ".claude/fixture1.txt", "cli/thing1.py")
    assert _run(repo).returncode == 0


def test_a_merge_does_not_exempt_files_neither_parent_touched(tmp_path):
    """The hole the narrowing closes: a mixed pair the merge never touched would otherwise ride the exemption."""
    repo = _repo(tmp_path)
    _stopped_merge(repo)
    _stage(repo, ".claude/fixture0.txt", "cli/thing0.py")  # the merge's own, excused
    _stage(repo, ".claude/other.json", "cli/unrelated.py")  # neither side's, still judged
    done = _run(repo)
    assert done.returncode == 1
    assert "split the commit" in done.stdout
