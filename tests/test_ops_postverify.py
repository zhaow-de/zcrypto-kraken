"""ops-postverify.sh: verify-by-outcome as one command (spec 00083 D3)."""

import ast
import os
import re
import stat
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "infra" / "scripts" / "ops-postverify.sh"

STUB = """#!/usr/bin/env bash
q="$1"
case "$q" in
  *archive_pull_last_success*) printf '%s\\n' "$ARCHIVE_FRESH_OUT" ;;
  *archive_pull*) printf '%s\\n' "$ARCHIVE_OUT" ;;
  *panel_exit*)   printf '%s\\n' "$PANEL_OUT" ;;
  *mtime*)        printf '%s\\n' "$MTIME_OUT" ;;
  *residual_gap*) printf '%s\\n' "$RESIDUAL_OUT" ;;
  *healable_gap*) printf '%s\\n' "$HEALABLE_OUT" ;;
  *hc_checks*)    printf '%s\\n' "$HC_OUT" ;;
  *tapebars_exit*)    printf '%s\\n' "$TB_EXIT_OUT" ;;
  *tapebars_days_gap*) printf '%s\\n' "$TB_GAP_OUT" ;;
  *tapebars_last_publish*) printf '%s\\n' "$TB_PUBLISH_OUT" ;;
  *vintage_last_ok*) printf '%s\\n' "$VINTAGE_OUT" ;;
  *) echo "unexpected query: $q" >&2; exit 9 ;;
esac
"""

GOOD = {
    "ARCHIVE_OUT": "ops_archive_pull_exit_code\n  {host=zcrypto-ops} = 0",
    # The writer's timer fires at :12 and :42, so a healthy age is under half an hour.
    "ARCHIVE_FRESH_OUT": "query\n  {host=zcrypto-ops} = 1200",
    "PANEL_OUT": "ops_panel_exit_code\n  {host=zcrypto-ops} = 0",
    "MTIME_OUT": "query\n  {host=zcrypto-ops} = 1800",
    "RESIDUAL_OUT": "query\n  {host=zcrypto-ops} = 0",
    "HEALABLE_OUT": "query\n  {host=zcrypto-ops} = 0",
    "HC_OUT": "hc_checks_down_total\n  {host=zcrypto-ops} = 0",
    "TB_EXIT_OUT": "zcrypto_tapebars_exit_code\n  {host=ops} = 0",
    "TB_GAP_OUT": "zcrypto_tapebars_days_gap\n  {host=ops} = 0",
    "TB_PUBLISH_OUT": "query\n  {host=ops} = 3600",
    "VINTAGE_OUT": "query\n  {} = 1000",
}


def run_postverify(tmp_path, overrides):
    stub = tmp_path / "fake-gq.sh"
    stub.write_text(STUB)
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
    env = {**os.environ, **GOOD, **overrides, "ZCRYPTO_GRAFANA_QUERY": str(stub)}
    return subprocess.run([str(SCRIPT)], capture_output=True, text=True, env=env)


def check_lines(out, kind):
    """Count per-check result lines only — the summary line also contains the bare token."""
    return sum(1 for line in out.splitlines() if line.startswith(f"{kind} "))


def test_all_green_passes(tmp_path):
    r = run_postverify(tmp_path, {})
    assert r.returncode == 0
    assert check_lines(r.stdout, "PASS") == 11 and check_lines(r.stdout, "FAIL") == 0


def test_nonzero_exit_code_fails(tmp_path):
    r = run_postverify(tmp_path, {"PANEL_OUT": "ops_panel_exit_code\n  {host=zcrypto-ops} = 1"})
    assert r.returncode == 1
    assert "FAIL" in r.stdout and "panel" in r.stdout.lower()


def test_a_frozen_writer_fails_even_though_the_exit_code_still_reads_zero(tmp_path):
    """THE case the exit code cannot see: one printf block writes both, so a stopped timer leaves it reading a clean zero."""
    r = run_postverify(tmp_path, {"ARCHIVE_FRESH_OUT": "query\n  {host=zcrypto-ops} = 20000"})
    assert r.returncode == 1
    assert "FAIL archive-pull freshness" in r.stdout
    assert "PASS archive-pull exit code (0)" in r.stdout, "the frozen exit code still reads clean; only freshness may fail"


def test_no_series_is_a_fail_never_a_zero(tmp_path):
    r = run_postverify(tmp_path, {"HC_OUT": "hc_checks_down_total\n  (no series)"})
    assert r.returncode == 1
    assert "no series" in r.stdout


def test_stale_reconcile_mtime_fails(tmp_path):
    r = run_postverify(tmp_path, {"MTIME_OUT": "query\n  {host=zcrypto-ops} = 90000"})
    assert r.returncode == 1


def test_counter_bump_fails(tmp_path):
    r = run_postverify(tmp_path, {"RESIDUAL_OUT": "query\n  {host=zcrypto-ops} = 12.5"})
    assert r.returncode == 1


def test_any_bad_series_among_many_fails(tmp_path):
    two = "hc_checks_down_total\n  {name=a} = 0\n  {name=b} = 1"
    r = run_postverify(tmp_path, {"HC_OUT": two})
    assert r.returncode == 1


