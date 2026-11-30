from __future__ import annotations

import os
import pathlib
import subprocess

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "infra" / "scripts" / "consumers.sh"
# Assembled so `tests/test_guidance_refs_resolve.py` does not read the fixture's `SKILL.md` path as a citation.
_SKILL_DIR = ".claude" + "/skills/x"


def _repo(tmp_path: pathlib.Path) -> pathlib.Path:
    repo = tmp_path / "repo"
    for d in ("infra/scripts", "infra/ansible/group_vars/all", "tests", _SKILL_DIR):
        (repo / d).mkdir(parents=True)
    (repo / "infra" / "scripts" / "thing.sh").write_text("#!/bin/sh\necho thing\n")
    (repo / "tests" / "test_thing_sh.py").write_text("SCRIPT = 'infra/scripts/thing.sh'\n")
    (repo / "tests" / "test_other.py").write_text("x = 1\n")
    (repo / "tests" / "test_walker.py").write_text(
        "import pathlib\nROOT = pathlib.Path(__file__).resolve().parents[1]\nFILES = sorted((ROOT / 'tests').rglob('*.py'))\n"
    )
    (repo / "tests" / "test_own_fixture_glob.py").write_text("import pathlib\nFILES = list(pathlib.Path('.').glob('*.txt'))\n")
    (repo / "tests" / "test_lsfiles.py").write_text(
        "import subprocess\nFILES = subprocess.run(['git', 'ls-files', 'infra'], capture_output=True).stdout\n"
    )
    (repo / "tests" / "test_parent_glob.py").write_text(
        'import pathlib\nFILES = sorted(pathlib.Path(__file__).resolve().parent.glob("test_*.py"))\n'
    )
    (repo / "tests" / "test_vault_pass_guard.py").write_text("SCRIPT = 'infra/scripts/thing.sh'\n")
    (repo / "tests" / "test_root_glob.py").write_text(
        "import pathlib\nROOT = pathlib.Path(__file__).resolve().parents[1]\nFILES = sorted((ROOT / 'infra').rglob('*.sh'))\n"
    )
    (repo / "tests" / "test_two_step_own_dir.py").write_text(
        "import pathlib\nTESTS = pathlib.Path(__file__).resolve().parent\nFILES = sorted(TESTS.glob('test_*.py'))\n"
    )
    (repo / "tests" / "test_parent_parent_root.py").write_text(
        "import pathlib\nROOT = pathlib.Path(__file__).resolve().parent.parent\nFILES = sorted((ROOT / 'infra').rglob('*.sh'))\n"
    )
    (repo / "tests" / "test_parent_glob_sq.py").write_text(
        "import pathlib\nFILES = sorted(pathlib.Path(__file__).resolve().parent.glob('test_*.py'))\n"
    )
    (repo / _SKILL_DIR / "SKILL.md").write_text("run infra/scripts/thing.sh first\n")
    (repo / "infra" / "ansible" / "group_vars" / "all" / "vault.yml").write_text("thing.sh: secret\n")
    (repo / "infra" / "ansible" / "files").mkdir()
    (repo / "infra" / "ansible" / "files" / "zaccess_ca.key.vault").write_text("$ANSIBLE_VAULT thing.sh\n")
    (repo / "infra" / "ansible" / "files" / "deploy_x_ed25519").write_text("$ANSIBLE_VAULT thing.sh\n")
    (repo / "infra" / "ansible" / "vault-password.sops.yaml").write_text("thing.sh: sops\n")
    (repo / "infra" / "ansible" / "vault-password").write_text("thing.sh\n")
    (repo / "infra" / "ansible" / "secrets.sops.yaml").write_text("thing.sh: sops\n")
    (repo / "infra" / "scripts" / "lonely.py").write_text("print(1)\n")
    _commit(repo)
    return repo


def _commit(repo: pathlib.Path) -> None:
    run = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)  # noqa: E731
    run("init", "-q", "-b", "develop")
    run("config", "user.email", "c@test")
    run("config", "user.name", "c")
    run("add", "-A")
    run("commit", "-qm", "seed")


