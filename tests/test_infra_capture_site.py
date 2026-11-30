"""The capture site's converge guards: the capture role's preflights and its pair, canary and pins gates, `site.yml`'s
run-tag, engine-window and window-record guards, the docker daemon.json acknowledgement and its handler, the
bootstrap plays' guards and the fresh-node preview guards.

The files its tests read: `infra/ansible/roles/capture/tasks/main.yml`, `infra/ansible/roles/engine/defaults/main.yml`,
`infra/ansible/site.yml`, `infra/ansible/bootstrap.yml`, `infra/ansible/roles/docker/tasks/main.yml`,
`infra/ansible/roles/docker/handlers/main.yml`, `infra/ansible/roles/base/tasks/main.yml`,
`infra/ansible/roles/chrony/tasks/main.yml`, `infra/ansible/roles/chrony/handlers/main.yml`,
`infra/ansible/roles/fail2ban/tasks/main.yml`, `infra/ansible/roles/fail2ban/handlers/main.yml`,
`infra/ansible/roles/firewall/tasks/main.yml`, `infra/ansible/roles/firewall/handlers/main.yml`,
`infra/ansible/roles/hc/tasks/main.yml`, `infra/ansible/roles/ops/tasks/main.yml` and
`infra/scripts/deploy-log-audit.py`; each is named here so `infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import importlib.util
import json
import re
import time
from pathlib import Path

import pytest
from ansible.parsing.dataloader import DataLoader
from ansible.template import Templar

from tests.ansible_tasks import (
    ANSIBLE,
    BOUNDARY,
    CAPTURE,
    REPO,
    _first_balanced_group,
    assert_that,
    find_task,
    load_tasks,
    task_index,
    truthy,
    when_conditions,
)
from tests.test_alloy_version import alloy_version

DIGEST_OK = {"capture_digest_probe": {"rc": 0}}
DIGEST_MISSING = {"capture_digest_probe": {"rc": 1}}


def test_capture_digest_preflight_refuses_unpulled_digest():
    task = find_task(load_tasks(CAPTURE), "preflight — refuse a digest the host has not pulled")
    assert not truthy(assert_that(task), DIGEST_MISSING)
    assert truthy(assert_that(task), DIGEST_OK)


PAIR_BASE = {"capture_pairs": ["BTC/EUR", "ETH/EUR", "XRP/BTC"]}


def test_capture_pairs_must_be_non_empty():
    task = find_task(load_tasks(CAPTURE), "refuse an empty capture pair list")
    assert not truthy(assert_that(task), {"capture_pairs": []})
    assert truthy(assert_that(task), PAIR_BASE)


def test_pair_add_order_refuses_a_pair_the_primary_lacks():
    task = find_task(load_tasks(CAPTURE), "pair-add order — refuse a pair the primary does not already carry")
    refuse = {**PAIR_BASE, "capture_primary_pairs": ["BTC/EUR", "ETH/EUR"]}
    ok = {**PAIR_BASE, "capture_primary_pairs": ["BTC/EUR", "ETH/EUR", "XRP/BTC"]}
    assert not truthy(assert_that(task), refuse)
    assert truthy(assert_that(task), ok)


CANARY_BASE = {
    "capture_image_digest": "sha256:" + "c" * 64,
    "capture_secondary_digest_probe": {"stdout": "ghcr.io/zhaow-de/zcrypto-capture@sha256:" + "0" * 64},
}


@pytest.mark.parametrize(
    ("override", "expected"),
    [("", False), ("true", False), ("yes", False), ("short", False), ("secondary down, rolling back after incident", True)],
)
def test_canary_parity_override_semantics(override, expected):
    task = find_task(load_tasks(CAPTURE), "canary parity — refuse a primary re-pin the secondary has not baked")
    variables = {**CANARY_BASE, "canary_override": override}
    assert truthy(assert_that(task), variables) is expected


def test_canary_parity_passes_when_secondary_runs_the_candidate():
    task = find_task(load_tasks(CAPTURE), "canary parity — refuse a primary re-pin the secondary has not baked")
    ok = {
        "capture_image_digest": "sha256:" + "c" * 64,
        "capture_secondary_digest_probe": {"stdout": "ghcr.io/zhaow-de/zcrypto-capture@sha256:" + "c" * 64},
        "canary_override": "",
    }
    assert truthy(assert_that(task), ok)


# An UNREACHABLE secondary registers a result with no `stdout`, which `ignore_unreachable: true`
# exists to allow. Two halves refuse there: the assert's `when:` is `is not skipped` -- `stdout is
# defined` would SKIP the guard on the one host it cannot read -- and the parity expression's
# `| default('')` supplies the empty string there is nothing to match in.
CANARY_PARITY = "canary parity — refuse a primary re-pin the secondary has not baked"
CANARY_UNREACHABLE = {"unreachable": True, "msg": "Failed to connect to the host via ssh"}
CANARY_SKIPPED = {"skipped": True, "skip_reason": "Conditional result was False"}
# the `when:` reads host membership, so the scoping vars belong in these fixtures too
CANARY_HOST = {
    "inventory_hostname": "zcrypto",
    "groups": {"engine_host": ["zcrypto"], "capture_host": ["zcrypto", "zcrypto-red"]},
    "capture_image_digest": "sha256:" + "c" * 64,
}


def test_canary_parity_refuses_an_unreachable_secondary():
    task = find_task(load_tasks(CAPTURE), CANARY_PARITY)
    variables = {**CANARY_HOST, "capture_secondary_digest_probe": CANARY_UNREACHABLE, "canary_override": ""}
    assert truthy(when_conditions(task), variables), "the probe RAN (unreachable is not skipped) -- the assert must evaluate"
    assert not truthy(assert_that(task), variables), "an unreadable secondary must refuse, never pass open"


def test_canary_parity_gate_stands_down_only_on_a_genuinely_skipped_probe():
    # The converse of the test above: a probe that never ran (not a re-pin) leaves the assert with no
    # subject, and `is not skipped` is what tells the two states apart.
    task = find_task(load_tasks(CAPTURE), CANARY_PARITY)
    variables = {**CANARY_HOST, "capture_secondary_digest_probe": CANARY_SKIPPED, "canary_override": ""}
    assert not truthy(when_conditions(task), variables)


def test_canary_parity_unreachable_secondary_still_routes_through_the_override():
    # Fail-closed must not mean unbypassable: the documented escape is the reason-required override,
    # the same one a stale secondary uses -- no separate unreachable-only path.
    task = find_task(load_tasks(CAPTURE), CANARY_PARITY)
    base = {**CANARY_HOST, "capture_secondary_digest_probe": CANARY_UNREACHABLE}
    assert not truthy(assert_that(task), {**base, "canary_override": "true"})
    assert truthy(assert_that(task), {**base, "canary_override": "secondary unreachable, incident rollback"})


PINS_BASE = {"capture_running_digest_probe": {"stdout": "ghcr.io/zhaow-de/zcrypto-capture@sha256:" + "a" * 64}}
PINS_FILE_WITH = "| capture | zcrypto | `" + "a" * 12 + "` | 2026-08-02 | prior |"
PINS_FILE_WITHOUT = "| capture | zcrypto | `" + "b" * 12 + "` | 2026-08-02 | prior |"


@pytest.mark.parametrize(
    ("pins_text", "override", "expected"),
    [
        (PINS_FILE_WITH, "", True),
        (PINS_FILE_WITHOUT, "", False),
        (PINS_FILE_WITHOUT, "true", False),
        (PINS_FILE_WITHOUT, "emergency: pins file unreachable, recorded after", True),
    ],
)
def test_pins_recording_semantics(pins_text, override, expected):
    task = find_task(load_tasks(CAPTURE), "pins recording — refuse to replace a digest fleet-pins.md does not record")
    variables = {**PINS_BASE, "capture_fleet_pins_text": pins_text, "pins_override": override}
    assert truthy(assert_that(task), variables) is expected


# --- spec 00082 D1's second half: an ACCEPTED override must reach the play log. The echo's `when:`
# is the assert's scoping AND the override fragment AND the primary condition NEGATED -- an echo
# firing whenever the override is merely PRESENT would log a "why" on runs that overrode nothing.
CANARY_ECHO_BASE = {
    "inventory_hostname": "zcrypto",
    "groups": {"engine_host": ["zcrypto"], "capture_host": ["zcrypto", "zcrypto-red"]},
    "capture_image_digest": "sha256:" + "c" * 64,
}
CANARY_STALE = {"stdout": "ghcr.io/zhaow-de/zcrypto-capture@sha256:" + "0" * 64}
CANARY_BAKED = {"stdout": "ghcr.io/zhaow-de/zcrypto-capture@sha256:" + "c" * 64}
CANARY_REASON = "secondary down, rolling back after incident"


@pytest.mark.parametrize(
    ("probe", "override", "expected"),
    [
        (CANARY_STALE, CANARY_REASON, True),  # override accepted over a failing parity -> echo the why
        (CANARY_STALE, "", False),  # no override -> the assert refused; there is no why to echo
        (CANARY_BAKED, CANARY_REASON, False),  # parity passes -> nothing was overridden
    ],
)
def test_canary_override_echo_fires_only_on_an_accepted_override(probe, override, expected):
    task = find_task(load_tasks(CAPTURE), "canary override accepted — the reason, on the record")
    variables = {**CANARY_ECHO_BASE, "capture_secondary_digest_probe": probe, "canary_override": override}
    assert truthy(when_conditions(task), variables) is expected


PINS_ECHO_BASE = {
    "capture_running_digest_probe": {"rc": 0, "stdout": "ghcr.io/zhaow-de/zcrypto-capture@sha256:" + "a" * 64},
}
PINS_REASON = "emergency: pins file unreachable, recorded after"


@pytest.mark.parametrize(
    ("pins_text", "override", "expected"),
    [
        (PINS_FILE_WITHOUT, PINS_REASON, True),  # override accepted over an unrecorded pin -> echo the why
        (PINS_FILE_WITHOUT, "", False),  # no override -> the assert refused; there is no why to echo
        (PINS_FILE_WITH, PINS_REASON, False),  # the pin IS recorded -> nothing was overridden
    ],
)
def test_pins_override_echo_fires_only_on_an_accepted_override(pins_text, override, expected):
    task = find_task(load_tasks(CAPTURE), "pins override accepted — the reason, on the record")
    variables = {**PINS_ECHO_BASE, "capture_fleet_pins_text": pins_text, "pins_override": override}
    assert truthy(when_conditions(task), variables) is expected


SITE = ANSIBLE / "site.yml"


def test_every_engine_window_guard_task_also_gates_a_cache_link_converge():
    play = next(p for p in load_tasks(SITE) if p.get("hosts") == "engine_host")
    guarded = [t["name"] for t in play["pre_tasks"] if "engine" in t.get("tags", [])]
    assert WINDOW in guarded and len(guarded) >= 4, guarded
    assert all("cache-link" in t.get("tags", []) for t in play["pre_tasks"] if t["name"] in guarded), [
        (t["name"], t.get("tags")) for t in play["pre_tasks"] if t["name"] in guarded
    ]
    link = next(r for r in play["roles"] if r.get("role") == "cache_link")
    assert not truthy(when_conditions(link), {"ansible_run_tags": ["all"], "ansible_skip_tags": ["engine"]})
    assert truthy(when_conditions(link), {"ansible_run_tags": ["all"], "ansible_skip_tags": []})
    assert truthy(when_conditions(link), {"ansible_run_tags": ["cache-link"], "ansible_skip_tags": []})


# ansible-core hands a task these tags as tuples; a condition written for one sequence type
# fails the other type's cases.
TAG_SEQUENCES = pytest.mark.parametrize("seq", [tuple, list])


def _tags(seq, run: list[str], skip: list[str]) -> dict:
    return {"ansible_run_tags": seq(run), "ansible_skip_tags": seq(skip)}


# --- guard 4 tightened (spec 00083 D7): only --skip-tags forms naming engine satisfy it ----------


def _untag_guard():
    tasks = load_tasks(SITE)
    return find_task(tasks, "refuse an un-tagged run on the live primary")


@TAG_SEQUENCES
def test_unrelated_skip_tags_now_refused(seq):
    assert not truthy(assert_that(_untag_guard()), _tags(seq, ["all"], ["something-else"]))


@TAG_SEQUENCES
def test_skip_tags_engine_passes(seq):
    assert truthy(assert_that(_untag_guard()), _tags(seq, ["all"], ["engine"]))


@TAG_SEQUENCES
def test_explicit_tags_still_pass(seq):
    assert truthy(assert_that(_untag_guard()), _tags(seq, ["capture"], []))


@TAG_SEQUENCES
def test_bare_run_still_refused(seq):
    assert not truthy(assert_that(_untag_guard()), _tags(seq, ["all"], []))


@TAG_SEQUENCES
@pytest.mark.parametrize(
    ("run", "skip", "passes"),
    [
        (["all", "capture"], [], False),
        (["all", "capture"], ["engine"], True),
        (["capture", "engine"], [], True),
        (["tagged"], [], False),
        (["tagged"], ["engine"], True),
        (["tagged", "capture"], [], False),
    ],
    ids=[
        "all-and-capture",
        "all-and-capture-skipping-engine",
        "capture-and-engine",
        "tagged-alone",
        "tagged-alone-skipping-engine",
        "tagged-and-capture",
    ],
)
def test_all_or_tagged_among_the_run_tags_is_refused_unless_engine_is_skipped(seq, run, skip, passes):
    assert truthy(assert_that(_untag_guard()), _tags(seq, run, skip)) is passes


WINDOW = "engine window — refuse a converge outside the inter-cycle gap"


@pytest.mark.parametrize(
    ("since_boundary", "override", "expected"),
    [
        (1900, "", True),  # inside the gap
        (900, "", False),  # completion window [B, B+30min] may still be running
        (13900, "", False),  # within 15 min of the next boundary
        (900, "true", False),  # boolean override refused
        (900, "yes", False),  # I4: every canonical boolean spelling refused
        (900, "short", False),  # I4: sub-9-char fragment refused
        (900, "cycle confirmed complete, converging late on purpose", True),
    ],
)
def test_engine_window_guard(since_boundary, override, expected):
    task = find_task(load_tasks(SITE), WINDOW)
    variables = {
        "engine_epoch_probe": {"stdout": str(1754265600 + since_boundary)},  # 1754265600 % 14400 == 0
        "engine_window_override": override,
    }
    assert truthy(assert_that(task), variables) is expected


# The two floors ARE the guard -- 1800 s (the cycle-completion window [B, B+30 min] may still be
# running) and 900 s (a play's work above the audit's close, which the test below holds).
# These fixtures sit ON the comparison boundary, which is the only place a constant is pinned.
@pytest.mark.parametrize(
    ("since_boundary", "expected"),
    [
        (1799, False),  # one second short of the floor
        (1800, True),  # the floor itself is open: `>= 1800`
        (13500, True),  # until_next == 900 exactly -- inclusive on that side too: `>= 900`
        (13501, False),  # until_next == 899
    ],
)
def test_engine_window_floors_are_pinned_at_their_exact_constants(since_boundary, expected):
    task = find_task(load_tasks(SITE), WINDOW)
    variables = {
        "engine_epoch_probe": {"stdout": str(1754265600 + since_boundary)},
        "engine_window_override": "",
    }
    assert truthy(assert_that(task), variables) is expected


# The assert reads the clock before the engine role runs and the engine restarts at the play's end, while the
# deploy-log audit judges the row's `ts`, written once the play has finished: the assert's close must stand a play's
# work above the audit's, or a converge the assert admits lands a row the audit counts outside the gap.
PLAY_WORK_ALLOWANCE_SECONDS = 300


def _deploy_log_audit():
    spec = importlib.util.spec_from_file_location("deploy_log_audit_window", REPO / "infra" / "scripts" / "deploy-log-audit.py")
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    return audit


def test_a_play_the_window_admits_last_still_finishes_inside_the_audits_gap():
    task = find_task(load_tasks(SITE), WINDOW)
    closes = re.findall(r"14400 - \(\(engine_epoch_probe\.stdout \| int\) % 14400\) >= (\d+)\)", " ".join(assert_that(task)))
    assert len(closes) == 1, closes
    close = int(closes[0])
    last_admitted_start = 1754265600 + 14400 - close
    assert truthy(assert_that(task), {"engine_epoch_probe": {"stdout": str(last_admitted_start)}, "engine_window_override": ""})

    audit = _deploy_log_audit()
    assert close - audit._BEFORE_BOUNDARY_SECONDS >= PLAY_WORK_ALLOWANCE_SECONDS
    finished = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(last_admitted_start + PLAY_WORK_ALLOWANCE_SECONDS))
    assert audit.inside_gap(finished)


def _window_guard():
    tasks = load_tasks(SITE)
    return find_task(tasks, "engine window — refuse a converge outside the inter-cycle gap")


def test_floor_drops_to_completion_plus_300():
    guard = _window_guard()
    v = {
        "engine_epoch_probe": {"stdout": str(BOUNDARY + 500)},  # B+500: inside old refusal window
        "engine_cycle_epoch_probe": {"rc": 0, "stdout": str(BOUNDARY + 108)},  # completed 08:01:48
        "engine_window_override": "",
    }
    assert truthy(assert_that(guard), v)  # 500 >= 108+300 -> allowed early


def test_floor_still_refuses_before_completion_plus_300():
    guard = _window_guard()
    v = {
        "engine_epoch_probe": {"stdout": str(BOUNDARY + 300)},
        "engine_cycle_epoch_probe": {"rc": 0, "stdout": str(BOUNDARY + 108)},
        "engine_window_override": "",
    }
    assert not truthy(assert_that(guard), v)  # 300 < 408


def test_failed_probe_keeps_conservative_floor():
    guard = _window_guard()
    v = {
        "engine_epoch_probe": {"stdout": str(BOUNDARY + 500)},
        "engine_cycle_epoch_probe": {"rc": 1, "stdout": ""},
        "engine_window_override": "",
    }
    assert not truthy(assert_that(guard), v)  # rc!=0 -> floor stays B+1800


def test_garbage_stdout_keeps_conservative_floor():
    guard = _window_guard()
    v = {
        "engine_epoch_probe": {"stdout": str(BOUNDARY + 500)},
        "engine_cycle_epoch_probe": {"rc": 0, "stdout": "Traceback (most recent call last)"},
        "engine_window_override": "",
    }
    assert not truthy(assert_that(guard), v)


# This fixture pins the `{10}` in the stdout regex: under `^[0-9]+$` a short all-digit token parses
# as a floor in the distant past, i.e. no floor at all.
def test_short_all_digit_stdout_keeps_conservative_floor():
    guard = _window_guard()
    v = {
        "engine_epoch_probe": {"stdout": str(BOUNDARY + 500)},
        "engine_cycle_epoch_probe": {"rc": 0, "stdout": "99"},
        "engine_window_override": "",
    }
    assert not truthy(assert_that(guard), v)


# The floor FOLLOWS the journal in both directions — it is not a monotone relaxation of B+1800.
# A cycle that itself ran long (completed_at = B+1700) puts the floor at B+2000, ABOVE the fixed
# one: the 5 min of post-completion clearance is unconditional, and refusing at B+1900 there is the
# point, not a bug.
def test_a_long_running_cycle_raises_the_floor_above_the_fixed_1800():
    guard = _window_guard()
    v = {
        "engine_epoch_probe": {"stdout": str(BOUNDARY + 1900)},
        "engine_cycle_epoch_probe": {"rc": 0, "stdout": str(BOUNDARY + 1700)},
        "engine_window_override": "",
    }
    assert not truthy(assert_that(guard), v)  # 1900 >= 1800, but 1900 < 1700+300 -> refuse


def test_the_raised_floor_opens_at_completion_plus_300_exactly():
    guard = _window_guard()
    v = {
        "engine_epoch_probe": {"stdout": str(BOUNDARY + 2000)},
        "engine_cycle_epoch_probe": {"rc": 0, "stdout": str(BOUNDARY + 1700)},
        "engine_window_override": "",
    }
    assert truthy(assert_that(guard), v)  # inclusive on the raised floor too: `>=`


def test_undefined_probe_keeps_conservative_floor():
    guard = _window_guard()
    v = {"engine_epoch_probe": {"stdout": str(BOUNDARY + 500)}, "engine_window_override": ""}
    assert not truthy(assert_that(guard), v)


def test_ceiling_unchanged():
    guard = _window_guard()
    v = {
        "engine_epoch_probe": {"stdout": str(BOUNDARY + 14400 - 300)},  # last 5 min
        "engine_cycle_epoch_probe": {"rc": 0, "stdout": str(BOUNDARY + 108)},
        "engine_window_override": "",
    }
    assert not truthy(assert_that(guard), v)


def test_old_floor_still_passes_after_1800_without_journal():
    guard = _window_guard()
    v = {
        "engine_epoch_probe": {"stdout": str(BOUNDARY + 1800)},
        "engine_cycle_epoch_probe": {"rc": 1, "stdout": ""},
        "engine_window_override": "",
    }
    assert truthy(assert_that(guard), v)


def test_journal_probe_path_matches_the_engine_role_default():
    """The journal path site.yml probes must be the engine role's `engine_state_dir` default — the
    literal there is deliberate, and a relocated default would leave the probe failing forever, the
    window floor permanently conservative, and the guard still reading as working."""
    site_text = SITE.read_text()
    defaults = (SITE.parent / "roles" / "engine" / "defaults" / "main.yml").read_text()
    m = re.search(r"^engine_state_dir:\s*(\S+)", defaults, re.M)
    assert m, "engine_state_dir vanished from the engine role defaults"
    assert f"{m.group(1)}/journal/" in site_text


# --- when-scoping: a mis-scoped guard fires on the wrong host, or never.
def test_untagged_refusal_scopes_to_engine_host_members_only():
    task = find_task(load_tasks(SITE), "refuse an un-tagged run on the live primary")
    on_primary = {"inventory_hostname": "zcrypto", "groups": {"engine_host": ["zcrypto"]}}
    on_secondary = {"inventory_hostname": "zcrypto-red", "groups": {"engine_host": ["zcrypto"]}}
    assert truthy(when_conditions(task), on_primary)
    assert not truthy(when_conditions(task), on_secondary)


def test_canary_probe_activates_only_on_an_actual_repin():
    task = find_task(load_tasks(CAPTURE), "probe — the secondary's running capture digest (canary parity)")
    base = {
        "inventory_hostname": "zcrypto",
        "groups": {"engine_host": ["zcrypto"], "capture_host": ["zcrypto", "zcrypto-red"]},
    }
    repin = {
        **base,
        "capture_image_digest": "sha256:" + "c" * 64,
        "capture_primary_running_probe": {"stdout": "ghcr.io/zhaow-de/zcrypto-capture@sha256:" + "0" * 64},
    }
    same = {
        **base,
        "capture_image_digest": "sha256:" + "0" * 64,
        "capture_primary_running_probe": {"stdout": "ghcr.io/zhaow-de/zcrypto-capture@sha256:" + "0" * 64},
    }
    assert truthy(when_conditions(task), repin)
    assert not truthy(when_conditions(task), same)


def test_pair_add_delegated_probe_engages_only_when_adding_pairs():
    task = find_task(
        load_tasks(CAPTURE),
        "probe — the primary's deployed pair list (pair-add order; fail-CLOSED on unreachable, a new pair is the hazard)",
    )
    base = {"inventory_hostname": "zcrypto-red", "groups": {"engine_host": ["zcrypto"]}}
    adding = {**base, "capture_pairs": ["BTC/EUR", "XRP/BTC"], "capture_deployed_pairs": ["BTC/EUR"]}
    unchanged = {**base, "capture_pairs": ["BTC/EUR"], "capture_deployed_pairs": ["BTC/EUR"]}
    assert truthy(when_conditions(task), adding)
    assert not truthy(when_conditions(task), unchanged)


# --- spec 00082 D1's second half for the overridable window guard, same shape as the two capture
# echoes above: the echo's `when:` is the assert's scoping AND the window condition NEGATED AND the
# override fragment.
WINDOW_ECHO = "engine window override accepted — the reason, on the record"
WINDOW_REASON = "cycle confirmed complete, converging late on purpose"


@pytest.mark.parametrize(
    ("since_boundary", "override", "expected"),
    [
        (900, WINDOW_REASON, True),  # override accepted over a closed window -> echo the why
        (900, "", False),  # no override -> the assert refused; there is no why to echo
        (1900, WINDOW_REASON, False),  # the window is open -> nothing was overridden
        (13500, WINDOW_REASON, False),  # until_next == 900: the assert's close, still open -> no why
        (13501, WINDOW_REASON, True),  # until_next == 899: closed, the override accepted -> echo the why
    ],
)
def test_window_override_echo_fires_only_on_an_accepted_override(since_boundary, override, expected):
    task = find_task(load_tasks(SITE), WINDOW_ECHO)
    variables = {
        "ansible_check_mode": False,
        "engine_epoch_probe": {"stdout": str(1754265600 + since_boundary)},
        "engine_window_override": override,
    }
    assert truthy(when_conditions(task), variables) is expected


def test_the_window_echo_negates_the_asserts_own_window_condition():
    """The value fixtures above drive the echo's close; this holds every clause of its mirror — the
    fallback floor, the journal branch and its regex included — against the assert's own text."""
    tasks = load_tasks(SITE)
    condition = _first_balanced_group(" ".join(assert_that(find_task(tasks, WINDOW))))
    echo = " ".join(when_conditions(find_task(tasks, WINDOW_ECHO)))
    marker = "and not "
    assert echo.count(marker) == 1, f"the echo's negation is no longer unambiguous: {echo!r}"
    negated = _first_balanced_group(echo, echo.index(marker) + len(marker))

    # a vacuous "" == "" pass is the failure mode of extraction, so pin what the condition must contain
    assert "engine_cycle_epoch_probe" in condition and "14400" in condition, (
        f"extraction missed the window condition: {condition!r}"
    )
    assert " ".join(negated.split()) == " ".join(condition.split()), (
        f"the echo records an override on other cases:\n echo:   {negated}\n assert: {condition}"
    )


