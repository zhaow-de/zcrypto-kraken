from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "infra" / "scripts" / "fold-check.py"
# The diff algorithm decides where a hunk falls, so no global or system git config reaches these repositories.
ENV = {
    **os.environ,
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.invalid",
}

A_PY = """import os


def main():
    # The old comment says what the code below
    # already says, at some length, and then
    # it says it again.
    return os.getcwd()


def other():
    return 1
"""
NOTES = """# Notes

The first paragraph stands as it is.

The second paragraph has a wrong claim in it.

The third paragraph says nothing a reader acts on.

The fourth paragraph stands too.
"""
ROWS = [
    {"site": "a.py:5", "survives": "trim", "correct": True, "duplicateOf": "", "ship": "# The code below\n# says the rest."},
    {
        "site": "notes.md:5",
        "survives": "fix",
        "correct": False,
        "duplicateOf": "",
        "ship": "The second paragraph has a true claim in it.",
    },
    {"site": "notes.md:7", "survives": "cut", "correct": True, "duplicateOf": "", "ship": ""},
]
FOLDED_A = A_PY.replace(
    "    # The old comment says what the code below\n    # already says, at some length, and then\n    # it says it again.\n",
    "    # The code below\n    # says the rest.\n",
)
FOLDED_NOTES = NOTES.replace("a wrong claim", "a true claim").replace("The third paragraph says nothing a reader acts on.\n\n", "")


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), "-c", "commit.gpgsign=false", *args], env=ENV, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def _commit(repo: Path, files: dict[str, str | None], message: str) -> str:
    for name, text in files.items():
        if text is None:
            (repo / name).unlink()
        else:
            (repo / name).write_text(text)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "--allow-empty", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


def _pre_reviewed(root: Path, base: str) -> tuple[Path, str]:
    row = {"kind": "pre-review", "range": f"main..{base}", "tip": base, "ts": "t"}
    (root.parent / "reads" / "ledger.jsonl").write_text(json.dumps(row) + "\n")
    return root, base


@pytest.fixture
def repo(tmp_path: Path) -> tuple[Path, str]:
    root = tmp_path / "repo"
    root.mkdir()
    (tmp_path / "reads").mkdir()
    _git(root, "init", "-q", "-b", "main")
    return _pre_reviewed(root, _commit(root, {"a.py": A_PY, "notes.md": NOTES, "b.py": "VALUE = 1\n"}, "base"))


def _fold(repo: tuple[Path, str], files: dict[str, str | None], rows: list[dict] = ROWS, range_: str | None = None):
    root, base = repo
    tip = _commit(root, files, "fold")
    (root.parent / "rows.json").write_text(json.dumps(rows))
    args = [str(root.parent / "rows.json"), "--range", range_ or f"{base[:9]}..{tip}", "--report-dir", str(root.parent / "reads")]
    done = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=root, env=ENV, capture_output=True, text=True)
    return done, tip


def _ledger(repo: tuple[Path, str]) -> Path:
    return repo[0].parent / "reads" / "ledger.jsonl"


def _rows(repo: tuple[Path, str]) -> list[dict]:
    return [json.loads(line) for line in _ledger(repo).read_text().splitlines()] if _ledger(repo).exists() else []


def test_a_fold_of_the_ship_texts_alone_passes_and_appends_its_row(repo):
    done, tip = _fold(repo, {"a.py": FOLDED_A, "notes.md": FOLDED_NOTES})
    assert done.returncode == 0, done.stdout + done.stderr
    [_, row] = _rows(repo)
    assert {k: row[k] for k in ("kind", "range", "tip")} == {"kind": "fold-check", "range": f"{repo[1]}..{tip}", "tip": tip}
    assert "passed" in done.stdout and done.stderr == ""


