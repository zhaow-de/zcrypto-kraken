"""The funding read's subject beside the frozen `cli/research/subjects.py`, which merges `M1_SUBJECTS` into its registry
(docs/specs/00186-funding-read-design.md): `m1-funding-read` lays out the frozen panel's contracts, recorded cost and
funding and the hourly set's recorded cost of a 10,000 USD order as `perp_list.Panel` and returns
`funding_read.read`'s reading of it. It has no rule: its run is kept as a reading.

The module's import reads no file and imports no test module, since each container's start-up imports this module through
the subjects registry in an image with neither `docs/` nor `tests/`.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import PurePath

import polars as pl

from cli.alpha import funding_read
from cli.derivatives import perp_panel
from cli.registry.observed import ObservedReader
from cli.research.subject_core import Subject, SubjectError, _b2_over

_NAME = "m1-funding-read"
_SPEC = "docs/specs/00186-funding-read-design.md"
_PANEL, _HOURLY = "kraken-futures-panel", "kraken-futures-hourly"
# The calendar's two ends, a setting of the read: literals here, so a move of `perp_panel`'s defaults moves no stored reading.
_START, _END = datetime(2023, 9, 30, tzinfo=UTC), datetime(2026, 4, 1, tzinfo=UTC)
# The sha256 of the four files the read opens, which a set under the panel's own name is held to.
_PINNED = {
    (_PANEL, "contracts.parquet"): "4e8d382c6319949d20e0acb0f8fa2454f175ef66a8e2f60cf476a2a2147f1770",
    (_PANEL, "costs.parquet"): "11a64637ae9cd16c6e1629358a75fbf034c2133d663454295599dc8dc21048c2",
    (_PANEL, "funding.parquet"): "e31dc498368bfd399e23578f40fa627589260f732597334066774fb9ba9fe26a",
    (_HOURLY, "cost10.parquet"): "c3a21ab1266024c5e0bbf39cb6ccd00d798e0a93a4d9b8eee18cb501b831111e",
}
# The hourly set's trade and mark candles, of which the read opens neither file: the panel is laid out with no row of either.
_CANDLES = {"ts": pl.Datetime("us", "UTC"), "contract": pl.String} | dict.fromkeys(
    ("open", "high", "low", "close", "volume"), pl.Float64
)


def _whole(reader: ObservedReader, dataset: str, relpath: str) -> pl.DataFrame:
    try:
        return reader.read_series(dataset, relpath)
    except (pl.exceptions.PolarsError, OSError) as exc:
        raise SubjectError(f"{dataset}/{relpath}: {exc}") from exc


def _build(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    if window is not None or as_of is not None:
        raise SubjectError(
            f"{_b2_over(_NAME, window)}: it reads two frozen sets whole, never a window or an as-of: drop --window and --as-of"
        )
    # The pin below is held to the set's name, so a path that spells the panel's directory another way is no name to read by.
    bare = PurePath(dataset).name
    if dataset != bare or bare in ("", ".."):
        hint = "the directory's name alone" if bare in ("", "..") else bare
        raise SubjectError(
            f"{_b2_over(_NAME, None)}: --dataset {dataset!r} is not the bare name of a set's directory under the data root: "
            f"pass {hint}"
        )
    contracts = _whole(reader, dataset, "contracts.parquet")
    costs = _whole(reader, dataset, "costs.parquet")
    funding = _whole(reader, dataset, "funding.parquet")
    cost10 = _whole(reader, _HOURLY, "cost10.parquet")
    if dataset == _PANEL:
        held = {(name, relpath): digest for name, entry in reader.block().items() for relpath, digest in entry["files"].items()}
        faults = [
            f"{name}/{relpath} is not of the pinned bytes"
            for (name, relpath), digest in _PINNED.items()
            if held.get((name, relpath)) != digest
        ]
        faults += [f"{name}/{relpath} was read and is none of the four" for name, relpath in held if (name, relpath) not in _PINNED]
        if faults:
            raise SubjectError(
                f"{_b2_over(_NAME, None)}: a set named {_PANEL} is read by the pinned sha256 of its four files: {'; '.join(faults)}"
            )
    unpriced = pl.DataFrame(schema=_CANDLES)
    try:
        panel = perp_panel.build(
            contracts=contracts, costs=costs, cost10=cost10, funding=funding, trade=unpriced, mark=unpriced, start=_START, end=_END
        )
    except pl.exceptions.PolarsError as exc:
        reason = str(exc).partition("\n")[0]
        raise SubjectError(f"{dataset}'s three files and {_HOURLY}/cost10.parquet do not lay out as a panel: {reason}") from exc
    return funding_read.read(panel)


M1_SUBJECTS: dict[str, Subject] = {
    _NAME: Subject(_NAME, (60,), (), _build, spec=_SPEC, metric_keys=funding_read.KEYS),
}