# --- the window's record: converge.sh names a file with `zcrypto_window_record`, the play writes into it the clock
# and the floor the assert compared, and the wrapper copies it into the deploy-log row as `window`.
WINDOW_RECORD = "engine window — the floor this run was admitted on, for the deploy-log row"


def _engine_pre_tasks() -> list[dict]:
    return next(p for p in load_tasks(SITE) if p.get("hosts") == "engine_host")["pre_tasks"]


def _written_record(since_boundary: int, cycle_probe: dict | None, override: str = "") -> dict:
    """The play's own sequence: the echo's `when:` decides whether it ran, and the record reads what it registered."""
    from ansible.template import trust_as_template

    tasks = load_tasks(SITE)
    record, echo = find_task(tasks, WINDOW_RECORD), find_task(tasks, WINDOW_ECHO)
    variables = {
        "ansible_check_mode": False,
        "engine_epoch_probe": {"stdout": str(BOUNDARY + since_boundary)},
        "engine_window_override": override,
        **({"engine_cycle_epoch_probe": cycle_probe} if cycle_probe is not None else {}),
    }
    assert truthy(assert_that(find_task(tasks, WINDOW)), variables), "the play fails at the assert and records nothing"
    ran = truthy(when_conditions(echo), variables)
    variables[echo["register"]] = {"changed": False, "msg": "accepted"} if ran else {"changed": False, "skipped": True}
    variables |= {k: trust_as_template(v) for k, v in record.get("vars", {}).items()}
    content = record["ansible.builtin.copy"]["content"]
    return json.loads(Templar(loader=DataLoader(), variables=variables).template(trust_as_template(content)))


