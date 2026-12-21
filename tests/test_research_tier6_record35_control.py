"""Synthetic cases of cli/research/tier6_record35_control.py. Every build and the set's check are stood in on
cli/research/tier6_batch2_control.py, so no case reads `data/`."""

import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from cli.research import tier6_batch2_control as control
from cli.research.tier6_record35_control import main, missed

REPO = Path(__file__).resolve().parents[1]
HEAD = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True, check=True).stdout.strip()
SPEC_SHA256 = hashlib.sha256((REPO / "docs/specs/00184-record35-tier6-design.md").read_bytes()).hexdigest()
BATCH_SPEC_SHA256 = hashlib.sha256((REPO / "docs/specs/00183-tier6-second-batch-design.md").read_bytes()).hexdigest()
TESTED = {"mean_w_A": 0.465, "sharpe_post_warmup": 1.348, "sharpe_full": 1.3135}
MATCHING = {"mean_w_A": 0.4653796046484584, "sharpe_post_warmup": 1.3479677290296486, "sharpe_full": 1.3135}
TIED = ((1, 1, 1, 1, 1), (1, 1, 1, 1, 2))
OCCUPANCY_LEVELS = {"governor_occupancy_0_25": "0.25", "governor_occupancy_0_5": "0.5", "governor_occupancy_1_0": "1.0"}


def _tested(monkeypatch) -> None:
    monkeypatch.setattr(control, "tested", lambda record_id: dict({35: TESTED}[record_id]))


def _builds_fail(monkeypatch) -> None:
    for name in ("load_union", "record_inputs", "record_figures"):
        monkeypatch.setattr(control, name, lambda *args, **kwargs: pytest.fail("a build ran"))


def _runs(matching: tuple) -> dict[tuple, dict]:
    """Record 35's grid, each combination missing `sharpe_full` but those in `matching`."""
    return {c: {} if c in matching else {"sharpe_full": [1.3136, 1.3135]} for c in control.grid(35)}


def _control_doc(entries) -> dict:
    return {
        "mode": "control",
        "head": HEAD,
        "spec": SPEC_SHA256,
        "part": None,
        "records": {"35": [{"combination": list(c), "misses": misses} for c, misses in entries]},
    }


def _ties_doc(maker: dict, taker: dict) -> dict:
    return {
        "mode": "ties",
        "head": HEAD,
        "spec": SPEC_SHA256,
        "record": 35,
        "combinations": [list(c) for c in TIED],
        "columns": {"maker": {"parted": maker}, "taker": {"parted": taker}},
    }


def _write_json(path: Path, doc: dict) -> str:
    path.write_text(json.dumps(doc))
    return str(path)


def _run(capsys, argv: list[str]) -> tuple[int, str, str]:
    rc = main(argv)
    captured = capsys.readouterr()
    return rc, captured.out, captured.err


def _matched(out: str) -> dict:
    namespace: dict = {}
    exec(out, namespace)  # the literal's whole output parses as Python
    return namespace["MATCHED"]


def test_only_mean_w_a_takes_three_places(monkeypatch):
    _tested(monkeypatch)

    assert missed(MATCHING) == {}
    assert control.missed(MATCHING, 35) == {"mean_w_A": (0.4653796046484584, 0.465)}
    assert missed(MATCHING | {"mean_w_A": 0.46549}) == {}
    assert missed(MATCHING | {"mean_w_A": 0.4644}) == {"mean_w_A": (0.4644, 0.465)}
    assert missed(MATCHING | {"mean_w_A": 0.4656}) == {"mean_w_A": (0.4656, 0.465)}
    assert missed(MATCHING | {"sharpe_post_warmup": 1.3484}) == {"sharpe_post_warmup": (1.3484, 1.348)}
    assert missed(MATCHING | {"sharpe_full": 1.3136}) == {"sharpe_full": (1.3136, 1.3135)}

    monkeypatch.setattr(control, "tested", lambda record_id: TESTED | {"mean_w_A": 0.466})
    assert missed(MATCHING | {"mean_w_A": 0.4656}) == {}