def test_query_error_is_a_fail(tmp_path):
    stub = tmp_path / "fake-gq.sh"
    stub.write_text("#!/usr/bin/env bash\necho boom >&2\nexit 3\n")
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
    env = {**os.environ, "ZCRYPTO_GRAFANA_QUERY": str(stub)}
    r = subprocess.run([str(SCRIPT)], capture_output=True, text=True, env=env)
    assert r.returncode == 1
    assert check_lines(r.stdout, "FAIL") == 11


def test_tape_bars_nonzero_exit_fails(tmp_path):
    r = run_postverify(tmp_path, {"TB_EXIT_OUT": "zcrypto_tapebars_exit_code\n  {host=ops} = 1"})
    assert r.returncode == 1
    assert "tape-bars exit code" in r.stdout


def test_a_permanent_gap_fails(tmp_path):
    """days_gap > 0 means a settled day fell out of the re-scan window unpublished. Nothing else
    reports it: days_unhealed stops counting that day at exactly the moment it becomes permanent."""
    r = run_postverify(tmp_path, {"TB_GAP_OUT": "zcrypto_tapebars_days_gap\n  {host=ops} = 2"})
    assert r.returncode == 1
    assert "tape-bars permanent gaps" in r.stdout


def test_a_frozen_watermark_fails_even_though_the_sweep_exits_clean(tmp_path):
    """THE case last_success cannot see. A stalled healer leaves every sweep exiting 0 -- the
    not-yet-healed path is a deferral, not a failure -- so exit_code stays 0 while the dataset stops
    growing. Only publish-freshness catches it, which is why this check reads last_PUBLISH."""
    r = run_postverify(
        tmp_path,
        {"TB_PUBLISH_OUT": "query\n  {host=ops} = 200000", "TB_EXIT_OUT": "zcrypto_tapebars_exit_code\n  {host=ops} = 0"},
    )
    assert r.returncode == 1
    assert "publish freshness" in r.stdout
    assert "tape-bars exit code (0)" in r.stdout, "the sweep is clean; only freshness may fail"


def test_a_never_published_tape_bars_fails_rather_than_reading_as_fresh(tmp_path):
    """The runner emits last_publish=0 before the first publish, so time()-0 is a huge number. It
    must FAIL loudly rather than underflow into something that reads fresh."""
    r = run_postverify(tmp_path, {"TB_PUBLISH_OUT": "query\n  {host=ops} = 1786000000"})
    assert r.returncode == 1
    assert "publish freshness" in r.stdout


def test_the_vintage_recorders_liveness_is_one_series_under_25_hours(tmp_path):
    fresh = run_postverify(tmp_path, {"VINTAGE_OUT": "query\n  {} = 1000"})
    assert fresh.returncode == 0
    assert "PASS vintage recorder liveness (s) (1000)" in fresh.stdout

    stale = run_postverify(tmp_path, {"VINTAGE_OUT": "query\n  {} = 90000"})
    assert stale.returncode == 1
    assert "FAIL vintage recorder liveness (s) — 1 series out of bounds (90000)" in stale.stdout

    absent = run_postverify(tmp_path, {"VINTAGE_OUT": "query\n  (no series)"})
    assert absent.returncode == 1
    assert "FAIL vintage recorder liveness (s) — no series" in absent.stdout


def test_header_containing_comparison_cannot_mint_a_value(tmp_path):
    """A header line carrying `== ` -- grafana-query.py echoes the PromQL at column 0 -- must not mint
    a value where no indented series line follows, turning `(no series)` into a false ALL PASS."""
    r = run_postverify(tmp_path, {"RESIDUAL_OUT": "query with increase(x[2h]) == 0\n  (no series)"})
    assert r.returncode == 1
    assert "no series" in r.stdout


def test_counter_names_match_the_exporter():
    """The two increase() queries must name series the exporter publishes -- another name exists
    nowhere and the check reads (no series)."""
    script = SCRIPT.read_text()
    repo = Path(__file__).resolve().parents[1]
    exporter = ast.parse((repo / "cli" / "archive" / "command.py").read_text())
    # `_emit(leg, ...)` publishes `zcrypto_reconcile_<leg>`; a help text can name a leg too, so the source is not searched.
    emitted = {
        c.args[0].value
        for c in ast.walk(exporter)
        if isinstance(c, ast.Call)
        and isinstance(c.func, ast.Name)
        and c.func.id == "_emit"
        and c.args
        and isinstance(c.args[0], ast.Constant)
    }
    (emit,) = (f for f in ast.walk(exporter) if isinstance(f, ast.FunctionDef) and f.name == "_emit")
    # The sample line's f-string, `zcrypto_reconcile_{name}{labels} {value}`, not the `# HELP` and `# TYPE` lines.
    (sample,) = (
        s
        for s in ast.walk(emit)
        if isinstance(s, ast.JoinedStr) and isinstance(s.values[0], ast.Constant) and not s.values[0].value.startswith("#")
    )
    prefix = sample.values[0].value
    assert prefix == "zcrypto_reconcile_" and sample.values[1].value.id == "name", ast.unparse(sample)
    for name in ("zcrypto_reconcile_residual_gap_seconds_total", "zcrypto_reconcile_healable_gap_seconds_total"):
        assert name in re.findall(r"increase\((\w+)\[", script), f"{name} is not a counter this script queries"
        assert name.removeprefix(prefix) in emitted, f"{name} is not a series the exporter emits"