@pytest.mark.parametrize(
    ("since_boundary", "cycle_probe", "override", "expected"),
    [
        # completed 08:01:48, admitted at 08:08:20 on the floor 5 min past that completion
        (500, {"rc": 0, "stdout": str(BOUNDARY + 108)}, "", {"floor": BOUNDARY + 408, "arm": "journal", "override": False}),
        # a cycle that ran long raises the floor above the fixed one
        (2000, {"rc": 0, "stdout": str(BOUNDARY + 1700)}, "", {"floor": BOUNDARY + 2000, "arm": "journal", "override": False}),
        (1800, {"rc": 1, "stdout": ""}, "", {"floor": BOUNDARY + 1800, "arm": "fixed", "override": False}),
        (1900, {"rc": 0, "stdout": "99"}, "", {"floor": BOUNDARY + 1800, "arm": "fixed", "override": False}),
        (1900, None, "", {"floor": BOUNDARY + 1800, "arm": "fixed", "override": False}),
        (900, {"rc": 1, "stdout": ""}, WINDOW_REASON, {"floor": BOUNDARY + 1800, "arm": "fixed", "override": True}),
        (
            300,
            {"rc": 0, "stdout": str(BOUNDARY + 108)},
            WINDOW_REASON,
            {"floor": BOUNDARY + 408, "arm": "journal", "override": True},
        ),
        # open on the floor, closed by the ceiling: the override admitted it all the same
        (
            13501,
            {"rc": 0, "stdout": str(BOUNDARY + 108)},
            WINDOW_REASON,
            {"floor": BOUNDARY + 408, "arm": "journal", "override": True},
        ),
        # a reason given over an open window overrode nothing
        (1900, {"rc": 1, "stdout": ""}, WINDOW_REASON, {"floor": BOUNDARY + 1800, "arm": "fixed", "override": False}),
    ],
)
def test_the_play_records_the_clock_the_floor_and_the_arm_the_assert_compared(since_boundary, cycle_probe, override, expected):
    record = _written_record(since_boundary, cycle_probe, override)
    assert record == {"at": BOUNDARY + since_boundary, **expected}
    # `==` holds for 0 == False and 1.0 == 1.
    assert {key: type(value) for key, value in record.items()} == {"at": int, "floor": int, "arm": str, "override": bool}
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(BOUNDARY + since_boundary))
    assert _deploy_log_audit().carries_the_record({"ts": stamp, "window": record}), record


