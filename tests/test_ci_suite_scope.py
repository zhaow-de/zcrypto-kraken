from __future__ import annotations

import copy
import json
import os
import re
import shlex
import subprocess
from pathlib import Path

import pytest
import yaml
from _pytest.config.findpaths import determine_setup

REPO = Path(__file__).resolve().parents[1]
SUITE = REPO / ".github" / "workflows" / "test-suite.yml"
HARNESS = "tests/test_cache_restart.py"
# Each test runs in one of the matrix's parts as far as the parts' command lines, PYTEST_ADDOPTS in the workflow's env and
# the ini file pytest reads decide it, each held by a case below; that the parts of one `--shard` count are disjoint and
# whole is held by tests/test_shards.py, and tests/conftest.py's slow-case deselection by tests/test_slow_ledger.py.
# The dests of the options that select no test. Any other option a part gives but the split case's expected `-m`,
# `--ignore` and `--shard` fails that case, until a reader who has judged it selects nothing adds its dest here.
_SELECTS_NOTHING = {"numprocesses", "dist", "maxschedchunk", "maxfail", "durations"}
# The ini keys that select no test. Any other key but `addopts`, which the ini case holds whole, fails that case
# until a reader who has judged it selects nothing adds it here.
_INI_SELECTS_NOTHING = {"markers"}


def _jobs() -> dict[str, dict]:
    return yaml.safe_load(SUITE.read_text(encoding="utf-8"))["jobs"]


def _steps() -> list[dict]:
    return [step for job in _jobs().values() for step in job["steps"]]


def _pytest_argvs() -> list[list[str]]:
    """Each matrix entry's pytest command line, its `${{ matrix.<key> }}` filled in as GitHub fills it."""
    job = _jobs()["part"]
    (step,) = [step for step in _steps() if "pytest" in str(step.get("run", ""))]
    assert step in job["steps"], step
    argvs = []
    for entry in job["strategy"]["matrix"]["include"]:
        line = re.sub(r"\$\{\{ matrix\.(\w+) \}\}", lambda found: entry[found[1]], step["run"])
        assert "${{" not in line, line
        argvs.append(shlex.split(line))
    return argvs


def _markexpr(argv: list[str]) -> str | None:
    """The expression pytest applies: the last of its `-m`/`--markexpr` spellings."""
    found = None
    for i, arg in enumerate(argv):
        if arg in ("-m", "--markexpr"):
            found = argv[i + 1]
        elif arg.startswith("--markexpr="):
            found = arg.split("=", 1)[1]
        elif arg.startswith("-m") and not arg.startswith("--") and len(arg) > 2:
            found = arg[2:]
    return found


def _selections(pytestconfig: pytest.Config, argv: list[str]) -> list[tuple[str, object]]:
    """What pytest's own parser takes from a part's argv: each option as (dest, value), but those `_SELECTS_NOTHING`
    names, and the part's paths as `file_or_dir`, sorted. The parse is pytest's, so a spelling is read as pytest reads
    it and an option pytest does not define raises its UsageError; a copy of the parser records each option as it
    takes it, so an `-m` that a later one overrides is still seen."""
    taken: list[tuple[str, object]] = []
    parser = copy.copy(pytestconfig._parser.optparser)
    convert = parser._get_values

    def take(action, strings):
        value = convert(action, strings)
        taken.append((action.dest, value))
        return value

    parser._get_values = take
    parser.parse_intermixed_args(argv[3:])
    return sorted(((dest, value) for dest, value in taken if dest not in _SELECTS_NOTHING), key=repr)


def _naming(node: object, name: str, at: str = "") -> list[str]:
    """Each place in a parsed YAML document whose key is `name` or whose string value contains it, as a path."""
    if isinstance(node, dict):
        found = []
        for key, value in node.items():
            here = f"{at}.{key}"
            found += [here] if key == name else []
            found += _naming(value, name, here)
        return found
    if isinstance(node, list):
        return [*_naming(item, name, f"{at}[{i}]") for i, item in enumerate(node)]
    return [at] if isinstance(node, str) and name in node else []


def test_each_part_deselects_the_retired_cases():
    argvs = _pytest_argvs()
    assert argvs, _steps()
    for argv in argvs:
        assert argv[:3] == ["uv", "run", "pytest"], argv
        assert _markexpr(argv) == "not retired", argv


