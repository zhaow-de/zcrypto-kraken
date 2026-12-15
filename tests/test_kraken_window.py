"""infra/scripts/kraken-window.py: the window converge.sh refuses a venue-facing run inside, judged against a feed read whole."""

from __future__ import annotations

import ast
import datetime as dt
import http.client
import importlib.util
import json
import pathlib
import re
import subprocess
import sys

import pytest
import yaml

REPO = pathlib.Path(__file__).resolve().parents[1]
GATE = REPO / "infra" / "scripts" / "kraken-window.py"
NOW = dt.datetime(2026, 12, 1, 12, 0, tzinfo=dt.timezone.utc)


def _load(path: pathlib.Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


gate = _load(GATE, "kraken_window")
pins = _load(REPO / "infra" / "scripts" / "pins-converged.py", "pins_converged_for_the_gate")


def _stamp(moment: dt.datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _entry(begins_in_min: int, lasts_min: int, **fields) -> dict:
    begins = NOW + dt.timedelta(minutes=begins_in_min)
    return {
        "id": "w1ndow000000",
        "name": "Order Entry System Maintenance",
        "status": "scheduled",
        "components": [{"name": "WebSocket API"}],
        "scheduled_for": _stamp(begins),
        "scheduled_until": _stamp(begins + dt.timedelta(minutes=lasts_min)),
        **fields,
    }


def test_the_venue_facing_hosts_are_where_the_capture_engine_and_ops_roles_run():
    """The gate reads a host as venue-facing unless `NO_VENUE_EXPOSURE` names it; converge.sh's host set less that
    constant is held to the hosts the inventory places under the plays of `site.yml` that run those three roles."""
    groups = pins.inventory_groups(REPO)
    plays = yaml.safe_load((REPO / "infra" / "ansible" / "site.yml").read_text())
    speaking = {
        *groups[play["hosts"]]
        for play in plays
        if {"capture", "engine", "ops"} & {r["role"] if isinstance(r, dict) else r for r in play.get("roles") or []}
    }
    script = (REPO / "infra" / "ansible" / "scripts" / "converge.sh").read_text()
    hosts = set(re.search(r'^HOSTS="([^"]*)"', script, re.MULTILINE).group(1).split())
    assert speaking == hosts - gate.audit.NO_VENUE_EXPOSURE == {"zcrypto", "zcrypto-red", "zcrypto-ops"}, speaking


@pytest.mark.parametrize(
    ("entry", "is_a_window"),
    [
        pytest.param(_entry(-30, 60), True, id="open-now"),
        pytest.param(_entry(59, 60), True, id="opens-inside-the-horizon"),
        pytest.param(_entry(61, 60), False, id="opens-past-the-horizon"),
        pytest.param(_entry(-120, 60, status="completed"), False, id="over"),
        pytest.param(_entry(-30, 60, status="completed"), True, id="completed-early-inside-its-span"),
        pytest.param(_entry(-120, 60, status="in_progress"), True, id="in-progress-past-its-span"),
        pytest.param(_entry(-120, 60, status="verifying"), True, id="verifying-past-its-span"),
        pytest.param(_entry(-30, 60, components=[], name="Spot REST API maintenance"), True, id="the-word-in-its-name"),
        pytest.param(
            _entry(-30, 60, components=[], name="Maintenance", incident_updates=[{"body": "WebSocket clients disconnect"}]),
            True,
            id="the-word-in-an-update",
        ),
        pytest.param(_entry(-30, 60, components=[{"name": "Website"}], name="Website restart"), False, id="no-api"),
        pytest.param(_entry(-30, 60, id="3zrrdvpscrx8"), False, id="ruled-not-a-window"),
    ],
)
def test_a_window_is_an_api_impacting_entry_over_the_run_or_under_way(entry, is_a_window):
    assert gate.windows_over([entry], NOW) == ([entry] if is_a_window else [])


@pytest.mark.parametrize(
    "entry",
    [
        pytest.param(_entry(-30, 60, scheduled_until=None), id="no-end"),
        pytest.param({k: v for k, v in _entry(-30, 60).items() if k != "scheduled_for"}, id="no-start-key"),
        pytest.param({k: v for k, v in _entry(-30, 60).items() if k != "scheduled_until"}, id="no-end-key"),
        pytest.param(_entry(-30, 60, scheduled_for="tomorrow"), id="not-an-instant"),
        pytest.param(_entry(-30, 60, scheduled_for="2026-12-01T11:30:00"), id="no-offset"),
        pytest.param(_entry(90, 60, scheduled_until="2026-12-01T14:30:00"), id="no-offset-on-the-end"),
        pytest.param(_entry(-120, 60, status=["in_progress"]), id="a-status-not-a-string"),
    ],
)
def test_an_api_impacting_entry_without_a_readable_span_is_an_unread_feed(entry):
    with pytest.raises(gate.Unread):
        gate.windows_over([entry], NOW)


@pytest.mark.parametrize(
    "entry",
    [
        pytest.param(_entry(-30, 60, components=None), id="components-null"),
        pytest.param(_entry(-30, 60, components=["WebSocket API"]), id="a-component-not-an-object"),
        pytest.param(_entry(-30, 60, components=[], name=None), id="name-null"),
        pytest.param(_entry(-30, 60, id=["w1ndow000000"]), id="an-id-not-a-string"),
    ],
)
def test_an_entry_the_window_test_cannot_read_is_an_unread_feed(entry):
    with pytest.raises(gate.Unread):
        gate.windows_over([entry], NOW)


class _ShortBody:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        raise http.client.IncompleteRead(b'{"scheduled_maintenances": [', 462)


def test_a_body_short_of_its_length_is_an_unread_feed(monkeypatch):
    monkeypatch.setattr(gate.urllib.request, "urlopen", lambda *args, **kwargs: _ShortBody())
    with pytest.raises(gate.Unread, match="IncompleteRead"):
        gate.read_feed(gate.audit.FEED_URL)


def test_the_upcoming_list_is_the_one_kraken_serves_beside_the_feed():
    assert gate.upcoming_url(gate.audit.FEED_URL) == "https://status.kraken.com/api/v2/scheduled-maintenances/upcoming.json"


EMPTY = '{"scheduled_maintenances": []}'


def _run(tmp_path, monkeypatch, capsys, body: str | None, *args: str, upcoming: str | None = EMPTY) -> tuple[int, dict | None, str]:
    path = tmp_path / "feed.json"
    if body is not None:
        path.write_text(body)
    if upcoming is not None:
        (tmp_path / "feed").mkdir(exist_ok=True)
        (tmp_path / "feed" / "upcoming.json").write_text(upcoming)
    monkeypatch.setenv(gate.FEED_ENV, path.as_uri())
    rc = gate.main(list(args))
    out, err = capsys.readouterr()
    return rc, (json.loads(out) if out else None), err


def _live(begins_in_min: int, lasts_min: int, **fields) -> str:
    begins = dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=begins_in_min)
    span = {"scheduled_for": _stamp(begins), "scheduled_until": _stamp(begins + dt.timedelta(minutes=lasts_min))}
    entry = {**_entry(0, 0), **span, **fields}
    return json.dumps({"scheduled_maintenances": [entry]})


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(None, id="absent"),
        pytest.param('{"scheduled_maintenances": [{"id": "a"', id="truncated"),
        pytest.param("<html>502 Bad Gateway</html>", id="not-json"),
        pytest.param('{"scheduled_maintenances": []}', id="empty"),
        pytest.param('{"page": {}}', id="no-entries"),
        pytest.param("[]", id="not-an-object"),
        pytest.param('{"scheduled_maintenances": ["Order Entry"]}', id="an-entry-not-an-object"),
        pytest.param(json.dumps({"scheduled_maintenances": [_entry(-30, 60, components=None)]}), id="components-null"),
        pytest.param(json.dumps({"scheduled_maintenances": [_entry(-30, 60, components=[], name=None)]}), id="name-null"),
    ],
)
def test_a_feed_not_read_whole_refuses_a_venue_facing_run(tmp_path, monkeypatch, capsys, body):
    rc, record, err = _run(tmp_path, monkeypatch, capsys, body, "--limit", "zcrypto-red")
    assert rc == 1, err
    assert (record["verdict"], record["override"]) == ("unreadable", False), record
    assert "REFUSED" in err and "no evidence the window is clear" in err, err
    assert "NOT_A_WINDOW" not in err, err