@pytest.mark.parametrize(
    ("variables", "writes"),
    [
        ({"ansible_check_mode": False, "zcrypto_window_record": "/tmp/zcrypto-window.abc123"}, True),
        ({"ansible_check_mode": True, "zcrypto_window_record": "/tmp/zcrypto-window.abc123"}, False),
        ({"ansible_check_mode": False}, False),
        ({"ansible_check_mode": False, "zcrypto_window_record": ""}, False),
    ],
)
def test_the_record_is_written_only_on_a_real_pass_that_names_its_file(variables, writes):
    task = find_task(load_tasks(SITE), WINDOW_RECORD)
    assert truthy(when_conditions(task), {"engine_epoch_probe": {"stdout": str(BOUNDARY + 1900)}, **variables}) is writes
    assert task["ansible.builtin.copy"]["dest"] == "{{ zcrypto_window_record }}"


def test_the_record_is_written_on_the_controller_once_after_the_assert_and_its_echo():
    pre_tasks = _engine_pre_tasks()
    names = [t["name"] for t in pre_tasks]
    task = pre_tasks[names.index(WINDOW_RECORD)]
    assert names.index(WINDOW) < names.index(WINDOW_ECHO) < names.index(WINDOW_RECORD), names
    assert (task["delegate_to"], task["run_once"], task["become"]) == ("localhost", True, False), task
    assert task["tags"] == ["engine", "cache-link"], task["tags"]


