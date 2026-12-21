"""Record 35's Tier 6 control (docs/specs/00184-record35-tier6-design.md): the second batch's control for record 35 alone,
its stored `mean_w_A` compared at three places and every other tested figure as that control compares it. It builds record
35's grid at the registered 0.006 a side, builds a tie again at the two Tier 6 columns, and prints the matched combinations
as the literal the subject module takes, each document in the batch control's shape under this spec's provenance.

Run as `uv run python -m cli.research.tier6_record35_control <mode>`. Every name of `cli.research.tier6_batch2_control` is
read through that module when called, so a patch on it reaches this one.
"""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

from cli.research import tier6_batch2_control as control

_REPO_ROOT = Path(__file__).resolve().parents[2]
SPEC = "docs/specs/00184-record35-tier6-design.md"
RECORD = 35


def missed(figures: dict) -> dict[str, tuple[object, object]]:
    """Each tested figure of record 35 its `figures` do not reproduce, with its computed and stored values: the batch
    control's verdict on every key but `mean_w_A`, which misses when its value rounded to three places is not the stored
    one."""
    out = control.missed(figures, RECORD)
    stored = control.tested(RECORD)["mean_w_A"]
    if round(figures["mean_w_A"], 3) == stored:
        out.pop("mean_w_A", None)
    else:
        out["mean_w_A"] = (figures["mean_w_A"], stored)
    return out


def _provenance() -> tuple[str, str]:
    """HEAD's sha and the spec's sha256, as the checkout holds them now."""
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=_REPO_ROOT, capture_output=True, text=True, check=True).stdout.strip()
    spec = hashlib.sha256((_REPO_ROOT / SPEC).read_bytes()).hexdigest()
    return head, spec


def _header() -> tuple[str, str]:
    """`_provenance`, printed as a mode's first two lines."""
    head, spec = _provenance()
    print(f"# HEAD {head}")
    print(f"# spec {spec}")
    return head, spec


def _field_refusals(source: str, document: dict, field: str, expected: str) -> list[str]:
    if field not in document:
        return [f"{source}: its {field} is missing, not the checkout's {expected}"]
    if document[field] != expected:
        return [f"{source}: its {field} is {document[field]}, not the checkout's {expected}"]
    return []


def _provenance_refusals(sources: list[str], documents: list[dict]) -> list[str]:
    """Each --from document whose `head` or `spec` is missing or not the checkout's: the control, the ties and the literal
    run at one commit under this spec, so a document the batch control wrote, under its own spec, is refused."""
    head, spec = _provenance()
    refusals = []
    for source, document in zip(sources, documents, strict=True):
        refusals += _field_refusals(source, document, "head", head)
        refusals += _field_refusals(source, document, "spec", spec)
    return refusals


def _control(args: argparse.Namespace) -> int:
    refusals = control._set_refusals([RECORD])
    if refusals:
        return control._refuse(refusals)
    head, spec = _header()
    inputs = control.record_inputs(RECORD, *control.load_union(1440, root=control.DATA_ROOT))
    runs = {}
    for combination in control.grid(RECORD):
        figures = control.record_figures(RECORD, inputs, combination)
        misses = missed(figures)
        for key, stored in control.tested(RECORD).items():
            print(control._figure_line(RECORD, combination, key, figures, stored, misses))
        runs[combination] = misses
    result = control.outcome(runs)
    print(f"{RECORD} outcome {result.kind} {result.combinations}")
    records = {str(RECORD): [{"combination": list(c), "misses": misses} for c, misses in runs.items()]}
    control._write(args.out, {"mode": "control", "head": head, "spec": spec, "part": None, "records": records})
    return 0


def _ties(args: argparse.Namespace) -> int:
    refusals = control._set_refusals([RECORD])
    if refusals:
        return control._refuse(refusals)
    documents = control._read(args.sources)
    refusals = _provenance_refusals(args.sources, documents)
    if refusals:
        return control._refuse(refusals)
    merged, refusals = control._merged(documents, (RECORD,))
    if refusals:
        return control._refuse(refusals)
    result = control.outcome(merged[RECORD])
    if result.kind != "tie":
        return control._refuse([f"record {RECORD}: its outcome is {result.kind}, not a tie"])
    head, spec = _header()
    ts, prices = control.load_union(1440, root=control.DATA_ROOT)
    columns = {}
    for name, cost in control.COLUMN_COSTS.items():
        inputs = control.record_inputs(RECORD, ts, prices, cost_per_side=cost)
        figures = {c: control.record_figures(RECORD, inputs, c) for c in result.combinations}
        stored = {c: control.stored_figures(f, RECORD) for c, f in figures.items()}
        keys = control.parted(figures, RECORD)
        if not keys:
            print(f"{RECORD} {name} agree")
        for key in keys:
            print(f"{RECORD} {name} parted {key} " + " ".join(f"{c} {stored[c][key]!r}" for c in result.combinations))
        columns[name] = {"parted": {key: [stored[c][key] for c in result.combinations] for key in keys}}
    combinations = [list(c) for c in result.combinations]
    control._write(
        args.out,
        {"mode": "ties", "head": head, "spec": spec, "record": RECORD, "combinations": combinations, "columns": columns},
    )
    return 0


def _literal(args: argparse.Namespace) -> int:
    documents = control._read(args.sources)
    refusals = _provenance_refusals(args.sources, documents)
    if refusals:
        return control._refuse(refusals)
    merged, refusals = control._merged(documents, (RECORD,))
    if refusals:
        return control._refuse(refusals)
    result = control.outcome(merged[RECORD])
    unread = None
    if result.kind == "none":
        unread = f"# {RECORD} instrument finding"
    elif result.kind == "tie":
        columns = [
            document["columns"][name]["parted"]
            for document in documents
            if document["mode"] == "ties"
            and document["record"] == RECORD
            and tuple(tuple(c) for c in document["combinations"]) == result.combinations
            for name in control.COLUMN_COSTS
        ]
        if not columns:
            unread = f"# {RECORD} tie {result.combinations}, its ties output missing"
        elif any(columns):
            unread = f"# {RECORD} ambiguous {result.combinations}"
    _header()
    if unread is None:
        print("MATCHED = {")
        print(f"    {RECORD}: {result.combinations!r},")
        print("}")
    else:
        print("MATCHED = {}")
        print(unread)
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m cli.research.tier6_record35_control",
        description="Match record 35's rebuild against its stored figures at the registered cost, its mean weight at three places.",
    )
    modes = parser.add_subparsers(dest="mode", required=True)
    control_mode = modes.add_parser("control", help="build each combination of record 35's grid at the registered cost")
    control_mode.add_argument("--out", type=Path, required=True, help="the JSON file the run writes")
    control_mode.set_defaults(run=_control)
    ties = modes.add_parser("ties", help="build record 35's tied combinations at the maker and taker costs")
    ties.add_argument("--from", dest="sources", nargs="+", required=True, help="the control files, read as one")
    ties.add_argument("--out", type=Path, required=True, help="the JSON file the run writes")
    ties.set_defaults(run=_ties)
    literal = modes.add_parser("literal", help="print the matched combinations as a Python literal")
    literal.add_argument("--from", dest="sources", nargs="+", required=True, help="the control and ties files, read as one")
    literal.set_defaults(run=_literal)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