# No name below is one this tree carries: a real one lists this file as that path's --direct reader or walker.
_MODULE = "pkg/area/widget.py"
# `pkg/spare/gadget.yaml` carries its file name, so the file-name form is off and only the path forms can read it.
_SHARED = "pkg/area/gadget.yaml"


def _direct_repo(tmp_path: pathlib.Path) -> pathlib.Path:
    repo = tmp_path / "repo"
    files = {
        "pkg/__init__.py": "",
        "pkg/area/__init__.py": "",
        _MODULE: "def go():\n    return 0\n",
        "tests/test_by_path.py": f"SRC = '{_SHARED}'\n",
        "tests/test_by_split_path.py": 'import pathlib\nSRC = pathlib.Path(__file__).parents[1] / "pkg" / "area" / "gadget.yaml"\n',
        "tests/test_by_dotted.py": "from pkg.area.widget import go\n",
        "tests/test_by_from.py": "from pkg.area import widget as area_widget\n",
        "tests/test_by_paren.py": "from pkg.area import (\n    widget,\n    sprocket,\n)\n",
        "tests/test_bare_stem.py": "ARGS = ['area', 'widget']  # the widget goes\n",
        "tests/test_longer_names.py": f"from pkg.area import widgets\nimport pkg.area.widget_line\nSRC = '{_MODULE}.j2'\n",
        "tests/test_walks_pkg.py": "import pathlib\nFILES = sorted(pathlib.Path('pkg').rglob('*.py'))\n",
        "tests/test_imports_pkg.py": "import pkg\n",
        "tests/test_by_name.py": 'import pathlib\nAREA = pathlib.Path("pkg") / "area"\nSRC = AREA / "widget.py"\n',
        _SHARED: "a: 1\n",
        "pkg/spare/gadget.yaml": "a: 2\n",
        "tests/test_names_gadget.py": 'import pathlib\nAREA = pathlib.Path("pkg") / "area"\nCONF = AREA / "gadget.yaml"\n',
        "tests/test_a_reader.py": "from tests.test_by_path import SRC\n",
        "tests/helper.py": f"SRC = '{_MODULE}'\n",
        "infra/scripts/uses.sh": f"cat {_MODULE}\n",
    }
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text)
    _commit(repo)
    return repo