def test_a_range_named_by_revisions_is_recorded_by_its_ids(repo):
    done, tip = _fold(repo, {"a.py": FOLDED_A, "notes.md": FOLDED_NOTES}, range_="HEAD~1..HEAD")
    assert done.returncode == 0, done.stdout + done.stderr
    row = _rows(repo)[-1]
    assert (row["range"], row["tip"]) == (f"{repo[1]}..{tip}", tip)


def _refused(done: subprocess.CompletedProcess, repo, *says: str, kinds: tuple[str, ...] = ("pre-review",)) -> None:
    assert done.returncode == 1, done.stdout + done.stderr
    for said in says:
        assert said in done.stdout, (said, done.stdout)
    assert [row["kind"] for row in _rows(repo)] == list(kinds), "a failing fold writes nothing"


@pytest.mark.parametrize(
    "a_py", [FOLDED_A.replace("says the rest", "says the whole rest"), A_PY], ids=["altered by one word", "not folded"]
)
def test_a_ship_text_not_verbatim_at_the_tip_is_refused(repo, a_py):
    done, _ = _fold(repo, {"a.py": a_py, "notes.md": FOLDED_NOTES})
    _refused(done, repo, "a.py:5 [trim]: its text is not verbatim in a.py")


def test_a_line_added_beside_the_ship_texts_is_refused(repo):
    added = FOLDED_A.replace("    # says the rest.\n", "    # says the rest.\n    # Never call it twice.\n")
    done, _ = _fold(repo, {"a.py": added, "notes.md": FOLDED_NOTES})
    _refused(done, repo, "a.py:7: added at", "Never call it twice.")


def test_a_changed_file_no_row_names_is_refused(repo):
    done, _ = _fold(repo, {"a.py": FOLDED_A, "notes.md": FOLDED_NOTES, "b.py": "VALUE = 2\n"})
    _refused(done, repo, "b.py: changed by the range, named by no trim, fix or cut row")


def test_a_mode_change_beside_the_ship_texts_is_refused(repo):
    (repo[0] / "a.py").chmod(0o755)
    done, _ = _fold(repo, {"a.py": FOLDED_A, "notes.md": FOLDED_NOTES})
    _refused(done, repo, "a.py: a mode change, which no ship text carries")


def test_a_byte_that_makes_the_file_binary_is_refused(repo):
    done, _ = _fold(repo, {"a.py": FOLDED_A.replace("return 1", "return 1\x00"), "notes.md": FOLDED_NOTES})
    _refused(done, repo, "a.py: a binary change, which no ship text carries")


def test_a_file_deleted_by_a_cut_is_refused(repo):
    rows = [{"site": "b.py:1", "survives": "cut", "correct": True, "duplicateOf": "", "ship": ""}]
    done, _ = _fold(repo, {"b.py": None}, rows)
    _refused(done, repo, "b.py: the file is deleted, which no ship text carries")


@pytest.mark.parametrize(
    ("notes", "ship", "says"),
    [
        (FOLDED_NOTES, "The third paragraph says nothing a reader acts on.", "notes.md:7 [cut]: a cut ships nothing"),
        (NOTES.replace("a wrong claim", "a true claim"), "", "notes.md:7 [cut]: the cut is not made"),
        (FOLDED_NOTES.replace("The fourth", "A line the cut left.\n\nThe fourth"), "", "notes.md:7: added at"),
    ],
    ids=["a cut carrying text", "a cut not made", "a line added by the cut"],
)
def test_a_cut_row_licenses_no_text(repo, notes, ship, says):
    rows = [dict(row, ship=ship) if row["survives"] == "cut" else row for row in ROWS]
    done, _ = _fold(repo, {"a.py": FOLDED_A, "notes.md": notes}, rows)
    _refused(done, repo, says)


def test_an_old_site_kept_beside_its_ship_text_is_refused(repo):
    kept = A_PY.replace("    # The old comment", "    # The code below\n    # says the rest.\n    # The old comment")
    done, _ = _fold(repo, {"a.py": kept, "notes.md": FOLDED_NOTES})
    _refused(done, repo, "a.py:5 [trim]: its line at", "outside its text")