def test_no_part_measures_coverage():
    for argv in _pytest_argvs():
        assert not [arg for arg in argv if arg.startswith("--cov")], argv


def test_no_step_reaches_coveralls():
    assert not [step for step in _steps() if "coveralls" in json.dumps(step).lower()]


def test_the_parts_are_every_shard_of_the_harness_and_every_shard_of_the_rest(pytestconfig):
    selections = [_selections(pytestconfig, argv) for argv in _pytest_argvs()]
    counts = {"harness": 0, "rest": 0}
    for selection in selections:
        counts["harness" if ("file_or_dir", [HARNESS]) in selection else "rest"] += 1
    assert all(counts.values()), counts
    harness, rest = counts["harness"], counts["rest"]
    expected = [
        *([("file_or_dir", [HARNESS]), ("markexpr", "not retired"), ("shard", (k, harness))] for k in range(1, harness + 1)),
        *(
            [("file_or_dir", []), ("ignore", HARNESS), ("markexpr", "not retired"), ("shard", (k, rest))]
            for k in range(1, rest + 1)
        ),
    ]
    assert sorted(selections, key=repr) == sorted(expected, key=repr)
    assert (REPO / HARNESS).is_file()


def test_no_part_passes_with_its_cases_unrun_or_red():
    # An `if:` or a `continue-on-error` on the job or a step passes the part with the cases unrun or red, and a matrix key
    # beside `include` can drop an entry.
    part = _jobs()["part"]
    assert set(part) == {"name", "runs-on", "permissions", "strategy", "steps"}, part
    assert set(part["strategy"]) == {"fail-fast", "matrix"}, part["strategy"]
    assert set(part["strategy"]["matrix"]) == {"include"}, part["strategy"]["matrix"]
    for step in part["steps"]:
        # The package cache's fallback alone is conditional: unrun, `uv sync` downloads what it would have restored.
        conditional = {"if"} if str(step.get("uses")).startswith("actions/cache/restore@") else set()
        assert set(step) <= {"id", "name", "run", "uses", "with"} | conditional, step


def test_the_required_check_passes_only_when_every_part_succeeded():
    jobs = _jobs()
    assert set(jobs) == {"part", "suite"}
    check = jobs["suite"]
    assert set(check) == {"name", "needs", "if", "runs-on", "permissions", "steps"}, check
    assert (check["name"], check["needs"], check["if"]) == ("Full test suite", "part", "always()")
    (step,) = check["steps"]
    assert set(step) == {"run", "env"}, step
    assert step["env"] == {"PARTS": "${{ needs.part.result }}"}
    passes = {
        result: subprocess.run(["bash", "-e", "-c", step["run"]], env={**os.environ, "PARTS": result}).returncode == 0
        for result in ("success", "failure", "cancelled", "skipped", "")
    }
    assert passes == {"success": True, "failure": False, "cancelled": False, "skipped": False, "": False}


def test_the_workflow_sets_no_pytest_addopts_on_itself_a_job_or_any_step():
    # A string naming it counts too: a `run` that writes it to `$GITHUB_ENV` sets it for every later step.
    found = _naming(yaml.safe_load(SUITE.read_text(encoding="utf-8")), "PYTEST_ADDOPTS")
    assert not found, f"PYTEST_ADDOPTS gives a part's pytest options the split case never reads, at {found}"


def test_each_part_reads_its_ini_from_pyproject_whose_addopts_is_strict_markers_alone(pytestconfig):
    for argv in _pytest_argvs():
        paths = dict(_selections(pytestconfig, argv))["file_or_dir"]
        # pytest's own search, as `Config.parse` calls it; `-c`, `-o` and `--rootdir` on a part fail the split case.
        _, inipath, inicfg, _ = determine_setup(
            inifile=None, override_ini=None, args=[str(REPO / path) for path in paths], rootdir_cmd_arg=None, invocation_dir=REPO
        )
        assert inipath == REPO / "pyproject.toml", (
            f"{argv}: pytest reads its ini from {inipath}, so pyproject.toml's addopts and keys held here no longer reach that part"
        )
        held = {key: value.value for key, value in inicfg.items() if key not in _INI_SELECTS_NOTHING}
        assert held == {"addopts": ["--strict-markers"]}, (
            f"{argv}: the ini's addopts reach the part's pytest ahead of its argv, and a key outside `_INI_SELECTS_NOTHING` "
            f"may change what it collects: {held}"
        )
