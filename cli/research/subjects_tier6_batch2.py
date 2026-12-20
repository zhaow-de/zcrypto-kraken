"""The second batch's Tier 6 readings beside the frozen `cli/research/subjects.py`, which merges `TIER6_BATCH2_SUBJECTS`
into its registry (docs/specs/00183-tier6-second-batch-design.md): `tier6-<id>` runs record `<id>`'s rebuild, the control's
`record_inputs` and `record_figures` (`cli/research/tier6_batch2_control.py`), at the first combination `MATCHED` names for
it, once per column, at Kraken's sixth-tier spot fee as a maker and as a taker with the spread allowance and the short
carry as registered. No subject here has a rule: its run is kept as a reading.

The module's import and `_subject` read no file, since each container's start-up imports this module through the
subjects registry in an image with no `docs/`; a build reads the trial registry when it calls `record_inputs` and
`record_figures`.
"""

from __future__ import annotations

from collections.abc import Callable

import polars as pl

from cli.registry.observed import ObservedReader
from cli.research.subject_core import _ASSETS, Subject, SubjectError, _b2_over, _capturing_union
from cli.research.subjects_tier6 import _FIRST_UNREAD_BAR, Column
from cli.research.tier6_batch2_control import (
    COLUMN_COSTS,
    GROUP_OF,
    INTERVAL_OF,
    record_figures,
    record_gaps,
    record_inputs,
    stored_figures,
    stored_keys,
)

_SPEC = "docs/specs/00183-tier6-second-batch-design.md"

# The control's literal, pasted whole from its `literal` mode's output: each read record's matching combinations in grid
# order, more than one where a tie agreed at both columns. A record with no entry has no subject.
MATCHED: dict[int, tuple[tuple[int, ...], ...]] = {
    17: ((1,),),
    18: ((1,),),
    19: ((1,),),
    20: ((1,),),
    21: ((1,),),
    22: ((1,),),
    23: ((1,),),
    24: ((1,),),
    25: ((1, 1),),
    26: ((1, 1),),
    27: ((1, 1),),
    28: ((1, 1),),
    29: ((1, 1),),
    30: ((1, 1),),
    31: ((1, 1),),
    32: ((1, 1),),
    36: ((1, 1), (1, 2)),
    37: ((1, 1, 1), (1, 2, 1)),
    38: ((1, 1, 1), (1, 2, 1)),
    39: ((1, 1, 1), (1, 2, 1)),
    40: ((1, 2),),
    41: ((1, 2),),
    42: ((1, 2),),
}

# The seeds each group's records were registered with.
_SEEDS = {"A": (42,), "B": (42,), "C": (42,), "D": (42, 7, 1234), "E": (42,)}


def columns(record_id: int) -> tuple[Column, Column]:
    """Every record's two columns at the control's costs."""
    return (
        Column("maker", {"cost_per_side": COLUMN_COSTS["maker"]}),
        Column("taker", {"cost_per_side": COLUMN_COSTS["taker"]}),
    )


def reading_keys(record_id: int, combinations: tuple[tuple[int, ...], ...]) -> frozenset[str]:
    """Each stored figure under each column's prefix, and each combination's candidate number at each gap as
    `combination_<j>_<gap>`, `j` from 1 in the literal's order."""
    figures = {f"{column.name}_{key}" for column in columns(record_id) for key in stored_keys(record_id)}
    named = {f"combination_{j}_{gap.keyword}" for j in range(1, len(combinations) + 1) for gap in record_gaps(record_id)}
    return frozenset(figures | named)


def _refuse_price_files(reader: ObservedReader, dataset: str, interval: int, name: str) -> None:
    """Each of the ten files read whole, as the union reads it, so the reader records the one read both make. A close
    that is not a finite positive number is refused here: record 35's book divides by it with no refusal of its own."""
    for asset in _ASSETS:
        relpath = f"{asset}/EUR/{interval}.parquet"
        try:
            frame = reader.read_series(dataset, relpath)
            late = frame.filter(pl.col("ts") >= _FIRST_UNREAD_BAR)["ts"]
            unusable = frame.filter(pl.col("close").is_not_null() & ~(pl.col("close").is_finite() & (pl.col("close") > 0)))["ts"]
        except pl.exceptions.PolarsError as exc:
            raise SubjectError(f"{_b2_over(name, None)}: {dataset}/{relpath}: {exc}") from exc
        if len(late):
            raise SubjectError(
                f"{_b2_over(name, None)}: {dataset}/{relpath} holds a bar at {late.min()}, on or after "
                f"{_FIRST_UNREAD_BAR:%Y-%m-%d %H:%M} UTC, past every registered record's returns"
            )
        if len(unusable):
            raise SubjectError(
                f"{_b2_over(name, None)}: {dataset}/{relpath}: a close that is not a finite positive number at {unusable.min()}"
            )


def _build(
    record_id: int,
    combinations: tuple[tuple[int, ...], ...],
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None,
    accept_holes: bool,
) -> dict:
    """The record's inputs built once a column at its cost, and the first combination's figures from them; every other
    combination of the entry is named, never built."""
    name = f"tier6-{record_id}"
    if window is not None:
        raise SubjectError(f"{_b2_over(name, window)}: it reads each record's full history; drop --window")
    if as_of is not None:
        raise SubjectError(f"{_b2_over(name, None)}: it reads each record's full history; drop --as-of")
    interval = INTERVAL_OF[GROUP_OF[record_id]]
    _refuse_price_files(reader, dataset, interval, name)
    try:
        ts, prices = _capturing_union(reader, dataset, interval, None, None, accept_holes)
    except SubjectError as exc:
        raise SubjectError(f"{_b2_over(name, None)}: {exc}") from exc
    metrics = {}
    for column in columns(record_id):
        inputs = record_inputs(record_id, ts, prices, **column.keywords)
        figures = record_figures(record_id, inputs, combinations[0])
        metrics |= {f"{column.name}_{key}": value for key, value in stored_figures(figures, record_id).items()}
    for j, combination in enumerate(combinations, start=1):
        for gap, candidate in zip(record_gaps(record_id), combination, strict=True):
            metrics[f"combination_{j}_{gap.keyword}"] = candidate
    return metrics


def _tier6_build(record_id: int, combinations: tuple[tuple[int, ...], ...]) -> Callable[..., dict]:
    def build(
        reader: ObservedReader,
        dataset: str,
        window: tuple[str, str] | None,
        as_of: str | None = None,
        accept_holes: bool = False,
    ) -> dict:
        return _build(record_id, combinations, reader, dataset, window, as_of, accept_holes)

    return build


def _subject(record_id: int, combinations: tuple[tuple[int, ...], ...]) -> Subject:
    group = GROUP_OF[record_id]
    return Subject(
        f"tier6-{record_id}",
        (INTERVAL_OF[group],),
        _ASSETS,
        _tier6_build(record_id, combinations),
        spec=_SPEC,
        metric_keys=reading_keys(record_id, combinations),
        seeds=_SEEDS[group],
    )


TIER6_BATCH2_SUBJECTS: dict[str, Subject] = {f"tier6-{record_id}": _subject(record_id, c) for record_id, c in MATCHED.items()}