def _run(repo: pathlib.Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([str(SCRIPT), *args], cwd=repo, capture_output=True, text=True, env={**os.environ})


def test_direct_readers_are_listed_and_the_vault_file_is_not(tmp_path):
    repo = _repo(tmp_path)
    r = _run(repo, "infra/scripts/thing.sh")
    assert r.returncode == 0, r.stderr
    lines = r.stdout.splitlines()
    assert "tests/test_thing_sh.py" in lines
    assert "tests/test_vault_pass_guard.py" in lines  # a reader whose own name carries "vault" is kept
    assert f"{_SKILL_DIR}/SKILL.md" in lines
    assert "tests/test_other.py" not in lines
    for shape in (
        "vault.yml",
        "zaccess_ca.key.vault",
        "deploy_x_ed25519",
        "vault-password.sops.yaml",
        "secrets.sops.yaml",
        "/vault-password",
    ):
        assert not any(line.endswith(shape) for line in lines), shape
    assert "infra/scripts/thing.sh" not in lines  # the file itself is not its own reader


# (a path under a repository's top, whether it is vault-shaped): `VAULT_EXCLUDES` is the one definition, which
# .claude/hooks/bash-guard.sh reads for its refusals, and tests/test_bash_guard.py holds the hook to this table.
VAULT_SPECIMENS = [
    ("vault.yml", True),
    ("group_vars/x/vault.yml", True),
    ("docs/x/fake-vault.yml", True),
    ("a.sops.yaml", True),
    ("vault-password", True),
    ("vault-password.sops.yaml", True),
    ("vault-password.txt", True),
    ("y/z/vault-password", True),
    ("y/z/.vault-password", True),
    ("y/z/vault-password.txt", True),
    ("y/z/vault-password.sops.yaml", True),
    ("x.vault", True),
    ("infra/ansible/files/deploy_x_ed25519", True),
    ("docs/open-topics/archive/T0126-vault-password-rotation-decision.md", False),
    ("vaulted.md", False),
    ("tests/test_vault_pass_guard.py", False),
    ("default.yml", False),
    ("vault.yml.j2", False),
    ("infra/ansible/files/deploy_x_ed25519.pub", False),
]


def vault_excludes() -> list[str]:
    # The array as bash builds it from the script's own assignment.
    done = subprocess.run(
        ["bash", "-c", 'eval "$(grep -E "^VAULT_EXCLUDES=" "$1")"; printf "%s\\n" "${VAULT_EXCLUDES[@]}"', "_", str(SCRIPT)],
        capture_output=True,
        text=True,
        check=True,
    )
    return done.stdout.splitlines()


def test_git_ls_files_under_the_vault_excludes_drops_exactly_the_vault_shaped_specimens(tmp_path):
    repo = tmp_path / "repo"
    for path, _ in VAULT_SPECIMENS:
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text("x\n")
    _commit(repo)

    def listed(*specs: str) -> set[str]:
        done = subprocess.run(["git", "-C", str(repo), "ls-files", "-z", "--", *specs], capture_output=True, text=True, check=True)
        return set(done.stdout.split("\0")) - {""}

    assert listed() == {path for path, _ in VAULT_SPECIMENS}
    assert listed(*vault_excludes()) == {path for path, vaulted in VAULT_SPECIMENS if not vaulted}


def test_a_walker_follows_only_when_it_names_the_changed_files_top_level_directory(tmp_path):
    repo = _repo(tmp_path)
    r = _run(repo, "infra/scripts/thing.sh")
    assert "# tree walkers over infra/" in r.stderr
    assert r.stdout.splitlines()[3:] == ["tests/test_lsfiles.py", "tests/test_parent_parent_root.py", "tests/test_root_glob.py"]


def test_a_changed_test_lists_the_walkers_over_tests_and_those_beside_it(tmp_path):
    repo = _repo(tmp_path)
    r = _run(repo, "tests/test_other.py")
    assert "# tree walkers over tests/" in r.stderr
    assert r.stdout.splitlines()[1:] == [
        "tests/test_parent_glob.py",
        "tests/test_parent_glob_sq.py",
        "tests/test_two_step_own_dir.py",
        "tests/test_walker.py",
    ]


def test_a_changed_test_file_is_its_own_first_reader(tmp_path):
    repo = _repo(tmp_path)
    r = _run(repo, "tests/test_other.py")
    assert r.stdout.splitlines()[0] == "tests/test_other.py"


def test_an_empty_reader_list_is_a_finding_on_stderr_and_no_line_on_stdout(tmp_path):
    repo = _repo(tmp_path)
    r = _run(repo, "infra/scripts/lonely.py")
    assert r.returncode == 0
    assert "(none -- no direct reader" in r.stderr and "never the full suite" in r.stderr
    assert "(none" not in r.stdout and "# direct readers" in r.stderr
    assert r.stdout.splitlines() == ["tests/test_lsfiles.py", "tests/test_parent_parent_root.py", "tests/test_root_glob.py"]
    r = _run(repo, "--direct", "infra/scripts/lonely.py")
    assert r.returncode == 0
    assert "(none -- no test file names it" in r.stderr and "never the full suite" in r.stderr
    assert r.stdout == ""


def test_stdout_holds_paths_alone_and_every_header_is_stderr(tmp_path):
    repo = _repo(tmp_path)
    for args in (("infra/scripts/thing.sh",), ("--direct", "infra/scripts/thing.sh"), ("tests/test_other.py",)):
        r = _run(repo, *args)
        assert r.returncode == 0, r.stderr
        assert r.stdout.splitlines() and not any(line.startswith("#") for line in r.stdout.splitlines()), r.stdout
        assert r.stderr.splitlines()[0] == f"## {args[-1]}", r.stderr


def test_a_top_level_file_lists_no_walker(tmp_path):
    repo = _repo(tmp_path)
    (repo / "pyproject.toml").write_text("[project]\nname = 'x'\n")
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, capture_output=True)
    r = _run(repo, "pyproject.toml")
    assert "# tree walkers: none -- a top-level file" in r.stderr and "tree walkers over" not in r.stderr and r.stdout == ""