BLANK_SITES = [
    dict(row, site={"notes.md:5": "notes.md:4", "notes.md:7": "notes.md:6"}.get(row["site"], row["site"])) for row in ROWS
]


def test_a_site_on_the_blank_line_above_its_paragraph_is_read_at_the_paragraph(repo):
    done, _ = _fold(repo, {"a.py": FOLDED_A, "notes.md": FOLDED_NOTES}, BLANK_SITES)
    assert done.returncode == 0, done.stdout + done.stderr


def test_a_blank_site_whose_paragraph_is_kept_beside_its_ship_text_is_refused(repo):
    # The ship text replaces the blank site itself: read at that line, the site would stand inside its text and pass.
    kept = NOTES.replace("\n\nThe second paragraph", "\nThe second paragraph has a true claim in it.\nThe second paragraph", 1)
    rows = [row for row in BLANK_SITES if row["survives"] == "fix"]
    done, _ = _fold(repo, {"notes.md": kept}, rows)
    _refused(done, repo, "notes.md:4 [fix], a blank site read at notes.md:5: its line at", "outside its text")


def test_a_cut_on_the_blank_line_between_two_paragraphs_refuses_a_fold_of_the_one_above(repo):
    done, _ = _fold(
        repo, {"notes.md": NOTES.replace("The third paragraph says nothing a reader acts on.\n\n", "")}, _cut("notes.md:8")
    )
    _refused(
        done,
        repo,
        "notes.md:8 [cut], a blank site read at notes.md:9: the cut is not made: its line at",
        "stands at notes.md:7 at",
        "notes.md: the hunk at",
        "line 7 (2 deleted, 0 added) touches no row's site or text",
    )


def test_a_site_two_blank_lines_above_its_paragraph_is_read_at_the_paragraph(repo):
    notes = NOTES.replace("\n\nThe third", "\n\n\nThe third")
    repo = _pre_reviewed(repo[0], _commit(repo[0], {"notes.md": notes}, "base"))
    done, _ = _fold(
        repo, {"notes.md": notes.replace("The third paragraph says nothing a reader acts on.\n\n", "")}, _cut("notes.md:6")
    )
    assert done.returncode == 0, done.stdout + done.stderr


def test_a_blank_site_with_nothing_after_it_keeps_its_line(repo):
    repo = _pre_reviewed(repo[0], _commit(repo[0], {"notes.md": NOTES + "\n"}, "base"))
    done, _ = _fold(repo, {"notes.md": NOTES.replace("The fourth paragraph stands too.\n", "") + "\n"}, _cut("notes.md:10"))
    _refused(
        done,
        repo,
        "notes.md:10 [cut]: the cut is not made: its line at",
        "stands at notes.md:9 at",
        "notes.md: the hunk at",
        "line 9 (1 deleted, 0 added) touches no row's site or text",
    )


@pytest.mark.parametrize(
    ("files", "rows", "says"),
    [
        (
            {
                "a.py": FOLDED_A.replace("    # The code below\n    # says the rest.\n", "").replace(
                    "    return 1\n", "    # The code below\n    # says the rest.\n"
                ),
                "notes.md": FOLDED_NOTES,
            },
            ROWS,
            ("a.py:5 [trim]: its text does not stand where its line at", "a.py:9: added at"),
        ),
        (
            {"notes.md": NOTES.replace("The second paragraph has a wrong claim in it.\n", "")},
            [
                {
                    "site": "notes.md:5",
                    "survives": "fix",
                    "correct": False,
                    "duplicateOf": "",
                    "ship": "The fourth paragraph stands too.",
                }
            ],
            ("notes.md:5 [fix]: its text does not stand where its line at",),
        ),
        (
            {"notes.md": NOTES.replace("The fourth paragraph stands too.", "The first paragraph stands as it is.")},
            [
                {
                    "site": "notes.md:3",
                    "survives": "trim",
                    "correct": True,
                    "duplicateOf": "",
                    "ship": "The first paragraph stands as it is.",
                }
            ],
            ("notes.md:9: added at",),
        ),
    ],
    ids=["replacing a line no row names", "standing elsewhere already", "added again away from the site it keeps"],
)
def test_a_ship_text_away_from_its_site_is_refused(repo, files, rows, says):
    done, _ = _fold(repo, files, rows)
    _refused(done, repo, *says)