@pytest.mark.parametrize(
    "upcoming",
    [
        pytest.param(None, id="absent"),
        pytest.param("<html>502 Bad Gateway</html>", id="not-json"),
        pytest.param('{"page": {}}', id="no-entries"),
    ],
)
def test_an_upcoming_list_not_read_whole_refuses_a_venue_facing_run(tmp_path, monkeypatch, capsys, upcoming):
    rc, record, err = _run(tmp_path, monkeypatch, capsys, _live(-180, 60), "--limit", "zcrypto-red", upcoming=upcoming)
    assert (rc, record["verdict"]) == (1, "unreadable"), err
    assert "upcoming.json" in err, err


@pytest.mark.parametrize(
    "feed",
    [
        pytest.param(_live(-180, 60, id="0ver00000000"), id="a-window-only-the-upcoming-list-carries"),
        pytest.param(_live(-10, 60), id="a-window-both-carry"),
    ],
)
def test_the_upcoming_list_is_read_beside_the_feed_and_merged_by_id(tmp_path, monkeypatch, capsys, feed):
    rc, record, err = _run(tmp_path, monkeypatch, capsys, feed, "--limit", "zcrypto", upcoming=_live(-10, 60))
    assert (rc, record["verdict"], record["windows"]) == (1, "window", ["w1ndow000000"]), err