def test_the_records_floor_and_arm_are_the_asserts_own_expression():
    """The value fixtures above drive both arms; this holds the text: the floor the assert compares its clock against,
    and that floor's own journal test, against the assert's."""
    tasks = load_tasks(SITE)
    condition = " ".join(assert_that(find_task(tasks, WINDOW)))
    floor = _first_balanced_group(condition, condition.index(">= (") + 3)
    journal = _first_balanced_group(floor, floor.index(" if ") + 1)
    assert "engine_cycle_epoch_probe" in journal and "+ 1800" in floor, f"extraction missed the floor: {floor!r}"

    mirrored = find_task(tasks, WINDOW_RECORD)["vars"]
    assert " ".join(_first_balanced_group(mirrored["engine_window_floor"]).split()) == " ".join(floor.split())
    assert " ".join(_first_balanced_group(mirrored["engine_window_journal"]).split()) == " ".join(journal.split())


# --- docker-role guard. The docker role is SHARED by every play, but the hazard is capture-specific:
# its daemon.json template task notifies `restart docker`, and bouncing dockerd under live capture is
# an unbackfillable data gap. The ack is a BOOLEAN, unlike the D1 free-text overrides: the debug task
# displays the diff first, so it acknowledges shown content rather than substituting for evidence.
DOCKER = ANSIBLE / "roles" / "docker" / "tasks" / "main.yml"
DAEMON_JSON_ACK = "daemon.json — refuse an unacknowledged change (its handler bounces dockerd)"