def test_a_deletion_away_from_every_row_is_refused(repo):
    done, _ = _fold(repo, {"a.py": FOLDED_A.replace("    return 1\n", ""), "notes.md": FOLDED_NOTES})
    _refused(done, repo, "a.py: the hunk at", "touches no row's site or text")


def test_a_paragraph_dropped_past_a_blank_line_touches_the_text_it_follows(repo):
    # git deletes the second paragraph with the blank line after it, so the hunk opens below the blank line the
    # unchanged first paragraph keeps.
    rows = [
        {
            "site": "notes.md:3",
            "survives": "trim",
            "correct": True,
            "duplicateOf": "",
            "ship": "The first paragraph stands as it is.",
        }
    ]
    done, _ = _fold(repo, {"notes.md": NOTES.replace("The second paragraph has a wrong claim in it.\n\n", "")}, rows)
    assert done.returncode == 0, done.stdout + done.stderr


PARAGRAPH = "    A paragraph the pre-review trims, long and twice as wordy as it needs to be, saying what the code says.\n"
DOC_PY = 'def f():\n    """One line that opens.\n\n' + PARAGRAPH + '    """\n    return 1\n'
REFLOWED = ["A paragraph the pre-review trims, reflowed by", "the author under the column limit, three lines", "long at the tip."]


def _trim(site: str, ship: str) -> list[dict]:
    return [{"site": site, "survives": "trim", "correct": True, "duplicateOf": "", "ship": ship}]


def _doc_fold(repo: tuple[Path, str], ship: str, lines: list[str]):
    folded = DOC_PY.replace(PARAGRAPH, "".join(f"    {line}\n" for line in lines))
    return _fold(_pre_reviewed(repo[0], _commit(repo[0], {"d.py": DOC_PY}, "base")), {"d.py": folded}, _trim("d.py:4", ship))


@pytest.mark.parametrize(
    ("ship", "lines"),
    [
        (" ".join(REFLOWED), REFLOWED),
        ("A paragraph the pre-review trims,\nshort at the tip.", ["A paragraph the pre-review trims, short at the tip."]),
    ],
    ids=["a one-line ship reflowed over three lines", "a two-line ship joined into one"],
)
def test_a_ship_text_whose_words_stand_over_other_lines_passes(repo, ship, lines):
    done, _ = _doc_fold(repo, ship, lines)
    assert done.returncode == 0, done.stdout + done.stderr


def test_a_reflowed_ship_text_with_one_word_changed_is_refused(repo):
    done, _ = _doc_fold(repo, " ".join(REFLOWED), [line.replace("three lines", "four lines") for line in REFLOWED])
    _refused(done, repo, "d.py:4 [trim]: its text is not verbatim in d.py")


def test_a_cut_row_carrying_whitespace_alone_ships_nothing(repo):
    rows = [dict(row, ship=" \n ") if row["survives"] == "cut" else row for row in ROWS]
    done, _ = _fold(repo, {"a.py": FOLDED_A, "notes.md": FOLDED_NOTES}, rows)
    assert done.returncode == 0, done.stdout + done.stderr


def test_rows_read_at_another_tip_are_refused(repo):
    rows = [dict(row, site="notes.md:70") if row["survives"] == "cut" else row for row in ROWS]
    done, _ = _fold(repo, {"a.py": FOLDED_A, "notes.md": FOLDED_NOTES}, rows)
    _refused(done, repo, "notes.md:70 [cut]: notes.md has 9 lines at")