def test_a_host_with_no_venue_exposure_reads_nothing_and_prints_nothing(tmp_path, monkeypatch, capsys):
    assert _run(tmp_path, monkeypatch, capsys, None, "--limit", "zcrypto-mon") == (0, None, "")


def test_a_clear_feed_admits_the_run_and_records_the_read(tmp_path, monkeypatch, capsys):
    rc, record, err = _run(tmp_path, monkeypatch, capsys, _live(90, 60), "--limit", "zcrypto")
    assert rc == 0, err
    assert (record["verdict"], record["windows"], record["override"]) == ("clear", [], False), record
    assert (record["feed"], record["feed_substituted"]) == ((tmp_path / "feed.json").as_uri(), True), record
    assert "stands in for Kraken's feed" in err, err


def test_only_kraken_s_own_feed_is_booked_as_no_substitute(monkeypatch, capsys):
    monkeypatch.delenv(gate.FEED_ENV, raising=False)
    monkeypatch.setattr(gate, "read_feeds", lambda url, bodies=None: json.loads(_live(-180, 60))["scheduled_maintenances"])
    assert gate.main(["--limit", "zcrypto"]) == 0
    out, err = capsys.readouterr()
    assert (json.loads(out)["feed"], json.loads(out)["feed_substituted"]) == (gate.audit.FEED_URL, False), out
    assert "stands in" not in err, err


@pytest.mark.parametrize(
    ("reason", "admitted"),
    [
        pytest.param("the secondary's capture is down and cannot wait", True, id="a-reason"),
        pytest.param("urgent", False, id="too-short"),
        pytest.param("    x    ", False, id="padded"),
        pytest.param(True, False, id="a-boolean"),
        pytest.param(None, False, id="null"),
    ],
)
def test_the_override_admits_a_window_only_with_a_reason(tmp_path, monkeypatch, capsys, reason, admitted):
    operands = "converge_primary=true\x1e" + json.dumps({gate.OVERRIDE: reason})
    rc, record, err = _run(tmp_path, monkeypatch, capsys, _live(-10, 60), "--limit", "zcrypto", "--operands", operands)
    assert (rc, record["verdict"], record["windows"], record["override"]) == (
        0 if admitted else 1,
        "window",
        ["w1ndow000000"],
        admitted,
    ), err
    assert ("accepted" in err) is admitted and ("REFUSED" in err) is not admitted, err
    assert ("is a reason of more than 8 characters" in err) is not admitted, err
    assert ("NOT_A_WINDOW" in err) is not admitted, err


def test_a_window_refuses_a_venue_facing_run_and_names_each_way_out(tmp_path, monkeypatch, capsys):
    rc, record, err = _run(tmp_path, monkeypatch, capsys, _live(-10, 60), "--limit", "zcrypto")
    assert (rc, record["verdict"], record["windows"], record["override"]) == (1, "window", ["w1ndow000000"], False), err
    assert "REFUSED -- zcrypto speaks to the venue" in err and "(scheduled, id w1ndow000000)" in err, err
    assert "wait it out" in err and "NOT_A_WINDOW" in err, err
    assert "is a reason of more than 8 characters" not in err, err


def test_an_entry_without_a_readable_span_names_its_id_and_the_ruling_that_takes_it_out(tmp_path, monkeypatch, capsys):
    body = json.dumps({"scheduled_maintenances": [_entry(-30, 60, scheduled_until=None)]})
    rc, record, err = _run(tmp_path, monkeypatch, capsys, body, "--limit", "zcrypto-red")
    assert (rc, record["verdict"]) == (1, "unreadable"), err
    assert "id w1ndow000000" in err and "NOT_A_WINDOW" in err, err


def test_an_override_over_a_clear_read_admitted_nothing(tmp_path, monkeypatch, capsys):
    operands = json.dumps({gate.OVERRIDE: "the secondary's capture is down and cannot wait"})
    rc, record, _err = _run(tmp_path, monkeypatch, capsys, _live(90, 60), "--limit", "zcrypto", "--operands", operands)
    assert (rc, record["verdict"], record["override"]) == (0, "clear", False), record