def test_the_control_prints_each_figure_and_a_tie_under_the_three_place_rule(tmp_path, monkeypatch, capsys):
    _tested(monkeypatch)
    token = object()
    unions: list[tuple] = []
    inputs_calls: list[tuple] = []
    monkeypatch.setattr(control, "_set_refusals", lambda record_ids: [])
    monkeypatch.setattr(control, "load_union", lambda interval, *, root: unions.append((interval, root)) or ([], {}))
    monkeypatch.setattr(control, "record_inputs", lambda *args, **kwargs: inputs_calls.append((args, kwargs)) or token)

    def record_figures(record_id, inputs, combination):
        assert (record_id, inputs) == (35, token)
        return MATCHING if combination in TIED else MATCHING | {"sharpe_full": 1.3136}

    monkeypatch.setattr(control, "record_figures", record_figures)
    out = tmp_path / "control" / "c.json"

    rc, printed, err = _run(capsys, ["control", "--out", str(out)])

    assert rc == 0 and err == ""
    lines = printed.splitlines()
    assert lines[:2] == [f"# HEAD {HEAD}", f"# spec {SPEC_SHA256}"]
    assert lines[-1] == "35 outcome tie ((1, 1, 1, 1, 1), (1, 1, 1, 1, 2))"
    assert len(lines) == 2 + 20 * len(TESTED) + 1
    assert "35 (1, 1, 1, 1, 2) mean_w_A | computed 0.4653796046484584 | stored 0.465 | match" in lines
    assert "35 (2, 1, 1, 1, 1) sharpe_full | computed 1.3136 | stored 1.3135 | miss" in lines
    assert unions == [(1440, control.DATA_ROOT)]
    assert inputs_calls == [((35, [], {}), {})]
    doc = json.loads(out.read_text())
    assert (doc["mode"], doc["head"], doc["spec"], doc["part"]) == ("control", HEAD, SPEC_SHA256, None)
    assert [tuple(e["combination"]) for e in doc["records"]["35"]] == list(control.grid(35))
    assert len(doc["records"]["35"]) == 20
    assert {tuple(e["combination"]): e["misses"] for e in doc["records"]["35"]} == _runs(TIED)


def test_a_set_refusal_stops_the_control_and_ties_before_any_build(tmp_path, monkeypatch, capsys):
    asked: list[list[int]] = []
    monkeypatch.setattr(control, "_set_refusals", lambda record_ids: asked.append(record_ids) or ["refused"])
    _builds_fail(monkeypatch)
    source = _write_json(tmp_path / "c.json", _control_doc(_runs(TIED).items()))
    written = tmp_path / "out"

    for argv in (
        ["control", "--out", str(written / "c.json")],
        ["ties", "--from", source, "--out", str(written / "ties.json")],
    ):
        asked.clear()
        rc, out, err = _run(capsys, argv)

        assert rc == 2 and out == "", argv[0]
        assert err.splitlines() == ["refused"], argv[0]
        assert asked == [[35]], argv[0]
    assert not written.exists()