def test_a_range_that_changes_nothing_is_refused(repo):
    done, _ = _fold(repo, {})
    _refused(done, repo, "the range changes no file")


@pytest.mark.parametrize(
    ("rows", "range_"),
    [
        ({"prose": ROWS}, None),
        ([{"site": "a.py:5", "survives": "trim"}], None),
        ([{"site": "a.py:5", "survives": "shorten", "ship": "x"}], None),
        ([{"site": "a.py", "survives": "cut", "ship": ""}], None),
        (ROWS, "HEAD~1...HEAD"),
        (ROWS, "nowhere..HEAD"),
        (ROWS, "HEAD..HEAD~1"),
    ],
    ids=[
        "not an array",
        "no ship",
        "an unknown survives",
        "a site with no line",
        "three dots",
        "no such revision",
        "base after tip",
    ],
)
def test_usage_and_git_refusals_exit_2_and_write_nothing(repo, rows, range_):
    done, _ = _fold(repo, {"a.py": FOLDED_A, "notes.md": FOLDED_NOTES}, rows, range_)
    assert done.returncode == 2 and done.stderr, done
    assert [row["kind"] for row in _rows(repo)] == ["pre-review"]


def test_a_keep_row_is_refused_as_no_prose_row(repo):
    keep = dict(ROWS[2], site="notes.md:3", survives="keep")
    done, _ = _fold(repo, {"a.py": FOLDED_A, "notes.md": FOLDED_NOTES}, [*ROWS, keep])
    assert done.returncode == 2, done
    assert "rows.json[3] is not a prose row" in done.stderr and "`survives` one of trim, cut, fix," in done.stderr, done.stderr
    assert [row["kind"] for row in _rows(repo)] == ["pre-review"]


def test_a_report_dir_that_does_not_exist_is_refused(repo):
    root, base = repo
    tip = _commit(root, {"a.py": FOLDED_A, "notes.md": FOLDED_NOTES}, "fold")
    (root.parent / "rows.json").write_text(json.dumps(ROWS))
    args = [str(root.parent / "rows.json"), "--range", f"{base}..{tip}", "--report-dir", str(root.parent / "nowhere")]
    done = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=root, env=ENV, capture_output=True, text=True)
    assert done.returncode == 2 and "is not a directory" in done.stderr, done


GUARD_PY = 'def f(x):\n    # The comment the pre-review cut.\n    if x < 0:\n        raise ValueError("refused")\n    return x\n'
SH = "#!/bin/sh\n# The comment the pre-review cut.\n\nset -eu\necho hi\n"
JS = "// The comment the pre-review cut.\nconst limit = 3\nconst t = `one\n\ntwo`\n"
ALLOY = (
    "// The comment the pre-review cut.\n"
    'local.file_match "logs" {\n'
    '  path_targets = [{"__path__" = "/var/log/*.log"}]\n'
    '  sync_period = "10s"\n'
    "  /* A block\n"
    "     the pre-review cut. */\n"
    "}\n"
)
J2 = (
    "{# The comment the pre-review cut. #}\n"
    "key = 1\n"
    "{# A block\n"
    "   the pre-review cut. #}\n"
    "{% raw %}\n"
    "{# text the template renders #}\n"
    "{% endraw %}\n"
)
GO = (
    "{{/* The comment the pre-review cut. */}}\n"
    '{{ define "title" }}\n'
    "{{- /* A block\n"
    "     the pre-review cut. */ -}}\n"
    "[{{ .Status }}] {{ .CommonLabels.alertname }}\n"
    "{{ end }}\n"
)


def _cut(site: str) -> list[dict]:
    return [{"site": site, "survives": "cut", "correct": True, "duplicateOf": "", "ship": ""}]