def test_the_override_admits_a_feed_the_window_test_cannot_read(tmp_path, monkeypatch, capsys):
    body = json.dumps({"scheduled_maintenances": [_entry(-30, 60, components=None)]})
    operands = json.dumps({gate.OVERRIDE: "the secondary's capture is down and cannot wait"})
    rc, record, err = _run(tmp_path, monkeypatch, capsys, body, "--limit", "zcrypto-red", "--operands", operands)
    assert (rc, record["verdict"], record["override"]) == (0, "unreadable", True), err


class _Served:
    def __init__(self, body: bytes):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self.body


def _kraken_serves(monkeypatch, feed: str, upcoming: str = EMPTY) -> dict[str, bytes]:
    monkeypatch.delenv(gate.FEED_ENV, raising=False)
    served = {gate.audit.FEED_URL: feed.encode(), gate.upcoming_url(gate.audit.FEED_URL): upcoming.encode()}
    monkeypatch.setattr(gate.urllib.request, "urlopen", lambda request, timeout: _Served(served[request.full_url]))
    return served


def _no_push(monkeypatch) -> None:
    monkeypatch.setattr(
        gate.audit, "push_feed_set", lambda checkout: pytest.fail("the gate pushed: converge.sh pushes once it ends")
    )


def _kept(checkout: pathlib.Path) -> list[str]:
    keep = checkout / "data" / gate.audit.FEED_SET
    return sorted(path.name for path in keep.iterdir()) if keep.exists() else []


@pytest.mark.parametrize(("begins_in_min", "rc"), [(90, 0), (-10, 1)], ids=["clear", "window"])
def test_a_whole_read_of_kraken_s_feed_is_kept_in_the_checkout_and_named_for_converge_sh_s_push(
    tmp_path, monkeypatch, capsys, begins_in_min, rc
):
    served = _kraken_serves(monkeypatch, _live(begins_in_min, 60))
    _no_push(monkeypatch)
    checkout = tmp_path / "clone"
    (checkout / "data").mkdir(parents=True)
    named = tmp_path / "kept"
    assert gate.main(["--limit", "zcrypto", "--keep", str(checkout), "--kept", str(named)]) == rc
    out, err = capsys.readouterr()
    stamp = dt.datetime.strptime(json.loads(out)["read_at"], "%Y-%m-%dT%H:%M:%SZ").strftime("%Y%m%dT%H%M%SZ")
    assert _kept(checkout) == [f"{stamp}-upcoming.json", f"{stamp}.json"], err
    keep = checkout / "data" / gate.audit.FEED_SET
    assert (keep / f"{stamp}.json").read_bytes() == served[gate.audit.FEED_URL]
    assert (keep / f"{stamp}-upcoming.json").read_bytes() == served[gate.upcoming_url(gate.audit.FEED_URL)]
    assert named.read_text() == f"{stamp}.json\n" and "converge.sh pushes it once it ends" in err, err


def test_a_whole_read_without_a_checkout_to_keep_it_in_is_not_filed(tmp_path, monkeypatch, capsys):
    _kraken_serves(monkeypatch, _live(90, 60))
    _no_push(monkeypatch)
    assert gate.main(["--limit", "zcrypto", "--kept", str(tmp_path / "kept")]) == 0
    err = capsys.readouterr().err
    assert not (tmp_path / "kept").exists() and "Kraken's feed read" not in err, err


def test_a_substituted_feed_is_not_kept(tmp_path, monkeypatch, capsys):
    _no_push(monkeypatch)
    (tmp_path / "clone" / "data").mkdir(parents=True)
    keep = ["--keep", str(tmp_path / "clone"), "--kept", str(tmp_path / "kept")]
    rc, record, err = _run(tmp_path, monkeypatch, capsys, _live(90, 60), "--limit", "zcrypto", *keep)
    assert (rc, record["feed_substituted"]) == (0, True), err
    assert (_kept(tmp_path / "clone"), (tmp_path / "kept").exists()) == ([], False), err


def test_a_feed_not_read_whole_is_not_kept(tmp_path, monkeypatch, capsys):
    _kraken_serves(monkeypatch, _live(90, 60), upcoming="not json")
    _no_push(monkeypatch)
    (tmp_path / "clone" / "data").mkdir(parents=True)
    assert gate.main(["--limit", "zcrypto", "--keep", str(tmp_path / "clone"), "--kept", str(tmp_path / "kept")]) == 1
    assert json.loads(capsys.readouterr().out)["verdict"] == "unreadable"
    assert (_kept(tmp_path / "clone"), (tmp_path / "kept").exists()) == ([], False)


