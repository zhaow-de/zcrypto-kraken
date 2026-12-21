from __future__ import annotations

import importlib.util
import json
import pathlib
import subprocess
import sys
import urllib.error

import pytest
import yaml

_ROOT = pathlib.Path(__file__).resolve().parents[1]
_SCRIPT = _ROOT / "infra" / "scripts" / "deploy-log-audit.py"
FEED = _ROOT / "tests" / "fixtures" / "kraken_scheduled_maintenances.json"


def _load(path: pathlib.Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


audit = _load(_SCRIPT, "deploy_log_audit")


def _row(ts: str, *, limit: str = "zcrypto", tags: str = "", rc: int = 0, extra_vars: dict | None = None) -> dict:
    return {"ts": ts, "limit": limit, "tags": tags, "rc": rc, "playbook": "site.yml", "extra_vars": extra_vars or {}}


def _log(tmp_path: pathlib.Path, rows: list[dict]) -> str:
    path = tmp_path / "deploy-log.jsonl"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    return str(path)


def test_api_impacting_reads_a_component_name_and_the_entrys_own_name():
    """An empty `components` is not an absent impact -- the second window carries it in its own name."""
    windows = audit.api_impacting(json.loads(FEED.read_text())["scheduled_maintenances"])
    assert [w["name"] for w in windows] == [
        "Beeks Maintenance",
        "REST API rate-limit change",
        "Derivatives Platform Maintenance",
    ]


_RULED = {
    "id": "3zrrdvpscrx8",
    "name": "Unified WebSocket API now available for Derivatives",
    "components": [{"name": "Websocket API"}, {"name": "Unified WebSocket"}],
    "scheduled_for": "2026-11-19T11:00:00.000Z",
    "scheduled_until": "2027-03-01T23:59:00.000Z",
}


@pytest.mark.parametrize("ruled_id", ["3zrrdvpscrx8", "5v1dygshcn34", "71qyw00snp22"])
def test_api_impacting_skips_an_entry_the_owner_ruled_not_a_window(ruled_id):
    ruled = {**_RULED, "id": ruled_id}
    reposted = {**ruled, "components": []}
    unruled = {**_RULED, "id": "0000unruled0"}
    assert audit.api_impacting([ruled, reposted, unruled]) == [unruled]


def test_every_entry_ruled_not_a_window_is_named_in_a_decisions_log():
    logs = "".join(path.read_text() for path in sorted((_ROOT / "docs" / "research").glob("*decisions*.md")))
    assert [key for key in audit.NOT_A_WINDOW if key not in logs] == []


def test_api_impacting_matches_the_venues_other_spelling_of_websocket():
    """The venue spells it `WebSocket` on one entry and `Websocket` on another, so the match folds case."""
    entry = {"name": "x", "components": [{"name": "Websocket API"}]}
    assert audit.api_impacting([entry]) == [entry]


@pytest.mark.parametrize(
    "name", ["Scheduled restart of the status page", "Website Restoration", "Restricted trading", "Interest accrual maintenance"]
)
def test_api_impacting_does_not_read_rest_inside_a_word(name):
    """`REST` is an API, so the match is word-bounded: folding case alone would read every one of
    these as API-impacting and book a converge against a window that constrains nothing."""
    assert audit.api_impacting([{"name": name, "components": []}]) == []


def _order_entry(updates: object = None) -> dict:
    entry = {"name": "Order Entry System Maintenance", "components": []}
    if updates is not None:
        entry["incident_updates"] = updates
    return entry


@pytest.mark.parametrize(
    ("updates", "impacting"),
    [
        (None, False),
        ([], False),
        ([{"body": "We will be performing maintenance."}, {"body": "WebSocket API clients will be disconnected."}], True),
        ([{"body": "A restful pause."}], False),
        ([{"body": "The westcoast site."}], False),
        ("WebSocket API clients", False),
        (["WebSocket API clients", {"body": None}], False),
    ],
    ids=[
        "no updates key",
        "no update",
        "WebSocket API clients in an update body",
        "restful in an update body",
        "westcoast in an update body",
        "updates not a list",
        "a non-object update item",
    ],
)
def test_api_impacting_reads_an_update_body_under_a_plain_name_and_empty_components(updates, impacting):
    entry = _order_entry(updates)
    assert audit.api_impacting([entry]) == ([entry] if impacting else [])


def test_maintenance_counts_the_row_inside_an_api_impacting_window(tmp_path, capsys):
    """The second row sits inside the fixture's website window, which impacts no API and must not count."""
    log = _log(tmp_path, [_row("2026-08-28T23:40:17Z", limit="nas"), _row("2026-08-20T01:00:00Z")])
    assert audit.main(["maintenance", "--log", log, "--from-snapshot", str(FEED)]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out == ["rows inside an API-impacting window 1 of 2", "  2026-08-28T23:40:17Z nas Beeks Maintenance"]


def test_the_venue_facing_derivation_still_holds():
    """The constant is hand-maintained and rests on this set; nothing else would notice it going stale."""
    infra = pathlib.Path(__file__).resolve().parents[1] / "infra"
    # The excluded hosts' payloads are rendered from outside their roles: the NAS compose stack, and the files
    # the `access` role copies to the bridgehead. `infra/docker/` builds the image the NAS runs and names Kraken;
    # what exonerates the NAS is the entrypoint override, asserted below, not that image.
    payloads = {d.name: d for d in (infra / "ansible" / "roles").iterdir() if d.is_dir()}
    payloads |= {"nas-stack": infra / "nas", "access-files": infra / "ansible" / "files"}
    # ... and the vars rendered onto them: each excluded host's host_vars, plus the group_vars of its groups and their ancestors.
    inventory = yaml.safe_load((infra / "ansible" / "inventory" / "hosts.yml").read_text())
    members: dict[str, set[str]] = {}

    def collect(name: str, node: dict) -> None:
        members.setdefault(name, set()).update((node or {}).get("hosts") or {})
        for child, sub in ((node or {}).get("children") or {}).items():
            members.setdefault(name, set()).add(f"group:{child}")
            collect(child, sub)

    def groups_of(host: str) -> set[str]:
        found = {g for g, m in members.items() if host in m}
        while True:
            parents = {g for g, m in members.items() if any(f"group:{d}" in m for d in found)} - found
            if not parents:
                return found
            found |= parents

    for name, node in inventory.items():
        collect(name, node)
    for host in audit.NO_VENUE_EXPOSURE:
        payloads[f"vars:{host}"] = infra / "ansible" / "host_vars" / host
        for group in groups_of(host):
            if (infra / "ansible" / "group_vars" / group).is_dir():
                payloads[f"vars:{group}"] = infra / "ansible" / "group_vars" / group
    walked = {name for name, d in payloads.items() if name.startswith("vars:") and d.is_dir()}
    assert {f"vars:{h}" for h in audit.NO_VENUE_EXPOSURE} | {"vars:all"} <= walked, walked
    # An untracked bytecode cache beside a role's script names the checkout, whose path carries `kraken`.
    listed = subprocess.run(
        ["git", "-C", str(infra.parent), "ls-files", "-z", "--", "infra"], capture_output=True, text=True, check=True
    )
    tracked = [infra.parent / p for p in listed.stdout.split("\0") if p]
    speaks = {
        name
        for name, d in payloads.items()
        # config-selector-ok: a search -- a payload naming the venue anywhere, a comment included, counts
        if any("kraken" in f.read_text(errors="ignore").lower() for f in tracked if f.is_relative_to(d) and f.is_file())
    }
    assert speaks == {"capture", "engine", "ops"}, (
        f"the Kraken-referencing payloads are now {sorted(speaks)}; `NO_VENUE_EXPOSURE` "
        f"({sorted(audit.NO_VENUE_EXPOSURE)}) rests on that set and must be re-judged"
    )
    stack = yaml.safe_load((infra / "nas" / "compose.yaml").read_text())
    assert stack["services"]["archive-pull"]["entrypoint"] == ["/opt/pull-entrypoint.sh"]


@pytest.mark.parametrize(
    "host", ["nas", "zaccess", "zcrypto-valkey1", "zcrypto-valkey2", "zcrypto-valkey3", "zcrypto-mon", "zcrypto-hc"]
)
def test_venue_facing_drops_a_host_a_window_cannot_harm(tmp_path, capsys, host):
    """The unnarrowed arm still reports the row, so the flag narrows the count and hides nothing."""
    log = _log(tmp_path, [_row("2026-08-28T23:40:17Z", limit=host), _row("2026-08-20T01:00:00Z")])
    assert audit.main(["maintenance", "--log", log, "--from-snapshot", str(FEED)]) == 0
    assert capsys.readouterr().out.splitlines()[0] == "rows inside an API-impacting window 1 of 2"

    assert audit.main(["maintenance", "--venue-facing", "--log", log, "--from-snapshot", str(FEED)]) == 0
    assert capsys.readouterr().out.splitlines() == ["rows inside an API-impacting window 0 of 1 venue-facing"]


@pytest.mark.parametrize("host", ["zcrypto", "zcrypto-red", "zcrypto-ops"])
def test_venue_facing_keeps_every_host_that_speaks_to_the_venue(tmp_path, capsys, host):
    log = _log(tmp_path, [_row("2026-08-28T23:40:17Z", limit=host)])
    assert audit.main(["maintenance", "--venue-facing", "--log", log, "--from-snapshot", str(FEED)]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0] == "rows inside an API-impacting window 1 of 1 venue-facing"
    assert out[1].endswith(f"{host} Beeks Maintenance")


@pytest.mark.parametrize("host", ["zcrypto", "zcrypto-red"])
def test_an_alloy_row_is_a_venue_facing_converge_of_its_limit_and_no_engine_row(tmp_path, capsys, host):
    log = _log(tmp_path, [_row("2026-08-28T23:40:17Z", limit=host, tags="alloy", extra_vars={"capture_alloy_digest": "sha256:x"})])
    assert audit.main(["maintenance", "--venue-facing", "--log", log, "--from-snapshot", str(FEED)]) == 0
    assert capsys.readouterr().out.splitlines()[0] == "rows inside an API-impacting window 1 of 1 venue-facing"
    assert audit.main(["engine-window", "--log", log]) == 0
    assert capsys.readouterr().out.startswith("engine rows 0 ")


def test_maintenance_counts_none_when_every_row_sits_outside(tmp_path, capsys):
    log = _log(tmp_path, [_row("2026-08-29T03:00:00Z"), _row("2026-09-01T02:00:00Z")])
    assert audit.main(["maintenance", "--log", log, "--from-snapshot", str(FEED)]) == 0
    assert capsys.readouterr().out.splitlines() == ["rows inside an API-impacting window 0 of 2"]


def test_engine_window_counts_the_rows_outside_the_gap(tmp_path, capsys):
    """First row is 200 s past a boundary, second is 300 s short of the next; the third clears both."""
    rows = [
        _row("2026-09-01T00:03:20Z", tags="engine"),
        _row("2026-09-01T03:55:00Z", tags="engine,ops", rc=1),
        _row("2026-09-01T01:00:00Z", tags="engine"),
    ]
    assert audit.main(["engine-window", "--log", _log(tmp_path, rows)]) == 0
    assert (
        capsys.readouterr().out.strip()
        == "engine rows 3 outside window 2 failed 1 overridden 0 inferred 3 of which on the completion floor 0"
    )


def test_engine_window_admits_the_row_the_playbook_admitted_on_a_completed_cycles_floor(tmp_path, capsys):
    """744 s past a boundary: past the earliest the playbook's completion floor can open, short of the fixed one."""
    rows = [_row("2026-09-19T08:12:24Z", tags="capture,engine")]
    assert audit.main(["engine-window", "--log", _log(tmp_path, rows)]) == 0
    assert (
        capsys.readouterr().out.strip()
        == "engine rows 1 outside window 0 failed 0 overridden 0 inferred 1 of which on the completion floor 1"
    )


@pytest.mark.parametrize(
    ("why", "row"),
    [
        (
            "it carried the bypass",
            _row("2026-09-19T08:12:24Z", tags="engine", extra_vars={"engine_window_override": "a reason given"}),
        ),
        ("the run did not succeed", _row("2026-09-19T08:12:24Z", tags="engine", rc=2)),
        ("no completed cycle opens the gap this early", _row("2026-09-19T08:04:59Z", tags="engine")),
    ],
)
def test_engine_window_still_counts_a_row_ahead_of_the_fixed_floor_that_the_playbook_did_not_admit(tmp_path, capsys, why, row):
    assert audit.main(["engine-window", "--log", _log(tmp_path, [row])]) == 0
    assert capsys.readouterr().out.strip().startswith("engine rows 1 outside window 1 "), why


BOUNDARY = 1789804800  # 2026-09-19T08:00:00Z


def _recorded(ts: str, at: int, floor: int, *, arm: str = "journal", override: bool = False, rc: int = 0) -> dict:
    window = {"at": BOUNDARY + at, "floor": BOUNDARY + floor, "arm": arm, "override": override}
    return {**_row(ts, tags="engine", rc=rc), "window": window}


@pytest.mark.parametrize(
    ("why", "row", "outside"),
    [
        ("admitted below the fixed floor on its cycle's journalled completion", _recorded("2026-09-19T08:12:24Z", 700, 408), 0),
        (
            "a clock below the floor a long-running cycle raised, inside the fixed gap",
            _recorded("2026-09-19T08:32:00Z", 1900, 2000),
            1,
        ),
        ("admitted on its floor and failed later", _recorded("2026-09-19T08:12:24Z", 700, 408, rc=2), 0),
        ("admitted on its floor, finished before the close", _recorded("2026-09-19T11:49:00Z", 13400, 408), 0),
        ("admitted on its floor, finished past the close", _recorded("2026-09-19T11:51:00Z", 13400, 408), 1),
        ("admitted on its floor, finished past the next boundary", _recorded("2026-09-19T12:01:40Z", 13400, 408), 1),
    ],
)
def test_engine_window_judges_a_recorded_row_on_the_floor_its_record_carries(tmp_path, capsys, why, row, outside):
    assert audit.main(["engine-window", "--log", _log(tmp_path, [row])]) == 0
    line = capsys.readouterr().out.strip()
    assert line.startswith(f"engine rows 1 outside window {outside} "), (why, line)
    assert line.endswith(" overridden 0 inferred 0 of which on the completion floor 0"), (why, line)


def test_engine_window_admits_a_recorded_row_the_override_admitted_and_counts_it_apart(tmp_path, capsys):
    row = _recorded("2026-09-19T08:05:00Z", 280, 1800, arm="fixed", override=True)
    row["extra_vars"] = {"engine_window_override": "a reason given"}
    assert audit.main(["engine-window", "--log", _log(tmp_path, [row])]) == 0
    assert (
        capsys.readouterr().out.strip()
        == "engine rows 1 outside window 0 failed 0 overridden 1 inferred 0 of which on the completion floor 0"
    )


@pytest.mark.parametrize(
    "window",
    [
        {"at": BOUNDARY + 700, "floor": BOUNDARY + 408},
        {"at": BOUNDARY + 700, "floor": BOUNDARY + 408, "arm": "journal", "override": False, "by": "hand"},
        {"at": str(BOUNDARY + 700), "floor": BOUNDARY + 408, "arm": "journal", "override": False},
        {"at": BOUNDARY + 700, "floor": None, "arm": "journal", "override": False},
        {"at": BOUNDARY + 700, "floor": BOUNDARY + 408, "arm": "journal", "override": "false"},
        {"at": BOUNDARY + 700, "floor": BOUNDARY + 408, "arm": "clock", "override": False},
        None,
        "journal",
    ],
)
def test_engine_window_judges_a_window_that_is_not_the_plays_record_by_inference_and_names_it(tmp_path, capsys, window):
    row = {**_row("2026-09-19T08:12:24Z", tags="engine"), "window": window}
    assert audit.main(["engine-window", "--log", _log(tmp_path, [row])]) == 0
    captured = capsys.readouterr()
    assert (
        captured.out.strip() == "engine rows 1 outside window 0 failed 0 overridden 0 inferred 1 of which on the completion floor 1"
    )
    assert "2026-09-19T08:12:24Z" in captured.err


OVERRIDE = {"engine_window_override": "a reason given"}


@pytest.mark.parametrize(
    ("row", "line"),
    [
        (
            _row("2026-09-19T09:00:00Z", tags="engine", extra_vars=OVERRIDE),
            "engine rows 1 outside window 0 failed 0 overridden 1 inferred 1 of which on the completion floor 0",
        ),
        (
            _row("2026-09-19T08:12:24Z", tags="engine", extra_vars=OVERRIDE),
            "engine rows 1 outside window 1 failed 0 overridden 1 inferred 1 of which on the completion floor 0",
        ),
        (
            {**_recorded("2026-09-19T09:00:00Z", 3600, 408), "extra_vars": OVERRIDE},
            "engine rows 1 outside window 0 failed 0 overridden 1 inferred 0 of which on the completion floor 0",
        ),
        (
            _recorded("2026-09-19T08:05:00Z", 280, 1800, arm="fixed", override=True),
            "engine rows 1 outside window 0 failed 0 overridden 1 inferred 0 of which on the completion floor 0",
        ),
    ],
)
def test_engine_window_counts_every_row_whose_run_carried_the_override_as_overridden(tmp_path, capsys, row, line):
    assert audit.main(["engine-window", "--log", _log(tmp_path, [row])]) == 0
    assert capsys.readouterr().out.strip() == line


@pytest.mark.parametrize(
    ("row", "line"),
    [
        (
            _row("2026-09-19T09:00:00Z", tags="engine", extra_vars={"engine_window_override": None}),
            "engine rows 1 outside window 0 failed 0 overridden 0 inferred 1 of which on the completion floor 0",
        ),
        (
            _row("2026-09-19T08:12:24Z", tags="engine", extra_vars={"engine_window_override": None}),
            "engine rows 1 outside window 0 failed 0 overridden 0 inferred 1 of which on the completion floor 1",
        ),
    ],
)
def test_engine_window_reads_a_null_override_as_no_override(tmp_path, capsys, row, line):
    assert audit.main(["engine-window", "--log", _log(tmp_path, [row])]) == 0
    assert capsys.readouterr().out.strip() == line


def test_engine_window_reports_the_rows_without_a_record_apart_as_inferred(tmp_path, capsys):
    rows = [
        _row("2026-09-19T08:12:24Z", tags="capture,engine"),
        _recorded("2026-09-19T08:12:24Z", 700, 408),
        _row("2026-09-01T01:00:00Z", tags="engine"),
    ]
    assert audit.main(["engine-window", "--log", _log(tmp_path, rows)]) == 0
    assert (
        capsys.readouterr().out.strip()
        == "engine rows 3 outside window 0 failed 0 overridden 0 inferred 2 of which on the completion floor 1"
    )


def test_engine_window_counts_none_when_every_engine_row_sits_in_the_gap(tmp_path, capsys):
    """The capture row is outside the gap and belongs to no engine cycle, so the tag filter must drop it."""
    rows = [_row("2026-09-01T01:00:00Z", tags="engine"), _row("2026-09-01T00:10:00Z", tags="capture")]
    assert audit.main(["engine-window", "--log", _log(tmp_path, rows)]) == 0
    assert (
        capsys.readouterr().out.strip()
        == "engine rows 1 outside window 0 failed 0 overridden 0 inferred 1 of which on the completion floor 0"
    )


@pytest.mark.parametrize(
    ("limit", "counted"),
    [
        ("zcrypto", True),
        ("engine_host", True),
        ("zcrypto-valkey1,zcrypto", True),
        ("", True),
        ("zcrypto-valkey1", False),
        ("cache_host", False),
    ],
)
def test_engine_window_judges_a_cache_link_row_that_reaches_the_engine_host(tmp_path, capsys, limit, counted):
    rows = [_row("2026-09-01T00:03:20Z", limit=limit, tags="firewall,cache-link")]
    assert audit.main(["engine-window", "--log", _log(tmp_path, rows)]) == 0
    expected = "engine rows 1 outside window 1 " if counted else "engine rows 0 outside window 0 "
    assert capsys.readouterr().out.strip().startswith(expected)


def test_engine_window_leaves_out_a_cache_link_row_that_skipped_engine(tmp_path, capsys):
    row = {**_row("2026-09-01T00:03:20Z", tags="firewall,cache-link"), "skip_tags": "engine"}
    assert audit.main(["engine-window", "--log", _log(tmp_path, [row])]) == 0
    assert capsys.readouterr().out.strip().startswith("engine rows 0 outside window 0 ")


def test_an_unreachable_feed_exits_2_rather_than_counting_zero(tmp_path, capsys, monkeypatch):
    def _unreachable(*_args, **_kwargs):
        raise urllib.error.URLError("no route to host")

    monkeypatch.setattr(audit, "fetch_maintenances", _unreachable)
    log = _log(tmp_path, [_row("2026-08-28T23:40:17Z")])
    assert audit.main(["maintenance", "--log", log]) == audit.EXIT_FEED_UNREACHABLE
    captured = capsys.readouterr()
    assert "feed unreachable" in captured.err
    assert captured.out == ""


def test_a_snapshot_reads_back_the_count_the_network_produced(tmp_path, capsys, monkeypatch):
    payload = json.loads(FEED.read_text())["scheduled_maintenances"]
    monkeypatch.setattr(audit, "fetch_maintenances", lambda *_a, **_k: payload)
    log = _log(tmp_path, [_row("2026-08-28T23:40:17Z", limit="nas")])
    snapshot = tmp_path / "feed.json"
    assert audit.main(["maintenance", "--log", log, "--snapshot", str(snapshot)]) == 0
    from_network = capsys.readouterr().out

    def _reached_the_network(*_args, **_kwargs):
        raise AssertionError("the --from-snapshot arm fetched the feed")

    monkeypatch.setattr(audit, "fetch_maintenances", _reached_the_network)
    assert audit.main(["maintenance", "--log", log, "--from-snapshot", str(snapshot)]) == 0
    assert capsys.readouterr().out == from_network


@pytest.mark.parametrize(
    "argv",
    [
        ["engine-window", "--from-snapshot", str(FEED)],
        ["maintenance", "--snapshot", "written.json", "--from-snapshot", str(FEED)],
        ["engine-window", "--venue-facing"],
    ],
)
def test_the_feed_flags_are_refused_where_they_would_do_nothing(tmp_path, argv):
    with pytest.raises(SystemExit) as raised:
        audit.main([*argv, "--log", _log(tmp_path, [_row("2026-09-01T01:00:00Z", tags="engine")])])
    assert raised.value.code == 2


def test_since_counts_the_engine_rows_stamped_at_or_after_it(tmp_path, capsys):
    """All three rows sit 200 s past a boundary, outside the gap; the instant is the second row's, once at an offset."""
    log = _log(
        tmp_path,
        [
            _row("2026-09-01T00:03:20Z", tags="engine"),
            _row("2026-09-01T04:03:20Z", tags="engine"),
            _row("2026-09-01T08:03:20Z", tags="engine"),
        ],
    )
    for since in ("2026-09-01T04:03:20Z", "2026-09-01T06:03:20+02:00"):
        assert audit.main(["engine-window", "--log", log, "--since", since]) == 0
        assert (
            capsys.readouterr().out.strip()
            == "engine rows 2 outside window 2 failed 0 overridden 0 inferred 2 of which on the completion floor 0"
        ), since
    assert audit.main(["engine-window", "--log", log]) == 0
    assert (
        capsys.readouterr().out.strip()
        == "engine rows 3 outside window 3 failed 0 overridden 0 inferred 3 of which on the completion floor 0"
    )


def test_since_narrows_the_maintenance_arm_too(tmp_path, capsys):
    log = _log(tmp_path, [_row("2026-08-28T23:40:17Z"), _row("2026-09-01T00:30:00Z")])
    assert audit.main(["maintenance", "--log", log, "--from-snapshot", str(FEED), "--since", "2026-09-01T00:30:00Z"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "rows inside an API-impacting window 1 of 1",
        "  2026-09-01T00:30:00Z zcrypto REST API rate-limit change",
    ]


@pytest.mark.parametrize("since", ["2026-09-01T04:03:20", "2026-09-01", "yesterday"])
def test_since_refuses_a_value_that_names_no_instant(tmp_path, since):
    with pytest.raises(SystemExit) as raised:
        audit.main(["engine-window", "--log", _log(tmp_path, [_row("2026-09-01T01:00:00Z", tags="engine")]), "--since", since])
    assert raised.value.code == 2


READ_AT = __import__("datetime").datetime(2026, 12, 15, 4, 20, 31, 250000, tzinfo=__import__("datetime").timezone.utc)


def _clone(tmp_path: pathlib.Path) -> pathlib.Path:
    checkout = tmp_path / "clone"
    (checkout / "data").mkdir(parents=True)
    return checkout


def test_a_whole_read_is_kept_under_its_read_time_byte_for_byte(tmp_path):
    feed, upcoming = audit.keep_feed_read(_clone(tmp_path), READ_AT, b'{"a": 1}', b'{"b": 2}')
    assert (feed.name, upcoming.name) == ("20261215T042031Z.json", "20261215T042031Z-upcoming.json")
    assert feed.parent == tmp_path / "clone" / "data" / audit.FEED_SET
    assert (feed.read_bytes(), upcoming.read_bytes()) == (b'{"a": 1}', b'{"b": 2}')
    assert {int(path.stat().st_mtime) for path in (feed, upcoming)} == {int(READ_AT.timestamp())}


def test_a_read_time_already_kept_is_refused_and_left_as_it_was(tmp_path):
    checkout = _clone(tmp_path)
    feed, _ = audit.keep_feed_read(checkout, READ_AT, b"first", b"first")
    with pytest.raises(FileExistsError):
        audit.keep_feed_read(checkout, READ_AT, b"second", b"second")
    assert feed.read_bytes() == b"first"


def test_a_checkout_with_no_data_root_keeps_nothing(tmp_path):
    with pytest.raises(FileNotFoundError):
        audit.keep_feed_read(tmp_path / "no-clone", READ_AT, b"{}", b"{}")
    assert not (tmp_path / "no-clone").exists()


def test_the_main_checkout_is_found_from_a_worktree(tmp_path):
    main = tmp_path / "main"
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", str(main)]
    subprocess.run(["git", "init", "-q", str(main)], check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "x"], check=True)
    subprocess.run([*git, "worktree", "add", "-q", str(tmp_path / "wt")], check=True)
    assert audit.main_checkout(tmp_path / "wt") == main.resolve()
    assert audit.main_checkout(main) == main.resolve()


def test_a_directory_in_no_clone_has_no_main_checkout(tmp_path, monkeypatch):
    (tmp_path / "bare").mkdir()
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    assert audit.main_checkout(tmp_path / "bare") is None


def test_the_push_sends_the_feed_set_alone_from_the_checkout(tmp_path, monkeypatch):
    runs = []
    monkeypatch.setattr(audit.subprocess, "run", lambda argv, **kw: runs.append((argv, kw)) or subprocess.CompletedProcess(argv, 0))
    assert audit.push_feed_set(tmp_path) == 0
    ((argv, kw),) = runs
    assert argv == ["uv", "run", "--no-sync", "zcrypto", "data", "push", "--set", "kraken-maintenance-feed"]
    assert (kw["cwd"], kw["stdout"], "timeout" in kw) == (tmp_path, sys.stderr, False)


@pytest.mark.parametrize("failure", [FileNotFoundError("uv"), PermissionError("uv")])
def test_a_push_that_cannot_run_is_a_failed_push_not_a_raise(tmp_path, monkeypatch, failure):
    def run(argv, **kw):
        raise failure

    monkeypatch.setattr(audit.subprocess, "run", run)
    assert audit.push_feed_set(tmp_path) != 0


@pytest.mark.parametrize(("pushed", "said"), [(0, "pushed to the NAS"), (1, "not on the NAS")])
def test_filing_a_read_keeps_it_then_pushes_it(tmp_path, monkeypatch, pushed, said):
    checkout = _clone(tmp_path)
    monkeypatch.setattr(audit, "push_feed_set", lambda at: pushed if at == checkout else 99)
    line = audit.file_feed_read(checkout, READ_AT, b"{}", b"{}")
    assert said in line and "20261215T042031Z" in line, line
    assert pushed == 0 or f"uv run zcrypto data push --set kraken-maintenance-feed` from {checkout}" in line, line
    assert pushed == 0 or "once no set holds a `.push-held`" in line, line


@pytest.mark.parametrize("where", ["no clone", "a kept read time"])
def test_a_read_not_kept_is_said_and_never_pushed(tmp_path, monkeypatch, where):
    checkout = _clone(tmp_path)
    if where == "a kept read time":
        audit.keep_feed_read(checkout, READ_AT, b"{}", b"{}")
    monkeypatch.setattr(audit, "push_feed_set", lambda at: pytest.fail("a read not kept was pushed"))
    line = audit.file_feed_read(None if where == "no clone" else checkout, READ_AT, b"{}", b"{}")
    assert line.startswith("Kraken's feed read is not kept"), line
