"""What every subject module shares: the subject's declaration, its refusal, the errors an evaluation ends in, and the
frozen helpers a family beside `cli/research/subjects.py` reads, moved here so no sibling imports the frozen module."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import polars as pl

from cli.alpha.errors import AlphaError
from cli.backtest.errors import BacktestError
from cli.benchmark.errors import BenchmarkError
from cli.features.errors import FeatureError
from cli.portfolio.builder import CombinedSystemConfig
from cli.portfolio.crossfreq_system import CrossfreqSystemConfig, CrossfreqSystemResult, build_crossfreq_system_fast
from cli.portfolio.errors import PortfolioError
from cli.portfolio.record44_legs import load_union
from cli.registry.observed import ObservedReader
from cli.risk.errors import RiskError
from cli.validation import ValidationError

PPY_DAILY = 365


class SubjectError(Exception):
    """A subject's refusal of an input it cannot evaluate, its message naming the series or the window: the command exits
    1 on it, never a traceback."""


# The class of every error a subject's build can raise from a compute package; one more is added here and to
# `_COMPUTE_ERRORS` in tests/research_family_fixtures.py.
EVALUATION_ERRORS = (AlphaError, BacktestError, BenchmarkError, FeatureError, PortfolioError, RiskError, ValidationError)


@dataclass(frozen=True)
class Subject:
    name: str
    intervals: tuple[int, ...]
    assets: tuple[str, ...]
    build: Callable[[ObservedReader, str, tuple | None, str | None, bool], dict]
    spec: str | None = None  # repo-relative path; its sha256 is the record's spec_hash
    metric_keys: frozenset[str] = frozenset()  # exactly the keys build returns
    seeds: tuple[int, ...] = ()
    verdict: Callable[[dict], str | None] | None = None  # docs/specs/00129 D4; None: evaluate-only
    no_verdict: str | None = None  # docs/specs/00129 D4, D7: the outcome a reading carries when the rule returns None
    incumbent: str | None = None  # docs/specs/00129 D3: the subject whose book this one builds in the same run
    family: str | None = None  # docs/specs/00133 D4: the registry family key a ruled subject's trials count against
    n_trials: int | None = None  # docs/specs/00133 D4: the count its kill bars deflate at, frozen once a record or reading lands


def _capturing_union(
    reader: ObservedReader,
    dataset: str,
    interval: int,
    window: tuple[str, str] | None,
    as_of: str | None,
    accept_holes: bool,
):
    """The bare relative root makes each path `load_union` composes `<BASE>/<QUOTE>/<interval>.parquet`: a frozen
    dataset's relative key, or, read as of a day, the rolling dataset's pair and grid."""

    def read(path: Path) -> pl.DataFrame:
        try:
            if as_of is None:
                frame = reader.read_series(dataset, path.as_posix(), window=window)
            else:
                frame = reader.read_rolling(
                    dataset, "/".join(path.parts[:2]), int(path.stem), as_of, window=window, accept_holes=accept_holes
                )
        except pl.exceptions.PolarsError as exc:
            raise SubjectError(f"{dataset}/{path.as_posix()}: {exc}") from exc
        # `load_union` indexes `close` outside this read, where a missing one would no longer name its file; a missing `ts`
        # fails the read itself.
        if "close" not in frame.columns:
            raise SubjectError(f"{dataset}/{path.as_posix()}: no close column")
        return frame

    return load_union(interval, root=Path(), read=read)


def _series(dataset: str, asset: str, interval: int, as_of: str | None) -> str:
    """Read as of a day, a series is the rolling dataset's pair and grid, which no file holds alone."""
    if as_of is None:
        return f"{dataset}/{asset}/EUR/{interval}.parquet"
    return f"{dataset} {asset}/EUR at {interval} minutes as of {as_of}"


def _refuse_unfed_grids(
    dataset: str,
    as_of: str | None,
    daily_ts: list[datetime],
    daily_prices: dict[str, list[float | None]],
    h4_prices: dict[str, list[float | None]],
) -> None:
    """Refused here because `build_crossfreq_system_fast` admits both shapes and then fails on them with a plain
    `ValueError` or `AttributeError`, which the command does not catch."""
    for interval, prices in ((1440, daily_prices), (240, h4_prices)):
        for asset, closes in prices.items():
            if all(close is None for close in closes):
                raise SubjectError(f"{_series(dataset, asset, interval, as_of)}: no close in the window read")
    if daily_prices["BTC"][0] is None:
        raise SubjectError(
            f"{_series(dataset, 'BTC', 1440, as_of)}: no close at {daily_ts[0]}, the first daily stamp of the window read, "
            "and the BTC forward fill cannot bridge a leading gap"
        )


# A legacy subject's cost is a literal of its own, never the shared default a re-price moves (docs/specs/00129 D5): a
# replay of the record it stands for reads the cost that record ran on.
_RECORD44_CONFIG = CrossfreqSystemConfig(fee_per_side=0.0040, spread_per_side=0.0020)


def _crossfreq_inputs(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> tuple[list[datetime], dict[str, list[float | None]], list[datetime], dict[str, list[float | None]]]:
    daily_ts, daily_prices = _capturing_union(reader, dataset, 1440, window, as_of, accept_holes)
    h4_ts, h4_prices = _capturing_union(reader, dataset, 240, window, as_of, accept_holes)
    _refuse_unfed_grids(dataset, as_of, daily_ts, daily_prices, h4_prices)
    return daily_ts, daily_prices, h4_ts, h4_prices


def _crossfreq_book(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> tuple[list[datetime], dict[str, list[float | None]], list[datetime], dict[str, list[float | None]], CrossfreqSystemResult]:
    daily_ts, daily_prices, h4_ts, h4_prices = _crossfreq_inputs(reader, dataset, window, as_of, accept_holes)
    result = build_crossfreq_system_fast(daily_prices, daily_ts, h4_prices, h4_ts, config=_RECORD44_CONFIG)
    return daily_ts, daily_prices, h4_ts, h4_prices, result


# A legacy subject's cost is a literal of its own, never the shared default a re-price moves (docs/specs/00129 D5).
_RECORD33_CONFIG = CombinedSystemConfig(spot_fee_per_side=0.006)

# The B2 trial's fixed constants (docs/specs/00128 D4-D6, docs/specs/00129 D5): a change to one is a new trial, never an
# edit here.
_N_RESAMPLES = 2000

_B2_COST_PER_SIDE = 0.006


def _b2_over(subject: str, window: tuple[str, str] | None) -> str:
    return f"{subject} over " + ("the full history" if window is None else f"the window {window[0]} .. {window[1]}")


# docs/specs/00129 D7's keys of arm A's bar.
_B2_ARM_A_BAR_FLAGS = frozenset({"dsr_pass", "spa_pass", "cost_stress_pass", "worst_slice_pass", "passes"})
_B2_ARM_A_BAR_KEYS = _B2_ARM_A_BAR_FLAGS | {"dsr", "spa_p_value", "spa_p_value_full", "cost_stress_sharpe", "worst_slice_sharpe"}