@pytest.mark.parametrize(
    ("rc", "ack", "expected"),
    [
        (1, False, False),  # rendered output differs, nothing acked -> refuse
        (0, False, True),  # identical render -> no handler fires, no ack owed
        (1, True, True),  # differs, operator acked the displayed diff -> proceed
        # rc 2 is diff's "trouble" exit -- here, an absent /etc/docker/daemon.json (first provision).
        # That is a change the handler would act on, so it must refuse, not pass.
        (2, False, False),
    ],
)
def test_daemon_json_change_ack(rc, ack, expected):
    task = find_task(load_tasks(DOCKER), DAEMON_JSON_ACK)
    variables = {"docker_daemon_json_diff": {"rc": rc}, "daemon_json_ack": ack}
    assert truthy(assert_that(task), variables) is expected


# A `failed_when: false` command prints nothing under the default callback, so without this debug the
# operator would ack unseen content -- which is the whole rationale for the boolean ack above.
@pytest.mark.parametrize(("rc", "expected"), [(1, True), (0, False)])
def test_daemon_json_diff_is_displayed_only_when_it_would_change(rc, expected):
    task = find_task(load_tasks(DOCKER), "daemon.json — show the pending change before asking for an ack")
    assert truthy(when_conditions(task), {"docker_daemon_json_diff": {"rc": rc}}) is expected