@pytest.mark.parametrize(
    ("base", "fold", "rows", "says"),
    [
        (
            {"g.py": GUARD_PY},
            {"g.py": "def f(x):\n    return x\n"},
            _cut("g.py:2"),
            ("g.py:3: deleted at", "g.py:4: deleted at", 'raise ValueError("refused")'),
        ),
        (
            {"g.py": GUARD_PY},
            {"g.py": "def f(x):\n    # The new comment.\n    return x\n"},
            [{"site": "g.py:2", "survives": "fix", "correct": False, "duplicateOf": "", "ship": "# The new comment."}],
            ("g.py:3: deleted at", "if x < 0:"),
        ),
        ({"s.py": 'MSG = """\n# Not a comment.\n"""\n'}, {"s.py": 'MSG = """\n"""\n'}, _cut("s.py:2"), ("s.py:2: deleted at",)),
        ({"s.sh": SH}, {"s.sh": "#!/bin/sh\necho hi\n"}, _cut("s.sh:2"), ("s.sh:4: deleted at", "set -eu")),
        ({"s.sh": SH}, {"s.sh": "\nset -eu\necho hi\n"}, _cut("s.sh:2"), ("s.sh:1: deleted at", "#!/bin/sh")),
        ({"c.yml": "# The comment.\nkey: value\n"}, {"c.yml": ""}, _cut("c.yml:1"), ("c.yml:2: deleted at", "key: value")),
        ({"j.js": JS}, {"j.js": "const t = `one\n\ntwo`\n"}, _cut("j.js:1"), ("j.js:2: deleted at", "const limit = 3")),
        ({"j.js": JS}, {"j.js": JS.replace("one\n\ntwo", "one\ntwo")}, _cut("j.js:4"), ("j.js:4: deleted at",)),
        ({"z.toml": "# The comment.\nkey = 1\n"}, {"z.toml": ""}, _cut("z.toml:1"), ("z.toml:2: deleted at", "key = 1")),
        ({"d.json": '{\n  "key": 1\n}\n'}, {"d.json": "{\n}\n"}, _cut("d.json:2"), ("d.json:2: deleted at", '"key": 1')),
        (
            {"config.alloy": ALLOY},
            {"config.alloy": ALLOY.replace('  sync_period = "10s"\n  /* A block\n     the pre-review cut. */\n', "")},
            _cut("config.alloy:5"),
            ("config.alloy:4: deleted at", 'sync_period = "10s"'),
        ),
        (
            {"t.toml.j2": J2},
            {
                "t.toml.j2": J2.replace("{# A block\n   the pre-review cut. #}\n", "").replace(
                    "{# text the template renders #}\n", ""
                )
            },
            _cut("t.toml.j2:3"),
            ("t.toml.j2:6: deleted at", "{# text the template renders #}"),
        ),
        (
            {"t.tmpl": GO},
            {
                "t.tmpl": GO.replace(
                    "{{- /* A block\n     the pre-review cut. */ -}}\n[{{ .Status }}] {{ .CommonLabels.alertname }}\n", ""
                )
            },
            _cut("t.tmpl:3"),
            ("t.tmpl:5: deleted at", "[{{ .Status }}]"),
        ),
        (
            {"t.tmpl": GO},
            {"t.tmpl": GO.replace("{{- /* A block\n     the pre-review cut. */ -}}\n", "")},
            _cut("t.tmpl:3"),
            ("t.tmpl:3: deleted at", "{{- /* A block"),
        ),
    ],
    ids=[
        "a guard cut beside a comment",
        "a guard dropped beneath a fix",
        "a line of a string that is no docstring",
        "a shell command beside a comment",
        "the #! line",
        "a YAML key",
        "a JS statement",
        "a blank line inside a JS template",
        "a TOML key",
        "a JSON line",
        "an Alloy setting after a glob in a string",
        "a Jinja raw block's text",
        "a Go template line",
        "a trim-marked Go comment",
    ],
)
def test_a_fold_that_deletes_a_line_of_code_is_refused(repo, base, fold, rows, says):
    done, _ = _fold(_pre_reviewed(repo[0], _commit(repo[0], base, "base")), fold, rows)
    _refused(done, repo, *says)


