"""`tests/conftest.py`'s nets keyed on a file set, proven by effect: the conftest that ships is copied into a scratch tree
beside one probe file for each test file of the tree, each covered file among them, and each probe asserts which nets
reached it, none outside its sets. A listing cannot prove it, since a gated net is on every item by name, inside its set
or out."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

CONFTEST = Path(__file__).resolve().parent / "conftest.py"
TESTS = Path(__file__).resolve().parent


def _importing(*modules: str) -> re.Pattern[str]:
    """An import of any of the modules, under each spelling the suite admits: the bare stem pytest's prepend mode loads a
    module under, `tests.<stem>`, and `from tests import <stem>`, a parenthesized list's among them."""
    names = "|".join(modules)
    spellings = (
        rf"^\s*(?:from|import)\s+(?:tests\.)?(?:{names})\b",
        rf"^\s*from\s+tests\s+import\s+(?:\([^)]*?|[^\n(]*?)\b(?:{names})\b",
    )
    return re.compile("|".join(spellings), re.M)


# Each covered file and the nets that reach it, written here rather than read from the conftest, so a set narrowed or
# widened there disagrees with this table; every other test file is reached by none.
COVERED = {
    "test_engine_executor.py": {"executor"},
    "test_engine_executor_boundary.py": {"executor"},
    "test_engine_executor_cache_restore.py": {"executor"},
    "test_engine_executor_equity.py": {"executor"},
    "test_engine_executor_events.py": {"executor"},
    "test_engine_executor_external.py": {"executor"},
    "test_engine_executor_kill.py": {"executor"},
    "test_engine_executor_ladder.py": {"executor"},
    "test_engine_executor_ladder_cancels.py": {"executor"},
    "test_engine_executor_one_door.py": {"executor"},
    "test_engine_executor_plan_walls.py": {"executor"},
    "test_engine_executor_reread.py": {"executor"},
    "test_engine_executor_restart.py": {"executor"},
    "test_engine_executor_restored_intents.py": {"executor"},
    "test_engine_executor_submit.py": {"executor"},
    "test_engine_executor_venue_reads.py": {"executor"},
    "test_engine_executor_watchdog.py": {"executor"},
    "test_engine_executor_withdrawal.py": {"executor"},
    "test_engine_metrics.py": {"executor"},
    "test_ops_daily.py": {"ops_daily"},
    "test_ops_daily_classify.py": {"ops_daily"},
    "test_ops_daily_classify_hosts.py": {"ops_daily"},
    "test_ops_daily_hosts.py": {"ops_daily"},
    "test_ops_daily_readers.py": {"ops_daily"},
    "test_ops_daily_soak.py": {"ops_daily"},
    "test_registry_replay.py": {"research"},
    "test_research_c3_asopr_reentry.py": {"research"},
    "test_research_b1_conditioning.py": {"research", "liquidations"},
    "test_research_b1_hourly_exit.py": {"research", "liquidations"},
    "test_research_b1_hourly_rv.py": {"research", "liquidations"},
    "test_research_b1_volume.py": {"research", "liquidations"},
    "test_research_b2.py": {"research", "liquidations"},
    "test_research_b2_fixtures.py": {"research", "liquidations"},
    "test_research_b2_full.py": {"research", "liquidations"},
    "test_research_b2_liq_derisk_threshold.py": {"research", "liquidations"},
    "test_research_b2_liq_tape_reading.py": {"research", "liquidations"},
    "test_research_b2_overlays.py": {"research", "liquidations"},
    "test_research_b2_reentries.py": {"research", "liquidations"},
    "test_research_b2_rerisk_reading.py": {"research", "liquidations"},
    "test_research_b2_second_signal_reading.py": {"research", "liquidations"},
    "test_research_b2_signal_reading.py": {"research", "liquidations"},
    "test_research_b3_btc_overlay.py": {"research", "liquidations"},
    "test_research_b3_rank_tilt.py": {"research", "liquidations"},
    "test_research_b3_tilt_slow.py": {"research", "liquidations"},
    "test_research_b4_leg_reading.py": {"research", "liquidations"},
    "test_research_b4_ratio_legs.py": {"research", "liquidations"},
    "test_research_b4_sol_noborrow_rolling.py": {"research", "liquidations"},
    "test_research_command.py": {"research", "liquidations"},
    "test_research_command_attempts.py": {"research", "liquidations"},
    "test_research_cost_keywords.py": {"research", "liquidations"},
    "test_research_subjects_contract.py": {"research", "liquidations"},
    "test_research_p1_reprice.py": {"research"},
    "test_research_p1_revalidation.py": {"research"},
    "test_research_p1_revalidation_2.py": {"research"},
    "test_research_p1_revalidation_3.py": {"research"},
    "test_research_r1_coin_ranking.py": {"research"},
    "test_research_s1_short.py": {"research"},
    "test_research_tier6.py": {"research", "liquidations"},
}
# A file importing a net's subject, in any spelling `_importing` reads, borrows the net, but for the files named beside it.
_RESEARCH = _importing("test_research_command", "research_fixtures", "research_b2_fixtures", "research_family_fixtures")
SUBJECTS = {
    "ops_daily": (_importing("test_ops_daily", "ops_daily_fixtures"), ()),
    "research": (_RESEARCH, ()),
    "executor": (_importing("test_engine_executor", "engine_executor_builders"), ()),
    # These borrow helpers alone, and the replay reads the real liquidations blocks the net drops.
    "liquidations": (
        _RESEARCH,
        (
            "test_registry_replay.py",
            "test_research_c3_asopr_reentry.py",
            "test_research_p1_reprice.py",
            "test_research_p1_revalidation.py",
            "test_research_p1_revalidation_2.py",
            "test_research_p1_revalidation_3.py",
            "test_research_r1_coin_ranking.py",
            "test_research_s1_short.py",
        ),
    ),
}
# Each net's stand-in subject in a probe file, and what holds of it once the net has run.
PROBES = {
    "ops_daily": (
        "ops_daily = types.SimpleNamespace(STATEMENTS=None, MEMO=None, soak_run=None, read_rolling_head=None)",
        (
            "ops_daily.STATEMENTS is not None",
            "ops_daily.MEMO is not None",
            "getattr(ops_daily.soak_run, '__name__', None) == 'refuse'",
            "getattr(ops_daily.read_rolling_head, '__name__', None) == 'passing'",
        ),
    ),
    "research": (
        "import cli.research.command as research_command\nfrom cli.registry import budget",
        (
            "research_command._REGISTRY.name == 'unanchored-registry.jsonl'",
            "research_command._LEDGER.name == 'unanchored-ledger.jsonl'",
            "research_command._tree_state.__name__ == '<lambda>'",
            "budget.BUCKET_OF.get('STUB', 0) is None",
        ),
    ),
    "liquidations": ("from cli.data import sync", ("sync._sidecar_by_dataset.__name__ == '<lambda>'",)),
    "executor": (
        "import logging\n\nimport cli.engine.execgate as execgate\nimport cli.engine.executor as executor_module",
        (
            "execgate._installed_nautilus_version.__name__ == '<lambda>'",
            "executor_module.read_venue_orders.__name__ == '_refuse'",
            "[type(h).__name__ for h in logging.getLogger('zcrypto.engine.executor').handlers].count('_Collect') == 2",
        ),
    ),
}