# One contract, so one test: probe -> show -> ask -> act. ORDER is the whole of it -- a guard sitting
# AFTER the template task it protects is decorative, dockerd having already been notified.
def test_daemon_json_guard_precedes_the_task_whose_handler_bounces_dockerd():
    tasks = load_tasks(DOCKER)
    probe = task_index(tasks, "probe — diff the pending daemon.json against the deployed one")
    show = task_index(tasks, "daemon.json — show the pending change before asking for an ack")
    ask = task_index(tasks, DAEMON_JSON_ACK)
    assert probe < show  # nothing to display until the diff has been registered
    assert show < ask  # the ack is only meaningful once the operator has seen the diff
    assert ask < task_index(tasks, "configure the docker daemon (bounded json-file log driver)")


# --- bootstrap re-bootstrap refusal. Deliberately scoped to the CAPTURE play: bootstrap.yml holds
# three plays, and only this one writes an sshd drop-in, which is the damage the refusal names. The
# ack is a BOOLEAN (like the daemon.json one, unlike the D1 free-text overrides): the refusal cites
# concrete shown evidence -- the existing user -- rather than substituting for absent evidence.
BOOTSTRAP = ANSIBLE / "bootstrap.yml"
REBOOTSTRAP = "refuse to re-bootstrap an already-provisioned host"
REBOOTSTRAP_PROBE = "probe — the zcrypto-deploy user (re-bootstrap refusal)"
PRIMARY_REFUSAL = "refuse to bootstrap the live primary unless explicitly asked"


def capture_play_tasks() -> list[dict]:
    # load_tasks on bootstrap.yml returns a PLAY list, and task_index is top-level-flat by design, so
    # the ordering assertion has to index inside one play's own task list. Selecting the play by
    # `hosts` also pins the guard's deliberate narrow -- it belongs to the capture play, not ops/access.
    play = next(p for p in load_tasks(BOOTSTRAP) if p["hosts"].split(":")[0] == "capture_host")
    return play["tasks"]


@pytest.mark.parametrize(
    ("variables", "expected"),
    [
        ({"bootstrap_deploy_user_probe": {"rc": 0}, "rebootstrap": False}, False),  # provisioned, no flag -> refuse
        ({"bootstrap_deploy_user_probe": {"rc": 2}}, True),  # getent found no such user -> first provision
        ({"bootstrap_deploy_user_probe": {"rc": 0}, "rebootstrap": True}, True),  # genuine rebuild
    ],
)
def test_rebootstrap_refusal(variables, expected):
    task = find_task(capture_play_tasks(), REBOOTSTRAP)
    assert truthy(assert_that(task), variables) is expected


# ORDER is a property of its own: the assert reads `bootstrap_deploy_user_probe`, so a probe placed
# after it leaves the fact undefined, and both guards must precede the provisioning tasks they gate.
def test_rebootstrap_guard_follows_the_primary_refusal_and_its_probe():
    tasks = capture_play_tasks()
    primary = task_index(tasks, PRIMARY_REFUSAL)
    probe = task_index(tasks, REBOOTSTRAP_PROBE)
    refusal = task_index(tasks, REBOOTSTRAP)
    assert primary < probe  # the narrower primary refusal still speaks first
    assert probe < refusal  # nothing to assert on until the probe has registered
    assert refusal < task_index(tasks, "zcrypto-deploy sudo user")


@pytest.mark.parametrize("group", ["cache_host", "mon_host", "hc_host"])
def test_the_other_public_nodes_bootstrap_under_the_capture_plays_guards(group):
    """Each is a public VPS like a capture host, so it takes this play's sshd drop-in and, with it, the re-bootstrap
    refusal, unnarrowed; the primary refusal stays keyed on `engine_host`, which none joins."""
    plays = load_tasks(BOOTSTRAP)
    play = next(p for p in plays if p["hosts"].split(":")[0] == "capture_host")
    assert play["hosts"].split(":") == ["capture_host", "cache_host", "mon_host", "hc_host"]
    assert "when" not in find_task(play["tasks"], REBOOTSTRAP)
    primary = find_task(play["tasks"], PRIMARY_REFUSAL)
    assert when_conditions(primary) == ["inventory_hostname in groups['engine_host'] | default([])"]
    assert [p["hosts"] for p in plays if group in p["hosts"].split(":")] == [play["hosts"]]