@pytest.mark.parametrize(
    ("base", "fold", "rows"),
    [
        (
            {"d.py": 'def f():\n    """One line.\n\n    A paragraph the pre-review cut.\n    """\n    return 1\n'},
            {"d.py": 'def f():\n    """One line.\n    """\n    return 1\n'},
            _cut("d.py:4"),
        ),
        ({"s.sh": SH}, {"s.sh": "#!/bin/sh\nset -eu\necho hi\n"}, _cut("s.sh:2")),
        ({"c.yml": "a: 1\n# The comment.\nb: 2\n"}, {"c.yml": "a: 1\nb: 2\n"}, _cut("c.yml:2")),
        ({"j.js": "/* A block\n   the pre-review cut. */\n\nconst a = 1\n"}, {"j.js": "const a = 1\n"}, _cut("j.js:1")),
        ({"z.toml": "a = 1\n# The comment.\nb = 2\n"}, {"z.toml": "a = 1\nb = 2\n"}, _cut("z.toml:2")),
        (
            {"config.alloy": ALLOY},
            {
                "config.alloy": ALLOY.replace("// The comment the pre-review cut.\n", "").replace(
                    "  /* A block\n     the pre-review cut. */\n", ""
                )
            },
            _cut("config.alloy:1") + _cut("config.alloy:5"),
        ),
        (
            {"t.toml.j2": J2},
            {
                "t.toml.j2": J2.replace("{# The comment the pre-review cut. #}\n", "").replace(
                    "{# A block\n   the pre-review cut. #}\n", ""
                )
            },
            _cut("t.toml.j2:1") + _cut("t.toml.j2:3"),
        ),
        (
            {"t.tmpl": GO},
            {
                "t.tmpl": GO.replace("{{/* The comment the pre-review cut. */}}\n", ""),
            },
            _cut("t.tmpl:1"),
        ),
    ],
    ids=[
        "a docstring paragraph",
        "a shell comment",
        "a YAML comment",
        "a JS block comment",
        "a TOML comment",
        "Alloy comments",
        "Jinja comments",
        "a Go template comment",
    ],
)
def test_a_fold_that_deletes_prose_alone_passes(repo, base, fold, rows):
    done, _ = _fold(_pre_reviewed(repo[0], _commit(repo[0], base, "base")), fold, rows)
    assert done.returncode == 0, done.stdout + done.stderr


@pytest.mark.parametrize(
    ("ledger", "admitted"),
    [
        (None, False),
        ([], False),
        ([("review", 40)], False),
        ([("pre-review", 5)], False),
        ([("pre-review", "fedcba9876543210")], False),
        ([("pre-review", 7)], True),
        ([("review", 40), ("pre-review", 9)], True),
    ],
    ids=[
        "no ledger",
        "an empty ledger",
        "a review row at the base",
        "a tip of five digits",
        "a pre-review at another tip",
        "a seven-digit prefix",
        "a short tip beside a review row",
    ],
)
def test_a_fold_is_checked_only_beside_a_pre_review_row_at_its_base(repo, ledger, admitted):
    base = repo[1]
    if ledger is None:
        _ledger(repo).unlink()
    else:
        rows = [
            {"kind": kind, "range": f"main..{base}", "tip": base[:tip] if isinstance(tip, int) else tip} for kind, tip in ledger
        ]
        _ledger(repo).write_text("".join(json.dumps(row) + "\n" for row in rows))
    done, _ = _fold(repo, {"a.py": FOLDED_A, "notes.md": FOLDED_NOTES})
    kinds = tuple(kind for kind, _ in ledger or [])
    if admitted:
        assert done.returncode == 0, done.stdout + done.stderr
        assert [row["kind"] for row in _rows(repo)] == [*kinds, "fold-check"]
    else:
        _refused(done, repo, "holds no pre-review row at", "recorded by the `append` command it returned", kinds=kinds)
