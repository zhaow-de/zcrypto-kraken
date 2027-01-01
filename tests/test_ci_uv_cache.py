import os
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"
SUITE = WORKFLOWS / "test-suite.yml"
WARMER = WORKFLOWS / "uv-cache.yml"
# setup-uv folds the first six into its cache key (`computeKeys` in its src/cache/restore-cache.ts),
# with the runner's OS and its cache-format version; `cache-local-path` decides the path the cache is
# saved under, which a restore must match too, and `working-directory` the directory the glob is read
# from: one differing input splits the two workflows onto caches neither ever restores from the other.
KEY_INPUTS = (
    "python-version",
    "python-arch",
    "cache-dependency-glob",
    "prune-cache",
    "cache-python",
    "cache-suffix",
    "cache-local-path",
    "working-directory",
)
# What setup-uv reads when the matching input is empty: `UV_PYTHON_ARCH` for python-arch, in the key,
# and `UV_CACHE_DIR` for the cache path.
KEY_ENVS = ("UV_PYTHON_ARCH", "UV_CACHE_DIR")
SAVE_WHEN_THE_LOCK_CHANGED = "${{ steps.lock.outputs.changed == 'true' }}"


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _uv_job(workflow: dict) -> dict:
    """The one job that sets uv up."""
    (job,) = [job for job in workflow["jobs"].values() if any("setup-uv" in str(step.get("uses")) for step in job["steps"])]
    return job


def _setup_uv(job: dict) -> dict:
    (step,) = [s for s in job["steps"] if str(s.get("uses", "")).startswith("astral-sh/setup-uv@")]
    return step


def _setup_uv_env(workflow: dict) -> dict:
    job = _uv_job(workflow)
    return {**(workflow.get("env") or {}), **(job.get("env") or {}), **(_setup_uv(job).get("env") or {})}


def test_the_warmer_and_the_suite_compute_the_same_cache_key():
    suite_workflow, warmer_workflow = _load(SUITE), _load(WARMER)
    suite_job, warmer = _uv_job(suite_workflow), _uv_job(warmer_workflow)
    assert suite_job["runs-on"] == warmer["runs-on"]
    suite, warm = _setup_uv(suite_job), _setup_uv(warmer)
    assert suite["uses"] == warm["uses"]
    for name in KEY_INPUTS:
        assert suite.get("with", {}).get(name) == warm.get("with", {}).get(name), name
    suite_env, warm_env = _setup_uv_env(suite_workflow), _setup_uv_env(warmer_workflow)
    for name in KEY_ENVS:
        assert suite_env.get(name) == warm_env.get(name), name
    assert suite["with"]["cache-dependency-glob"] == "uv.lock"


def test_a_lockfile_with_no_cache_of_its_own_starts_from_the_last_one_in_both_workflows():
    for path in (SUITE, WARMER):
        steps = _uv_job(_load(path))["steps"]
        setup = steps.index(_setup_uv({"steps": steps}))
        assert steps[setup]["id"] == "uv", path
        fallback = steps[setup + 1]
        assert set(fallback) == {"if", "uses", "with"}, path
        assert fallback["uses"].startswith("actions/cache/restore@"), path
        assert fallback["if"] == "steps.uv.outputs.cache-hit != 'true'", path
        # The cache's version is a hash of its path, so a path other than setup-uv's own matches nothing it saved.
        assert fallback["with"] == {
            "path": "${{ env.UV_CACHE_DIR }}",
            "key": "${{ steps.uv.outputs.cache-key }}",
            "restore-keys": "setup-uv-",
        }, path
        assert [step.get("run") for step in steps[setup + 2 :]].count("uv sync") == 1, path


def _lock_step_output(tmp_path: Path, *, lockfile_changed: bool, has_base: bool = True) -> str:
    (lock,) = [s for s in _uv_job(_load(SUITE))["steps"] if s.get("id") == "lock"]
    repo = tmp_path / "repo"
    repo.mkdir(parents=True)

    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)

    git("init", "-q")
    (repo / "uv.lock").write_text("base\n")
    git("add", "uv.lock")
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "base")
    if has_base:
        git("update-ref", "refs/remotes/origin/develop", "HEAD")
    if lockfile_changed:
        (repo / "uv.lock").write_text("changed\n")
        git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-am", "the pull request")
    output = tmp_path / "github_output"
    subprocess.run(
        ["bash", "-e", "-c", lock["run"]],
        cwd=repo,
        check=True,
        env={**os.environ, "GITHUB_OUTPUT": str(output)},
    )
    return output.read_text()


def test_a_pull_request_saves_the_cache_only_when_it_changes_the_lockfile(tmp_path):
    job = _uv_job(_load(SUITE))
    step = _setup_uv(job)
    assert step["with"].get("save-cache") == SAVE_WHEN_THE_LOCK_CHANGED
    (lock,) = [s for s in job["steps"] if s.get("id") == "lock"]
    assert job["steps"].index(lock) < job["steps"].index(step)
    assert _lock_step_output(tmp_path / "same", lockfile_changed=False) == "changed=false\n"
    assert _lock_step_output(tmp_path / "moved", lockfile_changed=True) == "changed=true\n"
    assert _lock_step_output(tmp_path / "no-base", lockfile_changed=False, has_base=False) == "changed=true\n"
