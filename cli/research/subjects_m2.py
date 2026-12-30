"""The subject of family M2's first try beside the frozen `cli/research/subjects.py`, which merges `M2_SUBJECTS` into its
registry (docs/specs/00187-m2-first-try-design.md): `m2-sign-60d` returns `m2_sign.read`'s metrics of the panel that
`perp_panel.load` makes of the two frozen sets. Every run of it is a trial of its family.

The module's import reads no file and imports no test module, since each container's start-up imports this module through
the subjects registry in an image with neither `docs/` nor `tests/`.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import PurePath

import polars as pl

from cli.alpha import m2_sign
from cli.alpha.errors import AlphaError
from cli.derivatives import perp_panel
from cli.registry.observed import ObservedReader
from cli.research.subject_core import Subject, SubjectError, _b2_over

_NAME = "m2-sign-60d"
_SPEC = "docs/specs/00187-m2-first-try-design.md"
_HOURLY = "kraken-futures-hourly"
_START, _END = datetime(2023, 9, 30, tzinfo=UTC), datetime(2026, 4, 1, tzinfo=UTC)  # the calendar's two ends, a setting of the try


class _Named:
    """`reader` for `perp_panel.load`, naming a file at fault; a polars error or a `TypeError` left bare spends the try."""

    def __init__(self, reader: ObservedReader) -> None:
        self._reader = reader

    def read_series(self, dataset: str, relpath: str, window: tuple[str, str] | None = None) -> pl.DataFrame:
        try:
            return self._reader.read_series(dataset, relpath, window)
        except (pl.exceptions.PolarsError, TypeError) as exc:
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
    # The block's key is `dataset` as spelt, and the store refuses a key with a `..` segment after the attempt's end line.
    bare = PurePath(dataset).name
    if dataset != bare or bare in ("", ".."):
        hint = "the directory's name alone" if bare in ("", "..") else bare
        raise SubjectError(
            f"{_b2_over(_NAME, None)}: --dataset {dataset!r} is not the bare name of a set's directory under the data root: "
            f"pass {hint}"
        )
    try:
        panel = perp_panel.load(_Named(reader), start=_START, end=_END, panel_set=dataset, hourly_set=_HOURLY)
    except AlphaError:
        raise
    except (pl.exceptions.PolarsError, TypeError, ValueError) as exc:
        reason = str(exc).partition("\n")[0]
        raise SubjectError(f"{dataset}'s three files and {_HOURLY}'s three do not lay out as a panel: {reason}") from exc
    return m2_sign.read(panel)


M2_SUBJECTS: dict[str, Subject] = {
    _NAME: Subject(
        _NAME, (60,), (), _build, spec=_SPEC, metric_keys=m2_sign.KEYS, verdict=m2_sign.verdict, family="M2", n_trials=1
    ),
}