# --- A3: the ack apparatus above the daemon.json template task exists only because that task
# notifies a handler that bounces dockerd. Ordering stays green when the notify is deleted.
DOCKER_HANDLERS = ANSIBLE / "roles" / "docker" / "handlers" / "main.yml"
DAEMON_JSON_TEMPLATE = "configure the docker daemon (bounded json-file log driver)"


def test_the_daemon_json_task_notifies_a_handler_that_restarts_dockerd():
    task = find_task(load_tasks(DOCKER), DAEMON_JSON_TEMPLATE)
    notify = task.get("notify", [])
    notify = [notify] if isinstance(notify, str) else list(notify)
    assert notify, f"{DAEMON_JSON_TEMPLATE!r} notifies nothing, so the ack guarding it guards no restart"

    handlers = {h["name"]: h for h in load_tasks(DOCKER_HANDLERS)}
    missing = [n for n in notify if n not in handlers]
    assert not missing, (
        f"{missing} is notified but not defined in {DOCKER_HANDLERS.name}: {sorted(handlers)} — resolved by handler "
        "NAME, so a handler that answers through `listen:` instead reds this while the claim stays true"
    )
    # by the handler's ACTION, not its name: a renamed-to-no-op handler keeps every name check green
    bouncers = [
        n
        for n in notify
        if any(
            isinstance(v, dict) and v.get("name") == "docker" and v.get("state") == "restarted"
            for k, v in handlers[n].items()
            if k != "name"
        )
    ]
    assert bouncers, f"no notified handler restarts dockerd, so the ack above this task is decoration: {notify}"


# --- a fresh node's preview ---
ROLES = ANSIBLE / "roles"
FRESH_NODE_SITES = [
    (ROLES / "base" / "tasks" / "main.yml", "enable + start unattended-upgrades service", ("base_unattended_upgrades_install",)),
    (ROLES / "fail2ban" / "tasks" / "main.yml", "enable + start fail2ban", ("fail2ban_install",)),
    (ROLES / "fail2ban" / "handlers" / "main.yml", "restart fail2ban", ("fail2ban_install",)),
    (ROLES / "docker" / "tasks" / "main.yml", "install Docker Engine + Compose plugin", ("docker_repo",)),
    (ROLES / "docker" / "tasks" / "main.yml", "add deploy user to the docker group", ("docker_repo", "docker_install")),
    (ROLES / "docker" / "tasks" / "main.yml", "enable + start docker", ("docker_repo", "docker_install")),
    (ROLES / "docker" / "handlers" / "main.yml", "restart docker", ("docker_repo", "docker_install")),
    (ROLES / "firewall" / "tasks" / "main.yml", "enable + start nftables", ("firewall_nftables_install",)),
    (ROLES / "firewall" / "handlers" / "main.yml", "reload nftables", ("firewall_nftables_install",)),
    (ROLES / "chrony" / "tasks" / "main.yml", "enable + start chrony", ("chrony_install",)),
    (ROLES / "chrony" / "handlers" / "main.yml", "restart chrony", ("chrony_install",)),
    (ROLES / "ops" / "tasks" / "main.yml", "install docker's drop-in that waits for a resolver", ("ops_docker_dropin_dir",)),
    (
        ROLES / "hc" / "tasks" / "main.yml",
        "install the NAS's backup pull key (rrsync -ro) on zcrypto-data",
        ("hc_data_user_install",),
    ),
]


@pytest.mark.parametrize(
    ("path", "name", "registers"), FRESH_NODE_SITES, ids=[f"{p.parts[-3]}:{n}" for p, n, _ in FRESH_NODE_SITES]
)
@pytest.mark.parametrize("check_mode", [True, False])
def test_a_fresh_node_preview_skips_exactly_what_it_never_installed(path, name, registers, check_mode):
    task = find_task(load_tasks(path), name)
    for fresh in registers:
        variables = {"ansible_check_mode": check_mode, **{r: {"changed": r == fresh} for r in registers}}
        assert truthy(when_conditions(task), variables) is (not check_mode), (name, fresh, check_mode)
    settled = {"ansible_check_mode": check_mode, **{r: {"changed": False} for r in registers}}
    assert truthy(when_conditions(task), settled) is True, (name, check_mode)


def _role_files(role: Path) -> list[Path]:
    return sorted(p for d in ("tasks", "handlers") for p in (role / d).glob("*.yml"))


PREVIEW_GUARDED_ROLES = sorted(
    r.name for r in ROLES.iterdir() if any("ansible_check_mode and" in p.read_text() for p in _role_files(r))
)


@pytest.mark.parametrize("role", PREVIEW_GUARDED_ROLES)
def test_every_register_a_preview_guard_reads_is_set_in_its_own_role(role):
    registered, read = set(), set()
    for path in _role_files(ROLES / role):
        # Through the walk, so a register an `import_role` brings in counts for the importing role.
        for task, _, gates in alloy_version.walk(load_tasks(path), base=path.parent):
            if task.get("register"):
                registered.add(task["register"])
            # A fact whose value names check mode is a preview guard too: the gates read it by the fact's name.
            facts = (str(value) for value in (task.get("ansible.builtin.set_fact") or {}).values())
            for guard in (*gates, *facts):
                if "ansible_check_mode" in guard:
                    read.update(re.findall(r"\b([a-z_][a-z0-9_]*) is changed", guard))
    assert read, role
    assert read <= registered, (role, sorted(read - registered))