def test_a_document_from_another_tree_or_spec_is_refused(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(control, "_set_refusals", lambda record_ids: [])
    _builds_fail(monkeypatch)
    current = _control_doc(_runs(((1, 1, 1, 1, 2),)).items())
    other_head = "0" * 40
    assert BATCH_SPEC_SHA256 != SPEC_SHA256 and other_head != HEAD
    neither = {key: value for key, value in current.items() if key not in ("head", "spec")}
    stale = {
        "spec": (current | {"spec": BATCH_SPEC_SHA256}, [("spec", BATCH_SPEC_SHA256, SPEC_SHA256)]),
        "head": (current | {"head": other_head}, [("head", other_head, HEAD)]),
        "neither": (neither, [("head", "missing", HEAD), ("spec", "missing", SPEC_SHA256)]),
    }
    ties_out = tmp_path / "ties" / "35.json"

    for name, (doc, fields) in stale.items():
        source = _write_json(tmp_path / f"{name}.json", doc)
        expected = [f"{source}: its {field} is {value}, not the checkout's {checkout}" for field, value, checkout in fields]
        for argv in (["ties", "--from", source, "--out", str(ties_out)], ["literal", "--from", source]):
            rc, out, err = _run(capsys, argv)

            assert rc == 2 and out == "", (name, argv[0])
            assert err.splitlines() == expected, (name, argv[0])
    assert not ties_out.parent.exists()

    rc, out, err = _run(capsys, ["literal", "--from", _write_json(tmp_path / "current.json", current)])
    assert rc == 0 and err == ""
    assert _matched(out) == {35: ((1, 1, 1, 1, 2),)}


def test_a_control_document_not_its_grid_once_is_refused(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(control, "_set_refusals", lambda record_ids: [])
    _builds_fail(monkeypatch)
    source = _write_json(tmp_path / "c.json", _control_doc([*_runs(TIED).items(), ((1, 1, 1, 1, 1), {})]))
    expected = ["record 35: its combinations over the --from files are not its grid once: doubled (1, 1, 1, 1, 1)"]
    ties_out = tmp_path / "ties" / "35.json"

    for argv in (["ties", "--from", source, "--out", str(ties_out)], ["literal", "--from", source]):
        rc, out, err = _run(capsys, argv)

        assert rc == 2 and out == "", argv[0]
        assert err.splitlines() == expected, argv[0]
    assert not ties_out.parent.exists()


def test_ties_refuses_a_non_tie_and_builds_a_tie_at_both_columns(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(control, "_set_refusals", lambda record_ids: [])
    _builds_fail(monkeypatch)
    ties_out = tmp_path / "ties" / "35.json"
    unique = _write_json(tmp_path / "unique.json", _control_doc(_runs(((1, 1, 1, 1, 2),)).items()))

    rc, out, err = _run(capsys, ["ties", "--from", unique, "--out", str(ties_out)])

    assert rc == 2 and out == ""
    assert err.splitlines() == ["record 35: its outcome is unique, not a tie"]
    assert not ties_out.parent.exists()

    costs: list[float] = []
    built: list[tuple] = []
    maker, taker = control.COLUMN_COSTS["maker"], control.COLUMN_COSTS["taker"]
    base = {key: 1.0 for key in control.stored_keys(35) if key not in OCCUPANCY_LEVELS} | {
        "n_slices_compared": 8,
        "governor_occupancy": {"0.25": 0.1, "0.5": 0.2, "1.0": 0.7},
    }

    def record_inputs(record_id, ts, prices, *, cost_per_side):
        costs.append(cost_per_side)
        return cost_per_side

    def record_figures(record_id, inputs, combination):
        """Equal at the maker cost; at the taker cost the second combination parts at `n_slices_compared`."""
        built.append((inputs, combination))
        return base | {"n_slices_compared": 7} if (inputs, combination) == (taker, TIED[1]) else base

    monkeypatch.setattr(control, "load_union", lambda interval, *, root: ([], {}))
    monkeypatch.setattr(control, "record_inputs", record_inputs)
    monkeypatch.setattr(control, "record_figures", record_figures)
    control_doc = _write_json(tmp_path / "tied.json", _control_doc(_runs(TIED).items()))

    rc, out, err = _run(capsys, ["ties", "--from", control_doc, "--out", str(ties_out)])

    assert rc == 0 and err == ""
    assert costs == [maker, taker] == [0.0031999999999999997, 0.0045000000000000005]
    assert built == [(maker, TIED[0]), (maker, TIED[1]), (taker, TIED[0]), (taker, TIED[1])]
    assert out.splitlines() == [
        f"# HEAD {HEAD}",
        f"# spec {SPEC_SHA256}",
        "35 maker agree",
        "35 taker parted n_slices_compared (1, 1, 1, 1, 1) 8 (1, 1, 1, 1, 2) 7",
    ]
    doc = json.loads(ties_out.read_text())
    assert (doc["mode"], doc["head"], doc["spec"], doc["record"]) == ("ties", HEAD, SPEC_SHA256, 35)
    assert doc["combinations"] == [list(c) for c in TIED]
    assert doc["columns"] == {"maker": {"parted": {}}, "taker": {"parted": {"n_slices_compared": [8, 7]}}}

    rc, out, err = _run(capsys, ["literal", "--from", control_doc, str(ties_out)])
    assert rc == 0 and err == ""
    assert out.splitlines()[2:] == ["MATCHED = {}", "# 35 ambiguous ((1, 1, 1, 1, 1), (1, 1, 1, 1, 2))"]


def test_the_literal_prints_each_outcome(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(control, "_set_refusals", lambda record_ids: [])
    _builds_fail(monkeypatch)
    unique = _write_json(tmp_path / "unique.json", _control_doc(_runs(((1, 1, 1, 1, 2),)).items()))
    tied = _write_json(tmp_path / "tied.json", _control_doc(_runs(TIED).items()))
    none = _write_json(tmp_path / "none.json", _control_doc(_runs(()).items()))
    agree = _write_json(tmp_path / "agree.json", _ties_doc({}, {}))
    parted = _write_json(tmp_path / "parted.json", _ties_doc({}, {"n_slices_compared": [8, 7]}))
    other_combinations = _write_json(
        tmp_path / "other-combinations.json", {**_ties_doc({}, {}), "combinations": [[1, 1, 1, 1, 1], [1, 1, 1, 1, 3]]}
    )
    other_record = _write_json(tmp_path / "other-record.json", {**_ties_doc({}, {}), "record": 36})
    cases = {
        "unique": ([unique], ["MATCHED = {", "    35: ((1, 1, 1, 1, 2),),", "}"], {35: ((1, 1, 1, 1, 2),)}),
        "agree": ([tied, agree], ["MATCHED = {", "    35: ((1, 1, 1, 1, 1), (1, 1, 1, 1, 2)),", "}"], {35: TIED}),
        "parted": ([tied, parted], ["MATCHED = {}", "# 35 ambiguous ((1, 1, 1, 1, 1), (1, 1, 1, 1, 2))"], {}),
        "missing": ([tied], ["MATCHED = {}", "# 35 tie ((1, 1, 1, 1, 1), (1, 1, 1, 1, 2)), its ties output missing"], {}),
        "other combinations": (
            [tied, other_combinations],
            ["MATCHED = {}", "# 35 tie ((1, 1, 1, 1, 1), (1, 1, 1, 1, 2)), its ties output missing"],
            {},
        ),
        "other record": (
            [tied, other_record],
            ["MATCHED = {}", "# 35 tie ((1, 1, 1, 1, 1), (1, 1, 1, 1, 2)), its ties output missing"],
            {},
        ),
        "none": ([none], ["MATCHED = {}", "# 35 instrument finding"], {}),
    }

    for name, (sources, block, matched) in cases.items():
        rc, out, err = _run(capsys, ["literal", "--from", *sources])

        assert rc == 0 and err == "", name
        assert out.splitlines() == [f"# HEAD {HEAD}", f"# spec {SPEC_SHA256}", *block], name
        assert _matched(out) == matched, name