def test_no_argument_is_usage(tmp_path):
    repo = _repo(tmp_path)
    r = _run(repo)
    assert r.returncode == 2 and "usage" in r.stderr


def test_the_tree_names_the_script_with_its_walker_tests():
    out = subprocess.run(
        [str(SCRIPT), "infra/scripts/consumers.sh"], cwd=SCRIPT.parents[2], capture_output=True, text=True, check=True
    ).stdout
    for walker in (
        "tests/test_scripts_have_tests.py",
        "tests/test_infra_alloy_series.py",
        "tests/test_internal_terms_not_operator_visible.py",
        "tests/test_guidance_guard.py",
        "tests/test_count_list.py",
        "tests/test_config_selectors_are_parsed.py",
        "tests/test_runbook_internal_tokens.py",
        "tests/test_systemd_user_units.py",
        "tests/test_code_prose_citations.py",
        "tests/test_desync_recovery_wiring.py",
        "tests/test_infra_shell_templates_render.py",
        "tests/test_panel_regenerate.py",
        "tests/test_ops_daily.py",
        "tests/test_open_topics_frontmatter.py",
    ):
        assert walker in out.splitlines(), walker
    assert "tests/test_risk_limits.py" not in out.splitlines()


def _direct(repo: pathlib.Path, *paths: str) -> list[str]:
    r = _run(repo, "--direct", *paths)
    assert r.returncode == 0, r.stderr
    return r.stdout.splitlines()


def test_direct_reads_the_repo_path_whole(tmp_path):
    assert "tests/test_by_path.py" in _direct(_direct_repo(tmp_path), _SHARED)


def test_direct_reads_the_repo_path_split_at_its_slashes(tmp_path):
    assert "tests/test_by_split_path.py" in _direct(_direct_repo(tmp_path), _SHARED)


def test_direct_reads_the_dotted_module(tmp_path):
    assert "tests/test_by_dotted.py" in _direct(_direct_repo(tmp_path), _MODULE)


def test_direct_reads_the_from_import(tmp_path):
    assert "tests/test_by_from.py" in _direct(_direct_repo(tmp_path), _MODULE)


def test_direct_reads_a_parenthesised_from_import(tmp_path):
    assert "tests/test_by_paren.py" in _direct(_direct_repo(tmp_path), _MODULE)


def test_direct_reads_the_file_name_joined_to_a_variable_and_not_the_bare_stem(tmp_path):
    lines = _direct(_direct_repo(tmp_path), _MODULE)
    assert "tests/test_by_name.py" in lines and "tests/test_bare_stem.py" not in lines


def test_direct_does_not_read_a_file_name_another_tracked_file_carries(tmp_path):
    assert "tests/test_names_gadget.py" not in _direct(_direct_repo(tmp_path), _SHARED)


def test_direct_does_not_read_the_bare_stem_as_a_word(tmp_path):
    repo = _direct_repo(tmp_path)
    assert "tests/test_bare_stem.py" in _run(repo, _MODULE).stdout.splitlines()
    assert "tests/test_bare_stem.py" not in _direct(repo, _MODULE)


def test_direct_does_not_read_a_longer_name_that_starts_with_the_module_or_path(tmp_path):
    assert "tests/test_longer_names.py" not in _direct(_direct_repo(tmp_path), _MODULE)


def test_direct_lists_only_test_files(tmp_path):
    repo = _direct_repo(tmp_path)
    assert {"tests/helper.py", "infra/scripts/uses.sh"} <= set(_run(repo, _MODULE).stdout.splitlines())
    assert not {"tests/helper.py", "infra/scripts/uses.sh"} & set(_direct(repo, _MODULE))


def test_direct_lists_a_changed_test_file_first(tmp_path):
    assert _direct(_direct_repo(tmp_path), "tests/test_by_path.py") == ["tests/test_by_path.py", "tests/test_a_reader.py"]