def _probed() -> list[str]:
    """Every test file of the tree and every covered name: a set widened onto any file the tree holds meets a probe that
    expects no net there."""
    return sorted({path.name for path in TESTS.glob("test_*.py")} | set(COVERED))


def _probe(nets: set[str]) -> str:
    head = "import types\n\n" + "\n".join(setup for setup, _ in PROBES.values()) + "\n\n\ndef test_the_nets():\n"
    return head + "".join(
        f"    assert ({check}) is {net in nets}, {check!r}\n" for net, (_, checks) in PROBES.items() for check in checks
    )


def test_each_net_reaches_the_files_of_its_set_and_no_other(tmp_path):
    (tmp_path / "conftest.py").write_text(CONFTEST.read_text())
    names = _probed()
    for name in names:
        (tmp_path / name).write_text(_probe(COVERED.get(name, set())))
    run = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--rootdir", str(tmp_path)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert run.returncode == 0 and f"{len(names)} passed" in run.stdout, run.stdout + run.stderr


def test_every_test_file_that_imports_a_nets_subject_sits_in_its_set():
    stray = sorted(
        (path.name, net)
        for path in TESTS.glob("test_*.py")
        for net, (form, exempt) in SUBJECTS.items()
        if path.name not in exempt and form.search(path.read_text()) and net not in COVERED.get(path.name, set())
    )
    assert stray == []


def test_the_subject_scan_sees_each_spelling_of_an_import():
    form = _importing("test_widget", "widget_fixtures")
    seen = (
        "import test_widget\n",
        "from widget_fixtures import X\n",
        "from tests.test_widget import X\n",
        "import tests.widget_fixtures as w\n",
        "from tests import widget_fixtures\n",
        "from tests import kit, test_widget as w\n",
        "from tests import (\n    kit,\n    widget_fixtures,\n)\n",
    )
    unseen = (
        "from tests import kit\nNAME = 'widget_fixtures'\n",
        "import widget_fixtures_two\n",
        "from tests import test_widgets\n",
    )
    assert [bool(form.search(text)) for text in seen + unseen] == [True] * len(seen) + [False] * len(unseen)