@pytest.mark.parametrize(
    ("data_root", "named_dir", "said"), [(False, False, "is not kept"), (True, True, "not named for converge.sh")]
)
def test_a_read_not_filed_changes_no_verdict(tmp_path, monkeypatch, capsys, data_root, named_dir, said):
    _kraken_serves(monkeypatch, _live(90, 60))
    _no_push(monkeypatch)
    if data_root:
        (tmp_path / "clone" / "data").mkdir(parents=True)
    if named_dir:
        (tmp_path / "kept").mkdir()
    assert gate.main(["--limit", "zcrypto", "--keep", str(tmp_path / "clone"), "--kept", str(tmp_path / "kept")]) == 0
    out, err = capsys.readouterr()
    assert json.loads(out)["verdict"] == "clear" and said in err, err
    assert len(_kept(tmp_path / "clone")) == 2 * int(data_root)


def _imports_on_load(path: pathlib.Path) -> set[str]:
    """The top-level package of every import a module runs when it is loaded, a function body's out."""
    found: set[str] = set()

    def visit(nodes) -> None:
        for node in nodes:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if isinstance(node, ast.Import):
                found.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                found.add(node.module.split(".")[0])
            visit(ast.iter_child_nodes(node))

    visit(ast.parse(path.read_text()).body)
    return found


def _standard_library_alone() -> None:
    for path in (GATE, REPO / "infra" / "scripts" / "deploy-log-audit.py"):
        imports = _imports_on_load(path)
        assert {"json", "urllib"} <= imports, (path, imports)
        assert imports - sys.stdlib_module_names == set(), path


SYSTEM_PYTHON = pathlib.Path("/usr/bin/python3")
# Registered in sys.modules as a run registers __main__: a dataclass looks its own module up there while it is built.
_LOAD_BY_PATH = (
    "import importlib.util, sys; sys.path[:0] = sys.argv[2:]; "
    "spec = importlib.util.spec_from_file_location('loaded', sys.argv[1]); "
    "module = sys.modules['loaded'] = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)"
)


def _loads_under_the_system_interpreter(path: pathlib.Path = GATE, *on_path: pathlib.Path) -> None:
    assert SYSTEM_PYTHON.is_file(), f"{SYSTEM_PYTHON} is missing, and {path.name}'s bound on its syntax is unproven"
    argv = [str(SYSTEM_PYTHON), "-I", "-B", "-c", _LOAD_BY_PATH, str(path), *map(str, on_path)]
    loaded = subprocess.run(argv, capture_output=True, text=True)
    assert loaded.returncode == 0, loaded.stderr


@pytest.mark.parametrize(
    "arm",
    [
        pytest.param(_standard_library_alone, id="standard_library_alone"),
        pytest.param(_loads_under_the_system_interpreter, id="loads_under_usr_bin_python3"),
    ],
)
def test_the_gate_runs_under_the_system_interpreter(arm):
    """converge.sh runs the gate with the `python3` on the owner's PATH, which may be `/usr/bin/python3`: no
    third-party module, and no syntax or load-time call that interpreter refuses, in the gate or the audit it loads."""
    arm()


@pytest.mark.parametrize(
    "script",
    [pytest.param("host_run_sh.py", id="host_run_sh"), pytest.param("cache-prefix-clear.py", id="cache_prefix_clear")],
)
def test_a_script_a_system_python3_runs_loads_under_it(script):
    """host-run.sh runs its judge, and the bash guard loads it, under the bare `python3` of a PATH that may lack uv's
    install, and the engine host's `sudo python3` runs cache-prefix-clear.py: no syntax or load-time call
    `/usr/bin/python3` refuses, in either."""
    _loads_under_the_system_interpreter(REPO / "infra" / "scripts" / script)


_ROLES = REPO / "infra" / "ansible" / "roles"
_ROLE_PYTHON = sorted(_ROLES.glob("*/files/*.py"))


def test_the_role_python_set_sees_the_shared_selfcheck_module():
    assert _ROLES / "node_common" / "files" / "zcrypto_selfcheck.py" in _ROLE_PYTHON


@pytest.mark.parametrize("path", _ROLE_PYTHON, ids=lambda path: path.name)
def test_python_a_role_ships_loads_under_the_system_python3(path):
    """node_common's selfcheck unit runs each role's selfcheck under the host's `/usr/bin/python3`, `zcrypto_selfcheck` on its
    `PYTHONPATH`: no syntax or load-time call that interpreter refuses, in any of them."""
    _loads_under_the_system_interpreter(path, _ROLES / "node_common" / "files")