def test_direct_prints_no_walker_section(tmp_path):
    repo = _direct_repo(tmp_path)
    assert "tests/test_walks_pkg.py" in _run(repo, _MODULE).stdout.splitlines()
    lines = _direct(repo, _MODULE)
    assert not any(line.startswith("# tree walkers") for line in lines) and "tests/test_walks_pkg.py" not in lines


def test_direct_reads_a_package_init_as_the_package_and_not_its_submodules(tmp_path):
    lines = _direct(_direct_repo(tmp_path), "pkg/area/__init__.py")
    assert "tests/test_by_from.py" in lines and "tests/test_by_dotted.py" not in lines


def test_direct_reads_a_top_level_package_only_in_an_import_statement(tmp_path):
    assert _direct(_direct_repo(tmp_path), "pkg/__init__.py") == ["tests/test_imports_pkg.py"]


def test_direct_without_a_path_is_usage(tmp_path):
    r = _run(_repo(tmp_path), "--direct")
    assert r.returncode == 2 and "usage" in r.stderr


def test_tests_drops_the_non_test_consumers_the_union_lists(tmp_path):
    repo = _repo(tmp_path)
    union = _run(repo, "infra/scripts/thing.sh").stdout.splitlines()
    assert f"{_SKILL_DIR}/SKILL.md" in union
    r = _run(repo, "--tests", "infra/scripts/thing.sh")
    assert r.returncode == 0, r.stderr
    kept = r.stdout.splitlines()
    assert "tests/test_thing_sh.py" in kept and f"{_SKILL_DIR}/SKILL.md" not in kept
    assert kept == [line for line in union if line.startswith("tests/test_") and line.endswith(".py")]
    assert not any(line.startswith("#") for line in kept)


def test_tests_direct_with_no_test_file_exits_2_with_the_stderr_line_and_an_empty_stdout(tmp_path):
    r = _run(_repo(tmp_path), "--tests", "--direct", "infra/scripts/lonely.py")
    assert r.returncode == 2
    assert "consumers: --tests found no test file for infra/scripts/lonely.py" in r.stderr.splitlines()
    assert r.stdout == ""


def test_without_tests_the_union_keeps_its_non_test_consumers(tmp_path):
    r = _run(_repo(tmp_path), "infra/scripts/thing.sh")
    assert r.returncode == 0, r.stderr
    assert f"{_SKILL_DIR}/SKILL.md" in r.stdout.splitlines()
    r = _run(_repo(tmp_path / "again"), "--direct", "infra/scripts/lonely.py")
    assert r.returncode == 0 and r.stdout == ""


# A module directly under tests/ that pytest's prepend import mode also loads by its bare stem, beside a deeper module
# and a file that is no module.
_BARE = {
    "tests/widget_fixtures.py": "WIDGET = 1\n",
    "tests/test_widget_reads.py": "X = 1\n",
    "tests/test_imports_bare.py": "import widget_fixtures\n",
    "tests/test_from_bare.py": "from widget_fixtures import WIDGET\n",
    "tests/test_from_bare_paren.py": "from test_widget_reads import (\n    X,\n)\n",
    "tests/test_names_the_word.py": "NAME = 'widget_fixtures'  # import widget_fixtures_two\n",
    "tests/test_imports_longer.py": "import widget_fixtures_two\nfrom widget_fixtures.sub import y\n",
    "tests/test_imports_deep.py": "import deep.widget_fixtures\n",
    "tests/deep/widget_fixtures.py": "",
    "NOTES.txt": "a\n",
}


def test_direct_reads_a_module_under_tests_imported_by_its_bare_stem(tmp_path):
    repo = tmp_path / "repo"
    for rel, text in _BARE.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text)
    _commit(repo)
    assert _direct(repo, "tests/widget_fixtures.py") == ["tests/test_from_bare.py", "tests/test_imports_bare.py"]
    assert _direct(repo, "tests/test_widget_reads.py") == ["tests/test_widget_reads.py", "tests/test_from_bare_paren.py"]
    assert _direct(repo, "tests/deep/widget_fixtures.py") == []
    assert _direct(repo, "NOTES.txt") == []
